# Audit findings tracker

One row per finding. **Status** is one of:
- open
- fixed (with where)
- planned (with which milestone)
- accepted limitation (documented, not fixed)

Severity is the reviewer's own.

## Audit 1: 2026-11-03, Milestones 1a–2 ([report](2026-11-03_milestones-1a-2/report.md))
| # | Finding (plain language) | Severity | Status | Where / how |
|---|---|---|---|---|
| 1.1 | A weather-only model can learn "driest air = low risk" (today's driest air is in fuel-poor deserts); a region-pooled extrapolation check would miss it | High | **Fixed** (M2–M3) | Owner decision A: vegetation (LANDFIRE) and relative-to-normal inputs, monotonic constraints (`dataset.MONOTONIC`); per-cell novelty check (`novelty_check.csv`). M3 confirmed the trap is real: unconstrained weather-only models drop about 70 % at high VPD in both regions |
| 1.2 | The label counts fire *starts*, but the climate signal is in fire *size* | High | **Fixed** (M3) | Owner decision B: size stage P(≥ 5,000 ac \| start) in `train.size_stage`. M3 found weather explains part of California's rise in big-fire share (11–13 % predicted vs 18 % observed) |
| 1.3 | "Beat ERC" is too low a bar (month alone does as well in California) | Medium | **Fixed** (M3) | Owner decision C: climatology and ERC + climatology benchmarks; the model is judged against the strongest, including within the fire season |
| 1.4 | The odd/even split test can't validate a bias correction; the median hid models outside the noise floor; the PR overclaimed | Medium | **Fixed** (M2) | Per-model tables; relabelled a sanity check; PR #3 description corrected |
| 1.5 | Corrected models still differ in how variables move together, and in year-to-year variability | Medium | **Planned** (M5) | `dependence_check.csv` measures it. M5 reports changes relative to each model's own historical run; MBCn with a trigger (`PLAN.md`) |
| 1.6 | Subregions (pre-settlement vegetation) don't match fire behaviour or firefighting units | Medium | **Planned** (M5) | Owner decision D: the strain index counts GACCs / Predictive Service Areas; LANDFIRE kept for reporting and as model inputs |
| 1.7a | 183-day "antecedent rain" missed last winter by autumn | Low | **Fixed** (M2) | Water-year-to-date and last-completed-wet-season features |
| 1.7b | A single 300 mm/day rain cap would delete real hurricane rain | Low | **Fixed** (M2) | Per-cell cap: max(300 mm, 2 × the cell's observed record) |
| 1.7c | About 10 points of the "models too humid" VPD gap come from the formula, not the models | Low | **Fixed** (M2 docs) | `docs/FEATURES.md` corrected |
| 1.7d | Two "hot" models in the set | Low | **Planned** (M5) | Owner decision E: report by global warming level; literature review corrected |
| 1.7e | 28–35 % of fires ≥ 1,000 acres lack containment dates | Low | **Open** (M5) | Needed for strain-index validation; not yet addressed |
| 1.7f | Software versions not locked | Low | **Fixed** (M2) | `requirements-lock.txt` |
| 1.7g | Agents approved their own method choices and merged a PR | Low | **Fixed** (process) | Owner approved A–E; later PRs merged by the owner after review; decisions logged in `docs/AI_PROCESS.md` |
| 1.7h | Year-block bootstrap intervals; recalibration for drift; lagged inputs for a live model | Low (advice) | Partly fixed | Year-block bootstrap done in M3. Drift recalibration and lagged inputs are open (M8) |

## Audit 2: 2026-11-04, decisions since audit 1
*(Added when the report arrives.)*
