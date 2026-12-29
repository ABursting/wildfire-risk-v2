"""Milestone 1: download and region-subset every dataset.

Examples
--------
Full run for both regions (resumable; re-running skips verified files):
    python scripts/download.py --region california southeast

Small test run (one year of everything):
    python scripts/download.py --region california southeast --years 2014 2050 --models MPI-ESM1-2-HR

Keep data between sessions (needs the HF_TOKEN environment secret):
    python scripts/download.py --region california southeast --pull     # before
    python scripts/download.py --region california southeast --push     # after
"""

import argparse
import logging
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wildfire import download as dl  # noqa: E402
from wildfire import storage  # noqa: E402
from wildfire import runs  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import versioned_path  # noqa: E402

DATASETS = ["boundaries", "npl", "fpa", "gridmet", "nex", "landfire"]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", nargs="+", required=True, help="one or more region names")
    p.add_argument("--datasets", nargs="+", choices=DATASETS, default=DATASETS)
    p.add_argument("--models", nargs="+", help="subset of climate models (default: all in config)")
    p.add_argument("--scenarios", nargs="+", help="subset of scenarios (default: all in config)")
    p.add_argument("--years", nargs="+", type=int, help="only these years (for test runs)")
    p.add_argument("--workers", type=int, default=4, help="parallel NEX-GDDP requests")
    p.add_argument("--pull", action="store_true", help="restore data/raw from Hugging Face first")
    p.add_argument("--include", nargs="+", metavar="PATTERN",
                   help='with --pull: restore only matching files, e.g. "gridmet/*" "fpa_fod/*"')
    p.add_argument("--push", action="store_true", help="upload data/raw to Hugging Face at the end")
    p.add_argument("--milestone", default="milestone_1",
                   help="which milestone's transfer budget to count against (config data_budget)")
    p.add_argument("--profile", help="settings in config/profiles/, e.g. milestone13_screen")
    p.add_argument("--no-audit", action="store_true", help="skip the (slow) audit table")
    p.add_argument("--no-download", action="store_true", help="skip downloading (e.g. push/audit only)")
    args = p.parse_args(argv)
    if args.include and not args.pull:
        p.error("--include needs --pull")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("download")
    configs = [runs.apply_added_models(load_config(r, args.profile)) for r in args.region]
    for c in configs:
        c["paths"]["raw"].mkdir(parents=True, exist_ok=True)
    budget = dl.Budget.from_config(configs[0], args.milestone)
    log.info("Transfer so far this milestone: %.2f GB (limit %.0f GB)", budget.total_gb, budget.limit / 1e9)

    if args.pull:
        for c in configs:
            log.info("Restored %d files for %s from Hugging Face", storage.pull(c, args.include, budget),
                     c["region"]["name"])

    t0 = time.time()
    try:
        if not args.no_download:
            run_downloads(args, configs, budget, log)
    except dl.BudgetExceeded as err:
        log.error("%s", err)
        return 2
    finally:
        for c in configs:
            manifest = dl.build_manifest(c)
            log.info("Manifest written: %s", manifest)
        log.info("Transferred this milestone: %.2f GB; elapsed %.1f min", budget.total_gb, (time.time() - t0) / 60)

    for c in configs if not args.no_audit else []:
        audit = dl.audit_region(c)
        # a new file each time: the committed milestone1_audit.csv is never replaced
        out = versioned_path(dl.REPO_ROOT / "data" / "published" / c["region"]["name"] / "audit",
                             f"{args.milestone}_audit", ".csv")
        audit.to_csv(out, index=False)
        log.info("Audit for %s (%d rows) -> %s", c["region"]["name"], len(audit), out)

    if args.push:
        for c in configs:
            log.info("Uploaded to %s", storage.push(c))
    return 0


def run_downloads(args, configs, budget, log):
    if "boundaries" in args.datasets:
        log.info("Boundaries: %d files", len(dl.fetch_boundaries(configs, budget)))
    if "npl" in args.datasets:
        log.info("National Preparedness Level: %d files", len(dl.fetch_npl(configs, budget)))
    if "fpa" in args.datasets:
        log.info("FPA-FOD: %d files", len(dl.fetch_fpa(configs, budget)))
    if "gridmet" in args.datasets:
        lo, hi = configs[0]["reference"]["years"]
        for year in range(lo, hi + 1):
            if args.years and year not in args.years:
                continue
            log.info("gridMET %d: %d files", year, len(dl.fetch_gridmet_year(configs, year, budget)))
    if "landfire" in args.datasets:
        log.info("LANDFIRE fire regime groups: %d files", len(dl.fetch_landfire_frg(configs, budget)))
    if "nex" in args.datasets:
        for c in configs:
            tasks = list(dl.nex_tasks(c, args.models, args.scenarios, args.years))
            log.info("NEX-GDDP %s: %d variable-years to check", c["region"]["name"], len(tasks))
            done = 0
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                futures = [pool.submit(dl.fetch_nex_year, c, *t, budget) for t in tasks]
                for f in as_completed(futures):
                    f.result()  # re-raises BudgetExceeded or a validation error
                    done += 1
                    if done % 100 == 0 or done == len(tasks):
                        log.info("NEX-GDDP %s: %d/%d (%.2f GB so far)", c["region"]["name"], done,
                                 len(tasks), budget.total_gb)


if __name__ == "__main__":
    sys.exit(main())
