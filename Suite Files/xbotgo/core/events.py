"""Application-level progress and log event contracts."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .models import TaskProgress


@dataclass(frozen=True)
class ProgressEvent:
    task_id: str
    progress: TaskProgress


@dataclass(frozen=True)
class LogEvent:
    task_id: str
    level: str
    message: str


@dataclass(frozen=True)
class TaskResultEvent:
    task_id: str
    result: Any = None
    error: str | None = None
