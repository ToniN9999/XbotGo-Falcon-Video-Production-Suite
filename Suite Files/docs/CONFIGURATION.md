# Configuration Reference

**V3.0.2 maintenance candidate.** The stable V3.0.0 release remains on `main`. Only the Match Workflow follow-on preference is saved under `workflow.after_combined` from **7 Settings → Match Workflow** when the user presses Save; active match selections are session-only.

The suite stores local preferences in `football_suite_config.json` beside `Football Match Production Suite.bat` in the main folder. The file is user-specific and is intentionally excluded from the public GitHub repository. The application creates or updates it when settings are saved from the interface. V3.0.2 ignores legacy saved values for active match selections and removes them during relevant saves. Existing saved preferences remain compatible.

## Safe handling

- Back up the config before replacing application files or installing an update.
- Do not commit the config to GitHub. It may contain absolute paths to recordings, music and graphics, along with personal workflow preferences.
- After an update, check the Settings tab before exporting. If a setting appears to have reverted, close the app and restore the known-good config backup.
- Keep the config file beside `Football Match Production Suite.bat` in the main folder. Each extracted application folder has its own settings file. Running two extracted application folders creates two independent settings files.

## Main sections

| Section | Common keys | Meaning |
|---|---|---|
| Top level | `recording_destination` | Root folder for downloaded match folders. |
| `highlights` | `before_seconds`, `after_seconds`, `marker_types`, `highlight_merge_gap_seconds`, `output_folder` | Clip window and marker rules. |
| `highlights` | `require_track_file`, `track_max_match_delta_seconds`, `overwrite`, `encoding` | Tracking validation, overwrite policy and clip encoding mode. |
| `download` | `days_back`, `data_suffixes` | Download look-back period and Falcon sidecar suffix list. |
| `download_gui` | `dest`, `days`, `ip`, `lang` | Embedded downloader destination (the current match's `Raw Files` directory), search look-back, optional camera IP override and language. The main suite determines the actual destination from the Camera Download match folder. |
| `combined_highlights` | `intro_1`, `intro_2`, `outro`, `transition`, `transition_seconds` | Combined-video graphics and transitions. |
| `combined_highlights` | `music_file`, `music_enabled`, `music_volume`, `music_fade_out`, `original_audio_enabled` | Combined-video audio settings. |
| `combined_highlights` | `delete_clips_after_export`, `video_bitrate_kbps`, `preset`, `crf`, `thumbnail_time_seconds` | Cleanup, quality and thumbnail options. |
| `full_match` | `intro_1`, `intro_2`, `outro`, `export_mode`, `youtube_bitrate_kbps` | Full Match graphics and export quality. |
| `full_match` | `audio_mode`, `music_file`, `music_volume`, `thumbnail_time_seconds` | Full Match audio and thumbnail settings. |
| `full_match` | `source_video` | Full Match's independently saved source recording. Its output name is session-only and is not persisted. |
| `workflow` | `after_combined` | Saved follow-on mode only. Active recording and match name are session-only. `after_combined` is `combined_only` (default) or `combined_then_full` (automatically export Full Match after a successful workflow Combined Highlights export). The UI control is under **7 Settings → Match Workflow**. |

## Highlights defaults and validation

An earlier configuration baseline used:

- 10 seconds before and 3 seconds after a marker;
- marker type `click`;
- start markers excluded;
- 8-second merge gap for overlapping/nearby events;
- accurate clip encoding (`libx264`, `veryfast`, CRF 18) with AAC audio at 192 kbps;
- track file required, with marker-to-track match tolerance of 0.15 seconds;
- overwrite disabled;
- JSON manifest enabled.

These are documented as the baseline config values, not a requirement for every user. They can be changed in Settings.

## Combined highlights options

An earlier Combined Highlights configuration included Cross dissolve at 0.5 seconds, optional background music, volume 0.35, 5-second fade-out, original-audio toggle, 27,500 kbps output bitrate, veryfast/CRF 18, thumbnail at 1.1 seconds and clip deletion disabled. Graphic and music paths are examples from a user config and are not included here.

## Full Match options

The Full Match tab stores its selected source recording under `full_match.source_video`. Its output name starts blank on each launch and is never persisted. It is independent of the Highlight Generation output name. Legacy `full_match.video_base_name` and top-level `video_base_name` values are ignored and removed when settings are next saved.

The historical Full Match hardware test used YouTube Optimised mode with a target bitrate of 27,700 kbps and audio mode `none`. It can also be configured for Original Quality, Original audio or Background music. Paths to the intro/outro/music assets are machine-specific and must be selected on each installation.

## Important implementation note

Configuration is read as JSON and UI sections are updated when their respective settings are saved. Keep a full backup before upgrades. Do not assume that copying a new source ZIP over an existing folder should replace the local config; the source distribution deliberately omits it.


## Camera discovery cache

In the current release, camera IP and date-scan state are held in memory only for the current search. The downloader does not create `.falcon_sync.json` inside `Raw Files`; if an older file exists, it is removed at the next search. This avoids stale per-match cache files and stale DHCP addresses. The optional manually configured camera IP remains a user preference and should be updated if the router assigns a different address.
