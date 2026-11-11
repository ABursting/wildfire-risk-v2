# Results audit: Milestones 4–5a (fire-risk model validation and climate projections)
- **Audit type:** results audit. I ran sampled checks: one climate model and one region at a time, about 80–170 grid cells per run, no full reruns.
- **Date:** 2026-11-10. **Reviewer:** an independent AI agent. I did not build any of this work.
- **Scope:** branch `milestone-5a-projections` at commit 2d37d82:
  - Milestone 4 (`docs/VALIDATION.md`, `milestone4_v1/v2` tables);
  - Milestone 5a (`projections.py`, `mbcn.py`, `residuals.py`, the `milestone5a_v1` tables, the daily risk files);
  - the dry-spell sizing test (`docs/analysis/m5a_dry_sizing_test.py`, `drytest_*.csv`).
- **Step 0:** this is the results audit planned in `PLAN.md` ("results audit of Milestones 4–5a"). Timing note: the plan put this audit *before* the risk files went to Hugging Face. They are already published as version 1, so anything changed after this audit should be published as a version 2, not overwrite version 1.
- **Read-only:** I changed nothing in the repository and the working tree is clean. `pytest` gives 96 passed. My scratch files are under the session scratchpad. I downloaded 0.26 GB: one Southeast climate model's historical run (MRI-ESM2-0) from the project's Hugging Face dataset.

> Saved by the building agent: the reviewer's tools could not write files. The text is the reviewer's own; the reviewer's scripts are in `scripts/`.

---

## Part A: for the owner

### Verdict
The projection machinery is sound, and the published California numbers are reproducible:
- my independent recalculations match the tables to 4 decimals;
- the published files are byte-identical to the local ones;
- the in-house MBCn behaves the same as Cannon's published algorithm.

The California headline (a rise of roughly a fifth to a third in large-fire-start risk per fire-season day at +2 °C) holds up. The residual tilt and the safeguards trim it a little, mostly at high warming, and don't change its direction.

The Southeast is where the problems are:
- its headline measure hides a large shift of risk from spring into summer;
- the Southeast results are not written up in the docs at all;
- MBCn, the method proposed as the Southeast headline, has a side effect (shorter dry spells, less clustered extremes) that matters directly for the 5b strain index.

I would **not** confirm "MBCn as the Southeast headline" yet, and I would hold 5b until findings 1–2 are settled.

### Findings (most serious first)

**1. Southeast: the "fire-season" number hides a seasonal shift, and the Southeast write-up is missing.** High · Certain for the numbers, Likely for the reading.
- **What it is:** the Southeast headline is the change in average risk over the historical fire-season months (Feb–Apr and Oct–Nov). By late century under the high scenario (median of the 6 climate models, QDM):
  - March, the peak month, *falls* in the temperature-free model (×0.85);
  - May–October risk roughly *doubles* (×1.8–2.9) in both fire models.

  Over the whole year, temperature-free risk rises ×1.47 at +4 °C, but the fire-season number shows only ×1.06.
- **About the two models disagreeing:** they differ most in spring (Feb–Apr). That is where the temperature-free model's learned "hotter at the same dryness means lower risk" effect acts. The previous audit (finding 2.4) traced that effect to a *season trap*: the Southeast's hottest, driest days fall in the green summer. So the temperature-free model's flat result is not a neutral lower bound. It partly reflects a pattern already suspected of being a seasonal confound, not a weather effect.
- **Noise:** at +1.5 to +2 °C, individual climate-model runs jump around between warming levels (e.g. MPI-ESM1-2-HR ssp245: ×1.30 at +1.5 °C, then ×1.06 at +2 °C). Natural decade-to-decade variability is large compared with the signal, and no estimate of that noise is reported.
- **Missing write-up:** `docs/PROJECTIONS.md` still contains the placeholders `<!-- PROBLEMS -->` and `<!-- SE RESULTS -->`. There is no written Southeast section, no "problems first" section, and neither the residual follow-up checks nor the sizing test is written up. The tentative Southeast decisions were made without that document.
- **Why it matters:** "present both Southeast models" is honest only if the text also says that summer and annual risk rise in both models, and why the temperature-free model is flat in spring. 5b's strain index depends heavily on *when* risk is high, so a seasonal shift is central to it.
- **What a professional would do:**
  - write the Southeast section before any decision is confirmed;
  - report the annual change and the change by month or season next to the fire-season ratio;
  - estimate the noise of a 20-year mean, for example from differences between scenarios at the same warming level;
  - explain the source of the temperature-free spring decline in plain words.

**2. MBCn is implemented correctly, but it shortens dry spells and loosens the spatial clustering of extremes. That matters for the Southeast headline and for 5b.** Medium-High · Certain from my two sampled runs and the project's own tables.
- **Correctness (your question 4):** I wrote an independent copy of Cannon's published MBCn and ran it next to the in-house version on the same cells.
  - Both restore the observed links between variables. Southeast heat–dryness link: 0.04 under QDM, 0.70 after MBCn, 0.71 observed.
  - They agree with each other exactly as closely as the in-house code agrees with itself under a different random seed.
  - They change the fire model's risk by the same amount.

  The in-house code is correct enough to use.
- **The side effect:** this is a property of MBCn itself, and the reference shows it too. MBCn reshuffles which days get which values within each month, so rain loses some of its day-to-day persistence.
  - **Southeast sample:** wet-after-wet chance falls from 0.58 to 0.50 (observed 0.55); fire-season dry streaks get about 7 % shorter; neighbouring cells become less alike.
  - **Effect on risk:** the fire model leans on dry streaks, so its 1992–2014 risk under MBCn sits about 13 % *below* the gridMET-driven run. Under QDM it sits about 14 % above. The project's own historical check shows the same thing in 5 of 6 Southeast models (season mean about 20 % low under MBCn).
  - **Clustering:** on the region's worst days, the number of cells extreme at once falls to about 830 under MBCn, against about 1,045 observed (`clustering_check.csv`).
- **Why it matters:**
  - MBCn fixes one known problem (heat and dryness not moving together) and creates another (rain timing, clustering).
  - The 5b strain index counts *how many places are extreme at once*, so MBCn would understate it.
  - In the Southeast, MBCn also gives the larger projected increases (e.g. temperature-free +2 °C: ×1.08 vs ×1.02 under QDM). Choosing it as the headline after seeing that needs a reason other than the size of the number.
- **What a professional would do:**
  - test an MBCn variant that corrects heat, cold, dryness and wind jointly but leaves rain as QDM made it, which keeps dry spells intact;
  - until then, show QDM and MBCn side by side for the Southeast with the historical check visible;
  - for 5b, say plainly that MBCn reduces the clustering of extremes.

**3. The refit on all years (1992–2024): sound in principle and disclosed, but its effect on the projections isn't shown.** Medium · Certain for one climate model, Likely in general.
- **Disclosure:** refitting on all years is standard practice. The owner approved it on 2026-11-02 (`AI_PROCESS.md`), and `PROJECTIONS.md` says it was done. (`DATA_DECISIONS.md` still lists it as "still open"; that should be updated.)
- **Effect:** the refit lowers California's temperature-free projections noticeably. In my sample (MRI-ESM2-0, 168 cells, which reproduces the published file to 3 decimals):
  - late century, high scenario: ×1.52 with the 1992–2014 model, ×1.34 with the refit, so about a third of the increase is gone;
  - +2 °C (ssp585): ×1.25 vs ×1.19.

  The temperature-constrained model barely moves (×1.67 vs ×1.66). The Southeast is unaffected (its warming test is unchanged).
- **Why it matters:** the lower end of California's "×1.19 to ×1.33" range depends on the refit. The refit model itself has no held-out test: all residual checks used the 1992–2014 fits. The docs show only the warming-test change (×1.21 → ×1.15), not the change in projections.
- **What a professional would do:** report the projections from both fits as a sensitivity row, and say that the refit is the main reason California's temperature-free number is modest. No rerun is needed beyond scoring with the already-saved 1992–2014 models.

**4. The residual tilt (your question 2) does not undermine California's projected changes; it trims them modestly.** Low-Medium · Likely.
- **Check C:** this was the project's own pre-stated follow-up. It shows that California's dry-streak tilt disappears when the safeguards are removed, and the 30-day VPD tilt shrinks. Wind tilt persists either way, so it is not caused by the safeguards.
- **My rough sizing:** I multiplied each day's risk by the observed tilt on held-out years. California's temperature-free increase shrinks by roughly 5–15 %:
  - late century, high scenario: ×1.34 → ×1.32;
  - +2 °C: ×1.19 → ×1.16;
  - mostly through the 30-day VPD.

  That is smaller than the refit effect (finding 3), much smaller than the gap between the two fire models, and it partly offsets the opposite bias from trees not extrapolating. The direction of change is safe.
- **Southeast:** the tilts are in temperature and (earlier years) 30-day VPD. I didn't size them [Guessing: similarly small].

**5. The dry-spell sizing test (your question 6) is well designed for its narrow question; the recorded conclusion is right in substance but loosely stated.** Low-Medium · Certain.
- **Design:** the variant and the standard model use identical data and settings, so the comparison isolates the effect of the safeguards. The standard model rescored in the same run reproduces the published numbers, which shows the setup is consistent.
- **What the test doesn't cover:**
  - the temperature-constrained model (the top of the range);
  - fit-to-fit noise (one fit only);
  - the Southeast and MBCn.
- **What the tables show:**
  - the effect is negligible at +2 °C (×1.19 → ×1.18) but grows with warming;
  - at +3 °C, switching the safeguards off removes about a fifth of the increase (×1.31 → ×1.24);
  - late century under ssp585 it removes about a sixth (×1.35 → ×1.29).
- **Errors in the recorded note:**
  - It says "20 model-window pairs"; the table has 59 run-window rows.
  - "Every drop is far smaller than the gap" holds for the ensemble medians, but not for every run: one drop is 0.13, against a gap of 0.10 at +1.5 °C.
  - The note says its decision rule was stated before running, but I found no record of it in the repository before the result was committed.
  - "Reproduces … with the safeguards on" actually describes a re-scoring of the original model, which checks the pipeline. It is not a refit of the variant.
- **What a professional would do:** keep "document only", but put the +3 °C and late-century effect into `PROJECTIONS.md`: the safeguards add up to about a fifth to California's temperature-free increase at high warming.

**6. Timing of choices (your question 5).** Low-Medium · Likely.
- **Fixed before results (Likely):** the MBCn trigger rule, the residual-check rule and the decision to refit, all in config, committed before the results commits. I have no reason to doubt the commit timestamps.
- **Made after seeing results:**
  - **(a) The clustering check** was added after the trigger fired and used to reinterpret it. That is disclosed in `AI_PROCESS.md` but not in `PROJECTIONS.md`.
  - **(b) The headline methods** (QDM for California, MBCn for the Southeast) were proposed after both sets of results were seen. That is unavoidable, but for the Southeast the choice matches the larger numbers and goes against the pre-stated historical check (finding 2).
  - **(c) The sizing test's "document only" rule:** I can't verify from the repository that it was stated before the result.
- **Milestone 4 GSI rule:** it was pre-stated, but its second criterion picks inputs because they *narrow the range* between the two fire models, not because they are more accurate. Narrowing a range is not evidence that either model is right. Worth stating in `VALIDATION.md`.

**7. Small points.** Low · Certain.
- Southeast baselines include 1992 with February–April missing, because risk starts on 1 May 1992. One baseline year then has only an autumn season.
- The trigger's noise floor is one odd-vs-even split, the same weakness as design-check finding 3.2.

### What's done well
- **Reproducible:** my recalculations of 4 published California ratios match to 4 decimals. Two daily risk files match their Hugging Face copies by SHA-256 hash, i.e. they are byte-identical.
- **Pipeline consistency:** the projection path reproduces training-time risk (`pipeline_consistency.csv`). The temperature-free model rescored in the sizing test reproduces the published ratios to 0.001.
- **MBCn:** correct, and checked against an independent implementation (finding 2).
- **Honest limits:** extrapolation beyond each cell's own record is measured and flagged as making increases conservative. The California residual follow-ups were pre-stated and could have failed. Starts-only (decision L) is stated wherever results appear.
- **California headline holds:** every one of the 12 runs rises at +2 °C in both fire models and both methods.

### Comments on the pending decisions
- **Present both Southeast models:** yes. Also show the annual and by-season changes, and explain the temperature-free model's spring decline (finding 1).
- **QDM as the California headline:** supported. The methods differ by ≤ 0.03, and MBCn doesn't fix what fired the trigger.
- **MBCn as the Southeast headline:** not yet. Either show QDM and MBCn side by side as equals, or test "MBCn without rain" first (finding 2). For 5b, the method choice changes the clustering the index counts.

### Process checklist
- **Self-designed checks:** the building agent designed the trigger, the residual-tilt rule and the sizing test. All could fail, and the trigger and the California tilt did. The clustering check was designed after a failure (finding 6).
- **Timing:** see finding 6.
- **Departures from `PLAN.md`:**
  - MBCn was implemented in-house rather than with `xsdba`; recorded, with the reason.
  - The plan put this audit before the Hugging Face upload; the upload came first and is recorded in the changelog.
  - The California MBCn run followed the plan's trigger.
- **Owner decisions:** the tentative 5a decisions were offered with recommendations, but without the Southeast write-up or the MBCn side effects in view, so they couldn't yet be fully informed choices.

**Comparison with the agent's notes** (`docs/AI_PROCESS.md`, read only after my findings were written):
- **Already in the notes:** the refit's effect on the warming test, that the clustering check came after the trigger, and why MBCn was written in-house.
- **Not raised there:** the Southeast seasonal shift, MBCn's effect on dry spells and on the Southeast historical check, and the refit's effect on the projected changes themselves.
- **Sizing-test note:** its numbers match the tables, apart from the row count and the wording issues in finding 5.

---

## Part B: technical appendix

### B1. Southeast seasonal shift (finding 1)
Source: `monthly_regional_risk.csv`. Late century (2071–2100) vs 1991–2020, ssp585, median of 6 models [Certain] (`scripts/tables_check.py`):

| | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QDM tfree | 1.28 | 1.21 | **0.85** | 1.01 | 2.23 | 2.59 | 1.79 | 1.82 | 2.90 | 2.18 | 1.43 | 1.13 |
| QDM tcons | 1.58 | 1.74 | 1.14 | 1.54 | 2.75 | 2.67 | 1.95 | 2.03 | 3.03 | 2.23 | 1.85 | 1.45 |
| MBCn tfree | 1.37 | 1.37 | 1.00 | 1.10 | 2.28 | 2.56 | 1.88 | 1.99 | 2.65 | 2.29 | 1.57 | 1.19 |
| MBCn tcons | 1.65 | 1.84 | 1.20 | 1.60 | 2.83 | 2.69 | 2.09 | 2.19 | 2.81 | 2.37 | 1.92 | 1.48 |

- Baseline March risk is the largest of the year (QDM tfree 23.5 × 10⁻⁴), so the fire-season ratio (Feb–Apr, Oct–Nov) is dominated by March.
- **Fire-season vs annual median ratios** (`ensemble_summary.csv`, `changes.csv`), QDM tfree:

  | | +1.5 °C | +2 °C | +3 °C | +4 °C |
  |---|---|---|---|---|
  | Fire-season ratio | 1.065 | 1.019 | 1.089 | 1.062 |
  | Annual ratio | 1.100 | 1.086 | 1.312 | 1.465 |

  The fire-season ratio is not monotonic in warming level. Per-run values swing by up to ±0.24 between adjacent warming levels (e.g. MPI ssp245 1.300 → 1.058; MRI ssp245 0.983 → 0.792).
- **Warming test** (`southeast/.../warming_test.csv`): +2 °C at unchanged VPD gives tfree ×0.726 and tcons ×0.962. The negative temperature effect acts in the season where temperature rises without matching VPD rises.
- **Docs:** `docs/PROJECTIONS.md` lines 20 and 126 are the placeholders `<!-- PROBLEMS -->` and `<!-- SE RESULTS -->`. The file was last changed in e8def46, the California results commit.

### B2. MBCn vs reference, and its side effects (finding 2)
- **Script:** `scripts/mbcn_check.py`.
- **Inputs:** MRI-ESM2-0 historical 1991–2014, two contiguous blocks of 80 cells:
  - California 38.5–40.5°N, 122.5–120°W;
  - Southeast 31–33°N, 84–81.5°W.
- **Reference:** an independent port of `MBC::MBCn` (qmap.precalc; additive QDM with type-7 quantiles in rotated space; 20 random rotations; shuffle with ties = first).
- **Run times:** about 6 min per region.

Results (fire-season months; values averaged over cells and months) [Certain]:

| Statistic | CA gridMET | CA QDM | CA MBCn in-house | CA MBCn ref | SE gridMET | SE QDM | SE MBCn in-house | SE MBCn ref |
|---|---|---|---|---|---|---|---|---|
| ρ(tmax, VPD) | 0.943 | 0.916 | 0.936 | 0.939 | 0.714 | 0.041 | 0.697 | 0.698 |
| ρ(tmin, VPD) | 0.729 | 0.548 | 0.727 | 0.729 | 0.277 | −0.311 | 0.280 | 0.275 |
| ρ(VPD, wind) | −0.273 | 0.137 | −0.269 | −0.274 | −0.285 | −0.247 | −0.289 | −0.286 |
| P(wet \| wet) | 0.618 | 0.531 | 0.507 | 0.511 | 0.553 | 0.582 | 0.497 | 0.497 |
| Mean dry streak (days) | 33.4 | 31.9 | 31.6 | 31.7 | 4.22 | 3.77 | 3.52 | 3.53 |
| Neighbour correlation, VPD anomalies | 0.990 | 0.996 | 0.977 | 0.973 | 0.992 | 0.993 | 0.972 | 0.961 |
| Fire-season mean risk, tfree (÷ gridMET-driven) | 1 | 0.998 | 0.940 | 0.941 | 1 | 1.138 | 0.866 | 0.880 |
| 99th pct of daily block risk, tfree (÷ gridMET) | 1 | 1.08 | 0.91 | 0.90 | 1 | 1.54 | 0.88 | 0.83 |

- **Rank agreement on the same days** between in-house and reference, against in-house seed 1 vs seed 2:

  | | CA, in-house vs ref | CA, seed vs seed | SE, in-house vs ref | SE, seed vs seed |
  |---|---|---|---|---|
  | tmax | 0.986 | 0.986 | 0.975 | 0.975 |
  | VPD | 0.986 | 0.986 | 0.973 | 0.973 |
  | wind | 0.975 | 0.975 | 0.971 | 0.972 |
  | pr | 0.693 | 0.689 | 0.683 | 0.687 |

  The in-house and reference outputs are indistinguishable beyond random-rotation noise. **Implementation correct: Certain** for these samples.
- **Project tables agree:**
  - `southeast/.../historical_check.csv`, MBCn tfree: season mean 0.0009 vs gridMET-driven 0.0011 in 5 of 6 models (only MPI-ESM1-2-HR improves on QDM). Mean extreme cells 62–73 vs 97.8.
  - `clustering_check.csv`, Southeast p99 simultaneous count: MBCn 831–1062 vs QDM 971–1219 vs gridMET 1045.
- **Code-reading notes (`mbcn.py`):**
  - The design is faithful to Cannon 2018: standardise with obs and the historical run; additive QDM along rotated axes; final rank shuffle that keeps QDM's values.
  - One rotation per iteration is shared across cells; that is legitimate.
  - The historical-run output does not depend on the future blocks, so it is identical for both scenarios.
  - Zero-rain ties are broken by jitter < 10⁻³ mm.
  - There is no convergence diagnostic (energy distance). That is minor.

### B3. Refit vs 1992–2014 fit, and tilt sizing (findings 3–4)
- **Script:** `scripts/refit_tilt_check.py`.
- **Inputs:** California, MRI-ESM2-0, QDM, every 4th cell (168 cells), both scenarios, all 4 saved fits.
- **Validation:** my tfree 1992–2024 late-century ratios are 1.190 / 1.344; the published files restricted to the same cells give 1.1896 / 1.3421.

Fire-season risk ratio vs 1991–2020 [Certain for this model and these cells]:

| Series | ssp245 +2 °C | ssp245 late | ssp585 +2 °C | ssp585 +3 °C | ssp585 +4 °C | ssp585 late |
|---|---|---|---|---|---|---|
| tfree, 1992–2014 fit | 1.283 | 1.266 | 1.248 | 1.424 | 1.562 | 1.518 |
| **tfree, 1992–2024 refit (published)** | 1.232 | 1.190 | 1.187 | 1.309 | 1.385 | 1.344 |
| tcons, 1992–2014 fit | 1.339 | 1.372 | 1.338 | 1.535 | 1.696 | 1.670 |
| tcons, 1992–2024 refit | 1.347 | 1.379 | 1.335 | 1.558 | 1.683 | 1.656 |
| tfree refit × tilt (dry streak) | 1.228 | 1.196 | 1.176 | 1.326 | 1.377 | 1.347 |
| tfree refit × tilt (30-day VPD) | 1.220 | 1.173 | 1.167 | 1.275 | 1.331 | 1.289 |
| tfree refit × tilt (wind) | 1.240 | 1.199 | 1.191 | 1.321 | 1.403 | 1.363 |
| tfree refit × tilt (all three) | 1.224 | 1.189 | 1.162 | 1.306 | 1.343 | 1.315 |

- **Tilt method:** multiply risk by `rel_top` / `rel_bottom` from the reference rows of `residual_checks.csv`, on days beyond the 15th/85th percentile of 2015–2024 gridMET fire-season cell-days (same definition as `residuals.tilt_by_year`).
  - Thresholds: dry streak 5 / 95 days; 30-day VPD 1.157 / 3.248 kPa; wind 2.133 / 4.492 m/s.
  - Share of fire-season days in the top 15 %, baseline → late ssp585: 30-day VPD 0.13 → 0.26; dry streak 0.12 → 0.14; wind 0.15 → 0.13.
  - This is crude: it assumes the tilt factors (estimated for the 1992–2014 fit) apply to the refit and combine multiplicatively. [Likely as an order of magnitude.]
- **Residual check C** (`california/.../residual_checks.csv`), rel_top primary → unconstrained:
  - dry streak 0.77 → 1.07;
  - 30-day VPD 0.66 → 0.79;
  - wind 0.83 → 0.84.
- **Southeast:**
  - reference tilt: tmax 0.84 (tfree; unconstrained 0.86);
  - check A: 30-day VPD 0.69, in both the primary and the unconstrained model;
  - warming test refit vs 1992–2014 fit: tfree 1.048 vs 1.049, tcons 1.239 vs 1.231.
- **Refit disclosure:**
  - `AI_PROCESS.md` line 25: the owner confirmed "refit on all years before projecting" on 2026-11-02;
  - `DATA_DECISIONS.md` line 320 still says "Still open";
  - `PROJECTIONS.md` line 49 reports only the warming-test change.
- **Fits:** all fits except California tcons 1992–2014 hit `max_iter` = 500 (`fit_info.csv`). Early stopping uses a random 10 % of cell-days, so its effect is the same for both fits.

### B4. Dry-spell sizing test (finding 5)
From `drytest_changes.csv` (`scripts/tables_check.py`):
- 59 run-window rows. Median (safeguards off − on) = −0.026; range −0.131 (MPI-ESM1-2-HR ssp585 late) to +0.035.
- Median share of the increase kept with the safeguards off:

  | +1.5 °C | +2 °C | +3 °C | +4 °C | mid-century | late century |
  |---|---|---|---|---|---|
  | 0.91 | 0.95 | 0.89 | 0.85 | 0.88 | 0.92 |

- Ensemble medians:
  - +2 °C: 1.188 → 1.178;
  - +3 °C: 1.308 → 1.237;
  - late century ssp585: 1.352 → 1.291;
  - late century ssp245: 1.183 → 1.204 (goes up).
- The "tfree" column matches the published `changes.csv` within 0.0010.
- Gap tcons − tfree (QDM ensemble medians): 0.10 (+1.5 °C), 0.14 (+2 °C), 0.27 (+3 °C), 0.19 / 0.32 (late century ssp245 / ssp585).
- **Design (script):**
  - the same tables, seeds and HGB settings, with only three constraints set to 0 (`dry_streak`, `vpd_mean_30d`, `vpd_mean_30d_anom`);
  - scored by `pj.project_model` on all 6 models, QDM, alongside the bundle's tfree.

  So the difference is caused by the safeguards alone, not by data or pipeline [Certain].
- **Recorded conclusion:** `AI_PROCESS.md` line 178, committed together with the result in 2d37d82. A search of the git history shows no earlier statement of the rule.

### B5. Spot checks and integrity
- **Ratios recomputed from the daily risk files:**

  | File | Window | Recomputed | `changes.csv` |
  |---|---|---|---|
  | `risk_ACCESS-CM2_ssp585_qdm_tfree.nc` | late century | 1.6903 | 1.6903 |
  | same file | mid century | 1.4102 | 1.4102 |
  | `risk_MIROC6_ssp245_mbcn_tcons.nc` | late century | 1.4621 | 1.4621 |
  | same file | mid century | 1.4087 | 1.4087 |

  NaN 1.21 %, first valid day 1992-05-01. Attribute `fire_model` = "HGB main inputs, refit on 1992-2024, raw scores".
- **Hugging Face:** the SHA-256 of `derived/california/.../risk_ACCESS-CM2_ssp585_qdm_tfree.nc` and `derived/southeast/.../risk_ACCESS-CM2_ssp585_mbcn_tfree.nc` equals the local files. The release has 99 files (48 + 48 risk files plus yearly summaries) [Certain].
- **California numbers in `PROJECTIONS.md`** checked against `ensemble_summary.csv` / `changes.csv`, all matching:
  - extreme days 30/37, 40/53, 42/59;
  - season length 109–116 and 126–146 days;
  - novelty: 30-day tmax 10.9 % at +2 °C and 41.5 % late ssp585; every cell > 10 % late ssp585.
- **Trigger:** `mbcn_trigger.csv` gives 4 of 6 models failing, the trigger fires, and there is no sign disagreement; this matches the doc. The config rule was committed in 7be4249, before the results commit e8def46. `clustering_check` first appears in e8def46.

### B6. Reproduction
All scripts take the repository path, read only, and write to an output folder given as an argument.
```
python scripts/tables_check.py <repo>                                                    # < 1 min
python scripts/mbcn_check.py <repo> california MRI-ESM2-0 38.5 40.5 -122.5 -120 <out>    # ~6 min
python scripts/mbcn_check.py <repo> southeast MRI-ESM2-0 31 33 -84 -81.5 <out> <nex_dir> # ~6 min
python scripts/refit_tilt_check.py <repo> california MRI-ESM2-0 4 <out>                  # ~8 min, ~3 GB RAM
```
- `<nex_dir>` for the Southeast is a folder `<model>/historical/<var>/*.nc` restored from `raw/southeast/nex_gddp/MRI-ESM2-0/historical/` on Hugging Face (0.26 GB).

---

(The reviewer's check scripts are saved in `scripts/`.)
