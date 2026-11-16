"""Tests for containment-date recovery (src/wildfire/containment.py). Synthetic data only."""

import numpy as np
import pandas as pd

from wildfire import containment as ct
from wildfire import strain as st


def test_parse_dates_handles_mixed_formats():
    s = pd.Series(["2000-07-25", "2014-08-01 21:00:00", None])
    out = ct.parse_dates(s)
    assert out.iloc[0] == pd.Timestamp("2000-07-25") and out.iloc[1] == pd.Timestamp("2014-08-01")
    assert pd.isna(out.iloc[2])


def test_unique_fire_id_only_for_inform_records():
    s = pd.Series(["INF-2021-CALFD-001448", "FS-1443151", None])
    out = ct.unique_fire_id(s)
    assert out.iloc[0] == "2021-CALFD-001448" and pd.isna(out.iloc[1]) and pd.isna(out.iloc[2])


def test_to_local_date_shifts_evening_utc_back_a_day():
    ts = pd.to_datetime(pd.Series(["2021-08-02 03:00:00", None]), utc=True)   # 8 pm PDT on Aug 1
    out = ct.to_local_date(ts, pd.Series(["US-CA", "US-CA"]))
    assert out.iloc[0] == pd.Timestamp("2021-08-01") and pd.isna(out.iloc[1])


def test_summarize_ics_incidents_first_100_and_ignores_non_percent():
    sit = pd.DataFrame({
        "INCIDENT_ID": ["A", "A", "A", "B", "B"],
        "REPORT_TO_DATE": ["2005-07-01", "2005-07-03 18:00:00", "2005-07-05", "2005-08-01", "2005-08-02"],
        "PCT_CONTAINED_COMPLETED": [50, 100, 100, 250, 90],
        "PCT_CONT_COMPL_UOM_ABBREV": ["PCT", "PCT", "PCT", "MMA", np.nan],
        "SUPPRESSION_METHOD": ["FS", "FS", "C", np.nan, np.nan],
    })
    inc = pd.DataFrame({"INCIDENT_ID": ["A", "B"], "DISCOVERY_DATE": ["2005-06-30", "2005-07-31"],
                        "FINAL_REPORT_DATE": ["2005-07-05 10:00:00", "2005-08-02"],
                        "WF_CESSATION_DATE": ["2005-07-02", None]})
    out = ct.summarize_ics_incidents(sit, inc).set_index("INCIDENT_ID")
    assert out.loc["A", "ics_cont100"] == pd.Timestamp("2005-07-03")
    assert pd.isna(out.loc["B", "ics_cont100"]) and out.loc["B", "ics_max_pct"] == 90   # 250 MMA ignored
    assert out.loc["A", "ics_strategy"] == "FS" and pd.isna(out.loc["B", "ics_strategy"])
    assert out.loc["A", "ics_final_report"] == pd.Timestamp("2005-07-05")


def _fires(n=300, seed=0):
    rng = np.random.default_rng(seed)
    size = np.exp(rng.uniform(np.log(1000), np.log(50000), n))
    disc = pd.Timestamp("2005-01-01") + pd.to_timedelta(rng.integers(0, 3 * 365, n), unit="D")
    dur = np.maximum(0, np.round(np.expm1(0.6 * np.log(size / 1000) + rng.normal(0, 0.5, n))))
    df = pd.DataFrame({"FOD_ID": np.arange(n), "FIRE_SIZE": size, "FIRE_YEAR": disc.year, "DISCOVERY_DATE": disc,
                       "CONT_DATE": disc + pd.to_timedelta(dur, unit="D"),
                       "NWCG_CAUSE_CLASSIFICATION": rng.choice(["Human", "Natural"], n),
                       "OWNER_DESCR": rng.choice(["USFS", "MISSING/NOT SPECIFIED"], n)})
    return df, dur


def _linked(seed=0):
    """Fires 0-99 have an incident report whose 100 % date = truth +/- 1 day; fire 5 also has a
    WFIGS record. Fires 0-29 are undated in FPA-FOD."""
    df, dur = _fires(seed=seed)
    rng = np.random.default_rng(seed + 1)
    df.loc[:29, "CONT_DATE"] = pd.NaT
    big = st.large_fires(df, 1000, [6, 7, 8])
    links = pd.DataFrame({"FOD_ID": df.FOD_ID, "FPA_ID": [f"INF-2021-CAXXX-{i:06d}" if i == 5 else f"FS-{i}" for i in df.FOD_ID],
                          "SOURCE_SYSTEM": "x",
                          "ICS_209_PLUS_INCIDENT_JOIN_ID": [f"inc{i}" if i < 100 else None for i in df.FOD_ID]})
    ics = pd.DataFrame({"INCIDENT_ID": [f"inc{i}" for i in range(100)],
                        "ics_cont100": df.DISCOVERY_DATE[:100] + pd.to_timedelta(dur[:100] + rng.integers(-1, 2, 100), unit="D")})
    wfigs = pd.DataFrame({"UniqueFireIdentifier": ["2021-CAXXX-000005"],
                          "ContainmentDateTime_local": [df.DISCOVERY_DATE[5] + pd.Timedelta(days=float(dur[5]))],
                          "FireDiscoveryDateTime_local": [df.DISCOVERY_DATE[5]]})
    return ct.attach_records(big, links, ics, wfigs), dur


def test_attach_records_keeps_rows_and_computes_durations():
    df, dur = _linked()
    assert len(df) == 300 and df.FOD_ID.tolist() == list(range(300))
    assert df.wfigs_dur.notna().sum() == 1 and df.loc[5, "wfigs_dur"] == dur[5]
    assert df.ics_dur.notna().sum() == 100 and (df.ics_dur.dropna() >= 0).all()
    assert (np.abs(df.ics_dur[:100] - np.maximum(dur[:100], 0)) <= 1).all()


def test_recover_durations_uses_best_evidence_first():
    df, dur = _linked()
    draws, source = ct.recover_durations(df, n_draws=6, k_donors=5, rng=np.random.default_rng(0))
    assert source[5] == "wfigs" and (draws[5] == dur[5]).all()
    assert (source[[i for i in range(30) if i != 5]] == "ics209_anchored").all()
    assert (source[30:] == "fpa").all() and np.allclose(draws[30:], dur[30:, None])
    assert not np.isnan(draws).any()
    summary = ct.recovery_summary(df, source).set_index("year")
    assert summary.loc["all", "undated_fires"] == 30 and summary.loc["all", "wfigs"] == 1
    assert summary.loc["all", "pct_with_record"] == 100.0


def test_unlinked_undated_fires_get_plain_fill():
    df, _ = _linked()
    df.loc[[0, 1], ["ics_dur", "wfigs_dur"]] = np.nan
    _, source = ct.recover_durations(df, 4, 5, np.random.default_rng(0))
    assert (source[[0, 1]] == "imputed").all()


def test_source_agreement_and_cross_validation():
    df, _ = _linked()
    agree = ct.source_agreement(df).set_index("record")
    assert agree.loc["ics209_first_100pct", "fires"] == 70 and agree.loc["ics209_first_100pct", "pct_within_1d"] == 100
    cv = ct.cross_validate_fill(df, n_folds=3, n_draws=5, k_donors=5, rng=np.random.default_rng(0)).set_index("method")
    assert set(cv.index) == {"raw_report", "plain_fill", "report_anchored_fill"}
    # the report carries the truth here, so anchoring must beat the plain fill
    assert cv.loc["report_anchored_fill", "median_abs_err_days"] <= cv.loc["plain_fill", "median_abs_err_days"]
