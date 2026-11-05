"""Milestone 3: benchmarks, fire-start models and the fire-size stage.

Training uses 1992-2014, probabilities are calibrated on 2015-2019 (isotonic; see config),
and 2020-2024 is the untouched final test. Models are fitted on all positives plus a random
fraction of negatives, re-weighted so the weighted data has the true base rate.

Benchmarks (owner decision C, 2026-11-03):
- ``erc``: the gridMET ERC percentile (fire managers' index), turned into a probability by a
  one-variable logistic fit on the training years.
- ``climatology``: each cell's large-fire rate for that calendar month in 1992-2014, shrunk
  toward the region's rate for that month where a cell has little data.
- ``erc+climatology``: logistic regression on both.

Models (owner decision A): logistic regression, random forest (cross-checks) and
histogram gradient boosting (the primary model, owner 2026-11-04), all on the ``main`` inputs. The tree models are *constrained* so
predicted risk never falls when dryness, heat, wind or dry streak rises, all else equal
(``dataset.MONOTONIC``). ``hgb_weather_free`` is deliberately *un*constrained and weather-only,
to show whether the "desert dryness = low risk" trap appears without these safeguards.
"""

from __future__ import annotations

import json
import logging
import subprocess
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from wildfire import dataset as dsm
from wildfire import evaluate as ev
from wildfire.config import REPO_ROOT

log = logging.getLogger(__name__)
EPS = 1e-6


def logit(p):
    p = np.clip(np.asarray(p, dtype="float64"), EPS, 1 - EPS)
    return np.log(p / (1 - p))


# ------------------------------------------------------------------------- benchmarks
def climatology_rates(meta_train: pd.DataFrame, n_cells: int) -> np.ndarray:
    """(cells, 12) large-fire rate per cell and calendar month from the training years:
    the cell's own annual rate (shrunk toward the region's rate with a prior worth one fire)
    times the region's seasonal shape for that month.

    This replaces a first version that shrank each cell-month toward the region-wide rate for
    that month, which gave a cell's own data only 4-60 % of the weight and made the benchmark
    too weak (audit 2, finding 2.3). The new one is clearly stronger (CA fire season ROC 0.72 ->
    0.74, SE 0.76 -> 0.80 in the reviewer's check).
    """
    w = meta_train["weight"].to_numpy()
    y = meta_train["start"].to_numpy()
    cell = meta_train["cell"].to_numpy()
    month = meta_train["month"].to_numpy() - 1
    ev_cm = np.zeros((n_cells, 12))
    ex_cm = np.zeros((n_cells, 12))
    np.add.at(ev_cm, (cell, month), y)
    np.add.at(ex_cm, (cell, month), w)
    region_rate = ev_cm.sum() / max(ex_cm.sum(), 1)
    shape = (ev_cm.sum(axis=0) / np.maximum(ex_cm.sum(axis=0), 1)) / max(region_rate, 1e-12)
    a = 1.0 / max(region_rate, 1e-7)               # pseudo-exposure worth one expected event
    cell_rate = (ev_cm.sum(axis=1) + 1.0) / (ex_cm.sum(axis=1) + a)
    return cell_rate[:, None] * shape[None, :]


def fit_logistic(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> LogisticRegression:
    return LogisticRegression(C=1.0, max_iter=2000).fit(X, y, sample_weight=w)


# --------------------------------------------------------------------------- models
def impute(X: pd.DataFrame, medians: pd.Series) -> pd.DataFrame:
    return X.fillna(medians)


def monotonic_vector(columns, enabled: bool = True, temperature: bool = False) -> list[int]:
    """Direction constraints per column; ``temperature=True`` also constrains temperature
    (the decision-J variant)."""
    rules = dict(dsm.MONOTONIC, **(dsm.TEMPERATURE_FEATURES if temperature else {}))
    return [rules.get(c, 0) if enabled else 0 for c in columns]


def make_model(kind: str, columns, cfg: dict):
    rs = cfg["random_state"]
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000))
    if kind == "random_forest":
        p = cfg["random_forest"]
        return RandomForestClassifier(n_estimators=p["n_estimators"], min_samples_leaf=p["min_samples_leaf"],
                                      max_features=p["max_features"], max_samples=p["max_samples"],
                                      monotonic_cst=monotonic_vector(columns), n_jobs=-1, random_state=rs)
    if kind in ("hgb", "hgb_free", "hgb_tempc"):
        p = cfg["hgb"]
        return HistGradientBoostingClassifier(
            learning_rate=p["learning_rate"], max_iter=p["max_iter"], max_leaf_nodes=p["max_leaf_nodes"],
            min_samples_leaf=p["min_samples_leaf"], l2_regularization=p["l2_regularization"],
            monotonic_cst=monotonic_vector(columns, enabled=(kind != "hgb_free"),
                                           temperature=(kind == "hgb_tempc")),
            early_stopping=True, validation_fraction=0.1, random_state=rs)
    raise ValueError(kind)


def fit_model(model, X, y, w):
    if hasattr(model, "steps"):          # pipeline
        return model.fit(X, y, logisticregression__sample_weight=w)
    return model.fit(X, y, sample_weight=w)


def predict(model, X) -> np.ndarray:
    return model.predict_proba(X)[:, 1]


class Isotonic:
    """Isotonic (monotone, non-parametric) calibration fitted on validation years. Keeps the
    ranking and can correct over-confidence in the extreme tail, which Platt can't."""

    def fit(self, p_raw, y):
        from sklearn.isotonic import IsotonicRegression
        self.iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(p_raw, y)
        return self

    def __call__(self, p_raw):
        return self.iso.predict(p_raw)


def make_calibrator(method: str):
    return {"isotonic": Isotonic, "sigmoid": Platt}[method]()


class Platt:
    """Sigmoid calibration on the logit of the raw score, fitted on validation years."""

    def fit(self, p_raw, y):
        self.lr = LogisticRegression(C=1e6, max_iter=1000).fit(logit(p_raw)[:, None], y)
        return self

    def __call__(self, p_raw):
        return self.lr.predict_proba(logit(p_raw)[:, None])[:, 1]


# ------------------------------------------------------------------- monotonic check
def partial_dependence_trend(model, X: pd.DataFrame, feature: str, n_grid: int = 15,
                             n_rows: int = 3000, seed: int = 0) -> dict:
    """Average prediction as ``feature`` is swept over its 2nd-98th percentile with all other
    inputs held at their observed values. Reports whether it ever falls."""
    rng = np.random.default_rng(seed)
    sample = X.iloc[rng.choice(len(X), size=min(n_rows, len(X)), replace=False)].copy()
    grid = np.nanquantile(X[feature], np.linspace(0.02, 0.98, n_grid))
    curve = []
    for g in grid:
        sample[feature] = g
        curve.append(float(predict(model, sample).mean()))
    curve = np.array(curve)
    drops = np.diff(curve)
    return {"feature": feature, "pd_low": curve[0], "pd_peak": curve.max(), "pd_high": curve[-1],
            "max_drop_vs_peak": float(1 - curve[np.argmax(curve):].min() / curve.max()) if curve.max() > 0 else 0.0,
            "monotone_non_decreasing": bool((drops >= -1e-9 * max(curve.max(), 1)).all()),
            "grid": json.dumps([round(float(v), 4) for v in grid]),
            "curve": json.dumps([float(f"{v:.6g}") for v in curve])}


# ------------------------------------------------------------------------- run
def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                              capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""


def run_region(config: dict, n_boot: int = 300) -> dict:
    """Train benchmarks, ignition models and the size stage for one region; return tables."""
    mcfg = config["model"]
    region = config["region"]["name"]
    season = config["region"]["fire_season_months"]
    data = dsm.load_region(config)
    n_cells = len(data.cells)
    frac = mcfg["negative_sample_fraction"]

    Xtr, mtr = dsm.table(data, "train", "main", neg_fraction=frac, seed=mcfg["random_state"])
    Xva, mva = dsm.table(data, "validate", "main")
    Xte, mte = dsm.table(data, "test", "main")
    medians = Xtr.median()
    Xtr, Xva, Xte = (impute(x, medians) for x in (Xtr, Xva, Xte))
    ytr, wtr = mtr["start"].to_numpy(), mtr["weight"].to_numpy()
    log.info("%s: train rows %d (positives %d), validate %d, test %d", region, len(Xtr), ytr.sum(), len(Xva), len(Xte))

    preds = {}     # name -> (p_val, p_test), every forecast recalibrated the same way
    raw = {}       # name -> (raw_val, raw_test): raw model scores, used for projections (decision G)
    calibrators = {}

    def add(name, raw_va, raw_te):
        """Every forecast, benchmarks included, gets the same validation-year recalibration
        (audit 2, finding 2.3: only the ML models were recalibrated before)."""
        cal = make_calibrator(mcfg["calibration"]).fit(raw_va, mva["start"].to_numpy())
        preds[name] = (cal(raw_va), cal(raw_te))
        raw[name] = (raw_va, raw_te)
        calibrators[name] = cal

    # --- benchmarks
    clim = climatology_rates(mtr, n_cells)
    p_clim = {k: clim[m["cell"].to_numpy(), m["month"].to_numpy() - 1] for k, m in (("tr", mtr), ("va", mva), ("te", mte))}
    erc = {k: np.nan_to_num(m["erc_pct"].to_numpy(), nan=50.0)[:, None] / 100 for k, m in (("tr", mtr), ("va", mva), ("te", mte))}
    lr_erc = fit_logistic(erc["tr"], ytr, wtr)
    add("benchmark_erc", lr_erc.predict_proba(erc["va"])[:, 1], lr_erc.predict_proba(erc["te"])[:, 1])
    add("benchmark_climatology", p_clim["va"], p_clim["te"])
    both = {k: np.column_stack([logit(p_clim[k]), erc[k][:, 0]]) for k in ("tr", "va", "te")}
    lr_both = fit_logistic(both["tr"], ytr, wtr)
    add("benchmark_erc+climatology", lr_both.predict_proba(both["va"])[:, 1], lr_both.predict_proba(both["te"])[:, 1])
    ref = {"va": preds["benchmark_climatology"][0], "te": preds["benchmark_climatology"][1]}

    # --- models
    fitted = {}
    specs = [("logistic", "main"), ("random_forest", "main"), ("hgb", "main"), ("hgb_free", "weather")]
    if mcfg.get("train_temperature_constrained_variant"):
        specs.append(("hgb_tempc", "main"))          # owner decision J
    names = {"hgb_free": "hgb_weather_unconstrained", "hgb_tempc": "hgb_main_temperature_constrained"}
    for kind, fset in specs:
        cols = dsm.FEATURE_SETS[fset]
        model = fit_model(make_model(kind, cols, mcfg), Xtr[cols], ytr, wtr)
        name = names.get(kind, f"{kind}_{fset}")
        add(name, predict(model, Xva[cols]), predict(model, Xte[cols]))
        fitted[name] = (model, calibrators[name], cols)
        log.info("%s: fitted %s", region, name)

    # --- metrics
    rows, rel_rows, year_rows = [], [], []
    in_season = {"va": mva["month"].isin(season).to_numpy(), "te": mte["month"].isin(season).to_numpy()}
    for name, (pv, pt) in preds.items():
        for split, meta, p in (("validate", mva, pv), ("test", mte, pt)):
            key = "va" if split == "validate" else "te"
            y = meta["start"].to_numpy()
            years = meta["year"].to_numpy()
            r = ev.score(y, p, years, p_ref=ref[key], n_boot=n_boot)
            rows.append({"region": region, "model": name, "split": split, "subset": "all days", **r})
            s = in_season[key]
            r2 = ev.score(y[s], p[s], years[s], p_ref=ref[key][s], n_boot=n_boot)
            rows.append({"region": region, "model": name, "split": split, "subset": f"fire season {season}", **r2})
            for yr in np.unique(years):
                for subset, sel in (("all days", years == yr), ("fire season", (years == yr) & s)):
                    m_ = ev.point_metrics(y[sel], p[sel], p_ref=ref[key][sel])
                    year_rows.append({"region": region, "model": name, "split": split, "year": int(yr),
                                      "subset": subset, "roc_auc": m_["roc_auc"], "log_skill": m_.get("log_skill_vs_ref"),
                                      "observed": int(y[sel].sum()), "predicted": float(p[sel].sum())})
            if split == "test":
                rel = ev.reliability(y, p)
                rel.insert(0, "model", name)
                rel_rows.append(rel)
    metrics = pd.DataFrame(rows)
    reliability = pd.concat(rel_rows, ignore_index=True)
    reliability.insert(0, "region", region)
    per_year = pd.DataFrame(year_rows)
    best = per_year[per_year["model"] == "benchmark_erc+climatology"].set_index(["split", "year", "subset"])["roc_auc"]
    per_year["roc_auc_minus_erc+clim"] = per_year.apply(lambda r: r["roc_auc"] - best.get((r["split"], r["year"], r["subset"]), np.nan), axis=1)

    # --- leakage guard (CLAUDE.md: never trust ROC-AUC > 0.95)
    suspicious = metrics[(metrics["roc_auc"] > 0.95)]
    if len(suspicious):
        log.warning("ROC-AUC > 0.95 for %s: check for leakage before reporting", suspicious["model"].unique())

    # --- monotonic check on the dryness features
    mono_rows = []
    for name, (model, cal, cols) in fitted.items():
        for f in ["vpd_mean_30d", "vpd", "tmax_mean_30d", "dry_streak"]:
            if f in cols:
                mono_rows.append({"region": region, "model": name, **partial_dependence_trend(model, Xva[cols], f)})
    monotonic = pd.DataFrame(mono_rows)

    # --- fire-size stage: P(start grows >= 5,000 acres | a >= 100-acre start)
    size = size_stage(config, data, medians, n_boot)

    # --- lightning-only cross-check (owner decision H): California's fall in large-fire starts
    # is entirely human-caused; lightning starts are flat (audit 2, finding 2.1). A start model
    # for lightning fires only shows whether the weather signal holds where people don't drive
    # the trend.
    lightning = lightning_cross_check(config, data, mcfg, medians, frac, n_boot)

    # --- save models (versioned, never overwritten)
    model_dir = config["paths"]["models"]
    model_dir.mkdir(parents=True, exist_ok=True)
    n = 1
    while (model_dir / f"milestone3_v{n}.joblib").exists():
        n += 1
    bundle = {"models": fitted, "benchmarks": {"erc": lr_erc, "erc+climatology": lr_both, "climatology": clim},
              "calibrators": calibrators,
              "projection_note": "Owner decision G (2026-11-04): projected changes and strain-index "
                                 "percentiles use RAW model scores (predict_proba of the fitted model); "
                                 "the isotonic calibrators are for present-day probabilities only.",
              "size_stage": size.pop("fitted"), "medians": medians, "features": dsm.FEATURE_SETS,
              "monotonic": dsm.MONOTONIC, "features_file": data.source}
    path = model_dir / f"milestone3_v{n}.joblib"
    joblib.dump(bundle, path)
    log.info("Saved %s", path)

    experiment = {
        "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git_commit": git_commit(),
        "git_dirty": git_dirty(), "config_hash": config_hash(config),
        "region": region, "features_file": data.source, "model_file": path.name,
        "train_rows": len(Xtr), "train_positives": int(ytr.sum()), "negative_sample_fraction": frac,
    }
    return {"metrics": metrics, "reliability": reliability, "monotonic": monotonic, "per_year": per_year,
            "size_metrics": size["metrics"], "lightning": lightning, "experiment": experiment,
            "labels": label_table(data, region), "run_name": path.stem}


def lightning_cross_check(config, data, mcfg, medians, frac, n_boot) -> pd.DataFrame:
    """Train the primary model on lightning-caused large-fire starts only and score it against
    a lightning-only climatology, both recalibrated on validation years."""
    import dataclasses
    from wildfire import labels as lb
    from wildfire.milestone2 import region_mask
    mask = region_mask(config)
    arrays, stats = lb.build_labels(config, mask, data.dates, include_causes=["Natural"])
    d2 = dataclasses.replace(data, start=arrays["start"][:, mask], big=arrays["big"][:, mask],
                             max_acres=arrays["max_acres"][:, mask])
    Xtr, mtr = dsm.table(d2, "train", "main", neg_fraction=frac, seed=mcfg["random_state"])
    Xva, mva = dsm.table(d2, "validate", "main")
    Xte, mte = dsm.table(d2, "test", "main")
    Xtr, Xva, Xte = (impute(x, medians) for x in (Xtr, Xva, Xte))
    cols = dsm.FEATURE_SETS["main"]
    model = fit_model(make_model("hgb", cols, mcfg), Xtr[cols], mtr["start"], mtr["weight"])
    clim = climatology_rates(mtr, len(data.cells))
    rows = []
    yv = mva["start"].to_numpy()
    for name, rv, rt in (
        ("hgb_main", predict(model, Xva[cols]), predict(model, Xte[cols])),
        ("benchmark_climatology", clim[mva["cell"], mva["month"] - 1], clim[mte["cell"], mte["month"] - 1]),
    ):
        cal = make_calibrator(mcfg["calibration"]).fit(rv, yv)
        rows.append((name, cal(rv), cal(rt)))
    ref = {"validate": rows[1][1], "test": rows[1][2]}
    out = []
    season = config["region"]["fire_season_months"]
    for name, pv, pt in rows:
        for split, meta, p in (("validate", mva, pv), ("test", mte, pt)):
            y = meta["start"].to_numpy()
            s = meta["month"].isin(season).to_numpy()
            for subset, sel in (("all days", np.ones(len(y), bool)), ("fire season", s)):
                r = ev.score(y[sel], p[sel], meta["year"].to_numpy()[sel], p_ref=ref[split][sel], n_boot=n_boot)
                out.append({"region": config["region"]["name"], "label": "lightning-caused >= 100 ac starts",
                            "model": name, "split": split, "subset": subset, "positives": int(y[sel].sum()), **r})
    log.info("Lightning cross-check: %s", stats)
    return pd.DataFrame(out)


def config_hash(config: dict) -> str:
    """Short hash of the config sections that shape a model run (for the experiment log)."""
    import hashlib
    keys = ["labels", "features", "model", "periods", "region"]
    blob = json.dumps({k: config.get(k) for k in keys}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:10]


def git_dirty() -> bool:
    try:
        out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=REPO_ROOT,
                             capture_output=True, text=True).stdout.strip()
        return bool(out)
    except Exception:
        return False


def label_table(data, region: str) -> pd.DataFrame:
    """Positive counts and rates per period: the base rate every score must be read against."""
    rows = []
    for name in ("train", "validate", "test"):
        sel = data.period == name
        start, big = data.start[sel], data.big[sel]
        n_years = sel.sum() / 365.25
        rows.append({"region": region, "period": name,
                     "years": f"{data.dates[sel][0].year}-{data.dates[sel][-1].year}",
                     "cells": start.shape[1], "cell_days": start.size,
                     "start_positives": int(start.sum()), "start_rate": float(start.mean()),
                     "starts_per_year": float(start.sum() / n_years),
                     "big_positives": int(big.sum()), "big_share_of_starts": float(big.sum() / max(start.sum(), 1)),
                     "acres_per_year_of_starts": float(np.nansum(data.max_acres[sel]) / n_years)})
    return pd.DataFrame(rows)


def size_stage(config: dict, data, medians: pd.Series, n_boot: int) -> dict:
    mcfg = config["model"]
    region = config["region"]["name"]
    rows, fitted = [], {}
    tabs = {}
    for split in ("train", "validate", "test"):
        X, m = dsm.table(data, split, "main")
        pos = m["start"].to_numpy() == 1
        tabs[split] = (impute(X[pos], medians), m[pos].reset_index(drop=True))
    Xtr, mtr = tabs["train"]
    ytr = mtr["big"].to_numpy()
    base_tr = ytr.mean()
    for kind in ("logistic", "hgb"):
        cols = dsm.FEATURE_SETS["main"]
        model = make_model(kind, cols, mcfg)
        if kind == "hgb":
            model.set_params(min_samples_leaf=30, max_iter=200)
        model = fit_model(model, Xtr[cols], ytr, np.ones(len(ytr)))
        fitted[kind] = (model, cols)
        for split in ("validate", "test"):
            X, m = tabs[split]
            y = m["big"].to_numpy()
            p = predict(model, X[cols])
            r = ev.score(y, p, m["year"].to_numpy(), p_ref=np.full(len(y), base_tr), n_boot=n_boot)
            rows.append({"region": region, "stage": "P(>=5000 ac | >=100 ac start)", "model": kind,
                         "split": split, "n_starts": len(y), "n_big": int(y.sum()),
                         "train_big_share": base_tr, **r})
    return {"metrics": pd.DataFrame(rows), "fitted": fitted}


def append_experiment_log(experiment: dict, metrics: pd.DataFrame) -> None:
    """One row per model x split (all days) in a committed table, so the project's history of
    scores can be charted later (PLAN: experiment tracking from Milestone 3 on)."""
    path = REPO_ROOT / "data" / "published" / "experiments.csv"
    cols = ["model", "split", "roc_auc", "pr_auc", "brier", "bss_vs_ref", "log_skill_vs_ref",
            "base_rate", "calib_ratio"]
    m = metrics[metrics["subset"] == "all days"][[c for c in cols if c in metrics.columns]]
    rows = m.assign(**experiment)
    if not path.exists():
        rows.to_csv(path, index=False)
        return
    # Append only: earlier rows are never re-read and re-written (a read/write round trip
    # changed their float digits, caught in Milestone 4). New columns that the file's header
    # lacks are dropped with a warning; missing ones are left empty.
    header = pd.read_csv(path, nrows=0).columns.tolist()
    extra = [c for c in rows.columns if c not in header]
    if extra:
        log.warning("experiment log has no columns %s; not recorded", extra)
    rows.reindex(columns=header).to_csv(path, mode="a", header=False, index=False)


# --------------------------------------------------------------- calibration selection
SELECTION_CANDIDATES = [
    # (min_samples_leaf, l2_regularization, learning_rate)
    (200, 1.0, 0.05),
    (1000, 10.0, 0.05),
    (3000, 10.0, 0.03),
]


def select_calibration(config: dict) -> pd.DataFrame:
    """Compare HGB regularization x calibration method using validation years only.

    Rule, fixed before running (audit 2, finding 2.8c asked for a committed record):
    - fit on the training years (1992-2014);
    - fit the calibrator on 2015-2017 and score on 2018-2019 (the test years 2020-2024 are
      never touched);
    - choose the highest log-likelihood skill vs climatology on 2018-2019; if candidates are
      within 0.005 of the best, prefer the one whose top-100-day mean prediction is closest to
      the observed rate.
    """
    import copy
    mcfg = config["model"]
    data = dsm.load_region(config)
    Xtr, mtr = dsm.table(data, "train", "main", neg_fraction=mcfg["negative_sample_fraction"],
                         seed=mcfg["random_state"])
    Xv, mv = dsm.table(data, "validate", "main")
    med = Xtr.median()
    Xtr, Xv = impute(Xtr, med), impute(Xv, med)
    a = (mv["year"] <= 2017).to_numpy()
    cols = dsm.FEATURE_SETS["main"]
    clim = climatology_rates(mtr, len(data.cells))
    p_clim = clim[mv["cell"].to_numpy(), mv["month"].to_numpy() - 1]
    y = mv["start"].to_numpy()
    ref_cal = make_calibrator("isotonic").fit(p_clim[a], y[a])
    ref = ref_cal(p_clim[~a])
    rows = []
    for leaf, l2, lr in SELECTION_CANDIDATES:
        cfg = copy.deepcopy(mcfg)
        cfg["hgb"].update(min_samples_leaf=leaf, l2_regularization=l2, learning_rate=lr)
        model = fit_model(make_model("hgb", cols, cfg), Xtr[cols], mtr["start"], mtr["weight"])
        raw = predict(model, Xv[cols])
        for method in ("sigmoid", "isotonic"):
            p = make_calibrator(method).fit(raw[a], y[a])(raw[~a])
            r = ev.point_metrics(y[~a], p, p_ref=ref)
            top = np.argsort(-p)[:100]
            rows.append({"region": config["region"]["name"], "min_samples_leaf": leaf, "l2": l2,
                         "learning_rate": lr, "calibration": method, **{k: r[k] for k in (
                             "roc_auc", "pr_auc", "log_skill_vs_ref", "bss_vs_ref", "calib_ratio")},
                         "top100_pred": float(p[top].mean()), "top100_obs": float(y[~a][top].mean())})
        log.info("selection: leaf %d done", leaf)
    out = pd.DataFrame(rows)
    best = out["log_skill_vs_ref"].max()
    near = out[out["log_skill_vs_ref"] >= best - 0.005].copy()
    near["tail_gap"] = (near["top100_pred"] - near["top100_obs"]).abs()
    chosen = near.sort_values("tail_gap").index[0]
    out["chosen"] = out.index == chosen
    return out
