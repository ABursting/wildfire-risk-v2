# Handoff for the next session

*Kept current by the agent after every meaningful step, so it's valid whenever a session ends. Last updated: 2026-11-04 04:00 UTC.*

## Prompt to paste into the next session
> Repo `ABursting/wildfire-risk-v2`. Read `CLAUDE.md`, `PLAN.md`, `docs/NEXT_SESSION.md` (this file), `docs/MODEL.md`, `docs/FEATURES.md`, every audit report listed in `docs/audits/README.md` (currently `docs/audits/2026-11-03_milestones-1a-2/report.md` and `docs/audits/2026-11-04_milestone-3/report.md`), the findings tracker `docs/audits/findings.md` (its "Planned (M4)" rows are Milestone 4 work), and the latest entries in `docs/CHANGELOG.md` and `docs/AI_PROCESS.md` first. If the Milestone 3 PR (branch `milestone-3-labels-model`) is merged, start **Milestone 4** (validation and interpretation) on a new branch `milestone-4-validation`, following `PLAN.md`. Otherwise, ask me whether it's been reviewed. Do the "Setup on a new machine" steps if the data isn't on disk. Follow my response preferences: lead with problems, tag confidence, plain English for every step.

## Where things stand
- **Milestones 0, 1a, 1 and 2:** merged into `main`.
- **Milestone 3:** complete on branch `milestone-3-labels-model`; PR #4 open for owner review. It was revised after the second independent audit (`docs/audits/2026-11-04_milestone-3/`). Every audit finding's status is in `docs/audits/findings.md`.
- **Current results:** `data/published/<region>/milestone3/` (California `milestone3_v3`, Southeast `milestone3_v2`). Test 2020–2024:

  | Region | Model ROC (all / fire season) | Strongest benchmark | Log-likelihood skill vs climatology |
  |---|---|---|---|
  | CA | 0.877 / 0.797 | 0.835 / 0.743 | +3.6 % |
  | SE | 0.908 / 0.893 | 0.866 / 0.843 | +8.7 % |

  The model wins the fire season in 10 of 10 held-out years in both regions.
- **Owner decisions so far:**
  - **primary model:** gradient boosting;
  - **F:** temperature unconstrained;
  - **G:** raw scores for projections and percentiles;
  - **H:** weather after discovery for the size stage (M4), plus a lightning cross-check;
  - **I:** MBCn for the SE in M5.
- **Owner decision J (decided):** carry both temperature versions (constrained and free) into Milestone 5 and report a range (`model.train_temperature_constrained_variant: true` for the M5 refit). Warming response for +2 °C with VPD ×1.13: CA ×1.21–1.37, SE ×1.05–1.29 (`warming_test.csv`).
- **Model files:** `models/<region>/milestone3_v<N>.joblib` (gitignored, so lost with the container). Recreate with `python scripts/train.py --region california southeast`: about 10 min CA, about 25 min SE.

## Next: Milestone 4 (from `PLAN.md`)
- **Spatial-block cross-validation:** in addition to the temporal split.
- **Interpretation:** permutation importance and SHAP; check effect directions are physical.
- **Comparison:** California vs Southeast (which drivers matter where).
- **Carry over from Milestone 3 (see `PLAN.md`):**
  - weather after discovery for the size stage (decision H);
  - a green-up (GSI) input for the SE;
  - grouped importance and ALE for interpretation;
  - recalibration for drift.

## Setup on a new machine (e.g. the owner's computer)
1. **Code:** clone the repo (or Pull in GitHub Desktop) and check out the branch. Then:
   ```bash
   pip install -e .
   pip install -r requirements-lock.txt
   ```
   Python 3.11+ (the versions were locked on 3.13).
2. **Hugging Face token:** create one at huggingface.co with *write* access to `ABurstin/wildfire-risk-v2-data`, then:
   ```bash
   export HF_TOKEN=hf_...
   ```
   Never commit it. Cloud sessions get it through a proxy network secret instead.
3. **Restore raw data** (~20.6 GB; needs ~30 GB free disk):
   ```bash
   python scripts/download.py --region california southeast --pull --no-download --no-audit
   ```
4. **Rebuild features** (~10 min):
   ```bash
   python scripts/features.py --region california southeast --steps gridmet
   ```
5. **Rebuild models** if needed (~35 min):
   ```bash
   python scripts/train.py --region california southeast
   ```
6. **Check:**
   ```bash
   pytest
   ```
   All tests should pass (68 as of Milestone 3).

## Owner decisions to respect (details in `docs/AI_PROCESS.md`)
- **A–E (after audit 1):**
  - vegetation (LANDFIRE) and relative-to-normal inputs;
  - fire-size stage;
  - strong benchmarks;
  - the strain index counts GACCs / Predictive Service Areas;
  - results by global warming level.
- **Primary model:** gradient boosting (`hgb_main`).
- **F:** temperature unconstrained. Dryness, wind, dry-streak and rain constraints stay.
- **G:** projections and strain-index percentiles use **raw** model scores; calibration is only for present-day probabilities.
- **H:** the fire-size stage gets weather from the days *after* discovery (Milestone 4), plus a lightning-only cross-check (done).
- **I:** MBCn for the Southeast in Milestone 5.
- **J:** carry both the temperature-free and temperature-constrained models into Milestone 5 and report a range (`model.train_temperature_constrained_variant: true` for the refit).

## Gotchas learned so far
- **Memory:** run regions one at a time; two at once ran out of memory with 15 GB.
- **Hugging Face uploads through a proxy** answer 502 even when they succeed. `storage.push` handles this; don't switch back to `upload_folder`.
- **Outputs are versioned** (`_v<N>`) and never overwritten silently.
- **Never choose settings by looking at the test years** (2020–2024). Use validation years (2015–2019), splitting them if a calibrator is involved, and write the selection rule down *before* running (see `scripts/select_calibration.py`).
- **New audits:** when the owner asks for one, follow `docs/audits/README.md`. Save the report and the reviewer's scripts in a new dated folder, and add its findings to `docs/audits/findings.md`.
- **Score with the fast bootstrap:** `evaluate.year_bootstrap` already subsamples negatives. Full-size bootstraps take hours.
- **Owner decisions** go in `docs/AI_PROCESS.md`. Each milestone ends in a PR the owner reviews; agents don't merge unless the owner explicitly pre-approves that specific merge.
- **Planned for Milestone 5, not now:** MBCn check (trigger in `PLAN.md`); per-cell novelty; changes relative to each model's own historical run; global-warming-level framing.
