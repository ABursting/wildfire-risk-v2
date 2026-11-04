# Independent audit 2: decisions since the 2026-11-03 audit (2026-11-04)

**Who and how:** a separate AI agent (Claude Opus, extra-high effort), commissioned by the owner before approving the Milestone 3 PR.

- **Briefing:** it got a neutral brief of each decision since audit 1 and its stated purpose. That covered the Milestone 2 fixes, owner decisions A–E and all of Milestone 3.
- **Scope:** it was told not to re-review audit 1's topics.
- **Access:** read-only on the repository, with its own checks on the data on disk. It downloaded nothing.
- **Reproduction:** it reproduced every published test metric it checked exactly, from the saved models.
- **Its scripts and logs:** [`scripts/`](scripts/). They were written for the session's scratch folder; the large cached tables weren't kept.

The owner's response to each finding is tracked in [`../findings.md`](../findings.md). The report is reproduced below with light formatting edits.

---

# Part A: For the owner (plain language)

## Verdict
Milestone 3 is careful and honestly reported work, and its central claim holds up. Two terms first:
- **Ranking skill** asks whether the model puts days that really had a large fire above days that didn't.
- **ROC-AUC** measures ranking skill: 0.5 is guessing and 1 is perfect.

The gradient-boosting model ranks risky cell-days better than every benchmark:
- in **every one of the 10 held-out years** (2015–2024), in both regions, within the fire season as well;
- against a **stronger benchmark I built** myself.

It also has real day-to-day weather skill within individual places, not just "where and when fires usually happen". I found **no leakage**.

The first-audit fixes are mostly sound:
- **Rain cap:** hurricane rain is no longer deleted.
- **Rain features:** the autumn rain memory works.
- **Constraints:** they prevent the California "desert trap" in a test that mimics a warmer climate.

But several conclusions are stated more strongly than the evidence supports, and some choices made now will distort Milestones 4–5 unless they change.

## Limitations and risks

### 1. The fire-size model doesn't capture the climate signal it was added for. Severity: high (it affects what the project can say about climate)
- **What it is:** the second stage predicts whether a ≥ 100-acre start grows past 5,000 acres. In California the observed share rose from 9 % to 15 % to 18 %. The model predicts 11–13 % for 2020–24, and actual exceeded predicted in all 10 held-out years.
- **How much is weather?** In 2015–19 the gradient-boosting model's small predicted rise comes almost entirely from *where* fires started, not from weather. "Weather explains part of the rise" is weakly supported, and the tracker's "Fixed" status for finding 1.2 is premature.
- **A related fact:** the fall in California's large-fire *starts* is entirely in human-caused fires (157 → 124 → 108 per year). Lightning fires are flat (38 → 36 → 34). The start-based model therefore projects a quantity driven partly by people, not climate.
- **What a professional would do:**
  - add the weather *after* discovery (fires grow on later windy, dry days), or model burned area / fire growth directly (Juang et al. 2022);
  - meanwhile, describe the size result as "not yet explained by weather".

### 2. The probability-tuning step (isotonic calibration) is unsuited to projections and the strain index. Severity: high for Milestone 5
- **What calibration is:** it maps the model's raw scores onto real-world frequencies. Isotonic calibration does this with a staircase.
- **Problem 1, a coarse staircase:** the California model has only ~80 distinct probability values.
  - The top steps rest on 3–10 days. Southeast's highest step, 75 %, comes from 4 days.
  - Any future day riskier than anything seen in 2015–19 is clipped to that top step.
  - On the test years the riskiest 0.01 % of Southeast days were predicted at 12.8 % but happened at 5.8 %.
- **Problem 2, it changes climate responses:** with a +5 °C warming test it shrinks California's response (×1.96 → ×1.74) and inflates the Southeast random forest's (×1.52 → ×2.25).
- **Problem 3, it breaks the strain index's "extreme day" rule:** the planned rule is "above the cell's own 95th percentile". Because many days share identical values, California cells end up with 5–17 % of days above it instead of 5 %.
- **What a professional would do:** compute projected changes and percentile thresholds on the raw model scores, or use a smooth calibration. Keep the staircase only for reporting present-day probabilities. Decide this, and how the planned "refit on all years" will be calibrated, before Milestone 5.

### 3. The benchmark comparison is tilted in the model's favour. Severity: medium (ranking still wins; the size of the win and the probability claims are overstated)
- **Weak climatology:** it pulls each cell strongly toward the region-wide rate. A standard alternative (each cell's own rate × the regional seasonal shape) is clearly stronger:
  - California fire season 0.72 → 0.74;
  - Southeast 0.76 → 0.80.
- **Margin against the stronger benchmark:** the model's margin roughly halves in the Southeast (0.85 → 0.90 becomes 0.87 → 0.90). It still wins every year.
- **Unequal tuning:** the model's probabilities were re-tuned to the 2015–19 fire rate and the benchmarks' were not. Treated equally, the ERC + climatology benchmark has *better* Southeast probability accuracy (Brier skill +0.0017 vs ≈ 0 for the model).
- **"Brier skill"** is the accuracy of the probabilities relative to a reference. The reported +0.0009 for California means 0.09 % better, which is tiny.
- **A clearer measure for rare events is log-likelihood skill,** which scores how much probability the model gave to what actually happened. On it the model is ~5 % (California) and ~9 % (Southeast) better than climatology.
- **What a professional would do:** re-tune all forecasts the same way, use the stronger climatology, and report log-likelihood skill plus a per-year win/loss table.

### 4. The Southeast "desert trap" isn't a desert trap; it's a season trap. Severity: medium
- **What happens:** the Southeast has no deserts. 92 % of its driest-air days fall in May–September, when vegetation is green and large fires are rare. Within every month, risk rises with dryness.
- **What the constraint does:** the model is forbidden to lower risk when it's hotter. Yet with dryness held fixed, every unconstrained Southeast model says +2 °C *lowers* risk (−9 % to −22 %). The constrained model says +5 %.
- **Why it matters:** hotter air at the same dryness is not clearly more dangerous. Southeast summer risk in projections may therefore come from the constraint rather than the data.
- **What a professional would do:**
  - add a climate-driven "green-up" or live-fuel index (e.g. the Growing Season Index used in the US fire-danger system);
  - re-test with temperature unconstrained;
  - check the projected seasonal cycle.

### 5. The model captures only part of the year-to-year swings, so "17 % over-prediction because starts fell" oversimplifies. Severity: medium
- **Year by year:** California's predicted/observed ratio was 0.68 in 2020 and 2.3 in 2022.
- **Spread:** across the 10 held-out years, observed fire-season counts vary three times more than predicted counts. Correlation is 0.63 in California and 0.83 in the Southeast.
- **Why it matters:** it bounds Milestone 4's question "how strongly does climate explain fire".
- **What a professional would do:** report annual tracking, and treat human ignitions and suppression changes as a stated non-climate driver. Power shutoffs and stronger initial attack are plausible causes [Guessing].

### 6. The Southeast climate-model weather gets heat and dryness wrong together; the MBCn trigger will almost certainly fire. Severity: medium (Milestone 5)
- **What MBCn is:** a correction that fixes how variables move together.
- **The evidence:** I re-derived the problem from NASA's raw files. Model heat–dryness correlation is 0.13–0.37, against 0.73 observed. One model even has hotter days more humid.
- **What a professional would do:** plan MBCn for the Southeast now rather than waiting for the trigger.

### 7. The "relative to normal" inputs carry a calendar artefact. Severity: medium-low
- **Cause:** the normal changes abruptly on the 1st of each month.
- **Effect:** the average California day looks −1.1 standard deviations "dry for June" on 1 June and +1.5 on 30 June.
- **Impact so far:** a re-fit with a smooth day-of-year normal gave the same skill, so this doesn't hurt prediction. It will mislead Milestone 4's "which weather matters" analysis, and the constraints partly act on the artefact.
- **What a professional would do:** use a smooth daily normal. It's cheap.

### 8. Smaller items. Severity: low
- **Uncertainty ranges:** they rest on only 5 years and one random subsample. Four Southeast ranges don't even contain their own estimate. A per-year paired table is more honest.
- **Place inputs:** the vegetation inputs identify each cell almost uniquely (663/671), so excluding latitude/longitude doesn't prevent "memorising places". Spatial cross-validation in Milestone 4 will show it.
- **Tuning record:** no record shows which calibration and regularization settings were compared, or their scores.
- **Primary-model decision:** it cites test-year scores. Validation agrees, so no harm was done.
- **Overwritten output:** California v1 output was overwritten in place (it survives in git).
- **Label code:** one line relies on unspecified NumPy behaviour. I verified it's correct today.

## What is done well
- **Clean design:** strictly backward-looking features, and normals and benchmarks from training years only. No leakage.
- **Results reproduce exactly.**
- **Within-cell skill is real:** California fire-season within-cell ranking is 0.72 vs 0.60 for the ERC index.
- **Desert constraint works:** under +2 °C, desert risk rises 37 % with the constraints vs −7 % without.
- **Honest disclosure:** the test-year mistake, starts-vs-size drift and Southeast weaknesses are all reported. The test-year peek changed the headline score by only 0.001.
- **Correct fixes:**
  - the water-year rain features are correct;
  - the rain cap masks 0 Southeast values (no hurricane rain lost);
  - the new dependence and novelty checks are correctly coded.
- **Good judgement calls:** z-scores rather than percentiles (they keep growing in a hotter future), monotonic constraints, and a deliberate "trap" demonstration model.

---

# Part B: Technical appendix (summary)
Confidence labels are the reviewer's. File and line references are to the branch head at audit time.

**B0. Reproduction** [Certain]
- **Saved models:** every test ROC, PR-AUC and calibration ratio checked matches `metrics.csv` (CA HGB 0.8780 / 0.0036 / 1.168; SE 0.9024 / 0.0087 / 1.025).
- **Re-fit:** a fresh CA HGB fit reproduced test 0.8780 / season 0.7987.

**B1. Size stage** [Certain numbers; Likely interpretation]
- **Mean P(big | start) by period, CA.** "Location only" is a logistic regression on the 8 static inputs.

  | Period | Observed | Logistic | HGB | Location only |
  |---|---|---|---|---|
  | Train | 0.089 | 0.089 | 0.089 | 0.089 |
  | Validate | 0.150 | 0.101 | 0.097 | 0.097 |
  | Test | 0.179 | 0.130 | 0.110 | 0.094 |

- **Per year:** observed exceeded predicted in all 10 out-of-sample years.
- **Weather sensitivity:** +2 °C with VPD ×1.13 raises the predicted share ×1.06–1.11 (logistic) and ×1.20–1.23 (HGB).
- **Cause shift in CA ≥ 100-ac starts:**

  | Cause | 1992–2014 | 2015–19 | 2020–24 |
  |---|---|---|---|
  | Human-caused (fires/yr) | 156.6 | 124.2 | 108.2 |
  | Lightning (fires/yr) | 38.2 | 35.8 | 33.8 |

- **References:** Juang et al. 2022 (*GRL* 49); Riley et al. 2013 (*IJWF* 22:894); Balch et al. 2017 (*PNAS* 114:2946).

**B2. Isotonic calibration** [Certain]
- **Staircase:** CA HGB has 38 calibrated levels, the top resting on 10 validation rows with 2 fires. SE's top level, 0.75, rests on 4 rows.
- **Test tail calibration:**

  | Region | Riskiest share of days | Predicted | Observed |
  |---|---|---|---|
  | CA | top 0.1 % | 1.18 % | 0.67 % |
  | SE | top 0.01 % | 12.8 % | 5.8 % |

- **Effect on climate response, +5 °C:** CA HGB raw ×1.96 vs calibrated ×1.74; SE RF ×1.52 vs ×2.25.
- **Lost resolution:** with VPD +10 %, 58 % of CA cell-days keep an identical calibrated probability.
- **Strain-index percentile:** share of CA fire-season days at or above the cell's own p95 has a median of 8.4 % (range 5.2–17 %) calibrated, vs 5.1 % raw. This conflicts with `strain_index.extreme_percentile: 95`.
- **Open protocol conflict:** "refit on all years" leaves no calibration period.
- **References:** Niculescu-Mizil & Caruana 2005 (ICML); Kull et al. 2017 (beta calibration, AISTATS).

**B3. Benchmarks and fairness** [Certain]
- **Ranking:** HGB beats the best published benchmark in the fire season in 10 of 10 out-of-sample years in both regions.
- **Published CA ERC + climatology is effectively climatology** (ERC coefficient −0.05).
- **Climatology is over-shrunk:** a cell's own data gets 4–60 % of the weight.
- **Stronger benchmark** (cell annual rate × regional month shape, + ERC, isotonic-recalibrated):

  | Region | Strong benchmark (all / season) | HGB (all / season) |
  |---|---|---|
  | CA | 0.839 / 0.746 | 0.878 / 0.799 |
  | SE | 0.872 / 0.853 | 0.902 / 0.886 |

- **After equal recalibration:** SE ERC + climatology Brier skill is +0.0017, vs HGB ≈ 0.
- **Log-likelihood skill vs climatology:** HGB +4.6–5.2 % (CA) and +8.7–9.5 % (SE).
- **Within-cell fire-season AUC (val / test):**

  | Region | HGB | ERC |
  |---|---|---|
  | CA | 0.69 / 0.72 | 0.59 / 0.60 |
  | SE | 0.83 / 0.82 | 0.80 / 0.75 |

- **PR wording:** "within the fire season, where season and place can't do the work" is inaccurate, because place still contributes.
- **References:** Gneiting & Raftery 2007 (*JASA* 102:359); Roulston & Smith 2002 (*MWR* 130:1653).

**B4. Desert vs season trap; the temperature constraint** [Certain numbers; Likely physics]
- **SE composition:** the top decile of 30-day VPD falls 92 % in May–Sep. The within-month fire rate rises with VPD in all 12 months.
- **CA composition:** the top decile is 80 % desert (V-A), which confirms CA's trap is a desert trap.
- **Temperature +2 °C at fixed VPD, SE:**

  | Model | Change in risk |
  |---|---|
  | Constrained HGB | +5.6 % |
  | Unconstrained models | −9 to −22 % |

- **CA re-fit with temperature unconstrained:** identical skill. In the SE the constraint decides the sign.
- **+2 °C with VPD ×1.13:** HGB ×1.29 in both regions. CA desert: ×1.37 constrained vs ×0.93 unconstrained.
- **Rain −20 % plus 5 more dry days:** CA ×0.93 overall, via the unconstrained water-year rain features (fuel limitation, partly learned space-for-time). SE ×1.58.
- **Fire models differ structurally:** at +2 °C, ×1.29–1.36 (CA) and ×1.09–1.37 (SE). Carry more than one fire model into Milestone 5.
- **Reference:** Growing Season Index (Jolly, Nemani & Running 2005, *GCB* 11:619).

**B5. Year-to-year tracking** [Certain]
- **CA test predicted/observed by year:** 0.68, 1.37, 2.31, 1.65, 1.09 (validation: 1.01, 1.22, 0.83, 0.93, 1.20).
- **Annual fire-season counts, 10 out-of-sample years:**

  | Region | CV observed | CV predicted | Correlation |
  |---|---|---|---|
  | CA | 0.44 | 0.14 | 0.63 |
  | SE | 0.47 | 0.31 | 0.83 |

- **Possible CA causes:** utility power shutoffs [Guessing] (Abatzoglou et al. 2020, *ERL* 15:094046).

**B6. Calendar-month anomaly reference** [Certain]
- **Within-month sawtooth:** the CA 30-day VPD anomaly runs −1.12 → +1.51 sd within June.
- **Skill:** a smooth 31-day day-of-year reference gives the same skill (test 0.8786 vs 0.8780).
- **Rain features:** `pr_wateryear_to_date` and `pr_prev_wet_season` are nearly collinear in CA summer (Spearman 0.996). That matters for SHAP.
- **Reference:** Epstein 1991 (*J. Climate* 4:365).

**B7. Static descriptors identify places** [Certain]
- **Uniqueness:** 663 of 671 CA cells have a unique LANDFIRE share vector, and all are unique once the normals are added.
- **For Milestone 4:**
  - spatial-block CV (Roberts et al. 2017);
  - spatial predictor selection (Meyer et al. 2019);
  - grouped importance and ALE rather than partial dependence (Apley & Zhu 2020).

**B8. Uncertainty intervals** [Certain]
- **Approximate:** one fixed 5 % negative subsample and 5 year-blocks.
- **Intervals that miss their own estimate:** 2/28 SE PR-AUC and 2/28 BSS intervals exclude their point estimate.
- **Implausibly narrow:** the CA BSS test interval (0.0008–0.0012).
- **Fix:** report per-year values and paired differences.
- **Reference:** Cameron, Gelbach & Miller 2008 (*REStat* 90:414).

**B9. Climate-model dependence; MBCn trigger** [Certain numbers]
- **SE heat–dryness correlation, recomputed from raw NEX files:** 0.13 (ACCESS-CM2) and 0.37 (MPI) vs 0.73 gridMET, matching `dependence_check.csv`.
- **Trigger design:** the PLAN's trigger is under-specified. Schedule MBCn for the SE now (Cannon 2018; François et al. 2020).
- **Novelty check:** correct. At +5 °C, 25 % (CA) and 5 % (SE) of fire-season rows exceed the training maximum of `tmax_mean_30d_anom`.

**B10. Rain cap and water-year features** [Certain]
- **Rain cap:** correct, and 0 SE values masked. In CA the 300 mm floor usually binds; 0–22 isolated spikes per model-scenario are kept (~1e-6 of values).
- **Water-year features:** correct, with no leakage. "Oct–Apr" is California-centric and less meaningful in the SE [Likely minor].

**B11. Process and code** [Certain]
- **Tuning record:** the validation-only re-selection has no committed script or table, was CA-only, and was applied to the SE. Effect on the headline is negligible (0.8769 → 0.8780).
- **Overwritten outputs:** `scripts/train.py` overwrites `milestone3/*.csv`, against the versioning rule.
- **Experiment log:** it lacks a dirty-tree flag or config hash.
- **Label code:** `labels.py` relies on unspecified NumPy duplicate-assignment order. It was verified correct against `np.fmax.at`.
- **Leakage:** none found. "No score above 0.95, so no leakage" is a non-sequitur, but the conclusion holds.

**B12. Status of audit-1 findings (reviewer's assessment)**

| # | Finding | Status |
|---|---|---|
| 1.1 | Desert trap | Resolved for CA's VPD pathway. Misdiagnosed in the SE (season, not desert). Partly re-enters via the unconstrained rain features and the anomaly artefact |
| 1.2 | Size signal | Partly addressed, not resolved |
| 1.3 | Benchmarks | Resolved for ranking; climatology over-shrunk; probability comparison unequal |
| 1.5 | Dependence | Measured correctly; plan MBCn for the SE now |
| 1.7a, 1.7b | Autumn rain memory; rain cap | Resolved |
| 1.7h | Year-block bootstrap | Implemented, but intervals are approximate |
