# Version B: build notes

Version B of the Wildfire Risk Futures site: the brief in `docs/site/BRIEF.md`, the text in `site/shared/copy.md`, the data in `site/data/`, built with the four design skill sets the owner chose (Emil Kowalski, GSAP, frontend-design, Vercel Web Interface Guidelines) plus the default dataviz skill.

**To view it:** serve the `site/` folder with any static server (for example `npx http-server site -p 8765`) and open `http://127.0.0.1:8765/b/`. There is no build step.

## Files

| Path | What it is |
|---|---|
| `index.html` + `js/explorer.js` | Map explorer (landing page): four views, the controls, the place panel, "Region at a glance" and "Simultaneous extreme fire weather" |
| `replays.html` + `js/replay.js` | The four season replays, drawn from `replay_<region>.json` (not GIFs) |
| `methods.html`, `ai.html` | The text of `site/v0/methods.html` and `site/v0/ai.html` in the new design. Only the quote marks changed (straight to curly). |
| `js/core.js` | Shared code: colour scales (OKLab ramps), number formatting, the canvas grid-map renderer, segmented controls, and the page entrance |
| `css/site.css` | All styles and design tokens, in light and dark |
| `tests/run.mjs` | Playwright test, 242 checks (how to run it is below) |
| `screenshots/` | Desktop (1400×950) and phone (390×844) screenshots written by the test |

## Design concept: "smoke haze and retardant"

The frontend-design skill says the look should come from the subject. Two things from wildfire country set it:

- **The air on a fire day.** The page sits on a cool, ash-grey haze (`#e9ecea`) with slate ink (`#172027`). In dark mode it is a smoky night slate (`#14191d`). There is no cream paper and no terracotta.
- **Aerial fire retardant.** The retardant dropped from air tankers is dyed red-pink so pilots can see where it has landed. That colour (`#b4235a`, or `#f0709f` in dark mode) is the only accent. It marks interactive state and warnings only: the play button, the focus ring, the current page, and the "!" flags on required caveats. It never appears in the data colours, so it can't be read as risk.
- **Typography.** One family, Archivo Variable, set at two widths. Expanded (`font-stretch: 125%`) heavy weights are for headings and for the one bold element: the large decade numeral printed on the map ("2060s"). It switches once per frame, like a stamp. Body text uses the normal width. The skill's guidance is to choose one or two families deliberately and let type do visual work; here the width axis carries the personality.
- **Layout.** The map comes first. On desktop the stage (map, legend and player) stays on screen while the side column of panels scrolls. On a phone everything stacks in reading order: controls, map, player, legend, settings, then the panels.

The palette as tokens: haze `#e9ecea`, surface `#f6f7f5`, ink `#172027`, muted `#56616a`, retardant `#b4235a`. Data colours are in `js/core.js` (`SCALES`).

## Libraries (exact pinned versions)

- **GSAP 3.12.5**, from cdnjs, with an SRI hash. It drives the decade timeline, the replay playhead, crossfades and the entrance.
- **Archivo Variable (width axis)** from `@fontsource-variable/archivo@5.2.8` on jsDelivr.
- Nothing else. The map is drawn on a plain `<canvas>` (the brief allows canvas, and it avoids map tiles, which are optional). The charts are hand-built SVG.
- There are no analytics, cookies or other external calls.

## Key design decisions, and why

1. **One fixed colour scale per view, the same for every frame and both regions.**
   - Ratios use a diverging scale, symmetric on a log axis from ×1/3 to ×3, with neutral grey at ×1. Blue means risk went down; the arm from orange to deep red means it went up. Values above ×3 are clamped to the end colour, and the legend says "≥×3". About 0.3 % of California decade values are above ×3 and almost none in the Southeast.
   - Emergence year uses one purple hue, 2020 to 2090. Earlier is darker in light mode and brighter in dark mode.
   - "Beyond past weather" uses one ochre hue for shares from 0 to 70 %.
   - The replays use one heat ramp whose log10 range covers both regions' files. That keeps the replay colours comparable across regions too.
2. **The decade animation dissolves between frames; it never interpolates values.** Each frame is drawn exactly as the data gives it. Between frames the page cross-fades two real frames (0.75 s), then holds (1.05 s). The big label changes once per frame and only ever shows "1990s" to "2090s". The test samples the label 40 times during playback to confirm no in-between year appears. The legend says: "Each frame is a 10-year mean; the map has no data between frames."
3. **The decade animation autoplays once (1990s to 2090s) and then stops.**
   - It has a play/pause button and a scrubber. It pauses when the tab is hidden.
   - Under reduced motion it doesn't autoplay and opens on the 2090s.
   - A `?decade=` link also turns autoplay off.
   - The skills disagree here. Vercel allows autoplay only for non-essential loops; the owner calls this animation the centrepiece. I chose one pass that stops, with visible controls, which also meets Vercel's rule that autoplay longer than 5 s must have pause.
4. **The "Change" control is split into two parts.** "Warming level or period" has +1.5 / +2 / +3 / +4 °C, 2041–70 and 2071–2100. "Emissions" chooses the scenario for the two periods and for the panels below. When a warming level is selected, a note says warming levels pool both scenarios. This keeps every option from `copy.md` and avoids two controls that could contradict each other (for example "2071–2100 middle" while High emissions is selected). The +4 °C note ("only 3 model runs reach it") appears under the control, in the legend and on the map label.
5. **Every number is read from the data files.**
   - Glance rows, ranges, emergence shares, strain days, replay captions and fire counts come from `summary`, `layers`, `decades` and the replay files.
   - The fire-season month names come from `fire_season_months` (for example "Feb–Apr, Oct–Nov").
   - The replay's date-gap note comes from the dates.
   - The only numbers typed into the page are wording in `copy.md` ("6 climate models", "fewer than 5 of 6", "only 3 model runs", "≥ 100-acre", "1992–2014").
6. **Picking a place works without a mouse.** Click or tap a cell, or focus the map and use the arrow keys; Escape clears it. A tooltip and a polite live region describe the cell. The place chart puts the ratio on a log axis with a solid reference line at ×1. Arrow keys move its crosshair, and a "Show as table" table holds every value.
7. **Agreement mark.** On the Change view, a small ink dot with a surface-coloured ring marks each cell where fewer than 5 of 6 models agree. The ring keeps the dot visible on every colour. "Region at a glance" flags its rows the same way: Southeast, temperature-free, +2 °C shows "Fewer than 5 of 6 climate models agree on the direction."
8. **Replays.**
   - The risk map steps one day at a time (12 days per second), with play/pause, ±1 day buttons and a scrubber.
   - A fire appears on its discovery day, sized by the square root of final acres on one fixed scale for both regions. It starts slightly large and settles (never from zero), stays for 3 days, then fades over 9 days. A halo keeps the circle readable on any risk colour.
   - The Southeast files cover fire-season months only, so the page says where the replay jumps (for example "from Apr 30, 2016 to Oct 1, 2016").

## Skills used, and what each one concretely changed

### Emil Kowalski design-engineering skills (`emil/`)

- **ask-emil (router):** I followed its main flow: build with `animate` and `choreograph`, then try to break it with `break-ui`, `review-animations` and `mobile-native`. I skipped `prototype`; the owner chose to compare two versions, A and B, instead.
- **emil-design-eng:**
  - The segmented controls use the "Tabs with perfect color transitions" technique. A duplicate of the option row, styled as active, is clipped to the checked option, and `clip-path` animates over 220 ms with `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`. This replaced my first version, a scaled pill that distorted its corner radius.
  - Following "Never animate keyboard-initiated actions", `core.js` tracks whether the last input was keyboard or pointer. Keyboard changes (radio arrows, slider keys, map arrows) are instant.
  - Following "Tooltips: skip delay on subsequent hovers", the first map tooltip waits 140 ms and the next ones appear instantly (`data-instant`), at 125 ms with ease-out.
  - Following "Use blur to mask imperfect transitions", the decade label swap and the region switch carry a 2–3 px blur during the change.
  - Following "Buttons must feel responsive", buttons scale to 0.95–0.97 on `:active`.
  - All `:hover` styles sit inside `@media (hover: hover) and (pointer: fine)`.
- **animate:** It made me answer "should this animate?" for each motion. The map crossfade on view or model changes is 240 ms (`power2.out`); the decade dissolve is explanatory motion and may run longer (0.75 s, `power2.inOut`, the right curve for something morphing in place). Its Never Ship table is why nothing uses `transition: all`, `scale(0)` or `ease-in`.
- **choreograph:** It set the one-time entrance: the map stage leads (14 px rise, 0.6 s, expo.out), the side panels follow with a non-uniform stagger (`amount: 0.22, ease: power2.out`, so the gaps shrink), and the notice only fades. Its rules "one entrance per container" (panel contents don't stagger) and "never stagger on high-frequency UI" (no stagger on control changes) also apply. Under reduced motion the entrance collapses: everything simply appears.
- **mobile-native:**
  - `viewport-fit=cover` with `env(safe-area-inset-*)` padding on the header and footer.
  - `-webkit-tap-highlight-color: transparent`, with `:active` feedback in its place.
  - `touch-action: manipulation` on controls.
  - `user-select: none` on controls only, never on body text.
  - A `theme-color` for each colour scheme.
  - Map heights sized from the visible viewport. There is no `100vh` shell and zoom is never disabled.
- **break-ui (review step):** I added a worst-case data fixture, injected where the data is loaded. It runs only on localhost with `?stress=1`: null ratios, ratios of ×6.2, every model disagreeing, no cell emerged, an empty `emergence_2090`, a missing glance row, zero baseline strain days. I checked it at 320 px, on desktop, and with a 200 % root font size. Results:
  - **Fixed:** a missing optional element printed the literal text "null" at the bottom of "Region at a glance". Fixed by filtering out empty children.
  - **Fixed:** the numbered list on the Methods page broke into one word per line, because `<b>` and the text after it became separate grid items. Fixed with a positioned counter.
  - **Fixed:** long view labels wrapped inside the tab bar on desktop. Fixed with `nowrap` above 600 px.
  - **Held up:** "no data" text for missing values, a "Blank cells: no data" key, the "Share … not available for this selection" fallback, values above ×3 clamped with the true value in the tooltip, and no horizontal overflow at 320 px.
- **review-animations (final gate):**

  | Before | After | Why |
  | --- | --- | --- |
  | Stagger `{each: 0.07, ease: "power2.in"}` | `{amount: 0.22, ease: "power2.out"}` | Choreograph: gaps that shrink read as a wave; `each` ignores the ease |
  | Decade label swap 320 ms | 280 ms | Keep the lead swap short; the dissolve itself carries the explanation |
  | Pill moved with `scaleX` | Clipped duplicate row, `clip-path` 220 ms | Scaling distorted the radius; clip-path is the sanctioned alternative |
  | Entrance tweens on empty groups | Guarded | Removed GSAP "target not found" warnings |

  Verdict: **Approve.**
  - No `transition: all` (checked with grep), no `scale(0)`, no `ease-in` on UI.
  - Keyboard actions are instant.
  - Hover motion is gated to devices that can hover.
  - Reduced motion: no autoplay, instant frame swaps, no entrance, no clip or transform transitions; opacity changes remain.
  - Only the decade dissolve (explanatory) and the entrance (seen once) run longer than 300 ms.

### GSAP skills (`gsap/`: gsap-core, gsap-timeline, gsap-performance)

- **gsap-timeline:** The decade player is one paused timeline with labels `d0`–`d10`. The hold between frames uses the position parameter (`+=1.05`), not `delay`. Play, pause and the scrubber use `seek("dN")` and `play()`.
- **gsap-core:**
  - Each step is `fromTo(proxy, {pos: i-1}, {pos: i, immediateRender: false})`. This follows the skill's warning about stacked from/fromTo tweens on the same property. Without it, seeking before playback recorded a wrong start value.
  - Fades use `autoAlpha` with `clearProps`.
  - Moves use the transform aliases `y` and `yPercent`.
- **gsap-performance:**
  - Only opacity, transforms and a small blur are tweened.
  - The canvas is repainted from one proxy value per frame instead of one tween per cell.
  - Playback is paused when the tab is hidden.
  - The replay tween is killed and rebuilt from the current day, so speed stays constant after scrubbing.
  - `will-change` is set only on the decade label.

### frontend-design (`frontend-design/SKILL.md`)

- **"Ground your designs in the subject matter":** this gave the haze-and-retardant palette above.
- **The calibration list of AI defaults:** I avoided:
  - the cream background with terracotta accent (#1);
  - near-black with one bright accent (#2);
  - identical SaaS cards (#4): panel radii differ by level (14, 10, 6 px) and data panels are not all the same card;
  - ALL-CAPS eyebrows, monospace data labels and "→" links (#5). Labels are sentence case and there are no eyebrows.
- **"Spend your boldness in one place":** the expanded decade numeral on the map is the one memorable element. Everything else stays quiet.
- **"Visual structure is information":** numbered markers appear only on the Methods page's "How" list, which really is a sequence of steps.
- **Motion "a single orchestrated moment":** there is one entrance, and everything else moves only in answer to user actions.

### Vercel Web Interface Guidelines (`vercel-web-interface-guidelines/AGENTS.md`, `command.md`, used as the final review)

What the review changed:

- Moved the font from a CSS `@import` to a `<link>` in each page, with `preconnect` (Performance rules).
- Hit targets are now at least 44 px on touch devices (`@media (pointer: coarse)`) for segment options, buttons, navigation links, disclosure toggles and the replay step buttons (Targets & Input).
- The page URL holds the state (deep links): `?region&view&window&scen&model&decade&cell` on the map and `?season=` on the replays (State & Navigation).

Already compliant when reviewed:

- A skip link, an h1→h2 heading order, `scroll-margin-top`, and visible `:focus-visible` rings in the accent colour.
- Native radios, buttons and range inputs, each with a label.
- `aria-live="polite"` for the selected cell and the decade.
- `tabular-nums` on numbers, `Intl.NumberFormat` and `Intl.DateTimeFormat`, the `…` and curly quotes, `translate="no"` on the brand name.
- `color-scheme`, and a `theme-color` per scheme.
- Colour-blind-checked chart colours, and a table view for every chart.

Rule not followed, on purpose:

- "Title Case for headings/buttons" conflicts with frontend-design's sentence case and with the wording in `copy.md`. I kept sentence case.

### dataviz (default skill)

- I ran the colour-validation script on the two emissions-series colours. They are IPCC-like orange and dark red: light mode `#c46f0a`/`#951b1e` on `#f6f7f5`, dark mode `#c08a1a`/`#d13a42` on `#1c2227`, and every check passes in both modes. Two earlier candidates failed (lightness band in dark mode, and the normal-vision separation floor), and I adjusted them.
- Diverging scale: two opposite hues around a grey midpoint. The red arm runs from orange to red, the analogous "semantic heat" exception the skill allows.
- Sequential scales use one hue each.
- Every chart has a legend or direct labels, tooltips that add detail but are never the only way to read a value, a "Show as table" view, solid hairline gridlines, 2 px lines and bars with rounded tops.
- Text is set in ink colours, never in the series colours.

## Test results

`node site/b/tests/run.mjs http://127.0.0.1:<port>` (with a static server on `site/`): **242 passed, 0 failed.** The checks cover:

- Every view in both regions, at desktop and phone size, in light mode, plus dark mode for the Change view.
- Zero console errors or warnings and no failed requests, on every page.
- The map is painted.
- Each required label is present where it applies.
- No horizontal page scroll.
- A glance number matches the JSON.
- The decade animation plays and shows only decade labels; pause holds the frame.
- A cell can be picked by mouse and by keyboard.
- Clicking the region and view controls works.
- Reduced motion turns off autoplay.
- All four replays draw; two are played and advance, with the fire counter running.
- The Methods and Built with AI pages load.

I didn't run `pytest`: this work only touches `site/b/`.

## Known issues and limits

- Phone tap targets for single map cells are small, about 4.5 px per cell for the Southeast at 390 px. The map selects the nearest cell under the finger, shows a tooltip, and supports arrow keys, but precise picking on a phone is fiddly. There is no pinch-zoom on the map.
- The map has no basemap tiles, only state outlines (the brief makes tiles optional).
- The replay fades fire circles using fractional days. The risk colours themselves step one whole day at a time.
- In dark mode the diverging scale gets brighter toward both ends, so cells near ×1 look dark. This was a choice, not a bug, but it reads differently from light mode.
- The `?stress=1` break-ui fixture is part of the shipped code but only runs on localhost.
- Mobile behaviour was checked only in Chromium device emulation, not on a real phone. The mobile-native skill expects a hardware check: sticky hover, safe areas, tap feel.

## Honesty checklist

- [x] Every number shown comes from `site/data/*.json`. Fixed wording comes from `copy.md` only.
- [x] The decade animation shows 10-year means, the current decade is labelled in large type, and there is no year counter between decades. Frames dissolve instead of interpolating values, and the test checks that only decade labels appear.
- [x] Each view has one colour scale, fixed across frames and regions, with a legend. Ratios use a diverging scale centred on ×1, on a log axis.
- [x] The standing notice is always visible on the map page, directly above the map.
- [x] The agreement mark appears on the Change view, with its legend key.
- [x] The +4 °C "3 runs" note appears in the control note, legend and map label whenever +4 °C is selected (it is read from `few_runs`).
- [x] The Southeast fire-season note appears in the Change and By decade legends (with months from the data) and in "Region at a glance".
- [x] The strain validation notes are always shown: `summary.strain_note` for the Southeast, and the "Not validated as firefighting strain" text for California.
- [x] The stricter-emergence share always appears in the emergence legend, read from `emergence_2090`.
- [x] Replays say they show a raw score on a log scale, "not a probability", and are animated in the browser from the data, not from GIFs.
- [x] No claim goes beyond `copy.md` or `site/v0/methods.html`.
- [x] Reduced motion: no autoplay, instant frame changes. Keyboard-operable controls with visible focus. Table views for charts.
- [x] Only files inside `site/b/` were written. No git operations, nothing published, the test server was stopped.
