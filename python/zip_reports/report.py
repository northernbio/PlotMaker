"""Word report of the plots written by one run."""

from __future__ import annotations

import struct
from datetime import date
from pathlib import Path

_PATHWAY = {
    "WD": "wolf density",
    "RD": "range disturbance",
}


def write_report(
    out_dir: Path,
    figures: list[tuple[Path, str]],
    *,
    title: str,
    scenarios: list[str],
    log=print,
) -> Path | None:
    """Write ``report.docx`` beside the figures. Each plot gets a numbered caption."""
    usable = [(path, caption) for path, caption in figures if path.is_file() and caption]
    if not usable:
        log("Word report skipped: no plots were written.")
        return None
    try:
        from docx import Document
        from docx.enum.section import WD_ORIENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
        from docx.shared import Inches, Pt
    except ImportError:
        log("Word report needs python-docx. Install it with: pip install python-docx")
        return None

    heading = title
    pathway = _PATHWAY.get(out_dir.name)
    if pathway:
        heading = f"{title} — {pathway}"

    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Inches(11)
    section.page_height = Inches(8.5)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.6)
    _set_normal(doc, qn)

    _paragraph(
        doc,
        heading,
        size=20,
        bold=True,
        color=(31, 78, 121),
        space_after=4,
        space_before=0,
    )
    prepared = date.today().strftime("%d %B %Y").lstrip("0")
    _paragraph(doc, prepared, size=10, color=(89, 89, 89), space_after=8)
    scenario_line = _series(scenarios)
    if scenario_line:
        _paragraph(doc, f"Scenarios: {scenario_line}.", size=11, space_after=8)

    for number, (path, caption) in enumerate(usable, start=1):
        _add_picture(doc, path, Inches, Pt)
        _paragraph(
            doc,
            f"Figure {number}. {caption}",
            size=9,
            italic=True,
            color=(89, 89, 89),
            align=WD_ALIGN_PARAGRAPH.CENTER,
            space_before=2,
            space_after=12,
        )

    doc.core_properties.title = heading
    doc.core_properties.subject = "ALCES zip reports"
    _zoom_percent(doc, qn)
    temporary = out_dir / f".report.{prepared.replace(' ', '_')}.docx"
    doc.save(temporary)
    try:
        from zip_reports.jobs import _copy_figure

        written = _copy_figure(temporary, out_dir / "report.docx", log)
    finally:
        if temporary.exists():
            temporary.unlink()
    log(f"Word report: {len(usable)} figure(s) in {written}")
    return written


def _zoom_percent(doc, qn) -> None:
    """WordprocessingML requires w:percent on w:zoom. python-docx omits it."""
    zoom = doc.settings.element.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None:
        zoom.set(qn("w:percent"), "100")


def _set_normal(doc, qn) -> None:
    from docx.shared import Pt

    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(11)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")


def _paragraph(
    doc,
    text: str,
    *,
    size: int,
    bold: bool = False,
    italic: bool = False,
    color: tuple[int, int, int] | None = None,
    align=None,
    space_before: int = 0,
    space_after: int = 6,
):
    from docx.shared import Pt, RGBColor

    paragraph = doc.add_paragraph()
    if align is not None:
        paragraph.alignment = align
    paragraph.paragraph_format.space_before = Pt(space_before)
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.keep_together = True
    run = paragraph.add_run(text)
    run.font.name = "Arial"
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor(*color)
    return paragraph


def _add_picture(doc, path: Path, inches, pt) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    width_in, height_in = _fit(path)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = pt(6)
    paragraph.paragraph_format.space_after = pt(2)
    paragraph.paragraph_format.keep_together = True
    paragraph.paragraph_format.keep_with_next = True
    paragraph.add_run().add_picture(str(path), width=inches(width_in), height=inches(height_in))


def _fit(path: Path, max_width: float = 9.6, max_height: float = 5.7) -> tuple[float, float]:
    width_px, height_px = _png_size(path)
    if width_px <= 0 or height_px <= 0:
        return max_width, max_height * 0.55
    width = max_width
    height = max_width * height_px / width_px
    if height > max_height:
        height = max_height
        width = max_height * width_px / height_px
    return width, height


def _png_size(path: Path) -> tuple[int, int]:
    try:
        with path.open("rb") as handle:
            handle.seek(16)
            return struct.unpack(">II", handle.read(8))
    except (OSError, struct.error):
        return 0, 0


def _series(names: list[str]) -> str:
    clean = [name for name in names if name]
    if not clean:
        return ""
    if len(clean) == 1:
        return clean[0]
    if len(clean) == 2:
        return f"{clean[0]} and {clean[1]}"
    return ", ".join(clean[:-1]) + f", and {clean[-1]}"
