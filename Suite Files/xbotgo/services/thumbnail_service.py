"""Frame probing and JPG extraction for the native Thumbnail Frame Picker."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import uuid
from pathlib import Path

from xbotgo.core.errors import TaskCancelled, ValidationError


class ThumbnailService:
    """Extract source-resolution JPG thumbnails without blocking the Qt UI."""

    def __init__(self, media_tools, logger=None) -> None:
        import logging
        self.media_tools = media_tools
        self.logger = logger or logging.getLogger("xbotgo.thumbnail")

    @staticmethod
    def _validate_source(source_video: str | Path) -> Path:
        source = Path(source_video).expanduser().resolve()
        if source.suffix.casefold() != ".mp4" or not source.is_file():
            raise ValidationError(f"Select an existing Falcon MP4 recording: {source}")
        return source

    @staticmethod
    def _run(command: list[str], cancel, *, timeout: float = 30.0) -> tuple[str, str]:
        """Run a media process with cooperative cancellation and captured diagnostics."""
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
        except OSError as exc:
            raise ValidationError(f"Could not start media tool: {exc}") from exc

        try:
            while process.poll() is None:
                if cancel is not None:
                    cancel.raise_if_cancelled()
                try:
                    process.wait(timeout=0.15)
                except subprocess.TimeoutExpired:
                    continue
            stdout, stderr = process.communicate(timeout=timeout)
        except TaskCancelled:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            process.communicate()
            raise
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.communicate()
            raise ValidationError("The media operation timed out.") from exc

        if process.returncode != 0:
            detail = (stderr or stdout or "No diagnostic output was returned.").strip()
            raise ValidationError(f"Media operation failed: {detail[-2000:]}")
        return stdout or "", stderr or ""

    def probe_source(self, source_video: str | Path, cancel, report) -> dict:
        source = self._validate_source(source_video)
        cancel.raise_if_cancelled()
        ffprobe = self.media_tools.require("ffprobe")
        report.progress(0.0, "Reading video information", "Checking the MP4 duration and frame dimensions.")
        stdout, _ = self._run([
            str(ffprobe), "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,width,height",
            "-of", "json", str(source),
        ], cancel)
        try:
            payload = json.loads(stdout)
            duration = float(payload.get("format", {}).get("duration") or 0)
            video = next(
                stream for stream in payload.get("streams", [])
                if stream.get("codec_type") == "video"
            )
            width, height = int(video["width"]), int(video["height"])
        except (ValueError, TypeError, KeyError, StopIteration, json.JSONDecodeError) as exc:
            raise ValidationError("FFprobe could not read a valid video duration and frame size.") from exc
        if duration <= 0 or width <= 0 or height <= 0:
            raise ValidationError("The selected MP4 has an invalid duration or video frame size.")
        cancel.raise_if_cancelled()
        report.progress(1.0, "Video information ready", f"{duration:.3f} seconds · {width}×{height}.")
        self.logger.info("Thumbnail source loaded: %s (%s seconds, %sx%s).", source, duration, width, height)
        return {"source": source, "duration": duration, "width": width, "height": height}

    @staticmethod
    def _validate_time(seconds: float, duration: float) -> float:
        try:
            value = float(seconds)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Enter a valid frame time in seconds.") from exc
        if value < 0:
            raise ValidationError("Frame time cannot be negative.")
        if duration <= 0 or value >= duration:
            raise ValidationError("Frame time must be earlier than the end of the recording.")
        return value

    def preview_frame(self, source_video: str | Path, seconds: float, duration: float, cancel, report) -> bytes:
        source = self._validate_source(source_video)
        timestamp = self._validate_time(seconds, duration)
        cancel.raise_if_cancelled()
        ffmpeg = self.media_tools.require("ffmpeg")
        handle, raw_path = tempfile.mkstemp(prefix="xbotgo-thumbnail-preview-", suffix=".png")
        os.close(handle)
        preview_path = Path(raw_path)
        try:
            report.progress(0.0, "Extracting preview frame", f"Reading frame at {timestamp:.3f} seconds.")
            self._run([
                str(ffmpeg), "-y", "-loglevel", "error", "-ss", f"{timestamp:.3f}",
                "-i", str(source), "-frames:v", "1",
                "-vf", "scale=900:506:force_original_aspect_ratio=decrease",
                "-f", "image2", str(preview_path),
            ], cancel)
            cancel.raise_if_cancelled()
            data = preview_path.read_bytes()
            if not data:
                raise ValidationError("FFmpeg did not produce a preview image.")
            report.progress(1.0, "Preview ready", f"Preview frame: {timestamp:.3f} seconds.")
            return data
        finally:
            preview_path.unlink(missing_ok=True)

    def save_frame(self, source_video: str | Path, seconds: float, duration: float, cancel, report) -> Path:
        source = self._validate_source(source_video)
        timestamp = self._validate_time(seconds, duration)
        output = source.with_suffix(".jpg")
        if output.resolve() == source:
            raise ValidationError("The JPG destination cannot overwrite the source recording.")
        cancel.raise_if_cancelled()
        ffmpeg = self.media_tools.require("ffmpeg")
        temporary = output.with_name(f"{output.stem}.tmp-{uuid.uuid4().hex}.jpg")
        try:
            report.progress(0.0, "Creating full-resolution JPG", f"Saving the frame at {timestamp:.3f} seconds.")
            self._run([
                str(ffmpeg), "-y", "-loglevel", "error", "-ss", f"{timestamp:.3f}",
                "-i", str(source), "-frames:v", "1", "-q:v", "2", str(temporary),
            ], cancel)
            cancel.raise_if_cancelled()
            if not temporary.is_file() or temporary.stat().st_size == 0:
                raise ValidationError("FFmpeg did not create a valid JPG thumbnail.")
            os.replace(temporary, output)
            report.progress(1.0, "Thumbnail saved", f"JPG saved to {output}.")
            self.logger.info("Thumbnail created at %.3f seconds: %s", timestamp, output)
            return output
        finally:
            temporary.unlink(missing_ok=True)
