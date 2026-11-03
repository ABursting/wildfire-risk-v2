from common import *
cfg = load_config('california')
mask = m2.region_mask(cfg)
obs = m2.load_gridmet(cfg, 'tmmx', (1991, 2014)) - 273.15
for model in ['MRI-ESM2-0', 'MPI-ESM1-2-HR', 'ACCESS-CM2']:
    da, _ = clean.load_nex(cfg, model, 'historical', 'tasmax', (1991, 2014))
    da = da - 273.15
    yrs = da.time.dt.year.values
    reg = np.nanmean(np.where(mask[None], da.values, np.nan), axis=(1, 2))
    ann = pd.Series(reg).groupby(yrs).mean()
    print(model, 'odd mean %.3f even mean %.3f  even-odd %.3f' % (ann[ann.index % 2 == 1].mean(), ann[ann.index % 2 == 0].mean(), ann[ann.index % 2 == 0].mean() - ann[ann.index % 2 == 1].mean()))
    print('  annual:', ann.round(2).to_dict())
oy = obs.time.dt.year.values
reg = np.nanmean(np.where(mask[None], obs.values, np.nan), axis=(1, 2))
ann = pd.Series(reg).groupby(oy).mean()
print('gridMET even-odd %.3f' % (ann[ann.index % 2 == 0].mean() - ann[ann.index % 2 == 1].mean()))
print('  annual:', ann.round(2).to_dict())
