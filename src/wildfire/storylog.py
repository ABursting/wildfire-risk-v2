"""The owner's private decision story log.

What it is: a record of moments where the owner critiqued an agent's recommendation and
decided differently, written as dense technical stories anchored to commits, so the owner
(or a later model) can retell them in interviews. See CLAUDE.md, "Decision story log".

Where it lives: ONLY in the private Hugging Face dataset (``storage.hf_repo``), at
``REMOTE_PATH``. It must never be committed to this repository, which will become public.
The local working copy sits in ``private/`` (git-ignored); ``tests/test_storylog.py`` fails if
any story-log file is ever tracked by git.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from wildfire.config import REPO_ROOT

REMOTE_PATH = "private_notes/STORY_LOG.md"
LOCAL_PATH = REPO_ROOT / "private" / "STORY_LOG.md"


def is_git_ignored(path: Path) -> bool:
    r = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=REPO_ROOT)
    return r.returncode == 0


def _check_private(path: Path) -> None:
    if not is_git_ignored(path):
        raise RuntimeError(f"{path} is not git-ignored; refusing (the story log must stay private)")
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)], cwd=REPO_ROOT,
                             capture_output=True).returncode == 0
    if tracked:
        raise RuntimeError(f"{path} is tracked by git; remove it from the index before continuing")


def _api(config: dict):
    from huggingface_hub import HfApi

    from wildfire.storage import _token
    return HfApi(token=_token(config))


def pull(config: dict) -> Path:
    """Download the log to ``private/STORY_LOG.md`` (creates an empty one if none exists yet)."""
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import EntryNotFoundError

    from wildfire.storage import _token

    _check_private(LOCAL_PATH)
    LOCAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        src = hf_hub_download(config["storage"]["hf_repo"], REMOTE_PATH, repo_type="dataset",
                              token=_token(config), force_download=True)
        LOCAL_PATH.write_text(Path(src).read_text())
    except EntryNotFoundError:
        if not LOCAL_PATH.exists():
            LOCAL_PATH.write_text("# Decision story log (private)\n")
    return LOCAL_PATH


def push(config: dict, message: str) -> None:
    """Upload ``private/STORY_LOG.md``. Through the session proxy a successful commit can still
    answer 502 (docs/NEXT_SESSION.md), so on an HTTP error we re-download and compare."""
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import HfHubHTTPError

    from wildfire.storage import _token

    _check_private(LOCAL_PATH)
    repo = config["storage"]["hf_repo"]
    try:
        _api(config).upload_file(path_or_fileobj=str(LOCAL_PATH), path_in_repo=REMOTE_PATH,
                                 repo_id=repo, repo_type="dataset", commit_message=message)
    except HfHubHTTPError:
        src = hf_hub_download(repo, REMOTE_PATH, repo_type="dataset", token=_token(config),
                              force_download=True)
        if Path(src).read_text() != LOCAL_PATH.read_text():
            raise
