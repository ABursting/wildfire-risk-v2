from common import *
cfg = load_config('california'); mask = m2.region_mask(cfg); cm = mask.ravel()
def counts(v30):
    x = v30.reshape(v30.shape[0], -1)[:, cm]
    thr = np.nanquantile(x, 0.95, axis=0)
    c = (x > thr).sum(1)
    return {'mean': c.mean(), 'p90': np.percentile(c, 90), 'p99': np.percentile(c, 99), 'sd_of_annual_mean': pd.Series(c).groupby(yrs_g).mean().std()}
obs = m2.gridmet_base(cfg, (1991, 2014))
yrs_g = obs.time.dt.year.values
o30 = ft.rolling_mean(obs['vpd'], 30).values
rows = [{'data': 'gridMET', **counts(o30)}]
for m in [x['name'] for x in cfg['climate']['models']]:
    base, _ = m2.nex_base(cfg, m, 'historical', (1991, 2014))
    yrs_g = base.time.dt.year.values
    rows.append({'data': m + ' (own p95)', **counts(ft.rolling_mean(base['vpd'], 30).values)})
    print(rows[-1], flush=True)
print(pd.DataFrame(rows).round(1).to_string())
