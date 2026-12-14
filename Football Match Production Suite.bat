@echo off
rem XbotGO V4.1.5 launcher: use the PySide6 interface when installed; retain legacy Tkinter fallback.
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
  echo Python was not found. Install Python 3.10 or later and add it to PATH.
  echo Download: https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo FFmpeg was not found in Suite Files\tools\ffmpeg\bin or on PATH.
  echo Run: powershell -NoProfile -ExecutionPolicy Bypass -File ".\Suite Files\Install-FFmpeg.ps1"
  pause
  exit /b 1
)
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo FFprobe was not found. Run Suite Files\Install-FFmpeg.ps1.
  pause
  exit /b 1
)
where ffplay >nul 2>nul
if errorlevel 1 (
  echo FFplay was not found. Run Suite Files\Install-FFmpeg.ps1.
  pause
  exit /b 1
)
pushd "%APP_DIR%"
python -c "import PySide6" >nul 2>nul
if not errorlevel 1 (
  echo Starting XbotGO Football Match Production Suite V4.1.3...
  python football_suite_qt.py
) else (
  echo PySide6 is not installed. Starting the legacy XbotGO production workspace.
  echo To install the Qt preview, run from the suite root: python -m pip install -r ".\Suite Files\requirements-qt.txt"
  python football_suite.py
)
set "APP_EXIT=%ERRORLEVEL%"
popd
if not "%APP_EXIT%"=="0" pause
endlocal & exit /b %APP_EXIT%
