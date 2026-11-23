"""Apply the design's check C rule to the EXISTING 5a clustering table (QDM and full MBCn).

Rule (m6_hybrid_design.md): median over models of |log(method / gridMET)| of count_p99
must be <= QDM's value + 0.05. If plain MBCn passes, the check cannot detect the clustering
loss that motivated the hybrid. Run from the repo root.
"""
import numpy as np
import pandas as pd

d = pd.read_csv("data/published/southeast/milestone5a/milestone5a_v1/clustering_check.csv")
for ver in ("tfree", "tcons"):
    obs = d[(d.method == "obs") & (d.version == ver)].count_p99.iloc[0]
    sub = d[(d.method != "obs") & (d.version == ver)].copy()
    sub["log_ratio"] = np.log(sub.count_p99 / obs)
    piv = sub.pivot(index="climate_model", columns="method", values="log_ratio")
    print(f"\n--- version {ver}: gridMET count_p99 = {obs:.0f}")
    print(piv.round(3).to_string())
    med = piv.abs().median()
    print("median |log ratio|:", med.round(3).to_dict())
    print("threshold (QDM + 0.05):", round(med["qdm"] + 0.05, 3),
          "-> full MBCn would", "PASS" if med["mbcn"] <= med["qdm"] + 0.05 else "FAIL")
    print("paired MBCn vs QDM log ratio per model:",
          (piv["mbcn"] - piv["qdm"]).round(3).to_dict())
