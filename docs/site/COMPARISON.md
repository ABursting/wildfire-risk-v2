# Website versions A and B: comparison (2026-11-24)

Both versions were built from the same brief (`docs/site/BRIEF.md`), with the same text (`site/shared/copy.md`) and the same data, by two separate build agents running in parallel.
- **Version A** (`site/a/`): the default approach plus the `dataviz` skill.
- **Version B** (`site/b/`): the same, plus Emil Kowalski's design-engineering skills, GreenSock's GSAP skills, Anthropic's `frontend-design` and Vercel's Web Interface Guidelines.

Each agent's own account is in `site/<a|b>/NOTES.md`. Side-by-side screenshots are in `docs/site/compare/`.

**Read with care:** this is one build of each, so it's a sample of one. Two runs from the same brief would also differ. Differences that the agents trace to a specific skill rule (listed below) are attributable; overall "look and feel" differences are only partly attributable [Likely].

## Checks (re-run by the coordinating agent, not only the build agents)
| | A | B |
|---|---|---|
| Own test suite | 123/123 passed | 242/242 passed |
| Console errors | 0 | 0 |
| Spot check, a place value vs the data file | ×1.25 shown = 1.247 in data ✔ | its test compares a glance value with the data ✔ |
| Outside requests | none (system font, no libraries) | GSAP 3.12.5 (cdnjs, with SRI hash) and the Archivo font (jsDelivr), both pinned |

## Where they differ
| | A (default) | B (+ skill packs) |
|---|---|---|
| **Visual identity** | "Embers on paper": warm off-white, one ember accent, system font, large editorial headline | "Smoke haze and retardant": ash grey, a retardant-pink accent used only for controls and warnings, Archivo at two widths (from `frontend-design`: the look should come from the subject) |
| **First screen** | Headline and controls first; on desktop the map starts mid-screen, on a phone about one screen down | Map first, on desktop and phone; controls beside or below |
| **Decade animation** | Plays once; colours ease between decade frames; big "2020s · 10-year mean" label | Plays once; cross-dissolves between two real frames (never blended values), then holds; the label changes once per frame, with a slight blur (Emil: "use blur to mask transitions") |
| **Micro-interactions** | Standard | Many skill-specific details: keyboard changes are instant, tooltips skip the delay after the first, buttons scale on press, a choreographed one-time entrance, hover only on devices that hover |
| **Replays** | Fire-count histogram on the scrubber, ½×/1×/2× speed, expected-vs-observed bars and a rank strip | Large date stamp, ±1-day buttons, fire-size legend, a "fires so far" counter |
| **Explaining the data** | Stronger: dot-and-range glance strip, rank strip, table views | Table views; flags rows where fewer than 5 of 6 models agree |
| **Robustness** | `dataviz`'s "render and look" step caught 5 bugs | `break-ui` worst-case test caught 3 bugs; the address keeps the current view (shareable links); mobile fixes (safe areas, tap highlight, no 100vh) |

## Shared weaknesses (to fix in whichever version is chosen)
- **Tiny cells on phones:** Southeast cells are about 4–5 px wide on a phone, and there's no pinch zoom.
- **Dark mode near ×1:** in both versions, cells near "no change" render dark, which reads differently from light mode.
- **Untested on real devices:** neither was tested on a real phone, only in Chromium's phone emulation.

## Two choices to settle later (wording, so they belong in the backlog)
- **Version A's two labels:** "Validated, with limits (see note)" and "This view describes weather only…".
- **Version B's capitalisation:** sentence case, chosen over Vercel's Title Case.
