from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.ui.main_window import SuiteWindow, _normalise_brand_cyan
from xbotgo.application import _LogStream


class QtShellSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _create_window(self, root: Path):
        config = ConfigManager(root / "football_suite_config.json")
        config.load()
        logging_manager = LoggingManager(root / "logs")
        logging_manager.configure()
        window = SuiteWindow(config, logging_manager, root)
        return window, config, logging_manager

    def test_window_has_expected_navigation_and_no_legacy_launch_action(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            window, _config, logging_manager = self._create_window(root)
            try:
                self.assertEqual(len(window.nav_buttons), 8)
                self.assertIn("Match Workflow", window.page_widgets)
                self.assertIn("Camera Download", window.page_widgets)
                self.assertFalse(hasattr(window, "open_legacy_workspace"))
                window.navigate("Camera Download")
                self.assertEqual(window.header_title.text(), "Camera Download")
            finally:
                window.close()
                logging_manager.close()

    def test_both_migration_columns_use_the_same_compact_top_aligned_layout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            window, _config, logging_manager = self._create_window(root)
            try:
                self.assertEqual(len(window.migration_columns), 2)
                for column in window.migration_columns:
                    with self.subTest(column=column):
                        self.assertEqual(column.spacing(), 6)
                        self.assertTrue(column.alignment() & Qt.AlignmentFlag.AlignTop)
            finally:
                window.close()
                logging_manager.close()

    def test_application_console_stream_routes_lines_to_logger(self) -> None:
        class FakeLogger:
            def __init__(self):
                self.entries = []

            def log(self, level, message):
                self.entries.append((level, message))

        logger = FakeLogger()
        stream = _LogStream(logger, 20)
        stream.write("FFmpeg progress 25%\n")
        stream.write("Final status")
        stream.flush()
        self.assertEqual(logger.entries, [
            (20, "FFmpeg progress 25%"),
            (20, "Final status"),
        ])

    def test_wordmark_and_footer_logo_cyan_share_one_brand_hue(self) -> None:
        image = QImage(2, 1, QImage.Format.Format_ARGB32)
        image.setPixelColor(0, 0, QColor("#00C4F5"))
        image.setPixelColor(1, 0, QColor("#00E8C8"))

        normalised = _normalise_brand_cyan(image)
        first = normalised.pixelColor(0, 0)
        second = normalised.pixelColor(1, 0)

        self.assertEqual(first.hsvHue(), second.hsvHue())
        self.assertEqual(first.saturation(), 255)
        self.assertEqual(second.saturation(), 255)
        self.assertEqual(first.value(), QColor("#00C4F5").value())
        self.assertEqual(second.value(), QColor("#00E8C8").value())

    def test_theme_preference_is_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            window, config, logging_manager = self._create_window(root)
            try:
                window.set_theme("Dark")
                self.assertEqual(config.get("ui_theme"), "Dark")
            finally:
                window.close()
                logging_manager.close()


if __name__ == "__main__":
    unittest.main()
