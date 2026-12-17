# XbotGO Football Match Production Suite — V4.4.2

V4.4.2 refines the native Qt Highlight Generation page and keeps its settings and FFmpeg output inside the application.

## Changes in V4.4.2

- Standardises action and Browse buttons at 36 px, using the taller Camera Download Browse control as the shared reference height.
- Expands the planned highlight clips table to show ten rows before its own scrollbar is needed. On shorter displays, the Highlight Generation page can scroll so the progress panel is not clipped.
- Removes the manual Save clip settings button. Clip settings are automatically saved after changes, with a short debounce while text is being edited; pending changes are flushed when leaving the page.
- Adds an in-page “Settings are automatically saved when changed” hint and saved-status indicator.
- Prevents the GUI highlight-generation engine from printing progress and clip messages to the launching PowerShell/console. Messages continue through the application's logging system.
- Suppresses a separate FFmpeg console window on Windows.

## Highlight Generation workflow

1. Select a Falcon MP4.
2. Load and validate its .mark and .track sidecars.
3. Review/edit markers and preview the plan.
4. Generate individual highlight clips. The log viewer receives the engine's progress and clip messages.

The existing V4.4.1 stop/restart behaviour remains: completed clips are retained and skipped on the next run if Overwrite is disabled.

## Settings

The existing V3-compatible defaults and config keys are retained. Before/after duration, merge gap, track tolerance, output folder and checkboxes are saved automatically. Text entry is saved after a short pause, avoiding a config-file write for every keystroke. Pending changes are also saved when the user switches away from the page.

## Combined Highlights

The extra three visible plan rows are used for individual clip review. They are not reserved for Combined Highlights; that workflow will have its own controls and page area when migrated.

## Validation

Windows CI compiles the application and runs its unit/Qt tests, including checks for automatic settings persistence and quiet console-mode clip generation. A real Falcon recording and local FFmpeg run are still required before production acceptance.

V3.0.3 remains unchanged as the stable production fallback.
