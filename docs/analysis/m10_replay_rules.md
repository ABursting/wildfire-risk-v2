# Milestone 10: which seasons the replay shows (stated before looking)

Committed 2026-11-19, before any replay frame or per-season comparison was made. Owner, 2026-11-18: show a strong season *and* one where the model did poorly, so the replay isn't a highlight reel.

## Data
- **Risk:** the hindcast H, temperature-free version: gridMET scored with the 1992–2014 fit (`derived/<region>/milestone5b_v1/hindcast_H_tfree.nc`). It is the only risk series whose days are real days, and 2015–2024 were never used to fit it.
- **Fires:** FPA-FOD ≥ 100-acre fires (the model's label), shown on their discovery day and sized by final acres.
- **Season:** each region's fire-season months (`region.fire_season_months`).
- **Perimeters:** CAL FIRE perimeters are not used in v1. Ignition points only; perimeters are a later addition.

## Choosing the seasons (per region, from 2015–2024 only)
For each year, compute:
- **model:** expected ≥ 100-acre starts in the fire season, the sum of daily risk over cells and days;
- **observed:** ≥ 100-acre fires discovered in the fire season.

Then:
- **Showcase season:** the year with the most observed starts.
- **Miss season:** the year with the largest absolute difference between the model's rank and the observed rank among the 10 years. Ties go to the larger relative difference.

If both rules pick the same year, the miss season is the next-largest rank difference.

## What is shown with each replay
- The year, the rule that picked it, and both numbers (model expected vs observed starts).
- The label "research model, raw scores; not an official forecast".
