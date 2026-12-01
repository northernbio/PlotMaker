"""Build a portable zip of the ALCES zip reports GUI.

Run from the CCSP_ALCES_R project root:

    python python/zip_reports/pack_install.py
    pack_zip_reports_gui.bat

Writes dist/Zip_reports_GUI.zip. Copy that zip to the other computer,
unzip, then run install_zip_reports_gui.bat.

Staging uses dist/_pack_zip_reports so an unzipped install already sitting
in dist/Zip_reports_GUI (with .venv_zip_reports) is left alone. The PopDyn
analogue pack under dist/_pack_stage is also left alone.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
import zipfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DIST = ROOT / "dist"
STAGE_NAME = "Zip_reports_GUI"
PACK_ROOT = DIST / "_pack_zip_reports"
STAGE = PACK_ROOT / STAGE_NAME
ZIP_FILE = DIST / f"{STAGE_NAME}.zip"

ROOT_FILES = (
    "install_zip_reports_gui.bat",
    "run_zip_reports_gui.bat",
    "INSTALL_ZIP_REPORTS.txt",
)

FORBIDDEN_PARTS = ("apikey",)
FORBIDDEN_SUFFIXES = {".gpkg", ".tif", ".tiff", ".zip"}


def _writable(path: Path) -> None:
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


def _onexc(func, path, _exc) -> None:
    _writable(Path(path))
    try:
        func(path)
    except OSError:
        pass


def rmtree_force(path: Path) -> None:
    if not path.exists():
        return
    shutil.rmtree(path, onexc=_onexc)
    if path.exists():
        raise PermissionError(
            f"Could not remove {path}. Close the GUI if it is open, then try again."
        )


def _package_sources() -> list[Path]:
    sources = []
    for path in sorted(HERE.iterdir()):
        if not path.is_file():
            continue
        if path.name.startswith("test_"):
            continue
        if path.suffix.lower() in {".py", ".txt"}:
            sources.append(path)
    return sources


def _assert_archive(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
    prefix = f"{STAGE_NAME}/"
    relative = [name[len(prefix):] for name in names if name.startswith(prefix)]
    required = [
        "install_zip_reports_gui.bat",
        "run_zip_reports_gui.bat",
        "INSTALL_ZIP_REPORTS.txt",
        "python/zip_reports/gui.py",
        "python/zip_reports/requirements-gui.txt",
        "python/trout_popdyn_v4_analyze.py",
        "outputs/zip_reports/.keep",
    ]
    missing = [item for item in required if item not in relative]
    if missing:
        raise RuntimeError("Zip is missing: " + ", ".join(missing))
    leaked = []
    for name in relative:
        lowered = name.lower()
        if any(part in lowered for part in FORBIDDEN_PARTS):
            leaked.append(name)
            continue
        if Path(name).suffix.lower() in FORBIDDEN_SUFFIXES:
            leaked.append(name)
            continue
        leaf = Path(name).name
        if leaf.startswith("test_"):
            leaked.append(name)
    if leaked:
        raise RuntimeError("Zip contains files that should stay here: " + ", ".join(leaked))
    print(f"  {len(relative)} files in the zip")


def main() -> int:
    for required in ROOT_FILES:
        if not (ROOT / required).is_file():
            print(f"Missing {required} at project root", file=sys.stderr)
            return 1
    v4 = ROOT / "python" / "trout_popdyn_v4_analyze.py"
    if not v4.is_file():
        print(f"Missing {v4}", file=sys.stderr)
        return 1
    sources = _package_sources()
    if not any(path.name == "gui.py" for path in sources):
        print("Missing python/zip_reports/gui.py", file=sys.stderr)
        return 1

    try:
        rmtree_force(PACK_ROOT)
    except PermissionError as exc:
        print(exc, file=sys.stderr)
        return 1

    STAGE.mkdir(parents=True)
    print(f"Staging {STAGE}")

    for name in ROOT_FILES:
        shutil.copy2(ROOT / name, STAGE / name)

    code_dest = STAGE / "python" / "zip_reports"
    code_dest.mkdir(parents=True)
    for path in sources:
        shutil.copy2(path, code_dest / path.name)
        print(f"  code {path.name}")
    shutil.copy2(v4, STAGE / "python" / v4.name)
    print(f"  code {v4.name}")

    keep = STAGE / "outputs" / "zip_reports" / ".keep"
    keep.parent.mkdir(parents=True)
    keep.write_text("", encoding="utf-8")

    DIST.mkdir(parents=True, exist_ok=True)
    if ZIP_FILE.exists():
        try:
            ZIP_FILE.unlink()
        except OSError as exc:
            print(
                f"Cannot replace {ZIP_FILE}: {exc}\n"
                "Close the zip if it is open in Explorer or another program, then try again.",
                file=sys.stderr,
            )
            return 1

    shutil.make_archive(str(DIST / STAGE_NAME), "zip", root_dir=PACK_ROOT, base_dir=STAGE_NAME)
    try:
        _assert_archive(ZIP_FILE)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1
    rmtree_force(PACK_ROOT)

    size_mb = ZIP_FILE.stat().st_size / (1024 * 1024)
    print(f"Wrote {ZIP_FILE}  ({size_mb:.2f} MB)  {date.today().isoformat()}")
    print("Copy the zip to the other computer, unzip, then run install_zip_reports_gui.bat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
