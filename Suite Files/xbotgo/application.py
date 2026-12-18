"""Native Qt application entry point."""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Sequence
from threading import Lock

from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from xbotgo import APP_NAME
from xbotgo.bootstrap import build_services
from xbotgo.ui.main_window import SuiteWindow


class _LogStream:
    """Redirect Python stdout/stderr into the application log instead of PowerShell."""

    def __init__(self, logger, level: int) -> None:
        self.logger = logger
        self.level = level
        self._buffer = ""
        self._lock = Lock()

    def write(self, value: str) -> int:
        text = str(value)
        with self._lock:
            self._buffer += text
            while "\n" in self._buffer:
                line, self._buffer = self._buffer.split("\n", 1)
                if line.strip():
                    self.logger.log(self.level, line.rstrip())
        return len(text)
    def flush(self) -> None:
        with self._lock:
            if self._buffer.strip():
                self.logger.log(self.level, self._buffer.rstrip())
            self._buffer = ""

    def isatty(self) -> bool:
        return False

    @property
    def encoding(self) -> str:
        return "utf-8"


def run(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv if argv is None else argv)
    app = QApplication(arguments)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))

    app_directory = Path(__file__).resolve().parents[1]
    services = build_services(app_directory)
    application_logger = services.logging.get_logger("application")
    original_stdout, original_stderr = sys.stdout, sys.stderr
    sys.stdout = _LogStream(application_logger, logging.INFO)
    sys.stderr = _LogStream(application_logger, logging.ERROR)

    def qt_message_handler(mode, context, message) -> None:
        """Route Qt's native multimedia/FFmpeg diagnostics into the app log."""
        levels = {
            QtMsgType.QtDebugMsg: logging.DEBUG,
            QtMsgType.QtInfoMsg: logging.INFO,
            QtMsgType.QtWarningMsg: logging.WARNING,
            QtMsgType.QtCriticalMsg: logging.ERROR,
            QtMsgType.QtFatalMsg: logging.CRITICAL,
        }
        category = getattr(context, "category", "") or "qt"
        application_logger.getChild(str(category)).log(
            levels.get(mode, logging.INFO), str(message)
        )

    original_qt_handler = qInstallMessageHandler(qt_message_handler)

    def restore_console_streams() -> None:
        sys.stdout.flush()
        sys.stderr.flush()
        sys.stdout, sys.stderr = original_stdout, original_stderr
        qInstallMessageHandler(original_qt_handler)

    app.aboutToQuit.connect(restore_console_streams)
    application_logger.info("Starting native Qt interface.")
    window = SuiteWindow(
        services.config,
        services.logging,
        services.app_directory,
        camera_service=services.camera,
        marker_service=services.markers,
        clip_service=services.clips,
        combined_highlights_service=services.combined_highlights,
        full_match_service=services.full_match,
        thumbnail_service=services.thumbnail,
        task_manager=services.tasks,
    )
    app.aboutToQuit.connect(services.tasks.cancel_all)
    app.aboutToQuit.connect(services.logging.close)
    # Open maximised on the available desktop; keep the normal Windows title bar.
    window.showMaximized()
    return app.exec()
