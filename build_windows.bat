@echo off
setlocal enabledelayedexpansion

set "APP_NAME=AudioBookPlayer"
set "ENTRY_POINT=player.py"
set "MODE=--onedir"
REM

REM 1. Verify we are in the project directory
if not exist "%ENTRY_POINT%" (
    echo Error: %ENTRY_POINT% not found in %CD%
    exit /b 1
)

REM 2. Ensure PyInstaller is installed in the active Python environment
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo PyInstaller not found. Installing...
    python -m pip install pyinstaller
    if errorlevel 1 exit /b 1
)

REM 3. Clean previous builds
echo Cleaning old build artifacts...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "%APP_NAME%.spec" del /f /q "%APP_NAME%.spec"

REM 4. Compile standalone app
echo Building %APP_NAME% (%MODE%)...
python -m PyInstaller ^
    --noconfirm ^
    --windowed ^
    %MODE% ^
    --name "%APP_NAME%" ^
    --collect-all av ^
    "%ENTRY_POINT%"

if errorlevel 1 (
    echo Build failed!
    exit /b 1
)

echo.
echo Build complete! Output located in: dist\%APP_NAME%
endlocal
