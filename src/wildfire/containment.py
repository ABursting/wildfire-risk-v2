"""Recovering missing containment dates from other fire records (owner decision M = B).

In plain English
----------------
About 30 % of fires >= 1,000 acres in FPA-FOD have no containment date. Before filling them
statistically, look for the real date in two other official records, linked by IDs that the
records themselves publish (no fuzzy matching on names or places):

- **ICS-209-PLUS** (St. Denis et al. 2023; incident status reports 1999-2020). FPA-FOD's
  ``ICS_209_PLUS_INCIDENT_JOIN_ID`` points to the incident. Its daily reports give "percent
  contained"; the first report at 100 % is a containment date.
- **NIFC WFIGS incident records** (2014 on). FPA-FOD records from InFORM carry the national
  ``UniqueFireIdentifier`` inside their ``FPA_ID`` (``INF-2021-CALFD-001448``).

What testing showed (docs/STRAIN_INDEX.md, section 2b):
- WFIGS containment dates *are* FPA-FOD's dates for InFORM records (identical on 99-100 % of
  fires that have both), so they can be used directly, but almost no undated fire has one.
- The ICS-209 "100 % contained" date agrees with FPA-FOD's to within a week on 73-82 % of
  fires, but for long federal fires it comes weeks earlier: the two systems define
  "contained" differently. Used raw, it undercounts California fire-days by ~28 %.
- So the ICS-209 date is used as **evidence**, not as the answer: a *report-anchored* fill
  adds log(1 + report duration) to the matching model and copies the FPA-FOD duration of the
  most similar fires that have both dates. Cross-validated, this halves the per-fire error of
  the plain fill and keeps fire-day totals unbiased.

Every fire gets a ``cont_source`` label:
``fpa`` (FPA-FOD's own date), ``wfigs`` (recovered exactly), ``ics209_anchored`` (filled using its
incident report), ``imputed`` (plain fill: no usable record, including all of 1992-1998).
"""
from __future__ import annotations

import json
import tempfile
import urllib.parse
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from wildfire import strain as st

LINK_COLUMNS = ["FOD_ID", "FPA_ID", "SOURCE_SYSTEM", "NWCG_REPORTING_AGENCY", "LOCAL_INCIDENT_ID",
                "FIRE_CODE", "ICS_209_PLUS_INCIDENT_JOIN_ID", "ICS_209_PLUS_COMPLEX_JOIN_ID", "COMPLEX_NAME"]
WFIGS_FIELDS = ("UniqueFireIdentifier,IrwinID,IncidentName,FireDiscoveryDateTime,ContainmentDateTime,"
                "ControlDateTime,FireOutDateTime,IncidentSize,POOState")
# Local time zone per state, to turn WFIGS UTC timestamps into local calendar dates.
STATE_TZ = {"CA": "America/Los_Angeles", "FL": "America/New_York", "GA": "America/New_York",
            "SC": "America/New_York", "NC": "America/New_York", "VA": "America/New_York",
            "KY": "America/New_York", "TN": "America/Chicago", "AL": "America/Chicago",
            "MS": "America/Chicago", "LA": "America/Chicago", "AR": "America/Chicago",
            "OK": "America/Chicago", "TX": "America/Chicago", "MO": "America/Chicago",
            "KS": "America/Chicago", "NV": "America/Los_Angeles", "OR": "America/Los_Angeles",
            "AZ": "America/Phoenix", "WV": "America/New_York"}
SOURCE_ORDER = ["fpa", "wfigs", "ics209_anchored", "imputed"]


def link_dir(config: dict) -> Path:
    return config["paths"]["raw"] / "fire_links"


def parse_dates(s: pd.Series) -> pd.Series:
    """ICS-209-PLUS mixes 'YYYY-MM-DD' and 'YYYY-MM-DD HH:MM:SS' in one column; pandas' default
    guesses one format and silently blanks the other (~95 % of dates were lost that way)."""
    return pd.to_datetime(s, errors="coerce", format="ISO8601").dt.normalize()


# ----------------------------------------------------------------------- downloads
def fetch_fpa_links(config: dict, budget) -> Path:
    """FPA-FOD's link columns (IDs into ICS-209-PLUS and InFORM) for the region's large fires.
    The national file is read and deleted; only the region's rows are kept."""
    import sqlite3

    from wildfire.download import http_get, is_verified, write_sidecar

    min_acres = config["strain_index"]["validation"]["simultaneous_fires"]["min_size_acres"]
    dest = link_dir(config) / f"fpa_fod_ed{config['labels']['edition']}_links.parquet"
    if is_verified(dest):
        return dest
    fires = pd.read_parquet(_fpa_path(config), columns=["FOD_ID", "FIRE_SIZE"])
    ids = set(fires.loc[fires["FIRE_SIZE"] >= min_acres, "FOD_ID"])
    with tempfile.TemporaryDirectory(dir=config["paths"]["raw"].parent) as tmp:
        zpath = Path(tmp) / "fpa.zip"
        n = http_get(config["labels"]["url"], zpath, budget, timeout=900)
        with zipfile.ZipFile(zpath) as z:
            member = next(m for m in z.namelist() if m.endswith(".sqlite"))
            z.extract(member, tmp)
        zpath.unlink()
        con = sqlite3.connect(f"file:{Path(tmp) / member}?mode=ro", uri=True)
        links = pd.read_sql(f"SELECT {', '.join(LINK_COLUMNS)} FROM Fires WHERE FIRE_SIZE >= {float(min_acres)}", con)
        con.close()
    links = links[links["FOD_ID"].isin(ids)].reset_index(drop=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    links.to_parquet(dest, index=False)
    write_sidecar(dest, dataset="fpa_fod_links", source_url=config["labels"]["url"], rows=len(links),
                  national_file_bytes=n, note=f"link columns for fires >= {min_acres} acres")
    return dest


def summarize_ics_incidents(sitreps: pd.DataFrame, incidents: pd.DataFrame) -> pd.DataFrame:
    """One row per incident: first day at 100 % contained, highest % contained, final report
    date, 95 %-of-final-size date, and the most common suppression strategy.

    Percent values are used only where the unit is a percentage (not 'MMA') and <= 100.
    """
    s = sitreps.copy()
    s["date"] = parse_dates(s["REPORT_TO_DATE"])
    pct = s["PCT_CONTAINED_COMPLETED"].where(s["PCT_CONT_COMPL_UOM_ABBREV"].ne("MMA")
                                             & (s["PCT_CONTAINED_COMPLETED"] <= 100))
    first100 = s[pct >= 100].groupby("INCIDENT_ID")["date"].min().rename("ics_cont100")
    maxpct = pct.groupby(s["INCIDENT_ID"]).max().rename("ics_max_pct")
    strategy = (s.dropna(subset=["SUPPRESSION_METHOD"]).groupby("INCIDENT_ID")["SUPPRESSION_METHOD"]
                .agg(lambda x: x.mode().iloc[0]).rename("ics_strategy"))
    inc = incidents[["INCIDENT_ID", "DISCOVERY_DATE", "FINAL_REPORT_DATE", "WF_CESSATION_DATE"]].copy()
    for c in ["DISCOVERY_DATE", "FINAL_REPORT_DATE", "WF_CESSATION_DATE"]:
        inc[c] = parse_dates(inc[c])
    inc = inc.rename(columns={"DISCOVERY_DATE": "ics_discovery", "FINAL_REPORT_DATE": "ics_final_report",
                              "WF_CESSATION_DATE": "ics_cessation"})
    return inc.set_index("INCIDENT_ID").join([first100, maxpct, strategy]).reset_index()


def fetch_ics209(config: dict, budget, links: pd.DataFrame) -> Path:
    """ICS-209-PLUS wildfire tables (49 MB zip), summarised per incident, kept only for
    incidents linked to the region's large fires."""
    from wildfire.download import http_get, is_verified, write_sidecar

    src = config["strain_index"]["containment_recovery"]["ics209plus"]
    dest = link_dir(config) / "ics209plus_incidents.parquet"
    if is_verified(dest):
        return dest
    with tempfile.TemporaryDirectory(dir=config["paths"]["raw"].parent) as tmp:
        zpath = Path(tmp) / "ics.zip"
        n = http_get(src["url"], zpath, budget, timeout=900)
        with zipfile.ZipFile(zpath) as z:
            def member(suffix):
                return next(m for m in z.namelist() if m.endswith(suffix) and "__MACOSX" not in m)
            with z.open(member(src["sitreps_file"])) as f:
                sitreps = pd.read_csv(f, low_memory=False, usecols=[
                    "INCIDENT_ID", "REPORT_TO_DATE", "PCT_CONTAINED_COMPLETED",
                    "PCT_CONT_COMPL_UOM_ABBREV", "SUPPRESSION_METHOD"])
            with z.open(member(src["incidents_file"])) as f:
                incidents = pd.read_csv(f, low_memory=False)
    wanted = set(links["ICS_209_PLUS_INCIDENT_JOIN_ID"].dropna())
    out = summarize_ics_incidents(sitreps[sitreps["INCIDENT_ID"].isin(wanted)],
                                  incidents[incidents["INCIDENT_ID"].isin(wanted)])
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(dest, index=False)
    write_sidecar(dest, dataset="ics209plus_incidents", source_url=src["url"], doi=src["doi"],
                  rows=len(out), national_file_bytes=n,
                  note="per-incident summary of linked incidents only (first 100%-contained report etc.)")
    return dest


def unique_fire_id(fpa_id: pd.Series) -> pd.Series:
    """'INF-2021-CALFD-001448' -> '2021-CALFD-001448' (InFORM records only; else NaN)."""
    s = fpa_id.astype("string")
    return s.where(s.str.startswith("INF-")).str[4:]


def to_local_date(ts: pd.Series, state: pd.Series) -> pd.Series:
    """UTC timestamps -> local calendar dates, using the state's time zone (POOState 'US-CA')."""
    out = []
    for t, s in zip(ts, state.astype(str).str[-2:]):
        if pd.isna(t):
            out.append(pd.NaT)
        else:
            out.append(t.tz_convert(STATE_TZ.get(s, "America/Chicago")).tz_localize(None).normalize())
    return pd.Series(pd.to_datetime(out), index=ts.index)


def fetch_wfigs(config: dict, budget, links: pd.DataFrame, chunk: int = 80) -> Path:
    """NIFC WFIGS incident records for the region's InFORM-sourced large fires (a few hundred
    rows, queried by UniqueFireIdentifier). Dates are converted to local calendar dates."""
    import urllib.request

    from wildfire.download import write_sidecar, is_verified

    dest = link_dir(config) / "wfigs_incidents.parquet"
    if is_verified(dest):
        return dest
    url = config["strain_index"]["containment_recovery"]["wfigs_incidents"] + "/query"
    ids = unique_fire_id(links["FPA_ID"]).dropna().unique().tolist()
    rows, nbytes = [], 0
    for i in range(0, len(ids), chunk):
        part = ids[i:i + chunk]
        q = {"where": "UniqueFireIdentifier IN (%s)" % ",".join(f"'{x}'" for x in part),
             "outFields": WFIGS_FIELDS, "returnGeometry": "false", "f": "json"}
        budget.check()
        req = urllib.request.Request(url, data=urllib.parse.urlencode(q).encode())
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = resp.read()
        nbytes += len(body)
        budget.add(len(body))
        d = json.loads(body)
        if "error" in d:
            raise RuntimeError(f"WFIGS query failed: {d['error']}")
        rows += [f["attributes"] for f in d["features"]]
    w = pd.DataFrame(rows, columns=WFIGS_FIELDS.split(","))
    for c in ["FireDiscoveryDateTime", "ContainmentDateTime", "ControlDateTime", "FireOutDateTime"]:
        w[c + "_local"] = to_local_date(pd.to_datetime(w[c], unit="ms", utc=True), w["POOState"])
        w = w.drop(columns=c)
    dest.parent.mkdir(parents=True, exist_ok=True)
    w.to_parquet(dest, index=False)
    write_sidecar(dest, dataset="wfigs_incidents", source_url=url, rows=len(w), transferred_bytes=nbytes,
                  note=f"queried {len(ids)} UniqueFireIdentifiers; dates are local calendar dates")
    return dest


def _fpa_path(config: dict) -> Path:
    return config["paths"]["raw"] / "fpa_fod" / f"fpa_fod_ed{config['labels']['edition']}_{config['region']['name']}.parquet"


# ----------------------------------------------------------------------- linking
def attach_records(big: pd.DataFrame, links: pd.DataFrame, ics: pd.DataFrame, wfigs: pd.DataFrame) -> pd.DataFrame:
    """Add the other records' dates to each large fire (by published IDs only).

    New columns: ``ics_dur`` (days from FPA discovery to the first 100 %-contained report,
    clipped at 0), ``wfigs_dur`` (days to WFIGS containment), plus link diagnostics.
    """
    out = big.merge(links[["FOD_ID", "FPA_ID", "SOURCE_SYSTEM", "ICS_209_PLUS_INCIDENT_JOIN_ID"]],
                    on="FOD_ID", how="left", validate="one_to_one")
    out = out.merge(ics, left_on="ICS_209_PLUS_INCIDENT_JOIN_ID", right_on="INCIDENT_ID", how="left")
    out["ufi"] = unique_fire_id(out["FPA_ID"])
    w = wfigs.drop_duplicates("UniqueFireIdentifier")
    out = out.merge(w[["UniqueFireIdentifier", "ContainmentDateTime_local", "FireDiscoveryDateTime_local"]],
                    left_on="ufi", right_on="UniqueFireIdentifier", how="left")
    out["ics_dur"] = (out["ics_cont100"] - out["DISCOVERY_DATE"]).dt.days.clip(lower=0).astype(float)
    out["wfigs_dur"] = (out["ContainmentDateTime_local"] - out["DISCOVERY_DATE"]).dt.days.astype(float)
    out.loc[out["wfigs_dur"] < 0, "wfigs_dur"] = np.nan
    out["has_ics_link"] = out["ICS_209_PLUS_INCIDENT_JOIN_ID"].notna()
    out["ics_found"] = out["INCIDENT_ID"].notna()
    return out


def source_agreement(df: pd.DataFrame) -> pd.DataFrame:
    """For fires with an FPA-FOD date *and* another record's date: how closely they agree."""
    rows = []
    known = ~df["cont_missing"]
    for name, col in [("wfigs_containment", "wfigs_dur"), ("ics209_first_100pct", "ics_dur")]:
        sel = known & df[col].notna()
        d = (df.loc[sel, col] - df.loc[sel, "duration_days"]).to_numpy()
        if len(d) == 0:
            continue
        total_ratio = (df.loc[sel, col].sum() + sel.sum()) / (df.loc[sel, "duration_days"].sum() + sel.sum())
        rows.append({"record": name, "fires": int(sel.sum()), "pct_exact": 100 * np.mean(d == 0),
                     "pct_within_1d": 100 * np.mean(np.abs(d) <= 1), "pct_within_3d": 100 * np.mean(np.abs(d) <= 3),
                     "pct_within_7d": 100 * np.mean(np.abs(d) <= 7), "median_diff_days": float(np.median(d)),
                     "mean_diff_days": float(np.mean(d)), "fire_days_ratio": float(total_ratio)})
    return pd.DataFrame(rows).round(3)


def anchored_covariates(df: pd.DataFrame) -> np.ndarray:
    """The plain fill's covariates plus log(1 + report duration)."""
    return np.column_stack([st.duration_covariates(df), np.log1p(df["ics_dur"].fillna(0).to_numpy(float))])


def recover_durations(df: pd.DataFrame, n_draws: int, k_donors: int, rng: np.random.Generator,
                      missing: np.ndarray | None = None) -> tuple[np.ndarray, pd.Series]:
    """(fires x draws) durations and each fire's ``cont_source`` (see module docstring).

    Order of evidence for a fire without an FPA-FOD date:
    1. a WFIGS containment date (same definition as FPA-FOD): used as is, in every draw;
    2. an ICS-209 100 %-contained date: report-anchored fill (donors: fires with both dates);
    3. otherwise: the plain fill (donors: all fires with an FPA-FOD date).
    ``missing`` overrides which fires count as undated (cross-validation).
    """
    missing = df["cont_missing"].to_numpy() if missing is None else np.asarray(missing, bool)
    dur = df["duration_days"].to_numpy(float)
    out = np.repeat(np.where(missing, np.nan, dur)[:, None], n_draws, axis=1)
    source = pd.Series(np.where(missing, "imputed", "fpa"), index=df.index, dtype=object)

    wf = missing & df["wfigs_dur"].notna().to_numpy()
    out[wf] = df["wfigs_dur"].to_numpy(float)[wf, None]
    source[wf] = "wfigs"

    has_ics = df["ics_dur"].notna().to_numpy()
    anchored = missing & ~wf & has_ics
    if anchored.any():
        donors = ~missing & has_ics
        draws = st.impute_durations(df, n_draws, k_donors, rng, missing=missing, X=anchored_covariates(df),
                                    donors_mask=donors, targets_mask=anchored)
        out[anchored] = draws[anchored]
        source[anchored] = "ics209_anchored"

    rest = missing & ~wf & ~anchored
    if rest.any():
        draws = st.impute_durations(df, n_draws, k_donors, rng, missing=missing, targets_mask=rest)
        out[rest] = draws[rest]
    return out, source


def cross_validate_fill(df: pd.DataFrame, n_folds: int, n_draws: int, k_donors: int,
                        rng: np.random.Generator) -> pd.DataFrame:
    """Per-fire accuracy of three ways to date a fire, on fires that have an FPA-FOD date *and*
    an ICS-209 100 % date: hide the FPA-FOD date (fold by fold), estimate it, compare.

    - ``raw_report``: the ICS-209 date itself;
    - ``plain_fill``: the fill without the report;
    - ``report_anchored_fill``: the fill that uses the report (what ``recover_durations`` does).
    """
    test = (~df["cont_missing"] & df["ics_dur"].notna()).to_numpy()
    idx = np.flatnonzero(test)
    fold = rng.integers(0, n_folds, len(idx))
    truth = df["duration_days"].to_numpy(float)[idx]
    est = {"raw_report": df["ics_dur"].to_numpy(float)[idx],
           "plain_fill": np.zeros((len(idx), n_draws)), "report_anchored_fill": np.zeros((len(idx), n_draws))}
    base_missing = df["cont_missing"].to_numpy()
    for k in range(n_folds):
        hide = base_missing.copy()
        hide[idx[fold == k]] = True
        target = np.zeros(len(df), bool)
        target[idx[fold == k]] = True
        d_plain = st.impute_durations(df, n_draws, k_donors, rng, missing=hide, targets_mask=target)
        d_anch = st.impute_durations(df, n_draws, k_donors, rng, missing=hide, X=anchored_covariates(df),
                                     donors_mask=~hide & df["ics_dur"].notna().to_numpy(), targets_mask=target)
        est["plain_fill"][fold == k] = d_plain[idx[fold == k]]
        est["report_anchored_fill"][fold == k] = d_anch[idx[fold == k]]
    rows = []
    for name, v in est.items():
        point = v if v.ndim == 1 else np.median(v, axis=1)
        mean = v if v.ndim == 1 else v.mean(axis=1)
        e = point - truth
        rows.append({"method": name, "fires": len(idx), "pct_within_1d": 100 * np.mean(np.abs(e) <= 1),
                     "pct_within_3d": 100 * np.mean(np.abs(e) <= 3), "pct_within_7d": 100 * np.mean(np.abs(e) <= 7),
                     "median_abs_err_days": float(np.median(np.abs(e))),
                     "fire_days_ratio": float((mean.sum() + len(idx)) / (truth.sum() + len(idx)))})
    return pd.DataFrame(rows).round(3)


def recovery_summary(df: pd.DataFrame, source: pd.Series) -> pd.DataFrame:
    """Where each undated fire's date came from, by year and overall."""
    und = df["cont_missing"]
    t = pd.crosstab(df.loc[und, "FIRE_YEAR"], source[und]).reindex(columns=SOURCE_ORDER[1:], fill_value=0)
    t.loc["all"] = t.sum()
    t["undated_fires"] = t.sum(axis=1)
    t["pct_with_record"] = (100 * (t["wfigs"] + t["ics209_anchored"]) / t["undated_fires"]).round(1)
    return t.reset_index().rename(columns={"FIRE_YEAR": "year"})
