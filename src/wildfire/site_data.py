"""Milestone 9: compact JSON data for the static website, built only from published tables and
5a's per-cell yearly summaries (no new analysis).

One file per region: ``site/data/<region>.json`` with
- ``cells``: lat/lon of every grid cell;
- ``layers``: per method / fire-model version / window, the per-cell ensemble median ratio of
  fire-season risk and whether models agree (Milestone 6); time of emergence per scenario;
  share of fire-season days beyond the cell's own training-period record (late century);
- ``decades``: per cell, decade means of fire-season risk relative to 1991-2020, ensemble median
  and min-max over climate models (one vote per model), per scenario and version;
- ``summary``: region-wide ensemble table, strain calendar, strain changes, validation verdict.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from wildfire import projections as pj
from wildfire.milestone2 import published_dir

DECADES = list(range(1990, 2100, 10))


def _r(x, nd=3):
    x = np.asarray(x, float)
    return [None if not np.isfinite(v) else round(float(v), nd) for v in x]


def validation_summary(config: dict) -> dict:
    """How well the fire model ranks risky days on years it never saw (Milestone 4 tables).

    ``forecasts``: test-period (2020-2024) ROC-AUC, all days and fire season, 2-degree spatial blocks.
    ``years``: per held-out year (2015-2024), whether the region's primary model out-ranks the
    benchmark that knows each cell's own fire history."""
    d = published_dir(config) / "milestone4" / "milestone4_v1"
    cv = pd.read_csv(d / "spatial_cv.csv")
    cv = cv[(cv.block_deg == 2.0) & (cv.split == "test")]
    names = {"ordinary model (all cells)": "model", "spatial-block CV model": "model_unseen_places",
             "reference_cell_climatology (has seen the place)": "cell_history",
             "benchmark_regional_season": "regional_season", "benchmark_erc_percentile": "erc_percentile"}
    rows = [{"forecast": names[r.forecast], "subset": r.subset, "roc_auc": round(float(r.roc_auc), 3)}
            for r in cv.itertuples() if r.forecast in names]
    py = pd.read_csv(d / "per_year.csv")
    primary = "hgb_" + config["projections"]["feature_set"]
    w = py.pivot_table(index="year", columns="model", values="roc_auc")
    beats = int((w[primary] > w["benchmark_climatology"]).sum())
    return {"forecasts": rows, "years": {"n": int(len(w)), "beats_cell_history": beats,
                                         "first": int(w.index.min()), "last": int(w.index.max())}}


def strain_base(m6, method: str) -> dict:
    """Baseline high days per year (median over runs, main weighting), per fire-model version."""
    c = pd.read_csv(m6 / "strain_changes.csv")
    c = c[(c.method == method) & (c.index_variant == "starts") & (c.window == "GWL 2.0C")]
    return {v: round(float(g.high_days_base.median()), 2) for v, g in c.groupby("version")}


def build(config: dict, method: str) -> dict:
    pub = published_dir(config)
    m6 = pub / "milestone6" / config["ensemble"]["run"]
    b0, b1 = config["periods"]["summary_baseline"]
    agree = pd.read_csv(m6 / "cell_agreement.csv.gz")
    agree = agree[agree.method == method]
    emer = pd.read_csv(m6 / "emergence_cells.csv.gz")
    emer = emer[(emer.method == method) & (emer.threshold_sn == 1.0)]
    cells = agree[["cell", "lat", "lon"]].drop_duplicates().sort_values("cell")
    n = len(cells)
    layers = {}
    for (ver, win, scen), g in agree.groupby(["version", "window", "window_scenario"]):
        g = g.set_index("cell").reindex(range(n))
        layers[f"change|{ver}|{win}|{scen}"] = {"ratio": _r(g.median_ratio), "agree": [bool(x) for x in g.models_agree.fillna(False)]}
    for (ver, scen), g in emer.groupby(["version", "scenario"]):
        g = g.set_index("cell").reindex(range(n))
        layers[f"emergence|{ver}|{scen}"] = {"year": _r(g.ensemble_year, 0), "n2090": [int(x) for x in g.models_emerged_by_2090]}

    sfx = "" if method == "qdm" else f"_{method}"
    yearly = [y for y in pj.load_yearly(config["paths"]["processed"] / "milestone5a_v1" / f"yearly_summary{sfx}.nc") if y[0][2] == method]
    decades, novelty = {}, {}
    for ver in ("tfree", "tcons"):
        for scen in ("ssp245", "ssp585"):
            per_model, nov = [], []
            for (cm, s, _, v), yrs, arr in yearly:
                if v != ver or s != scen:
                    continue
                x = arr["risk_season_mean"]
                base = np.nanmean(x[(yrs >= b0) & (yrs <= b1)], 0)
                rows = []
                for d in DECADES:
                    sel = (yrs >= d) & (yrs < d + 10)
                    with np.errstate(all="ignore"):
                        rows.append(np.nanmean(x[sel], 0) / base if sel.any() else np.full(x.shape[1], np.nan))
                per_model.append(np.array(rows))
                late = (yrs >= 2071) & (yrs <= 2100)
                nov.append(np.nanmean(arr["novel_tmax_mean_30d"][late], 0))
            P = np.array(per_model)                       # models x decades x cells
            with np.errstate(all="ignore"):
                decades[f"{ver}|{scen}"] = {"median": [_r(r) for r in np.nanmedian(P, 0).T],
                                            "min": [_r(r) for r in np.nanmin(P, 0).T],
                                            "max": [_r(r) for r in np.nanmax(P, 0).T]}
                novelty[f"{ver}|{scen}"] = _r(np.nanmedian(np.array(nov), 0))
    for k, v in novelty.items():
        layers[f"novelty|{k}"] = {"share": v}

    ens = pd.read_csv(m6 / "ensemble_risk.csv")
    ens = ens[ens.method == method]
    strain_m = pd.read_csv(m6 / "high_days_by_month.csv")   # written by scripts/ensemble.py
    strain_m = strain_m[strain_m.method == method]
    st_ens = pd.read_csv(m6 / "ensemble_strain.csv")
    st_ens = st_ens[(st_ens.method == method) & (st_ens.index_variant == "starts") & (st_ens.quantity == "high_days_change")]
    verdict = pd.read_csv(pub / "milestone5b" / "milestone5b_v1" / "verdict.csv")
    validated = bool(verdict[(verdict.weighting == "starts")].validated.all())
    em_sum = pd.read_csv(m6 / "emergence_summary.csv")
    em_sum = em_sum[(em_sum.method == method) & (em_sum.by_year == 2090) & (em_sum.threshold_sn > 0)]
    return {
        "region": config["region"]["name"], "method": method, "decade_starts": DECADES,
        "fire_season_months": config["region"]["fire_season_months"],
        "cells": {"lat": _r(cells.lat, 3), "lon": _r(cells.lon, 3)},
        "layers": layers, "decades": decades,
        "summary": {
            "ensemble": json.loads(ens.round(3).to_json(orient="records")),
            "strain_by_month": json.loads(strain_m.round(2).to_json(orient="records")),
            "strain_change": json.loads(st_ens.round(1).to_json(orient="records")),
            "strain_validated": validated,
            "strain_note": config.get("site", {}).get("strain_note"),
            "baseline": f"{b0}\u2013{b1}" if b0 > 1991 else "1991\u20132020",
            "validation": validation_summary(config),
            "strain_base": strain_base(m6, method),
            "emergence_2090": json.loads(em_sum[["version", "scenario", "threshold_sn", "share_cells"]].round(3).to_json(orient="records")),
        },
    }


def write(config: dict, method: str, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{config['region']['name']}.json"
    path.write_text(json.dumps(build(config, method), separators=(",", ":")))
    return path
