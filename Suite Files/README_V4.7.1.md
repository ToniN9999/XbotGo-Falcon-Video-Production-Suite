# XbotGO Football Match Production Suite — V4.7.1

## Thumbnail Frame Picker refinements

V4.7.1 refines the native Qt Thumbnail Frame Picker introduced in V4.7.0.

### Changes
- Remove the redundant Load Video button. Browse loads a selected MP4 automatically; users can paste or edit a path and press Enter to load it.
- Save the last-used frame time globally in the application configuration. The initial default remains 1.1 seconds. A recording shorter than the saved time clamps the active selection without overwriting the global preference.
- Widen and improve the success dialog. It now presents the JPG filename and frame time clearly, without a long absolute path wrapping across narrow lines.
- Keep the full output path visible in the page status and application Logs.

### Compatibility
No changes to Full Match, Combined Highlights, FFmpeg export pipelines, encoding settings, bitrate, quality, hardware acceleration or graphics composition.

### Validation
Windows CI validation is pending. The V4.7.0 baseline passed 144 unit and Qt smoke tests on Windows Server 2025 with Python 3.12.10 and PySide6 6.12.1. Actual Falcon footage and target-PC Windows GUI acceptance remain required.
