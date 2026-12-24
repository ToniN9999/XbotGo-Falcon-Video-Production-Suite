# User Guide

This guide describes the V5.1.7 development application. Match Setup is the landing page, while Camera Download, Highlight Generation, Full Match Generation and Thumbnail Frame Picker remain directly accessible as standalone pages from the main sidebar.

## Before using the suite

- Install the application and FFmpeg using [Installation on Windows](INSTALLATION_WINDOWS.md).
- Connect the XbotGo Falcon and PC to the same trusted local network before camera discovery.
- Keep the Falcon powered during long downloads.
- Ensure the destination drive has enough free space for source recordings, clips, temporary files and exports.
- Download the original Falcon MP4 together with its sidecar data. Marker-based highlight generation depends on the matching marker and tracking files.

## 1. Match Setup

Match Setup is the starting point for a new production process.

1. Open **Settings → General** and enter Your Team Name and Default Match Folder.
2. Return to Match Setup and choose **Home** or **Away**.
3. Enter the opponent name. The match name is generated automatically: Home uses **Your Team vs Opponent**; Away reverses the order.
4. Confirm the generated Match Folder. The application creates it under the Default Match Folder when the production process starts.
5. Follow the four-step visual guide at the top of the page.
6. Select **Start Production Process**. The application validates the setup, creates the match folder, opens Camera Download and starts Falcon discovery.

The main application sidebar is the only navigation system. Use it to open each production page directly. There is no separate Match Stages rail.

## 2. Camera Download

1. Open Camera Download.
2. Choose the destination folder for the match recording files. The usual layout is a match folder containing a Raw Files subfolder.
3. Set Days to search. Each search refreshes Falcon recording metadata across the requested date range. Use Preferred Falcon IP only if you know the camera's current address; leave it blank for automatic discovery.
4. Select Search recordings. The application discovers and validates the Falcon, then lists available recordings. If no verified Falcon is found, the page displays a bold warning and a message with power/network checks. If the Falcon is found but no recordings are returned, the message explains how to increase Days to search. After a verified download, the completion dialog counts down for 10 seconds and then opens Highlight Generation and automatically loads the recording's marker/track files and planned clip list.
5. Review the recording table. It shows date, time, recording name, size, duration, match and download status where the camera provides those details.
6. Select one or more recordings and choose Download selected, or choose Download missing to download recordings not already present at the destination.
7. Use Resume selected when a previous transfer is resumable. Use Stop to cancel an active search or transfer.
8. Use Open folder to inspect the downloaded files.

Keep the MP4 and its Falcon sidecars together. Do not rename or remove the .mark, .track or .vdata files before highlight processing.

## 3. Highlight Generation

1. Open Highlight Generation.
2. Select the original Falcon MP4 from the match's Raw Files folder.
3. Load/validate the marker and tracking data using the page's available marker-loading action.
4. Inspect the Planned Clips list. Check the proposed start/end times and confirm that the events you want are present.
5. Use the video preview or Mini Player to inspect each clip. The Mini Player has **Accept** and **Reject** buttons; either decision loads the next clip awaiting review. The Review column records the decision.
6. Accept clips you want included in Combined Highlights and reject clips you do not want. Every planned clip must be previewed and given a decision before the combined export is enabled.
7. If marker editing is required, use the marker editor. Edits are stored as a separate per-recording overlay; the original Falcon .mark file is not modified.
8. Select the Home or Away profile for the match.
9. Select Generate Clips to create individual clips. Review task progress and Logs if a clip fails.
10. Use the configured output folder to inspect generated clips.

Clip windows are controlled by Settings → Highlights, including seconds before/after each marker, merge gap, track tolerance and whether track validation is required. Settings changes are saved automatically.

## 4. Combined Highlights

Combined Highlights creates a single video from the individual highlight clips.

1. Confirm that the required individual clips have been generated and are valid.
2. Confirm that every planned clip has been reviewed. Only accepted clips are used; rejected clips are left out of the combined video.
3. Confirm the Home/Away profile.
4. Check Settings → General for the relevant Highlight Intro, Squad Intro and Outro assets.
5. Check Settings → Highlights for transition, transition duration, background music, music volume/fade, original clip audio, bitrate and thumbnail capture time.
6. Start the Combined Highlights export from the Highlight Generation page.
7. Monitor progress. Use Stop if you need to cancel.
8. When complete, inspect the MP4 and JPG thumbnail in the match output folder.

If the exporter reports missing or invalid clips, return to the clip list and generate or correct the missing clips before exporting.

## 5. Full Match Generation

1. Open Full Match Generation.
2. Select the original Falcon MP4.
3. Select Home or Away to choose the appropriate Full Match Intro profile.
4. Confirm the destination and match name shown by the page.
5. Check Settings → Full Match for export mode, bitrate, audio options and thumbnail capture time.
6. Start Full Match generation and monitor task progress.
7. Inspect the final MP4 and thumbnail after completion.

The required graphics and source order is **Full Match Intro → Squad Intro → source recording → Outro**. The Full Match Intro is separate from the Highlight Intro.

## 6. Thumbnail Frame Picker

1. Open Thumbnail Frame Picker.
2. Browse to an MP4 recording. Selecting a file loads it automatically.
3. Enter a frame time or use the timeline slider to choose the desired point.
4. Inspect the preview.
5. Generate the JPG. The output is saved beside the source MP4; confirm replacement if a JPG with the same name already exists.

The last-used frame time is saved as a global preference. The initial default is 1.1 seconds. If a recording is shorter than the saved time, the active selection is clamped to its duration without overwriting the saved preference.

## 7. Settings

Settings are split into General, Match Workflow, Highlights and Full Match.

### General

Configure Home and Away assets:
- Highlight Intro.
- Squad Intro.
- Outro.

The Full Match Intro is configured separately under Full Match. Squad Intro and Outro are shared where required by the production profiles.

### Match Workflow

Configure the independent production preferences:
- Camera recording: choose from all camera recordings, or automatically download the latest recording reported by the Falcon. In latest mode, when Match Setup starts the production process, the latest camera-timestamped recording is selected and shown in a confirmation dialog. The Download Now button counts down from 10 seconds; pressing Stop and Choose Manually cancels the automatic download and leaves the Camera Download page open.
- Combined Highlights will not start until every planned clip has been previewed and accepted or rejected. Only accepted clips are included; rejected clips are excluded. At least one clip must be accepted. After the last decision, the completion prompt offers to create Combined Highlights; automatic-combine mode uses the configured stage progression countdown.
- Highlight creation: generate directly from markers, or review proposed highlights before generation.
- Highlight review layout: individual or list.
- Combined Highlights: ask before creating, or create automatically.
- Full Match: create automatically after Combined Highlights, or leave it as a separate manual action.
- Stage progression: wait for manual input, or automatically advance after a successful stage completion.
- Automatic advance delay: 5 or 10 seconds. The default is 10 seconds.

The stage progression timer appears on the Continue button. Selecting the previous stage cancels the timer. Failed or cancelled operations never advance automatically.

### Highlights

Configure:
- Mini Player Window mode: windowed 720×420, 960×540 or 1280×720; **Display 1**, **Display 2** and any other detected display each offer Maximised (taskbar visible) and Full screen (taskbar hidden). Options are generated from the attached displays.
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

## 8. Stage progression and completion dialogs

A successful stage ends with a two-button completion dialog:

| Completed stage | Previous action | Next action |
|---|---|---|
| Camera Download | Back to Match Setup | Continue to Highlight Generation |
| Combined Highlights | Back to Camera Download | Continue to Full Match |
| Full Match | Back to Highlight Generation | Finish and Return to Match Setup |

The Combined Highlights action remains on the Highlight Generation page; it is not a separate workflow stage. The completion dialog appears only after the combined video has been generated and verified.

In Settings → Match Workflow, **Stage progression** can be set to wait for manual input or automatically advance. When automatic progression is enabled, the Continue button displays a 5- or 10-second countdown (10 seconds is the default) and opens the next stage when it reaches zero. Choosing the previous stage cancels the countdown.

The existing Full Match preference remains independent. When set to automatic, the Full Match action starts after the Combined Highlights hand-off. Failed, cancelled or incompletely validated operations never advance automatically.

Automatic stage progression applies to successful completion dialogs only. It does not skip camera selection, marker validation, clip review or required user choices.

## 9. Logs and task controls

Use Logs to inspect application messages, background-task progress and errors. Active operations expose their own progress and Stop controls. Cancellation stops the active task; completed downloads/clips and previously completed outputs are retained where the production operation supports safe retention.

When reporting a problem, include the application version, exact page/action, error text and relevant log excerpt. Remove private file paths, usernames, match names and network details before sharing logs publicly.

## 10. Output and configuration locations

- Local preferences: football_suite_config.json beside the launcher.
- Persistent log: Suite Files/logs/football_suite.log.
- Camera downloads: the destination selected in Camera Download.
- Highlight clips and exports: the configured output location under the match folder.
- Thumbnail Frame Picker JPG: beside the selected source MP4.

Back up the configuration and important media before upgrading. Never publish your personal config file or private recordings.
