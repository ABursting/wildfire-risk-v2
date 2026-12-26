"""Milestone 5a: projections of daily large-fire-start risk (see src/wildfire/projections.py).

    python scripts/projections.py --region california --steps train
    python scripts/projections.py --region california --steps project summarize
    python scripts/projections.py --region california --steps push      # after reporting sizes

Needs the full data restore (gridMET, fire records, LANDFIRE, NEX-GDDP climate models) and
data/processed/<region>/features_gridmet_v<N>.nc. Run regions one at a time (memory).

Outputs (never overwritten; the run name is the model file's stem, e.g. milestone5a_v1):
- models/<region>/milestone5a_v<N>.joblib                         (not committed)
- data/processed/<region>/milestone5a_v<N>/risk_*.nc              daily raw risk, for 5b (Hugging Face)
- data/processed/<region>/milestone5a_v<N>/yearly_summary.nc      per-cell yearly numbers (Hugging Face)
- data/published/<region>/milestone5a/milestone5a_v<N>/*.csv      small tables (committed)
"""

import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from wildfire import projections as pj  # noqa: E402
from wildfire import runs, storage  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir, versioned_path  # noqa: E402

STEPS = ["train", "project", "summarize", "residual_checks", "push"]


def latest_run(config) -> str:
    paths = sorted(config["paths"]["models"].glob("milestone5a_v*.joblib"), key=lambda p: int(p.stem.split("_v")[-1]))
    if not paths:
        raise FileNotFoundError("Run --steps train first")
    return paths[-1].stem


def audit_risk_files(folder: Path) -> pd.DataFrame:
    import xarray as xr
    rows = []
    for f in sorted(folder.glob("risk_*.nc")):
        with xr.open_dataset(f) as ds:
            lg = ds["risk_logit"].values
        p = 1 / (1 + np.exp(-lg[np.isfinite(lg)]))
        t = ds.indexes["time"]
        rows.append({"file": f.name, "shape": str(lg.shape), "time_start": str(t[0])[:10], "time_end": str(t[-1])[:10],
                     "nan_pct": round(100 * (1 - p.size / lg.size), 3), "min": float(p.min()),
                     "median": float(np.median(p)), "max": float(p.max()), "units": "probability-like raw score per cell-day",
                     "size_mb": round(f.stat().st_size / 1e6, 1)})
    return pd.DataFrame(rows)


def run_region(region: str, steps, models, log, methods=None, resume=False, profile=None) -> None:
    t0 = time.time()
    config = runs.apply_added_models(load_config(region, profile))
    fire_model = config["runs"].get("fire_model")     # a profile names the fitted model to reuse
    if fire_model and "train" in steps:
        raise SystemExit(f"Profile {profile} reuses {fire_model}; it never trains a fire model")
    # --methods: add bias-adjustment methods to an existing run without redoing the others (e.g.
    # MBCn for California after its trigger fired). Their tables get a "_<methods>" suffix.
    sfx = ""
    if methods:
        config["projections"]["bias_methods"] = list(methods)
        config["projections"]["raw_sign_check"] = None
        sfx = "_" + "_".join(methods)
    if "train" in steps:
        path = versioned_path(config["paths"]["models"], "milestone5a", ".joblib")
        out = published_dir(config) / "milestone5a" / path.stem
        if out.exists():       # before fitting: a missing model file must not reuse a published name
            raise FileExistsError(f"{out} is already published but {path} is missing. Restore the model file")
        bundle, warm = pj.train_projection_models(config)
        joblib.dump(bundle, path)
        out.mkdir(parents=True, exist_ok=False)
        warm.to_csv(out / "warming_test.csv", index=False)
        pd.DataFrame(bundle["fit_info"]).to_csv(out / "fit_info.csv", index=False)
        log.info("%s: trained -> %s (%.1f min)\n%s", region, path, (time.time() - t0) / 60, warm.to_string())
    fire_model = fire_model or latest_run(config)
    run = config["runs"]["risk"]["name"] or fire_model
    out = published_dir(config) / config["runs"]["risk"]["group"] / run
    risk_dir = config["paths"]["processed"] / run
    if "project" in steps:
        bundle = joblib.load(config["paths"]["models"] / f"{fire_model}.joblib")
        names = models or runs.models_to_run(config)
        tables = [f"{n}{sfx}.csv" for n in ("pipeline_consistency", "observed_vs_predicted_by_month",
                                            "monthly_regional_risk", "cleaning_counts", "mbcn_stats",
                                            "historical_check", "audit_risk_files")]
        if config["projections"].get("raw_sign_check"):
            tables.append("raw_weather_late_change.csv")
        if resume:
            runs.check_resume(risk_dir / f"parts{sfx}", names)
        else:
            runs.refuse_overwrite(out, tables)
        out.mkdir(parents=True, exist_ok=True)
        # Resumable: each finished climate model is saved to parts/; a restarted run (--resume)
        # skips those and never rewrites their risk files.
        parts = risk_dir / f"parts{sfx}"
        if not resume:
            risk_dir.mkdir(parents=True, exist_ok=bool(methods))  # never overwrite a run's risk files
            if methods and any(risk_dir.glob(f"risk_*_{methods[0]}_*.nc")):
                raise FileExistsError(f"{risk_dir} already has {methods} risk files")
        parts.mkdir(parents=True, exist_ok=True)
        ctx = pj.observed_context(config)
        ctx["obs_t"], ctx["obs"] = pj.obs_cells(config)
        scorer = pj.Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
        all_cells = np.arange(len(ctx["data"].cells))
        cols = scorer.features(ctx["obs_t"], ctx["obs"], all_cells)
        obs_risk = scorer.risk(cols, all_cells, bundle["models"])
        consistency = pj.pipeline_consistency(config, ctx, bundle, obs_risk)
        consistency.to_csv(out / f"pipeline_consistency{sfx}.csv", index=False)
        log.info("Pipeline consistency (projection path vs training table on gridMET):\n%s", consistency.to_string())
        pj.observed_by_month(config, ctx, {v: (ctx["obs_t"], r) for v, r in obs_risk.items()}).to_csv(
            out / f"observed_vs_predicted_by_month{sfx}.csv", index=False)
        # Free what the checks above needed (~4.5 GB in the Southeast): the observed feature table
        # and the training-table columns. Normals, maxima and static inputs are kept in ctx.
        del cols
        ctx["data"].columns.clear()
        import gc
        gc.collect()
        yearly, monthly, counts, raw_check, mstats, diags = [], [], [], [], [], {}
        for m in names:
            part = parts / f"{m}.joblib"
            if part.exists():
                res = joblib.load(part)
                log.info("%s: loaded from %s (finished before a restart)", m, part)
            else:
                stale = [f for f in risk_dir.glob(f"risk_{m}_*.nc")
                         if any(f"_{me}_" in f.name for me in config["projections"]["bias_methods"])]
                for f in stale:            # written by a run that died before saving its part
                    log.warning("Removing %s from an interrupted run", f.name)
                    f.unlink()
                res = pj.project_model(config, ctx, bundle, m, out, risk_dir, config["projections"]["cell_chunks"])
                joblib.dump(res, part)
            yearly += res["yearly"]
            monthly += res["monthly"]
            counts.append(res["counts"])
            raw_check += res["raw_check"]
            mstats.append(res["mbcn_stats"])
            diags[m] = res["diag"]
            pd.concat(monthly).to_csv(out / f"monthly_regional_risk{sfx}.csv", index=False)
        pj.save_yearly(risk_dir / f"yearly_summary{sfx}.nc", yearly, ctx["data"].cells)
        pd.concat(counts).to_csv(out / f"cleaning_counts{sfx}.csv", index=False)
        pd.DataFrame(mstats).to_csv(out / f"mbcn_stats{sfx}.csv", index=False)
        rc = pd.DataFrame(raw_check)
        if len(rc):
            rc = rc.groupby(["climate_model", "scenario", "version"], as_index=False)[["base_sum", "late_sum"]].sum()
            rc["late_vs_base_ratio_raw_weather"] = rc["late_sum"] / rc["base_sum"]
            rc.to_csv(out / "raw_weather_late_change.csv", index=False)
        hc = pj.historical_check(config, ctx["obs_t"], obs_risk, diags)
        hc.to_csv(out / f"historical_check{sfx}.csv", index=False)
        log.info("Historical check:\n%s", hc.to_string())
        audit = audit_risk_files(risk_dir)
        audit.to_csv(out / f"audit_risk_files{sfx}.csv", index=False)   # all risk files of the run
        log.info("%s: daily risk files %.2f GB total\n%s", region, audit["size_mb"].sum() / 1e3, audit.to_string())
    if "summarize" in steps:
        # With --methods (a method added later, e.g. the Milestone 6 hybrid), only that method's
        # summaries are read and every table gets the "_<methods>" suffix, so the run's earlier
        # tables are never overwritten. Trigger and clustering checks belong to the original run.
        files = [risk_dir / f"yearly_summary{sfx}.nc"] if methods else sorted(risk_dir.glob("yearly_summary*.nc"))
        yearly = [s for f in files for s in pj.load_yearly(f)]
        config["projections"]["bias_methods"] = sorted({k[2] for k, _, _ in yearly}, key=lambda m: m != "qdm")
        changes, cells = pj.change_tables(config, yearly)
        runs.refuse_overwrite(out, [f"{n}{sfx}.csv" for n in ("changes", "ensemble_summary", "cell_changes_median")]
                              + ([] if methods else ["clustering_check.csv", "mbcn_trigger.csv"]))
        changes.to_csv(out / f"changes{sfx}.csv", index=False)
        pj.ensemble_summary(changes).to_csv(out / f"ensemble_summary{sfx}.csv", index=False)
        pj.cell_map_table(cells, config).to_csv(out / f"cell_changes_median{sfx}.csv", index=False)
        from wildfire import plots5a
        fig_dir = config["paths"]["figures"]
        fig_dir.mkdir(parents=True, exist_ok=True)
        cells_df = pd.read_csv(published_dir(config) / "cells.csv")
        cells_df = cells_df[cells_df["in_region"]].sort_values(["lat", "lon"]).reset_index(drop=True)
        cell_med = pd.read_csv(out / f"cell_changes_median{sfx}.csv")
        for method in config["projections"]["bias_methods"]:
            plots5a.change_maps(cell_med, cells_df, config["region"]["label"], method,
                                fig_dir / f"{run}_change_map_{method}.png")
        plots5a.gwl_chart(changes, config["region"]["label"], fig_dir / f"{run}_warming_levels{sfx}.png")
        if methods:
            log.info("%s: summaries for %s written with suffix %s", region, methods, sfx)
        else:
            bundle = joblib.load(config["paths"]["models"] / f"{fire_model}.joblib")
            pj.clustering_check(config, bundle, risk_dir).to_csv(out / "clustering_check.csv", index=False)
            if not profile:        # the trigger's "3 of 6 models" rule was for the original six
                trig = pj.trigger(config, out)
                trig.to_csv(out / "mbcn_trigger.csv", index=False)
                log.info("Trigger:\n%s", trig.to_string())
    if "residual_checks" in steps:
        from wildfire import residuals
        runs.refuse_overwrite(out, ["residual_checks.csv"])
        rc = residuals.follow_up_checks(config)
        rc.to_csv(out / "residual_checks.csv", index=False)
        log.info("Residual follow-up checks:\n%s", rc.drop(columns="rel_top_by_year").round(3).to_string())
    if "push" in steps:
        remote = storage.push_folder(config, risk_dir, f"derived/{region}/{run}")
        log.info("Pushed %s -> %s", risk_dir, remote)
    log.info("%s: steps %s done in %.1f min", region, steps, (time.time() - t0) / 60)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", required=True)
    p.add_argument("--steps", nargs="+", default=["train", "project", "summarize"], choices=STEPS)
    p.add_argument("--models", nargs="+", help="climate models (default: all in config, or only the added ones with a profile)")
    p.add_argument("--resume", action="store_true", help="continue an interrupted project step")
    p.add_argument("--methods", nargs="+", choices=["qdm", "mbcn", "hybrid"],
                   help="only these bias-adjustment methods, added to the latest run")
    p.add_argument("--profile", help="settings in config/profiles/, e.g. milestone13")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log = logging.getLogger("projections")
    for r in args.region:
        run_region(r, args.steps, args.models, log, args.methods, args.resume, args.profile)
    return 0


if __name__ == "__main__":
    sys.exit(main())
