import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from wildfire import dataset as dsm
from wildfire import milestone4 as m4
from wildfire import phenology as ph


# ------------------------------------------------------------------ phenology
def test_ramp_thresholds_and_nan():
    out = ph.ramp([-5, -2, 1.5, 5, 9, np.nan], -2, 5)
    assert out[:5].tolist() == pytest.approx([0, 0, 0.5, 1, 1])
    assert np.isnan(out[5])


def test_daylength_known_values():
    # geometric day length (no refraction): equator 12 h; 40 N 14.85 h at the June solstice and
    # 9.15 h at the December one (published "15 h" values include refraction)
    assert ph.daylength_hours(0.0, 172) == pytest.approx(12.0, abs=0.01)
    assert ph.daylength_hours(40.0, 172) == pytest.approx(14.85, abs=0.05)
    assert ph.daylength_hours(40.0, 355) == pytest.approx(9.15, abs=0.05)


def test_daily_gsi_extremes():
    assert ph.daily_gsi(10.0, 0.5, 14.0) == pytest.approx(1.0)      # warm, moist, long days
    assert ph.daily_gsi(-5.0, 0.5, 14.0) == pytest.approx(0.0)      # frost
    assert ph.daily_gsi(10.0, 5.0, 14.0) == pytest.approx(0.0)      # very dry air
    assert ph.daily_gsi(10.0, 0.5, 9.0) == pytest.approx(0.0)       # short days
    assert ph.daily_gsi(1.5, 2.5, 10.5) == pytest.approx(0.5 * 0.5 * 0.5)


def test_gsi_is_trailing_and_bounded():
    dates = pd.date_range("2001-06-01", periods=60)
    tmin = np.full((60, 2), 10.0)
    vpd = np.full((60, 2), 0.5)
    vpd[40:, 0] = 5.0                      # air turns very dry on day 40 in cell 0
    g = ph.gsi(tmin, vpd, np.array([35.0, 35.0]), dates)
    assert np.isnan(g[:16]).all()          # needs 80 % of a 21-day window
    assert np.nanmax(g) <= 1 and np.nanmin(g) >= 0
    assert g[39, 0] == pytest.approx(1.0)  # the change can't be seen before it happens
    assert g[40, 0] < 1.0 and g[59, 0] == pytest.approx(1 - 20 / 21)
    assert g[59, 1] == pytest.approx(1.0)


def test_gsi_lower_in_dry_summer_than_moist_spring():
    dates = pd.date_range("2001-01-01", "2001-12-31")
    doy = dates.dayofyear.to_numpy()
    tmin = (5 + 12 * np.sin(2 * np.pi * (doy - 100) / 365))[:, None]
    vpd = (1.0 + 2.5 * np.clip(np.sin(2 * np.pi * (doy - 120) / 365), 0, None))[:, None]
    g = ph.gsi(tmin, vpd, np.array([34.0]), dates)[:, 0]
    assert g[dates.get_loc("2001-04-30")] > g[dates.get_loc("2001-07-31")]


# ------------------------------------------------------------- anomaly reference
def test_standardized_anomaly_reference_uses_observed_normals():
    rng = np.random.default_rng(0)
    doy = np.tile(np.arange(1, 366), 4)
    x = rng.normal(10, 2, (doy.size, 3)).astype("float32")
    ref_rows = np.ones(doy.size, bool)
    a0 = dsm.standardized_anomaly(x, doy, ref_rows)
    a1 = dsm.standardized_anomaly(x + 2.0, doy, ref_rows, reference=x)
    # +2 against the observed normals shifts every anomaly by 2 / sd (sd ~ 2): about +1
    assert np.nanmean(a1 - a0) == pytest.approx(1.0, abs=0.05)
    # without a reference the warmed series would be its own normal: no shift
    assert np.nanmean(dsm.standardized_anomaly(x + 2.0, doy, ref_rows) - a0) == pytest.approx(0, abs=1e-4)


# ------------------------------------------------------------------ spatial CV
def test_block_folds_keep_blocks_whole_and_balanced():
    lat, lon = np.meshgrid(np.arange(30.125, 36, 0.25), np.arange(-100.125, -90, 0.25), indexing="ij")
    cells = pd.DataFrame({"lat": lat.ravel(), "lon": lon.ravel()})
    folds = m4.block_folds(cells, 2.0, 5, seed=1)
    assert set(folds) == set(range(5))
    block = (np.floor((cells["lat"] + 90) / 2).astype(int).astype(str) + "_" +
             np.floor((cells["lon"] + 180) / 2).astype(int).astype(str))
    assert (pd.Series(folds).groupby(block.to_numpy()).nunique() == 1).all()
    counts = np.bincount(folds)
    assert counts.max() - counts.min() <= 64          # within one block of each other


# ------------------------------------------------------------------------ ALE
def test_ale_recovers_linear_effect():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"a": rng.normal(size=4000), "b": rng.normal(size=4000)})
    X["b"] = 0.8 * X["a"] + 0.6 * X["b"]               # correlated inputs
    logit = -2 + 1.5 * X["a"] - 0.5 * X["b"]
    y = (rng.random(4000) < 1 / (1 + np.exp(-logit))).astype(int)
    model = LogisticRegression(C=1e6).fit(X, y)
    w = np.ones(len(X))
    ale = m4.ale_1d(model, X, "a", w, n_bins=10)
    slope = np.polyfit(ale["x"], ale["ale_log_odds"], 1)[0]
    assert slope == pytest.approx(model.coef_[0][0], rel=1e-3)
    ale_b = m4.ale_1d(model, X, "b", w, n_bins=10)
    assert np.polyfit(ale_b["x"], ale_b["ale_log_odds"], 1)[0] < 0


# ------------------------------------------------------ size after discovery
class _Data:
    def __init__(self, n=12):
        self.dates = pd.date_range("2000-01-01", periods=n)
        base = np.arange(n, dtype="float32")[:, None] * np.ones((1, 2), "float32")
        self.columns = {"vpd": base.copy(), "wind": base * 2, "tmax": base + 10,
                        "vpd_mean_7d": base + 0.5, "pr_sum_7d": base * 3, "dry_streak": base + 1}


def test_after_discovery_columns_look_forward_only():
    d = _Data()
    out = m4.after_discovery_columns(d, days=(3, 7))
    assert out["vpd_max_next3d"][0, 0] == 3           # max of days 1..3
    assert out["wind_max_next7d"][2, 1] == 2 * 9      # max of days 3..9
    assert out["pr_next7d"][0, 0] == 3 * 7            # 7-day sum ending on day 7 = days 1..7
    assert out["dry_streak_next7d"][1, 0] == 8 + 1
    assert np.isnan(out["vpd_max_next3d"][-3:]).all() # past the end of the record
    assert np.isnan(out["pr_next7d"][-7:]).all()


def test_after_discovery_ignores_missing_days():
    d = _Data()
    d.columns["vpd"][2, 0] = np.nan
    out = m4.after_discovery_columns(d, days=(3,))
    assert out["vpd_max_next3d"][0, 0] == 3


def test_groups_cover_every_main_gsi_input():
    grouped = {c for cols in dsm.GROUPS.values() for c in cols}
    assert set(dsm.FEATURE_SETS["main_gsi"]) <= grouped


def test_experiment_log_is_append_only(tmp_path, monkeypatch):
    from wildfire import train as tr
    monkeypatch.setattr(tr, "REPO_ROOT", tmp_path)
    (tmp_path / "data" / "published").mkdir(parents=True)
    path = tmp_path / "data" / "published" / "experiments.csv"
    path.write_text("model,split,roc_auc,region\nold,test,0.123456789012345678,ca\n")
    before = path.read_text()
    metrics = pd.DataFrame({"model": ["new"], "split": ["test"], "subset": ["all days"], "roc_auc": [0.9]})
    tr.append_experiment_log({"region": "se", "unknown_col": 1}, metrics)
    after = path.read_text()
    assert after.startswith(before)                    # earlier rows untouched, byte for byte
    assert after[len(before):] == "new,test,0.9,se\n"
