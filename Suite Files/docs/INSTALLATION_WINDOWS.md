# Installation on Windows

This guide installs the **V3 development preview (v3.0.0-alpha.8)** from the `v3` branch. Stable v2.4.8 remains on `main` and is the recommended production version until V3 has completed target-Windows testing. The V3 preview adds the Match Workflow tab and retains the same Python/Tkinter and FFmpeg runtime requirements. References to v2.3.13 and v2.4.8 below describe historical hardware validation, not the current branch version. The project uses Python's standard library and Tkinter; there are no third-party Python packages to install. FFmpeg is a separate multimedia dependency.

## 1. Download the project

Choose one:

- On GitHub, select **Code → Download ZIP**, then extract the ZIP to a normal writable folder, for example `C:\Apps\XbotGo-Falcon-Video-Production-Suite`.
- Or clone the repository with Git:

```powershell
git clone https://github.com/ToniN9999/XbotGo-Falcon-Video-Production-Suite.git
```

Do not install the application inside a protected Windows directory such as `C:\Program Files` unless you understand the write-permission implications; the suite writes its local configuration beside the launcher and logs inside `Suite Files\logs`. During camera discovery, keep the PC and Falcon on the same local network and disconnect a VPN that interferes with local subnet access.

## 2. Install Python and Tkinter

1. Download a current Windows Python installer from [Python.org](https://www.python.org/downloads/windows/).
2. Install Python 3.9 or newer. Use the standard Windows installer and enable **Add Python to PATH** (wording varies by installer).
3. Ensure Tcl/Tk and IDLE are included so that `tkinter` is available. This is normally included with the standard Windows installer.
4. Open a new PowerShell window and verify:

```powershell
python --version
python -m tkinter
```

The first command should report Python 3.9 or newer. The second should open a small Tk window. Close that test window.

If `python` is not recognised, rerun the Python installer and enable PATH integration, or use the Python launcher (`py -3`) from a terminal. The supplied batch launcher currently expects the `python` command.

## 3. Install the required FFmpeg runtime

**FFmpeg is required for the suite to work.** The application uses:

- `ffmpeg.exe` for video/audio processing;
- `ffprobe.exe` for media metadata, clip validation and export verification;
- `ffplay.exe` for the in-app clip playback preview.

The Full Match exporter prefers the local build at `Suite Files\tools\ffmpeg\bin`; the other modules resolve the executables through `PATH`. The supplied `Football Match Production Suite.bat` adds `Suite Files\tools\ffmpeg\bin` to `PATH` automatically when that directory exists.

### Recommended installation (automated)

1. Open PowerShell in the extracted project folder.
2. Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
```

3. Confirm the installer reports `FFmpeg installed successfully`.
4. Close and reopen the application.

The installer downloads the 188 MiB Windows static build originally validated with the v2.3.13 Full Match hardware workflow and subsequently used for the v2.4.8 Combined Highlights NVENC test on the GTX 1050 Ti. This pinned build exposes the NVENC API 13.0 and is preferred by the Full Match exporter when installed in `Suite Files\tools\ffmpeg\bin`. It verifies the SHA-256 checksum before extraction, installs the complete `bin` contents and copies the vendor-supplied `LICENSE.txt` beside the installed binaries. It does not require administrator rights when the project is in a writable folder. An existing local FFmpeg folder is backed up before replacement.

Pinned build:

```text
ffmpeg version n8.1.3-1004-g8524289d26-20261128
SHA-256 0e0d8bf362390c7cb997979d8826131abc9b6f98bb7cf4ae579db417fa074139
```

Upstream source release: [FFmpeg-Builds Auto-Build 2026-11-28](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-11-28-13-45).

### Manual installation (alternative)

Download the same asset from the upstream release above, extract it, and copy the complete `bin` directory into this layout:

```text
XbotGo-Falcon-Video-Production-Suite\
  Suite Files\
    tools\
      ffmpeg\
        bin\
          ffmpeg.exe
          ffprobe.exe
          ffplay.exe
          (any DLL files supplied beside the executables)
        LICENSE.txt
```

Do not copy only the `.exe` files from a shared build; keep any DLLs that the build ships beside them. Retain the `LICENSE.txt` supplied in the archive. FFmpeg is a separate third-party project; see [`tools/README.md`](../tools/README.md), [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md), and [FFmpeg's licensing page](https://ffmpeg.org/legal.html).

The original v2.3.13 Full Match hardware test used the pinned build above, which loaded NVENC API 13.0. The same pinned build was successfully used for the v2.4.8 Combined Highlights NVENC test. A different FFmpeg build may work, but it must be checked on the target PC before relying on GPU acceleration. For example, a newer FFmpeg build that requires NVENC API 13.1 will fall back to CPU encoding when the installed driver exposes API 13.0. When Full Match logs show an FFmpeg executable under a WinGet or other system directory, run `Install-FFmpeg.ps1` from the package and restart the suite; the Full Match exporter will then prefer the tested local build.

### Verify FFmpeg

Open PowerShell in the application folder after placing the tools in `Suite Files\tools\ffmpeg\bin`. The launcher adds that folder to PATH, but PowerShell does not inherit changes made by the batch file, so use this explicit temporary PATH for these checks:

```powershell
$env:Path = "$PWD\Suite Files\tools\ffmpeg\bin;$env:Path"
ffmpeg -hide_banner -version
ffprobe -hide_banner -version
ffplay -hide_banner -version
```

Check NVIDIA capability in the selected build:

```powershell
ffmpeg -hide_banner -hwaccels | findstr /i cuda
ffmpeg -hide_banner -encoders | findstr /i h264_nvenc
ffmpeg -hide_banner -filters | findstr /i hwdownload
```

For the tested NVDEC/NVENC route, the build must expose CUDA hardware acceleration, the `h264_nvenc` encoder, and the `hwdownload` filter. Actual availability also depends on the NVIDIA GPU and installed driver.

If you install FFmpeg somewhere else instead of `Suite Files\tools\ffmpeg\bin`, add its `bin` folder to the Windows user `PATH`, then sign out/restart terminals and the app so they inherit the updated path.

## 4. Start the application

Double-click:

```text
Football Match Production Suite.bat
```

The title bar should show **Football Match Production Suite v2.4.8**.

You can also start it from PowerShell in the project folder:

```powershell
$env:Path = "$PWD\Suite Files\tools\ffmpeg\bin;$env:Path"
& "$PWD\Football Match Production Suite.bat"
```

## 5. First-run setup

1. Open **Camera Download**.
2. Set the recording destination to a folder with sufficient free space.
3. Enter a match folder name, for example `U10 vs Example FC`.
4. Open **Settings** and choose the intro/outro videos, music and output quality you want.
5. Save the settings. The suite creates `football_suite_config.json` beside the top-level launcher on first launch.

The project repository and source package deliberately do not contain a real user's config file. A fresh installation creates a local settings file in the main folder on first launch and starts with in-code defaults.

## 6. NVIDIA hardware acceleration setup

The historical v2.3.13 Full Match YouTube Optimised workflow used the following hardware setup. The current v2.4.8 Combined Highlights NVENC test used the same target PC and pinned FFmpeg build:

- NVIDIA GeForce GTX 1050 Ti;
- NVIDIA driver shown as `32.0.15.8157` on the test PC;
- FFmpeg build shown above, with NVENC API 13.0;
- HEVC source recording at 3840×2160 and 30 fps.

The full-match source command uses CUDA hardware decoding (`-hwaccel cuda -hwaccel_output_format cuda`), downloads frames as NV12 (`hwdownload,format=nv12`), and encodes H.264 through `h264_nvenc`. This is not a zero-copy path: frames are transferred from GPU memory to system memory before NVENC encoding. That explicit transfer was the route validated on the GTX 1050 Ti after direct CUDA-frame negotiation failed in the tested FFmpeg build.

To confirm hardware decoding/encoding during a Full Match export, open Windows Task Manager → Performance → GPU and select the **Video Decode** and **Video Encode** graphs. Both should show activity during the main Falcon recording stage. The Logs tab should show a stage named similar to `NVDEC + NVENC (hwdownload/NV12): Falcon match recording`.

## 7. Upgrade an existing installation

1. Finish or cancel any active export and close the application.
2. Back up `football_suite_config.json` to another folder.
3. Extract the new source files over the existing application folder, allowing the application code files to be replaced.
4. **Do not overwrite your `football_suite_config.json`, `Suite Files\tools\ffmpeg` folder, recordings, sidecars, outputs or music/graphic assets.**
5. Start the application and check the title bar shows the intended version.
6. Check the settings tab and verify your paths and preferences before running a production export.

Keep a dated copy of every working config backup. Configuration is per installation and can contain absolute paths to assets on that PC.

## 8. What is not included in this repository

- FFmpeg executable binaries and DLLs (the installer downloads the pinned build when required);
- Falcon recordings and sidecar files;
- personalised `football_suite_config.json`;
- match-specific graphics, music, thumbnails, exports or logs.

This keeps the repository small, avoids publishing private media or machine-specific paths, and keeps third-party binary licensing separate while still providing a repeatable FFmpeg installation path.