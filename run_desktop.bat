@echo off
title Personal Multi-Client Outreach Manager
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found in %~dp0venv
    pause
    exit /b 1
)

start "" ".\venv\Scripts\pythonw.exe" app.py
