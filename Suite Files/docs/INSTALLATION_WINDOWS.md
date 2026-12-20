# V5.0.0 – Installation on Windows

This guide explains how to install and start the native Qt V5.0.0 XbotGO Football Match Production Suite on a new Windows PC. Follow the steps in order. You do not need Git or a development environment if you use the ZIP download.

## 1. System requirements

- Windows 10 or Windows 11, 64-bit.
- Python 3.10 or later.
- Internet access to download application dependencies and the FFmpeg runtime.
- A writable installation folder, such as C:\Apps\XbotGO Football Match Production Suite. Avoid protected locations such as Program Files because the application stores its local configuration beside the launcher.
- Sufficient disk space for camera recordings and video exports. 4K recordings and temporary export files can require substantial free space.
- For camera downloads, the PC and XbotGo Falcon must be connected to the same trusted local network.

NVIDIA GPU acceleration is optional. The application has a software encoding path when a compatible hardware-encoding route is unavailable.

## 2. Download and extract the application

1. Open https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite.
2. Select Code → Download ZIP.
3. Extract the ZIP to a normal writable folder, for example C:\Apps\XbotGO Football Match Production Suite.
4. Open the extracted folder. It should contain Football Match Production Suite.bat, README.md and the Suite Files folder.

Do not run the application from inside the ZIP preview.

## 3. Install Python

1. Download Python for Windows from https://www.python.org/downloads/windows/.
2. Install Python 3.10 or later.
3. Enable Add Python to PATH in the installer.
4. Complete the installation.
5. Open a new PowerShell window and run:

   ~~~powershell
   python --version
   ~~~

6. Confirm that the reported version is 3.10 or later.

If Windows cannot find python, rerun the Python installer and enable PATH integration. Close and reopen PowerShell after changing PATH.

## 4. Install the application dependency

The V5 application uses PySide6 for its native Qt interface.

Open PowerShell in the extracted project folder. Install the dependency:

~~~powershell
python -m pip install -r ".\Suite Files\requirements.txt"
~~~

Confirm that PySide6 imports:

~~~powershell
python -c "import PySide6; print(PySide6.__version__)"
~~~

If this fails, check that the correct Python installation is on PATH and repeat the installation command. Use the same interpreter for both commands.

## 5. Install FFmpeg, FFprobe and FFplay

FFmpeg is required for media probing, video processing, export and preview playback.

1. Open PowerShell in the extracted project folder.
2. Run:

   ~~~powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
   ~~~

3. Allow the script to download and install the pinned Windows build.
4. Confirm the installer reports successful completion.

The installer places the complete FFmpeg bin directory under Suite Files\tools\ffmpeg\bin. It installs ffmpeg.exe, ffprobe.exe, ffplay.exe, any companion DLL files and the vendor-supplied licence file. It verifies the archive SHA-256 before extraction. Do not copy only the executable files from a build that includes DLLs.

The pinned build and checksum are documented in [tools/README.md](../tools/README.md). FFmpeg is a separate third-party project; its licence terms apply to the downloaded binaries.

### Verify the FFmpeg tools

In PowerShell, run:

~~~powershell
$ffmpeg = Join-Path $PWD "Suite Files\tools\ffmpeg\bin"
& "$ffmpeg\ffmpeg.exe" -hide_banner -version
& "$ffmpeg\ffprobe.exe" -hide_banner -version
& "$ffmpeg\ffplay.exe" -hide_banner -version
~~~

All three commands should display version information. If a command fails, rerun the installer and check that the files exist in the folder above.

## 6. Launch the application

Double-click Football Match Production Suite.bat.

The launcher checks that the application entry point, Python and PySide6 are available. It adds the local FFmpeg directory to the process PATH and starts the Qt application with pythonw.exe when available.

The application version should display V5.0.0. If the launcher reports that PySide6 is missing, repeat Step 4 using the same Python interpreter that the launcher finds.

## 7. First launch and configuration

On first launch, the application creates football_suite_config.json beside the batch launcher. This file stores preferences and paths specific to this PC. It is intentionally excluded from the repository.

1. Open Settings.
2. In General, configure the Home and Away Highlight Intro, Full Match Intro, Squad Intro and Outro video paths as required.
3. In Highlights, check individual clip timing, track validation, output folder, Combined Export, transition, audio/music and thumbnail settings.
4. In Full Match, check the output mode, bitrate, audio options and thumbnail settings.
5. Open Camera Download and choose a recording destination. Set a preferred Falcon IP only if you know the camera's current address; leave it blank for automatic discovery.
6. Confirm that the output drive has enough free space.

Settings are saved automatically. See the [Configuration Reference](CONFIGURATION.md).

## 8. Connect the XbotGo Falcon

1. Power on the Falcon and connect it to a charger for long downloads.
2. Use the XbotGo mobile app and camera network settings to connect the Falcon to the same trusted Wi-Fi/LAN as the PC.
3. Ensure the PC is connected to that network, not a guest network that blocks device-to-device traffic.
4. Temporarily disconnect a VPN if it changes local network routing or prevents local discovery.
5. Open Camera Download and select Search recordings.
6. If discovery fails and you know the camera's current IP address, enter it in Preferred Falcon IP and search again.

Do not expose the camera's local download interface to the public internet or use port forwarding.

## 9. Make a first test

Use a short recording before processing a full match.

1. In Camera Download, search for recordings on the camera.
2. Select a short recording and download it. The MP4 and its Falcon sidecar data are needed for marker-based highlights.
3. Open Highlight Generation and select the downloaded original Falcon MP4.
4. Load and validate its marker/track data. Inspect the planned clip list.
5. Preview a planned clip.
6. Generate one or more individual clips and confirm they play.
7. If desired, create a Combined Highlights export.
8. Only after the short test succeeds, process a full match.

For detailed page instructions, see the [User Guide](USER_GUIDE.md).

## 10. Upgrade an existing installation

1. Finish or cancel active tasks and close the application.
2. Back up football_suite_config.json.
3. Back up important graphics, music, recordings and exports.
4. Extract the new application files over the existing installation, or use a separate folder for a side-by-side test.
5. Do not overwrite the local configuration, downloaded FFmpeg folder, recordings, sidecars, graphics, music or output files.
6. Start the new launcher and verify the version shown in the application.
7. Check configured paths before starting an export.

Keep the configuration file beside the launcher for the installation that uses it. Do not copy a PC-specific config file into the public repository.

## 11. What the repository does not contain

The source repository does not include personal football_suite_config.json files, Falcon recordings or marker/track sidecars, user-specific graphics or music, exports, runtime logs or FFmpeg executable binaries. The supplied installer downloads FFmpeg separately.

## 12. Installation checklist

- [ ] ZIP extracted to a writable folder.
- [ ] Python 3.10+ installed and available as python.
- [ ] PySide6 installed from Suite Files/requirements.txt.
- [ ] FFmpeg, FFprobe and FFplay installed and verified.
- [ ] Launcher starts and reports V5.0.0.
- [ ] Settings paths checked.
- [ ] Falcon and PC connected to the same trusted network.
- [ ] Short test recording downloaded and processed successfully.
