"""Milestone 3 diagnostic. Usage: python scripts/warming_test.py <region> <out.csv> <model.joblib> [...]

+2 C warming test on the saved model: temperature +2 C, VPD x1.13 (Clausius-Clapeyron at
constant RH, ~6.5 %/C), anomalies recomputed against the TRAINING normals. Fire-season days of
2015-2019 for the region. Raw (uncalibrated) scores, per owner decision G. Compares constrained
main HGB, the old run (v2, temperature constrained) and the unconstrained weather-only HGB, by
subregion."""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np, pandas as pd, joblib, warnings
from wildfire.config import load_config
from wildfire import dataset as dsm, train as tr
warnings.simplefilter("ignore")
region = sys.argv[1]; out_csv = sys.argv[2]; bundles = sys.argv[3:]
results = []
c = load_config(region); d = dsm.load_region(c)
season = c["region"]["fire_season_months"]
doy = np.minimum(d.dates.dayofyear.to_numpy(), 365); train = d.period == "train"

def stats(x):
    mu = np.full((365, x.shape[1]), np.nan); sd = np.full((365, x.shape[1]), np.nan)
    for k in range(1, 366):
        dist = np.abs(doy - k); near = np.minimum(dist, 365 - dist) <= 15
        ref = x[train & near]; mu[k-1] = np.nanmean(ref, 0); s = np.nanstd(ref, 0)
        fl = 0.05 * np.nanmax(s); sd[k-1] = np.maximum(np.nan_to_num(s, nan=fl), max(fl, 1e-6))
    return mu, sd

rows = np.flatnonzero((d.period == "validate") & np.isin(d.dates.month, season))
pert = {}
base_cols = {k: v.copy() for k, v in d.columns.items()}
for v in ["vpd", "vpd_mean_7d", "vpd_mean_30d"]:
    pert[v] = d.columns[v] * 1.13
for v in ["tmax", "tmax_mean_7d", "tmax_mean_30d"]:
    pert[v] = d.columns[v] + 2.0
for v in ["vpd", "vpd_mean_30d", "tmax_mean_30d"]:
    mu, sd = stats(d.columns[v])
    pert[f"{v}_anom"] = ((pert[v] - mu[doy - 1]) / sd[doy - 1]).astype("float32")
sub = d.cells["subregion"].to_numpy() if "subregion" in d.cells else np.array([""] * len(d.cells))

def table_for(cols_dict):
    d.columns.update(cols_dict)
    X, m = dsm.table(d, "validate", "main", season_months=season)
    d.columns.update(base_cols)
    return X, m

X0, m0 = table_for({}); X1, m1 = table_for(pert)
for b in bundles:
    bun = joblib.load(b); med = bun["medians"]
    for name in ["hgb_main", "random_forest_main", "hgb_weather_unconstrained"]:
        model, cal, cols = bun["models"][name]
        p0 = tr.predict(model, X0.fillna(med)[cols]); p1 = tr.predict(model, X1.fillna(med)[cols])
        s = pd.DataFrame({"sub": sub[m0["cell"].to_numpy()], "p0": p0, "p1": p1}).groupby("sub")[["p0", "p1"]].sum()
        by = (s.p1 / s.p0).round(2).to_dict()
        print(f"{b.split('/')[-1]} {name}: overall x{p1.sum()/p0.sum():.2f}  by subregion {by}", flush=True)
        results.append({"region": region, "model_file": b.split('/')[-1], "model": name, "subregion": "all",
                        "risk_ratio": p1.sum() / p0.sum()})
        for k, v in (s.p1 / s.p0).items():
            results.append({"region": region, "model_file": b.split('/')[-1], "model": name, "subregion": k, "risk_ratio": v})
pd.DataFrame(results).to_csv(out_csv, index=False)
