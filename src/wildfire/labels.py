"""Milestone 3: turn FPA-FOD fire records into cell-day labels on the 0.25 deg grid.

A *label* says, for each grid cell and day, whether a fire of interest was discovered there.

Primary label (``start``): a fire that grew to >= ``labels.min_size_acres`` (100 acres) was
discovered in the cell that day. Several fires on one cell-day count once.

Size stage (owner decision B, 2026-11-03): for each positive cell-day, ``big`` = 1 if any of
those fires grew to >= ``labels.size_stage_min_acres`` (5,000 acres). The second-stage model
predicts P(big | start). Why: California's >= 100-acre starts fell over 1992-2024 while burned
area tripled, so the climate signal is in fire size, not in the number of starts.

Fires are placed by their discovery point. A fire in a cell that is mostly outside the region
(e.g. a coastal cell that is mostly ocean) is moved to the nearest in-region cell within
``labels.snap_max_cells`` cells; otherwise it is dropped and counted.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from wildfire.download import GRID_RES

log = logging.getLogger(__name__)


def load_fires(config: dict) -> pd.DataFrame:
    name = config["region"]["name"]
    df = pd.read_parquet(config["paths"]["raw"] / "fpa_fod" / f"fpa_fod_ed7_{name}.parquet")
    lo, hi = config["labels"]["years"]
    df = df[(df["FIRE_YEAR"] >= lo) & (df["FIRE_YEAR"] <= hi)].copy()
    df["date"] = pd.to_datetime(df["DISCOVERY_DATE"]).dt.floor("D")
    return df


def cell_index(lat: np.ndarray, lon: np.ndarray, region: dict) -> tuple[np.ndarray, np.ndarray]:
    """Row and column of the 0.25 deg cell containing each point (row 0 = southernmost)."""
    i = np.floor((np.asarray(lat) - region["lat"][0]) / GRID_RES).astype(int)
    j = np.floor((np.asarray(lon) - region["lon"][0]) / GRID_RES).astype(int)
    return i, j


def snap_to_region(i: np.ndarray, j: np.ndarray, mask: np.ndarray, max_cells: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Move points in out-of-region cells to the nearest in-region cell within ``max_cells``
    (Chebyshev distance; ties go to the smallest Euclidean distance). Returns new (i, j) and a
    boolean array of points that couldn't be placed."""
    n_rows, n_cols = mask.shape
    i, j = i.copy(), j.copy()
    dropped = np.zeros(i.size, dtype=bool)
    for k in range(i.size):
        inside_grid = 0 <= i[k] < n_rows and 0 <= j[k] < n_cols
        if inside_grid and mask[i[k], j[k]]:
            continue
        best, best_d = None, np.inf
        for di in range(-max_cells, max_cells + 1):
            for dj in range(-max_cells, max_cells + 1):
                a, b = i[k] + di, j[k] + dj
                if 0 <= a < n_rows and 0 <= b < n_cols and mask[a, b]:
                    d = di * di + dj * dj
                    if d < best_d:
                        best, best_d = (a, b), d
        if best is None:
            dropped[k] = True
        else:
            i[k], j[k] = best
    return i, j, dropped


def build_labels(config: dict, mask: np.ndarray, dates: pd.DatetimeIndex,
                 exclude_causes=(), include_causes=None, min_size=None) -> tuple[dict, dict]:
    """Daily label grids for one label variant.

    Returns (arrays, stats). Arrays are (time, lat, lon) uint8/float32 on ``dates``:
    ``start`` (>= min_size), ``big`` (>= size_stage_min_acres, 0 elsewhere), ``n_fires`` and
    ``max_acres`` (NaN where no qualifying fire). Stats count fires kept, snapped and dropped.
    """
    lab = config["labels"]
    min_size = lab["min_size_acres"] if min_size is None else min_size
    big_size = lab["size_stage_min_acres"]
    fires = load_fires(config)
    if include_causes:
        fires = fires[fires["NWCG_GENERAL_CAUSE"].isin(include_causes)]
    if exclude_causes:
        fires = fires[~fires["NWCG_GENERAL_CAUSE"].isin(exclude_causes)]
    fires = fires[fires["FIRE_SIZE"] >= min_size]
    fires = fires[(fires["date"] >= dates[0]) & (fires["date"] <= dates[-1])]
    i, j = cell_index(fires["LATITUDE"].to_numpy(), fires["LONGITUDE"].to_numpy(), config["region"])
    was_inside = np.array([0 <= a < mask.shape[0] and 0 <= b < mask.shape[1] and mask[a, b]
                           for a, b in zip(i, j)], dtype=bool)
    i, j, dropped = snap_to_region(i, j, mask, lab["snap_max_cells"])
    keep = ~dropped
    t = dates.get_indexer(fires["date"])
    t, i, j = t[keep], i[keep], j[keep]
    size = fires["FIRE_SIZE"].to_numpy()[keep]

    shape = (dates.size,) + mask.shape
    n_fires = np.zeros(shape, dtype="int16")
    max_acres = np.full(shape, np.nan, dtype="float32")
    np.add.at(n_fires, (t, i, j), 1)
    order = np.argsort(size)                      # later (larger) writes win -> max per cell-day
    max_acres[t[order], i[order], j[order]] = size[order]
    start = (n_fires > 0).astype("uint8")
    big = np.nan_to_num(max_acres >= big_size).astype("uint8")
    stats = {"fires": int(len(fires)), "fires_kept": int(keep.sum()),
             "fires_snapped": int((~was_inside & keep).sum()), "fires_dropped": int(dropped.sum()),
             "positive_cell_days": int(start.sum()), "big_cell_days": int(big.sum()),
             "min_size_acres": min_size, "big_size_acres": big_size}
    return {"start": start, "big": big, "n_fires": n_fires, "max_acres": max_acres}, stats


def period_of(dates: pd.DatetimeIndex, periods: dict) -> np.ndarray:
    """'train' / 'validate' / 'test' / '' for each date, from config periods."""
    out = np.full(dates.size, "", dtype=object)
    for name in ("train", "validate", "test"):
        lo, hi = periods[name]
        out[(dates.year >= lo) & (dates.year <= hi)] = name
    return out


def label_summary(arrays: dict, dates: pd.DatetimeIndex, mask: np.ndarray, config: dict) -> pd.DataFrame:
    """Positive rate per period: the base rate every metric must be read against."""
    per = period_of(dates, config["periods"])
    n_cells = int(mask.sum())
    rows = []
    for name in ("train", "validate", "test"):
        sel = per == name
        start = arrays["start"][sel][:, mask]
        big = arrays["big"][sel][:, mask]
        n = start.size
        rows.append({"period": name, "years": f"{dates[sel][0].year}-{dates[sel][-1].year}",
                     "cell_days": n, "cells": n_cells,
                     "start_positives": int(start.sum()), "start_rate": start.sum() / n,
                     "starts_per_year": start.sum() / (sel.sum() / 365.25),
                     "big_positives": int(big.sum()),
                     "big_share_of_starts": big.sum() / max(start.sum(), 1)})
    return pd.DataFrame(rows)
