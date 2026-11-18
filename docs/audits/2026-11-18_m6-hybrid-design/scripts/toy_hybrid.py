"""Toy test of the Milestone 6 H1 hybrid logic (design check 2026-11-18). Synthetic data only.

One calendar month, C cells on a line, Y years x 30 days. Weather is built from spatially
correlated AR(1) Gaussian fields, so extremes cluster in space and persist in time:
  wet day   : latent rain field above a threshold (~30 % wet)
  tmax      : smooth field, cooler on wet days
  vpd       : rho * tmax + noise, lower on wet days (by `contrast`)
  tmin, wind: correlated / independent fields
"Observed" has rho = 0.8; the "model" has rho = 0.2 (like the SE models' 0.11-0.38 vs 0.74).
The model is quantile-mapped per cell and variable onto the observed values ("QDM" for the
historical run), then corrected four ways:
  qdm      : nothing more
  mbcn     : project code mbcn.apply_mbcn on all 5 variables (rain jittered, as in 5a)
  hybrid   : design H1 - rain untouched; mbcn_ranks per cell on (tmax,tmin,vpd,wind) separately
             on wet and dry days; QDM values reshuffled only within each group
  hybrid_pooled : variant - same per-group iterations, but the iterated values are put back in
             observed units and ranked across the whole month, so the month's QDM values are
             reassigned across groups (rain still untouched)
Metrics, median over cells unless stated:
  rho_tv      Spearman(tmax, vpd)                 (check B's statistic)
  rho_tv_dry  same, dry days only
  vpd_dry_wet mean VPD on dry days minus wet days (rain-VPD contrast)
  lag1_vpd    lag-1 autocorrelation of VPD within each year
  coh_d1/d5   Spearman of VPD between cells 1 and 5 apart (spatial coherence)
  p99_count   cells above own 95th pct of a risk proxy on the 99th-percentile day (check C stat)
  dry_mean/dry_p95  dry-spell length (check A)
Run from the repo root:  python docs/audits/2026-11-18_m6-hybrid-design/scripts/toy_hybrid.py
"""
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire import mbcn  # noqa: E402

C, Y, D = 60, 24, 30
N = Y * D


def fields(rng, k, phi, L):
    """k spatially correlated AR(1) fields, shape (k, N, C), unit variance, restarting each year."""
    dist = np.abs(np.subtract.outer(np.arange(C), np.arange(C)))
    chol = np.linalg.cholesky(np.exp(-dist / L) + 1e-9 * np.eye(C))
    out = np.empty((k, N, C))
    for j in range(k):
        e = rng.standard_normal((N, C)) @ chol.T
        x = np.empty((N, C))
        for t in range(N):
            x[t] = e[t] if t % D == 0 else phi * x[t - 1] + np.sqrt(1 - phi ** 2) * e[t]
        out[j] = x
    return out


def world(rng, rho, contrast):
    g_r, g_t, g_v, g_n, g_u = fields(rng, 5, phi=0.7, L=12.0)
    wet = g_r > 0.52                                      # ~30 % wet days
    rain = np.where(wet, np.exp(1.0 + 0.8 * g_r + 0.5 * rng.standard_normal((N, C))), 0.0)
    rain = np.where(wet, np.maximum(rain, 1.0), 0.0)
    tmax = 25 + 4 * g_t - 2.0 * wet
    vlat = rho * g_t + np.sqrt(1 - rho ** 2) * g_v - contrast * wet
    vpd = np.exp(0.3 + 0.35 * vlat)
    tmin = tmax - 10 + 2.5 * g_n
    wind = np.exp(1.2 + 0.3 * g_u)
    return {"tmax": tmax, "tmin": tmin, "pr": rain, "vpd": vpd, "wind": wind}


def qdm_hist(model, obs, rng):
    """Empirical quantile mapping of every model cell/variable onto the observed values."""
    out = {}
    for v in model:
        m = model[v] + (rng.uniform(0, 1e-6, model[v].shape) if v == "pr" else 0)
        r = np.argsort(np.argsort(m, axis=0), axis=0)
        out[v] = np.take_along_axis(np.sort(obs[v], axis=0), r, axis=0)
    return out


V4 = ["tmax", "tmin", "vpd", "wind"]


def hybrid(obs, q, pooled=False, min_n=30, seed=0):
    out = {v: q[v].copy() for v in q}
    skipped = 0
    o_wet, h_wet = obs["pr"] >= 1.0, q["pr"] >= 1.0
    for c in range(C):
        it_all = np.empty((N, len(V4)))
        for g in (True, False):
            so, sh = o_wet[:, c] == g, h_wet[:, c] == g
            if min(so.sum(), sh.sum()) < min_n:
                skipped += 1
                it_all[sh] = np.nan
                continue
            o = np.stack([obs[v][so, c] for v in V4], -1)[:, None, :]
            h = np.stack([q[v][sh, c] for v in V4], -1)[:, None, :]
            h_it, _ = mbcn.mbcn_ranks(o, h, [], n_iter=20, seed=seed + c)
            if pooled:   # back to observed units of this group so groups can be ranked together
                it_all[sh] = h_it[:, 0, :] * (o[:, 0].std(0) + 1e-9) + o[:, 0].mean(0)
            else:
                new = mbcn.shuffle(h, h_it)[:, 0, :]
                for j, v in enumerate(V4):
                    out[v][sh, c] = new[:, j]
        if pooled and np.isfinite(it_all).all():
            h_all = np.stack([q[v][:, c] for v in V4], -1)[:, None, :]
            new = mbcn.shuffle(h_all, it_all[:, None, :])[:, 0, :]
            for j, v in enumerate(V4):
                out[v][:, c] = new[:, j]
    return out, skipped


def spearman_cols(a, b):
    ra = np.argsort(np.argsort(a, 0), 0).astype(float)
    rb = np.argsort(np.argsort(b, 0), 0).astype(float)
    ra -= ra.mean(0); rb -= rb.mean(0)
    return (ra * rb).sum(0) / np.sqrt((ra ** 2).sum(0) * (rb ** 2).sum(0))


def dry_spells(pr):
    lens = []
    for c in range(C):
        for y in range(Y):
            run = 0
            for x in pr[y * D:(y + 1) * D, c]:
                if x < 1.0:
                    run += 1
                elif run:
                    lens.append(run); run = 0
            if run:
                lens.append(run)
    return np.mean(lens), np.percentile(lens, 95)


def metrics(w):
    wet = w["pr"] >= 1.0
    tv_dry = [pd.Series(w["tmax"][~wet[:, c], c]).corr(pd.Series(w["vpd"][~wet[:, c], c]),
                                                         method="spearman") for c in range(C)]
    v = w["vpd"]
    same_year = (np.arange(N - 1) % D) != D - 1
    lag1 = [np.corrcoef(v[:-1][same_year, c], v[1:][same_year, c])[0, 1] for c in range(C)]
    rv = np.argsort(np.argsort(v, 0), 0)
    coh = {d: np.median([np.corrcoef(rv[:, c], rv[:, c + d])[0, 1] for c in range(C - d)])
           for d in (1, 5)}
    # risk proxy: today's VPD, 7-day mean VPD within the year, tmax, wet day
    v7 = np.vstack([pd.DataFrame(v[y * D:(y + 1) * D]).rolling(7, min_periods=1).mean().to_numpy()
                    for y in range(Y)])
    z = lambda x: (x - x.mean(0)) / x.std(0)  # noqa: E731
    risk = z(np.log(v)) + z(np.log(v7)) + 0.5 * z(w["tmax"]) - 1.0 * wet
    cnt = (risk > np.percentile(risk, 95, axis=0)).sum(1)
    dm, d95 = dry_spells(w["pr"])
    return {"rho_tv": np.median(spearman_cols(w["tmax"], v)), "rho_tv_dry": np.median(tv_dry),
            "vpd_dry_wet": np.median(v[~wet].mean() - v[wet].mean()),
            "lag1_vpd": np.median(lag1), "coh_d1": coh[1], "coh_d5": coh[5],
            "p99_count": np.percentile(cnt, 99), "dry_mean": dm, "dry_p95": d95}


def run(seed, model_contrast):
    rng = np.random.default_rng(seed)
    obs = world(rng, rho=0.8, contrast=0.8)
    mod = world(rng, rho=0.2, contrast=model_contrast)
    q = qdm_hist(mod, obs, rng)
    # full MBCn exactly as mbcn.apply_mbcn does it for one month (apply_mbcn itself needs all
    # 12 calendar months present, so its inner steps are called directly)
    v5 = ["tmax", "tmin", "pr", "vpd", "wind"]
    is_ratio = np.array([v in {"pr", "vpd", "wind"} for v in v5])
    O = np.stack([obs[v] for v in v5], -1).astype("float32")
    H = np.stack([q[v] for v in v5], -1).astype("float32")
    jr = np.random.default_rng(seed + 101)
    h_it, _ = mbcn.mbcn_ranks(mbcn.jitter_zeros(O, is_ratio, jr), mbcn.jitter_zeros(H, is_ratio, jr),
                              [], n_iter=20, seed=seed + 1)
    Hn = mbcn.shuffle(H, h_it)
    m_full = {v: Hn[..., j].astype("float64") for j, v in enumerate(v5)}
    t0 = time.time()
    h1, skipped = hybrid(obs, q, seed=seed)
    t_h1 = (time.time() - t0) / (2 * C)
    h1p, _ = hybrid(obs, q, pooled=True, seed=seed)
    assert all(np.array_equal(h1["pr"], q["pr"]) for _ in [0]), "rain changed"
    wet = q["pr"] >= 1.0
    for v in V4:   # within-group sorted values equal QDM's (design test 2)
        for c in range(0, C, 7):
            for g in (wet[:, c], ~wet[:, c]):
                assert np.allclose(np.sort(h1[v][g, c]), np.sort(q[v][g, c]))
    rows = []
    for name, w in [("obs", obs), ("qdm", q), ("mbcn", m_full), ("hybrid", h1),
                    ("hybrid_pooled", h1p)]:
        rows.append({"seed": seed, "model_contrast": model_contrast, "method": name, **metrics(w)})
    return rows, skipped, t_h1


if __name__ == "__main__":
    allrows, times = [], []
    for model_contrast in (0.8, 0.2):
        for seed in (1, 2, 3):
            rows, skipped, t = run(seed, model_contrast)
            allrows += rows
            times.append(t)
    df = pd.DataFrame(allrows)
    pd.set_option("display.width", 200)
    summ = df.groupby(["model_contrast", "method"], sort=False).mean(numeric_only=True).drop(columns="seed")
    print(summ.round(3).to_string())
    # check B closure and check C (as written, and paired vs QDM), per seed
    print("\nCheck B closure of the rho_tv gap and check C log ratios, per seed:")
    for (mc, s), g in df.groupby(["model_contrast", "seed"]):
        g = g.set_index("method")
        gap = g.loc["obs", "rho_tv"] - g.loc["qdm", "rho_tv"]
        line = [f"contrast={mc} seed={s}"]
        for m in ("mbcn", "hybrid", "hybrid_pooled"):
            clos = (g.loc[m, "rho_tv"] - g.loc["qdm", "rho_tv"]) / gap
            lr_obs = np.log(g.loc[m, "p99_count"] / g.loc["obs", "p99_count"])
            lr_qdm = np.log(g.loc[m, "p99_count"] / g.loc["qdm", "p99_count"])
            line.append(f"{m}: B={clos:.2f} logC_vs_obs={lr_obs:+.3f} vs_qdm={lr_qdm:+.3f}")
        print("  " + " | ".join(line))
    print(f"\nPer-cell, per-group mbcn_ranks time (n~{N//3}-{2*N//3} days, 4 vars, 20 iter): "
          f"{np.mean(times)*1000:.1f} ms")
