"""Figure copy must finish when Windows still has the old PNG open."""

from __future__ import annotations

import mmap
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zip_reports.jobs import _publish  # noqa: E402


class PublishTests(unittest.TestCase):
    def test_replaces_an_unlocked_figure(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "src"
            dest = root / "figures"
            src.mkdir()
            dest.mkdir()
            (src / "fig01_caribou_n.png").write_bytes(b"new-caribou")
            (dest / "fig01_caribou_n.png").write_bytes(b"old-caribou")
            written = _publish(src, dest, ["fig01_caribou_n.png"], log=lambda _message: None)
            self.assertEqual([path for path, _caption in written], [dest / "fig01_caribou_n.png"])
            self.assertEqual((dest / "fig01_caribou_n.png").read_bytes(), b"new-caribou")

    def test_writes_a_new_name_when_the_old_file_is_mapped(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "src"
            dest = root / "figures"
            src.mkdir()
            dest.mkdir()
            (src / "fig01_caribou_n.png").write_bytes(b"new-caribou")
            target = dest / "fig01_caribou_n.png"
            target.write_bytes(b"old-caribou")
            notes: list[str] = []
            with target.open("rb") as handle:
                mapped = mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)
                try:
                    written = _publish(src, dest, ["fig01_caribou_n.png"], log=notes.append)
                finally:
                    mapped.close()
            self.assertEqual(len(written), 1)
            self.assertNotEqual(written[0][0], target)
            self.assertEqual(written[0][0].read_bytes(), b"new-caribou")
            self.assertEqual(target.read_bytes(), b"old-caribou")
            self.assertTrue(notes)
            self.assertIn("fig01_caribou_n.png", notes[0])
