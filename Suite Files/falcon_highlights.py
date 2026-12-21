#!/usr/bin/env python3
"""
Falcon Highlights
Create MP4 highlight clips from XbotGo Falcon .mark events, validated against .track.

Python: 3.9+
External dependency: FFmpeg + ffprobe available on PATH.
"""
from __future__ import annotations

import argparse
import bisect
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import queue
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CONFIG_NAME = "falcon_highlights_config.json"
DEFAULT_CONFIG: Dict[str, Any] = {
    "before_seconds": 10,
    "after_seconds": 3,
    "highlight_merge_gap_seconds": 8,
    "marker_types": ["click"],
    "include_start_marker": False,
    "output_folder": "highlights",
    "encoding": "accurate",
    "accurate_video_codec": "libx264",
    "accurate_preset": "veryfast",
    "accurate_crf": 18,
    "audio_codec": "aac",
    "audio_bitrate": "192k",
    "overwrite": False,
    "require_track_file": True,
    "track_max_match_delta_seconds": 0.15,
    "track_header_pattern": r"^UTC(?P<time>\d{2}:\d{2}:\d{2}\.\d+)\s+fps(?P<fps>\d+)\s+Frame(?P<frame>\d+)",
    "mark_time_field": "time",
    "mark_type_field": "type",
    "mark_time_multiplier": 1.0,
    "track_time_format": "%H:%M:%S.%f",
    "write_manifest": True
}

HEADER_DEFAULT = re.compile(DEFAULT_CONFIG["track_header_pattern"])


class FalconHighlightsError(Exception):
    pass


class HighlightsCancelled(FalconHighlightsError):
    """Raised when the user stops clip generation."""
    pass


def load_config(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        raise FalconHighlightsError(
            f"Configuration file not found: {path}\n"
            f"Place {CONFIG_NAME} beside this program or pass --config."
        )
    try:
        user_cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FalconHighlightsError(f"Could not read configuration {path}: {exc}")
    if not isinstance(user_cfg, dict):
        raise FalconHighlightsError("Configuration must be a JSON object.")
    # Settings are kept in the suite's single configuration file.
    if isinstance(user_cfg.get("highlights"), dict):
        user_cfg = user_cfg["highlights"]
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(user_cfg)
    # The current Falcon workflow uses click events; keep support for the
    # optional start marker, but ignore obsolete/custom marker-type settings.
    cfg["marker_types"] = ["click"]
    for key in ("before_seconds", "after_seconds"):
        try:
            cfg[key] = float(cfg[key])
        except (TypeError, ValueError):
            raise FalconHighlightsError(f"{key} must be a number.")
        if cfg[key] < 0:
            raise FalconHighlightsError(f"{key} cannot be negative.")
    try:
        cfg["highlight_merge_gap_seconds"] = float(cfg.get("highlight_merge_gap_seconds", 0))
    except (TypeError, ValueError):
        raise FalconHighlightsError("highlight_merge_gap_seconds must be numeric.")
    if cfg["highlight_merge_gap_seconds"] < 0:
        raise FalconHighlightsError("highlight_merge_gap_seconds cannot be negative.")
    if cfg["encoding"] not in ("copy", "accurate"):
        raise FalconHighlightsError("encoding must be 'copy' or 'accurate'.")
    if not isinstance(cfg["marker_types"], list) or not all(isinstance(x, str) for x in cfg["marker_types"]):
        raise FalconHighlightsError("marker_types must be a JSON array of strings.")
    try:
        cfg["track_max_match_delta_seconds"] = float(cfg["track_max_match_delta_seconds"])
    except (TypeError, ValueError):
        raise FalconHighlightsError("track_max_match_delta_seconds must be numeric.")
    if cfg["track_max_match_delta_seconds"] < 0:
        raise FalconHighlightsError("track_max_match_delta_seconds cannot be negative.")
    return cfg


def sidecar_paths(video_path: Path, data_dir: Optional[Path] = None) -> Dict[str, Path]:
    folder = data_dir if data_dir else video_path.parent / ".data"
    stem = video_path.stem
    return {
        "folder": folder,
        "mark": folder / f"{stem}.mark",
        "track": folder / f"{stem}.track",
        "vdata": folder / f"{stem}.vdata",
    }


def marker_edits_path(video_path: Path, data_dir: Optional[Path] = None) -> Path:
    """Separate editable marker overlay; the original Falcon .mark is never changed."""
    sidecars = sidecar_paths(Path(video_path), data_dir)
    return sidecars["folder"] / f"{Path(video_path).stem}.mark.edits.json"


def load_marker_events(video_path: Path, config_path: Path, data_dir: Optional[Path] = None):
    """Load the effective markers, preferring a user-edited overlay when present."""
    cfg = load_config(config_path)
    sidecars = sidecar_paths(Path(video_path), data_dir)
    edits = marker_edits_path(Path(video_path), data_dir)
    if edits.is_file():
        try:
            raw = json.loads(edits.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise FalconHighlightsError(f"Could not read edited marker list {edits}: {exc}")
        if not isinstance(raw, list):
            raise FalconHighlightsError(f"Edited marker list must be a JSON array: {edits}")
        events = []
        for index, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                continue
            try:
                marker_index = int(item.get("marker_index", index))
                marker_time = float(item.get("time_seconds"))
            except (TypeError, ValueError):
                continue
            marker_type = str(item.get("type", "click")).strip()
            if marker_time < 0 or not marker_type:
                continue
            if marker_type == "start" and not cfg.get("include_start_marker", False):
                continue
            if marker_type not in cfg["marker_types"] and not (marker_type == "start" and cfg.get("include_start_marker", False)):
                continue
            events.append({"marker_index": marker_index, "type": marker_type, "time_seconds": marker_time})
        if not events:
            raise FalconHighlightsError("The edited marker list contains no usable markers for the current marker-type settings.")
        events.sort(key=lambda x: (x["time_seconds"], x["marker_index"]))
        return cfg, events, sidecars, edits
    events = parse_mark_file(sidecars["mark"], cfg)
    return cfg, events, sidecars, edits


def save_marker_events(path: Path, events: List[Dict[str, Any]]) -> None:
    """Persist marker edits separately from the original camera sidecar."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = []
    for index, event in enumerate(events, start=1):
        clean.append({
            "marker_index": int(event.get("marker_index", index)),
            "type": str(event.get("type", "click")),
            "time_seconds": round(float(event["time_seconds"]), 3),
        })
    clean.sort(key=lambda x: (x["time_seconds"], x["marker_index"]))
    path.write_text(json.dumps(clean, indent=2), encoding="utf-8")


def parse_mark_file(path: Path, cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FalconHighlightsError(f"Could not parse marker file {path}: {exc}")
    if not isinstance(data, list):
        raise FalconHighlightsError("The .mark file did not contain a JSON array.")
    events = []
    time_field = cfg["mark_time_field"]
    type_field = cfg["mark_type_field"]
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            continue
        event_type = item.get(type_field)
        raw_time = item.get(time_field)
        try:
            marker_time = float(raw_time)
        except (TypeError, ValueError):
            continue
        if marker_time < 0:
            continue
        if event_type == "start" and not cfg.get("include_start_marker", False):
            continue
        if event_type not in cfg["marker_types"] and not (event_type == "start" and cfg.get("include_start_marker", False)):
            continue
        events.append({
            "marker_index": index,
            "type": str(event_type),
            "time_seconds": marker_time,
        })
    events.sort(key=lambda x: (x["time_seconds"], x["marker_index"]))
    if not events:
        raise FalconHighlightsError(
            "No usable markers found. Check marker_types/include_start_marker in the config."
        )
    return events


def parse_clock_seconds(value: str, time_format: str) -> float:
    parsed = dt.datetime.strptime(value, time_format)
    return parsed.hour * 3600 + parsed.minute * 60 + parsed.second + parsed.microsecond / 1_000_000


def read_track_file(path: Path, cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], float, float]:
    try:
        pattern = re.compile(cfg["track_header_pattern"])
    except (TypeError, re.error) as exc:
        raise FalconHighlightsError(f"Invalid track_header_pattern in config: {exc}")
    points: List[Dict[str, Any]] = []
    first_clock = None
    previous_clock = None
    day_offset = 0.0
    try:
        with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
            for line in handle:
                match = pattern.search(line)
                if not match:
                    continue
                try:
                    clock = parse_clock_seconds(match.group("time"), cfg.get("track_time_format", "%H:%M:%S.%f"))
                    frame = int(match.group("frame"))
                    fps = int(match.group("fps"))
                except (ValueError, KeyError):
                    continue
                if previous_clock is not None and clock < previous_clock:
                    # Track log crossed midnight.
                    day_offset += 86400.0
                absolute_clock = clock + day_offset
                if first_clock is None:
                    first_clock = absolute_clock
                elapsed = absolute_clock - first_clock
                points.append({
                    "elapsed_seconds": elapsed,
                    "frame": frame,
                    "fps": fps,
                    "clock": match.group("time"),
                })
                previous_clock = clock
    except OSError as exc:
        raise FalconHighlightsError(f"Could not read track file {path}: {exc}")
    if len(points) < 2:
        raise FalconHighlightsError(
            "Could not recognise the .track format. Check track_header_pattern in the config."
        )
    elapsed_values = [p["elapsed_seconds"] for p in points]
    return points, elapsed_values[-1], float(points[0]["fps"])


def match_markers_to_track(
    events: List[Dict[str, Any]],
    points: List[Dict[str, Any]],
    max_delta: float
) -> List[Dict[str, Any]]:
    elapsed = [p["elapsed_seconds"] for p in points]
    matched = []
    for event in events:
        target = event["time_seconds"]
        pos = bisect.bisect_left(elapsed, target)
        candidates = [i for i in (pos - 1, pos) if 0 <= i < len(points)]
        best = min(candidates, key=lambda i: abs(elapsed[i] - target))
        point = points[best]
        delta = abs(point["elapsed_seconds"] - target)
        if delta > max_delta:
            raise FalconHighlightsError(
                f"Marker {event['marker_index']} at {target:.3f}s has no matching track frame "
                f"within {max_delta:.3f}s (nearest difference {delta:.3f}s). "
                "Check whether this firmware changed the .mark/.track time relationship."
            )
        matched_event = dict(event)
        matched_event.update({
            "track_frame": point["frame"],
            "track_fps": point["fps"],
            "track_clock": point["clock"],
            "track_match_delta_ms": round(delta * 1000, 3),
        })
        matched.append(matched_event)
    return matched


def read_vdata_duration(path: Path) -> Optional[float]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        value = float(data.get("duration"))
        return value if value > 0 else None
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return None


def probe_video_duration(video_path: Path, ffprobe_path: Optional[str | Path] = None) -> float:
    ffprobe = str(ffprobe_path) if ffprobe_path is not None else shutil.which("ffprobe")
    if not ffprobe:
        raise FalconHighlightsError(
            "ffprobe was not found on PATH. Install FFmpeg and ensure its bin folder is on PATH."
        )
    command = [
        ffprobe, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)
    ]
    run_options = {"capture_output": True, "text": True, "check": False}
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
        run_options["startupinfo"] = startupinfo
        run_options["creationflags"] = subprocess.CREATE_NO_WINDOW
    result = subprocess.run(command, **run_options)
    if result.returncode != 0:
        raise FalconHighlightsError(
            "ffprobe could not read the MP4:\n" + (result.stderr.strip() or "Unknown ffprobe error")
        )
    try:
        duration = float(result.stdout.strip())
    except ValueError:
        raise FalconHighlightsError("ffprobe did not return a usable video duration.")
    if duration <= 0:
        raise FalconHighlightsError("The MP4 duration is zero or invalid.")
    return duration


def format_time(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:03d}"


def safe_stem(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def previous_manifest_clip_paths(manifest_path: Path, source_video: Path, output_dir: Path) -> set:
    """Return only clip files owned by this source's previous manifest in this output folder."""
    manifest_path=Path(manifest_path)
    source_video=Path(source_video).expanduser().resolve()
    output_dir=Path(output_dir).expanduser().resolve()
    try:
        manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError,ValueError,json.JSONDecodeError):
        return set()
    if not isinstance(manifest,dict):
        return set()
    try:
        previous_source=Path(str(manifest.get("source_video",""))).expanduser().resolve()
    except (OSError,ValueError):
        return set()
    if previous_source != source_video:
        return set()
    prefix=safe_stem(source_video.stem)+"_highlight_"
    owned=set()
    for item in manifest.get("clips",[]):
        if not isinstance(item,dict):
            continue
        raw_path=item.get("output_path")
        if not raw_path and item.get("output_name"):
            raw_path=output_dir/str(item["output_name"])
        if not raw_path:
            continue
        candidate=Path(raw_path).expanduser()
        try:
            if candidate.suffix.lower() != ".mp4" or not candidate.name.startswith(prefix):
                continue
            if candidate.parent.resolve() != output_dir:
                continue
        except (OSError,ValueError):
            continue
        owned.add(candidate)
    return owned


def build_clip_jobs(
    video_path: Path,
    events: List[Dict[str, Any]],
    duration: float,
    cfg: Dict[str, Any], log=None
) -> List[Dict[str, Any]]:
    """Build clip jobs and merge overlapping/nearby marker windows."""
    try:
        merge_gap = float(cfg.get("highlight_merge_gap_seconds", 0))
    except (TypeError, ValueError):
        raise FalconHighlightsError("highlight_merge_gap_seconds must be numeric.")
    if merge_gap < 0:
        raise FalconHighlightsError("highlight_merge_gap_seconds cannot be negative.")

    windows = []
    for event in sorted(events, key=lambda item: (item["time_seconds"], item.get("marker_index", 0))):
        marker_time = event["time_seconds"]
        if marker_time > duration:
            warning = (f"WARNING: marker {event['marker_index']} at {marker_time:.3f}s is beyond "
                       f"the MP4 duration ({duration:.3f}s); skipping.")
            if callable(log):
                log(warning)
            else:
                print(warning)
            continue
        start = max(0.0, marker_time - cfg["before_seconds"])
        end = min(duration, marker_time + cfg["after_seconds"])
        if end <= start:
            continue
        item = dict(event)
        item["clip_start_seconds"] = round(start, 3)
        item["clip_end_seconds"] = round(end, 3)
        item["merged_marker_indices"] = [event.get("marker_index")]
        if windows and marker_time <= windows[-1]["clip_end_seconds"] + merge_gap:
            # Keep the earliest start and extend to the latest after-window.
            windows[-1]["clip_end_seconds"] = max(windows[-1]["clip_end_seconds"], round(end, 3))
            windows[-1]["merged_marker_indices"].append(event.get("marker_index"))
            windows[-1]["merged_marker_count"] = len(windows[-1]["merged_marker_indices"])
        else:
            item["merged_marker_count"] = 1
            windows.append(item)

    jobs = []
    for number, item in enumerate(windows, start=1):
        marker_time = item["time_seconds"]
        whole = int(marker_time)
        hours, remainder = divmod(whole, 3600)
        minutes, seconds = divmod(remainder, 60)
        label = f"{hours:02d}h{minutes:02d}m{seconds:02d}s"
        output_name = f"{safe_stem(video_path.stem)}_highlight_{number:03d}_{label}.mp4"
        item.update({
            "clip_number": number,
            "clip_duration_seconds": round(item["clip_end_seconds"] - item["clip_start_seconds"], 3),
            "output_name": output_name,
        })
        jobs.append(item)
    return jobs


def make_ffmpeg_command(
    ffmpeg: str,
    input_path: Path,
    output_path: Path,
    job: Dict[str, Any],
    cfg: Dict[str, Any]
) -> List[str]:
    start = job["clip_start_seconds"]
    length = job["clip_duration_seconds"]
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error",
    ]
    if cfg.get("overwrite", False):
        command.append("-y")
    else:
        command.append("-n")
    # Input seeking is fast. In accurate mode FFmpeg decodes/discards up to the requested frame.
    command += ["-ss", f"{start:.3f}", "-i", str(input_path), "-t", f"{length:.3f}",
                "-map", "0:v:0", "-map", "0:a?"]
    if cfg["encoding"] == "copy":
        command += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
    else:
        command += [
            "-c:v", str(cfg.get("accurate_video_codec", "libx264")),
            "-preset", str(cfg.get("accurate_preset", "veryfast")),
            "-crf", str(cfg.get("accurate_crf", 18)),
            "-c:a", str(cfg.get("audio_codec", "aac")),
            "-b:a", str(cfg.get("audio_bitrate", "192k")),
            "-movflags", "+faststart",
        ]
    command.append(str(output_path))
    return command


def run(input_video: Path, config_path: Path, data_dir: Optional[Path], dry_run: bool,
        progress_callback=None, log_callback=None, cancel_event=None,
        ffmpeg_path: Optional[str | Path] = None,
        ffprobe_path: Optional[str | Path] = None,
        console_output: bool = True) -> int:
    def emit(message, level="INFO"):
        text=str(message)
        if callable(log_callback):
            # Logging handlers add the timestamp/level/logger prefix. Remove
            # decorative leading newlines so every message stays on that line.
            text = text.strip()
            try:
                log_callback(text)
            except Exception:
                pass
        elif console_output:
            print(text)

    def check_cancelled():
        if cancel_event is not None and cancel_event.is_set():
            raise HighlightsCancelled("Clip generation stopped by user.")

    check_cancelled()
    cfg = load_config(config_path)
    if not input_video.is_file():
        raise FalconHighlightsError(f"MP4 not found: {input_video}")
    if input_video.suffix.lower() != ".mp4":
        raise FalconHighlightsError("Input must be an .mp4 file.")

    sidecars = sidecar_paths(input_video, data_dir)
    for key in ("mark", "track"):
        if not sidecars[key].is_file():
            if key == "track" and not cfg.get("require_track_file", True):
                emit(f"WARNING: .track not found: {sidecars[key]}; proceeding without track validation.")
            else:
                raise FalconHighlightsError(
                    f"Required .{key} file not found: {sidecars[key]}\n"
                    "Expected the Falcon Sync layout: <date>/.data/<video-stem>." + key
                )

    edits_path = marker_edits_path(input_video, data_dir)
    if edits_path.is_file():
        try:
            edited = json.loads(edits_path.read_text(encoding="utf-8-sig"))
            events = []
            if not isinstance(edited, list):
                raise ValueError("edited marker file is not an array")
            for index, item in enumerate(edited, start=1):
                if not isinstance(item, dict):
                    continue
                marker_time = float(item.get("time_seconds"))
                marker_type = str(item.get("type", "click"))
                marker_index = int(item.get("marker_index", index))
                if marker_time < 0 or (marker_type not in cfg["marker_types"] and not (marker_type == "start" and cfg.get("include_start_marker", False))):
                    continue
                events.append({"marker_index": marker_index, "type": marker_type, "time_seconds": marker_time})
            events.sort(key=lambda x: (x["time_seconds"], x["marker_index"]))
            if not events:
                raise FalconHighlightsError("The edited marker list contains no usable markers for the current marker-type settings.")
            emit(f"Loaded {len(events)} edited marker point(s) from {edits_path}.")
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise FalconHighlightsError(f"Could not load edited marker points {edits_path}: {exc}")
    else:
        events = parse_mark_file(sidecars["mark"], cfg)
    track_points: List[Dict[str, Any]] = []
    track_duration = None
    if sidecars["track"].is_file():
        track_points, track_duration, track_fps = read_track_file(sidecars["track"], cfg)
        events = match_markers_to_track(events, track_points, cfg["track_max_match_delta_seconds"])
        emit(
            f"Track: {len(track_points):,} frames, {track_fps:g} FPS, "
            f"{format_time(track_duration)} timeline."
        )

    vdata_duration = read_vdata_duration(sidecars["vdata"])
    try:
        video_duration = probe_video_duration(input_video, ffprobe_path=ffprobe_path)
        duration_source = "ffprobe"
    except FalconHighlightsError:
        if vdata_duration is None:
            raise
        video_duration = vdata_duration
        duration_source = "vdata fallback"
        emit("WARNING: ffprobe duration unavailable; using the duration in .vdata.")

    if track_duration is not None and track_duration > video_duration + 1.0:
        emit(
            f"WARNING: .track timeline is {track_duration - video_duration:.1f}s longer than "
            f"the MP4 ({duration_source}: {video_duration:.1f}s). MP4 duration will be used "
            "and out-of-range markers will be skipped."
        )
    if vdata_duration is not None and abs(vdata_duration - video_duration) > 2.0:
        emit(
            f"WARNING: .vdata duration ({vdata_duration:.1f}s) differs from MP4 duration "
            f"({video_duration:.1f}s). Using the MP4 duration."
        )

    jobs = build_clip_jobs(input_video, events, video_duration, cfg, log=lambda m: emit(m, "WARNING"))
    if not jobs:
        raise FalconHighlightsError("No markers fall within the MP4 duration.")
    source_marker_count = sum(1 for event in events if event["time_seconds"] <= video_duration)
    output_clip_count = len(jobs)
    merged_marker_count = sum(max(0, len(job.get("merged_marker_indices", [])) - 1) for job in jobs)

    output_dir = input_video.parent / str(cfg["output_folder"])
    if not output_dir.is_absolute():
        output_dir = (input_video.parent / output_dir).resolve()
    emit(f"\nVideo duration: {format_time(video_duration)}")
    emit(f"Source markers selected: {source_marker_count}")
    emit(f"Highlight clips after merging: {output_clip_count}")
    emit(f"Markers merged into existing clips: {merged_marker_count}")
    emit(f"Clip window: {cfg['before_seconds']:g}s before + {cfg['after_seconds']:g}s after")
    emit(f"Encoding: {cfg['encoding']}")
    emit(f"Output: {output_dir}")

    for job in jobs:
        emit(
            f"Clip {job['clip_number']} | Marker {job['marker_index']} "
            f"{job['type']} at {format_time(job['time_seconds'])} "
            f"(track frame {job.get('track_frame', 'n/a')}, "
            f"match ±{job.get('track_match_delta_ms', 'n/a')} ms) "
            f"-> {job['output_name']} [{format_time(job['clip_start_seconds'])} - "
            f"{format_time(job['clip_end_seconds'])}]"
        )

    if dry_run:
        emit("\nDry run only; no clips were created.")
        return 0

    ffmpeg = str(ffmpeg_path) if ffmpeg_path is not None else shutil.which("ffmpeg")
    if not ffmpeg:
        raise FalconHighlightsError(
            "ffmpeg was not found on PATH. Install FFmpeg and ensure its bin folder is on PATH."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / f"{safe_stem(input_video.stem)}_highlights_manifest.json"
    previous_outputs = previous_manifest_clip_paths(manifest_path,input_video,output_dir)
    manifest = {
        "source_video": str(input_video.resolve()),
        "source_marker_count": source_marker_count,
        "output_clip_count": output_clip_count,
        "merged_marker_count": merged_marker_count,
        "video_duration_seconds": video_duration,
        "duration_source": duration_source,
        "track_duration_seconds": track_duration,
        "settings": {
            "before_seconds": cfg["before_seconds"],
            "after_seconds": cfg["after_seconds"],
            "encoding": cfg["encoding"],
        },
        "clips": [],
    }

    for job in jobs:
        check_cancelled()
        output_path = output_dir / job["output_name"]
        if output_path.exists() and not cfg.get("overwrite", False):
            emit(f"SKIP (already exists): {output_path.name}")
            job_result = "already_exists"
            if progress_callback:
                progress_callback(job["clip_number"], len(jobs), 1.0,
                                  sum(1 for x in manifest["clips"] if x["status"] in ("created", "already_exists")))
        else:
            working_path = output_path.with_name(output_path.stem + ".partial" + output_path.suffix)
            try:
                working_path.unlink()
            except OSError:
                pass
            command = make_ffmpeg_command(ffmpeg, input_video, working_path, job, cfg)
            emit(f"\nCreating {output_path.name} ...")
            # FFmpeg progress is emitted as machine-readable key/value lines.
            command[1:1] = ["-progress", "pipe:1", "-nostats"]
            proc = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                universal_newlines=True,
                bufsize=1,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            clip_duration = float(job["clip_duration_seconds"])
            last_fraction = 0.0
            lines = queue.Queue()
            stderr_parts = []
            def read_stdout():
                try:
                    for output_line in proc.stdout:
                        lines.put(output_line)
                finally:
                    lines.put(None)
            def read_stderr():
                try:
                    stderr_parts.extend(proc.stderr.readlines())
                except Exception:
                    pass
            stdout_thread = threading.Thread(target=read_stdout, daemon=True)
            stderr_thread = threading.Thread(target=read_stderr, daemon=True)
            stdout_thread.start()
            stderr_thread.start()
            stdout_done = False
            try:
                while not stdout_done or proc.poll() is None:
                    if cancel_event is not None and cancel_event.is_set():
                        proc.terminate()
                        try:
                            proc.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            proc.kill(); proc.wait()
                        try:
                            working_path.unlink()
                        except OSError:
                            pass
                        raise HighlightsCancelled("Clip generation stopped by user.")
                    try:
                        line = lines.get(timeout=0.1)
                    except queue.Empty:
                        continue
                    if line is None:
                        stdout_done = True
                        continue
                    if line.startswith("out_time_ms="):
                        try:
                            elapsed = int(line.split("=", 1)[1]) / 1_000_000
                            last_fraction = max(0.0, min(1.0, elapsed / clip_duration))
                            if progress_callback:
                                progress_callback(job["clip_number"], len(jobs), last_fraction,
                                                  sum(1 for x in manifest["clips"] if x["status"] in ("created", "already_exists")))
                        except (ValueError, ZeroDivisionError):
                            pass
                return_code = proc.wait()
            except HighlightsCancelled:
                raise
            finally:
                # The process has exited (or was terminated); let both pipe readers
                # drain before closing the streams so cancellation cannot leak threads.
                stdout_thread.join(timeout=1)
                stderr_thread.join(timeout=1)
                for stream in (proc.stdout, proc.stderr):
                    try: stream.close()
                    except Exception: pass
            stderr_text = "".join(stderr_parts)
            if return_code != 0:
                try:
                    working_path.unlink()
                except OSError:
                    pass
                error_text = (stderr_text or "Unknown FFmpeg error").strip()
                raise FalconHighlightsError(
                    f"FFmpeg failed for marker {job['marker_index']}:\n{error_text}"
                )
            if not working_path.is_file() or working_path.stat().st_size <= 0:
                raise FalconHighlightsError(f"FFmpeg did not create a complete clip: {output_path.name}")
            import os
            os.replace(working_path, output_path)
            job_result = "created"
            emit("  DONE")
            if progress_callback:
                progress_callback(job["clip_number"], len(jobs), 1.0,
                                  sum(1 for x in manifest["clips"] if x["status"] in ("created", "already_exists")))
        manifest["clips"].append({
            **job,
            "output_path": str(output_path.resolve()),
            "status": job_result,
        })

    if cfg.get("write_manifest", True):
        current_outputs={(output_dir / job["output_name"]).resolve() for job in jobs}
        for stale_path in sorted(previous_outputs-current_outputs,key=lambda item:str(item).casefold()):
            if stale_path.is_file():
                try:
                    stale_path.unlink()
                    emit(f"Removed obsolete clip from previous marker plan: {stale_path.name}")
                except OSError as exc:
                    raise FalconHighlightsError(
                        f"Could not remove obsolete clip from the previous marker plan: {stale_path}. "
                        "The Combined Highlights export has been stopped to avoid including stale clips. "
                        f"Close any application using the file and retry. Details: {exc}"
                    ) from exc
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        emit(f"\nManifest written: {manifest_path}")
    emit(f"\nFinished. {len(jobs)} highlight clips processed.")
    if cfg["encoding"] == "copy":
        emit("NOTE: stream-copy mode is fast and lossless, but clip boundaries may snap to nearby keyframes.")
        emit("For frame-accurate boundaries, change encoding to 'accurate' in the config (this re-encodes clips).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create highlight clips from XbotGo Falcon .mark events, validated against .track."
    )
    parser.add_argument("video", type=Path, help="Path to the Falcon MP4 recording.")
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name(CONFIG_NAME),
                        help=f"Config JSON (default: {CONFIG_NAME} beside this program).")
    parser.add_argument("--data-dir", type=Path, default=None,
                        help="Sidecar folder (default: .data beside the MP4).")
    parser.add_argument("--dry-run", action="store_true",
                        help="List marker/clip times and validate sidecars without creating MP4 clips.")
    args = parser.parse_args()
    try:
        return run(args.video.expanduser().resolve(), args.config.expanduser().resolve(),
                   args.data_dir.expanduser().resolve() if args.data_dir else None, args.dry_run)
    except FalconHighlightsError as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped by user.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())