"""Milestone 2: map each NEX-GDDP climate model onto gridMET with quantile delta mapping (QDM).

Why this step exists
--------------------
The fire model is trained on gridMET weather (Milestone 3) but projected with climate-model
weather (Milestone 5). NASA already bias-corrected NEX-GDDP, but against a different
observational dataset (GMFD), and VPD is derived from three separately-corrected variables.
So each model's weather has to be put on gridMET's footing first, or the fire model would
see systematically different inputs in the future than it saw in training.

What QDM does (Cannon, Sobie & Murdock 2015, J. Climate 28, 6938-6959)
-----------------------------------------------------------------------
For each grid cell, calendar month and variable:
1. Find each model day's rank (quantile ``tau``) within the model's own climate *at that time*
   (a 30-year window around the day).
2. Look up gridMET's 1991-2014 value at the same rank.
3. Add back how much the model's climate changed at that rank since 1991-2014:
   a difference for temperature, a ratio for precipitation, VPD and wind.

Over 1991-2014 this is ordinary quantile mapping (the model's distribution becomes
gridMET's). In the future it keeps the model's own projected change at every quantile, which
plain quantile mapping can distort. The model's day-to-day weather sequence (which days are
extreme, and which cells are extreme together) is untouched, because each value keeps its rank.
"""

from __future__ import annotations

import numpy as np
import xarray as xr

# additive for temperature, multiplicative (ratio) for bounded-at-zero variables
# tmin added in Milestone 5a (owner decision K: GSI needs bias-adjusted minimum temperature)
KIND = {"tmax": "add", "tmin": "add", "pr": "mul", "vpd": "mul", "wind": "mul"}
N_QUANTILES = 100
WET_DAY_MM = 0.1        # below this, precipitation is treated as dry (zero) after adjustment
TINY = {"pr": WET_DAY_MM, "vpd": 1e-3, "wind": 1e-2}   # jitter ceiling for zeros (ratio safety)
TAUS = (np.arange(N_QUANTILES) + 0.5) / N_QUANTILES


def months_of(da: xr.DataArray) -> np.ndarray:
    return da["time"].dt.month.values


def years_of(da: xr.DataArray) -> np.ndarray:
    return da["time"].dt.year.values


def _jitter_zeros(x: np.ndarray, var: str, rng: np.random.Generator) -> np.ndarray:
    """Replace zeros (and tiny values) with small random positive numbers so ratios are defined
    (standard practice for multiplicative QDM; Cannon et al. 2015 section 3)."""
    if KIND[var] != "mul":
        return x
    t = TINY[var]
    x = x.copy()
    low = np.isfinite(x) & (x < t)
    x[low] = rng.uniform(t / 100, t, size=int(low.sum()))
    return x


def _quantiles(x: np.ndarray) -> np.ndarray:
    """Quantiles at TAUS along axis 0 (time), ignoring NaN; all-NaN columns give NaN."""
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            return np.nanquantile(x, TAUS, axis=0)


def _cdf(x: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Rank of each value of x (time, cells) within quantile table q (N_QUANTILES, cells)."""
    out = np.full(x.shape, np.nan)
    for j in range(x.shape[1]):
        qj = q[:, j]
        if not np.all(np.isfinite(qj)):
            continue
        out[:, j] = np.interp(x[:, j], qj, TAUS, left=TAUS[0], right=TAUS[-1])
    return out


def _inv(tau: np.ndarray, q: np.ndarray) -> np.ndarray:
    out = np.full(tau.shape, np.nan)
    for j in range(tau.shape[1]):
        qj = q[:, j]
        if not np.all(np.isfinite(qj)):
            continue
        out[:, j] = np.interp(tau[:, j], TAUS, qj)
    return out


def fit_reference(obs: xr.DataArray, hist: xr.DataArray, var: str, seed: int = 0) -> dict:
    """Quantile tables per calendar month for gridMET (obs) and the model's historical run."""
    rng = np.random.default_rng(seed)
    o = _jitter_zeros(obs.values.reshape(obs.shape[0], -1).astype("float64"), var, rng)
    h = _jitter_zeros(hist.values.reshape(hist.shape[0], -1).astype("float64"), var, rng)
    mo, mh = months_of(obs), months_of(hist)
    return {"var": var, "shape": obs.shape[1:],
            "obs": {m: _quantiles(o[mo == m]) for m in range(1, 13)},
            "hist": {m: _quantiles(h[mh == m]) for m in range(1, 13)}}


def _adjust_block(x: np.ndarray, q_obs: np.ndarray, q_hist: np.ndarray, q_proj: np.ndarray,
                  kind: str) -> np.ndarray:
    tau = _cdf(x, q_proj)
    hist_at_tau = _inv(tau, q_hist)
    obs_at_tau = _inv(tau, q_obs)
    if kind == "add":
        return obs_at_tau + (x - hist_at_tau)
    with np.errstate(divide="ignore", invalid="ignore"):
        return obs_at_tau * (x / hist_at_tau)


def adjust(model: xr.DataArray, ref: dict, window_years: int = 30, step_years: int = 10,
           seed: int = 1) -> xr.DataArray:
    """Apply QDM to a model series (historical or future), in blocks of ``step_years``.

    Each block's "model climate" is the ``window_years`` around it (clipped to the series),
    so a 2085 day is ranked against 2071-2100 of the same run. For a 1991-2014 series the
    window is the whole series, which reduces QDM to plain quantile mapping.
    """
    var, kind = ref["var"], KIND[ref["var"]]
    rng = np.random.default_rng(seed)
    x_all = _jitter_zeros(model.values.reshape(model.shape[0], -1).astype("float64"), var, rng)
    years, months = years_of(model), months_of(model)
    y0, y1 = int(years.min()), int(years.max())
    out = np.full(x_all.shape, np.nan)
    if y1 - y0 + 1 <= window_years:
        blocks = [(y0, y1, y0, y1)]
    else:
        blocks = []
        for b0 in range(y0, y1 + 1, step_years):
            b1 = min(b0 + step_years - 1, y1)
            mid = (b0 + b1) / 2
            w0 = int(round(mid - window_years / 2 + 0.5))
            w0 = min(max(w0, y0), y1 - window_years + 1)
            blocks.append((b0, b1, w0, w0 + window_years - 1))
    for b0, b1, w0, w1 in blocks:
        in_window = (years >= w0) & (years <= w1)
        in_block = (years >= b0) & (years <= b1)
        for m in range(1, 13):
            sel_w = in_window & (months == m)
            sel_b = in_block & (months == m)
            if not sel_b.any():
                continue
            q_proj = _quantiles(x_all[sel_w])
            out[sel_b] = _adjust_block(x_all[sel_b], ref["obs"][m], ref["hist"][m], q_proj, kind)
    if var == "pr":
        out[out < WET_DAY_MM] = 0.0
    elif kind == "mul":
        out = np.maximum(out, 0.0)
    out[~np.isfinite(model.values.reshape(model.shape[0], -1))] = np.nan
    res = model.copy(data=out.reshape(model.shape).astype("float32"))
    res.attrs = dict(model.attrs, bias_adjustment="QDM to gridMET 1991-2014 (Cannon et al. 2015)")
    return res


# ---------------------------------------------------------------------- diagnostics
def distribution_bias(model: np.ndarray, obs: np.ndarray, qs=(0.1, 0.5, 0.9, 0.99)) -> dict:
    """Median over cells of (model - obs) for the mean and selected quantiles (axis 0 = time)."""
    m = model.reshape(model.shape[0], -1)
    o = obs.reshape(obs.shape[0], -1)
    ok = np.isfinite(m).any(axis=0) & np.isfinite(o).any(axis=0)
    out = {"mean": float(np.nanmedian(np.nanmean(m[:, ok], 0) - np.nanmean(o[:, ok], 0)))}
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        qm, qo = np.nanquantile(m[:, ok], qs, axis=0), np.nanquantile(o[:, ok], qs, axis=0)
    for i, q in enumerate(qs):
        out[f"p{int(q * 100)}"] = float(np.nanmedian(qm[i] - qo[i]))
    return out


def extreme_cell_counts(x: np.ndarray, thresholds: np.ndarray) -> np.ndarray:
    """Number of cells above their own threshold on each day (axis 0 = time)."""
    flat = x.reshape(x.shape[0], -1)
    thr = thresholds.reshape(-1)
    ok = np.isfinite(thr)
    with np.errstate(invalid="ignore"):
        return (flat[:, ok] > thr[ok]).sum(axis=1)
