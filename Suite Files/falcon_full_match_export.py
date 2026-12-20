#!/usr/bin/env python3
"""Full-match exporter with live FFmpeg progress and intro-frame thumbnail."""
from __future__ import annotations
import json, shutil, subprocess, tempfile, time, shlex, os, threading, queue, re
from fractions import Fraction
from pathlib import Path

class FullMatchExportError(RuntimeError): pass

class FullMatchExportCancelled(FullMatchExportError):
    """Raised when the user cancels Full Match generation."""
    pass

_CANCEL_CONTEXT = threading.local()

def _subprocess_window_options():
    """Prevent child-process console windows on Windows without changing other platforms."""
    if os.name == "nt":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def _check_cancelled():
    event = getattr(_CANCEL_CONTEXT, "event", None)
    if event is not None and event.is_set():
        raise FullMatchExportCancelled("Full Match generation stopped by user.")

def _capture_cancellable(cmd, timeout=30):
    """Capture a short FFmpeg diagnostic command while remaining responsive to Stop."""
    _check_cancelled()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", **_subprocess_window_options())
    deadline = time.monotonic() + timeout if timeout else None
    try:
        while True:
            _check_cancelled()
            wait_for = 0.25
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    proc.kill()
                    stdout, stderr = proc.communicate()
                    return 124, stdout or "", (stderr or "") + "\nCommand timed out."
                wait_for = min(wait_for, remaining)
            try:
                stdout, stderr = proc.communicate(timeout=wait_for)
                return proc.returncode, stdout or "", stderr or ""
            except subprocess.TimeoutExpired:
                continue
    except FullMatchExportCancelled:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
        raise


def _run(cmd):
    code, stdout, stderr = _capture_cancellable(cmd, timeout=120)
    if code:
        raise FullMatchExportError((stderr or stdout or f"Command exited with code {code}")[-7000:])
    return stdout

def _tool_path(name):
    """Prefer the bundled, NVENC-compatible FFmpeg tools; fall back to system PATH."""
    exe = name + (".exe" if os.name == "nt" else "")
    bundled = Path(__file__).resolve().parent / "tools" / "ffmpeg" / "bin" / exe
    if bundled.is_file():
        return str(bundled)
    return shutil.which(name) or name


def _probe(path):
    """Read media metadata without leaving a non-cancellable FFprobe process behind."""
    ffprobe = _tool_path("ffprobe")
    code, stdout, stderr = _capture_cancellable(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        timeout=60,
    )
    if code:
        raise FullMatchExportError((stderr or stdout or f"ffprobe exited with code {code}")[-5000:])
    try:
        d = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise FullMatchExportError(f"FFprobe returned invalid metadata for {path}: {exc}") from exc
    v=next((x for x in d.get("streams",[]) if x.get("codec_type")=="video"),None)
    if not v: raise FullMatchExportError(f"No video stream found: {path}")
    try: fps=float(Fraction(v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1"))
    except (ValueError,ZeroDivisionError): fps=30.0
    return {"width":int(v["width"]),"height":int(v["height"]),"fps":fps,
            "duration":float(d.get("format",{}).get("duration") or v.get("duration") or 0),
            "has_audio":any(x.get("codec_type")=="audio" for x in d.get("streams",[])),
            "codec":v.get("codec_name","h264"),
            "pixel_format":v.get("pix_fmt"),
            "profile":v.get("profile"),
            "level":v.get("level"),
            "codec_tag":v.get("codec_tag_string"),
            "start_time":float(v.get("start_time") or 0),
            "stream_duration":float(v.get("duration") or 0),
            "duration_ts":v.get("duration_ts"),
            "nb_frames":v.get("nb_frames"),
            "time_base":v.get("time_base")}


def _verify_timeline(path, expected_duration, source_profile, label):
    """Reject truncated or malformed outputs before reporting a successful export."""
    meta=_probe(path)
    tolerance=max(1.0,expected_duration*0.005)
    if abs(meta["duration"]-expected_duration)>tolerance:
        raise FullMatchExportError(
            f"{label} duration verification failed. Expected approximately "
            f"{expected_duration:.2f}s, but FFprobe reports {meta['duration']:.2f}s. "
            "The video segments may not have been joined correctly."
        )
    if (meta["width"],meta["height"])!=(source_profile["width"],source_profile["height"]):
        raise FullMatchExportError(
            f"{label} resolution verification failed: expected "
            f"{source_profile['width']}x{source_profile['height']}, got "
            f"{meta['width']}x{meta['height']}."
        )
    if abs(meta["fps"]-source_profile["fps"])>0.05:
        raise FullMatchExportError(
            f"{label} frame-rate verification failed: expected "
            f"{source_profile['fps']:.3f} fps, got {meta['fps']:.3f} fps."
        )
    if meta["codec"]!=source_profile["codec"]:
        raise FullMatchExportError(
            f"{label} video codec verification failed: expected "
            f"{source_profile['codec']}, got {meta['codec']}."
        )
    if meta.get("pixel_format")!=source_profile.get("pixel_format"):
        raise FullMatchExportError(
            f"{label} pixel format verification failed: expected "
            f"{source_profile.get('pixel_format')}, got {meta.get('pixel_format')}."
        )
    return meta

def _run_progress(cmd, duration, progress, label, start_pct, span_pct, log=None):
    """Run FFmpeg and keep the UI informed during frame processing and muxing.

    Intermediate MP4s are written without faststart. On the final MP4 only,
    FFmpeg may perform a second pass to move the moov atom to the front. During
    that disk-intensive pass there may be no new out_time values, so report it
    explicitly and let the UI pulse instead of appearing frozen.
    """
    cmd=cmd[:-1]+["-loglevel","error","-progress","pipe:1","-nostats",cmd[-1]]
    if log: log(f"FFmpeg command ({label}): {shlex.join([str(x) for x in cmd])}")
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                          encoding="utf-8",errors="replace",bufsize=1,**_subprocess_window_options())
    lines=queue.Queue(); stderr_parts=[]
    def read_stdout():
        try:
            for item in proc.stdout: lines.put(item)
        finally:
            lines.put(None)
    def read_stderr():
        try:
            for item in proc.stderr: stderr_parts.append(item)
        except Exception: pass
    stdout_thread=threading.Thread(target=read_stdout,daemon=True)
    stderr_thread=threading.Thread(target=read_stderr,daemon=True)
    stdout_thread.start(); stderr_thread.start()
    t0=time.monotonic()
    last_out=0.0
    last_out_change=t0
    last_emit=0.0
    last_speed_log=0.0
    last_speed=""
    last_logged_speed=""
    last_fps=""
    eof=False
    has_faststart="+faststart" in [str(x) for x in cmd]
    was_faststart_wait=False

    def make_detail(now, elapsed):
        nonlocal was_faststart_wait
        fraction=min(1.0,last_out/max(duration,0.001))
        faststart_wait=(has_faststart and fraction>=0.995 and
                        now-last_out_change>=5.0)
        if faststart_wait:
            was_faststart_wait=True
            return ("FASTSTART: Video frames are complete. FFmpeg is now moving "
                    "the MP4 index to the beginning for faster playback. This "
                    "final disk operation can take a few minutes on a large 4K file.")
        pieces=[f"Stage progress {fraction*100:.1f}%"]
        if duration>0:
            pieces.append(f"{last_out:.1f}s / {duration:.1f}s")
        if last_fps and last_fps not in ("N/A","0"):
            pieces.append(f"{last_fps} fps")
        if last_speed and last_speed not in ("N/A","0x"):
            pieces.append(f"{last_speed} throughput")
        if was_faststart_wait:
            was_faststart_wait=False
        return " · ".join(pieces)

    try:
        while not eof:
            if getattr(_CANCEL_CONTEXT, "event", None) is not None and _CANCEL_CONTEXT.event.is_set():
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill(); proc.wait()
                try:
                    Path(str(cmd[-1])).unlink()
                except OSError:
                    pass
                raise FullMatchExportCancelled("Full Match generation stopped by user.")
            try:
                line=lines.get(timeout=0.25)
            except queue.Empty:
                line="__HEARTBEAT__"
            now=time.monotonic()
            elapsed=now-t0
            if line is None:
                eof=True
            elif line=="__HEARTBEAT__":
                if progress:
                    fraction=min(1.0,last_out/max(duration,0.001))
                    rate=last_out/max(elapsed,0.1)
                    remain=max(0,(duration-last_out)/rate) if rate>0.01 else None
                    detail=make_detail(now,elapsed)
                    if detail.startswith("FASTSTART:"):
                        remain=None
                        fraction=min(fraction,0.999)
                    progress(start_pct+span_pct*fraction,label,elapsed,remain,detail)
            elif line.startswith("speed="):
                speed=line.split("=",1)[1].strip()
                if speed and speed!="N/A":
                    last_speed=speed
                    if log and (speed!=last_logged_speed or now-last_speed_log>=5):
                        log(f"FFmpeg throughput ({label}): {speed}")
                        last_logged_speed=speed
                        last_speed_log=now
            elif line.startswith("fps="):
                fps_value=line.split("=",1)[1].strip()
                if fps_value and fps_value!="N/A":
                    last_fps=fps_value
                    if log and now-last_speed_log>=5:
                        log(f"FFmpeg processing rate ({label}): {fps_value} fps")
                        last_speed_log=now
            elif line.startswith("out_time_ms="):
                try:
                    new_out=int(line.split("=",1)[1])/1_000_000
                    if new_out>last_out:
                        last_out=new_out
                        last_out_change=now
                except ValueError:
                    pass
                fraction=min(1.0,last_out/max(duration,0.001))
                if progress and (now-last_emit>0.4 or fraction>=1):
                    rate=last_out/max(elapsed,0.1)
                    remain=max(0,(duration-last_out)/rate) if rate>0.01 else None
                    detail=make_detail(now,elapsed)
                    if detail.startswith("FASTSTART:"):
                        remain=None
                        fraction=min(fraction,0.999)
                    progress(start_pct+span_pct*fraction,label,elapsed,remain,detail)
                    last_emit=now
        code=proc.wait()
        stderr_thread.join(timeout=2)
        stderr="".join(stderr_parts)
        if code:
            if log: log(f"FFmpeg failed ({label}, exit {code}): {(stderr or 'no stderr')[-7000:]}")
            raise FullMatchExportError((stderr or f"FFmpeg exited with code {code}")[-7000:])
        if progress:
            progress(start_pct+span_pct,label,time.monotonic()-t0,0,
                     f"{label}: stage complete.")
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


def _select_h264_encoder(ffmpeg, log=None):
    """Prefer a hardware H.264 encoder only when a real one-frame smoke test passes."""
    try:
        code, listing_stdout, listing_stderr = _capture_cancellable(
            [ffmpeg,"-hide_banner","-encoders"], timeout=15)
        available=listing_stdout+listing_stderr
    except Exception as exc:
        if log: log(f"Could not inspect FFmpeg encoders; using libx264: {exc}")
        return "libx264", ["-preset","veryfast"]
    candidates=[
        ("h264_nvenc",["-preset","p4"]),
        ("h264_qsv",["-preset","faster"]),
        ("h264_amf",["-quality","speed"]),
    ]
    for encoder,options in candidates:
        if not re.search(r"\b"+re.escape(encoder)+r"\b",available):
            continue
        test=[ffmpeg,"-hide_banner","-loglevel","error","-f","lavfi","-i",
              "color=c=black:s=128x128:r=30","-frames:v","2","-an","-c:v",encoder,
              *options,"-f","null","-"]
        try:
            code, stdout, stderr = _capture_cancellable(test, timeout=15)
            if code == 0:
                if log: log(f"Hardware H.264 encoder selected after smoke test: {encoder}")
                return encoder,options
            err=(stderr or stdout or f"FFmpeg exited with code {code}").strip()
            if log: log(f"Hardware encoder {encoder} failed smoke test; trying fallback: {err[-1200:]}")
            if encoder=="h264_nvenc" and "required nvenc api version" in err.lower():
                if log: log("WARNING: NVENC compatibility diagnosis: this FFmpeg build requires a newer NVENC API than the installed NVIDIA driver exposes. For Pascal GPUs such as GTX 1050 Ti, install the project-pinned FFmpeg 8.1.3 build compiled against NVENC API 13.0; do not update the GPU driver beyond its supported branch.")
        except FullMatchExportCancelled:
            raise
        except Exception as exc:
            if log: log(f"Hardware encoder {encoder} unavailable; trying fallback: {exc}")
    if log: log("WARNING: No working hardware H.264 encoder passed its smoke test; continuing with software libx264 (veryfast). See the preceding FFmpeg compatibility diagnostics.")
    return "libx264", ["-preset","veryfast"]


def _youtube_optimised_single_pass_export(source, output, settings, profile, segments, total_duration,
                              progress=None, status=None, log=None):
    """Encode the complete timeline in one filter graph to CapCut-matched H.264.

    This deliberately avoids stream-copy concatenation in the optimised mode. Every
    input is decoded, timestamp-reset, normalised to the same 4K/30fps timeline and
    concatenated by the filter. The resulting MP4 is written to a temporary sibling,
    probed, then atomically moved into place only after verification.
    """
    ffmpeg=_tool_path("ffmpeg")
    width,height,fps=profile["width"],profile["height"],profile["fps"]
    target_bitrate=int(settings.get("youtube_bitrate_kbps",27700))
    audio_mode=str(settings.get("audio_mode","none")).lower()
    input_args=[]
    source_index=None
    for kind,path in segments:
        if kind=="source": source_index=len(input_args)//2
        input_args += ["-i",str(path)]
    music_path=Path(str(settings.get("music_file",""))).expanduser() if audio_mode=="background" else None
    if audio_mode=="background":
        if not music_path or not music_path.is_file():
            raise FullMatchExportError("Select an existing background music file.")
        music_index=len(segments)
        input_args += ["-stream_loop","-1","-i",str(music_path)]
    filters=[]; labels=[]
    for i,(_kind,path) in enumerate(segments):
        label=f"v{i}"; labels.append(f"[{label}]")
        filters.append(
            f"[{i}:v:0]setpts=PTS-STARTPTS,"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
            f"fps={fps:.6f},format=yuv420p,settb=AVTB[{label}]"
        )
    filters.append("".join(labels)+f"concat=n={len(segments)}:v=1:a=0[vout]")
    if audio_mode=="original":
        if not profile.get("has_audio"):
            raise FullMatchExportError("Original audio was selected, but the Falcon recording has no audio stream.")
        intro_offset=sum(_probe(path)["duration"] for kind,path in segments if kind=="graphic" and segments.index((kind,path)) < source_index)
        delay_ms=int(round(intro_offset*1000))
        filters.append(f"[{source_index}:a:0]asetpts=PTS-STARTPTS,adelay={delay_ms}:all=1,apad,atrim=duration={total_duration:.3f}[aout]")
    elif audio_mode=="background":
        volume=float(settings.get("music_volume",0.35))
        if not 0<=volume<=1: raise FullMatchExportError("Music volume must be between 0 and 1.")
        fade=min(5.0,max(0.0,total_duration-0.1))
        filters.append(f"[{music_index}:a:0]volume={volume},atrim=duration={total_duration:.3f},afade=t=out:st={max(0,total_duration-fade):.3f}:d={fade:.3f}[aout]")
    graph=";".join(filters)
    encoder,encoder_options=_select_h264_encoder(ffmpeg,log=log)
    if log:
        log(f"Selected video encoder: {encoder}")
        if encoder == "h264_nvenc":
            log("Hardware encoding active: NVIDIA NVENC. The GPU is performing H.264 video encoding.")
        elif encoder == "libx264":
            log("Hardware encoding unavailable; using CPU-based libx264.")
    tmp=output.with_name(output.stem+".partial"+output.suffix)
    try:
        if tmp.exists(): tmp.unlink()
        cmd=[ffmpeg,"-y",*input_args,"-filter_complex",graph,"-map","[vout]",
             "-c:v",encoder,*encoder_options,"-b:v",f"{target_bitrate}k",
             "-maxrate",f"{target_bitrate}k","-bufsize",f"{target_bitrate*2}k",
             "-pix_fmt","yuv420p","-profile:v","high","-level:v","5.1",
             "-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709",
             "-video_track_timescale","90000"]
        if audio_mode in ("original","background"):
            cmd += ["-map","[aout]","-c:a","aac","-b:a","192k"]
        else:
            cmd += ["-an"]
        cmd += ["-movflags","+faststart",str(tmp)]
        if log:
            log(f"YouTube Optimised: H.264 encoder={encoder}, target={target_bitrate} kbps, resolution={width}x{height}, fps={fps:.6f}, audio={audio_mode}.")
            log(f"YouTube filter graph: {graph}")
        if status: status("Rendering YouTube-optimised H.264 timeline…")
        _run_progress(cmd,total_duration,progress,"YouTube Optimised H.264 rendering",0.02,0.94,log=log)
        expected=dict(profile); expected["codec"]="h264"; expected["pixel_format"]="yuv420p"
        _verify_timeline(tmp,total_duration,expected,"YouTube Optimised Full Match")
        if not tmp.is_file() or tmp.stat().st_size==0:
            raise FullMatchExportError("FFmpeg did not create the YouTube-optimised MP4.")
        os.replace(tmp,output)
        # Capture the thumbnail from the first configured intro, or source if no intro.
        thumb_source=next((path for kind,path in segments if kind=="graphic"),source)
        thumb_time=max(0.0,float(settings.get("thumbnail_time_seconds",1.1)))
        thumb_duration=_probe(thumb_source)["duration"]
        if thumb_time>=thumb_duration:
            raise FullMatchExportError(f"Thumbnail time {thumb_time:.2f}s is beyond the selected thumbnail source duration ({thumb_duration:.2f}s).")
        thumb=output.with_suffix(".jpg")
        if progress: progress(0.985,"Creating thumbnail…",None,None)
        _run([ffmpeg,"-y","-ss",f"{thumb_time:.3f}","-i",str(thumb_source),"-frames:v","1","-q:v","2",str(thumb)])
        if not thumb.is_file() or thumb.stat().st_size==0:
            raise FullMatchExportError("MP4 created, but JPG thumbnail generation failed.")
    except Exception:
        try:
            if tmp.exists(): tmp.unlink()
        except OSError: pass
        raise
    if progress: progress(1.0,"Full Match MP4 and JPG created.",None,0)
    return output




def _nvdec_nvenc_smoke_test(ffmpeg, source, log=None):
    """Validate the proven NVDEC -> hwdownload/NV12 -> NVENC MP4 path.

    This intentionally mirrors the production command. A smoke test must not
    use a different filter graph or a null muxer, because that can report a
    false positive for a path that fails when writing the production MP4.
    """
    try:
        with tempfile.TemporaryDirectory(prefix="fmps_nvdec_smoke_") as td:
            test_output = Path(td) / "nvdec_nvenc_smoke.mp4"
            cmd = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-vsync", "0",
                "-hwaccel", "cuda", "-hwaccel_output_format", "cuda",
                "-i", str(source), "-map", "0:v:0", "-frames:v", "30", "-an",
                "-vf", "hwdownload,format=nv12",
                "-c:v", "h264_nvenc", "-pix_fmt", "nv12", "-preset", "p4",
                "-b:v", "8000k", "-maxrate", "8000k", "-bufsize", "16000k",
                "-profile:v", "high", "-level:v", "5.1",
                "-color_primaries", "bt709", "-color_trc", "bt709",
                "-colorspace", "bt709", "-video_track_timescale", "90000",
                "-movflags", "+faststart", str(test_output)
            ]
            # Use the same cancellation-aware process runner as production renders.
            # The source-based CUDA/NVENC probe can take appreciable time on a long
            # 4K Falcon recording, so Stop must interrupt it rather than wait 90 s.
            code, stdout, stderr = _capture_cancellable(cmd, timeout=90)
            if code != 0:
                detail = (stderr or stdout or
                          f"FFmpeg exited with code {code}")[-4000:]
                if log:
                    log("NVDEC/NVENC (hwdownload/NV12) smoke test failed: " + detail)
                return False
            if not test_output.is_file() or test_output.stat().st_size <= 0:
                if log:
                    log("NVDEC/NVENC smoke test failed: FFmpeg produced no MP4 output.")
                return False

            # Probe the result so a successful process exit alone cannot create
            # another false positive. This is the format expected by segment
            # verification and stream-copy assembly.
            try:
                source_meta = _probe(source)
                output_meta = _probe(test_output)
            except Exception as exc:
                if log:
                    log(f"NVDEC/NVENC smoke test could not verify its MP4: {exc}")
                return False

            expected = {
                "codec": "h264",
                "width": source_meta["width"],
                "height": source_meta["height"],
                "pixel_format": "yuv420p",
            }
            actual = {key: output_meta.get(key) for key in expected}
            if actual != expected or abs(output_meta["fps"] - source_meta["fps"]) > 0.05:
                if log:
                    log("NVDEC/NVENC smoke test produced an incompatible MP4: "
                        f"expected {expected} at {source_meta['fps']:.3f} fps; "
                        f"got {output_meta} .")
                return False

    except FullMatchExportCancelled:
        raise
    except Exception as exc:
        if log:
            log(f"NVDEC/NVENC (hwdownload/NV12) smoke test could not run: {exc}")
        return False

    if log:
        log("NVDEC + NVENC hardware path validated: CUDA HEVC decode, "
            "hwdownload/NV12 frame transfer, H.264 NVENC MP4 output; "
            f"{output_meta['width']}x{output_meta['height']} at {output_meta['fps']:.3f} fps.")
    return True


def _youtube_optimised_segmented_export(source, output, settings, profile, segments,
                                        total_duration, progress=None, status=None, log=None):
    """Encode each segment to matching H.264, using NVDEC/NVENC for the Falcon source,
    then concatenate compatible segments by stream copy. This avoids filtering or
    re-encoding the main recording more than once.
    """
    ffmpeg=_tool_path("ffmpeg")
    target_bitrate=int(settings.get("youtube_bitrate_kbps",27700))
    audio_mode=str(settings.get("audio_mode","none")).lower()
    encoder,encoder_options=_select_h264_encoder(ffmpeg,log=log)
    if encoder!="h264_nvenc":
        if log: log("WARNING: Segmented GPU pipeline requires NVENC; falling back to the single-pass YouTube renderer.")
        return _youtube_optimised_single_pass_export(
            source,output,settings,profile,segments,total_duration,
            progress=progress,status=status,log=log)
    if not _nvdec_nvenc_smoke_test(ffmpeg,source,log=log):
        return _youtube_optimised_single_pass_export(
            source,output,settings,profile,segments,total_duration,
            progress=progress,status=status,log=log)

    width,height,fps=profile["width"],profile["height"],profile["fps"]
    expected=dict(profile)
    expected.update(codec="h264",pixel_format="yuv420p",profile="High",level=51)
    output.parent.mkdir(parents=True,exist_ok=True)
    temp_output=output.with_name(output.stem+".partial"+output.suffix)
    try:
        with tempfile.TemporaryDirectory(prefix="falcon_youtube_segments_",dir=str(output.parent)) as td:
            td=Path(td)
            encoded=[]
            done_duration=0.0
            for index,(kind,path) in enumerate(segments,1):
                path=Path(path)
                segment_profile=_probe(path)
                segment_duration=segment_profile["duration"]
                segment_out=td/f"segment_{index:02d}.mp4"
                common=["-y","-an","-c:v","h264_nvenc",*encoder_options,
                        "-b:v",f"{target_bitrate}k","-maxrate",f"{target_bitrate}k",
                        "-bufsize",f"{target_bitrate*2}k",
                        "-profile:v","high","-level:v","5.1",
                        "-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709",
                        "-video_track_timescale","90000"]

                if kind=="source":
                    # Proven on the target GTX 1050 Ti: NVDEC decodes HEVC to
                    # CUDA frames, hwdownload transfers them to system memory,
                    # format=nv12 prepares the frames for NVENC. Preserve the
                    # source cadence and retain the yuv420p H.264 MP4 output
                    # confirmed by FFprobe.
                    cmd=[ffmpeg,"-y","-vsync","0","-hwaccel","cuda",
                         "-hwaccel_output_format","cuda","-i",str(path),
                         "-map","0:v:0","-vf","hwdownload,format=nv12",
                         *common,"-pix_fmt","nv12",str(segment_out)]
                    stage="NVDEC + NVENC (hwdownload/NV12): Falcon match recording"
                else:
                    # Graphics may have different dimensions and frame rates, so normalise
                    # them once on the CPU while still using NVENC for H.264 compression.
                    vf=(f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
                        f"setsar=1,fps={fps:.6f},format=yuv420p")
                    cmd=[ffmpeg,"-y","-i",str(path),"-map","0:v:0","-vf",vf,
                         *common,str(segment_out)]
                    stage=f"Preparing graphic {index}/{len(segments)} (NVENC)"
                span=0.86*segment_duration/max(total_duration,0.001)
                start=0.02+0.86*done_duration/max(total_duration,0.001)
                if status: status(stage+"…")
                _run_progress(cmd,segment_duration,progress,stage,start,span,log=log)
                if not segment_out.is_file() or segment_out.stat().st_size==0:
                    raise FullMatchExportError(f"FFmpeg did not create segment {index}: {path}")
                segment_meta=_probe(segment_out)
                if (segment_meta["codec"]!="h264" or
                    (segment_meta["width"],segment_meta["height"])!=(width,height) or
                    segment_meta["pixel_format"]!="yuv420p" or
                    abs(segment_meta["fps"]-fps)>0.05):
                    raise FullMatchExportError(
                        f"Encoded segment {index} does not match the required H.264 timeline: {segment_meta}")
                encoded.append(segment_out)
                done_duration+=segment_duration
                if log: log(f"Prepared segment {index}/{len(segments)}: {segment_meta}")

            concat_list=td/"segments.txt"
            with concat_list.open("w",encoding="utf-8",newline="\n") as f:
                for item in encoded:
                    # FFmpeg concat demuxer uses single-quoted paths; escape embedded quotes.
                    escaped=str(item).replace("'","'\\''")
                    f.write("file '"+escaped+"'\n")

            if temp_output.exists():
                temp_output.unlink()

            if audio_mode=="none":
                # No audio needs to be added. Join the prepared H.264 segments
                # straight into the final partial MP4 with faststart enabled.
                # This removes the old extra 4K stream-copy pass that first
                # created joined_video.mp4 and then copied it again.
                final_cmd=[ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat_list),
                           "-map","0:v:0","-c:v","copy","-an",
                           "-video_track_timescale","90000","-movflags","+faststart",
                           str(temp_output)]
                if status:
                    status("Building final MP4: joining H.264 segments and writing Fast Start index…")
                _run_progress(final_cmd,total_duration,progress,
                              "Building final MP4 (stream copy + Fast Start)",0.88,0.095,log=log)
                _verify_timeline(temp_output,total_duration,expected,
                                 "Final YouTube-optimised Full Match")
                if not temp_output.is_file() or temp_output.stat().st_size==0:
                    raise FullMatchExportError("FFmpeg did not create the final YouTube-optimised MP4.")
                os.replace(temp_output,output)

            else:
                # Audio modes need a joined silent video as the base for the
                # final audio mux. Keep that intermediate without faststart;
                # the final mux below writes faststart once.
                joined=td/"joined_video.mp4"
                concat_cmd=[ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat_list),
                            "-map","0:v:0","-c:v","copy","-an","-video_track_timescale","90000",
                            str(joined)]
                if status:
                    status("Joining prepared H.264 segments without re-encoding…")
                _run_progress(concat_cmd,total_duration,progress,
                              "Joining H.264 segments (stream copy)",0.88,0.045,log=log)
                _verify_timeline(joined,total_duration,expected,
                                 "Joined YouTube-optimised Full Match")

                if audio_mode=="original":
                    if not profile.get("has_audio"):
                        raise FullMatchExportError("Original audio was selected, but the Falcon recording has no audio stream.")
                    source_index=next(i for i,(kind,_) in enumerate(segments) if kind=="source")
                    intro_offset=sum(_probe(p)["duration"] for kind,p in segments[:source_index])
                    delay_ms=int(round(intro_offset*1000))
                    audio_filter=(f"[1:a:0]asetpts=PTS-STARTPTS,adelay={delay_ms}:all=1,"
                                  f"apad,atrim=duration={total_duration:.3f}[aout]")
                    final_cmd=[ffmpeg,"-y","-i",str(joined),"-i",str(source),
                               "-filter_complex",audio_filter,"-map","0:v:0","-c:v","copy",
                               "-map","[aout]","-c:a","aac","-b:a","192k",
                               "-t",f"{total_duration:.3f}","-movflags","+faststart",str(temp_output)]
                elif audio_mode=="background":
                    music=Path(str(settings.get("music_file",""))).expanduser()
                    if not music.is_file():
                        raise FullMatchExportError("Select an existing background music file.")
                    volume=float(settings.get("music_volume",0.35))
                    if not 0<=volume<=1:
                        raise FullMatchExportError("Music volume must be between 0 and 1.")
                    fade=min(5.0,max(0.0,total_duration-0.1))
                    audio_filter=(f"volume={volume},atrim=duration={total_duration:.3f},"
                                  f"afade=t=out:st={max(0,total_duration-fade):.3f}:d={fade:.3f}")
                    final_cmd=[ffmpeg,"-y","-i",str(joined),"-stream_loop","-1","-i",str(music),
                               "-map","0:v:0","-c:v","copy","-map","1:a:0","-af",audio_filter,
                               "-c:a","aac","-b:a","192k","-t",f"{total_duration:.3f}",
                               "-movflags","+faststart",str(temp_output)]
                else:
                    raise FullMatchExportError(f"Unsupported audio mode: {audio_mode}")

                if status:
                    status("Finalising MP4 with selected audio and Fast Start…")
                _run_progress(final_cmd,total_duration,progress,
                              "Finalising MP4 (video stream copy)",0.93,0.045,log=log)
                _verify_timeline(temp_output,total_duration,expected,
                                 "Final YouTube-optimised Full Match")
                if not temp_output.is_file() or temp_output.stat().st_size==0:
                    raise FullMatchExportError("FFmpeg did not create the final YouTube-optimised MP4.")
                os.replace(temp_output,output)

        thumb_source=next((Path(p) for kind,p in segments if kind=="graphic"),Path(source))
        thumb_time=max(0.0,float(settings.get("thumbnail_time_seconds",1.1)))
        if thumb_time>=_probe(thumb_source)["duration"]:
            raise FullMatchExportError(
                f"Thumbnail time {thumb_time:.2f}s is beyond the selected thumbnail source duration "
                f"({_probe(thumb_source)['duration']:.2f}s).")
        thumb=output.with_suffix(".jpg")
        if progress: progress(0.985,"Creating thumbnail…",None,None)
        _run([ffmpeg,"-y","-ss",f"{thumb_time:.3f}","-i",str(thumb_source),
              "-frames:v","1","-q:v","2",str(thumb)])
        if not thumb.is_file() or thumb.stat().st_size==0:
            raise FullMatchExportError("MP4 created, but JPG thumbnail generation failed.")
    except Exception:
        try:
            if temp_output.exists(): temp_output.unlink()
        except OSError: pass
        raise
    if progress: progress(1.0,"Full Match MP4 and JPG created.",None,0)
    if log: log("YouTube Optimised export completed using segmented NVDEC/NVENC with stream-copy assembly.")
    return output


def _youtube_optimised_export(source, output, settings, profile, segments, total_duration,
                              progress=None, status=None, log=None):
    """Prefer the segmented NVDEC/NVENC pipeline; retain the proven single-pass fallback."""
    try:
        return _youtube_optimised_segmented_export(
            source,output,settings,profile,segments,total_duration,
            progress=progress,status=status,log=log)
    except FullMatchExportCancelled:
        raise
    except FullMatchExportError as exc:
        if log:
            log("WARNING: Segmented NVDEC/NVENC export failed verification or processing; "
                f"falling back to the single-pass YouTube renderer: {exc}")
        return _youtube_optimised_single_pass_export(
            source,output,settings,profile,segments,total_duration,
            progress=progress,status=status,log=log)


def _export_impl(source, output, settings, progress=None, status=None, log=None):
    source=Path(source); output=Path(output)
    if not source.is_file(): raise FullMatchExportError(f"Source recording not found: {source}")
    ffmpeg=_tool_path("ffmpeg")
    ffprobe=_tool_path("ffprobe")
    if not Path(ffprobe).is_file() and not shutil.which("ffprobe"):
        raise FullMatchExportError("Bundled ffprobe was not found and ffprobe is not available on PATH.")
    if log:
        version_code, version_stdout, version_stderr = _capture_cancellable(
            [ffmpeg, "-hide_banner", "-version"], timeout=15
        )
        first=(version_stdout or version_stderr).splitlines()
        if version_code and not first:
            first=[f"FFmpeg version check exited with code {version_code}"]
        bundled_ffmpeg = Path(__file__).resolve().parent / "tools" / "ffmpeg" / "bin" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        log(f"Full Match FFmpeg executable: {ffmpeg}")
        if first: log(f"Full Match FFmpeg version: {first[0]}")
        if Path(ffmpeg).resolve() == bundled_ffmpeg.resolve():
            log("Full Match is using the project-bundled FFmpeg runtime.")
        else:
            log("WARNING: Full Match is using FFmpeg from system PATH. For GTX 10-series NVENC, install the tested bundled build using Suite Files\\Install-FFmpeg.ps1; the installed NVIDIA driver may not support newer FFmpeg NVENC APIs.")
    profile=_probe(source); width,height,fps=profile["width"],profile["height"],profile["fps"]
    if log: log(f"Source Falcon video profile: {profile}")
    export_mode=str(settings.get("export_mode","original")).lower()
    if export_mode not in ("original","youtube_optimised"):
        raise FullMatchExportError("Export mode must be original or youtube_optimised.")
    target_bitrate=int(settings.get("youtube_bitrate_kbps",27700))
    if not 8000 <= target_bitrate <= 50000:
        raise FullMatchExportError("YouTube target bitrate must be between 8,000 and 50,000 kbps.")
    if log: log(f"Full Match settings: mode={export_mode}; target_bitrate={target_bitrate}kbps; audio_mode={settings.get('audio_mode')}; preset={settings.get('preset','veryfast')}; crf={settings.get('crf',18)}")
    if profile["duration"]<=0: raise FullMatchExportError("Could not determine source recording duration.")
    mode=str(settings.get("audio_mode","none")).lower()
    if mode not in ("none","original","background"): raise FullMatchExportError("Audio mode must be none, original or background.")
    music=Path(str(settings.get("music_file",""))).expanduser() if mode=="background" else None
    if mode=="background" and (not music or not music.is_file()): raise FullMatchExportError("Select an existing background music file.")
    intro1=Path(str(settings.get("intro_1","")).strip()).expanduser() if str(settings.get("intro_1","")).strip() else None
    intro2=Path(str(settings.get("intro_2","")).strip()).expanduser() if str(settings.get("intro_2","")).strip() else None
    outro=Path(str(settings.get("outro","")).strip()).expanduser() if str(settings.get("outro","")).strip() else None
    for p in (intro1,intro2,outro):
        if p and not p.is_file(): raise FullMatchExportError(f"Intro/outro video not found: {p}")
    preset=str(settings.get("preset","veryfast")); crf=str(settings.get("crf",18))
    total_duration=profile["duration"]+sum(_probe(p)["duration"] for p in (intro1,intro2,outro) if p)
    if status: status("Preparing intro and outro segments…")
    output.parent.mkdir(parents=True,exist_ok=True)
    if export_mode == "youtube_optimised":
        direct_segments=[]
        if intro1: direct_segments.append(("graphic",intro1))
        if intro2: direct_segments.append(("graphic",intro2))
        direct_segments.append(("source",source))
        if outro: direct_segments.append(("graphic",outro))
        # Use the actual selected segment order and one concat filter graph. This avoids
        # the concat-demuxer timestamp rescaling path that truncated the previous export.
        return _youtube_optimised_export(source,output,settings,profile,direct_segments,total_duration,
                                         progress=progress,status=status,log=log)
    with tempfile.TemporaryDirectory(prefix="falcon_full_match_") as td:
        td=Path(td); concat_list=td/"segments.txt"; normalized=[]
        # Normalise only the short graphics; the long Falcon recording is remuxed without video re-encoding.
        graphics=[p for p in (intro1,intro2) if p]
        if outro: graphics.append(outro)
        graphic_total=sum(_probe(p)["duration"] for p in graphics) or 1
        done=0
        # Encode the short graphics to match the Falcon recording, rather than
        # re-encoding the much larger original recording to match the graphics.
        codec=profile["codec"].lower()
        if codec=="h264": encoder="libx264"
        elif codec in ("hevc","h265"): encoder="libx265"
        else:
            raise FullMatchExportError(
                f"The Falcon recording uses {profile['codec']}, for which this release cannot safely prepare matching intro/outro segments. "
                "The original recording has deliberately not been re-encoded. Please provide an H.264 or H.265 Falcon recording, or contact support with the log."
            )
        pix_fmt=profile.get("pixel_format") or "yuv420p"
        profile_name=(profile.get("profile") or "").lower()
        profile_map={"baseline":"baseline","constrained baseline":"baseline","main":"main","high":"high","high 10":"high10","high 4:2:2":"high422","high 4:4:4":"high444"}
        target_profile=profile_map.get(profile_name)
        graphics_profiles=[]
        for idx,g in enumerate(graphics,1):
            meta=_probe(g); target=td/f"graphic_{idx:02d}.mp4"
            dur=meta["duration"]
            vf=f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps:.6f},format={pix_fmt}"
            cmd=[ffmpeg,"-y","-i",str(g),"-map","0:v:0","-an","-vf",vf,"-c:v",encoder]
            if encoder=="libx264": cmd += ["-preset",preset,"-crf",crf]
            else: cmd += ["-preset",preset,"-crf",crf,"-tag:v","hvc1"]
            if target_profile: cmd += ["-profile:v",target_profile]
            if profile.get("level") not in (None,-99): cmd += ["-level:v",f"{int(profile['level'])/10:.1f}"]
            cmd += ["-pix_fmt",pix_fmt,"-video_track_timescale","90000",str(target)]
            _run_progress(cmd,dur,progress,f"Preparing graphic {idx}/{len(graphics)} to match Falcon format",0.02+0.25*done/graphic_total,0.25*dur/graphic_total,log=log)
            normalized.append((g,target)); graphics_profiles.append(_probe(target));
            if log: log(f"Prepared graphic profile {idx}: {graphics_profiles[-1]}")
            done+=dur
        source_video=td/"source_video_only.mp4"
        timeline_profile=dict(profile)
        for index,gp in enumerate(graphics_profiles,1):
            compatible=(
                profile["codec"]==gp["codec"] and
                profile["width"]==gp["width"] and profile["height"]==gp["height"] and
                abs(profile["fps"]-gp["fps"])<=0.05 and
                profile.get("pixel_format")==gp.get("pixel_format") and
                profile.get("profile")==gp.get("profile")
            )
            if not compatible:
                raise FullMatchExportError(
                    f"Intro/outro segment {index} could not be encoded to match the Falcon stream. "
                    f"Falcon: {profile['codec']} {profile['width']}x{profile['height']} {profile['fps']:.3f}fps {profile.get('profile')} {profile.get('pixel_format')}; "
                    f"graphic: {gp['codec']} {gp['width']}x{gp['height']} {gp['fps']:.3f}fps {gp.get('profile')} {gp.get('pixel_format')}. "
                    "The original Falcon video was not re-encoded. See the Logs tab for details."
                )
        _run_progress([ffmpeg,"-y","-i",str(source),"-map","0:v:0","-c:v","copy","-an","-copytb","1","-fps_mode","passthrough","-video_track_timescale","90000",str(source_video)],profile["duration"],progress,"Preparing Falcon recording (video stream copy; no re-encode)",0.27,0.03,log=log)
        ordered=[]
        for g in (intro1,intro2):
            if g: ordered.append(next(t for s,t in normalized if s==g))
        ordered.append(source_video)
        source_video_profile=_probe(source_video)
        if log: log(f"Prepared Falcon video-only profile: {source_video_profile}")
        source_duration_tolerance=max(1.0,profile["duration"]*0.005)
        if abs(source_video_profile["duration"]-profile["duration"])>source_duration_tolerance:
            raise FullMatchExportError(
                "The Falcon video-only remux duration does not match the original recording. "
                f"Original container duration: {profile['duration']:.2f}s; remux duration: "
                f"{source_video_profile['duration']:.2f}s; stream timebase: "
                f"{source_video_profile.get('time_base')}; stream duration: "
                f"{source_video_profile.get('stream_duration')}; duration_ts: "
                f"{source_video_profile.get('duration_ts')}. The source has not been joined."
            )
        if outro: ordered.append(next(t for s,t in normalized if s==outro))
        with concat_list.open("w",encoding="utf-8") as f:
            for item in ordered: f.write("file '"+str(item).replace("'","'\\''")+"'\n")
        if log: log("Concat segment order: " + " | ".join(str(x) for x in ordered))
        joined=td/"joined_video.mp4"
        _run_progress([ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat_list),"-map","0:v:0","-c:v","copy","-an","-copytb","1","-fps_mode","passthrough","-video_track_timescale","90000",str(joined)],total_duration,progress,"Joining video (stream copy)",0.30,0.62,log=log)
        # A successful FFmpeg exit is not enough: verify that the Falcon recording
        # and both bookend graphics are actually present in the joined timeline.
        if status: status("Verifying joined video duration, resolution and frame rate…")
        _verify_timeline(joined,total_duration,timeline_profile,"Joined Full Match")
        # Original-quality mode only reaches this stage: copy the already-joined Falcon codec.
        video_args = ["-c:v", "copy"]
        if mode=="none":
            final_cmd=[ffmpeg,"-y","-i",str(joined),"-map","0:v:0",*video_args,"-an","-movflags","+faststart",str(output)]
        elif mode=="original":
            if not profile["has_audio"]: raise FullMatchExportError("Original audio was selected, but the Falcon recording has no audio stream.")
            intro_offset=sum(_probe(p)["duration"] for p in (intro1,intro2) if p)
            delay_ms=int(round(intro_offset*1000))
            final_cmd=[ffmpeg,"-y","-i",str(joined),"-i",str(source),"-filter_complex",f"[1:a:0]adelay={delay_ms}:all=1,apad,atrim=duration={total_duration:.3f}[aout]","-map","0:v:0",*video_args,"-map","[aout]","-c:a","aac","-b:a","192k","-t",f"{total_duration:.3f}","-movflags","+faststart",str(output)]
        else:
            vol=float(settings.get("music_volume",0.35))
            if not 0<=vol<=1: raise FullMatchExportError("Music volume must be between 0 and 1.")
            final_cmd=[ffmpeg,"-y","-i",str(joined),"-stream_loop","-1","-i",str(music),"-map","0:v:0",*video_args,"-map","1:a:0","-af",f"volume={vol}","-c:a","aac","-b:a","192k","-t",f"{total_duration:.3f}","-movflags","+faststart",str(output)]
        final_stage="Finalising MP4 (video stream copy)"
        _run_progress(final_cmd,total_duration,progress,final_stage,0.92,0.06,log=log)
        if not output.is_file() or output.stat().st_size==0: raise FullMatchExportError("FFmpeg did not create the full-match MP4.")
        if status: status("Verifying final MP4 duration, resolution and frame rate…")
        try:
            final_profile=dict(timeline_profile)
            _verify_timeline(output,total_duration,final_profile,"Final Full Match MP4")
        except FullMatchExportError:
            # Do not leave a misleading truncated/invalid MP4 behind after a failed export.
            try:
                output.unlink()
            except OSError:
                pass
            raise
        # Thumbnail is explicitly captured from the first configured intro, not from the combined timeline.
        thumb_source=intro1 or intro2 or source
        thumb_time=max(0.0,float(settings.get("thumbnail_time_seconds",1.1)))
        if thumb_time>=_probe(thumb_source)["duration"]: raise FullMatchExportError(f"Thumbnail time {thumb_time:.2f}s is beyond the first intro duration ({_probe(thumb_source)['duration']:.2f}s).")
        thumb=output.with_suffix(".jpg")
        if progress: progress(0.985,"Creating thumbnail from intro…",None,None)
        _run([ffmpeg,"-y","-ss",f"{thumb_time:.3f}","-i",str(thumb_source),"-frames:v","1","-q:v","2",str(thumb)])
        if not thumb.is_file() or thumb.stat().st_size==0: raise FullMatchExportError("MP4 created, but JPG thumbnail generation failed.")
    if progress: progress(1.0,"Full Match MP4 and JPG created.",None,0)
    return output


def export(source, output, settings, progress=None, status=None, log=None, cancel_event=None):
    """Public export wrapper: cancellation never leaves a partial final MP4/JPG."""
    output = Path(output)
    working = output.with_name(output.stem + ".building" + output.suffix)
    working_thumb = working.with_suffix(".jpg")
    for path in (working, working_thumb, working.with_name(working.stem + ".partial" + working.suffix)):
        try: path.unlink()
        except OSError: pass
    _CANCEL_CONTEXT.event = cancel_event
    try:
        _check_cancelled()
        _export_impl(source, working, settings, progress=progress, status=status, log=log)
        _check_cancelled()
        if not working.is_file() or working.stat().st_size <= 0:
            raise FullMatchExportError("Full Match temporary output is missing or empty.")
        if not working_thumb.is_file() or working_thumb.stat().st_size <= 0:
            raise FullMatchExportError("Full Match temporary thumbnail is missing or empty.")
        os.replace(working, output)
        os.replace(working_thumb, output.with_suffix(".jpg"))
        return output
    except Exception:
        for path in (working, working_thumb, working.with_name(working.stem + ".partial" + working.suffix),
                     working.with_name(working.stem + ".partial.jpg")):
            try: path.unlink()
            except OSError: pass
        raise
    finally:
        _CANCEL_CONTEXT.event = None