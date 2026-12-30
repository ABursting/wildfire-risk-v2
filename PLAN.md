# v2 plan

Each milestone is sized for one agent session (local or cloud) and ends with a **pull request** that the project owner reviews before the next one starts. Every PR description must include: what changed, the audit output (shapes, time ranges, NaN %, units), metric changes from the previous milestone, and a plain-English summary.

Status key: ☐ not started · ◐ in progress · ☑ merged

**Planned audits** (lines starting "🔍 Audit") are done by a **separate reviewer agent** following `docs/audits/INSTRUCTIONS.md`, started by the owner. Building agents skip them, but don't start a milestone whose preceding audit is still ☐ unless the owner says so.

## ☑ Milestone 0: Repository skeleton
Config files for both regions, package layout, environment, tests, README, legacy v1 material.

## ☑ Milestone 1a: Data decisions
Research and recommend datasets, climate models, label design and storage before downloading (`docs/DATA_DECISIONS.md`), building on `docs/LITERATURE_REVIEW.md`. Notable leads from the review: FPA-FOD now has a 7th edition (1992–2024), and California's Fifth Assessment uses ACCESS-CM2, MPI-ESM1-2-HR, EC-Earth3, FGOALS-g3 and MIROC6. Owner approves before Milestone 1 starts.

## ☑ Milestone 1: Data acquisition
> Once approved, `docs/DATA_DECISIONS.md` and `config/` take precedence over the bullets below (e.g. FPA-FOD 7th edition, six models, `hurs` instead of `huss`, staged downloads).

- `src/wildfire/download.py` and `scripts/download.py --region california`.
- NEX-GDDP-CMIP6 for MPI-ESM1-2-HR, `historical` (1991–2014) + `ssp245` / `ssp585` (2015–2100), variables `tasmax, pr, huss, hurs, sfcWind`. Read from S3 lazily and **subset to the region before saving**; never keep global files. Verify the exact S3 key layout and file versions (some files have `_v1.1` / `_v2.0` suffixes) before writing the downloader.
- gridMET 1991–2020 for the region: `tmmx, pr, vpd, vs, rmin, erc`, regridded to the NEX-GDDP 0.25° grid.
- FPA-FOD 6th edition (RDS-2013-0009.6) for the national point file, plus CAL FIRE FRAP perimeters for California.
- State and ecoregion boundary files for masking.
- Downloads must be resumable and idempotent (skip existing, verified files). Log total size. **Stop and report before downloading more than 20 GB in total.**
- Run for both regions. Deliverable: an audit report per dataset.

## ☑ Milestone 2: Features
> Done as described in `docs/FEATURES.md`. Added: cleaning of NEX artefacts, quantile delta mapping of every model onto gridMET, checks on properties the mapping doesn't fit (dependence, per-cell novelty), and LANDFIRE fire-regime subregions (owner chose Option A). Future features are computed on demand in Milestone 5 rather than stored. Revised after the independent review of 2026-11-03 (`docs/audits/`).

- `src/wildfire/features.py`: VPD (from gridMET directly; from tasmax + huss/hurs for CMIP6, documenting the formula), rolling 7/30-day means and sums, dry streak (1 mm threshold, stored as float days), antecedent wet-season precipitation, monthly wind p95, and offshore-wind indicator for California.
- Compare CMIP6 historical features against gridMET over 1991–2014 (bias check). The data is pre-corrected, so differences should be small; report them.
- Unit tests for each feature function on small synthetic arrays.

## ☑ Milestone 3: Observed labels and baseline model
> Done as described in `docs/MODEL.md` (merged as PR #4 after the second independent audit, `docs/audits/`). Gradient boosting is the primary model (owner, 2026-11-04).

- `src/wildfire/labels.py`: grid FPA-FOD ignitions to cell × day; `large_fire` (≥ `min_size_acres`) and `any_fire` variants; cause filtering per region config.
- `src/wildfire/train.py`: temporal split (train 1992–2014, validate 2015–2019, test 2020–2024, per `config/`), random forest + logistic regression, sigmoid calibration, saved with joblib.
- **Inputs (owner decision A, 2026-11-03):** besides the weather features, static vegetation/fuel information per cell (LANDFIRE fire-regime shares and burnable fraction; not derived from fire records, so no leakage) and weather expressed relative to each cell's own normal (percentiles, like ERC). Enforce or test that risk never falls as dryness rises, all else equal (monotonic constraints or a partial-dependence check). *Why:* today the driest air is in deserts with little fuel, so a weather-only model can learn "extremely dry = low risk" and misread future forests.
- **Fire size (owner decision B):** keep the ignition model, and add a second stage: given a start, the chance it exceeds 5,000 acres (literature-review idea #5). Report positive rates by period and recalibrate. *Why:* California's ≥ 100-acre starts fell while burned area tripled; the climate signal is in size.
- **Benchmarks (owner decision C):** ERC percentile alone; each cell's monthly fire-rate climatology; and ERC + climatology together. The ML model is judged by its improvement over those, overall and within the fire season.
- Metrics: ROC-AUC, PR-AUC (report the base rate), Brier score, reliability curves, with year-block bootstrap confidence intervals. Expect much lower scores than v1's proxy-label results; that is the honest number.
- Run both regions.

## ☑ Milestone 4: Validation and interpretation
> Done as described in `docs/VALIDATION.md` (merged as PR #6). Problems found: weather after discovery does not explain California's rise in big fires; GSI narrows the SE temperature range but doesn't fix the season trap; spatial cross-validation shows part of California's skill is place knowledge. Owner decisions (2026-11-05): **K** GSI joins the Southeast primary model; **L** projections cover large-fire starts only, with fire size reported as unexplained by weather.

- **Fire-size model, weather after discovery (owner decision H, 2026-11-04):** add the weather of the days after a fire starts (e.g. the next 3–7 days' VPD, wind and temperature), since fires grow on later hot, windy days. Test whether that explains California's rise in big-fire share (9 % → 15 % → 18 %); until it does, say so plainly.
- **Southeast "green-up" input:** add a vegetation phenology index (Growing Season Index, Jolly et al. 2005) that can be computed from climate-model output, because the Southeast's driest days fall when vegetation is green (audit 2, finding 2.4).
- **Interpretation:** use grouped importance and ALE (accumulated local effects) rather than partial dependence, since inputs are correlated (e.g. the two water-year rain features). Examine the rain pathway by subregion.
- Spatial-block cross-validation in addition to the temporal split.
- Permutation importance and SHAP; check effect directions are physical (higher VPD → higher risk).
- California vs Southeast comparison: which features matter in each, and how strongly does climate explain fire in each region?

## ☐ Milestone 5: Projections
> Split into two sessions and two PRs (owner, 2026-11-05): **5a** projections of daily fire-start risk, **5b** the simultaneous-fire strain index built from 5a's daily risk. Everything above the strain-index bullet is 5a.

### ☑ Milestone 5a: Projections (branch `milestone-5a-projections`)
> Done as described in `docs/PROJECTIONS.md` (2026-11-11). Both regions projected with QDM and MBCn, both fire models, 6 climate models × 2 scenarios. Daily risk files (8.3 GB) on Hugging Face under `derived/<region>/milestone5a_v1/`. After the results audit: Southeast reported by month and whole year, QDM is 5b's main input, refit and safeguard sensitivities measured on all 6 models.
- **Hand-off to 5b:** save each model × scenario × temperature version's daily raw risk per cell (1991–2100) as compact files (e.g. float16 Zarr or NetCDF) and push them to Hugging Face, so 5b doesn't recompute them. Report their size first. CA ≈ 2 GB and SE ≈ 6 GB at float32 [Likely]; float16 halves that.
- **Changes relative to each model's own historical run (review, 2026-11-03):** score every model's bias-adjusted 1991–2014 weather with the trained model and report future risk relative to that, so distortions the adjustment can't fix (how variables co-vary, year-to-year variability) partly cancel. Also check the model reproduces observed fire frequency by region and month from that historical run.
- **Use raw model scores for projections (owner decision G, 2026-11-04):** projected changes and strain-index percentiles use the models' raw scores; isotonic calibration is only for present-day probabilities. Fix the calibration protocol for the all-years refit before scoring the future.
- **MBCn for the Southeast (owner decision I, 2026-11-04):** apply MBCn to the Southeast in any case (its heat–dryness link is 0.13–0.37 vs 0.73 observed) and compare with QDM. The trigger below remains the check for California.
- **Both temperature versions (owner decision J, 2026-11-04):** refit both the temperature-free primary model and its temperature-constrained variant (`model.train_temperature_constrained_variant: true`) and report every projected change as a range across them. Their +2 °C responses differ (Milestone 4 refit: CA ×1.21 vs ×1.33; SE ×1.05 vs ×1.31). Adding green-up (GSI) narrows the SE range to ×1.05–1.23 but not California's (`docs/VALIDATION.md` §3).
- **Green-up for the Southeast (owner decision K, 2026-11-05):** the SE primary model and its temperature-constrained variant use the `main_gsi` inputs; California keeps `main`. Bias-adjust climate-model minimum temperature (`tasmin`) with QDM as well, and compute GSI from the adjusted Tmin and VPD.
- **Starts only (owner decision L, 2026-11-05):** project the chance of large-fire starts. Don't project the fire-size stage; state wherever results appear that weather does not explain California's rise in big-fire share. Stretch goal: a burned-area model (Juang et al. 2022).
- **Rain acts through two opposite channels** (Milestone 4): a wetter last wet season raises risk, a wetter year so far lowers it. Report projected rain-timing changes with that in mind.
- **Carry more than one fire model into projections:** the models' warming responses differ (audit 2: ×1.29–1.36 California, ×1.09–1.37 Southeast at +2 °C).
- **Multivariate bias correction (MBCn) check (owner request, 2026-11-03).** QDM corrects each variable separately, so it can't fix how variables move together. Milestone 2's `dependence_check.csv` shows this: in the Southeast the models link heat and dry air at 0.11–0.38 vs 0.74 observed, and VPD–wind links are too weak in both regions. Steps:
  1. After scoring each model's own bias-adjusted historical run (the step above), compare its predicted risk with the gridMET-driven model over 1992–2014: distribution of daily risk, seasonal cycle, and the strain-index counts.
  2. **Trigger:** if they differ by more than year-to-year variability (gridMET odd vs even years) in either region, or if relative-to-own-baseline changes still disagree in sign between QDM and raw models, re-run the adjustment with MBCn (Cannon 2018, *Climate Dynamics* 50:31; e.g. the `xclim`/`xsdba` implementation) on tmax, VPD, wind and rain jointly.
  3. Report QDM and MBCn projections side by side, and choose with the owner.
  4. Either way, record the comparison in `docs/AI_PROCESS.md`.
- **Per-cell extrapolation check:** flag where a cell's future weather is outside *its own* training range, not just outside the region's pooled range (see `novelty_check.csv`).
- **Results by global warming level as the main framing (owner decision E):** two of the six models warm much faster than the others.
- Score 2021–2100 under ssp245 and ssp585.
- Change maps: mid-century (2041–2070) and late-century (2071–2100) vs the 1991–2020 baseline, plus fire-season length and number of extreme fire-weather days.
- Show projected VPD change alongside projected risk change.
🔍 **Audit, ☑ results audit of Milestones 4–5a** (done 2026-11-10, after the v1 upload; [report](docs/audits/2026-11-10_milestones-4-5a/report.md), findings 4.1–4.7) (before the 5a PR merges and before the risk files are pushed to Hugging Face; 5b and 6 consume them). Questions:
- the refit on all fire years (1992–2024) before projecting;
- the binned-residual tilt (dry streak, 30-day VPD, wind) and the safeguards behind it (`residual_checks.csv`);
- the Southeast temperature split: the temperature-free model barely rises (×1.02 at +2 °C) while the constrained one rises (×1.14);
- the in-house MBCn (`src/wildfire/mbcn.py`) against a reference implementation (e.g. `xsdba`) on a few cells;
- whether any projection choice (e.g. MBCn for California, the trigger statistics) was made after its results were seen.

🔍 **Audit, ☑ design check of Milestone 5b and Milestone 6's model choice** (before the strain index is run on the projections and before more climate models are downloaded). Covers `docs/STRAIN_INDEX.md` and owner decisions M–O (branch `milestone-5b-prep`): the strain-index definition, grouping cells into fire-management units, the validation design and whether its data exist, and how the extra climate models will be chosen. Done 2026-11-10: go with changes (`docs/audits/2026-11-10_milestone-5b-design/`); findings 3.1–3.3, 3.5–3.7 adopted (owner, 2026-11-10; 5b changes on branch `milestone-5b-prep`); 3.4 settled by owner decision P (three weightings).

### ☑ Milestone 5b: Strain index (branch `milestone-5b-strain-index`; needs 5a merged)
> Done 2026-11-11 (PR pending owner review), as described in `docs/STRAIN_INDEX.md` §8. The Southeast index is validated against same-region fires; California's is not validated. Open for the owner: the Southeast MBCn hybrid (its pre-stated rule fired).
- Starts from 5a's daily risk files on Hugging Face; needs no climate-model weather.
- Also addresses audit finding 1.7e (28–35 % of fires ≥ 1,000 acres lack containment dates), which the validation against simultaneous fires needs.
- **Simultaneous-fire strain index.** From the daily risk maps, count how many fire-management units (GACCs / NIFC Predictive Service Areas; owner decision D, 2026-11-03) reach extreme risk on the same day, with "extreme" defined against each climate model's own baseline, as a proxy for strain on shared firefighting resources. Report how often high-simultaneity days occur and how long the high-simultaneity season lasts, for each period, scenario and region.
  - Validate against the historical National Preparedness Level (1–5) if daily or weekly records can be obtained. If they can't, say so and treat the index as unvalidated.
  - It measures fire-weather overlap, not actual fires or resources; state that limit wherever it appears.
  - Sources: McGinnis et al. 2023 (simultaneous large western US fires); Podschwit and colleagues (preparedness levels). Add full citations to `docs/LITERATURE_REVIEW.md` after checking them.
  - Website: a "strain calendar" view in Milestone 9.
  - **Prep done before 5a merged (branch `milestone-5b-prep`, 2026-11-06):** daily PL audit, finding 1.7e (missing containment dates), observed simultaneous fires, PSA assignment, tested index code, and a validation design written in advance (`docs/STRAIN_INDEX.md`). Owner decisions M and N pending.

## Scope of the first public version (owner, 2026-11-18)
v1 aims for a good, credible product without waiting for every extension. In order, because everything that produces numbers comes before the audit:
1. Milestone 6: the Southeast hybrid, the ensemble on the current 6 climate models, time of emergence, and (optional) change drivers.
2. One combined audit of results and public text.
3. Milestone 9: website, core.
4. Milestone 10: fire-season replay.
5. Milestone 12: portfolio and README.
6. Alongside, from now: CI.

Everything else is in **After v1** at the end of this file, so nothing is lost.

## ☑ Milestone 6: Ensemble and uncertainty (branch `milestone-6-ensemble`)
> Steps 1–3 done 2026-11-19, merged (PR #10): the hybrid passed every check and is the Southeast's main input; results in `docs/ENSEMBLE.md`. Step 4 (optional) not run: it needs about 6.6 GB more data; owner to decide whether it stays in v1.
- **Step 1, the Southeast MBCn hybrid** (owner decision B, 2026-11-15, after 5b's pre-stated rule fired):
  - **Method:** keep QDM's rain sequence; apply MBCn to heat, minimum temperature, VPD and wind separately on wet and dry days, reshuffling only within those groups.
  - **Design check first:** a new method, and a > 5 GB download.
  - **Data:** download the Southeast climate files once (13 GB).
  - **Then:** rerun the Southeast projections and strain index with it, as a new versioned method, and compare with QDM and MBCn.
- **Step 2, ensemble on the current 6 climate models.** Rules, fixed before results:
  - one vote per climate model (pool scenarios within a model before taking the median);
  - "models agree" means ≥ 80 % share the sign of change;
  - report how much of the spread comes from the climate model, the fire model (temperature versions) and the scenario;
  - +4 °C rests on 3 runs and is shown with a "few runs" warning.
- **Step 3, time of emergence:** for each cell, the year when the ensemble's projected risk clearly leaves the 1991–2020 range. The rule is written down before running.
- **Step 4 (optional), what drives the change in each place:** remove one input group's mean change and rescore, as in 5a check 3.

🔍 **Audit, ☑ combined results and public-claims audit** (done 2026-11-23, `docs/audits/2026-11-23_combined-results/`; findings 6.1–6.9 pending owner) (owner, 2026-11-18: replaces the separate 5b–6 results audit and the public-claims audit). Before the website shows any numbers, it covers:
- the ensemble and emergence results;
- the strain index;
- the stated limits;
- the site and README text against the published tables.

## ◐ Milestone 13: More climate models (branch `milestone-13-more-models`)
> Started 2026-12-25. Rules: `docs/analysis/m13_model_selection.md`, written before any download. Owner decisions and the design check's fixes (2026-12-25) are included. Screening done 2026-12-29 (`docs/analysis/m13_screening_results.md`): four models pass, one is borderline. The owner added all four (2026-12-30). Futures, re-runs and comparison are done: the headlines hold (`docs/analysis/m13_results.md`). The results audit is done too. **Next: a PR**, when the owner asks for it.

Adds 3–5 climate models to the current six and reports how the headline results change. The fire model is not retrained, and the bias corrections stay as they are (QDM in California, the hybrid in the Southeast).
1. **Rules first:** hard filters, screening limits, selection rule and download estimate. *Owner approves.*
2. **Hard filters** from the NEX-GDDP file listings and file headers only.
3. **Screen on historical runs** (1991–2014), both regions; pass/fail table. *Owner chooses the models.*
4. **Futures, one model at a time:** download, crop, project daily risk with both fire-model versions, back up to the private dataset. Keep the cropped climate files until the results audit is finished, then delete them (owner, 2026-12-25).
5. **Re-run** the ensemble, time of emergence and strain index as `milestone13_v1`. Milestone 5a, 5b and 6 outputs are never overwritten.
6. **Compare** the 6-model and N-model headline numbers, in plain English.
7. **Tests, docs, PR.** The website (`site/data`, `site/report`) doesn't change in this milestone.

🔍 **Audit, ☑ design check** (done 2026-12-25, go with changes; fixes made with the owner's approval; where it runs is open; `docs/audits/2026-12-25_milestone-13-design/`) of `m13_model_selection.md` (before any download: new pass/fail limits and more than 5 GB; `docs/audits/INSTRUCTIONS.md`). Commissioned by the owner 2026-12-25.

🔍 **Audit, ☑ results audit** (done 2026-12-30, before the PR at the owner's request; `docs/audits/2026-12-30_milestone-13-results/`): numbers confirmed, text corrections made.

## Product layer
Turns the research model into a working, public product. Added 2026-11-01 (see `docs/CHANGELOG.md`).

### ☐ Ongoing: engineering hygiene (v1)
- GitHub Actions CI: run `pytest` on every PR; add a status badge to the README.

### ☐ Milestone 9: Interactive website, core (needs Milestone 6 and the audit)
> **Status 2026-12-08:** the report version is built in `site/report/` to the owner's structure: one long page; California headlines; no code; opening question with three finding cards and a small notice; the full explorer next; key findings; then sections to expand (the question, data, how the model works, accuracy with the replays). Phone-ready (tap/pinch zoom). Awaiting the owner's review.
> **Status 2026-11-24:** prototypes A and B were built from one brief (`docs/site/BRIEF.md`, comparison in `docs/site/COMPARISON.md`). **Owner decision 2026-11-24: the final site becomes an analysis report.** It opens with the key findings and trends, with figures, and the interactive explorers and model outputs sit further down for readers who want depth, so visitors aren't met with every control at once. The design work is **deferred to just before publication** (`docs/PRESENTATION_BACKLOG.md`); the planned merge of B with A's pieces is paused, since the report format would redo most of it. The layers listed below remain the content inventory.
- **Hosting:** a static site on GitHub Pages, with no server and no running costs. Uses a web map library (e.g. MapLibre GL) with pre-built tiles.
- **Layers and controls:**
  - a decade slider (1990s–2090s), a scenario toggle (ssp245 / ssp585), and a global warming level slider (+1.5 / +2 / +3 °C; +4 °C marked "few runs");
  - click a location for a risk-over-time chart with the ensemble spread;
  - a time-of-emergence map;
  - shading where future weather is outside the training range;
  - a strain calendar. California is labelled "simultaneous extreme fire weather (not validated as resource strain)"; the Southeast shows QDM / hybrid / MBCn;
  - California and the Southeast side by side.
- **Pages:** mobile-friendly, with a methods/limitations page and a "How this was built with AI" page.
- **If step 4 of Milestone 6 is done:** "what drives the change here" in plain words.

### ☐ Milestone 10: Fire-season replay
- **What it shows:** a day-by-day animation of past seasons: predicted risk (the gridMET hindcast) with observed ignitions on top, and FRAP perimeters for California.
- **Seasons:** a strong one (e.g. June 2008 or August 2020) and at least one where the model did poorly, so it isn't a highlight reel.
- **Output:** embedded on the site and exported as a short GIF for the README and LinkedIn.

## ☐ Milestone 12: Portfolio polish
> **2026-12-22:** going public. Privacy sweep re-run (clean); the site is published to GitHub Pages from `site/report/`. The wording backlog is deferred by the owner, except the README role sentence (fixed).
> **In progress 2026-11-26** (branch `milestone-12-readme`): README brought up to date (audit status, validation table, website status, corrected label sources and repo layout). The privacy sweep ran on 2026-11-23 (owner kept history as is; rerun just before the repository goes public). The final pass on `AI_PROCESS.md` and `CHANGELOG.md` waits until the website and wording backlog are done.
- README results section with key figures, a link to the live site, the replay GIF, and an honest limitations section.
- **Before the repository goes public:** sweep for anything private (credentials, data and model files, private notes).
- Final pass on `docs/AI_PROCESS.md` and `docs/CHANGELOG.md`.

## After v1 (moved out of the first version, owner 2026-11-18; not dropped)
- **3–5 more climate models: now Milestone 13** (these selection rules stay as written; `docs/analysis/m13_model_selection.md` makes them testable):
  1. **Hard filters:** all five variables (tasmax, tasmin, pr, hurs, sfcWind) exist for historical, ssp245 and ssp585; the model is not on the "consistently poor" list of Gallo et al. 2023 (GMD 16:3103: INM models, IPSL-CM6A-LR, MPI-ESM-1-2-HAM); and it is not a near-duplicate of the current six (same model family). Candidates named by the reviewer: GFDL-CM4, GFDL-ESM4, NorESM2-MM, CNRM-ESM2-1, TaiESM1, UKESM1-0-LL, CanESM5.
  2. **Screen on historical runs only** (~0.4 GB per model for both regions), with the project's own checks after bias adjustment.
  3. **Choose 3–5 that pass**, keeping the spread of projected warming (McSweeney et al. 2015).
  4. **Only then download their futures** (~3 GB per model).
- **Southeast drought input** (e.g. the Keetch–Byram Drought Index; owner idea, 2026-11-10).
- **California strain index:** a test written down before running and checked on unseen data (option C, e.g. the 2025 season); a possible "expected fires burning" redesign (`docs/STRAIN_INDEX.md` §8).
- **Firefighting and fire size:** does resource scarcity at a fire's start (other fires burning, national PL) predict escape, size or duration, with weather controlled for? Future size would be reported under firefighting *scenarios*. This connects to the burned-area stretch goal (Juang et al. 2022).
- **Milestone 8, live daily fire-weather risk:** a nightly job scoring the latest gridMET day, with loud failure alerts and a "research model, not an official forecast" disclaimer.
- **Engineering:** a one-command pipeline (e.g. Snakemake); an experiment-tracking table.
- **Website extras:** a full yearly time slider; per-location top drivers.
- **Milestone 11 (stretch), "Ask the map":** a chat box answered from a location's outputs. Needs a serverless function, a rate limit and a cost cap.
- No audits are planned for engineering-only items. Tests and failure alerts check them more cheaply.
