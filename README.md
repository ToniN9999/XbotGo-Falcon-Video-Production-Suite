# XbotGo Falcon Video Production Suite

**Current release: v2.4.8** — the current Windows-tested release of the seven-tab Football Match Production Suite.

A Windows-first Python/Tkinter application for downloading XbotGo Falcon recordings, generating marker-based highlights, exporting Combined Highlights and producing Full Match videos.

## Start here

1. Install Python 3.9 or newer from [python.org](https://www.python.org/downloads/windows/), with PATH and Tcl/Tk enabled.
2. Install the required FFmpeg tools. From PowerShell in this folder, run:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
   ```
3. Double-click **Football Match Production Suite.bat**.

Keep your local `football_suite_config.json` when upgrading. It contains machine-specific paths and preferences and is not included in the source package.

## Main tabs

1. **Info & Help** — overview and workflow guidance.
2. **Camera Download** — discover the Falcon and download recordings and sidecars.
3. **Highlight Generation** — select a recording, edit marker timestamps, preview planned clips, generate clips and export Combined Highlights.
4. **Full Match Generation** — independently select and export a Full Match.
5. **Thumbnail Frame Picker** — select a frame from an MP4 and save a JPG.
6. **Settings** — configure download, highlight, Combined Highlights and Full Match behaviour.
7. **Logs** — inspect application and FFmpeg diagnostics.

## v2.4.8 release validation

v2.4.8 has been exercised on the target Windows PC. The download-complete dialog was confirmed working, and marker edits refreshed the planned clips as intended.

Combined Highlights was tested with 34 clips at 3840×2160, 30 fps and a 7:35 output duration:

| Measurement | CPU libx264 (v2.4.7) | NVIDIA NVENC (v2.4.8) |
|---|---:|---:|
| Export time | 10:38 | **5:53** |
| File size | 1,523,088 KB | 1,648,770 KB |
| Video data rate | 27,219 kbps | 29,417 kbps |
| Total bitrate | 27,413 kbps | 29,611 kbps |

NVENC completed 44.7% faster on this PC. The user reported that the NVENC output looked good. The measured bitrates differ, so this is a real-world performance comparison rather than a strict equal-bitrate quality test. NVENC remains optional; CPU libx264 remains available as the reference/fallback.

See [v2.4.8 Windows test results](Suite%20Files/docs/TESTED_V2.4.8.md) and the [v2.4.8 release notes](Suite%20Files/Changelogs/CHANGELOG_v2.4.8.txt).

## Version history

- **v2.4.8** — download completion feedback, simpler timestamp-only marker editor with automatic planned-clip refresh, and optional Combined Highlights NVENC.
- **v2.4.7** — non-destructive marker editing, Stop controls and export diagnostics.
- **v2.4.6** — live camera discovery progress and reliability.
- **v2.4.5** — Combined Highlights progress layout and removal of the per-match camera scan cache.
- **v2.4.4** — download recovery and workflow polish.

References to v2.3.13 in the older technical notes describe the historical Full Match NVDEC/NVENC implementation and its original hardware validation. **v2.4.8 is the current application release.**

## Documentation

- [User guide](Suite%20Files/docs/USER_GUIDE.md)
- [Windows installation](Suite%20Files/docs/INSTALLATION_WINDOWS.md)
- [Configuration reference](Suite%20Files/docs/CONFIGURATION.md)
- [Troubleshooting](Suite%20Files/docs/TROUBLESHOOTING.md)
- [v2.4.8 Windows test results](Suite%20Files/docs/TESTED_V2.4.8.md)
- [Historical v2.3.13 Full Match baseline](Suite%20Files/docs/TESTED_BASELINE.md)
- [Technical notes](Suite%20Files/docs/TECHNICAL_NOTES.md)
- [Release history](Suite%20Files/Changelogs/CHANGELOG.md)

This is an independent community project. It is not an official XbotGo product and is not affiliated with or endorsed by XbotGo.
