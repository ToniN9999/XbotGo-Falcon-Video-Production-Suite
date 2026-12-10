# FFmpeg runtime dependency

**FFmpeg is required** for video processing, media probing and playback preview. The suite uses:

- `ffmpeg.exe` for video/audio processing;
- `ffprobe.exe` for media metadata and validation;
- `ffplay.exe` for the in-app clip preview.

From the main application folder, open PowerShell and run `powershell -NoProfile -ExecutionPolicy Bypass -File '.\Suite Files\Install-FFmpeg.ps1'`. It downloads the exact Windows build originally validated with the v2.3.13 Full Match workflow and subsequently tested with v2.4.8 Combined Highlights NVENC from the upstream FFmpeg-Builds release, verifies its SHA-256 checksum, and installs the complete `bin` contents into:

```text
tools/ffmpeg/bin/
```

The install script also preserves the `LICENSE.txt` supplied with the third-party build. Do not remove it. The binaries themselves are not committed to the source repository.

For manual installation, use the pinned upstream asset and copy its complete `bin` directory into `tools/ffmpeg/bin/`:

- Release: https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-11-28-13-45
- Archive: `ffmpeg-n8.1.3-1004-g8524289d26-win64-gpl-8.1.zip`
- SHA-256: `0e0d8bf362390c7cb997979d8826131abc9b6f98bb7cf4ae579db417fa074139`

FFmpeg is a separate third-party project. Its included licence and the upstream project's licensing terms apply to the downloaded build; see `ffmpeg/LICENSE.txt` after installation and https://ffmpeg.org/legal.html.
