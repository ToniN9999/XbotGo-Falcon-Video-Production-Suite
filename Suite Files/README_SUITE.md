# XbotGo Falcon Video Production Suite

**Current release: v2.4.8.**

For user instructions and quick start, see the [main README](../README.md). This folder contains the application modules, embedded Falcon downloader, technical documentation, installer, logs directory, tool notes and historical changelogs.

The downloader engine remains `falcon_sync.py`; `falcon_gui.py` provides the embedded Camera Download panel and retains a standalone entry point for maintenance/testing.

The v2.4.8 downloader performs fresh camera discovery on every search, reports clear download completion and preserves marker timestamp edits separately from the original Falcon sidecar. Combined Highlights supports optional NVIDIA NVENC for final H.264 encoding, with CPU fallback. See the [v2.4.8 Windows benchmark](docs/TESTED_V2.4.8.md).
