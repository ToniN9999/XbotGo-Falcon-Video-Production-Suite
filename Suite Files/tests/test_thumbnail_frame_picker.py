from __future__ import annotations

import tempfile
import unittest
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

    def test_native_page_is_registered_and_uses_legacy_default_frame_time(self):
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
