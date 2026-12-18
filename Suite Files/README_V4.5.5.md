# XbotGO Football Match Production Suite — V4.5.5

V4.5.5 is a maintenance revision of the V4.5 Highlight Generation and Combined Highlights workflow. It does not begin V4.6 Full Match development.

## Changes

### Logo colour consistency

The top wordmark and bottom sidebar logo now use the same exact XbotGO cyan RGB value for cyan artwork pixels. The application applies the colour correction while rendering the existing assets; original source files are not overwritten and transparency is retained.

### Progress timing

Both progress rows display elapsed and remaining fields from the moment the page opens.

- The top row reports the current stage (individual clip or Combined Export).
- The lower row reports the complete workflow.
- Final-render remaining time is calculated from a smoothed recent progress rate.
- During the final Combined Export stage, the complete-workflow remaining estimate follows the final renderer's remaining estimate, rather than extrapolating from the preceding individual clip-generation phase.
- The top/current-stage progress row resets when Combined Export begins.

### Combined Highlights planned clip list

Clicking **Create Combined Highlights** now starts an asynchronous preflight:

1. Load and validate the selected recording's Falcon marker and track sidecars.
2. Calculate the expected clip plan using the current clip settings.
3. Populate the Planned Highlight Clips table.
4. Reuse that prepared marker review and plan for the export operation.
5. Generate missing clips, verify the full expected set and then export Combined Highlights.

The planned table is visible before video generation/export begins. Marker loading and clip planning are not repeated when the main workflow starts.

## Configuration

No configuration schema change is required. The V4.5.4 `preview` preferences remain in place and continue to be saved/restored.

## Validation

**Windows CI passed:** Python compilation succeeded and all **112 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1.

New tests cover exact logo cyan matching, initial elapsed/remaining labels, preflight plan generation/reuse, the UI table-population hand-off and smoothed final-render ETA, alongside the existing V4.5.x regression suite.

Manual acceptance remains necessary for actual Falcon HEVC playback, Mini Player operation and a real Combined Highlights export on the target PC.

Manual acceptance remains necessary for actual Falcon HEVC playback, mini-player operation and a real Combined Highlights export on the target PC.

V3.0.3 on `main` remains the stable production fallback. V4.6 remains reserved for Full Match tab development.
