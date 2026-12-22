from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout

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
                self.assertIn("Match Workflow", window.nav_buttons)
                self.assertIn("Camera Download", window.nav_buttons)
                self.assertIn("Highlight Generation", window.nav_buttons)
                self.assertIn("Full Match Generation", window.nav_buttons)
                self.assertIn("Thumbnail Frame Picker", window.nav_buttons)
                self.assertIn("Match Workflow", window.page_widgets)
                self.assertIn("Camera Download", window.page_widgets)
                self.assertFalse(hasattr(window, "open_legacy_workspace"))
                window.navigate("Camera Download")
                self.assertEqual(window.header_title.text(), "Match Workflow")
                self.assertEqual(window.workflow_stage_stack.currentIndex(), 1)
                self.assertEqual(window.stack.currentWidget(), window.page_widgets["Match Workflow"])
                self.assertEqual(len(window.workflow_stage_pages), 4)
                self.assertIs(window.stack.currentWidget(), window.page_widgets["Match Workflow"])
            finally:
                window.close()
                logging_manager.close()

    def test_match_workflow_exposes_four_consolidated_stages_in_left_rail(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            window, _config, logging_manager = self._create_window(root)
            try:
                workflow = window.page_widgets["Match Workflow"]
                stage_labels = [name for name, _description in window.workflow_stage_pages]
                self.assertEqual(
                    stage_labels,
                    [
                        "Match Setup", "Camera Download",
                        "Highlight Generation", "Full Match",
                    ],
                )
                self.assertIsInstance(window.workflow_stage_nav.layout(), QVBoxLayout)
                self.assertEqual(len(window.workflow_stage_buttons), 4)
                self.assertEqual(window.workflow_stage_nav.layout().itemAt(5).spacerItem() is not None, True)
                self.assertEqual(window.workflow_stage_buttons[1].text(), "02 Camera Download")
                self.assertEqual(window.workflow_stage_buttons[2].text(), "03 Highlight Generation")
                self.assertEqual(window.workflow_stage_buttons[3].text(), "04 Full Match")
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
