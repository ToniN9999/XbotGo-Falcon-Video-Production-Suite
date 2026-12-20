# XbotGO Football Match Production Suite — V5.0.0

V5.0.0 is the stable native Qt release baseline, promoted from the accepted V4.7.1 application. It retains the existing production services and independent production pages. Match Workflow redesign is planned for V5.1.0 and is not included in this release.

## Application features

- Camera Download: discover the XbotGo Falcon on the local network, list camera recordings, select recordings and download MP4 files with the associated Falcon sidecars.
- Highlight Generation: select an original Falcon recording, load and validate marker/track data, inspect planned clips, preview the source and generate individual highlight clips.
- Combined Highlights: export the prepared clips using the selected Home/Away profile, graphics, transitions, audio/music and thumbnail settings.
- Full Match Generation: export the selected source using the Full Match Intro, Squad Intro, source recording and Outro sequence.
- Thumbnail Frame Picker: select a frame from an MP4 and save a full-resolution JPG beside the source.
- Settings: General graphics profiles, individual Highlights clip settings, Combined Export settings and Full Match settings.
- Logs: inspect application and background-task messages.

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

The Windows CI workflow compiles the application and runs unit and offscreen Qt smoke tests using Python 3.12. The V4.7.1 baseline passed 144 tests on Windows Server 2025 with PySide6 6.12.1. The V5.0.0 release must have its own successful CI run before release sign-off. Synthetic-media automated tests do not replace testing with actual Falcon footage on the target PC.
