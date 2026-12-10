# Installs the exact FFmpeg build originally validated with the v2.3.13 Full Match workflow and retested with v2.4.8 Combined Highlights NVENC.
# Requires Windows PowerShell 5.1 or later and an internet connection.

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ffmpegRoot = Join-Path $projectRoot 'tools\ffmpeg'
$destination = Join-Path $ffmpegRoot 'bin'
$downloadUrl = 'https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-28-13-45/ffmpeg-n8.1.3-1004-g8524289d26-win64-gpl-8.1.zip'
$expectedSha256 = '0e0d8bf362390c7cb997979d8826131abc9b6f98bb7cf4ae579db417fa074139'
$archiveName = 'ffmpeg-n8.1.3-1004-g8524289d26-win64-gpl-8.1.zip'
$tempRoot = Join-Path $env:TEMP ('XbotGo-Falcon-FFmpeg-' + [guid]::NewGuid().ToString('N'))
$archivePath = Join-Path $tempRoot $archiveName
$extractPath = Join-Path $tempRoot 'extract'

try {
    New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null
    Write-Host 'XbotGo Falcon Video Production Suite - FFmpeg setup' -ForegroundColor Cyan
    Write-Host 'This downloads the 188 MiB Windows build originally validated with v2.3.13 and retested with v2.4.8.'
    Write-Host 'The downloaded archive will be checksum-verified before installation.'
    Write-Host ''

    if (Test-Path -LiteralPath (Join-Path $destination 'ffmpeg.exe')) {
        $answer = Read-Host 'An FFmpeg installation already exists. Replace it? (Y/N)'
        if ($answer -notmatch '^(y|yes)$') {
            Write-Host 'Installation cancelled. Existing FFmpeg files were not changed.'
            return
        }
    }

    Write-Host 'Downloading FFmpeg from FFmpeg-Builds...' -ForegroundColor Yellow
    Invoke-WebRequest -Uri $downloadUrl -OutFile $archivePath -UseBasicParsing

    Write-Host 'Checking SHA-256...'
    $actualSha256 = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualSha256 -ne $expectedSha256) {
        throw "FFmpeg archive checksum mismatch. Expected $expectedSha256; received $actualSha256. The archive will not be installed."
    }

    Write-Host 'Extracting FFmpeg archive...'
    Expand-Archive -LiteralPath $archivePath -DestinationPath $extractPath -Force

    $ffmpegExe = Get-ChildItem -LiteralPath $extractPath -Filter 'ffmpeg.exe' -File -Recurse | Select-Object -First 1
    if (-not $ffmpegExe) {
        throw 'The downloaded archive did not contain ffmpeg.exe.'
    }
    $sourceBin = $ffmpegExe.DirectoryName
    foreach ($requiredFile in @('ffmpeg.exe', 'ffprobe.exe', 'ffplay.exe')) {
        if (-not (Test-Path -LiteralPath (Join-Path $sourceBin $requiredFile))) {
            throw "The downloaded FFmpeg build is missing $requiredFile."
        }
    }

    New-Item -ItemType Directory -Path $ffmpegRoot -Force | Out-Null
    if (Test-Path -LiteralPath $destination) {
        $backup = Join-Path $ffmpegRoot ('bin.backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
        Move-Item -LiteralPath $destination -Destination $backup
        Write-Host "Previous FFmpeg folder backed up to: $backup"
    }
    New-Item -ItemType Directory -Path $destination -Force | Out-Null
    Copy-Item -Path (Join-Path $sourceBin '*') -Destination $destination -Recurse -Force

    # Preserve the licence notice shipped with the third-party FFmpeg archive.
    $licenseFile = Get-ChildItem -LiteralPath $extractPath -Filter 'LICENSE.txt' -File -Recurse | Select-Object -First 1
    if ($licenseFile) {
        Copy-Item -LiteralPath $licenseFile.FullName -Destination (Join-Path $ffmpegRoot 'LICENSE.txt') -Force
    }

    $installedFfmpeg = Join-Path $destination 'ffmpeg.exe'
    $installedProbe = Join-Path $destination 'ffprobe.exe'
    $installedPlay = Join-Path $destination 'ffplay.exe'
    $ffmpegVersion = & $installedFfmpeg -hide_banner -version
    $ffmpegExit = $LASTEXITCODE
    $ffprobeVersion = & $installedProbe -hide_banner -version
    $ffprobeExit = $LASTEXITCODE
    $ffplayVersion = & $installedPlay -hide_banner -version
    $ffplayExit = $LASTEXITCODE
    if ($ffmpegExit -ne 0) { throw 'ffmpeg.exe did not run successfully after installation.' }
    if ($ffprobeExit -ne 0) { throw 'ffprobe.exe did not run successfully after installation.' }
    if ($ffplayExit -ne 0) { throw 'ffplay.exe did not run successfully after installation.' }
    Write-Host ($ffmpegVersion | Select-Object -First 1)
    Write-Host ($ffprobeVersion | Select-Object -First 1)
    Write-Host ($ffplayVersion | Select-Object -First 1)

    $encoders = (& $installedFfmpeg -hide_banner -encoders 2>&1 | Out-String)
    if ($encoders -notmatch 'h264_nvenc') {
        Write-Warning 'This FFmpeg build does not report h264_nvenc. Hardware H.264 encoding may not be available.'
    }
    $hwaccels = (& $installedFfmpeg -hide_banner -hwaccels 2>&1 | Out-String)
    if ($hwaccels -notmatch 'cuda') {
        Write-Warning 'This FFmpeg build does not report CUDA hardware acceleration. NVDEC may not be available.'
    }

    Write-Host ''
    Write-Host 'FFmpeg installed successfully.' -ForegroundColor Green
    Write-Host "Location: $destination"
    Write-Host 'Close and reopen the application before using it.'
}
finally {
    if (Test-Path -LiteralPath $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}