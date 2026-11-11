"""Design-check toy run (reviewer, 2026-11-10). Read-only.

Runs the prep branch's strain-index code on the 1992-2020 BASELINE SLICE of ONE climate-model
risk file per region (ACCESS-CM2, ssp245, QDM, temperature-free), to test the logic of the rules:
- how concentrated the unit weights are (effective number of units);
- whether the 95th-percentile high-day rule is degenerate (ties) and its realised share;
- how far "high weighted-index day" differs from "regional total expected starts in its top 5 %";
- the month distribution of high days and the 10-90 % core season span (bimodal SE season).
No observed data (gridMET hindcast, PL, fires) is touched, so no validation statistic is seen.

Usage: python scripts/slice_check.py <prep_branch_checkout> <main_checkout> [weights]
"""
import sys
import numpy as np
import pandas as pd
import xarray as xr

prep, main = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{prep}/src")
from wildfire import strain  # noqa: E402

SI = {"extreme_percentile": 95, "high_simultaneity_quantile": 0.95, "season_core_fraction": [0.1, 0.9]}
BASE = (1992, 2020)
MODE = sys.argv[3] if len(sys.argv) > 3 else "slice"
for region in (["california", "southeast"] if MODE == "slice" else []):
    f = f"{main}/data/processed/{region}/milestone5a_v1/risk_ACCESS-CM2_ssp245_qdm_tfree.nc"
    with xr.open_dataset(f) as ds:
        sl = ds.sel(time=slice("1992-05-01", "2020-12-31"))
        logit = sl["risk_logit"].values.astype("float32")
        lat, lon, times = sl["lat"].values, sl["lon"].values, pd.DatetimeIndex(sl["time"].values)
    risk = 1 / (1 + np.exp(-logit))
    cp = pd.read_csv(f"{prep}/data/published/{region}/strain_prep_v2/cells_psa.csv")
    key = pd.Series(cp["psa"].values, index=pd.MultiIndex.from_arrays([cp.lat.round(3), cp.lon.round(3)]))
    unit = key.reindex(pd.MultiIndex.from_arrays([np.round(lat, 3), np.round(lon, 3)])).values
    print(f"\n===== {region}: {risk.shape} days x cells, {times[0].date()}..{times[-1].date()}, "
          f"cells without PSA {pd.isna(unit).sum()}, NaN {np.isnan(risk).mean():.2%}")
    out = strain.strain_index(risk, times, unit, SI, BASE)
    w = out["weights"].sort_values(ascending=False)
    print(f"units {len(w)}; effective number of units 1/sum(w^2) = {1/(w**2).sum():.1f}; "
          f"top 3 weight share {w.iloc[:3].sum():.2f}; top 3 = {list(w.index[:3])}")
    idx = out["index"]
    print(f"high threshold {out['high_threshold']:.3f}; realised baseline high share {out['baseline_high_share']:.3f}; "
          f"share of days index>0 {(idx>0).mean():.3f}; distinct index values {idx.nunique()}")
    high = idx >= out["high_threshold"]
    # Regional total expected starts in its own top 5 % (the simplest alternative)
    tot = out["unit_load"].sum(axis=1).to_numpy()
    tot_high = tot > np.quantile(tot, 0.95)
    inter = (high.to_numpy() & tot_high).sum()
    print(f"high days {high.sum()}, top-5% regional-total days {tot_high.sum()}, overlap {inter} "
          f"(Jaccard {inter/(high.to_numpy()|tot_high).sum():.2f}); "
          f"Spearman(index, regional total) {pd.Series(idx.values).corr(pd.Series(tot), method='spearman'):.2f}")
    k = out["count_high_threshold"]
    print(f"plain count: high threshold {k} units; realised share {out['count_baseline_high_share']:.3f}")
    m = pd.Series(high.values, index=times).groupby(times.month).sum()
    print("high days by month:", dict(m.astype(int)))
    s = out["season"]
    print("core span days (median, 10th-90th pct across years):",
          s.core_span_days.median(), s.core_span_days.quantile([.1, .9]).round(0).tolist(),
          "| high days per year median", s.high_days.median())
    # SE: how many years have high days in BOTH spring (Feb-May) and autumn (Sep-Dec)?
    hs = pd.Series(high.values, index=times)
    both = sum(1 for y, g in hs.groupby(times.year)
               if g[g.index.month.isin([2, 3, 4, 5])].any() and g[g.index.month.isin([9, 10, 11, 12])].any())
    print(f"years with high days in both spring (Feb-May) and autumn (Sep-Dec): {both} of {times.year.nunique()}")
    del risk, logit, out


def weights_vs_observed(prep, main, region="california"):
    """Model weights (ACCESS-CM2 baseline slice) next to each PSA's cells and observed share of
    >= 1,000-acre fire-days (central fill), to see whether the weights do what decision N intends."""
    f = f"{main}/data/processed/{region}/milestone5a_v1/risk_ACCESS-CM2_ssp245_qdm_tfree.nc"
    with xr.open_dataset(f) as ds:
        sl = ds.sel(time=slice("1992-05-01", "2020-12-31"))
        risk = (1 / (1 + np.exp(-sl["risk_logit"].values.astype("float32"))))
        lat, lon, times = sl["lat"].values, sl["lon"].values, pd.DatetimeIndex(sl["time"].values)
    cp = pd.read_csv(f"{prep}/data/published/{region}/strain_prep_v2/cells_psa.csv")
    key = pd.Series(cp["psa"].values, index=pd.MultiIndex.from_arrays([cp.lat.round(3), cp.lon.round(3)]))
    unit = key.reindex(pd.MultiIndex.from_arrays([np.round(lat, 3), np.round(lon, 3)])).values
    out = strain.strain_index(risk, times, unit, SI, BASE)
    units = pd.read_csv(f"{prep}/data/published/{region}/strain_prep_v2/psa_units.csv").set_index("psa")
    obs = pd.read_csv(f"{prep}/data/published/{region}/strain_prep_v2/simultaneous_fires_daily_psa.csv.gz")
    return out, units, obs


if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[3] == "weights":
    out, units, obs = weights_vs_observed(prep, main)
    print(obs.columns.tolist()[:10], obs.shape)
    t = units[["psa_name", "cells"]].copy()
    t["model_weight"] = out["weights"]
    t["mean_load_all_days"] = out["unit_load"].mean()
    t["load_share_all_days"] = t.mean_load_all_days / t.mean_load_all_days.sum()
    if {"group", "central"} <= set(obs.columns):
        fd = obs[pd.to_datetime(obs.date).dt.year.between(1992, 2020)].groupby("group")["central"].sum()
        t["obs_fire_day_share"] = fd / fd.sum()
    pd.set_option("display.width", 200)
    print(t.sort_values("model_weight", ascending=False).round(3).to_string())
    desert = ["SC12", "SC13", "SC14", "SC15", "SC16"]
    print("desert PSAs: cells share", round(t.loc[desert, "cells"].sum() / t.cells.sum(), 3),
          "model weight", round(t.loc[desert, "model_weight"].sum(), 3),
          "obs fire-day share", round(t.loc[desert].get("obs_fire_day_share", pd.Series(np.nan)).sum(), 3))
