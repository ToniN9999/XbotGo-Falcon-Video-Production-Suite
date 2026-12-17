# V4 Data and Configuration Specification

**Audit baseline:** V4.1.7, commit \`2dd789a18836f976ce9216cfb5cc7ad7662509d6\`.

This specification records the current on-disk layout and the compatibility rules the new application must retain.

## 1. Configuration file location and protection

Current documented location:

\`\`\`text
<application root>/
  Football Match Production Suite.bat
  football_suite_config.json
  Suite Files/
    ...
\`\`\`

- The configuration is machine/user-specific and is excluded from Git by \`.gitignore\`.
- Do not commit real user config, because it may contain absolute paths to recordings, music, graphics and output folders.
- The Qt shell and legacy Tkinter suite both resolve the config path as the parent of \`Suite Files\`.
- The Falcon downloader is embedded with an explicit \`suite_config_path\` and stores its preferences under \`download_gui\`.
- Standalone Falcon GUI mode historically uses a separate \`~/.falcon_sync_gui.json\` file.

The V4 application should continue to use one config file beside the launcher for the first native-Qt releases. Introduce a schema version and migrations, but do not move the file to a different location without a deliberate migration and backup.

## 2. Current top-level sections

The keys below reflect the source and configuration documentation. Optional fields may be absent and should receive validated defaults.

| Section | Key | Persistence/current meaning |
|---|---|---|
| Root | \`ui_theme\` | Persistent \`Light\` or \`Dark\` |
| Root | \`recording_destination\` | Persistent parent directory for match folders |
| \`download\` | \`days_back\` | Camera date-search preference used by sync logic |
| \`download\` | \`data_suffixes\` | Optional sidecar suffixes; defaults include \`.cover\`, \`.mark\`, \`.track\`, \`.vdata\`, and \`_common_debug_file.tar.gz\` |
| \`download\` | \`try_directory_listing\` | Whether to inspect an exposed \`.data\` directory listing |
| \`download_gui\` | \`dest\` | Downloader destination, normally active match's \`Raw Files\` folder |
| \`download_gui\` | \`days\` | Search look-back in days (UI accepts 1–730) |
| \`download_gui\` | \`ip\` | Optional preferred Falcon IP |
| \`download_gui\` | \`rescan\` | Force re-scan of all recording days rather than using scan results |
| \`download_gui\` | \`lang\` | Downloader language, currently English or Italian |
| \`highlights\` | \`before_seconds\`, \`after_seconds\` | Pre/post marker window |
| \`highlights\` | \`highlight_merge_gap_seconds\` | Merge neighbouring marker windows |
| \`highlights\` | \`output_folder\` | Clip output folder; relative paths are resolved from the selected MP4's parent |
| \`highlights\` | \`marker_types\` | Normalised by current engine to click markers |
| \`highlights\` | \`include_start_marker\` | Optional inclusion of start marker |
| \`highlights\` | \`require_track_file\` | Require .track sidecar before planning/generation |
| \`highlights\` | \`track_max_match_delta_seconds\` | Max marker/track time mismatch |
| \`highlights\` | \`overwrite\` | Whether matching existing clips can be replaced |
| \`highlights\` | \`encoding\`, \`accurate_video_codec\`, \`accurate_preset\`, \`accurate_crf\` | Clip encoding options used by the engine |
| \`highlights\` | \`audio_codec\`, \`audio_bitrate\`, \`write_manifest\` | Clip audio and manifest behaviour |
| \`combined_highlights\` | \`intro_1\`, \`intro_2\`, \`outro\` | Graphics paths |
| \`combined_highlights\` | \`music_file\`, \`music_enabled\`, \`music_volume\`, \`music_fade_out\` | Background music settings |
| \`combined_highlights\` | \`original_audio_enabled\` | Include original clip audio |
| \`combined_highlights\` | \`transition\`, \`transition_seconds\` | Join transition and overlap |
| \`combined_highlights\` | \`delete_clips_after_export\` | Cleanup individual clips after success |
| \`combined_highlights\` | \`preset\`, \`crf\`, \`thumbnail_time_seconds\`, \`video_bitrate_kbps\` | Quality and thumbnail options |
| \`combined_highlights\` | \`use_gpu_encoding\` | Optional NVENC path, default off |
| \`full_match\` | \`source_video\` | Current Full Match source selection is persisted independently |
| \`full_match\` | \`intro_1\`, \`intro_2\`, \`outro\` | Graphics paths |
| \`full_match\` | \`audio_mode\`, \`music_file\`, \`music_volume\` | None/Original/Background audio options |
| \`full_match\` | \`export_mode\`, \`youtube_bitrate_kbps\` | Original or YouTube Optimised |
| \`full_match\` | \`preset\`, \`crf\`, \`thumbnail_time_seconds\` | Quality and thumbnail options |
| \`workflow\` | \`after_combined\` | \`combined_only\` or \`combined_then_full\` |

Not every historical key is necessarily surfaced in the current Settings UI. Preserve valid engine settings even if a page does not expose them yet.

## 3. Session-only state

The following must not be persisted as active selections:

- Match Workflow source recording and match/video name.
- Camera Download match-folder name.
- Highlight Generation output name.
- Full Match output name.
- Current task ID, progress, ETA, cancellation state and camera connection.
- Current marker-editor unsaved changes.

The Full Match source recording is an exception: the current application intentionally persists \`full_match.source_video\` independently. Keep that behaviour unless a later design decision changes it.

The workflow follow-on preference is saved only when the user presses Save Workflow settings. Changing active match selection must not accidentally commit an unsaved follow-on choice.

## 4. Current defaults and validation

### Highlight Generation

| Setting | Current default / validation |
|---|---|
| Before seconds | 10; numeric, non-negative |
| After seconds | 3; numeric, non-negative |
| Merge gap | 8 seconds; numeric, non-negative |
| Track tolerance | 0.15 seconds; numeric, non-negative |
| Output folder | \`Highlights Clips\` |
| Marker types | Click markers (normalised by engine) |
| Include start marker | False |
| Require track file | True |
| Overwrite | False |
| Clip encoding | Accurate, libx264, veryfast, CRF 18 |
| Audio codec | AAC, 192 kbps |
| Manifest | Enabled by engine default |

### Combined Highlights

| Setting | Current default |
|---|---|
| Intro 1, intro 2, outro | Empty |
| Background music | Disabled |
| Original audio | Enabled |
| Music volume | 0.35 |
| Music fade-out | 5 seconds |
| Transition | Cross dissolve |
| Transition duration | 0.5 seconds |
| Delete clips after export | False |
| Preset / CRF | veryfast / 18 |
| Thumbnail time | 1.1 seconds |
| Video bitrate | 27,500 kbps |
| NVENC | Disabled |

Current Settings validation includes transition 0–3 seconds, volume 0–1, non-negative fade/thumbnail time and bitrate 5,000–100,000 kbps.

### Full Match

| Setting | Current default |
|---|---|
| Export mode | YouTube Optimised |
| Audio mode | None |
| Music volume | 0.35 |
| Thumbnail time | 1.1 seconds |
| Preset / CRF | veryfast / 18 |
| YouTube bitrate | 27,700 kbps |

Current validation includes audio mode \`none\`, \`original\` or \`background\`; volume 0–1; non-negative thumbnail time; CRF 0–51; YouTube bitrate 8,000–50,000 kbps; and a valid music file when Background mode is selected.

## 5. Filesystem layout and path rules

Camera downloads are stored in:

\`\`\`text
<recording_destination>/<match_folder>/Raw Files/
  VID_....mp4
  .data/
    <video-stem>.mark
    <video-stem>.track
    <video-stem>.vdata
    ...
\`\`\`

Marker edits are stored separately as:

\`\`\`text
Raw Files/.data/<video-stem>.mark.edits.json
\`\`\`

Do not overwrite or modify the original Falcon \`.mark\` sidecar when editing markers.

Output rules:

- If the selected source is in a folder named \`Raw Files\`, the match root is its parent match folder.
- Otherwise, the source video's parent is the match root.
- The clip output folder is relative to the source video's parent unless the configured clips path is absolute.
- Combined output is \`Highlights - <safe match name>.mp4\` in the match root, with a JPG beside it.
- Full Match output is \`Full Match - <safe match name>.mp4\` in the match root, with a JPG beside it.
- The clip manifest is stored in the clip output folder and is used to identify obsolete files belonging to the same source/plan.

All new path and filename rules must have unit tests, including absolute paths, relative paths, invalid Windows characters, path traversal and sources outside a \`Raw Files\` directory.

## 6. V4 configuration contract

The new \`ConfigManager\` should provide:

- A single load/validate/default/migrate/save API.
- A documented schema version at the root, e.g. \`schema_version\`.
- Atomic writes: write a temporary file, flush it, then replace the original.
- A timestamped backup before a destructive migration.
- Preservation of unknown-but-valid keys during the early migration period.
- Typed settings models for each section; pages must not write arbitrary dictionaries directly.
- Separation between persistent settings and session state.
- Tests for absent, malformed, old-version and partially populated config files.

Proposed migration policy:

1. Load existing legacy JSON without changing it.
2. Normalise missing sections and values in memory.
3. Apply explicit schema migrations one version at a time.
4. Save only when settings are saved or a migration is intentionally committed.
5. Never write a personal config file into Git.

## 7. Audit issue to fix

\`falcon_sync.py\` defines a module-level \`DATA_CONFIG\` path relative to its own file under \`Suite Files\`, while the documented main config is beside the launcher. The new service layer must pass the canonical configuration location or already-validated settings into the sync engine; engine modules must not independently guess where the user config lives.

## 8. Runtime tools and environment

- Required tools: FFmpeg, FFprobe and FFplay.
- Bundled runtime location: \`Suite Files/tools/ffmpeg/bin\`; binaries are excluded from Git.
- The installer pins a tested FFmpeg-Builds package and verifies SHA-256.
- Full Match prefers the bundled executable; the legacy launcher adds the bundled \`bin\` directory to PATH for the other engines.
- New V4 code should use one injected \`MediaToolchain\`/tool resolver so all operations select and log the same executable paths and versions.
- Hardware acceleration must be capability-tested; a GPU model alone is not proof that the installed FFmpeg build and driver can use it.

## 9. Logging and privacy

- Current log: \`Suite Files/logs/football_suite.log\`.
- User logs and configuration are excluded from Git.
- Avoid recording full personal paths in telemetry or CI artifacts. Local troubleshooting logs may include source/output paths, so keep them local unless the user explicitly shares them.
