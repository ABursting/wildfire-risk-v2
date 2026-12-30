"""Milestone 13 timing run: does the pipeline still give the stored Milestone 5a numbers?

    python scripts/compare_timing_run.py --region southeast --model ACCESS-CM2

Compares every number the two runs share (yearly/window changes, monthly regional risk, historical check,
cleaning counts, correction counts, extremes clustering) and writes the largest difference per table and
column to timing_run_comparison.csv in the timing run's folder. Exits with an error if any is above --tol.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from wildfire import runs  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402

TABLES = ["changes", "monthly_regional_risk", "historical_check", "cleaning_counts", "mbcn_stats", "clustering_check"]


def compare(old: pd.DataFrame, new: pd.DataFrame, table: str) -> list[dict]:
    keys = [c for c in ("climate_model", "model", "scenario", "method", "version", "window", "year", "month")
            if c in old and c in new]
    # the stored run kept the hybrid's correction counts in a second file: one row per key again
    old = old.groupby(keys, as_index=False, dropna=False).first()
    j = new.merge(old, on=keys, how="left", suffixes=("", "_stored"), indicator=True, validate="1:1")
    rows = []
    for c in new.columns:
        if c in keys or c not in old:
            continue
        a, b = j[c], j[f"{c}_stored"]
        if not (pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b)):
            rows.append({"table": table, "column": c, "rows": len(j), "max_relative_difference":
                         0.0 if (a.fillna("").astype(str) == b.fillna("").astype(str)).all() else np.inf})
            continue
        a, b = a.astype(float), b.astype(float)
        gap = (a - b).abs() / np.maximum(b.abs(), 1e-12)
        gap = gap.where(a != b, 0.0).where(~(a.isna() & b.isna()), 0.0).fillna(np.inf)
        rows.append({"table": table, "column": c, "rows": len(j), "max_relative_difference": float(gap.max())})
    unmatched = int((j["_merge"] != "both").sum())
    rows.append({"table": table, "column": "(rows without a stored match)", "rows": len(j),
                 "max_relative_difference": np.inf if unmatched or not len(j) else 0.0})
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--profile", default="milestone13_timing")
    p.add_argument("--stored", default="milestone5a/milestone5a_v1")
    p.add_argument("--stored-changes", default="milestone6/milestone6_v2/risk_changes.csv",
                   help="stored changes with today's summary baseline (Milestone 5a's used 1991-2020 everywhere)")
    p.add_argument("--tol", type=float, default=1e-6)
    a = p.parse_args(argv)
    config = load_config(a.region, a.profile)
    r = config["runs"]["risk"]
    new_dir, old_dir = published_dir(config) / r["group"] / r["name"], published_dir(config) / a.stored
    runs.refuse_overwrite(new_dir, ["timing_run_comparison.csv"])
    rows = []
    for t in TABLES:
        if not (new_dir / f"{t}.csv").exists():
            print("not in this run:", t)
            continue
        files = ([published_dir(config) / a.stored_changes] if t == "changes"
                 else [f for f in (old_dir / f"{t}.csv", old_dir / f"{t}_hybrid.csv") if f.exists()])
        old = pd.concat([pd.read_csv(f) for f in files])
        new = pd.read_csv(new_dir / f"{t}.csv")
        for col in ("climate_model", "model"):
            if col in new:
                new = new[new[col] == a.model]
        if t == "clustering_check":        # not stored for the hybrid
            new = new[new["method"].isin(old["method"].unique())]
        rows += compare(old.drop_duplicates(), new, t)
    out = pd.DataFrame(rows)
    out.to_csv(new_dir / "timing_run_comparison.csv", index=False)
    print(out.to_string())
    return int((out["max_relative_difference"] > a.tol).any())


if __name__ == "__main__":
    sys.exit(main())
