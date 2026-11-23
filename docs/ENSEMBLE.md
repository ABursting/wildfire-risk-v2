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

## California (QDM; MBCn within 0.04 throughout) [Certain]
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
| Window | Climate model | Fire model | Scenario | Interactions and natural variability |
|---|---|---|---|---|
| +2 °C | 26 % | **40 %** | (3 %) | 31 % |
| 2041–70 | **45 %** | 30 % | 12 % | 13 % |
| 2071–2100 | **43 %** | 26 % | 22 % | 9 % |

- **At a fixed warming level,** the fire model is California's largest single uncertainty [Certain]. That traces back mostly to the dry-spell safeguards (`PROJECTIONS.md` problem 1).
- **By calendar date,** which climate model you use matters most, because models warm at different rates.
- **Natural variability is inside these shares** (audit finding 6.4). The last column is mostly a climate model's two scenario runs differing, which at a fixed warming level is largely the luck of 20 years of weather (climate model × scenario: 23 % at +2 °C). Part of the "climate model" share is that luck too, so no choice of model removes all of it.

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
Tables: `data/published/southeast/milestone6/milestone6_v2/`.
- **Baseline 1993–2020, not 1991–2020** (audit finding 6.2, owner 2026-11-23). Daily risk starts in May 1992, so 1992's Feb–Apr is missing and its "fire season" was only Oct–Nov, about a fifth of a normal year's value. Counting it as a baseline year lowered the baseline and inflated every Southeast ratio by 0.02–0.05. `milestone6_v1/` keeps the earlier tables for the record. California's 1992 fire season (Jun–Oct) is complete, so California keeps 1991–2020 (1991 has no data).
- **Main input.** The hybrid weather correction passed every pre-stated check (`docs/analysis/m6_hybrid_design.md`, results section), so it is the Southeast's main input. Caveats are listed at the end of this section.
- **Where it lands.** It sits between QDM and MBCn, nearer MBCn: fixing the too-weak heat–dry-air link is what raises projected risk, not reshuffling rain [Likely].
- **Read both rows.** The Southeast's fire-season months (Feb–Apr, Oct–Nov) understate a shift of risk into May–October (`PROJECTIONS.md` problem 2), so the whole-year ratio is shown alongside.

### Risk ratios, one vote per climate model (hybrid median, range over models)
| | Free: fire season | Free: whole year | Constrained: fire season | Constrained: whole year |
|---|---|---|---|---|
| +1.5 °C | ×1.07 (0.97–1.21) | ×1.09 (1.03–1.26) | ×1.16 (1.06–1.24) | ×1.18 (1.12–1.39) |
| **+2 °C** | **×1.04 (0.85–1.12)** | **×1.14 (0.91–1.21)** | **×1.15 (1.03–1.32)** | **×1.24 (1.06–1.41)** |
| +3 °C | ×1.10 (1.00–1.30) | ×1.38 (1.16–1.63) | ×1.35 (1.22–1.63) | ×1.64 (1.39–1.96) |
| +4 °C (3 runs) | ×1.14 (1.10–1.19) | ×1.61 (1.24–1.63) | ×1.51 (1.45–1.51) | ×1.92 (1.53–1.93) |
| 2041–70, middle / high | ×1.06 / ×1.06 | ×1.18 / ×1.27 | ×1.18 / ×1.26 | ×1.29 / ×1.46 |
| 2071–2100, middle / high | ×1.09 / ×1.30 | ×1.25 / ×1.67 | ×1.24 / ×1.63 | ×1.42 / ×2.00 |

**Model agreement** (at least 5 of 6 models on the same side):
- **Constrained model:** in every window and both measures.
- **Free model, whole year:** in every window.
- **Free model, fire season:** **not** at +2 °C or in 2041–70 under high emissions, where only 4 of 6 agree on an increase.

**Fire-season ratio at +2 °C by method:**

| | QDM | Hybrid | MBCn |
|---|---|---|---|
| Temperature free | ×0.97 | ×1.04 | ×1.07 |
| Temperature constrained | ×1.14 | ×1.15 | ×1.19 |

- **In plain words:** for today's fire season, the free model at +2 °C shows almost no change, and the models don't agree on its sign. Over the whole year, both fire models show an increase.
- **Not quite monotone.** The constrained fire-season ratio is ×1.16 at +1.5 °C and ×1.15 at +2 °C. Each warming level uses a different 20-year window per model, so this is within year-to-year noise [Likely]. The whole-year ratio rises steadily.

### By place (hybrid)
- **Constrained model:** models agree on an increase in 66–100 % of cells, depending on the window (50 % in 2041–70 under middle emissions).
- **Free model:** agreement is weak, 20–79 % of cells. At +2 °C the median is a decrease in 35 % of cells (`cell_agreement.csv.gz`).
- **In plain words:** in the Southeast the free model's fire-season answer is "small and uncertain" in most places until late century under high emissions.

### Where the spread comes from (hybrid, share of variance in the log fire-season ratio)
| Window | Climate model | Fire model | Scenario | Interactions and natural variability |
|---|---|---|---|---|
| +2 °C | **39 %** | 27 % | (0 %) | 33 % |
| 2041–70 | 14 % | **33 %** | 2 % | 51 % |
| 2071–2100 | **32 %** | 27 % | 28 % | 12 % |

- **The last column is mostly natural variability** (audit finding 6.4):
  - most of it is climate model × scenario: 43 of the 51 points in 2041–70, and 21 of the 33 at +2 °C;
  - at a fixed warming level, a climate model's two scenario runs are largely two independent samples of 20 years of weather;
  - fire models disagreeing differently by climate model (climate model × fire model) is only 6–11 points.
- **The climate model's share includes some of that luck too,** so "which climate model you use" overstates how much a better model choice could narrow the range.

### Time of emergence (fire-season risk)
Definition: the 21-year rolling average rises above the 1993–2020 average by at least one year-to-year standard deviation and stays there through 2090 (S/N ≥ 1). At S/N = 1 about half of individual years still fall inside today's normal range; S/N ≥ 2 is the stricter test.

| Share of cells emerged by 2090, high emissions | Hybrid | QDM | MBCn |
|---|---|---|---|
| Temperature free, S/N ≥ 1 | 10 % | 5 % | 16 % |
| Temperature constrained, S/N ≥ 1 | 48 % | 35 % | 64 % |
| **Stricter S/N ≥ 2, free / constrained** | **1 % / 3 %** | 1 % / 3 % | 1 % / 4 % |

- **Late or not at all.** By 2050 at most 0.3 % of cells emerge, in any method or scenario. Under middle emissions at most 2 % emerge by 2090.
- **Weighted by today's risk:** 8 % (free) and 44 % (constrained) of baseline expected starts are in cells that emerge by 2090 under high emissions (S/N ≥ 1).
- **Where first** [Likely; rough zones, constrained model, high emissions]:
  - the far south emerges first: south Florida (nearly all cells, median around the 2060s) and the Louisiana/Gulf coast west of 89° W;
  - the northern band (33–37° N) emerges least, about a third of cells, around 2080–2084 (zone figures from the v1 tables; the 1993 baseline moves the totals by about 3 points).
- **No cell shows a lasting decrease.**
- **Why so much later than California** [Guessing; not tested]: Southeast fire-season risk swings more from year to year relative to its change (wet and dry springs), so a change of similar size takes longer to clear the noise.

### Simultaneous extreme fire weather (`STRAIN_INDEX.md` §8)
**Validated for Feb–Apr and Oct–Nov only** (audit finding 6.1). In those months the index tracks the number of large fires burning at once (rank correlation 0.43–0.47 on 2015–2024). In May–September the same test gives only 0.19–0.20, a weak link, although large fires are just as common then (about 1.5 burning per day). That check was made after the results were seen, so it doesn't change the pre-stated verdict, but it limits what the verdict covers. **Most of the projected increase falls in May–September**, outside the validated months.

High days per year, baseline about 19, hybrid median (range over models), expected-starts weighting:
- **+2 °C:** +5 (free, −5 to +7) and +10 (constrained, 0 to +19).
- **Late century, high emissions:** +27 (+6 to +58) and +46 (+14 to +79). Of these, 19 and 27 days fall in May–September.
- **Agreement:** with the main (expected-starts) weighting, at least 5 of 6 models agree on an increase in every window. With the acres or duration weightings, agreement drops to 3 of 6 in some windows.

| Change by method, +2 °C | QDM | Hybrid | MBCn |
|---|---|---|---|
| Free | +3.1 | +4.8 | +5.5 |
| Constrained | +8.5 | +10.4 | +12.6 |

### Caveats on the hybrid (audit finding 6.6)
- **The realism check (D) could hardly fail as run.** On the stage-1 baseline, all three methods scored 0 of 12 flags. On the projected runs (5b test 6.3) the hybrid has **2 of 12**, exactly at the limit (QDM 1, MBCn 4). Both are short core seasons: MRI-ESM2-0 (temperature free) and MIROC6 (constrained).
- **Summer persistence.** The persistence checks passed automatically, because MBCn showed no loss in the fire season, so they never tested summer. In summer the hybrid lowers day-to-day VPD persistence by up to 0.05 against QDM, which matched gridMET (0.79 vs 0.78). Summer is where much of the projected change falls.
- **In-sample.** All checks used 1992–2014, the years the correction was fitted on. The heat–dry-air check was close to certain to pass by construction.
- **"Closest to observed risk" holds for the free model only.** Distance from gridMET-driven risk: free model, hybrid 0.086 vs QDM 0.122; constrained model, QDM is closer (0.080 vs hybrid 0.110). In 4 of 6 models the hybrid's historical clustering of extreme cells is below gridMET's, where QDM tends to overshoot.
