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
- **Data budget** (owner, 2026-12-25): no hard limit; around 80 GB for the whole project, more if needed. Still stop and report before one milestone downloads more than 20 GB. Subset to the region immediately and never keep global files. Delete raw files once they aren't needed, but keep them if there's a decent chance of needing them again.
- Never commit data, models, or credentials (see `.gitignore`).
- Append decisions and mistakes caught to `docs/AI_PROCESS.md` (agent side), but leave the owner's decisions for them to confirm.
- **Defer wording-only decisions.** Choices about how findings are worded or displayed that nothing else depends on go in `docs/PRESENTATION_BACKLOG.md`, to be settled together once model development is final (owner, 2026-11-23). Anything that changes numbers or methods is not deferred.
- **Keep `docs/CHANGELOG.md` current.** Any change to objectives, scope, data sources, methods or process gets a dated entry at the top (what changed, why, who decided). Each milestone PR adds an entry summarizing what the milestone changed and learned.
- Work on a branch named `milestone-N-<short-name>` and finish with a PR to `main`.

## Private decision log (started 2026-11-06)
The owner keeps a private decision log, outside this repository, of **their own** decisions: moments where they questioned or overruled an agent's recommendation, or proposed a design of their own, and acted on it. It must hold the full technical story and point to the exact project state.

- **Where:** only in the private Hugging Face dataset (`storage.hf_repo`), at `private_notes/STORY_LOG.md`.
  - **Never** commit it, quote it, or summarize it in this repository, its PRs or its public docs. The repository will be made public.
  - The public docs record only the decisions themselves (`docs/AI_PROCESS.md`), not the story.
- **Tools:**
  - `python scripts/story_log.py pull` downloads it to `private/STORY_LOG.md` (git-ignored).
  - Edit it there, then `python scripts/story_log.py push -m "..."`.
  - `tests/test_storylog.py` fails if any story-log file is tracked by git.
- **Your job in every session:**
  - When the owner critiques a recommendation and changes course, or proposes their own method, design or decision, say so briefly. Example: "This could go in your decision log: <one line>. Log it?"
  - Write an entry only after the owner agrees. Don't nominate routine approvals of your own recommendations.
- **Entry format** (dense, technical, self-contained):
  - title and date;
  - one-paragraph summary;
  - context (milestone, the problem);
  - what the agent proposed and why;
  - the owner's critique, in their words where possible;
  - the evidence that settled it (numbers, with sources);
  - alternatives considered;
  - the final decision, and who contributed what;
  - consequences and open risks;
  - a short summary (situation, task, action, result).
- **Anchors**, so the story can be traced later:
  - PR URL; commit SHAs (full, with GitHub links `https://github.com/ABursting/wildfire-risk-v2/commit/<sha>`);
  - permalinks to the relevant files at that commit (`.../blob/<sha>/<path>`);
  - the decision letter in `docs/AI_PROCESS.md`;
  - the session link from the commit trailer.
  - Write the entry after the commit that implements the decision is pushed, so the SHAs are final. If the decision changes later, add a dated update to the entry; don't rewrite it.
