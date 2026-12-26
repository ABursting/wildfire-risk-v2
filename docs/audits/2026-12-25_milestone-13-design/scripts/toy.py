"""Can the 'old six inside the middle 90 % of six-model subsets' rule ever fire?"""
import itertools as it, numpy as np
from math import comb
rng=np.random.default_rng(0)
def rule(v,stat,n_old=6):
    s=np.array([stat(v[list(c)]) for c in it.combinations(range(len(v)),6)])
    lo,hi=np.quantile(s,[.05,.95]); o=stat(v[:n_old]); return o<lo or o>hi, (s==o).mean()
for add in (3,4,5):
    N=6+add
    v=np.r_[np.linspace(1.1,1.2,6),np.linspace(.5,.6,add)]   # new models all far below old
    print(N,comb(N,6),"extreme case: median rule fires",rule(np.log(v),np.median),"| mean fires",rule(np.log(v),np.mean))
    # random draws, new models shifted by delta SD
    for d in (0,1,2,5):
        f=[[],[],[]]
        for _ in range(400):
            v=np.r_[rng.normal(0,1,6),rng.normal(-d,1,add)]
            f[0].append(rule(v,np.median)[0]); f[1].append(rule(v,np.mean)[0]); f[2].append(rule(v,np.max)[0] or rule(v,np.min)[0])
        print("  shift",d,"SD: fires median %.2f mean %.2f range %.2f"%tuple(map(np.mean,f)))
print("coin flip agree >=80%:",[(n,k,round(2*sum(comb(n,j) for j in range(k,n+1))/2**n,3)) for n,k in((6,5),(9,8),(10,8))])
print("P(cell 'emerged') if each model emerges with prob p:")
for p in(.3,.4,.5,.6,.7):
    print(p,{f"{k}of{n}":round(sum(comb(n,j)*p**j*(1-p)**(n-j) for j in range(k,n+1)),2) for n,k in((6,4),(9,5),(10,6),(9,6),(10,7))})
