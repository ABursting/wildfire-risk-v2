# Ensemble, uncertainty and time of emergence (Milestone 6)

How much the six climate models agree, where the spread comes from, and when change becomes clear. Rules were committed before running: `docs/analysis/m6_ensemble_rules.md`. Code: `src/wildfire/ensemble.py`, `scripts/ensemble.py`. Tables: `data/published/<region>/milestone6/milestone6_v1/`.

Confidence tags: **[Certain]** = read directly from these outputs; **[Likely]** = strong inference; **[Guessing]** = filling a gap.

**Limits that apply throughout** (details in `docs/PROJECTIONS.md`):
- starts of large fires only;
- raw model scores;
- firefighting held at 1992–2024 levels;
- six climate models, with +4 °C resting on three runs;
- the gap between the two fire models comes mostly from the dry-spell safeguards.

## In plain English
- **One vote per climate model.** Each of the six climate models counts once. At a warming level, its two scenario runs are averaged first.
- **"Models agree"** means at least 5 of 6 point the same way.
- **Where the spread comes from:** the spread of all runs is split into the part due to the climate model, the fire model (temperature-free or constrained), the emission scenario, and what's left over.
- **Time of emergence:** the first year after which a place's 21-year average risk stays more than one year-to-year standard deviation above its 1992–2020 average, for good. It is reported as the median year over the six models, and only where at least 4 of 6 emerge by 2090. Two standard deviations is reported as a sensitivity.

## California (QDM; MBCn within 0.03 throughout) [Certain]
### Fire-season risk, one vote per climate model (median, range over models)
| | Temperature free | Temperature constrained | Models agree |
|---|---|---|---|
| +1.5 °C | ×1.11 (1.07–1.21) | ×1.21 (1.11–1.31) | 6 of 6, both |
| **+2 °C** | **×1.19 (1.09–1.24)** | **×1.32 (1.22–1.47)** | 6 of 6, both |
| +3 °C | ×1.29 (1.20–1.48) | ×1.54 (1.42–1.76) | 6 of 6, both |
| +4 °C (3 runs) | ×1.39 (1.28–1.63) | ×1.67 (1.63–1.99) | 3 of 3 |
| 2041–70, middle / high emissions | ×1.16 / ×1.28 | ×1.31 / ×1.47 | 6 of 6 |
| 2071–2100, middle / high emissions | ×1.18 / ×1.35 | ×1.37 / ×1.67 | 6 of 6 |

These match the run-level medians in `PROJECTIONS.md` to within 0.04: pooling a model's two runs barely changes the picture.

### By place
- **Constrained model:** models agree on an increase in 97–100 % of cells, depending on the window.
- **Free model:** agreement is 78–90 % of cells. In 3–10 % of cells, mostly the Central Valley, the median is a slight decrease (`cell_agreement.csv.gz`).

### Where the spread comes from (share of variance in the log fire-season ratio)
| Window | Climate model | Fire model | Scenario | Interactions |
|---|---|---|---|---|
| +2 °C | 26 % | **40 %** | (3 %) | 31 % |
| 2041–70 | **45 %** | 30 % | 12 % | 13 % |
| 2071–2100 | **43 %** | 26 % | 22 % | 9 % |

- **At a fixed warming level,** the fire model is California's largest single uncertainty [Certain]. That traces back mostly to the dry-spell safeguards (`PROJECTIONS.md` problem 1).
- **By calendar date,** which climate model you use matters most, because models warm at different rates.

### Time of emergence (fire-season risk, S/N ≥ 1)
| | Middle emissions, by 2050 | Middle, by 2090 | High emissions, by 2050 | High, by 2090 |
|---|---|---|---|---|
| Temperature free: share of cells | 4 % | 23 % | 24 % | 61 % |
| Temperature constrained: share of cells | 18 % | 45 % | 44 % | 89 % |

- **Where first** [Likely; rough lat/lon zones, high emissions]:
  - the northern mountains emerge first, median around 2045–2050;
  - the Sierra Nevada area follows closely (2038–2051);
  - the Central Valley emerges last: about 2068–2078, and in the temperature-free model only 32 % of its cells by 2090.
- **No cell shows a lasting decrease.**
- **With the stricter 2-SD threshold,** emergence by 2090 under high emissions drops to 28 % (free) and 53 % (constrained) of cells.
- **Weighted by today's risk,** the share is lower: 43 % of baseline expected starts (free) and 83 % (constrained) are in cells that have emerged by 2090 under high emissions. The highest-risk cells emerge less often than average; one possible reason is that their year-to-year swings are larger [Guessing].

### Simultaneous extreme fire weather (not validated as resource strain; `STRAIN_INDEX.md` §8)
High days per year (baseline about 18):
- +2 °C: +17 (free) and +25 (constrained);
- late century, high emissions: +33 and +59.

All 6 models agree on the increase at every window.

## Southeast
Waits on the hybrid weather correction's checks (`docs/analysis/m6_hybrid_design.md`). The method they select becomes the Southeast's main input, and the same tables are then produced.
