"""Independent recomputation (no project code) of the Milestone 13 risk, group-of-six and emergence numbers.
Usage: python recompute_ensemble.py <region> <outdir>   (run from the repository root; read-only on the repo)"""
import sys, itertools as it, numpy as np, pandas as pd, xarray as xr, warnings
warnings.simplefilter("ignore")
R, OUT = sys.argv[1], sys.argv[2]
OLD = ["ACCESS-CM2","MPI-ESM1-2-HR","EC-Earth3","FGOALS-g3","MIROC6","MRI-ESM2-0"]
NEW = ["NorESM2-MM","CNRM-ESM2-1","GFDL-CM4","TaiESM1"]
MEMB = dict.fromkeys(OLD+NEW, "r1i1p1f1"); MEMB["FGOALS-g3"]="r3i1p1f1"; MEMB["CNRM-ESM2-1"]="r1i1p1f2"
METH = ["qdm"] if R=="california" else ["hybrid"]
METH += ["mbcn"] + (["qdm"] if R!="california" else [])
BASE = (1991,2020) if R=="california" else (1993,2020)
P = f"data/processed/{R}"
files = {"california":[f"{P}/milestone5a_v1/yearly_summary.nc",f"{P}/milestone5a_v1/yearly_summary_mbcn.nc",f"{P}/milestone13_risk_v1/yearly_summary.nc"],
 "southeast":[f"{P}/milestone5a_v1/yearly_summary.nc",f"{P}/milestone5a_v1/yearly_summary_hybrid.nc",f"{P}/milestone13_risk_v1/yearly_summary.nc"]}[R]
S, A = {}, {}
for f in files:
    d = xr.open_dataset(f); yr = d.year.values
    for i,n in enumerate(d.series.values):
        k = tuple(str(n).split("|")); assert k not in S, k
        S[k] = d.risk_season_mean[i].values.astype(float); A[k] = d.risk_annual_mean[i].values.astype(float)
print(R, len(S), "series; models", sorted({k[0] for k in S}))
g = pd.read_csv("data/published/warming_levels_cmip6.csv", comment="#")
def win(m,s,l):
    r = g[(g.model==m)&(g.exp==s)&(g.warming_level==l)&(g.ensemble==MEMB[m])]
    assert len(r)<=1; return None if r.empty else (int(r.start_year.iloc[0]),int(r.end_year.iloc[0]))
def mean(x,a,b): return np.nanmean(x[(yr>=a)&(yr<=b)],0)
def ratio(x,a,b): return np.nansum(mean(x,a,b))/np.nansum(mean(x,*BASE))
PUB = f"data/published/{R}/milestone13/milestone13_v1/"
er = pd.read_csv(PUB+"ensemble_risk.csv"); cr = pd.read_csv(PUB+"compare_risk.csv")
rows, votes, worst, wc, dis = [], [], 0, 0, []
W = [("mid_century","ssp245",2041,2070),("mid_century","ssp585",2041,2070),("late_century","ssp245",2071,2100),("late_century","ssp585",2071,2100)]+[(f"GWL {l}C","both",l,None) for l in (1.5,2.0,3.0,4.0)]
for q,D in (("risk_season_mean_ratio",S),("risk_annual_mean_ratio",A)):
  for me in METH:
    for v in ("tfree","tcons"):
      for w,sc,a,b in W:
        vt = {}
        for m in OLD+NEW:
            if b: vt[m]=ratio(D[m,sc,me,v],a,b)
            else:
                l=[np.log(ratio(D[m,s,me,v],*win(m,s,a))) for s in ("ssp245","ssp585") if win(m,s,a)]
                if l: vt[m]=np.exp(np.mean(l))
        x=np.array(list(vt.values())); med=np.median(x)
        for m,z in vt.items(): votes.append((q,me,v,w,sc,m,z))
        r=er[(er.quantity==q)&(er.method==me)&(er.version==v)&(er.window==w)&(er.window_scenario==sc)].iloc[0]
        up=int((x>1).sum()); share=np.mean(np.sign(x-1)==np.sign(med-1))
        worst=max(worst,abs(med-r["median"]),abs(x.min()-r["min"]),abs(x.max()-r["max"])); 
        assert bool(share>=.8)==bool(r.models_agree) and len(x)==r.n_models and abs(share-r.share_same_sign)<1e-9,(q,me,v,w)
        c=cr[(cr.quantity==q)&(cr.method==me)&(cr.version==v)&(cr.window==w)&(cr.window_scenario==sc)].iloc[0]
        lo=hi=np.nan; fl=None
        if all(m in vt for m in OLD) and len(vt)>6:
            L={m:np.log(z) for m,z in vt.items()}; o=np.mean([L[m] for m in OLD])
            ss=[np.mean(z) for z in it.combinations(L.values(),6)]; lo,hi=np.quantile(ss,[.05,.95]); fl=bool(o<lo-1e-9 or o>hi+1e-9)
            wc=max(wc,abs(np.exp(lo)-c.subset_low),abs(np.exp(hi)-c.subset_high))
            if str(c.distinguishable)!=str(fl): dis.append((q,me,v,w,sc))
        ol=np.array([vt[m] for m in OLD if m in vt])
        rows.append((q,me,v,w,sc,len(x),med,x.min(),x.max(),up,np.median(ol),ol.min(),ol.max(),int((ol>1).sum()),len(ol),fl))
T=pd.DataFrame(rows,columns="q method ver window scen n med min max up med6 min6 max6 up6 n6 stands_out".split())
T.to_csv(f"{OUT}/risk_{R}.csv",index=False); pd.DataFrame(votes,columns="q method ver window scen model ratio".split()).to_csv(f"{OUT}/votes_{R}.csv",index=False)
print("max |diff| median/min/max vs ensemble_risk.csv",worst,"| group bounds",wc,"| verdict mismatches",dis)
pd.set_option("display.width",220); print(T.round(3).to_string())
# --- emergence
ce=pd.read_csv(PUB+"compare_emergence.csv"); es=pd.read_csv(PUB+"emergence_summary.csv"); e2=pd.read_csv(PUB+"emergence_two_thirds.csv")
def emerge(x,thr):
    b=(yr>=BASE[0])&(yr<=BASE[1]); mu=np.nanmean(x[b],0); sd=np.nanstd(x[b],0,ddof=1)
    out=np.full(x.shape[1],np.inf); alive=np.ones(x.shape[1],bool)
    # walk back from 2090 while the 21-year mean stays past the threshold
    for y in range(2090,1990,-1):
        w=x[(yr>=y-10)&(yr<=y+10)]
        if len(w)<21: break
        sn=(w.mean(0)-mu)/sd
        with np.errstate(invalid="ignore"): alive&=(sn>=thr) if thr>0 else (sn<=thr)
        out[alive]=y
    return out
ew=0; er_=[]
for me in METH:
  for v in ("tfree","tcons"):
    for sc in ("ssp245","ssp585"):
      for thr in (1.,2.,-1.):
        E=np.stack([emerge(S[m,sc,me,v],thr) for m in OLD+NEW])
        def share(idx,need,h):
            z=E[list(idx)]; n=np.isfinite(z).sum(0); return np.mean((n>=need)&(np.median(z,0)<=h))
        for h in (2050,2090):
            sel=lambda d:d[(d.method==me)&(d.version==v)&(d.scenario==sc)&(d.threshold_sn==thr)&(d.by_year==h)].iloc[0]
            o=share(range(6),4,h); ss=np.array([share(c,4,h) for c in it.combinations(range(10),6)]); a=share(range(10),6,h); t=share(range(10),7,h)
            lo,hi=np.quantile(ss,[.05,.95]); c=sel(ce)
            ew=max(ew,abs(o-c.share_old),abs(ss.mean()-c.share_subsets_mean),abs(lo-c.subset_low),abs(hi-c.subset_high),abs(a-sel(es).share_cells),abs(t-sel(e2).share_cells))
            er_.append((me,v,sc,thr,h,o,ss.mean(),lo,hi,a,t,(ss<=o).mean()))
print("emergence: max |diff| vs tables",ew)
Z=pd.DataFrame(er_,columns="method ver scen thr by old6 groups lo hi ten6 ten7 old_pctile".split()); Z.to_csv(f"{OUT}/emergence_{R}.csv",index=False)
print(Z[(Z.method==METH[0])&(Z.by==2090)].round(3).to_string())
