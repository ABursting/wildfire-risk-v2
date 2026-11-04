# Independent audits

Everything learned from independent reviews of this project lives here. Each audit is done by a separate AI agent acting as an impartial senior reviewer (ML for environmental risk, climate-model data, wildfire science), commissioned by the owner.

## How an audit is run
1. **Briefing.** The reviewer gets a neutral brief: the objective, each decision and its *stated purpose*, and where the files are. It gets none of the building agent's opinions, reasoning or known issues.
2. **Access.** It works read-only on the repository, may run its own checks on the data on disk, and may look up published practice. It has resource limits (download cap, memory).
3. **Evidence.** Every claim says how it's known (file, analysis, source), with a confidence label: Certain / Likely / Guessing. Findings must be candid, without softening, and no problems may be invented to seem thorough.
4. **Report, in two parts:**
   - Part A, for the owner: a plain-language verdict, then each limitation (what it is, why it matters, severity, what a professional would do), plus what's done well.
   - Part B: a technical appendix with the evidence.
5. **Scope.** Later audits cover only decisions made since the previous audit. They don't re-review what an earlier audit already covered.
6. **Afterwards:**
   - the owner decides what to act on;
   - each finding's status is tracked in [`findings.md`](findings.md);
   - decisions go in `docs/AI_PROCESS.md`, changes in `docs/CHANGELOG.md`.

## Audits
| Date | Folder | Scope | Verdict | Owner decisions |
|---|---|---|---|---|
| 2026-11-03 | [`2026-11-03_milestones-1a-2/`](2026-11-03_milestones-1a-2/) | Milestones 1a–2: data choices, labels design, splits, cleaning, features, bias adjustment, subregions, storage, process | Sound overall, no leakage; 4 issues would distort projections (2 high, 2 medium) | A–E (vegetation inputs, fire-size stage, stronger benchmarks, firefighting units for the strain index, results by warming level) |
| 2026-11-04 | [`2026-11-04_milestone-3/`](2026-11-04_milestone-3/) | Decisions since the first audit: the Milestone 2 revisions and all of Milestone 3 | Careful work; the model out-ranks every benchmark in all 10 held-out years, no leakage. Size signal not captured; isotonic calibration unsuited to projections; benchmarks tilted; SE trap is seasonal | F–I (temperature unconstrained, raw scores for projections, size stage plan, MBCn for the SE); J (carry both temperature versions as a range) |

Each folder holds `report.md` (the reviewer's report: Part A plain language, Part B technical) and `scripts/` (the reviewer's own checks).
