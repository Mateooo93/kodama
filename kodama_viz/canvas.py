"""Shared truecolor Braille surface in square horizontal dot units."""

from .halo import DOTS, GLOW, INK, columns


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

    def lines(self, palette):
        ink, glow = (
            palette if isinstance(palette, tuple) else (INK[palette], GLOW[palette])
        )
        field = columns(ink,self.w)
        rows = []
        for start in range(0, len(self.bits), self.w):
            row = []
            fg, bg = -1, 0
            for i in range(start, start + self.w):
                shade = self.glow[i]
                if shade != bg:
                    row.append(glow[shade] if shade else "\033[49m")
                    bg = shade
                if self.bits[i]:
                    color = field[i-start][self.light[i]]
                    if color != fg:
                        fg = color
                        row.append(fg)
                    row.append(chr(0x2800 + self.bits[i]))
                else:
                    row.append(" ")
            if bg:
                row.append("\033[49m")
            rows.append("".join(row))
        return rows
