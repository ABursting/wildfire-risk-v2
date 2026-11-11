# Validation and interpretation (Milestone 4)

How far the Milestone 3 fire-risk model can be trusted outside the places and years it learned from, what drives its predictions, and whether those drivers make physical sense. Code:
- `src/wildfire/milestone4.py`
- `src/wildfire/phenology.py` (green-up index)

Entry point: `scripts/milestone4.py --region <name>`, then `--compare`.

Results are in `data/published/<region>/milestone4/`:
- `milestone4_v1/`: the full run (models, spatial cross-validation, interpretation, fire size);
- `milestone4_v2/`: the interpretation step re-run with two extra rain inputs and a calendar check. Its shared numbers match v1 exactly.

The cross-region table is `data/published/milestone4_comparison_v1.csv`.

Confidence tags: **[Certain]** is read directly from these outputs; **[Likely]** is a strong inference; **[Guessing]** fills a gap.

## Problems first
1. **Weather after a fire starts does not explain California's rise in big fires** [Certain]. This tested owner decision H.
   - Adding the 3–7 days after discovery leaves the predicted share of starts reaching 5,000 acres at 11 % for 2020–24, against 18 % observed.
   - Ranking skill doesn't improve (test ROC 0.743 vs 0.748 without it).
   - At these starts, the weather of the following week barely changed between periods: 7-day maximum VPD went from 2.58 to 2.78 kPa (+8 %), and wind was flat.
   - The rise in fire size is therefore driven by something this data doesn't contain. Plausible candidates are fuel build-up, where fires start, and changes in suppression strategy [Guessing].
2. **The green-up index (GSI) does not fix the Southeast "season trap"** [Certain].
   - With dryness held fixed, +2 °C still *lowers* Southeast risk by about 25 % in the temperature-free model (×0.72 without GSI, ×0.75 with it).
   - GSI barely varies through the Southeast summer (median 0.85), so it can't tell green summer days from other days [Likely].
   - The pre-stated rule (below) still *recommends* GSI for the Southeast, but for a different reason: it narrows the gap between the two temperature versions.
3. **The physical safeguards cost real skill in California** [Certain].
   - A fully unconstrained model scores fire-season test ROC 0.820, against 0.797 for the primary model; log-likelihood skill is 0.045 vs 0.025.
   - It gets there with unphysical effects: a longer dry streak *lowers* risk (×0.54), and so does a windier month (×0.78).
   - So the gain comes from patterns that would mislead projections. This supports keeping the safeguards; it is not a reason to drop them.
   - In the Southeast the cost is nil (0.894 vs 0.893).
4. **Some of the model's skill comes from knowing the place** [Certain].
   - With whole 2° blocks hidden (about 200 km), California fire-season test ROC falls from 0.798 to 0.744. That equals a forecast that knows each cell's own history.
   - The drop varies by area, from 0.02 to 0.10 across folds.
   - In the Southeast the fall is smaller (0.893 → 0.853), and the model still beats the place-aware forecast (0.797).
5. **"More rain this year → more risk" was mostly a calendar effect** [Certain for the correlation; Likely for the reading]. The rain total since 1 October grows every day, so within a fire season it tracks the date (correlation 0.48 in CA, 0.86 in SE). Measured against the normal for that date, a wetter year so far *lowers* risk (see Interpretation).

## In plain English
- **Spatial cross-validation** hides whole blocks of the map from the model while it learns, then tests it there. If the model had only memorised places, it would collapse on hidden blocks.
  - It doesn't collapse: in both regions it still beats the fire managers' index (ERC) and the region's seasonal cycle by a wide margin.
  - It loses some skill, more in California than in the Southeast.
- **Interpretation** asks which inputs the model relies on, and in which direction.
  - **Grouped importance:** related inputs are scrambled *together* (e.g. all VPD measures), because correlated inputs would otherwise split the credit randomly. The bigger the drop in accuracy, the more the model relies on that group.
  - **ALE (accumulated local effects)** shows how risk changes as one input rises. Unlike partial dependence, it only looks at combinations of inputs that actually occur.
  - **SHAP** splits each prediction into contributions from each input.
- **Green-up (GSI)** is a 0–1 index of how active (green) vegetation is. It is computed from minimum temperature, VPD and day length, so it can also be computed from climate-model output in Milestone 5.
- **Weather after discovery** tests whether fires grow big because of the hot, dry, windy days *after* they start.

## 1. Reproduction
The Milestone 3 primary model was refitted from scratch. Its test scores match Milestone 3 exactly [Certain]:

| | ROC, all days | ROC, fire season |
|---|---|---|
| California | 0.877 | 0.797 |
| Southeast | 0.908 | 0.893 |

The rebuilt feature file's audit table is byte-identical to the committed one.

## 2. Spatial-block cross-validation (audit 2, finding 2.8b)
- **Method (Roberts et al. 2017):**
  - cells are grouped into 2° × 2° blocks (1° as a sensitivity check);
  - whole blocks are dealt to 5 folds;
  - for each fold, the model trains on 1992–2014 in the *other* blocks, then predicts 2015–2024 in the held-out blocks.
- **Comparison:** every forecast is scored on exactly the same cell-days.
- **Benchmarks:**
  - **ERC percentile and the region's seasonal cycle:** neither knows anything about the place.
  - **Each cell's own climatology:** a reference that *has* seen the place.

**Test years 2020–2024, ROC-AUC (all days / fire season)** [Certain]:

| Forecast | California | Southeast |
|---|---|---|
| Ordinary model (temporal hold-out only) | 0.878 / 0.798 | 0.908 / 0.893 |
| **Spatial-block CV, 2° blocks** | **0.848 / 0.744** | **0.876 / 0.853** |
| Spatial-block CV, 1° blocks | 0.861 / 0.765 | 0.884 / 0.865 |
| Cell's own climatology (has seen the place) | 0.835 / 0.743 | 0.820 / 0.797 |
| Region's seasonal cycle (no place info) | 0.785 / 0.638 | 0.665 / 0.619 |
| ERC percentile (no place info) | 0.756 / 0.585 | 0.777 / 0.751 |

**Log-likelihood skill vs the region's seasonal cycle** (test, fire season; each forecast recalibrated on 2015–19):

| Forecast | California | Southeast |
|---|---|---|
| Ordinary model | 0.059 | 0.154 |
| Spatial CV, 2° | 0.032 | 0.091 |
| Spatial CV, 1° | 0.042 | 0.112 |
| Cell climatology | 0.035 | 0.072 |

**What it means:**
- **The model transfers to unseen places.** In a place it has never seen, it matches (CA) or clearly beats (SE) a forecast that knows that place's fire history.
- **But some of the ordinary model's edge is place knowledge.** About half of California's fire-season advantage over climatology disappears in unseen blocks.
- **Why this matters for Milestone 5:** projections score the same places the model trained on, so the relevant question is whether risk responds to *weather* correctly there, not whether the model transfers. The spatial result bounds how much of the skill is place memory rather than weather [Likely].
- **Per-fold drop (2°, fire season):** California 0.02–0.10, Southeast 0.01–0.05 (`spatial_cv_folds.csv`).

## 3. Green-up input (audit 2, finding 2.4)
**GSI** (Jolly, Nemani & Running 2005) is the product of three 0–1 ramps, averaged over the trailing 21 days:
- **minimum temperature:** 0 at or below −2 °C, 1 at or above 5 °C;
- **VPD:** 1 at or below 0.9 kPa, 0 at or above 4.1 kPa;
- **day length:** 0 at or below 10 h, 1 at or above 11 h.

It needs gridMET daily minimum temperature (`tmmn`), downloaded this milestone: 4.77 GB transferred, cropped files kept, pushed to Hugging Face.

**Audit of the new inputs** (1992–2024, in-region cells) [Certain]:

| Variable | Shape (days × cells) | NaN % | Min | Median | Max | Units |
|---|---|---|---|---|---|---|
| CA `tmin` | 12,054 × 671 | 0 | −28.8 | 7.6 | 37.2 | °C |
| CA `gsi` | 12,054 × 671 | 0 | 0 | 0.49 | 1 | 0–1 |
| SE `tmin` | 12,054 × 2,002 | 0.05 | −28.0 | 12.6 | 31.7 | °C |
| SE `gsi` | 12,054 × 2,002 | 0.05 | 0 | 0.85 | 1 | 0–1 |

**Pre-stated rule** (`config/default.yaml`, `validation`; written before running, validation years 2015–2019 only). GSI is recommended for the primary model if both hold:
1. fire-season log-likelihood skill drops by no more than 0.002;
2. the gap between the temperature-free and temperature-constrained warming responses narrows.

**Results** [Certain]:

| | California | Southeast |
|---|---|---|
| Validation fire-season log skill, main → with GSI | 0.0252 → 0.0246 | 0.1101 → 0.1118 |
| Warming gap (+2 °C, VPD ×1.13), main → with GSI | 0.11 → 0.13 | 0.27 → 0.18 |
| **Rule says** | **don't add** | **add** |

*Note (results audit of Milestones 4–5a, finding 4.6, 2026-11-10):* condition 2 rewards narrowing the range between the two temperature versions, not getting closer to the truth. A narrower range is easier to report, but it isn't evidence that GSI makes the model more accurate. Condition 1 is the only accuracy test, and it was a "no worse than" test.

**Warming responses** (fire-season risk ratio on 2015–19 days, raw scores; owner decision G) [Certain]:

| Model | CA: +2 °C, VPD ×1.13 | CA: +2 °C only | SE: +2 °C, VPD ×1.13 | SE: +2 °C only |
|---|---|---|---|---|
| Main, temperature free | ×1.21 | ×0.97 | ×1.05 | ×0.72 |
| Main, temperature constrained | ×1.33 | ×1.11 | ×1.31 | ×1.05 |
| With GSI, temperature free | ×1.23 | ×1.02 | ×1.05 | ×0.75 |
| With GSI, temperature constrained | ×1.36 | ×1.17 | ×1.23 | ×0.98 |
| Fully unconstrained (cross-check) | ×1.20 | ×1.14 | ×1.03 | ×0.76 |

**What it means:**
- **The Southeast range narrows from the top:** the constrained version falls, while the free version doesn't rise. GSI doesn't change what the free model believes about heat.
- **GSI pushes the "wrong" way:** greener vegetation slightly *raises* risk in the model (ALE ratio 5th → 95th percentile: CA ×1.43, SE ×1.15), whereas the expected direction is lower.
  - In both regions GSI is low mainly in winter (cold, short days), when fires are fewer, so the index mostly marks the dormant season [Likely].
  - It doesn't capture the Southeast's green-summer lull, which happens at GSI ≈ 1.
- **A better green-up measure** would come from satellite greenness (NDVI) or live fuel moisture. Neither can be projected from climate-model output, which is why GSI was chosen. A Southeast-specific phenology index is an option [Guessing].
- **Note:** the "temperature constrained" California response is ×1.33 here, against ×1.37 in Milestone 3. That earlier value came from a run with calendar-month normals (before the audit-2 fix).

## 4. Interpretation
All on out-of-sample years (2015–2024): every fire day plus 2 % of other days, weighted back up. Raw scores.

### Grouped permutation importance
Rise in log loss (%) when a group is scrambled, fire season, primary model [Certain]:

| Group | California | Southeast |
|---|---|---|
| **All weather together** | **25.1** | **32.6** |
| **All place inputs together** | **9.9** | **17.3** |
| Air dryness (VPD, 5 inputs) | 10.3 | 13.8 |
| Wind | 4.7 | 1.5 |
| Vegetation (LANDFIRE) | 4.5 | 9.5 |
| Seasonal rain (fuel growth) | 3.8 | 4.3 |
| Temperature | 2.6 | 11.6 |
| Place climate normals | 2.3 | 10.2 |
| Recent rain and dry streak | 0.8 | 9.9 |

- **Both regions:** weather matters more than place, and air dryness (VPD) is the single most important group.
- **California:** wind ranks second, consistent with Santa Ana / Diablo events [Likely].
- **Southeast:** temperature and recent rain matter far more. Temperature's importance comes with a *negative* effect (below), so it mostly marks the season.

SHAP shares (`shap.csv`) put the same groups on top: VPD first in both regions; then temperature in CA, and recent rain and dry streak in the SE.

### Effect directions (ALE, fire season)
Risk ratio as an input moves from its 5th to its 95th percentile, others as observed [Certain]:

| Input | Expected | CA primary | SE primary | CA unconstrained | SE unconstrained |
|---|---|---|---|---|---|
| VPD (daily) | up | ×7.1 | ×4.3 | ×9.3 | ×4.9 |
| VPD, 30-day mean | up | ×1.6 | ×1.3 | ×0.99 | ×1.0 |
| Wind (daily) | up | ×3.0 | ×2.6 | ×3.1 | ×2.6 |
| Dry streak | up | ×1.06 | ×2.7 | **×0.54** | ×2.7 |
| 30-day wind p95 | up | ×1.07 | ×1.1 | **×0.78** | ×1.1 |
| Rain, last 30 days | down | ×0.68 | ×0.44 | ×0.69 | ×0.41 |
| Max temperature (daily) | ambiguous | ×1.05 | **×0.37** | ×1.11 | ×0.34 |
| Max temperature, 30-day mean | ambiguous | ×0.46 | ×0.69 | ×0.68 | ×0.49 |

- **Constrained inputs:** in the primary model the "up" and "down" directions are *forced* for VPD, wind, dry streak and short-term rain, so their check only confirms the constraint works.
- **The informative test is the unconstrained model:**
  - daily VPD, daily wind and recent rain come out physical on their own in both regions;
  - California's dry streak and 30-day wind come out backwards. Long dry streaks there are deserts and late summer [Likely], which is the "desert trap" again.
- **Temperature:** in the Southeast, hotter days at the same dryness mean *lower* risk in every model that is free to say so. That is the season trap (summer is hot and green).

### Rain pathway by subregion (owner request in PLAN; `milestone4_v2/ale_by_subregion.csv`)
- **Correlated inputs:** the two water-year rain totals are near-duplicates in California summer (Spearman 0.996, audit 2). The total since 1 October also tracks the date (Spearman with day of water year: 0.48 CA, 0.86 SE).
- **Cleaner test:** the inputs measured *against that date's normal* (`_anom`):

| Subregion (LANDFIRE fire regime) | Fire days | Last wet season, vs normal | This water year so far, vs normal |
|---|---|---|---|
| CA I-B frequent fire, low/mixed severity | 826 | ×2.2 | ×0.58 |
| CA I-C frequent fire | 34 | ×1.6 | ×0.57 |
| CA IV-A stand-replacing, 35–200 yr | 183 | ×1.7 | ×0.71 |
| CA IV-B stand-replacing, 35–200 yr | 126 | ×1.7 | ×0.67 |
| CA V-A rare fire (deserts) | 55 | ×1.4 | ×1.04 |
| SE I-A frequent fire | 1,985 | ×1.4 | ×0.58 |
| SE I-B frequent fire | 424 | ×1.1 | ×0.61 |
| SE II-A frequent, stand-replacing | 137 | ×1.4 | ×0.70 |
| SE III-A 35–200 yr | 266 | ×1.2 | ×0.69 |

- **Two opposite rain effects show up everywhere** [Certain for the numbers; Likely for the mechanism]:
  - **a wetter last winter raises risk:** more grass and fine fuel;
  - **a wetter year so far lowers it:** wetter fuels now.
- **California:** the fuel-growth effect is strongest in its frequent-fire subregion. The desert subregion shows no moisture effect, perhaps because there is too little fuel for wetness to matter [Guessing].
- **For Milestone 5:** projected changes in rain timing act through both channels. They partly cancel, so the sign isn't obvious in advance. QDM makes projected rain 1–7 points wetter (Milestone 2), which feeds both [Likely].

## 5. Fire size with weather after discovery (owner decision H)
- **Inputs added**, for each ≥ 100-acre start on day t:
  - maximum VPD, wind and temperature over days t+1…t+3 and t+1…t+7;
  - mean VPD over t+1…t+7;
  - rain over t+1…t+7;
  - the dry streak on day t+7.
- **Constraints:** drier and windier days after a start never lower the chance of growth; rain afterwards never raises it.

**California, mean predicted share of starts reaching ≥ 5,000 acres** [Certain]:

| Inputs (gradient boosting) | 1992–2014 | 2015–19 | 2020–24 | Test ROC |
|---|---|---|---|---|
| **Observed** | **8.9 %** | **14.9 %** | **17.9 %** | |
| Discovery day (Milestone 3) | 8.8 % | 9.5 % | 10.9 % | 0.748 |
| Discovery day + days after | 8.8 % | 9.4 % | 11.2 % | 0.743 |
| Days after only | 8.9 % | 9.0 % | 10.2 % | 0.629 |
| Place only | 8.7 % | 9.4 % | 9.8 % | 0.656 |

- **The answer to decision H is no** [Certain]:
  - the days after discovery add no ranking skill;
  - they barely move the predicted share;
  - actual exceeded predicted in all 10 held-out years (closest: 2019, 8.9 % vs 8.4 %).
- **Why:** post-discovery weather at California starts changed little across the periods (7-day max VPD 2.58 → 2.55 → 2.78 kPa; wind 4.49 → 4.45 → 4.45 m/s). The weather that fires met after starting didn't get much worse; the fires got bigger anyway.
- **What could explain it** [Guessing]:
  - fuel accumulation and tree mortality (e.g. the 2012–16 drought die-off);
  - more managed or confined-suppression fires being allowed to grow;
  - weather extremes at finer scales than a 25 km daily mean (e.g. hourly downslope winds).
- **Southeast:** too few big fires to judge (57 validation, 27 test). The observed share went 1.6 % → 2.9 % → 1.3 %, with no trend to explain.

## 6. California vs Southeast (`milestone4_comparison_v1.csv`)
| | California | Southeast |
|---|---|---|
| Top driver group | Air dryness, then wind | Air dryness, then temperature (as a season marker) |
| Weather vs place importance (fire season) | 25 vs 10 | 33 vs 17 |
| Log-likelihood skill vs climatology (test, fire season) | +2.5 % | +8.8 % |
| Yearly fire-season fire days, predicted vs observed, 2015–24: correlation | 0.54 | 0.97 |
| Observed year-to-year swing ÷ predicted | 3.0× | 1.6× |
| Fire-season ROC in unseen 2° blocks | 0.744 | 0.853 |

**How strongly does climate explain fire in each region?**
- **The Southeast:** more strongly, day to day and year to year. Its weather-driven model tracks yearly totals closely (r = 0.97) and transfers well to unseen places.
- **California:** less strongly. Weather ranks fire days well but tracks yearly totals loosely (r = 0.54), and observed swings are three times the predicted ones. Human ignitions, fuels and suppression are larger there [Likely].
- **A caveat on the yearly correlations:** audit 2 reported 0.63 (CA) and 0.83 (SE) using its own method. Ours come from `per_year.csv` (calibrated, fire-season months) and match Milestone 3's committed table.
- **The paradox:** California's best-documented climate signal is in fire *size* (burned area). This model cannot yet reproduce it from weather (section 5).

## What this changes for Milestone 5
*Owner decisions (2026-11-05): K = add GSI to the Southeast primary model only; L = option (a), project starts only, with burned area as a stretch goal.*

1. **Owner decision needed (K):** add GSI to the Southeast primary model?
   - The rule says yes: it narrows the temperature range from ×1.05–1.31 to ×1.05–1.23.
   - But GSI doesn't fix the season trap, and its effect direction is unexpected.
   - If adopted, Milestone 5 must also bias-adjust climate-model minimum temperature (QDM currently covers tmax, rain, VPD and wind only).
2. **Owner decision needed (L):** what to do about fire size, now that weather after discovery doesn't explain it? Options:
   - (a) report the size trend as "not explained by weather" and project only start risk;
   - (b) model burned area directly (Juang et al. 2022);
   - (c) add non-weather drivers (time trend, fuel or mortality data), which would not be pure climate attribution.
3. **Keep the monotonic safeguards.** The unconstrained model scores higher in California, but only by learning unphysical directions.
4. **Interpret projected rain changes through both rain channels** (last wet season and this year so far): they push in opposite directions.
