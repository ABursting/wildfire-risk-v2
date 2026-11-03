from common import *
for r in ['california', 'southeast']:
    cfg = load_config(r); mask = m2.region_mask(cfg)
    tx = m2.load_gridmet(cfg, 'tmmx').values
    sp = clean.temp_spikes(tx, 25.0) & mask[None]
    sp15 = clean.temp_spikes(tx, 15.0) & mask[None]
    pr = m2.load_gridmet(cfg, 'pr').values
    n = np.isfinite(tx[:, mask]).sum()
    print(f'{r}: gridMET tmax one-day out-and-back spikes >25 K: {sp.sum()} of {n} cell-days; >15 K: {sp15.sum()}; '
          f'pr >300 mm/day: {int(np.nansum(pr[:, mask] > 300))} cell-days (max {np.nanmax(pr[:, mask]):.0f} mm); '
          f'tmax > 56.7C: {int(np.nansum(tx[:, mask] - 273.15 > 56.7))}')
    del tx, pr
