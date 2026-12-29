"""Milestone 13: choose which climate models may be added (docs/analysis/m13_model_selection.md).

    python scripts/screen_models.py --steps filters                          # listings and headers only
    python scripts/screen_models.py --region california --steps screen       # needs the historical runs
    python scripts/screen_models.py --steps verdict                          # both regions together

Settings: config/profiles/milestone13_screen.yaml. Existing results are never overwritten.
Outputs: data/published/milestone13/ (filters, verdict) and data/published/<region>/milestone13/<run>/.
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from wildfire import hard_filters, runs  # noqa: E402
from wildfire.config import REPO_ROOT, load_config  # noqa: E402
from wildfire.milestone2 import published_dir, versioned_path  # noqa: E402

log = logging.getLogger("screen_models")


def filters(config: dict) -> None:
    root = REPO_ROOT / config["storage"]["published_dir"]
    source = pd.read_csv(config["hard_filters"]["warming_level_source"], comment="#", skipinitialspace=True)
    path = REPO_ROOT / config["projections"]["gwl_table"]
    ours = pd.read_csv(path, comment="#")
    keys = ["model", "ensemble", "exp", "warming_level"]
    m = ours.merge(source, on=keys, how="left", suffixes=("", "_source"))
    if not ((m.start_year == m.start_year_source) & (m.end_year == m.end_year_source)).all():
        raise ValueError(f"{path} no longer matches its source; settle that before adding rows")
    verdict, headers = hard_filters.run(config, source)
    out = versioned_path(root / "milestone13", "hard_filters", "")
    out.mkdir(parents=True)
    verdict.to_csv(out / "hard_filters.csv", index=False)
    headers.to_csv(out / "headers.csv", index=False)
    log.info("hard filters:\n%s", verdict.T.to_string())
    ok = verdict[verdict["eligible"]].set_index("model")["member"]
    new = source[[ok.get(a) == b for a, b in zip(source["model"], source["ensemble"])]]
    new = new[new["exp"].isin(config["projections"]["scenarios"])
              & new["warming_level"].isin(config["projections"]["warming_levels"])]
    new = new[~new["model"].isin(ours["model"])]
    if len(new):
        with open(path, "a") as f:
            new[list(ours.columns)].to_csv(f, index=False, header=False)
        log.info("Added %d warming-level rows for %s", len(new), sorted(new["model"].unique()))
    want = {c["name"]: (c["member"], c["grid"]) for c in config["climate"]["models"]}
    found = {r.model: (r.member, r.grid) for r in verdict[verdict["eligible"]].itertuples()}
    if want != found:
        log.warning("The screening profile lists %s but the filters found %s: correct the profile", want, found)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", default=["california", "southeast"])
    p.add_argument("--steps", nargs="+", required=True, choices=["filters", "screen", "verdict"])
    p.add_argument("--models", nargs="+", help="only these models (default: all in the profile)")
    p.add_argument("--profile", default="milestone13_screen")
    p.add_argument("--control", action="store_true",
                   help="screen models already in use, to test the script against published numbers; "
                        "reads the default model list and writes to <run>_control")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    configs = [load_config(r, a.profile) for r in a.region]
    if a.control:
        for c, r in zip(configs, a.region):
            c["climate"]["models"] = load_config(r)["climate"]["models"]
            c["screening"]["run"] += "_control"
    if "filters" in a.steps:
        filters(configs[0])
    if {"screen", "verdict"} & set(a.steps):
        from wildfire import screening
        names = a.models or [m["name"] for m in configs[0]["climate"]["models"]]
        run = configs[0]["screening"]["run"]
        if "screen" in a.steps:
            for c in configs:
                screening.screen_region(c, names, published_dir(c) / "milestone13" / run)
        if "verdict" in a.steps:
            out = REPO_ROOT / configs[0]["storage"]["published_dir"] / "milestone13" / run
            runs.refuse_overwrite(out, ["checks.csv", "verdict.csv", "group_checks.csv"])
            stats = pd.concat([screening.read_stats(published_dir(c) / "milestone13" / run, names) for c in configs])
            checks = screening.evaluate(stats, configs[0]["screening"])
            verdict = screening.verdicts(checks, configs[0]["screening"]["overlapping_pairs"], a.region)
            out.mkdir(parents=True, exist_ok=True)
            checks.to_csv(out / "checks.csv", index=False)
            verdict.to_csv(out / "verdict.csv", index=False)
            group = screening.group_checks(stats)
            group.to_csv(out / "group_checks.csv", index=False)
            log.info("checks:\n%s\n\nreported only, all models together:\n%s\n\nverdict:\n%s",
                     checks.to_string(), group.to_string(), verdict.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
