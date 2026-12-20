# XbotGO Football Match Production Suite — V4.4.1

V4.4.1 is a refinement release for the native Qt Highlight Generation workflow introduced in V4.4.0.

## Changes in V4.4.1

- Standardises compact action buttons at 32 px across Camera Download, Highlight Generation and the marker editor.
- Removes the redundant bottom page-name status strip.
- Fits the Highlight Generation page into the workspace without page-level vertical scrolling; the planned clips table owns its scrollbar.
- Compacts the output folder setting into a single row and gives Start, End and Status clearer table widths and scrollbar spacing.
- Clarifies the difference between selecting an MP4 and validating its Falcon marker/track sidecars.
- Adds the missing marker editor and preview action icons.
- Applies the active light/dark theme to marker editor, input, restore, warning, error and completion dialogs. Camera Download popups use the same shared dialog components.
- Automatically builds a fresh clip plan after **Save and close** in the marker editor.
- Keeps marker restore semantics safe: confirming Restore original removes the edited overlay; a subsequent Save and close does not recreate it.
- Makes stop-and-continue behaviour explicit. Completed clip files are retained and skipped on the next run when Overwrite is off.
- Cleans up the highlight generation log format so clip creation messages have the standard logger prefix and marker numbers are not zero-padded.

## Highlight workflow

1. Select a downloaded Falcon MP4.
2. Choose **Load / validate markers**. This checks the associated .mark and .track sidecars, matches marker timestamps against track frames, and determines the recording duration.
3. Review and edit the marker points if required.
4. Save and close the marker editor. The clip plan is automatically refreshed.
5. Review the planned clips and select **Generate clips**.

The clip plan uses the existing Falcon highlight engine. It detects clips already created in the output folder and skips them when **Overwrite existing highlight clips** is disabled. After stopping a run, select **Generate clips** again to process any remaining outputs.

## Marker edit retention

- The original Falcon .mark file is never modified.
- User edits are stored in a separate .mark.edits.json sidecar.
- Saved edits remain active when the application is closed and reopened.
- Confirming **Restore original** deletes the edited overlay and reloads the original marker file.
- Cancelling the restore confirmation leaves the edited overlay untouched.
- Saving after a restore does not recreate an overlay unless a new edit is made.

## Settings

Existing V3-compatible defaults remain unchanged: 10 seconds before, 3 seconds after, 8-second merge gap and 0.15-second track tolerance. The existing highlights configuration section remains in use.

## Validation

The Windows GitHub Actions workflow compiles the native Qt application and runs the unit and Qt smoke tests. A real Falcon test and full local FFmpeg run on the user's PC are still required before production acceptance.

V3.0.3 remains unchanged as the stable production fallback. Combined Highlights remains a separate migration milestone.
