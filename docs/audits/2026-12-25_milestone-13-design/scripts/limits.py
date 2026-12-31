"""Recompute screening statistics per current model and test the limits on corrections known to be worse."""
import pandas as pd, numpy as np
P="data/published/"
w=pd.read_csv(P+"southeast/milestone6/milestone6_v1/hybrid_weather_stats.csv"); r=pd.read_csv(P+"southeast/milestone6/milestone6_v1/hybrid_risk_stats.csv")
d=pd.read_csv(P+"southeast/milestone2/dependence_check.csv"); g=w[w.method=="obs"].iloc[0]
go=r[r.method=="obs"].set_index("version"); R=r[r.method!="obs"].set_index(["model","method","version"])
for me in("hybrid","mbcn","qdm"):
    rows=[]
    for m in w.model[w.method=="hybrid"]:
        x=w[(w.model==m)&(w.method==me)].iloc[0]; k={}
        for v,lc,le in(("tfree",-.17,.18),("tcons",-.10,.23)):
            k["C_"+v]=np.log(R.loc[(m,me,v),"count_p99"]/R.loc[(m,"qdm",v),"count_p99"]); k["E_"+v]=abs(np.log(R.loc[(m,me,v),"season_mean"]/go.loc[v,"season_mean"]))
        k["P1"]=abs(x.P1_lag1_vpd_season-g.P1_lag1_vpd_season); k["P2"]=abs(np.log(x.P2_sd_vpd30_season/g.P2_sd_vpd30_season))
        o=d[d.version=="obs"].iloc[0]; q=d[(d.model==m)&(d.version=="qdm")].iloc[0]
        k["SE6"]=abs(np.log(q.interannual_sd_season_vpd/o.interannual_sd_season_vpd))
        k["misses"]=sum([k["C_tfree"]<-.17 or k["C_tcons"]<-.10,k["E_tfree"]>.18 or k["E_tcons"]>.23,k["P1"]>.16,k["P2"]>.40,k["SE6"]>.80])
        k["P1summer"]=x.P1_lag1_vpd_summer-g.P1_lag1_vpd_summer; k["P2summer"]=np.log(x.P2_sd_vpd30_summer/g.P2_sd_vpd30_summer)
        rows.append({"model":m,**k})
    print(me);print(pd.DataFrame(rows).round(3).to_string())
for reg in("california","southeast"):
    d=pd.read_csv(P+f"{reg}/milestone2/dependence_check.csv"); o=d[d.version=="obs"].iloc[0]
    d["log_sd_ratio"]=np.log(d.interannual_sd_season_vpd/o.interannual_sd_season_vpd); d["lag1diff"]=d.lag1_autocorr_vpd-o.lag1_autocorr_vpd
    print(reg,d[["model","version","log_sd_ratio","lag1diff"]].round(3).to_string())
h=pd.read_csv(P+"california/milestone5a/milestone5a_v1/historical_check.csv"); print(h[["climate_model","version","abslog_season_mean","abslog_p90","abslog_extreme_cells_mean"]].round(3).to_string())
for reg,f in(("california","milestone6_v1"),("southeast","milestone6_v2")):
    c=pd.read_csv(P+f"{reg}/milestone6/{f}/risk_changes.csv"); me="qdm" if reg=="california" else "hybrid"
    c=c[(c.method==me)&c.window.isin(["GWL 2.0C","late_century"])]
    print(reg,c.pivot_table(index="climate_model",columns=["window","scenario","version"],values="risk_season_mean_ratio").round(2).to_string())
m=pd.read_csv(P.replace("published/","manifest/")+"california.csv",low_memory=False); s=pd.read_csv(P.replace("published/","manifest/")+"southeast.csv",low_memory=False)
a=pd.concat([m.assign(reg="ca"),s.assign(reg="se")]); a=a[a.dataset=="nex_gddp_cmip6"]
a["h"]=a.scenario=="historical"; print((a.groupby(["model","h"])[["transferred_bytes","bytes"]].sum()/1e9).round(2)); print(a.access_method.value_counts())
