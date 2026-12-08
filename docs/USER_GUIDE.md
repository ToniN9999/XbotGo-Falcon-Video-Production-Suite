# User Guide

This guide describes the six tabs in the Football Match Production Suite v2.3.13 and a typical end-to-end match workflow.

## Before starting

- Put the XbotGo Falcon and the computer on the same trusted home/local Wi-Fi network.
- Use the XbotGo mobile app to connect the Falcon to that Wi-Fi network. The camera must be powered on and joined to the network; keep it connected to a charger while downloading large recordings.
- Make sure Python, FFmpeg and FFprobe are installed as described in [Installation](INSTALLATION_WINDOWS.md).
- Make sure the destination drive has enough free space. A 4K match recording can be tens of gigabytes, and exports require additional temporary and output space.

## 1. Camera & Downloads

1. Enter a **Recording destination** (the parent folder in which match folders will live).
2. Enter a **New match folder name**. Use a simple folder name such as `U10 vs Example FC`; do not enter a full path or characters Windows does not allow in filenames.
3. Click **Open Falcon downloader**. The suite creates the match folder and its `Raw Files` subfolder, then opens the downloader window.
4. Use **Search videos** to discover recordings available on the Falcon.
5. Choose **Download missing** to download recordings not already present, or select individual rows and choose **Download selected**.
6. Allow the download to finish. The downloader can be stopped and rerun; existing files are checked so you do not normally need to download them again.

The downloader also retrieves the Falcon sidecars used for highlight timing. Keep the MP4 and its sidecars together in the expected date/`.data` layout. Do not rename or delete the `.mark`, `.track` or `.vdata` files before highlight creation.

### Camera/network security

The Falcon's local-network download interface is not intended to be exposed to the public internet. The existing downloader manual records that videos may be downloadable by other devices on the same Wi-Fi while the camera is connected. Use a trusted private network, avoid public Wi-Fi, and do not port-forward the camera. This is an independent reverse-engineered downloader, not an official XbotGo service.

## 2. Highlights

1. Select the original Falcon MP4 in the **Select a downloaded Falcon recording** field. Browse to the MP4 inside the match's `Raw Files` folder.
2. Click **Preview planned highlights** first. The application reads the marker sidecar and checks event times against tracking data.
3. Check the proposed clip windows and settings in **Settings → Highlights**. Typical settings in the v2.3.8 configuration baseline are 10 seconds before a marker, 3 seconds after, `click` marker type, an 8-second merge gap, accurate encoding and a required track file.
4. Click **Create / complete highlight clips**. Existing clips are checked so a run can complete missing clips without automatically overwriting them when overwrite is disabled.
5. Review the output in the configured **Highlights Clips** folder. A JSON manifest can record marker times, tracking frame matches, clip windows and output filenames.

### How marker validation works

The `.mark` file supplies marker events. The `.track` file is used to validate marker timing against the recorded frame timeline. With the default configuration, a matching tracking frame must be within 0.15 seconds. If the marker/track relationship is outside the configured tolerance, the program stops with an error rather than silently cutting the wrong moment.

The standalone highlights engine supports `accurate` encoding and `copy` mode. Accurate mode re-encodes clips for frame-accurate boundaries. Copy mode is faster but may snap boundaries to nearby keyframes. The suite's saved configuration normally uses accurate mode.

## 3. Combined highlights

1. Make sure individual highlight clips already exist in the match's `Highlights Clips` folder.
2. Set the shared **Match / video name** in the Match Production tab or the corresponding shared name field.
3. In **Settings → Combined Highlights**, select any intro 1, intro 2, outro, background music, audio and transition options.
4. Set transition type and duration, background music volume and fade-out, target bitrate, encoding settings and thumbnail time.
5. Keep **Delete clips after export** disabled unless you deliberately want the individual source clips removed after a successful combined export.
6. Click **Export combined highlights**. The combined file is saved in the match folder as `Highlights - <match name>.mp4`, with a JPG thumbnail beside it.

## 4. Match Production / Full Match

The Match Production tab shares the recording and match name with the Highlights tab.

### Select the source and match name

1. Choose the original Falcon MP4 in **Falcon recording**.
2. Enter the **Match / video name**. The Full Match and combined-highlights filenames update from this name.
3. Choose the action: create individual highlights, export combined highlights, or export Full Match.

### Configure Full Match

Open **Settings → Full Match** and set:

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
2. Click **Export Full Match**.
3. Monitor the percentage, current stage, elapsed time, stage progress, FPS and throughput.
4. In Task Manager, the NVIDIA **Video Decode** and **Video Encode** graphs should both become active during the main Falcon segment when the hardware path is in use.
5. Wait for the completion dialog. It should confirm the MP4 and JPG thumbnail locations.
6. Play the MP4 from beginning to end and check intro/outro transitions, picture, duration and audio selection before uploading.

The final export is written to the match folder (the parent of `Raw Files`). Individual temporary segments are created in a temporary work folder and should be cleaned up by the exporter after completion.

## 5. Settings

Settings are grouped into:

- **Highlights** — pre/post marker duration, merge gap, marker types, track validation tolerance, require track file, overwrite policy and output folder.
- **Combined Highlights** — graphics, transition, music, original audio, volume/fade, output name, bitrate, thumbnail time and whether to delete clips after export.
- **Full Match** — graphics, audio mode, export mode, YouTube bitrate, graphic preset/CRF and thumbnail time.

The suite stores these values in `football_suite_config.json` next to the application. See [Configuration Reference](CONFIGURATION.md).

## 6. Logs and Info & Help

- **Logs** shows export commands, media profiles, progress stages, throughput and error details. The persistent log is written under `logs/football_suite.log`.
- **Info & Help** gives a concise overview of the tabs and output folders.

When reporting a problem, share the relevant log section and the exact application/FFmpeg versions. Review logs before publishing them: they can include local absolute file paths and match names.

## 7. Thumbnail Frame Picker

The Thumbnail Frame Picker is independent of the automatic thumbnail generated at the end of a Full Match or combined-highlights export. Select an MP4, enter a frame time in seconds or move the slider, preview it, and generate a JPG. The JPG is saved beside the selected MP4. FFmpeg and FFprobe must be available on `PATH` for this tool; FFplay is used for clip preview.

## Suggested match workflow

1. Connect the Falcon to trusted Wi-Fi and download the match.
2. Check that the original MP4 and `.data` sidecars are present.
3. Preview planned highlights.
4. Generate individual clips and review them.
5. Export combined highlights if required.
6. Configure and export the Full Match.
7. Play both final MP4 files, check thumbnails and confirm that the intended audio mode was used.
8. Back up the match folder before deleting source recordings or sidecars.
