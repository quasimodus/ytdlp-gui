# YouTube Downloader

[![build](https://github.com/quasimodus/ytdlp-gui/actions/workflows/build.yml/badge.svg)](https://github.com/quasimodus/ytdlp-gui/actions/workflows/build.yml)
[![latest release](https://img.shields.io/github/v/release/quasimodus/ytdlp-gui?label=release)](https://github.com/quasimodus/ytdlp-gui/releases/latest)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A tiny desktop GUI for [`yt-dlp`](https://github.com/yt-dlp/yt-dlp): download
YouTube video as MP4 or extract audio to MP3. Python + Tkinter, no heavy
dependencies. Builds for Ubuntu (`.deb`) and Windows (`.exe`) are in
[Releases](https://github.com/quasimodus/ytdlp-gui/releases).

Простая графическая оболочка для `yt-dlp`: скачивает видео в MP4 или сразу
извлекает аудио в MP3, умеет качать плейлисты целиком.

![Скриншот](docs/screenshot.png)

## Возможности

- 🎬 **Видео в MP4** — выбор максимального качества (до 4K), лучший доступный поток.
- 🎵 **Только MP3** — выбор битрейта (96…320 kbps), с обложкой и тегами.
- 📃 **Плейлисты** — нумерация файлов в отдельной папке плейлиста.
- 🧦 **Прокси** — http/https или socks5 на локальном порту (по умолчанию `127.0.0.1:8080`).
- 📥 **Несколько ссылок сразу** — по одной в строке, скачиваются по очереди.
- 📊 Прогресс, скорость, оставшееся время, журнал, отмена, кнопка «Открыть папку».
- 💾 Настройки (папка, формат, качество, прокси) запоминаются между запусками.
- ⌨️ Режим командной строки для скриптов и автоматизации.

## Установка

Готовые сборки — на странице
[Releases](https://github.com/quasimodus/ytdlp-gui/releases): `.deb` для Ubuntu и
`setup.exe` для Windows. Ниже — установка из исходников.

Нужен **Python 3.9+**.

### Ubuntu 24.04 — пакет .deb

```bash
# файл берём из раздела Releases
sudo apt install ./ytdlp-gui_1.1.0-1_all.deb
```

Пакет сам подтянет `python3-tk` и `yt-dlp` (а `ffmpeg` — как рекомендацию).
После установки приложение появляется в меню как **YouTube Downloader**,
в терминале доступна команда `ytdlp-gui`. Удаление: `sudo apt remove ytdlp-gui`.

Собрать пакет самому: `make deb` (нужен только `dpkg-deb`, результат —
`packaging/dist/ytdlp-gui_<версия>_all.deb`).

### Windows 10/11 — установщик .exe

Запустите `ytdlp-gui-1.1.0-setup.exe` из раздела Releases:

- ставится в `C:\Program Files\YouTube Downloader`, ярлыки в «Пуск» и на рабочем столе;
- отдельным пунктом можно сразу поставить `yt-dlp` и `ffmpeg` (через `pip`, ~35 МБ);
- в конце установщик предложит запустить программу; удаление — через
  «Параметры → Приложения» (там же, в списке программ).

Нужен **Python 3.9+** с python.org: установщик проверяет его и tkinter и, если
чего-то не хватает, предлагает скачать. Галочка *Add python.exe to PATH* при
установке Python обязательна. Файл не подписан сертификатом, поэтому SmartScreen
может показать предупреждение — «Подробнее» → «Выполнить всё равно».

Для запуска без окна консоли используется `ytdlp-gui.vbs` (ищет Python сама),
для командной строки — ярлык «Командная строка» или `ytdlp-gui.cmd`.

Собрать установщик самому: `make exe` (нужен `nsis`, работает и на Linux).

### Linux (без пакета)

```bash
# tkinter (графическая библиотека) — обычно нужен только пакет
sudo apt install python3-tk ffmpeg        # Debian / Ubuntu
sudo dnf install python3-tkinter ffmpeg   # Fedora
sudo pacman -S tk ffmpeg                  # Arch

pip install --user -U yt-dlp              # или ./run.sh сделает это сам
```

### Windows

1. Установите Python с [python.org](https://www.python.org/downloads/) (галочка *Add Python to PATH*).
2. Скачайте [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) и добавьте папку `bin` в `PATH`.
3. Запустите `run.bat` — yt-dlp установится автоматически.

### macOS

```bash
brew install ffmpeg
pip3 install -U yt-dlp
python3 youtube_downloader.py
```

### Про ffmpeg и JavaScript

- **ffmpeg** нужен для конвертации в MP3 и для склейки видео+звук (качества выше 720p).
  Если ставить его в систему не хочется: `pip install --user imageio-ffmpeg` —
  программа сама найдёт встроенный ffmpeg.
- Для части видео на YouTube `yt-dlp` требует JS-движок. Если в журнале появится
  предупреждение про *JavaScript runtime*, поставьте [Deno](https://deno.com/) или Node.js.
- YouTube часто меняется, поэтому держите `yt-dlp` свежим: `pip install -U yt-dlp`.

## Запуск

```bash
./run.sh                 # Linux / macOS
run.bat                  # Windows
python3 youtube_downloader.py
```

1. Вставьте ссылку (кнопка «Вставить» или Ctrl+V).
2. Выберите «Видео · MP4» или «Аудио · MP3», качество/битрейт.
3. Нажмите «Скачать» (или Ctrl+Enter в поле ссылки).

### Прокси

Поставьте галочку **«Прокси»**, выберите схему и укажите порт локального прокси
(хост по умолчанию `127.0.0.1`), например `http://127.0.0.1:8080` или
`socks5://127.0.0.1:1080`. Кнопка «Проверить» просто пробует подключиться к
порту и пишет в журнал, слушает его кто-то или нет. Прокси применяется ко всем
запросам: метаданные, видео и аудио.

- `http` / `https` и `socks5` / `socks5h` — свежий `yt-dlp` умеет их из коробки.
  Разница в socks-схемах: `socks5` резолвит DNS локально, `socks5h` — через прокси.
  На старых версиях `yt-dlp` для socks может понадобиться `pip install python-socks`.

## Командная строка

Любая ссылка в аргументах включает CLI-режим:

```bash
python3 youtube_downloader.py --cli "https://youtu.be/XXXX"              # лучшее видео
python3 youtube_downloader.py "https://youtu.be/XXXX" --quality 1080     # до 1080p
python3 youtube_downloader.py "https://youtu.be/XXXX" --audio --bitrate 320
python3 youtube_downloader.py "https://youtu.be/PLAYLIST" --playlist --out ~/Music
python3 youtube_downloader.py "https://youtu.be/XXXX" --proxy socks5://127.0.0.1:1080
```

| Аргумент | Значение |
| --- | --- |
| `--audio` | извлечь MP3 |
| `--quality N` | максимальная высота: 2160, 1440, 1080, 720, 480, 360 |
| `--bitrate N` | битрейт MP3 (по умолчанию 192) |
| `--out DIR` | папка сохранения |
| `--playlist` | скачать плейлист целиком |
| `--no-embed` | не встраивать обложку и теги в MP3 |
| `--proxy URL` | прокси, напр. `http://127.0.0.1:8080`, `socks5://127.0.0.1:1080` |

Код возврата: `0` — успех, `1` — были ошибки, `130` — прервано.

## Где хранятся настройки

`~/.config/ytdlp-gui/settings.json` (Linux), `%APPDATA%\ytdlp-gui\settings.json`
(Windows), `~/Library/Application Support/ytdlp-gui/settings.json` (macOS).

## Разработка

```bash
make run      # запустить GUI из исходников
make check    # py_compile + pyflakes
make deb      # .deb для Ubuntu  → packaging/dist/
make exe      # установщик NSIS  → packaging/dist/
make dist     # оба пакета
```

Для `make exe` нужен `nsis` (`sudo apt install nsis`) — `makensis` собирает
Windows-установщик и на Linux. CI (`.github/workflows/build.yml`) делает то же
самое на каждый тег `v*` и сам прикрепляет файлы к релизу.
Как опубликовать репозиторий и выпустить версию — в
[docs/PUBLISHING.md](docs/PUBLISHING.md).

## Файлы

```
youtube_downloader.py   всё приложение: GUI + движок скачивания + CLI
run.sh / run.bat        запуск с проверкой зависимостей
Makefile                короткие команды: run, check, deb, exe, dist
requirements.txt        зависимости Python
packaging/              .deb: control, ярлык, иконки, man, postinst
packaging/windows/      .exe: NSIS-скрипт, лаунчеры .vbs/.cmd, app.ico
docs/screenshot.png     скриншот интерфейса
docs/PUBLISHING.md      как выложить проект на GitHub и выпустить релиз
.github/workflows/      CI: проверка кода, сборка пакетов, релиз по тегу
```
