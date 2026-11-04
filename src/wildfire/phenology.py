"""Milestone 4: vegetation green-up from weather, the Growing Season Index (GSI).

Why: in the Southeast the driest-air days fall in May-September, when vegetation is green and
large fires are rare (audit 2, finding 2.4). A model that only sees weather can't tell "dry and
green" from "dry and cured", so it may attribute the summer lull to heat. GSI is a weather-only
index of how green (physiologically active) vegetation is, so it can be computed from
climate-model output as well as from observations.

Definition (Jolly, Nemani & Running 2005, *Global Change Biology* 11:619-632; used for live
fuel moisture in the US National Fire Danger Rating System, 2016 version). Each day gets three
indicators between 0 (vegetation dormant) and 1 (unconstrained):

=========  ==========================  ======================
indicator  0 at or below               1 at or above
=========  ==========================  ======================
iTmin      Tmin -2 degC                Tmin 5 degC
iVPD       VPD 4.1 kPa (reversed)      VPD 0.9 kPa (reversed)
iPhoto     daylength 10 h              daylength 11 h
=========  ==========================  ======================

iVPD runs the other way: low VPD (moist air) -> 1. The daily index is the product, and GSI is
its **trailing** 21-day mean (Jolly et al. use a 21-day moving average; trailing keeps every
model input backward-looking, so it can't see the future).

GSI is dimensionless, 0-1. Linear ramps between the thresholds.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TMIN_RANGE_C = (-2.0, 5.0)
VPD_RANGE_KPA = (0.9, 4.1)
DAYLENGTH_RANGE_H = (10.0, 11.0)
WINDOW_DAYS = 21


def ramp(x, lo: float, hi: float):
    """0 at or below ``lo``, 1 at or above ``hi``, linear between; NaN stays NaN."""
    x = np.asarray(x, dtype="float64")
    return np.clip((x - lo) / (hi - lo), 0.0, 1.0)


def daylength_hours(lat_deg, doy):
    """Hours from sunrise to sunset (astronomical, no refraction) for latitude(s) and day(s) of
    year. Uses the standard declination approximation (Cooper 1969):
    decl = 23.45 deg x sin(2 pi (284 + doy) / 365). Broadcasts ``lat_deg`` against ``doy``."""
    lat = np.deg2rad(np.asarray(lat_deg, dtype="float64"))
    decl = np.deg2rad(23.45) * np.sin(2 * np.pi * (284 + np.asarray(doy, dtype="float64")) / 365.0)
    cos_h = np.clip(-np.tan(lat) * np.tan(decl), -1.0, 1.0)
    return 24.0 / np.pi * np.arccos(cos_h)


def daily_gsi(tmin_c, vpd_kpa, daylength_h):
    """The daily (unsmoothed) index: iTmin x iVPD x iPhoto."""
    i_tmin = ramp(tmin_c, *TMIN_RANGE_C)
    i_vpd = 1.0 - ramp(vpd_kpa, *VPD_RANGE_KPA)
    i_photo = ramp(daylength_h, *DAYLENGTH_RANGE_H)
    return i_tmin * i_vpd * i_photo


def gsi(tmin_c: np.ndarray, vpd_kpa: np.ndarray, lat_deg: np.ndarray, dates: pd.DatetimeIndex,
        window: int = WINDOW_DAYS) -> np.ndarray:
    """GSI on a (days, cells) array: trailing ``window``-day mean of the daily index.

    ``lat_deg`` is (cells,). A window needs at least 80 % of its days present, like the other
    rolling features (features._min_periods).
    """
    tmin_c = np.asarray(tmin_c, dtype="float64")
    doy = np.asarray(dates.dayofyear)
    day_h = daylength_hours(np.asarray(lat_deg)[None, :], doy[:, None])
    daily = daily_gsi(tmin_c, vpd_kpa, day_h)
    daily[~(np.isfinite(tmin_c) & np.isfinite(np.asarray(vpd_kpa, dtype="float64")))] = np.nan
    min_periods = max(1, int(np.ceil(0.8 * window)))
    out = pd.DataFrame(daily).rolling(window, min_periods=min_periods).mean()
    return out.to_numpy(dtype="float32")
