@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY=python"
where py >nul 2>&1 && set "PY=py"

%PY% -c "import yt_dlp" >nul 2>&1
if errorlevel 1 (
    echo Устанавливаю yt-dlp...
    %PY% -m pip install --upgrade yt-dlp
    if errorlevel 1 (
        echo.
        echo Не удалось установить yt-dlp. Проверьте, что Python установлен и добавлен в PATH.
        pause
        exit /b 1
    )
)

where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo.
    echo Внимание: ffmpeg не найден в PATH - MP3 и склейка видео работать не будут.
    echo Скачайте ffmpeg: https://www.gyan.dev/ffmpeg/builds/ и добавьте bin в PATH.
    echo.
)

%PY% youtube_downloader.py %*
if errorlevel 1 pause
