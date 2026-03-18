@echo off
:: Aurora Audio Player - Code Signing Script
:: Signs all EXEs and DLLs with a code-signing certificate.
:: This makes Windows trust the software (no SmartScreen warnings).
::
:: Requirements:
::   - signtool.exe (part of Windows SDK)
::   - A code-signing certificate (.pfx) OR Windows SDK for self-signed certs
::
:: Options:
::   1. SELF-SIGNED   (free, shows "Unknown Publisher" but removes .exe blocks)
::   2. COMMERCIAL    (paid ~$100-$400/yr from DigiCert/Sectigo, fully trusted)
::   3. EV CERT       (extended validation, ~$300/yr, instant SmartScreen trust)

title Aurora Code Signing

echo.
echo  ============================================================
echo   Aurora Audio Player - Code Signing
echo  ============================================================
echo.

cd /d "%~dp0\.."

:: Find signtool
set "SIGNTOOL="
for %%D in (
    "C:\Program Files (x86)\Windows Kits\10\bin\10.0.22621.0\x64"
    "C:\Program Files (x86)\Windows Kits\10\bin\10.0.19041.0\x64"
    "C:\Program Files (x86)\Windows Kits\10\bin\x64"
    "C:\Program Files\Microsoft SDKs\Windows\v7.1\Bin"
) do (
    if exist "%%~D\signtool.exe" (
        set "SIGNTOOL=%%~D\signtool.exe"
        goto :found_signtool
    )
)

echo  [ERROR] signtool.exe not found.
echo  Install Windows SDK from:
echo  https://developer.microsoft.com/en-us/windows/downloads/windows-sdk/
echo.
pause
exit /b 1

:found_signtool
echo  [OK] Found signtool: %SIGNTOOL%
echo.

:: ---------------------------------------------------------------------------
:: Check if a PFX certificate file exists
:: ---------------------------------------------------------------------------
set "PFX_FILE=scripts\aurora_cert.pfx"

if exist "%PFX_FILE%" (
    echo  [INFO] Found certificate: %PFX_FILE%
    goto :sign_with_pfx
)

echo  [INFO] No certificate found at %PFX_FILE%
echo.
echo  Choose an option:
echo    [1] Create a self-signed certificate (free, for testing)
echo    [2] I have a .pfx file - enter the path
echo    [3] Skip signing (not recommended for distribution)
echo.
set /p CHOICE="Enter choice (1/2/3): "

if "%CHOICE%"=="1" goto :create_selfsigned
if "%CHOICE%"=="2" goto :enter_pfx
if "%CHOICE%"=="3" goto :skip_signing
goto :skip_signing

:: ---------------------------------------------------------------------------
:create_selfsigned
:: ---------------------------------------------------------------------------
echo.
echo  [INFO] Creating self-signed certificate...
echo  NOTE: Self-signed certs show "Unknown Publisher" in Windows.
echo  For full trust, purchase a certificate from DigiCert or Sectigo.
echo.

powershell -Command ^
    "$cert = New-SelfSignedCertificate" ^
    "  -Type CodeSigning" ^
    "  -Subject 'CN=Aurora Audio Player, O=Aurora Project, C=US'" ^
    "  -KeyAlgorithm RSA" ^
    "  -KeyLength 4096" ^
    "  -HashAlgorithm SHA256" ^
    "  -CertStoreLocation Cert:\CurrentUser\My" ^
    "  -NotAfter (Get-Date).AddYears(3);" ^
    "$pwd = ConvertTo-SecureString -String 'aurora2024' -Force -AsPlainText;" ^
    "Export-PfxCertificate" ^
    "  -Cert $cert" ^
    "  -FilePath scripts\aurora_cert.pfx" ^
    "  -Password $pwd;" ^
    "Write-Host 'Certificate created: scripts\aurora_cert.pfx';" ^
    "Write-Host 'Password: aurora2024';"

if %errorlevel% neq 0 (
    echo  [ERROR] Failed to create certificate.
    goto :skip_signing
)

set "PFX_FILE=scripts\aurora_cert.pfx"
set "PFX_PASS=aurora2024"
goto :sign_with_pfx

:: ---------------------------------------------------------------------------
:enter_pfx
:: ---------------------------------------------------------------------------
set /p PFX_FILE="Enter path to your .pfx certificate: "
if not exist "%PFX_FILE%" (
    echo  [ERROR] File not found: %PFX_FILE%
    goto :skip_signing
)
goto :sign_with_pfx

:: ---------------------------------------------------------------------------
:sign_with_pfx
:: ---------------------------------------------------------------------------
if not defined PFX_PASS (
    set /p PFX_PASS="Enter certificate password: "
)

echo.
echo  [INFO] Signing files...
echo.

set "TIMESTAMP_URL=http://timestamp.digicert.com"
set "SIGN_CMD=%SIGNTOOL% sign /fd SHA256 /p "%PFX_PASS%" /f "%PFX_FILE%" /tr %TIMESTAMP_URL% /td SHA256"

:: Sign DLLs
for %%F in (audio_engine\dll\*.dll) do (
    echo  Signing: %%F
    %SIGN_CMD% "%%F"
)

:: Sign installer
if exist "dist\AuroraAudioPlayer-Setup-*.exe" (
    for %%F in ("dist\AuroraAudioPlayer-Setup-*.exe") do (
        echo  Signing: %%F
        %SIGN_CMD% "%%F"
    )
)

:: Sign main executable
if exist "dist\Aurora\Aurora.exe" (
    echo  Signing: dist\Aurora\Aurora.exe
    %SIGN_CMD% "dist\Aurora\Aurora.exe"
)

echo.
echo  [INFO] Verifying signatures...
for %%F in (audio_engine\dll\*.dll) do (
    %SIGNTOOL% verify /pa "%%F" >nul 2>&1
    if %errorlevel% equ 0 (
        echo  [OK] %%F
    ) else (
        echo  [WARN] %%F - verification failed (normal for self-signed)
    )
)

goto :done

:: ---------------------------------------------------------------------------
:skip_signing
:: ---------------------------------------------------------------------------
echo.
echo  [WARN] Skipping code signing.
echo  Users may see SmartScreen warnings when running Aurora.
echo.
echo  To get a trusted certificate:
echo    DigiCert:  https://www.digicert.com/code-signing/
echo    Sectigo:   https://sectigo.com/ssl-certificates-tls/code-signing
echo    GlobalSign: https://www.globalsign.com/en/code-signing-certificate/
echo.
goto :done

:: ---------------------------------------------------------------------------
:done
:: ---------------------------------------------------------------------------
echo.
echo  ============================================================
echo   SIGNING COMPLETE
echo  ============================================================
echo.
echo  To distribute Aurora professionally:
echo    1. Build the installer: cd installer && makensis aurora_installer.nsi
echo    2. Upload to VirusTotal to confirm clean: https://www.virustotal.com
echo    3. Submit to Microsoft for SmartScreen clearance (free):
echo       https://www.microsoft.com/en-us/wdsi/filesubmission
echo.
pause
