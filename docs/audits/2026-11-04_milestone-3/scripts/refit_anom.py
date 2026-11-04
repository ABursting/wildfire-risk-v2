"""Audit 2 small re-fit (California, HGB only): does replacing the calendar-month anomaly reference
with a smooth day-of-year reference (31-day circular window, training years) change skill?
Also a variant with temperature features unconstrained. Nothing in the repo is written.
"""
import sys, time, warnings
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/user/wildfire-risk-v2/src"); sys.dont_write_bytecode = True
from wildfire.config import load_config
from wildfire import dataset as dsm, train
region = sys.argv[1] if len(sys.argv) > 1 else "california"
config = load_config(region); mcfg = config["model"]
season = config["region"]["fire_season_months"]
t0 = time.time()
data = dsm.load_region(config)
print("loaded", round(time.time() - t0), flush=True)
dates = data.dates; doy = np.minimum(dates.dayofyear.to_numpy(), 365) - 1
train_rows = data.period == "train"

def smooth_anom(x):
    n_cells = x.shape[1]
    s = np.zeros((365, n_cells)); s2 = np.zeros((365, n_cells)); c = np.zeros((365, n_cells))
    xt = x[train_rows]; dt = doy[train_rows]; ok = np.isfinite(xt)
    np.add.at(s, dt, np.where(ok, xt, 0)); np.add.at(s2, dt, np.where(ok, xt * xt, 0)); np.add.at(c, dt, ok)
    k = np.ones(31)
    def circ(a):
        ext = np.concatenate([a[-15:], a, a[:15]])
        return np.apply_along_axis(lambda v: np.convolve(v, k, mode="valid"), 0, ext)
    S, S2, Cn = circ(s), circ(s2), circ(c)
    mu = S / np.maximum(Cn, 1); sd = np.sqrt(np.maximum(S2 / np.maximum(Cn, 1) - mu ** 2, 0))
    floor = 0.05 * np.nanmax(sd, axis=1, keepdims=True)
    sd = np.maximum(sd, np.maximum(floor, 1e-6))
    return ((x - mu[doy]) / sd[doy]).astype("float32")

def fit_eval(tag, monotone=None):
    Xtr, mtr = dsm.table(data, "train", "main", neg_fraction=mcfg["negative_sample_fraction"], seed=mcfg["random_state"])
    Xva, mva = dsm.table(data, "validate", "main"); Xte, mte = dsm.table(data, "test", "main")
    med = Xtr.median(); Xtr, Xva, Xte = (train.impute(x, med) for x in (Xtr, Xva, Xte))
    cols = dsm.FEATURE_SETS["main"]
    model = train.make_model("hgb", cols, mcfg)
    if monotone is not None:
        model.set_params(monotonic_cst=monotone)
    model = train.fit_model(model, Xtr[cols], mtr.start.to_numpy(), mtr.weight.to_numpy())
    cal = train.make_calibrator("isotonic").fit(train.predict(model, Xva[cols]), mva.start.to_numpy())
    p = cal(train.predict(model, Xte[cols]))
    s = mte.month.isin(season).to_numpy()
    d = mte[s].assign(p=p[s])
    vals, w = [], []
    for c_, g in d.groupby("cell"):
        k = int(g.start.sum())
        if 0 < k < len(g):
            vals.append(roc_auc_score(g.start, g.p)); w.append(k)
    pv = cal(train.predict(model, Xva[cols])); sv = mva.month.isin(season).to_numpy()
    print(f"{tag}: iters {model.n_iter_}; VAL all {roc_auc_score(mva.start, pv):.4f} season {roc_auc_score(mva.start[sv], pv[sv]):.4f} | "
          f"TEST all {roc_auc_score(mte.start, p):.4f} season {roc_auc_score(mte.start[s], p[s]):.4f} within-cell season {np.average(vals, weights=w):.4f}"
          f" | {round(time.time() - t0)} s", flush=True)

fit_eval("A published setup (refit)")
mono = [dsm.MONOTONIC.get(c, 0) if not c.startswith("tmax") else 0 for c in dsm.FEATURE_SETS["main"]]
fit_eval("B temperature features unconstrained", monotone=mono)
for v in dsm.ANOMALY_OF:
    data.columns[f"{v}_anom"] = smooth_anom(data.columns[v])
fit_eval("C smooth day-of-year anomaly reference")
