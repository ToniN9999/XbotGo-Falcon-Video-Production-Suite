from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.services.camera_service import CameraService
from xbotgo.ui.main_window import SuiteWindow
from xbotgo.ui.pages.camera_download import CameraDownloadPage
from xbotgo.workers.task_manager import TaskManager

from test_camera_service import FakeFalconEngine


class CameraDownloadPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_camera_page_is_native_and_has_expected_controls(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logger = LoggingManager(root / "logs")
            logger.configure()
            tasks = TaskManager()
            camera = CameraService(config.path, engine=FakeFalconEngine())
            window = SuiteWindow(
                config,
                logger,
                root,
                camera_service=camera,
                task_manager=tasks,
            )
            try:
                page = window.findChild(CameraDownloadPage)
                self.assertIsNotNone(page)
                self.assertEqual(len(window.nav_buttons), 8)
                self.assertTrue(page.search_button.isEnabled())
                self.assertFalse(page.stop_button.isEnabled())
                self.assertIn("Camera Download", window.page_widgets)
                self.assertFalse(hasattr(window, "open_legacy_workspace"))
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(2000)
                logger.close()


if __name__ == "__main__":
    unittest.main()
