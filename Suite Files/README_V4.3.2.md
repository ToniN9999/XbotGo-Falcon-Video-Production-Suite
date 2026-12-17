# XbotGO Football Match Production Suite — V4.3.2

V4.3.2 is a Camera Download UI refinement release for the native Qt V4 application.

## Run the V4 application

Double-click `Football Match Production Suite.bat` in the application root. The launcher identifies the exact application version it starts.

On a fresh Python environment, install dependencies from the application root:

```powershell
py -m pip install -r ".\Suite Files\requirements.txt"
```

## Camera Download changes

- Five recording rows are visible by default, restoring the previous two rows.
- The Falcon recordings table scrolls internally only when more than five recordings are loaded.
- Recording and Match columns share the available width; fixed metadata columns retain predictable widths and the table reserves its own scrollbar gutter.
- Camera Download action buttons use a compact 32px height.
- The Camera Download page itself does not scroll.

## Logs changes

- The log viewer is taller to use more of the available window.
- Newest log entries appear first.
- Opening the Logs tab refreshes the view immediately.
- While Logs is selected, the view polls the log file once per second and updates automatically. Polling stops when navigating away from Logs.
- The manual Refresh logs control remains available.

## Version identity

The application package version, `VERSION.txt`, and Windows launcher are all set to V4.3.2. The launcher message reflects the version it starts.

## Validation

Automated UI regression checks cover table height, stretch modes, compact button dimensions and log polling activation. A Windows GUI check is still required to confirm the visual result on the target display. Physical Falcon transfer behaviour is unchanged from V4.3.1 and does not need to be repeated for these UI-only changes.

V3.0.3 remains the stable production fallback for workflows not yet migrated to native Qt.
