"""Audit 2026-11-23, check 4: effect of the Southeast's partial 1992 (fire-season mean from
Oct-Nov only, Feb-Apr 1992 missing) on the region-wide ratios. Recomputes the published
one-vote-per-model fire-season and whole-year ratios with the 1991-2020 baseline (as published)
and with 1992 dropped. Read-only. Run from the repo root."""
import sys
import warnings
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire import projections as pj  # noqa: E402
from wildfire.config import load_config  # noqa: E402

warnings.simplefilter("ignore")
config = load_config("southeast")
gwl = pj.gwl_windows(config)
runs = pj.load_yearly(config["paths"]["processed"] / "milestone5a_v1" / "yearly_summary_hybrid.nc")
rows = []
for (cm, s, me, ver), yrs, arr in runs:
    for k in ("risk_season_mean", "risk_annual_mean"):
        x = arr[k]
        def pm(y0, y1, drop92=False):
            sel = (yrs >= y0) & (yrs <= y1) & ~((yrs == 1992) & drop92)
            return np.nansum(np.nanmean(x[sel], 0))
        wins = [("late_century", 2071, 2100)]
        for _, g in gwl[(gwl.climate_model == cm) & (gwl.scenario == s) & (gwl.warming_level == 2.0)].iterrows():
            wins.append(("GWL 2.0C", int(g.start_year), int(g.end_year)))
        for w, y0, y1 in wins:
            rows.append({"cm": cm, "scen": s, "ver": ver, "q": k, "window": w,
                         "published_base": pm(y0, y1) / pm(1991, 2020), "drop_1992": pm(y0, y1) / pm(1991, 2020, True)})
d = pd.DataFrame(rows)
print("1992 regional season mean / 1993-2020 mean, by run (first 4):")
for (cm, s, me, ver), yrs, arr in runs[:4]:
    x = np.nanmean(arr["risk_season_mean"], 1)
    print("  ", cm, s, ver, round(float(x[yrs == 1992][0] / np.nanmean(x[(yrs >= 1993) & (yrs <= 2020)])), 3))
d["scen_key"] = np.where(d.window.str.startswith("GWL"), "both", d.scen)
d = d[~((d.window == "late_century") & (d.scen == "ssp245"))]
v = d.groupby(["q", "ver", "window", "scen_key", "cm"])[["published_base", "drop_1992"]].apply(lambda g: np.exp(np.log(g).mean()))
print(v.groupby(["q", "ver", "window", "scen_key"]).median().round(3).to_string())
