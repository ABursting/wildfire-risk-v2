"""Rebuild the fire model and prove it is the one behind the published results (Milestone 13).

    python scripts/fire_model_check.py --region california

Uses models/<region>/<name>.joblib if it is there; otherwise refits it (src/wildfire/identity.py)
into a "candidate" file. The candidate gets the real name only if it passes. Tables go to
data/published/<region>/milestone13/fire_model_check_v<N>/.
Needs the observed raw data, features_gridmet and the stored hindcasts (milestone5b_v1).
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402

from wildfire import identity, storage  # noqa: E402
from wildfire import projections as pj  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir, versioned_path  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--region", required=True)
    p.add_argument("--push", action="store_true", help="back an accepted model up to the private dataset")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    log = logging.getLogger("fire_model_check")
    config = load_config(a.region)
    name = config["identity_check"]["fire_model"]
    folder = config["paths"]["models"]
    final, cand = folder / f"{name}.joblib", folder / f"{name}.candidate.joblib"
    pub = published_dir(config)
    out = versioned_path(pub / "milestone13", "fire_model_check", "")
    if final.exists():
        path = final
    else:
        path = cand
        if not cand.exists():
            bundle, warm = pj.train_projection_models(config)
            folder.mkdir(parents=True, exist_ok=True)
            joblib.dump(bundle, cand)
            warm.to_csv(folder / "candidate_warming_test.csv", index=False)
    bundle = joblib.load(path)
    table = identity.check_bundle(config, bundle)
    result = identity.overall(table.loc[table["decides"], "outcome"])
    out.mkdir(parents=True)
    table.assign(model_file=path.name).to_csv(out / "risk_comparison.csv", index=False)
    pd.DataFrame(bundle["fit_info"]).to_csv(out / "fit_info.csv", index=False)
    warm_file = folder / "candidate_warming_test.csv"
    if warm_file.exists():
        old = pd.read_csv(pub / "milestone5a" / name / "warming_test.csv")
        keys = ["region", "scenario", "model"]
        old.merge(pd.read_csv(warm_file), on=keys, suffixes=("_stored", "_rebuilt")).to_csv(
            out / "warming_test_comparison.csv", index=False)
    log.info("%s: %s\n%s", a.region, result.upper(), table.T.to_string())
    if result != "same":
        log.error("Not accepted (%s). See docs/analysis/m13_model_selection.md, 'Before screening'", result)
        return 1
    if path == cand:
        cand.rename(final)
    if a.push:
        log.info("Backed up to %s", storage.push_folder(config, folder, f"models/{a.region}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
