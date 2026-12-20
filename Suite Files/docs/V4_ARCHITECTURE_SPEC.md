# V4.2.0 Architecture Specification and Delivery Plan

**Design baseline:** V4.1.7  
**Design source commit:** \`2dd789a18836f976ce9216cfb5cc7ad7662509d6\`  
**Development branch:** \`development/v4-architecture\`  
**Stable production fallback:** V3.0.3 on \`main\`

## 1. Product and implementation decision

V4.2.0 starts a new Qt application architecture. It is not a gradual Tkinter-preservation exercise.

- V3.0.3 on \`main\` remains the user's production fallback while V4 is developed.
- V4 development is allowed to reorganise modules and remove Tkinter runtime dependencies when the equivalent Qt functionality is ready.
- V4.1.7 is the visual/branding baseline: keep the approved sidebar, XbotGO wordmark, full logo, Lucide icon catalogue and Light/Dark theme design.
- Reuse proven Falcon, marker, clip and FFmpeg engine code wherever its behaviour is sound. Do not rewrite a working FFmpeg pipeline merely to change its module name.
- The new application must never import Tkinter or launch \`football_suite.py\` / \`falcon_gui.py\`.
- Cameleon compatibility is not claimed or used as an acceptance requirement. Falcon is the only camera device currently available for real validation.

## 2. Architectural principles

1. **UI is a client of services.** Page classes collect input, display data and subscribe to task events. They do not contain production algorithms, filesystem orchestration or FFmpeg command construction.
2. **Services are framework-independent.** Application services and core models must not import PySide6, Tkinter or widgets.
3. **Engines are adapters behind stable boundaries.** Existing engine APIs are wrapped first. Changes to engine algorithms are isolated and regression-tested.
4. **One owner per concern.** ConfigManager owns user settings; MediaToolchain owns executable resolution; TaskManager owns task lifecycles; services own business rules.
5. **Long-running work never blocks the GUI.** Camera operations, media probing, thumbnail extraction and exports execute in background workers.
6. **Cancellation is cooperative and explicit.** Never kill a Python thread. Pass a cancellation event/token through the service into the engine, terminate child processes safely and clean temporary outputs.
7. **Typed contracts over shared dictionaries.** Convert legacy engine dictionaries into domain models at the adapter boundary.
8. **Tests follow dependency boundaries.** UI layout changes do not trigger camera or export-engine tests; engine changes run their focused suites plus relevant integration checks.

## 3. Proposed package structure

The structure below is the target, not a requirement to create one file for every trivial function.

\`\`\`text
Suite Files/
  main.py
  requirements.txt
  requirements-dev.txt
  xbotgo/
    __init__.py
    bootstrap.py
    application.py
    core/
      models.py
      events.py
      errors.py
      protocols.py
      cancellation.py
      results.py
    services/
      camera_service.py
      recording_service.py
      marker_service.py
      clip_service.py
      combined_export_service.py
      full_match_service.py
      thumbnail_service.py
      workflow_service.py
    engine/
      falcon_sync.py
      falcon_highlights.py
      falcon_combined_export.py
      falcon_full_match_export.py
    infrastructure/
      config_manager.py
      logging_manager.py
      media_toolchain.py
      process_manager.py
      filesystem.py
      hardware_capabilities.py
    workers/
      task_manager.py
      worker.py
      task_signals.py
    ui/
      main_window.py
      navigation.py
      theme_manager.py
      components/
        cards.py
        buttons.py
        progress.py
        dialogs.py
        status_widgets.py
      pages/
        camera_download/
        highlight_generation/
        full_match/
        match_workflow/
        thumbnail_picker/
        settings/
        logs/
        about/
    assets/
      branding/
      icons/
  tests/
    unit/
    services/
    engine/
    integration/
    ui/
  docs/
    ...
\`\`\`

The current \`falcon_*.py\` modules should be moved into the package as engine modules when their imports and tests are updated. If standalone CLI entry points are still useful, leave very small compatibility launchers that delegate to the package; do not keep a second GUI implementation.

## 4. Layer responsibilities and forbidden dependencies

### UI layer — \`xbotgo.ui\`

Owns:

- Main window, sidebar, page host and navigation.
- Reusable cards, inputs, buttons, tables, dialogs and progress widgets.
- Theme switching and visual states.
- Page-level validation messages.
- Presentation of task lifecycle events.

Must not:

- Build FFmpeg command lines.
- Parse Falcon \`.mark\` or \`.track\` data itself.
- Call \`falcon_sync\` directly.
- Read/write JSON configuration directly.
- Start its own raw threads or call \`subprocess.Popen\` for production operations.
- Decide workflow sequencing.

### Core layer — \`xbotgo.core\`

Framework-independent data and contracts. Suggested models:

- \`Recording\`: camera identifier, filename, date/time, size, duration, match metadata, remote path and local availability.
- \`CameraConnection\`: IP, verification status and device identity.
- \`MarkerEvent\`: marker ID, type and timestamp.
- \`TrackMatch\`: frame, FPS, track clock and match delta.
- \`ClipPlan\` / \`ClipJob\`: start/end/duration, merged marker IDs and output path.
- \`MediaProfile\`: codec, dimensions, FPS, duration, audio presence and pixel format.
- \`ExportRequest\`: source, target, validated settings and overwrite policy.
- \`ExportResult\`: output video, thumbnail, duration and verification metadata.
- \`TaskSnapshot\`: task ID, operation, state, progress, stage and timestamps.

Use dataclasses and enums where possible. Model objects must not contain Qt objects or Tk variables.

### Service layer — \`xbotgo.services\`

Owns application use cases and business rules:

- \`CameraService\`: discover Falcon, list dates/recordings, download MP4 and sidecars, reconnect decisions and download results.
- \`RecordingService\`: validate local files, probe duration/profile and resolve match-folder context.
- \`MarkerService\`: load sidecars, parse/match markers, save/remove edit overlays and build preview plans.
- \`ClipService\`: validate request and invoke clip generation.
- \`CombinedExportService\`: validate clips and export options, then invoke Combined Highlights engine.
- \`FullMatchService\`: validate Full Match source/settings and invoke Full Match engine.
- \`ThumbnailService\`: probe duration, preview a frame and save the JPG.
- \`WorkflowService\`: after dependencies are implemented, coordinate the complete clip → Combined Highlights → optional Full Match sequence.

Services should accept models, settings and an injected event/callback interface. They should return typed results or raise service-level errors. They must be callable without constructing QApplication.

### Engine layer — \`xbotgo.engine\`

Initially hosts the existing production engines with only the refactoring required to import and configure them cleanly:

- Falcon HTTP protocol/discovery/transfer.
- Marker/track parse and clip job/FFmpeg generation.
- Combined Highlights FFmpeg filter graph, transitions, audio, NVENC preflight/fallback and thumbnail.
- Full Match profile preparation, audio modes, NVDEC/NVENC/QSV/AMF selection, CPU fallback, timeline verification and thumbnail.

Do not combine the clip engine and Combined Highlights exporter into one module. They are distinct operations with separate settings, cancellation and failure modes.

### Infrastructure layer — \`xbotgo.infrastructure\`

- \`ConfigManager\`: schema validation, migrations, atomic save and default handling.
- \`LoggingManager\`: rotating local log, category/level handling and UI log subscription.
- \`MediaToolchain\`: one source of truth for ffmpeg/ffprobe/ffplay paths, versions and capability probes.
- \`ProcessManager\`: child process lifecycle/diagnostics if engine adapters need it.
- \`Filesystem\`: safe match-folder creation, output path rules, atomic file operations and space checks.
- \`HardwareCapabilities\`: explicit FFmpeg encoder/hardware preflight; never infer support only from GPU name.

## 5. Service contracts

These are proposed Python-level contracts. Names/types may be refined during implementation, but the semantics should remain stable.

\`\`\`python
class CameraService:
    def discover(self, options, cancel, report) -> CameraConnection: ...
    def list_recordings(self, connection, options, cancel, report) -> list[Recording]: ...
    def download(self, connection, recordings, destination, cancel, report) -> DownloadResult: ...

class MarkerService:
    def load(self, recording, settings) -> MarkerSet: ...
    def preview(self, recording, marker_set, settings) -> ClipPlan: ...
    def save_edits(self, recording, marker_set) -> Path: ...
    def restore_original(self, recording) -> MarkerSet: ...

class ClipService:
    def generate(self, recording, marker_set, settings, cancel, report) -> ClipGenerationResult: ...

class CombinedExportService:
    def export(self, request, cancel, report) -> ExportResult: ...

class FullMatchService:
    def export(self, request, cancel, report) -> ExportResult: ...

class ThumbnailService:
    def preview(self, recording, timestamp, cancel) -> ThumbnailPreview: ...
    def save(self, recording, timestamp, destination, cancel) -> Path: ...

class WorkflowService:
    def run(self, request, cancel, report) -> WorkflowResult: ...
\`\`\`

\`report\` is an application-level event sink (progress, stage, log, warning). Engine callback signatures are translated in adapters. It must not expose Qt signals or widget references to services.

The WorkflowService runs only after Camera, Clip, Combined and Full Match services have their own passing tests. It calls the already-tested service methods in sequence; it must not reimplement them.

## 6. Task execution and cancellation

Use a central TaskManager backed by \`QThreadPool\` / \`QRunnable\` and a per-task cancellation token backed by \`threading.Event\`.

Each task has:

- Unique task ID and operation type.
- States: queued, running, cancelling, succeeded, failed, cancelled.
- Start/finish timestamps.
- Current stage and progress (indeterminate when no reliable percentage exists).
- Structured logs/warnings.
- A typed success result or failure.

Worker signals should carry data only:

- \`started(task_id)\`
- \`progress(task_id, fraction, stage, message, elapsed, remaining)\`
- \`log(task_id, level, message)\`
- \`succeeded(task_id, result)\`
- \`failed(task_id, error)\`
- \`cancelled(task_id)\`
- \`finished(task_id)\`

The Qt main thread is the only place that mutates widgets. Workers never call widget methods. UI pages subscribe to task IDs and can continue displaying task progress when the user navigates between pages.

Cancellation sequence:

1. UI requests cancellation.
2. TaskManager marks task as cancelling and sets the cancellation token.
3. Service passes it into existing engine cancellation APIs.
4. Engine stops child FFmpeg/network operations using existing cooperative checks.
5. Engine removes incomplete outputs and closes resources.
6. Worker reports cancelled/failed/succeeded exactly once.
7. TaskManager releases the task and re-enables the relevant controls.

Do not use \`QThread.terminate()\`, Python thread termination or immediate app exit while child processes are running.

Define concurrency rules: allow multiple independent read-only probes if safe; prevent two writers from targeting the same output; prevent concurrent camera downloads to the same file; prevent the same recording/export target from being processed by conflicting tasks.

## 7. Configuration, output paths and toolchain

- Keep \`football_suite_config.json\` beside the launcher for initial V4 migration.
- Add a \`schema_version\`; write versioned migrations with backups and tests.
- Preserve current keys and semantics listed in \`V4_DATA_CONFIGURATION_SPEC.md\`.
- Keep session-only selections/progress out of persistent config.
- Use a single ConfigManager. No module-global config path.
- Centralise match-root, clips-folder and output-name resolution.
- Centralise FFmpeg executable resolution; prefer bundled tools, log their versions and use the same tools for camera-side media previews, clips, Combined Highlights and Full Match.
- Keep the FFmpeg installer and its pinned build/license behaviour. Do not commit binaries.
- Keep source paths and personal configuration out of CI artifacts and public logs.

## 8. Testing strategy: test the changed boundary, not the whole application every time

Use the existing \`unittest\` style as the initial test framework to avoid a framework migration at the same time as the GUI rewrite. The test runner should discover the complete suite. New tests should be grouped by package.

### Test layers

| Layer | Purpose | Dependencies |
|---|---|---|
| Unit | Pure path/config/validation/marker/command calculations | No Qt, no network, no FFmpeg |
| Service | Use-case rules and output/result mapping | Fake engine adapters, temporary files |
| Engine regression | Existing Falcon and FFmpeg behaviours | Mocks/fakes for deterministic tests |
| Media integration | Real FFmpeg probe/short test clip/output verification | Installed pinned FFmpeg, generated tiny fixtures |
| UI | Page creation, signals, input validation, navigation and progress rendering | PySide6 offscreen; no camera or export |
| Hardware acceptance | Real camera and 4K/NVENC paths | User's Windows PC, Falcon and bundled FFmpeg |

### Targeted test selection

- Icon, layout or theme change: UI tests only.
- Config form or migration change: ConfigManager unit tests + affected page tests.
- Camera service change: camera service tests + discovery/download engine tests.
- Marker calculations/editing: marker unit/service tests + marker engine tests.
- Clip generation: clip tests + FFmpeg engine regression tests.
- Combined export: Combined exporter tests + short media integration test.
- Full Match: Full Match tests + encoder/verification tests.
- Workflow sequencing: WorkflowService tests with fake sub-services, plus service contract tests.
- Release candidate: complete automated suite plus real Falcon and complete-match acceptance test.

A full production run remains mandatory before a production release, but not for every cosmetic change or unrelated service change.

### Current test baseline

The audited branch contains 61 tests across nine files. Preserve and port these into the new test layout. They are not all end-to-end tests: most use mocks, temporary files or pure functions. The repository has no GitHub Actions workflow at the audit baseline.

V4.2.0 should add:
- CI on Windows (and optionally Linux for pure/service tests).
- Automated syntax/import checks.
- Full unittest discovery.
- Offscreen Qt smoke tests.
- Clear separation of tests requiring FFmpeg and tests requiring a physical Falcon (the latter remain manual).

## 9. Development and release sequence

The order below is deliberately dependency-first so each milestone is independently testable.

### V4.2.0 — Architecture foundation

Deliver:

- New \`xbotgo\` package, entry point and bootstrap.
- Core data models, result/error types and event contracts.
- ConfigManager with legacy config reader/migration tests.
- LoggingManager.
- MediaToolchain and filesystem/path utilities.
- TaskManager, worker signals and cancellation token.
- New Qt shell built from the approved V4.1.7 visual assets.
- Test structure, CI and architecture documentation.

Acceptance:

- New application launches without importing Tkinter.
- Navigation/themes/branding work.
- Services can be constructed and tested without QApplication.
- TaskManager can run a fake long task, deliver progress and cancel safely.
- Config migration preserves existing user settings.
- No production workflow is claimed complete in this milestone.

### V4.3.0 — Camera Download

Deliver native Qt camera page plus CameraService, using existing Falcon protocol code. Test discovery/listing/download with fake transport and temporary files; then validate against the physical Falcon.

Acceptance: manual preferred IP, cached IP fallback, network discovery, date scan, listing, download resume, sidecars, reconnect, cancel and completion are verified.

### V4.4.0 — Highlight Generation and Combined Highlights

Deliver MarkerService, ClipService, CombinedExportService and the native pages. Keep marker editing non-destructive. Use sample MP4/sidecars for media integration tests and real downloaded Falcon recordings for acceptance.

Acceptance: marker/track match, preview, editing/save/restore, planned clip windows, clip generation, manifest cleanup, Combined transitions/audio/graphics/thumbnail, NVENC fallback and cancellation are verified.

### V4.5.0 — Full Match Generation

Deliver FullMatchService and native page with all existing settings and progress detail.

Acceptance: Original Quality and YouTube Optimised, None/Original/Background audio, intros/outro, JPG, CPU fallback, GPU selection, cancellation, final metadata/timeline verification and Fast Start are checked. At least one real 4K Falcon recording is exported on the target PC.

### V4.6.0 — Match Workflow

Now coordinate the completed Camera, Marker/Clip, Combined and Full Match services. Workflow should show stage state, output status, progress, cancellation, optional Full Match continuation and safe retry after failure.

Acceptance: full path from a selected/downloaded recording through clip generation, Combined Highlights, optional Full Match and output review works entirely in Qt. Workflow tests use fake services; final acceptance uses a real match.

### V4.7.0 — Remaining functionality and integration

Complete Thumbnail Frame Picker, all Settings pages, Logs, About/Help, application diagnostics, upgrade migration and remaining UX/accessibility refinements. Settings should be connected to typed config models, not each page writing JSON.

### V5.0.0 — Production release

- Full regression and integration suite.
- Windows clean installation and upgrade tests.
- Camera and full match production acceptance.
- Package/installer, shortcuts, version/resource metadata and log collection.
- Remove obsolete Tkinter application and UI dependencies from the active V4 distribution.
- Update installation and user documentation.

Version numbers are milestone labels; a release should be deferred if its acceptance gate is not met.

## 10. Branch and release controls

- \`main\`: V3.0.3 stable; do not modify during V4 development.
- \`release/v4-preview\`: approved V4.1.7 visual baseline and current preview; keep as reference until V4.2 foundation is ready.
- \`development/v4-architecture\`: this audit/specification branch.
- Feature branches: short-lived work branches from the development branch, merged only after focused tests and review.

No new V4 architecture implementation should be merged into \`main\` before V5.0.0 has passed acceptance and the user has explicitly agreed to the production cutover.

## 11. Explicit non-goals for V4.2.0

- Do not migrate every production workflow in the architecture-foundation milestone.
- Do not modify FFmpeg command behaviour or default quality settings just to refactor imports.
- Do not redesign the approved V4.1.7 branding or icon choices.
- Do not implement or claim Cameleon support.
- Do not add a database, cloud telemetry or remote account service.
- Do not preserve the old Tkinter UI as a runtime fallback. V3.0.3 is the user's fallback instead.
