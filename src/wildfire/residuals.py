"""Binned residuals by predictor (owner question, 2026-11-05).

For a 0/1 outcome each row's residual (1 - p or 0 - p) is uninformative on its own, so the
standard check for classifiers is the *binned residual plot* (Gelman & Hill 2007, section 5.6):
sort held-out cell-days by one input, cut them into equal-count bins, and compare the observed
fire-start rate with the mean predicted risk in each bin. A model that is right "on average" can
still under-predict at the dry end and over-predict at the wet end; projections would then be
biased, because the future has more dry days.

Uses the models fitted on 1992-2014 only, scored on 2015-2024 (never seen in fitting), raw
scores (decision G). Because the raw scores over-predict overall in later years (California's
human-caused starts fell), each bin is also shown relative to the overall observed/predicted
ratio: a flat line at 1 means no tilt along that input, whatever the overall level.

Monotone transformations (log, square root) of an input cannot change a tree model's
predictions: splits only depend on the order of values, and gradient boosting bins each input
by its quantiles first. So this check, not a transformation, is what tests the functional form.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from wildfire import dataset as dsm
from wildfire import train as tr

FEATURES = ["vpd", "vpd_anom", "vpd_mean_30d", "tmax", "tmax_mean_30d_anom", "wind", "wind_p95_30d",
            "dry_streak", "pr_sum_30d", "pr_wateryear_to_date_anom", "pr_prev_wet_season_anom", "gsi"]


def binned_table(x: np.ndarray, y: np.ndarray, p: np.ndarray, n_bins: int = 20) -> pd.DataFrame:
    """Equal-count bins of ``x``: observed rate, mean prediction, and a binomial z-score of the
    difference (observed - predicted) / sqrt(sum p(1-p)) per bin."""
    ok = np.isfinite(x)
    x, y, p = x[ok], y[ok], p[ok]
    edges = np.unique(np.quantile(x, np.linspace(0, 1, n_bins + 1)))
    b = np.clip(np.searchsorted(edges, x, side="right") - 1, 0, len(edges) - 2)
    df = pd.DataFrame({"b": b, "x": x, "y": y, "p": p, "v": p * (1 - p)})
    g = df.groupby("b").agg(x_lo=("x", "min"), x_hi=("x", "max"), x_median=("x", "median"), n=("y", "size"),
                            observed=("y", "sum"), predicted=("p", "sum"), var=("v", "sum")).reset_index(drop=True)
    g["obs_over_pred"] = g["observed"] / g["predicted"]
    overall = df["y"].sum() / df["p"].sum()
    g["relative_to_overall"] = g["obs_over_pred"] / overall
    g["z"] = (g["observed"] - g["predicted"]) / np.sqrt(g["var"])
    return g.drop(columns="var")


def binned_residuals(config: dict, bundle: dict, n_bins: int = 20) -> pd.DataFrame:
    """Binned residuals for each input and fire-model version, held-out years, all days and fire
    season. The predicted risk itself is included (``feature = predicted``: a reliability check)."""
    from wildfire.projections import fast_predict
    data = dsm.load_region(config, greenup=True)
    season = config["region"]["fire_season_months"]
    parts = [dsm.table(data, p, "main_gsi") for p in ("validate", "test")]
    X = pd.concat([q[0] for q in parts], ignore_index=True)
    meta = pd.concat([q[1] for q in parts], ignore_index=True)
    Xi = tr.impute(X, bundle["medians"])
    y = meta["start"].to_numpy()
    in_season = meta["month"].isin(season).to_numpy()
    rows = []
    for ver, (model, cols) in bundle["models_1992_2014"].items():
        p = fast_predict(model, Xi[cols].to_numpy(dtype="float32")).astype("float64")
        feats = [f for f in FEATURES if f in cols] + ["predicted"]
        for subset, sel in (("all days", np.ones(len(y), bool)), ("fire season", in_season)):
            for f in feats:
                x = p if f == "predicted" else X[f].to_numpy(dtype="float64")   # un-imputed values
                t = binned_table(x[sel], y[sel], p[sel], n_bins)
                t.insert(0, "bin", np.arange(len(t)))
                t.insert(0, "feature", f)
                t.insert(0, "subset", subset)
                t.insert(0, "version", ver)
                t.insert(0, "region", config["region"]["name"])
                rows.append(t)
    return pd.concat(rows, ignore_index=True)


def summarize(tab: pd.DataFrame) -> pd.DataFrame:
    """One row per (version, subset, feature): how far the bins stray from no tilt."""
    out = []
    for (reg, ver, sub, f), g in tab.groupby(["region", "version", "subset", "feature"], sort=False):
        lo, hi = g.iloc[:3], g.iloc[-3:]
        out.append({"region": reg, "version": ver, "subset": sub, "feature": f,
                    "n_bins_abs_z_gt_2": int((g["z"].abs() > 2).sum()), "n_bins": len(g),
                    "max_abs_z": float(g["z"].abs().max()),
                    "relative_low_3_bins": float(lo["observed"].sum() / lo["predicted"].sum() / (g["observed"].sum() / g["predicted"].sum())),
                    "relative_high_3_bins": float(hi["observed"].sum() / hi["predicted"].sum() / (g["observed"].sum() / g["predicted"].sum())),
                    "observed_in_high_3_bins": int(hi["observed"].sum())})
    return pd.DataFrame(out)


# ============================================================================ follow-up checks
# Owner request 2026-11-06: tell apart two explanations of California's tilt (the model is too
# steep in 30-day VPD, dry streak and wind on held-out 2015-2024):
#   (1) the model is too steep (e.g. forced by the monotonic safeguards), or
#   (2) ignitions on the driest, windiest days fell in recent years for non-weather reasons
#       (e.g. utility power shutoffs since 2019, falling human-caused starts).
# Three checks, each scored with the same tilt-by-year table:
#   A. earlier period: fit 1992-2003, test 2004-2014 (before power shutoffs);
#   B. lightning-caused starts only (fit 1992-2014, test 2015-2024);
#   C. a fully unconstrained model on the same held-out days as the primary model.
# Decision rule, fixed before running (config projections.residual_checks): an input is
# "tilted" in a check if the pooled high-end ratio (top 15 %, relative to the overall ratio)
# is below `tilt_threshold` AND its year-block bootstrap 90 % interval stays below 1.

CHECK_FEATURES = ["vpd_mean_30d", "dry_streak", "wind", "vpd", "tmax"]


def tilt_by_year(x: np.ndarray, y: np.ndarray, p: np.ndarray, years: np.ndarray, q: float = 0.15,
                 n_boot: int = 1000, seed: int = 0) -> dict:
    """Observed/predicted in the top and bottom ``q`` of ``x``, relative to the overall ratio,
    per year and pooled, with a year-block bootstrap interval for the pooled values."""
    ok = np.isfinite(x)
    x, y, p, years = x[ok], y[ok], p[ok], years[ok]
    lo_t, hi_t = np.quantile(x, [q, 1 - q])
    lo, hi = x <= lo_t, x >= hi_t
    yrs = np.unique(years)
    # per-year sums so the bootstrap is cheap
    S = {k: np.array([v[years == yy].sum() for yy in yrs]) for k, v in
         {"y": y, "p": p, "yl": y * lo, "pl": p * lo, "yh": y * hi, "ph": p * hi}.items()}

    def rel(idx):
        ov = S["y"][idx].sum() / S["p"][idx].sum()
        return (S["yl"][idx].sum() / S["pl"][idx].sum()) / ov, (S["yh"][idx].sum() / S["ph"][idx].sum()) / ov

    with np.errstate(divide="ignore", invalid="ignore"):
        per_year = [rel(np.array([i])) for i in range(len(yrs))]
        pooled = rel(np.arange(len(yrs)))
        rng = np.random.default_rng(seed)
        boot = np.array([rel(rng.integers(0, len(yrs), len(yrs))) for _ in range(n_boot)])
    return {"years": yrs, "rel_low_by_year": np.array([r[0] for r in per_year]),
            "rel_high_by_year": np.array([r[1] for r in per_year]),
            "rel_low": pooled[0], "rel_high": pooled[1],
            "rel_high_ci": tuple(np.nanpercentile(boot[:, 1], [5, 95])),
            "rel_low_ci": tuple(np.nanpercentile(boot[:, 0], [5, 95])),
            "fires_high": int(S["yh"].sum()), "fires_low": int(S["yl"].sum()), "fires": int(S["y"].sum())}


def _tilt_rows(check: str, model_name: str, X: pd.DataFrame, meta: pd.DataFrame, p: np.ndarray,
               config: dict) -> list[dict]:
    rc = config["projections"]["residual_checks"]
    rows = []
    for f in CHECK_FEATURES:
        t = tilt_by_year(X[f].to_numpy(dtype="float64"), meta["start"].to_numpy(), p, meta["year"].to_numpy(),
                         q=rc["tail_share"])
        tilted = (t["rel_high"] < rc["tilt_threshold"]) and (t["rel_high_ci"][1] < 1)
        rows.append({"region": config["region"]["name"], "check": check, "model": model_name, "feature": f,
                     "test_years": f"{t['years'].min()}-{t['years'].max()}", "fires": t["fires"],
                     "fires_top": t["fires_high"], "fires_bottom": t["fires_low"],
                     "rel_top": t["rel_high"], "rel_top_ci_lo": t["rel_high_ci"][0], "rel_top_ci_hi": t["rel_high_ci"][1],
                     "rel_bottom": t["rel_low"], "rel_bottom_ci_lo": t["rel_low_ci"][0],
                     "rel_bottom_ci_hi": t["rel_low_ci"][1],
                     "years_top_overpredicted": int(np.nansum(t["rel_high_by_year"] < 1)),
                     "years_bottom_underpredicted": int(np.nansum(t["rel_low_by_year"] > 1)),
                     "n_years": len(t["years"]), "tilted_top": bool(tilted),
                     "rel_top_by_year": " ".join(f"{v:.2f}" for v in t["rel_high_by_year"])})
    return rows


def follow_up_checks(config: dict) -> pd.DataFrame:
    """Checks A-C plus the reference (primary model, 1992-2014 -> 2015-2024), fire season."""
    import dataclasses

    from wildfire import labels as lb
    from wildfire.milestone2 import region_mask
    from wildfire.projections import fast_predict
    mcfg = config["model"]
    season = config["region"]["fire_season_months"]
    fs = config["projections"]["feature_set"]
    cols = dsm.FEATURE_SETS[fs]
    data = dsm.load_region(config, greenup=True)
    rows = []

    def fit_score(d, kind, train_period, test_periods):
        Xtr, mtr = dsm.table(d, train_period, "main_gsi", neg_fraction=mcfg["negative_sample_fraction"],
                             seed=mcfg["random_state"])
        parts = [dsm.table(d, tp, "main_gsi", season_months=season) for tp in test_periods]
        Xte = pd.concat([q[0] for q in parts], ignore_index=True)
        mte = pd.concat([q[1] for q in parts], ignore_index=True)
        med = Xtr.median()
        model = tr.fit_model(tr.make_model(kind, cols, mcfg), tr.impute(Xtr, med)[cols],
                             mtr["start"].to_numpy(), mtr["weight"].to_numpy())
        p = fast_predict(model, tr.impute(Xte, med)[cols].to_numpy(dtype="float32")).astype("float64")
        return Xte, mte, p

    # reference and check C: 1992-2014 -> 2015-2024, constrained (primary) vs fully unconstrained
    for kind, name in (("hgb", "primary (temperature free)"), ("hgb_free", "fully unconstrained")):
        X, m, p = fit_score(data, kind, "train", ("validate", "test"))
        rows += _tilt_rows("reference" if kind == "hgb" else "C: unconstrained", name, X, m, p, config)
    # check A: 1992-2003 -> 2004-2014
    yrs = data.dates.year.to_numpy()
    per = np.where((yrs >= 1992) & (yrs <= 2003), "train", np.where((yrs >= 2004) & (yrs <= 2014), "test", ""))
    dA = dataclasses.replace(data, period=per.astype(object))
    for kind, name in (("hgb", "primary (temperature free)"), ("hgb_free", "fully unconstrained")):
        X, m, p = fit_score(dA, kind, "train", ("test",))
        rows += _tilt_rows("A: earlier period", name, X, m, p, config)
    # check B: lightning-caused starts only
    mask = region_mask(config)
    arrays, _ = lb.build_labels(config, mask, data.dates, include_causes=["Natural"])
    dB = dataclasses.replace(data, start=arrays["start"][:, mask], big=arrays["big"][:, mask],
                             max_acres=arrays["max_acres"][:, mask])
    X, m, p = fit_score(dB, "hgb", "train", ("validate", "test"))
    rows += _tilt_rows("B: lightning only", "primary (temperature free)", X, m, p, config)
    return pd.DataFrame(rows)
