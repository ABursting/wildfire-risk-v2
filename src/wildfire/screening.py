"""Milestone 13, step 2: screen candidate climate models on their 1991-2014 runs only.

Rules and limits: docs/analysis/m13_model_selection.md, written before any candidate was downloaded;
the numbers live in config/profiles/milestone13_screen.yaml. The question is "is this model clearly
worse than the six already in use?", not "is it good?".

For each region and model:
1. check the files (all there, no missing days, expected units) and audit them;
2. clean and bias-correct exactly as for the current six: QDM in California; QDM and the pooled
   rain-preserving hybrid in the Southeast (MBCn alongside, only for Milestone 6's original checks);
3. score with both fire-model versions;
4. measure the same statistics as Milestones 2, 5a, 5b and 6, against observed weather (gridMET).

``measure_region`` writes one table of statistics per model; ``evaluate`` and ``verdicts`` only compare
those numbers with the limits, so they can be tested without climate data.
"""
from __future__ import annotations

import logging
import multiprocessing
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from wildfire import download as dl
from wildfire import hybrid as hy
from wildfire import milestone2 as m2
from wildfire import projections as pj
from wildfire import strain as st
from wildfire import strain_run as sr

log = logging.getLogger(__name__)

RAW_UNITS = {"tasmax": "K", "tasmin": "K", "hurs": "%", "pr": "kg m-2 s-1", "sfcWind": "m s-1"}
SUMMER = [5, 6, 7, 8, 9]                  # Southeast summer, as in the Milestone 6 checks
VERSIONS = ["tfree", "tcons"]


# ============================================================================ 1. files
def audit_files(config: dict, model: str) -> pd.DataFrame:
    """One row per variable: files, days, calendar, units, NaN %, min / median / max (whole box).
    ``problems`` is empty when the files are complete."""
    y0, y1 = config["climate"]["years"]["historical"]
    rows = []
    for var in config["climate"]["variables"]:
        files = sorted((config["paths"]["raw"] / "nex_gddp" / model / "historical" / var).glob("*.nc"))
        problems, parts, units, cal, days = [], [], set(), set(), 0
        years = [int(f.stem.split("_")[-2]) for f in files]
        if years != list(range(y0, y1 + 1)):
            problems.append(f"years {years[:1]}-{years[-1:]} ({len(years)} files)")
        for f, y in zip(files, years):
            if not dl.is_verified(f):
                problems.append(f"{f.name}: checksum")
            with xr.open_dataset(f, decode_times=dl.CFTIME) as ds:
                da = ds[var].load()
            t = da["time"].values
            cal.add(t[0].calendar)
            units.add(da.attrs.get("units", ""))
            want = xr.date_range(f"{y}-01-01", f"{y}-12-31", freq="D", calendar=t[0].calendar, use_cftime=True)
            if [(d.month, d.day) for d in t] != [(d.month, d.day) for d in want] or {d.year for d in t} != {y}:
                problems.append(f"{y}: missing or repeated days")
            days += len(t)
            parts.append(da.values)
        if units != {RAW_UNITS[var]}:
            problems.append(f"units {sorted(units)}")
        x = np.concatenate(parts) if parts else np.array([np.nan])
        rows.append({"model": model, "scenario": "historical", "variable": var, "files": len(files),
                     "shape": str(x.shape), "time_start": f"{years[0]}-01-01" if years else "",
                     "time_end": f"{years[-1]}-12-31" if years else "", "days": days,
                     "calendar": ";".join(sorted(cal)), "units": ";".join(sorted(units)),
                     **dl.summarize(x), "problems": "; ".join(problems)})
    return pd.DataFrame(rows)


def cleaned_shares(counts: dict) -> dict:
    """Share of each variable's values masked or clipped by cleaning (kept record heat not counted)."""
    fixed = {"tasmax": "tasmax_temp_spikes_masked", "tasmin": "tasmin_temp_spikes_masked",
             "hurs": "hurs_hurs_clipped", "pr": "pr_pr_masked"}
    return {v: counts.get(k, 0) / counts[f"{v}_values"] for v, k in fixed.items()}


# ============================================================================ 2. statistics
def dry_wet_contrast(d: dict, t, var: str) -> float:
    """Median over cells and months of (dry-day mean - wet-day mean), 1992-2014."""
    y, m = pj._years(t), pj._months(t)
    out = []
    for mo in range(1, 13):
        s = (y >= 1992) & (y <= 2014) & (m == mo)
        x, wet = d[var][s], d["pr"][s] >= 1
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            out.append(np.nanmean(np.where(~wet, x, np.nan), 0) - np.nanmean(np.where(wet, x, np.nan), 0))
    return float(np.nanmedian(np.array(out)))


def weather_stats(d: dict, t, months_sel, tag: str) -> dict:
    """Milestone 6 weather checks: the heat / dry-air link (B), VPD persistence (P1) and the spread
    of 30-day VPD (P2), as anomalies from each cell's calendar-month mean, 1992-2014."""
    y, m = pj._years(t), pj._months(t)
    s = (y >= 1992) & (y <= 2014) & np.isin(m, months_sel)
    an = {v: m2._anomalies(d[v], m) for v in ("tmax", "vpd")}
    a, lag1 = an["vpd"], []
    for c in range(a.shape[1]):
        x0, x1 = a[:-1, c][s[1:]], a[1:, c][s[1:]]
        ok = np.isfinite(x0) & np.isfinite(x1)
        if ok.sum() > 30:
            lag1.append(np.corrcoef(x0[ok], x1[ok])[0, 1])
    v30 = pd.DataFrame(d["vpd"]).rolling(30, min_periods=30).mean().to_numpy()
    with np.errstate(all="ignore"):
        sd30 = float(np.nanmedian(np.nanstd(m2._anomalies(v30, m)[s], axis=0)))
    return {f"link_{tag}": m2._spearman_by_cell(an["tmax"][s], an["vpd"][s]),
            f"lag1_vpd_{tag}": float(np.nanmedian(lag1)), f"sd_vpd30_{tag}": sd30}


def cluster_p99(config: dict, t, risk: np.ndarray) -> float:
    """Cells above their own 95th percentile at once, on the 99th-percentile fire-season day of
    1993-2014 (``projections.clustering_check``)."""
    y = pj._years(t)
    x = risk[(y >= 1993) & (y <= 2014) & np.isin(pj._months(t), config["region"]["fire_season_months"])]
    with np.errstate(invalid="ignore"):
        c = (x > np.nanpercentile(x, config["projections"]["extreme_percentile"], axis=0)).sum(1)
    return float(np.percentile(c, 99))


def season_mean(config: dict, t, risk: np.ndarray) -> float:
    y = pj._years(t)
    x = risk[(y >= 1992) & (y <= 2014) & np.isin(pj._months(t), config["region"]["fire_season_months"])]
    return float(np.nanmean(np.nanmean(x, axis=1)))


def dependence(config: dict, d: dict, t) -> dict:
    """Milestone 2's persistence and year-to-year statistics, on (days, cells) arrays."""
    ds = xr.Dataset({v: pj._da(d[v], t) for v in m2.BASE_VARS})
    return m2.dependence_stats(ds, config, np.ones(d["vpd"].shape[1], dtype=bool))


def risk_for(config: dict, scorer, t, base: dict, models: dict) -> dict:
    """Raw risk (days, cells) for each fire-model version."""
    n = base["vpd"].shape[1]
    out = {k: np.full((len(t), n), np.nan, dtype="float32") for k in models}
    for chunk in np.array_split(np.arange(n), config["projections"]["cell_chunks"]):
        cols = scorer.features(t, {v: base[v][:, chunk] for v in pj.VARS}, chunk)
        for k, r in scorer.risk(cols, chunk, models).items():
            out[k][:, chunk] = r
        del cols
    return out


# ============================================================================ 3. one region
class Reference:
    """Everything that comes from observed weather: loaded once, used for every model."""

    def __init__(self, config: dict):
        import joblib

        self.config = config
        self.bundle = joblib.load(config["paths"]["models"] / f"{config['identity_check']['fire_model']}.joblib")
        ctx = pj.observed_context(config)
        ctx["data"].columns.clear()                        # ~2 GB in the Southeast, not needed here
        cells = ctx["data"].cells
        self.scorer = pj.Scorer(config, self.bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
        t, o = pj.obs_cells(config)
        self.span = tuple(config["periods"]["bias_adjust_overlap"])
        sel = (pj._years(t) >= self.span[0]) & (pj._years(t) <= self.span[1])
        self.t, self.obs = t[sel], {v: a[sel] for v, a in o.items()}
        self.units = sr.cell_units(config, cells["lat"].to_numpy(), cells["lon"].to_numpy())
        self.scales = sr.fire_tables(config)["scales"]
        self.risk = risk_for(config, self.scorer, self.t, self.obs, self.bundle["models"])
        si = config["strain_index"]
        self.realism = {}
        for ver, r in self.risk.items():
            res = st.strain_index(r, self.t, self.units, si, (1992, 2014), unit_scales=self.scales)
            self.realism[ver] = sr.yearly_realism_stats(res, (1992, 2014), tuple(si["season_core_fraction"]))


def risk_rows(ref: Reference, model: str, method: str, t, risk: dict) -> tuple[list, list]:
    """Clustering, fire-season risk and strain realism for one model's risk (both versions)."""
    config, si = ref.config, ref.config["strain_index"]
    rows, real = [], []
    for ver, r in risk.items():
        rows += [(model, method, ver, "cluster_p99", cluster_p99(config, t, r)),
                 (model, method, ver, "season_mean", season_mean(config, t, r))]
        # a fresh generator per series, so a result doesn't depend on which models ran before it
        rng = np.random.default_rng(config["model"]["random_state"])
        res = st.strain_index(r, pj.to_datetime(t), ref.units, si, ref.span, unit_scales=ref.scales)
        ms = sr.yearly_realism_stats(res, (1992, 2014), tuple(si["season_core_fraction"]))
        q = sr.realism(ms, ref.realism[ver], si["validation"]["realism"], rng)
        real.append(q.assign(model=model, method=method, version=ver))
        rows.append((model, method, ver, "strain_flags", float(q["flagged"].sum())))
    return rows, real


def measure_model(ref: Reference, model: str) -> dict:
    """All statistics for one model: tables ``stats`` (long), ``files``, ``realism``, ``seasonal``."""
    t0, config = time.time(), ref.config
    southeast = "hybrid" in config["screening"]["scored_methods"]
    files = audit_files(config, model)
    rows = [(model, "files", "", "files", float(files["files"].sum())),
            (model, "files", "", "file_problems", float((files["problems"] != "").sum()))]
    t, raw, counts = pj.nex_cells(config, model, "historical", ref.span)
    rows += [(model, "files", v, "cleaned_share", s) for v, s in cleaned_shares(counts).items()]
    q, _ = pj.qdm(ref.t, ref.obs, t, raw, [])
    del raw
    methods = {"qdm": q}
    if southeast:
        pc = config["projections"]
        methods["mbcn"], _ = mbcn_in_chunks(config, ref, t, q)
        months = {"obs": pj._months(ref.t), "hist": pj._months(t), "blocks": []}

        def hybrid_piece(cells):
            st = {}
            h, _ = hy.apply_hybrid(
                {v: ref.obs[v][:, cells] for v in pj.VARS}, {v: q[v][:, cells] for v in pj.VARS}, [], months,
                n_iter=pc["mbcn"]["n_iter"], seed=config["model"]["random_state"], pooled=pc["hybrid"]["pooled"],
                wet_mm=pc["hybrid"]["wet_mm"], min_group=pc["hybrid"]["min_group"], stats=st,
                first_cell=int(cells[0]))
            return h, st
        pieces = np.array_split(np.arange(q["vpd"].shape[1]), 20)
        methods["hybrid"], notes = in_pieces(hybrid_piece, pieces, q, config["screening"]["workers"]["hybrid"])
        rows.append((model, "hybrid", "", "rain_identical",
                     float(np.array_equal(methods["hybrid"]["pr"], q["pr"], equal_nan=True))))
        rows += [(model, "hybrid", "", k, float(v)) for k, v in notes.items()]
    log.info("%s: corrected (%.1f min)", model, (time.time() - t0) / 60)
    real, risk = [], {}
    for name, d in methods.items():
        rows += [(model, name, "", "impossible_days", hy.impossible_days(d)),
                 *[(model, name, "", f"contrast_{v}", dry_wet_contrast(d, t, v)) for v in ("vpd", "tmax")]]
        w = weather_stats(d, t, config["region"]["fire_season_months"], "season")
        if southeast:
            w |= weather_stats(d, t, SUMMER, "summer")
        rows += [(model, name, "", k, v) for k, v in w.items()]
        if name == "qdm":
            dep = dependence(config, d, t)
            rows += [(model, name, "", "lag1_vpd", dep["lag1_autocorr_vpd"]),
                     (model, name, "", "interannual_sd_vpd", dep["interannual_sd_season_vpd"])]
        risk[name] = risk_for(config, ref.scorer, t, d, ref.bundle["models"])
        a, b = risk_rows(ref, model, name, t, risk[name])
        rows, real = rows + a, real + b
    hist = pj.historical_check(config, ref.t, ref.risk, {model: {(n, v): (t, r) for n, by in risk.items()
                                                                 for v, r in by.items()}})
    for _, h in hist[hist["climate_model"] == model].iterrows():
        rows += [(model, h["method"], h["version"], s, h[s]) for s in ("p90", "extreme_cells_mean")]
    log.info("%s: done (%.1f min)", model, (time.time() - t0) / 60)
    return {"stats": pd.DataFrame(rows, columns=["model", "method", "version", "stat", "value"]),
            "files": files, "realism": pd.concat(real, ignore_index=True), "seasonal": hist}


_piece = None      # the function the worker processes run; set just before they start, so they inherit it


def _run_piece(cells):
    return _piece(cells)


def in_pieces(piece, chunks: list, like: dict, workers: int) -> tuple[dict, dict]:
    """Run ``piece(cells) -> (arrays, counts)`` on groups of cells in ``workers`` processes and put
    the arrays back together. Forked workers share the parent's memory instead of copying it."""
    global _piece
    out, counts, _piece = {v: like[v].copy() for v in pj.VARS}, {}, piece
    try:
        with multiprocessing.get_context("fork").Pool(workers) as pool:
            for cells, (h, st) in zip(chunks, pool.imap(_run_piece, chunks)):
                for v in pj.VARS:
                    out[v][:, cells] = h[v]
                for k, n in st.items():
                    counts[k] = counts.get(k, 0) + n
    finally:
        _piece = None
    return out, counts


def mbcn_in_chunks(config: dict, ref: Reference, t, q: dict) -> tuple[dict, dict]:
    """MBCn in the region's usual cell groups (memory). Only for Milestone 6's original checks."""
    def piece(cells):
        stats = {}
        sub = lambda d: {v: d[v][:, cells] for v in pj.VARS}  # noqa: E731
        h, _ = pj.apply_mbcn(config, ref.t, sub(ref.obs), t, sub(q), [], [], stats)
        return h, stats
    chunks = np.array_split(np.arange(q["vpd"].shape[1]), config["projections"]["cell_chunks"])
    return in_pieces(piece, chunks, q, config["screening"]["workers"]["mbcn"])


def observed_stats(ref: Reference) -> pd.DataFrame:
    """The same statistics for observed weather: what every model is compared with."""
    config, rows = ref.config, []
    for v in ("vpd", "tmax"):
        rows.append(("gridMET", "obs", "", f"contrast_{v}", dry_wet_contrast(ref.obs, ref.t, v)))
    w = weather_stats(ref.obs, ref.t, config["region"]["fire_season_months"], "season")
    w |= weather_stats(ref.obs, ref.t, SUMMER, "summer")
    dep = dependence(config, ref.obs, ref.t)
    w |= {"lag1_vpd": dep["lag1_autocorr_vpd"], "interannual_sd_vpd": dep["interannual_sd_season_vpd"]}
    rows += [("gridMET", "obs", "", k, v) for k, v in w.items()]
    hist = pj.historical_check(config, ref.t, ref.risk, {})
    for ver, r in ref.risk.items():
        h = hist[(hist["climate_model"] == "gridMET") & (hist["version"] == ver)].iloc[0]
        rows += [("gridMET", "obs", ver, "cluster_p99", cluster_p99(config, ref.t, r)),
                 ("gridMET", "obs", ver, "season_mean", season_mean(config, ref.t, r)),
                 ("gridMET", "obs", ver, "p90", h["p90"]),
                 ("gridMET", "obs", ver, "extreme_cells_mean", h["extreme_cells_mean"])]
    return pd.DataFrame(rows, columns=["model", "method", "version", "stat", "value"])


TABLES = ["stats", "files", "realism", "seasonal"]


def screen_region(config: dict, models: list[str], out: Path) -> None:
    """Measure ``models`` in one region; one set of tables per model, never overwritten."""
    from wildfire import runs

    region = config["region"]["name"]
    config["screening"]["scored_methods"] = scored_methods(config)
    runs.refuse_overwrite(out, [f"{m}_{t}.csv" for m in models for t in TABLES])
    out.mkdir(parents=True, exist_ok=True)
    ref = Reference(config)
    obs = observed_stats(ref).assign(region=region)
    obs_file = out / "gridMET_stats.csv"
    if obs_file.exists():
        old = pd.read_csv(obs_file, keep_default_na=False)
        if not np.allclose(old["value"], obs["value"], rtol=1e-6):
            raise ValueError(f"{obs_file} differs from this run's observed statistics")
    else:
        obs.to_csv(obs_file, index=False)
    for m in models:
        res = measure_model(ref, m)
        for name in TABLES:
            df = res[name] if "region" in res[name] else res[name].assign(region=region)
            df.to_csv(out / f"{m}_{name}.csv", index=False)
        log.info("%s %s files:\n%s", region, m, res["files"].drop(columns=["model", "scenario"]).to_string())


def scored_methods(config: dict) -> list[str]:
    """The correction each region's headline results use: the hybrid where it was adopted."""
    return ["qdm", "hybrid"] if config["projections"]["hybrid"]["pooled"] else ["qdm"]


def read_stats(folder: Path, models: list[str]) -> pd.DataFrame:
    return pd.concat([pd.read_csv(folder / f"{m}_stats.csv", keep_default_na=False) for m in ["gridMET", *models]],
                     ignore_index=True)


# ============================================================================ 4. limits and verdicts
# How each scored statistic is compared with observed weather.
_DIFFERENCE = {"lag1_vpd", "lag1_vpd_season", "lag1_vpd_summer"}
_QDM_ONLY = {"lag1_vpd", "interannual_sd_vpd"}


def evaluate(stats: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Compare every model's statistics with the limits. One row per model, region, check (and
    fire-model version). ``missed`` means outside the limit. A missing number is an error."""
    s = stats.set_index(["region", "model", "method", "version", "stat"])["value"].astype(float)
    if s.index.duplicated().any():
        raise ValueError("repeated statistics")
    mp, rows = cfg["must_pass"], []

    def add(region, model, check, kind, what, version, value, limit, missed):
        if value is None or not np.isfinite(value):
            raise ValueError(f"{region} {model} {check}: no number to judge")
        rows.append({"region": region, "model": model, "check": check, "kind": kind, "what": what,
                     "version": version, "value": value, "limit": limit, "missed": bool(missed)})

    for region in dict.fromkeys(stats["region"]):
        main = "hybrid" if region == "southeast" else "qdm"
        for model in [m for m in dict.fromkeys(stats["model"]) if m != "gridMET"]:
            g = lambda method, version, stat: s.loc[(region, model, method, version, stat)]  # noqa: E731,B023
            o = lambda version, stat: s.loc[(region, "gridMET", "obs", version, stat)]  # noqa: E731,B023
            n, bad = g("files", "", "files"), g("files", "", "file_problems")
            add(region, model, "files", "must", "Files complete, no missing days, expected units", "", n,
                mp["files_per_region"], n != mp["files_per_region"] or bad > 0)
            share = max(g("files", v, "cleaned_share") for v in ("tasmax", "tasmin", "hurs", "pr"))
            add(region, model, "cleaning", "must", "Largest share of values masked or clipped", "", share,
                mp["cleaned_share_max"], share > mp["cleaned_share_max"])
            imp = g(main, "", "impossible_days")
            add(region, model, "impossible days", "must", "Share of cell-days with tmin > tmax", "", imp,
                mp["impossible_days_max"], imp > mp["impossible_days_max"])
            if region == "southeast":
                same = g("hybrid", "", "rain_identical")
                add(region, model, "A", "must", "Rain identical to QDM", "", same, 1, same != 1)
                closed = ((g("hybrid", "", "link_season") - g("qdm", "", "link_season"))
                          / (o("", "link_season") - g("qdm", "", "link_season")))
                add(region, model, "B", "must", "Share of the heat / dry-air gap closed", "", closed,
                    mp["b_gap_closed_min"], closed < mp["b_gap_closed_min"])
            for check, c in cfg["scored"][region].items():
                stat = c["stat"]
                if c["sense"] == "flags":
                    f = [g(main, v, stat) > 0 for v in VERSIONS]
                    add(region, model, check, "scored", c["what"], "both", float(sum(f)), 1, all(f))
                    continue
                by_version = isinstance(c["limit"], list)
                for i, v in enumerate(VERSIONS if by_version else [""]):
                    lim = c["limit"][i] if by_version else c["limit"]
                    if stat == "cluster_vs_qdm":
                        x = np.log(g("hybrid", v, "cluster_p99") / g("qdm", v, "cluster_p99"))
                    else:
                        method = "qdm" if stat in _QDM_ONLY else main
                        a, b = g(method, v, stat), o(v, stat)
                        x = a - b if stat in _DIFFERENCE else np.log(a / b)
                    add(region, model, check, "scored", c["what"], v, float(x), lim,
                        x < lim if c["sense"] == "min" else abs(x) > lim)
    return pd.DataFrame(rows)


def verdicts(checks: pd.DataFrame, pairs, regions) -> pd.DataFrame:
    """Pass / Borderline / Fail for each model across all ``regions`` (both are required).
    A check missed in both fire-model versions counts once."""
    rows = []
    for model, g in checks.groupby("model", sort=False):
        absent = set(regions) - set(g["region"])
        if absent or len(regions) < 2:
            raise ValueError(f"{model}: a verdict needs both regions (missing {sorted(absent)})")
        must = g[(g["kind"] == "must") & g["missed"]]
        miss = list(dict.fromkeys(g.loc[(g["kind"] == "scored") & g["missed"], "check"]))
        one_pair = len(miss) == 2 and any(set(miss) == set(p) for p in pairs)
        result = ("Fail" if len(must) else "Pass" if not miss
                  else "Borderline" if len(miss) == 1 or one_pair else "Fail")
        rows.append({"model": model, "result": result, "scored_checks_missed": len(miss), "missed": ";".join(miss),
                     "must_pass_failed": ";".join(f"{r.region}:{r.check}" for r in must.itertuples())})
    return pd.DataFrame(rows)


def group_checks(stats: pd.DataFrame, region: str = "southeast") -> pd.DataFrame:
    """Milestone 6's original checks, which judge a *group* of models by its median
    (docs/analysis/m6_hybrid_design.md). Reported only: they never decide whether one model passes.
    Check D's "at most 2 of 12" is kept as the same share, one flag in six comparisons."""
    s = stats[(stats["region"] == region) & (stats["method"] != "files")]
    obs = s[s["method"] == "obs"].set_index(["version", "stat"])["value"].astype(float)
    w = s[s["method"] != "obs"].pivot(index="model", columns=["method", "version", "stat"], values="value").astype(float)
    rows = []

    def add(check, value, limit, ok, note=""):
        rows.append({"check": check, "models": len(w), "value": float(value), "limit": float(limit),
                     "within": bool(ok), "note": note})

    def paired(check, change):
        hyb, half = change("hybrid").median(), 0.5 * change("mbcn").median()
        add(check, hyb, half, half >= 0 or hyb >= half, "MBCn shows no loss: passes automatically" if half >= 0 else "")

    for v in VERSIONS:
        paired(f"C ({v})", lambda m, v=v: np.log(w[(m, v, "cluster_p99")] / w[("qdm", v, "cluster_p99")]))
    paired("P1", lambda m: w[(m, "", "lag1_vpd_season")] - w[("qdm", "", "lag1_vpd_season")])
    paired("P2", lambda m: w[(m, "", "sd_vpd30_season")] - w[("qdm", "", "sd_vpd30_season")])
    flagged = sum(int((w[("hybrid", v, "strain_flags")] > 0).sum()) for v in VERSIONS)
    add("D", flagged, 2 * len(w) / 6, flagged <= 2 * len(w) / 6, f"of {2 * len(w)} comparisons")
    err = {m: np.log(w[(m, "tfree", "season_mean")] / obs[("tfree", "season_mean")]).abs().median()
           for m in ("qdm", "mbcn", "hybrid")}
    limit = min(err["qdm"], err["mbcn"]) + 0.042     # gridMET odd/even noise floor, Milestone 6
    add("E", err["hybrid"], limit, err["hybrid"] <= limit)
    return pd.DataFrame(rows)
