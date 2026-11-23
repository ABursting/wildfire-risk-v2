"""Does the number of MBCn iterations trade link restoration against noise? Model link 0.2,
observed 0.8, 24 years (as the design). Run from the repo root."""
import sys
import numpy as np
sys.path.insert(0, "src")
sys.path.insert(0, "docs/audits/2026-11-18_m6-hybrid-design/scripts")
import toy_hybrid as T  # noqa: E402
from wildfire import mbcn  # noqa: E402

orig = mbcn.mbcn_ranks
for n_iter in (3, 5, 10, 20):
    mbcn.mbcn_ranks = lambda o, h, p, n_iter_=n_iter, **kw: orig(o, h, p, n_iter=n_iter_, seed=kw.get("seed", 0))
    rows = []
    for seed in (1, 2):
        rng = np.random.default_rng(seed)
        obs = T.world(rng, rho=0.8, contrast=0.8)
        mod = T.world(rng, rho=0.2, contrast=0.8)
        q = T.qdm_hist(mod, obs, rng)
        h1, _ = T.hybrid(obs, q, seed=seed)
        mo, mq, mh = T.metrics(obs), T.metrics(q), T.metrics(h1)
        rows.append(((mh["rho_tv"] - mq["rho_tv"]) / (mo["rho_tv"] - mq["rho_tv"]),
                     mq["lag1_vpd"], mh["lag1_vpd"], mo["lag1_vpd"], mq["coh_d1"], mh["coh_d1"]))
    r = np.mean(rows, 0)
    print(f"n_iter={n_iter:2d}: B closure {r[0]:.2f} | lag1 QDM {r[1]:.3f} hybrid {r[2]:.3f} obs {r[3]:.3f}"
          f" | coh_d1 QDM {r[4]:.3f} hybrid {r[5]:.3f}")
mbcn.mbcn_ranks = orig
