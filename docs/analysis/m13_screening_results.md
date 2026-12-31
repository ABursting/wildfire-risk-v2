# Milestone 13: screening results

2026-12-29. Rules and limits: `docs/analysis/m13_model_selection.md`, written before any download and **not changed** afterwards. Only historical runs (1991–2014) were used. No future climate data has been downloaded. **The owner chooses the models.**

Tags: **[Certain]** = measured here; **[Likely]** = strong inference; **[Guessing]** = filling a gap.

## Problems first
1. **Passing is weak evidence** [Certain]. The correction is fitted on the same years the screen looks at, and the limits only ask "is it clearly worse than the six we have?". Four of five passed, as the rules predicted. It says nothing about whether a model's *future* is right.
2. **The screen barely chose anything.** The rules take one GFDL model and everything else that passes. That gives the same four models we expected before downloading.
3. **The new set leans slow.** The models removed for warming speed were both fast ones, and NorESM2-MM (TCR 1.22 °C) is only 0.02 °C inside the slow limit.
4. **NorESM2-MM and TaiESM1 are relatives** (both descend from the US model CESM), so they aren't fully independent votes.
5. **The download total would end near 19 GB**, close to the 20 GB stop (see "Downloads").

## Result
| Model | Warming speed (TCR, °C) | California | Southeast | Result |
|---|---|---|---|---|
| NorESM2-MM | 1.22 | 0 missed | 0 missed | **Pass** |
| CNRM-ESM2-1 | 1.83 | 0 missed | 0 missed | **Pass** |
| GFDL-CM4 | 2.00 | 0 missed | 0 missed | **Pass** |
| TaiESM1 | 2.27 | 0 missed | 0 missed | **Pass** |
| GFDL-ESM4 | 1.63 | 1 missed: strain realism (CA7) | 0 missed | **Borderline** |
| CanESM5 | 2.71 | not screened | not screened | **Out:** warms too fast (F4) |
| UKESM1-0-LL | 2.77 | not screened | not screened | **Out:** too fast (F4), and same atmosphere code as ACCESS-CM2 (F3) |

**Recommendation, from the selection rule:** NorESM2-MM, CNRM-ESM2-1, GFDL-CM4 and TaiESM1, giving 10 models. GFDL-ESM4 isn't needed: only one GFDL model can count, and CM4 passed.

## The numbers
"Free / constrained" are the two fire-model versions. Log ratios: 0.10 is about 10 %. A minus sign means lower than with observed weather.

### California (QDM)
| Check | Limit | NorESM2-MM | GFDL-ESM4 | CNRM-ESM2-1 | GFDL-CM4 | TaiESM1 |
|---|---|---|---|---|---|---|
| CA1 Fire-season mean risk | 0.11 / 0.11 | −0.04 / −0.06 | 0.02 / 0.02 | 0.01 / 0.01 | −0.04 / −0.04 | 0.00 / −0.01 |
| CA2 High-risk days (90th percentile) | 0.19 / 0.19 | 0.00 / 0.01 | 0.05 / 0.07 | 0.05 / 0.07 | −0.07 / −0.04 | −0.01 / −0.02 |
| CA3 Mean number of extreme cells | 0.28 / 0.31 | −0.09 / −0.14 | 0.09 / 0.11 | −0.03 / −0.03 | −0.21 / −0.19 | −0.02 / −0.06 |
| CA4 Clustering of extremes | 0.32 / 0.38 | 0.05 / 0.17 | 0.14 / 0.22 | 0.17 / 0.25 | 0.04 / 0.16 | 0.20 / 0.21 |
| CA5 Day-to-day persistence of dryness | 0.09 | −0.01 | 0.01 | 0.04 | 0.00 | 0.02 |
| CA6 Year-to-year swings of dryness | 0.72 | −0.06 | 0.24 | 0.05 | 0.30 | 0.08 |
| CA7 Strain realism (versions flagged; both = missed) | not both | 0 | **2** | 0 | 1 | 0 |
| Impossible days (tmin > tmax) | 0.1 % | 0.061 % | 0.043 % | 0.066 % | 0.036 % | 0.054 % |

### Southeast (hybrid)
| Check | Limit | NorESM2-MM | GFDL-ESM4 | CNRM-ESM2-1 | GFDL-CM4 | TaiESM1 |
|---|---|---|---|---|---|---|
| A Rain identical to QDM | yes | yes | yes | yes | yes | yes |
| B Heat–dry-air gap closed | ≥ 50 % | 84 % | 86 % | 86 % | 85 % | 79 % |
| C Clustering against QDM | ≥ −0.17 / −0.10 | −0.07 / −0.02 | −0.03 / 0.05 | −0.04 / 0.02 | −0.01 / 0.03 | −0.09 / −0.03 |
| P1 Persistence, fire season | 0.16 | 0.03 | −0.02 | 0.01 | −0.05 | −0.04 |
| P2 30-day swings, fire season | 0.40 | −0.07 | −0.02 | 0.08 | 0.01 | −0.26 |
| P1s Persistence, summer | 0.22 | −0.13 | −0.05 | −0.06 | −0.06 | −0.08 |
| P2s 30-day swings, summer | 0.59 | −0.47 | −0.21 | −0.17 | −0.17 | −0.32 |
| D Strain realism (versions flagged) | not both | 0 | 0 | 0 | 0 | 0 |
| E Fire-season mean risk | 0.18 / 0.23 | −0.02 / −0.09 | −0.16 / −0.16 | 0.03 / −0.01 | −0.05 / −0.04 | −0.03 / −0.09 |
| SE6 Year-to-year swings of dryness | 0.80 | −0.33 | −0.39 | 0.06 | −0.30 | −0.38 |
| Impossible days | 0.1 % | 0.02 % | 0.02 % | 0.02 % | 0.02 % | 0.02 % |

Files: 120 per model and region, no missing days, units as expected. Cleaning touched at most 0.03 % of any variable (limit 0.1 %). Full numbers: `data/published/milestone13/screen_v1/` (`checks.csv`, `verdict.csv`, `group_checks.csv`). File audits (shape, dates, NaN %, min, median, max, units): `data/published/<region>/milestone13/screen_v1/<model>_files.csv`.

## What to know about each model
- **GFDL-ESM4 (borderline).** The time between a year's first and last high-strain periods is too long in California: 93 days against 63 with observed weather (free version), and 80 against 55 (constrained). It keeps fire risk too high into autumn: +38 % in October and +90 % in November (free version).
- **GFDL-CM4 (passes, with the same tendency).** 91 days against 63, but only in one fire-model version, so it isn't a miss under the rule. It also has about 19 % fewer extreme cells than observed weather in California, about the same as the worst current model. If chosen, California season-length results should be repeated without it.
- **NorESM2-MM (passes).** Its Southeast summer dryness swings are 38 % too small, near the worst current model (MRI-ESM2-0, 39 %). In California the temperature difference between dry and wet days is less than half of what is observed (1.9 °C against 4.5 °C; reported only, no limit).
- **CNRM-ESM2-1 (passes cleanly).** Gallo et al. 2023 found CNRM models "perform relatively poorly in many regions" for fire weather. Our screen didn't see that here, but the write-up must say it.
- **TaiESM1 (passes).** Southeast 30-day dryness swings are 23 % too small in the fire season and 28 % in summer.

## Can the screen be trusted?
- **The same fire model** [Certain]. The saved model had never been backed up, so it was rebuilt. It reproduces the stored risk exactly on 32 million cell-days in both regions (largest difference 0). It is now in the private dataset.
- **Control runs** [Certain]. California: all six current models were put through the screen. The published statistics come back to within 0.3 % (the published ones were computed from rounded files). Southeast: ACCESS-CM2 reproduces every published number used in a limit exactly; MBCn, which decides nothing, differs by up to 1.1 %.
- **Weak spots found on the way; limits not moved:**
  - *California strain check:* the published test uses a 1991–2020 baseline, which needs future files. The screen uses 1991–2014, as in the Southeast. On that baseline none of the current six is flagged in either version (their season is at most 17 days too long, against 26–30 for GFDL-ESM4).
  - *Impossible days:* the 0.1 % limit was set from Southeast values. In California the current six reach 0.083 %, so the margin there was thin. No candidate came close enough for it to matter.
  - *FGOALS-g3* (in use) has no unit label in its `tasmin` files. The values are clearly kelvin, so results are unaffected.

## Milestone 6's original group checks (reported only)
The five screened models together stay inside every one: C −0.04 / 0.02 (limits −0.07 / −0.05), P1 and P2 pass automatically (MBCn shows no loss), D 0 of 10 flagged, E 0.03 (limit 0.17).

## Downloads
| Item | GB |
|---|---|
| Observed data and old risk files restored | 1.01 |
| Historical runs, 5 candidates, both regions | 2.14 |
| Historical runs of current models, for the control runs | 1.12 |
| **Total so far** | **4.27** |
| Next: timing run (one current model, Southeast) | about 2.3 |
| Next: futures for 4 models | about 12.4 |
| **Expected milestone total** | **about 19 (stop at 20)** |

The control runs were not in the original estimate of 18 GB. If the next steps would cross 20 GB, the run stops and the owner is asked.

## The owner's choice (2026-12-30)
All four that passed, for 10 models in total: trial run first, then future data one model at a time.

## Trial (timing) run: ACCESS-CM2, Southeast (2026-12-30)
- **It matches** [Certain]. Every projected change is identical to the published table (`milestone6_v2/risk_changes.csv`), as are the 1991–2014 check, the cleaning counts and the clustering of extremes (`data/published/southeast/milestone13/milestone13_timing_v1/timing_run_comparison.csv`).
- **One table differed, by at most 0.4 %** (average risk per month), and the cause is known: this run averaged smaller groups of cells, which gave a cell that never has data a different weight. Rebuilding the stored averages from the new daily risk files gives the stored numbers to 0.001 %. The averaging was fixed before the new models ran. No headline uses this table.
- **Time:** 101 minutes, plus 5 for the summaries. **Memory:** about 10 GB at most, of 15 GB.
- **It ran out of memory twice first.** The code was sized for two correction methods at a time and this run does three. Large arrays now sit in temporary files on disk, and scoring is done in smaller parts.
