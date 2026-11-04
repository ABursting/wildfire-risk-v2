"""Audit 2 misc checks.
(a) metrics.csv rows whose point estimate lies outside its own 90 % bootstrap interval
(b) PR-AUC / Brier on the full test set vs on the 5 % negative subsample the bootstrap uses
(c) share of large-fire days in the top 10 % riskiest cell-days
(d) ties from isotonic calibration vs a per-cell 95th-percentile 'extreme' threshold (strain index)
(e) warming series +1..+5 degC (VPD x1.065 per degC): does the response saturate? raw vs calibrated
usage: python misc_checks.py <region> <model_file>
"""
import sys, warnings
import numpy as np, pandas as pd, joblib
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/user/wildfire-risk-v2/src"); sys.dont_write_bytecode = True
from wildfire import train
region, mfile = sys.argv[1], sys.argv[2]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
season = {"california": [6, 7, 8, 9, 10], "southeast": [2, 3, 4, 10, 11]}[region]
met = pd.read_csv(f"/home/user/wildfire-risk-v2/data/published/{region}/milestone3/metrics.csv")
out = []
for m in ("roc_auc", "pr_auc", "bss_vs_ref"):
    bad = met[(met[m] < met[f"{m}_lo"] - 1e-12) | (met[m] > met[f"{m}_hi"] + 1e-12)]
    out.append(f"{m}: {len(bad)} of {len(met)} rows outside")
print("(a)", "; ".join(out))
te = pd.read_parquet(f"{C}/meta_test.parquet")
y = te.start.to_numpy()
rng = np.random.default_rng(0)
print("(b) full vs 5 % negative subsample (weighted), hgb_main test:")
for seed in range(3):
    r = np.random.default_rng(seed)
    keep = (y == 1) | (r.random(y.size) < 0.05)
    w = np.where(y == 1, 1.0, 20.0)[keep]
    p = te.p_hgb_main.to_numpy()
    print(f"   seed {seed}: AP sub {average_precision_score(y[keep], p[keep], sample_weight=w):.4f} vs full {average_precision_score(y, p):.4f};"
          f" ROC sub {roc_auc_score(y[keep], p[keep], sample_weight=w):.4f} vs full {roc_auc_score(y, p):.4f}")
for col in ("p_hgb_main", "raw_hgb_main", "p_ercclim"):
    thr = te[col].quantile(0.9)
    print(f"(c) {col}: share of fire days in top 10 % (>= p90): {te.start[te[col] >= thr].sum() / y.sum():.3f};"
          f" strictly above p90: {te.start[te[col] > thr].sum() / y.sum():.3f}; rows >= p90: {(te[col] >= thr).mean():.3f}")
s = te[te.month.isin(season)]
for col in ("p_hgb_main", "raw_hgb_main"):
    p95 = s.groupby("cell")[col].transform(lambda v: v.quantile(0.95))
    ge = (s[col] >= p95).groupby(s.cell).mean()
    nun = s.groupby("cell")[col].nunique()
    print(f"(d) {col}: per-cell share of fire-season days >= own p95: median {ge.median():.3f}, 5-95 % range {ge.quantile(0.05):.3f}-{ge.quantile(0.95):.3f};"
          f" distinct values per cell: median {nun.median():.0f}")
# (e)
b = joblib.load(f"/home/user/wildfire-risk-v2/models/{region}/{mfile}")
X = pd.read_parquet(f"{C}/X_validate.parquet"); m = pd.read_parquet(f"{C}/meta_validate.parquet")
st = np.load(f"{C}/anom_stats.npz")
idx = np.flatnonzero(m.month.isin(season).to_numpy())
idx = rng.choice(idx, size=min(200_000, idx.size), replace=False)
X = X.iloc[idx].reset_index(drop=True); m = m.iloc[idx].reset_index(drop=True)
cell = m.cell.to_numpy(); mon = m.month.to_numpy() - 1
print("(e) warming series: mean risk ratio vs baseline (raw / calibrated); share of rows above the training max of tmax_mean_30d_anom")
trX = pd.read_parquet(f"{C}/X_train.parquet", columns=["tmax_mean_30d", "tmax_mean_30d_anom", "vpd_mean_30d", "vpd_mean_30d_anom", "vpd_anom"])
for name in ("hgb_main", "logistic_main", "random_forest_main"):
    model, cal, cols = b["models"][name]
    r0 = train.predict(model, X[cols]); c0 = cal(r0)
    line = []
    for k in (1, 2, 3, 4, 5):
        Y = X.copy()
        for c in ("tmax", "tmax_mean_7d", "tmax_mean_30d"):
            Y[c] = Y[c] + k
        for c in ("vpd", "vpd_mean_7d", "vpd_mean_30d"):
            Y[c] = Y[c] * 1.065 ** k
        for v in ("vpd", "vpd_mean_30d", "tmax_mean_30d"):
            Y[f"{v}_anom"] = (Y[v] - st[f"{v}_mu"][mon, cell]) / st[f"{v}_sd"][mon, cell]
        r1 = train.predict(model, Y[cols]); c1 = cal(r1)
        extra = ""
        if name == "hgb_main":
            extra = f" [anom>train max {np.mean(Y.tmax_mean_30d_anom > trX.tmax_mean_30d_anom.max()):.3f}; above cell's own train max of tmax_mean_30d_anom? n/a]"
        line.append(f"+{k}C {r1.mean()/r0.mean():.2f}/{c1.mean()/c0.mean():.2f}{extra}")
    print(f"   {name}: " + "  ".join(line))
