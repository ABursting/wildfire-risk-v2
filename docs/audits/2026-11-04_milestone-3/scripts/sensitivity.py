"""Audit 2: climate-sensitivity ("delta") test of the saved Milestone 3 models.

Perturb the fire-season validation weather in a physically consistent way and see how the
predicted risk responds - the property Milestone 5 relies on. Anomaly inputs are recomputed with
the same training-period cell x month mean/sd the model used. Static inputs stay fixed (as they
would in projections).
  warm2: +2 degC on all tmax features, VPD features x1.13 (constant RH: es rises ~6.5 %/K)
  vpd10: VPD features x1.10 only
  dry:   rain features x0.8 and dry_streak +5 days (cap 120)
Reports mean risk ratio (perturbed / base) for raw and calibrated predictions, by subregion,
and how often the isotonic step function leaves a cell-day's probability unchanged.
usage: python sensitivity.py <region> <model_file>
"""
import sys, warnings
import numpy as np, pandas as pd, joblib
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/user/wildfire-risk-v2/src"); sys.dont_write_bytecode = True
from wildfire import train
region, mfile = sys.argv[1], sys.argv[2]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
season = {"california": [6, 7, 8, 9, 10], "southeast": [2, 3, 4, 10, 11]}[region]
b = joblib.load(f"/home/user/wildfire-risk-v2/models/{region}/{mfile}")
X = pd.read_parquet(f"{C}/X_validate.parquet"); m = pd.read_parquet(f"{C}/meta_validate.parquet")
cells = pd.read_csv(f"{C}/cells.csv")
st = np.load(f"{C}/anom_stats.npz")
s = m.month.isin(season).to_numpy()
rng = np.random.default_rng(0)
idx = np.flatnonzero(s)
idx = rng.choice(idx, size=min(400_000, idx.size), replace=False)
X = X.iloc[idx].reset_index(drop=True); m = m.iloc[idx].reset_index(drop=True)
cell = m.cell.to_numpy(); mon = m.month.to_numpy() - 1
sub = cells.subregion.to_numpy()[cell]

def anom(v, x):
    return (x - st[f"{v}_mu"][mon, cell]) / st[f"{v}_sd"][mon, cell]

def perturb(kind):
    Y = X.copy()
    if kind in ("warm2",):
        for c in ("tmax", "tmax_mean_7d", "tmax_mean_30d"):
            Y[c] = Y[c] + 2.0
    if kind in ("warm2", "vpd10"):
        f = 1.13 if kind == "warm2" else 1.10
        for c in ("vpd", "vpd_mean_7d", "vpd_mean_30d"):
            Y[c] = Y[c] * f
    if kind == "dry":
        for c in ("pr_sum_7d", "pr_sum_30d", "pr_wateryear_to_date", "pr_prev_wet_season"):
            Y[c] = Y[c] * 0.8
        Y["dry_streak"] = np.minimum(Y["dry_streak"] + 5, 120)
    for v in ("vpd", "vpd_mean_30d", "tmax_mean_30d", "pr_wateryear_to_date", "pr_prev_wet_season"):
        # recompute anomaly from the (possibly) perturbed raw value; unchanged where raw is unchanged
        Y[f"{v}_anom"] = np.where(Y[v] != X[v], anom(v, Y[v].to_numpy()), X[f"{v}_anom"])
    return Y

rows = []
base = {}
for name, (model, cal, cols) in b["models"].items():
    r0 = train.predict(model, X[cols]); c0 = cal(r0)
    base[name] = (r0, c0)
for kind in ("warm2", "vpd10", "dry"):
    Y = perturb(kind)
    for name, (model, cal, cols) in b["models"].items():
        r0, c0 = base[name]
        r1 = train.predict(model, Y[cols]); c1 = cal(r1)
        row = {"perturbation": kind, "model": name,
               "raw_ratio": r1.mean() / r0.mean(), "cal_ratio": c1.mean() / c0.mean(),
               "share_raw_unchanged": float(np.mean(np.isclose(r1, r0, rtol=1e-9, atol=0))),
               "share_cal_unchanged": float(np.mean(c1 == c0)),
               "share_raw_above_val_max": float(np.mean(r1 > m[f"raw_{name}"].max()))}
        for sr in pd.unique(sub):
            k = sub == sr
            row[f"cal_ratio_{sr}"] = c1[k].mean() / c0[k].mean()
        rows.append(row)
out = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print(f"rows {len(X)} fire-season validation cell-days, subregion sizes: {pd.Series(sub).value_counts().to_dict()}")
print(out.round(3).to_string(index=False))
out.to_csv(f"{C}/sensitivity.csv", index=False)
