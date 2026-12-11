# V3 Match Workflow

**Version:** V3.0.0  
**Release branch:** `main`  
**Development branch:** `v3`  
**Historical baseline:** v2.4.8.

## Design decision

Match Workflow is the second tab, directly after Info & Help. It is the main production workspace, but it does not replace the established production tabs. Camera Download, Highlight Generation, Full Match Generation, Thumbnail Frame Picker, Settings and Logs remain independently usable.

The interface uses the existing Tkinter `ttk` look and presents its main operations in two vertical columns. Recording & Marker Review sits above Combined Highlights in the left column; Full Match sits above Review Outputs in the right column. Active Match is a compact single row with the MP4 path, match name and Browse control. Workflow card headings use a bolder label-frame font. The vertical scrollbar is shown whenever the content exceeds the viewport. A zero-height viewport during early Tk layout is treated as not yet measurable so it does not create a premature scrollbar. Scrollbar checks are coalesced into one pending idle callback; the callback does not force `update_idletasks()` or unconditionally schedule itself again. Genuine canvas/content configure events schedule subsequent checks, avoiding a busy idle loop during startup. Mouse-wheel events are handled only when the event comes from the main application window, Tab 2 is selected and scrolling is actually required. Events from the marker editor's separate Toplevel are ignored. Progress bars and Stop controls for clip generation, Combined Highlights and Full Match remain visible in Match Workflow. The redundant active-folder footer is omitted. Tab 2 no longer has an embedded Workflow Settings tab, giving the main workflow more vertical room.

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

## Workflow behaviour

The workflow is organised into four cards:

1. **Recording & marker review** — show whether the selected MP4 and marker/tracking sidecars are available; open Camera Download or the non-destructive marker editor.
2. **Combined Highlights** — one action generates individual clips from the saved marker overlay and current saved pre/post settings, then automatically starts the Combined Highlights exporter. Clip progress, elapsed/remaining time and Stop are shown, followed by the combined export's own progress and Stop controls.
3. **Full Match** — remains a separate optional action. The active workflow recording/name are synchronised to the independent Full Match selector before the existing Full Match exporter starts. Its progress, stage detail, elapsed/remaining time and Stop control are also visible in Match Workflow.
4. **Review outputs** — opens the match folder so the user can inspect exports and thumbnails.

If individual clips already exist and the saved overwrite setting is disabled, the workflow asks before replacing matching clips. A one-run temporary config enables overwrite for that job only; the user's saved preference is left unchanged. If the saved overwrite setting is already enabled, the normal setting is used. The established manual Highlight Generation tab can still generate clips or export a combined video independently. After a successful clip run, the clip engine removes obsolete output files listed in the previous manifest for the same source recording; unrelated MP4s and clips for other recordings are not touched. If cleanup fails, the clip run reports an error and the Combined Highlights stage is not started. The new manifest is written only after cleanup succeeds.

## Workflow Settings

The **Match Workflow** sub-tab is first under the main **7 Settings** tab, before Camera Download. It contains two choices under the existing `workflow` section in `football_suite_config.json`.

- `after_combined = "combined_only"` (default): generate the individual clips and export Combined Highlights, then stop.
- `after_combined = "combined_then_full"`: after the Combined Highlights export reports success, synchronise the active recording and match name to the Full Match selector and start the existing Full Match exporter using its saved settings.

The selection is saved only when **Save Workflow settings** is pressed. Changing the active recording or match name persists those selection fields while preserving the previously saved follow-on mode, so an unsaved radio choice is not accidentally committed. Automatic Full Match continuation is enabled only for **Create Combined Highlights** in Match Workflow. Manual Combined Highlights exports launched from Highlight Generation are unaffected. If clip generation or Combined Highlights is cancelled or fails, Full Match is not started. An existing Full Match output still uses its normal overwrite confirmation.

Camera download and marker/clip review remain manual operations; the setting does not chain camera download or automatically approve clip timing.

## Marker editor

The marker editor remains non-destructive and writes a separate marker-edit overlay. A selected marker can be previewed with FFplay using the saved pre/post durations from Settings → Highlight Generation. The preview window is clamped to the video boundaries. The user can adjust a marker and play it again, then choose **Save marker edits** to keep editing or **Save and close** to save, refresh the planned-clip list and close the editor. Restore original continues to discard the overlay and reload the original Falcon marker sidecar.

## Progress and cancellation

The Workflow card progress bars reuse the same Tkinter variables and worker engines as their corresponding manual tabs. This avoids duplicate processing paths: progress updates and Stop requests are shared between the two views. A user can still move to the manual tabs to inspect their detailed controls during or after a workflow run.

The Combined Highlights button starts clip generation first and only proceeds to the combined export after successful completion. Cancellation or failure during clip generation prevents the combined export from starting. Full Match remains separate by default. Workflow Settings can opt into automatically starting Full Match after Combined Highlights completes successfully. This automatic continuation is armed only by the Match Workflow button; a Combined Highlights export launched from the manual Highlight Generation tab does not trigger it. Cancellation/failure at either the clip-generation or Combined Highlights stage prevents the automatic Full Match stage from starting.

## Status detection and limitations

Status is derived from the selected MP4, sidecars and expected output files; there is no separate persistent workflow database yet.

- Recording status is based on whether the selected MP4 exists.
- Marker status reads the marker/track sidecars and counts loaded marker points. A missing track sidecar may still be usable when the saved settings do not require it.
- Clip status counts MP4 files in the configured highlights output folder.
- Combined Highlights and Full Match stages look for expected output filenames.
- `Output found` means a file with the expected name exists. It does not prove the output reflects the latest marker edits or settings. A later increment should add input/output fingerprints and stale-output detection.

Camera search/download and marker/clip review remain manual. The workflow does not run camera discovery/download. Persisted job history, stale-output detection, workflow retry/resume and broader orchestration are future work.

Camera Download includes a Back to Match Workflow button. The marker editor opens larger, its marker list has a dedicated vertical scrollbar, and its actions use two rows of equal-width buttons.

The V3.0.0 workflow incorporates optional Full Match continuation and isolated workflow scrolling while preserving the existing production tools.