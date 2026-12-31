"""Milestone 13: published six-model headlines against the larger ensemble."""
import importlib.util
from pathlib import Path

import pandas as pd

from wildfire import ensemble as en

spec = importlib.util.spec_from_file_location(
    "compare_ensembles", Path(__file__).resolve().parents[1] / "scripts" / "compare_ensembles.py")
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)


def _write(d, models, shift=0.0):
    d.mkdir()
    ch = pd.DataFrame([{"climate_model": m, "scenario": s, "method": "qdm", "version": "tfree", "window": "GWL 2.0C",
                        "risk_season_mean_ratio": 1.1 + 0.1 * i + shift, "risk_annual_mean_ratio": 1.2 + 0.1 * i}
                       for i, m in enumerate(models) for s in ("ssp245", "ssp585")])
    st = ch.assign(index_variant="starts", high_days_change=5.0, core_span_days_change=2.0, longest_run_days_change=1.0)
    ch.to_csv(d / "risk_changes.csv", index=False)
    st.to_csv(d / "strain_changes.csv", index=False)
    k = ["method", "version"]
    pd.concat([en.ensemble_table(en.model_votes(ch, c, k, True), k, 1.0, 0.8).assign(quantity=c)
               for c in ("risk_season_mean_ratio", "risk_annual_mean_ratio")]).to_csv(d / "ensemble_risk.csv", index=False)
    k = [*k, "index_variant"]
    pd.concat([en.ensemble_table(en.model_votes(st, c, k, False), k, 0.0, 0.8).assign(quantity=c)
               for c in ("high_days_change", "core_span_days_change", "longest_run_days_change")]).to_csv(
        d / "ensemble_strain.csv", index=False)
    e = {"method": "qdm", "version": "tfree", "scenario": "ssp245", "threshold_sn": 1.0, "by_year": 2050}
    pd.DataFrame([{**e, "share_cells": 0.2}]).to_csv(d / "emergence_summary.csv", index=False)
    pd.DataFrame([{**e, "share_old": 0.2}]).to_csv(d / "compare_emergence.csv", index=False)


def test_old_models_reproduce_published_numbers(tmp_path):
    _write(tmp_path / "old", ["A", "B", "C"])
    _write(tmp_path / "new", ["A", "B", "C", "D"])
    chk = ce.old_six_check(tmp_path / "new", tmp_path / "old", ["A", "B", "C"], 0.8)
    assert chk.max_rel_diff.max() < 1e-12 and chk.unmatched.sum() == 0


def test_a_changed_old_model_is_caught(tmp_path):
    _write(tmp_path / "old", ["A", "B", "C"])
    _write(tmp_path / "new", ["A", "B", "C", "D"], shift=0.05)
    chk = ce.old_six_check(tmp_path / "new", tmp_path / "old", ["A", "B", "C"], 0.8)
    assert chk[(chk.table == "ensemble_risk") & (chk.quantity == "risk_season_mean_ratio")].max_rel_diff.min() > 0.03
