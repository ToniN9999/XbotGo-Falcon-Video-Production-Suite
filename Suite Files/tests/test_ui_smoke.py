from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QLabel

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.ui.main_window import SuiteWindow, _asset_pixmap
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
                self.assertIn("Match Setup", window.nav_buttons)
                self.assertNotIn("Match Workflow", window.nav_buttons)
                self.assertIn("Camera Download", window.nav_buttons)
                self.assertIn("Highlight Generation", window.nav_buttons)
                self.assertIn("Full Match Generation", window.nav_buttons)
                self.assertIn("Thumbnail Frame Picker", window.nav_buttons)
                self.assertIn("Match Setup", window.page_widgets)
                self.assertNotIn("Match Workflow", window.page_widgets)
                self.assertIn("Camera Download", window.page_widgets)
                self.assertFalse(hasattr(window, "open_legacy_workspace"))
                window.navigate("Camera Download")
                self.assertEqual(window.header_title.text(), "Camera Download")
                self.assertIs(window.stack.currentWidget(), window.page_widgets["Camera Download"])
                self.assertEqual(
                    window.header_subtitle.text(),
                    "Connect to your Falcon, choose the recording and download its MP4 and sidecar files.",
                )
            finally:
                window.close()
                logging_manager.close()

    def test_match_setup_has_process_guide_and_start_button_without_stage_rail(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            window, _config, logging_manager = self._create_window(root)
            try:
                self.assertIn("Match Setup", window.page_widgets)
                self.assertEqual(len(window.process_step_cards), 4)
                self.assertEqual(window.start_production_button.text(), "Start Production Process")
                self.assertFalse(hasattr(window, "workflow_stage_nav"))
                self.assertFalse(hasattr(window, "workflow_stage_buttons"))
                self.assertNotIn("MATCH STAGES", [label.text() for label in window.findChildren(QLabel)])
                self.assertEqual(window.header_title.text(), "Match Setup")
                self.assertTrue(window.header_subtitle.text())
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

    def test_branding_assets_are_loaded_without_recolouring(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "logo-test.png"
            image = QImage(2, 1, QImage.Format.Format_ARGB32)
            original_colours = (QColor("#00C4F5"), QColor("#00E8C8"))
            image.setPixelColor(0, 0, original_colours[0])
            image.setPixelColor(1, 0, original_colours[1])
            self.assertTrue(image.save(str(path)))

            pixmap = _asset_pixmap(path, QSize(2, 1))
            rendered = pixmap.toImage()
            self.assertEqual(rendered.pixelColor(0, 0).rgb(), original_colours[0].rgb())
            self.assertEqual(rendered.pixelColor(1, 0).rgb(), original_colours[1].rgb())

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
