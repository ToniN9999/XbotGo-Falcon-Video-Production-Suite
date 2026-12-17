from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from xbotgo.core.errors import ValidationError
from xbotgo.services.combined_highlights_service import CombinedHighlightsService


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
            result = service.export(source, "away", FakeCancel(), report)

            self.assertEqual(result.output_video, (match_root / f"Highlights - {source.stem}.mp4").resolve())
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

    def test_invalid_venue_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = self._write_config(root, root / "clips")
            service = CombinedHighlightsService(config, FakeMediaTools(root), engine=FakeCombinedEngine())
            with self.assertRaises(ValidationError):
                service.resolved_settings("neutral")


if __name__ == "__main__":
    unittest.main()
