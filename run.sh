#!/usr/bin/env bash
# Запуск YouTube Downloader: проверяет зависимости и запускает GUI.
set -u
cd "$(dirname "$0")" || exit 1

PY=${PYTHON:-python3}

say() { printf '%s\n' "$*"; }

if ! command -v "$PY" >/dev/null 2>&1; then
    say "Ошибка: не найден $PY. Установите Python 3.9+."
    exit 1
fi

# --- tkinter (нужен только для GUI, CLI работает без него) ------------------
if [ "$#" -eq 0 ] && ! "$PY" -c "import tkinter" >/dev/null 2>&1; then
    say "Не найден tkinter (графическая библиотека Python)."
    say "  Ubuntu/Debian: sudo apt install python3-tk"
    say "  Fedora:        sudo dnf install python3-tkinter"
    say "  Arch:          sudo pacman -S tk"
    say "  openSUSE:      sudo zypper install python3-tk"
    say ""
    say "Пока можно пользоваться командной строкой:"
    say "  $PY youtube_downloader.py --cli \"ССЫЛКА\" --audio"
    exit 1
fi

# --- yt-dlp ----------------------------------------------------------------
if ! "$PY" -c "import yt_dlp" >/dev/null 2>&1; then
    say "Устанавливаю yt-dlp…"
    "$PY" -m pip install --user --upgrade yt-dlp >/dev/null 2>&1 \
        || "$PY" -m pip install --user --upgrade --break-system-packages yt-dlp >/dev/null 2>&1 \
        || {
            say "Не удалось установить автоматически. Выполните вручную:"
            say "  $PY -m pip install --user yt-dlp"
            exit 1
        }
fi

# --- ffmpeg ----------------------------------------------------------------
if ! command -v ffmpeg >/dev/null 2>&1 \
   && ! "$PY" -c "import imageio_ffmpeg" >/dev/null 2>&1; then
    say "Внимание: ffmpeg не найден — MP3 и склейка видео работать не будут."
    say "  Ubuntu/Debian: sudo apt install ffmpeg"
    say "  или без прав root: $PY -m pip install --user imageio-ffmpeg"
    say ""
fi

exec "$PY" youtube_downloader.py "$@"
