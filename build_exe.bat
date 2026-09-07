@echo off
title Build Xwaked Pro Standalone Executable (.EXE)
cd /d "%~dp0"
echo ========================================================
echo        COMPILING XWAKED PRO STANDALONE .EXE
echo ========================================================
echo.
echo [1/2] Building standalone Windows executable with custom Xwaked icon...
.\venv\Scripts\pyinstaller.exe --noconsole --onefile --icon="assets\icon.ico" --add-data "assets;assets" --collect-all customtkinter --collect-all openpyxl --name="Xwaked_LeadGen_Pro" app_gui.py

echo.
echo ========================================================
echo [2/2] Build Finished Successfully!
echo ========================================================
echo.
echo Your portable standalone application is ready at:
echo dist\Xwaked_LeadGen_Pro.exe
echo.
pause
