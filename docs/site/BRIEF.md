# Website brief (shared by versions A and B)

Owner decision 2026-11-24: two versions of the project website are built from this same brief, by two separate build agents, so the owner can compare them.
- **Version A** (`site/a/`): the agent's default approach and skills.
- **Version B** (`site/b/`): the same, plus four design skill sets.

Everything below applies to both.

## Purpose and audience
The site presents the projections of wildfire-risk-v2 to a general audience: students, recruiters, interested public. Climate and fire scientists are a secondary audience. It must be **beautiful, interactive and animated**, and **scientifically honest**. The owner's priority is presentation quality: motion and visual polish are wanted, not optional.

## What the site must contain
1. **The map explorer** (landing page). It shows the two regions on a map of 0.25° grid cells, with:
   - **Views:**
     - *Change* by warming level or period;
     - *By decade*: an **animated decade slider with play/pause**, 1990s to 2090s, the owner's centrepiece: risk changing over time;
     - *When it emerges* (time of emergence);
     - *Beyond past weather* (novelty).
   - **Controls:** fire model (temperature-free / temperature-constrained); emissions scenario where relevant; region switch.
   - **Agreement:** the model-agreement mark on the *Change* view.
   - **Place panel:** clicking a cell shows its decade-by-decade chart (median and range of 6 climate models, both emissions scenarios).
   - **"Region at a glance":** fire-season ratio with range, plus the whole-year ratio.
   - **"Simultaneous extreme fire weather":** a monthly calendar chart, today vs late century, with the region's validation note.
2. **Replays**, animated in the browser from data (not GIFs): 4 seasons (2 per region).
   - Daily risk map plays day by day, with play/pause and a scrubber.
   - Real fires appear on their discovery day, sized by final acres, then fade.
   - Each season has its title and caption.
3. **Methods & limits** page, and **Built with AI** page.

Layout, navigation, number of pages, visual identity, typography, colour, motion and libraries are **your design decisions**.

## Data contract (read-only; already built by `scripts/build_site.py`)
All paths are relative to the repo root. Your site reads them at `../data/` and `../media/` from `site/<a|b>/`.
- **`site/data/<region>.json`** (`california`, `southeast`):
  - **`cells`:** `{lat, lon}`, the cell centres of a 0.25° grid. Draw each cell as a 0.25° square.
  - **`layers`:** keyed `"<view>|<version>|..."`:
    - `change|<tfree|tcons>|<window>|<scenario>` → `{ratio[], agree[]}`, where windows are `GWL 1.5C|both`, `GWL 2.0C|both`, `GWL 3.0C|both`, `GWL 4.0C|both`, `mid_century|ssp245|ssp585`, `late_century|ssp245|ssp585`;
    - `emergence|<version>|<scenario>` → `{year[] (null = not emerged by 2090), n2090[]}`;
    - `novelty|<version>|<scenario>` → `{share[]}`.
  - **`decades`:** `"<version>|<scenario>"` → `{median, min, max}`. Each is a per-cell list of decade values for `decade_starts` (1990…2090), as fire-season risk relative to the baseline.
  - **`summary`:**
    - `ensemble`: region-wide ratios, with `quantity` = `risk_season_mean_ratio` or `risk_annual_mean_ratio`, `median/min/max`, `models_agree` and `few_runs`;
    - `strain_by_month`: high days per month by `window` (baseline, mid_century, late_century);
    - `strain_change`, `strain_validated` and `strain_note` (use this text when present);
    - `baseline` (label such as "1993–2020");
    - `emergence_2090`: share of cells emerged by 2090 at `threshold_sn` 1 and 2.
  - **`fire_season_months`.**
- **`site/data/states_<region>.geojson`:** state outlines for the region.
- **`site/data/replay_<region>.json`:** `seasons[]`, each with:
  - `year`, `role` (showcase/miss), `dates[]`, and `cells{lat,lon}`;
  - `risk_b64`: base64 bytes, days × cells, row-major. Byte 255 = missing; otherwise log10(risk) = `log10_lo + byte/254 × (log10_hi − log10_lo)`;
  - `fires[]` as `{day, lat, lon, acres}`;
  - `model_expected_starts`, `observed_starts`, `model_rank`, `observed_rank`.
- **`site/v0/`** is a first draft by an earlier agent. Read its `app.js` only to see how the data is read. Don't reuse its design; build from scratch.
- **Text:** `site/shared/copy.md`. Use it as described there.

## Honesty rules (non-negotiable)
- **Every number shown comes from the data files.** Never type a result into the page.
- **The decade animation** shows 10-year means. Label the current decade clearly. Transitions between frames may ease, but the page must not suggest year-by-year data (e.g. no year counter running between decades).
- **Colour scales:** fixed per view across all frames and regions, so colours compare across time, with a legend. Use a diverging scale centred on ×1 for ratios.
- **Required labels, always visible where they apply:**
  - the standing notice (research model, starts only);
  - the agreement mark;
  - the +4 °C "3 runs" note;
  - the Southeast fire-season note;
  - the strain validation notes;
  - the stricter-emergence share.
- **Replays:** risk is a raw score on a log scale, not a probability. Say so.
- **No claim beyond `site/shared/copy.md`**, `docs/ENSEMBLE.md` or `site/v0/methods.html`.

## Technical constraints
- **Static files only**, served from `site/<a|b>/` by any static server (GitHub Pages later).
  - No build step needed to view it. If you use a bundler, commit only the built output and say so.
  - Load libraries from cdnjs, jsdelivr or unpkg, with **exact pinned versions**. Anything else goes inline or in your folder.
- **Works at 390 px phone width and on desktop,** in light and dark mode.
- **Respects `prefers-reduced-motion`:** animations become instant or minimal, and autoplay is off.
- **Accessible:** keyboard-operable controls, visible focus, sufficient contrast, text alternatives for charts where practical.
- **Performance:** the Southeast has 2,002 cells, and a replay is about 150 frames × 2,002 cells. Keep playback smooth (canvas or WebGL rendering is fine).
- **No analytics, trackers, cookies or external calls** beyond the pinned library CDNs and map tiles (tiles are optional; no keys).

## Process
1. Work only inside your folder (`site/a/` or `site/b/`). Don't modify anything else: no git commits, no changes to data, docs or other sites.
2. Test with the preinstalled Playwright and Chromium:
   - load every page and view in both regions, on desktop (1400×950) and phone (390×844);
   - zero console errors;
   - play the decade animation and one replay.
   - Save screenshots to `site/<a|b>/screenshots/` (desktop and phone, the main views and a replay).
   - Use any free local port, and stop the servers you start.
3. Write `site/<a|b>/NOTES.md` covering:
   - the design concept;
   - libraries, with versions;
   - the key design decisions and why;
   - which skills you used and what each one concretely changed (cite the rule or section);
   - known issues;
   - a checklist of the honesty rules above, confirmed.
4. Finish with a short report: what you built, how to view it, test results, and open issues.
