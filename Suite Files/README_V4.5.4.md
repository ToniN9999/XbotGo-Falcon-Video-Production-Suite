# XbotGO Football Match Production Suite — V4.5.4

V4.5.4 is a maintenance revision of Highlight Generation, Combined Highlights and the preview/progress experience. It remains on the V4.5.x line; V4.6 is reserved for the start of native Full Match tab implementation.

## Changes

- Save the Video Preview options in `football_suite_config.json`. Always Play Full Screen and Mini Player Pop Out are restored when Highlight Generation is opened and remain mutually exclusive.
- Normalise the cyan hue and saturation in the top wordmark and bottom sidebar logo so the two displayed marks share one XbotGO brand colour, retaining brightness and shading.
- Show separate remaining-time estimates for the active stage and complete workflow.
- Keep overall ETA based on weighted progress and elapsed time for the complete operation.
- Keep current-stage ETA based on the current clip's own elapsed time/progress, or the active Combined Export phase's elapsed time/progress.

## Preview preferences

A new `preview` configuration section stores:

- `always_fullscreen`
- `mini_player_pop_out`

The setting is saved whenever either checkbox changes. The options cannot both be active. Existing V4 configuration files receive defaults automatically when loaded; there is no schema-version change required.

## Logo colour consistency

The original logo artwork files are retained. The application applies a shared cyan hue/saturation to the cyan pixels when displaying the top XbotGO wordmark and bottom full logo. Original pixel brightness/alpha is preserved so shadows, highlights and anti-aliasing remain intact.

## Progress timing

The top progress row reports the active stage's elapsed and remaining time. During individual clip generation, this is estimated from the current clip's progress and clip-specific elapsed time. During Combined Export, it uses the time and progress of the current export phase.

The lower progress row reports elapsed time and remaining time for the complete operation, using the weighted overall progress fraction. Finishing the individual clip-generation stage therefore no longer causes the overall remaining estimate to reach zero prematurely.

## Validation

**Windows CI passed:** Python compilation succeeded and all **109 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1. Tests cover preview preference persistence across configuration reload, logo cyan normalisation, separate current-stage/overall ETA estimates, the Combined Export phase estimate and the existing V4.5.x regression suite.

Manual acceptance on the target PC is still required for the actual Falcon recording, Mini Player playback/marker editing, and a real Combined Highlights export.

V3.0.3 on `main` remains unchanged as the stable production fallback. V4.6 remains reserved for Full Match tab development.
