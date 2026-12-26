import subprocess,re,urllib.request,urllib.parse,sys
B="https://nex-gddp-cmip6.s3.us-west-2.amazonaws.com/"
def ls(prefix,delim=None):
    ks,ps,tok=[],[],None
    while True:
        q={"list-type":"2","prefix":prefix}
        if delim:q["delimiter"]=delim
        if tok:q["continuation-token"]=tok
        t=subprocess.run(["curl","-sS","--fail","-m","60",B+"?"+urllib.parse.urlencode(q)],capture_output=True,text=True,check=True).stdout
        ks+=re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>",t); ps+=re.findall(r"<CommonPrefixes><Prefix>([^<]+)",t)
        m=re.search(r"<NextContinuationToken>([^<]+)<",t)
        if not m:return ks,ps
        tok=m.group(1)
R="NEX-GDDP-CMIP6/"
for m in "GFDL-CM4 GFDL-ESM4 NorESM2-MM CNRM-ESM2-1 TaiESM1 UKESM1-0-LL CanESM5".split():
    out=[]
    for s,(a,b) in {"historical":(1991,2014),"ssp245":(2015,2100),"ssp585":(2015,2100)}.items():
        _,mem=ls(f"{R}{m}/{s}/","/")
        for me in mem:
            for v in "tasmax tasmin pr hurs sfcWind".split():
                ks,_=ls(f"{me}{v}/")
                g={}
                for k,_s in ks:
                    x=re.search(r"_(g\w+)_(\d{4})(?:_v([\d.]+))?\.nc$",k)
                    if x:g.setdefault(x.group(1),{}).setdefault(int(x.group(2)),set()).add(x.group(3))
                out.append((s,me.split("/")[-2],v,{q:(sum(y in d for y in range(a,b+1)),b-a+1,sorted({z or '1.0' for w in d.values() for z in w})) for q,d in g.items()}))
    print("==",m)
    for o in out:print("  ",*o)
