"""Run a checked set of zips and write figures and tables."""

from __future__ import annotations

import os
import shutil
import threading
import time
from pathlib import Path

from zip_reports.names import color_for, describe
from zip_reports.popdyn import extract as extract_popdyn
from zip_reports.popdyn_plots import draw as draw_popdyn
from zip_reports.sequencer import inspect_zip
from zip_reports.sequencer_plots import draw as draw_sequencer
from zip_reports.tables import write_popdyn_tables, write_sequencer_tables

# The v4 plot helpers keep colours and the figure folder on module globals.
_DRAW_LOCK = threading.Lock()


def run_sequencer(paths: list[Path], out_dir: Path, options: dict, log=print) -> Path:
    if not paths:
        raise ValueError("No sequencer zips selected.")
    if not any(options.get(key) for key in ("landscape", "seasons", "harvest", "tables", "gpkg")):
        raise ValueError("No sequencer output selected.")
    with _DRAW_LOCK:
        return _run_sequencer(paths, out_dir, options, log)


def _run_sequencer(paths: list[Path], out_dir: Path, options: dict, log=print) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    labeled = _label_paths(paths, log)
    fig_dir = _fresh_temp("sequencer_figures")
    packs = []
    descriptions = {}
    colors = {}
    for path, parsed, label in labeled:
        log(f"Reading {path.name}")
        pack = inspect_zip(path, label=label, read_gpkg=bool(options.get("gpkg")))
        for missing in pack["missing"]:
            log(f"  {label}: no {missing}")
        packs.append(pack)
        descriptions[label] = parsed.sentence
        colors[label] = color_for(parsed)
    made = draw_sequencer(packs, colors, fig_dir, options, log)
    published = _publish(fig_dir, out_dir / "figures", made, log)
    if options.get("tables"):
        write_sequencer_tables(packs, descriptions, out_dir)
    for pack in packs:
        pack.pop("_fids", None)
        pack.pop("_fids_2025", None)
    log(f"Wrote {len(made)} figures under {out_dir / 'figures'}")
    _write_word_report(
        out_dir,
        published,
        "Cutblock Sequencer",
        [label for _path, _parsed, label in labeled],
        options,
        log,
    )
    return out_dir


def run_popdyn(paths: list[Path], out_dir: Path, options: dict, log=print) -> Path:
    if not paths:
        raise ValueError("No PopDyn zips selected.")
    if not any(options.get(key) for key in ("population", "mortality", "landscape", "bars", "harvest", "tables")):
        raise ValueError("No PopDyn output selected.")
    groups: dict[str, list[Path]] = {"WD": [], "RD": [], "": []}
    for path in paths:
        groups[describe(path.name).pathway or ""].append(path)
    if groups["WD"] and groups["RD"]:
        log("Wolf-density and range-disturbance results are in separate folders.")
        run_one_popdyn(groups["WD"], out_dir / "WD", options, log)
        run_one_popdyn(groups["RD"], out_dir / "RD", options, log)
        if groups[""]:
            log("Zips with no WD or RD token are in pathway-unspecified.")
            run_one_popdyn(groups[""], out_dir / "pathway-unspecified", options, log)
        return out_dir
    return run_one_popdyn(paths, out_dir, options, log)


def run_one_popdyn(paths: list[Path], out_dir: Path, options: dict, log=print) -> Path:
    with _DRAW_LOCK:
        return _run_one_popdyn(paths, out_dir, options, log)


def _run_one_popdyn(paths: list[Path], out_dir: Path, options: dict, log=print) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    labeled = _label_paths(paths, log)
    csv_dir = out_dir / "csv" if options.get("tables") else _fresh_temp("popdyn_csv")
    log(f"Extracting {len(labeled)} PopDyn zip(s)…")
    data = extract_popdyn(labeled, csv_dir)
    for row in data["endpoints"]:
        n0 = row.get("caribou_n0")
        n20 = row.get("caribou_n20")
        nlast = row.get("caribou_n_last")
        end = row.get("caribou_last_year")
        text = f"  {row['label']}: caribou {'' if n0 is None else f'{n0:.1f}'}"
        if n20 is not None:
            text += f" → year 20 {n20:.1f}"
        if end not in (None, 20) and nlast is not None:
            text += f", file ends at year {end} with {nlast:.1f}"
        log(text)
    colors = {label: color_for(parsed) for _path, parsed, label in labeled}
    fig_dir = _fresh_temp("popdyn_figures")
    made = draw_popdyn(data, colors, fig_dir, options, log)
    published = _publish(fig_dir, out_dir / "figures", made, log)
    if options.get("tables"):
        write_popdyn_tables(data["endpoints"], out_dir)
        log(f"Tables under {out_dir}")
    log(f"Wrote {len(made)} figures under {out_dir / 'figures'}")
    _write_word_report(
        out_dir,
        published,
        "Landscape and PopDyn Simulator",
        [label for _path, _parsed, label in labeled],
        options,
        log,
    )
    return out_dir


def _label_paths(paths: list[Path], log) -> list[tuple[Path, object, str]]:
    parsed = [describe(path.name) for path in paths]
    labels = _unique([item.label for item in parsed])
    labeled = []
    for path, item, label in zip(paths, parsed, labels):
        if label != item.label:
            log(f"{path.name}: label {item.label} is shared, plotted as {label}.")
        labeled.append((path, item, label))
    return labeled


def _unique(labels: list[str]) -> list[str]:
    counts: dict[str, int] = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    seen: dict[str, int] = {}
    out = []
    for label in labels:
        if counts[label] == 1:
            out.append(label)
            continue
        seen[label] = seen.get(label, 0) + 1
        out.append(f"{label}-{seen[label]}")
    return out


def _fresh_temp(name: str) -> Path:
    path = Path(os.environ.get("TEMP", str(Path.home() / "tmp"))) / "zip_reports" / name
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)
    return path


# CopyFile2 fails with these when the destination PNG is open in Explorer,
# a preview pane, or OneDrive (a user-mapped section).
_FILE_LOCK_ERRORS = {5, 32, 33, 1224}


def _publish(src: Path, dest: Path, made, log=print) -> list[tuple[Path, str]]:
    dest.mkdir(parents=True, exist_ok=True)
    written = []
    for item in made:
        name = item if isinstance(item, str) else item.name
        caption = "" if isinstance(item, str) else item.caption
        written.append((_copy_figure(src / name, dest / name, log), caption))
    return written


def _write_word_report(out_dir: Path, published, title: str, scenarios: list[str], options: dict, log) -> None:
    if not options.get("report"):
        return
    from zip_reports.report import write_report

    write_report(out_dir, published, title=title, scenarios=scenarios, log=log)


def _copy_figure(src: Path, dest: Path, log) -> Path:
    """Copy one figure. If the old file is locked, write a new name beside it."""
    payload = src.read_bytes()
    temporary = dest.with_name(f".{dest.stem}.{os.getpid()}.tmp")
    temporary.write_bytes(payload)
    try:
        for attempt in range(4):
            try:
                os.replace(temporary, dest)
                return dest
            except OSError as exc:
                if not _locked(exc):
                    raise
                if attempt == 3:
                    break
                time.sleep(0.05 * (attempt + 1))
        alternate = _spare_name(dest)
        os.replace(temporary, alternate)
        log(f"{dest.name} is open elsewhere, so this run wrote {alternate.name}.")
        return alternate
    finally:
        if temporary.exists():
            temporary.unlink()


def _locked(exc: OSError) -> bool:
    winerror = getattr(exc, "winerror", None)
    return winerror in _FILE_LOCK_ERRORS or exc.errno in {13, 16}


def _spare_name(dest: Path) -> Path:
    for number in range(2, 30):
        candidate = dest.with_name(f"{dest.stem}_{number}{dest.suffix}")
        if not candidate.exists():
            return candidate
    return dest.with_name(f"{dest.stem}_{os.getpid()}{dest.suffix}")
