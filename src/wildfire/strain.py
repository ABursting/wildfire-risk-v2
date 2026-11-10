"""Milestone 5b: simultaneous-fire strain index (the parts that don't need projected risk).

What is here, in plain English
------------------------------
1. **National Preparedness Level (PL).** NIFC's daily national PL (1-5): how stretched US
   firefighting resources are. Loaded from the Milestone 1 file, audited per year, and
   cross-checked against the "days at each level" table printed in NICC's annual report.
2. **Missing containment dates (audit finding 1.7e).** About 30 % of fires >= 1,000 acres have
   no containment date, so we don't know how long they were active. ``impute_durations``
   borrows real durations from the most similar fires that *do* have dates (predictive mean
   matching, a standard multiple-imputation method), many times over, so the uncertainty shows.
3. **Observed simultaneous large fires.** For every day 1992-2024, how many fires >= 1,000 acres
   were active at once (discovery to containment), per region, GACC and Predictive Service Area.
4. **Firefighting units.** Each 0.25 deg cell gets the NIFC Predictive Service Area (PSA) that
   covers most of it, the same way Milestone 2 assigned GACCs.
5. **Strain index** (owner decision N). From a (days x cells) daily risk array: each unit's
   expected large-fire starts; a unit is extreme above its own baseline 95th percentile; each
   unit is weighted by how much fire its extreme days bring; the headline is the weighted share
   of the region's fire threat under extreme conditions, with high-simultaneity days and season
   length. Tested on synthetic data only.

Limit, stated wherever the index appears: it measures **fire-weather overlap**, not actual
fires or firefighting resources.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from wildfire.download import GRID_RES, region_grid

# ======================================================================================
# 1. National Preparedness Level
# ======================================================================================
PL_LEVELS = [1, 2, 3, 4, 5]


def load_pl(config: dict) -> pd.DataFrame:
    """Daily national PL (columns date, pl, source) from the Milestone 1 file."""
    path = config["paths"]["raw"] / "npl" / "national_preparedness_level_daily.csv"
    pl = pd.read_csv(path, parse_dates=["date"])
    pl["pl"] = pd.to_numeric(pl["pl"], errors="coerce")
    return pl.sort_values("date").reset_index(drop=True)


def pl_coverage(pl: pd.DataFrame, years: tuple[int, int]) -> pd.DataFrame:
    """One row per year: days present vs days in the year, gaps, days at each level, source.

    A "gap" is a calendar day with no valid PL value (missing row, NaN, or a value outside 1-5).
    """
    first, last = years
    full = pd.DataFrame({"date": pd.date_range(f"{first}-01-01", f"{last}-12-31", freq="D")})
    merged = full.merge(pl, on="date", how="left")
    valid = merged["pl"].isin(PL_LEVELS)
    merged["year"] = merged["date"].dt.year
    rows = []
    for year, g in merged.groupby("year"):
        v = g[valid.loc[g.index]]
        gap_days = g.loc[~valid.loc[g.index], "date"]
        row = {"year": year, "days_in_year": len(g), "days_with_pl": len(v),
               "gap_days": len(gap_days),
               "first_gap": gap_days.min().date().isoformat() if len(gap_days) else "",
               "last_gap": gap_days.max().date().isoformat() if len(gap_days) else "",
               "source": ",".join(sorted(v["source"].dropna().unique())) if "source" in v else ""}
        for level in PL_LEVELS:
            row[f"days_pl{level}"] = int((v["pl"] == level).sum())
        row["days_pl4plus"] = row["days_pl4"] + row["days_pl5"]
        row["max_pl"] = int(v["pl"].max()) if len(v) else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


_LEVEL_TABLE = re.compile(r"\b(19[89]\d|20[0-4]\d) (\d{1,3}) (\d{1,3}) (\d{1,3}) (\d{1,3}) (\d{1,3})"
                          r" (\d{1,3}) (\d{1,3})\b")


def parse_report_level_table(text: str) -> pd.DataFrame:
    """The NICC annual report's "National Preparedness Levels" table: one row per year with
    days at PL 1..5, PL 1&2 and PL 4&5. Returns columns year, pl1..pl5, pl12, pl45 and
    ``consistent`` (False when the row's own subtotals or day total don't add up, i.e. a typo
    in the report; such rows are kept and flagged, not dropped)."""
    text = re.sub(r"\s+", " ", text)
    start = text.find("PL 1 PL 2 PL 3 PL 4 PL 5 PL1&2 PL4&5")
    if start < 0:
        raise ValueError("Preparedness Level table header not found")
    rows = []
    for m in _LEVEL_TABLE.finditer(text[start:start + 5000]):
        vals = [int(x) for x in m.groups()]
        year, levels, pl12, pl45 = vals[0], vals[1:6], vals[6], vals[7]
        ok = (levels[0] + levels[1] == pl12 and levels[3] + levels[4] == pl45
              and sum(levels) in (365, 366))
        if sum(levels) <= 366:          # anything larger is a stray run of numbers, not a row
            rows.append([year, *levels, pl12, pl45, ok])
    out = pd.DataFrame(rows, columns=["year", "pl1", "pl2", "pl3", "pl4", "pl5", "pl12", "pl45", "consistent"])
    return out.drop_duplicates("year").set_index("year").sort_index()


def compare_with_report_table(coverage: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """Days at each level in our daily series minus the report's table, per year."""
    ours = coverage.set_index("year")[[f"days_pl{lv}" for lv in PL_LEVELS]]
    ours.columns = [f"pl{lv}" for lv in PL_LEVELS]
    years = ours.index.intersection(table.index)
    diff = ours.loc[years] - table.loc[years, ours.columns]
    diff["report_days_total"] = table.loc[years, ours.columns].sum(axis=1)
    diff["report_row_consistent"] = table.loc[years, "consistent"]
    diff["max_abs_diff"] = diff[ours.columns].abs().max(axis=1)
    diff["pl4plus_diff"] = diff["pl4"] + diff["pl5"]
    return diff.reset_index().rename(columns={"index": "year"})


# ======================================================================================
# 2. Missing containment dates (audit finding 1.7e)
# ======================================================================================
SIZE_BINS = [1000, 5000, 10000, 50000, np.inf]
SIZE_LABELS = ["1-5k", "5-10k", "10-50k", "50k+"]
OWNER_UNKNOWN = "MISSING/NOT SPECIFIED"


def large_fires(fires: pd.DataFrame, min_acres: float, season_months: list[int]) -> pd.DataFrame:
    """Fires >= ``min_acres`` with the columns the gap analysis and imputation need.

    ``duration_days`` = CONT_DATE - DISCOVERY_DATE as float days (NaN when missing). A fire
    contained on its discovery day has duration 0 and is active for 1 day.
    """
    big = fires[fires["FIRE_SIZE"] >= min_acres].copy()
    big["DISCOVERY_DATE"] = pd.to_datetime(big["DISCOVERY_DATE"]).dt.normalize()
    big["CONT_DATE"] = pd.to_datetime(big["CONT_DATE"]).dt.normalize()
    big["duration_days"] = (big["CONT_DATE"] - big["DISCOVERY_DATE"]).dt.days.astype(float)
    # Containment before discovery is a data error: treat it like a missing date (count it).
    big["cont_invalid"] = big["duration_days"] < 0
    big.loc[big["cont_invalid"], "duration_days"] = np.nan
    big["cont_missing"] = big["duration_days"].isna()
    big["size_class"] = pd.cut(big["FIRE_SIZE"], SIZE_BINS, right=False, labels=SIZE_LABELS)
    big["era"] = pd.cut(big["FIRE_YEAR"], [1991, 2002, 2013, 2100], labels=["1992-2002", "2003-2013", "2014-2024"])
    big["in_season"] = big["DISCOVERY_DATE"].dt.month.isin(season_months)
    big["natural"] = big["NWCG_CAUSE_CLASSIFICATION"].eq("Natural")
    big["cause_unknown"] = big["NWCG_CAUSE_CLASSIFICATION"].str.startswith("Missing").fillna(True)
    big["owner_unknown"] = big["OWNER_DESCR"].eq(OWNER_UNKNOWN) | big["OWNER_DESCR"].isna()
    return big.reset_index(drop=True)


def containment_gap_summary(big: pd.DataFrame, by: str | list[str]) -> pd.DataFrame:
    """Number and share of large fires without a containment date, grouped by ``by``."""
    g = big.groupby(by, observed=True)["cont_missing"]
    out = pd.DataFrame({"fires": g.size(), "missing": g.sum()})
    out["pct_missing"] = (100 * out["missing"] / out["fires"]).round(1)
    return out.reset_index()


def duration_covariates(big: pd.DataFrame) -> np.ndarray:
    """Covariates that predict duration among fires with known dates (see docs/STRAIN_INDEX.md
    section 2): fire size (log), year, fire-season start, lightning cause, unknown cause and
    unknown owner (mostly non-federal reports, which are shorter)."""
    return np.column_stack([
        np.ones(len(big)),
        np.log(big["FIRE_SIZE"].to_numpy(float)),
        (big["FIRE_YEAR"].to_numpy(float) - 2008) / 10,
        big["in_season"].to_numpy(float),
        big["natural"].to_numpy(float),
        big["cause_unknown"].to_numpy(float),
        big["owner_unknown"].to_numpy(float),
    ])


def impute_durations(big: pd.DataFrame, n_draws: int, k_donors: int, rng: np.random.Generator,
                     missing: np.ndarray | None = None, X: np.ndarray | None = None,
                     donors_mask: np.ndarray | None = None, targets_mask: np.ndarray | None = None) -> np.ndarray:
    """(fires x n_draws) durations in float days: known durations repeated, missing ones filled
    by predictive mean matching (PMM; van Buuren 2018, ch. 3.4).

    How it works: fit a straight-line model of log(1 + duration) on ``duration_covariates``
    among fires with known dates. For each missing fire, find the ``k_donors`` known fires
    whose *predicted* duration is closest to its own, and copy the *actual* duration of one of
    them at random. Each draw refits the model on a bootstrap resample of the known fires, so
    uncertainty in the model is carried into the spread of the draws ("proper" imputation).
    Copying real durations keeps the long-tailed shape of the data; the model only decides
    who counts as similar.

    ``missing`` overrides which fires are treated as missing (used by the masking test).
    ``X`` replaces the covariates; ``donors_mask`` / ``targets_mask`` restrict which known fires
    may be copied and which missing fires are filled here (others stay NaN). Both are used by the
    report-anchored fill in ``containment.py``.
    """
    missing = big["cont_missing"].to_numpy() if missing is None else np.asarray(missing, bool)
    dur = big["duration_days"].to_numpy(float)
    X = duration_covariates(big) if X is None else np.asarray(X, float)
    donors = np.flatnonzero(~missing & (True if donors_mask is None else np.asarray(donors_mask, bool)))
    targets = np.flatnonzero(missing & (True if targets_mask is None else np.asarray(targets_mask, bool)))
    if len(donors) < k_donors:
        raise ValueError(f"only {len(donors)} fires with known duration; need >= {k_donors}")
    y = np.log1p(dur[donors])
    beta_hat = np.linalg.lstsq(X[donors], y, rcond=None)[0]
    pred_donor = X[donors] @ beta_hat
    out = np.repeat(np.where(missing, np.nan, dur)[:, None], n_draws, axis=1)
    if len(targets) == 0:
        return out
    for m in range(n_draws):
        boot = rng.choice(len(donors), len(donors), replace=True)
        beta_m = np.linalg.lstsq(X[donors][boot], y[boot], rcond=None)[0]
        pred_target = X[targets] @ beta_m
        # k nearest donors by predicted value (type-1 matching), then one at random
        dist = np.abs(pred_donor[None, :] - pred_target[:, None])
        nearest = np.argpartition(dist, k_donors - 1, axis=1)[:, :k_donors]
        pick = nearest[np.arange(len(targets)), rng.integers(0, k_donors, len(targets))]
        out[targets, m] = dur[donors][pick]
    return out


def duration_scenarios(big: pd.DataFrame, draws: np.ndarray, high_quantile: float,
                       missing: np.ndarray | None = None) -> dict[str, np.ndarray]:
    """Per-fire durations (float days) for the four ways of handling a missing date.

    - ``drop``: fires without a date are left out (what a naive count does; NaN here).
    - ``low``: active on the discovery day only (duration 0): a floor.
    - ``central``: the multiple-imputation draws (fires x draws), summarised later.
    - ``high``: each missing fire gets the ``high_quantile`` of its own imputed draws: a
      plausible upper scenario, not a hard maximum.
    """
    missing = big["cont_missing"].to_numpy() if missing is None else np.asarray(missing, bool)
    known = np.where(missing, np.nan, big["duration_days"].to_numpy(float))
    high = known.copy()
    high[missing] = np.quantile(draws[missing], high_quantile, axis=1) if missing.any() else []
    return {"drop": known, "low": np.where(missing, 0.0, known), "central": draws, "high": high}


# ======================================================================================
# 3. Observed simultaneous large fires
# ======================================================================================
def active_counts(start: np.ndarray, duration: np.ndarray, n_days: int) -> np.ndarray:
    """Number of fires active on each day 0..n_days-1.

    ``start`` = day index of discovery; a fire is active from ``start`` to ``start + duration``
    inclusive. Fires with NaN duration are skipped. Days outside the range are clipped.
    """
    start = np.asarray(start, float)
    duration = np.asarray(duration, float)
    ok = ~np.isnan(duration) & ~np.isnan(start)
    s = start[ok].astype(int)
    e = (start[ok] + np.round(duration[ok])).astype(int)
    keep = (e >= 0) & (s < n_days)
    s, e = np.clip(s[keep], 0, n_days), np.clip(e[keep] + 1, 0, n_days)
    diff = np.zeros(n_days + 1, dtype=np.int64)
    np.add.at(diff, s, 1)
    np.add.at(diff, e, -1)
    return np.cumsum(diff)[:n_days]


def daily_simultaneous(big: pd.DataFrame, scenarios: dict[str, np.ndarray], days: pd.DatetimeIndex,
                       group: pd.Series | None = None) -> pd.DataFrame:
    """Daily count of active large fires per group under each scenario.

    Columns: date, group, drop, low, central (mean over draws), central_p05, central_p95, high.
    ``group`` labels each fire (e.g. its GACC); None counts the whole region as one group.
    """
    start = (big["DISCOVERY_DATE"] - days[0]).dt.days.to_numpy(float)
    labels = pd.Series("region", index=big.index) if group is None else group.fillna("none")
    frames = []
    for name in sorted(labels.unique()):
        sel = (labels == name).to_numpy()
        out = {"date": days, "group": name}
        for key in ("drop", "low", "high"):
            out[key] = active_counts(start[sel], scenarios[key][sel], len(days))
        central = np.stack([active_counts(start[sel], d, len(days)) for d in scenarios["central"][sel].T], axis=1)
        out["central"] = central.mean(axis=1).round(2)
        out["central_p05"] = np.quantile(central, 0.05, axis=1)
        out["central_p95"] = np.quantile(central, 0.95, axis=1)
        frames.append(pd.DataFrame(out))
    return pd.concat(frames, ignore_index=True)


def annual_simultaneous(daily: pd.DataFrame, many: int) -> pd.DataFrame:
    """Per year and group: fire-days (sum of daily counts), peak count, and days with >= ``many``
    fires active at once, for each scenario."""
    d = daily.assign(year=daily["date"].dt.year)
    rows = []
    for (year, grp), g in d.groupby(["year", "group"]):
        row = {"year": year, "group": grp}
        for key in ("drop", "low", "central", "high"):
            row[f"fire_days_{key}"] = round(float(g[key].sum()), 1)
            row[f"peak_{key}"] = round(float(g[key].max()), 2)
            row[f"days_ge{many}_{key}"] = int((g[key] >= many).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def masking_test(big: pd.DataFrame, days: pd.DatetimeIndex, n_repeats: int, n_draws: int,
                 k_donors: int, high_quantile: float, rng: np.random.Generator) -> pd.DataFrame:
    """Does the fill work? Hide the dates of some fires that *have* them, fill them, and compare
    the daily counts with the truth.

    Two ways of hiding, each ``n_repeats`` times, at the region's real missing rate:
    - ``random``: any fire equally likely (missing completely at random);
    - ``like_real``: fires hidden with the probability that fires like them (owner known or
      not, era, size, cause) are really missing, from a logistic model of the real gaps.
    Neither can mimic gaps that depend on the unknown duration itself; that stays untestable.
    """
    known = big[~big["cont_missing"]].reset_index(drop=True)
    rate = big["cont_missing"].mean()
    X = duration_covariates(big)
    beta = _logistic_fit(X, big["cont_missing"].to_numpy(float))
    p_like = 1 / (1 + np.exp(-(duration_covariates(known) @ beta)))
    start = (known["DISCOVERY_DATE"] - days[0]).dt.days.to_numpy(float)
    truth = active_counts(start, known["duration_days"].to_numpy(float), len(days))
    true_years = pd.Series(truth, index=days).groupby(days.year).sum()
    rows = []
    for how in ("random", "like_real"):
        for rep in range(n_repeats):
            if how == "random":
                hide = rng.random(len(known)) < rate
            else:
                p = p_like * rate / p_like.mean()
                hide = rng.random(len(known)) < np.clip(p, 0, 1)
            draws = impute_durations(known, n_draws, k_donors, rng, missing=hide)
            sc = duration_scenarios(known, draws, high_quantile, missing=hide)
            series = {k: active_counts(start, sc[k], len(days)) for k in ("drop", "low", "high")}
            series["central"] = np.mean([active_counts(start, d, len(days)) for d in draws.T], axis=0)
            for key, s in series.items():
                yr = pd.Series(s, index=days).groupby(days.year).sum()
                rows.append({
                    "masking": how, "repeat": rep, "scenario": key, "hidden_share": hide.mean(),
                    "fire_days_ratio": s.sum() / truth.sum(),
                    "daily_pearson_r": np.corrcoef(s, truth)[0, 1],
                    "daily_mae": np.abs(s - truth).mean(),
                    "annual_spearman": yr.rank().corr(true_years.rank()),
                    "annual_max_abs_pct_err": (100 * (yr - true_years).abs() / true_years.clip(lower=1)).max(),
                })
            env = (series["low"] <= truth) & (truth <= series["high"])
            rows.append({"masking": how, "repeat": rep, "scenario": "low_high_envelope",
                         "hidden_share": hide.mean(), "share_days_truth_inside": env.mean()})
    return pd.DataFrame(rows)


def _logistic_fit(X: np.ndarray, y: np.ndarray, iters: int = 50) -> np.ndarray:
    """Plain Newton-Raphson logistic regression (small, dependency-free)."""
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ beta)))
        w = p * (1 - p) + 1e-9
        step = np.linalg.solve(X.T @ (X * w[:, None]) + 1e-6 * np.eye(X.shape[1]), X.T @ (y - p))
        beta += step
        if np.abs(step).max() < 1e-8:
            break
    return beta


def assign_points(lat: np.ndarray, lon: np.ndarray, polygons, column: str,
                  max_snap_deg: float = 0.1) -> np.ndarray:
    """Label each point with the ``column`` of the polygon containing it. Points just outside
    every polygon (coastline detail) take the nearest one within ``max_snap_deg``; else ''."""
    import geopandas as gpd

    pts = gpd.GeoDataFrame(geometry=gpd.points_from_xy(lon, lat), crs=4326)
    polys = polygons[[column, "geometry"]].to_crs(4326)
    hit = gpd.sjoin(pts, polys, how="left", predicate="within")
    hit = hit[~hit.index.duplicated()]
    out = hit[column].reindex(pts.index)
    miss = out.isna()
    if miss.any():
        near = gpd.sjoin_nearest(pts[miss].to_crs(5070), polys.to_crs(5070), how="left",
                                 max_distance=max_snap_deg * 111_000)
        near = near[~near.index.duplicated()]
        out.loc[miss] = near[column].reindex(pts[miss].index)
    return out.fillna("").astype(str).to_numpy()


# ======================================================================================
# 4. Firefighting units: Predictive Service Areas
# ======================================================================================
PSA_FIELDS = "PSANationalCode,PSANAME,GACCUnitID,GACCName,DateCurrent"


def psa_path(config: dict) -> Path:
    return config["paths"]["raw"] / "boundaries" / "psa.gpkg"


def fetch_psa(config: dict, budget) -> Path:
    """Download the NIFC PSA polygons that touch the region's box (the server filters, so only
    a few MB move) and clip them to the box, like the other boundary layers."""
    import tempfile
    import urllib.parse

    import geopandas as gpd
    from shapely.geometry import box

    from wildfire.download import http_get, is_verified, write_sidecar

    dest = psa_path(config)
    if is_verified(dest):
        return dest
    r = config["region"]
    params = {"where": "1=1", "outFields": PSA_FIELDS, "outSR": 4326, "f": "geojson",
              "geometry": f"{r['lon'][0]},{r['lat'][0]},{r['lon'][1]},{r['lat'][1]}",
              "geometryType": "esriGeometryEnvelope", "inSR": 4326,
              "spatialRel": "esriSpatialRelIntersects"}
    url = config["strain_index"]["psa_boundaries"] + "/query?" + urllib.parse.urlencode(params)
    with tempfile.TemporaryDirectory(dir=config["paths"]["raw"].parent) as tmp:
        src = Path(tmp) / "psa.geojson"
        n = http_get(url, src, budget)
        gdf = gpd.read_file(src).to_crs(4326)
    clipped = gpd.clip(gdf, box(r["lon"][0], r["lat"][0], r["lon"][1], r["lat"][1]))
    dest.parent.mkdir(parents=True, exist_ok=True)
    clipped.to_file(dest, driver="GPKG")
    write_sidecar(dest, dataset="boundaries_psa", source_url=url, features=len(clipped),
                  national_file_bytes=n)
    return dest


def assign_psa(config: dict, cells: pd.DataFrame, step: float = 0.01) -> pd.DataFrame:
    """Add PSA columns to ``cells`` (one row per 0.25 deg cell, from cells.csv).

    Same method as the Milestone 2 GACC assignment: rasterize the polygons at ~1 km, keep only
    sample points inside the region's states, and give each cell the PSA covering most of them.
    ``psa_share`` = that PSA's share of the cell's in-region points (low = boundary cell).
    """
    import geopandas as gpd

    from wildfire.subregions import block_majority, rasterize_layer

    region = config["region"]
    block = int(round(GRID_RES / step))
    bdir = config["paths"]["raw"] / "boundaries"
    states = gpd.read_file(bdir / "states.gpkg")
    if region.get("states"):
        states = states[states["STUSPS"].isin(region["states"])]
    psa = gpd.read_file(psa_path(config))
    in_state = rasterize_layer(states.assign(inside="1"), "inside", region, step) == "1"
    psa_fine = rasterize_layer(psa, "PSANationalCode", region, step)
    masked = np.where(in_state, psa_fine, "")
    major, share = (np.flipud(a) for a in block_majority(masked, block, ignore=""))
    inside = np.flipud(in_state.reshape(major.shape[0], block, major.shape[1], block).mean(axis=(1, 3)))
    lat, lon = region_grid(region)
    if major.shape != (lat.size, lon.size):
        raise ValueError("cell grid mismatch")
    grid = pd.DataFrame({
        "lat": np.repeat(lat, lon.size), "lon": np.tile(lon, lat.size),
        "psa": major.ravel(),
        # share of the cell's *in-region* points covered by its PSA
        "psa_share": np.where(inside.ravel() > 0, share.ravel() / np.maximum(inside.ravel(), 1e-12), 0).round(3),
    })
    names = psa.drop_duplicates("PSANationalCode").set_index("PSANationalCode")
    grid["psa_name"] = grid["psa"].map(names["PSANAME"]).fillna("")
    grid["psa_gacc"] = grid["psa"].map(names["GACCUnitID"]).fillna("")
    # GACC unit IDs ('USGASAC') -> the abbreviations cells.csv uses ('SACC'), from the GACC layer
    gacc = gpd.read_file(bdir / "gacc.gpkg")
    to_abbrev = dict(zip(gacc["GACCUnitID"], gacc["GACCAbbreviation"]))
    grid["psa_gacc"] = grid["psa_gacc"].map(lambda u: to_abbrev.get(u, u))
    out = cells.merge(grid, on=["lat", "lon"], how="left", validate="one_to_one")
    out["psa"] = out["psa"].fillna("")
    return out


def psa_coverage(cells: pd.DataFrame) -> dict:
    """How well the PSA assignment covers the region's cells, and whether it agrees with the
    cell's GACC (PSAs nest inside GACCs, so they should, apart from boundary cells)."""
    c = cells[cells["in_region"]]
    has = c["psa"].ne("")
    agree = (c["psa_gacc"] == c["gacc"]) | c["gacc"].eq("")
    return {
        "in_region_cells": int(len(c)), "cells_with_psa": int(has.sum()),
        "pct_with_psa": round(100 * has.mean(), 2), "n_psa": int(c.loc[has, "psa"].nunique()),
        "pct_psa_gacc_agrees_with_cell_gacc": round(100 * agree[has].mean(), 2),
        "median_psa_share": float(c.loc[has, "psa_share"].median()),
        "pct_cells_psa_share_below_0.5": round(100 * (c.loc[has, "psa_share"] < 0.5).mean(), 2),
        "cells_per_psa_min": int(c.loc[has, "psa"].value_counts().min()),
        "cells_per_psa_median": float(c.loc[has, "psa"].value_counts().median()),
        "cells_per_psa_max": int(c.loc[has, "psa"].value_counts().max()),
    }


# ======================================================================================
# 5. Strain index (tested on synthetic data; never run on projections in this session)
# ======================================================================================
def write_daily_risk(path: Path, logit: np.ndarray, times, lat: np.ndarray, lon: np.ndarray,
                     scale_factor: float = 0.0005, fill: int = -32768) -> Path:
    """Write the daily risk file layout the reader expects (used for synthetic test files).

    Variable ``risk_logit`` (int16, CF ``scale_factor``, ``_FillValue``), dims (time, cell),
    with per-cell ``lat``/``lon`` coordinates. NaN logits are written as the fill value.
    """
    import xarray as xr

    ds = xr.Dataset(
        {"risk_logit": (("time", "cell"), np.asarray(logit, np.float64))},
        coords={"time": pd.DatetimeIndex(times), "cell": np.arange(len(lat)),
                "lat": ("cell", np.asarray(lat, float)), "lon": ("cell", np.asarray(lon, float))},
    )
    ds["risk_logit"].attrs = {"long_name": "raw model score (log-odds)", "units": "1"}
    enc = {"risk_logit": {"dtype": "int16", "scale_factor": scale_factor, "_FillValue": fill, "zlib": True}}
    ds.to_netcdf(path, encoding=enc)
    ds.close()
    return path


def read_daily_risk(path: Path) -> "xr.Dataset":
    """Open a daily risk file and add ``risk`` = 1 / (1 + exp(-logit)) as float32.

    xarray applies the CF scale factor and turns the fill value into NaN on read. The result is
    loaded into memory and the file is closed (CLAUDE.md: close datasets before writing).
    """
    import xarray as xr

    with xr.open_dataset(path, mask_and_scale=True) as ds:
        if ds["risk_logit"].dims != ("time", "cell"):
            raise ValueError(f"expected dims (time, cell), got {ds['risk_logit'].dims}")
        for c in ("lat", "lon"):
            if c not in ds.coords or ds[c].dims != ("cell",):
                raise ValueError(f"missing per-cell coordinate {c!r}")
        out = ds.load()
    out["risk"] = (1 / (1 + np.exp(-out["risk_logit"]))).astype("float32")
    out["risk"].attrs = {"long_name": "raw model risk score (not calibrated; owner decision G)", "units": "1"}
    return out


def cell_thresholds(risk: np.ndarray, times: pd.DatetimeIndex, baseline_years: tuple[int, int],
                    percentile: float) -> np.ndarray:
    """Each cell's own ``percentile`` of its daily risk over the baseline years (NaN-aware)."""
    times = pd.DatetimeIndex(times)
    base = (times.year >= baseline_years[0]) & (times.year <= baseline_years[1])
    if not base.any():
        raise ValueError(f"no days in baseline {baseline_years}")
    return np.nanpercentile(np.asarray(risk)[base], percentile, axis=0)


def extreme_flags(risk: np.ndarray, thresholds: np.ndarray) -> np.ndarray:
    """True where a cell's risk is strictly above its own threshold (NaN -> False)."""
    risk = np.asarray(risk)
    with np.errstate(invalid="ignore"):
        return risk > thresholds[None, :]


def baseline_mask(times, years: tuple[int, int]) -> np.ndarray:
    times = pd.DatetimeIndex(times)
    mask = (times.year >= years[0]) & (times.year <= years[1])
    if not mask.any():
        raise ValueError(f"no days in {years}")
    return mask


def unit_expected_starts(risk: np.ndarray, unit_of_cell) -> pd.DataFrame:
    """(days x units) sum of the unit's cell risks: the expected number of large-fire starts in
    the unit that day. Cells with no unit ('' or NaN) and NaN days are ignored.

    Risk is the model's raw score (owner decision G), so this is an approximate count. The
    index only compares units *within one run*, so a common scale error cancels out.
    """
    units = pd.Series(unit_of_cell).fillna("").astype(str).to_numpy()
    names = sorted(set(units) - {""})
    risk = np.asarray(risk, float)
    return pd.DataFrame(np.column_stack([np.nansum(risk[:, units == u], axis=1) for u in names]),
                        columns=names)


def unit_thresholds(load: pd.DataFrame, times, baseline_years: tuple[int, int], percentile: float) -> pd.Series:
    """Each unit's own ``percentile`` of its daily expected starts over the baseline years."""
    return load[baseline_mask(times, baseline_years)].quantile(percentile / 100)


def unit_extreme(load: pd.DataFrame, thresholds: pd.Series) -> pd.DataFrame:
    """True where a unit's expected starts are strictly above its own threshold."""
    return load.gt(thresholds, axis=1)


def unit_weights(load: pd.DataFrame, extreme: pd.DataFrame, times, years: tuple[int, int]) -> pd.Series:
    """How much fire threat an extreme day in each unit brings: the unit's mean expected starts
    on its own extreme days in ``years``, scaled so the weights sum to 1 (owner decision N).

    Taken from the model, not from the fire record, so the index isn't built from the same
    fires it is validated against. A unit with no extreme day in ``years`` gets weight 0.
    """
    sel = baseline_mask(times, years)
    w = load[sel].where(extreme[sel]).mean().fillna(0.0)
    if w.sum() <= 0:
        raise ValueError("no extreme days in any unit; can't weight")
    return w / w.sum()


def weighted_index(extreme: pd.DataFrame, weights: pd.Series) -> pd.Series:
    """Daily share (0-1) of the region's fire threat that is under extreme conditions: the sum
    of the weights of the units that are extreme that day."""
    return extreme[weights.index].astype(float).mul(weights, axis=1).sum(axis=1)


def high_day_threshold(index_baseline: np.ndarray, quantile: float) -> float:
    """A day is "high simultaneity" when the weighted index reaches this value: the baseline
    ``quantile`` of the index, and never 0 (a day with no extreme unit is never high). The
    index takes few distinct values, so report the realised baseline share of high days."""
    x = np.asarray(index_baseline, float)
    q = float(np.quantile(x, quantile))
    return q if q > 0 else float(x[x > 0].min()) if (x > 0).any() else np.inf


def high_simultaneity_threshold(counts_baseline: np.ndarray, quantile: float) -> int:
    """For the plain count of extreme units (secondary): the baseline ``quantile`` of the daily
    count, and at least 1 unit."""
    return max(1, int(np.ceil(np.quantile(np.asarray(counts_baseline), quantile))))


def season_summary(dates: pd.DatetimeIndex, high: np.ndarray, core: tuple[float, float]) -> pd.DataFrame:
    """Per calendar year: how many high-simultaneity days, and how long their season lasts.

    - ``high_days``: number of high days.
    - ``first_day`` / ``last_day``: day of year of the first and last high day.
    - ``season_span_days``: last - first + 1 (float days; NaN if there are none).
    - ``core_span_days``: days between the ``core[0]`` and ``core[1]`` shares of the year's
      cumulative high days (e.g. 10 % to 90 %), so one stray day doesn't stretch the season.
    - ``longest_run_days``: longest stretch of consecutive high days.
    """
    dates = pd.DatetimeIndex(dates)
    high = np.asarray(high, bool)
    rows = []
    for year in np.unique(dates.year):
        sel = dates.year == year
        h, doy = high[sel], dates[sel].dayofyear.to_numpy()
        row = {"year": int(year), "days": int(sel.sum()), "high_days": float(h.sum())}
        if h.any():
            hd = doy[h]
            cum = np.cumsum(h) / h.sum()
            lo, hi = doy[np.searchsorted(cum, core[0])], doy[min(np.searchsorted(cum, core[1]), len(doy) - 1)]
            runs = np.diff(np.flatnonzero(np.diff(np.r_[0, h.astype(int), 0])))[::2]
            row.update(first_day=int(hd.min()), last_day=int(hd.max()),
                       season_span_days=float(hd.max() - hd.min() + 1),
                       core_span_days=float(hi - lo + 1), longest_run_days=float(runs.max()))
        else:
            row.update(first_day=np.nan, last_day=np.nan, season_span_days=np.nan,
                       core_span_days=np.nan, longest_run_days=0.0)
        rows.append(row)
    return pd.DataFrame(rows)


def strain_index(risk: np.ndarray, times, unit_of_cell, si: dict, baseline_years: tuple[int, int],
                 weight_periods: dict[str, tuple[int, int]] | None = None,
                 unit_scales: dict[str, pd.Series] | None = None) -> dict:
    """The whole index for one model run (one climate model x scenario, or observed weather).

    Owner decision N (2026-11-06):
    1. Each unit's daily expected large-fire starts (sum of its cells' risk).
    2. A unit is extreme on a day when that is above the unit's own baseline 95th percentile,
       in *this run* (so a climate model's own bias cancels out).
    3. Each unit is weighted by the expected starts its extreme days bring (``unit_weights``),
       so a forest's extreme day counts far more than a desert's.
    4. Headline: the weighted share of the region's fire threat under extreme conditions
       (0-1); a day is high simultaneity when it reaches the baseline 95th percentile.
    5. Also reported: the plain count of extreme units (spread across many places), and the
       index with weights re-estimated from other periods (``weight_periods``), in case the
       geography of fire shifts.
    """
    times = pd.DatetimeIndex(times)
    # Days with no risk at all (5a files: before 1 May 1992) are dropped, not read as zero load
    # (design check 2026-11-10, finding 3.6a).
    risk = np.asarray(risk, float)
    ok = np.isfinite(risk).any(axis=1)
    n_dropped = int((~ok).sum())
    risk, times = risk[ok], times[ok]
    base = baseline_mask(times, baseline_years)
    load = unit_expected_starts(risk, unit_of_cell)
    thr = unit_thresholds(load, times, baseline_years, si["extreme_percentile"])
    extreme = unit_extreme(load, thr)
    weights = unit_weights(load, extreme, times, baseline_years)
    index = weighted_index(extreme, weights)
    h = high_day_threshold(index.to_numpy()[base], si["high_simultaneity_quantile"])
    high = index.to_numpy() >= h
    counts = extreme.sum(axis=1).to_numpy()
    k = high_simultaneity_threshold(counts[base], si["high_simultaneity_quantile"])
    core = tuple(si["season_core_fraction"])
    out = {
        "unit_load": load, "unit_thresholds": thr, "extreme": extreme, "weights": weights,
        "index": pd.Series(index.to_numpy(), index=times, name="weighted_extreme_share"),
        "high_threshold": h, "baseline_high_share": float(high[base].mean()),
        "season": season_summary(times, high, core),
        "count": pd.Series(counts, index=times, name="units_extreme"),
        "count_high_threshold": k, "count_baseline_high_share": float((counts >= k)[base].mean()),
        "count_season": season_summary(times, counts >= k, core),
        "unit_baseline_extreme_share": extreme[base].mean(axis=0),
        "alt_weights": {}, "alt_index": {},
        "days_dropped_missing": n_dropped,
        # Finding 3.6c: when in the year high days fall (season length can jump if a second
        # season appears, e.g. Southeast autumn).
        "high_by_month": high_days_by_month(times, high),
    }
    # Finding 3.5: the region's total expected starts, reported next to the index, and how many
    # high-index days are also top days of that total (the index adds "where", not "how much").
    total = load.sum(axis=1).to_numpy()
    t_thr = float(np.quantile(total[base], si["high_simultaneity_quantile"]))
    t_high = total >= t_thr
    out.update(regional_total=pd.Series(total, index=times, name="expected_starts_region"),
               regional_total_high_threshold=t_thr,
               high_overlap_with_total=float((high & t_high).sum() / max((high | t_high).sum(), 1)))
    for name, years in (weight_periods or {}).items():
        w = unit_weights(load, extreme, times, tuple(years))
        out["alt_weights"][name] = w
        out["alt_index"][name] = pd.Series(weighted_index(extreme, w).to_numpy(), index=times)
    # Owner decision P (2026-11-10, finding 3.4 = option c): besides the starts-weighted index
    # (how many crews must be sent), indexes whose unit weights also count how long fires there
    # burn (crew-time) and how many acres they burn (scale). One entry per ``unit_scales``.
    out["scaled"] = {}
    for name, scale in (unit_scales or {}).items():
        w = scaled_weights(weights, scale)
        idx = weighted_index(extreme, w).to_numpy()
        hs = high_day_threshold(idx[base], si["high_simultaneity_quantile"])
        out["scaled"][name] = {"weights": w, "index": pd.Series(idx, index=times, name=f"weighted_extreme_share_{name}"),
                               "high_threshold": hs, "baseline_high_share": float((idx >= hs)[base].mean()),
                               "season": season_summary(times, idx >= hs, core),
                               "high_by_month": high_days_by_month(times, idx >= hs)}
    return out


def unit_fire_scale(value_sum: pd.Series, starts: pd.Series, shrink_starts: float) -> pd.Series:
    """Per unit, an observed amount per large-fire start (e.g. fire-days or acres burned per
    >= 100-acre start), from the fire record of the model's training years only (1992-2014), so
    the validation years 2015-2024 stay unseen. Owner decision P (2026-11-10).

    Units with few starts are pulled toward the regional ratio R:
    (value_sum + k * R) / (starts + k), with k = ``shrink_starts``. A unit with no starts gets R.
    The scales are fixed at their past values, so any *future* change in the scaled indexes
    still comes only from projected changes in starts (decision L): fire duration and size are
    not projected.
    """
    v = value_sum.astype(float)
    n = starts.reindex(v.index).fillna(0).astype(float)
    r = v.sum() / n.sum()
    return (v + shrink_starts * r) / (n + shrink_starts)


def scaled_weights(weights: pd.Series, scale: pd.Series) -> pd.Series:
    """Unit weights (expected starts on extreme days) times a per-unit scale, summing to 1.
    Units missing from ``scale`` get the mean scale."""
    sc = scale.reindex(weights.index)
    w = weights * sc.fillna(sc.mean())
    return w / w.sum()


def high_days_by_month(times, high: np.ndarray) -> pd.Series:
    """Number of high days in each calendar month (1-12), all years together."""
    m = pd.DatetimeIndex(times).month
    return pd.Series(np.asarray(high, bool), index=m).groupby(level=0).sum().reindex(range(1, 13), fill_value=0)


def realism_flag(model_by_year: np.ndarray, hindcast_by_year: np.ndarray, level: float,
                 n_boot: int, rng: np.random.Generator) -> dict:
    """Test 6.3, as amended after the design check (2026-11-10, finding 3.2).

    Compares a climate model's mean yearly value with the hindcast's over the same years. The
    interval is for the *difference* (model minus hindcast), resampling whole years of each
    series separately, so both series' year-to-year noise counts. The original rule (model
    value outside the hindcast's interval) ignored the model's own noise and flagged a perfect
    model on at least one of four statistics 54-76 % of the time.
    Flag when the ``level`` interval of the difference excludes 0.
    """
    a = np.asarray(model_by_year, float)
    b = np.asarray(hindcast_by_year, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    diffs = (rng.choice(a, (n_boot, a.size)).mean(1) - rng.choice(b, (n_boot, b.size)).mean(1))
    lo, hi = np.quantile(diffs, [(1 - level) / 2, (1 + level) / 2])
    return {"difference": float(a.mean() - b.mean()), "interval_low": float(lo),
            "interval_high": float(hi), "flagged": bool(lo > 0 or hi < 0)}


def region_verdict(verdicts: dict, required: list[str], fills: list[str]) -> dict:
    """The one overall verdict per region (design check 2026-11-10, finding 3.3), fixed before
    any results exist.

    ``verdicts``: {(test, fill): validation_verdict dict} for the headline index (trailing
    7-day mean). The region is "validated" only if every ``required`` test is validated under
    every containment fill in ``fills``. Every other statistic (secondary tests, sensitivities,
    plain count) is reported but can never change this verdict.
    """
    missing = [(t, f) for t in required for f in fills if (t, f) not in verdicts]
    if missing:
        return {"validated": False, "reason": f"not computed: {missing}"}
    failed = [(t, f) for t in required for f in fills if not verdicts[(t, f)]["validated"]]
    return {"validated": not failed,
            "reason": "all required tests validated under every fill" if not failed else f"not validated: {failed}"}


def grade(value: float, bands: tuple[float, float]) -> str:
    """'weak', 'moderate' or 'strong' by the pre-stated bands (owner decision O). A value equal
    to a band edge gets the higher grade; NaN -> 'not computed'."""
    if value is None or np.isnan(value):
        return "not computed"
    moderate, strong = bands
    return "strong" if value >= strong else "moderate" if value >= moderate else "weak"


def validation_verdict(value: float, interval: tuple[float, float], no_skill: float,
                       bands: tuple[float, float]) -> dict:
    """Pass/grade/validated for one statistic.

    - ``passes``: the 90 % interval lies entirely above ``no_skill`` (0 for a correlation or an
      AUC gain, 0.5 for an AUC).
    - ``grade``: by the point estimate.
    - ``validated``: passes AND graded at least moderate. Only this may be called "validated"
      in public results; a weak pass is reported as "weakly related".
    """
    g = grade(value, bands)
    passes = bool(interval[0] > no_skill)
    return {"value": value, "interval_low": interval[0], "interval_high": interval[1],
            "passes": passes, "grade": g, "validated": passes and g in ("moderate", "strong")}


# ======================================================================================
# Audit helper (CLAUDE.md: shapes, time range, NaN %, min / median / max, units)
# ======================================================================================
def audit_table(df: pd.DataFrame, name: str, units: dict[str, str], date_col: str = "date") -> str:
    """Plain-text audit block for one output table."""
    lines = [f"## {name}", f"shape: {df.shape[0]} rows x {df.shape[1]} columns"]
    if date_col in df:
        d = pd.to_datetime(df[date_col])
        lines.append(f"time range: {d.min().date()} to {d.max().date()} ({d.dt.normalize().nunique()} distinct days)")
    lines.append(f"{'column':<28}{'NaN %':>8}{'min':>12}{'median':>12}{'max':>12}  units")
    for col in df.columns:
        s = df[col]
        if not pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s):
            continue
        nan = 100 * s.isna().mean()
        lines.append(f"{col:<28}{nan:>8.2f}{s.min():>12.3g}{s.median():>12.3g}{s.max():>12.3g}  {units.get(col, '')}")
    return "\n".join(lines) + "\n"
