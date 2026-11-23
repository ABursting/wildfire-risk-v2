"""Audit 2026-11-23, check 5: what is inside the 'interactions' share of the spread
decomposition? Full two-way interaction terms for the balanced 6 models x 2 versions x
2 scenarios design (one run per cell, so the three-way term is also the noise term).
Read-only. Run from the repo root."""
import numpy as np
import pandas as pd

for region, method, f in (("southeast", "hybrid", "changes_hybrid.csv"), ("california", "qdm", "changes.csv")):
    ch = pd.read_csv(f"data/published/{region}/milestone5a/milestone5a_v1/{f}")
    ch = ch[ch.method == method]
    for w in ("GWL 2.0C", "mid_century", "late_century"):
        g = ch[ch.window == w].copy()
        if w.startswith("GWL"):
            ok = g.groupby("climate_model").scenario.nunique() == 2
            g = g[g.climate_model.isin(ok[ok].index)]
        g["y"] = np.log(g.risk_season_mean_ratio)
        mu = g.y.mean()
        tot = ((g.y - mu) ** 2).sum()
        out = {}
        F = ["climate_model", "version", "scenario"]
        main = {f_: g.groupby(f_).y.transform("mean") - mu for f_ in F}
        for f_ in F:
            out[f_] = (main[f_] ** 2).sum() / tot
        for a, b in (("climate_model", "version"), ("climate_model", "scenario"), ("version", "scenario")):
            cell = g.groupby([a, b]).y.transform("mean") - mu
            out[f"{a[:5]}x{b[:5]}"] = ((cell - main[a] - main[b]) ** 2).sum() / tot
        out["3-way (noise)"] = 1 - sum(out.values())
        print(region, w, len(g), {k: round(v, 2) for k, v in out.items()})
