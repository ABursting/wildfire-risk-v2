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
| 2026-11-02 | **Confirmed by the owner in session (PR #1 approved; Option B download, offshore wind diagnostic only, Hugging Face storage, SE ecoregion grouping in Milestone 2, refit on all years before projecting).** Milestone 1a data decisions: NEX-GDDP-CMIP6 v2.0 via server-side subsetting; 6 models (ACCESS-CM2, MPI-ESM1-2-HR, EC-Earth3, FGOALS-g3 r3i1p1f1, MIROC6, + MRI-ESM2-0); `hurs` instead of `huss`; gridMET 1991–2024 as training predictors and ERC benchmark; FPA-FOD 7th ed., cell-day, ≥ 100 ac, all causes; train 1992–2014 / validate 2015–2019 / test 2020–2024; re-download per milestone with a manifest; download NEX futures only in Milestone 5 | Agent proposal (see docs/DATA_DECISIONS.md); owner's in-session answers recorded there, for the owner to confirm | Verified in the S3 bucket and with test downloads |

## Agent-side notes: Milestone 1a
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-02 | The agent's first S3 inventory reported every file as version 1.0. Its parser skipped listing entries that carry checksum fields, which are exactly the newer `_v2.0` uploads | Agent, cross-checking one directory by hand | Parsed each listing entry by field; re-ran. All needed variables have v2.0 |
| 2026-11-02 | First label-rate pass read FPA-FOD `DISCOVERY_DATE` as a timestamp, but it's a Julian day number, so dates were wrong | Agent, from an implausible month distribution | Converted from Julian days; recorded in config comments for Milestone 3 |
| 2026-11-02 | Found that the config's `exclude_causes: [prescribed, debris_burning]` matched no FPA-FOD cause value (a silent no-op) | Agent, reading the cause codes | Replaced with exact `NWCG_GENERAL_CAUSE` strings as sensitivity variants (pending owner) |
| 2026-11-02 | Found that a gridMET-trained model would be applied to NEX-GDDP data bias-corrected to a different reference (GMFD) | Agent, reading the NEX-GDDP v2 tech note | Proposed a quantile-mapping step to gridMET in Milestone 2 |
| 2026-11-02 | First parse of the NIFC Preparedness Level spreadsheet counted 425 days per year: it was also reading the "days at each level" summary block under each month | Agent, from the impossible day count | Read only the contiguous day-1..31 block; 365/366 days per year, all values 1–5 |
| 2026-11-02 | The PL spreadsheet is silently incomplete for 2023 (filled only Feb–May and Dec) | Agent, auditing coverage per year | Use NICC annual-report change dates for 2023–2024; cross-check an overlap year in Milestone 1 |

## Agent-side notes: Milestone 1
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-02 | First real test run crashed (segmentation fault) when 4 threads opened NetCDF files at once. The HDF5/netCDF C libraries aren't thread-safe | Agent, from exit code 139 in the test run | Downloads stay parallel; NetCDF reads and writes go through one lock. Re-run resumed cleanly and skipped every verified file |
| 2026-11-02 | Cross-checked the PL spreadsheet against the 2023 NICC report on the 145 days both cover | Agent | 0 disagreements; rebuilt 2023–2024 day counts match the reports' tables exactly |
| 2026-11-02 | The transfer ledger lives in `data/raw/`, which a new container wipes, so the 0.84 GB test run would have gone uncounted against the 40 GB cap | Agent, at the start of Phase B | Seeded the ledger with 0.84 GB before downloading; noted that the ledger is not uploaded to Hugging Face |
| 2026-11-02 | The Hugging Face upload stalled: each commit through the session proxy returned 502 after ~30 s although it had landed, and `upload_folder` kept re-committing the same 250 files (dozens of empty duplicate commits) | Agent, comparing the Hub's commit history with the error log | Rewrote `storage.push`: upload only files missing on the Hub (by checksum), commit in batches pinned to the current head, re-check the Hub after any 502. Tests use a fake Hub that commits and then returns 502 |
| 2026-11-03 | The container restarted mid-download (California NEX), and later the Southeast run hit the 2-hour background-job limit | Session notices | Both resumed with the same command; verified files were skipped, so nothing was transferred twice |
| 2026-11-03 | Audit maxima looked unphysical: California rainfall spikes up to 1,293 mm/day (single days, 0 mm either side), an MRI-ESM2-0 −61 °C night, `hurs` up to 103 %, EC-Earth3 ssp585 Florida highs of 54–63 °C in 2098, and FGOALS-g3 `tasmin` files with no `units` attribute | Agent, tracing each audit extreme to its date and cell | Confirmed they are in the source files (the downloader only crops). Flagged for Milestone 2 cleaning; nothing changed in the data |
| 2026-11-03 | Owner pre-approved merging the Milestone 1 PR after the agent's own review of the data flags; agent quantified every flag (all ≤ 0.013 % of values), found nothing to fix at acquisition, merged PR #2 | Owner decision; agent review | Flag counts committed as `milestone1_nex_qc_flags.csv` |

## v2 decision log: Milestone 2 (owner deferred these to the agent, 2026-11-03)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-03 | Cleaning: clip `hurs` to 100 %; `pr` > 300 mm/day and one-day temperature spikes > 25 K → missing; record heat kept and flagged | Agent (owner deferred) | Removes impossible values without hiding the real high-emission heat tail |
| 2026-11-03 | Bias adjustment: quantile delta mapping onto gridMET 1991–2014, per cell and month | Agent (owner deferred) | Matches the training data's statistics while keeping each model's projected change and daily weather sequence |
| 2026-11-03 | Subregions: EPA L3 ecoregions grouped by LANDFIRE fire-regime subclass, for reporting/strain index only | Owner chose Option A; agent chose subclass level | Independent of the fire labels (no leakage); class level put 82 % of SE cells in one group |
| 2026-11-03 | Milestone 2 download cap raised to 40 GB (8.7 MB used) | Owner | |

## Agent-side notes: Milestone 2
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-03 | The LANDFIRE "FRG" map service actually stores vegetation (BpS) codes; using pixel values directly would have produced nonsense classes | Agent, from values like 584 and 2722 instead of 1–5 | Map each code through LANDFIRE's LF16_FRG.csv lookup table |
| 2026-11-03 | After QDM, California rain looked *more* biased on held-out years (−0.13 vs −0.05 mm/day) | Agent, refusing to report an unexplained result | gridMET's odd years are 13 % drier than its even years; added a "noise floor" row (gridMET odd vs even) to every comparison. The remaining bias is inside it |
| 2026-11-03 | Southeast bias check was killed for lack of memory (exit 137) when run alongside California | Agent, from the exit code | Compute only the features being compared; run regions one at a time |
| 2026-11-03 | QDM makes projected rain changes 1–7 percentage points wetter than the raw models | Agent, trend check | Expected property (QDM preserves quantile changes, not the mean); documented as a Milestone 5 caveat rather than "fixed" |
| 2026-11-03 | The LANDFIRE lookup's description text for FRG II and IV repeats the low/mixed-severity wording | Agent, reading the table | Use the Roman-numeral class and LANDFIRE's standard definitions; noted in code |

## Independent review, 2026-11-03 (`docs/audits/2026-11-03_milestones-1a-2/report.md`)
The owner commissioned a separate AI reviewer, briefed only with the objective and each step's stated purpose, after an agent mistake (the rain cap) was found. Its findings, and what was done:

| Finding | Severity | Whose mistake | Action |
| --- | --- | --- | --- |
| A weather-only model can learn "extremely dry air = low risk" (driest air today is in fuel-poor deserts); 23–52 % of future fire-season days are drier than that cell has ever seen, < 1 % drier than anywhere in the region, so a pooled extrapolation check would miss it | High | Agent: excluded LANDFIRE as a model input on mistaken "leakage" grounds | Owner decision A: add vegetation/fuel and relative-to-normal inputs, monotonic check (Milestone 3); per-cell novelty check added (`novelty_check.csv`) |
| Label counts ≥ 100-acre *starts*, which fell in California while burned area tripled; positives drift 27 % between train and test | High | Design (Milestone 1a, agent-proposed) | Owner decision B: add a fire-size stage; recalibrate (Milestone 3) |
| "Beat ERC" is a low bar: the calendar month alone scores as well in California | Medium | Plan | Owner decision C: add climatology and ERC + climatology benchmarks |
| Odd/even split-sample test can't validate a bias correction (Maraun & Widmann 2018); the PR's median hid models outside the noise floor (e.g. MRI-ESM2-0 +0.9 °C), and the PR overclaimed | Medium | Agent | Bias tables now shown per model; test relabelled a sanity check; added checks of properties QDM doesn't fit (`dependence_check.csv`) |
| Corrected models still differ in how variables co-vary (VPD–wind) and year-to-year variability | Medium | Method limit | Milestone 5 reports changes relative to each model's own historical run |
| Subregions (pre-settlement vegetation) don't match fire behaviour or firefighting units | Medium | Agent | Owner decision D: strain index counts GACCs / Predictive Service Areas; LANDFIRE kept for reporting and as inputs |
| 183-day "antecedent rain" held none of last winter's rain by 31 October | Low | Agent | Replaced by water-year-to-date and last-completed-wet-season totals |
| 300 mm/day rain cap would delete real hurricane rain (76 observed SE cell-days) | Low | Agent (found first by the owner's questions, confirmed by the review) | Per-cell cap: max(300 mm, 2 × the cell's observed record) |
| "Models ~35 % too humid" partly reflects the VPD formula (~10 points), not the models | Low | Agent | Docs corrected |
| Two "hot" models in the set, contrary to the literature-review claim | Low | Agent (Milestone 1a) | Literature review corrected; owner decision E: report by global warming level |
| Software versions not locked; agent approved its own method choices and merged PR #2 | Low | Process | `requirements-lock.txt` added; owner approved A–E |

## v2 decision log: owner decisions after the review
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-03 | **A.** Add static vegetation/fuel inputs (LANDFIRE) and relative-to-normal weather to the Milestone 3 model; test that risk doesn't fall as dryness rises | Owner (approved reviewer + agent recommendation) | Prevents the "desert = dry = low risk" trap in projections |
| 2026-11-03 | **B.** Add a fire-size stage (chance a start exceeds 5,000 acres) | Owner | The climate signal is in fire size, not starts |
| 2026-11-03 | **C.** Benchmarks: ERC, cell-month climatology, and both together | Owner | ERC alone is a low bar |
| 2026-11-03 | **D.** Strain index counts fire-management units (GACC / PSA), not LANDFIRE groups | Owner | Matches how resources are actually shared |
| 2026-11-03 | **E.** Results by global warming level as the main framing | Owner | Two models warm much faster than the rest |

## Agent-side notes: Milestone 3
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-03 | Year-block bootstrap recomputed scores on 1.2 M rows × 300 resamples × 28 score sets; the first California run was still scoring after 26 min (the Southeast would have taken hours) | Agent, from the stalled log | Resample all positives plus a weighted 5 % of negatives (≈ 20× faster); point estimates still use every row |
| 2026-11-03 | Gradient boosting ranked best but had *negative* Brier skill even on its calibration years: on its top 100 days it predicted 17 % vs 4 % observed | Agent, checking a result that didn't add up | Isotonic calibration and stronger regularization |
| 2026-11-04 | The agent first compared calibration/regularization options on the **test** years, which leaks the test set into model choice | Agent, before adopting the result | Redid the comparison on validation years only (calibrate 2015–17, score 2018–19); the choice is documented in `config/default.yaml` and disclosed here and in the PR |
| 2026-11-04 | Logistic regression (unconstrained) has VPD/temperature effects that go the wrong way | Monotonic check | It's only a cross-check model; reported in `monotonic.csv` |
| 2026-11-04 | Coastal fires in mostly-ocean cells would have been dropped (1.5–2.4 % of large fires, review finding) | Independent review | Moved to the nearest in-region cell within 1 cell |

## v2 decision log: Milestone 3 (agent decisions within the approved plan)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-04 | Added histogram gradient boosting alongside the planned random forest and logistic regression | Agent | Fast, supports monotonic constraints; the reviewer's quick test suggested it would be strongest |
| 2026-11-04 | **Gradient boosting becomes the primary model**; random forest and logistic regression stay as cross-checks | Owner | Best in both regions on the held-out test years (ROC-AUC 0.88 vs 0.85 CA; 0.90 vs 0.84 SE) |
| 2026-11-04 | Second independent audit commissioned before approving the Milestone 3 PR, scoped to decisions made since the first audit; audit material kept in `docs/audits/` | Owner | Independent check on new decisions; one place for all audit insight |
| 2026-11-04 | No latitude/longitude or calendar inputs | Agent | Keeps the model learning physical relationships rather than memorising places and dates, which would mute climate sensitivity in projections |
| 2026-11-04 | Isotonic calibration; HGB min leaf 3,000, L2 10, learning rate 0.03 | Agent | Chosen on validation years only |

## v2 decision log: owner decisions after audit 2 (2026-11-04)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-04 | **F.** Temperature is no longer constrained ("hotter never lowers risk" removed); VPD, wind, dry streak and rain constraints stay | Owner (agent recommendation, audit 2 finding 2.4) | At the same VPD, warmer air has higher RH; in the Southeast the constraint, not the data, set the sign of the temperature effect. It cost nothing in California |
| 2026-11-04 | **G.** Projected changes and strain-index percentiles use the models' *raw* scores; isotonic calibration only for present-day probabilities. The calibration protocol for the planned all-years refit is to be fixed before Milestone 5 | Owner (finding 2.2) | Isotonic is a coarse staircase: it clips future extremes, changes warming responses and breaks per-cell percentiles |
| 2026-11-04 | **H.** The fire-size model gets weather from the days *after* discovery (Milestone 4); until then the docs say plainly that weather doesn't yet explain the rise in big-fire share. Add a lightning-only start model as a cross-check | Owner (finding 2.1) | Fires grow on later hot, windy days; California's fall in starts is all human-caused, lightning starts are flat |
| 2026-11-04 | **I.** MBCn is scheduled for the Southeast in Milestone 5 (not left to the trigger); the trigger stays as a check for California | Owner (finding 2.6) | The Southeast models' heat–dryness link is far too weak (0.13–0.37 vs 0.73 observed) |
| 2026-11-04 | **J.** Carry both the temperature-free (main) and temperature-constrained versions of the primary model into Milestone 5, and report projected changes as a range | Owner (agent recommendation, finding 2.9) | Identical skill on past data, but different warming responses (+2 °C with VPD ×1.13: CA ×1.21 vs ×1.37; SE ×1.05 vs ×1.29). The data can't choose, so the range is the honest answer. Implemented as `model.train_temperature_constrained_variant` (set true for the M5 refit) |
| 2026-11-04 | Agent fixes without owner input: stronger climatology; equal recalibration for all forecasts; log-likelihood skill; per-year table; smooth daily normals; versioned outputs; committed calibration-selection script with the rule stated before running; corrected PR and doc wording | Agent | Audit 2 findings 2.3, 2.5, 2.7, 2.8 |

## Agent-side notes: Milestone 4
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-04 | The agent branched `milestone-4-validation` from the container's stale copy of `main` (Milestone 0), without fetching first. Only 4 tests ran, and `scripts/features.py` was missing | Agent: the test count (4 vs 68 in the handoff) didn't match | Fetched, reset the empty branch to the real `main`; 68 tests passed before any change |
| 2026-11-04 | GSI needs daily minimum temperature, which was never downloaded | Agent, before writing the index | Added `tmmn` to the gridMET config; 4.77 GB transferred under a `milestone_4` budget (cap 20 GB); cropped files pushed to Hugging Face |
| 2026-11-04 | The downloader rebuilds the data manifest from what's on disk. With only observed data restored (NEX left out to save 20 GB), the new manifest dropped ~12,000 climate-model rows | Agent, from the size of the manifest diff | Kept the committed manifest and added only the 68 new `tmmn` rows; verified no existing checksum changed. A partial restore + manifest rebuild remains a trap (noted in `docs/NEXT_SESSION.md`) |
| 2026-11-04 | `append_experiment_log` re-read and re-wrote the whole log, silently changing earlier rows' float digits | Agent, from deletions in the diff of a file that should only grow | Append-only writes, plus a test |
| 2026-11-04 | First reading of the rain effects ("more rain since 1 October → more risk") was misleading: that total grows every day, so it tracks the date (Spearman 0.48 CA, 0.86 SE) | Agent, from SHAP signs disagreeing between the raw total and its anomaly | Re-ran interpretation with the anomaly versions and a calendar-proxy check (`milestone4_v2`); reported the date-relative effects |
| 2026-11-04 | A day-length test expected 15 h at 40° N on the solstice; the geometric value is 14.85 h (15 h includes refraction) | Failing test | Test corrected; the code was right |

## v2 decision log: Milestone 4 (agent decisions within the plan)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-04 | Restore only observed data (0.67 GB) from Hugging Face, not the 19.9 GB of climate-model files | Agent | Milestone 4 uses no climate-model data |
| 2026-11-04 | Rule for recommending GSI, written in `config/default.yaml` before running (validation years only): fire-season log skill within 0.002, and a narrower warming gap between temperature versions | Agent | Avoids choosing after seeing results. The recommendation still goes to the owner (K) |
| 2026-11-04 | Spatial blocks 2° (primary) and 1° (sensitivity), 5 folds | Agent | Roberts et al. 2017: blocks should exceed the range of spatial dependence; 2° ≈ 200 km |
| 2026-11-04 | Interpretation uses grouped permutation importance and ALE (not partial dependence), plus SHAP; the direction check uses a fully unconstrained model | Agent (PLAN) | Correlated inputs; constrained directions are forced, so only an unconstrained model tests them |

## v2 decision log: owner decisions after Milestone 4 (2026-11-05)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-05 | **K.** Add the green-up index (GSI) to the **Southeast** primary model, described as *narrowing the temperature range*, not fixing the season trap. California's primary model stays without GSI. Milestone 5 must bias-adjust climate-model minimum temperature (`tasmin`) with QDM and compute GSI from the adjusted Tmin and VPD | Owner (agent recommendation) | The pre-stated rule recommends it for the SE (range ×1.05–1.31 → ×1.05–1.23, skill unchanged) and not for CA |
| 2026-11-05 | **L.** Milestone 5 projects the chance of large-fire **starts** only. Fire size is reported as "not explained by weather" (weather after discovery didn't explain California's rise). Modelling burned area directly (Juang et al. 2022) is a stretch goal; non-weather drivers are not added | Owner (agent recommendation) | Keeps projections a pure weather/climate attribution; avoids projecting a size model that misses the observed trend |

| 2026-11-05 | Split Milestone 5 into 5a (projections) and 5b (strain index), separate sessions and PRs | Owner (agent suggestion) | Too large for one session; 5a saves daily risk to Hugging Face for 5b |
| 2026-11-05 | Merge the Milestone 4 PR (#6) | Owner approved this specific merge; agent merged | Owner reviewed the results and decided K and L |

The options considered for K and L:

| Decision | Options | Agent recommendation |
| --- | --- | --- |
| **K.** Add GSI to the Southeast primary model? | Yes (the rule says so: SE range ×1.05–1.31 → ×1.05–1.23) / No (it doesn't fix the season trap; its effect direction is unexpected) | Yes for the SE, labelled as narrowing the range rather than fixing the trap; no for California. Needs QDM of `tasmin` in M5 |
| **L.** Fire size, now that weather after discovery doesn't explain it | (a) Project start risk only and report size as unexplained; (b) model burned area directly (Juang et al. 2022); (c) add non-weather drivers | (a) for Milestone 5, with (b) as a stretch. (c) mixes climate with non-climate trends |

## Agent-side notes: Milestone 5a
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-05 | scikit-learn scored the gradient-boosting model at ~30,000 rows/s (500 trees, average depth 12). The projections need ~2 billion cell-days, i.e. days of computing | Agent, timing one climate model before the full run | Trees compiled to native code (treelite + tl2cgen): ~6x faster, identical scores (1e-13), re-checked against scikit-learn on every run (`pipeline_consistency.csv`) |
| 2026-11-05 | The first daily-risk file write crashed: the int16 values were packed by hand *and* given xarray's packing option | Agent, from the crash after the first full climate model | Packing declared as an attribute only; save-and-reload test added |
| 2026-11-05 | The agent ran a memory-heavy MBCn benchmark next to the running California MBCn job; the kernel killed the job (out of memory). A second attempt with 4 parallel threads ran out of memory by itself | Agent, from the kernel's out-of-memory notices | Partial files of the killed run deleted, run restarted; MBCn in float32, 2 threads, California in 2 cell groups. Rule: no benchmarks next to a long job |
| 2026-11-05 | A full restore rewrote both data manifests (the trap noted in `NEXT_SESSION.md`) | Agent, before committing | Same 6,125 rows and checksums per region, only the row order changed: reverted. This also confirmed the restore matches the manifest exactly |
| 2026-11-05 | Daily risk starts on 1 May 1992, not 1991: "last wet season's rain" needs a complete October-April season, and the first in the record ends April 1992 | Agent, auditing the missing-value share (1.2 % instead of the expected 0.3 %) | Documented. The 1991-2020 baseline is effectively May 1992-2020; training never saw 1991 either |
| 2026-11-05 | California's MBCn trigger fired, but MBCn didn't fix what triggered it (counts of cells at extreme risk on the same day fell further). An own-threshold check showed clustering is about right in both methods; the trigger had picked up a level difference | Agent, checking whether the remedy fixed the failure before reporting it | `clustering_check.csv` added to every run; both methods reported |
| 2026-11-06 | The residual follow-up check B (lightning-only fires) could not answer its question: lightning fires come with storms, so an all-cause model is bound to mis-fit them whatever its steepness. The agent designed the check and only saw the flaw in its results | Agent, reading the results | Reported as uninformative. Led to design checks by a separate reviewer before new checks run (`docs/audits/INSTRUCTIONS.md`, owner, 2026-11-10) |

## v2 decision log: Milestone 5a (agent decisions within the plan, for the owner to confirm)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-05 | Projection models refit on all fire years 1992-2024 (owner's 2026-11-02 decision "refit on all years before projecting"); no calibration for them (decision G: raw scores) | Agent, applying owner decisions | More fire data, including 2020-21. Calibration protocol for the refit: none needed, since projections use raw scores; present-day probabilities stay with the 1992-2014 models calibrated on 2015-2019. Side effect: California's temperature-free warming response falls (+2 C test: x1.21 -> x1.15) |
| 2026-11-05 | Projections reported as changes relative to each climate model's own 1991-2020 run (the same scenario's 2015-2020 completes the baseline) | Agent | Plan item; shared distortions cancel. Using the same scenario keeps each series continuous; the two scenarios barely differ before 2020 |
| 2026-11-05 | MBCn implemented in the project (vectorised Cannon 2018: 20 random rotations, per cell and calendar month, historical run + 30-year future blocks), not with `xsdba` | Agent | `xsdba` isn't installed and its dask implementation would take far longer at this size; the final values are exactly QDM's, only reordered, so it is easy to test (`tests/test_projections.py`) |
| 2026-11-05 | MBCn trigger rule written in `config/default.yaml` before any projection ran: >= 3 of 6 models exceeding year-to-year noise on any of 4 statistics, or a sign disagreement between QDM and raw weather | Agent | The PLAN's trigger was under-specified (audit 2, B9) |
| 2026-11-05 | Global-warming-level windows from Hauser et al. (IPCC AR6 method, 20-year windows) | Agent | Needs global temperature, which our regional files don't have. The published table uses each model's own global mean |
| 2026-11-05 | "Fire-season length" = days per year at or above the cell's own baseline 75th percentile of risk; "extreme fire-weather days" = at or above its 95th percentile | Agent | Defined before running; relative to each climate model's own baseline, like the strain index |
| 2026-11-05 | Daily risk stored as int16 logit(risk) in NetCDF (relative precision ~0.05 %) | Agent | Half of float32's size; float16 loses precision at the small values that dominate |
| 2026-11-05 | Southeast skips the raw-weather sign check | Agent | The PLAN makes the trigger California's check; the SE gets MBCn regardless (decision I). Saves ~1/8 of the computing |
| 2026-11-05 | Binned residuals by predictor added (`binned_residuals.csv`) | Owner question, agent implementation | No residual check by input existed. California shows the model is too steep in 30-day dryness, dry streak and wind |
| 2026-11-10 | **Owner, tentative (to confirm after the Milestones 4–5a results audit):** (2) size the dry-spell safeguard's effect before deciding; (3) present both Southeast fire models, saying the direction is uncertain; (4) QDM headline for California, MBCn headline for the Southeast, the other alongside | Owner | Agent recommendations accepted, pending the audit |
| 2026-11-10 | Sizing test for (2) changed before running: the +2 °C warming test leaves dry spells unchanged, so it can't show the dry-spell safeguard's effect. Instead, California's real projected weather (QDM, 6 models) is scored with a temperature-free model refit with the dry_streak and 30-day VPD safeguards off | Agent | The agent's first proposal was flawed; caught before running |
| 2026-11-10 | Dry-spell sizing test result (California, QDM, 6 models): switching the dry-spell and 30-day VPD safeguards off lowers the temperature-free projection by a median of 0.03 per run (range −0.13 to +0.04 over all 59 run-window rows; an earlier version of this note said "20 model-window pairs", which was only the +3 °C and late-century subset). Ensemble medians: +2 °C ×1.19 → ×1.18; +3 °C ×1.31 → ×1.24; late-century SSP5-8.5 ×1.35 → ×1.29. Every ensemble-median drop is far smaller than the gap between the temperature-free and temperature-constrained ensemble medians at the same window (0.10–0.32); individual runs vary more. The rule (drop smaller than that gap → document only) was stated to the owner in chat before the run but was not committed beforehand, so the repository can't prove its timing. By that rule: **document only, no third model version.** The variant reproduces the published temperature-free numbers to 3 decimals when the safeguards are on (×1.1878 vs ×1.1877), so the pipeline is consistent (this rescores the original model; it does not refit the variant). The safeguards account for roughly a fifth of the increase at +3 °C (×1.31 → ×1.24) and are negligible at +2 °C. Tables: `data/published/california/milestone5a/milestone5a_v1/drytest_*.csv`; script: `docs/analysis/m5a_dry_sizing_test.py` | Agent | Results audit 4.5 corrected the wording; owner may still overrule |
| 2026-11-10 | **Owner, after the Milestones 4–5a results audit:** (1) keep the dry-spell safeguards and document their size (option a), with the claim adjusted per fire model and region if their effect differs; (2) present both Southeast fire models with by-month and whole-year changes and an explanation of the March result (b); (3) QDM headline for California, QDM and MBCn side by side for the Southeast, QDM as 5b's main input (b); the rain-preserving MBCn hybrid (d) stays a candidate, explained in more detail; (4) refit sensitivity on all 6 climate models in both regions (a + b), which implies re-downloading the Southeast climate files (13 GB); (5) release 5b once (3) is settled. Confirms tentative decisions 2–4 of the 5a decision list, as amended | Owner | Rules for the follow-up checks committed before running (`docs/analysis/m5a_followup_rules.md`, commit 9f5553d) |
| 2026-11-10 | Owner asked why the reviewer sent its report three times. Cause: it left a background job running, woke when that finished and re-sent rewritten copies. Rule 9 added to `docs/audits/INSTRUCTIONS.md` (one report, sent once; no jobs left running); the building agent stops the reviewer once the report is saved | Agent | Process fix |
| 2026-11-11 | **Owner:** no token-usage log; skip the MBCn-hybrid probe and decide on the hybrid after 5b compares strain under QDM and MBCn (the probe would mostly have required building the hybrid, and 5b's comparison decides whether it is needed) | Owner | Agent recommendation accepted |
| 2026-11-11 | California follow-up results (rules in `docs/analysis/m5a_followup_rules.md`): (check 1) the 1992–2014 fit's median lies inside the refit's run range at every warming level for both fire models, so it is a sensitivity row; the temperature-free old fit is consistently 0.02–0.18 higher. (check 2) Safeguards remove 28–46 % of the temperature-constrained increase vs 5–23 % for temperature-free, so the claim is written per model. The escalation rule (drop > tfree–tcons gap) was missed by 0.002 at +3 °C and exceeded by 0.002 at mid-century ssp585, which isn't a rule window | Agent, pre-stated rules | Tables committed (`followup_*.csv`); tfree reproduces the earlier sizing test within 0.001 |
| 2026-11-11 | **Owner:** treat the near-miss of the safeguard escalation rule as an escalation, and use the agent's recommendations for remaining 5a decisions, then approve/merge the 5a PR and start 5b. Agent's recommendation, adopted: the constrained model's extra increase over the free one comes almost entirely from the dry-spell safeguards, so `PROJECTIONS.md` says so plainly and shows the safeguards-off numbers as a sensitivity row; no third fire-model version (the safeguards-off run already shows what it would project) | Owner | Merge pre-approved by the owner for this PR |
| 2026-11-11 | 5a merged (PR #8) on the owner's pre-approval; 5b branch started from main with the 5b prep (PR #7, still open) merged in rather than merging #7 without approval | Agent | Conflicts in `southeast.yaml` and `CHANGELOG.md` resolved by keeping both sides |
| 2026-11-11 | 5b implementation choices §6 left open, and the MBCn-hybrid rule, committed before any index was computed (`docs/analysis/m5b_rules.md`) | Agent | — |
| 2026-11-11 | California strain index **not validated** (daily PL AUC gain −0.06 to −0.08; daily active-fires ρ 0.09–0.17, intervals include 0). Checked for a bug before accepting: AUCs, seasonal cycle and raw correlation recomputed by hand; none found. Nothing was changed to rescue it | Agent, pre-stated rule | Reported as "not validated" in `STRAIN_INDEX.md` §8 |
| 2026-11-11 | Southeast strain index **validated** against same-region active fires (ρ 0.39–0.47 out of sample, strong, all fills). Not near-perfect, so no leakage concern; H uses 1992–2014 fits and the primary years are unseen | Agent, pre-stated rule | — |
| 2026-11-11 | MBCn-hybrid rule fired for the Southeast (MBCn's increase 26–110 % above QDM's); not for California. Building it needs the SE climate weather again (13 GB), which would push this milestone past the 20 GB data budget, so it is left to the owner | Agent, pre-stated rule | Owner decision pending |
| 2026-11-11 | California MBCn was left out of the realism test because the realism loop reads `projections.bias_methods`, which lists QDM only for California. Noticed after the run; not rerun (California's QDM–MBCn strain differences are 10–16 %) | Agent | Disclosed in `STRAIN_INDEX.md` §8 |
| 2026-11-11 | After the California verdict, at the owner's question, an exploratory check: the CA index tracks newly discovered large fires (ρ 0.33) better than active ones (0.16); CA fires last longer (median 8 vs 3 days in the SE). Post-hoc, so it does not change the verdict and contaminates that test for future use on 1992–2024 | Agent | Disclosed in `STRAIN_INDEX.md` §8 |
| 2026-11-10 | Daily risk files uploaded as version 1 (`derived/<region>/milestone5a_v1/` on Hugging Face) before the audit | Owner | They existed only on a temporary machine; versions are never overwritten, so any rerun becomes v2 |
| 2026-11-10 | Owner idea for later: a rainfall / drought variable (e.g. the Keetch–Byram Drought Index, built for the Southeast from temperature and rain) might resolve the Southeast temperature split by letting the model see fuel dryness directly | Owner | Recorded as a candidate after the audit (`PLAN.md`) |
| 2026-11-15 | **Owner:** (1) MBCn hybrid = option B, built as the first step of Milestone 6 after a design check (one download of the SE files for the hybrid and the new models); (2) California strain = option A, shown as "simultaneous extreme fire weather (not validated as resource strain)", option C later perhaps; asked whether the index design causes the failure; (3) merge the 5b PR after the label fix and the hindcast upload | Owner | Recorded in `PLAN.md` (M6), `STRAIN_INDEX.md` §8, `NEXT_SESSION.md` |
| 2026-11-15 | Hindcast risk files had not been uploaded (local only); uploaded to `derived/<region>/milestone5b_v1/` (8 files, 205 MB) and checked on Hugging Face | Agent (own gap) | Done |
| 2026-11-15 | Post-hoc illustration for the owner's design question: the CA index caught the 2008 and 2020 lightning ignition bursts (0.5–0.9) but not the weeks of burning after them; high on 28 % of the 200 busiest active-fire days. Does not change the verdict | Agent | Disclosed in `STRAIN_INDEX.md` §8 |
| 2026-11-18 | **Owner:** v1 scope, from the agent's ranking by return per day of work. Kept: hybrid, ensemble on 6 models, time of emergence, optional change drivers, one combined audit, core website with decade slider, fire-season replay (including a weak season), README, CI. Moved to "After v1": more climate models, KBDI, California test/redesign, firefighting/fire size, live map, pipeline tooling, yearly slider, per-location drivers, "Ask the map" | Owner | `PLAN.md` restructured |
| 2026-11-18 | Design check of the hybrid (owner asked the agent to launch it; neutral template brief): go with changes, findings 5.1–5.6. The agent's own check C could not fail (MBCn already passed it) | Reviewer | Design revised; owner confirmed the checks and outcome table on 2026-11-19 |
| 2026-11-19 | Interpretation, fixed before the checks ran: in check D the H-all reference also uses the stage-1 baseline years (1992–2014), so every series is compared on the same years | Agent | `m6_hybrid_checks.py` |
| 2026-11-19 | Wet/dry contrast step chose the **pooled** variant: QDM's dry-minus-wet VPD difference is 69 % above gridMET's (median over models; rule 25 %). The tmax half of the rule turned out to be unstable (gridMET's contrast is only 0.37 °C, so relative differences range −2.9 to +6.4); the decision rests on VPD alone, which clears the rule by itself | Agent, pre-stated rule | `hybrid_contrast.csv` |
| 2026-11-19 | CI added (GitHub Actions, pytest on every push and PR); tests pass in a clean clone with no raw data | Agent | `.github/workflows/tests.yml` |
| 2026-11-19 | Replay seasons chosen by the pre-stated rule (`m10_replay_rules.md`): California showcase 2020, miss 2015 (model ranked it 10th of 10, observed 4th); Southeast showcase 2016, miss 2015. The Southeast's "miss" is mild (rank difference 2): the model ranks Southeast seasons almost perfectly, so no season was a bad miss | Agent, pre-stated rule | `season_selection.csv` |
| 2026-11-19 | Bug in the hybrid checks script: the P1 lag-1 statistic was NaN for every series (one cell with no valid pairs made the median NaN). Caught on the first model's partial output; run stopped, fixed (cells with ≤ 30 valid pairs skipped, NaN-aware median) and restarted from scratch; no check result had been computed. P1 here uses fire-season day pairs only, so gridMET's value (0.62) differs from Milestone 2's all-days 0.72; all methods use the same definition | Agent | Fixed before results |
| 2026-11-19 | Hybrid checks: **all pass** in all 6 Southeast models (A rain identical; B closes 73–86 % of the heat–dry-air gap; C clustering kept, log ratio vs QDM −0.054 free / +0.010 constrained vs MBCn's −0.171 / −0.104; D 0 of 12 flags; E closest to gridMET-driven risk of all three, 0.086 vs QDM 0.122, MBCn 0.176). P1 and P2 auto-passed because MBCn showed no fire-season persistence loss (QDM's own VPD persistence is below gridMET). Reported, not tested: in summer the hybrid lowers VPD lag-1 by up to 0.05 (MRI-ESM2-0, MIROC6). Per the owner-confirmed table, the hybrid becomes the Southeast's main input; stage 2 started | Pre-stated rules | `hybrid_checks.csv` |
| 2026-11-19 | Stage 2 run one climate model at a time (download → project → delete its scenario files) because 11 GB of downloads plus 3 GB of new risk files left too little disk; total downloaded for M6 13 GB (budget 20 GB). Hybrid risk files backed up to the private dataset (3.3 GB) | Agent | Disk space |
| 2026-11-19 | Adding a method to an existing run no longer overwrites that run's tables: `projections.py` and `strain_index.py` now write `_<method>` files with `--methods`, and the ensemble/site scripts read all of them. Checked: California's ensemble tables reproduced exactly | Agent | "Outputs are never overwritten silently" |
| 2026-11-19 | Bug: the risk-weighted emergence share was NaN in the Southeast (one cell with no data made the sum NaN). Fixed with NaN-aware sums; California's values unchanged | Agent | Caught on first read of the SE table |
| 2026-11-19 | Two of my own sentences in the SE ensemble write-up corrected before commit: "no cell emerges by 2050" (actually ≤ 0.3 %), and a reason for late emergence downgraded from [Likely] to [Guessing] because it wasn't tested | Agent | Self-check against the tables |
| 2026-11-19 | Built the website (M9 core) and the fire-season replays (M10) while long runs were going, before the combined audit, against `PLAN.md`'s order and without a CHANGELOG entry. Nothing was published; both are updated with the audit fixes (audit finding 6.9) | Agent | Departure caught by the audit |
| 2026-11-23 | **Owner:** merge Milestone 6 (PR #10); launch the combined audit | Owner | — |
| 2026-11-23 | Combined audit (independent reviewer, neutral brief): the numbers match the tables; claims overstate in places. Findings 6.1–6.9 | Reviewer | `docs/audits/2026-11-23_combined-results/` |
| 2026-11-23 | **Owner:** 6.1 qualify the SE "validated" label; 6.2 SE baseline from 1993; 6.3 show the stricter S/N ≥ 2 numbers now, settle wording later; 6.4–6.7 as recommended; 6.8 deferred; new standing rule: wording-only decisions go to `docs/PRESENTATION_BACKLOG.md` | Owner | Agent recommendations, owner's sequencing |
| 2026-11-23 | **Owner (privacy sweep):** keep the history as is (the personal email on 4 early commits and the legacy paths are acceptable); describe the private log in `CLAUDE.md` as a decision log only | Owner | — |
| 2026-11-23 | 6.2 implemented as a config setting (`periods.summary_baseline`) read by every summary step; the ensemble now recomputes its change tables from the yearly summaries and saves them with its outputs. California reproduces its committed tables to floating-point rounding; the Southeast's new numbers match the reviewer's independent recomputation exactly | Agent | `milestone6_v2` |
| 2026-11-23 | Consequence of 6.2: at +2 °C the temperature-free fire-season result (×1.04) no longer has 5 of 6 models agreeing on an increase (4 of 6); QDM alone gives ×0.97. Stated in README and ENSEMBLE.md | Agent | From the v2 tables |
| 2026-11-24 | **Owner:** build two website versions from one brief (A: the agent's default approach and skills; B: plus Emil Kowalski's skills, GSAP skills, Anthropic frontend-design and Vercel's guidelines) to see what the design skills change; decade animation for v1, yearly later; replays animated in the browser | Owner | Agent researched the skill packs and recommended B's set |
| 2026-11-24 | Correction by the agent: `frontend-design` had been described as part of the default approach; it isn't installed in this environment, so it went into B only | Agent | Honest framing of version A |
| 2026-11-24 | **Owner:** the final website becomes an analysis report (findings first, explorers further down); design deferred to just before publication; the merge of B with A's pieces is paused | Owner | Avoids redoing the merge work under a new format |
| 2026-12-08 | **Owner:** website structure. One long page with scroll effects; California as the headline region; no code. Order: the question and three finding cards with a very small notice; the full explorer; the key findings; then expandable sections (the question and what is predicted, data, how the model works, accuracy). No sections for checks, limits or Built with AI. Must work on phones | Owner | From the agent's draft structure, which the owner cut and reordered |
| 2026-12-08 | Kept short caveats (starts only, raw scores, the Southeast validation months) next to the findings they qualify, although the limits section was cut, so no headline reads stronger than the audited tables. The opening card uses the audited emergence wording, not "clearly left today's range" (audit finding 6.3) | Agent | Honesty rules in `docs/site/BRIEF.md` |
| 2026-12-22 | **Owner:** make the repository public now and host the site on GitHub Pages; keep refining the visuals in public; no licence; skip the wording backlog except the README sentence on the owner's role | Owner | Agent laid out the downsides (irreversible, everything visible, no licence, wording overstatements) |
| 2026-12-22 | Privacy sweep re-run before going public (all 158 commits): clean apart from items the owner accepted on 2026-11-23; one commit message and a .gitignore comment mention that private interview notes are kept out of the repository (existence only) | Agent | Read-only check |
| 2026-12-25 | Milestone 13 rules drafted before any download. Found while drafting: Milestone 6's checks C, P1, P2 and E tested the six-model median (D a count across the six), and C, P1, P2 and E applied per model would reject models already in use, so per-model limits were written (proposed, owner to approve) | Agent | `docs/analysis/m13_model_selection.md` |
| 2026-12-25 | **Owner:** (1) exclude climate models that warm outside the IPCC "very likely" TCR range; (2) data budget around 80 GB for the whole project with no hard limit, and keep files that may be needed again; (3) independent design check of the Milestone 13 rules | Owner | The agent had recommended a per-milestone 20 GB count; the owner set a project-wide guideline and the keep-or-delete rule |
| 2026-12-25 | **Mistakes caught by the Milestone 13 design check:** the agent's "real or luck" test compared medians and could never say "real" with 9 or 10 models; scripts could overwrite published tables; Southeast summer wasn't screened. All reviewer fixes made | Reviewer found; owner approved the fixes | The agent repeated the first finding with its own simulation before accepting it. The agent also chose the summer limits, the third overlapping pair and the near-miss tolerance |
| 2026-12-29 | **Found:** the final fire model was never backed up; only its output files were. Rebuilt under the rules written on 2026-12-25: it reproduces the stored risk exactly (largest difference 0 on 32 million cell-days, both regions, both versions). It is now in the private dataset | Agent | The test can fail: comparing the two different fire-model versions gives "different" |
| 2026-12-29 | **Mistakes by the agent during screening:** (1) ran a Southeast job beside another job and ran out of memory (nothing lost; the check was rerun); (2) two downloads were not recorded, or recorded under the wrong milestone, in the download count (corrected; the total is right) | Agent | Southeast jobs take 6-9 GB of the 15 GB |
| 2026-12-29 | **Two weak spots in the screening rules, found before the affected results were read; limits not changed:** the impossible-days limit was set from Southeast values only, and in California the current six reach 0.083 % of the 0.1 % allowed; the California strain check has to use the 1991-2014 baseline (as in the Southeast), because the published version needs future files | Agent | All six current models were put through the California screen as a control. None is flagged on the 1991-2014 baseline; the published version flags MRI-ESM2-0 once |
| 2026-12-29 | FGOALS-g3, in use since Milestone 1, has no unit label in its `tasmin` files. The values are clearly kelvin (229-308, like every other model), so results are unaffected; read strictly, the new file check would reject it | Agent | Found by the control run. No candidate has this problem |
| 2026-12-29 | Southeast corrections in the screening run on several processors. The random numbers are tied to each cell's position, so the result is identical to a single run (test, and the control run matches the published numbers) | Agent | About 4 minutes per model instead of about 11 |
| 2026-12-30 | **Owner:** add all four climate models that passed the screen (NorESM2-MM, CNRM-ESM2-1, GFDL-CM4, TaiESM1), giving 10 in total. Trial run on a current model first, then future data one model at a time | Owner (agent's recommendation) | GFDL-ESM4 (borderline) isn't added: it shares its atmosphere with GFDL-CM4 |

## Agent-side notes: Milestone 3 revisions after audit 2
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-04 | The PR overstated three things: "weather explains part of the rise in big-fire share", "within the fire season, place can't do the work", and "no score above 0.95, so no leakage" | Audit 2 | Wording corrected in `docs/MODEL.md` and the PR; lightning-only cross-check added |
| 2026-11-04 | Benchmarks were handicapped: an over-shrunk climatology, and only the ML models were recalibrated | Audit 2 | Stronger climatology, equal recalibration, log-likelihood skill, per-year table |
| 2026-11-04 | Freeing temperature (decision F) cut the warming response sharply (CA ×1.37 → ×1.21, SE ×1.29 → ×1.05 for +2 °C) with identical skill | Agent, testing the consequence of F before reporting | Warming test committed (`scripts/warming_test.py`); raised as finding 2.9 and owner decision J |
| 2026-11-04 | The calibration choice had been made on California only, after seeing test results | Audit 2 | Rule written before running, applied per region on validation years only (`scripts/select_calibration.py`); the Southeast now uses sigmoid |

## Agent-side notes: Milestone 5b preparation (2026-11-06)
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-06 | The PSA-to-GACC agreement check read 2.3 % for the Southeast: the code took the last 4 letters of the GACC unit ID, but the Southern Area's ID is `USGASAC` while cells use `SACC` | Agent, from an implausible number in its own output | IDs translated through the GACC layer, which has both columns; agreement is 100 % in both regions |
| 2026-11-06 | The parser for the NICC report's yearly PL table silently dropped the 2023 row, because the report's row doesn't add up (364 days) | Agent, noticing 2023 missing from the comparison | Inconsistent rows are kept and flagged (`consistent` column), never dropped |
| 2026-11-06 | A synthetic test produced a negative fire duration, which would break the fill | A pytest warning (log of zero) | Containment before discovery is now treated as a missing date and counted (`cont_invalid`); real data has none |
| 2026-11-06 | The brief said to "rebuild 2023–2024 from the NICC change dates", but Milestone 1 had already done it | Agent, reading `download.py` before writing new code | Audited and cross-checked the existing file instead of duplicating the parser |

## v2 decision log: Milestone 5b preparation (agent decisions within the plan)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-06 | Restore only boundaries, FPA-FOD and PL from Hugging Face (53 MB); download the PSA layer and NICC reports (27 MB transferred) | Agent (owner's brief) | Nothing else is needed without projected risk |
| 2026-11-06 | Fill missing durations by predictive mean matching (size, year, season, cause, owner), 50 draws, with drop/low/high scenarios carried into every output | Agent; **owner decides (M)** | Durations depend strongly on all of these; copying real durations keeps the long tail; the masking test shows no bias |
| 2026-11-06 | Proposed: a unit is extreme when ≥ 50 % of its cells are; a day is high-simultaneity at the run's own baseline 95th percentile of the count | Agent; **owner decides (N)** | Size-neutral across PSAs of 5–132 cells; consistent with "extreme relative to each model's own baseline" |
| 2026-11-06 | Validation design fixed before any risk was seen: day-by-day tests only on the observed-weather hindcast; primary fire test on 2015–2024 (out of sample); every result repeated under low/high fills | Agent; owner to approve | Avoids choosing tests after seeing results; climate-model days don't match real days |
| 2026-11-06 | The 5a daily risk file layout is taken from the 5b brief, because `docs/NEXT_SESSION.md` on main doesn't document it; the reader fails loudly on any other layout | Agent | 5a isn't merged; the reader must be checked against real 5a files in 5b proper |

## v2 decision log: owner decisions on the strain index (2026-11-06)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-06 | **N.** Index = per-unit extremes (expected large-fire starts above the unit's own baseline 95th percentile), **weighted** by the fire load of each unit's extreme days. Headline: the weighted share of the region's fire threat under extreme conditions. Agent additions: model-based weights (not the fire record); plain count as a secondary; future-period weights as a sensitivity; deserts kept at low weight | **Owner** (overruled the agent's equal-weight proposal; designed the replacement) | A desert's extreme day isn't a forest's: CA's desert PSAs hold 24 % of cells but 1.5 % of large-fire activity. Relative thresholds keep each climate model's bias in check |
| 2026-11-06 | **M.** Recover real containment dates from other fire records before filling; fill only the remainder (PMM with low/high scenarios) | **Owner** (chose option B over the agent's recommended A) | Real records beat statistical proxies where they exist |
| 2026-11-06 | Start a private decision log outside the public repository; future sessions propose entries, and the owner approves each one | Owner | Kept outside the repository; must stay private when the repo is published |

The options considered for N:

| Option | Raised by | Strength | Weakness |
| --- | --- | --- | --- |
| Equal-weight count of units with ≥ 50 % of cells above their own 95th percentile | Agent (first proposal) | Cancels climate-model bias; size-neutral | Counts a desert's worst day the same as a forest's |
| Absolute expected fire load with one fixed threshold | Agent (after the owner's critique) | Reflects real fire demand | Gives up bias cancellation; needs well-calibrated absolute risk |
| **Relative extremes, weighted by fire load (chosen)** | **Owner** | Keeps bias cancellation and reflects where fire comes from | Weights frozen at baseline (sensitivity added); a few units dominate (plain count kept) |

## Agent-side notes: containment-date recovery (2026-11-06)
| Date | What happened | Caught by | Fix |
| --- | --- | --- | --- |
| 2026-11-06 | ICS-209-PLUS mixes two date formats in one column. pandas guessed one and silently blanked ~95 % of dates, which first made the reports look nearly useless (50 of 771 fires dated) | Agent, from an implausibly low match count | Explicit mixed-format parsing (`containment.parse_dates`), plus a test |
| 2026-11-06 | WFIGS looked like an independent second source, but its containment dates equal FPA-FOD's on 99–100 % of fires: it is where FPA-FOD's recent dates come from | Agent, from the exact agreement | Used only for the 5 fires it dates; reported as not independent |
| 2026-11-06 | Raw ICS-209 "100 % contained" dates would have undercounted CA fire-days by 28 %: for long federal fires, FPA-FOD's date falls weeks after the last report | Agent, comparing totals as well as per-fire agreement | Report-anchored fill (copies FPA-FOD durations of fires with both dates), chosen by 5-fold cross-validation |
| 2026-11-06 | WFIGS stores times in UTC, so evening containments would land on the next day | Agent, before comparing dates | Converted to local dates by state time zone, plus a test |

## v2 decision log: containment-date recovery (agent decisions within decision M)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-06 | Link only by published IDs (`ICS_209_PLUS_INCIDENT_JOIN_ID`; InFORM's national fire ID); no name, date or location matching | Agent | Exact links can't create false matches |
| 2026-11-06 | Order of evidence: WFIGS date as is > report-anchored fill > plain fill; every fire labelled `cont_source` | Agent | Cross-validation: the anchored fill halves per-fire error and stays unbiased; raw report dates are biased for long fires |
| 2026-11-06 | Keep 10 donors (3/5/10 gave the same accuracy) | Agent | Avoids tuning on noise |

## v2 decision log: owner decision O (2026-11-08)
| Date | Decision | Made by | Reasoning |
| --- | --- | --- | --- |
| 2026-11-08 | **O.** Approve the strain-index validation design, adding pre-stated weak/moderate/strong grades; "validated" requires a pass and at least a moderate grade | Owner (agent recommendation B) | A "correlation above zero" pass can be met by a barely related index; grading prevents overselling without adding tests |

