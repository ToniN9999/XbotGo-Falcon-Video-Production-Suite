"""Autosaved settings for individual and combined Highlight Generation."""
from __future__ import annotations

from pathlib import Path
import logging

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QTabWidget,
)


class ProductionSettingsWidget(QWidget):
    """Keep production options out of the Highlight Generation workspace."""

    settings_saved = Signal()

    def __init__(self, config_manager, logger: logging.Logger | None = None, parent=None) -> None:
        super().__init__(parent)
        self.config_manager = config_manager
        self.logger = logger or logging.getLogger("xbotgo.settings.production")
        self._loading = True
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._save)
        self._build_ui()
        self._load()
        self._loading = False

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

    @staticmethod
    def _number(value: float, maximum: float, decimals: int = 1, step: float = 1.0):
        control = QDoubleSpinBox()
        control.setRange(0, maximum)
        control.setDecimals(decimals)
        control.setSingleStep(step)
        control.setFixedWidth(145)
        control.setValue(value)
        return control

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        self.tabs = QTabWidget()
        self.general_page = QWidget()
        self.workflow_page = QWidget()
        self.highlights_page = QWidget()
        self.full_match_page = QWidget()
        self.general_layout = QVBoxLayout(self.general_page)
        self.workflow_layout = QVBoxLayout(self.workflow_page)
        self.highlights_layout = QVBoxLayout(self.highlights_page)
        self.full_match_layout = QVBoxLayout(self.full_match_page)
        self.general_layout.setContentsMargins(0, 10, 0, 0)
        self.workflow_layout.setContentsMargins(0, 10, 0, 0)
        self.highlights_layout.setContentsMargins(0, 10, 0, 0)
        self.full_match_layout.setContentsMargins(0, 10, 0, 0)
        self.general_layout.setSpacing(12)
        self.workflow_layout.setSpacing(12)
        self.highlights_layout.setSpacing(12)
        self.full_match_layout.setSpacing(12)
        self.tabs.addTab(self.general_page, "General")
        self.tabs.addTab(self.workflow_page, "Match Workflow")
        self.tabs.addTab(self.highlights_page, "Highlights")
        self.tabs.addTab(self.full_match_page, "Full Match")
        root.addWidget(self.tabs)

        clip_card, clip_layout = self._card(
            "Individual Clips",
            "These options control the clips created from Falcon markers. Changes are saved automatically.",
        )
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        grid.setColumnMinimumWidth(1, 145)
        self.before_spin = self._number(10, 600, 1)
        self.after_spin = self._number(3, 600, 1)
        self.merge_spin = self._number(8, 600, 1)
        self.track_spin = self._number(0.15, 10, 2, 0.01)
        for row, (label, control) in enumerate((
            ("Seconds before marker", self.before_spin),
            ("Seconds after marker", self.after_spin),
            ("Merge gap (seconds)", self.merge_spin),
            ("Track tolerance (seconds)", self.track_spin),
        )):
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(control, row, 1, Qt.AlignmentFlag.AlignRight)
        clip_layout.addLayout(grid)
        output_row = QHBoxLayout()
        self.highlight_output_label = QLabel("Output folder")
        self.highlight_output_label.setObjectName("outputFolderLabel")
        self.highlight_output_label.setFixedWidth(125)
        output_row.addWidget(self.highlight_output_label)
        self.highlight_output = QLineEdit()
        self.highlight_output.setPlaceholderText("Highlights Clips")
        output_row.addWidget(self.highlight_output, 1)
        self.highlight_browse = QPushButton("Browse")
        self.highlight_browse.setObjectName("secondaryButton")
        self.highlight_browse.setFixedWidth(92)
        self.highlight_browse.clicked.connect(self._browse_highlight_output)
        output_row.addWidget(self.highlight_browse)
        clip_layout.addLayout(output_row)
        clip_checks = QHBoxLayout()
        self.include_start = QCheckBox("Include start markers")
        self.require_track = QCheckBox("Require track validation")
        self.overwrite_clips = QCheckBox("Overwrite existing highlight clips")
        for check in (self.include_start, self.require_track, self.overwrite_clips):
            clip_checks.addWidget(check)
        clip_layout.addLayout(clip_checks)
        self.highlights_layout.addWidget(clip_card)

        player_card, player_layout = self._card(
            "Mini Player Window",
            "Choose a numbered connected display and use Maximised to keep the taskbar visible or Full screen to cover it. Windowed sizes are also available.",
        )
        player_row = QHBoxLayout()
        player_label = QLabel("Pop-out window mode")
        player_label.setMinimumWidth(180)
        self.mini_player_window_mode = QComboBox()
        for label, value in (
            ("Windowed — 720 × 420", "720x420"),
            ("Windowed — 960 × 540", "960x540"),
            ("Windowed — 1280 × 720", "1280x720"),
        ):
            self.mini_player_window_mode.addItem(label, value)
        player_row.addWidget(player_label)
        player_row.addWidget(self.mini_player_window_mode, 1)
        player_layout.addLayout(player_row)
        self.mini_player_display_hint = QLabel()
        self.mini_player_display_hint.setObjectName("muted")
        self.mini_player_display_hint.setWordWrap(True)
        player_layout.addWidget(self.mini_player_display_hint)
        self.highlights_layout.addWidget(player_card)
        self._refresh_mini_player_display_options()
        application = QGuiApplication.instance()
        if application is not None:
            application.screenAdded.connect(self._refresh_mini_player_display_options)
            application.screenRemoved.connect(self._refresh_mini_player_display_options)

        team_card, team_layout = self._card(
            "Club Details",
            "Set your team's name once. Match Workflow uses it to generate the Home/Away match name.",
        )
        team_row = QHBoxLayout()
        team_label = QLabel("Your Team Name")
        team_label.setFixedWidth(125)
        self.team_name_edit = QLineEdit()
        self.team_name_edit.setPlaceholderText("e.g. Waterbeach Magpies")
        team_row.addWidget(team_label)
        team_row.addWidget(self.team_name_edit, 1)
        team_layout.addLayout(team_row)
        base_folder_row = QHBoxLayout()
        base_folder_label = QLabel("Default Match Folder")
        base_folder_label.setFixedWidth(125)
        self.match_base_folder_edit = QLineEdit()
        self.match_base_folder_edit.setPlaceholderText("Choose the parent folder for all match folders")
        base_folder_browse = QPushButton("Browse")
        base_folder_browse.setObjectName("secondaryButton")
        base_folder_browse.setFixedWidth(92)
        base_folder_browse.clicked.connect(self._browse_match_base_folder)
        base_folder_row.addWidget(base_folder_label)
        base_folder_row.addWidget(self.match_base_folder_edit, 1)
        base_folder_row.addWidget(base_folder_browse)
        team_layout.addLayout(base_folder_row)
        self.general_layout.addWidget(team_card)

        profiles_card, profiles_layout = self._card(
            "Intro & Outro",
            "Configure the graphics used by the selected Home or Away match profile.",
        )
        self.profile_edits: dict[str, dict[str, QLineEdit]] = {"home": {}, "away": {}}
        self.full_match_profile_edits: dict[str, dict[str, QLineEdit]] = {"home": {}, "away": {}}
        for venue in ("home", "away"):
            venue_frame = QFrame()
            venue_frame.setObjectName("surfaceAlt")
            venue_layout = QVBoxLayout(venue_frame)
            venue_layout.setContentsMargins(12, 10, 12, 10)
            venue_layout.setSpacing(7)
            venue_title = QLabel(f"{venue.title()} match")
            venue_title.setObjectName("cardTitle")
            venue_layout.addWidget(venue_title)
            profile_grid = QGridLayout()
            profile_grid.setHorizontalSpacing(12)
            profile_grid.setVerticalSpacing(8)
            for row_index, (key, label) in enumerate((
                ("intro_1", "Highlight Intro"),
                ("full_match_intro", "Full Match Intro"),
                ("intro_2", "Squad Intro"),
                ("outro", "Outro"),
            )):
                profile_label = QLabel(label)
                profile_label.setFixedWidth(125)
                edit = QLineEdit()
                edit.setPlaceholderText(f"Select the {venue} {label.lower()} video")
                browse = QPushButton("Browse")
                browse.setObjectName("secondaryButton")
                browse.setFixedWidth(92)
                browse.clicked.connect(
                    lambda _checked=False, target=edit, caption=f"Choose {venue.title()} {label}": self._browse_video(target, caption)
                )
                profile_grid.addWidget(profile_label, row_index, 0)
                profile_grid.addWidget(edit, row_index, 1)
                profile_grid.addWidget(browse, row_index, 2)
                if key == "full_match_intro":
                    self.full_match_profile_edits[venue]["intro_1"] = edit
                else:
                    self.profile_edits[venue][key] = edit
            venue_layout.addLayout(profile_grid)
            profiles_layout.addWidget(venue_frame)
        self.general_layout.addWidget(profiles_card)

        export_card, export_layout = self._card(
            "Combined Export",
            "These settings are applied when Create Combined Highlights is clicked. Changes are saved automatically.",
        )
        export_grid = QGridLayout()
        export_grid.setHorizontalSpacing(14)
        export_grid.setVerticalSpacing(8)
        export_grid.setColumnStretch(0, 1)
        export_grid.setColumnMinimumWidth(1, 145)
        self.transition = QComboBox()
        self.transition.addItems([
            "Cross dissolve", "Fade through black", "Slide left",
            "Slide right", "Zoom in", "Wipe", "None",
        ])
        self.transition_seconds = self._number(0.5, 3, 2, 0.05)
        self.music_volume = self._number(0.35, 1, 2, 0.05)
        self.music_fade = self._number(5, 600, 1)
        self.thumbnail_time = self._number(1.1, 3600, 2, 0.1)
        self.video_bitrate = self._number(27500, 100000, 0, 500)
        self.transition.setFixedWidth(145)
        for row, (label, control) in enumerate((
            ("Transition type", self.transition),
            ("Transition duration (seconds)", self.transition_seconds),
            ("Music volume (0–1)", self.music_volume),
            ("Music fade-out before restart (seconds)", self.music_fade),
            ("JPG thumbnail capture time (seconds)", self.thumbnail_time),
            ("Target H.264 video bitrate (kbps)", self.video_bitrate),
        )):
            export_grid.addWidget(QLabel(label), row, 0)
            export_grid.addWidget(control, row, 1, Qt.AlignmentFlag.AlignRight)
        export_layout.addLayout(export_grid)
        music_row = QHBoxLayout()
        self.music_file = QLineEdit()
        self.music_file.setPlaceholderText("Optional background music MP3")
        music_browse = QPushButton("Browse")
        music_browse.setObjectName("secondaryButton")
        music_browse.setFixedWidth(92)
        music_label = QLabel("Background music")
        music_label.setFixedWidth(125)
        music_browse.clicked.connect(self._browse_music)
        music_row.addWidget(music_label)
        music_row.addWidget(self.music_file, 1)
        music_row.addWidget(music_browse)
        export_layout.addLayout(music_row)
        export_checks = QHBoxLayout()
        self.music_enabled = QCheckBox("Enable background music")
        self.original_audio = QCheckBox("Include original clip audio")
        self.delete_clips = QCheckBox("Delete individual clips after successful export")
        self.gpu_encoding = QCheckBox("Use NVIDIA NVENC when compatible")
        for check in (self.music_enabled, self.original_audio, self.delete_clips, self.gpu_encoding):
            export_checks.addWidget(check)
        export_layout.addLayout(export_checks)
        self.highlights_layout.addWidget(export_card)

        full_export_card, full_export_layout = self._card(
            "Full Match export",
            "Choose the output profile, audio source and thumbnail frame. The original Falcon recording is not re-encoded in Original Quality mode.",
        )
        full_export_grid = QGridLayout()
        full_export_grid.setHorizontalSpacing(14)
        full_export_grid.setVerticalSpacing(8)
        full_export_grid.setColumnStretch(0, 1)
        full_export_grid.setColumnMinimumWidth(1, 165)

        self.full_match_export_mode = QComboBox()
        self.full_match_export_mode.addItem("YouTube Optimised", "youtube_optimised")
        self.full_match_export_mode.addItem("Original Quality", "original")
        self.full_match_audio_mode = QComboBox()
        self.full_match_audio_mode.addItem("No audio", "none")
        self.full_match_audio_mode.addItem("Original recording audio", "original")
        self.full_match_audio_mode.addItem("Background music", "background")
        self.full_match_bitrate = self._number(27700, 50000, 0, 500)
        self.full_match_bitrate.setMinimum(8000)
        self.full_match_preset = QComboBox()
        self.full_match_preset.addItems([
            "ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"
        ])
        self.full_match_crf = self._number(18, 51, 0, 1)
        self.full_match_thumbnail_time = self._number(1.1, 3600, 2, 0.1)
        self.full_match_music_volume = self._number(0.35, 1, 2, 0.05)
        self.full_match_export_mode.setFixedWidth(165)
        self.full_match_audio_mode.setFixedWidth(165)
        self.full_match_preset.setFixedWidth(165)

        for row_index, (label, control) in enumerate((
            ("Export quality", self.full_match_export_mode),
            ("Audio source", self.full_match_audio_mode),
            ("YouTube bitrate (kbps)", self.full_match_bitrate),
            ("Graphics encoding preset", self.full_match_preset),
            ("Graphics quality (CRF)", self.full_match_crf),
            ("JPG thumbnail time (seconds)", self.full_match_thumbnail_time),
            ("Background music volume (0–1)", self.full_match_music_volume),
        )):
            full_export_grid.addWidget(QLabel(label), row_index, 0)
            full_export_grid.addWidget(control, row_index, 1, Qt.AlignmentFlag.AlignRight)
        full_export_layout.addLayout(full_export_grid)

        full_music_row = QHBoxLayout()
        full_music_label = QLabel("Background music")
        full_music_label.setFixedWidth(125)
        self.full_match_music_file = QLineEdit()
        self.full_match_music_file.setPlaceholderText("Select MP3/M4A/WAV when Background music is selected")
        self.full_match_music_browse = QPushButton("Browse")
        self.full_match_music_browse.setObjectName("secondaryButton")
        self.full_match_music_browse.setFixedWidth(92)
        self.full_match_music_browse.clicked.connect(self._browse_full_match_music)
        full_music_row.addWidget(full_music_label)
        full_music_row.addWidget(self.full_match_music_file, 1)
        full_music_row.addWidget(self.full_match_music_browse)
        full_export_layout.addLayout(full_music_row)
        full_match_hint = QLabel(
            "YouTube Optimised targets the configured H.264 bitrate and checks available hardware encoding. "
            "Original Quality preserves the Falcon video stream and only prepares the short graphics."
        )
        full_match_hint.setObjectName("muted")
        full_match_hint.setWordWrap(True)
        full_export_layout.addWidget(full_match_hint)
        self.full_match_layout.addWidget(full_export_card)
        self.full_match_layout.addStretch(1)

        status_row = QHBoxLayout()
        hint = QLabel("Settings are automatically saved when changed.")
        hint.setObjectName("muted")
        self.status_label = QLabel("Settings loaded")
        self.status_label.setObjectName("muted")
        status_row.addWidget(hint, 1)
        status_row.addWidget(self.status_label)
        root.addLayout(status_row)
        self.general_layout.addStretch(1)
        self.highlights_layout.addStretch(1)

        self._autosave_controls = [
            self.before_spin, self.after_spin, self.merge_spin, self.track_spin,
            self.highlight_output, self.include_start, self.require_track, self.overwrite_clips,
            self.transition, self.transition_seconds, self.music_volume, self.music_fade,
            self.thumbnail_time, self.video_bitrate, self.music_file, self.music_enabled,
            self.mini_player_window_mode, self.original_audio, self.delete_clips, self.gpu_encoding,
            *self.profile_edits["home"].values(), *self.profile_edits["away"].values(),
            *self.full_match_profile_edits["home"].values(),
            *self.full_match_profile_edits["away"].values(),
            self.match_base_folder_edit,
            self.full_match_export_mode, self.full_match_audio_mode,
            self.full_match_bitrate, self.full_match_preset, self.full_match_crf,
            self.full_match_thumbnail_time, self.full_match_music_volume,
            self.full_match_music_file, self.team_name_edit,
        ]
        self.full_match_export_mode.currentIndexChanged.connect(self._sync_full_match_option_states)
        self.full_match_audio_mode.currentIndexChanged.connect(self._sync_full_match_option_states)
        self._sync_full_match_option_states()
        for control in self._autosave_controls:
            signal = (
                control.textEdited if isinstance(control, QLineEdit)
                else control.toggled if isinstance(control, QCheckBox)
                else control.currentTextChanged if isinstance(control, QComboBox)
                else control.valueChanged
            )
            signal.connect(self._changed)

    def add_general_widget(self, widget: QWidget) -> None:
        """Insert an application-level preference card at the top of General."""
        self.general_layout.insertWidget(0, widget)

    def add_workflow_widget(self, widget: QWidget) -> None:
        """Insert guided workflow preferences in their dedicated tab."""
        self.workflow_layout.addWidget(widget)
        self.workflow_layout.addStretch(1)

    def _load(self) -> None:
        highlights = self.config_manager.section("highlights")
        combined = self.config_manager.section("combined_highlights")
        preview = self.config_manager.section("preview")
        full_match = self.config_manager.section("full_match")
        self.team_name_edit.setText(str(self.config_manager.get("team_name", "") or ""))
        self.match_base_folder_edit.setText(str(self.config_manager.get("match_base_folder", "") or ""))
        self.before_spin.setValue(float(highlights.get("before_seconds", 10)))
        self.after_spin.setValue(float(highlights.get("after_seconds", 3)))
        self.merge_spin.setValue(float(highlights.get("highlight_merge_gap_seconds", 8)))
        self.track_spin.setValue(float(highlights.get("track_max_match_delta_seconds", 0.15)))
        self.highlight_output.setText(str(highlights.get("output_folder", "Highlights Clips")))
        self.include_start.setChecked(bool(highlights.get("include_start_marker", False)))
        self.require_track.setChecked(bool(highlights.get("require_track_file", True)))
        self.overwrite_clips.setChecked(bool(highlights.get("overwrite", False)))
        saved_window_mode = str(preview.get("mini_player_window_mode", "720x420") or "720x420")
        saved_window_mode = {
            "fullscreen": "display_1_fullscreen",
            "second_screen": "display_2_fullscreen",
        }.get(saved_window_mode, saved_window_mode)
        self._refresh_mini_player_display_options()
        window_mode_index = self.mini_player_window_mode.findData(saved_window_mode)
        self.mini_player_window_mode.setCurrentIndex(
            window_mode_index if window_mode_index >= 0 else 0
        )

        profiles = combined.get("profiles", {})
        profiles = profiles if isinstance(profiles, dict) else {}
        full_profiles = full_match.get("profiles", {})
        full_profiles = full_profiles if isinstance(full_profiles, dict) else {}
        for venue in ("home", "away"):
            combined_profile = profiles.get(venue, {})
            combined_profile = combined_profile if isinstance(combined_profile, dict) else {}
            full_profile = full_profiles.get(venue, {})
            full_profile = full_profile if isinstance(full_profile, dict) else {}
            self.profile_edits[venue]["intro_1"].setText(str(combined_profile.get("intro_1", "") or ""))
            self.profile_edits[venue]["intro_2"].setText(str(combined_profile.get("intro_2", "") or ""))
            self.profile_edits[venue]["outro"].setText(str(combined_profile.get("outro", "") or ""))
            self.full_match_profile_edits[venue]["intro_1"].setText(
                str(full_profile.get("intro_1", "") or "")
            )

        self.transition.setCurrentText(str(combined.get("transition", "Cross dissolve")))
        self.transition_seconds.setValue(float(combined.get("transition_seconds", 0.5)))
        self.music_volume.setValue(float(combined.get("music_volume", 0.35)))
        self.music_fade.setValue(float(combined.get("music_fade_out", 5)))
        self.thumbnail_time.setValue(float(combined.get("thumbnail_time_seconds", 1.1)))
        self.video_bitrate.setValue(float(combined.get("video_bitrate_kbps", 27500)))
        self.music_file.setText(str(combined.get("music_file", "")))
        self.music_enabled.setChecked(bool(combined.get("music_enabled", False)))
        self.original_audio.setChecked(bool(combined.get("original_audio_enabled", True)))
        self.delete_clips.setChecked(bool(combined.get("delete_clips_after_export", False)))
        self.gpu_encoding.setChecked(bool(combined.get("use_gpu_encoding", False)))

        self.full_match_export_mode.setCurrentIndex(
            max(0, self.full_match_export_mode.findData(str(full_match.get("export_mode", "youtube_optimised"))))
        )
        self.full_match_audio_mode.setCurrentIndex(
            max(0, self.full_match_audio_mode.findData(str(full_match.get("audio_mode", "none"))))
        )
        self.full_match_bitrate.setValue(float(full_match.get("youtube_bitrate_kbps", 27700)))
        self.full_match_preset.setCurrentText(str(full_match.get("preset", "veryfast")))
        self.full_match_crf.setValue(float(full_match.get("crf", 18)))
        self.full_match_thumbnail_time.setValue(float(full_match.get("thumbnail_time_seconds", 1.1)))
        self.full_match_music_volume.setValue(float(full_match.get("music_volume", 0.35)))
        self.full_match_music_file.setText(str(full_match.get("music_file", "") or ""))
        self._sync_full_match_option_states()

    def _refresh_mini_player_display_options(self, *_args) -> None:
        current_mode = str(self.mini_player_window_mode.currentData() or "720x420")
        current_mode = {
            "fullscreen": "display_1_fullscreen",
            "second_screen": "display_2_fullscreen",
        }.get(current_mode, current_mode)
        screens = QGuiApplication.screens()
        combo = self.mini_player_window_mode
        combo.blockSignals(True)
        combo.clear()
        for label, value in (
            ("Windowed — 720 × 420", "720x420"),
            ("Windowed — 960 × 540", "960x540"),
            ("Windowed — 1280 × 720", "1280x720"),
        ):
            combo.addItem(label, value)
        for index, screen in enumerate(screens, start=1):
            screen_name = str(screen.name() or "").strip()
            suffix = f" ({screen_name})" if screen_name else ""
            combo.addItem(
                f"Display {index}{suffix} — Maximised (taskbar visible)",
                f"display_{index}_maximized",
            )
            combo.addItem(
                f"Display {index}{suffix} — Full screen (taskbar hidden)",
                f"display_{index}_fullscreen",
            )
        selected_index = combo.findData(current_mode)
        combo.setCurrentIndex(selected_index if selected_index >= 0 else 0)
        combo.blockSignals(False)
        details = "; ".join(
            f"Display {index}: {screen.geometry().width()} × {screen.geometry().height()} pixels"
            for index, screen in enumerate(screens, start=1)
        ) or "No display information is available."
        self.mini_player_display_hint.setText(
            f"Detected {len(screens)} display(s). {details}. "
            "Maximised uses the available work area and leaves the taskbar visible; "
            "Full screen covers the taskbar."
        )

    def _changed(self, *_args) -> None:
        if not self._loading:
            self.status_label.setText("Saving settings…")
            self._timer.start()

    def _save(self) -> None:
        highlights = {
            "before_seconds": self.before_spin.value(),
            "after_seconds": self.after_spin.value(),
            "highlight_merge_gap_seconds": self.merge_spin.value(),
            "track_max_match_delta_seconds": self.track_spin.value(),
            "output_folder": self.highlight_output.text().strip() or "Highlights Clips",
            "marker_types": ["click"],
            "include_start_marker": self.include_start.isChecked(),
            "require_track_file": self.require_track.isChecked(),
            "overwrite": self.overwrite_clips.isChecked(),
        }
        transition_seconds = self.transition_seconds.value()
        bitrate = int(self.video_bitrate.value())
        if not 0 <= transition_seconds <= 3 or not 5000 <= bitrate <= 100000:
            self.status_label.setText("Invalid setting")
            return
        combined_profiles = {
            venue: {
                key: self.profile_edits[venue][key].text().strip()
                for key in ("intro_1", "intro_2", "outro")
            }
            for venue in ("home", "away")
        }
        full_match_profiles = {
            venue: {
                "intro_1": self.full_match_profile_edits[venue]["intro_1"].text().strip()
            }
            for venue in ("home", "away")
        }
        full_match = {
            "profiles": full_match_profiles,
            "audio_mode": str(self.full_match_audio_mode.currentData() or "none"),
            "music_file": self.full_match_music_file.text().strip(),
            "music_volume": self.full_match_music_volume.value(),
            "export_mode": str(self.full_match_export_mode.currentData() or "youtube_optimised"),
            "youtube_bitrate_kbps": int(self.full_match_bitrate.value()),
            "preset": self.full_match_preset.currentText(),
            "crf": int(self.full_match_crf.value()),
            "thumbnail_time_seconds": self.full_match_thumbnail_time.value(),
        }

        combined = {
            "profiles": combined_profiles,
            "transition": self.transition.currentText(),
            "transition_seconds": transition_seconds,
            "music_volume": self.music_volume.value(),
            "music_fade_out": self.music_fade.value(),
            "thumbnail_time_seconds": self.thumbnail_time.value(),
            "video_bitrate_kbps": bitrate,
            "music_file": self.music_file.text().strip(),
            "music_enabled": self.music_enabled.isChecked(),
            "original_audio_enabled": self.original_audio.isChecked(),
            "delete_clips_after_export": self.delete_clips.isChecked(),
            "use_gpu_encoding": self.gpu_encoding.isChecked(),
        }
        try:
            self.config_manager.set_value("team_name", self.team_name_edit.text().strip(), save=False)
            self.config_manager.set_value("match_base_folder", self.match_base_folder_edit.text().strip(), save=False)
            self.config_manager.update_section("highlights", highlights, save=False)
            self.config_manager.update_section("combined_highlights", combined, save=False)
            preview = dict(self.config_manager.section("preview"))
            preview["mini_player_window_mode"] = str(
                self.mini_player_window_mode.currentData() or "720x420"
            )
            self.config_manager.update_section("preview", preview, save=False)
            self.config_manager.update_section("full_match", full_match, save=False)
            self.config_manager.save()
        except OSError as exc:
            self.status_label.setText("Settings not saved")
            self.status_label.setToolTip(str(exc))
            self.logger.exception("Could not save production settings.")
            return
        self.status_label.setText("Settings saved")
        self.status_label.setToolTip(str(self.config_manager.path))
        self.settings_saved.emit()

    def flush_pending_save(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self._save()

    def hideEvent(self, event) -> None:
        self.flush_pending_save()
        super().hideEvent(event)

    def _browse_match_base_folder(self) -> None:
        current = self.match_base_folder_edit.text().strip()
        start = current if current and Path(current).is_dir() else str(Path.home())
        selected = QFileDialog.getExistingDirectory(self, "Choose Default Match Folder", start)
        if selected:
            self.match_base_folder_edit.setText(selected)
            self._changed()
            self.match_base_folder_edit.editingFinished.emit()

    def _browse_video(self, target: QLineEdit, caption: str) -> None:
        current = target.text().strip()
        start = str(Path(current).parent) if current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self, caption, start, "Video files (*.mp4 *.mov *.m4v);;All files (*.*)"
        )
        if path:
            target.setText(path)
            self._changed()

    def _sync_full_match_option_states(self, *_args) -> None:
        youtube_optimised = self.full_match_export_mode.currentData() == "youtube_optimised"
        background_audio = self.full_match_audio_mode.currentData() == "background"
        self.full_match_bitrate.setEnabled(youtube_optimised)
        self.full_match_preset.setEnabled(not youtube_optimised)
        self.full_match_crf.setEnabled(not youtube_optimised)
        self.full_match_music_file.setEnabled(background_audio)
        self.full_match_music_volume.setEnabled(background_audio)
        self.full_match_music_browse.setEnabled(background_audio)

    def _browse_full_match_music(self) -> None:
        current = self.full_match_music_file.text().strip()
        start = str(Path(current).parent) if current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose Full Match background music", start,
            "Audio files (*.mp3 *.m4a *.wav);;All files (*.*)"
        )
        if path:
            self.full_match_music_file.setText(path)
            self._changed()

    def _browse_music(self) -> None:
        current = self.music_file.text().strip()
        start = str(Path(current).parent) if current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose background music", start, "Audio files (*.mp3 *.m4a *.wav);;All files (*.*)"
        )
        if path:
            self.music_file.setText(path)
            self._changed()

    def _browse_highlight_output(self) -> None:
        current = self.highlight_output.text().strip()
        start = current if Path(current).is_dir() else str(Path.home())
        path = QFileDialog.getExistingDirectory(self, "Choose highlight output folder", start)
        if path:
            self.highlight_output.setText(path)
            self._changed()
