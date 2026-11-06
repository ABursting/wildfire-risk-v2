"""Milestone 5b prep: everything the strain index needs that doesn't use projected risk.

    python scripts/strain_prep.py --region california southeast            # all steps
    python scripts/strain_prep.py --region california --steps psa fires

Steps
-----
pl     National Preparedness Level: coverage per year + cross-check against the NICC annual
       report's own "days at each level" table. National, so written once to
       data/published/national/strain_prep_v<N>/.
psa    Download NIFC Predictive Service Areas (a few MB) and assign each 0.25 deg cell to one.
figure One summary figure from existing outputs (not in the default steps):
       figures/strain_prep_containment_v<N>.png
fires  Missing containment dates (finding 1.7e): gaps by year/size/owner/cause, the fill
       (predictive mean matching), the masking test, recovery of real dates from ICS-209-PLUS
       and NIFC WFIGS records (decision M = B), and daily simultaneous large fires per
       region, GACC and PSA under four ways of handling missing dates.

Needs data/raw/<region>/{boundaries,fpa_fod,npl} (restore from Hugging Face) and
data/published/<region>/cells.csv. Outputs go to data/published/<region>/strain_prep_v<N>/,
never overwritten.
"""

import argparse
import json
import logging
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from wildfire import containment as ct  # noqa: E402
from wildfire import strain as st  # noqa: E402
from wildfire.config import REPO_ROOT, load_config  # noqa: E402
from wildfire.download import Budget, http_get, pdf_text  # noqa: E402
from wildfire.milestone2 import published_dir, versioned_path  # noqa: E402

STEPS = ["pl", "psa", "fires"]
OPTIONAL_STEPS = ["figure"]
MILESTONE = "milestone_5b"


def run_folder(base: Path) -> Path:
    out = versioned_path(base, "strain_prep", "")
    out.mkdir(parents=True, exist_ok=False)
    return out


# ------------------------------------------------------------------------------- PL
def step_pl(config: dict, log) -> Path:
    v = config["strain_index"]["validation"]
    out = run_folder(REPO_ROOT / config["storage"]["published_dir"] / "national")
    pl = st.load_pl(config)
    years = tuple(v["years"])
    cov = st.pl_coverage(pl, years)
    cov.to_csv(out / "pl_coverage.csv", index=False)
    sel = pl[(pl["date"].dt.year >= years[0]) & (pl["date"].dt.year <= years[1])]
    sel.to_csv(out / "pl_daily.csv", index=False)

    budget = Budget.from_config(config, MILESTONE)
    with tempfile.TemporaryDirectory(dir=config["paths"]["raw"].parent) as tmp:
        pdf = Path(tmp) / "report.pdf"
        http_get(v["pl_level_table_report"], pdf, budget)
        table = st.parse_report_level_table(pdf_text(pdf))
    table.to_csv(out / "pl_report_table.csv")
    check = st.compare_with_report_table(cov, table)
    check.to_csv(out / "pl_report_check.csv", index=False)

    audit = st.audit_table(sel, "pl_daily (national PL, 1 = low ... 5 = highest strain)",
                           {"pl": "level (1-5)"})
    audit += st.audit_table(cov.drop(columns=["year"]), "pl_coverage (per year)",
                            {c: "days" for c in cov.columns if c.startswith("days") or c.endswith("days")})
    audit += (f"\nyears with gaps: {cov.loc[cov.gap_days > 0, 'year'].tolist()}\n"
              f"years where days at a level differ from the report table: "
              f"{check.loc[check.max_abs_diff > 0, 'year'].tolist()}\n"
              f"report rows that don't add up (typos in the report): "
              f"{check.loc[~check.report_row_consistent, 'year'].tolist()}\n"
              f"largest difference at any level: {int(check.max_abs_diff.max())} days; "
              f"largest PL4+ difference: {int(check.pl4plus_diff.abs().max())} days\n")
    (out / "audit.txt").write_text(audit)
    log.info("PL: %s\n%s", out, audit)
    return out


# ------------------------------------------------------------------------------ PSA
def step_psa(config: dict, out: Path, log) -> pd.DataFrame:
    st.fetch_psa(config, Budget.from_config(config, MILESTONE))
    cells = pd.read_csv(published_dir(config) / "cells.csv", keep_default_na=False,
                        dtype={"gacc": str, "ecoregion_l3": str})
    cells["in_region"] = cells["in_region"].astype(str).eq("True")
    for c in ("lat", "lon"):
        cells[c] = cells[c].astype(float).round(4)
    cells = st.assign_psa(config, cells)
    keep = ["lat", "lon", "in_region", "gacc", "psa", "psa_name", "psa_gacc", "psa_share"]
    cells[keep].to_csv(out / "cells_psa.csv", index=False)
    cov = st.psa_coverage(cells)
    per_psa = (cells[cells.in_region & cells.psa.ne("")].groupby(["psa", "psa_name", "psa_gacc"])
               .agg(cells=("lat", "size"), median_share=("psa_share", "median")).reset_index())
    per_psa.to_csv(out / "psa_units.csv", index=False)
    (out / "psa_coverage.json").write_text(json.dumps(cov, indent=2))
    log.info("PSA %s: %s\n%s", config["region"]["name"], cov, per_psa.to_string())
    return cells


# ---------------------------------------------------------------------------- fires
def step_fires(config: dict, cells: pd.DataFrame | None, out: Path, log) -> None:
    import geopandas as gpd

    si, region = config["strain_index"], config["region"]
    sim = si["validation"]["simultaneous_fires"]
    cf = si["containment_fill"]
    rng = np.random.default_rng(cf["random_state"])
    name = region["name"]
    fires = pd.read_parquet(config["paths"]["raw"] / "fpa_fod" / f"fpa_fod_ed7_{name}.parquet")
    big = st.large_fires(fires, sim["min_size_acres"], region["fire_season_months"])
    years = si["validation"]["years"]
    days = pd.date_range(f"{years[0]}-01-01", f"{years[1]}-12-31", freq="D")

    # units for each fire: the polygon it falls in
    bdir = config["paths"]["raw"] / "boundaries"
    big["gacc"] = st.assign_points(big.LATITUDE.values, big.LONGITUDE.values,
                                   gpd.read_file(bdir / "gacc.gpkg"), "GACCAbbreviation")
    if st.psa_path(config).exists():
        big["psa"] = st.assign_points(big.LATITUDE.values, big.LONGITUDE.values,
                                      gpd.read_file(st.psa_path(config)), "PSANationalCode")

    # --- 1.7e: where are the gaps?
    gaps = []
    for dim in ["FIRE_YEAR", "size_class", "era", "OWNER_DESCR", "NWCG_CAUSE_CLASSIFICATION",
                "STATE", "gacc", "in_season", "MTBS_ID_present"]:
        if dim == "MTBS_ID_present":
            big[dim] = big["MTBS_ID"].notna()
        t = st.containment_gap_summary(big, dim).rename(columns={dim: "value"})
        gaps.append(t.assign(dimension=dim, value=t["value"].astype(str)))
    gaps = pd.concat(gaps)[["dimension", "value", "fires", "missing", "pct_missing"]]
    gaps.to_csv(out / "containment_gaps.csv", index=False)
    known = big[~big.cont_missing]
    dur_by = (known.groupby(["size_class", "era"], observed=True)["duration_days"]
              .describe(percentiles=[.1, .5, .9]).round(1).reset_index())
    dur_by.to_csv(out / "known_durations_by_size_era.csv", index=False)

    # --- the fill and its masking test
    t0 = time.time()
    draws = st.impute_durations(big, cf["n_draws"], cf["k_donors"], rng)
    sc = st.duration_scenarios(big, draws, cf["high_quantile"])
    log.info("%s: imputed %d missing durations x %d draws in %.0f s", name, big.cont_missing.sum(),
             cf["n_draws"], time.time() - t0)
    imp = big.loc[big.cont_missing, ["FOD_ID", "FIRE_YEAR", "FIRE_SIZE", "DISCOVERY_DATE", "gacc"]].copy()
    imp["imputed_median_days"] = np.median(draws[big.cont_missing], axis=1)
    imp["imputed_p10_days"] = np.quantile(draws[big.cont_missing], 0.1, axis=1)
    imp["imputed_p90_days"] = np.quantile(draws[big.cont_missing], 0.9, axis=1)
    imp.to_csv(out / "imputed_durations_plain_fill.csv", index=False)

    t0 = time.time()
    mask = st.masking_test(big, days, cf["masking_repeats"], cf["masking_draws"], cf["k_donors"],
                           cf["high_quantile"], rng)
    mask.to_csv(out / "masking_test_runs.csv", index=False)
    mask_summary = (mask.groupby(["masking", "scenario"]).mean(numeric_only=True)
                    .drop(columns="repeat").round(3).reset_index())
    mask_summary.to_csv(out / "masking_test_summary.csv", index=False)
    log.info("%s masking test (%.0f s):\n%s", name, time.time() - t0, mask_summary.to_string())

    # --- owner decision M = B: recover real dates from other records, then fill the rest
    budget = Budget.from_config(config, MILESTONE)
    links = pd.read_parquet(ct.fetch_fpa_links(config, budget))
    ics = pd.read_parquet(ct.fetch_ics209(config, budget, links))
    wfigs = pd.read_parquet(ct.fetch_wfigs(config, budget, links))
    n_before = len(big)
    big = ct.attach_records(big, links, ics, wfigs)
    if len(big) != n_before:
        raise RuntimeError("linking changed the number of fires")
    agree = ct.source_agreement(big)
    agree.to_csv(out / "containment_source_agreement.csv", index=False)
    cv = ct.cross_validate_fill(big, si["containment_recovery"]["cv_folds"], cf["masking_draws"],
                                cf["k_donors"], rng)
    cv.to_csv(out / "containment_fill_cross_validation.csv", index=False)
    draws_r, source = ct.recover_durations(big, cf["n_draws"], cf["k_donors"], rng)
    big["cont_source"] = source
    summary = ct.recovery_summary(big, source)
    summary.to_csv(out / "containment_recovery_by_year.csv", index=False)
    log.info("%s recovery:\n%s\n%s\n%s", name, agree.to_string(), cv.to_string(),
             summary.tail(1).to_string())
    und = big.cont_missing.to_numpy()
    srcs = big.loc[und, ["FOD_ID", "FIRE_YEAR", "FIRE_SIZE", "DISCOVERY_DATE", "gacc", "cont_source",
                         "ics_dur", "wfigs_dur", "ics_strategy"]].copy()
    srcs["filled_median_days"] = np.median(draws_r[und], axis=1)
    srcs["filled_p10_days"] = np.quantile(draws_r[und], 0.1, axis=1)
    srcs["filled_p90_days"] = np.quantile(draws_r[und], 0.9, axis=1)
    srcs.to_csv(out / "containment_sources.csv", index=False)
    # WFIGS dates are real dates: treat those fires as dated in every scenario
    rec = big.copy()
    wf = source.eq("wfigs").to_numpy()
    rec.loc[wf, "duration_days"] = rec.loc[wf, "wfigs_dur"]
    rec["cont_missing"] = source.isin(["ics209_anchored", "imputed"]).to_numpy()
    sc_plain = sc
    sc = st.duration_scenarios(rec, draws_r, cf["high_quantile"])

    # --- daily simultaneous fires: region and GACC; PSA separately (bigger)
    daily = pd.concat([st.daily_simultaneous(big, sc, days),
                       st.daily_simultaneous(big, sc, days, big["gacc"]).assign(
                           group=lambda d: "gacc:" + d["group"])], ignore_index=True)
    daily.to_csv(out / "simultaneous_fires_daily.csv", index=False)
    if "psa" in big:
        dpsa = st.daily_simultaneous(big, sc, days, big["psa"])
        dpsa.to_csv(out / "simultaneous_fires_daily_psa.csv.gz", index=False)
    annual = st.annual_simultaneous(daily, si["many_fires"])
    annual.to_csv(out / "simultaneous_fires_annual.csv", index=False)

    # --- sensitivity: does the fill choice change what we'd conclude?
    pl = st.load_pl(config)
    pl4 = pl.assign(year=pl.date.dt.year).groupby("year")["pl"].apply(lambda s: int((s >= 4).sum()))
    reg = annual[annual.group == "region"].set_index("year")
    sens = []
    for key in ("drop", "low", "central", "high"):
        a = reg[f"fire_days_{key}"]
        sens.append({
            "scenario": key,
            "total_fire_days": a.sum(),
            "ratio_to_central": a.sum() / reg["fire_days_central"].sum(),
            "spearman_years_vs_central": a.rank().corr(reg["fire_days_central"].rank()),
            "spearman_fire_days_vs_PL4plus_days": a.rank().corr(pl4.reindex(a.index).rank()),
            "spearman_daysge_many_vs_PL4plus_days": reg[f"days_ge{si['many_fires']}_{key}"].rank().corr(
                pl4.reindex(a.index).rank()),
            "top5_years": ",".join(map(str, a.sort_values(ascending=False).index[:5])),
        })
    plain = st.annual_simultaneous(st.daily_simultaneous(big, sc_plain, days), si["many_fires"]).set_index("year")
    a = plain["fire_days_central"]
    sens.append({
        "scenario": "central_plain_fill (before recovery)",
        "total_fire_days": a.sum(),
        "ratio_to_central": a.sum() / reg["fire_days_central"].sum(),
        "spearman_years_vs_central": a.rank().corr(reg["fire_days_central"].rank()),
        "spearman_fire_days_vs_PL4plus_days": a.rank().corr(pl4.reindex(a.index).rank()),
        "spearman_daysge_many_vs_PL4plus_days": plain[f"days_ge{si['many_fires']}_central"].rank().corr(
            pl4.reindex(a.index).rank()),
        "top5_years": ",".join(map(str, a.sort_values(ascending=False).index[:5])),
    })
    sens = pd.DataFrame(sens).round(3)
    sens.to_csv(out / "containment_sensitivity.csv", index=False)
    log.info("%s sensitivity:\n%s", name, sens.to_string())

    units = {c: "fires active" for c in ["drop", "low", "central", "central_p05", "central_p95", "high"]}
    audit = st.audit_table(big[["FIRE_SIZE", "duration_days"]].assign(date=big.DISCOVERY_DATE),
                           f"{name}: fires >= {sim['min_size_acres']} acres",
                           {"FIRE_SIZE": "acres", "duration_days": "days (NaN = no containment date)"})
    audit += f"fires without containment date: {int(big.cont_missing.sum())} of {len(big)} ({100 * big.cont_missing.mean():.1f} %)\n\n"
    audit += st.audit_table(imp[["imputed_median_days", "imputed_p10_days", "imputed_p90_days"]],
                            f"{name}: imputed durations (missing fires only)",
                            {c: "days" for c in imp.columns})
    audit += f"\nwhere undated fires' dates came from: {source[big.cont_missing].value_counts().to_dict()}\n"
    audit += st.audit_table(srcs[["filled_median_days", "filled_p10_days", "filled_p90_days", "ics_dur", "wfigs_dur"]],
                            f"{name}: recovered/filled durations (undated fires only)",
                            {c: "days" for c in srcs.columns})
    for grp, g in daily.groupby("group"):
        audit += st.audit_table(g.drop(columns="group"), f"{name}: simultaneous_fires_daily [{grp}]", units)
    if "psa" in big:
        audit += st.audit_table(dpsa.drop(columns="group"), f"{name}: simultaneous_fires_daily_psa (all PSAs stacked)", units)
        audit += f"fires per PSA: {big.psa.value_counts().to_dict()}\n"
    audit += f"fires per GACC: {big.gacc.value_counts().to_dict()}\n"
    (out / "audit.txt").write_text(audit)
    log.info("%s audit:\n%s", name, audit)


# --------------------------------------------------------------------------- figure
def step_figure(regions: list[str], log) -> Path:
    """Per region: share of >= 1,000-acre fires missing a containment date, by year; and
    yearly fire-days (sum of daily active large fires) under three ways of handling them."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, ink2, grid = "#0b0b0b", "#52514e", "#e4e3df"
    series = [("drop", "Undated fires dropped", "#eb6834", (0, (4, 2))),
              ("central", "Recovered + filled (central)", "#2a78d6", "-"),
              ("high", "Recovered + filled (high)", "#1baf7a", (0, (1, 1.5)))]
    fig, axes = plt.subplots(len(regions), 2, figsize=(12, 3.6 * len(regions)), squeeze=False,
                             facecolor="#fcfcfb")
    for row, region in zip(axes, regions):
        config = load_config(region)
        out = sorted(published_dir(config).glob("strain_prep_v*"), key=lambda p: int(p.name.rsplit("v", 1)[1]))[-1]
        gaps = pd.read_csv(out / "containment_gaps.csv")
        g = gaps[gaps.dimension == "FIRE_YEAR"].astype({"value": int})
        ann = pd.read_csv(out / "simultaneous_fires_annual.csv")
        ann = ann[ann.group == "region"]
        label = config["region"]["label"]
        ax = row[0]
        rec_path = out / "containment_recovery_by_year.csv"
        if rec_path.exists():
            rec = pd.read_csv(rec_path)
            rec = rec[rec.year != "all"].astype({"year": int}).set_index("year")
            n = g.set_index("value")["fires"]
            found = 100 * (rec["wfigs"] + rec["ics209_anchored"]).reindex(n.index, fill_value=0) / n
            filled = 100 * rec["imputed"].reindex(n.index, fill_value=0) / n
            ax.bar(n.index, found, width=0.8, color="#2a78d6", label="Date recovered from incident records")
            ax.bar(n.index, filled, bottom=found, width=0.8, color="#eb6834", label="Still filled statistically",
                   edgecolor="#fcfcfb", linewidth=1)
            ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=2)
            ax.set_ylim(top=float((found + filled).max()) * 1.25)
        else:
            ax.bar(g["value"], g["pct_missing"], width=0.8, color="#2a78d6")
        ax.set_title(f"{label}: fires >= 1,000 acres with no containment date", loc="left", color=ink, fontsize=11)
        ax.set_ylabel("% of that year's fires", color=ink2)
        ax = row[1]
        for key, name, color, ls in series:
            ax.plot(ann["year"], ann[f"fire_days_{key}"], color=color, lw=2, ls=ls, label=name)
            last = ann.iloc[-1]
            ax.annotate(name, (last["year"], last[f"fire_days_{key}"]), xytext=(6, 0),
                        textcoords="offset points", va="center", fontsize=8, color=ink2)
        ax.set_title(f"{label}: fire-days per year (active large fires summed over days)", loc="left",
                     color=ink, fontsize=11)
        ax.set_ylabel("fire-days", color=ink2)
        ax.legend(frameon=False, fontsize=8, loc="upper left")
        ax.set_xlim(right=2034)
        for ax in row:
            ax.set_facecolor("#fcfcfb")
            ax.grid(axis="y", color=grid, lw=0.8)
            ax.set_axisbelow(True)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            ax.tick_params(colors=ink2, labelsize=8)
    fig.tight_layout()
    path = versioned_path(REPO_ROOT / "figures", "strain_prep_containment", ".png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    log.info("figure: %s", path)
    return path


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", nargs="+", required=True)
    ap.add_argument("--steps", nargs="+", default=STEPS, choices=STEPS + OPTIONAL_STEPS)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    log = logging.getLogger("strain_prep")
    if "pl" in args.steps:
        step_pl(load_config(args.region[0]), log)
    for region in args.region:
        config = load_config(region)
        if not {"psa", "fires"} & set(args.steps):
            continue
        out = run_folder(published_dir(config))
        cells = step_psa(config, out, log) if "psa" in args.steps else None
        if "fires" in args.steps:
            step_fires(config, cells, out, log)
        log.info("%s outputs: %s", region, out)
    if "figure" in args.steps:
        step_figure(args.region, log)


if __name__ == "__main__":
    main()
