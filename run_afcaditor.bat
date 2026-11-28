@echo off
setlocal
cd /d "%~dp0"
title AFCADITOR - MSFS 2024 Direct BGL AFCAD & AI Traffic Editor

if exist "%~dp0AFCADITOR.exe" (
    echo Starting AFCADITOR...
    start "" "%~dp0AFCADITOR.exe"
    exit /b 0
)

if exist "%~dp0dist\AFCADITOR\AFCADITOR.exe" (
    echo Starting AFCADITOR...
    start /d "%~dp0dist\AFCADITOR" "" "AFCADITOR.exe"
    exit /b 0
)

if exist "%~dp0dist\AFCADITOR-Standalone.exe" (
    echo Starting AFCADITOR...
    start "" "%~dp0dist\AFCADITOR-Standalone.exe"
    exit /b 0
)

echo Starting AFCADITOR Python Engine on http://127.0.0.1:8765 ...
python app_launcher.py
pause
