"""Milestone 13: put the published six-model headlines beside the larger ensemble's, for one region.

    python scripts/compare_ensembles.py --region california --published milestone6/milestone6_v1

First checks that the six old models, taken alone from the new run, reproduce the published numbers
(otherwise a difference could come from the code and not from the added models). Then writes
headline_comparison.csv and check_old_six.csv beside the new run's tables. Read-only for older runs.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wildfire import ensemble as en  # noqa: E402
from wildfire import runs as rn  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402

WIN = ["window", "window_scenario"]


def old_six_check(new: Path, old: Path, models: list[str], agree: float) -> pd.DataFrame:
    """Largest relative difference between the published tables and the old models taken from the new run."""
    rows = []
    for table, src, cols, keys, neutral, log in (
            ("ensemble_risk", "risk_changes", ["risk_season_mean_ratio", "risk_annual_mean_ratio"],
             ["method", "version"], 1.0, True),
            ("ensemble_strain", "strain_changes", ["high_days_change", "core_span_days_change", "longest_run_days_change"],
             ["method", "version", "index_variant"], 0.0, False)):
        ch = pd.read_csv(new / f"{src}.csv")
        ch = ch[ch.climate_model.isin(models)]
        pub = pd.read_csv(old / f"{table}.csv")
        for c in cols:
            t = en.ensemble_table(en.model_votes(ch, c, keys, log=log), keys, neutral, agree)
            m = pub[pub.quantity == c].merge(t, on=[*keys, *WIN], suffixes=("_pub", "_new"), how="left")
            for s in ("median", "min", "max"):
                d = (m[f"{s}_new"] - m[f"{s}_pub"]).abs() / m[f"{s}_pub"].abs().clip(lower=1.0)
                rows.append({"table": table, "quantity": c, "statistic": s, "rows": len(m),
                             "unmatched": int(m[f"{s}_new"].isna().sum()), "max_rel_diff": float(d.max())})
    pub = pd.read_csv(old / "emergence_summary.csv")
    m = pub.merge(pd.read_csv(new / "compare_emergence.csv"),
                  on=["method", "version", "scenario", "threshold_sn", "by_year"], how="left")
    rows.append({"table": "emergence_summary", "quantity": "share_cells", "statistic": "share", "rows": len(m),
                 "unmatched": int(m.share_old.isna().sum()), "max_rel_diff": float((m.share_old - m.share_cells).abs().max())})
    return pd.DataFrame(rows)


def headlines(new: Path, old: Path, method: str) -> pd.DataFrame:
    """Published against new medians, ranges and agreement for the main correction method."""
    out = []
    for table, cmp_, keys in (("ensemble_risk", "compare_risk", ["method", "version"]),
                              ("ensemble_strain", "compare_strain", ["method", "version", "index_variant"])):
        k = [*keys, *WIN, "quantity"]
        a, b, c = (pd.read_csv(p) for p in (old / f"{table}.csv", new / f"{table}.csv", new / f"{cmp_}.csv"))
        v = ["n_models", "median", "min", "max", "share_same_sign", "models_agree"]
        m = a[k + v].merge(b[k + v], on=k, suffixes=("_published", "_new")).merge(
            c[k + ["subset_low", "subset_high", "mean_old", "distinguishable", "new_outside_old_range", "new_models"]], on=k)
        out.append(m[m.method == method].assign(table=table))
    return pd.concat(out, ignore_index=True)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--region", required=True)
    p.add_argument("--profile", default="milestone13")
    p.add_argument("--published", required=True, help="group/run of the published ensemble")
    a = p.parse_args(argv)
    config = rn.apply_added_models(load_config(a.region, a.profile))
    ec, pub = config["ensemble"], published_dir(config)
    new, old = pub / ec["group"] / ec["run"], pub / a.published
    chk = old_six_check(new, old, ec["compare_old_models"], ec["agree_share"])
    chk.to_csv(new / "check_old_six.csv", index=False)
    print(chk.to_string())
    method = config["projections"]["bias_methods"][-1] if "hybrid" in config["projections"]["bias_methods"] else "qdm"
    h = headlines(new, old, method)
    h.to_csv(new / "headline_comparison.csv", index=False)
    bad = chk.unmatched.sum() + (~np.isfinite(chk.max_rel_diff) | (chk.max_rel_diff > 1e-6)).sum()
    print("old six reproduce the published numbers" if not bad else f"MISMATCH in {bad} checks")
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main())
