# XbotGO Football Match Production Suite — V4.7.1

This folder contains the native Qt V4 application, its production services, tests, tools and documentation. **V3.0.3 on `main` remains the stable production baseline** while native V4 continues through staged testing on `v4-development`.

## V4.7.1 scope

V4.7.1 refines the native Qt Thumbnail Frame Picker workflow introduced in V4.7.0.

- Select a Falcon MP4 and probe its duration and video dimensions with the shared FFprobe toolchain.
- Choose a frame using a precise time entry to millisecond precision or a timeline slider. The initial frame time is 1.1 seconds; the last-used value is saved globally and restored on the next launch. A short recording clamps the active selection without changing the saved preference.
- Browse loads the selected video automatically. A manually entered or pasted path can be loaded by pressing Enter; the redundant Load Video button is removed.
- Use a wider success dialog that presents the JPG filename and frame time clearly without displaying an unwieldy full path in the message.
- Preview the selected frame embedded in the Qt page, scaled to fit the available space while preserving aspect ratio.
- Save a full-resolution JPG beside the source MP4 using FFmpeg quality setting 2. Ask before replacing an existing JPG.
- Run probing, preview extraction and JPG generation through the shared background TaskManager with status, progress and cancellation.
- Use unique temporary preview files and atomic JPG replacement to avoid fixed-name collisions and partial destination files.
- Correct Combined Highlights stage ETA reporting, Full Match settings-change validation guidance and Highlight Generation Match Name field width.
- Keep Full Match and Combined Highlights export pipelines unchanged.

V4.8 Match Workflow remains the next planned milestone.

## V4.7.1 validation

**Windows CI passed:** Python compilation succeeded and all **144 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12.10 and PySide6 6.12.1. This includes the three new Thumbnail Frame Picker tests and the V4.6.6 regression corrections.

Windows CI validation for V4.7.1 is pending. The V4.7.0 baseline passed 144 unit and Qt smoke tests.

Automated tests use synthetic fixtures. Real Falcon recordings, JPG visual quality and interactive Windows GUI behaviour still require acceptance testing on the target PC.


## V4.6.2 retained functionality

V4.6.2 restores separate Home/Away Full Match Intro assets while retaining the shared Match Name and compact Source/Destination layouts introduced in V4.6.1.

- Native Camera Download and Highlight Generation.
- Marker and track validation, marker editing and a planned-clips table that populates after marker loading.
- Individual clip generation as a separate action.
- Combined Highlights can validate the planned set, create missing clips and export in a single background operation.
- Embedded video preview, optional fullscreen playback and an optional non-modal Mini Player Pop Out.
- General, Highlights and Full Match Settings tabs. General stores Home/Away Highlight Intro, Squad Intro and Outro; Full Match stores its own Home/Away Full Match Intro and uses the shared Squad Intro and Outro.
- Mini Player uses the application theme and stops selected-clip playback at its planned end, while retaining the full-recording timeline for manual source review.
- Combined Export ETA uses a smoothed recent rendering rate; on the final stage, the current-stage and complete-workflow remaining times agree.
- Create Combined Highlights first prepares and displays the planned clip table, then generates missing clips and exports.
- The Video Preview fullscreen and Mini Player options are saved in the configuration and restored on startup.
- Top-bar remaining time reports the current clip/export stage; bottom-bar remaining time reports the complete workflow.
- The branding PNG/ICO files use the bottom full logo's GO lettering as the master cyan reference. Both hue and saturation are matched across visible cyan/teal accents in lettering, ball, camera, swooshes and app icons; per-pixel brightness and transparency are retained for gradients and shading, while dark navy shadows remain unchanged.
- Both Match Workflow migration columns use identical compact spacing and top alignment.
- Task cancellation, stage progress and per-clip elapsed timing.
- Native Full Match Generation page with source validation, Home/Away profile selection, output path, progress and cancellation.
- Dedicated Full Match Settings tab with Home/Away Full Match Intro selectors, quality mode, bitrate, graphics encoding options, audio selection, background music and thumbnail time.
- Reuse of the established `falcon_full_match_export.py` engine for Original Quality stream-copy output and YouTube Optimised H.264 rendering, including encoder checks/fallback, output verification and JPG thumbnail creation.
- Full Match source/graphics validation and export run as independent background tasks with progress, Stop/cancellation and Logs reporting.
- Full Match Settings changes invalidate a previous source preflight, requiring revalidation before export.
- Add one shared Match Name field to Highlight Generation and Full Match Generation. The name stays synchronised between pages and is stored in `workflow.match_name`.
- Build Combined Highlights destinations as `Highlights - {Match Name}.mp4` plus a matching JPG; build Full Match destinations as `Full Match - {Match Name}.mp4` plus a matching JPG.
- Place generated files in the match folder (the parent of `Raw Files` when the source is selected from that folder); sanitise Windows-invalid filename characters.
- Arrange Highlight Generation Source Recording/Destination cards above Planned Clips/Video Preview using matching 60/40 column proportions and paired card heights. Apply the same Source/Destination layout to Full Match.
- Source/profile validation runs automatically when Full Match generation starts; the separate Validate Source action remains removed.
- Keep Full Match Intro separate from Highlight Intro. Full Match uses Full Match Intro → shared Squad Intro → source recording → shared Outro. Config schema 4 restores Home/Away Full Match Intro paths and recovers V4.6.0 paths from the pre-schema-3 backup when available.
- Style Settings tabs light blue in Dark mode and white in Light mode; standardise larger headings to Title Case.
- Reduce the height of Source Recording and Destination cards in Highlight Generation and Full Match so they match the compact V4.6.0 proportions and avoid unnecessary Highlight page scrolling.
- Put Match Name beside a shorter text box and align Video, Thumbnail and Folder values after a shared colon column in both Destination cards.

## Mini Player

Select **Mini Player Pop Out** beside the fullscreen option before playing a planned clip. The floating window uses the existing media player and opens at the selected clip's start point while showing the full source-video timeline. It provides play/pause, seeking, source time, mute and volume controls. This allows the marker editor and planned-clips table to remain accessible while reviewing the recording.

## Combined Highlights workflow

Use **Generate Clips** to create individual clips only. Use **Create Combined Highlights** to complete the whole Combined Highlights stage:

1. Validate the selected MP4 and reload its marker/track data.
2. Recalculate the expected clip plan from the current marker and clip settings.
3. Compare that plan with the source recording's manifest-verified clips.
4. Generate missing clips and retain valid clips that already exist.
5. Verify that every planned clip is present, then export the Combined Highlights video and thumbnail using the active Home/Away profile.

The exporter uses only files that match the selected recording's plan and manifest; unrelated MP4 files in the output folder are not included. The operation runs in the background and can be stopped.

## Configuration

V4.6.2 uses configuration schema 4. Existing schema-1, schema-2 and schema-3 settings are migrated when loaded and saved; a timestamped backup is created before the migrated file is written. Home/Away Highlight Intro, Squad Intro and Outro paths live in `combined_highlights.profiles.home/away`. The separate Home/Away Full Match Intro paths live in `full_match.profiles.home/away`. Full Match renders Full Match Intro, shared Squad Intro, source recording and shared Outro in that order. When upgrading a schema-3 V4.6.1 configuration, the migrator restores Full Match Intro paths from the automatic pre-schema-3 backup where available; it also reverses the earlier accidental Highlight Intro overwrite when the backup proves the General field was blank. The shared Match Name remains in `workflow.match_name`.

The user-specific `football_suite_config.json` remains beside the launcher. Keep it when updating the application.

## Download performance context

The current reported Falcon video-download throughput is approximately **45–60 MB/s** following XbotGo's recent improvements. This is a user-observed result rather than a guaranteed target; actual throughput depends on the camera, network link and storage conditions.

## Launcher and diagnostics

The V4.7.1 Windows launcher starts the native Qt application. When `pythonw.exe` is available it starts the Qt GUI without opening a PowerShell console. Python output and Qt native messages are routed to the application log; expected FFmpeg child-process output is captured by the production services.

## Validation status

**Windows CI passed:** Python compilation succeeded and all **138 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12.10 and PySide6 6.12.1.

The suite covers schema-4 migration, recovery of per-venue and legacy flat Full Match Intro paths from schema-3 backups, Home/Away Full Match Intro separation from Highlight Intro, shared Squad Intro/Outro migration, output naming, cross-page Match Name synchronisation, compact card heights, aligned Destination grids, Settings themes and the existing V4.5.x/V4.6.x regressions.

[View the successful V4.6.2 Windows test run](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/50320946017)

Automated tests use synthetic fixtures. Real Falcon HEVC/NVENC acceptance is still required for Original Quality, YouTube Optimised, graphics, audio modes and final MP4/JPG outputs. Keep V3.0.3 as the stable production fallback until real match exports pass on the target PC.

V4.8 Match Workflow remains the next planned milestone.
