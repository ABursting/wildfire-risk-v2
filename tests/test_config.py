import pytest

from wildfire.config import load_config


@pytest.mark.parametrize("region", ["california", "southeast"])
def test_region_configs_load(region):
    config = load_config(region)
    assert config["region"]["name"] == region
    lat_min, lat_max = config["region"]["lat"]
    lon_min, lon_max = config["region"]["lon"]
    assert lat_min < lat_max and lon_min < lon_max
    assert config["paths"]["raw"].name == region


def test_region_overrides_default():
    se = load_config("southeast")["labels"]
    assert se["sensitivity"]["cause_variants"]["no_debris"]["exclude_causes"] == [
        "Debris and open burning"
    ]
    # Nested keys the region doesn't set fall through from default.yaml (deep merge).
    assert se["sensitivity"]["min_size_acres"] == [300, 1000]
    assert se["target"] == "large_fire"


@pytest.mark.parametrize("region", ["california", "southeast"])
def test_climate_models_are_fully_specified(region):
    climate = load_config(region)["climate"]
    names = [m["name"] for m in climate["models"]]
    assert len(names) == len(set(names))
    for m in climate["models"]:
        assert set(m) == {"name", "member", "grid"}
    # hurs (not huss) is required: MIROC6 has no huss in NEX-GDDP.
    assert "hurs" in climate["variables"] and "huss" not in climate["variables"]


@pytest.mark.parametrize("region", ["california", "southeast"])
def test_periods_do_not_overlap(region):
    p = load_config(region)["periods"]
    assert p["train"][1] < p["validate"][0] <= p["validate"][1] < p["test"][0]
    assert p["test"][1] <= load_config(region)["labels"]["years"][1]


def test_unknown_region():
    with pytest.raises(ValueError, match="Unknown region"):
        load_config("atlantis")


@pytest.mark.parametrize("region", ["california", "southeast"])
def test_strain_index_inputs_configured(region):
    config = load_config(region)
    assert config["strain_index"]["output_resolution"] == "daily_per_cell"
    assert config["region"]["gacc"], "every region needs GACC units for the strain index"
