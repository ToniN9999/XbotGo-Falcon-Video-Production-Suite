# XbotGo Falcon Video Production Suite

**Current test build: v2.4.5** (the v2.3.13 video-export engine remains the tested production baseline).

The v2.4.3 camera-discovery update validates the root-level Falcon SD-card metadata resource (`/.data/match/.lock`) rather than accepting any nginx HTTP 200 responder. Generic HTML fallback pages are rejected, and discovery continues through all candidate hosts so a router cannot mask the Falcon. Keep the PC and Falcon on the same local network; disconnect a work VPN during discovery if it changes local routing.

A Windows-first Python/Tkinter application for downloading XbotGo Falcon recordings, generating marker-based highlights, exporting combined highlights and producing full-match videos.

## Start here

1. Install **Python 3.9 or newer** from [python.org](https://www.python.org/downloads/windows/). During setup, enable **Add Python to PATH** and ensure Tcl/Tk is included.
2. Install the required FFmpeg tools. Open PowerShell in this main folder and run:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
   ```

   The installer downloads the pinned FFmpeg build, verifies its SHA-256 checksum and installs it under `Suite Files\tools\ffmpeg\bin`.
3. Double-click **`Football Match Production Suite.bat`**.

On first launch, the suite creates `football_suite_config.json` beside the launcher. Keep this file when upgrading; it stores local preferences and computer-specific paths and is not included in the public source package. Existing v2.3.13 configuration files can remain in the same main folder.

## Main tabs

1. **Info & Help** — overview and operating instructions.
2. **Camera Download** — manage the match folder and use the Falcon downloader directly inside this tab. Search/download preferences live in Settings → Camera Download.
3. **Highlight Generation** — select its own source recording, preview marker-based clips, generate individual clips and export combined highlights. Enter the Highlights Match / Video name here. Editing it copies the name into Full Match as a starting value, after which the Full Match name remains independently editable.
4. **Full Match Generation** — select and save its own source recording and Match / Video name, independently of Highlight Generation.
5. **Thumbnail Frame Picker** — select a frame from an MP4 and save a JPG.
6. **Settings** — configure Camera Download, Highlight Generation, Combined Highlights and Full Match Generation.
7. **Logs** — inspect, select, clear or open application diagnostics.

## Folder layout

The main folder is intentionally simple: the launcher, this instruction file, your local settings JSON (created on first launch), and one **`Suite Files`** folder. The application modules, manuals, version history, tests, third-party notices and install tools are grouped inside `Suite Files`. The public source package excludes your local settings JSON, actual logs, recordings and FFmpeg binaries.

## Validation status

The v2.3.13 export baseline was validated with a 4K/30 fps Falcon recording and NVIDIA NVDEC/NVENC on a GTX 1050 Ti. In the user-tested v2.3.13 extracted-folder test on Windows, the pinned FFmpeg installer completed, all three FFmpeg tools ran, `h264_nvenc` was detected, and highlight generation, combined highlights and Full Match exports completed successfully. Those tests validate the existing export pipeline and installer, not the reorganised v2.4.x GUI. The v2.4.3 Windows test confirmed camera discovery/download and successful Combined Highlights and Full Match exports. v2.4.4 added transfer-recovery and cleanup refinements. v2.4.5 aligns Combined Highlights timing below its progress bar and removes the obsolete per-match scan-cache file so DHCP changes and new match folders do not rely on a saved IP. The v2.4.5 follow-up changes still require Windows regression testing.

The v2.4.4 update reorganises the interface and package layout; v2.4.5 applies these follow-up progress and cache changes. It does not yet include the planned one-action workflow combining camera download, highlight generation and Full Match generation; that is a subsequent development phase.

## Documentation

- [Detailed user guide](Suite%20Files/docs/USER_GUIDE.md)
- [Installation on Windows](Suite%20Files/docs/INSTALLATION_WINDOWS.md)
- [Configuration reference](Suite%20Files/docs/CONFIGURATION.md)
- [Troubleshooting](Suite%20Files/docs/TROUBLESHOOTING.md)
- [Tested v2.3.13 baseline](Suite%20Files/docs/TESTED_BASELINE.md)
- [Technical notes](Suite%20Files/docs/TECHNICAL_NOTES.md)
- [Release notes](Suite%20Files/Changelogs/CHANGELOG_v2.4.5.txt)
- [Third-party notices](Suite%20Files/THIRD_PARTY_NOTICES.md)
- [MIT licence](Suite%20Files/LICENSE)

This is an independent community project. It is not an official XbotGo product and is not affiliated with or endorsed by XbotGo.
