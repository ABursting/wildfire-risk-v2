"""Tests for the Hugging Face push logic (no network: a fake Hub stands in for the API)."""

import hashlib
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from wildfire import storage
from wildfire.download import Budget, BudgetExceeded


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
            if path.startswith(path_in_repo.rstrip("/") + "/"):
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


@pytest.fixture
def hub_with_files(region, monkeypatch):
    """A fake Hub holding observed and climate-model files; downloads are recorded."""
    hub = FakeHub()
    hub.files = {f"raw/testregion/{rel}": rel.encode() for rel in (
        "gridmet/a_2000.nc", "gridmet/a_2001.nc", "fpa_fod/f.parquet",
        "nex_gddp/M1/historical/pr/x.nc", "nex_gddp/M2/historical/pr/x.nc")}
    fetched = []

    def download(repo, path, repo_type, token, local_dir):
        fetched.append(path)
        out = Path(local_dir) / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(hub.files[path])
        return str(out)
    monkeypatch.setattr("huggingface_hub.HfApi", lambda token=None: hub)
    monkeypatch.setattr("huggingface_hub.hf_hub_download", download)
    return hub, fetched


def test_pull_include_fetches_only_matching_files(region, hub_with_files):
    _, fetched = hub_with_files
    raw = region["paths"]["raw"]
    assert storage.pull(region, ["gridmet/*", "nex_gddp/M1/*"]) == 3
    assert sorted(fetched) == ["raw/testregion/gridmet/a_2000.nc", "raw/testregion/gridmet/a_2001.nc",
                               "raw/testregion/nex_gddp/M1/historical/pr/x.nc"]
    assert (raw / "gridmet/a_2000.nc").read_bytes() == b"gridmet/a_2000.nc"
    assert not (raw / "nex_gddp/M2").exists() and not list(raw.glob("tmp_pull_*"))
    storage.pull(region, ["gridmet/*"])                  # already there: nothing fetched again
    assert len(fetched) == 3


def test_pull_include_rejects_a_pattern_that_matches_nothing(region, hub_with_files):
    with pytest.raises(FileNotFoundError, match="gridmte"):
        storage.pull(region, ["gridmet/*", "gridmte/*"])
    assert hub_with_files[1] == []


def test_pull_stops_before_downloading_when_over_budget(region, hub_with_files, tmp_path):
    with pytest.raises(BudgetExceeded):
        storage.pull(region, ["gridmet/*"], Budget(1e-9, tmp_path / "l.json", "m"))
    assert hub_with_files[1] == []
    b = Budget(1, tmp_path / "l.json", "m")
    storage.pull(region, ["gridmet/*"], b)
    assert b.total == 2 * len("gridmet/a_2000.nc")
