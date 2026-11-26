# Version A: build notes

Version A of the Wildfire Risk Futures site, built from `docs/site/BRIEF.md` with the agent's default approach and skills.

**How to view:** serve the `site/` folder with any static server (for example `python3 -m http.server 8000` run inside `site/`), then open `http://localhost:8000/a/`. There's no build step. The pages load data from `../data/`.

**How to test:** run `node site/a/tests/check.cjs` from the repository root. It needs Playwright and Chromium, starts its own static server on a free port and stops it when finished, and writes screenshots to `site/a/screenshots/`.

## Design concept

The idea is **"embers on paper"**. The pages are quiet and warm, with off-white paper in light mode and charcoal in dark mode. Colour is kept for the data. The single ember accent is used for the brand mark, the play controls and timeline progress, and the warning notes. The map is the hero element: one large canvas of 0.25° tiles, with a big decade label that changes frame by frame. Everything else (controls, legend, notes, place panel) sits around the map as plain text and hairlines, so the eye goes to the colours that carry the data.

Pages:
- `index.html`: the map explorer (landing page), plus "The region as a whole", which holds Region at a glance and Simultaneous extreme fire weather.
- `replays.html`: four animated hindcast seasons.
- `methods.html` and `ai.html`: the text of `site/v0/methods.html` and `site/v0/ai.html`, word for word, in a new layout with a sticky table of contents.

Motion:
- The decade animation plays once on arrival (unless reduced motion is on). Cell colours ease between decade frames over 700 ms, and each decade is held for about 1 s. The large decade label swaps in one step with a short blur-in. It never counts through years.
- Views and fire models cross-fade cell colours (450 ms). The place-panel lines draw in.
- In the replays, fires pop in on their discovery day with a one-off pulse ring, then fade out over 14 days.
- Text blocks on the prose pages fade in as you scroll.

## Libraries

**None.** All of it is vanilla ES modules, a canvas 2D map and hand-written SVG charts. Because nothing loads from a CDN, there are no external calls at all: no CDN, no map tiles, no web fonts (the system UI sans is used). The map draws its own equirectangular projection, scaled by cos(mid-latitude), and paints the cell grid as one image scaled with nearest-neighbour sampling. This keeps the 2,002-cell Southeast replay smooth: each frame is a single `putImageData` plus one `drawImage`.

The test script uses the preinstalled Playwright 1.63 (Node) and Chromium. It isn't part of the site.

## Key design decisions and why

1. **"By decade" is the default view and autoplays once.** The brief calls it the owner's centrepiece. Under `prefers-reduced-motion` it doesn't autoplay. Play still works when pressed, with instant frame changes.
2. **One diverging ratio scale for both *Change* and *By decade*.** It's log-symmetric, from ×1/4 to ×4, centred on a neutral grey at ×1, blue for lower risk and red for higher. It's fixed across regions, frames, fire models and scenarios, so a colour means the same ratio everywhere. Values beyond ×4 are clamped, and the legend says "≥ ×4". The cost is that the Southeast's smaller changes look paler than California's. That's intended, because it's an honest comparison between regions.
3. **Fixed scales for the other views too.**
   - Emergence: 2020 to 2090 on one orange ramp, darkest = earliest. Grey = fewer than 4 of 6 models emerge by 2090.
   - Novelty: 0 to 60 % on one violet ramp, with "≥ 60 %" at the top.
   - Replays: one log10 heat ramp. Its range is the union of the two regions' `scale` ranges, read from the replay files, so both regions share one replay colour scale.
4. **Light and dark colours are chosen separately, not inverted.** In dark mode the neutral midpoint is the dark grey `#383835`, and the poles get brighter as risk moves away from ×1.
5. **Map rendering without tiles.** Cells are drawn as exact 0.25° squares. State outlines come from the region GeoJSON. Hairline gaps appear between tiles when a tile is 7 px or wider, clipped to the cells.
6. **The place panel draws both scenarios on a log y-axis**, so ×0.5 and ×2 are the same distance from ×1. The median is the line and the range of the 6 models is the band. A crosshair tooltip shows both scenarios for the decade under the pointer. In the decade view an ember line marks the decade on screen. A "Show as a table" view lists every value.
7. **Region at a glance is drawn as a dot-and-range strip**, not only as numbers. For each row: a filled dot for the fire-season median, a bar for the range of the 6 models, and a hollow ring for the whole-year median. The numbers are printed alongside. The axis is fixed per region, across both fire models, so switching model doesn't rescale it. Any flags in the data (`few_runs`, `models_agree == false`) are printed under the row label. For example, the Southeast +2 °C temperature-free row reads "models disagree on direction".
8. **Simultaneous extreme fire weather is a grouped monthly bar chart.**
   - The baseline bars are grey. The 2071–2100 bars take the scenario's colour (blue = middle, orange = high), the same colours as in the place panel.
   - The fire-season months are shaded.
   - A badge and note above the chart show its validation status: "Validated, with limits (see note)" when `strain_validated` is true, otherwise "Not validated as firefighting strain".
   - The section has its own emissions toggle, kept in sync with the map's. The map's *Change* view picks its period and emissions together, so the map can't drive this chart's scenario in that view.
9. **The replays show the date gap honestly.**
   - In the Southeast the dates jump from 30 April to 1 October. The daily-fires histogram above the scrubber shows a break marker with an "May–Sep not shown" label (computed from the dates).
   - The map title gives the fire-season months.
   - Playback steps one whole day at a time, with no blending between days.
10. **Accessibility.**
    - All controls are buttons with `aria-pressed`. There's a visible focus ring and a skip link.
    - The map canvas takes keyboard focus: arrow keys move a cursor across cells, which is announced in a live region, and Enter opens the place panel.
    - Charts have `role="img"` labels and table views.
    - Season tabs follow the ARIA tablist pattern.
    - At phone width the explorer drops to one column and the map height follows the region's aspect ratio.
11. **No browser storage except the theme choice.** The theme setting is stored in `localStorage`, wrapped in try/catch.

## Skills used, and what each changed

Only one skill was loaded: **`dataviz`**. Version A had no other design skills (no artifact-design either, because nothing is published as an Artifact). What the skill concretely changed:

- **"The color part is computable, so compute it" (procedure step 3, `scripts/validate_palette.js`).** I ran the validator on the two scenario series colours, `#2a78d6` / `#eb6834` in light mode and `#3987e5` / `#d95926` in dark mode, with `--pairs all`. Every check passed (worst CVD ΔE 24.7 light / 26.8 dark). Following `color-formula.md` "Scope", the sequential and diverging ramps were checked for lightness monotonicity instead. A small script confirmed that every ramp is monotone, and that each diverging arm is monotone outward from the grey midpoint, in both modes.
- **`palette.md` (reference instance).**
  - The series colours are categorical slots 1 and 2 (blue, orange) in their light and dark steps.
  - The diverging pair is blue ↔ red with a grey midpoint, `#f0efec` in light and `#383835` in dark.
  - The surfaces and ink are `#fcfcfb` / `#1a1a19`, `#0b0b0b` / `#f0efec`, and secondary `#52514e` / `#c3c2b7`.
  - The typeface rule is the system sans everywhere, with no display or serif face.
- **Non-negotiables: "Sequential = one hue… Diverging = two hues + a neutral gray midpoint", and "equal step count per arm" (`palette.md`, Diverging pair).**
  - The ratio scale has stops placed symmetrically on both arms (0.44 / 0.30 / 0.15 and 0.56 / 0.70 / 0.85).
  - The emergence and novelty scales are single-hue ramps.
  - The replay ramp uses the allowed "semantic heat" exception (analogous hues 20–95°), and it has a legend.
- **Non-negotiable "Color follows the entity": the same scenario keeps the same colour everywhere.** Middle emissions is always blue and high emissions is always orange, in both the place panel and the strain chart.
- **`marks-and-anatomy.md`.** Thin 2 px lines and bars capped at 12 px wide, with a 3 px rounded data end that is square at the baseline. There's a 2 px surface gap between paired bars, and a 2 px surface ring on overlapping markers: the glance median dot, the place-chart end dots, and the fire circles, which get a surface halo. Gridlines are solid hairlines.
- **`anti-patterns.md`.**
  - No dual axis.
  - No dashed gridlines. The v0 draft used a dashed ×1 line; it's now a solid hairline.
  - No number on every point. Values live in the tooltips and table views.
  - No `tabular-nums` on hero figures. It's used only on axis ticks and tables.
  - "Tooltip as the only way to read a value" is avoided: every chart has a "Show as a table" view or printed values.
- **`interaction.md`.**
  - The line chart gets a crosshair that snaps to the nearest decade, and one tooltip lists every series.
  - The bars and map cells get per-mark hover tooltips.
  - Hit targets are bigger than the marks: a whole-month column for the bars, a whole cell on the map.
  - Values come first in tooltips, and tooltip rows are keyed with a line, not a box.
  - Data text (`strain_note`) is escaped, keeping only `<b>`.
  - While the map reloads it holds the previous render at reduced opacity, with no skeleton.
- **Procedure step 7, "Render it and look at it".** Looking at screenshots caught five problems:
  - the HTML `hidden` attribute was being overridden by `display:flex`, so every sub-control showed at once;
  - a grey land fill showed whole neighbouring states (Nevada) as empty blocks;
  - axis ticks overlapped on the glance chart;
  - grid hairlines leaked over the ocean;
  - the dark diverging ramp looked muddy near ×1.

  All five were fixed.

## Known issues

- **Tiles are small on phones.** At 390 px the Southeast's tiles are about 4–5 px, so tapping a single cell is fiddly. There's no pinch zoom. The keyboard cursor and the larger desktop map work around this.
- **The map is far down the page on phones.** The controls stack tall, so the map starts about one screen below the top.
- **Fire circles are sized on a log scale.** Their radius grows with log10(acres), shown in the size legend, not with true area. With area ∝ acres, a 589,000-acre fire would hide its neighbours.
- **Glance axis.** It's fixed per region but not shared across regions.
- **No URL state.** The selected view isn't kept in the URL, so a particular view can't be shared as a link.
- **Strain badge wording.** "Validated, with limits (see note)" is my short label for the Southeast case. The full qualification is the data's `strain_note`, printed directly under it. This is a wording-only choice for `docs/PRESENTATION_BACKLOG.md`.
- **Novelty note.** "This view describes weather only, so it is the same for both fire models" rests on the data: the `novelty|tfree|*` and `novelty|tcons|*` layers are identical, and the copy defines it as hotter days. This is also a candidate for the wording backlog.
- **`replays.json` is not used.** The replays animate from `replay_<region>.json`, and the titles and captions are built from those fields with the copy templates. The GIFs in `site/media/` are not used.

## Honesty-rule checklist

- [x] **Every number shown comes from the data files.**
  - Ratios, ranges, years, shares, emergence shares, strain days, expected and observed starts, ranks, baselines, months, dates, fire counts and the replay scale all come from `site/data/`.
  - The only constants are scale domains, which are display choices (×1/4–×4, 2020–2090, 0–60 %), and the 1992–2014 record period, which is copy text.
- [x] **The decade animation shows 10-year means.** It's labelled "2050s / 10-year mean". The note says "Each frame is a 10-year mean (median of 6 climate models); the map has no data between frames." No year counter runs between decades, and the slider snaps to decades.
- [x] **Colour scales are fixed per view across all frames and regions, with a legend.** The ratio scale is diverging and centred on ×1.
- [x] **Required labels are visible where they apply.**
  - [x] Standing notice: always visible above the explorer. It's also on the replays page.
  - [x] Agreement mark: the dots on the *Change* view, with a legend key.
  - [x] +4 °C "3 runs": a warning note when +4 °C is selected, a footnote under the selector, and a tooltip on the button.
  - [x] Southeast fire-season note: on *Change* and *By decade* in the Southeast, and in the place-panel caption.
  - [x] Strain validation notes: `strain_note` (Southeast) or the copy text (California), plus a badge.
  - [x] Stricter-emergence share: printed in the emergence notes from `summary.emergence_2090` at `threshold_sn` 2.
- [x] **Replays.** "Risk here is a raw score on a log scale, not a probability" is shown, together with the copy note.
- [x] **No claim beyond `copy.md`, `docs/ENSEMBLE.md` or the v0 methods page.** Two short labels are paraphrased; see Known issues.

## Tests (latest run)

`node site/a/tests/check.cjs`: **123/123 checks passed.**

The run covered:
- every page, at desktop (1400×950) and phone (390×844), in light and dark mode;
- all four views in both regions, including the +4 °C note, the Southeast note, the stricter-emergence share and the strain notes;
- selecting a cell on the map, by mouse and by keyboard;
- the decade animation playing;
- all four replay seasons, with one autoplaying;
- no horizontal scroll on any page;
- zero console errors in each of the four viewport and colour-scheme combinations;
- reduced motion: no autoplay on either page, and Play still works.

Screenshots are in `screenshots/`.
