# XbotGo Falcon Video Production Suite

This is the application module directory for **Football Match Production Suite v3.0.0-alpha.8**, the V3 development preview. The stable v2.4.8 release remains on `main`. For user instructions and quick start, see the [main README](../README.md). This folder contains the application modules, embedded Falcon downloader, technical documentation, installer, logs directory, tool notes and historical changelogs.

The downloader engine remains `falcon_sync.py`; `falcon_gui.py` provides the embedded Camera Download panel and retains a standalone entry point for maintenance/testing.

The v2.4.8 downloader performs fresh camera discovery on every search and does not write `.falcon_sync.json` into match folders.


The v2.4.8 camera search displays its own network discovery progress, resets progress indicators for every new search, and stops after the first verified Falcon signature.


The v2.4.8 Camera Download tab displays a completion dialog listing the downloaded recordings and destination. Marker edits now update the planned-clips preview immediately after saving, and the editor uses click markers without a type selector. Combined Highlights offers optional NVIDIA NVENC for the final encode; it is disabled by default to preserve the existing CPU libx264 reference and falls back to CPU if the GPU check fails.