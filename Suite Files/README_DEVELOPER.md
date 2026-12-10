# XbotGo Falcon Video Production Suite

**Current release: Football Match Production Suite v2.4.8**  
Windows-first Python/Tkinter application for downloading XbotGo Falcon recordings over Wi-Fi, generating marker-based highlights, combining clips, and exporting full-match videos.

> This is an independent community project. It is not an official XbotGo product and is not affiliated with or endorsed by XbotGo.

## What it does

- **Camera Download** — find an XbotGo Falcon on the same local Wi-Fi network and download recordings and available sidecar data to a match folder.
- **Highlight Generation** — read Falcon `.mark` events, validate event timing against `.track` data, preview the planned clip windows, and create individual MP4 clips.
- **Combined highlights** — join the prepared clips with configurable intro/outro videos, transitions, source audio or background music, and create a thumbnail.
- **Full Match** — export the full recording with optional intro, animated squad-list segment and outro. Supports Original Quality and YouTube Optimised modes.
- **Settings and Logs** — configure clip windows, graphics, audio, quality, and inspect detailed FFmpeg diagnostics.
- **Thumbnail frame picker** — select a precise frame/time from an MP4 and save a JPG beside it.

## Historical v2.3.13 Full Match hardware reference

This historical v2.3.13 Full Match reference was tested on a Windows PC with an NVIDIA GeForce GTX 1050 Ti. It is not the current application release; v2.4.8 is current. In YouTube Optimised mode, the Falcon HEVC recording is decoded by NVDEC, frames are downloaded as NV12 to system memory, and H.264 encoding is performed by NVENC. Prepared H.264 segments are joined without re-encoding. The final MP4 retains `+faststart` so the MP4 index (`moov` atom) is at the beginning of the file.

A real 4K/30 fps export of a 1:06:35 Falcon recording completed in approximately **31 minutes 23 seconds** on the test PC. The resulting MP4 was 3840×2160, 30 fps, H.264 High, `yuv420p`, Rec.709/BT.709, approximately 27.65 Mbps, and 1:06:50 long after the configured 15 seconds of graphics. The user reviewed the output and reported that it looked OK. These timings are a single-machine benchmark, not a performance guarantee.

See [the tested baseline and validation notes](docs/TESTED_BASELINE.md), [installation instructions](docs/INSTALLATION_WINDOWS.md), and the [step-by-step user guide](docs/USER_GUIDE.md).

## Current v2.4.8 interface

The main folder contains the launcher and quick-start README. Application modules, docs, tools and historical release notes are inside `Suite Files`. The per-installation `football_suite_config.json` stays beside the launcher so an existing v2.3.13 config remains in place. The v2.4.8 GUI has seven tabs: Info & Help, Camera Download, Highlight Generation, Full Match Generation, Thumbnail Frame Picker, Settings and Logs. The Camera Download tab embeds the downloader panel from `falcon_gui.py`; its `App` frame can still be launched standalone for maintenance/testing. Full Match source and output name are stored independently under `full_match.source_video` and `full_match.video_base_name`. A newly downloaded recording initially populates both recording selectors; later selections remain independent. Editing the Highlights name copies it to the Full Match name only as a starting value.

## Quick start (Windows)

1. Download the repository ZIP or clone the repository.
2. Install Python 3.9 or newer with Tcl/Tk enabled. Make sure `python` is available in Command Prompt/PowerShell.
3. Install the required FFmpeg runtime dependency by right-clicking `Suite Files\Install-FFmpeg.ps1` and choosing **Run with PowerShell**, or run it from PowerShell in the main folder. The script downloads the pinned Windows build, verifies its SHA-256 checksum, and installs `ffmpeg.exe`, `ffprobe.exe`, `ffplay.exe` and any accompanying files into `Suite Files\tools\ffmpeg\bin`.
4. If you already manage FFmpeg yourself, you can instead place a compatible complete `bin` directory in `Suite Files\tools\ffmpeg\bin` or add its directory to your Windows `PATH`. For the tested NVIDIA workflow, the build must expose CUDA/NVDEC, `h264_nvenc` and `hwdownload`.
5. Double-click **`Football Match Production Suite.bat`**.

The launcher automatically prepends `Suite Files\tools\ffmpeg\bin` to `PATH` when that directory exists. FFmpeg is not optional: video export, probing and preview playback depend on it. The detailed instructions include verification commands and NVIDIA-specific checks: [Installation on Windows](docs/INSTALLATION_WINDOWS.md).

## Repository contents

| File / folder | Purpose |
|---|---|
| `football_suite.py` | Main seven-tab Tkinter application, independent Highlights/Full Match selections and parent integration callbacks |
| `falcon_gui.py`, `falcon_sync.py` | Embedded/standalone downloader UI and shared camera discovery/Wi-Fi download engine |
| `falcon_highlights.py` | Marker-based clip planning and creation |
| `falcon_combined_export.py` | Combined highlights timeline, transitions and audio |
| `falcon_full_match_export.py` | Original Quality and YouTube Optimised Full Match export |
| `falcon_i18n.py` | Downloader language support |
| `docs/` | Installation, usage, configuration, troubleshooting and test notes |
| `Install-FFmpeg.ps1` | Downloads, checksum-verifies and installs the required pinned FFmpeg runtime |
| `tools/` | FFmpeg install location and dependency instructions |
| `THIRD_PARTY_NOTICES.md` | Notices for separately licensed runtime components |
| `Changelogs/` | Version history and release-specific changes |

## Important data and privacy rules

- `football_suite_config.json` is local user configuration and is deliberately **not** committed. It can contain computer-specific paths, music locations and other personal preferences.
- Do not commit match recordings, Falcon `.mark`/`.track`/`.vdata` sidecars, exported MP4/JPG files, generated logs, or the FFmpeg binaries. The repository includes a checksum-verifying installer for the pinned FFmpeg build.
- Back up `football_suite_config.json` before replacing application files during an upgrade. Keep it beside `Football Match Production Suite.bat` in the main folder.
- The downloader communicates with the camera over the local network. Use a trusted private network; do not connect the Falcon to public or untrusted Wi-Fi for this workflow. See the security section in the user guide.

## Documentation

- [Installation on Windows](docs/INSTALLATION_WINDOWS.md)
- [Step-by-step user guide](docs/USER_GUIDE.md)
- [Configuration reference](docs/CONFIGURATION.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [v2.4.8 Windows validation and NVENC benchmark](docs/TESTED_V2.4.8.md)
- [Historical v2.3.13 Full Match baseline](docs/TESTED_BASELINE.md)
- [Technical notes and architecture](docs/TECHNICAL_NOTES.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Current release notes](Changelogs/CHANGELOG_v2.4.8.txt)
- [Full release history](Changelogs/CHANGELOG.md)
- [English Falcon downloader manual](docs/FALCON_SYNC_MANUAL_EN.html)
- [Italian Falcon downloader manual](docs/FALCON_SYNC_MANUAL_IT.html)

## License

The application source in this repository is provided under the MIT License; see [`LICENSE`](LICENSE). FFmpeg is a required, separate third-party runtime dependency. `Install-FFmpeg.ps1` downloads the pinned Windows build directly from FFmpeg-Builds, validates its checksum and preserves the vendor-supplied licence notice. FFmpeg's own licence and the build provider's terms apply to that component; see [`tools/README.md`](tools/README.md) and https://ffmpeg.org/legal.html.


## v2.4.4 camera discovery

Falcon identity is validated against the root-level SD-card metadata lock resource at `/.data/match/.lock`. The response must be a real non-HTML nginx resource; generic single-page HTML fallback responses are rejected. Network discovery no longer stops at the first nginx responder. Date folders remain at the SD-card root (`/YYYYMMDD/`), and per-recording sidecars are stored under each date folder's `.data` directory. The root-level `.data/match` directory stores match metadata.


## v2.4.4 download recovery and workflow polish

The integrated Camera Download UI now separates current-file transfer progress from overall MP4 progress, prompts the operator to check camera power/network after a connection interruption, and resumes from the retained `.part` file after the user retries. Highlight-generation messages are routed to the Suite Logs file. Combined export cleanup removes the generated manifest and empty Highlights Clips directory when clip deletion is enabled.


## v2.4.5 historical follow-up

- Combined Highlights elapsed/remaining labels now sit below the progress bar, matching Full Match Generation.
- Combined Highlights UI label/status no longer says YouTube; the export itself and its format are unchanged.
- The per-match `.falcon_sync.json` scan/IP cache has been removed. Search state is transient and fresh for each search because Raw Files is match-specific and the Falcon DHCP address may change.
- Older `.falcon_sync.json` files are removed the next time that Raw Files destination is searched.
- User documentation and installation guidance have been updated for these behaviors.
