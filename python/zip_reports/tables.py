"""CSV and a short markdown comparison. No narrative report."""

from __future__ import annotations

from pathlib import Path

import trout_popdyn_v4_analyze as v4


def _percent(val):
    """Indicator fractions are stored as proportions. Values already above 1.5 are left as percents."""
    if val is None:
        return None
    try:
        number = float(val)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number * 100.0 if abs(number) <= 1.5 else number


def _fmt(val, digits=4) -> str:
    if val is None:
        return ""
    try:
        number = float(val)
    except (TypeError, ValueError):
        return str(val)
    if number != number:
        return ""
    text = f"{number:.{digits}f}".rstrip("0").rstrip(".")
    return text or "0"


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def _last_value(series: dict) -> tuple[str, float | None]:
    years = sorted(int(y) for y, v in (series or {}).items() if v is not None)
    if not years:
        return "", None
    year = years[-1]
    return str(year), series.get(str(year))


def _first_value(series: dict) -> tuple[str, float | None]:
    years = sorted(int(y) for y, v in (series or {}).items() if v is not None)
    if not years:
        return "", None
    year = years[0]
    return str(year), series.get(str(year))


def write_sequencer_tables(packs: list[dict], descriptions: dict[str, str], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    endpoints = []
    harvest_rows = []
    hash_rows = []
    for pack in packs:
        hab_y0, hab0 = _first_value(pack.get("habitat") or {})
        hab_y1, hab1 = _last_value(pack.get("habitat") or {})
        _ky, k_last = _last_value(pack.get("caribou_k") or {})
        crd_y, crd = _last_value(pack.get("crd") or {})
        moose_y, moose = _last_value(pack.get("moose_habitat") or {})
        harv = pack.get("harvest") or {}
        primary = harv.get("primary") or {}
        achieved = [rec["achieved"] for rec in primary.values()]
        endpoints.append(
            {
                "label": pack["id"],
                "filename": pack.get("filename", ""),
                "description": descriptions.get(pack["id"], ""),
                "habitat_first_year": hab_y0,
                "habitat_first": hab0,
                "habitat_last_year": hab_y1,
                "habitat_last": hab1,
                "caribou_k_last": k_last,
                "crd_last_year": crd_y,
                "crd_last": crd,
                "moose_habitat_last": moose,
                "primary_unit": harv.get("primary_unit") or "",
                "mean_achieved_km2_y": (sum(achieved) / len(achieved)) if achieved else None,
            }
        )
        for year, rec in primary.items():
            harvest_rows.append(
                {
                    "label": pack["id"],
                    "unit": harv.get("primary_unit") or "",
                    "year": int(year),
                    "target_km2": rec["target"],
                    "achieved_km2": rec["achieved"],
                    "shortfall_km2": rec["shortfall"],
                    "chosen": (harv.get("chosen_by_year") or {}).get(str(year)),
                }
            )
        for key, digest in (pack.get("key_hashes") or {}).items():
            if digest:
                hash_rows.append({"label": pack["id"], "timer": key, "hash": digest})

    paths = [
        out_dir / "endpoints.csv",
        out_dir / "harvest_by_year.csv",
        out_dir / "timer_hashes.csv",
        out_dir / "comparison.md",
    ]
    v4.write_csv(paths[0], endpoints)
    v4.write_csv(paths[1], harvest_rows)
    v4.write_csv(paths[2], hash_rows)
    lines = ["# Cutblock sequencer comparison", ""]
    for row in endpoints:
        if row["description"]:
            lines.append(f"- **{row['label']}** — {row['description']}")
    lines.append("")
    lines.append(
        _md_table(
            ["Label", "Habitat first", "Habitat last", "K last", "CRD last", "Moose habitat last", "Harvest km²/y"],
            [
                [
                    row["label"],
                    _fmt(row["habitat_first"]),
                    f"{_fmt(row['habitat_last'])} ({row['habitat_last_year']})",
                    _fmt(row["caribou_k_last"], 1),
                    (_fmt(_percent(row["crd_last"]), 2) + "%") if row["crd_last"] is not None else "",
                    _fmt(row["moose_habitat_last"]),
                    _fmt(row["mean_achieved_km2_y"], 2),
                ]
                for row in endpoints
            ],
        )
    )
    lines.append("")
    lines.append("CRD is the INTERIOR weighted average shown as a percent. Harvest is the mean achieved km²/year on the primary unit.")
    lines.append("")
    paths[3].write_text("\n".join(lines) + "\n", encoding="utf-8")
    return paths


def write_popdyn_tables(endpoints: list[dict], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "endpoints.csv"
    md = out_dir / "comparison.md"
    columns = [
        "label",
        "filename",
        "description",
        "pathway",
        "caribou_n0",
        "caribou_n20",
        "caribou_n_last",
        "caribou_last_year",
        "caribou_geomean_lambda_5_20",
        "moose_n_last",
        "wolf_n_last",
        "hab_caribou_last",
        "hab_last_year",
        "crd_last",
        "timber_km2_y",
        "salvage_km2_y",
    ]
    v4.write_csv(path, endpoints, columns)
    lines = ["# Scenario PopDyn comparison", ""]
    for row in endpoints:
        if row.get("description"):
            lines.append(f"- **{row['label']}** — {row['description']}")
    lines.append("")
    lines.append(
        _md_table(
            ["Label", "N0", "N20", "N at end", "End year", "Lambda years 5–20", "Habitat last", "CRD last", "Moose N", "Wolf N", "Harvest km²/y"],
            [
                [
                    str(row.get("label") or ""),
                    _fmt(row.get("caribou_n0"), 1),
                    _fmt(row.get("caribou_n20"), 1),
                    _fmt(row.get("caribou_n_last"), 1),
                    str(row.get("caribou_last_year") or ""),
                    _fmt(row.get("caribou_geomean_lambda_5_20"), 4),
                    _fmt(row.get("hab_caribou_last")),
                    (_fmt(_percent(row.get("crd_last")), 2) + "%") if row.get("crd_last") is not None else "",
                    _fmt(row.get("moose_n_last"), 1),
                    _fmt(row.get("wolf_n_last"), 1),
                    _fmt(row.get("timber_km2_y"), 2),
                ]
                for row in endpoints
            ],
        )
    )
    lines.append("")
    lines.append(
        "N20, moose N, and wolf N are at simulation year 20 (calendar 2045) when that year is in the workbook. "
        "N at end is the last year stored in the workbook when the run continues past year 20. "
        "Lambda years 5–20 is the geometric mean from caribou N at year 5 to N at year 20. "
        "The long population, mortality, and indicator tables are the CSV files in this folder."
    )
    lines.append("")
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [path, md]
