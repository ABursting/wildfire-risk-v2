"""Assemble the public website (GitHub Pages) from site/report and site/data.

    python scripts/build_pages.py [--out _site]

The report page reads its data from ../data/ inside the repository. On Pages it is served at the
site root, so the data files are copied next to it and the paths rewritten to data/. Only the
report and the data it reads are published; the prototypes (site/a, site/b, site/v0) are not.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_FILES = ["california.json", "southeast.json", "replay_california.json", "replay_southeast.json",
              "states_california.geojson", "states_southeast.geojson"]


def build(out: Path) -> list[Path]:
    src = ROOT / "site" / "report"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / "data").mkdir()
    for name in DATA_FILES:
        shutil.copy2(ROOT / "site" / "data" / name, out / "data" / name)
    for js in (out / "js").glob("*.js"):
        js.write_text(re.sub(r"\.\./data/", "data/", js.read_text()))
    (out / ".nojekyll").write_text("")          # serve files as they are, no Jekyll processing
    left = [p for p in out.rglob("*") if p.is_file() and "../" in p.read_text(errors="ignore") and p.suffix in {".js", ".html", ".css"}]
    if left:
        sys.exit(f"paths outside the site remain in: {left}")
    return sorted(p for p in out.rglob("*") if p.is_file())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "_site"))
    a = ap.parse_args(argv)
    files = build(Path(a.out))
    size = sum(p.stat().st_size for p in files) / 1e6
    print(f"{len(files)} files, {size:.1f} MB -> {a.out}")


if __name__ == "__main__":
    main()
