# Handoff for the next session

*Kept current by the agent after every meaningful step, so it's valid whenever a session ends. Last updated: 2026-11-05.*

## Prompts for the next two sessions
Milestone 5 is split in two (owner, 2026-11-05). Paste **5a** first. Paste **5b** only after the 5a PR is merged.

**Session 5a: projections**
> Repo `ABursting/wildfire-risk-v2`. Read `CLAUDE.md`, `PLAN.md`, `docs/NEXT_SESSION.md` (this file), `docs/MODEL.md`, `docs/VALIDATION.md`, `docs/FEATURES.md`, every audit report listed in `docs/audits/README.md`, the findings tracker `docs/audits/findings.md`, and the latest entries in `docs/CHANGELOG.md` and `docs/AI_PROCESS.md` first. Fetch `origin main` before branching. If the Milestone 4 PR is merged, start **Milestone 5a** (projections) on a new branch `milestone-5a-projections`, following `PLAN.md` and owner decisions G, I, J, K and L. Do only 5a: the strain index is 5b, a separate session. Do the "Setup on a new machine" steps; this milestone needs the full data restore including the climate models. Report the size of the daily risk files before pushing them to Hugging Face. Follow my response preferences: lead with problems, tag confidence, plain English for every step.

**Session 5b: strain index**
> Repo `ABursting/wildfire-risk-v2`. Read `CLAUDE.md`, `PLAN.md`, `docs/NEXT_SESSION.md` (this file), `docs/MODEL.md`, `docs/VALIDATION.md`, the Milestone 5a write-up, every audit report listed in `docs/audits/README.md`, the findings tracker `docs/audits/findings.md`, and the latest entries in `docs/CHANGELOG.md` and `docs/AI_PROCESS.md` first. Fetch `origin main` before branching. If the Milestone 5a PR is merged, start **Milestone 5b** (simultaneous-fire strain index) on a new branch `milestone-5b-strain-index`, following `PLAN.md`. Restore only what 5b needs (5a's daily risk files, fire records, boundaries, Preparedness Levels), not the climate-model weather. Otherwise, ask me whether 5a has been reviewed. Follow my response preferences: lead with problems, tag confidence, plain English for every step.

## Where things stand
- **Milestones 0–4:** merged into `main` (Milestone 4 as PR #6, 2026-11-05).
- **Milestone 4:** Results in `docs/VALIDATION.md` and `data/published/<region>/milestone4/` (`milestone4_v1` full run, `milestone4_v2` interpretation with rain anomalies). Cross-region table: `data/published/milestone4_comparison_v1.csv`.
- **Headline findings:**
  - **Fire size:** weather after discovery doesn't explain California's big-fire rise (11 % predicted vs 18 % observed).
  - **Green-up (GSI):** narrows the SE temperature range (×1.05–1.31 → ×1.05–1.23) but doesn't fix the season trap.
  - **Unseen places:** fire-season test ROC in hidden 2° blocks is CA 0.744 (ordinary 0.798), SE 0.853 (0.893).
  - **Safeguards:** they cost CA skill on past data, but the unconstrained model's extra skill comes with unphysical effect directions.
- **Owner decisions after Milestone 4 (2026-11-05):**
  - **K:** GSI joins the **Southeast** primary model (narrows the temperature range; doesn't fix the season trap). California unchanged.
  - **L:** Milestone 5 projects large-fire **starts** only; fire size is reported as unexplained by weather; burned area is a stretch goal.
- **Model files:** `models/<region>/milestone4_v<N>.joblib` (gitignored). Recreate with `python scripts/milestone4.py --region california`, then `--region southeast`: about 11 min CA, about 27 min SE.

## Next: Milestone 5a, then 5b (from `PLAN.md`)
- **Decision K:** QDM must also adjust `tasmin`; compute GSI from adjusted Tmin and VPD; the SE primary model (and its temperature-constrained variant) use the `main_gsi` inputs.
- **Decision L:** no fire-size projections; say so wherever results appear.
- The rest is as listed in `PLAN.md`, Milestones 5a and 5b.
- **Disk:** 5a needs the full restore (~20.7 GB) plus room for daily risk files (a few GB). The owner's computer has 100+ GB, which is ample. A cloud container had ~28 GB free with the observed data restored, which is tight but workable if nothing global is kept [Likely].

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
3. **Restore raw data.** The full set is ~20.7 GB and needs ~30 GB free disk:
   ```bash
   python scripts/download.py --region california southeast --pull --no-download --no-audit
   ```
   Milestone 4 needed only the observed data (~0.7 GB, no climate models). It restored `raw/<region>/{boundaries,fpa_fod,gridmet,landfire,npl}` with `huggingface_hub.snapshot_download(..., allow_patterns=...)`.
   - **Trap:** after a partial restore, any `scripts/download.py` run rebuilds `data/manifest/*.csv` from what's on disk and drops the missing files' rows. Don't commit such a manifest; add only the new rows.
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
   All tests should pass (80 as of Milestone 4).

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
- **H:** the fire-size stage gets weather from the days *after* discovery (Milestone 4), plus a lightning-only cross-check (done; it didn't explain the size rise).
- **I:** MBCn for the Southeast in Milestone 5.
- **J:** carry both the temperature-free and temperature-constrained models into Milestone 5 and report a range (`model.train_temperature_constrained_variant: true` for the refit).
- **K:** GSI in the Southeast primary model only.
- **L:** project fire starts only; fire size reported as unexplained by weather.

## Gotchas learned so far
- **Memory:** run regions one at a time; two at once ran out of memory with 15 GB.
- **Hugging Face uploads through a proxy** answer 502 even when they succeed. `storage.push` handles this; don't switch back to `upload_folder`.
- **Outputs are versioned** (`_v<N>`) and never overwritten silently.
- **Never choose settings by looking at the test years** (2020–2024). Use validation years (2015–2019), splitting them if a calibrator is involved, and write the selection rule down *before* running (see `scripts/select_calibration.py`).
- **New audits:** when the owner asks for one, follow `docs/audits/README.md`. Save the report and the reviewer's scripts in a new dated folder, and add its findings to `docs/audits/findings.md`.
- **Score with the fast bootstrap:** `evaluate.year_bootstrap` already subsamples negatives. Full-size bootstraps take hours.
- **Owner decisions** go in `docs/AI_PROCESS.md`. Each milestone ends in a PR the owner reviews; agents don't merge unless the owner explicitly pre-approves that specific merge.
- **Git:** fetch `origin main` before branching. A container's local `main` can be stale (Milestone 4 started from Milestone 0 by mistake).
- **Planned for Milestone 5, not now:** MBCn check (trigger in `PLAN.md`); per-cell novelty; changes relative to each model's own historical run; global-warming-level framing.

## Milestone 5b preparation (branch `milestone-5b-prep`, 2026-11-06)
Done without projected risk; details in `docs/STRAIN_INDEX.md`.
- **Ready:** daily national PL 1992–2024 (audited); observed simultaneous ≥ 1,000-acre fires per region, GACC and PSA, with containment dates recovered from incident records where possible (`data/published/<region>/strain_prep_v2/`; v1 = before recovery); PSA per cell (`cells_psa.csv`); index code `src/wildfire/strain.py` with a reader for 5a's daily risk files.
- **Owner decisions made (2026-11-06):**
  - **N:** a weighted index of unit extremes, designed by the owner (`docs/STRAIN_INDEX.md` §5).
  - **M = B:** recover real containment dates from other fire records, then fill the rest.
  - **O (2026-11-08):** validation design approved, with pre-stated weak/moderate/strong grades (§6). Run it exactly as written.
- **5a must document its daily risk file layout here.** The 5b reader expects `risk_logit` (int16, scale 0.0005, fill −32768), dims (time, cell), per-cell lat/lon. If 5a differs, change the reader in 5b, not 5a's files.
- **5b proper also needs** the observed-weather (gridMET) hindcast of raw daily risk for 1992–2024. It is the only series that can be validated day by day.
- **Restore for 5b:** `raw/<region>/{boundaries,fpa_fod,npl,fire_links}` (53 MB, now including `boundaries/psa.gpkg` and the linked incident records) plus 5a's risk files. Rerun with `python scripts/strain_prep.py --region california southeast` (~1 min once `fire_links` is restored; otherwise it re-downloads ~0.3 GB per region).
- **Decision story log (new, private):** see `CLAUDE.md`, "Decision story log". Pull it with `python scripts/story_log.py pull`. It is never committed here.
