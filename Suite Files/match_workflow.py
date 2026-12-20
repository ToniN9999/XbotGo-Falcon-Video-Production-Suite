"""V5 guided Match Workflow UI foundation and independent preferences.

This module deliberately contains presentation and preference handling only.
Production actions will be connected to existing services in later steps.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

WORKFLOW_DEFAULTS = {
    "camera_selection": "choose",
    "highlight_creation": "direct",
    "highlight_review_layout": "list",
    "combined_highlights": "ask",
    "full_match": "manual",
}

WORKFLOW_CHOICES = {
    "camera_selection": {
        "latest": "Automatically select latest recording on Falcon",
        "choose": "Let me choose from all camera recordings",
    },
    "highlight_creation": {
        "direct": "Generate highlights directly from markers",
        "review": "Review proposed highlights before generation",
    },
    "highlight_review_layout": {
        "individual": "Individual review",
        "list": "List review",
    },
    "combined_highlights": {
        "ask": "Ask me before creating Combined Highlights",
        "automatic": "Create Combined Highlights automatically",
    },
    "full_match": {
        "automatic": "Automatically create Full Match after Highlights",
        "manual": "Leave Full Match as a separate manual action",
    },
}

STAGES = [
    ("setup", "Match setup", "Enter the match name and select the Home or Away profile."),
    ("camera", "Camera recording", "Connect to the Falcon and select a recording stored on the camera."),
    ("download", "Download & validate", "Download the MP4 and its sidecar data, then validate the recording and marker data."),
    ("highlights", "Highlight preparation", "Prepare clips from markers, using the configured review mode if enabled."),
    ("combined", "Combined Highlights", "Create the combined highlight video when requested."),
    ("full", "Full Match", "Create the full match manually or automatically according to your settings."),
]


def normalise_workflow_preferences(existing):
    """Return a complete, validated copy without discarding unrelated config."""
    config = dict(existing) if isinstance(existing, dict) else {}
    saved = config.get("match_workflow", {})
    saved = saved if isinstance(saved, dict) else {}
    values = {}
    for key, choices in WORKFLOW_CHOICES.items():
        value = saved.get(key, WORKFLOW_DEFAULTS[key])
        values[key] = value if value in choices else WORKFLOW_DEFAULTS[key]
    config["match_workflow"] = values
    return config


class MatchWorkflowSettingsCard(QFrame):
    """Persistent, independent Match Workflow preferences."""

    def __init__(self, config, save_callback, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self._save_callback = save_callback
        saved = config.get("match_workflow", {})
        saved = saved if isinstance(saved, dict) else {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        title = QLabel("Match Workflow")
        title.setObjectName("cardTitle")
        description = QLabel(
            "Choose how the guided workflow handles camera selection and production. "
            "Each preference is independent."
        )
        description.setObjectName("muted")
        description.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(description)
        self.controls = {}
        labels = [
            ("camera_selection", "Camera recording"),
            ("highlight_creation", "Highlight creation"),
            ("highlight_review_layout", "Highlight review layout"),
            ("combined_highlights", "Combined Highlights"),
            ("full_match", "Full Match"),
        ]
        for key, label_text in labels:
            row = QHBoxLayout()
            label = QLabel(label_text)
            label.setMinimumWidth(190)
            combo = QComboBox()
            for value, text in WORKFLOW_CHOICES[key].items():
                combo.addItem(text, value)
            current = saved.get(key, WORKFLOW_DEFAULTS[key])
            index = combo.findData(current)
            combo.setCurrentIndex(index if index >= 0 else combo.findData(WORKFLOW_DEFAULTS[key]))
            combo.currentIndexChanged.connect(self._save)
            row.addWidget(label)
            row.addWidget(combo, 1)
            layout.addLayout(row)
            self.controls[key] = combo
        self.status = QLabel("Changes are saved automatically.")
        self.status.setObjectName("muted")
        layout.addWidget(self.status)

    def values(self):
        return {key: combo.currentData() for key, combo in self.controls.items()}

    def _save(self, *_):
        self._save_callback(self.values())


class MatchWorkflowPage(QWidget):
    """Guided stage navigation shell; service actions are intentionally staged."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("workflowPage")
        self.selected_stage = "setup"
        self.stage_buttons = {}
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        stage_panel = QFrame()
        stage_panel.setObjectName("card")
        stage_layout = QVBoxLayout(stage_panel)
        stage_layout.setContentsMargins(14, 16, 14, 16)
        stage_layout.setSpacing(7)
        heading = QLabel("MATCH STAGES")
        heading.setObjectName("muted")
        stage_layout.addWidget(heading)
        for key, name, _description in STAGES:
            button = QPushButton(name)
            button.setObjectName("workflowStageButton")
            button.setCheckable(True)
            button.setMinimumHeight(42)
            button.clicked.connect(lambda checked=False, stage=key: self.select_stage(stage))
            self.stage_buttons[key] = button
            stage_layout.addWidget(button)
        stage_layout.addStretch(1)
        stage_panel.setMinimumWidth(220)
        stage_panel.setMaximumWidth(270)
        root.addWidget(stage_panel)

        self.detail_panel = QFrame()
        self.detail_panel.setObjectName("card")
        self.detail_layout = QVBoxLayout(self.detail_panel)
        self.detail_layout.setContentsMargins(22, 20, 22, 20)
        self.detail_layout.setSpacing(14)
        root.addWidget(self.detail_panel, 1)
        self.select_stage("setup")

    def select_stage(self, key):
        stage = next((item for item in STAGES if item[0] == key), None)
        if stage is None:
            raise KeyError(f"Unknown Match Workflow stage: {key}")
        self.selected_stage = key
        for stage_key, button in self.stage_buttons.items():
            button.setChecked(stage_key == key)
        while self.detail_layout.count():
            item = self.detail_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        _key, title, description = stage
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        detail = QLabel(description)
        detail.setObjectName("muted")
        detail.setWordWrap(True)
        self.detail_layout.addWidget(heading)
        self.detail_layout.addWidget(detail)

        if key == "setup":
            self.match_name = QLineEdit()
            self.match_name.setPlaceholderText("Enter match name")
            self.detail_layout.addWidget(QLabel("Match name"))
            self.detail_layout.addWidget(self.match_name)
            self.venue_buttons = {}
            venue_row = QHBoxLayout()
            venue_row.addWidget(QLabel("Profile"))
            for venue in ("Home", "Away"):
                button = QPushButton(venue)
                button.setCheckable(True)
                button.setObjectName("workflowStageButton")
                button.clicked.connect(lambda checked=False, selected=venue: self._select_venue(selected))
                self.venue_buttons[venue] = button
                venue_row.addWidget(button)
            self.detail_layout.addLayout(venue_row)
            self._select_venue("Home")
        else:
            note = QLabel("This stage will be connected to the existing production service in a later V5.1.0 development step.")
            note.setObjectName("muted")
            note.setWordWrap(True)
            note.setProperty("workflowPlaceholder", True)
            self.detail_layout.addWidget(note)

        self.detail_layout.addStretch(1)

    def _select_venue(self, venue):
        for name, button in self.venue_buttons.items():
            button.setChecked(name == venue)
        self.selected_venue = venue
