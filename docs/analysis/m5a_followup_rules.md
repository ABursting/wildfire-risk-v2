# Milestone 5a follow-up checks: rules stated before running

Committed before any of these checks ran (2026-11-10). Owner decisions after the results audit of Milestones 4–5a ([report](../audits/2026-11-10_milestones-4-5a/report.md)): 1a, 2b, 3b, 4a+4b, 5 as recommended.

All checks use QDM bias correction, all 6 climate models, both scenarios, and score the same corrected weather with every fire-model variant at once, so differences between variants come from the fire model alone. No daily risk files are written; only yearly and monthly summaries. Script: `m5a_followup_checks.py`.

## Check 1: refit sensitivity (owner decision 4a, 4b)
Variants: the published all-years refit (1992–2024) and the saved 1992–2014 fits, for both temperature-free (tfree) and temperature-constrained (tcons), in California and the Southeast.

**Rule (approved by the owner):** for each region, fire-model version and warming level (+1.5, +2, +3, +4 °C), if the 1992–2014 fit's six-model median fire-season ratio lies outside the min–max range of the refit's runs at that warming level, both fits go into the headline range. Otherwise the 1992–2014 fit is reported as a sensitivity row next to it. The same comparison is reported for the whole-year ratio but does not trigger the rule.

## Check 2: dry-spell safeguard in the other fire models and region (owner decision 1a)
Variants: tfree and tcons refit on 1992–2024 with the `dry_streak`, `vpd_mean_30d` and `vpd_mean_30d_anom` safeguards switched off (all else identical). California tfree was measured on 2026-11-10 (`drytest_*.csv`); this adds California tcons and both Southeast versions.

**Rule:** the decision stays "document only" (owner, 1a). The claim in `PROJECTIONS.md` is written per fire model and region if any one's median share of the increase removed (at +2 °C, +3 °C or late-century SSP5-8.5) differs from California tfree's by more than 10 percentage points; otherwise one sentence covers all. If any variant's ensemble-median drop exceeds the tfree–tcons gap at the same window, it is raised with the owner, because that reopens the question of a third model version.

## Check 3: why Southeast March risk barely rises (owner decision 2b)
Late century (2071–2100), SSP5-8.5, Southeast, tfree and tcons. For each group of inputs, remove its *average* climate change: for each cell and calendar month, shift the future values by the difference between the future and 1991–2020 monthly means, keeping day-to-day variation (clipped to valid ranges). Then rescore. Groups:
- temperature: `tmax`, `tmax_mean_7d`, `tmax_mean_30d`, `tmax_mean_30d_anom`
- air dryness: `vpd`, `vpd_mean_7d`, `vpd_mean_30d`, `vpd_anom`, `vpd_mean_30d_anom`
- rain: `pr_sum_7d`, `pr_sum_30d`, `pr_wateryear_to_date`, `pr_prev_wet_season`, `dry_streak` and their anomalies
- greenness: `gsi`
- wind: `wind`, `wind_p95_30d`, `wind_p95_30d_anom`

A group's contribution is (March ratio with that group's change removed) minus (full March ratio), median over the 6 models. Interactions mean contributions need not add up.

**Reading, fixed in advance:** the group whose removal raises tfree's March ratio the most is named as the main cause of the March drop.
- temperature, *and* its contribution in tfree exceeds tcons's by more than 0.10: "mostly the temperature-free model's learned hot-means-summer shortcut", treated as a suspected artefact (audit findings 2.4 and 4.1);
- greenness: "mostly earlier spring green-up";
- rain: "mostly wetter springs";
- air dryness or wind: reported as found.

If two groups are within 0.03 of each other, both are named. All months are reported, not only March.

## Not covered
MBCn (QDM only, for cost); fit-to-fit noise (one fit per variant).
