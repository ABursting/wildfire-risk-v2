"""Run names, overwrite guards and the old-versus-new comparison (Milestone 13 design check)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from wildfire import download as dl
from wildfire import ensemble as en
from wildfire import runs
from wildfire.config import REPO_ROOT, load_config

SIX = ["ACCESS-CM2", "MPI-ESM1-2-HR", "EC-Earth3", "FGOALS-g3", "MIROC6", "MRI-ESM2-0"]


def script(name):
    spec = importlib.util.spec_from_file_location(f"script_{name}", REPO_ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("region", ["california", "southeast"])
def test_default_config_still_describes_the_published_six_model_run(region):
    c = load_config(region)
    assert [m["name"] for m in c["climate"]["models"]] == SIX
    assert c["runs"]["ensemble_reads_risk"] == ["milestone5a_v1"]
    assert (REPO_ROOT / "data/published" / region / c["ensemble"]["group"] / c["ensemble"]["run"]).is_dir()


@pytest.mark.parametrize("region", ["california", "southeast"])
def test_milestone13_profile_never_writes_to_published_folders(region):
    c = load_config(region, "milestone13")
    pub = REPO_ROOT / "data/published" / region
    old = {p.name for g in ("milestone5a", "milestone5b", "milestone6") for p in (pub / g).iterdir()}
    writes = {c["runs"]["risk"]["name"], c["runs"]["strain"]["name"], c["ensemble"]["run"]}
    assert len(writes) == 3 and not writes & old
    assert c["climate"]["s3_fallback"] is False
    assert c["periods"]["summary_baseline"] == load_config(region)["periods"]["summary_baseline"]


def test_profile_region_section_and_unknown_profile():
    assert load_config("southeast", "milestone13")["projections"]["bias_methods"] == ["qdm", "mbcn", "hybrid"]
    assert load_config("california", "milestone13")["projections"]["bias_methods"] == ["qdm", "mbcn"]
    with pytest.raises(ValueError, match="Unknown profile"):
        load_config("california", "nope")


def test_added_models_must_be_chosen_and_new():
    empty = {"profile": "p", "climate": {"models": [{"name": "A"}], "added_models": []}}
    with pytest.raises(ValueError, match="empty"):
        runs.apply_added_models(empty)
    with pytest.raises(ValueError, match="repeats"):
        runs.apply_added_models({"climate": {"models": [{"name": "A"}], "added_models": [{"name": "A"}]}})
    c = runs.apply_added_models({"climate": {"models": [{"name": "A"}], "added_models": [{"name": "B"}]}})
    assert [m["name"] for m in c["climate"]["models"]] == ["A", "B"] and runs.models_to_run(c) == ["B"]
    plain = {"climate": {"models": [{"name": "A"}]}}
    assert runs.models_to_run(runs.apply_added_models(plain)) == ["A"]


def test_refuse_overwrite_and_resume(tmp_path):
    runs.refuse_overwrite(tmp_path, ["a.csv"])
    (tmp_path / "a.csv").write_text("x")
    with pytest.raises(FileExistsError):
        runs.refuse_overwrite(tmp_path, ["b.csv", "a.csv"])
    with pytest.raises(FileNotFoundError):
        runs.check_resume(tmp_path, ["A"])
    (tmp_path / "A.joblib").write_text("x")
    runs.check_resume(tmp_path, ["A", "B"])
    with pytest.raises(ValueError, match="missing"):
        runs.check_resume(tmp_path, ["B"])


@pytest.mark.parametrize("name, args", [
    ("ensemble", ["--region", "california"]),
    ("ensemble", ["--region", "southeast"]),
    ("strain_index", ["--region", "california", "--steps", "summarize"]),
    ("strain_index", ["--region", "southeast", "--steps", "project"]),
])
def test_scripts_refuse_to_replace_published_tables(name, args):
    with pytest.raises(FileExistsError):
        script(name).main(args)


def test_projection_script_refuses_published_run_and_retraining(tmp_path, monkeypatch):
    mod = script("projections")
    real = load_config

    def cfg(region, profile=None):
        c = real(region, profile)
        c["paths"]["models"] = tmp_path / "models"
        c["paths"]["processed"] = tmp_path / "processed"
        if profile:
            c["climate"]["added_models"] = [{"name": "X", "member": "r1", "grid": "gn"}]
        return c
    monkeypatch.setattr(mod, "load_config", cfg)
    monkeypatch.setattr(mod.pj, "train_projection_models", lambda c: pytest.fail("must stop before training"))
    monkeypatch.setattr(mod.joblib, "load", lambda p: None)
    with pytest.raises(FileExistsError):                      # published name, model file missing
        mod.main(["--region", "california", "--steps", "train"])
    (tmp_path / "models" / "milestone5a_v1.joblib").write_text("x")
    for extra in ([], ["--methods", "mbcn"]):
        with pytest.raises(FileExistsError):
            mod.main(["--region", "california", "--steps", "project", *extra])
    with pytest.raises(SystemExit, match="never trains"):
        mod.main(["--region", "california", "--steps", "train", "--profile", "milestone13"])


def test_manifest_keeps_rows_for_files_not_on_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "REPO_ROOT", tmp_path)
    raw = tmp_path / "raw"
    raw.mkdir()
    c = {"paths": {"raw": raw}, "region": {"name": "r"}, "storage": {"manifest_dir": "m"}}
    (tmp_path / "m").mkdir()
    pd.DataFrame({"file": ["old.nc", "a.nc"], "bytes": [1, 2], "path": ["old.nc", "a.nc"]}).to_csv(tmp_path / "m/r.csv", index=False)
    dl.build_manifest(c)                                      # nothing on disk: unchanged
    assert len(pd.read_csv(tmp_path / "m/r.csv")) == 2
    (raw / "a.nc.json").write_text(json.dumps({"file": "a.nc", "bytes": 5}))
    (raw / "b.nc.json").write_text(json.dumps({"file": "b.nc", "bytes": 7}))
    got = pd.read_csv(dl.build_manifest(c)).set_index("path").bytes.to_dict()
    assert got == {"old.nc": 1, "a.nc": 5, "b.nc": 7}


def test_whole_globe_fallback_can_be_turned_off(tmp_path, monkeypatch):
    urls = []

    def fail(url, *a, **k):
        urls.append(url)
        raise OSError("server down")
    monkeypatch.setattr(dl, "http_get", fail)
    c = load_config("california", "milestone13_screen")
    c["paths"]["raw"] = tmp_path / "raw" / "california"
    c["paths"]["raw"].mkdir(parents=True)
    with pytest.raises(RuntimeError, match="fallback is off"):
        dl.fetch_nex_year(c, c["climate"]["models"][0], "historical", "pr", 2000, "2.0", dl.Budget(1, tmp_path / "l.json"))
    assert len(urls) == 1


# ------------------------------------------------------------------ old six vs new N
def votes(old, new):
    names = [f"old{i}" for i in range(len(old))] + [f"new{i}" for i in range(len(new))]
    return pd.DataFrame({"window": "w", "window_scenario": "both", "climate_model": names, "vote": [*old, *new]})


OLD = [f"old{i}" for i in range(6)]


@pytest.mark.parametrize("k", [3, 4])
def test_comparison_can_detect_a_real_shift(k):
    """The rule this replaced compared medians and could never fire at N = 9 or 10."""
    r = en.subset_comparison(votes(np.linspace(1.1, 1.2, 6), np.linspace(0.5, 0.6, k)), [], OLD, log=True).iloc[0]
    assert r.distinguishable is True or r.distinguishable == True  # noqa: E712
    assert r.new_outside_old_range == k and r.median_all < r.median_old


def test_comparison_same_models_not_distinguishable_and_undefined_cases():
    r = en.subset_comparison(votes([1.0, 1.1, 1.2, 1.3, 1.4, 1.5], [1.05, 1.15, 1.35, 1.45]), [], OLD, log=True).iloc[0]
    assert not r.distinguishable and r.subset_low < r.mean_old < r.subset_high
    assert en.subset_comparison(votes([1.0, 1.1, 1.2], [1.1]), [], OLD, log=True).iloc[0].distinguishable is None
    assert en.subset_comparison(votes([1, 2, 3, 4, 5, 6], []), [], OLD, log=False).iloc[0].distinguishable is None


def test_leave_one_out():
    t = en.leave_one_out(votes([1.1] * 6, [0.9, 1.3]), [], 1.0, 0.8, ["new0", "absent"])
    assert t.left_out.tolist() == ["new0"] and t.n_models.tolist() == [7] and t.share_same_sign.tolist() == [1.0]


def test_min_models_rules():
    assert [runs.min_models("more_than_half", n) for n in (6, 9, 10)] == [4, 5, 6]
    assert [runs.min_models("two_thirds", n) for n in (6, 9, 10)] == [4, 6, 7]
    assert runs.min_models(4, 10) == 4


def test_emergence_subsets_use_one_rule_for_every_draw():
    names = [*OLD, "n0", "n1", "n2"]
    per = np.full((9, 2), np.nan)
    per[:, 0] = 2040                          # every model emerges in cell 0, none in cell 1
    r = en.emergence_subsets(per, names, OLD, 4, 2050)
    assert r["share_old"] == r["share_subsets_mean"] == 0.5
    per[6:, :] = np.nan                       # only the old six emerge: other draws show less
    r = en.emergence_subsets(per, names, OLD, 4, 2050)
    assert r["share_old"] == 0.5 and r["share_subsets_mean"] < 0.5
