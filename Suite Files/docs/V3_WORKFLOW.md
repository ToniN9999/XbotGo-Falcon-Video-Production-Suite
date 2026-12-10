# V3 Match Workflow

**Version:** v3.0.0-alpha.1  
**Branch:** `v3`  
**Stable baseline:** v2.4.8 remains on `main` and `backup/v2.4.8`.

## Design decision

Match Workflow is a new tab directly after Info & Help. It is the main production workspace, but it does not replace the established production tabs. The existing Camera Download, Highlight Generation, Full Match Generation, Thumbnail Frame Picker, Settings and Logs tabs remain independently usable.

The interface uses the same Tkinter `ttk` widgets, page heading, typography, spacing, buttons, labels and separators as the existing tabs. It is intended to look like a native part of the suite rather than a separate dashboard.

## Tab order

1. Info & Help
2. Match Workflow
3. Camera Download
4. Highlight Generation
5. Full Match Generation
6. Thumbnail Frame Picker
7. Settings
8. Logs

The application selects Match Workflow at startup. Info & Help remains tab 1. The active recording path and Match / Video name are saved under the existing `workflow` section in `football_suite_config.json` and restored on the next launch; all other v2.4.8 settings remain in place.

## First alpha behaviour

The workflow currently provides six stages:

1. **Recording and sidecars** — open Camera Download or choose an existing MP4. A completed download is selected in the workflow and in the existing Highlight/Full Match selectors.
2. **Review markers** — opens the existing non-destructive marker editor. Marker and tracking sidecar presence and marker count are shown.
3. **Generate individual clips** — invokes the existing clip-generation engine.
4. **Combined Highlights** — invokes the existing Combined Highlights exporter and saved settings.
5. **Full Match** — synchronises the active workflow recording/name to the Full Match selector and invokes the existing Full Match exporter.
6. **Review outputs** — opens the match folder so the user can check MP4s and thumbnails.

Each stage has its own action. A failed or unsatisfactory stage can be repeated without forcing earlier stages to run again. Users can also switch to the manual production tabs at any point.

## Status detection

The first alpha derives status from files and sidecars rather than a separate persistent workflow database:

- Recording status is based on whether the selected MP4 exists.
- Marker status reads the marker/track sidecars and counts loaded marker points.
- Clip status counts MP4 files in the configured highlights output folder.
- Combined Highlights and Full Match stages look for the expected output filenames.
- The final review stage lists outputs found in the match folder.

“Output found” means a file with the expected name exists. It does not yet prove that the file was generated from the latest marker edits or settings. The user should check the output before treating it as final. A later V3 increment should add input/output fingerprints and stale-output detection.

The workflow refreshes when the selected recording or match name changes, when the Match Workflow tab is selected, and after successful download, marker save/restore, clip generation, Combined Highlights and Full Match completion. The workflow and Combined Highlights exporter use the same configured Highlights output folder, so a custom or parent-relative folder is respected consistently.

## Deliberate limitations in alpha.1

- The Camera Download stage opens the established downloader tab; the user still selects/searches/downloads there. Automatic one-button discovery/download is not yet implemented.
- The user reviews and edits markers before starting clip generation; no silent auto-approval of markers.
- The workflow does not chain every stage automatically. Each action is independent by design.
- Status is file-based and not yet persisted as a formal job history.
- Output freshness checks and workflow-level retry/resume state are future work.

These limitations keep the first increment safe and preserve the known v2.4.8 production tools. The initial goal is to validate tab placement, shared match selection, stage actions and native UI behaviour before adding deeper automation.

## Next design increments

1. Add stage-level freshness tracking so marker changes invalidate only individual clips and dependent Combined Highlights, without invalidating the Full Match export.
2. Add persisted per-match workflow history (stage status, timestamps, source paths, output paths and settings fingerprints).
3. Add clear retry/resume controls and stage logs without duplicating the existing engines.
4. Consider optional “Run next stage” and “Run workflow” controls once prerequisites and safe pause points are proven.
5. Keep manual tabs as first-class entry points and ensure manual actions update the workflow state.
