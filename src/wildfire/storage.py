"""Keep downloaded data between cloud sessions in the project's Hugging Face dataset.

Cloud session disks are wiped, and data must never go in git. So each region's
``data/raw/<region>/`` folder is mirrored to ``raw/<region>/`` in a private Hugging Face
dataset (``config['storage']['hf_repo']``). The write token is either injected by the
session's network proxy (a "network secret" for huggingface.co) or read from the
``HF_TOKEN`` environment variable. It is never written to disk or committed.
"""

from __future__ import annotations

import os

from wildfire.config import REPO_ROOT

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


def push(config: dict) -> str:
    """Upload everything under data/raw/<region>/ to raw/<region>/ in the dataset repo.

    ``upload_folder`` splits large folders into several commits and skips files whose
    content is already on the Hub, so an interrupted push can simply be re-run.
    """
    from huggingface_hub import HfApi

    api = HfApi(token=_token(config))
    api.upload_folder(
        repo_id=config["storage"]["hf_repo"], repo_type="dataset",
        folder_path=config["paths"]["raw"], path_in_repo=remote_prefix(config),
        ignore_patterns=IGNORE, commit_message=f"Sync data/raw/{config['region']['name']}",
    )
    return f"{config['storage']['hf_repo']}/{remote_prefix(config)}"


def pull(config: dict) -> int:
    """Download raw/<region>/ from the dataset repo into data/raw/<region>/.

    The repo layout (raw/<region>/...) mirrors data/, so it downloads straight into place.
    Files already on disk with the same content are skipped. Returns the file count.
    """
    from huggingface_hub import snapshot_download

    snapshot_download(
        repo_id=config["storage"]["hf_repo"], repo_type="dataset", token=_token(config),
        allow_patterns=[f"{remote_prefix(config)}/**"], local_dir=REPO_ROOT / "data",
    )
    return sum(1 for p in config["paths"]["raw"].rglob("*") if p.is_file())
