# User Guide

This guide describes the current native Qt application. Camera Download, Highlight Generation, Full Match Generation and Thumbnail Frame Picker remain available as standalone pages.

## Before using the suite

- Install the application and FFmpeg using [Installation on Windows](INSTALLATION_WINDOWS.md).
- Connect the XbotGo Falcon and PC to the same trusted local network before camera discovery.
- Keep the Falcon powered during long downloads.
- Ensure the destination drive has enough free space for source recordings, clips, temporary files and exports.
- Download the original Falcon MP4 together with its sidecar data. Marker-based highlight generation depends on the matching marker and tracking files.

## 1. Camera Download

1. Open Camera Download.
2. Choose the destination folder for the match recording files. The usual layout is a match folder containing a Raw Files subfolder.
3. Set Days to search. Use Preferred Falcon IP only if you know the camera's current address; leave it blank for automatic discovery.
4. Select Search recordings. The application discovers and validates the Falcon, then lists available recordings.
5. Review the recording table. It shows date, time, recording name, size, duration, match and download status where the camera provides those details.
6. Select one or more recordings and choose Download selected, or choose Download missing to download recordings not already present at the destination.
7. Use Resume selected when a previous transfer is resumable. Use Stop to cancel an active search or transfer.
8. Use Open folder to inspect the downloaded files.

Keep the MP4 and its Falcon sidecars together. Do not rename or remove the .mark, .track or .vdata files before highlight processing.

## 2. Highlight Generation

1. Open Highlight Generation.
2. Select the original Falcon MP4 from the match's Raw Files folder.
3. Load/validate the marker and tracking data using the page's available marker-loading action.
4. Inspect the Planned Clips list. Check the proposed start/end times and confirm that the events you want are present.
5. Use the video preview to inspect the source and planned clip.
6. If marker editing is required, use the marker editor. Edits are stored as a separate per-recording overlay; the original Falcon .mark file is not modified.
7. Select the Home or Away profile for the match.
8. Select Generate Clips to create individual clips. Review task progress and Logs if a clip fails.
9. Use the configured output folder to inspect generated clips.

Clip windows are controlled by Settings → Highlights, including seconds before/after each marker, merge gap, track tolerance and whether track validation is required. Settings changes are saved automatically.

## 3. Combined Highlights

Combined Highlights creates a single video from the individual highlight clips.

1. Confirm that the required individual clips have been generated and are valid.
2. Confirm the Home/Away profile.
3. Check Settings → General for the relevant Highlight Intro, Squad Intro and Outro assets.
4. Check Settings → Highlights for transition, transition duration, background music, music volume/fade, original clip audio, bitrate and thumbnail capture time.
5. Start the Combined Highlights export from the Highlight Generation page.
6. Monitor progress. Use Stop if you need to cancel.
7. When complete, inspect the MP4 and JPG thumbnail in the match output folder.

If the exporter reports missing or invalid clips, return to the clip list and generate or correct the missing clips before exporting.

## 4. Full Match Generation

1. Open Full Match Generation.
2. Select the original Falcon MP4.
3. Select Home or Away to choose the appropriate Full Match Intro profile.
4. Confirm the destination and match name shown by the page.
5. Check Settings → Full Match for export mode, bitrate, audio options and thumbnail capture time.
6. Start Full Match generation and monitor task progress.
7. Inspect the final MP4 and thumbnail after completion.

The required graphics and source order is **Full Match Intro → Squad Intro → source recording → Outro**. The Full Match Intro is separate from the Highlight Intro.

## 5. Thumbnail Frame Picker

1. Open Thumbnail Frame Picker.
2. Browse to an MP4 recording. Selecting a file loads it automatically.
3. Enter a frame time or use the timeline slider to choose the desired point.
4. Inspect the preview.
5. Generate the JPG. The output is saved beside the source MP4; confirm replacement if a JPG with the same name already exists.

The last-used frame time is saved as a global preference. The initial default is 1.1 seconds. If a recording is shorter than the saved time, the active selection is clamped to its duration without overwriting the saved preference.

## 6. Settings

Settings are split into General, Highlights and Full Match.

### General

Configure Home and Away assets:
- Highlight Intro.
- Squad Intro.
- Outro.

The Full Match Intro is configured separately under Full Match. Squad Intro and Outro are shared where required by the production profiles.

### Highlights

Configure:
- Seconds before and after a marker.
- Merge gap.
- Track matching tolerance and whether track validation is required.
- Whether start markers are included.
- Individual clip output folder and overwrite behaviour.
- Combined Export transition and duration.
- Background music, music volume and fade-out.
- Original clip audio.
- Thumbnail capture time and target H.264 bitrate.
- Optional GPU encoding where supported.

### Full Match

Configure:
- Home/Away Full Match Intro paths.
- Full Match export mode.
- Target H.264 bitrate and graphics encoding settings.
- Audio mode and optional background music.
- Thumbnail capture time.

Settings are saved automatically. The exact stored configuration keys are documented in [CONFIGURATION.md](CONFIGURATION.md).

## 7. V5.1.1 Match Workflow (in development)

V5.1.1 is introducing a guided workflow that coordinates the existing standalone pages and production services. Until the feature is implemented and released, use the standalone pages described above.

The agreed workflow design has a stage list on the left and a detailed stage panel on the right. Its planned stages are:

1. Match setup: identify the match and select Home/Away.
2. Camera recording: connect to the Falcon and either automatically select the latest recording stored on the camera or let the user choose from all available camera recordings.
3. Download and validation: download the MP4 and required Falcon sidecar data, then validate the source and marker/track information.
4. Highlight preparation: generate directly from markers or review the proposed highlights before generation.
5. Combined Highlights: offer the user the choice to create the combined export.
6. Full Match: either start automatically after the Highlights stage or leave it as a manual action, according to its independent setting.

Two highlight-review layouts are planned:
- **Individual review:** preview one proposed highlight at a time, then accept, delete or adjust it.
- **List review:** see the proposed highlights together, with per-clip preview and accept/delete/adjust controls.

The review layout is an independent setting. Camera selection, highlight creation mode, Combined Highlights behaviour and Full Match behaviour are also independent settings. Combined Highlights remains a deliberate user-controlled action in the agreed default design. Exact stage transitions, validation messages and control placement will be confirmed through hands-on testing.

## 8. Logs and task controls

Use Logs to inspect application messages, background-task progress and errors. Active operations expose their own progress and Stop controls. Cancellation stops the active task; completed downloads/clips and previously completed outputs are retained where the production operation supports safe retention.

When reporting a problem, include the application version, exact page/action, error text and relevant log excerpt. Remove private file paths, usernames, match names and network details before sharing logs publicly.

## 9. Output and configuration locations

- Local preferences: football_suite_config.json beside the launcher.
- Persistent log: Suite Files/logs/football_suite.log.
- Camera downloads: the destination selected in Camera Download.
- Highlight clips and exports: the configured output location under the match folder.
- Thumbnail Frame Picker JPG: beside the selected source MP4.

Back up the configuration and important media before upgrading. Never publish your personal config file or private recordings.
