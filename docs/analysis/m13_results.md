# Milestone 13: do the results hold with ten climate models instead of six?

*Written 2026-12-30. Rules: `m13_model_selection.md` (fixed 2026-12-25, before any download). Screening: `m13_screening_results.md`. Corrected the same day after an independent results audit (`docs/audits/2026-12-30_milestone-13-results/`), which recomputed the numbers and confirmed the conclusion.*

Added: NorESM2-MM, CNRM-ESM2-1, GFDL-CM4, TaiESM1. The fire model was not retrained. Confidence tags as elsewhere: **[Certain]** = read directly from the outputs.

## Problems first
1. **The Southeast fire-season result for the temperature-free model is still unsettled** [Certain]. At +2 °C it shows little change (median ×1.04, range ×0.85–1.13). Seven of ten models show an increase, short of the 80 % agreement line (4 of 6 before).
   - **The count depends on the weather correction:** 4 of 10 with QDM, 7 with the hybrid (the main method), 9 with MBCn.
   - **Most of the changes are within natural variability** [Likely; the reviewer's approximation of the IPCC noise test]: only 3 of the 20 runs exceed it, and one of those points down.
   - **Coin flips** would put 7 or more of 10 up 17 % of the time.
   - **Other periods:** at +1.5 °C agreement was lost (5 of 6 before, 7 of 10 now). In 2041–70 it only just reaches the line (8 of 10). Leaving out NorESM2-MM breaks that in both scenarios, and leaving out TaiESM1 breaks it under high emissions.
   - **The clearer Southeast signal is the whole-year risk:** 9 of 10 up at +2 °C even in this model (median ×1.15). The constrained model shows an increase in all ten, in the fire season too.
2. **"Same as before" is weaker than it sounds.** The comparison test misses moderate differences: a shift as large as the typical gap between models would be found only about 40 % of the time (design check). Its correct reading is "we can't tell the old six apart from the choice of models".
3. **TaiESM1 is a strong outlier under high emissions, and not only late in the century** [Certain].

   | Southeast, 2041–70, high emissions (free / constrained) | Highest of the old six | TaiESM1 |
   |---|---|---|
   | Whole-year risk | ×1.32 / ×1.55 | ×1.86 / ×2.19 |
   | Extra high-strain days per year | +18 / +37 | +38 / +58 |

   - **Late in the century** it is above all six older models in both regions (constrained: California fire season ×2.37 against ×2.14; Southeast whole year ×2.80 against ×2.37).
   - **It looks like the model's own climate, not a processing fault** [Likely]: its raw files show summers getting much hotter and drier together, and the audit traced a sample from raw file to risk. It passed the screen, so it stays.
   - **Its Southeast files hold some impossible heat:** 449 cell-days above the world record of 56.7 °C, up to 61.8 °C (180 cell-days in California). The project's rule keeps and counts such values. They are far too few to move an average.
   - **Effect on medians:** without it the 2041–70 whole-year medians above move by about 1 %. The late-century ones move more: ×1.68 to ×1.60 (free) and ×2.03 to ×1.92 (constrained).
4. **The ten aren't ten independent opinions.** NorESM2-MM and TaiESM1 share most of their atmosphere code. CNRM-ESM2-1's family does less well on fire weather in Gallo et al. (2023). The added set was also expected to lean towards slower warming, because the two removed models were fast ones.
5. **+4 °C rests on 6 models** (3 before). No old-versus-new verdict is possible there.

## The answer
**The headline results hold** [Certain for the numbers; Likely as a conclusion]. In both regions and for both fire models, none of the risk ratios or the high-strain-day counts of the original six stands out from other groups of six drawn from the ten (main weather correction in each region).

Control: the original six, taken alone from the new run, reproduce every published median, range and emergence share (`check_old_six.csv`, differences at rounding level). So every change below comes from the added models, not from the code.

### Risk ratios (median over models, range in brackets)
| | Fire model | Six models (published) | Ten models | Models pointing up |
|---|---|---|---|---|
| **California, fire season, +2 °C** | free | ×1.19 (1.09–1.24) | ×1.19 (1.09–1.24) | 10 of 10 |
| | constrained | ×1.32 (1.22–1.47) | ×1.34 (1.22–1.47) | 10 of 10 |
| California, fire season, 2071–2100, high emissions | free | ×1.35 (1.27–1.69) | ×1.35 (1.27–1.81) | 10 of 10 |
| | constrained | ×1.67 (1.64–2.14) | ×1.68 (1.60–2.37) | 10 of 10 |
| **Southeast, fire season, +2 °C** | free | ×1.04 (0.85–1.12) | ×1.04 (0.85–1.13) | 7 of 10: **no agreement** |
| | constrained | ×1.15 (1.03–1.32) | ×1.15 (1.03–1.32) | 10 of 10 |
| **Southeast, whole year, +2 °C** | free | ×1.14 (0.91–1.21) | ×1.15 (0.91–1.23) | 9 of 10 |
| | constrained | ×1.24 (1.06–1.41) | ×1.29 (1.06–1.41) | 10 of 10 |
| Southeast, whole year, 2071–2100, high emissions | free | ×1.67 (1.25–1.98) | ×1.68 (1.25–2.38) | 10 of 10 |
| | constrained | ×2.00 (1.46–2.37) | ×2.03 (1.46–2.80) | 10 of 10 |

- If models pointed up or down at random, 5 of 6 would agree 22 % of the time and 8 of 10 only 11 % of the time. The same 80 % line is therefore stronger evidence with ten models.
- **Largest change in a California median: +5 %** (whole year, constrained, middle emissions, 2071–2100: ×1.35 to ×1.42). In the Southeast it is +7 % (whole year, constrained, middle emissions, 2071–2100: ×1.42 to ×1.52).
- **Several Southeast fire-season medians went down:**

| Southeast, fire season | Six models | Ten models |
|---|---|---|
| +1.5 °C, free / constrained | ×1.07 / ×1.16 | ×1.04 / ×1.12 |
| +3 °C, free / constrained | ×1.10 / ×1.35 | ×1.08 / ×1.31 |
| 2071–2100, high emissions, free / constrained (quoted in the README) | ×1.30 / ×1.63 | ×1.26 / ×1.58 |

- **One near miss:** at +3 °C (Southeast fire season, constrained) the original six sit almost exactly on the edge of standing out (average 1.3658, limit 1.3660).

### Where change becomes clear (share of cells emerged by 2090, S/N ≥ 1)
Shares from six and from ten models can't be compared directly, because the count rule differs (finding 7.4). The like-for-like comparison is between the first two columns: the original six against all 210 possible groups of six, every group needing 4 of 6.

| | Fire model | Original six | Average of all groups of six (middle 90 %) | All ten: 6 of 10 / 7 of 10 needed |
|---|---|---|---|---|
| California, middle emissions | free | 23 % | 30 % (22–39 %) | 32 % / 25 % |
| | constrained | 45 % | 55 % (42–67 %) | 59 % / 47 % |
| California, high emissions | free | 61 % | 60 % (53–67 %) | 61 % / 55 % |
| | constrained | 89 % | 87 % (84–91 %) | 89 % / 85 % |
| Southeast, high emissions | free | 10 % | 11 % (6–18 %) | 10 % / 7 % |
| | constrained | 48 % | 43 % (26–62 %) | 49 % / 29 % |

- **At S/N ≥ 1 the original six don't stand out,** but the published California middle-emissions shares sit near the low end. They may be somewhat low; we can't tell this apart from the choice of models.
- **The Southeast constrained figure is fragile:** 26–62 % depending on which six models are used.
- **With the stricter S/N ≥ 2, one case does stand out:** California, constrained, middle emissions. The original six give 3 % of cells, against an average of 11 % for groups of six (middle 90 %: 4–19 %), so the six-model figure is probably low [Likely]. With this many comparisons some stand out by chance.
- Under high emissions the stricter test shows no difference (original six against the average group: California 28 % / 29 % free and 53 % / 53 % constrained; Southeast 1 % / 1 % and 3 % / 4 %).
- Still no cell shows a lasting decrease in either region.

### Days of simultaneous extreme fire weather (change in days per year)
| | Fire model | Six (published) | Ten |
|---|---|---|---|
| California, +2 °C | free / constrained | +17 / +25 | +16 / +25 |
| California, 2071–2100, high emissions | free / constrained | +33 / +59 | +30 / +56 |
| Southeast, +2 °C | free / constrained | +5 / +10 | +6 / +13 |
| Southeast, 2071–2100, high emissions | free / constrained | +27 / +46 | +27 / +48 |

Known limits are unchanged: not validated in California, and validated only for Feb–Apr and Oct–Nov in the Southeast.

**The one measure where the old six do stand out: the length of the core season,** in the acres-, duration- and count-weighted sensitivity versions only. The six gave shorter lengthening than most groups of six: 4 of 84 comparisons in California and 9 of 84 in the Southeast, all in the same direction. About 8 of 84 would stand out by chance at this 90 % level, though these comparisons overlap, so this is weak evidence [Likely]. The main (expected-starts) version of season length doesn't stand out anywhere. In California, 3 comparisons of the longest run of high days at +3 °C (temperature free) also stand out, one of them in the main version. They are only just past the limit and in the opposite direction.

### Where the spread comes from
In California little changes: at +2 °C the fire model is still the largest single source (41 %, 40 % before), and by date the climate model is (41–42 %). In the Southeast at +2 °C the climate model is still the largest (41 %, 39 % before), but for 2071–2100 the largest source changes from the climate model (32 % before, 26 % now) to the fire model (27 % before, 32 % now).

## Leaving models out
- **Without NorESM2-MM or TaiESM1:** risk medians move by at most 4 % (fire season) and 5 % (whole year). No agreement verdict changes except the Southeast 2041–70 one in problem 1.
- **California season length without GFDL-CM4** (flagged once in the screen): the core season at +2 °C grows by 10 days (free) and 19 days (constrained), against 9 and 19 with it. Risk medians move by at most 4 %. The flag didn't matter.
- **The strain check on 1992–2014** flags GFDL-CM4 once per region for core-season length (California QDM, the main method; Southeast MBCn, a sensitivity).

## What this means for the project
- The published six-model numbers don't need correcting. Moving to ten makes the agreement statements stronger, most clearly for California.
- The Southeast message should lead with whole-year risk, where the increase is clearer. For its present fire season, the temperature-free model shows little or no clear change at +2 °C, and more climate models didn't settle it. The gap between the two fire models remains, and more climate models can't close it.
- Whether the README and website move to ten models is the owner's decision. Moving would change the README's Southeast late-century pair, among others.

## Data audit
- **Downloads:** 18.91 GB for the milestone (stop at 20 GB). All 6,880 future files passed: 2015–2100 complete, expected units, the same share of empty cells in every file (`futures_audit_v1/`).
- **Daily risk files:** 80 files, 1991–2100, 1.21 % missing in California and 1.26 % in the Southeast (days before the first full wet season, plus one Southeast cell with no data). All are in the private dataset, confirmed by checksum.
- **Values masked or clipped:** at most 240 impossible temperature values and 40 impossible rain values per run, out of tens of millions. Humidity above 100 % was clipped in at most 16,000 values per run (`cleaning_counts.csv`).
- **Historical check:** the usual small gaps against observed-weather risk (`historical_check.csv`). In the Southeast the hybrid is the closest of the three methods for the free model, as before.

Tables: `data/published/<region>/milestone13/milestone13_v1/` (`headline_comparison.csv` holds all rows). Made by `scripts/ensemble.py` and `scripts/compare_ensembles.py`, both with `--profile milestone13`.
