"""Milestone 13, step 1: can a climate model be used at all? File listings and headers only.

Rules F1-F5 of docs/analysis/m13_model_selection.md, for every candidate in
``config['hard_filters']`` (config/profiles/milestone13_screen.yaml). No climate data is downloaded:
file names come from the public S3 listing, calendars and units from the THREDDS header service.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from wildfire import download as dl

_NAME = re.compile(r"/([^/]+)/([^/]+)/([^/]+)/[^/]+_(g[a-z0-9]+)_(\d{4})(?:_v(\d+\.\d+))?\.nc$")


def parse_listing(keys) -> pd.DataFrame:
    """One row per file: scenario, member, variable, grid, year, version."""
    rows = [m.groups() for m in map(_NAME.search, keys) if m]
    df = pd.DataFrame(rows, columns=["scenario", "member", "variable", "grid", "year", "version"])
    df["year"] = df["year"].astype(int)
    df["version"] = df["version"].fillna("1.0")
    return df


def complete_sets(files: pd.DataFrame, need: dict, variables) -> pd.DataFrame:
    """For each (member, grid): how many required variable-years are missing. ``need`` is
    {scenario: (first year, last year)}. F1 passes for a set with none missing."""
    want = {(s, v, y) for s, (y0, y1) in need.items() for v in variables for y in range(y0, y1 + 1)}
    rows = []
    for (member, grid), g in files.groupby(["member", "grid"]):
        have = set(zip(g["scenario"], g["variable"], g["year"]))
        newest = g.assign(v=g["version"].astype(float))
        newest = newest[[k in want for k in zip(g["scenario"], g["variable"], g["year"])]]
        newest = newest.groupby(["scenario", "variable", "year"])["v"].max()
        rows.append({"member": member, "grid": grid, "files_needed": len(want), "files_missing": len(want - have),
                     "versions_used": ";".join(f"v{v}" for v in sorted(newest.unique()))})
    return pd.DataFrame(rows)


def parse_das(text: str, var: str) -> dict:
    """Calendar, units and the model's own name from a THREDDS header (.das) reply."""
    def attr(block, name):
        b = re.search(rf"^    {block} \{{(.*?)^    \}}", text, re.S | re.M)
        m = re.search(rf'String {name} "([^"]*)"', b.group(1)) if b else None
        return m.group(1) if m else None
    return {"calendar": attr("time", "calendar"), "units": attr(var, "units"),
            "header_model": attr("NC_GLOBAL", "cmip6_source_id"), "header_member": attr("NC_GLOBAL", "variant_label")}


def read_headers(config: dict, name: str, member: str, grid: str, files: pd.DataFrame, need: dict) -> pd.DataFrame:
    """Headers of the first needed year of every scenario and variable."""
    base = config["climate"]["ncss_base"].replace("/ncss/grid/", "/dodsC/")

    def one(task):
        s, v = task
        y = need[s][0]
        g = files[(files.scenario == s) & (files.variable == v) & (files.year == y)
                  & (files.member == member) & (files.grid == grid)]
        ver = max(g["version"], key=float)
        fname = dl.nex_filename(v, name, s, member, grid, y, None if ver == "1.0" else ver)
        r = dl._session().get(f"{base}/{name}/{s}/{member}/{v}/{fname}.das", timeout=120)
        r.raise_for_status()
        return {"model": name, "scenario": s, "variable": v, "year": y, "file": fname, **parse_das(r.text, v)}

    tasks = [(s, v) for s in need for v in config["climate"]["variables"]]
    with ThreadPoolExecutor(8) as pool:
        return pd.DataFrame(list(pool.map(one, tasks)))


def judge(cand: dict, sets: pd.DataFrame, gwl: pd.DataFrame, cfg: dict, current_atmospheres: dict) -> dict:
    """Apply F1-F5 to one candidate. ``sets`` is ``complete_sets``; ``gwl`` the warming-level table."""
    full = sets[sets["files_missing"] == 0]
    member = full.iloc[0]["member"] if len(full) else None
    grid = full.iloc[0]["grid"] if len(full) else None
    lo, hi = cfg["tcr_range"]
    same = sorted(m for m, a in current_atmospheres.items() if a == cand["atmosphere"])
    g = gwl[(gwl["model"] == cand["name"]) & (gwl["ensemble"] == member)]
    two = g[g["warming_level"] == 2.0].set_index("exp")
    window = {s: f"{int(two.start_year[s])}-{int(two.end_year[s])}" for s in two.index}
    checks = {"F1_files": len(full) == 1, "F2_not_poor": cand["name"] not in cfg["consistently_poor"],
              "F3_new_atmosphere": not same, "F4_tcr": lo <= cand["tcr"] <= hi, "F5_warming_years": len(two) > 0}
    return {"model": cand["name"], "member": member, "grid": grid, "sets_found": len(sets),
            "files_missing": int(sets["files_missing"].min()), "versions_used": full.iloc[0]["versions_used"] if len(full) else "",
            "tcr": cand["tcr"], "atmosphere": cand["atmosphere"], "same_atmosphere_as": ";".join(same),
            "plus2C_ssp245": window.get("ssp245", ""), "plus2C_ssp585": window.get("ssp585", ""),
            "reaches_4C": bool((g["warming_level"] == 4.0).any()), **checks,
            "eligible": all(checks.values()), "failed": ";".join(k for k, ok in checks.items() if not ok)}


def run(config: dict, gwl: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(one verdict row per candidate, one row per header read)."""
    c, cfg = config["climate"], config["hard_filters"]
    hist, fut = tuple(c["years"]["historical"]), tuple(c["years"]["future"])
    need = {s: hist if s == "historical" else fut for s in c["scenarios"]}
    verdicts, headers = [], []
    for cand in cfg["candidates"]:
        keys = [k for s in need for k in dl.s3_list_keys(c["s3_https"], f"NEX-GDDP-CMIP6/{cand['name']}/{s}/")]
        files = parse_listing(keys)
        v = judge(cand, complete_sets(files, need, c["variables"]), gwl, cfg, cfg["current_atmospheres"])
        if v["member"]:
            h = read_headers(config, cand["name"], v["member"], v["grid"], files, need)
            headers.append(h)
            v["calendar"] = ";".join(sorted(h["calendar"].dropna().unique()))
            v["header_matches"] = bool((h["header_model"] == cand["name"]).all() and (h["header_member"] == v["member"]).all())
            v["needs_calendar_fix"] = "360_day" in v["calendar"]
        verdicts.append(v)
    return pd.DataFrame(verdicts), pd.concat(headers, ignore_index=True)
