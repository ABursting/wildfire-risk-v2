"""Tests for the Hugging Face push logic (no network: a fake Hub stands in for the API)."""

import hashlib
import subprocess
from types import SimpleNamespace

import pytest

from wildfire import storage


def test_git_blob_sha1_matches_git(tmp_path):
    f = tmp_path / "a.json"
    f.write_text('{"x": 1}\n')
    expected = subprocess.run(["git", "hash-object", str(f)], capture_output=True, text=True).stdout.strip()
    assert storage.git_blob_sha1(f) == expected


def test_local_files_skips_partial_and_temp_files(tmp_path):
    (tmp_path / "gridmet").mkdir()
    (tmp_path / "gridmet" / "a.nc").write_bytes(b"1")
    (tmp_path / "gridmet" / "b.nc.part").write_bytes(b"2")
    (tmp_path / "tmpabc").mkdir()
    (tmp_path / "tmpabc" / "c.nc").write_bytes(b"3")
    assert list(storage.local_files(tmp_path)) == ["gridmet/a.nc"]


class FakeHub:
    """Commits always land, but the first ``fail_first`` commit calls answer 502 anyway,
    like the real Hub behind the proxy's ~30 s gateway timeout."""

    def __init__(self, fail_first=0):
        self.files, self.sha, self.fail_first, self.commits = {}, "0", fail_first, 0

    def repo_info(self, repo, repo_type):
        return SimpleNamespace(sha=self.sha)

    def list_repo_tree(self, repo, path_in_repo, repo_type, recursive):
        for path, data in self.files.items():
            if path.startswith(path_in_repo + "/"):
                yield SimpleNamespace(path=path, size=len(data), blob_id=None,
                                      lfs=SimpleNamespace(sha256=hashlib.sha256(data).hexdigest()))

    def create_commit(self, repo, ops, repo_type, parent_commit, commit_message):
        from huggingface_hub.errors import HfHubHTTPError
        if parent_commit != self.sha:
            raise HfHubHTTPError("conflict", response=SimpleNamespace(status_code=412, headers={}, request=None))
        for op in ops:
            self.files[op.path_in_repo] = open(op.path_or_fileobj, "rb").read()
        self.commits += 1
        self.sha = str(self.commits)
        if self.fail_first:
            self.fail_first -= 1
            raise HfHubHTTPError("bad gateway", response=SimpleNamespace(status_code=502, headers={}, request=None))


@pytest.fixture
def region(tmp_path, monkeypatch):
    raw = tmp_path / "raw" / "testregion"
    for i in range(7):
        (raw / "g").mkdir(parents=True, exist_ok=True)
        (raw / "g" / f"f{i}.nc").write_bytes(bytes([i]) * 10)
    config = {"region": {"name": "testregion"}, "paths": {"raw": raw},
              "storage": {"hf_repo": "x/y", "hf_token_env": "NOPE_TOKEN"}}
    return config


def test_push_survives_502_after_silent_success(region, monkeypatch):
    hub = FakeHub(fail_first=2)
    monkeypatch.setattr("huggingface_hub.HfApi", lambda token=None: hub)
    storage.push(region, batch_size=3, settle_s=0)
    assert len(hub.files) == 7
    assert hub.commits == 3  # one commit per batch, no duplicates despite the 502s


def test_push_is_idempotent(region, monkeypatch):
    hub = FakeHub()
    monkeypatch.setattr("huggingface_hub.HfApi", lambda token=None: hub)
    storage.push(region, batch_size=3, settle_s=0)
    storage.push(region, batch_size=3, settle_s=0)
    assert hub.commits == 3
