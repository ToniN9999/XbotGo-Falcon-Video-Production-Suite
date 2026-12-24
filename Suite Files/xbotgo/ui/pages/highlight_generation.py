"""Native Qt Highlight Generation page and marker editor dialog."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QGridLayout,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from xbotgo.ui.pages.video_preview import VideoPreviewPanel
from xbotgo.ui.dialogs import (
    apply_dialog_theme,
    ask_themed_question,
    dialog_colors,
    get_themed_text,
    show_themed_message,
)
from xbotgo.core.errors import ActiveTaskConflict, ValidationError
from xbotgo.core.output_paths import match_output_path
from xbotgo.core.models import (
    ClipGenerationResult,
    ClipPlan,
    CombinedWorkflowPlan,
    CombinedWorkflowResult,
    ExportResult,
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
    icon = QIcon()
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Disabled, QIcon.State.Off)
    return icon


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
        self.play_button = QPushButton("Play Clip")
        self.play_button.setObjectName("secondaryButton")
        self.play_button.setIcon(_qt_icon("circle-play", self))
        self.edit_button = QPushButton("Edit Time")
        self.edit_button.setObjectName("secondaryButton")
        self.edit_button.setIcon(_qt_icon("pencil", self))
        self.add_button = QPushButton("Add Click Marker")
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
        self.restore_button = QPushButton("Restore Original")
        self.restore_button.setObjectName("secondaryButton")
        self.restore_button.setIcon(_qt_icon("rotate-ccw", self))
        self.save_button = QPushButton("Save Marker Edits")
        self.save_button.setObjectName("secondaryButton")
        self.save_button.setIcon(_qt_icon("save", self))
        self.save_close_button = QPushButton("Save And Close")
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

    match_name_changed = Signal(str)
    clip_plan_ready = Signal()
    clips_generated = Signal()
    all_clips_reviewed = Signal()
    combined_export_completed = Signal(str)

    def __init__(
        self,
        config_manager,
        marker_service,
        clip_service,
        task_manager,
        combined_highlights_service=None,
        logger: logging.Logger | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_manager = config_manager
        self.marker_service = marker_service
        self.clip_service = clip_service
        self.combined_highlights_service = combined_highlights_service
        self.task_manager = task_manager
        self.logger = logger or logging.getLogger("xbotgo.highlights.ui")
        self._active_venue = str(self.config_manager.section("workflow").get("venue", "home")).casefold()
        self._review: MarkerReviewResult | None = None
        self._plan: ClipPlan | None = None
        self._previewed_clip_keys: set[str] = set()
        self._accepted_clip_keys: set[str] = set()
        self._rejected_clip_keys: set[str] = set()
        self._all_clips_reviewed_prompt_emitted = False
        self._active_task_id: str | None = None
        self._active_operation: str | None = None
        self._plan_after_marker_load = False
        self._pending_combined_context: tuple[Path, str, dict, str, tuple[Path, ...]] | None = None
        self._auto_match_name = True
        self._build_ui()
        self._load_source()
        self._set_sidecar_status(None)

        self.task_manager.task_changed.connect(self._on_task_changed)
        self.task_manager.result_ready.connect(self._on_task_result)
        self.task_manager.task_failed.connect(self._on_task_failed)
        self.task_manager.task_log.connect(self._on_task_log)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Reapply common action and card dimensions after Qt has polished the page.
        QTimer.singleShot(0, self._sync_action_button_heights)
        QTimer.singleShot(0, self._sync_top_card_heights)

    def _sync_top_card_heights(self) -> None:
        height = max(self.source_card.sizeHint().height(), self.destination_card.sizeHint().height())
        self.source_card.setMinimumHeight(height)
        self.destination_card.setMinimumHeight(height)

    def _sync_action_button_heights(self) -> None:
        standard_height = self.browse_button.height()
        if standard_height <= 0:
            standard_height = self.browse_button.sizeHint().height()
        for button in (
            self.browse_button,
            self.load_button,
            self.edit_button,
            self.preview_button,
            self.play_button,
            self.accept_button,
            self.generate_button,
            self.combined_button,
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
        source_layout.setContentsMargins(12, 10, 12, 10)
        source_layout.setSpacing(5)
        source_title = QLabel("Source Recording")
        source_title.setObjectName("cardTitle")
        source_layout.addWidget(source_title)
        source_description = QLabel(
            "Choose the Falcon MP4. Marker and track files are checked when you load markers."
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

        destination_card = QFrame()
        destination_card.setObjectName("card")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(12, 10, 12, 10)
        destination_layout.setSpacing(5)
        destination_title = QLabel("Destination")
        destination_title.setObjectName("cardTitle")
        destination_layout.addWidget(destination_title)

        match_name_row = QHBoxLayout()
        match_name_row.setSpacing(8)
        match_name_label = QLabel("Match Name")
        match_name_label.setObjectName("muted")
        match_name_label.setFixedWidth(82)
        self.match_name_edit = QLineEdit()
        self.match_name_edit.setPlaceholderText("Enter match name")
        self.match_name_edit.setMinimumWidth(130)
        self.match_name_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.match_name_edit.textEdited.connect(self._match_name_edited)
        self.match_name_edit.editingFinished.connect(self._persist_match_name)
        match_name_row.addWidget(match_name_label)
        match_name_row.addWidget(self.match_name_edit, 1)
        destination_layout.addLayout(match_name_row)

        destination_grid = QGridLayout()
        destination_grid.setObjectName("destinationPreviewGrid")
        destination_grid.setContentsMargins(0, 0, 0, 0)
        destination_grid.setHorizontalSpacing(5)
        destination_grid.setVerticalSpacing(2)
        destination_grid.setColumnMinimumWidth(0, 76)
        destination_grid.setColumnMinimumWidth(1, 8)
        destination_grid.setColumnStretch(2, 1)
        self.destination_values: dict[str, QLabel] = {}
        for row_index, key in enumerate(("video", "thumbnail", "folder")):
            label = QLabel(key.title())
            label.setObjectName("muted")
            colon = QLabel(":")
            colon.setObjectName("muted")
            value = QLabel("—")
            value.setObjectName("muted")
            value.setWordWrap(False)
            value.setMinimumWidth(0)
            value.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            destination_grid.addWidget(label, row_index, 0)
            destination_grid.addWidget(colon, row_index, 1)
            destination_grid.addWidget(value, row_index, 2)
            self.destination_values[key] = value
        destination_layout.addLayout(destination_grid)

        # Keep paired cards shrinkable so Destination remains visible at
        # narrower application window sizes.
        for card in (source_card, destination_card):
            card.setMinimumWidth(0)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.source_card = source_card
        self.destination_card = destination_card
        source_destination_row = QHBoxLayout()
        source_destination_row.setSpacing(12)
        source_destination_row.addWidget(source_card, 6)
        source_destination_row.addWidget(destination_card, 4)
        root.addLayout(source_destination_row)

        actions = QHBoxLayout()
        self.venue_home_button = QPushButton("Home")
        self.venue_away_button = QPushButton("Away")
        for venue_button in (self.venue_home_button, self.venue_away_button):
            venue_button.setCheckable(True)
            venue_button.setObjectName("venueButton")
            venue_button.setFixedHeight(36)
        self.venue_home_button.clicked.connect(lambda: self._set_highlight_venue("home"))
        self.venue_away_button.clicked.connect(lambda: self._set_highlight_venue("away"))
        self._sync_highlight_venue_buttons()
        self.load_button = QPushButton("Load / Validate Markers")
        self.load_button.setObjectName("secondaryButton")
        self.load_button.setIcon(self._icon("refresh-cw"))
        self.edit_button = QPushButton("Edit Marker Points")
        self.edit_button.setObjectName("secondaryButton")
        self.edit_button.setIcon(self._icon("pencil"))
        self.preview_button = QPushButton("Preview Clip Plan")
        self.preview_button.setObjectName("secondaryButton")
        self.preview_button.setIcon(self._icon("list-video"))
        self.play_button = QPushButton("Play Clip 1")
        self.play_button.setObjectName("secondaryButton")
        self.play_button.setIcon(self._icon("circle-play"))
        self.accept_button = QPushButton("Accept Clip")
        self.accept_button.setObjectName("secondaryButton")
        self.accept_button.setIcon(self._icon("check-circle"))
        self.accept_button.setToolTip("Preview the selected clip, then accept it as reviewed.")
        self.accept_button.setEnabled(False)
        self.generate_button = QPushButton("Generate Clips")
        self.generate_button.setObjectName("primaryButton")
        self.generate_button.setIcon(self._icon("scissors"))
        self.combined_button = QPushButton("Generate Combined Highlights")
        self.combined_button.setObjectName("primaryButton")
        self.combined_button.setIcon(self._icon("film"))
        self.combined_button.setToolTip("Join the generated clips using the active Home or Away intro/outro profile.")
        self.combined_button.clicked.connect(self.create_combined_highlights)
        self.combined_button.setEnabled(False)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("secondaryButton")
        self.stop_button.setIcon(self._icon("circle-stop"))
        self.stop_button.setEnabled(False)
        self.generate_button.setToolTip(
            "Completed clip files are retained. Running again after Stop skips existing clips when Overwrite is off."
        )
        actions.addWidget(self.venue_home_button)
        actions.addWidget(self.venue_away_button)
        for button in (self.load_button, self.edit_button, self.preview_button, self.play_button, self.accept_button, self.generate_button, self.combined_button, self.stop_button):
            button.setProperty("compactCameraButton", True)
            button.setFixedHeight(36)
            actions.addWidget(button)
        actions.addStretch(1)
        self.load_button.clicked.connect(self.load_markers)
        self.edit_button.clicked.connect(self.edit_markers)
        self.preview_button.clicked.connect(self.preview_plan)
        self.play_button.clicked.connect(self.play_selected_preview)
        self.accept_button.clicked.connect(self.accept_selected_clip)
        self.generate_button.clicked.connect(self.generate_clips)
        self.stop_button.clicked.connect(self.stop_task)
        root.addLayout(actions)

        main_row = QHBoxLayout()
        main_row.setSpacing(12)
        plan_card = QFrame()
        plan_card.setObjectName("card")
        self.plan_card = plan_card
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
        self.plan_table = QTableWidget(0, 7)
        self.plan_table.setObjectName("highlightPlanTable")
        self.plan_table.setHorizontalHeaderLabels([
            "Marker\nNo.", "Clip", "Start", "End", "Markers\nMerged", "File\nStatus", "Review"
        ])
        self.plan_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.plan_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.plan_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.plan_table.verticalHeader().setVisible(False)
        self.plan_table.setAlternatingRowColors(True)
        header = self.plan_table.horizontalHeader()
        # Keep the review table within its existing card width so the preview
        # retains its space. Compact fixed columns leave the filename column
        # to absorb the remaining width.
        header.setMinimumSectionSize(48)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        header.setTextElideMode(Qt.TextElideMode.ElideNone)
        for column in (0, 2, 3, 4, 5, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.plan_table.setColumnWidth(0, 84)  # Fits two marker IDs, e.g. "12, 32".
        self.plan_table.setColumnWidth(2, 66)
        self.plan_table.setColumnWidth(3, 66)
        self.plan_table.setColumnWidth(4, 82)
        self.plan_table.setColumnWidth(5, 72)
        self.plan_table.setColumnWidth(6, 74)
        self.plan_table.verticalHeader().setDefaultSectionSize(30)
        header.setFixedHeight(48)
        # Show ten planned clips plus the two-line header; additional clips
        # scroll inside the table. The empty state uses this exact table height.
        self.plan_table.setFixedHeight(48 + (10 * 30) + 4)
        self.plan_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.plan_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.plan_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        plan_layout.addWidget(self.plan_table, 1)

        self.plan_empty_state = QFrame()
        self.plan_empty_state.setObjectName("surfaceAlt")
        empty_layout = QVBoxLayout(self.plan_empty_state)
        empty_layout.setContentsMargins(18, 18, 18, 18)
        empty_layout.addStretch(1)
        self.plan_empty_title = QLabel("No planned clips yet")
        self.plan_empty_title.setObjectName("cardTitle")
        self.plan_empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plan_empty_detail = QLabel(
            "Load and validate the Falcon markers, then select Preview Clip Plan. "
            "Your planned highlights will appear here."
        )
        self.plan_empty_detail.setObjectName("muted")
        self.plan_empty_detail.setWordWrap(True)
        self.plan_empty_detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plan_empty_state.setFixedHeight(self.plan_table.height())
        empty_layout.addWidget(self.plan_empty_title)
        empty_layout.addWidget(self.plan_empty_detail)
        empty_layout.addStretch(1)
        plan_layout.addWidget(self.plan_empty_state, 1)

        self.individual_clip_info = QLabel()
        self.individual_clip_info.setObjectName("cardTitle")
        self.individual_clip_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.individual_clip_info.setWordWrap(True)
        plan_layout.addWidget(self.individual_clip_info, 1)

        self.individual_review_row = QHBoxLayout()
        self.previous_review_button = QPushButton("Previous Clip")
        self.next_review_button = QPushButton("Next Clip")
        self.individual_review_label = QLabel("No clips loaded")
        self.individual_review_label.setObjectName("muted")
        self.previous_review_button.clicked.connect(self.play_previous_clip)
        self.next_review_button.clicked.connect(self.play_next_clip)
        self.individual_review_row.addWidget(self.previous_review_button)
        self.individual_review_row.addWidget(self.individual_review_label, 1)
        self.individual_review_row.addWidget(self.next_review_button)
        self.individual_review_row_widget = QWidget()
        self.individual_review_row_widget.setLayout(self.individual_review_row)
        self.individual_review_row_widget.hide()
        plan_layout.addWidget(self.individual_review_row_widget)
        self._review_layout = "list"
        self.individual_clip_info.hide()
        self.plan_table.hide()
        self.plan_empty_state.show()
        plan_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.plan_summary = QLabel("Load markers and preview the planned clips.")
        self.plan_summary.setObjectName("muted")
        self.plan_summary.setWordWrap(True)
        plan_layout.addWidget(self.plan_summary)

        preview_card = QFrame()
        preview_card.setObjectName("card")
        self.preview_card = preview_card
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(12, 12, 12, 12)
        preview_layout.setSpacing(8)
        preview_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        preview_heading = QHBoxLayout()
        preview_title = QLabel("Video Preview")
        preview_title.setObjectName("cardTitle")
        preview_heading.addWidget(preview_title)
        preview_heading.addStretch(1)
        preview_preferences = self.config_manager.section("preview")
        saved_fullscreen = bool(preview_preferences.get("always_fullscreen", False))
        saved_mini_player = bool(preview_preferences.get("mini_player_pop_out", False))
        if saved_fullscreen:
            saved_mini_player = False

        self.always_fullscreen_check = QCheckBox("Always Play Full Screen")
        self.always_fullscreen_check.setToolTip("Automatically open fullscreen when Play or Play Selected Clip is pressed.")
        self.mini_player_check = QCheckBox("Mini Player Pop Out")
        self.mini_player_check.setToolTip(
            "Open a separate player with the full source timeline, mute/volume, Previous/Next and Accept/Reject review controls."
        )
        # Restore the saved state before connecting signals so opening the page
        # does not cause a redundant configuration write.
        self.always_fullscreen_check.setChecked(saved_fullscreen)
        self.mini_player_check.setChecked(saved_mini_player)
        self.always_fullscreen_check.toggled.connect(
            lambda enabled: self.mini_player_check.setChecked(False) if enabled else None
        )
        self.mini_player_check.toggled.connect(
            lambda enabled: self.always_fullscreen_check.setChecked(False) if enabled else None
        )
        self.always_fullscreen_check.toggled.connect(self.preview_panel_mode_changed)
        self.mini_player_check.toggled.connect(self.preview_panel_mode_changed)
        preview_heading.addWidget(self.always_fullscreen_check)
        preview_heading.addWidget(self.mini_player_check)
        preview_layout.addLayout(preview_heading)
        preview_description = QLabel(
            "The first planned clip is selected automatically. Choose Play Clip 1 (or another clip number) to preview it."
        )
        preview_description.setObjectName("muted")
        preview_description.setWordWrap(True)
        preview_layout.addWidget(preview_description)
        self.preview_panel = VideoPreviewPanel(preview_card)
        self.preview_panel.setMinimumWidth(240)
        self.preview_panel.set_always_fullscreen(saved_fullscreen)
        self.preview_panel.set_mini_player(saved_mini_player)
        self.preview_panel.set_clip_navigation_callbacks(
            self.play_previous_clip, self.play_next_clip
        )
        self.preview_panel.set_clip_review_callbacks(
            self.accept_selected_clip_from_mini_player,
            self.reject_selected_clip_from_mini_player,
        )
        self.preview_panel.video_frame.setMinimumHeight(260)
        preview_layout.addWidget(self.preview_panel, 1)
        preview_card.setMinimumHeight(390)
        main_row.addWidget(plan_card, 6)
        main_row.addWidget(preview_card, 4)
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
        self.current_progress_title = QLabel("Current stage")
        current_row.addWidget(self.current_progress_title)
        self.current_progress_label = QLabel("0%")
        self.current_progress_label.setObjectName("muted")
        current_row.addStretch(1)
        current_row.addWidget(self.current_progress_label)
        self.current_elapsed_label = QLabel("Elapsed 00:00 · Remaining —")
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

        self.source_edit.textChanged.connect(self._source_changed)
        self.plan_table.itemSelectionChanged.connect(self._update_actions)
        self.plan_table.itemSelectionChanged.connect(self._update_individual_review_label)
        self._update_actions()

    def _icon(self, name: str):
        return _qt_icon(name, self)

    def preview_panel_mode_changed(self, *_args) -> None:
        always_fullscreen = self.always_fullscreen_check.isChecked()
        mini_player = self.mini_player_check.isChecked()
        self.preview_panel.set_always_fullscreen(always_fullscreen)
        self.preview_panel.set_mini_player(mini_player)
        try:
            self.config_manager.update_section(
                "preview",
                {
                    "always_fullscreen": always_fullscreen,
                    "mini_player_pop_out": mini_player,
                },
            )
        except OSError:
            self.logger.exception("Could not save video preview preferences.")

    def _sync_highlight_venue_buttons(self) -> None:
        self.venue_home_button.setChecked(self._active_venue == "home")
        self.venue_away_button.setChecked(self._active_venue == "away")

    def _set_highlight_venue(self, venue: str) -> None:
        if self._active_task_id:
            self._sync_highlight_venue_buttons()
            return
        selected = str(venue).casefold()
        if selected not in {"home", "away"}:
            return
        self._active_venue = selected
        workflow = self.config_manager.section("workflow")
        workflow["venue"] = selected
        self.config_manager.update_section("workflow", workflow)
        self._sync_highlight_venue_buttons()

    def _load_source(self) -> None:
        workflow = self.config_manager.section("workflow")
        full_match = self.config_manager.section("full_match")
        candidate = str(workflow.get("source_video", "") or full_match.get("source_video", ""))
        if candidate and Path(candidate).is_file():
            self.source_edit.setText(candidate)
        match_name = str(workflow.get("match_name", "") or "").strip()
        if match_name:
            self.match_name_edit.setText(match_name)
            self._auto_match_name = False
        elif candidate:
            self._set_default_match_name(candidate)
        self._update_destination_preview()

    def _set_default_match_name(self, source_value: str) -> None:
        source = Path(str(source_value).strip()).expanduser()
        if source.name and source.suffix.casefold() == ".mp4":
            self.match_name_edit.setText(source.stem)
            self._auto_match_name = True
            self.match_name_changed.emit(source.stem)
        self._update_destination_preview()

    def _effective_match_name(self) -> str:
        entered = self.match_name_edit.text().strip()
        if entered:
            return entered
        source = Path(self.source_edit.text().strip()).expanduser()
        return source.stem if source.name else "Match"

    def _match_name_edited(self, value: str) -> None:
        self._auto_match_name = False
        self._update_destination_preview()
        self.match_name_changed.emit(str(value))

    def set_source_video(self, value: str) -> None:
        """Populate the source recording supplied by Match Workflow."""
        path = str(value or "").strip()
        if not path:
            return
        self.source_edit.setText(path)
        self._source_changed()
        self.config_manager.update_section("highlights", {"source_video": path})

    def set_shared_match_name(self, value: str) -> None:
        """Reflect the other production page's shared Match Name without writing config."""
        self._auto_match_name = False
        self.match_name_edit.setText(str(value))
        self._update_destination_preview()

    def _persist_match_name(self) -> str:
        match_name = self._effective_match_name()
        self.config_manager.update_section("workflow", {"match_name": match_name})
        return match_name

    def _set_destination_values(self, *, video: str, thumbnail: str, folder: str) -> None:
        values = {"video": video, "thumbnail": thumbnail, "folder": folder}
        for key, value in values.items():
            label = self.destination_values[key]
            label.setText(value)
            label.setToolTip(value)

    def _update_destination_preview(self) -> None:
        source_value = self.source_edit.text().strip()
        if not source_value:
            self._set_destination_values(
                video="Highlights - Match Name.mp4",
                thumbnail="Highlights - Match Name.jpg",
                folder="Match folder",
            )
            return
        try:
            output = match_output_path(
                source_value, "Highlights", self._effective_match_name()
            )
            self._set_destination_values(
                video=output.name,
                thumbnail=output.with_suffix(".jpg").name,
                folder=str(output.parent),
            )
        except (OSError, ValueError):
            self._set_destination_values(
                video="Select a valid source",
                thumbnail="—",
                folder="—",
            )

    def _current_settings(self) -> dict:
        return self.config_manager.section("highlights")

    def _save_settings(self, *, show_message: bool) -> bool:
        settings = self._current_settings()
        for key in ("before_seconds", "after_seconds", "highlight_merge_gap_seconds", "track_max_match_delta_seconds"):
            try:
                if float(settings.get(key, 0)) < 0:
                    raise ValueError
            except (TypeError, ValueError):
                show_themed_message(
                    self, "Invalid clip setting",
                    f"{key.replace('_', ' ').capitalize()} must be a non-negative number.",
                    kind="warning",
                )
                return False
        return True

    def set_active_venue(self, venue: str) -> None:
        selected = str(venue).strip().casefold()
        if selected not in {"home", "away"}:
            selected = "home"
        self._active_venue = selected
        if hasattr(self, "venue_home_button"):
            self._sync_highlight_venue_buttons()
        self._update_actions()

    def _source_changed(self, *_args) -> None:
        self._review = None
        self._plan = None
        self.preview_panel.stop()
        source_value = self.source_edit.text().strip()
        if self._auto_match_name or not self.match_name_edit.text().strip():
            self._set_default_match_name(source_value)
        self._set_sidecar_status(None)
        self._populate_plan(None)
        self._update_destination_preview()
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

    def set_review_layout(self, layout: str) -> None:
        """Apply the saved list or individual highlight-review presentation."""
        selected = str(layout or "list").casefold()
        self._review_layout = selected if selected in {"individual", "list"} else "list"
        self._sync_plan_review_widgets()

    def _update_individual_review_label(self) -> None:
        if self._plan is None or not self._plan.jobs:
            self.individual_review_label.setText("No clips loaded")
            self.previous_review_button.setEnabled(False)
            self.next_review_button.setEnabled(False)
            return
        rows = sorted({index.row() for index in self.plan_table.selectionModel().selectedRows()})
        index = rows[0] if rows else 0
        job = self._plan.jobs[index]
        self.individual_review_label.setText(
            f"Clip {index + 1} of {len(self._plan.jobs)} · {job.output_path.name}"
        )
        self.individual_clip_info.setText(
            f"Clip {index + 1} of {len(self._plan.jobs)}\n\n"
            f"{job.output_path.name}\n"
            f"{_clock_text(job.start_seconds)} – {_clock_text(job.end_seconds)}"
        )
        self.previous_review_button.setEnabled(index > 0)
        self.next_review_button.setEnabled(index < len(self._plan.jobs) - 1)
        self._sync_review_actions()

    def _navigate_planned_clip(self, offset: int) -> None:
        if self._plan is None or not self._plan.jobs:
            return
        rows = sorted({index.row() for index in self.plan_table.selectionModel().selectedRows()})
        current = rows[0] if rows else 0
        target = current + int(offset)
        if not 0 <= target < len(self._plan.jobs):
            return
        self.plan_table.selectRow(target)
        self._update_individual_review_label()
        self.play_selected_preview()

    def play_previous_clip(self) -> None:
        self._navigate_planned_clip(-1)

    def play_next_clip(self) -> None:
        self._navigate_planned_clip(1)

    def play_selected_preview(self) -> None:
        if self._plan is None:
            show_themed_message(self, "Preview the plan first", "Create a clip plan before playing a preview.")
            return
        rows = sorted({index.row() for index in self.plan_table.selectionModel().selectedRows()})
        if not rows or rows[0] >= len(self._plan.jobs):
            show_themed_message(self, "Select a clip", "Select a planned clip first.")
            return
        job = self._plan.jobs[rows[0]]
        self._previewed_clip_keys.add(self._clip_review_key(job))
        self._update_review_row(rows[0])
        self._update_review_summary()
        self._sync_review_actions()
        self.preview_panel.play_clip(
            self._plan.source_video,
            job.start_seconds,
            job.end_seconds,
            mini_player=self.mini_player_check.isChecked(),
        )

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
        self.current_elapsed_label.setText("Elapsed 00:00 · Remaining —")
        self.overall_elapsed_label.setText("Elapsed 00:00 · Remaining —")
        video = self._plan.source_video
        self._start_task(
            "clip-generation",
            lambda cancel, report: self.clip_service.generate(video, cancel, report),
            resource_key=f"highlight-source:{video.resolve()}",
        )

    def create_combined_highlights(self) -> None:
        if self._active_task_id:
            return
        reviewed_count = len(self._accepted_clip_keys) + len(self._rejected_clip_keys)
        if self._plan is None or not self._plan.jobs or reviewed_count != len(self._plan.jobs):
            show_themed_message(
                self,
                "Review all planned clips first",
                "Preview and either accept or reject every planned highlight clip before creating Combined Highlights.",
                kind="warning",
            )
            return
        if not self._accepted_clip_keys:
            show_themed_message(
                self,
                "No highlights accepted",
                "Every planned clip has been rejected. Accept at least one clip before creating Combined Highlights.",
                kind="warning",
            )
            return
        if self.combined_highlights_service is None:
            show_themed_message(
                self, "Combined Highlights unavailable",
                "The Combined Highlights service is not available in this build.",
                kind="warning",
            )
            return
        source = Path(self.source_edit.text().strip()).expanduser()
        if not source.is_file() or source.suffix.casefold() != ".mp4":
            show_themed_message(self, "Select a recording", "Choose the match MP4 before creating Combined Highlights.")
            return
        venue = self._active_venue
        match_name = self._persist_match_name()
        output = match_output_path(source, "Highlights", match_name)
        thumbnail = output.with_suffix(".jpg")
        if (output.exists() or thumbnail.exists()) and not ask_themed_question(
            self,
            "Replace Combined Highlights",
            f"{output.name} or its thumbnail already exists. Replace the existing MP4 and JPG?",
            accept_text="Replace",
            reject_text="Cancel",
        ):
            return
        if not self._save_settings(show_message=False):
            return
        self.preview_panel.stop()
        self.current_progress_title.setText("Preparing planned clips")
        self.current_progress.setValue(0)
        self.current_progress_label.setText("0%")
        self.overall_progress.setValue(0)
        self.overall_progress_label.setText("0%")
        self.current_elapsed_label.setText("Elapsed 00:00 · Remaining —")
        self.overall_elapsed_label.setText("Elapsed 00:00 · Remaining estimating")
        self.status_label.setText(
            f"Loading markers and preparing the planned clip list for the {venue.title()} profile."
        )
        clip_settings = self._current_settings()
        accepted_paths = tuple(
            job.output_path.resolve()
            for job in self._plan.jobs
            if self._clip_review_key(job) in self._accepted_clip_keys
        )
        self._pending_combined_context = (
            source.resolve(), venue, clip_settings, match_name, accepted_paths
        )
        self._start_task(
            "combined-preflight",
            lambda cancel, report: self.combined_highlights_service.prepare_workflow(
                source,
                self.marker_service,
                self.clip_service,
                clip_settings,
                cancel,
                report,
            ),
            resource_key=f"combined-highlights:{source.resolve()}",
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
        self.current_progress_title.setText(
            "Preparing planned clips" if operation == "combined-preflight"
            else "Current stage" if operation == "combined-workflow"
            else "Combined export" if operation == "combined-highlights"
            else "Current clip"
        )
        self._set_running(True)

    def _set_running(self, running: bool) -> None:
        self.venue_home_button.setEnabled(not running)
        self.venue_away_button.setEnabled(not running)
        self.source_edit.setEnabled(not running)
        self.browse_button.setEnabled(not running)
        self.load_button.setEnabled(not running)
        self.edit_button.setEnabled(not running and self._review is not None)
        self.preview_button.setEnabled(not running and self._review is not None)
        self.play_button.setEnabled(not running and self._plan is not None)
        self.generate_button.setEnabled(not running and self._plan is not None)
        source = Path(self.source_edit.text().strip()).expanduser()
        valid_source = source.is_file() and source.suffix.casefold() == ".mp4"
        review_complete = (
            self._plan is not None
            and bool(self._plan.jobs)
            and len(self._accepted_clip_keys) + len(self._rejected_clip_keys) == len(self._plan.jobs)
            and bool(self._accepted_clip_keys)
        )
        self.combined_button.setEnabled(
            not running and self.combined_highlights_service is not None
            and valid_source and review_complete
        )
        self.stop_button.setEnabled(running)
        self._sync_review_actions()

    def _update_actions(self) -> None:
        running = bool(self._active_task_id)
        self._set_running(running)

    @staticmethod
    def _plan_review_signature(plan: ClipPlan | None):
        if plan is None:
            return None
        return (
            str(plan.source_video.resolve()),
            tuple(
                (
                    str(job.output_path.resolve()),
                    float(job.start_seconds),
                    float(job.end_seconds),
                    tuple(job.marker_ids),
                )
                for job in plan.jobs
            ),
        )

    @staticmethod
    def _clip_review_key(job) -> str:
        return str(job.output_path.resolve())

    def _populate_plan(self, plan: ClipPlan | None) -> None:
        previous_signature = self._plan_review_signature(self._plan)
        next_signature = self._plan_review_signature(plan)
        if previous_signature != next_signature:
            self._previewed_clip_keys.clear()
            self._accepted_clip_keys.clear()
            self._rejected_clip_keys.clear()
            self._all_clips_reviewed_prompt_emitted = False

        self.plan_table.setRowCount(0)
        self._plan = plan
        if plan is None or not plan.jobs:
            self.plan_summary.setText("No planned clips are available.")
            self._sync_plan_review_widgets()
            return
        for index, job in enumerate(plan.jobs, start=1):
            row = self.plan_table.rowCount()
            self.plan_table.insertRow(row)
            merged = max(0, len(job.marker_ids) - 1)
            file_status = "Exists" if job.output_path.is_file() else "Ready"
            marker_numbers = ", ".join(str(marker_id) for marker_id in job.marker_ids) or str(index)
            values = (
                marker_numbers,
                job.output_path.name,
                _clock_text(job.start_seconds),
                _clock_text(job.end_seconds),
                str(merged),
                file_status,
                "Pending",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 1:
                    item.setToolTip(value)
                self.plan_table.setItem(row, column, item)
            self._update_review_row(row)
        if plan.jobs:
            self.plan_table.selectRow(0)
        self._update_review_summary()
        self._sync_plan_review_widgets()
        self._update_individual_review_label()
        self._update_actions()

    def _selected_plan_index(self) -> int | None:
        rows = sorted({index.row() for index in self.plan_table.selectionModel().selectedRows()})
        if not rows or self._plan is None or rows[0] >= len(self._plan.jobs):
            return None
        return rows[0]

    def _update_review_row(self, row: int) -> None:
        if self._plan is None or not 0 <= row < len(self._plan.jobs):
            return
        key = self._clip_review_key(self._plan.jobs[row])
        if key in self._accepted_clip_keys:
            text = "Accepted"
        elif key in self._rejected_clip_keys:
            text = "Rejected"
        elif key in self._previewed_clip_keys:
            text = "Previewed"
        else:
            text = "Pending"
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self.plan_table.setItem(row, 6, item)

    def _update_review_summary(self) -> None:
        if self._plan is None:
            self.plan_summary.setText("Load markers and preview the planned clips.")
            return
        accepted = len(self._accepted_clip_keys)
        rejected = len(self._rejected_clip_keys)
        total = len(self._plan.jobs)
        reviewed = accepted + rejected
        self.plan_summary.setText(
            f"{len(self._plan.jobs)} planned clip(s) from {self._plan.source_marker_count} marker(s); "
            f"{self._plan.merged_marker_count} marker(s) merged. "
            f"{accepted} accepted, {rejected} rejected; {reviewed} of {total} reviewed. "
            "Preview each clip, then accept or reject it.\n"
            f"Output: {self._plan.output_directory}"
        )

    def _sync_review_actions(self) -> None:
        index = self._selected_plan_index()
        has_clip = index is not None
        running = bool(self._active_task_id)
        accepted = False
        previewed = False
        if has_clip and self._plan is not None:
            key = self._clip_review_key(self._plan.jobs[index])
            accepted = key in self._accepted_clip_keys
            previewed = key in self._previewed_clip_keys
            self.play_button.setText(f"Play Clip {index + 1}")
            self.play_button.setToolTip(f"Play planned highlight clip {index + 1}.")
        else:
            self.play_button.setText("Play Selected Clip")
            self.play_button.setToolTip("Select a planned clip to preview it.")
        self.play_button.setEnabled(not running and has_clip)
        rejected = (
            has_clip and self._plan is not None
            and self._clip_review_key(self._plan.jobs[index]) in self._rejected_clip_keys
        )
        self.accept_button.setText("Undo Acceptance" if accepted else "Accept Clip")
        self.accept_button.setEnabled(not running and has_clip and (accepted or previewed or rejected))
        self.accept_button.setToolTip(
            "Remove this clip's accepted status."
            if accepted else "Change this reviewed clip to accepted."
            if rejected else "Preview this clip, then mark it as accepted."
        )

    def _set_clip_decision(self, index: int, decision: str) -> bool:
        if self._plan is None or not 0 <= index < len(self._plan.jobs):
            return False
        key = self._clip_review_key(self._plan.jobs[index])
        if key not in self._previewed_clip_keys:
            show_themed_message(
                self,
                "Preview this clip first",
                "Play the selected clip before accepting or rejecting it.",
                kind="warning",
            )
            return False

        self._accepted_clip_keys.discard(key)
        self._rejected_clip_keys.discard(key)
        if decision == "accepted":
            self._accepted_clip_keys.add(key)
        elif decision == "rejected":
            self._rejected_clip_keys.add(key)
        else:
            raise ValueError(f"Unknown clip review decision: {decision}")

        self._update_review_row(index)
        self._update_review_summary()
        self._sync_review_actions()
        self._update_actions()

        reviewed = len(self._accepted_clip_keys) + len(self._rejected_clip_keys)
        total = len(self._plan.jobs)
        if reviewed < total:
            self._all_clips_reviewed_prompt_emitted = False
        elif self._accepted_clip_keys and not self._all_clips_reviewed_prompt_emitted:
            self._all_clips_reviewed_prompt_emitted = True
            self.status_label.setText(
                f"All {total} planned clips reviewed: "
                f"{len(self._accepted_clip_keys)} accepted, {len(self._rejected_clip_keys)} rejected."
            )
            self.all_clips_reviewed.emit()
        elif not self._accepted_clip_keys:
            self.status_label.setText(
                "Every planned clip was rejected. Accept at least one clip to create Combined Highlights."
            )
        return True

    def accept_selected_clip(self) -> None:
        index = self._selected_plan_index()
        if index is None or self._plan is None:
            return
        key = self._clip_review_key(self._plan.jobs[index])
        if key in self._accepted_clip_keys:
            self._accepted_clip_keys.remove(key)
            self._all_clips_reviewed_prompt_emitted = False
            self._update_review_row(index)
            self._update_review_summary()
            self._sync_review_actions()
            self._update_actions()
            return
        self._set_clip_decision(index, "accepted")

    def accept_selected_clip_from_mini_player(self) -> None:
        index = self._selected_plan_index()
        if index is not None and self._set_clip_decision(index, "accepted"):
            self._advance_to_next_unreviewed_clip(index)

    def reject_selected_clip_from_mini_player(self) -> None:
        index = self._selected_plan_index()
        if index is not None and self._set_clip_decision(index, "rejected"):
            self._advance_to_next_unreviewed_clip(index)

    def _advance_to_next_unreviewed_clip(self, current_index: int) -> None:
        if self._plan is None:
            return
        total = len(self._plan.jobs)
        # Continue forward first, then wrap to an earlier clip left Pending.
        for offset in range(1, total + 1):
            next_index = (current_index + offset) % total
            key = self._clip_review_key(self._plan.jobs[next_index])
            if key not in self._accepted_clip_keys and key not in self._rejected_clip_keys:
                self.plan_table.selectRow(next_index)
                self._update_individual_review_label()
                self.play_selected_preview()
                return

    def _sync_plan_review_widgets(self) -> None:
        has_clips = self._plan is not None and bool(self._plan.jobs)
        self.plan_empty_state.setVisible(not has_clips)
        self.plan_table.setVisible(has_clips and self._review_layout == "list")
        self.individual_clip_info.setVisible(has_clips and self._review_layout == "individual")
        self.individual_review_row_widget.setVisible(has_clips and self._review_layout == "individual")
        if has_clips and self._review_layout == "individual":
            self._update_individual_review_label()
        self._sync_review_actions()

    def _on_task_changed(self, snapshot: TaskSnapshot) -> None:
        if snapshot.task_id != self._active_task_id:
            return
        if snapshot.progress is not None:
            progress = snapshot.progress
            if self._active_operation == "combined-workflow" and progress.stage:
                stage = progress.stage.casefold()
                if "clip" in stage:
                    title = "Generating clips"
                elif "export" in stage:
                    title = "Combined export"
                elif "plan" in stage:
                    title = "Planning clips"
                else:
                    title = "Validating source"
                self.current_progress_title.setText(title)
            if progress.fraction is not None:
                value = int(max(0.0, min(1.0, progress.fraction)) * 1000)
                if self._active_operation in {"clip-generation", "combined-workflow"}:
                    self.current_progress.setValue(value)
                    self.current_progress_label.setText(f"{progress.fraction * 100:.0f}%")
                    overall_fraction = (
                        progress.overall_fraction
                        if progress.overall_fraction is not None else progress.fraction
                    )
                    overall_value = int(max(0.0, min(1.0, overall_fraction)) * 1000)
                    self.overall_progress.setValue(overall_value)
                    self.overall_progress_label.setText(f"{overall_fraction * 100:.0f}%")
                else:
                    self.current_progress.setValue(value)
                    self.current_progress_label.setText(f"{progress.fraction * 100:.0f}%")
                    self.overall_progress.setValue(value)
                    self.overall_progress_label.setText(f"{progress.fraction * 100:.0f}%")
            if progress.message:
                self.status_label.setText(progress.message)
            if progress.current_elapsed_seconds is not None or progress.elapsed_seconds is not None:
                current_elapsed = (
                    progress.current_elapsed_seconds
                    if progress.current_elapsed_seconds is not None
                    else progress.elapsed_seconds
                )
                current_remaining = (
                    f" · Remaining {_clock_text(progress.current_remaining_seconds)}"
                    if progress.current_remaining_seconds is not None
                    else " · Remaining estimating"
                )
                self.current_elapsed_label.setText(
                    f"Elapsed {_clock_text(current_elapsed)}{current_remaining}"
                )
                elapsed = _clock_text(progress.elapsed_seconds)
                overall_remaining = (
                    f" · Remaining {_clock_text(progress.remaining_seconds)}"
                    if progress.remaining_seconds is not None else " · Remaining estimating"
                )
                self.overall_elapsed_label.setText(
                    f"Elapsed {elapsed}{overall_remaining}"
                )
        if snapshot.state == TaskState.CANCELLING:
            self.stop_button.setEnabled(False)
            self.status_label.setText("Cancellation requested. Waiting for the current FFmpeg operation to stop.")
        if snapshot.finished_at is not None:
            if snapshot.state == TaskState.CANCELLED:
                if self._active_operation in {"combined-preflight", "combined-highlights", "combined-workflow"}:
                    self._pending_combined_context = None
                    self.status_label.setText(
                        "Combined Highlights stopped. Completed individual clips are retained; click Generate Combined Highlights to resume."
                    )
                else:
                    self.status_label.setText(
                        "Clip generation stopped. Completed clips are retained. Click Generate clips again to continue; "
                        "existing outputs will be skipped unless Overwrite is enabled."
                    )
            elif snapshot.state == TaskState.FAILED:
                self.status_label.setText(f"Operation failed: {snapshot.error or 'Unknown error'}. See Logs for details.")
            self._active_task_id = None
            self._active_operation = None
            self._set_running(False)
            if self._plan_after_marker_load:
                self._plan_after_marker_load = False
                QTimer.singleShot(0, self.preview_plan)

    def _on_task_result(self, task_id: str, result) -> None:
        if task_id != self._active_task_id:
            return
        if isinstance(result, CombinedWorkflowPlan):
            self._review = result.review
            self._plan = result.plan
            self._set_sidecar_status(result.review)
            self._populate_plan(result.plan)
            self.status_label.setText(
                f"{len(result.plan.jobs)} planned highlight clip(s) ready. "
                "Checking existing clips before Combined Export."
            )
            pending = self._pending_combined_context
            self._pending_combined_context = None
            if pending is not None:
                source, venue, clip_settings, match_name, accepted_paths = pending
                self.current_progress_title.setText("Current stage")
                self.current_progress.setValue(0)
                self.current_progress_label.setText("0%")
                self.current_elapsed_label.setText("Elapsed 00:00 · Remaining estimating")
                self.overall_progress.setValue(0)
                self.overall_progress_label.setText("0%")
                self.overall_elapsed_label.setText("Elapsed 00:00 · Remaining estimating")
                self._start_task(
                    "combined-workflow",
                    lambda cancel, report: self.combined_highlights_service.create_workflow(
                        source,
                        venue,
                        self.marker_service,
                        self.clip_service,
                        clip_settings,
                        cancel,
                        report,
                        prepared=result,
                        match_name=match_name,
                        include_clip_paths=accepted_paths,
                    ),
                    resource_key=f"combined-highlights:{source}",
                )
            return
        if isinstance(result, MarkerReviewResult):
            self._review = result
            self._plan = None
            self._set_sidecar_status(result)
            self._populate_plan(None)
            self._plan_after_marker_load = True
            message = f"Loaded {len(result.markers)} marker(s) from {result.marker_file.parent}. Building the planned clips…"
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
            self.clip_plan_ready.emit()
            return
        if isinstance(result, CombinedWorkflowResult):
            self._review = result.review
            self._plan = result.plan
            self._set_sidecar_status(result.review)
            self._populate_plan(result.plan)
            result = result.export
        if isinstance(result, ExportResult):
            self.current_progress.setValue(1000)
            self.overall_progress.setValue(1000)
            self.current_progress_label.setText("100%")
            self.overall_progress_label.setText("100%")
            venue = str(result.metadata.get("venue", self._active_venue)).title()
            self.status_label.setText(
                f"Combined Highlights completed using the {venue} profile: {result.output_video}"
            )
            self.combined_export_completed.emit(str(result.output_video))
            self._update_actions()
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
            self.clips_generated.emit()

    def _on_task_failed(self, task_id: str, error: str) -> None:
        if task_id == self._active_task_id:
            if self._active_operation == "combined-preflight":
                self._pending_combined_context = None
            self.status_label.setText(f"Highlight operation failed: {error}")

    def _on_task_log(self, task_id: str, level: str, message: str) -> None:
        if task_id != self._active_task_id:
            return
        log_method = getattr(self.logger, level.lower(), self.logger.info)
        log_method(message)
