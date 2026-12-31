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

from itertools import combinations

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


# ============================================================================ old six vs new N
def _center(v: np.ndarray, log: bool) -> float:
    return float(np.exp(np.mean(np.log(v)))) if log else float(np.mean(v))


def subset_comparison(votes: pd.DataFrame, keys: list[str], old_models: list[str], log: bool,
                      coverage: float = 0.9) -> pd.DataFrame:
    """Is the old models' result distinguishable from other same-size draws out of all N models?

    For each group: the MEAN vote (geometric for ratios) of the old models against the means of
    every same-size subset of all models. ``distinguishable`` = outside the middle ``coverage``.
    The mean, not the median: with 9 or 10 models so many six-model subsets share one median that
    a median version can never fire (design-check finding 7.1). Medians are still reported, as the
    headline. ``distinguishable`` is empty (None) when an old model is absent from the group or
    nothing was added. False means "can't be told apart from the choice of models", not "luck"."""
    rows = []
    for k, g in votes.groupby([*keys, "window", "window_scenario"]):
        s = g.set_index("climate_model")["vote"].astype(float)
        old, new = s[s.index.isin(old_models)], s[~s.index.isin(old_models)]
        row = {**dict(zip([*keys, "window", "window_scenario"], k)), "n_old": len(old), "n_all": len(s),
               "median_old": float(old.median()), "median_all": float(s.median()),
               "mean_old": _center(old.to_numpy(), log) if len(old) else np.nan, "mean_all": _center(s.to_numpy(), log),
               "subset_low": np.nan, "subset_high": np.nan, "distinguishable": None,
               "old_min": float(old.min()), "old_max": float(old.max()),
               "new_models": "; ".join(f"{m} {v:.3f}" for m, v in new.items()),
               "new_outside_old_range": int(((new < old.min()) | (new > old.max())).sum()) if len(old) else 0}
        if len(old) == len(old_models) and len(new):
            means = [_center(np.array(c), log) for c in combinations(s.to_numpy(), len(old))]
            lo, hi = np.quantile(means, [(1 - coverage) / 2, (1 + coverage) / 2])
            tol = 1e-9 * max(1.0, abs(row["mean_old"]))
            row.update(subset_low=float(lo), subset_high=float(hi),
                       distinguishable=bool(row["mean_old"] < lo - tol or row["mean_old"] > hi + tol))
        rows.append(row)
    return pd.DataFrame(rows)


def leave_one_out(votes: pd.DataFrame, keys: list[str], neutral: float, agree_share: float,
                  models: list[str]) -> pd.DataFrame:
    """The ensemble table repeated without each of ``models`` in turn (related models aren't
    independent votes, finding 7.7)."""
    present = [m for m in models if (votes["climate_model"] == m).any()]
    tabs = [ensemble_table(votes[votes["climate_model"] != m], keys, neutral, agree_share).assign(left_out=m)
            for m in present]
    return pd.concat(tabs, ignore_index=True) if tabs else pd.DataFrame()


def emergence_subsets(per_model: np.ndarray, models: list[str], old_models: list[str], min_models: int,
                      horizon: int, coverage: float = 0.9) -> dict:
    """Share of cells emerged by ``horizon`` in the old models and in every same-size subset of all
    models, each with the SAME count rule (``min_models`` of ``len(old_models)``). Shares from 6
    and N models under different rules aren't comparable (finding 7.4)."""
    if not set(old_models) <= set(models):
        raise ValueError(f"Old models missing: {sorted(set(old_models) - set(models))}")

    def share(idx):
        med, _ = ensemble_emergence(per_model[list(idx)], min_models)
        return float(np.mean(np.isfinite(med) & (med <= horizon)))
    old = share([models.index(m) for m in old_models])
    subs = np.array([share(c) for c in combinations(range(len(models)), len(old_models))])
    lo, hi = np.quantile(subs, [(1 - coverage) / 2, (1 + coverage) / 2])
    return {"n_models": len(models), "share_old": old, "share_subsets_mean": float(subs.mean()),
            "subset_low": float(lo), "subset_high": float(hi)}


def emergence_without(per_model: np.ndarray, models: list[str], leave_out: list[str], needed, horizon: int) -> list[dict]:
    """Share of cells emerged by ``horizon`` with each of ``leave_out`` removed in turn. ``needed(n)``
    gives how many of ``n`` models must emerge."""
    rows = []
    for m in [m for m in leave_out if m in models]:
        keep = [i for i, x in enumerate(models) if x != m]
        med, _ = ensemble_emergence(per_model[keep], needed(len(keep)))
        rows.append({"left_out": m, "n_models": len(keep), "models_needed": needed(len(keep)),
                     "share_cells": float(np.mean(np.isfinite(med) & (med <= horizon)))})
    return rows
