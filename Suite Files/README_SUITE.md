# XbotGo Falcon Video Production Suite

This is the application module directory for **Football Match Production Suite V3.0.3**, a maintenance candidate on `release/v3.0.2-maintenance`. The current stable release on `main` remains V3.0.0. For user instructions and quick start, see the [main README](../README.md). This folder contains the application modules, embedded Falcon downloader, technical documentation, installer, logs directory, tool notes and historical changelogs.

The downloader engine remains `falcon_sync.py`; `falcon_gui.py` provides the embedded Camera Download panel and retains a standalone entry point for maintenance/testing.

The downloader performs fresh camera discovery on every search and does not write `.falcon_sync.json` into match folders.


Camera search displays its own network discovery progress, resets progress indicators for every new search, and stops after the first verified Falcon signature.


The Camera Download tab displays a completion dialog listing the downloaded recordings and destination. Marker edits now update the planned-clips preview immediately after saving, and the editor uses click markers without a type selector. Combined Highlights offers optional NVIDIA NVENC for the final encode; it is disabled by default to preserve the existing CPU libx264 reference and falls back to CPU if the GPU check fails.

## V3.0.3 maintenance candidate

- Clearer preferred Falcon IP and automatic fallback explanation in Settings.
- Download completion dialog with Stay on Camera Download / Return to Match Workflow choices.
- Match Workflow resets all production progress indicators and timers before starting a new Combined Highlights pipeline.
- Requires Windows GUI and end-to-end camera/export validation before release.


V3.0.3 retains the V3.0.2 session-only active match selection behaviour session-only. The Match Workflow recording/name, Camera Download match folder, Highlight Generation output name and Full Match output name start blank after restart. Highlight and Full Match output names are independent; editing one no longer fills the other. Recording destination and export/discovery preferences remain saved.


## V3.0.3 startup fix

- Corrected two over-indented filename-preview calls that caused an `IndentationError` during application startup.
- No workflow behaviour changes beyond restoring successful application launch.


## V4.0.2 preview

Based on V3.0.3, carrying forward its workflow and session-only selection fixes and removing top-level tabs and using sidebar-only navigation, plus Light/Dark appearance. Validate on Windows before match production.
