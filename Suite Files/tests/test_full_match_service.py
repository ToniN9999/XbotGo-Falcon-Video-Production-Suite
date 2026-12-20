from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from xbotgo.core.errors import TaskCancelled, ValidationError
from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.services.full_match_service import FullMatchService


class FakeCancel:
    def __init__(self):
        self.cancelled = False

    def raise_if_cancelled(self):
        if self.cancelled:
            raise TaskCancelled("cancelled")

    def is_set(self):
        return self.cancelled


class FakeReport:
    def __init__(self):
        self.progress_updates = []
        self.logs = []

    def progress(self, *args, **kwargs):
        self.progress_updates.append((args, kwargs))

    def log(self, level, message):
        self.logs.append((level, message))


class FakeMediaTools:
    def require(self, name):
        return Path(f"/fake/{name}")


class FakeFullMatchEngine:
    class FullMatchExportCancelled(RuntimeError):
        pass

    def __init__(self):
        self.profiles = {}
        self.export_calls = []

    def _probe(self, path):
        path = Path(path)
        return self.profiles.get(
            path,
            {
                "width": 3840,
                "height": 2160,
                "fps": 30.0,
                "duration": 120.0,
                "has_audio": True,
                "codec": "hevc",
            },
        )

    def export(self, source, output, settings, progress=None, status=None, log=None, cancel_event=None):
        self.export_calls.append({
            "source": Path(source),
            "output": Path(output),
            "settings": dict(settings),
            "cancel_event": cancel_event,
        })
        if status:
            status("Preparing Full Match test export.")
        if progress:
            progress(0.25, "Preparing graphics", 5.0, 15.0, "Preparing graphic 1.")
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(b"test full match mp4")
        Path(output).with_suffix(".jpg").write_bytes(b"test thumbnail")
        if progress:
            progress(1.0, "Full Match complete", 20.0, 0.0, "Verified output.")
        return Path(output)


class FullMatchServiceTests(unittest.TestCase):
    def _make_service(self, root: Path, *, source_has_audio=True, audio_mode="none", music_file=""):
        config = ConfigManager(root / "football_suite_config.json")
        config.load()
        source = root / "match.mp4"
        source.write_bytes(b"source fixture")
        intro = root / "full-match-intro.mp4"
        intro.write_bytes(b"full match intro fixture")
        highlight_intro = root / "highlight-intro.mp4"
        highlight_intro.write_bytes(b"highlight intro fixture")
        squad = root / "squad-intro.mp4"
        squad.write_bytes(b"squad fixture")
        outro = root / "outro.mp4"
        outro.write_bytes(b"outro fixture")
        engine = FakeFullMatchEngine()
        engine.profiles[source.resolve()] = {
            "width": 3840,
            "height": 2160,
            "fps": 30.0,
            "duration": 120.0,
            "has_audio": source_has_audio,
            "codec": "hevc",
        }
        engine.profiles[intro.resolve()] = {
            "width": 1920, "height": 1080, "fps": 30.0,
            "duration": 5.0, "has_audio": False, "codec": "h264",
        }
        engine.profiles[squad.resolve()] = {
            "width": 1920, "height": 1080, "fps": 30.0,
            "duration": 4.0, "has_audio": False, "codec": "h264",
        }
        engine.profiles[outro.resolve()] = {
            "width": 1920, "height": 1080, "fps": 30.0,
            "duration": 6.0, "has_audio": False, "codec": "h264",
        }
        config.update_section("combined_highlights", {
            "profiles": {
                "home": {
                    "intro_1": str(highlight_intro),
                    "intro_2": str(squad),
                    "outro": str(outro),
                },
                "away": {
                    "intro_1": "away-highlight-intro.mp4",
                    "intro_2": "",
                    "outro": "",
                },
            },
        })
        config.update_section("full_match", {
            "profiles": {
                "home": {"intro_1": str(intro)},
                "away": {"intro_1": ""},
            },
            "audio_mode": audio_mode,
            "music_file": music_file,
            "export_mode": "youtube_optimised",
            "youtube_bitrate_kbps": 27700,
            "thumbnail_time_seconds": 1.1,
        })
        service = FullMatchService(config, FakeMediaTools(), engine=engine)
        return service, config, engine, source, intro, squad, outro

    def test_output_path_uses_shared_match_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, _engine, source, *_ = self._make_service(root)
            self.assertEqual(
                service.output_path(source, "Waterbeach v Ely"),
                (root / "Full Match - Waterbeach v Ely.mp4").resolve(),
            )

    def test_preflight_resolves_home_graphics_and_validates_source_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, _engine, source, intro, squad, outro = self._make_service(root)
            report = FakeReport()

            prepared = service.prepare_source(source, "home", FakeCancel(), report)

            self.assertEqual(prepared.source_video, source.resolve())
            self.assertEqual(prepared.venue, "home")
            self.assertEqual((prepared.width, prepared.height), (3840, 2160))
            self.assertEqual(prepared.video_codec, "hevc")
            self.assertTrue(prepared.has_audio)
            self.assertEqual(prepared.graphics, (intro.resolve(), squad.resolve(), outro.resolve()))
            self.assertAlmostEqual(prepared.duration_seconds, 120.0)
            self.assertAlmostEqual(prepared.total_duration_seconds, 135.0)
            self.assertEqual(prepared.settings["intro_1"], str(intro))
            self.assertEqual(prepared.settings["intro_2"], str(squad))
            self.assertEqual(prepared.settings["outro"], str(outro))
            self.assertNotEqual(prepared.settings["intro_1"], str(root / "highlight-intro.mp4"))
            self.assertEqual(
                prepared.graphics,
                (intro.resolve(), squad.resolve(), outro.resolve()),
            )
            self.assertEqual(report.progress_updates[-1][0][1], "Full Match source ready")

    def test_preflight_uses_selected_away_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, _engine, source, _intro, _squad, _outro = self._make_service(root)

            prepared = service.prepare_source(source, "away", FakeCancel(), FakeReport())

            self.assertEqual(prepared.venue, "away")
            self.assertEqual(prepared.graphics, ())
            self.assertEqual(prepared.settings["intro_1"], "")
            self.assertEqual(prepared.total_duration_seconds, 120.0)

    def test_original_audio_is_rejected_when_source_has_no_audio(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, _engine, source, *_ = self._make_service(
                root, source_has_audio=False, audio_mode="original"
            )
            with self.assertRaisesRegex(ValidationError, "no audio stream"):
                service.prepare_source(source, "home", FakeCancel(), FakeReport())

    def test_original_quality_rejects_unsupported_source_video_codec(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, config, engine, source, *_ = self._make_service(root)
            config.update_section("full_match", {"export_mode": "original"})
            engine.profiles[source.resolve()]["codec"] = "av1"

            with self.assertRaisesRegex(ValidationError, "cannot safely preserve"):
                service.prepare_source(source, "home", FakeCancel(), FakeReport())

    def test_background_audio_requires_an_existing_music_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, _engine, source, *_ = self._make_service(
                root, audio_mode="background", music_file=str(root / "missing.mp3")
            )
            with self.assertRaisesRegex(ValidationError, "background music"):
                service.prepare_source(source, "home", FakeCancel(), FakeReport())

    def test_export_returns_verified_mp4_and_jpg_and_forwards_progress(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, engine, source, *_ = self._make_service(root)
            cancel = FakeCancel()
            report = FakeReport()
            prepared = service.prepare_source(source, "home", cancel, FakeReport())
            output = root / "exports" / "match_full_match.mp4"

            result = service.export(prepared, output, cancel, report)

            self.assertEqual(result.output_video, output.resolve())
            self.assertEqual(result.thumbnail, output.resolve().with_suffix(".jpg"))
            self.assertEqual(result.duration_seconds, 120.0)
            self.assertTrue(output.resolve().is_file())
            self.assertTrue(result.thumbnail.is_file())
            self.assertEqual(engine.export_calls[0]["cancel_event"], cancel)
            self.assertEqual(engine.export_calls[0]["settings"]["intro_1"], prepared.settings["intro_1"])
            self.assertEqual(report.progress_updates[0][0][1], "Full Match export")
            self.assertEqual(report.progress_updates[-1][0][1], "Full Match export complete")

    def test_export_log_callback_accepts_single_argument_engine_messages(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, engine, source, *_ = self._make_service(root)
            prepared = service.prepare_source(source, "home", FakeCancel(), FakeReport())
            captured = {}
            original_export = engine.export

            def export_with_log_callback(source, output, settings, progress=None, status=None, log=None, cancel_event=None):
                log("Single argument diagnostic")
                return original_export(source, output, settings, progress, status, log, cancel_event)

            engine.export = export_with_log_callback
            report = FakeReport()
            service.export(prepared, root / "result.mp4", FakeCancel(), report)
            self.assertIn(("INFO", "Single argument diagnostic"), report.logs)

    def test_export_does_not_replace_existing_output_without_approval(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            service, _config, engine, source, *_ = self._make_service(root)
            prepared = service.prepare_source(source, "home", FakeCancel(), FakeReport())
            output = root / "existing.mp4"
            output.write_bytes(b"keep this file")

            with self.assertRaisesRegex(ValidationError, "already exists"):
                service.export(prepared, output, FakeCancel(), FakeReport())

            self.assertEqual(output.read_bytes(), b"keep this file")
            self.assertEqual(engine.export_calls, [])


if __name__ == "__main__":
    unittest.main()
