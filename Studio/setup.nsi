Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"
!define VER "2.0.0"
!define PRODUCT "Denge AI Studio"
!define BACKUP "C:\Users\Administrator\Documents\Codex"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\DengeAIStudio64"
Name "${PRODUCT} ${VER}"
OutFile "..\Denge-AI-Studio-${VER}-Kur.exe"
RequestExecutionLevel admin
InstallDir "$PROGRAMFILES64\${PRODUCT}"
SetCompressor zlib
SetDatablockOptimize on
Var Backup
Var Counter
!define MUI_ICON "logo.ico"
!define MUI_UNICON "logo.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Denge AI Studio ${VER}"
!define MUI_WELCOMEPAGE_TEXT "Program tüm kullanıcılar için $PROGRAMFILES64\${PRODUCT} klasörüne kurulacak.$\r$\n$\r$\nProje ve kaynak ZIP dosyası ${BACKUP} altında ayrı bir klasöre yedeklenecek. Mevcut yedekler korunacak.$\r$\n$\r$\nDenge açıksa kapatın. Yaklaşık 1 GB boş alan gerekir. FFmpeg ve ffprobe pakete dahildir."
!define MUI_FINISHPAGE_TEXT "Programı Başlat menüsünden açabilirsiniz.$\r$\n$\r$\nKaynak yedeği$\r$\n$Backup$\r$\n$\r$\nBaşka bir hesaba geçerken bu klasördeki Kaynak ZIP dosyasını kullanın. Programı kaldırmak yedeği silmez."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Turkish"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Bu sürüm 64 bit Windows gerektirir."
    Abort
  ${EndIf}
  SetRegView 64
  SetShellVarContext all
  StrCpy $INSTDIR "$PROGRAMFILES64\${PRODUCT}"
FunctionEnd

Section "Kurulum"
  SetOutPath "$INSTDIR"
  SetOverwrite on
  ClearErrors
  File /r "..\build\app\*"
  IfErrors appError
  WriteUninstaller "$INSTDIR\Kaldir.exe"
  WriteRegStr HKLM "${KEY}" "DisplayName" "${PRODUCT}"
  WriteRegStr HKLM "${KEY}" "DisplayVersion" "${VER}"
  WriteRegStr HKLM "${KEY}" "DisplayIcon" "$INSTDIR\Denge.exe"
  WriteRegStr HKLM "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "${KEY}" "UninstallString" '"$INSTDIR\Kaldir.exe"'
  WriteRegDWORD HKLM "${KEY}" "NoModify" 1
  WriteRegDWORD HKLM "${KEY}" "NoRepair" 1
  CreateShortcut "$SMPROGRAMS\Denge AI Studio.lnk" "$INSTDIR\Denge.exe"
  CreateShortcut "$DESKTOP\Denge AI Studio.lnk" "$INSTDIR\Denge.exe"
  IfErrors appError
  DetailPrint "Proje yedekleniyor..."
  ClearErrors
  CreateDirectory "${BACKUP}"
  IfErrors backupError
  StrCpy $Counter 1
  StrCpy $Backup "${BACKUP}\${PRODUCT} ${VER}"
reserve:
  System::Call 'kernel32::CreateDirectoryW(w "$Backup", p 0)i.r0 ?e'
  Pop $1
  StrCmp $0 1 reserved
  StrCmp $1 183 0 backupError
  IntOp $Counter $Counter + 1
  IntCmp $Counter 10000 backupError 0 backupError
  StrCpy $Backup "${BACKUP}\${PRODUCT} ${VER} ($Counter)"
  Goto reserve
reserved:
  ClearErrors
  SetOverwrite off
  SetOutPath "$Backup"
  File "..\Denge-AI-Studio-${VER}-Kaynak.zip"
  SetOutPath "$Backup\Studio"
  File /r "..\build\source\*"
  IfErrors backupError
  SetOutPath "$INSTDIR"
  CreateDirectory "$Backup\Studio\runtime"
  CreateDirectory "$Backup\Studio\bin"
  CopyFiles /SILENT "$INSTDIR\runtime\*.*" "$Backup\Studio\runtime"
  CopyFiles /SILENT "$INSTDIR\bin\*.*" "$Backup\Studio\bin"
  IfErrors backupError
  IfFileExists "$Backup\Studio\runtime\pythonw.exe" 0 backupError
  IfFileExists "$Backup\Studio\runtime\PySide6\QtCore.pyd" 0 backupError
  IfFileExists "$Backup\Studio\runtime\PyOpenColorIO\bin\OpenColorIO_2_6.dll" 0 backupError
  IfFileExists "$Backup\Studio\bin\ffmpeg.exe" 0 backupError
  IfFileExists "$Backup\Studio\bin\ffprobe.exe" 0 backupError
  Goto complete
appError:
  MessageBox MB_ICONSTOP "Program kurulamadı. Denge'yi kapatın ve disk alanını kontrol edin."
  Abort
backupError:
  MessageBox MB_ICONSTOP "Program kuruldu ancak proje yedeği tamamlanamadı. ${BACKUP} klasörünün izinlerini ve disk alanını kontrol edin. Kaynak ZIP dosyasını ayrıca indirebilirsiniz."
  Abort
complete:
  DetailPrint "Yedek hazır   $Backup"
SectionEnd

Section "Uninstall"
  SetRegView 64
  SetShellVarContext all
  StrCpy $INSTDIR "$PROGRAMFILES64\${PRODUCT}"
  SetOutPath "$TEMP"
  Delete "$SMPROGRAMS\Denge AI Studio.lnk"
  Delete "$DESKTOP\Denge AI Studio.lnk"
  DeleteRegKey HKLM "${KEY}"
  !include "../build/remove.nsh"
  Delete "$INSTDIR\Kaldir.exe"
  RMDir "$INSTDIR"
SectionEnd
