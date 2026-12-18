from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
                    MarkerEvent("2", "click", 40.0),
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
            self.assertAlmostEqual(plan.jobs[0].end_seconds, 43.0)
            self.assertEqual(plan.jobs[0].duration_seconds, 23.0)

    def test_generation_disables_console_output_and_uses_app_log_callback(self):
        class FakeGenerationEngine:
            class FalconHighlightsError(Exception):
                pass

            class HighlightsCancelled(Exception):
                pass

            def __init__(self):
                self.run_kwargs = None
                self.logged_messages = []

            def run(self, *_args, **kwargs):
                self.run_kwargs = kwargs
                kwargs["log_callback"]("Creating test clip")
                return 0

            def load_config(self, _path):
                return {"output_folder": "Highlights Clips"}

            @staticmethod
            def safe_stem(value):
                return value

        class FakeCancel:
            def raise_if_cancelled(self):
                return None

        class FakeReporter:
            def __init__(self):
                self.messages = []

            def progress(self, *args, **kwargs):
                return None

            def log(self, level, message):
                self.messages.append((level, message))

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video = root / "match.mp4"
            video.write_bytes(b"test")
            config = root / "config.json"
            config.write_text(json.dumps({"highlights": {"output_folder": "Highlights Clips"}}), encoding="utf-8")
            engine = FakeGenerationEngine()
            service = ClipService(config, FakeMediaTools(), engine=engine)
            reporter = FakeReporter()
            result = service.generate(video, FakeCancel(), reporter)

            self.assertFalse(engine.run_kwargs["console_output"])
            self.assertTrue(callable(engine.run_kwargs["log_callback"]))
            engine.run_kwargs["log_callback"]("Logged through application")
            self.assertEqual(reporter.messages[0], ("INFO", "Creating test clip"))
            self.assertIn("Highlight clip generation finished:", reporter.messages[1][1])
            self.assertEqual(reporter.messages[2], ("INFO", "Logged through application"))
            self.assertEqual(result.output_directory, (root / "Highlights Clips").resolve())

    def test_current_clip_elapsed_timer_resets_for_each_clip(self):
        class FakeGenerationEngine:
            class FalconHighlightsError(Exception):
                pass

            class HighlightsCancelled(Exception):
                pass

            def run(self, *_args, **kwargs):
                callback = kwargs["progress_callback"]
                callback(1, 2, 0.5, 0)
                callback(2, 2, 0.25, 1)
                return 0

            def load_config(self, _path):
                return {"output_folder": "Highlights Clips"}

            @staticmethod
            def safe_stem(value):
                return value

        class FakeCancel:
            def raise_if_cancelled(self):
                return None

        class FakeReporter:
            def __init__(self):
                self.progress_updates = []

            def progress(self, *args, **kwargs):
                self.progress_updates.append((args, kwargs))

            def log(self, _level, _message):
                return None

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            video = root / "match.mp4"
            video.write_bytes(b"test")
            config = root / "config.json"
            config.write_text(json.dumps({"highlights": {"output_folder": "Highlights Clips"}}), encoding="utf-8")
            reporter = FakeReporter()
            service = ClipService(
                config,
                FakeMediaTools(),
                engine=FakeGenerationEngine(),
            )
            with patch(
                "xbotgo.services.clip_service.time.monotonic",
                side_effect=(100.0, 100.5, 102.2),
            ):
                service.generate(video, FakeCancel(), reporter)

            self.assertEqual(
                [update[1]["current_elapsed_seconds"] for update in reporter.progress_updates],
                [0.5, 0.0],
            )
            self.assertAlmostEqual(reporter.progress_updates[1][1]["overall_fraction"], 0.625)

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
