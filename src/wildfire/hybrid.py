"""Milestone 6: rain-preserving MBCn hybrid (design: docs/analysis/m6_hybrid_design.md, revised
after the design check of 2026-11-18 and confirmed by the owner on 2026-11-19).

In plain words
--------------
QDM keeps each climate model's day order (good for dry spells and clustering) but leaves its
too-weak heat / dry-air link. MBCn fixes the link but shuffles every variable, rain included,
within each month. The hybrid:
1. never touches rain (QDM's values and day order);
2. labels each day wet (rain >= 1 mm) or dry;
3. runs MBCn on tmax, tmin, VPD and wind separately for wet and dry days, fitted on a 3-month
   window around each calendar month (more data, less noise) and applied to that month only;
4. reassigns each variable's QDM values among that month's days in MBCn's rank order: within
   the wet or dry group (``pooled=False``), or across the whole month (``pooled=True``, which
   also corrects how much drier dry days are than wet days).
Groups with fewer than ``min_group`` days (in the fit or the target) are left as QDM.
"""
from __future__ import annotations

import numpy as np

from wildfire import mbcn

HYBRID_VARS = ["tmax", "tmin", "vpd", "wind"]
RATIO_VARS = {"vpd", "wind"}


def _window(months: np.ndarray, m: int) -> np.ndarray:
    return np.isin(months, [(m - 2) % 12 + 1, m, m % 12 + 1])


def apply_hybrid(obs: dict, hist: dict, blocks: list[dict], months: dict, n_iter: int = 20,
                 seed: int = 0, pooled: bool = False, wet_mm: float = 1.0, min_group: int = 30,
                 stats: dict | None = None, first_cell: int = 0) -> tuple[dict, list[dict]]:
    """Hybrid reordering of QDM-corrected series.

    ``obs``: gridMET {var: (days, cells)}; ``hist``: the model's QDM-corrected historical run;
    ``blocks``: QDM-corrected future blocks (may be empty); ``months``: {"obs", "hist",
    "blocks": [...]} calendar months (1-12). All dicts need ``pr`` plus ``HYBRID_VARS``.
    Returns (hist, blocks) with ``pr`` unchanged and each other variable holding the same
    values per cell, month and (unless pooled) wet/dry group as the input.
    ``first_cell``: position of these cells in the whole region. The random numbers depend on it,
    so a region done in pieces gives exactly the same result as in one go.
    """
    variables = HYBRID_VARS
    is_ratio = np.array([v in RATIO_VARS for v in variables])
    stk = lambda d: np.stack([d[v] for v in variables], axis=-1).astype("float64")  # noqa: E731
    O, H = stk(obs), stk(hist)
    Bs = [stk(b) for b in blocks]
    wet_o = obs["pr"] >= wet_mm
    wet_h = hist["pr"] >= wet_mm
    wet_b = [b["pr"] >= wet_mm for b in blocks]
    H_out, B_out = H.copy(), [b.copy() for b in Bs]
    n_cells = O.shape[1]
    st = {"groups_corrected": 0, "groups_skipped": 0}
    for m in range(1, 13):
        wo, wh = _window(months["obs"], m), _window(months["hist"], m)
        ch = months["hist"] == m
        cb = [mb == m for mb in months["blocks"]]
        for c in range(n_cells):
            rng = np.random.default_rng(seed + 1000 * m + first_cell + c)
            iter_vals = {}        # per target: list of (rows, iterated values in original units)
            for g in (True, False):
                fo = wo & (wet_o[:, c] == g) & np.isfinite(O[:, c]).all(1)
                fh = wh & (wet_h[:, c] == g) & np.isfinite(H[:, c]).all(1)
                th = ch & (wet_h[:, c] == g) & np.isfinite(H[:, c]).all(1)
                tb = [s & (w[:, c] == g) & np.isfinite(b[:, c]).all(1) for s, w, b in zip(cb, wet_b, Bs)]
                if min(fo.sum(), fh.sum(), th.sum(), *[t.sum() for t in tb]) < min_group:
                    st["groups_skipped"] += 1
                    continue
                st["groups_corrected"] += 1
                o = mbcn.jitter_zeros(O[fo, c][:, None, :], is_ratio, rng)
                h_all = mbcn.jitter_zeros(H[:, c][:, None, :], is_ratio, rng)
                h = h_all[fh]
                proj = [h_all[th]] + [mbcn.jitter_zeros(b[t, c][:, None, :], is_ratio, rng) for b, t in zip(Bs, tb)]
                _, it = mbcn.mbcn_ranks(o, h, proj, n_iter=n_iter, seed=seed + 7 * m + first_cell + c)
                # iterated values live in the observed group's standardised space; back to units
                mo, so = o.mean(0), o.std(0) + 1e-9
                vals = [p * so + mo for p in it]
                for key, rows, v in [("hist", th, vals[0])] + [(i, t, vv) for i, (t, vv) in enumerate(zip(tb, vals[1:]))]:
                    iter_vals.setdefault(key, []).append((rows, v[:, 0, :]))
            for key, parts in iter_vals.items():
                src = H if key == "hist" else Bs[key]
                dst = H_out if key == "hist" else B_out[key]
                if pooled and len(parts) == 2:
                    rows = parts[0][0] | parts[1][0]
                    order = np.flatnonzero(rows)
                    it = np.empty((len(order), len(variables)))
                    for r, v in parts:
                        it[np.searchsorted(order, np.flatnonzero(r))] = v
                    dst[order, c] = mbcn.shuffle(src[order, c][:, None, :], it[:, None, :])[:, 0, :]
                else:
                    for r, v in parts:
                        idx = np.flatnonzero(r)
                        dst[idx, c] = mbcn.shuffle(src[idx, c][:, None, :], v[:, None, :])[:, 0, :]
    if stats is not None:
        for k, v in st.items():
            stats[k] = stats.get(k, 0) + v
    un = lambda a, src: {**{v: a[..., j].astype("float32") for j, v in enumerate(variables)}, "pr": src["pr"]}  # noqa: E731
    return un(H_out, hist), [un(b, src) for b, src in zip(B_out, blocks)]


def impossible_days(d: dict) -> float:
    """Share of finite cell-days with tmin > tmax."""
    ok = np.isfinite(d["tmin"]) & np.isfinite(d["tmax"])
    return float((d["tmin"][ok] > d["tmax"][ok]).mean()) if ok.any() else float("nan")
