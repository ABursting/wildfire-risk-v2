"""Tests for subregion assignment helpers (synthetic grids, no data files)."""

import numpy as np
import pandas as pd

from wildfire import subregions as sr


def test_frg_class_parsing():
    assert sr.frg_class("III-A") == "III"
    assert sr.frg_class("I-C") == "I"
    assert sr.frg_class("11") is None and sr.frg_class("-9999") is None


def test_block_majority_and_shares():
    fine = np.array([["a", "a", "b", "b"],
                     ["a", "", "b", "c"]], dtype=object)
    major, share = sr.block_majority(fine, 2, ignore="")
    assert major.tolist() == [["a", "b"]]
    assert np.allclose(share, [[0.75, 0.75]])
    shares = sr.block_shares(fine, 2, ["a", "b", "c"])
    assert np.allclose(shares[0, 1], [0, 0.75, 0.25])


def test_groups_label_by_subclass_and_merge_small_ones():
    rows = []
    def add(eco, n, **shares):
        for _ in range(n):
            rows.append({"in_region": True, "ecoregion_l3": eco, **{f"frgsub_{k}": v for k, v in shares.items()}})
    add("big pine", 30, **{"I-A": 0.9, "I-B": 0.1, "III-A": 0.0})
    add("upland", 20, **{"I-A": 0.2, "I-B": 0.8, "III-A": 0.0})
    add("tiny hardwood", 3, **{"I-A": 0.0, "I-B": 0.1, "III-A": 0.9})   # too small: merges
    add("tiny upland", 2, **{"I-A": 0.1, "I-B": 0.7, "III-A": 0.2})
    rows.append({"in_region": False, "ecoregion_l3": "", "frgsub_I-A": 0, "frgsub_I-B": 0, "frgsub_III-A": 0})
    out = sr.add_ecoregion_groups(pd.DataFrame(rows), min_group_cells=5)
    by_eco = out.groupby("ecoregion_l3")["subregion"].first().to_dict()
    assert by_eco["big pine"] == "I-A" and by_eco["upland"] == "I-B" and by_eco["tiny upland"] == "I-B"
    assert by_eco["tiny hardwood"] in ("I-A", "I-B")          # III has no other group: nearest class
    assert out.loc[~out["in_region"], "subregion"].iloc[0] == ""
    assert out["ecoregion_frg_own"].iloc[50] == "III-A"       # own label kept for reference
