"""Extract Cutblock Sequencer zips.

The sheet readers follow ``analyze_arf.py`` and ``analyze_trout_r7.py``:
INTERIOR weighted averages, harvest area converted from m² to km², and
timer hashes from the ``By Result`` sheet.
"""

from __future__ import annotations

import os
import re
import sqlite3
import zipfile
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

HASH_KEYS = [
    "Rank Level",
    "Weight>Stand Cost - Caribou",
    "Weight>Stand Cost - Moose",
    "Composition>Coniferous Minimum (%)",
    "Composition>Coniferous Maximum (%)",
    "Composition>Deciduous Minimum (%)",
    "Composition>Deciduous Maximum (%)",
    "DCHS Polygons>Disable",
    "DCHS Polygons>File",
    "Protected Areas",
    "RSF Coefficients>File",
    "Timber Harvest>File",
    "Timber Harvest>Sheet",
]


def cache_root() -> Path:
    return Path(os.environ.get("TEMP", str(Path.home() / "tmp"))) / "zip_reports" / "sequencer"


def extract_zip(zip_path: Path, dest: Path | None = None) -> Path:
    dest = dest or (cache_root() / _safe(zip_path.stem))
    dest.mkdir(parents=True, exist_ok=True)
    marker = dest / "_extracted.txt"
    stamp = f"{zip_path}|{zip_path.stat().st_mtime_ns}|{zip_path.stat().st_size}"
    if marker.exists() and marker.read_text(encoding="utf-8") == stamp:
        return dest
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest)
    marker.write_text(stamp, encoding="utf-8")
    return dest


def inspect_zip(zip_path: Path, *, label: str, read_gpkg: bool = False) -> dict:
    """One pack: indicators, harvest report, timer hashes, optional GPKG."""
    folder = extract_zip(zip_path)
    timers = _find(folder, "timers.xlsx")
    indicators_path = _find(folder, "indicator_stats.xlsx")
    harvest_path = _find(folder, "cutblock_sequencer_report.xlsx")
    hashes = _hashes(timers) if timers else {}
    sheets = _indicators(indicators_path) if indicators_path else {}
    harv = _harvest(harvest_path) if harvest_path else {}
    years = sorted({y for rec in sheets.values() for y in rec.get("years") or []})
    gpkg_path = _find_gpkg(zip_path, folder, label) if read_gpkg else None
    gpkg = _gpkg_harvest(gpkg_path) if gpkg_path else {}
    fids = gpkg.pop("fids", [])
    fids_2025 = gpkg.pop("fids_2025", [])
    return {
        "id": label,
        "label": label,
        "zip": str(zip_path),
        "filename": zip_path.name,
        "key_hashes": {k: hashes.get(k) for k in HASH_KEYS} if hashes else {},
        "n_sheets": len(sheets),
        "sheet_names": list(sheets),
        "years": years,
        "habitat": {str(y): _wa(sheets, "Caribou Habitat", y) for y in years},
        "seasons": {
            season: {str(y): _wa(sheets, f"Caribou Habitat {season}", y) for y in years}
            for season in ("Spring", "Summer", "Fall", "Winter")
        },
        "caribou_k": {str(y): _tsum(sheets, "Caribou Carrying Capacity", y) for y in years},
        "moose_habitat": {str(y): _wa(sheets, "Moose Habitat", y) for y in years},
        "crd": {str(y): _wa(sheets, "Caribou Range Disturbance", y) for y in years},
        "linear": {str(y): _wa(sheets, "Linear Footprint Density", y) for y in years},
        "denlinear_log1p": {str(y): _wa_match(sheets, "den lin", y) for y in years},
        "sc_caribou": {str(y): _wa(sheets, "Stand Cost Caribou", y) for y in years},
        "harvest": harv,
        "gpkg_path": str(gpkg_path) if gpkg_path else "",
        "gpkg_harvest": gpkg,
        "_fids": fids,
        "_fids_2025": fids_2025,
        "missing": _missing(timers, indicators_path, harvest_path),
    }


def jaccard(a, b) -> float | None:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return None
    return len(sa & sb) / len(sa | sb)


def pair_jaccard(packs: list[dict]) -> dict:
    pairs = {}
    for i, left in enumerate(packs):
        for right in packs[i + 1 :]:
            key = f"{left['id']} vs {right['id']}"
            pairs[key] = {
                "full": jaccard(left.get("_fids") or [], right.get("_fids") or []),
                "y2025": jaccard(left.get("_fids_2025") or [], right.get("_fids_2025") or []),
            }
    return pairs


def _missing(timers, indicators_path, harvest_path) -> list[str]:
    missing = []
    if timers is None:
        missing.append("timers.xlsx")
    if indicators_path is None:
        missing.append("indicator_stats.xlsx")
    if harvest_path is None:
        missing.append("cutblock_sequencer_report.xlsx")
    return missing


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_") or "pack"


def _find(folder: Path, name: str) -> Path | None:
    direct = folder / name
    if direct.is_file():
        return direct
    hits = [p for p in folder.rglob(name) if p.is_file() and "_extracted" not in p.name]
    return hits[0] if hits else None


def _find_gpkg(zip_path: Path, folder: Path, label: str) -> Path | None:
    names = [label, label.replace("-", "_")]
    candidates = []
    for name in names:
        candidates.append(zip_path.parent / "gpkg" / name / "Harvest_Sequence_2025.gpkg")
        candidates.append(zip_path.parent / name / "Harvest_Sequence_2025.gpkg")
    for path in candidates:
        if path.is_file():
            return path
    found = _find(folder, "Harvest_Sequence_2025.gpkg")
    return found


def _year_of(col) -> int | None:
    text = str(col)
    return int(text[:4]) if text[:4].isdigit() else None


def _hashes(path: Path) -> dict:
    wb = load_workbook(path, data_only=True, read_only=True)
    try:
        if "By Result" not in wb.sheetnames:
            return {}
        out = {}
        for row in wb["By Result"].iter_rows(values_only=True):
            name = str(row[0]) if row and row[0] is not None else ""
            if "#" not in name:
                continue
            base, digest = name.split("#", 1)
            out[base] = digest
        return out
    finally:
        wb.close()


def _indicators(path: Path) -> dict:
    wb = load_workbook(path, data_only=True, read_only=True)
    try:
        sheets = {}
        for sheet in wb.sheetnames:
            rows = list(wb[sheet].iter_rows(values_only=True))
            if not rows:
                continue
            header = [str(cell) if cell is not None else "" for cell in rows[0]]
            year_idx = [(j, _year_of(cell)) for j, cell in enumerate(header)]
            year_idx = [(j, year) for j, year in year_idx if year]
            rec = {"years": [year for _, year in year_idx], "rows": {}}
            for row in rows[1:]:
                if not row or row[0] != "INTERIOR":
                    continue
                stat = str(row[1] or "")
                rec["rows"][stat] = {}
                for j, year in year_idx:
                    val = row[j] if j < len(row) else None
                    try:
                        rec["rows"][stat][str(year)] = float(val) if val is not None else None
                    except (TypeError, ValueError):
                        rec["rows"][stat][str(year)] = None
            sheets[sheet] = rec
        return sheets
    finally:
        wb.close()


def _sheet(sheets: dict, name: str) -> dict:
    if name in sheets:
        return sheets[name]
    needle = name.lower()
    hits = [key for key in sheets if key.lower().startswith(needle)]
    if not hits:
        return {}
    return sheets[min(hits, key=len)]


def _wa(sheets, name, year):
    return (_sheet(sheets, name).get("rows") or {}).get("Weighted Average", {}).get(str(year))


def _wa_match(sheets, needle, year):
    needle = needle.lower()
    for name, rec in sheets.items():
        if needle in name.lower():
            return (rec.get("rows") or {}).get("Weighted Average", {}).get(str(year))
    return None


def _tsum(sheets, name, year):
    return (_sheet(sheets, name).get("rows") or {}).get("Total Sum", {}).get(str(year))


def _harvest(path: Path) -> dict:
    wb = load_workbook(path, data_only=True, read_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        return {}
    header = [str(cell) if cell is not None else "" for cell in rows[0]]
    try:
        iy, iu = header.index("Year"), header.index("Harvest Unit")
        it, ia = header.index("Target Area"), header.index("Achieved Area")
        ish = header.index("Shortfall")
    except ValueError:
        return {}
    ic = header.index("Chosen") if "Chosen" in header else None
    itie = header.index("Largest Tie") if "Largest Tie" in header else None
    by_unit = defaultdict(lambda: defaultdict(lambda: {"target": 0.0, "achieved": 0.0, "shortfall": 0.0}))
    chosen_by_unit: dict[str, dict[int, int]] = defaultdict(dict)
    units = set()
    for row in rows[1:]:
        if not row or row[iy] is None:
            continue
        year = int(row[iy])
        unit = str(row[iu])
        units.add(unit)
        by_unit[unit][year]["target"] += float(row[it] or 0) / 1e6
        by_unit[unit][year]["achieved"] += float(row[ia] or 0) / 1e6
        by_unit[unit][year]["shortfall"] += float(row[ish] or 0) / 1e6
        if ic is not None:
            chosen_by_unit[unit][year] = int(row[ic] or 0)
    unit_tot = {unit: sum(rec["target"] for rec in years.values()) for unit, years in by_unit.items()}
    primary = max(unit_tot, key=unit_tot.get) if unit_tot else None
    primary_y = {}
    if primary:
        for year, rec in sorted(by_unit[primary].items()):
            primary_y[str(year)] = rec
    live = [unit for unit, total in unit_tot.items() if total > 0.01]
    chosen_y = chosen_by_unit.get(primary or "", {})
    return {
        "n_units": len(units),
        "units": sorted(units),
        "live_units": sorted(live),
        "primary_unit": primary,
        "primary": primary_y,
        "unit_totals_km2": {
            unit: unit_tot[unit]
            for unit in sorted(unit_tot, key=unit_tot.get, reverse=True)
            if unit_tot[unit] > 0.01
        },
        "chosen_by_year": {str(year): chosen_y[year] for year in sorted(chosen_y)},
        "largest_tie_by_year": {},
    }


def _gpkg_harvest(path: Path) -> dict:
    if path is None or not path.is_file():
        return {}
    con = sqlite3.connect(path)
    try:
        table = con.execute("SELECT table_name FROM gpkg_contents").fetchone()
        if not table:
            return {}
        name = str(table[0])
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            return {"layer": name, "error": "unexpected layer name"}
        count = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        total = con.execute(f"SELECT SUM(harvested_area) FROM {name}").fetchone()[0] or 0
        ymin, ymax = con.execute(f"SELECT MIN(harvest_year), MAX(harvest_year) FROM {name}").fetchone()
        by_year = []
        for year, n, area, cost_c, cost_m in con.execute(
            f"""SELECT harvest_year, COUNT(*), SUM(harvested_area),
                       AVG(cost_caribou), AVG(cost_moose)
                FROM {name} GROUP BY harvest_year ORDER BY 1"""
        ):
            by_year.append(
                {
                    "year": int(year),
                    "n": int(n),
                    "area_km2": float(area or 0) / 1e6,
                    "mean_cost_caribou": None if cost_c is None else float(cost_c),
                    "mean_cost_moose": None if cost_m is None else float(cost_m),
                }
            )
        fids = [row[0] for row in con.execute(f"SELECT fid FROM {name}")]
        fids_2025 = [row[0] for row in con.execute(f"SELECT fid FROM {name} WHERE harvest_year=2025")]
        return {
            "path": str(path),
            "layer": name,
            "n_stands": count,
            "area_km2": total / 1e6,
            "year_min": ymin,
            "year_max": ymax,
            "by_year": by_year,
            "fids": fids,
            "fids_2025": fids_2025,
        }
    finally:
        con.close()
