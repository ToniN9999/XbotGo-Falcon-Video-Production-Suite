# V3 Match Workflow

**Version:** v3.0.0-alpha.2  
**Branch:** `v3`  
**Stable baseline:** v2.4.8 remains on `main` and `backup/v2.4.8`.

## Design decision

Match Workflow is the second tab, directly after Info & Help. It is the main production workspace, but it does not replace the established production tabs. Camera Download, Highlight Generation, Full Match Generation, Thumbnail Frame Picker, Settings and Logs remain independently usable.

The interface uses the existing Tkinter `ttk` look and now presents its main operations in a scrollable 2×2 grid of compact cards. Progress bars and Stop controls for clip generation, Combined Highlights and Full Match are visible in Match Workflow, so the user does not need to jump between tabs while a job is running.

## Tab order

1. Info & Help
2. Match Workflow
3. Camera Download
4. Highlight Generation
5. Full Match Generation
6. Thumbnail Frame Picker
7. Settings
8. Logs

Match Workflow is selected at startup. The active recording path and Match / Video name are saved under the existing `workflow` section in `football_suite_config.json`; established settings are retained.

## Alpha.2 behaviour

The workflow is organised into four cards:

1. **Recording & marker review** — show whether the selected MP4 and marker/tracking sidecars are available; open Camera Download or the non-destructive marker editor.
2. **Combined Highlights** — one action generates individual clips from the saved marker overlay and current saved pre/post settings, then automatically starts the Combined Highlights exporter. Clip progress, elapsed/remaining time and Stop are shown, followed by the combined export's own progress and Stop controls.
3. **Full Match** — remains a separate optional action. The active workflow recording/name are synchronised to the independent Full Match selector before the existing Full Match exporter starts. Its progress, stage detail, elapsed/remaining time and Stop control are also visible in Match Workflow.
4. **Review outputs** — opens the match folder so the user can inspect exports and thumbnails.

If individual clips already exist and the saved overwrite setting is disabled, the workflow asks before replacing matching clips. A one-run temporary config enables overwrite for that job only; the user's saved preference is left unchanged. If the saved overwrite setting is already enabled, the normal setting is used. The established manual Highlight Generation tab can still generate clips or export a combined video independently. After a successful clip run, the clip engine removes obsolete output files listed in the previous manifest for the same source recording; unrelated MP4s and clips for other recordings are not touched. If cleanup fails, the clip run reports an error and the Combined Highlights stage is not started. The new manifest is written only after cleanup succeeds.

## Marker editor

The marker editor remains non-destructive and writes a separate marker-edit overlay. A selected marker can be previewed with FFplay using the saved pre/post durations from Settings → Highlight Generation. The preview window is clamped to the video boundaries. The user can adjust a marker and play it again, then choose **Save marker edits** to keep editing or **Save and close** to save, refresh the planned-clip list and close the editor. Restore original continues to discard the overlay and reload the original Falcon marker sidecar.

## Progress and cancellation

The Workflow card progress bars reuse the same Tkinter variables and worker engines as their corresponding manual tabs. This avoids duplicate processing paths: progress updates and Stop requests are shared between the two views. A user can still move to the manual tabs to inspect their detailed controls during or after a workflow run.

The Combined Highlights button starts clip generation first and only proceeds to the combined export after successful completion. Cancellation or failure during clip generation prevents the combined export from starting. The Full Match export is never auto-started as part of the Combined Highlights action.

## Status detection and limitations

Status is derived from the selected MP4, sidecars and expected output files; there is no separate persistent workflow database yet.

- Recording status is based on whether the selected MP4 exists.
- Marker status reads the marker/track sidecars and counts loaded marker points. A missing track sidecar may still be usable when the saved settings do not require it.
- Clip status counts MP4 files in the configured highlights output folder.
- Combined Highlights and Full Match stages look for expected output filenames.
- `Output found` means a file with the expected name exists. It does not prove the output reflects the latest marker edits or settings. A later increment should add input/output fingerprints and stale-output detection.

Camera search/download remains a manual action on Camera Download. The workflow does not yet run camera discovery/download or automatically export Full Match. Persisted job history, stale-output detection, workflow retry/resume and broader orchestration are future work.

The purpose of alpha.2 is to improve the common marker-to-Combined-Highlights loop while preserving the established manual tools and allowing each stage to be retried independently.