# Independent audits

Everything learned from independent reviews of this project lives here. Each audit is done by a separate AI agent acting as an impartial senior reviewer (ML for environmental risk, climate-model data, wildfire science), commissioned by the owner.

## How an audit is run
Full instructions, including the two audit types (**design check** vs **results audit**), when to use each, and the request check the reviewer does first: [`INSTRUCTIONS.md`](INSTRUCTIONS.md). Planned audits are listed in `PLAN.md` under each milestone.

In short: a separate agent gets a neutral brief, works read-only, labels every claim Certain / Likely / Guessing, covers only what changed since the previous audit, and writes a two-part report (plain language for the owner, technical appendix). The owner decides what to act on; findings are tracked in [`findings.md`](findings.md).

## Audits
| Date | Folder | Scope | Verdict | Owner decisions |
|---|---|---|---|---|
| 2026-11-03 | [`2026-11-03_milestones-1a-2/`](2026-11-03_milestones-1a-2/) | Milestones 1a–2: data choices, labels design, splits, cleaning, features, bias adjustment, subregions, storage, process | Sound overall, no leakage; 4 issues would distort projections (2 high, 2 medium) | A–E (vegetation inputs, fire-size stage, stronger benchmarks, firefighting units for the strain index, results by warming level) |
| 2026-11-04 | [`2026-11-04_milestone-3/`](2026-11-04_milestone-3/) | Decisions since the first audit: the Milestone 2 revisions and all of Milestone 3 | Careful work; the model out-ranks every benchmark in all 10 held-out years, no leakage. Size signal not captured; isotonic calibration unsuited to projections; benchmarks tilted; SE trap is seasonal | F–I (temperature unconstrained, raw scores for projections, size stage plan, MBCn for the SE); J (carry both temperature versions as a range) |

Each folder holds `report.md` (the reviewer's report: Part A plain language, Part B technical) and `scripts/` (the reviewer's own checks).
| 2026-11-10 | [`2026-11-10_milestone-5b-design/`](2026-11-10_milestone-5b-design/) | **Design check:** Milestone 5b prep (strain index, decisions M–O) and Milestone 6's model choice | 5b and M6: go with changes. Hindcast model mismatch (high), realism flag too strict, no overall "validated" rule, weights favour valley starts; M6 needs a written selection rule | Adopted all agreed changes (3.1–3.3, 3.5–3.7); P (three weightings, 3.4) |
| 2026-11-10 | [`2026-11-10_milestones-4-5a/`](2026-11-10_milestones-4-5a/) | **Results audit:** Milestones 4–5a (validation, projections, MBCn, residual checks, dry-spell test) | CA headline reproducible and holds; MBCn implementation correct. SE fire-season ratio hides a seasonal shift and the SE write-up is missing (high); MBCn weakens dry spells and clustering (medium-high); refit effect not shown | Owner decisions 2026-11-10/11 (1a, 2b, 3b, 4a+b, 5); follow-up checks on all 6 models; 4.1–4.3 fixed or decided, 4.4/4.6/4.7 documented |
| 2026-11-18 | [`2026-11-18_m6-hybrid-design/`](2026-11-18_m6-hybrid-design/) | **Design check:** Milestone 6 Southeast MBCn hybrid (`docs/analysis/m6_hybrid_design.md`) | Go with changes. Check C can't fail as written (MBCn passes it); the hybrid likely still loosens heat/VPD persistence; decision table incomplete; wet/dry contrast not corrected; stage the download | Owner confirmed all changes 2026-11-19 (5.1–5.6 fixed); checks run on all 6 models |
| 2026-11-23 | [`2026-11-23_combined-results/`](2026-11-23_combined-results/) | **Results audit:** combined results and public claims, Milestones 5b–6, README and website text | Numbers match the tables (ensemble and emergence independently recomputed). Claims overstate in places: SE strain "validated" doesn't cover May–Sep (medium-high); partial 1992 inflates SE ratios; emergence wording; spread reading; site hides SE seasonal shift | Pending owner |
