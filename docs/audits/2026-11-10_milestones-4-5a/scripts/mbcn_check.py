"""Audit check (results audit of Milestones 4-5a): the in-house MBCn against an independent
port of Cannon's published MBCn algorithm (R package MBC::MBCn, Cannon 2018 Clim Dyn 50:31),
on one climate model's 1991-2014 historical run for a contiguous block of cells.

Usage (from anywhere; read-only on the repository):
  python mbcn_check.py <repo> <region> <climate_model> <lat0> <lat1> <lon0> <lon1> <out_dir> [nex_dir]

nex_dir: folder holding <model>/<scenario>/<var>/*.nc when the region's raw climate files are not
in the repository's data directory (the Southeast). Outputs CSVs to out_dir.

Compares gridMET (obs), uncorrected model, QDM (project), in-house MBCn (two seeds) and the
reference MBCn on: inter-variable rank correlations, temporal persistence, spatial coherence,
fire-model inputs and the fire model's raw risk (projection models, 1992-2014 fire season).
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

repo, region, cmodel = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
lat0, lat1, lon0, lon1 = map(float, sys.argv[4:8])
out = Path(sys.argv[8]); out.mkdir(parents=True, exist_ok=True)
nex_dir = Path(sys.argv[9]) if len(sys.argv) > 9 else None
sys.path.insert(0, str(repo / "src"))
import os
os.chdir(repo)
import joblib  # noqa: E402
from scipy.stats import rankdata  # noqa: E402

from wildfire import clean, mbcn  # noqa: E402
from wildfire import features as ft  # noqa: E402
from wildfire import projections as pj  # noqa: E402
from wildfire.config import load_config  # noqa: E402

if nex_dir is not None:
    clean.nex_files = lambda config, model, scenario, var: sorted((nex_dir / model / scenario / var).glob("*.nc"))

T0 = time.time()
log = lambda *a: print(f"[{(time.time() - T0) / 60:5.1f} min]", *a, flush=True)  # noqa: E731
config = load_config(region)
VARS = pj.VARS
ctx = pj.observed_context(config)
cells_df = ctx["data"].cells
sel = np.flatnonzero((cells_df.lat >= lat0) & (cells_df.lat <= lat1) & (cells_df.lon >= lon0) & (cells_df.lon <= lon1))
log(f"{len(sel)} cells")
obs_t_all, obs_all = pj.obs_cells(config)
yrs = np.asarray(obs_t_all.year)
ov = (yrs >= 1991) & (yrs <= 2014)
obs_t = obs_t_all[ov]
obs = {v: obs_all[v][ov][:, sel] for v in VARS}
del obs_all
hist_t, hist_raw, _ = pj.nex_cells(config, cmodel, "historical", (1991, 2014))
hist = {v: hist_raw[v][:, sel] for v in VARS}
del hist_raw
log("loaded")
h_qdm, _ = pj.qdm(obs_t, obs, hist_t, hist, [])
months = {"obs": np.asarray(obs_t.month), "hist": np.asarray(hist_t.month), "blocks": []}
seed = config["model"]["random_state"]
h_in, _ = mbcn.apply_mbcn(obs, h_qdm, [], months, VARS, {"pr", "vpd", "wind"}, n_iter=20, seed=seed)
h_in2, _ = mbcn.apply_mbcn(obs, h_qdm, [], months, VARS, {"pr", "vpd", "wind"}, n_iter=20, seed=seed + 7)
log("in-house MBCn done")


# ---------------------------------------------------------------- reference MBCn (Cannon's R code)
def q7(x, tau):
    return np.quantile(x, tau, method="linear")       # R quantile type 7


def qdm_R(oc, mc, mp):
    """MBC::QDM with ratio=FALSE (additive), n.tau = length(m.p), ties='ordered'."""
    tau = np.linspace(0, 1, len(mp))
    qo, qc, qp = q7(oc, tau), q7(mc, tau), q7(mp, tau)
    tau_p = np.interp(mp, qp, tau)
    mhat_p = np.interp(tau_p, tau, qo) + (mp - np.interp(tau_p, tau, qc))
    tau_c = np.interp(mc, qc, tau)
    mhat_c = np.interp(tau_c, tau, qo)
    return mhat_c, mhat_p


def rot_random(k, rng):
    q, r = np.linalg.qr(rng.standard_normal((k, k)))
    return q @ np.diag(np.sign(np.diag(r)))


def mbcn_R(oc, mc_qmap, n_iter, rng, ratio_cols, trace=0.05):
    """MBC::MBCn with qmap.precalc=TRUE, m.p = m.c (calibration period only)."""
    oc = oc.astype("float64").copy(); mc = mc_qmap.astype("float64").copy()
    for j in ratio_cols:              # QDM's ratio handling: values below trace -> uniform(0, trace/2)
        for a in (oc, mc):
            lo = a[:, j] < trace
            a[lo, j] = rng.uniform(1e-6, trace / 2, lo.sum())
    om, osd = oc.mean(0), oc.std(0, ddof=1)
    cm, csd = mc.mean(0), mc.std(0, ddof=1)
    o = (oc - om) / osd; c = (mc - cm) / csd; p = c.copy()
    for _ in range(n_iter):
        rot = rot_random(oc.shape[1], rng)
        Z, Zc, Zp = o @ rot, c @ rot, p @ rot
        for j in range(Z.shape[1]):
            Zc[:, j], Zp[:, j] = qdm_R(Z[:, j], Zc[:, j], Zp[:, j])
        c, p = Zc @ rot.T, Zp @ rot.T
    outc = np.empty_like(mc_qmap)
    for j in range(mc.shape[1]):
        outc[:, j] = np.sort(mc_qmap[:, j])[rankdata(c[:, j], method="ordinal").astype(int) - 1]
    return outc


rng = np.random.default_rng(12345)
h_ref = {v: h_qdm[v].copy() for v in VARS}
ratio_cols = [VARS.index(v) for v in ("pr", "vpd", "wind")]
for m in range(1, 13):
    so, sh = months["obs"] == m, months["hist"] == m
    for c in range(len(sel)):
        O = np.stack([obs[v][so, c] for v in VARS], 1)
        H = np.stack([h_qdm[v][sh, c] for v in VARS], 1)
        if not (np.isfinite(O).all() and np.isfinite(H).all()):
            continue
        R = mbcn_R(O, H, 20, rng, ratio_cols)
        for j, v in enumerate(VARS):
            h_ref[v][sh, c] = R[:, j]
log("reference MBCn done")

series = {"gridMET": (obs_t, obs), "raw model": (hist_t, hist), "QDM": (hist_t, h_qdm),
          "MBCn in-house": (hist_t, h_in), "MBCn in-house seed2": (hist_t, h_in2), "MBCn reference": (hist_t, h_ref)}
season = config["region"]["fire_season_months"]


# ---------------------------------------------------------------- statistics
def spearman_cols(a, b):
    ra = np.apply_along_axis(rankdata, 0, a); rb = np.apply_along_axis(rankdata, 0, b)
    ra -= ra.mean(0); rb -= rb.mean(0)
    return (ra * rb).sum(0) / np.sqrt((ra ** 2).sum(0) * (rb ** 2).sum(0))


PAIRS = [("tmax", "vpd"), ("tmin", "vpd"), ("vpd", "wind"), ("pr", "vpd"), ("tmax", "wind"), ("tmax", "tmin")]
rows = []
for name, (t, d) in series.items():
    mon = np.asarray(t.month)
    yr = np.asarray(t.year)
    r = {"series": name}
    # inter-variable rank correlations, fire-season months, mean over cells and months
    for a, b in PAIRS:
        vals = [np.nanmean(spearman_cols(d[a][mon == m], d[b][mon == m])) for m in season]
        r[f"rho_{a}_{b}"] = float(np.mean(vals))
    # temporal persistence: lag-1 autocorrelation of daily anomalies (from each calendar month's mean)
    for v in ("tmax", "vpd", "wind"):
        x = d[v].astype("float64").copy()
        for m in range(1, 13):
            x[mon == m] -= np.nanmean(x[mon == m], 0)
        same = (mon[1:] == mon[:-1])
        a1, a0 = x[1:][same], x[:-1][same]
        r[f"lag1_{v}"] = float(np.nanmean(np.sum(a1 * a0, 0) / np.sqrt(np.sum(a1 ** 2, 0) * np.sum(a0 ** 2, 0))))
    wet = d["pr"] >= 1.0
    r["p_wet_given_wet"] = float(np.nanmean((wet[1:] & wet[:-1]).sum(0) / np.maximum(wet[:-1].sum(0), 1)))
    r["wet_day_frac"] = float(wet.mean())
    ds_ = ft.dry_streak(d["pr"])
    fs = np.isin(mon, season)
    r["dry_streak_mean_season"] = float(np.nanmean(ds_[fs]))
    v30 = pd.DataFrame(d["vpd"]).rolling(30, min_periods=24).mean().to_numpy()
    r["vpd_mean_30d_sd_season"] = float(np.nanmean(np.nanstd(v30[fs], 0)))
    r["vpd_mean_30d_p95_season"] = float(np.nanmean(np.nanpercentile(v30[fs], 95, 0)))
    ann = pd.DataFrame(d["vpd"][fs]).groupby(yr[fs]).mean()
    r["interannual_sd_season_vpd"] = float(ann.std().mean())
    annp = pd.DataFrame(d["pr"]).groupby(yr).sum()
    r["interannual_sd_annual_pr"] = float(annp.std().mean())
    # spatial coherence: mean correlation of daily VPD anomalies between neighbouring cells (fire season)
    x = d["vpd"].astype("float64").copy()
    for m in range(1, 13):
        x[mon == m] -= np.nanmean(x[mon == m], 0)
    xs = x[fs]
    la, lo = cells_df.lat.to_numpy()[sel], cells_df.lon.to_numpy()[sel]
    cc = np.corrcoef(xs.T)
    nb = (np.abs(la[:, None] - la[None]) + np.abs(lo[:, None] - lo[None])) < 0.26
    np.fill_diagonal(nb, False)
    r["neighbour_corr_vpd_anom"] = float(cc[nb].mean())
    rows.append(r)
stats = pd.DataFrame(rows)
stats.to_csv(out / f"mbcn_stats_{region}_{cmodel}.csv", index=False)
pd.set_option("display.width", 250)
print(stats.round(3).T.to_string())

# similarity of the reorderings
sim = []
for v in VARS:
    for a, b in (("MBCn in-house", "MBCn reference"), ("MBCn in-house", "MBCn in-house seed2"),
                 ("QDM", "MBCn in-house"), ("QDM", "MBCn reference")):
        mon = np.asarray(hist_t.month)
        rho = np.mean([np.nanmean(spearman_cols(series[a][1][v][mon == m], series[b][1][v][mon == m])) for m in season])
        sim.append({"var": v, "a": a, "b": b, "rank_corr_same_days": float(rho)})
sim = pd.DataFrame(sim)
sim.to_csv(out / f"mbcn_similarity_{region}_{cmodel}.csv", index=False)
print(sim.pivot(index="var", columns=["a", "b"], values="rank_corr_same_days").round(3).to_string())

# ---------------------------------------------------------------- downstream: fire-model inputs and risk
bundle = joblib.load(config["paths"]["models"] / "milestone5a_v1.joblib")
scorer = pj.Scorer(config, bundle, ctx["normals"], ctx["static"], ctx["lat"], ctx["cell_max"])
risk_rows = []
for name, (t, d) in series.items():
    if name == "raw model":
        continue
    cols = scorer.features(t, d, sel)
    rk = scorer.risk(cols, sel, bundle["models"])
    yr, mon = np.asarray(t.year), np.asarray(t.month)
    keep = (yr >= 1992) & (yr <= 2014) & np.isin(mon, season)
    row = {"series": name}
    for ver, r in rk.items():
        row[f"risk_season_mean_{ver}"] = float(np.nanmean(r[keep]))
        row[f"risk_season_p99_{ver}"] = float(np.nanpercentile(np.nanmean(r[keep], 1), 99))
    for f in ("dry_streak", "vpd_mean_30d", "vpd_mean_30d_anom", "pr_sum_30d", "wind", "gsi", "tmax_mean_30d_anom"):
        if f in cols:
            row[f"mean_{f}"] = float(np.nanmean(cols[f][keep]))
    risk_rows.append(row)
    for m in range(1, 13):
        mm = (yr >= 1992) & (yr <= 2014) & (mon == m)
        row[f"tfree_m{m:02d}"] = float(np.nanmean(rk["tfree"][mm]))
    log(name, "scored")
risk = pd.DataFrame(risk_rows)
risk.to_csv(out / f"mbcn_risk_{region}_{cmodel}.csv", index=False)
base = risk.set_index("series")
print((base / base.loc["gridMET"]).round(3).T.to_string())
log("done")
