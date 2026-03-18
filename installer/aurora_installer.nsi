; Aurora Audio Player - NSIS Installer Script
; Creates a professional Windows installer (.exe)
;
; Requirements:
;   NSIS 3.x: https://nsis.sourceforge.io/
;
; Build:
;   makensis aurora_installer.nsi
;
; Output: AuroraAudioPlayer-Setup-2.0.exe

!define APP_NAME        "Aurora Audio Player"
!define APP_VERSION     "2.0.0"
!define APP_PUBLISHER   "Aurora Project"
!define APP_URL         "https://github.com/yourname/aurora-audio-player"
!define APP_EXE         "Aurora.exe"
!define INSTALL_DIR     "$PROGRAMFILES64\Aurora Audio Player"
!define REG_KEY         "Software\AuroraAudioPlayer"
!define UNINSTALL_KEY   "Software\Microsoft\Windows\CurrentVersion\Uninstall\AuroraAudioPlayer"

; ---------------------------------------------------------------------------
; Installer settings
; ---------------------------------------------------------------------------
Name                "${APP_NAME} ${APP_VERSION}"
OutFile             "AuroraAudioPlayer-Setup-${APP_VERSION}.exe"
InstallDir          "${INSTALL_DIR}"
InstallDirRegKey    HKLM "${REG_KEY}" "InstallDir"
RequestExecutionLevel admin
SetCompressor       /SOLID lzma
SetCompressorDictSize 32

; Modern UI
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"

; UI settings
!define MUI_ABORTWARNING
!define MUI_ICON          "..\..\resources\icons\aurora.ico"
!define MUI_UNICON        "..\..\resources\icons\aurora.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP  "..\..\resources\installer_banner.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_BITMAP        "..\..\resources\installer_header.bmp"

; Installer pages
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\..\LICENSE"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN         "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT    "Launch Aurora Audio Player"
!define MUI_FINISHPAGE_SHOWREADME  "$INSTDIR\README.md"
!insertmacro MUI_PAGE_FINISH

; Uninstaller pages
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

; ---------------------------------------------------------------------------
; Version info (shows in Properties > Details)
; ---------------------------------------------------------------------------
VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey "ProductName"     "${APP_NAME}"
VIAddVersionKey "ProductVersion"  "${APP_VERSION}"
VIAddVersionKey "CompanyName"     "${APP_PUBLISHER}"
VIAddVersionKey "FileDescription" "${APP_NAME} Installer"
VIAddVersionKey "FileVersion"     "${APP_VERSION}"
VIAddVersionKey "LegalCopyright"  "Copyright (c) 2026 Aurora Project"

; ---------------------------------------------------------------------------
; Component sections
; ---------------------------------------------------------------------------
Section "Aurora Audio Player (required)" SEC_MAIN
    SectionIn RO  ; read-only = always installed

    SetOutPath "$INSTDIR"

    ; Main executable (built by PyInstaller)
    File /r "..\..\dist\Aurora\*.*"

    ; DLLs
    File /nonfatal "audio_engine\dll\wasapi_wrapper.dll"
    File /nonfatal "audio_engine\dll\asio_wrapper.dll"
    File /nonfatal "audio_engine\dll\audio_processor.dll"

    ; Write install info to registry
    WriteRegStr HKLM "${REG_KEY}" "InstallDir"   "$INSTDIR"
    WriteRegStr HKLM "${REG_KEY}" "Version"      "${APP_VERSION}"
    WriteRegStr HKLM "${REG_KEY}" "Publisher"    "${APP_PUBLISHER}"

    ; Add to Programs & Features (Add/Remove Programs)
    WriteRegStr   HKLM "${UNINSTALL_KEY}" "DisplayName"          "${APP_NAME}"
    WriteRegStr   HKLM "${UNINSTALL_KEY}" "DisplayVersion"       "${APP_VERSION}"
    WriteRegStr   HKLM "${UNINSTALL_KEY}" "Publisher"            "${APP_PUBLISHER}"
    WriteRegStr   HKLM "${UNINSTALL_KEY}" "URLInfoAbout"         "${APP_URL}"
    WriteRegStr   HKLM "${UNINSTALL_KEY}" "DisplayIcon"          "$INSTDIR\${APP_EXE}"
    WriteRegStr   HKLM "${UNINSTALL_KEY}" "UninstallString"      "$INSTDIR\Uninstall.exe"
    WriteRegStr   HKLM "${UNINSTALL_KEY}" "InstallLocation"      "$INSTDIR"
    WriteRegDWORD HKLM "${UNINSTALL_KEY}" "NoModify"             1
    WriteRegDWORD HKLM "${UNINSTALL_KEY}" "NoRepair"             1

    ; Estimated install size
    ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
    IntFmt $0 "0x%08X" $0
    WriteRegDWORD HKLM "${UNINSTALL_KEY}" "EstimatedSize" "$0"

    ; Create uninstaller
    WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Desktop shortcut" SEC_DESKTOP
    CreateShortcut "$DESKTOP\${APP_NAME}.lnk" \
        "$INSTDIR\${APP_EXE}" "" \
        "$INSTDIR\${APP_EXE}" 0 SW_SHOWNORMAL
SectionEnd

Section "Start Menu shortcuts" SEC_STARTMENU
    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortcut  "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" \
        "$INSTDIR\${APP_EXE}" "" \
        "$INSTDIR\${APP_EXE}" 0 SW_SHOWNORMAL
    CreateShortcut  "$SMPROGRAMS\${APP_NAME}\Uninstall.lnk" \
        "$INSTDIR\Uninstall.exe"
SectionEnd

Section "File associations" SEC_ASSOC
    ; Register Aurora for common audio formats
    !macro AssociateExt EXT DESCRIPTION
        WriteRegStr HKCR ".${EXT}"                ""           "AuroraAudio.${EXT}"
        WriteRegStr HKCR "AuroraAudio.${EXT}"     ""           "${DESCRIPTION}"
        WriteRegStr HKCR "AuroraAudio.${EXT}\DefaultIcon" "" "$INSTDIR\${APP_EXE},0"
        WriteRegStr HKCR "AuroraAudio.${EXT}\shell\open\command" "" \
            '"$INSTDIR\${APP_EXE}" "%1"'
    !macroend

    !insertmacro AssociateExt "mp3"  "MP3 Audio File"
    !insertmacro AssociateExt "flac" "FLAC Audio File"
    !insertmacro AssociateExt "wav"  "WAV Audio File"
    !insertmacro AssociateExt "ogg"  "OGG Audio File"
    !insertmacro AssociateExt "m4a"  "M4A Audio File"
    !insertmacro AssociateExt "aac"  "AAC Audio File"
    !insertmacro AssociateExt "opus" "Opus Audio File"
    !insertmacro AssociateExt "aiff" "AIFF Audio File"

    ; Refresh shell
    System::Call 'shell32.dll::SHChangeNotify(i, i, p, p) v \
        (0x08000000, 0, 0, 0)'
SectionEnd

; Section descriptions
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_MAIN}      "Core application files (required)"
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP}   "Add a shortcut to your Desktop"
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_STARTMENU} "Add shortcuts to the Start Menu"
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_ASSOC}     "Open audio files with Aurora by default"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---------------------------------------------------------------------------
; Uninstaller
; ---------------------------------------------------------------------------
Section "Uninstall"
    ; Remove files
    RMDir /r "$INSTDIR"

    ; Remove shortcuts
    Delete "$DESKTOP\${APP_NAME}.lnk"
    RMDir /r "$SMPROGRAMS\${APP_NAME}"

    ; Remove registry entries
    DeleteRegKey HKLM "${REG_KEY}"
    DeleteRegKey HKLM "${UNINSTALL_KEY}"

    ; Remove file associations
    !macro UnAssociateExt EXT
        DeleteRegKey HKCR ".${EXT}"
        DeleteRegKey HKCR "AuroraAudio.${EXT}"
    !macroend
    !insertmacro UnAssociateExt "mp3"
    !insertmacro UnAssociateExt "flac"
    !insertmacro UnAssociateExt "wav"
    !insertmacro UnAssociateExt "ogg"
    !insertmacro UnAssociateExt "m4a"
    !insertmacro UnAssociateExt "aac"
    !insertmacro UnAssociateExt "opus"
    !insertmacro UnAssociateExt "aiff"

    ; Refresh shell
    System::Call 'shell32.dll::SHChangeNotify(i, i, p, p) v \
        (0x08000000, 0, 0, 0)'
SectionEnd
