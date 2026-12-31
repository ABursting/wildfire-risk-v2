"""Independent: every 'original six stands out' verdict (risk ranks, emergence, strain), strain medians from yearly_runs."""
import sys, itertools as it, numpy as np, pandas as pd, glob
OUT=sys.argv[1]
OLD=["ACCESS-CM2","MPI-ESM1-2-HR","EC-Earth3","FGOALS-g3","MIROC6","MRI-ESM2-0"]; NEW=["NorESM2-MM","CNRM-ESM2-1","GFDL-CM4","TaiESM1"]
MEMB=dict.fromkeys(OLD+NEW,"r1i1p1f1"); MEMB["FGOALS-g3"]="r3i1p1f1"; MEMB["CNRM-ESM2-1"]="r1i1p1f2"
g=pd.read_csv("data/published/warming_levels_cmip6.csv",comment="#"); g=g[g.apply(lambda r:MEMB.get(r.model)==r.ensemble,axis=1)]
for R,main,B in (("california","qdm",(1991,2020)),("southeast","hybrid",(1993,2020))):
    print("=====",R)
    v=pd.read_csv(f"{OUT}/votes_{R}.csv")
    rk=[]
    for k,d in v.groupby(["q","method","ver","window","scen"]):
        s=np.log(d.set_index("model").ratio)
        if len(s)<10: continue
        o=s[OLD].mean(); ss=np.array([np.mean(c) for c in it.combinations(s.values,6)]); rk.append((*k,(ss<o-1e-12).mean(),(ss<=o+1e-12).mean()))
    rk=pd.DataFrame(rk,columns="q method ver window scen below atbelow".split())
    print("risk: comparisons",len(rk),"; nearest the edges:\n",rk[(rk.atbelow<.08)|(rk.below>.92)].round(3).to_string())
    e=pd.read_csv(f"{OUT}/emergence_{R}.csv"); e["out"]=(e.old6<e.lo-1e-12)|(e.old6>e.hi+1e-12)
    print("emergence rows where the original six are outside the middle 90 %:\n",e[e.out].round(3).to_string())
    p=f"data/published/{R}"
    y=pd.concat([pd.read_csv(f) for f in glob.glob(f"{p}/milestone5b/milestone5b_v1/yearly_runs*.csv.gz")+glob.glob(f"{p}/milestone13/milestone13_strain_v1/yearly_runs*.csv.gz")]).drop_duplicates()
    es=pd.read_csv(f"{p}/milestone13/milestone13_v1/ensemble_strain.csv"); cs=pd.read_csv(f"{p}/milestone13/milestone13_v1/compare_strain.csv")
    rows=[];worst=0;mism=0
    for (me,ver,iv),d in y.groupby(["method","version","index_variant"]):
        if me not in es.method.unique(): continue
        D={k:x.set_index("year") for k,x in d.groupby(["climate_model","scenario"])}
        for stat in ("high_days","core_span_days","longest_run_days"):
            def ch(m,s,a,b): z=D[m,s][stat]; assert z.index.is_unique; return z.loc[a:b].mean()-z.loc[B[0]:B[1]].mean()
            for w,sc,a,b in [("mid_century","ssp245",2041,2070),("mid_century","ssp585",2041,2070),("late_century","ssp245",2071,2100),("late_century","ssp585",2071,2100)]+[(f"GWL {l}C","both",l,None) for l in (1.5,2.0,3.0,4.0)]:
                vt={}
                for m in OLD+NEW:
                    if b: vt[m]=ch(m,sc,a,b)
                    else:
                        q=g[(g.model==m)&(g.warming_level==a)&g.exp.isin(["ssp245","ssp585"])]
                        if len(q): vt[m]=np.mean([ch(m,r.exp,r.start_year,r.end_year) for r in q.itertuples()])
                x=np.array(list(vt.values())); sel=lambda t:t[(t.method==me)&(t.version==ver)&(t.index_variant==iv)&(t.window==w)&(t.window_scenario==sc)&(t.quantity==stat+"_change")].iloc[0]
                r=sel(es); worst=max(worst,abs(np.median(x)-r["median"]),abs(x.min()-r["min"]),abs(x.max()-r["max"]))
                so=None
                if len(vt)==10:
                    o=np.mean([vt[m] for m in OLD]); ss=[np.mean(c) for c in it.combinations(x,6)]; lo,hi=np.quantile(ss,[.05,.95]); so="low" if o<lo-1e-9 else "high" if o>hi+1e-9 else ""
                    mism+= bool(so)!=(str(sel(cs).distinguishable)=="True")
                om=[vt[m] for m in OLD if m in vt]
                rows.append((me,ver,iv,stat,w,sc,len(x),np.median(x),x.min(),x.max(),(x>0).sum(),np.median(om),(np.array(om)>0).sum(),so))
    T=pd.DataFrame(rows,columns="method ver variant stat window scen n med min max up med6 up6 out".split()); T.to_csv(f"{OUT}/strain_{R}.csv",index=False)
    print("strain: max |diff|",worst,"verdict mismatches",mism)
    print(T[(T.method==main)&(T.variant=="starts")].round(1).to_string())
    c=T[(T.method==main)&T.out.notna()&~T.variant.str.startswith("reweighted")]; print(c.groupby("stat").size().to_dict(), "stand out:\n",c[c.out!=""].groupby(["stat","variant","out"]).size())
    c=T[(T.method==main)&T.out.notna()]; print("incl. reweighted:",c.groupby("stat").size().to_dict(),"\n",c[c.out!=""].groupby(["stat","variant","out"]).size())
