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
from xbotgo.core.models import Recording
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
                self.assertIn("Camera Download", window.page_widgets)
                self.assertFalse(hasattr(window, "open_legacy_workspace"))
                self.assertEqual(page.resume_button.text(), "Resume Selected")
                self.assertFalse(page.resume_button.isEnabled())
                expected_table_height = 36 + (6 * 34) + 4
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
