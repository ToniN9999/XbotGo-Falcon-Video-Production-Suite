"""Native Qt Full Match generation page."""
from __future__ import annotations

import logging
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QGridLayout,
    QSizePolicy,
    QWidget,
)

from xbotgo.core.errors import ActiveTaskConflict, ValidationError
from xbotgo.core.output_paths import match_output_path
from xbotgo.core.models import (
    FullMatchExportResult,
    FullMatchPreflight,
    TaskSnapshot,
    TaskState,
)
from xbotgo.ui.dialogs import (
    ask_themed_question,
    show_themed_message,
)
from xbotgo.ui.pages.highlight_generation import _qt_icon, _time_text


def _clock_text(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    value = max(0, int(float(seconds)))
    hours, remainder = divmod(value, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


class FullMatchGenerationPage(QWidget):
    """Validate and export a complete Falcon recording using the selected venue profile."""

    venue_changed = Signal(str)
    match_name_changed = Signal(str)

    def __init__(
        self,
        config_manager,
        full_match_service,
        task_manager,
        logger: logging.Logger | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_manager = config_manager
        self.full_match_service = full_match_service
        self.task_manager = task_manager
        self.logger = logger or logging.getLogger("xbotgo.full-match.ui")
        self._active_venue = str(
            self.config_manager.section("workflow").get("venue", "home")
        ).casefold()
        self._preflight: FullMatchPreflight | None = None
        self._active_task_id: str | None = None
        self._active_operation: str | None = None
        self._operation_started_at: float | None = None
        self._auto_match_name = True
        self._build_ui()
        self._load_saved_selection()
        self.set_active_venue(self._active_venue, save=False)
        self.task_manager.task_changed.connect(self._on_task_changed)
        self.task_manager.result_ready.connect(self._on_task_result)
        self.task_manager.task_failed.connect(self._on_task_failed)
        self.task_manager.task_log.connect(self._on_task_log)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._sync_action_button_heights)
        QTimer.singleShot(0, self._sync_top_card_heights)

    def _sync_top_card_heights(self) -> None:
        height = max(self.source_card.sizeHint().height(), self.destination_card.sizeHint().height())
        self.source_card.setMinimumHeight(height)
        self.destination_card.setMinimumHeight(height)

    def _icon(self, name: str):
        return _qt_icon(name, self)

    def _sync_action_button_heights(self) -> None:
        height = self.browse_source_button.height()
        if height <= 0:
            height = self.browse_source_button.sizeHint().height()
        for button in (
            self.browse_source_button,
            self.home_button,
            self.away_button,
            self.generate_button,
            self.stop_button,
        ):
            button.setFixedHeight(height)

    def _card(self, title: str, description: str = ""):
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)
        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        layout.addWidget(heading)
        if description:
            detail = QLabel(description)
            detail.setObjectName("muted")
            detail.setWordWrap(True)
            layout.addWidget(detail)
        return card, layout

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        source_card, source_layout = self._card(
            "Source Recording",
            "Choose the Falcon MP4. The source and selected profile are validated automatically when generation starts.",
        )
        source_layout.setContentsMargins(12, 10, 12, 10)
        source_layout.setSpacing(5)
        source_description = source_card.findChildren(QLabel)
        if len(source_description) > 1:
            source_description[1].setWordWrap(False)
        source_row = QHBoxLayout()
        self.source_edit = QLineEdit()
        self.source_edit.setPlaceholderText("Select a Falcon match recording (.mp4)")
        self.source_edit.setClearButtonEnabled(True)
        self.source_edit.textEdited.connect(self._source_edited)
        self.browse_source_button = QPushButton("Browse")
        self.browse_source_button.setObjectName("secondaryButton")
        self.browse_source_button.setProperty("compactCameraButton", True)
        self.browse_source_button.setIcon(self._icon("folder-open"))
        self.browse_source_button.setFixedHeight(36)
        self.browse_source_button.clicked.connect(self._browse_source)
        source_row.addWidget(self.source_edit, 1)
        source_row.addWidget(self.browse_source_button)
        source_layout.addLayout(source_row)

        self.source_status = QLabel("No MP4 selected · Source validation pending")
        self.source_status.setObjectName("muted")
        self.source_status.setWordWrap(False)
        source_layout.addWidget(self.source_status)

        destination_card, destination_layout = self._card("Destination")
        destination_layout.setContentsMargins(12, 10, 12, 10)
        destination_layout.setSpacing(5)
        match_name_row = QHBoxLayout()
        match_name_row.setSpacing(8)
        destination_label = QLabel("Match Name")
        destination_label.setObjectName("muted")
        destination_label.setFixedWidth(82)
        self.match_name_edit = QLineEdit()
        self.match_name_edit.setPlaceholderText("Enter match name")
        self.match_name_edit.setMinimumWidth(130)
        self.match_name_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.match_name_edit.textEdited.connect(self._match_name_edited)
        self.match_name_edit.editingFinished.connect(self._persist_match_name)
        match_name_row.addWidget(destination_label)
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
        self.output_values: dict[str, QLabel] = {}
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
            self.output_values[key] = value
        destination_layout.addLayout(destination_grid)

        self.source_card = source_card
        self.destination_card = destination_card
        source_destination_row = QHBoxLayout()
        source_destination_row.setSpacing(12)
        source_destination_row.addWidget(source_card, 6)
        source_destination_row.addWidget(destination_card, 4)
        root.addLayout(source_destination_row)

        profile_card, profile_layout = self._card(
            "Active Full Match Profile",
            "Full Match uses the selected venue's Full Match Intro, then the shared Squad Intro, the source recording and the shared Outro. Configure the Full Match Intro in Settings → Full Match and the shared graphics in Settings → General.",
        )
        self.profile_status = QLabel()
        self.profile_status.setObjectName("muted")
        self.profile_status.setWordWrap(True)
        profile_layout.addWidget(self.profile_status)
        root.addWidget(profile_card)

        actions = QHBoxLayout()
        self.home_button = QPushButton("Home")
        self.away_button = QPushButton("Away")
        for button in (self.home_button, self.away_button):
            button.setCheckable(True)
            button.setObjectName("venueButton")
            button.setFixedHeight(36)
        self.home_button.clicked.connect(lambda: self.set_active_venue("home"))
        self.away_button.clicked.connect(lambda: self.set_active_venue("away"))

        self.generate_button = QPushButton("Generate Full Match")
        self.generate_button.setObjectName("primaryButton")
        self.generate_button.setIcon(self._icon("file-video"))
        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("secondaryButton")
        self.stop_button.setIcon(self._icon("circle-stop"))
        self.stop_button.setEnabled(False)
        for button in (
            self.generate_button,
            self.stop_button,
        ):
            button.setProperty("compactCameraButton", True)
            button.setFixedHeight(36)
        self.generate_button.clicked.connect(self.generate_full_match)
        self.stop_button.clicked.connect(self.stop_task)
        for button in (
            self.home_button,
            self.away_button,
            self.generate_button,
            self.stop_button,
        ):
            actions.addWidget(button)
        actions.addStretch(1)
        root.addLayout(actions)

        progress_card, progress_layout = self._card("Generation progress")
        current_heading = QHBoxLayout()
        self.current_progress_title = QLabel("Current stage")
        self.current_progress_title.setObjectName("muted")
        self.current_progress_label = QLabel("0%")
        self.current_progress_label.setObjectName("muted")
        self.current_elapsed_label = QLabel("Elapsed 00:00 · Remaining —")
        self.current_elapsed_label.setObjectName("muted")
        current_heading.addWidget(self.current_progress_title, 1)
        current_heading.addWidget(self.current_progress_label)
        current_heading.addWidget(self.current_elapsed_label)
        progress_layout.addLayout(current_heading)
        self.current_progress = QProgressBar()
        self.current_progress.setRange(0, 1000)
        self.current_progress.setValue(0)
        self.current_progress.setTextVisible(True)
        self.current_progress.setFormat("%p%")
        progress_layout.addWidget(self.current_progress)

        overall_heading = QHBoxLayout()
        overall_title = QLabel("Overall progress")
        overall_title.setObjectName("muted")
        self.overall_progress_label = QLabel("0%")
        self.overall_progress_label.setObjectName("muted")
        self.overall_elapsed_label = QLabel("Elapsed 00:00 · Remaining —")
        self.overall_elapsed_label.setObjectName("muted")
        overall_heading.addWidget(overall_title, 1)
        overall_heading.addWidget(self.overall_progress_label)
        overall_heading.addWidget(self.overall_elapsed_label)
        progress_layout.addLayout(overall_heading)
        self.overall_progress = QProgressBar()
        self.overall_progress.setRange(0, 1000)
        self.overall_progress.setValue(0)
        self.overall_progress.setTextVisible(True)
        self.overall_progress.setFormat("%p%")
        progress_layout.addWidget(self.overall_progress)
        self.status_label = QLabel("Select a recording to begin.")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        progress_layout.addWidget(self.status_label)
        root.addWidget(progress_card)
        root.addStretch(1)

    def _load_saved_selection(self) -> None:
        settings = self.config_manager.section("full_match")
        workflow = self.config_manager.section("workflow")
        source = str(settings.get("source_video", "") or "")
        match_name = str(workflow.get("match_name", "") or "").strip()
        if source:
            self.source_edit.setText(source)
        if match_name:
            self.match_name_edit.setText(match_name)
            self._auto_match_name = False
        elif source:
            self._set_default_match_name(source)
        self._update_destination_preview()

    def _source_edited(self, value: str) -> None:
        self._preflight = None
        self.source_status.setText("Source changed · Will validate when Generate Full Match is pressed.")
        if self._auto_match_name or not self.match_name_edit.text().strip():
            self._set_default_match_name(value)
        self._update_destination_preview()
        self._update_actions()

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
        self._source_edited(path)
        self.config_manager.update_section("full_match", {"source_video": path})

    def set_shared_match_name(self, value: str) -> None:
        """Reflect the other production page's shared Match Name without writing config."""
        self._auto_match_name = False
        self.match_name_edit.setText(str(value))
        self._update_destination_preview()

    def _set_destination_values(self, *, video: str, thumbnail: str, folder: str) -> None:
        values = {"video": video, "thumbnail": thumbnail, "folder": folder}
        for key, value in values.items():
            label = self.output_values[key]
            label.setText(value)
            label.setToolTip(value)

    def _update_destination_preview(self) -> None:
        source_value = self.source_edit.text().strip()
        if not source_value:
            self._set_destination_values(
                video="Full Match - Match Name.mp4",
                thumbnail="Full Match - Match Name.jpg",
                folder="Match folder",
            )
            return
        try:
            output = match_output_path(source_value, "Full Match", self._effective_match_name())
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

    def _persist_match_name(self) -> str:
        match_name = self._effective_match_name()
        self.config_manager.update_section("workflow", {"match_name": match_name})
        return match_name

    def _browse_source(self) -> None:
        current = self.source_edit.text().strip()
        start = str(Path(current).parent) if current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose Falcon match recording",
            start,
            "MP4 video files (*.mp4);;All files (*.*)",
        )
        if path:
            self.source_edit.setText(path)
            self._source_edited(path)

    def _active_profile_summary(self) -> str:
        full_match = self.config_manager.section("full_match")
        full_profiles = full_match.get("profiles", {})
        full_profiles = full_profiles if isinstance(full_profiles, dict) else {}
        full_profile = full_profiles.get(self._active_venue, {})
        full_profile = full_profile if isinstance(full_profile, dict) else {}
        general = self.config_manager.section("combined_highlights")
        profiles = general.get("profiles", {})
        profiles = profiles if isinstance(profiles, dict) else {}
        profile = profiles.get(self._active_venue, {})
        profile = profile if isinstance(profile, dict) else {}
        labels = (
            ("Full Match Intro", str(full_profile.get("intro_1", "") or "").strip()),
            ("Squad Intro", str(profile.get("intro_2", "") or "").strip()),
            ("Outro", str(profile.get("outro", "") or "").strip()),
        )
        parts = []
        for label, path in labels:
            parts.append(f"{label}: {Path(path).name if path else 'Not configured'}")
        export_mode = str(full_match.get("export_mode", "youtube_optimised")).replace("_", " ").title()
        audio_mode = str(full_match.get("audio_mode", "none")).replace("_", " ").title()
        parts.append(f"Quality: {export_mode}")
        parts.append(f"Audio: {audio_mode}")
        return f"{self._active_venue.title()} profile · " + " · ".join(parts)

    def _reset_progress(self) -> None:
        self.current_progress_title.setText("Current stage")
        self.current_progress.setValue(0)
        self.current_progress_label.setText("0%")
        self.current_elapsed_label.setText("Elapsed 00:00 · Remaining —")
        self.overall_progress.setValue(0)
        self.overall_progress_label.setText("0%")
        self.overall_elapsed_label.setText("Elapsed 00:00 · Remaining —")

    def set_active_venue(self, venue: str, *, save: bool = True) -> None:
        if self._active_task_id:
            self.home_button.setChecked(self._active_venue == "home")
            self.away_button.setChecked(self._active_venue == "away")
            return
        selected = str(venue).strip().casefold()
        if selected not in {"home", "away"}:
            selected = "home"
        changed = selected != self._active_venue
        self._active_venue = selected
        self.home_button.setChecked(selected == "home")
        self.away_button.setChecked(selected == "away")
        self.profile_status.setText(self._active_profile_summary())
        if changed:
            self._preflight = None
            self.source_status.setText("Venue profile changed · Will validate when generating.")
        if save:
            self.config_manager.update_section("workflow", {"venue": selected})
            self.venue_changed.emit(selected)
        self._update_actions()

    def invalidate_preflight(self) -> None:
        """Require source validation again after graphics or export settings change."""
        if self._preflight is None:
            return
        self._preflight = None
        self.profile_status.setText(self._active_profile_summary())
        self._update_destination_preview()
        self.source_status.setText(
            "Full Match settings changed · Will validate when generating."
        )
        self.status_label.setText(
            "Full Match settings changed. Please validate the source again before generating."
        )
        self._update_actions()

    def load_source(self) -> None:
        if self._active_task_id:
            return
        source = Path(self.source_edit.text().strip()).expanduser()
        if not source.is_file() or source.suffix.casefold() != ".mp4":
            show_themed_message(
                self,
                "Select a Falcon recording",
                "Choose an existing MP4 recording before validating the source.",
                kind="warning",
            )
            return
        try:
            self.config_manager.update_section(
                "full_match", {"source_video": str(source.resolve())}
            )
        except OSError as exc:
            show_themed_message(self, "Could not save source", str(exc), kind="error")
            return

        self._preflight = None
        self._reset_progress()
        self.source_status.setText("Reading the source video and validating the selected profile…")
        self.status_label.setText("Validating Full Match source…")
        self._update_actions()
        self._start_task(
            "full-match-preflight",
            lambda cancel, report: self.full_match_service.prepare_source(
                source,
                self._active_venue,
                cancel,
                report,
            ),
            resource_key=f"full-match-source:{source.resolve()}",
        )

    def generate_full_match(self) -> None:
        if self._active_task_id:
            return
        source = Path(self.source_edit.text().strip()).expanduser().resolve()
        if not source.is_file() or source.suffix.casefold() != ".mp4":
            show_themed_message(
                self, "Select a Falcon recording",
                "Choose an existing MP4 recording before generating the Full Match video.",
                kind="warning",
            )
            return
        match_name = self._persist_match_name()
        output = match_output_path(source, "Full Match", match_name).resolve()
        if output.suffix.casefold() != ".mp4" or output == source:
            show_themed_message(
                self, "Invalid output filename",
                "The Full Match output must be an MP4 and cannot overwrite the source recording.",
                kind="warning",
            )
            return
        thumbnail = output.with_suffix(".jpg")
        overwrite = False
        if output.exists() or thumbnail.exists():
            overwrite = ask_themed_question(
                self, "Replace Full Match export",
                f"{output.name} or its thumbnail already exists. Replace the existing MP4 and JPG?",
                accept_text="Replace", reject_text="Cancel", kind="warning",
            )
            if not overwrite:
                return
        try:
            self.config_manager.update_section("full_match", {"source_video": str(source)})
        except OSError as exc:
            show_themed_message(self, "Could not save output path", str(exc), kind="error")
            return

        venue = self._active_venue
        self._preflight = None
        self._reset_progress()
        self.source_status.setText("Validating source and selected profile…")
        self.status_label.setText(f"Validating source before Full Match generation ({venue.title()} profile).")

        def validate_and_export(cancel, report):
            prepared = self.full_match_service.prepare_source(source, venue, cancel, report)
            cancel.raise_if_cancelled()
            report.progress(0.0, "Starting Full Match export", "Source validation passed; starting export.")
            return self.full_match_service.export(
                prepared, output, cancel, report, overwrite=overwrite,
            )

        self._start_task(
            "full-match-export",
            validate_and_export,
            resource_key=f"full-match-export:{source}",
        )

    def stop_task(self) -> None:
        if self._active_task_id:
            self.task_manager.cancel(self._active_task_id)
            self.status_label.setText("Stopping Full Match export…")

    def _start_task(self, operation: str, function, *, resource_key: str) -> None:
        try:
            task_id = self.task_manager.start(operation, function, resource_key=resource_key)
        except ActiveTaskConflict as exc:
            self.status_label.setText(str(exc))
            return
        self._active_task_id = task_id
        self._active_operation = operation
        self._operation_started_at = time.monotonic()
        self.stop_button.setEnabled(True)
        self.browse_source_button.setEnabled(False)
        self.source_edit.setEnabled(False)
        self.match_name_edit.setEnabled(False)
        self.generate_button.setEnabled(False)
        self.home_button.setEnabled(False)
        self.away_button.setEnabled(False)

    def _update_actions(self) -> None:
        running = bool(self._active_task_id)
        valid_source = Path(self.source_edit.text().strip()).expanduser().is_file()
        self.generate_button.setEnabled(
            not running and valid_source
        )
        self.stop_button.setEnabled(running)
        self.browse_source_button.setEnabled(not running)
        self.source_edit.setEnabled(not running)
        self.match_name_edit.setEnabled(not running)
        self.home_button.setEnabled(not running)
        self.away_button.setEnabled(not running)

    def _on_task_changed(self, snapshot: TaskSnapshot) -> None:
        if snapshot.task_id != self._active_task_id:
            return
        progress = snapshot.progress
        if progress is not None:
            if progress.stage:
                self.current_progress_title.setText(progress.stage)
            if progress.fraction is not None:
                stage_fraction = max(0.0, min(1.0, float(progress.fraction)))
                self.current_progress.setValue(int(stage_fraction * 1000))
                self.current_progress_label.setText(f"{stage_fraction * 100:.0f}%")
            overall_fraction = (
                progress.overall_fraction
                if progress.overall_fraction is not None else progress.fraction
            )
            if overall_fraction is not None:
                overall_value = max(0.0, min(1.0, float(overall_fraction)))
                self.overall_progress.setValue(int(overall_value * 1000))
                self.overall_progress_label.setText(f"{overall_value * 100:.0f}%")
            if progress.current_elapsed_seconds is not None or progress.current_remaining_seconds is not None:
                current_remaining = (
                    _clock_text(progress.current_remaining_seconds)
                    if progress.current_remaining_seconds is not None else "estimating"
                )
                self.current_elapsed_label.setText(
                    f"Elapsed {_clock_text(progress.current_elapsed_seconds)} · Remaining {current_remaining}"
                )
            elif progress.stage:
                self.current_elapsed_label.setText("Elapsed — · Remaining estimating")
            remaining = (
                _clock_text(progress.remaining_seconds)
                if progress.remaining_seconds is not None else "estimating"
            )
            self.overall_elapsed_label.setText(
                f"Elapsed {_clock_text(progress.elapsed_seconds)} · Remaining {remaining}"
            )
            if progress.message:
                self.status_label.setText(progress.message)

        if snapshot.state == TaskState.CANCELLING:
            self.stop_button.setEnabled(False)
            self.status_label.setText(
                "Cancellation requested. Waiting for the current FFmpeg operation to stop."
            )

        if snapshot.finished_at is not None:
            if snapshot.state == TaskState.CANCELLED:
                self.status_label.setText(
                    "Full Match generation stopped. The source recording remains unchanged."
                )
            elif snapshot.state == TaskState.FAILED:
                self.status_label.setText(
                    f"Full Match operation failed: {snapshot.error or 'Unknown error'}. See Logs for details."
                )
            self._active_task_id = None
            self._active_operation = None
            self._update_actions()

    def _on_task_result(self, task_id: str, result) -> None:
        if task_id != self._active_task_id:
            return
        if isinstance(result, FullMatchPreflight):
            self._preflight = result
            self.source_status.setText(
                f"Validated MP4 · {result.width}×{result.height} · "
                f"{result.frame_rate:.3f} fps · {result.video_codec} · "
                f"{result.duration_seconds / 60:.1f} min · "
                f"{'Audio available' if result.has_audio else 'No audio stream'}"
            )
            self.profile_status.setText(self._active_profile_summary())
            self.status_label.setText(
                f"Source validated. Estimated final timeline: {result.total_duration_seconds / 60:.1f} minutes."
            )
            self._update_actions()
            return
        if isinstance(result, FullMatchExportResult):
            self.current_progress.setValue(1000)
            self.current_progress_label.setText("100%")
            self.overall_progress.setValue(1000)
            self.overall_progress_label.setText("100%")
            self.current_elapsed_label.setText("Elapsed complete · Remaining 00:00")
            self.overall_elapsed_label.setText("Elapsed complete · Remaining 00:00")
            self.status_label.setText(
                f"Full Match export completed and verified: {result.output_video}"
            )
            export_seconds = (time.monotonic() - self._operation_started_at) if self._operation_started_at is not None else None
            show_themed_message(
                self,
                "Full Match created",
                (
                    f"Video: {result.output_video}\n"
                    f"Thumbnail: {result.thumbnail}\n"
                    f"Export time: {_clock_text(export_seconds)}\n"
                    f"Video duration: {_clock_text(result.duration_seconds)}\n"
                    f"Profile: {result.width}×{result.height} at {result.frame_rate:.3f} fps"
                ),
                kind="success",
                wide=True,
            )
            self._operation_started_at = None
            return

    def _on_task_failed(self, task_id: str, error: str) -> None:
        if task_id != self._active_task_id:
            return
        if self._active_operation == "full-match-preflight":
            self._preflight = None
            self.source_status.setText("Source validation failed. Check the message and Logs.")
        self.status_label.setText(f"Full Match operation failed: {error}. See Logs for details.")
        self._active_task_id = None
        self._active_operation = None
        self._operation_started_at = None
        self._update_actions()

    def _on_task_log(self, task_id: str, level: str, message: str) -> None:
        if task_id == self._active_task_id:
            getattr(self.logger, level.casefold(), self.logger.info)(message)
