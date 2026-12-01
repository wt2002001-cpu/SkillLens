@echo off
setlocal
cd /d "%~dp0" || exit /b 1
python -m skilllens --port 8765 %*
if errorlevel 1 pause
