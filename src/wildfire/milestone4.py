"""Milestone 4: validation and interpretation.

Five parts, each writing plain tables (``scripts/milestone4.py`` saves them):

1. **Models and the green-up test** (``fit_models``, ``model_metrics``, ``warming_test``).
   The primary model (``hgb_main``, Milestone 3 spec) is refitted, together with
   - its temperature-constrained variant (owner decision J);
   - the same two with the Growing Season Index added (``*_gsi``; audit 2, finding 2.4);
   - a fully unconstrained version (``hgb_main_unconstrained``), whose effect directions show
     what the data says on its own (in the constrained models the directions are forced).
   The warming test asks whether green-up narrows the temperature range (finding 2.9).
2. **Spatial-block cross-validation** (``spatial_cv``): blocks of cells are held out entirely,
   so the model can't use having seen that place (audit 2, finding 2.8b).
3. **Interpretation** (``grouped_importance``, ``ale_table``, ``shap_summary``):
   grouped permutation importance, accumulated local effects (ALE; Apley & Zhu 2020) and SHAP
   values, rather than partial dependence, because the inputs are correlated.
4. **Fire size with weather after discovery** (``size_after_discovery``; owner decision H).
5. **California vs Southeast** (``compare_regions``), assembled from the per-region tables.

All scores use years the model never trained on (validation 2015-2019, test 2020-2024).
Projections later use raw scores (owner decision G), so the warming test and the
interpretation use raw scores too; calibrated probabilities are only for skill scores.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from wildfire import dataset as dsm
from wildfire import evaluate as ev
from wildfire import phenology
from wildfire import train as tr

log = logging.getLogger(__name__)

MODEL_SPECS = {
    # name: (make_model kind, feature set). "hgb_tempc" also constrains temperature (decision J);
    # "hgb_free" has no constraints at all (it sees the main inputs plus GSI).
    "hgb_main": ("hgb", "main"),
    "hgb_main_temperature_constrained": ("hgb_tempc", "main"),
    "hgb_main_gsi": ("hgb", "main_gsi"),
    "hgb_main_gsi_temperature_constrained": ("hgb_tempc", "main_gsi"),
    "hgb_main_unconstrained": ("hgb_free", "main_gsi"),
}


# ----------------------------------------------------------------------------- data
def prepare(config: dict) -> dict:
    """Load the region with green-up, build train / validate / test tables (main_gsi columns,
    a superset of main), impute with training medians."""
    mcfg = config["model"]
    data = dsm.load_region(config, greenup=True)
    Xtr, mtr = dsm.table(data, "train", "main_gsi", neg_fraction=mcfg["negative_sample_fraction"],
                         seed=mcfg["random_state"])
    Xva, mva = dsm.table(data, "validate", "main_gsi")
    Xte, mte = dsm.table(data, "test", "main_gsi")
    medians = Xtr.median()
    Xtr, Xva, Xte = (tr.impute(x, medians) for x in (Xtr, Xva, Xte))
    return {"data": data, "Xtr": Xtr, "mtr": mtr, "Xva": Xva, "mva": mva, "Xte": Xte, "mte": mte,
            "medians": medians}


def audit_columns(data, names=("tmin", "gsi")) -> pd.DataFrame:
    """CLAUDE.md audit for new inputs: shape, time range, NaN %, min / median / max, units."""
    units = {"tmin": "degC", "gsi": "dimensionless (0-1)"}
    rows = []
    for n in names:
        x = data.columns[n]
        finite = x[np.isfinite(x)]
        rows.append({"variable": n, "shape": str(x.shape), "time_start": str(data.dates[0].date()),
                     "time_end": str(data.dates[-1].date()), "nan_pct": 100 * (1 - finite.size / x.size),
                     "min": float(finite.min()), "median": float(np.median(finite)),
                     "max": float(finite.max()), "units": units.get(n, "")})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------- 1. models
def fit_models(config: dict, P: dict) -> dict:
    mcfg = config["model"]
    fitted = {}
    for name, (kind, fset) in MODEL_SPECS.items():
        cols = dsm.FEATURE_SETS[fset]
        model = tr.fit_model(tr.make_model(kind, cols, mcfg), P["Xtr"][cols],
                             P["mtr"]["start"].to_numpy(), P["mtr"]["weight"].to_numpy())
        fitted[name] = (model, cols)
        log.info("fitted %s (%d iterations)", name, getattr(model, "n_iter_", -1))
    return fitted


def model_metrics(config: dict, P: dict, fitted: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Skill of every refitted model and the climatology benchmark, recalibrated the same way
    on the validation years (as in Milestone 3). Returns (metrics, per-year fire-season)."""
    mcfg = config["model"]
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    mva, mte = P["mva"], P["mte"]
    yv, yt = mva["start"].to_numpy(), mte["start"].to_numpy()
    clim = tr.climatology_rates(P["mtr"], len(P["data"].cells))
    raw = {"benchmark_climatology": (clim[mva["cell"], mva["month"] - 1], clim[mte["cell"], mte["month"] - 1])}
    for name, (model, cols) in fitted.items():
        raw[name] = (tr.predict(model, P["Xva"][cols]), tr.predict(model, P["Xte"][cols]))
    cal = {}
    for name, (rv, rt) in raw.items():
        c = tr.make_calibrator(mcfg["calibration"]).fit(rv, yv)
        cal[name] = (c(rv), c(rt))
    ref = cal["benchmark_climatology"]
    rows, yrows = [], []
    for name, (pv, pt) in cal.items():
        for split, meta, y, p, r in (("validate", mva, yv, pv, ref[0]), ("test", mte, yt, pt, ref[1])):
            s = meta["month"].isin(season).to_numpy()
            for subset, sel in (("all days", np.ones(len(y), bool)), ("fire season", s)):
                m = ev.point_metrics(y[sel], p[sel], p_ref=r[sel])
                rows.append({"region": region, "model": name, "split": split, "subset": subset,
                             **{k: m[k] for k in ("roc_auc", "pr_auc", "log_skill_vs_ref", "bss_vs_ref",
                                                  "base_rate", "calib_ratio")}})
            years = meta["year"].to_numpy()
            for yr in np.unique(years):
                sel = (years == yr) & s
                m = ev.point_metrics(y[sel], p[sel], p_ref=r[sel])
                yrows.append({"region": region, "model": name, "split": split, "year": int(yr),
                              "roc_auc": m["roc_auc"], "log_skill_vs_ref": m["log_skill_vs_ref"],
                              "observed": int(y[sel].sum()), "predicted": float(p[sel].sum())})
    return pd.DataFrame(rows), pd.DataFrame(yrows)


def _perturbed_columns(config: dict, data, delta_c: float, vpd_factor: float) -> dict:
    """Weather columns for a warmer climate: temperatures + delta_c, VPD x vpd_factor, the
    relative-to-normal inputs recomputed against the OBSERVED training normals, and GSI
    recomputed from the warmer Tmin and drier air."""
    doy = data.dates.dayofyear.to_numpy()
    train = data.period == "train"
    new = {}
    for v in ("vpd", "vpd_mean_7d", "vpd_mean_30d"):
        new[v] = data.columns[v] * vpd_factor
    for v in ("tmax", "tmax_mean_7d", "tmax_mean_30d", "tmin"):
        new[v] = data.columns[v] + delta_c
    for v in ("vpd", "vpd_mean_30d", "tmax_mean_30d"):
        new[f"{v}_anom"] = dsm.standardized_anomaly(new[v], doy, train, reference=data.columns[v])
    new["gsi"] = phenology.gsi(new["tmin"], new["vpd"], data.cells["lat"].to_numpy(), data.dates)
    return new


def warming_test(config: dict, P: dict, fitted: dict) -> pd.DataFrame:
    """Change in summed fire-season risk (raw scores, decision G) on 2015-2019 days for
    (a) +2 C with VPD x1.13 and (b) +2 C with VPD unchanged ("temperature only"), overall and
    by subregion. Like Milestone 3's ``warming_test.py``, plus GSI recomputed."""
    v = config["validation"]
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    data = P["data"]
    base = {k: data.columns[k] for k in data.columns}
    X0, m0 = dsm.table(data, "validate", "main_gsi", season_months=season)
    X0 = tr.impute(X0, P["medians"])
    sub = data.cells["subregion"].fillna("").to_numpy()[m0["cell"].to_numpy()]
    rows = []
    for scen, factor in (("+2C, VPD x1.13", v["warming_vpd_factor"]), ("+2C, VPD unchanged", 1.0)):
        new = _perturbed_columns(config, data, v["warming_delta_c"], factor)
        data.columns.update(new)
        try:
            X1, m1 = dsm.table(data, "validate", "main_gsi", season_months=season)
        finally:
            data.columns.clear()
            data.columns.update(base)
        assert (m1["cell"].to_numpy() == m0["cell"].to_numpy()).all()
        X1 = tr.impute(X1, P["medians"])
        for name, (model, cols) in fitted.items():
            p0, p1 = tr.predict(model, X0[cols]), tr.predict(model, X1[cols])
            rows.append({"region": region, "scenario": scen, "model": name, "subregion": "all",
                         "risk_ratio": p1.sum() / p0.sum()})
            g = pd.DataFrame({"sub": sub, "p0": p0, "p1": p1}).groupby("sub")[["p0", "p1"]].sum()
            for k, r in g.iterrows():
                rows.append({"region": region, "scenario": scen, "model": name, "subregion": k,
                             "risk_ratio": r.p1 / r.p0})
    return pd.DataFrame(rows)


def gsi_recommendation(config: dict, metrics: pd.DataFrame, warming: pd.DataFrame) -> pd.DataFrame:
    """Apply the pre-stated rule (config ``validation.gsi_skill_tolerance``), validation years
    only. It's a recommendation: adopting GSI in the primary model is the owner's decision."""
    tol = config["validation"]["gsi_skill_tolerance"]
    m = metrics[(metrics["split"] == "validate") & (metrics["subset"] == "fire season")].set_index("model")
    w = warming[(warming["subregion"] == "all") & (warming["scenario"] == "+2C, VPD x1.13")].set_index("model")["risk_ratio"]
    skill_main, skill_gsi = m.loc["hgb_main", "log_skill_vs_ref"], m.loc["hgb_main_gsi", "log_skill_vs_ref"]
    gap_main = abs(w["hgb_main_temperature_constrained"] - w["hgb_main"])
    gap_gsi = abs(w["hgb_main_gsi_temperature_constrained"] - w["hgb_main_gsi"])
    c1, c2 = skill_gsi >= skill_main - tol, gap_gsi < gap_main
    return pd.DataFrame([{
        "region": config["region"]["name"], "val_season_log_skill_main": skill_main,
        "val_season_log_skill_gsi": skill_gsi, "rule1_skill_not_worse": bool(c1),
        "warming_gap_main": gap_main, "warming_gap_gsi": gap_gsi, "rule2_gap_narrower": bool(c2),
        "recommend_gsi": bool(c1 and c2)}])


# ------------------------------------------------------------------ 2. spatial CV
def block_folds(cells: pd.DataFrame, block_deg: float, n_folds: int, seed: int) -> np.ndarray:
    """Fold number (0..n_folds-1) per cell: cells are grouped into block_deg x block_deg
    blocks and whole blocks are dealt to folds at random, balanced by cell count."""
    bi = np.floor((cells["lat"].to_numpy() + 90) / block_deg).astype(int)
    bj = np.floor((cells["lon"].to_numpy() + 180) / block_deg).astype(int)
    block = bi * 100000 + bj
    uniq, counts = np.unique(block, return_counts=True)
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(uniq))
    load = np.zeros(n_folds)
    fold_of_block = {}
    for k in order:                     # largest-remaining-gap dealing keeps folds balanced
        f = int(np.argmin(load))
        fold_of_block[uniq[k]] = f
        load[f] += counts[k]
    return np.array([fold_of_block[b] for b in block])


def spatial_cv(config: dict, P: dict, fitted: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """For each block size: hold out each fold's blocks, fit the primary model on the training
    years of the other blocks, predict 2015-2024 in the held-out blocks.

    Compared on exactly the same cell-days with:
    - the ordinary model (trained on every cell; temporal hold-out only);
    - ERC percentile (needs no training) and the region's seasonal cycle (no place info);
    - each cell's own climatology (it *has* seen the place: a reference, not a fair rival).

    Ranking (ROC-AUC) is reported pooled over folds; log-likelihood skill uses one calibrator
    per forecast fitted on the validation years and scored on the test years, against the
    region's seasonal cycle calibrated the same way.
    """
    v = config["validation"]
    mcfg = config["model"]
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    cells = P["data"].cells
    cols = dsm.FEATURE_SETS["main"]
    mtr = P["mtr"]
    ev_rows = pd.concat([P["mva"], P["mte"]], ignore_index=True)
    X_ev = pd.concat([P["Xva"], P["Xte"]], ignore_index=True)[cols]
    y = ev_rows["start"].to_numpy()
    split = np.where(ev_rows["year"].to_numpy() <= config["periods"]["validate"][1], "validate", "test")
    s = ev_rows["month"].isin(season).to_numpy()
    clim = tr.climatology_rates(mtr, len(cells))
    month = ev_rows["month"].to_numpy() - 1
    cell = ev_rows["cell"].to_numpy()
    # the region's seasonal cycle alone: rate per calendar month over all training cells
    w, yt, mt = mtr["weight"].to_numpy(), mtr["start"].to_numpy(), mtr["month"].to_numpy() - 1
    seasonal = np.bincount(mt, weights=yt, minlength=12) / np.bincount(mt, weights=w, minlength=12)
    base = {"ordinary model (all cells)": tr.predict(fitted["hgb_main"][0], X_ev),
            "benchmark_erc_percentile": np.nan_to_num(ev_rows["erc_pct"].to_numpy(), nan=50.0) / 100,
            "benchmark_regional_season": seasonal[month],
            "reference_cell_climatology (has seen the place)": clim[cell, month]}
    rows, fold_rows = [], []
    for block_deg in v["spatial_block_deg"]:
        folds = block_folds(cells, block_deg, v["spatial_folds"], mcfg["random_state"])
        p_cv = np.full(len(y), np.nan)
        tr_fold = folds[mtr["cell"].to_numpy()]
        ev_fold = folds[cell]
        for f in range(v["spatial_folds"]):
            keep = tr_fold != f
            model = tr.fit_model(tr.make_model("hgb", cols, mcfg), P["Xtr"].loc[keep, cols],
                                 yt[keep], w[keep])
            sel = ev_fold == f
            p_cv[sel] = tr.predict(model, X_ev[sel])
            for sp in ("validate", "test"):
                for subset, ss in (("all days", np.ones(len(y), bool)), ("fire season", s)):
                    m = sel & (split == sp) & ss
                    if m.sum() == 0 or y[m].min() == y[m].max():
                        continue
                    fold_rows.append({"region": region, "block_deg": block_deg, "fold": f, "split": sp,
                                      "subset": subset, "cells": int((folds == f).sum()),
                                      "positives": int(y[m].sum()),
                                      "roc_spatial_cv": roc_auc_score(y[m], p_cv[m]),
                                      "roc_ordinary": roc_auc_score(y[m], base["ordinary model (all cells)"][m])})
            log.info("spatial CV %.1f deg: fold %d done", block_deg, f)
        preds = {"spatial-block CV model": p_cv, **base}
        va = split == "validate"
        calibrated = {}
        for name, p in preds.items():
            c = tr.make_calibrator(mcfg["calibration"]).fit(p[va], y[va])
            calibrated[name] = c(p)
        ref = calibrated["benchmark_regional_season"]
        for name, p in preds.items():
            for sp in ("validate", "test"):
                for subset, ss in (("all days", np.ones(len(y), bool)), ("fire season", s)):
                    m = (split == sp) & ss
                    r = {"region": region, "block_deg": block_deg, "forecast": name, "split": sp,
                         "subset": subset, "roc_auc": roc_auc_score(y[m], p[m])}
                    if sp == "test":
                        r["log_skill_vs_regional_season"] = 1 - ev.log_loss_w(y[m], calibrated[name][m]) / ev.log_loss_w(y[m], ref[m])
                    rows.append(r)
    return pd.DataFrame(rows), pd.DataFrame(fold_rows)


# ----------------------------------------------------------- 3. interpretation
def interpretation_sample(config: dict, P: dict, seed: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Out-of-sample rows (2015-2024): every fire day plus a weighted fraction of the rest."""
    frac = config["validation"]["interpret_neg_fraction"]
    X = pd.concat([P["Xva"], P["Xte"]], ignore_index=True)
    m = pd.concat([P["mva"], P["mte"]], ignore_index=True)
    rng = np.random.default_rng(seed)
    keep = (m["start"].to_numpy() == 1) | (rng.random(len(m)) < frac)
    m = m[keep].reset_index(drop=True)
    m["weight"] = np.where(m["start"] == 1, 1.0, 1.0 / frac)
    return X[keep].reset_index(drop=True), m


def _weighted_log_loss(y, p, w):
    return ev.log_loss_w(y, p, w)


def grouped_importance(config: dict, model, cols, X: pd.DataFrame, meta: pd.DataFrame,
                       model_name: str, seed: int = 0) -> pd.DataFrame:
    """Permutation importance by group: the columns of a group are shuffled *together* (same
    row order), so within-group relationships stay intact and correlated inputs don't split
    credit. Also the coarse split all-weather vs all-place. Scored on raw scores as the drop in
    ROC-AUC and the rise in log loss (%), all days and fire season."""
    reps = config["validation"]["permutation_repeats"]
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    rng = np.random.default_rng(seed)
    y, w = meta["start"].to_numpy(), meta["weight"].to_numpy()
    groups = {g: [c for c in members if c in cols] for g, members in dsm.GROUPS.items()}
    groups = {g: c for g, c in groups.items() if c}
    groups["ALL WEATHER"] = [c for g in dsm.WEATHER_GROUPS for c in groups.get(g, [])]
    groups["ALL PLACE"] = [c for g in dsm.PLACE_GROUPS for c in groups.get(g, [])]
    Xc = X[cols]
    p0 = tr.predict(model, Xc)
    subsets = {"all days": np.ones(len(y), bool), "fire season": meta["month"].isin(season).to_numpy()}
    base = {k: (roc_auc_score(y[s], p0[s], sample_weight=w[s]), _weighted_log_loss(y[s], p0[s], w[s]))
            for k, s in subsets.items()}
    rows = []
    for g, gcols in groups.items():
        drops = {k: ([], []) for k in subsets}
        for _ in range(reps):
            Xp = Xc.copy()
            perm = rng.permutation(len(Xp))
            Xp[gcols] = Xc[gcols].to_numpy()[perm]
            p = tr.predict(model, Xp)
            for k, s in subsets.items():
                drops[k][0].append(base[k][0] - roc_auc_score(y[s], p[s], sample_weight=w[s]))
                drops[k][1].append(100 * (_weighted_log_loss(y[s], p[s], w[s]) / base[k][1] - 1))
        for k in subsets:
            rows.append({"region": region, "model": model_name, "group": g, "subset": k,
                         "n_inputs": len(gcols), "roc_drop": float(np.mean(drops[k][0])),
                         "roc_drop_sd": float(np.std(drops[k][0])),
                         "log_loss_rise_pct": float(np.mean(drops[k][1])),
                         "base_roc": base[k][0]})
    return pd.DataFrame(rows)


def ale_1d(model, X: pd.DataFrame, feature: str, w: np.ndarray, n_bins: int = 20,
           rows: np.ndarray | None = None) -> pd.DataFrame:
    """First-order accumulated local effect of ``feature`` on the model's log-odds (Apley & Zhu
    2020). Within each quantile bin, the prediction change from moving each row's value from the
    bin's lower to its upper edge, averaged (weighted) over the rows *in that bin*; then
    accumulated and centred on the weighted mean. Unlike partial dependence it only evaluates
    the model near real data, so correlated inputs don't create impossible combinations."""
    from scipy.special import logit as _logit
    Xs = X if rows is None else X.iloc[rows]
    ws = w if rows is None else w[rows]
    x = Xs[feature].to_numpy()
    edges = np.unique(np.nanquantile(x, np.linspace(0, 1, n_bins + 1)))
    if len(edges) < 3:
        return pd.DataFrame()
    b = np.clip(np.searchsorted(edges, x, side="right") - 1, 0, len(edges) - 2)
    effects, counts = [], []
    for k in range(len(edges) - 1):
        sel = b == k
        if not sel.any():
            effects.append(0.0); counts.append(0); continue
        lo, hi = Xs[sel].copy(), Xs[sel].copy()
        lo[feature], hi[feature] = edges[k], edges[k + 1]
        d = _logit(np.clip(tr.predict(model, hi), 1e-9, 1 - 1e-9)) - _logit(np.clip(tr.predict(model, lo), 1e-9, 1 - 1e-9))
        effects.append(float(np.average(d, weights=ws[sel])))
        counts.append(int(sel.sum()))
    ale = np.concatenate([[0.0], np.cumsum(effects)])
    # centre: weighted mean of the ALE at each row's bin midpoint
    mid = (ale[:-1] + ale[1:]) / 2
    ale = ale - np.average(mid[b], weights=ws)
    return pd.DataFrame({"feature": feature, "x": edges, "ale_log_odds": ale,
                         "rows_in_bin_below": [0] + counts})


# Expected direction of each input on risk, all else equal (+1 more -> riskier, -1 less risky,
# 0 = physics doesn't settle it). Used to check the fitted directions are physical.
EXPECTED = {"vpd": 1, "vpd_mean_7d": 1, "vpd_mean_30d": 1, "vpd_anom": 1, "vpd_mean_30d_anom": 1,
            "wind": 1, "wind_p95_30d": 1, "wind_p95_30d_anom": 1, "dry_streak": 1,
            "pr_sum_7d": -1, "pr_sum_30d": -1, "gsi": -1,
            "tmax": 0, "tmax_mean_7d": 0, "tmax_mean_30d": 0, "tmax_mean_30d_anom": 0,
            "pr_wateryear_to_date": 0, "pr_prev_wet_season": 0,
            "pr_wateryear_to_date_anom": 0, "pr_prev_wet_season_anom": 0}
ALE_FEATURES = ["vpd_mean_30d", "vpd", "vpd_anom", "tmax", "tmax_mean_30d", "wind", "wind_p95_30d",
                "dry_streak", "pr_sum_30d", "pr_wateryear_to_date", "pr_prev_wet_season",
                "pr_wateryear_to_date_anom", "pr_prev_wet_season_anom", "gsi"]


def ale_table(config: dict, fitted: dict, X: pd.DataFrame, meta: pd.DataFrame,
              models=("hgb_main", "hgb_main_gsi", "hgb_main_unconstrained")) -> tuple[pd.DataFrame, pd.DataFrame]:
    """ALE curves (fire season, out-of-sample rows) for key inputs and models, and a direction
    table: the ALE change from the 5th to the 95th percentile of each input, its sign, and
    whether that matches the expected physics."""
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    n_bins = config["validation"]["ale_bins"]
    s = np.flatnonzero(meta["month"].isin(season).to_numpy())
    w = meta["weight"].to_numpy()
    curves, dirs = [], []
    for name in models:
        model, cols = fitted[name]
        constrained = name != "hgb_main_unconstrained"
        mono = tr.monotonic_vector(cols, enabled=constrained, temperature="temperature_constrained" in name)
        for f in ALE_FEATURES:
            if f not in cols:
                continue
            a = ale_1d(model, X[cols], f, w, n_bins, rows=s)
            if a.empty:
                continue
            a.insert(0, "model", name); a.insert(0, "region", region)
            curves.append(a)
            x5, x95 = np.nanquantile(X[f].to_numpy()[s], [0.05, 0.95])
            ale5, ale95 = np.interp([x5, x95], a["x"], a["ale_log_odds"])
            change = ale95 - ale5
            exp = EXPECTED.get(f, 0)
            dirs.append({"region": region, "model": name, "feature": f,
                         "constrained_in_model": int(mono[cols.index(f)]),
                         "ale_change_p5_to_p95": change, "risk_ratio_p5_to_p95": float(np.exp(change)),
                         "expected_sign": exp,
                         "physical": "n/a (physics ambiguous)" if exp == 0 else bool(np.sign(change) in (exp, 0))})
    return pd.concat(curves, ignore_index=True), pd.DataFrame(dirs)


def ale_by_subregion(config: dict, fitted: dict, X: pd.DataFrame, meta: pd.DataFrame, cells: pd.DataFrame,
                     features=("pr_wateryear_to_date", "pr_prev_wet_season", "pr_wateryear_to_date_anom",
                               "pr_prev_wet_season_anom", "vpd_mean_30d", "tmax_mean_30d", "gsi"),
                     model_names=("hgb_main", "hgb_main_unconstrained"), min_fire_days: int = 30) -> pd.DataFrame:
    """The rain pathway (and dryness, temperature, green-up for comparison) by subregion:
    the ALE change from each subregion's own 5th to 95th percentile, fire season, out-of-sample
    rows. Grass-dominated places should show more seasonal rain -> more fuel -> more risk;
    forests the opposite or nothing [Likely, e.g. Littell et al. 2009]."""
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    n_bins = max(8, config["validation"]["ale_bins"] // 2)
    sub = cells["subregion"].fillna("").to_numpy()[meta["cell"].to_numpy()]
    s = meta["month"].isin(season).to_numpy()
    w = meta["weight"].to_numpy()
    y = meta["start"].to_numpy()
    rows = []
    for name in model_names:
        model, cols = fitted[name]
        for g in np.unique(sub):
            idx = np.flatnonzero(s & (sub == g))
            fires = int(y[idx].sum())
            if fires < min_fire_days:
                continue
            for f in features:
                if f not in cols:
                    continue
                a = ale_1d(model, X[cols], f, w, n_bins, rows=idx)
                if a.empty:
                    continue
                x5, x95 = np.nanquantile(X[f].to_numpy()[idx], [0.05, 0.95])
                ale5, ale95 = np.interp([x5, x95], a["x"], a["ale_log_odds"])
                rows.append({"region": region, "model": name, "subregion": g, "feature": f,
                             "fire_days": fires, "x_p5": x5, "x_p95": x95,
                             "risk_ratio_p5_to_p95": float(np.exp(ale95 - ale5))})
    return pd.DataFrame(rows)


def calendar_proxy_check(config: dict, X: pd.DataFrame, meta: pd.DataFrame) -> pd.DataFrame:
    """How much each seasonal input tracks the date within the fire season (Spearman with day
    of the water year, which starts on 1 October). ``pr_wateryear_to_date`` grows every day
    from 1 October, so part of its effect can be "later in the season" rather than "wetter
    year"; the ``_anom`` versions (relative to the same date's normal) remove that."""
    from scipy.stats import spearmanr
    season = config["region"]["fire_season_months"]
    start = config["features"]["water_year_start_month"]
    s = meta["month"].isin(season).to_numpy()
    d = pd.DatetimeIndex(meta["date"][s])
    wy_start = pd.to_datetime([f"{y if m >= start else y - 1}-{start:02d}-01" for y, m in zip(d.year, d.month)])
    day_of_wy = (d - wy_start).days.to_numpy()
    rows = []
    for c in ("pr_wateryear_to_date", "pr_wateryear_to_date_anom", "pr_prev_wet_season",
              "pr_prev_wet_season_anom", "gsi", "tmax_mean_30d", "vpd_mean_30d"):
        if c in X:
            rows.append({"region": config["region"]["name"], "feature": c,
                         "spearman_with_day_of_water_year": float(spearmanr(X[c].to_numpy()[s], day_of_wy).statistic)})
    return pd.DataFrame(rows)


def shap_summary(config: dict, model, cols, X: pd.DataFrame, meta: pd.DataFrame, model_name: str,
                 seed: int = 2) -> pd.DataFrame:
    """Mean |SHAP| (log-odds) per input and group on a weighted random sample of out-of-sample
    fire-season rows, and the Spearman correlation between each input and its SHAP value (the
    direction the model uses). SHAP splits credit among correlated inputs somewhat arbitrarily,
    so group totals are the robust number."""
    import shap
    from scipy.stats import spearmanr
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    n = config["validation"]["shap_rows"]
    s = np.flatnonzero(meta["month"].isin(season).to_numpy())
    w = meta["weight"].to_numpy()[s]
    rng = np.random.default_rng(seed)
    pick = s[rng.choice(len(s), size=min(n, len(s)), replace=False, p=w / w.sum())]
    Xs = X[cols].iloc[pick]
    sv = shap.TreeExplainer(model).shap_values(Xs)
    sv = np.asarray(sv)
    if sv.ndim == 3:
        sv = sv[..., -1]
    rows = []
    group_of = {c: g for g, members in dsm.GROUPS.items() for c in members}
    for j, c in enumerate(cols):
        x = Xs[c].to_numpy()
        rho = spearmanr(x, sv[:, j]).statistic if np.std(x) > 0 else np.nan
        rows.append({"region": region, "model": model_name, "feature": c, "group": group_of.get(c, ""),
                     "mean_abs_shap": float(np.abs(sv[:, j]).mean()), "spearman_value_vs_shap": float(rho),
                     "expected_sign": EXPECTED.get(c, np.nan)})
    out = pd.DataFrame(rows)
    out["share_of_total"] = out["mean_abs_shap"] / out["mean_abs_shap"].sum()
    return out


# ------------------------------------------------------- 4. size after discovery
def after_discovery_columns(data, days=(3, 7)) -> dict:
    """(days, cells) arrays of weather in the days *after* each date: for day t,
    - ``vpd_max_next{k}d``, ``wind_max_next{k}d``, ``tmax_max_next{k}d``: maximum over t+1..t+k;
    - ``vpd_mean_next7d``: mean over t+1..t+7;
    - ``pr_next7d``: rain over t+1..t+7 (the 7-day trailing sum on day t+7);
    - ``dry_streak_next7d``: the dry streak on day t+7 (7 or more = no >= 1 mm day since t).
    NaN where the window runs past the end of the record."""
    out = {}
    c = data.columns
    n = len(data.dates)

    def shift_max(x, k):
        res = np.full(x.shape, np.nan, dtype="float32")
        acc = np.full((n - k,) + x.shape[1:], -np.inf, dtype="float32")
        for j in range(1, k + 1):
            acc = np.fmax(acc, x[j: n - k + j])
        acc[np.isinf(acc)] = np.nan
        res[: n - k] = acc
        return res

    for k in days:
        out[f"vpd_max_next{k}d"] = shift_max(c["vpd"], k)
        out[f"wind_max_next{k}d"] = shift_max(c["wind"], k)
        out[f"tmax_max_next{k}d"] = shift_max(c["tmax"], k)
    vm = np.full(c["vpd"].shape, np.nan, dtype="float32")
    vm[: n - 7] = c["vpd_mean_7d"][7:]
    out["vpd_mean_next7d"] = vm
    pr = np.full(c["vpd"].shape, np.nan, dtype="float32")
    pr[: n - 7] = c["pr_sum_7d"][7:]
    out["pr_next7d"] = pr
    ds = np.full(c["vpd"].shape, np.nan, dtype="float32")
    ds[: n - 7] = c["dry_streak"][7:]
    out["dry_streak_next7d"] = ds
    return out


def size_after_discovery(config: dict, P: dict, n_boot: int = 200) -> dict:
    """P(start reaches >= 5,000 acres | a >= 100-acre start), with and without the weather of
    the days after discovery, plus "after-discovery weather only" and "place only" variants.

    Key question (owner decision H): does the predicted big-fire share rise across periods
    like the observed one (California 9 % -> 15 % -> 18 %)?
    """
    mcfg = config["model"]
    region = config["region"]["name"]
    data = P["data"]
    days = config["validation"]["size_after_days"]
    after = after_discovery_columns(data, days)
    after_cols = list(after)
    tabs = {}
    for split in ("train", "validate", "test"):
        X, m = dsm.table(data, split, "main")
        pos = np.flatnonzero(m["start"].to_numpy() == 1)
        X, m = X.iloc[pos].reset_index(drop=True), m.iloc[pos].reset_index(drop=True)
        t_idx = data.dates.get_indexer(pd.DatetimeIndex(m["date"]))
        assert (t_idx >= 0).all()
        for k, arr in after.items():
            X[k] = arr[t_idx, m["cell"].to_numpy()]
        tabs[split] = (X, m)
    med = tabs["train"][0].median()
    tabs = {k: (x.fillna(med), m) for k, (x, m) in tabs.items()}
    sets = {
        "discovery day (Milestone 3)": dsm.FEATURE_SETS["main"],
        "discovery day + days after": dsm.FEATURE_SETS["main"] + after_cols,
        "days after only": after_cols,
        "place only": dsm.STATIC,
    }
    Xtr, mtr = tabs["train"]
    ytr = mtr["big"].to_numpy()
    base_tr = ytr.mean()
    metrics, by_period, per_year = [], [], []
    fitted = {}
    for fname, cols in sets.items():
        for kind in ("logistic", "hgb"):
            model = tr.make_model(kind, cols, mcfg)
            if kind == "hgb":
                model.set_params(min_samples_leaf=30, max_iter=200)
            model = tr.fit_model(model, Xtr[cols], ytr, np.ones(len(ytr)))
            fitted[(fname, kind)] = (model, cols)
            for split in ("train", "validate", "test"):
                X, m = tabs[split]
                y = m["big"].to_numpy()
                p = tr.predict(model, X[cols])
                by_period.append({"region": region, "inputs": fname, "model": kind, "period": split,
                                  "n_starts": len(y), "observed_big_share": y.mean(),
                                  "predicted_big_share": p.mean()})
                if split == "train":
                    continue
                r = ev.score(y, p, m["year"].to_numpy(), p_ref=np.full(len(y), base_tr), n_boot=n_boot)
                metrics.append({"region": region, "inputs": fname, "model": kind, "split": split,
                                "n_starts": len(y), "n_big": int(y.sum()), **r})
                for yr in np.unique(m["year"]):
                    sel = m["year"].to_numpy() == yr
                    per_year.append({"region": region, "inputs": fname, "model": kind, "year": int(yr),
                                     "n_starts": int(sel.sum()), "observed_big_share": y[sel].mean(),
                                     "predicted_big_share": p[sel].mean()})
    # how much did the weather after discovery change between periods? (the "why" behind it)
    shift = []
    for split in ("train", "validate", "test"):
        X, m = tabs[split]
        for c in after_cols:
            shift.append({"region": region, "period": split, "feature": c, "mean_at_starts": float(X[c].mean())})
    return {"metrics": pd.DataFrame(metrics), "by_period": pd.DataFrame(by_period),
            "per_year": pd.DataFrame(per_year), "after_weather_by_period": pd.DataFrame(shift),
            "fitted": fitted}


# ------------------------------------------------------------- 5. comparison
def compare_regions(tables: dict) -> pd.DataFrame:
    """One row per region and measure: which drivers matter, how much weather adds beyond place
    and season, and how much the model relies on knowing the place. ``tables`` maps region ->
    dict of that region's DataFrames."""
    rows = []
    for region, t in tables.items():
        imp = t["importance"]
        imp = imp[(imp["model"] == "hgb_main") & (imp["subset"] == "fire season")]
        for _, r in imp.iterrows():
            rows.append({"region": region, "measure": f"importance (fire season, log-loss rise %): {r['group']}",
                         "value": r["log_loss_rise_pct"]})
        m = t["metrics"]
        for split in ("validate", "test"):
            for subset in ("all days", "fire season"):
                q = m[(m["model"] == "hgb_main") & (m["split"] == split) & (m["subset"] == subset)]
                if len(q):
                    rows.append({"region": region, "measure": f"log-likelihood skill vs climatology ({split}, {subset})",
                                 "value": q["log_skill_vs_ref"].iloc[0]})
        py = t["per_year"]
        q = py[py["model"] == "hgb_main"]
        if len(q) > 2:
            rows.append({"region": region, "measure": "correlation of yearly fire-season fire days, predicted vs observed (2015-2024)",
                         "value": float(np.corrcoef(q["observed"], q["predicted"])[0, 1])})
            rows.append({"region": region, "measure": "spread of yearly fire days, observed / predicted (coefficient of variation ratio)",
                         "value": float((q["observed"].std() / q["observed"].mean()) / (q["predicted"].std() / q["predicted"].mean()))})
        cv = t["spatial_cv"]
        for subset in ("all days", "fire season"):
            q = cv[(cv["split"] == "test") & (cv["subset"] == subset) & (cv["block_deg"] == cv["block_deg"].iloc[0])].set_index("forecast")["roc_auc"]
            rows.append({"region": region, "measure": f"test ROC ({subset}): ordinary -> spatial-block CV",
                         "value": f"{q['ordinary model (all cells)']:.3f} -> {q['spatial-block CV model']:.3f}"})
    return pd.DataFrame(rows)
