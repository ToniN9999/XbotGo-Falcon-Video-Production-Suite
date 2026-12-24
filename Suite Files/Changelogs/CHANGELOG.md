## V5.1.7 — Mini Player review, display selection and layout (in development)

- Centre all Planned Highlight Clips data cells horizontally, including Clip filenames.
- Add Accept and Reject buttons to the Mini Player. Both decisions mark the current clip and automatically load the next unreviewed clip.
- Show Accepted and Rejected separately in the Review column. Require a decision for every planned clip before Combined Highlights can be created; include accepted clips only, and omit rejected clips from the combined export.
- Keep the Mini Player on its selected display when Next, Previous, Accept or Reject loads another clip.
- Replace primary/secondary display labels with explicit Display 1, Display 2 and subsequent detected display numbers. Add Maximised (taskbar visible) and Full screen (taskbar hidden) modes for each display, retaining the three windowed sizes.
- Standardise Mini Player action-button dimensions.
- Update application version, VERSION.txt, launcher, changelog, README and user/developer documentation to V5.1.7.
- Add regression coverage for table alignment, clip decision/advance behaviour, accepted-only Combined Highlights, display placement, taskbar-aware maximising and Mini Player button sizing.

Validation: Windows CI run [#736](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/51629491522) passed all 169 unit and Qt smoke tests. Extended-display placement and real Falcon/media-export acceptance testing remain outstanding.

## V5.1.6 — Marker review and production hand-offs (in development)

- After a fully verified Camera Download, always show the completion dialog with the configured countdown (10 seconds by default). Continuing or timing out navigates to Highlight Generation and automatically loads the downloaded MP4's Falcon .mark/.track sidecars and builds the planned clip list.
- Clarify the first preview action: the Play button is labelled with the selected clip number, e.g. **Play Clip 1**.
- Add a **Review** column to Planned Highlight Clips with Pending, Previewed and Accepted states.
- Require each planned clip to be previewed before it can be accepted. Show per-clip acceptance progress and allow an accepted clip to be unaccepted.
- Keep Generate Combined Highlights disabled until every planned clip has been accepted. Once all are accepted, show a completion prompt; the existing automatic-combine preference controls its countdown behaviour.
- Keep automatic clip generation from the selected workflow preference, but do not bypass the review/acceptance requirement for Combined Highlights.
- Make the no-plan Planned Clips empty state exactly the same height as the populated table, keeping the Video Preview aligned and preventing a layout jump when markers load.
- Keep the Planned Highlight Clips table within its existing width: show ten clip rows plus a two-line header, wrap long headings, use compact optimised column widths and disable horizontal scrolling so the Video Preview does not lose width.
- Add Mini Player Window settings under Settings → Highlights: Windowed 720×420, 960×540 and 1280×720; Full Screen on the primary display; and Full Screen on a second monitor. Detect display availability at runtime and disable the second-monitor option when no additional display is connected. Fall back to a windowed player if the second display is unavailable when opening the mini player.
- Change the Full Match completion dialog's previous action to **Back to Full Match**, returning to Full Match Generation rather than Highlight Generation.
- Remove the obsolete **Rescan all recordings** control and its session-only metadata cache. Each Search recordings action now refreshes the requested date range; Days to search remains the look-back control.
- Play a system alert when a successful stage-completion dialog or a warning/error message appears.
- Correct Highlight Generation sizing: keep the table/card allocation unchanged, let the Clip column use the available table width, centre all non-filename columns, and widen Marker No. to display two IDs such as **12, 32**.
- Wrap the clip-review summary and put the Output path on a separate line, preventing its long path from forcing the page wider than the window or pushing the Destination card off-screen.
- Add regression tests for automatic marker loading after download, clip preview/acceptance gating, display-mode settings, table sizing/alignment, fresh camera searches, alert sounds and the Full Match completion action.
- Increment application version, launcher, VERSION.txt, README, changelog and user/developer docs together.

Validation: Windows CI run [#734](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/51619606550) passed all 166 unit and Qt smoke tests. Hands-on Falcon and export acceptance testing remains required.

## V5.1.5 — Match-day usability and camera automation (in development)

- Expand the four Match Setup process cards with practical instructions for setup, Falcon download, marker validation/highlight creation and Full Match rendering.
- Increase the Camera Download recording table from six to nine visible rows while retaining internal table scrolling.
- Increase the Highlight Generation planned-clips table from eight to eleven visible rows and allow the Video Preview card to expand to the same row height.
- Replace the visually empty Planned Clips area with a centred empty-state panel and hide list/individual clip navigation until a clip plan exists. Keep the Planned Clips and Video Preview headings aligned.
- Increase the Thumbnail Frame Picker preview minimum height from 270px to 380px.
- Make no-camera and no-recordings outcomes explicit with bold page status and a themed message explaining the likely next action.
- Change the latest-Falcon recording preference into an actual automatic-download workflow: after Match Setup starts production and a successful search lists recordings, select the latest camera-timestamped recording and show a confirmation dialog with its filename. The Download Now button counts down from 10 seconds; timeout starts the download, while Stop and Choose Manually cancels the automatic action and leaves Camera Download open.
- Keep standalone/manual Camera Download searches from triggering automatic transfers. The auto-download confirmation applies only to a production process launched from Match Setup.
- Clear the pending production hand-off if camera discovery fails, is cancelled, or the user navigates away.
- Add regression coverage for search outcomes, latest-recording selection and prompt timing/action, the manual stop path, table sizing, planned-clip empty state and thumbnail preview height.
- Increment application version, launcher, VERSION.txt, README, changelog and user/developer documentation together.

Validation: Windows CI run [#710](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/51561875840) passed all 161 unit and Qt smoke tests. Hands-on Falcon discovery/download and media-export testing remains required.

## V5.1.4 — Match Setup and simplified production process (in development)

- Rename the workflow landing page to **Match Setup** and remove the duplicate Match Stages rail. The main application sidebar is the only navigation system and retains all five production pages plus Settings, Logs and About.
- Add a four-step instructional guide to Match Setup: Match Setup → Camera Download → Highlight Generation → Full Match.
- Keep Home/Away selection, opponent entry, generated match name and match folder on Match Setup. Add **Start Production Process** to validate the setup, create the match folder under the configured Default Match Folder, open Camera Download and start Falcon discovery.
- Keep Camera Download, Highlight Generation, Full Match Generation and Thumbnail Frame Picker directly accessible in the main sidebar. Their existing production pages and services remain the single implementation.
- Move page explanations beside their headings and disable page-level scrolling; retain internal scrolling in data-heavy tables and logs.
- Add consistent two-action success dialogs: Camera Download → Match Setup / Highlight Generation; Combined Highlights → Camera Download / Full Match; Full Match → Highlight Generation / Match Setup.
- Remove duplicate success popups from Camera Download, Combined Highlights and Full Match so the stage completion dialog is the single successful hand-off.
- Add independent Match Workflow settings for automatic stage progression and a 5- or 10-second countdown (10 seconds by default). The countdown is displayed on the Continue button; choosing the previous stage cancels it.
- Preserve the existing automatic/manual Combined Highlights and Full Match preferences. Automatic Full Match still starts the Full Match export after the configured hand-off.
- Do not advance after a failed, cancelled or incompletely validated operation.
- Add regression coverage for Match Setup folder creation and camera hand-off, direct production navigation, the two-button completion dialog and automatic timer behaviour.

Validation: Windows CI run [#699](https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite/actions/runs/51163040845) passed all 158 unit and Qt smoke tests. Real Falcon discovery/download and real Combined Highlights/Full Match exports still require hands-on acceptance testing.

## V5.1.3 — Workflow layout and navigation refinement (in development)

- Replace the left-hand vertical stage list with a compact horizontal stage bar above the active production panel, recovering width for Camera Download, Highlights and Full Match controls.
- Remove duplicate Camera Download, Highlight Generation and Full Match Generation sidebar shortcuts; the workflow stages are the single navigation route to those embedded pages. Keep Match Workflow and Thumbnail Frame Picker in the Production sidebar.
- Remove the repeated Match Workflow section heading; retain the application header and active stage heading.
- Disable horizontal scrolling on application pages while retaining vertical scrolling when content exceeds the viewport.
- Correct the Qt ampersand mnemonic in the Download & Validate stage label and Continue action so the ampersand is visibly rendered.
- Add regression coverage for the horizontal stage navigation, duplicate shortcut removal, scroll policy and Download & Validate label.
- Update application version metadata, launcher, README and changelog together.

Validation: Windows CI pending. Real Falcon download and media-export testing remains required.

## V5.1.2 — Match setup and workflow refinements (in development)

- Add a persistent Club Details setting for the user's team name.
- Order Match Setup as Home/Away, Opponent Name, generated Match Name and Match Folder. Do not show a stale match name before an opponent is entered.
- Add a Default Match Folder setting in General; generate each match folder as `<base folder>\\<match name>` and pass it to Camera Download.
- Move the five Match Workflow preferences into a dedicated Settings tab.
- Return to Match Workflow → Highlight Preparation after a workflow download is acknowledged, and populate both production pages with the downloaded MP4.
- Correct the Download and Validate action label and update the Qt regression tests for the four Settings tabs and generated match folder.
- Embed Camera Download, Highlight Generation and Full Match inside their matching workflow stages. Sidebar shortcuts now route to the corresponding embedded stage rather than opening disconnected pages.
- Separate camera recording selection from downloading: stage 02 searches/selects, stage 03 downloads, and a successful download returns to stage 04 with the MP4 populated in Highlights and Full Match.
- Implement metadata-based latest-recording selection from the Falcon recording list.
- Connect direct-vs-review highlight creation, list-vs-individual review presentation, automatic-vs-ask Combined Highlights and automatic-vs-manual Full Match preferences to workflow behaviour.
- Add stage-specific Continue actions and automatically move to Full Match after Combined Highlights when configured.
- Keep the existing production services and export engines as the single implementation; the sidebar remains a shortcut into the same stage UI.
- Correct the Qt regression tests for the embedded navigation and three-column output preview.
- Update application version metadata, launcher, README and workflow documentation together.

Validation: Windows CI is in progress. Hands-on camera, marker, Combined Highlights and Full Match export testing remains required.

## V5.1.1 — Guided workflow integration and match-day refinements (in development)

- Integrate the guided Match Workflow into the actual V5 application entry point and native `SuiteWindow`; remove the obsolete V4 migration dashboard from the launched application.
- Add the agreed six-stage workflow navigation and match setup panel, including match name and shared Home/Away profile selection. Keep the standalone production pages available. Service orchestration and automatic stage transitions remain incremental work.
- Change Camera Download so a selected match destination receives a dedicated `Raw Files` subfolder for MP4 recordings and Falcon sidecars. Selecting the Raw Files folder itself remains supported without creating a nested duplicate.
- Add Previous and Next controls to the mini-player pop-out, linked to the currently planned highlight list.
- Replace the Planned Clips Duration column with Marker Number as the first column.
- Explicitly hide FFmpeg and FFprobe child-process windows during Combined Highlights export on Windows.
- Correct background-music restart scheduling: after the track restarts at a transition near its natural end, it now continues to the end of the video when the remaining output is shorter than another full music track. This prevents an unnecessary third start at a later transition.
- Update application version metadata, VERSION.txt, launcher, README and developer/user documentation together.
- Add/update Qt regression coverage for the guided workflow, Raw Files destination, planned-clips columns, mini-player controls and music restart scheduling.

Validation: Windows CI and hands-on Falcon/export testing are pending. The workflow page is now part of the launched Qt application, but end-to-end stage orchestration still requires implementation and acceptance testing.

## V5.1.0 — Guided Match Workflow (in development)

- Establish Option B as the design baseline: a vertical stage list with the selected stage's detailed working panel.
- Keep Camera Download, Highlight Generation and Full Match Generation available as standalone pages; the guided workflow will orchestrate existing services rather than replace them.
- Add independent preferences for Falcon camera recording selection, highlight creation mode, highlight review layout, Combined Highlights behaviour and Full Match follow-on behaviour.
- Support individual highlight review and list-based highlight review. Both modes are planned to offer preview, accept, delete and adjust actions.
- Keep Combined Highlights as a deliberate user-controlled action in the agreed default design.
- Keep failure recovery manual, with the user deciding whether to retry.
- Document the feature as in development until implementation and hands-on testing are complete.

## V5.0.0 — Native Qt release baseline

- Promote the accepted native Qt V4.7.1 application as the V5.0.0 stable release baseline.
- Update application version metadata, VERSION.txt and the Windows launcher together.
- Correct the user-facing documentation for the native Qt application, including clean Windows installation, PySide6 setup, the pinned FFmpeg installer, first-run setup, production workflows and troubleshooting.
- Enable the Windows compile, unit and Qt smoke-test workflow on V5 release and development branches.
- No intentional production-engine, export-quality, encoding or workflow behaviour changes from the accepted V4.7.1 baseline.

Validation: inherited V4.7.1 Windows CI run 50377134726 passed all 144 tests on the baseline commit. A fresh V5.0.0 CI run and clean Windows installation/GUI acceptance are required before declaring this release complete.

## V4.7.1 — Thumbnail Frame Picker workflow refinement

- Remove the redundant Load Video button. Browse loads a selected MP4 automatically; users can also paste or edit a path and press Enter to load it.
- Persist the last-used Thumbnail Frame Picker time globally in the application configuration. New installations retain the 1.1-second default; a shorter recording clamps the active selection without overwriting the saved preference.
- Improve the JPG success dialog with a wider, clearer layout showing the filename and selected frame time without wrapping a long absolute path into narrow lines.
- Preserve full output-path details in the page status and application Logs.
- No changes to Full Match, Combined Highlights, FFmpeg export pipelines or encoding settings.

Validation: Pending Windows CI and target-PC acceptance testing.

## V4.7.0 — Native Thumbnail Frame Picker and regression corrections

- Add a dedicated native Qt Thumbnail Frame Picker page to the V4 navigation.
- Reuse the shared FFmpeg/FFprobe resolver and TaskManager for background probing, preview extraction, JPG generation, progress and cancellation.
- Preserve the legacy workflow: default frame time 1.1 seconds, precise millisecond entry, slider selection, 900×506 fit-to-preview and full-resolution JPG output beside the source MP4.
- Use unique temporary preview files and an atomic temporary JPG before replacing the destination, avoiding fixed-name collisions and incomplete output files.
- Prompt before replacing an existing JPG and validate source duration, frame time and extracted output.
- Correct Combined Highlights phase ETA handling so a sub-stage estimate is not incorrectly reported as a complete-workflow ETA.
- Correct the Full Match settings-change status to explicitly instruct the user to validate the source again before generating.
- Constrain the Highlight Generation Match Name field to the intended 240px maximum width.
- Update the Full Match page regression test to reflect the V4.6.4 design: source validation is automatic when generation starts; the removed standalone Validate Source button must not reappear.
- Add initial service and Qt navigation tests for Thumbnail Frame Picker.
- Preserve the Full Match and Combined Highlights export engines, encoding options and output quality settings.

Validation: Windows CI passed. Python compilation succeeded and all 144 unit and Qt smoke tests passed on Windows Server 2025 with Python 3.12.10 and PySide6 6.12.1.

# Release history

## V4.6.6 — Home/Away selection lock correction

- Correct the Home/Away selection lock introduced in V4.6.5. Full Match now explicitly disables both venue buttons when a generation task starts, and its venue-selection handler rejects changes while a task is active and restores the current selection.
- Highlight Generation now restores the actual selected Home/Away toggle state when a venue-change handler is triggered during an active task.
- No export pipeline, encoding, quality, ETA or layout behaviour is changed by this correction.
- Automated CI and a real Falcon export remain to be verified for this release.

## V4.6.5 — Progress estimates and venue selection

- Correct Full Match overall remaining-time reporting to use the active export stage estimate. The overall ETA no longer extrapolates from the workflow percentage while the single export stage is running.
- Prevent Combined Highlights overall remaining time from being shorter than the active stage's remaining time when both estimates are available.
- Lock Home/Away venue selection while Full Match generation or any Highlight Generation task is active; restore selection when the task finishes, fails or is cancelled. Venue handlers also reject active-task clicks and restore the actual selected toggle state.
- Rename **Create Combined Highlights** to **Generate Combined Highlights** and update the stop/resume guidance.
- Clarify that Full Match source/profile validation is performed automatically when generation starts.
- Preserve the existing video encoding/export pipeline and quality settings.

## V4.6.4 — Full Match workflow and Windows process polish

- Fold source/profile validation into **Generate Full Match**. The source and selected Home/Away profile are validated immediately before export in the same cancellable task; the separate Validate Source action is removed.
- Suppress Windows console windows for FFmpeg/FFprobe child processes while preserving captured output, cancellation and non-Windows behavior.
- Keep button icons visible in their normal accent colour when the button is disabled.
- Widen the Full Match completion dialog and distinguish measured **Export time** from the finished **Video duration**.
- Preserve the existing Full Match encoding pipeline, codec selection, bitrate, preset, CRF, hardware acceleration/fallback and muxing behavior. No quality or export-speed settings are changed.

## V4.6.2 — Separate Full Match Intro and compact Destination layout

- Restore separate Home and Away **Full Match Intro** selectors in Settings → Full Match.
- Keep **Highlight Intro** separate in Settings → General. Keep the Home/Away Squad Intro and Outro in General and share those assets with Full Match.
- Build the Full Match segment list in this exact order: Full Match Intro → Squad Intro → source recording → Outro. The existing Full Match export engine receives the Full Match Intro as its first intro segment, not the Highlight Intro.
- Increase configuration to schema 4. Restore existing per-venue Full Match Intro paths directly from schema-1/schema-2 settings. For schema-3 V4.6.1 settings, recover the original Full Match Intro paths from the automatic `.pre-v3-*.bak` file when available, and reverse the Highlight Intro overwrite where the backup confirms the old General value was blank.
- Reduce Source Recording and Destination card height on both Highlight Generation and Full Match, using compact V4.6.0-style spacing to avoid unnecessary vertical scrolling.
- Move the Match Name label to the left of a shorter input in both Destination cards.
- Align Video, Thumbnail and Folder preview values in a shared three-column grid so their colons line up vertically.
- Extend tests for schema-4 migration and backup recovery, separate Full Match Intro storage, export graphics order, compact top-card heights and aligned Destination layouts.
- Windows CI passed: Python compilation and all 138 unit/Qt smoke tests.

## V4.6.1 — Shared match destinations and Full Match settings refinement

- Remove the duplicate Home/Away graphics editors from the Full Match Settings tab. Full Match now uses the same Highlight Intro, Squad Intro and Outro paths configured on General.
- Migrate existing V4.6 Full Match graphics into General profiles only where the corresponding General field is blank; General values take precedence. Remove the duplicate Full Match graphics profile and obsolete saved output path from configuration schema 3.
- Add one shared Match Name field to Highlight Generation and Full Match Generation. Changes on either page update the other page and persist to `workflow.match_name`.
- Generate Combined Highlights as `Highlights - {Match Name}.mp4` and Full Match as `Full Match - {Match Name}.mp4`, with a matching JPG thumbnail for each.
- Put output files in the match folder, including when the selected source lives in its `Raw Files` subfolder. Sanitise invalid Windows filename characters and use the source stem as the default match name when no name has been entered.
- Add paired Source Recording and Destination cards to Highlight Generation, with the same 60/40 width split as Planned Clips and Video Preview and matched top-card heights. Use the same paired card layout on Full Match.
- Rename the Full Match source action to **Validate Source** and add an explanatory tooltip and source-card description. The action probes/validates the source and configured options; it does not start video generation or modify the input.
- Style Settings tabs light blue in Dark mode and white in Light mode.
- Standardise larger page/section/card headings to Title Case.
- Keep the Full Match export engine and independent task/service architecture unchanged; extend regression tests for shared naming, config migration, shared graphics, cross-page name synchronisation and paired layouts.
- Windows CI passed: Python compilation and all 136 unit/Qt smoke tests.

## V4.6.0 — Native Full Match Generation

- Add a native Full Match Generation page using the existing V4 Highlight Generation card, button, icon, spacing, colour and progress styling.
- Add a Full Match service that validates the Falcon MP4, probes source/graphics profiles, validates Home/Away intro and outro assets, checks audio/music selection and returns a prepared export configuration.
- Reuse the established `falcon_full_match_export.py` engine for Original Quality stream-copy output and YouTube Optimised H.264 output, including hardware encoder checks/fallback, output verification and JPG thumbnail creation.
- Add independent background preflight and export tasks using the shared TaskManager, progress reporting, cancellation and Logs.
- Add a Full Match tab to Production Settings with per-venue Full Match Intro, Squad Intro and Outro paths, export quality, H.264 bitrate, graphics preset/CRF, audio mode, background music and thumbnail time.
- Share the Match Workflow Home/Away selection with the Full Match page.
- Invalidate source preflight whenever the user changes venue or saves updated production settings, preventing export with a stale graphics or quality profile.
- Add independent service tests with synthetic media fixtures and a fake export engine, plus Qt page, settings persistence and main-window integration tests.
- Windows CI passed: Python compilation and all 128 unit/Qt smoke tests. Tests use synthetic media fixtures; actual Falcon HEVC/NVENC export must still be tested on the target PC.

## V4.5.8 — Match master cyan hue and saturation

- Improve the V4.5.7 branding pass after visual review showed that hue-only normalisation did not make the cyan accents look sufficiently consistent.
- Extract both median hue and median saturation from the GO lettering of the bottom full logo.
- Apply the master hue and saturation to visible cyan/teal accents throughout all eight PNG/ICO branding assets.
- Preserve each selected pixel's brightness/value and alpha so gradients, glow, highlights, shadows and transparency remain.
- Exclude low-value navy shadows and non-cyan artwork from the transformation.
- Keep branding normalisation in the asset-preparation workflow; no runtime recolouring is introduced.
- Extend tests to verify matching master saturation as well as hue, while preserving per-pixel brightness, alpha and untouched non-cyan pixels.
- Windows CI passed: Python compilation and all 117 unit/Qt smoke tests.

## V4.5.7 — Unified cyan across all branding artwork

- Use the GO lettering in `XbotGO_About_Logo.png` as the master XbotGO cyan hue (measured from the source artwork at 180.71° HSV).
- Apply that same hue to visible cyan/teal accent pixels throughout the top wordmark, full logo, light-background logo, horizontal sidebar logo and all application-icon PNG/ICO variants.
- Exclude low-value navy/near-black shadows to avoid recolouring dark glow noise.
- Normalise the artwork files themselves in `assets/branding`; the application loads the finished files directly and performs no runtime logo recolouring.
- Preserve each selected pixel's saturation, brightness/value and alpha so gradients, glows, highlights, shadows and transparent edges remain.
- Windows CI passed: 117 Python compilation, unit and Qt smoke tests.
- Add a reproducible Pillow-based branding preparation tool, a dedicated workflow that commits the generated asset files to `v4-development`, and unit tests for the hue transform and preservation of image shading/alpha.

## V4.5.6 — Restore original branding artwork

- Removed the broad cyan-pixel replacement introduced in V4.5.5. It altered cyan details throughout the ball, camera and swoosh artwork instead of only the GO lettering.
- Restored direct loading of the original `XbotGO_Wordmark.png` and `XbotGO_About_Logo.png` assets without pixel recolouring, preserving all original colours, gradients, shading and transparency.
- Replaced the colour-filter unit test with a regression test proving that branding assets are loaded without changing their original pixel colours.
- The V4.5.5 preview preferences, planned-clip preflight, Mini Player and progress timing changes are retained unchanged.

## V4.5.5 — Branding and Combined Highlights workflow polish

- Apply one exact XbotGO cyan RGB colour to the cyan pixels in both the top wordmark and bottom sidebar logo. Original logo files remain unchanged; transparency is retained.
- Always show both Elapsed and Remaining fields beside the top/current-stage and lower/overall progress bars, including before work has started.
- Smooth final-render ETA using recent progress-rate samples. During the final Combined Export stage, the overall remaining estimate is set from the final render's remaining time rather than the earlier 72/28 phase weighting.
- Reset the top/current-stage progress row when Combined Export begins.
- Add an asynchronous Combined Highlights preflight that loads and validates markers, creates the clip plan and populates the planned-clips table before generating missing clips or starting export.
- Pass the prepared marker review and clip plan into the export workflow so marker loading and planning are not repeated.
- Add tests for exact logo colour matching, initial timer labels, preflight plan generation/reuse and smoothed final-render ETA.

**V3.0.0 is the current release on `main`.** The `v3` branch is retained for ongoing numbered V3 revisions; v2.4.8 is now the historical baseline.

## v3.0.0 — Match Workflow settings navigation

- Moved the Match Workflow settings sub-tab to the first position inside **7 Settings**, ahead of Camera Download.
- Renamed the sub-tab from **Workflow** to **Match Workflow**.
- Kept the existing radio choices, explicit Save button and saved `workflow.after_combined` configuration behaviour unchanged.

## v3.0.0-alpha.7 — Move Workflow Settings to Tab 7

- Removed the nested Match Workflow / Workflow Settings notebook from Tab 2.
- Match Workflow now uses the full Tab 2 content area directly, recovering the nested tab strip and inner-frame padding.
- Moved Workflow Settings into the existing **7 Settings** notebook as a **Workflow** sub-tab.
- Added an explicit **Save Workflow settings** button.
- Radio-button selection changes are now pending until the Save button is pressed.
- Active-recording and match-name persistence preserves the previously saved follow-on mode, so it cannot accidentally commit an unsaved radio selection.
- Added config-merge tests to verify existing user settings and unrelated sections are preserved.

## v3.0.0-alpha.6 — Workflow startup idle-loop fix

- Removed recursive idle-layout behaviour from Match Workflow scrollbar updates.
- Coalesce scrollbar recalculations so only one check is pending at a time.
- Do not call `update_idletasks()` inside the scrollbar idle callback.
- Measure the actual canvas content bounding box against the viewport.
- Schedule further checks only in response to genuine canvas/content configure events.
- Addresses the likely cause of the Windows report where Python remained CPU-active but the main window never appeared.
- No JSON configuration schema change; missing `after_combined` still defaults to `combined_only`.

## v3.0.0-alpha.5 — Scrollbar zero-height hotfix

- Fixed `workflow_scrollbar_needed` so a viewport height of zero is treated as unavailable/not yet measurable, rather than coerced to one pixel.
- Resolves the single failing assertion reported by the alpha.4 Windows test run.
- No workflow setting or production export behaviour changed.

## v3.0.0-alpha.4 — Workflow settings and scroll isolation

- Added a nested Workflow Settings sub-tab with Combined Highlights only (default) and Combined Highlights followed by automatic Full Match options.
- Persisted the follow-on setting in the existing `workflow` configuration section.
- Automatically start Full Match only after a successful Combined Highlights export initiated from Match Workflow; manual Highlight Generation exports are unaffected.
- Prevent the automatic Full Match stage from running if clip generation or Combined Highlights is stopped or fails.
- Scope mouse-wheel events to the main application window and active Match Workflow sub-tab so scrolling the marker editor no longer scrolls Tab 2.
- Show the workflow scrollbar whenever content exceeds the viewport, and allow wheel scrolling only when that scrollbar is needed.
- Move the Camera Download return button to a fixed bottom footer and compact the destination/match controls into one row.
- Make label-frame headings bolder across the application.
- Add tests for follow-on mode selection and scrollbar visibility.

## v3.0.0-alpha.3 — Layout and navigation polish

- Reorganised Match Workflow into two vertical columns: steps 1 and 2 stacked on the left; steps 3 and 4 stacked on the right.
- Made the scrollbar conditional so it is hidden when the full workflow fits, and added mouse-wheel scrolling when it is needed.
- Reorganised Match Workflow into two independently stacked columns to keep the agreed step order and avoid equal-height empty card space.
- Compactly arranged the recording path, match name and Browse control in one Active Match row.
- Hide the workflow scrollbar when the page fits; support mouse-wheel scrolling over the workflow when it does not.
- Added a Back to Match Workflow button on Camera Download.
- Enlarged the marker editor, added a marker-list scrollbar and arranged its actions in two rows of equal-width buttons.
- Removed the redundant Active match folder footer.
- Added unit tests for mouse-wheel delta conversion.

## v3.0.0-alpha.2 — Workflow usability and marker preview

- Reworked Match Workflow into a scrollable 2×2 card layout.
- Kept clip-generation, Combined Highlights and Full Match progress, elapsed/remaining indicators and Stop controls visible in Match Workflow.
- Changed Create Combined Highlights to generate individual clips from the reviewed marker overlay and then automatically start the combined exporter.
- Added a safe one-run overwrite confirmation when clips already exist and the saved overwrite preference is disabled; the persistent setting is not changed.
- Added Play clip to the marker editor, using the saved pre/post durations and clamping playback to the video boundaries.
- Added Save and close to the marker editor while retaining Save marker edits for continued editing.
- Added unit tests for marker-preview window calculation.
- Remove obsolete generated clip files listed in the same recording's previous manifest after a successful rerun, so stale clips are not included in the next Combined Highlights export. Stop the pipeline if cleanup fails.

## v3.0.0-alpha.1 — Match Workflow foundation

- Added Match Workflow as the first tab after Info & Help and selected it by default at startup.
- Retained all seven existing v2 tabs as independent manual tools.
- Added an active match recording/name section and six independently actionable production stages.
- Reused the established downloader, marker editor, clip generator and export functions rather than duplicating processing logic.
- Added file/sidecar/output-derived status indicators and automatic refresh after successful stage completions and marker edits.
- Added workflow output-path tests and documentation.
- This alpha does not automatically perform camera search/download or run every stage in sequence. Output status is file-based and does not yet detect stale results after marker/settings changes.

## Historical v2.4.8 release baseline

Earlier v2 entries below describe the stable v2 development history.

## v2.4.8 — Download feedback, simpler marker editor and guarded NVENC

- Added a clear modal download-complete/partial-completion notification.
- Simplified marker editing to timestamps; saved edits and restored originals automatically refresh planned clips.
- Added real-source NVENC preflight and CPU fallback for the final Combined Highlights encode.
- Kept the existing CPU filter graph and output profile/audio/bitrate settings.

## v2.4.7 — Marker editing, cancellation and export diagnostics

- Add a non-destructive marker editor; edits are saved separately from Falcon `.mark` sidecars.
- Add Stop controls for individual clips, combined highlights and Full Match generation; camera Stop also interrupts network discovery, date/metadata scans and transfers.
- Improve output/log routing and combined-export progress logging; fix the no-clips dialog line breaks.
- Add a non-destructive marker editor with add, edit, remove, save and restore-original actions.
- Prefer the pinned FFmpeg 8.1.3 runtime for the GTX 1050 Ti NVDEC/NVENC path; log compatibility smoke-test results and CPU fallback reasons.

## v2.4.6 — Camera discovery progress and reliability

- Added live camera discovery progress and reset progress indicators on each new search.
- Stop scanning after the first verified Falcon; reject non-Falcon hosts and continue searching.
- Fixed missing `Path` import in the post-discovery cleanup.

## v2.4.5 — Progress consistency and removal of per-match scan cache

- Align Combined Highlights elapsed/remaining labels below the progress bar, matching Full Match Generation.
- Remove “YouTube” from Combined Highlights UI wording.
- Stop persisting per-match camera IP/date scan state in `.falcon_sync.json`; remove legacy copies on next search and rediscover each time to accommodate DHCP changes.

## v2.4.4 — Download recovery and workflow polish

- Label Camera Download progress bars as current file and overall selected MP4 progress; keep sidecar transfers in the current-file bar only.
- Reduce the recording list height to leave room for transfer status and progress.
- Add a power/network recovery prompt with Try Again or Cancel when the Falcon disconnects during a download; retain partial files and resume from the last completed byte range.
- Report when the camera connection has been restored and the transfer resumes.
- Stop writing redundant `<match_id>.match.json` copies into Raw Files. Keep `.falcon_sync.json` as the hidden scan/cache state file used to remember the camera IP and prior scan results.
- Reorder Highlight Generation actions to Preview, Play, Create; simplify the Create button label.
- Increase the planned-clip list slightly and align highlight elapsed/remaining/status placement with Full Match Generation.
- Send highlight-generation diagnostics to the application Logs tab and persistent log file instead of leaving them only in the console.
- Leave the Thumbnail Frame Picker source blank until the user browses for an MP4.
- Selecting a newly downloaded MP4 now updates both Highlight Generation and Full Match source paths. Editing the Highlights video name copies it into the Full Match name as a starting value.
- When the configured post-export cleanup is enabled, remove generated highlight clips, their manifest JSON files, and the Highlights Clips folder if it is empty.
- No changes to the established FFmpeg export pipelines or their encoding settings.

## v2.4.3 — Falcon SD-card signature discovery

- Validate `/.data/match/.lock` as a non-HTML SD-card resource before accepting a device.
- Reject nginx HTML fallback pages and continue scanning the full local network.
- Add diagnostics for Falcon signature and date-folder checks.

## v2.4.2 — Falcon HTTP 200 false-positive fix

- Verify date folders and metadata responses rather than trusting HTTP 200 alone.
- Ignore generic nginx fallback responses and report detailed scan counters in Logs.
- Replace misleading cancellation wording with a precise metadata safety-limit diagnostic.

## v2.4.1 — Camera discovery diagnostics and UI consistency

- More complete Windows network adapter discovery and detailed camera scan logging.
- Recognise HTTP 200 as well as 403 when probing recording date folders.
- Standardise page headings and persist the rescan preference.
- No changes to the export engines.

# Changelog

## V4.5.4 — Preview preferences, logo colour and independent ETAs

- Persist Always Play Full Screen and Mini Player Pop Out in a dedicated `preview` configuration section and restore the selected mode when Highlight Generation opens. The options remain mutually exclusive.
- Normalize cyan pixels in the displayed top wordmark and bottom sidebar logo to the same XbotGO brand hue/saturation while retaining per-pixel brightness and shading.
- Separate current-stage remaining time from overall-workflow remaining time in the task progress model.
- Show current clip/export stage ETA beside the top progress bar and complete-workflow ETA beside the lower progress bar.
- Calculate complete-workflow ETA from weighted overall progress and total task elapsed time, while current-stage ETA uses current clip elapsed/progress or the active export-phase elapsed/progress.
- Add isolated tests for preview preference persistence, shared logo colour normalisation and independent stage/overall ETA calculations.

## V4.5.3 — Mini Player, timing and workflow layout refinements

- Make the right-hand Match Workflow migration column use the same compact vertical spacing and top alignment as the left column.
- Apply the active Light/Dark application background palette to the Mini Player window.
- Keep selected-clip playback bounded by its planned start/end when using Mini Player. The player stops at the clip end but retains the full-recording timeline and absolute source time; manually seeking switches to unrestricted source review for marker editing.
- Calculate Combined Export remaining time using progress and elapsed time from the active export phase, instead of extrapolating from the total workflow time spent on clip generation.
- Record the updated user-reported Falcon download throughput reference of approximately 45–60 MB/s after XbotGo's recent speed improvements; this is not a guaranteed application throughput.
- Add regression coverage for both migration columns, Mini Player theme and clip boundary behaviour, and phase-specific Combined Export ETA.

## V4.5.2 — Highlight workflow reliability and mini-player

- Correct the launcher version and start the native Qt application with `pythonw.exe` when available, avoiding a PowerShell console window for normal GUI launches.
- Route Qt native multimedia/FFmpeg diagnostics through the Qt message handler into the application Logs rather than the launching console.
- Restore automatic planned-clip population after Load / Validate Markers completes.
- Allow Create Combined Highlights to be used without pre-generated clips: reload and validate markers, calculate the expected clip plan, generate missing clips, verify the complete manifest-backed set, then export in one cancellable background task.
- Reset the current-clip elapsed timer for each new clip while retaining continuous overall elapsed time.
- Add an optional Mini Player Pop Out with play/pause, full-recording timeline and time display, mute and volume controls. It shares the existing media player so the marker editor can remain accessible.
- Remove the redundant Combined profile label and make fullscreen and mini-player modes mutually exclusive.
- Tighten Match Workflow milestone spacing and align Highlights Settings path rows and value controls. Rename the settings cards to Individual Clips and Combined Export.
- Move Full Match Intro paths into the Full Match configuration section, remove duplicate legacy graphics keys and migrate existing schema-1 settings to schema 2 with a backup on save.
- Add regression tests for configuration migration and automatic clip completion when all clips are missing, partially present or already complete.

## V4.5.1 — Highlight Generation and Settings refinement

- Fix Combined Highlights completion dialog line breaks and readable output formatting.
- Automatically start playback when Play Selected Clip is pressed; support optional fullscreen playback.
- Standardise multi-word button labels to Title Case.
- Add Home/Away selection directly to Highlight Generation.
- Reorganise Match Workflow migration milestones into two compact columns.
- Replace the scrolling Settings page with General and Highlights tabs.
- Add separate Home/Away Highlight Intro and Full Match Intro profile fields, retaining Outro profiles.
- Align Intro and Outro profile controls consistently.
- Redirect Python stdout/stderr into the application log so unexpected worker or library output appears in the Logs page rather than PowerShell; FFmpeg/FFprobe child-process streams remain captured by the export workers.

 index

- `CHANGELOG_v3.0.0.txt` — first numbered V3 release, including Match Workflow and settings navigation.
- `CHANGELOG_v2.4.0.txt` — major UI and application-folder reorganisation.
- `CHANGELOG_v2.4.1.txt` — camera discovery diagnostics, Windows adapter enumeration and consistent page headings.
- `CHANGELOG_v2.3.13.txt` and earlier — previous version history.