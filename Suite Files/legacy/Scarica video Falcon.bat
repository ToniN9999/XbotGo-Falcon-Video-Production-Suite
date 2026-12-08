@echo off
chcp 65001 >nul
py -3 "%~dp0falcon_sync.py" %*
echo.
pause
