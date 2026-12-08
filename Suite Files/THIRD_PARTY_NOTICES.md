# Third-party notices

## FFmpeg

This application invokes FFmpeg as an external runtime dependency; it does not link to FFmpeg libraries. The Windows installer downloads the following third-party binary archive directly from the upstream FFmpeg-Builds release and verifies it before installation:

- Upstream project: https://github.com/FFmpeg-Builds/FFmpeg-Builds
- Release: `autobuild-2026-11-28-13-45`
- Asset: `ffmpeg-n8.1.3-1004-g8524289d26-win64-gpl-8.1.zip`
- SHA-256: `0e0d8bf362390c7cb997979d8826131abc9b6f98bb7cf4ae579db417fa074139`

The archive contains its own `LICENSE.txt`; the installer copies this file to `tools/ffmpeg/LICENSE.txt`. Keep that notice with the installed binaries. FFmpeg licensing depends on the options and components used to build a binary. Read the supplied licence and the upstream FFmpeg legal information at https://ffmpeg.org/legal.html. The FFmpeg binaries are not part of this application's MIT-licensed source code and are not committed to this repository.
