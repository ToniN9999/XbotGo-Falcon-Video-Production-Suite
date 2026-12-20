# XbotGO Football Match Production Suite — V4.6.4

## Full Match generation

The separate **Validate Source** action has been removed. Pressing **Generate Full Match** now validates the selected Falcon MP4 and the active Home/Away profile before starting the export. Validation and export run in one cancellable background task.

## Export feedback

- FFmpeg and FFprobe child processes no longer open separate Windows console windows.
- The Full Match completion dialog is wider and keeps its output paths selectable for copying.
- Completion feedback reports the measured end-to-end export operation time separately from the duration of the finished video.
- Disabled buttons retain their accent-coloured icons for clearer identification.

## Export pipeline

The established Full Match export pipeline and quality settings are unchanged. NVDEC/NVENC selection and fallback, segmented rendering, graphics preparation, stream-copy assembly, bitrate, preset, CRF, audio handling, thumbnail generation and output verification are not intentionally modified.

## Validation status

This repository update has not yet been verified by running the Windows CI suite or a real Falcon HEVC/NVENC export. Those checks remain required before treating V4.6.4 as production-verified.
