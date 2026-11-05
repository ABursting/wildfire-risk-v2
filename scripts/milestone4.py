"""Milestone 4: validation and interpretation (see src/wildfire/milestone4.py).

    python scripts/milestone4.py --region california
    python scripts/milestone4.py --region southeast --steps models size
    python scripts/milestone4.py --compare           # after both regions have run

Needs data/processed/<region>/features_gridmet_v<N>.nc and gridMET tmmn files in data/raw.
Each run writes data/published/<region>/milestone4/<run>/ (never overwritten) and saves its
models to models/<region>/milestone4_v<N>.joblib.
"""

import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402

from wildfire import milestone4 as m4  # noqa: E402
from wildfire import train as tr  # noqa: E402
from wildfire.config import REPO_ROOT, load_config  # noqa: E402
from wildfire.milestone2 import published_dir, versioned_path  # noqa: E402

STEPS = ["models", "spatial", "interpret", "size"]


def run_region(region: str, steps, n_boot: int, log) -> Path:
    t0 = time.time()
    config = load_config(region)
    P = m4.prepare(config)
    log.info("%s: loaded in %.1f min; train %d rows, validate %d, test %d", region, (time.time() - t0) / 60,
             len(P["Xtr"]), len(P["Xva"]), len(P["Xte"]))
    model_path = versioned_path(config["paths"]["models"], "milestone4", ".joblib")
    out = published_dir(config) / "milestone4" / model_path.stem
    out.mkdir(parents=True, exist_ok=False)
    m4.audit_columns(P["data"]).to_csv(out / "audit_new_inputs.csv", index=False)

    fitted = m4.fit_models(config, P)
    bundle = {"models": fitted, "medians": P["medians"], "features_file": P["data"].source,
              "note": "Milestone 4 refits. Raw scores for projections (owner decision G)."}
    if "models" in steps:
        metrics, per_year = m4.model_metrics(config, P, fitted)
        metrics.to_csv(out / "metrics.csv", index=False)
        per_year.to_csv(out / "per_year.csv", index=False)
        warming = m4.warming_test(config, P, fitted)
        warming.to_csv(out / "warming_test.csv", index=False)
        m4.gsi_recommendation(config, metrics, warming).to_csv(out / "gsi_recommendation.csv", index=False)
        log.info("%s: models step done (%.1f min)", region, (time.time() - t0) / 60)
    if "spatial" in steps:
        cv, folds = m4.spatial_cv(config, P, fitted)
        cv.to_csv(out / "spatial_cv.csv", index=False)
        folds.to_csv(out / "spatial_cv_folds.csv", index=False)
        log.info("%s: spatial step done (%.1f min)", region, (time.time() - t0) / 60)
    if "interpret" in steps:
        X, meta = m4.interpretation_sample(config, P)
        imp = pd.concat([m4.grouped_importance(config, *fitted[n], X, meta, n)
                         for n in ("hgb_main", "hgb_main_gsi")], ignore_index=True)
        imp.to_csv(out / "importance.csv", index=False)
        curves, dirs = m4.ale_table(config, fitted, X, meta)
        curves.to_csv(out / "ale.csv", index=False)
        dirs.to_csv(out / "directions.csv", index=False)
        m4.ale_by_subregion(config, fitted, X, meta, P["data"].cells).to_csv(out / "ale_by_subregion.csv", index=False)
        m4.calendar_proxy_check(config, X, meta).to_csv(out / "calendar_proxy.csv", index=False)
        shap_tab = pd.concat([m4.shap_summary(config, *fitted[n], X, meta, n)
                              for n in ("hgb_main", "hgb_main_gsi")], ignore_index=True)
        shap_tab.to_csv(out / "shap.csv", index=False)
        log.info("%s: interpret step done (%.1f min)", region, (time.time() - t0) / 60)
    if "size" in steps:
        size = m4.size_after_discovery(config, P, n_boot=n_boot)
        for k in ("metrics", "by_period", "per_year", "after_weather_by_period"):
            size[k].to_csv(out / f"size_{k}.csv", index=False)
        bundle["size_after_discovery"] = size["fitted"]
        log.info("%s: size step done (%.1f min)", region, (time.time() - t0) / 60)
    joblib.dump(bundle, model_path)
    experiment = {"run_utc": pd.Timestamp.now("UTC").isoformat(timespec="seconds"), "git_commit": tr.git_commit(),
                  "git_dirty": tr.git_dirty(), "config_hash": tr.config_hash(config), "region": region,
                  "features_file": P["data"].source, "model_file": model_path.name,
                  "train_rows": len(P["Xtr"]), "train_positives": int(P["mtr"]["start"].sum()),
                  "negative_sample_fraction": config["model"]["negative_sample_fraction"]}
    if "models" in steps:
        tr.append_experiment_log(experiment, metrics)
    log.info("%s done in %.1f min -> %s", region, (time.time() - t0) / 60, out)
    return out


def latest_run(region: str) -> Path:
    config = load_config(region)
    runs = sorted((published_dir(config) / "milestone4").glob("milestone4_v*"),
                  key=lambda p: int(p.name.split("_v")[-1]))
    return runs[-1]


def compare(regions, log) -> Path:
    tables = {}
    for r in regions:
        d = latest_run(r)
        tables[r] = {k: pd.read_csv(d / f"{k}.csv") for k in ("importance", "metrics", "per_year", "spatial_cv")}
        log.info("comparison uses %s", d)
    out = versioned_path(REPO_ROOT / "data" / "published", "milestone4_comparison", ".csv")
    m4.compare_regions(tables).to_csv(out, index=False)
    log.info("comparison -> %s", out)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", default=[])
    p.add_argument("--steps", nargs="+", choices=STEPS, default=STEPS)
    p.add_argument("--n-boot", type=int, default=200)
    p.add_argument("--compare", action="store_true", help="CA vs SE table from each region's latest run")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("milestone4")
    for region in args.region:          # one region at a time (memory)
        run_region(region, args.steps, args.n_boot, log)
    if args.compare:
        compare(["california", "southeast"], log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
