# Handoff for the next session

*Kept current by the agent after every meaningful step, so it's valid whenever a session ends. Last updated: 2026-11-04 00:20 UTC.*

## Prompt to paste into the next session
> Continue Milestone 3 on branch `milestone-3-labels-model` (repo `ABursting/wildfire-risk-v2`). Read `CLAUDE.md`, `PLAN.md`, `docs/NEXT_SESSION.md` (this file), `docs/FEATURES.md`, `docs/reviews/2026-11-03_independent_review.md`, and the latest entries in `docs/CHANGELOG.md` and `docs/AI_PROCESS.md` first. Do the "Setup on a new machine" steps below if the data isn't on disk. Then do "Remaining work" in order. Finish with a PR to `main`. Follow my response preferences: lead with problems, tag confidence, plain English for every step.

## Where things stand
- **Milestones 0, 1a, 1 and 2:** merged into `main`.
- **Milestone 3** (labels + baseline model, `PLAN.md`), branch `milestone-3-labels-model`. Done and pushed:
  - `src/wildfire/labels.py`: FPA-FOD → cell-day labels.
    - `start` = a ≥ 100-acre fire was discovered that day.
    - `big` = it reached ≥ 5,000 acres.
    - Coastal fires are snapped to the nearest in-region cell.
  - `src/wildfire/dataset.py`: one row per cell-day.
    - Weather features, per-cell standardized anomalies, and static LANDFIRE shares and normals (owner decision A).
    - Training keeps all positives plus a weighted fraction of negatives.
  - `src/wildfire/train.py`, `src/wildfire/evaluate.py`, `scripts/train.py`:
    - benchmarks: ERC, cell-month climatology, ERC + climatology (decision C);
    - models: logistic, random forest and HGB, with monotonic constraints;
    - an unconstrained weather-only HGB, to show the "desert trap";
    - Platt calibration on 2015–2019;
    - metrics with year-block bootstrap CIs, reliability and partial-dependence monotonic checks;
    - the fire-size stage (decision B);
    - the experiment log `data/published/experiments.csv`.
  - Tests: 64 pass (`pytest`).
- **Label stats** (positive cell-days):

  | Region | Train 1992–2014 | Validate 2015–2019 | Test 2020–2024 |
  |---|---|---|---|
  | CA | 4,186 | 756 | 664 |
  | SE | 12,502 | 1,990 | 2,145 |

  - California's share of starts reaching 5,000 acres rose from 9 % to 15 % to 18 % across the three periods.
- **First California run (v1)** gave these ROC-AUCs on 2020–2024. Its GBM was 3–5× overconfident on its top days, so the setup was changed (below):

  | Benchmark or model | All days | Fire season |
  |---|---|---|
  | ERC | 0.76 | 0.59 |
  | Climatology | 0.82 | 0.72 |
  | ERC + climatology | 0.82 | 0.72 |
  | HGB main | 0.88 | 0.80 |

  - **No leakage flag:** no ROC-AUC above 0.95.
  - **Desert trap confirmed:** the unconstrained weather-only model's risk falls 71 % at high 30-day VPD. The constrained models are monotone; the logistic regression isn't (it can't be constrained).
  - **Size stage, CA:** ROC 0.71–0.74. It predicts 13 % of 2020–24 starts reach 5,000 ac vs 18 % observed.
- **Calibration and regularization were changed** to isotonic calibration and HGB `min_samples_leaf` 3,000, `l2` 10, `lr` 0.03. The choice was confirmed on validation years only (calibrate 2015–17, score 2018–19). The agent first compared on test years by mistake; disclose this in the PR and AI_PROCESS.
- **In progress when this was last updated:** `scripts/train.py` for California, then the Southeast (second run, v2). The outputs go to `data/published/<region>/milestone3/` (`metrics.csv`, `reliability.csv`, `monotonic.csv`, `size_metrics.csv`, `labels.csv`) and the run appends to `data/published/experiments.csv`. If they're missing, re-run: about 10 min CA, about 30 min SE.

## Remaining work for Milestone 3
1. Run `python scripts/train.py --region california southeast`. The Southeast is about 3× larger; it uses `negative_sample_fraction: 0.02`.
2. **Check before reporting:**
   - any ROC-AUC > 0.95 means checking for leakage first (`CLAUDE.md`);
   - calibration ratio by period (test positives are about 27 % rarer than in training);
   - `monotonic.csv`: constrained models must be monotone; record whether the unconstrained weather-only model shows the desert trap.
3. **Audit the outputs** (`CLAUDE.md`): shapes, time ranges, NaN %, min/median/max, units. Write label summaries to `data/published/<region>/milestone3/` (`labels.label_summary`).
4. **Plain-English write-up:**
   - does the model beat ERC + climatology, overall and within the fire season (with CIs)?
   - what does the size stage show?
5. **Docs:**
   - a CHANGELOG entry;
   - AI_PROCESS notes (decisions, mistakes caught);
   - mark Milestone 3 ◐/☑ in `PLAN.md`;
   - update this file.
6. **PR to `main`** with audits, metrics vs benchmarks, deviations and a plain-English summary. Then stop for the owner's review.

## Setup on a new machine (e.g. the owner's computer)
1. **Code:** clone the repo (or Pull in GitHub Desktop) and check out `milestone-3-labels-model`. Then:
   ```bash
   pip install -e .
   pip install -r requirements-lock.txt
   ```
   Python 3.11+ (the versions were locked on 3.13).
2. **Hugging Face token:** create a token at huggingface.co with *write* access to `ABurstin/wildfire-risk-v2-data`, then:
   ```bash
   export HF_TOKEN=hf_...
   ```
   Never commit it. Cloud sessions get it through a proxy network secret instead, so `HF_TOKEN` isn't needed there.
3. **Restore raw data** (~20.6 GB; needs ~30 GB free disk):
   ```bash
   python scripts/download.py --region california southeast --pull --no-download --no-audit
   ```
4. **Rebuild the processed features** (~10 min; the bias/trend checks aren't needed for Milestone 3):
   ```bash
   python scripts/features.py --region california southeast --steps gridmet
   ```
5. **Check:**
   ```bash
   pytest
   ```
   All tests should pass.

## Gotchas learned so far
- **Memory:** run regions one at a time; two at once ran out of memory with 15 GB.
- **Hugging Face uploads through a proxy** answer 502 even when they succeed. `storage.push` handles this (verify-and-batch). Don't switch back to `upload_folder`.
- **Outputs are versioned** (`_v<N>`) and never overwritten. Models go to `models/<region>/milestone3_v<N>.joblib` (gitignored).
- **Before calling any method choice final:** state uncertainty as Certain / Likely / Guessing, and log owner decisions in `docs/AI_PROCESS.md`. The owner's pre-approval to merge applied to Milestone 1 only. Milestone 2 was merged by the owner after their own review.
- **Planned for Milestone 5, not now:** MBCn check (trigger in `PLAN.md`); per-cell novelty; changes relative to each model's own historical run; global-warming-level framing.
