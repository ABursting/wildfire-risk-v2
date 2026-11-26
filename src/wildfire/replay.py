"""Milestone 10: fire-season replay (rules: docs/analysis/m10_replay_rules.md).

Day-by-day maps of the hindcast's raw risk (gridMET weather, 1992-2014 fit, so 2015-2024 are
unseen years) with observed >= 100-acre fires appearing on their discovery day.
"""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd

from wildfire import strain as st


def load_hindcast(config: dict, version: str = "tfree"):
    ds = st.read_daily_risk(config["paths"]["processed"] / "milestone5b_v1" / f"hindcast_H_{version}.nc")
    out = (pd.DatetimeIndex(ds["time"].to_numpy()), ds["risk"].to_numpy(), ds["lat"].to_numpy(), ds["lon"].to_numpy())
    ds.close()
    return out


def load_fires(config: dict) -> pd.DataFrame:
    f = pd.read_parquet(config["paths"]["raw"] / "fpa_fod" / f"fpa_fod_ed7_{config['region']['name']}.parquet")
    f = f[f.FIRE_SIZE >= 100].copy()
    f["date"] = pd.to_datetime(f.DISCOVERY_DATE).dt.normalize()
    return f[["date", "LATITUDE", "LONGITUDE", "FIRE_SIZE", "FIRE_NAME"]]


def select_seasons(times, risk, fires: pd.DataFrame, season_months, years=(2015, 2024)) -> pd.DataFrame:
    """Per year: model expected starts and observed starts in the fire season; picks the
    showcase (most observed) and miss (largest rank difference) seasons."""
    rows = []
    for y in range(years[0], years[1] + 1):
        sel = (times.year == y) & times.month.isin(season_months)
        obs = int(((fires.date.dt.year == y) & fires.date.dt.month.isin(season_months)).sum())
        rows.append({"year": y, "model_expected_starts": float(np.nansum(risk[sel])), "observed_starts": obs})
    d = pd.DataFrame(rows)
    d["model_rank"] = d.model_expected_starts.rank(ascending=False)
    d["observed_rank"] = d.observed_starts.rank(ascending=False)
    d["rank_diff"] = (d.model_rank - d.observed_rank).abs()
    d["rel_diff"] = (np.log(d.model_expected_starts / d.model_expected_starts.mean())
                     - np.log(np.maximum(d.observed_starts, 1) / d.observed_starts.mean())).abs()
    show = int(d.loc[d.observed_starts.idxmax(), "year"])
    cand = d[d.year != show].sort_values(["rank_diff", "rel_diff"], ascending=False)
    miss = int(cand.iloc[0].year)
    d["role"] = np.where(d.year == show, "showcase", np.where(d.year == miss, "miss", ""))
    return d


def render(config: dict, times, risk, lat, lon, fires: pd.DataFrame, year: int, out: Path,
           title_note: str, fade_days: int = 5, fps: int = 8) -> Path:
    """Animated GIF of one fire season. Risk on a fixed log colour scale; fires as circles
    sized by final acres, fading over ``fade_days``."""
    import geopandas as gpd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm
    from PIL import Image

    months = config["region"]["fire_season_months"]
    sel = np.flatnonzero((times.year == year) & times.month.isin(months))
    finite = risk[np.isfinite(risk)]
    norm = LogNorm(vmin=float(np.percentile(finite, 5)), vmax=float(np.percentile(finite, 99.9)))
    states = gpd.read_file(config["paths"]["raw"] / "boundaries" / "states.gpkg")
    pad = 0.5
    ext = (lon.min() - pad, lon.max() + pad, lat.min() - pad, lat.max() + pad)
    states = states.cx[ext[0]:ext[1], ext[2]:ext[3]]
    yr_f = fires[(fires.date.dt.year == year)]
    ux, uy = np.unique(np.round(lon, 3)), np.unique(np.round(lat, 3))
    dx = 0.25
    ux_full = np.arange(ux.min(), ux.max() + dx / 2, dx)
    uy_full = np.arange(uy.min(), uy.max() + dx / 2, dx)
    ux_edges = np.r_[ux_full - dx / 2, ux_full[-1] + dx / 2]
    uy_edges = np.r_[uy_full - dx / 2, uy_full[-1] + dx / 2]
    gx = np.rint((lon - ux_full[0]) / dx).astype(int)
    gy = np.rint((lat - uy_full[0]) / dx).astype(int)
    grid = np.full((len(uy_full), len(ux_full)), np.nan)
    frames = []
    aspect = (ext[3] - ext[2]) / (ext[1] - ext[0])
    for i in sel:
        day = times[i]
        fig, ax = plt.subplots(figsize=(6.4, max(4.2, 6.4 * aspect * 1.05 + 0.9)), dpi=100)
        grid[gy, gx] = risk[i]
        sc = ax.pcolormesh(ux_edges, uy_edges, grid, cmap="YlOrRd", norm=norm, shading="flat")
        states.boundary.plot(ax=ax, color="0.35", linewidth=0.5)
        recent = yr_f[(yr_f.date <= day) & (yr_f.date > day - pd.Timedelta(days=fade_days))]
        for _, f in recent.iterrows():
            age = (day - f.date).days
            ax.scatter(f.LONGITUDE, f.LATITUDE, s=12 + 28 * np.log10(f.FIRE_SIZE / 100), facecolors="none",
                       edgecolors="#1f3a93", linewidths=1.4, alpha=1 - age / fade_days)
        ax.set_xlim(ext[0], ext[1])
        ax.set_ylim(ext[2], ext[3])
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.set_title(f"{config['region']['name'].title()}  {day:%d %b %Y}", fontsize=11)
        fig.colorbar(sc, ax=ax, shrink=0.7, label="daily raw risk (log scale)")
        fig.text(0.02, 0.005, title_note + "\nCircles: fires >= 100 acres, shown for 5 days from discovery (size = log of final acres)\n"
                 "Research model, raw scores; not an official forecast", fontsize=7, va="bottom")
        fig.subplots_adjust(bottom=0.16)
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE, colors=128))
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(1000 / fps), loop=0, optimize=True)
    return out


def replay_frames(times, risk, lat, lon, fires: pd.DataFrame, year: int, months, levels: int = 256) -> dict:
    """Browser replay data for one fire season (Milestone 9/10, decided 2026-11-24).

    Daily risk per cell is put on the same fixed log scale as the GIFs (5th to 99.9th percentile
    of the whole hindcast) and stored as one byte per cell-day: level = round((log10(r) - lo) /
    (hi - lo) * (levels - 1)), clipped; 255 marks missing. Fires are the observed >= 100-acre
    fires discovered in the season (day index from the season start, final acres)."""
    import base64
    sel = np.flatnonzero((times.year == year) & times.month.isin(months))
    finite = risk[np.isfinite(risk) & (risk > 0)]
    lo, hi = np.log10(np.percentile(finite, 5)), np.log10(np.percentile(finite, 99.9))
    r = risk[sel]
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.rint((np.log10(r) - lo) / (hi - lo) * (levels - 2))
    q = np.clip(q, 0, levels - 2)
    q[~np.isfinite(r) | (r <= 0)] = levels - 1
    days = times[sel]
    f = fires[fires.date.isin(days)].copy()
    day_index = {d: i for i, d in enumerate(days)}
    return {
        "year": int(year),
        "dates": [d.strftime("%Y-%m-%d") for d in days],
        "scale": {"log10_lo": round(float(lo), 4), "log10_hi": round(float(hi), 4), "levels": levels - 1,
                  "missing": levels - 1, "note": "level = (log10(daily raw risk) - log10_lo) / (log10_hi - log10_lo) * 254"},
        "cells": {"lat": [round(float(x), 3) for x in lat], "lon": [round(float(x), 3) for x in lon]},
        "risk_b64": base64.b64encode(q.astype("uint8").tobytes()).decode("ascii"),   # days x cells, row-major
        "fires": [{"day": day_index[d], "lat": round(float(a), 3), "lon": round(float(o), 3), "acres": round(float(s), 1)}
                  for d, a, o, s in zip(f.date, f.LATITUDE, f.LONGITUDE, f.FIRE_SIZE)],
    }
