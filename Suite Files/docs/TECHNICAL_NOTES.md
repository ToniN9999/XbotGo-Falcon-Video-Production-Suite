# Technical Notes and Architecture

## Application layout

```text
football_suite.py              Main Tkinter application and shared configuration
falcon_gui.py                  Falcon Wi-Fi downloader window
falcon_sync.py                 Camera discovery, recording listing and download logic
falcon_highlights.py           Marker/track parsing and individual clip creation
falcon_combined_export.py      Combined highlight timeline, transitions and audio
falcon_full_match_export.py    Full Match Original/YouTube Optimised exporters
falcon_i18n.py                 Downloader language helper
tools/ffmpeg/bin/              Optional local FFmpeg/FFprobe/FFplay executables
logs/                          Runtime log output (generated)
football_suite_config.json     Local settings (generated; never commit)
```

The project primarily uses Python's standard library and Tkinter. Video handling is delegated to FFmpeg and FFprobe; preview uses FFplay.

## Falcon recording and sidecars

The downloader places recordings under a match folder's `Raw Files` subfolder. Falcon metadata can include `.mark`, `.track`, `.vdata`, `.cover` and related files under `.data`. Highlights require the expected marker/tracking relationship; the track file is required by the baseline setting.

## Full Match: Original Quality

Original Quality preserves the source Falcon video stream by stream copy where the stream and prepared graphics can be made compatible. The short graphics are normalised to the source codec/profile/pixel format; the long source video is not re-encoded. The current implementation accepts H.264 or HEVC/H.265 source profiles for this workflow. If a graphic cannot be prepared to match the source timeline, the exporter stops rather than silently re-encoding the original camera recording.

## Full Match: YouTube Optimised

The segmented exporter:

1. Probes the Falcon recording and selected graphics.
2. Prepares each short graphic as H.264 at the source resolution/frame rate and configured target bitrate.
3. Smoke-tests the NVDEC/NVENC route using a real MP4 output and checks codec, dimensions, pixel format and frame rate.
4. Runs the Falcon HEVC decode with CUDA, explicitly downloads NV12 frames to system memory, and encodes H.264 using NVENC.
5. Validates each segment before concatenation.
6. Joins with stream copy, without re-encoding the video.
7. With audio mode None, writes directly from the concat demuxer to the final partial MP4 and retains Fast Start. Original/Background audio modes use an intermediate silent join followed by an audio mux.
8. Verifies the final timeline and creates the configured JPG thumbnail.

The exporter retains a single-pass fallback if the segmented route fails. Always inspect the Logs tab to determine which route actually ran.

## Why `hwdownload,format=nv12` is part of the stable path

On the tested GTX 1050 Ti / FFmpeg build, passing CUDA hardware frames directly to NVENC led FFmpeg to insert an incompatible automatic pixel-format conversion (`auto_scale`). The explicit `hwdownload,format=nv12` step made the hardware decode → system-memory frame transfer → hardware encode route work. This is a compatibility choice for the tested build, not a claim that zero-copy is impossible on every FFmpeg/GPU combination.

## Final MP4 Fast Start

The final MP4 uses `-movflags +faststart`. This places the MP4 `moov` index at the beginning for improved progressive playback/streaming compatibility. It can add a disk-intensive finishing pass after the video frames have been processed. v2.3.13 reduces redundant work by joining directly to the final output for audio mode None. Fast Start remains mandatory for the project's production YouTube output.

## Logging

The suite creates `logs/football_suite.log` and records FFmpeg commands, source metadata, chosen encoder, progress rate, throughput, output verification and exceptions. Logs can reveal personal paths and match names; sanitise before publishing externally.


## v2.4.5 camera discovery state

The downloader no longer persists camera IP or date-scan metadata to `.falcon_sync.json` under a match's `Raw Files` folder. `load_state()` creates transient in-memory search state and removes a legacy cache file if one is found. `save_state()` remains as a no-op compatibility shim for the standalone CLI and existing call sites. This ensures a new match folder or DHCP lease does not inherit stale discovery state.
