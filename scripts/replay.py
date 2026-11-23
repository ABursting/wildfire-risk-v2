"""Milestone 10: fire-season replay GIFs (rules: docs/analysis/m10_replay_rules.md).

    python scripts/replay.py --region california

Writes data/published/<region>/milestone10/replay_v1/season_selection.csv and
figures/<region>/replay_v1_<year>_<role>.gif. Never overwrites an existing GIF.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wildfire import replay as rp  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    a = ap.parse_args(argv)
    config = load_config(a.region)
    times, risk, lat, lon = rp.load_hindcast(config)
    fires = rp.load_fires(config)
    sel = rp.select_seasons(times, risk, fires, config["region"]["fire_season_months"])
    out = published_dir(config) / "milestone10" / "replay_v1"
    out.mkdir(parents=True, exist_ok=True)
    sel.to_csv(out / "season_selection.csv", index=False)
    print(sel.round(2).to_string())
    for _, r in sel[sel.role != ""].iterrows():
        gif = config["paths"]["figures"] / f"replay_v1_{int(r.year)}_{r.role}.gif"
        if gif.exists():
            print("exists, skipped:", gif)
            continue
        why = ("Showcase: most observed large-fire starts, 2015-2024" if r.role == "showcase"
               else "Miss: model and observed season ranks differ most, 2015-2024")
        note = (f"{why}. Fire season: model expected {r.model_expected_starts:.0f} starts, "
                f"observed {int(r.observed_starts)}")
        rp.render(config, times, risk, lat, lon, fires, int(r.year), gif, note)
        print("written:", gif, f"{gif.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
