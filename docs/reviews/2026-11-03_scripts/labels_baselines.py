from common import *
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
region = sys.argv[1]
cfg = load_config(region)
R = cfg['region']
fod = pd.read_parquet(f"/home/user/wildfire-risk-v2/data/raw/{region}/fpa_fod/fpa_fod_ed7_{region}.parquet")
if R.get('states'):
    fod = fod[fod.STATE.isin(R['states'])]
fod = fod[(fod.LATITUDE >= R['lat'][0]) & (fod.LATITUDE < R['lat'][1]) & (fod.LONGITUDE >= R['lon'][0]) & (fod.LONGITUDE < R['lon'][1])]
big = fod[(fod.FIRE_SIZE >= 100) & (fod.FIRE_YEAR.between(1992, 2024))].copy()
print(region, 'all fires', len(fod), '>=100ac', len(big))
ds = xr.open_dataset(f"/home/user/wildfire-risk-v2/data/processed/{region}/features_gridmet_v1.nc")
lat, lon = ds.lat.values, ds.lon.values
big['i'] = np.floor((big.LATITUDE - R['lat'][0]) / 0.25).astype(int)
big['j'] = np.floor((big.LONGITUDE - R['lon'][0]) / 0.25).astype(int)
big['day'] = big.DISCOVERY_DATE.dt.normalize()
mask = m2.region_mask(cfg)
big['in_region'] = mask[big.i, big.j]
print('share of >=100ac fires in cells outside the region mask (dropped by NaN features): %.3f' % (1 - big.in_region.mean()))
print('per-year >=100ac fires:'); yc = big.groupby('FIRE_YEAR').size(); print(yc.to_dict())
for a, b in [(1992, 2014), (2015, 2019), (2020, 2024)]:
    print(f'  mean/yr {a}-{b}: {yc.loc[a:b].mean():.0f}')
print('cause share (>=100ac):', big.NWCG_GENERAL_CAUSE.value_counts(normalize=True).round(3).head(6).to_dict())
print('MTBS_ID present among >=100ac: %.2f; CONT_DATE missing among >=1000ac: %.3f' % (big.MTBS_ID.notna().mean(), big[big.FIRE_SIZE >= 1000].CONT_DATE.isna().mean()))
# discovery day vs. cell-day duplicates
big = big[big.in_region]
times = pd.DatetimeIndex(ds.time.values)
ti = times.get_indexer(big.day)
lab = np.zeros((len(times), len(lat), len(lon)), dtype=bool)
lab[ti, big.i.values, big.j.values] = True
cellmask = mask.ravel()
yrs = times.year.values; mon = times.month.values
feats = ['vpd', 'tmax', 'wind', 'vpd_mean_7d', 'tmax_mean_7d', 'pr_sum_7d', 'vpd_mean_30d', 'tmax_mean_30d', 'pr_sum_30d', 'wind_p95_30d', 'pr_antecedent', 'dry_streak']
keep = (yrs >= 1992)
def flat(a):
    return a[keep].reshape(keep.sum(), -1)[:, cellmask].ravel()
y = flat(lab)
nc = cellmask.sum()
Y = np.repeat(yrs[keep], nc); M = np.repeat(mon[keep], nc)
C = np.tile(np.arange(nc), keep.sum())
LA = np.tile(np.repeat(lat, len(lon))[cellmask], keep.sum()); LO = np.tile(np.tile(lon, len(lat))[cellmask], keep.sum())
X = {f: flat(ds[f].values) for f in feats + ['erc_pct']}
ds.close()
ok = np.isfinite(np.column_stack([X[f] for f in feats + ['erc_pct']])).all(1)
tr, va, te = ok & (Y <= 2014), ok & (Y >= 2015) & (Y <= 2019), ok & (Y >= 2020)
print('cell-days train/val/test:', tr.sum(), va.sum(), te.sum(), ' positives:', y[tr].sum(), y[va].sum(), y[te].sum(),
      ' base rates: %.5f %.5f %.5f' % (y[tr].mean(), y[va].mean(), y[te].mean()))
# climatology baselines from training years only
df = pd.DataFrame({'y': y[tr], 'c': C[tr], 'm': M[tr]})
prior = y[tr].mean(); k = 20
g = df.groupby(['c', 'm']).y.agg(['sum', 'count'])
clim_cm = ((g['sum'] + k * prior) / (g['count'] + k)).to_dict()
g_c = df.groupby('c').y.mean().to_dict(); g_m = df.groupby('m').y.mean().to_dict()
def score_clim(idx): return np.array([clim_cm.get((c, m), prior) for c, m in zip(C[idx], M[idx])])
scores = {}
for name, idx in [('val 2015-19', va), ('test 2020-24', te)]:
    s = {'ERC percentile (benchmark)': X['erc_pct'][idx],
         'Month only (season)': np.vectorize(g_m.get)(M[idx]),
         'Cell only (location)': np.vectorize(g_c.get)(C[idx]),
         'Cell x month climatology': score_clim(idx)}
    scores[name] = (idx, s)
# logistic: logit(clim) + ERC pct
def logit(p): return np.log(p / (1 - p))
ztr = np.column_stack([logit(score_clim(tr)), X['erc_pct'][tr]])
lr = LogisticRegression(max_iter=500).fit(ztr, y[tr])
# HGB on weather features only (no location), negatives subsampled 1:20 by rows
rng = np.random.default_rng(0)
sel = tr & ((y == 1) | (rng.random(len(y)) < 0.05))
Xw = np.column_stack([X[f] for f in feats])
hgb_w = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, random_state=0).fit(Xw[sel], y[sel])
Xwl = np.column_stack([Xw, LA, LO])
hgb_wl = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, random_state=0).fit(Xwl[sel], y[sel])
rows = []
for name, (idx, s) in scores.items():
    s['Logistic: climatology + ERC pct'] = lr.predict_proba(np.column_stack([logit(score_clim(idx)), X['erc_pct'][idx]]))[:, 1]
    s['GBM: 12 weather features (no location)'] = hgb_w.predict_proba(Xw[idx])[:, 1]
    s['GBM: 12 weather features + lat/lon'] = hgb_wl.predict_proba(Xwl[idx])[:, 1]
    for k2, v in s.items():
        rows.append({'period': name, 'model': k2, 'ROC_AUC': roc_auc_score(y[idx], v), 'PR_AUC': average_precision_score(y[idx], v), 'base_rate': y[idx].mean()})
out = pd.DataFrame(rows)
pd.set_option('display.width', 200)
print(out.round(4).to_string())
out.to_csv(f'baselines_{region}.csv', index=False)
# within-season discrimination: CA Jun-Oct / SE Feb-Apr, ERC vs climatology
season = [6, 7, 8, 9, 10] if region == 'california' else [2, 3, 4]
for name, (idx, s) in scores.items():
    ss = np.isin(M[idx], season)
    print(name, 'within fire season only: ERC pct ROC %.3f | cell x month clim ROC %.3f | GBM weather ROC %.3f' % (
        roc_auc_score(y[idx][ss], s['ERC percentile (benchmark)'][ss]), roc_auc_score(y[idx][ss], s['Cell x month climatology'][ss]),
        roc_auc_score(y[idx][ss], s['GBM: 12 weather features (no location)'][ss])))
