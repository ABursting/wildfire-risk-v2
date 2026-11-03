from common import *
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.ensemble import HistGradientBoostingClassifier
cfg = load_config('california'); R = cfg['region']
mask = m2.region_mask(cfg); cm = mask.ravel()
fod = pd.read_parquet('/home/user/wildfire-risk-v2/data/raw/california/fpa_fod/fpa_fod_ed7_california.parquet')
fod = fod[(fod.STATE == 'CA') & (fod.FIRE_SIZE >= 100) & fod.FIRE_YEAR.between(1992, 2024)]
ds = xr.open_dataset('/home/user/wildfire-risk-v2/data/processed/california/features_gridmet_v1.nc')
t = pd.DatetimeIndex(ds.time.values)
lab = np.zeros((len(t), ds.lat.size, ds.lon.size), bool)
i = np.floor((fod.LATITUDE - R['lat'][0]) / .25).astype(int); j = np.floor((fod.LONGITUDE - R['lon'][0]) / .25).astype(int)
lab[t.get_indexer(fod.DISCOVERY_DATE.dt.normalize()), i, j] = True
feats = ['vpd', 'tmax', 'wind', 'vpd_mean_7d', 'tmax_mean_7d', 'pr_sum_7d', 'vpd_mean_30d', 'tmax_mean_30d', 'pr_sum_30d', 'wind_p95_30d', 'pr_antecedent', 'dry_streak']
keep = t.year >= 1992; nd = keep.sum(); nc = cm.sum()
def flat(a): return a[keep].reshape(nd, -1)[:, cm].ravel()
y = flat(lab); Y = np.repeat(t.year[keep], nc)
res = {}
for lag in [0, 1, 2]:
    X = np.column_stack([flat(np.roll(ds[f].values, lag, axis=0)) for f in feats])
    ok = np.isfinite(X).all(1)
    tr, te = ok & (Y <= 2014), ok & (Y >= 2015)
    rng = np.random.default_rng(0); s = tr & ((y == 1) | (rng.random(len(y)) < 0.05))
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=0).fit(X[s], y[s])
    p = m.predict_proba(X[te])[:, 1]
    print(f'features lagged {lag} day(s): 2015-2024 ROC-AUC {roc_auc_score(y[te], p):.4f}  PR-AUC {average_precision_score(y[te], p):.4f}', flush=True)
