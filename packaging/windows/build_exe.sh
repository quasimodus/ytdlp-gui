#!/usr/bin/env bash
#
# Сборка установщика для Windows 10/11 (NSIS).
#
#   sudo apt install nsis          # на Ubuntu/Debian
#   ./packaging/windows/build_exe.sh
#
# Результат: packaging/dist/ytdlp-gui-<версия>-setup.exe
#
# Скрипт работает и на Linux, и на Windows (Git Bash / MSYS2):
# makensis — кросс-компилятор, ему всё равно, под какой ОС собирать.

set -eu

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$(dirname "$(dirname "$HERE")")"
BUILD="$HERE/build"
DIST="$SRC/packaging/dist"

VERSION="$(grep -oP '^APP_VERSION = "\K[^"]+' "$SRC/youtube_downloader.py")"
[ -n "$VERSION" ] || { echo "Не удалось определить версию" >&2; exit 1; }

MAKENSIS="${MAKENSIS:-makensis}"
if ! command -v "$MAKENSIS" >/dev/null 2>&1; then
    echo "Не найден makensis. Установите NSIS:" >&2
    echo "  Ubuntu/Debian: sudo apt install nsis" >&2
    echo "  Windows:       https://nsis.sourceforge.io/Download" >&2
    exit 1
fi

echo "==> Установщик ytdlp-gui $VERSION"

rm -rf "$BUILD"
mkdir -p "$BUILD" "$DIST"

# VBScript в UTF-16LE с BOM: так WSH правильно читает кириллицу.
python3 - "$HERE/ytdlp-gui.vbs" "$BUILD/ytdlp-gui.vbs" <<'PY'
import sys
from pathlib import Path

src, dst = (Path(p) for p in sys.argv[1:3])
text = src.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n")
dst.write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))
print("   ytdlp-gui.vbs -> UTF-16LE")
PY

OUT="$DIST/ytdlp-gui-${VERSION}-setup.exe"

"$MAKENSIS" -V2 \
    -DAPP_VERSION="$VERSION" \
    -DOUTFILE="$OUT" \
    "$HERE/ytdlp-gui.nsi"

echo
echo "==> Готово: $OUT"
ls -lh "$OUT" | awk '{print "    размер:", $5}'
if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$OUT" | awk '{print "    sha256:", $1}'
fi
if command -v file >/dev/null 2>&1; then
    file "$OUT" | sed 's/^/    /'
fi

# временные файлы (перекодированный .vbs) больше не нужны
rm -rf "$BUILD"

