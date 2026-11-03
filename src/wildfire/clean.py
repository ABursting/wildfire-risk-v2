"""Milestone 2: read NEX-GDDP-CMIP6 files and remove the unphysical values found in Milestone 1.

The Milestone 1 audit (``data/published/<region>/audit/milestone1_nex_qc_flags.csv``) found a
small number of impossible values in NASA's bias-corrected files. They come from the source,
not from our download. The owner deferred the cleaning rules to the agent (2026-11-03):

=====================================  ==========================================  ==========
Problem                                 Rule                                         Share
=====================================  ==========================================  ==========
``hurs`` slightly above 100 %           clip to 100 %                                ~0.01 %
``pr`` above the cell's cap (*)        set to missing (NaN)                         ~1e-7
one-day temperature spike > 25 K        set to missing (NaN)                         ~1e-6
``tasmax`` above the 56.7 C record      **kept**, but counted as "extrapolation"     ~5e-7
FGOALS-g3 ``tasmin`` has no units       set ``units = "K"`` (values are 212-322)     all files
=====================================  ==========================================  ==========

(*) cap = max(300 mm/day, 2 x that cell's highest observed gridMET day, 1991-2024).

Why the hot tail is kept: those values are multi-day, late-century, high-emission heat waves
that the bias-correction method stretched past the observed record. They are not glitches,
and editing them would hide a real limitation. They are flagged so later milestones can mark
where the model is extrapolating.

Every function returns the cleaned array plus a dict of counts, so each run can be audited.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import xarray as xr

SECONDS_PER_DAY = 86_400.0
PR_MIN_CAP_MM_DAY = 300.0      # floor of the per-cell rain cap
PR_CAP_FACTOR = 2.0            # cap = max(300 mm, 2 x the cell's own observed gridMET record)
TEMP_SPIKE_K = 25.0            # one-day jump out and back
TASMAX_RECORD_K = 273.15 + 56.7
HURS_MAX = 100.0

CANONICAL_UNITS = {"tasmax": "K", "tasmin": "K", "hurs": "%", "pr": "mm/day", "sfcWind": "m s-1"}


def clip_hurs(x: np.ndarray) -> tuple[np.ndarray, dict]:
    """Relative humidity above 100 % is impossible; v2.0 caps at 105 %, we clip to 100 %."""
    n = int(np.nansum(x > HURS_MAX))
    return np.minimum(x, HURS_MAX, where=np.isfinite(x), out=x.copy()), {"hurs_clipped": n}


def pr_cap_from_record(record_mm: np.ndarray) -> np.ndarray:
    """Per-cell rain cap: twice the cell's observed daily record, but never below 300 mm.

    A single 300 mm cap (the first version of this rule) would delete real hurricane rain:
    observed gridMET has 76 Southeast cell-days above 300 mm (up to 569 mm). Found by the
    independent review, 2026-11-03. Cells with no observed record get 2 x the region's record.
    """
    record_mm = np.asarray(record_mm, dtype="float64")
    fallback = PR_CAP_FACTOR * np.nanmax(record_mm) if np.isfinite(record_mm).any() else np.inf
    cap = np.where(np.isfinite(record_mm), PR_CAP_FACTOR * record_mm, fallback)
    return np.maximum(cap, PR_MIN_CAP_MM_DAY)


def mask_pr(x_mm: np.ndarray, cap_mm=PR_MIN_CAP_MM_DAY) -> tuple[np.ndarray, dict]:
    """Daily rain above ``cap_mm`` (a number, or a (lat, lon) array of per-cell caps that
    broadcasts over time) is treated as missing. See ``pr_cap_from_record``."""
    bad = x_mm > np.asarray(cap_mm)
    out = x_mm.copy()
    out[bad] = np.nan
    return out, {"pr_masked": int(bad.sum())}


def temp_spikes(x: np.ndarray, threshold: float = TEMP_SPIKE_K) -> np.ndarray:
    """Boolean mask of one-day spikes: a day differs from BOTH neighbours by > threshold,
    in the same direction (up then down, or down then up). Axis 0 is time."""
    mask = np.zeros(x.shape, dtype=bool)
    if x.shape[0] < 3:
        return mask
    d_prev = x[1:-1] - x[:-2]
    d_next = x[1:-1] - x[2:]
    with np.errstate(invalid="ignore"):
        mask[1:-1] = (np.abs(d_prev) > threshold) & (np.abs(d_next) > threshold) & (
            np.sign(d_prev) == np.sign(d_next))
    return mask


def mask_temp_spikes(x: np.ndarray) -> tuple[np.ndarray, dict]:
    bad = temp_spikes(x)
    out = x.copy()
    out[bad] = np.nan
    return out, {"temp_spikes_masked": int(bad.sum())}


def count_record_heat(x_k: np.ndarray) -> dict:
    return {"tasmax_above_record_kept": int(np.nansum(x_k > TASMAX_RECORD_K))}


def clean_array(var: str, x: np.ndarray, pr_cap=PR_MIN_CAP_MM_DAY) -> tuple[np.ndarray, dict]:
    """Apply the rule for ``var`` to a (time, lat, lon) array already in canonical units."""
    if var == "hurs":
        return clip_hurs(x)
    if var == "pr":
        return mask_pr(x, pr_cap)
    if var in ("tasmax", "tasmin"):
        out, counts = mask_temp_spikes(x)
        if var == "tasmax":
            counts.update(count_record_heat(out))
        return out, counts
    return x, {}


def to_canonical_units(var: str, da: xr.DataArray) -> xr.DataArray:
    """Convert precipitation to mm/day and set missing units (FGOALS-g3 tasmin)."""
    units = da.attrs.get("units", "")
    if var == "pr" and units in ("kg m-2 s-1", "kg/m2/s", "kg m-2 s-1 "):
        da = da * SECONDS_PER_DAY
    elif var == "pr" and units not in ("mm/day", "mm"):
        raise ValueError(f"Unexpected pr units {units!r}")
    if var in ("tasmax", "tasmin") and not units:
        vmin, vmax = float(da.min()), float(da.max())
        if not (150 < vmin and vmax < 350):
            raise ValueError(f"{var} has no units and values {vmin}-{vmax} don't look like kelvin")
    da.attrs = {"units": CANONICAL_UNITS[var]}
    return da


def normalize_time(da: xr.DataArray) -> xr.DataArray:
    """Daily values keyed by calendar date (drops the 12:00 time of day, keeps cftime calendars)."""
    t = da.indexes["time"]
    if isinstance(t, pd.DatetimeIndex):
        return da.assign_coords(time=t.normalize())
    # cftime (e.g. FGOALS-g3 noleap): keep the calendar, set hour to 0
    return da.assign_coords(time=[type(d)(d.year, d.month, d.day) for d in t])


def nex_files(config: dict, model: str, scenario: str, var: str) -> list:
    folder = config["paths"]["raw"] / "nex_gddp" / model / scenario / var
    return sorted(folder.glob("*.nc"))


def load_nex(config: dict, model: str, scenario: str, var: str,
             years: tuple[int, int] | None = None, pr_cap=PR_MIN_CAP_MM_DAY) -> tuple[xr.DataArray, dict]:
    """Load one model/scenario/variable for a region, cleaned, in canonical units.

    ``pr_cap``: per-cell rain cap (see ``pr_cap_from_record``); pass the region's caps."""
    files = nex_files(config, model, scenario, var)
    if years:
        files = [f for f in files if years[0] <= int(f.stem.split("_")[-2]) <= years[1]]
    if not files:
        raise FileNotFoundError(f"No NEX files for {model}/{scenario}/{var}")
    parts = []
    for f in files:
        with xr.open_dataset(f, use_cftime=None) as ds:
            parts.append(normalize_time(ds[var].load()))
    da = to_canonical_units(var, xr.concat(parts, dim="time"))
    values, counts = clean_array(var, da.values.astype("float32"), pr_cap)
    out = da.copy(data=values)
    out.name = var
    counts["values"] = int(np.isfinite(values).sum())
    return out, counts
