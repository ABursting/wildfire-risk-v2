import numpy as np
import pandas as pd

from wildfire import strain_run as sr


def test_auc_and_spearman_basic():
    y = np.array([0, 0, 1, 1], bool)
    assert sr._auc(np.array([0.1, 0.2, 0.8, 0.9]), y) == 1.0
    assert sr._auc(np.array([0.5, 0.5, 0.5, 0.5]), y) == 0.5
    assert np.isnan(sr._auc(np.array([1.0, 2.0]), np.array([0, 0], bool)))
    assert abs(sr._spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1) < 1e-12
    assert abs(sr._spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1) < 1e-12


def test_doy_anomaly_removes_seasonal_cycle():
    t = pd.date_range("2000-01-01", "2009-12-31")
    s = pd.Series(np.sin(2 * np.pi * t.dayofyear / 365.25) * 10, index=t)
    a = sr.doy_climatology_anomaly(s)
    assert a.abs().max() < 0.5          # only smoothing error remains


def test_pl_climatology_excludes_own_year():
    t = pd.date_range("2000-01-01", "2003-12-31")
    high = pd.Series(t.year == 2001, index=t)          # only 2001 is at PL >= 4
    c = sr.pl_climatology(high)
    assert (c[t.year == 2001] == 0).all()               # its own year is left out
    mid = c[(t.year == 2000) & (t.dayofyear == 180)].iloc[0]
    assert abs(mid - 1 / 3) < 1e-9                      # 1 of the 3 other years


def test_year_bootstrap_interval_contains_estimate():
    rng = np.random.default_rng(0)
    f = pd.DataFrame({"year": np.repeat(np.arange(20), 10), "a": rng.normal(size=200)})
    f["b"] = f.a + rng.normal(scale=0.5, size=200)
    est, (lo, hi) = sr.year_bootstrap(f, lambda g: sr._spearman(g.a, g.b), 200, rng)
    assert lo <= est <= hi and lo > 0


def test_high_from_uses_own_baseline():
    t = pd.date_range("1990-01-01", "2010-12-31")
    x = pd.Series(np.r_[np.linspace(0, 1, (t.year <= 2000).sum()), np.ones((t.year > 2000).sum())], index=t)
    h = sr.high_from(x, (1990, 2000), 0.95)
    assert abs(h[t.year <= 2000].mean() - 0.05) < 0.01
    assert h[t.year > 2000].all()


def test_replay_select_seasons_picks_showcase_and_distinct_miss():
    from wildfire import replay as rp
    t = pd.date_range("2015-01-01", "2024-12-31")
    risk = np.ones((len(t), 2))
    risk[t.year == 2019] *= 5                       # model thinks 2019 is the big year
    fires = pd.DataFrame({"date": pd.to_datetime([f"{y}-07-01" for y in range(2015, 2025) for _ in range(y - 2014)])})
    sel = rp.select_seasons(t, risk, fires, [6, 7, 8])
    assert sel.loc[sel.role == "showcase", "year"].item() == 2024      # most observed
    assert sel.loc[sel.role == "miss", "year"].item() == 2019          # largest rank disagreement


def test_change_table_uses_given_baseline_years():
    import pandas as pd
    from wildfire import strain_run as sr
    years = list(range(1992, 2101))
    y = pd.DataFrame({"year": years, "climate_model": "M", "scenario": "ssp585", "method": "hybrid",
                      "version": "tfree", "index_variant": "starts",
                      "high_days": [2.0 if yr == 1992 else 10.0 for yr in years],   # partial first year
                      "core_span_days": 5.0, "longest_run_days": 1.0, "expected_starts": 1.0})
    gwl = pd.DataFrame(columns=["climate_model", "scenario", "warming_level", "start_year", "end_year"])
    with_92 = sr.change_table(y, gwl, (1992, 2020)).set_index("window")
    without = sr.change_table(y, gwl, (1993, 2020)).set_index("window")
    assert without.loc["late_century", "high_days_change"] == 0.0
    assert with_92.loc["late_century", "high_days_change"] > 0      # the partial year inflates the change


def test_replay_frames_round_trip():
    import base64
    import numpy as np
    import pandas as pd
    from wildfire import replay
    times = pd.date_range("2020-01-01", "2021-12-31")
    rng = np.random.default_rng(0)
    risk = 10 ** rng.uniform(-5, -2, (len(times), 3))
    risk[5, 1] = np.nan
    fires = pd.DataFrame({"date": pd.to_datetime(["2020-07-04", "2021-07-04"]), "LATITUDE": [1.0, 2.0],
                          "LONGITUDE": [3.0, 4.0], "FIRE_SIZE": [150.0, 900.0], "FIRE_NAME": ["A", "B"]})
    out = replay.replay_frames(times, risk, np.array([1., 2., 3.]), np.array([4., 5., 6.]), fires, 2020, [6, 7, 8])
    q = np.frombuffer(base64.b64decode(out["risk_b64"]), dtype="uint8").reshape(len(out["dates"]), 3)
    assert len(out["dates"]) == 92 and out["dates"][0] == "2020-06-01"
    assert q.max() <= 255 and len(out["fires"]) == 1 and out["fires"][0]["day"] == 33
    # decoding a level gives back the risk to within one level's width
    lo, hi = out["scale"]["log10_lo"], out["scale"]["log10_hi"]
    sel = np.flatnonzero((times.year == 2020) & times.month.isin([6, 7, 8]))
    back = lo + q / 254 * (hi - lo)
    ok = q < 254
    ok &= (q > 0)
    assert np.all(np.abs(back[ok] - np.log10(risk[sel])[ok]) <= (hi - lo) / 254)


def test_site_validation_and_strain_base(tmp_path):
    import pandas as pd
    from wildfire import site_data
    d = tmp_path / "published" / "x" / "milestone4" / "milestone4_v1"
    d.mkdir(parents=True)
    pd.DataFrame({"block_deg": [2.0, 2.0, 1.0], "split": ["test", "test", "test"],
                  "forecast": ["ordinary model (all cells)", "reference_cell_climatology (has seen the place)", "ordinary model (all cells)"],
                  "subset": ["fire season"] * 3, "roc_auc": [0.81234, 0.7, 0.9]}).to_csv(d / "spatial_cv.csv", index=False)
    pd.DataFrame({"year": [2015, 2015, 2016, 2016], "model": ["hgb_main", "benchmark_climatology"] * 2,
                  "roc_auc": [0.8, 0.7, 0.6, 0.7]}).to_csv(d / "per_year.csv", index=False)
    cfg = {"projections": {"feature_set": "main"}}
    import wildfire.site_data as sd
    orig = sd.published_dir
    sd.published_dir = lambda c: tmp_path / "published" / "x"
    try:
        v = site_data.validation_summary(cfg)
    finally:
        sd.published_dir = orig
    assert {"forecast": "model", "subset": "fire season", "roc_auc": 0.812} in v["forecasts"]
    assert all(r["roc_auc"] != 0.9 for r in v["forecasts"])          # 1-degree blocks excluded
    assert v["years"] == {"n": 2, "beats_cell_history": 1, "first": 2015, "last": 2016}
    m6 = tmp_path / "m6"; m6.mkdir()
    pd.DataFrame({"method": ["qdm"] * 3, "index_variant": ["starts"] * 3, "window": ["GWL 2.0C"] * 3,
                  "version": ["tfree", "tfree", "tcons"], "high_days_base": [17.0, 19.0, 18.0]}).to_csv(m6 / "strain_changes.csv", index=False)
    assert site_data.strain_base(m6, "qdm") == {"tcons": 18.0, "tfree": 18.0}
