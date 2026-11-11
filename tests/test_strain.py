"""Tests for the Milestone 5b strain-index prep (src/wildfire/strain.py). Synthetic data only."""

import numpy as np
import pandas as pd
import pytest

from wildfire import strain as st


# ---------------------------------------------------------------- 1. Preparedness Level
def test_pl_coverage_counts_levels_and_gaps():
    days = pd.date_range("2000-01-01", "2001-12-31", freq="D")
    pl = pd.DataFrame({"date": days, "pl": 1.0, "source": "x"})
    pl.loc[pl.date.between("2000-07-01", "2000-07-10"), "pl"] = 5
    pl.loc[pl.date == "2001-03-03", "pl"] = np.nan          # a gap
    pl = pl[pl.date != "2001-03-04"]                         # a missing row is a gap too
    cov = st.pl_coverage(pl, (2000, 2001)).set_index("year")
    assert cov.loc[2000, "days_in_year"] == 366 and cov.loc[2000, "gap_days"] == 0
    assert cov.loc[2000, "days_pl5"] == 10 and cov.loc[2000, "days_pl4plus"] == 10
    assert cov.loc[2001, "gap_days"] == 2 and cov.loc[2001, "first_gap"] == "2001-03-03"
    assert cov.loc[2001, "days_with_pl"] == 363


def test_report_table_parsing_flags_typos():
    text = ("National Preparedness Levels Year PL 1 PL 2 PL 3 PL 4 PL 5 PL1&2 PL4&5 "
            "2021 161 83 22 31 68 244 99 2023 211 86 46 21 0 298 21 Figure 3")
    t = st.parse_report_level_table(text)
    assert t.loc[2021, "pl5"] == 68 and t.loc[2021, "consistent"]
    assert not t.loc[2023, "consistent"]                     # 211 + 86 != 298; 364 days


def test_compare_with_report_table():
    cov = pd.DataFrame({"year": [2021], **{f"days_pl{i}": [v] for i, v in zip(range(1, 6), [160, 84, 22, 31, 68])}})
    table = pd.DataFrame({"pl1": [161], "pl2": [83], "pl3": [22], "pl4": [31], "pl5": [68],
                          "pl12": [244], "pl45": [99], "consistent": [True]}, index=pd.Index([2021], name="year"))
    d = st.compare_with_report_table(cov, table).iloc[0]
    assert d["pl1"] == -1 and d["pl2"] == 1 and d["max_abs_diff"] == 1 and d["pl4plus_diff"] == 0


# ---------------------------------------------------------------- 2-3. fires
def _fires(n=400, missing_share=0.3, seed=0):
    rng = np.random.default_rng(seed)
    size = np.exp(rng.uniform(np.log(1000), np.log(100000), n))
    disc = pd.Timestamp("2000-01-01") + pd.to_timedelta(rng.integers(0, 3 * 365, n), unit="D")
    dur = np.maximum(0, np.round(np.expm1(0.6 * np.log(size / 1000) + rng.normal(0, 0.5, n))))
    cont = disc + pd.to_timedelta(dur, unit="D")
    df = pd.DataFrame({"FIRE_SIZE": size, "FIRE_YEAR": disc.year, "DISCOVERY_DATE": disc, "CONT_DATE": cont,
                       "NWCG_CAUSE_CLASSIFICATION": rng.choice(["Human", "Natural"], n),
                       "OWNER_DESCR": rng.choice(["USFS", "MISSING/NOT SPECIFIED"], n)})
    df.loc[rng.random(n) < missing_share, "CONT_DATE"] = pd.NaT
    return df, dur


def test_large_fires_durations_are_float_days():
    df, dur = _fires()
    df = pd.concat([df, df.iloc[:1].assign(FIRE_SIZE=10.0)])  # a small fire, filtered out
    big = st.large_fires(df, 1000, [6, 7, 8])
    assert len(big) == 400 and big["duration_days"].dtype == float
    known = ~big.cont_missing
    assert np.allclose(big.loc[known, "duration_days"], dur[known.to_numpy()])
    gaps = st.containment_gap_summary(big, "size_class")
    assert gaps["fires"].sum() == 400 and gaps["missing"].sum() == big.cont_missing.sum()


def test_active_counts_inclusive_and_clipped():
    # fire A: day 2 for 0 days -> active day 2 only; fire B: days 3..5; fire C starts before the
    # window and ends on day 1; fire D has no duration (skipped); fire E runs past the end.
    start = np.array([2, 3, -2, 4, 8])
    dur = np.array([0, 2, 3, np.nan, 5])
    c = active_counts = st.active_counts(start, dur, 10)
    assert c.tolist() == [1, 1, 1, 1, 1, 1, 0, 0, 1, 1]
    assert active_counts.dtype.kind == "i"


def test_imputation_keeps_known_and_draws_real_durations():
    df, _ = _fires()
    big = st.large_fires(df, 1000, [6, 7, 8])
    draws = st.impute_durations(big, n_draws=8, k_donors=5, rng=np.random.default_rng(1))
    miss = big.cont_missing.to_numpy()
    assert draws.shape == (len(big), 8) and not np.isnan(draws).any()
    assert np.allclose(draws[~miss], big.loc[~miss, "duration_days"].to_numpy()[:, None])
    assert set(np.unique(draws[miss])) <= set(big.loc[~miss, "duration_days"])   # donors' real values
    sc = st.duration_scenarios(big, draws, 0.9)
    assert np.isnan(sc["drop"][miss]).all() and (sc["low"][miss] == 0).all()
    assert (sc["high"][miss] >= np.median(draws[miss], axis=1)).all()


def test_imputation_recovers_hidden_durations_better_than_dropping():
    df, _ = _fires(n=1500, missing_share=0.0, seed=3)
    big = st.large_fires(df, 1000, [6, 7, 8])
    days = pd.date_range("2000-01-01", "2003-12-31", freq="D")
    hide = np.random.default_rng(1).random(len(big)) < 0.3
    draws = st.impute_durations(big, 10, 10, np.random.default_rng(2), missing=hide)
    start = (big.DISCOVERY_DATE - days[0]).dt.days.to_numpy()
    truth = st.active_counts(start, big.duration_days.to_numpy(), len(days)).sum()
    central = np.mean([st.active_counts(start, d, len(days)).sum() for d in draws.T])
    dropped = st.active_counts(start, np.where(hide, np.nan, big.duration_days), len(days)).sum()
    assert abs(central / truth - 1) < 0.1 < abs(dropped / truth - 1)


def test_masking_test_reports_every_scenario():
    df, _ = _fires(n=600, missing_share=0.3, seed=4)
    big = st.large_fires(df, 1000, [6, 7, 8])
    days = pd.date_range("2000-01-01", "2003-12-31", freq="D")
    res = st.masking_test(big, days, n_repeats=2, n_draws=4, k_donors=10, high_quantile=0.9,
                          rng=np.random.default_rng(0))
    assert set(res["scenario"]) == {"drop", "low", "central", "high", "low_high_envelope"}
    assert set(res["masking"]) == {"random", "like_real"}
    env = res.loc[res.scenario == "low_high_envelope", "share_days_truth_inside"]
    assert (env > 0.5).all()


def test_negative_duration_is_treated_as_missing():
    df, _ = _fires(n=50, missing_share=0.0)
    df.loc[0, "CONT_DATE"] = df.loc[0, "DISCOVERY_DATE"] - pd.Timedelta(days=3)
    big = st.large_fires(df, 1000, [6, 7, 8])
    assert big.loc[0, "cont_invalid"] and big.loc[0, "cont_missing"] and np.isnan(big.loc[0, "duration_days"])


def test_daily_simultaneous_groups_sum_to_region():
    df, _ = _fires(n=200, seed=5)
    big = st.large_fires(df, 1000, [6, 7, 8])
    draws = st.impute_durations(big, 4, 5, np.random.default_rng(0))
    sc = st.duration_scenarios(big, draws, 0.9)
    days = pd.date_range("2000-01-01", "2003-06-30", freq="D")
    region = st.daily_simultaneous(big, sc, days)
    grp = st.daily_simultaneous(big, sc, days, pd.Series(np.where(np.arange(len(big)) % 2, "A", "B"), index=big.index))
    summed = grp.groupby("date")[["drop", "low", "high"]].sum()
    assert (summed.to_numpy() == region.set_index("date")[["drop", "low", "high"]].to_numpy()).all()
    assert (region["low"] >= region["drop"]).all() and (region["high"] >= region["low"]).all()
    ann = st.annual_simultaneous(region, 3)
    assert set(ann.year) == {2000, 2001, 2002, 2003}
    assert np.isclose(ann["fire_days_low"].sum(), region["low"].sum())


# ---------------------------------------------------------------- 4. PSA coverage
def test_psa_coverage_agreement():
    cells = pd.DataFrame({"in_region": [True, True, True, False], "gacc": ["ONCC", "ONCC", "OSCC", ""],
                          "psa": ["NC01", "NC01", "NC02", ""], "psa_gacc": ["ONCC", "ONCC", "ONCC", ""],
                          "psa_share": [1.0, 0.4, 1.0, 0.0], "lat": [0, 1, 2, 3]})
    cov = st.psa_coverage(cells)
    assert cov["in_region_cells"] == 3 and cov["pct_with_psa"] == 100
    assert cov["pct_psa_gacc_agrees_with_cell_gacc"] == pytest.approx(66.67, abs=0.01)
    assert cov["n_psa"] == 2 and cov["cells_per_psa_max"] == 2


# ---------------------------------------------------------------- 5. strain index
def test_daily_risk_file_round_trip(tmp_path):
    times = pd.date_range("1991-01-01", periods=5, freq="D")
    logit = np.array([[-2.0, 0.0, 3.0]] * 5)
    logit[1, 2] = np.nan
    path = st.write_daily_risk(tmp_path / "risk.nc", logit, times, np.array([33.1, 33.1, 33.4]),
                               np.array([-120.1, -119.9, -119.9]))
    import xarray as xr
    with xr.open_dataset(path, mask_and_scale=False) as raw:
        assert raw["risk_logit"].dtype == np.int16 and raw["risk_logit"].attrs["scale_factor"] == 0.0005
        assert int(raw["risk_logit"][1, 2]) == -32768
    ds = st.read_daily_risk(path)
    assert ds["risk"].dims == ("time", "cell") and ds["risk"].dtype == np.float32
    assert np.isnan(ds["risk"].values[1, 2])
    assert np.allclose(ds["risk"].values[0], 1 / (1 + np.exp(-np.array([-2.0, 0.0, 3.0]))), atol=1e-4)
    assert ds["lat"].dims == ("cell",)


def test_reader_rejects_wrong_layout(tmp_path):
    import xarray as xr
    xr.Dataset({"risk_logit": (("cell", "time"), np.zeros((2, 3)))},
               coords={"lat": ("cell", [0.0, 1.0]), "lon": ("cell", [0.0, 1.0])}).to_netcdf(tmp_path / "bad.nc")
    with pytest.raises(ValueError):
        st.read_daily_risk(tmp_path / "bad.nc")


def test_cell_thresholds_use_baseline_only_and_flags_are_strict():
    times = pd.date_range("2019-01-01", "2021-12-31", freq="D")
    risk = np.tile(np.linspace(0, 1, len(times))[:, None], (1, 2))
    thr = st.cell_thresholds(risk, times, (2019, 2020), 95)
    base = risk[times.year <= 2020, 0]
    assert np.allclose(thr, np.percentile(base, 95))
    flags = st.extreme_flags(np.array([[thr[0], np.nan]]), thr)
    assert not flags.any()                                   # equal is not above; NaN is not extreme


def test_unit_load_thresholds_and_extremes():
    risk = np.array([[0.1, 0.2, 0.05, np.nan],
                     [0.3, 0.3, 0.00, 0.5]])
    load = st.unit_expected_starts(risk, ["A", "A", "B", ""])
    assert load.columns.tolist() == ["A", "B"]
    assert np.allclose(load["A"], [0.3, 0.6]) and np.allclose(load["B"], [0.05, 0.0])
    ext = st.unit_extreme(load, pd.Series({"A": 0.35, "B": 0.0}))
    assert ext.to_numpy().tolist() == [[False, True], [True, False]]      # strictly above


def test_weights_follow_fire_load_on_extreme_days():
    times = pd.date_range("2000-01-01", periods=4)
    load = pd.DataFrame({"forest": [1.0, 3.0, 0.5, 5.0], "desert": [0.01, 0.02, 0.01, 0.03]})
    ext = pd.DataFrame({"forest": [False, True, False, True], "desert": [False, False, True, True]})
    w = st.unit_weights(load, ext, times, (2000, 2000))
    assert np.isclose(w.sum(), 1)
    assert np.isclose(w["forest"] / w["desert"], 4.0 / 0.02)                # mean load on extreme days
    idx = st.weighted_index(ext, w)
    assert np.allclose(idx, [0, w["forest"], w["desert"], 1.0])


def test_high_day_threshold_never_zero():
    assert st.high_day_threshold(np.zeros(10), 0.95) == np.inf
    x = np.r_[np.zeros(98), 0.2, 0.9]
    assert st.high_day_threshold(x, 0.95) == 0.2                              # smallest positive
    assert st.high_day_threshold(np.linspace(0, 1, 101), 0.95) == pytest.approx(0.95)


def test_high_threshold_at_least_one():
    assert st.high_simultaneity_threshold(np.zeros(100), 0.95) == 1
    assert st.high_simultaneity_threshold(np.arange(100), 0.95) == 95


def test_season_summary_span_core_and_runs():
    dates = pd.date_range("2001-01-01", "2002-12-31", freq="D")
    high = np.zeros(len(dates), bool)
    doy = dates.dayofyear.to_numpy()
    y1 = dates.year == 2001
    high[y1 & (doy >= 150) & (doy < 160)] = True             # 10-day run
    high[y1 & (doy == 300)] = True                           # a stray late day
    s = st.season_summary(dates, high, (0.1, 0.9)).set_index("year")
    assert s.loc[2001, "high_days"] == 11 and s.loc[2001, "first_day"] == 150 and s.loc[2001, "last_day"] == 300
    assert s.loc[2001, "season_span_days"] == 151 and s.loc[2001, "longest_run_days"] == 10
    assert s.loc[2001, "core_span_days"] < 15                # the stray day doesn't stretch the core
    assert s.loc[2002, "high_days"] == 0 and np.isnan(s.loc[2002, "season_span_days"])
    assert s["season_span_days"].dtype == float


def _synthetic_run(tmp_path, desert_wave=False):
    """A forest unit (high risk, 4 cells sharing one weather signal) and a desert unit (very low
    risk, 4 cells, its own signal). Optional heatwaves in 2021: forest days 200-219, desert
    days 100-119."""
    rng = np.random.default_rng(0)
    times = pd.date_range("1991-01-01", "2021-12-31", freq="D")
    f = rng.normal(size=(len(times), 1)) + 0.2 * rng.normal(size=(len(times), 4)) - 3
    d = rng.normal(size=(len(times), 1)) + 0.2 * rng.normal(size=(len(times), 4)) - 7
    logit = np.hstack([f, d])
    doy = times.dayofyear
    logit[(times.year == 2021) & (doy >= 200) & (doy < 220), :4] += 4
    if desert_wave:
        logit[(times.year == 2021) & (doy >= 100) & (doy < 120), 4:] += 4
    path = st.write_daily_risk(tmp_path / "r.nc", logit, times, np.arange(8.0), np.arange(8.0))
    ds = st.read_daily_risk(path)
    si = {"extreme_percentile": 95, "high_simultaneity_quantile": 0.95, "season_core_fraction": [0.1, 0.9]}
    return times, st.strain_index(ds["risk"].values, ds["time"].values, ["F"] * 4 + ["D"] * 4, si,
                                  (1991, 2020), weight_periods={"late": (2021, 2021)})


def test_strain_index_weights_forest_over_desert(tmp_path):
    times, res = _synthetic_run(tmp_path, desert_wave=True)
    w = res["weights"]
    assert w["F"] > 0.9 and w["D"] < 0.1                     # desert extremes bring little fire
    share = res["unit_baseline_extreme_share"]
    assert 0.04 < share["F"] < 0.06 and 0.04 < share["D"] < 0.06   # both extreme ~5 % of baseline days
    doy = times.dayofyear
    forest_wave = (times.year == 2021) & (doy >= 200) & (doy < 220)
    desert_wave = (times.year == 2021) & (doy >= 100) & (doy < 120)
    assert res["index"][forest_wave].min() > 0.9             # forest wave = almost all the threat
    assert res["index"][desert_wave].median() < 0.1          # desert wave barely registers
    assert res["extreme"].loc[desert_wave, "D"].all()       # ...though the desert is extreme
    assert res["count"][desert_wave].ge(1).all()            # and the plain count sees it
    season = res["season"].set_index("year")
    assert season.loc[2021, "longest_run_days"] >= 20
    assert 0 < res["baseline_high_share"] <= 0.1
    assert np.isclose(res["alt_weights"]["late"].sum(), 1) and "late" in res["alt_index"]


def test_strain_index_counts_overlap(tmp_path):
    times, res = _synthetic_run(tmp_path, desert_wave=False)
    wave = (times.year == 2021) & (times.dayofyear >= 200) & (times.dayofyear < 220)
    assert res["extreme"].loc[wave, "F"].all()
    assert res["count"].max() <= 2 and res["count_high_threshold"] >= 1


def test_audit_table_lists_numeric_columns():
    df = pd.DataFrame({"date": pd.date_range("2000-01-01", periods=3), "x": [1.0, np.nan, 3.0], "s": list("abc")})
    text = st.audit_table(df, "demo", {"x": "days"})
    assert "3 rows" in text and "2000-01-01 to 2000-01-03" in text and "33.33" in text and "days" in text


def test_grade_bands_and_verdict():
    assert st.grade(0.1, (0.2, 0.4)) == "weak" and st.grade(0.2, (0.2, 0.4)) == "moderate"
    assert st.grade(0.45, (0.2, 0.4)) == "strong" and st.grade(np.nan, (0.2, 0.4)) == "not computed"
    weak_pass = st.validation_verdict(0.12, (0.05, 0.2), 0.0, (0.2, 0.4))
    assert weak_pass["passes"] and weak_pass["grade"] == "weak" and not weak_pass["validated"]
    good = st.validation_verdict(0.35, (0.1, 0.5), 0.0, (0.2, 0.4))
    assert good["validated"]
    no_pass = st.validation_verdict(0.3, (-0.05, 0.6), 0.0, (0.2, 0.4))
    assert not no_pass["passes"] and not no_pass["validated"]
    auc = st.validation_verdict(0.66, (0.52, 0.75), 0.5, (0.6, 0.7))
    assert auc["validated"] and auc["grade"] == "moderate"



# --- Design check 2026-11-10 amendments -------------------------------------------------
def test_missing_days_are_dropped_not_zero():
    from wildfire import strain
    rng = np.random.default_rng(0)
    times = pd.date_range("1991-01-01", "2000-12-31")
    risk = rng.gamma(1.0, 1e-3, (len(times), 4))
    risk[:400] = np.nan                       # like 5a's files before May 1992
    si = {"extreme_percentile": 95, "high_simultaneity_quantile": 0.95, "season_core_fraction": [0.1, 0.9]}
    out = strain.strain_index(risk, times, ["a", "a", "b", "b"], si, (1991, 2000))
    assert out["days_dropped_missing"] == 400
    assert out["index"].index[0] == times[400]
    assert out["high_by_month"].sum() == (out["index"] >= out["high_threshold"]).sum()
    assert 0 <= out["high_overlap_with_total"] <= 1


def test_realism_flag_rarely_flags_a_perfect_model():
    from wildfire import strain
    rng = np.random.default_rng(1)
    flags = [strain.realism_flag(rng.gamma(2, 1, 23), rng.gamma(2, 1, 23), 0.975, 500, rng)["flagged"]
             for _ in range(300)]
    assert np.mean(flags) < 0.06              # ~2.5 % expected per statistic
    assert strain.realism_flag(np.full(23, 5.0) + rng.normal(0, .1, 23), rng.gamma(2, 1, 23), 0.975, 500, rng)["flagged"]


def test_region_verdict_needs_every_required_test_and_fill():
    from wildfire import strain
    ok = {"validated": True}
    bad = {"validated": False}
    fills = ["low", "central", "high"]
    v = {(t, f): ok for t in ["pl_daily", "fires_daily"] for f in fills}
    assert strain.region_verdict(v, ["pl_daily", "fires_daily"], fills)["validated"]
    v[("fires_daily", "high")] = bad
    assert not strain.region_verdict(v, ["pl_daily", "fires_daily"], fills)["validated"]
    assert strain.region_verdict(v, ["pl_daily"], fills)["validated"]
    assert not strain.region_verdict({}, ["fires_daily"], fills)["validated"]


def test_southeast_overall_rule_is_fires_only():
    from wildfire.config import load_config
    assert load_config("southeast")["strain_index"]["validation"]["overall_required"] == ["fires_daily"]
    assert load_config("california")["strain_index"]["validation"]["overall_required"] == ["pl_daily", "fires_daily"]


def test_unit_fire_scale_shrinks_sparse_units():
    from wildfire import strain
    v = pd.Series({"mtn": 900.0, "valley": 10.0, "desert": 0.0})
    n = pd.Series({"mtn": 100, "valley": 100, "desert": 0})
    sc = strain.unit_fire_scale(v, n, 10)
    r = 910 / 200
    assert sc["desert"] == pytest.approx(r)
    assert sc["mtn"] > sc["valley"]
    w = strain.scaled_weights(pd.Series({"mtn": 0.2, "valley": 0.8}), sc)
    assert w.sum() == pytest.approx(1) and w["mtn"] > 0.2


def test_scaled_index_moves_weight_to_long_fire_units():
    from wildfire import strain
    rng = np.random.default_rng(3)
    times = pd.date_range("1991-01-01", "2000-12-31")
    risk = rng.gamma(1.0, 1e-3, (len(times), 4))
    risk[:, 2:] *= 3                                   # "valley" has more starts
    si = {"extreme_percentile": 95, "high_simultaneity_quantile": 0.95, "season_core_fraction": [0.1, 0.9]}
    scale = pd.Series({"mtn": 20.0, "valley": 1.0})    # mountain fires burn far longer
    out = strain.strain_index(risk, times, ["mtn", "mtn", "valley", "valley"], si, (1991, 2000),
                              unit_scales={"duration": scale})
    assert out["weights"]["valley"] > out["weights"]["mtn"]
    assert out["scaled"]["duration"]["weights"]["mtn"] > out["scaled"]["duration"]["weights"]["valley"]
    assert 0.03 < out["scaled"]["duration"]["baseline_high_share"] < 0.2
