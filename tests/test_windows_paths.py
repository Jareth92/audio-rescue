"""Regression tests for Windows short-path aliases."""

import ctypes
import os
import tempfile
import unittest
from pathlib import Path

from audio_rescue.demo import run_demo
from audio_rescue.organization import build_plan


@unittest.skipUnless(os.name == "nt", "Windows-specific tests")
class WindowsPathRegressionTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(
            prefix="audio-rescue-regression-"
        )
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()

    def short_path(self, path):
        get_short = ctypes.windll.kernel32.GetShortPathNameW
        buffer = ctypes.create_unicode_buffer(32768)

        result = get_short(str(path), buffer, len(buffer))

        if not result or result >= len(buffer):
            self.skipTest("Short-path API unavailable")

        alias = Path(buffer.value)

        if alias == path:
            self.skipTest("Filesystem has no distinct 8.3 alias")

        self.assertEqual(alias.resolve(), path.resolve())
        return alias

    def test_manifest_canonicalizes_source_alias(self):
        root = self.base / "Music Collection"
        review = root / "_REVISAR"
        review.mkdir(parents=True)

        (root / "Demo Artist").mkdir()
        (root / "_VARIOS").mkdir()

        source = review / "Synthetic Audio File.mp3"
        source.write_bytes(b"synthetic regression payload")

        alias = self.short_path(source)

        rows = [{
            "query": str(alias),
            "status": "HIT",
            "review_action": "SUPPORTED_CANDIDATE",
            "evidence": "TWO_EXCERPTS_AGREE",
            "flags": "",
            "artist": "Demo Artist",
            "title": "Demo Track",
            "duration_seconds": "0",
        }]

        entries = build_plan(rows, root.resolve())

        self.assertEqual(len(entries), 1)
        self.assertEqual(
            entries[0]["plan_status"],
            "READY_EXISTING_ARTIST",
        )
        self.assertEqual(
            entries[0]["source"],
            str(source.resolve()),
        )
        self.assertTrue(source.is_file())

    def test_demo_with_short_temp_path(self):
        alias = self.short_path(self.base)

        original_tempdir = tempfile.tempdir

        try:
            tempfile.tempdir = str(alias)
            self.assertTrue(run_demo(quiet=True))
        finally:
            tempfile.tempdir = original_tempdir


if __name__ == "__main__":
    unittest.main()
