"""Embedded video preview for marker-based highlight clip windows."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QColor, QPalette, QGuiApplication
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


class MiniPlayerDialog(QDialog):
    """Floating controls and video output for the source recording timeline."""

    def __init__(self, owner: "VideoPreviewPanel") -> None:
        super().__init__(owner.window(), Qt.WindowType.Window)
        self.owner = owner
        self.setWindowTitle("XbotGO Mini Player")
        self.setObjectName("miniPlayerDialog")
        self.setMinimumSize(560, 340)
        self.resize(720, 420)
        parent_palette = owner.window().palette()
        theme_colors = getattr(owner.window(), "colors", {})
        background = str(
            theme_colors.get("window")
            or parent_palette.color(QPalette.ColorRole.Window).name()
        )
        parent_palette.setColor(QPalette.ColorRole.Window, QColor(background))
        self.setPalette(parent_palette)
        self.setAutoFillBackground(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(
            owner.window().styleSheet()
            + f"\nQDialog#miniPlayerDialog {{ background-color: {background}; }}"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)
        self.video_widget = QVideoWidget(self)
        self.video_widget.setMinimumHeight(220)
        root.addWidget(self.video_widget, 1)

        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        self.previous_clip_button = QPushButton("Previous")
        self.previous_clip_button.setObjectName("secondaryButton")
        self.previous_clip_button.setToolTip("Play the previous planned highlight.")
        self.previous_clip_button.clicked.connect(owner.play_previous_clip)
        self.next_clip_button = QPushButton("Next")
        self.next_clip_button.setObjectName("secondaryButton")
        self.next_clip_button.setToolTip("Play the next planned highlight.")
        self.next_clip_button.clicked.connect(owner.play_next_clip)
        self.play_pause_button = QPushButton("Pause")
        self.play_pause_button.setObjectName("secondaryButton")
        self.play_pause_button.clicked.connect(owner.toggle_play_pause)
        self.accept_clip_button = QPushButton("Accept")
        self.accept_clip_button.setObjectName("primaryButton")
        self.accept_clip_button.setToolTip("Accept this clip and load the next unreviewed clip.")
        self.accept_clip_button.clicked.connect(owner.accept_current_clip)
        self.reject_clip_button = QPushButton("Reject")
        self.reject_clip_button.setObjectName("secondaryButton")
        self.reject_clip_button.setToolTip("Reject this clip and load the next unreviewed clip.")
        self.reject_clip_button.clicked.connect(owner.reject_current_clip)
        self._review_buttons = (
            self.previous_clip_button,
            self.play_pause_button,
            self.next_clip_button,
            self.accept_clip_button,
            self.reject_clip_button,
        )
        for button in self._review_buttons:
            button.setFixedSize(88, 36)
        action_row.addWidget(self.previous_clip_button)
        action_row.addWidget(self.play_pause_button)
        action_row.addWidget(self.next_clip_button)
        action_row.addWidget(self.accept_clip_button)
        action_row.addWidget(self.reject_clip_button)
        action_row.addStretch(1)
        root.addLayout(action_row)

        timeline_row = QHBoxLayout()
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 0)
        self.position_slider.setMinimumWidth(120)
        self.position_slider.sliderMoved.connect(owner._seek_main_position)
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setObjectName("muted")
        self.time_label.setFixedWidth(104)
        self.mute_button = QPushButton("Mute")
        self.mute_button.setObjectName("secondaryButton")
        self.mute_button.setCheckable(True)
        self.mute_button.setFixedSize(88, 36)
        self.mute_button.toggled.connect(owner._set_muted)
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setFixedWidth(100)
        self.volume_slider.valueChanged.connect(owner._set_volume)
        self.volume_slider.setValue(round(owner.audio_output.volume() * 100))
        self.mute_button.setChecked(owner.audio_output.isMuted())
        self._sync_mute_label()
        timeline_row.addWidget(self.position_slider, 1)
        timeline_row.addWidget(self.time_label)
        timeline_row.addWidget(self.mute_button)
        timeline_row.addWidget(self.volume_slider)
        root.addLayout(timeline_row)
        self._sync_review_buttons()

        self.position_slider.setRange(0, max(0, owner._end_ms))
        self.sync(owner.player.position(), owner.player.duration(), owner.is_playing())

    def _sync_mute_label(self) -> None:
        self.mute_button.setText("Unmute" if self.mute_button.isChecked() else "Mute")

    def _sync_review_buttons(self) -> None:
        self.accept_clip_button.setEnabled(self.owner._accept_clip_callback is not None)
        self.reject_clip_button.setEnabled(self.owner._reject_clip_callback is not None)

    def sync(self, position_ms: int, duration_ms: int, playing: bool) -> None:
        self.play_pause_button.setText("Pause" if playing else "Play")
        self._sync_mute_label()
        self.position_slider.setRange(0, max(0, int(duration_ms)))
        if not self.position_slider.isSliderDown():
            self.position_slider.setValue(max(0, min(int(duration_ms), int(position_ms))))
        self.time_label.setText(
            f"{VideoPreviewPanel._clock(int(position_ms))} / "
            f"{VideoPreviewPanel._clock(int(duration_ms))}"
        )


class VideoPreviewPanel(QWidget):
    """Play a selected source-video segment inside the Highlight Generation page."""

    playback_error = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._start_ms = 0
        self._end_ms = 0
        self._clip_start_ms = 0
        self._clip_end_ms = 0
        self._pending_play = False
        self._source_url: QUrl | None = None
        self._always_fullscreen = False
        self._mini_player_mode = False
        self._mini_initial_position_ms = 0
        self._mini_window_mode = "720x420"
        self._mini_clip_limit_enabled = False
        self._seeking = False
        self._fullscreen_dialog: QDialog | None = None
        self._fullscreen_video = None
        self._mini_dialog: MiniPlayerDialog | None = None
        self._previous_clip_callback = None
        self._next_clip_callback = None
        self._accept_clip_callback = None
        self._reject_clip_callback = None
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
            self.player.playbackStateChanged.connect(self._playback_state_changed)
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
        self.status_label = QLabel("Select a planned clip and choose Play Selected Clip.")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

    def play_clip(
        self,
        source_video: str | Path,
        start_seconds: float,
        end_seconds: float,
        *,
        mini_player: bool = False,
    ) -> None:
        if not MULTIMEDIA_AVAILABLE or self.player is None:
            self.status_label.setText("Qt Multimedia is unavailable on this installation.")
            return
        source = Path(source_video).expanduser().resolve()
        if not source.is_file():
            self.status_label.setText(f"Preview source not found: {source}")
            return
        start = max(0, int(float(start_seconds) * 1000))
        end = max(start + 1, int(float(end_seconds) * 1000))
        self._mini_player_mode = bool(mini_player)
        self._mini_clip_limit_enabled = bool(mini_player)
        self._mini_initial_position_ms = start
        self._clip_start_ms = start
        self._clip_end_ms = end
        self._start_ms = start
        self._end_ms = end
        requested_url = QUrl.fromLocalFile(str(source))
        same_source = self._source_url == requested_url and self.player.source() == requested_url
        if mini_player and self._fullscreen_dialog is not None:
            self._fullscreen_dialog.close()
        if not mini_player and self._mini_dialog is not None:
            self._mini_dialog.close()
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

    def is_playing(self) -> bool:
        return bool(
            self.player is not None
            and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )

    def toggle_play_pause(self) -> None:
        if self.player is None:
            return
        if self.is_playing():
            self.player.pause()
        else:
            if (
                self._mini_player_mode
                and self._mini_clip_limit_enabled
                and self.player.position() >= self._clip_end_ms
            ):
                self.player.setPosition(self._clip_start_ms)
            if self._always_fullscreen and (self._fullscreen_dialog is None):
                self.open_fullscreen()
            if self._mini_player_mode and self._mini_dialog is None:
                self.open_mini_player()
            self.player.play()
        self._sync_mini_player()

    def _playback_state_changed(self, _state) -> None:
        self.play_pause_button.setText("Pause" if self.is_playing() else "Play")
        self._sync_mini_player()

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
        if self._mini_player_mode:
            duration = max(0, self.player.duration())
            self._start_ms = 0
            self._end_ms = duration or self._end_ms
            self.position_slider.setRange(0, max(0, self._end_ms))
            self.player.setPosition(self._mini_initial_position_ms)
            self.open_mini_player()
        else:
            self.player.setPosition(self._start_ms)
        self._pending_play = False
        if self._always_fullscreen:
            self.open_fullscreen()
        self.player.play()
        self.play_pause_button.setText("Pause")
        self.status_label.setText(
            "Playing the source recording in the mini player."
            if self._mini_player_mode else "Playing selected clip preview."
        )
        self._sync_mini_player()

    def set_always_fullscreen(self, enabled: bool) -> None:
        self._always_fullscreen = bool(enabled)

    def set_mini_player(self, enabled: bool) -> None:
        self._mini_player_mode = bool(enabled)
        if not enabled:
            if self._mini_dialog is not None:
                self._mini_dialog.close()
            self._mini_clip_limit_enabled = False
            self._restore_clip_window()

    def set_clip_navigation_callbacks(self, previous_callback, next_callback) -> None:
        """Connect mini-player navigation to the owning planned-clips list."""
        self._previous_clip_callback = previous_callback
        self._next_clip_callback = next_callback
        if self._mini_dialog is not None:
            self._mini_dialog.previous_clip_button.setEnabled(previous_callback is not None)
            self._mini_dialog.next_clip_button.setEnabled(next_callback is not None)

    def play_previous_clip(self) -> None:
        if self._previous_clip_callback is not None:
            self._previous_clip_callback()

    def play_next_clip(self) -> None:
        if self._next_clip_callback is not None:
            self._next_clip_callback()

    def set_clip_review_callbacks(self, accept_callback, reject_callback) -> None:
        """Connect Accept and Reject actions in the pop-out to highlight review."""
        self._accept_clip_callback = accept_callback
        self._reject_clip_callback = reject_callback
        if self._mini_dialog is not None:
            self._mini_dialog._sync_review_buttons()

    def accept_current_clip(self) -> None:
        if self._accept_clip_callback is not None:
            self._accept_clip_callback()

    def reject_current_clip(self) -> None:
        if self._reject_clip_callback is not None:
            self._reject_clip_callback()

    def open_mini_player(self) -> None:
        if not MULTIMEDIA_AVAILABLE or self.player is None or self.video_widget is None:
            return
        if self._mini_dialog is None:
            dialog = MiniPlayerDialog(self)
            self._mini_dialog = dialog
            dialog.previous_clip_button.setEnabled(self._previous_clip_callback is not None)
            dialog.next_clip_button.setEnabled(self._next_clip_callback is not None)
            dialog.finished.connect(self._restore_mini_video)
        self.player.setVideoOutput(self._mini_dialog.video_widget)
        if not self._mini_dialog.isVisible():
            self._show_mini_player_window(self._mini_dialog)
        self._mini_dialog.raise_()
        self._mini_dialog.activateWindow()
        self._sync_mini_player()

    def _available_screens(self):
        return QGuiApplication.screens()

    def _show_mini_player_window(self, dialog: MiniPlayerDialog) -> None:
        config_manager = getattr(self.window(), "config_manager", None)
        preview = config_manager.section("preview") if config_manager is not None else {}
        mode = str(preview.get("mini_player_window_mode", self._mini_window_mode) or "720x420")
        mode = {
            "fullscreen": "display_1_fullscreen",
            "second_screen": "display_2_fullscreen",
        }.get(mode, mode)
        self._mini_window_mode = mode
        screens = self._available_screens()
        owner_screen = (
            self.window().screen()
            or (screens[0] if screens else None)
            or QGuiApplication.primaryScreen()
        )
        if mode.startswith("display_"):
            parts = mode.split("_")
            try:
                screen_index = int(parts[1]) - 1
                presentation = parts[2]
                target_screen = screens[screen_index]
            except (IndexError, ValueError):
                target_screen = None
                presentation = ""
            if target_screen is not None and presentation in {"maximized", "fullscreen"}:
                dialog.hide()
                dialog.create()
                handle = dialog.windowHandle()
                if handle is not None:
                    handle.setScreen(target_screen)
                if presentation == "maximized":
                    dialog.setGeometry(target_screen.availableGeometry())
                    dialog.showMaximized()
                    self.status_label.setText(
                        f"Mini player maximised on Display {screen_index + 1}; the taskbar remains visible."
                    )
                else:
                    dialog.setGeometry(target_screen.geometry())
                    dialog.showFullScreen()
                    self.status_label.setText(
                        f"Mini player full screen on Display {screen_index + 1}."
                    )
                return
            self.status_label.setText(
                f"{mode.replace('_', ' ').title()} is unavailable. Opening the mini player windowed instead."
            )
            mode = "720x420"
        sizes = {
            "720x420": (720, 420),
            "960x540": (960, 540),
            "1280x720": (1280, 720),
        }
        width, height = sizes.get(mode, sizes["720x420"])
        available = owner_screen.availableGeometry() if owner_screen is not None else None
        if available is not None:
            width = min(width, max(480, available.width() - 40))
            height = min(height, max(300, available.height() - 60))
            dialog.resize(width, height)
            center = available.center()
            dialog.move(center.x() - width // 2, center.y() - height // 2)
        else:
            dialog.resize(width, height)
        dialog.show()

    def _sync_mini_player(self) -> None:
        if self._mini_dialog is not None and self.player is not None:
            self._mini_dialog.sync(
                self.player.position(),
                self.player.duration(),
                self.is_playing(),
            )

    def _seek_main_position(self, position_ms: int) -> None:
        if self.player is not None:
            # Moving the full-recording timeline switches from bounded clip
            # preview to unrestricted source review for marker editing.
            self._mini_clip_limit_enabled = False
            self.player.setPosition(int(position_ms))

    def _set_muted(self, muted: bool) -> None:
        if self.audio_output is not None:
            self.audio_output.setMuted(bool(muted))
        if self._mini_dialog is not None:
            self._mini_dialog._sync_mute_label()

    def _set_volume(self, value: int) -> None:
        if self.audio_output is not None:
            self.audio_output.setVolume(max(0.0, min(1.0, float(value) / 100.0)))

    def _duration_changed(self, duration: int) -> None:
        if self.player is not None:
            if self._mini_player_mode:
                self._start_ms = 0
                self._end_ms = max(0, int(duration))
                self.position_slider.setRange(0, self._end_ms)
            elif self._end_ms <= self._start_ms:
                self._end_ms = self.player.duration()
                self.position_slider.setRange(0, max(0, self._end_ms - self._start_ms))
            self._sync_mini_player()

    def _position_changed(self, position: int) -> None:
        if self._mini_player_mode:
            if (
                self.player is not None
                and self._mini_clip_limit_enabled
                and self._clip_end_ms > self._clip_start_ms
                and position >= self._clip_end_ms
            ):
                # Stop the selected highlight at its planned end, while leaving
                # the mini-player slider on the full source-recording timeline.
                self.player.pause()
                position = self._clip_end_ms
                if self.player.position() > self._clip_end_ms:
                    self.player.setPosition(self._clip_end_ms)
                self.status_label.setText("Selected clip preview finished.")
            elif self.player is not None and self.player.duration() > 0 and position >= self.player.duration():
                self.player.pause()
                position = self.player.duration()
            if not self.position_slider.isSliderDown():
                self.position_slider.setValue(position)
            self.time_label.setText(
                f"{self._clock(position)} / {self._clock(self.player.duration() if self.player else 0)}"
            )
            self._sync_mini_player()
            return
        if self._end_ms and position >= self._end_ms:
            self.player.pause()
            self.player.setPosition(self._start_ms)
            self.play_pause_button.setText("Play")
            position = self._start_ms
        relative = max(0, min(self._end_ms - self._start_ms, position - self._start_ms))
        if not self.position_slider.isSliderDown():
            self.position_slider.setValue(relative)
        self.time_label.setText(f"{self._clock(relative)} / {self._clock(self._end_ms-self._start_ms)}")
        self._sync_mini_player()

    def _seek_relative(self, relative_ms: int) -> None:
        if self.player is not None:
            target = int(relative_ms) if self._mini_player_mode else self._start_ms + int(relative_ms)
            self.player.setPosition(target)

    def _player_error(self, _error, message: str) -> None:
        detail = str(message or "Video preview failed.")
        self.status_label.setText(detail)
        self.playback_error.emit(detail)
        self.play_pause_button.setText("Play")

    def open_fullscreen(self) -> None:
        if not MULTIMEDIA_AVAILABLE or self.player is None or self.video_widget is None:
            return
        if self._mini_dialog is not None:
            self._mini_dialog.close()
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

    def _restore_mini_video(self, _result: int = 0) -> None:
        if self.player is not None and self.video_widget is not None:
            self.player.pause()
            self.player.setVideoOutput(self.video_widget)
        self._mini_dialog = None
        if not self._mini_player_mode:
            self._restore_clip_window()

    def _restore_clip_window(self) -> None:
        """Return the embedded preview to the currently selected clip timeline."""
        self._start_ms = self._clip_start_ms
        self._end_ms = self._clip_end_ms
        self._mini_clip_limit_enabled = False
        self.position_slider.setRange(0, max(0, self._end_ms - self._start_ms))
        if self.player is not None:
            position = self.player.position()
            if position < self._start_ms or position >= self._end_ms:
                position = self._start_ms
                self.player.setPosition(position)
            relative = max(0, position - self._start_ms)
            self.position_slider.setValue(relative)
            self.time_label.setText(
                f"{self._clock(relative)} / {self._clock(self._end_ms - self._start_ms)}"
            )

    def stop(self) -> None:
        if self._mini_dialog is not None:
            self._mini_dialog.close()
        if self._fullscreen_dialog is not None:
            self._fullscreen_dialog.close()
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
