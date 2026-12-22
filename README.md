# XbotGO Football Match Production Suite

**V5.0.0 stable baseline; V5.1.4 in development.**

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

## V5.1.4 Match Workflow

Match Setup is the single workflow landing page; the main application sidebar is the only navigation system. Its four-step guide explains Match Setup → Camera Download → Highlight Generation → Full Match. The Start Production Process action validates the team name, opponent and default match folder, creates the match folder and starts Falcon discovery.

Successful stage completion is confirmed with a two-action dialog. Camera Download offers **Back to Match Setup** or **Continue to Highlight Generation**. Combined Highlights offers **Back to Camera Download** or **Continue to Full Match**. Full Match offers **Back to Highlight Generation** or **Finish and Return to Match Setup**.

Settings → Match Workflow retains the five production preferences and adds stage progression: wait for the user, or automatically advance after 5 or 10 seconds (10 seconds by default). The countdown appears on the Continue button and choosing the previous stage cancels it. Failed, cancelled or incomplete operations never trigger automatic progression. The existing automatic Full Match preference continues to start Full Match after the configured hand-off.

Page descriptions now sit beside their headings. Page-level scrollbars are disabled; data-heavy controls retain their own internal scrolling. Windows CI run #699 passed all 158 unit and Qt smoke tests. Hands-on Falcon download, marker loading and real Combined Highlights/Full Match export testing is still required before release sign-off.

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
