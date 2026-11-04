"""Milestone 3: scoring predictions honestly.

Every score is reported next to the base rate (how often a positive happens at all), and with
a 90 % confidence interval from a **year-block bootstrap**: whole years are resampled, because
fire seasons cluster (California 2020 had 266 large-fire days, 2022 had 71), so treating days
as independent would make intervals far too narrow.

Metrics:
- ROC-AUC: chance a random fire day is ranked above a random non-fire day (0.5 = guessing).
- PR-AUC (average precision): how precise the top-ranked days are; compare with the base rate.
- Brier score: mean squared error of the probabilities (lower is better), and the Brier skill
  score against the climatology benchmark (> 0 = better than climatology). For events this rare
  the Brier score barely moves, so it's reported but not leaned on.
- Log-likelihood skill vs climatology (``log_skill_vs_ref``): 1 - (log loss of the forecast /
  log loss of climatology). It scores how much probability was put on what actually happened,
  and is the standard proper score for rare events (Gneiting & Raftery 2007; audit 2, 2.3).
- Calibration-in-the-large: mean predicted probability / observed rate (1 = right on average).
- Reliability table: observed rate within bins of predicted probability.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def point_metrics(y: np.ndarray, p: np.ndarray, w: np.ndarray | None = None,
                  p_ref: np.ndarray | None = None) -> dict:
    y = np.asarray(y)
    if y.min() == y.max():
        return {"roc_auc": np.nan, "pr_auc": np.nan, "brier": np.nan, "base_rate": float(y.mean()),
                "mean_pred": float(np.mean(p)), "calib_ratio": np.nan, "bss_vs_ref": np.nan,
                "log_skill_vs_ref": np.nan}
    out = {
        "roc_auc": roc_auc_score(y, p, sample_weight=w),
        "pr_auc": average_precision_score(y, p, sample_weight=w),
        "brier": brier_score_loss(y, p, sample_weight=w),
        "base_rate": float(np.average(y, weights=w)),
        "mean_pred": float(np.average(p, weights=w)),
    }
    out["calib_ratio"] = out["mean_pred"] / out["base_rate"]
    if p_ref is not None:
        out["bss_vs_ref"] = 1 - out["brier"] / brier_score_loss(y, p_ref, sample_weight=w)
        out["log_skill_vs_ref"] = 1 - log_loss_w(y, p, w) / log_loss_w(y, p_ref, w)
    return out


def log_loss_w(y, p, w=None, eps: float = 1e-7) -> float:
    """Mean negative log-likelihood (natural log), probabilities clipped to [eps, 1 - eps]."""
    p = np.clip(np.asarray(p, dtype="float64"), eps, 1 - eps)
    y = np.asarray(y)
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return float(np.average(ll, weights=w))


def year_bootstrap(y, p, years, p_ref=None, n_boot: int = 300, seed: int = 0,
                   metrics=("roc_auc", "pr_auc", "bss_vs_ref", "log_skill_vs_ref"), level: float = 0.90,
                   neg_fraction: float = 0.05, min_rows_to_subsample: int = 200_000) -> dict:
    """Resample whole years with replacement; return the (low, high) interval per metric.

    For speed on millions of rows, the resampling runs on all positives plus a random
    ``neg_fraction`` of negatives, re-weighted (weight 1/fraction) so every metric still
    reflects the true base rate. Point estimates elsewhere always use every row.
    """
    rng = np.random.default_rng(seed)
    y, p, years = np.asarray(y), np.asarray(p), np.asarray(years)
    p_ref = None if p_ref is None else np.asarray(p_ref)
    w = np.ones(y.size)
    if y.size > min_rows_to_subsample:
        keep = (y == 1) | (rng.random(y.size) < neg_fraction)
        w = np.where(y == 1, 1.0, 1.0 / neg_fraction)[keep]
        y, p, years = y[keep], p[keep], years[keep]
        p_ref = None if p_ref is None else p_ref[keep]
    uniq = np.unique(years)
    idx_by_year = {yr: np.flatnonzero(years == yr) for yr in uniq}
    draws = {m: [] for m in metrics}
    for _ in range(n_boot):
        pick = rng.choice(uniq, size=uniq.size, replace=True)
        idx = np.concatenate([idx_by_year[yr] for yr in pick])
        if y[idx].min() == y[idx].max():
            continue
        r = point_metrics(y[idx], p[idx], w=w[idx], p_ref=None if p_ref is None else p_ref[idx])
        for m in metrics:
            draws[m].append(r.get(m, np.nan))
    a = (1 - level) / 2
    return {f"{m}_lo": float(np.nanquantile(v, a)) if v else np.nan for m, v in draws.items()} | \
           {f"{m}_hi": float(np.nanquantile(v, 1 - a)) if v else np.nan for m, v in draws.items()}


def reliability(y, p, n_bins: int = 10) -> pd.DataFrame:
    """Observed rate per bin of predicted probability (quantile bins, so each has data)."""
    df = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), n_bins, labels=False)
    g = df.groupby("bin").agg(mean_pred=("p", "mean"), observed=("y", "mean"), n=("y", "size"))
    return g.reset_index()


def score(y, p, years, p_ref=None, n_boot: int = 300) -> dict:
    return point_metrics(y, p, p_ref=p_ref) | year_bootstrap(y, p, years, p_ref, n_boot=n_boot)
