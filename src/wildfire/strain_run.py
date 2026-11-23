"""Milestone 5b: run the strain index on 5a's daily risk and validate it (docs/STRAIN_INDEX.md).

Pieces:
- ``hindcast``: raw daily risk on observed weather (gridMET), from 5a's 1992-2014 fits (H, the
  validation hindcast) and from the all-years refit (H-all, for the realism test 6.3).
- ``cell_units``: the PSA of each 5a cell; ``fire_tables``: large fires, observed active-fire
  counts and per-unit fire scales (owner decision P).
- Validation 6.1 (national PL), 6.2 (observed simultaneous large fires), 6.3 (climate-model
  realism), each with year-block bootstrap intervals and the pre-stated grades (decision O).
- ``run_summary``: the index for one projected run, summarised per year.

Every choice not fixed in STRAIN_INDEX.md is listed in docs/analysis/m5b_rules.md, committed
before any index value was computed.
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from wildfire import strain as st

log = logging.getLogger(__name__)


# ============================================================================ inputs
def cell_units(config: dict, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """PSA code of each 5a cell (matched on lat/lon to the prep's ``cells_psa.csv``)."""
    from wildfire.milestone2 import published_dir

    cp = pd.read_csv(published_dir(config) / "strain_prep_v2" / "cells_psa.csv")
    key = lambda a, b: np.round(np.asarray(a, float), 3).astype(str).astype(object) + "_" + np.round(np.asarray(b, float), 3).astype(str)  # noqa: E731
    m = pd.Series(cp["psa"].fillna("").to_numpy(), index=key(cp.lat, cp.lon))
    units = m.reindex(key(lat, lon))
    if units.isna().any() or (units == "").any():
        raise ValueError(f"{int(units.isna().sum() + (units == '').sum())} cells without a PSA")
    return units.to_numpy(dtype=object)


def trailing(series: pd.Series, days: int) -> pd.Series:
    """Trailing ``days``-day mean on a daily index (NaN until ``days`` values exist)."""
    return series.rolling(days, min_periods=days).mean()


def doy_climatology_anomaly(s: pd.Series, window: int = 31) -> pd.Series:
    """Anomaly from the series' own day-of-year mean (all years), smoothed over ``window`` days
    (circular). Feb 29 shares day 60's value via day-of-year on a 366 grid."""
    doy = s.index.dayofyear.to_numpy()
    mean = pd.Series(s.to_numpy(), index=doy).groupby(level=0).mean().reindex(range(1, 367))
    mean = mean.interpolate(limit_direction="both")
    ext = np.r_[mean.to_numpy()[-window:], mean.to_numpy(), mean.to_numpy()[:window]]
    sm = pd.Series(ext).rolling(window, center=True, min_periods=1).mean().to_numpy()[window:-window]
    return pd.Series(s.to_numpy() - sm[doy - 1], index=s.index)


def pl_climatology(high: pd.Series, window: int = 31) -> pd.Series:
    """Calendar-only benchmark for PL >= 4 (6.1): for each day, the share of *other* years at
    PL >= 4 on that day of year, smoothed over ``window`` days."""
    df = pd.DataFrame({"y": high.index.year, "d": high.index.dayofyear, "v": high.to_numpy(float)})
    tab = df.pivot_table(index="y", columns="d", values="v", aggfunc="mean").reindex(columns=range(1, 367))
    tab = tab.T.interpolate(limit_direction="both").T

    def smooth(a):
        ext = np.c_[a[:, -window:], a, a[:, :window]]
        return pd.DataFrame(ext.T).rolling(window, center=True, min_periods=1).mean().to_numpy().T[:, window:-window]
    sm = smooth(tab.to_numpy())
    total, n = np.nansum(sm, axis=0), sm.shape[0]
    yi = pd.Index(tab.index).get_indexer(df["y"])
    own = sm[yi, df["d"].to_numpy() - 1]
    return pd.Series((total[df["d"].to_numpy() - 1] - own) / (n - 1), index=high.index)


# ============================================================================ fire record
def fire_tables(config: dict) -> dict:
    """Observed fire record pieces 5b needs.

    - ``active``: daily active >= 1,000-acre fires, region total, columns low/central/high
      (the prep's containment fills).
    - ``annual_many``: yearly days with >= ``many_fires`` active, per fill.
    - ``discoveries``: (days x PSA) count of >= 1,000-acre fires discovered (unit-level test).
    - ``starts_by_unit``: >= 100-acre fires per PSA, 1992-2014 (denominator of the scales).
    - ``scales``: owner decision P per-unit factors (duration, acres), 1992-2014 only.
    """
    import geopandas as gpd

    from wildfire.milestone2 import published_dir

    si = config["strain_index"]
    prep = published_dir(config) / "strain_prep_v2"
    daily = pd.read_csv(prep / "simultaneous_fires_daily.csv", parse_dates=["date"])
    active = daily[daily.group == "region"].set_index("date")[["low", "central", "high"]]
    psa_daily = pd.read_csv(prep / "simultaneous_fires_daily_psa.csv.gz", parse_dates=["date"])
    annual = pd.read_csv(prep / "simultaneous_fires_annual.csv")
    annual = annual[annual.group == "region"].set_index("year")
    many = annual[[f"days_ge5_{f}" for f in ("low", "central", "high")]]
    many.columns = ["low", "central", "high"]

    name = config["region"]["name"]
    fires = pd.read_parquet(config["paths"]["raw"] / "fpa_fod" / f"fpa_fod_ed7_{name}.parquet")
    fires = fires[fires["FIRE_SIZE"] >= 100].copy()
    fires["psa"] = st.assign_points(fires.LATITUDE.values, fires.LONGITUDE.values,
                                    gpd.read_file(st.psa_path(config)), "PSANationalCode")
    fires["date"] = pd.to_datetime(fires["DISCOVERY_DATE"]).dt.normalize()
    ws = si["weighting_scale"]
    sel = fires.FIRE_YEAR.between(*ws["years"])
    starts = fires[sel].groupby("psa").size()
    acres = fires[sel].groupby("psa")["FIRE_SIZE"].sum()
    fd = psa_daily[psa_daily.date.dt.year.between(*ws["years"])].groupby("group")[ws["duration_fill"]].sum()
    units = sorted(set(starts.index) | set(fd.index))
    scales = {
        "duration": st.unit_fire_scale(fd.reindex(units).fillna(0.0), starts.reindex(units).fillna(0), ws["shrink_starts"]),
        "acres": st.unit_fire_scale(acres.reindex(units).fillna(0.0), starts.reindex(units).fillna(0), ws["shrink_starts"]),
    }
    big = fires[fires.FIRE_SIZE >= si["validation"]["simultaneous_fires"]["min_size_acres"]]
    days = pd.date_range(f"{si['validation']['years'][0]}-01-01", f"{si['validation']['years'][1]}-12-31")
    disc = big.groupby(["date", "psa"]).size().unstack(fill_value=0).reindex(days, fill_value=0)
    return {"active": active, "annual_many": many, "discoveries": disc, "starts_by_unit": starts, "scales": scales}


# ============================================================================ hindcasts
def hindcast(config: dict, out_dir: Path) -> dict[str, Path]:
    """Score gridMET 1991-2024 with 5a's 1992-2014 fits (``H_<ver>``) and the all-years refit
    (``Hall_<ver>``); write each as a daily risk file in 5a's layout. Never overwrites."""
    import joblib

    from wildfire import projections as pj

    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = joblib.load(config["paths"]["models"] / "milestone5a_v1.joblib")
    models = {f"H_{v}": m for v, m in bundle["models_1992_2014"].items()}
    models.update({f"Hall_{v}": m for v, m in bundle["models"].items()})
    paths = {k: out_dir / f"hindcast_{k}.nc" for k in models}
    if all(p.exists() for p in paths.values()):
        return paths
    if any(p.exists() for p in paths.values()):
        raise FileExistsError(f"partial hindcast files in {out_dir}; remove or use a new version")
    ctx = pj.observed_context(config)
    obs_t, obs = pj.obs_cells(config)
    cells = ctx["data"].cells
    scorer = pj.Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
    idx = np.arange(len(cells))
    risk = {}
    for chunk in np.array_split(idx, config["projections"]["cell_chunks"]):
        cols = scorer.features(obs_t, {v: obs[v][:, chunk] for v in obs}, chunk)
        for k, r in scorer.risk(cols, chunk, models).items():
            risk.setdefault(k, np.full((len(obs_t), len(cells)), np.nan, dtype="float32"))[:, chunk] = r
        del cols
    for k, r in risk.items():
        pj.write_risk(paths[k], obs_t, pj.encode_logit(r), cells,
                      {"region": config["region"]["name"], "weather": "gridMET (observed)",
                       "fire_model": f"{k}: {'fitted 1992-2014' if k.startswith('H_') else 'refit 1992-2024'}",
                       "history": "Milestone 5b hindcast, wildfire-risk-v2"})
    return paths


# ============================================================================ bootstrap and statistics
def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3:
        return np.nan
    ra, rb = pd.Series(a[ok]).rank().to_numpy(), pd.Series(b[ok]).rank().to_numpy()
    if ra.std() == 0 or rb.std() == 0:
        return np.nan
    return float(np.corrcoef(ra, rb)[0, 1])


def _auc(score: np.ndarray, y: np.ndarray) -> float:
    """ROC-AUC via ranks (ties get average ranks); NaN if one class is missing."""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    ok = np.isfinite(score)
    score, y = score[ok], y[ok]
    n1, n0 = y.sum(), (~y).sum()
    if n1 == 0 or n0 == 0:
        return np.nan
    r = pd.Series(score).rank().to_numpy()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def year_bootstrap(frame: pd.DataFrame, stat, n_boot: int, rng: np.random.Generator,
                   level: float = 0.90) -> tuple[float, tuple[float, float]]:
    """Point estimate and ``level`` interval of ``stat(frame)``, resampling whole years
    (``frame['year']``) with replacement."""
    est = stat(frame)
    groups = {y: g for y, g in frame.groupby("year")}
    years = np.array(list(groups))
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(years, len(years))
        vals.append(stat(pd.concat([groups[y] for y in pick], ignore_index=True)))
    vals = np.asarray(vals, float)
    vals = vals[np.isfinite(vals)]
    a = (1 - level) / 2
    return est, (float(np.quantile(vals, a)), float(np.quantile(vals, 1 - a))) if len(vals) else (np.nan, np.nan)


def high_from(index: pd.Series, baseline_years: tuple[int, int], q: float) -> pd.Series:
    """High days of a (smoothed) index: at or above its own baseline ``q`` quantile (never 0)."""
    base = index[(index.index.year >= baseline_years[0]) & (index.index.year <= baseline_years[1])].dropna()
    thr = st.high_day_threshold(base.to_numpy(), q)
    return (index >= thr) & index.notna()


# ============================================================================ validation (H only)
def validate(config: dict, res: dict, fires: dict, pl: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Tests 6.1-6.2 for one hindcast run (``res`` = strain.strain_index output), for each of the
    three weightings (decision P) and the plain count (secondary). One row per statistic."""
    si, val = config["strain_index"], config["strain_index"]["validation"]
    nb = val.get("n_boot", 2000)
    grading = val["grading"]
    q = si["high_simultaneity_quantile"]
    base_years = tuple(val.get("hindcast_baseline", [1992, 2020]))
    season = config["region"]["fire_season_months"]
    idx_days = res["index"].index
    full = pd.date_range(idx_days.min(), idx_days.max())
    variants = {"starts": res["index"], **{k: v["index"] for k, v in res["scaled"].items()},
                "count": res["count"].astype(float)}
    plv = pl.set_index("date")["pl"].reindex(full)
    pl4 = (plv >= 4)
    clim = pl_climatology(pl4)
    rows = []

    def add(test, weighting, smoothing, fill, years, stat_name, value, interval, no_skill, bands, n):
        v = st.validation_verdict(value, interval, no_skill, tuple(bands))
        rows.append({"test": test, "weighting": weighting, "smoothing_days": smoothing, "fill": fill,
                     "years": years, "statistic": stat_name, "n": n, **v})

    for wname, raw in variants.items():
        raw = raw.reindex(full)
        for sm in (7, 1, 14):
            ix = trailing(raw, sm) if sm > 1 else raw
            high = high_from(ix, base_years, q)
            yearly_high = high.groupby(high.index.year).sum()
            # ---- 6.1 national PL: annual
            pl_days = pl4.groupby(pl4.index.year).sum()
            fr = pd.DataFrame({"year": yearly_high.index, "a": yearly_high.to_numpy(),
                               "b": pl_days.reindex(yearly_high.index).to_numpy()})
            est, ci = year_bootstrap(fr, lambda f: _spearman(f.a, f.b), nb, rng)
            add("pl_annual", wname, sm, "n/a", "1992-2024", "spearman", est, ci, 0.0, grading["spearman"], len(fr))
            # ---- 6.1 national PL: daily AUC gain over the calendar benchmark
            d = pd.DataFrame({"year": full.year, "x": ix.to_numpy(), "c": clim.to_numpy(), "y": pl4.to_numpy()}).dropna()

            def gain(f):
                return _auc(f.x, f.y) - _auc(f.c, f.y)
            est, ci = year_bootstrap(d, gain, nb, rng)
            add("pl_daily", wname, sm, "n/a", "1992-2024", "auc_gain", est, ci, 0.0, grading["auc_gain"], len(d))
            # ---- 6.2 observed simultaneous fires
            xa = doy_climatology_anomaly(ix.dropna()).reindex(full)
            for fill in ("low", "central", "high"):
                act = fires["active"][fill].reindex(full)
                ya = doy_climatology_anomaly(act.dropna()).reindex(full)
                for label, (y0, y1) in (("2015-2024", (2015, 2024)), ("1992-2014 in-sample", (1992, 2014))):
                    s = (full.year >= y0) & (full.year <= y1) & full.month.isin(season)
                    f = pd.DataFrame({"year": full.year[s], "a": xa[s].to_numpy(), "b": ya[s].to_numpy()}).dropna()
                    est, ci = year_bootstrap(f, lambda g: _spearman(g.a, g.b), nb, rng)
                    add("fires_daily", wname, sm, fill, label, "spearman", est, ci, 0.0, grading["spearman"], len(f))
                    if sm == 7:
                        yh = yearly_high.loc[y0:y1]
                        f2 = pd.DataFrame({"year": yh.index, "a": yh.to_numpy(),
                                           "b": fires["annual_many"][fill].reindex(yh.index).to_numpy()})
                        est = _spearman(f2.a, f2.b)
                        rows.append({"test": "fires_annual", "weighting": wname, "smoothing_days": sm, "fill": fill,
                                     "years": label, "statistic": "spearman (indicative, not pass/fail)", "n": len(f2),
                                     "value": est, "interval_low": np.nan, "interval_high": np.nan,
                                     "passes": np.nan, "grade": st.grade(est, tuple(grading["spearman"])), "validated": np.nan})
    # ---- 6.2 unit level (secondary): PSA extreme in trailing 7 days vs a >= 1,000-acre
    # discovery in that PSA in the next 7 days
    ext = res["extreme"].copy()
    ext.index = idx_days
    ext = ext.reindex(full).fillna(False).astype(float)
    disc = fires["discoveries"].reindex(full, fill_value=0)
    past = ext.rolling(7, min_periods=1).max()
    fut = disc[::-1].rolling(7, min_periods=1).sum()[::-1].shift(-1).fillna(0) > 0
    units = [u for u in past.columns if u in fut.columns] + [u for u in past.columns if u not in fut.columns]
    futu = fut.reindex(columns=units, fill_value=False)
    s = (full.year >= 2015) & (full.year <= 2024) & full.month.isin(season)
    long = pd.DataFrame({"year": np.repeat(full.year[s], len(units)),
                         "x": past.loc[s, units].to_numpy().ravel(),
                         "y": futu.loc[s, units].to_numpy().ravel()})
    est, ci = year_bootstrap(long, lambda f: _auc(f.x, f.y), min(nb, 500), rng)
    add("unit_auc", "starts", 7, "n/a", "2015-2024", "auc", est, ci, 0.5, grading["auc"], len(long))
    return pd.DataFrame(rows)


# ============================================================================ realism (6.3)
def yearly_realism_stats(res: dict, years: tuple[int, int], core) -> pd.DataFrame:
    """Per year: share of days with >= 25 % and >= 50 % of PSAs extreme (b), core season
    length and longest run of high days (d)."""
    ext = res["extreme"]
    t = res["index"].index
    share = ext.to_numpy().mean(axis=1)
    df = pd.DataFrame({"year": t.year, "ge25": share >= 0.25, "ge50": share >= 0.5})
    df = df[(df.year >= years[0]) & (df.year <= years[1])]
    out = df.groupby("year")[["ge25", "ge50"]].mean()
    se = res["season"].set_index("year").loc[years[0]:years[1], ["core_span_days", "longest_run_days", "high_days"]]
    return out.join(se)


def realism(model_stats: pd.DataFrame, hind_stats: pd.DataFrame, cfg: dict, rng) -> pd.DataFrame:
    rows = []
    for c in ("ge25", "ge50", "core_span_days", "longest_run_days"):
        r = st.realism_flag(model_stats[c].to_numpy(), hind_stats[c].to_numpy(), cfg["level"], cfg["n_boot"], rng)
        rows.append({"statistic": c, "model_mean": float(np.nanmean(model_stats[c])),
                     "hindcast_mean": float(np.nanmean(hind_stats[c])), **r})
    return pd.DataFrame(rows)


# ============================================================================ projected runs
def run_summary(res: dict, run: dict, baseline_years: tuple[int, int], si: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-year table for one run (all index variants) and high days by month per year.

    Variants: ``starts`` (headline, decision N), ``duration`` and ``acres`` (decision P),
    ``count`` (plain count of extreme units), and ``reweighted_<period>`` (weights re-estimated
    from that future period; high days against the re-weighted index's own baseline threshold).
    """
    rows = []
    t = res["index"].index
    variants = {"starts": res["season"], "count": res["count_season"],
                **{k: v["season"] for k, v in res["scaled"].items()}}
    base = st.baseline_mask(t, baseline_years)
    core = tuple(si["season_core_fraction"])
    for name, ai in res["alt_index"].items():
        h = st.high_day_threshold(ai.to_numpy()[base], si["high_simultaneity_quantile"])
        variants[f"reweighted_{name}"] = st.season_summary(t, ai.to_numpy() >= h, core)
    for name, sea in variants.items():
        rows.append(sea.assign(index_variant=name, **run))
    yr = pd.DataFrame({"year": t.year, "month": t.month,
                       "high": res["index"].to_numpy() >= res["high_threshold"]})
    by_month = yr.groupby(["year", "month"]).high.sum().rename("high_days").reset_index().assign(**run)
    tot = res["regional_total"]
    extra = pd.DataFrame({"year": t.year, "total": tot.to_numpy()}).groupby("year").total.sum().rename("expected_starts")
    out = pd.concat(rows, ignore_index=True).merge(extra.reset_index(), on="year", how="left")
    return out, by_month


def change_table(y: pd.DataFrame, gwl: pd.DataFrame, baseline: tuple[int, int]) -> pd.DataFrame:
    """Per run: strain statistics in each window vs the run's own baseline years (yearly means)."""
    b0, b1 = baseline
    stats = ["high_days", "core_span_days", "longest_run_days"]
    keys = ["climate_model", "scenario", "method", "version", "index_variant"]
    rows = []
    for k, g in y.groupby(keys):
        g = g.set_index("year")
        base = g.loc[b0:b1]
        run = dict(zip(keys, k))
        windows = [("mid_century", k[1], 2041, 2070), ("late_century", k[1], 2071, 2100)]
        for _, w in gwl[(gwl.climate_model == k[0]) & (gwl.scenario == k[1])].iterrows():
            windows.append((f"GWL {w['warming_level']:.1f}C", "both", int(w["start_year"]), int(w["end_year"])))
        for name, scen, y0, y1 in windows:
            f = g.loc[y0:y1]
            row = {**run, "window": name, "window_scenario": scen, "years": f"{y0}-{y1}"}
            for s_ in stats:
                row[f"{s_}_base"] = float(base[s_].mean())
                row[f"{s_}_future"] = float(f[s_].mean())
                row[f"{s_}_change"] = row[f"{s_}_future"] - row[f"{s_}_base"]
            row["expected_starts_ratio"] = float(f["expected_starts"].mean() / base["expected_starts"].mean())
            rows.append(row)
    return pd.DataFrame(rows)

