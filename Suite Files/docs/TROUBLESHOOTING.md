# Troubleshooting

## The application does not open

- Confirm Python 3.9+ is installed: `python --version`.
- Confirm Tkinter is available: `python -m tkinter`.
- Run `Football Match Production Suite.bat` from the extracted application folder.
- If the batch file says Python was not found, repair the Python installation and enable PATH integration.
- Run from a folder where the current Windows user has write access.

## FFmpeg or FFprobe not found

- Confirm `tools\ffmpeg\bin\ffmpeg.exe` and `ffprobe.exe` exist, or that the FFmpeg `bin` folder is in Windows `PATH`.
- Open a new PowerShell window and run `ffmpeg -version` and `ffprobe -version`.
- Use the supplied `.bat` launcher so the local bundled `tools\ffmpeg\bin` folder is placed first in PATH.
- Keep all DLLs supplied beside the FFmpeg executables.

## Falcon camera not found

- Confirm the Falcon is powered on and has joined the same private Wi-Fi/LAN as the PC. It is not enough for the phone and camera to be paired if the camera has not joined the home network.
- Wait briefly after powering on the camera for it to connect to Wi-Fi.
- Check that the PC is not on a guest network or VLAN that blocks device-to-device traffic; disable wireless client isolation for the trusted network if appropriate.
- Use the optional camera IP field only when automatic discovery cannot find the device and you know its current local IP.
- Do not port-forward the camera or connect it to public Wi-Fi.

## Falcon found, but no recordings are listed

- Open the Logs tab or `Suite Files\logs\football_suite.log` and find the latest `Camera Download` search.
- Check the `Local IPv4 networks to scan` line. On Windows v2.4.1 and later enumerates IPv4 adapters as well as hostname/default-route addresses; confirm the subnet used by the PC's Wi-Fi adapter is included.
- If a Falcon IP is reported, check the `Date-folder check` HTTP results. Existing day folders are recognised by HTTP 200 or 403. HTTP 404 means that date folder was not present at the tested address. Request failures or unexpected status codes are now surfaced as errors rather than being reported as an ordinary empty recording list.
- If the camera IP is known, enter it in Settings → Camera Download and search again. The manually configured address is tested independently from the recording-date check.
- Enable **Rescan all recording days** to bypass previously cached metadata results. The setting is now saved between launches.
- Confirm the Falcon's clock/date is correct and that it has recordings on the dates being searched.

If the search still fails, use Logs → Select all and share the lines beginning `Camera Download:`. Remove any private paths or identifying network details before sharing them publicly.

## No marker-based highlights / sidecar error

- Select the original Falcon MP4, not a previously exported MP4.
- Check for the matching `.mark` and `.track` files in the expected `.data` sidecar folder.
- Keep the MP4 filename and sidecar filename relationship intact.
- If the track file is required, the application will stop when it is missing or when marker timing cannot be matched within the configured tolerance. Do not simply increase the tolerance without investigating the sidecar format.
- Try **Preview planned highlights** before generating clips.

## NVENC unavailable / Full Match falls back

- Confirm your NVIDIA driver is installed and the GPU supports the requested codec/acceleration combination.
- Check the FFmpeg build exposes the required features:

```powershell
ffmpeg -hide_banner -hwaccels | findstr /i cuda
ffmpeg -hide_banner -encoders | findstr /i h264_nvenc
ffmpeg -hide_banner -filters | findstr /i hwdownload
```

- Inspect the Logs tab for the FFmpeg version, smoke-test result and fallback message.
- A build can show FFmpeg version output yet lack a compatible NVENC encoder or CUDA hardware support. Replacing FFmpeg may help, but validate it with a short recording first.
- **Known GTX 1050 Ti mismatch:** if the log says `Required: 13.1 Found: 13.0`, the system FFmpeg is newer than the NVENC API supported by the installed driver. Do not try to force NVENC or update the driver beyond its supported branch. Run `powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"`, restart the suite, and check that Logs identifies `Suite Files\tools\ffmpeg\bin\ffmpeg.exe` as the selected executable.
- The release keeps a software fallback so an export can still complete when GPU acceleration is unavailable. The Logs tab now marks this fallback as a **WARNING**; it does not mean GPU encoding or decoding was used.
- During the main Full Match stage, inspect Task Manager → Performance → GPU → Video Decode and Video Encode. A sustained rise in both graphs is the expected signature for the tested NVDEC/NVENC pipeline.

## `auto_scale` / CUDA format negotiation errors

The known-good v2.3.13 pipeline does not send CUDA frames straight into NVENC. It uses:

```text
-hwaccel cuda -hwaccel_output_format cuda
-vf hwdownload,format=nv12
-c:v h264_nvenc -pix_fmt nv12
```

The explicit `hwdownload,format=nv12` step is intentional. Do not remove it or replace it with a direct CUDA-frame handoff unless the alternative is tested against the target FFmpeg build and GPU.

## Full Match takes a long time near the end

- The final output retains `+faststart` to place the MP4 index at the beginning of the file. FFmpeg performs additional finalisation work; GPU utilisation can drop while disk I/O continues.
- v2.3.13 combines segment joining and the final Fast Start output into a single stream-copy command for `audio_mode=none`, avoiding the separate intermediate join followed by another remux.
- Do not remove Fast Start for the production YouTube export. It is a deliberate compatibility requirement for this project.
- Check whether the final `.partial.mp4` or output file is still growing and whether FFmpeg remains active before deciding that the export is hung.

## Combined highlights fails

- Generate individual clips first; the combined exporter expects MP4s under the match's `Highlights Clips` folder.
- Check intro/outro and music paths in Settings.
- Check the selected video/match name and ensure the output is not locked by a media player.
- If a previous run is incomplete, inspect the Logs tab before deleting temporary files.

## Output duration or segments fail verification

- Keep the original Falcon MP4 unmodified.
- Check that every graphic and the source recording can be probed by FFprobe.
- Do not manually re-encode individual source segments to different resolutions or frame rates.
- Provide the log section containing `Prepared segment`, `FFmpeg command`, and the verification error. Remove private paths or match names before sharing publicly.

## Configuration appears to have reset

- Close the app.
- Find `football_suite_config.json` beside the application that was actually launched.
- Restore your last known-good backup.
- Check that you are not starting a different extracted copy of the suite.
- Never upload a personalised config file to a public repository.

## What to include in a bug report

- App version from the title bar and application log;
- FFmpeg version and relevant capability checks;
- Windows version and GPU/driver details if hardware acceleration is involved;
- the relevant log excerpt and the exact action that produced the issue;
- a description of whether the MP4 plays and its FFprobe metadata.

Before sharing logs, remove personal paths, usernames, music paths and match names.


## Falcon is not discovered

- Confirm that the Falcon is powered on and connected to the same Wi-Fi/LAN as the PC.
- Temporarily disconnect work or consumer VPN software while discovering the camera; a VPN can change Windows routing or hide the local Wi-Fi subnet.
- In Logs, inspect the `Local IPv4 networks to scan` line. The subnet containing the Falcon must be included.
- If the camera's DHCP address has changed, the downloader validates its saved IP before use and should continue with network discovery when it is stale. You can also enter the current camera IP under Settings → Camera Download.
- A device answering HTTP or nginx is not sufficient to identify a Falcon. The discovery check validates the Falcon SD-card metadata resource before accepting a device.