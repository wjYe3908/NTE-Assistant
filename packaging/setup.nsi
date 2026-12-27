Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
Name "异环助手预览版"
OutFile "..\build\Coffee-Setup-1.2.32-preview.exe"
InstallDir "$LOCALAPPDATA\Programs\CoffeeAssistantPreview"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 4
BrandingText "异环助手预览版   1.2.32"
VIProductVersion "1.2.32.0"
VIAddVersionKey "ProductName" "异环助手预览版"
VIAddVersionKey "FileVersion" "1.2.32"
VIAddVersionKey "FileDescription" "异环助手预览版安装程序"
VIAddVersionKey "LegalCopyright" "Coffee Assistant"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\CoffeeAssistantPreview"
!define MUI_ICON "..\src\assets\coffee.ico"
!define MUI_UNICON "..\src\assets\coffee.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "安装异环助手预览版"
!define MUI_WELCOMEPAGE_TEXT "此向导将为当前 Windows 用户安装异环助手预览版 1.2.32。$\r$\n$\r$\n安装位置$\r$\n$INSTDIR$\r$\n$\r$\n安装后可从桌面或开始菜单启动，无需另外安装 Python。升级前请先关闭已运行的助手。"
!define MUI_WELCOMEPAGE_BUTTON "安装"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Coffee.exe"
!define MUI_FINISHPAGE_RUN_TEXT "打开异环助手预览版"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "需要 64 位 Windows。"
    Abort
  ${EndIf}
FunctionEnd

Section
  SetOutPath "$INSTDIR"
  File /r "..\build\dist\Coffee\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  StrCmp "$INSTDIR" "$LOCALAPPDATA\Programs\CoffeeAssistantPreview" 0 done
  CreateShortcut "$DESKTOP\异环助手预览版.lnk" "$INSTDIR\Coffee.exe"
  CreateShortcut "$SMPROGRAMS\异环助手预览版.lnk" "$INSTDIR\Coffee.exe"
  WriteRegStr HKCU "${APPKEY}" "DisplayName" "异环助手预览版"
  WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "1.2.32"
  WriteRegStr HKCU "${APPKEY}" "DisplayIcon" "$INSTDIR\Coffee.exe"
  WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  done:
SectionEnd

Section "Uninstall"
  StrCmp "$INSTDIR" "$LOCALAPPDATA\Programs\CoffeeAssistantPreview" 0 files
  Delete "$DESKTOP\异环助手预览版.lnk"
  Delete "$SMPROGRAMS\异环助手预览版.lnk"
  DeleteRegKey HKCU "${APPKEY}"
  files:
  !include "..\build\remove.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
