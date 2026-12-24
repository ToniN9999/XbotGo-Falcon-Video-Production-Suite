# XbotGO Football Match Production Suite

**V5.0.0 stable baseline; V5.1.7 in development.**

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

## V5.1.7 Mini Player Review and Display Controls

V5.1.7 increments the revision because V5.1.6 had already been handed over for testing. The planned-clips table now centres every cell, including Clip filenames. The Mini Player Pop Out includes **Accept** and **Reject** actions; either decision advances to the next unreviewed clip. Accepted clips are included in Combined Highlights and rejected clips are excluded. Every planned clip must be reviewed, and at least one must be accepted.

Mini Player display settings now list **Display 1**, **Display 2** and any other attached display by number. Each display offers **Maximised (taskbar visible)** and **Full screen (taskbar hidden)** modes, as well as the three windowed sizes. Next, Previous, Accept and Reject keep the pop-out on its selected display. All Mini Player action buttons use the same dimensions.

V5.1.7 Windows CI run [#736](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/51629491522) passed all 169 unit and Qt smoke tests. Real extended-display and Falcon/media-export acceptance testing remains outstanding.

## V5.1.6 Match Review and Production Flow

V5.1.6 refines the production hand-offs and introduces explicit per-clip review. After a successful camera download, the completion dialog now advances after its 10-second countdown and automatically loads the downloaded recording's Falcon markers and planned clips. The user arrives on Highlight Generation with the clip plan ready.

The planned-clips table includes a Review column with Pending, Previewed and Accepted states in V5.1.6. V5.1.7 adds Rejected as a fourth state. Every clip must be previewed and then accepted or rejected; only accepted clips are included in Combined Highlights. The first planned clip is labelled **Play Clip 1** so the initial preview action is obvious.

The Highlight Generation empty state uses exactly the same height as the populated planned-clips table. The table displays ten clips plus a two-line header, stays within its existing allocation beside Video Preview and now centres all data cells. The review summary wraps, with Output on its own line, so long paths do not force the page or Destination card off-screen. V5.1.7 Mini Player settings list each detected display by number, with separate Maximised (taskbar visible) and Full screen (taskbar hidden) choices, plus three window sizes. Full Match completion now offers **Back to Full Match**, keeping the user on the page where the export can be checked. Successful stage-completion dialogs and warning/error messages play the Windows system alert sound. Camera searches refresh the selected date range on every search; the obsolete Rescan all recordings option has been removed.

V5.1.5 camera discovery and latest-recording automation are retained. The Camera Download table shows nine recordings; the planned-clips table shows eleven rows; no-camera and no-recordings states remain explicit. Page-level scrolling remains disabled while data tables scroll internally.

V5.1.6 Windows CI run [#734](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/51619606550) passed all 166 unit and Qt smoke tests. Real Falcon download, sidecar marker loading, clip review, Combined Highlights and Full Match exports still require hands-on acceptance testing.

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
