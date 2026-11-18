"""Why does the hybrid loosen VPD persistence and spatial coherence? Test: if it is per-cell
sampling noise in MBCn's iterations, the loss shrinks as the sample per group grows.
Model and obs share the SAME link here (rho 0.8 both), so a perfect correction would change
nothing; any loss is pure method noise. Run from the repo root."""
import sys
import numpy as np
sys.path.insert(0, "docs/audits/2026-11-18_m6-hybrid-design/scripts")
import toy_hybrid as T  # noqa: E402

for years in (12, 24, 96):
    T.Y, T.N = years, years * T.D
    res = {"qdm": [], "hybrid": []}
    for seed in (1, 2):
        rng = np.random.default_rng(seed)
        obs = T.world(rng, rho=0.8, contrast=0.8)
        mod = T.world(rng, rho=0.8, contrast=0.8)
        q = T.qdm_hist(mod, obs, rng)
        h1, _ = T.hybrid(obs, q, seed=seed)
        for k, w in (("qdm", q), ("hybrid", h1)):
            m = T.metrics(w)
            res[k].append((m["lag1_vpd"], m["coh_d1"], m["coh_d5"], m["rho_tv"]))
    q, h = np.mean(res["qdm"], 0), np.mean(res["hybrid"], 0)
    print(f"years={years:3d} (dry group ~{int(0.7*years*30)} days, wet ~{int(0.3*years*30)}): "
          f"lag1 {q[0]:.3f}->{h[0]:.3f}  coh_d1 {q[1]:.3f}->{h[1]:.3f}  "
          f"coh_d5 {q[2]:.3f}->{h[2]:.3f}  rho_tv {q[3]:.3f}->{h[3]:.3f}")
