# Публикация на GitHub

Короткая инструкция: как залить проект и выпустить релиз с пакетами.
Данные владельца уже подставлены: **quasimodus** / **diablero797@gmail.com**.

## 1. Где что менять (если понадобится)

Реквизиты встречаются в трёх файлах:

| Файл | Что внутри |
| --- | --- |
| `README.md` | бейджи и ссылки на Releases (`github.com/quasimodus/ytdlp-gui`) |
| `packaging/build_deb.sh` | `MAINTAINER` и `Homepage` в control-файле `.deb` |
| `packaging/copyright` | строка `Source:` |

```bash
grep -rln "quasimodus" . --exclude-dir=.git
```

Версия живёт в одном месте — `APP_VERSION` в `youtube_downloader.py`;
имя пакета — в `packaging/build_deb.sh`.

## 2. Репозиторий и первый push

Репозиторий уже инициализирован: ветка `main`, коммит и тег `v1.1.0`.
Remote можно добавить сразу:

```bash
cd ytdlp-gui
git remote add origin git@github.com:quasimodus/ytdlp-gui.git
git push -u origin main
```

Если репозитория на GitHub ещё нет:

```bash
gh repo create quasimodus/ytdlp-gui --public --source=. --push \
  --description "GUI для скачивания видео и музыки с YouTube через yt-dlp"
```

Если создаёте на сайте (New repository, без README), то после `git remote add`
останется `git push -u origin main`.

## 3. Релиз с готовыми пакетами

Workflow `.github/workflows/build.yml` на каждый тег `v*` собирает `.deb` и
`.exe`, прогоняет `lintian` и прикрепляет файлы к релизу.

```bash
git tag -a v1.1.0 -m "YouTube Downloader 1.1.0"   # если тега ещё нет
git push origin v1.1.0
```

Через пару минут появится релиз с `ytdlp-gui_1.1.0-1_all.deb` и
`ytdlp-gui-1.1.0-setup.exe`. Секреты настраивать не нужно — используется
встроенный `GITHUB_TOKEN`.

Приложить локально собранные файлы:

```bash
make dist                                              # .deb и .exe в packaging/dist/
gh release create v1.1.0 packaging/dist/* \
  --title "YouTube Downloader 1.1.0" --generate-notes
```

## 4. Что не попадает в репозиторий

`packaging/dist/`, `packaging/build/`, `__pycache__`, `*.deb`, `*.exe` —
перечислены в `.gitignore`. Бинарники живут в Releases, а не в истории git:
репозиторий остаётся маленьким, а теги — воспроизводимыми.

## 5. Мелочи, о которых легко забыть

- **Скриншот** для README — `docs/screenshot.png`; после смены интерфейса
  переснимите его, иначе картинка разойдётся с программой.
- **Версия** меняется в `APP_VERSION`; после этого `make deb` / `make exe`
  соберут пакеты с новым номером, а `packaging/changelog` стоит дополнить
  новой записью (её видно через `apt changelog`).
- **Лицензия** — MIT (`LICENSE`); год и имя при желании поправьте в
  `packaging/copyright`.
- **Windows-установщик не подписан** — при первом запуске будет предупреждение
  SmartScreen. Это нормально для проектов без сертификата code signing.
- CI ставит `nsis` из репозитория Ubuntu и собирает `.exe` на Linux —
  `makensis` для этого и предназначен, Windows-раннер не нужен.
- Полезные темы репозитория: `youtube`, `yt-dlp`, `tkinter`, `gui`, `mp3`,
  `proxy`, `debian-package`, `nsis`.
