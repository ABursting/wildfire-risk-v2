"""Milestone 13: audit one climate model's downloaded future files before they are used.

    python scripts/audit_futures.py --region california southeast --profile milestone13 --models TaiESM1

One table per model and region: files, shape, dates, missing days, calendar, units, NaN %, min, median,
max. Exits with an error if a file is missing, incomplete or in the wrong units.
Output: data/published/<region>/milestone13/futures_audit_v1/<model>.csv (never overwritten).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from wildfire import runs, screening  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", required=True)
    p.add_argument("--models", nargs="+", required=True)
    p.add_argument("--profile", default="milestone13")
    a = p.parse_args(argv)
    bad = 0
    for r in a.region:
        config = runs.apply_added_models(load_config(r, a.profile))
        out = published_dir(config) / "milestone13" / "futures_audit_v1"
        for m in a.models:
            runs.refuse_overwrite(out, [f"{m}.csv"])
            t = pd.concat([screening.audit_files(config, m, s) for s in config["projections"]["scenarios"]])
            out.mkdir(parents=True, exist_ok=True)
            t.assign(region=r).to_csv(out / f"{m}.csv", index=False)
            print(r, t.to_string(), flush=True)
            bad += int((t["problems"] != "").sum())
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
