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


def load_config(region: str, profile: str | None = None) -> dict:
    """Return config/default.yaml merged with config/regions/<region>.yaml.

    ``profile`` layers config/profiles/<profile>.yaml on top of both, for a run that needs other
    climate models or output names (Milestone 13). A profile's ``regions: {<region>: ...}``
    section applies to that region only. Without a profile nothing changes.
    """
    region_file = CONFIG_DIR / "regions" / f"{region}.yaml"
    if not region_file.exists():
        available = sorted(p.stem for p in (CONFIG_DIR / "regions").glob("*.yaml"))
        raise ValueError(f"Unknown region {region!r}. Available: {available}")

    with open(CONFIG_DIR / "default.yaml") as f:
        config = yaml.safe_load(f)
    with open(region_file) as f:
        config = _deep_merge(config, yaml.safe_load(f))

    if profile:
        profile_file = CONFIG_DIR / "profiles" / f"{profile}.yaml"
        if not profile_file.exists():
            available = sorted(p.stem for p in (CONFIG_DIR / "profiles").glob("*.yaml"))
            raise ValueError(f"Unknown profile {profile!r}. Available: {available}")
        with open(profile_file) as f:
            overlay = yaml.safe_load(f)
        per_region = overlay.pop("regions", {}).get(region, {})
        config = _deep_merge(_deep_merge(config, overlay), per_region)
        config["profile"] = profile

    # Region outputs live in their own subfolders so CA and SE never overwrite each other.
    for key, rel in config["paths"].items():
        config["paths"][key] = REPO_ROOT / rel / config["region"]["name"]
    return config
