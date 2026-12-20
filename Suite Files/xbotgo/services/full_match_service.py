"""Native Full Match workflow around the established Falcon export engine."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import falcon_full_match_export as full_match_engine

from xbotgo.core.errors import TaskCancelled, ValidationError
from xbotgo.core.models import FullMatchExportResult, FullMatchPreflight
from xbotgo.core.output_paths import match_output_path


class FullMatchService:
    """Validate the selected Falcon recording and run a verified Full Match export."""

    PROFILE_ASSETS = ("intro_1", "intro_2", "outro")
    EXPORT_MODES = {"original", "youtube_optimised"}
    AUDIO_MODES = {"none", "original", "background"}

    def __init__(self, config_manager, media_tools, logger: logging.Logger | None = None, engine=None) -> None:
        self.config_manager = config_manager
        self.media_tools = media_tools
        self.logger = logger or logging.getLogger("xbotgo.full-match")
        self.engine = engine or full_match_engine

    def _settings_for_venue(self, venue: str) -> dict[str, Any]:
        selected = str(venue).strip().casefold()
        if selected not in {"home", "away"}:
            raise ValidationError("Select either the Home or Away match profile.")

        settings = self.config_manager.section("full_match")
        full_profiles = settings.pop("profiles", {})
        full_profiles = full_profiles if isinstance(full_profiles, dict) else {}
        full_profile = full_profiles.get(selected, {})
        full_profile = full_profile if isinstance(full_profile, dict) else {}

        general_settings = self.config_manager.section("combined_highlights")
        general_profiles = general_settings.get("profiles", {})
        general_profiles = general_profiles if isinstance(general_profiles, dict) else {}
        general_profile = general_profiles.get(selected, {})
        general_profile = general_profile if isinstance(general_profile, dict) else {}

        # The Full Match Intro is specific to this export. Squad Intro and
        # Outro are shared with the selected Home/Away General graphics.
        settings["intro_1"] = str(full_profile.get("intro_1", "") or "").strip()
        settings["intro_2"] = str(general_profile.get("intro_2", "") or "").strip()
        settings["outro"] = str(general_profile.get("outro", "") or "").strip()
        return settings

    def output_path(self, source_video: str | Path, match_name: str | None = None) -> Path:
        """Return the standard Full Match destination within the match folder."""
        return match_output_path(source_video, "Full Match", match_name)

    def prepare_source(self, source_video: str | Path, venue: str, cancel, report) -> FullMatchPreflight:
        """Probe the source and validate the selected graphics/audio profile."""
        cancel.raise_if_cancelled()
        source = Path(source_video).expanduser().resolve()
        if source.suffix.casefold() != ".mp4" or not source.is_file():
            raise ValidationError(f"Select an existing Falcon MP4 recording: {source}")

        report.progress(
            None,
            "Validating Full Match source",
            "Checking FFmpeg/FFprobe and reading the Falcon recording profile.",
            current_elapsed_seconds=0.0,
        )
        self.media_tools.require("ffmpeg")
        self.media_tools.require("ffprobe")
        profile = self.engine._probe(source)
        cancel.raise_if_cancelled()
        if float(profile.get("duration") or 0) <= 0:
            raise ValidationError("The selected recording has no readable duration.")

        settings = self._settings_for_venue(venue)
        export_mode = str(settings.get("export_mode", "youtube_optimised")).casefold()
        if export_mode not in self.EXPORT_MODES:
            raise ValidationError("Choose Original quality or YouTube Optimised in Full Match Settings.")
        if export_mode == "original" and str(profile.get("codec", "")).casefold() not in {"h264", "hevc", "h265"}:
            raise ValidationError(
                f"Original Quality cannot safely preserve the {profile.get('codec', 'unknown')} video codec "
                "with the configured graphics pipeline. Select YouTube Optimised instead."
            )

        audio_mode = str(settings.get("audio_mode", "none")).casefold()
        if audio_mode not in self.AUDIO_MODES:
            raise ValidationError("Choose a valid Full Match audio mode in Settings.")
        if audio_mode == "original" and not profile.get("has_audio"):
            raise ValidationError(
                "Original recording audio is selected, but this Falcon recording has no audio stream. "
                "Change the audio mode in Full Match Settings."
            )

        music_path = None
        if audio_mode == "background":
            music_value = str(settings.get("music_file", "") or "").strip()
            music_path = Path(music_value).expanduser() if music_value else None
            if music_path is None or not music_path.is_file():
                raise ValidationError("Select an existing background music file in Full Match Settings.")

        graphics: list[Path] = []
        graphics_duration = 0.0
        graphic_durations: dict[str, float] = {}
        for key, label in (
            ("intro_1", "Full Match Intro"),
            ("intro_2", "Squad Intro"),
            ("outro", "Outro"),
        ):
            value = str(settings.get(key, "") or "").strip()
            if not value:
                continue
            graphic = Path(value).expanduser().resolve()
            if not graphic.is_file():
                raise ValidationError(f"{label} was not found: {graphic}")
            cancel.raise_if_cancelled()
            graphic_profile = self.engine._probe(graphic)
            duration = float(graphic_profile.get("duration") or 0)
            if duration <= 0:
                raise ValidationError(f"{label} has no readable video duration: {graphic}")
            graphics.append(graphic)
            graphics_duration += duration
            graphic_durations[key] = duration

        thumbnail_source_duration = (
            graphic_durations.get("intro_1")
            or graphic_durations.get("intro_2")
            or float(profile["duration"])
        )
        thumbnail_time = max(0.0, float(settings.get("thumbnail_time_seconds", 1.1)))
        if thumbnail_time >= thumbnail_source_duration:
            raise ValidationError(
                f"Thumbnail capture time ({thumbnail_time:.2f}s) must be shorter than the "
                f"first intro/source ({thumbnail_source_duration:.2f}s)."
            )

        bitrate = int(settings.get("youtube_bitrate_kbps", 27700))
        if not 8000 <= bitrate <= 50000:
            raise ValidationError("YouTube bitrate must be between 8,000 and 50,000 kbps.")
        music_volume = float(settings.get("music_volume", 0.35))
        if not 0 <= music_volume <= 1:
            raise ValidationError("Background music volume must be between 0 and 1.")

        cancel.raise_if_cancelled()
        result = FullMatchPreflight(
            source_video=source,
            venue=str(venue).casefold(),
            duration_seconds=float(profile["duration"]),
            total_duration_seconds=float(profile["duration"]) + graphics_duration,
            width=int(profile["width"]),
            height=int(profile["height"]),
            frame_rate=float(profile["fps"]),
            video_codec=str(profile.get("codec", "unknown")),
            has_audio=bool(profile.get("has_audio")),
            graphics=tuple(graphics),
            settings=settings,
        )
        report.progress(
            1.0,
            "Full Match source ready",
            (
                f"{result.width}×{result.height} at {result.frame_rate:.3f} fps · "
                f"{result.duration_seconds / 60:.1f} minutes · "
                f"{len(result.graphics)} configured graphic(s) · {result.venue.title()} profile."
            ),
            current_elapsed_seconds=0.0,
        )
        self.logger.info(
            "Full Match preflight passed: source=%s profile=%s video=%s×%s %.3f fps codec=%s "
            "audio=%s graphics=%s export_mode=%s audio_mode=%s",
            source,
            result.venue,
            result.width,
            result.height,
            result.frame_rate,
            result.video_codec,
            result.has_audio,
            len(result.graphics),
            export_mode,
            audio_mode,
        )
        return result

    def export(
        self,
        prepared: FullMatchPreflight,
        output_video: str | Path,
        cancel,
        report,
        *,
        overwrite: bool = False,
    ) -> FullMatchExportResult:
        """Run the legacy-proven exporter through the V4 cancellable task interface."""
        cancel.raise_if_cancelled()
        source = prepared.source_video.resolve()
        output = Path(output_video).expanduser().resolve()
        if not source.is_file():
            raise ValidationError(f"The source recording no longer exists: {source}")
        if output.suffix.casefold() != ".mp4":
            raise ValidationError("The Full Match output filename must end in .mp4.")
        if output == source:
            raise ValidationError("The Full Match output cannot overwrite the source recording.")
        if output.exists() and not overwrite:
            raise ValidationError(
                f"The output already exists: {output}. Confirm replacement in the application first."
            )
        output.parent.mkdir(parents=True, exist_ok=True)

        def on_progress(
            fraction: float | None,
            stage: str,
            elapsed_seconds: float | None = None,
            remaining_seconds: float | None = None,
            detail: str = "",
        ) -> None:
            current_fraction = fraction
            if elapsed_seconds is not None and remaining_seconds is not None:
                total_stage_time = max(0.0, float(elapsed_seconds)) + max(0.0, float(remaining_seconds))
                if total_stage_time > 0:
                    current_fraction = max(0.0, min(1.0, float(elapsed_seconds) / total_stage_time))
            report.progress(
                current_fraction,
                str(stage),
                str(detail or stage),
                remaining_seconds=remaining_seconds,
                overall_fraction=fraction,
                current_elapsed_seconds=elapsed_seconds,
                current_remaining_seconds=remaining_seconds,
            )

        def on_status(message: str) -> None:
            report.progress(None, "Full Match export", str(message))

        def on_log(*args) -> None:
            """Accept both the legacy one-argument engine logger and level/message callbacks."""
            if len(args) == 1:
                level, message = "INFO", args[0]
            elif len(args) >= 2:
                level, message = args[0], args[1]
            else:
                return
            report.log(str(level).upper(), str(message))

        self.logger.info(
            "Starting Full Match export: source=%s output=%s venue=%s",
            source,
            output,
            prepared.venue,
        )
        try:
            result_path = self.engine.export(
                source,
                output,
                dict(prepared.settings),
                progress=on_progress,
                status=on_status,
                log=on_log,
                cancel_event=cancel,
            )
        except getattr(self.engine, "FullMatchExportCancelled", RuntimeError) as exc:
            if cancel.is_set():
                raise TaskCancelled(str(exc)) from exc
            self.logger.exception(
                "Full Match export engine failed: source=%s output=%s venue=%s",
                source, output, prepared.venue,
            )
            report.log("ERROR", f"Full Match export failed: {type(exc).__name__}: {exc}")
            raise
        except Exception as exc:
            self.logger.exception(
                "Full Match export failed: source=%s output=%s venue=%s",
                source, output, prepared.venue,
            )
            report.log("ERROR", f"Full Match export failed: {type(exc).__name__}: {exc}")
            raise

        cancel.raise_if_cancelled()
        final_profile = self.engine._probe(result_path)
        thumbnail = Path(result_path).with_suffix(".jpg")
        if not Path(result_path).is_file() or Path(result_path).stat().st_size <= 0:
            raise RuntimeError("Full Match exporter returned without a valid MP4 file.")
        if not thumbnail.is_file() or thumbnail.stat().st_size <= 0:
            raise RuntimeError("Full Match exporter returned without a valid JPG thumbnail.")

        report.progress(
            1.0,
            "Full Match export complete",
            "The MP4 and JPG thumbnail were created and verified.",
            current_elapsed_seconds=None,
            current_remaining_seconds=0.0,
        )
        self.logger.info(
            "Full Match export completed: video=%s thumbnail=%s duration=%.2fs",
            result_path,
            thumbnail,
            float(final_profile.get("duration") or 0),
        )
        return FullMatchExportResult(
            output_video=Path(result_path),
            thumbnail=thumbnail,
            duration_seconds=float(final_profile["duration"]),
            width=int(final_profile["width"]),
            height=int(final_profile["height"]),
            frame_rate=float(final_profile["fps"]),
            video_codec=str(final_profile.get("codec", "unknown")),
        )
