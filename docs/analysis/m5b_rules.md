# Milestone 5b: implementation choices stated before running

Committed 2026-11-11, before any strain-index value was computed on hindcast or projected risk. `docs/STRAIN_INDEX.md` §5–6 fixes the design. This page records only the details it left open, and the rule for the MBCn-hybrid decision (owner, 2026-11-11). Code: `src/wildfire/strain_run.py`, `scripts/strain_index.py`.

## Inputs
- **Projected risk:** 5a's daily risk files, version 1, both regions.
  - QDM is the main input (owner decision 3b); MBCn is a sensitivity.
  - Both fire-model versions; all 6 climate models × 2 scenarios.
- **Hindcasts** (§6, amended 2026-11-10):
  - **H:** gridMET 1991–2024 scored with 5a's 1992–2014 fits.
  - **H-all:** the same scored with the all-years refit.
  - Both temperature versions. Written as daily risk files in 5a's layout.
- **Units:** PSAs (`strain_prep_v2/cells_psa.csv`, matched to 5a cells on lat/lon).
- **Fills:** the prep's `low`, `central` and `high` containment fills.

## Validation details (§6.1–6.2)
- **Baselines:** H uses 1992–2020; the projected runs use 1991–2020 (`periods.baseline`). Days with no risk (before May 1992) are dropped.
- **High days in validation:** a day is "high" when the trailing 7-day mean index is at or above *that smoothed index's own* baseline 95th percentile. The same rule applies to the 1- and 14-day sensitivities. Yearly high days count these.
- **Day-of-year anomalies (6.2):**
  - each series minus its own mean for that day of year over 1992–2024, smoothed over 31 days (circular);
  - fire-season months only (`region.fire_season_months`);
  - Spearman ρ.
- **Calendar benchmark (6.1):** as written: the share of other years at PL ≥ 4 on that day of year, with each year's indicator smoothed over 31 days.
- **Bootstrap:** 2,000 year-block resamples, 90 % interval. The unit-level AUC uses 500 resamples, for cost; it is secondary and can't change a verdict.
- **Unit-level AUC (secondary):**
  - for each PSA-day in the fire season, 2015–2024: x = the PSA was extreme on any of the 7 days ending that day; y = at least one ≥ 1,000-acre fire was discovered in that PSA on days t+1 to t+7.
  - The extreme flags don't depend on the weighting, so it is computed once.
- **Verdicts:** each fire-model version (tfree, tcons) and each weighting (starts, duration, acres) gets its own region verdict by §6.4.
  - The headline is the starts weighting.
  - Both temperature versions are reported. Neither is chosen by these results.

## Realism (§6.3)
- **P:** each climate model's 5a QDM run, years 1992–2014 (taken from the ssp245 file; both scenario files share the historical years). MBCn is reported as a sensitivity.
- **Comparison:** against H-all, same years, same fire-model version.
  - Each series' extremes are relative to its own baseline (P: 1991–2020; H-all: 1992–2020).
- **Flag rule:** as written (97.5 % interval of the yearly-mean difference on (b) ≥ 25 % / ≥ 50 % of PSAs extreme, and (d) core season length and longest run).

## Projections
- **Windows:**
  - baseline 1991–2020;
  - mid-century 2041–2070 and late century 2071–2100 per scenario;
  - global-warming-level windows from 5a (`projections.gwl_windows`, both scenarios pooled).
- **Change:** the window's mean per year minus the baseline mean per year, for each run, for:
  - high-simultaneity days;
  - core season length;
  - longest run;
  - regional expected starts (as a ratio).

  Ensemble median, minimum and maximum over runs.
- **Variants:**
  - starts (headline);
  - duration and acres (decision P);
  - plain count;
  - re-weighted with weights from 2041–2070 and 2071–2100.
- **Months:** high days by calendar month are reported per window, because the Southeast season shifts (5a).

## MBCn hybrid: when to recommend building it (owner, 2026-11-11)
- **Compared quantity:** QDM vs MBCn, the ensemble-median change in high-simultaneity days per year (starts index).
- **Windows:** +2 °C and late century under ssp585, each region and fire-model version.
- **Recommend building the rain-preserving hybrid** if, in any of these cases, MBCn's change differs from QDM's by more than 25 % of QDM's change, or the signs differ.
- **Otherwise** the hybrid is not needed for the strain index, and QDM stays the main input.

The owner makes the final call either way.
