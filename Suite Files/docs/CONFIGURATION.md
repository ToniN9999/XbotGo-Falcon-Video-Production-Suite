# V5.0.0 – Configuration Reference

The application stores user-specific preferences in football_suite_config.json beside Football Match Production Suite.bat. The file is created on first launch and updated automatically as settings change. It is intentionally excluded from the public repository because it can contain machine-specific paths.

## Safe handling

- Close the application before manually editing or restoring the configuration file.
- Back up the file before upgrading or changing configuration by hand.
- Do not share the file publicly without checking it for private paths.
- Prefer changing settings through the application UI; invalid values may be replaced or normalised when loaded.

## Main configuration sections

The configuration schema is versioned and migrated by the application. Current schema version is 4.

| Section | Purpose |
|---|---|
| ui_theme | Light/Dark application appearance |
| preview | Always Full Screen and Mini Player Pop Out preview preferences |
| recording_destination | Default recording destination |
| download | Camera discovery look-back and sidecar download preferences |
| download_gui | Camera Download destination, search days, preferred IP, rescan and language preferences |
| highlights | Individual clip timing, marker types, track validation, output folder, overwrite and clip encoding |
| combined_highlights | Home/Away graphics profiles, music, transitions, audio, bitrate, thumbnail and optional GPU encoding |
| full_match | Source recording, Home/Away Full Match Intro profiles, export mode, bitrate, audio and thumbnail settings |
| workflow | Home/Away venue and existing follow-on preference |
| thumbnail | Last-used Thumbnail Frame Picker frame time |

## Graphics profiles

General settings store Home/Away Highlight Intro, Squad Intro and Outro paths under combined_highlights.profiles. The separate Full Match Intro paths are stored under full_match.profiles. The Full Match composition uses Full Match Intro → Squad Intro → source recording → Outro.

## Highlights settings

The highlights section controls the seconds before and after marker events, merge gap, accepted marker types, inclusion of start markers, track-file requirement, track matching tolerance, output folder, overwrite behaviour and individual clip encoding.

## Combined Highlights settings

The combined_highlights section controls Home/Away profile graphics, optional background music, music volume/fade, original clip audio, transition type/duration, output bitrate, thumbnail time, cleanup preference and optional GPU encoding.

## Full Match settings

The full_match section controls the selected source recording, per-venue Full Match Intro, export mode, target bitrate, audio mode/music and thumbnail time. Squad Intro and Outro are shared with the General profiles.

## Configuration migration

ConfigManager applies defaults recursively while preserving unknown legacy keys and migrates older graphics-profile layouts to the current separate Highlight and Full Match intro structure. When an older schema is migrated, the application creates a timestamped backup before writing the migrated configuration.

Do not change schema_version manually. If configuration becomes invalid, close the application and restore a known-good backup.
