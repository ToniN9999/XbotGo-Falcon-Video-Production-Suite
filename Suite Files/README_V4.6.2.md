# XbotGO Football Match Production Suite — V4.6.2

V4.6.2 corrects the Full Match graphics configuration and compacts the Highlight Generation and Full Match workspaces.

## Full Match Intro

Separate **Home Full Match Intro** and **Away Full Match Intro** fields have been restored in **Settings → Full Match**.

The General tab keeps separate Home/Away Highlight Intro fields. Its Squad Intro and Outro remain shared with Full Match.

The Full Match export sequence is:

1. Selected Home/Away Full Match Intro
2. Selected Home/Away Squad Intro from General
3. The complete Falcon source recording
4. Selected Home/Away Outro from General

The Highlight Intro is never substituted for the Full Match Intro.

## Configuration migration

Configuration schema is now version 4.

- Schema-1 and schema-2 Full Match Intro paths are migrated into their own Home/Away Full Match profile fields.
- For schema-3 V4.6.1 configurations, the migration reads the automatic `.pre-v3-*.bak` file created during the V4.6.1 upgrade and restores the original Full Match Intro paths where available.
- Where the V4.6.1 migration copied a Full Match Intro into a previously blank Highlight Intro field, schema 4 reverses that overwrite only when the backup confirms the original Highlight Intro was blank.
- Existing Home/Away General Highlight Intro, Squad Intro and Outro values are otherwise preserved.
- The obsolete Full Match `output_video` field remains retired; destinations continue to derive from the shared Match Name.

If the pre-schema-3 backup is unavailable, the restored Full Match Intro fields remain empty and can be configured in Settings → Full Match.

## Compact Source and Destination cards

Both production pages now use reduced card margins and spacing, closer to the V4.6.0 workspace proportions. The change is intended to keep Highlight Generation visible without unnecessary vertical scrolling.

Match Name now appears to the left of a shorter input field. The output preview uses aligned Video, Thumbnail and Folder rows with a dedicated colon column, so every value starts at the same position.

## Validation

V4.6.2 Windows CI validation is pending. The run covers Python compilation, schema-4 migration and backup recovery, Full Match graphics configuration and sequence, compact card dimensions, aligned Destination previews and the existing regression suite.

Real Falcon HEVC/NVENC export still requires acceptance on the target PC. V3.0.3 remains the stable production fallback until real match exports pass.
