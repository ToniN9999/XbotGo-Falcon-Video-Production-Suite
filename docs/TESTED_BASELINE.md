# Tested Baseline — v2.3.13

This document records the stable state at the point the project was packaged. It distinguishes actual tests from expectations and single-machine measurements.

## Release identity

- Application title/version: **Football Match Production Suite v2.3.13**
- Project/repository title: **XbotGo Falcon Video Production Suite**
- Stable release mode: Full Match → YouTube Optimised
- Final container: MP4 with Fast Start retained
- User configuration: maintained separately from source; the personal configuration is not included in this repository.

## Hardware/software used for the recorded real export

- OS: Windows (the user ran the application on Windows PowerShell 5.1)
- GPU: NVIDIA GeForce GTX 1050 Ti, 4 GB dedicated memory
- Driver shown by Windows: `32.0.15.8157`
- FFmpeg: `n8.1.3-1004-g8524289d26-20261128`
- NVENC library/API reported by FFmpeg: 13.0
- Input codec: HEVC Main, `yuv420p`, 3840×2160, approximately 30 fps

The exact tested FFmpeg binary package was supplied separately from this source archive. Different FFmpeg builds and driver versions must be capability-checked before relying on the same hardware path.

## Confirmed hardware pipeline

The direct CUDA-frame-to-NVENC attempt failed on the tested FFmpeg build with an incompatible automatically inserted `auto_scale` conversion. The working tested command path was:

```text
-vsync 0
-hwaccel cuda
-hwaccel_output_format cuda
-i <Falcon recording>
-map 0:v:0
-vf hwdownload,format=nv12
-c:v h264_nvenc
-pix_fmt nv12
```

The explicit `hwdownload` copies decoded frames from GPU memory to system memory before NVENC encoding. This is a hardware-decode + hardware-encode workflow, but **not** a zero-copy pipeline.

A separate 120-frame probe using this path succeeded:

- NVDEC reported HEVC capability support and decoded frames;
- NVENC initialised successfully;
- all 120 frames were encoded;
- FFprobe reported H.264 High, 3840×2160, `yuv420p`, 30/1 fps;
- output MP4 was non-empty and FFmpeg exited with code 0.

Task Manager screenshots from the full export showed sustained Video Decode and Video Encode activity (for example, roughly 34–44% Decode and 74–92% Encode at different moments). This verified the two GPU engines were being used during the main source segment.

## Full Match export measurements

The real Falcon source recording used for the recorded baseline had these properties:

| Input property | Value |
|---|---:|
| Codec/profile | HEVC Main |
| Resolution | 3840×2160 |
| Frame rate | 30 fps (reported 30.0000018) |
| Duration | 3,995.50 seconds (1:06:35.5) |
| Audio stream | Present in source; output configured as None |

The v2.3.13 export was started at 00:43:32 and completed at 01:14:56 on 8 December 2026 in the supplied log. The GUI reported **31:23** elapsed. The main Falcon encode ran at approximately 82–83 fps (about 2.7–2.8× real time) for this run.

The completed file was inspected by the user and reported to look OK. Its Windows file properties showed:

| Output property | Value |
|---|---:|
| Duration | 1:06:50 |
| Resolution | 3840×2160 |
| Frame rate | 30.00 fps |
| Data rate / total bitrate | 27,649 kbps |
| Audio mode | None (as configured) |

The final 15 seconds correspond to the three 5-second graphic segments: intro 1, animated squad-list segment and outro. FFprobe checks on the separate hardware probe confirmed H.264 High, `yuv420p`, 4K and 30 fps. The Windows properties screenshot confirmed the final real export's duration, resolution, frame rate and bitrate. The logs confirm the final MP4 command retained `-movflags +faststart`.

**No direct upload to YouTube was performed as part of this validation.** The result uses the project's YouTube Optimised H.264/MP4/Fast Start format and was reviewed locally; it should not be described as a live YouTube upload test.

## Export-time comparison on the same PC and source

| Version | GUI-reported elapsed time | Notes |
|---|---:|---|
| v2.3.11 | 48m 03s | Previous NVDEC/NVENC implementation; intermediate Fast Start and extra remux work. |
| v2.3.12 | 36m 12s | Better progress reporting and removed Fast Start from intermediate segments/join file. |
| v2.3.13 | 31m 23s | For audio mode None, combines segment joining and final Fast Start output into one FFmpeg operation. |

These are observations from the same input/test PC, not a guaranteed performance target for other systems.

## v2.3.13 finalisation design

- Prepare the short intro/outro graphic segments to match the target H.264 timeline.
- Encode the Falcon HEVC source using NVDEC + `hwdownload,format=nv12` + NVENC.
- Validate the prepared segment metadata.
- For `audio_mode=none`, feed the concat demuxer directly to the final partial MP4 with `-c:v copy` and `-movflags +faststart`.
- For Original or Background audio, retain the separate silent joined intermediate before the audio mux; those modes have not been performance-benchmarked in the supplied run.
- Verify final duration, dimensions, frame rate, codec/pixel format as applicable, then write the JPG thumbnail and rename the final partial MP4 to the output name.

Do not remove Fast Start from the production YouTube export. The project owner has stated that YouTube compatibility is mandatory.

## Validation status

| Check | Status |
|---|---|
| Python syntax compilation for the seven application modules | Passed during packaging |
| Restored v2.3.8 config JSON syntax | Validated locally; private config not published |
| NVDEC/NVENC 120-frame hardware probe on target PC | Passed (user-provided log) |
| FFprobe verification of hardware probe output | Passed (user-provided output) |
| Real v2.3.13 Full Match export on target PC | Completed successfully (user-provided log) |
| Final MP4 playback review | User reported the video looked OK |
| YouTube upload test | Not performed |
| Tests on other GPUs, Windows PCs or Falcon firmware versions | Not performed |
| Original Quality and both audio-enabled Full Match modes on this baseline | Not covered by the supplied real-export test |

## Baseline policy

Treat v2.3.13 as the stable reference point. Future performance changes should be isolated, tested against the same input, and compared for output metadata and visual quality. Do not change the known-good NVDEC filter, target bitrate, dimensions, frame rate, graphics order, audio selection or Fast Start behaviour without an explicit test and a measured reason.
