"""Parser checks against the filenames already used in the Trout and ARF reports."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zip_reports.names import describe  # noqa: E402


class NameTests(unittest.TestCase):
    def test_arf_r0_c(self) -> None:
        parsed = describe("Cutblock Sequencer - ARF-R0-C-2050-r8.zip")
        self.assertEqual(parsed.label, "R0-C")
        self.assertEqual(parsed.kind, "sequencer")
        self.assertEqual(
            parsed.sentence,
            "Rank 0, caribou-only stand cost. Abitibi River Forest, horizon 2050, revision r8.",
        )

    def test_hs_s(self) -> None:
        parsed = describe("Scenarios - TLF-HS-R0-S-WD-r7.zip")
        self.assertEqual(parsed.label, "HS-S")
        self.assertEqual(parsed.pathway, "WD")
        self.assertEqual(
            parsed.sentence,
            "Harvest sequence used, rank 0, split weights, wolf-density pathway, revision r7.",
        )

    def test_nohs_50pct(self) -> None:
        parsed = describe("Scenarios - TLF-NoHS-50pct-R0-C-WD-r7.zip")
        self.assertEqual(parsed.label, "NoHS-50pct")
        self.assertEqual(
            parsed.sentence,
            "No imported sequence, 50% of baseline planned harvest, wolf-density pathway, revision r7.",
        )

    def test_r6_pack_labels(self) -> None:
        import trout_popdyn_r6_analyze as r6

        for stem, label, _desc in r6.PACKS:
            parsed = describe(f"Scenarios - {stem}.zip")
            self.assertTrue(parsed.recognized, stem)
            self.assertEqual(parsed.label, label, stem)

    def test_r7_pack_labels(self) -> None:
        import trout_popdyn_r7_analyze as r7

        for stem, label, _desc in r7.PACKS:
            parsed = describe(f"Scenarios - {stem}.zip")
            self.assertEqual(parsed.label, label, stem)

    def test_v4_sequencer_labels(self) -> None:
        expected = {
            "Trout-R0-C-70-2040-v4": "R0-C-70",
            "Trout-R1-C-70-2040-v4": "R1-C-70",
            "Trout-R0-S-70-2040-v4": "R0-S-70",
            "Trout-R0-M-70-2040-v4": "R0-M-70",
            "Trout-R0-UnRestricted-70-2040-v4": "R0-Unrestricted",
            "Trout-R0-NoDCHS-C-70-2040-v4": "R0-NoDCHS",
        }
        for stem, label in expected.items():
            parsed = describe(f"Cutblock Sequencer - {stem}.zip")
            self.assertEqual(parsed.label, label, stem)
            self.assertEqual(parsed.kind, "sequencer")

    def test_wd_and_rd_stay_distinct(self) -> None:
        wd = describe("Scenarios - Trout-WD-R0U-Base.zip")
        rd = describe("Scenarios - Trout-RD-R0U-Base.zip")
        self.assertIn("wolf-density pathway", wd.sentence)
        self.assertIn("range-disturbance pathway", rd.sentence)
        self.assertNotEqual(wd.label, rd.label)
        self.assertTrue(wd.label.startswith("WD"))
        self.assertTrue(rd.label.startswith("RD"))

    def test_bundles_are_not_runs(self) -> None:
        self.assertFalse(describe("ARF results.zip").recognized)
        self.assertFalse(describe("Scenarios - r7.zip").recognized)

    def test_space_before_revision(self) -> None:
        parsed = describe("Cutblock Sequencer - Trout-R0-C-2045 r7.zip")
        self.assertEqual(parsed.label, "R0-C")
        self.assertEqual(parsed.revision, "r7")
        self.assertEqual(parsed.horizon, 2045)
        self.assertIn("Trout Lake Forest", parsed.sentence)


if __name__ == "__main__":
    unittest.main()
