"""Protocols used to keep services independent of the Qt presentation layer."""
from __future__ import annotations

from typing import Protocol

from .cancellation import CancellationToken


class ProgressReporter(Protocol):
    def progress(
        self,
        fraction: float | None,
        stage: str,
        message: str = "",
        elapsed_seconds: float | None = None,
        remaining_seconds: float | None = None,
    ) -> None: ...

    def log(self, level: str, message: str) -> None: ...


class CancellableOperation(Protocol):
    def __call__(self, cancel: CancellationToken, report: ProgressReporter) -> object: ...
