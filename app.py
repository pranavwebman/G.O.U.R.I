#!/usr/bin/env python3
"""
G.O.U.R.I. - Global Operations & Unified Remote Intelligence
Single-file terminal client. Requires: pip install rich
Developer: Pranav Krishna

Set GOURI_FAST=1 in the environment to skip all animations.

Animation system v2.1 — responsive + centred:
  · Every animation queries term_w()/term_h() each frame.
  · Text lines are truncated (with ellipsis) and centred via Align.
  · Canvas animations size themselves to the terminal and pad to centre.
  · The ASCII logo uses a compact fallback below 50 columns.
  · Menu, panels, and status messages are centred with adaptive widths.
"""

from __future__ import annotations

import getpass
import json
import math
import os
import random
import re
import string
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

try:
    from rich.align import Align
    from rich.box import HEAVY, ROUNDED
    from rich.console import Console
    from rich.live import Live
    from rich.panel import Panel
    from rich.progress import (
        BarColumn,
        Progress,
        SpinnerColumn,
        TextColumn,
        TimeElapsedColumn,
    )
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.text import Text
except ImportError:
    print("G.O.U.R.I. needs the Rich terminal library.")
    print("Install it with: python3 -m pip install --user rich")
    raise SystemExit(1)

APP_NAME = "G.O.U.R.I."
VERSION = "2.1.0"
DEVELOPER = "Pranav Krishna"
CONSOLE = Console()
CONFIG_DIR = Path.home() / ".config" / "gouri"
STATE_DIR = Path.home() / ".local" / "state" / "gouri"
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = STATE_DIR / "history.jsonl"

FAST_MODE = os.environ.get("GOURI_FAST", "").lower() in ("1", "true", "yes")

ACTIONS = {
    "1": ("KILL", "killed", "THIS WEBSITE IS KILLED", "red"),
    "2": ("SECURE", "secured", "THIS WEBSITE IS LOCKED", "yellow"),
    "3": ("RESTART", "restarted", "THIS WEBSITE HAS BEEN RESTARTED", "cyan"),
    "4": ("RECOVER", "recovered", "THIS WEBSITE IS RECOVERED", "green"),
}

ASCII_LOGO = r"""
   ██████╗  ██████╗ ██╗   ██╗██████╗ ██╗
  ██╔════╝ ██╔═══██╗██║   ██║██╔══██╗██║
  ██║  ███╗██║   ██║██║   ██║██████╔╝██║
  ██║   ██║██║   ██║██║   ██║██╔══██╗██║
  ╚██████╔╝╚██████╔╝╚██████╔╝██║  ██║██║
   ╚═════╝  ╚═════╝  ╚═════╝ ╚═╝  ╚═╝╚═╝
"""

ASCII_LOGO_COMPACT = r"""
  ▄▄▄  ▄▄▄ ▄  ▄ ▄▄▄ ▄
 █  ▀ █   █  █ █▄▄ █
  ▀▀▀  ▀▀▀ ▀▀▀ █▄▄ █
"""

GLITCH_CHARS = string.ascii_letters + string.digits + "!@#$%^&*<>{}[]/\\|"
MATRIX_CHARS = "01アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホ"
_MARKUP_TAG_RE = re.compile(r"\[/?[a-zA-Z][^\]]*\]")


# ---------------------------------------------------------------------------
# TERMINAL / MATH / TEXT HELPERS
# ---------------------------------------------------------------------------

def term_w() -> int:
    return max(20, CONSOLE.width)


def term_h() -> int:
    return max(8, CONSOLE.height)


def _rnd_char() -> str:
    return random.choice(GLITCH_CHARS)


def _ease_out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def _ease_in_cubic(t: float) -> float:
    return t ** 3


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _truncate(text: str, width: int | None = None) -> str:
    """Fit text to one line; ellipsize if too long."""
    w = width if width is not None else term_w()
    if len(text) <= w:
        return text
    if w <= 1:
        return "…"[:w]
    return text[: w - 1] + "…"


def _strip_truncate(text: str, width: int | None = None) -> str:
    return _truncate(text.strip(), width)


def _centered_status(msg_markup: str, spinner_width: int = 2) -> Text:
    """Build a Text with manual left padding so spinner+text is centred."""
    visible_len = len(_MARKUP_TAG_RE.sub("", msg_markup))
    total = spinner_width + 1 + visible_len
    pad = max(0, (term_w() - total) // 2)
    return Text.from_markup(" " * pad + msg_markup)


def _center_pad(content_width: int) -> int:
    return max(0, (term_w() - content_width) // 2)


# ---------------------------------------------------------------------------
# LEGACY ANIMATION PRIMITIVES (now responsive + centred)
# ---------------------------------------------------------------------------

def type_text(message: str, style: str = "bright_cyan", delay: float = 0.05) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return
    for ch in msg:
        CONSOLE.print(Text(ch, style=style), end="", soft_wrap=True)
        time.sleep(delay)
    CONSOLE.print()


def decrypt_text(
    message: str,
    style: str = "bold bright_cyan",
    char_delay: float = 0.025,
    fps: int = 40,
) -> None:
    msg = _strip_truncate(message)
    if not msg:
        CONSOLE.print()
        return
    if FAST_MODE:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    frame_time = 1 / fps
    total_duration = len(msg) * char_delay
    start = time.time()
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            revealed = min(len(msg), int(elapsed / char_delay) + 1)
            rendered = "".join(
                msg[j] if j < revealed or msg[j] == " " else _rnd_char()
                for j in range(len(msg))
            )
            live.update(Align.center(Text(rendered, style=style)))
            if elapsed >= total_duration:
                break
            time.sleep(frame_time)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def glitch_text(
    message: str,
    style: str = "bold bright_cyan",
    iterations: int = 8,
    frame_delay: float = 0.07,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    total_frames = max(2, iterations * 2)
    with Live(console=CONSOLE, refresh_per_second=30, transient=True) as live:
        for frame in range(total_frames):
            progress = frame / (total_frames - 1)
            scramble_prob = max(0.0, 0.75 * (1 - progress))
            rendered = "".join(
                _rnd_char() if c != " " and random.random() < scramble_prob else c
                for c in msg
            )
            live.update(Align.center(Text(rendered, style=style)))
            time.sleep(frame_delay)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def wave_text(
    message: str,
    colors: tuple = (
        "bright_cyan", "cyan", "bright_blue", "blue",
        "bright_magenta", "magenta",
    ),
    char_delay: float = 0.045,
) -> None:
    msg = _strip_truncate(message)
    if not msg:
        return

    def _styled(s: str) -> Text:
        out = Text()
        for i, c in enumerate(s):
            out.append(c, style=f"bold {colors[i % len(colors)]}")
        return out

    if FAST_MODE:
        CONSOLE.print(Align.center(_styled(msg)))
        return

    total_duration = len(msg) * char_delay
    start = time.time()
    ft = 1 / 40
    with Live(console=CONSOLE, refresh_per_second=40, transient=True) as live:
        while True:
            elapsed = time.time() - start
            revealed = min(len(msg), int(elapsed / char_delay) + 1)
            out = Text()
            for i, c in enumerate(msg):
                if i < revealed:
                    out.append(c, style=f"bold {colors[i % len(colors)]}")
                else:
                    out.append(" ")
            live.update(Align.center(out))
            if elapsed >= total_duration:
                break
            time.sleep(ft)
    CONSOLE.print(Align.center(_styled(msg)))


def shake_text(
    message: str,
    style: str = "bold bright_red",
    shakes: int = 3,
    frame_delay: float = 0.06,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    base_pad = _center_pad(len(msg))
    offsets = (0, 1, 2, 1, 0)
    with Live(console=CONSOLE, refresh_per_second=30, transient=True) as live:
        for _ in range(shakes):
            for offset in offsets:
                live.update(Text(" " * (base_pad + offset) + msg, style=style))
                time.sleep(frame_delay)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def slide_in(
    message: str,
    style: str = "bold bright_cyan",
    duration: float = 0.9,
    fps: int = 30,
    center: bool = True,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    base_pad = _center_pad(len(msg))
    max_offset = max(10, term_w() - base_pad - len(msg))
    frame_time = 1 / fps
    start = time.time()
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            progress = min(1.0, elapsed / duration)
            offset = int(max_offset * (1 - _ease_out_cubic(progress)))
            live.update(Text(" " * (base_pad + offset) + msg, style=style))
            if progress >= 1.0:
                break
            time.sleep(frame_time)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def matrix_rain(
    duration: float = 1.8,
    width: int | None = None,
    height: int | None = None,
) -> None:
    if FAST_MODE:
        return

    w_max = term_w() - 2
    h_max = term_h() - 1
    width = min(width or w_max, w_max)
    height = min(height or h_max, h_max)
    if width < 10 or height < 3:
        return

    drops = [random.randint(-height, -1) for _ in range(width)]
    fps = 15
    frame_time = 1 / fps

    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        end = time.time() + duration
        while time.time() < end:
            lines = []
            for y in range(height):
                parts = []
                for x in range(width):
                    head = drops[x]
                    if head == y:
                        parts.append(
                            f"[bold bright_green]{random.choice(MATRIX_CHARS)}[/bold bright_green]"
                        )
                    elif 0 < head - y < 5:
                        parts.append(f"[green]{random.choice(MATRIX_CHARS)}[/green]")
                    else:
                        parts.append(" ")
                lines.append("".join(parts))
            for x in range(width):
                drops[x] += 1
                if drops[x] > height + 2:
                    drops[x] = random.randint(-3, 0)
            live.update(Align.center(Text.from_markup("\n".join(lines))))
            time.sleep(frame_time)


def run_progress(tasks: list, fps: int = 24) -> None:
    if FAST_MODE:
        for desc, _ in tasks:
            CONSOLE.print(Align.center(Text(f"✔ {desc}", style="bold green")))
        return

    with Progress(
        SpinnerColumn(style="bright_cyan"),
        TextColumn("[bold white]{task.description}"),
        BarColumn(complete_style="bright_cyan", finished_style="bright_green"),
        TextColumn("[bold bright_cyan]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=CONSOLE,
        transient=True,
        refresh_per_second=fps,
        expand=False,
    ) as progress:
        for desc, duration in tasks:
            task = progress.add_task(desc, total=100)
            steps = max(20, int(duration * fps))
            for _ in range(steps):
                time.sleep(duration / steps)
                progress.update(task, advance=100 / steps)


# ---------------------------------------------------------------------------
# ADVANCED ANIMATIONS (responsive + centred)
# ---------------------------------------------------------------------------

def binary_reveal(
    message: str,
    style: str = "bold bright_cyan",
    duration: float = 1.4,
    fps: int = 32,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    n = len(msg)
    reveal_at = [i / max(n, 1) * duration * 0.8 for i in range(n)]
    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            out = []
            for i, c in enumerate(msg):
                if c == " ":
                    out.append(" ")
                elif elapsed < reveal_at[i]:
                    out.append(random.choice("01"))
                elif elapsed < reveal_at[i] + 0.15:
                    out.append(c if random.random() < 0.55 else random.choice("01"))
                else:
                    out.append(c)
            live.update(Align.center(Text("".join(out), style=style)))
            time.sleep(ft)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def hologram_text(
    message: str,
    style: str = "bold bright_cyan",
    duration: float = 1.6,
    fps: int = 30,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            out = []
            for c in msg:
                if c == " ":
                    out.append(" ")
                    continue
                r = random.random()
                if r < 0.12:
                    out.append(" ")
                elif r < 0.22:
                    out.append(_rnd_char())
                else:
                    out.append(c)
            txt = "".join(out)
            if random.random() < 0.35 and len(txt) > 4:
                pos = random.randint(0, len(txt) - 1)
                ln = random.randint(1, min(4, len(txt) - pos))
                block = "".join(random.choice("░▒▓█") for _ in range(ln))
                txt = txt[:pos] + block + txt[pos + ln:]
            live.update(Align.center(Text(txt, style=style)))
            time.sleep(ft)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def converge_text(
    message: str,
    style: str = "bold bright_cyan",
    duration: float = 1.1,
    fps: int = 32,
) -> None:
    msg = _strip_truncate(message, max(1, term_w() - 8))
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    n = len(msg)
    W = term_w()
    H = min(7, max(3, term_h() - 2))
    origin_x = max(0, (W - n) // 2)
    mid_y = H // 2
    max_dx = max(4, min((W - n) // 2 - 1, 20))
    starts = [
        (random.randint(-max_dx, max_dx), random.randint(-2, 2)) for _ in range(n)
    ]
    delay = [random.uniform(0, 0.25) for _ in range(n)]

    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            canvas = [[" "] * W for _ in range(H)]
            for i, c in enumerate(msg):
                if c == " ":
                    continue
                local_t = max(0.0, min(1.0, (elapsed - delay[i]) / (duration * 0.75)))
                e = _ease_out_cubic(local_t)
                sx, sy = starts[i]
                x = origin_x + i + int(_lerp(sx, 0, e))
                y = mid_y + int(_lerp(sy, 0, e))
                if 0 <= y < H and 0 <= x < W:
                    canvas[y][x] = c if e > 0.85 else _rnd_char()
            live.update(Text("\n".join("".join(r) for r in canvas), style=style))
            time.sleep(ft)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def explode_text(
    message: str,
    style: str = "bold bright_red",
    duration: float = 0.9,
    fps: int = 30,
) -> None:
    msg = _strip_truncate(message, max(1, term_w() - 6))
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    W = term_w()
    H = min(9, max(3, term_h() - 2))
    origin_x = max(0, (W - len(msg)) // 2)
    mid_y = H // 2
    hold = 0.12
    parts = []
    for i, c in enumerate(msg):
        if c == " ":
            continue
        angle = random.uniform(0, math.pi * 2)
        speed = random.uniform(3, 9)
        parts.append({
            "char": c,
            "x": float(origin_x + i),
            "y": float(mid_y),
            "vx": math.cos(angle) * speed,
            "vy": math.sin(angle) * speed,
        })

    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            age = max(0.0, elapsed - hold)
            canvas = [[" "] * W for _ in range(H)]
            for p in parts:
                px = p["x"] + p["vx"] * age
                py = p["y"] + p["vy"] * age
                ix, iy = int(px), int(py)
                if 0 <= ix < W and 0 <= iy < H:
                    canvas[iy][ix] = p["char"] if random.random() < 0.6 else _rnd_char()
            live.update(Text("\n".join("".join(r) for r in canvas), style=style))
            time.sleep(ft)


def dissolve_text(
    message: str,
    style: str = "bold bright_cyan",
    duration: float = 0.9,
    fps: int = 30,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        return

    n = len(msg)
    order = list(range(n))
    random.shuffle(order)
    die_at = {pos: (rank / n) * duration * 0.8 for rank, pos in enumerate(order)}

    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            out = []
            for i, c in enumerate(msg):
                if c == " ":
                    out.append(" ")
                elif elapsed < die_at[i]:
                    out.append(c)
                elif elapsed < die_at[i] + 0.2:
                    out.append(_rnd_char() if random.random() < 0.5 else " ")
                else:
                    out.append(" ")
            live.update(Align.center(Text("".join(out), style=style)))
            time.sleep(ft)


def radar_sweep(
    duration: float = 1.4,
    radius: int = 5,
    fps: int = 20,
    color: str = "bold green",
) -> None:
    if FAST_MODE:
        return

    # Fit radius to terminal bounds
    fit_h = max(2, (term_h() - 2) // 2)
    fit_w = max(2, (term_w() - 2) // 4)
    radius = max(2, min(radius, fit_h, fit_w))
    width = radius * 4 + 1
    height = radius * 2 + 1
    cx, cy = width // 2, height // 2

    blips = []
    for _ in range(4):
        ba = random.uniform(0, 2 * math.pi)
        br = random.uniform(0.2, 0.9)
        blips.append(
            (cx + 2 * br * radius * math.cos(ba), cy + br * radius * math.sin(ba), ba)
        )

    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            angle = (elapsed / duration) * math.pi * 2
            canvas = [[" "] * width for _ in range(height)]
            for y in range(height):
                for x in range(width):
                    dx = (x - cx) / 2.0
                    dy = y - cy
                    d = math.sqrt(dx * dx + dy * dy)
                    if abs(d - radius) < 0.5:
                        canvas[y][x] = "○"
                    elif x == cx or y == cy:
                        canvas[y][x] = "·"
                    elif d < radius:
                        a = math.atan2(dy, dx) % (2 * math.pi)
                        da = (angle - a) % (2 * math.pi)
                        if da < 0.4:
                            canvas[y][x] = "▒" if da < 0.15 else "░"
                        for bx, by, ba in blips:
                            if abs(x - bx) < 0.6 and abs(y - by) < 0.6:
                                if (angle - ba) % (2 * math.pi) < 0.9:
                                    canvas[y][x] = "●"
            text = "\n".join("".join(r) for r in canvas)
            live.update(Align.center(Text(text, style=color)))
            time.sleep(ft)


def crt_power_off(duration: float = 0.8, fps: int = 30) -> None:
    if FAST_MODE:
        return
    w = max(10, term_w() - 4)
    h = 3
    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            p = elapsed / duration
            if p < 0.4:
                rows = max(1, int(h - (p / 0.4) * (h - 1)))
                text = "\n".join("─" * w for _ in range(rows))
                live.update(Align.center(Text(text, style="bold bright_white")))
            elif p < 0.7:
                hp = (p - 0.4) / 0.3
                width = max(1, int(w * (1 - hp)))
                live.update(
                    Align.center(Text("─" * width, style="bold bright_white"))
                )
            else:
                ch = "●" if random.random() < 0.6 else " "
                live.update(Align.center(Text(ch, style="bold bright_white")))
            time.sleep(ft)


def pulse_rings(
    duration: float = 1.4,
    max_radius: int = 4,
    fps: int = 25,
    color: str = "bold bright_cyan",
) -> None:
    if FAST_MODE:
        return

    fit_h = max(2, (term_h() - 2) // 2)
    fit_w = max(2, (term_w() - 2) // 4)
    max_radius = max(1, min(max_radius, fit_h, fit_w))
    w = max_radius * 4 + 1
    h = max_radius * 2 + 1
    cx, cy = w // 2, h // 2

    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            canvas = [[" "] * w for _ in range(h)]
            for k in range(3):
                phase = (elapsed * 1.6 - k * 0.3) % 1.0
                r = phase * max_radius
                if r < 0.4:
                    continue
                for y in range(h):
                    for x in range(w):
                        dx = (x - cx) / 2.0
                        dy = y - cy
                        d = math.sqrt(dx * dx + dy * dy)
                        if abs(d - r) < 0.55:
                            canvas[y][x] = "●" if phase < 0.6 else "○"
            text = "\n".join("".join(r) for r in canvas)
            live.update(Align.center(Text(text, style=color)))
            time.sleep(ft)


def charge_up(
    label: str = "CHARGING",
    duration: float = 1.5,
    fps: int = 30,
    color: str = "bold bright_cyan",
) -> None:
    if FAST_MODE:
        CONSOLE.print(Align.center(Text(f"▸ {label}", style=color)))
        return

    # Estimate: "  [BAR] 100%  LABEL"
    overhead = len(label) + 12
    bar_len = max(10, min(36, term_w() - overhead))

    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            p = elapsed / duration
            filled = int(p * bar_len)
            bar = "█" * filled + "░" * (bar_len - filled)
            if filled < bar_len - 1:
                spark = random.choice(["✦", "✧", "◆"])
                bar = bar[:filled] + spark + bar[filled + 1:]
            pct = int(p * 100)
            line = f"[{bar}] {pct:3d}%  {label}"
            live.update(Align.center(Text(line, style=color)))
            time.sleep(ft)


def glitch_bars_sweep(
    message: str,
    style: str = "bold bright_red",
    duration: float = 0.9,
    fps: int = 28,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    width = len(msg)
    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            p = elapsed / duration
            out = list(msg)
            for _ in range(3):
                bar_x = int(p * (width + 10) - 5 + random.randint(-2, 2))
                bar_w = random.randint(3, 6)
                for i in range(max(0, bar_x), min(width, bar_x + bar_w)):
                    if out[i] != " ":
                        out[i] = random.choice("█▓▒░▄▀")
            for i in range(width):
                if out[i] != " " and random.random() < 0.08:
                    out[i] = _rnd_char()
            live.update(Align.center(Text("".join(out), style=style)))
            time.sleep(ft)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def wave_text_3d(
    message: str,
    style: str = "bold bright_cyan",
    duration: float = 1.4,
    fps: int = 30,
) -> None:
    msg = _strip_truncate(message)
    if FAST_MODE or not msg:
        CONSOLE.print(Align.center(Text(msg, style=style)))
        return

    n = len(msg)
    rows = min(5, max(2, term_h() - 3))
    start = time.time()
    ft = 1 / fps
    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        while True:
            elapsed = time.time() - start
            if elapsed >= duration:
                break
            env = math.sin(min(1.0, elapsed / duration * math.pi))
            canvas = [[" "] * n for _ in range(rows)]
            for i, c in enumerate(msg):
                if c == " ":
                    continue
                offset = math.sin(elapsed * 6.5 + i * 0.4) * 1.8 * env
                y = max(0, min(rows - 1, int(rows // 2 + offset)))
                canvas[y][i] = c
            text = "\n".join("".join(r) for r in canvas)
            live.update(Align.center(Text(text, style=style)))
            time.sleep(ft)
    CONSOLE.print(Align.center(Text(msg, style=style)))


def reveal_logo_binary(
    logo: str,
    style: str = "bold bright_cyan",
    line_duration: float = 0.35,
    fps: int = 32,
) -> None:
    """Reveal the multi-line logo as a block so alignment is preserved."""
    lines = logo.strip("\n").split("\n")

    if FAST_MODE:
        for line in lines:
            CONSOLE.print(Align.center(Text(line, style=style)))
        return

    block_width = max(len(l) for l in lines)
    max_w = term_w() - 2
    if block_width > max_w:
        block_width = max_w
        lines = [l[:block_width] for l in lines]

    grid = [list(l.ljust(block_width)) for l in lines]
    n_lines = len(grid)
    center_pad = _center_pad(block_width)

    with Live(console=CONSOLE, refresh_per_second=fps, transient=True) as live:
        for line_idx in range(n_lines):
            line_start = time.time()
            reveal_targets = [x for x in range(block_width) if grid[line_idx][x] != " "]
            total_this_line = max(1, len(reveal_targets))

            while True:
                elapsed = time.time() - line_start
                if elapsed >= line_duration:
                    break
                progress = elapsed / line_duration
                revealed_count = int(progress * total_this_line)

                display = []
                for y in range(n_lines):
                    if y < line_idx:
                        display.append("".join(grid[y]))
                    elif y == line_idx:
                        shown = 0
                        row = []
                        for x in range(block_width):
                            if grid[y][x] == " ":
                                row.append(" ")
                            elif shown < revealed_count:
                                row.append(grid[y][x])
                                shown += 1
                            else:
                                row.append(random.choice("01"))
                        display.append("".join(row))
                    else:
                        row = []
                        for x in range(block_width):
                            row.append(
                                " " if grid[y][x] == " " else random.choice("01")
                            )
                        display.append("".join(row))

                padded = [" " * center_pad + line for line in display]
                live.update(Text("\n".join(padded), style=style))
                time.sleep(1 / fps)

    for line in lines:
        CONSOLE.print(Align.center(Text(line, style=style)))


# ---------------------------------------------------------------------------
# OPERATION PIPELINE
# ---------------------------------------------------------------------------

def animated_operation(base_url: str, action: tuple, pin: str) -> tuple[bool, str]:
    label, _, _, _ = action
    if FAST_MODE:
        return send_operation(base_url, action, pin)

    charge_up(f"ARMING {label} SEQUENCE", duration=1.0, color="bold bright_cyan")

    with CONSOLE.status(
        _centered_status("[bold bright_cyan]→ Establishing encrypted channel...[/bold bright_cyan]"),
        spinner="dots12",
    ) as status:
        time.sleep(0.5)
        status.update(
            _centered_status("[bold cyan]→ Authenticating credentials...[/bold cyan]")
        )
        time.sleep(0.45)
        status.update(
            _centered_status("[bold yellow]→ Transmitting operation payload...[/bold yellow]")
        )
        success, message = send_operation(base_url, action, pin)
        if success:
            status.update(
                _centered_status("[bold bright_green]✔ Operation confirmed by server[/bold bright_green]")
            )
        else:
            status.update(
                _centered_status("[bold bright_red]✘ Operation rejected[/bold bright_red]")
            )
        time.sleep(0.6)

    return success, message


# ---------------------------------------------------------------------------
# PERSISTENCE
# ---------------------------------------------------------------------------

def load_config() -> dict:
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def save_config(data: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass


def record_history(action: str, result: str, detail: str = "") -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": utc_now(),
        "action": action,
        "result": result,
        "detail": detail[:240],
    }
    with HISTORY_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")
    try:
        HISTORY_FILE.chmod(0o600)
    except OSError:
        pass


def show_history() -> None:
    with CONSOLE.status(
        _centered_status("[cyan]Decrypting operation log...[/cyan]"), spinner="dots"
    ):
        time.sleep(0.3)
        lines: list = []
        if HISTORY_FILE.exists():
            lines = HISTORY_FILE.read_text(encoding="utf-8").splitlines()[-15:]

    table = Table(
        title="LOCAL OPERATION HISTORY",
        box=ROUNDED,
        header_style="bold cyan",
        border_style="cyan",
    )
    table.add_column("Time", style="dim", no_wrap=True)
    table.add_column("Operation", style="bold")
    table.add_column("Result")
    table.add_column("Details", overflow="fold")

    if lines:
        for line in reversed(lines):
            try:
                item = json.loads(line)
                result_style = "green" if item.get("result") == "SUCCESS" else "red"
                table.add_row(
                    str(item.get("timestamp", ""))[:19].replace("T", " "),
                    str(item.get("action", "")),
                    f"[{result_style}]{item.get('result', '')}[/{result_style}]",
                    str(item.get("detail", "")),
                )
            except json.JSONDecodeError:
                continue
    else:
        table.add_row("-", "-", "[dim]No history yet[/dim]", "-")

    CONSOLE.print(Align.center(table))
    Prompt.ask("\nPress Enter to return", default="")


# ---------------------------------------------------------------------------
# NETWORK
# ---------------------------------------------------------------------------

def normalize_base_url(value: str) -> str:
    value = value.strip().rstrip("/")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(
            "Use a complete HTTPS address, for example https://your-site.alwaysdata.net"
        )
    if parsed.username or parsed.password:
        raise ValueError("Do not put credentials in the website URL.")
    return value


def get_base_url(config: dict) -> str:
    current = str(config.get("base_url", "")).strip()
    if current:
        CONSOLE.print(Align.center(Text.assemble(("Target: ", "dim"), (current, "bold"))))
        choice = Prompt.ask("Use this website?", choices=["Y", "N"], default="Y").upper()
        if choice == "Y":
            return normalize_base_url(current)

    while True:
        raw = Prompt.ask("Enter your AlwaysData website URL")
        try:
            base_url = normalize_base_url(raw)
            config["base_url"] = base_url
            save_config(config)
            converge_text(f"✔ Target locked → {base_url}", "bold green", duration=0.9)
            return base_url
        except ValueError as error:
            shake_text(f"✘ {error}", style="bold red", shakes=2, frame_delay=0.05)


def send_operation(base_url: str, action: tuple, pin: str) -> tuple[bool, str]:
    label, status, _, _ = action
    endpoint = f"{base_url}/api/set_status_{status}"
    payload = {
        "pin": pin,
        "request_id": str(uuid.uuid4()),
        "client": "gouri-cli",
        "version": VERSION,
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            raw = response.read(65536).decode("utf-8", errors="replace")
            data = json.loads(raw) if raw else {}
            if response.status == 200 and data.get("success") is True:
                return True, str(data.get("message", f"{label} completed."))
            return False, str(data.get("error", "The server did not confirm the operation."))
    except HTTPError as error:
        try:
            body = error.read(65536).decode("utf-8", errors="replace")
            data = json.loads(body) if body else {}
            message = data.get("error", f"HTTP {error.code}")
        except (json.JSONDecodeError, OSError):
            message = f"HTTP {error.code}"
        return False, str(message)
    except (URLError, TimeoutError, OSError) as error:
        return False, f"Connection failed: {error}"
    except json.JSONDecodeError:
        return False, "The server returned an invalid response."


# ---------------------------------------------------------------------------
# BOOT SEQUENCE (responsive + centred)
# ---------------------------------------------------------------------------

def boot_sequence() -> None:
    CONSOLE.clear()

    # 1. Radar sweep
    radar_sweep(duration=1.3, radius=5)
    CONSOLE.clear()
    time.sleep(0.1)

    # 2. Matrix rain
    matrix_rain(duration=1.5)
    CONSOLE.clear()
    time.sleep(0.15)

    # 3. Logo — block binary reveal, compact fallback on narrow terminals
    logo = ASCII_LOGO if term_w() >= 50 else ASCII_LOGO_COMPACT
    reveal_logo_binary(logo, "bold bright_cyan", line_duration=0.32)
    CONSOLE.print()
    time.sleep(0.2)

    # 4. Subtitle — hologram
    hologram_text(
        "GLOBAL OPERATIONS & UNIFIED REMOTE INTELLIGENCE",
        "bold white",
        duration=1.3,
    )
    time.sleep(0.15)

    # 5. Version — 3D wave
    wave_text_3d(
        f"◆  TERMINAL CONTROL CLIENT  ◆  v{VERSION}",
        style="bold bright_cyan",
        duration=1.2,
    )
    CONSOLE.print()
    time.sleep(0.2)

    # 6. Developer credit — converge
    converge_text(f"Developed by {DEVELOPER}", "bold magenta", duration=0.9)
    CONSOLE.print(
        Align.center(Text("─" * min(42, term_w() - 4), style="dim cyan"))
    )
    CONSOLE.print()
    time.sleep(0.25)

    # 7. Boot progress bars
    run_progress([
        ("Loading cryptography core",   0.65),
        ("Establishing secure tunnels", 0.6),
        ("Synchronizing global nodes",  0.65),
        ("Deploying neural interface",  0.65),
        ("G.O.U.R.I. systems online",   0.6),
    ])
    CONSOLE.print()
    time.sleep(0.2)

    # 8. Neural core charge-up
    charge_up("ACTIVATING NEURAL CORE", duration=1.3, color="bold bright_cyan")
    CONSOLE.print()

    # 9. System initialized — glitch bars
    glitch_bars_sweep(
        "[ SYSTEM INITIALIZED ]",
        "bold bright_green",
        duration=0.9,
    )

    # 10. Pulse rings finale
    pulse_rings(duration=0.9, color="bold bright_green")
    CONSOLE.print()


# ---------------------------------------------------------------------------
# MENU / SHUTDOWN
# ---------------------------------------------------------------------------

def main_menu() -> str:
    CONSOLE.print()
    CONSOLE.print(Align.center(Text("◤  OPERATIONS MENU  ◥", style="bold bright_cyan")))
    CONSOLE.print(
        Align.center(Text("─" * min(62, term_w() - 4), style="dim cyan"))
    )

    table = Table(
        box=ROUNDED, header_style="bold bright_cyan", border_style="cyan"
    )
    table.add_column("KEY", style="bold white", width=6)
    table.add_column("OPERATION", style="bold")
    table.add_column("PURPOSE")
    table.add_row("1", "[red]KILL[/red]",        "Show the killed / maintenance screen")
    table.add_row("2", "[yellow]SECURE[/yellow]", "Show the locked screen")
    table.add_row("3", "[cyan]RESTART[/cyan]",    "Set the website status to restarted")
    table.add_row("4", "[green]RECOVER[/green]",  "Set the website status to recovered")
    table.add_row("5", "HISTORY",  "View recent local operations")
    table.add_row("6", "SETTINGS", "Change the target website")
    table.add_row("0", "EXIT",     "Close G.O.U.R.I.")
    CONSOLE.print(Align.center(table))
    return Prompt.ask("Select an option", choices=["0", "1", "2", "3", "4", "5", "6"])


def shutdown_sequence() -> None:
    hologram_text("G.O.U.R.I. shutting down...", "bold yellow", duration=1.0)
    time.sleep(0.2)
    for i in range(3, 0, -1):
        CONSOLE.print(
            Text(f"  powering down in {i}...", style="dim cyan"),
            end="\r",
        )
        time.sleep(0.35)
    crt_power_off(duration=0.8)
    CONSOLE.print(
        Align.center(
            Text("✔ Session terminated. Goodbye, operator.", style="bold bright_cyan")
        )
    )


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def _panel(text_renderable, *, border_style: str, title: str | None = None) -> Panel:
    width = min(58, term_w() - 6)
    return Panel(
        text_renderable,
        title=title,
        border_style=border_style,
        box=HEAVY,
        width=width,
    )


def run() -> None:
    boot_sequence()
    config = load_config()

    while True:
        choice = main_menu()

        if choice == "0":
            shutdown_sequence()
            break

        if choice == "5":
            show_history()
            continue

        if choice == "6":
            config["base_url"] = ""
            save_config(config)
            glitch_text(
                "✔ Target cleared. You will be prompted again.",
                "bold yellow",
                iterations=4,
                frame_delay=0.06,
            )
            continue

        if choice not in ACTIONS:
            continue

        action = ACTIONS[choice]
        label, _, display_message, color = action

        body = Text()
        body.append(label, style=f"bold {color}")
        body.append("\n")
        body.append(display_message, style="bold white")
        CONSOLE.print(
            Align.center(_panel(body, title="CONFIRM OPERATION", border_style=color))
        )

        if Prompt.ask("Proceed?", choices=["Y", "N"], default="N").upper() != "Y":
            continue

        base_url = get_base_url(config)
        pin = getpass.getpass("Enter your private G.O.U.R.I. PIN: ").strip()
        if not pin:
            shake_text("✘ PIN cannot be empty.", style="bold red", shakes=2)
            record_history(label, "FAILED", "Empty PIN entered")
            continue

        success, message = animated_operation(base_url, action, pin)
        pin = ""

        if success:
            pulse_rings(duration=0.7, color="bold bright_green")
            converge_text("✔ OPERATION SUCCESSFUL", "bold bright_green", duration=0.8)
            CONSOLE.print(
                Align.center(
                    _panel(Text(message, style="bold green"), border_style="green")
                )
            )
            record_history(label, "SUCCESS", message)
        else:
            explode_text("✘ OPERATION REJECTED", "bold bright_red", duration=0.8)
            glitch_bars_sweep("✘ OPERATION REJECTED", "bold bright_red", duration=0.5)
            CONSOLE.print(
                Align.center(
                    _panel(Text(message, style="bold red"), border_style="red")
                )
            )
            record_history(label, "FAILED", message)

        Prompt.ask("Press Enter to continue", default="")


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        CONSOLE.print(Align.center(Text("Interrupted. G.O.U.R.I. closed.", style="yellow")))
        raise SystemExit(130)
