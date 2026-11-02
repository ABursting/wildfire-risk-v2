# Instructions for coding agents

Read `PLAN.md` first and work only on the milestone you were assigned. `legacy/HANDOFF_v1.md` explains the v1 project and its known bugs; don't repeat them. `docs/LITERATURE_REVIEW.md` holds the cited best practices and innovation ideas the methods should follow.

## About the project owner
An applied-math / climate-studies student with limited hands-on coding experience who directs the project and makes the scientific decisions. In every PR and summary, explain what each step does and why in plain English, alongside the technical output. Don't assume they'll read the code.

## Working agreements
- **Audit every step.** After producing any dataset, print and include in the PR: shapes, time range, NaN %, min / median / max per variable, and units. "It ran" is not "it worked".
- **Never trust a near-perfect score.** If ROC-AUC > 0.95, check for label leakage before reporting it.
- **Core logic lives in `src/wildfire/`**, with thin entry points in `scripts/`. Notebooks are for exploration and figures only.
- **Everything is driven by `config/`.** No hard-coded paths, years, or bounding boxes. Every stage takes `--region`.
- **Outputs are versioned and never overwritten silently.** Write new filenames, and close datasets before writing.
- **Store durations as float days** with `units="days"` (v1 lost `dry_streak` to `timedelta64[ns]`).
- Add tests for new functions; `pytest` must pass before opening a PR.
- **Data budget:** stop and report before downloading more than 20 GB in total. Subset to the region immediately and never keep global files.
- Never commit data, models, or credentials (see `.gitignore`).
- Append decisions and mistakes caught to `docs/AI_PROCESS.md` (agent side), but leave the owner's decisions for them to confirm.
- **Keep `docs/CHANGELOG.md` current.** Any change to objectives, scope, data sources, methods or process gets a dated entry at the top (what changed, why, who decided). Each milestone PR adds an entry summarizing what the milestone changed and learned.
- Work on a branch named `milestone-N-<short-name>` and finish with a PR to `main`.
