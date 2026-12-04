@echo off
title Xwaked Automation & Outreach CLI Suite
cd /d "%~dp0"

echo ===================================================
echo     Xwaked Lead Gen & Outreach CLI Control Center
echo ===================================================
echo.

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found in %~dp0venv
    echo Please make sure the venv is properly installed.
    pause
    exit /b 1
)

.\venv\Scripts\python.exe main.py

echo.
echo ===================================================
echo Process completed. You can close this window now.
echo ===================================================
pause
