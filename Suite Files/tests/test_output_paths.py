from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from xbotgo.core.output_paths import match_output_path, safe_match_name


class MatchOutputPathTests(unittest.TestCase):
    def test_highlights_and_full_match_use_consistent_match_folder_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "Match 01" / "Raw Files" / "Falcon Recording.mp4"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"fixture")

            self.assertEqual(
                match_output_path(source, "Highlights", "Waterbeach v Ely"),
                (root / "Match 01" / "Highlights - Waterbeach v Ely.mp4").resolve(),
            )
            self.assertEqual(
                match_output_path(source, "Full Match", "Waterbeach v Ely"),
                (root / "Match 01" / "Full Match - Waterbeach v Ely.mp4").resolve(),
            )

    def test_sources_outside_raw_files_use_the_source_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "Falcon Recording.mp4"
            source.write_bytes(b"fixture")
            self.assertEqual(
                match_output_path(source, "Highlights", "Final"),
                (root / "Highlights - Final.mp4").resolve(),
            )

    def test_blank_match_name_falls_back_to_source_stem(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "Falcon Recording.mp4"
            source.write_bytes(b"fixture")
            self.assertEqual(
                match_output_path(source, "Highlights", ""),
                source.with_name("Highlights - Falcon Recording.mp4").resolve(),
            )

    def test_invalid_windows_characters_are_sanitised(self):
        self.assertEqual(safe_match_name('Home: "A" / Away?'), "Home- -A- - Away-")
        self.assertEqual(safe_match_name("   "), "Match")


if __name__ == "__main__":
    unittest.main()
