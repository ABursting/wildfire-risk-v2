"""Audit 2026-11-23, check 0: table lookups behind the text comparisons (no compute).
Read-only. Run from the repo root."""
import pandas as pd

P = "data/published"
# (a) strain validation grades, headline 7-day index, primary years
for r in ("california", "southeast"):
    v = pd.read_csv(f"{P}/{r}/milestone5b/milestone5b_v1/validation.csv")
    v = v[(v.smoothing_days == 7)]
    for t, yrs in (("fires_daily", "2015-2024"), ("fires_daily", "1992-2014 in-sample"), ("pl_daily", "1992-2024"), ("pl_annual", "1992-2024")):
        g = v[(v.test == t) & (v.years == yrs)]
        print(r, t, yrs, f"rho/gain {g.value.min():.3f}..{g.value.max():.3f}", "grades", g.grade.value_counts().to_dict(),
              "intervals excluding 0:", int((g.interval_low > 0).sum()), "of", len(g))
# (b) share of the projected increase in SE high days falling outside the validated months (hybrid)
d = pd.read_csv(f"{P}/southeast/milestone5b/milestone5b_v1/high_days_by_month_hybrid.csv")
for (ver, s), g in d.groupby(["version", "scenario"]):
    p = g.pivot_table(index="month", columns="window", values="high_days")
    ch = p.late_century - p.baseline
    print("SE hybrid", ver, s, f"late-century change {ch.sum():.1f} days; outside Feb-Apr/Oct-Nov {ch[~ch.index.isin([2,3,4,10,11])].sum():.1f}")
# (c) historical level and clustering vs gridMET-driven risk, by method and fire model (SE)
h = pd.concat([pd.read_csv(f"{P}/southeast/milestone5a/milestone5a_v1/historical_check.csv"),
               pd.read_csv(f"{P}/southeast/milestone5a/milestone5a_v1/historical_check_hybrid.csv")])
h = h[h.method.isin(["qdm", "mbcn", "hybrid"])]
print(h.groupby(["version", "method"])[["abslog_season_mean", "extreme_cells_mean"]].median().round(3))
# (d) realism flags on the projected runs (5b test 6.3)
for f in ("realism.csv", "realism_hybrid.csv"):
    re = pd.read_csv(f"{P}/southeast/milestone5b/milestone5b_v1/{f}")
    print(f, re[re.flagged == True][["climate_model", "method", "version", "statistic"]].to_string(index=False))  # noqa: E712
# (e) strain agreement by weighting at +2 C (SE hybrid)
e = pd.read_csv(f"{P}/southeast/milestone6/milestone6_v1/ensemble_strain.csv")
e = e[(e.method == "hybrid") & (e.quantity == "high_days_change") & (e.window == "GWL 2.0C")]
print(e[["version", "index_variant", "median", "min", "max", "share_same_sign", "models_agree"]].round(2).to_string(index=False))
