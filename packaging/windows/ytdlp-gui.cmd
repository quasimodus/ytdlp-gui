@echo off
rem ytdlp-gui.cmd - command line mode (console window).
rem Example: ytdlp-gui.cmd "https://youtu.be/XXXX" --audio --bitrate 320
setlocal
set "APPDIR=%~dp0"
set "SCRIPT=%APPDIR%youtube_downloader.py"

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 "%SCRIPT%" %*
    goto done
)

where python >nul 2>&1
if %errorlevel%==0 (
    python "%SCRIPT%" %*
    goto done
)

echo Python 3 not found. Install it from https://www.python.org/downloads/windows/
pause
exit /b 1

:done
if "%~1"=="" pause
