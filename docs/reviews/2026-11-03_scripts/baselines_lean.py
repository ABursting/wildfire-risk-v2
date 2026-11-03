from common import *
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
region = sys.argv[1]
cfg = load_config(region); R = cfg['region']
fod = pd.read_parquet(f"/home/user/wildfire-risk-v2/data/raw/{region}/fpa_fod/fpa_fod_ed7_{region}.parquet", columns=['FIRE_SIZE','FIRE_YEAR','LATITUDE','LONGITUDE','DISCOVERY_DATE','STATE'])
if R.get('states'): fod = fod[fod.STATE.isin(R['states'])]
fod = fod[(fod.LATITUDE >= R['lat'][0]) & (fod.LATITUDE < R['lat'][1]) & (fod.LONGITUDE >= R['lon'][0]) & (fod.LONGITUDE < R['lon'][1])]
big = fod[(fod.FIRE_SIZE >= 100) & fod.FIRE_YEAR.between(1992, 2024)]
ds = xr.open_dataset(f"/home/user/wildfire-risk-v2/data/processed/{region}/features_gridmet_v1.nc")
t = pd.DatetimeIndex(ds.time.values)
mask = m2.region_mask(cfg); cm = mask.ravel(); nc = int(cm.sum())
lab = np.zeros((len(t), ds.lat.size, ds.lon.size), bool)
i = np.floor((big.LATITUDE - R['lat'][0]) / .25).astype(int).values; j = np.floor((big.LONGITUDE - R['lon'][0]) / .25).astype(int).values
lab[t.get_indexer(big.DISCOVERY_DATE.dt.normalize()), i, j] = True
keep = t.year >= 1992; nd = int(keep.sum())
def flat(a): return np.ascontiguousarray(a[keep].reshape(nd, -1)[:, cm]).ravel()
y = flat(lab); del lab
Y = np.repeat(t.year[keep].values.astype(np.int16), nc); M = np.repeat(t.month[keep].values.astype(np.int8), nc)
C = np.tile(np.arange(nc, dtype=np.int32), nd)
feats = ['vpd', 'tmax', 'wind', 'vpd_mean_7d', 'tmax_mean_7d', 'pr_sum_7d', 'vpd_mean_30d', 'tmax_mean_30d', 'pr_sum_30d', 'wind_p95_30d', 'pr_antecedent', 'dry_streak']
Xw = np.empty((y.size, len(feats)), np.float32)
for k, f in enumerate(feats): Xw[:, k] = flat(ds[f].values)
erc = flat(ds['erc_pct'].values).astype(np.float32); ds.close()
ok = np.isfinite(Xw).all(1) & np.isfinite(erc)
tr, va, te = ok & (Y <= 2014), ok & (Y >= 2015) & (Y <= 2019), ok & (Y >= 2020)
print(region, 'positives train/val/test', y[tr].sum(), y[va].sum(), y[te].sum(), 'base rates %.5f %.5f %.5f' % (y[tr].mean(), y[va].mean(), y[te].mean()), flush=True)
prior = y[tr].mean(); kk = 20
cnt = np.zeros((nc, 13)); pos = np.zeros((nc, 13))
np.add.at(cnt, (C[tr], M[tr]), 1); np.add.at(pos, (C[tr], M[tr]), y[tr])
clim = (pos + kk * prior) / (cnt + kk)
mrate = pos.sum(0) / np.maximum(cnt.sum(0), 1); crate = pos.sum(1) / np.maximum(cnt.sum(1), 1)
lr = LogisticRegression(max_iter=500).fit(np.column_stack([np.log(clim[C[tr], M[tr]]), erc[tr]]), y[tr])
rng = np.random.default_rng(0); s = tr & ((y == 1) | (rng.random(y.size) < 0.03))
gbm = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=0).fit(Xw[s], y[s])
rows = []
season = [6,7,8,9,10] if region == 'california' else [2,3,4]
for name, idx in [('val 2015-19', va), ('test 2020-24', te)]:
    sc = {'ERC percentile (benchmark)': erc[idx], 'Month only (season)': mrate[M[idx]], 'Cell only (location)': crate[C[idx]],
          'Cell x month climatology': clim[C[idx], M[idx]],
          'Logistic: climatology + ERC pct': lr.predict_proba(np.column_stack([np.log(clim[C[idx], M[idx]]), erc[idx]]))[:, 1],
          'GBM: 12 weather features (no location)': gbm.predict_proba(Xw[idx])[:, 1]}
    ss = np.isin(M[idx], season)
    for k2, v in sc.items():
        rows.append({'period': name, 'model': k2, 'ROC_AUC': roc_auc_score(y[idx], v), 'PR_AUC': average_precision_score(y[idx], v),
                     'ROC_in_season': roc_auc_score(y[idx][ss], v[ss]), 'base_rate': y[idx].mean()})
out = pd.DataFrame(rows); pd.set_option('display.width', 200)
print(out.round(4).to_string()); out.to_csv(f'baselines_{region}.csv', index=False)
