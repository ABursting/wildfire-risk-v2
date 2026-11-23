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

## Southeast (rain-preserving hybrid; QDM and MBCn as sensitivity rows) [Certain]
- **Main input.** The hybrid weather correction passed every pre-stated check (`docs/analysis/m6_hybrid_design.md`, results section), so it is the Southeast's main input.
- **Where it lands.** It sits between QDM and MBCn, nearer MBCn: fixing the too-weak heat–dry-air link is what raises projected risk, not reshuffling rain [Likely].
- **Read both rows.** The Southeast's fire-season months (Feb–Apr, Oct–Nov) understate a shift of risk into May–October (`PROJECTIONS.md` problem 2), so the whole-year ratio is shown alongside.

### Risk ratios, one vote per climate model (hybrid median, range over models)
| | Free: fire season | Free: whole year | Constrained: fire season | Constrained: whole year | Models agree |
|---|---|---|---|---|---|
| +1.5 °C | ×1.10 (0.99–1.25) | ×1.11 | ×1.19 (1.08–1.27) | ×1.20 | 5 of 6 (free season), else 6 of 6 |
| **+2 °C** | **×1.06 (0.87–1.15)** | **×1.15** | **×1.18 (1.05–1.36)** | **×1.26** | 5 of 6 (free), 6 of 6 (constrained) |
| +3 °C | ×1.13 (1.02–1.34) | ×1.40 | ×1.38 (1.25–1.68) | ×1.66 | 6 of 6 |
| +4 °C (3 runs) | ×1.16 (1.13–1.22) | ×1.63 | ×1.54 (1.48–1.55) | ×1.95 | 3 of 3 |
| 2041–70, middle / high | ×1.09 / ×1.09 | ×1.20 / ×1.29 | ×1.21 / ×1.29 | ×1.31 / ×1.48 | 5–6 of 6 |
| 2071–2100, middle / high | ×1.11 / ×1.34 | ×1.28 / ×1.69 | ×1.28 / ×1.68 | ×1.44 / ×2.02 | 5–6 of 6 |

**Fire-season ratio at +2 °C by method:**

| | QDM | Hybrid | MBCn |
|---|---|---|---|
| Temperature free | ×1.00 | ×1.06 | ×1.10 |
| Temperature constrained | ×1.18 | ×1.18 | ×1.22 |

- **QDM's flat answer for the free model** at +2 °C came from its too-weak heat–dry-air link. With that link fixed, it becomes a small increase.
- **Not quite monotone.** The constrained fire-season ratio is ×1.19 at +1.5 °C and ×1.18 at +2 °C. Each warming level uses a different 20-year window per model, so this is within year-to-year noise [Likely]. The whole-year ratio rises steadily.

### By place (hybrid)
- **Constrained model:** models agree on an increase in 77–100 % of cells, depending on the window (57 % in 2041–70 under middle emissions).
- **Free model:** agreement is much weaker, 24–84 % of cells. At +2 °C the median is a decrease in 21 % of cells (`cell_agreement.csv.gz`).
- **In plain words:** in the Southeast the free model's fire-season answer is "small and uncertain" in most places until late century under high emissions.

### Where the spread comes from (hybrid, share of variance in the log fire-season ratio)
| Window | Climate model | Fire model | Scenario | Interactions |
|---|---|---|---|---|
| +2 °C | **39 %** | 27 % | (0 %) | 33 % |
| 2041–70 | 14 % | **33 %** | 2 % | 51 % |
| 2071–2100 | **32 %** | 27 % | 28 % | 12 % |

- **Unlike California,** the climate model is the largest single share at +2 °C in the Southeast.
- **Mid-century is mostly interactions:** the fire models disagree differently for each climate model, so no single factor explains it.

### Time of emergence (fire-season risk, hybrid)
| Share of cells emerged by 2090, high emissions | Hybrid | QDM | MBCn |
|---|---|---|---|
| Temperature free, S/N ≥ 1 | 10 % | 5 % | 17 % |
| Temperature constrained, S/N ≥ 1 | 51 % | 39 % | 66 % |
| Either, stricter S/N ≥ 2 | 1–3 % | 1–3 % | 1–4 % |

- **Late or not at all.** By 2050 at most 0.3 % of cells emerge, in any method or scenario. Under middle emissions at most 2 % emerge by 2090.
- **Weighted by today's risk:** 8 % (free) and 47 % (constrained) of baseline expected starts are in cells that emerge by 2090 under high emissions.
- **Where first** [Likely; rough zones, constrained model, high emissions]:
  - the far south emerges first: the Florida peninsula (94 % of its cells, median about 2074) and the Louisiana/Gulf coast west of 89° W (all cells, about 2065);
  - the northern band (33–37° N) emerges least, about a third of cells, around 2080–2084.
- **No cell shows a lasting decrease.**
- **Why so much later than California** [Guessing; not tested]: Southeast fire-season risk swings more from year to year relative to its change (wet and dry springs), so a change of similar size takes longer to clear the noise.

### Simultaneous extreme fire weather (validated against fires burning at once; `STRAIN_INDEX.md` §8)
High days per year, baseline about 18, hybrid median (range over models):
- **+2 °C:** +5 (free, −5 to +7) and +11 (constrained, +1 to +19).
- **Late century, high emissions:** +28 (+6 to +59) and +46 (+15 to +80).
- **Agreement:** models agree on an increase in every window (5 or 6 of 6).

| Change by method, +2 °C | QDM | Hybrid | MBCn |
|---|---|---|---|
| Free | +3.7 | +5.4 | +6.2 |
| Constrained | +9.2 | +11.0 | +13.3 |

**Realism check on the projected runs** (5b test 6.3): 2 of 12 comparisons flagged for the hybrid, against QDM 1 and MBCn 4, all on core-season length.
