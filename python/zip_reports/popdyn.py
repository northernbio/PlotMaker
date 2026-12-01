"""Extract Scenario PopDyn zips with the Trout v4 readers.

``trout_popdyn_v4_analyze.extract_all`` still defaults to its module
globals. This module passes the checked zips in as arguments and adds the
year-5 to year-20 lambda and the forest-harvest rates used by the r7 script.
"""

from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import openpyxl

import trout_popdyn_v4_analyze as v4

EXTRA_SHEETS = {
    "Footprint": "footprint",
    "Cutblocks": "cutblocks",
    "Linear Footprint Density": "linear_km",
}


def cache_root() -> Path:
    return Path(os.environ.get("TEMP", str(Path.home() / "tmp"))) / "zip_reports" / "popdyn"


def extract(items: list[tuple[Path, object, str]], csv_dir: Path) -> dict:
    """``items`` is (zip path, ParsedName, plot label)."""
    packs = []
    zip_paths = {}
    meta = {}
    seen: dict[str, int] = {}
    for path, parsed, label in items:
        count = seen.get(parsed.stem, 0)
        seen[parsed.stem] = count + 1
        stem = parsed.stem if count == 0 else f"{parsed.stem}__{count}"
        packs.append((stem, label, parsed.sentence))
        zip_paths[stem] = path
        meta[label] = parsed
    saved = v4.SHEET_MAP
    v4.SHEET_MAP = {**saved, **EXTRA_SHEETS}
    try:
        data = v4.extract_all(
            packs=packs,
            zip_dir=items[0][0].parent if items else None,
            extract_dir=cache_root(),
            csv_dir=csv_dir,
            zip_paths=zip_paths,
        )
    finally:
        v4.SHEET_MAP = saved
    forest = _forest_all(items)
    data["forest"] = forest
    data["labels"] = [label for _, _, label in items]
    data["endpoints"] = _endpoints(data, meta, forest)
    return data


def _endpoints(data: dict, meta: dict, forest: dict) -> list[dict]:
    tot = data["pop"]
    wa = [r for r in data["ind"] if r["statistic"] == "Weighted Average"]
    rows = []
    for label in data["labels"]:
        parsed = meta[label]
        pop_years = sorted(
            r["year"] for r in tot if r["label"] == label and r["species"] == "Caribou" and r["year"] is not None
        )
        last_year = pop_years[-1] if pop_years else None
        n0 = v4.value_at(tot, 0, label=label, species="Caribou")
        n_last = v4.value_at(tot, last_year, label=label, species="Caribou") if last_year is not None else None
        n5 = v4.value_at(tot, 5, label=label, species="Caribou")
        n20 = v4.value_at(tot, 20, label=label, species="Caribou")
        head_year = 20 if 20 in pop_years else last_year
        hab_years = sorted(
            r["year"] for r in wa if r["label"] == label and r["series"] == "caribou_habitat"
        )
        hab_year = hab_years[-1] if hab_years else None
        crd_years = sorted(r["year"] for r in wa if r["label"] == label and r["series"] == "crd")
        crd_year = crd_years[-1] if crd_years else None
        unit = forest["unit"].get(label)
        span = _span_years(forest["timber"], label, "Area - Affected", unit)
        timber = _sum_km2(forest["timber"], label, "Area - Affected", unit)
        salvage = _sum_km2(forest["salvage"], label, "Total Sum", unit)
        rows.append(
            {
                "label": label,
                "filename": parsed.filename,
                "description": parsed.sentence,
                "pathway": parsed.pathway or "",
                "caribou_n0": n0,
                "caribou_n_last": n_last,
                "caribou_last_year": last_year,
                "caribou_n20": n20,
                "caribou_geomean_lambda_5_20": v4.geomean_lambda(n5, n20, 15),
                "moose_n_last": v4.value_at(tot, head_year, label=label, species="Moose") if head_year is not None else None,
                "wolf_n_last": v4.value_at(tot, head_year, label=label, species="Wolf") if head_year is not None else None,
                "hab_caribou_last": v4.value_at(wa, hab_year, label=label, series="caribou_habitat") if hab_year else None,
                "hab_moose_last": v4.value_at(wa, hab_year, label=label, series="moose_habitat") if hab_year else None,
                "hab_last_year": hab_year,
                "crd_last": v4.value_at(wa, crd_year, label=label, series="crd") if crd_year else None,
                "crd_last_year": crd_year,
                "timber_km2_y": (timber / span) if span else None,
                "salvage_km2_y": (salvage / span) if span else None,
                "harvest_unit": unit or "",
            }
        )
    return rows


def _forest_all(items: list[tuple[Path, object, str]]) -> dict:
    timber, salvage = [], []
    unit = {}
    for path, _parsed, label in items:
        raw = _forest_bytes(path)
        if raw is None:
            unit[label] = None
            continue
        t_rows = _read_forest_sheet(raw, "Timber Harvest")
        s_rows = _read_forest_sheet(raw, "Salvage")
        chosen = _primary_unit(t_rows)
        unit[label] = chosen
        for row in t_rows:
            timber.append({**row, "label": label})
        for row in s_rows:
            salvage.append({**row, "label": label})
    return {"timber": timber, "salvage": salvage, "unit": unit}


def _forest_bytes(path: Path) -> bytes | None:
    try:
        with zipfile.ZipFile(path) as zf:
            name = next((n for n in zf.namelist() if n.lower().endswith("forest_projection_report.xlsx")), None)
            if name is None:
                return None
            return zf.read(name)
    except (zipfile.BadZipFile, OSError):
        return None


def _parse_periods(header):
    periods = []
    for i, cell in enumerate(header):
        if i < 2 or cell is None:
            continue
        text = str(cell)
        years = [int(piece[:4]) for piece in text.replace("to", " ").split() if len(piece) >= 4 and piece[:4].isdigit()]
        if years:
            end = years[1] if len(years) > 1 else years[0] + 5
            periods.append((i, years[0], end, text))
    return periods


def _read_forest_sheet(raw: bytes, sheet: str) -> list[dict]:
    wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
    try:
        if sheet not in wb.sheetnames:
            return []
        rows = list(wb[sheet].iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        return []
    periods = _parse_periods(rows[0])
    out = []
    for row in rows[1:]:
        if not row or row[0] is None:
            continue
        unit = str(row[0])
        metric = str(row[1] or "")
        for index, start, end, period in periods:
            val = row[index] if index < len(row) else None
            try:
                number = float(val) if val is not None else None
            except (TypeError, ValueError):
                number = None
            if number is None:
                continue
            out.append(
                {
                    "unit": unit,
                    "metric": metric,
                    "start": start,
                    "end": end,
                    "period": period,
                    "km2": number / 1e6,
                }
            )
    return out


def _primary_unit(rows: list[dict]) -> str | None:
    totals: dict[str, float] = {}
    for row in rows:
        if row["metric"] != "Area - Affected":
            continue
        totals[row["unit"]] = totals.get(row["unit"], 0.0) + row["km2"]
    if not totals:
        return None
    return max(totals, key=totals.get)


def _matching(rows, label, metric, unit):
    return [
        r
        for r in rows
        if r["label"] == label and r["metric"] == metric and (unit is None or r["unit"] == unit)
    ]


def _sum_km2(rows, label, metric, unit) -> float:
    return sum(r["km2"] for r in _matching(rows, label, metric, unit))


def _span_years(rows, label, metric, unit) -> float:
    hits = _matching(rows, label, metric, unit)
    if not hits:
        return 0.0
    return float(sum(r["end"] - r["start"] for r in {(row["start"], row["end"]): row for row in hits}.values()))
