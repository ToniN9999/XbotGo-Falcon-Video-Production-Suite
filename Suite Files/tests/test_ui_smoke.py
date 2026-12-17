from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.ui.main_window import SuiteWindow


class QtShellSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_window_has_expected_navigation_and_no_legacy_launch_action(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logging_manager = LoggingManager(root / "logs")
            logging_manager.configure()
            self.addCleanup(logging_manager.close)
            window = SuiteWindow(config, logging_manager, root)

            self.assertEqual(len(window.nav_buttons), 8)
            self.assertIn("Match Workflow", window.page_widgets)
            self.assertIn("Camera Download", window.page_widgets)
            self.assertFalse(hasattr(window, "open_legacy_workspace"))
            window.navigate("Camera Download")
            self.assertEqual(window.header_title.text(), "Camera Download")
            window.close()

    def test_theme_preference_is_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logging_manager = LoggingManager(root / "logs")
            logging_manager.configure()
            window = SuiteWindow(config, logging_manager, root)

            window.set_theme("Dark")

            self.assertEqual(config.get("ui_theme"), "Dark")
            window.close()


if __name__ == "__main__":
    unittest.main()
