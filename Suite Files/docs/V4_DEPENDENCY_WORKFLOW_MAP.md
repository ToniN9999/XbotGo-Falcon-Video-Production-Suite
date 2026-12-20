# V4 Dependency and Workflow Map

**Audit baseline:** \`release/v4-preview\` at \`2dd789a18836f976ce9216cfb5cc7ad7662509d6\`.

This document maps current call paths and identifies the boundaries the new Qt application must introduce.

## 1. Current high-level dependency map

\`\`\`mermaid
flowchart TD
  QT["football_suite_qt.py<br/>PySide6 shell"] -->|launches separate process| TK["football_suite.py<br/>Tkinter workspace"]
  TK --> DLUI["falcon_gui.py<br/>embedded Tk downloader"]
  DLUI --> SYNC["falcon_sync.py<br/>Falcon network and transfer engine"]
  TK --> HIL["falcon_highlights.py<br/>marker parsing, planning and clips"]
  TK --> COMB["falcon_combined_export.py<br/>Combined Highlights"]
  TK --> FULL["falcon_full_match_export.py<br/>Full Match"]
  HIL --> TOOLS["FFmpeg / FFprobe / FFplay"]
  COMB --> TOOLS
  FULL --> TOOLS
  TK --> CFG["football_suite_config.json"]
  DLUI --> CFG
  SYNC --> I18N["falcon_i18n.py"]
\`\`\`

The diagram reflects the current implementation, not the target design. The target Qt application should call application services and must not launch \`football_suite.py\` or \`falcon_gui.py\`.

## 2. Current page-to-code map

| User page | Current GUI entry points | Current service/engine dependencies |
|---|---|---|
| Match Workflow | \`_workflow_context\`, \`_workflow_refresh\`, \`_workflow_export_combined\`, \`_workflow_export_full\`, \`_workflow_open_camera\` | Path helper in \`football_suite.py\`; marker inspection in \`falcon_highlights\`; clip engine; Combined and Full Match exporters |
| Camera Download | \`_build_camera_tab\`; callback wiring into \`falcon_gui.App\` | \`falcon_gui.App\`; \`falcon_sync\`; \`falcon_i18n\`; filesystem |
| Highlight Generation | \`_preview_highlights\`, \`_edit_marker_points\`, \`_make_highlights\`, \`_play_highlight_preview\` | \`falcon_highlights\`; FFprobe/FFmpeg/FFplay |
| Combined Highlights | \`_combined_config\`, \`_export_combined\`, \`_stop_combined_export\`, \`_combined_finished\` | \`falcon_combined_export.export\` |
| Full Match | \`_save_full_settings\`, \`_export_full_match\`, \`_stop_full_match\`, \`_full_match_finished\` | \`falcon_full_match_export.export\` |
| Thumbnail Frame Picker | \`_preview_thumbnail_frame\`, \`_save_thumbnail_frame\` | Direct FFprobe/FFmpeg subprocess calls inside GUI callbacks |
| Settings | \`_save_highlight_settings\`, \`_save_combined_settings\`, \`_save_full_settings\`, \`_save_workflow_settings\` | Direct JSON load/write functions in \`football_suite.py\`; downloader preference saver in \`falcon_gui.py\` |
| Logs | \`_log_event\`, display helpers | Python logging and \`Suite Files/logs/football_suite.log\` |
| About | Qt shell informational page | No production engine |

## 3. Current call flows

### Camera discovery and download

\`\`\`mermaid
sequenceDiagram
  participant UI as falcon_gui.App (Tk)
  participant Sync as falcon_sync
  participant Camera as Falcon HTTP server
  UI->>Sync: load_state(destination)
  UI->>Sync: find_camera(state, preferred_ip, cancel, progress)
  Sync->>Camera: verify Falcon signature / match lock
  Sync-->>UI: verified IP or no device
  UI->>Sync: find_days(IP, lookback, cancel)
  Sync->>Camera: probe date folders
  loop Each discovered date
    UI->>Sync: scan_day(IP, date, cancel, progress)
    Sync->>Camera: scan metadata for timestamps
  end
  Sync-->>UI: recording dictionaries
  UI->>Sync: match_info(IP, match_id, cache)
  UI->>Sync: download(IP, MP4 path, target, progress, cancel, reconnect_prompt)
  UI->>Sync: download sidecars into Raw Files/.data
  UI-->>UI: download_complete callback
\`\`\`

Current details:

- Manual preferred IP is tried first, then a previously discovered IP, then local IPv4 discovery.
- Falcon discovery uses a ThreadPoolExecutor; date scanning and metadata scanning also use thread pools.
- \`scan_day\` probes one second-resolution metadata candidate per second of a day, validates against generic fallback responses and applies a safety cap of 500 recordings/day.
- MP4 download uses HTTP Range requests and resumes from \`.part\`; sidecars are downloaded afterwards.
- The downloader itself runs a worker thread and places UI events on a queue. The Tk event loop polls that queue every 100 ms.
- Reconnect interaction is currently implemented by a blocking worker wait on a response event while the Tk UI displays the modal Retry/Cancel prompt.

**Target boundary:** \`CameraService\` should expose discovery/list/download operations returning typed results. The Qt page receives service task events. The existing Tk downloader UI and its event queue should not be reused.

### Marker inspection and clip generation

\`\`\`mermaid
sequenceDiagram
  participant UI as Tk Highlight / Workflow pages
  participant HI as falcon_highlights
  participant Files as MP4 and .data sidecars
  participant FF as FFprobe / FFmpeg
  UI->>HI: load_marker_events(video, config)
  HI->>Files: read .mark or .mark.edits.json
  UI->>HI: read_track_file(.track, config)
  UI->>HI: match_markers_to_track(events, points, tolerance)
  UI->>HI: probe_video_duration(video)
  UI->>HI: build_clip_jobs(video, events, duration, settings)
  UI->>HI: run(video, config_path, data_dir, dry_run=False, callbacks, cancel_event)
  HI->>FF: probe source and generate clips
  HI-->>UI: progress callbacks / logs / completion or cancellation
\`\`\`

Marker overlays are separate from the camera's original \`.mark\` file. The clip engine checks marker/track alignment, clamps clip windows to the MP4 duration, merges overlapping/nearby windows and writes a manifest. It writes each clip to a temporary \`.partial.mp4\` then replaces the final clip after success. It uses a cancellation event and raises \`HighlightsCancelled\`.

**Target boundary:** \`MarkerService\` handles parse/edit/preview data operations; \`ClipService\` calls the engine run operation. UI must not duplicate marker-time maths or FFmpeg command construction.

### Combined Highlights

Current path:

1. \`_export_combined\` validates source and output name.
2. It derives the clips folder and checks for MP4s.
3. It checks overwrite confirmation and reads \`combined_highlights\` settings.
4. It creates a \`threading.Event\`, disables controls and starts a daemon thread.
5. The thread dynamically imports \`falcon_combined_export.py\` and calls \`export(clips_dir, output, settings, progress, status, cancel_event)\`.
6. Callbacks schedule Tk updates through \`after(0, ...)\`.
7. \`ExportCancelled\` is mapped to a cancelled UI state; other errors are logged and shown.
8. On success it produces MP4/JPG and can optionally delete clip inputs after export.

The engine itself owns the FFmpeg filter graph, transition and audio assembly, profile selection, NVENC smoke-test/fallback, thumbnail and final output handling.

### Full Match

Current path:

1. \`_export_full_match\` validates source, name, output path and overwrite choice.
2. It saves and validates the settings currently visible in the UI.
3. It starts an elapsed timer, creates a cancellation event and starts a daemon thread.
4. The thread dynamically imports \`falcon_full_match_export.py\` and calls \`export(source, output, settings, progress, status, log, cancel_event)\`.
5. Progress reports percentage, stage, elapsed/remaining and optional detail; GUI schedules updates on the Tk event loop.
6. On success the engine verifies final MP4/JPG and atomically replaces the target; on cancellation it removes temporary outputs.

The engine selects original/YouTube Optimised behaviour and hardware/software encoder path. The GUI interprets progress messages to add user-friendly explanations, which should move into structured service events rather than be inferred from message substrings.

### Match Workflow orchestration

Current Match Workflow is not a separate service. It is spread across methods on the Tk \`Suite\` class.

\`\`\`mermaid
flowchart TD
  A["User selects MP4 and match name"] --> B["_workflow_refresh: inspect file, markers, track and expected outputs"]
  B --> C["Review marker overlay"]
  C --> D["Create Combined Highlights"]
  D --> E["_make_highlights -> falcon_highlights.run"]
  E -->|success| F["_export_combined -> falcon_combined_export.export"]
  E -->|cancel/error| X["Stop pipeline; do not continue"]
  F -->|cancel/error| X
  F -->|success| G{"after_combined"}
  G -->|combined_only| H["Completion dialog"]
  G -->|combined_then_full| I["_workflow_start_full_match_after_combined"]
  I --> J["_export_full_match -> falcon_full_match_export.export"]
\`\`\`

Camera discovery/download remains manual and occurs before or outside this pipeline. A complete Qt Match Workflow must not be developed as a real end-to-end page until Camera, Clip, Combined and Full Match services are independently available and tested.

## 4. Engine public API inventory

The new service adapters should wrap these existing public functions first and preserve their semantics:

| Module | Existing callable | Key contract |
|---|---|---|
| \`falcon_sync\` | \`find_camera(state, forced_ip, log, days, progress, cancel)\` | Verified camera IP or \`None\`; raises \`Cancelled\` |
| \`falcon_sync\` | \`find_days(ip, days, only_date, log, cancel)\` | Sorted date-folder identifiers |
| \`falcon_sync\` | \`scan_day(ip, day, progress, cancel, method_callback, diagnostic_callback)\` | Recording metadata dictionaries |
| \`falcon_sync\` | \`match_info(ip, match_id, cache)\` | Match metadata dictionary |
| \`falcon_sync\` | \`download(ip, remote_path, dest_path, progress, cancel, log, reconnect_prompt)\` | Transfer result string; resumable partial file |
| \`falcon_sync\` | \`download_recording_data(ip, day, video, dest_dir, progress, cancel, log)\` | Sidecar transfer results |
| \`falcon_highlights\` | \`load_marker_events(video, config_path, data_dir)\` | Config, effective events, sidecar paths and overlay path |
| \`falcon_highlights\` | \`read_track_file(path, config)\` | Track points, duration and FPS |
| \`falcon_highlights\` | \`match_markers_to_track(events, points, max_delta)\` | Enriched/validated marker events |
| \`falcon_highlights\` | \`build_clip_jobs(video, events, duration, config)\` | Planned clip-job dictionaries |
| \`falcon_highlights\` | \`run(video, config_path, data_dir, dry_run, progress_callback, log_callback, cancel_event)\` | Integer result; raises engine exceptions |
| \`falcon_combined_export\` | \`export(clips_dir, output, settings, progress, status, cancel_event)\` | Final output path; raises \`ExportError\`/\`ExportCancelled\` |
| \`falcon_full_match_export\` | \`export(source, output, settings, progress, status, log, cancel_event)\` | Final output path; raises \`FullMatchExportError\`/\`FullMatchExportCancelled\` |

The exporters are substantially more UI-independent than the main application. They accept plain paths, dictionaries and callbacks, and do not import Tkinter or PySide6.

## 5. Coupling and risk findings

| Finding | Consequence | Architecture response |
|---|---|---|
| Tkinter callbacks own workflow sequencing and validation | Business rules cannot be tested without importing the GUI module | Move validation and orchestration into plain-Python services |
| Downloader has its own Tk UI, thread and queue protocol | Reusing it would couple Qt to Tk and maintain two UI frameworks | Call \`falcon_sync\` through a new CameraService |
| UI updates are spread through closures and \`after()\` callbacks | Progress semantics differ and callbacks can capture widget state | Use one typed task-event contract and Qt signal bridge |
| Engine cancellation exceptions differ | UI must branch on exception class names | Translate engine exceptions at service boundary to typed task outcomes |
| Engine modules use different FFmpeg resolvers | Different operations may run different FFmpeg builds | Add one \`MediaToolchain\` resolver and pass executable paths/adapters |
| Thumbnail probing/extraction runs synchronously in UI callbacks | UI can freeze during probe or frame extraction | Move both operations into background tasks |
| Config ownership is fragmented | Settings can be read/written by multiple modules with inconsistent paths | Use one ConfigManager injected into services and pages |
| Camera sync module computes its own config path inside \`Suite Files\` | It does not match the documented launcher-root config location | Remove module-global path; pass config path/values explicitly |
| Full Match GUI derives explanations from status text | UI is coupled to wording emitted by engine | Emit structured stage identifiers plus human-readable messages |
| No task/job domain model exists | Cannot reliably track task identity, progress, cancellation or history | Add task IDs, typed progress/results and lifecycle state |

## 6. Target dependency rule

The intended direction is:

\`\`\`text
Qt Pages -> Application Services -> Engine Adapters -> Existing Engine Modules
          -> Core Models / Config / Logging / Toolchain
\`\`\`

Core models, services and engine modules must not import Qt widgets, Tkinter, page classes or GUI-specific state. UI receives events and renders them. A service should be executable in a unit test without creating a QApplication.
