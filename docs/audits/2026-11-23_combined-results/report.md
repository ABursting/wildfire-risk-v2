# Combined results and public-claims audit: Milestones 5b–6 and the public text

**Saved by the building agent:** the reviewer ran as a subagent and couldn't write files. This report and the scripts in Part B.5 are its output, verbatim. They go under `docs/audits/2026-11-23_combined-results/` (`report.md`, `scripts/`).

- **Audit type:** results audit (with the public-claims check folded in, as `PLAN.md` asks).
- **Scope:**
  - Milestone 6: the Southeast hybrid, ensemble, spread and time of emergence.
  - Milestone 5b results: the strain index and its validation, never results-audited before. The owner's 2026-11-18 note folds them in here.
  - The public text: `README.md`, `docs/ENSEMBLE.md`, `docs/STRAIN_INDEX.md` §8, the Southeast parts of `docs/PROJECTIONS.md`, `site/*.html`, `site/app.js` and `site/data/*.json`, checked against `data/published/`.
  - Branch `main` at 03e1727.
- **Step 0 outcome: matched.** `PLAN.md` plans the "combined results and public-claims audit" for exactly this point: after Milestone 6 and before the website shows numbers. Its outputs are about to go public, which calls for a results audit. Previous audits: 2026-11-10 (results audit, Milestones 4–5a) and 2026-11-18 (design check of the hybrid).
- **Independence:** findings were written before any agent notes were read. The planned look at `docs/AI_PROCESS.md` afterwards was **not done**: the session's permission system blocked it. So this report has no comparison with the building agent's own notes.
- **Compute used:** reading the tables, plus five small read-only scripts (each under ~10 min). Nothing was downloaded, no project file was changed, and no job was left running.

---

# Part A: for the owner

## Verdict
The published numbers are right. Almost every figure in the README, `ENSEMBLE.md`, `STRAIN_INDEX.md` §8 and the website matches the tables to within rounding.
- I recomputed the ensemble medians and the time-of-emergence maps independently. Emergence matched cell for cell in both regions.
- The hybrid is built as designed, and its checks support making it the Southeast's main input.

The problems are in what some claims say, not in the arithmetic. The most serious: the Southeast strain index is labelled "validated", but it was tested only on February–April and October–November days. Most of the projected increase in high-strain days falls in May–September, where the same test shows only a weak link (my check, done after seeing the results). Three smaller issues would change wording or a few numbers before publication:
- an incomplete 1992 inflates the Southeast's ratios by 0.03–0.05;
- the emergence wording is stronger than the 1-standard-deviation threshold supports;
- one reading of the uncertainty split is wrong.

## Findings, most serious first

### 1. The Southeast "validated" label doesn't cover the months where most of the projected change happens
**Severity:** Medium-High. **Confidence:** Certain for the numbers, Likely for what they imply.
- **What it is:**
  - The validation test correlates the daily index with the number of large fires burning (both as departures from normal for the date). By design it uses fire-season days only: Feb–Apr and Oct–Nov.
  - With the hybrid, 63 % (constrained) to 78 % (temperature-free) of the late-century high-emissions increase in high-strain days falls outside those months, mostly in May–June.
  - I re-ran the project's own test on May–September days of 2015–2024:
    - ρ = 0.19–0.20 (90 % interval 0.06–0.35), which the project's bands grade **weak**;
    - against 0.43–0.47 in the validated months;
    - large fires are just as common in May–Sep (1.5 burning per day on average), so this isn't for lack of fires.
- **Why it matters:**
  - The README and the website say "validated" without this qualifier.
  - On the website, the word sits right beside a monthly chart whose biggest new bars are May and June.
  - A reader will assume the validation covers the projected increase. Mostly it doesn't.
- **What a professional would do:**
  - Qualify the label wherever it appears, for example: "validated for Feb–Apr and Oct–Nov; only weakly related to fires in May–Sep (exploratory check)".
  - Optionally, write a summer test in advance and check it on unseen data (e.g. 2025), as already planned for California.
  - My May–Sep check was done after seeing the results, so it can't change the pre-stated verdict. It does change what the verdict can honestly be said to cover.

### 2. An incomplete 1992 inflates every Southeast ratio
**Severity:** Medium. **Confidence:** Certain.
- **What it is:**
  - The Southeast's 1992 "fire-season mean" covers only Oct–Nov, because Feb–Apr 1992 is missing. That year's value is only 0.21–0.23 of a normal year's, yet it counts as one of the 29 baseline years.
  - This lowers the baseline, so every future ratio comes out too high. Dropping 1992 (hybrid, one vote per model):

    | | Published | Without 1992 |
    |---|---|---|
    | +2 °C fire season, temperature free | ×1.063 | ×1.037 |
    | +2 °C fire season, constrained | ×1.185 | ×1.154 |
    | Late century, high emissions, fire season (free / constrained) | ×1.34 / ×1.68 | ×1.30 / ×1.63 |
    | Whole year (all windows) | | 0.02 lower |
    | Cells emerged by 2090 (constrained, high emissions) | 51 % | 48 % |
  - California's fire season (Jun–Oct) is complete in 1992, and its emergence moves by under 1.5 points.
- **Why it matters:** audit finding 4.7 recorded this as Low and "documented", without sizing it. It turns out to be about 40 % of the temperature-free model's headline increase at +2 °C (×1.06). That is new evidence that reopens 4.7.
- **What a professional would do:** start the Southeast baseline in 1993 (or use day-weighted means), rerun the summaries (cheap: yearly tables only), and update the numbers. Alternatively, state the bias next to the numbers.

### 3. "Clearly leaves today's range" is stronger than the threshold behind it
**Severity:** Medium. **Confidence:** Certain.
- **What it is:**
  - Emergence means the 21-year average rises by **one** year-to-year standard deviation.
  - At that point, roughly half of individual years still fall inside today's ±1 SD band.
  - Public wording goes further:
    - the README: "left today's year-to-year range for good";
    - the website legend: "clearly leaves today's range".
  - With the stricter 2-SD threshold (computed and reported in `ENSEMBLE.md`, but not on the site or in the README):
    - California's share by 2090 under high emissions falls from 61–89 % to 28–53 %;
    - the Southeast's falls from 10–51 % to 1–3 %.
- **Why it matters:** the climate literature commonly calls S/N > 1 "unusual" and > 2 "unfamiliar". The text implies the second.
- **What a professional would do:** reword (e.g. "the 21-year average has risen by more than a typical year-to-year swing") and show the 2-SD numbers next to the headline, especially for the Southeast.

### 4. "Where the spread comes from": most of the leftover share is natural variability, not fire models disagreeing
**Severity:** Medium. **Confidence:** Certain for the decomposition, Likely for the reading.
- **What it is:**
  - `ENSEMBLE.md` says the Southeast's mid-century spread is "mostly interactions: the fire models disagree differently for each climate model". Splitting that 51 % shows otherwise:
    - **43 points are climate model × scenario;**
    - only 6 are climate model × fire model.
  - At +2 °C, climate model × scenario is 21–23 % in both regions. At a fixed warming level, the two scenario runs of one climate model are mostly two independent 20-year samples of weather. So this share is chiefly natural (internal) variability. Example: FGOALS-g3 at +2 °C gives ×1.28 under one scenario and ×1.03 under the other.
  - The "climate model" share also contains part of that noise.
- **Why it matters:** the uncertainty story the public reads ("which climate model you use matters most", "the climate model is the Southeast's largest uncertainty") partly reflects the luck of 20–30 years of weather, which no choice of model can remove.
- **What a professional would do:** relabel the leftover as "interactions and natural variability", correct the mid-century sentence, and optionally estimate the noise directly (as 5a did with year resampling).

### 5. The website's Southeast maps show only the measure that hides the seasonal shift
**Severity:** Medium. **Confidence:** Certain.
- **What it is:** the Southeast maps, the "Region at a glance" panel and the place charts all use the Feb–Apr / Oct–Nov fire-season ratio.
  - At +2 °C (temperature free) that shows ×1.06, while the whole year rises ×1.15.
  - Audit finding 4.1 (High) was about exactly this.
  - The README and `ENSEMBLE.md` show both measures. The website shows only the fire-season one; the methods page explains the shift in words.
- **What a professional would do:** add the whole-year ratio to the Southeast panel (and ideally as a map layer), or put a one-line note in the Southeast legend.

### 6. The hybrid becoming the Southeast's main input is supported, with four caveats
**Severity:** Low-Medium. **Confidence:** Certain.

**What was done right:**
- The hybrid code matches the revised design:
  - 3-month fitting windows;
  - rain identical to QDM;
  - the 30-day minimum group (24 of 48,048 groups skipped, and reported);
  - impossible days reported (≤ 0.025 %).
- The "pooled" variant was chosen by the pre-stated rule before any check result. QDM overstates how much drier dry days are than wet days by 32–92 % in all six models.
- Every check matches its pre-stated form, and the result table is reproduced by the published files.
- The check run reproduces 5a's MBCn and the projection run's hybrid historical risk to within 0.15 %.

**The caveats:**
- **(a) Check D couldn't fail as run.** With the stage-1 baseline, all three methods scored 0 of 12 flags.
  - Under 5b's full setup, the hybrid gets **2 of 12**, exactly at the limit. QDM gets 1 and MBCn 4.
  - Test 6.3 requires flagged models to be named wherever results appear (MRI-ESM2-0 temperature-free; MIROC6 constrained). They aren't named.
- **(b) P1 and P2 passed automatically,** because MBCn showed no loss in the fire season. So the design check's concern (finding 5.2) was never tested in summer. Summer is where the projected change is, and there the hybrid lowers day-to-day VPD persistence by up to 0.05 against QDM, which already matched gridMET (0.79 vs 0.78). This is disclosed in the design document but not in the public text.
- **(c) All checks are in-sample (1992–2014, the calibration period).** Check B (restoring the heat–dry-air link) was close to certain to pass by construction. A split-sample test would be the professional addition.
- **(d) "Its historical risk level is the closest of the three to gridMET-driven risk"** (`CHANGELOG.md`) holds for the temperature-free model only:
  - temperature free: hybrid 0.086 vs QDM 0.122;
  - constrained: QDM is closer (0.080 vs 0.110).
  - In 4 of 6 models, the hybrid's historical clustering (cells extreme at once on average, 68–113) is below gridMET's 98, where QDM tends to overshoot.

**What a professional would do:** keep the decision, and disclose (a), (b) and (d) in `ENSEMBLE.md` and on the methods page.

### 7. Small mismatches between the text and the tables
**Severity:** Low. **Confidence:** Certain.
- **`STRAIN_INDEX.md` §8:**
  - Southeast: "graded strong … for all weightings", but 5 of 24 primary rows are moderate (all with the low containment fill).
  - Southeast in-sample ρ is 0.40–0.46, not 0.40–0.44.
  - California: "every interval includes zero", but 2 of 24 don't (constrained, duration weighting; still weak).
  - California's annual PL link is understated: the duration and acres weightings give 0.45–0.63, strong, with intervals above zero. The verdict is unaffected.
  - California's PL AUC gain is −0.05 to −0.08, not −0.06 to −0.08.
- **`ENSEMBLE.md`:**
  - "MBCn within 0.03 throughout": the constrained +4 °C differs by 0.038.
  - "Models agree on an increase in every window" for Southeast strain holds for the starts weighting only. Acres and duration reach 4 of 6 at +2 °C (temperature free).
- **README:** "All six climate models agree … at every warming level", but +4 °C has 3 models.
- **Stale sections:** `STRAIN_INDEX.md` §8 (item 3) and `PROJECTIONS.md` (problem 6, Southeast section) still say QDM is the Southeast's main input and the hybrid is deferred. The README points readers to `PROJECTIONS.md` for "the full list" of limits.

### 8. The stated limits are mostly honest, but a few public sentences overstate
**Severity:** Low-Medium. **Confidence:** Certain.
- **README: "The width of every range comes mostly from one modelling assumption" (the dry-spell safeguards).** Milestone 6 shows that for calendar-date windows, and for the Southeast at +2 °C, the climate model is the larger share. The safeguards explain the gap between the two fire models, not every range.
- **Methods page: "trained on 1992–2024 … Validated on years it never saw."** The model behind the projections is the all-years refit. The unseen-year validation was of the 1992–2014 fit.
- **The direction of possible error is one-sided in public.** The README and the site say high-warming increases are "probably understated" (trees can't extrapolate). They don't add, as `PROJECTIONS.md` does, that the upper (constrained) end may be too high (residual tilt; the truth is probably between with and without the safeguards).
- **Overgeneralised process claims:**
  - "Every stage was audited by independent reviewer agents; pass/fail rules were written before results were seen". The website and replays weren't audited, and finding 4.6 lists choices made after results.
  - "Rank correlation 0.39–0.47 in years the model never saw": 2015–2019 were used for tuning.
- **California's strain note leads with a post-hoc anecdote** ("caught the ignition bursts of 2008 and 2020"). The systematic figure is more informative: the index is high on 28 % of the 200 days with the most fires burning.

### 9. Process
**Severity:** Low. **Confidence:** Certain unless marked.
- **Self-designed checks:** the hybrid checks were written by the building agent, then tightened by the design check and confirmed by the owner. C, P1, P2 and E could have failed; B and (as it turned out) D effectively couldn't.
- **Timing:**
  - The hybrid checks script changed only to fix a missing-value bug before any result (commit fcd6414 precedes f70c862). Sound.
  - The ensemble rules (81c26ed) were committed 2 minutes before the results commit (e726a55). Git can't prove the rules came first [Guessing], and the rules file was never changed afterwards.
- **Departures not recorded:**
  - The +2 °C spread split includes a scenario factor, which the rules reserved for period windows (minor).
  - The website (Milestone 9) and replays (Milestone 10) were built before this audit, against `PLAN.md`'s order, with no `CHANGELOG.md` entry; `PLAN.md` still marks both ☐. They're unpublished, so no harm yet.
- **Owner decisions:** the hybrid's outcome table was a genuine owner choice, made before results.

## What's done well
- **Numbers trace to tables.** I found no material discrepancy between the public numbers and the published tables. The site's JSON matches the tables exactly (ensemble medians and ranges, agreement dots, emergence years, strain calendar, the validated flag).
- **Independent recomputation agrees:**
  - ensemble medians match exactly;
  - emergence maps match on 100 % of cells for every version and scenario in both regions.
- **Rules were followed** as pre-stated: one vote per model, 5-of-6 agreement, the "few runs" flag at +4 °C, the ≥ 4-of-6 emergence rule.
- **California's "not validated as resource strain" label** is applied consistently in the README, `ENSEMBLE.md` and the website. It is supported: both required tests fail.
- **The hybrid is careful work:** staged download, rules confirmed before running, side effects (summer persistence, impossible days) reported rather than hidden.

---

# Part B: technical appendix

## B.1 Q1: text vs tables
Sources: `data/published/<region>/milestone6/milestone6_v1/{ensemble_risk,ensemble_strain,spread_shares,emergence_summary}.csv`, `cell_agreement.csv.gz`, and `milestone5b_v1/{validation,verdict,ensemble_summary,high_days_by_month*,realism*}.csv`.

**`ENSEMBLE.md`, California (QDM).** Every cell of the risk table matches, for example:
- +2 °C free 1.191 (1.087–1.241); constrained 1.317 (1.216–1.474);
- +4 °C 1.394 (1.281–1.630) and 1.667 (1.631–1.992);
- late century 1.183 / 1.351 and 1.370 / 1.674.

The rest of the California section:
- **Agreement:** constrained 96.7–100 % of cells; free 78.1–90.5 %; median below 1 in 2.5–10.1 % of cells. ✓
- **Spread:** +2 °C 0.259 / 0.404 / 0.029 / 0.308; mid-century 0.449 / 0.298 / 0.120 / 0.132; late 0.430 / 0.256 / 0.222 / 0.091. ✓
- **Emergence:** 3.6 / 22.5 / 24.3 / 61.0 % (free); 17.6 / 44.9 / 44.0 / 89.4 % (constrained); 2 SD 28.5 / 52.8 %; risk-weighted 43.4 / 82.8 %. ✓
- **Strain (starts):** +16.8 / +24.6; late ssp585 +33.0 / +59.0; every share_same_sign = 1. ✓
- **"MBCn within 0.03":** the largest gap is 0.038 (constrained, +4 °C) ✗ (trivial).

**`ENSEMBLE.md`, Southeast (hybrid).** All risk cells match, for example:
- +2 °C 1.063 (0.869–1.148), whole year 1.152; 1.185 (1.053–1.360), whole year 1.262;
- late century 1.113 / 1.337, 1.276 / 1.686, 1.279 / 1.683, 1.436 / 2.023.

The rest of the Southeast section:
- **Method table at +2 °C:** QDM 0.995 / 1.175; MBCn 1.098 / 1.217. ✓
- **Agreement:** constrained 77.4–99.9 % (mid-century ssp245 57.1 %); free 23.7–84.2 %; +2 °C free decreases 20.6 %. ✓
- **Spread:** 0.393 / 0.275 / 0.000 / 0.332; 0.142 / 0.329 / 0.018 / 0.510; 0.322 / 0.274 / 0.282 / 0.122. ✓
- **Emergence:** 10.3 / 5.2 / 17.2 % and 51.3 / 38.5 / 66.1 %; ≤ 0.3 % by 2050; risk-weighted 8.4 / 47.0 %. ✓
- **Strain (starts):** +5.42 (−4.62 to 7.26); +11.01 (0.66 to 19.11); late +27.8 (6.4 to 58.8) and +46.2 (14.9 to 79.6); by-method values ✓. Realism flags 2 / 1 / 4 ✓, but the flagged models aren't named.

**README:**
- California ✓.
- Southeast ✓: 1.06–1.18; 1.15–1.26; 1.34–1.68; 1.69–2.02; 10–51 %; 23–29 days.
- "All six … every warming level": +4 °C has n = 3.

**`STRAIN_INDEX.md` §8:** the high-day table matches `ensemble_summary.csv` (QDM, starts) in every cell. Validation statements: see Part A, finding 7 (check_tables.py output (a)).

**Website:** `check_site_json.py`. The ensemble table, change layers and strain calendar differ by at most 0.0005 (rounding); agreement mismatches 0; emergence layers equal the rounded table values; `strain_validated` matches `verdict.csv`. Note: JSON rounding sends half-year medians (e.g. 2050.5) to the even year, so "by 2050" shares differ from the table by ≤ 0.3 points.

## B.2 Q2: hybrid
- **Code** (`src/wildfire/hybrid.py`) vs the revised design:
  - `_window` gives months m−1, m, m+1;
  - fitting uses the observed and historical days of the window within each wet/dry group; the target is month m (hist) and the block's month m;
  - the iterated values are de-standardised with the observed group's mean and SD before pooled ranking;
  - `pooled` reassigns the QDM values of all of month m's days by the merged rank (the design's pooled variant);
  - skips when any group has < 30 days;
  - rain is passed through untouched.
  - Config: `southeast.yaml` `pooled: true`; `default.yaml` `wet_mm` 1.0, `min_group` 30; 20 iterations.
- **`hybrid_contrast.csv`:**
  - QDM's dry-minus-wet VPD contrast is 0.268–0.389 against gridMET's 0.203 (relative +32 % to +92 %; median 0.69 > 0.25), so pooled.
  - The tmax relative differences are ill-conditioned: gridMET's contrast is only 0.37 °C. They didn't decide the choice.
- **`hybrid_checks.csv`** reproduces the design document's results table. `hybrid_weather_stats.csv`, summer VPD lag-1 (QDM → hybrid):

  | Model | QDM | Hybrid |
  |---|---|---|
  | ACCESS-CM2 | 0.789 | 0.780 |
  | MPI-ESM1-2-HR | 0.803 | 0.774 |
  | EC-Earth3 | 0.770 | 0.750 |
  | FGOALS-g3 | 0.762 | 0.733 |
  | MIROC6 | 0.747 | 0.711 |
  | MRI-ESM2-0 | 0.658 | 0.610 |
  | gridMET | 0.781 | |
- **Historical check (`historical_check*.csv`), median over models:**

  | | abs log season mean, free | abs log season mean, constrained | Mean extreme cells, free | Mean extreme cells, constrained |
  |---|---|---|---|---|
  | QDM | 0.122 | 0.080 | 117 | 87 |
  | Hybrid | 0.086 | 0.110 | 81 | 75 |
  | MBCn | 0.177 | 0.183 | 66 | 61 |
  | gridMET | | | 98 | 98 |
- **Check run vs 5a / projection files:** season-mean risk differs by −0.15 % to +0.07 % (MBCn), ±0.05 % (hybrid), ±0.015 % (QDM).
- **Realism on projected runs** (`realism_hybrid.csv`): MRI-ESM2-0 free and MIROC6 constrained, both core_span_days (50 vs 103 and 43 vs 87 days).

## B.3 Q3: ensemble, spread, emergence
- **Ensemble:** `check_1992_baseline.py` recomputes the hybrid's one-vote-per-model medians from `yearly_summary_hybrid.nc` and gets exactly the published values (1.063, 1.185, 1.337, 1.683, 1.152, 1.262, 1.686, 2.023). It then drops 1992 (Part A, finding 2). The 1992 season mean divided by the 1993–2020 mean is 0.214–0.229 per run.
- **Emergence:** `check_emergence.py` is an independent implementation (pandas centred rolling mean, own "stays above through 2090" logic, own median with "not emerged" counted as infinite). It matches 100 % of cells for 4 versions × scenarios in both regions.
  - Baseline 1993–2020: Southeast constrained ssp585 51.3 → 47.6 %; free 10.3 → 9.5 %. California changes ≤ 1.5 points.
  - Zone checks (Southeast, constrained, ssp585):
    - south Florida (< 27° N): 98 % emerged, median 2062;
    - peninsula: 95 %, 2072;
    - Gulf coast west of 89° W (< 31° N): 86 %, 2070;
    - 33–37° N band: 33 %, 2082.
  - These broadly support the "where first" text (`ENSEMBLE.md`'s "all cells, ~2065" uses a different zone outline).
- **Rule departures (minor):**
  - the +2 °C spread split includes scenario as a factor;
  - "share of baseline expected starts" is computed as the share of summed baseline raw risk (a reasonable proxy).
- **Spread** (`check_spread.py`, full two-way split; the three-way term is ≤ 0.01 everywhere):

  | | Model | Fire model | Scenario | Model × fire model | Model × scenario | Fire model × scenario |
  |---|---|---|---|---|---|---|
  | Southeast +2 °C | 0.39 | 0.27 | 0.00 | 0.11 | **0.21** | 0.00 |
  | Southeast mid-century | 0.14 | 0.33 | 0.02 | 0.06 | **0.43** | 0.01 |
  | California +2 °C | | | | | **0.23** | |
  | California mid-century | | | | | 0.09 | |

## B.4 Q4: strain validation
- **Verdicts** (`verdict.csv`): California all False, failing pl_daily and fires_daily under every fill; Southeast all True. Consistent with the rule in §6.4.
- **Primary-year statistics** (check_tables.py (a)):
  - California fires_daily 0.055–0.185, all weak, 2 of 24 intervals above 0;
  - Southeast 0.380–0.466, 19 strong and 5 moderate, 24 of 24 above 0;
  - Southeast pl_daily −0.55 (secondary by design).
- **Validation window:** `strain_run.validate` restricts fires_daily to `region.fire_season_months` (`strain_run.py` around line 250).
- **`check_se_validation_by_season.py`** (gridMET hindcast H, 7-day index, central fill, 2015–2024):

  | Fire model | Validated months | May–Sep | All months |
  |---|---|---|---|
  | Free | 0.466 (0.32–0.60) | 0.200 (0.08–0.35) | 0.359 |
  | Constrained | 0.433 (0.24–0.58) | 0.186 (0.06–0.33) | 0.334 |

  The validated-months values reproduce the published ones exactly.
- **Where the change falls** (check_tables.py (b)): share of the late-century increase in high days outside the validated months (hybrid):
  - constrained: ssp585 28.6 of 45.2 days (63 %); ssp245 10.9 of 15.8 days (69 %);
  - free: ssp585 19.1 of 24.4 days (78 %); ssp245 7.3 of a 6.9-day total, because the validated months fall slightly.

## B.5 Scripts (read-only; run from the repo root)

### scripts/check_tables.py
```python
"""Audit 2026-11-23, check 0: table lookups behind the text comparisons (no compute).
Read-only. Run from the repo root."""
import pandas as pd

P = "data/published"
# (a) strain validation grades, headline 7-day index, primary years
for r in ("california", "southeast"):
    v = pd.read_csv(f"{P}/{r}/milestone5b/milestone5b_v1/validation.csv")
    v = v[(v.smoothing_days == 7)]
    for t, yrs in (("fires_daily", "2015-2024"), ("fires_daily", "1992-2014 in-sample"), ("pl_daily", "1992-2024"), ("pl_annual", "1992-2024")):
        g = v[(v.test == t) & (v.years == yrs)]
        print(r, t, yrs, f"rho/gain {g.value.min():.3f}..{g.value.max():.3f}", "grades", g.grade.value_counts().to_dict(),
              "intervals excluding 0:", int((g.interval_low > 0).sum()), "of", len(g))
# (b) share of the projected increase in SE high days falling outside the validated months (hybrid)
d = pd.read_csv(f"{P}/southeast/milestone5b/milestone5b_v1/high_days_by_month_hybrid.csv")
for (ver, s), g in d.groupby(["version", "scenario"]):
    p = g.pivot_table(index="month", columns="window", values="high_days")
    ch = p.late_century - p.baseline
    print("SE hybrid", ver, s, f"late-century change {ch.sum():.1f} days; outside Feb-Apr/Oct-Nov {ch[~ch.index.isin([2,3,4,10,11])].sum():.1f}")
# (c) historical level and clustering vs gridMET-driven risk, by method and fire model (SE)
h = pd.concat([pd.read_csv(f"{P}/southeast/milestone5a/milestone5a_v1/historical_check.csv"),
               pd.read_csv(f"{P}/southeast/milestone5a/milestone5a_v1/historical_check_hybrid.csv")])
h = h[h.method.isin(["qdm", "mbcn", "hybrid"])]
print(h.groupby(["version", "method"])[["abslog_season_mean", "extreme_cells_mean"]].median().round(3))
# (d) realism flags on the projected runs (5b test 6.3)
for f in ("realism.csv", "realism_hybrid.csv"):
    re = pd.read_csv(f"{P}/southeast/milestone5b/milestone5b_v1/{f}")
    print(f, re[re.flagged == True][["climate_model", "method", "version", "statistic"]].to_string(index=False))  # noqa: E712
# (e) strain agreement by weighting at +2 C (SE hybrid)
e = pd.read_csv(f"{P}/southeast/milestone6/milestone6_v1/ensemble_strain.csv")
e = e[(e.method == "hybrid") & (e.quantity == "high_days_change") & (e.window == "GWL 2.0C")]
print(e[["version", "index_variant", "median", "min", "max", "share_same_sign", "models_agree"]].round(2).to_string(index=False))
```

### scripts/check_site_json.py
```python
"""Audit 2026-11-23, check 2: do the website data files (site/data/<region>.json) match the
published Milestone 5b/6 tables? Read-only. Run from the repo root."""
import json
import numpy as np
import pandas as pd

for region, method in (("california", "qdm"), ("southeast", "hybrid")):
    d = json.load(open(f"site/data/{region}.json"))
    pub = f"data/published/{region}"
    m6 = f"{pub}/milestone6/milestone6_v1"
    print(f"== {region}: json method={d['method']} (expected {method}); fire_season_months={d['fire_season_months']}")
    # region-wide ensemble
    ens = pd.read_csv(f"{m6}/ensemble_risk.csv")
    ens = ens[ens.method == method].set_index(["version", "quantity", "window", "window_scenario"])
    js = pd.DataFrame(d["summary"]["ensemble"]).set_index(["version", "quantity", "window", "window_scenario"])
    diff = (js[["median", "min", "max"]] - ens.loc[js.index, ["median", "min", "max"]]).abs().max().max()
    print("ensemble rows", len(js), "max abs diff", round(float(diff), 4))
    # per-cell change layers
    ag = pd.read_csv(f"{m6}/cell_agreement.csv.gz")
    ag = ag[ag.method == method]
    worst, worst_agree = 0.0, 0
    for (ver, win, scen), g in ag.groupby(["version", "window", "window_scenario"]):
        L = d["layers"][f"change|{ver}|{win}|{scen}"]
        g = g.sort_values("cell")
        r = np.array([np.nan if v is None else v for v in L["ratio"]])
        worst = max(worst, float(np.nanmax(np.abs(r - g.median_ratio.to_numpy()))))
        worst_agree += int((np.array(L["agree"]) != g.models_agree.to_numpy()).sum())
    print("change layers: max abs ratio diff", round(worst, 4), "agree mismatches", worst_agree)
    # emergence layers
    em = pd.read_csv(f"{m6}/emergence_cells.csv.gz")
    em = em[(em.method == method) & (em.threshold_sn == 1.0)]
    for (ver, scen), g in em.groupby(["version", "scenario"]):
        L = d["layers"][f"emergence|{ver}|{scen}"]
        y = np.array([np.nan if v is None else v for v in L["year"]])
        t = g.sort_values("cell").ensemble_year.to_numpy()
        same = np.allclose(np.nan_to_num(y, nan=-1), np.nan_to_num(np.round(t), nan=-1))
        print(f"emergence {ver} {scen}: matches={same}; share emerged by 2090 = {np.isfinite(y).mean():.3f}; "
              f"by 2050 = {np.mean(np.nan_to_num(y, nan=9999) <= 2050):.3f}; half-year medians in table = {int(np.sum(np.isfinite(t) & (t % 1 != 0)))}")
    # strain
    hb = pd.concat([pd.read_csv(f) for f in sorted(__import__('glob').glob(f"{pub}/milestone5b/milestone5b_v1/high_days_by_month*.csv"))])
    hb = hb[hb.method == method]
    sj = pd.DataFrame(d["summary"]["strain_by_month"])
    m = sj.merge(hb, on=["method", "version", "scenario", "window", "month"], suffixes=("_j", "_t"))
    print("strain_by_month rows", len(sj), "matched", len(m), "max abs diff", round(float((m.high_days_j - m.high_days_t).abs().max()), 3))
    v = pd.read_csv(f"{pub}/milestone5b/milestone5b_v1/verdict.csv")
    print("strain_validated json", d["summary"]["strain_validated"], "table (starts, all versions)", bool(v[v.weighting == "starts"].validated.all()))
```

### scripts/check_se_validation_by_season.py
```python
"""Audit 2026-11-23, check 1: is the Southeast strain index related to active large fires
outside the validated months (Feb-Apr, Oct-Nov)?

Re-runs the project's own test 6.2 (daily Spearman of day-of-year anomalies of the 7-day index
vs active >= 1,000-acre fires, year-block bootstrap 90 % interval) on the gridMET hindcast H,
for three month sets: the validated fire season, May-Sep (where most projected new high days
fall), and all months. Read-only: uses the project's functions and files, writes nothing.

Run from the repo root:  python <this file>
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "scripts")
sys.path.insert(0, "src")
from wildfire import strain as st, strain_run as sr  # noqa: E402
from wildfire.config import load_config  # noqa: E402
from strain_index import index_for  # noqa: E402

config = load_config("southeast")
fires = sr.fire_tables(config)
hdir = config["paths"]["processed"] / "milestone5b_v1"
rng = np.random.default_rng(0)
SETS = {"validated Feb-Apr,Oct-Nov": [2, 3, 4, 10, 11], "May-Sep": [5, 6, 7, 8, 9], "all months": list(range(1, 13))}
rows = []
for ver in ("tfree", "tcons"):
    res, _ = index_for(config, hdir / f"hindcast_H_{ver}.nc", fires, baseline=(1992, 2020))
    full = pd.date_range(res["index"].index.min(), res["index"].index.max())
    ix = sr.trailing(res["index"].reindex(full), 7)
    xa = sr.doy_climatology_anomaly(ix.dropna()).reindex(full)
    act = fires["active"]["central"].reindex(full)
    ya = sr.doy_climatology_anomaly(act.dropna()).reindex(full)
    for name, months in SETS.items():
        s = (full.year >= 2015) & (full.year <= 2024) & full.month.isin(months)
        f = pd.DataFrame({"year": full.year[s], "a": xa[s].to_numpy(), "b": ya[s].to_numpy()}).dropna()
        est, ci = sr.year_bootstrap(f, lambda g: sr._spearman(g.a, g.b), 2000, rng)
        rows.append({"version": ver, "months": name, "n_days": len(f), "rho": round(est, 3),
                     "ci_low": round(ci[0], 3), "ci_high": round(ci[1], 3),
                     "mean_active_fires": round(float(act[s].mean()), 2)})
print(pd.DataFrame(rows).to_string())
```

### scripts/check_emergence.py
```python
"""Audit 2026-11-23, check 3: independent recomputation of time of emergence (rules in
docs/analysis/m6_ensemble_rules.md) for one region and method, plus two sensitivities:
(a) the Southeast's 1992 fire-season value covers only Oct-Nov (Feb-Apr 1992 is missing);
    does it distort the baseline mean/SD? Recompute with a 1993-2020 baseline.
(b) the regional "where first" zone claims in ENSEMBLE.md.
Read-only. Run from the repo root:  python -W ignore <this file> southeast hybrid
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire import projections as pj  # noqa: E402
from wildfire.config import load_config  # noqa: E402

region, method = sys.argv[1], sys.argv[2]
config = load_config(region)
proc = config["paths"]["processed"] / "milestone5a_v1"
path = proc / ("yearly_summary.nc" if method == "qdm" else f"yearly_summary_{method}.nc")
runs = {(k[0], k[1], k[3]): (yrs, arr["risk_season_mean"].astype(float)) for k, yrs, arr in pj.load_yearly(path) if k[2] == method}
models = sorted({k[0] for k in runs})


def my_emergence(yrs, x, base, thr=1.0, win=21):
    b = (yrs >= base[0]) & (yrs <= base[1])
    mu, sd = np.nanmean(x[b], 0), np.nanstd(x[b], 0, ddof=1)
    rm = pd.DataFrame(x, index=yrs).rolling(win, center=True, min_periods=win).mean()
    sn = ((rm - mu) / sd).dropna(how="all")
    hit = sn >= thr
    out = np.full(x.shape[1], np.nan)
    for c in range(x.shape[1]):
        h = hit.iloc[:, c].to_numpy()
        if h[-1]:
            k = len(h) - 1
            while k > 0 and h[k - 1]:
                k -= 1
            out[c] = sn.index[k]
    return out, sn.index.min(), sn.index.max()


def ens(per):
    n = np.isfinite(per).sum(0)
    med = np.median(np.where(np.isfinite(per), per, np.inf), 0)
    return np.where((n >= 4) & np.isfinite(med), med, np.nan)


pub = pd.read_csv(f"data/published/{region}/milestone6/milestone6_v1/emergence_cells.csv.gz")
yrs0 = runs[(models[0], "ssp585", "tfree")][0]
print("years in yearly summary:", yrs0.min(), "-", yrs0.max())
if region == "southeast":
    x = runs[(models[0], "ssp585", "tfree")][1]
    print("1992 vs 1993-2020 mean fire-season risk (regional mean), first model:",
          np.nanmean(x[yrs0 == 1992]), np.nanmean(x[(yrs0 >= 1993) & (yrs0 <= 2020)]))
for ver in ("tfree", "tcons"):
    for scen in ("ssp245", "ssp585"):
        per, per93 = [], []
        for cm in models:
            yrs, x = runs[(cm, scen, ver)]
            e, y0, y1 = my_emergence(yrs, x, (1992, 2020))
            per.append(e)
            per93.append(my_emergence(yrs, x, (1993, 2020))[0])
        med, med93 = ens(np.array(per)), ens(np.array(per93))
        p = pub[(pub.method == method) & (pub.version == ver) & (pub.scenario == scen) & (pub.threshold_sn == 1.0)].sort_values("cell")
        t = p.ensemble_year.to_numpy()
        agree = np.mean((np.isnan(t) & np.isnan(med)) | (t == med))
        print(f"{ver} {scen}: S/N window years {y0}-{y1}; cells matching published = {agree:.4f}; "
              f"emerged by 2090: mine {np.isfinite(med).mean():.3f}, published {np.isfinite(t).mean():.3f}; "
              f"with 1993-2020 baseline {np.isfinite(med93).mean():.3f}; by 2050 {np.mean(np.nan_to_num(med, nan=9e9) <= 2050):.3f}")
        if region == "southeast" and ver == "tcons" and scen == "ssp585":
            lat, lon = p.lat.to_numpy(), p.lon.to_numpy()
            zones = {"Florida peninsula (lat<29.5, lon>-83.5)": (lat < 29.5) & (lon > -83.5),
                     "south Florida (lat<27)": (lat < 27) & (lon > -83.5),
                     "Gulf coast west of 89W (lat<31)": (lon < -89) & (lat < 31),
                     "northern band 33-37N": (lat >= 33) & (lat <= 37)}
            for z, m in zones.items():
                print(f"   {z}: cells {m.sum()}, emerged {np.isfinite(t[m]).mean():.2f}, median year {np.nanmedian(t[m]):.0f}")
```

### scripts/check_1992_baseline.py
```python
"""Audit 2026-11-23, check 4: effect of the Southeast's partial 1992 (fire-season mean from
Oct-Nov only, Feb-Apr 1992 missing) on the region-wide ratios. Recomputes the published
one-vote-per-model fire-season and whole-year ratios with the 1991-2020 baseline (as published)
and with 1992 dropped. Read-only. Run from the repo root."""
import sys
import warnings
import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from wildfire import projections as pj  # noqa: E402
from wildfire.config import load_config  # noqa: E402

warnings.simplefilter("ignore")
config = load_config("southeast")
gwl = pj.gwl_windows(config)
runs = pj.load_yearly(config["paths"]["processed"] / "milestone5a_v1" / "yearly_summary_hybrid.nc")
rows = []
for (cm, s, me, ver), yrs, arr in runs:
    for k in ("risk_season_mean", "risk_annual_mean"):
        x = arr[k]
        def pm(y0, y1, drop92=False):
            sel = (yrs >= y0) & (yrs <= y1) & ~((yrs == 1992) & drop92)
            return np.nansum(np.nanmean(x[sel], 0))
        wins = [("late_century", 2071, 2100)]
        for _, g in gwl[(gwl.climate_model == cm) & (gwl.scenario == s) & (gwl.warming_level == 2.0)].iterrows():
            wins.append(("GWL 2.0C", int(g.start_year), int(g.end_year)))
        for w, y0, y1 in wins:
            rows.append({"cm": cm, "scen": s, "ver": ver, "q": k, "window": w,
                         "published_base": pm(y0, y1) / pm(1991, 2020), "drop_1992": pm(y0, y1) / pm(1991, 2020, True)})
d = pd.DataFrame(rows)
print("1992 regional season mean / 1993-2020 mean, by run (first 4):")
for (cm, s, me, ver), yrs, arr in runs[:4]:
    x = np.nanmean(arr["risk_season_mean"], 1)
    print("  ", cm, s, ver, round(float(x[yrs == 1992][0] / np.nanmean(x[(yrs >= 1993) & (yrs <= 2020)])), 3))
d["scen_key"] = np.where(d.window.str.startswith("GWL"), "both", d.scen)
d = d[~((d.window == "late_century") & (d.scen == "ssp245"))]
v = d.groupby(["q", "ver", "window", "scen_key", "cm"])[["published_base", "drop_1992"]].apply(lambda g: np.exp(np.log(g).mean()))
print(v.groupby(["q", "ver", "window", "scen_key"]).median().round(3).to_string())
```

### scripts/check_spread.py
```python
"""Audit 2026-11-23, check 5: what is inside the 'interactions' share of the spread
decomposition? Full two-way interaction terms for the balanced 6 models x 2 versions x
2 scenarios design (one run per cell, so the three-way term is also the noise term).
Read-only. Run from the repo root."""
import numpy as np
import pandas as pd

for region, method, f in (("southeast", "hybrid", "changes_hybrid.csv"), ("california", "qdm", "changes.csv")):
    ch = pd.read_csv(f"data/published/{region}/milestone5a/milestone5a_v1/{f}")
    ch = ch[ch.method == method]
    for w in ("GWL 2.0C", "mid_century", "late_century"):
        g = ch[ch.window == w].copy()
        if w.startswith("GWL"):
            ok = g.groupby("climate_model").scenario.nunique() == 2
            g = g[g.climate_model.isin(ok[ok].index)]
        g["y"] = np.log(g.risk_season_mean_ratio)
        mu = g.y.mean()
        tot = ((g.y - mu) ** 2).sum()
        out = {}
        F = ["climate_model", "version", "scenario"]
        main = {f_: g.groupby(f_).y.transform("mean") - mu for f_ in F}
        for f_ in F:
            out[f_] = (main[f_] ** 2).sum() / tot
        for a, b in (("climate_model", "version"), ("climate_model", "scenario"), ("version", "scenario")):
            cell = g.groupby([a, b]).y.transform("mean") - mu
            out[f"{a[:5]}x{b[:5]}"] = ((cell - main[a] - main[b]) ** 2).sum() / tot
        out["3-way (noise)"] = 1 - sum(out.values())
        print(region, w, len(g), {k: round(v, 2) for k, v in out.items()})
```

**How to reproduce:** from `/home/user/wildfire-risk-v2`, run `python -W ignore <script>`. check_emergence.py takes `southeast hybrid` or `california qdm` as arguments. Run time: about 1–10 min each, peak memory a few GB. Scratch copies are in `/tmp/claude-0/-home-user-wildfire-risk-v2/e10a9cc8-8bec-5dd6-8142-9d378e6c6747/scratchpad/scripts/`.
