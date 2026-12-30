"""TaiESM1 (Southeast): is the large mid-century rise a fault? Spread over cells/years, step at the 2014/15 seam, impossible heat."""
import xarray as xr, numpy as np, pandas as pd, glob
P="data/processed/southeast/"
new=xr.open_dataset(P+"milestone13_risk_v1/yearly_summary.nc"); h6=xr.open_dataset(P+"milestone5a_v1/yearly_summary_hybrid.nc"); y=new.year.values
def get(m,s,v="risk_annual_mean"): 
    d=new if f"{m}|{s}|hybrid|tfree" in new.series.values else h6
    return d[v].sel(series=f"{m}|{s}|hybrid|tfree").values.astype(float)
M=["ACCESS-CM2","EC-Earth3","MIROC6","MPI-ESM1-2-HR","MRI-ESM2-0","FGOALS-g3","NorESM2-MM","CNRM-ESM2-1","GFDL-CM4","TaiESM1"]
for m in M:
    x=get(m,"ssp585"); b=np.nanmean(x[(y>=1993)&(y<=2020)],0); f=np.nanmean(x[(y>=2041)&(y<=2070)],0); r=f/b
    reg=np.nansum(x,1); a=reg[(y>=1993)&(y<=2014)]; c=reg[(y>=2015)&(y<=2024)]; x2=get(m,"ssp245"); reg2=np.nansum(x2,1); c2=reg2[(y>=2015)&(y<=2024)]
    j=reg[(y>=2041)&(y<=2070)]; j2=np.sort(j)
    print(f"{m:14s} cells: p5/50/95 of ratio {np.nanpercentile(r,[5,50,95]).round(2)}  cells>1 {np.mean(r>1):.2f} | 2015-24 vs 1993-2014: ssp585 {c.mean()/a.mean():.2f} ssp245 {c2.mean()/a.mean():.2f} | regional ratio {j.mean()/reg[(y>=1993)&(y<=2020)].mean():.2f}, without the 3 highest years {j2[:-3].mean()/reg[(y>=1993)&(y<=2020)].mean():.2f}")
for m in ("GFDL-CM4","TaiESM1","NorESM2-MM","CNRM-ESM2-1"):
    print(m,"base risk map lat bands ratio 2041-70:",end=" ")
    x=get(m,"ssp585"); r=np.nanmean(x[(y>=2041)&(y<=2070)],0); b=np.nanmean(x[(y>=1993)&(y<=2020)],0); la=new.lat.values
    print({f"{l}-{l+3}":round(float(np.nansum(r[(la>=l)&(la<l+3)])/np.nansum(b[(la>=l)&(la<l+3)])),2) for l in range(24,37,3)})
# above-record heat, raw
rec=[]
for s in ("ssp245","ssp585"):
    for f in sorted(glob.glob(f"data/raw/southeast/nex_gddp/TaiESM1/{s}/tasmax/*.nc")):
        d=xr.open_dataset(f); x=d.tasmax.values; i=np.argwhere(x>273.15+56.7)
        for t,a,b in i: rec.append((s,str(d.time.values[t])[:10],float(d.lat[a]),float(d.lon[b]),x[t,a,b]-273.15))
        d.close()
rec=pd.DataFrame(rec,columns="scen date lat lon c".split()); print(len(rec)); print(rec.groupby(["scen",rec.date.str[:7]]).c.agg(["size","max"]).to_string()); print(rec[["lat","lon"]].describe().loc[["min","max"]])
