from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import falcon_highlights as highlights
from xbotgo.core.errors import ValidationError
from xbotgo.services.marker_service import MarkerService


class FakeMediaTools:
    def resolve(self, tool: str):
        return None

    def require(self, tool: str):
        raise AssertionError(f"{tool} should not be required by marker review tests")


class MarkerServiceTests(unittest.TestCase):
    def _fixture(self, root: Path):
        video = root / "match.mp4"
        video.write_bytes(b"not a real media file; .vdata supplies the duration")
        data = root / ".data"
        data.mkdir()
        mark = data / "match.mark"
        original = [
            {"type": "click", "time": 12.5},
            {"type": "click", "time": 42.0},
            {"type": "click", "time": 90.0},
        ]
        mark.write_text(json.dumps(original), encoding="utf-8")
        (data / "match.vdata").write_text(json.dumps({"duration": 120}), encoding="utf-8")
        config = root / "football_suite_config.json"
        config.write_text(json.dumps({
            "highlights": {
                "marker_types": ["click"],
                "require_track_file": False,
                "include_start_marker": False,
            }
        }), encoding="utf-8")
        return video, mark, config, original

    def test_save_keeps_original_and_reload_uses_edited_overlay(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video, mark, config, original = self._fixture(root)
            service = MarkerService(config, FakeMediaTools())
            review = service.load(video)
            self.assertFalse(review.using_edited_markers)
            self.assertEqual([event.timestamp_seconds for event in review.markers], [12.5, 42.0, 90.0])

            edited = list(review.markers)
            edited[0] = type(edited[0])(
                marker_id=edited[0].marker_id,
                marker_type=edited[0].marker_type,
                timestamp_seconds=14.25,
            )
            saved = service.save_edits(video, edited)
            self.assertTrue(saved.using_edited_markers)
            self.assertTrue(saved.edits_file.is_file())
            self.assertEqual([event.timestamp_seconds for event in saved.markers], [14.25, 42.0, 90.0])
            self.assertEqual(json.loads(mark.read_text(encoding="utf-8")), original)

            reopened = service.load(video)
            self.assertTrue(reopened.using_edited_markers)
            self.assertEqual(reopened.markers[0].timestamp_seconds, 14.25)

    def test_restore_original_deletes_overlay_and_reloads_camera_markers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video, mark, config, original = self._fixture(root)
            service = MarkerService(config, FakeMediaTools())
            review = service.load(video)
            changed = list(review.markers)
            changed[0] = type(changed[0])(
                marker_id=changed[0].marker_id,
                marker_type=changed[0].marker_type,
                timestamp_seconds=14.25,
            )
            saved = service.save_edits(video, changed)
            edits_file = saved.edits_file
            self.assertTrue(edits_file.exists())

            restored = service.restore_original(video)
            self.assertFalse(edits_file.exists())
            self.assertFalse(restored.using_edited_markers)
            self.assertEqual(
                [event.timestamp_seconds for event in restored.markers],
                [item["time"] for item in original],
            )
            self.assertEqual(json.loads(mark.read_text(encoding="utf-8")), original)

    def test_empty_edits_are_rejected_without_changing_saved_overlay(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video, mark, config, _original = self._fixture(root)
            service = MarkerService(config, FakeMediaTools())
            review = service.load(video)
            saved = service.save_edits(video, review.markers)
            previous = saved.edits_file.read_text(encoding="utf-8")
            with self.assertRaises(ValidationError):
                service.save_edits(video, [])
            self.assertEqual(saved.edits_file.read_text(encoding="utf-8"), previous)

    def test_failed_track_validation_rolls_back_previous_edit_overlay(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video, mark, config, original = self._fixture(root)
            data_dir = root / ".data"
            track = data_dir / "match.track"
            track.write_text(
                "UTC00:00:00.000 fps30 Frame0\n"
                "UTC00:00:12.500 fps30 Frame375\n"
                "UTC00:00:14.000 fps30 Frame420\n"
                "UTC00:00:42.000 fps30 Frame1260\n"
                "UTC00:01:30.000 fps30 Frame2700\n",
                encoding="utf-8",
            )
            data = json.loads(config.read_text(encoding="utf-8"))
            data["highlights"]["require_track_file"] = True
            data["highlights"]["track_max_match_delta_seconds"] = 0.01
            config.write_text(json.dumps(data), encoding="utf-8")
            service = MarkerService(config, FakeMediaTools())
            initial = service.load(video)
            self.assertEqual(initial.markers[0].track_match.frame, 375)

            edited = list(initial.markers)
            edited[0] = type(edited[0])(
                marker_id=edited[0].marker_id,
                marker_type=edited[0].marker_type,
                timestamp_seconds=14.0,
            )
            saved = service.save_edits(video, edited)
            original_overlay = saved.edits_file.read_bytes()

            invalid = list(saved.markers)
            invalid[0] = type(invalid[0])(
                marker_id=invalid[0].marker_id,
                marker_type=invalid[0].marker_type,
                timestamp_seconds=14.1,
            )
            with self.assertRaises(highlights.FalconHighlightsError):
                service.save_edits(video, invalid)
            self.assertEqual(saved.edits_file.read_bytes(), original_overlay)
            self.assertEqual(service.load(video).markers[0].timestamp_seconds, 14.0)
            self.assertEqual(json.loads(mark.read_text(encoding="utf-8")), original)

    def test_require_track_file_is_enforced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video, _mark, config, _original = self._fixture(root)
            data = json.loads(config.read_text(encoding="utf-8"))
            data["highlights"]["require_track_file"] = True
            config.write_text(json.dumps(data), encoding="utf-8")
            service = MarkerService(config, FakeMediaTools())
            with self.assertRaises(highlights.FalconHighlightsError):
                service.load(video)


if __name__ == "__main__":
    unittest.main()
