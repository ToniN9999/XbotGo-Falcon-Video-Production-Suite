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
    day: str = ""
    match_id: int | None = None
    sidecar_files: tuple[str, ...] = ()


@dataclass(frozen=True)
class TrackMatch:
    frame: int
    fps: float
    track_clock: str
    delta_seconds: float


@dataclass(frozen=True)
class MarkerEvent:
    marker_id: str
    marker_type: str
    timestamp_seconds: float
    track_match: TrackMatch | None = None


@dataclass(frozen=True)
class MarkerReviewResult:
    source_video: Path
    duration_seconds: float
    marker_file: Path
    track_file: Path
    edits_file: Path
    using_edited_markers: bool
    markers: tuple[MarkerEvent, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class ClipPlan:
    source_video: Path
    output_directory: Path
    duration_seconds: float
    source_marker_count: int
    merged_marker_count: int
    jobs: tuple["ClipJob", ...]


@dataclass(frozen=True)
class ClipGenerationResult:
    output_directory: Path
    manifest_path: Path
    clip_count: int
    source_marker_count: int
    merged_marker_count: int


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
class CombinedWorkflowPlan:
    """Marker review and clip plan prepared before a combined export starts."""
    review: MarkerReviewResult
    plan: ClipPlan


@dataclass(frozen=True)
class FullMatchPreflight:
    """Validated source and selected profile ready for Full Match export."""
    source_video: Path
    venue: str
    duration_seconds: float
    total_duration_seconds: float
    width: int
    height: int
    frame_rate: float
    video_codec: str
    has_audio: bool
    graphics: tuple[Path, ...] = ()
    settings: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FullMatchExportResult:
    """Verified Full Match MP4 and its companion thumbnail."""
    output_video: Path
    thumbnail: Path
    duration_seconds: float
    width: int
    height: int
    frame_rate: float
    video_codec: str


@dataclass(frozen=True)
class CombinedWorkflowResult:
    review: MarkerReviewResult
    plan: ClipPlan
    export: ExportResult
    generated_clips: bool


@dataclass(frozen=True)
class TaskProgress:
    fraction: float | None
    stage: str
    message: str = ""
    elapsed_seconds: float | None = None
    remaining_seconds: float | None = None
    overall_fraction: float | None = None
    current_elapsed_seconds: float | None = None
    current_remaining_seconds: float | None = None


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


@dataclass(frozen=True)
class CameraSearchResult:
    camera: CameraConnection | None
    recordings: tuple[Recording, ...] = ()
    searched_days: tuple[str, ...] = ()


@dataclass(frozen=True)
class DownloadItemResult:
    filename: str
    status: str
    error: str | None = None


@dataclass(frozen=True)
class DownloadBatchResult:
    destination: Path
    items: tuple[DownloadItemResult, ...]

    @property
    def succeeded_count(self) -> int:
        return sum(item.status in ("downloaded", "already_present") for item in self.items)

    @property
    def failed_count(self) -> int:
        return sum(item.status == "failed" for item in self.items)

    @property
    def downloaded_files(self) -> tuple[Path, ...]:
        return tuple(
            self.destination / item.filename
            for item in self.items
            if item.status == "downloaded"
        )
