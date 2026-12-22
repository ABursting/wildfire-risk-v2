# Wildfire Risk v2: Climate-Driven Fire Weather in California and the Southeastern US

> **Status:** v2 results are in and have passed a combined independent audit (findings fixed, or deferred to the pre-publication wording pass: [docs/audits/](docs/audits/)). The first public version is being prepared; the website is in design (see [PLAN.md](PLAN.md), "Scope of the first public version").

![tests](https://github.com/ABursting/wildfire-risk-v2/actions/workflows/tests.yml/badge.svg)

A machine-learning pipeline that learns the relationship between daily weather and **observed wildfire occurrence**, then projects how that risk changes under future climate scenarios (CMIP6, SSP2-4.5 and SSP5-8.5) through 2100.

- **Primary region:** California, where fire activity is closely tied to fuel aridity and atmospheric dryness (vapor pressure deficit).
- **Comparison region:** the Southeastern US, the region studied in v1, where fire is dominated by human and prescribed ignitions. The same pipeline runs on both regions to test where climate is, and isn't, a strong fire driver.

## Why v2 exists

v1 was built in Oct–Dec 2025 for the NSF-supported Climate Leaders Academy fellowship and presented at COP30. Reviewing it afterward surfaced issues that v2 is designed to fix:

| v1 issue | v2 fix |
| --- | --- |
| Label was a weather-derived proxy (dry streak and 30-day rainfall), so the model partly predicted its own inputs (validation ROC-AUC 0.994 is not believable) | Train on **observed fires** (USFS FPA-FOD ignition records, 1992–2024) |
| A file-path bug meant the model trained on only one year (2015) | Config-driven pipeline with an audit after every step |
| Bias correction never reached the final model, and used a weak temperature reference | Use **NASA NEX-GDDP-CMIP6**, which is already bias-corrected and downscaled to about 25 km |
| One climate model, one scenario, through 2050 | Multi-model ensemble, two scenarios, through 2100, with uncertainty ranges |
| Notebooks only; data and models were never saved | Scripts, versioned outputs, saved models, tests |

The original v1 notebooks and the full v1 handoff are kept in [`legacy/`](legacy/) for transparency.

## How this was built

This project was built by directing AI coding agents (ChatGPT for v1, Claude Code for v2). I'm an applied-math / climate-studies student with limited hands-on coding experience. I set the scientific direction, made the methodological decisions, and set up how the work was checked: pass/fail rules written before results, and independent AI reviewers auditing each stage. The agents wrote the code. [docs/AI_PROCESS.md](docs/AI_PROCESS.md) logs which decisions were mine, what the agents built, and which mistakes were caught and by whom.

## Repository layout

```
config/            default.yaml + one file per region (california, southeast)
src/wildfire/      pipeline package (download, features, labels, train, project, plots)
scripts/           command-line entry points for each pipeline stage
tests/             unit tests
notebooks/         exploration and figure notebooks only (no core logic)
data/published/    small result tables (committed); all other data is generated locally
models/            generated locally; not committed
figures/           final figures used in this README
site/              website prototypes (a/, b/, v0/) and the data they read
legacy/            v1 notebooks and handoff
docs/              AI process log, methods notes
```

## Setup

```bash
pip install -r requirements-lock.txt
pip install -e .
pytest
```

Restoring the data and rebuilding each stage is described in [docs/NEXT_SESSION.md](docs/NEXT_SESSION.md) ("Setup on a new machine").

All data sources are public. NEX-GDDP-CMIP6 is read from AWS Open Data, and gridMET and FPA-FOD are free downloads, so no accounts or API keys are needed.

## Data sources

- **Climate projections:** NASA NEX-GDDP-CMIP6 (daily, 0.25°, bias-corrected)
- **Observed weather reference:** gridMET (daily, ~4 km, includes VPD and Energy Release Component)
- **Fire occurrence:** USFS FPA-FOD 7th ed. (1992–2024)
- **Firefighting units and strain records:** NIFC Predictive Service Areas, national Preparedness Levels, ICS-209-PLUS incident reports

## Results

All numbers are **changes in modelled risk of large (≥ 100-acre) fire starts**, relative to each climate model's own 1991–2020. Fire size and burned area are not projected. Two fire models are carried as a range: one free to learn any effect of heat, one where hotter can never lower risk.

### California
- **Fire-season risk** (median of 6 climate models; range over models):
  - +2 °C: ×1.19 (1.09–1.24) to ×1.32 (1.22–1.47);
  - +3 °C: ×1.29 to ×1.54.

  Run on future weather from each of the six climate models, the fire model shows an increase every time, at every warming level (three models reach +4 °C) ([docs/ENSEMBLE.md](docs/ENSEMBLE.md)).
- **When change becomes clear:** by 2090 under high emissions, 61–89 % of the state's grid cells have a 21-year average more than one year-to-year standard deviation above today's (28–53 % with the stricter two-standard-deviation test). The northern mountains and the Sierra go first; the Central Valley goes last.
- **Days of simultaneous extreme fire weather** across firefighting areas rise from about 18 to 35–43 per year at +2 °C. This is **not validated as firefighting strain**: it caught the ignition bursts of 2008 and 2020, but not the weeks of burning after them ([docs/STRAIN_INDEX.md](docs/STRAIN_INDEX.md)).

![California change map](figures/california/milestone5a_v1_change_map_qdm.png)

### Southeast
- **Weather correction:** a rain-preserving hybrid (see [docs/analysis/m6_hybrid_design.md](docs/analysis/m6_hybrid_design.md)). It passed every check set before it was run; plain QDM and MBCn are kept as comparisons.
- **Fire-season risk** (Feb–Apr, Oct–Nov) rises little at +2 °C: ×1.04 (temperature-free; only 4 of the 6 climate models' futures give an increase) to ×1.15 (constrained). The whole year rises more, ×1.14–1.24, because risk shifts into May–October. By late century under high emissions: ×1.30–1.63 in the fire season, ×1.67–2.00 over the whole year ([docs/ENSEMBLE.md](docs/ENSEMBLE.md); baseline 1993–2020 because 1992's spring is missing).
- **When change becomes clear:** much later than in California. By 2090 under high emissions, 10–48 % of cells pass the one-standard-deviation test (1–3 % pass the stricter two-standard-deviation test), first in southern Florida and the Louisiana coast; almost none by 2050.
- **Days of simultaneous extreme fire weather** rise from about 19 to 24–29 per year at +2 °C. The Southeast's index is **validated for Feb–Apr and Oct–Nov** against large fires burning at once in the region (rank correlation 0.39–0.47); in May–September, where most of the projected increase falls, the link is weak (0.19–0.20).

### Does the model work? (years it never saw, 2020–2024)
Ranking skill, ROC-AUC (all days / fire season) ([docs/VALIDATION.md](docs/VALIDATION.md)):

| | California | Southeast |
|---|---|---|
| Model (trained 1992–2014) | 0.878 / 0.798 | 0.908 / 0.893 |
| Model, whole 2° blocks of map hidden in training | 0.848 / 0.744 | 0.876 / 0.853 |
| Benchmark: each cell's own fire history | 0.835 / 0.743 | 0.820 / 0.797 |

The model out-ranks every benchmark in all 10 held-out years in both regions (independent audit, 2026-11-04). In places it has never seen, California's fire-season skill falls to the level of a forecast that already knows each cell's history.

### Replay: the model against real seasons
![California 2020](figures/california/replay_v1_2020_showcase.gif)

*California 2020, the busiest season of 2015–2024: daily modelled risk on observed weather, with real large fires appearing as they were discovered. A season the model got wrong (2015) is in [figures/](figures/california/).*

### What these results can't tell you
- **The width of every range** comes mostly from one modelling assumption: that longer dry spells never lower risk.
- **Firefighting, fuel treatment and ignition patterns** are held at 1992–2024 levels.
- **Tree models can't extrapolate** beyond the hottest and driest conditions seen in training, so high-warming increases are probably understated.
- **Six climate models:** +4 °C rests on three runs.

The full list is in [docs/PROJECTIONS.md](docs/PROJECTIONS.md).

## Website
**[abursting.github.io/wildfire-risk-v2](https://abursting.github.io/wildfire-risk-v2/)**: the headline findings, an interactive map explorer (by warming level, decade by decade, time of emergence), and replays of real fire seasons. Works on phones. The site is built from `site/report/` and republished automatically on every change to `main`.

Two earlier prototypes, built from one brief to compare an AI agent's default design approach with one using expert design skill packs, are kept in `site/a/` and `site/b/` ([docs/site/COMPARISON.md](docs/site/COMPARISON.md)).

## Documentation
| Topic | File |
|---|---|
| Plan and status | [PLAN.md](PLAN.md) |
| Projections, with their problems listed first | [docs/PROJECTIONS.md](docs/PROJECTIONS.md) |
| Ensemble, spread, time of emergence | [docs/ENSEMBLE.md](docs/ENSEMBLE.md) |
| Strain index and its validation | [docs/STRAIN_INDEX.md](docs/STRAIN_INDEX.md) |
| Model validation | [docs/VALIDATION.md](docs/VALIDATION.md) |
| Independent audits | [docs/audits/](docs/audits/) |
| Decisions and mistakes caught | [docs/AI_PROCESS.md](docs/AI_PROCESS.md) |
| How the plan changed | [docs/CHANGELOG.md](docs/CHANGELOG.md) |
| Website prototypes and their comparison | [docs/site/COMPARISON.md](docs/site/COMPARISON.md) |
| Wording and presentation decisions still open | [docs/PRESENTATION_BACKLOG.md](docs/PRESENTATION_BACKLOG.md) |
