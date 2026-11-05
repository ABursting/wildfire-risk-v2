"""Milestone 2: daily fire-weather features on the 0.25 deg grid.

Every feature is computed per cell, per day, using only that day and earlier days (trailing
windows). Nothing is averaged to months, because the Milestone 5 strain index needs daily
values (docs/DATA_DECISIONS.md section 8.1).

The same functions run on observed weather (gridMET) and on climate-model weather
(NEX-GDDP, after cleaning and bias adjustment). Both are first put into a common set of
"base" variables:

=========  =====================================  ==========
name       meaning                                units
=========  =====================================  ==========
tmax       daily maximum temperature              degC
pr         daily precipitation                    mm/day
vpd        daily mean vapour-pressure deficit     kPa
wind       daily mean 10 m wind speed             m/s
=========  =====================================  ==========

Durations (``dry_streak``) are stored as float days with ``units="days"``: v1 lost this
feature to ``timedelta64[ns]``.
"""

from __future__ import annotations

import numpy as np
import xarray as xr

KELVIN = 273.15


# ------------------------------------------------------------------------- VPD
def saturation_vapour_pressure(t_c):
    """Tetens / FAO-56 eq. 11: saturation vapour pressure (kPa) at temperature t_c (degC)."""
    return 0.6108 * np.exp(17.27 * t_c / (t_c + 237.3))


def vpd_from_tmax_tmin_rh(tmax_c, tmin_c, rh_pct):
    """Daily mean VPD (kPa) from daily max/min temperature and daily mean relative humidity.

    FAO-56 (Allen et al. 1998, eq. 12): mean saturation vapour pressure is the average of the
    values at Tmax and Tmin (not the value at the mean temperature, which underestimates it
    because the curve is convex). Actual vapour pressure = es_mean * RH/100, so
    VPD = es_mean * (1 - RH/100). RH must already be clipped to <= 100 % (see clean.py).

    NEX-GDDP corrects each variable separately, so this derived VPD can carry biases that
    neither input shows; Milestone 2 bias-adjusts the derived VPD itself against gridMET.
    """
    es = 0.5 * (saturation_vapour_pressure(tmax_c) + saturation_vapour_pressure(tmin_c))
    return es * (1.0 - np.asarray(rh_pct) / 100.0)


# --------------------------------------------------------------- base variables
def gridmet_base(ds: xr.Dataset) -> xr.Dataset:
    """gridMET (tmmx K, pr mm, vpd kPa, vs m/s) -> base variables."""
    out = xr.Dataset({
        "tmax": ds["tmmx"] - KELVIN,
        "pr": ds["pr"],
        "vpd": ds["vpd"],
        "wind": ds["vs"],
    })
    for name, units in BASE_UNITS.items():
        out[name].attrs = {"units": units}
    return out


BASE_UNITS = {"tmax": "degC", "pr": "mm/day", "vpd": "kPa", "wind": "m/s"}


# ------------------------------------------------------------------- windows
def _min_periods(window: int) -> int:
    """Allow a few missing days (masked artefacts) inside a window, but not many."""
    return max(1, int(np.ceil(0.8 * window)))


def _rolling(da: xr.DataArray, window: int, how: str, q: float | None = None) -> xr.DataArray:
    """Trailing window along time (axis 0), computed column by column with pandas so even the
    Southeast's 31,000 days x 4,160 cells never needs a (days x cells x window) copy."""
    import pandas as pd

    values = da.values
    flat = pd.DataFrame(values.reshape(values.shape[0], -1))
    r = flat.rolling(window, min_periods=_min_periods(window))
    res = r.quantile(q) if how == "quantile" else getattr(r, how)()
    return da.copy(data=res.to_numpy(dtype="float32").reshape(values.shape))


def rolling_mean(da: xr.DataArray, window: int) -> xr.DataArray:
    return _rolling(da, window, "mean")


def rolling_sum(da: xr.DataArray, window: int) -> xr.DataArray:
    """Trailing sum; a few missing days count as their window's mean (sum rescaled)."""
    return _rolling(da, window, "mean") * window


def rolling_quantile(da: xr.DataArray, window: int, q: float) -> xr.DataArray:
    return _rolling(da, window, "quantile", q)


def dry_streak(pr_mm: np.ndarray, threshold_mm: float = 1.0, cap_days: float = 120.0) -> np.ndarray:
    """Consecutive dry days (pr < threshold) ending on each day, as float days.

    Axis 0 is time. A missing day (NaN) gives NaN and restarts the count, so a gap is never
    silently treated as dry. The count is capped at ``cap_days`` (long desert droughts would
    otherwise dominate the feature's scale).
    """
    pr_mm = np.asarray(pr_mm, dtype="float64")
    out = np.empty_like(pr_mm, dtype="float32")
    run = np.zeros(pr_mm.shape[1:], dtype="float64")
    for t in range(pr_mm.shape[0]):
        p = pr_mm[t]
        missing = ~np.isfinite(p)
        run = np.where(missing, 0.0, np.where(p < threshold_mm, run + 1.0, 0.0))
        run = np.minimum(run, cap_days)
        out[t] = np.where(missing, np.nan, run)
    return out


def offshore_wind_indicator(speed: np.ndarray, direction_deg: np.ndarray,
                            sector=(0.0, 110.0), min_speed: float = 4.0) -> np.ndarray:
    """1 where the daily vector-mean wind blows FROM the north-east to east sector at
    >= ``min_speed`` m/s (Santa Ana / Diablo direction), else 0; NaN where inputs are missing.

    Diagnostic only (owner decision, DATA_DECISIONS section 1.4): NEX-GDDP has no wind
    direction, so this can't be projected. The sector and speed are a first-pass definition
    [Guessing] to be checked against known events in Milestone 4.
    """
    speed = np.asarray(speed, dtype="float64")
    direction_deg = np.asarray(direction_deg, dtype="float64")
    lo, hi = sector
    with np.errstate(invalid="ignore"):
        hit = (direction_deg >= lo) & (direction_deg <= hi) & (speed >= min_speed)
    out = hit.astype("float32")
    out[~(np.isfinite(speed) & np.isfinite(direction_deg))] = np.nan
    return out


def percentile_of_reference(values: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Per-cell percentile rank (0-100) of each value within that cell's reference sample.

    Axis 0 is time for both arrays. Used for the ERC benchmark: raw ERC isn't comparable
    across fuel types, its percentile within the cell's own training-period climate is.
    """
    out = np.full(values.shape, np.nan, dtype="float32")
    flat_v = values.reshape(values.shape[0], -1)
    flat_r = reference.reshape(reference.shape[0], -1)
    flat_o = out.reshape(out.shape[0], -1)
    for j in range(flat_v.shape[1]):
        ref = flat_r[:, j]
        ref = np.sort(ref[np.isfinite(ref)])
        if ref.size == 0:
            continue
        v = flat_v[:, j]
        ok = np.isfinite(v)
        # mean of "strictly below" and "at or below" ranks handles ties (ERC = 0 often)
        lo = np.searchsorted(ref, v[ok], side="left")
        hi = np.searchsorted(ref, v[ok], side="right")
        flat_o[ok, j] = 100.0 * (lo + hi) / (2.0 * ref.size)
    return out


# ------------------------------------------------------------ water-year rain
def _year_month(time) -> tuple[np.ndarray, np.ndarray]:
    t = xr.DataArray(time, dims="time") if not isinstance(time, xr.DataArray) else time
    return t.dt.year.values, t.dt.month.values


def wateryear_to_date(pr_mm: np.ndarray, time, start_month: int = 10) -> np.ndarray:
    """Rain since the start of the current water year (1 October by default), up to and
    including *yesterday*. Missing days count as 0. Axis 0 is time.

    Grass (fine fuel) grows on the current wet season's rain; this tracks it as it builds.
    """
    years, months = _year_month(time)
    wy = np.where(months >= start_month, years + 1, years)
    x = np.nan_to_num(np.asarray(pr_mm, dtype="float64"), nan=0.0)
    flat = x.reshape(x.shape[0], -1)
    out = np.empty_like(flat)
    for w in np.unique(wy):
        idx = np.flatnonzero(wy == w)
        c = np.cumsum(flat[idx], axis=0)
        out[idx] = c - flat[idx]          # exclude today
    out = out.reshape(x.shape).astype("float32")
    out[:, ~np.isfinite(np.asarray(pr_mm)).all(axis=0)] = np.nan   # cells with no data at all
    return out


def previous_wet_season(pr_mm: np.ndarray, time, months=(10, 4), min_coverage: float = 0.8) -> np.ndarray:
    """Total rain of the most recently *completed* wet season (October-April by default).

    For any day from May onward the season that just ended counts; from January to April the
    current season isn't finished yet, so the one before counts. NaN if that season isn't in
    the record or has less than ``min_coverage`` of its days. Replaces the earlier trailing
    183-day sum, which by 31 October held none of the previous winter's rain (found by the
    independent review, 2026-11-03).
    """
    start, end = months
    years, mon = _year_month(time)
    in_season = (mon >= start) | (mon <= end)
    season_of_day = np.where(mon >= start, years + 1, years)          # labelled by its end year
    target = np.where(mon > end, years, years - 1)                     # most recent completed
    x = np.asarray(pr_mm, dtype="float64")
    flat = x.reshape(x.shape[0], -1)
    totals = {}
    for s in np.unique(season_of_day[in_season]):
        idx = np.flatnonzero(in_season & (season_of_day == s))
        # Oct-Apr has 212 days (213 with 29 Feb); a season cut off by the record's edge has fewer
        n_expected = max(idx.size, 212) if (start, end) == (10, 4) else idx.size
        block = flat[idx]
        present = np.isfinite(block).sum(axis=0)
        with np.errstate(invalid="ignore"):
            tot = np.nansum(block, axis=0) / np.maximum(present, 1) * n_expected
        tot[present < min_coverage * n_expected] = np.nan
        totals[s] = tot
    out = np.full(flat.shape, np.nan)
    for s in np.unique(target):
        if s in totals:
            out[target == s] = totals[s]
    return out.reshape(x.shape).astype("float32")


# ---------------------------------------------------------------- the feature set
def compute_features(base: xr.Dataset, config: dict, only: list[str] | None = None) -> xr.Dataset:
    """All model features from base variables (tmax, pr, vpd, wind) on (time, lat, lon).

    ``only`` restricts the output to the named features (and skips computing the others),
    which keeps memory down for large regions.
    """
    if only is not None:
        full = _feature_names(config)
        unknown = set(only) - set(full)
        if unknown:
            raise ValueError(f"Unknown features: {sorted(unknown)}")
    f = config["features"]
    windows = f["rolling_windows_days"]
    wy_start = f["water_year_start_month"]
    wet = tuple(f["wet_season_months"])
    out = xr.Dataset(coords=base.coords)
    dims = base["pr"].dims          # (time, lat, lon) or (time, cell): any layout with time first

    want = (lambda name: True) if only is None else (lambda name: name in only)
    for v in ("vpd", "tmax", "wind"):
        if want(v):
            out[v] = base[v]
    for w in windows:
        if want(f"vpd_mean_{w}d"):
            out[f"vpd_mean_{w}d"] = rolling_mean(base["vpd"], w)
        if want(f"tmax_mean_{w}d"):
            out[f"tmax_mean_{w}d"] = rolling_mean(base["tmax"], w)
        if want(f"pr_sum_{w}d"):
            out[f"pr_sum_{w}d"] = rolling_sum(base["pr"], w)
    if want("wind_p95_30d"):
        out["wind_p95_30d"] = rolling_quantile(base["wind"], 30, 0.95)
    # Fine-fuel (grass) load proxies: the current water year's rain so far, and the last
    # completed wet season's total (which carries through the autumn fire season).
    if want("pr_wateryear_to_date"):
        out["pr_wateryear_to_date"] = (dims,
                                       wateryear_to_date(base["pr"].values, base["time"], wy_start))
    if want("pr_prev_wet_season"):
        out["pr_prev_wet_season"] = (dims,
                                     previous_wet_season(base["pr"].values, base["time"], wet))
    if want("dry_streak"):
        out["dry_streak"] = (dims, dry_streak(
            base["pr"].values, f["dry_day_threshold_mm"], f["dry_streak_cap_days"]))

    units = {"vpd": "kPa", "tmax": "degC", "wind": "m/s", "wind_p95_30d": "m/s",
             "pr_wateryear_to_date": "mm", "pr_prev_wet_season": "mm", "dry_streak": "days"}
    for w in windows:
        units.update({f"vpd_mean_{w}d": "kPa", f"tmax_mean_{w}d": "degC", f"pr_sum_{w}d": "mm"})
    for name, u in units.items():
        if name in out:
            out[name].attrs = {"units": u}
    if "pr_wateryear_to_date" in out:
        out["pr_wateryear_to_date"].attrs["long_name"] = f"rain since the water year began (month {wy_start}), to yesterday"
    if "pr_prev_wet_season" in out:
        out["pr_prev_wet_season"].attrs["long_name"] = f"rain in the last completed wet season (months {wet[0]}-{wet[1]})"
    if "dry_streak" in out:
        out["dry_streak"].attrs["long_name"] = (
            f"consecutive days with pr < {f['dry_day_threshold_mm']} mm, capped at {f['dry_streak_cap_days']}")
    return out.astype("float32")


def _feature_names(config: dict) -> list[str]:
    w = config["features"]["rolling_windows_days"]
    return (["vpd", "tmax", "wind", "wind_p95_30d", "pr_wateryear_to_date", "pr_prev_wet_season", "dry_streak"]
            + [f"{p}_{x}d" for x in w for p in ("vpd_mean", "tmax_mean", "pr_sum")])
