# XbotGO Football Match Production Suite — V4.5.1

V4.5.1 fixes preview playback, improves Highlight Generation controls, reorganises Settings and Match Workflow, and cleans up export completion reporting.

## V4.5.1 changes

- Selected clip playback now starts automatically, including when switching between clips from the same source recording.
- Added optional automatic fullscreen playback.
- Added Home/Away controls directly to Highlight Generation.
- Reorganised Settings into General and Highlights tabs, with separate Highlight Intro, Squad Intro, Full Match Intro and Outro profiles for Home and Away.
- Reorganised Match Workflow milestones into two columns and standardised multi-word button labels.
- Redirected Python stdout/stderr to the application log; FFmpeg/FFprobe output remains captured by the export workers.
- Corrected Combined Highlights completion dialog line breaks.

## Production workflow

1. Choose the match venue (**Home** or **Away**) on Match Workflow. This is a match-level selection saved in the suite configuration.
2. Select the Falcon MP4 on Highlight Generation.
3. Load and validate the matching .mark and .track sidecars.
4. Edit markers if necessary and preview the individual clip plan.
5. Generate individual highlight clips.
6. Select **Create Combined Highlights** to join the individual clips with the chosen Home/Away Match Intro, Squad Intro and Outro profile.

Combined Highlights is a button on Highlight Generation. It does not add a separate navigation page.

## Embedded preview

The right-hand panel on Highlight Generation is now an embedded player for the selected planned clip. It provides play/pause, a timeline and a full-screen view. Playback uses Qt Multimedia. The ability to decode the Falcon recording locally depends on the installed Qt Multimedia backend and Windows codecs; a real Falcon HEVC file must be checked on the target PC.

## Home and Away profiles

The active venue is selected once on Match Workflow and reused by Combined Highlights. Settings contains separate asset paths for each venue:

- Match Intro
- Squad Intro
- Outro

The selected profile is used in that order around the generated highlight clips. Existing shared intro/outro paths from earlier configurations are imported as a fallback when loading the settings for the first time. After editing and saving the new profiles, the old shared paths are cleared.

## Combined export settings

Combined Highlights reuses the existing falcon_combined_export.py timeline renderer. Settings contains the export options for:

- Transition type and duration.
- Background music, volume and fade.
- Original highlight audio.
- Target H.264 bitrate and optional NVIDIA NVENC encoding.
- Thumbnail capture time.
- Optional deletion of individual clips after a successful combined export.

These settings are automatically saved. Pending changes are flushed when leaving Settings.

The Combined Highlights service resolves the bundled FFmpeg and FFprobe executables, runs the export as a cancellable background task, reports progress to the application and prevents separate FFmpeg console windows from appearing.

## Clip selection safety

The combined exporter does not simply combine every MP4 in the Highlights Clips folder. It reads the manifest created for the selected source MP4 and includes only completed clips recorded in that manifest, verifies that the manifest belongs to the selected source, and checks that the clip files are inside the configured output folder. This prevents clips from another match being mixed into the combined export.

The output MP4 is saved in the match folder when the source recording is inside Raw Files, using the name 'Highlights - [source recording name].mp4'. A JPG thumbnail is saved alongside it.

## Settings and interface

- Individual clip-generation options and Combined Highlights options are in Settings rather than taking space on the production page.
- The Highlight Generation production page retains the eight-row planned-clips table and its internal scrollbar.
- The preview panel replaces the old Clip Settings panel.
- Checkbox indicators have stronger contrast in Light and Dark themes.
- The existing Home/Away selection is saved in the shared workflow configuration for reuse by future export stages.

## Validation

Windows CI completed Python compilation and **97 unit/Qt tests** successfully on two independent Windows jobs. Tests include manifest filtering, venue-specific asset selection, automatic settings persistence, Home/Away selection and the existing camera/highlight workflows.

Automated tests do not replace local acceptance testing. In particular, the embedded preview needs testing with the target PC's Falcon HEVC recordings, and Combined Highlights needs a real FFmpeg render using the user's configured intros, outro and audio choices.

V3.0.3 and the production branch remain unchanged as the stable fallback.
