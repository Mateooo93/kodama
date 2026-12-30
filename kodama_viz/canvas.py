"""Shared truecolor Braille surface in square horizontal dot units."""

import numpy as np

from . import renderer
from .halo import DOTS, INK, columns, lit_shade

_MASK = np.array(DOTS, dtype=np.uint8)


class Canvas:
    def __init__(self, w, h, aspect):
        self.w, self.h = w, h
        self.width, self.height = 2 * w, 2 * h * aspect
        self.scale = 2 / aspect
        self.bits = bytearray(w * h)
        self.light = bytearray(w * h)
        self.glow = bytearray(w * h)

    def dot(self, x, y, light):
        x, y = round(x), round(y * self.scale)
        if 0 <= x < self.width and 0 <= y < self.h * 4:
            i = (y // 4) * self.w + x // 2
            self.bits[i] |= DOTS[x % 2][y % 4]
            if light > self.light[i]:
                self.light[i] = min(100, int(light))

    def dots(self, x, y, light):
        """Batch the same clipping, dot union and brightest-cell rule as dot()."""
        x, y, light = np.broadcast_arrays(x, y, light)
        x = np.rint(x).astype(np.intp)
        y = np.rint(y * self.scale).astype(np.intp)
        inside = (x >= 0) & (x < self.width) & (y >= 0) & (y < self.h * 4)
        x, y = x[inside], y[inside]
        cell = (y // 4) * self.w + x // 2
        np.bitwise_or.at(np.frombuffer(self.bits, np.uint8), cell, _MASK[x % 2, y % 4])
        np.maximum.at(
            np.frombuffer(self.light, np.uint8),
            cell,
            np.clip(light[inside], 0, 100).astype(np.uint8),
        )

    def grid(self):
        return 2 * np.arange(self.w) + 0.5, (
            4 * np.arange(self.h)[:, None] + 1.5
        ) / self.scale

    def lighting(self, values):
        self.glow[:] = np.where(values >= 4, values, 0).astype(np.uint8).tobytes()

    def lines(self, palette):
        ink = palette[0] if isinstance(palette, tuple) else INK[palette]
        rows = renderer.dots(self, ink)
        if rows is not None:
            return rows
        field = columns(ink, self.w)
        rows = []
        for start in range(0, len(self.bits), self.w):
            row = []
            fg = None
            for i in range(start, start + self.w):
                if self.bits[i]:
                    shade = lit_shade(self.light[i], self.glow[i])
                    color = field[i - start][shade]
                    if color != fg:
                        fg = color
                        row.append(fg)
                    row.append(chr(0x2800 + self.bits[i]))
                else:
                    row.append(" ")
            rows.append("".join(row))
        return rows
