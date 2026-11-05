# Fire-weather features (Milestone 2)

What the model's inputs are, how they're made, and how climate-model weather is made comparable to observed weather. Code: `src/wildfire/clean.py`, `features.py`, `bias.py`, `subregions.py`, `milestone2.py`; entry point `scripts/features.py --region <name>`.

## In plain English
- **Observed weather** (gridMET, 1991–2024) becomes 15 daily features per 25 km grid cell. Milestone 3 trains the fire model on these.
- **Climate-model weather** (NEX-GDDP, 6 models) goes through three steps:
  1. it's **cleaned** of a few impossible values;
  2. it's **mapped onto gridMET's statistics** with quantile delta mapping (QDM);
  3. it's turned into the **same features**.
- **Why the mapping matters:** before it, the climate models' VPD was ≈ 0.36 kPa lower than gridMET's in both regions. VPD, the "thirst" of the air, is the most important fire-weather variable. Without the mapping, a model trained on gridMET would see artificially humid futures. *Correction (review, 2026-11-03):* roughly a third of that gap comes from the VPD formula (computed from daily-mean relative humidity, it gives ~0.90× gridMET's VPD even on gridMET's own inputs), not from the models. The mapping absorbs both.
- **Subregions:** every cell is assigned to a subregion with a similar natural fire regime, taken from LANDFIRE. They're used for reporting. The LANDFIRE shares also become static vegetation inputs in Milestone 3 (owner decision A); LANDFIRE isn't derived from fire records, so this can't leak labels. The strain index will count fire-management units instead (owner decision D).

## Features (one value per cell per day; trailing windows end on that day)
| Feature | Meaning | Units |
|---|---|---|
| `vpd` | daily mean vapour-pressure deficit | kPa |
| `vpd_mean_7d`, `vpd_mean_30d` | mean VPD over the last 7 / 30 days | kPa |
| `tmax`, `tmax_mean_7d`, `tmax_mean_30d` | daily maximum temperature and its 7 / 30-day means | °C |
| `pr_sum_7d`, `pr_sum_30d` | rain over the last 7 / 30 days | mm |
| `pr_wateryear_to_date` | rain since 1 October (start of the water year), up to yesterday: grass growing this season | mm |
| `pr_prev_wet_season` | total rain of the most recently *completed* October–April wet season: carries last winter's grass growth through the autumn fire season | mm |
| `dry_streak` | consecutive days with < 1 mm rain, capped at 120 | days (float) |
| `wind`, `wind_p95_30d` | daily mean wind speed and the 95th percentile over the last 30 days | m/s |
| `erc`, `erc_pct` | gridMET Energy Release Component and its percentile within the cell's own 1992–2014 climate: **the benchmark**, not a model input; observed only | 1 / % |
| `offshore_wind` (California) | 1 if the day's wind blows from the NE–E sector at ≥ 4 m/s (Santa Ana / Diablo direction): **diagnostic only**, observed only | 0/1 |

Notes:
- A window needs at least 80% of its days present (a few masked artefact days are tolerated).
- A missing day restarts `dry_streak` rather than counting as dry.
- The plan's "monthly wind p95" became a **trailing 30-day** p95, so the value stays daily and never uses future days.

## Added in Milestone 4: green-up (`phenology.py`)
| Feature | Meaning | Units |
|---|---|---|
| `tmin` | gridMET daily minimum temperature (`tmmn`, downloaded in Milestone 4) | °C |
| `gsi` | Growing Season Index (Jolly et al. 2005): trailing 21-day mean of iTmin × iVPD × iPhoto | 0–1 |

- **Where it's computed:** in `dataset.load_region(..., greenup=True)`, not stored in the feature file.
- **Where it's used:** only by the `main_gsi` feature set; the primary model doesn't use it unless the owner adopts it (decision K).
- **Day length:** astronomical, from latitude and date.

## VPD for climate models
gridMET provides VPD directly. NEX-GDDP doesn't, so it's computed with FAO-56 (Allen et al. 1998, eq. 11–12):

`es(T) = 0.6108 · exp(17.27 T / (T + 237.3))` (kPa, T in °C); `VPD = ½[es(Tmax) + es(Tmin)] · (1 − RH/100)`

Relative humidity (`hurs`) is clipped to 100% first. NEX-GDDP corrects each variable separately, so this *derived* VPD is itself mapped onto gridMET's VPD in the next step.

## Cleaning rules (`clean.py`)
| Problem in NASA's files | Rule | How often |
|---|---|---|
| `hurs` up to 105% | clip to 100% | ~0.01% of values |
| `pr` above the cell's cap = max(300 mm, 2 × that cell's highest observed gridMET day) (catches desert spikes up to 1,293 mm, keeps hurricane rain) | set to missing | ~1 in 10 million |
| one-day temperature spike > 25 K out and back (e.g. a −61 °C night) | set to missing | ~1 in a million |
| `tasmax` > 56.7 °C (world record) | **kept**, counted as extrapolation | ~5 in 10 million, mostly EC-Earth3 SSP5-8.5 late-century Florida |
| FGOALS-g3 `tasmin` has no units | set to kelvin (after a range check) | all files |

Counts per model and scenario: `data/published/<region>/milestone2/cleaning_counts.csv`.

## Bias adjustment: quantile delta mapping (`bias.py`)
The method follows Cannon, Sobie & Murdock (2015, *J. Climate* 28, 6938–6959). The calculation runs separately for each cell, each calendar month and each variable (`tmax`, `pr`, `vpd`, `wind`), using 100 quantiles:
1. **Rank:** find each model day's rank within the model's own climate at that time (a 30-year window, moved in 10-year steps).
2. **Look up:** take gridMET's 1991–2014 value at the same rank.
3. **Add back the change:** add the model's change at that rank since 1991–2014. Temperature uses a difference; rain, VPD and wind use a ratio.

Each day keeps its rank, so the model's own weather sequence (which days and which cells are extreme together) is preserved. Zero rain and VPD values get tiny random values before taking ratios. Afterwards, rain below 0.1 mm becomes 0.

**How it was tested.** The checks are in `data/published/<region>/milestone2/` and summarised in the Milestone 2 PR.
- `bias_check.csv` is **split-sample**, and only a sanity check of the fitting code. A climate model's historical years aren't meant to match the real years, so this test can't prove a correction is good (Maraun & Widmann 2018); per-model numbers, not just medians, are in the file. The mapping is fitted on odd years and scored on even years. The *noise floor* row shows how different gridMET's own odd and even years are. For example, California rain in odd years is 13% lower, so a remaining bias smaller than that can't be told apart from year-to-year variability.
- `extreme_cell_counts.csv`: for each day, how many cells have 30-day VPD above their own gridMET 95th percentile. This checks that "many places extreme at once" behaves realistically, which the strain index depends on.
- `dependence_check.csv`: properties the mapping does **not** fit, which therefore test it fairly: correlation of VPD with wind and with temperature, day-to-day persistence, and year-to-year variability, fire season only (`fire_season_months` in the region config), gridMET vs each model raw and mapped.
- `novelty_check.csv`: share of late-century fire-season days whose 30-day VPD or temperature is above (a) that cell's own 1992–2014 maximum and (b) the region's maximum. A pooled check sees only (b).
- `trend_check.csv`: each model's 2071–2100 change before vs after mapping.
  - Temperature change: identical.
  - VPD and wind change: within ~1 percentage point.
  - **Rain:** the mapped relative change is 1–7 percentage points wetter, because QDM preserves the change at each quantile, not in the mean [Likely]. This is a known caveat for Milestone 5.

## Subregions (`subregions.py`, `data/published/<region>/cells.csv`)
- **Assignment:** each 0.25° cell gets its region membership (≥ 50% inside), EPA Level III ecoregion, GACC, and LANDFIRE fire-regime shares. Each is decided by majority over 625 samples about 1 km apart.
- **Grouping:** ecoregions are grouped by the LANDFIRE Fire Regime Group *subclass* covering most of their burnable area (LF2016; I–V = frequent/low-severity … rare fire; A/B/C = shorter/longer return interval). Groups under 15 cells merge into their nearest relative.
- **Why subclasses:** at the coarser class level, 82% of Southeast cells fall in one group (FRG I).
- **Limitation:** LANDFIRE describes the *pre-settlement* fire regime, not today's human ignitions or the Southeast's prescribed burning.
- **Leakage:** LANDFIRE comes from vegetation and fire-history modelling, not from FPA-FOD fire records, so using its shares as model inputs (Milestone 3, owner decision A) can't leak the labels. The *groups* are a reporting unit; the strain index will use fire-management units (owner decision D).

## Outputs
| File | Committed? |
|---|---|
| `data/processed/<region>/features_gridmet_v<N>.nc` (all features, 1991–2024, cells outside the region = NaN) | No (≈ 0.3 GB CA, 0.8 GB SE). Re-create with `scripts/features.py --steps gridmet` |
| `data/published/<region>/cells.csv` | Yes |
| `data/published/<region>/milestone2/*.csv` (audit, bias, trend, cleaning, extreme counts) | Yes |

Projected (future) features are **not** stored. QDM plus `compute_features` take a few minutes per model and scenario, so Milestone 5 computes them when needed. That saves ~20 GB of disk.
