# Milestone 1a: Data decisions

Recommendations for which datasets, climate models, labels, periods and storage v2 should use. Written 2026-11-02, building on [LITERATURE_REVIEW.md](LITERATURE_REVIEW.md) (cited there as [n]; new sources here are cited as [Dn] and listed at the end).

**Status: proposed, pending the owner's approval.** Nothing here is final until the owner confirms it in the PR.

**Owner's answers so far (2026-11-02, in session; formal approval still pending):** download **Option B** (everything in Milestone 1, ~38 GB, knowingly above the 20 GB guideline); offshore wind **diagnostic only** (§1.4); defaults accepted for the sixth model (MRI-ESM2-0), labels, periods and storage. Persistent storage between sessions is still open (§6). Added 2026-11-02: requirements from the Milestone 5 strain index (§8).

Confidence tags: **[Certain]** = checked directly (file listings, downloaded test files, official docs); **[Likely]** = strong inference from documentation or measurements; **[Guessing]** = a reasoned estimate that should be checked.

---

## The three things to know first

1. **The 20 GB download budget cannot cover the full plan in one go.** [Likely, based on measured file sizes] Six models × two scenarios × two regions through 2100, plus 34 years of gridMET, means about **38 GB transferred**. That data is already small, because it's cropped to the regions on the server or immediately after download. The gridMET national files alone are about 17 GB for 1991–2024. **Recommendation:** Milestone 1 downloads only what Milestones 2–4 need: observed weather, fire records, and climate-model *historical* runs, about **20 GB transferred and ~4 GB kept**. The future projections (another ~18 GB) wait until Milestone 5, when they're actually used. This needs the owner's OK, because it sits right at the limit.
2. **The machine-learning model must be trained on observed weather (gridMET), not on climate-model weather.** [Certain] A climate model's "historical" run has realistic *statistics*, but its weather on, say, 8 Nov 2018 has nothing to do with the real weather that day. So it can't be matched to the Camp Fire. The climate models only enter when we score the future. Because NASA bias-corrected NEX-GDDP to a *different* observed dataset (GMFD, not gridMET), Milestone 2 has to add one more adjustment step that maps each climate model onto gridMET over 1991–2014. Without it, the trained model would see systematically "wrong" weather in the future runs.
3. **NEX-GDDP has wind speed but no wind direction.** [Certain] So the planned Santa Ana / Diablo "offshore wind" feature can be measured in the observed data (gridMET has direction), but not in the future projections. Either it becomes a diagnostic only, or a later milestone adds a large-scale offshore-wind index from raw CMIP6 pressure fields. This is a scientific decision for the owner (§1.4).

Also found: **FPA-FOD contains no "prescribed fire" cause code.** It's a wildfire database, so the current config's `exclude_causes: [prescribed]` silently does nothing. **MIROC6 has no specific humidity (`huss`)** in NEX-GDDP, so VPD should be computed from relative humidity (`hurs`), which every model has.

---

## Summary table

| # | Question | Recommendation | Main alternative(s) | Transfer | Kept on disk |
| --- | --- | --- | --- | --- | --- |
| 1 | Climate projections | **NEX-GDDP-CMIP6 v2.0**, fetched through NASA's THREDDS subset service (server-side crop), with S3 as a fallback | LOCA2 (CA only for humidity/wind); raw CMIP6 | 20.6 GB for everything; 2.5 GB for historical only | same |
| 2 | Models | **ACCESS-CM2, MPI-ESM1-2-HR, EC-Earth3, FGOALS-g3 (r3i1p1f1), MIROC6, MRI-ESM2-0**; variables `tasmax, tasmin, pr, hurs, sfcWind` | NorESM2-MM or GFDL-ESM4 as the 6th model | 3.4 GB per model (both regions) | same |
| 3 | Observed weather | **gridMET** 1991–2024: `tmmx, pr, vpd, vs, erc, th`, averaged to the 0.25° grid on download | PRISM (no wind/ERC); ERA5-Land (needs an account) | 17.3 GB (national files, shared by both regions) | ~1 GB |
| 4 | Fire labels | **FPA-FOD 7th ed.** (1992–2024); **cell-day**, **≥ 100 acres**, **all causes** primary; cause and size variants as sensitivity tests | Cell-week label; ≥ 300 acres; CAL FIRE FRAP perimeters for CA | 0.23 GB | ~0.05 GB |
| 5 | Periods | Train **1992–2014**, validate **2015–2019**, test **2020–2024** (all gridMET); baseline 1991–2020 | Keep PLAN's 2001–2015 / 2016–2020 split | — | — |
| 6 | Storage | **Re-download per milestone from the public sources**, driven by a committed manifest with checksums; **commit only small derived files** (≤ 25 MB each) | GitHub Release assets (awkward while the repo is private); Zenodo at the end | — | — |
| 7 | Web outputs | **COG** rasters for maps, a **GeoJSON** grid with summary attributes, **CSV/JSON** time series, **Zarr** for internal daily cubes | PMTiles (only if we ever publish 4 km layers) | — | few MB per map |
| 8 | Strain index needs (M5) | Keep **daily, per-cell** risk for every model × scenario; assign every cell to **EPA Level III ecoregion** and **GACC** subregions; validate against the **daily National Preparedness Level** (NIFC spreadsheet 1990–2022 + NICC annual reports 2023–2024) and against **observed simultaneous large fires** from FPA-FOD | Validate against national PL only; skip validation and label the index unvalidated | < 0.2 GB (boundaries, PL files) | daily risk cubes ~2.3 GB (not committed); strain series a few MB (committed) |

**Recommended Milestone 1 download (Option A):** gridMET + FPA-FOD + boundaries + NEX-GDDP *historical* for all 6 models = **~20 GB transferred, ~4 GB kept, ~1.5–2 h** [Likely]. **Option B** (everything now) = ~38 GB transferred, ~25 GB kept, ~6–8 h [Likely]. A cheaper **Option A-minus** (NEX historical for MPI-ESM1-2-HR only) is ~18 GB.

---

## 1. Climate projections: NEX-GDDP-CMIP6

### In plain English
NEX-GDDP-CMIP6 is still the right choice. It covers both of our regions with the same method, includes humidity and wind (which fire depends on), and is free with no account. Its weakness is resolution: one grid cell is about 25 km across, which blurs California's mountains and the narrow canyons where Santa Ana winds speed up. No data set that covers both regions does better. We'll be honest about that limit rather than pretend the data is sharper than it is.

### Comparison

| | NEX-GDDP-CMIP6 v2.0 | LOCA2 (UCSD) | Raw CMIP6 (ESGF) |
| --- | --- | --- | --- |
| Resolution | 0.25° (~25 km) [Certain] | 6 km North America; 3 km California [D3] | ~100–250 km |
| Coverage | Global → both regions [Certain] | CONUS (6 km) or California (3 km) | Global |
| Fire-relevant variables | `tasmax, tasmin, pr, hurs, huss, sfcWind, rsds, rlds` [Certain] | California set: Tmax, Tmin, precip, humidity, U/V wind, wind speed, RH, solar [D3]. The CONUS set's humidity/wind is unverified; we believe it's temperature and precipitation only [Guessing] | Everything, including `uas/vas` (wind direction) and `psl` |
| Bias correction | BCSD quantile mapping to **GMFD** at 0.25°, 1960–2014 [D1] | LOCA2 to Livneh-unsplit observations [D3] | None (v1's bugs came from doing it ourselves) |
| Access | Anonymous S3 plus a THREDDS subset service [Certain] | Public HTTP / Cal-Adapt | ESGF; v1 hit broken search nodes |
| Verdict | **Use for both regions** | Best for a *California-only* sensitivity check later | Use only for an optional offshore-wind index (§1.4) |

**Tradeoff:** LOCA2 would give sharper California maps, but the Southeast comparison would then use a different downscaling method. That breaks the "same pipeline, two regions" design. Raw CMIP6 is too coarse and would bring v1's bias-correction problems back.

### 1.1 Humidity and wind quality (what the v2.0 tech note says) [Certain, from D1]
- Every variable for every model we need now has a `_v2.0.nc` file alongside the older `_v1.0`/`_v1.1` files ([inventory](data_decisions/nex_gddp_s3_inventory_2026-11-02.txt)). **Always use the highest version.** The v2.0 fixes that matter to us:
  - `hurs` is capped at 105%; v1.1 still had unrealistically high values. We'll clip to 100% when computing VPD.
  - `huss` and `sfcWind` are floored at 0, because negative values had leaked through from CMIP6.
  - `tasmax/tasmin` were fully reprocessed, with swaps where tasmax < tasmin.
  - `pr` had dry-area over-correction fixed.
- **Each variable is bias-corrected separately.** [Certain, D1 §3.2] So a day's temperature and humidity aren't guaranteed to be physically consistent with each other. VPD computed from them can therefore have biases that neither input shows on its own. Milestone 2's bias check must compare *derived VPD* against gridMET's VPD, not just the raw inputs.
- BCSD keeps each model's own day-to-day weather sequence and trend; it only shifts and rescales the distribution [D1 §5.2–5.3]. So extreme fire-weather days come from the *climate model's* weather, at the model's native resolution (~100 km for MPI-ESM1-2-HR, ~200 km for FGOALS-g3) [Likely].
- **Reference dataset:** GMFD (Princeton Global Forcing), 0.25°, which blends reanalysis with observations [D1 §3.2.1.2]. It isn't gridMET. That's why point 2 at the top calls for an extra quantile-mapping step to gridMET.

### 1.2 Limits of 0.25° for California [Likely]
- **Terrain:** the Sierra Nevada climbs from the valley floor to over 4,000 m within about two grid cells, so one cell mixes oak foothills with subalpine forest. Mitigation: report results by subregion (forest vs. shrub/grass) and mask cells that are mostly outside California.
- **Offshore winds:** Santa Ana and Diablo gusts are local (canyon and pass scale) and short-lived, while NEX-GDDP stores *daily-mean* wind *speed* at 25 km. These events will be underestimated, and they can't be told apart from onshore wind because there's no direction. gridMET's own wind is also coarse, since it comes from NLDAS-2 at ~12 km [Likely].
- **Coast:** cells with a lot of ocean are missing (`NaN`). 21% of the California bounding box is ocean in the test file [Certain]. A few coastal fires will fall in cells we must snap to the nearest land cell.

### 1.3 Access method (affects the data budget) [Certain, measured]
- The S3 files are stored **one whole-globe day per chunk** (`chunks = (1, 600, 1440)`). Reading California straight from S3 still pulls the full ~250 MB global file: 48 s per variable-year in a test.
- NASA's THREDDS **NetCDF Subset Service** (`ds.nccs.nasa.gov/thredds/ncss/...`) crops on the server. It returned California `hurs` for 2050 as a **1.5 MB** file in **8 s**, and a Southeast year in ~2 MB. That's ~170× less data. The request **must include `time_start`/`time_end`**; without them it silently returns a single day.
- **Recommendation:** use NCSS first, fall back to S3, and verify each file after download (shape, time steps, no all-NaN days).
- Calendars differ between models: FGOALS-g3 uses a `noleap` calendar [Certain]; others may use 360-day calendars. The downloader must keep `cftime` dates, and features must handle missing 29 Feb.

### 1.4 Offshore-wind feature: decision for the owner
| Option | What it means | Tradeoff |
| --- | --- | --- |
| **A. Diagnostic only (recommended for now)** | Download gridMET wind direction (`th`, ~1 GB). Use it to study how offshore events relate to observed fires, but leave it out of the projection model | Simple and honest; the projections then can't show changes in offshore-wind risk |
| B. Large-scale index from raw CMIP6 | Later milestone: a daily pressure-gradient (Santa Ana-type) index from raw CMIP6 `psl`, used in both training (from reanalysis) and projections | Captures the regime change, but needs a second climate data source and its own bias check |
| C. Drop it | Remove `offshore_wind` | Loses a documented driver of Southern California fires [7] |

---

## 2. Climate models

### In plain English
All five of the California-assessment models are available, so we keep them. We add **MRI-ESM2-0** as the sixth: a mid-range-warming model that a US-wide evaluation also uses, which helps the Southeast comparison. Two models need a non-default "member" (run number), and one has no specific-humidity data, so we compute dryness from relative humidity for all six to treat them the same way.

### Verified availability in `s3://nex-gddp-cmip6` (listed 2026-11-02) [Certain]
Every row below has complete `historical` (1950–2014), `ssp245` and `ssp585` (2015–2100) files for the variables shown, with `_v2.0` the latest version for every year. Full listing: [data_decisions/nex_gddp_s3_inventory_2026-11-02.txt](data_decisions/nex_gddp_s3_inventory_2026-11-02.txt).

| Model | Member | Grid label | tasmax | tasmin | pr | hurs | huss | sfcWind | Role |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACCESS-CM2 | r1i1p1f1 | gn | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | CA 5th Assessment set [12] |
| MPI-ESM1-2-HR | r1i1p1f1 | gn | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | CA set; v1's model (continuity) |
| EC-Earth3 | r1i1p1f1 | **gr** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | CA set |
| FGOALS-g3 | **r3i1p1f1** (no r1) | gn | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | CA set; `noleap` calendar |
| MIROC6 | r1i1p1f1 | gn | ✓ | ✓ | ✓ | ✓ | **✗ missing** | ✓ | CA set |
| **MRI-ESM2-0** (proposed 6th) | r1i1p1f1 | gn | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | Mid-range sensitivity; CONUS-skill set [D5] |
| *NorESM2-MM* (alt.) | r1i1p1f1 | gn | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | Low-sensitivity alternative |
| *GFDL-ESM4* (alt.) | r1i1p1f1 | **gr1** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | US model, low sensitivity |
| *CNRM-ESM2-1* (not recommended) | r1i1p1f**2** | — | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | High sensitivity ("hot") [13] |

**Variable decision:** download `tasmax, tasmin, pr, hurs, sfcWind`, replacing `huss` with `tasmin`. Reasons:
1. `hurs` exists for all six models, but `huss` doesn't (MIROC6).
2. VPD can then be computed the same way for every model: saturation vapour pressure from the mean of es(tmax) and es(tmin), times (1 − hurs/100). This follows the FAO-56 style and needs no surface pressure. v1 had to assume a constant 101,325 Pa (v1 bug #6).
3. `tasmin` also allows a warm-night feature.

`huss` can be added later as a cross-check for the five models that have it.

**Why MRI-ESM2-0 as the 6th model:** [Likely] It has mid-range climate sensitivity (ECS ≈ 3.1 K) [D6], so it isn't screened out as a "hot model" [13]. It's one of the models chosen for the DOE SECURE Water Act CMIP6 downscaling over CONUS, which was based on the skill ranking in [D5]. *I couldn't open the regional table in [D5], so its Southeast skill specifically is unverified [Guessing].* The five California models were selected for California skill [12]; no equally vetted set exists for the Southeast. Using the **same six models in both regions** keeps the comparison clean.

**Tradeoff:** NorESM2-MM would lower the ensemble's average warming (ECS ≈ 2.5 K); MRI-ESM2-0 keeps it near the middle. Either is defensible. If the owner prefers a US-developed model, GFDL-ESM4 (ECS ≈ 2.6 K) is the other option.

---

## 3. Observed weather reference: gridMET

### In plain English
gridMET stays. It's the only free, no-login dataset that covers both regions daily at ~4 km *and* includes VPD, wind and the Energy Release Component (ERC), a standard US fire-danger index. That makes ERC a ready-made yardstick: if our ML model can't beat "just use ERC", it isn't adding much.

| | gridMET [D2] | PRISM | Daymet | ERA5-Land |
| --- | --- | --- | --- | --- |
| Resolution | ~4 km daily, 1979–present [Certain] | 4 km / 800 m daily | 1 km daily | ~9 km hourly |
| VPD | ✓ daily mean (kPa) | vpdmin/vpdmax | vapour pressure only | via dewpoint |
| Wind | speed + direction (`vs`, `th`) | ✗ | ✗ | ✓ u/v |
| ERC / fire danger | ✓ (`erc`, NFDRS fuel model G) | ✗ | ✗ | ✗ |
| Account needed | No [Certain, downloaded] | No | No | **Yes (CDS key)**; v1 had migration problems |
| Verdict | **Use** | No wind or ERC | No wind; very large | Account plus v1 pain |

- **Is gridMET's VPD the right target?** Yes [Likely]. It's the dataset behind the key western-US VPD-fire studies [1, 2], and it's daily mean VPD, which we can reproduce from climate-model variables.
- **Is ERC the right benchmark?** Yes, as a *percentile per cell*, since raw ERC values aren't comparable across fuel types [Likely]. ERC can't be computed from NEX-GDDP (it needs RH min/max and precipitation duration), so it's a benchmark for 1992–2024 only, not a projected variable.
- **Variables:** `tmmx, pr, vpd, vs, erc, th`, 1991–2024. 1991 gives antecedent rainfall for early 1992. We drop `tmmn`, `rmin`, `rmax` and `sph` to stay within the budget. VPD already carries the humidity signal, and we'll add `tmmn` only if a warm-night feature is chosen. The data ends **2026-10-31** on the server [Certain]; 2025–2026 is unused because the labels end in 2024.
- **Download route:** gridMET is fastest as national annual files (`northwestknowledge.net/metdata/data/<var>_<year>.nc`, 28–147 MB each, ~6 MB/s) [Certain]. Each file is cropped to *both* regions, averaged to the NEX-GDDP 0.25° grid, and then deleted. The THREDDS subset service also works, but only with `accept=netcdf` (NetCDF-4 output errors), and it sends *uncompressed* data: 42 MB per variable-year for California, ~110 MB for the Southeast, more than the national file covering both [Certain].
- **Regridding:** gridMET's 4 km cells are averaged into each 0.25° cell (area-weighted block mean). Wind direction `th` is averaged as a vector using `vs`, not as an angle.
- **Coverage note:** gridMET's southern edge is 25.07° N [Certain], so the Southeast box (24° N) loses the Florida Keys row. That's acceptable; document it.

---

## 4. Fire labels: FPA-FOD 7th edition

### In plain English
We use the US Forest Service's national fire-record database (2.66 million fires, 1992–2024) [15]. A "positive" is a 25 km grid cell on a day when a fire was discovered that grew to at least 100 acres. These are rare: about **1 in 1,600 cell-days** in California and **1 in 1,700** in the Southeast. That's why accuracy alone is meaningless and we report PR-AUC against this base rate. We keep all causes in the main label, because in California 42% of fires have no recorded cause, and filtering by cause would throw that data away. Cause-based versions are kept as side experiments.

### Measured label statistics [Certain, computed from the downloaded 7th edition]
Full output: [data_decisions/fpa_fod_label_stats_2026-11-02.txt](data_decisions/fpa_fod_label_stats_2026-11-02.txt). Grid = 0.25°; 12,054 days.

| Label | California fires/yr | CA positive rate (cell-day) | CA (cell-week) | Southeast fires/yr | SE positive rate (cell-day) | SE (cell-week) |
| --- | --- | --- | --- | --- | --- | --- |
| Any size | 8,583 | 2.6 % | 12.6 % | 28,486 | 2.8 % | 13.9 % |
| ≥ 10 acres | 576 | 0.20 % | 1.3 % | 5,094 | 0.55 % | 3.3 % |
| **≥ 100 acres (recommended)** | **182** | **0.063 %** | 0.43 % | **531** | **0.060 %** | 0.40 % |
| ≥ 300 acres | 98 | 0.034 % | 0.23 % | 167 | 0.019 % | 0.13 % |
| ≥ 1,000 acres | 52 | 0.018 % | 0.12 % | 45 | 0.005 % | 0.036 % |

Other findings:
- **Seasons differ completely.** 66% of California's ≥ 100-acre fires start in June–August. 51% of the Southeast's start in February–April, during the dormant season [Certain]. This supports the two-region comparison and means the Southeast model must not be tuned for summer.
- **Cause mix.** California: 67% human, 11% natural (lightning), 22% unknown; at ≥ 100 acres, 21% are lightning. Southeast: 87% human; "Debris and open burning" is 36% of all fires and 16% of ≥ 100-acre fires [Certain].
- **Reporting changes.** Southeast record counts fall from ~36,000/yr (1990s) to ~21,000/yr (2010s). That's almost certainly a change in which agencies report, not a real decline, since FPA-FOD warns that non-federal coverage varies by state and year [15] [Likely]. Larger fires are reported more consistently, which is another reason for the ≥ 100-acre threshold. Don't read trends in raw fire counts.
- **No "prescribed" cause exists.** `NWCG_GENERAL_CAUSE` has 13 values (arson, debris and open burning, equipment, firearms, fireworks, minor, natural, power, railroad, recreation, smoking, other, missing) [Certain]. Prescribed burns aren't in a wildfire-occurrence database by design. Escaped ones would be logged under a regular cause [Likely]. The config's `prescribed` and `debris_burning` strings match nothing.
- **Useful extra fields:** `MTBS_ID` links large fires to MTBS perimeters; `CONT_DATE` (containment) allows a fire-duration variable for the later two-stage model idea [6].

### Recommendations
| Decision | Recommendation | Alternative and tradeoff |
| --- | --- | --- |
| Unit | **Cell-day**, keyed on discovery date. Matches daily weather and daily projections | Cell-week: 7× more positives and tolerant of discovery-date errors, but blurs the weather-fire timing. Run as a sensitivity test |
| Threshold | **≥ 100 acres in both regions.** Enough positives (~6,000 CA, ~17,500 SE) and consistently reported | ≥ 300 acres (class E+) gives a cleaner climate signal in the SE but only ~5,500 events; ≥ 1,000 acres is too sparse for CA daily (~1,700). Keep both as sensitivity tests |
| Causes | **All causes** in the primary label | Variants: CA lightning-only (`Natural`), the cleanest climate signal; SE excluding `Debris and open burning`. Note that debris burns escape *because* of dry, windy weather, so excluding them also removes real weather signal |
| CA perimeters: CAL FIRE FRAP vs MTBS | **Defer both to Milestone 3+.** Labels come from FPA-FOD points. FRAP (California, all agencies, small-fire thresholds of ~10 acres in timber) is better than MTBS (≥ 1,000 acres in the West) for California burned-area work [Likely] | Use MTBS via `MTBS_ID` if the two-stage idea [6] is pursued, since it's national and consistent across both regions |

---

## 5. Periods

### In plain English
We train and test only on years where we have *both* real weather and real fires: 1992–2024. The climate models' historical runs end in 2014, but that doesn't matter for training. We use them only to check and correct how the models' weather compares with gridMET.

| Period | Years | Data | Purpose |
| --- | --- | --- | --- |
| Train | **1992–2014** | gridMET + FPA-FOD | Fit models |
| Validate | **2015–2019** | gridMET + FPA-FOD | Tune and calibrate |
| Test | **2020–2024** | gridMET + FPA-FOD | Final held-out score. Includes the extreme 2020–2021 California seasons, a hard and honest test |
| Bias-adjustment overlap | **1991–2014** | NEX-GDDP historical vs gridMET at 0.25° | Map each model onto gridMET (Milestone 2) |
| Baseline climatology | **1991–2020** | NEX-GDDP historical (1991–2014) + ssp245 (2015–2020) | Reference for change maps. Splicing in the scenario years is standard because the scenarios barely differ before ~2030 [Likely] |
| Future windows | 2041–2070, 2071–2100 | NEX-GDDP ssp245 / ssp585 | Projections (unchanged) |

**Alternative:** keep PLAN's 2001–2015 / 2016–2020 split. That's simpler, but it throws away 1992–2000 and 2021–2024 (including 2021, a record season).

**Tradeoff of the recommendation:** holding out 2020–2024 means the training set never sees the most extreme seasons. That's the point of a test set, but it can make test scores look worse. The owner should decide whether a final refit on all years (1992–2024) is made before scoring the future. I recommend yes, refitting with the hyperparameters chosen on validation.

---

## 6. Data volume and storage

### Estimated sizes [Likely, from measured file sizes × file counts; ±25%]
| Item | Transfer | Kept (cropped) | Notes |
| --- | --- | --- | --- |
| NEX-GDDP, 1 model, 5 vars, hist 1991–2014 + ssp245 + ssp585 2015–2100, CA | 1.5 GB | 1.5 GB | ~1.5 MB per variable-year |
| same, Southeast | 2.0 GB | 2.0 GB | ~2.0 MB per variable-year |
| **NEX-GDDP, 6 models, everything, both regions** | **20.6 GB** | **20.6 GB** | ~11,800 server requests, ~8 s each |
| NEX-GDDP, 6 models, **historical only**, both regions | 2.5 GB | 2.5 GB | Enough for Milestones 2–4 |
| gridMET 6 vars × 34 yr (national files) | 17.3 GB | ~1 GB at 0.25° | The national file is deleted after cropping |
| FPA-FOD 7th ed. (SQLite zip) | 0.23 GB | ~0.05 GB (regional Parquet) | 1.0 GB unzipped, deleted after subsetting |
| State boundaries + EPA Level III ecoregions | ~0.1 GB [Guessing] | ~0.02 GB | For masks and subregions |
| **Option A (recommended Milestone 1)** | **~20 GB** | **~4 GB** | ~1.5–2 h |
| Option B (everything now) | ~38 GB | ~25 GB | ~6–8 h; exceeds the budget |

### Where data should live between milestones
Cloud session disks are wiped, data can't go in git, and the repo is **private** [Certain].

| Option | Verdict |
| --- | --- |
| **1. Re-download from the original public sources each milestone (recommended)** | No credentials, fully reproducible, and the download code gets tested every time. Each milestone downloads only what it needs (Milestones 2–4: gridMET + labels + NEX historical ≈ 20 GB transfer / ~1.5 h; Milestone 5: NEX futures). A committed **manifest** (`data/manifest/<region>.json`: URL, version, size, SHA-256 of each cropped file) proves each session rebuilt identical inputs |
| **2. Commit small derived files (recommended alongside 1)** | Commit gridded label tables (positives are sparse: ~6,000 rows for CA), audit reports, summary statistics and web outputs. Rule: **≤ 25 MB per file, ≤ 200 MB total under `data/published/`**. GitHub blocks files over 100 MB and warns above 50 MB |
| 3. GitHub Release assets | Up to 2 GB per file, but the agent's GitHub tools here can't create releases [Certain: no such tool]. The owner would have to upload by hand, and downloading from a *private* repo needs authentication. Becomes attractive if the repo goes public for the website |
| 4. Zenodo / Hugging Face dataset | Good for the *final* outputs (gives a citable DOI for the portfolio), but needs the owner's account. Suggest it for Milestone 7 |
| 5. Git LFS | 1 GB free storage and bandwidth per month. Too small, and it's unclear whether it works through this environment's git proxy [Guessing] |

### 6.1 Persistent storage options, priced (researched 2026-11-02)
For ~25 GB of cropped data (Option B), re-read in every later session:

| Service | What it is | Free tier | Cost for ~25 GB | Fits? |
| --- | --- | --- | --- | --- |
| **Hugging Face dataset (recommended)** | Git-style file hosting built for ML datasets | **Private: 100 GB free.** Public: "best-effort" free, expected to be useful to others, with a dataset card [D11] | **$0** | ✓ Reachable from this session [Certain, tested]. Uploads need a write token stored as `HF_TOKEN` (an environment secret). Files up to 200 GB recommended; < 10k files per folder |
| Cloudflare R2 | S3-compatible *file* storage (not Cloudflare's D1 *database*) | 10 GB free; no download (egress) fees | ~$0.23/month ($0.015/GB-month) [Likely] | ✓ Fine, but needs an account, a bucket and three keys |
| Supabase | Postgres database + auth + file storage for apps | **1 GB storage, 50 MB max file, 5 GB downloads/month**; free projects **pause after 1 week idle** [D12] | Pro plan **$25/month** (100 GB storage, 250 GB egress) | ✗ The free tier is ~25× too small, and one re-download (25 GB) is 5× the monthly egress. Supabase's strengths (a live database, user accounts, realtime) are things a static website doesn't need |

**Private vs public on Hugging Face:**
- **Private** (recommended for the working data): free up to 100 GB, and nobody can see half-finished data. Every session needs the token, even to read.
- **Public:** anyone can download without a token. That helps reproducibility and the portfolio ("download the data behind this map"). But Hugging Face asks that large public datasets be useful to others and have a dataset card. Raw regional crops of public data are of limited reuse value, so make public **only the finished outputs**, in a separate dataset, later. The sources' terms allow redistribution with attribution (NEX-GDDP is CC-BY 4.0; gridMET and FPA-FOD are US-government public data) [Likely].

**Does Hugging Face help the website?** Only a little [Likely]. The planned site (Milestone 9) is static on GitHub Pages, and its map files are a few MB (§7), so they can live in the site itself. A *public* Hugging Face dataset would be useful as the site's "download the full data" link, or for larger files such as daily risk cubes, since public files have stable URLs. It isn't required for the site to work.

**Budget rule clarification needed from the owner:** CLAUDE.md says "stop before downloading more than 20 GB in total". I suggest interpreting that as **20 GB transferred per milestone run**, counting temporary national files that get deleted. Under that rule, Option A fits (just), and Milestone 5's futures (~18 GB) fit separately.

---

## 7. Web-friendly outputs (for later milestones; nothing built now)

| Output | Format | Why |
| --- | --- | --- |
| Change maps (per scenario × window × metric, ensemble median and agreement) | **Cloud-Optimized GeoTIFF** (EPSG:4326, 0.25°) | Opens directly in web map libraries (e.g. via georaster/geotiff.js); a California map is a few KB |
| Grid-cell summary layer (baseline risk, change, model agreement, applicability flag [20]) | **GeoJSON** (or FlatGeobuf), one polygon per 0.25° cell | ~740 CA cells and ~2,300 SE cells → about 1–3 MB, small enough to load whole. PMTiles isn't needed at this size |
| Time series (annual risk, fire-season length, extreme-day counts per region, subregion and model) | **CSV + JSON** | Easy to chart on the web; tiny |
| Daily feature and risk cubes | **Zarr** (internal only) | Fast for analysis; too many small files to host as a static site |
| Metadata | **JSON** sidecar per output (units, models, scenario, version, git commit) | Every number on the website traces back to a commit |

Later milestones should write these under `data/published/<region>/` so the website milestone can just read them.

---

---

## 8. What the Milestone 5 strain index needs from the data (added 2026-11-02)

The strain index counts how many places reach extreme fire risk **on the same day**. Nothing is built now. This section makes sure the Milestone 1 data choices don't rule it out.

### In plain English
The index needs three things the plan has to protect:
1. **Every day, for every grid cell**, kept separately. If we average to months or merge cells too early, "same day" is lost.
2. **A fixed list of subregions**, so we can count *how many different areas* are under pressure, not just how many cells. Counting cells overstates simultaneity, because neighbouring 25 km cells in climate data move together.
3. **Something real to check it against.** The US National Preparedness Level (PL 1–5) is set daily by fire managers based on how stretched firefighting resources are. **Daily records exist and are downloadable** for 1990–2022, and the official annual reports give exact change dates for 2023–2024. So the index can be validated over our whole 1992–2024 training period.

### 8.1 Daily, per-cell outputs and subregions
| Requirement | How the data choices meet it | Confidence |
| --- | --- | --- |
| Daily resolution end-to-end | NEX-GDDP and gridMET are kept as **daily** files (§1, §3). Milestone 2 features are rolling windows *ending on each day*, never monthly means. Milestone 5 saves **daily risk per cell, per model, per scenario** (Zarr, internal) before any summary | [Certain] the inputs are daily |
| Same cells in every dataset | Everything lives on the one NEX-GDDP 0.25° grid: gridMET is averaged onto it (§3) and fires are gridded onto it (§4). So "cell 1,234 on 2050-08-15" means the same place in every model | [Certain] |
| Size of the daily risk cubes | 2015–2100 × 6 models × 2 scenarios, stored as int16 probabilities (×10,000): **~0.6 GB CA, ~1.7 GB SE**. Re-created per milestone, not committed. The *strain series* (daily counts per region × model × scenario) are a few MB and can be committed for the website's "strain calendar" | [Likely] |
| **Subregions** | Assign each cell, once, by majority area, to (a) an **EPA Level III ecoregion** (public, no login, a few MB) and (b) a **Geographic Area Coordination Center (GACC)** from NIFC's open-data boundaries. CA spans *North Ops* and *South Ops*; the SE sits in the *Southern Area*. GACCs are the units fire managers actually move resources between and the units used in McGinnis et al. [D7], so counts per GACC are the most meaningful. California's existing `forest` / `shrub_grass` split can be built by grouping ecoregions. The Southeast currently has **no subregions** (`subregions: []`); it needs ecoregion groups too | [Likely] that these are the right units; the exact grouping is the owner's call |
| Masks | Add a state mask (Census cartographic boundaries) and drop cells that are mostly ocean or outside the region, so counts aren't inflated by edge cells | [Certain] needed |
| **Spatial co-occurrence must survive bias adjustment** | The index depends on *which cells are extreme together*. NEX-GDDP keeps each climate model's own daily weather pattern [D1 §5.2], and the Milestone 2 quantile mapping to gridMET works cell by cell while keeping each day's rank, so the daily pattern is mostly preserved. Two cautions: (1) 0.25° cells inside one climate-model grid box (~100–200 km) are smoother and more correlated than real weather, which is another reason to count **subregions** and not cells; (2) Milestone 2's bias check should compare the **distribution of daily "extreme-cell counts"** from NEX historical vs. gridMET over 1991–2014, not just per-cell averages | [Likely] |
| "Extreme" threshold | Define extreme per cell as a percentile of that cell's own 1991–2020 risk (e.g. ≥ 95th), so arid and humid cells are treated alike. This needs the 1991–2020 baseline from NEX historical + ssp245 (§5), which is already planned | [Likely] |

**Config changes for this (in this PR):** `strain_index` section (thresholds and subregion sources, *not used until Milestone 5*); boundary sources for ecoregions, GACCs and states added to the Milestone 1 download list.

### 8.2 Historical National Preparedness Level records
**Answer: yes, daily records can be downloaded, with no login.** [Certain, downloaded and audited 2026-11-02; [audit](data_decisions/national_pl_audit_2026-11-02.txt)]

| Source | Years | Resolution | Format | Status |
| --- | --- | --- | --- | --- |
| **NIFC spreadsheet** `https://www.nifc.gov/sites/default/files/2020-09/PreparednessLevels.xlsx` [D9] | **1990–2022 complete**; 2023 only partly filled | **Daily** national PL (1–5) | Excel: one sheet per month, rows = day of month, columns = year, plus a "days at each level" summary block underneath | Downloaded (150 KB). 12,204 days parsed; 0.05% missing (all in 2023); all values 1–5 |
| **NICC annual reports** ("Wildland Fire Summary and Statistics"), section *National Preparedness Levels* [D10] | 2023, 2024 checked (other years exist) | Exact **dates of every PL change**, which lets us rebuild a daily series, plus a table of days at each level per month | PDF | Both downloaded and read. 2024: 14 changes; 59 days at PL 5. 2023: 6 changes; no PL 5 |
| Geographic Area (GACC) PLs, e.g. South Ops, North Ops, Southern Area | Not found as a historical archive | Daily (published in each day's *Incident Management Situation Report*) | PDF per day | **Not available as a clean history** [Likely]. The Northwest GACC publishes its own historical PL charts, but California and the Southern Area didn't turn up. Scraping years of daily reports is possible but fragile; not recommended now |

What the series shows (1992–2024): days at PL 4–5 range from **0** (1993, 1997, 2004, 2009, 2010, 2019) to **99** (2021) per year. That year-to-year spread is the signal we'd validate against.

**Caveats** [Likely]:
- The PL is **national**. It reflects fires in all regions, including Alaska and the Great Basin, and resource availability, not just weather. Agreement with a California-only or Southeast-only index will be partial. California usually drives national demand in big years, so the CA test is the more informative one.
- The PL is set by people (the National Multi-Agency Coordinating Group), and the criteria have been revised over the decades. Compare within periods, and report agreement as a correlation or skill score, not a perfect match.
- The spreadsheet sits under a 2020 folder but includes 2021–2022, so it was updated in place without a version. Milestone 1 should store its SHA-256 in the manifest and **cross-check one overlap year** (e.g. 2022) against that year's annual report.
- Minor inconsistency: the 2023 report's narrative says PL 2 began May 8, but its change list says May 9. Use the change list.

### 8.3 A second, regional validation target (recommended)
Podschwit & Cullen (2020) [D8] found that counts of simultaneous fires track the PL at least as well as burned area does. We can build a **regional** version of that check from data we already have: FPA-FOD has discovery *and* containment dates (`DISCOVERY_DATE`, `CONT_DATE`), so we can count **active ≥ 1,000-acre fires per day per region and per GACC**, 1992–2024. This tests the strain index against *actual simultaneous fires in the same region*, which the national PL can't do. It's free, because the FPA-FOD download already covers it. [Likely] that `CONT_DATE` is missing for some records; Milestone 3 must report how many.

**Recommendation:** validate the Milestone 5 index against (a) daily national PL ≥ 4 and (b) daily counts of simultaneous active large fires per region from FPA-FOD. Report both and state the "fire-weather overlap, not actual resources" limit wherever the index appears.

## Proposed config changes (in this PR)
- `climate`: six models with explicit members and grid labels; variables `tasmax, tasmin, pr, hurs, sfcWind`; file version `latest` (= v2.0); access via NCSS with S3 fallback; historical years 1991–2014, future years 2015–2100.
- `reference`: gridMET variables `tmmx, pr, vpd, vs, erc, th`, years 1991–2024, aggregation to the NEX-GDDP 0.25° grid.
- `periods`: train 1992–2014 / validate 2015–2019 / test 2020–2024; bias-adjustment overlap 1991–2014.
- `labels`: FPA-FOD 7th edition (DOI), 1992–2024, cell-day, ≥ 100 acres, all causes, with listed sensitivity variants using the real `NWCG_GENERAL_CAUSE` strings.
- `storage`, `data_budget` and `outputs` sections.
- `southeast.yaml`: drop the non-matching `exclude_causes`; add the debris-burning variant. `california.yaml`: mark `offshore_wind` as diagnostic-only (owner agreed, §1.4).
- `download_stages`: everything in Milestone 1 (owner chose Option B); `data_budget` records the approved ~38 GB for this run.
- `boundaries` and `strain_index` sections (§8): ecoregion, GACC and state boundary sources; PL validation sources; thresholds for Milestone 5.

## Decisions the owner needs to make
| # | Decision | Owner's answer (2026-11-02, pending formal approval) |
| --- | --- | --- |
| 1 | Download scope: A (recommended), A-minus or B | **B**: all data in Milestone 1 (~38 GB transfer, above the 20 GB guideline) |
| 2 | Sixth model | **MRI-ESM2-0** (default accepted) |
| 3 | Offshore wind | **Diagnostic only** |
| 4 | Labels: ≥ 100 acres, cell-day, all causes | Default accepted |
| 5 | Split 1992–2014 / 2015–2019 / 2020–2024 | Default accepted. Refit on all years 1992–2024 before projecting (owner, 2026-11-02). Its effect on the projections, measured on all 6 climate models (2026-11-11), is a sensitivity row in `docs/PROJECTIONS.md` |
| 6 | Storage between sessions | **Open.** Recommended: a **private Hugging Face dataset** (free up to 100 GB), with finished outputs made public later (§6.1). Alternatives: Cloudflare R2 (~$0.23/month), the owner's computer, or re-download each session. Supabase doesn't fit (§6.1) |
| 7 | Strain-index subregions (§8.1) | **Open.** Recommended: EPA Level III ecoregions plus GACC areas |

---

## Sources (new in this document)
- **D1.** NASA NCCS (2025). *NEX-GDDP-CMIP6 v2.0 Tech Note* (updated 31 May 2025). https://www.nccs.nasa.gov/wp-content/uploads/2025/06/NEX-GDDP-CMIP6-v2-Tech_Note.pdf (sections 3.2, 4.3, 5.2–5.3 quoted above). Dataset paper: Thrasher et al. (2022) [19].
- **D2.** Abatzoglou, J. T. (2013). Development of gridded surface meteorological data for ecological applications and modelling. *International Journal of Climatology*, 33, 121–131. https://doi.org/10.1002/joc.3413. Data: https://www.climatologylab.org/gridmet.html; files at https://www.northwestknowledge.net/metdata/data/.
- **D3.** Pierce, D. W., Cayan, D. R., et al. LOCA2 downscaled CMIP6 projections. https://loca.ucsd.edu/ (6 km North America, 3 km California; training data: unsplit Livneh, Pierce et al. 2021).
- **D4.** Short, K. C. (2026). FPA-FOD 7th edition metadata (field definitions, cause codes, completeness caveats). https://www.fs.usda.gov/rds/archive/products/RDS-2013-0009.7/_metadata_RDS-2013-0009.7.html. Dataset: [15].
- **D5.** Ashfaq, M., Rastogi, D., Abid, M. A., & Kao, S.-C. (2022). Evaluation of CMIP6 GCMs over the CONUS for downscaling studies. *JGR: Atmospheres*, 127(21). https://impact.ornl.gov/en/publications/evaluation-of-cmip6-gcms-over-the-conus-for-downscaling-studies/
- **D7.** McGinnis, S., Kessenich, L., Mearns, L., Cullen, A., Podschwit, H., & Bukovsky, M. (2023). Future regional increases in simultaneous large Western USA wildfires. *International Journal of Wildland Fire*, 32(9), 1304–1314. https://doi.org/10.1071/WF22107
- **D8.** Podschwit, H., & Cullen, A. (2020). Patterns and trends in simultaneous wildfire activity in the United States from 1984 to 2015. *International Journal of Wildland Fire*, 29(12), 1057–1071. https://doi.org/10.1071/WF19150
- **D9.** National Interagency Fire Center. *Preparedness Levels* (historical daily national PL, spreadsheet). https://www.nifc.gov/sites/default/files/2020-09/PreparednessLevels.xlsx (accessed 2026-11-02)
- **D10.** National Interagency Coordination Center. *Wildland Fire Summary and Statistics Annual Report* 2023 and 2024, section "National Preparedness Levels". https://www.nifc.gov/sites/default/files/NICC/2-Predictive%20Services/Intelligence/Annual%20Reports/2024/annual_report_2024.pdf (2023: `.../2023/annual_report_2023_0.pdf`)
- **D11.** Hugging Face Hub documentation, *Storage limits* (accessed 2026-11-02). https://huggingface.co/docs/hub/storage-limits
- **D12.** Supabase pricing page (accessed 2026-11-02). https://supabase.com/pricing
- **D6.** Model climate sensitivities (ECS) from Meehl, G. A., et al. (2020). Context for interpreting equilibrium climate sensitivity and transient climate response from the CMIP6 Earth system models. *Science Advances*, 6(26), eaba1981. https://doi.org/10.1126/sciadv.aba1981. Values quoted here are approximate [Likely]; verify before publishing.
