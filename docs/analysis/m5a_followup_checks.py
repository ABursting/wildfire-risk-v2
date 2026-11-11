"""Milestone 5a follow-up checks (rules: m5a_followup_rules.md, committed before running).

Run from the repo root:
  python docs/analysis/m5a_followup_checks.py <region> <out_dir> [--decompose]

Scores QDM-corrected projected weather (all climate models, both scenarios) with the published
refit models, the saved 1992-2014 fits and dry-spell-safeguard-free variants, and (with
--decompose) the late-century SSP5-8.5 input-group decomposition by month. Writes summaries
only (no daily risk files).
"""
import logging
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire import dataset as dsm  # noqa: E402
from wildfire import projections as pj  # noqa: E402
from wildfire import train as tr  # noqa: E402
from wildfire.config import load_config  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("followup")
region, OUT = sys.argv[1], Path(sys.argv[2])
DECOMPOSE = "--decompose" in sys.argv
OUT.mkdir(parents=True, exist_ok=True)
RELEASED = ["dry_streak", "vpd_mean_30d", "vpd_mean_30d_anom"]
GROUPS = {
    "temperature": ["tmax", "tmax_mean_7d", "tmax_mean_30d", "tmax_mean_30d_anom"],
    "air_dryness": ["vpd", "vpd_mean_7d", "vpd_mean_30d", "vpd_anom", "vpd_mean_30d_anom"],
    "rain": ["pr_sum_7d", "pr_sum_30d", "pr_wateryear_to_date", "pr_prev_wet_season", "dry_streak",
             "pr_wateryear_to_date_anom", "pr_prev_wet_season_anom"],
    "greenness": ["gsi"],
    "wind": ["wind", "wind_p95_30d", "wind_p95_30d_anom"],
}
NONNEG = {"tmax_mean_30d_anom": False, "vpd_anom": False, "vpd_mean_30d_anom": False,
          "pr_wateryear_to_date_anom": False, "pr_prev_wet_season_anom": False, "wind_p95_30d_anom": False}

config = load_config(region)
pc = config["projections"]
bundle = joblib.load(config["paths"]["models"] / "milestone5a_v1.joblib")
cols_fs = dsm.FEATURE_SETS[bundle["feature_set"]]

# ---------------------------------------------------------------- safeguard-free variants
vpath = OUT / "nodry_models.joblib"
if vpath.exists():
    nodry = joblib.load(vpath)
else:
    mcfg = config["model"]
    data = dsm.load_region(config, greenup=True)
    parts = [dsm.table(data, p, "main_gsi", neg_fraction=mcfg["negative_sample_fraction"], seed=mcfg["random_state"] + i)
             for i, p in enumerate(("train", "validate", "test"))]
    X = pd.concat([p[0] for p in parts], ignore_index=True)
    meta = pd.concat([p[1] for p in parts], ignore_index=True)
    Xi = tr.impute(X, X.median())
    nodry = {}
    for ver, kind in pj.VERSIONS.items():
        m = tr.make_model(kind, cols_fs, mcfg)
        cst = list(m.get_params()["monotonic_cst"])
        for f in RELEASED:
            if f in cols_fs:
                cst[cols_fs.index(f)] = 0
        m.set_params(monotonic_cst=cst)
        m = tr.fit_model(m, Xi[cols_fs], meta["start"].to_numpy(), meta["weight"].to_numpy())
        nodry[f"{ver}_nodry"] = (m, cols_fs)
        log.info("fitted %s_nodry (%d iterations)", ver, m.n_iter_)
    del data, parts, X, Xi, meta
    joblib.dump(nodry, vpath)

MODELS = {"tfree": bundle["models"]["tfree"], "tcons": bundle["models"]["tcons"],
          "tfree_fit1992-2014": bundle["models_1992_2014"]["tfree"],
          "tcons_fit1992-2014": bundle["models_1992_2014"]["tcons"], **nodry}
DEC_MODELS = {k: MODELS[k] for k in ("tfree", "tcons")}


def remove_shift(cols, t, names, base_sel, fut_sel):
    """Copy of cols with each named input's monthly-mean change (future window minus baseline,
    per cell and calendar month) removed from the future-window days."""
    out = dict(cols)
    mon = np.asarray(t.month)
    for n in names:
        if n not in cols:
            continue
        x = cols[n].astype("float32").copy()
        for m in range(1, 13):
            b, f = base_sel & (mon == m), fut_sel & (mon == m)
            with np.errstate(all="ignore"):
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", RuntimeWarning)
                    d = np.nanmean(x[f], 0) - np.nanmean(x[b], 0)
            x[f] -= np.nan_to_num(d)
        if n == "gsi":
            x = np.clip(x, 0, 1)
        elif NONNEG.get(n, True):
            x = np.maximum(x, 0)
        out[n] = x
    return out


ctx = pj.observed_context(config)
ctx["obs_t"], ctx["obs"] = pj.obs_cells(config)
ctx["data"].columns.clear()
cells_df = ctx["data"].cells
n_cells = len(cells_df)
h0, h1 = config["periods"]["bias_adjust_overlap"]
scorer = pj.Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
yearly_all, monthly_all, dec_all = [], [], []
done_path = OUT / "partial.joblib"
if done_path.exists():
    yearly_all, monthly_all, dec_all = joblib.load(done_path)
done = {k[0] for k, _, _ in yearly_all}

for cm in [x["name"] for x in config["climate"]["models"]]:
    if cm in done:
        continue
    t0 = time.time()
    obs_t_all, obs_all = ctx["obs_t"], ctx["obs"]
    ov = (pj._years(obs_t_all) >= h0) & (pj._years(obs_t_all) <= h1)
    obs_t = obs_t_all[ov]
    hist_t, hist_raw, _ = pj.nex_cells(config, cm, "historical", (h0, h1))
    fut = {s: pj.nex_cells(config, cm, s, tuple(config["climate"]["years"]["future"]))[:2] for s in pc["scenarios"]}
    full_t = {s: pj.concat_time(hist_t, fut[s][0]) for s in pc["scenarios"]}
    yearly = {(s, v): [] for s in pc["scenarios"] for v in MODELS}
    monthly = {(s, v): [] for s in pc["scenarios"] for v in MODELS}
    dec = {(g, v): [] for g in ["full", *GROUPS] for v in DEC_MODELS}
    for chunk in np.array_split(np.arange(n_cells), pc["cell_chunks"]):
        sub = lambda d: {v: d[v][:, chunk] for v in pj.VARS}  # noqa: E731
        series = [(fut[s][0], sub(fut[s][1])) for s in pc["scenarios"]]
        h_q, f_q = pj.qdm(obs_t, sub({v: obs_all[v][ov] for v in pj.VARS}), hist_t, sub(hist_raw), series)
        for si, s in enumerate(pc["scenarios"]):
            t = full_t[s]
            base = {v: np.concatenate([h_q[v], f_q[si][v]]) for v in pj.VARS}
            cols = scorer.features(t, base, chunk)
            cols["pr_daily"] = base["pr"]
            risks = scorer.risk(cols, chunk, MODELS)
            for v, r in risks.items():
                yearly[(s, v)].append((chunk, pj.yearly_summary(t, r, cols, ctx["cell_max"], chunk, config)))
                monthly[(s, v)].append((len(chunk), pj.monthly_regional(t, r)))
            if DECOMPOSE and s == "ssp585":
                y = pj._years(t)
                bsel = (y >= 1991) & (y <= 2020)
                fsel = (y >= 2071) & (y <= 2100)
                first = int(np.argmax(fsel))     # only the late-century days change; score just those
                for v in DEC_MODELS:
                    dec[("full", v)].append((len(chunk), pj.monthly_regional(t, risks[v])))
                for g, names in GROUPS.items():
                    c2 = remove_shift(cols, t, names, bsel, fsel)
                    rr = scorer.risk(c2, chunk, DEC_MODELS, first_day=first)
                    for v, r in rr.items():
                        dec[(g, v)].append((len(chunk), pj.monthly_regional(t, r)))
                    del rr, c2
            del cols, base, risks
        log.info("%s: chunk of %d cells (%.1f min)", cm, len(chunk), (time.time() - t0) / 60)
    for (s, v), parts in yearly.items():
        years = parts[0][1]["years"]
        arr = {}
        for name in parts[0][1]:
            if name == "years":
                continue
            a = np.full((len(years), n_cells), np.nan, dtype="float32")
            for chunk, ys in parts:
                a[:, chunk] = ys[name]
            arr[name] = a
        yearly_all.append(((cm, s, "qdm", v), years, arr))

    def merge(parts, **keys):
        tot = sum(n for n, _ in parts)
        df = parts[0][1][["year", "month"]].copy()
        df["risk"] = sum(n * m["risk"].to_numpy() for n, m in parts) / tot
        for k, val in keys.items():
            df[k] = val
        return df
    monthly_all += [merge(p, climate_model=cm, scenario=s, version=v) for (s, v), p in monthly.items()]
    if DECOMPOSE:
        dec_all += [merge(p, climate_model=cm, group=g, version=v) for (g, v), p in dec.items()]
    joblib.dump((yearly_all, monthly_all, dec_all), done_path)
    log.info("%s done (%.1f min)", cm, (time.time() - t0) / 60)

changes, _ = pj.change_tables(config, yearly_all)
changes.to_csv(OUT / "followup_changes.csv", index=False)
pj.ensemble_summary(changes).to_csv(OUT / "followup_ensemble_summary.csv", index=False)
pd.concat(monthly_all).to_csv(OUT / "followup_monthly_regional_risk.csv", index=False)
if DECOMPOSE:
    pd.concat(dec_all).to_csv(OUT / "followup_decomposition_monthly.csv", index=False)
log.info("DONE")
