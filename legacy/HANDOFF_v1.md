# Handoff brief: CLA wildfire-risk model (CMIP6 → SE US)

Status as of 2026-10-27. Written for a coding agent picking this project up cold. Read all of it before touching anything.

## 1. What this project is

A machine-learning model of **climate-driven wildfire susceptibility** for the Southeastern US. The user built it Oct–Dec 2025 for an NSF-supported research fellowship (Climate Leaders Academy) and presented it at COP30.

- **Region:** SE US box, 24–37°N, 95–75°W (12 states). The working grid is 14 × 22 = 308 cells, taken from MPI-ESM1-2-HR's native grid (192 × 384 globally).
- **Climate data:** CMIP6 **MPI-ESM1-2-HR**, member `r1i1p1f1`, `historical` + `ssp245`, daily. CanESM5 was ingested for 2001–2020 and then dropped because its SSP245 future files were missing.
- **Periods:** training/calibration 2001–2020; projection 2021–2050.
- **Reference data:** ERA5-Land (`t2m`, `tp`, `u10`, `v10`), downloaded as one 00:00 UTC snapshot per day. Used to bias-correct historical CMIP6.
- **Models:** scikit-learn `RandomForestClassifier` (primary) and `LogisticRegression` (interpretable cross-check), both wrapped in `CalibratedClassifierCV(method="sigmoid", cv=3)`.
- **Target:** a **proxy label**, not observed fires. `score = z(dry_streak_days) − z(PR_30d_sum_mm)`, top 10% = 1. The model learns fire-favorable weather, not fire occurrence.

### The user
- Applied-math / climate-studies undergrad with data-science coursework. **Limited hands-on coding experience**; built this mostly by pasting AI-generated cells into Jupyter.
- Wants plain-English explanations, exact instructions, and a check of every output. Explain what each step does and why. Don't assume they'll read the code.
- **Ask before any large download** (multi-GB) or any deletion.

## 2. Current state: what exists, what's gone

| Item | Status |
| --- | --- |
| Project folder `/Users/asherburstin/Desktop/CLA` (incl. `data_fresh/`, `stitched_day/`, all NetCDFs, ERA5-Land refs, model outputs) | **Gone.** Not on disk, not in Trash, not in iCloud, no external volumes. Assume all data must be re-downloaded and all outputs regenerated. |
| Trained model objects | Never saved to disk (they lived in notebook memory). Gone. |
| Notebooks (in `~/Downloads/`) | **Present.** See table below. These are the only surviving code. |
| Final paper | `~/Downloads/CLA Final Paper.pdf` (Dec 13, 2025). Group paper on forest-carbon permanence; the user wrote the wildfire-ML section. |
| `~/Downloads/1_16obs/Extraction_{pr,tasmax,tasmin}.nc` | Teammates' downscaled observations (CMIP Climate Data Processing Tool, FHWA). Not part of this pipeline; may be useful as an extra reference. |
| `~/.cdsapirc` | Present (contents not inspected). May need refreshing for the current CDS (see §5). |

### Surviving notebooks (`~/Downloads/`)
| File | Date | Role |
| --- | --- | --- |
| `CMIP6_data_processing.ipynb` | Apr 23, 2026 | **Canonical. Most complete version; has the final enriched pipeline and saved outputs.** Start here. |
| `CMIP6_data_processing (2).ipynb` | Dec 11, 2025 | Older snapshot (baseline model + ML-05 for 2021–2100). |
| `CMIP6_data_processing (1).ipynb` | Dec 6, 2025 | Older snapshot. |
| `CIMP6_download.ipynb` | Oct 11, 2025 | Superseded first ingest attempt (ACCESS/CESM2/NorESM2 era). Reference only. |
| `ERA5_download.ipynb` | Nov 4, 2025 | ERA5-Land monthly resumable CDS downloader + unzip/merge. Reusable after updating for the current CDS. |
| `CMIP6_data_cleanup.ipynb` | Dec 6, 2025 | Disk cleanup / audit utility for the old CMIP6 cache. |

### Environment (verified 2026-10-27)
`/Applications/anaconda3/bin/python`: Python 3.11.5, xarray 2023.6.0, scikit-learn 1.3.0, numpy 1.24.3, pandas 2.0.3, netCDF4 1.7.2, cdsapi installed, intake_esgf 2025.7.16.
- **`intake_esgf` searches fail in this environment** (`ValueError: Must have equal len keys and value…`), probably a clash with pandas 2.0.3. Create a fresh environment (recommended) rather than patching the base one.
- `xesmf` was never installable on this machine. The pipeline deliberately avoids it (crop + nearest-neighbor only).
- One old cell failed because no h5netcdf backend was installed. Install `h5netcdf` or always pass `engine="netcdf4"`.

## 3. Pipeline map (cells in `CMIP6_data_processing.ipynb`)

Cells are named blocks. Many earlier blocks are superseded; the **live path** is marked ★.

| Cells | Block | Purpose / notes |
| --- | --- | --- |
| 0–4 | BLOCK A, A.5, A.6 ★ | Helpers: coordinate finding, lon normalization to −180..180, bbox subset, cftime-aware time slicing, dedupe, stitch. A.5 swaps ESGF search for a local recursive file search, pattern `**/{var}_day_{model}_{exp}_r1i1p1f1_gn_*.nc`. |
| 5–15 | BLOCK B–E, backfills | Old ESGF backfill attempts. Superseded. |
| 16–21 | BLOCK F, G00, G0 | Diagnostics and failed ESGF API probes. Superseded. |
| 22 | BLOCK G ★ | Rebuild MPI 2001–2020 stitched file → `stitched_day/MPI-ESM1-2-HR_day_2001_2020_SEUS.nc` (7,303 days × 14 × 22). |
| 23–31 | G_CAN, H1/H2, I, T1fix/T2 | CanESM5 stitch, `hursmin` derivation, calendar harmonization (noleap → MPI dates). CanESM5 is not used downstream. |
| 32–34 | VPD1, WIND1, FINAUD | Append VPD (Pa); wind from uas/vas; final audit. |
| 35 | BLOCK 2 (hybrid) ★ (baseline only) | Bias correction vs ERA5-Land: precip = per-month empirical quantile mapping with wet-day correction; tasmax = monthly additive (ERA5-Land t2m as proxy); wind = monthly ratio. Writes `…_2001_2020_SEUS_biasadj_fast.nc`. |
| 36–39 | Block 2 / 2F variants | Older or obsolete (GEFF/FWI path never completed; future bias-adjust produced ~49% NaN precip). |
| 40 | BLOCK 3 ★ (baseline only) | Baseline features: VPD, VPD 7/14/30-day means, PR 7/30-day sums (mm), dry_streak (≤0.1 mm, capped at 120), monthly wind p95. |
| 41–44 | 3F, FUT-STITCH-01, 3F (NEW) | Future 2021–2050: stitch raw SSP245 (no wind), rebuild future features ("Path A", fixed RH = 45%). |
| 45–49 | flatten / correlation / TARGET-PROXY | Early ML prep; first proxy (VPD-weighted, logistic). Superseded by ML-02. |
| 50–55 | PRE-ML-01, 01B, 01C, 01D2, 01E, 01F ★ | Future enrichment: load `huss` and `sfcWind`, remap to 14 × 22 (nearest neighbor), compute `VPD_phys_kPa` from tasmax + huss + constant p0 = 101,325 Pa, rolling 7/30-day features, drop the 29-day rolling-window burn-in → `ds_model`. |
| 59–61 | PRE-ML-01H, PRE-ML-02, 02B ★ | Build `ds_hist_enriched` from **raw** CMIP6 files and a MultiIndex `X_hist` (feature, grid). **See bug #1.** |
| 65–66 | ML-01, ML-02 (fixed) ★ | Proxy label `y_proxy` from `PR_30d_sum_mm` + `dry_streak_days`, top 10%. |
| 67 | ML-03 ★ | Time split: train ≤ 2015, validate 2016–2020. Drops the two label-defining features (leakage fix). 11 features. |
| 68 | ML-04 ★ | RF (400 trees, min_samples_leaf=3, class_weight="balanced_subsample", random_state=42) + logistic regression (StandardScaler, lbfgs, max_iter=400, class_weight="balanced"); both with sigmoid calibration, cv=3. |
| 69 | ML-05 ★ | Score 2021–2050 (3,365,824 × 11) → `MPI-ESM1-2-HR_p_fire_2021_2050_SEUS_enriched.nc` holding `p_fire_rf` and `p_fire_logit`. |
| 73–76 | ML-05-DIAG | Seasonal climatology plus annual mean/p95/max plots (the paper figures). |

**Final feature list (11):** `PR_7d_sum_mm, VPD_phys_30d_mean, VPD_phys_7d_mean, VPD_phys_kPa, huss, huss_30d_mean, huss_7d_mean, sfcWind, sfcWind_30d_mean, sfcWind_7d_mean, tasmax`

**Reference results to reproduce** (saved outputs in the canonical notebook):
- ML-02: 674,828 rows, positive rate 0.0991, threshold 1.566
- ML-03: X_tr (103,488 × 11), X_va (562,408 × 11)
- RF: train ROC-AUC 1.000; **valid ROC-AUC 0.994, Brier 0.018, AP 0.958**, best-F1 0.864 at threshold 0.589
- Logistic: **valid ROC-AUC 0.989, Brier 0.024, AP 0.918**, F1 0.803
- Future: RF p ∈ [0.0139, 0.0776], mean ≈ 0.0276; logistic p ∈ [~1e-43, 0.665]. Seasonal peak in late summer / early fall; weak 2021–2050 trend.

## 4. Known bugs and methodological gaps (fix in this order)

1. **Historical enrichment used only 2015–2020.** In PRE-ML-02 the historical glob is `os.path.join(BASE, "CMIP/CMIP/MPI-M/...")` with `BASE=.../data_fresh/CMIP6`. The real path was `.../data_fresh/CMIP6/CMIP/MPI-M/MPI-ESM1-2-HR/historical/...`, i.e. one `CMIP` too many. Only the 18 SSP245 files matched, so `ds_hist_enriched` had 2,191 days (2015–2020). Training was effectively **2015 only** (103K rows) while validation was 2016–2020 (562K rows). Fixing this should give the full 2001–2020.
2. **The final enriched model bypasses bias correction.** PRE-ML-01* and PRE-ML-02 read raw CMIP6, so Block 2's ERA5-Land corrections only ever reached the baseline model. Decide deliberately: either extend bias correction to tasmax/huss/sfcWind for history and future (applying the historical transfer functions to the future), or document the omission.
3. **Temperature correction used a weak reference.** ERA5-Land was pulled as a single 00:00 UTC snapshot per day (~7–8 pm local), so "t2m" is not a daily maximum. Use the CDS dataset `derived-era5-land-daily-statistics` (daily max of 2 m temperature, daily mean wind, daily sum of precipitation) instead.
4. **The proxy label is circular by construction.** Even after dropping the two label variables, `PR_7d_sum_mm` (correlated with `PR_30d_sum_mm`) remains, so validation scores are optimistic. The real fix is observed labels (§6, step 3). Until then, describe outputs as "fire-favorable conditions".
5. **Inconsistent dry-day threshold:** 0.1 mm/day (Block 3 / Path A) vs ~1 mm/day (later historical rebuild). Pick one (1 mm is conventional) and use it everywhere.
6. **Physics approximations:** constant surface pressure (101,325 Pa) for VPD from `huss`; nearest-neighbor remapping. Acceptable for now; note them.
7. **`dry_streak` dtype trap:** xarray stored it as `timedelta64[ns]` and reloaded it as nanoseconds (~7.3e15). Always store it as float32 days with `units="days"`, and check after reloading.
8. **Notebook state fragility.** Much of the original pain came from kernel restarts, stale variables and old file paths (`PathA_v3` vs `_enriched`, a file named `2021_2100` that only ran to 2050). Move to scripts.
9. **Single climate model, single scenario, one member.**

## 5. Upstream data availability (checked 2026-10-27)

| Source | Status | Access notes |
| --- | --- | --- |
| CMIP6 MPI-ESM1-2-HR daily (`tasmax`, `pr`, `huss`, `sfcWind`; historical + ssp245; r1i1p1f1) | **Available.** The ESGF search APIs at `esgf-data.dkrz.de` and `esgf.ceda.ac.uk` return the ssp245 datasets (data nodes `esgf3.dkrz.de`, `esgf.ceda.ac.uk`). | The `esgf-node.ornl.gov` / `llnl.gov` Solr search returned no usable response. Files are global, ~5-year chunks (21 files per variable for 2000–2100). Either download and crop locally, or subset server-side via OPeNDAP one variable-year at a time (THREDDS has a **500 MB per-request cap**). Old cache layout: `CMIP6/CMIP/MPI-M/...` (historical) and `CMIP6/ScenarioMIP/DKRZ/...` (ssp245), version `v20190710`. |
| ERA5-Land | **Available** on the current CDS (`reanalysis-era5-land` and `derived-era5-land-daily-statistics` both return 200). | The CDS migrated to a new system in 2024. Old API endpoints/keys may fail: regenerate the key from the CDS profile, update `~/.cdsapirc` to the current format, and upgrade `cdsapi`. Large requests hit `403 cost limits exceeded`, so chunk by month. Some "`.nc`" downloads arrived as ZIP or GRIB; check the file header (`PK` = zip). |
| FPA-FOD (Short, 6th ed., 1992–2020), the US wildfire occurrence point database | **Available**, [RDS-2013-0009.6](https://www.fs.usda.gov/rds/archive/catalog/RDS-2013-0009.6) (GPKG/SQLite/GDB). | Best first source of **observed labels**: discovery date + lat/lon + size, covering the whole 2001–2020 training window. |
| MTBS burned-area perimeters | Portal up ([mtbs.gov/direct-download](https://www.mtbs.gov/direct-download)). | Large fires only (≥ 500 acres in the East, ≥ 1,000 in the West). Useful for burned-area work; too sparse for SE daily occurrence on its own. |
| MODIS MCD64A1 v061 burned area | Product page up ([LP DAAC](https://lpdaac.usgs.gov/products/mcd64a1v061/)). | 500 m monthly burned area, 2000–present. Needs an Earthdata login. Captures SE prescribed burns, so treat with care. |
| GEFF / ERA5 fire-weather index (CEMS) | Not checked; was planned in "Block 2" but never completed. | Optional: an external FWI benchmark. |

Not verified: whether CanESM5 SSP245 daily files are now reachable (they were missing locally, not necessarily upstream).

## 6. Recommended roadmap

**Step 0: set up a reproducible project (no notebooks for core logic).**
- Ask the user where the project should live (e.g. recreate `~/Desktop/CLA`) and whether to make it a git repo.
- Create a fresh conda/mamba env: python 3.11, xarray ≥ 2024, pandas 2.2, numpy, scipy, scikit-learn ≥ 1.4, netCDF4, h5netcdf, dask, cftime, cdsapi (latest), intake-esgf (latest; confirm search works), geopandas (for fire labels), matplotlib, joblib.
- Lay out `config.yaml` (bbox, years, model, member, thresholds, paths), `src/` modules (download, stitch, bias-correct, features, labels, train, project, diagnostics), and a `data/raw|interim|processed` tree. Persist models with joblib. Keep notebooks only for exploration and figures.

**Step 1: re-acquire data (confirm sizes with the user first).**
- CMIP6 MPI-ESM1-2-HR daily `tasmax, pr, huss, sfcWind`: historical 2001–2014 + ssp245 2015–2050. Crop to the bbox immediately after each file and delete the global file. Optionally add `uas, vas, ps`.
- ERA5-Land daily statistics 2001–2020 for the bbox: daily max t2m, daily sum of precipitation, daily mean 10 m wind (or u/v), and dewpoint if you want RH/VPD from the reference too.

**Step 2: reproduce, then fix.**
- Port the ★ blocks to scripts. First reproduce the reference metrics (§3) with the same 2015-only quirk, to confirm the port is faithful.
- Then apply fixes #1 (full 2001–2020 history), #5 and #7, and re-run.
- Then fix #2/#3 (consistent bias correction using daily-max references) and re-run. Report metric deltas at each stage.

**Step 3: observed labels (the most important scientific upgrade).**
- Grid FPA-FOD ignitions to the 14 × 22 grid × day (or week) → `fire_occurred` ∈ {0,1}. Consider excluding prescribed/debris-burn causes, or keeping a cause-split variant (SE US has heavy human ignition).
- Retrain with **all** climate features (no leakage issue once the label is independent).
- Report ROC-AUC, PR-AUC (base rate will be far below 10%), Brier and reliability curves.
- Expect much lower but honest scores.

**Step 4: validation and interpretation.**
- Keep the temporal split. Add spatial-block cross-validation.
- Add permutation importance / SHAP, and check effect directions make physical sense (higher VPD → higher risk).
- Separate seasonal cycle from trend: anomaly vs a 2001–2020 day-of-year climatology; annual p95 trend 2021–2050.

**Step 5: robustness.**
- Add CanESM5 (and ideally 2–3 more models with good fire-weather skill per the GMD 2023 paper: https://gmd.copernicus.org/articles/16/3103/2023/).
- Add SSP5-8.5 as a stress scenario. Report ensemble spread.

## 7. Working agreements
- After every step, print an audit: shapes, time range, NaN %, min/median/max per variable, units. "It ran" is not "it worked".
- Never trust a near-perfect score. Check the label against the features first.
- Write outputs to new, versioned filenames. Close datasets before overwriting.
- Explain results in plain English for the user alongside the technical output.

## 8. Further context
- Interview brief with a stage-by-stage history and a chat map: https://claude.ai/artifact/8EQsyrhKseh26aLmBwCaGd
- The user's ChatGPT project "CLA: CMIP6" (11 chats, Oct 2025 – Apr 2026) holds the full build history. Key chats: "(ML) CMIP6 wildfire-risk pipeline", "ML pipeline continuation steps", and its three Dec 14 branches.
