from common import *
cfg = load_config('california'); mask = m2.region_mask(cfg)
pr = m2.load_gridmet(cfg, 'pr', (1991, 2014))
p = pr.values[:, mask]; t = pd.DatetimeIndex(pr.time.values)
cs = np.vstack([np.zeros((1, p.shape[1])), np.nancumsum(p, 0)])
for md in ['06-15', '08-15', '09-30', '10-31']:
    shares = []
    for y in range(1993, 2015):
        d = t.get_loc(pd.Timestamp(f'{y}-{md}'))
        trail = cs[d] - cs[d - 183]                       # 183 days before today (feature definition)
        ws0, ws1 = t.get_loc(pd.Timestamp(f'{y-1}-10-01')), t.get_loc(pd.Timestamp(f'{y}-04-30')) + 1
        wet = cs[ws1] - cs[ws0]                             # preceding Oct-Apr wet season
        overlap0 = max(d - 183, ws0); overlap1 = min(d, ws1)
        ov = cs[overlap1] - cs[overlap0] if overlap1 > overlap0 else np.zeros_like(wet)
        shares.append(np.nanmedian(ov / np.where(wet > 0, wet, np.nan)))
    print(f'{md}: trailing-183-day window captures a median {100*np.mean(shares):.0f}% of the preceding Oct-Apr wet-season rain')
