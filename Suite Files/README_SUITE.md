# XbotGO Football Match Production Suite — V5.0.0 stable / V5.1.7 development

V5.0.0 remains the stable native Qt release baseline. V5.1.4 established the simplified Match Setup workflow, V5.1.5 refined camera discovery and match-day layout, and V5.1.6 added automatic marker loading and the initial per-clip review flow. V5.1.7 adds built-in Mini Player Accept/Reject controls, accepted-only Combined Highlights, numbered display selection, Maximised/taskbar-visible modes and consistent Mini Player button sizing. V5.1.7 remains in development and is not part of the stable main branch.

## Application features

- Match Setup: enter Home/Away match details, review the generated name and match folder, follow the four-step visual guide and start the production process.
- Camera Download: discover the Falcon, select a camera recording and download the MP4 with its required sidecar files.
- Highlight Generation: load and validate marker/track data, inspect planned clips, preview the source, generate individual clips and create Combined Highlights.
- Full Match Generation: export the source using the Full Match Intro, Squad Intro, source recording and Outro sequence.
- Thumbnail Frame Picker: select a frame from an MP4 and save a full-resolution JPG beside the source.
- Settings: General club details and graphics, Match Workflow preferences (including automatic stage progression), Highlights and Full Match export settings.
- Logs: inspect application and background-task messages.

The five production pages are directly accessible from the main sidebar. Completion dialogs provide previous-stage and next-stage actions; optional automatic advancement uses a configurable 5- or 10-second countdown. Camera Download shows nine recordings and refreshes the selected date range on every search. Highlight Generation shows ten planned clips plus a two-line header, with every data cell centred and the Clip filename column using the remaining table width. The review summary wraps and puts Output on a new line to avoid page overflow. The Review column shows Pending, Previewed, Accepted and Rejected. The Mini Player provides Accept/Reject controls that advance to the next unreviewed clip; rejected clips are omitted from Combined Highlights. Its display settings list each detected display by number and provide Maximised (taskbar visible) and Full screen (taskbar hidden) modes.

## Installation

New users should start with the repository root README and follow [Installation on Windows](docs/INSTALLATION_WINDOWS.md). It covers Python 3.10+, PySide6, FFmpeg installation, camera networking, first launch and a short test workflow.

## User documentation

- [Installation on Windows](docs/INSTALLATION_WINDOWS.md)
- [User Guide](docs/USER_GUIDE.md)
- [Configuration Reference](docs/CONFIGURATION.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [FFmpeg runtime notes](tools/README.md)
- [Developer notes](README_DEVELOPER.md)

## Runtime and data

- Python application dependency: PySide6, installed from requirements.txt.
- Media runtime: FFmpeg, FFprobe and FFplay, installed using Install-FFmpeg.ps1.
- Local preferences: football_suite_config.json beside the launcher.
- Logs: logs/football_suite.log under Suite Files.
- User recordings, sidecars, graphics, music, clips and exports remain outside the source repository.

Do not commit user configuration, personal media, exports, logs or downloaded FFmpeg binaries.

## Testing

The Windows CI workflow compiles the application and runs unit and offscreen Qt smoke tests using Python 3.12. V5.1.4 baseline CI run #701 passed all 158 tests. V5.1.5 Windows CI run #710 passed all 161 unit and Qt smoke tests. V5.1.6 Windows CI run #720 passed all 164 unit and Qt smoke tests on Windows Server 2025. Real Falcon discovery/download and media-export acceptance remains outstanding. Synthetic-media automated tests do not replace testing with actual Falcon footage and media exports on the target PC.
