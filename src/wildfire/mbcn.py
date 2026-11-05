"""Milestone 5a: multivariate bias correction, MBCn (Cannon 2018, *Climate Dynamics* 50:31-49).

Why this step exists
--------------------
Quantile delta mapping (QDM, ``bias.py``) corrects each weather variable on its own. It gets
each variable's *distribution* right but leaves the climate model's *joint* behaviour alone:
which days are hot AND dry AND windy together. In the Southeast the climate models link heat
and dry air at 0.13-0.37 against 0.73 observed (Milestone 2 ``dependence_check.csv``), and the
fire model reacts to such combinations. Owner decision I (2026-11-04): apply MBCn to the
Southeast and compare it with QDM.

What MBCn does, in plain words
------------------------------
1. Start from the QDM-corrected values (so every variable already has the right distribution).
2. Repeat ~20 times: spin the cloud of (tmax, tmin, rain, VPD, wind) points to a random new
   angle (a random rotation of the standardized variables), quantile-map each spun axis onto the
   observed cloud spun the same way, and spin back. Matching the distributions along many random
   directions makes the whole multivariate cloud, correlations included, match observations.
3. Final step ("shuffle"): for each variable, hand the *QDM values* out again, in the order the
   iterated values rank the days. So each variable's values are exactly QDM's; only which day
   gets which value changes. QDM and MBCn therefore differ only in how variables co-vary.

Implementation notes
--------------------
- Applied separately per grid cell and calendar month, like QDM, on blocks of years: the
  historical run 1991-2014 (the calibration set) and 30-year blocks of each future run.
- Vectorised across cells: one random rotation per iteration is shared by every cell (allowed;
  the rotations only need to be random, not different per cell).
- The rotated-space step is additive QDM (Cannon 2018 eq. 4-6), as in Cannon's ``MBC`` R package.
- Days with any missing variable are left untouched (QDM values) and excluded.
"""

from __future__ import annotations

import numpy as np


def _order_ranks(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(argsort, 0-based ranks) along axis 0. One sort gives both."""
    order = np.argsort(x, axis=0)
    r = np.empty_like(order)
    np.put_along_axis(r, order, np.broadcast_to(np.arange(x.shape[0])[:, None], x.shape), axis=0)
    return order, r


def ranks(x: np.ndarray) -> np.ndarray:
    """0-based rank of each value along axis 0 (exact ties, rare here, in arbitrary order)."""
    return _order_ranks(x)[1]


def quantile_at(sorted_x: np.ndarray, tau: np.ndarray) -> np.ndarray:
    """Empirical quantile (linear interpolation between order statistics) of each column of
    ``sorted_x`` (n, M) at plotting positions ``tau`` (k, M) in (0, 1)."""
    n = sorted_x.shape[0]
    pos = np.clip(tau * n - 0.5, 0, n - 1)
    lo = np.floor(pos).astype(np.int64)
    hi = np.minimum(lo + 1, n - 1)
    frac = pos - lo
    a = np.take_along_axis(sorted_x, lo, axis=0)
    b = np.take_along_axis(sorted_x, hi, axis=0)
    return a + frac * (b - a)


def qdm_additive(obs: np.ndarray, hist: np.ndarray, proj: list[np.ndarray]) -> tuple[np.ndarray, list]:
    """Additive QDM column by column (vectorised). Returns (hist mapped, [proj mapped]).

    hist -> obs quantile at its own rank (plain quantile mapping);
    proj -> obs quantile at its rank within proj, plus (proj - hist quantile at that rank).
    """
    o_s = np.sort(obs, axis=0)
    h_order, h_rank = _order_ranks(hist)
    h_s = np.take_along_axis(hist, h_order, axis=0)
    tau_h = (h_rank + 0.5) / hist.shape[0]
    h_new = quantile_at(o_s, tau_h)
    out = []
    for p in proj:
        tau_p = (ranks(p) + 0.5) / p.shape[0]
        out.append(quantile_at(o_s, tau_p) + (p - quantile_at(h_s, tau_p)))
    return h_new, out


def random_rotation(k: int, rng: np.random.Generator) -> np.ndarray:
    """A uniformly random k x k orthogonal matrix (QR of a Gaussian matrix, sign-fixed)."""
    q, r = np.linalg.qr(rng.standard_normal((k, k)))
    return q * np.sign(np.diag(r))


def mbcn_ranks(obs: np.ndarray, hist: np.ndarray, proj: list[np.ndarray], n_iter: int = 20,
               seed: int = 0) -> tuple[np.ndarray, list]:
    """Iterate MBCn on (n, cells, K) arrays that already hold QDM-corrected values.

    Returns the *iterated* hist and proj arrays; only their ranks along axis 0 are used
    (``shuffle``). All inputs must be finite (callers drop incomplete days).
    """
    rng = np.random.default_rng(seed)
    k = obs.shape[2]
    # standardise with obs (for obs) and with the model's historical run (for hist and proj),
    # as in Cannon's MBCn
    obs, hist = obs.astype("float64"), hist.astype("float64")
    mo, so = obs.mean(0), obs.std(0) + 1e-9
    mh, sh = hist.mean(0), hist.std(0) + 1e-9
    o = ((obs - mo) / so).astype("float32")
    h = ((hist - mh) / sh).astype("float32")
    ps = [((p - mh) / sh).astype("float32") for p in proj]
    n_cells = obs.shape[1]
    for _ in range(n_iter):
        rot = random_rotation(k, rng).astype("float32")
        o_r = (o @ rot).reshape(o.shape[0], n_cells * k)
        h_r = (h @ rot).reshape(h.shape[0], n_cells * k)
        p_r = [(p @ rot).reshape(p.shape[0], n_cells * k) for p in ps]
        h_r, p_r = qdm_additive(o_r, h_r, p_r)
        h = h_r.reshape(h.shape) @ rot.T
        ps = [pr.reshape(p.shape) @ rot.T for pr, p in zip(p_r, ps)]
    return h, ps


def shuffle(qdm_values: np.ndarray, iterated: np.ndarray) -> np.ndarray:
    """Give each column the QDM values (sorted) in the rank order of the iterated values."""
    flat_q = qdm_values.reshape(qdm_values.shape[0], -1)
    flat_i = iterated.reshape(iterated.shape[0], -1)
    out = np.take_along_axis(np.sort(flat_q, axis=0), ranks(flat_i), axis=0)
    return out.reshape(qdm_values.shape)


def jitter_zeros(x: np.ndarray, var_is_ratio: np.ndarray, rng: np.random.Generator,
                 tiny: float = 1e-3) -> np.ndarray:
    """Break ties among zeros (dry days) of ratio variables with tiny noise before iterating,
    so their ranks aren't decided by position alone. Values are only used for ranking."""
    x = x.copy()
    for j in np.flatnonzero(var_is_ratio):
        v = x[..., j]
        low = v < tiny
        v[low] = rng.uniform(0, tiny, size=int(low.sum()))
        x[..., j] = v
    return x


def apply_mbcn(obs: dict, hist: dict, blocks: list[dict], months: dict, variables: list[str],
               ratio_vars: set, n_iter: int = 20, seed: int = 0, stats: dict | None = None
               ) -> tuple[dict, list[dict]]:
    """Reorder QDM-corrected series with MBCn.

    ``obs``, ``hist``: {var: (days, cells) array} for gridMET and the model's QDM-corrected
    historical run; ``blocks``: list of {var: (days, cells)} QDM-corrected future blocks;
    ``months``: {"obs": (days,), "hist": (days,), "blocks": [(days,), ...]} calendar months.
    Returns (hist reordered, [blocks reordered]) with identical values per cell, month, block
    and variable as the QDM input, only reassigned among days. If ``stats`` is given, it
    receives the number of cell-months corrected and skipped (incomplete data).
    """
    stack = lambda d: np.stack([d[v] for v in variables], axis=-1).astype("float32")  # noqa: E731
    O, H = stack(obs), stack(hist)
    Bs = [stack(b) for b in blocks]
    is_ratio = np.array([v in ratio_vars for v in variables])
    H_out, B_out = H.copy(), [b.copy() for b in Bs]

    def one_month(m):
        """MBCn for one calendar month; returns the reordered values (or None)."""
        rng = np.random.default_rng(seed + 100 + m)
        so = months["obs"] == m
        sh = months["hist"] == m
        sb = [mb == m for mb in months["blocks"]]
        o, h = O[so], H[sh]
        bs = [b[s] for b, s in zip(Bs, sb)]
        # cells where every day of this month is complete in every array; others stay QDM
        ok = np.isfinite(o).all((0, 2)) & np.isfinite(h).all((0, 2))
        for b in bs:
            ok &= np.isfinite(b).all((0, 2))
        if not ok.any():
            return m, sh, sb, ok, None, None
        o_c, h_c = o[:, ok], h[:, ok]
        b_c = [b[:, ok] for b in bs]
        h_it, b_it = mbcn_ranks(jitter_zeros(o_c, is_ratio, rng), jitter_zeros(h_c, is_ratio, rng),
                                [jitter_zeros(b, is_ratio, rng) for b in b_c], n_iter=n_iter,
                                seed=seed + m)
        h_new = h.copy()
        h_new[:, ok] = shuffle(h_c, h_it)
        b_new = []
        for b, b0, bi in zip(bs, b_c, b_it):
            x = b.copy()
            x[:, ok] = shuffle(b0, bi)
            b_new.append(x)
        return m, sh, sb, ok, h_new, b_new

    # Calendar months are independent; numpy's sorts release the GIL, so threads run in parallel.
    from concurrent.futures import ThreadPoolExecutor
    import os
    # Two threads: each month's iteration holds ~1 GB of temporaries for ~670 cells.
    with ThreadPoolExecutor(max_workers=min(2, os.cpu_count() or 1)) as pool:
        results = list(pool.map(one_month, range(1, 13)))
    for m, sh, sb, ok, h_new, b_new in results:
        if stats is not None:
            stats["cell_months_mbcn"] = stats.get("cell_months_mbcn", 0) + int(ok.sum())
            stats["cell_months_skipped"] = stats.get("cell_months_skipped", 0) + int((~ok).sum())
        if h_new is None:
            continue
        H_out[sh] = h_new
        for i, x in enumerate(b_new):
            B_out[i][sb[i]] = x
    unstack = lambda a: {v: a[..., j].astype("float32") for j, v in enumerate(variables)}  # noqa: E731
    return unstack(H_out), [unstack(b) for b in B_out]
