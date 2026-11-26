# Shared copy for site versions A and B

Both versions use this text so that differences come from design, not wording. Keep the meaning and every qualifier; you may split, shorten headings, reorder within a page, or turn a sentence into a label or tooltip. Never add a number that isn't read from `site/data/`. Wording is provisional (owner's backlog: `docs/PRESENTATION_BACKLOG.md`).

## Site
- **Title:** Wildfire Risk Futures
- **Subtitle:** How the chance of a large wildfire starting changes as the climate warms: California and the Southeastern US.
- **Standing notice (must stay visible on the map page):** Research model, not an official fire-danger forecast. Numbers are relative changes in modelled risk of large (≥ 100-acre) fire *starts*; fire size and burned area are not projected.
- **Footer:** Data: NEX-GDDP-CMIP6 (6 climate models), gridMET, FPA-FOD 7th edition, NIFC. Code: wildfire-risk-v2 (https://github.com/ABursting/wildfire-risk-v2). Links to "Methods & limits" and "Built with AI".

## Controls
- Region: California · Southeast
- Views: Change (by warming level or period) · By decade · When it emerges · Beyond past weather
- Warming level or period: +1.5 °C · +2 °C · +3 °C · +4 °C (only 3 model runs reach it) · 2041–70 middle emissions · 2041–70 high · 2071–2100 middle · 2071–2100 high
- Emissions: Middle (SSP2-4.5) · High (SSP5-8.5)
- Fire model: Temperature-free · Temperature-constrained
- Fire-model help: Two fire models are carried as a range. The temperature-free model learns any effect of heat from the data; the constrained model is not allowed to lower risk when it gets hotter. The data can't choose between them. Most of the gap between them comes from the models' dry-spell safeguards.

## Map explanations (legend / view notes)
- **Change:** Fire-season risk relative to {baseline} (median of 6 climate models). Dots or another clear mark: fewer than 5 of 6 climate models agree on the direction. At +4 °C: rests on only 3 model runs.
- **Southeast note (Change and By decade):** Today's fire season only (Feb–Apr, Oct–Nov). Risk also shifts into May–October: see the whole-year numbers.
- **By decade:** Fire-season risk relative to {baseline}, decade by decade (each frame is a 10-year mean; the map has no data between frames).
- **When it emerges:** Year the 21-year average rises more than one typical year-to-year swing above today's (median of models). Grey: fewer than 4 of 6 models emerge by 2090. By 2090: {share S/N≥1} of cells. With the stricter test (two swings): {share S/N≥2}. At one swing, about half of individual years still look normal.
- **Beyond past weather:** Late-century fire-season days hotter (30-day mean) than the place's 1992–2014 record.

## Place panel (after a cell is picked)
- Prompt: Pick a place. Click the map to see how risk changes decade by decade there, with the spread across six climate models.
- Chart caption: Fire-season risk relative to {baseline}, by decade. Line: median of 6 climate models; band: their range. {fire model} model. Middle and high emissions.

## Region at a glance
- Risk relative to {baseline}: fire season ({months}), median of 6 climate models with range · whole year, median. Rows: +1.5 °C, +2 °C, +3 °C, 2071–2100 middle emissions, 2071–2100 high emissions.

## Simultaneous extreme fire weather
- Use `summary.strain_note` when present (Southeast). Otherwise (California): Days per year when an unusually large share of the region's fire threat is extreme at once. **Not validated as firefighting strain**: in tests it did not track how many fires were burning. Shown as fire-weather overlap only.
- Chart: high days per month, {baseline} vs 2071–2100 (selected emissions).

## Replays
- Heading: Replay: the model against real fire seasons
- Intro: Daily modelled risk on observed weather, with real large fires appearing as they were discovered. These years were never used to fit the model. One season where it did well and one where it did poorly, chosen by a rule written in advance.
- Per season title: "{Region} {year}: Busiest season (most large-fire starts)" or "{Region} {year}: Season the model got most wrong".
- Per season caption: Fire season: model expected {model_expected_starts} large-fire starts; {observed_starts} observed. Model ranked it {model_rank} of 10 years, reality {observed_rank} of 10.
- Note: Colours are the model's raw daily score on a log scale (compare places and days, not absolute chances). Circles: fires ≥ 100 acres on their discovery day, sized by final acres.

## Methods & limits page
Use the text of `site/v0/methods.html` (headings, list items, wording) as the content.

## Built with AI page
Use the text of `site/v0/ai.html` as the content.
