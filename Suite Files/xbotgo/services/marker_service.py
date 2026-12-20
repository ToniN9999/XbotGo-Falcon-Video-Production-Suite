"""Falcon marker discovery, validation and safe edit-overlay management."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Iterable

import falcon_highlights as highlights_engine

from xbotgo.core.errors import ValidationError
from xbotgo.core.models import MarkerEvent, MarkerReviewResult, TrackMatch


class MarkerService:
    """Load Falcon markers, validate their track alignment and manage edits.

    The camera's original .mark file is read-only from this service. User edits
    are stored in the engine's separate .mark.edits.json overlay.
    """

    def __init__(self, config_path: str | Path, media_tools, logger: logging.Logger | None = None, engine=None) -> None:
        self.config_path = Path(config_path).expanduser().resolve()
        self.media_tools = media_tools
        self.logger = logger or logging.getLogger("xbotgo.markers")
        self.engine = engine or highlights_engine

    def load(self, source_video: str | Path) -> MarkerReviewResult:
        video = self._validate_video(source_video)
        try:
            config, raw_events, sidecars, edits_file = self.engine.load_marker_events(
                video, self.config_path
            )
        except Exception as exc:
            self.logger.exception("Could not load Falcon marker data for %s", video)
            raise

        warnings: list[str] = []
        track_matches: dict[int, TrackMatch] = {}
        track_file = sidecars["track"]
        if track_file.is_file():
            try:
                track_points, _track_duration, _fps = self.engine.read_track_file(track_file, config)
                raw_events = self.engine.match_markers_to_track(
                    raw_events,
                    track_points,
                    config["track_max_match_delta_seconds"],
                )
                for event in raw_events:
                    frame = event.get("track_frame")
                    if frame is None:
                        continue
                    track_matches[int(event["marker_index"])] = TrackMatch(
                        frame=int(frame),
                        fps=float(event.get("track_fps", 0.0)),
                        track_clock=str(event.get("track_clock", "")),
                        delta_seconds=float(event.get("track_match_delta_ms", 0.0)) / 1000.0,
                    )
            except Exception:
                self.logger.exception("Falcon track validation failed for %s", track_file)
                raise
        elif config.get("require_track_file", True):
            raise self.engine.FalconHighlightsError(
                f"Required Falcon .track file not found: {track_file}"
            )
        else:
            warnings.append("No .track file was found; marker times were not track-validated.")

        duration, duration_warning = self._video_duration(video, sidecars["vdata"])
        if duration_warning:
            warnings.append(duration_warning)

        markers = tuple(
            MarkerEvent(
                marker_id=str(int(event["marker_index"])),
                marker_type=str(event.get("type", "click")),
                timestamp_seconds=float(event["time_seconds"]),
                track_match=track_matches.get(int(event["marker_index"])),
            )
            for event in sorted(
                raw_events,
                key=lambda item: (float(item["time_seconds"]), int(item["marker_index"])),
            )
        )
        self.logger.info(
            "Loaded %d marker(s) for %s; edited overlay active=%s.",
            len(markers),
            video,
            edits_file.is_file(),
        )
        return MarkerReviewResult(
            source_video=video,
            duration_seconds=duration,
            marker_file=sidecars["mark"],
            track_file=track_file,
            edits_file=edits_file,
            using_edited_markers=edits_file.is_file(),
            markers=markers,
            warnings=tuple(warnings),
        )

    def save_edits(
        self,
        source_video: str | Path,
        markers: Iterable[MarkerEvent],
    ) -> MarkerReviewResult:
        video = self._validate_video(source_video)
        values = list(markers)
        if not values:
            raise ValidationError("At least one marker is required. Add a marker or restore the original markers.")
        clean_events = []
        seen_ids: set[int] = set()
        for marker in values:
            try:
                marker_id = int(marker.marker_id)
                timestamp = float(marker.timestamp_seconds)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Marker IDs must be integers and marker times must be numeric.") from exc
            if marker_id < 1:
                raise ValidationError("Marker IDs must be positive integers.")
            if marker_id in seen_ids:
                raise ValidationError(f"Marker ID {marker_id} is duplicated.")
            if timestamp < 0:
                raise ValidationError("Marker times cannot be negative.")
            if marker.marker_type not in ("click", "start"):
                raise ValidationError(f"Unsupported Falcon marker type: {marker.marker_type}")
            seen_ids.add(marker_id)
            clean_events.append({
                "marker_index": marker_id,
                "type": marker.marker_type,
                "time_seconds": timestamp,
            })

        edits_file = self.engine.marker_edits_path(video)
        temporary_file = edits_file.with_name(edits_file.name + ".tmp")
        previous_overlay = edits_file.read_bytes() if edits_file.is_file() else None
        try:
            self.engine.save_marker_events(temporary_file, clean_events)
            os.replace(temporary_file, edits_file)
            review = self.load(video)
        except Exception:
            temporary_file.unlink(missing_ok=True)
            if previous_overlay is None:
                edits_file.unlink(missing_ok=True)
            else:
                rollback_file = edits_file.with_name(edits_file.name + ".rollback")
                rollback_file.write_bytes(previous_overlay)
                os.replace(rollback_file, edits_file)
            raise
        self.logger.info("Saved %d edited marker(s) to %s.", len(clean_events), edits_file)
        return review

    def restore_original(self, source_video: str | Path) -> MarkerReviewResult:
        """Delete the modified marker overlay and reload the original Falcon .mark."""
        video = self._validate_video(source_video)
        edits_file = self.engine.marker_edits_path(video)
        if edits_file.is_file():
            edits_file.unlink()
            self.logger.info("Deleted edited marker overlay and restored original markers: %s", edits_file)
        else:
            self.logger.info("No marker edit overlay existed; original markers already active for %s.", video)
        return self.load(video)

    def _video_duration(self, video: Path, vdata_file: Path) -> tuple[float, str | None]:
        ffprobe = self.media_tools.resolve("ffprobe")
        probe_error: Exception | None = None
        if ffprobe is not None:
            try:
                return self.engine.probe_video_duration(video, ffprobe_path=ffprobe), None
            except Exception as exc:
                probe_error = exc

        fallback = self.engine.read_vdata_duration(vdata_file)
        if fallback is not None:
            warning = "FFprobe duration was unavailable; using the Falcon .vdata duration instead."
            if probe_error is not None:
                self.logger.warning("FFprobe failed for %s; using .vdata duration: %s", video, probe_error)
            return float(fallback), warning

        if probe_error is not None:
            raise self.engine.FalconHighlightsError(
                f"Could not determine the MP4 duration with FFprobe, and no usable .vdata duration exists. "
                f"FFprobe reported: {probe_error}"
            ) from probe_error
        raise self.engine.FalconHighlightsError(
            "FFprobe is unavailable and no usable .vdata duration exists for this recording."
        )

    @staticmethod
    def _validate_video(source_video: str | Path) -> Path:
        video = Path(source_video).expanduser().resolve()
        if video.suffix.lower() != ".mp4":
            raise ValidationError("Select a Falcon MP4 recording.")
        if not video.is_file():
            raise ValidationError(f"Recording not found: {video}")
        return video
