# XbotGO Football Match Production Suite — V4.3.0

V4.3.0 adds the first production capability to the native Qt application: **Camera Download for XbotGo Falcon**.

## Run the V4 application

Double-click `Football Match Production Suite.bat` in the application root.

The launcher starts the new Qt application and checks that PySide6 is installed. On a fresh Python environment, install the dependency once from the application root:

```powershell
py -m pip install -r ".\\Suite Files\\requirements.txt"
```

You can also launch directly from the `Suite Files` directory with:

```powershell
py main.py
```

The application reads `football_suite_config.json` from the folder beside `Suite Files`, preserving the existing Camera Download preferences where available.

## Camera Download

1. Choose the destination folder. For the established match-folder layout, select that match's `Raw Files` directory.
2. Set the number of days to search (1–730). A preferred Falcon IP can be entered; leave it blank for automatic network discovery.
3. Select **Search recordings**. The application verifies the Falcon-specific SD-card signature, checks recording dates and scans metadata.
4. Select one or more recordings, or choose **Download missing**.
5. MP4 files and discovered sidecar files are saved to the selected destination. Sidecars are stored in its `.data` subfolder.
6. Use **Stop** to cancel an active search or download. Partial downloads are retained so they can resume on a later attempt.
7. When a camera connection is interrupted during transfer, the application asks whether to retry.

Historical-day scan results are cached only in memory for the current application session. The **Rescan everything** option bypasses that cache. Today's recordings are always scanned afresh.

## Validation status

The Windows automated test workflow checks:

- Falcon discovery and recording conversion using a fake camera engine.
- Use of the canonical user configuration path for sidecar discovery.
- In-memory scan caching and forced rescans.
- MP4 and sidecar download orchestration.
- Reconnect prompt delivery from a worker to the Qt main thread.
- Qt navigation and Camera Download page construction.

The automated suite does not require a physical Falcon. A real camera check is still required before treating V4.3.0 as production-ready on the target PC. Camera network discovery, real recording listing, download/resume, sidecar integrity and Stop behaviour should be checked against the user's Falcon.

## Remaining V4 migration

- V4.4.0 — Highlight Generation, marker editing, individual clips and Combined Highlights.
- V4.5.0 — Full Match Generation.
- V4.6.0 — Match Workflow orchestration.
- V4.7.0 — Thumbnail Frame Picker, remaining Settings and integration.
- V5.0.0 — production packaging and full acceptance.

Use V3.0.3 for the workflows that have not yet been migrated to native Qt.
