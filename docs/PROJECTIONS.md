# Projections of large-fire-start risk (Milestone 5a)

How daily fire-start risk was projected to 2100 for California and the Southeast, and what came out. Code:
- `src/wildfire/projections.py`: pipeline, checks, summaries
- `src/wildfire/mbcn.py`: multivariate bias correction (MBCn)
- `src/wildfire/residuals.py`: binned residuals by predictor
- `src/wildfire/plots5a.py`: figures

Entry point: `scripts/projections.py --region <name> --steps train project summarize`. Add `--methods mbcn` to add MBCn to an existing run, `--resume` to continue an interrupted one, and `--steps push` to upload.

Where things are:
- **Tables:** `data/published/<region>/milestone5a/milestone5a_v1/`
- **Figures:** `figures/<region>/milestone5a_v1_*.png`
- **Daily risk files:** Hugging Face, `derived/<region>/milestone5a_v1/`

Confidence tags: **[Certain]** = read directly from these outputs; **[Likely]** = strong inference; **[Guessing]** = filling a gap.

**Starts only (owner decision L).** Everything here is the chance that a fire which grows to ≥ 100 acres *starts* in a 25 km cell on a given day. Fire size is not projected: weather does not explain California's rise in the share of starts that become big fires (`docs/VALIDATION.md` §5). Burned area could rise faster or slower than these numbers.

## Problems and limits, most important first
Found by the agent's own checks and by the [results audit of Milestones 4–5a](audits/2026-11-10_milestones-4-5a/report.md) (findings 4.1–4.7). Follow-up checks used rules committed before they ran (`docs/analysis/m5a_followup_rules.md`). Their tables are `followup_*.csv` in each region's results folder.

1. **The top of each range rests on the dry-spell safeguards** (owner treated this as an escalation, 2026-11-11) [Certain for the numbers].
   - **What the safeguards are:** rules that force the fire model never to lower risk as a dry spell lengthens or as 30-day air dryness (VPD) rises.
   - **The test:** each fire model was refit with those three rules switched off, all else identical, and scored on the same projected weather.
   - **How much of the projected fire-season increase disappears** (QDM, median of runs):

     | | +2 °C | +3 °C | Late century, ssp585 |
     |---|---|---|---|
     | California, temperature free | 5 % | 23 % | 17 % |
     | California, temperature constrained | 28 % | 46 % | 43 % |
     | Southeast, temperature free | (increase ≈ 0) | 50 % | 14 % |
     | Southeast, temperature constrained | 86 % | 67 % | 56 % |
     | Southeast, constrained, *whole year* | 46 % | 32 % | 32 % |

   - **What it means:** with the safeguards off, the temperature-constrained model falls almost to the temperature-free model's level.
     - California +2 °C: ×1.24 vs ×1.19.
     - Southeast +2 °C: ×1.02 vs ×1.02.

     So the gap between the two fire models, which is the width of every range here, comes mostly from these safeguards.
   - **The escalation rule:** raise it with the owner if the drop exceeds the gap between the two fire models. It was missed by 0.002 at California +3 °C and tied at Southeast +2 °C (0.118 vs 0.118). The owner treated these ties as an escalation.
   - **Decision (owner, 2026-11-11):** keep the safeguards and show the "safeguards off" numbers as sensitivity rows. There is no third model version, because the safeguards-off run already shows what it would project.
   - **Why the safeguards are still kept:**
     - Physically, a longer dry spell shouldn't lower fire risk.
     - Pulling the other way, held-out years show the model rising *too steeply* with long dry spells and dry months (item 4).
     - The truth for the constrained model is probably between its number with the safeguards and its number without them [Likely].
2. **Southeast: the fire-season ratio hides a shift of risk into summer** (audit finding 4.1).
   - The Southeast results are reported by month and for the whole year (section below).
   - Most of the temperature-free model's spring decline is a learned shortcut rather than a physical projection (check 3 below).
3. **Refit sensitivity** (owner decision 4a + 4b).
   - **The comparison:** the projections use models fitted on every fire year 1992–2024. They were rescored with the models fitted on 1992–2014 only, for all 6 climate models.
   - **The rule:** if the 1992–2014 fit's median falls outside the range of the refit's runs, both fits go into the headline range.
   - **California:** the rule never fires.
     - The temperature-free 1992–2014 fit is consistently higher: +2 °C ×1.27 vs ×1.19; +3 °C ×1.43 vs ×1.31; +4 °C ×1.57 vs ×1.40.
     - The temperature-constrained fits agree within 0.03.
   - **Southeast:** the rule fires at +4 °C (both models) and for the temperature-free model in the late century under ssp585. Those headlines carry both fits:
     - temperature free +4 °C ×1.06–1.11;
     - late ssp585 ×1.21–1.25;
     - temperature constrained +4 °C ×1.44–1.47.
   - **Caveat:** +4 °C has only 3 runs, whose range is very narrow (×1.06–1.07), so falling outside it is easy. The differences themselves are ≤ 0.04.
4. **Residual tilt** (audit finding 4.4).
   - On held-out years, the models rise too steeply with 30-day VPD, dry streak and wind (California section).
   - The reviewer's rough sizing (one climate model) trims California's temperature-free increase by about 5–15 %: +2 °C ×1.19 → ×1.16; late ssp585 ×1.34 → ×1.32.
   - The direction of change is unaffected. Not sized for the Southeast [Guessing: similarly small].
5. **Tree models can't extrapolate.** Beyond the hottest or driest values seen in training, the response stays flat, so high-warming increases are probably understated for those inputs [Likely]. This partly offsets items 1 and 4.
6. **MBCn side effects** (audit finding 4.2).
   - MBCn restores how heat, dryness and wind move together.
   - Its final reshuffle within each month shortens rain persistence and dry spells, and loosens the clustering of extremes: on the Southeast's 99th-percentile day, about 830 cells are extreme at once vs about 1,045 for gridMET.
   - Southeast historical risk under MBCn is 13–20 % low.
   - **Decision (owner, 3b):** QDM is the headline in California. The Southeast shows QDM and MBCn side by side, and QDM is 5b's main input.
   - **Update (Milestone 6, 2026-11-19):** a hybrid that keeps QDM's rain sequence passed every pre-stated check and is now the Southeast's main input. The Southeast numbers in this file are 5a's QDM and MBCn results on the 1991–2020 baseline, which includes the incomplete 1992 and inflates Southeast ratios by 0.02–0.05 (audit finding 6.2). The current Southeast results are in `ENSEMBLE.md`.
7. **Choices made after seeing results** (audit finding 4.6):
   - **The clustering check against each run's own thresholds** (California section) was designed after the MBCn trigger fired.
   - **The Southeast headline method** was first proposed as MBCn, which gives the larger numbers. It was changed to QDM and MBCn side by side after the audit.
   - **The GSI rule** (`VALIDATION.md`) rewarded a narrower range, not accuracy.
8. **The dry-spell sizing test** (finding 4.5): its first note miscounted rows. That is corrected in `AI_PROCESS.md` and superseded by item 1.
9. **Small items** (finding 4.7):
   - The Southeast baseline includes 1992 with February–April missing, because the first full wet season ends in April 1992.
   - The MBCn trigger's noise floor is one odd/even-year split.
10. **Noise in a 30-year mean.** Resampling years within one run gives a 5–95 % band for a single month's ratio of typically ±25 % (range ±12–49 %), e.g. Southeast temperature-free March late ssp585 in ACCESS-CM2: ×0.90 (0.73–1.08) (`monthly_changes_with_noise.csv`).
    - Medians over 6–12 runs are steadier, but single-run, single-month numbers shouldn't be over-read.
    - Fit-to-fit noise (refitting the same model) is not estimated.


## In plain English
1. **Two fire models per region** (owner decision J), refit on every fire year 1992–2024 (owner decision, 2026-11-02):
   - *temperature free*, the primary model;
   - *temperature constrained*, where "hotter never lowers risk" is enforced.

   The data can't choose between them, so every result is shown as a range across the two. The Southeast models include the green-up index (GSI, decision K).
2. **Climate-model weather.** Six climate models (NEX-GDDP), each under two emission scenarios (ssp245 = middle of the road, ssp585 = high). For each, the daily weather for 1991–2100 is:
   - **corrected toward observed weather** (gridMET) with quantile delta mapping (QDM), now including minimum temperature (decision K);
   - **also corrected with MBCn**, which additionally fixes how heat, dryness and wind move together. This was always planned for the Southeast (decision I); California got it because its pre-stated trigger fired;
   - **turned into the same inputs** the fire model was trained on, measured against the *observed* 1992–2014 normals so warming shows up as "unusually hot".
3. **Every day, every cell gets a raw risk score** (decision G: not calibrated). Results are *ratios to the same climate model's own 1991–2020 run*, so biases the correction can't remove partly cancel.
4. **Results by global warming level** (decision E). "+2 °C" means the 20 years in which that climate model's global temperature is 2 °C above 1850–1900 (Hauser et al., the IPCC AR6 method), pooling both scenarios. This puts fast- and slow-warming models on the same footing. Note that the 1991–2020 baseline is itself already about +0.9 °C [Likely].
5. **Checks before trusting it:**
   - the pipeline reproduces training-time risk exactly;
   - each climate model's 1992–2014 run is compared with the gridMET-driven model;
   - residuals are checked input by input;
   - extrapolation beyond each cell's own past is measured.

## California
### Checks [Certain]
| Check | Result |
|---|---|
| Projection pipeline reproduces training-time risk (gridMET, 2015–19, 1.2 M cell-days) | Largest difference 6 × 10⁻⁸ (relative), no missing rows (`pipeline_consistency.csv`) |
| Fast compiled scorer vs scikit-learn | Same to ~1e-13 (`tests/test_projections.py`) |
| Expected starts per year from the baseline daily risk vs observed | ~185 vs 182 (1992–2014) |
| Observed vs predicted starts by month, gridMET 1992–2014 (`observed_vs_predicted_by_month.csv`) | Within ~15 % in every month except **June: 28 predicted vs 36 observed (−23 %)** |
| Climate models' historical runs vs gridMET-driven, by month | Fire-season months (Jun–Oct) within −9 % to +11 %; winter months up to +80 % on tiny numbers |
| Warming test (+2 °C, VPD ×1.13, 2015–19 days) | 1992–2014 refit reproduces Milestone 4 (×1.21 / ×1.33). **The all-years refit lowers the temperature-free response to ×1.15**; constrained ×1.32 |

### MBCn trigger (rule fixed in `config/default.yaml` before running)
- **It fires** [Certain]: 4 of 6 climate models fail (`mbcn_trigger.csv`). Nearly every failure is the same statistic: on fire-season days of 1992–2014, too few cells sit above *gridMET's* 95th-percentile risk at once (27–29 vs 33.6 cells in MPI-ESM1-2-HR, MIROC6, MRI-ESM2-0).
- **The sign check passes:** QDM and raw climate-model weather agree that late-century risk rises, in all 6 models.
- **MBCn doesn't fix what fired the trigger.** Under MBCn, 5 of 6 models fail the same test (`historical_check_mbcn.csv`). Neighbouring cells are extreme together slightly less often (61 % → 57 % of the time). MBCn works cell by cell, so it fixes how variables co-vary within a cell but slightly loosens which cells are extreme together [Likely].
- **Against each run's own thresholds** (how 5b defines "extreme"), clustering is about right under both methods (`clustering_check.csv`):
  - on the 90th-percentile day, 99–111 cells are extreme at once vs 103 for gridMET;
  - on the 99th-percentile day, 5 of 6 models show *more* clustering than gridMET (246–308 vs 232; MIROC6 188–217).
- **So the trigger picked up a *level* difference, not a clustering failure** [Likely]. For 5b, the worst simultaneous days may be somewhat overstated.
- **Projected changes barely depend on the method** (table below). **Recommendation:** QDM for California; the owner decides.

### Projected change in fire-season risk (median of model × scenario runs, range in brackets) [Certain]
| | QDM, temperature free | QDM, temperature constrained | MBCn, free | MBCn, constrained |
|---|---|---|---|---|
| +1.5 °C (12 runs) | ×1.11 (1.00–1.26) | ×1.21 (1.05–1.37) | ×1.12 | ×1.21 |
| **+2 °C (12 runs)** | **×1.19 (1.03–1.30)** | **×1.33 (1.13–1.50)** | ×1.21 | ×1.35 |
| +3 °C (8 runs) | ×1.31 (1.11–1.57) | ×1.58 (1.26–1.90) | ×1.32 | ×1.59 |
| +4 °C (3 runs) | ×1.39 (1.28–1.63) | ×1.67 (1.63–1.99) | ×1.42 | ×1.70 |
| Mid-century 2041–70, ssp245 / ssp585 | ×1.16 / ×1.28 | ×1.31 / ×1.47 | ×1.18 / ×1.29 | ×1.33 / ×1.49 |
| Late century 2071–2100, ssp245 / ssp585 | ×1.18 / ×1.35 | ×1.37 / ×1.67 | ×1.20 / ×1.38 | ×1.38 / ×1.70 |

- **Every run rises** at +2 °C and beyond, under both fire models and both methods. At +1.5 °C, one run of the temperature-free model shows no change.
- **The honest range at +2 °C is ×1.19 to ×1.33** (median, temperature free to constrained), i.e. roughly a fifth to a third more large-fire starts per fire-season day.
- **Sensitivity rows** (QDM, `followup_ensemble_summary.csv`; problems 1 and 3):

  | | +2 °C | +3 °C | +4 °C | Late ssp585 |
  |---|---|---|---|---|
  | Temperature free, fitted 1992–2014 | ×1.27 | ×1.43 | ×1.57 | ×1.53 |
  | Temperature constrained, fitted 1992–2014 | ×1.34 | ×1.57 | ×1.70 | ×1.67 |
  | Temperature free, safeguards off | ×1.18 | ×1.24 | ×1.35 | ×1.29 |
  | Temperature constrained, safeguards off | ×1.24 | ×1.31 | ×1.43 | ×1.38 |

  The refit rule did not fire, so these are sensitivity rows and the headline range stays ×1.19–1.33.
- **Where:** the Sierra Nevada, the northern mountains and the southern ranges rise most. The Central Valley changes little, and slightly falls in the temperature-free model (`figures/california/milestone5a_v1_change_map_qdm.png`).

**Season length and extreme days** (relative to each model's own 1991–2020, QDM; medians):
- **Extreme fire-weather days** (above the cell's own baseline 95th percentile, 18 per year by definition):
  - +2 °C: 30 (free) to 37 (constrained);
  - +3 °C: 40 to 53;
  - late century under ssp585: 42 to 59.
- **Fire-season length** (days above the baseline 75th percentile, 91 by definition):
  - +2 °C: 109 to 116 days;
  - late century under ssp585: 126 to 146 days.

**Weather alongside the risk** (QDM, medians; `changes.csv`):
| | +2 °C | +3 °C | Late century ssp245 / ssp585 |
|---|---|---|---|
| Fire-season VPD | +12 to +14 % | +22 to +23 % | +15 % / +32 % |
| Wet-season (Oct–Apr) rain | 0 to +5 % | +10 to +17 % | +6 % / +11 % |

- **Rain timing acts through two opposite channels** (Milestone 4): a wetter last wet season raises risk (more grass), a wetter year so far lowers it.
- Both get wetter in the projections, by +0.1 to +0.3 standard deviations in the fire season, so they partly cancel.
- QDM makes projected rain 1–7 points wetter than the raw models (Milestone 2), so the fuel-growth channel may be slightly overstated [Likely].

### Extrapolation (`changes.csv`, `novel_*` columns) [Certain]
Share of fire-season days above the cell's **own** 1992–2014 maximum (median across models):

| | +2 °C | +3 °C | Late century ssp585 |
|---|---|---|---|
| 30-day mean max temperature | 10–12 % | 26–27 % | **42 %** |
| 30-day mean VPD | 6–7 % | 16–17 % | **28 %** |
| Daily VPD | 0.5 % | 1.3 % | 3.7 % |

- **Tree models can't extrapolate:** beyond the largest value they saw, their response stays flat.
- So late-century and +3–4 °C increases are probably **understated** for these inputs [Likely].
- By late century under ssp585, *every* cell has more than 10 % of its fire-season days beyond its own temperature record.

### Binned residuals by input (owner question, 2026-11-05; `binned_residuals*.csv`)
- **Method:** the 1992–2014 models, scored on 2015–2024 (never seen in fitting). For each input, cell-days are sorted into 20 bins and the observed fire rate is compared with the mean predicted risk, relative to the overall ratio.
- **Daily VPD and temperature:** no consistent tilt. The top bins were over-predicted in only 5 and 4 of 10 years.
- **Too steep in 30-day VPD, dry streak and wind** [Certain for the counts; Likely for the reading]:
  - the driest-month days (top 15 % of 30-day VPD) are over-predicted in 8 of 10 years, typically ×0.4–0.6 of the model's value;
  - the longest dry streaks are over-predicted in 8 of 10 years;
  - days with no dry streak (rain today) are under-predicted in 9 of 10 years (×2.2–2.6);
  - the windiest days are over-predicted, and the calmest under-predicted, in 8 of 10 years.
- **These are the inputs whose direction is forced by the safeguards.** The model rises with them more steeply than held-out years support. The future brings more long dry spells, so projected increases may be **overstated** on this account, while the extrapolation cap pushes the other way. Their net effect is not known [Guessing].
- **Pooled z-scores are not trustworthy here:** they assume independent days, and California's fire seasons swing 3× between years. That's why the year-by-year counts are the evidence.
- **Transformations:** a log or other order-preserving transform of an input cannot change a tree model's predictions, so none was tried. The residual check, not a transform, is what tests the shape of each effect.

### Daily risk files
24 QDM files and 24 MBCn files, each 40,177 days × 671 cells (FGOALS-g3: 40,150, a 365-day calendar):
- **Contents:** `risk_logit` as int16, which xarray decodes automatically; risk = 1/(1 + e^(−logit)).
- **Missing values:** 1.21 %, i.e. everything before 1 May 1992. The "last wet season" input needs a complete October–April season, and the first one in the record ends in April 1992.
- **Range:** median raw risk 1.1–1.8 × 10⁻⁴, maximum 0.20–0.38.
- **Size:** 44.6–44.9 MB each; **1.07 GB per method, 2.14 GB in total** (`audit_risk_files.csv`).

## Southeast
### The short version
- **Risk rises over the year as a whole, but the season changes shape** [Certain for the numbers].
  - Today the Southeast peaks sharply in March, in every run.
  - By late century under ssp585 that peak flattens into a plateau from February to June, and summer and early autumn rise most:
    - May to September ×1.8–3.0;
    - March ×0.85 (temperature free) to ×1.14 (constrained).
- **The usual "fire-season" measure understates the change.** It covers February–April and October–November, today's peak months. Results are therefore given by month and for the whole year as well (owner decision 2b).
- **Why March barely rises** (check 3, rule fixed in advance): in the temperature-free model it is mostly the model's learned *"hot means summer"* shortcut, so the spring decline is treated as a suspected artefact [Likely].
  - In today's Southeast, hot days are mostly summer days, and summer is the green, humid lull.
  - So the model learned that hotter can mean *less* fire.
  - In a warmer future, spring days look "summer-like" to it and get scored down.
- **Both fire models are shown** (owner decision 2b), as are both bias-correction methods: QDM was 5b's main input, and MBCn sat beside it (decision 3b); since Milestone 6 the Southeast's main input is the hybrid (`ENSEMBLE.md`).

### Checks [Certain]
| Check | Result |
|---|---|
| Projection pipeline reproduces training-time risk (gridMET, 3.65 M cell-days) | Identical (`pipeline_consistency.csv`) |
| Expected starts per year from baseline risk vs observed (1992–2014) | 546 (free) / 535 (constrained) vs 544 |
| Observed vs predicted starts by month (`observed_vs_predicted_by_month.csv`) | Free: within ±15 % every month. Constrained: March −17 %, May +29 %, so the constrained model already spreads the spring peak into May somewhat |
| MBCn trigger (`mbcn_trigger.csv`) | Fires in all 6 models (planned anyway, decision I). The sign check passes: QDM and raw weather agree that late-century risk rises |
| Clustering, cells extreme at once on the 99th-percentile day (`clustering_check.csv`) | gridMET ~1,040; QDM 886–1,219; **MBCn 827–1,062**. MBCn loosens clustering (audit finding 4.2) |

### Projected change (median of model × scenario runs, range in brackets) [Certain]
Fire-season months (Feb–Apr, Oct–Nov):

| | QDM, temperature free | QDM, temperature constrained | MBCn, free | MBCn, constrained |
|---|---|---|---|---|
| +1.5 °C (12 runs) | ×1.07 (0.93–1.30) | ×1.14 (1.07–1.30) | ×1.11 | ×1.16 |
| **+2 °C (12 runs)** | **×1.02 (0.79–1.29)** | **×1.14 (0.97–1.32)** | ×1.08 | ×1.18 |
| +3 °C (8 runs) | ×1.09 (0.91–1.24) | ×1.32 (1.21–1.61) | ×1.15 | ×1.36 |
| +4 °C (3 runs) | ×1.06–1.11 * | ×1.44–1.47 * | ×1.21 | ×1.55 |
| Late century ssp245 / ssp585 | ×1.09 / ×1.21–1.25 * | ×1.25 / ×1.62 | ×1.13 / ×1.36 | ×1.29 / ×1.70 |

\* The refit-sensitivity rule fired, so the range spans the 1992–2024 and 1992–2014 fits (problem 3).

Whole year:

| | QDM, free | QDM, constrained | MBCn, free | MBCn, constrained |
|---|---|---|---|---|
| +2 °C | ×1.09 | ×1.28 | ×1.16 | ×1.30 |
| +3 °C | ×1.31 | ×1.62 | ×1.42 | ×1.68 |
| +4 °C | ×1.47 | ×1.88 | ×1.64 | ×1.95 |
| Late century ssp245 / ssp585 | ×1.23 / ×1.59 | ×1.40 / ×1.96 | ×1.28 / ×1.69 | ×1.43 / ×2.04 |

- **The honest range at +2 °C:** fire-season ×1.02–1.14 and whole-year ×1.09–1.28 (QDM, free to constrained).
  - At +2 °C, 5 of 12 temperature-free runs show a fire-season *decrease*.
  - Every whole-year median rises.
- **MBCn gives somewhat larger increases** than QDM: +0.03 to +0.10 on the whole-year ratio.
- **Safeguards off:** the constrained model's fire-season ratio drops to ×1.02 at +2 °C and ×1.27 in the late century under ssp585 (problem 1).
- **Fire-season length** (days above the baseline 75th percentile, 92 by definition): late ssp585 156–170 days (QDM).
- **Extreme days** (above the cell's baseline 95th percentile, 19 by definition): late ssp585 37–47 (QDM).

### By month, late century (2071–2100), ssp585, QDM [Certain]
Median of 6 runs. Risk is the regional mean raw daily score × 10⁻⁴. Full table for all windows, methods and runs, with noise bands: `monthly_changes_with_noise.csv`.

| Month | Today, free | Late, free | Ratio, free | Today, constrained | Late, constrained | Ratio, constrained |
|---|---|---|---|---|---|---|
| Jan | 4.9 | 5.9 | 1.28 | 4.4 | 6.9 | 1.58 |
| Feb | 13.7 | 17.1 | 1.21 | 11.2 | 18.9 | 1.74 |
| **Mar** | **23.5** | **19.7** | **0.85** | **16.8** | **18.8** | **1.14** |
| Apr | 14.9 | 15.5 | 1.01 | 13.4 | 22.4 | 1.54 |
| May | 8.3 | 19.7 | 2.23 | 9.3 | 27.6 | 2.75 |
| Jun | 7.3 | 20.0 | 2.59 | 7.9 | 22.9 | 2.67 |
| Jul | 7.0 | 13.2 | 1.79 | 6.9 | 14.5 | 1.95 |
| Aug | 6.7 | 13.1 | 1.82 | 6.4 | 13.8 | 2.03 |
| Sep | 4.2 | 13.2 | 2.90 | 4.1 | 13.2 | 3.03 |
| Oct | 4.5 | 9.7 | 2.18 | 4.2 | 9.4 | 2.23 |
| Nov | 6.4 | 9.9 | 1.43 | 5.4 | 11.2 | 1.85 |
| Dec | 3.4 | 4.4 | 1.13 | 3.2 | 5.0 | 1.45 |
| **Whole year** | | | **1.57** | | | **1.94** |

- **Is this a real season shift or an artefact? Partly each** [Likely].
  - **The summer and autumn rise is driven by air dryness (VPD)** in both fire models, which agree on it: removing VPD's change removes most of it (table below).
  - **The flat March is model-specific.** In the free model it comes from the temperature shortcut. In the constrained model, which can't use that shortcut, March still rises ×1.14 and every spring month rises.
- **Mid-century** (2041–70, ssp585): the same pattern, smaller. May–September ×1.35–1.94; March ×0.90 (free) to ×1.06.
- **Noise:** for one run, a single month's 30-year ratio has a 5–95 % band of typically ±25 % (problem 10).
  - The summer rise (July–October) is above that noise in every run, and May–June in 11 of 12.
  - Most single-run March values are within it.

### Why March barely rises (check 3; rules in `docs/analysis/m5a_followup_rules.md`) [Certain for the numbers, Likely for the reading]
- **Method:** for each group of inputs, remove only its *average* change (per cell and calendar month), keep the day-to-day variation, and rescore late-century ssp585.
- A group's **contribution** is the March ratio without its change minus the full March ratio:
  - positive means the group's change *holds March down*;
  - negative means it *pushes March up*.
- Values are medians of 6 climate models (`followup_decomposition_summary.csv`).

| Input group | March, free | March, constrained | Free − constrained |
|---|---|---|---|
| Temperature | **+0.70** (all 6 models +0.65 to +0.93) | −0.05 | **+0.75** |
| Rain | +0.21 | +0.18 | +0.03 |
| Greenness (GSI) | 0.00 | **+0.27** | −0.27 |
| Wind | +0.01 | +0.01 | 0.00 |
| Air dryness (VPD) | −0.40 | −0.34 | −0.06 |

- **Rule outcome:** temperature is the largest contributor for the temperature-free model, and its contribution exceeds the constrained model's by 0.75 (threshold 0.10). The pre-stated reading is therefore "mostly the temperature-free model's learned hot-means-summer shortcut", a suspected artefact (audit findings 2.4 and 4.1).
- **Free model, with temperature's change removed:** March becomes ×1.62 instead of ×0.85. Warming lowers the free model's risk in every month from October to April, and raises it in May–September.
- **Constrained model:**
  - March is held down by earlier green-up (GSI; ×1.46 without it) and wetter springs (rain; ×1.31 without it).
  - Both are physical mechanisms the data support in direction, though GSI's effect in the model runs the "wrong" way (`VALIDATION.md` §GSI) [Likely].
- **Air dryness pushes every month up** in both models. It is the main driver of the increase everywhere.
- **Wetter springs:** wet-season rain rises 8–12 % by late century, and holds March down by about 0.2 in both models.

### Extrapolation (`changes.csv`) [Certain]
Fire-season days above the cell's own 1992–2014 maximum are rare, because the Southeast fire season is in the cool months:
- late ssp585: 30-day mean max temperature 9 %, 30-day VPD 9 %, daily VPD 3 %;
- +2 °C: about 1 %.

Summer months, which carry the projected rise, go further beyond the training range [Likely]. Increases there may be understated.

### Weather alongside the risk (QDM, medians) [Certain]
| | +2 °C | +3 °C | Late century ssp245 / ssp585 |
|---|---|---|---|
| Fire-season VPD | +11 % | +21 % | +18 % / +40 % |
| Wet-season rain | +6 % | +8 % | +8 % / +12 % |

### Daily risk files
48 files: 6 models × 2 scenarios × 2 methods × 2 fire models.
- **Shape:** each 40,177 days × 2,002 cells (FGOALS-g3: 40,150).
- **Contents:** `risk_logit` int16.
- **Missing values:** 1.26 %, i.e. everything before May 1992.
- **Range:** maximum raw risk 0.49–0.82.
- **Size:** about 132 MB each; 3.1 GB per method, **6.2 GB in total** (`audit_risk_files.csv`).
- **Location:** Hugging Face, `derived/southeast/milestone5a_v1/`.

