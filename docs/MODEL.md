# Fire-risk model (Milestone 3)

How the daily fire-risk model is built, scored and checked. Code:
- `src/wildfire/labels.py`
- `src/wildfire/dataset.py`
- `src/wildfire/train.py`
- `src/wildfire/evaluate.py`

Entry point: `scripts/train.py --region <name>`.

## In plain English
- **What it predicts.** For every 25 km cell and day, the model estimates the chance that a fire which grows to at least 100 acres is discovered there. A second model estimates, for such a fire, the chance it grows past 5,000 acres.
- **What it learns from.** Observed weather (gridMET) and real fire records (FPA-FOD), 1992–2014. Probabilities are tuned on 2015–2019, and the final score is on 2020–2024, which the model never saw.
- **How it's kept physically sensible:**
  - it knows each place's vegetation (LANDFIRE) and normal climate, so desert dryness isn't mistaken for fire danger;
  - it uses each day's weather relative to that place's normal;
  - it's forbidden from predicting *lower* risk when air gets drier, hotter or windier, all else equal.
- **What it's compared against** (owner decision C):
  - the fire managers' index (ERC);
  - each cell's usual fire rate for that month (climatology);
  - the two combined.

## The label
| Item | Rule |
|---|---|
| Positive (`start`) | A ≥ 100-acre fire was discovered in the cell that day (several fires count once) |
| Size stage (`big`) | Among positives: did one reach ≥ 5,000 acres? |
| Placement | By discovery point. Fires in cells mostly outside the region (e.g. mostly ocean) move to the nearest in-region cell within 1 cell |
| Periods | Train 1992–2014, validate 2015–2019, test 2020–2024 |

Per-period counts are in `data/published/<region>/milestone3/labels.csv`.

**Important drift.** California's ≥ 100-acre starts *fell*, while burned area rose more than threefold. The Southeast's starts and acres both fell.

| California | 1992–2014 | 2015–2019 | 2020–2024 |
|---|---|---|---|
| Starts per year | 182 | 151 | 133 |
| Share reaching 5,000 acres | 9 % | 15 % | 18 % |

## Inputs (`dataset.FEATURE_SETS["main"]`)
- **Weather (13):**
  - VPD, temperature, wind;
  - 7- and 30-day VPD and temperature means;
  - 7- and 30-day rain;
  - 30-day wind 95th percentile;
  - water-year rain to date, and last wet season's rain;
  - dry streak.
- **Relative to normal (6):** z-scores against the cell's own 1992–2014 mean and spread for that calendar month: VPD, 30-day VPD, 30-day temperature, 30-day wind p95, and the two rain totals.
- **Place (8):** LANDFIRE fire-regime-group shares I–V, burnable fraction, the cell's normal VPD and normal annual rain.

Not used as inputs:
- **ERC:** it's the benchmark.
- **Latitude and longitude:** they'd let the model memorise places rather than learn physical relationships, and they don't transfer between regions.
- **Calendar date:** it would let the model attribute seasonal risk to the calendar instead of the weather, which would mute climate sensitivity in projections.

## Models
| Name | What | Constraints |
|---|---|---|
| `logistic_main` | Logistic regression (cross-check) | None possible. Its VPD and temperature effects can go the wrong way; see `monotonic.csv` |
| `random_forest_main` | Random forest (the planned primary model) | Risk can't fall as VPD, temperature, wind or dry streak rise, or as rain falls |
| `hgb_main` | Histogram gradient boosting: **primary model** (owner, 2026-11-04) | Same constraints. Best in both regions |
| `hgb_weather_unconstrained` | Weather only, no constraints | Kept to show the "desert trap" |

- **Training data:** all positives plus 5 % (CA) or 2 % (SE) of negatives, weighted back up.
- **Calibration:** isotonic, on the validation years.
- **Regularization:** HGB leaves hold at least 3,000 rows. With weaker regularization, the first run was 3–5× overconfident on its most extreme days.
- **How the settings were chosen:** on validation years only (calibrate 2015–2017, score 2018–2019).

## How results are scored
- **ROC-AUC:** chance a random fire day is ranked above a random non-fire day (0.5 = guessing).
- **PR-AUC:** precision of the top-ranked days; compare with the base rate (≈ 0.0005).
- **Brier skill vs climatology:** probability accuracy relative to "the usual rate for this cell and month"; above 0 is better.
- **Calibration ratio:** mean predicted / observed; 1 is right on average.
- **Intervals:** 90 % confidence intervals from resampling whole years (fire seasons cluster), computed on all fire days plus a weighted 5 % of non-fire days.

Files: `data/published/<region>/milestone3/` (`metrics.csv`, `reliability.csv`, `monotonic.csv`, `size_metrics.csv`, `labels.csv`) and the cross-run log `data/published/experiments.csv`.

## Results (2020–2024 test years)
| | California | Southeast |
|---|---|---|
| ERC alone | 0.76 | 0.78 |
| Climatology | 0.82 | 0.78 |
| ERC + climatology | 0.82 | 0.85 |
| **Gradient boosting (main)** | **0.88** (0.86–0.89) | **0.90** (0.89–0.91) |
| Fire season only: best benchmark → model | 0.72 → **0.80** | 0.83 → **0.89** |
| Large-fire days in the top 10 % riskiest days | ≈ 60 % | ≈ 70 % |
| Brier skill vs climatology (test) | +0.0009 (+0.0008 to +0.0012) | ≈ 0 (−0.013 to +0.003) |
| Calibration ratio (test) | 1.17 (over-predicts: starts kept falling) | 1.03 |
| Size stage ROC-AUC (test) | 0.74 | 0.85 (only 27 big fires) |

**The desert trap is real.** The unconstrained weather-only models' risk falls about 70 % at the highest 30-day VPD in *both* regions. The constrained models don't do this, by construction.

## Known limitations
- **Over-prediction in California's test years (17 %).** Starts kept declining after the calibration years. A shifting base rate needs recalibration before any operational use (Milestone 8).
- **Size stage: weather explains only part of the rise in big-fire share.** The California models predict 11–13 % of 2020–24 starts reaching 5,000 acres (gradient boosting 11 %, logistic 13 %), against 18 % observed. Fuel build-up, fire suppression and the extreme 2020–21 seasons aren't in the inputs. In the Southeast there are too few big fires for a confident model.
- **Southeast probabilities:** ranking is strong, but probability accuracy on the test years isn't better than climatology. FPA-FOD reporting in the Southeast changes over time, which the model can't see [Likely].
- **Primary model:** gradient boosting (owner decision, 2026-11-04), after it beat the planned random forest in both regions. The random forest and logistic regression stay as cross-checks.
