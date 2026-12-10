# XbotGo Falcon Video Production Suite

**V3 development preview: v3.0.0-alpha.2** — available on the `v3` branch. The stable v2.4.8 release remains on `main` and `backup/v2.4.8`.

Camera discovery validates the root-level Falcon SD-card metadata resource (`/.data/match/.lock`) rather than accepting any nginx HTTP 200 responder. Generic HTML fallback pages are rejected, and discovery continues through candidate hosts so a router cannot mask the Falcon. Keep the PC and Falcon on the same local network; disconnect a work VPN during discovery if it changes local routing.

A Windows-first Python/Tkinter application for downloading XbotGo Falcon recordings, generating marker-based highlights, exporting combined highlights and producing full-match videos.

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

1. **Info & Help** — overview and operating instructions.
2. **Match Workflow** — main production workspace for the end-to-end match process, with independent stage actions.
3. **Camera Download** — manual Falcon discovery and download.
4. **Highlight Generation** — manual marker editing, clip preview, individual clip generation and Combined Highlights export.
5. **Full Match Generation** — independent Full Match source selection and export.
6. **Thumbnail Frame Picker** — select a frame from an MP4 and save a JPG.
7. **Settings** — configure Camera Download, Highlight Generation, Combined Highlights and Full Match Generation.
8. **Logs** — inspect, select, clear or open application diagnostics.

## Folder layout

The main folder is intentionally simple: the launcher, this instruction file, your local settings JSON (created on first launch), and one **`Suite Files`** folder. The application modules, manuals, version history, tests, third-party notices and install tools are grouped inside `Suite Files`. The public source package excludes your local settings JSON, actual logs, recordings and FFmpeg binaries.

## Validation status — v2.4.8

**v2.4.8 is the current release and has been exercised on the target Windows PC.** The download-complete dialog was confirmed working, and the marker editor's save/restore actions refreshed the planned clips as intended. Combined Highlights was tested with 34 clips at 3840×2160, 30 fps and 7:35 duration. The v2.4.8 NVENC export completed in **5 minutes 53 seconds** using `h264_nvenc`; Windows Task Manager showed active GPU Video Encode, and the user reported that the resulting video looked good. The comparable v2.4.7 CPU `libx264` export took **10 minutes 38 seconds**. This is a 44.7% reduction in elapsed export time on this PC. The NVENC output measured 29,417 kbps video / 29,611 kbps total and 1,648,770 KB; the CPU output measured 27,219 kbps video / 27,413 kbps total and 1,523,088 KB. Because the measured bitrates differ, this is a practical performance comparison rather than a strict equal-bitrate image-quality test. Full details are in [v2.4.8 Windows test results](Suite%20Files/docs/TESTED_V2.4.8.md).

The v2.3.13 documentation is retained only as a **historical Full Match NVDEC/NVENC hardware reference**. The stable v2.4.8 release on `main` includes the integrated camera downloader, download-completion feedback, non-destructive timestamp-only marker editing, Stop controls and optional NVENC encoding for Combined Highlights. V3 alpha.2 builds on the workflow foundation with a compact, scrollable 2×2 workspace. The marker editor can play the selected marker's actual pre/post clip and offers Save and close. The Create Combined Highlights action regenerates individual clips from the reviewed markers and then automatically exports the combined video. Clip and export progress, including Stop controls, stays visible in Match Workflow. Full Match remains a separate action with its progress visible on the same tab. Camera search/download remains a manual action in Camera Download.

## Documentation

- [Detailed user guide](Suite%20Files/docs/USER_GUIDE.md)
- [Installation on Windows](Suite%20Files/docs/INSTALLATION_WINDOWS.md)
- [Configuration reference](Suite%20Files/docs/CONFIGURATION.md)
- [Troubleshooting](Suite%20Files/docs/TROUBLESHOOTING.md)
- [V3 Match Workflow design](Suite%20Files/docs/V3_WORKFLOW.md)
- [v2.4.8 Windows test results](Suite%20Files/docs/TESTED_V2.4.8.md)
- [Historical v2.3.13 Full Match baseline](Suite%20Files/docs/TESTED_BASELINE.md)
- [Technical notes](Suite%20Files/docs/TECHNICAL_NOTES.md)
- [V3 alpha.2 release notes](Suite%20Files/Changelogs/CHANGELOG_v3.0.0-alpha.2.txt)
- [Stable v2.4.8 release notes](Suite%20Files/Changelogs/CHANGELOG_v2.4.8.txt)
- [Third-party notices](Suite%20Files/THIRD_PARTY_NOTICES.md)
- [MIT licence](Suite%20Files/LICENSE)

This is an independent community project. It is not an official XbotGo product and is not affiliated with or endorsed by XbotGo.