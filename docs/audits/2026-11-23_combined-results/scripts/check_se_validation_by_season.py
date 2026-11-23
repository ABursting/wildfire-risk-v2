"""Audit 2026-11-23, check 1: is the Southeast strain index related to active large fires
outside the validated months (Feb-Apr, Oct-Nov)?

Re-runs the project's own test 6.2 (daily Spearman of day-of-year anomalies of the 7-day index
vs active >= 1,000-acre fires, year-block bootstrap 90 % interval) on the gridMET hindcast H,
for three month sets: the validated fire season, May-Sep (where most projected new high days
fall), and all months. Read-only: uses the project's functions and files, writes nothing.

Run from the repo root:  python <this file>
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "scripts")
sys.path.insert(0, "src")
from wildfire import strain as st, strain_run as sr  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from strain_index import index_for  # noqa: E402

config = load_config("southeast")
fires = sr.fire_tables(config)
hdir = config["paths"]["processed"] / "milestone5b_v1"
rng = np.random.default_rng(0)
SETS = {"validated Feb-Apr,Oct-Nov": [2, 3, 4, 10, 11], "May-Sep": [5, 6, 7, 8, 9], "all months": list(range(1, 13))}
rows = []
for ver in ("tfree", "tcons"):
    res, _ = index_for(config, hdir / f"hindcast_H_{ver}.nc", fires, baseline=(1992, 2020))
    full = pd.date_range(res["index"].index.min(), res["index"].index.max())
    ix = sr.trailing(res["index"].reindex(full), 7)
    xa = sr.doy_climatology_anomaly(ix.dropna()).reindex(full)
    act = fires["active"]["central"].reindex(full)
    ya = sr.doy_climatology_anomaly(act.dropna()).reindex(full)
    for name, months in SETS.items():
        s = (full.year >= 2015) & (full.year <= 2024) & full.month.isin(months)
        f = pd.DataFrame({"year": full.year[s], "a": xa[s].to_numpy(), "b": ya[s].to_numpy()}).dropna()
        est, ci = sr.year_bootstrap(f, lambda g: sr._spearman(g.a, g.b), 2000, rng)
        rows.append({"version": ver, "months": name, "n_days": len(f), "rho": round(est, 3),
                     "ci_low": round(ci[0], 3), "ci_high": round(ci[1], 3),
                     "mean_active_fires": round(float(act[s].mean()), 2)})
print(pd.DataFrame(rows).to_string())
