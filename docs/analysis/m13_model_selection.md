# Milestone 13: choosing 3–5 more climate models (rules, before any download)

Written 2026-12-25, before any climate data was downloaded and before the NEX-GDDP listings were re-read. **Status: proposed. Owner decisions of 2026-12-25 are included (F4, data budget, design check); the independent design check comes before any download.** It makes the rules in `PLAN.md` ("After v1") testable. Where it adds to them, it says so.

Tags: **[Certain]** = read from this repository or a source opened for this document; **[Likely]** = strong inference; **[Guessing]** = filling a gap.

## Problems first
1. **At most 4 models can be added from the seven candidates, not 5** [Certain, given rules F3 and F4 below].
   - UKESM1-0-LL runs on the same atmosphere code (GA7.1) as ACCESS-CM2, which we already use.
   - GFDL-CM4 and GFDL-ESM4 share one atmosphere (AM4), so only one can count.
   - CanESM5 warms faster than the IPCC's "very likely" range.
2. **The Milestone 6 checks can't be reused as written.** C, P1, P2 and E tested the *median of six models*, and D a count across all six, not one model. Applied to one model at a time, they reject models we already use [Certain, recomputed from `hybrid_weather_stats.csv` and `hybrid_risk_stats.csv`]:
   - C (free model) fails ACCESS-CM2 and MIROC6;
   - P1 and P2 fail MPI-ESM1-2-HR, by differences of 0.007 or less;
   - E (free model) fails EC-Earth3 and MRI-ESM2-0.

   The per-model limits below are therefore new.
3. **Passing the screen will not mean a model is good** [Likely]. The correction is fitted on the same 1991–2014 data the screen looks at, so many statistics match almost automatically (audit finding 6.6). The screen catches broken files, odd day-to-day behaviour and correction failures. It can't show that a model's *future* is right. Expect most candidates to pass.
4. **More models can lower "agreement" with no change in the climate.** The 80 % rule needs 5 of 6 models (83 %), but 8 of 9 (89 %) or 8 of 10 (80 %). If every model were a coin flip, those would "agree" 22 %, 4 % and 11 % of the time.
5. **The fitted fire models are not on this computer,** and the documents only record risk files being backed up, not the models [Certain for this computer; Likely for the backup]. "Not retrained" then means rebuilding the *same* model and proving it is the same (see "Before screening").

## Step 1: hard filters (file listings and file headers only)
A model must pass all of them.

| # | Filter | Source of the rule |
|---|---|---|
| F1 | `tasmax`, `tasmin`, `pr`, `hurs`, `sfcWind` present for every year of historical 1991–2014 and of ssp245 and ssp585 2015–2100, all from one member and one grid | `PLAN.md` |
| F2 | Not on the "consistently poor" list of Gallo et al. 2023: INM-CM4-8, INM-CM5-0, IPSL-CM6A-LR, MPI-ESM-1-2-HAM | `PLAN.md` |
| F3 | Doesn't use the same atmosphere model generation as one of the current six. Of two candidates that share one, only one can be chosen | `PLAN.md` says "same model family"; **this is the working definition** |
| F4 | Transient climate response (TCR) inside 1.2–2.4 °C, the IPCC AR6 "very likely" range | **New; confirmed by the owner, 2026-12-25** |
| F5 | Published warming-level years (Hauser et al., the table already used) cover the exact member. Not reaching +2 °C in a scenario is not a failure: the model then votes with the scenario that does, as now | **New;** without them the +2 °C headline can't be computed |

**TCR** is how much a model has warmed when CO₂ has doubled gradually. It describes this century better than long-run sensitivity (ECS) does.

**Why F3 uses "atmosphere generation" rather than "family".** Read broadly, families in Kuma et al. 2023 (Fig. 2) are very large. CNRM, EC-Earth3 and MPI share one; NorESM2, TaiESM1 and FGOALS-g3 share another. That reading would leave only GFDL and CanESM5, too few for this milestone, and would also call two of our current six duplicates.

**Expected result, to be confirmed from the listings:**

| Candidate | TCR (°C) | Atmosphere | Related to | Expected |
|---|---|---|---|---|
| NorESM2-MM | 1.22 | CAM6 | TaiESM1 (older CAM5); distantly FGOALS-g3 | Screen |
| GFDL-ESM4 | 1.63 | AM4 | GFDL-CM4 (same) | Screen; reserve for CM4 |
| CNRM-ESM2-1 | 1.83 | ARPEGE-Climat 6.3 | EC-Earth3 (shared ancestry, separate version) | Screen |
| GFDL-CM4 | 2.00 | AM4 | GFDL-ESM4 (same) | Screen |
| TaiESM1 | 2.27 | CAM5 | NorESM2-MM (newer CAM6) | Screen |
| CanESM5 | 2.71 | CanAM5 | none | **Out: F4** |
| UKESM1-0-LL | 2.77 | GA7.1 | ACCESS-CM2 (same) | **Out: F3 and F4** |

- Current six, for comparison: FGOALS-g3 1.50, MIROC6 1.55, MPI-ESM1-2-HR 1.64, MRI-ESM2-0 1.67, ACCESS-CM2 1.96, EC-Earth3 2.30.
- **A correction to our own documents:** `DATA_DECISIONS.md` set CNRM-ESM2-1 aside as "hot". Its ECS is high (4.79 °C) but its TCR is inside the AR6 "likely" range (1.4–2.2 °C), so it isn't excluded here.
- **"Not on the poor list" is weak evidence.** Gallo et al. tested 16 models. GFDL-CM4 was among the best. I didn't find NorESM2-MM, TaiESM1 or GFDL-ESM4 named in the parts I could read, so they are probably untested rather than approved [Likely].
- **Members, grids and calendars** are recorded at this step. Listings give the member and grid. The calendar is only in the file header, which can be read without downloading data. If GFDL-CM4 is offered on two grids, use `gr1`.
- **A 360-day calendar would crash the current code** (`projections.to_datetime` can't represent 30 February). UKESM1-0-LL probably has one [Likely]. Any eligible model that has one stops the run for a fix and a test.

## Before screening: prove the fire model is the same one
1. Look for `milestone5a_v1.joblib` in the private dataset. If it's there, use it.
2. If not, refit with the same data, settings, random seed and locked package versions. Accept it only if it reproduces the stored observed-weather risk files (`milestone5b_v1/hindcast_Hall_*.nc`), for both regions and both versions:
   - at least 99.9 % of cell-days within 0.001 in logit units (the files store steps of 0.0005);
   - regional fire-season mean risk within 0.1 %.
3. If it fails, stop and tell the owner. New models scored with a different fire model can't be mixed with the old six.
4. Back the accepted model files up to the private dataset.

## Step 2: screening on historical runs
Same cleaning, bias correction and years (1992–2014) as the current six. California uses QDM. The Southeast uses the hybrid in its pooled form, which isn't re-chosen. QDM and MBCn are computed alongside because the checks need them.

**How the limits were set:** the worst value among the current six, plus a margin for noise. Without the margin, a seventh model just as good as the six would miss any one limit about 1 time in 7. **So the current six pass by construction.** The limits ask "is this model clearly worse than ones we already accept?", not "is it good?".

*Free / constrained* are the two fire-model versions. |log ratio| is distance from the observed-weather value; 0.10 is about 10 %.

### Must pass (both regions)
| Check | Pass if | Current six |
|---|---|---|
| Files complete | 120 files per region, no missing days, units as expected | all |
| Cleaning | Share of values masked or clipped ≤ 0.1 % for every variable | ≤ 0.03 % |
| Impossible days (tmin > tmax) after correction | ≤ 0.1 % of cell-days | ≤ 0.025 % (Southeast) |
| **A.** Rain kept (Southeast) | Identical to QDM | all |
| **B.** Heat–dry-air link (Southeast) | Hybrid closes ≥ 50 % of the gap from QDM to gridMET | 73–86 % |

### Scored checks, California (QDM)
| Check | Limit, free / constrained | Worst of current six |
|---|---|---|
| CA1. Fire-season mean risk, \|log ratio\| | ≤ 0.11 / 0.11 | 0.052 / 0.053 |
| CA2. 90th percentile of daily regional risk, \|log ratio\| | ≤ 0.19 / 0.19 | 0.088 / 0.100 |
| CA3. Mean number of extreme cells, \|log ratio\| | ≤ 0.28 / 0.31 | 0.206 / 0.220 |
| CA4. Clustering: extreme cells on the 99th-percentile day, own thresholds, \|log ratio\| | ≤ 0.32 / 0.38 | 0.248 / 0.289 |
| CA5. Day-to-day persistence of VPD, difference from gridMET | ≤ 0.09 | 0.038 |
| CA6. Year-to-year swings of fire-season VPD, \|log ratio of SD\| | ≤ 0.72 | 0.513 (MIROC6) |
| CA7. Strain realism (5b test 6.3) | Not flagged in both fire-model versions | 1 flag (MRI-ESM2-0, constrained) |

### Scored checks, Southeast (hybrid)
| Check | Limit, free / constrained | Worst of current six |
|---|---|---|
| **C.** Clustering, log(hybrid / QDM) | ≥ −0.17 / −0.10, the typical loss under MBCn, the method the hybrid replaced | −0.116 / −0.065 |
| **P1.** Fire-season VPD persistence, difference from gridMET | ≤ 0.16 | 0.106 (MPI-ESM1-2-HR) |
| **P2.** Swings of 30-day VPD, \|log ratio of SD\| | ≤ 0.40 | 0.298 (MRI-ESM2-0) |
| **D.** Strain realism, 1991–2014 baseline | Not flagged in both fire-model versions | 0 flags |
| **E.** Fire-season mean risk, \|log ratio\| | ≤ 0.18 / 0.23 | 0.138 / 0.152 |
| SE6. Year-to-year swings of fire-season VPD (QDM), \|log ratio of SD\| | ≤ 0.80 | 0.596 (FGOALS-g3) |

- **Margins:** for CA1–CA3 and E, the gridMET odd-versus-even-year difference for that statistic. CA4 borrows CA3's margin. CA6 and SE6 use the sampling error of a ratio of two 23-year standard deviations (0.21). CA5, P1 (0.05) and P2 (0.10) are judgement calls [Guessing].
- **Two-version checks** count as one miss even if both versions miss.
- **Reported, no limit:** the seasonal cycle by month, summer persistence, the wet/dry contrast, and Milestone 6's original median versions of C, P1, P2, D and E for the candidates together.

### Result for each model
| Result | Rule |
|---|---|
| **Pass** | Every must-pass check, and no scored check missed in either region |
| **Borderline** | Every must-pass check, and exactly one scored check missed across both regions. The owner decides, with the number shown |
| **Fail** | Any must-pass check fails, or two or more scored checks are missed |

The same models are used in both regions, so failing in one region fails the model. An A or file failure is first checked as a possible bug. **No limit moves after results are seen.** If fewer than 3 models are eligible, stop and ask the owner; don't loosen the rules or add candidates silently.

## Step 3: choosing among the models that pass
1. **One GFDL model.** GFDL-CM4 if it passes, otherwise GFDL-ESM4. CM4 ranked among the best for fire weather in Gallo et al., and its TCR adds more to the spread: ESM4's (1.63) is almost the same as two models we have.
2. **Keep the spread of warming.** The final set must include the lowest-TCR and the highest-TCR models that passed.
3. **Take all that remain, up to 4.** Target 4, giving 10 models; 3 gives 9.
4. **The owner makes the final choice** from the table. Future fire-risk results play no part, because they won't exist yet.

If the expected four are chosen (NorESM2-MM, CNRM-ESM2-1, GFDL-CM4, TaiESM1), TCR would span 1.22–2.30 °C instead of 1.50–2.30, and its mean would barely move (1.77 to 1.79). The extra spread is all on the *slow*-warming side.

**Limits of this rule**
- McSweeney et al. 2015 keep the range of both temperature **and rainfall** change. `PLAN.md` keeps only warming. Rainfall change would need the future files, so its spread is reported afterwards and not used to choose.
- At a fixed +2 °C, warming speed mostly drops out. TCR spread matters most for results by date (2041–70, 2071–2100) and for time of emergence.

## Rules for the new ensemble (fixed now)
- **Unchanged:** one vote per climate model, the 80 % sign rule, S/N ≥ 1 with S/N ≥ 2 as the stricter test, baselines (California 1991–2020, Southeast 1993–2020), "few runs" below 4 models.
- **Emergence needs a new count.** The code has "at least 4 of 6" written in, chosen so that the median is a real year. The same reason gives **more than half**: 5 of 9, or 6 of 10. A two-thirds version (6 of 9, 7 of 10) is reported as a sensitivity, since 4 of 6 is also two-thirds.
- **Is a change real or luck of the draw?** Every headline number is also computed for every possible set of 6 models from the full N (210 sets if N = 10). If the old 6-model number sits inside the middle 90 % of those, the write-up says the change is no bigger than the luck of which six were picked.
- **Agreement** is shown as a count and a share, with the coin-flip rate from problem 4, so 5 of 6 and 8 of 10 aren't read as the same evidence.
- **Methods for new models:** the same set as the current six (QDM and MBCn in both regions, plus the hybrid in the Southeast). The sensitivity rows need them, and adding them later would mean downloading everything again.

## Download estimate
Based on the actual transfers in `data/manifest/*.csv`: 0.43 GB per model for historical and 3.10 GB for both futures, both regions together.

| Item | Expected plan | Largest case (7 screened, 5 added) |
|---|---|---|
| Restore observed data and old summaries from the private dataset | about 1.4 GB | about 1.4 GB |
| Historical runs | 5 models: 2.2 GB | 7 models: 3.0 GB |
| Futures | 4 models: 12.4 GB | 5 models: 15.5 GB |
| **Total for this milestone** | **about 16 GB** | **about 20 GB, at the limit** |

- **Budget (owner, 2026-12-25):** no hard limit. The whole project can use around 80 GB, or more if needed. The documents record about 57 GB of downloads so far (38.95 in Milestone 1, 4.77 in Milestone 4, 0.59 in Milestone 5b, 13 in Milestone 6), plus a 13 GB re-pull in Milestone 5a. This milestone stays under the downloader's 20 GB stop.
- **Keeping files (owner, 2026-12-25):** delete raw files once they aren't needed, but keep them if there's a decent chance of needing them again. The Southeast climate files have already had to be fetched again twice (Milestones 5a and 6), so the new models' cropped files (about 15 GB) are **kept until the results audit is finished**, then deleted. This replaces "delete after each model".
- **Running total:** reported after every download, under `milestone_13` in the transfer ledger. The ledger file isn't on this computer, so it starts from zero here.
- **Guard to add:** if NASA's cropping service fails, the downloader falls back to whole-globe files of about 0.25 GB each, roughly 30 GB for one model's historical run. That fallback will be turned off for this milestone, so a failure stops the run.
- **Uploads** to the private dataset: about 2 GB of risk files per model. Not counted as downloads.

## Sources
- **Opened for this document:**
  - Kuma, Bender & Jönsson 2023, *JAMES* 15, e2022MS003588 (Fig. 2, code genealogy).
  - Hausfather et al. 2022 supporting data, Zenodo 6476375 (TCR, ECS and screening ranges per model); ranges also in the authors' Carbon Brief article.
  - Gallo et al. 2023, *GMD* 16:3103. Part of the text only; the model table is an image I couldn't read.
- **Not opened:** McSweeney et al. 2015, *Climate Dynamics* 44:3237. The site blocked access, so its method is described from search-result excerpts of the abstract.
