# Results audit: Milestone 13 (ten climate models instead of six)

- **Type:** results audit. **Date:** 2026-12-30. **Branch:** `milestone-13-more-models` at `be8d562`.
- **Scope:** work since the design check of 2026-12-25: screening, the four added models, the ten-model results and `docs/analysis/m13_results.md`.
- **Step 0:** the type matches `PLAN.md`; the timing differs. The plan puts this audit after the pull request merges. The owner asked on 2026-12-30 to run it now, before a pull request and before any new number goes public.
- **Independence:** the reviewer did not build this work and did not open the agent notes in `docs/AI_PROCESS.md`, so no comparison with them was made.
- **Labels:** *Certain / Likely / Guessing* give confidence. "Checked" means recomputed here; "read" means taken from the project's own files.

---

# Part A: for the owner

## Verdict
**The numbers are right, and "the headline results hold" follows from them.** I recomputed the risk, agreement, emergence and high-strain-day tables with my own code, and every value matched. I found no fault in the four new models. Before anything goes public, the write-up needs a few corrections. Two matter: how the Southeast's 7-of-10 result is described, and how unusual one new model (TaiESM1) is by mid-century.

## Your question about 7 out of 10
**You're right that it isn't a big deal for the project. It isn't a significant result, though.** The setting is the Southeast fire season at +2 °C, in the fire model that is free to learn any effect of heat.

- **Chance alone gives this often.** If each model were a coin flip, 7 or more of 10 would point up 17 % of the time. A split at least this lopsided in either direction happens 34 % of the time.
- **The changes are small.** The median is +4 %, and 4 of the 10 models are within 5 % of no change. The average is +3 %, with a 90 % range of about −2 % to +8 %, which includes zero.
- **They are smaller than ordinary weather luck.** A 20-year average here wobbles by roughly 8–15 % by chance. Only 3 of the 20 individual runs exceed the noise limit used in the latest IPCC report, and one of those three points *down*. In 4 of 10 models, the two emission scenarios disagree on the direction.
- **The count depends on the weather correction.** It is 4 of 10 with QDM, 7 of 10 with the hybrid (your main method) and 9 of 10 with MBCn. The write-up doesn't say this.
- **Two of the seven are relatives.** Counting NorESM2-MM and TaiESM1 as one vote gives 6 of 9.

**What it does tell you:** a large change in either direction is unlikely in this fire model. "Little or no clear change" is a finding in itself.

**Wording the evidence supports:**
> At +2 °C, the temperature-free model shows little change in Southeast fire-season risk (median ×1.04, range ×0.85–1.13). Seven of ten climate models show an increase, which is short of our agreement line, and most of the changes are within natural variability. The temperature-constrained model shows an increase in all ten (median ×1.15), and over the whole year nine of ten increase even in the temperature-free model (median ×1.15).

**Avoid** "significant", "most models agree" and "likely". In IPCC reports "likely" means a 66–100 % probability, not a share of models. A lean such as "7 of 10 point up" is fine as a plain count. The clear Southeast signal is in the whole-year numbers, so lead with those.

## Findings, most serious first

### 1. The Southeast 7-of-10 result needs its context (Medium, Certain)
The write-up correctly says "no agreement". It leaves out that the count swings from 4 to 9 of 10 with the weather correction, and that most changes are within natural variability.
**A professional would** add both facts and use wording like the above. The 80 % line stays as it is.

### 2. TaiESM1 is a much bigger outlier than the write-up says (Medium, Certain on the numbers; Likely that it isn't a fault)
The write-up says TaiESM1 stretches the top of the range "late in the century". In the Southeast it already stands far apart in 2041–2070 under high emissions:

| Southeast, 2041–70, high emissions | Highest of the old six | TaiESM1 |
|---|---|---|
| Whole-year risk, free / constrained | ×1.32 / ×1.55 | **×1.86 / ×2.19** |
| Extra high-strain days per year, free / constrained | +18 / +37 | **+38 / +58** |

- **It looks like the model's own climate, not a processing error.** NASA's files for it show summers getting much hotter, drier and less rainy together. The rise is spread over the whole region and doesn't depend on a few years. I also traced a sample from raw file to final risk and it matched.
- **Its files contain some impossible heat:** 449 cell-days above the world record of 56.7 °C, up to 61.8 °C, in the Southeast. The project keeps such values on purpose and counts them. They are far too few to move the averages, but the write-up doesn't mention them.
- **Medians are safe.** Leaving TaiESM1 out changes these mid-century whole-year medians by about 1 %.

**A professional would** keep the model (it passed rules set beforehand), report the mid-century gap and the impossible heat, and show the median with the range so that one model doesn't set the message.

### 3. One emergence statement is wrong (Low-Medium, Certain)
The write-up says "no group stands out" and that the stricter test gives "the same picture". That isn't true for California under *middle* emissions with the constrained fire model. There the original six give 3 % of cells against an average of 11 % for groups of six, outside the middle 90 % (4–19 %). The published six-model figure for that case is probably low.
With this many comparisons, some will stand out by chance, and the README doesn't quote this number.
**A professional would** correct the sentence and state the exception.

### 4. The Southeast changes that went down aren't shown (Low-Medium, Certain)
The write-up highlights the largest *increase* (+7 %). Several Southeast fire-season medians fell:

| Southeast, fire season | Six models | Ten models |
|---|---|---|
| +1.5 °C, constrained | ×1.16 | ×1.12 |
| +3 °C, constrained | ×1.35 | ×1.31 |
| 2071–2100, high emissions, free / constrained | ×1.30 / ×1.63 | ×1.26 / ×1.58 |

- The last row is quoted in the README, so it would change if you move to ten models.
- At +3 °C (constrained), the original six sit almost exactly on the edge of the "stands out" test. The verdict is still "no".
- For the Southeast in 2071–2100, the largest source of spread changes from the climate model to the fire model (32 % against 26 %). The write-up says "little changes".

**A professional would** add these rows.

### 5. Small text errors (Low, Certain)
- "The main version doesn't stand out anywhere" is true for season length only. One main-version result for the longest run of high days (California, +3 °C, free) does stand out.
- California's stricter emergence share for the original six is 28 % (28.5 %, as already published), not 29 %.
- Humidity "below 0" is not clipped by the code; only values above 100 % are.
- "Medians barely move" without TaiESM1 has a second exception: the Southeast free whole-year ratio for 2071–2100 falls from ×1.68 to ×1.60.

### 6. Process (Low)
- **Rules before results:** the limits and comparison rules were not changed after they were set (checked in the git history). The extra "without GFDL-CM4" run was added after screening but before its future results existed, and is documented.
- **Could the checks fail?** Yes. The group-of-six test does flag some season-length and emergence results. It is weak at finding moderate shifts, and the write-up says so. The same agent designed the checks and built the work, which is why this audit matters.
- **Owner decisions:** the model choice was put to you with numbers, weaknesses and a recommendation. In practice the rules left little to choose, which was disclosed.
- **To record:** this audit ran before the merge, not after as `PLAN.md` says. That needs a line in `docs/CHANGELOG.md`.

## What is sound
- All medians, ranges, agreement calls, group comparisons and emergence shares match my own calculation.
- The original six, taken from the new run, reproduce the published numbers, so changes come from the added models.
- Files, units, grids and calendars are right for the new models.
- The write-up states its main weaknesses first.

## Recommendation
Fix findings 1–5 in the text, then open the pull request. **Nothing needs to be re-run.** Moving the README and website to ten models is reasonable once the text is fixed.

---

# Part B: technical appendix

Run from the repository root with the project environment. Scripts are in `scripts/`; they write only to the output folder you give them. `recompute_ensemble.py` must run for both regions before `standouts_strain.py`.

## B1. Ensemble, groups of six, emergence (checked)
`recompute_ensemble.py <region> <outdir>`, from `yearly_summary*.nc`; no project code.

| Check | California | Southeast |
|---|---|---|
| Series read | 80 | 120 |
| Largest difference, median / min / max against `ensemble_risk.csv` | 2.9e-7 | 3.0e-7 |
| Agreement flags and model counts | all match | all match |
| Largest difference in group-of-six bounds (210 groups, mean of logs) | 1.9e-6 | 1.3e-5 |
| "Distinguishable" verdict mismatches | 0 | 0 |
| Emergence: original six, group mean and bounds, 6 of 10, 7 of 10 | ≤ 2.2e-16 | ≤ 1.1e-16 |

- Baselines used: 1991–2020 (California), 1993–2020 (Southeast), as intended.
- Risk comparisons with a verdict: 56 (California) and 84 (Southeast), all methods; none stands out. Closest: Southeast hybrid, constrained, +3 °C, fire season. Mean of the original six 1.36580 against an upper bound of 1.36599; 94 % of groups are lower.
- Emergence rows outside the middle 90 %: California, constrained, ssp245, S/N ≥ 2, by 2090. QDM: 0.031 against 0.038–0.190. MBCn: 0.049 against 0.064–0.206.

## B2. Strain index (checked)
- `standouts_strain.py <outdir>`: changes from `yearly_runs*.csv.gz` match `ensemble_strain.csv` to 1.4e-14, with 0 verdict mismatches.
- Core-season counts of 4 of 84 (California) and 9 of 84 (Southeast) are confirmed, all towards shorter lengthening. California also has 3 longest-run cases in the opposite direction, one of them in the main version (`starts`, free, +3 °C).
- `daily_to_yearly_and_strain.py`: for all four models, both scenarios and both fire models (main method), high days rebuilt from the daily risk files equal the stored values in all 109 years. Yearly risk matches to about 1e-4 relative (storage rounding), on 12 sampled years.
- The 1991–2014 part is identical in both scenarios.

## B3. Raw file to risk (checked on samples)
`trace_raw_to_risk.py <region> <model> <scenario> <method> <n_cells>`: own cleaning, humidity-to-VPD, QDM, features, anomalies and GSI. The project supplied the fitted fire model and, for the Southeast, the hybrid reordering function (run on my inputs), so the hybrid algorithm itself was not independently rebuilt.

| Trace | Median logit difference (free / constrained) | Correlation (lowest) | Mean risk, mine / stored |
|---|---|---|---|
| California, NorESM2-MM, ssp585, QDM, 6 cells | 0.0002 / 0.0003 | 0.9995 | 1.002 / 1.002 |
| California, CNRM-ESM2-1, ssp245, QDM, 4 cells | 0.0002 / 0.0002 | 0.9998 | 1.003 / 1.002 |
| Southeast, TaiESM1, ssp585, hybrid, 4 cells | 0.024 / 0.007 | 0.9992 | 0.996 / 1.001 |

- Missing days match exactly. Sample-cell ratios for 2041–70 and 2071–2100 agree within 0.012.
- A few percent of days differ more (99th percentile 0.24–0.30 in logit). The likely cause is the random treatment of near-zero rain in QDM, which uses different random numbers here [Likely].

## B4. Members, grids, calendars, units, windows
- **Checked on the traced models:** file coordinates equal the project grid, each file holds its own year, units are K, %, kg m-2 s-1 and m s-1. NorESM2-MM and TaiESM1 use a 365-day calendar, CNRM-ESM2-1 a standard one. Day-of-year handling reproduces the stored risk in both cases.
- **Checked:** the warming-level rows used belong to the member in the configuration (CNRM-ESM2-1 is r1i1p1f2), one row per model, scenario and level.
- **Read:** GFDL-CM4 is on grid `gr1`, as the rules require (`hard_filters_v1`). The futures audit lists 31,390 days (365-day calendar) and no problems in the rows inspected.
- **File counts (checked):** 430 per scenario, region and model, 6,880 in total. Ledger: 18.91 GB.

## B5. TaiESM1 (checked)
`taiesm1_check.py`
- Southeast free whole-year ratio, 2041–70, ssp585: ×1.86, or ×1.69 without its three highest years. Every other model is ×1.09–1.32. All cells rise; latitude bands run from ×1.68 to ×1.98.
- Raw May–September means, 2010–14 against the 2060s (ssp585): maximum temperature 32.1 to 37.1 °C, relative humidity 80.6 to 72.0 %, rain 3.90 to 3.27 mm/day. The signal is in the source files.
- First future decade (2015–24) against 1993–2014: ×1.53 (ssp585) and ×1.32 (ssp245); the other models span ×0.83–1.43. High, but the raw files are also hotter and drier then, so I don't read it as a join error [Likely].
- Values above 56.7 °C: 36 (ssp245) and 413 (ssp585), between 29.6 and 36.9° N, highest 61.8 °C (July 2097). These match `cleaning_counts.csv`.

## B6. Question 2 (checked)
`question2_sign.py <outdir>`. Southeast, +2 °C, one vote per model.

| Quantity | Up | Sign test, two-sided | Mean (90 % interval) |
|---|---|---|---|
| Fire season, free, hybrid | 7 of 10 | 0.34 | ×1.03 (0.98–1.08) |
| same, QDM | 4 of 10 | 0.75 | ×0.99 (0.93–1.04) |
| same, MBCn | 9 of 10 | 0.02 | ×1.06 (1.02–1.11) |
| Fire season, constrained, hybrid | 10 of 10 | 0.002 | ×1.15 (1.10–1.21) |
| Whole year, free, hybrid | 9 of 10 | 0.02 | ×1.13 (1.08–1.19) |

- These tests treat the models as independent, which flatters the evidence.
- **Natural variability:** detrended year-to-year SD over 1993–2020, scaled to a 20-year mean against a 28-year baseline: 8–15 % by model.
- **IPCC AR6 approach:** a change is called robust when at least 66 % of models exceed a variability threshold *and* at least 80 % agree on sign. Under 66 % is "no change or no robust change". I approximated the threshold as √(2/20) × 1.645 × SD from the 1993–2020 baseline. In this result 3 of 10 models have even one run beyond it, so it falls in the "no robust change" class. In the constrained model 6 of 10 do, still short of 66 %, so "all ten agree" is the right claim there, not "robust" in the IPCC sense.
- I read the AR6 rule as search extracts of the captions to Figures 10.14 and 10.15; the pages themselves refused access.
- **How the 80 % line behaves:** if 80 % of all possible models truly pointed up, 8 or more of 10 would show it 68 % of the time. Missing the line is not proof of no change.

## B7. Tests and process
- `pytest`: 207 passed.
- `git diff 6e50305 HEAD -- docs/analysis/m13_model_selection.md`: only the "Still to build" section changed. Commit dates can't prove by themselves that rules came first.
- Read: the rebuilt fire model matches the stored risk with zero difference (`fire_model_check_v1`).

## Not checked
- The warming-level windows of the new models against the online source, because downloads were not allowed. The design check of 2026-12-25 read the source and reported matching reach and members.
- The hybrid and MBCn algorithms from scratch, and the old six models from raw files (most of their future files aren't on this machine).
- Per-cell agreement maps, most screening statistics and the private-dataset backups.
- The acres and duration weights of the strain index were taken from the project's yearly tables.
- Whether published studies report the same strong Southeast summer drying in TaiESM1; a short search found none.
