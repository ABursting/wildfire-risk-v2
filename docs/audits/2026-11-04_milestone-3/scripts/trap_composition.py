"""Audit 2: what are the 'highest 30-day VPD' days behind the reported desert trap?
Months and subregions of the top 30-day VPD validation days, and the large-fire rate by
30-day VPD bin, all months vs within-month (training years, sampled table, weighted).
usage: python trap_composition.py <region>
"""
import sys
import numpy as np, pandas as pd
region = sys.argv[1]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
X = pd.read_parquet(f"{C}/X_train.parquet", columns=["vpd_mean_30d", "vpd_mean_30d_anom"]); m = pd.read_parquet(f"{C}/meta_train.parquet")
cells = pd.read_csv(f"{C}/cells.csv")
d = pd.concat([X, m[["month", "cell", "start", "weight"]]], axis=1)
d["sub"] = cells.subregion.to_numpy()[d.cell]
q = np.quantile(d.vpd_mean_30d, [0.02, 0.5, 0.9, 0.98])
print(region, "30-day VPD quantiles (2, 50, 90, 98 %):", q.round(2))
top = d[d.vpd_mean_30d >= q[2]]
print("top 10 % 30-day VPD rows (weighted share): by month", (top.groupby("month").weight.sum() / top.weight.sum()).round(2).to_dict())
print("   by subregion", (top.groupby("sub").weight.sum() / top.weight.sum()).round(2).to_dict())
bins = np.quantile(d.vpd_mean_30d, np.linspace(0, 1, 11))
d["bin"] = np.clip(np.searchsorted(bins, d.vpd_mean_30d, side="right") - 1, 0, 9)
rate = lambda g: 1e4 * g.start.sum() / g.weight.sum()
print("large-fire rate per 10k cell-days by 30-day VPD decile, all months:", d.groupby("bin").apply(rate).round(1).tolist())
# within each month: deciles of 30-day VPD computed within the month
d["mbin"] = d.groupby("month").vpd_mean_30d.transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False))
tab = d.groupby(["month", "mbin"]).apply(rate).unstack().round(1)
print("rate by within-month 30-day VPD quintile (rows = month):"); print(tab.to_string())
# within subregion, all months
tab = d.groupby(["sub", "bin"]).apply(rate).unstack().round(1)
print("rate by 30-day VPD decile within subregion:"); print(tab.to_string())
