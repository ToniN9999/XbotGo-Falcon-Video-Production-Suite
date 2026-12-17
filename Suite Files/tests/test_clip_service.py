from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import falcon_highlights
from xbotgo.core.models import MarkerEvent, MarkerReviewResult
from xbotgo.services.clip_service import ClipService


class FakeMediaTools:
    def resolve(self, tool: str):
        return None

    def require(self, tool: str):
        return Path("/fake/ffmpeg.exe")


class ClipServiceTests(unittest.TestCase):
    def test_plan_merges_marker_windows_and_uses_configured_output_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video = root / "match.mp4"
            video.write_bytes(b"test")
            config = root / "config.json"
            config.write_text(json.dumps({
                "highlights": {
                    "before_seconds": 10,
                    "after_seconds": 3,
                    "highlight_merge_gap_seconds": 8,
                    "output_folder": "Highlights Clips",
                    "marker_types": ["click"],
                    "require_track_file": False,
                }
            }), encoding="utf-8")
            review = MarkerReviewResult(
                source_video=video,
                duration_seconds=180,
                marker_file=root / ".data" / "match.mark",
                track_file=root / ".data" / "match.track",
                edits_file=root / ".data" / "match.mark.edits.json",
                using_edited_markers=False,
                markers=(
                    MarkerEvent("1", "click", 30.0),
                    MarkerEvent("2", "click", 45.0),
                    MarkerEvent("3", "click", 100.0),
                ),
            )
            service = ClipService(config, FakeMediaTools())
            plan = service.plan(review)
            self.assertEqual(len(plan.jobs), 2)
            self.assertEqual(plan.merged_marker_count, 1)
            self.assertEqual(plan.source_marker_count, 3)
            self.assertEqual(
                plan.output_directory,
                (root / "Highlights Clips").resolve(),
            )
            self.assertEqual(plan.jobs[0].marker_ids, ("1", "2"))
            self.assertAlmostEqual(plan.jobs[0].start_seconds, 20.0)
            self.assertAlmostEqual(plan.jobs[0].end_seconds, 48.0)
            self.assertEqual(plan.jobs[0].duration_seconds, 28.0)

    def test_rejects_negative_clip_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video = root / "match.mp4"
            video.write_bytes(b"test")
            config = root / "config.json"
            config.write_text(json.dumps({"highlights": {"before_seconds": -1}}), encoding="utf-8")
            review = MarkerReviewResult(
                source_video=video,
                duration_seconds=100,
                marker_file=root / ".data" / "match.mark",
                track_file=root / ".data" / "match.track",
                edits_file=root / ".data" / "match.mark.edits.json",
                using_edited_markers=False,
                markers=(MarkerEvent("1", "click", 30),),
            )
            service = ClipService(config, FakeMediaTools())
            from xbotgo.core.errors import ValidationError
            with self.assertRaises(ValidationError):
                service.plan(review)


if __name__ == "__main__":
    unittest.main()
