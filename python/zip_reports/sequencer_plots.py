"""Comparison figures for a checked set of Cutblock Sequencer packs.

Figure types follow ``plot_arf.py``. A series that is empty on every pack
is skipped. Harvest Sequence GPKG figures are drawn only when a local
GeoPackage was found.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
import numpy as np

import trout_popdyn_v4_analyze as v4
from zip_reports.figures import Made
from zip_reports.prompts import allow

_LINESTYLES = ("-", "--", "-.", ":")


def draw(packs: list[dict], colors: dict[str, str], fig_dir: Path, options: dict, log) -> list[Made]:
    """Write the checked figures into ``fig_dir``. Return filenames and captions."""
    v4.setup_style()
    fig_dir.mkdir(parents=True, exist_ok=True)
    labels = [p["id"] for p in packs]
    styles = {lab: _LINESTYLES[i % len(_LINESTYLES)] for i, lab in enumerate(labels)}
    by_id = {p["id"]: p for p in packs}
    made: list[Made] = []

    def save(fig, name: str, caption: str) -> None:
        path = fig_dir / name
        fig.savefig(path)
        plt.close(fig)
        made.append(Made(name, caption))

    specs = [
        ("habitat", "Caribou habitat (combined)", "INTERIOR weighted average", "fig01_caribou_habitat.png", False),
        ("caribou_k", "Caribou carrying capacity", "INTERIOR total sum (animals)", "fig02_caribou_k.png", False),
        ("crd", "Caribou range disturbance", "INTERIOR weighted average", "fig03_crd.png", True),
        ("sc_caribou", "Remaining stand cost — caribou", "INTERIOR weighted average", "fig04_stand_cost_caribou.png", False),
        ("moose_habitat", "Moose habitat", "INTERIOR weighted average", "fig05_moose_habitat.png", False),
    ]
    for key, title, ylab, fname, percent in specs:
        if allow(options, key, "landscape"):
            _lineplot(by_id, labels, colors, styles, key, title, ylab, percent, save, fname, log)
    if allow(options, "linear", "landscape"):
        linear_key = "linear" if _any_values(by_id, labels, "linear") else "denlinear_log1p"
        if linear_key == "linear":
            title, ylab = "Linear footprint density", "km/km²"
        else:
            title, ylab = "Linear features (RSF denLinearFeatures, log1p)", "INTERIOR weighted average"
        _lineplot(by_id, labels, colors, styles, linear_key, title, ylab, False, save, "fig15_linear_features.png", log)

    if allow(options, "seasons", "seasons"):
        _seasons(by_id, labels, colors, save, log)

    if allow(options, "harvest", "harvest"):
        _harvest(by_id, labels, colors, styles, save, log)
    if allow(options, "chosen", "harvest"):
        _chosen(by_id, labels, colors, styles, save, log)

    if allow(options, "gpkg_caribou", "gpkg"):
        _gpkg_lines(by_id, labels, colors, styles, "mean_cost_caribou", "Mean caribou stand cost of harvested stands", "Mean cost_caribou", "fig07_gpkg_harvest_cost.png", save, log)
    if allow(options, "gpkg_moose", "gpkg"):
        _gpkg_lines(by_id, labels, colors, styles, "mean_cost_moose", "Mean moose stand cost of harvested stands", "Mean cost_moose", "fig12_gpkg_moose_cost.png", save, log)
    if allow(options, "gpkg_cumulative", "gpkg"):
        _gpkg_cumulative(by_id, labels, colors, styles, save, log)
    if allow(options, "jaccard", "gpkg"):
        _jaccard(packs, save, log)
    if allow(options, "centroids", "gpkg"):
        _centroids(by_id, labels, colors, None, "fig10_gpkg_centroids.png", "Harvest sequence centroids by year", save, log)
    if allow(options, "centroids_2025", "gpkg"):
        _centroids(by_id, labels, colors, 2025, "fig11_gpkg_centroids_2025.png", "Year-1 harvest centroids", save, log)

    return made


def _any_values(by_id, labels, key) -> bool:
    for lab in labels:
        series = (by_id.get(lab) or {}).get(key) or {}
        if any(v is not None for v in series.values()):
            return True
    return False


def _years(by_id, labels, key) -> list[int]:
    found = set()
    for lab in labels:
        for text, val in ((by_id.get(lab) or {}).get(key) or {}).items():
            if val is not None:
                found.add(int(text))
    return sorted(found)


def _lineplot(by_id, labels, colors, styles, key, title, ylab, percent, save, fname, log) -> bool:
    years = _years(by_id, labels, key)
    if not years:
        log(f"Skipped {fname}: no {key.replace('_', ' ')} values.")
        return False
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    for lab in labels:
        series = (by_id.get(lab) or {}).get(key) or {}
        xs, ys = [], []
        for year in years:
            val = series.get(str(year))
            if val is None:
                continue
            xs.append(year)
            ys.append(val * (100.0 if percent else 1.0))
        if not ys:
            continue
        ax.plot(xs, ys, color=colors[lab], linestyle=styles[lab], marker="o", linewidth=2.0, markersize=5, label=lab)
    ax.set_title(title)
    ax.set_xlabel("Year")
    ax.set_ylabel(ylab + (" (%)" if percent else ""))
    ax.legend(frameon=False, ncol=3, loc="best")
    fig.tight_layout()
    unit = f"{ylab} (%)" if percent else ylab
    save(fig, fname, f"{title}. {unit} by year.")
    return True


def _harvest(by_id, labels, colors, styles, save, log) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    drew = False
    target_drawn = False
    unit_name = ""
    for lab in labels:
        primary = ((by_id.get(lab) or {}).get("harvest") or {}).get("primary") or {}
        unit_name = unit_name or ((by_id.get(lab) or {}).get("harvest") or {}).get("primary_unit") or ""
        xs, ys, target = [], [], None
        for year in sorted(int(y) for y in primary):
            rec = primary[str(year)]
            xs.append(year)
            ys.append(rec["achieved"])
            target = rec["target"]
        if not ys:
            continue
        drew = True
        if target and not target_drawn:
            ax.axhline(target, color="#9A5B00", linewidth=1.0, linestyle=":", label=f"Target {target:.2f}")
            target_drawn = True
        ax.plot(xs, ys, color=colors[lab], linestyle=styles[lab], linewidth=1.8, label=lab)
    if not drew:
        plt.close(fig)
        log("Skipped harvest figure: no cutblock sequencer report rows.")
        return
    pretty = unit_name.replace("_", " ").title() if unit_name else "Primary unit"
    ax.set_title(f"{pretty} harvest achieved")
    ax.set_xlabel("Year")
    ax.set_ylabel("km² / year")
    ax.legend(frameon=False, ncol=2, loc="best")
    fig.tight_layout()
    save(fig, "fig06_harvest.png", f"{pretty} harvest achieved, in km² per year.")


def _chosen(by_id, labels, colors, styles, save, log) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    drew = False
    for lab in labels:
        series = ((by_id.get(lab) or {}).get("harvest") or {}).get("chosen_by_year") or {}
        xs = sorted(int(y) for y in series)
        if not xs:
            continue
        drew = True
        ax.plot(xs, [series[str(y)] for y in xs], color=colors[lab], linestyle=styles[lab], linewidth=1.8, label=lab)
    if not drew:
        plt.close(fig)
        log("Skipped chosen-stands figure: the harvest report has no Chosen column.")
        return
    ax.set_title("Stands chosen per year")
    ax.set_xlabel("Year")
    ax.set_ylabel("Count")
    ax.legend(frameon=False, ncol=3)
    fig.tight_layout()
    save(fig, "fig14_chosen_stands.png", "Number of stands chosen in each year.")


def _seasons(by_id, labels, colors, save, log) -> None:
    seasons = ["Spring", "Summer", "Fall", "Winter"]
    years = []
    for lab in labels:
        block = (by_id.get(lab) or {}).get("seasons") or {}
        for season in seasons:
            for text, val in (block.get(season) or {}).items():
                if val is not None:
                    years.append(int(text))
    if not years:
        log("Skipped seasonal habitat: those sheets are not in the selected zips.")
        return
    year = max(years)
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    x = list(range(len(seasons)))
    width = 0.8 / max(len(labels), 1)
    drew = False
    for i, lab in enumerate(labels):
        ys = [((by_id[lab].get("seasons") or {}).get(season) or {}).get(str(year)) for season in seasons]
        if all(v is None for v in ys):
            continue
        drew = True
        offs = [xi + (i - (len(labels) - 1) / 2) * width for xi in x]
        ax.bar(offs, [0 if v is None else v for v in ys], width=width * 0.9, color=colors[lab], label=lab)
    if not drew:
        plt.close(fig)
        log(f"Skipped seasonal habitat at {year}.")
        return
    ax.set_xticks(x)
    ax.set_xticklabels(seasons)
    ax.set_title(f"Caribou habitat by season, {year}")
    ax.set_ylabel("INTERIOR weighted average")
    ax.legend(frameon=False, ncol=3)
    fig.tight_layout()
    save(
        fig,
        f"fig09_seasons_{year}.png",
        f"Caribou habitat by season in {year}. Interior weighted average.",
    )


def _gpkg_rows(pack: dict) -> list[dict]:
    return ((pack.get("gpkg_harvest") or {}).get("by_year")) or []


def _gpkg_lines(by_id, labels, colors, styles, field, title, ylab, fname, save, log) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    drew = False
    for lab in labels:
        rows = _gpkg_rows(by_id.get(lab) or {})
        if not rows:
            continue
        drew = True
        ax.plot(
            [r["year"] for r in rows],
            [r[field] for r in rows],
            color=colors[lab],
            linestyle=styles[lab],
            linewidth=1.8,
            label=lab,
        )
    if not drew:
        plt.close(fig)
        log(f"Skipped {fname}: no Harvest Sequence GeoPackage next to the selected zips.")
        return
    ax.set_title(title)
    ax.set_xlabel("Harvest year")
    ax.set_ylabel(ylab)
    ax.legend(frameon=False, ncol=3)
    fig.tight_layout()
    save(fig, fname, f"{title}. {ylab} by harvest year, from the Harvest Sequence GeoPackage.")


def _gpkg_cumulative(by_id, labels, colors, styles, save, log) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    drew = False
    for lab in labels:
        rows = _gpkg_rows(by_id.get(lab) or {})
        if not rows:
            continue
        drew = True
        total = 0.0
        ys = []
        for row in rows:
            total += row["area_km2"]
            ys.append(total)
        ax.plot([r["year"] for r in rows], ys, color=colors[lab], linestyle=styles[lab], linewidth=1.8, label=lab)
    if not drew:
        plt.close(fig)
        log("Skipped cumulative harvest: no Harvest Sequence GeoPackage.")
        return
    ax.set_title("Cumulative harvested area (Harvest Sequence GeoPackage)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Cumulative km²")
    ax.legend(frameon=False, ncol=3)
    fig.tight_layout()
    save(
        fig,
        "fig08_gpkg_cumulative.png",
        "Cumulative harvested area, in km², from the Harvest Sequence GeoPackage.",
    )


def _jaccard(packs, save, log) -> None:
    from zip_reports.sequencer import pair_jaccard

    pairs = pair_jaccard(packs)
    rows = [(k, v) for k, v in pairs.items() if v.get("full") is not None]
    if not rows:
        log("Skipped stand-overlap figure: GeoPackage stand ids were not read.")
        return
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    labels = [k for k, _ in rows]
    x = np.arange(len(labels))
    width = 0.36
    ax.bar(x - width / 2, [v["full"] for _, v in rows], width, color="#1F4E79", label="Full schedule")
    ax.bar(x + width / 2, [0 if v["y2025"] is None else v["y2025"] for _, v in rows], width, color="#C45911", label="Year 2025 only")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Jaccard of harvested stand id")
    ax.set_title("Harvest sequence overlap")
    ax.legend(frameon=False)
    fig.tight_layout()
    save(
        fig,
        "fig13_jaccard.png",
        "Overlap of harvested stands between scenario pairs. Jaccard index for the full schedule and for 2025.",
    )


def _centroids(by_id, labels, colors, year_filter, fname, title, save, log) -> None:
    panels = []
    for lab in labels:
        path = (by_id.get(lab) or {}).get("gpkg_path") or ""
        data = _centroid_arrays(Path(path)) if path else None
        if data is None:
            continue
        east, north, years = data
        if year_filter is not None:
            mask = years == year_filter
            east, north, years = east[mask], north[mask], years[mask]
        if len(east) == 0:
            continue
        panels.append((lab, east, north, years))
    if not panels:
        log(f"Skipped {fname}: centroid read found no stands.")
        return
    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 4.4), sharex=True, sharey=True)
    if len(panels) == 1:
        axes = [axes]
    sc = None
    vmin = min(float(np.min(p[3])) for p in panels)
    vmax = max(float(np.max(p[3])) for p in panels)
    norm = Normalize(vmin=vmin, vmax=vmax)
    cmap = plt.get_cmap("viridis")
    for ax, (lab, east, north, years) in zip(axes, panels):
        if year_filter is None:
            sc = ax.scatter(east, north, c=years, cmap=cmap, norm=norm, s=2.5, linewidths=0, rasterized=True)
        else:
            ax.scatter(east, north, c=colors[lab], s=6, linewidths=0, rasterized=True)
        ax.set_title(lab)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("Easting (km)")
    axes[0].set_ylabel("Northing (km)")
    fig.suptitle(title, color="#1F4E79", fontsize=13)
    fig.tight_layout()
    if year_filter is None and sc is not None:
        fig.subplots_adjust(right=0.90)
        cax = fig.add_axes([0.92, 0.18, 0.015, 0.65])
        fig.colorbar(sc, cax=cax).set_label("Harvest year")
    save(fig, fname, f"{title}. Location of harvested stands, in kilometres.")


def _centroid_arrays(path: Path):
    if not path.is_file():
        return None
    con = sqlite3.connect(path)
    try:
        table = con.execute("SELECT table_name FROM gpkg_contents").fetchone()
        if not table:
            return None
        name = str(table[0])
        if not re_ok(name):
            return None
        try:
            rows = con.execute(
                f"""
                SELECT (r.minx + r.maxx) / 2.0, (r.miny + r.maxy) / 2.0, a.harvest_year
                FROM rtree_{name}_geom r
                JOIN {name} a ON a.fid = r.id
                """
            ).fetchall()
        except sqlite3.DatabaseError:
            return None
    finally:
        con.close()
    if not rows:
        return None
    arr = np.array(rows, dtype=float)
    return arr[:, 0] / 1000.0, arr[:, 1] / 1000.0, arr[:, 2]


def re_ok(name: str) -> bool:
    import re

    return re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) is not None
