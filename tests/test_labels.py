"""Tests for gridding fire records into cell-day labels (synthetic fires, no data files)."""

import numpy as np
import pandas as pd

from wildfire import labels


def test_cell_index_south_west_origin():
    region = {"lat": [32.5, 42.0], "lon": [-124.5, -114.0]}
    i, j = labels.cell_index(np.array([32.6, 41.99]), np.array([-124.4, -114.01]), region)
    assert i.tolist() == [0, 37] and j.tolist() == [0, 41]


def test_snap_moves_coastal_fire_to_nearest_land_cell_or_drops_it():
    mask = np.array([[False, True, True],
                     [False, False, True],
                     [False, False, False]])
    i = np.array([0, 1, 2, 0])
    j = np.array([0, 1, 0, 2])
    ni, nj, dropped = labels.snap_to_region(i, j, mask, max_cells=1)
    assert (ni[0], nj[0]) == (0, 1)          # neighbour to the east
    assert (ni[1], nj[1]) in [(0, 1), (1, 2)]
    assert dropped.tolist() == [False, False, True, False]   # (2,0) has no land within 1 cell
    assert (ni[3], nj[3]) == (0, 2)          # already inside: unchanged


def test_build_labels_counts_once_per_cell_day_and_marks_big(monkeypatch):
    fires = pd.DataFrame({
        "FIRE_YEAR": [2000] * 4, "date": pd.to_datetime(["2000-07-01"] * 3 + ["2000-07-02"]),
        "FIRE_SIZE": [150.0, 6000.0, 50.0, 120.0], "LATITUDE": [32.6, 32.61, 32.62, 32.6],
        "LONGITUDE": [-124.4, -124.41, -124.42, -124.4], "NWCG_GENERAL_CAUSE": ["Natural"] * 4,
    })
    monkeypatch.setattr(labels, "load_fires", lambda config: fires)
    config = {"region": {"lat": [32.5, 33.0], "lon": [-124.5, -124.0]},
              "labels": {"min_size_acres": 100, "size_stage_min_acres": 5000, "snap_max_cells": 1}}
    mask = np.ones((2, 2), dtype=bool)
    dates = pd.date_range("2000-07-01", "2000-07-03")
    arr, stats = labels.build_labels(config, mask, dates)
    assert arr["start"][:, 0, 0].tolist() == [1, 1, 0]       # two fires on day 1 count once
    assert arr["n_fires"][0, 0, 0] == 2                       # the 50-acre fire is excluded
    assert arr["big"][:, 0, 0].tolist() == [1, 0, 0]
    assert arr["max_acres"][0, 0, 0] == 6000
    assert stats["positive_cell_days"] == 2 and stats["fires_kept"] == 3
    arr2, _ = labels.build_labels(config, mask, dates, include_causes=["Human"])
    assert arr2["start"].sum() == 0
