# Milestone 6: rain-preserving MBCn hybrid for the Southeast (design, before any run)

Written 2026-11-18, before any hybrid code or download. To be design-checked (`docs/audits/INSTRUCTIONS.md`: a new method, and a > 5 GB download). Owner decision B (2026-11-15). Context: `docs/STRAIN_INDEX.md` §8 (problem 3) and `docs/PROJECTIONS.md` (problem 6).

## Why
Two bias corrections were used in Milestone 5a. Each is wrong in a different way that matters for the Southeast strain index:
- **QDM** (per variable, keeps the climate model's day order):
  - **Keeps:** rain persistence, dry spells and spatial clustering.
  - **Gets wrong:** the heat–dry-air link stays at the climate models' 0.13–0.37, against 0.73 observed (Milestone 2 `dependence_check.csv`).
- **MBCn** (Cannon 2018; `src/wildfire/mbcn.py`):
  - **Restores:** the joint distribution, links included.
  - **Gets wrong:** its final step reassigns *every* variable's values, rain included, among the days of a calendar month in each cell. That shortens dry spells and rain persistence, and loosens the clustering of extremes: on the Southeast's 99th-percentile day, about 830 cells are extreme at once vs about 1,045 in gridMET (`clustering_check.csv`). Its 1992–2014 Southeast risk is 13–20 % low, and its strain season length is flagged in 4 of 12 realism comparisons vs 1 of 12 for QDM (`milestone5b_v1/realism.csv`).
- **The pre-stated 5b rule** (`docs/analysis/m5b_rules.md`) fired: MBCn's projected increase in high-strain days is 26–110 % above QDM's.

## The method (H1, primary)
For each grid cell, calendar month and block (the historical run 1991–2014, and the future blocks 2015–2044, 2045–2074, 2075–2100, as in 5a):
1. **Start from QDM.** All variables are QDM-corrected, as in 5a.
2. **Rain is never changed.** It keeps QDM's values *and* QDM's day order. Each day is labelled **wet** (QDM rain ≥ 1 mm, the dry-streak threshold) or **dry**.
3. **MBCn runs separately in the wet group and the dry group,** on the remaining variables: `tmax`, `tmin`, `vpd`, `wind`.
   - It uses the same code (random rotations, additive QDM in rotated space, 20 iterations, `jitter_zeros` not needed: no ratio variable with zeros remains).
   - Observed targets come from gridMET's wet or dry days of the same cell and month.
4. **Final shuffle within each group only.** The QDM values of each of the four variables are reassigned among the *wet* days, or among the *dry* days, in MBCn's rank order.
   - So each variable keeps QDM's values within each wet/dry group, and only which day gets which value changes.
   - Rain, dry spells and wet-day frequency are exactly QDM's.
5. **Small groups:** when a group has fewer than 30 days in any of observed, historical or block, it is left as QDM, and the count is reported.
   - Southeast wet days are about 25–35 % of days [Guessing], i.e. several hundred per cell-month-block over 24–30 years.
6. **Everything downstream is unchanged:** features, both fire models, the same scoring. The result is saved as a new method `hybrid` in new versioned files (`milestone6_v1`); 5a's files are not touched.

**What H1 still can't do** [Likely]:
- The within-group shuffle still reorders heat, dry air and wind among days, so **heatwave persistence and spatial clustering of heat** may still loosen, though less than under MBCn, because rain no longer moves.
- It also assumes the wet-day and dry-day links are the same in the future as in 1991–2014 (stationarity), as MBCn does.

**Fallback, H2** (only if H1 fails check C below, and only after telling the owner): R2D2-style reordering (Vrac & Thao 2020, *GMD* 13:5367). Keep QDM's day order for one pivot variable (`tmax`) *and* rain, and impose MBCn's links on the others by rank coupling. Not designed in detail here.

## Pass/fail checks, fixed before running
Southeast, 1992–2014, every one of the 6 climate models' historical runs vs gridMET (same days, same cells). The fire model is the temperature-free primary unless stated.

| Check | Statistic | Pass if |
|---|---|---|
| **A. Rain kept** | Rain arrays identical to QDM; dry-streak length distribution (mean, p95) identical | Exactly equal (also a unit test) |
| **B. Heat–dry-air link restored** | Median over cells of the fire-season Spearman correlation of daily `tmax` and `vpd`; gap = gridMET minus QDM | Hybrid closes **≥ 50 % of the gap** in at least 5 of 6 models |
| **C. Clustering of extremes kept** | Cells extreme at once on the 99th-percentile day (`clustering_check` statistic) | Median over models of \|log(hybrid / gridMET)\| ≤ QDM's + 0.05 |
| **D. Strain realism** | 5b test 6.3 (core season length, longest run, share of days with ≥ 25 % / ≥ 50 % of PSAs extreme), both fire models | Flagged in ≤ 2 of 12 model × version comparisons |
| E. Risk level (reported, not pass/fail) | 5a historical check statistics vs gridMET, and the noise floor | Reported next to QDM's and MBCn's |

**What happens:**
- **A–D all pass:** the hybrid becomes the **Southeast's main input** for risk and strain. QDM and MBCn stay as sensitivity rows.
- **A, B and D pass but C fails:** the hybrid is shown as a third method alongside QDM and MBCn, QDM stays main, and the agent asks the owner whether to try H2.
- **B fails:** no hybrid. QDM stays main, and Southeast results stay QDM and MBCn side by side, as now.
- **A fails:** a bug. Fix it and rerun; it is not a result.

These checks use 1992–2014 only. Future projections are run only after the checks are evaluated and recorded.

## Tests (synthetic data, before real data)
- Rain is identical before and after; wet/dry labels are unchanged.
- Within each group, each variable's sorted values equal QDM's.
- On a synthetic cell where the "model" links two variables at 0.2 and the "observed" at 0.8, the hybrid's link within dry days moves toward 0.8.
- Groups under 30 days are left untouched and counted.

## Cost
- **Download:** Southeast NEX-GDDP historical and ssp245/ssp585 for 6 models, about 13 GB (the 5a re-pull took 12 minutes). Milestone 6 has downloaded nothing else, so this is within the 20 GB budget.
- **Compute** [Likely]:
  - checks A–E: about 1–2 h (historical runs only);
  - full Southeast projections with the hybrid: about 6–8 h (5a's Southeast MBCn scoring scale), then the 5b strain index (minutes).
- **Disk:** about 13 GB raw plus about 3.1 GB of hybrid risk files. The raw files are deleted after the run.
