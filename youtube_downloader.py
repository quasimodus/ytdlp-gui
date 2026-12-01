#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YouTube Downloader — графическая обёртка над yt-dlp.

Умеет:
  • скачивать видео в MP4 (с выбором максимального качества);
  • сразу извлекать аудио в MP3 (с выбором битрейта);
  • качать целый плейлист (с нумерацией файлов в отдельной папке);
  • показывать прогресс, скорость и оставшееся время;
  • запоминать настройки между запусками.

Запуск GUI:   python3 youtube_downloader.py
Запуск CLI:   python3 youtube_downloader.py --cli "https://youtu.be/..." --audio

Зависимости:
  pip install yt-dlp          (обязательно)
  ffmpeg в PATH               (нужен для MP3 и для склейки видео)
  pip install imageio-ffmpeg  (необязательно: ffmpeg без установки в систему)
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "YouTube Downloader"
APP_VERSION = "1.1.0"

try:
    import yt_dlp

    YTDLP_VERSION = getattr(yt_dlp.version, "__version__", "?")
    YTDLP_ERROR = None
except Exception as exc:  # модуль не установлен
    yt_dlp = None
    YTDLP_VERSION = None
    YTDLP_ERROR = str(exc)

# --------------------------------------------------------------------------- #
#  Оформление
# --------------------------------------------------------------------------- #

C = {
    "bg": "#111318",
    "card": "#191c23",
    "card2": "#232833",
    "border": "#2a2f3c",
    "fg": "#e7e9ee",
    "muted": "#8b93a7",
    "accent": "#ff2d55",
    "accent_hover": "#ff4d6d",
    "hover": "#2c3240",
    "ok": "#4ade80",
    "warn": "#fbbf24",
    "err": "#ff6b6b",
    "log": "#a7b0c0",
}

VIDEO_QUALITIES = [
    ("Лучшее", None),
    ("2160p (4K)", 2160),
    ("1440p (2K)", 1440),
    ("1080p (Full HD)", 1080),
    ("720p (HD)", 720),
    ("480p", 480),
    ("360p", 360),
]

AUDIO_BITRATES = ["320", "256", "192", "128", "96"]

# --------------------------------------------------------------------------- #
#  Вспомогательные функции
# --------------------------------------------------------------------------- #


def find_ffmpeg() -> str | None:
    """Ищем ffmpeg: в PATH, рядом с программой, затем в imageio-ffmpeg."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    for folder in (Path(__file__).resolve().parent / "bin", Path.cwd() / "bin"):
        for name in ("ffmpeg", "ffmpeg.exe"):
            cand = folder / name
            if cand.exists():
                return str(cand)
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def ytdlp_is_stale() -> bool:
    """yt-dlp из репозитория Ubuntu обычно старше года и уже не работает с YouTube."""
    if not YTDLP_VERSION:
        return False
    match = re.match(r"(\d{4})\.", YTDLP_VERSION)
    return bool(match) and int(match.group(1)) < datetime.date.today().year


def stale_ytdlp_hint() -> str:
    return (
        f"Внимание: yt-dlp {YTDLP_VERSION} устарел — YouTube может не работать. "
        "Обновите: pip install --user -U yt-dlp"
    )


def config_file() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "ytdlp-gui" / "settings.json"


def load_settings() -> dict:
    try:
        with open(config_file(), "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_settings(data: dict) -> None:
    try:
        cfg = config_file()
        cfg.parent.mkdir(parents=True, exist_ok=True)
        with open(cfg, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


def default_folder() -> str:
    for name in ("Downloads", "Загрузки"):
        p = Path.home() / name
        if p.is_dir():
            return str(p)
    return str(Path.home())


def human_size(num: float | None) -> str:
    if not num:
        return "—"
    num = float(num)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if num < 1024:
            return f"{num:.0f} {unit}" if unit == "Б" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} ТБ"


def human_speed(num: float | None) -> str:
    return "—" if not num else human_size(num) + "/с"


def human_eta(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, sec = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{sec:02d}"
    return f"{minutes:02d}:{sec:02d}"


def extract_urls(text: str) -> list[str]:
    """Достаём ссылки из произвольного текста (по одной на строку тоже можно)."""
    text = text or ""
    urls = re.findall(r"https?://[^\s\"'<>]+", text)
    if urls:
        return [u.rstrip(").,;]") for u in urls]
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


# --------------------------------------------------------------------------- #
#  Движок скачивания (общий для GUI и CLI)
# --------------------------------------------------------------------------- #


class Cancelled(Exception):
    """Пользователь нажал «Отмена»."""


@dataclass
class Job:
    url: str
    audio: bool = False
    height: int | None = None
    bitrate: str = "192"
    outdir: str = ""
    playlist: bool = False
    embed: bool = True
    proxy: str | None = None


class _Logger:
    """Пробрасывает сообщения yt-dlp в интерфейс."""

    def __init__(self, emit):
        self.emit = emit
        self.last_error = ""

    def debug(self, msg):
        if msg.startswith("[debug] "):
            return
        self.emit("log", msg)

    def info(self, msg):
        self.emit("log", msg)

    def warning(self, msg):
        self.emit("log", "Внимание: " + msg)

    def error(self, msg):
        self.last_error = msg
        self.emit("log", "Ошибка: " + msg)


class DownloadEngine:
    """Последовательное скачивание списка задач с прогрессом и отменой."""

    def __init__(self, emit, ffmpeg: str | None):
        self.emit = emit
        self.ffmpeg = ffmpeg
        self._cancel = threading.Event()
        self._logger = _Logger(emit)

    # -- управление -------------------------------------------------------
    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self, jobs: list[Job]) -> dict:
        total = len(jobs)
        done = failed = 0
        for idx, job in enumerate(jobs):
            if self.cancelled:
                break
            self.emit("status", f"[{idx + 1}/{total}] Получаю информацию…")
            self.emit("log", f"→ {job.url}")
            try:
                self._download(job, idx, total)
                done += 1
                self.emit("log", ("Готово", "ok"))
            except Cancelled:
                self.emit("log", ("Скачивание отменено", "warn"))
                break
            except Exception as exc:
                failed += 1
                msg = str(exc)
                # yt-dlp уже написал эту ошибку в журнал через logger
                if not (self._logger.last_error and msg in self._logger.last_error):
                    self.emit("log", (f"Ошибка: {msg}", "err"))
            self.emit("progress", {"pct": 100.0 * (idx + 1) / total})

        summary = {
            "done": done,
            "failed": failed,
            "total": total,
            "cancelled": self.cancelled,
        }
        self.emit("done", summary)
        return summary

    # -- внутреннее -------------------------------------------------------
    def _download(self, job: Job, idx: int, total: int) -> None:
        if yt_dlp is None:
            raise RuntimeError(
                "модуль yt-dlp не установлен. Выполните: pip install yt-dlp"
            )
        opts = self._options(job, idx, total)
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([job.url])

    def _options(self, job: Job, idx: int, total: int) -> dict:
        outdir = Path(job.outdir).expanduser()
        outdir.mkdir(parents=True, exist_ok=True)

        if job.playlist:
            template = "%(playlist_title,playlist_id|Плейлист).80s/%(playlist_index)02d - %(title).140s.%(ext)s"
        else:
            template = "%(title).140s.%(ext)s"

        opts: dict = {
            "paths": {"home": str(outdir)},
            "outtmpl": {"default": template},
            "format": self._format(job),
            "noplaylist": not job.playlist,
            "ignoreerrors": bool(job.playlist),
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": self._logger,
            "progress_hooks": [self._progress_hook(idx, total)],
            "postprocessor_hooks": [self._postproc_hook()],
            "retries": 10,
            "fragment_retries": 10,
            "concurrent_fragment_downloads": 4,
            "socket_timeout": 30,
            "continuedl": True,
            "overwrites": False,
            "windowsfilenames": os.name == "nt",
        }
        if self.ffmpeg:
            opts["ffmpeg_location"] = self.ffmpeg
        if job.proxy:
            opts["proxy"] = job.proxy

        if job.audio:
            pp: list[dict] = []
            if self.ffmpeg:
                pp.append(
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": job.bitrate,
                    }
                )
                if job.embed:
                    pp.append({"key": "EmbedThumbnail"})
                    pp.append({"key": "FFmpegMetadata", "add_metadata": True})
                    opts["writethumbnail"] = True
            if pp:
                opts["postprocessors"] = pp
        else:
            if self.ffmpeg:
                opts["merge_output_format"] = "mp4/mkv"

        return opts

    def _format(self, job: Job) -> str:
        if job.audio:
            return "bestaudio/best"

        height = job.height
        if self.ffmpeg:
            video = f"bv*[height<={height}]" if height else "bv*"
            merged = f"bv*[ext=mp4][height<={height}]+ba[ext=m4a]" if height else "bv*[ext=mp4]+ba[ext=m4a]"
            return f"{merged}/{video}+ba/b[height<={height}]/b" if height else f"{merged}/bv*+ba/b"
        # без ffmpeg склейка невозможна — берём готовый файл
        if height:
            return f"b[ext=mp4][height<={height}]/b[height<={height}]/b"
        return "b[ext=mp4]/b"

    def _progress_hook(self, idx: int, total: int):
        # Для DASH-видео yt-dlp качает два потока (видео и звук) последовательно.
        # Держим прогресс монотонным: доля задачи = (готовых потоков + доля текущего) / всего.
        state = {"streams": 1, "ready": 0, "announced": False}

        def hook(d):
            if self.cancelled:
                raise Cancelled()
            if d.get("status") == "downloading":
                if not state["announced"]:
                    state["announced"] = True
                    self.emit("status", f"[{idx + 1}/{total}] Скачивание…")
                info = d.get("info_dict") or {}
                requested = info.get("requested_formats")
                if requested:
                    state["streams"] = max(1, len(requested))
                total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                got = d.get("downloaded_bytes") or 0
                frac = (got / total_bytes) if total_bytes else 0.0
                done = min(state["ready"] + min(frac, 1.0), state["streams"])
                self.emit(
                    "progress",
                    {
                        "pct": 100.0 * (idx + done / state["streams"]) / total,
                        "file_pct": frac * 100.0,
                        "got": got,
                        "size": total_bytes,
                        "speed": d.get("speed"),
                        "eta": d.get("eta"),
                        "idx": idx + 1,
                        "n": total,
                    },
                )
            elif d.get("status") == "finished":
                got = d.get("downloaded_bytes") or 0
                total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                if not total_bytes or got >= total_bytes * 0.99:
                    state["ready"] += 1
                self.emit("status", f"[{idx + 1}/{total}] Обработка файла…")
            elif d.get("status") == "error":
                self.emit("log", ("Ошибка загрузки потока", "err"))

        return hook

    def _postproc_hook(self):
        def hook(d):
            if self.cancelled:
                raise Cancelled()
            if d.get("status") != "started":
                return
            name = d.get("postprocessor", "")
            if "ExtractAudio" in name:
                self.emit("status", "Конвертация в MP3…")
            elif "Merger" in name:
                self.emit("status", "Объединение видео и звука…")
            elif "EmbedThumbnail" in name:
                self.emit("status", "Встраиваю обложку…")
            elif "FFmpegMetadata" in name:
                self.emit("status", "Записываю теги…")

        return hook


# --------------------------------------------------------------------------- #
#  Графический интерфейс
# --------------------------------------------------------------------------- #


class App:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import font as tkfont
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.root = root
        self.cfg = load_settings()
        self.queue: queue.Queue = queue.Queue()
        self.engine: DownloadEngine | None = None
        self.worker: threading.Thread | None = None
        self.ffmpeg = find_ffmpeg()

        families = set(tkfont.families(root))
        self.font = next(
            (f for f in ("Inter", "Segoe UI", "SF Pro Text", "Ubuntu", "Noto Sans", "DejaVu Sans")
             if f in families),
            "TkDefaultFont",
        )
        self.mono = next(
            (f for f in ("JetBrains Mono", "Cascadia Mono", "Consolas", "Ubuntu Mono",
                         "DejaVu Sans Mono", "Courier New")
             if f in families),
            "TkFixedFont",
        )

        root.title(APP_NAME)
        root.configure(bg=C["bg"])
        root.minsize(800, 700)
        self._center(880, 760)
        self._icon = self._load_icon()

        self._build_style()
        self._build_ui()
        self._restore()
        self._poll()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # -- оформление -------------------------------------------------------
    def _load_icon(self):
        """Иконка окна и панели задач (PNG рядом со скриптом, если есть)."""
        base = Path(__file__).resolve().parent
        for folder in (base, base / "icons"):
            for name in ("ytdlp-gui.png", "icon.png"):
                path = folder / name
                if not path.exists():
                    continue
                try:
                    image = self.tk.PhotoImage(file=str(path))
                    self.root.iconphoto(True, image)
                    return image
                except Exception:
                    continue
        return None

    def _center(self, w: int, h: int) -> None:
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 3)}")

    def _build_style(self) -> None:
        ttk = self.ttk
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "TCombobox",
            fieldbackground=C["card2"],
            background=C["card2"],
            foreground=C["fg"],
            arrowcolor=C["muted"],
            bordercolor=C["border"],
            lightcolor=C["card2"],
            darkcolor=C["card2"],
            padding=5,
            relief="flat",
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", C["card2"]), ("disabled", C["card"])],
            foreground=[("readonly", C["fg"]), ("disabled", "#5b6478")],
            selectbackground=[("readonly", C["card2"])],
            selectforeground=[("readonly", C["fg"])],
            arrowcolor=[("disabled", C["border"])],
        )
        self.root.option_add("*TCombobox*Listbox.background", C["card2"])
        self.root.option_add("*TCombobox*Listbox.foreground", C["fg"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", C["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.root.option_add("*TCombobox*Listbox.borderWidth", 0)

        style.configure(
            "Accent.Horizontal.TProgressbar",
            troughcolor=C["card2"],
            background=C["accent"],
            bordercolor=C["card2"],
            lightcolor=C["accent"],
            darkcolor=C["accent"],
            thickness=8,
        )

    # -- мелкие конструкторы ----------------------------------------------
    def _card(self, parent, pady=(0, 12)):
        tk = self.tk
        frame = tk.Frame(
            parent,
            bg=C["card"],
            highlightthickness=1,
            highlightbackground=C["border"],
        )
        frame.pack(fill="x", pady=pady)
        inner = tk.Frame(frame, bg=C["card"], padx=14, pady=12)
        inner.pack(fill="both", expand=True)
        return inner

    def _label(self, parent, text, muted=False, size=10, **kw):
        tk = self.tk
        return tk.Label(
            parent,
            text=text,
            bg=kw.pop("bg", C["card"]),
            fg=C["muted"] if muted else C["fg"],
            font=(self.font, size) if not kw.pop("bold", False) else (self.font, size, "bold"),
            **kw,
        )

    def _button(self, parent, text, command, kind="normal", **kw):
        tk = self.tk
        if kind == "accent":
            bg, fg, hover = C["accent"], "#ffffff", C["accent_hover"]
        else:
            bg, fg, hover = C["card2"], C["fg"], C["hover"]
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover,
            activeforeground=fg,
            relief="flat",
            bd=0,
            highlightthickness=0,
            takefocus=0,
            padx=kw.pop("padx", 16),
            pady=kw.pop("pady", 9),
            cursor="hand2",
            font=(self.font, 10, "bold" if kind == "accent" else "normal"),
            disabledforeground="#ffc2ce" if kind == "accent" else C["muted"],
            **kw,
        )
        btn.bind("<Enter>", lambda e: btn.configure(bg=hover) if btn["state"] != "disabled" else None)
        btn.bind("<Leave>", lambda e: btn.configure(bg=bg) if btn["state"] != "disabled" else None)
        return btn

    def _entry(self, parent, textvariable=None, **kw):
        tk = self.tk
        return tk.Entry(
            parent,
            textvariable=textvariable,
            bg=C["card2"],
            fg=C["fg"],
            insertbackground=C["fg"],
            disabledbackground=C["card"],
            disabledforeground="#5b6478",
            readonlybackground=C["card2"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=C["border"],
            highlightcolor=C["accent"],
            font=(self.font, 10),
            **kw,
        )

    # -- интерфейс ---------------------------------------------------------
    def _build_ui(self) -> None:
        tk, ttk = self.tk, self.ttk

        wrap = tk.Frame(self.root, bg=C["bg"], padx=18, pady=16)
        wrap.pack(fill="both", expand=True)

        # Шапка
        head = tk.Frame(wrap, bg=C["bg"])
        head.pack(fill="x", pady=(0, 14))
        tk.Label(
            head, text="YouTube Downloader", bg=C["bg"], fg=C["fg"],
            font=(self.font, 17, "bold"),
        ).pack(side="left")
        tk.Label(
            head,
            text=f"yt-dlp {YTDLP_VERSION or '—'}",
            bg=C["bg"],
            fg=C["muted"],
            font=(self.font, 9),
        ).pack(side="right", pady=(6, 0))

        # 1. Ссылки
        c1 = self._card(wrap)
        row = tk.Frame(c1, bg=C["card"])
        row.pack(fill="x")
        self._label(row, "Ссылка на видео, музыку или плейлист").pack(side="left")
        self._label(row, "можно несколько — по одной в строке · Ctrl+Enter — скачать",
                    muted=True, size=9).pack(side="left", padx=(8, 0))
        self._button(row, "Вставить", self._paste, padx=10, pady=3).pack(side="right")

        self.url_text = tk.Text(
            c1,
            height=2,
            bg=C["card2"],
            fg=C["fg"],
            insertbackground=C["fg"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=C["border"],
            highlightcolor=C["accent"],
            font=(self.font, 11),
            wrap="word",
            padx=10,
            pady=8,
        )
        self.url_text.pack(fill="x", pady=(10, 0))
        self.url_text.bind("<Control-Return>", lambda e: (self._start(), "break")[1])
        self.root.bind("<Control-Return>", lambda e: self._start())

        # 2. Параметры
        c2 = self._card(wrap)
        modes = tk.Frame(c2, bg=C["card"])
        modes.pack(fill="x")

        self.mode = tk.StringVar(value="video")
        self.seg = tk.Frame(modes, bg=C["card2"], padx=2, pady=2)
        self.seg.pack(side="left")
        self.seg_buttons: dict[str, tk.Label] = {}
        for value, text in (("video", "Видео · MP4"), ("audio", "Аудио · MP3")):
            lbl = tk.Label(
                self.seg,
                text=text,
                padx=20,
                pady=7,
                cursor="hand2",
                font=(self.font, 10, "bold"),
            )
            lbl.pack(side="left", padx=1)
            lbl.bind("<Button-1>", lambda _e, v=value: self._set_mode(v))
            lbl.bind("<Enter>", lambda _e, v=value: self._hover_seg(v, True))
            lbl.bind("<Leave>", lambda _e, v=value: self._hover_seg(v, False))
            self.seg_buttons[value] = lbl

        opts = tk.Frame(c2, bg=C["card"])
        opts.pack(fill="x", pady=(12, 0))

        self._label(opts, "Качество видео").grid(row=0, column=0, sticky="w")
        self._label(opts, "Битрейт MP3").grid(row=0, column=1, sticky="w", padx=(18, 0))

        self.quality_var = tk.StringVar(value=VIDEO_QUALITIES[3][0])
        self.quality_box = ttk.Combobox(
            opts,
            textvariable=self.quality_var,
            values=[label for label, _ in VIDEO_QUALITIES],
            state="readonly",
            width=18,
            font=(self.font, 10),
        )
        self.quality_box.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self.bitrate_var = tk.StringVar(value="192 kbps")
        self.bitrate_box = ttk.Combobox(
            opts,
            textvariable=self.bitrate_var,
            values=[f"{b} kbps" for b in AUDIO_BITRATES],
            state="disabled",
            width=12,
            font=(self.font, 10),
        )
        self.bitrate_box.grid(row=1, column=1, sticky="w", padx=(18, 0), pady=(4, 0))

        self.playlist_var = tk.BooleanVar(value=False)
        self.embed_var = tk.BooleanVar(value=True)
        flags = tk.Frame(opts, bg=C["card"])
        flags.grid(row=0, column=2, rowspan=2, sticky="w", padx=(26, 0))
        tk.Checkbutton(
            flags, text="Весь плейлист", variable=self.playlist_var,
            bg=C["card"], fg=C["fg"], selectcolor=C["card2"],
            activebackground=C["card"], activeforeground=C["fg"],
            highlightthickness=0, bd=0, font=(self.font, 10), cursor="hand2",
        ).pack(anchor="w")
        self.embed_check = tk.Checkbutton(
            flags, text="Обложка и теги", variable=self.embed_var,
            bg=C["card"], fg=C["fg"], selectcolor=C["card2"],
            activebackground=C["card"], activeforeground=C["fg"],
            disabledforeground=C["border"],
            highlightthickness=0, bd=0, font=(self.font, 10), cursor="hand2",
        )
        self.embed_check.pack(anchor="w", pady=(4, 0))

        # 2.1 Прокси
        proxy = tk.Frame(c2, bg=C["card"])
        proxy.pack(fill="x", pady=(12, 0))

        self.proxy_var = tk.BooleanVar(value=False)
        self.proxy_check = tk.Checkbutton(
            proxy, text="Прокси", variable=self.proxy_var, command=self._sync_proxy,
            bg=C["card"], fg=C["fg"], selectcolor=C["card2"],
            activebackground=C["card"], activeforeground=C["fg"],
            highlightthickness=0, bd=0, font=(self.font, 10), cursor="hand2",
        )
        self.proxy_check.pack(side="left")

        self.proxy_scheme_var = tk.StringVar(value="http")
        self.proxy_scheme_box = ttk.Combobox(
            proxy,
            textvariable=self.proxy_scheme_var,
            values=["socks5", "socks5h", "http", "https"],
            state="disabled",
            width=9,
            font=(self.font, 10),
        )
        self.proxy_scheme_box.pack(side="left", padx=(10, 0))

        self.proxy_host_var = tk.StringVar(value="127.0.0.1")
        self.proxy_host_entry = self._entry(
            proxy, textvariable=self.proxy_host_var, width=14
        )
        self.proxy_host_entry.pack(side="left", padx=(6, 0), ipady=4)

        self._label(proxy, ":", muted=True).pack(side="left", padx=4)

        self.proxy_port_var = tk.StringVar(value="8080")
        self.proxy_port_entry = self._entry(
            proxy, textvariable=self.proxy_port_var, width=6, justify="center"
        )
        self.proxy_port_entry.pack(side="left", ipady=4)

        self.proxy_test_btn = self._button(proxy, "Проверить", self._test_proxy, padx=10, pady=3)
        self.proxy_test_btn.pack(side="left", padx=(8, 0))
        self._label(
            proxy, "например 8080, 1080 или 7890", muted=True, size=9
        ).pack(side="left", padx=(10, 0))

        # 3. Папка
        c3 = self._card(wrap)
        self._label(c3, "Куда сохранять").pack(anchor="w")
        folder = tk.Frame(c3, bg=C["card"])
        folder.pack(fill="x", pady=(6, 0))
        self.out_var = tk.StringVar(value=default_folder())
        self._entry(folder, textvariable=self.out_var).pack(
            side="left", fill="x", expand=True, ipady=5
        )
        self._button(folder, "Обзор…", self._choose_folder).pack(side="left", padx=(8, 0))

        # 4. Прогресс
        prog = tk.Frame(wrap, bg=C["bg"])
        prog.pack(fill="x", pady=(2, 12))
        top = tk.Frame(prog, bg=C["bg"])
        top.pack(fill="x")
        self.status_lbl = tk.Label(
            top, text="Готов к работе", bg=C["bg"], fg=C["muted"], font=(self.font, 10),
            anchor="w",
        )
        self.status_lbl.pack(side="left")
        self.pct_lbl = tk.Label(
            top, text="", bg=C["bg"], fg=C["fg"], font=(self.font, 10, "bold")
        )
        self.pct_lbl.pack(side="right")

        self.pbar = ttk.Progressbar(
            prog, style="Accent.Horizontal.TProgressbar", maximum=100, value=0
        )
        self.pbar.pack(fill="x", pady=(6, 4))

        self.detail_lbl = tk.Label(
            prog, text="", bg=C["bg"], fg=C["muted"], font=(self.font, 9), anchor="w"
        )
        self.detail_lbl.pack(fill="x")

        # 5. Кнопки
        actions = tk.Frame(wrap, bg=C["bg"])
        actions.pack(fill="x", pady=(0, 12))
        self.btn_start = self._button(actions, "↓  Скачать", self._start, kind="accent")
        self.btn_start.pack(side="left")
        self.btn_cancel = self._button(actions, "Отмена", self._cancel, state="disabled")
        self.btn_cancel.pack(side="left", padx=(8, 0))
        self._button(actions, "Открыть папку", self._open_folder).pack(side="right")

        # 6. Статус-бар (всегда прижат к низу)
        bar = tk.Frame(wrap, bg=C["bg"])
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        if self.ffmpeg:
            ff_text, ff_color = "ffmpeg: найден", C["ok"]
        else:
            ff_text, ff_color = "ffmpeg: не найден — MP3 и склейка недоступны", C["warn"]
        tk.Label(bar, text=ff_text, bg=C["bg"], fg=ff_color, font=(self.font, 9)).pack(side="left")
        tk.Label(
            bar, text=f"{APP_NAME} {APP_VERSION}", bg=C["bg"], fg=C["border"],
            font=(self.font, 9),
        ).pack(side="right")

        # 7. Лог
        logcard = tk.Frame(
            wrap, bg=C["card"], highlightthickness=1, highlightbackground=C["border"]
        )
        logcard.pack(fill="both", expand=True)
        logbar = tk.Frame(logcard, bg=C["card"], padx=12, pady=6)
        logbar.pack(fill="x")
        tk.Label(
            logbar, text="Журнал", bg=C["card"], fg=C["muted"], font=(self.font, 9, "bold")
        ).pack(side="left")
        self._button(logbar, "Очистить", self._clear_log, padx=8, pady=2).pack(side="right")

        body = tk.Frame(logcard, bg=C["card"])
        body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.log_text = tk.Text(
            body,
            height=7,
            bg=C["card"],
            fg=C["log"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            wrap="word",
            font=(self.mono, 9),
            padx=6,
            pady=2,
            state="disabled",
        )
        scroll = tk.Scrollbar(
            body, command=self.log_text.yview, bg=C["border"], troughcolor=C["card"],
            activebackground=C["muted"], highlightthickness=0, bd=0, width=8,
            relief="flat", elementborderwidth=0,
        )
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.log_text.tag_configure("info", foreground=C["log"])
        self.log_text.tag_configure("ok", foreground=C["ok"])
        self.log_text.tag_configure("warn", foreground=C["warn"])
        self.log_text.tag_configure("err", foreground=C["err"])

        self._sync_mode()
        self._sync_proxy()
        self._log("Вставьте ссылку и нажмите «Скачать».", "info")
        if yt_dlp is None:
            self._log(
                "Ошибка: модуль yt-dlp не установлен. Выполните: pip install yt-dlp", "err"
            )
            self.btn_start.configure(state="disabled")
        if not self.ffmpeg:
            self._log("Внимание: ffmpeg не найден — MP3-конвертация отключена.", "warn")
        if ytdlp_is_stale():
            self._log(stale_ytdlp_hint(), "warn")
        self.url_text.focus_set()

    # -- состояние ---------------------------------------------------------
    def _set_mode(self, value: str) -> None:
        self.mode.set(value)
        self._sync_mode()

    def _hover_seg(self, value: str, inside: bool) -> None:
        if self.mode.get() == value:
            return
        lbl = self.seg_buttons[value]
        lbl.configure(
            bg=C["hover"] if inside else C["card2"],
            fg=C["fg"] if inside else C["muted"],
        )

    def _sync_mode(self) -> None:
        audio = self.mode.get() == "audio"
        if audio:
            self.quality_box.configure(state="disabled")
            self.bitrate_box.configure(state="readonly")
        else:
            self.quality_box.configure(state="readonly")
            self.bitrate_box.configure(state="disabled")
        self.embed_check.configure(state="normal" if audio else "disabled")
        for value, lbl in self.seg_buttons.items():
            if value == self.mode.get():
                lbl.configure(bg=C["accent"], fg="#ffffff")
            else:
                lbl.configure(bg=C["card2"], fg=C["muted"])

    def _sync_proxy(self) -> None:
        on = bool(self.proxy_var.get())
        self.proxy_scheme_box.configure(state="readonly" if on else "disabled")
        for widget in (self.proxy_host_entry, self.proxy_port_entry):
            widget.configure(state="normal" if on else "disabled")
        self.proxy_test_btn.configure(state="normal" if on else "disabled")

    def _proxy_url(self) -> str | None:
        """Собираем строку прокси вида socks5://127.0.0.1:1080."""
        if not self.proxy_var.get():
            return None
        scheme = (self.proxy_scheme_var.get() or "http").strip().lower()
        host = self.proxy_host_var.get().strip() or "127.0.0.1"
        port = self.proxy_port_var.get().strip()
        if not port.isdigit() or not 1 <= int(port) <= 65535:
            return None
        return f"{scheme}://{host}:{int(port)}"

    def _test_proxy(self) -> None:
        host = self.proxy_host_var.get().strip() or "127.0.0.1"
        port = self.proxy_port_var.get().strip()
        if not port.isdigit() or not 1 <= int(port) <= 65535:
            self._log("Ошибка: порт прокси должен быть числом от 1 до 65535", "err")
            return
        self._log(f"Проверяю {host}:{port}…")

        def probe():
            try:
                with socket.create_connection((host, int(port)), timeout=2):
                    self._emit("log", (f"Прокси {host}:{port} отвечает", "ok"))
            except Exception as exc:
                self._emit("log", (f"Прокси {host}:{port} недоступен: {exc}", "err"))

        threading.Thread(target=probe, daemon=True).start()

    def _restore(self) -> None:
        cfg = self.cfg
        if cfg.get("outdir"):
            self.out_var.set(cfg["outdir"])
        self.mode.set(cfg.get("mode", "video"))
        self.quality_var.set(cfg.get("quality", VIDEO_QUALITIES[3][0]))
        self.bitrate_var.set(cfg.get("bitrate", "192 kbps"))
        self.playlist_var.set(bool(cfg.get("playlist", False)))
        self.embed_var.set(bool(cfg.get("embed", True)))
        self.proxy_var.set(bool(cfg.get("proxy", False)))
        self.proxy_scheme_var.set(cfg.get("proxy_scheme", "http"))
        self.proxy_host_var.set(cfg.get("proxy_host", "127.0.0.1"))
        self.proxy_port_var.set(cfg.get("proxy_port", "8080"))
        if cfg.get("geometry"):
            try:
                self.root.geometry(cfg["geometry"])
            except Exception:
                pass
        self._sync_mode()
        self._sync_proxy()

    def _save(self) -> None:
        self.cfg.update(
            {
                "outdir": self.out_var.get(),
                "mode": self.mode.get(),
                "quality": self.quality_var.get(),
                "bitrate": self.bitrate_var.get(),
                "playlist": self.playlist_var.get(),
                "embed": self.embed_var.get(),
                "proxy": self.proxy_var.get(),
                "proxy_scheme": self.proxy_scheme_var.get(),
                "proxy_host": self.proxy_host_var.get(),
                "proxy_port": self.proxy_port_var.get(),
                "geometry": self.root.winfo_geometry(),
            }
        )
        save_settings(self.cfg)

    # -- действия ----------------------------------------------------------
    def _paste(self) -> None:
        try:
            text = self.root.clipboard_get()
        except Exception:
            return
        self.url_text.delete("1.0", "end")
        self.url_text.insert("1.0", text.strip())
        self.url_text.focus_set()

    def _choose_folder(self) -> None:
        from tkinter import filedialog

        path = filedialog.askdirectory(initialdir=self.out_var.get() or str(Path.home()))
        if path:
            self.out_var.set(path)

    def _open_folder(self) -> None:
        path = self.out_var.get()
        try:
            if sys.platform == "win32":
                os.startfile(path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as exc:
            self._log(f"Ошибка: не удалось открыть папку: {exc}", "err")

    def _clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _start(self) -> None:
        if self.worker and self.worker.is_alive():
            return

        urls = extract_urls(self.url_text.get("1.0", "end"))
        if not urls:
            self.status_lbl.configure(text="Вставьте ссылку на видео", fg=C["warn"])
            return
        bad = [u for u in urls if not u.startswith(("http://", "https://"))]
        if bad:
            self._log(f"Внимание: пропускаю подозрительные ссылки: {', '.join(bad)}", "warn")
            urls = [u for u in urls if u not in bad]
            if not urls:
                return

        outdir = self.out_var.get().strip() or default_folder()
        if not Path(outdir).expanduser().exists():
            try:
                Path(outdir).expanduser().mkdir(parents=True, exist_ok=True)
            except Exception as exc:
                self._log(f"Ошибка: не удалось создать папку: {exc}", "err")
                return

        height = dict(VIDEO_QUALITIES).get(self.quality_var.get())
        audio = self.mode.get() == "audio"

        proxy = None
        if self.proxy_var.get():
            proxy = self._proxy_url()
            if proxy is None:
                self.status_lbl.configure(text="Проверьте порт прокси", fg=C["err"])
                self._log("Ошибка: порт прокси должен быть числом от 1 до 65535", "err")
                self.proxy_port_entry.focus_set()
                return

        jobs = [
            Job(
                url=u,
                audio=audio,
                height=height,
                bitrate=self.bitrate_var.get().split()[0],
                outdir=outdir,
                playlist=self.playlist_var.get(),
                embed=self.embed_var.get(),
                proxy=proxy,
            )
            for u in urls
        ]

        self._save()
        self._log("", "info")
        if proxy:
            self._log(f"Прокси: {proxy}")
        self.engine = DownloadEngine(self._emit, self.ffmpeg)
        self._set_busy(True)
        self.pbar["value"] = 0
        self.pct_lbl.configure(text="")
        self.detail_lbl.configure(text="")
        self.worker = threading.Thread(target=self._run_worker, args=(jobs,), daemon=True)
        self.worker.start()

    def _run_worker(self, jobs: list[Job]) -> None:
        try:
            assert self.engine is not None
            self.engine.run(jobs)
        except Exception as exc:
            self._emit("log", (f"Непредвиденная ошибка: {exc}", "err"))
            self._emit("done", {"done": 0, "failed": len(jobs), "total": len(jobs), "cancelled": False})

    def _cancel(self) -> None:
        if self.engine:
            self.engine.cancel()
            self._log("Отмена…", "warn")
            self.btn_cancel.configure(state="disabled")

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self.btn_start.configure(state=state)
        self.btn_cancel.configure(state="normal" if busy else "disabled")
        self.quality_box.configure(state="disabled" if busy else
                                   ("readonly" if self.mode.get() == "video" else "disabled"))
        self.bitrate_box.configure(state="disabled" if busy else
                                   ("readonly" if self.mode.get() == "audio" else "disabled"))
        if busy:
            for widget in (
                self.proxy_check,
                self.proxy_scheme_box,
                self.proxy_host_entry,
                self.proxy_port_entry,
                self.proxy_test_btn,
            ):
                widget.configure(state="disabled")
        else:
            self.proxy_check.configure(state="normal")
            self._sync_proxy()
        self.btn_start.configure(text="Скачивание…" if busy else "↓  Скачать")

    # -- очередь событий ---------------------------------------------------
    def _emit(self, kind: str, payload=None) -> None:
        self.queue.put((kind, payload))

    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "log":
                    tag = payload[1] if isinstance(payload, tuple) else "info"
                    text = payload[0] if isinstance(payload, tuple) else payload
                    self._log(text, tag)
                elif kind == "status":
                    self.status_lbl.configure(text=payload, fg=C["fg"])
                elif kind == "progress":
                    self._on_progress(payload)
                elif kind == "done":
                    self._on_done(payload)
        except queue.Empty:
            pass
        self.root.after(70, self._poll)

    def _on_progress(self, d: dict) -> None:
        pct = d.get("pct")
        if pct is not None:
            self.pbar["value"] = pct
            self.pct_lbl.configure(text=f"{pct:.0f}%")
            if not d.get("got"):
                return
            self.detail_lbl.configure(
                text=(
                    f"{human_size(d.get('got'))} из {human_size(d.get('size'))}"
                    f"  ·  {human_speed(d.get('speed'))}"
                    f"  ·  осталось {human_eta(d.get('eta'))}"
                )
            )

    def _on_done(self, d: dict) -> None:
        self._set_busy(False)
        if d.get("cancelled"):
            self.status_lbl.configure(text="Отменено", fg=C["warn"])
            return
        if d["failed"] == 0:
            self.pbar["value"] = 100
            self.pct_lbl.configure(text="100%")
            self.status_lbl.configure(
                text=f"Готово: {d['done']} из {d['total']}", fg=C["ok"]
            )
            self.detail_lbl.configure(text=f"Файлы сохранены в {self.out_var.get()}")
        else:
            self.status_lbl.configure(
                text=f"Завершено с ошибками: {d['done']} ок, {d['failed']} с ошибкой",
                fg=C["err"],
            )

    # -- журнал ------------------------------------------------------------
    def _log(self, message: str, tag: str = "info") -> None:
        if not message:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", "\n")
            self.log_text.configure(state="disabled")
            return
        msg = str(message)
        if tag == "info":
            if msg.startswith("Ошибка") or "ERROR" in msg:
                tag = "err"
            elif msg.startswith("Внимание") or "WARNING" in msg:
                tag = "warn"
            elif msg.startswith("Готово"):
                tag = "ok"
        self.log_text.configure(state="normal")
        self.log_text.insert("end", msg.rstrip() + "\n", tag)
        if int(self.log_text.index("end-1c").split(".")[0]) > 1500:
            self.log_text.delete("1.0", "400.0")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    # -- закрытие ----------------------------------------------------------
    def _on_close(self) -> None:
        if self.worker and self.worker.is_alive():
            from tkinter import messagebox

            if not messagebox.askyesno("Скачивание", "Скачивание идёт. Прервать и выйти?"):
                return
            if self.engine:
                self.engine.cancel()
        self._save()
        self.root.destroy()


# --------------------------------------------------------------------------- #
#  CLI-режим
# --------------------------------------------------------------------------- #


def run_cli(args) -> int:
    ffmpeg = find_ffmpeg()
    tty = sys.stdout.isatty()

    def emit(kind, payload=None):
        if kind == "progress":
            if not tty:
                return
            pct = payload.get("pct")
            if pct is not None:
                line = f"\r  {pct:5.1f}%"
                if payload.get("speed"):
                    line += f"  {human_speed(payload['speed']):>12}"
                if payload.get("eta") is not None:
                    line += f"  осталось {human_eta(payload['eta'])}"
                sys.stdout.write(line + "   ")
                sys.stdout.flush()
        elif kind == "status":
            prefix = "\r  " if tty else "  "
            suffix = "\033[K\n" if tty else "\n"
            sys.stdout.write(prefix + str(payload) + suffix)
            sys.stdout.flush()
        elif kind == "log":
            text = payload[0] if isinstance(payload, tuple) else payload
            if text and not text.startswith("[download]"):
                sys.stdout.write(f"  {text}\n")
                sys.stdout.flush()
        elif kind == "done":
            sys.stdout.write("\n")
            if payload["cancelled"]:
                print("Отменено.")
            else:
                print(f"Готово: {payload['done']} из {payload['total']}, ошибок: {payload['failed']}")

    if yt_dlp is None:
        print(f"Ошибка: yt-dlp не установлен ({YTDLP_ERROR}). Выполните: pip install yt-dlp")
        return 1

    job = Job(
        url=args.url,
        audio=args.audio,
        height=args.quality,
        bitrate=args.bitrate,
        outdir=args.out or default_folder(),
        playlist=args.playlist,
        embed=not args.no_embed,
        proxy=args.proxy,
    )
    print(f"yt-dlp {YTDLP_VERSION} | ffmpeg: {'да' if ffmpeg else 'нет'} | папка: {job.outdir}")
    if ytdlp_is_stale():
        print(stale_ytdlp_hint())
    if job.proxy:
        print(f"прокси: {job.proxy}")
    if job.audio and not ffmpeg:
        print("Внимание: без ffmpeg MP3 не получится, будет сохранён оригинальный аудиофайл.")
    engine = DownloadEngine(emit, ffmpeg)
    try:
        summary = engine.run([job])
    except KeyboardInterrupt:
        engine.cancel()
        print("\nПрервано пользователем.")
        return 130
    return 0 if summary["failed"] == 0 and not summary["cancelled"] else 1


# --------------------------------------------------------------------------- #
#  Точка входа
# --------------------------------------------------------------------------- #


def main() -> int:
    parser = argparse.ArgumentParser(
        description="YouTube Downloader — GUI-обёртка над yt-dlp",
        epilog='Пример: %(prog)s --cli "https://youtu.be/XXXX" --audio --bitrate 320',
    )
    parser.add_argument("url", nargs="?", help="ссылка (включает CLI-режим)")
    parser.add_argument("--cli", action="store_true", help="только командная строка")
    parser.add_argument("--audio", action="store_true", help="извлечь MP3")
    parser.add_argument("--quality", type=int, choices=[2160, 1440, 1080, 720, 480, 360],
                        help="максимальная высота видео")
    parser.add_argument("--bitrate", default="192", help="битрейт MP3 (по умолчанию 192)")
    parser.add_argument("--out", help="папка для сохранения")
    parser.add_argument("--playlist", action="store_true", help="скачать весь плейлист")
    parser.add_argument("--no-embed", action="store_true", help="не встраивать обложку и теги")
    parser.add_argument("--proxy", help="прокси, например socks5://127.0.0.1:1080 или http://127.0.0.1:8080")
    args = parser.parse_args()

    if args.url:
        return run_cli(args)

    try:
        import tkinter as tk
    except Exception:
        print(
            "Tkinter не найден — графический интерфейс недоступен.\n"
            "  Debian/Ubuntu:  sudo apt install python3-tk\n"
            "  Fedora:         sudo dnf install python3-tkinter\n"
            "  macOS/Windows:  Tkinter входит в установщик Python\n\n"
            "Пока можно пользоваться командной строкой:\n"
            f'  python3 {Path(__file__).name} --cli "ССЫЛКА" --audio',
            file=sys.stderr,
        )
        return 2

    # className нужен, чтобы рабочий стол сопоставил окно с .desktop-файлом
    root = tk.Tk(className="ytdlp-gui")
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
