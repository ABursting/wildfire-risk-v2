"""Milestone 1 data acquisition.

Every download here is:
- region-subset before it is saved (global/national files only ever live in a temp
  folder and are deleted right after cropping);
- resumable and idempotent: each saved file has a ``.json`` sidecar with its SHA-256,
  so a re-run skips files that are already present and verified;
- counted against the transfer budget in ``config['data_budget']``.

Sources and choices are documented in docs/DATA_DECISIONS.md.
"""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import re
import shutil
import tempfile
import threading
import time
import urllib.parse
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from wildfire.config import REPO_ROOT

log = logging.getLogger(__name__)

GRID_RES = 0.25  # NEX-GDDP-CMIP6 grid spacing (degrees); cell centres sit at k*0.25 + 0.125
JULIAN_UNIX_EPOCH = 2440587.5  # Julian day number of 1970-01-01T00:00


# --------------------------------------------------------------------------------------
# Transfer budget
# --------------------------------------------------------------------------------------
class BudgetExceeded(RuntimeError):
    """Raised before a transfer would push the running total over the approved limit."""


class Budget:
    """Running total of bytes transferred, persisted in a JSON ledger so resumed runs add up.

    ``limit_gb`` is the cap for this milestone. Temporary national/global files count in
    full, because they really are transferred even though they are deleted afterwards.
    """

    def __init__(self, limit_gb: float, ledger: Path | None = None, milestone: str = "milestone_1"):
        self.limit = limit_gb * 1e9
        self.ledger = ledger
        self.milestone = milestone
        self._lock = threading.Lock()
        self.total = 0.0
        if ledger and ledger.exists():
            self.total = json.loads(ledger.read_text()).get(milestone, 0.0)

    @classmethod
    def from_config(cls, config: dict, milestone: str = "milestone_1") -> "Budget":
        budget = config["data_budget"]
        limit = budget.get("approved_overrides", {}).get(milestone, budget["stop_and_report_gb"])
        return cls(limit, REPO_ROOT / config["storage"]["ledger"], milestone)

    @property
    def total_gb(self) -> float:
        return self.total / 1e9

    def check(self, expected_bytes: float = 0) -> None:
        if self.total + expected_bytes > self.limit:
            raise BudgetExceeded(
                f"Stopping: {self.total_gb:.2f} GB transferred so far; the next transfer "
                f"(~{expected_bytes / 1e9:.2f} GB) would exceed the {self.limit / 1e9:.0f} GB "
                f"limit for {self.milestone}. Report to the owner before continuing."
            )

    def add(self, n_bytes: int) -> None:
        with self._lock:
            self.total += n_bytes
            if self.ledger:
                self.ledger.parent.mkdir(parents=True, exist_ok=True)
                data = json.loads(self.ledger.read_text()) if self.ledger.exists() else {}
                data[self.milestone] = self.total
                self.ledger.write_text(json.dumps(data, indent=2))


# --------------------------------------------------------------------------------------
# Files, checksums and HTTP
# --------------------------------------------------------------------------------------
def sha256(path: Path, chunk: int = 2**20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def sidecar_path(path: Path) -> Path:
    return path.with_name(path.name + ".json")


def write_sidecar(path: Path, **meta) -> dict:
    meta = {
        "file": path.name,
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **meta,
    }
    sidecar_path(path).write_text(json.dumps(meta, indent=2, default=str))
    return meta


def is_verified(path: Path) -> bool:
    """True if ``path`` exists and matches the size and checksum in its sidecar."""
    side = sidecar_path(path)
    if not (path.exists() and side.exists()):
        return False
    meta = json.loads(side.read_text())
    return path.stat().st_size == meta.get("bytes") and sha256(path) == meta.get("sha256")


_thread_local = threading.local()

# The HDF5/netCDF C libraries are not thread-safe: opening or writing NetCDF files from
# several threads at once segfaults (seen in the first test run). Downloads stay parallel;
# all NetCDF reads/writes go through this lock.
NETCDF_LOCK = threading.Lock()
CFTIME = xr.coders.CFDatetimeCoder(use_cftime=True)


def _session():
    import requests

    if not hasattr(_thread_local, "session"):
        _thread_local.session = requests.Session()
    return _thread_local.session


def http_get(url: str, dest: Path, budget: Budget | None = None, retries: int = 4,
             timeout: int = 300) -> int:
    """Stream ``url`` to ``dest`` (via ``dest.part``); return bytes transferred.

    Retries network errors with exponential backoff (2, 4, 8, 16 s). Bytes from failed
    attempts still count against the budget, because they were transferred.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(retries + 1):
        received = 0
        try:
            if budget:
                budget.check()
            with _session().get(url, stream=True, timeout=timeout) as r:
                r.raise_for_status()
                with open(part, "wb") as f:
                    for block in r.iter_content(2**20):
                        f.write(block)
                        received += len(block)
            if budget:
                budget.add(received)
            part.replace(dest)
            return received
        except BudgetExceeded:
            raise
        except Exception as err:  # network or HTTP error
            if budget:
                budget.add(received)
            part.unlink(missing_ok=True)
            if attempt == retries:
                raise
            wait = 2 ** (attempt + 1)
            log.warning("GET failed (%s); retry %d/%d in %ds: %s", err, attempt + 1, retries, wait, url)
            time.sleep(wait)
    raise AssertionError("unreachable")


# --------------------------------------------------------------------------------------
# The common 0.25 deg grid
# --------------------------------------------------------------------------------------
def region_grid(region: dict) -> tuple[np.ndarray, np.ndarray]:
    """Cell-centre latitudes and longitudes (-180..180) of NEX-GDDP cells inside the bbox."""

    def centres(lo, hi):
        first = np.ceil((lo - GRID_RES / 2) / GRID_RES) * GRID_RES + GRID_RES / 2
        return np.round(np.arange(first, hi - GRID_RES / 2 + 1e-9, GRID_RES), 4)

    return centres(*region["lat"]), centres(*region["lon"])


def to_lon180(lon):
    return ((np.asarray(lon) + 180) % 360) - 180


def crop_to_grid(ds: xr.Dataset, region: dict) -> xr.Dataset:
    """Crop a NEX-GDDP-style dataset (lon 0..360 or -180..180) to the region's grid cells."""
    lat, lon = region_grid(region)
    ds = ds.assign_coords(lon=np.round(to_lon180(ds["lon"].values), 4), lat=np.round(ds["lat"].values, 4))
    ds = ds.sortby("lon").sortby("lat")
    return ds.sel(lat=lat, lon=lon)


def _bin_reduce(values: np.ndarray, bins: np.ndarray, axis: int, n_bins: int):
    """Sum and non-NaN count of ``values`` along ``axis`` for contiguous integer ``bins``."""
    keep = (bins >= 0) & (bins < n_bins)
    values = np.compress(keep, values, axis=axis)
    bins = bins[keep]
    finite = np.isfinite(values)
    filled = np.where(finite, values, 0.0)
    starts = np.flatnonzero(np.r_[True, bins[1:] != bins[:-1]])
    sums = np.add.reduceat(filled, starts, axis=axis)
    counts = np.add.reduceat(finite.astype(np.int32), starts, axis=axis)
    shape = list(values.shape)
    shape[axis] = n_bins
    out_s, out_c = np.zeros(shape), np.zeros(shape, dtype=np.int32)
    idx = [slice(None)] * values.ndim
    idx[axis] = bins[starts]
    out_s[tuple(idx)], out_c[tuple(idx)] = sums, counts
    return out_s, out_c


def block_mean(values: np.ndarray, lat: np.ndarray, lon: np.ndarray, grid_lat: np.ndarray,
               grid_lon: np.ndarray, min_fraction: float = 0.5) -> np.ndarray:
    """Average fine cells (``values[..., lat, lon]``) into the 0.25 deg cells they fall in.

    A fine cell belongs to the coarse cell containing its centre. Coarse cells where fewer
    than ``min_fraction`` of the fine cells have data (e.g. mostly ocean) become NaN.
    Unweighted: within 0.25 deg the change in cell area with latitude is < 0.5%.
    """
    if lat[0] > lat[-1]:  # gridMET latitudes run north -> south
        lat, values = lat[::-1], values[..., ::-1, :]
    iy = np.floor((lat - (grid_lat[0] - GRID_RES / 2)) / GRID_RES).astype(int)
    ix = np.floor((lon - (grid_lon[0] - GRID_RES / 2)) / GRID_RES).astype(int)
    v = values.astype(np.float64)
    s, c = _bin_reduce(v, ix, axis=v.ndim - 1, n_bins=len(grid_lon))
    s, _ = _bin_reduce(s, iy, axis=v.ndim - 2, n_bins=len(grid_lat))
    c, _ = _bin_reduce(c.astype(np.float64), iy, axis=v.ndim - 2, n_bins=len(grid_lat))
    # number of fine cells (with or without data) in each coarse cell
    n_y = np.bincount(iy[(iy >= 0) & (iy < len(grid_lat))], minlength=len(grid_lat))
    n_x = np.bincount(ix[(ix >= 0) & (ix < len(grid_lon))], minlength=len(grid_lon))
    possible = np.outer(n_y, n_x)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = s / c
        mean[(c < min_fraction * possible) | (c == 0)] = np.nan
    return mean.astype(np.float32)


def wind_direction_mean(speed: np.ndarray, direction_deg: np.ndarray, *grid_args, **kw):
    """Vector-average wind direction ("from" convention), weighted by speed."""
    rad = np.deg2rad(direction_deg)
    u = block_mean(-speed * np.sin(rad), *grid_args, **kw)
    v = block_mean(-speed * np.cos(rad), *grid_args, **kw)
    return ((np.rad2deg(np.arctan2(-u, -v)) + 360) % 360).astype(np.float32)


# --------------------------------------------------------------------------------------
# NEX-GDDP-CMIP6
# --------------------------------------------------------------------------------------
_KEY_RE = re.compile(r"_(\d{4})(?:_v(\d+\.\d+))?\.nc$")


def pick_latest_versions(keys: list[str]) -> dict[int, str | None]:
    """Map year -> highest version suffix ('2.0', '1.1', ... or None = unsuffixed v1.0)."""
    best: dict[int, tuple[float, str | None]] = {}
    for key in keys:
        m = _KEY_RE.search(key)
        if not m:
            continue
        year, ver = int(m.group(1)), m.group(2)
        rank = float(ver) if ver else 1.0
        if year not in best or rank > best[year][0]:
            best[year] = (rank, ver)
    return {y: v for y, (_, v) in best.items()}


@functools.lru_cache(maxsize=None)
def s3_list_keys(https_base: str, prefix: str) -> tuple[str, ...]:
    """List object keys under ``prefix`` with anonymous S3 ListObjectsV2 over HTTPS."""
    bucket_url = https_base.split("/NEX-GDDP-CMIP6")[0] + "/"
    keys, token = [], None
    while True:
        q = {"list-type": "2", "prefix": prefix}
        if token:
            q["continuation-token"] = token
        r = _session().get(bucket_url + "?" + urllib.parse.urlencode(q), timeout=120)
        r.raise_for_status()
        keys += re.findall(r"<Key>([^<]+)</Key>", r.text)
        m = re.search(r"<NextContinuationToken>([^<]+)<", r.text)
        if not m:
            return tuple(keys)
        token = m.group(1)


def nex_filename(var, model, scenario, member, grid, year, version) -> str:
    suffix = f"_v{version}" if version else ""
    return f"{var}_day_{model}_{scenario}_{member}_{grid}_{year}{suffix}.nc"


def nex_ncss_url(base: str, model: str, scenario: str, member: str, var: str, fname: str,
                 region: dict, year: int) -> str:
    """THREDDS NetCDF Subset Service URL. Time bounds are required: without them the
    server silently returns a single day. The bbox is padded by half a cell."""
    pad = GRID_RES / 2
    q = {
        "var": var,
        "north": region["lat"][1] + pad, "south": region["lat"][0] - pad,
        "west": region["lon"][0] - pad, "east": region["lon"][1] + pad,
        "time_start": f"{year}-01-01T00:00:00Z", "time_end": f"{year}-12-31T23:59:59Z",
        "accept": "netcdf4",
    }
    return f"{base}/{model}/{scenario}/{member}/{var}/{fname}?" + urllib.parse.urlencode(q)


def expected_days(times) -> set[int]:
    cal = getattr(times[0], "calendar", "standard") if len(times) else "standard"
    if cal in ("360_day",):
        return {360}
    if cal in ("noleap", "365_day"):
        return {365}
    return {365, 366}


def validate_daily(da: xr.DataArray, year: int) -> None:
    """Raise if the subset isn't one full year of daily data with real values."""
    times = da["time"].values
    n = len(times)
    if n not in expected_days(times):
        raise ValueError(f"{da.name} {year}: {n} time steps (expected {sorted(expected_days(times))})")
    years = {t.year for t in times}  # opened with use_cftime=True, so these are cftime dates
    if years != {year}:
        raise ValueError(f"{da.name}: time steps outside {year}: {sorted(years)}")
    all_nan_days = int(da.isnull().all(dim=("lat", "lon")).sum())
    if all_nan_days:
        raise ValueError(f"{da.name} {year}: {all_nan_days} days are entirely NaN")


def fetch_nex_year(config: dict, model: dict, scenario: str, var: str, year: int,
                   version: str | None, budget: Budget) -> Path:
    """Download one region-cropped variable-year; skip if already present and verified."""
    c = config["climate"]
    fname = nex_filename(var, model["name"], scenario, model["member"], model["grid"], year, version)
    dest = config["paths"]["raw"] / "nex_gddp" / model["name"] / scenario / var / fname
    if is_verified(dest):
        return dest

    with tempfile.TemporaryDirectory(dir=config["paths"]["raw"].parent) as tmp:
        tmp_file = Path(tmp) / fname
        url = nex_ncss_url(c["ncss_base"], model["name"], scenario, model["member"], var, fname,
                           config["region"], year)
        method = "ncss"
        try:
            transferred = http_get(url, tmp_file, budget)
        except BudgetExceeded:
            raise
        except Exception as err:  # fall back to the whole global file on S3
            if not c.get("s3_fallback", True):
                raise RuntimeError(f"NCSS failed for {fname}; the whole-globe fallback is off") from err
            log.warning("NCSS failed for %s (%s); falling back to S3", fname, err)
            url = f"{c['s3_https']}/{model['name']}/{scenario}/{model['member']}/{var}/{fname}"
            budget.check(3e8)
            transferred, method = http_get(url, tmp_file, budget), "s3_full_file"

        with NETCDF_LOCK:
            with xr.open_dataset(tmp_file, decode_times=CFTIME) as ds:
                sub = crop_to_grid(ds[[var]], config["region"]).load()
            validate_daily(sub[var], year)
            dest.parent.mkdir(parents=True, exist_ok=True)
            enc = {var: {"zlib": True, "complevel": 4, "dtype": "float32"}}
            sub.attrs.update(source_url=url, access_method=method, nex_version=version or "1.0")
            sub.to_netcdf(dest, encoding=enc)
            sub.close()

    write_sidecar(dest, dataset="nex_gddp_cmip6", model=model["name"], member=model["member"],
                  scenario=scenario, variable=var, year=year, version=version or "1.0",
                  source_url=url, access_method=method, transferred_bytes=transferred)
    return dest


def nex_tasks(config: dict, models=None, scenarios=None, years=None, variables=None):
    """Yield (model, scenario, var, year, version) for everything still to fetch."""
    c = config["climate"]
    for model in c["models"]:
        if models and model["name"] not in models:
            continue
        for scenario in scenarios or c["scenarios"]:
            span = c["years"]["historical" if scenario == "historical" else "future"]
            want = range(span[0], span[1] + 1)
            for var in variables or c["variables"]:
                prefix = f"NEX-GDDP-CMIP6/{model['name']}/{scenario}/{model['member']}/{var}/"
                versions = pick_latest_versions(s3_list_keys(c["s3_https"], prefix))
                for year in want:
                    if years and year not in years:
                        continue
                    if year not in versions:
                        raise FileNotFoundError(f"No NEX-GDDP file for {prefix}{year}")
                    yield model, scenario, var, year, versions[year]


# --------------------------------------------------------------------------------------
# gridMET
# --------------------------------------------------------------------------------------
def gridmet_paths(config: dict, var: str, year: int) -> Path:
    return config["paths"]["raw"] / "gridmet" / f"gridmet_{var}_{year}_0p25.nc"


def _gridmet_dataarray(path: Path) -> xr.DataArray:
    ds = xr.open_dataset(path)
    name = [v for v in ds.data_vars if v != "crs"][0]
    return ds[name]


def fetch_gridmet_year(configs: list[dict], year: int, budget: Budget) -> list[Path]:
    """Download each national gridMET file for ``year`` once, crop + average it to every
    region's 0.25 deg grid, then delete the national file."""
    ref = configs[0]["reference"]
    variables = list(ref["variables"])
    todo = [v for v in variables if not all(is_verified(gridmet_paths(c, v, year)) for c in configs)]
    if not todo:
        return []
    if "th" in todo and "vs" not in todo:
        todo.insert(0, "vs")  # wind direction is averaged as a vector, weighted by speed
    order = sorted(todo, key=lambda v: v == "th")  # th last, after vs
    written = []
    tmp_root = configs[0]["paths"]["raw"].parent
    with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
        local = {}
        for var in order:
            url = ref["url_template"].format(var=var, year=year)
            local[var] = Path(tmp) / f"{var}_{year}.nc"
            transferred = http_get(url, local[var], budget)
            da = _gridmet_dataarray(local[var])
            speed = _gridmet_dataarray(local["vs"]) if var == "th" else None
            for config in configs:
                dest = gridmet_paths(config, var, year)
                if is_verified(dest):
                    continue
                g_lat, g_lon = region_grid(config["region"])
                # Crop the national grid to the region (plus half a cell) before loading it,
                # so only the region's values are ever read into memory.
                h = GRID_RES / 2
                iy = np.flatnonzero((da["lat"].values >= g_lat[0] - h) & (da["lat"].values < g_lat[-1] + h))
                ix = np.flatnonzero((da["lon"].values >= g_lon[0] - h) & (da["lon"].values < g_lon[-1] + h))
                sub = da.isel(lat=iy, lon=ix)
                lat, lon = sub["lat"].values, sub["lon"].values
                if var == "th":
                    spd = speed.isel(lat=iy, lon=ix).values
                    out = wind_direction_mean(spd, sub.values, lat, lon, g_lat, g_lon)
                    units = "degrees_from_north (vector mean, speed-weighted)"
                else:
                    out = block_mean(sub.values, lat, lon, g_lat, g_lon)
                    units = da.attrs.get("units", "")
                time_name = "day" if "day" in da.dims else "time"
                res = xr.Dataset(
                    {var: (("time", "lat", "lon"), out, {"units": units,
                                                         "long_name": da.attrs.get("description", da.name)})},
                    coords={"time": da[time_name].values, "lat": g_lat, "lon": g_lon},
                    attrs={"source_url": url, "regridding": "mean of ~4 km cells whose centre is in "
                                                            "each 0.25 deg cell; NaN if < 50% have data"},
                )
                dest.parent.mkdir(parents=True, exist_ok=True)
                res.to_netcdf(dest, encoding={var: {"zlib": True, "complevel": 4}})
                write_sidecar(dest, dataset="gridmet", variable=var, year=year, source_url=url,
                              national_file_bytes=transferred, units=units)
                written.append(dest)
            da.close()
            if var != "vs" or "th" not in order:
                local[var].unlink(missing_ok=True)  # never keep national files
    return written


# --------------------------------------------------------------------------------------
# FPA-FOD fire records
# --------------------------------------------------------------------------------------
FPA_COLUMNS = [
    "FOD_ID", "FIRE_NAME", "FIRE_YEAR", "DISCOVERY_DATE", "DISCOVERY_DOY", "DISCOVERY_TIME",
    "CONT_DATE", "CONT_TIME", "NWCG_CAUSE_CLASSIFICATION", "NWCG_GENERAL_CAUSE",
    "FIRE_SIZE", "FIRE_SIZE_CLASS", "LATITUDE", "LONGITUDE", "STATE", "OWNER_DESCR", "MTBS_ID",
]


def julian_to_datetime(jd) -> pd.Series:
    """FPA-FOD stores dates as Julian day numbers (e.g. 2453403.5); convert to dates."""
    return pd.to_datetime(pd.Series(jd, dtype="float64") - JULIAN_UNIX_EPOCH, unit="D").dt.floor("D")


def subset_fires(df: pd.DataFrame, region: dict) -> pd.DataFrame:
    lat, lon = region["lat"], region["lon"]
    keep = df["LATITUDE"].between(*lat) & df["LONGITUDE"].between(*lon)
    if region.get("states"):
        keep &= df["STATE"].isin(region["states"])
    out = df[keep].copy()
    out["DISCOVERY_DATE"] = julian_to_datetime(out["DISCOVERY_DATE"]).values
    out["CONT_DATE"] = julian_to_datetime(out["CONT_DATE"]).values
    return out.reset_index(drop=True)


def fetch_fpa(configs: list[dict], budget: Budget) -> list[Path]:
    import sqlite3

    labels = configs[0]["labels"]
    dests = [c["paths"]["raw"] / "fpa_fod" / f"fpa_fod_ed{labels['edition']}_{c['region']['name']}.parquet"
             for c in configs]
    if all(is_verified(d) for d in dests):
        return []
    with tempfile.TemporaryDirectory(dir=configs[0]["paths"]["raw"].parent) as tmp:
        zpath = Path(tmp) / "fpa.zip"
        transferred = http_get(labels["url"], zpath, budget, timeout=900)
        with zipfile.ZipFile(zpath) as z:
            member = next(n for n in z.namelist() if n.endswith(".sqlite"))
            z.extract(member, tmp)
        zpath.unlink()
        con = sqlite3.connect(f"file:{Path(tmp) / member}?mode=ro", uri=True)
        df = pd.read_sql(f"SELECT {', '.join(FPA_COLUMNS)} FROM Fires", con)
        con.close()
    for config, dest in zip(configs, dests):
        sub = subset_fires(df, config["region"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        sub.to_parquet(dest, index=False)
        write_sidecar(dest, dataset="fpa_fod", edition=labels["edition"], doi=labels["doi"],
                      source_url=labels["url"], rows=len(sub), national_file_bytes=transferred)
    return dests


# --------------------------------------------------------------------------------------
# National Preparedness Level (validation data for the Milestone 5 strain index)
# --------------------------------------------------------------------------------------
def parse_npl_xlsx(path: Path) -> pd.DataFrame:
    """Daily national PL from NIFC's workbook: one sheet per month, rows = day of month,
    columns = year. Only the contiguous day-1..N block is read; a 'days at each level'
    summary block sits below it and must be ignored."""
    rows = []
    book = pd.ExcelFile(path)
    for month, sheet in enumerate(book.sheet_names, start=1):
        d = pd.read_excel(book, sheet, header=None)
        years = d.iloc[1, 1:]
        expect = 1
        for r in range(2, len(d)):
            if d.iloc[r, 0] != expect:
                break
            expect += 1
            for col, year in years.items():
                if pd.isna(year):
                    continue
                try:
                    date = pd.Timestamp(int(year), month, int(d.iloc[r, 0]))
                except ValueError:
                    continue
                rows.append((date, d.iloc[r, col]))
    out = pd.DataFrame(rows, columns=["date", "pl"]).sort_values("date").reset_index(drop=True)
    out["pl"] = pd.to_numeric(out["pl"], errors="coerce")
    return out


_PL_CHANGE = re.compile(
    r"(Elevated|Decreased) from PL ?(\d) to PL ?(\d) on ([A-Z][a-z]+) (\d{1,2})")


def parse_pl_changes(text: str, year: int) -> pd.DataFrame:
    """Rebuild a daily PL series from an NICC annual report's list of PL changes."""
    text = re.sub(r"\s+", " ", text)
    changes = [(pd.Timestamp(f"{m.group(4)} {m.group(5)} {year}"), int(m.group(2)), int(m.group(3)))
               for m in _PL_CHANGE.finditer(text)]
    if not changes:
        raise ValueError(f"No PL changes found for {year}")
    changes.sort()
    days = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
    level = pd.Series(changes[0][1], index=days, dtype="int64")
    for date, _, new in changes:
        level[level.index >= date] = new
    return level.rename("pl").rename_axis("date").reset_index()


def pdf_text(path: Path) -> str:
    import pypdf

    return " ".join((p.extract_text() or "") for p in pypdf.PdfReader(path).pages)


def fetch_npl(configs: list[dict], budget: Budget) -> list[Path]:
    v = configs[0]["strain_index"]["validation"]
    dests = [c["paths"]["raw"] / "npl" / "national_preparedness_level_daily.csv" for c in configs]
    if all(is_verified(d) for d in dests):
        return []
    with tempfile.TemporaryDirectory(dir=configs[0]["paths"]["raw"].parent) as tmp:
        xlsx = Path(tmp) / "pl.xlsx"
        http_get(v["national_pl_daily"], xlsx, budget)
        sheet = parse_npl_xlsx(xlsx)
        reports = {}
        for year, url in v["national_pl_change_dates"].items():
            pdf = Path(tmp) / f"report_{year}.pdf"
            http_get(url, pdf, budget)
            reports[int(year)] = parse_pl_changes(pdf_text(pdf), int(year))
    report_years = set(reports)
    sheet = sheet[~sheet["date"].dt.year.isin(report_years)].dropna().assign(source="nifc_xlsx")
    combined = pd.concat([sheet] + [r.assign(source="nicc_annual_report") for r in reports.values()])
    combined = combined.sort_values("date").reset_index(drop=True)
    for dest in dests:
        dest.parent.mkdir(parents=True, exist_ok=True)
        combined.to_csv(dest, index=False)
        write_sidecar(dest, dataset="national_preparedness_level", sources=[v["national_pl_daily"],
                      *v["national_pl_change_dates"].values()], rows=len(combined))
    return dests


# --------------------------------------------------------------------------------------
# Boundaries (state mask, ecoregions, GACCs)
# --------------------------------------------------------------------------------------
def fetch_boundaries(configs: list[dict], budget: Budget) -> list[Path]:
    import geopandas as gpd
    from shapely.geometry import box

    written = []
    layers = configs[0]["boundaries"]
    for name, url in layers.items():
        dests = [c["paths"]["raw"] / "boundaries" / f"{name}.gpkg" for c in configs]
        if all(is_verified(d) for d in dests):
            continue
        with tempfile.TemporaryDirectory(dir=configs[0]["paths"]["raw"].parent) as tmp:
            src = Path(tmp) / ("layer.zip" if url.split("?")[0].endswith(".zip") else "layer.geojson")
            transferred = http_get(url, src, budget)
            gdf = gpd.read_file(src).to_crs(4326)
        for config, dest in zip(configs, dests):
            r = config["region"]
            clipped = gpd.clip(gdf, box(r["lon"][0], r["lat"][0], r["lon"][1], r["lat"][1]))
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.unlink(missing_ok=True)
            clipped.to_file(dest, driver="GPKG")
            write_sidecar(dest, dataset=f"boundaries_{name}", source_url=url,
                          features=len(clipped), national_file_bytes=transferred)
            written.append(dest)
    return written


# --------------------------------------------------------------------------------------
# LANDFIRE Fire Regime Groups (Milestone 2 subregions)
# --------------------------------------------------------------------------------------
def landfire_paths(config: dict) -> tuple[Path, Path]:
    folder = config["paths"]["raw"] / "landfire"
    return folder / "frg_lf2016_bps_0p01deg.tif", folder / "LF16_FRG.csv"


def fetch_landfire_frg(configs: list[dict], budget: Budget) -> list[Path]:
    """Sample the 30 m LANDFIRE map at ~1 km over each region's box (a 2-5 MB GeoTIFF) and
    fetch the code -> Fire Regime Group table. The server crops and resamples, so the national
    30 m raster is never downloaded."""
    written = []
    for config in configs:
        fr, r = config["fire_regime"], config["region"]
        tif, csv = landfire_paths(config)
        if not is_verified(csv):
            n = http_get(fr["lookup_csv"], csv, budget)
            write_sidecar(csv, dataset="landfire_frg_lookup", source_url=fr["lookup_csv"],
                          transferred_bytes=n)
            written.append(csv)
        if is_verified(tif):
            continue
        d = fr["sample_deg"]
        width = int(round((r["lon"][1] - r["lon"][0]) / d))
        height = int(round((r["lat"][1] - r["lat"][0]) / d))
        params = {
            "bbox": f"{r['lon'][0]},{r['lat'][0]},{r['lon'][1]},{r['lat'][1]}",
            "bboxSR": 4326, "imageSR": 4326, "size": f"{width},{height}", "format": "tiff",
            "pixelType": "S16", "interpolation": "RSP_NearestNeighbor", "f": "image",
        }
        url = fr["image_server"] + "?" + urllib.parse.urlencode(params)
        n = http_get(url, tif, budget)
        write_sidecar(tif, dataset="landfire_frg", source_url=url, transferred_bytes=n,
                      sample_deg=d, note="pixel values are LF2016 BpS codes; map with LF16_FRG.csv")
        written.append(tif)
    return written


# --------------------------------------------------------------------------------------
# Manifest and audit
# --------------------------------------------------------------------------------------
def build_manifest(config: dict) -> Path:
    """One row per saved file (from its sidecar): what, where from, size, checksum.

    Rows for files that aren't on this disk are kept: disks don't persist, so a rebuild from local
    files alone would drop most of the committed manifest."""
    raw = config["paths"]["raw"]
    rows = []
    for side in sorted(raw.rglob("*.json")):
        meta = json.loads(side.read_text())
        meta["path"] = str((side.parent / meta["file"]).relative_to(raw))
        rows.append(meta)
    out = REPO_ROOT / config["storage"]["manifest_dir"] / f"{config['region']['name']}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    new = pd.DataFrame(rows)
    if out.exists():
        old = pd.read_csv(out, low_memory=False)
        if len(new):
            new = pd.concat([old[~old["path"].isin(new["path"])], new], ignore_index=True).sort_values("path")
        else:
            new = old
    new.to_csv(out, index=False)
    return out


def summarize(values: np.ndarray, max_sample: int = 20_000_000, seed: int = 0) -> dict:
    """NaN %, min, median, max. The median uses a random sample when the array is huge."""
    flat = values.ravel()
    finite = flat[np.isfinite(flat)]
    out = {"nan_pct": round(100 * (1 - finite.size / max(flat.size, 1)), 2)}
    if finite.size == 0:
        return out | {"min": None, "median": None, "max": None, "median_sampled": False}
    sampled = finite.size > max_sample
    sample = np.random.default_rng(seed).choice(finite, max_sample, replace=False) if sampled else finite
    return out | {"min": float(finite.min()), "median": float(np.median(sample)),
                  "max": float(finite.max()), "median_sampled": sampled}


def audit_netcdf_group(paths: list[Path], var: str) -> dict:
    with xr.open_mfdataset(paths, combine="by_coords", decode_times=CFTIME) as ds:
        da = ds[var]
        values = da.values
        t = ds["time"].values
        return {"variable": var, "files": len(paths), "shape": tuple(int(n) for n in da.shape),
                "time_start": str(t[0])[:10], "time_end": str(t[-1])[:10],
                "units": da.attrs.get("units", "")} | summarize(values)


def audit_region(config: dict) -> pd.DataFrame:
    """Per-dataset audit table: shape, time range, NaN %, min / median / max, units."""
    raw = config["paths"]["raw"]
    rows = []
    nex = raw / "nex_gddp"
    for var_dir in sorted(p for p in nex.glob("*/*/*") if p.is_dir()):
        files = sorted(var_dir.glob("*.nc"))
        if files:
            model, scenario, var = var_dir.parts[-3:]
            rows.append({"dataset": f"nex_gddp/{model}/{scenario}"} | audit_netcdf_group(files, var))
    for var in config["reference"]["variables"]:
        files = sorted((raw / "gridmet").glob(f"gridmet_{var}_*_0p25.nc"))
        if files:
            rows.append({"dataset": "gridmet"} | audit_netcdf_group(files, var))
    for f in sorted((raw / "fpa_fod").glob("*.parquet")):
        df = pd.read_parquet(f)
        for col, units in [("FIRE_SIZE", "acres"), ("LATITUDE", "degrees_north")]:
            rows.append({"dataset": "fpa_fod", "variable": col, "files": 1, "shape": (len(df),),
                         "time_start": str(df["DISCOVERY_DATE"].min())[:10],
                         "time_end": str(df["DISCOVERY_DATE"].max())[:10], "units": units}
                        | summarize(df[col].to_numpy(dtype=float)))
    for f in sorted((raw / "npl").glob("*.csv")):
        df = pd.read_csv(f, parse_dates=["date"])
        rows.append({"dataset": "npl", "variable": "pl", "files": 1, "shape": (len(df),),
                     "time_start": str(df["date"].min())[:10], "time_end": str(df["date"].max())[:10],
                     "units": "level 1-5"} | summarize(df["pl"].to_numpy(dtype=float)))
    return pd.DataFrame(rows)
