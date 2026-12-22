@echo off
rem XbotGO V5.1.3 launcher: start the native Qt application.
setlocal
set "APP_DIR=%~dp0Suite Files"

if not exist "%APP_DIR%\main.py" (
  echo The native V5 application entry point is missing:
  echo %APP_DIR%\main.py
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

pushd "%APP_DIR%"
python -c "import PySide6" >nul 2>nul
if errorlevel 1 (
  echo PySide6 is required by the native Qt application.
  echo Install it from the suite root with:
  echo python -m pip install -r requirements.txt
  popd
  pause
  exit /b 1
)

rem Launch the GUI with pythonw so Qt/FFmpeg diagnostics do not leak into PowerShell.
where pythonw >nul 2>nul
if errorlevel 1 (
  echo pythonw.exe was not found. Starting with the console interpreter instead.
  python main.py
  set "APP_EXIT=%ERRORLEVEL%"
  popd
  if not "%APP_EXIT%"=="0" pause
  endlocal & exit /b %APP_EXIT%
)

start "" /B pythonw.exe main.py
popd
endlocal
exit /b 0
