"""Milestone 5b: strain index on 5a's daily risk (docs/STRAIN_INDEX.md; choices in
docs/analysis/m5b_rules.md).

    python scripts/strain_index.py --region california --steps hindcast validate realism project summarize

Steps:
  hindcast   gridMET risk from 5a's 1992-2014 fits (H) and the refit (H-all) -> data/processed/<region>/milestone5b_v1/
  validate   tests 6.1-6.2 and the region verdict on H              -> validation*.csv, verdict.csv
  realism    test 6.3, climate models' 1992-2014 vs H-all            -> realism.csv
  project    the index for every 5a run                              -> yearly_runs.csv.gz, months_runs.csv.gz
  summarize  changes by window and ensemble summaries                -> changes.csv, ensemble_summary.csv, ...
Outputs: data/published/<region>/milestone5b/milestone5b_v1/ (small tables, committed).
"""
import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wildfire import projections as pj  # noqa: E402
from wildfire import strain as st  # noqa: E402
from wildfire import strain_run as sr  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402

STEPS = ["hindcast", "validate", "realism", "project", "summarize"]
RUN = "milestone5b_v1"
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("strain_index")


def index_for(config, path, fires, weight_periods=None, baseline=None):
    ds = st.read_daily_risk(path)
    risk, times = ds["risk"].to_numpy(), pd.DatetimeIndex(ds["time"].to_numpy())
    units = sr.cell_units(config, ds["lat"].to_numpy(), ds["lon"].to_numpy())
    attrs = dict(ds.attrs)
    ds.close()
    si = config["strain_index"]
    base = tuple(baseline or config["periods"]["baseline"])
    res = st.strain_index(risk, times, units, si, base, weight_periods=weight_periods,
                          unit_scales=fires["scales"])
    return res, attrs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--steps", nargs="+", default=STEPS, choices=STEPS)
    ap.add_argument("--methods", nargs="+", default=None,
                    help="only these bias-adjustment methods (a method added later, e.g. the M6 hybrid); "
                         "tables get a _<methods> suffix and existing ones are never overwritten")
    a = ap.parse_args(argv)
    config = load_config(a.region)
    sfx = ""
    if a.methods:
        config["projections"]["bias_methods"] = list(a.methods)
        sfx = "_" + "_".join(a.methods)
        if {"hindcast", "validate"} & set(a.steps):
            raise SystemExit("--methods applies to realism, project and summarize only")
    si = config["strain_index"]
    out = published_dir(config) / "milestone5b" / RUN
    out.mkdir(parents=True, exist_ok=True)
    hdir = config["paths"]["processed"] / RUN
    risk5a = config["paths"]["processed"] / "milestone5a_v1"
    rng = np.random.default_rng(config["model"]["random_state"])
    hbase = (1992, 2020)
    fires = sr.fire_tables(config)
    log.info("fire tables: %d PSAs with starts; scales: %s", len(fires["starts_by_unit"]),
             {k: (round(v.min(), 2), round(v.median(), 2), round(v.max(), 2)) for k, v in fires["scales"].items()})
    if not a.methods:
        pd.DataFrame(fires["scales"]).assign(starts_1992_2014=fires["starts_by_unit"]).rename_axis("psa").to_csv(out / "unit_scales.csv")
    for name in ("realism.csv", "yearly_runs.csv.gz", "changes.csv"):
        stem, ext = name.split(".", 1)
        if a.methods and (out / f"{stem}{sfx}.{ext}").exists() and {"realism", "project", "summarize"} & set(a.steps):
            raise FileExistsError(out / f"{stem}{sfx}.{ext}")

    if "hindcast" in a.steps:
        paths = sr.hindcast(config, hdir)
        rows = []
        for k, p in paths.items():
            ds = st.read_daily_risk(p)
            r = ds["risk"].to_numpy()
            rows.append({"file": p.name, "shape": str(r.shape), "time_start": str(ds.time.values[0])[:10],
                         "time_end": str(ds.time.values[-1])[:10], "nan_pct": float(np.isnan(r).mean() * 100),
                         "min": float(np.nanmin(r)), "median": float(np.nanmedian(r)), "max": float(np.nanmax(r)),
                         "units": "raw score per cell-day", "size_mb": p.stat().st_size / 1e6})
            ds.close()
        pd.DataFrame(rows).to_csv(out / "audit_hindcast.csv", index=False)
        log.info("hindcast audit:\n%s", pd.DataFrame(rows).to_string())

    if "validate" in a.steps:
        pl = st.load_pl(config)
        allv, verdicts = [], []
        for ver in config["strain_index"]["validation"]["hindcast"]["versions"]:
            res, _ = index_for(config, hdir / f"hindcast_H_{ver}.nc", fires, baseline=hbase)
            v = sr.validate(config, res, fires, pl, rng).assign(version=ver)
            allv.append(v)
            req, fills = si["validation"]["overall_required"], si["validation"]["overall_fills"]
            for w in ["starts", *si["weightings"][1:], "count"]:
                vv = v[(v.weighting == w) & (v.smoothing_days == 7) & (v.years.isin(["1992-2024", "2015-2024"]))]
                d = {}
                for t in req:
                    for f in fills:
                        r = vv[(vv.test == t) & ((vv.fill == f) | (vv.fill == "n/a"))]
                        if len(r):
                            d[(t, f)] = r.iloc[0].to_dict()
                verdicts.append({"version": ver, "weighting": w, **st.region_verdict(d, req, fills)})
            log.info("%s validated: %s", ver, [x for x in verdicts if x["version"] == ver])
        pd.concat(allv).to_csv(out / "validation.csv", index=False)
        pd.DataFrame(verdicts).to_csv(out / "verdict.csv", index=False)

    if "realism" in a.steps:
        rows = []
        core = tuple(si["season_core_fraction"])
        rcfg = si["validation"]["realism"]
        for ver in config["strain_index"]["validation"]["hindcast"]["versions"]:
            hres, _ = index_for(config, hdir / f"hindcast_Hall_{ver}.nc", fires, baseline=hbase)
            hs = sr.yearly_realism_stats(hres, (1992, 2014), core)
            hw = hres["weights"]
            for method in config["projections"]["bias_methods"]:
                for cm in [m["name"] for m in config["climate"]["models"]]:
                    p = risk5a / f"risk_{cm}_ssp245_{method}_{ver}.nc"
                    res, _ = index_for(config, p, fires)
                    ms = sr.yearly_realism_stats(res, (1992, 2014), core)
                    r = sr.realism(ms, hs, rcfg, rng).assign(climate_model=cm, method=method, version=ver)
                    w = res["weights"].reindex(hw.index).fillna(0)
                    r["weights_spearman_vs_hindcast"] = sr._spearman(w, hw)
                    rows.append(r)
                    log.info("realism %s %s %s: flagged %s", ver, method, cm, r.loc[r.flagged, "statistic"].tolist())
        pd.concat(rows).to_csv(out / f"realism{sfx}.csv", index=False)

    if "project" in a.steps:
        yearly, months, weights = [], [], []
        wp = {"2041-2070": (2041, 2070), "2071-2100": (2071, 2100)}
        for p in sorted(risk5a.glob("risk_*.nc")):
            _, cm, scen, method, ver = p.stem.split("_")
            if a.methods and method not in a.methods:
                continue
            res, _ = index_for(config, p, fires, weight_periods=wp)
            run = {"climate_model": cm, "scenario": scen, "method": method, "version": ver}
            y, m = sr.run_summary(res, run, tuple(config["periods"]["baseline"]), si)
            yearly.append(y)
            months.append(m)
            weights.append(res["weights"].rename("weight").rename_axis("psa").reset_index().assign(**run))
            log.info("%s: baseline high share %.3f, dropped %d days", p.stem, res["baseline_high_share"], res["days_dropped_missing"])
        pd.concat(yearly).to_csv(out / f"yearly_runs{sfx}.csv.gz", index=False)
        pd.concat(months).to_csv(out / f"months_runs{sfx}.csv.gz", index=False)
        pd.concat(weights).to_csv(out / f"unit_weights_runs{sfx}.csv", index=False)

    if "summarize" in a.steps:
        summarize(config, out, sfx)


def summarize(config, out, sfx=""):
    y = pd.read_csv(out / f"yearly_runs{sfx}.csv.gz")
    mo = pd.read_csv(out / f"months_runs{sfx}.csv.gz")
    win = pj.gwl_windows(config)
    b0, b1 = config["periods"]["baseline"]
    stats = ["high_days", "core_span_days", "longest_run_days"]
    keys = ["climate_model", "scenario", "method", "version", "index_variant"]
    rows = []
    for k, g in y.groupby(keys):
        g = g.set_index("year")
        base = g.loc[b0:b1]
        run = dict(zip(keys, k))
        windows = [("mid_century", k[1], 2041, 2070), ("late_century", k[1], 2071, 2100)]
        for _, w in win[(win.climate_model == k[0]) & (win.scenario == k[1])].iterrows():
            windows.append((f"GWL {w['warming_level']:.1f}C", "both", int(w["start_year"]), int(w["end_year"])))
        for name, scen, y0, y1 in windows:
            f = g.loc[y0:y1]
            row = {**run, "window": name, "window_scenario": scen, "years": f"{y0}-{y1}"}
            for s in stats:
                row[f"{s}_base"] = float(base[s].mean())
                row[f"{s}_future"] = float(f[s].mean())
                row[f"{s}_change"] = row[f"{s}_future"] - row[f"{s}_base"]
            row["expected_starts_ratio"] = float(f["expected_starts"].mean() / base["expected_starts"].mean())
            rows.append(row)
    ch = pd.DataFrame(rows)
    ch.to_csv(out / f"changes{sfx}.csv", index=False)
    grp = ["method", "version", "index_variant", "window", "window_scenario"]
    agg = {}
    for s in stats:
        agg[f"{s}_base_median"] = (f"{s}_base", "median")
        agg[f"{s}_future_median"] = (f"{s}_future", "median")
        agg[f"{s}_change_median"] = (f"{s}_change", "median")
        agg[f"{s}_change_min"] = (f"{s}_change", "min")
        agg[f"{s}_change_max"] = (f"{s}_change", "max")
    agg["expected_starts_ratio_median"] = ("expected_starts_ratio", "median")
    agg["n_runs"] = ("high_days_change", "size")
    agg["n_increase"] = ("high_days_change", lambda x: int((x > 0).sum()))
    ens = ch.groupby(grp).agg(**agg).reset_index()
    ens.to_csv(out / f"ensemble_summary{sfx}.csv", index=False)
    # high days by month, per window (starts index), ensemble median of per-run means
    mrows = []
    for k, g in mo.groupby(["climate_model", "scenario", "method", "version"]):
        for name, y0, y1 in (("baseline", b0, b1), ("mid_century", 2041, 2070), ("late_century", 2071, 2100)):
            s = g[(g.year >= y0) & (g.year <= y1)].groupby("month").high_days.mean()
            for mth, v in s.items():
                mrows.append(dict(zip(["climate_model", "scenario", "method", "version"], k), window=name, month=mth, high_days=v))
    mm = pd.DataFrame(mrows)
    mm.groupby(["method", "version", "scenario", "window", "month"]).high_days.median().reset_index().to_csv(
        out / f"high_days_by_month{sfx}.csv", index=False)
    log.info("summary written: %s", out)


if __name__ == "__main__":
    main()
