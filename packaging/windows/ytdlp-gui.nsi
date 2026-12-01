;
;  YouTube Downloader — установщик для Windows 10/11 (NSIS 3)
;  Собирается на Linux: packaging/windows/build_exe.sh
;
;  Что делает:
;    * копирует приложение в Program Files
;    * создаёт ярлыки в меню «Пуск» и (по желанию) на рабочем столе
;    * проверяет Python 3 и tkinter, ставит yt-dlp и ffmpeg через pip
;    * регистрирует программу в «Установка и удаление программ»
;

Unicode true

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "TextFunc.nsh"
!include "x64.nsh"

!ifndef APP_VERSION
  !define APP_VERSION "1.1.0"
!endif
!ifndef OUTFILE
  !define OUTFILE "..\dist\ytdlp-gui-setup.exe"
!endif

!define APP_NAME      "YouTube Downloader"
!define APP_ID        "ytdlp-gui"
!define APP_PUBLISHER "ytdlp-gui contributors"
!define APP_URL       "https://www.python.org/downloads/windows/"

Name "${APP_NAME} ${APP_VERSION}"
BrandingText "${APP_NAME} ${APP_VERSION}"
OutFile "${OUTFILE}"
InstallDir "$PROGRAMFILES64\${APP_NAME}"
RequestExecutionLevel admin
ShowInstDetails show
ShowUninstDetails show
XPStyle on
SetCompressor /SOLID lzma

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=1049 "ProductName"     "${APP_NAME}"
VIAddVersionKey /LANG=1049 "FileDescription" "${APP_NAME} — установщик"
VIAddVersionKey /LANG=1049 "FileVersion"     "${APP_VERSION}"
VIAddVersionKey /LANG=1049 "ProductVersion"  "${APP_VERSION}"
VIAddVersionKey /LANG=1049 "LegalCopyright"  "MIT License"
VIAddVersionKey /LANG=1049 "CompanyName"     "${APP_PUBLISHER}"

; ---------------------------------------------------------------- интерфейс

!define MUI_ICON "app.ico"
!define MUI_UNICON "app.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchApp
!define MUI_FINISHPAGE_RUN_TEXT "$(FINISH_RUN)"
!define MUI_FINISHPAGE_LINK "$(FINISH_LINK)"
!define MUI_FINISHPAGE_LINK_LOCATION "https://www.python.org/downloads/windows/"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\..\LICENSE"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "Russian"
!insertmacro MUI_LANGUAGE "English"

LangString SEC_MAIN        ${LANG_RUSSIAN} "Приложение"
LangString SEC_MAIN_DESC   ${LANG_RUSSIAN} "Основные файлы YouTube Downloader."
LangString SEC_DEPS        ${LANG_RUSSIAN} "Зависимости (yt-dlp и ffmpeg для MP3)"
LangString SEC_DEPS_DESC   ${LANG_RUSSIAN} "Скачает yt-dlp и встроенный ffmpeg через pip (~35 МБ). Нужен интернет; можно снять галочку и поставить позже."
LangString SEC_DESKTOP     ${LANG_RUSSIAN} "Ярлык на рабочем столе"
LangString SEC_DESKTOP_DESC ${LANG_RUSSIAN} "Создать ярлык для быстрого запуска."
LangString FINISH_RUN      ${LANG_RUSSIAN} "Запустить YouTube Downloader"
LangString FINISH_LINK     ${LANG_RUSSIAN} "Если приложение не открывается — установите Python 3"
LangString SHORTCUT_CLI    ${LANG_RUSSIAN} "Командная строка"
LangString SHORTCUT_UNINST ${LANG_RUSSIAN} "Удалить программу"
LangString MSG_FIND_PY     ${LANG_RUSSIAN} "Ищу Python 3…"
LangString MSG_PY_FOUND    ${LANG_RUSSIAN} "Найден Python:"
LangString MSG_NO_PY       ${LANG_RUSSIAN} "Python 3 не найден.$\r$\n$\r$\nПрограмма установится, но не запустится, пока вы не установите Python с python.org (галочка «Add python.exe to PATH»).$\r$\n$\r$\nОткрыть страницу загрузки?"
LangString MSG_NO_TK       ${LANG_RUSSIAN} "В найденном Python нет модуля tkinter — окно программы не откроется.$\r$\nПереустановите Python с python.org (в стандартном установщике tkinter есть)."
LangString MSG_INSTALL_DEP ${LANG_RUSSIAN} "Устанавливаю yt-dlp и встроенный ffmpeg через pip…"
LangString MSG_DEP_FAIL    ${LANG_RUSSIAN} "Не удалось поставить зависимости (нет интернета или pip недоступен).$\r$\nПрограмма установится — позже выполните в командной строке:$\r$\n$\r$\n    pip install --user -U yt-dlp imageio-ffmpeg"
LangString MSG_DEL_SET     ${LANG_RUSSIAN} "Удалить сохранённые настройки программы?"

LangString SEC_MAIN        ${LANG_ENGLISH} "Application"
LangString SEC_MAIN_DESC   ${LANG_ENGLISH} "Core files of YouTube Downloader."
LangString SEC_DEPS        ${LANG_ENGLISH} "Dependencies (yt-dlp and ffmpeg for MP3)"
LangString SEC_DEPS_DESC   ${LANG_ENGLISH} "Downloads yt-dlp and a bundled ffmpeg via pip (~35 MB). Requires internet; uncheck to install later."
LangString SEC_DESKTOP     ${LANG_ENGLISH} "Desktop shortcut"
LangString SEC_DESKTOP_DESC ${LANG_ENGLISH} "Create a shortcut for quick access."
LangString FINISH_RUN      ${LANG_ENGLISH} "Launch YouTube Downloader"
LangString FINISH_LINK     ${LANG_ENGLISH} "Does not start? Install Python 3"
LangString SHORTCUT_CLI    ${LANG_ENGLISH} "Command line"
LangString SHORTCUT_UNINST ${LANG_ENGLISH} "Uninstall"
LangString MSG_FIND_PY     ${LANG_ENGLISH} "Looking for Python 3…"
LangString MSG_PY_FOUND    ${LANG_ENGLISH} "Python found:"
LangString MSG_NO_PY       ${LANG_ENGLISH} "Python 3 was not found.$\r$\n$\r$\nThe program will be installed but will not start until you install Python from python.org (tick «Add python.exe to PATH»).$\r$\n$\r$\nOpen the download page?"
LangString MSG_NO_TK       ${LANG_ENGLISH} "The found Python has no tkinter module, so the window cannot open.$\r$\nReinstall Python from python.org (the official installer includes tkinter)."
LangString MSG_INSTALL_DEP ${LANG_ENGLISH} "Installing yt-dlp and bundled ffmpeg via pip…"
LangString MSG_DEP_FAIL    ${LANG_ENGLISH} "Could not install dependencies (no internet or pip unavailable).$\r$\nThe program is installed — later run:$\r$\n$\r$\n    pip install --user -U yt-dlp imageio-ffmpeg"
LangString MSG_DEL_SET     ${LANG_ENGLISH} "Delete saved application settings?"

Var PythonExe

; ------------------------------------------------------------------ секции

Section "$(SEC_MAIN)" SEC_MAIN
  SectionIn RO
  SetOutPath "$INSTDIR"
  SetOverwrite on

  File "..\..\youtube_downloader.py"
  File "..\..\LICENSE"
  File "..\..\README.md"
  File "ytdlp-gui.cmd"
  File "build\ytdlp-gui.vbs"
  File "app.ico"
  File "/oname=ytdlp-gui.png" "..\icons\ytdlp-gui-256.png"

  WriteUninstaller "$INSTDIR\uninstall.exe"

  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$SYSDIR\wscript.exe" '"$INSTDIR\ytdlp-gui.vbs"' "$INSTDIR\app.ico" 0
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\$(SHORTCUT_CLI).lnk" "$INSTDIR\ytdlp-gui.cmd" "" "$INSTDIR\app.ico" 0
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\$(SHORTCUT_UNINST).lnk" "$INSTDIR\uninstall.exe"

  WriteRegStr HKLM "Software\${APP_ID}" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "Software\${APP_ID}" "Version" "${APP_VERSION}"

  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "DisplayIcon" "$INSTDIR\app.ico"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "NoRepair" 1

  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "EstimatedSize" "$0"
SectionEnd

Section "$(SEC_DEPS)" SEC_DEPS
  DetailPrint "$(MSG_FIND_PY)"

  ; 1. штатный лаунчер py -3
  nsExec::ExecToStack 'cmd /c py -3 -c "import sys;print(sys.executable)"'
  Pop $0
  Pop $1
  ${TrimNewLines} "$1" $PythonExe
  ${If} $0 != 0
    StrCpy $PythonExe ""
  ${EndIf}

  ; 2. python из PATH
  ${If} $PythonExe == ""
    nsExec::ExecToStack 'cmd /c python -c "import sys;print(sys.executable)"'
    Pop $0
    Pop $1
    ${TrimNewLines} "$1" $PythonExe
    ${If} $0 != 0
      StrCpy $PythonExe ""
    ${EndIf}
  ${EndIf}

  ${If} $PythonExe == ""
    MessageBox MB_YESNO|MB_ICONEXCLAMATION "$(MSG_NO_PY)" IDNO +2
    ExecShell "open" "${APP_URL}"
    DetailPrint "Python not found"
    Goto deps_done
  ${EndIf}

  DetailPrint "$(MSG_PY_FOUND) $PythonExe"

  ; tkinter есть?
  nsExec::ExecToStack '"$PythonExe" -c "import tkinter"'
  Pop $0
  Pop $1
  ${If} $0 != 0
    MessageBox MB_OK|MB_ICONEXCLAMATION "$(MSG_NO_TK)"
  ${EndIf}

  DetailPrint "$(MSG_INSTALL_DEP)"
  ; сначала пробуем поставить пакеты для всех пользователей (мы уже админ),
  ; и только потом — в профиль текущего пользователя (нужно для Store-Python)
  nsExec::ExecToLog '"$PythonExe" -m pip install --upgrade yt-dlp imageio-ffmpeg'
  Pop $0
  ${If} $0 != 0
    DetailPrint "pip (system-wide) exit code: $0 — пробую с --user"
    nsExec::ExecToLog '"$PythonExe" -m pip install --user --upgrade yt-dlp imageio-ffmpeg'
    Pop $0
  ${EndIf}
  ${If} $0 != 0
    DetailPrint "pip exit code: $0"
    MessageBox MB_OK|MB_ICONINFORMATION "$(MSG_DEP_FAIL)"
  ${EndIf}

  deps_done:
SectionEnd

Section "$(SEC_DESKTOP)" SEC_DESKTOP
  CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$SYSDIR\wscript.exe" '"$INSTDIR\ytdlp-gui.vbs"' "$INSTDIR\app.ico" 0
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_MAIN} "$(SEC_MAIN_DESC)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DEPS} "$(SEC_DEPS_DESC)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} "$(SEC_DESKTOP_DESC)"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ------------------------------------------------------------------ функции

Function LaunchApp
  Exec '"$SYSDIR\wscript.exe" "$INSTDIR\ytdlp-gui.vbs"'
FunctionEnd

Function .onInit
  ; на 32-битной Windows тоже ставим в Program Files
  ${If} ${RunningX64}
    SetRegView 64
  ${EndIf}
FunctionEnd

Function un.onInit
  ${If} ${RunningX64}
    SetRegView 64
  ${EndIf}
FunctionEnd

; --------------------------------------------------------------- удаление

Section "Uninstall"
  Delete "$INSTDIR\youtube_downloader.py"
  Delete "$INSTDIR\ytdlp-gui.vbs"
  Delete "$INSTDIR\ytdlp-gui.cmd"
  Delete "$INSTDIR\app.ico"
  Delete "$INSTDIR\ytdlp-gui.png"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"

  Delete "$SMPROGRAMS\${APP_NAME}\*.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"
  Delete "$DESKTOP\${APP_NAME}.lnk"

  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}"
  DeleteRegKey HKLM "Software\${APP_ID}"

  IfSilent skipSettings
  MessageBox MB_YESNO|MB_ICONQUESTION "$(MSG_DEL_SET)" IDNO skipSettings
  RMDir /r "$APPDATA\ytdlp-gui"
  skipSettings:
SectionEnd
