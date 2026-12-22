#!/usr/bin/env python3
"""XbotGO Football Match Production Suite — PySide6 desktop interface."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QByteArray
from PySide6.QtGui import QFont, QIcon, QPixmap, QPainter, QColor, QPalette
from PySide6.QtSvg import QSvgRenderer
from lucide_icons import LUCIDE_ICONS, icon_svg
from xbotgo import __version__
from match_workflow import MatchWorkflowSettingsCard, normalise_workflow_preferences
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout,
    QWidget, QLineEdit, QFileDialog, QComboBox, QCheckBox, QStyle
)

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
CONFIG_PATH = PROJECT_ROOT / "football_suite_config.json"
LEGACY_ENTRY = APP_DIR / "football_suite.py"
LOG_PATH = APP_DIR / "logs" / "football_suite.log"
BRANDING_DIR = APP_DIR / "assets" / "branding"
APP_ICON_PATH = BRANDING_DIR / "XbotGO_App_Icon.ico"
LOGO_MARK_PATH = BRANDING_DIR / "XbotGO_App_Icon_512.png"
BRAND_WORDMARK_PATH = BRANDING_DIR / "XbotGO_Wordmark.png"
FULL_LOGO_PATH = BRANDING_DIR / "XbotGO_About_Logo.png"
APP_NAME = "XbotGO Football Match Production Suite"
APP_VERSION = __version__

PAGES = [
    ("Match Setup", "Set up the match details and start the production process.", "workflow"),
    ("Camera Download", "Connect to your Falcon, choose the recording and download its MP4 and sidecar files.", "download"),
    ("Highlight Generation", "Load and validate markers, generate individual clips and create Combined Highlights.", "scissors"),
    ("Full Match Generation", "Generate the complete match video with your selected Home/Away graphics and export settings.", "file-video"),
    ("Thumbnail Frame Picker", "Select a representative frame from the match recording and export a JPG thumbnail.", "scan-search"),
    ("Settings", "Application preferences", "settings"),
    ("Logs", "Diagnostics and activity", "scroll-text"),
    ("About", "Product information and support", "info"),
]

LIGHT = {
    "window": "#eef2f7", "surface": "#ffffff", "surface_alt": "#f4f7fb",
    "text": "#172033", "muted": "#64748b", "border": "#dce3ec",
    "sidebar": "#101b35", "sidebar_text": "#dbe5f5", "accent": "#477da9",
    "accent_soft": "#e7f0f8", "success": "#25835b"
}
DARK = {
    "window": "#111827", "surface": "#1b2638", "surface_alt": "#202e43",
    "text": "#edf2f8", "muted": "#a5b4c8", "border": "#34445b",
    "sidebar": "#0b1428", "sidebar_text": "#dbe5f5", "accent": "#78a9d4",
    "accent_soft": "#263d56", "success": "#5fc69a"
}


def svg_pixmap(svg_text, size=24):
    renderer = QSvgRenderer(QByteArray(svg_text.encode("utf-8")))
    dimensions = size if isinstance(size, QSize) else QSize(size, size)
    pixmap = QPixmap(dimensions)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def asset_pixmap(path, size=24):
    pixmap = QPixmap(str(path))

    if pixmap.isNull():
        return QPixmap(size, size) if isinstance(size, int) else QPixmap(size)

    target_size = QSize(size, size) if isinstance(size, int) else size

    return pixmap.scaled(
        target_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation
    )


def read_config():
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_config(data):
    CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


class Card(QFrame):
    def __init__(self, title, description, symbol="", parent=None):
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
            glyph.setPixmap(svg_pixmap(icon_svg(icon_name, color="#dbe5f5"), 28))
        else:
            glyph.setText(symbol)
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
    def __init__(self):
        super().__init__()
        self.config = read_config()
        self.theme_name = self.config.get("ui_theme", "Light")
        self.colors = DARK if self.theme_name == "Dark" else LIGHT
        self.legacy_process = None
        self.page_widgets = {}
        self.page_surfaces = {}
        self.app_root = None
        self.content_wrap = None
        self.brand_wordmark_label = None
        self.sidebar_footer_logo = None
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(APP_ICON_PATH)))
        self.setMinimumSize(1050, 700)
        self.resize(1440, 900)
        self._build_shell()
        self._build_pages()
        self._apply_theme()
        self.navigate("Match Setup")

    def _build_shell(self):
        root = QWidget()
        root.setObjectName("appRoot")
        self.app_root = root
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.setCentralWidget(root)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(248)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(18, 22, 18, 20)
        side.setSpacing(7)

        brand = QHBoxLayout()
        logo = QLabel()
        logo.setObjectName("brandIcon")
        logo.setFixedSize(48, 48)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(asset_pixmap(LOGO_MARK_PATH, 44))
        brand_text = QVBoxLayout()
        name = QLabel()
        name.setObjectName("brandName")
        name.setFixedSize(112, 24)
        name.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        name.setPixmap(asset_pixmap(BRAND_WORDMARK_PATH, QSize(112, 24)))
        self.brand_wordmark_label = name
        sub = QLabel("FOOTBALL MATCH\nPRODUCTION SUITE")
        sub.setObjectName("brandSub")
        version = QLabel(f"VERSION {APP_VERSION}")
        version.setObjectName("brandVersion")
        brand_text.addWidget(name)
        brand_text.addWidget(sub)
        brand_text.addWidget(version)
        brand.addWidget(logo)
        brand.addSpacing(8)
        brand.addLayout(brand_text, 1)
        side.addLayout(brand)
        side.addSpacing(24)

        self.nav_buttons = {}
        groups = [
            ("PRODUCTION", PAGES[:5]),
            ("APPLICATION", PAGES[5:]),
        ]
        for group_name, items in groups:
            label = QLabel(group_name)
            label.setObjectName("sideSection")
            side.addWidget(label)
            for title, _desc, icon_key in items:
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

        # Keep the same complete Logo A artwork from the About page at the
        # bottom of the navy sidebar. Its source has a transparent surround,
        # so it blends into the sidebar without a black tile.
        footer_logo = QLabel()
        footer_logo.setObjectName("sidebarFooterLogo")
        footer_logo.setFixedSize(212, 166)
        footer_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_logo.setPixmap(asset_pixmap(FULL_LOGO_PATH, QSize(210, 165)))
        self.sidebar_footer_logo = footer_logo
        side.addWidget(footer_logo, 0, Qt.AlignmentFlag.AlignHCenter)

        root_layout.addWidget(self.sidebar)

        content_wrap = QWidget()
        content_wrap.setObjectName("contentWrap")
        self.content_wrap = content_wrap
        content_layout = QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(30, 24, 30, 22)
        content_layout.setSpacing(18)
        self.header_title = QLabel()
        self.header_title.setObjectName("pageTitle")
        self.header_subtitle = QLabel()
        self.header_subtitle.setObjectName("muted")
        header = QHBoxLayout()
        self.header_subtitle.setWordWrap(True)
        self.header_subtitle.setMaximumWidth(720)
        header.addWidget(self.header_title, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.header_subtitle, 1, Qt.AlignmentFlag.AlignVCenter)
        self.workspace_button = QPushButton("Open existing workspace")
        self.workspace_button.setObjectName("secondaryButton")
        self.workspace_button.setIcon(self._navigation_icon("external-link"))
        self.workspace_button.setIconSize(QSize(17, 17))
        self.workspace_button.clicked.connect(self.open_legacy_workspace)
        header.addWidget(self.workspace_button)
        content_layout.addLayout(header)

        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")
        content_layout.addWidget(self.stack, 1)
        status = QFrame()
        status.setObjectName("statusBar")
        status_layout = QHBoxLayout(status)
        status_layout.setContentsMargins(12, 8, 12, 8)
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("muted")
        status_layout.addWidget(self.status_label)
        status_layout.addStretch(1)
        content_layout.addWidget(status)
        root_layout.addWidget(content_wrap, 1)

    def _navigation_icon(self, key):
        if key not in LUCIDE_ICONS:
            return QIcon()
        return QIcon(svg_pixmap(icon_svg(key, color=self.colors["accent"], stroke_width=2.0), 26))

    def _scroll_page(self, page_name):
        scroll = QScrollArea()
        scroll.setObjectName("pageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page = QWidget()
        page.setObjectName("pageSurface")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 8, 8)
        layout.setSpacing(18)
        scroll.setWidget(page)
        self.stack.addWidget(scroll)
        self.page_widgets[page_name] = scroll
        self.page_surfaces[page_name] = (scroll, scroll.viewport(), page)
        return layout

    def _section_title(self, layout, title, subtitle=None):
        section_icons = {
            "Start production": "workflow",
            "Match workflow": "workflow",
            "Import match footage": "download",
            "Create individual clips": "scissors",
            "Render complete footage": "file-video",
            "Choose thumbnail frames": "scan-search",
            "XbotGO Football Match Production Suite": "info",
            "Appearance": "sun-moon",
            "Application logs": "scroll-text",
        }
        heading_row = QHBoxLayout()
        heading_row.setSpacing(9)
        icon_name = section_icons.get(title)
        if icon_name:
            glyph = QLabel()
            glyph.setFixedSize(27, 27)
            glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            glyph.setPixmap(svg_pixmap(icon_svg(icon_name, color=self.colors["accent"]), 24))
            heading_row.addWidget(glyph)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        heading_row.addWidget(heading, 0, Qt.AlignmentFlag.AlignVCenter)
        if subtitle:
            detail = QLabel(subtitle)
            detail.setObjectName("muted")
            detail.setWordWrap(True)
            detail.setMaximumWidth(760)
            heading_row.addWidget(detail, 1, Qt.AlignmentFlag.AlignVCenter)
        else:
            heading_row.addStretch(1)
        layout.addLayout(heading_row)

    def _action_card(self, layout, title, description, symbol, button_text="Open existing workspace"):
        card = Card(title, description, symbol)
        action = QPushButton(button_text)
        action.setObjectName("secondaryButton")
        action.setIcon(self._navigation_icon("external-link"))
        action.setIconSize(QSize(17, 17))
        action.clicked.connect(self.open_legacy_workspace)
        card.layout().addWidget(action)
        layout.addWidget(card)

    def _build_pages(self):
        # Match Setup is the landing page; the main application sidebar is
        # the only navigation system. This legacy shell links into the existing
        # production workspace while the native V5 window handles production.
        layout = self._scroll_page("Match Setup")
        self._section_title(
            layout,
            "Match production process",
            "Set up the match, download the Falcon recording, create highlights, then render the full match.",
        )
        process = QHBoxLayout()
        for number, title, description, icon_name in (
            ("1", "Match Setup", "Choose Home or Away and enter the opponent.", "workflow"),
            ("2", "Camera Download", "Find and download the recording and sidecar files.", "download"),
            ("3", "Highlight Generation", "Review clips and create Combined Highlights.", "scissors"),
            ("4", "Full Match", "Render the complete match video.", "file-video"),
        ):
            card = Card(f"{number}. {title}", description, icon_name)
            process.addWidget(card, 1)
        layout.addLayout(process)
        start = QPushButton("Start Production Process")
        start.setObjectName("primaryButton")
        start.clicked.connect(self.open_legacy_workspace)
        layout.addWidget(start, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)

        # Individual pages
        descriptions = {
            "Camera Download": ("Import match footage", "Camera discovery, recording downloads and sidecar transfer remain in the existing production workspace."),
            "Highlight Generation": ("Create individual clips", "Marker parsing, track validation, clip windows, FFmpeg encoding and cancellation remain in the existing production workspace."),
            "Full Match Generation": ("Render complete footage", "The existing Full Match exporter retains its FFmpeg, NVENC, audio, intro/outro and quality settings."),
            "Thumbnail Frame Picker": ("Choose thumbnail frames", "Frame selection and thumbnail output remain available through the existing production workspace."),
        }
        for title, (subtitle, detail) in descriptions.items():
            page_layout = self._scroll_page(title)
            self._section_title(page_layout, subtitle, detail)
            self._action_card(page_layout, title, detail, next((x[2] for x in PAGES if x[0] == title), "•"))
            page_layout.addStretch(1)

        # About — product and validation information, not a production action.
        about = self._scroll_page("About")
        about_scroll = self.page_widgets["About"]
        about_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        about.setContentsMargins(0, 0, 0, 0)
        about.setSpacing(10)
        self._section_title(
            about, "XbotGO Football Match Production Suite",
            "A community-built match production application for XbotGo camera workflows."
        )
        about.addWidget(Card(
            "Application version",
            f"V{APP_VERSION} · PySide6 desktop interface. V3.0.3 on main remains the stable production baseline.",
            "info"
        ))
        about.addWidget(Card(
            "Camera validation",
            "XbotGo Falcon is the camera platform used for development and validation. Cameleon compatibility is unverified because that hardware is not available for testing.",
            "download"
        ))
        about.addWidget(Card(
            "Production migration",
            "The Qt interface is being connected to the existing production engine in stages. Until a workflow is migrated, the existing Tkinter workspace remains available as a single shared process.",
            "workflow"
        ))
        about.addStretch(1)

        # Settings
        settings = self._scroll_page("Settings")
        self._section_title(settings, "Appearance", "Choose the interface theme.")
        theme_card = Card("Colour theme", "The preference is saved in the existing suite configuration.", "theme")
        self.theme_card_glyph = theme_card.findChild(QLabel, "cardGlyph")
        combo = QComboBox()
        combo.addItems(["Light", "Dark"])
        combo.setCurrentText(self.theme_name if self.theme_name in ("Light", "Dark") else "Light")
        combo.currentTextChanged.connect(self.set_theme)
        theme_card.layout().addWidget(combo)
        settings.addWidget(theme_card)
        workflow_settings = MatchWorkflowSettingsCard(
            normalise_workflow_preferences(self.config),
            self._save_match_workflow_preferences,
        )
        settings.addWidget(workflow_settings)
        config_card = Card(
            "Existing production settings",
            "Camera, Highlight Generation, Combined Highlights and Full Match export settings remain in the established production workspace while their Qt pages are integrated.",
            "settings",
        )
        config_button = QPushButton("Open existing workspace")
        config_button.setObjectName("secondaryButton")
        config_button.setIcon(self._navigation_icon("external-link"))
        config_button.setIconSize(QSize(17, 17))
        config_button.clicked.connect(self.open_legacy_workspace)
        config_card.layout().addWidget(config_button)
        settings.addWidget(config_card)
        settings.addStretch(1)

        # Logs
        logs = self._scroll_page("Logs")
        self._section_title(logs, "Application logs", "Recent activity from the production engine.")
        log_card = Card("Production log", str(LOG_PATH), "scroll-text")
        self.log_view = QLabel(self._read_log_tail())
        self.log_view.setObjectName("logText")
        self.log_view.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.log_view.setWordWrap(True)
        log_card.layout().addWidget(self.log_view)
        refresh = QPushButton("Refresh logs")
        refresh.setObjectName("secondaryButton")
        refresh.setIcon(self._navigation_icon("refresh-cw"))
        refresh.setIconSize(QSize(17, 17))
        refresh.clicked.connect(lambda: self.log_view.setText(self._read_log_tail()))
        log_card.layout().addWidget(refresh)
        logs.addWidget(log_card)
        logs.addStretch(1)

    def _save_match_workflow_preferences(self, values):
        current = self.config.get("match_workflow", {})
        current = current if isinstance(current, dict) else {}
        merged = dict(self.config)
        merged["match_workflow"] = {**current, **values}
        try:
            write_config(merged)
            self.config = merged
            self.status_label.setText("Match Workflow preferences saved")
        except OSError as exc:
            QMessageBox.warning(self, "Settings not saved", str(exc))

    def _read_log_tail(self):
        try:
            lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join(lines[-120:]) or "No log entries yet."
        except OSError:
            return "The production log will appear here after the production workspace has been run."

    def navigate(self, title):
        page = self.page_widgets.get(title)
        if page is None:
            raise KeyError(f"Unknown application page: {title}")
        self.stack.setCurrentWidget(page)
        desc = next(x[1] for x in PAGES if x[0] == title)
        self.header_title.setText(title)
        self.header_subtitle.setText(desc)
        for name, button in self.nav_buttons.items():
            button.setChecked(name == title)
        self.status_label.setText(f"{title} selected")

    def open_legacy_workspace(self):
        # Keep one legacy production workspace during the Qt migration.
        if self.legacy_process is not None and self.legacy_process.poll() is None:
            QMessageBox.information(
                self, "Production workspace already open",
                "The production workspace is already running.\n\n"
                "Continue in that window. Only one legacy workspace can be "
                "launched from this Qt session."
            )
            self.status_label.setText("Production workspace already open")
            return
        if not LEGACY_ENTRY.is_file():
            QMessageBox.critical(self, "Production workspace unavailable", f"Could not find:\n{LEGACY_ENTRY}")
            return
        try:
            self.legacy_process = subprocess.Popen([sys.executable, str(LEGACY_ENTRY)], cwd=str(APP_DIR))
            self.status_label.setText("Production workspace launched")
        except OSError as exc:
            QMessageBox.critical(self, "Could not launch production workspace", str(exc))

    def set_theme(self, theme):
        self.theme_name = theme
        self.config["ui_theme"] = theme
        try:
            write_config(self.config)
        except OSError as exc:
            QMessageBox.warning(self, "Settings not saved", str(exc))
        self.colors = DARK if theme == "Dark" else LIGHT
        self._apply_theme()

    def _apply_theme(self):
        c = self.colors
        # Re-render all card icons with the active theme accent so Light mode
        # retains contrast; the sidebar remains navy and keeps pale Lucide icons.
        for glyph in self.findChildren(QLabel, "cardGlyph"):
            icon_name = glyph.property("lucideIconName")
            if icon_name in LUCIDE_ICONS:
                icon_size = 30 if icon_name == "sun-moon" else 28
                glyph.setPixmap(svg_pixmap(
                    icon_svg(icon_name, color=c["accent"], stroke_width=2.0),
                    icon_size
                ))
        # Explicitly paint the application canvas. Transparent child widgets are
        # still used for layout, but each top-level surface gets the active theme
        # colour instead of allowing the native window background to show through.
        surface_widgets = [self.app_root, self.content_wrap, self.stack]
        for scroll, viewport, page in self.page_surfaces.values():
            surface_widgets.extend((scroll, viewport, page))
        for widget in surface_widgets:
            if widget is None:
                continue
            palette = widget.palette()
            palette.setColor(QPalette.ColorRole.Window, QColor(c["window"]))
            widget.setPalette(palette)
            widget.setAutoFillBackground(True)
            widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.setStyleSheet(f"""
            QMainWindow {{ background-color: {c['window']}; color: {c['text']}; font-family: 'Segoe UI'; font-size: 10pt; }}
            QWidget {{ background: transparent; color: {c['text']}; font-family: 'Segoe UI'; font-size: 10pt; }}
            QWidget#appRoot, QWidget#contentWrap, QStackedWidget#pageStack,
            QScrollArea#pageScroll, QScrollArea#pageScroll QWidget#qt_scrollarea_viewport,
            QWidget#pageSurface {{ background-color: {c['window']}; }}
            #sidebar {{ background: {c['sidebar']}; }}
            #sidebar QWidget {{ background: transparent; }}
            #brandIcon {{ background: transparent; border: 0; }}
            #brandName {{ background: transparent; border: 0; padding: 0; }}
            #sidebarFooterLogo {{ background: transparent; border: 0; padding: 0; }}
            #brandSub {{ background: transparent; color: #9db1cc; font-size: 6.5pt; letter-spacing: 0.7px; }}
            #brandVersion {{ background: transparent; color: #7f96b5; font-size: 6.5pt; font-weight: 700; letter-spacing: 1px; }}
            #sideSection {{ background: transparent; color: #91a5c0; font-size: 8pt; font-weight: 700; padding: 7px 5px 3px 5px; }}
            QPushButton#navButton {{ background: transparent; color: {c['sidebar_text']}; border: 0; border-radius: 8px; text-align: left; padding: 12px 10px; font-weight: 550; }}
            QPushButton#navButton:hover {{ background: #1b3150; }}
            QPushButton#navButton:checked {{ background: #365879; color: white; font-weight: 700; }}
            #sideFooter {{ color: #91a5c0; font-size: 8pt; border-top: 1px solid #34445b; padding-top: 14px; }}
            #pageTitle {{ font-size: 21pt; font-weight: 700; }}
            #sectionTitle {{ font-size: 15pt; font-weight: 700; }}
            #muted {{ color: {c['muted']}; }}
            #card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 13px; }}
            #cardGlyph {{ background: {c['accent_soft']}; color: {c['accent']}; border-radius: 9px; font-size: 15pt; font-weight: 700; }}
            #cardTitle {{ font-size: 11pt; font-weight: 700; }}
            #noticeCard {{ background: {c['accent_soft']}; border: 1px solid {c['border']}; border-radius: 12px; }}
            QPushButton#primaryButton {{ background: {c['accent']}; color: white; border: 0; border-radius: 8px; padding: 11px 16px; font-weight: 700; }}
            QPushButton#primaryButton:hover {{ background: #376b96; }}
            QPushButton#secondaryButton {{ background: {c['surface_alt']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 9px 13px; font-weight: 600; }}
            QPushButton#secondaryButton:hover {{ border-color: {c['accent']}; background: {c['accent_soft']}; }}
            QComboBox, QLineEdit {{ background: {c['surface_alt']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: 7px; padding: 8px; }}
            QComboBox QAbstractItemView {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; selection-background-color: {c['accent']}; selection-color: white; outline: 0; padding: 4px; }}
            QComboBox QAbstractItemView::item {{ min-height: 28px; padding: 5px 8px; color: {c['text']}; background: {c['surface']}; }}
            QComboBox QAbstractItemView::item:selected {{ color: white; background: {c['accent']}; }}
            #statusBar {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; }}
            #logText {{ font-family: Consolas; font-size: 9pt; }}
            QScrollArea {{ border: none; background: transparent; }}
            QScrollArea QWidget {{ background: transparent; }}
        """)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))
    window = SuiteWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
