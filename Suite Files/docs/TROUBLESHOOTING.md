# V5.0.0 – Troubleshooting

Use the application Logs page first. It contains application and background-task diagnostics. The persistent log is normally stored at Suite Files\logs\football_suite.log. Remove personal paths, usernames, match names and network details before sharing logs publicly.

## Application does not start

1. Confirm that you extracted the ZIP; do not run from inside the ZIP preview.
2. Confirm that Football Match Production Suite.bat and Suite Files\main.py exist.
3. Open PowerShell and run:

   ~~~powershell
   python --version
   python -c "import PySide6; print(PySide6.__version__)"
   ~~~

4. Python must be version 3.10 or later and PySide6 must import successfully.
5. If PySide6 is missing, open PowerShell in the application folder and run:

   ~~~powershell
   python -m pip install -r ".\Suite Files\requirements.txt"
   ~~~

6. If the launcher cannot find Python, repair the Python installation and enable Add Python to PATH. Open a new terminal after changing PATH.
7. Install the application in a folder where the current Windows user can write the configuration file and logs.

## FFmpeg, FFprobe or FFplay not found

- Run the supplied installer from the project root:

  ~~~powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
  ~~~

- Check that ffmpeg.exe, ffprobe.exe and ffplay.exe exist under Suite Files\tools\ffmpeg\bin.
- Keep any DLL files supplied beside the executables.
- Check the Logs page for the exact executable path selected by the application.
- Do not copy only the EXE files from a shared FFmpeg build.

## Falcon camera not found

- Confirm the Falcon is powered on and connected to the same trusted Wi-Fi/LAN as the PC.
- The phone being paired with the camera does not by itself prove that the camera has joined the PC's network.
- Avoid guest Wi-Fi, VLANs or wireless client isolation that prevent devices communicating with one another.
- Temporarily disconnect a VPN if it changes Windows routing or hides the local Wi-Fi subnet.
- Leave Preferred Falcon IP blank for automatic discovery. If you know the current camera address, enter it and search again.
- Do not port-forward the camera or expose its local download interface to the public internet.

## Falcon is found but no recordings are listed

- Check that the camera contains recordings within the selected search period.
- Confirm the camera's date/time is correct.
- Enable Rescan all recordings to request a fresh scan.
- Open Logs and inspect the latest Camera Download search for Falcon validation, date-folder and request errors.
- Confirm that the selected destination is writable and has sufficient free space.

## Download fails or stops

- Check that the Falcon remains powered and connected to Wi-Fi.
- Check the PC's network connection and available destination disk space.
- Use the downloader's Resume action when it is enabled for the selected recording.
- Do not rename or move partially downloaded files while a transfer is active.
- Review the relevant task details in Logs before retrying.

## Marker or track data is missing

- Select the original Falcon MP4, not an exported or re-encoded copy.
- Keep the MP4 and its matching Falcon sidecar files in the expected folder structure.
- Confirm that the .mark and .track files for the recording were downloaded.
- Check Logs for marker parsing and track matching diagnostics.
- If track validation is required in Settings, the application stops when required tracking data is missing or cannot be matched within the configured tolerance. Do not increase the tolerance without understanding the mismatch.

## Preview does not play

- Confirm FFplay and FFprobe are installed under the local FFmpeg folder.
- Try a different point in the recording and check whether the original MP4 plays in another media player.
- Close other applications that may be holding the recording open.
- Check Logs for the preview command and any media decoding error.

## Combined Highlights fails

- Confirm individual clips were generated successfully and exist in the configured Highlights Clips output folder.
- Check the selected Home/Away profile and corresponding Highlight Intro, Squad Intro and Outro paths.
- Confirm that optional music files exist and can be read.
- Check that the destination drive has sufficient free space and that the output MP4 is not open in another application.
- Review the Combined Highlights task error in Logs before retrying.

## Full Match fails or uses CPU fallback

- Confirm the selected source MP4 and all required graphics are available.
- Check the Home/Away Full Match Intro, shared Squad Intro and Outro paths.
- Check Logs for the selected FFmpeg executable, hardware preflight and fallback reason.
- NVIDIA acceleration requires a compatible GPU, driver and FFmpeg build. If the hardware test fails, the application may use its software encoding fallback.
- To inspect the pinned FFmpeg capabilities, run:

  ~~~powershell
  $ffmpeg = Join-Path $PWD "Suite Files\tools\ffmpeg\bin"
  & "$ffmpeg\ffmpeg.exe" -hide_banner -hwaccels
  & "$ffmpeg\ffmpeg.exe" -hide_banner -encoders | findstr /i h264_nvenc
  ~~~

- Do not force an unsupported NVENC route. A software fallback is preferable to an export that fails or produces an invalid file.

## Export appears stuck near completion

- Check whether FFmpeg is still running and whether the output or temporary file is growing.
- MP4 finalisation and Fast Start processing can involve substantial disk I/O after the main video-render stage.
- Inspect the current task and Logs before cancelling. Do not delete active temporary files while the exporter is running.

## Settings appear to have reset

- Confirm that you launched the intended extracted copy of the application.
- Find football_suite_config.json beside that copy's launcher.
- Close the application before restoring a backup.
- Restore the most recent known-good backup and restart the suite.
- Do not share a personalised configuration file publicly; it can contain local file paths.

## Where to find diagnostic information

- Application version: About page and application logs.
- Application log: Suite Files\logs\football_suite.log.
- Configuration: football_suite_config.json beside the launcher.
- FFmpeg runtime: Suite Files\tools\ffmpeg\bin.
- Test the FFmpeg executables directly using the commands in the installation guide.

## What to include in a bug report

1. Application version.
2. Windows version.
3. Exact page and action that failed.
4. Exact error message.
5. Relevant Logs excerpt.
6. FFmpeg version and GPU/driver details if export acceleration is involved.
7. Whether the source MP4 plays normally.

Remove personal paths, usernames, match names and identifying network information before posting logs.
