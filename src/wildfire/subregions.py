"""Milestone 2: assign every 0.25 deg grid cell to a region mask, ecoregion, GACC and
fire-regime group.

How a cell is assigned
----------------------
All layers are rasterized onto the same ~1 km (0.01 deg) grid as the LANDFIRE sample, so each
0.25 deg cell holds 25 x 25 = 625 sample points. A cell takes the value covering most of its
points (majority area). This is simpler and more transparent than polygon overlay, and at
625 points per cell the error is small.

Fire-regime groups (owner chose Option A, 2026-11-03)
-----------------------------------------------------
LANDFIRE Fire Regime Groups describe the *historical* fire regime each vegetation type would
have under natural conditions:

=====  ===========================  ============================
FRG    fire return interval          severity
=====  ===========================  ============================
I      0-35 years                    low / mixed
II     0-35 years                    replacement
III    35-200 years                  low / mixed
IV     35-200 years                  replacement
V      > 200 years                   any
=====  ===========================  ============================

(The LF16_FRG.csv ``FRG_DESC`` text for II and IV repeats the low/mixed wording; the class
definitions above are LANDFIRE's standard ones, and the Roman numeral is what we use.)

Each EPA Level III ecoregion inside the region is labelled by the FRG *subclass* (A/B/C =
shorter/longer return interval within the class) covering most of its burnable area;
ecoregions with the same label form one subregion. Subregions smaller than
``min_group_cells`` merge into the largest subregion of the same class, else the nearest class.

Limitation: FRG is the *pre-settlement* regime. It doesn't capture today's human ignitions
or the Southeast's prescribed burning. It is used to *report* results and to count
simultaneous extremes by area (strain index), never as a model input, so it can't leak the
FPA-FOD fire labels into the model.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from wildfire.download import GRID_RES, landfire_paths, region_grid

FRG_CLASSES = ["I", "II", "III", "IV", "V"]
FRG_DESCRIPTION = {
    "I": "frequent fire (0-35 yr), low/mixed severity",
    "II": "frequent fire (0-35 yr), stand-replacing",
    "III": "35-200 yr, low/mixed severity",
    "IV": "35-200 yr, stand-replacing",
    "V": "rare fire (> 200 yr)",
}
MERGE_ORDER = {"I": ["II", "III"], "II": ["I", "IV"], "III": ["IV", "I"], "IV": ["III", "II"],
               "V": ["IV", "III"]}


def frg_class(code) -> str | None:
    """'III-A' -> 'III'; non-burnable or unmapped -> None."""
    s = str(code)
    head = s.split("-")[0]
    return head if head in FRG_CLASSES else None


def block_majority(fine: np.ndarray, block: int, ignore=None) -> tuple[np.ndarray, np.ndarray]:
    """Most common value in each ``block`` x ``block`` tile and its share of the tile.

    ``fine`` is (rows, cols) with rows and cols multiples of ``block``. Values equal to
    ``ignore`` don't count toward the majority (but do count in the denominator of the share).
    """
    rows, cols = fine.shape[0] // block, fine.shape[1] // block
    tiles = fine[:rows * block, :cols * block].reshape(rows, block, cols, block).swapaxes(1, 2)
    tiles = tiles.reshape(rows, cols, block * block)
    major = np.empty((rows, cols), dtype=fine.dtype)
    share = np.zeros((rows, cols))
    for i in range(rows):
        for j in range(cols):
            t = tiles[i, j]
            if ignore is not None:
                t = t[t != ignore]
            if t.size == 0:
                major[i, j] = ignore if ignore is not None else fine.dtype.type(0)
                continue
            vals, counts = np.unique(t, return_counts=True)
            k = counts.argmax()
            major[i, j], share[i, j] = vals[k], counts[k] / (block * block)
    return major, share


def block_shares(fine: np.ndarray, block: int, classes: list) -> np.ndarray:
    """Share of each class in each tile: (rows, cols, n_classes)."""
    rows, cols = fine.shape[0] // block, fine.shape[1] // block
    tiles = fine[:rows * block, :cols * block].reshape(rows, block, cols, block).swapaxes(1, 2)
    tiles = tiles.reshape(rows, cols, block * block)
    return np.stack([(tiles == c).mean(axis=2) for c in classes], axis=-1)


def _fine_grid(region: dict, step: float):
    width = int(round((region["lon"][1] - region["lon"][0]) / step))
    height = int(round((region["lat"][1] - region["lat"][0]) / step))
    from rasterio.transform import from_origin
    transform = from_origin(region["lon"][0], region["lat"][1], step, step)
    return (height, width), transform


def rasterize_layer(gdf, column: str, region: dict, step: float, fill="") -> np.ndarray:
    """Rasterize a polygon layer's ``column`` (strings ok) onto the fine grid, north-up."""
    from rasterio.features import rasterize

    shape, transform = _fine_grid(region, step)
    values = sorted(gdf[column].astype(str).unique())
    lookup = {v: i + 1 for i, v in enumerate(values)}
    shapes = ((geom, lookup[str(v)]) for geom, v in zip(gdf.geometry, gdf[column]) if geom is not None)
    codes = rasterize(shapes, out_shape=shape, transform=transform, fill=0, dtype="int32")
    names = np.array([fill] + values, dtype=object)
    return names[codes]


def frg_fine(config: dict) -> tuple[np.ndarray, np.ndarray]:
    """LANDFIRE sample mapped from BpS code to FRG class and subclass ('' = not burnable)."""
    import rasterio

    tif, csv = landfire_paths(config)
    lut = pd.read_csv(csv)
    code_to_class = {int(v): (frg_class(c) or "") for v, c in zip(lut["VALUE"], lut["FRG_NEW"])}
    with rasterio.open(tif) as r:
        codes = r.read(1)
    code_to_sub = {int(v): (str(c) if frg_class(c) else "") for v, c in zip(lut["VALUE"], lut["FRG_NEW"])}
    classes = np.vectorize(lambda v: code_to_class.get(int(v), ""), otypes=[object])(codes)
    subclasses = np.vectorize(lambda v: code_to_sub.get(int(v), ""), otypes=[object])(codes)
    return classes, subclasses


def assign_cells(config: dict) -> pd.DataFrame:
    """One row per 0.25 deg cell: lat, lon, in_region, ecoregion, GACC, FRG shares/dominant."""
    import geopandas as gpd

    region, fr = config["region"], config["fire_regime"]
    step = fr["sample_deg"]
    block = int(round(GRID_RES / step))
    bdir = config["paths"]["raw"] / "boundaries"
    states = gpd.read_file(bdir / "states.gpkg")
    if region.get("states"):
        states = states[states["STUSPS"].isin(region["states"])]
    eco = gpd.read_file(bdir / "ecoregions.gpkg")
    gacc = gpd.read_file(bdir / "gacc.gpkg")

    in_state = rasterize_layer(states.assign(inside="1"), "inside", region, step) == "1"
    eco_fine = rasterize_layer(eco.assign(eco=eco["US_L3CODE"].astype(str) + " " + eco["US_L3NAME"]),
                               "eco", region, step)
    gacc_fine = rasterize_layer(gacc, "GACCAbbreviation", region, step)
    frg, frg_sub = frg_fine(config)
    if frg.shape != in_state.shape:
        raise ValueError(f"LANDFIRE sample {frg.shape} doesn't match the region grid {in_state.shape}")

    # north-up fine grid -> flip rows so row 0 is the southernmost cell, like region_grid()
    region_frac = np.flipud(block_shares(in_state.astype(int), block, [1])[..., 0])
    eco_major, _ = (np.flipud(a) for a in block_majority(np.where(in_state, eco_fine, ""), block, ignore=""))
    gacc_major, _ = (np.flipud(a) for a in block_majority(np.where(in_state, gacc_fine, ""), block, ignore=""))
    shares = np.flipud(block_shares(np.where(in_state, frg, ""), block, FRG_CLASSES))
    subs = sorted(set(np.unique(frg_sub)) - {""})
    sub_shares = np.flipud(block_shares(np.where(in_state, frg_sub, ""), block, subs))
    burnable = shares.sum(axis=-1)

    lat, lon = region_grid(region)
    if shares.shape[:2] != (lat.size, lon.size):
        raise ValueError("cell grid mismatch")
    rows = []
    for i, la in enumerate(lat):
        for j, lo in enumerate(lon):
            s = shares[i, j]
            dom = FRG_CLASSES[int(s.argmax())] if burnable[i, j] > 0 else ""
            rows.append({
                "lat": la, "lon": lo,
                "region_fraction": round(float(region_frac[i, j]), 3),
                "in_region": bool(region_frac[i, j] >= fr["min_region_fraction"]),
                "ecoregion_l3": eco_major[i, j] or "",
                "gacc": gacc_major[i, j] or "",
                "frg_dominant": dom,
                "burnable_fraction": round(float(burnable[i, j]), 3),
                **{f"frg_{c}_share": round(float(s[k]), 3) for k, c in enumerate(FRG_CLASSES)},
                **{f"frgsub_{c}": round(float(sub_shares[i, j, k]), 3) for k, c in enumerate(subs)},
            })
    cells = pd.DataFrame(rows)
    return add_ecoregion_groups(cells, fr["min_group_cells"])


SUBCLASS_INTERVAL = {"A": None, "B": None, "C": None}  # interval detail comes from LF16_FRG.csv


def add_ecoregion_groups(cells: pd.DataFrame, min_group_cells: int) -> pd.DataFrame:
    """Label each ecoregion by the FRG *subclass* (e.g. I-A, I-B, III-A) covering most of its
    burnable area; ecoregions with the same label form one group. Groups with fewer than
    ``min_group_cells`` region cells merge into the largest group of the same FRG class, or
    failing that, the nearest class (MERGE_ORDER).

    Subclasses, not just classes, because at class level 82 % of Southeast cells fall in FRG I
    (one group would cover most of the region); the subclasses separate e.g. coastal-plain pine
    (I-A, 0-5 yr) from upland pine (I-B, 6-15 yr) and hardwood forest (III-A).
    """
    inside = cells[cells["in_region"] & (cells["ecoregion_l3"] != "")]
    sub_cols = [c for c in cells.columns if c.startswith("frgsub_")]
    eco_sub = {}
    for eco, g in inside.groupby("ecoregion_l3"):
        totals = g[sub_cols].sum()
        eco_sub[eco] = totals.idxmax().removeprefix("frgsub_") if totals.sum() > 0 else "V-A"
    label = cells["ecoregion_l3"].map(eco_sub).where(cells["in_region"], "").fillna("")
    for _ in range(50):
        sizes = label[label != ""].value_counts()
        small = [c for c in sizes.index if sizes[c] < min_group_cells]
        if not small or len(sizes) <= 1:
            break
        c = min(small, key=lambda k: sizes[k])
        cls = c.split("-")[0]
        same = [t for t in sizes.index if t != c and t.split("-")[0] == cls]
        if same:
            target = max(same, key=lambda k: sizes[k])
        else:
            near = next((k for k in MERGE_ORDER[cls] if any(t.split("-")[0] == k for t in sizes.index)), None)
            if near is None:
                break
            target = max((t for t in sizes.index if t.split("-")[0] == near), key=lambda k: sizes[k])
        label = label.replace(c, target)
    cells = cells.copy()
    cells["ecoregion_frg_own"] = cells["ecoregion_l3"].map(eco_sub).where(cells["in_region"], "").fillna("")
    cells["subregion"] = label
    cells["subregion_description"] = label.map(lambda c: c and f"FRG {c}: {FRG_DESCRIPTION[c.split('-')[0]]}")
    return cells
