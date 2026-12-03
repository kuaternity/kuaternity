#!/usr/bin/env python3
"""Generate the Kuaternity default desktop wallpaper package.

kde-workspace 4.11.22 ships the image wallpaper *plugin* but no wallpaper
*package*, so Plasma 4's Theme::wallpaperPath() lookup
(share/wallpapers/default/contents/images/1924x1200.png - see
DEFAULT_WALLPAPER_WIDTH/HEIGHT in kdelibs plasma/theme.cpp) always failed:
plasma-desktop then fell back to the image wallpaper's default colour,
KQColor(black), i.e. a completely black desktop.

This script writes a deterministic 1920x1200 wallpaper package into
packages/kde-workspace/default-wallpaper/ which the PKGBUILD installs into
/opt/kuaternity/share/wallpapers/default/.  Pure standard library PNG writer
(no Pillow), smooth gradient, ~50-300 KB.

Run inside kuaturity-dev:
    python3 packages/kde-workspace/gen_default_wallpaper.py
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

WIDTH = 2560     # desktoptheme/metadata.desktop [Wallpaper] defaultWidth
HEIGHT = 1600    # desktoptheme/metadata.desktop [Wallpaper] defaultHeight
NAME = "Elarun"  # desktoptheme/metadata.desktop [Wallpaper] defaultWallpaperTheme
OUT = Path(__file__).with_name("default-wallpaper") / NAME


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def pixel(x: int, y: int) -> tuple[int, int, int]:
    """Vertical steel-blue gradient with a soft radial glow upper-left."""
    t = y / (HEIGHT - 1)
    r = lerp(58, 13, t)     # #3a5e8a -> #0d1b2a
    g = lerp(94, 27, t)
    b = lerp(138, 42, t)

    cx, cy = 0.22 * WIDTH, 0.16 * HEIGHT
    radius = 0.95 * HEIGHT
    dx = x - cx
    dy = y - cy
    d2 = (dx * dx + dy * dy) / (radius * radius)
    if d2 < 1.0:
        f = (1.0 - d2) ** 2 * 0.45
        r += 46 * f
        g += 104 * f
        b += 158 * f

    # a faint diagonal sheen top-right -> bottom-left
    s = (x / WIDTH * 0.4 + (1 - y / HEIGHT) * 0.6)
    f2 = max(0.0, s - 0.55) * 0.12
    r += 24 * f2
    g += 32 * f2
    b += 40 * f2

    return (min(255, int(r + 0.5)), min(255, int(g + 0.5)), min(255, int(b + 0.5)))


def chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    png = OUT / f"{WIDTH}x{HEIGHT}.png"
    meta = OUT / "metadata.desktop"

    raw = bytearray()
    for y in range(HEIGHT):
        raw.append(0)  # filter type 0 (None)
        for x in range(WIDTH):
            r, g, b = pixel(x, y)
            raw += bytes((r, g, b))

    ihdr = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))
    png.write_bytes(data)

    meta.write_text(
        "[Desktop Entry]\n"
        f"Name={NAME}\n"
        f"Comment=The default Kuaternity desktop wallpaper ({NAME})\n"
        "Type=Service\n"
        "ServiceTypes=Plasma/Wallpaper\n"
        f"X-KDE-PluginInfo-Name={NAME}\n"
        "X-KDE-PluginInfo-Category=Wallpaper\n",
        encoding="utf-8")

    print(f"wrote {png} ({len(data)} bytes)")
    print(f"wrote {meta}")


if __name__ == "__main__":
    main()