"""Browse adds zip files chosen in the Windows file dialog."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zip_reports.listing import folder_names, zip_files_in  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TROUT = ROOT / "Scenario Spreadsheets" / "Trout Forest"


class ListingBrowseTests(unittest.TestCase):
    def test_trout_folder_shows_its_zip_names(self) -> None:
        names = [path.name for path in zip_files_in(TROUT)]
        self.assertIn("Scenarios - r7.zip", names)
        self.assertTrue(any(name.startswith("Scenarios - TLF-") for name in names))
        self.assertTrue(folder_names(TROUT.parent))


class PanelBrowseTests(unittest.TestCase):
    def test_clear_list_and_added_zips_stay(self) -> None:
        from zip_reports.gui import ZipReportApp

        app = ZipReportApp()
        try:
            app.update()
            panel = app.popdyn
            self.assertGreater(len(panel.entries), 2)
            panel._clear_group()
            self.assertEqual(panel.entries, [])
            self.assertEqual(panel.count_var.get(), "0 selected")

            wanted = [
                path
                for path in zip_files_in(TROUT)
                if path.name in {
                    "Scenarios - TLF-HS-R0-C-WD-r7.zip",
                    "Scenarios - TLF-HS-R0-M-WD-r7.zip",
                }
            ]
            self.assertEqual(len(wanted), 2)
            panel._use_zips(wanted[:1])
            panel.checks[0].set(False)
            panel._use_zips(wanted[1:])
            self.assertEqual({entry.path.name for entry in panel.entries}, {path.name for path in wanted})
            self.assertFalse(panel.checks[0].get())
            self.assertTrue(panel.checks[1].get())
            self.assertEqual(panel.count_var.get(), "1 selected")
            self.assertTrue(panel.output_vars["popdyn"]["population"].get())
            self.assertIn("landscape", panel.output_vars["sequencer"])
        finally:
            app.update()
            app.destroy()

    def test_browse_adds_files_and_cancel_leaves_the_list(self) -> None:
        import zip_reports.gui as gui
        from zip_reports.gui import ZipReportApp

        app = ZipReportApp()
        original = gui.filedialog.askopenfilenames
        try:
            app.update()
            panel = app.popdyn
            panel._clear_group()
            wanted = [
                path
                for path in zip_files_in(TROUT)
                if path.name.startswith("Scenarios - TLF-HS-R0-")
            ]
            self.assertGreaterEqual(len(wanted), 2)
            calls: list[dict] = []

            def first(**kwargs):
                calls.append(kwargs)
                return tuple(str(path) for path in wanted[:1])

            gui.filedialog.askopenfilenames = first
            panel._browse_dir()
            self.assertEqual(calls[0]["title"], "Add zip files")
            self.assertIn("*.zip", calls[0]["filetypes"][0][1])
            self.assertEqual(Path(calls[0]["initialdir"]), TROUT)
            self.assertEqual([entry.path.name for entry in panel.entries], [wanted[0].name])
            self.assertEqual(panel._last_browse, wanted[0].parent)

            def cancel(**_kwargs):
                return ()

            gui.filedialog.askopenfilenames = cancel
            panel._browse_dir()
            self.assertEqual([entry.path.name for entry in panel.entries], [wanted[0].name])

            def second(**_kwargs):
                return panel.tk.call("list", str(wanted[1]), str(wanted[0]))

            panel.checks[0].set(False)
            gui.filedialog.askopenfilenames = second
            panel._browse_dir()
            names = [entry.path.name for entry in panel.entries]
            self.assertEqual(names, [wanted[0].name, wanted[1].name])
            self.assertTrue(panel.checks[0].get())
            self.assertTrue(panel.checks[1].get())
        finally:
            gui.filedialog.askopenfilenames = original
            app.update()
            app.destroy()
