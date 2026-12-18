from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.ui.main_window import SuiteWindow
from xbotgo.ui.pages.full_match_generation import FullMatchGenerationPage
from xbotgo.workers.task_manager import TaskManager


class FullMatchGenerationPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_full_match_page_is_registered_in_suite_navigation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logging_manager = LoggingManager(root / "logs")
            logging_manager.configure()
            tasks = TaskManager()
            window = SuiteWindow(
                config,
                logging_manager,
                root,
                full_match_service=object(),
                task_manager=tasks,
            )
            try:
                self.assertIsNotNone(window.full_match_page)
                self.assertIn("Full Match Generation", window.page_widgets)
                window.navigate("Full Match Generation")
                self.app.processEvents()
                self.assertEqual(window.header_title.text(), "Full Match Generation")
                self.assertIs(window.stack.currentWidget(), window.page_widgets["Full Match Generation"])
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logging_manager.close()

    def test_page_uses_highlight_generation_button_styles_and_common_dimensions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "match.mp4"
            source.write_bytes(b"source fixture")
            output = root / "match_Full_Match.mp4"

            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            config.update_section("full_match", {
                "source_video": str(source),
                "output_video": str(output),
            })
            config.update_section("workflow", {"match_name": ""})
            tasks = TaskManager()
            page = FullMatchGenerationPage(config, object(), tasks)
            try:
                page.show()
                self.app.processEvents()

                self.assertEqual(page.source_edit.text(), str(source))
                self.assertEqual(page.match_name_edit.text(), "match")
                self.assertIn("Full Match - match.mp4", page.output_status.text())
                page.source_edit.setText(str(root / "different-match.mp4"))
                page._source_edited(str(root / "different-match.mp4"))
                self.assertIsNone(page._preflight)
                self.assertEqual(page.match_name_edit.text(), "different-match")
                self.assertIn("Full Match - different-match.mp4", page.output_status.text())
                page.source_edit.setText(str(source))
                page._source_edited(str(source))
                page.match_name_edit.setText("Waterbeach v Ely")
                page._match_name_edited("Waterbeach v Ely")
                page._persist_match_name()
                self.assertEqual(config.section("workflow")["match_name"], "Waterbeach v Ely")
                self.assertIn("Full Match - Waterbeach v Ely.mp4", page.output_status.text())
                self.assertEqual(page.load_button.objectName(), "secondaryButton")
                self.assertEqual(page.generate_button.objectName(), "primaryButton")
                self.assertEqual(page.stop_button.objectName(), "secondaryButton")
                self.assertEqual(page.home_button.objectName(), "venueButton")
                self.assertEqual(page.away_button.objectName(), "venueButton")
                self.assertEqual(page.load_button.text(), "Validate Source")
                self.assertIn("FFprobe", page.load_button.toolTip())
                self.assertIn("Full Match - Waterbeach v Ely.mp4", page.output_status.text())

                heights = {
                    page.browse_source_button.height(),
                    page.home_button.height(),
                    page.away_button.height(),
                    page.load_button.height(),
                    page.generate_button.height(),
                    page.stop_button.height(),
                }
                self.assertEqual(len(heights), 1)
                self.assertGreaterEqual(next(iter(heights)), 36)
                self.assertEqual(page.source_card.height(), page.destination_card.height())
                self.assertIn("Remaining", page.current_elapsed_label.text())
                self.assertIn("Remaining", page.overall_elapsed_label.text())
                self.assertEqual(page.current_progress.maximum(), 1000)
                self.assertEqual(page.overall_progress.maximum(), 1000)
                self.assertFalse(page.generate_button.isEnabled())
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)

    def test_settings_changes_invalidate_the_prepared_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            tasks = TaskManager()
            page = FullMatchGenerationPage(config, object(), tasks)
            try:
                page._preflight = object()
                page.generate_button.setEnabled(True)
                page.invalidate_preflight()

                self.assertIsNone(page._preflight)
                self.assertFalse(page.generate_button.isEnabled())
                self.assertIn("settings changed", page.source_status.text().lower())
                self.assertIn("validate the source again", page.status_label.text().lower())
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)

    def test_page_uses_shared_home_away_venue_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            tasks = TaskManager()
            page = FullMatchGenerationPage(config, object(), tasks)
            try:
                page.set_active_venue("away")
                self.assertEqual(config.section("workflow")["venue"], "away")
                self.assertTrue(page.away_button.isChecked())
                self.assertFalse(page.home_button.isChecked())
                page.set_active_venue("home")
                self.assertEqual(config.section("workflow")["venue"], "home")
                self.assertTrue(page.home_button.isChecked())
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)


if __name__ == "__main__":
    unittest.main()
