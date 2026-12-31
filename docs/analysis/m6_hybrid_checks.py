"""Milestone 6 hybrid: the owner-confirmed checks (docs/analysis/m6_hybrid_design.md, revision of
2026-11-19), Southeast, historical runs 1992-2014 only (stage 1).

Run from the repo root:  python docs/analysis/m6_hybrid_checks.py [--models A B ...]

Pass 1 measures QDM's dry-minus-wet contrast and picks the within-group or pooled variant.
Pass 2 builds QDM, MBCn and the hybrid for each climate model from the same files, scores them
with both fire models, and computes checks A, B, C, P1, P2, D, E. Writes
data/published/southeast/milestone6/milestone6_v1/hybrid_*.csv.
"""
import logging
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire import hybrid as hy  # noqa: E402
from wildfire import projections as pj  # noqa: E402
from wildfire import strain as st  # noqa: E402
from wildfire import strain_run as sr  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import _anomalies, _spearman_by_cell, published_dir  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("hybrid")
config = load_config("southeast")
OUT = published_dir(config) / "milestone6" / "milestone6_v1"
OUT.mkdir(parents=True, exist_ok=True)
# Guard added 2026-12-25 (design-check finding 7.3): these published tables are never replaced.
if any(OUT.glob("hybrid_*.csv")):
    raise SystemExit(f"{OUT} already holds the Milestone 6 check tables; point OUT somewhere new to rerun")
SEASON = config["region"]["fire_season_months"]
SUMMER = [5, 6, 7, 8, 9]
models = sys.argv[sys.argv.index("--models") + 1:] if "--models" in sys.argv else [m["name"] for m in config["climate"]["models"]]
h0, h1 = config["periods"]["bias_adjust_overlap"]


def obs_overlap():
    t, o = pj.obs_cells(config)
    y = pj._years(t)
    sel = (y >= h0) & (y <= h1)
    return t[sel], {v: a[sel] for v, a in o.items()}


def contrast(d, t, var):
    """Median over cells and months of (dry-day mean - wet-day mean), 1992-2014."""
    y, m = pj._years(t), pj._months(t)
    keep = (y >= 1992) & (y <= 2014)
    out = []
    for mo in range(1, 13):
        s = keep & (m == mo)
        x, wet = d[var][s], d["pr"][s] >= 1
        with np.errstate(all="ignore"):
            out.append(np.nanmean(np.where(~wet, x, np.nan), 0) - np.nanmean(np.where(wet, x, np.nan), 0))
    return float(np.nanmedian(np.array(out)))


def weather_stats(d, t, months_sel, tag):
    y, m = pj._years(t), pj._months(t)
    keep = (y >= 1992) & (y <= 2014)
    an = {v: _anomalies(d[v], m) for v in ("tmax", "vpd")}
    s = keep & np.isin(m, months_sel)
    l1 = []
    a = an["vpd"]
    for c in range(a.shape[1]):
        x0, x1 = a[:-1, c][s[1:]], a[1:, c][s[1:]]
        ok = np.isfinite(x0) & np.isfinite(x1)
        if ok.sum() > 30:
            l1.append(np.corrcoef(x0[ok], x1[ok])[0, 1])
    v30 = pd.DataFrame(d["vpd"]).rolling(30, min_periods=30).mean().to_numpy()
    with np.errstate(all="ignore"):
        sd30 = float(np.nanmedian(np.nanstd(_anomalies(v30, m)[s], axis=0)))
    return {f"B_corr_tmax_vpd_{tag}": _spearman_by_cell(an["tmax"][s], an["vpd"][s]),
            f"P1_lag1_vpd_{tag}": float(np.nanmedian(l1)), f"P2_sd_vpd30_{tag}": sd30}


def risk_for(scorer, t, base, models_):
    n = base["vpd"].shape[1]
    out = {k: np.full((len(t), n), np.nan, dtype="float32") for k in models_}
    for chunk in np.array_split(np.arange(n), config["projections"]["cell_chunks"]):
        cols = scorer.features(t, {v: base[v][:, chunk] for v in pj.VARS}, chunk)
        for k, r in scorer.risk(cols, chunk, models_).items():
            out[k][:, chunk] = r
        del cols
    return out


def cluster_p99(t, x):
    y = pj._years(t)
    sel = (y >= 1993) & (y <= 2014) & np.isin(pj._months(t), SEASON)
    x = x[sel]
    with np.errstate(invalid="ignore"):
        c = (x > np.nanpercentile(x, config["projections"]["extreme_percentile"], axis=0)).sum(1)
    return float(np.percentile(c, 99))


def season_mean(t, x):
    y = pj._years(t)
    sel = (y >= 1992) & (y <= 2014) & np.isin(pj._months(t), SEASON)
    return float(np.nanmean(np.nanmean(x[sel], axis=1)))


def main():
    t0 = time.time()
    obs_t, obs = obs_overlap()
    mo = {"obs": pj._months(obs_t)}
    # ---------------------------------------------------------------- pass 1: wet/dry contrast
    crow = [{"model": "gridMET", "vpd": contrast(obs, obs_t, "vpd"), "tmax": contrast(obs, obs_t, "tmax")}]
    for cm in models:
        ht, hraw, _ = pj.nex_cells(config, cm, "historical", (h0, h1))
        hq, _ = pj.qdm(obs_t, obs, ht, hraw, [])
        crow.append({"model": cm, "vpd": contrast(hq, ht, "vpd"), "tmax": contrast(hq, ht, "tmax")})
        del hraw, hq
    con = pd.DataFrame(crow)
    g = con.iloc[0]
    con["vpd_rel_diff"] = (con.vpd - g.vpd) / abs(g.vpd)
    con["tmax_rel_diff"] = (con.tmax - g.tmax) / abs(g.tmax)
    off = max(abs(con.vpd_rel_diff.iloc[1:].median()), abs(con.tmax_rel_diff.iloc[1:].median()))
    pooled = bool(off > 0.25)
    con["variant_chosen"] = "pooled" if pooled else "within_group"
    con.to_csv(OUT / "hybrid_contrast.csv", index=False)
    log.info("contrast:\n%s\n-> variant: %s (median relative difference %.2f)", con.round(3).to_string(),
             "pooled" if pooled else "within-group", off)

    # ---------------------------------------------------------------- pass 2: methods, scores, checks
    bundle = joblib.load(config["paths"]["models"] / "milestone5a_v1.joblib")
    ctx = pj.observed_context(config)
    ctx["data"].columns.clear()
    scorer = pj.Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
    lat, lon = ctx["data"].cells["lat"].to_numpy(), ctx["data"].cells["lon"].to_numpy()
    units = sr.cell_units(config, lat, lon)
    fires = sr.fire_tables(config)
    si = config["strain_index"]
    core = tuple(si["season_core_fraction"])
    rcfg = si["validation"]["realism"]
    rng = np.random.default_rng(config["model"]["random_state"])
    obs_risk = risk_for(scorer, obs_t, obs, bundle["models"])
    wrows = [{"model": "gridMET", "method": "obs", **weather_stats(obs, obs_t, SEASON, "season"),
              **weather_stats(obs, obs_t, SUMMER, "summer")}]
    rrows = [{"model": "gridMET", "method": "obs", "version": v, "count_p99": cluster_p99(obs_t, r),
              "season_mean": season_mean(obs_t, r)} for v, r in obs_risk.items()]
    # realism reference: H-all with the stage-1 baseline (1992-2014, same years as every method)
    hall = {}
    for ver in bundle["models"]:
        ds = st.read_daily_risk(config["paths"]["processed"] / "milestone5b_v1" / f"hindcast_Hall_{ver}.nc")
        res = st.strain_index(ds["risk"].to_numpy(), pd.DatetimeIndex(ds["time"].to_numpy()),
                              sr.cell_units(config, ds["lat"].to_numpy(), ds["lon"].to_numpy()), si, (1992, 2014),
                              unit_scales=fires["scales"])
        ds.close()
        hall[ver] = sr.yearly_realism_stats(res, (1992, 2014), core)
    real_rows, misc = [], []
    for cm in models:
        ht, hraw, _ = pj.nex_cells(config, cm, "historical", (h0, h1))
        hq, _ = pj.qdm(obs_t, obs, ht, hraw, [])
        mst = {}
        hm, _ = pj.apply_mbcn(config, obs_t, obs, ht, hq, [], [], mst)
        hst = {}
        hh, _ = hy.apply_hybrid(obs, hq, [], {"obs": mo["obs"], "hist": pj._months(ht), "blocks": []},
                                n_iter=config["projections"]["mbcn"]["n_iter"], seed=config["model"]["random_state"],
                                pooled=pooled, stats=hst)
        same_rain = bool(np.array_equal(hh["pr"], hq["pr"], equal_nan=True))
        misc.append({"model": cm, "A_rain_identical": same_rain, "impossible_days_qdm": hy.impossible_days(hq),
                     "impossible_days_mbcn": hy.impossible_days(hm), "impossible_days_hybrid": hy.impossible_days(hh),
                     **{f"hybrid_{k}": v for k, v in hst.items()}})
        tt = pj.to_datetime(ht)
        for name, d in (("qdm", hq), ("mbcn", hm), ("hybrid", hh)):
            wrows.append({"model": cm, "method": name, **weather_stats(d, ht, SEASON, "season"),
                          **weather_stats(d, ht, SUMMER, "summer")})
            risk = risk_for(scorer, ht, d, bundle["models"])
            for ver, r in risk.items():
                rrows.append({"model": cm, "method": name, "version": ver, "count_p99": cluster_p99(ht, r),
                              "season_mean": season_mean(ht, r)})
                res = st.strain_index(r, tt, units, si, (1991, 2014), unit_scales=fires["scales"])
                ms = sr.yearly_realism_stats(res, (1992, 2014), core)
                real_rows.append(sr.realism(ms, hall[ver], rcfg, rng).assign(model=cm, method=name, version=ver))
            del risk
        log.info("%s done (%.1f min); rain identical %s; hybrid groups %s", cm, (time.time() - t0) / 60, same_rain, hst)
        del hraw, hq, hm, hh
        pd.DataFrame(misc).to_csv(OUT / "hybrid_misc.csv", index=False)
        pd.DataFrame(wrows).to_csv(OUT / "hybrid_weather_stats.csv", index=False)
        pd.DataFrame(rrows).to_csv(OUT / "hybrid_risk_stats.csv", index=False)
        pd.concat(real_rows).to_csv(OUT / "hybrid_realism.csv", index=False)
    evaluate()


def evaluate():
    w = pd.read_csv(OUT / "hybrid_weather_stats.csv")
    r = pd.read_csv(OUT / "hybrid_risk_stats.csv")
    re = pd.read_csv(OUT / "hybrid_realism.csv")
    misc = pd.read_csv(OUT / "hybrid_misc.csv")
    g = w[w.method == "obs"].iloc[0]
    W = w[w.method != "obs"].pivot(index="model", columns="method")
    rows = []
    rows.append({"check": "A", "detail": "rain identical to QDM in every model", "value": bool(misc.A_rain_identical.all()),
                 "threshold": "all True", "passes": bool(misc.A_rain_identical.all())})
    gap = g.B_corr_tmax_vpd_season - W[("B_corr_tmax_vpd_season", "qdm")]
    closed = (W[("B_corr_tmax_vpd_season", "hybrid")] - W[("B_corr_tmax_vpd_season", "qdm")]) / gap
    nb = int((closed >= 0.5).sum())
    rows.append({"check": "B", "detail": f"share of gap closed per model: {closed.round(2).to_dict()}", "value": nb,
                 "threshold": ">= 5 of 6 models close >= 50 %", "passes": nb >= 5})
    for chk, col in (("P1", "P1_lag1_vpd_season"), ("P2", "P2_sd_vpd30_season")):
        hyb = (W[(col, "hybrid")] - W[(col, "qdm")]).median()
        mb = (W[(col, "mbcn")] - W[(col, "qdm")]).median()
        ok = bool(mb >= 0 or hyb >= 0.5 * mb)
        rows.append({"check": chk, "detail": f"median(hybrid-QDM) {hyb:.4f}; median(MBCn-QDM) {mb:.4f}", "value": hyb,
                     "threshold": f">= {0.5 * mb:.4f}" + (" (MBCn shows no loss: auto-pass)" if mb >= 0 else ""), "passes": ok})
    R = r[r.method != "obs"].pivot_table(index=["model", "version"], columns="method", values=["count_p99", "season_mean"])
    for ver in ("tfree", "tcons"):
        x = R.xs(ver, level="version")
        hyb = np.log(x[("count_p99", "hybrid")] / x[("count_p99", "qdm")]).median()
        mb = np.log(x[("count_p99", "mbcn")] / x[("count_p99", "qdm")]).median()
        ok = bool(mb >= 0 or hyb >= 0.5 * mb)
        rows.append({"check": f"C ({ver})", "detail": f"median log(hybrid/QDM) {hyb:.3f}; median log(MBCn/QDM) {mb:.3f}",
                     "value": hyb, "threshold": f">= {0.5 * mb:.3f}", "passes": ok})
    gm = r[(r.method == "obs") & (r.version == "tfree")].season_mean.iloc[0]
    x = R.xs("tfree", level="version")["season_mean"]
    d = {m: float(np.median(np.abs(np.log(x[m] / gm)))) for m in ("qdm", "mbcn", "hybrid")}
    thr = min(d["qdm"], d["mbcn"]) + 0.042
    rows.append({"check": "E", "detail": f"median |log(method / gridMET-driven)|: {({k: round(v, 3) for k, v in d.items()})}",
                 "value": d["hybrid"], "threshold": f"<= {thr:.3f}", "passes": d["hybrid"] <= thr})
    hy_flags = int(re[(re.method == "hybrid")].groupby(["model", "version"]).flagged.any().sum())
    other = {m: int(re[re.method == m].groupby(["model", "version"]).flagged.any().sum()) for m in ("qdm", "mbcn")}
    rows.append({"check": "D", "detail": f"model x version comparisons flagged: hybrid {hy_flags}, QDM {other['qdm']}, MBCn {other['mbcn']} (of 12)",
                 "value": hy_flags, "threshold": "<= 2 of 12", "passes": hy_flags <= 2})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "hybrid_checks.csv", index=False)
    log.info("CHECKS:\n%s", out.to_string())


if __name__ == "__main__":
    if "--evaluate" in sys.argv:
        evaluate()
    else:
        main()
