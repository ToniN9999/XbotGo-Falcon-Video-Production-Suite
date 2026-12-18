"""Embedded video preview for marker-based highlight clip windows."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PySide6.QtMultimediaWidgets import QVideoWidget
    MULTIMEDIA_AVAILABLE = True
except ImportError:  # Keep the application usable on systems without Qt Multimedia.
    QAudioOutput = QMediaPlayer = QVideoWidget = None
    MULTIMEDIA_AVAILABLE = False


class VideoPreviewPanel(QWidget):
    """Play a selected source-video segment inside the Highlight Generation page."""

    playback_error = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._start_ms = 0
        self._end_ms = 0
        self._pending_play = False
        self._source_url: QUrl | None = None
        self._always_fullscreen = False
        self._seeking = False
        self._fullscreen_dialog: QDialog | None = None
        self._fullscreen_video = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        self.video_frame = QWidget()
        self.video_frame.setObjectName("videoPreviewFrame")
        self.video_frame.setMinimumHeight(180)
        self.video_frame.setMinimumWidth(240)
        if MULTIMEDIA_AVAILABLE:
            frame_layout = QVBoxLayout(self.video_frame)
            frame_layout.setContentsMargins(0, 0, 0, 0)
            self.video_widget = QVideoWidget(self.video_frame)
            frame_layout.addWidget(self.video_widget)
            self.player = QMediaPlayer(self)
            self.audio_output = QAudioOutput(self)
            self.player.setAudioOutput(self.audio_output)
            self.player.setVideoOutput(self.video_widget)
            self.player.positionChanged.connect(self._position_changed)
            self.player.durationChanged.connect(self._duration_changed)
            self.player.mediaStatusChanged.connect(self._media_status_changed)
            self.player.errorOccurred.connect(self._player_error)
        else:
            fallback = QLabel("Video preview is unavailable because Qt Multimedia is not installed.")
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fallback.setWordWrap(True)
            fallback.setObjectName("muted")
            layout = QVBoxLayout(self.video_frame)
            layout.addWidget(fallback)
            self.video_widget = None
            self.player = None
            self.audio_output = None
        root.addWidget(self.video_frame, 1)

        controls = QHBoxLayout()
        self.play_pause_button = QPushButton("Play")
        self.play_pause_button.setObjectName("secondaryButton")
        self.play_pause_button.setEnabled(False)
        self.play_pause_button.clicked.connect(self.toggle_play_pause)
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 0)
        self.position_slider.setEnabled(False)
        self.position_slider.sliderMoved.connect(self._seek_relative)
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setObjectName("muted")
        self.fullscreen_button = QPushButton("Full screen")
        self.fullscreen_button.setObjectName("secondaryButton")
        self.fullscreen_button.setEnabled(False)
        self.fullscreen_button.clicked.connect(self.open_fullscreen)
        controls.addWidget(self.play_pause_button)
        controls.addWidget(self.position_slider, 1)
        controls.addWidget(self.time_label)
        controls.addWidget(self.fullscreen_button)
        root.addLayout(controls)
        self.status_label = QLabel("Select a planned clip and choose Play selected preview.")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

    def play_clip(self, source_video: str | Path, start_seconds: float, end_seconds: float) -> None:
        if not MULTIMEDIA_AVAILABLE or self.player is None:
            self.status_label.setText("Qt Multimedia is unavailable on this installation.")
            return
        source = Path(source_video).expanduser().resolve()
        if not source.is_file():
            self.status_label.setText(f"Preview source not found: {source}")
            return
        start = max(0, int(float(start_seconds) * 1000))
        end = max(start + 1, int(float(end_seconds) * 1000))
        self._start_ms = start
        self._end_ms = end
        requested_url = QUrl.fromLocalFile(str(source))
        same_source = self._source_url == requested_url and self.player.source() == requested_url
        self.player.stop()
        self._pending_play = True
        self.position_slider.setRange(0, end - start)
        self.position_slider.setValue(0)
        self.time_label.setText(f"{self._clock(0)} / {self._clock(end-start)}")
        self.status_label.setText(f"Loading preview: {source.name}")
        self.play_pause_button.setEnabled(True)
        self.position_slider.setEnabled(True)
        self.fullscreen_button.setEnabled(True)
        if same_source and self.player.mediaStatus() in (
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.BufferedMedia,
        ):
            self._start_pending_playback()
        else:
            self._source_url = requested_url
            self.player.setSource(requested_url)

    def toggle_play_pause(self) -> None:
        if self.player is None:
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play_pause_button.setText("Play")
        else:
            if self._always_fullscreen and (self._fullscreen_dialog is None):
                self.open_fullscreen()
            self.player.play()
            self.play_pause_button.setText("Pause")

    def _media_status_changed(self, status) -> None:
        if self.player is None:
            return
        if status in (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia):
            if self._pending_play:
                self._start_pending_playback()
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.status_label.setText("This video format could not be decoded by the installed Qt Multimedia backend.")

    def _start_pending_playback(self) -> None:
        if self.player is None or not self._pending_play:
            return
        self.player.setPosition(self._start_ms)
        self._pending_play = False
        if self._always_fullscreen:
            self.open_fullscreen()
        self.player.play()
        self.play_pause_button.setText("Pause")
        self.status_label.setText("Playing selected clip preview.")

    def set_always_fullscreen(self, enabled: bool) -> None:
        self._always_fullscreen = bool(enabled)

    def _duration_changed(self, _duration: int) -> None:
        if self.player is not None and self._end_ms <= self._start_ms:
            self._end_ms = self.player.duration()
            self.position_slider.setRange(0, max(0, self._end_ms - self._start_ms))

    def _position_changed(self, position: int) -> None:
        if self._end_ms and position >= self._end_ms:
            self.player.pause()
            self.player.setPosition(self._start_ms)
            self.play_pause_button.setText("Play")
            position = self._start_ms
        relative = max(0, min(self._end_ms - self._start_ms, position - self._start_ms))
        if not self.position_slider.isSliderDown():
            self.position_slider.setValue(relative)
        self.time_label.setText(f"{self._clock(relative)} / {self._clock(self._end_ms-self._start_ms)}")

    def _seek_relative(self, relative_ms: int) -> None:
        if self.player is not None:
            self.player.setPosition(self._start_ms + int(relative_ms))

    def _player_error(self, _error, message: str) -> None:
        detail = str(message or "Video preview failed.")
        self.status_label.setText(detail)
        self.playback_error.emit(detail)
        self.play_pause_button.setText("Play")

    def open_fullscreen(self) -> None:
        if not MULTIMEDIA_AVAILABLE or self.player is None or self.video_widget is None:
            return
        dialog = QDialog(self.window())
        dialog.setWindowTitle("Highlight preview")
        dialog.setWindowFlag(Qt.WindowType.Window, True)
        dialog.setStyleSheet(self.window().styleSheet())
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        video = QVideoWidget(dialog)
        layout.addWidget(video)
        self.player.setVideoOutput(video)
        self._fullscreen_dialog = dialog
        self._fullscreen_video = video
        dialog.finished.connect(self._restore_embedded_video)
        dialog.showFullScreen()

    def _restore_embedded_video(self, _result: int = 0) -> None:
        if self.player is not None and self.video_widget is not None:
            self.player.setVideoOutput(self.video_widget)
        self._fullscreen_dialog = None
        self._fullscreen_video = None

    def stop(self) -> None:
        if self.player is not None:
            self.player.stop()
        self.play_pause_button.setText("Play")
        self.play_pause_button.setEnabled(False)
        self.fullscreen_button.setEnabled(False)
        self.position_slider.setEnabled(False)
        self.position_slider.setValue(0)
        self.time_label.setText("00:00 / 00:00")
        self.status_label.setText("Select a planned clip and choose Play selected preview.")

    @staticmethod
    def _clock(milliseconds: int) -> str:
        seconds = max(0, int(milliseconds // 1000))
        hours, remainder = divmod(seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"
