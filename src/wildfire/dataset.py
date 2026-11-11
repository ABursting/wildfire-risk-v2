"""Milestone 3: the modelling table, one row per in-region cell-day.

Columns come in three groups (owner decision A, 2026-11-03):

1. **Weather** (from ``features_gridmet_v<N>.nc``, Milestone 2): VPD, temperature, wind, rain
   windows, dry streak, water-year rain.
2. **Weather relative to the cell's own normal**: standardized anomalies (z-scores) against that
   cell's mean and spread for the same time of year (a 31-day window around the date) over the
   training years (1992-2014).
   Unlike percentiles they keep growing when the future goes beyond anything observed, so the
   model can tell "unusually dry *for this place*" from "dry because it's a desert".
3. **Static place descriptors**: LANDFIRE fire-regime shares and burnable fraction (vegetation,
   not derived from fire records), plus each cell's long-term mean VPD and annual rain
   (1992-2014 normals). These let the model learn that a desert's dry air means little fuel.

The ERC percentile is kept as a column for the benchmark but is **not** a model input.
Anomaly and normal statistics come from training years only, so nothing from 2015-2024 leaks
into the inputs.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
import xarray as xr

from wildfire import labels as lb
from wildfire.milestone2 import published_dir, region_mask

log = logging.getLogger(__name__)

WEATHER = ["vpd", "tmax", "wind", "vpd_mean_7d", "vpd_mean_30d", "tmax_mean_7d", "tmax_mean_30d",
           "pr_sum_7d", "pr_sum_30d", "wind_p95_30d", "pr_wateryear_to_date", "pr_prev_wet_season",
           "dry_streak"]
ANOMALY_OF = ["vpd", "vpd_mean_30d", "tmax_mean_30d", "wind_p95_30d", "pr_wateryear_to_date",
              "pr_prev_wet_season"]
STATIC = ["frg_I_share", "frg_II_share", "frg_III_share", "frg_IV_share", "frg_V_share",
          "burnable_fraction", "vpd_normal", "pr_normal_annual"]
BENCHMARK_ONLY = ["erc_pct"]

# Milestone 4: vegetation green-up from weather (Growing Season Index, ``phenology.gsi``), for
# the Southeast "season trap" (audit 2, finding 2.4). Needs gridMET daily minimum temperature.
GREENUP = ["gsi"]

FEATURE_SETS = {
    # weather only: what the reviewer warned can learn "desert dryness = low risk"
    "weather": WEATHER,
    # the main model (owner decision A)
    "main": WEATHER + [f"{v}_anom" for v in ANOMALY_OF] + STATIC,
    # Milestone 4 candidate: the main inputs plus green-up
    "main_gsi": WEATHER + [f"{v}_anom" for v in ANOMALY_OF] + STATIC + GREENUP,
}

# Inputs grouped by physical meaning, for grouped importance (Milestone 4). Correlated inputs
# (e.g. the 1-, 7- and 30-day VPD, or the two water-year rain totals, Spearman 0.996 in CA
# summer) share credit unpredictably when scored one by one, so they're scored together.
GROUPS = {
    "air dryness (VPD)": ["vpd", "vpd_mean_7d", "vpd_mean_30d", "vpd_anom", "vpd_mean_30d_anom"],
    "temperature": ["tmax", "tmax_mean_7d", "tmax_mean_30d", "tmax_mean_30d_anom"],
    "wind": ["wind", "wind_p95_30d", "wind_p95_30d_anom"],
    "recent rain and dry streak": ["pr_sum_7d", "pr_sum_30d", "dry_streak"],
    "seasonal rain (fuel growth)": ["pr_wateryear_to_date", "pr_prev_wet_season",
                                    "pr_wateryear_to_date_anom", "pr_prev_wet_season_anom"],
    "green-up (GSI)": ["gsi"],
    "vegetation (LANDFIRE)": ["frg_I_share", "frg_II_share", "frg_III_share", "frg_IV_share",
                              "frg_V_share", "burnable_fraction"],
    "place climate normals": ["vpd_normal", "pr_normal_annual"],
}
WEATHER_GROUPS = ["air dryness (VPD)", "temperature", "wind", "recent rain and dry streak",
                  "seasonal rain (fuel growth)", "green-up (GSI)"]
PLACE_GROUPS = ["vegetation (LANDFIRE)", "place climate normals"]

# Physically expected direction of each input's effect on risk, all else equal.
# +1: more of it never lowers risk; -1: never raises risk; 0: free (ambiguous physics).
MONOTONIC = {
    "vpd": 1, "wind": 1, "vpd_mean_7d": 1, "vpd_mean_30d": 1, "wind_p95_30d": 1, "dry_streak": 1,
    "pr_sum_7d": -1, "pr_sum_30d": -1,
    "vpd_anom": 1, "vpd_mean_30d_anom": 1, "wind_p95_30d_anom": 1,
    # Milestone 4 size stage: weather in the days after discovery (owner decision H). Drier,
    # windier days after a start never make it less likely to grow; rain afterwards never more.
    "vpd_max_next3d": 1, "vpd_max_next7d": 1, "vpd_mean_next7d": 1,
    "wind_max_next3d": 1, "wind_max_next7d": 1, "dry_streak_next7d": 1, "pr_next7d": -1,
    # Temperature is left FREE (owner decision F, 2026-11-04): at the same VPD, warmer air means
    # higher relative humidity, so "hotter never lowers risk" isn't clearly physical. In the
    # Southeast the constraint decided the sign of the temperature effect (audit 2, finding 2.4).
    # Water-year and last-season rain grow grass (more fuel) but also wet the land: left free.
}


# Owner decision J (2026-11-04): carry a temperature-CONSTRAINED variant alongside the main
# (temperature-free) model into projections, because the data can't choose between them and
# their warming responses differ (CA x1.21 vs x1.37, SE x1.05 vs x1.29 for +2 C).
TEMPERATURE_FEATURES = {"tmax": 1, "tmax_mean_7d": 1, "tmax_mean_30d": 1, "tmax_mean_30d_anom": 1}


def latest_features_path(config: dict):
    paths = sorted(config["paths"]["processed"].glob("features_gridmet_v*.nc"),
                   key=lambda p: int(p.stem.split("_v")[-1]))
    if not paths:
        raise FileNotFoundError("Run scripts/features.py --steps gridmet first")
    return paths[-1]


@dataclass
class RegionData:
    """All in-region cell-days for a region, as (days, cells) arrays."""
    dates: pd.DatetimeIndex
    cells: pd.DataFrame          # one row per in-region cell (from cells.csv)
    columns: dict                # name -> (days, cells) float32
    static: dict                 # name -> (cells,) float32
    start: np.ndarray            # (days, cells) uint8
    big: np.ndarray
    max_acres: np.ndarray
    period: np.ndarray           # (days,) 'train' / 'validate' / 'test' / ''
    source: str


def load_region(config: dict, label_kwargs: dict | None = None, greenup: bool = False) -> RegionData:
    """Load the modelling arrays. ``greenup=True`` also loads gridMET daily minimum temperature
    (``tmin``, degC) and computes the Growing Season Index (``gsi``, Milestone 4)."""
    mask = region_mask(config)
    cells = pd.read_csv(published_dir(config) / "cells.csv")
    cells = cells.sort_values(["lat", "lon"]).reset_index(drop=True)
    in_region = cells["in_region"].to_numpy().reshape(mask.shape)
    assert (in_region == mask).all()
    cells_in = cells[cells["in_region"]].reset_index(drop=True)

    lo, hi = config["labels"]["years"]
    path = latest_features_path(config)
    columns = {}
    with xr.open_dataset(path) as ds:
        t = ds.indexes["time"]
        sel = (t.year >= lo) & (t.year <= hi)
        dates = t[sel]
        for v in WEATHER + ["erc_pct"]:
            columns[v] = ds[v].values[sel][:, mask].astype("float32")
    if greenup:
        from wildfire import phenology
        from wildfire.milestone2 import load_gridmet
        tmin = load_gridmet(config, "tmmn")          # K, (time, lat, lon), 1991-2024
        tmin = tmin.sel(time=slice(str(lo - 1), str(hi)))
        t_all = tmin.indexes["time"]
        tmin_c = (tmin.values[:, mask] - 273.15).astype("float32")
        with xr.open_dataset(path) as ds:
            vpd_all = ds["vpd"].sel(time=t_all).values[:, mask]
        g = phenology.gsi(tmin_c, vpd_all, cells_in["lat"].to_numpy(), t_all)
        keep = t_all.get_indexer(dates)
        assert (keep >= 0).all(), "tmmn files don't cover the label years"
        columns["tmin"] = tmin_c[keep]
        columns["gsi"] = g[keep]
    period = lb.period_of(dates, config["periods"])
    arrays, stats = lb.build_labels(config, mask, dates, **(label_kwargs or {}))
    log.info("Labels %s: %s", config["region"]["name"], stats)

    train = period == "train"
    doy = dates.dayofyear.to_numpy()
    for v in ANOMALY_OF:
        columns[f"{v}_anom"] = standardized_anomaly(columns[v], doy, train)
    static = {c: cells_in[c].to_numpy(dtype="float32") for c in STATIC[:6]}
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        static["vpd_normal"] = np.nanmean(columns["vpd"][train], axis=0).astype("float32")
        # daily rain isn't in the feature file; the mean 30-day sum / 30 is the mean daily rain
        static["pr_normal_annual"] = (np.nanmean(columns["pr_sum_30d"][train], axis=0) / 30 * 365.25).astype("float32")
    return RegionData(dates, cells_in, columns, static, arrays["start"][:, mask], arrays["big"][:, mask],
                      arrays["max_acres"][:, mask], period, str(path.name))


def standardized_anomaly(x: np.ndarray, doy: np.ndarray, ref_rows: np.ndarray,
                         half_window: int = 15, reference: np.ndarray | None = None) -> np.ndarray:
    """(x - mean) / sd per cell and day of year, with mean and sd taken over the reference rows
    within +/- ``half_window`` days of that date (wrapping around the new year).

    A smooth daily normal, not a calendar-month one: a monthly normal jumps on the 1st, so the
    average California day looked -1.1 sd "dry for June" on 1 June and +1.5 on 30 June
    (audit 2, finding 2.7). Mean and sd come from ``ref_rows`` (training years) only. A floor on
    sd avoids huge values where a date barely varies (e.g. desert rain). 29 February is treated
    as day 59.

    ``reference`` (same shape as ``x``) supplies the values the normals are computed from, if
    they differ from ``x``: e.g. warmed weather scored against the observed training normals
    (Milestone 4 warming test).
    """
    ref_x = x if reference is None else reference
    mu, sd = daily_normals(ref_x, doy, ref_rows, half_window)
    return apply_normals(x, doy, mu, sd)


def daily_normals(ref_x: np.ndarray, doy: np.ndarray, ref_rows: np.ndarray,
                  half_window: int = 15) -> tuple[np.ndarray, np.ndarray]:
    """Per-cell mean and floored sd for each day of year 1-365 -> two (365, cells) arrays,
    from the ``ref_rows`` of ``ref_x`` within +/- ``half_window`` days of each date.

    Split out of ``standardized_anomaly`` (Milestone 5a) so climate-model weather can be
    expressed against the *observed* gridMET training normals: the normals are computed once
    from gridMET and applied to any series with ``apply_normals``.
    """
    d = np.minimum(np.asarray(doy), 365)
    shape = (365,) + ref_x.shape[1:]
    dt = ref_x.dtype if np.issubdtype(ref_x.dtype, np.floating) else np.float64   # keeps M3/M4 numbers bit-identical
    mu_all = np.full(shape, np.nan, dtype=dt)
    sd_all = np.full(shape, np.nan, dtype=dt)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for k in range(1, 366):
            dist = np.abs(d - k)
            near = np.minimum(dist, 365 - dist) <= half_window
            ref = ref_x[ref_rows & near]
            mu = np.nanmean(ref, axis=0)
            sd = np.nanstd(ref, axis=0)
            floor = 0.05 * np.nanmax(sd) if np.isfinite(sd).any() else 1.0
            mu_all[k - 1] = mu
            sd_all[k - 1] = np.maximum(np.nan_to_num(sd, nan=floor), max(floor, 1e-6))
    return mu_all, sd_all


def apply_normals(x: np.ndarray, doy: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> np.ndarray:
    """(x - mu[doy]) / sd[doy] for (days, cells) ``x``. Day of year is capped at 365, exactly as
    in ``standardized_anomaly``."""
    d = np.minimum(np.asarray(doy), 365) - 1
    return ((x - mu[d]) / sd[d]).astype("float32")


def table(data: RegionData, period: str, feature_set: str, neg_fraction: float | None = None,
          seed: int = 0, season_months=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rows for one period. Returns (X, meta). ``meta`` holds labels, weights and keys.

    With ``neg_fraction`` (training), all positives are kept and that fraction of negatives
    sampled at random; negatives get weight 1/fraction so the weighted data matches the true
    base rate. Without it (validation/test), every cell-day is returned with weight 1.
    """
    rows = np.flatnonzero(data.period == period)
    if season_months is not None:
        rows = rows[np.isin(data.dates[rows].month, season_months)]
    n_cells = len(data.cells)
    y = data.start[rows]                                   # (days, cells)
    keep = np.ones(y.shape, dtype=bool)
    weight = np.ones(y.shape, dtype="float32")
    if neg_fraction is not None:
        rng = np.random.default_rng(seed)
        draw = rng.random(y.shape) < neg_fraction
        keep = (y == 1) | draw
        weight[y == 0] = 1.0 / neg_fraction
    # a row is unusable if the core weather is missing (record edges)
    keep &= np.isfinite(data.columns["vpd_mean_30d"][rows])
    d_idx, c_idx = np.nonzero(keep)
    cols = {}
    for name in FEATURE_SETS[feature_set]:
        if name in data.static:
            cols[name] = data.static[name][c_idx]
        else:
            cols[name] = data.columns[name][rows][d_idx, c_idx]
    X = pd.DataFrame(cols)
    dates = data.dates[rows][d_idx]
    meta = pd.DataFrame({
        "date": dates, "year": dates.year, "month": dates.month, "cell": c_idx,
        "start": y[d_idx, c_idx].astype("int8"), "big": data.big[rows][d_idx, c_idx].astype("int8"),
        "max_acres": data.max_acres[rows][d_idx, c_idx], "weight": weight[d_idx, c_idx],
        "erc_pct": data.columns["erc_pct"][rows][d_idx, c_idx],
    })
    assert len(X) == len(meta) and n_cells == data.start.shape[1]
    return X, meta
