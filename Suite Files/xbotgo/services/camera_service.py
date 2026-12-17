"""Qt-independent Falcon camera discovery, recording scan and download service."""
from __future__ import annotations

import copy
import datetime as dt
import logging
import re
import shutil
from pathlib import Path
from typing import Any

import falcon_sync as falcon_engine

from xbotgo.core.cancellation import CancellationToken
from xbotgo.core.errors import TaskCancelled, ValidationError
from xbotgo.core.models import (
    CameraConnection,
    CameraSearchResult,
    DownloadBatchResult,
    DownloadItemResult,
    Recording,
)


_VIDEO_NAME = re.compile(r"VID_(\d{8})_(\d{6})_\d{2}_\d{2}\.mp4")


class CameraService:
    """Application-facing facade over the proven Falcon HTTP engine.

    The service owns orchestration and converts the engine's dictionaries to
    typed models. Network protocol and resumable transfer implementation stay
    in falcon_sync.py.
    """

    def __init__(self, config_path: str | Path, logger: logging.Logger | None = None, engine=None) -> None:
        self.config_path = Path(config_path).expanduser().resolve()
        self.logger = logger or logging.getLogger("xbotgo.camera")
        self.engine = engine or falcon_engine
        # Session-only cache: no camera scan data is written into match folders.
        self._scan_cache: dict[tuple[str, str], list[dict[str, Any]]] = {}

    def search_recordings(
        self,
        *,
        destination: str | Path,
        days_back: int,
        preferred_ip: str = "",
        rescan: bool = False,
        cancel: CancellationToken,
        report,
    ) -> CameraSearchResult:
        """Find a Falcon and list recordings within the requested look-back."""
        days = int(days_back)
        if not 1 <= days <= 730:
            raise ValidationError("Days back must be between 1 and 730.")

        target = Path(destination).expanduser()
        if not str(target).strip():
            raise ValidationError("Choose a destination folder before searching.")
        target = target.resolve()

        report.log("INFO", f"Falcon search started: days_back={days}; preferred_ip={preferred_ip or 'automatic'}; destination={target}; rescan={rescan}.")
        state: dict[str, Any] = {"days": {}}

        def log(message: str) -> None:
            report.log("INFO", str(message))

        def discovery_progress(checked: int, total: int, complete: bool = False) -> None:
            fraction = (checked / total) if total else (1.0 if complete else None)
            report.progress(fraction, "Finding Falcon camera", f"Checked {checked:,} of {total:,} local addresses.")

        ip = self.engine.find_camera(
            state,
            forced_ip=preferred_ip.strip() or None,
            log=log,
            days=days,
            progress=discovery_progress,
            cancel=cancel,
        )
        cancel.raise_if_cancelled()
        if not ip:
            report.log("WARNING", "No Falcon camera was verified on the connected local networks.")
            return CameraSearchResult(camera=None)

        camera = CameraConnection(ip_address=ip, verified=True)
        report.log("INFO", f"Falcon camera verified at {ip}. Looking for recording dates.")
        report.progress(None, "Finding recording dates", f"Checking the last {days} calendar days.")

        date_folders = self.engine.find_days(
            ip,
            days,
            log=log,
            cancel=cancel,
        )
        cancel.raise_if_cancelled()
        if not date_folders:
            report.log("WARNING", f"No recording date folders were found in the last {days} day(s).")
            return CameraSearchResult(camera=camera, searched_days=())

        report.log("INFO", "Recording date folders: " + ", ".join(date_folders))
        recordings: list[Recording] = []
        match_cache: dict[int, Any] = {}
        total_days = len(date_folders)

        today = dt.date.today().strftime("%Y%m%d")
        for day_index, day in enumerate(date_folders):
            cancel.raise_if_cancelled()
            cache_key = (ip, day)
            cached = self._scan_cache.get(cache_key)
            if cached is not None and not rescan and day != today:
                videos = copy.deepcopy(cached)
                report.log("INFO", f"Using this session's cached metadata for {day}: {len(videos)} recording(s).")
                report.progress(
                    (day_index + 1) / total_days,
                    "Scanning recording metadata",
                    f"Using cached results for {day}.",
                )
            else:
                report.progress(
                    day_index / total_days,
                    "Scanning recording metadata",
                    f"Scanning {day} ({day_index + 1} of {total_days}).",
                )

                def scan_progress(_day: str, fraction: float, index: int = day_index) -> None:
                    overall = (index + max(0.0, min(1.0, float(fraction)))) / total_days
                    report.progress(
                        overall,
                        "Scanning recording metadata",
                        f"Scanning {day} ({int(fraction * 100)}%).",
                    )

                videos = self.engine.scan_day(
                    ip,
                    day,
                    progress=scan_progress,
                    cancel=cancel,
                    diagnostic_callback=log,
                    config_path=str(self.config_path),
                )
                self._scan_cache[cache_key] = copy.deepcopy(videos)
            cancel.raise_if_cancelled()

            for video in videos:
                cancel.raise_if_cancelled()
                match_id = video.get("match_id")
                match_title = ""
                if match_id:
                    match = self.engine.match_info(ip, match_id, match_cache)
                    if match:
                        match_title = str(match.get("MatchInfo", {}).get("MatchName", "") or "")

                filename = str(video["file"])
                parsed = _VIDEO_NAME.fullmatch(filename)
                recorded_at = None
                if parsed:
                    try:
                        recorded_at = dt.datetime.strptime(
                            parsed.group(1) + parsed.group(2), "%Y%m%d%H%M%S"
                        )
                    except ValueError:
                        pass

                local_video = target / filename
                sidecars = tuple(video.get("data_files") or ())
                downloaded = (
                    local_video.is_file()
                    and (video.get("size") is None or local_video.stat().st_size == video["size"])
                    and all((target / ".data" / item).is_file() for item in sidecars)
                )
                recordings.append(
                    Recording(
                        filename=filename,
                        remote_path=f"/{day}/{filename}",
                        recorded_at=recorded_at,
                        size_bytes=video.get("size"),
                        duration_seconds=video.get("duration"),
                        match_name=match_title,
                        local_path=local_video,
                        is_downloaded=downloaded,
                        day=day,
                        match_id=match_id,
                        sidecar_files=sidecars,
                    )
                )

        recordings.sort(
            key=lambda item: (
                item.recorded_at is not None,
                item.recorded_at or dt.datetime.min,
                item.filename,
            ),
            reverse=True,
        )
        report.progress(1.0, "Recording scan complete", f"Found {len(recordings)} recording(s) across {total_days} day(s).")
        report.log("INFO", f"Falcon scan complete: {len(recordings)} recording(s) found.")
        return CameraSearchResult(
            camera=camera,
            recordings=tuple(recordings),
            searched_days=tuple(date_folders),
        )

    def download_recordings(
        self,
        *,
        camera: CameraConnection,
        recordings: tuple[Recording, ...] | list[Recording],
        destination: str | Path,
        cancel: CancellationToken,
        report,
    ) -> DownloadBatchResult:
        """Download selected MP4 recordings and their discovered sidecar files."""
        if not camera.verified or not camera.ip_address:
            raise ValidationError("A verified Falcon camera connection is required.")
        if not recordings:
            raise ValidationError("Select at least one recording to download.")

        target = Path(destination).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        required_bytes = sum(
            item.size_bytes or 0 for item in recordings if not self._video_present(target, item)
        )
        free_bytes = shutil.disk_usage(target).free
        if required_bytes > free_bytes:
            raise ValidationError(
                f"Not enough free space. The selected MP4 files need "
                f"{self.engine.human(required_bytes)}; only {self.engine.human(free_bytes)} is available."
            )

        total_items = len(recordings)
        total_bytes = sum(max(1, item.size_bytes or 0) for item in recordings) or total_items
        completed_bytes = 0
        outcomes: list[DownloadItemResult] = []

        for index, recording in enumerate(recordings):
            cancel.raise_if_cancelled()
            filename = recording.filename
            video_size = max(1, recording.size_bytes or 0)
            already_present = self._video_present(target, recording)
            report.log("INFO", f"Downloading {filename} ({index + 1}/{total_items}).")

            def transfer_progress(have: int, total: int, speed: float, *, name: str = filename, offset: int = completed_bytes) -> None:
                current = min(max(0, have), max(1, total))
                fraction = min(1.0, (offset + current) / total_bytes)
                speed_text = f"{speed / 1_000_000:.1f} MB/s" if speed > 0 else "calculating speed"
                report.progress(
                    fraction,
                    "Downloading recordings",
                    f"{name} — {self.engine.human(have)} / {self.engine.human(total)} — {speed_text}",
                )

            def reconnect_prompt(reason: str, attempt: int, name: str) -> bool:
                return report.ask_user(
                    "Falcon connection interrupted",
                    f"The download of {name} was interrupted.\n\n"
                    "Check that the Falcon is still powered on and connected to the same Wi-Fi network.\n\n"
                    f"Attempt: {attempt}\nDetails: {reason}\n\nTry again?",
                    default_answer=False,
                )

            try:
                video_result = self.engine.download(
                    camera.ip_address,
                    recording.remote_path,
                    str(target / filename),
                    progress=transfer_progress,
                    cancel=cancel,
                    log=lambda message: report.log("WARNING", str(message)),
                    reconnect_prompt=lambda reason, attempt: reconnect_prompt(reason, attempt, filename),
                )

                sidecars = recording.sidecar_files
                for sidecar in sidecars:
                    cancel.raise_if_cancelled()
                    sidecar_path = f"/{recording.day}/.data/{sidecar}"
                    report.progress(
                        completed_bytes / total_bytes,
                        "Downloading camera sidecar files",
                        f"{filename} — downloading .data/{sidecar}",
                    )
                    self.engine.download(
                        camera.ip_address,
                        sidecar_path,
                        str(target / ".data" / sidecar),
                        progress=lambda have, total, speed, name=sidecar: report.progress(
                            completed_bytes / total_bytes,
                            "Downloading camera sidecar files",
                            f".data/{name} — {self.engine.human(have)} / {self.engine.human(total)}",
                        ),
                        cancel=cancel,
                        log=lambda message: report.log("WARNING", str(message)),
                        reconnect_prompt=lambda reason, attempt, name=sidecar: reconnect_prompt(reason, attempt, name),
                    )

                status = "already_present" if video_result == "saltato" else "downloaded"
                outcomes.append(DownloadItemResult(filename=filename, status=status))
                report.log("INFO", f"{filename}: {status.replace('_', ' ')}; {len(sidecars)} sidecar file(s) checked.")
            except TaskCancelled:
                raise
            except self.engine.Cancelled as exc:
                raise TaskCancelled("Camera download cancelled by the user.") from exc
            except Exception as exc:
                outcomes.append(DownloadItemResult(filename=filename, status="failed", error=str(exc)))
                report.log("ERROR", f"{filename}: download failed: {exc}")

            completed_bytes += video_size
            report.progress(
                min(1.0, completed_bytes / total_bytes),
                "Download complete" if index == total_items - 1 else "Downloading recordings",
                f"Finished {index + 1} of {total_items} selected recording(s).",
            )

        result = DownloadBatchResult(destination=target, items=tuple(outcomes))
        report.log(
            "INFO",
            f"Download batch finished: {result.succeeded_count} successful, {result.failed_count} failed.",
        )
        return result

    @staticmethod
    def _video_present(destination: Path, recording: Recording) -> bool:
        video = destination / recording.filename
        if not video.is_file():
            return False
        if recording.size_bytes is not None and video.stat().st_size != recording.size_bytes:
            return False
        return True
