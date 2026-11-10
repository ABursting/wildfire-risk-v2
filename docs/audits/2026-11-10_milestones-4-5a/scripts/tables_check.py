"""Audit check (results audit of Milestones 4-5a): reads only published tables and the local
daily risk files. No model runs.

Usage: python tables_check.py <repo>

1. Spot-check: recompute two California change ratios from the daily risk files.
2. Dry-spell sizing test: paired per-run differences (safeguards off minus on), drop as a share
   of the projected increase, and the tfree-tcons gap it was compared with.
3. Southeast: change by calendar month (late century, ssp585) and per-run warming-level ratios.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

repo = Path(sys.argv[1])
pub = lambda r: repo / f"data/published/{r}/milestone5a/milestone5a_v1"  # noqa: E731
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)

# 1. spot-check
ch = pd.read_csv(pub("california") / "changes.csv")
for m, s, me, v in [("ACCESS-CM2", "ssp585", "qdm", "tfree"), ("MIROC6", "ssp245", "mbcn", "tcons")]:
    f = repo / f"data/processed/california/milestone5a_v1/risk_{m}_{s}_{me}_{v}.nc"
    if not f.exists():
        continue
    with xr.open_dataset(f) as ds:
        r = 1 / (1 + np.exp(-ds["risk_logit"].values.astype("float64")))
        t = ds.indexes["time"]
    y, mo = t.year.values, t.month.values
    sea = np.isin(mo, [6, 7, 8, 9, 10])
    pm = lambda a, b: np.nanmean([np.nanmean(r[(y == yy) & sea], 0) for yy in range(a, b + 1)], 0)  # noqa: E731
    base = pm(1991, 2020)
    for w, (a, b) in {"late_century": (2071, 2100), "mid_century": (2041, 2070)}.items():
        mine = np.nansum(pm(a, b)) / np.nansum(base)
        q = ch.query("climate_model==@m and scenario==@s and method==@me and version==@v and window==@w")
        print("spot-check", m, s, me, v, w, round(mine, 4), "published", round(q["risk_season_mean_ratio"].iloc[0], 4))

# 2. dry-spell sizing test
d = pd.read_csv(pub("california") / "drytest_changes.csv")
p = d.pivot_table(index=["climate_model", "scenario", "window"], columns="version", values="risk_season_mean_ratio")
p["diff"] = p["tfree_nodry"] - p["tfree"]
p["share_of_increase_kept"] = (p["tfree_nodry"] - 1) / (p["tfree"] - 1)
print(p.round(3).to_string())
print("rows", len(p), "median diff", round(p["diff"].median(), 3), "min", round(p["diff"].min(), 3), "max", round(p["diff"].max(), 3))
print(p.groupby(level="window")["share_of_increase_kept"].median().round(3))
e = pd.read_csv(pub("california") / "ensemble_summary.csv")
e = e[e["method"] == "qdm"].pivot_table(index=["window", "scenario"], columns="version", values="season_risk_ratio_median")
print("tcons - tfree gap of ensemble medians\n", (e["tcons"] - e["tfree"]).round(3))

# 3. Southeast by month and per run
mr = pd.read_csv(pub("southeast") / "monthly_regional_risk.csv")
key = ["climate_model", "scenario", "method", "version", "month"]
b = mr[(mr.year >= 1991) & (mr.year <= 2020)].groupby(key).risk.mean()
f = mr[(mr.year >= 2071) & (mr.year <= 2100)].groupby(key).risk.mean()
rat = (f / b).reset_index()
rat = rat[rat.scenario == "ssp585"]
print("SE late-century ssp585 ratio by month (median of 6 models)\n",
      rat.groupby(["method", "version", "month"]).risk.median().unstack("month").round(2).to_string())
c = pd.read_csv(pub("southeast") / "changes.csv")
g = c[c.window.str.startswith("GWL")]
print(g.pivot_table(index=["method", "version", "climate_model", "scenario"], columns="window",
                    values="risk_season_mean_ratio").round(3).to_string())
print("annual-mean ratio medians\n", g.pivot_table(index=["method", "version"], columns="window",
                                                     values="risk_annual_mean_ratio", aggfunc="median").round(3))
