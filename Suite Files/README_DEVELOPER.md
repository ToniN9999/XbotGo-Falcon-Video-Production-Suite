# XbotGO Football Match Production Suite

**V4.1.7 PySide6 interface preview** on the continuous `release/v4-preview` branch. V3.0.3 on `main` remains the stable production baseline.

The Qt interface is a transitional shell, not yet a full replacement for Tkinter. V4.1.7 uses one shared Lucide SVG icon source across the PySide6 interface, the legacy Tkinter production workspace, and the embedded Falcon downloader. Navigation, dashboard cards, page headings, settings tabs, action buttons and relevant status labels use consistent 24px/2px-outline icon artwork. The legacy Tkinter application remains the temporary production interface. Icons are rendered from the shared `lucide_icons.py` module; Qt displays SVG directly and Tkinter uses PNG renderings when PySide6 is installed, with controls remaining functional when icon rendering is unavailable. Production workflows have not yet been integrated directly into Qt. The icon refresh does not change camera discovery, downloads, marker handling, clip generation, Combined Highlights, Full Match export, FFmpeg commands, or NVENC selection.

Install the optional Qt dependency from `Suite Files` with `python -m pip install -r requirements-qt.txt`. The launcher uses Qt when available and falls back to the existing Tkinter entry point when it is not.

**Migration status:** Qt shell refinements committed; direct Qt workflow integration and end-to-end Windows validation remain outstanding. Do not remove the Tkinter application or treat the Qt shell as feature-complete.

## What it does

- **Camera Download** — find the validated XbotGo Falcon on the same local Wi-Fi network and download recordings and available sidecar data to a match folder.
- **Highlight Generation** — read Falcon `.mark` events, validate event timing against `.track` data, preview the planned clip windows, and create individual MP4 clips.
- **Combined highlights** — join the prepared clips with configurable intro/outro videos, transitions, source audio or background music, and create a thumbnail.
- **Full Match** — export the full recording with optional intro, animated squad-list segment and outro. Supports Original Quality and YouTube Optimised modes.
- **Settings and Logs** — configure clip windows, graphics, audio, quality, and inspect detailed FFmpeg diagnostics.
- **Thumbnail frame picker** — select a precise frame/time from an MP4 and save a JPG beside it.

## Historical v2.3.13 Full Match hardware reference

The v2.3.13 Full Match implementation is retained as a historical, known-working hardware reference on a Windows PC with an NVIDIA GeForce GTX 1050 Ti. In YouTube Optimised mode, the Falcon HEVC recording is decoded by NVDEC, frames are downloaded as NV12 to system memory, and H.264 encoding is performed by NVENC. Prepared H.264 segments are joined without re-encoding. The final MP4 retains `+faststart` so the MP4 index (`moov` atom) is at the beginning of the file. This historical reference does not make v2.3.13 the current application release.

A real 4K/30 fps export of a 1:06:35 Falcon recording completed in approximately **31 minutes 23 seconds** on the test PC. The resulting MP4 was 3840×2160, 30 fps, H.264 High, `yuv420p`, Rec.709/BT.709, approximately 27.65 Mbps, and 1:06:50 long after the configured 15 seconds of graphics. The user reviewed the output and reported that it looked OK. These timings are a single-machine benchmark, not a performance guarantee.

See [the tested baseline and validation notes](docs/TESTED_BASELINE.md), [installation instructions](docs/INSTALLATION_WINDOWS.md), and the [step-by-step user guide](docs/USER_GUIDE.md).

## V3.0.2 maintenance changes (carried forward)

- Camera Download settings now explain that the preferred Falcon IP is tried first, followed by the last known address and then automatic local-network discovery if the camera is not verified.
- Download completion uses a dedicated dialog with explicit **Stay on Camera Download** and **Return to Match Workflow** actions. Partial failures and empty results are still reported with the destination and troubleshooting guidance.
- Starting **Create Combined Highlights** from Match Workflow resets the clip, combined-export and Full Match progress bars, percentages, elapsed timers and remaining-time estimates before the new run begins.

## V3 interface

The main folder contains the launcher and quick-start README. Application modules, docs, tools and historical release notes are inside `Suite Files`. The per-installation `football_suite_config.json` stays beside the launcher so existing user settings remain in place. V3.0.0 keeps eight main tabs: Info & Help, Match Workflow, Camera Download, Highlight Generation, Full Match Generation, Thumbnail Frame Picker, Settings and Logs. Match Workflow no longer contains a nested settings notebook, leaving more vertical space for the four workflow cards. The **Match Workflow** settings sub-tab is now first under main Tab 7 Settings, ahead of Camera Download. Its follow-on choice is committed only when **Save Workflow settings** is pressed. Changing the active recording/name preserves the last saved follow-on value and cannot accidentally save an unsaved radio selection. The workflow retains the two-column stage layout, scoped mouse-wheel behaviour and bolder card headings. Camera Download retains its compact destination/match row and fixed bottom Back to Match Workflow button. The broader visual redesign remains deferred. Camera download and marker/clip review remain manual. The Camera Download tab embeds the downloader panel from `falcon_gui.py`; its `App` frame can still be launched standalone for maintenance/testing. Full Match source recording remains stored under `full_match.source_video`; its output name is session-only and is not stored in the config.


## v2.4.7 marker, cancellation and export diagnostics

The v2.4.7 release established non-destructive marker overlays, independent Stop controls and clearer export diagnostics. See `Changelogs/CHANGELOG_v2.4.7.txt` for the full historical list.

## Historical v2.4.8 validation (reference only)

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
| `football_suite.py` | Main eight-tab Tkinter application; Match Workflow orchestrates existing production tools while Highlights and Full Match retain independent selections |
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

A previous V3 Windows build compiled on the target PC and passed 46 tests. The subsequent workflow-settings changes added three config-merge tests, bringing the expected full-suite count to 49. Re-run compile and tests against the current V3.0.0 release, then confirm Tab 2 has enough vertical space and that radio changes remain pending until Save is pressed.

## Important data and privacy rules

- `football_suite_config.json` is local user configuration and is deliberately **not** committed. It can contain computer-specific paths, music locations and other personal preferences.
- Do not commit match recordings, Falcon `.mark`/`.track`/`.vdata` sidecars, exported MP4/JPG files, generated logs, or the FFmpeg binaries. The repository includes a checksum-verifying installer for the pinned FFmpeg build.
- Back up `football_suite_config.json` before replacing application files during an upgrade. Keep it beside `Football Match Production Suite.bat` in the main folder.
- The downloader communicates with the camera over the local network. Use a trusted private network; do not connect the Falcon to public or untrusted Wi-Fi for this workflow. See the security section in the user guide.

## Documentation

- [Installation on Windows](docs/INSTALLATION_WINDOWS.md)
- [Step-by-step user guide](docs/USER_GUIDE.md)
- [V3 Match Workflow design and behaviour](docs/V3_WORKFLOW.md)
- [Configuration reference](docs/CONFIGURATION.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Tested v2.3.13 baseline](docs/TESTED_BASELINE.md)
- [Technical notes and architecture](docs/TECHNICAL_NOTES.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [V3.0.0 release notes](Changelogs/CHANGELOG_v3.0.0.txt)
- [Historical v2.4.8 release notes](Changelogs/CHANGELOG_v2.4.8.txt)
- [English Falcon downloader manual](docs/FALCON_SYNC_MANUAL_EN.html)
- [Italian Falcon downloader manual](docs/FALCON_SYNC_MANUAL_IT.html)

## License

The application source in this repository is provided under the MIT License; see [`LICENSE`](LICENSE). FFmpeg is a required, separate third-party runtime dependency. `Install-FFmpeg.ps1` downloads the pinned Windows build directly from FFmpeg-Builds, validates its checksum and preserves the vendor-supplied licence notice. FFmpeg's own licence and the build provider's terms apply to that component; see [`tools/README.md`](tools/README.md) and https://ffmpeg.org/legal.html.


## Historical v2.4.8 behaviour

Falcon identity is validated against the root-level SD-card metadata lock resource at `/.data/match/.lock`; generic HTML fallback pages are rejected. The integrated Camera Download UI separates current-file transfer progress from overall MP4 progress, supports retry/resume after connection interruptions, and presents a clear completion or partial-completion notice. The downloader performs fresh camera discovery and holds current IP/date scan state in memory only; it does not retain a per-match discovery cache. Combined export cleanup removes generated manifests and empty clip folders when the corresponding cleanup option is enabled.

## v2.4.6 camera discovery

The downloader reports completed network probes to a dedicated discovery progress bar. Each new search resets discovery, current-file and overall-download progress. Network discovery validates each completed host with the Falcon-specific `/.data/match/.lock` signature and stops after the first verified Falcon; pending probes are cancelled. The GUI imports `pathlib.Path` for obsolete match-metadata cleanup.


### v2.4.8 Combined Highlights benchmark (Windows / GTX 1050 Ti)

- CPU `libx264` reference from v2.4.7: 10:38 elapsed; 3840×2160, 30 fps, 7:35; 1,523,088 KB; 27,219 kbps video / 27,413 kbps total.
- v2.4.8 NVENC: 5:53 elapsed; 3840×2160, 30 fps, 7:35; 1,648,770 KB; 29,417 kbps video / 29,611 kbps total.
- NVENC reduced elapsed time by 44.7% on the test PC. GPU Video Encode activity was observed in Task Manager; Video Decode remains unused in the Combined Highlights pipeline because only the final H.264 encoding step is hardware-accelerated.
- The user reported that the NVENC output looked good. The outputs did not have identical measured bitrates, so do not describe this as an equal-bitrate quality comparison.
- Detailed data: `docs/TESTED_V2.4.8.md`.

### V3.0.2 — session-only match selections

- Match Workflow recording and match name are no longer loaded from or saved to the per-installation config.
- Camera Download match folder is session-only; recording destination remains saved.
- Highlight Generation and Full Match output names are session-only and independent. Editing one does not populate the other.
- Legacy saved match names/selections are ignored and removed from configuration on the next settings save.
- Full Match source selection remains separately saved; export preferences remain saved.


## V3.0.3 startup fix

Corrected the indentation of the Highlight Generation and Full Match filename-preview calls. This resolves the startup `IndentationError` reported in V3.0.2. Compile and Windows GUI validation are still required.


## V4.0.2 preview

This preview is based on V3.0.3. It carries forward the V3.0.3 session-only match selections, independent Highlight and Full Match output names, retained preferences, camera download completion choices, workflow progress reset and startup fix. It adds sidebar-only navigation and Light/Dark appearance settings. Windows GUI and end-to-end production validation are required before release.


**Sidebar branding:** the Qt sidebar uses `XbotGO_Wordmark.png` beside the existing square app mark and places the existing complete `XbotGO_About_Logo.png` artwork at the bottom of the navy sidebar. The About page no longer embeds the large logo, leaving its three information cards directly below the page description. These are presentation-only changes.
