# Developer and Architecture Notes

**Current stable baseline: V5.0.0 native Qt application. Active development: V5.1.7 on `v5-development`.**

This document describes the current V5 codebase. Older V2–V4 implementation notes are retained in the changelog and historical documentation; they are not current setup instructions.

## Application architecture

- `main.py` is the native Qt application entry point.
- `football_suite_qt.py` builds the PySide6 application shell, sidebar navigation, page containers, theme and native Qt presentation.
- `football_suite.py` contains the existing production-page implementation and service integration used by the Qt shell.
- `falcon_gui.py` provides the Camera Download interface.
- `falcon_sync.py` contains Falcon discovery, recording enumeration and download logic.
- `falcon_highlights.py` contains marker parsing, clip planning and individual clip generation.
- `falcon_combined_export.py` contains the Combined Highlights export pipeline.
- `falcon_full_match_export.py` contains the Full Match export pipeline.
- `xbotgo/` contains application package metadata and shared package code.
- `tests/` contains automated tests, including service and Qt smoke tests.
- `docs/` contains user and developer documentation.
- `tools/` contains runtime setup assets; FFmpeg binaries are installed locally and are not committed.

The Qt shell and production logic should remain separated. New workflow UI should coordinate existing services rather than copy camera, marker, clip or export implementations into the interface layer.

## V5.1.1 Match Workflow development

The agreed starting design is **Guided Match Workflow (Option B)**:

- Vertical stage list on the left, with the selected stage's working panel on the right.
- Existing standalone Camera Download, Highlight Generation and Full Match Generation pages remain available.
- The workflow orchestrates existing production services; it must not fork or duplicate their processing logic.
- Use the existing background-task infrastructure for long-running operations. Keep UI interaction responsive and provide progress, cancellation and clear failure states.
- Failure recovery remains manual: stop/report the failed stage and let the user decide whether to retry.
- Combined Highlights remains a deliberate user action in the agreed default design.

### Independent workflow preferences

1. Camera recording: automatically select the latest recording stored on the Falcon, or let the user choose from all camera recordings. “Latest” refers to the camera's recording list, not the newest local PC file.
2. Highlight creation: generate clips directly from markers, or review proposed highlights before generation.
3. Highlight review layout: individual review or list review. Both modes provide preview, accept, delete and adjust actions.
4. Combined Highlights: ask before creating, or automatically create.
5. Full Match: automatically create after the Highlights stage, or leave as a separate manual action.

These preferences are independent; changing one must not silently change another. The exact defaults and persisted configuration keys will be set in implementation and covered by tests.

## Implementation constraints

- Preserve the existing Camera Download, Highlight Generation, Combined Highlights and Full Match pipelines.
- Keep the Full Match segment order: Full Match Intro → Squad Intro → source recording → Outro.
- Keep Highlight Intro separate from Full Match Intro.
- Retain Falcon MP4 sidecar requirements for marker-based processing.
- Reuse the established task manager, logging, FFmpeg resolution, cancellation and output validation paths.
- Keep match/session selections transient where the existing application intentionally does not persist them.
- Do not commit `football_suite_config.json`, recordings, Falcon sidecars, exports, logs or downloaded FFmpeg binaries.
- Keep new UI and workflow orchestration testable without a full camera download or long video export.

## Versioning and release discipline

- Work on `v5-development`; do not develop directly on `main`.
- `main` is the stable release line.
- Group related changes into a single release change set, but never add a post-handover correction under an already-issued version. Increment the patch revision for each new handed-over change set, even when the change is a small correction.
- Update application version metadata, `Suite Files/VERSION.txt`, launcher, changelog and README together for each release.
- Preserve export engines, encoding settings and output behaviour unless a change is explicitly agreed.
- Run the relevant unit, compile and Qt smoke tests before handover. Record any Windows/Falcon/export checks that have not been performed; do not imply they passed.

## Documentation policy

Keep one root `README.md` as the repository entry point. Maintain the focused installation, user, configuration and troubleshooting guides under `docs/`, plus this developer reference and the changelog. Avoid duplicate release-specific README files; put release details in `Changelogs/CHANGELOG.md`.
