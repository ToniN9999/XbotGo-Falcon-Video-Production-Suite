from __future__ import annotations

import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from PySide6.QtWidgets import QApplication

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.services.thumbnail_service import ThumbnailService
from xbotgo.ui.main_window import SuiteWindow
from xbotgo.workers.task_manager import TaskManager


class ThumbnailServiceValidationTests(unittest.TestCase):
    def test_source_requires_an_existing_mp4(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "match.mp4"
            source.write_bytes(b"fixture")
            self.assertEqual(ThumbnailService._validate_source(source), source.resolve())
            with self.assertRaises(Exception):
                ThumbnailService._validate_source(root / "missing.mp4")
            text_file = root / "match.mov"
            text_file.write_bytes(b"fixture")
            with self.assertRaises(Exception):
                ThumbnailService._validate_source(text_file)


    def test_probe_preview_and_jpg_generation_use_media_toolchain(self):
        class FakeTools:
            def require(self, name):
                return Path(name)

        class FakeCancel:
            def raise_if_cancelled(self):
                return None

        class FakeReport:
            def __init__(self):
                self.updates = []

            def progress(self, *args, **kwargs):
                self.updates.append((args, kwargs))

            def log(self, *args, **kwargs):
                return None

        class FakeProcess:
            def __init__(self, stdout=""):
                self.stdout_value = stdout
                self.returncode = 0

            def poll(self):
                return self.returncode

            def communicate(self, timeout=None):
                return self.stdout_value, ""

            def wait(self, timeout=None):
                return self.returncode

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "match.mp4"
            source.write_bytes(b"video fixture")
            commands = []

            def spawn(command, **kwargs):
                commands.append(command)
                if command[0] == "ffprobe":
                    return FakeProcess(
                        '{"format":{"duration":"120.5"},"streams":'
                        '[{"codec_type":"video","width":1920,"height":1080}]}'
                    )
                Path(command[-1]).write_bytes(b"image fixture")
                return FakeProcess()

            service = ThumbnailService(FakeTools())
            cancel = FakeCancel()
            report = FakeReport()
            with patch("xbotgo.services.thumbnail_service.subprocess.Popen", side_effect=spawn):
                info = service.probe_source(source, cancel, report)
                self.assertEqual(info["duration"], 120.5)
                self.assertEqual((info["width"], info["height"]), (1920, 1080))

                preview_one = service.preview_frame(source, 1.1, 120.5, cancel, report)
                preview_two = service.preview_frame(source, 2.2, 120.5, cancel, report)
                self.assertEqual(preview_one, b"image fixture")
                self.assertEqual(preview_two, b"image fixture")
                preview_paths = [Path(command[-1]) for command in commands if command[0] == "ffmpeg" and command[-1].endswith(".png")]
                self.assertEqual(len(preview_paths), 2)
                self.assertNotEqual(preview_paths[0], preview_paths[1])
                self.assertFalse(preview_paths[0].exists())
                self.assertFalse(preview_paths[1].exists())

                output = service.save_frame(source, 3.25, 120.5, cancel, report)
                self.assertEqual(output, source.with_suffix(".jpg").resolve())
                self.assertEqual(output.read_bytes(), b"image fixture")
                self.assertIn("-q:v", commands[-1])
                self.assertEqual(commands[-1][commands[-1].index("-q:v") + 1], "2")
                self.assertFalse(any(".tmp-" in str(path) for path in root.glob("*.jpg")))

    def test_frame_time_must_be_inside_video_duration(self):
        self.assertEqual(ThumbnailService._validate_time(1.125, 10.0), 1.125)
        for invalid in (-0.001, 10.0, 11.0, "not-a-time"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(Exception):
                    ThumbnailService._validate_time(invalid, 10.0)


class ThumbnailFramePickerPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_native_page_is_registered_and_persists_global_frame_time(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logging_manager = LoggingManager(root / "logs")
            logging_manager.configure()
            tasks = TaskManager()
            try:
                window = SuiteWindow(
                    config,
                    logging_manager,
                    root,
                    thumbnail_service=object(),
                    task_manager=tasks,
                )
                try:
                    self.assertIsNotNone(window.thumbnail_page)
                    self.assertIn("Thumbnail Frame Picker", window.page_widgets)
                    self.assertEqual(window.thumbnail_page.time_spin.value(), 1.1)
                    self.assertFalse(window.thumbnail_page.save_button.isEnabled())
                    self.assertFalse(hasattr(window.thumbnail_page, "load_button"))
                    self.assertEqual(window.thumbnail_page.preview_label.minimumHeight(), 380)
                    window.thumbnail_page._save_preferred_frame_time(1.375)
                    self.assertEqual(config.section("thumbnail")["frame_time_seconds"], 1.375)
                    reloaded = ConfigManager(root / "football_suite_config.json")
                    reloaded.load()
                    self.assertEqual(reloaded.section("thumbnail")["frame_time_seconds"], 1.375)
                    window.navigate("Thumbnail Frame Picker")
                    self.app.processEvents()
                    self.assertEqual(window.header_title.text(), "Thumbnail Frame Picker")
                    self.assertIs(
                        window.stack.currentWidget(),
                        window.page_widgets["Thumbnail Frame Picker"],
                    )
                finally:
                    window.close()
            finally:
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logging_manager.close()


if __name__ == "__main__":
    unittest.main()
