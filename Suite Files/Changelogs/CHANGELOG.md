## V5.1.0 — Guided Match Workflow (in development)

- Establish Option B as the design baseline: a vertical stage list with the selected stage's detailed working panel.
- Keep Camera Download, Highlight Generation and Full Match Generation available as standalone pages; the guided workflow will orchestrate existing services rather than replace them.
- Add independent preferences for Falcon camera recording selection, highlight creation mode, highlight review layout, Combined Highlights behaviour and Full Match follow-on behaviour.
- Support individual highlight review and list-based highlight review. Both modes are planned to offer preview, accept, delete and adjust actions.
- Keep Combined Highlights as a deliberate user-controlled action in the agreed default design.
- Keep failure recovery manual, with the user deciding whether to retry a failed stage.
- Document the feature as in development until implementation and hands-on testing are complete.

## V5.0.0 — Native Qt release baseline

- Promote the accepted native Qt V4.7.1 application as the V5.0.0 stable release baseline.
- Update application version metadata, VERSION.txt and the Windows launcher together.
- Correct the user-facing documentation for the native Qt application, including clean Windows installation, PySide6 setup, the pinned FFmpeg installer, first-run setup, production workflows and troubleshooting.
- Enable the Windows compile, unit and Qt smoke-test workflow on V5 release and development branches.
- No intentional production-engine, export-quality, encoding or workflow behaviour changes from the accepted V4.7.1 baseline.

Validation: the fresh V5.0.0 Windows CI run 622 completed successfully. A clean Windows installation and real Falcon/export acceptance test were not performed.

## V4.7.1 — Thumbnail Frame Picker workflow refinement

- Remove the redundant Load Video button. Browse loads a selected MP4 automatically; users can also paste or edit a path and press Enter to load it.
- Persist the last-used Thumbnail Frame Picker time globally in the application configuration. New installations retain the 1.1-second default; a shorter recording clamps the active selection without overwriting the saved preference.
- Improve the JPG success dialog with a wider, clearer layout showing the filename and selected frame time without wrapping a long absolute path into narrow lines.
- Preserve full output-path details in the page status and application Logs.
- No changes to Full Match, Combined Highlights, FFmpeg export pipelines or encoding settings.

Validation: Windows CI and target-PC acceptance testing were completed for the V4.7.1 baseline.
