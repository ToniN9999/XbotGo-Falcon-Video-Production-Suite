"""Native Qt Highlight Generation page and marker editor dialog."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QProcess, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from xbotgo.ui.dialogs import (
    apply_dialog_theme,
    ask_themed_question,
    dialog_colors,
    get_themed_text,
    show_themed_message,
)
from xbotgo.core.errors import ActiveTaskConflict, ValidationError
from xbotgo.core.models import (
    ClipGenerationResult,
    ClipPlan,
    MarkerEvent,
    MarkerReviewResult,
    TaskSnapshot,
    TaskState,
)


def _qt_icon(name: str, parent: QWidget | None = None):
    from PySide6.QtGui import QIcon, QPainter, QPixmap
    from PySide6.QtCore import QByteArray
    from PySide6.QtSvg import QSvgRenderer
    from lucide_icons import icon_svg

    color = dialog_colors(parent)["accent"]
    renderer = QSvgRenderer(QByteArray(icon_svg(name, color=color).encode("utf-8")))
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def _time_text(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total_ms = max(0, int(round(float(seconds) * 1000)))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d}.{milliseconds:03d}"


def _clock_text(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _parse_marker_time(value: str) -> float:
    text = value.strip()
    if not text:
        raise ValueError("Enter a marker time in seconds or HH:MM:SS.mmm format.")
    try:
        seconds = float(text)
    except ValueError:
        parts = text.split(":")
        if len(parts) != 3:
            raise ValueError("Use seconds or HH:MM:SS.mmm format.")
        try:
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds_part = float(parts[2])
        except ValueError as exc:
            raise ValueError("The marker time is not valid.") from exc
        if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds_part < 60:
            raise ValueError("Enter a valid non-negative time.")
        seconds = hours * 3600 + minutes * 60 + seconds_part
    if seconds < 0:
        raise ValueError("Marker time cannot be negative.")
    return seconds


class MarkerEditorDialog(QDialog):
    """Edit marker points without modifying the original Falcon .mark file."""

    def __init__(self, review: MarkerReviewResult, marker_service, media_tools, settings: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit marker points")
        self.setMinimumSize(820, 560)
        self.resize(980, 660)
        self.marker_service = marker_service
        self.media_tools = media_tools
        self.settings = dict(settings)
        self.review = review
        self.markers = list(review.markers)
        self._has_unsaved_changes = False
        self._build_ui()
        apply_dialog_theme(self, parent)
        self._populate()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        heading = QLabel(self.review.source_video.name)
        heading.setObjectName("cardTitle")
        root.addWidget(heading)
        self.description = QLabel(
            "Edits are saved separately. The original Falcon .mark file is never changed."
        )
        self.description.setObjectName("muted")
        self.description.setWordWrap(True)
        root.addWidget(self.description)

        self.table = QTableWidget(0, 4)
        self.table.setObjectName("markerEditTable")
        self.table.setHorizontalHeaderLabels(["Marker", "Type", "Time", "Track frame"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.play_button = QPushButton("Play clip")
        self.play_button.setObjectName("secondaryButton")
        self.play_button.setIcon(_qt_icon("circle-play", self))
        self.edit_button = QPushButton("Edit time")
        self.edit_button.setObjectName("secondaryButton")
        self.edit_button.setIcon(_qt_icon("pencil", self))
        self.add_button = QPushButton("Add click marker")
        self.add_button.setObjectName("secondaryButton")
        self.add_button.setIcon(_qt_icon("plus-circle", self))
        self.remove_button = QPushButton("Remove")
        self.remove_button.setObjectName("secondaryButton")
        self.remove_button.setIcon(_qt_icon("trash-2", self))
        for button in (self.play_button, self.edit_button, self.add_button, self.remove_button):
            button.setProperty("compactCameraButton", True)
            button.setFixedHeight(36)
            actions.addWidget(button)
        actions.addStretch(1)
        root.addLayout(actions)

        footer = QHBoxLayout()
        self.restore_button = QPushButton("Restore original")
        self.restore_button.setObjectName("secondaryButton")
        self.restore_button.setIcon(_qt_icon("rotate-ccw", self))
        self.save_button = QPushButton("Save marker edits")
        self.save_button.setObjectName("secondaryButton")
        self.save_button.setIcon(_qt_icon("save", self))
        self.save_close_button = QPushButton("Save and close")
        self.save_close_button.setObjectName("primaryButton")
        self.save_close_button.setIcon(_qt_icon("check", self))
        footer.addWidget(self.restore_button)
        footer.addStretch(1)
        footer.addWidget(self.save_button)
        footer.addWidget(self.save_close_button)
        for button in (self.restore_button, self.save_button, self.save_close_button):
            button.setProperty("compactCameraButton", True)
            button.setFixedHeight(36)
        root.addLayout(footer)

        self.play_button.clicked.connect(self._play_selected)
        self.edit_button.clicked.connect(self._edit_selected)
        self.add_button.clicked.connect(self._add_marker)
        self.remove_button.clicked.connect(self._remove_selected)
        self.restore_button.clicked.connect(self._restore_original)
        self.save_button.clicked.connect(lambda: self._save(close_after=False))
        self.save_close_button.clicked.connect(lambda: self._save(close_after=True))
        self.table.itemSelectionChanged.connect(self._update_actions)

    def _populate(self, select_marker_id: str | None = None) -> None:
        self.table.setRowCount(0)
        for marker in sorted(self.markers, key=lambda item: (item.timestamp_seconds, int(item.marker_id))):
            row = self.table.rowCount()
            self.table.insertRow(row)
            track = str(marker.track_match.frame) if marker.track_match else "—"
            values = (marker.marker_id, marker.marker_type, _time_text(marker.timestamp_seconds), track)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (0, 2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)
            if select_marker_id == marker.marker_id:
                self.table.selectRow(row)
        self.description.setText(
            f"{len(self.markers)} marker(s) · "
            f"{'Edited overlay active' if self.review.using_edited_markers else 'Original Falcon markers active'} · "
            "The original .mark file is never modified."
        )
        self._update_actions()

    def _selected_marker(self) -> MarkerEvent | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        row = rows[0].row()
        marker_item = self.table.item(row, 0)
        if marker_item is None:
            return None
        marker_id = marker_item.text()
        return next((item for item in self.markers if item.marker_id == marker_id), None)

    def _update_actions(self) -> None:
        selected = self._selected_marker() is not None
        self.play_button.setEnabled(selected)
        self.edit_button.setEnabled(selected)
        self.remove_button.setEnabled(selected)
        self.restore_button.setEnabled(self.review.using_edited_markers or self._has_unsaved_changes)

    def _edit_selected(self) -> None:
        marker = self._selected_marker()
        if marker is None:
            return
        value, accepted = get_themed_text(
            self,
            "Edit marker time",
            "Enter seconds or HH:MM:SS.mmm:",
            text=_time_text(marker.timestamp_seconds),
        )
        if not accepted:
            return
        try:
            seconds = _parse_marker_time(value)
        except ValueError as exc:
            show_themed_message(self, "Invalid marker time", str(exc), kind="warning")
            return
        if seconds > self.review.duration_seconds:
            show_themed_message(self, "Invalid marker time", "The marker time is beyond the end of the recording.", kind="warning")
            return
        self.markers = [
            MarkerEvent(item.marker_id, item.marker_type, seconds, None)
            if item.marker_id == marker.marker_id else item
            for item in self.markers
        ]
        self._has_unsaved_changes = True
        self._populate(marker.marker_id)

    def _add_marker(self) -> None:
        value, accepted = get_themed_text(
            self,
            "Add click marker",
            "Enter seconds or HH:MM:SS.mmm:",
        )
        if not accepted:
            return
        try:
            seconds = _parse_marker_time(value)
        except ValueError as exc:
            show_themed_message(self, "Invalid marker time", str(exc), kind="warning")
            return
        if seconds > self.review.duration_seconds:
            show_themed_message(self, "Invalid marker time", "The marker time is beyond the end of the recording.", kind="warning")
            return
        next_id = max((int(item.marker_id) for item in self.markers), default=0) + 1
        marker = MarkerEvent(str(next_id), "click", seconds)
        self.markers.append(marker)
        self._has_unsaved_changes = True
        self._populate(marker.marker_id)

    def _remove_selected(self) -> None:
        marker = self._selected_marker()
        if marker is None:
            return
        self.markers = [item for item in self.markers if item.marker_id != marker.marker_id]
        self._has_unsaved_changes = True
        self._populate()

    def _play_selected(self) -> None:
        marker = self._selected_marker()
        if marker is None:
            return
        try:
            ffplay = self.media_tools.require("ffplay")
            before = float(self.settings.get("before_seconds", 10))
            after = float(self.settings.get("after_seconds", 3))
            start = max(0.0, marker.timestamp_seconds - before)
            end = min(self.review.duration_seconds, marker.timestamp_seconds + after)
            if end <= start:
                raise ValidationError("The selected marker does not produce a valid preview window.")
            started = QProcess.startDetached(
                str(ffplay),
                [
                    "-fs", "-autoexit", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
                    str(self.review.source_video),
                ],
            )
            succeeded = started[0] if isinstance(started, tuple) else bool(started)
            if not succeeded:
                raise RuntimeError("FFplay could not be started.")
        except Exception as exc:
            show_themed_message(self, "Could not play preview", str(exc), kind="warning")

    def _restore_original(self) -> None:
        confirmed = ask_themed_question(
            self,
            "Restore original markers",
            "This will delete the saved modified .mark.edits.json file and discard any unsaved edits in this dialog. "
            "The original Falcon .mark file will be reloaded. This cannot be undone. Continue?",
            accept_text="Restore original",
            reject_text="Cancel",
            kind="warning",
        )
        if not confirmed:
            return
        try:
            self.review = self.marker_service.restore_original(self.review.source_video)
            self.markers = list(self.review.markers)
            self._has_unsaved_changes = False
            self._populate()
        except Exception as exc:
            show_themed_message(self, "Could not restore original markers", str(exc), kind="error")

    def _save(self, *, close_after: bool) -> None:
        try:
            if self._has_unsaved_changes:
                self.review = self.marker_service.save_edits(self.review.source_video, self.markers)
                self.markers = list(self.review.markers)
                self._has_unsaved_changes = False
                self._populate()
            if close_after:
                self.accept()
            elif not self._has_unsaved_changes:
                self.description.setText(
                    f"{len(self.markers)} marker(s) · "
                    f"{'Edited overlay saved' if self.review.using_edited_markers else 'Original Falcon markers active'}."
                )
        except Exception as exc:
            show_themed_message(self, "Could not save marker edits", str(exc), kind="error")


class HighlightGenerationPage(QWidget):
    """Review Falcon markers, preview clip windows and generate individual clips."""

    def __init__(
        self,
        config_manager,
        marker_service,
        clip_service,
        task_manager,
        logger: logging.Logger | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_manager = config_manager
        self.marker_service = marker_service
        self.clip_service = clip_service
        self.task_manager = task_manager
        self.logger = logger or logging.getLogger("xbotgo.highlights.ui")
        self._review: MarkerReviewResult | None = None
        self._plan: ClipPlan | None = None
        self._active_task_id: str | None = None
        self._active_operation: str | None = None
        self._loading_settings = True
        self._build_ui()
        self._settings_save_timer = QTimer(self)
        self._settings_save_timer.setSingleShot(True)
        self._settings_save_timer.setInterval(400)
        self._settings_save_timer.timeout.connect(self._save_automatic_settings)
        self._load_settings()
        self._loading_settings = False
        self._set_sidecar_status(None)

        self.task_manager.task_changed.connect(self._on_task_changed)
        self.task_manager.result_ready.connect(self._on_task_result)
        self.task_manager.task_failed.connect(self._on_task_failed)
        self.task_manager.task_log.connect(self._on_task_log)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Reapply a common action height after Qt has polished and laid out the page.
        QTimer.singleShot(0, self._sync_action_button_heights)

    def _sync_action_button_heights(self) -> None:
        standard_height = self.browse_button.height()
        if standard_height <= 0:
            standard_height = self.browse_button.sizeHint().height()
        for button in (
            self.browse_button,
            self.output_browse,
            self.load_button,
            self.edit_button,
            self.preview_button,
            self.play_button,
            self.generate_button,
            self.stop_button,
        ):
            button.setFixedHeight(standard_height)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        source_card = QFrame()
        source_card.setObjectName("card")
        source_layout = QVBoxLayout(source_card)
        source_layout.setContentsMargins(16, 14, 16, 14)
        source_layout.setSpacing(9)
        source_title = QLabel("Source recording")
        source_title.setObjectName("cardTitle")
        source_layout.addWidget(source_title)
        source_description = QLabel(
            "Selecting an MP4 does not inspect its sidecars. Use Load / validate markers to check the matching .mark and .track files."
        )
        source_description.setObjectName("muted")
        source_description.setWordWrap(True)
        source_layout.addWidget(source_description)

        source_row = QHBoxLayout()
        self.source_edit = QLineEdit()
        self.source_edit.setPlaceholderText("Select a Falcon match recording (.mp4)")
        self.source_edit.setClearButtonEnabled(True)
        self.browse_button = QPushButton("Browse")
        self.browse_button.setObjectName("secondaryButton")
        self.browse_button.setProperty("compactCameraButton", True)
        self.browse_button.setIcon(self._icon("folder-open"))
        self.browse_button.setFixedHeight(36)
        self.browse_button.clicked.connect(self._browse_source)
        source_row.addWidget(self.source_edit, 1)
        source_row.addWidget(self.browse_button)
        source_layout.addLayout(source_row)

        sidecar_row = QHBoxLayout()
        self.mp4_status = QLabel("No MP4 selected")
        self.mark_status = QLabel(".mark pending")
        self.track_status = QLabel(".track pending")
        self.duration_status = QLabel("Duration pending")
        self.marker_count_status = QLabel("Markers: —")
        for label in (self.mp4_status, self.mark_status, self.track_status, self.duration_status, self.marker_count_status):
            label.setObjectName("muted")
            sidecar_row.addWidget(label)
        sidecar_row.addStretch(1)
        source_layout.addLayout(sidecar_row)
        root.addWidget(source_card)

        actions = QHBoxLayout()
        self.load_button = QPushButton("Load / validate markers")
        self.load_button.setObjectName("secondaryButton")
        self.load_button.setIcon(self._icon("refresh-cw"))
        self.edit_button = QPushButton("Edit marker points")
        self.edit_button.setObjectName("secondaryButton")
        self.edit_button.setIcon(self._icon("pencil"))
        self.preview_button = QPushButton("Preview clip plan")
        self.preview_button.setObjectName("secondaryButton")
        self.preview_button.setIcon(self._icon("list-video"))
        self.play_button = QPushButton("Play selected preview")
        self.play_button.setObjectName("secondaryButton")
        self.play_button.setIcon(self._icon("circle-play"))
        self.generate_button = QPushButton("Generate clips")
        self.generate_button.setObjectName("primaryButton")
        self.generate_button.setIcon(self._icon("scissors"))
        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("secondaryButton")
        self.stop_button.setIcon(self._icon("circle-stop"))
        self.stop_button.setEnabled(False)
        self.generate_button.setToolTip(
            "Completed clip files are retained. Running again after Stop skips existing clips when Overwrite is off."
        )
        for button in (self.load_button, self.edit_button, self.preview_button, self.play_button, self.generate_button, self.stop_button):
            button.setProperty("compactCameraButton", True)
            button.setFixedHeight(36)
            actions.addWidget(button)
        actions.addStretch(1)
        self.load_button.clicked.connect(self.load_markers)
        self.edit_button.clicked.connect(self.edit_markers)
        self.preview_button.clicked.connect(self.preview_plan)
        self.play_button.clicked.connect(self.play_selected_preview)
        self.generate_button.clicked.connect(self.generate_clips)
        self.stop_button.clicked.connect(self.stop_task)
        root.addLayout(actions)

        main_row = QHBoxLayout()
        main_row.setSpacing(12)
        plan_card = QFrame()
        plan_card.setObjectName("card")
        plan_layout = QVBoxLayout(plan_card)
        plan_layout.setContentsMargins(12, 12, 12, 12)
        plan_layout.setSpacing(8)
        plan_title = QLabel("Planned highlight clips")
        plan_title.setObjectName("cardTitle")
        plan_description = QLabel("Individual clips calculated from the loaded markers and current clip settings.")
        plan_description.setObjectName("muted")
        plan_description.setWordWrap(True)
        plan_layout.addWidget(plan_title)
        plan_layout.addWidget(plan_description)
        self.plan_table = QTableWidget(0, 6)
        self.plan_table.setObjectName("highlightPlanTable")
        self.plan_table.setHorizontalHeaderLabels(["Clip", "Start", "End", "Duration", "Markers merged", "Status"])
        self.plan_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.plan_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.plan_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.plan_table.verticalHeader().setVisible(False)
        self.plan_table.setAlternatingRowColors(True)
        header = self.plan_table.horizontalHeader()
        header.setMinimumSectionSize(80)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
        self.plan_table.setColumnWidth(1, 105)
        self.plan_table.setColumnWidth(2, 105)
        self.plan_table.setColumnWidth(3, 95)
        self.plan_table.setColumnWidth(4, 112)
        self.plan_table.setColumnWidth(5, 100)
        self.plan_table.verticalHeader().setDefaultSectionSize(30)
        header.setFixedHeight(36)
        # Show eight planned clips at once; further clips scroll inside the table.
        self.plan_table.setFixedHeight(36 + (8 * 30) + 4)
        self.plan_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.plan_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        plan_layout.addWidget(self.plan_table, 1)
        self.plan_summary = QLabel("Load markers and preview the planned clips.")
        self.plan_summary.setObjectName("muted")
        plan_layout.addWidget(self.plan_summary)

        settings_card = QFrame()
        settings_card.setObjectName("card")
        settings_layout = QVBoxLayout(settings_card)
        settings_layout.setContentsMargins(14, 12, 14, 12)
        settings_layout.setSpacing(8)
        settings_title = QLabel("Clip settings")
        settings_title.setObjectName("cardTitle")
        settings_layout.addWidget(settings_title)
        settings_info_row = QHBoxLayout()
        settings_hint = QLabel("Settings are automatically saved when changed.")
        settings_hint.setObjectName("muted")
        self.settings_status_label = QLabel("Settings loaded")
        self.settings_status_label.setObjectName("muted")
        settings_info_row.addWidget(settings_hint, 1)
        settings_info_row.addWidget(self.settings_status_label)
        settings_layout.addLayout(settings_info_row)

        self.before_spin = self._number_setting(10, 600, 1)
        self.after_spin = self._number_setting(3, 600, 1)
        self.merge_spin = self._number_setting(8, 600, 1)
        self.track_spin = self._number_setting(0.15, 10, 2, step=0.01)
        settings_grid = QVBoxLayout()
        for label, control in (
            ("Seconds before marker", self.before_spin),
            ("Seconds after marker", self.after_spin),
            ("Merge gap (seconds)", self.merge_spin),
            ("Track tolerance (seconds)", self.track_spin),
        ):
            row = QHBoxLayout()
            text = QLabel(label)
            row.addWidget(text, 1)
            row.addWidget(control)
            settings_grid.addLayout(row)
        settings_layout.addLayout(settings_grid)

        output_folder_layout = QVBoxLayout()
        output_folder_layout.setSpacing(2)
        self.output_label = QLabel("Output folder")
        output_folder_layout.addWidget(self.output_label)
        output_row = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Highlights Clips")
        self.output_browse = QPushButton("Browse")
        self.output_browse.setObjectName("secondaryButton")
        self.output_browse.setProperty("compactCameraButton", True)
        self.output_browse.setIcon(self._icon("folder-open"))
        self.output_browse.setFixedHeight(36)
        self.output_browse.clicked.connect(self._browse_output)
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(self.output_browse)
        output_folder_layout.addLayout(output_row)
        settings_layout.addLayout(output_folder_layout)
        self.output_folder_layout = output_folder_layout

        self.include_start_check = QCheckBox("Include start markers")
        self.require_track_check = QCheckBox("Require track validation")
        self.overwrite_check = QCheckBox("Overwrite existing highlight clips")
        self.overwrite_check.setToolTip(
            "When unchecked, already-generated clip files are skipped. After Stop, Generate clips continues with the remaining clips."
        )
        options_row = QHBoxLayout()
        options_row.setSpacing(10)
        options_row.addWidget(self.include_start_check)
        options_row.addWidget(self.require_track_check)
        options_row.addWidget(self.overwrite_check)
        settings_layout.addLayout(options_row)
        main_row.addWidget(plan_card, 6)
        main_row.addWidget(settings_card, 4)
        root.addLayout(main_row, 1)

        progress_card = QFrame()
        progress_card.setObjectName("card")
        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setContentsMargins(16, 12, 16, 12)
        progress_layout.setSpacing(7)
        progress_title = QLabel("Generation progress")
        progress_title.setObjectName("cardTitle")
        progress_layout.addWidget(progress_title)

        current_row = QHBoxLayout()
        current_row.addWidget(QLabel("Current clip"))
        self.current_progress_label = QLabel("0%")
        self.current_progress_label.setObjectName("muted")
        current_row.addStretch(1)
        current_row.addWidget(self.current_progress_label)
        self.current_elapsed_label = QLabel("Elapsed 00:00")
        self.current_elapsed_label.setObjectName("muted")
        current_row.addWidget(self.current_elapsed_label)
        progress_layout.addLayout(current_row)
        self.current_progress = QProgressBar()
        self.current_progress.setRange(0, 1000)
        progress_layout.addWidget(self.current_progress)

        overall_row = QHBoxLayout()
        overall_row.addWidget(QLabel("Overall progress"))
        self.overall_progress_label = QLabel("0%")
        self.overall_progress_label.setObjectName("muted")
        overall_row.addStretch(1)
        overall_row.addWidget(self.overall_progress_label)
        self.overall_elapsed_label = QLabel("Elapsed 00:00 · Remaining —")
        self.overall_elapsed_label.setObjectName("muted")
        overall_row.addWidget(self.overall_elapsed_label)
        progress_layout.addLayout(overall_row)
        self.overall_progress = QProgressBar()
        self.overall_progress.setRange(0, 1000)
        progress_layout.addWidget(self.overall_progress)
        self.status_label = QLabel("Select a recording to begin.")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        progress_layout.addWidget(self.status_label)
        root.addWidget(progress_card)

        for control in (self.before_spin, self.after_spin, self.merge_spin):
            control.valueChanged.connect(self._settings_changed)
        self.output_edit.textChanged.connect(self._settings_changed)
        self.overwrite_check.toggled.connect(self._settings_changed)
        self.track_spin.valueChanged.connect(self._marker_validation_changed)
        self.include_start_check.toggled.connect(self._marker_validation_changed)
        self.require_track_check.toggled.connect(self._marker_validation_changed)
        self.source_edit.textChanged.connect(self._source_changed)
        self.plan_table.itemSelectionChanged.connect(self._update_actions)
        self._update_actions()

    @staticmethod
    def _number_setting(value: float, maximum: float, decimals: int, step: float = 1.0) -> QDoubleSpinBox:
        control = QDoubleSpinBox()
        control.setRange(0, maximum)
        control.setDecimals(decimals)
        control.setSingleStep(step)
        control.setValue(value)
        control.setFixedWidth(110)
        return control

    def _icon(self, name: str):
        return _qt_icon(name, self)

    def hideEvent(self, event) -> None:
        # Flush a debounced settings change when the user switches tabs or closes the app.
        if hasattr(self, "_settings_save_timer") and self._settings_save_timer.isActive():
            self._save_settings(show_message=False)
        super().hideEvent(event)

    def _load_settings(self) -> None:
        settings = self.config_manager.section("highlights")
        self.before_spin.setValue(float(settings.get("before_seconds", 10)))
        self.after_spin.setValue(float(settings.get("after_seconds", 3)))
        self.merge_spin.setValue(float(settings.get("highlight_merge_gap_seconds", 8)))
        self.track_spin.setValue(float(settings.get("track_max_match_delta_seconds", 0.15)))
        self.output_edit.setText(str(settings.get("output_folder", "Highlights Clips")))
        self.include_start_check.setChecked(bool(settings.get("include_start_marker", False)))
        self.require_track_check.setChecked(bool(settings.get("require_track_file", True)))
        self.overwrite_check.setChecked(bool(settings.get("overwrite", False)))
        workflow = self.config_manager.section("workflow")
        full_match = self.config_manager.section("full_match")
        candidate = str(workflow.get("source_video", "") or full_match.get("source_video", ""))
        if candidate and Path(candidate).is_file():
            self.source_edit.setText(candidate)

    def _current_settings(self) -> dict:
        return {
            "before_seconds": self.before_spin.value(),
            "after_seconds": self.after_spin.value(),
            "highlight_merge_gap_seconds": self.merge_spin.value(),
            "track_max_match_delta_seconds": self.track_spin.value(),
            "output_folder": self.output_edit.text().strip() or "Highlights Clips",
            "marker_types": ["click"],
            "include_start_marker": self.include_start_check.isChecked(),
            "require_track_file": self.require_track_check.isChecked(),
            "overwrite": self.overwrite_check.isChecked(),
        }

    def _save_settings(self, *, show_message: bool) -> bool:
        if hasattr(self, "_settings_save_timer"):
            self._settings_save_timer.stop()
        values = self._current_settings()
        for key in ("before_seconds", "after_seconds", "highlight_merge_gap_seconds", "track_max_match_delta_seconds"):
            if float(values[key]) < 0:
                show_themed_message(self, "Invalid clip setting", f"{key.replace('_', ' ')} cannot be negative.", kind="warning")
                return False
        try:
            self.config_manager.update_section("highlights", values)
        except OSError as exc:
            self.settings_status_label.setText("Settings not saved")
            self.settings_status_label.setToolTip(str(exc))
            self.logger.exception("Could not save Highlight Generation settings.")
            return False
        self.settings_status_label.setText("Settings saved")
        self.settings_status_label.setToolTip(str(self.config_manager.path))
        if show_message:
            self.status_label.setText("Clip settings saved.")
        return True

    def _settings_changed(self, *_args) -> None:
        if self._loading_settings:
            return
        self._plan = None
        self.plan_summary.setText("Settings changed. Preview the clip plan again before generating.")
        self.settings_status_label.setText("Saving settings…")
        self._settings_save_timer.start()
        self._update_actions()

    def _save_automatic_settings(self) -> None:
        if self._loading_settings or self._active_task_id:
            return
        self._save_settings(show_message=False)

    def _marker_validation_changed(self, *_args) -> None:
        self._settings_changed()
        if self._review is not None:
            self._review = None
            self._set_sidecar_status(None)
            self._populate_plan(None)
            self.status_label.setText(
                "Marker inclusion or track-validation settings changed. Reload markers before previewing."
            )

    def _source_changed(self, *_args) -> None:
        self._review = None
        self._plan = None
        self._set_sidecar_status(None)
        self._populate_plan(None)
        self._update_actions()

    def _browse_source(self) -> None:
        start = self.source_edit.text().strip()
        if not Path(start).is_file():
            start = str(Path.home())
        chosen, _ = QFileDialog.getOpenFileName(
            self, "Select Falcon recording", start, "MP4 video (*.mp4);;All files (*.*)"
        )
        if chosen:
            self.source_edit.setText(chosen)

    def _browse_output(self) -> None:
        current = self.output_edit.text().strip()
        start = current if Path(current).is_dir() else str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Choose highlight output folder", start)
        if chosen:
            self.output_edit.setText(chosen)

    def _set_sidecar_status(self, review: MarkerReviewResult | None) -> None:
        if review is None:
            path = Path(self.source_edit.text().strip()).expanduser()
            valid = path.is_file() and path.suffix.lower() == ".mp4"
            self.mp4_status.setText("MP4 selected · awaiting validation" if valid else "No MP4 selected")
            self.mark_status.setText(".mark pending")
            self.track_status.setText(".track pending")
            self.duration_status.setText("Duration pending")
            self.marker_count_status.setText("Markers: —")
            return
        self.mp4_status.setText("MP4 loaded")
        self.mark_status.setText("Edited markers loaded" if review.using_edited_markers else ".mark loaded")
        self.track_status.setText(".track validated" if review.track_file.is_file() else "Track validation skipped")
        self.duration_status.setText(f"Duration: {_clock_text(review.duration_seconds)}")
        self.marker_count_status.setText(f"{len(review.markers)} markers")
        if review.warnings:
            self.status_label.setText(" ".join(review.warnings))

    def load_markers(self) -> None:
        if self._active_task_id:
            return
        video_text = self.source_edit.text().strip()
        if not video_text:
            show_themed_message(self, "Select recording", "Choose a Falcon MP4 recording first.")
            return
        video = Path(video_text).expanduser()
        if not video.is_file() or video.suffix.lower() != ".mp4":
            show_themed_message(self, "Invalid recording", "Select an existing Falcon MP4 recording.", kind="warning")
            return
        if not self._save_settings(show_message=False):
            return
        self._plan = None
        self._populate_plan(None)
        self.current_progress.setValue(0)
        self.overall_progress.setValue(0)
        self.mp4_status.setText("MP4 selected")
        self.mark_status.setText("Checking .mark…")
        self.track_status.setText("Checking .track…")
        self.duration_status.setText("Checking duration…")
        self.status_label.setText("Checking the marker file, matching track frames and recording duration…")
        self._start_task(
            "marker-review",
            lambda cancel, report: self._load_markers_worker(video, cancel, report),
            resource_key=f"highlight-source:{video.resolve()}",
        )

    def _load_markers_worker(self, video: Path, cancel, report):
        cancel.raise_if_cancelled()
        report.progress(None, "Loading Falcon markers", "Reading .mark and .track sidecars.")
        review = self.marker_service.load(video)
        cancel.raise_if_cancelled()
        report.progress(1.0, "Marker review ready", f"Loaded {len(review.markers)} marker(s).")
        return review

    def edit_markers(self) -> None:
        if self._active_task_id:
            return
        if self._review is None:
            show_themed_message(self, "Load markers first", "Load the Falcon markers before editing them.")
            return
        dialog = MarkerEditorDialog(
            self._review,
            self.marker_service,
            self.marker_service.media_tools,
            self._current_settings(),
            self,
        )
        result = dialog.exec()
        if result == QDialog.DialogCode.Accepted or dialog.review != self._review:
            self._review = dialog.review
            self._plan = None
            self._set_sidecar_status(self._review)
            self._populate_plan(None)
            self.plan_summary.setText("Markers saved. Building an updated clip plan…")
            self.preview_plan()

    def preview_plan(self) -> None:
        if self._active_task_id:
            return
        if self._review is None:
            show_themed_message(self, "Load markers first", "Load the Falcon markers before previewing clips.")
            return
        if not self._save_settings(show_message=False):
            return
        self.status_label.setText("Building clip plan…")
        review = self._review
        settings = self._current_settings()
        self._start_task(
            "clip-plan",
            lambda cancel, report: self._plan_worker(review, settings, cancel, report),
            resource_key=f"highlight-plan:{review.source_video}",
        )

    def _plan_worker(self, review, settings, cancel, report):
        cancel.raise_if_cancelled()
        report.progress(None, "Planning highlight clips", "Calculating pre/post windows and merged markers.")
        plan = self.clip_service.plan(review, settings)
        cancel.raise_if_cancelled()
        report.progress(1.0, "Clip plan ready", f"{len(plan.jobs)} clip(s) planned.")
        return plan

    def play_selected_preview(self) -> None:
        if self._plan is None:
            show_themed_message(self, "Preview the plan first", "Create a clip plan before playing a preview.")
            return
        rows = sorted({index.row() for index in self.plan_table.selectionModel().selectedRows()})
        if not rows or rows[0] >= len(self._plan.jobs):
            show_themed_message(self, "Select a clip", "Select a planned clip first.")
            return
        job = self._plan.jobs[rows[0]]
        try:
            ffplay = self.marker_service.media_tools.require("ffplay")
            started = QProcess.startDetached(
                str(ffplay),
                [
                    "-fs", "-autoexit", "-ss", f"{job.start_seconds:.3f}",
                    "-t", f"{job.duration_seconds:.3f}", str(self._plan.source_video),
                ],
            )
            succeeded = started[0] if isinstance(started, tuple) else bool(started)
            if not succeeded:
                raise RuntimeError("FFplay could not be started.")
        except Exception as exc:
            show_themed_message(self, "Could not play preview", str(exc), kind="warning")

    def generate_clips(self) -> None:
        if self._active_task_id:
            return
        if self._review is None or self._plan is None:
            show_themed_message(self, "Preview the plan first", "Load markers and preview the clip plan before generating.")
            return
        if not self._save_settings(show_message=False):
            return
        if self._plan.source_video != self._review.source_video:
            show_themed_message(self, "Source changed", "Reload markers and preview the clip plan for the selected recording.", kind="warning")
            return
        self.current_progress.setValue(0)
        self.overall_progress.setValue(0)
        self.current_progress_label.setText("0%")
        self.overall_progress_label.setText("0%")
        self.current_elapsed_label.setText("Elapsed 00:00")
        self.overall_elapsed_label.setText("Elapsed 00:00 · Remaining —")
        video = self._plan.source_video
        self._start_task(
            "clip-generation",
            lambda cancel, report: self.clip_service.generate(video, cancel, report),
            resource_key=f"highlight-source:{video.resolve()}",
        )

    def stop_task(self) -> None:
        if self._active_task_id:
            self.task_manager.cancel(self._active_task_id)
            self.status_label.setText("Stopping highlight operation…")

    def _start_task(self, operation: str, function, *, resource_key: str) -> None:
        try:
            task_id = self.task_manager.start(operation, function, resource_key=resource_key)
        except ActiveTaskConflict as exc:
            self.status_label.setText(str(exc))
            return
        self._active_task_id = task_id
        self._active_operation = operation
        self._set_running(True)

    def _set_running(self, running: bool) -> None:
        self.source_edit.setEnabled(not running)
        self.browse_button.setEnabled(not running)
        for control in (
            self.before_spin, self.after_spin, self.merge_spin, self.track_spin,
            self.output_edit, self.output_browse, self.include_start_check,
            self.require_track_check, self.overwrite_check,
        ):
            control.setEnabled(not running)
        self.load_button.setEnabled(not running)
        self.edit_button.setEnabled(not running and self._review is not None)
        self.preview_button.setEnabled(not running and self._review is not None)
        self.play_button.setEnabled(not running and self._plan is not None)
        self.generate_button.setEnabled(not running and self._plan is not None)
        self.stop_button.setEnabled(running)
        self.settings_status_label.setEnabled(not running)

    def _update_actions(self) -> None:
        running = bool(self._active_task_id)
        self._set_running(running)

    def _populate_plan(self, plan: ClipPlan | None) -> None:
        self.plan_table.setRowCount(0)
        if plan is None:
            self.plan_summary.setText("Load markers and preview the planned clips.")
            return
        for index, job in enumerate(plan.jobs, start=1):
            row = self.plan_table.rowCount()
            self.plan_table.insertRow(row)
            merged = max(0, len(job.marker_ids) - 1)
            status = "Exists" if job.output_path.is_file() else "Ready"
            values = (
                job.output_path.name,
                _clock_text(job.start_seconds),
                _clock_text(job.end_seconds),
                _clock_text(job.duration_seconds),
                str(merged),
                status,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (1, 2, 3, 4, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.plan_table.setItem(row, column, item)
        self.plan_summary.setText(
            f"{len(plan.jobs)} planned clip(s) from {plan.source_marker_count} marker(s); "
            f"{plan.merged_marker_count} marker(s) merged. Output: {plan.output_directory}"
        )
        if plan.jobs:
            self.plan_table.selectRow(0)

    def _on_task_changed(self, snapshot: TaskSnapshot) -> None:
        if snapshot.task_id != self._active_task_id:
            return
        if snapshot.progress is not None:
            progress = snapshot.progress
            if progress.fraction is not None:
                value = int(max(0.0, min(1.0, progress.fraction)) * 1000)
                if self._active_operation == "clip-generation":
                    self.current_progress.setValue(value)
                    self.current_progress_label.setText(f"{progress.fraction * 100:.0f}%")
                    overall_fraction = progress.overall_fraction if progress.overall_fraction is not None else progress.fraction
                    overall_value = int(max(0.0, min(1.0, overall_fraction)) * 1000)
                    self.overall_progress.setValue(overall_value)
                    self.overall_progress_label.setText(f"{overall_fraction * 100:.0f}%")
                else:
                    self.overall_progress.setValue(value)
                    self.overall_progress_label.setText(f"{progress.fraction * 100:.0f}%")
            if progress.message:
                self.status_label.setText(progress.message)
            if progress.elapsed_seconds is not None:
                elapsed = _clock_text(progress.elapsed_seconds)
                self.current_elapsed_label.setText(f"Elapsed {elapsed}")
                remaining = (
                    f" · Remaining {_clock_text(progress.remaining_seconds)}"
                    if progress.remaining_seconds is not None else " · Remaining estimating"
                )
                self.overall_elapsed_label.setText(f"Elapsed {elapsed}{remaining}")
        if snapshot.state == TaskState.CANCELLING:
            self.stop_button.setEnabled(False)
            self.status_label.setText("Cancellation requested. Waiting for the current FFmpeg operation to stop.")
        if snapshot.finished_at is not None:
            if snapshot.state == TaskState.CANCELLED:
                self.status_label.setText(
                    "Operation stopped. Completed clips are retained. Click Generate clips again to continue; "
                    "existing outputs will be skipped unless Overwrite is enabled."
                )
            elif snapshot.state == TaskState.FAILED:
                self.status_label.setText(f"Operation failed: {snapshot.error or 'Unknown error'}. See Logs for details.")
            self._active_task_id = None
            self._active_operation = None
            self._set_running(False)

    def _on_task_result(self, task_id: str, result) -> None:
        if task_id != self._active_task_id:
            return
        if isinstance(result, MarkerReviewResult):
            self._review = result
            self._plan = None
            self._set_sidecar_status(result)
            self._populate_plan(None)
            message = f"Loaded {len(result.markers)} marker(s) from {result.marker_file.parent}."
            if result.warnings:
                message += " " + " ".join(result.warnings)
            self.status_label.setText(message)
            return
        if isinstance(result, ClipPlan):
            self._plan = result
            self._populate_plan(result)
            self.overall_progress.setValue(1000)
            self.overall_progress_label.setText("100%")
            self.status_label.setText("Clip plan ready. Review the clips before generating.")
            return
        if isinstance(result, ClipGenerationResult):
            self.current_progress.setValue(1000)
            self.overall_progress.setValue(1000)
            self.current_progress_label.setText("100%")
            self.overall_progress_label.setText("100%")
            self.status_label.setText(
                f"Generated {result.clip_count} clip(s). Output folder: {result.output_directory}"
            )
            self._populate_plan(self._plan)
            show_themed_message(
                self,
                "Highlight clips complete",
                f"Processed {result.clip_count} clip(s).\n\n"
                f"Source markers: {result.source_marker_count}\n"
                f"Markers merged: {result.merged_marker_count}\n\n"
                f"Output folder:\n{result.output_directory}",
                kind="success",
            )

    def _on_task_failed(self, task_id: str, error: str) -> None:
        if task_id == self._active_task_id:
            self.status_label.setText(f"Highlight operation failed: {error}")

    def _on_task_log(self, task_id: str, level: str, message: str) -> None:
        if task_id != self._active_task_id:
            return
        log_method = getattr(self.logger, level.lower(), self.logger.info)
        log_method(message)
