"""The Word report places each selected plot under a numbered caption."""

from __future__ import annotations

import base64
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zip_reports.report import write_report  # noqa: E402

# 1x1 PNG. python-docx reads the type from the extension and the size from the header.
_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class ReportTests(unittest.TestCase):
    def test_each_plot_has_a_numbered_caption(self) -> None:
        from docx import Document

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = root / "fig01_caribou_n.png"
            second = root / "fig04_caribou_lambda.png"
            first.write_bytes(_PNG)
            second.write_bytes(_PNG)
            notes: list[str] = []
            written = write_report(
                root,
                [
                    (first, "Caribou population. Total number of animals by calendar year."),
                    (second, "Caribou finite rate of increase (lambda). The horizontal line at 1 is a stable population."),
                ],
                title="Landscape and PopDyn Simulator",
                scenarios=["HS-S", "HS-C", "NoHS-50pct"],
                log=notes.append,
            )
            self.assertEqual(written, root / "report.docx")
            doc = Document(written)
            text = "\n".join(paragraph.text for paragraph in doc.paragraphs)
            self.assertIn("Landscape and PopDyn Simulator", text)
            self.assertIn("Scenarios: HS-S, HS-C, and NoHS-50pct.", text)
            self.assertIn("Figure 1. Caribou population. Total number of animals by calendar year.", text)
            self.assertIn(
                "Figure 2. Caribou finite rate of increase (lambda). The horizontal line at 1 is a stable population.",
                text,
            )
            self.assertEqual(len(doc.inline_shapes), 2)
            self.assertTrue(any("2 figure" in note for note in notes))

    def test_pathway_folder_is_named_in_the_title(self) -> None:
        from docx import Document

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "WD"
            root.mkdir()
            figure = root / "fig01.png"
            figure.write_bytes(_PNG)
            written = write_report(
                root,
                [(figure, "Caribou population. Total number of animals by calendar year.")],
                title="Landscape and PopDyn Simulator",
                scenarios=["HS-S"],
                log=lambda _message: None,
            )
            text = "\n".join(paragraph.text for paragraph in Document(written).paragraphs)
            self.assertIn("Landscape and PopDyn Simulator — wolf density", text)
            self.assertIn("Scenarios: HS-S.", text)

    def test_skips_when_no_plots_were_written(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            notes: list[str] = []
            written = write_report(
                Path(folder),
                [],
                title="Cutblock Sequencer",
                scenarios=["R0-C"],
                log=notes.append,
            )
            self.assertIsNone(written)
            self.assertIn("no plots", notes[0])
            self.assertFalse((Path(folder) / "report.docx").exists())
