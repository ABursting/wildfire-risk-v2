"""Raw climate file -> bias correction -> features -> fire model -> stored daily risk, for a few cells.
Own implementation of cleaning, QDM, features, anomalies and GSI; only the fitted fire model (joblib) is the project's.
For the Southeast hybrid step the project's hybrid function is used on MY inputs (it is a random-rotation method).
Usage: trace_raw_to_risk.py <region> <model> <scenario> <method qdm|hybrid> <n_cells>"""
import sys, glob, warnings, numpy as np, pandas as pd, xarray as xr, joblib
sys.path.insert(0,"src"); warnings.simplefilter("ignore")
R,M,SC,ME,N=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4],int(sys.argv[5])
cs=pd.read_csv(f"data/published/{R}/cells.csv").sort_values(["lat","lon"]); LA=np.sort(cs.lat.unique()); LO=np.sort(cs.lon.unique())
ci=cs[cs.in_region].reset_index(drop=True); ALL=len(ci)
rf=xr.open_dataset(f"data/processed/{R}/milestone13_risk_v1/risk_{M}_{SC}_{ME}_tfree.nc")
assert np.allclose(rf.lat,ci.lat) and np.allclose(rf.lon,ci.lon)
pick=np.random.default_rng(7).choice(ALL,N,replace=False); pick.sort()
il=np.searchsorted(LA,ci.lat.values); io=np.searchsorted(LO,ci.lon.values)
# ---------- observed gridMET, all in-region cells
def gm(v):
    out=[];t=[]
    for y in range(1991,2025):
        d=xr.open_dataset(f"data/raw/{R}/gridmet/gridmet_{v}_{y}_0p25.nc"); assert np.allclose(d.lat,LA) and np.allclose(d.lon,LO)
        out.append(d[v].values[:,il,io].astype("float32")); t.append(pd.DatetimeIndex(d.time.values).normalize()); d.close()
    return pd.DatetimeIndex(np.concatenate(t)),np.concatenate(out)
to,O={},{}
for k,v in (("tmax","tmmx"),("tmin","tmmn"),("pr","pr"),("vpd","vpd"),("wind","vs")):
    to,x=gm(v); O[k]=x-273.15 if k[0]=="t" else x
cap=np.maximum(300,2*np.nanmax(O["pr"],0))[pick]
# ---------- raw climate model
def nex(s,v):
    X=[];T=[];u=set();cal=set()
    for f in sorted(glob.glob(f"data/raw/{R}/nex_gddp/{M}/{s}/{v}/*.nc")):
        d=xr.open_dataset(f); y=int(f.split("_")[-2])
        assert np.allclose(d.lat.values,LA) and np.allclose(d.lon.values%360,LO%360),"grid"
        assert set(d.time.dt.year.values)=={y}; u.add(d[v].attrs.get("units")); cal.add(d.time.encoding.get("calendar",d.time.dt.calendar))
        X.append(d[v].values[:,il[pick],io[pick]].astype("float64")); T+= [(a,b,c) for a,b,c in zip(d.time.dt.year.values,d.time.dt.month.values,d.time.dt.day.values)]; d.close()
    return np.array(T),np.concatenate(X),u,cal
es=lambda t:0.6108*np.exp(17.27*t/(t+237.3))
def base(s):
    T,tx,u1,cal=nex(s,"tasmax");_,tn,u2,_=nex(s,"tasmin");_,rh,u3,_=nex(s,"hurs");_,p,u4,_=nex(s,"pr");_,w,u5,_=nex(s,"sfcWind")
    print(s,len(T),"days",T[0],T[-1],u1,u2,u3,u4,u5,cal)
    def spike(x):
        a=x[1:-1]-x[:-2];b=x[1:-1]-x[2:]; m=(abs(a)>25)&(abs(b)>25)&(np.sign(a)==np.sign(b)); x=x.copy(); x[1:-1][m]=np.nan; return x
    tx,tn=spike(tx)-273.15,spike(tn)-273.15; p=p*86400; p[p>cap]=np.nan
    return T,{"tmax":tx,"tmin":tn,"pr":p,"vpd":(es(tx)+es(tn))/2*(1-np.minimum(rh,100)/100),"wind":w}
Th,H=base("historical"); Tf,F=base(SC)
# ---------- QDM (own code)
tau=(np.arange(100)+.5)/100; TINY={"pr":.1,"vpd":1e-3,"wind":1e-2}; rng=np.random.default_rng(99)
def jit(x,v):
    x=x.astype("float64").copy()
    if v in TINY: k=x<TINY[v]; x[k]=rng.uniform(TINY[v]/100,TINY[v],k.sum())
    return x
oy=(to.year>=1991)&(to.year<=2014)
def qdm(v,T,X):
    o=jit(O[v][oy][:,pick],v); om=to.month.values[oy]; h=jit(H[v],v); x=jit(X,v); out=np.full(x.shape,np.nan); ys,ms=T[:,0],T[:,1]
    if ys.max()==2014: blocks=[(1991,2014,1991,2014)]
    else: blocks=[(2015,2024,2015,2044),(2025,2034,2015,2044),(2035,2044,2025,2054),(2045,2054,2035,2064),(2055,2064,2045,2074),(2065,2074,2055,2084),(2075,2084,2065,2094),(2085,2094,2071,2100),(2095,2100,2071,2100)]
    for b0,b1,w0,w1 in blocks:
        for m in range(1,13):
            r=(ys>=b0)&(ys<=b1)&(ms==m); w=(ys>=w0)&(ys<=w1)&(ms==m)
            for c in range(x.shape[1]):
                q=np.nanquantile(x[w,c],tau); u=np.interp(x[r,c],q,tau); hv=np.interp(u,tau,np.nanquantile(h[Th[:,1]==m,c],tau)); ov=np.interp(u,tau,np.nanquantile(o[om==m,c],tau))
                out[r,c]=ov+(x[r,c]-hv) if v[0]=="t" else ov*x[r,c]/hv
    if v=="pr": out[out<.1]=0
    out[~np.isfinite(X)]=np.nan
    return out.astype("float32")
print("own QDM windows used; compare with the code's block rule in bias.adjust")
h={v:qdm(v,Th,H[v]) for v in H}; f={v:qdm(v,Tf,F[v]) for v in F}
if ME=="hybrid":
    from wildfire import hybrid as hy
    starts=[int(a[0]) for a in np.array_split(np.arange(ALL),6)]; hh={v:h[v].copy() for v in h}; ff={v:f[v].copy() for v in f}
    bl=[(Tf[:,0]>=a)&(Tf[:,0]<=b) for a,b in ((2015,2044),(2045,2074),(2075,2100))]
    for j,c in enumerate(pick):
        loc=c-max(s for s in starts if s<=c); s1=lambda d,r=slice(None):{v:d[v][r][:,[j]] for v in d}
        a,b=hy.apply_hybrid({v:O[v][oy][:,[c]] for v in O},s1(h),[s1(f,r) for r in bl],{"obs":to.month.values[oy],"hist":Th[:,1],"blocks":[Tf[r,1] for r in bl]},n_iter=20,seed=42,pooled=True,wet_mm=1.,min_group=30,first_cell=int(loc))
        for v in h:
            hh[v][:,j]=a[v][:,0]
            for r,z in zip(bl,b): ff[v][r,j]=z[v][:,0]
        assert np.array_equal(np.nan_to_num(hh["pr"]),np.nan_to_num(h["pr"]))
    h,f=hh,ff
T=np.r_[Th,Tf]; B={v:np.r_[h[v],f[v]] for v in h}
# ---------- features (own code)
def feats(T,B,lat,doy):
    n=len(T); y,m=T[:,0],T[:,1]; D=pd.DataFrame; X={k:B[k] for k in ("vpd","tmax","wind")}
    for w in (7,30):
        mp=int(np.ceil(.8*w))
        for k in ("vpd","tmax"): X[f"{k}_mean_{w}d"]=D(B[k]).rolling(w,min_periods=mp).mean().values
        X[f"pr_sum_{w}d"]=D(B["pr"]).rolling(w,min_periods=mp).mean().values*w
    X["wind_p95_30d"]=D(B["wind"]).rolling(30,min_periods=24).quantile(.95).values
    p0=np.nan_to_num(B["pr"].astype("float64")); wy=y+(m>=10); X["pr_wateryear_to_date"]=D(p0).groupby(wy).cumsum().values-p0
    X["pr_wateryear_to_date"][:,~np.isfinite(B["pr"]).any(0)]=np.nan
    ins=(m>=10)|(m<=4); g=D(B["pr"].astype("float64"))[ins].groupby(wy[ins]); tot=g.mean(); cnt=g.count(); size=pd.Series(1,index=wy[ins]).groupby(level=0).sum()
    ex=np.maximum(size,212); tot=tot.mul(ex,axis=0).where(cnt.ge(.8*ex,axis=0)); X["pr_prev_wet_season"]=tot.reindex(np.where(m>4,y,y-1)).values
    ds=np.zeros(B["pr"].shape); run=np.zeros(ds.shape[1])
    for i in range(n): p=B["pr"][i]; run=np.where(p<1,np.minimum(run+1,120),0); ds[i]=np.where(np.isfinite(p),run,np.nan)
    X["dry_streak"]=ds
    dec=np.deg2rad(23.45)*np.sin(2*np.pi*(284+doy)/365); la=np.deg2rad(lat); dl=24/np.pi*np.arccos(np.clip(-np.tan(la)[None]*np.tan(dec)[:,None],-1,1))
    r=lambda z,a,b:np.clip((z-a)/(b-a),0,1); X["gsi"]=D(r(B["tmin"].astype(float),-2,5)*(1-r(B["vpd"].astype(float),.9,4.1))*r(dl,10,11)).rolling(21,min_periods=17).mean().values
    return X
leap=lambda y:(y%4==0)&((y%100!=0)|(y%400==0)); cum=np.array([0,31,59,90,120,151,181,212,243,273,304,334])
nolp=not ((T[:,1]==2)&(T[:,2]==29)).any(); doy=cum[T[:,1]-1]+T[:,2]+(0 if nolp else (leap(T[:,0])&(T[:,1]>2)))
print("no 29 February in series:",nolp)
X=feats(T,B,ci.lat.values[pick],doy)
To=np.c_[to.year,to.month,to.day]; Xo=feats(To,O,ci.lat.values,to.dayofyear.values); od=np.minimum(to.dayofyear.values,365); tr=(to.year>=1992)&(to.year<=2014)
for v in ("vpd","vpd_mean_30d","tmax_mean_30d","wind_p95_30d","pr_wateryear_to_date","pr_prev_wet_season"):
    mu=np.zeros((365,N));sd=np.zeros((365,N))
    for k in range(1,366):
        e=abs(od-k); r=tr&(np.minimum(e,365-e)<=15); z=Xo[v][r]; s=np.nanstd(z,0); mu[k-1]=np.nanmean(z[:,pick],0); sd[k-1]=np.maximum(np.nan_to_num(s[pick],nan=0),.05*np.nanmax(s))
    X[v+"_anom"]=(X[v]-mu[np.minimum(doy,365)-1])/sd[np.minimum(doy,365)-1]
for v in ("frg_I_share","frg_II_share","frg_III_share","frg_IV_share","frg_V_share","burnable_fraction"): X[v]=np.tile(ci[v].values[pick],(len(T),1))
X["vpd_normal"]=np.tile(np.nanmean(O["vpd"][tr][:,pick],0),(len(T),1)); X["pr_normal_annual"]=np.tile(np.nanmean(Xo["pr_sum_30d"][tr][:,pick],0)/30*365.25,(len(T),1))
b=joblib.load(f"models/{R}/milestone5a_v1.joblib"); med=b["medians"]
ok=np.isfinite(X["vpd_mean_30d"])&np.isfinite(X["pr_prev_wet_season"])
seas=[6,7,8,9,10] if R=="california" else [2,3,4,10,11]; B0=1991 if R=="california" else 1993
ys=xr.open_dataset(f"data/processed/{R}/milestone13_risk_v1/yearly_summary.nc")
for ver in ("tfree","tcons"):
    mod,cols=b["models"][ver]; Z=pd.DataFrame({c:np.asarray(X[c])[ok] for c in cols}).fillna(med)
    p=np.full(ok.shape,np.nan); p[ok]=mod.predict_proba(Z.to_numpy("float32"))[:,1]
    d=xr.open_dataset(f"data/processed/{R}/milestone13_risk_v1/risk_{M}_{SC}_{ME}_{ver}.nc"); L=d.risk_logit.values[:,pick]; t=pd.DatetimeIndex(d.time.values)
    assert (np.c_[t.year,t.month,t.day]==T).all(),"dates"
    S=1/(1+np.exp(-L.astype(float))); g=np.isfinite(S)&np.isfinite(p); lp=np.log(p/(1-p))
    print(f"{ver}: same missing pattern {np.array_equal(np.isfinite(S),np.isfinite(p))}; |logit diff| median {np.median(abs(lp-L)[g]):.5f}, 99th pct {np.percentile(abs(lp-L)[g],99):.4f}, corr {np.corrcoef(lp[g],L[g])[0,1]:.6f}; mean ratio mine/stored {p[g].mean()/S[g].mean():.5f}")
    sm=np.isin(T[:,1],seas); yy=T[:,0]
    def rt(q,a,e): fm=lambda a,e:np.nansum(np.nanmean(np.stack([np.nanmean(q[(yy==k)&sm],0) for k in range(a,e+1)]),0)); return fm(a,e)/fm(B0,2020)
    print("   sample-cell fire-season ratio 2041-70 / 2071-2100: mine",round(rt(p,2041,2070),4),round(rt(p,2071,2100),4)," stored daily",round(rt(S,2041,2070),4),round(rt(S,2071,2100),4))
    a=ys.sel(series=f"{M}|{SC}|{ME}|{ver}"); md=0
    for k in (1993,2016,2050,2099): md=max(md,np.nanmax(abs(np.nanmean(S[(yy==k)&sm],0)/a.risk_season_mean.sel(year=k).values[pick]-1)),np.nanmax(abs(np.nanmean(S[yy==k],0)/a.risk_annual_mean.sel(year=k).values[pick]-1)))
    print("   daily file -> yearly summary, largest relative difference",f"{md:.1e}")
