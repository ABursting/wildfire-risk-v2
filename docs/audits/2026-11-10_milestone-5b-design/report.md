# Design check: Milestone 5b (strain index) and Milestone 6's climate-model choice
- **Audit type:** design check (reading, literature, two small toy checks; no pipeline run).
- **Date:** 2026-11-10. **Reviewer:** independent AI agent; I didn't build any of this work.
- **Scope:** branch `milestone-5b-prep` (commit 21fee5e): `docs/STRAIN_INDEX.md`, `src/wildfire/strain.py`, `src/wildfire/containment.py`, `scripts/strain_prep.py`, `tests/test_strain.py`, the `strain_index` config block, the `strain_prep_v*` outputs, owner decisions M/N/O; and `PLAN.md` Milestone 6.
- **Step 0:** matches the audit planned in `PLAN.md` (design check before 5b runs and before more climate models are downloaded). Timing note: the results audit of Milestones 4–5a is still ☐. 5b reads 5a's files, so run 5b only after that audit.

> Saved by the building agent: the reviewer's tools could not write files. The text is the reviewer's own; only the "as listed above" pointers were replaced by the findings they pointed to. The reviewer's scripts are in `scripts/`.

## Part A: for the owner

### Verdict
The 5b preparation is careful and mostly sound:
- The Preparedness Level series, containment recovery and unit (PSA) assignment hold up in my spot checks.
- The index code does what the doc says.
- 5a's files already fit the reader.

Four design gaps should be fixed before running, because each is cheap now and expensive later:
- the hindcast's fire model (finding 1);
- the model-realism flag rule (finding 2);
- the missing "validated" rule (finding 3);
- the weights' tilt toward valley grass starts (finding 4).

The Milestone 6 plan is one line and needs a written selection rule before any download.

- **5b: go with changes**, after the 5a results audit and the owner's QDM/MBCn choice.
- **Milestone 6: go with changes.**

### Findings
1. **High · Certain (mismatch), Likely (effect size).** The hindcast used for validation comes from a different fire model than the projections.
   - The plan builds the hindcast from the Milestone 4 model, trained on 1992–2014. The projections use a model refit on 1992–2024. In the Southeast the projection model also adds green-up (decision K), and the hindcast names no temperature version (decision J).
   - So "validated" would describe a different model from the one behind the projections. If someone scores the hindcast with the refit model instead, the primary test years 2015–2024 become training years while the doc still calls them unseen.
   - Test 6.3 compares climate-model runs (refit model) with the hindcast (Milestone 4 model), so a model difference would look like a climate-model fault.
   - **What a professional would do:** two hindcasts. One uses the projection setup (same inputs) trained on 1992–2014 only, in both temperature versions, for tests 6.1/6.2. The other uses the all-years refit, for 6.3. Record the choice as a dated change before any results are seen.
2. **Medium · Certain (toy simulation).** The "unrealistic climate model" flag (§6.3) would flag most perfect models.
   - It compares a model's value only with the hindcast's year-to-year noise and ignores the model's own noise.
   - In simulation, a model exactly as realistic as the hindcast is flagged on one statistic about 29 % of the time, and on at least one of the four 54–76 % of the time.
   - The plan also doesn't say what happens if most models are flagged. 5a already found 5 of 6 models cluster their worst days more than observed weather.
   - **What a professional would do:** build the interval for the model-minus-hindcast difference, and pre-state the outcome if most models are flagged.
3. **Medium · Certain.** No rule says which results earn "validated".
   - Each region has about 20 graded statistics (3 tests × 3 containment fills × index and plain count × 3 smoothing windows), so one may pass by chance and get quoted.
   - **What a professional would do, written now:** California is "validated" only if both the daily Preparedness Level test and the daily active-fires test are validated, with the fires test holding under all three fills. The Southeast is judged on the active-fires test alone.
4. **Medium · Certain for one climate model, Likely in general.** The weights favour valley and foothill areas over the mountain units that actually tie up firefighting resources.
   - The code weights each unit by expected ≥ 100-acre starts. On one baseline slice (ACCESS-CM2, 1992–2020):
     - **Deserts:** 24 % of cells get 5.9 % of the weight, which is what decision N intended.
     - **Mountains:** the four Sierra / northwest mountain units hold 55 % of observed ≥ 1,000-acre fire-days but get 18.5 % of the weight.
     - **Central Valley:** 8.4 % of the weight against 0.6 % of fire-days.
     - Rank correlation between weight and observed fire-days across the 26 units is 0.67; linear correlation is 0.37.
   - This follows from projecting starts only (decision L): many short grass fires start in the valley, while long timber fires burn in the mountains.
   - **Options for the owner:**
     - (a) keep the current weights and say they count starts, not firefighting demand;
     - (b) multiply each weight by the unit's typical 1992–2014 fire duration, which isn't circular because validation uses 2015–2024;
     - (c) report both.

     I'd lean to (c) with (b) as the headline, but it's the owner's call.
5. **Low · Certain (one model per region).** About 75 % of the index's high days are the same days the region's total expected starts are in their top 5 %, in both regions. Report that total next to the index, and present the plain count of extreme units as the "how many places at once" measure.
6. **Low · Certain.** Small implementation points:
   - **(a)** Risk is missing before May 1992, and the code turns all-missing days into zero load, so they enter the baseline and per-year summaries. Drop them explicitly.
   - **(b)** 2021–2024 sit in the primary test window but rely entirely on filled containment dates.
   - **(c)** Southeast high days fall mostly in February–April (only 4 of 29 years have both spring and autumn high days), so season length works now. It could jump if autumn grows; also report high days by month.
7. **Medium · Likely.** Milestone 6's "choose by fire-weather skill" can't pick useful models on its own.
   - The cited paper (Gallo et al. 2023, GMD 16:3103) ranks raw climate models at 2° resolution. Its top three are GFDL-CM4, ACCESS-CM2 and MRI-ESM2-0, and two of those are already in the six. It says to avoid the INM models, IPSL-CM6A-LR and MPI-ESM-1-2-HAM. It doesn't evaluate bias-corrected data.
   - **Proposed rule, written before downloading:**
     1. Hard filters: all five variables for historical, ssp245 and ssp585; not on the "poor" list; no near-duplicates of the current six.
     2. Screen on historical runs only (~0.4 GB per model for both regions) with the project's own after-correction checks.
     3. Choose 3–5 that pass while keeping the spread of projected change.
     4. Then download the futures (~3 GB per model, ~15 GB total, inside the 20 GB budget).
     5. Pre-state the ensemble rules: one vote per climate model (the +4 °C result currently rests on 3 runs from fast-warming models); a sign-agreement threshold such as ≥ 80 %; and how much of the spread comes from the climate model, the fire model and the scenario.

### What's done well
- The validation was written before any risk series existed and is frank about what it can't show.
- Containment dates were recovered through published ID links, with a fix for incident reports dating long federal fires weeks early.
- My spot checks matched the published numbers: 12,054 Preparedness Level days, 37,566 California fire-days and 14,178 Southeast fire-days (central fill).
- The high-day rule isn't degenerate: exactly 5.0 % of baseline days, more than 1,300 distinct index values.
- 5a's files already match the 5b reader's expected layout.
- Owner decisions M, N and O were genuine choices with options.

### Go / go with changes / stop
- **5b: go with changes.** After the 5a results audit and the QDM/MBCn choice, settle findings 1–4 before producing the hindcast, and record them as dated changes made before any results. Findings 5–6 can be handled during the run.
- **Milestone 6: go with changes.** Approve a written selection and ensemble rule first, then screen on historical runs before downloading futures.

### Process checklist
- **Self-designed checks:** the building agent designed the checks; the owner amended them (N) and added grades (O). The Preparedness Level and fire tests can fail; the 6.3 flag almost can't come out clean (finding 2).
- **Timing:** I found no decision changed after its results were seen (Likely). My own toy runs touched only a climate-model baseline slice, never observed weather, Preparedness Levels or fires.
- **Departures from `PLAN.md`:** the switch to a weighted headline is recorded in the changelog with who decided. The hindcast-model choice isn't recorded and should be.
- **Owner decisions:** M and O came with options and a recommendation; N was the owner's own. The starts-versus-demand side of N (finding 4) wasn't visible when it was decided, so it deserves a second look.

**Comparison with the agent's own notes (`docs/AI_PROCESS.md`, read after my findings were written):** none of findings 1–4 is raised there. The notes say "a few units dominate". On my slice, California's effective number of units is 16.5 of 26 (Southeast 23.9 of 44), so the weights are spread fairly widely. The real issue is which units get them.

## Part B: technical appendix
**B1. Hindcast vs projection model (finding 1).**
- `STRAIN_INDEX.md:285` says the hindcast is "the Milestone 4 model scored on the existing gridMET features"; `STRAIN_INDEX.md:319` says 2015–2024 were "never fitted on".
- `config/default.yaml:234–237` (main checkout) sets `training_years: [1992, 2024]` for projections.
- The Southeast file's attribute reads `fire_model: HGB main_gsi inputs, refit on 1992-2024, raw scores`.
- `PROJECTIONS.md` (binned residuals) shows 5a already has 1992–2014 fits.

**B2. Flag-rule simulation (finding 2; `scripts/flag_rule_toy.py`, synthetic data, under 1 minute).**
- Setup: 23 years of skewed values; the model drawn from the same distribution as the hindcast; the hindcast's 90 % year-block bootstrap interval of the mean; 2,000 simulations.
- Results (correlation between the four statistics: flagged on one statistic / flagged on at least one):
  - ρ = 0: 30 % / 76 %
  - ρ = 0.5: 29 % / 68 %
  - ρ = 0.8: 28 % / 54 %
- The theoretical value for one statistic is P(|Z| > 1.645/√2) ≈ 25 %.

**B3. Verdict aggregation (finding 3).** §6 (lines 294–304) and `strain.validation_verdict` work per statistic only. No config key or doc section defines an overall verdict per region.

**B4. Slice runs (findings 4–6; `scripts/slice_check.py <prep> <main> [weights]`).**
- Input: `risk_ACCESS-CM2_ssp245_qdm_tfree.nc`, 1992-05-01 to 2020-12-31 only (10,472 days), run through the prep branch's own `strain.strain_index` with settings 95 / 0.95 / [0.1, 0.9]. All cells matched a unit.

| | California | Southeast |
|---|---|---|
| Effective number of units (of total) | 16.5 of 26 | 23.9 of 44 |
| Top-3 weight share | 0.28 (South Coast, Sac Valley, Central Valley) | 0.23 |
| High-day threshold; realised baseline share | 0.328; 0.050 | 0.290; 0.050 |
| Days with any extreme unit | 26.4 % | 34.8 % |
| High days that are also regional-total top-5 % days (Jaccard) | 453/524 (0.76) | 448/524 (0.75) |
| Spearman(index, regional total) | 0.71 | 0.78 |
| Plain-count threshold; realised share | 8 units; 0.060 | 13 units; 0.051 |
| High days by month | Jun 103, Jul 177, Aug 131 | Feb 92, Mar 235, Apr 87 |
| Core season span, median (10th–90th %) | 68.5 d (24–118) | 58 d (21–120) |
| Years with high days in both spring and autumn | 7/29 | 4/29 |

- **California weight vs observed share of ≥ 1,000-acre fire-days** (1992–2020, central fill):

| Unit | Weight | Observed fire-day share |
|---|---|---|
| South Coast | 0.104 | 0.057 |
| Sac Valley | 0.097 | 0.036 |
| Central Valley | 0.084 | 0.006 |
| Sierra Foothills | 0.080 | 0.028 |
| Northwestern Mtn | 0.063 | 0.238 |
| Northern Sierras | 0.056 | 0.097 |
| Southern Sierra | 0.045 | 0.120 |
| Central Sierra | 0.021 | 0.099 |
| Five deserts (24 % of cells) | 0.059 | 0.016 |

  Across the 26 units: Spearman 0.67, Pearson 0.37. Each weight is close to the unit's share of mean load over all days.
- **Missing days (finding 6a):** `unit_expected_starts` uses `np.nansum`, so an all-missing day gets zero load. The 5a files are missing 1991-01-01 to 1992-04-30. Certain, from reading the code; my slice started after that period.
- **Reader:** the 5a file encoding (int16, scale 0.0005, fill −32768, dims (time, cell), per-cell lat/lon) matches `strain.read_daily_risk`.

**B5. Spot checks.** Region totals in `strain_prep_v2/simultaneous_fires_daily.csv` (drop / central / high fills):
- California: 28,484 / 37,566 / 46,890
- Southeast: 10,418 / 14,178 / 18,269

These match `containment_sensitivity.csv`. `pl_daily.csv` has 12,054 rows.

**B6. Milestone 6.**
- **Gallo et al. 2023**, GMD 16:3103–3122 (read 2026-11-10): 16 raw CMIP6 models, regridded to 2°, against ERA5 for 1980–2014; Canadian fire-weather index components; 14 GFED fire regions. Best: GFDL-CM4, ACCESS-CM2, MRI-ESM2-0. Consistently poor: INM, MPI-ESM-1-2-HAM, IPSL-CM6A-LR. No bias-corrected data evaluated.
- **NEX-GDDP S3 listing (2026-11-10):** members exist for GFDL-CM4, GFDL-ESM4, NorESM2-MM, CNRM-ESM2-1 (f2), TaiESM1, UKESM1-0-LL (f2) and CanESM5. The ssp245 variables for GFDL-CM4, GFDL-ESM4 and NorESM2-MM include hurs, pr, sfcWind, tasmax and tasmin. Historical/ssp585 variables were not listed (Likely present).
- **Sizes:** `DATA_DECISIONS.md` gives 3.4 GB per model (both regions, all periods) and 2.5 GB for six models' historical runs.
- **Further literature**, cited from memory and not re-checked: Knutti et al. 2013 (GRL; model genealogy), McSweeney et al. 2015 (Clim. Dyn.; selecting models while keeping spread), Brunner et al. 2020 (ESD; weighting models by skill and independence).
