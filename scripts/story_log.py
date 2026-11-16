"""Private decision story log (CLAUDE.md, "Decision story log").

    python scripts/story_log.py pull                      # -> private/STORY_LOG.md
    python scripts/story_log.py push -m "Add story 2"     # upload after editing

Stored only in the private Hugging Face dataset; never commit it to this repository.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wildfire import storylog  # noqa: E402
from wildfire.config import load_config  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["pull", "push"])
    ap.add_argument("-m", "--message", default="Update story log")
    ap.add_argument("--region", default="california", help="only used to read the storage config")
    args = ap.parse_args()
    config = load_config(args.region)
    if args.action == "pull":
        print(storylog.pull(config))
    else:
        storylog.push(config, args.message)
        print(f"pushed {storylog.LOCAL_PATH} -> {config['storage']['hf_repo']}/{storylog.REMOTE_PATH}")
