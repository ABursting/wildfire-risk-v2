# Milestone 6: ensemble and time-of-emergence rules (stated before running)

Committed 2026-11-18, before any ensemble or emergence number was computed. The ensemble rules repeat `PLAN.md` (fixed 2026-11-10) and add the details left open. Applies to both regions. California runs first. The Southeast follows the hybrid decision (`m6_hybrid_design.md`), using whichever method that decision makes its main input.

## Inputs
- 5a per-cell yearly summaries (`data/processed/<region>/milestone5a_v1/yearly_summary*.nc`) and run-level changes (`changes.csv`).
- 5b strain changes (`milestone5b_v1/changes.csv`).
- Six climate models × two scenarios × two fire-model versions. California's main method is QDM; MBCn is reported as a sensitivity.

## Ensemble
1. **One vote per climate model.**
   - Warming-level windows pool both scenarios: each model's value is the mean of its log ratios across the scenarios that reach that level, and the ensemble median is taken over models.
   - Period windows (mid- and late century) are per scenario, one run per model.
2. **Range:** minimum and maximum over models (not runs).
3. **"Models agree"** when ≥ 80 % of models (5 of 6; at +3 °C and +4 °C, the models that reach the level) share the sign of the ensemble median change. Computed for:
   - the region-wide change;
   - each cell, using the cell's change in fire-season mean risk.
4. **Where the spread comes from** (late century, and +2 °C):
   - the log fire-season ratio of every run, split into the share of its total sum of squares due to climate model, fire-model version, scenario (period windows only), and what's left (interactions);
   - main effects from a balanced design, so the shares add to 100 % with the remainder.
5. **+4 °C** rests on 3 runs and is labelled "few runs" wherever shown.

## Time of emergence (per cell)
- **Quantity:** fire-season mean raw risk per year (`risk_season_mean`), per run.
- **Noise:** the standard deviation of yearly values over 1992–2020 in that run, with σ its value. μ is their mean.
- **Signal:** the centred 21-year running mean, so it exists for 2002–2090. Emergence is judged on S/N = (signal − μ) / σ.
- **Emergence year (headline, S/N ≥ 1):** the first year from which S/N stays ≥ 1 through 2090. If S/N is below 1 in 2090, the run has **not emerged by 2090**. S/N ≥ 2 is reported as a sensitivity.
- **Decreases:** S/N ≤ −1, with the same rule, are reported separately.
- **Ensemble:** per scenario and fire-model version, the median emergence year over the 6 models, counting "not emerged" as later than any year. A cell is shown as emerged when at least 4 of 6 models have emerged (so the median is a real year). The number of models that emerged by 2050 and by 2090 is also reported.
- **Region summary:** the share of cells (and of baseline expected starts) that have emerged by 2050 and by 2090.

## What will not be done
- No change to thresholds, window lengths or the baseline after seeing results.
- Any departure is reported with both results.
