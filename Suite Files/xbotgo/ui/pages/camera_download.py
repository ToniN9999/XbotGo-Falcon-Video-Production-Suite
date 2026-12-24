"""Native Qt Camera Download page for XbotGo Falcon."""
from __future__ import annotations

import logging
import shutil
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from xbotgo.ui.dialogs import show_themed_action_dialog, show_themed_message
from xbotgo.core.errors import ActiveTaskConflict, ValidationError
from xbotgo.core.models import (
    CameraSearchResult,
    DownloadBatchResult,
    Recording,
    TaskSnapshot,
    TaskState,
)


def _human_bytes(value: int | None) -> str:
    amount = max(0, int(value or 0))
    if amount >= 1_000_000_000:
        return f"{amount / 1_000_000_000:.2f} GB"
    if amount >= 1_000_000:
        return f"{amount / 1_000_000:.0f} MB"
    if amount >= 1_000:
        return f"{amount / 1_000:.0f} KB"
    return f"{amount} B"


def _format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


class CameraDownloadPage(QWidget):
    """Search a Falcon, review recordings and download MP4s plus sidecars."""

    recording_downloaded = Signal(str)
    recordings_loaded = Signal()
    search_failed = Signal(str)

    COLUMNS = ("Date", "Time", "Recording", "Size", "Duration", "Match", "Status")

    def __init__(
        self,
        config_manager,
        camera_service,
        task_manager,
        logger: logging.Logger | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_manager = config_manager
        self.camera_service = camera_service
        self.task_manager = task_manager
        self.logger = logger or logging.getLogger("xbotgo.camera.ui")
        self._recordings: list[Recording] = []
        self._camera = None
        self._active_task_id: str | None = None
        self._active_operation: str | None = None
        self._build_ui()
        self._load_settings()

        self.task_manager.task_changed.connect(self._on_task_changed)
        self.task_manager.result_ready.connect(self._on_task_result)
        self.task_manager.task_failed.connect(self._on_task_failed)
        self.task_manager.prompt_requested.connect(self._on_prompt_requested)
        self.task_manager.task_log.connect(self._on_task_log)

        # Save preferences when a field is edited, rather than only on Search/Download.
        self.destination_edit.editingFinished.connect(lambda: self._save_settings())
        self.days_spin.valueChanged.connect(lambda _value: self._save_settings())
        self.ip_edit.editingFinished.connect(lambda: self._save_settings())
        self.rescan_check.toggled.connect(lambda _checked: self._save_settings())
        self.recording_table.itemSelectionChanged.connect(self._update_action_states)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        destination_card = QFrame()
        destination_card.setObjectName("card")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(18, 16, 18, 16)
        destination_layout.setSpacing(10)

        heading = QLabel("Download destination")
        heading.setObjectName("cardTitle")
        destination_layout.addWidget(heading)
        explanation = QLabel(
            "Choose the folder for this match's recordings. The usual layout is a match folder's Raw Files directory."
        )
        explanation.setObjectName("muted")
        explanation.setWordWrap(True)
        destination_layout.addWidget(explanation)

        destination_row = QHBoxLayout()
        self.destination_edit = QLineEdit()
        self.destination_edit.setPlaceholderText("Select the match destination folder")
        self.destination_edit.setClearButtonEnabled(True)
        browse_button = QPushButton("Browse")
        self.browse_button = browse_button
        browse_button.setObjectName("secondaryButton")
        browse_button.setProperty("compactCameraButton", True)
        browse_button.setIcon(self._icon("folder-open"))
        browse_button.clicked.connect(self._browse_destination)
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(browse_button)
        destination_layout.addLayout(destination_row)

        options_row = QHBoxLayout()
        options_row.addWidget(QLabel("Days to search"))
        self.days_spin = QSpinBox()
        self.days_spin.setRange(1, 730)
        self.days_spin.setFixedWidth(90)
        options_row.addWidget(self.days_spin)
        options_row.addSpacing(12)
        options_row.addWidget(QLabel("Preferred Falcon IP"))
        self.ip_edit = QLineEdit()
        self.ip_edit.setPlaceholderText("Blank = find automatically")
        self.ip_edit.setMaximumWidth(210)
        options_row.addWidget(self.ip_edit)
        self.rescan_check = QCheckBox("Rescan all recordings")
        options_row.addSpacing(12)
        options_row.addWidget(self.rescan_check)
        options_row.addStretch(1)
        self.settings_status_label = QLabel("Settings loaded")
        self.settings_status_label.setObjectName("muted")
        self.settings_status_label.setToolTip(str(self.config_manager.path))
        options_row.addWidget(self.settings_status_label)
        destination_layout.addLayout(options_row)
        root.addWidget(destination_card)

        actions = QHBoxLayout()
        self.search_button = QPushButton("Search recordings")
        self.search_button.setObjectName("primaryButton")
        self.search_button.setIcon(self._icon("search"))
        self.search_button.clicked.connect(self.search_recordings)

        self.download_missing_button = QPushButton("Download missing")
        self.download_missing_button.setObjectName("secondaryButton")
        self.download_missing_button.setIcon(self._icon("download"))
        self.download_missing_button.clicked.connect(lambda: self.download_recordings(only_missing=True))

        self.download_selected_button = QPushButton("Download selected")
        self.download_selected_button.setObjectName("secondaryButton")
        self.download_selected_button.setIcon(self._icon("list-checks"))
        self.download_selected_button.clicked.connect(lambda: self.download_recordings(only_missing=False))

        self.resume_button = QPushButton("Resume selected")
        self.resume_button.setObjectName("secondaryButton")
        self.resume_button.setIcon(self._icon("refresh-cw"))
        self.resume_button.clicked.connect(self.resume_selected)
        self.resume_button.setEnabled(False)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("secondaryButton")
        self.stop_button.setIcon(self._icon("circle-stop"))
        self.stop_button.clicked.connect(self.stop_task)
        self.stop_button.setEnabled(False)

        self.open_folder_button = QPushButton("Open folder")
        self.open_folder_button.setObjectName("secondaryButton")
        self.open_folder_button.setIcon(self._icon("folder-open"))
        self.open_folder_button.clicked.connect(self.open_destination)

        # Explicitly include action buttons: until added to the layouts below,
        # they are not children and cannot be found by findChildren().
        self.camera_buttons = [
            browse_button,
            self.search_button,
            self.download_missing_button,
            self.download_selected_button,
            self.resume_button,
            self.stop_button,
            self.open_folder_button,
        ]
        for button in self.camera_buttons:
            button.setProperty("compactCameraButton", True)
            button.setFixedHeight(36)

        actions.addWidget(self.search_button)
        actions.addWidget(self.download_missing_button)
        actions.addWidget(self.download_selected_button)
        actions.addWidget(self.resume_button)
        actions.addWidget(self.stop_button)
        actions.addStretch(1)
        actions.addWidget(self.open_folder_button)
        root.addLayout(actions)

        self.power_hint = QLabel(
            "Connect the Falcon to a power source before switching it on so it can connect to your local Wi-Fi network."
        )
        self.power_hint.setObjectName("cameraHint")
        self.power_hint.setWordWrap(True)
        root.addWidget(self.power_hint)

        table_card = QFrame()
        table_card.setObjectName("card")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(12, 12, 12, 12)
        table_layout.setSpacing(8)
        table_heading = QHBoxLayout()
        table_title = QLabel("Falcon recordings")
        table_title.setObjectName("cardTitle")
        self.recording_count_label = QLabel("No recordings loaded")
        self.recording_count_label.setObjectName("muted")
        table_heading.addWidget(table_title)
        table_heading.addStretch(1)
        table_heading.addWidget(self.recording_count_label)
        table_layout.addLayout(table_heading)

        self.recording_table = QTableWidget(0, len(self.COLUMNS))
        self.recording_table.setObjectName("recordingTable")
        self.recording_table.setHorizontalHeaderLabels(list(self.COLUMNS))
        self.recording_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.recording_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.recording_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.recording_table.setAlternatingRowColors(True)
        self.recording_table.setSortingEnabled(False)
        self.recording_table.verticalHeader().setVisible(False)
        header = self.recording_table.horizontalHeader()
        header.setMinimumSectionSize(85)
        header.setFixedHeight(36)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for column, width in {
            0: 110, 1: 100, 3: 105, 4: 105, 6: 130,
        }.items():
            self.recording_table.setColumnWidth(column, width)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.recording_table.verticalHeader().setDefaultSectionSize(34)
        self.recording_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.recording_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        # Recording and Match share the remaining width. The table viewport
        # reserves its own scrollbar gutter when scrolling is required.
        header.setStretchLastSection(False)
        # Nine visible rows use the recovered vertical space; additional
        # recordings scroll inside the table without page-level scrolling.
        self.recording_table.setFixedHeight(36 + (9 * 34) + 4)
        table_layout.addWidget(self.recording_table)
        root.addWidget(table_card)

        progress_card = QFrame()
        progress_card.setObjectName("card")
        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setContentsMargins(16, 12, 16, 12)
        progress_layout.setSpacing(7)

        discovery_heading = QHBoxLayout()
        discovery_heading.addWidget(QLabel("Camera / recording search"))
        self.discovery_status = QLabel("Ready")
        self.discovery_status.setObjectName("muted")
        discovery_heading.addStretch(1)
        discovery_heading.addWidget(self.discovery_status)
        progress_layout.addLayout(discovery_heading)
        self.discovery_progress = QProgressBar()
        self.discovery_progress.setRange(0, 1000)
        self.discovery_progress.setValue(0)
        progress_layout.addWidget(self.discovery_progress)

        transfer_heading = QHBoxLayout()
        transfer_heading.addWidget(QLabel("Current operation"))
        self.transfer_status = QLabel("No active task")
        self.transfer_status.setObjectName("muted")
        transfer_heading.addStretch(1)
        transfer_heading.addWidget(self.transfer_status)
        self.timing_label = QLabel("Elapsed 00:00 · ETA —")
        self.timing_label.setObjectName("muted")
        transfer_heading.addWidget(self.timing_label)
        progress_layout.addLayout(transfer_heading)
        self.transfer_progress = QProgressBar()
        self.transfer_progress.setRange(0, 1000)
        self.transfer_progress.setValue(0)
        progress_layout.addWidget(self.transfer_progress)

        self.status_label = QLabel("Choose the match destination folder. Downloads are stored in its Raw Files subfolder.")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        progress_layout.addWidget(self.status_label)
        root.addWidget(progress_card)

    @staticmethod
    def _icon(name: str):
        from PySide6.QtGui import QIcon, QPixmap
        from PySide6.QtCore import QByteArray
        from PySide6.QtGui import QPainter
        from PySide6.QtSvg import QSvgRenderer
        from lucide_icons import icon_svg

        svg = icon_svg(name, color="#477da9")
        renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        pixmap = QPixmap(22, 22)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return QIcon(pixmap)

    def _load_settings(self) -> None:
        settings = self.config_manager.section("download_gui")
        workflow = self.config_manager.section("workflow")
        root_destination = self.config_manager.get("recording_destination", "")
        match_destination = str(workflow.get("match_destination", "") or "")
        self.destination_edit.setText(str(match_destination or settings.get("dest") or root_destination or ""))
        self.days_spin.setValue(max(1, min(730, int(settings.get("days", 7) or 7))))
        self.ip_edit.setText(str(settings.get("ip", "") or ""))
        self.rescan_check.setChecked(bool(settings.get("rescan", False)))
        self.settings_status_label.setText("Settings loaded")
        self.settings_status_label.setToolTip(f"Configuration file: {self.config_manager.path}")
        self._update_action_states()

    def set_match_destination(self, destination: str) -> None:
        """Use the folder selected in Match Setup as the download destination."""
        value = str(destination or "").strip()
        if value and hasattr(self, "destination_edit"):
            self.destination_edit.setText(value)
            self._save_settings()

    def _save_settings(self, *, require_destination: bool = False) -> bool:
        destination = self.destination_edit.text().strip()
        if require_destination and not destination:
            show_themed_message(self, "Destination required", "Choose a folder for the downloaded recordings.", kind="warning")
            return False
        values = {
            "dest": str(Path(destination).expanduser()) if destination else "",
            "days": self.days_spin.value(),
            "ip": self.ip_edit.text().strip(),
            "rescan": self.rescan_check.isChecked(),
        }
        try:
            self.config_manager.update_section("download_gui", values)
        except OSError as exc:
            self.settings_status_label.setText("Save failed")
            show_themed_message(self, "Settings not saved", f"Could not save Camera Download settings:\n{exc}", kind="error")
            return False
        self.settings_status_label.setText("Settings saved")
        self.settings_status_label.setToolTip(f"Saved to: {self.config_manager.path}")
        return True

    def _browse_destination(self) -> None:
        start = self.destination_edit.text().strip()
        if not Path(start).is_dir():
            start = str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Choose download destination", start)
        if chosen:
            self.destination_edit.setText(chosen)
            self._save_settings()

    def _destination(self) -> Path:
        """Return the user-selected match folder."""
        return Path(self.destination_edit.text().strip()).expanduser()

    def _raw_files_destination(self) -> Path:
        """Return the source folder without nesting Raw Files twice."""
        destination = self._destination()
        if destination.name.casefold() == "raw files":
            return destination
        return destination / "Raw Files"

    def search_recordings(self) -> None:
        if self._active_task_id:
            return
        if not self._save_settings(require_destination=True):
            return

        self._camera = None
        self._recordings.clear()
        self._populate_recordings()
        self.discovery_progress.setValue(0)
        self.transfer_progress.setValue(0)
        self.discovery_status.setText("Starting camera search")
        self.transfer_status.setText("Waiting")
        self.status_label.setText("Searching for a verified XbotGo Falcon.")
        self._start_task(
            "camera-search",
            lambda cancel, report: self.camera_service.search_recordings(
                destination=self._raw_files_destination(),
                days_back=self.days_spin.value(),
                preferred_ip=self.ip_edit.text().strip(),
                rescan=self.rescan_check.isChecked(),
                cancel=cancel,
                report=report,
            ),
            resource_key="falcon-camera-search",
        )

    def select_latest_recording(self) -> bool:
        """Select the newest camera recording using Falcon-supplied timestamps."""
        if not self._recordings:
            return False
        dated = [recording for recording in self._recordings if recording.recorded_at is not None]
        if not dated:
            self.logger.warning("Latest-recording selection unavailable: Falcon returned no recording timestamps.")
            return False
        latest = max(dated, key=lambda recording: recording.recorded_at)
        for row, recording in enumerate(self._recordings):
            if recording is latest:
                self.recording_table.clearSelection()
                self.recording_table.selectRow(row)
                self.recording_table.scrollToItem(self.recording_table.item(row, 0))
                return True
        return False

    def download_recordings(self, *, only_missing: bool) -> None:
        if self._active_task_id:
            return
        if not self._camera:
            show_themed_message(self, "Search first", "Search for the Falcon and load its recordings before downloading.")
            return
        if not self._save_settings(require_destination=True):
            return

        if only_missing:
            selected = [item for item in self._recordings if not item.is_downloaded]
        else:
            selected = self._selected_recordings()

        if not selected:
            message = "Select at least one recording." if not only_missing else "There are no missing recordings to download."
            self.status_label.setText(message)
            return

        self._start_download_batch(selected, resuming=False)

    def _selected_recordings(self) -> list[Recording]:
        rows = sorted({index.row() for index in self.recording_table.selectionModel().selectedRows()})
        return [self._recordings[row] for row in rows if 0 <= row < len(self._recordings)]

    def _has_partial_download(self, recording: Recording) -> bool:
        destination = self._raw_files_destination()
        paths = [destination / f"{recording.filename}.part"]
        paths.extend(destination / ".data" / f"{name}.part" for name in recording.sidecar_files)
        for path in paths:
            try:
                if path.is_file() and path.stat().st_size > 0:
                    return True
            except OSError:
                continue
        return False

    def resume_selected(self) -> None:
        if self._active_task_id:
            return
        if not self._camera:
            self.status_label.setText("Search for the Falcon and select a recording first.")
            return
        if not self._save_settings(require_destination=True):
            return
        selected = [item for item in self._selected_recordings() if self._has_partial_download(item)]
        if not selected:
            self.status_label.setText("Select a recording with a partial download to resume.")
            return
        self._start_download_batch(selected, resuming=True)

    def _start_download_batch(self, selected: list[Recording], *, resuming: bool) -> None:
        self.transfer_progress.setValue(0)
        self.transfer_status.setText("Preparing to resume" if resuming else "Preparing downloads")
        self.timing_label.setText("Elapsed 00:00 · ETA calculating")
        action = "Resuming" if resuming else "Starting"
        self.status_label.setText(f"{action} {len(selected)} recording download(s).")
        self._start_task(
            "camera-download",
            lambda cancel, report: self.camera_service.download_recordings(
                camera=self._camera,
                recordings=tuple(selected),
                destination=self._raw_files_destination(),
                cancel=cancel,
                report=report,
            ),
            resource_key=f"falcon-download:{self._raw_files_destination().resolve()}",
        )

    def _start_task(self, operation: str, function, *, resource_key: str) -> None:
        try:
            task_id = self.task_manager.start(operation, function, resource_key=resource_key)
        except ActiveTaskConflict as exc:
            self.status_label.setText(str(exc))
            return
        self._active_task_id = task_id
        self._active_operation = operation
        self._set_running(True)

    def stop_task(self) -> None:
        if not self._active_task_id:
            return
        self.task_manager.cancel(self._active_task_id)
        self.status_label.setText("Stopping operation. Any completed files are kept and partial downloads can resume.")

    def open_destination(self) -> None:
        destination = self._raw_files_destination()
        if not destination.is_dir():
            show_themed_message(self, "Folder not found", "The Raw Files folder has not been created yet. Download a recording first.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(destination.resolve())))

    def _set_running(self, running: bool) -> None:
        self.search_button.setEnabled(not running)
        self.download_missing_button.setEnabled(not running and bool(self._recordings))
        self.download_selected_button.setEnabled(not running and bool(self._recordings))
        has_partial_selection = any(
            self._has_partial_download(item) for item in self._selected_recordings()
        )
        self.resume_button.setEnabled(not running and has_partial_selection)
        self.stop_button.setEnabled(running)

    def _update_action_states(self) -> None:
        running = bool(self._active_task_id)
        self._set_running(running)

    def _populate_recordings(self) -> None:
        self.recording_table.setRowCount(0)
        for recording in self._recordings:
            row = self.recording_table.rowCount()
            self.recording_table.insertRow(row)
            recorded_at = recording.recorded_at
            values = (
                recorded_at.strftime("%Y-%m-%d") if recorded_at else recording.day,
                recorded_at.strftime("%H:%M:%S") if recorded_at else "",
                recording.filename,
                _human_bytes(recording.size_bytes),
                f"{recording.duration_seconds / 60:.0f} min" if recording.duration_seconds else "",
                recording.match_name or "",
                "Downloaded" if recording.is_downloaded else "To download",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (0, 1, 3, 4, 6):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.recording_table.setItem(row, column, item)
        count = len(self._recordings)
        total = sum(item.size_bytes or 0 for item in self._recordings)
        self.recording_count_label.setText(
            f"{count} recording(s) · {_human_bytes(total)}" if count else "No recordings loaded"
        )
        self._update_action_states()

    def _on_task_changed(self, snapshot: TaskSnapshot) -> None:
        if snapshot.task_id != self._active_task_id:
            return
        if snapshot.state in (TaskState.QUEUED, TaskState.RUNNING, TaskState.CANCELLING):
            self._set_running(True)
            if snapshot.progress:
                progress = snapshot.progress
                self.transfer_status.setText(progress.stage)
                if progress.message:
                    self.status_label.setText(progress.message)
                if progress.elapsed_seconds is not None:
                    elapsed = _format_duration(progress.elapsed_seconds)
                    if self._active_operation == "camera-download":
                        remaining = (
                            f"~{_format_duration(progress.remaining_seconds)}"
                            if progress.remaining_seconds is not None else "calculating"
                        )
                        self.timing_label.setText(f"Elapsed {elapsed} · ETA {remaining}")
                    else:
                        self.timing_label.setText(f"Elapsed {elapsed}")
                if progress.fraction is not None:
                    value = int(max(0.0, min(1.0, progress.fraction)) * 1000)
                    self.transfer_progress.setValue(value)
                    if self._active_operation == "camera-search":
                        self.discovery_progress.setValue(value)
            if snapshot.state == TaskState.CANCELLING:
                self.stop_button.setEnabled(False)
                self.status_label.setText("Stopping. The current network request will finish before the task exits.")
            return

        if snapshot.finished_at is not None:
            if snapshot.state == TaskState.CANCELLED:
                self.status_label.setText("Operation stopped. Completed downloads are kept; partial files can resume.")
                if self._active_operation == "camera-search":
                    self.search_failed.emit("Camera search was cancelled before any recordings were loaded.")
            elif snapshot.state == TaskState.FAILED:
                self.status_label.setText(f"Camera search failed: {snapshot.error or 'Unknown error'}")
                self.status_label.setStyleSheet("font-weight: 700;")
                if self._active_operation == "camera-search":
                    self.search_failed.emit(snapshot.error or "Camera search failed.")
            self._active_task_id = None
            self._active_operation = None
            self._set_running(False)

    def _on_task_result(self, task_id: str, result) -> None:
        if task_id != self._active_task_id:
            return
        if isinstance(result, CameraSearchResult):
            self._camera = result.camera
            if self._camera is not None:
                # The Falcon may receive a new DHCP address; remember the
                # verified address so the next search tries it first.
                self.ip_edit.setText(self._camera.ip_address)
                self._save_settings()
            self._recordings = list(result.recordings)
            self._populate_recordings()

            # A completed search has delivered its result. Release the page's
            # active-task guard before emitting recordings_loaded, because the
            # Match Setup callback may immediately begin the selected download.
            self._active_task_id = None
            self._active_operation = None
            self._set_running(False)

            if self._camera is None:
                self.discovery_status.setText("Falcon not found")
                self.status_label.setText(
                    "FALCON NOT FOUND — check that the camera is powered on and connected to the same Wi-Fi network."
                )
                self.status_label.setStyleSheet("font-weight: 700;")
                self.recordings_loaded.emit()
                show_themed_message(
                    self,
                    "Falcon not found",
                    (
                        "No verified XbotGo Falcon was found on the connected local networks.\n\n"
                        "Check camera power and Wi-Fi, confirm the PC is on the same network, "
                        "or enter the Falcon's IP address and search again."
                    ),
                    kind="warning",
                )
            elif not self._recordings:
                self.discovery_status.setText(f"Falcon connected at {self._camera.ip_address}")
                self.status_label.setText(
                    f"FALCON CONNECTED — no recordings found in the last {self.days_spin.value()} day(s). "
                    "Increase Days to search or enable Rescan all recordings."
                )
                self.status_label.setStyleSheet("font-weight: 700;")
                self.recordings_loaded.emit()
                show_themed_message(
                    self,
                    "Falcon connected, but no recordings were found",
                    (
                        f"The Falcon was verified at {self._camera.ip_address}, but it returned no recordings "
                        f"from the last {self.days_spin.value()} day(s).\n\n"
                        "Increase Days to search or enable Rescan all recordings, then search again."
                    ),
                    kind="warning",
                )
            else:
                self.discovery_status.setText(f"Falcon verified at {self._camera.ip_address}")
                self.status_label.setText(
                    f"Found {len(self._recordings)} recording(s). Review the list and download the required files."
                )
                self.status_label.setStyleSheet("font-weight: 700;")
                self.recordings_loaded.emit()
            return

        if isinstance(result, DownloadBatchResult):
            outcome_by_name = {item.filename: item for item in result.items}
            updated = []
            for recording in self._recordings:
                outcome = outcome_by_name.get(recording.filename)
                if outcome and outcome.status == "failed":
                    updated.append(replace(recording, is_downloaded=False))
                else:
                    updated.append(
                        replace(
                            recording,
                            is_downloaded=self.camera_service._video_present(result.destination, recording)
                            and all((result.destination / ".data" / name).is_file() for name in recording.sidecar_files),
                            local_path=result.destination / recording.filename,
                        )
                    )
            self._recordings = updated
            self._populate_recordings()
            self.transfer_progress.setValue(1000)
            self.transfer_status.setText("Download batch complete")
            self.status_label.setText(
                f"Download finished: {result.succeeded_count} successful, {result.failed_count} failed."
            )
            summary = (
                f"Successful: {result.succeeded_count}\n"
                f"Failed: {result.failed_count}\n\n"
                f"Saved to:\n{result.destination}"
            )
            title = "Download complete" if result.failed_count == 0 else "Download finished with errors"
            if result.failed_count:
                self._show_themed_dialog(title, summary, accept_text="OK")
            # Only hand a recording to Match Workflow after its MP4 and every
            # required sidecar are present. A partially successful batch must
            # not bypass the validation stage.
            batch_names = {
                item.filename for item in result.items
                if getattr(item, "status", "") != "failed"
            }
            fully_downloaded = [
                recording for recording in self._recordings
                if recording.filename in batch_names
                and recording.is_downloaded
                and recording.local_path is not None
                and recording.local_path.is_file()
            ]
            if fully_downloaded and result.failed_count == 0:
                self.recording_downloaded.emit(str(fully_downloaded[0].local_path))
            elif result.failed_count == 0:
                self._show_themed_dialog(
                    "Download could not be validated",
                    "The download task finished, but the MP4 and all required sidecar files "
                    "could not be verified. The next workflow stage has not been opened.",
                    accept_text="OK",
                )

    def _on_task_failed(self, task_id: str, error: str) -> None:
        if task_id == self._active_task_id:
            self.status_label.setText(f"Camera operation failed: {error}")

    def _on_prompt_requested(self, task_id: str, prompt) -> None:
        if task_id != self._active_task_id or prompt is None:
            if prompt is not None:
                prompt.resolve(False)
            return
        answer = self._show_themed_dialog(
            prompt.title,
            prompt.message,
            accept_text="Try again",
            reject_text="Cancel",
        )
        prompt.resolve(answer)

    def _show_themed_dialog(
        self,
        title: str,
        message: str,
        *,
        accept_text: str = "OK",
        reject_text: str | None = None,
    ) -> bool:
        title_text = title.casefold()
        kind = "warning" if reject_text or "error" in title_text else (
            "success" if "complete" in title_text else "info"
        )
        return show_themed_action_dialog(
            self,
            title,
            message,
            accept_text=accept_text,
            reject_text=reject_text,
            kind=kind,
        )

    def _on_task_log(self, task_id: str, level: str, message: str) -> None:
        if task_id != self._active_task_id:
            return
        self.logger.log(getattr(logging, level.upper(), logging.INFO), f"Camera Download: {message}")
