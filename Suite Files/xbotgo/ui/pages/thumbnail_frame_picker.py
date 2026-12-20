"""Native Qt Thumbnail Frame Picker page."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSlider, QSizePolicy, QVBoxLayout, QWidget,
)

from xbotgo.core.errors import ActiveTaskConflict
from xbotgo.core.models import TaskState
from xbotgo.ui.dialogs import ask_themed_question, show_themed_message


class ThumbnailFramePickerPage(QWidget):
    """Choose a frame from a Falcon MP4 and save a source-resolution JPG."""

    def __init__(self, thumbnail_service, task_manager, config_manager, logger: logging.Logger | None = None, parent=None):
        super().__init__(parent)
        self.thumbnail_service = thumbnail_service
        self.task_manager = task_manager
        self.config_manager = config_manager
        thumbnail_settings = self.config_manager.section("thumbnail")
        self._preferred_frame_time = float(thumbnail_settings.get("frame_time_seconds", 1.1))
        if not 0.0 <= self._preferred_frame_time <= 86400.0:
            self._preferred_frame_time = 1.1
        self.logger = logger or logging.getLogger("xbotgo.thumbnail.ui")
        self._active_task_id: str | None = None
        self._task_kind: str | None = None
        self._duration = 0.0
        self._preview_bytes: bytes | None = None
        self._build_ui()
        self.task_manager.task_changed.connect(self._on_task_changed)
        self.task_manager.result_ready.connect(self._on_task_result)
        self.task_manager.task_failed.connect(self._on_task_failed)

    def _card(self, title: str, description: str = ""):
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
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
            "Select the Falcon MP4. The frame picker reads the video duration and extracts a preview without blocking the interface.",
        )
        source_row = QHBoxLayout()
        self.source_edit = QLineEdit()
        self.source_edit.setPlaceholderText("Select a Falcon match recording (.mp4)")
        self.source_edit.setClearButtonEnabled(True)
        self.source_edit.textEdited.connect(self._source_edited)
        self.browse_button = QPushButton("Browse")
        self.browse_button.setObjectName("secondaryButton")
        self.browse_button.clicked.connect(self._browse_source)
        self.source_edit.returnPressed.connect(self.load_source)
        source_row.addWidget(self.source_edit, 1)
        source_row.addWidget(self.browse_button)
        source_layout.addLayout(source_row)
        self.source_status = QLabel("No MP4 selected.")
        self.source_status.setObjectName("muted")
        source_layout.addWidget(self.source_status)
        root.addWidget(source_card)

        frame_card, frame_layout = self._card("Frame Selection", "Enter a precise time in seconds or move the slider to choose a frame.")
        controls = QHBoxLayout()
        self.time_spin = QDoubleSpinBox()
        self.time_spin.setRange(0.0, 86400.0)
        self.time_spin.setDecimals(3)
        self.time_spin.setSingleStep(0.1)
        self.time_spin.setValue(self._preferred_frame_time)
        self.time_spin.setSuffix(" s")
        self.time_spin.setMaximumWidth(150)
        self.time_spin.setEnabled(False)
        self.time_spin.editingFinished.connect(self._time_edited)
        controls.addWidget(QLabel("Frame time"))
        controls.addWidget(self.time_spin)
        self.duration_label = QLabel("Duration: —")
        self.duration_label.setObjectName("muted")
        controls.addWidget(self.duration_label)
        controls.addStretch(1)
        self.preview_button = QPushButton("Preview Frame")
        self.preview_button.setObjectName("secondaryButton")
        self.preview_button.clicked.connect(self.preview_selected_frame)
        self.preview_button.setEnabled(False)
        controls.addWidget(self.preview_button)
        frame_layout.addLayout(controls)
        self.time_slider = QSlider(Qt.Orientation.Horizontal)
        self.time_slider.setRange(0, 0)
        self.time_slider.setEnabled(False)
        self.time_slider.sliderReleased.connect(self._slider_released)
        frame_layout.addWidget(self.time_slider)
        root.addWidget(frame_card)

        preview_card, preview_layout = self._card("Frame Preview")
        self.preview_label = QLabel("Load an MP4 to preview a frame.")
        self.preview_label.setObjectName("thumbnailPreview")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumSize(480, 270)
        self.preview_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview_label.setWordWrap(True)
        preview_layout.addWidget(self.preview_label, 1)
        self.preview_details = QLabel("Preview is scaled to fit. The saved JPG retains the original video resolution.")
        self.preview_details.setObjectName("muted")
        preview_layout.addWidget(self.preview_details)
        root.addWidget(preview_card, 1)

        actions = QHBoxLayout()
        self.output_label = QLabel("Output: source-name.jpg")
        self.output_label.setObjectName("muted")
        actions.addWidget(self.output_label, 1)
        self.save_button = QPushButton("Generate JPG")
        self.save_button.setObjectName("primaryButton")
        self.save_button.clicked.connect(self.save_frame)
        self.save_button.setEnabled(False)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("secondaryButton")
        self.stop_button.clicked.connect(self.stop_task)
        self.stop_button.setEnabled(False)
        actions.addWidget(self.save_button)
        actions.addWidget(self.stop_button)
        root.addLayout(actions)
        self.status_label = QLabel("Select an MP4 to begin.")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

    def _source_edited(self, _value: str) -> None:
        self._duration = 0.0
        self._preview_bytes = None
        self.time_spin.setEnabled(False)
        self.time_slider.setEnabled(False)
        self.preview_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.preview_label.setPixmap(QPixmap())
        self.preview_label.setText("Select an MP4 to preview a frame.")
        self.source_status.setText("Source changed · Press Enter to load the video.")

    def _browse_source(self) -> None:
        current = self.source_edit.text().strip()
        start = str(Path(current).parent) if current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose Falcon match recording", start,
            "MP4 video files (*.mp4);;All files (*.*)",
        )
        if path:
            self.source_edit.setText(path)
            self._source_edited(path)
            self.load_source()

    def _source_path(self) -> Path | None:
        value = self.source_edit.text().strip()
        return Path(value).expanduser().resolve() if value else None

    def _current_time(self) -> float:
        return min(max(0.0, self.time_spin.value()), max(0.0, self._duration - 0.001))

    def load_source(self) -> None:
        if self._active_task_id:
            return
        source = self._source_path()
        if source is None or not source.is_file() or source.suffix.casefold() != ".mp4":
            show_themed_message(self, "Select a Falcon recording", "Choose an existing MP4 recording.", kind="warning")
            return
        self._start_task(
            "thumbnail-probe",
            lambda cancel, report: self.thumbnail_service.probe_source(source, cancel, report),
            source,
        )
        self.status_label.setText("Reading video information…")

    def _time_edited(self) -> None:
        if self._duration <= 0:
            return
        value = self._current_time()
        self.time_spin.setValue(value)
        self.time_slider.setValue(int(round(value * 1000)))
        self._save_preferred_frame_time(value)
        self.preview_selected_frame()

    def _slider_released(self) -> None:
        if self._duration <= 0:
            return
        value = min(self.time_slider.value() / 1000.0, max(0.0, self._duration - 0.001))
        self.time_spin.setValue(value)
        self._save_preferred_frame_time(value)
        self.preview_selected_frame()

    def _save_preferred_frame_time(self, value: float) -> None:
        value = max(0.0, float(value))
        if abs(value - self._preferred_frame_time) < 0.0005:
            return
        self._preferred_frame_time = value
        self.config_manager.update_section("thumbnail", {"frame_time_seconds": value})

    def preview_selected_frame(self) -> None:
        if self._active_task_id or self._duration <= 0:
            return
        source = self._source_path()
        if source is None:
            return
        timestamp = self._current_time()
        self.time_spin.setValue(timestamp)
        self._start_task(
            "thumbnail-preview",
            lambda cancel, report: self.thumbnail_service.preview_frame(
                source, timestamp, self._duration, cancel, report
            ),
            source,
        )

    def save_frame(self) -> None:
        if self._active_task_id or self._duration <= 0:
            return
        source = self._source_path()
        if source is None:
            return
        output = source.with_suffix(".jpg")
        overwrite = False
        if output.exists():
            overwrite = ask_themed_question(
                self, "Replace JPG", f"{output.name} already exists. Replace it?",
                accept_text="Replace", reject_text="Cancel", kind="warning",
            )
            if not overwrite:
                return
        timestamp = self._current_time()
        self._start_task(
            "thumbnail-save",
            lambda cancel, report: self.thumbnail_service.save_frame(
                source, timestamp, self._duration, cancel, report
            ),
            source,
        )

    def stop_task(self) -> None:
        if self._active_task_id:
            self.task_manager.cancel(self._active_task_id)
            self.status_label.setText("Stopping thumbnail operation…")

    def _start_task(self, kind: str, function, source: Path) -> None:
        try:
            task_id = self.task_manager.start(
                kind, function, resource_key=f"thumbnail:{source.resolve()}"
            )
        except ActiveTaskConflict as exc:
            self.status_label.setText(str(exc))
            return
        self._active_task_id = task_id
        self._task_kind = kind
        self._set_busy(True)

    def _set_busy(self, busy: bool) -> None:
        self.browse_button.setEnabled(not busy)
        self.source_edit.setEnabled(not busy)
        self.time_spin.setEnabled(not busy and self._duration > 0)
        self.time_slider.setEnabled(not busy and self._duration > 0)
        self.preview_button.setEnabled(not busy and self._duration > 0)
        self.save_button.setEnabled(not busy and self._duration > 0)
        self.stop_button.setEnabled(busy)

    def _on_task_changed(self, snapshot) -> None:
        if snapshot.task_id != self._active_task_id:
            return
        if snapshot.state == TaskState.CANCELLING:
            self.stop_button.setEnabled(False)
            self.status_label.setText("Cancellation requested…")
        if snapshot.finished_at is not None and snapshot.state == TaskState.CANCELLED:
            self._active_task_id = None
            self._task_kind = None
            self._set_busy(False)
            self.status_label.setText("Operation cancelled.")

    def _on_task_result(self, task_id: str, result) -> None:
        if task_id != self._active_task_id:
            return
        kind = self._task_kind
        self._active_task_id = None
        self._task_kind = None
        self._set_busy(False)
        if kind == "thumbnail-probe":
            self._duration = float(result["duration"])
            self.time_slider.setRange(0, max(0, int(self._duration * 1000)))
            self.time_spin.setRange(0.0, max(0.0, self._duration - 0.001))
            selected_time = min(self._preferred_frame_time, max(0.0, self._duration - 0.001))
            self.time_spin.setValue(selected_time)
            self.time_slider.setValue(int(round(selected_time * 1000)))
            self.duration_label.setText(f"Duration: {self._duration:.3f} seconds")
            self.source_status.setText(
                f"Loaded MP4 · {result['width']}×{result['height']} · {self._duration / 60:.2f} minutes"
            )
            self.output_label.setText(f"Output: {Path(result['source']).with_suffix('.jpg').name}")
            self._set_busy(False)
            self.preview_selected_frame()
        elif kind == "thumbnail-preview":
            self._preview_bytes = result
            pixmap = QPixmap()
            if not pixmap.loadFromData(result):
                self.preview_label.setText("The extracted preview image could not be displayed.")
                self.status_label.setText("Preview image format was not recognised.")
                return
            self.preview_label.setPixmap(pixmap.scaled(
                self.preview_label.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))
            self.preview_details.setText(f"Preview at {self._current_time():.3f} seconds · Saved JPG retains source resolution.")
            self.status_label.setText("Preview ready.")
        elif kind == "thumbnail-save":
            self.status_label.setText(f"Thumbnail created: {result}")
            show_themed_message(
                self,
                "Thumbnail created successfully",
                (
                    "Your JPG thumbnail has been saved.\n\n"
                    f"File: {Path(result).name}\n"
                    f"Frame time: {self._current_time():.3f} seconds\n\n"
                    "Saved in the same folder as the source recording."
                ),
                kind="success",
                wide=True,
            )

    def _on_task_failed(self, task_id: str, error: str) -> None:
        if task_id != self._active_task_id:
            return
        self._active_task_id = None
        self._task_kind = None
        self._set_busy(False)
        self.status_label.setText(f"Thumbnail operation failed: {error}. See Logs for details.")
        self.logger.error("Thumbnail operation failed: %s", error)
        show_themed_message(self, "Thumbnail operation failed", str(error), kind="error")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._preview_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(self._preview_bytes):
                self.preview_label.setPixmap(pixmap.scaled(
                    self.preview_label.size(), Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                ))
