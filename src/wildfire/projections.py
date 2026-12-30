"""Milestone 5a: projections of daily large-fire-start risk under climate change.

Entry point: ``scripts/projections.py --region <name> --steps ...``. Steps:

1. ``train``: refit the projection models on all fire years (1992-2024) with the same settings
   as before, in two versions (owner decision J): temperature free (primary) and temperature
   constrained. California uses the ``main`` inputs, the Southeast ``main_gsi`` (decision K).
   Projections use RAW scores (decision G), so this refit needs no calibration period; present-
   day probabilities still come from the 1992-2014 models calibrated on 2015-2019.
2. ``project``: for each climate model, bias-adjust its weather onto gridMET (QDM for every
   variable incl. minimum temperature, decision K; plus MBCn in the Southeast, decision I),
   compute the same features, express them against the OBSERVED training normals, score every
   day 1991-2100 under ssp245 and ssp585, and save:
   - daily raw risk per cell (``risk_<model>_<scenario>_<method>_<version>.nc``) for 5b;
   - per-cell yearly summaries (risk, season length, extreme days, VPD, rain channels, novelty);
   - the 1991-2014 historical-run diagnostics (risk distribution, seasonal cycle, counts of
     cells at extreme risk) next to the same model driven by gridMET.
3. ``summarize``: changes relative to each climate model's own 1991-2020 baseline by global
   warming level (decision E) and by period, plus the MBCn trigger check and per-cell maps.

Starts only (owner decision L): fire size is not projected, because weather does not explain
California's rise in big-fire share (``docs/VALIDATION.md`` section 5).
"""

from __future__ import annotations

import logging
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xarray as xr

from wildfire import bias, clean, hybrid, mbcn, phenology
from wildfire import dataset as dsm
from wildfire import features as ft
from wildfire import milestone4 as m4
from wildfire import train as tr
from wildfire.config import REPO_ROOT
from wildfire.milestone2 import load_gridmet, pr_caps, published_dir, region_mask, versioned_path
from wildfire.parallel import fork_map

log = logging.getLogger(__name__)

VARS = ["tmax", "tmin", "pr", "vpd", "wind"]          # bias-adjusted base variables
VERSIONS = {"tfree": "hgb", "tcons": "hgb_tempc"}       # decision J: temperature free / constrained
LOGIT_SCALE = 0.0005                                     # int16 storage of logit(risk)
INT16_FILL = -32768


# ============================================================================ 1. training
def feature_set(config: dict) -> str:
    return config["projections"]["feature_set"]


def train_projection_models(config: dict) -> tuple[dict, pd.DataFrame]:
    """Fit temperature-free and temperature-constrained HGB on (a) all years 1992-2024 (the
    projection models) and (b) 1992-2014 only (for comparison with Milestone 4), and run the
    Milestone 4 warming test on both. Returns (bundle, warming table)."""
    mcfg = config["model"]
    fs = feature_set(config)
    data = dsm.load_region(config, greenup=True)
    frac = mcfg["negative_sample_fraction"]
    parts = [dsm.table(data, p, "main_gsi", neg_fraction=frac, seed=mcfg["random_state"] + i)
             for i, p in enumerate(("train", "validate", "test"))]
    X_all = pd.concat([p[0] for p in parts], ignore_index=True)
    m_all = pd.concat([p[1] for p in parts], ignore_index=True)
    X_tr, m_tr = parts[0]
    cols = dsm.FEATURE_SETS[fs]
    medians_all = X_all.median()
    medians_tr = X_tr.median()
    fitted, info = {}, []
    for span, X, meta, med in (("1992-2024", X_all, m_all, medians_all), ("1992-2014", X_tr, m_tr, medians_tr)):
        Xi = tr.impute(X, med)
        for ver, kind in VERSIONS.items():
            model = tr.fit_model(tr.make_model(kind, cols, mcfg), Xi[cols], meta["start"].to_numpy(),
                                 meta["weight"].to_numpy())
            fitted[f"{ver}_{span}"] = (model, cols)
            info.append({"version": ver, "years": span, "rows": len(Xi), "positives": int(meta["start"].sum()),
                         "iterations": int(getattr(model, "n_iter_", -1))})
            log.info("fitted %s %s (%d rows, %d iterations)", ver, span, len(Xi), model.n_iter_)
    # warming test (Milestone 4 definition, 2015-2019 fire-season days, raw scores)
    P = {"data": data, "medians": medians_all}
    warm = m4.warming_test(config, P, fitted)
    warm = warm[warm["subregion"] == "all"].drop(columns="subregion")
    bundle = {"models": {k.split("_")[0]: v for k, v in fitted.items() if k.endswith("1992-2024")},
              "models_1992_2014": {k.split("_")[0]: v for k, v in fitted.items() if k.endswith("1992-2014")},
              "medians": medians_all[cols], "feature_set": fs, "features_file": data.source,
              "fit_info": info,
              "note": "Milestone 5a projection models: refit on 1992-2024, RAW scores only (owner "
                      "decision G). No calibrator: present-day probabilities come from the "
                      "Milestone 3/4 models calibrated on 2015-2019."}
    return bundle, warm


# ============================================================================ 2. inputs
def obs_cells(config: dict, years=None) -> tuple[pd.DatetimeIndex, dict]:
    """gridMET base variables for in-region cells as (days, cells) arrays, in degC / mm / kPa / m/s."""
    mask = region_mask(config)
    out = {}
    for v, g, off in (("tmax", "tmmx", -ft.KELVIN), ("tmin", "tmmn", -ft.KELVIN), ("pr", "pr", 0.0),
                      ("vpd", "vpd", 0.0), ("wind", "vs", 0.0)):
        da = load_gridmet(config, g, years)
        out[v] = (da.values[:, mask] + off).astype("float32")
        t = da.indexes["time"]
    return t, out


def nex_cells(config: dict, model: str, scenario: str, years=None) -> tuple[pd.Index, dict, dict]:
    """Cleaned NEX-GDDP base variables (same units as ``obs_cells``) for in-region cells."""
    mask = region_mask(config)
    caps = pr_caps(config)
    raw, counts = {}, {}
    for var in ["tasmax", "tasmin", "hurs", "pr", "sfcWind"]:
        da, c = clean.load_nex(config, model, scenario, var, years, pr_cap=caps)
        raw[var] = da.values[:, mask]
        t = da.indexes["time"]
        counts.update({f"{var}_{k}": v for k, v in c.items()})
    tmax = raw["tasmax"] - ft.KELVIN
    tmin = raw["tasmin"] - ft.KELVIN
    out = {"tmax": tmax.astype("float32"), "tmin": tmin.astype("float32"), "pr": raw["pr"].astype("float32"),
           "vpd": ft.vpd_from_tmax_tmin_rh(tmax, tmin, raw["hurs"]).astype("float32"),
           "wind": raw["sfcWind"].astype("float32")}
    return t, out, counts


def concat_time(a, b):
    """Join two time indexes (pandas or cftime, e.g. FGOALS-g3's 365-day calendar)."""
    if isinstance(a, pd.DatetimeIndex) and isinstance(b, pd.DatetimeIndex):
        return a.append(b)
    return xr.CFTimeIndex(list(a) + list(b))


def _da(x: np.ndarray, t) -> xr.DataArray:
    return xr.DataArray(x, dims=("time", "cell"), coords={"time": t})


def qdm(obs_t, obs: dict, hist_t, hist: dict, series: list[tuple]) -> tuple[dict, list[dict]]:
    """QDM of every variable (``bias.adjust``): the historical run against gridMET 1991-2014,
    each future series with moving 30-year windows. ``series`` is [(time, {var: array})]."""
    hist_adj, fut_adj = {}, [dict() for _ in series]
    for v in VARS:
        ref = bias.fit_reference(_da(obs[v], obs_t), _da(hist[v], hist_t), v)
        hist_adj[v] = bias.adjust(_da(hist[v], hist_t), ref).values
        for i, (t, d) in enumerate(series):
            fut_adj[i][v] = bias.adjust(_da(d[v], t), ref).values
    return hist_adj, fut_adj


def _months(t) -> np.ndarray:
    return np.asarray(t.month)


def _years(t) -> np.ndarray:
    return np.asarray(t.year)


def apply_mbcn(config: dict, obs_t, obs: dict, hist_t, hist_adj: dict, series_t: list, fut_adj: list[dict],
               stats: dict) -> tuple[dict, list[dict]]:
    """MBCn reordering of the QDM output, in the future blocks set in config."""
    pc = config["projections"]["mbcn"]
    blocks, block_months, where = [], [], []
    for i, t in enumerate(series_t):
        yrs = _years(t)
        for b0, b1 in pc["future_blocks"]:
            sel = (yrs >= b0) & (yrs <= b1)
            blocks.append({v: fut_adj[i][v][sel] for v in VARS})
            block_months.append(_months(t)[sel])
            where.append((i, sel))
    months = {"obs": _months(obs_t), "hist": _months(hist_t), "blocks": block_months}
    h_new, b_new = mbcn.apply_mbcn(obs, hist_adj, blocks, months, VARS, {"pr", "vpd", "wind"},
                                   n_iter=pc["n_iter"], seed=config["model"]["random_state"], stats=stats)
    out = [{v: fut_adj[i][v].copy() for v in VARS} for i in range(len(series_t))]
    for (i, sel), b in zip(where, b_new):
        for v in VARS:
            out[i][v][sel] = b[v]
    return h_new, out


def apply_hybrid(config: dict, obs_t, obs: dict, hist_t, hist_adj: dict, series_t: list, fut_adj: list[dict],
                 stats: dict) -> tuple[dict, list[dict]]:
    """Milestone 6 rain-preserving hybrid on the QDM output, in the same future blocks as MBCn.
    Rain keeps QDM's values and day order; see ``wildfire.hybrid``."""
    pc, hc = config["projections"]["mbcn"], config["projections"]["hybrid"]
    blocks, block_months, where = [], [], []
    for i, t in enumerate(series_t):
        yrs = _years(t)
        for b0, b1 in pc["future_blocks"]:
            sel = (yrs >= b0) & (yrs <= b1)
            blocks.append({v: fut_adj[i][v][sel] for v in VARS})
            block_months.append(_months(t)[sel])
            where.append((i, sel))
    months = {"obs": _months(obs_t), "hist": _months(hist_t), "blocks": block_months}
    # Cells are independent, so they can be shared between processors (projections.workers).
    # first_cell ties the random numbers to the cell, so the result doesn't depend on the split.
    def piece(cells):
        st, sub = {}, lambda d: {v: d[v][:, cells] for v in VARS}
        h, b = hybrid.apply_hybrid(sub(obs), sub(hist_adj), [sub(x) for x in blocks], months, n_iter=pc["n_iter"],
                                   seed=config["model"]["random_state"], pooled=hc["pooled"],
                                   wet_mm=hc["wet_mm"], min_group=hc["min_group"], stats=st,
                                   first_cell=int(cells[0]))
        return h, b, st
    n, workers = obs["pr"].shape[1], config["projections"].get("workers", 1)
    done = list(fork_map(piece, np.array_split(np.arange(n), min(n, 3 * workers if workers > 1 else 1)), workers))
    h_new = {v: np.concatenate([h[v] for h, _, _ in done], axis=1) for v in VARS}
    b_new = [{v: np.concatenate([b[i][v] for _, b, _ in done], axis=1) for v in VARS} for i in range(len(blocks))]
    for _, _, st in done:
        for k, x in st.items():
            stats[k] = stats.get(k, 0) + x
    out = [{v: fut_adj[i][v].copy() for v in VARS} for i in range(len(series_t))]
    for (i, sel), b in zip(where, b_new):
        for v in VARS:
            out[i][v][sel] = b[v]
    return h_new, out


# ============================================================================ 3. features + scoring
_COMPILED: dict = {}


def fast_predict(model, X: np.ndarray) -> np.ndarray:
    """Raw score of a fitted HistGradientBoostingClassifier, ~6x faster than scikit-learn.

    scikit-learn evaluates 500 trees of average depth 12 at ~30,000 rows/s here; projections
    need ~2 billion cell-days. The trees are imported with treelite and compiled to native code
    with tl2cgen (once per model per process). The scores are the same to ~1e-13 (relative);
    ``pipeline_consistency`` re-checks this on every run against scikit-learn's own predict.
    Falls back to scikit-learn if the compiler toolchain is missing.
    """
    key = id(model)
    if key not in _COMPILED:
        try:
            import os
            import tempfile

            import tl2cgen
            import treelite
            lib = os.path.join(tempfile.mkdtemp(prefix="wildfire_tl2cgen_"), "model.so")
            tl2cgen.export_lib(treelite.sklearn.import_model(model), toolchain="gcc", libpath=lib,
                               params={"parallel_comp": 8}, nthread=os.cpu_count())
            _COMPILED[key] = (model, tl2cgen.Predictor(lib, nthread=os.cpu_count()))
        except Exception as err:          # pragma: no cover - toolchain problems
            log.warning("tl2cgen unavailable (%s); using scikit-learn predict", err)
            _COMPILED[key] = (model, None)
    _, pred = _COMPILED[key]
    if pred is None:
        return model.predict_proba(X)[:, 1].astype("float32")
    import tl2cgen
    p = np.asarray(pred.predict(tl2cgen.DMatrix(np.ascontiguousarray(X, dtype="float32"))))
    return p.reshape(len(X), -1)[:, -1].astype("float32")


class Scorer:
    """Turns base weather (days, cells) into model inputs and raw risk, using the observed
    training normals and the region's static descriptors."""

    def __init__(self, config: dict, bundle: dict, normals: dict, static: dict, lat: np.ndarray,
                 cell_max: dict):
        self.config, self.bundle = config, bundle
        self.normals, self.static, self.lat, self.cell_max = normals, static, lat, cell_max
        self.cols = bundle["medians"].index.tolist()
        self.medians = bundle["medians"]

    def features(self, t, base: dict, cells: np.ndarray) -> dict:
        ds = xr.Dataset({v: _da(base[v], t) for v in ("tmax", "pr", "vpd", "wind")})
        f = ft.compute_features(ds, self.config)
        cols = {k: f[k].values for k in dsm.WEATHER}
        doy = np.asarray(t.dayofyear)
        for v in dsm.ANOMALY_OF:
            mu, sd = self.normals[v]
            cols[f"{v}_anom"] = dsm.apply_normals(cols[v], doy, mu[:, cells], sd[:, cells])
        if "gsi" in self.cols:
            cols["gsi"] = phenology.gsi(base["tmin"], base["vpd"], self.lat[cells], t)
        return cols

    def risk(self, cols: dict, cells: np.ndarray, models: dict, chunk_days: int = 1500,
             first_day: int = 0) -> dict:
        """Raw scores for each model version, (days, cells) float32; NaN where the core inputs
        are missing (record start, masked days) and before ``first_day`` (rows already scored)."""
        n_days = cols["vpd"].shape[0]
        out = {k: np.full((n_days, len(cells)), np.nan, dtype="float32") for k in models}
        valid = np.isfinite(cols["vpd_mean_30d"]) & np.isfinite(cols["pr_prev_wet_season"])
        for d0 in range(first_day, n_days, chunk_days):
            sl = slice(d0, min(d0 + chunk_days, n_days))
            ok = valid[sl]
            di, ci = np.nonzero(ok)
            if not len(di):
                continue
            X = {}
            for c in self.cols:
                if c in self.static:
                    X[c] = self.static[c][cells][ci]
                else:
                    X[c] = cols[c][sl][di, ci]
            X = tr.impute(pd.DataFrame(X)[self.cols], self.medians)
            for k, (model, mcols) in models.items():
                block = out[k][sl]
                block[di, ci] = fast_predict(model, X[mcols].to_numpy(dtype="float32"))
        return out


def observed_context(config: dict) -> dict:
    """Everything fixed by the observed record: gridMET 1991-2024 base variables and features,
    training normals for the anomaly inputs, static descriptors, per-cell training maxima for
    the novelty check."""
    data = dsm.load_region(config, greenup=True)
    train = data.period == "train"
    doy = data.dates.dayofyear.to_numpy()
    normals = {v: dsm.daily_normals(data.columns[v], doy, train) for v in dsm.ANOMALY_OF}
    season = np.isin(data.dates.month, config["region"]["fire_season_months"])
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        cell_max = {v: np.nanmax(data.columns[v][train & season], axis=0) for v in config["projections"]["novelty_features"]}
    return {"data": data, "normals": normals, "static": data.static, "lat": data.cells["lat"].to_numpy(),
            "cell_max": cell_max}


# ============================================================================ 4. storage
def encode_logit(p: np.ndarray) -> np.ndarray:
    """Raw risk -> int16 of logit(p) / LOGIT_SCALE (fill value where NaN). Relative precision of
    p is ~0.05 %; logit range +-16.4 covers p from 7e-8 to 1 - 7e-8."""
    with np.errstate(divide="ignore", invalid="ignore"):
        lg = np.log(p) - np.log1p(-p)
    q = np.round(lg / LOGIT_SCALE)
    q = np.clip(q, -32767, 32767)
    q[~np.isfinite(lg)] = INT16_FILL
    return q.astype("int16")


def decode_logit(q: np.ndarray) -> np.ndarray:
    lg = q.astype("float64") * LOGIT_SCALE
    p = 1.0 / (1.0 + np.exp(-lg))
    p[q == INT16_FILL] = np.nan
    return p.astype("float32")


def to_datetime(t) -> pd.DatetimeIndex:
    if isinstance(t, pd.DatetimeIndex):
        return t
    return pd.DatetimeIndex([pd.Timestamp(d.year, d.month, d.day) for d in t])


def write_risk(path, t, q: np.ndarray, cells: pd.DataFrame, attrs: dict) -> None:
    """Daily risk as NetCDF: int16 logit with CF scale_factor, so xarray decodes it to logit
    floats automatically; ``risk = 1 / (1 + exp(-logit))``."""
    ds = xr.Dataset(
        {"risk_logit": (("time", "cell"), q, {
            "long_name": "logit of raw daily large-fire-start score (>= 100 acres, cell-day)",
            "units": "1", "note": "risk = 1/(1+exp(-risk_logit)); raw model score, not calibrated (decision G)",
            # the array is already packed as int16; CF readers (xarray, netCDF4) unpack it
            "scale_factor": LOGIT_SCALE})},
        coords={"time": to_datetime(t), "cell": np.arange(len(cells)),
                "lat": ("cell", cells["lat"].to_numpy()), "lon": ("cell", cells["lon"].to_numpy())},
        attrs=attrs)
    enc = {"risk_logit": {"dtype": "int16", "_FillValue": INT16_FILL,
                          "zlib": True, "complevel": 4, "chunksizes": (min(3660, len(t)), len(cells))}}
    ds.to_netcdf(path, encoding=enc)
    ds.close()


# ============================================================================ 5. per-series summaries
def baseline_rows(t, config) -> np.ndarray:
    b0, b1 = config["periods"]["baseline"]
    y = _years(t)
    return (y >= b0) & (y <= b1)


def yearly_summary(t, risk: np.ndarray, cols: dict, cell_max: dict, cells: np.ndarray, config: dict) -> dict:
    """Per-cell, per-year numbers for one series (risk from one model version). Thresholds for
    "season length" and "extreme days" are each cell's own percentiles of this series' baseline
    (1991-2020), i.e. relative to the climate model's own historical run."""
    pc = config["projections"]
    yrs = _years(t)
    mon = _months(t)
    season = np.isin(mon, config["region"]["fire_season_months"])
    base = baseline_rows(t, config)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        thr_len = np.nanpercentile(risk[base], pc["season_length_percentile"], axis=0)
        thr_ext = np.nanpercentile(risk[base], pc["extreme_percentile"], axis=0)
    years = np.unique(yrs)
    out = {k: np.full((len(years), risk.shape[1]), np.nan, dtype="float32") for k in
           ["risk_annual_mean", "risk_season_mean", "season_length_days", "extreme_days",
            "vpd_season_mean", "pr_wet_season_total", "pr_wateryear_anom_season", "pr_prev_wet_anom_season"]
           + [f"novel_{v}" for v in cell_max]}
    wet_months = np.isin(mon, [10, 11, 12, 1, 2, 3, 4])
    wy = np.where(mon >= 10, yrs + 1, yrs)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for i, y in enumerate(years):
            r = yrs == y
            rs = r & season
            out["risk_annual_mean"][i] = np.nanmean(risk[r], 0)
            out["risk_season_mean"][i] = np.nanmean(risk[rs], 0)
            n_valid = np.isfinite(risk[r]).sum(0)
            ok = n_valid > 300
            out["season_length_days"][i] = np.where(ok, (risk[r] >= thr_len).sum(0), np.nan)
            out["extreme_days"][i] = np.where(ok, (risk[r] >= thr_ext).sum(0), np.nan)
            out["vpd_season_mean"][i] = np.nanmean(cols["vpd"][rs], 0)
            out["pr_wateryear_anom_season"][i] = np.nanmean(cols["pr_wateryear_to_date_anom"][rs], 0)
            out["pr_prev_wet_anom_season"][i] = np.nanmean(cols["pr_prev_wet_season_anom"][rs], 0)
            w = wet_months & (wy == y)
            out["pr_wet_season_total"][i] = (np.nansum(cols["pr_daily"][w], 0) if w.sum() >= 200 else np.nan)
            for v, mx in cell_max.items():
                out[f"novel_{v}"][i] = np.nanmean(cols[v][rs] > mx[cells], 0)
    return {"years": years, **out}


def monthly_regional(t, risk: np.ndarray) -> pd.DataFrame:
    """Mean raw risk per (year, month) over all cells: for seasonal cycles."""
    return monthly_from_daily(t, *daily_sum(risk))


def daily_sum(risk: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per day: sum over cells and number of cells with a value. Sums of several groups of cells
    can be added, which averages of averages cannot (a cell that never has data would shift them)."""
    return np.nansum(risk, axis=1, dtype="float64"), np.isfinite(risk).sum(1)


def monthly_from_daily(t, total: np.ndarray, n: np.ndarray) -> pd.DataFrame:
    mean = np.divide(total, n, out=np.full(len(total), np.nan), where=n > 0)
    df = pd.DataFrame({"year": _years(t), "month": _months(t), "risk": mean, "n": n})
    return df.groupby(["year", "month"], as_index=False).agg(risk=("risk", "mean"))


# ============================================================================ 6. one climate model
def on_disk(folder, name: str, a: np.ndarray) -> np.ndarray:
    """The same array, read from a temporary file as needed instead of staying in memory."""
    path = Path(folder) / f"{name}.npy"
    np.save(path, a)
    return np.load(path, mmap_mode="r")


def release_memory() -> None:
    """Give freed memory back to the system (the C library otherwise keeps much of it)."""
    import ctypes
    import gc
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):          # not Linux/glibc: nothing to do
        pass


def project_model(config: dict, ctx: dict, bundle: dict, model: str, out_dir, risk_dir,
                  cell_chunks: int = 1) -> dict:
    """``_project_model`` with a temporary folder for its large arrays (several GB in the Southeast)."""
    with tempfile.TemporaryDirectory(prefix=f"tmp_{model}_", dir=risk_dir) as tmp:
        return _project_model(config, ctx, bundle, model, out_dir, risk_dir, cell_chunks, tmp)


def _project_model(config: dict, ctx: dict, bundle: dict, model: str, out_dir, risk_dir,
                   cell_chunks: int, tmp) -> dict:
    """Everything for one climate model: QDM (+ MBCn), features, scoring, daily risk files,
    yearly summaries and historical diagnostics. Returns tables to concatenate."""
    pc = config["projections"]
    t_start = time.time()
    cells_df = ctx["data"].cells
    n_cells = len(cells_df)
    h0, h1 = config["periods"]["bias_adjust_overlap"]
    obs_t_all, obs_all = ctx["obs_t"], ctx["obs"]
    in_overlap = (_years(obs_t_all) >= h0) & (_years(obs_t_all) <= h1)
    obs_t = obs_t_all[in_overlap]
    hist_t, hist_raw, c_hist = nex_cells(config, model, "historical", (h0, h1))
    hist_raw = {v: on_disk(tmp, f"historical_{v}", hist_raw[v]) for v in VARS}
    fut = {}
    counts = [{"model": model, "scenario": "historical", **c_hist}]
    for s in pc["scenarios"]:
        t, d, c = nex_cells(config, model, s, tuple(config["climate"]["years"]["future"]))
        fut[s] = (t, {v: on_disk(tmp, f"{s}_{v}", d[v]) for v in VARS})
        del d
        counts.append({"model": model, "scenario": s, **c})
    log.info("%s: loaded raw weather (%.1f min)", model, (time.time() - t_start) / 60)

    scorer = Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
    models = bundle["models"]
    methods = pc["bias_methods"]
    keys = [(s, m, v) for s in pc["scenarios"] for m in methods for v in models]
    q_store = {k: None for k in keys}
    full_t = {s: concat_time(hist_t, fut[s][0]) for s in pc["scenarios"]}
    for k in keys:
        q_store[k] = np.lib.format.open_memmap(f"{tmp}/risk_{'_'.join(k)}.npy", mode="w+", dtype="int16",
                                               shape=(len(full_t[k[0]]), n_cells))
        q_store[k][:] = INT16_FILL
    yearly = {k: [] for k in keys}
    monthly = {k: [] for k in keys}
    diag_rows, mbcn_stats = [], {}
    raw_check = []
    for chunk in np.array_split(np.arange(n_cells), cell_chunks):
        sub = lambda d: {v: d[v][:, chunk] for v in VARS}  # noqa: E731
        obs_c = sub({v: obs_all[v][in_overlap] for v in VARS})
        hist_c = sub(hist_raw)
        series = [(fut[s][0], sub(fut[s][1])) for s in pc["scenarios"]]
        t_chunk = time.time()
        h_qdm, f_qdm = qdm(obs_t, obs_c, hist_t, hist_c, series)
        log.info("%s: QDM %.1f min", model, (time.time() - t_chunk) / 60)
        versions = {"qdm": (h_qdm, f_qdm)} if "qdm" in methods else {}
        if "mbcn" in methods:
            t_m = time.time()
            versions["mbcn"] = apply_mbcn(config, obs_t, obs_c, hist_t, h_qdm, [s[0] for s in series], f_qdm, mbcn_stats)
            log.info("%s: MBCn %.1f min", model, (time.time() - t_m) / 60)
        if "hybrid" in methods:
            t_m = time.time()
            hst = {}
            versions["hybrid"] = apply_hybrid(config, obs_t, obs_c, hist_t, h_qdm, [s[0] for s in series], f_qdm, hst)
            for kk, vv in hst.items():
                mbcn_stats[f"hybrid_{kk}"] = mbcn_stats.get(f"hybrid_{kk}", 0) + vv
            log.info("%s: hybrid %.1f min", model, (time.time() - t_m) / 60)
        if pc.get("raw_sign_check"):
            versions["raw"] = (hist_c, [s[1] for s in series])
        # Score part of the chunk's cells at a time, and drop each method when it is done: the
        # inputs for ~40,000 days take several GB. Cells are scored independently, so the number of
        # parts changes the memory needed, not the result.
        del h_qdm, f_qdm
        n_hist = len(hist_t)
        parts = np.array_split(np.arange(len(chunk)), pc.get("score_parts", 1))
        daily = {}            # regional means are formed per chunk, not per part: same as the first runs
        for method in list(versions):
            h_adj, f_adj = versions.pop(method)
            for local in parts:
                cells, reuse = chunk[local], None
                for si, s in enumerate(pc["scenarios"]):
                    if method == "raw" and s != pc["raw_sign_check"]["scenario"]:
                        continue
                    t = full_t[s]
                    base = {v: np.concatenate([h_adj[v][:, local], f_adj[si][v][:, local]]) for v in VARS}
                    cols = scorer.features(t, base, cells)
                    cols["pr_daily"] = base["pr"]
                    use_models = models if method != "raw" else {pc["primary_version"]: models[pc["primary_version"]]}
                    # 1991-2014 is the same historical run in every scenario: score it once and reuse
                    risks = scorer.risk(cols, cells, use_models, first_day=n_hist if reuse else 0)
                    if reuse:
                        for ver in risks:
                            risks[ver][:n_hist] = reuse[ver]
                    else:
                        reuse = {ver: r[:n_hist].copy() for ver, r in risks.items()}
                    for ver, r in risks.items():
                        if method == "raw":
                            raw_check.append(_late_change(t, r, config, model, s, ver, cells))
                            continue
                        k = (s, method, ver)
                        q_store[k][:, cells] = encode_logit(r)
                        ys = yearly_summary(t, r, cols, ctx["cell_max"], cells, config)
                        yearly[k].append((cells, ys))
                        tot, n = daily_sum(r)
                        tot0, n0 = daily.get(k, (0.0, 0))
                        daily[k] = (tot0 + tot, n0 + n)
                        if si == 0:     # the historical part is identical for both scenarios
                            diag_rows.append((method, ver, cells, t[:n_hist], r[:n_hist].copy()))
                    del cols, risks, base
            del h_adj, f_adj
        for k, (tot, n) in daily.items():
            monthly[k].append((len(chunk), monthly_from_daily(full_t[k[0]], tot, n)))
        del obs_c, hist_c, series
        release_memory()
        log.info("%s: chunk of %d cells done (%.1f min)", model, len(chunk), (time.time() - t_start) / 60)

    # --- write daily risk files and assemble summaries
    out = {"yearly": [], "monthly": [], "counts": pd.DataFrame(counts), "raw_check": raw_check,
           "mbcn_stats": {"model": model, **mbcn_stats}}
    for k in keys:
        s, method, ver = k
        attrs = {"region": config["region"]["name"], "climate_model": model, "scenario": s,
                 "bias_adjustment": method, "fire_model_version": ver,
                 "fire_model": f"HGB {bundle['feature_set']} inputs, refit on 1992-2024, raw scores",
                 "history": "Milestone 5a, wildfire-risk-v2", "starts_only": "fire size not projected (owner decision L)"}
        path = risk_dir / f"risk_{model}_{s}_{method}_{ver}.nc"
        write_risk(path, full_t[s], q_store[k], cells_df, attrs)
        years = yearly[k][0][1]["years"]
        arr = {}
        for name in yearly[k][0][1]:
            if name == "years":
                continue
            a = np.full((len(years), n_cells), np.nan, dtype="float32")
            for chunk, ys in yearly[k]:
                a[:, chunk] = ys[name]
            arr[name] = a
        out["yearly"].append(((model, s, method, ver), years, arr))
        tot = sum(n for n, _ in monthly[k])
        mdf = monthly[k][0][1][["year", "month"]].copy()
        mdf["risk"] = sum(n * m["risk"].to_numpy() for n, m in monthly[k]) / tot
        mdf.insert(0, "version", ver)
        mdf.insert(0, "method", method)
        mdf.insert(0, "scenario", s)
        mdf.insert(0, "climate_model", model)
        out["monthly"].append(mdf)
    out["diag"] = _assemble_diag(diag_rows, n_cells)
    del q_store
    log.info("%s: done (%.1f min)", model, (time.time() - t_start) / 60)
    return out


def _assemble_diag(rows, n_cells) -> dict:
    """{(method, version): (time, full (days, cells) risk for 1991-2014)} for the historical check."""
    out = {}
    for method, ver, chunk, t, r in rows:
        yrs = _years(t)
        sel = yrs <= 2014
        key = (method, ver)
        if key not in out:
            out[key] = (t[sel], np.full((sel.sum(), n_cells), np.nan, dtype="float32"))
        out[key][1][:, chunk] = r[sel]
    return out


def _late_change(t, r, config, model, s, ver, chunk) -> dict:
    """Fire-season mean risk change, late century vs baseline, for the raw-input sign check."""
    late = config["periods"]["future_windows"]["late_century"]
    yrs = _years(t)
    season = np.isin(_months(t), config["region"]["fire_season_months"])
    b = baseline_rows(t, config) & season
    lt = (yrs >= late[0]) & (yrs <= late[1]) & season
    return {"climate_model": model, "scenario": s, "version": ver, "n_cells": len(chunk),
            "base_sum": float(np.nansum(np.nanmean(r[b], 0))), "late_sum": float(np.nansum(np.nanmean(r[lt], 0)))}


# ============================================================================ 7. historical check
def hist_stats(t, risk: np.ndarray, config: dict, thr: np.ndarray) -> dict:
    """Statistics compared between a climate model's historical run and gridMET (1992-2014)."""
    yrs = _years(t)
    mon = _months(t)
    keep = (yrs >= config["periods"]["train"][0]) & (yrs <= config["periods"]["train"][1])
    season = np.isin(mon, config["region"]["fire_season_months"]) & keep
    reg = np.nanmean(risk, axis=1)
    cyc = np.array([np.nanmean(reg[keep & (mon == m)]) for m in range(1, 13)])
    with np.errstate(invalid="ignore"):
        counts = (risk[season] > thr[None]).sum(1)
    return {"season_mean": float(np.nanmean(reg[season])), "cycle": cyc,
            "p50": float(np.nanpercentile(reg[season], 50)), "p90": float(np.nanpercentile(reg[season], 90)),
            "p99": float(np.nanpercentile(reg[season], 99)), "extreme_cells_mean": float(counts.mean()),
            "extreme_cells_p90": float(np.percentile(counts, 90))}


def compare_stats(a: dict, b: dict) -> dict:
    """|log ratio| of each statistic (seasonal cycle: the largest monthly one)."""
    out = {}
    for k in ("season_mean", "p50", "p90", "p99", "extreme_cells_mean", "extreme_cells_p90"):
        out[k] = float(abs(np.log(max(a[k], 1e-12) / max(b[k], 1e-12))))
    out["cycle_max"] = float(np.nanmax(np.abs(np.log(np.maximum(a["cycle"], 1e-12) / np.maximum(b["cycle"], 1e-12)))))
    return out


TRIGGER_STATS = ["season_mean", "cycle_max", "p90", "extreme_cells_mean"]


def historical_check(config: dict, obs_t, obs_risk: dict, diags: dict) -> pd.DataFrame:
    """Each climate model's bias-adjusted 1991-2014 run vs the same fire model driven by gridMET.

    Noise floor: gridMET odd vs even years. A statistic "exceeds" if its |log ratio| is larger
    than the noise floor's. ``obs_risk`` = {version: (days, cells)} gridMET-driven raw risk.
    """
    rows = []
    yrs = _years(obs_t)
    season = np.isin(_months(obs_t), config["region"]["fire_season_months"])
    for ver, r_obs in obs_risk.items():
        tr_rows = (yrs >= config["periods"]["train"][0]) & (yrs <= config["periods"]["train"][1])
        thr = np.nanpercentile(r_obs[tr_rows & season], config["projections"]["extreme_percentile"], axis=0)
        s_obs = hist_stats(obs_t, r_obs, config, thr)
        odd, even = (yrs % 2 == 1), (yrs % 2 == 0)
        s_odd = hist_stats(obs_t[odd], r_obs[odd], config, thr)
        s_even = hist_stats(obs_t[even], r_obs[even], config, thr)
        noise = compare_stats(s_odd, s_even)
        rows.append({"climate_model": "gridMET odd vs even years", "method": "noise_floor", "version": ver,
                     **{f"abslog_{k}": v for k, v in noise.items()}})
        rows.append({"climate_model": "gridMET", "method": "obs", "version": ver,
                     **{k: v for k, v in s_obs.items() if k != "cycle"},
                     **{f"cycle_m{m + 1:02d}": s_obs["cycle"][m] for m in range(12)}})
        for model, d in diags.items():
            for (method, v2), (t, r) in d.items():
                if v2 != ver:
                    continue
                s = hist_stats(t, r, config, thr)
                c = compare_stats(s, s_obs)
                exceed = [k for k in TRIGGER_STATS if c[k] > noise[k]]
                rows.append({"climate_model": model, "method": method, "version": ver,
                             **{k: v for k, v in s.items() if k != "cycle"},
                             **{f"cycle_m{m + 1:02d}": s["cycle"][m] for m in range(12)},
                             **{f"abslog_{k}": v for k, v in c.items()},
                             "exceeds_noise": ";".join(exceed), "n_exceed": len(exceed)})
    return pd.DataFrame(rows)


def observed_by_month(config: dict, ctx: dict, obs_risk: dict) -> pd.DataFrame:
    """Observed large-fire-start days per calendar month (1992-2014, per year) next to the sum of
    gridMET-driven raw risk: does the fire model reproduce observed fire frequency by month?"""
    data = ctx["data"]
    sel = data.period == "train"
    mon = data.dates.month.to_numpy()
    n_years = len(np.unique(data.dates.year[sel]))
    rows = []
    # obs_risk is on obs_t (1991-2024); align to data.dates
    for ver, (t, r) in obs_risk.items():
        idx = pd.Index(t).get_indexer(data.dates)
        rr = r[idx]
        for m in range(1, 13):
            s = sel & (mon == m)
            rows.append({"version": ver, "month": m, "observed_per_year": float(data.start[s].sum()) / n_years,
                         "predicted_per_year": float(np.nansum(rr[s])) / n_years})
    return pd.DataFrame(rows)


# ============================================================================ 8. summaries
def load_gwl(config: dict) -> pd.DataFrame:
    path = REPO_ROOT / config["projections"]["gwl_table"]
    g = pd.read_csv(path, comment="#")
    return g


def gwl_windows(config: dict) -> pd.DataFrame:
    """20-year window for each (climate model, scenario, warming level), using the member that
    NEX-GDDP used."""
    g = load_gwl(config)
    members = {m["name"]: m["member"] for m in config["climate"]["models"]}
    g = g[g.apply(lambda r: members.get(r["model"]) == r["ensemble"], axis=1)]
    g = g[g["exp"].isin(config["projections"]["scenarios"])]
    g = g[g["warming_level"].isin(config["projections"]["warming_levels"])]
    return g.rename(columns={"model": "climate_model", "exp": "scenario"})


def period_means(years: np.ndarray, arr: dict, y0: int, y1: int) -> dict:
    sel = (years >= y0) & (years <= y1)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return {k: np.nanmean(a[sel], axis=0) for k, a in arr.items()}


def change_tables(config: dict, yearly: list) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Region-level changes vs each series' own 1991-2020 baseline, by period and by warming
    level. Also returns per-cell changes (for maps). Baseline: ``periods.summary_baseline``."""
    b0, b1 = config["periods"].get("summary_baseline", config["periods"]["baseline"])
    windows = [(name, y0, y1, None) for name, (y0, y1) in config["periods"]["future_windows"].items()]
    gwl = gwl_windows(config)
    rows, cell_rows = [], []
    for (model, s, method, ver), years, arr in yearly:
        base = period_means(years, arr, b0, b1)
        wins = list(windows)
        for _, g in gwl[(gwl["climate_model"] == model) & (gwl["scenario"] == s)].iterrows():
            wins.append((f"GWL {g['warming_level']:.1f}C", int(g["start_year"]), int(g["end_year"]), g["warming_level"]))
        for name, y0, y1, level in wins:
            fut = period_means(years, arr, y0, y1)
            row = {"climate_model": model, "scenario": s, "method": method, "version": ver, "window": name,
                   "years": f"{y0}-{y1}", "warming_level": level}
            for k in ("risk_annual_mean", "risk_season_mean"):
                row[f"{k}_ratio"] = float(np.nansum(fut[k]) / np.nansum(base[k]))
            for k in ("season_length_days", "extreme_days"):
                row[f"{k}_base"] = float(np.nanmean(base[k]))
                row[f"{k}_future"] = float(np.nanmean(fut[k]))
            row["vpd_season_change_pct"] = float(100 * (np.nanmean(fut["vpd_season_mean"]) / np.nanmean(base["vpd_season_mean"]) - 1))
            row["pr_wet_season_change_pct"] = float(100 * (np.nanmean(fut["pr_wet_season_total"]) / np.nanmean(base["pr_wet_season_total"]) - 1))
            for k in ("pr_wateryear_anom_season", "pr_prev_wet_anom_season"):
                row[f"{k}_change_sd"] = float(np.nanmean(fut[k]) - np.nanmean(base[k]))
            for k in arr:
                if k.startswith("novel_"):
                    row[f"{k}_share"] = float(np.nanmean(fut[k]))
                    row[f"{k}_cells_over_10pct"] = float(np.nanmean(fut[k] > 0.10))
            rows.append(row)
            if level is None:
                with np.errstate(divide="ignore", invalid="ignore"):
                    cell_rows.append(pd.DataFrame({
                        "climate_model": model, "scenario": s, "method": method, "version": ver, "window": name,
                        "cell": np.arange(len(base["risk_season_mean"])),
                        "risk_season_ratio": fut["risk_season_mean"] / base["risk_season_mean"],
                        "risk_annual_ratio": fut["risk_annual_mean"] / base["risk_annual_mean"],
                        "season_length_change_days": fut["season_length_days"] - base["season_length_days"],
                        "extreme_days_change": fut["extreme_days"] - base["extreme_days"],
                        "vpd_season_change_pct": 100 * (fut["vpd_season_mean"] / base["vpd_season_mean"] - 1),
                        **{f"{k}_share": fut[k] for k in arr if k.startswith("novel_")}}))
    return pd.DataFrame(rows), pd.concat(cell_rows, ignore_index=True)


def ensemble_summary(changes: pd.DataFrame) -> pd.DataFrame:
    """Median and range across climate models (and, for warming levels, scenarios), for each
    method, fire-model version and window; plus how many agree on an increase."""
    keys = ["method", "version", "window"]
    df = changes.copy()
    df["window_scen"] = np.where(df["window"].str.startswith("GWL"), "both", df["scenario"])
    rows = []
    for (method, ver, win, sc), g in df.groupby(keys + ["window_scen"]):
        r = g["risk_season_mean_ratio"]
        rows.append({"method": method, "version": ver, "window": win, "scenario": sc, "n_runs": len(g),
                     "season_risk_ratio_median": r.median(), "season_risk_ratio_min": r.min(),
                     "season_risk_ratio_max": r.max(), "n_increase": int((r > 1).sum()),
                     "annual_risk_ratio_median": g["risk_annual_mean_ratio"].median(),
                     "season_length_days_base": g["season_length_days_base"].median(),
                     "season_length_days_future_median": g["season_length_days_future"].median(),
                     "extreme_days_base": g["extreme_days_base"].median(),
                     "extreme_days_future_median": g["extreme_days_future"].median(),
                     "extreme_days_future_min": g["extreme_days_future"].min(),
                     "extreme_days_future_max": g["extreme_days_future"].max(),
                     "vpd_change_pct_median": g["vpd_season_change_pct"].median(),
                     "pr_wet_season_change_pct_median": g["pr_wet_season_change_pct"].median(),
                     "pr_wateryear_anom_change_sd_median": g["pr_wateryear_anom_season_change_sd"].median(),
                     "pr_prev_wet_anom_change_sd_median": g["pr_prev_wet_anom_season_change_sd"].median()})
    return pd.DataFrame(rows)


def save_yearly(path, yearly: list, cells: pd.DataFrame) -> None:
    """All per-cell yearly summaries in one NetCDF: (series, year, cell)."""
    names = [f"{m}|{s}|{me}|{v}" for (m, s, me, v), _, _ in yearly]
    all_years = np.arange(min(y.min() for _, y, _ in yearly), max(y.max() for _, y, _ in yearly) + 1)
    data = {}
    for k in yearly[0][2]:
        a = np.full((len(yearly), len(all_years), len(cells)), np.nan, dtype="float32")
        for i, (_, ys, arr) in enumerate(yearly):
            a[i, np.searchsorted(all_years, ys)] = arr[k]
        data[k] = (("series", "year", "cell"), a)
    ds = xr.Dataset(data, coords={"series": names, "year": all_years, "cell": np.arange(len(cells)),
                                  "lat": ("cell", cells["lat"].to_numpy()), "lon": ("cell", cells["lon"].to_numpy())})
    ds.to_netcdf(path, encoding={k: {"zlib": True, "complevel": 4} for k in data})
    ds.close()


def load_yearly(path) -> list:
    with xr.open_dataset(path) as ds:
        ds = ds.load()
    out = []
    for i, name in enumerate(ds["series"].values):
        m, s, me, v = str(name).split("|")
        arr = {k: ds[k].values[i] for k in ds.data_vars}
        ok = np.isfinite(arr["risk_annual_mean"]).any(axis=1)
        out.append(((m, s, me, v), ds["year"].values[ok], {k: a[ok] for k, a in arr.items()}))
    return out


# ============================================================================ 9. checks
def pipeline_consistency(config: dict, ctx: dict, bundle: dict, obs_risk: dict) -> pd.DataFrame:
    """The projection path (features recomputed per cell from gridMET base variables, anomalies
    from stored normals, GSI recomputed) must reproduce the training path (features file +
    ``dataset.table``) on observed weather. Compared on 2015-2019."""
    data = ctx["data"]
    X, meta = dsm.table(data, "validate", "main_gsi")
    X = tr.impute(X, bundle["medians"])
    idx = pd.Index(ctx["obs_t"]).get_indexer(pd.DatetimeIndex(meta["date"]))
    cell = meta["cell"].to_numpy()
    rows = []
    for ver, (model, cols) in bundle["models"].items():
        p_table = tr.predict(model, X[cols])
        p_proj = obs_risk[ver][idx, cell]
        ok = np.isfinite(p_proj)
        rel = np.abs(p_proj[ok] / p_table[ok] - 1)
        rows.append({"version": ver, "rows": int(len(p_table)), "rows_missing_in_projection_path": int((~ok).sum()),
                     "median_rel_diff": float(np.median(rel)), "p99_rel_diff": float(np.percentile(rel, 99)),
                     "max_rel_diff": float(rel.max()), "sum_ratio": float(p_proj[ok].sum() / p_table[ok].sum())})
    return pd.DataFrame(rows)


def cell_map_table(cells: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Per-cell median across climate models of each change (for maps), with the number of
    models showing an increase in fire-season risk."""
    keys = ["scenario", "method", "version", "window", "cell"]
    vals = [c for c in cells.columns if c not in keys + ["climate_model"]]
    g = cells.groupby(keys)
    med = g[vals].median().reset_index()
    med["n_models"] = g.size().to_numpy()
    med["n_models_increase"] = g["risk_season_ratio"].apply(lambda r: int((r > 1).sum())).to_numpy()
    return med


def trigger(config: dict, out) -> pd.DataFrame:
    """Evaluate the pre-stated MBCn trigger (config ``projections``) from the saved tables."""
    pc = config["projections"]
    hc = pd.read_csv(out / "historical_check.csv")
    hc = hc[(hc["method"] == "qdm") & (hc["version"] == pc["primary_version"])]
    rows = []
    raw_path = out / "raw_weather_late_change.csv"
    raw = pd.read_csv(raw_path) if raw_path.exists() else pd.DataFrame()
    ch = pd.read_csv(out / "changes.csv")
    # raw_sign_check: null (the Southeast, where MBCn was planned anyway) -> no sign check
    sign_scn = (pc.get("raw_sign_check") or {}).get("scenario", "ssp585")
    ch = ch[(ch["method"] == "qdm") & (ch["version"] == pc["primary_version"]) & (ch["window"] == "late_century")
            & (ch["scenario"] == sign_scn)]
    for _, r in hc.iterrows():
        q = ch.loc[ch["climate_model"] == r["climate_model"], "risk_season_mean_ratio"]
        rr = raw.loc[(raw["climate_model"] == r["climate_model"]) & (raw["version"] == pc["primary_version"]),
                     "late_vs_base_ratio_raw_weather"] if len(raw) else pd.Series(dtype=float)
        qv = float(q.iloc[0]) if len(q) else np.nan
        rv = float(rr.iloc[0]) if len(rr) else np.nan
        rows.append({"climate_model": r["climate_model"], "n_stats_exceeding_noise": int(r["n_exceed"]),
                     "stats_exceeding": r["exceeds_noise"] if isinstance(r["exceeds_noise"], str) else "",
                     "fails_part_a": bool(r["n_exceed"] > 0),
                     "late_ssp585_ratio_qdm": qv, "late_ssp585_ratio_raw_weather": rv,
                     "sign_disagrees": bool(np.sign(qv - 1) != np.sign(rv - 1)) if np.isfinite(qv + rv) else False})
    df = pd.DataFrame(rows)
    n_fail = int(df["fails_part_a"].sum())
    fires = n_fail >= pc["trigger_min_models"] or bool(df["sign_disagrees"].any())
    df["region_models_failing"] = n_fail
    df["region_trigger_fires"] = fires
    return df


def clustering_check(config: dict, bundle: dict, risk_dir) -> pd.DataFrame:
    """How strongly extremes cluster in space, with "extreme" defined against each run's OWN
    95th percentile (the 5b strain-index definition): daily count of cells above their own
    threshold on fire-season days of 1993-2014, for the gridMET-driven model and each climate
    model's historical run (both bias-adjustment methods). Level biases cancel by construction;
    only co-occurrence is compared."""
    ctx = observed_context(config)
    ctx["obs_t"], ctx["obs"] = obs_cells(config)
    scorer = Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
    cells = np.arange(len(ctx["data"].cells))
    obs_risk = scorer.risk(scorer.features(ctx["obs_t"], ctx["obs"], cells), cells, bundle["models"])
    pc = config["projections"]
    season = config["region"]["fire_season_months"]

    def stats(t, x):
        yrs = _years(t)
        sel = (yrs >= 1993) & (yrs <= 2014) & np.isin(_months(t), season)
        x = x[sel]
        c = (x > np.nanpercentile(x, pc["extreme_percentile"], axis=0)).sum(1)
        n = x.shape[1]
        return {"count_p50": float(np.percentile(c, 50)), "count_p90": float(np.percentile(c, 90)),
                "count_p99": float(np.percentile(c, 99)), "share_days_over_15pct_cells": float((c >= 0.15 * n).mean())}

    rows = []
    for ver, r in obs_risk.items():
        rows.append({"climate_model": "gridMET", "method": "obs", "version": ver, **stats(ctx["obs_t"], r)})
    for f in sorted(risk_dir.glob("risk_*_ssp245_*.nc")):
        _, model, _, method, ver = f.stem.split("_")
        with xr.open_dataset(f) as ds:
            t = ds.indexes["time"]
            x = ds["risk_logit"].values
        rows.append({"climate_model": model, "method": method, "version": ver, **stats(t, x)})
    return pd.DataFrame(rows)
