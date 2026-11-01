# Wildfire Risk v2: Climate-Driven Fire Weather in California and the Southeastern US

> **Status: in development.** v2 is being rebuilt from the v1 research prototype. Results below will be filled in as milestones land (see [PLAN.md](PLAN.md)).

A machine-learning pipeline that learns the relationship between daily weather and **observed wildfire occurrence**, then projects how that risk changes under future climate scenarios (CMIP6, SSP2-4.5 and SSP5-8.5) through 2100.

- **Primary region:** California, where fire activity is closely tied to fuel aridity and atmospheric dryness (vapor pressure deficit).
- **Comparison region:** the Southeastern US, the region studied in v1, where fire is dominated by human and prescribed ignitions. The same pipeline runs on both regions to test where climate is, and isn't, a strong fire driver.

## Why v2 exists

v1 was built in Oct–Dec 2025 for the NSF-supported Climate Leaders Academy fellowship and presented at COP30. Reviewing it afterward surfaced issues that v2 is designed to fix:

| v1 issue | v2 fix |
| --- | --- |
| Label was a weather-derived proxy (dry streak and 30-day rainfall), so the model partly predicted its own inputs (validation ROC-AUC 0.994 is not believable) | Train on **observed fires** (USFS FPA-FOD ignition records, plus CAL FIRE FRAP and MTBS perimeters) |
| A file-path bug meant the model trained on only one year (2015) | Config-driven pipeline with an audit after every step |
| Bias correction never reached the final model, and used a weak temperature reference | Use **NASA NEX-GDDP-CMIP6**, which is already bias-corrected and downscaled to about 25 km |
| One climate model, one scenario, through 2050 | Multi-model ensemble, two scenarios, through 2100, with uncertainty ranges |
| Notebooks only; data and models were never saved | Scripts, versioned outputs, saved models, tests |

The original v1 notebooks and the full v1 handoff are kept in [`legacy/`](legacy/) for transparency.

## How this was built

This project was built by directing AI coding agents (ChatGPT for v1, Claude Code for v2). I'm an applied-math / climate-studies student with limited hands-on coding experience. I set the scientific direction, made the methodological decisions, and checked every output; the agents wrote most of the code. [docs/AI_PROCESS.md](docs/AI_PROCESS.md) logs which decisions were mine, what the agents built, and which agent mistakes I caught.

## Repository layout

```
config/            default.yaml + one file per region (california, southeast)
src/wildfire/      pipeline package (download, features, labels, train, project, plots)
scripts/           command-line entry points for each pipeline stage
tests/             unit tests
notebooks/         exploration and figure notebooks only (no core logic)
data/, models/     generated locally; not committed
figures/           final figures used in this README
legacy/            v1 notebooks and handoff
docs/              AI process log, methods notes
```

## Setup

```bash
conda env create -f environment.yml
conda activate wildfire-v2
pytest
```

All data sources are public. NEX-GDDP-CMIP6 is read from AWS Open Data, and gridMET and FPA-FOD are free downloads, so no accounts or API keys are needed.

## Data sources

- **Climate projections:** NASA NEX-GDDP-CMIP6 (daily, 0.25°, bias-corrected)
- **Observed weather reference:** gridMET (daily, ~4 km, includes VPD and Energy Release Component)
- **Fire occurrence:** USFS FPA-FOD 6th ed. (1992–2020); CAL FIRE FRAP perimeters; MTBS perimeters

## Results

*Coming in Milestones 3–6.*
