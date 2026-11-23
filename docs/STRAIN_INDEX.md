# Simultaneous-fire strain index: Milestone 5b preparation

*Prep on branch `milestone-5b-prep`, 2026-11-06; **results in section 8** (Milestone 5b proper, 2026-11-11). Code: `src/wildfire/strain.py`, `scripts/strain_prep.py`, `tests/test_strain.py`. Outputs: `data/published/national/strain_prep_v1/`, `data/published/<region>/strain_prep_v2/` (v1 = before date recovery), `figures/strain_prep_containment_v2.png`.*

**Headline (2026-11-11, section 8):** the Southeast index is validated against same-region fires (strong); California's is not validated. Projected high-strain days rise in both regions, much more in California.

**What the prep session did NOT do:** compute the index on any projected or hindcast risk. Milestone 5a's daily risk files don't exist yet, and the owner hasn't chosen between QDM and MBCn. No 5a file was read or changed. The validation design in section 6 was written before any risk series was seen.

**The index's limit, stated wherever it appears:** it measures **fire-weather overlap**, not actual fires or firefighting resources.

## Problems first
1. **Missing containment dates are not random, and they hit the most important years hardest.** [Certain, from the data]
   - 28 % of California's fires ≥ 1,000 acres and 35 % of the Southeast's have no containment date.
   - California 2020 is 55 % missing, 2017 is 44 %. Southeast 1998–2002 is 67–78 % missing.
   - Records with no listed owner are 61 % (CA) and 75 % (SE) missing.
   - **Consequence:** dropping these fires undercounts fire-days by about a quarter overall. In California 2017 and 2020 it undercounts them by about **half** (2017: 1,248 vs 2,399 filled; 2020: 2,392 vs 4,157).
2. **Two-thirds of the gaps still need filling.** Real dates were recovered from incident reports for 38 % (CA) and 34 % (SE) of undated fires (section 2b). Nothing exists for 1992–1998 or, yet, for 2021–2024. For the rest, the statistical fill is unbiased when gaps depend on things we can see, but if fires lack dates *because* they burned unusually long, no test on this data can detect it. [Certain that this is untestable here]
3. **Single years are uncertain even after filling.** [Certain, masking test] The overall totals are right to within ~2 %, but individual years can be off by 37 % (CA) to 115 % (SE, few-fire years). Validation must use the low/high scenarios, not just the central fill.
4. **The Southeast will barely validate against the national Preparedness Level.** [Likely] Even *actual* Southeast large-fire activity hardly tracks it (rank correlation 0.09–0.19 across years, against 0.55–0.58 for California). The national PL is driven by the West. The regional fire-count test (6.2) is the meaningful one for the Southeast.
5. **The first index design was flawed, and the owner caught it.** Counting each area's own top-5 % days equally made a desert's worst day count as much as a forest's. The index is now weighted by how much fire each area's extreme days bring (owner decision N, section 5).
6. **The 5a file format comes from the 5b brief, not from 5a.** `docs/NEXT_SESSION.md` on `main` doesn't document it. The reader enforces that layout and fails loudly if 5a's files differ. [Certain that it's unverified against real 5a output]
7. **The Southern Area's daily data are reported mostly by states.** In the Southeast, missing dates fall from 63 % (1992–2002) to 11 % (2003–2013) [Certain], which looks like a reporting change. Treat Southeast trends in simultaneous fires before 2003 with care.

## In plain English
The strain index asks: *on how many firefighting areas is the fire weather extreme on the same day?* When many areas are extreme at once, they compete for the same crews and aircraft. To trust the index, we need real records of strain to compare it with. This session prepared those records and the index code:

1. **National Preparedness Level (PL):** the national fire managers' own daily 1–5 rating of how stretched resources are. We now have a complete, checked daily series for 1992–2024.
2. **Fire durations:** many large fires lack a containment date, so we can't tell how long they were active. We filled the gaps by borrowing real durations from similar fires, many times over, to show the uncertainty.
3. **Observed simultaneous large fires:** for every day 1992–2024, how many fires ≥ 1,000 acres were burning at once, per region, per GACC and per Predictive Service Area.
4. **Firefighting units:** every grid cell now belongs to a Predictive Service Area (PSA), the smaller units inside GACCs that fire managers forecast for.
5. **Index code:** finished and tested on made-up data, ready to run once 5a's daily risk files exist. It reports the share of the region's fire threat that is under extreme conditions each day.
6. **Validation plan:** written now, before any projected risk is seen, so it can't be bent to fit the results.

---

## 1. National Preparedness Level, 1992–2024
**What was done.** Milestone 1 built a daily national PL file. Its sources are NIFC's spreadsheet for 1990–2022 and NICC annual-report change dates for 2023–2024; the spreadsheet is incomplete for 2023. This session audited that file instead of rebuilding it, in three ways.

| Check | Result | Confidence |
|---|---|---|
| Coverage | **12,054 of 12,054 days** 1992–2024 have a PL; **no gaps**; all values 1–5 | [Certain] |
| Against the NICC 2024 report's own "days at each level per year" table (1990–2024) | 1992–2014 and 2024: **exact match**. 2015–2023: differences of **≤ 4 days** at any level and **≤ 2 days at PL 4–5** per year | [Certain] |
| Does rebuilding from change dates reproduce the spreadsheet? (overlap years) | 2021: 99.2 % of days agree; 2022: 99.5 %; 2023 (the 145 days the spreadsheet has): 100 %. Every disagreement is a **1-day shift** at a change date | [Certain] |
| 2024 rebuild | 14 changes parsed; 59 days at PL 5, 96 at PL 4–5, both matching the report | [Certain] |

- **A typo in the report:** its 2023 row adds up to 364 days, not 365, and its PL 1 + PL 2 doesn't equal its own "PL 1&2" column. The code flags such rows rather than silently dropping them.
- **Why 1-day shifts don't matter:** the validation in section 6 uses days at PL ≥ 4 per year and day-by-day comparisons with a 7-day window, so a one-day offset at a change date has almost no effect. [Likely]
- **Files:**
  - `data/published/national/strain_prep_v1/pl_daily.csv`: the daily series.
  - `pl_coverage.csv`: per year, days, gaps and days at each level.
  - `pl_report_table.csv` and `pl_report_check.csv`: the report's table and our differences from it.
  - `audit.txt`.

Years with zero PL ≥ 4 days: 1993, 1995, 1997, 2004, 2009, 2010, 2019. Most: 2021 (99), 2024 (96), 2002 (88).

## 2. Missing containment dates (audit finding 1.7e)
### Where the gaps are (`containment_gaps.csv`)
| | California | Southeast |
|---|---|---|
| Fires ≥ 1,000 acres, 1992–2024 | 1,701 | 1,492 |
| Without a containment date | **474 (27.9 %)** | **520 (34.9 %)** |
| By size: 1–5k / 5–10k / 10–50k / 50k+ acres | 32 / 23 / 19 / 19 % | 36 / 30 / 30 / 15 % |
| By era: 1992–2002 / 2003–13 / 2014–24 | 27 / 22 / **35 %** | **63** / 11 / 27 % |
| Owner "missing / not specified" | **61 %** (of 413) | **75 %** (of 406) |
| Owner USFS / BLM | 15 % / 2 % | 11 % (USFS) |
| Cause unknown | 64 % | 48 % |
| No MTBS perimeter ID | 59 % | 44 % |
| Worst years | 2020 (55 %), 1998 (50 %), 2017 (44 %), 2022 (43 %) | 1998 (78 %), 2001 (76 %), 2000 (70 %), 2002 (67 %) |
| By GACC | ONCC 28 %, OSCC 29 % | SACC 35 %, EACC 6 % (17 fires) |

**In plain English:** gaps cluster in records with poor metadata (no owner, unknown cause), which are mostly non-federal reports. Federal land managers (BLM, USFS) almost always record containment. So the gaps are not random, but they follow things we *can* see. That makes filling them from similar fires reasonable.

### What predicts how long a fire lasts (fires with dates; `known_durations_by_size_era.csv`)
- **Size:** bigger fires last longer (CA median 4 days for 1–5k acres, 44 days for 50k+; rank correlation 0.41 CA, 0.33 SE).
- **Era:** CA durations rose sharply (median 4 days in 1992–2002 → 18 days in 2014–2024).
- **Cause:** CA lightning fires last much longer (median 24.5 days vs 5 for human-caused).
- **Owner:** fires with no listed owner are shorter (CA median 3 vs 9 days).
- **Season:** CA fire-season starts last longer (9 vs 3 days).

So "similar fire" must mean similar on all of these, not just size. [Certain that these differences exist; Likely that they're enough]

### The fill: predictive mean matching (`strain.impute_durations`)
**How it works:**
1. **Model:** among fires with dates, fit a simple model of log(1 + duration) from size, year, fire-season start, lightning cause, unknown cause and unknown owner.
2. **Match:** for each fire without a date, find the 10 dated fires whose *predicted* duration is closest to its own.
3. **Copy:** take the *actual* duration of one of those 10, chosen at random.
4. **Repeat 50 times:** each time, refit the model on a resample of the dated fires, so model uncertainty shows up as spread.

Copying real durations keeps the data's long tail; the model only decides who counts as similar. This is a standard multiple-imputation method (van Buuren 2018, *Flexible Imputation of Missing Data*, 2nd ed., §3.4; Little 1988). [Certain it's standard; Likely it suits this data]

**Four ways of handling a missing date**, all carried into the outputs:

| Scenario | Missing fire is active for… | Role |
|---|---|---|
| `drop` | not counted | What a naive count does |
| `low` | its discovery day only | Floor |
| `central` | the 50 imputed durations (mean, plus 5th–95th percentile of daily counts) | **Recommended** |
| `high` | the 90th percentile of its own imputed durations | Plausible upper scenario (every missing fire long at once), not a hard maximum |

### Does the fill work? Masking test (`masking_test_summary.csv`)
**How the test works:** take fires that *do* have dates, hide them at the region's real missing rate, fill them, and compare with the truth. This is repeated 20 times, two ways:
- **random:** any fire equally likely to be hidden;
- **like_real:** fires hidden with the probability that fires like them are really missing (from a model of the real gaps).

| Scenario | CA: fire-days vs truth | CA: daily correlation | SE: fire-days vs truth | SE: daily correlation |
|---|---|---|---|---|
| drop | 0.72–0.73 | 0.98 | 0.65–0.72 | 0.94–0.96 |
| low | 0.73–0.74 | 0.98 | 0.69–0.75 | 0.94–0.96 |
| **central** | **1.00** | **0.99** | **0.99–1.02** | **0.97** |
| high | 1.29–1.31 | 0.98 | 1.42–1.43 | 0.93–0.94 |

- Truth lies between `low` and `high` on **97.5–98 %** of days.
- Ranking years by fire-days: central 0.97–0.99 rank correlation with truth.
- **Worst single year:** off by 37–39 % (CA) and 59–115 % (SE). Treat individual years with care.
- **Caveat:** the "like_real" hiding uses the same covariates as the fill, so it is a *favourable* test. It shows the fill handles gaps that depend on what we can see, not gaps that depend on the unknown duration itself (problem 2).

### Sensitivity: does the choice change conclusions? (`containment_sensitivity.csv`)
| | CA drop | CA central | CA high | SE drop | SE central | SE high |
|---|---|---|---|---|---|---|
| Total fire-days, relative to central | 0.76 | 1 | 1.28 | 0.74 | 1 | 1.34 |
| Rank correlation of years with central | 0.99 | 1 | 0.99 | 0.86 | 1 | 0.94 |
| Rank correlation of yearly fire-days with yearly PL ≥ 4 days | 0.55 | 0.58 | 0.58 | 0.09 | 0.16 | 0.19 |
| Top 5 years | 2008, 2020, 2015, 2021, 2006 | 2008, 2020, **2017**, 2015, 2021 | same as central | 2011, 2007, 2017, 2023, 2008 | 2011, 2007, **2001**, 2017, 2023 | 2011, 2001, 2000, 2007, 1998 |

**Reading this:**
- **California:** the choice changes the *level* (±25 %) and moves 2017 into the top five, but barely changes the year-to-year pattern.
- **Southeast:** the choice also reorders the early years (1998–2002), where most dates are missing.

### Owner decision M (2026-11-06): option B, done (section 2b)
Real containment dates are now recovered from other fire records first, and only the remainder is filled with the method above.

### Options that were considered
| Option | What | Pros | Cons |
|---|---|---|---|
| **A (recommended)** | Use `central` as the primary series; report every validation statistic also under `low` and `high`, and call a result robust only if it holds in all three | Unbiased in the masking test; uncertainty is explicit; no new data | Can't detect gaps caused by long durations themselves |
| B | A, plus first recover real dates by linking to ICS-209-PLUS (St. Denis et al. 2023; incident reports 1999–2020) and NIFC's WFIGS incident records (2020 on) | Real dates for many of the worst years (2017, 2020) [Guessing at the recovery rate] | More downloads (< 1 GB [Guessing]); fuzzy name/date/location matching; new failure modes. Needs a check of these sources first |
| C | Drop fires without dates | Simple | Undercounts by ~25 % overall and ~50 % in CA 2017 and 2020; biased toward federal fires |

## 2b. Recovering real containment dates from other records (decision M = B)
*Code: `src/wildfire/containment.py`; tests: `tests/test_containment.py`. Outputs: `data/published/<region>/strain_prep_v2/containment_*.csv`. Raw linked records: `data/raw/<region>/fire_links/` (on Hugging Face).*

### In plain English
Before guessing a fire's end date from similar fires, we looked for the real date in two other official records:
- **ICS-209-PLUS:** daily status reports that incident teams file on large fires. These were published by St. Denis et al. (2023) for 1999–2020. Each report says what percent of the fire is contained, so the first report at 100 % is a containment date.
- **NIFC's WFIGS incident records:** the national incident database, 2014 onward.

Both are linked to our fire records by **ID numbers that FPA-FOD itself publishes**: `ICS_209_PLUS_INCIDENT_JOIN_ID`, and the national fire ID inside InFORM records' `FPA_ID`. No matching on names or places was needed. [Certain]

### What each record could give
| | California | Southeast |
|---|---|---|
| Undated fires ≥ 1,000 acres | 474 | 520 |
| …with a published link to an incident report | 291 (61 %) | 266 (51 %) |
| …whose report reaches 100 % contained | 180 | 174 |
| …with a WFIGS containment date | 1 | 4 |
| **Undated fires now backed by a real record** | **181 (38 %)** | **178 (34 %)** |
| Key years (share of that year's undated fires backed by a record) | 2008: 83 %, 2017: 50 %, 2020: 60 % | 2000: 33 %, 2001: 66 % |
| Not recoverable | 1992–1998 (no incident reports before 1999); 2021–2024 (reports not yet published; WFIGS has no date either) | same |

### How good are the other records' dates? (fires that have a date in both; `containment_source_agreement.csv`)
| Record | Fires | Same day | Within 1 day | Within 7 days | Total fire-days vs FPA-FOD |
|---|---|---|---|---|---|
| **WFIGS containment**, CA / SE | 107 / 69 | 99 % / 100 % | 100 % / 100 % | 100 % / 100 % | 1.00 / 1.00 |
| **ICS-209 first 100 % report**, CA / SE | 660 / 598 | 29 % / 32 % | 48 % / 52 % | 73 % / 83 % | **0.72** / 0.96 |

- **WFIGS is the same source FPA-FOD copied from**, not an independent record. That's why the dates match and why it fills almost nothing: fires undated in one are undated in the other. Its later "control" and "fire out" dates run a median 7–44 days after containment, so they are not used. [Certain]
- **ICS-209 reports usually agree, but not for long federal fires.** For long, often lightning-caused Forest Service and Interior fires, the FPA-FOD date falls a median **24 days after** the last incident report. The two systems define "contained" differently for long, managed fires [Likely]. Used raw, report dates would undercount California fire-days by 28 %.

### The fix: use the report as evidence, not as the answer
The **report-anchored fill** adds "how long until the report said 100 %" to the matching model. It then copies the FPA-FOD duration from the most similar fires that have **both** dates. Every recovered date is therefore on FPA-FOD's definition of containment, so the series isn't a mix of two definitions.

**5-fold cross-validation** (`containment_fill_cross_validation.csv`): hide the FPA-FOD date of fires that have both dates, estimate it, compare.

| Method | CA: within 3 days | CA: median error | CA: fire-days ratio | SE: within 3 days | SE: median error | SE: fire-days ratio |
|---|---|---|---|---|---|---|
| Raw report date | 62 % | 2 days | **0.72** | 71 % | 1 day | 0.96 |
| Plain fill (before) | 35 % | 6 days | 1.16 | 55 % | 3 days | 0.96 |
| **Report-anchored fill (used)** | **51 %** | **3 days** | **1.00** | **67 %** | **2 days** | **0.96** |

The number of donor fires (3, 5 or 10) barely changed this; the existing setting of 10 was kept, not tuned.

### Order of evidence for each undated fire (`containment_sources.csv`, column `cont_source`)
1. `wfigs`: WFIGS containment date, used as is (CA 1, SE 4 fires).
2. `ics209_anchored`: report-anchored fill (CA 180, SE 174).
3. `imputed`: plain fill (CA 293, SE 342), including all of 1992–1998 and 2021–2024.

### What changed in the results (`containment_sensitivity.csv`, v2 vs v1)
| | California | Southeast |
|---|---|---|
| Total fire-days, central | 37,566 (was 37,461; +0.3 %) | 14,178 (was 13,563; +4.5 %) |
| 2017 / 2020 fire-days (CA) or 2001 (SE), central | 2,383 / 4,103 (were 2,399 / 4,157) | 876 (was 761) |
| High scenario, CA 2020 | 5,507 (was 5,981): narrower uncertainty | — |
| Year ranking vs before | rank correlation 0.998 | 0.986 |

**Reading this:**
- The earlier plain fill was right **on average**. The recovery mainly fixes **which days** each fire burned (per-fire error roughly halved), which matters for day-by-day comparisons.
- It also narrows the uncertainty band.
- The Southeast's 2001, one of the worst-documented years, rose by 15 %.

### Still open [Likely]
- **2021–2024:** dates could come from the ICS-209 reports for those years once a newer ICS-209-PLUS release is published. FPA-FOD already carries link IDs for them.
- **1992–1998:** stays fully statistical. No incident-report archive covers those years.
- **The "definition gap" in long federal fires is a finding in itself:** what counts as "contained" differs between systems by weeks for managed fires. That uncertainty is real, and the low/high scenarios carry it.

## 3. Observed simultaneous large fires, 1992–2024
For each day, this counts fires ≥ 1,000 acres active from discovery to containment (inclusive). A fire contained on its discovery day counts for one day. Each fire is assigned to the GACC and PSA polygon it lies in (points just off a coastline snap to the nearest polygon within 0.1°).

| | California | Southeast |
|---|---|---|
| Days | 12,054 (1992-01-01 to 2024-12-31), no NaN | same |
| Region peak active (central / drop / high) | 86 / 65 / 90 (23 June 2008, the lightning siege) | 23 / 22 / 27 (20 June 2011) |
| Fires per GACC | OSCC 1,010, ONCC 657, GBCC 26, SWCC 6, NWCC 2 | SACC 1,475, EACC 17 |
| Fires per PSA | 31 PSAs (26 with cells in the region; 5 border PSAs hold 17 fires) | 42 PSAs |
| Days with ≥ 5 large fires active (central) | 2020: 163, 2008: 158, 2017: 150, 2018: 149 | 2011: 151, 2007: 83, 2017: 68, 2001: 64 |

**Files** (in `data/published/<region>/strain_prep_v2/`, which uses the recovered dates; `strain_prep_v1/` is the earlier plain-fill version, kept unchanged):
- `simultaneous_fires_daily.csv`: region and per GACC. Columns: `drop`, `low`, `central`, `central_p05`, `central_p95`, `high`; units = fires active.
- `simultaneous_fires_daily_psa.csv.gz`: per PSA.
- `simultaneous_fires_annual.csv`: fire-days, peak, and days with ≥ 5 fires, per scenario.
- `containment_sources.csv`: each undated fire's source (`cont_source`) and its median and 10th–90th percentile duration.
- `audit.txt`: full audit.

Figure: `figures/strain_prep_containment_v2.png`. The left panels split each year's undated fires into "recovered from records" and "still filled".

**Limits** [Likely]:
- Containment isn't "out", and fires still use resources after containment.
- Complexes may be split or merged differently across agencies.
- The FPA-FOD files are **regional** subsets (CA by state, SE by bounding box), so GACC counts cover only the part of each GACC inside the region. Whole-GACC or national counts would need the national FPA-FOD again (0.23 GB, not kept).

## 4. Firefighting units: Predictive Service Areas (owner decision D)
**Source:** NIFC's authoritative `DMP_Predictive_Service_Area__PSA_Boundaries_Public` layer, the same publisher as the GACC layer. Only polygons touching each region's box were downloaded (27 MB transferred in total this session, including the PL reports). Snapshots are pushed to Hugging Face (`raw/<region>/boundaries/psa.gpkg`), with one new manifest row per region.

**Method:** identical to the Milestone 2 GACC assignment. The polygons are sampled at ~1 km, only points inside the region's states count, and each 0.25° cell takes the PSA covering most of them.

| | California | Southeast |
|---|---|---|
| In-region cells with a PSA | **671 / 671 (100 %)** | **2,002 / 2,002 (100 %)** |
| Number of PSAs | 26 | 44 |
| Cells per PSA (min / median / max) | 5 / 22.5 / 63 | 7 / 36.5 / 132 |
| PSA's GACC agrees with the cell's GACC | 100 % | 100 % |
| Cells where the chosen PSA covers < 50 % of the cell | 1.3 % | 0.45 % |

- **Files:** `cells_psa.csv` (lat, lon, in_region, gacc, psa, psa_name, psa_gacc, psa_share) and `psa_units.csv`. The committed `cells.csv` is untouched.
- **Caveat** [Likely]: PSAs differ a lot in size (5 to 132 cells). The index uses a *share* of each unit's cells (section 5), so big units don't look extreme more often, but small units (≤ 7 cells) are noisier.

## 5. The strain index (owner decision N; code ready; synthetic tests only)
**The design is the owner's (2026-11-06).** It replaces the agent's first proposal (a unit is extreme when ≥ 50 % of its cells are above their own 95th percentile, and every unit counts the same).

**What was wrong with the first proposal** (raised by the owner): "extreme for that place" isn't "dangerous". A desert's worst day brings far less fire than a forest's worst day, yet each counted as one. In California, the five desert PSAs hold 24 % of the grid cells (163 of 671) but 1.5 % of large-fire activity (574 of 37,122 fire-days, central fill). The Eastern Deserts PSA had ~3 fire-days in 33 years; Northwestern Mountains had ~9,500. [Certain]

**What the code does** (`strain.strain_index`, for one run: one climate model × scenario, or observed weather):
1. **Read** a daily risk file (`read_daily_risk`): `risk_logit`, int16, CF `scale_factor` 0.0005, fill −32768, dims (time, cell), per-cell `lat`/`lon`; risk = 1 / (1 + e^−logit), raw scores (decision G).
2. **Fire load per unit (PSA or GACC):** each day, the sum of the unit's cell risks, i.e. the expected number of large-fire starts there (`unit_expected_starts`).
3. **Extreme day per unit:** the load is strictly above the unit's own 95th percentile over the baseline years (1991–2020) of *that same run*. Each climate model is compared with itself, so its own bias cancels out.
4. **Weight per unit:** the unit's mean load on its own extreme baseline days, scaled so the weights sum to 1 (`unit_weights`). A forest's extreme day therefore counts far more than a desert's.
   - The weights come from the **model**, not from the fire record. Using the fire record would be circular, because the index is validated against those same fires.
   - They're computed per run, which keeps the bias protection. A shared scale error in the raw scores cancels, because only ratios between units matter.
5. **Headline index:** the daily **weighted share of the region's fire threat under extreme conditions**, from 0 to 1 (`weighted_index`).
6. **High-simultaneity day:** the index reaches the 95th percentile of the run's own baseline values, and never on a day with no extreme unit. The realised baseline share is reported, because the index takes few distinct values.
7. **Per year:** number of high days; first and last day; season span; **core season length** (10 %–90 % of the year's high days, so one stray day doesn't stretch it); longest run of consecutive high days. All lengths are float days.
8. **Also reported:**
   - **Plain count** of extreme units, with its own high days and season. It shows *how many places at once*, which the weighted index hides when a few units dominate. In California, three mountain PSAs (Northwestern Mtn, Southern Sierra, Central Sierra) hold about half of observed large-fire activity.
   - **Re-weighted index:** the index with weights re-estimated from each future period (`weight_periods`), in case the geography of fire shifts. Fixed baseline weights would miss, say, more fire in higher-elevation forest or in invasive-grass desert.

**Deserts:** kept, at no cost. The weights make their extreme days count for very little; dropping them would make "share of the region's threat" incomplete. No desert-specific analysis.

**Tests** (`tests/test_strain.py`, 22 tests, synthetic data):
- file round trip: int16, scale factor, fill → NaN;
- wrong layout rejected;
- unit load and strict "above" rule;
- weights equal the mean load on extreme days;
- the threshold is never zero;
- season span and core vs a stray day;
- end-to-end: a synthetic forest unit and desert unit are each extreme on ~5 % of baseline days, but the forest gets > 90 % of the weight. A forest heatwave drives the index above 0.9; a desert heatwave makes the desert extreme yet barely moves the index, while the plain count still sees it.

### Other settings (agent, within the plan)
| Choice | Setting | Alternatives | Why |
|---|---|---|---|
| When is a day "high simultaneity"? | Index ≥ the run's own baseline 95th percentile | A fixed share of the region's threat (e.g. ≥ 50 %) | Consistent with "extreme against each model's own baseline" |
| Season length | 10 %–90 % core span (plus full span and longest run reported) | First-to-last only | Robust to one stray day |
| Calendar | Calendar years | Fire years (e.g. Oct–Sep) | Both regions' seasons fall within a calendar year (CA Jun–Nov; SE Feb–Apr and Oct–Nov) |

**One consequence to know:** because thresholds are relative to each run's own baseline, the baseline share of high days is about 5 % in *every* run by construction. What differs between runs, and what the future change measures, is the departure from that 5 %. Baseline differences show up in the weights, in how spatially coherent extremes are, and in season timing and run lengths (test 6.3).

## 6. Validation design (written 2026-11-06, before any projected or hindcast risk was seen)
**Two kinds of risk series will exist:**
- **H, hindcast:** the primary model's raw daily scores on **observed weather (gridMET)**, 1992–2024. This is the only series whose days line up with real days, so it is the **only** one that can be compared day by day with PL and fires. *It still has to be produced (5b proper).* **Amended 2026-11-10 (design check, finding 3.1):** H uses the **same setup as the projections** (5a's inputs, both temperature versions; the Southeast with green-up), fitted on **1992–2014 only**, so 2015–2024 stay unseen. 5a already saves these fits (`models_1992_2014` in `models/<region>/milestone5a_v1.joblib`). A second hindcast, **H-all**, from the all-years refit that drives the projections, is used for test 6.3 only.
- **P, climate-model runs:** NEX-GDDP historical 1992–2014. Their days are simulated weather, not real days, so they can only be compared with H **as distributions**.

**Shared settings:**
- Index = the daily **weighted share of fire threat under extreme conditions** across **PSAs** (section 5), as a **trailing 7-day mean**, because PL and active fires build up over days. *(Amended 2026-11-06 from "count of extreme PSAs" after owner decision N, still before any risk series was seen.)* The plain count is tested the same way as a secondary.
  - Same-day and 14-day versions are reported as sensitivities, never used to declare success.
- Baseline for H = 1992–2020.
- Intervals = 90 % **year-block bootstrap** (resample whole years, 2,000 times), because days within a year aren't independent.
- California and the Southeast are judged separately.
- **Grading (owner decision O, 2026-11-08):** every statistic gets a pass/fail *and* a grade from its point estimate, using bands fixed now (`strain_index.validation.grading`; `strain.validation_verdict`).

  | Statistic | Weak | Moderate | Strong | "No skill" for the pass test |
  |---|---|---|---|---|
  | Spearman ρ (annual; daily anomalies) | < 0.2 | 0.2–0.4 | ≥ 0.4 | 0 |
  | AUC gain over the calendar-only benchmark | < 0.02 | 0.02–0.05 | ≥ 0.05 | 0 |
  | AUC on its own (area-level secondary test) | < 0.6 | 0.6–0.7 | ≥ 0.7 | 0.5 |

  - **"Validated" (the only word allowed in public results) = passes AND at least moderate.**
  - A pass graded weak is reported as "weakly related".
  - The bands are conventional rules of thumb, not derived from this data. They were fixed before any risk series existed and will not be moved.

### 6.1 Against the national Preparedness Level (H only; all years 1992–2024; PL was never used in training)
| | Statistic | Benchmark | Pass if |
|---|---|---|---|
| **Primary (annual)** | Spearman ρ between yearly high-simultaneity days and yearly days at PL ≥ 4 (n = 33) | — | ρ > 0 and its 90 % interval excludes 0 |
| **Primary (daily)** | ROC-AUC of the daily index for PL ≥ 4 days | Day-of-year climatology of PL ≥ 4 (share of *other* years at PL ≥ 4 on that date, 31-day smoothed) | AUC(index) − AUC(climatology) > 0, with the interval excluding 0 |
| Reference ceiling | Same annual ρ using *observed* regional fire-days | — | Not a test; it shows how well even real regional fires track national PL: **0.58 CA, 0.16 SE** (section 2) |

**Expected outcome, stated now:**
- **Southeast:** the national-PL test is expected to be weak (reference ceiling 0.16), so it is **secondary for the Southeast**. Failing it means "not testable", not "index wrong".
- **California:** the test is primary.

### 6.2 Against observed simultaneous large fires in the same region (H only)
- **Years:**
  - **Primary 2015–2024.** The risk model was never fitted on these years; 2015–2019 were used only for tuning.
  - **Secondary 1992–2014**, labelled **in-sample**, because the training labels include these same large fires as ≥ 100-acre starts.
- **Primary (daily):** Spearman ρ between the daily index and the daily count of active ≥ 1,000-acre fires (`central`), both expressed as anomalies from their own day-of-year climatology, on fire-season days (`region.fire_season_months`). **Pass if** ρ > 0 and its interval excludes 0.
- **Primary (annual):** Spearman ρ between yearly high-simultaneity days and yearly days with ≥ 5 large fires active (`many_fires`). Reported; with only 10 primary years it's indicative, not a pass/fail test.
- **Unit level (secondary):** for each PSA-day, the AUC of "PSA extreme in the trailing 7 days" for "≥ 1 large fire discovered in that PSA in the next 7 days".
- **Robustness:** every statistic is repeated with the `low` and `high` fills. A result counts as **robust** only if its sign and pass/fail hold in all three.

### 6.3 Climate-model realism (P vs H, 1992–2014, per model)
Same-years comparison of:
- **(a)** the unit weights (does the model put the fire threat in the same places as the hindcast?) and the index value needed for a high day;
- **(b)** the distribution of the daily count of extreme units (share of days with ≥ 25 % and ≥ 50 % of PSAs extreme);
- **(c)** the month-of-year distribution of high days;
- **(d)** mean core season length and longest run.

**Flag** a model if the 97.5 % interval of its *difference from H-all* (years resampled separately in each series) excludes zero, on (b) or (d) (`strain.realism_flag`). *Amended 2026-11-10 (finding 3.2): the original rule compared the model with H's interval only, ignoring the model's own noise, and would flag a perfect model on at least one statistic 54–76 % of the time. The 97.5 % level keeps that near 10 % across the four statistics.* **If more than half the models are flagged on a statistic,** that quantity is reported only as change against each model's own baseline, with a caveat that the climate models don't reproduce the observed pattern. Flagged models stay in the ensemble but are named wherever results appear. *Bias correction can't fix the spatial pattern of extremes (DATA_DECISIONS §8.1), so this test checks whether the projections' simultaneity can be believed at all.*

### 6.4 One overall verdict per region (amended 2026-11-10, finding 3.3)
About 20 statistics per region get graded, so one could pass by chance. Fixed now, before any results:
- **California is "validated"** only if **both** the daily PL test (6.1) **and** the daily active-fires test (6.2) are validated (pass and at least moderate) for the headline index (7-day mean), **under all three containment fills**.
- **The Southeast** is judged on the daily active-fires test alone (PL is secondary there, see 6.1), under all three fills.
- Every other statistic is reported but can't change the verdict (`strain.region_verdict`; config `overall_required`, `overall_fills`).

### 6.5 Other amendments from the design check (2026-11-10)
- **Missing days** (finding 3.6a): days with no risk at all (5a's files before 1 May 1992) are dropped, not counted as zero load.
- **Regional total next to the index** (finding 3.5): the region's daily total expected starts, and the share of high-index days that are also top-5 % total days, are reported with every result. The plain count of extreme units is presented as the "how many places at once" measure.
- **High days by month** (finding 3.6c): reported per run, because the Southeast season length could jump if an autumn season appears.
- **2021–2024** (finding 3.6b): these primary test years rely entirely on filled containment dates; say so with the 6.2 results.
- **Three weightings (owner decision P, 2026-11-10; finding 3.4, option c).** Each is validated and reported with its own verdict:
  - **starts** (decision N, unchanged): how many fire starts an area's extreme day brings, i.e. how many crews must be *sent out*;
  - **duration:** the same, times how many days large fires in that area have typically burned per start, i.e. how long crews stay *tied up*;
  - **acres:** the same, times the acres typically burned per start, i.e. the *scale* of the fires.
  - The duration and acres factors come from the 1992–2014 fire record only, with sparse areas pulled toward the regional average (`strain.unit_fire_scale`).
  - They are fixed at their past values, so future changes in all three still come only from projected changes in starts (decision L). Say so wherever these indexes appear.

### 6.6 What will not be done
- No change to the grade bands after results are seen.
- No choice of threshold, smoothing window, lag or years after seeing these statistics. Any change is reported as a deviation from this plan, with both results.
- No calibration of the index to PL.
- No GACC-level PL validation: no clean historical GACC PL archive exists (DATA_DECISIONS §8.2).

## 7. What remains for Milestone 5b proper (after 5a is merged and the owner picks QDM / MBCn)
1. **Confirm the format:** check 5a's daily risk file against `strain.read_daily_risk` (fix the reader, not the files, if they differ).
2. **Produce H and H-all:** gridMET hindcasts of raw daily risk, 1992–2024, from 5a's 1992–2014 fits (H, both temperature versions) and from the all-years refit (H-all), as amended in section 6.
3. **Run validation 6.1–6.3** exactly as written.
4. **Run the index for each model × scenario:** high-simultaneity day frequency and season length per period (baseline, mid-century, late century) and by global-warming level (decision E).
5. **Citations:** add McGinnis et al. 2023 [D7] and Podschwit & Cullen 2020 [D8] (already in `DATA_DECISIONS.md`), plus van Buuren 2018 and St. Denis et al. 2023 if option B is chosen, to `docs/LITERATURE_REVIEW.md` after checking them.

## 8. Results (Milestone 5b proper, 2026-11-11)
*Code: `src/wildfire/strain_run.py`, `scripts/strain_index.py`. Choices §6 left open were committed before running: `docs/analysis/m5b_rules.md`. Tables: `data/published/<region>/milestone5b/milestone5b_v1/`. Hindcast risk files: `data/processed/<region>/milestone5b_v1/` locally and on Hugging Face at `derived/<region>/milestone5b_v1/` (not committed).*

**The index measures fire-weather overlap, not actual fires or firefighting resources.**

### Problems first
1. **California's strain index is not validated** [Certain, by the pre-stated rule §6.4]. Both required tests fail, for both fire models and all three weightings:
   - **Daily national PL (6.1):** the calendar alone predicts PL ≥ 4 days better than the index does. AUC gain −0.05 to −0.08, interval below zero.
     - Overall AUC is 0.85 for the index vs 0.92 for the calendar.
     - Within July–September only, it's 0.59 vs 0.66.
     - The index peaks in July. National PL 4–5 peaks in August and reflects fire across the whole West, not only California [Likely].
   - **Daily active ≥ 1,000-acre fires (6.2), 2015–2024:** ρ = 0.06–0.19 across all fills and weightings, all graded weak; 22 of 24 intervals include zero (the 2 that don't are constrained-model, duration weighting).
   - **What does point the right way:** the annual link with PL (ρ 0.18–0.30, moderate for some variants) and the unit-level test (AUC 0.59–0.60, weak but above chance). None of these counts toward the verdict.
   - **Bug check:** I re-derived the AUCs, the index's seasonal cycle and the raw correlation by hand before accepting this (`AI_PROCESS.md`). No bug was found.
   - **Post-hoc exploration (2026-11-11, after the verdict; it can't change it):** California's index tracks *newly discovered* large fires better than *active* ones.
     - Against ≥ 1,000-acre fires discovered in the trailing 7 days, the fire-season anomaly ρ for 2015–2024 is 0.33 (temperature free), against 0.16 for active fires. In the Southeast the two are similar (0.52 vs 0.47).
     - California's large fires last longer (median 8 days vs 3), so active-fire counts carry weeks of past burning that today's weather can't explain [Likely].
     - This test was chosen after seeing results, so it is not evidence of validity. Any new test must be pre-stated and checked on data not yet seen (e.g. the 2025 season).
   - **Post-hoc look at California's biggest episodes (2026-11-15; illustration only):** the index did catch the *ignition bursts*.
     - The June 2008 lightning siege: daily index 0.73–0.86 on 19–23 June, when 85 large fires started on 20–23 June.
     - The August 2020 lightning complexes: 0.48–0.67 on 14–20 August.
     - But the number of fires burning then stayed high for weeks after the weather calmed (2008: about 80 burning on 30 June, index 0.10).
     - Across 1992–2024, the 7-day index is "high" on 28 % of the 200 days with the most fires burning, and in 44 % of the 200 weeks with the most new large fires.
     - So for California, the index measures *conditions for many new fires at once*, while strain is driven by *fires that keep burning* [Likely].
   - **Label (owner decision, 2026-11-15, option A):** California's results are shown as **"simultaneous extreme fire weather (not validated as resource strain)"**, on every table and chart that shows them. They show how often California's fire *weather* is extreme in many places at once; there is no evidence that this tracks real strain. A California test written down in advance and checked on unseen data (option C) may follow.
2. **The Southeast's index is validated, but only against fires in the same region** [Certain]. The daily active-fires test passes for 2015–2024 under all three containment fills, for both fire models and all weightings. It is graded strong in 19 of 24 cases and moderate in 5 (all with the low containment fill):
   - ρ = 0.38–0.47 (intervals 0.19–0.59);
   - in-sample 1992–2014: 0.40–0.46.
   - **Only for Feb–Apr and Oct–Nov** (audit finding 6.1, 2026-11-23). By design the test used the fire-season months. Run on May–September of 2015–2024, the same test gives ρ = 0.19–0.20 (90 % interval 0.06–0.35), graded weak, though large fires are just as common then. This check was made after the results were seen, so it doesn't change the verdict, but most of the projected increase in high days falls in May–September.

   The national PL test is strongly negative (AUC gain −0.54). That was expected and stated in advance: the national PL follows the West's August peak, while the Southeast peaks in spring. It is secondary by design.
3. **The rule for building the MBCn hybrid fired for the Southeast** (rule committed before running).
   - In the Southeast, MBCn's projected increase in high-strain days exceeds QDM's by more than 25 % in all four cases (+2 °C and late ssp585, both fire models):

     | | QDM | MBCn | Difference |
     |---|---|---|---|
     | +2 °C, free | +2.9 days/yr | +6.1 days/yr | +110 % |
     | +2 °C, constrained | +9.5 | +14.6 | +54 % |
     | Late ssp585, free | +19.8 | +28.5 | +44 % |
     | Late ssp585, constrained | +40.9 | +51.7 | +26 % |

     The +2 °C free case is a small number, so the relative difference is unstable.
   - In California the differences are 10–16 %, so no.
   - In the Southeast, MBCn also gets the season length of high-strain days wrong more often (realism flags in 4 of 12 runs vs 1 of 12 under QDM).
   - **Owner decision (2026-11-15, option B):** build the rain-preserving hybrid as the first step of Milestone 6, after a design check. Milestone 6 already downloads more climate models, so the Southeast files are fetched once. **Outcome (2026-11-19):** the hybrid passed every pre-stated check and is now the Southeast's main input; QDM and MBCn are sensitivity rows. Southeast strain results with the hybrid, on a 1993–2020 baseline, are in `ENSEMBLE.md`.
   - The download was staged within Milestone 6's own 20 GB budget (13 GB used).
4. **The width of the range rests on the dry-spell safeguards** (`PROJECTIONS.md` problem 1). The temperature-constrained model gives about 1.5–2× the temperature-free increase in high-strain days.
5. **Thresholds are relative to each run's own baseline.** Every run has about 18 high days per year in 1991–2020 by construction (5 % of days). Changes are departures from that.

### Climate-model realism (6.3; P = each climate model's 1992–2014 vs H-all) [Certain]
- **QDM:** 2 of 24 model × version comparisons are flagged, both on core season length (CA MRI-ESM2-0 constrained; SE MIROC6 constrained). No statistic has a majority flagged, so no caveat is triggered.
- **MBCn, Southeast:** 4 of 12 are flagged, all on season length (models' core season ~63–68 days vs ~87–103 in the hindcast).
- **Unit weights:** where the models put the region's fire threat matches the hindcast (rank correlation 0.99).
- **California MBCn** wasn't included in this test (config lists QDM only for California's realism loop) [Certain]. It's a small gap: California's QDM–MBCn differences are small.

### Projected change in high-strain days per year (starts weighting, QDM; median of runs, range) [Certain]
Baseline: about 18 days per year by construction.

| | California, free | California, constrained | Southeast, free | Southeast, constrained |
|---|---|---|---|---|
| Validation verdict | **not validated** (simultaneous extreme fire weather, not resource strain) | **not validated** (same) | **validated** | **validated** |
| +1.5 °C | +9 (2 to 18) | +16 (3 to 28) | +3 (0 to 11) | +7 (2 to 16) |
| **+2 °C** | **+17 (2 to 25)** | **+26 (4 to 44)** | **+3 (−6 to 9)** | **+10 (−4 to 18)** |
| +3 °C | +29 (11 to 43) | +47 (17 to 68) | +11 (−2 to 26) | +31 (11 to 47) |
| +4 °C (3 runs) | +36 | +51 | +12 | +35 |
| Mid-century ssp245 / ssp585 | +13 / +24 | +23 / +41 | +6 / +6 | +11 / +16 |
| Late century ssp245 / ssp585 | +16 / +33 | +29 / +59 | +8 / +20 | +15 / +41 |

- **California:** every run rises at every warming level. At +2 °C, high-strain days roughly double (×1.9–2.4); by late century under ssp585, they roughly triple to quadruple.
  - Longest run of high days: about 6 days today, +5 to +6 at +2 °C.
  - The core season lengthens by 11–16 days at +2 °C.
- **Southeast:** at +2 °C the change is small and not consistent (10–11 of 12 runs rise). Clear increases appear from +3 °C.
- **By month:**
  - California's high days stay in June–September and become 3–4× more frequent.
  - In the Southeast they spread from the March peak into May–June and September–November, and March itself barely changes. This matches the 5a season shift (`PROJECTIONS.md`).

  Late ssp585, QDM, constrained: May 1.4 → 11.6 days, June 1.5 → 9.0, March 5.9 → 6.9 (`high_days_by_month.csv`).
- **Other weightings and variants:**
  - The duration and acres weightings give similar changes: within about ±25 % of the starts weighting in California and 0–30 % lower in the Southeast.
  - The plain count of extreme units rises about as much as, or a little more than, the weighted index.
  - Weights re-estimated from 2071–2100 change results by under 3 days per year, so a shift in the geography of fire doesn't alter the conclusion.
- **Regional expected starts** rise ×1.22–1.35 (CA) and ×1.09–1.28 (SE) at +2 °C. High-strain days rise proportionally more, because simultaneity grows faster than the mean.

### Files
| File | What |
|---|---|
| `audit_hindcast.csv` | Shapes, time range, NaN % (3.9–4.0 %: before May 1992), min / median / max of the 4 hindcast risk files per region |
| `validation.csv`, `verdict.csv` | Every 6.1–6.2 statistic (1-, 7- and 14-day smoothing, three fills, three weightings plus the count) and the region verdicts |
| `realism.csv` | Test 6.3 per climate model, method and version |
| `yearly_runs.csv.gz`, `months_runs.csv.gz` | Per run and year: high days, season spans, longest run, regional expected starts; high days by month |
| `changes.csv`, `ensemble_summary.csv`, `high_days_by_month.csv` | Changes by window, ensemble medians and ranges, monthly pattern |
| `unit_scales.csv`, `unit_weights_runs.csv` | Decision P factors (1992–2014) and each run's unit weights |

## References added here
- Little, R. J. A. (1988). Missing-data adjustments in large surveys. *Journal of Business & Economic Statistics*, 6(3), 287–296. https://doi.org/10.1080/07350015.1988.10509663 *(origin of predictive mean matching; not re-checked this session)*
- van Buuren, S. (2018). *Flexible Imputation of Missing Data* (2nd ed.). CRC Press. https://stefvanbuuren.name/fimd/ (§3.4, predictive mean matching) *(not re-checked this session)*
- St. Denis, L. A., Short, K. C., McConnell, K., Cook, M. C., Mietkiewicz, N. P., Buckland, M., & Balch, J. K. (2023). All-hazards dataset mined from the US National Incident Management System 1999–2020. *Scientific Data*, 10, 112. https://doi.org/10.1038/s41597-023-01955-0 *(ICS-209-PLUS; for option B; not re-checked this session)*
