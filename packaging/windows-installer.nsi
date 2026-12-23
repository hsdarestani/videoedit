Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!ifndef APP_SRC
  !error "Provide APP_SRC directory with the assembled Windows application"
!endif
!ifndef UNINSTALL_INCLUDE
  !error "Provide exact generated uninstall file list"
!endif
!ifndef OUTFILE
  !define OUTFILE "Ayman-Video-Studio-Setup-x64.exe"
!endif
Name "Ayman Video Studio"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\Ayman Video Studio"
InstallDirRegKey HKCU "Software\AymanVideoStudio" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 32
ShowInstDetails show
ShowUninstDetails show
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Section "Ayman Video Studio (required)" App
  SectionIn RO
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "${APP_SRC}/*"
  WriteRegStr HKCU "Software\AymanVideoStudio" "InstallDir" "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Ayman Video Studio"
  CreateShortcut "$SMPROGRAMS\Ayman Video Studio\Ayman Video Studio.lnk" "$INSTDIR\Ayman Video Studio.exe"
  CreateShortcut "$SMPROGRAMS\Ayman Video Studio\Install FFmpeg.lnk" "$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" '-NoProfile -File "$INSTDIR\install-ffmpeg.ps1"'
  CreateShortcut "$SMPROGRAMS\Ayman Video Studio\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\Ayman Video Studio.lnk" "$INSTDIR\Ayman Video Studio.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AymanVideoStudio" "DisplayName" "Ayman Video Studio"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AymanVideoStudio" "DisplayVersion" "0.1.1"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AymanVideoStudio" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AymanVideoStudio" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AymanVideoStudio" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AymanVideoStudio" "NoRepair" 1
SectionEnd
Section /o "Install separate FFmpeg dependency (internet required)" FFmpeg
  ExecWait '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -File "$INSTDIR\install-ffmpeg.ps1"' $0
  ${If} $0 != 0
    MessageBox MB_OK "FFmpeg setup did not complete. Use Install FFmpeg from the Start menu before importing video."
  ${EndIf}
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\Ayman Video Studio.lnk"
  Delete "$SMPROGRAMS\Ayman Video Studio\Ayman Video Studio.lnk"
  Delete "$SMPROGRAMS\Ayman Video Studio\Install FFmpeg.lnk"
  Delete "$SMPROGRAMS\Ayman Video Studio\Uninstall.lnk"
  RMDir "$SMPROGRAMS\Ayman Video Studio"
  ; Delete exactly the paths that this installer provided. Never recursively
  ; delete an arbitrary custom directory or any project data placed there.
  !include "${UNINSTALL_INCLUDE}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\AymanVideoStudio"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AymanVideoStudio"
SectionEnd
