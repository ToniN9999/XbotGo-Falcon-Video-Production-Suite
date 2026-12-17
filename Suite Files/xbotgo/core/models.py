"""Typed domain and task models. No Qt or Tkinter types belong here."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class TaskState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class CameraConnection:
    ip_address: str
    verified: bool = True
    device_name: str = "XbotGo Falcon"


@dataclass(frozen=True)
class Recording:
    filename: str
    remote_path: str = ""
    recorded_at: datetime | None = None
    size_bytes: int | None = None
    duration_seconds: float | None = None
    match_name: str | None = None
    local_path: Path | None = None
    is_downloaded: bool = False


@dataclass(frozen=True)
class MarkerEvent:
    marker_id: str
    marker_type: str
    timestamp_seconds: float


@dataclass(frozen=True)
class TrackMatch:
    frame: int
    fps: float
    track_clock: str
    delta_seconds: float


@dataclass(frozen=True)
class ClipJob:
    start_seconds: float
    end_seconds: float
    output_path: Path
    marker_ids: tuple[str, ...] = ()

    @property
    def duration_seconds(self) -> float:
        return max(0.0, self.end_seconds - self.start_seconds)


@dataclass(frozen=True)
class MediaProfile:
    codec: str | None = None
    width: int | None = None
    height: int | None = None
    frame_rate: float | None = None
    duration_seconds: float | None = None
    has_audio: bool = False
    pixel_format: str | None = None


@dataclass(frozen=True)
class ExportRequest:
    source: Path
    target: Path
    settings: dict[str, Any] = field(default_factory=dict)
    overwrite: bool = False


@dataclass(frozen=True)
class ExportResult:
    output_video: Path
    thumbnail: Path | None = None
    duration_seconds: float | None = None
    verified: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TaskProgress:
    fraction: float | None
    stage: str
    message: str = ""
    elapsed_seconds: float | None = None
    remaining_seconds: float | None = None


@dataclass(frozen=True)
class TaskSnapshot:
    task_id: str
    operation: str
    state: TaskState
    progress: TaskProgress | None = None
    result: Any = None
    error: str | None = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    resource_key: str | None = None
