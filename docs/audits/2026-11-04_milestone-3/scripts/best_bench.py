"""Audit 2: strongest simple benchmark = logistic on [logit(cell-rate x month-shape climatology), ERC
relative to cell-month (z, z^2), ERC pct, ERC pct^2]; fitted on 1992-2014, isotonic-recalibrated on
2015-2019 like the ML models; ROC on test + per-year fire-season gains of hgb_main."""
import sys, warnings
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
warnings.filterwarnings("ignore")
region = sys.argv[1]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
season = {"california": [6, 7, 8, 9, 10], "southeast": [2, 3, 4, 10, 11]}[region]
cols = ["cell", "month", "year", "start", "weight", "erc_pct"]
tr = pd.read_parquet(f"{C}/meta_train.parquet", columns=cols)
va = pd.read_parquet(f"{C}/meta_validate.parquet", columns=cols + ["p_hgb_main", "p_clim"])
te = pd.read_parquet(f"{C}/meta_test.parquet", columns=cols + ["p_hgb_main", "p_clim"])
n = int(max(tr.cell.max(), te.cell.max())) + 1
ev = np.zeros((n, 12)); ex = np.zeros((n, 12))
np.add.at(ev, (tr.cell, tr.month - 1), tr.start); np.add.at(ex, (tr.cell, tr.month - 1), tr.weight)
shape = (ev.sum(0) / ex.sum(0)) / (ev.sum() / ex.sum())
cell_rate_s = (ev.sum(1) + 1) / (ex.sum(1) + ex.sum() / ev.sum())
prior = cell_rate_s[:, None] * shape[None, :]
clim = (ev + 3.0) / (ex + 3.0 / prior)
e = np.nan_to_num(tr.erc_pct, nan=50.0)
d = tr.assign(e=e)
mu = d.groupby(["cell", "month"]).apply(lambda x: np.average(x.e, weights=x.weight))
sd = d.groupby(["cell", "month"]).apply(lambda x: np.sqrt(np.average((x.e - np.average(x.e, weights=x.weight)) ** 2, weights=x.weight))).clip(lower=2)
def F(m):
    e = np.nan_to_num(m.erc_pct.to_numpy(), nan=50.0); key = pd.MultiIndex.from_arrays([m.cell, m.month])
    z = np.clip((e - mu.reindex(key).fillna(50).to_numpy()) / sd.reindex(key).fillna(20).to_numpy(), -5, 5)
    p = np.clip(clim[m.cell, m.month - 1], 1e-7, 1)
    return np.column_stack([np.log(p / (1 - p)), z, z ** 2, e / 100, (e / 100) ** 2])
lr = LogisticRegression(C=1.0, max_iter=3000).fit(F(tr), tr.start, sample_weight=tr.weight)
iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(lr.predict_proba(F(va))[:, 1], va.start)
pt = iso.predict(lr.predict_proba(F(te))[:, 1])
y = te.start.to_numpy(); s = te.month.isin(season).to_numpy()
ref = te.p_clim.to_numpy() * va.start.mean() / va.p_clim.mean()
print(f"{region}: strong benchmark test ROC all {roc_auc_score(y, pt):.3f} season {roc_auc_score(y[s], pt[s]):.3f} | hgb_main {roc_auc_score(y, te.p_hgb_main):.3f} / {roc_auc_score(y[s], te.p_hgb_main[s]):.3f}")
print(f"   Brier skill vs published climatology rescaled to val rate: strong benchmark {1-brier_score_loss(y, pt)/brier_score_loss(y, ref):.5f}, hgb {1-brier_score_loss(y, te.p_hgb_main)/brier_score_loss(y, ref):.5f}")
gains = []
for yr, g in te.assign(pb=pt)[s].groupby("year"):
    gains.append(roc_auc_score(g.start, g.p_hgb_main) - roc_auc_score(g.start, g.pb))
print("   per-year fire-season ROC gain of hgb over strong benchmark (test):", np.round(gains, 3))
