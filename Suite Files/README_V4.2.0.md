# XbotGO Football Match Production Suite — V4.2.0

V4.2.0 introduces the native Qt application foundation. It does **not** yet provide the production camera or video-export workflows.

## Running the V4 application

From the `Suite Files` directory:

```powershell
py -m pip install -r requirements.txt
py main.py
```

The V4 application uses the existing branding assets in `assets/branding` and reads
`football_suite_config.json` from the parent application directory. Existing
settings are loaded with defaults for newly introduced values; unknown settings
are retained. Configuration is only written when a setting is changed or saved.

## Production availability

Use the established V3.0.3 application for match production while V4 is being
migrated. The V4.2.0 dashboard is a foundation milestone. The pages are connected
to production services in later milestones:

- V4.3.0 — Camera Download
- V4.4.0 — Highlight Generation and Combined Highlights
- V4.5.0 — Full Match Generation
- V4.6.0 — Match Workflow
- V4.7.0 — Thumbnail Frame Picker and remaining application integration

The V4.2.0 shell does not import Tkinter or start the legacy application.

## Tests

From `Suite Files`:

```powershell
py -m unittest discover -s tests -v
```

Tests use temporary files and fake tasks. No camera connection or real video
export is performed by the V4.2.0 automated test suite.
