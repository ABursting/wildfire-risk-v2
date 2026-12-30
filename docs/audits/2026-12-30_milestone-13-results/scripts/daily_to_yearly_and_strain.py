"""Daily risk files (all four new models, main method) -> yearly summaries and high-strain days, own code."""
import numpy as np, pandas as pd, xarray as xr, warnings; warnings.simplefilter("ignore")
for R,me,seas in (("california","qdm",[6,7,8,9,10]),("southeast","hybrid",[2,3,4,10,11])):
    ys=xr.open_dataset(f"data/processed/{R}/milestone13_risk_v1/yearly_summary.nc"); c=pd.read_csv(f"data/published/{R}/strain_prep_v2/cells_psa.csv")
    psa={(round(a,3),round(b,3)):u for a,b,u in zip(c.lat,c.lon,c.psa)}
    yr=pd.read_csv(f"data/published/{R}/milestone13/milestone13_strain_v1/yearly_runs.csv.gz")
    for M in ("NorESM2-MM","CNRM-ESM2-1","GFDL-CM4","TaiESM1"):
        for v in ("tfree","tcons"):
            hist={}
            for s in ("ssp245","ssp585"):
                d=xr.open_dataset(f"data/processed/{R}/milestone13_risk_v1/risk_{M}_{s}_{me}_{v}.nc"); p=(1/(1+np.exp(-d.risk_logit.values))).astype("float32"); t=pd.DatetimeIndex(d.time.values)
                assert not t.has_duplicates and t.is_monotonic_increasing
                hist[s]=p[t.year<=2014]; a=ys.sel(series=f"{M}|{s}|{me}|{v}"); sm=np.isin(t.month,seas); e=0
                for y in range(1993,2101,9):
                    for q,k in (("risk_season_mean",sm&(t.year==y)),("risk_annual_mean",t.year==y)):
                        e=max(e,np.nanmax(abs(np.nanmean(p[k],0,dtype="float64")/a[q].sel(year=y).values-1)))
                u=np.array([psa[round(float(x),3),round(float(z),3)] for x,z in zip(d.lat,d.lon)]); n=sorted(set(u)); ok=np.isfinite(p).any(1); q=np.nan_to_num(p[ok]); tt=t[ok]
                L=np.stack([q[:,u==k].sum(1,dtype="float64") for k in n],1); b=(tt.year>=1991)&(tt.year<=2020); X=L>np.quantile(L[b],.95,axis=0)
                w=np.array([L[b,j][X[b,j]].mean() for j in range(len(n))]); w/=w.sum(); I=X@w; H=I>=np.quantile(I[b],.95)-1e-12
                mine=pd.Series(H,index=tt.year).groupby(level=0).sum(); st=yr[(yr.climate_model==M)&(yr.scenario==s)&(yr.method==me)&(yr.version==v)&(yr.index_variant=="starts")].set_index("year").high_days
                print(R,M,s,v,f"yearly summary max rel diff {e:.1e}; high days: largest yearly difference {int((mine-st).abs().max())} of {len(st)} years; days/yr base {mine.loc[1993:2020].mean():.1f}")
            print("   history identical in both scenarios:",np.array_equal(hist["ssp245"],hist["ssp585"],equal_nan=True))
