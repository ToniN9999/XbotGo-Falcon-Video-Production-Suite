"""Manifest-safe Combined Highlights export using the established Falcon exporter."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import falcon_combined_export as combined_engine
import falcon_highlights as highlights_engine

from xbotgo.core.errors import TaskCancelled, ValidationError
from xbotgo.core.models import CombinedWorkflowPlan, CombinedWorkflowResult, ExportResult
from xbotgo.core.output_paths import match_output_path


class _ProgressPhase:
    """Map a sub-stage's progress into one weighted workflow progress range."""

    def __init__(self, target, *, offset: float, scale: float, final_stage: bool = False) -> None:
        self.target = target
        self.offset = float(offset)
        self.scale = float(scale)
        self.final_stage = bool(final_stage)
        self._started_at = time.monotonic()
        self._last_fraction: float | None = None
        self._last_update_at = self._started_at
        self._smoothed_seconds_per_fraction: float | None = None

    def progress(
        self,
        fraction: float | None,
        stage: str,
        message: str = "",
        elapsed_seconds: float | None = None,
        remaining_seconds: float | None = None,
        overall_fraction: float | None = None,
        current_elapsed_seconds: float | None = None,
        current_remaining_seconds: float | None = None,
    ) -> None:
        stage_fraction = fraction if fraction is not None else overall_fraction
        mapped_source = overall_fraction if overall_fraction is not None else fraction
        mapped = None
        if mapped_source is not None:
            mapped = min(1.0, max(0.0, self.offset + self.scale * float(mapped_source)))

        # Estimate remaining time from the active sub-stage, not the total
        # workflow elapsed time. Clip generation and final rendering have very
        # different throughput, so a cross-stage ETA is misleading.
        now = time.monotonic()
        stage_elapsed = (
            max(0.0, float(current_elapsed_seconds))
            if current_elapsed_seconds is not None
            else max(0.0, now - self._started_at)
        )
        bounded_fraction = (
            min(1.0, max(0.0, float(stage_fraction)))
            if stage_fraction is not None else None
        )

        # The final FFmpeg render can speed up or slow down as scene complexity
        # changes. Estimate from a smoothed recent progress rate rather than
        # extrapolating only from the first few percent of the render.
        if self.final_stage and bounded_fraction is not None:
            if bounded_fraction >= 1.0:
                stage_remaining = 0.0
            else:
                delta_fraction = (
                    bounded_fraction - self._last_fraction
                    if self._last_fraction is not None else 0.0
                )
                delta_seconds = max(0.0, now - self._last_update_at)
                if delta_fraction > 0.0 and delta_seconds > 0.0:
                    sample_seconds_per_fraction = delta_seconds / delta_fraction
                    if self._smoothed_seconds_per_fraction is None:
                        self._smoothed_seconds_per_fraction = sample_seconds_per_fraction
                    else:
                        self._smoothed_seconds_per_fraction = (
                            0.30 * sample_seconds_per_fraction
                            + 0.70 * self._smoothed_seconds_per_fraction
                        )
                elif self._smoothed_seconds_per_fraction is None and bounded_fraction > 0:
                    self._smoothed_seconds_per_fraction = stage_elapsed / bounded_fraction
                if bounded_fraction > 0 and self._smoothed_seconds_per_fraction is not None:
                    stage_remaining = (
                        self._smoothed_seconds_per_fraction * (1.0 - bounded_fraction)
                    )
                else:
                    stage_remaining = None
            self._last_fraction = bounded_fraction
            self._last_update_at = now
        else:
            stage_remaining = current_remaining_seconds
            if stage_remaining is None and bounded_fraction is not None:
                if bounded_fraction >= 1.0:
                    stage_remaining = 0.0
                elif bounded_fraction > 0.0:
                    stage_remaining = stage_elapsed * (1.0 - bounded_fraction) / bounded_fraction

        # Combined Export is the last stage. Its remaining render time is also
        # the remaining time for the complete operation, keeping both progress
        # rows consistent once clip generation has finished.
        if self.final_stage:
            overall_remaining = stage_remaining
        else:
            # A sub-stage estimate is not a complete-workflow estimate.
            # Only forward an explicit workflow ETA supplied by the caller.
            overall_remaining = remaining_seconds
        self.target.progress(
            fraction,
            stage,
            message,
            elapsed_seconds=elapsed_seconds,
            remaining_seconds=overall_remaining,
            overall_fraction=mapped,
            current_elapsed_seconds=stage_elapsed,
            current_remaining_seconds=stage_remaining,
        )

    def log(self, level: str, message: str) -> None:
        self.target.log(level, message)


class CombinedHighlightsService:
    """Combine only the selected match's generated clips and venue-specific graphics."""

    PROFILE_ASSETS = ("intro_1", "intro_2", "outro")

    def __init__(
        self,
        config_path: str | Path,
        media_tools,
        logger: logging.Logger | None = None,
        engine=None,
    ) -> None:
        self.config_manager = config_path if hasattr(config_path, "section") else None
        raw_path = getattr(config_path, "path", config_path)
        self.config_path = Path(raw_path).expanduser().resolve()
        self.media_tools = media_tools
        self.logger = logger or logging.getLogger("xbotgo.combined")
        self.engine = engine or combined_engine

    def output_directory(self, source_video: str | Path) -> Path:
        video = Path(source_video).expanduser().resolve()
        highlight_settings = self._read_config_section("highlights")
        setting = Path(str(highlight_settings.get("output_folder", "Highlights Clips"))).expanduser()
        return (setting if setting.is_absolute() else video.parent / setting).resolve()

    def output_path(self, source_video: str | Path, match_name: str | None = None) -> Path:
        """Return the named Combined Highlights destination within the match folder."""
        return match_output_path(source_video, "Highlights", match_name)

    def available_clips(self, source_video: str | Path) -> tuple[Path, ...]:
        """Return valid clips recorded in this source MP4's manifest, never arbitrary MP4s."""
        video = Path(source_video).expanduser().resolve()
        if video.suffix.casefold() != ".mp4" or not video.is_file():
            return ()
        clips_dir = self.output_directory(video)
        manifest_path = clips_dir / f"{highlights_engine.safe_stem(video.stem)}_highlights_manifest.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return ()
        if not isinstance(manifest, dict):
            return ()
        try:
            manifest_source = Path(str(manifest.get("source_video", ""))).expanduser().resolve()
        except (OSError, ValueError, TypeError):
            return ()
        if manifest_source != video:
            return ()

        expected_prefix = highlights_engine.safe_stem(video.stem) + "_highlight_"
        valid: list[Path] = []
        for item in manifest.get("clips", ()):
            if not isinstance(item, dict) or item.get("status") not in {"created", "already_exists"}:
                continue
            raw_path = item.get("output_path")
            if not raw_path:
                continue
            candidate = Path(str(raw_path)).expanduser()
            try:
                candidate = candidate.resolve()
                if (
                    candidate.suffix.casefold() != ".mp4"
                    or not candidate.name.startswith(expected_prefix)
                    or candidate.parent != clips_dir
                    or not candidate.is_file()
                ):
                    continue
            except (OSError, ValueError):
                continue
            valid.append(candidate)
        return tuple(sorted(set(valid), key=lambda item: item.name.casefold()))

    def resolved_settings(self, venue: str) -> dict[str, Any]:
        selected = str(venue).strip().casefold()
        if selected not in {"home", "away"}:
            raise ValidationError("Choose Home or Away before creating Combined Highlights.")
        config = self._read_config_section("combined_highlights")
        profiles = config.get("profiles", {})
        profile = profiles.get(selected, {}) if isinstance(profiles, dict) else {}
        profile = profile if isinstance(profile, dict) else {}
        assets: dict[str, str] = {}
        for key in self.PROFILE_ASSETS:
            # Existing installations may only have the older shared paths.
            value = str(profile.get(key, "") or config.get(key, "")).strip()
            assets[key] = value
        settings = dict(config)
        settings.update(assets)
        settings["venue"] = selected
        return settings

    def prepare_workflow(
        self,
        source_video: str | Path,
        marker_service,
        clip_service,
        clip_settings: dict[str, Any],
        cancel,
        report,
    ) -> CombinedWorkflowPlan:
        """Load marker sidecars and calculate the clip list for immediate UI display."""
        video = Path(source_video).expanduser().resolve()
        if video.suffix.casefold() != ".mp4" or not video.is_file():
            raise ValidationError(f"Select an existing Falcon MP4 recording: {video}")

        cancel.raise_if_cancelled()
        report.progress(
            0.0,
            "Preparing planned clips",
            "Loading Falcon markers and validating the matching track file.",
            current_elapsed_seconds=0.0,
        )
        review = marker_service.load(video)
        cancel.raise_if_cancelled()
        plan = clip_service.plan(review, clip_settings)
        if not plan.jobs:
            raise ValidationError("No highlight clips were produced by the current marker and clip settings.")
        report.progress(
            1.0,
            "Planned clips ready",
            f"{len(plan.jobs)} highlight clip(s) planned. Checking existing clips.",
            current_elapsed_seconds=0.0,
        )
        return CombinedWorkflowPlan(review=review, plan=plan)

    def create_workflow(
        self,
        source_video: str | Path,
        venue: str,
        marker_service,
        clip_service,
        clip_settings: dict[str, Any],
        cancel,
        report,
        *,
        prepared: CombinedWorkflowPlan | None = None,
        match_name: str | None = None,
        include_clip_paths: tuple[str | Path, ...] | None = None,
    ) -> CombinedWorkflowResult:
        """Ensure the selected recording has every planned clip, then combine it."""
        video = Path(source_video).expanduser().resolve()
        if video.suffix.casefold() != ".mp4" or not video.is_file():
            raise ValidationError(f"Select an existing Falcon MP4 recording: {video}")

        cancel.raise_if_cancelled()
        if prepared is None:
            prepared = self.prepare_workflow(
                video, marker_service, clip_service, clip_settings, cancel, report
            )
        if prepared.review.source_video.resolve() != video:
            raise ValidationError("The prepared marker review belongs to a different source recording.")
        if prepared.plan.source_video.resolve() != video:
            raise ValidationError("The prepared clip plan belongs to a different source recording.")
        review = prepared.review
        plan = prepared.plan

        expected = {job.output_path.resolve() for job in plan.jobs}
        export_expected = (
            expected
            if include_clip_paths is None
            else {Path(path).expanduser().resolve() for path in include_clip_paths}
        )
        if export_expected - expected:
            raise ValidationError("The selected Combined Highlights clips do not belong to the prepared marker plan.")
        if not export_expected:
            raise ValidationError("Accept at least one planned clip before creating Combined Highlights.")
        available = set(self.available_clips(video))
        missing = expected - available
        generated = bool(missing)
        if generated:
            report.log(
                "INFO",
                f"{len(missing)} of {len(expected)} planned highlight clip(s) are missing; generating clips before the combined export.",
            )
            clip_service.generate(
                video,
                cancel,
                _ProgressPhase(report, offset=0.0, scale=0.72),
            )
            cancel.raise_if_cancelled()
            available = set(self.available_clips(video))

        verified = tuple(sorted(export_expected & available, key=lambda item: item.name.casefold()))
        if len(verified) != len(export_expected):
            missing_names = sorted(path.name for path in export_expected - set(verified))
            raise ValidationError(
                "Individual clip generation did not produce every accepted clip. Missing: "
                + ", ".join(missing_names[:8])
            )

        if generated:
            report.progress(
                1.0, "Individual clips ready",
                f"All {len(verified)} accepted individual clips are available. Starting Combined Export.",
                overall_fraction=0.72,
            )
            export_report = _ProgressPhase(report, offset=0.72, scale=0.28, final_stage=True)
        else:
            report.progress(
                1.0, "Individual clips verified",
                f"All {len(verified)} accepted individual clips already exist. Starting Combined Export.",
                overall_fraction=0.0,
            )
            export_report = _ProgressPhase(report, offset=0.0, scale=1.0, final_stage=True)

        # Start the export phase at zero before FFmpeg reports its first
        # timestamp. This keeps the upper stage bar and its timer meaningful
        # after the individual-clips phase has completed.
        export_report.progress(
            0.0,
            "Combined Highlights export",
            "Starting Combined Export.",
            overall_fraction=0.0,
            current_elapsed_seconds=0.0,
        )
        export_result = self.export(
            video,
            venue,
            cancel,
            export_report,
            clip_paths=verified,
            match_name=match_name,
        )
        return CombinedWorkflowResult(
            review=review,
            plan=plan,
            export=export_result,
            generated_clips=generated,
        )

    def export(
        self,
        source_video: str | Path,
        venue: str,
        cancel,
        report,
        *,
        clip_paths: tuple[Path, ...] | None = None,
        match_name: str | None = None,
    ) -> ExportResult:
        video = Path(source_video).expanduser().resolve()
        if video.suffix.casefold() != ".mp4" or not video.is_file():
            raise ValidationError(f"Select an existing Falcon MP4 recording: {video}")

        clips_dir = self.output_directory(video)
        clips = tuple(clip_paths) if clip_paths is not None else self.available_clips(video)
        if not clips:
            manifest = clips_dir / f"{highlights_engine.safe_stem(video.stem)}_highlights_manifest.json"
            raise ValidationError(
                "No completed individual clips for this recording were found. "
                f"Generate the clips first and verify their manifest:\\n{manifest}"
            )

        settings = self.resolved_settings(venue)
        ffmpeg = self.media_tools.require("ffmpeg")
        ffprobe = self.media_tools.require("ffprobe")
        output = self.output_path(video, match_name)

        for key, label in (("intro_1", "Match intro"), ("intro_2", "Squad intro"), ("outro", "Outro")):
            raw = str(settings.get(key, "")).strip()
            if raw and not Path(raw).expanduser().is_file():
                raise ValidationError(f"{label} for the {venue.title()} profile was not found: {raw}")
        if not any(str(settings.get(key, "")).strip() for key in self.PROFILE_ASSETS):
            report.log(
                "WARNING",
                f"No {venue.title()} intro/outro assets are configured; exporting the highlight clips without graphics.",
            )
        if settings.get("music_enabled") and not Path(str(settings.get("music_file", ""))).expanduser().is_file():
            raise ValidationError("Background music is enabled, but its configured MP3 file is missing.")

        report.log(
            "INFO",
            f"Combined Highlights: {len(clips)} manifest-verified clip(s), {venue.title()} profile, output {output}.",
        )

        def on_progress(fraction: float, message: str = "") -> None:
            report.progress(
                fraction,
                "Combined Highlights export",
                message or "Rendering Combined Highlights.",
                overall_fraction=fraction,
            )

        def on_status(message: str) -> None:
            text = str(message).strip()
            if not text:
                return
            level = "WARNING" if text.upper().startswith("WARNING:") else "INFO"
            report.log(level, text)
            report.progress(None, "Combined Highlights export", text)

        try:
            result = self.engine.export(
                clips_dir,
                output,
                settings,
                progress=on_progress,
                status=on_status,
                cancel_event=cancel,
                ffmpeg_path=ffmpeg,
                ffprobe_path=ffprobe,
                clip_paths=clips,
            )
        except self.engine.ExportCancelled as exc:
            raise TaskCancelled(str(exc)) from exc
        except self.engine.ExportError as exc:
            raise ValidationError(str(exc)) from exc

        thumbnail = Path(result).with_suffix(".jpg")
        report.log("INFO", f"Combined Highlights export finished: {result}")
        return ExportResult(
            output_video=Path(result),
            thumbnail=thumbnail if thumbnail.is_file() else None,
            verified=True,
            metadata={"venue": venue.casefold(), "clip_count": len(clips)},
        )

    def _read_config_section(self, name: str) -> dict[str, Any]:
        if self.config_manager is not None:
            return self.config_manager.section(name)
        if not self.config_path.is_file():
            return {}
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            raise ValidationError(f"Could not read suite settings: {exc}") from exc
        section = data.get(name, {}) if isinstance(data, dict) else {}
        return dict(section) if isinstance(section, dict) else {}
