"""List zip files in a directory and classify each one."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

from zip_reports.names import ParsedName, describe

SEQUENCER_MARKERS = ("cutblock_sequencer_report.xlsx", "indicator_stats.xlsx")
POPDYN_MARKER = "popdyn_summary.zip"


@dataclass(frozen=True)
class ZipEntry:
    path: Path
    kind: str
    parsed: ParsedName
    note: str

    @property
    def enabled(self) -> bool:
        return self.kind in {"sequencer", "popdyn"}


def zip_files_in(directory: Path | str) -> list[Path]:
    """Zip files sitting in ``directory``, not in its subfolders."""
    root = Path(directory)
    if not root.is_dir():
        return []
    try:
        found = [path for path in root.iterdir() if path.is_file() and path.suffix.lower() == ".zip"]
    except OSError:
        return []
    return sorted(found, key=lambda path: path.name.lower())


def folder_names(directory: Path | str) -> list[str]:
    """Subfolder names in ``directory``."""
    root = Path(directory)
    if not root.is_dir():
        return []
    try:
        names = [path.name for path in root.iterdir() if path.is_dir()]
    except OSError:
        return []
    return sorted(names, key=str.lower)


def entries_for_paths(paths: list[Path]) -> list[ZipEntry]:
    """Classify zip files the user picked, in that order."""
    rows = []
    for path in paths:
        path = Path(path)
        if path.suffix.lower() != ".zip" or not path.is_file():
            continue
        rows.append(_classify(path))
    return rows


def list_zips(
    directory: Path | str,
    *,
    recursive: bool = False,
    include_archived: bool = False,
) -> list[ZipEntry]:
    """Zips in ``directory``. Subfolders stay out unless ``recursive``.

    A path component containing ``old`` is skipped unless ``include_archived``.
    """
    root = Path(directory)
    if not root.is_dir():
        return []
    if recursive:
        found = sorted(root.rglob("*.zip"), key=lambda p: str(p).lower())
    else:
        found = sorted(root.glob("*.zip"), key=lambda p: p.name.lower())
    rows = []
    for path in found:
        rel = path.relative_to(root)
        if not include_archived and any("old" in part.lower() for part in rel.parts):
            continue
        rows.append(_classify(path))
    return rows


def _classify(path: Path) -> ZipEntry:
    parsed = describe(path.name)
    try:
        with zipfile.ZipFile(path) as zf:
            names = [n.replace("\\", "/").lower() for n in zf.namelist()]
    except (zipfile.BadZipFile, OSError) as exc:
        return ZipEntry(path, "unknown", parsed, f"Could not read zip ({exc}).")
    has_pop = any(n.endswith(POPDYN_MARKER) for n in names)
    has_seq = all(any(n.endswith(mark) for n in names) for mark in SEQUENCER_MARKERS)
    if has_pop:
        kind = "popdyn"
        note = parsed.sentence
    elif has_seq:
        kind = "sequencer"
        note = parsed.sentence
    else:
        kind = "unknown"
        note = "Not a single run (no sequencer report or popdyn summary)."
    if kind != "unknown" and not parsed.recognized:
        note = parsed.sentence
    return ZipEntry(path, kind, parsed, note)
