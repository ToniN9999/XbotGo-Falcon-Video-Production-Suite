# XbotGO Football Match Production Suite — V4.6.5

## Progress estimates

Full Match overall remaining time now follows the active export stage's reported remaining time instead of extrapolating from the workflow progress percentage. Combined Highlights prevents the overall remaining-time estimate from falling below the active stage estimate when both are available.

## Venue selection

Home/Away selection is locked while Full Match generation or a Highlight Generation task is running. It is restored when the task completes, fails or is cancelled.

## Interface wording

- Combined export action is labelled **Generate Combined Highlights**.
- Full Match source guidance explains that validation happens automatically when generation starts.

## Export pipeline

No video encoding, codec, bitrate, preset, CRF, hardware acceleration, graphics composition or muxing settings have been changed.

## Validation status

Automated CI and a real Falcon export are required to verify this release. In particular, the Full Match ETA should be observed through a complete export and Combined Highlights venue locking should be exercised during both clip generation and final combined rendering.
