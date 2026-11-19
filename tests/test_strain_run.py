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
