*Saved verbatim by the building agent; the reviewer was read-only.*

# Design check: Milestone 13, adding climate models

- **Audit type:** design check
- **Scope:** `docs/analysis/m13_model_selection.md` and the Milestone 13 entry in `PLAN.md`, at commit 4c0f2f6
- **Date:** 2026-12-25
- **Step 0:** matched. `PLAN.md` plans this check before any download, and the owner confirmed it on 2026-12-25.
- **Reviewer:** independent AI agent, read-only. No climate data was downloaded. `docs/AI_PROCESS.md` was read only after the findings were settled.

---

# Part A: for the owner

## Verdict: GO WITH CHANGES

The plan is worth doing and mostly careful. Its facts hold up: I checked the main screening limits, the warming rates and the file listings, and found no wrong number.

**Change three things before the screening download:**
1. One rule meant to test whether the results really changed can never say "yes" (7.1).
2. The computer this repository is on has about half the memory the code was sized for (7.2).
3. The scripts, run as they stand, would write over the published six-model tables (7.3).

**Settle 7.4 to 7.6 before any candidate's results are seen.** None of these changes needs extra climate downloads.

## Findings

### 7.1 The "is this change real, or luck?" test can't give the answer "real" (High, Certain)
- **What it is:** the plan compares the old six-model number with every possible group of six drawn from the new, larger set. If the old number sits in the middle 90 %, the write-up will say the change is no bigger than luck.
- **The problem:** the headline risk ratios are medians (middle values). With 9 or 10 models, many groups of six share the same middle value. Even if every new model gave a far lower answer than every old one, the old number would still count as "inside the middle 90 %".
- **Why it matters:** the main sentence of the write-up would be decided before any data arrive.
- **What a professional would do:**
  - Run the same comparison on the **average** of the models (on the log scale). That version can detect a difference. Keep the median as the headline number.
  - Show each new model's value next to the range of the old six.
  - If the test finds nothing, write "we can't tell this apart from the choice of models", not "it is luck". With only 3–4 new models, the test misses moderate differences more often than it finds them.

### 7.2 This computer probably can't run the plan as written, and the plan gives no running time (Medium, Certain on the hardware, Likely on the effect)
- **Memory:** this machine has 8 GB. The project's notes say one region needs about 8–10 GB, on a machine with 15 GB.
- **Speed:** the project relies on a fast scoring tool. It isn't installed in either Python I checked, and the compiler here rejects a setting it probably needs. The code would then switch to a method about six times slower. I estimate roughly 10 hours of scoring per climate model instead of under 2, before weather correction.
- **What a professional would do:** decide where it runs (a cloud session like the earlier ones, or this machine with smaller batches). Then time one existing model from start to finish before downloading futures.

### 7.3 The existing scripts would overwrite six-model results (Medium, Certain)
- **What it is:** the plan promises new results under a new name. The scripts still have the old folder names written in, and several save without checking whether a file exists.
- **Why it matters:** published tables behind the live website could be replaced by tables covering only the new models. Git could restore them, but the mix-up might go unnoticed.
- **What a professional would do:** make the output name a setting, make scripts refuse to overwrite, and add a test. Do this before screening, because the screening script has the same problem.

### 7.4 With 9 models, "change has emerged" becomes easier to reach than with 6 (Medium, Certain)
- **What it is:** a place now counts as "emerged" when 4 of 6 models say so (67 %). The plan would use 5 of 9 (56 %) or 6 of 10 (60 %).
- **Why it matters:** suppose each model had a 50 % chance of showing emergence in a place. That place would pass 34 % of the time with six models, 50 % with nine and 38 % with ten. Nine models would raise the map's share with no change in the climate.
- **What a professional would do:** prefer 10 models to 9. Never compare the new share directly with the old one. Compare the old share with the average share over groups of six, using the 4-of-6 rule in each. Show the two-thirds version beside the headline.

### 7.5 The Southeast screen barely looks at summer, where most of the projected increase falls (Medium, Certain)
- **What it is:** the Southeast weather checks cover February–April and October–November. Summer is "reported, no limit".
- **Why it matters:** an earlier audit found that 63–78 % of the projected rise in high-strain days falls in May–September. One current model, MRI-ESM2-0, has month-to-month summer dryness swings about 40 % too small, and nothing flags it.
- **What a professional would do:** add summer versions of the two dryness checks (P1 and P2), with limits set the same way as the others. Alternatively, state plainly that a "pass" doesn't cover Southeast summer.

### 7.6 The "same fire model" test is right, but has no plan for a near miss (Medium, Likely)
- **What it is:** if the saved fire model is lost, it is rebuilt and must match the old one almost exactly. That is the right test.
- **The risk:** a different type of computer can round numbers slightly differently, which can change a few branches in the model. A rebuild could miss the limit while being scientifically equivalent. The plan then just stops.
- **What a professional would do:**
  - Look for the saved model first; everything depends on it.
  - If it is lost, rebuild on the same kind of system as before.
  - Write down now what a near miss means. For example, re-score one or two old climate models and accept only if their headline ratios move by far less than the gap between climate models.

### 7.7 The selection step doesn't really select (Low-Medium, Certain)
- **What it is:** after the filters, five candidates remain, two of them GFDL. Only one GFDL model may be used, so at most four are left, and the rule says to take all of them. The "keep the spread" rule never has to choose. In practice, the screen decides.
- **Family ties:** NorESM2-MM and TaiESM1 descend from the same US model, and FGOALS-g3 is a more distant relative. They are not fully independent votes.
- **What a professional would do:** say this openly. Repeat the headline numbers without one of the related pair, and again without the other.
- **Good news:** published IPCC regional tables let me check temperature and rainfall change without a download. The four expected models cover both wet and dry futures for the West, so the set looks reasonable.

### 7.8 The pass/fail limits are lenient, and some count the same weakness twice (Low, Certain on the numbers)
- As a test, I ran the Southeast limits on the correction method you already replaced. Four of six models came out "borderline" and two "fail". None passed, so the screen does have some power.
- Two pairs of checks measure nearly the same thing, so one weakness could count as two misses and fail a model. When both misses come from one pair, treat the model as borderline and bring it to you.

### 7.9 Smaller points (Low)
- **Your warming-speed limit:** it removes only fast-warming models. The one very slow candidate, NorESM2-MM, passes by 0.02 °C (1.22 against a limit of 1.20). This is defensible, but say that the new set leans towards slower warming. It matters mainly for results by date, not at +2 °C.
- **An unmentioned benefit:** +4 °C now rests on 3 models. GFDL-CM4, CNRM-ESM2-1 and TaiESM1 all reach it, so it could rest on 6. Those are only the faster-warming models, so +4 °C still can't be compared directly with +2 °C.
- **An omission:** the fire-weather study used for filtering says CNRM models do relatively poorly in many regions. That isn't a reason to exclude CNRM-ESM2-1, which I didn't see named, but it should be disclosed.

## What is done well
- Rules were written before any download, and the document leads with its own problems.
- It noticed that the old checks couldn't be reused model by model. I reproduced that.
- It admits that the current six pass by construction and that a pass doesn't mean "good".
- Staged downloads, blocking the whole-globe fallback, and keeping files until the results audit are all sensible.

## Before you say go
| When | What |
|---|---|
| Before the screening download | Fix 7.1, 7.3, 7.4 and 7.5 in the rules and code. Decide where it runs (7.2). Find the saved fire model (7.6) |
| Before downloading futures | Time one full model (7.2). State the family-tie comparison (7.7) |
| In the write-up | 7.8 and 7.9 |

---

# Part B: technical appendix

## 7.1 Subset rule
For N = 10 with all four additions below the original six, the old six hold ranks 5–10 and their median is the mean of ranks 7 and 8. The number of six-model subsets with the same 3rd and 4th order statistics is C(6,2)·C(2,2) = 15 of 210, or 7.1 %. Those tied values are the maximum and cover more than the top 5 %, so the 95th percentile equals the old value and the rule can't fire. For N = 9 the tie is 10 of 84 (11.9 %). For N = 11 it is 21 of 462 (4.5 %), so it can fire.

Simulated firing rate (400 draws; new models shifted by the given number of between-model SDs):

| N | Shift | Median | Mean |
|---|---|---|---|
| 9 | 0 / 1 / 2 / 5 | 0 / 0 / 0 / 0 | 0.11 / 0.40 / 0.84 / 1.00 |
| 10 | 0 / 1 / 2 / 5 | 0 / 0 / 0 / 0 | 0.09 / 0.42 / 0.91 / 1.00 |
| 11 | 0 / 1 / 2 / 5 | 0.10 / 0.34 / 0.77 / 1.00 | 0.10 / 0.42 / 0.92 / 1.00 |

- This applies to region-level medians. Shares of cells aggregate many medians and don't have the same exact tie.
- The rule is also undefined where fewer than six old models exist (+4 °C has 3).
- The plan's coin-flip rates are correct: 21.9 %, 3.9 % and 10.9 %.

## 7.2 Compute
- `sysctl hw.memsize` = 8,589,934,592 bytes; 97 GB of disk is free.
- `config/default.yaml` says one California-sized group uses ~8 GB. `southeast.yaml` says about 330 cells per group keeps memory under ~10 GB on a 15 GB machine.
- `projections.project_model` loads a model's full history and both futures for all cells before chunking. In the Southeast that is 2,002 cells × 71,540 days × 5 variables × 4 bytes ≈ 2.9 GB, before observations and working copies. Raising `cell_chunks` doesn't reduce it.
- Scoring load per climate model (California QDM + MBCn; Southeast QDM + MBCn + hybrid; both fire versions): 192 M + 859 M ≈ 1.05 billion rows, excluding California's raw-weather check. At the documented ~30,000 rows/s that is about 9.7 h; at ~6× (docstring of `fast_predict`) about 1.6 h. Correction time is extra.
- `treelite` and `tl2cgen` are missing from both `python3` and Anaconda. `gcc -fopenmp` fails here ("unsupported option"). `fast_predict` requests the gcc toolchain with parallel compilation and falls back to scikit-learn with only a warning. That tl2cgen itself would fail is Likely, not tested.

## 7.3 Output paths
- `scripts/projections.py`: the run name comes from the model file's stem, so new models go to `milestone5a_v1`. In the `project` step, `pipeline_consistency`, `observed_vs_predicted_by_month`, `monthly_regional_risk`, `cleaning_counts`, `mbcn_stats`, `historical_check` and `audit_risk_files` are written with no existence check. The only guard looks at local risk files, which are absent here. With `--methods hybrid` the names match committed `*_hybrid.csv` files.
- `--steps train`: with an empty `models/` folder, the refit is saved as `milestone5a_v1.joblib`; then `out.mkdir(exist_ok=False)` fails because the published folder exists.
- `scripts/strain_index.py`: `RUN = "milestone5b_v1"` is hard-coded, and the overwrite guard applies only with `--methods`.
- `scripts/ensemble.py`: reads `milestone5a_v1` and `milestone5b_v1`, writes to `milestone6/<run>`, and has `MIN_MODELS = 4` hard-coded.
- `docs/analysis/m6_hybrid_checks.py`: writes to `milestone6_v1`, and re-chooses pooled or within-group from whichever models it is given. The plan says that choice is fixed.
- `scripts/download.py`: always rebuilds `data/manifest/<region>.csv` from local files, and rewrites `milestone1_audit.csv` unless `--no-audit` is given. `NEXT_SESSION.md` documents the manifest trap.
- Adding models to `climate.models` changes every script that defaults to "all models". An explicit six-model list would keep Milestone 6 reproducible. `ensemble.run` is also a shared setting, so check the site builder before changing it.
- `warming_levels_cmip6.csv` needs rows for the new models.

## 7.4 Emergence count
Chance that a cell counts as emerged if each model independently emerges with probability p:

| p | 4 of 6 | 5 of 9 | 6 of 10 | 6 of 9 | 7 of 10 |
|---|---|---|---|---|---|
| 0.3 | 0.07 | 0.10 | 0.05 | 0.03 | 0.01 |
| 0.5 | 0.34 | 0.50 | 0.38 | 0.25 | 0.17 |
| 0.7 | 0.74 | 0.90 | 0.85 | 0.73 | 0.65 |

The rule is correct as the condition for a finite median. The problem is comparing across N.

## 7.5 Summer (hybrid, from `hybrid_weather_stats.csv`)
| Model | Lag-1 VPD minus gridMET | log SD ratio, 30-day VPD |
|---|---|---|
| ACCESS-CM2 | −0.001 | −0.172 |
| MPI-ESM1-2-HR | −0.008 | −0.204 |
| EC-Earth3 | −0.031 | −0.095 |
| FGOALS-g3 | −0.048 | −0.277 |
| MIROC6 | −0.071 | −0.304 |
| MRI-ESM2-0 | −0.171 | −0.494 (ratio 0.61) |

All six have too little summer variability. The 63–78 % figure is audit finding 6.1.

## 7.6 Refit
- `models/` is empty. `storage.push` covers `data/raw`, and `push_folder` is called on the risk folder. I found no code or document that uploads model files. I did not access the private dataset.
- The comparison target is right: `hindcast_Hall_*` comes from the 1992–2024 refit used for projections. The tolerance is consistent with the 0.0005 storage step.
- That cross-platform rounding could flip near-tied tree splits is Likely, not tested.
- Installed scikit-learn is 1.9.0 (`python3`) and 1.3.0 (Anaconda); the lock file has 1.9.1.

## 7.7 Selection and regional spread
IPCC Atlas regional means, ssp585 2071–2100 minus 1985–2014, per °C of global warming. Current FGOALS-g3 is r1 here, not the project's r3.

| Model | West Jun–Oct T | West Jun–Oct rain | West Oct–Apr rain | East May–Sep rain |
|---|---|---|---|---|
| ACCESS-CM2 | 1.68 | −0.8 % | +3.0 % | +1.7 % |
| MPI-ESM1-2-HR | 1.70 | −7.0 % | +1.1 % | −0.5 % |
| EC-Earth3 | 1.58 | −1.8 % | +1.8 % | +0.5 % |
| FGOALS-g3 | 1.27 | +5.1 % | +5.9 % | +1.6 % |
| MIROC6 | 1.60 | −0.9 % | +2.8 % | +3.3 % |
| MRI-ESM2-0 | 1.48 | +2.9 % | +3.1 % | +3.4 % |
| *NorESM2-MM* | 1.65 | +5.7 % | +5.8 % | −0.2 % |
| *GFDL-CM4* | 1.64 | −4.9 % | +1.4 % | +0.9 % |
| *GFDL-ESM4* | 1.42 | −2.4 % | +3.6 % | +0.9 % |
| *CNRM-ESM2-1* | 1.44 | −4.7 % | +1.8 % | +1.3 % |
| *TaiESM1* | 1.46 | +1.7 % | +5.2 % | +0.4 % |

These are the large AR6 regions WNA and ENA, not the project's boxes, so read them as indicative. The plan says rainfall change "would need the future files"; these small tables give a first look.

## 7.8 Limits
- I recomputed CA1–CA6, C, P1, P2, E and SE6 from the published tables. All worst-of-six values and margins match the document. The problem 2 list (which current models fail the old checks) also reproduces.
- Southeast scored checks C, E, P1, P2 and SE6 applied to other corrections. SE6 uses QDM values throughout; D was not included:
  - **Plain MBCn:** ACCESS-CM2 and MRI-ESM2-0 miss two; the other four miss one.
  - **QDM:** MPI-ESM1-2-HR misses one; the others miss none. C is zero by definition for QDM.
- Overlapping pairs: P2 with SE6 (FGOALS-g3 and MRI-ESM2-0 are the two worst on both), and CA3 with CA4 (both count extreme cells).
- C's limit equals MBCn's median loss, so a hybrid losing as much clustering as the method it replaced would pass.
- A rough simulation of an exchangeable seventh model gave about 88–90 % clean pass, 8–11 % borderline and 1–2 % fail. The margins, in SD units, are my approximations [Guessing].

## 7.9 Facts checked
- **F1, public S3 listing:** all seven candidates have all five variables for 1991–2014 and for 2015–2100 in both scenarios, one member each. The five eligible models have v2.0 files for every year. Members: r1i1p1f1, except r1i1p1f2 for CNRM-ESM2-1 and UKESM1-0-LL. Grids: `gr1` for both GFDL models (the only one listed for CM4), `gr` for CNRM-ESM2-1, `gn` for the rest.
- **F4:** all TCR values match Zenodo 6476375. The means of 1.77 and 1.79 are correct.
- **F5:** all five eligible candidates have rows for the exact member and reach +2 °C in both scenarios. NorESM2-MM's ssp245 window is 2069–2088. CNRM-ESM2-1, GFDL-CM4 and TaiESM1 reach +4 °C under ssp585. The current online table matches all 35 rows the project uses.
- **Download sizes:** the manifests give 0.43–0.45 GB historical and 3.06–3.21 GB futures per model. All 11,760 files came through the cropping service, none through the whole-globe fallback.
- **Fallback:** `fetch_nex_year` does fall back to S3 on any error, so the planned guard is needed.
- **360-day calendar:** `to_datetime` would fail on 30 February, as the document says.
- **Gallo et al. 2023:** 16 models tested. GFDL-CM4 is a top performer. The text says CNRM models "perform relatively poorly in many regions".

## Process checklist
- **Self-designed checks:** yes, by the building agent, and disclosed. 7.1 is a rule that could not have failed; 7.5 is a gap.
- **Timing:** limits were set after seeing the current six but before any candidate data. This is disclosed and acceptable.
- **Departures from `PLAN.md`:** F3's working definition, F4 and the per-model limits are in `CHANGELOG.md`. The changelog still lists F3's definition and the per-model limits as not yet approved, so the owner should confirm them explicitly.
- **Owner decisions:** the TCR and budget choices are recorded as the owner's, including where the owner departed from the agent's budget recommendation.

## Comparison with `AI_PROCESS.md` (read afterwards)
Its Milestone 13 entries match the document. They record the problem with reusing the old checks. They don't mention 7.1–7.6.

## Not verified
- Candidate calendars (file headers not opened).
- Contents of the private dataset, including whether the fire-model file or hindcasts are there, and the 1.4 GB restore estimate.
- McSweeney et al. 2015 and Kuma et al. 2023 (not opened). Family ties in 7.7 rest on the document and general knowledge.
- Gallo et al.'s model table (an image) and the last part of its text.
- CA7 and D were checked against published flags only, not recomputed.
- Actual run times and memory use. `pytest` was not run.

## Scripts
In `/private/tmp/claude-501/s/367354902196/scratchpad/m13_review/` (temporary; copy into the report's `scripts/` folder):
- `toy.py` (7.1, 7.4)
- `limits.py` (7.5, 7.8, download sizes)
- `listing.py`, `listing_v2.py` (F1)
- `regional.py` (7.7)
- `power.py` (7.8 simulation)
- `lit/` holds the two literature tables used for F4 and F5

Core of the 7.1 check, enough to reproduce it:
```python
import itertools as it, numpy as np
def fires(v, stat):                      # v: old six first, then the new models (log ratios)
    s = np.array([stat(v[list(c)]) for c in it.combinations(range(len(v)), 6)])
    lo, hi = np.quantile(s, [.05, .95]); old = stat(v[:6])
    return old < lo or old > hi
for k in (3, 4, 5):
    v = np.log(np.r_[np.linspace(1.1, 1.2, 6), np.linspace(.5, .6, k)])
    print(6 + k, fires(v, np.median), fires(v, np.mean))
# 9 False True / 10 False True / 11 True True
```

**Sources opened:**
- Gallo et al. 2023: https://gmd.copernicus.org/articles/16/3103/2023/
- Hausfather et al. 2022 supporting data: https://zenodo.org/records/6476375
- Warming levels: https://github.com/mathause/cmip_warming_levels
- IPCC Atlas regional tables: https://github.com/SantanderMetGroup/ATLAS
- NEX-GDDP-CMIP6 public file listing (S3)
