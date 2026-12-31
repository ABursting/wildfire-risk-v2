"""Owner question 2: Southeast, temperature-free, fire season, +2 C. Sign counts, size, natural variability (AR6 test), dependence."""
import sys, numpy as np, pandas as pd, xarray as xr, warnings
from scipy import stats
warnings.simplefilter("ignore"); OUT=sys.argv[1]
OLD=["ACCESS-CM2","MPI-ESM1-2-HR","EC-Earth3","FGOALS-g3","MIROC6","MRI-ESM2-0"]; NEW=["NorESM2-MM","CNRM-ESM2-1","GFDL-CM4","TaiESM1"]
MEMB=dict.fromkeys(OLD+NEW,"r1i1p1f1"); MEMB["FGOALS-g3"]="r3i1p1f1"; MEMB["CNRM-ESM2-1"]="r1i1p1f2"
g=pd.read_csv("data/published/warming_levels_cmip6.csv",comment="#"); g=g[g.apply(lambda r:MEMB.get(r.model)==r.ensemble,axis=1)]
P="data/processed/southeast/"; D={}
for f in ("milestone5a_v1/yearly_summary.nc","milestone5a_v1/yearly_summary_hybrid.nc","milestone13_risk_v1/yearly_summary.nc"):
    d=xr.open_dataset(P+f); y=d.year.values
    for q in ("risk_season_mean","risk_annual_mean"):
        for i,n in enumerate(d.series.values): D[(q,)+tuple(str(n).split("|"))]=np.nansum(d[q][i].values.astype(float),1)
B=(y>=1993)&(y<=2020)
def one(q,me,ver,lvl):
    R=[]
    for m in OLD+NEW:
        w=g[(g.model==m)&(g.warming_level==lvl)]; L=[];big=[];se=[]
        for r in w.itertuples():
            x=D[q,m,r.exp,me,ver]; f=(y>=r.start_year)&(y<=r.end_year); ch=np.log(x[f].mean()/x[B].mean()); L.append(ch)
            yy=y[B]; det=x[B]-np.polyval(np.polyfit(yy,x[B],1),yy); s=det.std(ddof=2)/x[B].mean()
            se.append(s*np.sqrt(1/20+1/28)); (abs(np.exp(ch)-1)>np.sqrt(2/20)*1.645*s) and print("   run beyond threshold:",m,r.exp,round(float(np.exp(ch)),3)); big.append(abs(np.exp(ch)-1)>np.sqrt(2/20)*1.645*s)   # AR6 WGI Cross-Chapter Box Atlas.1 threshold
        if L: R.append((m,np.exp(np.mean(L)),*(round(float(np.exp(v)),3) for v in (L+[np.nan]*2)[:2]),np.mean(se),np.mean(big)))
    return pd.DataFrame(R,columns="model ratio r245 r585 noise_se share_beyond_AR6_threshold".split())
for q,me,ver in (("risk_season_mean","hybrid","tfree"),("risk_season_mean","qdm","tfree"),("risk_season_mean","mbcn","tfree"),("risk_season_mean","hybrid","tcons"),("risk_annual_mean","hybrid","tfree")):
    t=one(q,me,ver,2.0); l=np.log(t.ratio.values); n=len(l); k=int((l>0).sum()); ci=stats.t.interval(.9,n-1,l.mean(),l.std(ddof=1)/np.sqrt(n))
    rng=np.random.default_rng(0); bs=np.median(rng.choice(l,(20000,n)),1)
    print(f"\n{q} {me} {ver}: up {k}/{n}; sign test one-sided {stats.binom.sf(k-1,n,.5):.3f} two-sided {stats.binomtest(k,n).pvalue:.3f}; 90% Clopper-Pearson for share up {np.round(stats.binomtest(k,n).proportion_ci(.9),2)}; mean x{np.exp(l.mean()):.3f} 90% CI {np.exp(ci).round(3)}; median 90% bootstrap {np.exp(np.quantile(bs,[.05,.95])).round(3)}; t p={stats.ttest_1samp(l,0).pvalue:.3f}, wilcoxon p={stats.wilcoxon(l).pvalue:.3f}; within +-5%: {int((abs(np.exp(l)-1)<.05).sum())}/{n}; models beyond AR6 variability threshold (mean over runs) {int((t.share_beyond_AR6_threshold>=.5).sum())}/{n}")
    print(t.round(3).to_string())
    if me=="hybrid" and ver=="tfree" and q=="risk_season_mean":
        for drop in ("NorESM2-MM","TaiESM1"): z=t[t.model!=drop].ratio; print("  without",drop,int((z>1).sum()),"of",len(z))
        both=t.set_index("model").ratio; m2=np.exp(np.log(both[["NorESM2-MM","TaiESM1"]]).mean()); z=np.r_[both.drop(["NorESM2-MM","TaiESM1"]),m2]; print("  pair as one vote",int((z>1).sum()),"of",len(z))
        r=t[["r245","r585"]].values; print("  individual runs up:",int((r>1).sum()),"of",np.isfinite(r).sum(),"; two scenario runs of a model disagree in sign:",int(((r[:,0]>1)!=(r[:,1]>1)).sum()),"of 10")
# prob of >=k of n under a true share p
for p in (.5,.6,.7,.8,.9): print("true share",p,"P(>=8 of 10)",round(stats.binom.sf(7,10,p),2),"P(>=7)",round(stats.binom.sf(6,10,p),2))
print("coin flip two-sided: 5 of 6",round(2*stats.binom.sf(4,6,.5),3),"8 of 10",round(2*stats.binom.sf(7,10,.5),3),"7 of 10",round(2*stats.binom.sf(6,10,.5),3))
