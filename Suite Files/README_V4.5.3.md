# XbotGO Football Match Production Suite — V4.5.3

V4.5.3 is a maintenance revision of Highlight Generation, Combined Highlights and the Match Workflow dashboard. It remains on the V4.5.x line; V4.6 is reserved for the start of Full Match tab implementation.

## Changes

- Match Workflow migration items now use the same explicit top alignment and vertical spacing in both columns.
- The Mini Player window inherits the active application Light/Dark background colour.
- Mini Player clip playback stops at the selected clip's planned end. Its slider and time display continue to show the full source recording and absolute source time.
- Manually dragging the Mini Player timeline switches to unrestricted source playback, allowing the user to locate and review other moments while editing markers.
- Combined Export remaining time is estimated from the active export stage. The overall elapsed timer still measures the complete operation, including individual clip generation.
- Regression tests cover the two migration columns, Mini Player theme and clip boundary, and active-stage ETA.

## Mini Player behaviour

When Mini Player Pop Out is selected, Play Selected Clip opens the pop-out at the selected clip's start. Playback stops at the selected clip's end instead of running through the remainder of the match. The timeline still spans the complete source recording and shows absolute source time.

Dragging the timeline intentionally disables the selected-clip boundary and allows playback to continue through the source recording. This is intended for locating another marker or reviewing a new point in the match. Selecting another planned clip starts a new bounded preview.

The window background follows the current application theme. Play/pause, seeking, mute and volume continue to use the same media player and audio output as the embedded preview.

## Combined Export timing

The progress bars retain separate stage and overall percentages. Overall elapsed time continues across the complete operation. Remaining time for Combined Export is now estimated using the time spent and progress made during the export phase itself, rather than extrapolating from the earlier individual clip-generation stage.

## Camera Download performance context

The current reported Falcon video-download throughput is approximately **45–60 MB/s** following XbotGo's recent speed improvements. This is a user-observed result, not a guaranteed throughput target; actual speed depends on the camera, network link and storage conditions.

## Logo artwork

The top wordmark and bottom full logo artwork were not changed in V4.5.3. Their GO lettering colours remain to be harmonised in a separate artwork update.

## Validation

**Windows CI passed:** Python compilation succeeded and all **107 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1. This includes the migration-column layout, Mini Player theme and selected-clip boundary, Combined Export phase-specific ETA, configuration migration and automatic clip-completion tests.

This is automated validation using isolated fixtures; it is not a substitute for testing on the target PC. Manual acceptance is still required for actual Falcon HEVC playback, Mini Player behaviour with the user's recording, real Combined Highlights export timing and the normal Windows launcher.

V3.0.3 on `main` remains unchanged as the stable production fallback.
