# Design check: Milestone 6 Southeast MBCn hybrid (2026-11-18)

- **Audit type:** design check.
- **Scope:** `docs/analysis/m6_hybrid_design.md` (commit d94553f, branch `milestone-6-ensemble`), the code it reuses (`src/wildfire/mbcn.py`, `bias.py`, the `milestone2.dependence_stats` and `projections.clustering_check` statistics), and the 5a/5b tables it cites. Previous audit: 2026-11-10.
- **Step 0:** the request matches the plan. `PLAN.md` Milestone 6 Step 1 asks for a design check first, because this is a new method and a download of more than 5 GB. Nothing has been run or downloaded yet.
- **Independence:** I did not read `docs/AI_PROCESS.md`. I ran only toy examples on synthetic data and reread existing tables. Nothing was downloaded.
- **Report saving:** the reviewer could not write files as a subagent, so the building agent saved this text verbatim.

---

## Part A: for the owner

### Verdict
The idea is sound and well documented. Keeping rain exactly as QDM made it is a clean way to protect dry spells, and writing the checks down before any code or data exist is good practice. **But the check that is meant to catch the main risk (clustering of extremes, check C) cannot fail as written: plain MBCn, the method the hybrid is supposed to improve on, already passes it.** My toy tests also suggest the hybrid will still loosen how heat and dry air persist from day to day and spread across space, roughly as much as MBCn does. **Go with changes:** fix check C and add two weather checks before running. Staging the download is also worth doing.

### Findings, most serious first

**1. Check C passes plain MBCn, so it cannot detect the problem it guards against.** High · Certain
- **What:** check C passes if the hybrid's distance from gridMET (cells extreme at once on the 99th-percentile day) is no more than 0.05 worse than QDM's. Applied to the existing 5a table, **full MBCn passes**: 0.078 against a threshold of 0.141 for the temperature-free model, and 0.116 against 0.120 for the temperature-constrained model.
- **Why it happens:** in 4 of 6 climate models, QDM puts *too many* cells in extreme risk at once (1,090–1,219 cells vs about 1,045 in gridMET). So when MBCn lowers that count, it often moves the number closer to gridMET. The "830 vs 1,045" quoted in the design is true only for ACCESS-CM2 and EC-Earth3.
- **What does show the loss:** comparing each method with QDM for the same climate model. MBCn lowers the count in every model, by 13–19 % (log −0.14 to −0.21, temperature-free).
- **Why it matters:**
  - C decides whether the hybrid becomes the Southeast's main input, and whether the H2 fallback is ever tried.
  - Check A can only fail through a bug, and check B will almost surely pass (see 2). So with C as written, **check D alone decides the outcome.**
- **What a professional would do:** add a paired test against QDM, model by model. For example, the hybrid must recover at least half of MBCn's clustering loss: median over models of log(hybrid/QDM) ≥ ½ × median log(MBCn/QDM), which is −0.086 for the temperature-free model. Keep the distance from gridMET as a reported number.
  - **Your choice:** which reference counts as "right", QDM's own spatial coherence or gridMET. Each answers a different question. I recommend the paired test for pass/fail, because the question C asks is "did we bring back MBCn's side effect?"

**2. The hybrid will probably still loosen day-to-day persistence and spatial coherence of heat and dry air.** Medium-High · Likely (toy evidence, not real data)
- **Toy setup:** 60 cells, 24 years, observed heat–dry-air link 0.8, climate-model link 0.2.
- **What the toy shows:**
  - The hybrid restores the link fully: 96–98 % of the gap closed. So check B will very likely pass.
  - Rain and dry spells stay exactly as QDM made them.
  - But the day-to-day persistence of VPD falls as much as under full MBCn (lag-1 autocorrelation 0.633 → 0.599; MBCn 0.602). So does the agreement of VPD between neighbouring cells (0.885 → 0.844; MBCn 0.848).
- **Cause:** sampling noise in MBCn's per-cell fitting. Each cell is fitted separately, so the noise differs from cell to cell.
  - When the observed and model links are already equal, so nothing needs correcting, the loss still appears.
  - The loss shrinks as samples grow: persistence drops 0.07 with 12 years of data, 0.03 with 24 and 0.01 with 96.
  - Splitting days into wet and dry groups *shrinks* the samples (wet groups are about 200 days), which makes the noise worse.
  - The literature finds the same: MBCn-type methods give "usually weak temporal dependencies compared to observations" (François et al. 2020).
- **Why it matters:** the fire model uses 7- and 30-day VPD averages. If day-to-day persistence weakens, those averages swing less, which compresses the top of the risk distribution. That is consistent with MBCn's 13–20 % low historical risk: its p99 risk is 0.0040–0.0059 against gridMET's 0.0064 (`historical_check.csv`). The design's expectation that losses will be "less than under MBCn, because rain no longer moves" may hold for the rain-driven part of the risk, but not for heat and dry air.
- **What a professional would do:**
  - Add two pass/fail weather checks, computed with the existing `dependence_stats`: lag-1 autocorrelation of VPD, and the spread of 30-day VPD anomalies. Each checks the hybrid against QDM and gridMET (gridMET: 0.717 and 0.149).
  - Enlarge each fitting sample: fit on the target month plus its neighbouring months (a 3-month window) and apply the result only to the centre month. This is standard practice in bias correction.
  - A modest extra option is fewer iterations. In the toy, 10 iterations instead of 20 still close 95 % of the gap with slightly less loss.

**3. The pre-stated decision table has gaps, and its consequences were not chosen by you.** Medium · Certain
- **Gaps:**
  - It says nothing about B passing while **D fails**, which is the case most likely to need a judgement.
  - Check E (risk level) is "reported only", even though MBCn's low historical risk is one of the stated reasons for the hybrid.
- **Who chose the rules:** decision B (CHANGELOG, 2026-11-15) was your decision to *build* the hybrid. The rule "if A–D pass, the hybrid becomes the Southeast's main input" was written by the agent.
- **What a professional would do:** add a row for every combination of results. Then have you explicitly confirm the table, including what counts as main input, before any run.

**4. The hybrid cannot correct how much drier and hotter dry days are than wet days.** Medium · Likely on the mechanism, Guessing on the size in real data
- **Why:** within each wet or dry group, the values stay exactly QDM's. So if a climate model makes its dry days not much drier than its wet days, the hybrid keeps that error. Full MBCn would fix it.
- **Toy evidence:** with such a model, the hybrid kept QDM's dry-minus-wet VPD difference (0.10 against 0.36 observed). MBCn reached 0.27.
- **A variant that fixes it:** rank the corrected values across the whole month instead of within each group. In the toy this reached 0.36, with rain still exactly QDM's. This limitation is missing from "What H1 still can't do".
- **What a professional would do:** measure the dry-minus-wet VPD and tmax differences, QDM vs gridMET, in the historical run. This is cheap. Pre-state that if QDM is clearly off, the pooled variant is used, after its own unit tests.

**5. Download in two stages.** Low-Medium · Certain (code), Likely (sizes)
- **Why it works:** in `mbcn.py`, the historical run's correction depends only on gridMET and the historical run, never on the future blocks. So checks A–E need only the historical files: about 12 % of the 13 GB (24 of 196 model-years).
- **What a professional would do:** download the historical runs first, evaluate and record the checks, then download the scenarios. This saves about 11 GB if the hybrid is dropped, and still downloads nothing twice.

**6. Smaller points.** Low · Certain
- **The code can't be reused as-is:** `apply_mbcn` needs the same number of days in every cell, but wet/dry groups differ from cell to cell. The hybrid needs a per-cell loop or a new wrapper. The toy timing (about 5 ms per cell, group and month) suggests about 4 minutes per model for the historical run, and perhaps 2–3 h extra in total for the projections if run single-threaded.
- **Impossible days:** reshuffling variables separately can create days with tmin above tmax, or VPD above saturation. Print how many such days appear (GSI uses tmin).
- **Summer not checked:** check B looks only at Feb–Apr and Oct–Nov, while projected increases concentrate in May–Oct (finding 4.1). Report May–Sep too, not as pass/fail.

### Done well
- Written down before any code or download.
- Rain is kept exactly and tested as such.
- Every check uses 1992–2014 only, and projections are run only after the checks are recorded.
- 5a files are left untouched, and there is a named fallback (H2, R2D2).
- Cost and data budget are stated. The synthetic tests are well chosen.

### Go / go with changes / stop
**Go with changes.** Before running:
1. Replace or add to check C with a paired comparison against QDM.
2. Add the two persistence checks, and decide whether to fit on 3-month windows.
3. Complete the decision table and confirm it yourself.
4. Measure the wet/dry contrast.

Staging the download (5) is recommended but not required.

---

## Part B: technical appendix

### B1. Check C on existing 5a outputs (`scripts/check_c_on_5a.py`)
Source: `data/published/southeast/milestone5a/milestone5a_v1/clustering_check.csv`. The statistic is count_p99: cells above their own 95th percentile of risk on the 99th-percentile fire-season day, 1993–2014 (`projections.clustering_check`). log(method/gridMET):

| model | MBCn tfree | QDM tfree | MBCn tcons | QDM tcons |
|---|---|---|---|---|
| ACCESS-CM2 | −0.229 | −0.022 | −0.190 | −0.111 |
| EC-Earth3 | −0.227 | −0.073 | −0.230 | −0.161 |
| FGOALS-g3 | −0.087 | +0.104 | −0.138 | +0.047 |
| MIROC6 | +0.016 | +0.154 | −0.094 | +0.062 |
| MPI-ESM1-2-HR | −0.069 | +0.078 | −0.026 | +0.077 |
| MRI-ESM2-0 | −0.054 | +0.152 | −0.067 | +0.031 |
| **median abs** | **0.078** | 0.091 (threshold 0.141) | **0.116** | 0.070 (threshold 0.120) |

- MBCn passes both versions.
- Paired log(MBCn/QDM), tfree: −0.207, −0.154, −0.191, −0.138, −0.148, −0.206 (median −0.173). tcons: median −0.101.
- The proposed paired threshold of half of MBCn's median loss is −0.086 (tfree) and −0.050 (tcons).

### B2. Toy hybrid (`scripts/toy_hybrid.py`, about 12 s)
**Setup:**
- 60 cells on a line, 24 years × 30 days, one calendar month.
- Spatially correlated AR(1) fields (φ = 0.7, length 12 cells), about 30 % wet days.
- Observed tmax–VPD link ρ = 0.8, model ρ = 0.2. The model is empirically quantile-mapped onto the observed values (QDM for the historical run).
- Full MBCn uses `mbcn.mbcn_ranks` and `shuffle`, with rain jittered as in `apply_mbcn`. The hybrid follows design steps 1–5 exactly, per cell. `hybrid_pooled` is the variant from finding 4.
- Means over 3 seeds. The design's unit-test properties are asserted: rain identical, and within-group sorted values equal QDM's.

| model wet/dry contrast | method | ρ(tmax,VPD) | ρ dry days | VPD dry−wet | lag-1 VPD | coherence d=1 | d=5 | dry-spell mean / p95 |
|---|---|---|---|---|---|---|---|---|
| as obs | obs | 0.798 | 0.786 | 0.357 | 0.661 | 0.887 | 0.618 | 5.31 / 16.0 |
| | qdm | 0.259 | 0.195 | 0.341 | 0.633 | 0.885 | 0.605 | 5.03 / 15.7 |
| | mbcn | 0.782 | 0.776 | 0.328 | 0.602 | 0.848 | 0.578 | 4.79 / 14.7 |
| | hybrid | 0.784 | 0.781 | 0.341 | 0.599 | 0.844 | 0.575 | 5.03 / 15.7 |
| weak | qdm | 0.207 | 0.187 | **0.103** | 0.658 | 0.907 | 0.626 | 5.03 / 15.7 |
| | mbcn | 0.778 | 0.782 | 0.274 | 0.622 | 0.866 | 0.592 | 4.76 / 14.7 |
| | hybrid | 0.775 | 0.782 | **0.103** | 0.615 | 0.858 | 0.587 | 5.03 / 15.7 |
| | hybrid_pooled | 0.790 | 0.782 | **0.356** | 0.596 | 0.843 | 0.573 | 5.03 / 15.7 |

**Results:**
- Check B closure for the hybrid: 0.96–0.98 in every seed.
- The toy's count_p99 (60 cells) is too noisy to separate the methods (±0.1 log from seed to seed). Coherence and lag-1 are the clearer signals.

### B3. Mechanism (`scripts/toy_mechanism.py`) and iterations (`scripts/toy_iterations.py`)
**Mechanism.** Model link = observed link (0.8), so the ideal correction does nothing. QDM → hybrid:

| years | lag-1 VPD | coherence d=1 |
|---|---|---|
| 12 | 0.644 → 0.577 | 0.886 → 0.813 |
| 24 | 0.644 → 0.610 | 0.887 → 0.845 |
| 96 | 0.664 → 0.652 | 0.890 → 0.879 |

The loss comes from per-cell sampling noise, and it shrinks with sample size.

**Iterations** (24 years, links 0.2 vs 0.8):

| iterations | B closure | lag-1 VPD (QDM 0.628, obs 0.659) |
|---|---|---|
| 3 | 0.74 | 0.615 |
| 5 | 0.88 | 0.610 |
| 10 | 0.95 | 0.602 |
| 20 | 0.98 | 0.594 |

### B4. Other evidence
- **Historical risk** (`historical_check.csv`, tfree):
  - MBCn: p99 0.0040–0.0059, extreme_cells_mean 62–95.
  - QDM: p99 0.0071–0.0097, extreme_cells_mean 99–148.
  - gridMET: p99 0.0064, extreme_cells_mean 98.
  - QDM is too high and MBCn too low. The hybrid will likely land in between [Likely].
- **Weather statistics for the new checks** (`dependence_check.csv`):
  - lag-1 VPD: gridMET 0.717, QDM 0.585–0.766.
  - sd of 30-day VPD anomaly: gridMET 0.149, QDM 0.103–0.164.
  - Computed by `milestone2.dependence_stats` on fire-season monthly anomalies.
- **Check D** (`milestone5b_v1/realism.csv`): flags QDM 1 of 12 and MBCn 4 of 12, all on core season length, against a pass threshold of ≤ 2. It can discriminate, but only by one or two flags.
- **Stage-download claim:** in `mbcn.qdm_additive`, `h_new` is computed only from `obs` and `hist`, and the rotations come from a seeded generator that doesn't depend on the blocks. So the historical output is the same with or without future blocks [Certain].
- **Equal day counts:** `apply_mbcn` stacks arrays as (days, cells, vars), so every cell must have the same number of days [Certain]. It also fails if a calendar month is absent (found while building the toy; harmless for real data).
- **Literature:**
  - François, B., Vrac, M., Cannon, A. J., Robin, Y., Allard, D. (2020). Multivariate bias corrections of climate simulations: which benefits for which losses? *Earth Syst. Dynam.* 11, 537–562. https://doi.org/10.5194/esd-11-537-2020
  - Vrac, M., Thao, S. (2020). R2D2 v2.0: accounting for temporal dependences in multivariate bias correction via analogue rank resampling. *Geosci. Model Dev.* 13, 5367–5387. https://gmd.copernicus.org/articles/13/5367/2020/

### B5. Process checklist
- **Self-designed checks:** yes, all by the building agent.
  - A fails only through a bug.
  - B almost certainly passes (toy 0.96–0.98, and full MBCn already closes the gap).
  - C as written cannot fail for an MBCn-like loss (B1).
  - D can fail.
- **Timing:** the rules were written before any code or data [Certain: commit d94553f adds only the design file]. Projections come after the checks. Good.
- **Departures from `PLAN.md`:** none. The method matches Milestone 6 Step 1.
- **Owner decisions:** the build decision is yours (CHANGELOG 2026-11-15). The consequence table, including "becomes main input", is agent-written and should be confirmed by you (finding 3).

### Reproduce
From the repo root:
```
python docs/audits/2026-11-18_m6-hybrid-design/scripts/check_c_on_5a.py
python docs/audits/2026-11-18_m6-hybrid-design/scripts/toy_hybrid.py
python docs/audits/2026-11-18_m6-hybrid-design/scripts/toy_mechanism.py
python docs/audits/2026-11-18_m6-hybrid-design/scripts/toy_iterations.py
```
Each runs in under a minute and uses synthetic data or committed tables only.
