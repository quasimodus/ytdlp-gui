#!/usr/bin/env bash
#
# Сборка .deb-пакета ytdlp-gui (архитектура all, без root и без debhelper).
#
#   ./packaging/build_deb.sh
#
# Результат: packaging/dist/ytdlp-gui_<версия>_all.deb
# Установка: sudo apt install ./packaging/dist/ytdlp-gui_*.deb

set -eu

PKG="ytdlp-gui"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$(dirname "$HERE")"
BUILD="$HERE/build"
DIST="$HERE/dist"

VERSION="$(grep -oP '^APP_VERSION = "\K[^"]+' "$SRC/youtube_downloader.py")"
[ -n "$VERSION" ] || { echo "Не удалось определить версию" >&2; exit 1; }

DEB_VERSION="${VERSION}-1"
ROOT="$BUILD/${PKG}_${DEB_VERSION}_all"
MAINTAINER="${MAINTAINER:-quasimodus <diablero797@gmail.com>}"

echo "==> Сборка $PKG $DEB_VERSION (all)"

rm -rf "$BUILD"
mkdir -p "$DIST" "$ROOT/DEBIAN"
mkdir -p "$ROOT/usr/bin"
mkdir -p "$ROOT/usr/lib/$PKG"
mkdir -p "$ROOT/usr/share/applications"
mkdir -p "$ROOT/usr/share/icons/hicolor/scalable/apps"
mkdir -p "$ROOT/usr/share/icons/hicolor/48x48/apps"
mkdir -p "$ROOT/usr/share/icons/hicolor/128x128/apps"
mkdir -p "$ROOT/usr/share/icons/hicolor/256x256/apps"
mkdir -p "$ROOT/usr/share/pixmaps"
mkdir -p "$ROOT/usr/share/doc/$PKG"
mkdir -p "$ROOT/usr/share/man/man1"

# --- программа -------------------------------------------------------------
install -m 0644 "$SRC/youtube_downloader.py" "$ROOT/usr/lib/$PKG/youtube_downloader.py"
install -m 0644 "$HERE/icons/$PKG-256.png" "$ROOT/usr/lib/$PKG/ytdlp-gui.png"

cat > "$ROOT/usr/bin/$PKG" <<'LAUNCHER'
#!/bin/sh
# ytdlp-gui — графическая оболочка для yt-dlp.
# Без аргументов открывает окно, со ссылкой работает как CLI:
#   ytdlp-gui "https://youtu.be/XXXX" --audio
exec /usr/bin/python3 /usr/lib/ytdlp-gui/youtube_downloader.py "$@"
LAUNCHER
chmod 0755 "$ROOT/usr/bin/$PKG"

# --- ярлык и иконки --------------------------------------------------------
install -m 0644 "$HERE/$PKG.desktop" "$ROOT/usr/share/applications/$PKG.desktop"
install -m 0644 "$HERE/$PKG.svg" "$ROOT/usr/share/icons/hicolor/scalable/apps/$PKG.svg"
install -m 0644 "$HERE/icons/$PKG-48.png" "$ROOT/usr/share/icons/hicolor/48x48/apps/$PKG.png"
install -m 0644 "$HERE/icons/$PKG-128.png" "$ROOT/usr/share/icons/hicolor/128x128/apps/$PKG.png"
install -m 0644 "$HERE/icons/$PKG-256.png" "$ROOT/usr/share/icons/hicolor/256x256/apps/$PKG.png"
install -m 0644 "$HERE/icons/$PKG-256.png" "$ROOT/usr/share/pixmaps/$PKG.png"

# --- документация ----------------------------------------------------------
install -m 0644 "$HERE/copyright" "$ROOT/usr/share/doc/$PKG/copyright"
install -m 0644 "$SRC/README.md" "$ROOT/usr/share/doc/$PKG/README.md"
install -m 0644 "$SRC/LICENSE" "$ROOT/usr/share/doc/$PKG/LICENSE"
gzip -9n -c "$HERE/changelog" > "$ROOT/usr/share/doc/$PKG/changelog.Debian.gz"
chmod 0644 "$ROOT/usr/share/doc/$PKG/changelog.Debian.gz"
gzip -9n -c "$HERE/$PKG.1" > "$ROOT/usr/share/man/man1/$PKG.1.gz"
chmod 0644 "$ROOT/usr/share/man/man1/$PKG.1.gz"

# --- служебные скрипты -----------------------------------------------------
install -m 0755 "$HERE/postinst" "$ROOT/DEBIAN/postinst"
install -m 0755 "$HERE/postrm" "$ROOT/DEBIAN/postrm"

# --- control ---------------------------------------------------------------
INSTALLED_SIZE="$(du -sk --exclude=DEBIAN "$ROOT" | cut -f1)"

cat > "$ROOT/DEBIAN/control" <<CONTROL
Package: $PKG
Version: $DEB_VERSION
Architecture: all
Maintainer: $MAINTAINER
Installed-Size: $INSTALLED_SIZE
Depends: python3:any, python3-tk, yt-dlp
Recommends: ffmpeg
Suggests: python3-imageio-ffmpeg
Section: video
Priority: optional
Homepage: https://github.com/quasimodus/ytdlp-gui
Description: simple GUI for downloading YouTube video and audio via yt-dlp
 A small desktop application that downloads videos in MP4 (up to 4K) or
 extracts audio to MP3 at a selectable bitrate.
 .
 It supports playlists, several URLs at once, live progress with speed and
 ETA, cancelling, HTTP/HTTPS/SOCKS proxy settings and remembers its options
 between runs. The same program works from the command line for scripting.
CONTROL
chmod 0644 "$ROOT/DEBIAN/control"

# --- сборка ----------------------------------------------------------------
DEB="$DIST/${PKG}_${DEB_VERSION}_all.deb"
find "$ROOT" -type d -exec chmod 0755 {} +
find "$ROOT" -type f -exec chmod go-w {} +
dpkg-deb --build --root-owner-group "$ROOT" "$DEB" >/dev/null

echo "==> Готово: $DEB"
dpkg-deb -f "$DEB" Package Version Architecture Installed-Size Depends

if command -v desktop-file-validate >/dev/null 2>&1; then
    echo "==> Проверка .desktop"
    desktop-file-validate "$HERE/$PKG.desktop" && echo "    ок"
fi

if command -v lintian >/dev/null 2>&1; then
    echo "==> lintian"
    lintian --tag-display-limit 0 "$DEB" || true
fi

# дерево сборки больше не нужно
rm -rf "$BUILD"

