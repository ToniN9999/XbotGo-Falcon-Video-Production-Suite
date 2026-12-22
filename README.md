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

The guided Match Workflow uses a left-hand stage rail beside the active production page. It has four stages: Match Setup, Camera Download, Highlight Generation and Full Match. Download validation remains part of Camera Download, and Combined Highlights remains part of Highlight Generation. The workflow reuses the existing production pages, services and export engines rather than duplicating them.

## V5.1.4 Match Workflow

The agreed design baseline is a guided, staged workflow with a vertical stage list on the left and the selected production page on the right. The four stages are Match Setup, Camera Download, Highlight Generation and Full Match. Independent settings control:

- Camera recording selection: automatically select the latest recording stored on the Falcon, or let the user choose from all camera recordings.
- Highlight creation: generate directly from markers, or review proposed highlights before generation.
- Highlight review layout: review clips individually, or review them in a list with per-clip preview and actions.
- Combined Highlights: ask before creating, or create automatically.
- Full Match: create automatically after the Highlights stage, or leave it as a separate manual action.

The five preferences now control camera selection, direct-vs-review clip creation, individual-vs-list review, automatic-vs-ask Combined Highlights, and automatic-vs-manual Full Match. The workflow remains under development until Windows CI and hands-on end-to-end testing pass.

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
