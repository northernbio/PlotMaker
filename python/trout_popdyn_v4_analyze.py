#!/usr/bin/env python
"""Extract Trout Forest PopDyn v4 tables, write CSVs, and draw time-series figures."""
from __future__ import annotations

import csv
import json
import os
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
ZIP_DIR = ROOT / "Scenario Spreadsheets" / "Trout Forest"
OUT = ROOT / "outputs" / "trout_forest_popdyn_v4"
FIG = OUT / "figures"
CSV_DIR = OUT / "csv"
EXTRACT = Path(os.environ.get("TEMP", str(ROOT / "tmp"))) / "trout_popdyn_v4"

PACKS = [
    ("Trout-R0-C-70-2040-v4", "R0-C-70", "Rank 0, caribou-only, mill-conifer 70%, DCHS on"),
    ("Trout-R1-C-70-2040-v4", "R1-C-70", "Rank 1, caribou-only, mill-conifer 70%, DCHS on"),
    ("Trout-R0-S-70-2040-v4", "R0-S-70", "Rank 0, split weights, mill-conifer 70%, DCHS on"),
    ("Trout-R0-M-70-2040-v4", "R0-M-70", "Rank 0, moose-only, mill-conifer 70%, DCHS on"),
    ("Trout-R0-UnRestricted-70-2040-v4", "R0-Unrestricted", "Rank 0, unrestricted composition, DCHS on"),
    ("Trout-R0-NoDCHS-C-70-2040-v4", "R0-NoDCHS", "Rank 0, caribou-only, mill-conifer 70%, DCHS off"),
]
ORDER = [p[1] for p in PACKS]
COLOR = {
    "R0-C-70": "#1F4E79",
    "R1-C-70": "#C45911",
    "R0-S-70": "#1B7A6E",
    "R0-M-70": "#7B4B2A",
    "R0-Unrestricted": "#2E7D32",
    "R0-NoDCHS": "#6B6B6B",
}
LS = {
    "R0-C-70": "-",
    "R1-C-70": "--",
    "R0-S-70": "-.",
    "R0-M-70": ":",
    "R0-Unrestricted": "-",
    "R0-NoDCHS": "--",
}
SHEET_MAP = {
    "Caribou Habitat": "caribou_habitat",
    "Caribou Habitat Spring": "caribou_habitat_spring",
    "Caribou Habitat Summer": "caribou_habitat_summer",
    "Caribou Habitat Fall": "caribou_habitat_fall",
    "Caribou Habitat Winter": "caribou_habitat_winter",
    "Moose Habitat": "moose_habitat",
    "Caribou Range Disturbance": "crd",
    "Caribou Range Distu...ropogenic": "crd_anthropogenic",
    "Caribou Range Distu...e Natural": "crd_natural",
    "Caribou Range Distu...esent Day": "crd_present_day",
    "Caribou Population": "caribou_pop_density",
    "Moose Population": "moose_pop_density",
    "Wolf Population": "wolf_pop_density",
    "Caribou Population ... Capacity": "caribou_k_density",
    "Moose Population Ca... Capacity": "moose_k_density",
    "Caribou RSF Conifer Forest": "rsf_conifer",
    "Caribou RSF Nat Dist": "rsf_natdist",
    "Caribou RSF Harv Dist": "rsf_harvdist",
    "Caribou RSF Den Lin...res Log1p": "rsf_linear_log1p",
    "Moose Model Young Forest": "moose_young_forest",
    "Moose Model Avg Summer Temp": "moose_summer_temp",
    "Moose Model Avg Winter Temp": "moose_winter_temp",
    "Forest Model Wildfi...ikelihood": "wildfire_likelihood",
    "Forest Model Recent... Smoothed": "recently_harvested",
    "Forest Model Distance To Road": "distance_to_road",
}


def setup_style() -> None:
    cal = Path(r"C:\Windows\Fonts\calibri.ttf")
    if cal.exists():
        font_manager.fontManager.addfont(str(cal))
        plt.rcParams["font.family"] = "Calibri"
    plt.rcParams.update(
        {
            "axes.titlesize": 12,
            "axes.labelsize": 10,
            "legend.fontsize": 8,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.grid": True,
            "grid.color": "#E6E6E6",
            "grid.linewidth": 0.6,
            "axes.edgecolor": "#888888",
            "axes.titlecolor": "#1F4E79",
            "axes.labelcolor": "#333333",
            "savefig.dpi": 160,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
        }
    )


def ensure_extract(packs=None, extract_dir=None, zip_dir=None, zip_paths=None) -> None:
    """Unzip scenario packs. Defaults are the module PACKS, EXTRACT, and ZIP_DIR.

    ``zip_paths`` maps a pack stem to a zip path. Otherwise the file is
    ``zip_dir / "Scenarios - {stem}.zip"``.
    """
    if packs is None:
        packs = PACKS
    if extract_dir is None:
        extract_dir = EXTRACT
    if zip_dir is None:
        zip_dir = ZIP_DIR
    zip_paths = zip_paths or {}
    extract_dir = Path(extract_dir)
    zip_dir = Path(zip_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    for zip_stem, _, _ in packs:
        dest = extract_dir / zip_stem
        ind = dest / "indicator_stats.xlsx"
        zpath = Path(zip_paths.get(zip_stem, zip_dir / f"Scenarios - {zip_stem}.zip"))
        pop_ready = (dest / "popdyn").is_dir() and any((dest / "popdyn").rglob("caribou_*.xlsx"))
        if ind.exists() and pop_ready and zpath.exists() and ind.stat().st_mtime >= zpath.stat().st_mtime:
            continue
        if not zpath.exists():
            raise FileNotFoundError(zpath)
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as zf:
            zf.extractall(dest)
        inner = dest / "popdyn_summary.zip"
        if not inner.exists():
            found = list(dest.rglob("popdyn_summary.zip"))
            inner = found[0] if found else inner
        if inner.exists():
            pout = dest / "popdyn"
            pout.mkdir(exist_ok=True)
            with zipfile.ZipFile(inner) as zf:
                zf.extractall(pout)


def parse_year(val) -> int | None:
    if val is None:
        return None
    if isinstance(val, int):
        return val if val < 3000 else None
    s = str(val).strip()
    if len(s) >= 4 and s[:4].isdigit():
        y = int(s[:4])
        if 1900 <= y <= 2100:
            return y
    try:
        n = float(s)
    except ValueError:
        return None
    if 0 <= n <= 100:
        return int(n)
    return None


def find_xlsx(folder: Path, prefix: str) -> Path:
    hits = list(folder.rglob(f"{prefix}_*.xlsx"))
    if not hits:
        raise FileNotFoundError(f"{prefix} xlsx under {folder}")
    return hits[0]


def is_species_group(group) -> bool:
    if group is None:
        return True
    return str(group).strip().upper() in {"", "NA", "N/A", "NONE", "NAN"}


def read_pop_sheet(path: Path, sheet: str) -> list[dict]:
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb[sheet]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        return []
    header = rows[0]
    year_idx = [(i, parse_year(c)) for i, c in enumerate(header)]
    year_idx = [(i, y) for i, y in year_idx if y is not None]
    out = []
    for r in rows[1:]:
        if not r or r[0] is None:
            continue
        rec = {
            "species": r[0],
            "group": r[1] if sheet != "Habitat" else None,
            "item": r[2] if sheet != "Habitat" else r[1],
        }
        for i, y in year_idx:
            if i < len(r):
                rec[y] = r[i]
        out.append(rec)
    return out


def long_from_wide(rows: list[dict], pack: str, label: str, table: str) -> list[dict]:
    out = []
    for rec in rows:
        years = sorted(k for k in rec if isinstance(k, int))
        for y in years:
            v = rec[y]
            if v is None:
                continue
            try:
                fv = float(v)
            except (TypeError, ValueError):
                continue
            if not np.isfinite(fv):
                continue
            out.append(
                {
                    "pack": pack,
                    "label": label,
                    "table": table,
                    "species": rec.get("species"),
                    "group": rec.get("group"),
                    "item": rec.get("item"),
                    "year": y,
                    "calendar": 2025 + y,
                    "value": fv,
                }
            )
    return out


def read_indicators(path: Path, pack: str, label: str) -> list[dict]:
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = []
    for sh in wb.sheetnames:
        rows = list(wb[sh].iter_rows(values_only=True))
        if not rows:
            continue
        header = rows[0]
        years = [parse_year(c) for c in header]
        series = SHEET_MAP.get(sh, sh)
        for r in rows[1:]:
            if not r or r[0] != "INTERIOR":
                continue
            stat = str(r[1] or "").strip()
            if stat not in {"Weighted Average", "Total Sum", "Maximum Value", "Minimum Value"}:
                continue
            for y, v in zip(years[2:], r[2:]):
                if y is None or v is None:
                    continue
                try:
                    fv = float(v)
                except (TypeError, ValueError):
                    continue
                if not np.isfinite(fv):
                    continue
                out.append(
                    {
                        "pack": pack,
                        "label": label,
                        "sheet": sh,
                        "series": series,
                        "statistic": stat,
                        "year": y,
                        "value": fv,
                    }
                )
    wb.close()
    return out


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = fieldnames or list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def series_lookup(rows: list[dict], **filt) -> list[dict]:
    out = []
    for r in rows:
        if all(r.get(k) == v for k, v in filt.items()):
            out.append(r)
    return sorted(out, key=lambda x: (x.get("label"), x.get("year"), x.get("calendar", 0)))


def value_at(rows: list[dict], year: int, **filt) -> float | None:
    hits = [r for r in series_lookup(rows, **filt) if r["year"] == year]
    return hits[0]["value"] if hits else None


def geomean_lambda(n0: float, nlast: float, n_steps: int) -> float | None:
    if n0 is None or nlast is None or n0 <= 0 or nlast <= 0 or n_steps <= 0:
        return None
    return float(nlast / n0) ** (1.0 / n_steps)


def savefig(name: str) -> Path:
    FIG.mkdir(parents=True, exist_ok=True)
    p = FIG / name
    plt.savefig(p)
    plt.close()
    return p


def plot_lines(rows: list[dict], title: str, ylab: str, fname: str, *, calendar=True, hline=None) -> Path:
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    for lab in ORDER:
        pts = [r for r in rows if r["label"] == lab]
        if not pts:
            continue
        xs = [r["calendar"] if calendar else r["year"] for r in pts]
        ys = [r["value"] for r in pts]
        ax.plot(xs, ys, color=COLOR[lab], ls=LS[lab], lw=1.8, label=lab)
    if hline is not None:
        ax.axhline(hline, color="#888888", lw=0.8, ls=":")
    ax.set_title(title)
    ax.set_xlabel("Calendar year" if calendar else "Simulation year")
    ax.set_ylabel(ylab)
    ax.legend(ncol=2, frameon=False)
    fig.tight_layout()
    return savefig(fname)


def plot_grouped_bars(data: dict[str, dict[str, float]], title: str, ylab: str, fname: str) -> Path:
    series_names = list(next(iter(data.values())).keys()) if data else []
    x = np.arange(len(ORDER))
    n = max(len(series_names), 1)
    width = 0.8 / n
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    for i, sname in enumerate(series_names):
        ys = [data[lab].get(sname, np.nan) for lab in ORDER]
        ax.bar(x + (i - (n - 1) / 2) * width, ys, width, label=sname)
    ax.set_xticks(x)
    ax.set_xticklabels(ORDER, rotation=20, ha="right")
    ax.set_title(title)
    ax.set_ylabel(ylab)
    ax.legend(frameon=False)
    fig.tight_layout()
    return savefig(fname)


def plot_mortality_stack(mort: list[dict], label: str, fname: str) -> Path:
    causes_keep = [
        "Predation of YOY",
        "Predation of Yearling",
        "Predation of Mature",
        "Predation of Old",
        "Density Dependent",
        "Natural Mortality",
        "Old Age",
        "Range Disturbance",
        "Indigenous Hunting",
    ]
    pts = [
        r
        for r in mort
        if r["label"] == label
        and r["species"] == "Caribou"
        and is_species_group(r.get("group"))
        and str(r.get("item", "")).startswith("Total deaths from ")
    ]
    years = sorted({r["calendar"] for r in pts})
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    bottoms = np.zeros(len(years))
    cmap = plt.get_cmap("tab20")
    for i, cause in enumerate(causes_keep):
        item = f"Total deaths from {cause}"
        ys = []
        for y in years:
            hits = [r["value"] for r in pts if r["calendar"] == y and r["item"] == item]
            ys.append(hits[0] if hits else 0.0)
        ax.bar(years, ys, bottom=bottoms, width=0.8, label=cause, color=cmap(i))
        bottoms = bottoms + np.array(ys)
    ax.set_title(f"Caribou deaths by cause — {label}")
    ax.set_xlabel("Calendar year")
    ax.set_ylabel("Deaths (animals)")
    ax.legend(ncol=2, fontsize=7, frameon=False)
    fig.tight_layout()
    return savefig(fname)


def extract_all(
    packs=None,
    zip_dir=None,
    extract_dir=None,
    csv_dir=None,
    zip_paths=None,
) -> dict:
    """Read PopDyn zips into long tables and an endpoint row per pack.

    Arguments default to the module globals, which is what
    ``trout_popdyn_r6_analyze`` and ``trout_popdyn_r7_analyze`` set
    before they call this with no arguments.
    """
    if packs is None:
        packs = PACKS
    if zip_dir is None:
        zip_dir = ZIP_DIR
    if extract_dir is None:
        extract_dir = EXTRACT
    if csv_dir is None:
        csv_dir = CSV_DIR
    ensure_extract(packs, extract_dir, zip_dir, zip_paths)
    pop_long: list[dict] = []
    mort_long: list[dict] = []
    nat_long: list[dict] = []
    hab_long: list[dict] = []
    ind_long: list[dict] = []
    for zip_stem, label, _desc in packs:
        base = Path(extract_dir) / zip_stem
        car = find_xlsx(base / "popdyn", "caribou")
        moose = find_xlsx(base / "popdyn", "moose")
        wolf = find_xlsx(base / "popdyn", "wolf")
        for path, prefix in ((car, "caribou"), (moose, "moose"), (wolf, "wolf")):
            pop_long.extend(long_from_wide(read_pop_sheet(path, "Population"), zip_stem, label, "population"))
            mort_long.extend(long_from_wide(read_pop_sheet(path, "Mortality"), zip_stem, label, "mortality"))
            nat_long.extend(long_from_wide(read_pop_sheet(path, "Natality"), zip_stem, label, "natality"))
            hab_long.extend(long_from_wide(read_pop_sheet(path, "Habitat"), zip_stem, label, "habitat"))
        ind_long.extend(read_indicators(base / "indicator_stats.xlsx", zip_stem, label))

    csv_dir = Path(csv_dir)
    csv_dir.mkdir(parents=True, exist_ok=True)
    write_csv(csv_dir / "population_long.csv", pop_long)
    write_csv(csv_dir / "mortality_long.csv", mort_long)
    write_csv(csv_dir / "natality_long.csv", nat_long)
    write_csv(csv_dir / "habitat_k_long.csv", hab_long)
    write_csv(csv_dir / "indicators_interior.csv", ind_long)

    tot = [
        r
        for r in pop_long
        if r["item"] == "Total Population" and is_species_group(r.get("group"))
    ]
    lam = [
        r
        for r in pop_long
        if r["item"] == "Total Population Lambda" and is_species_group(r.get("group"))
    ]
    krows = [r for r in hab_long if r["item"] and "Total n" in str(r["item"])]
    endpoints = []
    for zip_stem, label, desc in packs:
        rec = {"pack": zip_stem, "label": label, "description": desc}
        for sp in ("Caribou", "Moose", "Wolf"):
            n0 = value_at(tot, 0, label=label, species=sp)
            n15 = value_at(tot, 15, label=label, species=sp)
            n20 = value_at(tot, 20, label=label, species=sp)
            rec[f"{sp.lower()}_n0"] = n0
            rec[f"{sp.lower()}_n15"] = n15
            rec[f"{sp.lower()}_n20"] = n20
            rec[f"{sp.lower()}_n_end"] = n20 if n20 is not None else n15
            rec[f"{sp.lower()}_end_year"] = 20 if n20 is not None else 15
            rec[f"{sp.lower()}_pct"] = None if not n0 or n15 is None else 100 * (n15 / n0 - 1)
            rec[f"{sp.lower()}_pct_20"] = None if not n0 or n20 is None else 100 * (n20 / n0 - 1)
            rec[f"{sp.lower()}_geomean_lambda"] = geomean_lambda(n0, n15, 15)
            rec[f"{sp.lower()}_geomean_lambda_0_20"] = geomean_lambda(n0, n20, 20)
            rec[f"{sp.lower()}_k1"] = value_at(krows, 1, label=label, species=sp)
            rec[f"{sp.lower()}_k15"] = value_at(krows, 15, label=label, species=sp)
            rec[f"{sp.lower()}_k20"] = value_at(krows, 20, label=label, species=sp)
        for series, year, key in (
            ("caribou_habitat", 2025, "hab_caribou_2025"),
            ("caribou_habitat", 2040, "hab_caribou_2040"),
            ("caribou_habitat", 2045, "hab_caribou_2045"),
            ("moose_habitat", 2025, "hab_moose_2025"),
            ("moose_habitat", 2040, "hab_moose_2040"),
            ("moose_habitat", 2045, "hab_moose_2045"),
            ("crd", 2025, "crd_2025"),
            ("crd", 2040, "crd_2040"),
            ("crd", 2045, "crd_2045"),
            ("crd_anthropogenic", 2025, "crd_anthro_2025"),
            ("crd_anthropogenic", 2040, "crd_anthro_2040"),
            ("crd_anthropogenic", 2045, "crd_anthro_2045"),
            ("crd_natural", 2025, "crd_nat_2025"),
            ("crd_natural", 2040, "crd_nat_2040"),
            ("crd_natural", 2045, "crd_nat_2045"),
            ("rsf_harvdist", 2025, "harv_2025"),
            ("rsf_harvdist", 2040, "harv_2040"),
            ("rsf_harvdist", 2045, "harv_2045"),
            ("rsf_conifer", 2025, "conifer_2025"),
            ("rsf_conifer", 2040, "conifer_2040"),
            ("rsf_conifer", 2045, "conifer_2045"),
            ("moose_young_forest", 2025, "young_2025"),
            ("moose_young_forest", 2040, "young_2040"),
            ("moose_young_forest", 2045, "young_2045"),
            ("caribou_k_density", 2025, "kdens_caribou_2025"),
            ("caribou_k_density", 2040, "kdens_caribou_2040"),
            ("caribou_k_density", 2045, "kdens_caribou_2045"),
        ):
            rec[key] = value_at(
                [r for r in ind_long if r["statistic"] == "Weighted Average"],
                year,
                label=label,
                series=series,
            )
        rec["caribou_k_sum_2025"] = value_at(
            [r for r in ind_long if r["statistic"] == "Total Sum"],
            2025,
            label=label,
            series="caribou_k_density",
        )
        rec["caribou_k_sum_2040"] = value_at(
            [r for r in ind_long if r["statistic"] == "Total Sum"],
            2040,
            label=label,
            series="caribou_k_density",
        )
        rec["caribou_k_sum_2045"] = value_at(
            [r for r in ind_long if r["statistic"] == "Total Sum"],
            2045,
            label=label,
            series="caribou_k_density",
        )
        endpoints.append(rec)
    write_csv(Path(csv_dir) / "endpoints.csv", endpoints)
    return {
        "pop": tot,
        "lambda": lam,
        "k": krows,
        "mort": mort_long,
        "ind": ind_long,
        "endpoints": endpoints,
        "all_pop": pop_long,
        "hab": hab_long,
    }


def make_plots(data: dict) -> list[str]:
    setup_style()
    FIG.mkdir(parents=True, exist_ok=True)
    made = []
    tot = data["pop"]
    lam = data["lambda"]
    krows = data["k"]
    ind = [r for r in data["ind"] if r["statistic"] == "Weighted Average"]

    for sp, ylab, fname in (
        ("Caribou", "Total population (animals)", "fig01_caribou_n.png"),
        ("Moose", "Total population (animals)", "fig02_moose_n.png"),
        ("Wolf", "Total population (animals)", "fig03_wolf_n.png"),
    ):
        plot_lines([r for r in tot if r["species"] == sp], f"{sp} population", ylab, fname)
        made.append(fname)

    plot_lines(
        [r for r in lam if r["species"] == "Caribou"],
        "Caribou finite rate of increase (lambda)",
        "Lambda",
        "fig04_caribou_lambda.png",
        hline=1.0,
    )
    made.append("fig04_caribou_lambda.png")

    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    for lab in ORDER:
        npts = [r for r in tot if r["label"] == lab and r["species"] == "Caribou"]
        kpts = [r for r in krows if r["label"] == lab and r["species"] == "Caribou"]
        if npts:
            ax.plot(
                [r["calendar"] for r in npts],
                [r["value"] for r in npts],
                color=COLOR[lab],
                ls=LS[lab],
                lw=1.8,
                label=f"{lab} N",
            )
        if kpts:
            ax.plot(
                [r["calendar"] for r in kpts],
                [r["value"] for r in kpts],
                color=COLOR[lab],
                ls=":",
                lw=1.2,
                alpha=0.8,
            )
    ax.set_title("Caribou N (solid) and carrying capacity K (dotted)")
    ax.set_xlabel("Calendar year")
    ax.set_ylabel("Animals")
    ax.legend(ncol=2, frameon=False, fontsize=8)
    fig.tight_layout()
    savefig("fig05_caribou_n_vs_k.png")
    made.append("fig05_caribou_n_vs_k.png")

    plot_mortality_stack(data["mort"], "R0-C-70", "fig06_caribou_mortality_r0c70.png")
    made.append("fig06_caribou_mortality_r0c70.png")

    for series, title, ylab, fname, scale in (
        ("caribou_habitat", "Caribou habitat index (INTERIOR weighted average)", "Habitat index", "fig07_caribou_habitat.png", 1),
        ("moose_habitat", "Moose habitat index (INTERIOR weighted average)", "Habitat index", "fig08_moose_habitat.png", 1),
        ("crd", "Caribou range disturbance (total)", "Proportion of range", "fig09_crd_total.png", 1),
        ("crd_anthropogenic", "Anthropogenic range disturbance", "Proportion of range", "fig10_crd_anthropogenic.png", 1),
        ("rsf_harvdist", "Harvest disturbance (RSF harvDist)", "Index", "fig11_harvdist.png", 1),
        ("rsf_conifer", "Conifer forest (RSF coniferForest)", "Proportion", "fig12_conifer.png", 1),
        ("moose_young_forest", "Moose young forest", "Index", "fig13_young_forest.png", 1),
        ("rsf_natdist", "Natural disturbance (RSF natDist)", "Index", "fig14_natdist.png", 1),
    ):
        rows = [r for r in ind if r["series"] == series]
        for r in rows:
            r["calendar"] = r["year"]
        plot_lines(rows, title, ylab, fname)
        made.append(fname)

    # endpoint bars
    ep = {r["label"]: r for r in data["endpoints"]}
    plot_grouped_bars(
        {lab: {"Year 15 N": ep[lab]["caribou_n15"]} for lab in ORDER},
        "Caribou population at year 15 (2040)",
        "Animals",
        "fig15_caribou_n15_bars.png",
    )
    made.append("fig15_caribou_n15_bars.png")
    plot_grouped_bars(
        {
            lab: {
                "Caribou habitat": ep[lab]["hab_caribou_2040"],
                "Moose habitat": ep[lab]["hab_moose_2040"],
            }
            for lab in ORDER
        },
        "2040 habitat indices (INTERIOR weighted average)",
        "Habitat index",
        "fig16_habitat_2040_bars.png",
    )
    made.append("fig16_habitat_2040_bars.png")
    plot_grouped_bars(
        {
            lab: {
                "Total CRD": ep[lab]["crd_2040"],
                "Anthropogenic": ep[lab]["crd_anthro_2040"],
                "Natural": ep[lab]["crd_nat_2040"],
            }
            for lab in ORDER
        },
        "2040 caribou range disturbance",
        "Proportion of range",
        "fig17_crd_2040_bars.png",
    )
    made.append("fig17_crd_2040_bars.png")

    fig, ax = plt.subplots(figsize=(6.6, 5.2))
    for lab in ORDER:
        ax.scatter(
            ep[lab]["hab_moose_2040"],
            ep[lab]["hab_caribou_2040"],
            s=70,
            color=COLOR[lab],
            label=lab,
            zorder=3,
        )
        ax.annotate(lab, (ep[lab]["hab_moose_2040"], ep[lab]["hab_caribou_2040"]),
                    textcoords="offset points", xytext=(6, 4), fontsize=8)
    ax.set_xlabel("Moose habitat 2040")
    ax.set_ylabel("Caribou habitat 2040")
    ax.set_title("Moose–caribou habitat tradeoff in 2040")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    savefig("fig18_habitat_tradeoff.png")
    made.append("fig18_habitat_tradeoff.png")

    fig, ax = plt.subplots(figsize=(6.6, 5.2))
    for lab in ORDER:
        ax.scatter(
            ep[lab]["moose_n15"],
            ep[lab]["caribou_n15"],
            s=70,
            color=COLOR[lab],
            label=lab,
            zorder=3,
        )
        ax.annotate(lab, (ep[lab]["moose_n15"], ep[lab]["caribou_n15"]),
                    textcoords="offset points", xytext=(6, 4), fontsize=8)
    ax.set_xlabel("Moose N year 15")
    ax.set_ylabel("Caribou N year 15")
    ax.set_title("Moose–caribou population tradeoff at year 15")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    savefig("fig19_pop_tradeoff.png")
    made.append("fig19_pop_tradeoff.png")

    # seasonal habitat 2040
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    seasons = [
        ("caribou_habitat_spring", "Spring"),
        ("caribou_habitat_summer", "Summer"),
        ("caribou_habitat_fall", "Fall"),
        ("caribou_habitat_winter", "Winter"),
        ("caribou_habitat", "Annual"),
    ]
    x = np.arange(len(seasons))
    width = 0.12
    for i, lab in enumerate(ORDER):
        ys = []
        for series, _ in seasons:
            v = value_at(ind, 2040, label=lab, series=series)
            ys.append(v if v is not None else np.nan)
        ax.bar(x + (i - 2.5) * width, ys, width, color=COLOR[lab], label=lab)
    ax.set_xticks(x)
    ax.set_xticklabels([s[1] for s in seasons])
    ax.set_title("2040 caribou habitat by season")
    ax.set_ylabel("Habitat index")
    ax.legend(ncol=2, frameon=False, fontsize=8)
    fig.tight_layout()
    savefig("fig20_seasonal_habitat_2040.png")
    made.append("fig20_seasonal_habitat_2040.png")
    return made


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    data = extract_all()
    made = make_plots(data)
    summary = {
        "endpoints": data["endpoints"],
        "figures": made,
    }
    (OUT / "summary_endpoints.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    print(f"Wrote {len(made)} figures under {FIG}")
    print(f"CSVs under {CSV_DIR}")
    for rec in data["endpoints"]:
        print(
            f"{rec['label']:16s} caribou {rec['caribou_n0']:.1f}->{rec['caribou_n15']:.1f} "
            f"({rec['caribou_pct']:+.1f}%)  moose {rec['moose_n15']:.0f}  wolf {rec['wolf_n15']:.1f}  "
            f"habC {rec['hab_caribou_2040']:.4f} habM {rec['hab_moose_2040']:.4f} CRD {rec['crd_2040']:.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
