#!/usr/bin/env python3
"""Рисует PNG-иконки приложения (запускать только при изменении дизайна).

Нужен Pillow:  python3 -m pip install --user pillow
Результат складывается в packaging/icons/ и попадает в .deb.
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "icons"
SIZES = (48, 128, 256)
SCALE = 8

ACCENT_TOP = (255, 59, 96)
ACCENT_BOTTOM = (224, 31, 69)


def render(size: int) -> Image.Image:
    big = size * SCALE
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))

    # фон: скруглённый квадрат с вертикальным градиентом
    radius = int(big * 0.22)
    rect = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    grad = Image.new("RGBA", (1, big))
    for y in range(big):
        t = y / max(1, big - 1)
        grad.putpixel(
            (0, y),
            (
                round(ACCENT_TOP[0] + (ACCENT_BOTTOM[0] - ACCENT_TOP[0]) * t),
                round(ACCENT_TOP[1] + (ACCENT_BOTTOM[1] - ACCENT_TOP[1]) * t),
                round(ACCENT_TOP[2] + (ACCENT_BOTTOM[2] - ACCENT_TOP[2]) * t),
                255,
            ),
        )
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [int(big * 0.03), int(big * 0.03), big - int(big * 0.03), big - int(big * 0.03)],
        radius=radius,
        fill=255,
    )
    rect = grad.resize((big, big))
    img.paste(rect, (0, 0), mask)

    draw = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)
    w = int(big * 0.078)  # толщина штриха

    # стрелка вниз
    cx = big // 2
    draw.line([(cx, int(big * 0.23)), (cx, int(big * 0.53))], fill=white, width=w)
    draw.line(
        [(int(big * 0.37), int(big * 0.41)), (cx, int(big * 0.53)), (int(big * 0.63), int(big * 0.41))],
        fill=white,
        width=w,
        joint="curve",
    )
    # «полка» приёмника
    draw.rounded_rectangle(
        [int(big * 0.28), int(big * 0.70), int(big * 0.72), int(big * 0.78)],
        radius=int(big * 0.04),
        fill=white,
    )
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for size in SIZES:
        icon = render(size)
        path = OUT / f"ytdlp-gui-{size}.png"
        icon.save(path)
        print("создано:", path.relative_to(OUT.parent.parent))


if __name__ == "__main__":
    main()
