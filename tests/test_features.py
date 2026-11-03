"""Tests for the Milestone 2 feature functions on small synthetic arrays."""

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from wildfire import features as ft
from wildfire.config import load_config


def test_saturation_vapour_pressure_textbook_values():
    # FAO-56 Annex 2 table: es(20 C) = 2.338 kPa, es(30 C) = 4.243 kPa
    assert ft.saturation_vapour_pressure(20.0) == pytest.approx(2.338, abs=1e-3)
    assert ft.saturation_vapour_pressure(30.0) == pytest.approx(4.243, abs=1e-3)


def test_vpd_formula_and_physical_limits():
    # es_mean = (4.243 + 2.338)/2 = 3.2905; RH 40 % -> VPD = 0.6 * 3.2905
    assert ft.vpd_from_tmax_tmin_rh(30.0, 20.0, 40.0) == pytest.approx(1.9743, abs=1e-3)
    assert ft.vpd_from_tmax_tmin_rh(30.0, 20.0, 100.0) == pytest.approx(0.0)
    # hotter and drier -> larger VPD
    assert ft.vpd_from_tmax_tmin_rh(35, 20, 20) > ft.vpd_from_tmax_tmin_rh(30, 20, 40)


def test_dry_streak_counts_restarts_and_caps():
    pr = np.array([5, 0, 0, 0.5, 2, 0, np.nan, 0, 0], dtype=float)[:, None]
    out = ft.dry_streak(pr, threshold_mm=1.0, cap_days=120)[:, 0]
    expected = [0, 1, 2, 3, 0, 1, np.nan, 1, 2]
    assert np.allclose(out, expected, equal_nan=True)
    assert out.dtype == np.float32
    capped = ft.dry_streak(np.zeros((10, 1)), cap_days=4)[:, 0]
    assert capped.max() == 4


def test_rolling_windows_are_trailing_and_tolerate_few_gaps():
    t = pd.date_range("2000-01-01", periods=10)
    da = xr.DataArray(np.arange(10, dtype="float32")[:, None, None], dims=("time", "lat", "lon"),
                      coords={"time": t, "lat": [0.0], "lon": [0.0]})
    m = ft.rolling_mean(da, 5)[:, 0, 0].values
    assert np.isnan(m[2])            # fewer than 4 of 5 days available yet
    assert m[4] == pytest.approx(2)  # mean of days 0..4 (trailing, not centred)
    s = ft.rolling_sum(da, 5)[:, 0, 0].values
    assert s[9] == pytest.approx(35)
    gap = da.copy(); gap[7] = np.nan
    assert ft.rolling_sum(gap, 5)[9, 0, 0] == pytest.approx((5 + 6 + 8 + 9) / 4 * 5)
    q = ft.rolling_quantile(da, 5, 1.0)[:, 0, 0].values
    assert q[9] == pytest.approx(9)


def test_offshore_indicator_sector_speed_and_missing():
    spd = np.array([6.0, 6.0, 2.0, 6.0, np.nan])
    dirn = np.array([45.0, 270.0, 45.0, 110.0, 45.0])
    assert np.allclose(ft.offshore_wind_indicator(spd, dirn), [1, 0, 0, 1, np.nan], equal_nan=True)


def test_percentile_of_reference_per_cell_and_ties():
    ref = np.array([[0, 10], [0, 20], [0, 30], [10, 40]], dtype=float)
    vals = np.array([[0, 40], [10, 5]], dtype=float)
    p = ft.percentile_of_reference(vals, ref)
    assert p[0, 0] == pytest.approx(37.5)   # three ties at 0 among 4 -> mid-rank
    assert p[0, 1] == pytest.approx(87.5)   # equal to the max
    assert p[1, 1] == pytest.approx(0.0)    # below everything


def test_compute_features_shapes_units_and_float_days():
    cfg = load_config("california")
    n = 400
    t = pd.date_range("2000-01-01", periods=n)
    rng = np.random.default_rng(0)
    shape = (n, 2, 3)
    base = xr.Dataset({
        "tmax": (("time", "lat", "lon"), rng.normal(25, 5, shape)),
        "pr": (("time", "lat", "lon"), rng.exponential(1.0, shape)),
        "vpd": (("time", "lat", "lon"), rng.gamma(2.0, 0.5, shape)),
        "wind": (("time", "lat", "lon"), rng.gamma(3.0, 1.0, shape)),
    }, coords={"time": t, "lat": [1.0, 2.0], "lon": [1.0, 2.0, 3.0]})
    out = ft.compute_features(base, cfg)
    assert out["dry_streak"].attrs["units"] == "days" and out["dry_streak"].dtype == np.float32
    assert {"vpd_mean_7d", "vpd_mean_30d", "pr_sum_30d", "wind_p95_30d",
            "pr_wateryear_to_date", "pr_prev_wet_season"} <= set(out)
    assert all(out[v].shape == shape for v in out.data_vars)
    assert out["pr_prev_wet_season"].attrs["units"] == "mm"


def test_compute_features_only_subset():
    cfg = load_config("california")
    t = pd.date_range("2000-01-01", periods=60)
    base = xr.Dataset({v: (("time", "lat", "lon"), np.ones((60, 1, 1))) for v in ["tmax", "pr", "vpd", "wind"]},
                      coords={"time": t, "lat": [0.0], "lon": [0.0]})
    out = ft.compute_features(base, cfg, only=["dry_streak", "vpd_mean_30d"])
    assert set(out.data_vars) == {"dry_streak", "vpd_mean_30d"}
    with pytest.raises(ValueError):
        ft.compute_features(base, cfg, only=["nope"])


def test_wateryear_to_date_resets_on_1_october_and_excludes_today():
    t = pd.date_range("2000-09-29", "2000-10-03")
    pr = np.array([1.0, 2.0, 4.0, 8.0, 16.0])[:, None]
    out = ft.wateryear_to_date(pr, t, start_month=10)[:, 0]
    # 29 Sep: 0 (record starts), 30 Sep: 1; 1 Oct resets to 0; 2 Oct: 4; 3 Oct: 4+8
    assert out.tolist() == [0, 1, 0, 4, 12]


def test_previous_wet_season_uses_last_completed_oct_apr_total():
    t = pd.date_range("1999-10-01", "2001-12-31")
    pr = np.ones((t.size, 1))
    pr[(t.year == 2000) & (t.month <= 4), 0] = 2.0          # the 1999-2000 season is wetter
    out = ft.previous_wet_season(pr, t)[:, 0]
    s = pd.Series(out, index=t)
    oct_apr_2000 = 31 + 30 + 31 + 31 * 2 + 29 * 2 + 31 * 2 + 30 * 2   # Oct-Dec 1999 at 1, Jan-Apr 2000 at 2
    assert np.isnan(s["2000-03-15"])                         # 1998-99 season not in the record
    assert s["2000-08-15"] == pytest.approx(oct_apr_2000)    # summer: the season that just ended
    assert s["2000-10-31"] == pytest.approx(oct_apr_2000)    # autumn: still last winter (the old bug)
    assert s["2001-03-15"] == pytest.approx(oct_apr_2000)    # Jan-Apr: season not finished yet
    assert s["2001-06-01"] == pytest.approx(212)             # 2000-01 season, all 1 mm days
