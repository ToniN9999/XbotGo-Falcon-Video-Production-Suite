@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0tools\ffmpeg\bin" (
  set "PATH=%~dp0tools\ffmpeg\bin;%PATH%"
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.9 or later, including Tcl/Tk, and add it to PATH.
  echo Download: https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo FFmpeg is required but was not found.
  echo Run this command from PowerShell in the project folder:
  echo powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-FFmpeg.ps1
  pause
  exit /b 1
)
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo FFprobe is required but was not found. Run Install-FFmpeg.ps1.
  pause
  exit /b 1
)
where ffplay >nul 2>nul
if errorlevel 1 (
  echo FFplay is required for the in-app preview. Run Install-FFmpeg.ps1.
  pause
  exit /b 1
)
python football_suite.py
if errorlevel 1 pause
endlocal
