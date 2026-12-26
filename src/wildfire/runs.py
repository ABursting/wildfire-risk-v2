"""Where a run reads and writes, and the guard that stops it overwriting earlier results.

Folder names come from ``runs`` and ``ensemble`` in the config; a profile (config/profiles/)
points them at new folders. Added after the Milestone 13 design check (finding 7.3): the names
used to be written into the scripts, and several tables were saved without an existence check.
"""
from __future__ import annotations

import math
from pathlib import Path


def refuse_overwrite(folder: Path, names) -> None:
    """Stop before any work if one of ``names`` already exists in ``folder``."""
    found = [n for n in names if (Path(folder) / n).exists()]
    if found:
        raise FileExistsError(f"{folder} already has {found}. Results are never overwritten: "
                              "use a new run name in config/.")


def check_resume(parts: Path, names) -> None:
    """A resumed run rewrites its own tables, so it must be this run's (has saved parts) and must
    cover every climate model already finished; otherwise the tables would lose models."""
    done = {p.stem for p in Path(parts).glob("*.joblib")}
    if not done:
        raise FileNotFoundError(f"--resume: nothing to resume in {parts}")
    missing = sorted(done - set(names))
    if missing:
        raise ValueError(f"--resume must include the models already finished; missing {missing}")


def apply_added_models(config: dict) -> dict:
    """With ``climate.added_models`` in the config, append them to the model list. An empty list
    means the owner hasn't chosen yet, so stop."""
    c = config["climate"]
    if "added_models" not in c:
        return config
    if not c["added_models"]:
        raise ValueError(f"Profile {config.get('profile')}: climate.added_models is empty "
                         "(the owner chooses the models after screening)")
    have = {m["name"] for m in c["models"]}
    dup = have & {m["name"] for m in c["added_models"]}
    if dup:
        raise ValueError(f"climate.added_models repeats current models: {sorted(dup)}")
    c["models"] = [*c["models"], *c["added_models"]]
    return config


def models_to_run(config: dict) -> list[str]:
    """Models a run computes: only the added ones when there are any, else all."""
    return [m["name"] for m in config["climate"].get("added_models") or config["climate"]["models"]]


def check_models(found, config: dict, what: str) -> None:
    """Stop if any configured climate model is missing from what was read, or an extra one is there."""
    want, found = {m["name"] for m in config["climate"]["models"]}, set(found)
    if want != found:
        raise ValueError(f"{what}: missing {sorted(want - found)}, unexpected {sorted(found - want)}")


def min_models(rule, n: int) -> int:
    """Models that must show emergence, out of ``n``: a fixed number, or a share of ``n``."""
    if rule == "more_than_half":
        return n // 2 + 1
    if rule == "two_thirds":
        return math.ceil(2 * n / 3)
    return int(rule)
