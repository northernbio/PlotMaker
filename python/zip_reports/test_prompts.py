"""Plot-request phrases map onto the figures the zip report window draws."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zip_reports.prompts import default_figures, interpret_plot_prompt  # noqa: E402


def _ask(text: str, current: dict | None = None):
    base = current or {
        "sequencer": default_figures("sequencer"),
        "popdyn": default_figures("popdyn"),
    }
    return interpret_plot_prompt(text, base)


class PromptTests(unittest.TestCase):
    def test_specific_sequencer_plots(self) -> None:
        result = _ask("caribou habitat and CRD")
        self.assertTrue(result.ok)
        self.assertEqual(result.figures["sequencer"], frozenset({"habitat", "crd"}))
        self.assertEqual(result.figures["popdyn"], frozenset({"caribou_habitat", "crd"}))
        self.assertNotIn("moose_habitat", result.figures["sequencer"])

    def test_moose_habitat_is_not_caribou_habitat(self) -> None:
        result = _ask("moose habitat")
        self.assertEqual(result.figures["sequencer"], frozenset({"moose_habitat"}))
        self.assertEqual(result.figures["popdyn"], frozenset({"moose_habitat"}))

    def test_linear_footprint_is_not_footprint(self) -> None:
        result = _ask("linear footprint")
        self.assertEqual(result.figures["popdyn"], frozenset({"linear"}))
        self.assertNotIn("footprint", result.figures["popdyn"])

    def test_population_and_lambda_skip_n_vs_k(self) -> None:
        result = _ask("population and lambda")
        self.assertEqual(
            result.figures["popdyn"],
            frozenset({"caribou_n", "moose_n", "wolf_n", "lambda"}),
        )
        self.assertNotIn("sequencer", result.figures)

    def test_seasonal_habitat_is_sequencer_only(self) -> None:
        result = _ask("seasonal habitat")
        self.assertEqual(result.figures["sequencer"], frozenset({"seasons"}))
        self.assertNotIn("popdyn", result.figures)

    def test_no_harvest_drops_that_group(self) -> None:
        result = _ask("no harvest")
        self.assertNotIn("harvest", result.figures["sequencer"])
        self.assertNotIn("chosen", result.figures["sequencer"])
        self.assertIn("habitat", result.figures["sequencer"])
        self.assertNotIn("harvest", result.figures["popdyn"])
        self.assertIn("caribou_n", result.figures["popdyn"])

    def test_all_except_harvest_skips_geopackage(self) -> None:
        result = _ask("all except harvest")
        self.assertIn("habitat", result.figures["sequencer"])
        self.assertNotIn("harvest", result.figures["sequencer"])
        self.assertNotIn("gpkg_caribou", result.figures["sequencer"])
        self.assertIn("mortality", result.figures["popdyn"])
        self.assertNotIn("harvest", result.figures["popdyn"])

    def test_also_adds_to_the_current_set(self) -> None:
        current = {"sequencer": {"habitat"}, "popdyn": set()}
        result = _ask("also CRD", current)
        self.assertEqual(result.figures["sequencer"], frozenset({"habitat", "crd"}))

    def test_unrecognized_words_are_reported(self) -> None:
        result = _ask("pie chart of lambda")
        self.assertTrue(result.ok)
        self.assertEqual(result.figures["popdyn"], frozenset({"lambda"}))
        self.assertIn("pie", result.unrecognized)

    def test_unknown_request_does_not_match(self) -> None:
        result = _ask("pie chart")
        self.assertFalse(result.ok)
        self.assertEqual(result.figures, {})

    def test_empty_request(self) -> None:
        result = _ask("  ")
        self.assertFalse(result.ok)


class GuiPromptTests(unittest.TestCase):
    def test_request_sets_checkboxes_and_run_options(self) -> None:
        from zip_reports.gui import ZipReportApp

        app = ZipReportApp()
        try:
            app.update()
            result = app.sequencer._apply_plot_request("caribou habitat and CRD")
            self.assertTrue(result.ok)
            boxes = app.sequencer.output_vars
            self.assertTrue(boxes["sequencer"]["landscape"].get())
            self.assertFalse(boxes["sequencer"]["harvest"].get())
            self.assertFalse(boxes["sequencer"]["tables"].get())
            self.assertTrue(boxes["popdyn"]["landscape"].get())
            self.assertFalse(boxes["popdyn"]["population"].get())
            self.assertEqual(app.sequencer.figure_filters["sequencer"], frozenset({"habitat", "crd"}))
            options = app.sequencer._options_for("popdyn")
            self.assertEqual(options["figures"], {"caribou_habitat", "crd"})
            self.assertTrue(options["landscape"])
            self.assertFalse(options["population"])
            boxes["sequencer"]["harvest"].set(True)
            self.assertIsNone(app.sequencer.figure_filters["sequencer"])
            self.assertEqual(app.sequencer.figure_filters["popdyn"], frozenset({"caribou_habitat", "crd"}))
        finally:
            app.update()
            app.destroy()
