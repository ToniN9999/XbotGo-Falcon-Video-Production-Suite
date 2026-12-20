# XbotGO Football Match Production Suite — V4.6.1

V4.6.1 refines the native Full Match and Highlight Generation interfaces before local acceptance testing. The existing V4.6 Full Match export engine is retained.

## Shared Match Name and output destinations

Highlight Generation and Full Match Generation now share one **Match Name** value. Editing it on either page immediately updates the other page and stores the value in `workflow.match_name`.

The output names are:

- Combined Highlights: `Highlights - {Match Name}.mp4`
- Combined Highlights thumbnail: `Highlights - {Match Name}.jpg`
- Full Match: `Full Match - {Match Name}.mp4`
- Full Match thumbnail: `Full Match - {Match Name}.jpg`

Outputs are saved in the match folder. When the source recording is inside a `Raw Files` subfolder, the output is placed one folder above it. Invalid Windows filename characters are sanitised. If no Match Name has been entered, the source recording filename (without extension) is used as the default.

Each Destination card previews the MP4, JPG and destination folder before export. The previous separate Full Match output Browse control has been removed.

## Highlight Generation layout

The Source Recording and Destination cards now sit above Planned Clips and Video Preview. The two rows use matching 60/40 column proportions, and the top cards use matching heights. The Destination card contains the shared Match Name field.

## Full Match layout and validation

Full Match uses the same Source Recording/Destination arrangement and shared Match Name. The output path is derived automatically; there is no separate output file picker.

The source action is renamed **Validate Source**. It:

1. Uses FFprobe to inspect the selected Falcon MP4 (duration, resolution, frame rate, codec and audio stream).
2. Checks the selected Home/Away graphics configured on General, including their file paths and readable durations.
3. Validates the Full Match audio mode, background music file, thumbnail capture time and configured bitrate.
4. Enables Generate Full Match only when validation succeeds.

Validation does not render video, write an output file or modify the source recording.

## Shared graphics settings

General is the single source of Home/Away **Highlight Intro**, **Squad Intro** and **Outro** paths for both Combined Highlights and Full Match.

The Full Match Settings tab now contains only its export/audio options: quality mode, bitrate, graphics encoding preset/CRF, audio source, background music, volume and thumbnail capture time. Duplicate Full Match graphics controls have been removed.

Configuration schema 3 migrates old V4.6 Full Match graphics into the General profile only when the equivalent General path is blank. Existing General paths take precedence. The obsolete duplicate Full Match graphics section and saved output path are removed during migration.

## Theme and headings

- Settings tabs use the lighter blue accent in Dark mode.
- Settings tabs use white backgrounds in Light mode.
- Larger page, section and card headings consistently use Title Case.

## Validation

**Windows CI passed:** Python compilation succeeded and all **136 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1.

The suite covers output naming and sanitisation, cross-page Match Name synchronisation, Home/Away graphics reuse, schema 3 migration, paired destination layouts, settings tab themes and heading case, plus the Full Match and V4.5.x regression tests.

[View the successful Windows test run](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/50313785609)

Real Falcon HEVC/NVENC export still requires acceptance on the target PC. V3.0.3 remains the stable production fallback until real match exports pass.
