"""Load the shared config and layer a region config on top of it."""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"


def _deep_merge(base: dict, override: dict) -> dict:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(region: str) -> dict:
    """Return config/default.yaml merged with config/regions/<region>.yaml."""
    region_file = CONFIG_DIR / "regions" / f"{region}.yaml"
    if not region_file.exists():
        available = sorted(p.stem for p in (CONFIG_DIR / "regions").glob("*.yaml"))
        raise ValueError(f"Unknown region {region!r}. Available: {available}")

    with open(CONFIG_DIR / "default.yaml") as f:
        config = yaml.safe_load(f)
    with open(region_file) as f:
        config = _deep_merge(config, yaml.safe_load(f))

    # Region outputs live in their own subfolders so CA and SE never overwrite each other.
    for key, rel in config["paths"].items():
        config["paths"][key] = REPO_ROOT / rel / config["region"]["name"]
    return config
