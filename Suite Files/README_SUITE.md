# XbotGo Falcon Video Production Suite

For user instructions and quick start, see the [main README](../README.md). This folder contains the application modules, embedded Falcon downloader, technical documentation, installer, logs directory, tool notes and historical changelogs.

The downloader engine remains `falcon_sync.py`; `falcon_gui.py` provides the embedded Camera Download panel and retains a standalone entry point for maintenance/testing.

The v2.4.5 downloader performs fresh camera discovery on every search and does not write `.falcon_sync.json` into match folders.
