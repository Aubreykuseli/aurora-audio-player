@echo off
:: Aurora Audio Player - Full Release Build
:: Runs: DLL build -> PyInstaller exe -> NSIS installer -> Code signing
::
:: Usage: scripts\build_release.bat [--skip-sign]

title Aurora Release Builder

echo.
echo  ============================================================
echo   Aurora Audio Player - Release Builder v2.0
echo  ============================================================
echo.

cd /d "%~dp0\.."
set "ROOT=%CD%"
set "SKIP_SIGN=0"
if "%1"=="--skip-sign" set "SKIP_SIGN=1"

:: Check Python
python3 --version >nul 2>&1
if %errorlevel% neq 0 (
    python --version >nul 2>&1
    if %errorlevel% neq 0 (
        echo  [ERROR] Python not found. Install from https://python.org
        pause & exit /b 1
    )
    set "PY=python"
) else (
    set "PY=python3"
)

echo  [OK] Python found
echo.

:: ---------------------------------------------------------------------------
:: Step 1: Build DLLs
:: ---------------------------------------------------------------------------
echo  [1/4] Building DLLs...
echo.
cd "%ROOT%\audio_engine\dll"
call build_dlls.bat
if %errorlevel% neq 0 (
    echo  [WARN] DLL build failed - continuing without native DLLs
)
cd "%ROOT%"
echo.

:: ---------------------------------------------------------------------------
:: Step 2: Install Python dependencies
:: ---------------------------------------------------------------------------
echo  [2/4] Installing Python dependencies...
%PY% -m pip install -r requirements.txt --quiet
%PY% -m pip install pyinstaller --quiet
echo  [OK] Dependencies installed
echo.

:: ---------------------------------------------------------------------------
:: Step 3: PyInstaller - build standalone exe
:: ---------------------------------------------------------------------------
echo  [3/4] Building standalone executable with PyInstaller...
echo.

set "ICON_OPT="
if exist "resources\icons\aurora.ico" set "ICON_OPT=--icon=resources\icons\aurora.ico"

%PY% -m PyInstaller ^
    --name Aurora ^
    --noconfirm ^
    --clean ^
    --noconsole ^
    %ICON_OPT% ^
    --add-data "resources;resources" ^
    --add-data "src;src" ^
    --hidden-import PyQt6.QtWidgets ^
    --hidden-import PyQt6.QtCore ^
    --hidden-import PyQt6.QtGui ^
    --hidden-import mutagen ^
    --hidden-import sqlalchemy ^
    --hidden-import pygame ^
    --collect-all pygame ^
    --collect-all mutagen ^
    main.py

if %errorlevel% neq 0 (
    echo  [ERROR] PyInstaller build failed.
    pause & exit /b 1
)

echo  [OK] Executable built: dist\Aurora\Aurora.exe
echo.

:: Copy DLLs into dist folder
if exist "audio_engine\dll\wasapi_wrapper.dll" (
    copy "audio_engine\dll\wasapi_wrapper.dll"  "dist\Aurora\" >nul
    echo  [OK] Copied wasapi_wrapper.dll
)
if exist "audio_engine\dll\asio_wrapper.dll" (
    copy "audio_engine\dll\asio_wrapper.dll"    "dist\Aurora\" >nul
    echo  [OK] Copied asio_wrapper.dll
)
if exist "audio_engine\dll\audio_processor.dll" (
    copy "audio_engine\dll\audio_processor.dll" "dist\Aurora\" >nul
    echo  [OK] Copied audio_processor.dll
)

:: ---------------------------------------------------------------------------
:: Step 4: NSIS installer
:: ---------------------------------------------------------------------------
echo  [4/4] Building installer...
echo.

where makensis >nul 2>&1
if %errorlevel% neq 0 (
    echo  [WARN] NSIS not found - skipping installer creation.
    echo  Install NSIS from https://nsis.sourceforge.io/ to build an installer.
) else (
    cd installer
    makensis aurora_installer.nsi
    if %errorlevel% equ 0 (
        move "AuroraAudioPlayer-Setup-*.exe" "..\dist\" >nul 2>&1
        echo  [OK] Installer built: dist\AuroraAudioPlayer-Setup-2.0.0.exe
    ) else (
        echo  [WARN] Installer build failed
    )
    cd "%ROOT%"
)

:: ---------------------------------------------------------------------------
:: Code signing
:: ---------------------------------------------------------------------------
if "%SKIP_SIGN%"=="0" (
    echo.
    echo  [SIGN] Running code signing...
    call scripts\sign_and_trust.bat
)

:: ---------------------------------------------------------------------------
:: Done
:: ---------------------------------------------------------------------------
echo.
echo  ============================================================
echo   RELEASE BUILD COMPLETE
echo  ============================================================
echo.
echo  Output files:
if exist "dist\Aurora\Aurora.exe"               echo    dist\Aurora\Aurora.exe
if exist "dist\AuroraAudioPlayer-Setup-2.0.0.exe" echo    dist\AuroraAudioPlayer-Setup-2.0.0.exe
echo.
echo  To run directly (no install):
echo    dist\Aurora\Aurora.exe
echo.
echo  To install:
echo    dist\AuroraAudioPlayer-Setup-2.0.0.exe
echo.
pause
