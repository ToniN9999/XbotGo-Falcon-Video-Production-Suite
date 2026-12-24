from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from xbotgo.core.errors import ValidationError
from xbotgo.core.models import ClipJob, ClipPlan, MarkerEvent, MarkerReviewResult
from xbotgo.services.combined_highlights_service import CombinedHighlightsService, _ProgressPhase


class FakeMediaTools:
    def __init__(self, root: Path):
        self.tools = {}
        for name in ("ffmpeg", "ffprobe"):
            path = root / f"{name}.exe"
            path.write_bytes(b"tool")
            self.tools[name] = path

    def require(self, name: str) -> Path:
        return self.tools[name]


class FakeReport:
    def __init__(self):
        self.logs = []
        self.progress_updates = []

    def log(self, level, message):
        self.logs.append((level, message))

    def progress(self, *args, **kwargs):
        self.progress_updates.append((args, kwargs))


class FakeCancel:
    def is_set(self):
        return False

    def raise_if_cancelled(self):
        return None


class FakeCombinedEngine:
    class ExportCancelled(Exception):
        pass

    class ExportError(Exception):
        pass

    def __init__(self):
        self.kwargs = None
        self.settings = None
        self.clip_paths = None

    def export(self, clips_dir, output, settings, **kwargs):
        self.settings = dict(settings)
        self.kwargs = kwargs
        self.clip_paths = tuple(kwargs["clip_paths"])
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"combined video")
        kwargs["status"]("Rendering final video")
        kwargs["progress"](1.0, "Export complete")
        return output


class CombinedHighlightsServiceTests(unittest.TestCase):
    def _make_fixture(self, root: Path):
        match_root = root / "Match 01"
        raw_files = match_root / "Raw Files"
        clips_dir = raw_files / "Highlights Clips"
        raw_files.mkdir(parents=True)
        clips_dir.mkdir(parents=True)
        source = raw_files / "VID_20261212_100424_01_01.mp4"
        source.write_bytes(b"source")
        clips = [
            clips_dir / f"{source.stem}_highlight_{index:03d}_00h00m{index:02d}s.mp4"
            for index in (1, 2)
        ]
        for clip in clips:
            clip.write_bytes(b"clip")
        unrelated = clips_dir / "unrelated_match_highlight_001.mp4"
        unrelated.write_bytes(b"other match")
        manifest = {
            "source_video": str(source.resolve()),
            "clips": [
                {"output_path": str(clips[0].resolve()), "status": "created"},
                {"output_path": str(clips[1].resolve()), "status": "already_exists"},
                {"output_path": str(unrelated.resolve()), "status": "created"},
                {"output_path": str((clips_dir / "missing.mp4").resolve()), "status": "created"},
            ],
        }
        manifest_path = clips_dir / f"{source.stem}_highlights_manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return match_root, source, clips_dir, clips, unrelated

    def _write_config(self, root: Path, clips_dir: Path) -> Path:
        home_intro = root / "home_intro.mp4"
        home_squad = root / "home_squad.mp4"
        home_outro = root / "home_outro.mp4"
        away_intro = root / "away_intro.mp4"
        away_squad = root / "away_squad.mp4"
        away_outro = root / "away_outro.mp4"
        for path in (home_intro, home_squad, home_outro, away_intro, away_squad, away_outro):
            path.write_bytes(b"asset")
        payload = {
            "highlights": {"output_folder": str(clips_dir)},
            "combined_highlights": {
                "profiles": {
                    "home": {
                        "intro_1": str(home_intro),
                        "intro_2": str(home_squad),
                        "outro": str(home_outro),
                    },
                    "away": {
                        "intro_1": str(away_intro),
                        "intro_2": str(away_squad),
                        "outro": str(away_outro),
                    },
                },
                "transition": "Cross dissolve",
                "transition_seconds": 0.5,
                "music_enabled": False,
                "use_gpu_encoding": False,
            },
        }
        config_path = root / "football_suite_config.json"
        config_path.write_text(json.dumps(payload), encoding="utf-8")
        return config_path

    def test_manifest_filters_to_this_match_and_export_uses_selected_away_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            match_root, source, clips_dir, clips, unrelated = self._make_fixture(root)
            config = self._write_config(root, clips_dir)
            tools = FakeMediaTools(root)
            engine = FakeCombinedEngine()
            service = CombinedHighlightsService(config, tools, engine=engine)

            available = service.available_clips(source)
            self.assertEqual(available, tuple(path.resolve() for path in clips))
            self.assertNotIn(unrelated, available)

            report = FakeReport()
            result = service.export(
                source, "away", FakeCancel(), report, match_name="Waterbeach v Ely"
            )

            self.assertEqual(
                result.output_video,
                (match_root / "Highlights - Waterbeach v Ely.mp4").resolve(),
            )
            self.assertEqual(result.metadata["venue"], "away")
            self.assertEqual(result.metadata["clip_count"], 2)
            self.assertEqual(engine.clip_paths, tuple(path.resolve() for path in clips))
            self.assertEqual(engine.settings["intro_1"], str(root / "away_intro.mp4"))
            self.assertEqual(engine.settings["intro_2"], str(root / "away_squad.mp4"))
            self.assertEqual(engine.settings["outro"], str(root / "away_outro.mp4"))
            self.assertEqual(engine.kwargs["ffmpeg_path"], tools.tools["ffmpeg"])
            self.assertEqual(engine.kwargs["ffprobe_path"], tools.tools["ffprobe"])
            self.assertIsInstance(engine.kwargs["cancel_event"], FakeCancel)
            self.assertTrue(any("Away profile" in message for _, message in report.logs))
            self.assertEqual(report.progress_updates[-1][0][0], 1.0)
            self.assertTrue(result.verified)

    def test_output_path_uses_match_name_and_sanitises_windows_characters(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _match_root, source, clips_dir, _clips, _unrelated = self._make_fixture(root)
            config = self._write_config(root, clips_dir)
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=FakeCombinedEngine())

            output = service.output_path(source, 'Waterbeach: "A" / Ely?')

            self.assertEqual(
                output,
                (source.parent.parent / "Highlights - Waterbeach- -A- - Ely-.mp4").resolve(),
            )

    def test_manifest_for_different_source_is_not_used(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _match_root, source, clips_dir, _clips, _unrelated = self._make_fixture(root)
            manifest_path = clips_dir / f"{source.stem}_highlights_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["source_video"] = str((source.parent / "different.mp4").resolve())
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            config = self._write_config(root, clips_dir)
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=FakeCombinedEngine())
            self.assertEqual(service.available_clips(source), ())

    def _workflow_fakes(self, source: Path, clips: list[Path], clips_dir: Path):
        review = MarkerReviewResult(
            source_video=source.resolve(),
            duration_seconds=180.0,
            marker_file=source.parent / ".data" / f"{source.stem}.mark",
            track_file=source.parent / ".data" / f"{source.stem}.track",
            edits_file=source.parent / ".data" / f"{source.stem}.mark.edits.json",
            using_edited_markers=False,
            markers=(
                MarkerEvent("1", "click", 12.0),
                MarkerEvent("2", "click", 55.0),
            ),
        )

        class MarkerService:
            def __init__(self):
                self.load_calls = 0

            def load(self, _source):
                self.load_calls += 1
                return review

        class ClipService:
            def __init__(self):
                self.generate_calls = 0
                self.plan_calls = 0
                self.plan_result = ClipPlan(
                    source_video=source.resolve(),
                    output_directory=clips_dir.resolve(),
                    duration_seconds=180.0,
                    source_marker_count=2,
                    merged_marker_count=0,
                    jobs=tuple(
                        ClipJob(
                            start_seconds=float(index * 20),
                            end_seconds=float(index * 20 + 8),
                            output_path=clip.resolve(),
                            marker_ids=(str(index),),
                        )
                        for index, clip in enumerate(clips, start=1)
                    ),
                )

            def plan(self, _review, _settings):
                self.plan_calls += 1
                return self.plan_result

            def generate(self, _source, _cancel, report):
                self.generate_calls += 1
                clips_dir.mkdir(parents=True, exist_ok=True)
                for clip in clips:
                    clip.parent.mkdir(parents=True, exist_ok=True)
                    clip.write_bytes(b"generated clip")
                manifest_path = clips_dir / f"{source.stem}_highlights_manifest.json"
                manifest_path.write_text(
                    json.dumps({
                        "source_video": str(source.resolve()),
                        "clips": [
                            {"output_path": str(clip.resolve()), "status": "created"}
                            for clip in clips
                        ],
                    }),
                    encoding="utf-8",
                )
                report.progress(
                    1.0,
                    "Generating highlight clips",
                    "All individual clips generated.",
                    overall_fraction=1.0,
                )

        return MarkerService(), ClipService(), review

    def test_preflight_returns_a_clip_plan_for_the_page_to_display(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _match_root, source, clips_dir, _clips, _unrelated = self._make_fixture(root)
            config = self._write_config(root, clips_dir)
            service = CombinedHighlightsService(
                config, FakeMediaTools(root), engine=FakeCombinedEngine()
            )
            marker_service, clip_service, expected_review = self._workflow_fakes(
                source,
                [
                    clips_dir / f"{source.stem}_highlight_001_00h00m01s.mp4",
                    clips_dir / f"{source.stem}_highlight_002_00h00m02s.mp4",
                ],
                clips_dir,
            )
            report = FakeReport()

            prepared = service.prepare_workflow(
                source,
                marker_service,
                clip_service,
                {"before_seconds": 10, "after_seconds": 3},
                FakeCancel(),
                report,
            )

            self.assertIs(prepared.review, expected_review)
            self.assertEqual(len(prepared.plan.jobs), 2)
            self.assertEqual(marker_service.load_calls, 1)
            self.assertEqual(clip_service.plan_calls, 1)
            self.assertEqual(report.progress_updates[-1][0][1], "Planned clips ready")

            # The export worker can reuse the preflight result rather than
            # loading sidecars and calculating the same plan a second time.
            result = service.create_workflow(
                source,
                "home",
                marker_service,
                clip_service,
                {"before_seconds": 10, "after_seconds": 3},
                FakeCancel(),
                FakeReport(),
                prepared=prepared,
                match_name="Cup Final",
            )
            self.assertEqual(marker_service.load_calls, 1)
            self.assertEqual(clip_service.plan_calls, 1)
            self.assertFalse(result.generated_clips)
            self.assertEqual(result.export.metadata["clip_count"], 2)
            self.assertEqual(
                result.export.output_video,
                service.output_path(source, "Cup Final"),
            )

    def test_create_workflow_generates_all_missing_clips_then_exports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            match_root, source, clips_dir, clips, _unrelated = self._make_fixture(root)
            # Remove the manifest and clips to exercise the no-clips-yet path.
            for clip in clips:
                clip.unlink()
            (clips_dir / f"{source.stem}_highlights_manifest.json").unlink()
            config = self._write_config(root, clips_dir)
            engine = FakeCombinedEngine()
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=engine)
            marker_service, clip_service, review = self._workflow_fakes(source, clips, clips_dir)
            report = FakeReport()

            result = service.create_workflow(
                source,
                "away",
                marker_service,
                clip_service,
                {"before_seconds": 10, "after_seconds": 3},
                FakeCancel(),
                report,
            )

            self.assertEqual(clip_service.generate_calls, 1)
            self.assertTrue(result.generated_clips)
            self.assertIs(result.review, review)
            self.assertEqual(result.plan.jobs[0].output_path.resolve(), clips[0].resolve())
            self.assertEqual(result.export.output_video, (match_root / f"Highlights - {source.stem}.mp4").resolve())
            self.assertEqual(result.export.metadata["clip_count"], 2)
            self.assertEqual(engine.clip_paths, tuple(clip.resolve() for clip in clips))
            self.assertAlmostEqual(report.progress_updates[-1][1]["overall_fraction"], 1.0)

    def test_create_workflow_reuses_existing_complete_clip_set(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _match_root, source, clips_dir, clips, _unrelated = self._make_fixture(root)
            config = self._write_config(root, clips_dir)
            engine = FakeCombinedEngine()
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=engine)
            marker_service, clip_service, _review = self._workflow_fakes(source, clips, clips_dir)

            result = service.create_workflow(
                source,
                "home",
                marker_service,
                clip_service,
                {"before_seconds": 10, "after_seconds": 3},
                FakeCancel(),
                FakeReport(),
            )

            self.assertEqual(clip_service.generate_calls, 0)
            self.assertFalse(result.generated_clips)
            self.assertEqual(result.export.metadata["clip_count"], 2)
            self.assertEqual(engine.clip_paths, tuple(clip.resolve() for clip in clips))

    def test_create_workflow_generates_only_when_manifest_is_incomplete(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _match_root, source, clips_dir, clips, _unrelated = self._make_fixture(root)
            manifest_path = clips_dir / f"{source.stem}_highlights_manifest.json"
            manifest_path.write_text(
                json.dumps({
                    "source_video": str(source.resolve()),
                    "clips": [{"output_path": str(clips[0].resolve()), "status": "created"}],
                }),
                encoding="utf-8",
            )
            clips[1].unlink()
            config = self._write_config(root, clips_dir)
            engine = FakeCombinedEngine()
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=engine)
            marker_service, clip_service, _review = self._workflow_fakes(source, clips, clips_dir)

            result = service.create_workflow(
                source,
                "away",
                marker_service,
                clip_service,
                {"before_seconds": 10, "after_seconds": 3},
                FakeCancel(),
                FakeReport(),
            )

            self.assertEqual(clip_service.generate_calls, 1)
            self.assertTrue(result.generated_clips)
            self.assertEqual(result.export.metadata["clip_count"], 2)
            self.assertEqual(engine.clip_paths, tuple(clip.resolve() for clip in clips))

    def test_combined_export_eta_uses_phase_elapsed_not_total_workflow_elapsed(self):
        report = FakeReport()
        with patch(
            "xbotgo.services.combined_highlights_service.time.monotonic",
            side_effect=(100.0, 106.0),
        ):
            phase = _ProgressPhase(report, offset=0.72, scale=0.28)
            phase.progress(
                0.10,
                "Combined Highlights export",
                "Final render: 10%",
                overall_fraction=0.10,
            )

        _args, kwargs = report.progress_updates[0]
        self.assertAlmostEqual(kwargs["current_remaining_seconds"], 54.0)
        self.assertAlmostEqual(kwargs["current_elapsed_seconds"], 6.0)
        self.assertIsNone(kwargs["remaining_seconds"])
        self.assertAlmostEqual(kwargs["overall_fraction"], 0.748)
        self.assertIsNone(kwargs["elapsed_seconds"])

    def test_final_render_uses_smoothed_stage_eta_for_overall_remaining_time(self):
        report = FakeReport()
        with patch(
            "xbotgo.services.combined_highlights_service.time.monotonic",
            side_effect=(100.0, 106.0, 116.0),
        ):
            phase = _ProgressPhase(
                report, offset=0.72, scale=0.28, final_stage=True
            )
            phase.progress(
                0.10,
                "Combined Highlights export",
                "Final render: 10%",
                overall_fraction=0.10,
            )
            phase.progress(
                0.20,
                "Combined Highlights export",
                "Final render: 20%",
                overall_fraction=0.20,
            )

        first = report.progress_updates[0][1]
        second = report.progress_updates[1][1]
        self.assertAlmostEqual(first["current_remaining_seconds"], 54.0)
        self.assertAlmostEqual(first["remaining_seconds"], 54.0)
        self.assertAlmostEqual(second["current_remaining_seconds"], 57.6)
        self.assertAlmostEqual(second["remaining_seconds"], 57.6)

    def test_invalid_venue_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = self._write_config(root, root / "clips")
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=FakeCombinedEngine())
            with self.assertRaises(ValidationError):
                service.resolved_settings("neutral")



    def test_create_workflow_exports_only_the_selected_accepted_clip_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _match_root, source, clips_dir, clips, _unrelated = self._make_fixture(root)
            config = self._write_config(root, clips_dir)
            engine = FakeCombinedEngine()
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=engine)
            marker_service, clip_service, _review = self._workflow_fakes(source, clips, clips_dir)
            prepared = service.prepare_workflow(
                source, marker_service, clip_service, {"before_seconds": 10, "after_seconds": 3},
                FakeCancel(), FakeReport(),
            )
            result = service.create_workflow(
                source, "home", marker_service, clip_service,
                {"before_seconds": 10, "after_seconds": 3},
                FakeCancel(), FakeReport(),
                prepared=prepared,
                include_clip_paths=(clips[1],),
            )
            self.assertFalse(result.generated_clips)
            self.assertEqual(result.export.metadata["clip_count"], 1)
            self.assertEqual(engine.clip_paths, (clips[1].resolve(),))
            self.assertEqual(result.export.output_video, service.output_path(source))

if __name__ == "__main__":
    unittest.main()
