"""Keep downloaded data between cloud sessions in the project's Hugging Face dataset.

Cloud session disks are wiped, and data must never go in git. So each region's
``data/raw/<region>/`` folder is mirrored to ``raw/<region>/`` in a private Hugging Face
dataset (``config['storage']['hf_repo']``). The write token is either injected by the
session's network proxy (a "network secret" for huggingface.co) or read from the
``HF_TOKEN`` environment variable. It is never written to disk or committed.
"""

from __future__ import annotations

import fnmatch
import hashlib
import logging
import os
import time
from pathlib import Path

from wildfire.config import REPO_ROOT
from wildfire.download import sha256

log = logging.getLogger(__name__)

# Temporary and bookkeeping files that should never be uploaded.
IGNORE = ["**/*.part", "**/tmp*/**", "**/_transfer_ledger.json"]


def _token(config: dict):
    """The Hugging Face token, if this session can see it.

    Two supported setups:
    - Environment variable ``HF_TOKEN`` (value visible to the session): returned as-is.
    - Network secret for huggingface.co (recommended): the session's egress proxy adds the
      ``Authorization`` header itself and the session never sees the value. We then return
      ``False`` so huggingface_hub sends no header of its own and the proxy's is used.
    If neither is set up, the first Hub request fails with 401 Unauthorized.
    """
    return os.environ.get(config["storage"]["hf_token_env"]) or False


def remote_prefix(config: dict) -> str:
    return f"raw/{config['region']['name']}"


def git_blob_sha1(path: Path) -> str:
    """Git's id for a small (non-LFS) file, so it can be compared with the Hub's ``blob_id``."""
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _ignored(rel: str) -> bool:
    return any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch("x/" + rel, pat) for pat in IGNORE)


def local_files(folder: Path) -> dict[str, Path]:
    """Every file under ``folder`` that should be uploaded, keyed by its relative path."""
    out = {}
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_file() and not _ignored(rel):
            out[rel] = p
    return out


def remote_files(api, repo: str, prefix: str) -> dict[str, tuple[str, str]]:
    """Files already on the Hub under ``prefix``: relative path -> ("sha256"|"blob", hash)."""
    from huggingface_hub.errors import EntryNotFoundError

    out = {}
    try:
        entries = api.list_repo_tree(repo, path_in_repo=prefix, repo_type="dataset", recursive=True)
        for e in entries:
            if getattr(e, "size", None) is None:  # a folder
                continue
            rel = e.path[len(prefix) + 1:]
            out[rel] = ("sha256", e.lfs.sha256) if e.lfs else ("blob", e.blob_id)
    except EntryNotFoundError:
        pass
    return out


def is_same(path: Path, remote: tuple[str, str] | None) -> bool:
    if remote is None:
        return False
    kind, value = remote
    return (sha256(path) if kind == "sha256" else git_blob_sha1(path)) == value


def push(config: dict, batch_size: int | None = None, max_attempts: int = 3,
         settle_s: float = 90, poll_s: float = 10) -> str:
    """Upload everything under data/raw/<region>/ to raw/<region>/ in the dataset repo
    (see ``push_folder``)."""
    return push_folder(config, config["paths"]["raw"], remote_prefix(config), batch_size,
                       max_attempts, settle_s, poll_s)


def push_folder(config: dict, folder, prefix: str, batch_size: int | None = None, max_attempts: int = 3,
                settle_s: float = 90, poll_s: float = 10) -> str:
    """Upload everything under ``folder`` to ``prefix`` in the dataset repo. Milestone 5a uses
    it for derived files (daily risk), under ``derived/<region>/<run>``.

    Only files that are missing on the Hub or differ from it (by checksum) are sent, in
    commits of ``batch_size`` files, so an interrupted push can simply be re-run.

    Why not ``upload_folder``: through the session proxy, a commit of a few hundred files
    takes longer than the gateway's ~30 s timeout. The commit *succeeds* on the Hub, but the
    client sees ``502 Bad Gateway`` and retries the same files over and over (found in the
    Milestone 1 Phase B run). Here each commit is pinned to the current head
    (``parent_commit``), so a retry after a silent success is rejected instead of
    re-committed, and after any 502/412 we re-list the Hub to see what actually landed.
    """
    from huggingface_hub import CommitOperationAdd, HfApi
    from huggingface_hub.errors import HfHubHTTPError

    repo, name = config["storage"]["hf_repo"], config["region"]["name"]
    batch_size = batch_size or config["storage"].get("hf_commit_files", 200)
    api = HfApi(token=_token(config))
    local = local_files(Path(folder))
    remote = remote_files(api, repo, prefix)
    todo = [rel for rel, p in local.items() if not is_same(p, remote.get(rel))]
    log.info("Push %s: %d local files, %d already on the Hub, %d to upload",
             name, len(local), len(local) - len(todo), len(todo))
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        for attempt in range(1, max_attempts + 1):
            head = api.repo_info(repo, repo_type="dataset").sha
            ops = [CommitOperationAdd(path_in_repo=f"{prefix}/{rel}", path_or_fileobj=str(local[rel]))
                   for rel in batch]
            try:
                api.create_commit(repo, ops, repo_type="dataset", parent_commit=head,
                                  commit_message=f"Sync {prefix} ({i + len(batch)}/{len(todo)})")
            except HfHubHTTPError as err:
                status = getattr(err.response, "status_code", None)
                if status not in (412, 409, 502, 504):
                    raise
                log.warning("Commit returned HTTP %s; checking what reached the Hub", status)
            # A commit cut off by the gateway may still be finishing on the Hub: poll briefly.
            deadline = time.monotonic() + settle_s
            while True:
                remote = remote_files(api, repo, prefix)
                missing = [rel for rel in batch if not is_same(local[rel], remote.get(rel))]
                if not missing or time.monotonic() >= deadline:
                    break
                time.sleep(poll_s)
            if not missing:
                break
            batch = missing
            log.warning("%d files not on the Hub yet (attempt %d/%d)", len(missing), attempt, max_attempts)
        else:
            raise RuntimeError(f"Push {name}: {len(batch)} files still missing after {max_attempts} attempts")
        log.info("Push %s: %d/%d uploaded", name, min(i + batch_size, len(todo)), len(todo))
    return f"{repo}/{prefix}"


def fixed_prefix(pattern: str) -> str:
    """The folder part of a pattern before its first wildcard ("gridmet/*.nc" -> "gridmet")."""
    parts = []
    for part in pattern.split("/")[:-1]:
        if any(ch in part for ch in "*?["):
            break
        parts.append(part)
    return "/".join(parts)


def pull_folder(config: dict, prefix: str, folder, include=None, budget=None, workers: int = 8) -> dict:
    """Download ``prefix`` of the dataset repo into ``folder`` (the reverse of ``push_folder``).

    ``include``: patterns relative to ``prefix``, e.g. ``["gridmet/*", "fpa_fod/*"]``; only
    matching files are fetched, and a pattern that matches nothing is an error. Files already on
    disk with the same content are skipped. With ``budget`` (``download.Budget``), the total is
    checked against the limit before anything is transferred, and added to the ledger after.
    """
    import shutil
    import tempfile
    from concurrent.futures import ThreadPoolExecutor

    from huggingface_hub import HfApi, hf_hub_download

    repo, folder = config["storage"]["hf_repo"], Path(folder)
    api = HfApi(token=_token(config))
    patterns = list(include) if include else ["*"]
    remote = {}
    # List only the folders the patterns name: a region's raw folder has ~12,000 files.
    for sub in sorted({fixed_prefix(p) for p in patterns}):
        for e in api.list_repo_tree(repo, path_in_repo=f"{prefix}/{sub}".rstrip("/"), repo_type="dataset",
                                    recursive=True):
            if getattr(e, "size", None) is not None:
                h = ("sha256", e.lfs.sha256) if e.lfs else ("blob", e.blob_id)
                remote[e.path[len(prefix) + 1:]] = (h, e.size)
    unmatched = [p for p in patterns if not any(fnmatch.fnmatch(rel, p) for rel in remote)]
    if unmatched:
        raise FileNotFoundError(f"Nothing under {repo}/{prefix} matches {unmatched}")
    want = [rel for rel in sorted(remote) if any(fnmatch.fnmatch(rel, p) for p in patterns)]
    todo = [rel for rel in want if not ((folder / rel).is_file() and is_same(folder / rel, remote[rel][0]))]
    size = sum(remote[rel][1] for rel in todo)
    log.info("Pull %s: %d files match, %d to download (%.2f GB)", prefix, len(want), len(todo), size / 1e9)
    if budget:
        budget.check(size)
    folder.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=folder, prefix="tmp_pull_") as tmp:
        def fetch(rel):
            got = hf_hub_download(repo, f"{prefix}/{rel}", repo_type="dataset", token=_token(config), local_dir=tmp)
            if not is_same(Path(got), remote[rel][0]):
                raise OSError(f"{rel}: checksum differs from the Hub")
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(got, folder / rel)
            if budget:
                budget.add(remote[rel][1])

        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(fetch, todo))       # re-raises the first failure
    return {"matched": len(want), "downloaded": len(todo), "gb": size / 1e9}


def pull(config: dict, include=None, budget=None) -> int:
    """Download raw/<region>/ from the dataset repo into data/raw/<region>/.

    ``include`` limits it to matching files (see ``pull_folder``), so a run that needs only the
    observed data doesn't also fetch ~20 GB of climate-model weather. Without it, everything is
    restored: the repo layout (raw/<region>/...) mirrors data/, so it downloads straight into
    place. Files already on disk with the same content are skipped. Returns the file count.
    """
    if include:
        return pull_folder(config, remote_prefix(config), config["paths"]["raw"], include, budget)["matched"]
    from huggingface_hub import snapshot_download

    snapshot_download(
        repo_id=config["storage"]["hf_repo"], repo_type="dataset", token=_token(config),
        allow_patterns=[f"{remote_prefix(config)}/**"], local_dir=REPO_ROOT / "data",
    )
    return sum(1 for p in config["paths"]["raw"].rglob("*") if p.is_file())
