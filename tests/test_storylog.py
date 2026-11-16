"""The private story log must never enter this (soon public) repository."""
import subprocess

from wildfire import storylog
from wildfire.config import REPO_ROOT


def test_local_story_log_is_git_ignored():
    assert storylog.is_git_ignored(storylog.LOCAL_PATH)


def test_no_story_log_is_tracked_by_git():
    tracked = subprocess.run(["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True).stdout
    leaks = [f for f in tracked.splitlines() if "story_log" in f.lower().replace("-", "_")
             and not f.endswith(("storylog.py", "story_log.py", "test_storylog.py"))]
    assert not leaks, f"story log files are tracked by git: {leaks}"
    assert not any(f.startswith("private/") for f in tracked.splitlines())
