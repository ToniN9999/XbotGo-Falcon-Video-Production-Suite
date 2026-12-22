"""Native Qt shell for the XbotGO V5 match-production application.

Production capabilities are connected to independent services and migrated
in tested milestones. The shell never starts or imports the legacy Tkinter UI.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPalette, QPixmap, QPainter, QTextCursor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import QByteArray
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QListView, QMainWindow, QPushButton,
    QPlainTextEdit, QScrollArea, QStackedWidget, QVBoxLayout, QWidget, QLineEdit,
    QFileDialog,
)

from lucide_icons import LUCIDE_ICONS, icon_svg
from xbotgo import APP_NAME, __version__
from xbotgo.infrastructure.config_manager import ConfigManager
from xbotgo.infrastructure.logging_manager import LoggingManager
from xbotgo.ui.dialogs import show_themed_message
from xbotgo.ui.pages.camera_download import CameraDownloadPage
from xbotgo.ui.pages.highlight_generation import HighlightGenerationPage
from xbotgo.ui.pages.full_match_generation import FullMatchGenerationPage
from xbotgo.ui.pages.thumbnail_frame_picker import ThumbnailFramePickerPage
from xbotgo.ui.pages.production_settings import ProductionSettingsWidget
from match_workflow import MatchWorkflowSettingsCard, normalise_workflow_preferences

PAGES = [
    ("Match Workflow", "Production dashboard", "workflow"),
    ("Camera Download", "Import match footage", "download"),
    ("Highlight Generation", "Create and combine match highlights", "scissors"),
    ("Full Match Generation", "Render complete footage", "file-video"),
    ("Thumbnail Frame Picker", "Choose thumbnail frames", "scan-search"),
    ("Settings", "Application preferences", "settings"),
    ("Logs", "Diagnostics and activity", "scroll-text"),
    ("About", "Product information and support", "info"),
]

LIGHT = {
    "window": "#eef2f7", "surface": "#ffffff", "surface_alt": "#f4f7fb",
    "text": "#172033", "muted": "#475569", "border": "#dce3ec",
    "sidebar": "#101b35", "sidebar_text": "#dbe5f5", "accent": "#477da9",
    "accent_soft": "#e7f0f8", "success": "#25835b",
}
DARK = {
    "window": "#111827", "surface": "#1b2638", "surface_alt": "#202e43",
    "text": "#edf2f8", "muted": "#a5b4c8", "border": "#34445b",
    "sidebar": "#0b1428", "sidebar_text": "#dbe5f5", "accent": "#78a9d4",
    "accent_soft": "#263d56", "success": "#5fc69a",
}

MILESTONES = {
    "Camera Download": ("V4.3.6", "Native camera discovery, recording list, download, resume and sidecar transfer."),
    "Highlight Generation": ("V4.5.8", "Individual clips, embedded preview and Combined Highlights with Home/Away intro/outro profiles."),
    "Full Match Generation": ("V4.6.2", "Native Full Match export with separate Home/Away intros and shared match destinations."),
    "Thumbnail Frame Picker": ("V4.7.0", "Background frame probing, preview and JPG output."),
}


def _svg_pixmap(svg_text: str, size: int | QSize = 24) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg_text.encode("utf-8")))
    dimensions = QSize(size, size) if isinstance(size, int) else size
    pixmap = QPixmap(dimensions)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def _asset_pixmap(path: Path, size: int | QSize) -> QPixmap:
    """Load the original branding artwork without altering its colours."""
    target = QSize(size, size) if isinstance(size, int) else size
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return QPixmap(target)
    return pixmap.scaled(
        target,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )

class Card(QFrame):
    def __init__(self, title: str, description: str, symbol: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(9)
        head = QHBoxLayout()
        glyph = QLabel()
        glyph.setObjectName("cardGlyph")
        glyph.setFixedSize(42, 42)
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_name = "sun-moon" if symbol == "theme" else symbol
        glyph.setProperty("lucideIconName", icon_name)
        if icon_name in LUCIDE_ICONS:
            glyph.setPixmap(_svg_pixmap(icon_svg(icon_name, color="#477da9"), 28))
        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        head.addWidget(glyph)
        head.addWidget(heading, 1)
        layout.addLayout(head)
        detail = QLabel(description)
        detail.setObjectName("muted")
        detail.setWordWrap(True)
        layout.addWidget(detail)


class SuiteWindow(QMainWindow):
    def __init__(
        self,
        config: ConfigManager,
        logging_manager: LoggingManager,
        app_directory: str | Path,
        camera_service=None,
        marker_service=None,
        clip_service=None,
        combined_highlights_service=None,
        full_match_service=None,
        thumbnail_service=None,
        task_manager=None,
    ) -> None:
        super().__init__()
        self.config_manager = config
        self.logging_manager = logging_manager
        self.camera_service = camera_service
        self.marker_service = marker_service
        self.clip_service = clip_service
        self.combined_highlights_service = combined_highlights_service
        self.full_match_service = full_match_service
        self.thumbnail_service = thumbnail_service
        self.task_manager = task_manager
        self.highlight_page = None
        self.full_match_page = None
        self.thumbnail_page = None
        self.camera_page = None
        self.production_settings = None
        self.app_directory = Path(app_directory).resolve()
        self.branding_directory = self.app_directory / "assets" / "branding"
        self.theme_name = config.get("ui_theme", "Light")
        self.colors = DARK if self.theme_name == "Dark" else LIGHT
        self.page_widgets: dict[str, QWidget] = {}
        self.page_surfaces: dict[str, tuple[QWidget, QWidget, QWidget]] = {}
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(self.branding_directory / "XbotGO_App_Icon.ico")))
        self.setMinimumSize(1050, 700)
        self.resize(1440, 900)
        self._build_shell()
        self._build_pages()
        self._normalise_button_labels()
        self._normalise_heading_labels()
        self.log_refresh_timer = QTimer(self)
        self.log_refresh_timer.setInterval(1000)
        self.log_refresh_timer.timeout.connect(self.refresh_logs)
        self._apply_theme()
        self.navigate("Match Workflow")

    def _normalise_button_labels(self) -> None:
        """Use Title Case consistently for every multi-word action button."""
        preserve = {"NVENC", "NVIDIA", "JPG", "MP4", "H.264", "OK", "UI", "USB"}
        for button in self.findChildren(QPushButton):
            words = button.text().split()
            if len(words) < 2:
                continue
            if button.text() == "Download and Validate":
                continue
            formatted = []
            for word in words:
                if word.upper() in preserve:
                    formatted.append(word.upper())
                else:
                    formatted.append(word[:1].upper() + word[1:].lower() if word else word)
            button.setText(" ".join(formatted))

    def _normalise_heading_labels(self) -> None:
        """Use Title Case consistently for the larger page and card headings."""
        preserve = {
            "MP4", "JPG", "NVENC", "NVIDIA", "H.264", "HEVC",
            "FFMPEG", "FFmpeg", "USB", "V4", "XbotGO", "Qt", "YouTube",
        }
        heading_names = {"pageTitle", "sectionTitle", "cardTitle"}
        for label in self.findChildren(QLabel):
            if label.objectName() not in heading_names:
                continue
            words = label.text().split()
            formatted = [
                word.upper() if word.upper() in preserve
                else word[:1].upper() + word[1:]
                for word in words
            ]
            label.setText(" ".join(formatted))

    def _navigation_icon(self, key: str) -> QIcon:
        if key not in LUCIDE_ICONS:
            return QIcon()
        return QIcon(_svg_pixmap(icon_svg(key, color=self.colors["accent"], stroke_width=2.0), 26))

    def _scroll_page(self, page_name: str) -> QVBoxLayout:
        scroll = QScrollArea()
        scroll.setObjectName("pageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        page = QWidget()
        page.setObjectName("pageSurface")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 8)
        layout.setSpacing(18)
        scroll.setWidget(page)
        self.stack.addWidget(scroll)
        self.page_widgets[page_name] = scroll
        self.page_surfaces[page_name] = (scroll, scroll.viewport(), page)
        return layout

    def _section_title(self, layout: QVBoxLayout, title: str, subtitle: str | None = None) -> None:
        icons = {
            "Start production": "workflow", "Match workflow": "workflow",
            "Import match footage": "download", "Create individual clips": "scissors",
            "Render complete footage": "file-video", "Choose thumbnail frames": "scan-search",
            "Application logs": "scroll-text", "Appearance": "sun-moon",
        }
        row = QHBoxLayout()
        row.setSpacing(9)
        icon_name = icons.get(title)
        if icon_name:
            glyph = QLabel()
            glyph.setFixedSize(27, 27)
            glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            glyph.setPixmap(_svg_pixmap(icon_svg(icon_name, color=self.colors["accent"]), 24))
            row.addWidget(glyph)
        heading_text = " ".join(
            word[:1].upper() + word[1:] if word else word
            for word in title.split()
        )
        heading = QLabel(heading_text)
        heading.setObjectName("sectionTitle")
        row.addWidget(heading, 1)
        layout.addLayout(row)
        if subtitle:
            detail = QLabel(subtitle)
            detail.setObjectName("muted")
            detail.setWordWrap(True)
            layout.addWidget(detail)

    def _build_shell(self) -> None:
        root = QWidget()
        root.setObjectName("appRoot")
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.setCentralWidget(root)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(248)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 20)
        side.setSpacing(7)

        brand = QHBoxLayout()
        mark = QLabel()
        mark.setObjectName("brandIcon")
        mark.setFixedSize(48, 48)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setPixmap(_asset_pixmap(self.branding_directory / "XbotGO_App_Icon_512.png", 44))
        brand_text = QVBoxLayout()
        wordmark = QLabel()
        wordmark.setObjectName("brandName")
        wordmark.setFixedSize(112, 24)
        wordmark.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        wordmark.setPixmap(_asset_pixmap(
            self.branding_directory / "XbotGO_Wordmark.png",
            QSize(112, 24),
        ))
        brand_text.addWidget(wordmark)
        subtitle = QLabel("FOOTBALL MATCH\nPRODUCTION SUITE")
        subtitle.setObjectName("brandSub")
        brand_text.addWidget(subtitle)
        version = QLabel(f"VERSION {__version__}")
        version.setObjectName("brandVersion")
        brand_text.addWidget(version)
        brand.addWidget(mark)
        brand.addSpacing(8)
        brand.addLayout(brand_text, 1)
        side.addLayout(brand)
        side.addSpacing(24)

        self.nav_buttons: dict[str, QPushButton] = {}
        sidebar_production_pages = [PAGES[0], PAGES[4]]
        for group_name, items in (("PRODUCTION", sidebar_production_pages), ("APPLICATION", PAGES[5:])):
            heading = QLabel(group_name)
            heading.setObjectName("sideSection")
            side.addWidget(heading)
            for title, _description, icon_key in items:
                button = QPushButton(title)
                button.setObjectName("navButton")
                button.setFixedHeight(42)
                button.setIcon(self._navigation_icon(icon_key))
                button.setIconSize(QSize(22, 22))
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setCheckable(True)
                button.clicked.connect(lambda checked=False, page=title: self.navigate(page))
                self.nav_buttons[title] = button
                side.addWidget(button)
            side.addSpacing(16)
        side.addStretch(1)

        footer_logo = QLabel()
        footer_logo.setObjectName("sidebarFooterLogo")
        footer_logo.setFixedSize(212, 166)
        footer_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_logo.setPixmap(_asset_pixmap(
            self.branding_directory / "XbotGO_About_Logo.png",
            QSize(210, 165),
        ))
        side.addWidget(footer_logo, 0, Qt.AlignmentFlag.AlignHCenter)
        root_layout.addWidget(sidebar)

        content = QWidget()
        content.setObjectName("contentWrap")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 24, 30, 22)
        content_layout.setSpacing(18)
        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        title_stack.setSpacing(4)
        self.header_title = QLabel()
        self.header_title.setObjectName("pageTitle")
        self.header_subtitle = QLabel()
        self.header_subtitle.setObjectName("muted")
        title_stack.addWidget(self.header_title)
        title_stack.addWidget(self.header_subtitle)
        header.addLayout(title_stack, 1)
        self.build_label = QLabel(f"V{__version__} DEVELOPMENT")
        self.build_label.setObjectName("buildLabel")
        header.addWidget(self.build_label, 0, Qt.AlignmentFlag.AlignTop)
        content_layout.addLayout(header)

        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")
        content_layout.addWidget(self.stack, 1)
        # Retain an internal label for diagnostics, but do not display a
        # footer that merely repeats the currently selected navigation page.
        self.status_label = QLabel("Ready")
        self.status_label.hide()
        root_layout.addWidget(content, 1)
        self.app_root = root
        self.content_wrap = content

    def _add_feature_card(self, layout: QVBoxLayout, title: str, description: str, icon: str, milestone: str) -> None:
        card = Card(title, description, icon)
        planned = QLabel(f"Planned for {milestone}")
        planned.setObjectName("milestoneLabel")
        card.layout().addWidget(planned)
        layout.addWidget(card)

    def _build_pages(self) -> None:
        # V5 guided workflow is the real application landing page.  It
        # orchestrates the existing standalone production pages; it does not
        # duplicate their camera, marker or export services.
        dashboard = self._scroll_page("Match Workflow")
        # The shell header already identifies Match Workflow. Keep the stage
        # selector directly above the working panel to maximise usable width.
        stage_nav = QFrame()
        stage_nav.setObjectName("workflowStageNavigation")
        nav_layout = QHBoxLayout(stage_nav)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(8)

        stage_panel = QFrame()
        stage_panel.setObjectName("card")
        panel_layout = QVBoxLayout(stage_panel)
        panel_layout.setContentsMargins(20, 18, 20, 18)
        panel_layout.setSpacing(12)
        self.workflow_stage_title = QLabel("Match Setup")
        self.workflow_stage_title.setObjectName("sectionTitle")
        panel_layout.addWidget(self.workflow_stage_title)
        self.workflow_stage_description = QLabel()
        self.workflow_stage_description.setObjectName("muted")
        self.workflow_stage_description.setWordWrap(True)
        panel_layout.addWidget(self.workflow_stage_description)

        self.workflow_stage_stack = QStackedWidget()
        self.workflow_stage_stack.setObjectName("workflowStageStack")
        self.workflow_stage_buttons = {}
        self.workflow_stage_layouts = {}
        self.workflow_stage_descriptions = [
            ("Match Setup", "Set the match name and choose the Home or Away production profile."),
            ("Camera Recording", "Connect to the Falcon and select a recording from the camera's recording list."),
            ("Download & Validate", "Download the MP4 and required marker/track sidecars into the match's Raw Files folder, then validate them."),
            ("Highlight Preparation", "Load markers, prepare the proposed clips and review them before generating individual highlights."),
            ("Combined Highlights", "Review the completed clips and create the Combined Highlights export when ready."),
            ("Full Match", "Create the complete match using Full Match Intro → Squad Intro → source recording → Outro."),
        ]
        self.workflow_stage_pages = []
        for index, (name, description) in enumerate(self.workflow_stage_descriptions):
            button_names = [
                "Match Setup", "Camera", "Download && Validate",
                "Highlights", "Combined Highlights", "Full Match",
            ]
            button = QPushButton(f"{index + 1:02d}  {button_names[index]}")
            button.setObjectName("workflowStageButton")
            button.setCheckable(True)
            button.setMinimumHeight(42)
            button.setMinimumWidth(0)
            button.setSizePolicy(
                self.workflow_stage_buttons_size_policy if hasattr(self, "workflow_stage_buttons_size_policy") else __import__("PySide6.QtWidgets", fromlist=["QSizePolicy"]).QSizePolicy.Policy.Expanding,
                __import__("PySide6.QtWidgets", fromlist=["QSizePolicy"]).QSizePolicy.Policy.Fixed,
            )
            button.clicked.connect(lambda checked=False, stage=index: self.select_workflow_stage(stage))
            nav_layout.addWidget(button, 1)
            self.workflow_stage_buttons[index] = button

            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.setContentsMargins(0, 8, 0, 0)
            page_layout.setSpacing(12)
            self.workflow_stage_layouts[index] = page_layout
            if index == 0:
                venue_row = QHBoxLayout()
                self.venue_home_button = QPushButton("Home")
                self.venue_away_button = QPushButton("Away")
                for venue_button in (self.venue_home_button, self.venue_away_button):
                    venue_button.setCheckable(True)
                    venue_button.setObjectName("venueButton")
                    venue_button.setFixedHeight(40)
                self.venue_home_button.clicked.connect(lambda: self.set_active_venue("home"))
                self.venue_away_button.clicked.connect(lambda: self.set_active_venue("away"))
                venue_row.addWidget(self.venue_home_button)
                venue_row.addWidget(self.venue_away_button)
                venue_row.addStretch(1)
                self.venue_status_label = QLabel()
                self.venue_status_label.setObjectName("muted")
                venue_row.addWidget(self.venue_status_label)
                page_layout.addLayout(venue_row)

                opponent_row = QHBoxLayout()
                opponent_label = QLabel("Opponent Name")
                opponent_label.setObjectName("cardTitle")
                self.workflow_opponent_name = QLineEdit(
                    str(self.config_manager.section("workflow").get("opponent_name", ""))
                )
                self.workflow_opponent_name.setPlaceholderText("Enter the opposing team")
                self.workflow_opponent_name.editingFinished.connect(self._save_match_setup)
                opponent_row.addWidget(opponent_label)
                opponent_row.addWidget(self.workflow_opponent_name, 1)
                page_layout.addLayout(opponent_row)

                match_row = QHBoxLayout()
                match_label = QLabel("Match Name")
                match_label.setObjectName("cardTitle")
                self.workflow_match_name = QLineEdit(
                    str(self.config_manager.section("workflow").get("match_name", ""))
                )
                self.workflow_match_name.setPlaceholderText("Enter your team name in Settings → General")
                self.workflow_match_name.setReadOnly(True)
                match_row.addWidget(match_label)
                match_row.addWidget(self.workflow_match_name, 1)
                page_layout.addLayout(match_row)

                destination_row = QHBoxLayout()
                destination_label = QLabel("Match Folder")
                destination_label.setObjectName("cardTitle")
                self.workflow_destination = QLineEdit(
                    str(self.config_manager.section("workflow").get("match_destination", ""))
                )
                self.workflow_destination.setPlaceholderText("Set a Default Match Folder in Settings → General")
                self.workflow_destination.setReadOnly(True)
                destination_row.addWidget(destination_label)
                destination_row.addWidget(self.workflow_destination, 1)
                page_layout.addLayout(destination_row)

                continue_button = QPushButton("Continue to Next Step")
                continue_button.setObjectName("primaryButton")
                continue_button.setMinimumHeight(40)
                continue_button.clicked.connect(lambda: self.select_workflow_stage(1))
                page_layout.addWidget(continue_button, 0, Qt.AlignmentFlag.AlignLeft)
            elif index == 1:
                continue_button = QPushButton("Continue to Download && Validate")
                continue_button.setObjectName("primaryButton")
                continue_button.setMinimumHeight(40)
                continue_button.clicked.connect(self._continue_from_camera_selection)
                page_layout.addWidget(continue_button, 0, Qt.AlignmentFlag.AlignLeft)
            elif index == 2:
                self.workflow_download_status = QLabel(
                    "Select a recording in the Camera Recording stage, then download it here."
                )
                self.workflow_download_status.setObjectName("muted")
                self.workflow_download_status.setWordWrap(True)
                page_layout.addWidget(self.workflow_download_status)
                download_button = QPushButton("Download Selected Recording")
                download_button.setObjectName("primaryButton")
                download_button.setMinimumHeight(40)
                download_button.clicked.connect(self._start_workflow_download)
                page_layout.addWidget(download_button, 0, Qt.AlignmentFlag.AlignLeft)
            elif index == 3:
                continue_button = QPushButton("Continue to Combined Highlights")
                continue_button.setObjectName("primaryButton")
                continue_button.setMinimumHeight(40)
                continue_button.clicked.connect(lambda: self.select_workflow_stage(4))
                page_layout.addWidget(continue_button, 0, Qt.AlignmentFlag.AlignLeft)
            elif index == 4:
                combined_button = QPushButton("Create Combined Highlights")
                combined_button.setObjectName("primaryButton")
                combined_button.setMinimumHeight(40)
                combined_button.clicked.connect(self._run_workflow_combined_highlights)
                page_layout.addWidget(combined_button, 0, Qt.AlignmentFlag.AlignLeft)
                full_match_button = QPushButton("Continue to Full Match")
                full_match_button.setObjectName("secondaryButton")
                full_match_button.setMinimumHeight(40)
                full_match_button.clicked.connect(lambda: self.select_workflow_stage(5))
                page_layout.addWidget(full_match_button, 0, Qt.AlignmentFlag.AlignLeft)
            elif index == 5:
                note = QLabel(
                    "Generate Full Match from this stage. The existing Full Match page validates "
                    "the source recording and selected graphics profile before exporting."
                )
                note.setObjectName("muted")
                note.setWordWrap(True)
                page_layout.addWidget(note)
            page_layout.addStretch(1)
            self.workflow_stage_stack.addWidget(page)
            self.workflow_stage_pages.append((name, description))

        panel_layout.addWidget(self.workflow_stage_stack, 1)
        dashboard.addWidget(stage_nav)
        dashboard.addWidget(stage_panel, 1)
        self._workflow_download_active = False
        self.set_active_venue(
            str(self.config_manager.section("workflow").get("venue", "home")),
            save=False,
        )
        self._save_match_setup()
        if hasattr(self.production_settings, "team_name_edit"):
            self.production_settings.team_name_edit.editingFinished.connect(self._team_name_changed)
        self.select_workflow_stage(0)
        dashboard.addStretch(1)

        for title, (milestone, detail) in MILESTONES.items():
            layout = self._scroll_page(title)
            if title == "Camera Download":
                # Camera Download is sized to fit the desktop workspace; the
                # recordings table owns the only vertical scrollbar.
                self.page_widgets[title].setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self.page_widgets[title].setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            elif title == "Highlight Generation":
                # Eight planned clips fit the desktop workspace; additional
                # clips scroll inside the planned-clips table.
                self.page_widgets[title].setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self.page_widgets[title].setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            subtitle = {
                "Camera Download": "Import match footage",
                "Highlight Generation": "Create individual and combined highlights",
                "Full Match Generation": "Render complete footage",
                "Thumbnail Frame Picker": "Choose thumbnail frames",
            }[title]
            self._section_title(layout, subtitle, detail)
            if title == "Camera Download" and self.camera_service is not None and self.task_manager is not None:
                camera_page = CameraDownloadPage(
                    self.config_manager,
                    self.camera_service,
                    self.task_manager,
                    logger=self.logging_manager.get_logger("camera"),
                )
                self.camera_page = camera_page
                camera_page.recording_downloaded.connect(self._on_recording_downloaded)
                camera_page.recordings_loaded.connect(self._on_workflow_recordings_loaded)
                # Downloading is deliberately performed in stage 03, after the
                # user has selected a recording in stage 02.
                camera_page.download_missing_button.hide()
                camera_page.download_selected_button.hide()
                camera_page.resume_button.hide()
                camera_page.set_match_destination(
                    str(self.config_manager.section("workflow").get("match_destination", "") or "")
                )
                self.workflow_stage_layouts[1].insertWidget(0, camera_page)
                self.workflow_camera_page = camera_page
            elif (
                title == "Highlight Generation"
                and self.marker_service is not None
                and self.clip_service is not None
                and self.task_manager is not None
            ):
                highlight_page = HighlightGenerationPage(
                    self.config_manager,
                    self.marker_service,
                    self.clip_service,
                    self.task_manager,
                    combined_highlights_service=self.combined_highlights_service,
                    logger=self.logging_manager.get_logger("highlights"),
                )
                self.highlight_page = highlight_page
                self.highlight_page.set_review_layout(
                    str(self.config_manager.get("match_workflow", {}).get("highlight_review_layout", "list"))
                )
                highlight_page.clip_plan_ready.connect(self._on_workflow_clip_plan_ready)
                highlight_page.clips_generated.connect(self._on_workflow_clips_generated)
                highlight_page.combined_export_completed.connect(self._on_workflow_combined_completed)
                highlight_page.set_active_venue(
                    str(self.config_manager.section("workflow").get("venue", "home"))
                )
                self.workflow_stage_layouts[3].insertWidget(0, highlight_page)
                self.workflow_highlight_page = highlight_page
            elif (
                title == "Full Match Generation"
                and self.full_match_service is not None
                and self.task_manager is not None
            ):
                self.page_widgets[title].setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self.page_widgets[title].setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                full_match_page = FullMatchGenerationPage(
                    self.config_manager,
                    self.full_match_service,
                    self.task_manager,
                    logger=self.logging_manager.get_logger("full-match"),
                )
                self.full_match_page = full_match_page
                full_match_page.set_active_venue(
                    str(self.config_manager.section("workflow").get("venue", "home")),
                    save=False,
                )
                full_match_page.venue_changed.connect(self.set_active_venue)
                if self.highlight_page is not None:
                    self.highlight_page.match_name_changed.connect(
                        full_match_page.set_shared_match_name
                    )
                    full_match_page.match_name_changed.connect(
                        self.highlight_page.set_shared_match_name
                    )
                self.workflow_stage_layouts[5].insertWidget(0, full_match_page)
                self.workflow_full_match_page = full_match_page
            elif title == "Thumbnail Frame Picker" and self.thumbnail_service is not None and self.task_manager is not None:
                thumbnail_page = ThumbnailFramePickerPage(
                    self.thumbnail_service,
                    self.task_manager,
                    self.config_manager,
                    logger=self.logging_manager.get_logger("thumbnail"),
                )
                self.thumbnail_page = thumbnail_page
                layout.addWidget(thumbnail_page)
            else:
                message = (
                    "This page is present in the V5 navigation, but its production controls will be added "
                    f"and tested in {milestone}. No legacy application is launched from this page."
                )
                self._add_feature_card(layout, title, message, next(item[2] for item in PAGES if item[0] == title), milestone)
            layout.addStretch(1)

        settings_page = QWidget()
        settings_page.setObjectName("pageSurface")
        settings = QVBoxLayout(settings_page)
        settings.setContentsMargins(0, 0, 0, 0)
        settings.setSpacing(10)
        self.production_settings = ProductionSettingsWidget(
            self.config_manager,
            logger=self.logging_manager.get_logger("settings.production"),
        )
        self.production_settings.team_name_edit.editingFinished.connect(self._team_name_changed)
        self.production_settings.match_base_folder_edit.editingFinished.connect(self._team_name_changed)
        saved_workflow_preferences = self.config_manager.get("match_workflow", {})
        workflow_preferences = normalise_workflow_preferences(
            {"match_workflow": saved_workflow_preferences}
        )
        self.workflow_settings_card = MatchWorkflowSettingsCard(
            workflow_preferences,
            self._save_match_workflow_preferences,
        )
        self.production_settings.add_workflow_widget(self.workflow_settings_card)
        if self.full_match_page is not None:
            self.production_settings.settings_saved.connect(
                self.full_match_page.invalidate_preflight
            )
        theme_card = Card("Application Colour", "Choose the interface theme. This preference is stored in the suite configuration.", "theme")
        combo = QComboBox()
        combo.setObjectName("themeCombo")
        combo.setView(QListView(combo))
        combo.view().setObjectName("themeComboPopup")
        combo.addItems(["Light", "Dark"])
        combo.setCurrentText(self.theme_name if self.theme_name in ("Light", "Dark") else "Light")
        combo.currentTextChanged.connect(self.set_theme)
        theme_card.layout().addWidget(combo)
        self.production_settings.add_general_widget(theme_card)
        settings.addWidget(self.production_settings, 1)
        self.stack.addWidget(settings_page)
        self.page_widgets["Settings"] = settings_page
        self.page_surfaces["Settings"] = (settings_page, settings_page, settings_page)

        logs = self._scroll_page("Logs")
        self._section_title(logs, "Application logs", "Local diagnostics for this V5 application.")
        log_card = Card("V5 application log", str(self.logging_manager.log_path), "scroll-text")
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logText")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(500)
        self.log_view.setMinimumHeight(580)
        self.log_view.setPlainText(self._read_log_tail())
        log_card.layout().addWidget(self.log_view, 1)
        refresh = QPushButton("Refresh logs")
        refresh.setObjectName("secondaryButton")
        refresh.setIcon(self._navigation_icon("refresh-cw"))
        refresh.clicked.connect(self.refresh_logs)
        log_card.layout().addWidget(refresh)
        logs.addWidget(log_card)
        logs.addStretch(1)

        about = self._scroll_page("About")
        self._section_title(about, APP_NAME, "A native Qt match-production application for XbotGo Falcon workflows.")
        about.addWidget(Card(
            "Application version",
            f"V{__version__} · Camera Download, Highlight Generation, Full Match and Thumbnail Frame Picker.",
            "info",
        ))
        about.addWidget(Card(
            "Camera validation",
            "XbotGo Falcon is the camera platform used for development and validation. Cameleon support is not claimed.",
            "download",
        ))
        about.addWidget(Card(
            "Stable production fallback",
            "V5.0.0 is the stable production baseline on main while V5.1.2 workflow development continues.",
            "shield-check" if "shield-check" in LUCIDE_ICONS else "info",
        ))
        about.addStretch(1)

    def _read_log_tail(self) -> str:
        try:
            lines = self.logging_manager.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return "No V5 log entries yet."
        visible_lines = []
        for line in reversed(lines[-150:]):
            fields = line.split(" | ", 3)
            if len(fields) == 4:
                timestamp, level, logger_name, message = fields
                line = f"{timestamp:<19} | {level:<8} | {logger_name:<24} | {message}"
            visible_lines.append(line)
        return "\n".join(visible_lines) or "No V5 log entries yet."

    def refresh_logs(self) -> None:
        latest = self._read_log_tail()
        if self.log_view.toPlainText() != latest:
            self.log_view.setPlainText(latest)
            self.log_view.moveCursor(QTextCursor.MoveOperation.Start)

    def _save_match_workflow_preferences(self, values: dict) -> None:
        try:
            self.config_manager.set_value("match_workflow", dict(values))
            if self.highlight_page is not None:
                self.highlight_page.set_review_layout(
                    str(values.get("highlight_review_layout", "list"))
                )
            if hasattr(self, "workflow_settings_card"):
                self.workflow_settings_card.status.setText("Changes saved.")
        except OSError as exc:
            self.logging_manager.get_logger("workflow").exception(
                "Could not save Match Workflow preferences"
            )
            show_themed_message(
                self,
                "Workflow preferences not saved",
                str(exc),
                kind="warning",
            )

    def _save_workflow_match_name(self) -> None:
        if not hasattr(self, "workflow_match_name"):
            return
        self._save_match_setup(preserve_manual_name=True)

    def _team_name_changed(self) -> None:
        if self.production_settings is not None:
            self.production_settings.flush_pending_save()
        self._save_match_setup()

    def _browse_match_destination(self) -> None:
        current = self.workflow_destination.text().strip()
        start = current if current and Path(current).is_dir() else str(Path.home())
        selected = QFileDialog.getExistingDirectory(self, "Choose Match Folder", start)
        if selected:
            self.workflow_destination.setText(selected)
            self._save_match_setup()

    def _save_match_setup(self, *, preserve_manual_name: bool = False) -> None:
        try:
            venue = str(self.config_manager.section("workflow").get("venue", "home")).casefold()
            team_name = str(self.config_manager.get("team_name", "") or "").strip()
            opponent = self.workflow_opponent_name.text().strip()
            generated = ""
            if team_name and opponent:
                generated = f"{team_name} vs {opponent}" if venue == "home" else f"{opponent} vs {team_name}"
            # Clear a previous match name until this match has an opponent.
            match_name = generated
            self.workflow_match_name.setText(match_name)
            base_folder = str(self.config_manager.get("match_base_folder", "") or "").strip()
            match_folder = str(Path(base_folder).expanduser() / match_name) if base_folder and match_name else ""
            self.workflow_destination.setText(match_folder)
            self.config_manager.update_section("workflow", {
                "match_name": match_name,
                "opponent_name": opponent,
                "match_destination": match_folder,
            })
            if self.highlight_page is not None:
                self.highlight_page.set_shared_match_name(match_name)
            if self.full_match_page is not None:
                self.full_match_page.set_shared_match_name(match_name)
            if self.camera_page is not None:
                self.camera_page.set_match_destination(self.workflow_destination.text().strip())
        except OSError as exc:
            self.logging_manager.get_logger("workflow").exception("Could not save match setup")
            show_themed_message(self, "Match setup not saved", str(exc), kind="warning")

    def _workflow_preferences(self) -> dict:
        values = self.config_manager.get("match_workflow", {})
        return values if isinstance(values, dict) else {}

    def _on_workflow_recordings_loaded(self) -> None:
        if self._workflow_preferences().get("camera_selection", "choose") != "latest":
            return
        if self.camera_page is not None and self.camera_page.select_latest_recording():
            self.workflow_download_status.setText(
                "Latest recording selected using the timestamp supplied by the Falcon. Continue to Download & Validate when ready."
            )
        else:
            self.workflow_download_status.setText(
                "The Falcon did not provide usable recording timestamps. Select a recording manually."
            )

    def _on_workflow_clip_plan_ready(self) -> None:
        if self._workflow_preferences().get("highlight_creation", "direct") == "direct":
            # The configured direct mode skips the manual review pause but still
            # uses the same validated plan and existing clip-generation service.
            QTimer.singleShot(0, self.highlight_page.generate_clips)

    def _on_workflow_clips_generated(self) -> None:
        if self._workflow_preferences().get("combined_highlights", "ask") == "automatic":
            self.select_workflow_stage(4)
            QTimer.singleShot(0, self._run_workflow_combined_highlights)

    def _on_workflow_combined_completed(self, output_path: str) -> None:
        self.select_workflow_stage(5)
        if self._workflow_preferences().get("full_match", "manual") == "automatic" and self.full_match_page is not None:
            QTimer.singleShot(0, self.full_match_page.generate_full_match)

    def _continue_from_camera_selection(self) -> None:
        """Require a selected camera recording before advancing to download."""
        if self.camera_page is None or self.camera_page._camera is None:
            show_themed_message(self, "Search for the Falcon first", "Search for the Falcon and load its camera recording list before continuing.", kind="warning")
            return
        if not self.camera_page._selected_recordings():
            show_themed_message(self, "Select a recording", "Select the match recording you want to download.", kind="warning")
            return
        self.select_workflow_stage(2)

    def _start_workflow_download(self) -> None:
        """Download the recording selected in the preceding workflow stage."""
        if self.camera_page is None:
            show_themed_message(self, "Camera Download unavailable", "The camera service is not ready.", kind="warning")
            return
        self._save_match_setup()
        if self.camera_page._camera is None or not self.camera_page._selected_recordings():
            show_themed_message(self, "Select a camera recording", "Return to Camera Recording, search the Falcon and select a recording first.", kind="warning")
            return
        self._workflow_download_active = True
        self.camera_page.download_recordings(only_missing=False)

    def _run_workflow_combined_highlights(self) -> None:
        if self.highlight_page is None:
            show_themed_message(self, "Highlights unavailable", "The Highlight Generation service is not ready.", kind="warning")
            return
        if not self.highlight_page.source_edit.text().strip():
            show_themed_message(self, "Download a recording first", "Complete Download & Validate before creating Combined Highlights.", kind="warning")
            return
        self.highlight_page.create_combined_highlights()

    def _on_recording_downloaded(self, source_path: str) -> None:
        if self.highlight_page is not None:
            self.highlight_page.set_source_video(source_path)
        if self.full_match_page is not None:
            self.full_match_page.set_source_video(source_path)
        if self._workflow_download_active:
            self._workflow_download_active = False
            self.workflow_download_status.setText(
                f"Download complete. Source recording has been loaded into Highlights and Full Match:\\n{source_path}"
            )
            self.select_workflow_stage(3)
            self.navigate("Match Workflow")

    def select_workflow_stage(self, index: int) -> None:
        if not 0 <= index < len(self.workflow_stage_pages):
            return
        name, description = self.workflow_stage_pages[index]
        self.workflow_stage_stack.setCurrentIndex(index)
        self.workflow_stage_title.setText(name)
        self.workflow_stage_description.setText(description)
        for stage_index, button in self.workflow_stage_buttons.items():
            button.setChecked(stage_index == index)

    def set_active_venue(self, venue: str, *, save: bool = True) -> None:
        selected = str(venue).strip().casefold()
        if selected not in {"home", "away"}:
            selected = "home"
        self.venue_home_button.setChecked(selected == "home")
        self.venue_away_button.setChecked(selected == "away")
        self.venue_status_label.setText(f"{selected.title()} profile active")
        if save:
            try:
                self.config_manager.update_section("workflow", {"venue": selected})
                if hasattr(self, "workflow_opponent_name"):
                    self._save_match_setup()
            except OSError as exc:
                self.logging_manager.get_logger("workflow").exception(
                    "Could not save the active match venue."
                )
                show_themed_message(
                    self,
                    "Venue selection not saved",
                    str(exc),
                    kind="warning",
                )
        if self.highlight_page is not None:
            self.highlight_page.set_active_venue(selected)
        if self.full_match_page is not None:
            self.full_match_page.set_active_venue(selected, save=False)

    def navigate(self, title: str) -> None:
        if self._workflow_download_active and title not in {"Camera Download", "Match Workflow"}:
            self._workflow_download_active = False
        if title != "Settings" and self.production_settings is not None:
            self.production_settings.flush_pending_save()
        workflow_routes = {"Camera Download": 1, "Highlight Generation": 3, "Full Match Generation": 5}
        if title in workflow_routes:
            self.select_workflow_stage(workflow_routes[title])
            title_for_stack = "Match Workflow"
        else:
            title_for_stack = title
        page = self.page_widgets[title_for_stack]
        self.stack.setCurrentWidget(page)
        if title == "Logs":
            self.refresh_logs()
            self.log_refresh_timer.start()
        else:
            self.log_refresh_timer.stop()
        if title_for_stack == "Match Workflow" and title != "Match Workflow":
            self.header_title.setText("Match Workflow")
            self.header_subtitle.setText("Continue the match through the guided production stages.")
        else:
            description = next(item[1] for item in PAGES if item[0] == title)
            self.header_title.setText(title)
            self.header_subtitle.setText(description)
        for name, button in self.nav_buttons.items():
            button.setChecked(name == title)
        self.status_label.setText(f"{title} selected")

    def set_theme(self, theme: str) -> None:
        if theme not in ("Light", "Dark"):
            return
        self.theme_name = theme
        self.colors = DARK if theme == "Dark" else LIGHT
        try:
            self.config_manager.set_value("ui_theme", theme)
        except OSError as exc:
            self.logging_manager.get_logger("ui").exception("Could not save theme preference")
            show_themed_message(
                self,
                "Theme preference not saved",
                f"The {theme} theme is active for this session, but the preference could not be saved.\\n\\n{exc}",
                kind="warning",
            )
        self._apply_theme()
        self.status_label.setText(f"{theme} theme active")

    def _apply_theme(self) -> None:
        colors = self.colors
        tab_background = colors["accent_soft"] if self.theme_name == "Dark" else "#ffffff"
        tab_hover = "#314e70" if self.theme_name == "Dark" else "#f3f8fd"
        for glyph in self.findChildren(QLabel, "cardGlyph"):
            icon_name = glyph.property("lucideIconName")
            if icon_name in LUCIDE_ICONS:
                glyph.setPixmap(_svg_pixmap(icon_svg(icon_name, color=colors["accent"]), 28))
        surfaces = [self.app_root, self.content_wrap, self.stack]
        for scroll, viewport, page in self.page_surfaces.values():
            surfaces.extend((scroll, viewport, page))
        for widget in surfaces:
            palette = widget.palette()
            palette.setColor(QPalette.ColorRole.Window, QColor(colors["window"]))
            widget.setPalette(palette)
            widget.setAutoFillBackground(True)
            widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QMainWindow {{ background-color: {colors['window']}; color: {colors['text']}; font-family: 'Segoe UI'; font-size: 10pt; }}
            QWidget {{ background: transparent; color: {colors['text']}; font-family: 'Segoe UI'; font-size: 10pt; }}
            QWidget#appRoot, QWidget#contentWrap, QStackedWidget#pageStack,
            QScrollArea#pageScroll, QScrollArea#pageScroll QWidget#qt_scrollarea_viewport,
            QWidget#pageSurface {{ background-color: {colors['window']}; }}
            #sidebar {{ background: {colors['sidebar']}; }}
            #sidebar QWidget {{ background: transparent; }}
            #brandIcon, #brandName, #sidebarFooterLogo {{ background: transparent; border: 0; }}
            #brandSub {{ background: transparent; color: #9db1cc; font-size: 6.5pt; letter-spacing: 0.7px; }}
            #brandVersion {{ background: transparent; color: #7f96b5; font-size: 6.5pt; font-weight: 700; letter-spacing: 1px; }}
            #sideSection {{ background: transparent; color: #91a5c0; font-size: 8pt; font-weight: 700; padding: 7px 5px 3px 5px; }}
            QPushButton#navButton {{ background: transparent; color: {colors['sidebar_text']}; border: 0; border-radius: 8px; text-align: left; padding: 12px 10px; font-weight: 550; }}
            QPushButton#navButton:hover {{ background: #1b3150; }}
            QPushButton#navButton:checked {{ background: #365879; color: white; font-weight: 700; }}
            QPushButton#workflowStageButton {{ background: {colors['surface_alt']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 8px; text-align: center; padding: 9px 7px; font-weight: 600; }}
            QPushButton#workflowStageButton:hover {{ border-color: {colors['accent']}; }}
            QPushButton#workflowStageButton:checked {{ background: {colors['accent_soft']}; border-color: {colors['accent']}; color: {colors['text']}; font-weight: 700; }}
            QPushButton#venueButton {{ background: {colors['surface_alt']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 8px; padding: 7px 24px; font-weight: 700; }}
            QPushButton#venueButton:checked {{ background: {colors['accent']}; color: white; border-color: {colors['accent']}; }}
            QPushButton#venueButton:hover {{ border-color: {colors['accent']}; }}
            QWidget#surfaceAlt {{ background: {colors['surface_alt']}; border: 1px solid {colors['border']}; border-radius: 9px; }}
            #videoPreviewFrame {{ background: #080d18; border: 1px solid {colors['border']}; border-radius: 8px; }}
            #buildLabel {{ color: {colors['muted']}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; padding: 6px 9px; border: 1px solid {colors['border']}; border-radius: 7px; }}
            #pageTitle {{ font-size: 21pt; font-weight: 700; }}
            #sectionTitle {{ font-size: 15pt; font-weight: 700; }}
            #muted {{ color: {colors['muted']}; }}
            #cameraHint {{ color: {colors['muted']}; font-size: 10pt; padding-left: 4px; }}
            #card {{ background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 13px; }}
            #cardGlyph {{ background: {colors['accent_soft']}; color: {colors['accent']}; border-radius: 9px; }}
            #cardTitle {{ font-size: 11pt; font-weight: 700; }}
            #milestoneLabel {{ color: {colors['accent']}; font-size: 9pt; font-weight: 700; padding-top: 6px; }}
            #timelineMarker {{ background: {colors['accent_soft']}; color: {colors['accent']}; border-radius: 18px; font-weight: 700; }}
            #noticeCard {{ background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 12px; }}
            QTabWidget::pane {{ background: {colors['surface']}; border: 1px solid {colors['border']}; border-radius: 8px; top: -1px; }}
            QTabBar::tab {{ background: {tab_background}; color: {colors['text']}; border: 1px solid {colors['border']}; border-bottom-color: {colors['border']}; border-top-left-radius: 7px; border-top-right-radius: 7px; padding: 8px 18px; margin-right: 5px; min-width: 74px; font-weight: 600; }}
            QTabBar::tab:selected {{ background: {tab_background}; border-color: {colors['accent']}; color: {colors['text']}; }}
            QTabBar::tab:hover {{ background: {tab_hover}; border-color: {colors['accent']}; }}
            QPushButton#primaryButton, QPushButton#secondaryButton {{ background: {colors['surface_alt']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 8px; padding: 5px 10px; min-height: 28px; max-height: 36px; font-weight: 600; }}
            QPushButton#primaryButton:hover, QPushButton#secondaryButton:hover {{ border-color: {colors['accent']}; background: {colors['accent_soft']}; }}
            QPushButton#primaryButton:disabled, QPushButton#secondaryButton:disabled {{ color: {colors['muted']}; }}
            QPushButton#primaryButton[compactCameraButton="true"],
            QPushButton#secondaryButton[compactCameraButton="true"] {{ padding: 5px 10px; min-height: 28px; max-height: 36px; }}
            QComboBox, QPlainTextEdit, QLineEdit, QSpinBox, QTableWidget {{ background: {colors['surface_alt']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 7px; padding: 7px; }}
            QComboBox QAbstractItemView, QListView#themeComboPopup {{ background-color: {colors['surface']}; color: {colors['text']}; border: 1px solid {colors['border']}; selection-background-color: {colors['accent']}; selection-color: white; outline: 0; }}
            QListView#themeComboPopup::item {{ color: {colors['text']}; background: {colors['surface']}; padding: 8px 10px; min-height: 22px; }}
            QListView#themeComboPopup::item:selected {{ color: white; background: {colors['accent']}; }}
            QTableWidget {{ gridline-color: {colors['border']}; alternate-background-color: {colors['surface']}; selection-background-color: {colors['accent_soft']}; selection-color: {colors['text']}; }}
            QHeaderView::section {{ background: {colors['surface_alt']}; color: {colors['text']}; border: 0; border-bottom: 1px solid {colors['border']}; padding: 7px; font-weight: 700; }}
            QTableWidget#recordingTable QScrollBar:vertical,
            QTableWidget#highlightPlanTable QScrollBar:vertical {{ width: 10px; margin: 3px 2px 3px 6px; }}
            QProgressBar {{ background: {colors['surface_alt']}; color: {colors['text']}; border: 1px solid {colors['border']}; border-radius: 5px; text-align: center; min-height: 14px; }}
            QProgressBar::chunk {{ background: {colors['accent']}; border-radius: 4px; }}
            QCheckBox {{ spacing: 7px; color: {colors['text']}; }}
            QCheckBox::indicator {{ width: 17px; height: 17px; background: {colors['surface_alt']}; border: 1.5px solid {colors['muted']}; border-radius: 3px; }}
            QCheckBox::indicator:hover {{ border-color: {colors['accent']}; }}
            QCheckBox::indicator:checked {{ background: {colors['accent']}; border: 1.5px solid {colors['accent']}; image: url("{(self.app_directory / 'assets' / 'checkbox_check.svg').as_posix()}"); }}
            QCheckBox::indicator:disabled {{ border-color: {colors['border']}; background: {colors['surface']}; }}
            #logText {{ font-family: Consolas; font-size: 9pt; }}
            QScrollArea {{ border: none; background: transparent; }}
            QScrollArea QWidget {{ background: transparent; }}
        """)
