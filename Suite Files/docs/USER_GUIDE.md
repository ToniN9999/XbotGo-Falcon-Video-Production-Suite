# User Guide

This guide covers the **V3 development preview (v3.0.0-alpha.8)**. V3 adds a Match Workflow tab immediately after Info & Help and keeps all existing production tabs independently available. Workflow Settings is under **7 Settings → Match Workflow**, the first sub-tab in Tab 7. The stable v2.4.8 release and its Windows benchmark remain documented on `main`; this branch is for V3 development and early testing. The new workflow tab is described in [V3_WORKFLOW.md](V3_WORKFLOW.md).

## Before starting

- Put the XbotGo Falcon and the computer on the same trusted home/local Wi-Fi network.
- Use the XbotGo mobile app to connect the Falcon to that Wi-Fi network. The camera must be powered on and joined to the same local network as the PC; keep it connected to a charger while downloading large recordings. During automatic discovery, disconnect a work VPN or other VPN that routes local traffic away from the Wi-Fi subnet. If discovery still fails, check Settings → Camera Download for the manual camera IP option.
- Install Python, FFmpeg, FFprobe and FFplay as described in [Installation](INSTALLATION_WINDOWS.md).
- Make sure the destination drive has enough free space. A 4K match recording can be tens of gigabytes, and exports require additional temporary and output space.

## 1. Info & Help

This tab is first in the notebook and provides an at-a-glance description of the tabs, output folders and Full Match quality modes. It is also a quick reference when using the suite for the first time.

## 2. Match Workflow

Match Workflow is the main production workspace and opens by default. The active recording and Match / Video name are remembered between launches in `football_suite_config.json`. The workspace uses two vertical columns: Recording & Marker Review above Combined Highlights on the left; Full Match above Review Outputs on the right. The Active match recording and Match name share a compact row. Workflow Settings now lives under **7 Settings → Match Workflow**, the first sub-tab in Tab 7, removing the extra nested tab strip from Tab 2. The scrollbar appears only if the remaining content exceeds the available height; mouse-wheel scrolling is isolated from the marker editor. The existing manual tabs remain available.

1. Choose the active Falcon MP4 in **Active match**, or use **Open Camera Download** to open the existing downloader and fetch a recording. The Camera Download tab has a compact destination/match row and a **Back to Match Workflow** button fixed at the bottom.
2. Enter the **Match / Video name**. The expected Combined Highlights and Full Match filenames are shown below it.
3. Open **Review markers**. Select a marker and click **Play clip** to preview the segment using the saved **before** and **after** durations from Settings → Highlight Generation. Adjust the marker time and play it again until the event is framed correctly. **Save marker edits** keeps the editor open; **Save and close** saves the separate edit overlay, refreshes the planned clip list and closes the editor. The editor opens in a larger window with a vertical scrollbar for the marker list and consistently sized action buttons. The original Falcon `.mark` file is never changed.
4. Click **Create Combined Highlights**. The workflow generates the individual clips from the reviewed marker overlay and saved pre/post settings, then automatically starts the Combined Highlights export. You do not need to run a separate Generate clips action first.
5. If clips already exist and the saved overwrite preference is off, the workflow asks before replacing matching clip files. That confirmation applies only to this run and does not change the saved setting. The workflow then exports Combined Highlights using the saved graphics, transition and audio options. Obsolete clips recorded in the same source's previous manifest are removed after the new clip run succeeds, preventing old clips from being carried into the combined export. If one cannot be removed, the workflow stops before the combined export so it cannot silently include stale clips.
6. Individual clip progress, Combined Highlights progress and their Stop controls stay visible in the Match Workflow tab. You do not need to switch to Highlight Generation to monitor the job.
7. **Full Match** remains available as a separate action in its card. When Workflow Settings is set to automatically continue, it starts after Combined Highlights succeeds; otherwise use **Export Full Match** manually. Its progress, current stage, elapsed time and Stop control remain visible in Match Workflow.
8. Use **Review outputs** to open the match folder when processing is complete.

Open **7 Settings → Match Workflow** to choose the follow-on behaviour. Select an option and press **Save Workflow settings**; changes are not committed until Save is pressed:
- **Combined Highlights only** (default): generate individual clips, export Combined Highlights, then stop.
- **Combined Highlights, then automatically export Full Match**: after the Combined Highlights export succeeds, start Full Match using the active recording/name and saved Full Match settings. If clip generation or Combined Highlights is stopped or fails, Full Match does not start.

This setting affects only the **Create Combined Highlights** action in Match Workflow. Camera download and marker/clip review remain manual. Exports launched from the separate Highlight Generation tab do not trigger the automatic Full Match step.

The recording, marker, clip and export status labels are based on the selected MP4, sidecars and files found on disk. **Output found** means a file with the expected name exists; it does not yet prove that it reflects the latest marker edits/settings. Inspect the completed video. Camera search/download remains a manual operation in Camera Download.

## 3. Camera Download

1. Enter a **Recording destination** (the parent folder in which match folders will live).
2. Enter a **New match folder name**. Use a simple folder name such as `U10 vs Example FC`; do not enter a full path or characters Windows does not allow in filenames.
3. Use the embedded **Search videos** button to discover recordings available on the Falcon. The suite creates the match folder and its `Raw Files` subfolder when the search/download action starts.
4. Choose **Download missing** to download recordings not already present, or select individual rows and choose **Download selected**.
5. Allow the download to finish. A **Download complete** pop-up confirms how many recordings were downloaded, lists the completed MP4 names and shows the destination folder. If some recordings failed, the dialog identifies a partial completion. The newest completed recording is automatically selected in Highlight Generation and Full Match. Use **Stop** to cancel discovery, metadata scanning or a transfer. Completed downloads are retained; the downloader can be run again and existing files are checked so you do not normally need to download them again.

The downloader also retrieves the Falcon sidecars used for highlight timing. Keep the MP4 and its sidecars together in the expected date/`.data` layout. Do not rename or delete the `.mark`, `.track` or `.vdata` files before highlight creation.

### Camera/network security

The Falcon's local-network download interface is not intended to be exposed to the public internet. The existing downloader manual records that videos may be downloadable by other devices on the same Wi-Fi while the camera is connected. Use a trusted private network, avoid public Wi-Fi, and do not port-forward the camera. This is an independent reverse-engineered downloader, not an official XbotGo service.

## 4. Highlight Generation

1. Select the original Falcon MP4 in **Select a downloaded Falcon recording**. Browse to the MP4 inside the match's `Raw Files` folder. A newly downloaded recording is initially selected in both Highlight Generation and Full Match Generation; changing either selection afterwards does not change the other.
2. Enter the **Match / Video name**. The Highlights name drives the combined Highlights filename. When you edit it, the same value is copied into the Full Match name as a starting value; the Full Match name can then be edited independently.
3. Use **Edit marker points** to edit timestamps, add click markers or remove points. Select a marker and choose **Play clip** to preview the segment using the saved pre/post durations. **Save marker edits** stores a separate per-recording overlay; **Save and close** performs the same save/preview refresh and closes the editor. **Restore original** discards the overlay and returns to the camera's original `.mark` data. The original Falcon sidecar is never modified.
4. Click **Preview planned highlights** when first loading a recording or after changing the recording. You do not need to click it again after saving marker edits or restoring the original points.
5. Check the proposed clip windows and settings in **Settings → Highlight Generation**. Typical settings are 10 seconds before a marker, 3 seconds after, an 8-second merge gap, a 0.15-second track matching tolerance and a required track file. The editor creates Falcon click markers; custom marker-type selection is not offered.
6. From Match Workflow, **Create Combined Highlights** automatically generates individual clips and then exports the combined video. Existing clips are replaced only after you confirm when the saved overwrite preference is disabled. In the manual Highlight Generation tab, **Create highlight clips** remains available on its own. Use **Stop clips** to cancel; completed clips remain and the incomplete clip is removed.
7. Review the output in the configured **Highlights Clips** folder. A JSON manifest can record marker times, tracking frame matches, clip windows and output filenames.
8. When individual clips are ready, use **Export combined highlights** on this same tab to create the combined highlights video.

### How marker validation works

The `.mark` file supplies marker events. The `.track` file is used to validate marker timing against the recorded frame timeline. With the default configuration, a matching tracking frame must be within 0.15 seconds. If the marker/track relationship is outside the configured tolerance, the program stops with an error rather than silently cutting the wrong moment.

The standalone highlights engine supports `accurate` encoding and `copy` mode. Accurate mode re-encodes clips for frame-accurate boundaries. Copy mode is faster but may snap boundaries to nearby keyframes. The suite's saved configuration normally uses accurate mode.

### Combined Highlights

1. From Match Workflow, use **Create Combined Highlights** to generate the clips and combined video in sequence. For a manual export, make sure individual highlight clips already exist in the match's `Highlights Clips` folder.
2. Confirm the **Match / Video name** on the Highlight Generation tab.
3. In **Settings → Combined Highlights**, select intro/outro videos, background music, audio and transition options. The optional **Try NVIDIA GPU (NVENC)** setting is off by default; enabling it first runs a one-second compatibility encode. See [Optional NVIDIA encoding](#optional-nvidia-encoding-for-combined-highlights) before using it for production.
4. Set transition type and duration, background music volume and fade-out, target bitrate and thumbnail time.
5. Keep **Delete individual clips after successful export** disabled unless you deliberately want the individual source clips removed after a successful combined export.
6. Click **Export combined highlights**. Use **Stop highlights** to cancel the export; the incomplete build file is removed and a previous completed export is preserved. The combined file is saved in the match folder as `Highlights - <match name>.mp4`, with a JPG thumbnail beside it.

## 5. Full Match Generation

The Full Match Generation tab is a standalone workflow. It has its own Falcon recording field and Match / Video name, and both are saved independently in the `full_match` configuration section. When a new recording is downloaded, the suite initially places that MP4 in both recording fields. After that, selecting or changing a recording on either tab does not change the other tab. Editing the Highlight Generation name copies it into the Full Match name as a starting value; you can then change the Full Match name independently. Individual clip generation and combined highlights export remain on Highlight Generation.

### Configure Full Match

Open **Settings → Full Match Generation** and set:

- Intro video 1 (optional);
- Intro video 2 / animated squad list (optional);
- Outro video (optional);
- Audio mode: **None**, **Original**, or **Background**;
- Background music file and volume if Background is selected;
- Export mode: **Original Quality** or **YouTube Optimised**;
- YouTube target video bitrate (the tested baseline is 27,700 kbps);
- graphic preparation preset/CRF and JPG thumbnail time.

The segments are ordered as intro 1, intro 2, the full Falcon recording, then the outro. Omit any graphic whose field is blank. All segments are prepared to match the target timeline before joining.

### Choose an export mode

**Original Quality** attempts to preserve the original Falcon video stream by stream copy where compatible. Intro/outro graphics are prepared to match the source codec/profile. The original Falcon video is deliberately not re-encoded in this mode. This is the choice when preserving the camera's original stream is the priority.

**YouTube Optimised** produces H.264 High, 4K/30 fps (when the source is 4K/30), `yuv420p`, Rec.709/BT.709 output at the configured bitrate. The stable v2.3.13 NVIDIA route uses NVDEC for Falcon HEVC decoding and NVENC for H.264 encoding. The final MP4 retains Fast Start (`moov` index at the beginning). This mode re-encodes the video and is lossy, although the tested bitrate/format produced a result the operator judged visually acceptable.

### Audio modes

- **None** — no audio stream in the final Full Match MP4. This is the audio mode used for the v2.3.13 performance benchmark.
- **Original** — uses the Falcon recording's original audio, delayed so it starts after the intro segments.
- **Background** — loops the selected music file, applies the configured volume and fades the audio out at the end.

### Export and verify

1. Save the Full Match settings.
2. Click **Export Full Match**. Use **Stop Full Match** to cancel an active render; an incomplete working output is removed and an earlier completed export is preserved.
3. Monitor the percentage, current stage, elapsed time, stage progress, FPS and throughput.
4. In Task Manager, the NVIDIA **Video Decode** and **Video Encode** graphs should both become active during the main Falcon segment when the hardware path is in use.
5. Wait for the completion dialog. It should confirm the MP4 and JPG thumbnail locations.
6. Play the MP4 from beginning to end and check intro/outro transitions, picture, duration and audio selection before uploading.

The final export is written to the match folder (the parent of `Raw Files`). Individual temporary segments are created in a temporary work folder and should be cleaned up by the exporter after completion.

## 6. Thumbnail Frame Picker

The Thumbnail Frame Picker is independent of the automatic thumbnail generated at the end of a Full Match or combined-highlights export. Select an MP4, enter a frame time in seconds or move the slider, select **Preview selected frame**, then choose **Generate JPG**. The JPG is saved beside the selected MP4. FFmpeg and FFprobe must be available on `PATH` for this tool; FFplay is used for clip preview.

### Optional NVIDIA encoding for Combined Highlights

Open **Settings → Combined Highlights** and enable **Try NVIDIA GPU (NVENC)** to test hardware H.264 encoding for the final combined video. This is optional and disabled by default so existing exports keep using the known CPU `libx264` encoder. When enabled, the suite encodes a one-second sample from a real highlight before the main render. If the installed FFmpeg build or driver cannot complete that test, it logs a warning and continues with CPU encoding. The transitions, scaling, frame-rate conversion and audio mixing still run on the CPU.

The output resolution, frame rate, pixel format, configured average bitrate, peak bitrate, buffer size and audio settings are retained. NVENC and libx264 are different encoders, however, so matching those settings does not guarantee identical visual quality. Compare an NVENC test export with the CPU reference before deciding to leave the option enabled. Turning the option off restores the existing CPU export path.

## 7. Settings

The Settings tab contains four sub-tabs, named to match the work areas:

- **Camera Download** — days-back search window, optional camera IP, one-off rescan option and downloader language.
- **Highlight Generation** — pre/post marker duration, merge gap, optional start markers, track validation tolerance, require track file, overwrite policy and output folder. Falcon click markers are the standard event type.
- **Combined Highlights** — graphics, transition, music, original audio, volume/fade, output name, bitrate, thumbnail time and whether to delete clips after export.
- **Full Match Generation** — graphics, audio mode, export mode, YouTube bitrate, graphic preset/CRF and thumbnail time.

The suite stores these values in `football_suite_config.json` beside the top-level launcher. See [Configuration Reference](CONFIGURATION.md).

## 8. Logs

The Logs tab shows camera discovery and download progress, individual clip-generation messages, Combined Highlights progress milestones, export commands, media profiles, progress stages, throughput and error details. The persistent log is written under `Suite Files/logs/football_suite.log`. Use **Select all** and Ctrl+C to copy the displayed diagnostics, **Clear display** to clear the on-screen view (the log file is retained), or **Open log file** to inspect the complete log.

When reporting a problem, share the relevant log section and the exact application/FFmpeg versions. Review logs before publishing them: they can include local absolute file paths and match names.

## Suggested match workflow

1. Connect the Falcon to trusted Wi-Fi and download the match.
2. Check that the original MP4 and `.data` sidecars are present.
3. Select the recording and enter the Match / Video name in Match Workflow.
4. Review each marker and play its pre/post clip; adjust marker times as needed, then choose Save and close.
5. Click Create Combined Highlights. The workflow generates individual clips and then exports the combined video, with progress visible on the same tab.
6. Optionally export the Full Match from its own card in Match Workflow.
7. Use Thumbnail Frame Picker for any additional/manual JPG frame selection.
8. Play both final MP4 files, check thumbnails and confirm the intended audio mode was used.
9. Back up the match folder before deleting source recordings or sidecars.


### Camera download support files

Earlier downloader builds wrote a hidden `.falcon_sync.json` state file inside each match’s `Raw Files` folder. It was local to that match folder, so it could not be reused for the next match, and it could retain a DHCP address that might later be assigned to another device. The current downloader no longer writes this file and removes an older copy the next time that `Raw Files` destination is searched. The current camera IP and date-scan results stay in memory only for the current search. The suite also no longer writes an extra `<match_id>.match.json` copy into the recording folder. The `.mark`, `.track` and `.vdata` recording sidecars remain important for highlight generation. Marker edits are saved in a separate `<video-stem>.mark.edits.json` file; the original Falcon `.mark` sidecar is left unchanged. Use **Edit marker points** to add, edit timestamps, remove, save or restore marker points. The editor adds click markers and no longer exposes a marker-type selector. Saving marker edits or restoring the original markers automatically rebuilds the planned-clips list; you no longer need to click **Preview planned highlights** again.