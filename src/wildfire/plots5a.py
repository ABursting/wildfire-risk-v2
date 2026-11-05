"""Milestone 5a figures: change maps and the warming-level chart (static PNGs for the docs).

Colour rules (dataviz method): change maps are *diverging* around "no change" (ratio 1 or
0 %), blue = decrease, neutral gray = none, red = increase, on a symmetric (log for ratios)
scale; categorical colours for the two fire-model versions in fixed order.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402

BLUE, GRAY, RED = "#1c5cab", "#f0efec", "#e34948"
DIVERGING = LinearSegmentedColormap.from_list("blue_gray_red", [BLUE, GRAY, RED])
VERSION_COLOR = {"tfree": "#2a78d6", "tcons": "#eb6834"}     # categorical slots 1, 2
VERSION_LABEL = {"tfree": "temperature free (primary)", "tcons": "temperature constrained"}
INK, MUTED = "#2b2b29", "#6b6b66"


def _grid(cells: pd.DataFrame, values: np.ndarray):
    lat = np.sort(cells["lat"].unique())
    lon = np.sort(cells["lon"].unique())
    g = np.full((len(lat), len(lon)), np.nan)
    g[np.searchsorted(lat, cells["lat"]), np.searchsorted(lon, cells["lon"])] = values
    return lon, lat, g


def _style(ax):
    ax.set_aspect(1 / np.cos(np.deg2rad(35)))
    ax.tick_params(colors=MUTED, labelsize=7)
    for s in ax.spines.values():
        s.set_visible(False)


def change_maps(cell_med: pd.DataFrame, cells: pd.DataFrame, region_label: str, method: str, path) -> None:
    """Median-across-models fire-season risk ratio (late century) for both scenarios and both
    fire-model versions, plus the VPD change those runs see."""
    d = cell_med[(cell_med["method"] == method) & (cell_med["window"] == "late_century")]
    fig, axes = plt.subplots(2, 3, figsize=(11, 6.6), constrained_layout=True, facecolor="white")
    lim = 4.0
    norm = TwoSlopeNorm(vmin=np.log(1 / lim), vcenter=0.0, vmax=np.log(lim))
    for i, scen in enumerate(["ssp245", "ssp585"]):
        for j, ver in enumerate(["tfree", "tcons"]):
            ax = axes[i, j]
            x = d[(d["scenario"] == scen) & (d["version"] == ver)].set_index("cell")["risk_season_ratio"]
            lon, lat, g = _grid(cells, x.reindex(range(len(cells))).to_numpy())
            im = ax.pcolormesh(lon, lat, np.log(g), cmap=DIVERGING, norm=norm, shading="nearest")
            ax.set_title(f"{scen}, {VERSION_LABEL[ver]}", fontsize=9, color=INK)
            _style(ax)
        ax = axes[i, 2]
        x = d[(d["scenario"] == scen) & (d["version"] == "tfree")].set_index("cell")["vpd_season_change_pct"]
        lon, lat, g = _grid(cells, x.reindex(range(len(cells))).to_numpy())
        vmax = max(5.0, float(np.nanpercentile(np.abs(g), 99)))
        im2 = ax.pcolormesh(lon, lat, g, cmap=DIVERGING, norm=TwoSlopeNorm(vmin=-vmax, vcenter=0, vmax=vmax),
                            shading="nearest")
        ax.set_title(f"{scen}: fire-season VPD change", fontsize=9, color=INK)
        _style(ax)
    cb = fig.colorbar(im, ax=axes[:, :2], shrink=0.7, label="fire-season risk, 2071-2100 ÷ 1991-2020")
    ticks = [0.25, 0.5, 1, 2, 4]
    cb.set_ticks(np.log(ticks))
    cb.set_ticklabels([f"×{t:g}" for t in ticks])
    fig.colorbar(im2, ax=axes[:, 2], shrink=0.7, label="VPD change, %")
    fig.suptitle(f"{region_label}: change in large-fire-start risk, late century (median of 6 climate models, "
                 f"{method.upper()}). Starts only; fire size not projected.", fontsize=10, color=INK)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def gwl_chart(changes: pd.DataFrame, region_label: str, path) -> None:
    """Fire-season risk ratio by global warming level: one dot per climate model x scenario,
    a bar for the median, for each fire-model version (and bias method, if several)."""
    d = changes[changes["warming_level"].notna()].copy()
    methods = sorted(d["method"].unique(), key=lambda m: m != "qdm")
    levels = sorted(d["warming_level"].unique())
    fig, axes = plt.subplots(1, len(methods), figsize=(5.2 * len(methods), 3.8), squeeze=False,
                             constrained_layout=True, facecolor="white", sharey=True)
    for ax, method in zip(axes[0], methods):
        for k, ver in enumerate(["tfree", "tcons"]):
            for i, lv in enumerate(levels):
                v = d[(d["method"] == method) & (d["version"] == ver) & (d["warming_level"] == lv)]["risk_season_mean_ratio"]
                x = i + (k - 0.5) * 0.3
                ax.scatter(np.full(len(v), x), v, s=22, color=VERSION_COLOR[ver], edgecolor="white", linewidth=1,
                           zorder=3, label=VERSION_LABEL[ver] if i == 0 else None)
                if len(v):
                    ax.hlines(v.median(), x - 0.12, x + 0.12, color=INK, linewidth=2, zorder=4)
        ax.axhline(1, color=MUTED, linewidth=1, linestyle=":")
        ax.set_xticks(range(len(levels)))
        ax.set_xticklabels([f"+{lv:g} °C" for lv in levels])
        ax.set_title(f"bias adjustment: {method.upper()}", fontsize=9, color=INK)
        ax.grid(axis="y", color="#e4e3df", linewidth=0.6)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(colors=MUTED, labelsize=8)
    axes[0, 0].set_ylabel("fire-season risk ÷ own 1991-2020", color=INK)
    axes[0, 0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle(f"{region_label}: fire-season large-fire-start risk by global warming level\n"
                 "(dots: climate model × scenario; bar: median; starts only)", fontsize=10, color=INK)
    fig.savefig(path, dpi=150)
    plt.close(fig)
