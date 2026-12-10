# Release history

**Current release: v2.4.8.** Earlier entries are historical release notes.

## v2.4.8 — Download feedback, simpler marker editor and guarded NVENC

- Added a clear modal download-complete/partial-completion notification.
- Simplified marker editing to timestamps; saved edits and restored originals automatically refresh planned clips.
- Added real-source NVENC preflight and CPU fallback for the final Combined Highlights encode.
- Kept the existing CPU filter graph and output profile/audio/bitrate settings.
- Confirmed the download notification and marker editor on the target Windows PC.
- Confirmed Combined Highlights used `h264_nvenc` on the GTX 1050 Ti. The 4K/30 fps, 7:35 NVENC export completed in 5:53, versus 10:38 for the v2.4.7 CPU reference (44.7% faster). Measured bitrates differed; see `docs/TESTED_V2.4.8.md`.

## v2.4.7 — Marker editing, cancellation and export diagnostics

- Added a non-destructive marker editor; edits are saved separately from Falcon `.mark` sidecars.
- Added Stop controls for individual clips, Combined Highlights and Full Match generation; camera Stop interrupts discovery, metadata scans and transfers.
- Improved output/log routing, Combined Highlights progress logging and diagnostics; fixed the no-clips dialog line breaks.
- Preferred the pinned FFmpeg runtime for the GTX 1050 Ti NVDEC/NVENC Full Match path and logged compatibility/fallback details.

## v2.4.6 — Camera discovery progress and reliability

- Added live camera-discovery progress and reset progress indicators on each new search.
- Stop scanning after the first verified Falcon; reject non-Falcon hosts and continue searching.
- Fixed the missing `Path` import in post-discovery cleanup.

## v2.4.5 — Progress consistency and removal of per-match scan cache

- Aligned Combined Highlights elapsed/remaining labels below the progress bar.
- Removed “YouTube” from Combined Highlights UI wording.
- Removed persistent per-match camera IP/date scan state to avoid stale DHCP addresses.

## v2.4.4 — Download recovery and workflow polish

- Added transfer recovery and resume after camera interruptions.
- Improved download progress, highlight generation workflow, logging and cleanup.
- Selected newly downloaded recordings in both Highlight Generation and Full Match.
