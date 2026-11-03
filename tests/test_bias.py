"""Tests for quantile delta mapping on synthetic data with known answers."""

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from wildfire import bias


def _series(values, start):
    t = pd.date_range(start, periods=values.shape[0], freq="D")
    return xr.DataArray(values, dims=("time", "lat", "lon"),
                        coords={"time": t, "lat": np.arange(values.shape[1]), "lon": np.arange(values.shape[2])})


def test_qdm_temperature_fixes_bias_and_keeps_warming():
    rng = np.random.default_rng(0)
    n_hist, n_fut = 24 * 365, 30 * 365
    obs = _series(rng.normal(20, 3, (n_hist, 2, 2)), "1991-01-01")
    hist = _series(rng.normal(22, 4, (n_hist, 2, 2)), "1991-01-01")      # +2 C, too variable
    fut = _series(rng.normal(25, 4, (n_fut, 2, 2)), "2071-01-01")        # +3 C warming
    ref = bias.fit_reference(obs, hist, "tmax")
    adj_h = bias.adjust(hist, ref)
    adj_f = bias.adjust(fut, ref)
    assert float(adj_h.mean()) == pytest.approx(20, abs=0.1)
    assert float(adj_h.std()) == pytest.approx(3, abs=0.1)
    # the model's +3 C change survives the adjustment
    assert float(adj_f.mean() - adj_h.mean()) == pytest.approx(3, abs=0.15)


def test_qdm_precip_keeps_relative_change_and_dry_days():
    rng = np.random.default_rng(1)
    n = 24 * 365
    wet = lambda p, scale, shape: np.where(rng.random(shape) < p, rng.gamma(0.8, scale, shape), 0.0)
    obs = _series(wet(0.3, 10, (n, 2, 2)), "1991-01-01")
    hist = _series(wet(0.3, 6, (n, 2, 2)), "1991-01-01")                 # too little rain
    fut = _series(wet(0.3, 6 * 1.2, (30 * 365, 2, 2)), "2071-01-01")    # +20 % rain
    ref = bias.fit_reference(obs, hist, "pr")
    adj_h = bias.adjust(hist, ref)
    adj_f = bias.adjust(fut, ref)
    assert float(adj_h.mean()) == pytest.approx(float(obs.mean()), rel=0.05)
    assert float(adj_f.mean() / adj_h.mean()) == pytest.approx(1.2, rel=0.05)
    assert float((adj_h == 0).mean()) == pytest.approx(0.7, abs=0.02)   # dry days stay dry
    assert float(adj_h.min()) >= 0


def test_qdm_preserves_day_ranks_and_missing_values():
    rng = np.random.default_rng(2)
    n = 24 * 365
    obs = _series(rng.gamma(2, 1, (n, 1, 2)), "1991-01-01")
    hist = _series(rng.gamma(2, 2, (n, 1, 2)), "1991-01-01")
    hist[100, 0, 0] = np.nan
    adj = bias.adjust(hist, bias.fit_reference(obs, hist, "vpd"))
    assert np.isnan(adj[100, 0, 0])
    jan = (hist["time"].dt.month == 1).values
    h, a = hist.values[jan, 0, 1], adj.values[jan, 0, 1]
    assert np.corrcoef(np.argsort(np.argsort(h)), np.argsort(np.argsort(a)))[0, 1] > 0.999


def test_extreme_cell_counts():
    x = np.array([[[1.0, 5.0]], [[3.0, 6.0]]])
    thr = np.array([[2.0, 5.5]])
    assert bias.extreme_cell_counts(x, thr).tolist() == [0, 2]


def test_novelty_fractions_cell_vs_region():
    from wildfire.milestone2 import novelty_fractions
    ref = np.array([[[1.0, 5.0]], [[2.0, 6.0]]])            # cell maxima 2 and 6; region max 6
    fut = np.array([[[3.0, 5.0]], [[4.0, 7.0]]])
    mask = np.array([[True, True]])
    out = novelty_fractions(fut, ref, mask)
    assert out["share_above_cell_max"] == 0.75               # 3, 4 (cell 1) and 7 (cell 2)
    assert out["share_above_region_max"] == 0.25             # only 7
