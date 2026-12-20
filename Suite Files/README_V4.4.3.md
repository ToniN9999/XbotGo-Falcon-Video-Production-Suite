# XbotGO Football Match Production Suite — V4.4.3

V4.4.3 makes a small layout refinement to the native Qt Highlight Generation page.

## Changes in V4.4.3

- Reduces the planned highlight clips table from ten to **eight visible rows**. Additional clips scroll inside the table.
- Restores the page-level vertical scrollbar to Always Off on the Highlight Generation page; the eight-row layout is sized to fit the desktop workspace.
- Tightens the vertical spacing between the Output folder label and its path field without changing spacing between the other settings.
- Keeps the V4.4.2 shared button sizing, automatic settings persistence and quiet GUI clip-generation output.

## Highlight Generation workflow

1. Select a Falcon MP4.
2. Load and validate its .mark and .track sidecars.
3. Review/edit markers and preview the plan.
4. Generate individual highlight clips. The log viewer receives the engine's progress and clip messages.

Completed clips are retained and skipped on a subsequent run if Overwrite is disabled.

## Settings

Before/after duration, merge gap, track tolerance, output folder and checkboxes are saved automatically. Text entry is saved after a short pause, avoiding a config-file write for every keystroke. Pending changes are also saved when the user switches away from the page.

## Combined Highlights

The eight visible plan rows are for individual clip review. They are not reserved for Combined Highlights; that workflow will have its own controls and page area when migrated.

## Validation

Windows CI compiles the application and runs its unit/Qt tests, including checks for the eight-row layout, output-folder spacing, automatic settings persistence and quiet console-mode clip generation. A real Falcon recording and local FFmpeg run are still required before production acceptance.

V3.0.3 remains unchanged as the stable production fallback.
