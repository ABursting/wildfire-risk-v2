"""Milestone 2: subregions, gridMET features and the climate-model bias check.

Examples
--------
    python scripts/features.py --region california
    python scripts/features.py --region southeast --steps cells gridmet
    python scripts/features.py --region california --steps bias --models MPI-ESM1-2-HR   # quick test

Needs data/raw/<region>/ (restore it with: python scripts/download.py --region <r> --pull --no-download --no-audit).
"""

import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wildfire import milestone2 as m2  # noqa: E402
from wildfire.config import load_config  # noqa: E402

STEPS = ["cells", "gridmet", "bias", "trend", "dependence"]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", required=True)
    p.add_argument("--steps", nargs="+", choices=STEPS, default=STEPS)
    p.add_argument("--models", nargs="+", help="subset of climate models (default: all)")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("features")

    for region in args.region:
        config = load_config(region)
        out = m2.published_dir(config) / "milestone2"
        out.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        if "cells" in args.steps:
            m2.write_cells(config)
        if "gridmet" in args.steps:
            feats, path = m2.build_gridmet_features(config)
            m2.audit_dataset(feats, "gridmet_features").to_csv(out / "gridmet_features_audit.csv", index=False)
            feats.close()
        if "bias" in args.steps:
            biases, counts = m2.bias_check(config, args.models)
            biases.to_csv(out / "bias_check.csv", index=False)
            counts.to_csv(out / "extreme_cell_counts.csv", index=False)
        if "trend" in args.steps:
            trends, cleaned, novelty = m2.trend_check(config, args.models)
            trends.to_csv(out / "trend_check.csv", index=False)
            cleaned.to_csv(out / "cleaning_counts.csv", index=False)
            novelty.to_csv(out / "novelty_check.csv", index=False)
        if "dependence" in args.steps:
            m2.dependence_check(config, args.models).to_csv(out / "dependence_check.csv", index=False)
        log.info("%s done in %.1f min; tables in %s", region, (time.time() - t0) / 60, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
