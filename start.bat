@echo off
title AI Calling Bot
echo.
echo ============================================================
echo   AI Achievement Calling Bot - Starting...
echo ============================================================
echo.

:: Change to the directory where this .bat file lives
cd /d "%~dp0"

:: Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.11+
    pause
    exit /b 1
)

echo [1/2] Directory: %cd%
echo [2/2] Launching bot (ngrok + uvicorn)...
echo.

:: Run the launcher
python run.py

:: If it exits, keep window open to read error messages
echo.
echo Bot stopped. Press any key to close...
pause >nul
