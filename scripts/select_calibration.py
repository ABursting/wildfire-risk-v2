"""Milestone 3: choose gradient-boosting regularization and the calibration method using
validation years only (calibrate 2015-2017, score 2018-2019). The rule is in
wildfire.train.select_calibration. Writes data/published/<region>/milestone3/calibration_selection.csv.

    python scripts/select_calibration.py --region california southeast
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wildfire import train  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", required=True)
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for region in args.region:
        config = load_config(region)
        out = published_dir(config) / "milestone3" / "calibration_selection.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        table = train.select_calibration(config)
        table.to_csv(out, index=False)
        print(table.round(5).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
