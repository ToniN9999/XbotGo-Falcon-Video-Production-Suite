@echo off
rem Launcher for Football Match Production Suite v3.0.0-alpha.4; application files are under Suite Files.
setlocal
set "APP_DIR=%~dp0Suite Files"
if not exist "%APP_DIR%\football_suite.py" (
  echo The Suite Files folder is missing or incomplete.
  pause
  exit /b 1
)
if exist "%APP_DIR%\tools\ffmpeg\bin" (
  set "PATH=%APP_DIR%\tools\ffmpeg\bin;%PATH%"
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
  echo FFmpeg is required but was not found in Suite Files\tools\ffmpeg\bin or on PATH.
  echo Run this command from PowerShell in the main folder:
  echo powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
  pause
  exit /b 1
)
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo FFprobe is required but was not found. Run Suite Files\Install-FFmpeg.ps1.
  pause
  exit /b 1
)
where ffplay >nul 2>nul
if errorlevel 1 (
  echo FFplay is required for in-app preview. Run Suite Files\Install-FFmpeg.ps1.
  pause
  exit /b 1
)
pushd "%APP_DIR%"
python football_suite.py
set "APP_EXIT=%ERRORLEVEL%"
popd
if not "%APP_EXIT%"=="0" pause
endlocal & exit /b %APP_EXIT%
