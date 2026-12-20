# XbotGO Football Match Production Suite — V5.0.0

## Release purpose

V5.0.0 establishes the accepted native Qt V4.7.1 application as the new stable mainline baseline. The version change reflects the transition to the native Qt application and the start of the V5 release series; it does not introduce a new production workflow engine.

## Included functionality

- Native Qt desktop application.
- Camera Download with Falcon discovery, recording listing, download, resume and cancellation.
- Highlight Generation with marker/track validation, marker editing, planned clips, video preview and individual clip generation.
- Combined Highlights export using configured graphics, transitions, audio/music and thumbnail settings.
- Full Match Generation with separate Home/Away Full Match Intro profiles and the sequence Full Match Intro → Squad Intro → source recording → Outro.
- Thumbnail Frame Picker with frame-time selection and full-resolution JPG output.
- Light/Dark appearance, production settings, task progress, cancellation and Logs.

## Compatibility and scope

- Promoted from the accepted V4.7.1 baseline.
- No intentional changes to the Full Match or Combined Highlights export engines, encoding settings, output quality or hardware acceleration behaviour.
- The configurable guided Match Workflow is planned for V5.1.0 and is not included in V5.0.0.

## Installation and documentation

New users should follow the repository README and docs/INSTALLATION_WINDOWS.md. The user guide, configuration reference and troubleshooting guide describe the native Qt application.

## Validation

The inherited V4.7.1 commit passed Windows CI run 50377134726 with 144 tests. V5.0.0 requires its own Windows CI run and a clean-install/GUI acceptance test on Windows before release sign-off. Automated synthetic-media tests do not replace actual Falcon recording and export validation.
