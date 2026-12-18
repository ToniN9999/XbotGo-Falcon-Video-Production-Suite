# XbotGO Football Match Production Suite — V4.6.1

This folder contains the native Qt V4 application, its production services, tests, tools and documentation. **V3.0.3 on `main` remains the stable production baseline** while native V4 continues through staged testing on `v4-development`.

## V4.6.1 scope

V4.6.1 refines the native Full Match and Highlight Generation interfaces before local acceptance testing. It shares one Match Name and one set of General Home/Away graphics across both production outputs.

- Native Camera Download and Highlight Generation.
- Marker and track validation, marker editing and a planned-clips table that populates after marker loading.
- Individual clip generation as a separate action.
- Combined Highlights can validate the planned set, create missing clips and export in a single background operation.
- Embedded video preview, optional fullscreen playback and an optional non-modal Mini Player Pop Out.
- General, Highlights and Full Match Settings tabs. General is the single Home/Away graphics source used by both Combined Highlights and Full Match; the Full Match tab contains export/audio settings only.
- Mini Player uses the application theme and stops selected-clip playback at its planned end, while retaining the full-recording timeline for manual source review.
- Combined Export ETA uses a smoothed recent rendering rate; on the final stage, the current-stage and complete-workflow remaining times agree.
- Create Combined Highlights first prepares and displays the planned clip table, then generates missing clips and exports.
- The Video Preview fullscreen and Mini Player options are saved in the configuration and restored on startup.
- Top-bar remaining time reports the current clip/export stage; bottom-bar remaining time reports the complete workflow.
- The branding PNG/ICO files use the bottom full logo's GO lettering as the master cyan reference. Both hue and saturation are matched across visible cyan/teal accents in lettering, ball, camera, swooshes and app icons; per-pixel brightness and transparency are retained for gradients and shading, while dark navy shadows remain unchanged.
- Both Match Workflow migration columns use identical compact spacing and top alignment.
- Task cancellation, stage progress and per-clip elapsed timing.
- Native Full Match Generation page with source validation, Home/Away profile selection, output path, progress and cancellation.
- Dedicated Full Match Settings tab with quality mode, bitrate, graphics encoding options, audio selection, background music and thumbnail time. It no longer duplicates graphics paths.
- Reuse of the established `falcon_full_match_export.py` engine for Original Quality stream-copy output and YouTube Optimised H.264 rendering, including encoder checks/fallback, output verification and JPG thumbnail creation.
- Full Match source/graphics validation and export run as independent background tasks with progress, Stop/cancellation and Logs reporting.
- Full Match Settings changes invalidate a previous source preflight, requiring revalidation before export.
- Add one shared Match Name field to Highlight Generation and Full Match Generation. The name stays synchronised between pages and is stored in `workflow.match_name`.
- Build Combined Highlights destinations as `Highlights - {Match Name}.mp4` plus a matching JPG; build Full Match destinations as `Full Match - {Match Name}.mp4` plus a matching JPG.
- Place generated files in the match folder (the parent of `Raw Files` when the source is selected from that folder); sanitise Windows-invalid filename characters.
- Arrange Highlight Generation Source Recording/Destination cards above Planned Clips/Video Preview using matching 60/40 column proportions and paired card heights. Apply the same Source/Destination layout to Full Match.
- Rename the Full Match action to **Validate Source** and explain that it probes the source and checks selected assets/settings without generating video.
- Remove duplicate Full Match graphics controls and migrate existing V4.6 graphics into General profiles when those fields are blank. Config schema 3 removes the obsolete duplicate Full Match profiles and saved output path.
- Style Settings tabs light blue in Dark mode and white in Light mode; standardise larger headings to Title Case.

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

V4.6.1 uses configuration schema 3. Existing schema-1 and schema-2 settings are migrated when loaded and saved; a timestamped backup is created before the migrated file is written. Home/Away Highlight Intro, Squad Intro and Outro paths live only in `combined_highlights.profiles.home/away` and are shared by Combined Highlights and Full Match. Existing V4.6 Full Match graphics are copied into General only where the corresponding General path is blank. The duplicate `full_match.profiles` and obsolete `full_match.output_video` values are removed during migration. The shared Match Name is stored in `workflow.match_name`.

The user-specific `football_suite_config.json` remains beside the launcher. Keep it when updating the application.

## Download performance context

The current reported Falcon video-download throughput is approximately **45–60 MB/s** following XbotGo's recent improvements. This is a user-observed result rather than a guaranteed target; actual throughput depends on the camera, network link and storage conditions.

## Launcher and diagnostics

The Windows launcher remains unchanged in this revision. When `pythonw.exe` is available it starts the Qt GUI without opening a PowerShell console. Python output and Qt native messages are routed to the application log; expected FFmpeg child-process output is captured by the production services.

## Validation status

**V4.6.1 Windows CI passed:** Python compilation succeeded and all **136 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1. Tests cover output naming and sanitisation, cross-page Match Name synchronisation, Home/Away graphics reuse, schema 3 migration, paired destination layouts, Settings tab themes and heading case, plus the Full Match and V4.5.x regression tests.

[View the successful Windows test run](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/50313785609)

Automated tests use synthetic media fixtures. Real Falcon HEVC/NVENC acceptance is still required for Original Quality, YouTube Optimised, graphics, audio modes and final MP4/JPG outputs. Keep V3.0.3 as the stable production fallback until those real match exports pass on the target PC.

V4.7 Thumbnail Frame Picker and V4.8 Match Workflow remain future milestones.
