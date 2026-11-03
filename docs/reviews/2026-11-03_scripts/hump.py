from common import *
cfg = load_config('california'); R = cfg['region']
mask = m2.region_mask(cfg); cm = mask.ravel()
cells = pd.read_csv('/home/user/wildfire-risk-v2/data/published/california/cells.csv')
sub = cells.subregion.values  # row-major lat, lon, same as mask.ravel()
fod = pd.read_parquet('/home/user/wildfire-risk-v2/data/raw/california/fpa_fod/fpa_fod_ed7_california.parquet')
fod = fod[(fod.STATE == 'CA') & (fod.FIRE_SIZE >= 100) & fod.FIRE_YEAR.between(1992, 2014)]
ds = xr.open_dataset('/home/user/wildfire-risk-v2/data/processed/california/features_gridmet_v1.nc')
t = pd.DatetimeIndex(ds.time.values)
lab = np.zeros((len(t), ds.lat.size, ds.lon.size), bool)
i = np.floor((fod.LATITUDE - R['lat'][0]) / .25).astype(int); j = np.floor((fod.LONGITUDE - R['lon'][0]) / .25).astype(int)
lab[t.get_indexer(fod.DISCOVERY_DATE.dt.normalize()), i, j] = True
sel = (t.year >= 1992) & (t.year <= 2014) & np.isin(t.month, [6, 7, 8, 9, 10])
v = ds['vpd_mean_30d'].values[sel].reshape(sel.sum(), -1)[:, cm].ravel()
y = lab[sel].reshape(sel.sum(), -1)[:, cm].ravel()
s = np.tile(sub[cm], sel.sum())
df = pd.DataFrame({'v': v, 'y': y, 's': s}).dropna()
df['bin'] = pd.cut(df.v, [0, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5, 9])
g = df.groupby('bin', observed=True).agg(rate_per_10k=('y', lambda x: 1e4 * x.mean()), n=('y', 'size'), share_desert=('s', lambda x: (x == 'V-A').mean()))
print('Jun-Oct 1992-2014, large-fire (>=100 ac) cell-day rate by 30-day mean VPD (kPa), all CA cells:'); print(g.round(2).to_string())
g2 = df[df.s != 'V-A'].groupby('bin', observed=True).y.mean() * 1e4
print('same, excluding desert subregion V-A:'); print(g2.round(2).to_string())
