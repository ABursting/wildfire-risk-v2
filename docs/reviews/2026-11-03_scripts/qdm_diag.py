"""What univariate QDM does and does not fix: production setting (fit on all 1991-2014, apply to 1991-2014)."""
from common import *
import scipy.stats as st
region = sys.argv[1]
models = sys.argv[2:] or [m['name'] for m in load_config(region)['climate']['models']]
cfg = load_config(region)
mask = m2.region_mask(cfg)
season = [6,7,8,9,10] if region == 'california' else [2,3,4,10,11]
def cells(x):  # (time, lat, lon) -> (time, ncell) in-region only
    return x.reshape(x.shape[0], -1)[:, mask.ravel()]
def anom(x, doy):
    clim = pd.DataFrame(x).groupby(doy).transform('mean').to_numpy()
    return x - clim
def diag(base, label):
    t = base['vpd']['time']
    doy = np.minimum(t.dt.dayofyear.values, 365); yrs = t.dt.year.values; mon = t.dt.month.values
    v = cells(base['vpd'].values).astype('float64'); w = cells(base['wind'].values).astype('float64')
    tx = cells(base['tmax'].values).astype('float64'); p = cells(base['pr'].values).astype('float64')
    va, wa, ta = anom(v, doy), anom(w, doy), anom(tx, doy)
    out = {'label': label}
    # interannual SD of fire-season mean VPD (per cell)
    fs = pd.DataFrame(v[np.isin(mon, season)]).groupby(yrs[np.isin(mon, season)]).mean()
    out['iav_sd_vpd_season'] = np.nanmedian(fs.std().to_numpy())
    # SD of 30-day running-mean VPD anomaly
    va30 = pd.DataFrame(va).rolling(30, min_periods=24).mean().to_numpy()
    out['sd_vpd30_anom'] = np.nanmedian(np.nanstd(va30, axis=0))
    out['sd_vpd_daily_anom'] = np.nanmedian(np.nanstd(va, axis=0))
    # lag-1 autocorrelation of daily anomaly
    a0, a1 = va[:-1], va[1:]
    out['lag1_ac_vpd'] = np.nanmedian([np.corrcoef(a0[:, j], a1[:, j])[0, 1] for j in range(va.shape[1]) if np.isfinite(a0[:, j]).all()])
    # inter-variable rank correlation of anomalies (median over cells)
    sub = slice(None, None, max(1, va.shape[1] // 300))
    out['spearman_vpd_wind'] = np.nanmedian([st.spearmanr(va[:, j], wa[:, j], nan_policy='omit')[0] for j in range(va.shape[1])[sub]])
    out['spearman_vpd_tmax'] = np.nanmedian([st.spearmanr(va[:, j], ta[:, j], nan_policy='omit')[0] for j in range(va.shape[1])[sub]])
    # spatial coherence: var of regional-mean anomaly / mean cell var  (~ mean pairwise corr)
    out['spatial_coherence_vpd'] = np.nanvar(np.nanmean(va, axis=1)) / np.nanmean(np.nanvar(va, axis=0))
    # wet-day freq and long dry spells
    out['wetday_freq_1mm'] = np.nanmean(p >= 1.0)
    ds = ft.dry_streak(p, 1.0, 120.0)
    out['share_dry_streak_ge30'] = np.nanmean(ds >= 30)
    out['mean_dry_streak_season'] = np.nanmean(ds[np.isin(mon, season)])
    return out, v
# gridMET reference
obs = m2.gridmet_base(cfg, (1991, 2014))
res = []
o, vobs = diag(obs, 'gridMET')
res.append(o)
vobs30 = pd.DataFrame(vobs).rolling(30, min_periods=24).mean().to_numpy()
thr = np.nanquantile(vobs30, 0.95, axis=0)
res[-1]['exceed_obs_p95_vpd30'] = np.nanmean(vobs30 > thr)
print(pd.DataFrame(res).round(3).to_string(), flush=True)
for m in models:
    base, _ = m2.nex_base(cfg, m, 'historical', (1991, 2014))
    adj = xr.Dataset({k: bias.adjust(base[k], bias.fit_reference(obs[k], base[k], k)) for k in m2.BASE_VARS})
    for lab, ds in [('raw', base), ('qdm', adj)]:
        o, v = diag(ds, f'{m} {lab}')
        v30 = pd.DataFrame(v).rolling(30, min_periods=24).mean().to_numpy()
        o['exceed_obs_p95_vpd30'] = np.nanmean(v30 > thr)
        res.append(o)
    print(pd.DataFrame(res[-2:]).round(3).to_string(header=False), flush=True)
    del base, adj
df = pd.DataFrame(res)
df.to_csv(f'qdm_diag_{region}.csv', index=False)
pd.set_option('display.width', 250)
print(df.round(3).to_string())
