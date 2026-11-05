# Fire-risk model (Milestone 3)

How the daily fire-risk model is built, scored and checked. Code:
- `src/wildfire/labels.py`
- `src/wildfire/dataset.py`
- `src/wildfire/train.py`
- `src/wildfire/evaluate.py`

Entry points:
- `scripts/train.py --region <name>`
- `scripts/select_calibration.py`
- `scripts/warming_test.py`

Revised 2026-11-04 after the second independent audit (`docs/audits/2026-11-04_milestone-3/`). Results below are from the current runs: California `milestone3_v3`, Southeast `milestone3_v2`.

## In plain English
- **What it predicts.** For every 25 km cell and day, the model estimates the chance that a fire which grows to at least 100 acres is discovered there. A second model estimates, for such a fire, the chance it grows past 5,000 acres.
- **What it learns from.** Observed weather (gridMET) and real fire records (FPA-FOD), 1992–2014. Probabilities are tuned on 2015–2019, and the final score is on 2020–2024, which the model never saw.
- **How it's kept physically sensible:**
  - it knows each place's vegetation (LANDFIRE) and normal climate, so desert dryness isn't mistaken for fire danger;
  - it uses each day's weather relative to that place's normal for the time of year;
  - it's forbidden from predicting *lower* risk when the air gets drier or windier, or the dry streak longer, all else equal.
  - Temperature is left free (owner decision F). The consequence, a much weaker warming response, is explained below.
- **What it's compared against** (owner decision C), with every forecast recalibrated the same way:
  - the fire managers' index (ERC);
  - each cell's usual fire rate for the time of year (climatology);
  - the two combined.

## The label
| Item | Rule |
|---|---|
| Positive (`start`) | A ≥ 100-acre fire was discovered in the cell that day (several fires count once) |
| Size stage (`big`) | Among positives: did one reach ≥ 5,000 acres? |
| Placement | By discovery point. Fires in cells mostly outside the region (e.g. mostly ocean) move to the nearest in-region cell within 1 cell |
| Periods | Train 1992–2014, validate 2015–2019, test 2020–2024 |

**Important drift (California).**

| | 1992–2014 | 2015–2019 | 2020–2024 |
|---|---|---|---|
| ≥ 100-acre starts per year | 182 | 151 | 133 |
| Human-caused starts per year | 157 | 124 | 108 |
| Lightning starts per year | 38 | 36 | 34 |
| Share of starts reaching 5,000 acres | 9 % | 15 % | 18 % |

- **The decline in starts is entirely in human-caused fires;** lightning starts are flat (audit 2). So part of what a start model predicts is driven by people, not climate.
- **Fewer starts, bigger fires:** the share reaching 5,000 acres doubled over the record.
- **Southeast:** starts and burned area both fell.

## Inputs (`dataset.FEATURE_SETS["main"]`)
- **Weather (13):**
  - VPD, temperature, wind;
  - 7- and 30-day VPD and temperature means;
  - 7- and 30-day rain;
  - 30-day wind 95th percentile;
  - water-year rain to date, and last wet season's rain;
  - dry streak.
- **Relative to normal (6):** z-scores against the cell's own 1992–2014 mean and spread for the same time of year, using a 31-day window around the date. (Calendar-month normals jumped on the 1st of each month; audit 2 finding 2.7.) The variables: VPD, 30-day VPD, 30-day temperature, 30-day wind p95, and the two rain totals.
- **Place (8):** LANDFIRE fire-regime-group shares I–V, burnable fraction, the cell's normal VPD and normal annual rain.

Not used as inputs:
- **ERC:** it's the benchmark.
- **Latitude, longitude and calendar date:** they'd tie risk to places and dates instead of weather. Note that the place inputs still identify cells almost uniquely; Milestone 4's spatial cross-validation will test how much the model leans on place.

## Models
| Name | What | Constraints |
|---|---|---|
| `hgb_main` | Histogram gradient boosting: **primary model** (owner, 2026-11-04) | Risk can't fall as VPD, wind or dry streak rise, or as 7/30-day rain falls. Temperature free (decision F) |
| `random_forest_main` | Random forest (cross-check) | Same |
| `logistic_main` | Logistic regression (cross-check) | None possible |
| `hgb_weather_unconstrained` | Weather only, no constraints | Kept to show the "desert trap" |

- **Training data:** all positives plus 5 % (California) or 2 % (Southeast) of negatives, weighted back up.
- **Regularization and calibration:** chosen per region by a rule written down *before* running, using validation years only (`scripts/select_calibration.py`: calibrate 2015–2017, score 2018–2019). The results, in `milestone3/calibration_selection.csv`, are gradient-boosting leaves ≥ 3,000 rows, with isotonic calibration in California and sigmoid in the Southeast.
- **Present-day vs projections (owner decision G):** calibrated probabilities are for the present day only. **Projections and strain-index percentiles use the raw model scores**, because isotonic calibration is a coarse staircase that clips future extremes.

## How results are scored
- **ROC-AUC:** chance a random fire day is ranked above a random non-fire day (0.5 = guessing).
- **Log-likelihood skill vs climatology:** how much more probability the model put on what actually happened, relative to "the usual rate here at this time of year". This is the main probability score for rare events. Above 0 is better.
- **Brier skill:** also reported, but it barely moves for events this rare.
- **Calibration ratio:** mean predicted / observed; 1 is right on average.
- **Per-year table** (`per_year.csv`): scores for each held-out year, and the difference from the strongest benchmark.
- **Intervals:** from resampling whole years. They rest on only 5 years per period and one subsample, so they're approximate. The per-year table is the stronger evidence.

Files are in `data/published/<region>/milestone3/<run>/`, one folder per run, never overwritten. Cross-run log: `data/published/experiments.csv`.

## Results (2020–2024 test years)
| | California | Southeast |
|---|---|---|
| Strongest benchmark (all days / fire season) | 0.835 / 0.743 | 0.866 / 0.843 |
| **Gradient boosting** (all days / fire season) | **0.877 / 0.797** | **0.908 / 0.893** |
| Held-out years where the model beats the strongest benchmark in the fire season | **10 of 10** (by +0.02 to +0.07) | **10 of 10** (by +0.005 to +0.09) |
| Log-likelihood skill vs climatology (all days) | +3.6 % (3.1–4.0 %) | +8.7 % (8.0–9.4 %) |
| Calibration ratio (test) | 1.19 (over-predicts) | 1.03 |
| Size stage ROC-AUC (test) | 0.75 | 0.85 (only 27 big fires) |
| Lightning-only start model, fire season: model vs climatology | 0.87 vs 0.82 | inconclusive (36 fires) |

No leakage was found by either audit: features look only backward, normals and benchmarks use training years only, and results are smooth across years and places.

## The desert trap, and what the temperature choice does
- **The trap is real:** without safeguards, a weather-only model learns to lower risk on the driest days.
  - **California:** the cause is deserts. Its driest air is where there's little fuel.
  - **Southeast:** the cause is the season. Its driest days fall in summer, when vegetation is green.
- **What prevents it:** vegetation inputs plus the dryness constraints.
- **Temperature can't be settled by the data.** Both versions score the same on past data, but they respond very differently to warming. `warming_test.csv` holds the change in fire-season risk for +2 °C with VPD × 1.13 (raw scores, 2015–2019 days):

  | | California | Southeast |
  |---|---|---|
  | Temperature constrained (earlier run) | × 1.37 | × 1.29 |
  | **Temperature free (current, decision F)** | **× 1.21** | **× 1.05** |
  | Random forest (cross-check) | × 1.34 | × 1.22 |

- **Owner decision J (2026-11-04):** carry both versions into Milestone 5 and report projected changes as a range. A green-up input in Milestone 4 may narrow it.

## Milestone 4 update
Validation and interpretation are in `docs/VALIDATION.md`. In short:
- **Reproduction:** the primary model reproduces exactly.
- **Unseen places:** it keeps most of its skill (fire-season test ROC CA 0.744, SE 0.853 in hidden 2° blocks).
- **Fire size:** weather after discovery does **not** explain California's rise in big fires.
- **Green-up (GSI):** narrows the Southeast temperature range but doesn't fix the season trap (owner decisions 2026-11-05: K adds GSI to the Southeast primary model; L limits projections to fire starts).

## Known limitations
- **Fire size:** weather does not yet explain California's rise in big-fire share.
  - The size model predicts 11 % for 2020–24, against 18 % observed.
  - Actual exceeded predicted in every held-out year.
  - Most of its small predicted rise comes from where fires started, not from weather.
  - Milestone 4 added weather from the days *after* discovery (owner decision H). It doesn't help (11 % predicted vs 18 % observed; `docs/VALIDATION.md` §5).
- **Year-to-year tracking is partial:** California predicted vs observed by year ranges from 0.6× to 2.5×. For example, 2020 had 227 fire-season fire days against 135 predicted, and 2022 had 49 against 123.
  - Observed counts swing about three times more than predicted.
  - Human ignitions and suppression (e.g. utility power shutoffs [Guessing]) are non-climate drivers the model can't see.
- **Over-prediction in California's test years (about 19 %)** as starts keep falling. Recalibration is needed before any operational use (Milestone 8).
- **Southeast lightning and size models:** too few events in the test years for firm conclusions.
