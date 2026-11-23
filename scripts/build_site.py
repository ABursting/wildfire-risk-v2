"""Milestone 9: build the website's data files from published tables.

    python scripts/build_site.py --region california --method qdm

Writes site/data/<region>.json (static site in site/). Southeast: use the main input chosen by
the Milestone 6 hybrid checks (docs/analysis/m6_hybrid_design.md).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from wildfire import site_data  # noqa: E402
from wildfire.config import load_config  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--method", default="qdm")
    a = ap.parse_args(argv)
    config = load_config(a.region)
    p = site_data.write(config, a.method, ROOT / "site" / "data")
    print(p, f"{p.stat().st_size / 1e6:.2f} MB")
    import geopandas as gpd
    from wildfire.milestone2 import region_mask  # noqa: F401  (region box comes from the data)
    stt = gpd.read_file(config["paths"]["raw"] / "boundaries" / "states.gpkg").to_crs(4326)
    js = __import__("json").loads(p.read_text())
    lat, lon = js["cells"]["lat"], js["cells"]["lon"]
    box = (min(lon) - 1, min(lat) - 1, max(lon) + 1, max(lat) + 1)
    stt = stt.cx[box[0]:box[2], box[1]:box[3]][["geometry"]].copy()
    stt["geometry"] = stt.geometry.simplify(0.02)
    sp = ROOT / "site" / "data" / f"states_{config['region']['name']}.geojson"
    sp.write_text(stt.to_json())
    print(sp, f"{sp.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__" and "--replays" not in sys.argv:
    main()


def replays():
    """site/data/replays.json and site/media/*.gif from Milestone 10's outputs."""
    import json
    import shutil

    import pandas as pd
    from wildfire.milestone2 import published_dir

    items = []
    for region in ("california", "southeast"):
        c = load_config(region)
        sel = pd.read_csv(published_dir(c) / "milestone10" / "replay_v1" / "season_selection.csv")
        for _, r in sel[sel.role.fillna("") != ""].iterrows():
            name = f"replay_v1_{int(r.year)}_{r.role}.gif"
            src = c["paths"]["figures"] / name
            dst = ROOT / "site" / "media" / f"{region}_{name}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            role = "Busiest season (most large-fire starts)" if r.role == "showcase" else "Season the model got most wrong"
            items.append({"src": f"media/{dst.name}", "alt": f"{region} {int(r.year)} replay",
                          "title": f"{'California' if region == 'california' else 'Southeast'} {int(r.year)}: {role}",
                          "caption": f"Fire season: model expected {r.model_expected_starts:.0f} large-fire starts; "
                                     f"{int(r.observed_starts)} observed. Model ranked it {int(r.model_rank)} of 10 years, "
                                     f"reality {int(r.observed_rank)} of 10."})
    (ROOT / "site" / "data" / "replays.json").write_text(json.dumps(items, indent=1))


if __name__ == "__main__" and "--replays" in sys.argv:
    replays()
