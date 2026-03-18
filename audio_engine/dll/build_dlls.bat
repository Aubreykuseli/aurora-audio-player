@echo off
title Aurora DLL Builder
echo.
echo  ============================================================
echo   Aurora Audio Player - DLL Builder v2.0
echo  ============================================================
echo.

cd /d "%~dp0"

:: ---------------------------------------------------------------------------
:: Check for Visual Studio (all versions + locations)
:: ---------------------------------------------------------------------------
set "VSDEVCMD="

for %%V in (2022 2019 2017) do (
    for %%E in (Enterprise Professional Community BuildTools Preview) do (
        for %%B in (
            "C:\Program Files\Microsoft Visual Studio\%%V\%%E\VC\Auxiliary\Build\vcvars64.bat"
            "C:\Program Files (x86)\Microsoft Visual Studio\%%V\%%E\VC\Auxiliary\Build\vcvars64.bat"
        ) do (
            if exist %%B (
                set "VSDEVCMD=%%~B"
                goto :found_vs
            )
        )
    )
)

:: ---------------------------------------------------------------------------
:: Check for MinGW / MSYS2
:: ---------------------------------------------------------------------------
for %%P in (
    "C:\msys64\mingw64\bin"
    "C:\msys64\ucrt64\bin"
    "C:\mingw64\bin"
    "C:\mingw\bin"
    "C:\tools\mingw64\bin"
    "%LOCALAPPDATA%\Programs\mingw64\bin"
) do (
    if exist "%%~P\g++.exe" (
        set "MINGW=%%~P"
        goto :found_mingw
    )
)

:: ---------------------------------------------------------------------------
:: Nothing found - offer to install
:: ---------------------------------------------------------------------------
echo  [ERROR] No C++ compiler found.
echo.
echo  The easiest option is to install the free Microsoft C++ Build Tools:
echo.
echo    1. This script can download and install them automatically (recommended)
echo    2. Or download manually from: https://aka.ms/vs/17/release/vs_BuildTools.exe
echo.
set /p AUTOINSTALL="Auto-install Microsoft C++ Build Tools now? (Y/N): "
if /i "%AUTOINSTALL%"=="Y" goto :auto_install
if /i "%AUTOINSTALL%"=="y" goto :auto_install

echo.
echo  Please install one of:
echo    - Visual Studio Build Tools: https://visualstudio.microsoft.com/downloads/
echo    - MSYS2 + MinGW64:           https://www.msys2.org/
echo.
echo  After installing, re-run this script.
pause
exit /b 1

:: ---------------------------------------------------------------------------
:auto_install
:: ---------------------------------------------------------------------------
echo.
echo  [INFO] Downloading Visual Studio Build Tools...
echo  [INFO] This is about 3GB and may take 10-20 minutes.
echo.

:: Download the Build Tools installer
powershell -Command "& { [Net.ServicePointManager]::SecurityProtocol = 'Tls12'; Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vs_BuildTools.exe' -OutFile '%TEMP%\vs_BuildTools.exe' -UseBasicParsing }"

if not exist "%TEMP%\vs_BuildTools.exe" (
    echo  [ERROR] Download failed. Please install manually:
    echo  https://visualstudio.microsoft.com/downloads/
    pause
    exit /b 1
)

echo  [INFO] Installing C++ Build Tools (this will take a few minutes)...
echo  [INFO] A UAC prompt may appear - click Yes to continue.
echo.

"%TEMP%\vs_BuildTools.exe" --quiet --wait --norestart ^
    --add Microsoft.VisualStudio.Workload.VCTools ^
    --add Microsoft.VisualStudio.Component.Windows10SDK.19041 ^
    --includeRecommended

echo.
echo  [INFO] Installation complete. Searching for compiler...
echo.

:: Re-check for VS after install
for %%V in (2022 2019) do (
    for %%E in (BuildTools Enterprise Professional Community) do (
        for %%B in (
            "C:\Program Files\Microsoft Visual Studio\%%V\%%E\VC\Auxiliary\Build\vcvars64.bat"
            "C:\Program Files (x86)\Microsoft Visual Studio\%%V\%%E\VC\Auxiliary\Build\vcvars64.bat"
        ) do (
            if exist %%B (
                set "VSDEVCMD=%%~B"
                goto :found_vs
            )
        )
    )
)

echo  [ERROR] Still cannot find compiler after install.
echo  Please restart your computer and run this script again.
pause
exit /b 1

:: ---------------------------------------------------------------------------
:found_vs
:: ---------------------------------------------------------------------------
echo  [OK] Visual Studio found: %VSDEVCMD%
echo  [INFO] Building with MSVC...
echo.
call "%VSDEVCMD%" >nul 2>&1

:: Check cmake
where cmake >nul 2>&1
if %errorlevel% neq 0 (
    echo  [ERROR] CMake not found. Installing via winget...
    winget install --id Kitware.CMake --silent --accept-package-agreements >nul 2>&1
    if %errorlevel% neq 0 (
        echo  [ERROR] Could not install CMake automatically.
        echo  Download CMake from https://cmake.org/download/
        pause & exit /b 1
    )
    :: Refresh PATH
    set "PATH=%PATH%;C:\Program Files\CMake\bin"
)

set "BUILD_DIR=build_msvc"
if not exist "%BUILD_DIR%" mkdir "%BUILD_DIR%"
cd "%BUILD_DIR%"

cmake .. -G "Visual Studio 17 2022" -A x64 -DCMAKE_BUILD_TYPE=Release 2>nul
if %errorlevel% neq 0 (
    cmake .. -G "Visual Studio 16 2019" -A x64 -DCMAKE_BUILD_TYPE=Release 2>nul
)
if %errorlevel% neq 0 (
    echo  [ERROR] CMake configure failed.
    cd .. & goto :error
)

cmake --build . --config Release --parallel
if %errorlevel% neq 0 ( cd .. & goto :error )

:: Copy DLLs up one level
for %%F in (Release\*.dll) do copy /Y "%%F" ".." >nul
cd ..
goto :success

:: ---------------------------------------------------------------------------
:found_mingw
:: ---------------------------------------------------------------------------
echo  [OK] MinGW found: %MINGW%
echo  [INFO] Building with g++...
echo.
set "PATH=%MINGW%;%PATH%"

:: Check cmake
where cmake >nul 2>&1
if %errorlevel% neq 0 (
    echo  [WARN] CMake not found - attempting direct g++ build...
    goto :direct_gcc
)

set "BUILD_DIR=build_mingw"
if not exist "%BUILD_DIR%" mkdir "%BUILD_DIR%"
cd "%BUILD_DIR%"

cmake .. -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release
if %errorlevel% neq 0 ( cd .. & goto :direct_gcc )

cmake --build . --parallel
if %errorlevel% neq 0 ( cd .. & goto :error )

for %%F in (*.dll) do copy /Y "%%F" ".." >nul
cd ..
goto :success

:: ---------------------------------------------------------------------------
:direct_gcc
:: ---------------------------------------------------------------------------
echo  [INFO] Building directly with g++ (no CMake needed)...
echo.

:: Build wasapi_wrapper.dll
g++ -shared -O2 -o wasapi_wrapper.dll src\wasapi_wrapper.cpp ^
    -I include -lole32 -loleaut32 -luuid -lavrt
if %errorlevel% equ 0 (echo  [OK] wasapi_wrapper.dll) else (echo  [WARN] wasapi_wrapper.dll failed - skipping)

:: Build asio_wrapper.dll
g++ -shared -O2 -o asio_wrapper.dll src\asio_wrapper.cpp ^
    -I include -lole32
if %errorlevel% equ 0 (echo  [OK] asio_wrapper.dll) else (echo  [WARN] asio_wrapper.dll failed - skipping)

:: Build audio_processor.dll  (no Windows libs needed)
g++ -shared -O3 -mavx2 -ffast-math -o audio_processor.dll src\audio_processor.cpp
if %errorlevel% equ 0 (echo  [OK] audio_processor.dll) else (echo  [WARN] audio_processor.dll failed - skipping)

goto :success

:: ---------------------------------------------------------------------------
:success
:: ---------------------------------------------------------------------------
echo.
echo  ============================================================
echo   BUILD RESULTS
echo  ============================================================
echo.
set "ANY_BUILT=0"
if exist "wasapi_wrapper.dll"  ( echo  [OK] wasapi_wrapper.dll  & set "ANY_BUILT=1" )
if exist "asio_wrapper.dll"    ( echo  [OK] asio_wrapper.dll    & set "ANY_BUILT=1" )
if exist "audio_processor.dll" ( echo  [OK] audio_processor.dll & set "ANY_BUILT=1" )
echo.
if "%ANY_BUILT%"=="1" (
    echo  DLLs built successfully!
    echo  The player will automatically use them next time you run:
    echo    python3 main.py
) else (
    echo  No DLLs were built. The player will use the pygame fallback.
)
echo.
pause
exit /b 0

:: ---------------------------------------------------------------------------
:error
:: ---------------------------------------------------------------------------
echo.
echo  ============================================================
echo   BUILD FAILED
echo  ============================================================
echo.
echo  Common fixes:
echo    1. Make sure Windows SDK is installed (for WASAPI headers)
echo    2. Run as Administrator if you see permission errors
echo    3. Check that CMake is installed: https://cmake.org/
echo.
pause
exit /b 1
