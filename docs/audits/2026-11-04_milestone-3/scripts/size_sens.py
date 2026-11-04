"""Audit 2: weather sensitivity of the size stage (+2 degC, VPD x1.13) on test-period starts."""
import sys, warnings
import numpy as np, pandas as pd, joblib
warnings.filterwarnings("ignore")
region, mfile = sys.argv[1], sys.argv[2]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
b = joblib.load(f"/home/user/wildfire-risk-v2/models/{region}/{mfile}")
st = np.load(f"{C}/anom_stats.npz")
for split in ("train", "validate", "test"):
    X = pd.read_parquet(f"{C}/X_{split}.parquet"); m = pd.read_parquet(f"{C}/meta_{split}.parquet")
    pos = (m.start == 1).to_numpy(); X = X[pos].reset_index(drop=True); m = m[pos].reset_index(drop=True)
    cell = m.cell.to_numpy(); mon = m.month.to_numpy() - 1
    Y = X.copy()
    for c in ("tmax", "tmax_mean_7d", "tmax_mean_30d"): Y[c] += 2
    for c in ("vpd", "vpd_mean_7d", "vpd_mean_30d"): Y[c] *= 1.13
    for v in ("vpd", "vpd_mean_30d", "tmax_mean_30d"):
        Y[f"{v}_anom"] = (Y[v] - st[f"{v}_mu"][mon, cell]) / st[f"{v}_sd"][mon, cell]
    line = [f"{split}: n={len(m)} obs={m.big.mean():.3f}"]
    for k, (model, cols) in b["size_stage"].items():
        p0 = model.predict_proba(X[cols])[:, 1].mean(); p1 = model.predict_proba(Y[cols])[:, 1].mean()
        line.append(f"{k} {p0:.3f} -> +2C {p1:.3f} (x{p1/p0:.2f})")
    # weather contrast between periods for starts: mean vpd_mean_30d_anom / tmax_mean_30d_anom
    line.append(f"mean anomalies at starts: vpd30 {X.vpd_mean_30d_anom.mean():+.2f} tmax30 {X.tmax_mean_30d_anom.mean():+.2f}")
    print("  ".join(line))
