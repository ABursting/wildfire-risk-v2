"""Audit check (results audit of Milestones 4-5a): for one climate model and a sample of cells,
score the QDM-corrected projected weather with BOTH the all-years refit (1992-2024, used for the
published projections) and the 1992-2014 fit (validated in Milestone 4), and size how much the
binned-residual tilt could move the projected change.

Usage (read-only on the repository):
  python refit_tilt_check.py <repo> <region> <climate_model> <cell_step> <out_dir>

Tilt sensitivity (crude, multiplicative): each day's risk is multiplied by the reference row of
residual_checks.csv for an input (observed/predicted relative to overall, held-out 2015-2024):
rel_top on days at or above the input's 85th percentile of 2015-2024 gridMET fire-season
cell-days, rel_bottom at or below the 15th percentile, 1 otherwise; inputs combined as a product.
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

repo, region, cmodel, step, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]), Path(sys.argv[5])
out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(repo / "src"))
import os
os.chdir(repo)
import joblib  # noqa: E402
import xarray as xr  # noqa: E402

from wildfire import projections as pj  # noqa: E402
from wildfire.config import load_config  # noqa: E402

T0 = time.time()
log = lambda *a: print(f"[{(time.time() - T0) / 60:5.1f} min]", *a, flush=True)  # noqa: E731
config = load_config(region)
pc = config["projections"]
season = config["region"]["fire_season_months"]
bundle = joblib.load(config["paths"]["models"] / "milestone5a_v1.joblib")
models = {"tfree_1992-2024": bundle["models"]["tfree"], "tcons_1992-2024": bundle["models"]["tcons"],
          "tfree_1992-2014": bundle["models_1992_2014"]["tfree"], "tcons_1992-2014": bundle["models_1992_2014"]["tcons"]}
ctx = pj.observed_context(config)
data = ctx["data"]
cells = np.arange(0, len(data.cells), step)
log(f"{len(cells)} cells")

# tilt factors from the project's own residual table (reference = 1992-2014 primary model)
rc = pd.read_csv(repo / f"data/published/{region}/milestone5a/milestone5a_v1/residual_checks.csv")
ref = rc[rc["check"] == "reference"].set_index("feature")
tilt_feats = {"california": ["dry_streak", "vpd_mean_30d", "wind"], "southeast": ["vpd_mean_30d", "tmax"]}[region]
heldout = np.isin(data.period, ["validate", "test"]) & np.isin(data.dates.month, season)
thr = {f: np.nanquantile(data.columns[f][heldout], [0.15, 0.85]) for f in tilt_feats}
log("thresholds", {f: np.round(v, 3).tolist() for f, v in thr.items()})

obs_t, obs = pj.obs_cells(config)
yrs = np.asarray(obs_t.year)
ov = (yrs >= 1991) & (yrs <= 2014)
obs_c = {v: obs[v][ov][:, cells] for v in pj.VARS}
del obs
hist_t, hist, _ = pj.nex_cells(config, cmodel, "historical", (1991, 2014))
hist = {v: hist[v][:, cells] for v in pj.VARS}
fut = {}
for s in pc["scenarios"]:
    t, d, _ = pj.nex_cells(config, cmodel, s, tuple(config["climate"]["years"]["future"]))
    fut[s] = (t, {v: d[v][:, cells] for v in pj.VARS})
log("loaded weather")
h_q, f_q = pj.qdm(obs_t[ov], obs_c, hist_t, hist, [fut[s] for s in pc["scenarios"]])
scorer = pj.Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
gwl = pj.gwl_windows(config)
gwl = gwl[gwl["climate_model"] == cmodel]
rows = []
for si, s in enumerate(pc["scenarios"]):
    t = pj.concat_time(hist_t, fut[s][0])
    base = {v: np.concatenate([h_q[v], f_q[si][v]]) for v in pj.VARS}
    cols = scorer.features(t, base, cells)
    risk = scorer.risk(cols, cells, models)
    log(s, "scored")
    fac = {}
    for f in tilt_feats:
        x = cols[f]
        fac[f] = np.where(x >= thr[f][1], ref.loc[f, "rel_top"], np.where(x <= thr[f][0], ref.loc[f, "rel_bottom"], 1.0))
    fac["all"] = np.prod([fac[f] for f in tilt_feats], axis=0)
    variants = dict(risk)
    for k, v in fac.items():
        variants[f"tfree_1992-2024 x tilt({k})"] = risk["tfree_1992-2024"] * v
    # also the share of fire-season days in each tilt tail, baseline vs late century
    y, m = np.asarray(t.year), np.asarray(t.month)
    sea = np.isin(m, season)
    for f in tilt_feats:
        for nm, (a, b) in {"baseline": (1991, 2020), "late": (2071, 2100)}.items():
            sel = sea & (y >= a) & (y <= b)
            rows.append({"scenario": s, "series": f"share_top15_{f}", "window": nm,
                         "ratio": float(np.nanmean(cols[f][sel] >= thr[f][1]))})
    wins = [(n, a, b) for n, (a, b) in config["periods"]["future_windows"].items()]
    wins += [(f"GWL {g.warming_level:.1f}C", int(g.start_year), int(g.end_year)) for g in gwl[gwl["scenario"] == s].itertuples()]
    for name, r in variants.items():
        yearly = {yy: np.nanmean(r[sea & (y == yy)], 0) for yy in np.unique(y)}
        bm = np.nanmean([yearly[yy] for yy in range(1991, 2021)], 0)
        for wn, a, b in wins:
            fm = np.nanmean([yearly[yy] for yy in range(a, b + 1)], 0)
            rows.append({"scenario": s, "series": name, "window": wn, "ratio": float(np.nansum(fm) / np.nansum(bm))})
    del cols, risk, variants, fac
res = pd.DataFrame(rows)
res.to_csv(out / f"refit_tilt_{region}_{cmodel}.csv", index=False)
pd.set_option("display.width", 250)
print(res.pivot_table(index="series", columns=["scenario", "window"], values="ratio").round(3).to_string())

# cross-check against the published daily risk file for the same cells (tfree, 1992-2024 fit)
for s in pc["scenarios"]:
    f = repo / f"data/processed/{region}/milestone5a_v1/risk_{cmodel}_{s}_qdm_tfree.nc"
    if f.exists():
        with xr.open_dataset(f) as ds:
            lg = ds["risk_logit"].values[:, cells].astype("float64")
            t = ds.indexes["time"]
        r = 1 / (1 + np.exp(-lg))
        y, m = np.asarray(t.year), np.asarray(t.month)
        sea = np.isin(m, season)
        yearly = {yy: np.nanmean(r[sea & (y == yy)], 0) for yy in np.unique(y)}
        bm = np.nanmean([yearly[yy] for yy in range(1991, 2021)], 0)
        fm = np.nanmean([yearly[yy] for yy in range(2071, 2101)], 0)
        print("published file, same cells, late century", s, round(float(np.nansum(fm) / np.nansum(bm)), 4))
log("done")
