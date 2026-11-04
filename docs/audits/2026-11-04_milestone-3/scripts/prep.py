"""Audit 2 prep: rebuild the Milestone 3 validation/test tables for one region, score them with
the saved model bundle (read-only), and cache predictions + features to parquet in the scratchpad.

usage: python prep.py <region> <model_file>
"""
import sys, os, time, warnings
sys.path.insert(0, "/home/user/wildfire-risk-v2/src")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
import numpy as np, pandas as pd, joblib
from wildfire.config import load_config
from wildfire import dataset as dsm, train

warnings.filterwarnings("ignore")
region, mfile = sys.argv[1], sys.argv[2]
OUT = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
os.makedirs(OUT, exist_ok=True)
t0 = time.time()
config = load_config(region)
mcfg = config["model"]
data = dsm.load_region(config)
print("loaded", time.time() - t0, flush=True)
b = joblib.load(f"/home/user/wildfire-risk-v2/models/{region}/{mfile}")
med = b["medians"]
n_cells = len(data.cells)
# training table exactly as in run_region (same seed) -> for the climatology and a check of medians
Xtr, mtr = dsm.table(data, "train", "main", neg_fraction=mcfg["negative_sample_fraction"], seed=mcfg["random_state"])
assert np.allclose(Xtr.median().values, med.values, equal_nan=True), "medians differ"
clim = b["benchmarks"]["climatology"]
for split in ("validate", "test"):
    X, m = dsm.table(data, split, "main")
    X = train.impute(X, med)
    m = m.copy()
    m["p_clim"] = clim[m["cell"].to_numpy(), m["month"].to_numpy() - 1]
    erc = np.nan_to_num(m["erc_pct"].to_numpy(), nan=50.0)[:, None] / 100
    m["p_erc"] = b["benchmarks"]["erc"].predict_proba(erc)[:, 1]
    both = np.column_stack([train.logit(m["p_clim"].to_numpy()), erc[:, 0]])
    m["p_ercclim"] = b["benchmarks"]["erc+climatology"].predict_proba(both)[:, 1]
    for name, (model, cal, cols) in b["models"].items():
        raw = train.predict(model, X[cols])
        m[f"raw_{name}"] = raw.astype("float32")
        m[f"p_{name}"] = cal(raw).astype("float32")
    X.astype("float32").to_parquet(f"{OUT}/X_{split}.parquet")
    m.to_parquet(f"{OUT}/meta_{split}.parquet")
    print(split, len(m), time.time() - t0, flush=True)
# training table (sampled) for the size stage and the perturbation tests
Xtr = train.impute(Xtr, med)
Xtr.astype("float32").to_parquet(f"{OUT}/X_train.parquet")
mtr.to_parquet(f"{OUT}/meta_train.parquet")
# full-train positives (every positive is in the sampled table already)
data.cells.to_csv(f"{OUT}/cells.csv", index=False)
# anomaly reference stats (per cell x month) for perturbation tests
train_rows = data.period == "train"
months = data.dates.month.to_numpy()
stats = {}
for v in dsm.ANOMALY_OF:
    x = data.columns[v]
    mu = np.full((12, n_cells), np.nan, dtype="float32"); sd = np.full((12, n_cells), np.nan, dtype="float32")
    for mo in range(1, 13):
        ref = x[train_rows & (months == mo)]
        mu_m = np.nanmean(ref, axis=0); sd_m = np.nanstd(ref, axis=0)
        floor = 0.05 * np.nanmax(sd_m)
        sd_m = np.maximum(np.nan_to_num(sd_m, nan=floor), max(floor, 1e-6))
        mu[mo - 1] = mu_m; sd[mo - 1] = sd_m
    stats[f"{v}_mu"] = mu; stats[f"{v}_sd"] = sd
np.savez(f"{OUT}/anom_stats.npz", **stats)
print("done", time.time() - t0)
