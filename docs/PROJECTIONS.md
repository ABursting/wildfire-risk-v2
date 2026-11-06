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

<!-- PROBLEMS -->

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

<!-- SE RESULTS -->
