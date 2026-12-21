#!/usr/bin/env python3
"""Single-pass, source-profile-aware FFmpeg exporter for Falcon highlights."""
from __future__ import annotations
import json, math, shutil, subprocess, threading, queue, os, time, tempfile
from fractions import Fraction
from pathlib import Path

TRANSITIONS = {
    "Cross dissolve": "fade",
    "Fade through black": "fadeblack",
    "Slide left": "slideleft",
    "Slide right": "slideright",
    "Zoom in": "zoomin",
    "Wipe": "wipeleft",
    "None": "none",
}

class ExportError(Exception):
    pass


class ExportCancelled(ExportError):
    """Raised when the user stops combined-highlight rendering."""
    pass


_CANCEL_CONTEXT = threading.local()


def _tool_path(name):
    """Resolve bundled tool overrides supplied by the native V4 service."""
    override = getattr(_CANCEL_CONTEXT, f"{name}_path", None)
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file():
            return str(candidate)
        raise ExportError(f"Configured {name} executable was not found: {candidate}")
    return shutil.which(name)


def _check_cancelled():
    event = getattr(_CANCEL_CONTEXT, "event", None)
    if event is not None and event.is_set():
        raise ExportCancelled("Combined highlights export stopped by user.")

def _hidden_process_options():
    """Keep FFmpeg/FFprobe child processes from flashing console windows on Windows."""
    if os.name != "nt":
        return {}
    startup_info = subprocess.STARTUPINFO()
    startup_info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup_info.wShowWindow = subprocess.SW_HIDE
    return {
        "creationflags": subprocess.CREATE_NO_WINDOW,
        "startupinfo": startup_info,
    }


def _run(cmd):
    """Run short FFmpeg/FFprobe commands while keeping the Stop button responsive."""
    _check_cancelled()
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        **_hidden_process_options(),
    )
    try:
        while True:
            _check_cancelled()
            try:
                stdout, stderr = proc.communicate(timeout=0.25)
                break
            except subprocess.TimeoutExpired:
                continue
    except ExportCancelled:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
        raise
    if proc.returncode:
        raise ExportError((stderr or stdout or "FFmpeg failed").strip()[-5000:])
    return stdout.strip()

def _probe(path):
    ffprobe = _tool_path("ffprobe")
    if not ffprobe:
        raise ExportError("ffprobe not found. Install FFmpeg and add its bin folder to PATH.")
    raw = _run([ffprobe, "-v", "error", "-show_streams", "-show_format",
                "-of", "json", str(path)])
    data = json.loads(raw)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video:
        raise ExportError(f"No video stream found: {path}")
    duration = float(data.get("format", {}).get("duration") or video.get("duration") or 0)
    if duration <= 0:
        raise ExportError(f"Could not read video duration: {path}")
    width, height = int(video["width"]), int(video["height"])
    try:
        fps = Fraction(video.get("avg_frame_rate") or video.get("r_frame_rate") or "30/1")
        if fps <= 0: fps = Fraction(30, 1)
    except (ValueError, ZeroDivisionError):
        fps = Fraction(30, 1)
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))
    return {"duration": duration, "width": width, "height": height,
            "fps": fps, "has_audio": has_audio}

def _probe_audio_duration(path):
    raw = _run([_tool_path("ffprobe"), "-v", "error", "-show_format",
                "-of", "json", str(path)])
    data = json.loads(raw)
    duration = float(data.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise ExportError(f"Could not read music duration: {path}")
    return duration

def _transition_midpoints(highlight_info, transition, overlap, intro_duration=0.0):
    """Absolute timeline positions at the centre of each highlight transition."""
    if transition == "none" or len(highlight_info) < 2:
        return []
    points = []
    accumulated = highlight_info[0]["duration"]
    for info in highlight_info[1:]:
        points.append(intro_duration + accumulated - overlap / 2.0)
        accumulated += info["duration"] - overlap
    return points

def _music_restart_schedule(total_duration, music_duration, transition_midpoints):
    """Choose the last transition midpoint before each MP3's natural end.

    If a cycle contains no transition before the track ends, defer its restart
    to the first later transition rather than restarting mid-clip.
    """
    schedule = []
    start = 0.0
    eps = 1e-6
    while start < total_duration - eps:
        natural_end = start + music_duration
        # Do not schedule another restart if this copy of the track will still
        # be playing when the video ends. Only defer to a later transition
        # when the MP3 actually expires before the end of the output.
        if natural_end >= total_duration - eps:
            boundary = total_duration
        else:
            candidates = [p for p in transition_midpoints if p > start + eps]
            before_end = [p for p in candidates if p <= natural_end + eps]
            boundary = max(before_end) if before_end else (
                min(candidates) if candidates else min(natural_end, total_duration)
            )
            boundary = min(boundary, total_duration)
        if boundary <= start + eps:
            break
        schedule.append((start, boundary))
        start = boundary
    return schedule

def _report(status, message):
    if status: status(message)

def _progress(progress, value, message):
    if progress:
        try: progress(max(0.0, min(1.0, value)), message)
        except TypeError: progress(max(0.0, min(1.0, value)))

def _execute(cmd, expected_duration, progress=None, phase="Rendering"):
    _check_cancelled()
    cmd = list(cmd)
    cmd[1:1] = ["-loglevel", "error"]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    lines = queue.Queue()
    stderr_parts = []
    def read_stdout():
        try:
            for line in proc.stdout:
                lines.put(line)
        finally:
            lines.put(None)
    def read_stderr():
        try:
            stderr_parts.extend(proc.stderr.readlines())
        except Exception:
            pass
    stdout_thread = threading.Thread(target=read_stdout, daemon=True)
    stderr_thread = threading.Thread(target=read_stderr, daemon=True)
    stdout_thread.start(); stderr_thread.start()
    last = -1
    done = False
    try:
        while not done or proc.poll() is None:
            _check_cancelled()
            try:
                line = lines.get(timeout=0.1)
            except queue.Empty:
                continue
            if line is None:
                done = True
                continue
            if line.startswith("out_time_ms="):
                try:
                    frac = min(0.995, max(0.0, int(line.split("=", 1)[1]) /
                               1_000_000 / max(expected_duration, 0.001)))
                    pct = int(frac * 100)
                    if pct != last:
                        _progress(progress, frac, f"{phase}: {pct}%")
                        last = pct
                except (ValueError, ZeroDivisionError):
                    pass
        code = proc.wait()
    except ExportCancelled:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
        # FFmpeg writes directly to the final MP4; do not leave a truncated file.
        try:
            Path(str(cmd[-1])).unlink()
        except (OSError, TypeError):
            pass
        raise
    finally:
        if proc.poll() is None:
            proc.kill()
        try: proc.wait(timeout=1)
        except Exception: pass
        stdout_thread.join(timeout=1)
        stderr_thread.join(timeout=1)
        for stream in (proc.stdout, proc.stderr):
            try: stream.close()
            except Exception: pass
    stderr = "".join(stderr_parts)
    if code:
        try:
            Path(str(cmd[-1])).unlink()
        except OSError:
            pass
        raise ExportError((stderr or "FFmpeg failed").strip()[-5000:])

def _profile(infos):
    # If all inputs share a profile, this returns it unchanged. For mixed inputs,
    # use the largest width/height and highest frame rate so no source is downrated.
    width = max(x["width"] for x in infos)
    height = max(x["height"] for x in infos)
    width += width % 2
    height += height % 2
    fps = max(x["fps"] for x in infos)
    return width, height, fps

def _video_filter(input_index, label, width, height, fps):
    # Fit, don't crop: preserve the whole image and pad differing aspect ratios.
    return (f"[{input_index}:v:0]scale={width}:{height}:force_original_aspect_ratio=decrease:"
            f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
            f"fps={fps.numerator}/{fps.denominator},setsar=1,format=yuv420p,settb=AVTB"
            f"[{label}]")


def _nvenc_smoke_test(source, width, height, fps, video_bitrate, maxrate, bufsize):
    """Encode one second of a real highlight using the exact NVENC output profile.

    This verifies the installed FFmpeg build, driver and selected quality/rate-control
    options before the application starts the full combined export.
    """
    ffmpeg = _tool_path("ffmpeg") or "ffmpeg"
    rate = f"{fps.numerator}/{fps.denominator}"
    vf = (f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
          f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={rate},format=yuv420p")
    with tempfile.TemporaryDirectory(prefix="falcon_nvenc_test_") as temp_dir:
        test_output = Path(temp_dir) / "nvenc_smoke_test.mp4"
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
               "-ss", "0", "-i", str(source), "-t", "1.0", "-an",
               "-vf", vf, "-c:v", "h264_nvenc", "-preset", "slow",
               "-rc", "vbr", "-cq", "18",
               "-b:v", f"{video_bitrate}k", "-maxrate", f"{maxrate}k",
               "-bufsize", f"{bufsize}k", "-profile:v", "high",
               "-pix_fmt", "yuv420p", "-r", rate, "-movflags", "+faststart",
               str(test_output)]
        _run(cmd)
        if not test_output.is_file() or test_output.stat().st_size < 128:
            raise ExportError("NVIDIA NVENC smoke test did not produce a valid MP4.")


def _select_video_encoder(source, width, height, fps, settings, video_bitrate,
                          maxrate, bufsize, status=None):
    """Select NVENC only after a successful real-source encode; otherwise keep x264."""
    if not settings.get("use_gpu_encoding", False):
        _report(status, "NVIDIA GPU encoding is disabled in settings; using CPU libx264.")
        return "libx264"
    try:
        _nvenc_smoke_test(source, width, height, fps, video_bitrate, maxrate, bufsize)
    except ExportCancelled:
        raise
    except Exception as exc:
        detail = str(exc).strip().replace("\n", " ")
        if len(detail) > 500:
            detail = detail[-500:]
        _report(status, f"WARNING: NVIDIA NVENC compatibility test failed ({detail}); using CPU libx264 without changing the existing output settings.")
        return "libx264"
    _report(status, "NVIDIA NVENC compatibility test passed; using GPU H.264 encoding at the configured bitrate and output profile.")
    return "h264_nvenc"


def _cpu_fallback_command(cmd, preset):
    """Convert a previously built NVENC render command to the established x264 path."""
    cpu_cmd = list(cmd)
    cpu_cmd[cpu_cmd.index("h264_nvenc")] = "libx264"
    for option in ("-preset", "-rc", "-cq", "-profile:v"):
        while option in cpu_cmd:
            idx = cpu_cmd.index(option)
            del cpu_cmd[idx:idx + 2]
    codec_value_index = cpu_cmd.index("libx264")
    cpu_cmd[codec_value_index + 1:codec_value_index + 1] = ["-preset", preset]
    return cpu_cmd


def _video_encoder_args(encoder, preset, video_bitrate, maxrate, bufsize):
    """Keep the current CPU encoding arguments; use quality-capped VBR for NVENC."""
    if encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "slow", "-rc", "vbr", "-cq", "18",
                "-b:v", f"{video_bitrate}k", "-maxrate", f"{maxrate}k",
                "-bufsize", f"{bufsize}k", "-profile:v", "high"]
    return ["-c:v", "libx264", "-preset", preset,
            "-b:v", f"{video_bitrate}k", "-maxrate", f"{maxrate}k",
            "-bufsize", f"{bufsize}k"]

def _export_impl(
    clips_dir: Path,
    output: Path,
    settings: dict,
    progress=None,
    status=None,
    clip_paths=None,
):
    clips_dir, output = Path(clips_dir), Path(output)
    working_output = output.with_name(output.stem + ".building" + output.suffix)
    working_thumbnail = working_output.with_suffix(".jpg")
    for stale in (working_output, working_thumbnail):
        try: stale.unlink()
        except OSError: pass
    candidate_clips = (
        [Path(item).expanduser().resolve() for item in clip_paths]
        if clip_paths is not None
        else list(clips_dir.glob("*.mp4"))
    )
    clips = sorted(
        (path for path in candidate_clips if path.is_file() and path.suffix.lower() == ".mp4"),
        key=lambda p: p.name.casefold(),
    )
    if not clips:
        raise ExportError(f"No valid highlight MP4 clips found in {clips_dir}")
    if not _tool_path("ffmpeg"):
        raise ExportError("ffmpeg not found. Install FFmpeg or place its bin folder in the suite tools directory.")
    if not _tool_path("ffprobe"):
        raise ExportError("ffprobe not found. Install FFprobe or place its bin folder in the suite tools directory.")

    intro1 = Path(settings["intro_1"]).expanduser() if settings.get("intro_1") else None
    intro2 = Path(settings["intro_2"]).expanduser() if settings.get("intro_2") else None
    outro = Path(settings["outro"]).expanduser() if settings.get("outro") else None
    music = Path(settings["music_file"]).expanduser() if settings.get("music_file") else None
    for label, path in (("Intro 1", intro1), ("Intro 2", intro2), ("Outro", outro)):
        if path and not path.is_file():
            raise ExportError(f"{label} file not found: {path}")
    music_enabled = bool(settings.get("music_enabled", False))
    if music_enabled and (not music or not music.is_file()):
        raise ExportError("Background music is enabled but no valid music file is configured.")

    transition_name = settings.get("transition", "Cross dissolve")
    transition = TRANSITIONS.get(transition_name, "fade")
    overlap = float(settings.get("transition_seconds", 0.5)) if transition != "none" else 0.0
    if overlap < 0 or overlap > 3:
        raise ExportError("Transition duration must be between 0 and 3 seconds.")

    # Probe every source and choose a common profile that never downscales/downrates
    # the selected output below the largest source dimensions / highest source FPS.
    highlight_info = [_probe(p) for p in clips]
    intro_paths = [p for p in (intro1, intro2) if p]
    intro_info = [_probe(p) for p in intro_paths]
    outro_info = _probe(outro) if outro else None
    width, height, fps = _profile(highlight_info)

    # Crossfades overlap adjacent clips, so each transition shortens total runtime.
    for i, info in enumerate(highlight_info):
        if transition != "none" and overlap >= info["duration"]:
            raise ExportError(f"Transition ({overlap}s) must be shorter than every highlight clip.")
    highlight_duration = sum(x["duration"] for x in highlight_info)
    if transition != "none":
        highlight_duration -= overlap * (len(clips) - 1)
    intro_duration = sum(x["duration"] for x in intro_info)
    outro_duration = outro_info["duration"] if outro_info else 0.0
    total_duration = intro_duration + highlight_duration + outro_duration
    if total_duration <= 0:
        raise ExportError("Calculated output duration is invalid.")

    phase = lambda msg: _report(status, msg)
    phase(f"Analysing {len(clips)} highlights and selecting output profile…")
    phase(f"Selected output: {width}x{height} at {float(fps):g} fps")
    phase("Building one-pass 4K/source-resolution render…")

    cmd = [_tool_path("ffmpeg") or "ffmpeg", "-y"]
    all_video_paths = intro_paths + clips + ([outro] if outro else [])
    for path in all_video_paths:
        cmd += ["-i", str(path)]
    music_duration = _probe_audio_duration(music) if music_enabled else 0.0
    transition_midpoints = _transition_midpoints(
        highlight_info, transition, overlap, intro_duration
    )
    music_schedule = _music_restart_schedule(
        total_duration, music_duration, transition_midpoints
    ) if music_enabled else []
    music_input_indices = []
    if music_enabled:
        for _segment in music_schedule:
            music_input_indices.append(len(all_video_paths) + len(music_input_indices))
            cmd += ["-i", str(music)]

    filters = []
    # Input ordering: intros, highlight clips, optional outro, optional music.
    intro_count = len(intro_paths)
    highlight_start = intro_count
    outro_index = intro_count + len(clips) if outro else None
    for i, (path, info) in enumerate(zip(all_video_paths, intro_info + highlight_info + ([outro_info] if outro_info else []))):
        filters.append(_video_filter(i, f"vsrc{i}", width, height, fps))

    # Join highlights with requested transitions. Build the audio chain only when
    # original highlight audio is requested; otherwise its acrossfade outputs would
    # be unconnected in FFmpeg's filtergraph (the failure reported in v1.5).
    keep_original_audio = bool(settings.get("original_audio_enabled", True))
    current_v = f"vsrc{highlight_start}"
    current_a = None
    accumulated = highlight_info[0]["duration"]
    for i, info in enumerate(highlight_info):
        input_index = highlight_start + i
        if keep_original_audio:
            audio_label = f"ha{i}"
            if info["has_audio"]:
                filters.append(f"[{input_index}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=duration={info['duration']:.6f}[{audio_label}]")
            else:
                filters.append(f"anullsrc=r=48000:cl=stereo,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=duration={info['duration']:.6f}[{audio_label}]")
            if i == 0:
                current_a = audio_label
        if i > 0:
            next_v = f"vsrc{input_index}"
            out_v = f"hv{i}"
            if transition == "none":
                filters.append(f"[{current_v}][{next_v}]concat=n=2:v=1:a=0[{out_v}]")
                if keep_original_audio:
                    out_a = f"haout{i}"
                    filters.append(f"[{current_a}][{audio_label}]concat=n=2:v=0:a=1[{out_a}]")
                    current_a = out_a
                accumulated += info["duration"]
            else:
                filters.append(f"[{current_v}][{next_v}]xfade=transition={transition}:duration={overlap}:offset={accumulated-overlap:.6f}[{out_v}]")
                if keep_original_audio:
                    out_a = f"haout{i}"
                    filters.append(f"[{current_a}][{audio_label}]acrossfade=d={overlap:.6f}:c1=tri:c2=tri[{out_a}]")
                    current_a = out_a
                accumulated += info["duration"] - overlap
            current_v = out_v

    # Concatenate intro(s), highlights and outro as one video stream; no extra
    # transition is introduced at the Canva boundaries (matching previous behaviour).
    video_labels = [f"vsrc{i}" for i in range(intro_count)] + [current_v]
    if outro_index is not None:
        video_labels.append(f"vsrc{outro_index}")
    if len(video_labels) == 1:
        final_v = video_labels[0]
    else:
        filters.append("".join(f"[{x}]" for x in video_labels) +
                       f"concat=n={len(video_labels)}:v=1:a=0[vout]")
        final_v = "vout"

    audio_labels = []
    if keep_original_audio:
        delay_ms = int(intro_duration * 1000)
        filters.append(f"[{current_a}]adelay={delay_ms}:all=1,apad,atrim=duration={total_duration:.6f}[original]")
        audio_labels.append("original")
    if music_enabled:
        volume = float(settings.get("music_volume", 0.35))
        fade_seconds = max(0.0, float(settings.get("music_fade_out", 5)))
        music_segment_labels = []
        for segment_number, ((segment_start, segment_end), input_index) in enumerate(zip(music_schedule, music_input_indices)):
            segment_duration = segment_end - segment_start
            fade = min(fade_seconds, segment_duration)
            fade_start = max(0.0, segment_duration - fade)
            label = f"musicseg{segment_number}"
            # Each input starts the MP3 from its beginning. If no transition
            # exists before the natural end, silence is padded until the next
            # transition rather than restarting the song in the middle of a clip.
            filters.append(
                f"[{input_index}:a]aresample=48000,volume={volume},"
                f"atrim=duration={min(segment_duration, music_duration):.6f},"
                f"apad,atrim=duration={segment_duration:.6f},"
                f"afade=t=out:st={fade_start:.6f}:d={fade:.6f}[{label}]"
            )
            music_segment_labels.append(label)
        if len(music_segment_labels) == 1:
            filters.append(f"[{music_segment_labels[0]}]anull[music]")
        else:
            filters.append("".join(f"[{label}]" for label in music_segment_labels) +
                           f"concat=n={len(music_segment_labels)}:v=0:a=1[music]")
        audio_labels.append("music")
    if len(audio_labels) == 2:
        filters.append(f"[original][music]amix=inputs=2:duration=longest:dropout_transition=2,atrim=duration={total_duration:.6f}[aout]")
        final_a = "aout"
    elif len(audio_labels) == 1:
        filters.append(f"[{audio_labels[0]}]atrim=duration={total_duration:.6f}[aout]")
        final_a = "aout"
    else:
        final_a = None

    cmd += ["-filter_complex", ";".join(filters), "-map", f"[{final_v}]"]
    if final_a:
        cmd += ["-map", f"[{final_a}]", "-c:a", "aac", "-b:a", "192k", "-ar", "44100"]
    else:
        cmd += ["-an"]
    preset = settings.get("preset", "veryfast")
    # Use a controlled bitrate rather than CRF-only encoding. CRF 18 produced
    # unnecessarily large 4K files (80–100+ Mbps) for this workflow.
    video_bitrate = int(settings.get("video_bitrate_kbps", 27500))
    if not 5000 <= video_bitrate <= 100000:
        raise ExportError("Target video bitrate must be between 5,000 and 100,000 kbps.")
    maxrate = int(round(video_bitrate * (30000 / 27500)))
    bufsize = video_bitrate * 2
    output.parent.mkdir(parents=True, exist_ok=True)
    encoder = _select_video_encoder(clips[0], width, height, fps, settings,
                                    video_bitrate, maxrate, bufsize, status=phase)
    cmd += _video_encoder_args(encoder, preset, video_bitrate, maxrate, bufsize)
    cmd += ["-pix_fmt", "yuv420p", "-r", f"{fps.numerator}/{fps.denominator}",
            "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(working_output)]

    phase(f"Rendering final video: {width}x{height} at {float(fps):g} fps using {encoder}")
    try:
        _execute(cmd, total_duration, progress, "Final render")
    except ExportCancelled:
        raise
    except ExportError as exc:
        # If the preflight passed but the real render still hits a device/session
        # failure, retry once on the original CPU path. Do not silently alter settings.
        if encoder != "h264_nvenc":
            raise
        phase(f"WARNING: NVIDIA NVENC failed during the final render ({str(exc)[-500:]}); retrying with CPU libx264 at the same configured bitrate/profile.")
        try:
            working_output.unlink(missing_ok=True)
        except OSError:
            pass
        cpu_cmd = _cpu_fallback_command(cmd, preset)
        _execute(cpu_cmd, total_duration, progress, "Final render (CPU fallback)")
    phase("Verifying the finished MP4…")
    _check_cancelled()
    if not working_output.is_file() or working_output.stat().st_size == 0:
        raise ExportError("FFmpeg finished but the output file is missing or empty.")
    final_info = _probe(working_output)
    if final_info["width"] != width or final_info["height"] != height:
        raise ExportError(f"Output verification failed: expected {width}x{height}, got {final_info['width']}x{final_info['height']}.")
    thumbnail_time = max(0.0, float(settings.get("thumbnail_time_seconds", 1.1)))
    thumbnail_time = min(thumbnail_time, max(0.0, final_info["duration"] - 0.05))
    phase(f"Creating JPG thumbnail at {thumbnail_time:g}s…")
    thumb_cmd = [_tool_path("ffmpeg") or "ffmpeg", "-y", "-ss", f"{thumbnail_time:.3f}", "-i", str(working_output),
                 "-frames:v", "1", "-q:v", "2", str(working_thumbnail)]
    _run(thumb_cmd)
    _check_cancelled()
    if not working_thumbnail.is_file() or working_thumbnail.stat().st_size == 0:
        raise ExportError("Combined MP4 was created, but the JPG thumbnail could not be generated.")
    # Preserve a previous completed export if the new render is cancelled or fails.
    output.parent.mkdir(parents=True, exist_ok=True)
    os.replace(working_output, output)
    os.replace(working_thumbnail, output.with_suffix(".jpg"))
    if settings.get("delete_clips_after_export", True):
        phase("Removing individual highlight clips…")
        for i, clip in enumerate(clips, 1):
            try:
                clip.unlink(missing_ok=True)
            except OSError as exc:
                phase(f"Could not remove highlight clip {clip.name}: {exc}")
            _progress(progress, 0.985 + 0.005 * i / max(1,len(clips)), f"Cleaning up clips: {i}/{len(clips)}")
        remaining_clips=list(clips_dir.glob("*.mp4"))
        if not remaining_clips:
            # The manifest is only useful while the generated clips are retained.
            # Remove only this application's known manifest files, not arbitrary JSON.
            for manifest in clips_dir.glob("*_highlights_manifest.json"):
                try:
                    manifest.unlink()
                    phase(f"Removed highlight manifest: {manifest.name}")
                except OSError as exc:
                    phase(f"Could not remove highlight manifest {manifest.name}: {exc}")
            try:
                clips_dir.rmdir()  # succeeds only when no user files remain
                phase("Removed empty Highlights Clips folder.")
            except OSError:
                if clips_dir.exists():
                    phase("Highlights Clips folder retained because it still contains other files.")
        else:
            phase(f"Highlights Clips folder and manifest retained because {len(remaining_clips)} MP4 clip(s) could not be removed.")
    _progress(progress, 1.0, "Export complete.")
    phase("Combined highlights export finished.")
    return output


def export(
    clips_dir: Path,
    output: Path,
    settings: dict,
    progress=None,
    status=None,
    cancel_event=None,
    ffmpeg_path=None,
    ffprobe_path=None,
    clip_paths=None,
):
    """Public export wrapper with cancellation and atomic output replacement."""
    output = Path(output)
    working = output.with_name(output.stem + ".building" + output.suffix)
    _CANCEL_CONTEXT.event = cancel_event
    _CANCEL_CONTEXT.ffmpeg_path = str(ffmpeg_path) if ffmpeg_path else None
    _CANCEL_CONTEXT.ffprobe_path = str(ffprobe_path) if ffprobe_path else None
    try:
        _check_cancelled()
        return _export_impl(
            clips_dir,
            output,
            settings,
            progress=progress,
            status=status,
            clip_paths=clip_paths,
        )
    except Exception:
        for path in (working, working.with_suffix(".jpg")):
            try: path.unlink()
            except OSError: pass
        raise
    finally:
        _CANCEL_CONTEXT.event = None
        _CANCEL_CONTEXT.ffmpeg_path = None
        _CANCEL_CONTEXT.ffprobe_path = None