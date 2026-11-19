# Audit findings tracker

One row per finding. **Status** is one of:
- open
- fixed (with where)
- planned (with which milestone)
- accepted limitation (documented, not fixed)

Severity is the reviewer's own.

## Audit 1: 2026-11-03, Milestones 1a–2 ([report](2026-11-03_milestones-1a-2/report.md))
| # | Finding (plain language) | Severity | Status | Where / how |
|---|---|---|---|---|
| 1.1 | A weather-only model can learn "driest air = low risk" (today's driest air is in fuel-poor deserts); a region-pooled extrapolation check would miss it | High | **Fixed in CA; reopened for SE** (audit 2: in the SE it's a *season* trap, see 2.4) | Owner decision A: vegetation (LANDFIRE) and relative-to-normal inputs, monotonic constraints (`dataset.MONOTONIC`); per-cell novelty check (`novelty_check.csv`). M3 confirmed the trap is real: unconstrained weather-only models drop about 70 % at high VPD in both regions |
| 1.2 | The label counts fire *starts*, but the climate signal is in fire *size* | High | **Partly addressed, not resolved** (audit 2, see 2.1) | Owner decision B: size stage P(≥ 5,000 ac \| start) in `train.size_stage`. M3 found weather explains part of California's rise in big-fire share (11–13 % predicted vs 18 % observed) |
| 1.3 | "Beat ERC" is too low a bar (month alone does as well in California) | Medium | **Fixed for ranking; benchmarks need strengthening** (audit 2, see 2.3) | Owner decision C: climatology and ERC + climatology benchmarks; the model is judged against the strongest, including within the fire season |
| 1.4 | The odd/even split test can't validate a bias correction; the median hid models outside the noise floor; the PR overclaimed | Medium | **Fixed** (M2) | Per-model tables; relabelled a sanity check; PR #3 description corrected |
| 1.5 | Corrected models still differ in how variables move together, and in year-to-year variability | Medium | **Planned** (M5); audit 2 recommends MBCn for the SE now (see 2.6) | `dependence_check.csv` measures it. M5 reports changes relative to each model's own historical run; MBCn with a trigger (`PLAN.md`) |
| 1.6 | Subregions (pre-settlement vegetation) don't match fire behaviour or firefighting units | Medium | **Planned** (M5) | Owner decision D: the strain index counts GACCs / Predictive Service Areas; LANDFIRE kept for reporting and as model inputs |
| 1.7a | 183-day "antecedent rain" missed last winter by autumn | Low | **Fixed** (M2) | Water-year-to-date and last-completed-wet-season features |
| 1.7b | A single 300 mm/day rain cap would delete real hurricane rain | Low | **Fixed** (M2) | Per-cell cap: max(300 mm, 2 × the cell's observed record) |
| 1.7c | About 10 points of the "models too humid" VPD gap come from the formula, not the models | Low | **Fixed** (M2 docs) | `docs/FEATURES.md` corrected |
| 1.7d | Two "hot" models in the set | Low | **Planned** (M5) | Owner decision E: report by global warming level; literature review corrected |
| 1.7e | 28–35 % of fires ≥ 1,000 acres lack containment dates | Low | **Addressed** (M5b prep; owner decision M = B) | Real dates recovered from incident records for 38 % (CA) / 34 % (SE) of undated fires; the rest filled by a tested method with low/high scenarios (`docs/STRAIN_INDEX.md` §2–2b). 1992–1998 and 2021–2024 remain statistical |
| 1.7f | Software versions not locked | Low | **Fixed** (M2) | `requirements-lock.txt` |
| 1.7g | Agents approved their own method choices and merged a PR | Low | **Fixed** (process) | Owner approved A–E; later PRs merged by the owner after review; decisions logged in `docs/AI_PROCESS.md` |
| 1.7h | Year-block bootstrap intervals; recalibration for drift; lagged inputs for a live model | Low (advice) | Partly fixed (audit 2: intervals approximate, see 2.8a) | Year-block bootstrap done in M3. Drift recalibration and lagged inputs are open (M8) |

## Audit 2: 2026-11-04, decisions since audit 1 ([report](2026-11-04_milestone-3/report.md))
Verdict: careful, honestly reported work, and the central claim holds. The model out-ranks every benchmark in all 10 held-out years in both regions, including against a stronger benchmark, with no leakage. Several conclusions are overstated, and some choices would distort Milestones 4–5.

| # | Finding (plain language) | Severity | Status | Where / how |
|---|---|---|---|---|
| 2.1 | The size model doesn't capture California's rise in big-fire share. Its small predicted rise comes mostly from *where* fires started. The fall in starts is entirely human-caused fires; lightning starts are flat | High | **Accepted limitation** (owner decision L, 2026-11-05): projections cover starts only; burned-area model is a stretch goal | Weather of the 3–7 days after discovery adds no skill (test ROC 0.743 vs 0.748) and predicts 11 % vs 18 % observed for 2020–24 (`docs/VALIDATION.md` §5). Lightning-only start model added in M3 |
| 2.2 | Isotonic calibration is a coarse staircase (top steps rest on 3–10 days). It clips future extremes, changes warming responses (CA ×1.96 → ×1.74; SE RF ×1.52 → ×2.25), and breaks "above the cell's 95th percentile" (5–17 % of days) | High (for M5) | **Fixed** for projections (owner decision G); refit protocol open (M5) | Projections and percentiles use raw scores; calibration chosen per region by a pre-stated rule (`calibration_selection.csv`) |
| 2.3 | The benchmark comparison is tilted. Climatology is over-shrunk (a stronger version: CA season 0.72 → 0.74, SE 0.76 → 0.80), and only the ML models were recalibrated. Fair treatment favours the SE benchmark on probability accuracy. Brier skill is near meaningless for rare events; log-likelihood skill shows the model +5 % (CA), +9 % (SE) | Medium | **Fixed** | Stronger climatology (cell rate × regional seasonal shape); every forecast recalibrated the same way; log-likelihood skill; per-year table. The model still wins the fire season in 10 of 10 years in both regions |
| 2.4 | The Southeast "desert trap" is a *season* trap (92 % of its driest days fall in May–Sep). Forcing "hotter never lowers risk" decides the sign of the SE temperature response at fixed dryness (constrained +5 % vs unconstrained −9 to −22 %) | Medium | **Constraint fixed** (owner decision F); **trap not fixed by GSI** (M4) | Temperature unconstrained. M4 added GSI: with temperature free, +2 °C at fixed VPD still lowers SE risk (×0.72 → ×0.75 with GSI). GSI ≈ 1 all summer, so it can't mark green summer days (`docs/VALIDATION.md` §3) |
| 2.5 | The model captures only part of year-to-year swings (CA ratio 0.68–2.3 by year; observed spread 3× predicted). "17 % over-prediction because starts fell" oversimplifies | Medium | **Fixed** | `per_year.csv`; limitations rewritten in `docs/MODEL.md` |
| 2.6 | The SE climate models' heat–dryness link is far too weak (0.13–0.37 vs 0.73); the MBCn trigger will almost certainly fire | Medium (M5) | **Planned** (M5, owner decision I) | MBCn for the SE regardless of the trigger |
| 2.7 | "Relative to normal" inputs jump on the 1st of each month (CA: −1.1 → +1.5 sd within June). Skill is unaffected, but interpretation is misled | Medium-low | **Fixed** | 31-day day-of-year normals (`dataset.standardized_anomaly`) |
| 2.8a | Intervals rest on 5 years and one subsample; 4 SE intervals exclude their own estimate | Low | **Fixed** | Per-year table added; intervals labelled approximate |
| 2.8b | Vegetation inputs identify places almost uniquely, so dropping lat/lon doesn't stop place memorisation | Low | **Fixed (measured)** (M4) | Spatial-block CV: fire-season test ROC in unseen 2° blocks CA 0.798 → 0.744, SE 0.893 → 0.853; still at or above a climatology that has seen the place (`docs/VALIDATION.md` §2) |
| 2.8c | No committed record of the calibration and regularization comparison | Low | **Fixed** | `scripts/select_calibration.py` with the rule stated before running; tables committed |
| 2.8d | The primary-model rationale cited test years (validation agrees) | Low | **Fixed** | Validation also ranks HGB first (0.881 / 0.906 vs RF 0.846 / 0.852) |
| 2.8e | `train.py` overwrites `milestone3/*.csv`, against the versioning rule; the experiment log lacks a config hash and dirty-tree flag | Low | **Fixed** | One output folder per run; config hash and dirty flag in the experiment log |
| 2.8f | `labels.py` relies on unspecified NumPy duplicate-assignment order (verified correct today) | Low | **Fixed** | `np.maximum.at` |
| 2.8g | "No score above 0.95, so no leakage" is a non-sequitur (the conclusion still holds) | Low | **Fixed** | Wording corrected |
| 2.9 | *Raised by the agent after acting on F:* with temperature free, the warming response falls sharply (+2 °C with VPD ×1.13: CA ×1.37 → ×1.21; SE ×1.29 → ×1.05), while past-data skill is identical, so the data can't choose | High (for M5) | **Planned** (M5, owner decision J) | Both versions carried into M5 as a range (`model.train_temperature_constrained_variant`). M4: GSI narrows the SE range to ×1.05–1.23 (from the top), not California's. Owner decision K (2026-11-05): GSI joins the SE primary model. `warming_test.csv` |

## Audit 3: 2026-11-10, design check of Milestone 5b and Milestone 6's model choice ([report](2026-11-10_milestone-5b-design/report.md))
| # | Finding (plain language) | Severity | Status | Where / how |
|---|---|---|---|---|
| 3.1 | The validation hindcast uses the Milestone 4 model (1992–2014), but the projections use the all-years refit (and GSI in the SE); "validated" would describe a different model | High | **Fixed** (design) | Reviewer: a 1992–2014 hindcast with the projection setup for the PL / fire tests, and the refit for the climate-model realism test |
| 3.2 | The climate-model realism flag (§6.3) ignores the model's own noise, so it flags a perfect model on ≥ 1 of 4 statistics 54–76 % of the time | Medium | **Fixed** (design) | Interval on the model-minus-hindcast difference; pre-state what happens if most models are flagged |
| 3.3 | No rule says which of ~20 graded statistics per region earn "validated" | Medium | **Fixed** (design) | Pre-state an overall rule per region before any results |
| 3.4 | Unit weights (expected starts, decision N) favour valley grass-start units over the mountain units holding 55 % of CA ≥ 1,000-acre fire-days | Medium | **Fixed** (design; owner decision P) | Options: keep and relabel; weight by typical fire duration; report both |
| 3.5 | ~75 % of high-index days are also top regional-total days | Low | **Fixed** (design) | Report the regional total alongside; plain count as the "places at once" measure |
| 3.6 | Missing days before May 1992 become zero load; 2021–24 rely on filled containment dates; SE season-length can jump if autumn grows | Low | **Fixed** (design) | Drop missing days; report high days by month |
| 3.7 | Milestone 6's "choose by fire-weather skill" can't pick models by itself | Medium | **Fixed** (plan) | Pre-written selection rule: hard filters, screen on historical runs, keep spread, one vote per model, sign-agreement threshold |

Owner, 2026-11-10: adopt every change the reviewer and the agent agreed on. 3.1–3.3, 3.5, 3.6 are in `docs/STRAIN_INDEX.md` §6 and `src/wildfire/strain.py` on branch `milestone-5b-prep` (commit 2ebc778); 3.7 is in `PLAN.md` Milestone 6. 3.4: owner decision P (2026-11-10), three weightings (starts, duration, acres), commit 68f9b32 on `milestone-5b-prep`.

## Audit 4: 2026-11-10, results audit of Milestones 4–5a ([report](2026-11-10_milestones-4-5a/report.md))
| # | Finding (plain language) | Severity | Status | Where / how |
|---|---|---|---|---|
| 4.1 | The Southeast "fire-season" ratio (Feb–Apr, Oct–Nov) hides a shift of risk into May–Oct (×1.8–2.9 late century, both fire models); temperature-free March falls (×0.85). Annual risk rises ×1.47 at +4 °C against a fire-season ratio of ×1.06. The Southeast write-up in `PROJECTIONS.md` is still missing, and the noise in a 20-year mean isn't estimated | High | **Fixed** (owner 2b): SE written up by month and whole year with a noise band; March decline traced to the temperature-free model's hot-means-summer shortcut (check 3) | Reviewer: write the SE section first; report annual and by-month changes; estimate the noise; explain the spring decline |
| 4.2 | In-house MBCn matches Cannon's published algorithm, but MBCn itself shortens rain persistence and dry spells and loosens the clustering of extremes (SE p99 cells extreme at once: ~830 vs ~1,045 observed); SE historical risk ~13–20 % low. It also gives the larger SE increases | Medium-High | **Decided** (owner 3b): QDM headline for CA; QDM and MBCn side by side for the SE; QDM is 5b's main input. Rain-preserving hybrid deferred to after 5b's QDM-vs-MBCn strain comparison | Reviewer: test MBCn that leaves rain as QDM made it; until then show QDM and MBCn side by side for the SE |
| 4.3 | The all-years refit is disclosed, but its effect on projections isn't shown: CA temperature-free late-century ssp585 ×1.52 (1992–2014 fit) vs ×1.34 (refit), one climate model. `DATA_DECISIONS.md` still says "open" | Medium | **Fixed**: all 6 models, both regions; rule fired only for SE +4 °C and SE temperature-free late ssp585, where both fits form the range | Reviewer: add a sensitivity row scored with the saved 1992–2014 models |
| 4.4 | The residual tilt trims CA's temperature-free increase by ~5–15 % (mostly 30-day VPD); direction unaffected | Low-Medium | **Documented** (`PROJECTIONS.md` problem 4) | `PROJECTIONS.md` problems section |
| 4.5 | Dry-spell sizing test: sound design; the recorded note miscounted rows (59, not 20), compared per-run drops loosely, and its "stated before running" rule isn't in the repository (it was stated to the owner in chat before the run). Safeguards account for ~a fifth of CA's increase at high warming | Low-Medium | **Fixed** (note corrected) | `docs/AI_PROCESS.md`; effect to go into `PROJECTIONS.md` |
| 4.6 | Choices made after results: the clustering check (disclosed in AI_PROCESS, not PROJECTIONS); the headline methods (SE choice matches the larger numbers); the M4 GSI rule rewards narrowing the range, not accuracy | Low-Medium | **Documented** (`PROJECTIONS.md` problem 7; `VALIDATION.md` note) | `PROJECTIONS.md`, `VALIDATION.md` |
| 4.7 | SE baselines include 1992 with Feb–Apr missing; the trigger's noise floor is one odd/even split | Low | **Documented** (`PROJECTIONS.md` problem 9) | — |

## Audit 5: 2026-11-18, design check of the Milestone 6 Southeast MBCn hybrid ([report](2026-11-18_m6-hybrid-design/report.md))
| # | Finding (plain language) | Severity | Status | Where / how |
|---|---|---|---|---|
| 5.1 | Check C (clustering vs gridMET) passes plain MBCn, so it can't catch the side effect it guards against; QDM overshoots gridMET in 4 of 6 models | High | Fixed (owner confirmed 2026-11-19): `m6_hybrid_design.md` revision, check C is now the paired test | Reviewer: paired test against QDM (recover ≥ half of MBCn's loss); keep distance from gridMET as reported |
| 5.2 | The hybrid will probably still loosen day-to-day persistence and spatial coherence of heat and VPD about as much as MBCn (per-cell sampling noise; wet/dry groups are smaller samples) | Medium-High | Fixed (owner confirmed 2026-11-19): checks P1 and P2 added, 3-month fit windows | Add VPD lag-1 and 30-day-anomaly checks; fit on 3-month windows; consider 10 iterations |
| 5.3 | The decision table lacks the "B passes, D fails" case and treats risk level (E) as report-only; "becomes main input" was agent-written | Medium | Fixed (owner confirmed 2026-11-19): full outcome table in `m6_hybrid_design.md` | Complete the table; owner confirms it before any run |
| 5.4 | Within-group values stay QDM's, so the hybrid can't fix how much drier/hotter dry days are than wet days | Medium | Fixed (owner confirmed 2026-11-19): contrast measured first (`hybrid_contrast.csv`); pooled variant chosen for the Southeast | Measure the dry−wet contrast; pooled-ranking variant if QDM is clearly off |
| 5.5 | Download the historical runs first (~12 % of 13 GB); the checks need only those | Low-Medium | Fixed: historical files only (1.5 GB) before the checks | Stage the download |
| 5.6 | `apply_mbcn` needs equal day counts per cell (new wrapper); impossible days (tmin > tmax); summer not in check B | Low | Fixed: `src/wildfire/hybrid.py` (own wrapper, `impossible_days`); summer reported in the checks | Implementation notes |

