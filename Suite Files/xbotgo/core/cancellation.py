"""Cooperative cancellation primitives shared by services and workers."""
from __future__ import annotations

from threading import Event

from .errors import TaskCancelled


class CancellationToken:
    """Thread-safe cancellation token backed by :class:`threading.Event`.

    Operations should check the token between network requests, files and
    subprocess stages. Python threads are never forcibly terminated.
    """

    def __init__(self) -> None:
        self._event = Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self.is_cancelled:
            raise TaskCancelled("Operation cancelled.")
