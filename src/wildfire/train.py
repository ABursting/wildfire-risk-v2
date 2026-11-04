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
    """(cells, 12) large-fire rate per cell and calendar month, empirical-Bayes shrunk toward
    the region-wide rate for that month (prior worth one expected fire)."""
    w = meta_train["weight"].to_numpy()
    y = meta_train["start"].to_numpy()
    cell = meta_train["cell"].to_numpy()
    month = meta_train["month"].to_numpy() - 1
    events = np.zeros((n_cells, 12))
    exposure = np.zeros((n_cells, 12))
    np.add.at(events, (cell, month), y)
    np.add.at(exposure, (cell, month), w)
    prior = events.sum(axis=0) / np.maximum(exposure.sum(axis=0), 1)
    a = 1.0 / np.maximum(prior, 1e-7)          # pseudo-exposure worth one expected event
    return (events + 1.0) / (exposure + a)   # = (events + a*prior) / (exposure + a)


def fit_logistic(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> LogisticRegression:
    return LogisticRegression(C=1.0, max_iter=2000).fit(X, y, sample_weight=w)


# --------------------------------------------------------------------------- models
def impute(X: pd.DataFrame, medians: pd.Series) -> pd.DataFrame:
    return X.fillna(medians)


def monotonic_vector(columns, enabled: bool = True) -> list[int]:
    return [dsm.MONOTONIC.get(c, 0) if enabled else 0 for c in columns]


def make_model(kind: str, columns, cfg: dict):
    rs = cfg["random_state"]
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000))
    if kind == "random_forest":
        p = cfg["random_forest"]
        return RandomForestClassifier(n_estimators=p["n_estimators"], min_samples_leaf=p["min_samples_leaf"],
                                      max_features=p["max_features"], max_samples=p["max_samples"],
                                      monotonic_cst=monotonic_vector(columns), n_jobs=-1, random_state=rs)
    if kind in ("hgb", "hgb_free"):
        p = cfg["hgb"]
        return HistGradientBoostingClassifier(
            learning_rate=p["learning_rate"], max_iter=p["max_iter"], max_leaf_nodes=p["max_leaf_nodes"],
            min_samples_leaf=p["min_samples_leaf"], l2_regularization=p["l2_regularization"],
            monotonic_cst=monotonic_vector(columns, enabled=(kind == "hgb")),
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

    preds = {}     # name -> (p_val, p_test) calibrated
    # --- benchmarks
    clim = climatology_rates(mtr, n_cells)
    p_clim = {k: clim[m["cell"].to_numpy(), m["month"].to_numpy() - 1] for k, m in (("tr", mtr), ("va", mva), ("te", mte))}
    erc = {k: np.nan_to_num(m["erc_pct"].to_numpy(), nan=50.0)[:, None] / 100 for k, m in (("tr", mtr), ("va", mva), ("te", mte))}
    lr_erc = fit_logistic(erc["tr"], ytr, wtr)
    preds["benchmark_erc"] = (lr_erc.predict_proba(erc["va"])[:, 1], lr_erc.predict_proba(erc["te"])[:, 1])
    preds["benchmark_climatology"] = (p_clim["va"], p_clim["te"])
    both = {k: np.column_stack([logit(p_clim[k]), erc[k][:, 0]]) for k in ("tr", "va", "te")}
    lr_both = fit_logistic(both["tr"], ytr, wtr)
    preds["benchmark_erc+climatology"] = (lr_both.predict_proba(both["va"])[:, 1], lr_both.predict_proba(both["te"])[:, 1])

    # --- models
    fitted = {}
    specs = [("logistic", "main"), ("random_forest", "main"), ("hgb", "main"), ("hgb_free", "weather")]
    for kind, fset in specs:
        cols = dsm.FEATURE_SETS[fset]
        model = fit_model(make_model(kind, cols, mcfg), Xtr[cols], ytr, wtr)
        raw_va, raw_te = predict(model, Xva[cols]), predict(model, Xte[cols])
        cal = make_calibrator(mcfg["calibration"]).fit(raw_va, mva["start"].to_numpy())
        name = f"{kind}_{fset}" if kind != "hgb_free" else "hgb_weather_unconstrained"
        preds[name] = (cal(raw_va), cal(raw_te))
        fitted[name] = (model, cal, cols)
        log.info("%s: fitted %s", region, name)

    # --- metrics
    rows, rel_rows = [], []
    in_season = {"va": mva["month"].isin(season).to_numpy(), "te": mte["month"].isin(season).to_numpy()}
    for name, (pv, pt) in preds.items():
        for split, meta, p in (("validate", mva, pv), ("test", mte, pt)):
            key = "va" if split == "validate" else "te"
            y = meta["start"].to_numpy()
            years = meta["year"].to_numpy()
            r = ev.score(y, p, years, p_ref=p_clim[key], n_boot=n_boot)
            rows.append({"region": region, "model": name, "split": split, "subset": "all days", **r})
            s = in_season[key]
            r2 = ev.score(y[s], p[s], years[s], p_ref=p_clim[key][s], n_boot=n_boot)
            rows.append({"region": region, "model": name, "split": split, "subset": f"fire season {season}", **r2})
            if split == "test":
                rel = ev.reliability(y, p)
                rel.insert(0, "model", name)
                rel_rows.append(rel)
    metrics = pd.DataFrame(rows)
    reliability = pd.concat(rel_rows, ignore_index=True)
    reliability.insert(0, "region", region)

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

    # --- save models (versioned, never overwritten)
    model_dir = config["paths"]["models"]
    model_dir.mkdir(parents=True, exist_ok=True)
    n = 1
    while (model_dir / f"milestone3_v{n}.joblib").exists():
        n += 1
    bundle = {"models": fitted, "benchmarks": {"erc": lr_erc, "erc+climatology": lr_both, "climatology": clim},
              "size_stage": size.pop("fitted"), "medians": medians, "features": dsm.FEATURE_SETS,
              "monotonic": dsm.MONOTONIC, "features_file": data.source}
    path = model_dir / f"milestone3_v{n}.joblib"
    joblib.dump(bundle, path)
    log.info("Saved %s", path)

    experiment = {
        "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git_commit": git_commit(),
        "region": region, "features_file": data.source, "model_file": path.name,
        "train_rows": len(Xtr), "train_positives": int(ytr.sum()), "negative_sample_fraction": frac,
    }
    return {"metrics": metrics, "reliability": reliability, "monotonic": monotonic,
            "size_metrics": size["metrics"], "experiment": experiment, "labels": label_table(data, region)}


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
    m = metrics[metrics["subset"] == "all days"][["model", "split", "roc_auc", "pr_auc", "brier",
                                                  "bss_vs_ref", "base_rate", "calib_ratio"]]
    rows = m.assign(**experiment)
    if path.exists():
        rows = pd.concat([pd.read_csv(path), rows], ignore_index=True)
    rows.to_csv(path, index=False)
