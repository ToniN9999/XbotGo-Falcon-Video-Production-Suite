# XbotGO Football Match Production Suite

This is the application module directory for **XbotGO Football Match Production Suite V4.1.2**. V3.0.3 remains the stable production baseline on `main`. For user instructions and quick start, see the [main README](../README.md).

V4.1.2 refines the PySide6 sidebar with fixed-width navigation icons, adds the missing SUITE brand line and visible version number, styles the Light/Dark combo-box popup for readable options, and restores the ability to launch multiple legacy Tkinter workspaces when explicitly requested. Install its optional dependency with `python -m pip install -r requirements-qt.txt` from the application folder. The main launcher uses the Qt interface when PySide6 is installed and otherwise starts the existing Tkinter production interface.

**Migration status:** Qt is still a transitional interface, not full feature parity. Production actions still hand off to the legacy Tkinter workspace. Multiple workspaces can be launched explicitly during the migration. Camera downloads, marker review, clip generation, Combined Highlights and Full Match exports still execute in the established production application. The next migration phase is to connect those workflows directly to Qt. The production processing modules and video-generation behaviour remain unchanged.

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
