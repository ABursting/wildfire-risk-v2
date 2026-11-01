# How this project was built with AI

This log records how the work was divided: what I decided, what the AI agents built, and where I (or a review step) caught the agents' mistakes. It's kept up to date with each milestone.

## Roles
- **Me (project owner):** research question, region and data choices, methodological decisions, reviewing and approving every milestone.
- **AI agents:** writing code, debugging environments, running pipelines, drafting documentation. v1 used ChatGPT (pasting cells into Jupyter); v2 uses Claude Code, working in local and cloud sessions, with each milestone delivered as a reviewed pull request.

## v1 (Oct–Dec 2025): lessons that shaped v2
| What happened | Who caught it | What changed |
| --- | --- | --- |
| The two features used to build the proxy label were also model inputs (label leakage) | Me, while reviewing near-perfect scores | Dropped them in v1; replaced the proxy with observed fires in v2 |
| A file-path typo (`CMIP/CMIP`) silently limited training to 2015 only | Post-project code review | Config-driven paths and an audit after every step |
| Bias correction was applied to the baseline model but never reached the final one | Post-project code review | Pre-corrected NEX-GDDP-CMIP6 data |
| Trained models lived only in notebook memory and were lost | Data loss in 2026 | Saved models, scripts, a GitHub repo |
| Weak 2021–2050 signal in the Southeast | Me | Moved focus to California (where climate is a documented fire driver), kept the Southeast as a comparison, extended to 2100 |

## v2 decision log
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-10-30 | California primary, Southeast as a comparison run of the same pipeline | Me | Personal relevance; fire there is strongly tied to fuel aridity; a two-region comparison tests the method |
| 2026-10-30 | Switch from raw MPI-ESM1-2-HR (~100 km) to NEX-GDDP-CMIP6 (~25 km, bias-corrected) | Me, on agent recommendation | California terrain needs finer resolution; removes v1's bias-correction bugs; makes a multi-model ensemble easy |
| 2026-10-30 | gridMET as the observed reference instead of ERA5-Land | Me, on agent recommendation | Higher resolution, includes VPD and ERC (a standard fire-danger benchmark), no account needed |
| 2026-11-01 | Milestone-based plan; each milestone is a PR I review | Me | Keeps me as the decision-maker while agents run long jobs in the cloud |
