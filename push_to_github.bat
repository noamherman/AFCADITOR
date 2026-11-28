@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Upload AFCADITOR to GitHub

echo ========================================================
echo          Upload AFCADITOR to Your GitHub Account
echo ========================================================
echo.
echo Make sure you have created an empty repository on GitHub:
echo https://github.com/new
echo.
set /p REPO_URL="Enter your GitHub Repository URL (or paste it here): "

if "%REPO_URL%"=="" (
    echo [ERROR] No URL entered. Aborting.
    pause
    exit /b 1
)

echo.
echo [1/3] Configuring remote origin...
git remote remove origin >nul 2>&1
git remote add origin %REPO_URL%

echo [2/3] Ensuring branch is set to main...
git branch -M main

echo [3/3] Pushing to GitHub...
git push -u origin main

if %ERRORLEVEL% equ 0 (
    echo.
    echo ========================================================
    echo  SUCCESS! Project successfully pushed to your GitHub!
    echo ========================================================
) else (
    echo.
    echo [NOTE] If you were prompted to sign in, please complete the login in your browser.
    echo If you need a Personal Access Token or SSH key, please verify your credentials.
)

echo.
pause
