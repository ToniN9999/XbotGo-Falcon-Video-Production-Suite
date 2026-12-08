# Changelog summary

## v2.3.13 — Stable baseline

- For Full Match YouTube Optimised exports with audio mode None, join the prepared H.264 segments directly into the final partial MP4 with stream copy and Fast Start.
- Avoid the separate intermediate `joined_video.mp4` plus another complete final stream-copy remux.
- Detect Fast Start finalisation sooner in the progress UI.
- Retain the tested NVDEC → `hwdownload,format=nv12` → NVENC source pipeline.

## v2.3.12 — Progress and intermediate file handling

- Remove `+faststart` from intermediate graphic segments and the joined intermediate MP4.
- Retain Fast Start on the final output only.
- Add live stage progress, media time, fps/throughput details, and an indeterminate pulse while the final MP4 index is being moved.

## v2.3.11 — Validated NVDEC/NVENC path

- Use the `hwdownload,format=nv12` filter path validated on the target GTX 1050 Ti.
- Make the smoke test use a real MP4 output and probe the resulting H.264 format.

## v2.3.10 — Direct CUDA experiment

- Attempt direct CUDA hardware-frame handoff to NVENC; this was superseded after the user's production command still failed with FFmpeg format negotiation.

## v2.3.9 — First NVDEC integration attempt

- Initial attempt to integrate CUDA decode with NVENC; superseded after testing exposed an incompatible automatically inserted scaling/conversion filter.

For full details, see the individual `CHANGELOG_v2.3.*.txt` files. The tested release state is described in [TESTED_BASELINE.md](docs/TESTED_BASELINE.md).
