"""Milestone 2 pipeline: subregions, gridMET features and the climate-model bias check.

Entry point: ``scripts/features.py --region <name>``. Steps:

1. ``write_cells``: one row per 0.25 deg cell (region mask, ecoregion, GACC, fire-regime
   subregion) -> ``data/published/<region>/cells.csv`` (small, committed).
2. ``build_gridmet_features``: observed-weather features 1991-2024 (the training inputs for
   Milestone 3), plus the ERC-percentile benchmark and, for California, the offshore-wind
   diagnostic -> ``data/processed/<region>/features_gridmet_v<N>.nc`` (not committed).
3. ``bias_check``: for each climate model, compare its 1991-2014 weather and features with
   gridMET, before and after quantile delta mapping. **Split-sample:** QDM is fitted on odd
   years and scored on even years, so the "after" numbers aren't graded on the data the
   mapping was fitted to.
4. ``trend_check``: QDM must keep each model's projected change. Compare the 2071-2100 minus
   1991-2014 change in each variable before and after adjustment.
"""

from __future__ import annotations

import glob
import logging

import numpy as np
import pandas as pd
import xarray as xr

from wildfire import bias, clean
from wildfire import features as ft
from wildfire import subregions as sr
from wildfire.config import REPO_ROOT

log = logging.getLogger(__name__)
BASE_VARS = ["tmax", "pr", "vpd", "wind"]
# features compared in the bias check (all derived from the four base variables)
FEAT_VARS = ["vpd_mean_30d", "dry_streak", "pr_antecedent", "wind_p95_30d", "pr_sum_30d", "tmax_mean_7d"]


def published_dir(config: dict):
    d = REPO_ROOT / config["storage"]["published_dir"] / config["region"]["name"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def versioned_path(folder, stem: str, suffix: str):
    """Next free ``<stem>_v<N><suffix>``: outputs are never overwritten silently."""
    folder.mkdir(parents=True, exist_ok=True)
    n = 1
    while (folder / f"{stem}_v{n}{suffix}").exists():
        n += 1
    return folder / f"{stem}_v{n}{suffix}"


# ------------------------------------------------------------------------- 1. cells
def write_cells(config: dict) -> pd.DataFrame:
    cells = sr.assign_cells(config)
    out = published_dir(config) / "cells.csv"
    cells.to_csv(out, index=False)
    log.info("Cells: %d total, %d in region -> %s", len(cells), int(cells["in_region"].sum()), out)
    return cells


def region_mask(config: dict) -> np.ndarray:
    """(lat, lon) boolean mask of cells inside the region (from cells.csv)."""
    cells = pd.read_csv(published_dir(config) / "cells.csv")
    lat = np.sort(cells["lat"].unique())
    lon = np.sort(cells["lon"].unique())
    m = cells.pivot(index="lat", columns="lon", values="in_region").reindex(index=lat, columns=lon)
    return m.to_numpy(dtype=bool)


# --------------------------------------------------------------- 2. gridMET features
def load_gridmet(config: dict, var: str, years=None) -> xr.DataArray:
    lo, hi = years or config["reference"]["years"]
    files = [config["paths"]["raw"] / "gridmet" / f"gridmet_{var}_{y}_0p25.nc" for y in range(lo, hi + 1)]
    parts = []
    for f in files:
        with xr.open_dataset(f) as ds:
            parts.append(ds[var].load())
    da = xr.concat(parts, dim="time")
    return da.assign_coords(time=da.indexes["time"].normalize())


def gridmet_base(config: dict, years=None) -> xr.Dataset:
    ds = xr.Dataset({v: load_gridmet(config, v, years) for v in ["tmmx", "pr", "vpd", "vs"]})
    return ft.gridmet_base(ds)


def build_gridmet_features(config: dict) -> tuple[xr.Dataset, object]:
    base = gridmet_base(config)
    feats = ft.compute_features(base, config)
    # ERC percentile benchmark, relative to each cell's own training-period climate
    erc = load_gridmet(config, "erc")
    t0, t1 = config["periods"]["train"]
    yrs = erc["time"].dt.year.values
    ref = erc.values[(yrs >= t0) & (yrs <= t1)]
    feats["erc"] = erc.astype("float32")
    feats["erc"].attrs = {"units": "1 (NFDRS index, fuel model G)"}
    feats["erc_pct"] = (("time", "lat", "lon"), ft.percentile_of_reference(erc.values, ref))
    feats["erc_pct"].attrs = {"units": "percent", "long_name": f"ERC percentile vs the cell's {t0}-{t1} climate"}
    if config["features"].get("offshore_wind") == "diagnostic":
        th = load_gridmet(config, "th")
        feats["offshore_wind"] = (("time", "lat", "lon"), ft.offshore_wind_indicator(base["wind"].values, th.values))
        feats["offshore_wind"].attrs = {"units": "1", "long_name": "NE-E wind >= 4 m/s (diagnostic only)"}
    mask = region_mask(config)
    feats = feats.where(xr.DataArray(mask, dims=("lat", "lon")))
    feats.attrs = {"region": config["region"]["name"], "source": "gridMET on the NEX-GDDP 0.25 deg grid",
                   "cells_outside_region": "NaN (see data/published/<region>/cells.csv)"}
    out = versioned_path(config["paths"]["processed"], "features_gridmet", ".nc")
    enc = {v: {"zlib": True, "complevel": 4, "dtype": "float32"} for v in feats.data_vars}
    feats.to_netcdf(out, encoding=enc)
    log.info("gridMET features -> %s", out)
    return feats, out


def audit_dataset(ds: xr.Dataset, label: str) -> pd.DataFrame:
    rows = []
    for v in ds.data_vars:
        x = ds[v].values
        finite = x[np.isfinite(x)]
        t = ds.indexes["time"]
        rows.append({"dataset": label, "variable": v, "shape": str(x.shape),
                     "time_start": str(t[0])[:10], "time_end": str(t[-1])[:10],
                     "units": ds[v].attrs.get("units", ""),
                     "nan_pct": round(100 * (1 - finite.size / x.size), 2),
                     "min": float(finite.min()) if finite.size else None,
                     "median": float(np.median(finite)) if finite.size else None,
                     "max": float(finite.max()) if finite.size else None})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ 3. bias check
def nex_base(config: dict, model: str, scenario: str, years=None) -> tuple[xr.Dataset, dict]:
    """Cleaned NEX variables -> base variables (tmax degC, pr mm/day, vpd kPa, wind m/s)."""
    counts = {}
    raw = {}
    for var in ["tasmax", "tasmin", "hurs", "pr", "sfcWind"]:
        raw[var], c = clean.load_nex(config, model, scenario, var, years)
        counts.update({f"{var}_{k}": v for k, v in c.items()})
    tmax_c = raw["tasmax"] - ft.KELVIN
    tmin_c = raw["tasmin"] - ft.KELVIN
    vpd = ft.vpd_from_tmax_tmin_rh(tmax_c, tmin_c, raw["hurs"])
    base = xr.Dataset({"tmax": tmax_c, "pr": raw["pr"], "vpd": vpd, "wind": raw["sfcWind"]})
    for v, u in ft.BASE_UNITS.items():
        base[v].attrs = {"units": u}
    return base, counts


def _sel_years(da, parity: int):
    return da.isel(time=(da["time"].dt.year.values % 2 == parity))


def _masked(x: np.ndarray, mask: np.ndarray) -> np.ndarray:
    return np.where(mask[None], x, np.nan)


def bias_check(config: dict, models: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (variable biases, extreme-cell-count comparison), one row per model x item."""
    mask = region_mask(config)
    h0, h1 = config["periods"]["bias_adjust_overlap"]
    obs = gridmet_base(config, (h0, h1))
    obs_feats = ft.compute_features(obs, config, only=FEAT_VARS)
    obs_even = {v: _sel_years(obs[v], 0) for v in BASE_VARS}
    # extreme threshold per cell: gridMET 95th percentile of 30-day mean VPD (even years)
    vpd30_obs = _masked(_sel_years(obs_feats["vpd_mean_30d"], 0).values, mask)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            thr = np.nanquantile(vpd30_obs, 0.95, axis=0)
    obs_counts = bias.extreme_cell_counts(vpd30_obs, thr)

    rows, count_rows = [], []
    feat_vars = FEAT_VARS
    # Noise floor: how different gridMET's own odd years are from its even years. A model bias
    # smaller than this can't be distinguished from year-to-year variability (e.g. California
    # rain: odd years 1991-2013 average 13 % less than even years).
    for v in BASE_VARS:
        b = bias.distribution_bias(_masked(_sel_years(obs[v], 1).values, mask), _masked(obs_even[v].values, mask))
        rows.append({"model": "gridMET odd vs even years", "item": v, "kind": "variable",
                     "version": "noise_floor", "units": ft.BASE_UNITS[v], **b})
    for fv in feat_vars:
        b = bias.distribution_bias(_masked(_sel_years(obs_feats[fv], 1).values, mask),
                                   _masked(_sel_years(obs_feats[fv], 0).values, mask))
        rows.append({"model": "gridMET odd vs even years", "item": fv, "kind": "feature",
                     "version": "noise_floor", "units": obs_feats[fv].attrs.get("units", ""), **b})
    for m in models or [x["name"] for x in config["climate"]["models"]]:
        base, cleaned = nex_base(config, m, "historical", (h0, h1))
        adjusted = {}
        for v in BASE_VARS:
            ref = bias.fit_reference(_sel_years(obs[v], 1), _sel_years(base[v], 1), v)
            adjusted[v] = bias.adjust(base[v], ref)          # whole 1991-2014 series
            for label, data in [("raw", base[v]), ("qdm", adjusted[v])]:
                b = bias.distribution_bias(_masked(_sel_years(data, 0).values, mask),
                                           _masked(obs_even[v].values, mask))
                rows.append({"model": m, "item": v, "kind": "variable", "version": label,
                             "units": ft.BASE_UNITS[v], **b})
        adj_ds = xr.Dataset(adjusted)
        for label, ds in [("raw", base), ("qdm", adj_ds)]:
            f = ft.compute_features(ds, config, only=FEAT_VARS)
            for fv in feat_vars:
                b = bias.distribution_bias(_masked(_sel_years(f[fv], 0).values, mask),
                                           _masked(_sel_years(obs_feats[fv], 0).values, mask))
                rows.append({"model": m, "item": fv, "kind": "feature", "version": label,
                             "units": f[fv].attrs.get("units", ""), **b})
            c = bias.extreme_cell_counts(_masked(_sel_years(f["vpd_mean_30d"], 0).values, mask), thr)
            count_rows.append({"model": m, "version": label, "mean_cells": float(np.mean(c)),
                               "p90_cells": float(np.percentile(c, 90)), "p99_cells": float(np.percentile(c, 99)),
                               "share_days_any": float(np.mean(c > 0))})
        del base, adjusted, adj_ds, f
        log.info("Bias check %s done (cleaning: %s)", m,
                 {k: v for k, v in cleaned.items() if not k.endswith("values") and v})
    count_rows.append({"model": "gridMET", "version": "obs", "mean_cells": float(np.mean(obs_counts)),
                       "p90_cells": float(np.percentile(obs_counts, 90)),
                       "p99_cells": float(np.percentile(obs_counts, 99)),
                       "share_days_any": float(np.mean(obs_counts > 0))})
    return pd.DataFrame(rows), pd.DataFrame(count_rows)


# ----------------------------------------------------------------- 4. trend check
def trend_check(config: dict, models: list[str] | None = None,
                scenarios=("ssp245", "ssp585"), late=(2071, 2100)) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Change (late century minus 1991-2014) in each variable's regional mean, raw vs QDM.

    Additive change for tmax (degC), relative change (%) for pr, vpd and wind. QDM is fitted
    on all of 1991-2014 here (the production setting). Also returns the cleaning counts.
    """
    mask = region_mask(config)
    h0, h1 = config["periods"]["bias_adjust_overlap"]
    obs = gridmet_base(config, (h0, h1))
    rows, clean_rows = [], []

    def regional_mean(x):
        return float(np.nanmean(np.nanmean(_masked(x.values, mask), axis=0)))

    for m in models or [x["name"] for x in config["climate"]["models"]]:
        hist, c_hist = nex_base(config, m, "historical", (h0, h1))
        clean_rows.append({"model": m, "scenario": "historical", **c_hist})
        refs = {v: bias.fit_reference(obs[v], hist[v], v) for v in BASE_VARS}
        hist_adj = {v: bias.adjust(hist[v], refs[v]) for v in BASE_VARS}
        for s in scenarios:
            fut, c_fut = nex_base(config, m, s, late)
            clean_rows.append({"model": m, "scenario": f"{s} {late[0]}-{late[1]}", **c_fut})
            for v in BASE_VARS:
                fut_adj = bias.adjust(fut[v], refs[v])
                for label, h, f in [("raw", hist[v], fut[v]), ("qdm", hist_adj[v], fut_adj)]:
                    mh, mf = regional_mean(h), regional_mean(f)
                    change = mf - mh if v == "tmax" else 100 * (mf / mh - 1)
                    rows.append({"model": m, "scenario": s, "variable": v, "version": label,
                                 "hist_mean": mh, "late_mean": mf,
                                 "change": change, "change_units": "degC" if v == "tmax" else "%"})
        log.info("Trend check %s done", m)
    return pd.DataFrame(rows), pd.DataFrame(clean_rows)
