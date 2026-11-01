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
    assert load_config("southeast")["labels"]["exclude_causes"] == ["prescribed", "debris_burning"]
    # Keys the region doesn't set fall through from default.yaml.
    assert load_config("southeast")["labels"]["target"] == "large_fire"


def test_unknown_region():
    with pytest.raises(ValueError, match="Unknown region"):
        load_config("atlantis")
