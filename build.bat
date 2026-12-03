@echo off
setlocal enabledelayedexpansion

echo ===================================================
echo           AppNetBlocker - PyInstaller Build
echo ===================================================
echo.

cd /d "%~dp0"

echo [*] Checking Python environment...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not found in PATH. Please install Python 3.10+.
    pause
    exit /b 1
)

echo [*] Installing / verifying dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [WARNING] Pip install had warnings, continuing with build...
)

echo [*] Cleaning previous build artifacts...
if exist "build" rd /s /q "build"
if exist "dist" rd /s /q "dist"
if exist "AppNetBlocker.spec" del /f /q "AppNetBlocker.spec"

echo [*] Compiling standalone executable with PyInstaller...
python -m PyInstaller ^
    --name="AppNetBlocker" ^
    --onefile ^
    --windowed ^
    --uac-admin ^
    --icon="app.ico" ^
    --add-data="app.ico;." ^
    --hidden-import="PyQt6" ^
    --hidden-import="PyQt6.QtCore" ^
    --hidden-import="PyQt6.QtGui" ^
    --hidden-import="PyQt6.QtWidgets" ^
    --hidden-import="win32com" ^
    --hidden-import="win32com.client" ^
    --clean ^
    main.py

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller compilation failed!
    pause
    exit /b 1
)

echo.
echo ===================================================
echo [SUCCESS] AppNetBlocker built successfully!
echo Executable: %~dp0dist\AppNetBlocker.exe
echo ===================================================
echo.
pause
