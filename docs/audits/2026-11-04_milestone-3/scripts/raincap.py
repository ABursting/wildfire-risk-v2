"""Audit 2: does the per-cell rain cap max(300 mm, 2 x gridMET record) let isolated artefact spikes
through in dry cells? Count raw NEX daily rain values that are (a) above the cap (masked),
(b) above 2 x the cell's record but below 300 mm (kept only because of the 300 mm floor), and of
(b) how many are isolated one-day spikes (both neighbours < 1 mm).
usage: python raincap.py <region>
"""
import sys, glob, warnings
import numpy as np, xarray as xr, pandas as pd
warnings.filterwarnings("ignore")
region = sys.argv[1]
R = f"/home/user/wildfire-risk-v2/data/raw/{region}"
fs = sorted(f for f in glob.glob(f"{R}/gridmet/gridmet_pr_*_0p25.nc"))
rec = None
for f in fs:
    with xr.open_dataset(f) as ds:
        v = [k for k in ds.data_vars][0]; mx = ds[v].max(ds[v].dims[0]).values
    rec = mx if rec is None else np.fmax(rec, mx)
cap = np.maximum(2 * np.where(np.isfinite(rec), rec, np.nanmax(rec)), 300.0)
print(region, "gridMET record: median", np.nanmedian(rec).round(1), "cells with 2x record < 300 mm:", int(np.nansum(2 * rec < 300)), "of", int(np.isfinite(rec).sum()))
rows = []
for mdir in sorted(glob.glob(f"{R}/nex_gddp/*")):
    model = mdir.split("/")[-1]
    for scen in ("historical", "ssp245", "ssp585"):
        files = sorted(f for f in glob.glob(f"{mdir}/{scen}/pr/*.nc"))
        n_tot = n_mask = n_floor = n_floor_iso = n_above_rec = 0
        maxratio = 0
        prev_tail = None
        for f in files:
            with xr.open_dataset(f, use_cftime=True) as ds:
                x = ds["pr"].values.astype("float32") * 86400.0
            if x.shape[1:] != rec.shape:
                raise SystemExit(f"grid mismatch {x.shape} vs {rec.shape}")
            ok = np.isfinite(x) & np.isfinite(rec)[None]
            n_tot += int(ok.sum())
            n_mask += int((x > cap[None]).sum())
            fl = (x > 2 * rec[None]) & (x <= cap[None])
            n_floor += int(fl.sum())
            n_above_rec += int((x > rec[None]).sum())
            if fl.any():
                xp = np.concatenate([x[:1] * np.nan, x[:-1]]); xn = np.concatenate([x[1:], x[:1] * np.nan])
                iso = fl & (xp < 1) & (xn < 1)
                n_floor_iso += int(iso.sum())
            with np.errstate(invalid="ignore", divide="ignore"):
                r = np.nanmax(np.where(ok, x / rec[None], np.nan))
            maxratio = max(maxratio, float(r))
        rows.append({"model": model, "scenario": scen, "values": n_tot, "masked_above_cap": n_mask,
                     "kept_by_300mm_floor_(>2x record)": n_floor, "of_which_isolated_spikes": n_floor_iso,
                     "above_cell_record": n_above_rec, "max_ratio_to_record": round(maxratio, 2)})
        print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(f"/tmp/claude-0/-home-user-wildfire-risk-v2/69f74abe-6a9c-56bc-bff5-9c29c2a27323/scratchpad/audit2/raincap_{region}.csv", index=False)
