# XbotGO Football Match Production Suite — V4.7.0

## Native Thumbnail Frame Picker

V4.7.0 completes the next native Qt migration milestone by adding a dedicated Thumbnail Frame Picker page.

### Features
- Select a Falcon MP4 and read its duration and frame dimensions using FFprobe.
- Select a frame with a millisecond-precision time control or a timeline slider.
- Preview the selected frame in the Qt interface. The preview scales to fit while preserving the source aspect ratio.
- Default frame time is 1.1 seconds, matching the established legacy workflow.
- Generate a full-resolution JPG beside the source MP4 using FFmpeg quality setting 2.
- Confirm before replacing an existing JPG.
- Probe, preview and JPG extraction run as background tasks using the shared TaskManager.
- Cancellation is supported during FFmpeg operations.
- Preview files use unique temporary names. JPG output is written to a temporary file and atomically moved into place after successful extraction.

### Regression corrections
- Combined Highlights phase ETA is no longer incorrectly presented as the remaining time for the entire workflow when no workflow ETA is available.
- Full Match settings-change status now clearly asks the user to validate the source again before generation.
- Highlight Generation Match Name input has the intended 240px maximum width.
- Update the Full Match page regression test to enforce the V4.6.4 behaviour: validation is automatic when generation starts; the standalone Validate Source button remains removed.

### Export compatibility
No changes are made to the Full Match or Combined Highlights export engines, encoding settings, bitrate, quality, hardware acceleration or graphics composition.

### Validation status
Windows CI passed on Windows Server 2025 with Python 3.12.10 and PySide6 6.12.1. Python compilation succeeded and all 144 unit and Qt smoke tests passed. Actual Falcon footage and Windows GUI acceptance still require testing on the target PC.
