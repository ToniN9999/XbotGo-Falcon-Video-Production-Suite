# XbotGO Football Match Production Suite — V4.6.0

V4.6.0 introduces the native Qt Full Match Generation workflow. The design follows the existing Highlight Generation page, reusing the same card, button, icon, venue, spacing, progress and theme styles.

## Full Match Generation page

The native page provides:

- Falcon MP4 source selection and validation.
- Home/Away profile selection shared with Match Workflow.
- Source profile display including resolution, frame rate, codec, duration and audio availability.
- Output MP4 destination with a generated default name based on the source.
- Separate current-stage and overall progress, elapsed time and remaining time.
- Background source preflight and export tasks, Stop/cancellation and Logs reporting.
- Verified MP4 output and a companion JPG thumbnail.

The source recording cannot be selected as the output destination. Replacing an existing export requires confirmation. Changing the source, venue or Full Match Settings invalidates the previous preflight; the source must be validated again before export.

## Full Match Settings

A dedicated **Full Match** tab is added to Production Settings. It includes separate Home and Away settings for:

- Full Match Intro.
- Squad Intro.
- Outro.

Export options include:

- YouTube Optimised or Original Quality.
- Target H.264 bitrate for YouTube Optimised.
- Graphics encoding preset and CRF for Original Quality.
- No audio, original Falcon recording audio, or background music.
- Background music path and volume.
- JPG thumbnail capture time.

The active Home/Away selection is shared with Match Workflow and Highlight Generation.

## Export engine

The native service calls the existing `falcon_full_match_export.py` engine rather than introducing a second renderer. It retains the established processing paths:

- Original Quality prepares the short graphics to match the Falcon video and keeps the long source recording on a video stream-copy path.
- YouTube Optimised produces the H.264 output using the established segmented NVDEC/NVENC route when compatible, with the existing software/single-pass fallbacks.
- Hardware encoder selection and smoke tests, output timeline verification, Fast Start handling, JPG thumbnail generation and partial-file cleanup remain in the engine.
- Cancellation is passed into the existing FFmpeg/FFprobe process handling.

## Architecture and testability

The Full Match page, service, typed preflight/result models and tests are separate from camera download and Highlight Generation processing.

Service tests use synthetic files and a fake probe/export engine. Qt tests verify the page styles, control dimensions, Home/Away selection, Settings persistence and SuiteWindow navigation. Full production video export is not required to run these unit/Qt tests.

## Validation

**Windows CI passed:** Python compilation succeeded and all **128 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1.

The tests cover Full Match service preflight and export using synthetic media fixtures and a fake engine, source codec/audio validation, Home/Away profiles, output overwrite protection, page controls and styles, navigation registration, Settings persistence and preflight invalidation. The existing V4.5.x regression suite also passed.

Target-PC acceptance is still required for real Falcon HEVC recordings, Original Quality output, YouTube Optimised H.264 output, NVIDIA NVENC/NVDEC availability, each audio mode, graphics and the final MP4/JPG outputs.

V3.0.3 on `main` remains the stable production fallback until native V4 Full Match has passed real match-day acceptance testing. V4.7 Thumbnail Frame Picker and V4.8 Match Workflow remain future milestones.
