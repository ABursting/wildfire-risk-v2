"""Space-for-time check: is late-century weather novel for the cell itself vs for the region as a whole?"""
from common import *
cfg = load_config('california')
mask = m2.region_mask(cfg); cm = mask.ravel()
obs = m2.gridmet_base(cfg, (1991, 2014))
ofe = ft.compute_features(obs, cfg, only=['vpd_mean_30d', 'tmax_mean_30d'])
season = lambda da: np.isin(da.time.dt.month.values, [6, 7, 8, 9, 10])
tr = ofe.sel(time=slice('1992', '2014'))
def flat(da, sel): return da.values[sel].reshape(sel.sum(), -1)[:, cm]
o_v, o_t = flat(tr['vpd_mean_30d'], season(tr)), flat(tr['tmax_mean_30d'], season(tr))
cell_max_v, cell_max_t = np.nanmax(o_v, 0), np.nanmax(o_t, 0)
reg_max_v, reg_max_t = np.nanmax(o_v), np.nanmax(o_t)
cell_p99_v = np.nanquantile(o_v, 0.99, axis=0)
for model in sys.argv[1:]:
    hist, _ = m2.nex_base(cfg, model, 'historical', (1991, 2014))
    fut, _ = m2.nex_base(cfg, model, 'ssp585', (2071, 2100))
    adj = {}
    for v in ['vpd', 'tmax']:
        ref = bias.fit_reference(obs[v], hist[v], v)
        adj[v] = bias.adjust(fut[v], ref)
    f = ft.compute_features(xr.Dataset({'vpd': adj['vpd'], 'tmax': adj['tmax'], 'pr': fut['pr'], 'wind': fut['sfcWind'] if 'sfcWind' in fut else fut['wind']}), cfg, only=['vpd_mean_30d', 'tmax_mean_30d'])
    s = season(f)
    fv, ftm = flat(f['vpd_mean_30d'], s), flat(f['tmax_mean_30d'], s)
    print(f'{model} ssp585 2071-2100, Jun-Oct cell-days:')
    print('  vpd_mean_30d above the CELL\'s own 1992-2014 max: %.1f%%; above the cell\'s own p99: %.1f%%; above the REGION-wide max: %.2f%%' % (
        100 * np.nanmean(fv > cell_max_v), 100 * np.nanmean(fv > cell_p99_v), 100 * np.nanmean(fv > reg_max_v)))
    print('  tmax_mean_30d above the CELL\'s own max: %.1f%%; above the REGION-wide max: %.2f%%' % (
        100 * np.nanmean(ftm > cell_max_t), 100 * np.nanmean(ftm > reg_max_t)))
    # joint: both above own max but both within the regional envelope
    both_local = (fv > cell_max_v) & (ftm > cell_max_t)
    both_global = (fv > reg_max_v) | (ftm > reg_max_t)
    print('  cell-days novel for the cell in both VPD and Tmax but inside the region-wide range: %.1f%%' % (100 * np.nanmean(both_local & ~both_global)))
    del hist, fut, adj, f
