"""Tests for the Milestone 2 cleaning rules (synthetic arrays, no data files)."""

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from wildfire import clean


def test_clip_hurs_only_touches_values_above_100():
    x = np.array([50.0, 100.0, 101.5, 104.9, np.nan])
    out, counts = clean.clip_hurs(x)
    assert np.allclose(out[:4], [50, 100, 100, 100]) and np.isnan(out[4])
    assert counts == {"hurs_clipped": 2}


def test_mask_pr_removes_only_impossible_rain():
    x = np.array([0.0, 120.0, 299.9, 1293.4])
    out, counts = clean.mask_pr(x)
    assert np.isnan(out[3]) and np.allclose(out[:3], x[:3])
    assert counts["pr_masked"] == 1


def test_temp_spike_detects_out_and_back_only():
    # day 2: -61 C spike (out and back) -> flagged
    # day 5: a real 30 K cold front that stays cold -> NOT flagged
    t = np.array([265, 265, 212, 262, 262, 232, 232, 233], dtype=float)
    mask = clean.temp_spikes(t[:, None, None])[:, 0, 0]
    assert mask.tolist() == [False, False, True, False, False, False, False, False]


def test_clean_tasmax_keeps_record_heat_but_counts_it():
    x = np.full((5, 1, 1), 330.0)  # 56.85 C for 5 days: a heat wave, not a spike
    out, counts = clean.clean_array("tasmax", x)
    assert np.all(np.isfinite(out))
    assert counts == {"temp_spikes_masked": 0, "tasmax_above_record_kept": 5}


def test_to_canonical_units_converts_pr_and_fixes_missing_tasmin_units():
    pr = xr.DataArray(np.array([1e-4]), dims="time", attrs={"units": "kg m-2 s-1"})
    assert clean.to_canonical_units("pr", pr).values[0] == pytest.approx(8.64)
    tmin = xr.DataArray(np.array([270.0, 290.0]), dims="time", attrs={})
    assert clean.to_canonical_units("tasmin", tmin).attrs["units"] == "K"
    with pytest.raises(ValueError):
        clean.to_canonical_units("tasmin", xr.DataArray(np.array([10.0, 30.0]), dims="time"))


def test_normalize_time_drops_noon_for_both_calendars():
    import cftime
    std = xr.DataArray([1, 2], dims="time", coords={"time": pd.to_datetime(["2000-01-01 12:00", "2000-01-02 12:00"])})
    assert str(clean.normalize_time(std).time.values[0])[:19] == "2000-01-01T00:00:00"
    nl = xr.DataArray([1], dims="time", coords={"time": [cftime.DatetimeNoLeap(2000, 3, 1, 12)]})
    assert clean.normalize_time(nl).time.values[0].hour == 0


def test_pr_cap_keeps_hurricane_rain_but_removes_desert_spikes():
    record = np.array([[40.0, 569.0], [np.nan, 120.0]])     # desert cell, hurricane cell, ocean, other
    cap = clean.pr_cap_from_record(record)
    assert np.allclose(cap, [[300, 1138], [1138, 300]])
    x = np.array([[[620.0, 700.0], [5.0, 280.0]]])           # one day
    out, counts = clean.mask_pr(x, cap)
    assert np.isnan(out[0, 0, 0])                            # 620 mm in a desert cell: removed
    assert out[0, 0, 1] == 700.0                             # 700 mm where 569 mm was observed: kept
    assert counts["pr_masked"] == 1
