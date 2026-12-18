"""Native Qt Full Match generation page."""
from __future__ import annotations

import logging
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
    QWidget,
)

from xbotgo.core.errors import ActiveTaskConflict, ValidationError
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
        self._auto_output_path = ""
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

    def _icon(self, name: str):
        return _qt_icon(name, self)

    def _sync_action_button_heights(self) -> None:
        height = self.browse_source_button.height()
        if height <= 0:
            height = self.browse_source_button.sizeHint().height()
        for button in (
            self.browse_source_button,
            self.browse_output_button,
            self.home_button,
            self.away_button,
            self.load_button,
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
            "Source recording",
            "Select the complete Falcon MP4 recording. Full Match checks the video profile and selected Home/Away graphics before export.",
        )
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
        self.source_status.setWordWrap(True)
        source_layout.addWidget(self.source_status)
        root.addWidget(source_card)

        output_card, output_layout = self._card(
            "Output file",
            "The verified MP4 and a matching JPG thumbnail are written to this location. The source recording is never overwritten.",
        )
        output_row = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Choose the Full Match output MP4")
        self.output_edit.setClearButtonEnabled(True)
        self.browse_output_button = QPushButton("Browse")
        self.browse_output_button.setObjectName("secondaryButton")
        self.browse_output_button.setProperty("compactCameraButton", True)
        self.browse_output_button.setIcon(self._icon("folder-open"))
        self.browse_output_button.setFixedHeight(36)
        self.browse_output_button.clicked.connect(self._browse_output)
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(self.browse_output_button)
        output_layout.addLayout(output_row)
        self.output_status = QLabel("Output thumbnail will use the same filename with a .jpg extension.")
        self.output_status.setObjectName("muted")
        output_layout.addWidget(self.output_status)
        root.addWidget(output_card)

        profile_card, profile_layout = self._card(
            "Active Full Match profile",
            "The shared Home/Away selection is used for Full Match Intro, Squad Intro and Outro. Configure the files and export quality in Settings → Full Match.",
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

        self.load_button = QPushButton("Load / Validate Source")
        self.load_button.setObjectName("secondaryButton")
        self.load_button.setIcon(self._icon("refresh-cw"))
        self.generate_button = QPushButton("Generate Full Match")
        self.generate_button.setObjectName("primaryButton")
        self.generate_button.setIcon(self._icon("file-video"))
        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("secondaryButton")
        self.stop_button.setIcon(self._icon("circle-stop"))
        self.stop_button.setEnabled(False)
        for button in (
            self.load_button,
            self.generate_button,
            self.stop_button,
        ):
            button.setProperty("compactCameraButton", True)
            button.setFixedHeight(36)
        self.load_button.clicked.connect(self.load_source)
        self.generate_button.clicked.connect(self.generate_full_match)
        self.stop_button.clicked.connect(self.stop_task)
        for button in (
            self.home_button,
            self.away_button,
            self.load_button,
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
        source = str(settings.get("source_video", "") or "")
        output = str(settings.get("output_video", "") or "")
        if source:
            self.source_edit.setText(source)
        if output:
            self.output_edit.setText(output)
            if source:
                expected = Path(source).expanduser().with_name(
                    f"{Path(source).stem}_Full_Match.mp4"
                )
                try:
                    if Path(output).expanduser().resolve() == expected.resolve():
                        self._auto_output_path = output
                except OSError:
                    pass
        elif source:
            self._set_default_output(source)

    def _source_edited(self, value: str) -> None:
        self._preflight = None
        self.source_status.setText("Source changed · Load / Validate Source before generating.")
        current_output = self.output_edit.text().strip()
        if not current_output or (self._auto_output_path and current_output == self._auto_output_path):
            self._set_default_output(value)
        self._update_actions()

    def _set_default_output(self, source_value: str) -> None:
        source = Path(str(source_value).strip()).expanduser()
        if source.name and source.suffix.casefold() == ".mp4":
            output = str(source.with_name(f"{source.stem}_Full_Match.mp4"))
            self.output_edit.setText(output)
            self._auto_output_path = output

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

    def _browse_output(self) -> None:
        current = self.output_edit.text().strip()
        start = str(Path(current).parent) if current else str(Path.home())
        suggested = current or "Full_Match.mp4"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Full Match video",
            str(Path(start) / Path(suggested).name),
            "MP4 video files (*.mp4)",
        )
        if path:
            output = Path(path)
            if output.suffix.casefold() != ".mp4":
                output = output.with_suffix(".mp4")
            self.output_edit.setText(str(output))
            self._auto_output_path = ""

    def _active_profile_summary(self) -> str:
        full_match = self.config_manager.section("full_match")
        profiles = full_match.get("profiles", {})
        profiles = profiles if isinstance(profiles, dict) else {}
        profile = profiles.get(self._active_venue, {})
        profile = profile if isinstance(profile, dict) else {}
        labels = (
            ("Full Match Intro", "intro_1"),
            ("Squad Intro", "intro_2"),
            ("Outro", "outro"),
        )
        parts = []
        for label, key in labels:
            path = str(profile.get(key, "") or "").strip()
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
            self.source_status.setText("Venue profile changed · Load / Validate Source again.")
        if save:
            self.config_manager.update_section("workflow", {"venue": selected})
            self.venue_changed.emit(selected)
        self._update_actions()

    def invalidate_preflight(self) -> None:
        """Require source validation again after graphics or export settings change."""
        if self._preflight is None:
            return
        self._preflight = None
        self.source_status.setText(
            "Full Match settings changed · Load / Validate Source again before generating."
        )
        self.status_label.setText(
            "Full Match settings changed. Validate the source again to apply the new profile."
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
        if self._preflight is None:
            show_themed_message(
                self,
                "Validate the source first",
                "Load / Validate Source before generating the Full Match video.",
                kind="warning",
            )
            return
        source = Path(self.source_edit.text().strip()).expanduser().resolve()
        if source != self._preflight.source_video or self._preflight.venue != self._active_venue:
            self._preflight = None
            self._update_actions()
            show_themed_message(
                self,
                "Source or profile changed",
                "Load / Validate Source again before generating the Full Match video.",
                kind="warning",
            )
            return
        output_value = self.output_edit.text().strip()
        if not output_value:
            show_themed_message(
                self,
                "Choose an output file",
                "Select where the Full Match MP4 should be saved.",
                kind="warning",
            )
            return
        output = Path(output_value).expanduser().resolve()
        if output.suffix.casefold() != ".mp4":
            show_themed_message(self, "Invalid output filename", "The Full Match output must be an MP4 file.", kind="warning")
            return
        if output == source:
            show_themed_message(self, "Invalid output filename", "The Full Match output cannot overwrite the source recording.", kind="warning")
            return
        overwrite = False
        if output.exists():
            overwrite = ask_themed_question(
                self,
                "Replace Full Match export",
                f"{output.name} already exists. Replace the existing MP4 and JPG thumbnail?",
                accept_text="Replace",
                reject_text="Cancel",
                kind="warning",
            )
            if not overwrite:
                return

        try:
            self.config_manager.update_section(
                "full_match",
                {
                    "source_video": str(source),
                    "output_video": str(output),
                },
            )
        except OSError as exc:
            show_themed_message(self, "Could not save output path", str(exc), kind="error")
            return

        self._reset_progress()
        self.status_label.setText(
            f"Preparing Full Match export using the {self._active_venue.title()} profile."
        )
        self._start_task(
            "full-match-export",
            lambda cancel, report: self.full_match_service.export(
                self._preflight,
                output,
                cancel,
                report,
                overwrite=overwrite,
            ),
            resource_key=f"full-match-export:{source.resolve()}",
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
        self.stop_button.setEnabled(True)
        self.load_button.setEnabled(False)
        self.browse_source_button.setEnabled(False)
        self.browse_output_button.setEnabled(False)
        self.source_edit.setEnabled(False)
        self.output_edit.setEnabled(False)
        self.generate_button.setEnabled(False)

    def _update_actions(self) -> None:
        running = bool(self._active_task_id)
        valid_source = Path(self.source_edit.text().strip()).expanduser().is_file()
        self.load_button.setEnabled(not running and valid_source)
        self.generate_button.setEnabled(
            not running
            and self._preflight is not None
            and bool(self.output_edit.text().strip())
        )
        self.stop_button.setEnabled(running)
        self.browse_source_button.setEnabled(not running)
        self.browse_output_button.setEnabled(not running)
        self.source_edit.setEnabled(not running)
        self.output_edit.setEnabled(not running)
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
            show_themed_message(
                self,
                "Full Match created",
                (
                    f"Video: {result.output_video}\n"
                    f"Thumbnail: {result.thumbnail}\n"
                    f"Duration: {_clock_text(result.duration_seconds)}\n"
                    f"Profile: {result.width}×{result.height} at {result.frame_rate:.3f} fps"
                ),
                kind="success",
            )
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
        self._update_actions()

    def _on_task_log(self, task_id: str, level: str, message: str) -> None:
        if task_id == self._active_task_id:
            getattr(self.logger, level.casefold(), self.logger.info)(message)
