"""Local rotating log configuration and logger access."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class LoggingManager:
    def __init__(self, log_directory: str | Path, filename: str = "football_suite.log") -> None:
        self.log_directory = Path(log_directory)
        self.log_path = self.log_directory / filename
        self.logger = logging.getLogger("xbotgo")

    def configure(self) -> logging.Logger:
        self.log_directory.mkdir(parents=True, exist_ok=True)
        for handler in list(self.logger.handlers):
            self.logger.removeHandler(handler)
            handler.close()
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        handler = RotatingFileHandler(
            self.log_path, maxBytes=5 * 1024 * 1024, backupCount=4, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)-24s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        self.logger.addHandler(handler)
        return self.logger

    def get_logger(self, name: str | None = None) -> logging.Logger:
        return logging.getLogger("xbotgo" if not name else f"xbotgo.{name}")

    def close(self) -> None:
        """Flush and close this application's file handlers.

        Windows does not allow a temporary log directory to be removed while
        its RotatingFileHandler still holds the file open.
        """
        for handler in list(self.logger.handlers):
            self.logger.removeHandler(handler)
            try:
                handler.flush()
            finally:
                handler.close()
