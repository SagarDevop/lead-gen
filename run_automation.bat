@echo off
title Xwaked WhatsApp Automation
cd /d "C:\arin-automation"

echo ===================================================
echo         Xwaked WhatsApp Automation Launcher
echo ===================================================
echo.

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found in C:\arin-automation\venv
    echo Please make sure the venv is properly installed.
    pause
    exit /b 1
)

"venv\Scripts\python.exe" "main.py"

echo.
echo ===================================================
echo Process completed. You can close this window now.
echo ===================================================
pause
