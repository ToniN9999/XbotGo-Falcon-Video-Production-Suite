#!/usr/bin/env python3
"""XbotGO Football Match Production Suite — PySide6 desktop interface."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QIcon, QPixmap, QPainter, QColor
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
APP_NAME = "XbotGO Football Match Production Suite"
APP_VERSION = "4.1.2"

PAGES = [
    ("Match Workflow", "Production dashboard", "workflow"),
    ("Camera Download", "Import match footage", "download"),
    ("Highlight Generation", "Create individual clips", "highlights"),
    ("Full Match Generation", "Render complete footage", "full_match"),
    ("Thumbnail Frame Picker", "Choose thumbnail frames", "thumbnail"),
    ("Settings", "Application preferences", "settings"),
    ("Logs", "Diagnostics and activity", "logs"),
    ("About", "Product information and support", "about"),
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
        glyph = QLabel(symbol)
        glyph.setObjectName("cardGlyph")
        glyph.setFixedSize(34, 34)
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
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
        self.legacy_processes = []
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1050, 700)
        self.resize(1440, 900)
        self._build_shell()
        self._build_pages()
        self._apply_theme()
        self.navigate("Match Workflow")

    def _build_shell(self):
        root = QWidget()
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
        logo = QLabel("▣")
        logo.setObjectName("brandIcon")
        logo.setFixedSize(40, 40)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_text = QVBoxLayout()
        name = QLabel("XbotGO")
        name.setObjectName("brandName")
        sub = QLabel("FOOTBALL MATCH PRODUCTION\nSUITE")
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
                button.setIconSize(QSize(17, 17))
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setCheckable(True)
                button.clicked.connect(lambda checked=False, page=title: self.navigate(page))
                self.nav_buttons[title] = button
                side.addWidget(button)
            side.addSpacing(16)
        side.addStretch(1)
        root_layout.addWidget(self.sidebar)

        content_wrap = QWidget()
        content_layout = QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(30, 24, 30, 22)
        content_layout.setSpacing(18)
        self.header_title = QLabel()
        self.header_title.setObjectName("pageTitle")
        self.header_subtitle = QLabel()
        self.header_subtitle.setObjectName("muted")
        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        title_stack.setSpacing(4)
        title_stack.addWidget(self.header_title)
        title_stack.addWidget(self.header_subtitle)
        header.addLayout(title_stack, 1)
        self.workspace_button = QPushButton("Open existing production workspace  ↗")
        self.workspace_button.setObjectName("primaryButton")
        self.workspace_button.clicked.connect(self.open_legacy_workspace)
        header.addWidget(self.workspace_button)
        content_layout.addLayout(header)

        self.stack = QStackedWidget()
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
        icon_map = {
            "workflow": QStyle.StandardPixmap.SP_DirHomeIcon,
            "download": QStyle.StandardPixmap.SP_DriveNetIcon,
            "highlights": QStyle.StandardPixmap.SP_MediaPlay,
            "full_match": QStyle.StandardPixmap.SP_MediaSeekForward,
            "thumbnail": QStyle.StandardPixmap.SP_FileIcon,
            "settings": QStyle.StandardPixmap.SP_FileDialogDetailedView,
            "logs": QStyle.StandardPixmap.SP_FileDialogContentsView,
            "about": QStyle.StandardPixmap.SP_MessageBoxInformation,
        }
        source_icon = self.style().standardIcon(icon_map[key])
        pixmap = source_icon.pixmap(QSize(20, 20))
        painter = QPainter(pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), QColor("#dbe5f5"))
        painter.end()
        return QIcon(pixmap)

    def _scroll_page(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 8, 8)
        layout.setSpacing(18)
        scroll.setWidget(page)
        self.stack.addWidget(scroll)
        return layout

    def _section_title(self, layout, title, subtitle=None):
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        if subtitle:
            detail = QLabel(subtitle)
            detail.setObjectName("muted")
            detail.setWordWrap(True)
            layout.addWidget(detail)

    def _action_card(self, layout, title, description, symbol, button_text="Open existing workspace"):
        card = Card(title, description, symbol)
        action = QPushButton(button_text)
        action.setObjectName("secondaryButton")
        action.clicked.connect(self.open_legacy_workspace)
        card.layout().addWidget(action)
        layout.addWidget(card)

    def _build_pages(self):
        # Dashboard
        layout = self._scroll_page()
        self._section_title(layout, "Start production", "Your match production tools in one place.")
        cards = QHBoxLayout()
        cards.setSpacing(14)
        for title, desc, glyph in [
            ("Camera Download", "Connect to an XbotGo camera and import recordings and sidecar files.", "⇩"),
            ("Highlight Generation", "Review markers and generate individual highlight clips.", "▤"),
            ("Full Match Generation", "Export the complete match with the configured profile.", "▣"),
        ]:
            card = Card(title, desc, glyph)
            button = QPushButton("Open existing workspace  →")
            button.setObjectName("secondaryButton")
            button.clicked.connect(self.open_legacy_workspace)
            card.layout().addWidget(button)
            cards.addWidget(card, 1)
        layout.addLayout(cards)
        self._section_title(layout, "Match workflow", "Follow the existing production sequence without changing how exports are made.")
        flow = QHBoxLayout()
        flow.setSpacing(12)
        for number, title, desc in [
            ("01", "Recording & markers", "Select footage and review marker data."),
            ("02", "Combined highlights", "Generate clips and assemble the highlight reel."),
            ("03", "Full match", "Optionally render the complete recording."),
        ]:
            card = Card(title, desc, number)
            flow.addWidget(card, 1)
        layout.addLayout(flow)
        note = QFrame()
        note.setObjectName("noticeCard")
        note_layout = QVBoxLayout(note)
        note_layout.setContentsMargins(18, 14, 18, 14)
        note_title = QLabel("Production engine compatibility")
        note_title.setObjectName("cardTitle")
        note_body = QLabel("The Qt interface is being migrated onto the established production engine. Until each workflow is integrated, use the single existing production workspace. Falcon is the current validation camera; Cameleon compatibility is unverified.")
        note_body.setObjectName("muted")
        note_body.setWordWrap(True)
        note_layout.addWidget(note_title)
        note_layout.addWidget(note_body)
        layout.addWidget(note)
        layout.addStretch(1)

        # Individual pages
        descriptions = {
            "Camera Download": ("Import match footage", "Camera discovery, recording downloads and sidecar transfer remain in the existing production workspace."),
            "Highlight Generation": ("Create individual clips", "Marker parsing, track validation, clip windows, FFmpeg encoding and cancellation remain in the existing production workspace."),
            "Full Match Generation": ("Render complete footage", "The existing Full Match exporter retains its FFmpeg, NVENC, audio, intro/outro and quality settings."),
            "Thumbnail Frame Picker": ("Choose thumbnail frames", "Frame selection and thumbnail output remain available through the existing production workspace."),
        }
        for title, (subtitle, detail) in descriptions.items():
            page_layout = self._scroll_page()
            self._section_title(page_layout, subtitle, detail)
            self._action_card(page_layout, title, detail, next((x[2] for x in PAGES if x[0] == title), "•"))
            page_layout.addStretch(1)

        # About — product and validation information, not a production action.
        about = self._scroll_page()
        self._section_title(
            about, "XbotGO Football Match Production Suite",
            "A community-built match production application for XbotGo camera workflows."
        )
        about.addWidget(Card(
            "Application version",
            f"V{APP_VERSION} · PySide6 desktop interface. V3.0.3 on main remains the stable production baseline.",
            "ⓘ"
        ))
        about.addWidget(Card(
            "Camera validation",
            "XbotGo Falcon is the camera platform used for development and validation. Cameleon compatibility is unverified because that hardware is not available for testing.",
            "◉"
        ))
        about.addWidget(Card(
            "Production migration",
            "The Qt interface is being connected to the existing production engine in stages. Until a workflow is migrated, the existing Tkinter workspace remains available as a single shared process.",
            "⚙"
        ))
        about.addStretch(1)

        # Settings
        settings = self._scroll_page()
        self._section_title(settings, "Appearance", "Choose the interface theme.")
        theme_card = Card("Colour theme", "The preference is saved in the existing suite configuration.", "◐")
        combo = QComboBox()
        combo.addItems(["Light", "Dark"])
        combo.setCurrentText(self.theme_name if self.theme_name in ("Light", "Dark") else "Light")
        combo.currentTextChanged.connect(self.set_theme)
        theme_card.layout().addWidget(combo)
        settings.addWidget(theme_card)
        config_card = Card("Production settings", "All existing camera, highlight, Combined Highlights and Full Match settings remain managed by the established production application.", "⚙")
        config_button = QPushButton("Open production settings")
        config_button.setObjectName("secondaryButton")
        config_button.clicked.connect(self.open_legacy_workspace)
        config_card.layout().addWidget(config_button)
        settings.addWidget(config_card)
        settings.addStretch(1)

        # Logs
        logs = self._scroll_page()
        self._section_title(logs, "Application logs", "Recent activity from the production engine.")
        log_card = Card("Production log", str(LOG_PATH), "≡")
        self.log_view = QLabel(self._read_log_tail())
        self.log_view.setObjectName("logText")
        self.log_view.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.log_view.setWordWrap(True)
        log_card.layout().addWidget(self.log_view)
        refresh = QPushButton("Refresh logs")
        refresh.setObjectName("secondaryButton")
        refresh.clicked.connect(lambda: self.log_view.setText(self._read_log_tail()))
        log_card.layout().addWidget(refresh)
        logs.addWidget(log_card)
        logs.addStretch(1)

    def _read_log_tail(self):
        try:
            lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join(lines[-120:]) or "No log entries yet."
        except OSError:
            return "The production log will appear here after the production workspace has been run."

    def navigate(self, title):
        page_indices = {
            "Match Workflow": 0, "Camera Download": 1, "Highlight Generation": 2,
            "Full Match Generation": 3, "Thumbnail Frame Picker": 4,
            "About": 5, "Settings": 6, "Logs": 7,
        }
        self.stack.setCurrentIndex(page_indices[title])
        desc = next(x[1] for x in PAGES if x[0] == title)
        self.header_title.setText(title)
        self.header_subtitle.setText(desc)
        for name, button in self.nav_buttons.items():
            button.setChecked(name == title)
        self.status_label.setText(f"{title} selected")

    def open_legacy_workspace(self):
        # Transitional compatibility: allow multiple legacy workspaces when
        # explicitly requested. Native Qt pages will replace this hand-off.
        if not LEGACY_ENTRY.is_file():
            QMessageBox.critical(self, "Production workspace unavailable", f"Could not find:\n{LEGACY_ENTRY}")
            return
        try:
            process = subprocess.Popen([sys.executable, str(LEGACY_ENTRY)], cwd=str(APP_DIR))
            self.legacy_processes.append(process)
            self.status_label.setText("New legacy production workspace launched")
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
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {c['window']}; color: {c['text']}; font-family: 'Segoe UI'; font-size: 10pt; }}
            #sidebar {{ background: {c['sidebar']}; }}
            #sidebar QWidget {{ background: transparent; }}
            #brandIcon {{ background: #294766; color: white; border-radius: 10px; font-size: 19pt; font-weight: 700; }}
            #brandName {{ color: white; font-size: 15pt; font-weight: 750; letter-spacing: 1px; }}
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
