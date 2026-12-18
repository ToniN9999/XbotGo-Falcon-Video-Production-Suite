# XbotGO Football Match Production Suite — V4.5.8

This folder contains the native Qt V4 application, its production services, tests, tools and documentation. **V3.0.3 on `main` remains the stable production baseline** while native V4 continues through staged testing on `v4-development`.

## V4.5.8 scope

V4.5.8 is a maintenance revision of Highlight Generation, Combined Highlights and the Match Workflow dashboard. It does not start the V4.6 Full Match implementation.

- Native Camera Download and Highlight Generation.
- Marker and track validation, marker editing and a planned-clips table that populates after marker loading.
- Individual clip generation as a separate action.
- Combined Highlights can validate the planned set, create missing clips and export in a single background operation.
- Embedded video preview, optional fullscreen playback and an optional non-modal Mini Player Pop Out.
- General and Highlights Settings tabs with separate Home/Away highlight graphics and Full Match Intro configuration.
- Mini Player uses the application theme and stops selected-clip playback at its planned end, while retaining the full-recording timeline for manual source review.
- Combined Export ETA uses a smoothed recent rendering rate; on the final stage, the current-stage and complete-workflow remaining times agree.
- Create Combined Highlights first prepares and displays the planned clip table, then generates missing clips and exports.
- The Video Preview fullscreen and Mini Player options are saved in the configuration and restored on startup.
- Top-bar remaining time reports the current clip/export stage; bottom-bar remaining time reports the complete workflow.
- The branding PNG/ICO files use the bottom full logo's GO lettering as the master cyan reference. Both hue and saturation are matched across visible cyan/teal accents in lettering, ball, camera, swooshes and app icons; per-pixel brightness and transparency are retained for gradients and shading, while dark navy shadows remain unchanged.
- Both Match Workflow migration columns use identical compact spacing and top alignment.
- Task cancellation, stage progress and per-clip elapsed timing.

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

V4.5.8 uses configuration schema 2. Existing schema-1 settings are migrated when loaded and saved; a timestamped backup is created before the migrated file is written. Combined Highlight Intro, Squad Intro and Outro paths live in `combined_highlights.profiles.home/away`. Full Match Intro paths live in `full_match.profiles.home/away`. Obsolete shared/duplicated graphic keys are retired during migration.

The user-specific `football_suite_config.json` remains beside the launcher. Keep it when updating the application.

## Download performance context

The current reported Falcon video-download throughput is approximately **45–60 MB/s** following XbotGo's recent improvements. This is a user-observed result rather than a guaranteed target; actual throughput depends on the camera, network link and storage conditions.

## Launcher and diagnostics

The Windows launcher remains unchanged in this revision. When `pythonw.exe` is available it starts the Qt GUI without opening a PowerShell console. Python output and Qt native messages are routed to the application log; expected FFmpeg child-process output is captured by the production services.

## Validation status

**V4.5.8 Windows CI passed:** Python compilation succeeded and all **117 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1. Tests cover master hue/saturation extraction and matching, preserved brightness/value and alpha, unchanged dark shadows and non-cyan pixels, plus the existing V4.5.x regression suite.

The branding preparation workflow regenerated all eight PNG/ICO assets using the bottom full logo's GO lettering as the master palette. Before using it for match production, still check the visual result on the target display, Falcon HEVC playback, Mini Player seeking/audio and clip boundaries with the actual recording, individual clip generation, a real Combined Highlights export and the normal Windows launcher.

V4.6 remains reserved for the start of native Full Match tab development.
