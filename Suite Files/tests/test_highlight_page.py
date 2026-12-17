from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.infrastructure.media_toolchain import MediaToolchain
from xbotgo.services.clip_service import ClipService
from xbotgo.services.marker_service import MarkerService
from xbotgo.ui.main_window import SuiteWindow
from xbotgo.ui.pages.highlight_generation import HighlightGenerationPage
from xbotgo.workers.task_manager import TaskManager


class HighlightGenerationPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_native_highlight_page_is_registered_and_loads_saved_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            config.update_section("highlights", {
                "before_seconds": 12,
                "after_seconds": 4,
                "highlight_merge_gap_seconds": 6,
                "track_max_match_delta_seconds": 0.2,
                "output_folder": "Match Highlights",
                "include_start_marker": True,
                "require_track_file": False,
                "overwrite": False,
            })
            logging_manager = LoggingManager(root / "logs")
            logging_manager.configure()
            media_tools = MediaToolchain(root)
            markers = MarkerService(config.path, media_tools)
            clips = ClipService(config.path, media_tools)
            tasks = TaskManager()
            window = SuiteWindow(
                config,
                logging_manager,
                root,
                marker_service=markers,
                clip_service=clips,
                task_manager=tasks,
            )
            try:
                page = window.findChild(HighlightGenerationPage)
                self.assertIsNotNone(page)
                self.assertIn("Highlight Generation", window.page_widgets)
                self.assertEqual(page.before_spin.value(), 12)
                self.assertEqual(page.after_spin.value(), 4)
                self.assertEqual(page.merge_spin.value(), 6)
                self.assertAlmostEqual(page.track_spin.value(), 0.2)
                self.assertEqual(page.output_edit.text(), "Match Highlights")
                self.assertTrue(page.include_start_check.isChecked())
                self.assertFalse(page.require_track_check.isChecked())
                self.assertTrue(page.load_button.isEnabled())
                self.assertFalse(page.generate_button.isEnabled())
                self.assertEqual(page.plan_table.rowCount(), 0)
                window.navigate("Highlight Generation")
                self.assertEqual(window.header_title.text(), "Highlight Generation")
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(2000)
                logging_manager.close()


if __name__ == "__main__":
    unittest.main()
