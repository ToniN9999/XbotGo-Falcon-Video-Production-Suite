from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.services.camera_service import CameraService
from xbotgo.core.models import CameraConnection, CameraSearchResult, Recording
from xbotgo.ui.main_window import SuiteWindow
from xbotgo.ui.pages.camera_download import CameraDownloadPage
from xbotgo.workers.task_manager import TaskManager

from test_camera_service import FakeFalconEngine


class CameraDownloadPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_latest_recording_selection_uses_camera_timestamp_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "config.json")
            config.load()
            logger = LoggingManager(root / "logs")
            logger.configure()
            tasks = TaskManager()
            page = CameraDownloadPage(
                config,
                CameraService(config.path, engine=FakeFalconEngine()),
                tasks,
                parent=None,
            )
            try:
                page._recordings = [
                    Recording(filename="newer-name.mp4", recorded_at=datetime(2026, 12, 20, tzinfo=timezone.utc)),
                    Recording(filename="older-name.mp4", recorded_at=datetime(2026, 12, 18, tzinfo=timezone.utc)),
                ]
                page._populate_recordings()
                self.assertTrue(page.select_latest_recording())
                selected = page.recording_table.selectionModel().selectedRows()
                self.assertEqual(len(selected), 1)
                self.assertEqual(page._recordings[selected[0].row()].filename, "newer-name.mp4")
            finally:
                page.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logger.close()

    def test_start_production_process_creates_match_folder_and_starts_camera_search(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            base_folder = root / "Matches"
            config.set_value("team_name", "Waterbeach Magpies")
            config.set_value("match_base_folder", str(base_folder))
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
                page = window.camera_page
                window.workflow_opponent_name.setText("Ely")
                window._save_match_setup()
                expected_folder = base_folder / "Waterbeach Magpies vs Ely"
                with patch.object(page, "search_recordings") as search:
                    window.start_production_button.click()
                self.assertTrue(expected_folder.is_dir())
                self.assertEqual(page.destination_edit.text(), str(expected_folder))
                self.assertEqual(window.header_title.text(), "Camera Download")
                self.assertIs(window.stack.currentWidget(), window.page_widgets["Camera Download"])
                search.assert_called_once_with()
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logger.close()

    def test_search_result_distinguishes_missing_camera_and_empty_recording_list(self) -> None:
        cases = (
            (
                CameraSearchResult(camera=None),
                "FALCON NOT FOUND",
                "Falcon not found",
            ),
            (
                CameraSearchResult(camera=CameraConnection(ip_address="192.168.1.238")),
                "FALCON CONNECTED",
                "Falcon connected, but no recordings were found",
            ),
        )
        for result, status_fragment, dialog_title in cases:
            with self.subTest(dialog_title=dialog_title), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                config = ConfigManager(root / "config.json")
                config.load()
                logger = LoggingManager(root / "logs")
                logger.configure()
                tasks = TaskManager()
                page = CameraDownloadPage(
                    config,
                    CameraService(config.path, engine=FakeFalconEngine()),
                    tasks,
                )
                page._active_task_id = "camera-search-test"
                page._active_operation = "camera-search"
                try:
                    with patch("xbotgo.ui.pages.camera_download.show_themed_message") as message:
                        page._on_task_result("camera-search-test", result)
                    self.assertIn(status_fragment, page.status_label.text())
                    self.assertIn("font-weight: 700", page.status_label.styleSheet())
                    self.assertEqual(message.call_args.args[1], dialog_title)
                finally:
                    page.close()
                    tasks.cancel_all()
                    tasks.wait_for_done(1000)
                    logger.close()

    def test_latest_recording_mode_confirms_and_starts_download_after_timeout_action(self) -> None:
        class FakeCompletionDialog:
            PREVIOUS = 2
            NEXT = 1
            latest = None

            def __init__(self, *args, **kwargs):
                self.args = args
                self.kwargs = kwargs
                FakeCompletionDialog.latest = self

            def exec(self):
                return self.NEXT

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            config.update_section("match_workflow", {"camera_selection": "latest"})
            logger = LoggingManager(root / "logs")
            logger.configure()
            tasks = TaskManager()
            window = SuiteWindow(
                config,
                logger,
                root,
                camera_service=CameraService(config.path, engine=FakeFalconEngine()),
                task_manager=tasks,
            )
            try:
                page = window.camera_page
                page._camera = CameraConnection(ip_address="192.168.1.238")
                page._recordings = [
                    Recording(
                        filename="VID_20261220_101112_01_01.mp4",
                        recorded_at=datetime(2026, 12, 20, 10, 11, 12, tzinfo=timezone.utc),
                    ),
                    Recording(
                        filename="VID_20261218_101112_01_01.mp4",
                        recorded_at=datetime(2026, 12, 18, 10, 11, 12, tzinfo=timezone.utc),
                    ),
                ]
                page.set_match_destination(str(root / "Match Folder"))
                page._active_task_id = "camera-search-test"
                page._active_operation = "camera-search"
                window._production_process_active = True
                with patch("xbotgo.ui.main_window.StageCompletionDialog", FakeCompletionDialog):
                    with patch.object(page, "_start_download_batch") as download_batch:
                        page._on_task_result(
                            "camera-search-test",
                            CameraSearchResult(
                                camera=page._camera,
                                recordings=tuple(page._recordings),
                            ),
                        )

                self.assertIsNotNone(FakeCompletionDialog.latest)
                dialog = FakeCompletionDialog.latest
                self.assertEqual(dialog.args[1], "Latest Falcon Recording Found")
                self.assertIn("VID_20261220_101112_01_01.mp4", dialog.args[2])
                self.assertEqual(dialog.args[3], "Stop and Choose Manually")
                self.assertEqual(dialog.args[4], "Download Now")
                self.assertTrue(dialog.kwargs["auto_advance"])
                self.assertEqual(dialog.kwargs["delay_seconds"], 10)
                self.assertIsNone(page._active_task_id)
                download_batch.assert_called_once_with(
                    [page._recordings[0]],
                    resuming=False,
                )
                self.assertIn("Automatically downloading", page.status_label.text())
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logger.close()

    def test_latest_recording_confirmation_stop_keeps_user_on_camera_page(self) -> None:
        class FakeCompletionDialog:
            PREVIOUS = 2
            NEXT = 1

            def __init__(self, *args, **kwargs):
                self.kwargs = kwargs

            def exec(self):
                return self.PREVIOUS

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            config.update_section("match_workflow", {"camera_selection": "latest"})
            logger = LoggingManager(root / "logs")
            logger.configure()
            tasks = TaskManager()
            window = SuiteWindow(
                config,
                logger,
                root,
                camera_service=CameraService(config.path, engine=FakeFalconEngine()),
                task_manager=tasks,
            )
            try:
                page = window.camera_page
                page._camera = CameraConnection(ip_address="192.168.1.238")
                page._recordings = [
                    Recording(
                        filename="VID_20261220_101112_01_01.mp4",
                        recorded_at=datetime(2026, 12, 20, 10, 11, 12, tzinfo=timezone.utc),
                    ),
                ]
                page._populate_recordings()
                window._production_process_active = True
                with patch("xbotgo.ui.main_window.StageCompletionDialog", FakeCompletionDialog):
                    with patch.object(page, "download_recordings") as download:
                        window._on_workflow_recordings_loaded()
                download.assert_not_called()
                self.assertFalse(window._production_process_active)
                self.assertIn("Automatic download stopped", page.status_label.text())
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logger.close()

    def test_download_completion_auto_advances_and_loads_markers(self) -> None:
        class FakeCompletionDialog:
            PREVIOUS = 2
            NEXT = 1
            latest = None

            def __init__(self, *args, **kwargs):
                self.args = args
                self.kwargs = kwargs
                FakeCompletionDialog.latest = self

            def exec(self):
                return self.NEXT

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logger = LoggingManager(root / "logs")
            logger.configure()
            tasks = TaskManager()
            window = SuiteWindow(
                config,
                logger,
                root,
                marker_service=object(),
                clip_service=object(),
                task_manager=tasks,
            )
            source = root / "Raw Files" / "match.mp4"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"source recording")
            try:
                with patch("xbotgo.ui.main_window.StageCompletionDialog", FakeCompletionDialog):
                    with patch.object(window.highlight_page, "load_markers") as load_markers:
                        window._on_recording_downloaded(str(source))
                        self.app.processEvents()

                dialog = FakeCompletionDialog.latest
                self.assertIsNotNone(dialog)
                self.assertEqual(dialog.args[1], "Camera Download Complete")
                self.assertEqual(dialog.args[3], "Back to Match Setup")
                self.assertEqual(dialog.args[4], "Continue to Highlight Generation")
                self.assertTrue(dialog.kwargs["auto_advance"])
                self.assertEqual(dialog.kwargs["delay_seconds"], 10)
                self.assertEqual(window.header_title.text(), "Highlight Generation")
                self.assertEqual(window.highlight_page.source_edit.text(), str(source))
                load_markers.assert_called_once_with()
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logger.close()

    def test_full_match_completion_back_action_returns_to_full_match_page(self) -> None:
        class FakeCompletionDialog:
            PREVIOUS = 2
            NEXT = 1
            latest = None

            def __init__(self, *args, **kwargs):
                self.args = args
                FakeCompletionDialog.latest = self

            def exec(self):
                return self.PREVIOUS

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logger = LoggingManager(root / "logs")
            logger.configure()
            tasks = TaskManager()
            window = SuiteWindow(
                config,
                logger,
                root,
                full_match_service=object(),
                task_manager=tasks,
            )
            try:
                output = root / "Full Match.mp4"
                with patch("xbotgo.ui.main_window.StageCompletionDialog", FakeCompletionDialog):
                    window._on_full_match_completed(str(output))
                dialog = FakeCompletionDialog.latest
                self.assertEqual(dialog.args[3], "Back to Full Match")
                self.assertEqual(dialog.args[4], "Finish and Return to Match Setup")
                self.assertEqual(window.header_title.text(), "Full Match Generation")
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(1000)
                logger.close()

    def test_camera_page_is_native_and_has_expected_controls(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = ConfigManager(root / "football_suite_config.json")
            config.load()
            logger = LoggingManager(root / "logs")
            logger.configure()
            formatter = logger.logger.handlers[0].formatter
            self.assertIn("%(levelname)-8s", formatter._fmt)
            self.assertIn("%(name)-24s", formatter._fmt)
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
                self.assertIs(window.page_widgets["Camera Download"].widget().findChild(CameraDownloadPage), page)
                window.show()
                window.navigate("Camera Download")
                self.app.processEvents()
                self.assertEqual(len(window.nav_buttons), 8)
                self.assertTrue(page.search_button.isEnabled())
                self.assertFalse(page.stop_button.isEnabled())
                self.assertFalse(hasattr(page, "rescan_check"))
                self.assertIn("Camera Download", window.page_widgets)
                self.assertFalse(hasattr(window, "open_legacy_workspace"))
                self.assertEqual(page.resume_button.text(), "Resume Selected")
                self.assertFalse(page.resume_button.isEnabled())
                expected_table_height = 36 + (9 * 34) + 4
                self.assertEqual(page.recording_table.minimumHeight(), expected_table_height)
                self.assertEqual(page.recording_table.maximumHeight(), expected_table_height)
                self.assertEqual(
                    window.page_widgets["Camera Download"].verticalScrollBarPolicy(),
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
                )
                self.assertEqual(
                    page.recording_table.verticalScrollBarPolicy(),
                    Qt.ScrollBarPolicy.ScrollBarAsNeeded,
                )
                browse_button = page.browse_button
                self.assertEqual(page.search_button.property("compactCameraButton"), True)
                self.assertEqual(page.open_folder_button.property("compactCameraButton"), True)
                self.assertTrue(all(button.property("compactCameraButton") for button in page.camera_buttons))
                self.assertTrue(all(button.height() == browse_button.height() for button in page.camera_buttons))
                self.assertIn('QPushButton#primaryButton[compactCameraButton="true"]', window.styleSheet())
                self.assertIn('QPushButton#secondaryButton[compactCameraButton="true"]', window.styleSheet())
                self.assertIn("font-size: 10pt", window.styleSheet())
                self.assertEqual(
                    page.power_hint.text(),
                    "Connect the Falcon to a power source before switching it on so it can connect to your local Wi-Fi network.",
                )
                self.assertEqual(
                    page.recording_table.horizontalHeader().sectionResizeMode(2),
                    page.recording_table.horizontalHeader().ResizeMode.Stretch,
                )
                self.assertEqual(
                    page.recording_table.horizontalHeader().sectionResizeMode(5),
                    page.recording_table.horizontalHeader().ResizeMode.Stretch,
                )
                self.assertEqual(page.recording_table.objectName(), "recordingTable")
                self.assertEqual(window.log_refresh_timer.interval(), 1000)
                window.navigate("Logs")
                self.assertTrue(window.log_refresh_timer.isActive())
                window.navigate("Camera Download")
                self.assertFalse(window.log_refresh_timer.isActive())

                # Editing Camera Download preferences saves them immediately.
                destination = root / "Raw Files"
                destination.mkdir()
                page.destination_edit.setText(str(destination))
                page.days_spin.setValue(14)
                page.ip_edit.setText("192.168.1.238")
                page.ip_edit.editingFinished.emit()
                saved = config.section("download_gui")
                self.assertEqual(saved["days"], 14)
                self.assertEqual(saved["ip"], "192.168.1.238")
                self.assertEqual(Path(saved["dest"]), destination)
                self.assertEqual(page.settings_status_label.text(), "Settings saved")

                # Resume becomes available only when a selected row has a
                # non-empty partial video or sidecar file.
                recording = Recording(
                    filename="VID_20261216_101112_01_01.mp4",
                    day="20261216",
                    sidecar_files=("VID_20261216_101112_01_01.mark",),
                )
                page._recordings = [recording]
                page._populate_recordings()
                partial = destination / f"{recording.filename}.part"
                partial.write_bytes(b"partial")
                page.recording_table.selectRow(0)
                self.assertTrue(page.resume_button.isEnabled())
                self.assertEqual(
                    page.recording_table.item(0, 6).textAlignment(),
                    int(Qt.AlignmentFlag.AlignCenter),
                )
            finally:
                window.close()
                tasks.cancel_all()
                tasks.wait_for_done(2000)
                logger.close()


if __name__ == "__main__":
    unittest.main()
