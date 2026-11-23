"""Audit 2026-11-23, check 3: independent recomputation of time of emergence (rules in
docs/analysis/m6_ensemble_rules.md) for one region and method, plus two sensitivities:
(a) the Southeast's 1992 fire-season value covers only Oct-Nov (Feb-Apr 1992 is missing);
    does it distort the baseline mean/SD? Recompute with a 1993-2020 baseline.
(b) the regional "where first" zone claims in ENSEMBLE.md.
Read-only. Run from the repo root:  python -W ignore <this file> southeast hybrid
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire import projections as pj  # noqa: E402
from wildfire.config import load_config  # noqa: E402

region, method = sys.argv[1], sys.argv[2]
config = load_config(region)
proc = config["paths"]["processed"] / "milestone5a_v1"
path = proc / ("yearly_summary.nc" if method == "qdm" else f"yearly_summary_{method}.nc")
runs = {(k[0], k[1], k[3]): (yrs, arr["risk_season_mean"].astype(float)) for k, yrs, arr in pj.load_yearly(path) if k[2] == method}
models = sorted({k[0] for k in runs})


def my_emergence(yrs, x, base, thr=1.0, win=21):
    b = (yrs >= base[0]) & (yrs <= base[1])
    mu, sd = np.nanmean(x[b], 0), np.nanstd(x[b], 0, ddof=1)
    rm = pd.DataFrame(x, index=yrs).rolling(win, center=True, min_periods=win).mean()
    sn = ((rm - mu) / sd).dropna(how="all")
    hit = sn >= thr
    out = np.full(x.shape[1], np.nan)
    for c in range(x.shape[1]):
        h = hit.iloc[:, c].to_numpy()
        if h[-1]:
            k = len(h) - 1
            while k > 0 and h[k - 1]:
                k -= 1
            out[c] = sn.index[k]
    return out, sn.index.min(), sn.index.max()


def ens(per):
    n = np.isfinite(per).sum(0)
    med = np.median(np.where(np.isfinite(per), per, np.inf), 0)
    return np.where((n >= 4) & np.isfinite(med), med, np.nan)


pub = pd.read_csv(f"data/published/{region}/milestone6/milestone6_v1/emergence_cells.csv.gz")
yrs0 = runs[(models[0], "ssp585", "tfree")][0]
print("years in yearly summary:", yrs0.min(), "-", yrs0.max())
if region == "southeast":
    x = runs[(models[0], "ssp585", "tfree")][1]
    print("1992 vs 1993-2020 mean fire-season risk (regional mean), first model:",
          np.nanmean(x[yrs0 == 1992]), np.nanmean(x[(yrs0 >= 1993) & (yrs0 <= 2020)]))
for ver in ("tfree", "tcons"):
    for scen in ("ssp245", "ssp585"):
        per, per93 = [], []
        for cm in models:
            yrs, x = runs[(cm, scen, ver)]
            e, y0, y1 = my_emergence(yrs, x, (1992, 2020))
            per.append(e)
            per93.append(my_emergence(yrs, x, (1993, 2020))[0])
        med, med93 = ens(np.array(per)), ens(np.array(per93))
        p = pub[(pub.method == method) & (pub.version == ver) & (pub.scenario == scen) & (pub.threshold_sn == 1.0)].sort_values("cell")
        t = p.ensemble_year.to_numpy()
        agree = np.mean((np.isnan(t) & np.isnan(med)) | (t == med))
        print(f"{ver} {scen}: S/N window years {y0}-{y1}; cells matching published = {agree:.4f}; "
              f"emerged by 2090: mine {np.isfinite(med).mean():.3f}, published {np.isfinite(t).mean():.3f}; "
              f"with 1993-2020 baseline {np.isfinite(med93).mean():.3f}; by 2050 {np.mean(np.nan_to_num(med, nan=9e9) <= 2050):.3f}")
        if region == "southeast" and ver == "tcons" and scen == "ssp585":
            lat, lon = p.lat.to_numpy(), p.lon.to_numpy()
            zones = {"Florida peninsula (lat<29.5, lon>-83.5)": (lat < 29.5) & (lon > -83.5),
                     "south Florida (lat<27)": (lat < 27) & (lon > -83.5),
                     "Gulf coast west of 89W (lat<31)": (lon < -89) & (lat < 31),
                     "northern band 33-37N": (lat >= 33) & (lat <= 37)}
            for z, m in zones.items():
                print(f"   {z}: cells {m.sum()}, emerged {np.isfinite(t[m]).mean():.2f}, median year {np.nanmedian(t[m]):.0f}")
