"""Is a rebuilt fire model the same one that made the published results? (Milestone 13)

The fitted model file was never backed up, so it is rebuilt from the same data, settings, seed and
package versions, and accepted only if it reproduces the stored observed-weather risk files
(``milestone5b_v1/hindcast_Hall_*.nc``, made by the original). The rule and its limits were written
before any rebuild (docs/analysis/m13_model_selection.md, "Before screening"); the numbers are in
``config['identity_check']``.

Three outcomes per region:
- ``same``: enough cell-days match and the fire-season mean risk matches.
- ``near_miss``: only the cell-day limit is missed. The rules then require re-scoring a current
  climate model before the rebuild can be accepted.
- ``different``: stop; new climate models scored with it couldn't be mixed with the old six.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compare_risk(new: np.ndarray, old: np.ndarray, times: pd.DatetimeIndex, season_months, limits: dict) -> dict:
    """Compare two (days, cells) arrays of logit risk. ``new`` and ``old`` must be missing in the
    same places. Regional fire-season mean risk is averaged over all cell-days of season months."""
    new, old = np.asarray(new, "float64"), np.asarray(old, "float64")
    if new.shape != old.shape:
        raise ValueError(f"shapes differ: {new.shape} vs {old.shape}")
    both = np.isfinite(new) & np.isfinite(old)
    mismatch = int((np.isfinite(new) != np.isfinite(old)).sum())
    if not both.any():
        raise ValueError("no cell-days to compare")
    diff = np.abs(new[both] - old[both])
    # the stored files keep steps of 0.0005, so allow for floating-point error at the limit itself
    share = float((diff <= limits["logit_tolerance"] + 1e-6).mean())
    season = np.isin(pd.DatetimeIndex(times).month, season_months)[:, None] & both
    p = lambda x: 1 / (1 + np.exp(-x[season]))  # noqa: E731
    m_new, m_old = float(p(new).mean()), float(p(old).mean())
    rel = m_new / m_old - 1
    cells_ok = share >= limits["min_share_within"] and mismatch == 0
    mean_ok = abs(rel) <= limits["max_season_mean_diff"]
    outcome = "same" if cells_ok and mean_ok else "near_miss" if mean_ok and mismatch == 0 else "different"
    return {"cell_days": int(both.sum()), "missing_mismatch": mismatch, "share_within_tolerance": share,
            "max_abs_logit_diff": float(diff.max()), "median_abs_logit_diff": float(np.median(diff)),
            "season_mean_new": m_new, "season_mean_stored": m_old, "season_mean_rel_diff": rel,
            "outcome": outcome}


def overall(outcomes) -> str:
    """The worst outcome decides: the same fire model is needed in both versions."""
    order = ["same", "near_miss", "different"]
    return max(outcomes, key=order.index)


def check_bundle(config: dict, bundle: dict) -> pd.DataFrame:
    """Score observed weather with ``bundle`` and compare with the stored hindcasts. ``Hall_*``
    (the projection models) decide; ``H_*`` (the 1992-2014 fits) are reported alongside."""
    from wildfire import projections as pj
    from wildfire import strain as st

    models = {f"Hall_{v}": m for v, m in bundle["models"].items()}
    models.update({f"H_{v}": m for v, m in bundle["models_1992_2014"].items()})
    ctx = pj.observed_context(config)
    ctx["data"].columns.clear()
    t, obs = pj.obs_cells(config)
    cells = ctx["data"].cells
    scorer = pj.Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
    out = {k: np.full((len(t), len(cells)), pj.INT16_FILL, dtype="int16") for k in models}
    for chunk in np.array_split(np.arange(len(cells)), config["projections"]["cell_chunks"]):
        cols = scorer.features(t, {v: obs[v][:, chunk] for v in obs}, chunk)
        for k, r in scorer.risk(cols, chunk, models).items():
            out[k][:, chunk] = pj.encode_logit(r)
        del cols
    rows = []
    folder = config["paths"]["processed"] / config["runs"]["hindcast"]
    for k, q in out.items():
        ds = st.read_daily_risk(folder / f"hindcast_{k}.nc")
        if not (np.allclose(ds["lat"], cells["lat"]) and np.allclose(ds["lon"], cells["lon"])
                and pd.DatetimeIndex(ds["time"].values).equals(pd.DatetimeIndex(t))):
            raise ValueError(f"hindcast_{k}.nc is on different cells or days")
        new = np.where(q == pj.INT16_FILL, np.nan, q * pj.LOGIT_SCALE)
        rows.append({"region": config["region"]["name"], "file": f"hindcast_{k}.nc", "decides": k.startswith("Hall_"),
                     **compare_risk(new, ds["risk_logit"].to_numpy(), t, config["region"]["fire_season_months"],
                                    config["identity_check"])})
        ds.close()
    return pd.DataFrame(rows)
