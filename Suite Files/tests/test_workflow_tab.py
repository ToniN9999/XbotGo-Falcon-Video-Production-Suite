import json
import tempfile
import unittest
from pathlib import Path

from football_suite import (
    workflow_output_paths,
    workflow_marker_clip_window,
    workflow_mousewheel_units,
    workflow_auto_full_match_enabled,
    workflow_scrollbar_needed,
    workflow_config_with_selection,
)
from falcon_highlights import previous_manifest_clip_paths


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

    def test_previous_manifest_clip_paths_are_limited_to_same_source_and_folder(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "Raw Files" / "recording.mp4"
            source.parent.mkdir()
            source.write_bytes(b"video")
            output_dir = root / "Highlights Clips"
            output_dir.mkdir()
            stale = output_dir / "recording_highlight_004_00h01m30s.mp4"
            stale.write_bytes(b"old clip")
            unrelated = output_dir / "unrelated.mp4"
            unrelated.write_bytes(b"other video")
            outside_dir = root / "Other Clips"
            outside_dir.mkdir()
            outside = outside_dir / "recording_highlight_005_00h02m00s.mp4"
            outside.write_bytes(b"external clip")
            manifest = output_dir / "recording_highlights_manifest.json"
            manifest.write_text(json.dumps({
                "source_video": str(source.resolve()),
                "clips": [
                    {"output_path": str(stale.resolve())},
                    {"output_path": str(unrelated.resolve())},
                    {"output_path": str(outside.resolve())},
                ],
            }), encoding="utf-8")

            owned = previous_manifest_clip_paths(manifest, source, output_dir)
            self.assertEqual(len(owned), 1)
            # Windows may resolve the same temporary directory through its long
            # user-profile name or its 8.3 alias. Compare filesystem identity,
            # not the case/spelling of the returned Path string.
            self.assertTrue(next(iter(owned)).samefile(stale))

            other_source = root / "different-recording.mp4"
            other_source.write_bytes(b"other")
            self.assertEqual(previous_manifest_clip_paths(manifest, other_source, output_dir), set())

    def test_mousewheel_positive_delta_scrolls_up(self):
        self.assertEqual(workflow_mousewheel_units(120), -1)
        self.assertEqual(workflow_mousewheel_units(240), -2)

    def test_mousewheel_negative_and_small_delta_scroll_down_or_up(self):
        self.assertEqual(workflow_mousewheel_units(-120), 1)
        self.assertEqual(workflow_mousewheel_units(1), -1)
        self.assertEqual(workflow_mousewheel_units(-1), 1)

    def test_mousewheel_zero_or_invalid_delta_does_not_scroll(self):
        self.assertEqual(workflow_mousewheel_units(0), 0)
        self.assertEqual(workflow_mousewheel_units(None), 0)

    def test_workflow_auto_full_match_is_disabled_by_default_and_for_combined_only(self):
        self.assertFalse(workflow_auto_full_match_enabled(None))
        self.assertFalse(workflow_auto_full_match_enabled("combined_only"))
        self.assertFalse(workflow_auto_full_match_enabled(""))

    def test_workflow_auto_full_match_is_enabled_only_for_explicit_mode(self):
        self.assertTrue(workflow_auto_full_match_enabled("combined_then_full"))
        self.assertTrue(workflow_auto_full_match_enabled(" Combined_Then_Full "))

    def test_workflow_scrollbar_is_hidden_when_content_fits_within_tolerance(self):
        self.assertFalse(workflow_scrollbar_needed(600, 600))
        self.assertFalse(workflow_scrollbar_needed(603, 600))
        self.assertTrue(workflow_scrollbar_needed(604, 600))

    def test_workflow_scrollbar_is_required_for_taller_content(self):
        self.assertTrue(workflow_scrollbar_needed(900, 600))
        self.assertFalse(workflow_scrollbar_needed(0, 600))
        self.assertFalse(workflow_scrollbar_needed(900, 0))

    def test_workflow_settings_save_does_not_remember_active_match_selection(self):
        original = {
            "workflow": {
                "source_video": "old.mp4",
                "match_name": "Old match",
                "after_combined": "combined_then_full",
                "custom_key": "keep me",
            },
            "full_match": {"audio_mode": "none", "video_base_name": "Old full name"},
            "highlights": {"before_seconds": 10},
            "camera_match_name": "Old camera folder",
            "video_base_name": "Old highlight name",
        }
        updated = workflow_config_with_selection(original)

        self.assertNotIn("source_video", updated["workflow"])
        self.assertNotIn("match_name", updated["workflow"])
        self.assertEqual(updated["workflow"]["after_combined"], "combined_then_full")
        self.assertEqual(updated["workflow"]["custom_key"], "keep me")
        self.assertEqual(updated["full_match"], original["full_match"])
        self.assertEqual(updated["highlights"], original["highlights"])
        self.assertNotIn("camera_match_name", updated)
        self.assertNotIn("video_base_name", updated)
        self.assertNotIn("video_base_name", updated["full_match"])

    def test_workflow_settings_save_commits_only_explicit_follow_on_choice(self):
        original = {"workflow": {"after_combined": "combined_only", "other": 123}}
        updated = workflow_config_with_selection(original, "combined_then_full")
        self.assertEqual(updated["workflow"]["after_combined"], "combined_then_full")
        self.assertEqual(updated["workflow"]["other"], 123)
        self.assertNotIn("source_video", updated["workflow"])
        self.assertNotIn("match_name", updated["workflow"])

    def test_workflow_settings_invalid_mode_falls_back_to_combined_only(self):
        updated = workflow_config_with_selection({"workflow": {}}, "unexpected")
        self.assertEqual(updated["workflow"]["after_combined"], "combined_only")


if __name__ == "__main__":
    unittest.main()
