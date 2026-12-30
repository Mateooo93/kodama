"""Draw the exact Braille grid with larger dots on small Foot cells."""

import os
from functools import lru_cache
from pathlib import Path

from .director import _CODES, _cells
from .halo import DOTS


def enabled():
    """Limit automatic graphics to direct Foot sessions, including TERM=xterm."""
    override = os.environ.get("KODAMA_SIXEL")
    if override is not None:
        return override == "1"
    if any(os.environ.get(key) for key in ("TMUX", "STY", "SSH_TTY")):
        return False
    pid = os.getppid()
    try:
        for _ in range(6):
            stat = Path(f"/proc/{pid}/stat").read_text()
            name, fields = stat.rsplit(")", 1)
            if name.split("(", 1)[1] == "foot":
                return True
            if pid <= 1:
                break
            pid = int(fields.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return False


@lru_cache(maxsize=8192)
def _stamp(bits, width, height, offset):
    """Build the six-pixel-high strips occupied by one terminal character."""
    size = 2
    bands = {}
    for col, column in enumerate(DOTS):
        x = ((2 * col + 1) * width - 2 * size + 2) // 4
        for row, bit in enumerate(column):
            if bits & bit:
                y = offset + ((2 * row + 1) * height - 4 * size + 4) // 8
                for j in range(size):
                    band, shift = divmod(y + j, 6)
                    pixels = bands.setdefault(band, [0] * width)
                    for i in range(x, x + size):
                        pixels[i] |= 1 << shift
    return tuple(
        (band, "".join(chr(v + 63) for v in pixels)) for band, pixels in bands.items()
    )


@lru_cache(maxsize=8192)
def _rgb(code):
    return ";2;" + ";".join(
        str(round(int(v) * 100 / 255)) for v in code[7:-1].split(";")
    )


def encode(rows, width, height, fullscreen=False):
    """Transparent foreground only. Never rasterize text or UI into the image."""
    palette = {}
    # Declare the raster size before the first strip. Growing it while
    # decoding can cost more than computing the whole scene in Foot.
    raster_height = len(rows) * height
    if fullscreen:
        raster_height -= raster_height % 6
    out = [""]
    current = 0
    columns = len(_CODES.sub("", rows[0])) if rows else 0
    for y, line in enumerate(rows):
        base, offset = divmod(y * height, 6)
        strips = {}
        for x, (glyph, fg, _) in enumerate(_cells(line)):
            if glyph == " ":
                continue
            bits = ord(glyph) - 0x2800
            if not (0 < bits <= 255 and fg.startswith("\033[38;2;")):
                return ""
            if fg not in palette:
                if len(palette) >= 1024:
                    return ""
                palette[fg] = "#" + str(len(palette))
            for band, pixels in _stamp(bits, width, height, offset):
                strips.setdefault(base + band, []).append(
                    (x * width, palette[fg], pixels)
                )
        for band in sorted(strips):
            # Foot scrolls if even a transparent part of the last sixel
            # extends beyond the bottom of the terminal.
            if fullscreen and (band + 1) * 6 > len(rows) * height:
                break
            # Two neighboring text rows can share a sixel band.
            out.append("$" if band == current else "-" * (band - current))
            current = band
            end = 0
            previous = None
            for start, color, pixels in strips[band]:
                gap = start - end
                if gap:
                    out.append("?" * gap if gap < 4 else f"!{gap}?")
                if color != previous:
                    out.append(color)
                    previous = color
                out.append(pixels)
                end = start + width
    if len(out) == 1:
        return ""
    out[0] = f'\033P7;1q"1;1;{columns * width};{raster_height}'
    out.insert(1, "".join(index + _rgb(fg) for fg, index in palette.items()))
    return "".join(out) + "\033\\"
