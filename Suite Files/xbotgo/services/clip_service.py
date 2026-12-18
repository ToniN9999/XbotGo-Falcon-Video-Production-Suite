"""Highlight clip planning and generation using the established Falcon engine."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import falcon_highlights as highlights_engine

from xbotgo.core.errors import TaskCancelled, ValidationError
from xbotgo.core.models import (
    ClipGenerationResult,
    ClipJob,
    ClipPlan,
    MarkerReviewResult,
)


class ClipService:
    """Build marker-based clip plans and run individual clip exports."""

    def __init__(
        self,
        config_path: str | Path,
        media_tools,
        logger: logging.Logger | None = None,
        engine=None,
    ) -> None:
        self.config_path = Path(config_path).expanduser().resolve()
        self.media_tools = media_tools
        self.logger = logger or logging.getLogger("xbotgo.clips")
        self.engine = engine or highlights_engine

    def plan(
        self,
        review: MarkerReviewResult,
        settings: dict[str, Any] | None = None,
    ) -> ClipPlan:
        try:
            config = self.engine.load_config(self.config_path)
        except self.engine.FalconHighlightsError as exc:
            raise ValidationError(str(exc)) from exc
        if settings:
            config.update(settings)
        self._validate_settings(config)

        raw_events = [
            {
                "marker_index": int(marker.marker_id),
                "type": marker.marker_type,
                "time_seconds": marker.timestamp_seconds,
            }
            for marker in review.markers
        ]
        raw_jobs = self.engine.build_clip_jobs(
            review.source_video,
            raw_events,
            review.duration_seconds,
            config,
            log=lambda message: self.logger.warning("%s", message),
        )
        output_setting = Path(str(config.get("output_folder", "Highlights Clips"))).expanduser()
        output_directory = (
            output_setting if output_setting.is_absolute()
            else review.source_video.parent / output_setting
        ).resolve()
        jobs = tuple(
            ClipJob(
                start_seconds=float(item["clip_start_seconds"]),
                end_seconds=float(item["clip_end_seconds"]),
                output_path=output_directory / str(item["output_name"]),
                marker_ids=tuple(str(value) for value in item.get("merged_marker_indices", ())),
            )
            for item in raw_jobs
        )
        merged_count = sum(max(0, len(job.marker_ids) - 1) for job in jobs)
        self.logger.info(
            "Planned %d highlight clip(s) from %d marker(s); %d marker(s) merged.",
            len(jobs), len(review.markers), merged_count,
        )
        return ClipPlan(
            source_video=review.source_video,
            output_directory=output_directory,
            duration_seconds=review.duration_seconds,
            source_marker_count=len(review.markers),
            merged_marker_count=merged_count,
            jobs=jobs,
        )

    def generate(
        self,
        source_video: str | Path,
        cancel,
        report,
    ) -> ClipGenerationResult:
        video = Path(source_video).expanduser().resolve()
        if video.suffix.lower() != ".mp4" or not video.is_file():
            raise ValidationError(f"Select an existing Falcon MP4 recording: {video}")

        ffmpeg = self.media_tools.require("ffmpeg")
        ffprobe = self.media_tools.resolve("ffprobe")

        active_clip_index: int | None = None
        clip_started_at = time.monotonic()

        def on_progress(index: int, count: int, fraction: float, completed: int) -> None:
            nonlocal active_clip_index, clip_started_at
            now = time.monotonic()
            if active_clip_index is None:
                # Keep the initial start time so the first clip includes its
                # actual elapsed processing time before the first progress event.
                active_clip_index = int(index)
            elif active_clip_index != int(index):
                active_clip_index = int(index)
                clip_started_at = now
            total = max(1, int(count))
            overall = min(1.0, max(0.0, (int(completed) + float(fraction)) / total))
            report.progress(
                float(fraction),
                "Generating highlight clips",
                f"Clip {index} of {count} — {fraction * 100:.0f}% complete.",
                overall_fraction=overall,
                current_elapsed_seconds=max(0.0, now - clip_started_at),
            )

        try:
            code = self.engine.run(
                video,
                self.config_path,
                None,
                False,
                progress_callback=on_progress,
                log_callback=lambda message: report.log("INFO", str(message)),
                cancel_event=cancel,
                ffmpeg_path=ffmpeg,
                ffprobe_path=ffprobe,
                console_output=False,
            )
        except self.engine.HighlightsCancelled as exc:
            raise TaskCancelled(str(exc)) from exc

        if code != 0:
            raise self.engine.FalconHighlightsError(
                f"Highlight generation returned an unexpected exit code: {code}"
            )

        config = self.engine.load_config(self.config_path)
        output_setting = Path(str(config.get("output_folder", "Highlights Clips"))).expanduser()
        output_directory = (
            output_setting if output_setting.is_absolute()
            else video.parent / output_setting
        ).resolve()
        manifest_path = output_directory / f"{self.engine.safe_stem(video.stem)}_highlights_manifest.json"
        source_marker_count = 0
        merged_marker_count = 0
        clip_count = 0
        if manifest_path.is_file():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                source_marker_count = int(manifest.get("source_marker_count", 0))
                merged_marker_count = int(manifest.get("merged_marker_count", 0))
                clip_count = len(manifest.get("clips", ()))
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                self.logger.warning("Could not parse highlight manifest: %s", manifest_path)
        report.log(
            "INFO",
            f"Highlight clip generation finished: {clip_count} clip(s) in {output_directory}.",
        )
        return ClipGenerationResult(
            output_directory=output_directory,
            manifest_path=manifest_path,
            clip_count=clip_count,
            source_marker_count=source_marker_count,
            merged_marker_count=merged_marker_count,
        )

    @staticmethod
    def _validate_settings(config: dict[str, Any]) -> None:
        for key in ("before_seconds", "after_seconds", "highlight_merge_gap_seconds", "track_max_match_delta_seconds"):
            try:
                value = float(config.get(key, 0))
            except (TypeError, ValueError) as exc:
                raise ValidationError(f"{key.replace('_', ' ')} must be numeric.") from exc
            if value < 0:
                raise ValidationError(f"{key.replace('_', ' ').capitalize()} cannot be negative.")
