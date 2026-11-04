"""Tests for Milestone 3 training helpers and metrics (synthetic data)."""

import numpy as np
import pandas as pd
import pytest

from wildfire import dataset as dsm
from wildfire import evaluate as ev
from wildfire import train


def test_standardized_anomaly_uses_reference_rows_only():
    x = np.array([[1.0], [3.0], [100.0]])
    doy = np.array([180, 185, 182])              # all within the +/-15-day window
    ref = np.array([True, True, False])          # the 100 is a "future" value
    z = dsm.standardized_anomaly(x, doy, ref)[:, 0]
    assert z[0] == pytest.approx(-1) and z[1] == pytest.approx(1)
    assert z[2] == pytest.approx(98)             # keeps growing beyond the observed range


def test_standardized_anomaly_is_smooth_across_month_boundaries():
    # a seasonal cycle with no anomaly at all: z should stay near 0 on 30 June AND 1 July,
    # where a calendar-month normal would jump
    t = pd.date_range("2000-01-01", "2009-12-31")
    x = (10 + 5 * np.sin(2 * np.pi * t.dayofyear / 365)).to_numpy()[:, None]
    x = x + np.random.default_rng(0).normal(0, 1, x.shape)
    z = dsm.standardized_anomaly(x, t.dayofyear.to_numpy(), np.ones(len(t), bool))[:, 0]
    s = pd.Series(z, index=t)
    late_june = s[(s.index.month == 6) & (s.index.day >= 25)].mean()
    early_july = s[(s.index.month == 7) & (s.index.day <= 5)].mean()
    assert abs(late_june) < 0.2 and abs(early_july) < 0.2


def test_climatology_shrinks_sparse_cells_toward_region_rate():
    # cell 0: lots of exposure, 10 % rate; cell 1: one day observed, one fire
    meta = pd.DataFrame({"cell": [0] * 100 + [1], "month": [7] * 101,
                         "start": [1] * 10 + [0] * 90 + [1], "weight": [1.0] * 101})
    rates = train.climatology_rates(meta, n_cells=2)
    assert rates[0, 6] == pytest.approx(0.1, abs=0.02)
    assert rates[1, 6] < 0.5                      # not 100 % from a single day


def test_platt_calibration_fixes_scale():
    rng = np.random.default_rng(0)
    p_true = rng.uniform(0.0, 0.2, 50_000)
    y = rng.random(50_000) < p_true
    p_raw = np.clip(p_true * 3, 0, 0.99)          # right order, wrong scale
    cal = train.Platt().fit(p_raw, y)
    assert ev.point_metrics(y, cal(p_raw))["calib_ratio"] == pytest.approx(1, abs=0.03)


def test_point_metrics_and_year_bootstrap_interval_contains_estimate():
    rng = np.random.default_rng(1)
    n = 20_000
    years = np.repeat(np.arange(2000, 2010), n // 10)
    x = rng.normal(size=n)
    y = rng.random(n) < 1 / (1 + np.exp(-(x - 4)))
    p = 1 / (1 + np.exp(-(x - 4)))
    m = ev.score(y, p, years, p_ref=np.full(n, y.mean()), n_boot=100)
    assert 0.5 < m["roc_auc"] < 1 and m["roc_auc_lo"] <= m["roc_auc"] <= m["roc_auc_hi"]
    assert m["bss_vs_ref"] > 0


def test_monotonic_constraint_holds_in_partial_dependence():
    rng = np.random.default_rng(2)
    n = 20_000
    X = pd.DataFrame({"vpd_mean_30d": rng.uniform(0, 5, n), "burnable_fraction": rng.uniform(0, 1, n)})
    # the "desert trap": risk falls at very high VPD because those places don't burn
    burn = np.where(X["vpd_mean_30d"] > 3.5, 0.05, X["burnable_fraction"])
    p = 0.02 * X["vpd_mean_30d"] * burn
    y = rng.random(n) < p
    cfg = {"random_state": 0, "hgb": {"learning_rate": 0.1, "max_iter": 100, "max_leaf_nodes": 15,
                                      "min_samples_leaf": 50, "l2_regularization": 0.0}}
    free = train.fit_model(train.make_model("hgb_free", X.columns, cfg), X, y, np.ones(n))
    cons = train.fit_model(train.make_model("hgb", X.columns, cfg), X, y, np.ones(n))
    assert train.partial_dependence_trend(cons, X, "vpd_mean_30d")["monotone_non_decreasing"]
    assert not train.partial_dependence_trend(free, X, "vpd_mean_30d")["monotone_non_decreasing"]


def test_isotonic_calibration_shrinks_an_overconfident_tail():
    rng = np.random.default_rng(3)
    p_true = rng.uniform(0, 0.05, 100_000)
    y = rng.random(100_000) < p_true
    p_raw = np.where(p_true > 0.045, p_true * 8, p_true)     # only the top tail is overconfident
    top = p_raw > 0.2
    assert train.Isotonic().fit(p_raw, y)(p_raw)[top].mean() < 0.1


def test_log_skill_rewards_probability_on_what_happened():
    y = np.array([0] * 990 + [1] * 10)
    ref = np.full(1000, 0.01)                         # climatology
    good = np.where(y == 1, 0.05, 0.0096)              # more probability on the fire days
    bad = np.where(y == 1, 0.001, 0.0101)
    assert ev.point_metrics(y, good, p_ref=ref)["log_skill_vs_ref"] > 0
    assert ev.point_metrics(y, bad, p_ref=ref)["log_skill_vs_ref"] < 0
    assert ev.point_metrics(y, ref, p_ref=ref)["log_skill_vs_ref"] == pytest.approx(0)


def test_temperature_constrained_variant_adds_only_temperature_rules():
    cols = ["vpd", "tmax", "tmax_mean_30d_anom", "pr_wateryear_to_date"]
    assert train.monotonic_vector(cols) == [1, 0, 0, 0]
    assert train.monotonic_vector(cols, temperature=True) == [1, 1, 1, 0]
    cfg = {"random_state": 0, "hgb": {"learning_rate": 0.1, "max_iter": 10, "max_leaf_nodes": 7,
                                      "min_samples_leaf": 20, "l2_regularization": 0.0}}
    assert list(train.make_model("hgb_tempc", cols, cfg).monotonic_cst) == [1, 1, 1, 0]
