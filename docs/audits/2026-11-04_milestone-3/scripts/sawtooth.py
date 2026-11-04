"""Audit 2: calendar-month anomaly reference -> within-month sawtooth in the anomaly inputs?
Mean anomaly by day of month (validation years, all cells), for the 30-day-window anomalies."""
import sys
import numpy as np, pandas as pd
region = sys.argv[1]
C = f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/cache_{region}"
cols = ["vpd_mean_30d_anom", "tmax_mean_30d_anom", "pr_wateryear_to_date_anom", "vpd_anom"]
X = pd.read_parquet(f"{C}/X_validate.parquet", columns=cols); m = pd.read_parquet(f"{C}/meta_validate.parquet", columns=["date", "month"])
d = pd.concat([X, m], axis=1); d["dom"] = pd.to_datetime(d.date).dt.day
for mo in (3, 5, 6, 9, 10, 11):
    g = d[d.month == mo].groupby("dom")[cols].mean()
    print(f"{region} month {mo}: mean anomaly day1 / day15 / last day: " + "; ".join(f"{c} {g[c].iloc[0]:+.2f}/{g[c].iloc[14]:+.2f}/{g[c].iloc[-1]:+.2f}" for c in cols))
# overall within-month amplitude: last-day minus first-day, averaged across months
amp = {c: np.mean([d[d.month == mo].groupby("dom")[c].mean().iloc[-1] - d[d.month == mo].groupby("dom")[c].mean().iloc[0] for mo in range(1, 13)]) for c in cols}
absamp = {c: np.mean([abs(d[d.month == mo].groupby("dom")[c].mean().iloc[-1] - d[d.month == mo].groupby("dom")[c].mean().iloc[0]) for mo in range(1, 13)]) for c in cols}
print("mean |last-first day| within month (sd units):", {k: round(v, 2) for k, v in absamp.items()})
