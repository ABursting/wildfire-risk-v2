"""Milestone 5a: MBCn, risk storage, normals, summaries."""

import numpy as np
import pandas as pd
import pytest

from wildfire import dataset as dsm
from wildfire import mbcn
from wildfire import projections as pj
from wildfire.config import load_config


def _months(n):
    return np.tile(np.arange(1, 13), n // 12 + 1)[:n]


def test_ranks_and_quantile_at():
    x = np.array([[3.0, 1.0], [1.0, 2.0], [2.0, 0.0]])
    assert (mbcn.ranks(x) == np.array([[2, 1], [0, 2], [1, 0]])).all()
    s = np.sort(np.arange(10.0))[:, None]
    # plotting position (i + 0.5) / n returns the i-th order statistic exactly
    assert np.allclose(mbcn.quantile_at(s, (np.arange(10)[:, None] + 0.5) / 10), s)


def test_qdm_additive_maps_hist_onto_obs_and_keeps_shift():
    rng = np.random.default_rng(0)
    obs = rng.normal(10, 2, (2000, 3))
    hist = rng.normal(0, 1, (2000, 3))
    proj = rng.normal(1, 1, (2000, 3))            # +1 change in the model
    h, (p,) = mbcn.qdm_additive(obs, hist, [proj])
    assert np.allclose(h.mean(0), 10, atol=0.1) and np.allclose(h.std(0), 2, atol=0.1)
    assert np.allclose(p.mean(0) - h.mean(0), 1, atol=0.1)    # the change is kept


def test_random_rotation_is_orthogonal():
    r = mbcn.random_rotation(5, np.random.default_rng(3))
    assert np.allclose(r @ r.T, np.eye(5), atol=1e-12)


def test_mbcn_restores_dependence_and_keeps_qdm_values():
    rng = np.random.default_rng(1)
    n, c = 1200, 20
    z = rng.standard_normal((n, c, 2))
    obs = {"t": 20 + 3 * z[..., 0], "v": np.exp(0.3 * (0.8 * z[..., 0] + 0.6 * z[..., 1]))}
    hist = {"t": 21 + 3 * rng.standard_normal((n, c)), "v": np.exp(0.3 * rng.standard_normal((n, c)))}
    fut = {"t": 23 + 3 * rng.standard_normal((n, c)), "v": np.exp(0.3 * rng.standard_normal((n, c)))}
    stats = {}
    h, (f,) = mbcn.apply_mbcn(obs, hist, [fut], {"obs": _months(n), "hist": _months(n), "blocks": [_months(n)]},
                              ["t", "v"], {"v"}, n_iter=15, stats=stats)
    corr = lambda d: np.median([np.corrcoef(d["t"][:, j], d["v"][:, j])[0, 1] for j in range(c)])  # noqa: E731
    assert corr(hist) < 0.1 and corr(h) > 0.6 and corr(f) > 0.5
    # identical values per cell and month: only the days they fall on change
    m = _months(n) == 4
    for v in ("t", "v"):
        assert np.allclose(np.sort(f[v][m], 0), np.sort(fut[v][m].astype("float32"), 0))
    assert stats["cell_months_skipped"] == 0


def test_mbcn_leaves_incomplete_cells_alone():
    rng = np.random.default_rng(2)
    n = 240
    obs = {"a": rng.normal(size=(n, 2)), "b": rng.normal(size=(n, 2))}
    hist = {k: v.copy() + 1 for k, v in obs.items()}
    fut = {k: rng.normal(size=(n, 2)) for k in obs}
    fut["a"][5, 1] = np.nan
    stats = {}
    _, (f,) = mbcn.apply_mbcn(obs, hist, [fut], {"obs": _months(n), "hist": _months(n), "blocks": [_months(n)]},
                              ["a", "b"], set(), n_iter=3, stats=stats)
    sel = _months(n) == _months(n)[5]
    assert np.array_equal(f["b"][sel, 1], fut["b"][sel, 1].astype("float32"))
    assert stats["cell_months_skipped"] == 1


def test_logit_storage_round_trip():
    p = np.array([[1e-7, 1e-4, 0.01], [0.3, np.nan, 0.999]], dtype="float32")
    q = pj.encode_logit(p)
    back = pj.decode_logit(q)
    assert q.dtype == np.int16
    ok = np.isfinite(p)
    assert np.isnan(back[~ok]).all()
    assert np.allclose(back[ok], p[ok], rtol=1e-3)


def test_daily_normals_match_standardized_anomaly():
    rng = np.random.default_rng(0)
    x = rng.gamma(2, 1, (900, 4)).astype("float32")
    doy = (np.arange(900) % 365) + 1
    ref = np.arange(900) < 600
    mu, sd = dsm.daily_normals(x, doy, ref)
    assert mu.shape == (365, 4)
    assert np.array_equal(dsm.apply_normals(x, doy, mu, sd), dsm.standardized_anomaly(x, doy, ref))


def test_concat_time_handles_cftime():
    import cftime
    import xarray as xr
    a = xr.CFTimeIndex([cftime.DatetimeNoLeap(2014, 12, 31)])
    b = xr.CFTimeIndex([cftime.DatetimeNoLeap(2015, 1, 1)])
    t = pj.concat_time(a, b)
    assert list(t.year) == [2014, 2015]
    d = pj.to_datetime(t)
    assert isinstance(d, pd.DatetimeIndex) and d[1] == pd.Timestamp("2015-01-01")
    p = pd.date_range("2014-12-31", periods=1)
    assert len(pj.concat_time(p, pd.date_range("2015-01-01", periods=2))) == 3


def test_gwl_windows_use_nex_members():
    g = pj.gwl_windows(load_config("california"))
    assert set(g["climate_model"]) == {"ACCESS-CM2", "MPI-ESM1-2-HR", "EC-Earth3", "FGOALS-g3", "MIROC6", "MRI-ESM2-0"}
    assert (g.loc[g["climate_model"] == "FGOALS-g3", "ensemble"] == "r3i1p1f1").all()
    assert (g["end_year"] - g["start_year"] == 19).all()


def test_yearly_summary_and_change_tables():
    config = load_config("california")
    t = pd.date_range("1991-01-01", "2100-12-31")
    n = len(t)
    cells = np.arange(3)
    trend = 1 + (t.year.to_numpy() - 1991) / 109          # risk doubles by 2100
    risk = (1e-3 * trend[:, None] * np.ones((1, 3))).astype("float32")
    cols = {k: np.ones((n, 3), dtype="float32") for k in
            ["vpd", "vpd_mean_30d", "tmax_mean_30d", "pr_wateryear_to_date_anom", "pr_prev_wet_season_anom", "pr_daily"]}
    cell_max = {"vpd": np.full(3, 0.5), "vpd_mean_30d": np.full(3, 2.0), "tmax_mean_30d": np.full(3, 2.0)}
    ys = pj.yearly_summary(t, risk, cols, cell_max, cells, config)
    assert ys["years"][0] == 1991 and ys["years"][-1] == 2100
    assert np.allclose(ys["novel_vpd"], 1) and np.allclose(ys["novel_vpd_mean_30d"], 0)
    # by 2100 every day is above the baseline 95th percentile
    assert ys["extreme_days"][-1, 0] == 365
    changes, per_cell = pj.change_tables(config, [(("M", "ssp585", "qdm", "tfree"), ys["years"],
                                                   {k: v for k, v in ys.items() if k != "years"})])
    late = changes[changes["window"] == "late_century"].iloc[0]
    expected = trend[(t.year >= 2071)].mean() / trend[(t.year <= 2020)].mean()
    assert late["risk_annual_mean_ratio"] == pytest.approx(expected, rel=1e-3)
    assert set(per_cell["window"]) == {"mid_century", "late_century"}


def test_hist_stats_noise_comparison():
    config = load_config("california")
    t = pd.date_range("1992-01-01", "2014-12-31")
    rng = np.random.default_rng(0)
    r = rng.gamma(2, 1e-3, (len(t), 5)).astype("float32")
    thr = np.percentile(r, 95, axis=0)
    a = pj.hist_stats(t, r, config, thr)
    b = pj.hist_stats(t, r * 2, config, thr)
    c = pj.compare_stats(b, a)
    assert c["season_mean"] == pytest.approx(np.log(2), rel=1e-6)
    assert c["cycle_max"] == pytest.approx(np.log(2), rel=1e-6)


def test_fast_predict_matches_sklearn():
    from sklearn.ensemble import HistGradientBoostingClassifier
    rng = np.random.default_rng(0)
    X = rng.normal(size=(3000, 4)).astype("float32")
    y = (X[:, 0] + 0.5 * X[:, 1] + rng.normal(size=3000) > 1).astype(int)
    m = HistGradientBoostingClassifier(max_iter=30, monotonic_cst=[1, 0, 0, -1], random_state=0).fit(X, y)
    assert np.allclose(pj.fast_predict(m, X), m.predict_proba(X)[:, 1], rtol=1e-5, atol=1e-7)


def test_write_risk_round_trip(tmp_path):
    import xarray as xr
    t = pd.date_range("1991-01-01", periods=5)
    cells = pd.DataFrame({"lat": [35.125, 35.375], "lon": [-120.125, -120.125]})
    p = np.array([[np.nan, 0.01], [1e-5, 0.2], [0.5, 1e-3], [0.02, np.nan], [3e-6, 0.9]], dtype="float32")
    pj.write_risk(tmp_path / "r.nc", t, pj.encode_logit(p), cells, {"region": "test"})
    with xr.open_dataset(tmp_path / "r.nc") as ds:
        lg = ds["risk_logit"].values
        assert ds["lat"].values[1] == 35.375
    back = 1 / (1 + np.exp(-lg))
    ok = np.isfinite(p)
    assert np.array_equal(np.isfinite(back), ok)
    assert np.allclose(back[ok], p[ok], rtol=1e-3)


def test_binned_residuals_detect_tilt():
    from wildfire import residuals
    rng = np.random.default_rng(0)
    x = rng.uniform(0, 1, 200_000)
    p_true = 0.01 + 0.04 * x
    y = (rng.random(len(x)) < p_true).astype(int)
    good = residuals.binned_table(x, y, p_true, 10)
    flat = residuals.binned_table(x, y, np.full(len(x), p_true.mean()), 10)   # misses the slope
    assert good["z"].abs().max() < 4
    assert flat["relative_to_overall"].iloc[-1] > 1.4 and flat["relative_to_overall"].iloc[0] < 0.6


def test_tilt_by_year_flags_a_too_steep_model():
    from wildfire import residuals
    rng = np.random.default_rng(1)
    n = 300_000
    x = rng.uniform(0, 1, n)
    years = rng.integers(2000, 2010, n)
    y = (rng.random(n) < 0.01 + 0.01 * x).astype(int)          # true: doubles across x
    steep = 0.005 + 0.04 * x                                  # model: x9 across x
    t = residuals.tilt_by_year(x, y, steep, years, n_boot=200)
    assert t["rel_high"] < 0.85 and t["rel_high_ci"][1] < 1 and t["rel_low"] > 1
    right = residuals.tilt_by_year(x, y, 0.01 + 0.01 * x, years, n_boot=200)
    assert 0.9 < right["rel_high"] < 1.1


def test_trigger_without_sign_check(tmp_path):
    """Regions with raw_sign_check: null (the Southeast) still get a trigger table."""
    import pandas as pd
    from wildfire import projections as pj
    pd.DataFrame({"method": "qdm", "version": "tfree", "climate_model": ["A", "B", "C"],
                  "n_exceed": [1, 1, 0], "exceeds_noise": ["p90", "p90", None]}).to_csv(
        tmp_path / "historical_check.csv", index=False)
    pd.DataFrame({"method": "qdm", "version": "tfree", "window": "late_century", "scenario": "ssp585",
                  "climate_model": ["A", "B", "C"], "risk_season_mean_ratio": [1.2, 1.1, 1.3]}).to_csv(
        tmp_path / "changes.csv", index=False)
    cfg = {"projections": {"primary_version": "tfree", "raw_sign_check": None, "trigger_min_models": 3}}
    df = pj.trigger(cfg, tmp_path)
    assert len(df) == 3 and not df["sign_disagrees"].any()
    assert int(df["region_models_failing"].iloc[0]) == 2 and not bool(df["region_trigger_fires"].iloc[0])


def test_regional_mean_does_not_depend_on_the_parts():
    t = pd.date_range("2000-01-01", "2000-03-31")
    r = np.random.default_rng(0).random((len(t), 7)).astype("float32")
    r[:, 2] = np.nan                   # a cell that never has data
    r[:5] = np.nan
    whole = pj.monthly_regional(t, r)
    tot, n = [sum(x) for x in zip(*[pj.daily_sum(r[:, c]) for c in np.array_split(np.arange(7), 3)])]
    pd.testing.assert_frame_equal(pj.monthly_from_daily(t, tot, n), whole, rtol=1e-12)
    jan = np.nanmean(np.nanmean(r[5:31].astype(float), axis=1))
    assert np.isclose(whole["risk"].iloc[0], jan)
