# V4 Current Functionality Inventory

**Audit baseline:** XbotGO V4.1.7  
**Source branch:** \`release/v4-preview\`  
**Audited commit:** \`2dd789a18836f976ce9216cfb5cc7ad7662509d6\`  
**Audit purpose:** Record the real current behaviour before building the independent Qt application.

This document describes functionality found in the source at the audited commit. It distinguishes existing engine capability from the current GUI implementation and from behaviour that has only been documented or historically tested.

## 1. Current application state

V4.1.7 is not yet a native Qt production application. The PySide6 application in \`football_suite_qt.py\` provides the approved shell, navigation, branding, themes, logs and information pages. Its production actions open the existing Tkinter application as a separate process. The actual camera, marker, clip and export workflows remain in \`football_suite.py\` and \`falcon_gui.py\`.

The main source files at the audit baseline are:

| File | Approximate size | Current responsibility |
|---|---:|---|
| \`football_suite.py\` | 145.6 KB / 2,420 lines | Main Tkinter application, page construction, settings, orchestration, progress, dialogs and workflow logic |
| \`football_suite_qt.py\` | 27.3 KB | PySide6 transitional shell and page placeholders |
| \`falcon_gui.py\` | 31.3 KB / 661 lines | Standalone/embedded Tkinter Falcon downloader UI and its background event queue |
| \`falcon_sync.py\` | 36.8 KB / 883 lines | Falcon network discovery, metadata scan, recording and sidecar download |
| \`falcon_highlights.py\` | 33.6 KB / 774 lines | Marker/track parsing, marker overlays, clip planning, FFmpeg clip generation and manifest |
| \`falcon_combined_export.py\` | 26.7 KB / 566 lines | Combined Highlights FFmpeg export |
| \`falcon_full_match_export.py\` | 50.9 KB / 893 lines | Full Match export, probing, hardware selection, progress and output verification |
| \`falcon_i18n.py\` | 8.1 KB | Italian/English strings used by the Falcon downloader |
| \`lucide_icons.py\` | 12.1 KB | Shared Lucide SVG paths and Qt/Tk icon rendering helpers |

There is no established \`app/\` or \`ui/\` package yet. The GUI class currently owns a substantial amount of application logic.

## 2. User-facing pages and functionality

### Match Workflow

Current functions include:

- Select an existing Falcon MP4 and enter a match/video name.
- Derive expected individual clips, Combined Highlights and Full Match output locations.
- Inspect marker and track sidecars and show stage readiness.
- Open Camera Download, review marker points, generate clips, start Combined Highlights, start Full Match and open the match folder.
- Generate individual clips before Combined Highlights when the workflow action is used.
- Optionally start Full Match after a successful Combined Highlights export using the saved \`workflow.after_combined\` preference.
- Show individual clip, Combined Highlights and Full Match progress, status, elapsed time, remaining estimates and Stop controls.
- Reset progress indicators when a new workflow run starts.

Important limits:

- The workflow does not automatically discover or download camera recordings; Camera Download is a separate manual operation.
- Readiness is derived from the selected MP4, sidecars and expected files on disk. There is no persistent job database, retry/resume model or output fingerprinting.
- “Output found” means a file with the expected name exists; it does not prove that it was generated from the latest marker edits or settings.

### Camera Download

The embedded downloader currently provides:

- Preferred Falcon IP, previously discovered IP and local IPv4 network discovery.
- Falcon identity verification using its SD-card metadata signature rather than accepting a generic HTTP/nginx response.
- Search over recent date folders and metadata for recordings.
- Recording table with date, time, filename, size, duration, match name and local download status.
- Download missing recordings or selected recordings.
- Download progress, speed, status, per-file and overall progress.
- Resumable transfer using HTTP range requests and temporary \`.part\` files.
- Reconnect prompt with Retry or Cancel when the camera connection is interrupted.
- Sidecar download into the local \`.data\` folder.
- Download completion notification and selection of the latest successful MP4 for Highlight Generation and Full Match.
- Destination, look-back period, preferred IP, rescan preference and downloader language settings.

Current implementation detail: \`falcon_gui.App\` owns its own \`threading.Thread\`, queue-based event protocol and Tkinter controls. The new Qt Camera Download page must call the camera engine/service directly; it must not embed this Tkinter UI.

### Highlight Generation

Current functionality includes:

- Select a Falcon MP4 and set a match/video output name.
- Load marker events from the original \`.mark\` sidecar or an edited overlay.
- Parse Falcon \`.track\` data and match marker times to recorded frames within a configurable tolerance.
- Optionally include start markers; the current loader normalises marker types to Falcon click markers.
- Build planned clip windows using configured pre-roll, post-roll and merge gap.
- Preview planned clips in a table and play a selected segment using FFplay.
- Edit marker times, add/remove markers, save an overlay and restore original markers.
- Generate individual MP4 clips, with per-clip and overall progress and cancellation.
- Write a manifest containing source, timing, settings and generated clip details.
- Remove obsolete files listed by the previous manifest for the same source after a successful replacement plan; unrelated files are not intentionally removed.

The original camera \`.mark\` file is not modified. User edits are stored separately as \`<video-stem>.mark.edits.json\`.

### Combined Highlights

Current functionality includes:

- Use individual clips from the configured clips folder.
- Add up to two intro videos and an outro.
- Select transition type and duration.
- Include original highlight audio and/or optional background music.
- Configure music volume and fade-out behaviour.
- Configure output bitrate, preset/CRF values and thumbnail capture time.
- Optionally attempt NVIDIA NVENC for final video encoding. The current setting defaults off; the exporter performs a real-source compatibility smoke test and falls back to libx264 if the preflight fails.
- Generate the MP4 and a JPG thumbnail.
- Cancel safely, remove incomplete build files and preserve a previously completed output where supported.
- Optionally delete individual clips after a successful export.

The exporter chooses an output profile based on the source clips and graphics; it is not simply a fixed 4K profile.

### Full Match Generation

Current functionality includes:

- Independent source MP4 selection and match/video name.
- Intro 1, intro 2 and outro.
- Audio modes: None, Original or Background music.
- Background music file and volume.
- Original Quality and YouTube Optimised modes.
- YouTube bitrate, preset and CRF settings.
- Hardware H.264 encoder selection after smoke tests, with software fallback.
- For the tested NVIDIA route, NVDEC decoding, NV12 download to system memory and NVENC H.264 encoding are supported by the selected FFmpeg build.
- Detailed stage/progress reporting, elapsed time, estimates and cancellation.
- MP4 and JPG thumbnail generation, with final output validation and atomic replacement.

The Full Match exporter prefers the bundled FFmpeg tools under \`Suite Files/tools/ffmpeg/bin\`, then falls back to PATH.

### Thumbnail Frame Picker

A separate manual tool currently:

- Selects an MP4.
- Probes duration with FFprobe.
- Accepts exact time in seconds and provides a slider.
- Previews a scaled frame.
- Saves a high-quality JPG next to the selected MP4.
- Confirms before replacing an existing JPG.

It is currently implemented directly in Tkinter callbacks with synchronous subprocess calls.

### Settings

Existing settings groups:

- Appearance: Light/Dark theme.
- Match Workflow: Combined Highlights only, or Combined Highlights followed by Full Match.
- Camera Download: look-back days, preferred IP, rescan option and downloader language.
- Highlight Generation: pre-roll, post-roll, merge gap, track matching tolerance, clips output folder, start-marker inclusion, required track and overwrite.
- Combined Highlights: intro/outro, music, original audio, cleanup, optional GPU encoding, transitions, volumes, fade, thumbnail time and bitrate.
- Full Match: intro/outro, audio mode, music, thumbnail time, export mode, bitrate, preset and CRF.

### Logs and About

- Logs show application activity and diagnostics, support select-all, clear on-screen display and open the persistent log file.
- The About page describes application version, camera validation and the Qt migration state.
- V4.1.7 contains the approved XbotGO wordmark and full logo at the bottom of the sidebar.

## 3. File and output behaviour

Typical camera download layout:

\`\`\`text
<Recording destination>/
  <Match folder>/
    Raw Files/
      VID_....mp4
      .data/
        VID_....mark
        VID_....track
        VID_....vdata
        ...
    Highlights - <match name>.mp4
    Highlights - <match name>.jpg
    Full Match - <match name>.mp4
    Full Match - <match name>.jpg
    Raw Files/Highlights Clips/
      <recording>_highlight_001_....mp4
      <recording>_highlights_manifest.json
\`\`\`

The clips folder can be relative to the recording folder or an absolute configured path. Final Combined Highlights and Full Match outputs use the match root when the input video is inside a folder named \`Raw Files\`; otherwise they use the source video's parent folder.

## 4. Existing automated tests

There are 61 test cases across nine unittest files at the audited commit:

| Test file | Cases | Current coverage |
|---|---:|---|
| \`test_falcon_discovery.py\` | 10 | Falcon signature verification, discovery stopping/progress/cancellation, date-folder scan and legacy cache handling |
| \`test_download_reconnect.py\` | 2 | Partial download resume after reconnect and cancellation |
| \`test_download_notice.py\` | 3 | Completion/partial-error notice and destination preview |
| \`test_marker_editor.py\` | 3 | Separate edit overlay, empty overlay rejection and click-marker normalisation |
| \`test_combined_nvenc.py\` | 9 | NVENC preflight, fallback, output arguments and default CPU behaviour |
| \`test_export_cancel.py\` | 4 | Combined/Full Match subprocess cancellation and partial-output cleanup |
| \`test_workflow_tab.py\` | 19 | Output paths, marker preview windows, manifest scoping, scroll helpers and workflow preference persistence |
| \`test_lucide_icons.py\` | 4 | Shared icon catalogue and label mapping |
| \`test_qt_interface_regressions.py\` | 7 | Qt page registration, button, branding, About layout and theme surfaces |

These are source-level test counts, not a claim that all tests have passed on this audit run. There is no GitHub Actions workflow in the audited repository tree, so the suite is not currently being run automatically on every push or pull request.

## 5. Known gaps before native Qt migration

- No Qt production page is connected to a production service yet.
- The main Tkinter application owns orchestration, validation, dialogs, state and thread callbacks.
- The Falcon downloader UI has a separate Tk event queue and thread lifecycle.
- Thumbnail probing and frame extraction currently run synchronously from Tkinter callbacks.
- FFmpeg path resolution is not centralised. Full Match prefers the bundled runtime; other engines rely on PATH (which the legacy launcher sets).
- The camera sync module's data-config path points inside \`Suite Files\`, while the documented user config is beside the launcher. This must be corrected through an explicit config path dependency before custom camera sidecar suffix settings are relied upon.
- Error and cancellation types differ between camera, clip, Combined Highlights and Full Match modules.
- No persistent task history, workflow retry/resume system or stale-output fingerprinting exists.
- Cameleon compatibility is unverified. Falcon is the only camera platform to be treated as validated unless separately tested.

## 6. Scope of this inventory

This is a code and documentation inventory at the specified Git commit. It does not assert that every listed operation has been revalidated on the target Windows PC as part of this audit. Historical hardware evidence is recorded separately in \`TESTED_BASELINE.md\`; it should not be confused with current V4.1.7 end-to-end validation.
