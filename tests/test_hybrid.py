import numpy as np

from wildfire import hybrid as hy


def _synthetic(rho_model, rho_obs, n_years=12, cells=3, seed=0, dry_contrast_model=1.0):
    rng = np.random.default_rng(seed)
    n = n_years * 360
    months = np.tile(np.repeat(np.arange(1, 13), 30), n_years)

    def series(rho, contrast):
        pr = np.where(rng.random((n, cells)) < 0.3, rng.gamma(2, 5, (n, cells)), 0.0)
        z1 = rng.normal(size=(n, cells))
        z2 = rho * z1 + np.sqrt(1 - rho ** 2) * rng.normal(size=(n, cells))
        dry = pr < 1
        tmax = 25 + 5 * z1 + 2 * contrast * dry
        vpd = np.exp(0.3 * z2) + 0.5 * contrast * dry
        return {"pr": pr.astype("float32"), "tmax": tmax.astype("float32"), "tmin": (tmax - 10).astype("float32"),
                "vpd": vpd.astype("float32"), "wind": (3 + rng.random((n, cells))).astype("float32")}
    return series(rho_obs, 1.0), series(rho_model, dry_contrast_model), months


def _corr(d, mask):
    from scipy.stats import spearmanr
    return np.median([spearmanr(d["tmax"][mask[:, c], c], d["vpd"][mask[:, c], c])[0] for c in range(d["pr"].shape[1])])


def test_rain_unchanged_and_values_kept_within_groups():
    obs, hist, months = _synthetic(0.2, 0.8)
    h, _ = hy.apply_hybrid(obs, hist, [], {"obs": months, "hist": months, "blocks": []}, n_iter=5)
    assert np.array_equal(h["pr"], hist["pr"])
    wet = hist["pr"] >= 1
    for v in hy.HYBRID_VARS:
        for m in (1, 7):
            for g in (True, False):
                sel = (months == m)[:, None] & (wet == g)
                for c in range(3):
                    a, b = np.sort(h[v][sel[:, c], c]), np.sort(hist[v][sel[:, c], c])
                    assert np.allclose(a, b)


def test_link_moves_toward_observed_on_dry_days():
    obs, hist, months = _synthetic(0.2, 0.8)
    h, _ = hy.apply_hybrid(obs, hist, [], {"obs": months, "hist": months, "blocks": []}, n_iter=10)
    dry = hist["pr"] < 1
    assert _corr(h, dry) > _corr(hist, dry) + 0.3


def test_small_groups_left_as_qdm_and_counted():
    obs, hist, months = _synthetic(0.2, 0.8, n_years=1)
    st = {}
    h, _ = hy.apply_hybrid(obs, hist, [], {"obs": months, "hist": months, "blocks": []}, n_iter=3, min_group=10_000, stats=st)
    assert st["groups_corrected"] == 0 and st["groups_skipped"] > 0
    for v in hy.HYBRID_VARS:
        assert np.allclose(h[v], hist[v])


def test_pooled_corrects_dry_wet_contrast_rain_still_kept():
    obs, hist, months = _synthetic(0.2, 0.8, dry_contrast_model=0.0)
    mo = {"obs": months, "hist": months, "blocks": []}
    within, _ = hy.apply_hybrid(obs, hist, [], mo, n_iter=5)
    pooled, _ = hy.apply_hybrid(obs, hist, [], mo, n_iter=5, pooled=True)
    dry = hist["pr"] < 1
    contrast = lambda d: np.mean(d["vpd"][dry]) - np.mean(d["vpd"][~dry])  # noqa: E731
    obs_c = np.mean(obs["vpd"][obs["pr"] < 1]) - np.mean(obs["vpd"][obs["pr"] >= 1])
    assert abs(contrast(pooled) - obs_c) < abs(contrast(within) - obs_c)
    assert np.array_equal(pooled["pr"], hist["pr"])


def test_blocks_are_corrected_and_keep_rain():
    obs, hist, months = _synthetic(0.2, 0.8)
    _, fut, _ = _synthetic(0.2, 0.8, seed=5)
    h, bs = hy.apply_hybrid(obs, hist, [fut], {"obs": months, "hist": months, "blocks": [months]}, n_iter=5)
    assert np.array_equal(bs[0]["pr"], fut["pr"])
    dry = fut["pr"] < 1
    assert _corr(bs[0], dry) > _corr(fut, dry) + 0.3


def test_impossible_days():
    assert hy.impossible_days({"tmin": np.array([1.0, 5.0]), "tmax": np.array([2.0, 4.0])}) == 0.5


def test_projection_wrapper_keeps_rain_and_values_outside_blocks():
    import pandas as pd
    from wildfire import projections as pj
    rng = np.random.default_rng(1)

    def make(t):
        n = len(t)
        pr = np.where(rng.random((n, 2)) < 0.3, rng.gamma(2, 5, (n, 2)), 0.0)
        tmax = 25 + 5 * rng.normal(size=(n, 2))
        return {"pr": pr, "tmax": tmax, "tmin": tmax - 10, "vpd": np.exp(0.3 * rng.normal(size=(n, 2))),
                "wind": 3 + rng.random((n, 2))}
    obs_t = pd.date_range("1995-01-01", "2004-12-31")
    fut_t = pd.date_range("2015-01-01", "2034-12-31")
    obs, hist, fut = make(obs_t), make(obs_t), make(fut_t)
    config = {"projections": {"mbcn": {"n_iter": 3, "future_blocks": [[2015, 2024]]},
                              "hybrid": {"pooled": True, "wet_mm": 1.0, "min_group": 30}},
              "model": {"random_state": 0}}
    st = {}
    h, (f,) = pj.apply_hybrid(config, obs_t, obs, obs_t, hist, [fut_t], [fut], st)
    assert st["groups_corrected"] > 0
    assert np.array_equal(h["pr"], hist["pr"]) and np.array_equal(f["pr"], fut["pr"])
    after = fut_t.year > 2024
    assert np.array_equal(f["tmax"][after], fut["tmax"][after])        # outside the block: untouched
    inb = (fut_t.year <= 2024) & (fut_t.month == 7)
    assert np.allclose(np.sort(f["vpd"][inb], 0), np.sort(fut["vpd"][inb], 0))   # same values, reordered
    assert not np.array_equal(f["vpd"][inb], fut["vpd"][inb])
    # the same cells shared between processors give exactly the same series
    config["projections"]["workers"] = 2
    st2 = {}
    h2, (f2,) = pj.apply_hybrid(config, obs_t, obs, obs_t, hist, [fut_t], [fut], st2)
    assert st2 == st
    for v in h:
        np.testing.assert_array_equal(h2[v], h[v])
        np.testing.assert_array_equal(f2[v], f[v])
