"""Audit 2: (1) does the 'later writes win' max_acres assignment in labels.build_labels give the true
per-cell-day maximum? compare with np.fmax.at; (2) multi-fire cell-days; (3) lightning share by period (CA)."""
import sys, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/user/wildfire-risk-v2/src"); sys.dont_write_bytecode = True
from wildfire.config import load_config
from wildfire import labels as lb
from wildfire.milestone2 import region_mask
for region in ("california", "southeast"):
    config = load_config(region); mask = region_mask(config)
    dates = pd.date_range("1992-01-01", "2024-12-31", freq="D")
    arr, stats = lb.build_labels(config, mask, dates)
    fires = lb.load_fires(config)
    fires = fires[fires.FIRE_SIZE >= 100]
    fires = fires[(fires.date >= dates[0]) & (fires.date <= dates[-1])]
    i, j = lb.cell_index(fires.LATITUDE.to_numpy(), fires.LONGITUDE.to_numpy(), config["region"])
    i, j, dropped = lb.snap_to_region(i, j, mask, 1)
    k = ~dropped; t = dates.get_indexer(fires.date)[k]; i, j = i[k], j[k]; size = fires.FIRE_SIZE.to_numpy()[k]
    ref = np.full(arr["max_acres"].shape, np.nan, dtype="float64")
    np.fmax.at(ref, (t, i, j), size)
    a = arr["max_acres"].astype("float64")
    both = np.isfinite(ref)
    print(region, stats)
    print("  cell-days with >=2 qualifying fires:", int((arr["n_fires"] >= 2).sum()), " max_acres mismatches vs fmax.at:", int((np.abs(a[both] - ref[both]) > 0.5).sum()),
          " big mismatches:", int(((ref >= 5000) != (arr["big"] == 1))[both].sum()))
    if region == "california":
        f = fires.assign(period=pd.cut(fires.FIRE_YEAR, [1991, 2014, 2019, 2024], labels=["1992-2014", "2015-2019", "2020-2024"]))
        print("  lightning (Natural) share of >=100 ac fires by period:", f.groupby("period").apply(lambda g: round((g.NWCG_GENERAL_CAUSE == "Natural").mean(), 3)).to_dict())
        print("  >=100 ac fires per year by cause group:", f.assign(nat=f.NWCG_GENERAL_CAUSE == "Natural").groupby(["period", "nat"]).size().unstack().div([23, 5, 5], axis=0).round(1).to_dict())
        yr = f.groupby("FIRE_YEAR").size()
        print("  >=100 ac fires per year 2015-2024:", yr.loc[2015:2024].to_dict())
