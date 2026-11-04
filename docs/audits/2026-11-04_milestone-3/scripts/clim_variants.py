"""Audit 2: is the climatology benchmark over-shrunk? Variants trained on 1992-2014, scored on test."""
import sys
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
region = sys.argv[1]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
season = {"california": [6, 7, 8, 9, 10], "southeast": [2, 3, 4, 10, 11]}[region]
tr = pd.read_parquet(f"{C}/meta_train.parquet", columns=["cell", "month", "start", "weight"])
te = pd.read_parquet(f"{C}/meta_test.parquet", columns=["cell", "month", "start", "p_clim", "p_hgb_main"])
n = int(max(tr.cell.max(), te.cell.max())) + 1
ev = np.zeros((n, 12)); ex = np.zeros((n, 12))
np.add.at(ev, (tr.cell, tr.month - 1), tr.start); np.add.at(ex, (tr.cell, tr.month - 1), tr.weight)
prior_m = ev.sum(0) / ex.sum(0)
cell_rate = ev.sum(1) / ex.sum(1)
# multiplicative prior: cell's annual rate (itself shrunk) x region month shape
shape = prior_m / (ev.sum() / ex.sum())
cell_rate_s = (ev.sum(1) + 1) / (ex.sum(1) + ex.sum() / ev.sum())
variants = {}
for k in (1.0, 0.25):
    a = k / prior_m
    variants[f"published-type, prior worth {k} event"] = (ev + k) / (ex + a)
for k in (1.0, 3.0):
    prior = cell_rate_s[:, None] * shape[None, :]
    a = k / prior
    variants[f"shrink to cell-rate x month-shape, {k} event"] = (ev + k) / (ex + a)
y = te.start.to_numpy(); s = te.month.isin(season).to_numpy()
print(f"{region}: published climatology test all {roc_auc_score(y, te.p_clim):.3f} season {roc_auc_score(y[s], te.p_clim[s]):.3f}; hgb {roc_auc_score(y, te.p_hgb_main):.3f} / {roc_auc_score(y[s], te.p_hgb_main[s]):.3f}")
for name, r in variants.items():
    p = r[te.cell, te.month - 1]
    print(f"  {name:45s} all {roc_auc_score(y, p):.3f} season {roc_auc_score(y[s], p[s]):.3f}")
