# v2.4.8 Windows Validation — 10 December 2026

## Test system

- GPU: NVIDIA GeForce GTX 1050 Ti (4 GB).
- Driver: 32.0.15.8157 (09/10/2025).
- Application: Football Match Production Suite v2.4.8.
- Combined Highlights source: 34 generated highlight clips.
- Output profile: 3840×2160, 30 fps, 7 minutes 35 seconds.

## Functional checks

| Feature | Result | Evidence |
|---|---|---|
| Camera download completion notice | Passed | User confirmed the completion pop-up appeared. |
| Marker timestamp editor | Passed | User confirmed edited markers behaved as expected; planned clips refreshed on save. |
| Combined Highlights NVENC preflight | Passed | Log reported `NVIDIA NVENC compatibility test passed`. |
| Final video encoder | Passed | Log reported `using h264_nvenc`; Task Manager showed Video Encode activity. |
| MP4 verification and thumbnail | Passed | Export log reported verification and JPG creation. |
| Cleanup | Passed | Export log reported removal of the generated manifest and empty Highlights Clips folder. |
| Playback / visual review | User-reviewed | User reported that the video looked good. |

## CPU versus NVENC result

The two exports used the same Falcon recording, generated highlight set, dimensions, frame rate and output duration. The CPU export was made with v2.4.7 and `libx264`; the NVENC export was made with v2.4.8 and `h264_nvenc`.

| Measurement | CPU `libx264` (v2.4.7) | NVIDIA `h264_nvenc` (v2.4.8) |
|---|---:|---:|
| Total export time | 10:38 (638.1 s) | 5:53 (353 s) |
| Output duration | 7:35 | 7:35 |
| Resolution | 3840×2160 | 3840×2160 |
| Frame rate | 30 fps | 30 fps |
| File size | 1,523,088 KB | 1,648,770 KB |
| Video data rate | 27,219 kbps | 29,417 kbps |
| Total bitrate | 27,413 kbps | 29,611 kbps |
| Audio bitrate | 194 kbps | 193 kbps |
| Audio sample rate | 44.1 kHz | 44.1 kHz |

NVENC reduced elapsed export time by **44.7%** on this test PC (approximately 4 minutes 45 seconds saved). Its output was approximately 8.25% larger. The measured bitrates differ, despite the same intended output settings, so these results must not be presented as an equal-bitrate visual-quality comparison. The user reviewed the NVENC video and reported that it looked good; a frame-by-frame or controlled equal-bitrate quality comparison was not performed.

## Interpretation

- The GPU's Video Encode engine was observed active during the final render (captured utilisation varied approximately 58–98%). This confirms that the `h264_nvenc` encoder was running.
- Video Decode remained at 0% during Combined Highlights. This is expected for this implementation: transitions, scaling, frame-rate conversion and audio mixing remain in the CPU filter graph; NVENC accelerates the final H.264 encoding stage only.
- CPU and GPU work can therefore be high at the same time.
- NVENC is optional and disabled by default; CPU `libx264` remains available.

## Conclusion

The v2.4.8 Combined Highlights NVENC path is confirmed working on the target GTX 1050 Ti and delivers a measured 44.7% reduction in elapsed export time for this test. Retain NVENC as an optional setting, preserve the CPU fallback and keep the measured bitrate difference visible when comparing output sizes or quality. These results are specific to this PC, source and export configuration and are not a universal performance guarantee.