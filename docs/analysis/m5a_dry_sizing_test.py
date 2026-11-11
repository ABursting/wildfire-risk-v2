# One-off analysis (owner decision 2b). Run from the repo root: python docs/analysis/m5a_dry_sizing_test.py <out_dir>
"""Owner decision 2b (2026-11-10): does the dry-spell safeguard inflate California's projected
increase? Fit the temperature-free model on 1992-2024 with the dry_streak and 30-day VPD
safeguards switched off (all others kept), score the real projected weather (QDM, all six
climate models), and compare its changes with the standard temperature-free model."""
import sys, logging, joblib, numpy as np, pandas as pd
from pathlib import Path
sys.path.insert(0, "src")
from wildfire import projections as pj, dataset as dsm, train as tr
from wildfire.config import load_config
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("drytest")
OUT = Path(sys.argv[1]); OUT.mkdir(exist_ok=True)
RELEASED = ["dry_streak", "vpd_mean_30d", "vpd_mean_30d_anom"]
config = load_config("california")
config["projections"]["bias_methods"] = ["qdm"]; config["projections"]["raw_sign_check"] = None
bundle = joblib.load(config["paths"]["models"] / "milestone5a_v1.joblib")
mcfg = config["model"]; fs = bundle["feature_set"]; cols = dsm.FEATURE_SETS[fs]
data = dsm.load_region(config, greenup=True)
parts = [dsm.table(data, p, "main_gsi", neg_fraction=mcfg["negative_sample_fraction"], seed=mcfg["random_state"] + i)
         for i, p in enumerate(("train", "validate", "test"))]
X = pd.concat([p[0] for p in parts], ignore_index=True); meta = pd.concat([p[1] for p in parts], ignore_index=True)
Xi = tr.impute(X, X.median())
model = tr.make_model("hgb", cols, mcfg)
cst = list(model.get_params()["monotonic_cst"])
for f in RELEASED:
    if f in cols: cst[cols.index(f)] = 0
model.set_params(monotonic_cst=cst)
model = tr.fit_model(model, Xi[cols], meta["start"].to_numpy(), meta["weight"].to_numpy())
log.info("fitted variant, %d iterations; released %s", model.n_iter_, [f for f in RELEASED if f in cols])
del data, parts, X, Xi, meta
b2 = dict(bundle); b2["models"] = {"tfree": bundle["models"]["tfree"], "tfree_nodry": (model, cols)}
joblib.dump(b2, OUT / "bundle.joblib")
ctx = pj.observed_context(config); ctx["obs_t"], ctx["obs"] = pj.obs_cells(config)
ctx["data"].columns.clear()
yearly = []
for m in [x["name"] for x in config["climate"]["models"]]:
    res = pj.project_model(config, ctx, b2, m, OUT, OUT / "risk", config["projections"]["cell_chunks"])
    yearly += res["yearly"]
    joblib.dump(yearly, OUT / "yearly.joblib")
    log.info("%s done", m)
changes, _ = pj.change_tables(config, yearly)
changes.to_csv(OUT / "changes.csv", index=False)
pj.ensemble_summary(changes).to_csv(OUT / "ensemble_summary.csv", index=False)
log.info("DONE")
