from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QDialog, QFrame, QLabel, QPushButton, QGridLayout, QHBoxLayout
from PySide6.QtTest import QTest

from xbotgo.core.models import (
    ClipJob,
    ClipPlan,
    CombinedWorkflowPlan,
    MarkerEvent,
    MarkerReviewResult,
)
from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.infrastructure.media_toolchain import MediaToolchain
from xbotgo.services.camera_service import CameraService
from xbotgo.services.clip_service import ClipService
from xbotgo.services.marker_service import MarkerService
from xbotgo.ui.main_window import SuiteWindow
from xbotgo.ui.pages.camera_download import CameraDownloadPage
from xbotgo.ui.pages.highlight_generation import HighlightGenerationPage, MarkerEditorDialog
from xbotgo.ui.dialogs import ThemedMessageDialog
from match_workflow import StageCompletionDialog
from xbotgo.ui.pages.production_settings import ProductionSettingsWidget
from test_camera_service import FakeFalconEngine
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
            source = root / "source-recording.mp4"
            source.write_bytes(b"source fixture")
            config.update_section("full_match", {"source_video": str(source)})
            config.set_value("team_name", "Waterbeach")
            config.set_value("match_base_folder", str(root / "Matches"))
            config.update_section("workflow", {
                "match_name": "Waterbeach vs Ely",
                "opponent_name": "Ely",
                "venue": "home",
            })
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
            camera = CameraService(config.path, engine=FakeFalconEngine())
            tasks = TaskManager()
            window = SuiteWindow(
                config,
                logging_manager,
                root,
                camera_service=camera,
                marker_service=markers,
                clip_service=clips,
                full_match_service=object(),
                task_manager=tasks,
            )
            try:
                page = window.findChild(HighlightGenerationPage)
                camera_page = window.findChild(CameraDownloadPage)
                self.assertIsNotNone(page)
                self.assertIsNotNone(camera_page)
                self.assertIs(window.page_widgets["Highlight Generation"].widget().findChild(HighlightGenerationPage), page)
                camera_page.destination_edit.setText(str(root / "Match Folder"))
                self.assertEqual(
                    camera_page._raw_files_destination(),
                    root / "Match Folder" / "Raw Files",
                )
                self.assertIsNotNone(window.full_match_page)
                self.assertIsNotNone(window.production_settings)
                self.assertIsInstance(window.production_settings, ProductionSettingsWidget)
                window.show()
                window.navigate("Camera Download")
                self.app.processEvents()
                camera_button_height = camera_page.search_button.height()
                self.assertEqual(camera_page.browse_button.height(), camera_button_height)
                window.navigate("Highlight Generation")
                self.app.processEvents()
                self.assertEqual(page.load_button.height(), camera_button_height)
                self.assertGreaterEqual(camera_button_height, 36)
                self.assertEqual(page.browse_button.height(), camera_button_height)
                self.assertEqual(page.edit_button.height(), camera_button_height)
                self.assertEqual(page.preview_button.height(), camera_button_height)
                self.assertEqual(page.generate_button.height(), camera_button_height)
                self.assertEqual(page.combined_button.height(), camera_button_height)
                self.assertEqual(page.plan_table.height(), 352)
                self.assertEqual(page.plan_table.columnWidth(0), 84)
                self.assertTrue(page.plan_summary.wordWrap())
                self.assertEqual(
                    page.plan_table.horizontalHeader().sectionResizeMode(1),
                    page.plan_table.horizontalHeader().ResizeMode.Stretch,
                )
                self.assertEqual(page.plan_empty_state.height(), page.plan_table.height())
                self.assertEqual(page.plan_table.horizontalHeader().height(), 48)
                self.assertIn("\n", page.plan_table.horizontalHeaderItem(0).text())
                self.assertIn("\n", page.plan_table.horizontalHeaderItem(4).text())
                self.assertIn("\n", page.plan_table.horizontalHeaderItem(5).text())
                self.assertEqual(
                    page.plan_table.horizontalScrollBarPolicy(),
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
                )
                self.assertTrue(page.plan_table.isHidden())
                self.assertFalse(page.plan_empty_state.isHidden())
                self.assertTrue(page.individual_review_row_widget.isHidden())
                self.assertEqual(page.plan_empty_title.text(), "No Planned Clips Yet")
                self.assertEqual(
                    [page.plan_table.horizontalHeaderItem(i).text() for i in range(7)],
                    ["Marker\nNo.", "Clip", "Start", "End", "Markers\nMerged", "File\nStatus", "Review"],
                )
                self.assertEqual(page.match_name_edit.text(), "Waterbeach vs Ely")
                self.assertEqual(page.destination_values["video"].text(), "Highlights - Waterbeach vs Ely.mp4")
                self.assertEqual(page.destination_values["thumbnail"].text(), "Highlights - Waterbeach vs Ely.jpg")
                self.assertIn("Full Match - Waterbeach vs Ely.mp4", window.full_match_page.output_values["video"].text())
                page.match_name_edit.setText("Cup Final")
                page._match_name_edited("Cup Final")
                self.assertEqual(window.full_match_page.match_name_edit.text(), "Cup Final")
                window.full_match_page.match_name_edit.setText("Trophy Final")
                window.full_match_page._match_name_edited("Trophy Final")
                self.assertEqual(page.match_name_edit.text(), "Trophy Final")
                page.match_name_edit.setText("Waterbeach vs Ely")
                page._match_name_edited("Waterbeach vs Ely")
                self.assertEqual(window.full_match_page.match_name_edit.text(), "Waterbeach vs Ely")
                page._persist_match_name()
                self.assertEqual(page.source_card.height(), page.destination_card.height())
                self.assertLessEqual(page.source_card.height(), 150)
                self.assertGreater(page.match_name_edit.maximumWidth(), 240)
                self.assertEqual(
                    [window.production_settings.tabs.tabText(i) for i in range(window.production_settings.tabs.count())],
                    ["General", "Match Workflow", "Highlights", "Full Match"],
                )
                self.assertIsNotNone(window.workflow_opponent_name)
                self.assertIsNotNone(window.workflow_destination)
                self.assertEqual(window.workflow_match_name.text(), "Waterbeach vs Ely")
                self.assertEqual(window.workflow_destination.text(), str(root / "Matches" / "Waterbeach vs Ely"))
                self.assertEqual(window.production_settings.team_name_edit.text(), "Waterbeach")
                self.assertEqual(window.production_settings.match_base_folder_edit.text(), str(root / "Matches"))
                window.workflow_opponent_name.clear()
                window._save_match_setup()
                self.assertEqual(window.workflow_match_name.text(), "")
                self.assertEqual(window.workflow_destination.text(), "")
                window.workflow_opponent_name.setText("Ely")
                window._save_match_setup()
                window.set_active_venue("away")
                self.assertEqual(window.workflow_match_name.text(), "Ely vs Waterbeach")
                self.assertEqual(window.workflow_destination.text(), str(root / "Matches" / "Ely vs Waterbeach"))
                window.set_active_venue("home")
                self.assertEqual(window.workflow_match_name.text(), "Waterbeach vs Ely")
                self.assertEqual(page.findChild(QGridLayout, "destinationPreviewGrid").columnCount(), 3)
                self.assertEqual(page.source_card.width(), page.plan_card.width())
                self.assertEqual(page.destination_card.width(), page.preview_card.width())
                self.assertFalse(hasattr(page, "save_settings_button"))
                self.assertTrue(hasattr(page, "preview_panel"))
                page.set_review_layout("individual")
                self.assertTrue(page.plan_table.isHidden())
                self.assertFalse(page.plan_empty_state.isHidden())
                self.assertTrue(page.individual_review_row_widget.isHidden())
                page.set_review_layout("list")
                self.assertFalse(page.plan_empty_state.isHidden())
                self.assertTrue(page.plan_table.isHidden())
                self.assertTrue(page.individual_review_row_widget.isHidden())
                self.assertTrue(hasattr(page, "always_fullscreen_check"))
                self.assertTrue(hasattr(page, "mini_player_check"))
                self.assertIn("Remaining", page.current_elapsed_label.text())
                self.assertIn("Remaining", page.overall_elapsed_label.text())
                self.assertFalse(page.mini_player_check.isChecked())
                self.assertFalse(hasattr(page, "active_profile_label"))
                page.always_fullscreen_check.setChecked(True)
                self.assertFalse(page.mini_player_check.isChecked())
                self.assertTrue(page.preview_panel._always_fullscreen)
                self.assertEqual(
                    config.section("preview"),
                    {"always_fullscreen": True, "mini_player_pop_out": False},
                )
                page.mini_player_check.setChecked(True)
                self.assertFalse(page.always_fullscreen_check.isChecked())
                self.assertTrue(page.preview_panel._mini_player_mode)
                reloaded_config = ConfigManager(config.path)
                reloaded_config.load()
                self.assertEqual(
                    reloaded_config.section("preview"),
                    {"always_fullscreen": False, "mini_player_pop_out": True},
                )
                self.assertTrue(hasattr(page, "venue_home_button"))
                self.assertTrue(hasattr(page, "venue_away_button"))
                self.assertEqual(page.play_button.text(), "Play Selected Clip")
                self.assertFalse(page.combined_button.isEnabled())
                settings = window.production_settings
                self.assertEqual(settings.mini_player_window_mode.currentData(), "720x420")
                self.assertIn("display 1", settings.mini_player_display_hint.text().lower())
                mode_values = {
                    settings.mini_player_window_mode.itemData(index)
                    for index in range(settings.mini_player_window_mode.count())
                }
                self.assertIn("display_1_maximized", mode_values)
                self.assertIn("display_1_fullscreen", mode_values)
                self.assertEqual(
                    "display_2_fullscreen" in mode_values,
                    len(QGuiApplication.screens()) > 1,
                )
                settings_saved = []
                settings.settings_saved.connect(lambda: settings_saved.append(True))
                self.assertEqual(settings.tabs.count(), 4)
                self.assertEqual(settings.tabs.tabText(0), "General")
                self.assertEqual(settings.tabs.tabText(1), "Match Workflow")
                self.assertEqual(settings.tabs.tabText(2), "Highlights")
                self.assertEqual(settings.tabs.tabText(3), "Full Match")
                self.assertTrue(hasattr(settings, "full_match_profile_edits"))
                hints = [label.text() for label in settings.findChildren(QLabel)]
                self.assertTrue(any("automatically saved when changed" in hint for hint in hints))
                self.assertEqual(settings.before_spin.value(), 12)
                settings.profile_edits["home"]["intro_1"].setText("home-general-intro.mp4")
                settings.profile_edits["home"]["intro_2"].setText("home-general-squad.mp4")
                settings.profile_edits["home"]["outro"].setText("home-general-outro.mp4")
                settings.full_match_profile_edits["home"]["intro_1"].setText("home-full-match-intro.mp4")
                settings.profile_edits["away"]["intro_1"].setText("away-general-intro.mp4")
                settings.profile_edits["away"]["intro_2"].setText("away-general-squad.mp4")
                settings.profile_edits["away"]["outro"].setText("away-general-outro.mp4")
                settings.full_match_profile_edits["away"]["intro_1"].setText("away-full-match-intro.mp4")
                settings.full_match_export_mode.setCurrentIndex(
                    settings.full_match_export_mode.findData("original")
                )
                settings.full_match_audio_mode.setCurrentIndex(
                    settings.full_match_audio_mode.findData("original")
                )
                settings.before_spin.setValue(13)
                QTest.qWait(550)
                self.assertEqual(config.section("highlights")["before_seconds"], 13)
                self.assertEqual(
                    config.section("combined_highlights")["profiles"]["home"]["intro_1"],
                    "home-general-intro.mp4",
                )
                self.assertNotIn(
                    "full_match_intro",
                    config.section("combined_highlights")["profiles"]["home"],
                )
                self.assertEqual(
                    config.section("full_match")["profiles"]["home"]["intro_1"],
                    "home-full-match-intro.mp4",
                )
                self.assertEqual(
                    config.section("full_match")["profiles"]["away"]["intro_1"],
                    "away-full-match-intro.mp4",
                )
                self.assertEqual(config.section("full_match")["export_mode"], "original")
                self.assertEqual(config.section("full_match")["audio_mode"], "original")
                self.assertTrue(settings_saved)
                self.assertFalse(settings.full_match_music_browse.isEnabled())
                settings.full_match_audio_mode.setCurrentIndex(
                    settings.full_match_audio_mode.findData("background")
                )
                self.assertTrue(settings.full_match_music_browse.isEnabled())
                settings.flush_pending_save()
                self.assertEqual(
                    config.section("combined_highlights")["profiles"]["away"]["intro_1"],
                    "away-general-intro.mp4",
                )
                self.assertEqual(
                    config.section("combined_highlights")["profiles"]["away"]["intro_2"],
                    "away-general-squad.mp4",
                )
                self.assertEqual(
                    config.section("combined_highlights")["profiles"]["away"]["outro"],
                    "away-general-outro.mp4",
                )
                self.assertEqual(settings.status_label.text(), "Settings saved")
                self.assertEqual(config.section("preview")["mini_player_window_mode"], "720x420")
                self.assertIsNotNone(settings.findChild(QLabel, "outputFolderLabel"))
                self.assertIn("QCheckBox::indicator", window.styleSheet())
                self.assertIn("checkbox_check.svg", window.styleSheet())
                self.assertIn("QTabBar::tab", window.styleSheet())
                self.assertIn("background: #ffffff", window.styleSheet())
                self.assertTrue(hasattr(window, "start_production_button"))
                self.assertEqual(window.start_production_button.text(), "Start Production Process")
                self.assertEqual(len(window.process_step_cards), 4)
                self.assertFalse(hasattr(window, "workflow_stage_nav"))
                self.assertFalse(hasattr(window, "workflow_stage_buttons"))
                self.assertEqual(
                    window.page_widgets["Match Setup"].horizontalScrollBarPolicy(),
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
                )
                self.assertEqual(len(window.nav_buttons), 8)
                self.assertIn("Match Setup", window.nav_buttons)
                self.assertNotIn("Match Workflow", window.nav_buttons)
                self.assertIn("Camera Download", window.nav_buttons)
                self.assertIn("Highlight Generation", window.nav_buttons)
                self.assertIn("Full Match Generation", window.nav_buttons)
                self.assertIn("Thumbnail Frame Picker", window.nav_buttons)
                self.assertIn("Settings", window.nav_buttons)
                self.assertIn("Logs", window.nav_buttons)
                self.assertIn("About", window.nav_buttons)
                self.assertNotIn("MATCH STAGES", [label.text() for label in window.findChildren(QLabel)])
                window.set_active_venue("away")
                self.assertEqual(config.section("workflow")["venue"], "away")
                self.assertEqual(page._active_venue, "away")
                self.assertTrue(page.venue_away_button.isChecked())
                self.assertFalse(page.venue_home_button.isChecked())
                page.venue_home_button.click()
                self.assertEqual(config.section("workflow")["venue"], "home")
                self.assertTrue(page.venue_home_button.isChecked())
                window.set_active_venue("home")
                self.assertEqual(config.section("workflow")["venue"], "home")
                self.assertFalse(page.load_button.icon().isNull())
                self.assertFalse(page.edit_button.icon().isNull())
                self.assertFalse(page.preview_button.icon().isNull())
                self.assertFalse(page.play_button.icon().isNull())
                self.assertFalse(page.generate_button.icon().isNull())
                browse_buttons = [
                    button for button in page.findChildren(QPushButton)
                    if button.text() == "Browse"
                ]
                self.assertTrue(browse_buttons)
                self.assertTrue(all(not button.icon().isNull() for button in browse_buttons))
                self.assertEqual(
                    page.plan_table.horizontalHeader().sectionResizeMode(1),
                    page.plan_table.horizontalHeader().ResizeMode.Stretch,
                )
                self.assertEqual(page.plan_table.columnWidth(2), 66)
                self.assertEqual(page.plan_table.columnWidth(5), 72)
                self.assertEqual(
                    window.page_widgets["Highlight Generation"].verticalScrollBarPolicy(),
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
                )
                self.assertIsNone(window.findChild(QFrame, "statusBar"))
                self.assertIn("Highlight Generation", window.page_widgets)
                self.assertEqual(settings.before_spin.value(), 13)
                self.assertEqual(settings.after_spin.value(), 4)
                self.assertEqual(settings.merge_spin.value(), 6)
                self.assertAlmostEqual(settings.track_spin.value(), 0.2)
                self.assertEqual(settings.highlight_output.text(), "Match Highlights")
                self.assertTrue(settings.include_start.isChecked())
                self.assertFalse(settings.require_track.isChecked())
                self.assertTrue(page.load_button.isEnabled())
                self.assertFalse(page.generate_button.isEnabled())
                self.assertEqual(page.plan_table.rowCount(), 0)
                window.navigate("Settings")
                settings.before_spin.setValue(14)
                self.assertEqual(config.section("highlights")["before_seconds"], 13)
                window.navigate("Logs")
                self.assertEqual(config.section("highlights")["before_seconds"], 14)
                window.navigate("Highlight Generation")
                self.assertEqual(window.header_title.text(), "Highlight Generation")
                self.assertIs(window.stack.currentWidget(), window.page_widgets["Highlight Generation"])
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(2000)
                logging_manager.close()



class SettingsTabThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_settings_tabs_use_light_blue_in_dark_mode(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            config.set_value("ui_theme", "Dark")
            logging_manager = LoggingManager(root / "logs")
            logging_manager.configure()
            tasks = TaskManager()
            window = SuiteWindow(config, logging_manager, root, task_manager=tasks)
            try:
                window.show()
                self.app.processEvents()
                self.assertIn("QTabBar::tab", window.styleSheet())
                self.assertIn("background: #263d56", window.styleSheet())
                labels = [label.text() for label in window.findChildren(QLabel)]
                self.assertIn("Match Workflow", labels)
                self.assertNotIn("MATCH STAGES", labels)
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logging_manager.close()


class ClipAcceptanceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_first_clip_has_a_clear_play_action_and_all_clips_require_acceptance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            source = root / "match.mp4"
            source.write_bytes(b"source recording")
            tasks = TaskManager()
            page = HighlightGenerationPage(
                config,
                marker_service=object(),
                clip_service=object(),
                task_manager=tasks,
                combined_highlights_service=object(),
            )
            try:
                page.set_source_video(str(source))
                plan = ClipPlan(
                    source_video=source.resolve(),
                    output_directory=root / "Highlights Clips",
                    duration_seconds=60.0,
                    source_marker_count=1,
                    merged_marker_count=0,
                    jobs=(
                        ClipJob(
                            start_seconds=5.0,
                            end_seconds=18.0,
                            output_path=root / "Highlights Clips" / "match_highlight_001.mp4",
                            marker_ids=("12", "32"),
                        ),
                        ClipJob(
                            start_seconds=25.0,
                            end_seconds=38.0,
                            output_path=root / "Highlights Clips" / "match_highlight_002.mp4",
                            marker_ids=("2",),
                        ),
                    ),
                )
                page._populate_plan(plan)
                completed = []
                page.all_clips_reviewed.connect(lambda: completed.append(True))

                self.assertEqual(page.plan_table.columnCount(), 7)
                self.assertEqual(page.plan_table.item(0, 0).text(), "12, 32")
                self.assertEqual(
                    page.plan_table.item(0, 0).textAlignment(),
                    int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
                )
                self.assertEqual(
                    page.plan_table.item(0, 1).textAlignment(),
                    int(Qt.AlignmentFlag.AlignCenter),
                )
                self.assertEqual(page.plan_table.item(0, 6).text(), "Pending")
                self.assertEqual(page.play_button.text(), "Play Clip 1")
                self.assertFalse(page.accept_button.isEnabled())
                self.assertFalse(page.combined_button.isEnabled())

                with patch.object(page.preview_panel, "play_clip") as play:
                    page.play_selected_preview()
                play.assert_called_once()
                self.assertEqual(page.plan_table.item(0, 6).text(), "Previewed")
                self.assertTrue(page.accept_button.isEnabled())

                page.accept_selected_clip()
                self.assertEqual(page.plan_table.item(0, 6).text(), "Accepted")
                self.assertEqual(completed, [])
                self.assertFalse(page.combined_button.isEnabled())

                page.plan_table.selectRow(1)
                self.assertEqual(page.play_button.text(), "Play Clip 2")
                with patch.object(page.preview_panel, "play_clip") as play:
                    page.play_selected_preview()
                play.assert_called_once()
                page.accept_selected_clip()

                self.assertEqual(page.plan_table.item(1, 6).text(), "Accepted")
                self.assertEqual(completed, [True])
                self.assertTrue(page.combined_button.isEnabled())

                page.accept_selected_clip()
                self.assertEqual(page.plan_table.item(1, 6).text(), "Previewed")
                self.assertFalse(page.combined_button.isEnabled())
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)


class CombinedPreflightUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_combined_preflight_populates_the_clip_table_before_export_starts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            tasks = TaskManager()
            source = root / "match.mp4"
            source.write_bytes(b"source video")
            review = MarkerReviewResult(
                source_video=source.resolve(),
                duration_seconds=60.0,
                marker_file=root / ".data" / "match.mark",
                track_file=root / ".data" / "match.track",
                edits_file=root / ".data" / "match.mark.edits.json",
                using_edited_markers=False,
                markers=(MarkerEvent("1", "click", 15.0),),
            )
            plan = ClipPlan(
                source_video=source.resolve(),
                output_directory=root / "Highlights Clips",
                duration_seconds=60.0,
                source_marker_count=1,
                merged_marker_count=0,
                jobs=(
                    ClipJob(
                        start_seconds=5.0,
                        end_seconds=18.0,
                        output_path=root / "Highlights Clips" / "match_highlight_001.mp4",
                        marker_ids=("1",),
                    ),
                ),
            )

            page = HighlightGenerationPage(
                config,
                marker_service=object(),
                clip_service=object(),
                task_manager=tasks,
                combined_highlights_service=object(),
            )
            try:
                page._active_task_id = "preflight-task"
                page._active_operation = "combined-preflight"
                page._accepted_clip_keys.add(str(plan.jobs[0].output_path.resolve()))
                page._pending_combined_context = (
                    source.resolve(),
                    "away",
                    {"before_seconds": 10, "after_seconds": 3},
                    "Final",
                    (plan.jobs[0].output_path.resolve(),),
                )

                with patch.object(page, "_start_task") as start_export:
                    page._on_task_result(
                        "preflight-task",
                        CombinedWorkflowPlan(review=review, plan=plan),
                    )

                self.assertEqual(page.plan_table.rowCount(), 1)
                self.assertEqual(
                    page.plan_table.item(0, 0).text(),
                    "1",
                )
                self.assertEqual(
                    page.plan_table.item(0, 1).text(),
                    "match_highlight_001.mp4",
                )
                self.assertIn("1 planned highlight clip", page.status_label.text())
                self.assertIs(page._review, review)
                self.assertIs(page._plan, plan)
                self.assertIsNone(page._pending_combined_context)
                start_export.assert_called_once()
                self.assertEqual(start_export.call_args.args[0], "combined-workflow")
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)


class MarkerEditorRestoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_save_and_close_after_restore_does_not_recreate_edit_overlay(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logger = LoggingManager(root / "logs")
            logger.configure()
            window = SuiteWindow(config, logger, root)
            video = root / "match.mp4"
            video.write_bytes(b"test")
            original = MarkerEvent("1", "click", 12.0)
            edited = MarkerEvent("1", "click", 15.0)
            review = MarkerReviewResult(
                source_video=video,
                duration_seconds=60.0,
                marker_file=root / ".data" / "match.mark",
                track_file=root / ".data" / "match.track",
                edits_file=root / ".data" / "match.mark.edits.json",
                using_edited_markers=True,
                markers=(edited,),
            )

            class FakeMediaTools:
                pass

            class FakeMarkerService:
                def __init__(self):
                    self.save_calls = 0

                def restore_original(self, _source):
                    return replace(review, using_edited_markers=False, markers=(original,))

                def save_edits(self, _source, _markers):
                    self.save_calls += 1
                    raise AssertionError("Save and close after restore must not write an edit overlay.")

            marker_service = FakeMarkerService()
            try:
                dialog = MarkerEditorDialog(
                    review,
                    marker_service,
                    FakeMediaTools(),
                    {"before_seconds": 10, "after_seconds": 3},
                    window,
                )
                self.assertIn("QDialog, QInputDialog {", dialog.styleSheet())
                self.assertFalse(dialog.edit_button.icon().isNull())
                dialog.markers = [edited]
                dialog._has_unsaved_changes = True
                with patch(
                    "xbotgo.ui.pages.highlight_generation.ask_themed_question",
                    return_value=True,
                ):
                    dialog._restore_original()
                self.assertFalse(dialog.review.using_edited_markers)
                self.assertFalse(dialog._has_unsaved_changes)
                dialog._save(close_after=True)
                self.assertEqual(marker_service.save_calls, 0)
                self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
            finally:
                window.close()
                logger.close()


class MiniPlayerClipDecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_reject_and_accept_from_mini_player_advance_to_next_unreviewed_clip(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "config.json")
            config.load()
            source = root / "match.mp4"
            source.write_bytes(b"source")
            tasks = TaskManager()
            page = HighlightGenerationPage(
                config, marker_service=object(), clip_service=object(),
                task_manager=tasks, combined_highlights_service=object(),
            )
            try:
                page.set_source_video(str(source))
                plan = ClipPlan(
                    source_video=source.resolve(),
                    output_directory=root / "clips",
                    duration_seconds=60.0,
                    source_marker_count=3,
                    merged_marker_count=0,
                    jobs=(
                        ClipJob(5.0, 10.0, root / "clips" / "clip_1.mp4", ("1",)),
                        ClipJob(15.0, 20.0, root / "clips" / "clip_2.mp4", ("2",)),
                        ClipJob(25.0, 30.0, root / "clips" / "clip_3.mp4", ("3",)),
                    ),
                )
                page._populate_plan(plan)
                completed = []
                page.all_clips_reviewed.connect(lambda: completed.append(True))
                with patch.object(page.preview_panel, "play_clip") as play:
                    page.play_selected_preview()
                    page.reject_selected_clip_from_mini_player()
                    self.assertEqual(page.plan_table.item(0, 6).text(), "Rejected")
                    self.assertEqual(page._selected_plan_index(), 1)
                    self.assertEqual(play.call_count, 2)

                    page.accept_selected_clip_from_mini_player()
                    self.assertEqual(page.plan_table.item(1, 6).text(), "Accepted")
                    self.assertEqual(page._selected_plan_index(), 2)

                    page.reject_selected_clip_from_mini_player()
                    self.assertEqual(page.plan_table.item(2, 6).text(), "Rejected")
                self.assertEqual(completed, [True])
                self.assertEqual(len(page._accepted_clip_keys), 1)
                self.assertEqual(len(page._rejected_clip_keys), 2)
                self.assertTrue(page.combined_button.isEnabled())
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)


if __name__ == "__main__":
    unittest.main()
