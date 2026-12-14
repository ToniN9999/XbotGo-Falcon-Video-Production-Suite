# XbotGO Football Match Production Suite

**V3.0.3 release** — the current stable production baseline on `main`. The `v3` branch is retained for ongoing numbered V3 revisions.

Camera discovery validates the root-level Falcon SD-card metadata resource (`/.data/match/.lock`) rather than accepting any nginx HTTP 200 responder. Generic HTML fallback pages are rejected, and discovery continues through candidate hosts so a router cannot mask the Falcon. Keep the PC and Falcon on the same local network; disconnect a work VPN during discovery if it changes local routing.

A Windows-first community-built application for XbotGo football camera workflows: downloading recordings, generating marker-based highlights, exporting combined highlights and producing full-match videos. Falcon is the current validated camera; Cameleon compatibility is unverified.

## Start here

1. Install **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/windows/). During setup, enable **Add Python to PATH** and ensure Tcl/Tk is included.
2. Install the required FFmpeg tools. Open PowerShell in this main folder and run:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
   ```

   The installer downloads the pinned FFmpeg build, verifies its SHA-256 checksum and installs it under `Suite Files\tools\ffmpeg\bin`.
3. Double-click **`Football Match Production Suite.bat`**.

On first launch, the suite creates `football_suite_config.json` beside the launcher. Keep this file when upgrading; it stores local preferences and computer-specific paths and is not included in the public source package. Existing configuration files can remain in the same main folder; the application merges current defaults without replacing your saved preferences.

## Main tabs

1. **About** — application information and operating guidance.
2. **Match Workflow** — main production workspace for the end-to-end match process, with independent stage actions.
3. **Camera Download** — manual Falcon discovery and download.
4. **Highlight Generation** — manual marker editing, clip preview, individual clip generation and Combined Highlights export.
5. **Full Match Generation** — independent Full Match source selection and export.
6. **Thumbnail Frame Picker** — select a frame from an MP4 and save a JPG.
7. **Settings** — configure Camera Download, Highlight Generation, Combined Highlights and Full Match Generation.
8. **Logs** — inspect, select, clear or open application diagnostics.

## Folder layout

The main folder is intentionally simple: the launcher, this instruction file, your local settings JSON (created on first launch), and one **`Suite Files`** folder. The application modules, manuals, version history, tests, third-party notices and install tools are grouped inside `Suite Files`. The public source package excludes your local settings JSON, actual logs, recordings and FFmpeg binaries.

V3.0.0 includes the integrated camera downloader, download-completion feedback, non-destructive timestamp-only marker editing, Stop controls, optional NVENC encoding for Combined Highlights, and the Match Workflow workspace. The **Match Workflow** settings page is first in **7 Settings**, ahead of Camera Download. The explicit **Save Workflow settings** button ensures follow-on choices are only committed when Save is pressed. The V3.0.2 maintenance branch also makes active recording and output-name selections session-only, while preserving saved preferences.

## Documentation

- [Detailed user guide](Suite%20Files/docs/USER_GUIDE.md)
- [Installation on Windows](Suite%20Files/docs/INSTALLATION_WINDOWS.md)
- [Configuration reference](Suite%20Files/docs/CONFIGURATION.md)
- [Troubleshooting](Suite%20Files/docs/TROUBLESHOOTING.md)
- [V3 Match Workflow design](Suite%20Files/docs/V3_WORKFLOW.md)
- [Historical v2.3.13 Full Match baseline](Suite%20Files/docs/TESTED_BASELINE.md)
- [Technical notes](Suite%20Files/docs/TECHNICAL_NOTES.md)
- [V3.0.0 release notes](Suite%20Files/Changelogs/CHANGELOG_v3.0.0.txt)
- [Third-party notices](Suite%20Files/THIRD_PARTY_NOTICES.md)
- [MIT licence](Suite%20Files/LICENSE)

This is an independent community project. It is not an official XbotGo product and is not affiliated with or endorsed by XbotGo.