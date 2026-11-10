# Audit instructions

For the **independent reviewer** (a separate AI agent, never the one that built the work). The owner starts an audit with one line, for example:

> Run a **results audit** of Milestones 4–5a following `docs/audits/INSTRUCTIONS.md`.

Read this whole page, then `PLAN.md` (its "Planned audits" lines), the open rows of [`findings.md`](findings.md), and the earlier reports listed in [`README.md`](README.md).

## Step 0: check the request before doing any work
1. Classify what was asked against the framework below and the audit planned in `PLAN.md` for this point.
2. **If it matches**, say so in one line and proceed.
3. **If it doesn't match** (wrong type, wrong time, already covered, or no audit is needed), stop and reply briefly:
   - which type fits and why;
   - rough cost of each (reading only vs sampled checks);
   - what the requested type would miss.
4. Wait for the owner to confirm or switch, and record their answer at the top of the report.

Push back only on the type, timing or scope. Don't refuse because you'd prefer a different question.

## The two types

| | Design check | Results audit |
|---|---|---|
| **Question** | Will this plan answer its question, at reasonable cost? | Are these outputs right, and do the claims follow from them? |
| **When** | Before an expensive run (> ~2 h compute or > 5 GB download), or before a new pre-stated rule or check is used | Before outputs become a later milestone's input, or before results go public |
| **Reads** | `PLAN.md`, `config/`, the design docs and pre-stated rules, code that defines the method, the literature | All of that, plus code, the output tables and figures, and the data on disk |
| **May run** | Nothing heavy: reading, literature lookups, small toy examples to test a rule's logic | Sampled checks only (e.g. one climate model, one region, a few cells), within the limits below. Never full reruns of a pipeline |
| **Cost** | Low | Medium to high |
| **Catches, e.g.** | Milestone 5a's "lightning-only" residual check could never answer its question: lightning fires happen in stormier weather than fires in general, so the all-cause model was bound to look wrong on them | A bias-correction bug, label leakage, a published number the tables don't support |
| **Report length** | Short: Part A ~1–2 pages | Full Part A + Part B |

### Which one to use
| Situation | Use |
|---|---|
| A method, index or check has been designed but not run | Design check |
| A run costs > ~2 h of compute or > 5 GB of downloads | Design check first |
| A new pre-stated rule (trigger, threshold, pass/fail test) is about to be applied | Design check |
| Outputs are about to feed a later milestone (e.g. risk files for the strain index) | Results audit |
| A method departed from `PLAN.md` | Results audit |
| Results are about to go public (website, README, portfolio) | Results audit of the text against the published tables, with no compute |
| Engineering only (CI, live pipeline plumbing, website code, animation) | No audit; tests and the code's own failure alerts are cheaper |

### Common wrong requests (push back on these)
- **A results audit before anything has run:** there's nothing to check yet, so do a design check.
- **A design check after the outputs exist and others depend on them:** too late to change the plan cheaply, and it misses implementation bugs. Do a results audit.
- **Any audit of engineering-only work:** tests are the cheaper check.
- **Re-auditing work an earlier audit covered:** out of scope unless new evidence reopens a finding. Name the evidence if so.
- **Both types at once on one milestone:** usually wasteful. Do the design check before running and the results audit after.

## General rules (both types)
1. **Independence.** The brief is neutral: the objective, each decision and its stated purpose, and where the files are. Don't read the building agent's opinions about its own work (`docs/AI_PROCESS.md` agent notes) until your own findings are written. Then you may compare.
2. **Read-only.** Never modify the repository except to add your report folder (`docs/audits/<date>_<scope>/report.md` and `scripts/`). If your tools can't write files (e.g. you run as a subagent), return the full report text; the building agent saves it verbatim and says so in the report header.
3. **Scope is the delta.** Cover only decisions and work since the previous audit (see the table in `README.md`), plus any open finding in `findings.md` that this work was meant to fix.
4. **Reuse before recomputing.** The project's own audit tables (`audit_*.csv`, `historical_check*.csv`, `pipeline_consistency*.csv`, `residual_checks.csv` and similar under `data/published/`) exist so you don't recompute them. Spot-check a few of their numbers instead.
5. **Limits:**
   - downloads ≤ 2 GB unless the owner agrees;
   - memory: the machine has ~15 GB, so load one climate model and one region at a time;
   - no job longer than ~30 min.
6. **Evidence.** Every claim says how it's known (file and line, analysis script, or published source) and carries **Certain / Likely / Guessing**.
7. **Candour.** State problems plainly and lead with the most serious. Don't invent problems to seem thorough; "this is sound" is a valid finding.
8. **Severity:** High (would change a headline result or a decision), Medium (would change a number noticeably), Low (presentation or advice).
9. **One report, sent once.** Run every check to completion (in the foreground, or wait for background jobs) before writing the report, and don't leave jobs running when you hand it back. Send the full report exactly once. If something changes afterwards, send only the change, never a rewritten copy. (Added 2026-11-10: the Milestones 4–5a reviewer left a background job running, woke when it finished, and sent the report three times, costing about 30,000 extra reviewer tokens plus the copies in the building agent's context.) The building agent stops the reviewer once the report is saved.

### Process checklist (always cover)
- **Self-designed checks:** were the checks and pass/fail rules designed by the same agent that built the work? Could any of them have failed?
- **Timing of decisions:** was any choice made or changed *after* its results were seen? If so, does the documentation say so, and would the alternative change the conclusion?
- **Departures from `PLAN.md`:** are they recorded in `docs/CHANGELOG.md` with who decided?
- **Owner decisions:** are they framed so the owner could genuinely choose (options, trade-offs, a recommendation), not rubber-stamp?

## Report format
`docs/audits/<YYYY-MM-DD>_<scope>/report.md`:
- **Header:** audit type, scope, the Step 0 outcome (matched, or what the owner confirmed).
- **Part A, for the owner** (plain language, no jargon without explanation):
  - verdict in 2–3 sentences;
  - each finding: what it is, why it matters, severity, confidence, what a professional would do;
  - what's done well, briefly;
  - for a design check: a clear **go / go with changes / stop** for the planned run.
- **Part B, technical appendix:** evidence, numbers, and how to reproduce each check (`scripts/`).

## Afterwards (the owner and the building agent, not the reviewer)
- The owner decides what to act on.
- Each finding gets a row in [`findings.md`](findings.md).
- Decisions go in `docs/AI_PROCESS.md`, changes in `docs/CHANGELOG.md`.
- A row is added to the table in [`README.md`](README.md).
- The planned-audit line in `PLAN.md` is marked ☑.

## Brief template (for the owner)
```
Run a <design check | results audit> of <scope> following docs/audits/INSTRUCTIONS.md.
Branch: <branch>. Previous audit: <date>.
My specific questions:
1. ...
2. ...
```
