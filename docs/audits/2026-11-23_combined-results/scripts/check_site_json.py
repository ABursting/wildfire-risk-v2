"""Audit 2026-11-23, check 2: do the website data files (site/data/<region>.json) match the
published Milestone 5b/6 tables? Read-only. Run from the repo root."""
import json
import numpy as np
import pandas as pd

for region, method in (("california", "qdm"), ("southeast", "hybrid")):
    d = json.load(open(f"site/data/{region}.json"))
    pub = f"data/published/{region}"
    m6 = f"{pub}/milestone6/milestone6_v1"
    print(f"== {region}: json method={d['method']} (expected {method}); fire_season_months={d['fire_season_months']}")
    # region-wide ensemble
    ens = pd.read_csv(f"{m6}/ensemble_risk.csv")
    ens = ens[ens.method == method].set_index(["version", "quantity", "window", "window_scenario"])
    js = pd.DataFrame(d["summary"]["ensemble"]).set_index(["version", "quantity", "window", "window_scenario"])
    diff = (js[["median", "min", "max"]] - ens.loc[js.index, ["median", "min", "max"]]).abs().max().max()
    print("ensemble rows", len(js), "max abs diff", round(float(diff), 4))
    # per-cell change layers
    ag = pd.read_csv(f"{m6}/cell_agreement.csv.gz")
    ag = ag[ag.method == method]
    worst, worst_agree = 0.0, 0
    for (ver, win, scen), g in ag.groupby(["version", "window", "window_scenario"]):
        L = d["layers"][f"change|{ver}|{win}|{scen}"]
        g = g.sort_values("cell")
        r = np.array([np.nan if v is None else v for v in L["ratio"]])
        worst = max(worst, float(np.nanmax(np.abs(r - g.median_ratio.to_numpy()))))
        worst_agree += int((np.array(L["agree"]) != g.models_agree.to_numpy()).sum())
    print("change layers: max abs ratio diff", round(worst, 4), "agree mismatches", worst_agree)
    # emergence layers
    em = pd.read_csv(f"{m6}/emergence_cells.csv.gz")
    em = em[(em.method == method) & (em.threshold_sn == 1.0)]
    for (ver, scen), g in em.groupby(["version", "scenario"]):
        L = d["layers"][f"emergence|{ver}|{scen}"]
        y = np.array([np.nan if v is None else v for v in L["year"]])
        t = g.sort_values("cell").ensemble_year.to_numpy()
        same = np.allclose(np.nan_to_num(y, nan=-1), np.nan_to_num(np.round(t), nan=-1))
        print(f"emergence {ver} {scen}: matches={same}; share emerged by 2090 = {np.isfinite(y).mean():.3f}; "
              f"by 2050 = {np.mean(np.nan_to_num(y, nan=9999) <= 2050):.3f}; half-year medians in table = {int(np.sum(np.isfinite(t) & (t % 1 != 0)))}")
    # strain
    hb = pd.concat([pd.read_csv(f) for f in sorted(__import__('glob').glob(f"{pub}/milestone5b/milestone5b_v1/high_days_by_month*.csv"))])
    hb = hb[hb.method == method]
    sj = pd.DataFrame(d["summary"]["strain_by_month"])
    m = sj.merge(hb, on=["method", "version", "scenario", "window", "month"], suffixes=("_j", "_t"))
    print("strain_by_month rows", len(sj), "matched", len(m), "max abs diff", round(float((m.high_days_j - m.high_days_t).abs().max()), 3))
    v = pd.read_csv(f"{pub}/milestone5b/milestone5b_v1/verdict.csv")
    print("strain_validated json", d["summary"]["strain_validated"], "table (starts, all versions)", bool(v[v.weighting == "starts"].validated.all()))
