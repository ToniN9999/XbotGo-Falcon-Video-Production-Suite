# XbotGO Football Match Production Suite — V4.6.6

## Home/Away selection lock correction

Correct the Home/Away selection lock during active production tasks:

- Full Match explicitly disables both Home and Away buttons when a generation task starts.
- Full Match venue-selection handler rejects changes while a task is active and restores the current selection.
- Highlight Generation restores the actual selected toggle state if a venue-change handler is triggered while a task is active.

## Retained V4.6.5 functionality

- Full Match overall remaining time follows the active export stage's reported remaining time instead of extrapolating from workflow percentage.
- Combined Highlights overall remaining time cannot be shorter than the active stage estimate when both estimates are available.
- The action is labelled **Generate Combined Highlights**.
- Full Match source/profile validation is performed automatically when generation starts.

## Export pipeline

No video encoding, codec, bitrate, preset, CRF, hardware acceleration, graphics composition or muxing settings are changed by V4.6.6.

## Validation status

Automated CI and a real Falcon export are required to verify this release. Test Home/Away locking during Full Match generation and during both Highlight Generation clip generation and final combined rendering. Confirm the selected venue is restored after completion, failure and cancellation.
