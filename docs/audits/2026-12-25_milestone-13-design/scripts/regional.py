"""IPCC Atlas regional means (small text tables): change per degree of global warming, late century ssp585 vs 1991-2020-ish."""
import pandas as pd,subprocess,io,numpy as np
B="https://api.github.com/repos/SantanderMetGroup/ATLAS/contents/datasets-aggregated-regionally/data/CMIP6/"
M={"ACCESS-CM2":"r1i1p1f1","MPI-ESM1-2-HR":"r1i1p1f1","EC-Earth3":"r1i1p1f1","FGOALS-g3":"r1i1p1f1","MIROC6":"r1i1p1f1","MRI-ESM2-0":"r1i1p1f1","NorESM2-MM":"r1i1p1f1","GFDL-CM4":"r1i1p1f1","GFDL-ESM4":"r1i1p1f1","CNRM-ESM2-1":"r1i1p1f2","TaiESM1":"r1i1p1f1"}
def g(v,m,s,e):
    t=subprocess.run(["curl","-sS","-H","Accept: application/vnd.github.raw","--fail","-m","60",f"{B}CMIP6_{v}/CMIP6_{m}_{s}_{e}.csv"],capture_output=True,text=True)
    if t.returncode:return None
    d=pd.read_csv(io.StringIO(t.stdout),comment="#");d["y"]=d.date.str[:4].astype(int);d["m"]=d.date.str[5:7].astype(int);return d
for m,e in M.items():
    r=[]
    for v in("tas_landsea","pr_land"):
        h,f=g(v,m,"historical",e),g(v,m,"ssp585",e)
        r.append(None if h is None or f is None else (h,f))
    if any(x is None for x in r):print(m,"missing",[x is None for x in r]);continue
    f=lambda k,c,mo=range(1,13):[d[(d.y>=a)&(d.y<=b)&d.m.isin(mo)][c].mean() for d,a,b in((r[k][0],1985,2014),(r[k][1],2071,2100))]
    a,b=f(0,"world");G=b-a;o=f"{m:15s} global {G:.1f}C"
    for c,mo,n in(("WNA",(6,7,8,9,10),"WNA Jun-Oct"),("WNA",(10,11,12,1,2,3,4),"WNA wet"),("ENA",range(5,10),"ENA May-Sep"),("ENA",(2,3,4,10,11),"ENA fire")):
        t0,t1=f(0,c,mo);p0,p1=f(1,c,mo);o+=f" | {n}: T {(t1-t0)/G:.2f}/C P {100*(p1/p0-1)/G:+.1f}%/C"
    print(o)
