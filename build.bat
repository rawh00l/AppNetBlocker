@echo off
setlocal enabledelayedexpansion

echo ===================================================
echo        AppNetBlocker - Complete Build Suite
echo ===================================================
echo.

cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not found in PATH. Please install Python 3.10+.
    pause
    exit /b 1
)

python build.py
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

echo.
pause
