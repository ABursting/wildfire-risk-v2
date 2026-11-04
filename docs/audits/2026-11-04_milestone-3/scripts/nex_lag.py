"""Audit 2: is the Southeast's weak model tmax-VPD link (dependence_check.csv: 0.11-0.38 vs 0.74
observed) a time-alignment artefact? Correlate daily anomalies of tasmax with hurs and with the
derived VPD at lags -1, 0, +1 days, fire season (Feb-Apr, Oct-Nov), 1991-2014, median over cells.
Also gridMET tmax vs vpd for reference.
usage: python nex_lag.py <region> <model> [<model> ...]
"""
import sys, glob, warnings
import numpy as np, xarray as xr, pandas as pd
warnings.filterwarnings("ignore")
region = sys.argv[1]; models = sys.argv[2:]
R = f"/home/user/wildfire-risk-v2/data/raw/{region}"
season = {"california": [6, 7, 8, 9, 10], "southeast": [2, 3, 4, 10, 11]}[region]

def load(pattern):
    fs = sorted(f for f in glob.glob(pattern) if not f.endswith(".json"))
    fs = [f for f in fs if 1991 <= int(f.split("_")[-2]) <= 2014]
    parts = []
    for f in fs:
        with xr.open_dataset(f, use_cftime=True) as ds:
            v = [k for k in ds.data_vars][0]
            da = ds[v].load()
        t = da.indexes["time"]
        da = da.assign_coords(time=pd.to_datetime([f"{d.year}-{d.month:02d}-{d.day:02d}" for d in t]))
        parts.append(da)
    return xr.concat(parts, "time")

def anomalies(x, months):
    out = np.empty_like(x, dtype="float64")
    for mo in np.unique(months):
        s = months == mo; out[s] = x[s] - np.nanmean(x[s], axis=0)
    return out

def lagcorr(a, b, months, lag, ncell=400, seed=0):
    # corr(a[t], b[t+lag]) over fire-season days, Spearman-free Pearson on anomalies, median over a cell sample
    T = a.shape[0]; A = a.reshape(T, -1); B = b.reshape(T, -1)
    ok_cells = np.flatnonzero(np.isfinite(A).mean(0) > 0.9)
    rng = np.random.default_rng(seed); cs = rng.choice(ok_cells, min(ncell, ok_cells.size), replace=False)
    sea = np.isin(months, season)
    t = np.arange(max(0, -lag), T - max(0, lag))
    t = t[sea[t]]
    vals = []
    for j in cs:
        x, y = A[t, j], B[t + lag, j]
        k = np.isfinite(x) & np.isfinite(y)
        vals.append(np.corrcoef(x[k], y[k])[0, 1])
    return float(np.nanmedian(vals))

for m in models:
    tx = load(f"{R}/nex_gddp/{m}/historical/tasmax/*.nc"); tn = load(f"{R}/nex_gddp/{m}/historical/tasmin/*.nc"); rh = load(f"{R}/nex_gddp/{m}/historical/hurs/*.nc")
    common = tx.indexes["time"].intersection(rh.indexes["time"]).intersection(tn.indexes["time"])
    tx, tn, rh = tx.sel(time=common), tn.sel(time=common), rh.sel(time=common)
    months = common.month.to_numpy()
    txc, tnc = tx.values - 273.15, tn.values - 273.15
    es = 0.5 * (0.6108 * np.exp(17.27 * txc / (txc + 237.3)) + 0.6108 * np.exp(17.27 * tnc / (tnc + 237.3)))
    vpd = es * (1 - np.minimum(rh.values, 100) / 100)
    at, ar, av = anomalies(txc, months), anomalies(rh.values, months), anomalies(vpd, months)
    print(m, "days", len(common))
    for lag in (-1, 0, 1):
        print(f"  lag {lag:+d}: corr(tmax, hurs) {lagcorr(at, ar, months, lag):+.3f}   corr(tmax, VPD) {lagcorr(at, av, months, lag):+.3f}")
    del tx, tn, rh, txc, tnc, es, vpd, at, ar, av

# gridMET reference
def gm(var):
    fs = sorted(f for f in glob.glob(f"{R}/gridmet/gridmet_{var}_*_0p25.nc") if 1991 <= int(f.split("_")[-2]) <= 2014)
    parts = []
    for f in fs:
        with xr.open_dataset(f) as ds:
            v = [k for k in ds.data_vars][0]; parts.append(ds[v].load())
    da = xr.concat(parts, "day" if "day" in parts[0].dims else "time")
    return da
tm, vp = gm("tmmx"), gm("vpd")
tdim = tm.dims[0]
months = pd.DatetimeIndex(tm[tdim].values).month.to_numpy()
at, av = anomalies(tm.values, months), anomalies(vp.values, months)
print("gridMET")
for lag in (-1, 0, 1):
    print(f"  lag {lag:+d}: corr(tmax, VPD) {lagcorr(at, av, months, lag):+.3f}")
