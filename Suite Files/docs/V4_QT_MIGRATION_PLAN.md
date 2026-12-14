# V4 PySide6 migration plan

## Objective

Replace the V4 Tkinter user interface with a native PySide6 (Qt) desktop interface while preserving existing production behaviour. This is an interface and application-architecture migration, not a rewrite of the video-production engine.

## Non-negotiable compatibility requirements

The Qt application must preserve the current behaviour and output of:
- Falcon camera discovery, connection and recording downloads, including reconnect/cancel behaviour.
- Recording selection, match naming, output folder rules and session-only selections.
- Falcon marker and track sidecar parsing, marker-to-track matching, marker editing, preview and restoration of original markers.
- Individual highlight clip planning and generation, including pre/post-roll, marker merging, overwrite handling and cancellation.
- Combined Highlights assembly, intro/outro, transitions, music/original audio options, thumbnail generation, cleanup options, export settings and NVENC selection/fallback.
- Full Match export, including source selection, intro/outro, audio settings, YouTube Optimised/Original Quality modes, bitrate/CRF/preset, GPU encoding and cancellation.
- Match Workflow sequencing, including optional automatic Full Match after Combined Highlights.
- Thumbnail Frame Picker, Settings, Logs, progress, elapsed/remaining estimates and output review.
- Existing config compatibility, saved preferences, and session-only match selections/output names.

No processing algorithm, FFmpeg argument construction, output naming rule or workflow order should be changed merely to accommodate Qt.

## Existing implementation inventory

The current main GUI is `Suite Files/football_suite.py`. It is a large Tkinter application and includes orchestration for several workflows as well as widget construction and UI callbacks.

Existing processing/support modules include:
- `falcon_sync.py` — Falcon camera discovery/download support.
- `falcon_highlights.py` — marker/track parsing and individual highlight clip generation.
- `falcon_combined_export.py` — Combined Highlights export.
- `falcon_full_match_export.py` — Full Match export.
- `falcon_gui.py` — existing supporting GUI code.
- `falcon_i18n.py` — localisation support.

Existing tests cover Combined NVENC, download notices/reconnect, export cancellation, Falcon discovery, marker editor and Match Workflow behaviour. These tests must remain in place and be run as part of the migration.

## Target architecture

Keep the processing modules above as the production engine. Introduce a UI-independent application/service layer that owns orchestration and exposes operations/signals for the UI. The PySide6 UI must call that layer rather than duplicate processing logic.

Suggested structure:
- `app/` — application bootstrap, configuration and service/controller layer.
- `ui/` — PySide6 main window, sidebar, reusable cards, dialogs and page widgets.
- `ui/pages/` — Match Workflow, Camera Download, Highlight Generation, Full Match Generation, Thumbnail Frame Picker, Settings, Logs and Info & Help.
- Existing `falcon_*.py` processing modules remain the underlying engine until there is a demonstrated reason to change them.

Long-running downloads, probing and exports must run outside the Qt GUI thread using QThread/QThreadPool workers. Worker signals must report progress, status, completion and errors back to the UI. Cancellation must signal the existing cancellation mechanisms and must not abruptly terminate a worker thread.

## Visual design direction

Use the supplied modern dashboard reference as the target:
- Fixed dark navy sidebar with clear section labels, icons and a rounded active item.
- Light neutral main workspace, with white cards, restrained borders, rounded corners and consistent spacing.
- Clear page title/subtitle hierarchy.
- Modern, consistent controls and progress displays.
- Dashboard cards for production actions and status, without removing detailed controls from the individual production pages.
- Light and dark themes, both designed deliberately rather than relying on default Qt styling.

## Phased implementation and acceptance gates

### Phase 1 — baseline and service extraction
- Record current workflow entry points, configuration keys, output path rules and FFmpeg/export options.
- Extract orchestration from Tkinter callbacks into UI-independent services without changing algorithms.
- Run existing tests and add regression tests around extracted service boundaries.
- Keep the Tkinter application runnable during this phase.

Acceptance: existing tests pass; service calls produce the same arguments, paths and results as the previous implementation.

### Phase 2 — Qt application shell
- Add PySide6 dependency and a separate Qt entry point.
- Implement the main window, sidebar-only navigation, page host, theme system and reusable card/control styles.
- Create a Match Workflow dashboard using the supplied reference as the visual target.

Acceptance: Qt app launches; sidebar navigation, resizing, theme switching and page layout work. No claims of production workflow support until the service layer is connected.

### Phase 3 — workflow integration
- Connect Match Workflow and Camera Download first.
- Connect marker review/editor and Highlight Generation.
- Connect Combined Highlights and Full Match exports.
- Connect Thumbnail Frame Picker, Settings, Logs and Info & Help.
- Preserve progress, cancellation, status and error handling.

Acceptance: each workflow is tested against known recordings and compared with V3.0.3 outputs/settings.

### Phase 4 — release validation
- Run the full existing test suite and new Qt tests.
- Perform Windows GUI testing at normal and high-DPI display scaling.
- Perform a complete real-match run: download, marker review/edit, individual clips, Combined Highlights, Full Match, thumbnails and output review.
- Confirm NVENC and software fallback behaviour on supported hardware.
- Only then mark the Qt version as a usable V4 preview.

## Release safety

- V3.0.3 on `main` remains the stable release.
- All ongoing V4 work continues on `release/v4-preview`.
- Keep the existing Tkinter entry point available until the Qt implementation passes the end-to-end acceptance tests.
- Do not replace the default launcher or claim feature parity until the release validation gate is passed.
- Keep user configuration and media files outside source-controlled application code. Back up or migrate configuration deliberately; do not silently overwrite the user's V3 configuration.

## Current status

V4.1.1 implements the refined PySide6 shell and a guarded single-process hand-off to the legacy Tkinter workspace. The Qt pages are not yet feature-complete; direct workflow integration, automated regression coverage for the Qt shell, and Windows end-to-end validation remain outstanding.


## V4.1.1 shell refinement

- Product identity is **XbotGO Football Match Production Suite**; avoid camera-specific branding in the application name.
- The current hardware validation target is XbotGo Falcon. Cameleon support is a future compatibility goal only and remains unverified.
- The Qt shell has a dedicated About page, consistent sidebar item heights, corrected transparent sidebar label backgrounds for Light mode, and no duplicate persistent version/footer labels.
- Transitional production actions share one tracked Tkinter process launched by the current Qt window. Repeated clicks do not start more copies. This is a temporary hand-off, not native Qt integration or a system-wide single-instance guarantee.
- Next engineering milestone: extract Match Workflow orchestration behind a UI-independent service boundary, then connect it to Qt without changing production algorithms or FFmpeg arguments.
