"""Shared theme-aware dialogs for all native Qt application pages."""
from __future__ import annotations

from PySide6.QtCore import Qt, QByteArray
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QInputDialog,
    QWidget,
)

from lucide_icons import icon_svg


def _find_theme_source(parent: QWidget | None) -> QWidget | None:
    current = parent
    while current is not None:
        if hasattr(current, "colors"):
            return current
        current = current.parentWidget()
    return None


def dialog_colors(parent: QWidget | None) -> dict[str, str]:
    source = _find_theme_source(parent)
    if source is not None:
        return dict(source.colors)
    return {
        "window": "#111827",
        "surface": "#1b2638",
        "surface_alt": "#202e43",
        "text": "#edf2f8",
        "muted": "#a5b4c8",
        "border": "#34445b",
        "accent": "#78a9d4",
        "accent_soft": "#263d56",
    }


def dialog_stylesheet(colors: dict[str, str]) -> str:
    return f"""
        QDialog, QInputDialog {{
            background-color: {colors["surface"]};
            color: {colors["text"]};
            font-family: 'Segoe UI';
            font-size: 10pt;
        }}
        QLabel {{
            background: transparent;
            color: {colors["text"]};
        }}
        QLabel#muted {{
            color: {colors["muted"]};
        }}
        QLabel#dialogGlyph {{
            background: {colors["accent_soft"]};
            border-radius: 9px;
        }}
        QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox {{
            background: {colors["surface_alt"]};
            color: {colors["text"]};
            border: 1px solid {colors["border"]};
            border-radius: 7px;
            padding: 7px;
            selection-background-color: {colors["accent"]};
            selection-color: white;
        }}
        QTableWidget {{
            background: {colors["surface_alt"]};
            color: {colors["text"]};
            border: 1px solid {colors["border"]};
            border-radius: 7px;
            gridline-color: {colors["border"]};
            alternate-background-color: {colors["surface"]};
            selection-background-color: {colors["accent_soft"]};
            selection-color: {colors["text"]};
        }}
        QHeaderView::section {{
            background: {colors["surface_alt"]};
            color: {colors["text"]};
            border: 0;
            border-bottom: 1px solid {colors["border"]};
            padding: 7px;
            font-weight: 700;
        }}
        QPushButton {{
            background: {colors["surface_alt"]};
            color: {colors["text"]};
            border: 1px solid {colors["border"]};
            border-radius: 8px;
            padding: 5px 10px;
            min-height: 28px;
            max-height: 36px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            border-color: {colors["accent"]};
            background: {colors["accent_soft"]};
        }}
        QPushButton:disabled {{
            color: {colors["muted"]};
        }}
        QPushButton#primaryButton {{
            border-color: {colors["accent"]};
            background: {colors["accent_soft"]};
        }}
        QScrollBar:vertical {{
            width: 10px;
            margin: 3px 2px 3px 6px;
            background: {colors["surface"]};
        }}
        QScrollBar::handle:vertical {{
            background: {colors["border"]};
            min-height: 24px;
            border-radius: 4px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
    """


def apply_dialog_theme(dialog: QWidget, parent: QWidget | None = None) -> dict[str, str]:
    colors = dialog_colors(parent or dialog)
    dialog.setStyleSheet(dialog_stylesheet(colors))
    dialog.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    return colors

def play_dialog_alert(kind: str = "success") -> None:
    """Play the system alert for completion and attention-required dialogs."""
    if str(kind).casefold() not in {"success", "warning", "error"}:
        return
    if QApplication.instance() is not None:
        QApplication.beep()



def _icon_pixmap(name: str, color: str, size: int = 30) -> QPixmap:
    svg = icon_svg(name, color=color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


class ThemedMessageDialog(QDialog):
    """A compact message/question dialog rendered with the active app theme."""

    def __init__(
        self,
        parent: QWidget | None,
        title: str,
        message: str,
        *,
        kind: str = "info",
        accept_text: str = "OK",
        reject_text: str | None = None,
        wide: bool = False,
    ) -> None:
        super().__init__(parent)
        play_dialog_alert(kind)
        self.setWindowTitle(title)
        self.setModal(True)
        colors = apply_dialog_theme(self, parent)
        self.setMinimumWidth(640 if wide else 430)
        self.setMaximumWidth(900 if wide else 720)

        glyph_name = {
            "info": "info",
            "success": "circle-check",
            "warning": "triangle-alert",
            "error": "circle-x",
            "question": "circle-help",
        }.get(kind, "info")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(18)

        message_row = QHBoxLayout()
        message_row.setSpacing(14)
        glyph = QLabel()
        glyph.setObjectName("dialogGlyph")
        glyph.setFixedSize(44, 44)
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glyph.setPixmap(_icon_pixmap(glyph_name, colors["accent"], 26))
        message_row.addWidget(glyph, 0, Qt.AlignmentFlag.AlignTop)

        message_label = QLabel(message)
        message_label.setWordWrap(True)
        message_label.setMinimumWidth(330)
        message_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        message_row.addWidget(message_label, 1)
        layout.addLayout(message_row)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        if reject_text:
            reject = QPushButton(reject_text)
            reject.setObjectName("secondaryButton")
            reject.clicked.connect(self.reject)
            buttons.addWidget(reject)
            reject.setDefault(True)
        accept = QPushButton(accept_text)
        accept.setObjectName("primaryButton")
        accept.clicked.connect(self.accept)
        buttons.addWidget(accept)
        layout.addLayout(buttons)
        self.adjustSize()


def show_themed_message(
    parent: QWidget,
    title: str,
    message: str,
    *,
    kind: str = "info",
    wide: bool = False,
) -> None:
    ThemedMessageDialog(parent, title, message, kind=kind, wide=wide).exec()


def ask_themed_question(
    parent: QWidget,
    title: str,
    message: str,
    *,
    accept_text: str = "Yes",
    reject_text: str = "Cancel",
    kind: str = "question",
) -> bool:
    dialog = ThemedMessageDialog(
        parent,
        title,
        message,
        kind=kind,
        accept_text=accept_text,
        reject_text=reject_text,
    )
    return dialog.exec() == QDialog.DialogCode.Accepted


def show_themed_action_dialog(
    parent: QWidget,
    title: str,
    message: str,
    *,
    accept_text: str = "OK",
    reject_text: str | None = None,
    kind: str = "info",
) -> bool:
    dialog = ThemedMessageDialog(
        parent,
        title,
        message,
        kind=kind,
        accept_text=accept_text,
        reject_text=reject_text,
    )
    return dialog.exec() == QDialog.DialogCode.Accepted


def get_themed_text(
    parent: QWidget,
    title: str,
    label: str,
    *,
    text: str = "",
) -> tuple[str, bool]:
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(label)
    dialog.setTextValue(text)
    dialog.setInputMode(QInputDialog.InputMode.TextInput)
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    apply_dialog_theme(dialog, parent)
    dialog.setMinimumWidth(460)
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    return dialog.textValue(), accepted
