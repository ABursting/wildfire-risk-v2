"""Audit 2 evaluation checks on cached predictions (prep.py).

1. reproduce metrics.csv point estimates
2. raw vs isotonic AUC (ties), isotonic tail: number of levels, rows in the top steps
3. per-year ROC-AUC (all days / fire season): model vs best benchmark, paired
4. within-cell (temporal) discrimination: AUC stratified by cell, fire season
5. fair probability comparison: benchmarks recalibrated on validation the same way (isotonic),
   Brier skill and log-likelihood skill on test
6. per-year calibration ratio (where does CA over-prediction come from?)
7. tail calibration on test (top 1 %, 0.1 %)
usage: python eval_checks.py <region>
"""
import sys, warnings
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from sklearn.isotonic import IsotonicRegression
warnings.filterwarnings("ignore")
region = sys.argv[1]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
season = {"california": [6, 7, 8, 9, 10], "southeast": [2, 3, 4, 10, 11]}[region]
va = pd.read_parquet(f"{C}/meta_validate.parquet"); te = pd.read_parquet(f"{C}/meta_test.parquet")
models = ["p_erc", "p_clim", "p_ercclim", "p_logistic_main", "p_random_forest_main", "p_hgb_main", "p_hgb_weather_unconstrained"]
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)

print("== 1. reproduce point estimates (test, all days)")
for m in models:
    print(f"  {m:32s} ROC {roc_auc_score(te.start, te[m]):.4f}  PR {average_precision_score(te.start, te[m]):.4f}  calib {te[m].mean()/te.start.mean():.3f}")

print("\n== 2. isotonic ties: raw vs calibrated ROC-AUC (test)")
for name in ["hgb_main", "random_forest_main", "logistic_main"]:
    r, c = te[f"raw_{name}"], te[f"p_{name}"]
    print(f"  {name:20s} raw {roc_auc_score(te.start, r):.4f} calibrated {roc_auc_score(te.start, c):.4f}  unique calibrated values {c.nunique()}")
# isotonic top tail: validation rows/positives in each of the top levels
p = va["p_hgb_main"]; levels = np.sort(p.unique())[::-1][:6]
print("  hgb_main isotonic top levels on VALIDATION (level, rows, positives):")
for lv in levels:
    s = p == lv
    print(f"    {lv:.4f}  rows {s.sum():6d}  pos {int(va.start[s].sum())}")
pt = te["p_hgb_main"]
print("  test rows at those levels:", [(round(lv, 4), int((pt == lv).sum()), int(te.start[pt == lv].sum())) for lv in levels])
print(f"  max raw score validate {va.raw_hgb_main.max():.4f}, test {te.raw_hgb_main.max():.4f}; test rows above validation max raw: {(te.raw_hgb_main > va.raw_hgb_main.max()).sum()}")

def auc(y, p):
    return roc_auc_score(y, p) if 0 < y.sum() < len(y) else np.nan

print("\n== 3. per-year ROC-AUC, model vs strongest benchmark (paired)")
rows = []
for split, d in (("validate", va), ("test", te)):
    for yr, g in d.groupby("year"):
        gs = g[g.month.isin(season)]
        rows.append({"split": split, "year": yr, "n_pos": int(g.start.sum()),
                     "hgb_all": auc(g.start, g.p_hgb_main), "ercclim_all": auc(g.start, g.p_ercclim), "clim_all": auc(g.start, g.p_clim),
                     "hgb_season": auc(gs.start, gs.p_hgb_main), "ercclim_season": auc(gs.start, gs.p_ercclim), "clim_season": auc(gs.start, gs.p_clim),
                     "erc_season": auc(gs.start, gs.p_erc), "wx_free_season": auc(gs.start, gs.p_hgb_weather_unconstrained)})
py = pd.DataFrame(rows)
py["best_bench_season"] = py[["ercclim_season", "clim_season"]].max(axis=1)
py["gain_season"] = py.hgb_season - py.best_bench_season
print(py.round(3).to_string(index=False))
print("  years where hgb beats best benchmark in fire season:", int((py.gain_season > 0).sum()), "of", len(py))

print("\n== 4. within-cell temporal discrimination, fire season (AUC per cell, positive-weighted mean)")
def strat_auc(d, col):
    vals, wts = [], []
    for c, g in d.groupby("cell"):
        k = int(g.start.sum())
        if 0 < k < len(g):
            vals.append(roc_auc_score(g.start, g[col])); wts.append(k)
    return np.average(vals, weights=wts), len(vals)
for split, d in (("validate", va), ("test", te)):
    ds = d[d.month.isin(season)]
    out = {m: strat_auc(ds, m)[0] for m in ["p_erc", "p_clim", "p_ercclim", "p_hgb_main", "p_hgb_weather_unconstrained", "p_logistic_main", "p_random_forest_main", "raw_hgb_main"]}
    print(f"  {split}: " + "  ".join(f"{k}={v:.3f}" for k, v in out.items()), " cells:", strat_auc(ds, "p_erc")[1])
    # within cell AND month: removes seasonal timing inside the fire season too
    ds = ds.assign(cm=ds.cell.astype(str) + "_" + ds.month.astype(str))
    def strat2(col):
        vals, wts = [], []
        for c, g in ds.groupby("cm"):
            k = int(g.start.sum())
            if 0 < k < len(g):
                vals.append(roc_auc_score(g.start, g[col])); wts.append(k)
        return np.average(vals, weights=wts)
    print(f"  {split} within cell x month: " + "  ".join(f"{m}={strat2(m):.3f}" for m in ["p_erc", "p_ercclim", "p_hgb_main", "p_hgb_weather_unconstrained"]))

print("\n== 5. fair probability comparison: every score recalibrated on validation with isotonic")
def ll(y, p):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
ref_te_raw = te["p_clim"].to_numpy()
iso_clim = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(va.p_clim, va.start)
ref_te_cal = iso_clim.predict(te.p_clim)
# simplest recalibration of climatology: scale by validation observed/predicted
ref_te_scaled = te.p_clim.to_numpy() * va.start.mean() / va.p_clim.mean()
y = te.start.to_numpy()
res = []
for m in models:
    pr = te[m].to_numpy()
    if m in ("p_erc", "p_clim", "p_ercclim"):
        pr_cal = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(va[m], va.start).predict(te[m])
    else:
        pr_cal = pr
    for label, ref in (("clim as published", ref_te_raw), ("clim scaled to val rate", ref_te_scaled), ("clim isotonic on val", ref_te_cal)):
        res.append({"model": m, "reference": label,
                    "BSS_published_probs": 1 - brier_score_loss(y, pr) / brier_score_loss(y, ref),
                    "BSS_after_val_recal": 1 - brier_score_loss(y, pr_cal) / brier_score_loss(y, ref),
                    "LL_skill_after_val_recal": 1 - ll(y, pr_cal) / ll(y, ref)})
res = pd.DataFrame(res)
print(res.round(5).to_string(index=False))
# season subset
s = te.month.isin(season).to_numpy()
print("  fire season, log-likelihood skill vs climatology scaled to val rate:")
for m in ["p_ercclim", "p_hgb_main"]:
    pr = te[m].to_numpy()
    if m == "p_ercclim":
        pr = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(va[m], va.start).predict(te[m])
    print(f"    {m}: {1 - ll(y[s], pr[s]) / ll(y[s], ref_te_scaled[s]):.4f}")

print("\n== 6. calibration ratio by year (test), hgb_main and climatology")
g = te.groupby("year").agg(obs=("start", "sum"), hgb=("p_hgb_main", "sum"), clim=("p_clim", "sum"), ercclim=("p_ercclim", "sum"))
g["hgb_ratio"] = g.hgb / g.obs; g["clim_ratio"] = g.clim / g.obs
print(g.round(2).to_string())
g = va.groupby("year").agg(obs=("start", "sum"), hgb=("p_hgb_main", "sum"), clim=("p_clim", "sum"))
g["hgb_ratio"] = g.hgb / g.obs
print(g.round(2).to_string())

print("\n== 7. tail calibration, hgb_main (test)")
for q in (0.99, 0.999, 0.9999):
    thr = te.p_hgb_main.quantile(q); sel = te.p_hgb_main >= thr
    print(f"  top {100*(1-q):.2f}%: rows {sel.sum()}, mean pred {te.p_hgb_main[sel].mean():.4f}, observed {te.start[sel].mean():.4f}")
    sel = va.p_hgb_main >= va.p_hgb_main.quantile(q)
    print(f"     (validation, in-sample for the calibrator) mean pred {va.p_hgb_main[sel].mean():.4f}, observed {va.start[sel].mean():.4f}")
py.to_csv(f"{C}/per_year_auc.csv", index=False)
