"""Tests for the Milestone 1 download and subset helpers (no network access needed)."""

import json

import cftime
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from wildfire import download as dl
from wildfire.config import load_config

CA = {"lat": [32.5, 42.0], "lon": [-124.5, -114.0]}


# ---------------------------------------------------------------- grid and cropping
def test_region_grid_cell_centres():
    lat, lon = dl.region_grid(CA)
    assert lat[0] == 32.625 and lat[-1] == 41.875 and len(lat) == 38
    assert lon[0] == -124.375 and lon[-1] == -114.125 and len(lon) == 42
    assert np.allclose(np.diff(lat), 0.25)


def test_crop_to_grid_handles_0_360_longitudes():
    lat = np.arange(30.125, 45, 0.25)
    lon = np.arange(230.125, 250, 0.25)  # 0..360 convention, as NEX-GDDP files use
    ds = xr.Dataset({"hurs": (("time", "lat", "lon"), np.ones((2, lat.size, lon.size)))},
                    coords={"time": [0, 1], "lat": lat, "lon": lon})
    out = dl.crop_to_grid(ds, CA)
    g_lat, g_lon = dl.region_grid(CA)
    assert out["hurs"].shape == (2, len(g_lat), len(g_lon))
    assert np.allclose(out["lon"], g_lon)


def test_block_mean_averages_fine_cells_and_masks_ocean():
    region = {"lat": [32.5, 33.0], "lon": [-120.0, -119.5]}  # 2 x 2 coarse cells
    g_lat, g_lon = dl.region_grid(region)
    step = 1 / 24  # gridMET spacing
    lat = np.arange(32.5 + step / 2, 33.0, step)[::-1]  # north -> south, like gridMET
    lon = np.arange(-120.0 + step / 2, -119.5, step)
    values = np.zeros((1, lat.size, lon.size))
    values[0, lat > 32.75, :] = 10.0  # northern row of coarse cells = 10, southern = 0
    values[0, (lat < 32.75)[:, None] & (lon > -119.75)[None, :]] = np.nan  # SE cell all ocean
    out = dl.block_mean(values, lat, lon, g_lat, g_lon)
    assert out.shape == (1, 2, 2)
    assert np.allclose(out[0, 1, :], 10.0)  # north (grid lat ascending -> index 1)
    assert out[0, 0, 0] == 0.0
    assert np.isnan(out[0, 0, 1])


def test_block_mean_ignores_scattered_nans():
    g_lat, g_lon = np.array([32.625]), np.array([-119.875])
    lat = np.linspace(32.5 + 1 / 48, 32.75 - 1 / 48, 6)
    lon = np.linspace(-120 + 1 / 48, -119.75 - 1 / 48, 6)
    values = np.full((1, 6, 6), 4.0)
    values[0, 0, 0] = np.nan
    assert dl.block_mean(values, lat, lon, g_lat, g_lon)[0, 0, 0] == pytest.approx(4.0)


def test_wind_direction_mean_wraps_around_north():
    g_lat, g_lon = np.array([32.625]), np.array([-119.875])
    lat = np.array([32.6, 32.65])
    lon = np.array([-119.9, -119.85])
    direction = np.array([[[350.0, 10.0], [350.0, 10.0]]])  # naive mean would say 180
    speed = np.ones_like(direction)
    out = dl.wind_direction_mean(speed, direction, lat, lon, g_lat, g_lon)
    assert min(out[0, 0, 0], 360 - out[0, 0, 0]) < 1e-3


# ---------------------------------------------------------------- NEX-GDDP helpers
def test_pick_latest_versions():
    keys = [
        "x/tasmax_day_M_ssp245_r1i1p1f1_gn_2015.nc",
        "x/tasmax_day_M_ssp245_r1i1p1f1_gn_2015_v2.0.nc",
        "x/tasmax_day_M_ssp245_r1i1p1f1_gn_2016.nc",
        "x/tasmax_day_M_ssp245_r1i1p1f1_gn_2016_v1.1.nc",
        "x/tasmax_day_M_ssp245_r1i1p1f1_gn_2017.nc",
        "x/index.html",
    ]
    assert dl.pick_latest_versions(keys) == {2015: "2.0", 2016: "1.1", 2017: None}


def test_nex_filename_and_ncss_url_include_time_bounds():
    fname = dl.nex_filename("hurs", "MIROC6", "ssp585", "r1i1p1f1", "gn", 2050, "2.0")
    assert fname == "hurs_day_MIROC6_ssp585_r1i1p1f1_gn_2050_v2.0.nc"
    url = dl.nex_ncss_url("https://h/ncss", "MIROC6", "ssp585", "r1i1p1f1", "hurs", fname, CA, 2050)
    assert "time_start=2050-01-01" in url and "time_end=2050-12-31" in url
    assert "north=42.125" in url and "west=-124.625" in url
    assert url.startswith("https://h/ncss/MIROC6/ssp585/r1i1p1f1/hurs/" + fname)


def _year(calendar, year, n):
    times = [cftime.datetime(year, 1, 1, calendar=calendar) + pd.Timedelta(days=i) for i in range(n)]
    data = np.ones((n, 2, 2))
    return xr.DataArray(data, dims=("time", "lat", "lon"), coords={"time": times}, name="tasmax")


def test_validate_daily_accepts_calendars_and_rejects_bad_years():
    dl.validate_daily(_year("noleap", 2050, 365), 2050)
    dl.validate_daily(_year("360_day", 2050, 360), 2050)
    dl.validate_daily(_year("standard", 2048, 366), 2048)
    with pytest.raises(ValueError, match="time steps"):
        dl.validate_daily(_year("noleap", 2050, 1), 2050)  # NCSS without time bounds
    bad = _year("noleap", 2050, 365)
    bad[10] = np.nan
    with pytest.raises(ValueError, match="entirely NaN"):
        dl.validate_daily(bad, 2050)


# ---------------------------------------------------------------- fire records and PL
def test_julian_to_datetime():
    out = dl.julian_to_datetime([2453403.5, np.nan])
    assert out[0] == pd.Timestamp("2005-02-02") and pd.isna(out[1])


def test_subset_fires_filters_bbox_and_state():
    df = pd.DataFrame({
        "LATITUDE": [34.0, 34.0, 50.0], "LONGITUDE": [-118.0, -115.0, -118.0],
        "STATE": ["CA", "NV", "CA"], "DISCOVERY_DATE": [2453403.5] * 3, "CONT_DATE": [np.nan] * 3,
    })
    out = dl.subset_fires(df, CA | {"states": ["CA"]})
    assert len(out) == 1 and out["DISCOVERY_DATE"][0] == pd.Timestamp("2005-02-02")
    assert len(dl.subset_fires(df, CA | {"states": []})) == 2  # empty = whole bbox


def test_parse_pl_changes_matches_2024_report_totals():
    text = (
        "Elevated from PL 1 to PL 2 on May 21 • Elevated from PL 2 to PL 3 on June 28 • "
        "Elevated from PL 3 to PL 4 on July 10 • Elevated from PL 4 to PL 5 on July 18 • "
        "Decreased from PL 5 to PL 4 on August 22 • Elevated from PL 4 to PL 5 on September 6 • "
        "Decreased from PL 5 to PL4 on September 20 • Decreased from PL 4 to PL 3 on September 26 • "
        "Elevated from PL 3 to PL 4 on October 4 • Elevated from PL 4 to PL 5 on October 8 • "
        "Decreased from PL 5 to PL 4 on October 18 • Decreased from PL 4 to PL 3 on October 22 • "
        "Decreased from PL 3 to PL 2 on October 29 • Decreased from PL 2 to PL 1 on November 13"
    )
    daily = dl.parse_pl_changes(text, 2024)
    counts = daily["pl"].value_counts().to_dict()
    # The NICC 2024 report's own table: 190 / 53 / 27 / 37 / 59 days at PL 1-5.
    assert counts == {1: 190, 2: 53, 3: 27, 4: 37, 5: 59}


def test_parse_npl_xlsx_ignores_summary_block(tmp_path):
    path = tmp_path / "pl.xlsx"
    with pd.ExcelWriter(path) as w:
        for month in ["JAN", "FEB"]:
            n = 31 if month == "JAN" else 28
            rows = [[f"{month} Preparedness Levels", None, None], ["Day", 2000, 2001]]
            rows += [[d, 1, 2] for d in range(1, n + 1)]
            rows += [[None, None, None], [1, 25, 0], [2, 6, 28]]  # "days at level" summary
            pd.DataFrame(rows).to_excel(w, sheet_name=month, header=False, index=False)
    out = dl.parse_npl_xlsx(path)
    assert len(out) == 2 * (31 + 28)
    assert set(out["pl"]) == {1, 2}


# ---------------------------------------------------------------- idempotency and budget
def test_sidecar_verification_detects_changes(tmp_path):
    f = tmp_path / "a.nc"
    f.write_bytes(b"hello")
    assert not dl.is_verified(f)
    dl.write_sidecar(f, dataset="test")
    assert dl.is_verified(f)
    f.write_bytes(b"tampered")
    assert not dl.is_verified(f)


def test_budget_stops_before_exceeding_and_persists(tmp_path):
    ledger = tmp_path / "ledger.json"
    b = dl.Budget(limit_gb=1, ledger=ledger)
    b.add(int(0.9e9))
    with pytest.raises(dl.BudgetExceeded):
        b.check(0.2e9)
    assert dl.Budget(limit_gb=1, ledger=ledger).total == pytest.approx(0.9e9)
    assert json.loads(ledger.read_text())["milestone_1"] == pytest.approx(0.9e9)


def test_budget_from_config_uses_owner_override():
    assert dl.Budget.from_config(load_config("california")).limit == 40e9


def test_http_get_retries_then_succeeds(tmp_path, monkeypatch):
    calls = {"n": 0}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def raise_for_status(self):
            if calls["n"] == 1:
                raise OSError("transient")

        def iter_content(self, n):
            yield b"abc"

    class Sess:
        def get(self, url, stream, timeout):
            calls["n"] += 1
            return Resp()

    monkeypatch.setattr(dl, "_session", lambda: Sess())
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)
    b = dl.Budget(limit_gb=1)
    n = dl.http_get("https://x", tmp_path / "f.bin", b)
    assert n == 3 and (tmp_path / "f.bin").read_bytes() == b"abc" and calls["n"] == 2
    assert not (tmp_path / "f.bin.part").exists()


def test_summarize():
    s = dl.summarize(np.array([1.0, 2.0, np.nan, 3.0]))
    assert s["nan_pct"] == 25.0 and s["min"] == 1 and s["median"] == 2 and s["max"] == 3
