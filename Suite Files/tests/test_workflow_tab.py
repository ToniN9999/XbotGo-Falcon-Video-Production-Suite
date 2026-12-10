import tempfile
import unittest
from pathlib import Path

from football_suite import workflow_output_paths, workflow_marker_clip_window


class WorkflowOutputPathTests(unittest.TestCase):
    def test_raw_files_recording_uses_match_root_for_final_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            match_root = Path(td) / "Waterbeach U10"
            raw_files = match_root / "Raw Files"
            video = raw_files / "Falcon recording.mp4"

            paths = workflow_output_paths(video, "Waterbeach U10 vs Example", {
                "output_folder": "Highlights Clips"
            })

            self.assertEqual(paths["match_root"], match_root)
            self.assertEqual(paths["clips_dir"], (raw_files / "Highlights Clips").resolve())
            self.assertEqual(paths["combined"], match_root / "Highlights - Waterbeach U10 vs Example.mp4")
            self.assertEqual(paths["full"], match_root / "Full Match - Waterbeach U10 vs Example.mp4")

    def test_absolute_highlights_folder_is_not_rebased(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video = root / "Raw Files" / "recording.mp4"
            clips = root / "Dedicated Clips"
            paths = workflow_output_paths(video, "Example Match", {"output_folder": str(clips)})
            self.assertEqual(paths["clips_dir"], clips)

    def test_parent_relative_clip_folder_matches_combined_export_location(self):
        with tempfile.TemporaryDirectory() as td:
            match_root = Path(td) / "Example Match"
            video = match_root / "Raw Files" / "recording.mp4"
            paths = workflow_output_paths(video, "Example Match", {
                "output_folder": "../Highlights Clips"
            })
            self.assertEqual(paths["clips_dir"], (match_root / "Highlights Clips").resolve())

    def test_empty_match_name_defaults_to_recording_stem(self):
        with tempfile.TemporaryDirectory() as td:
            video = Path(td) / "my-recording.mp4"
            paths = workflow_output_paths(video, "  ", {})
            self.assertEqual(paths["name"], "my-recording")
            self.assertEqual(paths["combined"].name, "Highlights - my-recording.mp4")

    def test_marker_clip_window_uses_saved_pre_and_post_lengths(self):
        start, length = workflow_marker_clip_window(120, 10, 3, 600)
        self.assertEqual(start, 110)
        self.assertEqual(length, 13)

    def test_marker_clip_window_clamps_to_start_and_end_of_video(self):
        self.assertEqual(workflow_marker_clip_window(4, 10, 3, 600), (0, 7))
        self.assertEqual(workflow_marker_clip_window(598, 10, 5, 600), (588, 12))

    def test_marker_clip_window_rejects_marker_outside_video(self):
        with self.assertRaises(ValueError):
            workflow_marker_clip_window(650, 10, 3, 600)

    def test_marker_clip_window_rejects_negative_padding(self):
        with self.assertRaises(ValueError):
            workflow_marker_clip_window(120, -1, 3, 600)


if __name__ == "__main__":
    unittest.main()
