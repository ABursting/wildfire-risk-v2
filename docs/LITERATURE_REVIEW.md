# Literature review: best practices and opportunities

What the published research says about modeling climate-driven wildfire risk, what v2 adopts from it, and where v2 can add something of its own. Compiled 2026-11-01. Sources are listed at the end, and claims cite them by number [n].

## In plain English

1. **Dryness of the air (VPD) is the main climate lever on California fire**, especially in forests. Warming-driven VPD increases explain most of the growth in California's summer forest fires since the 1970s [1, 2, 3], and an ML model of the western US found VPD to be the dominant driver of both fire counts and fire sizes [4].
2. **The response is nonlinear.** Each extra degree of heat raises fire risk by more than the last [1, 5, 6]. Tree-based models like random forests can capture this, but they can't extrapolate beyond the conditions they were trained on, which matters for late-century projections.
3. **Not all California fires are the same.** Interior forest fires are mostly fuel- and dryness-driven (often lightning-started). Coastal Southern California fires are mostly wind-driven and human-started (power lines, roads) [7, 8]. A single model that mixes them blurs both signals.
4. **Mid-century change is real but moderate.** A major attribution study projects 3–52% more burned area in California by 2031–2050 [3]. The big differences show up late-century and under high emissions [9]. v1's weak 2021–2050 signal was therefore not surprising.
5. **How you validate matters as much as the model.** Random train/test splits on spatial data inflate scores; block cross-validation by space and time is the accepted fix [10, 11].
6. **Climate model choice matters.** California's own climate assessment uses a vetted five-model set and excludes models that warm unrealistically fast [12, 13].

## Best practices v2 adopts

| Practice | Why | Source | Where in v2 |
| --- | --- | --- | --- |
| Train on **observed fires**, not a weather-derived label | Avoids v1's circular label | [10, 14, 15] | Milestone 3 |
| Use the **FPA-FOD 7th edition (1992–2024)**, which is newer than the 6th edition v1 planned on | Four more years of records, including 2020–2021 extreme seasons | [15] | Milestone 1; update `config/default.yaml` |
| Treat "no recorded fire" carefully; report **PR-AUC and base rate** | Absence of a recorded fire ≠ zero susceptibility; fire days are rare | [10, 11] | Milestone 3 |
| **Spatial + temporal block cross-validation** | Random CV overstates skill on autocorrelated data | [10, 11] | Milestone 4 |
| **VPD-centered feature set, but test alternatives** | VPD dominates [1, 4], but projected change is very sensitive to which predictors are chosen [16] | [1, 4, 16] | Milestones 2–4 (feature-set sensitivity test) |
| **Separate fuel-dominated and wind-dominated regimes** (forest vs. shrub/grass subregions) | Different drivers, seasons, ignition sources | [7, 8] | `california.yaml` subregions; Milestone 4 |
| **Autumn-specific analysis** | Extreme autumn fire-weather days have doubled since the 1980s, driven by warming and delayed rain rather than stronger winds | [17] | Milestone 5 |
| **Antecedent precipitation** (last wet season) as a feature | Wet winters grow grass fuel; California precipitation is becoming more volatile | [18] | Milestone 2 |
| **Human-ignition context** (e.g. population density, distance to roads/power lines as static covariates, or a lightning vs. human cause split) | Most California ignitions are human-caused | [4, 8] | Milestone 3 (optional) |
| **Vetted climate-model set; exclude "hot" models** | California's assessment selected ACCESS-CM2, MPI-ESM1-2-HR, EC-Earth3, FGOALS-g3, MIROC6, and screened out unrealistically high-sensitivity models | [12, 13] | Milestone 1a (verify these exist in NEX-GDDP with needed variables). **Correction (independent review, 2026-11-03):** the set still includes two high-sensitivity models (ACCESS-CM2, EC-Earth3; ECS ≈ 4.7 and 4.3 K, Meehl et al. 2020), which warm California ~1.5 °C more than the others by 2100 under SSP5-8.5. Report results by global warming level (owner decision E) |
| **Know the downscaled data's limits** | NEX-GDDP uses BCSD quantile mapping at 0.25°; errors are largest over complex terrain | [19] | Milestone 2 bias check vs gridMET; limitations section |
| **Interpret with SHAP and check physical sense** | Standard in recent ML fire work | [4, 14] | Milestone 4 |
| **Domain knowledge over model complexity** | ML reviews stress fire-science expertise for realistic models | [14] | Throughout |

## Where v2 could innovate (ranked by impact vs. effort)

Ideas 1–4 are realistic for this project. Ideas 5 and 6 are stretch goals.

1. **Flag where the model is extrapolating ("area of applicability").** *Low effort, high impact.* By 2071–2100, many California cells will see VPD and heat beyond anything in 1992–2024. Most ML fire projections quietly predict there anyway. v2 can use the area-of-applicability method [20] to map where projections are trustworthy and where the future climate is outside the training data. Few fire-projection studies do this, and it signals rigor.
2. **Cross-region transfer test.** *Low effort, high impact.* Train on California and test on the Southeast, and the reverse. If the climate–fire relationship transfers poorly, that quantifies the "climate is a strong driver in CA, weak in the SE" story with a number instead of an assertion. It uses data v2 already has.
3. **Report results by global warming level** (+1.5 / +2 / +3 °C) as well as by year. *Low effort, medium impact.* This is IPCC AR6 practice. It largely removes the "hot model" problem [13] and makes results comparable across scenarios and models. Abatzoglou et al. [9] use this framing for fire weather.
4. **Time of emergence of ML-predicted fire risk.** *Medium effort, high impact.* Use the time-of-emergence framework [9] on the model's risk output instead of a fire-weather index: for each cell, find the year the climate signal clearly exceeds natural year-to-year variability. The result is a map of "when does climate-driven fire risk become unmistakable here?", which is a compelling, original figure.
5. **Two-stage model: occurrence, then large-fire growth.** *Medium–high effort.* Burned area's exponential response to aridity comes mainly from large fires growing faster, not from more fires [6]. Predicting P(ignition becomes large | weather) separately would capture this.
6. **Probabilistic fire-count model** (e.g. mixture density networks, as in SMLFire1.0 [4]). *High effort.* This is state of the art, but probably out of scope. Cite it as the direction for future work.

**Deliberately out of scope:** day-to-day fire-spread prediction with deep learning on satellite imagery [21]. It's a different problem (fire behavior, not climate risk) and needs far more data and compute.

## Implications for Milestone 1 (data)

- Use **FPA-FOD 7th edition (1992–2024)** [15]. Training could cover 1992–2024 if gridMET is the predictor source for observed weather.
- Start the climate-model shortlist from California's general-use set: **ACCESS-CM2, MPI-ESM1-2-HR, EC-Earth3, FGOALS-g3, MIROC6** [12]. Verify each has `tasmax, pr, huss/hurs, sfcWind` for historical, ssp245 and ssp585 in NEX-GDDP-CMIP6 [19]. Check skill over the Southeast separately.
- Keep CAL FIRE FRAP / MTBS perimeters for large-fire analysis and the two-stage idea [6].

## Sources

1. Williams, A. P., et al. (2019). Observed impacts of anthropogenic climate change on wildfire in California. *Earth's Future*, 7, 892–910. https://doi.org/10.1029/2019EF001210 ([abstract](https://swcasc.arizona.edu/publication/observed-impacts-anthropogenic-climate-change-wildfire-california), [AGU release](https://news.agu.org/press-release/study-bolsters-case-that-climate-change-is-driving-many-california-wildfires/))
2. Abatzoglou, J. T., & Williams, A. P. (2016). Impact of anthropogenic climate change on wildfire across western US forests. *PNAS*, 113(42), 11770–11775. [PubMed](https://pubmed.ncbi.nlm.nih.gov/27791053/)
3. Turco, M., et al. (2023). Anthropogenic climate change impacts exacerbate summer forest fires in California. *PNAS*, 120(25), e2213815120. [PMC](https://pmc.ncbi.nlm.nih.gov/articles/10288651)
4. Buch, J., Williams, A. P., Juang, C. S., Hansen, W. D., & Gentine, P. (2023). SMLFire1.0: a stochastic machine learning (SML) model for wildfire activity in the western United States. *Geoscientific Model Development*, 16, 3407–3433. [GMD](https://gmd.copernicus.org/articles/16/3407/2023/)
5. Gutierrez, A. A., et al. (2021). Wildfire response to changing daily temperature extremes in California's Sierra Nevada. *Science Advances*, 7(47), eabe6417. [summary](https://climatesignals.org/scientific-reports/wildfire-response-changing-daily-temperature-extremes-californias-sierra-nevada)
6. Juang, C. S., et al. (2022). Rapid growth of large forest fires drives the exponential response of annual forest-fire area to aridity in the western United States. *Geophysical Research Letters*, 49. https://doi.org/10.1029/2021GL097131 ([OSTI](https://www.osti.gov/pages/servlets/purl/1904243))
7. Keeley, J. E., & Syphard, A. D. (2019). Twenty-first century California, USA, wildfires: fuel-dominated vs. wind-dominated fires. *Fire Ecology*, 15, 24. [USGS](https://pubs.usgs.gov/publication/70205950)
8. Keeley, J. E., & Syphard, A. D. (2018). Historical patterns of wildfire ignition sources in California ecosystems. *International Journal of Wildland Fire*, 27(12), 781–799. [USGS](https://www.usgs.gov/publications/historical-patterns-wildfire-ignition-sources-california-ecosystems)
9. Abatzoglou, J. T., Williams, A. P., & Barbero, R. (2019). Global emergence of anthropogenic climate change in fire weather indices. *Geophysical Research Letters*, 46(1), 326–336. [eScholarship](https://escholarship.org/uc/item/2hx114cq)
10. Roberts, D. R., et al. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography*, 40(8), 913–929. [PDF](https://www.biometrie.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf)
11. Recent wildfire-susceptibility studies on spatial block CV and pseudo-absence design, e.g. [Taylor & Francis (2026)](https://www.tandfonline.com/doi/10.1080/19475705.2026.2669548) and [AlphaEarth embeddings evaluation (arXiv)](https://arxiv.org/pdf/2608.12663). Supporting evidence for [10], not primary sources.
12. Kalansky, J., Yao, P., Cayan, D., & Pierce, D. (2024). Data adoption justification memo: General use projections (California's Fifth Climate Change Assessment). California Energy Commission. [PDF](https://www.energy.ca.gov/sites/default/files/2024-10/07_General_Use_Projections_Data_Justification_Sept2024_ada.pdf). Based on Krantz, Pierce, Goldenson & Cayan (2021), [model-evaluation memo](https://www.energy.ca.gov/sites/default/files/2022-09/20220907_CDAWG_MemoEvaluating_GCMs_EPC-20-006_Nov2021-ADA.pdf).
13. Hausfather, Z., Marvel, K., Schmidt, G. A., Nielsen-Gammon, J. W., & Zelinka, M. (2022). Climate simulations: recognize the 'hot model' problem. *Nature*, 605, 26–29. https://doi.org/10.1038/d41586-022-01192-2
14. Jain, P., et al. (2020). A review of machine learning applications in wildfire science and management. *Environmental Reviews*, 28(4), 478–505. https://doi.org/10.1139/er-2020-0019 ([arXiv](https://arxiv.org/abs/2003.00646v2))
15. Short, K. C. (2026). Spatial wildfire occurrence data for the United States, 1992–2024 [FPA_FOD_20260615] (7th ed.). USDA Forest Service Research Data Archive. https://doi.org/10.2737/RDS-2013-0009.7 ([catalog](https://www.fs.usda.gov/rds/archive/catalog/RDS-2013-0009.7)). Original method: Short (2014), *ESSD*, 6, 1–27, [link](https://essd.copernicus.org/articles/6/1/2014/).
16. Brey, S. J., Barnes, E. A., Pierce, J. R., Swann, A. L. S., & Fischer, E. V. (2021). Past variance and future projections of the environmental conditions driving western U.S. summertime wildfire burn area. *Earth's Future*, 9(2), e2020EF001645. [lab page](https://www.atmos.washington.edu/~aswann/LabWebsitePublic/publication/brey-2020)
17. Goss, M., et al. (2020). Climate change is increasing the likelihood of extreme autumn wildfire conditions across California. *Environmental Research Letters*, 15, 094016. https://doi.org/10.1088/1748-9326/ab83a7 ([Stanford](https://news.stanford.edu/stories/2020/04/increasing-risk-extreme-wildfire-weather))
18. Swain, D. L., Langenbrunner, B., Neelin, J. D., & Hall, A. (2018). Increasing precipitation volatility in twenty-first-century California. *Nature Climate Change*, 8(5), 427–433. [UCLA](https://dept.atmos.ucla.edu/alexhall/publications/increasing-precipitation-volatility-twenty-first-century-california). The wildfire link (grass fuel growth after wet winters) is our inference, not this paper's finding.
19. Thrasher, B., et al. (2022). NASA Global Daily Downscaled Projections, CMIP6. *Scientific Data*, 9, 262. [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC9163132) ([NASA tech note](https://www.nccs.nasa.gov/sites/default/files/NEX-GDDP-CMIP6-Tech_Note_4.pdf))
20. Meyer, H., & Pebesma, E. (2021). Predicting into unknown space? Estimating the area of applicability of spatial prediction models. *Methods in Ecology and Evolution*, 12, 1620–1633. https://doi.org/10.1111/2041-210X.13650 ([arXiv](https://arxiv.org/abs/2005.07939))
21. Huot, F., et al. (2022). Next Day Wildfire Spread: A machine learning dataset to predict wildfire spreading from remote-sensing data. *IEEE TGRS*, 60, 1–13. https://doi.org/10.1109/TGRS.2022.3192974
22. Jolly, W. M., Nemani, R., & Running, S. W. (2005). A generalized, bioclimatic index to predict foliar phenology in response to climate. *Global Change Biology*, 11(4), 619–632. https://doi.org/10.1111/j.1365-2486.2005.00930.x. The Growing Season Index (GSI) added in Milestone 4.
23. Apley, D. W., & Zhu, J. (2020). Visualizing the effects of predictor variables in black box supervised learning models. *Journal of the Royal Statistical Society Series B*, 82(4), 1059–1086. https://doi.org/10.1111/rssb.12377. Accumulated local effects (ALE), used in Milestone 4 instead of partial dependence.
24. Lundberg, S. M., et al. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, 2, 56–67. https://doi.org/10.1038/s42256-019-0138-9. TreeSHAP, used in Milestone 4.
25. Cooper, P. I. (1969). The absorption of radiation in solar stills. *Solar Energy*, 12(3), 333–346. The solar-declination approximation used for day length in the GSI.

### Added in Milestone 5b (checked against Crossref, 2026-11-11)
- McGinnis, S., Kessenich, L., Mearns, L., Cullen, A., Podschwit, H., & Bukovsky, M. (2023). Future regional increases in simultaneous large Western USA wildfires. *International Journal of Wildland Fire*, 32(9), 1304–1314. https://doi.org/10.1071/WF22107. Basis of the simultaneity framing (strain index).
- Podschwit, H., & Cullen, A. (2020). Patterns and trends in simultaneous wildfire activity in the United States from 1984 to 2015. *International Journal of Wildland Fire*, 29(12), 1057–1071. https://doi.org/10.1071/WF19150. Simultaneous fires track the national Preparedness Level; basis of validation 6.1.
- St. Denis, L. A., Short, K. C., McConnell, K., Cook, M. C., Mietkiewicz, N. P., Buckland, M., & Balch, J. K. (2023). All-hazards dataset mined from the US National Incident Management System 1999–2020. *Scientific Data*, 10, 112. https://doi.org/10.1038/s41597-023-01955-0. ICS-209-PLUS, used to recover containment dates (decision M).
- van Buuren, S. (2018). *Flexible Imputation of Missing Data* (2nd ed.). CRC Press. Predictive mean matching (§3.4). *Book; not checked against Crossref.*
