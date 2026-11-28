@echo off
title AFCADITOR - MSFS 2024 Direct BGL AFCAD & AI Traffic Editor
cd /d "%~dp0"

if exist "dist\AFCADITOR\AFCADITOR.exe" (
    echo Launching AFCADITOR Executable...
    start "" "dist\AFCADITOR\AFCADITOR.exe"
    exit /b 0
)

if exist "dist\AFCADITOR-Standalone.exe" (
    echo Launching AFCADITOR Standalone...
    start "" "dist\AFCADITOR-Standalone.exe"
    exit /b 0
)

echo Starting AFCADITOR Python Engine on http://127.0.0.1:8765 ...
python app_launcher.py
pause
