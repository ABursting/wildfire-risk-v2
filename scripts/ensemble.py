"""Milestone 6: ensemble summaries, sources of spread and time of emergence for one region.

    python scripts/ensemble.py --region california [--methods qdm mbcn]

Rules: docs/analysis/m6_ensemble_rules.md. Outputs (small tables, committed):
data/published/<region>/<ensemble.group>/<ensemble.run>/  (also risk_changes.csv, strain_changes.csv).
A finished run is never overwritten. With --profile milestone13 it reads the old and the new models' runs
and adds the old-versus-new tables (compare_*.csv, leave_one_out_*.csv, emergence_two_thirds.csv).
  ensemble_risk.csv       fire-season and whole-year risk ratios, one vote per climate model
  ensemble_strain.csv     strain-index changes (5b), one vote per climate model
  spread_shares.csv       share of spread from climate model / fire model / scenario
  cell_agreement.csv.gz   per cell: median change and model agreement, by window
  emergence_cells.csv.gz  per cell: ensemble emergence year and models emerged by 2050 / 2090
  emergence_summary.csv   share of cells and of baseline expected starts emerged by 2050 / 2090
"""
import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wildfire import ensemble as en  # noqa: E402
from wildfire import projections as pj  # noqa: E402
from wildfire import runs as rn  # noqa: E402
from wildfire import strain_run as sr  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("ensemble")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--methods", nargs="+", default=None)
    ap.add_argument("--profile", help="settings in config/profiles/, e.g. milestone13")
    a = ap.parse_args(argv)
    config = rn.apply_added_models(load_config(a.region, a.profile))
    ec = config["ensemble"]
    AGREE, WINDOW = ec["agree_share"], ec["emergence_window"]
    old_models = ec.get("compare_old_models")
    compare = {}
    pub = published_dir(config)
    RUN = config["ensemble"]["run"]
    BASE = tuple(config["periods"]["summary_baseline"])   # years future periods are compared with
    out = pub / ec["group"] / RUN
    rn.refuse_overwrite(out, ["risk_changes.csv", "ensemble_risk.csv", "ensemble_strain.csv", "emergence_summary.csv"])
    methods = a.methods or config["projections"]["bias_methods"]

    # ---- risk ratios (5a), one vote per model
    # Change tables are recomputed here from 5a's yearly summaries and 5b's yearly strain runs, with
    # the region's summary baseline (periods.summary_baseline), and saved with this run's outputs.
    procs = [config["paths"]["processed"] / r for r in config["runs"]["ensemble_reads_risk"]]
    yearly_all = [y for p in procs for f in sorted(p.glob("yearly_summary*.nc")) for y in pj.load_yearly(f)]
    yearly_all = [y for y in yearly_all if y[0][2] in methods]
    keys_read = [y[0] for y in yearly_all]
    if len(keys_read) != len(set(keys_read)):
        raise ValueError("The same climate-model run was read twice (two run folders overlap)")
    for m in methods:
        rn.check_models({k[0] for k in keys_read if k[2] == m}, config, f"risk runs, {m}")
    rn.check_models(set(pj.gwl_windows(config).climate_model), config, "warming-level table")
    out.mkdir(parents=True, exist_ok=True)
    ch, _ = pj.change_tables(config, yearly_all)
    ch.to_csv(out / "risk_changes.csv", index=False)
    tabs = []
    for col in ("risk_season_mean_ratio", "risk_annual_mean_ratio"):
        v = en.model_votes(ch, col, ["method", "version"], log=True)
        tabs.append(en.ensemble_table(v, ["method", "version"], 1.0, AGREE).assign(quantity=col))
        if old_models:
            compare.setdefault("compare_risk", []).append(
                en.subset_comparison(v, ["method", "version"], old_models, log=True).assign(quantity=col))
            compare.setdefault("leave_one_out_risk", []).append(
                en.leave_one_out(v, ["method", "version"], 1.0, AGREE, ec["leave_out"]).assign(quantity=col))
    pd.concat(tabs).to_csv(out / "ensemble_risk.csv", index=False)

    # ---- strain (5b), one vote per model
    d5b = [pub / r["group"] / r["name"] for r in config["runs"]["ensemble_reads_strain"]]
    ys = pd.concat([pd.read_csv(f) for d in d5b for f in sorted(d.glob("yearly_runs*.csv.gz"))]).drop_duplicates()
    for m in methods:
        rn.check_models(ys[ys.method == m].climate_model, config, f"strain runs, {m}")
    sc = sr.change_table(ys[ys.method.isin(methods)], pj.gwl_windows(config), BASE)
    sc.to_csv(out / "strain_changes.csv", index=False)
    # high days by calendar month (the website's strain calendar), same baseline
    mo = pd.concat([pd.read_csv(f) for d in d5b for f in sorted(d.glob("months_runs*.csv.gz"))]).drop_duplicates()
    mo = mo[mo.method.isin(methods)]
    mrows = []
    for k, g in mo.groupby(["climate_model", "scenario", "method", "version"]):
        for name, y0, y1 in (("baseline", *BASE), ("mid_century", 2041, 2070), ("late_century", 2071, 2100)):
            sm = g[(g.year >= y0) & (g.year <= y1)].groupby("month").high_days.mean()
            for mth, v in sm.items():
                mrows.append(dict(zip(["climate_model", "scenario", "method", "version"], k), window=name, month=mth, high_days=v))
    pd.DataFrame(mrows).groupby(["method", "version", "scenario", "window", "month"]).high_days.median().reset_index().to_csv(
        out / "high_days_by_month.csv", index=False)
    tabs = []
    for col in ("high_days_change", "core_span_days_change", "longest_run_days_change"):
        v = en.model_votes(sc, col, ["method", "version", "index_variant"], log=False)
        tabs.append(en.ensemble_table(v, ["method", "version", "index_variant"], 0.0, AGREE).assign(quantity=col))
        if old_models:
            kk = ["method", "version", "index_variant"]
            compare.setdefault("compare_strain", []).append(
                en.subset_comparison(v, kk, old_models, log=False).assign(quantity=col))
            compare.setdefault("leave_one_out_strain", []).append(
                en.leave_one_out(v, kk, 0.0, AGREE, ec["leave_out"]).assign(quantity=col))
    pd.concat(tabs).to_csv(out / "ensemble_strain.csv", index=False)

    # ---- sources of spread (balanced designs only)
    rows = []
    for m in methods:
        d = ch[ch.method == m]
        for (w, s), factors in ((("late_century", None), ["climate_model", "version", "scenario"]),
                                (("mid_century", None), ["climate_model", "version", "scenario"]),
                                (("GWL 2.0C", None), ["climate_model", "version", "scenario"])):
            g = d[d.window == w]
            if w.startswith("GWL"):   # balanced: models reaching the level in both scenarios
                ok = g.groupby("climate_model").scenario.nunique() == 2
                g = g[g.climate_model.isin(ok[ok].index)]
            for col in ("risk_season_mean_ratio", "risk_annual_mean_ratio"):
                sh = en.spread_shares(g, col, factors)
                rows.append({"method": m, "window": w, "quantity": col, "n_runs": len(g), **sh})
    pd.DataFrame(rows).to_csv(out / "spread_shares.csv", index=False)

    # ---- per-cell change, agreement and emergence
    gwl = pj.gwl_windows(config)
    agree_rows, emer_rows, summ = [], [], []
    for m in methods:
        yearly = [y for y in yearly_all if y[0][2] == m]
        for ver in ("tfree", "tcons"):
            runs = {(k[0], k[1]): (yrs, arr) for k, yrs, arr in yearly if k[3] == ver}
            models = sorted({k[0] for k in runs})
            # per-cell change by window, one vote per model
            windows = [("mid_century", s, 2041, 2070) for s in ("ssp245", "ssp585")] + \
                      [("late_century", s, 2071, 2100) for s in ("ssp245", "ssp585")]
            for lvl in (1.5, 2.0, 3.0, 4.0):
                windows.append((f"GWL {lvl:.1f}C", "both", lvl, None))
            for name, scen, y0, y1 in windows:
                votes = []
                for cm in models:
                    logs = []
                    for s in ("ssp245", "ssp585"):
                        if scen != "both" and s != scen:
                            continue
                        if name.startswith("GWL"):
                            w = gwl[(gwl.climate_model == cm) & (gwl.scenario == s) & (gwl.warming_level == y0)]
                            if w.empty:
                                continue
                            a0, a1 = int(w.start_year.iloc[0]), int(w.end_year.iloc[0])
                        else:
                            a0, a1 = y0, y1
                        yrs, arr = runs[(cm, s)]
                        x = arr["risk_season_mean"]
                        b = (yrs >= BASE[0]) & (yrs <= BASE[1])
                        f = (yrs >= a0) & (yrs <= a1)
                        with np.errstate(all="ignore"):
                            logs.append(np.log(np.nanmean(x[f], 0) / np.nanmean(x[b], 0)))
                    if logs:
                        votes.append(np.mean(logs, 0))
                if not votes:
                    continue
                V = np.exp(np.array(votes))
                med = np.median(V, 0)
                share = np.mean(np.sign(V - 1) == np.sign(med - 1)[None, :], 0)
                for c in range(V.shape[1]):
                    agree_rows.append({"method": m, "version": ver, "window": name, "window_scenario": scen,
                                       "cell": c, "n_models": len(votes), "median_ratio": float(med[c]),
                                       "share_same_sign": float(share[c]),
                                       "models_agree": bool(share[c] >= AGREE and med[c] != 1)})
            # emergence
            for s in ("ssp245", "ssp585"):
                yrs = runs[(models[0], s)][0]
                n_cells = runs[(models[0], s)][1]["risk_season_mean"].shape[1]
                base_mean = np.nanmean(np.stack([np.nanmean(runs[(cm, s)][1]["risk_season_mean"][(yrs >= BASE[0]) & (yrs <= BASE[1])], 0)
                                                 for cm in models]), 0)
                for thr in (1.0, 2.0, -1.0):
                    per = np.stack([en.emergence_year(runs[(cm, s)][0], runs[(cm, s)][1]["risk_season_mean"].astype(float),
                                                      BASE, WINDOW, thr) for cm in models])
                    need = rn.min_models(ec["min_models"], len(models))
                    med, n = en.ensemble_emergence(per, need)
                    by2050 = (per <= 2050).sum(0)
                    for c in range(n_cells):
                        emer_rows.append({"method": m, "version": ver, "scenario": s, "threshold_sn": thr, "cell": c,
                                          "ensemble_year": med[c], "models_emerged_by_2090": int(n[c]),
                                          "models_emerged_by_2050": int(by2050[c])})
                    for horizon in (2050, 2090):
                        em = np.isfinite(med) & (med <= horizon)
                        summ.append({"method": m, "version": ver, "scenario": s, "threshold_sn": thr, "by_year": horizon,
                                     "share_cells": float(em.mean()),
                                     "share_baseline_risk": float(np.nansum(base_mean[em]) / np.nansum(base_mean))})
                        if old_models:
                            tag = {"method": m, "version": ver, "scenario": s, "threshold_sn": thr, "by_year": horizon}
                            compare.setdefault("compare_emergence", []).append(pd.DataFrame([{**tag, **en.emergence_subsets(
                                per, models, old_models, rn.min_models(ec["min_models"], len(old_models)), horizon)}]))
                            compare.setdefault("leave_one_out_emergence", []).append(pd.DataFrame(
                                [{**tag, **r} for r in en.emergence_without(
                                    per, models, ec["leave_out"], lambda n: rn.min_models(ec["min_models"], n), horizon)]))
                            med23, _ = en.ensemble_emergence(per, rn.min_models("two_thirds", len(models)))
                            em23 = np.isfinite(med23) & (med23 <= horizon)
                            compare.setdefault("emergence_two_thirds", []).append(pd.DataFrame([{
                                **tag, "models_needed": rn.min_models("two_thirds", len(models)), "n_models": len(models),
                                "share_cells": float(em23.mean()),
                                "share_baseline_risk": float(np.nansum(base_mean[em23]) / np.nansum(base_mean))}]))
                    log.info("%s %s %s S/N %+.0f: median-of-cells year %s; cells emerged by 2050 %.0f%%, by 2090 %.0f%%",
                             m, ver, s, thr, np.nanmedian(med) if np.isfinite(med).any() else "none",
                             100 * np.mean(np.isfinite(med) & (med <= 2050)), 100 * np.mean(np.isfinite(med)))
    import xarray as xr
    with xr.open_dataset(procs[0] / "yearly_summary.nc") as ds:
        cell_meta = pd.DataFrame({"cell": ds["cell"].values, "lat": ds["lat"].values, "lon": ds["lon"].values})
    agree_rows = [dict(r) for r in pd.DataFrame(agree_rows).merge(cell_meta, on="cell").to_dict("records")]
    emer_rows = [dict(r) for r in pd.DataFrame(emer_rows).merge(cell_meta, on="cell").to_dict("records")]
    pd.DataFrame(agree_rows).to_csv(out / "cell_agreement.csv.gz", index=False)
    pd.DataFrame(emer_rows).to_csv(out / "emergence_cells.csv.gz", index=False)
    pd.DataFrame(summ).to_csv(out / "emergence_summary.csv", index=False)
    for name, tabs in compare.items():
        pd.concat(tabs).to_csv(out / f"{name}.csv", index=False)
    log.info("written: %s", out)


if __name__ == "__main__":
    main()
