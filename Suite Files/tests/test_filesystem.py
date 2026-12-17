from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from xbotgo.core.errors import ValidationError
from xbotgo.infrastructure.filesystem import (
    clips_output_directory, combined_output_paths, full_match_output_paths,
    match_root_for_source, safe_filename,
)


class FilesystemTests(unittest.TestCase):
    def test_filename_removes_windows_invalid_characters(self) -> None:
        self.assertEqual(safe_filename('Final: Match/Week 2?*'), "Final_ Match_Week 2__")
        self.assertEqual(safe_filename("CON"), "_CON")
        self.assertEqual(safe_filename("..."), "Untitled")

    def test_raw_files_source_uses_match_folder_as_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "Match A" / "Raw Files" / "recording.mp4"
            self.assertEqual(match_root_for_source(source), source.parent.parent.resolve())

    def test_combined_and_full_match_output_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "Raw Files" / "match.mp4"
            combined, combined_jpg = combined_output_paths(source, "Magpies v United")
            full, full_jpg = full_match_output_paths(source, "Magpies v United")
            self.assertEqual(combined.name, "Highlights - Magpies v United.mp4")
            self.assertEqual(combined_jpg.suffix, ".jpg")
            self.assertEqual(full.name, "Full Match - Magpies v United.mp4")
            self.assertEqual(full_jpg.suffix, ".jpg")
            self.assertEqual(combined.parent, source.parent.parent.resolve())

    def test_relative_clips_folder_cannot_escape_source_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "Raw Files" / "match.mp4"
            with self.assertRaises(ValidationError):
                clips_output_directory(source, "../outside")


if __name__ == "__main__":
    unittest.main()
