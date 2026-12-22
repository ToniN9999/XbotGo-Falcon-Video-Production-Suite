from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication, QGridLayout, QFrame, QLabel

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
                self.assertIs(
                    window.page_widgets["Full Match Generation"].widget().findChild(FullMatchGenerationPage),
                    window.full_match_page,
                )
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
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            full_intro = root / "home-full-intro.mp4"
            full_intro.write_bytes(b"intro fixture")
            config.update_section("full_match", {
                "source_video": str(source),
                "profiles": {
                    "home": {"intro_1": str(full_intro)},
                    "away": {"intro_1": ""},
                },
            })
            config.update_section("combined_highlights", {
                "profiles": {
                    "home": {"intro_1": "highlight-intro.mp4", "intro_2": "squad.mp4", "outro": "outro.mp4"},
                    "away": {"intro_1": "", "intro_2": "", "outro": ""},
                }
            })
            config.update_section("workflow", {"match_name": ""})
            tasks = TaskManager()
            page = FullMatchGenerationPage(config, object(), tasks)
            try:
                page.show()
                self.app.processEvents()

                self.assertEqual(page.source_edit.text(), str(source))
                self.assertEqual(page.match_name_edit.text(), "match")
                self.assertIn("Full Match - match.mp4", page.output_values["video"].text())
                page.source_edit.setText(str(root / "different-match.mp4"))
                page._source_edited(str(root / "different-match.mp4"))
                self.assertIsNone(page._preflight)
                self.assertEqual(page.match_name_edit.text(), "different-match")
                self.assertIn("Full Match - different-match.mp4", page.output_values["video"].text())
                page.source_edit.setText(str(source))
                page._source_edited(str(source))
                page.match_name_edit.setText("Waterbeach v Ely")
                page._match_name_edited("Waterbeach v Ely")
                page._persist_match_name()
                self.assertEqual(config.section("workflow")["match_name"], "Waterbeach v Ely")
                self.assertIn("Full Match - Waterbeach v Ely.mp4", page.output_values["video"].text())
                self.assertEqual(page.generate_button.objectName(), "primaryButton")
                self.assertEqual(page.stop_button.objectName(), "secondaryButton")
                self.assertEqual(page.home_button.objectName(), "venueButton")
                self.assertEqual(page.away_button.objectName(), "venueButton")
                self.assertIn("Full Match Intro: home-full-intro.mp4", page.profile_status.text())
                self.assertIn("Squad Intro: squad.mp4", page.profile_status.text())
                self.assertIn("Outro: outro.mp4", page.profile_status.text())
                self.assertFalse(hasattr(page, "load_button"))
                source_description = " ".join(label.text() for label in page.source_card.findChildren(QLabel))
                self.assertIn("validated automatically when generation starts", source_description)
                self.assertIn("Full Match - Waterbeach v Ely.mp4", page.output_values["video"].text())

                heights = {
                    page.browse_source_button.height(),
                    page.home_button.height(),
                    page.away_button.height(),
                    page.generate_button.height(),
                    page.stop_button.height(),
                }
                self.assertEqual(len(heights), 1)
                self.assertGreaterEqual(next(iter(heights)), 36)
                self.assertEqual(page.source_card.height(), page.destination_card.height())
                self.assertLessEqual(page.source_card.height(), 150)
                self.assertEqual(
                    page.match_name_edit.sizePolicy().horizontalPolicy().name,
                    "Expanding",
                )
                self.assertEqual(page.findChild(QGridLayout, "destinationPreviewGrid").columnCount(), 3)
                self.assertIn("Remaining", page.current_elapsed_label.text())
                self.assertIn("Remaining", page.overall_elapsed_label.text())
                self.assertEqual(page.current_progress.maximum(), 1000)
                self.assertEqual(page.overall_progress.maximum(), 1000)
                self.assertTrue(page.generate_button.isEnabled())
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)

    def test_general_settings_has_two_cards_and_home_away_intro_profiles(self):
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
                settings = window.production_settings
                self.assertEqual(
                    len(settings.general_page.findChildren(QFrame, "card")),
                    3,
                )
                venue_cards = settings.general_page.findChildren(QFrame, "surfaceAlt")
                self.assertEqual(len(venue_cards), 2)
                for venue in ("home", "away"):
                    self.assertEqual(
                        set(settings.profile_edits[venue]),
                        {"intro_1", "intro_2", "outro"},
                    )
                    self.assertEqual(
                        set(settings.full_match_profile_edits[venue]),
                        {"intro_1"},
                    )
                    self.assertIs(
                        settings.full_match_profile_edits[venue]["intro_1"].parentWidget(),
                        settings.profile_edits[venue]["intro_1"].parentWidget(),
                    )
                    labels = [
                        label.text()
                        for label in venue_cards[0 if venue == "home" else 1].findChildren(QLabel)
                    ]
                    self.assertLess(labels.index("Highlight Intro"), labels.index("Full Match Intro"))
                    self.assertLess(labels.index("Full Match Intro"), labels.index("Squad Intro"))
                    self.assertLess(labels.index("Squad Intro"), labels.index("Outro"))
                self.assertEqual(
                    len(settings.full_match_page.findChildren(QFrame, "card")),
                    1,
                )
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logging_manager.close()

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
