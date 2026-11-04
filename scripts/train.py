"""Milestone 3: train benchmarks, fire-start models and the fire-size stage, then score them.

    python scripts/train.py --region california
    python scripts/train.py --region california southeast --n-boot 300

Needs data/processed/<region>/features_gridmet_v<N>.nc (scripts/features.py --steps gridmet).
"""

import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wildfire import train  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", required=True)
    p.add_argument("--n-boot", type=int, default=300, help="year-block bootstrap resamples")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("train")
    for region in args.region:
        t0 = time.time()
        config = load_config(region)
        res = train.run_region(config, n_boot=args.n_boot)
        out = published_dir(config) / "milestone3"
        out.mkdir(parents=True, exist_ok=True)
        for name in ("metrics", "reliability", "monotonic", "size_metrics", "labels"):
            res[name].to_csv(out / f"{name}.csv", index=False)
        train.append_experiment_log(res["experiment"], res["metrics"])
        log.info("%s done in %.1f min -> %s", region, (time.time() - t0) / 60, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
