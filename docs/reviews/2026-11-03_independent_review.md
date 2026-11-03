# Independent review of Milestones 1a–2 (2026-11-03)

**Who and how:** a separate AI agent (Claude Opus, extra-high effort), commissioned by the owner to act as an impartial senior reviewer in ML for environmental risk, climate-model data and wildfire science.

- **Briefing:** it got only the project's objective and each step's stated purpose, with no opinions or known issues from the building agent.
- **Access:** read-only on the repository. It ran its own checks on the data on disk and downloaded about 21 MB.
- **Its scripts and outputs:** [`2026-11-03_scripts/`](2026-11-03_scripts/). They were written for the session's scratch folder, so paths may need adjusting.

**What happened next:**
- The owner approved recommendations A–E.
- The agent fixed the items that belonged in the Milestone 2 PR.
- Tracking:
  - [`../AI_PROCESS.md`](../AI_PROCESS.md): decisions and mistakes
  - [`../CHANGELOG.md`](../CHANGELOG.md): what changed
  - [`../../PLAN.md`](../../PLAN.md): updated milestones

The report is reproduced below with light formatting edits.

---

# Part A: For the owner (plain language)

## Verdict
The overall approach is sound, and well above typical portfolio work. It fixes v1's fatal flaws:
- it trains on real fires and real observed weather;
- it holds out the most recent years as an honest test;
- it adjusts climate-model weather onto the same observed dataset the fire model learns from, essentially what published US studies do;
- it documents and audits every step.

I found **no leakage**, meaning no way for the answer to sneak into the model's inputs. Features only look backward in time, and shifting every feature back one day lowers skill only slightly. Four issues would distort or overstate the projections if left alone. All are much cheaper to fix now, before Milestones 3–5, than later. The most serious is #1.

## Limitations and risks

### 1. The model may learn "extremely dry air means low risk", and the planned safety check won't notice. Severity: high
- **What it is:**
  - The model only sees weather numbers; it knows nothing about vegetation or people.
  - In today's California the driest air is in the Mojave and Sonoran deserts, where there is little to burn, so big fires are rare.
  - In the data, the large-fire rate rises with month-long dryness (30-day VPD) up to about 2.5 kPa, then falls about 30-fold. Almost all of those very dry days are desert.
- **Why it matters:**
  - By 2071–2100 under high emissions, 23–52 % of summer and autumn days in a typical cell are drier than that cell has ever seen. Yet fewer than 1 % are drier than anywhere in California.
  - So the model will likely judge a future Sierra forest the way it judges today's desert, and could predict falling risk where it should rise.
  - The planned "area of applicability" check compares the future with all of California pooled, so it would say "fine".
- **What a professional would do:**
  - give the model static vegetation or fuel information (LANDFIRE is already downloaded and isn't built from fire records, so it can't leak labels);
  - add weather measured relative to each cell's own normal, the way the ERC percentile works;
  - check novelty cell by cell;
  - test that risk never goes down when dryness goes up, all else equal.

### 2. The label counts fire starts, but the climate signal is in fire size. Severity: high (it decides what the projections mean)
- **What it is:** a "positive" is a day when a fire that grew to at least 100 acres started. In California these fell over time, while burned area tripled and the biggest fires became more frequent.

  | California | 1992–2014 | 2015–2019 | 2020–2024 |
  |---|---|---|---|
  | Fires ≥ 100 acres per year | 195 | 160 | 142 |
  | Acres burned per year | 0.52 M | 0.93 M | 1.70 M |
  | Fires ≥ 10,000 acres per year | 10 | 16 | 17 |

- **Why it matters:**
  - The research the project cites (VPD drives California's fire increase) is about burned area and large-fire growth.
  - A "will a ≥ 100-acre fire start today" model may show weak climate sensitivity, and "risk through 2100" would describe a quantity that hasn't increased in the observations.
  - The positive rate also drifts: test-period positives are about 27 % rarer than in training, so probabilities will be miscalibrated.
- **What a professional would do:** keep this model, but add a size dimension: a second stage ("given a start, chance it exceeds 5,000 acres"), which is idea #5 in the project's own literature review, or a burned-area target. Report positive rates by period and recalibrate.

### 3. "Beat the ERC percentile" is too low a bar. Severity: medium (an easy fix before Milestone 3)
- **What it is:**
  - On the 2015–2019 years, the ERC percentile alone scores about 0.76 in California, on a 0.5–1 scale where 0.5 is guessing. Simply knowing the month scores 0.77–0.79.
  - In the Southeast, knowing the location alone beats ERC.
  - A quick, untuned model on the 12 features scored about 0.85.
- **Why it matters:** the ML model will "beat the benchmark" mostly by learning season and place, not weather.
- **What a professional would do:**
  - add a "climatology" baseline (each cell's historical fire rate for that month), and ERC plus climatology together;
  - judge the model by its improvement over those, including within the fire season;
  - expect honest precision scores around 0.004 against a base rate of 0.0005, about 8× better than chance.

### 4. The bias-adjustment test is weaker than described. Severity: medium
- **What it is:**
  - The test fits the correction on odd years and checks it on even years.
  - That can't separate a good correction from a bad one, because a climate model's 1990s–2000s weather isn't meant to line up with the real years (Maraun & Widmann 2018).
  - Example: MRI-ESM2-0 is still +0.9 °C off in California after correction. That's not a bug; that model's even years just happen to be about 1 °C warmer than its odd years.
- **Why it matters:**
  - The PR reports the median of the six models, which hides cases like this, and says the remaining error is within gridMET's own year-to-year noise. That isn't true for every model.
  - Above all, the test can't detect the problems in #5.
- **What a professional would do:** test properties the correction wasn't tuned to, and show every model, not just the median.

### 5. Corrected climate-model weather still behaves unlike real weather. Severity: medium
- **What it is:** the correction fixes each variable's range of values, but not how variables move together or how weather clusters in time and space. Measured:

  | Property | Observed | Corrected models |
  |---|---|---|
  | Dry air vs wind, California (they move oppositely in reality) | −0.29 | −0.14 to 0.00 |
  | Dry air vs wind, Southeast | −0.14 | −0.15 to +0.11 (four of six positive) |
  | Hot days vs dry-air days, Southeast | 0.70 | 0.22–0.47 |
  | Year-to-year swing in California fire-season dryness | — | 7–67 % larger than observed |
  | Southeast month-scale dry spells | — | up to 40 % weaker than observed |

- **Why it matters:**
  - The fire model will meet weather combinations it rarely saw in training.
  - The strain index will be off: on the most extreme days the models put too many California cells in extreme conditions at once (512–622 cells vs 479 observed).
- **What a professional would do:**
  - score each model's own historical run the same way and report changes relative to that, so shared distortions cancel;
  - define "high-strain day" against each model's own baseline;
  - optionally compare a multivariate correction (MBCn).

### 6. The subregions don't match fire behaviour or how firefighting is organised. Severity: medium
- **What it is:** the subregions are based on pre-settlement vegetation.
  - They lump Southern California's chaparral mountains with Great Basin sagebrush.
  - They merge the Sierra forests with Central Valley farmland and the coastal foothills (52 % of California).
  - They put 69 % of the Southeast in one group, and one Southeast group joins Kentucky with South Florida.
- **What a professional would do:** for the strain index, use contiguous fire-management units (GACCs, or NIFC's Predictive Service Areas). For reporting drivers, use a forest vs shrub/grass split.

### 7. Smaller items. Severity: low
- **"Antecedent rain" misses the wet season in autumn:** by 30 September it contains only 8 % of last winter's rain, and by 31 October none. Use water-year totals.
- **The 300 mm/day rain cap would delete 76 real hurricane-rain days** in observed Southeast data. It hasn't triggered on model data yet, but should be region-specific.
- **"Models are 35 % too humid" is partly wrong:** about 10 points of that gap come from the VPD formula used, not the models. The correction absorbs it, but the docs misattribute it.
- **Two of the six models warm much faster** (+5.6 °C in California under high emissions vs +3.1 to +4.5 °C for the others). Make results by global-warming level the main framing.
- **28–35 % of fires ≥ 1,000 acres lack containment dates,** which the strain-index validation needs.
- **Software versions aren't locked.**
- **Agents have approved their own method choices** (and merged PR #2). The owner should confirm the key ones.

## Done well
- Observed labels and observed training weather, with a held-out test that includes the extreme years.
- Correction onto the training reference, with trend preservation verified: temperature change identical, VPD change within about 1 point.
- Derived VPD corrected directly.
- Durations stored as float days; everything driven by `config/`.
- Checksummed manifests and Hugging Face storage.
- Tests that check the correction against known answers (52/52 pass).
- Thorough audits and honest logs of mistakes caught.
- Sensible, conservative cleaning: record heat kept, and zero false alarms on observed temperatures.
- Correct grid aggregation.
- Weather genuinely carries signal: within California's fire season a simple model scores 0.75–0.78 vs ERC's 0.59. The project has something real to find.

---

# Part B: Technical appendix (summary)
Confidence labels are the reviewer's own.

**B1. Space-for-time trap** [Certain for the numbers; Likely for the effect on a trained model]
- **Large-fire rate by 30-day VPD:** CA, Jun–Oct, 1992–2014, per 10k cell-days:

  | 30-day VPD (kPa) | 0–1 | 1–1.5 | 1.5–2 | 2–2.5 | 2.5–3 | 3–3.5 | 3.5–4 | 4–5 |
  |---|---|---|---|---|---|---|---|---|
  | Rate per 10k cell-days | 4.2 | 12.9 | 19.3 | 24.0 | 18.5 | 8.0 | 3.2 | 0.7 |
  | Desert (V-A) share of cell-days | 0 % | | | | | 82 % | | 100 % |

  Without desert cells the rate keeps rising, to about 28–38.
- **Novelty, ssp585 2071–2100, Jun–Oct:**

  | Model | `vpd_mean_30d` > cell's own 1992–2014 max | > region max | `tmax_mean_30d` > cell max | > region max |
  |---|---|---|---|---|
  | ACCESS-CM2 | 51.5 % | 0.86 % | 60 % | 2.5 % |
  | MPI-ESM1-2-HR | 23.2 % | 0.18 % | 30 % | 0.35 % |

- **Consequence:** a feature-space area of applicability (Meyer & Pebesma 2021) would under-flag extrapolation.
- **LANDFIRE as an input:** the leakage reason given for excluding it doesn't hold. LANDFIRE BpS/FRG isn't derived from FPA-FOD.
- **Precedents with vegetation and human covariates:** Westerling et al. 2011 (*Climatic Change* 109:445); Buch et al. 2023.

**B2. Label vs objective** [Certain]
- **California fires per year by size threshold:**

  | Threshold | 1992–2014 | 2015–2019 | 2020–2024 |
  |---|---|---|---|
  | ≥ 100 ac | 195 | 160 | 142 |
  | ≥ 1,000 ac | 51 | 55 | 51 |
  | ≥ 5,000 ac | 17 | 24 | 25 |
  | ≥ 10,000 ac | 10 | 16 | 17 |

- **Burned area (≥ 100 ac fires):** 519k → 929k → 1,696k acres per year.
- **Cell-day positive rate, train / validate / test:** CA 0.00073 / 0.00061 / 0.00053; SE 0.00073 / 0.00053 / 0.00057.
- **Southeast ≥ 100 ac fires per year:** 574 → 417 → 446. Florida halved, likely from reporting or prescribed-fire effects [Likely].
- **California unknown-cause share** rose from 30 % to 48 % to 56 %.
- **Fires dropped in masked edge cells:** 1.5 % (CA) and 2.4 % (SE) of ≥ 100 ac fires.
- **References:** Juang et al. 2022; Barbero et al. 2015 (*IJWF* 24:892).

**B3. Benchmarks** [Certain for these runs; Likely to generalise]
- **Setup:** untuned HistGradientBoosting, negatives subsampled, climatology from training years only. Results are ROC-AUC / PR-AUC.

  | Benchmark | CA val 2015–19 | CA test 2020–24 | SE val | SE test |
  |---|---|---|---|---|
  | ERC percentile | 0.761 / 0.0015 | 0.757 / 0.0012 | 0.784 / 0.0029 | 0.777 / 0.0022 |
  | Month only | 0.774 | 0.788 | 0.653 | 0.667 |
  | Cell only | 0.729 | 0.708 | 0.802 | 0.786 |
  | Cell × month climatology | 0.760 / 0.0027 | 0.746 / 0.0024 | 0.782 / 0.0054 | 0.773 / 0.0051 |
  | Logistic (climatology + ERC) | 0.830 / 0.0033 | 0.827 / 0.0029 | 0.852 / 0.0106 | 0.847 / 0.0087 |
  | GBM, 12 weather features | 0.843 / 0.0036 | 0.857 / 0.0040 | 0.848 / 0.0038 | 0.845 / 0.0037 |
  | GBM + lat/lon | 0.869 / 0.0045 | 0.881 / 0.0048 | — | — |

- **Within the CA fire season (val / test):** ERC 0.59 / 0.59, climatology 0.69 / 0.68, GBM 0.75 / 0.78.
- **Leakage check:** lagging features one day changes ROC 0.850 → 0.842. That's a smooth decay with no leakage signature, and features are strictly trailing.
- **For Milestone 8:** train the live version with lagged inputs.
- **Evaluation advice:** use year-block bootstrap confidence intervals, since 5-year windows are dominated by single years.
- **References:** Preisler et al. 2004 (*IJWF* 13:133); Preisler & Westerling 2007 (*JAMC* 46:1020); Riley et al. 2013 (*IJWF* 22:894).

**B4. Split-sample test** [Certain]
- **MRI-ESM2-0, California tmax:** even-minus-odd difference +0.98 °C (gridMET +0.10), which explains the QDM even-year bias of +0.914 °C.
- **Other cases above the noise floor:** MRI CA VPD; ACCESS-CM2 SE tmax (−0.625).
- **Design detail:** the even-year output inherits an all-vs-odd delta, so it isn't a pure out-of-sample test.
- **In the production fit:** SE 30-day VPD exceeds the gridMET p95 on 2.5–4.9 % of days, vs 5 % expected.
- **References:** Maraun & Widmann 2018 (*HESS* 22:4867); Maraun et al. 2015 (VALUE); Maraun et al. 2017.
- **Verdict on the code:** the QDM code matches Cannon et al. 2015. Calendar-month binning causes small jumps at month boundaries; ISIMIP3BASD (Lange 2019) uses running windows [Likely minor].

**B5. What QDM leaves uncorrected** [Certain]
- **Fire-season dependence statistics, observed vs six QDM'd models:**

  | Property | CA observed | CA models | SE observed | SE models |
  |---|---|---|---|---|
  | Interannual SD, fire-season VPD (kPa) | 0.151 | 0.161–0.252 | 0.081 | 0.045–0.095 |
  | SD of 30-day VPD anomaly | 0.236 | 0.239–0.287 | 0.191 | 0.115–0.174 |
  | Lag-1 autocorrelation | 0.806 | 0.804–0.845 | 0.718 | 0.582–0.767 |
  | VPD vs wind | −0.294 | −0.138 to 0.000 | −0.140 | −0.149 to +0.106 |
  | VPD vs tmax | 0.874 | 0.742–0.817 | 0.704 | 0.220–0.474 |
  | Spatial coherence | 0.637 | 0.604–0.667 | 0.488 | 0.408–0.473 |

- **Co-occurrence with each dataset's own p95** (CA): p99 cells per day 479 (gridMET) vs 512–622 (models). The excess comes with more clustered extreme years, not day-to-day smoothness [Likely].
- **References:** Cannon 2018 (MBCn); François et al. 2020.

**B6. Subregions** [Certain]
- **California I-B:** 347 of 671 cells, mixing the Sierra, foothills, Central Valley and Klamath.
- **Southeast I-A:** 1,374 of 2,002 cells.
- **Farmland labelled by historical vegetation:** FRG describes the land before settlement, so the Central Valley and the Mississippi Alluvial Plain are labelled by their former vegetation.
- **Alternatives:** Keeley & Syphard 2019 for a fuel- vs wind-dominated split; GACCs; NIFC Predictive Service Areas.

**B7. Minor items** [Certain unless marked]
- **Antecedent rain capture** (median share of the previous Oct–Apr rain): 75 % on 15 Jun, 35 % on 15 Aug, 8 % on 30 Sep, 0 % on 31 Oct.
- **Drought predictors to consider:** KBDI, and gridMET fm100/fm1000 as observed-only diagnostics.
- **Cleaning vs observed data:**
  - zero temperature spikes in observed data;
  - Southeast observed rain above 300 mm/day: 76 cell-days, max 569 mm.
- **VPD formula:** the NEX-style formula gives 0.90× gridMET VPD on gridMET's own inputs, so about 10 points of the raw gap are definitional [Likely].
- **Hot models:** ACCESS-CM2 and EC-Earth3 have climate sensitivity above the IPCC AR6 likely range [Likely]. This conflicts with the literature review's claim that hot models were screened out.
- **Missing containment dates:** 27.9 % (CA) and 34.9 % (SE) of fires ≥ 1,000 acres.
- **Reproducibility:** no lockfile and no CI.

**B8. Verified sound** [Certain]
- Grid aggregation and the vector-mean wind direction.
- QDM known-answer unit tests and trend preservation.
- `dry_streak` resets on missing data.
- ERC percentile handles ties.
- Checksummed manifests.
