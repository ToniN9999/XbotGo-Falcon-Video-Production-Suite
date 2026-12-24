# XbotGO Football Match Production Suite

**V5.0.0 stable baseline; V5.1.5 in development.**

A Windows desktop application for XbotGo Falcon football recordings: camera discovery and download, marker-based highlight preparation, individual clip generation, Combined Highlights export, Full Match production and thumbnail frame extraction.

This is an independent community project. It is not an official XbotGo product and is not affiliated with or endorsed by XbotGo.

## Start here

For a new Windows installation, follow the [Windows installation guide](Suite%20Files/docs/INSTALLATION_WINDOWS.md).

1. Download the repository ZIP from GitHub and extract it to a writable folder.
2. Install Python 3.10 or later and enable Add Python to PATH.
3. Open PowerShell in the extracted folder and run:

   ~~~powershell
   python -m pip install -r ".\Suite Files\requirements.txt"
   ~~~

4. Install the pinned FFmpeg runtime:

   ~~~powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
   ~~~

5. Double-click Football Match Production Suite.bat.

## Main features

- **Camera Download:** discover a Falcon on the local network, browse recordings stored on the camera, and download MP4s with their required sidecar data.
- **Highlight Generation:** load a Falcon recording, validate marker/track data, review planned clips, preview video and generate individual highlight clips.
- **Combined Highlights:** combine generated clips with configured graphics, transitions, audio/music and a thumbnail.
- **Full Match Generation:** create a Full Match output using the configured Home/Away Full Match Intro, Squad Intro, source recording and Outro sequence.
- **Thumbnail Frame Picker:** select a frame from an MP4 and save a full-resolution JPG beside the source.
- **Settings and Logs:** configure production preferences and inspect application/background-task diagnostics.

The production process starts on **Match Setup**. The full left-hand application sidebar provides direct access to Match Setup, Camera Download, Highlight Generation, Full Match Generation and Thumbnail Frame Picker, plus Settings, Logs and About. Match Setup contains a four-step visual guide, Home/Away selection, opponent and generated match details, the match folder and a **Start Production Process** button. There is no second stage-navigation rail.

## V5.1.5 Match-Day Usability

Match Setup is the single workflow landing page; the main application sidebar is the only navigation system. Its four-step guide now explains each stage in more detail: match setup and folder confirmation, Falcon discovery and sidecar download, marker validation and highlight creation, then Full Match rendering.

The Start Production Process action validates the team name, opponent and default match folder, creates the match folder and starts Falcon discovery. When **Automatically download the latest Falcon recording** is selected, the latest camera-timestamped recording is selected and a confirmation dialog displays its filename. The **Download Now** button has a 10-second countdown; the user can stop the automatic action and remain on Camera Download to choose manually. A search that finds no Falcon or no recordings now gives explicit status and a dialog instead of a subtle status-line change.

The Camera Download table now shows nine recordings at once. The Highlight Generation planned-clips table shows eleven clips, with a dedicated empty-state panel before a plan is loaded; the Video Preview panel expands to match the planned-clips area. Thumbnail Frame Picker's preview area is taller. These changes use the vertical space reclaimed by the simplified navigation while keeping internal table scrolling.

The existing two-button completion dialogs and optional 5/10-second stage progression remain unchanged. Failed, cancelled or incomplete operations do not trigger automatic progression.

V5.1.5 Windows CI run [#710](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/51561875840) passed all 161 unit and Qt smoke tests. Coverage includes camera search outcomes, latest-recording confirmation and download action, stopping the confirmation, the expanded planned-clips table and its empty state, and the taller thumbnail preview. Real Falcon download, marker loading, Combined Highlights and Full Match exports still require hands-on acceptance testing.

## Documentation

- [Installation on Windows](Suite%20Files/docs/INSTALLATION_WINDOWS.md)
- [User guide](Suite%20Files/docs/USER_GUIDE.md)
- [Configuration reference](Suite%20Files/docs/CONFIGURATION.md)
- [Troubleshooting](Suite%20Files/docs/TROUBLESHOOTING.md)
- [V5.1.0 Match Workflow design](Suite%20Files/docs/V5.1_MATCH_WORKFLOW.md)
- [Developer and architecture notes](Suite%20Files/README_DEVELOPER.md)
- [FFmpeg installation and licensing notes](Suite%20Files/tools/README.md)
- [Third-party notices](Suite%20Files/THIRD_PARTY_NOTICES.md)
- [MIT licence](Suite%20Files/LICENSE)

## Important data locations

- `football_suite_config.json` is created beside the launcher and stores local preferences and machine-specific paths.
- Logs are stored under `Suite Files\logs`.
- Downloaded recordings, Falcon sidecars, generated clips, exports and graphics are stored in the folders selected by the user.
- FFmpeg binaries are installed under `Suite Files\tools\ffmpeg\bin`.

Back up the local configuration and important media before upgrading. Do not commit personal configuration, recordings, sidecars, exports, logs or downloaded FFmpeg binaries to the public repository.

## Requirements

- Windows 10/11 (64-bit).
- Python 3.10 or later, available as `python` on PATH.
- PySide6, installed from `Suite Files/requirements.txt`.
- FFmpeg, FFprobe and FFplay. The supplied PowerShell installer downloads the pinned Windows build and verifies its SHA-256 checksum.
- A trusted local network shared by the PC and Falcon for camera discovery and download.
- NVIDIA hardware acceleration is optional; the Full Match exporter has a software fallback when the GPU path is unavailable.
