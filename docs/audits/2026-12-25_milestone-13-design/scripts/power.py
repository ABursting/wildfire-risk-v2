"""False-fail rate for a 7th model exchangeable with the six, using correlated half-normal misfits; limit = max of six + margin."""
import numpy as np
rng=np.random.default_rng(1)
# margins as a multiple of the SD of the statistic, estimated from the six (limits.py): E .042/.06, P1 .05/.03, P2 .10/.13, SE6 .21/.22, CA1 .058/.017, CA2 .099/.037, CA3 .072/.08, CA4 .072/.05, CA5 .05/.018, CA6 .21/.15
m=np.array([.7,1.6,.8,.95,3.4,2.7,.9,1.4,2.8,1.4])
for rho in(0,.5):
    miss=[]
    for _ in range(20000):
        x=np.abs(np.sqrt(rho)*rng.normal(size=(7,1))+np.sqrt(1-rho)*rng.normal(size=(7,10)))
        miss.append((x[6]>x[:6].max(0)+m).sum())
    miss=np.array(miss);print("rho",rho,"clean %.2f borderline %.2f fail %.3f"%((miss==0).mean(),(miss==1).mean(),(miss>1).mean()))
