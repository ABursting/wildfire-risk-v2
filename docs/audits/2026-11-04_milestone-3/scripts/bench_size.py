"""Audit 2: (a) a better-specified ERC + climatology benchmark (ERC relative to the cell-month),
(b) size-stage decomposition: location mix vs weather, per-year predicted vs observed share,
(c) annual-count tracking (interannual variability) of the ignition model.
usage: python bench_size.py <region> <model_file>
"""
import sys, warnings
import numpy as np, pandas as pd, joblib
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/user/wildfire-risk-v2/src"); sys.dont_write_bytecode = True
from wildfire import dataset as dsm
region, mfile = sys.argv[1], sys.argv[2]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
season = {"california": [6, 7, 8, 9, 10], "southeast": [2, 3, 4, 10, 11]}[region]
b = joblib.load(f"/home/user/wildfire-risk-v2/models/{region}/{mfile}")
mtr = pd.read_parquet(f"{C}/meta_train.parquet"); va = pd.read_parquet(f"{C}/meta_validate.parquet"); te = pd.read_parquet(f"{C}/meta_test.parquet")
clim = b["benchmarks"]["climatology"]
mtr["p_clim"] = clim[mtr.cell.to_numpy(), mtr.month.to_numpy() - 1]

def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))

print("== (a) ERC relative to its cell-month (Preisler-style) + climatology benchmark")
d = mtr.assign(e=np.nan_to_num(mtr.erc_pct, nan=50.0))
w = d.weight
g = d.groupby(["cell", "month"])
mu = g.apply(lambda x: np.average(x.e, weights=x.weight))
sd = g.apply(lambda x: np.sqrt(np.average((x.e - np.average(x.e, weights=x.weight)) ** 2, weights=x.weight)))
sd = sd.clip(lower=2.0)
def feats(m):
    e = np.nan_to_num(m.erc_pct.to_numpy(), nan=50.0)
    key = pd.MultiIndex.from_arrays([m.cell, m.month])
    z = (e - mu.reindex(key).fillna(50).to_numpy()) / sd.reindex(key).fillna(20).to_numpy()
    z = np.clip(z, -5, 5)
    return np.column_stack([logit(m.p_clim.to_numpy()), z, z ** 2, e / 100, (e / 100) ** 2])
lr = LogisticRegression(C=1.0, max_iter=3000).fit(feats(mtr), mtr.start, sample_weight=mtr.weight)
print("  coefs [logit clim, z, z^2, erc, erc^2]:", np.round(lr.coef_, 3))
pv, pt = lr.predict_proba(feats(va))[:, 1], lr.predict_proba(feats(te))[:, 1]
s_va, s_te = va.month.isin(season).to_numpy(), te.month.isin(season).to_numpy()
for name, a, bb in (("published erc+clim", va.p_ercclim, te.p_ercclim), ("ERC-in-cell-month + clim", pv, pt), ("hgb_main", va.p_hgb_main, te.p_hgb_main)):
    print(f"  {name:26s} val all {roc_auc_score(va.start, a):.3f} season {roc_auc_score(va.start[s_va], np.asarray(a)[s_va]):.3f} | "
          f"test all {roc_auc_score(te.start, bb):.3f} season {roc_auc_score(te.start[s_te], np.asarray(bb)[s_te]):.3f}")

print("\n== (c) annual counts: predicted (hgb_main, calibrated) vs observed, fire season")
rows = []
for split, dd in (("validate", va), ("test", te)):
    s = dd[dd.month.isin(season)]
    gg = s.groupby("year").agg(obs=("start", "sum"), hgb=("p_hgb_main", "sum"), wx=("p_hgb_weather_unconstrained", "sum"), clim=("p_clim", "sum"))
    gg["split"] = split; rows.append(gg)
ann = pd.concat(rows)
print(ann.round(1).to_string())
print(f"  corr(obs, hgb) = {np.corrcoef(ann.obs, ann.hgb)[0,1]:.2f}; corr(obs, weather-only) = {np.corrcoef(ann.obs, ann.wx)[0,1]:.2f}")
print(f"  CV of annual counts: observed {ann.obs.std()/ann.obs.mean():.2f}, hgb {ann.hgb.std()/ann.hgb.mean():.2f}, weather-only {ann.wx.std()/ann.wx.mean():.2f}")
slope = np.polyfit(np.log(ann.hgb), np.log(ann.obs), 1)[0]
print(f"  log-log slope obs ~ pred (1 = right sensitivity, >1 = model under-responds): {slope:.2f}")

print("\n== (b) size stage")
Xtr = pd.read_parquet(f"{C}/X_train.parquet"); Xva = pd.read_parquet(f"{C}/X_validate.parquet"); Xte = pd.read_parquet(f"{C}/X_test.parquet")
P = {}
for split, X, m in (("train", Xtr, mtr), ("validate", Xva, va), ("test", Xte, te)):
    pos = (m.start == 1).to_numpy()
    P[split] = (X[pos].reset_index(drop=True), m[pos].reset_index(drop=True))
ytr = P["train"][1].big.to_numpy()
static_cols = dsm.STATIC
lr_s = LogisticRegression(C=1.0, max_iter=3000)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
lr_s = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000)).fit(P["train"][0][static_cols], ytr)
out = []
for split in ("train", "validate", "test"):
    X, m = P[split]
    r = {"split": split, "n": len(m), "obs_share": m.big.mean()}
    for k, (model, cols) in b["size_stage"].items():
        r[f"pred_{k}"] = model.predict_proba(X[cols])[:, 1].mean()
    r["pred_static_only"] = lr_s.predict_proba(X[static_cols])[:, 1].mean()
    out.append(r)
print(pd.DataFrame(out).round(4).to_string(index=False))
# per year (val+test)
rows = []
for split in ("validate", "test"):
    X, m = P[split]
    ph = b["size_stage"]["hgb"][0].predict_proba(X[b["size_stage"]["hgb"][1]])[:, 1]
    pl = b["size_stage"]["logistic"][0].predict_proba(X[b["size_stage"]["logistic"][1]])[:, 1]
    ps = lr_s.predict_proba(X[static_cols])[:, 1]
    df = m.assign(ph=ph, pl=pl, ps=ps).groupby("year").agg(n=("big", "size"), big=("big", "sum"), obs=("big", "mean"), hgb=("ph", "mean"), logistic=("pl", "mean"), static=("ps", "mean"))
    rows.append(df)
py = pd.concat(rows); print(py.round(3).to_string())
# year-block bootstrap of the test observed share and the (logistic - train) predicted rise
X, m = P["test"]
pl = b["size_stage"]["logistic"][0].predict_proba(X[b["size_stage"]["logistic"][1]])[:, 1]
rng = np.random.default_rng(0); yrs = m.year.unique(); idx = {y: np.flatnonzero(m.year == y) for y in yrs}
bo, bp = [], []
for _ in range(2000):
    pick = np.concatenate([idx[y] for y in rng.choice(yrs, len(yrs))])
    bo.append(m.big.to_numpy()[pick].mean()); bp.append(pl[pick].mean())
print(f"  test observed share 90% year-bootstrap: {np.quantile(bo, [0.05, 0.95]).round(3)}; logistic predicted: {np.quantile(bp, [0.05, 0.95]).round(3)}")
