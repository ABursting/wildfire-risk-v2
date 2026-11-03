import sys, numpy as np, xarray as xr
d = sys.argv[1]
def es(tc): return 0.6108*np.exp(17.27*tc/(tc+237.3))
for r in ['ca','se']:
    L = {}
    for v in ['vpd','tmmx','tmmn','rmax','rmin','sph']:
        with xr.open_dataset(f'{d}/{v}_{r}_2020.nc') as ds:
            L[v] = ds[list(ds.data_vars)[0]].load().values.astype('float64')
    tx, tn = L['tmmx']-273.15, L['tmmn']-273.15
    esm = 0.5*(es(tx)+es(tn))
    vpd = L['vpd']
    ok = np.isfinite(vpd) & np.isfinite(esm) & np.isfinite(L['rmax'])
    # NEX-style: FAO-56 eq.19 with daily mean RH ~ (rmax+rmin)/2
    rhmean = 0.5*(L['rmax']+L['rmin'])
    v19 = esm*(1-rhmean/100)
    # FAO-56 eq.17: ea from RHmax at Tmin and RHmin at Tmax
    ea17 = 0.5*(es(tn)*L['rmax']/100 + es(tx)*L['rmin']/100)
    v17 = esm-ea17
    # from specific humidity (pressure from elevation unknown -> use 101.3 and 90 kPa bounds)
    for p in [101.3, 95.0]:
        ea_q = L['sph']*p/(0.622+0.378*L['sph'])
        vq = esm-ea_q
        print(r, f'sph-based (p={p}) VPD / gridMET VPD median ratio: {np.nanmedian(vq[ok]/np.maximum(vpd[ok],1e-3)):.3f}  mean diff {np.nanmean(vq[ok]-vpd[ok]):.3f}')
    for name, x in [('eq19 RHmean (NEX-style)', v19), ('eq17 RHmax/RHmin', v17)]:
        sel = ok & (vpd > 0.05)
        print(r, f'{name}: mean {np.nanmean(x[ok]):.3f} vs gridMET mean {np.nanmean(vpd[ok]):.3f} kPa; ratio of means {np.nanmean(x[ok])/np.nanmean(vpd[ok]):.3f}; median ratio {np.nanmedian(x[sel]/vpd[sel]):.3f}; corr {np.corrcoef(x[ok], vpd[ok])[0,1]:.3f}')
