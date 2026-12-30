import sys

import numpy as np
import pandas as pd

from wildfire.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from compare_timing_run import compare  # noqa: E402


def test_compare_finds_differences_and_missing_rows():
    old = pd.DataFrame({"model": ["A", "A"], "method": ["qdm", "mbcn"], "x": [1.0, np.nan], "y": ["p", "q"]})
    gap = lambda new: {r["column"]: r["max_relative_difference"] for r in compare(old, new, "t")}  # noqa: E731
    assert set(gap(old).values()) == {0.0}
    assert np.isclose(gap(old.assign(x=[1.1, np.nan]))["x"], 0.1)
    assert gap(old.assign(x=[1.0, 2.0]))["x"] == np.inf                  # a value where none was stored
    assert gap(old.assign(y=["p", "z"]))["y"] == np.inf
    assert gap(old.assign(method=["qdm", "hybrid"]))["(rows without a stored match)"] == np.inf
