"""Audit 2: how much of the +2 degC response comes from the temperature inputs alone (VPD held fixed)?"""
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
st = np.load(f"{C}/anom_stats.npz")
idx = np.random.default_rng(0).choice(np.flatnonzero(m.month.isin(season).to_numpy()), 200_000, replace=False)
X = X.iloc[idx].reset_index(drop=True); m = m.iloc[idx].reset_index(drop=True)
cell = m.cell.to_numpy(); mon = m.month.to_numpy() - 1
Y = X.copy()
for c in ("tmax", "tmax_mean_7d", "tmax_mean_30d"): Y[c] += 2
Y["tmax_mean_30d_anom"] = (Y.tmax_mean_30d - st["tmax_mean_30d_mu"][mon, cell]) / st["tmax_mean_30d_sd"][mon, cell]
for name in ("hgb_main", "random_forest_main", "logistic_main", "hgb_weather_unconstrained"):
    model, cal, cols = b["models"][name]
    r0, r1 = train.predict(model, X[cols]), train.predict(model, Y[cols])
    print(f"{region} {name}: tmax-only +2C raw ratio {r1.mean()/r0.mean():.3f}, calibrated {cal(r1).mean()/cal(r0).mean():.3f}")
