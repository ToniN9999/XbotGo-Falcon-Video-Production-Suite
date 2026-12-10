> V3 development preview: **v3.0.0-alpha.2** on branch `v3`. Stable v2.4.8 remains on `main`. References to v2.3.13 and v2.4.8 below describe validated historical hardware behaviour. See [V3_WORKFLOW.md](V3_WORKFLOW.md) for the Match Workflow design and [v2.4.8 Windows validation](TESTED_V2.4.8.md) for the stable benchmark.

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


## v2.4.6 camera discovery

The camera discovery worker reports each completed address probe to the GUI. The dedicated discovery bar is reset at the start of each search and reaches completion when the first verified Falcon is found or the address list is exhausted. A verified Falcon is accepted only after `is_falcon()` confirms the non-HTML root-level `/.data/match/.lock` resource. Once found, queued probes are cancelled and the worker does not wait for unrelated hosts.

## v2.4.7 marker editing, cancellation and GPU diagnostics

Marker edits are stored as a per-recording `.mark.edits.json` overlay in the Falcon `.data` directory. The source `.mark` file is read-only from the suite's perspective. Preview and clip generation use the overlay when present; deleting the overlay restores the original marker data.

The embedded Camera Download Stop action now cancels network discovery as well as date/metadata scanning and file transfers. Individual clip, Combined Highlights and Full Match operations each have independent cancellation events. FFmpeg render processes are terminated on cancellation, incomplete working outputs are removed, and completed downloads/clips or previous completed export files are retained.

Full Match resolves FFmpeg from `Suite Files/tools/ffmpeg/bin` before system `PATH`. On the GTX 1050 Ti test platform, install the pinned FFmpeg 8.1.3 package using `Install-FFmpeg.ps1`; it is compiled for the NVENC API level supported by the installed driver. The exporter first tests the actual NVDEC CUDA decode, NV12 frame download and H.264 NVENC output path against the selected source. It uses the segmented hardware path only if validation succeeds; otherwise it logs the failure and uses the single-pass fallback.


## v2.4.8 download, marker and Combined Highlights refinements

The embedded downloader's `download_complete` queue event carries the completed MP4 list and per-operation error count. The parent app uses the callback to select the latest non-empty MP4 for both Highlights and Full Match and show a success, partial-success or no-files notice.

The suite's marker configuration normalises the accepted marker type to `click` (with the existing optional `start` marker flag). Marker overlays remain per-recording JSON and do not modify Falcon `.mark` files. After saving or deleting the overlay, the GUI reruns marker/track matching and `build_clip_jobs()` to replace the planned-clips preview immediately.

Combined Highlights keeps the CPU `filter_complex` graph. When the opt-in `combined_highlights.use_gpu_encoding` setting is true, the exporter performs a short encode from the first real highlight at the planned output size and frame rate using `h264_nvenc`, `-rc vbr`, `-cq 18`, and the configured bitrate/peak/buffer limits. On success, the final render uses NVENC; if the preflight fails, it logs a warning and uses the previous `libx264` command. If the full NVENC render fails after preflight, it retries once with the original CPU preset. The option defaults to false: matched resolution/rate/bitrate settings do not make two different H.264 encoders perceptually identical, so a user should compare NVENC output against the CPU reference before enabling it for regular production.