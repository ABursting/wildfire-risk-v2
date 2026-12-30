import numpy as np
import pandas as pd

from wildfire import ensemble as en


def test_model_votes_pool_scenarios_for_gwl():
    df = pd.DataFrame({"climate_model": ["A", "A", "A"], "scenario": ["ssp245", "ssp585", "ssp585"],
                       "window": ["GWL 2.0C", "GWL 2.0C", "late_century"], "v": [1.2, 1.5, 2.0]})
    v = en.model_votes(df, "v", [], log=True)
    g = v[v.window == "GWL 2.0C"].iloc[0]
    assert g.window_scenario == "both" and abs(g.vote - np.sqrt(1.2 * 1.5)) < 1e-12
    assert (v[v.window == "late_century"].window_scenario == "ssp585").all()


def test_ensemble_table_agreement():
    votes = pd.DataFrame({"window": "w", "window_scenario": "s", "climate_model": list("ABCDEF"),
                          "vote": [1.2, 1.3, 1.1, 1.4, 1.2, 0.9]})
    t = en.ensemble_table(votes, [], neutral=1.0, agree_share=0.8).iloc[0]
    assert t.n_models == 6 and abs(t.share_same_sign - 5 / 6) < 1e-12 and t.models_agree


def test_spread_shares_main_effects():
    df = pd.DataFrame([(m, v) for m in "AB" for v in "xy"], columns=["model", "version"])
    df["r"] = np.exp(np.where(df.model == "A", 0.0, 1.0))      # only the model matters
    s = en.spread_shares(df, "r", ["model", "version"])
    assert abs(s["model"] - 1) < 1e-12 and abs(s["version"]) < 1e-12


def test_emergence_year_step_change():
    years = np.arange(1992, 2101)
    rng = np.random.default_rng(0)
    x = rng.normal(0, 1, (len(years), 2))
    x[years >= 2050, 0] += 5                                     # column 0 jumps in 2050
    e = en.emergence_year(years, x, (1992, 2020), 21, 1.0)
    assert 2035 <= e[0] <= 2050 and np.isnan(e[1])
    d = en.emergence_year(years, -x, (1992, 2020), 21, -1.0)     # decreases mirror increases
    assert d[0] == e[0]


def test_ensemble_emergence_needs_min_models():
    per = np.array([[2040, np.nan], [2050, np.nan], [2060, 2070], [np.nan, np.nan], [2045, np.nan], [2055, np.nan]])
    med, n = en.ensemble_emergence(per, 4)
    assert n.tolist() == [5, 1] and med[0] == 2052.5 and np.isnan(med[1])


def test_emergence_without_a_model():
    per = np.array([[2030.0, np.nan], [2040.0, np.nan], [np.nan, 2050.0], [np.nan, 2050.0]])
    names = ["A", "B", "C", "D"]
    rows = en.emergence_without(per, names, ["C", "Z"], lambda n: n // 2 + 1, 2090)
    assert len(rows) == 1 and rows[0]["left_out"] == "C" and rows[0]["models_needed"] == 2
    assert rows[0]["share_cells"] == 0.5          # cell 1 now emerges in 2 of 3; cell 2 in 1 of 3
