"""The rebuilt-fire-model check: accepts the same model, rejects a different one."""
import numpy as np
import pandas as pd
import pytest

from wildfire import identity
from wildfire.config import load_config

LIM = load_config("california")["identity_check"]
T = pd.date_range("2000-01-01", periods=730)
SEASON = [6, 7, 8, 9, 10]


@pytest.fixture
def old():
    x = np.random.default_rng(0).normal(-8, 1, (730, 40)).round(3)
    x[:100] = np.nan
    return x


def outcome(new, old):
    return identity.compare_risk(new, old, T, SEASON, LIM)["outcome"]


def test_same_and_storage_rounding_pass(old):
    assert outcome(old, old) == "same"
    assert outcome(old + 0.0010, old) == "same"          # two storage steps, exactly at the limit


def test_a_few_flipped_branches_are_a_near_miss_not_a_pass(old):
    new = old.copy()
    rng = np.random.default_rng(1)
    hit = rng.random(old.shape) < 0.01                    # 1 % of cell-days move, mean unchanged
    new[hit] += rng.choice([-0.003, 0.003], hit.sum())
    assert outcome(new, old) == "near_miss"


def test_a_shifted_model_or_other_missing_days_is_different(old):
    assert outcome(old + 0.01, old) == "different"       # +1 % risk everywhere
    new = old.copy()
    new[200, 0] = np.nan
    assert outcome(new, old) == "different"


def test_worst_outcome_decides():
    assert identity.overall(["same", "near_miss"]) == "near_miss"
    assert identity.overall(["near_miss", "different", "same"]) == "different"
