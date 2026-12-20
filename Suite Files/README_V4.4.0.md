# XbotGO Football Match Production Suite — V4.4.0

V4.4.0 introduces the first native Qt Highlight Generation workflow. It migrates individual marker-based clip generation from the V3.0.3 production application while keeping the existing Falcon highlights engine as the processing implementation.

## Run the V4 application

Double-click `Football Match Production Suite.bat` in the application root. The launcher identifies the exact application version it starts.

On a fresh Python environment, install dependencies from the application root:

```powershell
python -m pip install -r requirements-dev.txt
```

## Highlight Generation workflow

1. Select a downloaded Falcon MP4.
2. Load and validate the matching `.mark` and `.track` sidecars. Duration is read with FFprobe, with the existing Falcon `.vdata` duration used as fallback when available.
3. Review the marker list and preview the planned clip windows.
4. Optionally edit marker times, add click markers, remove markers or restore the original camera markers.
5. Generate individual clips with current-clip and overall progress, elapsed time, ETA and cancellation.

## Marker edit retention

- The original Falcon `.mark` file is never modified.
- Edits are stored alongside the Falcon sidecars as `<recording-stem>.mark.edits.json`.
- The edited overlay remains active when the application is closed and reopened.
- **Restore original** requires an explicit confirmation. Confirming deletes the saved edited overlay and reloads the original Falcon `.mark`; cancelling leaves the edited file untouched.
- Saving a further edit updates the same overlay.

The marker editor also supports a separate preview of the clip window around the selected marker.

## Clip settings

The page retains the existing V3 settings and defaults:

| Setting | Default |
|---|---:|
| Seconds before marker | 10 |
| Seconds after marker | 3 |
| Merge gap | 8 seconds |
| Track matching tolerance | 0.15 seconds |
| Include start markers | Off |
| Require track validation | On |
| Overwrite existing clips | Off |
| Output folder | Highlights Clips |

Settings are stored in the existing `highlights` section of `football_suite_config.json`. The selected source recording and the current editing session are not added to persistent configuration by this page.

## Processing and architecture

- `MarkerService` owns sidecar discovery, marker loading, track validation, edit persistence and restore behaviour.
- `ClipService` owns clip planning and generation orchestration.
- The established `falcon_highlights.py` engine remains responsible for marker parsing, track matching, clip merging, FFmpeg command generation, manifest writing and partial-file cleanup.
- FFmpeg and FFprobe are resolved through the V4 `MediaToolchain`; explicit executable paths are passed into the engine.
- Long-running operations use the shared Qt `TaskManager`, so the interface remains responsive and cancellation is cooperative.

Combined Highlights is deliberately not part of V4.4.0. It will be migrated and tested as a separate milestone after individual clip generation has passed acceptance testing.

## Validation

The V4 test suite includes marker persistence/restore tests, clip-window merge tests, native Qt page smoke tests, and task progress tests. Windows CI and a real Falcon recording test are required before treating V4.4.0 as production-ready.

V3.0.3 on the stable production branch remains untouched and is the production fallback.
