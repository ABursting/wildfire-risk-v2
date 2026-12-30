# Project changelog

A chronological record of how this project, its objectives and its working process have evolved. Newest entries go at the top. Each entry says **what changed**, **why**, and, where relevant, **who decided**.

How this differs from the other docs:
- `docs/AI_PROCESS.md` focuses on the split of work between me and the AI agents, and the mistakes caught.
- `PLAN.md` holds the current plan, while this file records how the plan got there.
- Git history records individual code changes.

---

## 2026-12-30: Milestone 13, ten climate models instead of six
- **What changed:** the owner chose to add NorESM2-MM, CNRM-ESM2-1, GFDL-CM4 and TaiESM1. Their future weather was downloaded, turned into daily risk with the unchanged fire model, and the ensemble, emergence and strain results were re-run as new `milestone13` outputs. Nothing published was overwritten, and the README and website still show six models.
- **What we learned** (`docs/analysis/m13_results.md`):
  - The headline results hold. California at +2 °C: ×1.19 / ×1.34 (was ×1.19 / ×1.32), all 10 models up.
  - The Southeast's present fire season under the temperature-free model is still unsettled (7 of 10 models up at +2 °C).
  - TaiESM1 raises the top of the late-century range in both regions.
- **Who decided:** the owner chose the models; the comparison rules were fixed on 2026-12-25.
- **Results audit run early** (owner, 2026-12-30): before the merge, not after as `PLAN.md` planned. It confirmed the numbers and the conclusion, and asks for corrections to the write-up (`docs/audits/findings.md`, 8.1–8.5).
- **Still open:** those corrections, and whether the README and website move to ten models.

## 2026-12-29: Milestone 13, candidate climate models screened
- **What changed:**
  - Seven candidate climate models were checked against the rules of 2026-12-25. Two are out before screening (CanESM5 and UKESM1-0-LL warm too fast). Four pass: NorESM2-MM, CNRM-ESM2-1, GFDL-CM4, TaiESM1. GFDL-ESM4 is borderline (its California fire season runs too long). Results: `docs/analysis/m13_screening_results.md`.
  - The final fire model had never been backed up. It was rebuilt, reproduces the stored risk exactly in both regions, and is now in the private dataset.
  - New code: `scripts/screen_models.py`, `scripts/fire_model_check.py`, and `scripts/download.py --pull --include` (restores only the files asked for).
- **What we learned:** the screen hardly selects, as the rules predicted. The four that pass are the four expected before downloading, and they lean towards slower warming.
- **Not changed:** no limit was moved. No future climate data has been downloaded, and no published result or website number has changed.
- **Downloads:** 4.27 GB so far for this milestone; about 19 GB expected in total, close to the 20 GB stop.
- **Who decided:** the limits were approved by the owner on 2026-12-25. The choice of models is open (owner).

## 2026-12-25: Milestone 13 design check, fixes made
- **What changed in the rules** (`docs/analysis/m13_model_selection.md`; report in `docs/audits/2026-12-25_milestone-13-design/`):
  - old-versus-new comparison uses the average of the models; the first version could never report a real change;
  - emergence shares are compared only between groups of six models under one rule;
  - Southeast summer dryness is now screened; overlapping checks can't fail a model on their own;
  - a near-miss rule for a rebuilt fire model, and a timing run on one current model before futures are downloaded (expected total about 18 GB).
- **What changed in the code:** run names moved to `config/` (`runs`, `ensemble`, `config/profiles/`); scripts take `--profile` and refuse to overwrite finished tables; the download manifest keeps rows for files that aren't on the disk; the whole-globe download fallback can be turned off. The default settings still describe the published six-model run.
- **Why:** an independent reviewer found one test that couldn't fail and scripts that could replace the tables behind the website.
- **Who decided:** the owner approved all the reviewer's fixes. Where the milestone runs is still open.

## 2026-12-25: Milestone 13 started (more climate models), rules proposed
- **What changed:** `PLAN.md` gains Milestone 13, moved up from "After v1". `docs/analysis/m13_model_selection.md` proposes the filters, per-model screening limits, selection rule and download estimate. Nothing has been downloaded.
- **Why:** six models is a small ensemble, and results such as the Southeast's +2 °C fire season turn on one or two of them.
- **Additions to the earlier rules, not yet approved:**
  - a limit on how fast a model warms (TCR 1.2–2.4 °C);
  - a working definition of "near-duplicate" (same atmosphere generation);
  - per-model versions of the Milestone 6 checks, which tested the six models together.
- **Owner decisions (same day):**
  - exclude models outside the TCR range (confirms the first addition above);
  - data: no hard limit, around 80 GB for the whole project; delete raw files when done unless they're likely to be needed again (`CLAUDE.md` updated);
  - an independent design check before any download.
- **Who decided:** the owner, as listed; the agent drafted the rules.

## 2026-12-22: Going public, with the website on GitHub Pages
- **What changed:**
  - The repository goes public.
  - The report site is published to GitHub Pages by a workflow (`.github/workflows/pages.yml`, `scripts/build_pages.py`) on every push to `main`. Only `site/report/` and the data it reads are published; the prototypes stay in the repository.
  - The README links the live site, and its description of the owner's role now matches the record (backlog item fixed).
- **Privacy sweep re-run** over all 158 commits:
  - no credentials, no data or model files, and nothing over 5 MB;
  - nothing from the private decision log or interview materials;
  - the owner had already accepted the email on 4 early commits and the legacy v1 paths.
- **Deliberately not done:**
  - the remaining wording backlog (owner: low priority);
  - a licence (owner: the code stays under default copyright).
- **Who decided:** the owner (go public now, keep refining the site in public, no licence, skip the wording pass except the role sentence). The agent set up the publishing.

## 2026-12-08: Website report version built to the owner's structure
- **What changed:** `site/report/`, built on prototype B. The page runs, in order:
  - the question, three California finding cards and a small notice;
  - the full explorer;
  - the key findings (four charts);
  - expandable sections: the question, data, how the model works, and accuracy, which holds the replays.
- **Removed from the site, still in the repository docs:** separate sections on the audits, the limits and "Built with AI". The key caveats stay next to the findings they qualify.
- **Phone fixes:**
  - tap to zoom, drag and pinch on the map;
  - "no change" shown as a neutral grey in dark mode;
  - dark mode follows the page theme.
- **Data:** the site files gained the accuracy numbers (from the Milestone 4 tables) and the strain baselines. Nothing else changed.
- **Why:** the owner's structure (2026-12-08), from their analysis-report format, so visitors see the findings first without every control at once.
- **Who decided:** the owner set the structure; the agent built and tested it.

## 2026-11-24: Website prototypes A and B; final format to be an analysis report
- **What changed:**
  - Two website prototypes were built from one shared brief:
    - A: the agent's default approach;
    - B: the same, plus four reputable design skill sets.
  - Both read the same data, including a new browser-replay export. Both pass their own tests (123/123 and 242/242).
  - The owner then decided that the final site will be an analysis report, with key findings and figures first and the interactive explorers below. That design work is deferred to just before publication.
- **Why:** both prototypes put every control up front. A report format guides visitors through the findings first. The A/B comparison remains useful evidence of what the design skills changed.
- **Who decided:** the owner (two versions, the skill set for B, the report format, and the deferral); the agent built and compared the prototypes.

## 2026-11-23: Combined audit; Southeast baseline 1993–2020; wording backlog
- **What changed:**
  - The combined results and public-claims audit ran (`docs/audits/2026-11-23_combined-results/`).
  - **Southeast baseline is now 1993–2020** (was 1991–2020). 1992's Feb–Apr is missing, which had inflated every Southeast ratio by 0.02–0.05. New tables: `milestone6/milestone6_v2/`; v1 kept.
  - **Headline effect:** Southeast +2 °C fire-season risk is now ×1.04 (temperature-free, only 4 of 6 models agree on an increase) to ×1.15 (constrained); whole year ×1.14–1.24.
  - The Southeast strain index is labelled "validated for Feb–Apr and Oct–Nov" only.
  - Stricter emergence numbers (S/N ≥ 2) are shown beside the headline; the whole-year ratio is on the website's Southeast panel; the hybrid's caveats are disclosed; small text fixes.
  - New `docs/PRESENTATION_BACKLOG.md`: wording-only decisions are collected there and settled together before publishing.
  - Process departure recorded: the website (M9) and replays (M10) were built before this audit (audit finding 6.9).
- **Why:** audit findings 6.1–6.9.
- **Who decided:** the owner (2026-11-23), on the agent's recommendations; 6.8 deferred and the backlog rule are the owner's.

## 2026-11-19: Milestone 6 (ensemble, uncertainty, time of emergence) complete, PR opened
- **What changed:**
  - Both regions now have one-vote-per-climate-model ensemble tables, model agreement by place, sources of spread, and time of emergence (`docs/ENSEMBLE.md`).
  - The Southeast runs on the new hybrid weather correction.
  - The website has Southeast data, and the README has Southeast results.
  - Scripts that add a method to an earlier run now write separate, suffixed tables instead of overwriting.
- **What we learned:**
  - **California:** change is clear early. By 2090 under high emissions, 61–89 % of cells have emerged.
  - **Southeast:** change is smaller and slower. Fire-season risk rises ×1.06–1.18 at +2 °C, and 10–51 % of cells emerge by 2090 under high emissions, first in southern Florida and the Louisiana coast.
  - **Largest uncertainty:** at +2 °C it is the fire model in California and the climate model in the Southeast.
- **Not done:** optional step 4 (change drivers), which needs about 6.6 GB more data. Owner to decide.
- **Who decided:** the owner set the rules and outcome table beforehand; the agent ran them.

## 2026-11-19: Southeast main input becomes the rain-preserving hybrid
- **What changed:** the hybrid weather correction passed every pre-stated check (A–E, P1, P2) in all six Southeast climate models, so under the owner-confirmed outcome table it replaces QDM as the Southeast's main input for risk and strain; QDM and MBCn stay as sensitivity rows. The remaining 11 GB of scenario files are downloaded one climate model at a time to stay within disk space.
- **Why:** it fixes most of QDM's too-weak heat–dry-air link (73–86 % of the gap) without MBCn's loss of fire-weather clustering, and its historical risk level is the closest of the three to gridMET-driven risk.
- **Who decided:** the rules and outcome table were confirmed by the owner on 2026-11-19, before the results; the agent applied them.

## 2026-11-18: Scope of the first public version
- **What changed:**
  - **v1 keeps:**
    - the Southeast MBCn hybrid;
    - the ensemble on the current 6 climate models;
    - a time-of-emergence map;
    - optionally, per-place change drivers;
    - one combined results-and-public-text audit, replacing two separate audits;
    - the core website with a decade slider;
    - the fire-season replay, including a season the model got wrong;
    - the README;
    - CI.
  - **Moved to "After v1"** (`PLAN.md`):
    - more climate models;
    - the Southeast drought input;
    - the California strain test or redesign;
    - firefighting and fire size;
    - the live daily map;
    - pipeline tooling;
    - the yearly slider and per-location drivers;
    - "Ask the map".
- **Why:** to publish a credible, presentable first version sooner. The items kept give the most credibility or visible value per day of work.
- **Who decided:** the owner, from the agent's ranking.

## 2026-11-15: Owner decisions after Milestone 5b
- **What changed:**
  - **The Southeast MBCn hybrid** is the first step of Milestone 6, after a design check.
  - **California's strain results are relabelled** "simultaneous extreme fire weather (not validated as resource strain)".
  - **The hindcast risk files** are stored on Hugging Face.
- **Why:**
  - The 5b hybrid rule fired for the Southeast. Building the hybrid in Milestone 6 avoids downloading the Southeast climate files twice and staying over the 20 GB budget.
  - California's index failed validation.
- **Who decided:** the owner.

## 2026-11-11: Milestone 5b, the simultaneous-fire strain index (PR pending owner review)
- **What changed:**
  - **Index computed:** for every 5a run (6 models × 2 scenarios × QDM/MBCn × both fire models), and for gridMET hindcasts from the 1992–2014 fits and from the refit.
  - **Validation:** run exactly as designed in `docs/STRAIN_INDEX.md` §6. Details left open were committed before running (`docs/analysis/m5b_rules.md`).
- **What was learned:**
  - **California's index is not validated.** It doesn't track the national PL better than the calendar does, or track same-region active fires.
  - **The Southeast's index is validated** against same-region active fires (strong).
  - **High-strain days per year** (baseline about 18):
    - California: +17 to +26 at +2 °C;
    - Southeast: +3 to +10 at +2 °C, and +11 to +31 at +3 °C.
  - **The pre-stated MBCn-hybrid rule fired for the Southeast.**
- **Who decided:** the agent ran the owner's design (decisions D, M–P), with rules fixed in advance. Building the hybrid is the owner's decision.

## 2026-11-11: Milestone 5a complete (projections of fire-start risk)
- **What changed:**
  - **Projections:** daily fire-start risk was projected to 2100 for California and the Southeast:
    - 6 climate models × 2 emission scenarios;
    - QDM and MBCn bias correction;
    - the temperature-free and temperature-constrained fire models.

    Write-up in `docs/PROJECTIONS.md`; daily risk files on Hugging Face.
  - **Follow-up checks on all 6 climate models** (rules committed before running):
    - *refit sensitivity:* the rule fired only for the Southeast at +4 °C and for its temperature-free model in the late century under ssp585, where both fits now form the range;
    - *dry-spell safeguards:* they produce most of the gap between the two fire models in both regions. The owner treated this near-tie as an escalation; the "safeguards off" numbers are shown as sensitivity rows;
    - *Southeast March:* the flat March risk is mostly the temperature-free model's learned "hot means summer" shortcut, a suspected artefact. The summer rise is driven by air dryness, in both fire models.
- **What was learned:**
  - **California:** at +2 °C, fire-season risk rises ×1.19–1.33.
  - **Southeast:** the season changes shape. Its fire-season months rise ×1.02–1.14 at +2 °C and the whole year ×1.09–1.28, while May–October rise ×1.8–3.0 by late century under ssp585.
  - **The width of every range** (free vs constrained) rests mostly on the dry-spell safeguards.
- **Who decided:** the owner (decisions G, I–L, P; post-audit 1a, 2b, 3b, 4a+b, 5; escalation and pre-approval of the merge, 2026-11-11). The checks and their rules were written by the agent.

## 2026-11-10: Owner decisions after the Milestones 4–5a results audit
- **What changed:**
  - Southeast results will be reported for both fire models with month-by-month and whole-year changes, not only the fire-season ratio, because the season lengthens into summer.
  - The Southeast bias-correction headline changed from MBCn to QDM and MBCn side by side. QDM is the main input to 5b, because MBCn loosens the clustering of extremes that 5b counts.
  - The dry-spell safeguards stay and their effect is documented.
  - The refit's effect on the projections will be measured on all 6 climate models in both regions.
  - A check of why Southeast March risk barely rises was added.
  - Audit instructions now require one report, sent once.
- **Why:** findings 4.1–4.6 of the [results audit](audits/2026-11-10_milestones-4-5a/report.md).
- **Who decided:** the owner. The rules for the follow-up checks were written by the agent and committed before running.

## 2026-11-10: Milestone 5a owner decisions (tentative), decision P, and the upload
- **Uploaded:** the daily risk files, as version 1 (8.3 GB) on Hugging Face.
- **Tentative, to confirm after the results audit of Milestones 4–5a:**
  - size the dry-spell safeguard's effect on California first;
  - show both Southeast fire models;
  - headline weather correction: QDM for California, MBCn for the Southeast.
- **Owner decision P (design-check finding 3.4, option c):** three strain-index weightings, each with its own validation verdict:
  - by expected fire starts (crews sent out);
  - by starts × typical fire duration (crews tied up);
  - by starts × typical acres burned (scale).

  Implemented on branch `milestone-5b-prep`.
- **Idea for later:** a Southeast drought input, e.g. the Keetch–Byram Drought Index (`PLAN.md`).
- **Decided by:** the owner.

---

## 2026-11-10: Design check findings adopted
- **What:** the owner adopted every design-check change the reviewer and the agent agreed on:
  - **strain-index design:** findings 3.1–3.3, 3.5 and 3.6, on branch `milestone-5b-prep`;
  - **Milestone 6:** a fixed rule for choosing the extra climate models and for combining the ensemble (3.7, `PLAN.md`).
- **Still open:** unit weights, starts vs firefighting demand (3.4).
- **Decided by:** the owner.

---

## 2026-11-10: Audit instructions and planned audits
- **Added** `docs/audits/INSTRUCTIONS.md`: two audit types, a **design check** (before expensive runs or new rules; reads the plan) and a **results audit** (before outputs feed later work or go public; runs sampled checks). It says when to use each, and has the reviewer first check that the requested type fits, asking the owner to confirm or switch if not.
- **Added** planned audits to `PLAN.md`:
  - a results audit of Milestones 4–5a before the 5a merge;
  - a design check of 5b and the Milestone 6 model choice;
  - a results audit after Milestone 6;
  - a claims-only audit before going public.
- **Why:** Milestones 4 and 5a had not been audited, and later milestones consume their outputs. Design checks are cheaper, and would have caught 5a's lightning-only residual check, which could not answer its question.
- **Decided by:** the owner, on the agent's suggestion.

---

## 2026-11-10: Owner decision P (strain-index weightings)
- **What:** three strain indexes instead of one, each with its own validation verdict:
  - weighted by expected fire **starts** (decision N: crews sent out);
  - by starts × typical fire **duration** (crews tied up);
  - by starts × typical **acres** burned (scale).
- **Why:** the design check found the starts weights favour valley grass-fire areas over mountain areas, whose long fires tie up resources (finding 3.4). The owner wants both sides measured, and noted that starts alone reflect the need to deploy, not the size of the job.
- **Decided by:** the owner (option c), 2026-11-10, before any strain-index results.

---

## 2026-11-10: Strain-index design amended after the independent design check
- **What changed** (`docs/STRAIN_INDEX.md` §6, `config/`, `src/wildfire/strain.py`), before any risk series was seen:
  - **validation hindcast:** uses the projection setup fitted on 1992–2014 (finding 3.1);
  - **climate-model realism flag:** fixed, so it no longer flags realistic models most of the time (3.2);
  - **overall rule:** one "validated" rule per region (3.3);
  - **reporting:** the regional total and high days by month are reported, and missing days are dropped (3.5, 3.6).
- **Why:** design check of 2026-11-10 (`docs/audits/2026-11-10_milestone-5b-design/`).
- **Decided by:** the owner approved every change the reviewer and the agent agreed on. Still open for the owner: unit weights, starts vs firefighting demand (3.4).

---

## 2026-11-08: Owner decision O (how strict "validated" is)
- **What:** every strain-index validation statistic is graded weak / moderate / strong by bands fixed in advance (ρ 0.2 / 0.4; AUC gain over the calendar benchmark 0.02 / 0.05; area-level AUC 0.6 / 0.7). Public results may call the index "validated" only if a test passes *and* is at least moderate; a weak pass is "weakly related". The validation design (`docs/STRAIN_INDEX.md` §6) is approved with this addition.
- **Why:** the original pass rule (reliably above zero) could be met by a barely related index.
- **Decided by:** the owner, choosing the agent's recommended option B (of A: pass/fail only; B: add grades; C: require matching real fires' agreement with PL).

## 2026-11-06: Containment dates recovered from incident records (decision M = B)
- **What:** undated fires ≥ 1,000 acres were linked, by IDs FPA-FOD publishes, to ICS-209-PLUS incident reports (1999–2020) and NIFC WFIGS incident records. Real records now back 38 % (CA) and 34 % (SE) of undated fires, including 83 % of CA 2008, 50 % of 2017 and 60 % of 2020.
- **Method:** the report's first "100 % contained" date feeds a *report-anchored* fill rather than being used raw. Raw report dates come weeks early for long federal fires and would undercount CA fire-days by 28 %. Cross-validated, the anchored fill halves the per-fire error and keeps totals unbiased.
- **Learned:**
  - WFIGS is the same source as FPA-FOD's recent dates, so it adds almost nothing.
  - Nothing covers 1992–1998, and ICS-209-PLUS isn't yet published for 2021–2024.
  - Totals barely changed (CA +0.3 %, SE +4.5 %), so the earlier fill was right on average; timing per fire and the uncertainty band improved.
- **Outputs:** `strain_prep_v2` (v1 kept). Data transferred this milestone: 0.59 GB (budget 20 GB).
- **Decided by:** the owner (option B); method details by the agent, tested before use.

## 2026-11-06: Owner decisions M and N (strain index)
- **N (index design):** the owner rejected the agent's equal-weight design, because a desert's worst day isn't as dangerous as a forest's. The owner then proposed the replacement:
  - a unit is extreme when its expected large-fire starts are above its own baseline 95th percentile;
  - each unit is weighted by how much fire its extreme days bring;
  - the headline is the weighted share of the region's fire threat under extreme conditions.
  - The agent added: weights taken from the model (not the fire record, to avoid circularity); the plain count of extreme units kept as a secondary measure; weights re-estimated from future periods as a sensitivity check. Deserts are kept at low weight.
  - The validation design was amended to match, before any risk series was seen.
- **M (missing containment dates):** option B. First recover real containment dates from other fire records (e.g. ICS-209-PLUS incident reports, NIFC's WFIGS incident records); fill only what remains, using predictive mean matching with low/high scenarios.
- **Decided by:** the owner (N proposed by the owner; M chosen over the agent's recommended option A).
- **Process:** a private decision log is started, kept outside this repository (`CLAUDE.md`, "Private decision log").

## 2026-11-06: Milestone 5b preparation (PR "Milestone 5b prep", pending review)
**What was done** (`docs/STRAIN_INDEX.md`), without any projected risk (5a is still running):
- **Daily national Preparedness Level 1992–2024:** audited. No gaps; matches the NICC report's yearly table exactly for 1992–2014 and 2024, within 4 days otherwise. The change-date rebuild reproduces the spreadsheet on 99–100 % of overlap days.
- **Missing containment dates (audit finding 1.7e):** quantified by year, size, owner, cause and GACC. Filled by predictive mean matching (50 draws) with drop/low/high scenarios, a masking test and a sensitivity check.
- **Observed simultaneous fires ≥ 1,000 acres:** daily counts per region, GACC and PSA, 1992–2024.
- **Predictive Service Areas:** assigned to every cell (owner decision D). 100 % coverage; 26 PSAs in CA, 44 in the SE.
- **Strain-index code and reader** for 5a's daily risk files, tested on synthetic data only.
- **Validation design written before any risk series was seen.**

**Learned (problems first):**
- **The gaps aren't random.** They're worst in CA 2020 (55 %) and 2017 (44 %), and in SE 1998–2002 (67–78 %). Dropping undated fires halves CA fire-days in 2017 and 2020.
- **The fill is unbiased in the masking test, but can't be checked** against gaps caused by long durations themselves.
- **Southeast large-fire activity barely tracks the national PL** (rank correlation ≈ 0.16 vs 0.58 for CA), so the national-PL test is secondary for the SE.

**Decided by:** the agent, within `PLAN.md`. **For the owner:** M (how to handle missing containment dates) and N (the extreme-unit and high-simultaneity rules), plus approval of the validation design. *(M and N decided the same day; see the entry above.)*

## 2026-11-05: Milestone 5 split; Milestone 4 merged
- **Milestone 5 split** into **5a** (projections of daily fire-start risk) and **5b** (strain index built from 5a's saved daily risk), each with its own session and PR.
  - **Why:** too large for one session.
  - **Decided by:** the owner, on the agent's suggestion.
- **Milestone 4 PR (#6):** merged by the agent with the owner's explicit approval.

## 2026-11-05: Owner decisions K and L
- **K:** the Southeast primary model gains the green-up index (GSI) in Milestone 5, because it narrows the temperature range (×1.05–1.31 → ×1.05–1.23). It is not a fix for the season trap. California is unchanged. Milestone 5 also bias-adjusts climate-model minimum temperature.
- **L:** projections cover large-fire **starts** only. Fire size is reported as not explained by weather; a burned-area model is a stretch goal.
- **Why:** Milestone 4 results (`docs/VALIDATION.md`).
- **Decided by:** the owner, on the agent's recommendation.

---

## 2026-11-04: Milestone 4 validation and interpretation (PR, pending review)
**What was done** (`docs/VALIDATION.md`):
- **Spatial-block cross-validation:** whole 2° (and 1°) blocks are hidden from training.
- **Grouped permutation importance, ALE and SHAP** for interpretation.
- **Green-up input:** the Growing Season Index (GSI), which needed gridMET minimum temperature (4.77 GB transferred).
- **Fire size:** the fire-size stage gets the weather of the days after discovery (owner decision H).
- **California vs Southeast** comparison table.
- **Reproduction:** the Milestone 3 primary model was refitted and reproduces exactly (test ROC CA 0.877 / 0.797, SE 0.908 / 0.893).

**Learned (problems first):**
- **Fire size is still unexplained:** weather after discovery doesn't explain California's rise in big fires. It predicts 11 % for 2020–24 vs 18 % observed, with no ranking gain. The weather fires met after starting barely changed between periods.
- **GSI doesn't fix the Southeast season trap:** with temperature free, +2 °C at fixed dryness still lowers SE risk (×0.75). By the pre-stated rule it is still recommended for the SE, because it narrows the temperature range (×1.05–1.31 → ×1.05–1.23). It doesn't help California.
- **The safeguards cost California skill on past data** (fire-season ROC 0.820 unconstrained vs 0.797), but the unconstrained model gets there with unphysical directions (longer dry streak → lower risk).
- **Part of California's skill is place knowledge:** in unseen 2° blocks, fire-season ROC falls from 0.798 to 0.744, equal to a climatology that knows the place. Southeast: 0.893 → 0.853, still above that climatology (0.797).
- **Rain works through two opposite channels in both regions:** a wetter last winter raises risk (fuel growth); a wetter year so far lowers it. The raw "rain since 1 October" total mostly tracked the calendar.

**Process:**
- **Experiment log:** `experiments.csv` is now append-only. A read-rewrite had silently changed earlier rows' float digits.

**Decided by:** the agent, within `PLAN.md`. The GSI rule was written in `config/` before running. **For the owner:** decisions K (GSI for the SE) and L (fire size).

---

## 2026-11-04: Second independent audit and Milestone 3 revisions (PR #4, pending review)
**Process.**
- The owner commissioned a second independent audit, scoped to decisions made since the first. Audit material now lives in `docs/audits/`: each report, the reviewer's scripts, and a findings tracker with the status of every finding.
- **Verdict:** careful work; the central claim holds; no leakage. But several conclusions were overstated, and some choices would have distorted the projections.

**Owner decisions:**
- **Primary model:** gradient boosting.
- **F.** Temperature is no longer constrained.
- **G.** Projections and percentiles use raw model scores.
- **H.** The fire-size model gets weather from the days after discovery (Milestone 4); a lightning-only cross-check is added.
- **I.** MBCn for the Southeast in Milestone 5.

**Methods changed (agent):**
- **Fair benchmarks:** stronger climatology, with every forecast recalibrated the same way.
- **New scores:** log-likelihood skill and a per-year win/loss table.
- **Smooth daily normals:** they replace calendar-month normals, which jumped on the 1st of each month.
- **Calibration:** chosen per region by a rule written down before running (California isotonic, Southeast sigmoid).
- **Versioned output folders**, plus a config hash in the experiment log.

**Results (test 2020–2024):** the model beats the strongest benchmark in the fire season in **all 10 held-out years in both regions**.

| | California | Southeast |
|---|---|---|
| ROC-AUC (all days / fire season) | 0.877 / 0.797 | 0.908 / 0.893 |
| Strongest benchmark | 0.835 / 0.743 | 0.866 / 0.843 |
| Log-likelihood skill vs climatology | +3.6 % | +8.7 % |

**Learned:**
- **California's decline in large-fire starts is entirely human-caused;** lightning starts are flat. The lightning-only model still beats climatology (fire season 0.87 vs 0.82).
- **Weather doesn't yet explain the doubling in the big-fire share.**
- **Freeing temperature (F) sharply weakens the warming response** (+2 °C with VPD ×1.13):

  | | California | Southeast |
  |---|---|---|
  | Temperature constrained | ×1.37 | ×1.29 |
  | Temperature free | ×1.21 | ×1.05 |

  Skill on past data is identical, so this is structural uncertainty the observations can't resolve. **Owner decision J (2026-11-04):** carry both versions into Milestone 5 and report a range.
- Decided by: the owner (F–J, primary model, the audit itself); the agent (fixes).

---

## 2026-11-04: Milestone 3 labels and baseline model (PR, pending review)
**Methods.** The first fire-risk models are trained and scored in both regions (`docs/MODEL.md`).
- **Labels:** cell-days with a ≥ 100-acre fire start. Among those, did the fire reach ≥ 5,000 acres (size stage, decision B)? Coastal fires are moved to the nearest land cell, which keeps 81 California and 429 Southeast fires that would have been dropped.
- **Inputs (decision A):** weather, weather relative to each cell's normal, and vegetation (LANDFIRE) plus climate normals. The tree models are constrained so risk never falls as it gets drier, hotter or windier.
- **Results on the held-out 2020–2024 years (ROC-AUC, 0.5 = guessing):**

  | | California | Southeast |
  |---|---|---|
  | Best benchmark | 0.82 (climatology / ERC + climatology) | 0.85 (ERC + climatology) |
  | Gradient boosting, all days | 0.88 | 0.90 |
  | Fire season only: benchmark → model | 0.72 → 0.80 | 0.83 → 0.89 |

  The top 10 % riskiest days hold about 60 % (CA) and 70 % (SE) of large-fire days.
- **The "desert trap" the reviewer predicted is real:** unconstrained weather-only models lower their risk by about 70 % at the highest dryness, in both regions. The constraints and vegetation inputs prevent it.
- **What we learned:**
  - California's large-fire *starts* fell while their *size* rose (9 % → 15 % → 18 % reaching 5,000 acres). Weather explains part of that rise, not all.
  - Southeast starts and burned area both fell.
  - Every model over-predicts California's 2020–24 starts by about 17 %, because starts kept declining.
- **Process changes:**
  - **Calibration:** isotonic instead of sigmoid.
  - **Regularization:** stronger for gradient boosting, after the first run was 3–5× overconfident on its most extreme days. The agent first compared options on the test years (a mistake), then redid the choice on validation years only.
  - **Experiment log:** started (`data/published/experiments.csv`).
- Decided by:
  - the agent, within the plan the owner approved (decisions A–C);
  - **for the owner:** whether gradient boosting replaces the random forest as the primary model.

---

## 2026-11-03: Independent review and Milestone 2 revisions (PR #3, pending review)
**Process.** After an agent mistake surfaced (a rain-cleaning rule that would have deleted real hurricane rain), the owner commissioned an **independent reviewer**: a separate AI agent, briefed only with the objective and each step's stated purpose. Its report is in `docs/audits/2026-11-03_milestones-1a-2/report.md`. Verdict: the approach is sound, with no label leakage, but four issues would distort or overstate the 2100 projections.

**Owner decisions (A–E):**
- **A. Model inputs:** add vegetation/fuel inputs (LANDFIRE) and weather relative to each cell's normal, so the model can't learn "driest air = desert = low risk".
- **B. Fire size:** add a fire-size stage, because California's ≥ 100-acre starts fell while burned area tripled.
- **C. Benchmarks:** stronger baselines (cell-month fire climatology, ERC + climatology).
- **D. Strain index units:** count fire-management units (GACCs / Predictive Service Areas).
- **E. Framing:** report results by global warming level, since two of the six models run hot.

**Methods changed in Milestone 2 (agent):**
- **Rain cap:** now per cell, max(300 mm, 2 × the cell's observed record). It removes 57 California desert spikes and 0 Southeast values.
- **Rain features:** the trailing 183-day rain sum became `pr_wateryear_to_date` and `pr_prev_wet_season`, because the old sum held none of last winter's rain by 31 October.
- **New check of what the correction can't fix (`dependence_check.csv`):**
  - VPD and wind move opposite each other in observations (−0.25 CA, −0.19 SE) but barely in the models (−0.13 to +0.02 CA).
  - In the Southeast, models link heat and dry air far more weakly than reality (0.11–0.38 vs 0.74).
  - QDM *increases* California's year-to-year swings in fire-season VPD (0.16–0.25 vs 0.15 observed).
- **New per-cell novelty check:** by 2071–2100 under SSP5-8.5:

  | Region | Days drier than the cell's own 1992–2014 record | Days drier than anywhere in the region |
  |---|---|---|
  | California | 15–52 % | ≤ 0.9 % |
  | Southeast | 2–19 % | ≤ 2.9 % |

- **Bias tables:** now per model. The odd/even test is relabelled a sanity check, because it can't validate a correction (Maraun & Widmann 2018).
- **Docs corrected:**
  - about a third of the raw VPD gap comes from the VPD formula, not the models;
  - LANDFIRE can't leak labels, so it can be a model input;
  - the model set includes two high-sensitivity ("hot") models.
- **Reproducibility:** `requirements-lock.txt` pins the exact package versions.
- Decided by: the owner (A–E, and the request for an independent review); the agent (the fixes and new checks).

---

## 2026-11-03: Milestone 2 features (PR, pending review)
**Methods.** Observed and climate-model weather now become the same daily fire-weather features on one 25 km grid (`docs/FEATURES.md`).
- **gridMET features, 1991–2024** (training inputs for Milestone 3): VPD, 7/30-day VPD and temperature means, 7/30-day and ~6-month rain, dry streak (float days), 30-day wind 95th percentile. Also the ERC-percentile benchmark and, for California, the offshore-wind diagnostic.
- **Climate models** are cleaned (`clean.py`) and then mapped onto gridMET with **quantile delta mapping**, which keeps each model's projected change. Before mapping, the models' VPD was ~0.36 kPa (~30 %) too low in both regions. After mapping, the bias is inside gridMET's own year-to-year noise in split-sample tests. The count of cells extreme on the same day also went from far too few to realistic.
- **Caveats for Milestone 5:**
  - QDM makes projected rain changes 0.2–7 percentage points wetter than the raw models.
  - On the most extreme California days, the models put too many cells in extreme conditions at once (their weather is spatially smoother than reality), so the strain index should count subregions, not cells.
- **Subregions:** EPA ecoregions grouped by LANDFIRE fire-regime subclass. California has 5 subregions, the Southeast 4. They're used only for reporting and the strain index.
- **Change from the plan:** "monthly wind p95" became a trailing 30-day p95, so the value stays daily and never uses future days. Future features aren't stored; Milestone 5 computes them on demand, saving ~20 GB of disk.
- **Data:** LANDFIRE sample, 8.7 MB, counted against the Milestone 2 cap, which the owner raised to 40 GB.
- Decided by: the owner deferred the cleaning, mapping and subregion methods to the agent and chose LANDFIRE (Option A); the agent chose the subclass level and the details above.

---

## 2026-11-03: Milestone 1 data acquisition, Phase B (PR, pending review)
**Data.** Everything for Milestones 2–5 is downloaded, cropped to both regions, and stored in the private Hugging Face dataset `ABurstin/wildfire-risk-v2-data` so later sessions don't re-download it.
- Transferred **38.95 GB** in total (cap 40 GB; includes the 0.84 GB test run). Stored **20.6 GB** (California 7.2 GB, Southeast 13.4 GB), 6,089 data files per region.
- gridMET 1991–2024 (6 variables), FPA-FOD 7th edition, daily National Preparedness Level 1990–2024, state / ecoregion / GACC boundaries, and NEX-GDDP-CMIP6 for 6 models × historical + ssp245 + ssp585 × 5 variables.
- Audits (shape, dates, NaN %, min / median / max, units) are in `data/published/<region>/audit/milestone1_audit.csv`; manifests with a checksum for every file are in `data/manifest/`.

**Process / code.** The Hugging Face upload was rewritten (`src/wildfire/storage.py`). Through the cloud session's proxy, every upload commit answers "502 Bad Gateway" after ~30 s even though it succeeds, and the library kept re-sending the same files. The new upload sends only files missing on the Hub, in batches, and checks what actually arrived after each one.

**Learned (for Milestone 2).** NASA's bias-corrected climate files contain a few unphysical values: single-day rainfall spikes up to ~1,300 mm/day in California desert cells, one −61 °C night, relative humidity up to ~103 %, and EC-Earth3 ssp585 maxima up to 63 °C in Florida around 2100. These come from the source files, not the download. Milestone 2 needs cleaning rules for them.
- Decided by: the agent, carrying out the owner's instructions (stage order, 40 GB cap, Hugging Face storage). The upload fix and the data-quality flags are agent findings for the owner to review.

**Process.** The owner raised the Milestone 2 download cap from the 20 GB default to 40 GB (`data_budget.approved_overrides.milestone_2`), pre-approved the merge of this PR after the agent's own review of the data flags, and deferred the three Milestone 2 method decisions to the agent: cleaning rules, quantile delta mapping onto gridMET, and Southeast subregions from LANDFIRE fire-regime groups (Option A). Decided by: the owner.

---

## 2026-11-02: Milestone 1a data decisions (PR, pending approval)
**Data sources and methods.** The agent researched and verified the data choices before any download (`docs/DATA_DECISIONS.md`). What changed and what was learned:
- **Climate data:** NEX-GDDP-CMIP6 v2.0, fetched through NASA's server-side subsetting. A test request was ~170× smaller than downloading the global file.
- **Models:** six, the same in both regions: ACCESS-CM2, MPI-ESM1-2-HR, EC-Earth3, FGOALS-g3, MIROC6 (California's assessment set) plus MRI-ESM2-0.
- **Humidity variable:** `hurs` instead of `huss`, because MIROC6 has no `huss`.
- **Training data:** the model trains on observed weather (gridMET, 1992–2024), not climate-model weather. Milestone 2 will add a step that maps each climate model onto gridMET, because NASA corrected NEX-GDDP against a different reference (GMFD).
- **Fire labels:** FPA-FOD 7th edition, cell-day, ≥ 100 acres, all causes. Large fires occur on ~0.06% of cell-days in both regions. The old "prescribed" cause filter matched nothing; FPA-FOD has no such cause.
- **Periods:** train 1992–2014, validate 2015–2019, test 2020–2024.
- **Offshore wind:** NEX-GDDP has no wind direction, so offshore wind becomes a diagnostic only.
- **Strain index (Milestone 5) needs:** daily per-cell risk, ecoregion and GACC subregions, and validation data. Daily National Preparedness Level records exist for 1990–2022 (NIFC spreadsheet), and 2023–2024 can be rebuilt from NICC annual reports. FPA-FOD containment dates give a second, regional validation target.
- **Data budget:** the full download is ~38 GB, above the 20 GB guideline. The owner chose to download everything in Milestone 1 (Option B).
- Decided by: the agent proposed; the owner answered the open questions in session (Option B, offshore wind diagnostic only, other defaults accepted). Formal approval of the PR and the storage choice are still pending.

---

## 2026-11-02: Simultaneous-fire strain index added to projections
**Scope addition.** Milestone 5 now includes a strain index: how many places reach extreme fire risk on the same day, as a proxy for pressure on shared firefighting resources. *Why:* response tends to break down when many fires happen at once and crews are stretched, which is also when international aid gets called in. It's a cheap calculation on the model's own outputs, and it connects the project to emergency management.
- Decided by: me, choosing from two options the agent proposed. The other option, a local "response gap" map of risk vs. distance to fire stations, is not in the plan for now. Station locations don't show staffing or equipment, so it would need careful framing.

## 2026-11-01: Product layer added; first cloud session launched
**Objective shift.** Building the model alone is no longer enough to stand out, since AI tools make that much more accessible. The project goal grows from "a credible research model" to **"a research model delivered as a working public product"**: an interactive website, a live daily risk map, and the engineering that keeps them running.
- Added a product layer to `PLAN.md`:
  - CI and a one-command pipeline (ongoing)
  - Milestone 8: live daily fire-weather risk via a nightly GitHub Action
  - Milestone 9: interactive website on GitHub Pages
  - Milestone 10: fire-season replay animation
  - Milestone 11 (stretch): a Claude-powered "Ask the map" chat
- Portfolio polish moved to the end (Milestone 12).
- Decided by: me, choosing from options the agent proposed.

**Process.** Started this changelog to keep a long-term record of decisions and objectives.

**Process.** Launched the first cloud session (Milestone 1: data decisions, then downloads). It runs unattended. Each phase ends in a pull request that I review, and downloads only start after I approve the data-decisions report. *Why:* long download jobs shouldn't depend on my laptop, and I had cloud credits to use by Nov 4.

**Research.** Added a cited literature review (`docs/LITERATURE_REVIEW.md`, 21 sources). Findings that changed the plan:
- FPA-FOD now has a **7th edition (1992–2024)**, four more years of fire records than planned.
- California's Fifth Climate Assessment uses a vetted five-model set (ACCESS-CM2, MPI-ESM1-2-HR, EC-Earth3, FGOALS-g3, MIROC6), which became the starting shortlist.
- New methods ideas: an area-of-applicability map (where the model is extrapolating), a CA ↔ SE transfer test, results by global warming level, and time-of-emergence maps.
- Added a Milestone 1a "data decisions" step so data choices get researched and approved before any download.

**Process.** Created the GitHub repo (`ABursting/wildfire-risk-v2`, private) and the Milestone 0 skeleton:
- region config files
- package layout and environment
- tests
- README and plan
- agent instructions (`CLAUDE.md`)
- the v1 notebooks and handoff under `legacy/`

Changes are pushed through GitHub Desktop.

## 2026-10-30: v2 refocused on California
**Objective shift.** The primary study region moves from the Southeastern US to **California**, and the Southeast becomes a comparison run of the same pipeline. *Why:*
- California is personally relevant.
- Fire there is closely tied to fuel aridity and VPD, which is well documented in the literature.
- v1's Southeast model projected little change by 2050.

Framed as "a region where climate is a documented fire driver", not "a region chosen for a dramatic result". Results will be reported as they come out.

**Data.** Planned switch from raw MPI-ESM1-2-HR (~100 km) to **NASA NEX-GDDP-CMIP6** (~25 km, bias-corrected, many models), and from ERA5-Land to **gridMET** as the observed reference, which also gives a fire-danger (ERC) benchmark. *Why:* California's terrain needs finer resolution, and pre-corrected data removes v1's bias-correction bugs.

**Process.** Plan to run long milestones in cloud sessions, each ending in a pull request I review.

## 2026-10-27: v1 post-mortem and handoff
Reviewed v1 with an AI agent and wrote a full handoff (`legacy/HANDOFF_v1.md`). Key findings:
- The proxy label was circular, so validation ROC-AUC 0.994 overstated skill.
- A path bug limited training to 2015 only.
- Bias correction never reached the final model.
- Original data and models were gone; only the notebooks survived.

**Objective set:** rebuild as a reproducible v2 for my GitHub portfolio that shows I can direct AI tools on a highly technical project.

## 2026-04: v1 notebook final update
Last edits to the canonical v1 notebook. The project folder with all data and model outputs was later lost.

## 2025-10 → 2025-12: v1 built and presented
Built a wildfire-susceptibility model for the Southeastern US for the NSF-supported Climate Leaders Academy fellowship. It was presented at COP30 and written up in the group's final paper (Dec 13, 2025).
- Built with ChatGPT, by pasting generated cells into Jupyter notebooks.
- Climate data: CMIP6 MPI-ESM1-2-HR, bias-corrected against ERA5-Land.
- Models: random forest + logistic regression.
- Label: a weather-derived proxy.
- Projections: 2021–2050 under SSP2-4.5.
