## v2.4.5 — Progress consistency and removal of per-match scan cache

- Align Combined Highlights elapsed/remaining labels below the progress bar, matching Full Match Generation.
- Remove “YouTube” from Combined Highlights UI wording.
- Stop persisting per-match camera IP/date scan state in `.falcon_sync.json`; remove legacy copies on next search and rediscover each time to accommodate DHCP changes.

## v2.4.4 — Download recovery and workflow polish

- Label Camera Download progress bars as current file and overall selected MP4 progress; keep sidecar transfers in the current-file bar only.
- Reduce the recording list height to leave room for transfer status and progress.
- Add a power/network recovery prompt with Try Again or Cancel when the Falcon disconnects during a download; retain partial files and resume from the last completed byte range.
- Report when the camera connection has been restored and the transfer resumes.
- Stop writing redundant `<match_id>.match.json` copies into Raw Files. Keep `.falcon_sync.json` as the hidden scan/cache state file used to remember the camera IP and prior scan results.
- Reorder Highlight Generation actions to Preview, Play, Create; simplify the Create button label.
- Increase the planned-clip list slightly and align highlight elapsed/remaining/status placement with Full Match Generation.
- Send highlight-generation diagnostics to the application Logs tab and persistent log file instead of leaving them only in the console.
- Leave the Thumbnail Frame Picker source blank until the user browses for an MP4.
- Selecting a newly downloaded MP4 now updates both Highlight Generation and Full Match source paths. Editing the Highlights video name copies it into the Full Match name as a starting value.
- When the configured post-export cleanup is enabled, remove generated highlight clips, their manifest JSON files, and the Highlights Clips folder if it is empty.
- No changes to the established FFmpeg export pipelines or their encoding settings.

## v2.4.3 — Falcon SD-card signature discovery

- Validate `/.data/match/.lock` as a non-HTML SD-card resource before accepting a device.
- Reject nginx HTML fallback pages and continue scanning the full local network.
- Add diagnostics for Falcon signature and date-folder checks.

## v2.4.2 — Falcon HTTP 200 false-positive fix

- Verify date folders and metadata responses rather than trusting HTTP 200 alone.
- Ignore generic nginx fallback responses and report detailed scan counters in Logs.
- Replace misleading cancellation wording with a precise metadata safety-limit diagnostic.

## v2.4.1 — Camera discovery diagnostics and UI consistency

- More complete Windows network adapter discovery and detailed camera scan logging.
- Recognise HTTP 200 as well as 403 when probing recording date folders.
- Standardise page headings and persist the rescan preference.
- No changes to the export engines.

# Changelog index

- `CHANGELOG_v2.4.0.txt` — major UI and application-folder reorganisation.
- `CHANGELOG_v2.4.1.txt` — camera discovery diagnostics, Windows adapter enumeration and consistent page headings.
- `CHANGELOG_v2.3.13.txt` and earlier — previous version history.
