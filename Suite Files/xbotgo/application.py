"""Native Qt application entry point."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from xbotgo import APP_NAME
from xbotgo.bootstrap import build_services
from xbotgo.ui.main_window import SuiteWindow


def run(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv if argv is None else argv)
    app = QApplication(arguments)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))

    app_directory = Path(__file__).resolve().parents[1]
    services = build_services(app_directory)
    services.logging.get_logger("application").info("Starting native Qt interface.")
    window = SuiteWindow(
        services.config,
        services.logging,
        services.app_directory,
        camera_service=services.camera,
        marker_service=services.markers,
        clip_service=services.clips,
        combined_highlights_service=services.combined_highlights,
        task_manager=services.tasks,
    )
    app.aboutToQuit.connect(services.tasks.cancel_all)
    app.aboutToQuit.connect(services.logging.close)
    # Open maximised on the available desktop; keep the normal Windows title bar.
    window.showMaximized()
    return app.exec()
