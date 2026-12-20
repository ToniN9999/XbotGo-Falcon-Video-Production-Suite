# XbotGO Football Match Production Suite

**V5.0.0 — native Qt release baseline.** This release promotes the accepted V4.7.1 application to the stable main line, updates the release identity and brings the user-facing documentation into line with the native Qt application.

A Windows desktop application for XbotGo Falcon football recordings: camera discovery and download, marker-based highlight preparation, individual clip generation, Combined Highlights export, Full Match production and thumbnail frame extraction.

This is an independent community project. It is not an official XbotGo product and is not affiliated with or endorsed by XbotGo.

## Start here

New installation: follow the complete [Windows installation guide](Suite%20Files/docs/INSTALLATION_WINDOWS.md).

1. Download the repository ZIP from GitHub and extract it to a writable folder, for example C:\Apps\XbotGO Football Match Production Suite.
2. Install Python 3.10 or later and enable Add Python to PATH.
3. Open PowerShell in the extracted folder and install the application dependency:

   ~~~powershell
   python -m pip install -r ".\Suite Files\requirements.txt"
   ~~~

4. Install the pinned FFmpeg runtime:

   ~~~powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
   ~~~

5. Double-click Football Match Production Suite.bat.

Do not skip the full installation guide on a new PC. It includes verification steps and troubleshooting.

## Main features

- Camera Download: discover a Falcon on the local network, list recordings stored on the camera, select recordings and download MP4s with their required sidecar data.
- Highlight Generation: load a Falcon recording, validate marker/track data, review planned clips, preview video and generate individual highlight clips.
- Combined Highlights: combine generated clips with configured graphics, transitions, audio/music and a thumbnail.
- Full Match Generation: create a Full Match output using the configured Home/Away Full Match Intro, Squad Intro, source recording and Outro sequence.
- Thumbnail Frame Picker: select a frame from an MP4 and save a full-resolution JPG beside the source.
- Settings: configure camera discovery, Home/Away graphics, clip timing, Combined Highlights and Full Match output options.
- Logs: inspect application and background-task diagnostics.

The standalone production pages remain independently usable. Match Workflow is the planned next development milestone and is not part of V5.0.0.

## Documentation

- [Installation on Windows](Suite%20Files/docs/INSTALLATION_WINDOWS.md)
- [Step-by-step user guide](Suite%20Files/docs/USER_GUIDE.md)
- [Configuration reference](Suite%20Files/docs/CONFIGURATION.md)
- [Troubleshooting](Suite%20Files/docs/TROUBLESHOOTING.md)
- [FFmpeg installation and licensing notes](Suite%20Files/tools/README.md)
- [Developer and architecture notes](Suite%20Files/README_DEVELOPER.md)
- [Third-party notices](Suite%20Files/THIRD_PARTY_NOTICES.md)
- [MIT licence](Suite%20Files/LICENSE)
- [V5.0.0 release notes](Suite%20Files/README_V5.0.0.md)

## Important data locations

- football_suite_config.json is created beside the launcher and stores local preferences and machine-specific paths.
- Logs are stored under Suite Files\logs.
- Downloaded recordings, Falcon sidecars, generated clips, exports and graphics are stored in the folders selected by the user.
- FFmpeg binaries are installed under Suite Files\tools\ffmpeg\bin.

Back up the local configuration and any important media before upgrading. Do not commit personal configuration, recordings, sidecars, exports, logs or downloaded FFmpeg binaries to the public repository.

## Requirements

- Windows 10/11 (64-bit).
- Python 3.10 or later, available as python on PATH.
- PySide6, installed from Suite Files/requirements.txt.
- FFmpeg, FFprobe and FFplay. The supplied PowerShell installer downloads the pinned Windows build and verifies its SHA-256 checksum.
- A trusted local network shared by the PC and Falcon for camera discovery and download.
- NVIDIA hardware acceleration is optional; the Full Match exporter has a software fallback when the GPU path is unavailable.

See the installation guide for exact steps and verification commands.
