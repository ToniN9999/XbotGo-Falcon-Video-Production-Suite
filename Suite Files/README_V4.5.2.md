# XbotGO Football Match Production Suite — V4.5.2

V4.5.2 is a Highlight Generation reliability revision. It keeps the application on the V4.5.x line; V4.6 is reserved for the start of Full Match tab implementation.

## Changes

- Corrected the Windows launcher revision and made it start the Qt GUI with `pythonw.exe` when available, so the normal GUI launch does not leave a PowerShell console open.
- Routed Qt native Multimedia and FFmpeg diagnostics into the application Logs.
- Restored automatic planned-clip population after loading marker files.
- Added a one-click Combined Highlights workflow. It validates markers, builds the expected plan, generates missing clips, verifies the complete set against the selected recording's manifest, then exports the combined video and JPG thumbnail.
- Kept Generate Clips as an independent action.
- Added a Mini Player Pop Out option beside Always Play Full Screen. The mini player opens at the selected clip's start time but exposes the full source video timeline, play/pause, mute and volume controls.
- Added per-clip elapsed time, resetting for each clip while overall elapsed time continues.
- Removed the redundant combined-profile status label.
- Tightened Match Workflow migration plan spacing.
- Aligned path fields, Browse buttons and numeric controls in Highlights Settings; renamed the settings cards Individual Clips and Combined Export.
- Migrated Full Match Intro out of Combined Highlights profiles into the Full Match configuration section; schema 2 migration removes duplicate legacy fields and preserves user paths.

## Behaviour

**Generate Clips** runs individual clip generation only.

**Create Combined Highlights** checks every expected planned clip. It reuses valid existing clips, generates missing clips, verifies the whole planned set, and then performs the combined export in one cancellable operation. The button can be used even when no individual clips have yet been created.

The Mini Player is non-modal and shares the main preview's media player, allowing the main Highlight Generation window to stay available for marker review and editing.

## Configuration migration

On loading a schema-1 configuration, settings are migrated to schema 2 in memory. The application writes a timestamped backup before saving the migrated configuration. Combined Highlight profile paths remain in `combined_highlights.profiles`; Full Match Intro paths move to `full_match.profiles`. User-specific paths are preserved.

## Validation

<badge>Windows CI passed</badge> The V4 Windows workflow completed successfully on Windows Server 2025 with Python 3.12 and PySide6 6.12.1. Python compilation passed and all **104 unit and Qt smoke tests passed**, including configuration migration, automatic Combined Highlights completion for missing/partial/complete clip sets, per-clip elapsed timing and the Mini Player controls.

This is automated validation with synthetic fixtures; it is not a substitute for acceptance on the target PC. Manual checks are still required for the launcher, the actual Falcon HEVC recording and Windows codec path, real Mini Player playback/seeking/audio, individual clip generation and a complete Combined Highlights export.

V3.0.3 on `main` remains unchanged as the stable production fallback.
