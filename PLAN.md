# v2 plan

Each milestone is sized for one agent session (local or cloud) and ends with a **pull request** that the project owner reviews before the next one starts. Every PR description must include: what changed, the audit output (shapes, time ranges, NaN %, units), metric changes from the previous milestone, and a plain-English summary.

Status key: ☐ not started · ◐ in progress · ☑ merged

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

## ◐ Milestone 2: Features
> Done as described in `docs/FEATURES.md`. Added: cleaning of NEX artefacts, quantile delta mapping of every model onto gridMET (split-sample checked), and LANDFIRE fire-regime subregions (owner chose Option A). Future features are computed on demand in Milestone 5 rather than stored.

- `src/wildfire/features.py`: VPD (from gridMET directly; from tasmax + huss/hurs for CMIP6, documenting the formula), rolling 7/30-day means and sums, dry streak (1 mm threshold, stored as float days), antecedent wet-season precipitation, monthly wind p95, and offshore-wind indicator for California.
- Compare CMIP6 historical features against gridMET over 1991–2014 (bias check). The data is pre-corrected, so differences should be small; report them.
- Unit tests for each feature function on small synthetic arrays.

## ☐ Milestone 3: Observed labels and baseline model
- `src/wildfire/labels.py`: grid FPA-FOD ignitions to cell × day; `large_fire` (≥ `min_size_acres`) and `any_fire` variants; cause filtering per region config.
- `src/wildfire/train.py`: temporal split (train 2001–2015, validate 2016–2020), random forest + logistic regression, sigmoid calibration, saved with joblib.
- **Benchmark:** gridMET ERC percentile alone as a predictor. The ML model must be compared against it.
- Metrics: ROC-AUC, PR-AUC (report the base rate), Brier score, reliability curves. Expect much lower scores than v1's proxy-label results; that is the honest number.
- Run both regions.

## ☐ Milestone 4: Validation and interpretation
- Spatial-block cross-validation in addition to the temporal split.
- Permutation importance and SHAP; check effect directions are physical (higher VPD → higher risk).
- California vs Southeast comparison: which features matter in each, and how strongly does climate explain fire in each region?

## ☐ Milestone 5: Projections
- Score 2021–2100 under ssp245 and ssp585.
- Change maps: mid-century (2041–2070) and late-century (2071–2100) vs the 1991–2020 baseline, plus fire-season length and number of extreme fire-weather days.
- Show projected VPD change alongside projected risk change.
- **Simultaneous-fire strain index.** From the daily risk maps, count how many cells (and how many distinct subregions) reach extreme risk on the same day, as a proxy for strain on shared firefighting resources. Report how often high-simultaneity days occur and how long the high-simultaneity season lasts, for each period, scenario and region.
  - Validate against the historical National Preparedness Level (1–5) if daily or weekly records can be obtained. If they can't, say so and treat the index as unvalidated.
  - It measures fire-weather overlap, not actual fires or resources; state that limit wherever it appears.
  - Sources: McGinnis et al. 2023 (simultaneous large western US fires); Podschwit and colleagues (preparedness levels). Add full citations to `docs/LITERATURE_REVIEW.md` after checking them.
  - Website: a "strain calendar" view in Milestone 9.

## ☐ Milestone 6: Ensemble and uncertainty
- Add 3–5 more NEX-GDDP models (choose based on fire-weather skill, e.g. GMD 2023: https://gmd.copernicus.org/articles/16/3103/2023/). Report the ensemble median and spread, and where models agree on the sign of change.

## Product layer
Turns the research model into a working, public product. Added 2026-11-01 (see `docs/CHANGELOG.md`).

### ☐ Ongoing from Milestone 2: engineering hygiene
- GitHub Actions CI: run `pytest` and a tiny end-to-end sample run on every PR; add a status badge to the README.
- One-command pipeline (e.g. `make all REGION=california` or Snakemake) that rebuilds everything from raw data to website assets.
- Experiment tracking from Milestone 3 on: every training run logs its config, data version and metrics to a committed results table, so the README can chart how each fix changed the scores.

### ☐ Milestone 8: Live daily fire-weather risk (needs Milestone 3)
- Scheduled GitHub Action (nightly) that pulls the latest gridMET day for each region, scores it with the saved model, and publishes a "today's risk" map layer.
- Fails loudly (open an issue) if the data source is late or the inputs look wrong; keeps a short history of daily maps.
- Clear disclaimer: a research model, not an official fire-danger forecast.

### ☐ Milestone 9: Interactive website (needs Milestones 5–6)
- Static site on GitHub Pages: no server and no running costs. Use a web map library (e.g. MapLibre GL) with pre-built tiles (PMTiles / Cloud-Optimized GeoTIFF).
- Layers and controls:
  - Time slider (1992–2100), scenario toggle (ssp245 / ssp585), and global warming level slider (+1.5 / +2 / +3 °C).
  - Click a location for a risk-over-time chart with the ensemble spread, and its top risk drivers (SHAP) in plain words.
  - Time-of-emergence map, and area-of-applicability hatching where the future climate is outside the training data.
  - California vs Southeast side-by-side view.
  - Today's risk layer from Milestone 8.
- Mobile-friendly, plus a methods/limitations page and a "How this was built with AI" page.

### ☐ Milestone 10: Fire-season replay
- Day-by-day animation of a past season (e.g. 2020 or 2021): predicted risk with observed ignitions and FRAP perimeters appearing on top. Embedded on the site and exported as a short video/GIF for the README and LinkedIn.

### ☐ Milestone 11 (stretch): "Ask the map"
- A chat box where a visitor asks about a location and Claude answers from that location's model outputs (risk, drivers, emergence year). Needs a small serverless function to keep the API key off the public site, plus a rate limit and cost cap. Only if time and budget allow.

## ☐ Milestone 12: Portfolio polish
- README results section with key figures, a link to the live site, the replay GIF, and an honest limitations section.
- Final pass on `docs/AI_PROCESS.md` and `docs/CHANGELOG.md`.
