"""Southeast by-month change tables for Milestone 5a (audit finding 4.1; owner decision 2b).

Run from the repo root:
  python docs/analysis/m5a_se_tables.py <followup_out_dir>

1. monthly_changes_with_noise.csv: for each climate model, scenario, method and fire-model version,
   the ratio of mean regional risk in each calendar month (2041-70 or 2071-2100 vs 1991-2020), the
   whole-year ratio, and a 5-95 % noise band from resampling years within each window (300 draws).
   The band shows how much a single run's 30-year mean could move by chance.
2. followup_decomposition_{by_model,summary}.csv: check 3 of m5a_followup_rules.md. A group's
   contribution is (ratio with its mean change removed) minus (full ratio).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire.config import load_config  # noqa: E402
from wildfire.milestone2 import published_dir  # noqa: E402

config = load_config("southeast")
OUT = published_dir(config) / "milestone5a" / "milestone5a_v1"
FOLLOW = Path(sys.argv[1])
rng = np.random.default_rng(0)

m = pd.read_csv(OUT / "monthly_regional_risk.csv")
rows = []
for (cm, s, me, v), g in m.groupby(["climate_model", "scenario", "method", "version"]):
    p = g.pivot(index="year", columns="month", values="risk")
    b = p.loc[1991:2020]
    for win, (a0, a1) in {"mid_century 2041-2070": (2041, 2070), "late_century 2071-2100": (2071, 2100)}.items():
        f = p.loc[a0:a1]
        r = f.mean() / b.mean()
        bs = np.array([(f.iloc[rng.choice(len(f), len(f))].mean() / b.iloc[rng.choice(len(b), len(b))].mean()).values
                       for _ in range(300)])
        lo, hi = np.nanpercentile(bs, 5, 0), np.nanpercentile(bs, 95, 0)
        ann = f.mean().sum() / b.mean().sum()
        for mo in range(1, 13):
            rows.append(dict(climate_model=cm, scenario=s, method=me, version=v, window=win, month=mo,
                             ratio=r[mo], ratio_noise_p05=lo[mo - 1], ratio_noise_p95=hi[mo - 1], annual_ratio=ann,
                             base_risk_1e4=b.mean()[mo] * 1e4, future_risk_1e4=f.mean()[mo] * 1e4))
pd.DataFrame(rows).to_csv(OUT / "monthly_changes_with_noise.csv", index=False)

d = pd.read_csv(FOLLOW / "followup_decomposition_monthly.csv")
base = d[(d.group == "full") & d.year.between(1991, 2020)].groupby(["climate_model", "version", "month"]).risk.mean()
fut = d[d.year.between(2071, 2100)].groupby(["climate_model", "version", "group", "month"]).risk.mean()
r = (fut / base.reindex(fut.index.droplevel("group")).values).rename("ratio").reset_index()
full = r[r.group == "full"].set_index(["climate_model", "version", "month"]).ratio
r["contrib"] = r.ratio - full.reindex(pd.MultiIndex.from_frame(r[["climate_model", "version", "month"]])).values
r.to_csv(OUT / "followup_decomposition_by_model.csv", index=False)
r.groupby(["version", "group", "month"]).agg(
    ratio_median=("ratio", "median"), contribution_median=("contrib", "median"),
    contribution_min=("contrib", "min"), contribution_max=("contrib", "max"),
).reset_index().to_csv(OUT / "followup_decomposition_summary.csv", index=False)
