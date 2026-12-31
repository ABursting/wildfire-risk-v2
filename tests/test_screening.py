"""Milestone 13 screening: limits, verdict rules, hard filters. No climate data needed."""
import numpy as np
import pandas as pd
import pytest

from wildfire import hard_filters as hf
from wildfire import screening as sc
from wildfire.config import REPO_ROOT, load_config

CFG = load_config("california", "milestone13_screen")
S = CFG["screening"]
SIX = ["ACCESS-CM2", "MPI-ESM1-2-HR", "EC-Earth3", "FGOALS-g3", "MIROC6", "MRI-ESM2-0"]
REGIONS = ["california", "southeast"]


def published_six() -> pd.DataFrame:
    """The current six models' published statistics (Milestones 2, 5a, 5b, 6), as screening input."""
    pub = REPO_ROOT / "data/published"
    rows = []

    def add(region, model, method, version, stat, value):
        rows.append((region, model, method, version, stat, float(value)))
    for r in REGIONS:
        d = pd.read_csv(pub / r / "milestone2/dependence_check.csv")
        for x in d[d.version != "raw"].itertuples():
            m = "obs" if x.model == "gridMET" else "qdm"
            add(r, x.model, m, "", "interannual_sd_vpd", x.interannual_sd_season_vpd)
            if r == "california":
                add(r, x.model, m, "", "lag1_vpd", x.lag1_autocorr_vpd)
    a = pub / "california/milestone5a/milestone5a_v1"
    for x in pd.read_csv(a / "historical_check.csv").query("method != 'noise_floor'").itertuples():
        for stat in ("season_mean", "p90", "extreme_cells_mean"):
            add("california", x.climate_model, x.method, x.version, stat, getattr(x, stat))
    for x in pd.read_csv(a / "clustering_check.csv").query("method != 'mbcn'").itertuples():
        add("california", x.climate_model, x.method, x.version, "cluster_p99", x.count_p99)
    f = pd.read_csv(pub / "california/milestone5b/milestone5b_v1/realism.csv").query("method == 'qdm'")
    for (m, v), g in f.groupby(["climate_model", "version"]):
        add("california", m, "qdm", v, "strain_flags", g.flagged.sum())
    b = pub / "southeast/milestone6/milestone6_v1"
    for x in pd.read_csv(b / "hybrid_weather_stats.csv").itertuples():
        for t in ("season", "summer"):
            add("southeast", x.model, x.method, "", f"link_{t}", getattr(x, f"B_corr_tmax_vpd_{t}"))
            add("southeast", x.model, x.method, "", f"lag1_vpd_{t}", getattr(x, f"P1_lag1_vpd_{t}"))
            add("southeast", x.model, x.method, "", f"sd_vpd30_{t}", getattr(x, f"P2_sd_vpd30_{t}"))
    for x in pd.read_csv(b / "hybrid_risk_stats.csv").itertuples():
        add("southeast", x.model, x.method, x.version, "cluster_p99", x.count_p99)
        add("southeast", x.model, x.method, x.version, "season_mean", x.season_mean)
    f = pd.read_csv(b / "hybrid_realism.csv").query("method == 'hybrid'")
    for (m, v), g in f.groupby(["model", "version"]):
        add("southeast", m, "hybrid", v, "strain_flags", g.flagged.sum())
    misc = pd.read_csv(b / "hybrid_misc.csv")
    for x in misc.itertuples():
        add("southeast", x.model, "hybrid", "", "rain_identical", x.A_rain_identical)
        add("southeast", x.model, "hybrid", "", "impossible_days", x.impossible_days_hybrid)
        add("california", x.model, "qdm", "", "impossible_days", 0)          # not published
    for r in REGIONS:
        c = pd.read_csv(pub / r / "milestone5a/milestone5a_v1/cleaning_counts.csv").query("scenario == 'historical'")
        for x in c.to_dict("records"):
            add(r, x["model"], "files", "", "files", 120)
            add(r, x["model"], "files", "", "file_problems", 0)
            for v, share in sc.cleaned_shares(x).items():
                add(r, x["model"], "files", v, "cleaned_share", share)
    return pd.DataFrame(rows, columns=["region", "model", "method", "version", "stat", "value"])


@pytest.fixture(scope="module")
def six():
    return published_six()


def change(stats, region, model, method, version, stat, value):
    out = stats.copy()
    hit = ((out.region == region) & (out.model == model) & (out.method == method)
           & (out.version == version) & (out.stat == stat))
    assert hit.sum() == 1
    out.loc[hit, "value"] = value
    return out


def result(stats, model="MIROC6"):
    v = sc.verdicts(sc.evaluate(stats, S), S["overlapping_pairs"], REGIONS)
    return v.set_index("model").loc[model]


def test_the_six_models_in_use_pass_and_reproduce_the_documented_worst_values(six):
    checks = sc.evaluate(six, S)
    v = sc.verdicts(checks, S["overlapping_pairs"], REGIONS)
    assert sorted(v.model) == sorted(SIX) and (v.result == "Pass").all()
    # "Worst of current six" columns in docs/analysis/m13_model_selection.md
    worst = checks.assign(value=checks.value.abs()).groupby(["check", "version"]).value.max()
    for key, want in {("CA1", "tfree"): .052, ("CA1", "tcons"): .053, ("CA2", "tfree"): .088, ("CA2", "tcons"): .100,
                      ("CA3", "tfree"): .206, ("CA3", "tcons"): .220, ("CA4", "tfree"): .248, ("CA4", "tcons"): .289,
                      ("CA5", ""): .038, ("CA6", ""): .513, ("P1", ""): .106, ("P2", ""): .298, ("P1s", ""): .171,
                      ("P2s", ""): .494, ("E", "tfree"): .138, ("E", "tcons"): .152, ("SE6", ""): .596}.items():
        assert worst[key] == pytest.approx(want, abs=0.0011), key
    c = checks[checks.check == "C"].groupby("version").value.min()
    assert c["tfree"] == pytest.approx(-.116, abs=.001) and c["tcons"] == pytest.approx(-.065, abs=.001)
    b = checks[checks.check == "B"].value
    assert b.min() == pytest.approx(.73, abs=.01) and b.max() == pytest.approx(.86, abs=.01)


def test_limits_in_config_match_the_written_rules():
    ca, se = S["scored"]["california"], S["scored"]["southeast"]
    assert [ca[k].get("limit") for k in ca] == [[.11, .11], [.19, .19], [.28, .31], [.32, .38], .09, .72, None]
    assert [se[k].get("limit") for k in se] == [[-.17, -.10], .16, .40, None, .22, .59, [.18, .23], .80]


def test_verdict_rules(six):
    one = change(six, "california", "MIROC6", "qdm", "", "lag1_vpd", 0.95)              # CA5
    assert (result(one).result, result(one).missed) == ("Borderline", "CA5")
    both_versions = change(change(six, "california", "MIROC6", "qdm", "tfree", "season_mean", .01),
                           "california", "MIROC6", "qdm", "tcons", "season_mean", .01)
    assert result(both_versions).scored_checks_missed == 1                                # one check, two versions
    pair = change(change(six, "southeast", "MIROC6", "hybrid", "", "lag1_vpd_summer", .3),
                  "southeast", "MIROC6", "hybrid", "", "sd_vpd30_summer", .01)            # P1s + P2s
    assert result(pair).result == "Borderline" and result(pair).scored_checks_missed == 2
    two = change(one, "southeast", "MIROC6", "hybrid", "", "lag1_vpd_summer", .3)         # CA5 + P1s
    assert result(two).result == "Fail"
    assert result(two, "EC-Earth3").result == "Pass"


@pytest.mark.parametrize("region,method,version,stat,value", [
    ("southeast", "hybrid", "", "rain_identical", 0), ("southeast", "files", "", "files", 119),
    ("california", "files", "", "file_problems", 1), ("california", "files", "hurs", "cleaned_share", .002),
    ("southeast", "hybrid", "", "impossible_days", .002), ("southeast", "hybrid", "", "link_season", .4)])
def test_any_must_pass_check_fails_the_model(six, region, method, version, stat, value):
    r = result(change(six, region, "MIROC6", method, version, stat, value))
    assert r.result == "Fail" and region in r.must_pass_failed


def test_strain_flags_count_only_in_both_versions(six):
    one = change(six, "southeast", "MIROC6", "hybrid", "tfree", "strain_flags", 2)
    assert result(one).result == "Pass"
    assert result(change(one, "southeast", "MIROC6", "hybrid", "tcons", "strain_flags", 1)).missed == "D"


def test_no_verdict_from_missing_numbers_or_one_region(six):
    with pytest.raises(ValueError, match="no number"):
        sc.evaluate(change(six, "california", "MIROC6", "qdm", "", "lag1_vpd", np.nan), S)
    with pytest.raises(KeyError):
        sc.evaluate(six[~((six.model == "MIROC6") & (six.stat == "interannual_sd_vpd"))], S)
    with pytest.raises(ValueError, match="both regions"):
        sc.verdicts(sc.evaluate(six[six.region == "california"], S), S["overlapping_pairs"], REGIONS)


# ---------------------------------------------------------------------------- hard filters
def listing(drop=(), member="r1i1p1f1"):
    return [f"NEX-GDDP-CMIP6/M/{s}/{member}/{v}/{v}_day_M_{s}_{member}_gn_{y}{ver}.nc"
            for s, ys in (("historical", (2013, 2014)), ("ssp245", (2015, 2016))) for v in ("pr", "hurs")
            for y in ys for ver in ("", "_v2.0") if (s, v, y) not in drop]


NEED = {"historical": (2013, 2014), "ssp245": (2015, 2016)}


def test_listing_finds_missing_years_and_keeps_members_apart():
    ok = hf.complete_sets(hf.parse_listing(listing()), NEED, ["pr", "hurs"])
    assert ok.to_dict("records") == [{"member": "r1i1p1f1", "grid": "gn", "files_needed": 8, "files_missing": 0,
                                      "versions_used": "v2.0"}]
    gap = hf.complete_sets(hf.parse_listing(listing(drop=[("ssp245", "pr", 2016)])), NEED, ["pr", "hurs"])
    assert gap.files_missing.tolist() == [1]
    # history from one member and the future from another is not a complete set
    mixed = [k for k in listing() if "historical" in k] + [k for k in listing(member="r2i1p1f1") if "ssp245" in k]
    assert (hf.complete_sets(hf.parse_listing(mixed), NEED, ["pr", "hurs"]).files_missing == 4).all()


def test_hard_filters_reject_for_the_stated_reason():
    h = CFG["hard_filters"]
    sets = pd.DataFrame([{"member": "r1i1p1f1", "grid": "gn", "files_needed": 8, "files_missing": 0, "versions_used": "v2.0"}])
    gwl = pd.DataFrame([{"model": "X", "ensemble": "r1i1p1f1", "exp": "ssp585", "warming_level": 2.0,
                         "start_year": 2030, "end_year": 2049}])
    judge = lambda tcr=2.0, atm="new", name="X", g=gwl, s=sets: hf.judge(  # noqa: E731
        {"name": name, "tcr": tcr, "atmosphere": atm}, s, g, h, h["current_atmospheres"])["failed"]
    assert judge() == ""
    assert judge(tcr=2.71) == "F4_tcr" and judge(tcr=1.1) == "F4_tcr"
    assert judge(atm="GA7.1") == "F3_new_atmosphere"
    assert judge(g=gwl.assign(ensemble="r9i1p1f1")) == "F5_warming_years"
    assert judge(s=sets.assign(files_missing=1)).startswith("F1_files")


def test_header_reply_is_parsed():
    das = ('Attributes {\n    pr {\n        String units "kg m-2 s-1";\n    }\n    time {\n'
           '        String calendar "360_day";\n        String units "days since 1850-01-01";\n    }\n'
           '    NC_GLOBAL {\n        String variant_label "r1i1p1f2";\n        String cmip6_source_id "UKESM1-0-LL";\n    }\n}\n')
    assert hf.parse_das(das, "pr") == {"calendar": "360_day", "units": "kg m-2 s-1",
                                       "header_model": "UKESM1-0-LL", "header_member": "r1i1p1f2"}


# ---------------------------------------------------------------------------- file audit
def test_file_audit_reports_gaps_units_and_calendar(tmp_path):
    import xarray as xr

    from wildfire import download as dl
    folder = tmp_path / "nex_gddp/M/historical/tasmax"
    folder.mkdir(parents=True)

    def write(year, drop_day=None, units="K"):
        t = xr.date_range(f"{year}-01-01", f"{year}-12-31", freq="D", calendar="noleap", use_cftime=True)
        if drop_day is not None:
            t = t.delete(drop_day)
        ds = xr.Dataset({"tasmax": (("time", "lat", "lon"), np.full((len(t), 2, 2), 290.0, "float32"), {"units": units})},
                        coords={"time": t, "lat": [0.0, 1.0], "lon": [0.0, 1.0]})
        p = folder / f"tasmax_day_M_historical_r1i1p1f1_gn_{year}_v2.0.nc"
        p.unlink(missing_ok=True)
        ds.to_netcdf(p)
        dl.write_sidecar(p)
    cfg = {"climate": {"years": {"historical": [2000, 2001]}, "variables": ["tasmax"]}, "paths": {"raw": tmp_path}}
    write(2000), write(2001)
    good = sc.audit_files(cfg, "M").iloc[0]
    assert good.problems == "" and good.files == 2 and good.days == 730 and good.calendar == "noleap"
    write(2001, drop_day=50, units="degC")
    bad = sc.audit_files(cfg, "M").iloc[0].problems
    assert "2001: missing or repeated days" in bad and "units" in bad
    (folder / "tasmax_day_M_historical_r1i1p1f1_gn_2001_v2.0.nc").unlink()
    assert "1 files" in sc.audit_files(cfg, "M").iloc[0].problems


def test_group_checks_reproduce_milestone_6(six):
    """Milestone 6's median checks, run on its own six models, give its published numbers."""
    pub = pd.read_csv(REPO_ROOT / "data/published/southeast/milestone6/milestone6_v1/hybrid_checks.csv").set_index("check")
    got = sc.group_checks(six).set_index("check")
    assert set(got.index) == set(pub.index) - {"A", "B"}
    for c in got.index:
        assert got.loc[c, "value"] == pytest.approx(float(pub.loc[c, "value"]), rel=1e-9)
        assert got.loc[c, "within"]
    assert got.loc["E", "limit"] == pytest.approx(0.164, abs=5e-4)
    worse = change(six, "southeast", "MIROC6", "hybrid", "tfree", "strain_flags", 1)
    worse = change(worse, "southeast", "MIROC6", "hybrid", "tcons", "strain_flags", 1)
    worse = change(worse, "southeast", "ACCESS-CM2", "hybrid", "tcons", "strain_flags", 1)
    assert not sc.group_checks(worse).set_index("check").loc["D", "within"]


def test_corrections_do_not_depend_on_pieces_or_processes():
    """The Southeast hybrid done in one go equals the same cells done in pieces by two processes."""
    from wildfire import hybrid as hy
    from wildfire import projections as pj
    rng = np.random.default_rng(1)
    n, cells = 4000, 5
    mo = {"obs": np.resize(np.repeat(np.arange(1, 13), 30), n), "blocks": []}
    mo["hist"] = mo["obs"]
    make = lambda: {v: rng.gamma(2.0, 1.0, (n, cells)).astype("float32") for v in pj.VARS}  # noqa: E731
    obs, hist = make(), make()
    run = lambda c: hy.apply_hybrid({v: obs[v][:, c] for v in obs}, {v: hist[v][:, c] for v in hist}, [], mo,  # noqa: E731
                                    n_iter=3, seed=7, pooled=True, min_group=5, first_cell=int(c[0]))
    whole, _ = run(np.arange(cells))
    parts, counts = sc.in_pieces(lambda c: (run(c)[0], {"pieces": 1}), np.array_split(np.arange(cells), 3), hist, 2)
    assert counts == {"pieces": 3}
    assert any(not np.array_equal(whole[v], hist[v]) for v in pj.VARS)      # it did reorder something
    for v in pj.VARS:
        np.testing.assert_array_equal(whole[v], parts[v])


def test_published_verdict_follows_from_the_published_statistics():
    """The committed pass/fail table is what the rules give for the committed numbers."""
    cfg = load_config("california", "milestone13_screen")
    names = [m["name"] for m in cfg["climate"]["models"]]
    pub = REPO_ROOT / "data/published"
    stats = pd.concat([sc.read_stats(pub / r / "milestone13/screen_v1", names) for r in REGIONS])
    got = sc.verdicts(sc.evaluate(stats, cfg["screening"]), cfg["screening"]["overlapping_pairs"], REGIONS)
    want = pd.read_csv(pub / "milestone13/screen_v1/verdict.csv", keep_default_na=False)
    assert dict(zip(got["model"], got["result"])) == dict(zip(want["model"], want["result"]))
