"""Milestone 6: ensemble summaries, sources of spread and time of emergence.

Rules: docs/analysis/m6_ensemble_rules.md (committed before running).
- One vote per climate model: warming-level windows pool a model's scenarios (mean of logs for
  ratios, mean for differences) before the median over models.
- "Models agree" when >= ``agree_share`` of models share the sign of the median change.
- Sources of spread: main-effect shares of the total sum of squares in a balanced design.
- Time of emergence: first year from which the centred running-mean signal-to-noise ratio
  stays above a threshold through the last available year.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# ============================================================================ one vote per model
def model_votes(df: pd.DataFrame, value: str, keys: list[str], log: bool) -> pd.DataFrame:
    """One value per (keys..., window, climate_model). Warming-level windows pool scenarios:
    mean of log(value) (ratios) or of value (differences) across the model's scenarios."""
    d = df.copy()
    d["_v"] = np.log(d[value]) if log else d[value]
    d["_scen"] = np.where(d["window"].str.startswith("GWL"), "both", d["scenario"])
    g = d.groupby([*keys, "window", "_scen", "climate_model"], as_index=False)["_v"].mean()
    g["vote"] = np.exp(g["_v"]) if log else g["_v"]
    return g.rename(columns={"_scen": "window_scenario"}).drop(columns="_v")


def ensemble_table(votes: pd.DataFrame, keys: list[str], neutral: float, agree_share: float) -> pd.DataFrame:
    """Median, min, max over models and the sign-agreement rule. ``neutral`` = 1 for ratios,
    0 for differences."""
    rows = []
    for k, g in votes.groupby([*keys, "window", "window_scenario"]):
        v = g["vote"].to_numpy(float)
        med = float(np.median(v))
        sign = np.sign(med - neutral)
        share = float(np.mean(np.sign(v - neutral) == sign)) if sign != 0 else 0.0
        rows.append({**dict(zip([*keys, "window", "window_scenario"], k)), "n_models": len(v),
                     "median": med, "min": float(v.min()), "max": float(v.max()),
                     "share_same_sign": share, "models_agree": bool(share >= agree_share and sign != 0),
                     "few_runs": bool(len(v) < 4)})
    return pd.DataFrame(rows)


# ============================================================================ sources of spread
def spread_shares(df: pd.DataFrame, value: str, factors: list[str], log: bool = True) -> dict:
    """Share of the total sum of squares explained by each factor's main effect (balanced
    design assumed; the remainder is interactions). Returns {factor: share, 'interactions': r}."""
    y = np.log(df[value].to_numpy(float)) if log else df[value].to_numpy(float)
    d = df[factors].copy()
    d["_y"] = y
    mu = y.mean()
    total = float(((y - mu) ** 2).sum())
    out = {}
    for f in factors:
        means = d.groupby(f)["_y"].transform("mean").to_numpy()
        out[f] = float(((means - mu) ** 2).sum() / total) if total > 0 else np.nan
    out["interactions"] = 1 - sum(out.values())
    return out


# ============================================================================ time of emergence
def running_mean(x: np.ndarray, window: int) -> np.ndarray:
    """Centred running mean along axis 0 (NaN where the window isn't full or has NaN)."""
    x = np.asarray(x, float)
    out = np.full_like(x, np.nan)
    h = window // 2
    c = np.cumsum(np.vstack([np.zeros((1,) + x.shape[1:]), x]), axis=0)
    for i in range(h, x.shape[0] - h):
        out[i] = (c[i + h + 1] - c[i - h]) / window
    return out


def emergence_year(years: np.ndarray, x: np.ndarray, baseline: tuple[int, int], window: int,
                   threshold: float) -> np.ndarray:
    """Per column: the first year from which the signal-to-noise ratio stays at or beyond
    ``threshold`` (>= for positive thresholds, <= for negative) through the last year with a
    full window. NaN = not emerged. Noise = std of yearly values over ``baseline``."""
    years = np.asarray(years)
    b = (years >= baseline[0]) & (years <= baseline[1])
    mu, sd = np.nanmean(x[b], 0), np.nanstd(x[b], 0, ddof=1)
    sn = (running_mean(x, window) - mu) / np.where(sd > 0, sd, np.nan)
    ok = np.isfinite(sn).any(axis=1)
    sn, yrs = sn[ok], years[ok]
    hit = sn >= threshold if threshold > 0 else sn <= threshold
    # stays beyond from year i on: reverse cumulative AND
    stays = np.flip(np.logical_and.accumulate(np.flip(hit, 0), axis=0), 0)
    first = np.where(stays.any(0), yrs[np.argmax(stays, 0)], np.nan)
    return first.astype(float)


def ensemble_emergence(per_model: np.ndarray, min_models: int) -> tuple[np.ndarray, np.ndarray]:
    """(models, cells) emergence years (NaN = not emerged). Median counting NaN as later than
    any year; NaN where fewer than ``min_models`` emerged. Also returns the count emerged."""
    n = np.isfinite(per_model).sum(0)
    filled = np.where(np.isfinite(per_model), per_model, np.inf)
    med = np.median(filled, axis=0)
    med = np.where((n >= min_models) & np.isfinite(med), med, np.nan)
    return med, n
