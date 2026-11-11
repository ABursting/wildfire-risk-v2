"""Toy check of the section 6.3 flag rule (reviewer, 2026-11-10). Synthetic numbers only.

Rule under test: flag a climate model if its 1992-2014 value of a statistic falls outside the
hindcast's (H's) 90 % year-block bootstrap interval. Here the model is PERFECT: its yearly values
come from exactly the same distribution as H's. How often is it flagged anyway?
- 23 years; yearly values with a skewed (gamma) distribution, like counts of high days;
- 4 statistics per model ((b) two shares, (d) core length and longest run), correlated rho.
"""
import numpy as np

rng = np.random.default_rng(0)
n_years, n_sims, n_boot = 23, 2000, 1000
for rho in (0.0, 0.5, 0.8):
    cov = np.full((4, 4), rho) + np.eye(4) * (1 - rho)
    flags_any, flags_one = 0, 0
    for _ in range(n_sims):
        z = rng.multivariate_normal(np.zeros(4), cov, size=(2, n_years))      # H and model
        y = np.exp(0.6 * z)                                                    # skewed yearly values
        h, m = y[0], y[1]
        idx = rng.integers(0, n_years, size=(n_boot, n_years))
        boot = h[idx].mean(axis=1)                                             # (n_boot, 4)
        lo, hi = np.quantile(boot, [0.05, 0.95], axis=0)
        out = (m.mean(axis=0) < lo) | (m.mean(axis=0) > hi)
        flags_one += out[0]
        flags_any += out.any()
    print(f"rho={rho}: a perfect model is flagged on one statistic {flags_one/n_sims:.0%} "
          f"of the time, on at least one of four {flags_any/n_sims:.0%}")
