# Handoff for the next session

*Kept current by the agent after every meaningful step, so it's valid whenever a session ends. Last updated: 2026-12-29.*

## Current state (2026-12-22)
- **`main`:** at the merge of PR #13 (`fc558a9`). Merged so far: Milestones 0–6 (5a #8, 5b #9, M6 #10), the combined-audit fixes (#11), the website prototypes (#12), and the report website with Pages publishing (#13).
- **Results:** the README and `docs/ENSEMBLE.md` hold the audited numbers.
  - The Southeast summary baseline is 1993–2020 (`milestone6/milestone6_v2/`).
  - California's is 1991–2020 (`milestone6_v1/`).
- **Going public:** waiting on the owner's two clicks in GitHub settings.
  1. **Settings → General → Change visibility → Public.**
  2. **Settings → Pages → Source: GitHub Actions.**
  3. Then re-run the **website** workflow (Actions tab, or `gh api -X POST repos/ABursting/wildfire-risk-v2/actions/workflows/pages.yml/dispatches -f ref=main`). The first run, after the PR #13 merge, fails until both settings are on.
  - **Expected URL:** https://abursting.github.io/wildfire-risk-v2/
  - **Before going public:** the privacy sweep was re-run on 2026-12-22 and came back clean. The owner chose: no licence; the wording backlog deferred, except the README sentence on their role (fixed).
  - **Agent sessions can't do these steps:** they can't change visibility or the Pages settings, because the proxy blocks those GitHub API paths.
- **Private preview:** https://claude.ai/artifact/4WByVPSoowDQdYNT4tiakJ, built from the `scripts/build_pages.py` output. Another session must `read` it before it can publish an update to it.

## Website: how to keep working on it
- **First task (owner, 2026-12-22):** add a **"Why this matters / what this means"** section that explains the findings' implications in plain language, for example for fire seasons, firefighting resources and the people living in each region.
  - Propose its placement and content to the owner before building it.
  - Keep every claim within what the results support. The model predicts large-fire *starts*, not size or damage, and the Southeast strain index is validated only for Feb–Apr and Oct–Nov.
  - Don't introduce numbers that aren't in the data files.
- **Where it lives:** the published site is `site/report/` only. `site/a/`, `site/b/` and `site/v0/` are prototypes kept for the record.
- **What publishes it:** `scripts/build_pages.py` copies the report plus the data it reads into `_site/` and rewrites `../data/` to `data/`. `.github/workflows/pages.yml` runs that build on every push to `main` that touches `site/report/**`, `site/data/**` or the build script.
- **View it locally:** run `python -m http.server 8000` inside `site/`, then open `http://localhost:8000/report/`. To test exactly what Pages serves, run `python scripts/build_pages.py --out <tmp>/wildfire-risk-v2` and serve `<tmp>` (this catches path mistakes).
- **Code map** (built on prototype B):
  - `js/core.js`: colour scales; the grid-map renderer with zoom; theme following `data-theme`.
  - `js/explorer.js`: the map explorer. The decade timing is `HOLD = 0.55, FADE = 0.5`, set by the owner on 2026-12-22.
  - `js/report.js`: the opening cards, the four key-findings charts, the scroll reveals, and lazy loading of the replay.
  - `js/replay.js`: the replays, which load only when "How accurate is it?" is opened.
  - `css/report.css`: the report layout on top of B's `css/site.css`.
- **Data files:** `site/data/<region>.json` and `replay_<region>.json`, built by `scripts/build_site.py` (`src/wildfire/site_data.py`).
  - **Rebuilding them** needs `data/processed/<region>/milestone5a_v1/yearly_summary*.nc`. These are about 430 MB in total. Pull them from the private Hugging Face dataset with `allow_patterns=['derived/*/milestone5a_v1/yearly_summary*.nc']` and move them into `data/processed/<region>/milestone5a_v1/`.
  - **A known harmless failure:** the state-outline step fails without `data/raw/<region>/boundaries/states.gpkg`. The committed `states_*.geojson` don't change, so it can be skipped.
- **Owner's structure (2026-12-08), keep it:**
  - one long page with scroll effects;
  - California as the headline region;
  - no code shown;
  - the opening question with three finding cards and a very small notice;
  - the full explorer next;
  - then the key findings;
  - then sections that open on demand (the question, data, how the model works, how accurate it is, with the replays);
  - no sections for the checks, the limits or "Built with AI";
  - must work well on phones.
- **Plain-language pass (owner, 2026-12-22):**
  - the subtitle "Using six of the world’s leading climate models, I projected how wildfire risk changes under two emissions scenarios";
  - tap-to-open explanations for the views and for the SSP scenarios;
  - the views renamed "When change stands out" and "Hotter than past records";
  - a faster decade animation;
  - "agreement" written as runs of our fire model on each climate model's future weather. The 6 climate models are not ours. Our fire model is trained only on *observed* weather and fires.
- **Rules that still apply:**
  - every number on the page is read from the data files, never typed in;
  - fixed colour scales;
  - keep the short caveats next to the findings (fire starts only; raw scores; the Southeast strain index is validated only for Feb–Apr and Oct–Nov) (`docs/site/BRIEF.md`);
  - wording-only choices go in `docs/PRESENTATION_BACKLOG.md`.
  - Test on desktop (1400×950) and on a phone (iPhone 13 in Playwright), in light and dark mode, with zero console errors.
- **Reminder for the owner:** go through the A vs B comparison (`docs/site/COMPARISON.md`) to see what the design skills changed. The version B skill files are not in the repo; they're public (emilkowalski/skills, greensock/gsap-skills, anthropics/skills `frontend-design`, vercel-labs agent-skills `web-design-guidelines`).

## Milestone 13 in progress: more climate models (branch `milestone-13-more-models`, no PR yet)
- **Waiting on the owner:** which models to add. Recommended: NorESM2-MM, CNRM-ESM2-1, GFDL-CM4, TaiESM1 (10 models in total). Table: `docs/analysis/m13_screening_results.md`. Rules: `docs/analysis/m13_model_selection.md`; don't change a limit.
- **Don't download futures or run the timing run before the owner has chosen.**
- **Then, in order:**
  1. Record the choice in `docs/AI_PROCESS.md` and make a `milestone13` profile with the chosen models (members and grids are in `config/profiles/milestone13_screen.yaml`).
  2. Timing run: ACCESS-CM2, Southeast, start to finish (about 2.3 GB). It must match the stored Milestone 5a tables. Report time and peak memory.
  3. Futures, one model at a time (about 3.1 GB each), then the re-runs in `PLAN.md`.
- **Downloads:** 4.27 GB so far; about 19 GB expected. Stop and ask before 20 GB. The count is in `data/raw/_transfer_ledger.json`, which is not in git: in a fresh container, start it at 4.27 GB under `milestone_13`, and use the milestone profile, or the default profile books downloads under Milestone 1.
- **Final fire model:** `models/<region>/milestone5a_v1.joblib` in the private dataset (`models/<region>/`). Don't refit it.
- **Traps:**
  - Southeast jobs use 6-9 GB of memory: don't run two at once in 15 GB.
  - `scripts/download.py` reorders `data/manifest/*.csv`: commit only the new rows.
  - The candidates' historical files are on the container's disk only; a new container has to download them again (2.1 GB, on top of the estimate).
- **Also in After v1:**
  - a Southeast drought input (KBDI);
  - a pre-stated California strain-index test on 2025 data, plus a summer test of the Southeast index;
  - firefighting capacity and fire size;
  - a live daily map;
  - a yearly slider (needs per-cell yearly data in the site files);
  - the optional change-drivers step from Milestone 6.

## Next session prompts (paste one)
**Website session:**
> Repo `ABursting/wildfire-risk-v2`. Read `CLAUDE.md`, `docs/NEXT_SESSION.md` (sections "Current state" and "Website: how to keep working on it"), `docs/site/BRIEF.md`, `docs/site/COMPARISON.md` and `docs/PRESENTATION_BACKLOG.md`. I want to keep refining the report website in `site/report/`. First, add a "Why this matters / what this means" section on the implications of the findings: propose its placement and content to me before building it. Work on a branch, test on desktop and phone (light and dark, no console errors, every number read from the data files), update the private preview, and open a PR for me to review. Follow my response preferences: lead with problems, tag confidence, plain English for every step.

**Climate-model expansion session (after choosing the models):**
> Repo `ABursting/wildfire-risk-v2`, branch `milestone-13-more-models`. Read `CLAUDE.md`, `docs/NEXT_SESSION.md` ("Milestone 13 in progress"), `docs/analysis/m13_model_selection.md` and `docs/analysis/m13_screening_results.md`. I choose these climate models: <list>. Record the choice, do the timing run, report, then go on with the futures one model at a time. Stop and report before the milestone's downloads cross 20 GB. Follow my response preferences.

## History (older status notes, kept for the record)

## Inputs from 5a (used by 5b; kept for reference)
- **Daily risk files:** Hugging Face `derived/<region>/milestone5a_v1/risk_<model>_<scenario>_<method>_<version>.nc`.
  - Variable `risk_logit` (int16; xarray decodes it), risk = 1/(1 + e^(−logit)); dims time × cell.
  - Missing before May 1992 (the first full wet season).
  - California: 671 cells, 2.1 GB. Southeast: 2,002 cells, 6.2 GB.
- **QDM is 5b's main input** (owner decision 3b). Run MBCn as a sensitivity. MBCn loosens the clustering of extremes, which the strain index counts (audit finding 4.2).
- **Rain-preserving MBCn hybrid:** decide after 5b compares strain under QDM and MBCn (owner, 2026-11-11). If strain differs materially between them, the hybrid is worth building.
- **Both fire models** (temperature free and constrained) give the range. The top of the range rests mostly on the dry-spell safeguards (`PROJECTIONS.md` problem 1).
- **Southeast:** the season shifts into May–October, so strain should be reported by month or over the whole year, not only in today's fire season.

## Where things stand
- **Milestones 0–4:** merged into `main` (Milestone 4 as PR #6, 2026-11-05).
- **Milestone 5a:** projections done (`docs/PROJECTIONS.md`); merged with the owner's pre-approval (2026-11-11).
- **Local data note:** the Southeast climate-model weather (13 GB) was re-pulled for the follow-up checks; it isn't needed for 5b and can be deleted.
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
- **Private decision log:** see `CLAUDE.md`, "Private decision log". Pull it with `python scripts/story_log.py pull`. It is never committed here.
