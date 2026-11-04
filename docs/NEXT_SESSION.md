# Handoff for the next session

*Kept current by the agent after every meaningful step, so it's valid whenever a session ends. Last updated: 2026-11-04 00:50 UTC.*

## Prompt to paste into the next session
> Repo `ABursting/wildfire-risk-v2`. Read `CLAUDE.md`, `PLAN.md`, `docs/NEXT_SESSION.md` (this file), `docs/MODEL.md`, `docs/FEATURES.md`, `docs/audits/2026-11-03_milestones-1a-2/report.md`, and the latest entries in `docs/CHANGELOG.md` and `docs/AI_PROCESS.md` first. If the Milestone 3 PR (branch `milestone-3-labels-model`) is merged, start **Milestone 4** (validation and interpretation) on a new branch `milestone-4-validation`, following `PLAN.md`. Otherwise, ask me about the open decision listed below. Do the "Setup on a new machine" steps if the data isn't on disk. Follow my response preferences: lead with problems, tag confidence, plain English for every step.

## Where things stand
- **Milestones 0, 1a, 1 and 2:** merged into `main`.
- **Milestone 3 (labels + baseline model):** complete on branch `milestone-3-labels-model`; PR to `main` opened for owner review. See `docs/MODEL.md`.
- **Held-out test results (2020–2024), gradient boosting:**

  | Region | ROC all days | ROC fire season | Best benchmark (all / season) |
  |---|---|---|---|
  | CA | 0.88 | 0.80 | 0.82 / 0.72 |
  | SE | 0.90 | 0.89 | 0.85 / 0.83 |

  - **No leakage flags:** nothing above 0.95.
  - **Desert trap confirmed:** unconstrained weather-only models drop about 70 % at the highest VPD; the constrained models are monotone.
  - **California over-predicts 2020–24 by about 17 %:** starts kept falling.
  - **Size stage:** ROC 0.74 (CA) and 0.85 (SE, only 27 big fires).
- **Open owner decision:** make gradient boosting (`hgb_main`) the primary model instead of the random forest. The agent recommends yes; it's best in both regions.
- **Model files:** `models/<region>/milestone3_v<N>.joblib` (gitignored, so lost with the container). Recreate with `python scripts/train.py --region california southeast`: about 10 min CA, about 25 min SE.

## Next: Milestone 4 (from `PLAN.md`)
- **Spatial-block cross-validation:** in addition to the temporal split.
- **Interpretation:** permutation importance and SHAP; check effect directions are physical.
- **Comparison:** California vs Southeast (which drivers matter where).
- **Carry over from Milestone 3:**
  - recalibration for drift;
  - whether the size stage needs fuel or suppression proxies.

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
   All tests should pass (65 as of Milestone 3).

## Gotchas learned so far
- **Memory:** run regions one at a time; two at once ran out of memory with 15 GB.
- **Hugging Face uploads through a proxy** answer 502 even when they succeed. `storage.push` handles this; don't switch back to `upload_folder`.
- **Outputs are versioned** (`_v<N>`) and never overwritten silently.
- **Never choose settings by looking at the test years** (2020–2024). Use validation years (2015–2019), splitting them if a calibrator is involved.
- **Score with the fast bootstrap:** `evaluate.year_bootstrap` already subsamples negatives. Full-size bootstraps take hours.
- **Owner decisions** go in `docs/AI_PROCESS.md`. Each milestone ends in a PR the owner reviews; agents don't merge unless the owner explicitly pre-approves that specific merge.
- **Planned for Milestone 5, not now:** MBCn check (trigger in `PLAN.md`); per-cell novelty; changes relative to each model's own historical run; global-warming-level framing.
