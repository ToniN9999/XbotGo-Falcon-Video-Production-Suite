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

The v2.3.13 Full Match implementation is retained as a historical, known-working hardware reference on a Windows PC with an NVIDIA GeForce GTX 1050 Ti. In YouTube Optimised mode, the Falcon HEVC recording is decoded by NVDEC, frames are downloaded as NV12 to system memory, and H.264 encoding is performed by NVENC. Prepared H.264 segments are joined without re-encoding. The final MP4 retains `+faststart` so the MP4 index (`moov` atom) is at the beginning of the file. This historical reference does not make v2.3.13 the current application release.

A real 4K/30 fps export of a 1:06:35 Falcon recording completed in approximately **31 minutes 23 seconds** on the test PC. The resulting MP4 was 3840×2160, 30 fps, H.264 High, `yuv420p`, Rec.709/BT.709, approximately 27.65 Mbps, and 1:06:50 long after the configured 15 seconds of graphics. The user reviewed the output and reported that it looked OK. These timings are a single-machine benchmark, not a performance guarantee.

See [the tested baseline and validation notes](docs/TESTED_BASELINE.md), [installation instructions](docs/INSTALLATION_WINDOWS.md), and the [step-by-step user guide](docs/USER_GUIDE.md).

## Current v2.4.8 interface

The main folder contains the launcher and quick-start README. Application modules, docs, tools and historical release notes are inside `Suite Files`. The per-installation `football_suite_config.json` stays beside the launcher so existing user settings remain in place. The v2.4.8 GUI has seven tabs: Info & Help, Camera Download, Highlight Generation, Full Match Generation, Thumbnail Frame Picker, Settings and Logs. The Camera Download tab embeds the downloader panel from `falcon_gui.py`; its `App` frame can still be launched standalone for maintenance/testing. Full Match source and output name are stored independently under `full_match.source_video` and `full_match.video_base_name`. A newly downloaded recording initially populates both recording selectors; later selections remain independent. Editing the Highlights name copies it to the Full Match name only as a starting value.


## v2.4.7 marker, cancellation and export diagnostics

The v2.4.7 release established non-destructive marker overlays, independent Stop controls and clearer export diagnostics. See `Changelogs/CHANGELOG_v2.4.7.txt` for the full historical list.

## v2.4.8 release validation

The Camera Download completion event now passes its successful recording list and error count to the parent GUI. The suite displays a modal completion or partial-completion notice with filenames, count and destination, and continues to select the newest completed MP4 for both source selectors.

The marker editor now exposes only Marker and Time columns. Editing changes a timestamp; adding a marker creates a Falcon click marker. The legacy custom marker-type configuration is normalised to `click` while preserving the optional start-marker setting. Saving an overlay or restoring the original `.mark` data immediately rebuilds the planned-clips list.

Combined Highlights can optionally use `h264_nvenc` for the final encode. This option is off by default so existing installations continue using the known `libx264` output. When enabled, a one-second real-source NVENC encode tests the selected output dimensions, frame rate, rate-control settings and bitrate before the full render. A failed preflight logs a warning and uses `libx264`; a later NVENC render failure retries once using the existing CPU preset and the same configured bitrate. The transitions, scaling, frame-rate conversion and audio mix remain in the CPU filter graph. Because encoder implementations can differ perceptually even at the same bitrate, compare the NVENC file with the CPU reference before keeping the GPU option enabled.

The marker editor reads the original Falcon `.mark` sidecar and stores user changes in a separate `.mark.edits.json` overlay under `.data`; it never rewrites the camera sidecar. Clip planning, preview and clip generation use the saved overlay until the user restores the original markers. The UI exposes Stop controls for individual highlight clips, Combined Highlights and Full Match generation; the embedded camera downloader retains its own Stop button. Incomplete work files are removed on cancellation while completed clips and previous completed exports are retained.

Combined Highlights progress milestones and individual clip-generation output are written to the Logs tab and persistent `logs/football_suite.log` file. When running inside the GUI, individual clip messages are not duplicated to the CMD console.

For the GTX 1050 Ti hardware path, Full Match prefers the locally installed project FFmpeg runtime. Run `Suite Files\Install-FFmpeg.ps1` in each fresh extracted test folder. The pinned FFmpeg 8.1.3 build is the previously validated NVENC API 13.0 build; the Full Match exporter checks the actual NVDEC/NVENC path against the selected Falcon source before using segmented GPU processing. If the smoke test fails, it records the reason and safely falls back to CPU encoding.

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

## Build validation

The v2.4.8 source compiles with `python -m compileall` and passes all 30 automated tests under `python -m unittest discover -s tests -v`. Coverage includes network discovery, download recovery, export cancellation and cleanup, non-destructive marker overlays, NVENC preflight/fallback selection, and preservation of the original CPU encoder command. The build environment cannot verify Windows Tkinter behaviour, a live Falcon camera/download, or actual GTX 1050 Ti NVENC quality and speed; those remain target-PC checks.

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
- [Tested v2.3.13 baseline](docs/TESTED_BASELINE.md)
- [Technical notes and architecture](docs/TECHNICAL_NOTES.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Release notes](Changelogs/CHANGELOG_v2.4.8.txt)
- [English Falcon downloader manual](docs/FALCON_SYNC_MANUAL_EN.html)
- [Italian Falcon downloader manual](docs/FALCON_SYNC_MANUAL_IT.html)

## License

The application source in this repository is provided under the MIT License; see [`LICENSE`](LICENSE). FFmpeg is a required, separate third-party runtime dependency. `Install-FFmpeg.ps1` downloads the pinned Windows build directly from FFmpeg-Builds, validates its checksum and preserves the vendor-supplied licence notice. FFmpeg's own licence and the build provider's terms apply to that component; see [`tools/README.md`](tools/README.md) and https://ffmpeg.org/legal.html.


## v2.4.4 camera discovery

Falcon identity is validated against the root-level SD-card metadata lock resource at `/.data/match/.lock`. The response must be a real non-HTML nginx resource; generic single-page HTML fallback responses are rejected. Network discovery no longer stops at the first nginx responder. Date folders remain at the SD-card root (`/YYYYMMDD/`), and per-recording sidecars are stored under each date folder's `.data` directory. The root-level `.data/match` directory stores match metadata.


## v2.4.4 download recovery and workflow polish

The integrated Camera Download UI now separates current-file transfer progress from overall MP4 progress, prompts the operator to check camera power/network after a connection interruption, and resumes from the retained `.part` file after the user retries. Highlight-generation messages are routed to the Suite Logs file. Combined export cleanup removes the generated manifest and empty Highlights Clips directory when clip deletion is enabled.


## v2.4.5 follow-up

- Combined Highlights elapsed/remaining labels now sit below the progress bar, matching Full Match Generation.
- Combined Highlights UI label/status no longer says YouTube; the export itself and its format are unchanged.
- The per-match `.falcon_sync.json` scan/IP cache has been removed. Search state is transient and fresh for each search because Raw Files is match-specific and the Falcon DHCP address may change.
- Older `.falcon_sync.json` files are removed the next time that Raw Files destination is searched.
- User documentation and installation guidance have been updated for these behaviors.

## v2.4.6 camera discovery

The downloader reports completed network probes to a dedicated discovery progress bar. Each new search resets discovery, current-file and overall-download progress. Network discovery validates each completed host with the Falcon-specific `/.data/match/.lock` signature and stops after the first verified Falcon; pending probes are cancelled. The GUI imports `pathlib.Path` for obsolete match-metadata cleanup.


### v2.4.8 Combined Highlights benchmark (Windows / GTX 1050 Ti)

- CPU `libx264` reference from v2.4.7: 10:38 elapsed; 3840×2160, 30 fps, 7:35; 1,523,088 KB; 27,219 kbps video / 27,413 kbps total.
- v2.4.8 NVENC: 5:53 elapsed; 3840×2160, 30 fps, 7:35; 1,648,770 KB; 29,417 kbps video / 29,611 kbps total.
- NVENC reduced elapsed time by 44.7% on the test PC. GPU Video Encode activity was observed in Task Manager; Video Decode remains unused in the Combined Highlights pipeline because only the final H.264 encoding step is hardware-accelerated.
- The user reported that the NVENC output looked good. The outputs did not have identical measured bitrates, so do not describe this as an equal-bitrate quality comparison.
- Detailed data: `docs/TESTED_V2.4.8.md`.