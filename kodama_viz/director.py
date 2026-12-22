"""Section-aware scene selection and terminal transitions."""

import re
from functools import lru_cache

from .music import ease
from .settings import MODES


class Director:
    """Follow changes in a passage without switching on every drum hit."""

    def __init__(self, mode):
        self.mode = mode
        self.outgoing = None
        self.mix = 1.0
        self.bass = self.mid = self.air = 0.0
        self.held = self.confidence = 0.0
        self.candidate = None
        self.first = True

    def choose(self, m):
        # Base choices on both absolute energy and changes within the track.
        if m.drop > 0.42:
            return "rush"
        if m.breakdown > 0.65:
            return "rain" if self.air > 0.21 else "dusk"
        if m.build > 0.58:
            return "flux"
        if m.intensity > 0.69:
            return "rush" if m.rhythm > 0.45 or self.air > 0.32 else "singularity"
        if m.intensity < 0.22:
            if self.mid > 0.24 and self.mid > self.bass * 1.35:
                return "sakura"
            return "rain" if self.air > self.bass else "dusk"
        if self.bass > self.mid * 1.35 and self.bass > 0.3:
            return "singularity" if m.rhythm > 0.42 else "saturn"
        if m.rhythm > 0.58:
            return "halo" if m.intensity < 0.5 else "flux"
        if m.width > 0.58:
            return "stereo"
        if self.mid > self.bass * 1.24:
            return "nebula" if m.width > 0.28 else "sakura"
        if self.air > 0.29:
            return "eclipse"
        return "steady" if m.intensity < 0.35 else "saturn"

    def advance(self, m, energy, dt):
        dt = min(dt, 0.1)
        if self.outgoing is not None:
            self.mix = min(1.0, self.mix + dt / self.duration)
            if self.mix == 1:
                self.outgoing = None
        if max(energy) < 0.005:
            self.confidence = 0.0
            return
        self.held += dt
        if self.held > 2:
            self.first = False
        self.bass = ease(self.bass, energy[0], dt, 0.34, 0.68)
        self.mid = ease(self.mid, energy[1], dt, 0.34, 0.68)
        self.air = ease(self.air, energy[2], dt, 0.34, 0.68)
        target = MODES.index(self.choose(m))
        if self.candidate != target:
            self.candidate, self.confidence = target, 0.0
        self.confidence += dt
        # A returning bass line is strong evidence even when short-lived.
        drop = m.drop > 0.42 and self.held >= 2.2
        if self.outgoing is not None or target == self.mode:
            return
        if not drop:
            if self.held < (0.75 if self.first else 5.5):
                return
            if self.confidence < (0.42 if self.first else 1.05):
                return
            # With a reliable tempo, let a downbeat cue the next scene.
            if m.rhythm > 0.55 and m.age > 0.065 and self.confidence < 1.05 + m.period:
                return
        self.outgoing, self.mode = self.mode, target
        self.held = self.mix = self.confidence = 0.0
        self.first = False
        self.duration = 0.60 if drop else max(0.8, min(1.35, 2 * m.period or 1.05))


_CODES = re.compile(r"(\x1b\[[0-9;]+m)")


def _cells(line):
    fg = bg = ""
    for part in _CODES.split(line):
        if part.startswith("\033[38"):
            fg = part
        elif part.startswith("\033[48"):
            bg = part
        elif part == "\033[49m":
            bg = ""
        else:
            for glyph in part:
                yield glyph, fg, bg


@lru_cache(maxsize=16384)
def dim(code, step):
    if not code or step == 32:
        return code
    rgb = code[7:-1].split(";")
    return code[:7] + ";".join(str(int(v) * step // 32) for v in rgb) + "m"


def dissolve(before, after, mix):
    """Fade sparse glyphs together. Each shared cell changes owner once."""
    if mix <= 0:
        return before
    if mix >= 1:
        return after
    step = round(32 * mix * mix * (3 - 2 * mix))
    result = []
    for y, (a, b) in enumerate(zip(before, after)):
        line = []
        fg = bg = ""
        for x, ((old, of, ob), (new, nf, nb)) in enumerate(zip(_cells(a), _cells(b))):
            # A fixed spatial threshold spreads overlapping handoffs across
            # the middle of the fade; no frame-to-frame random sparkling.
            incoming = step >= 10 + ((x * 7 + y * 11) % 13)
            back = (
                dim(nb, step) if nb and (not ob or incoming) else dim(ob, 32 - step)
            )
            if back != bg:
                line.append(back or "\033[49m")
                bg = back
            if old == new == " ":
                line.append(" ")
                continue
            if old == " " or (new != " " and incoming):
                glyph, front = new, dim(nf, step)
            else:
                glyph, front = old, dim(of, 32 - step)
            if front != fg:
                line.append(front)
                fg = front
            line.append(glyph)
        if bg:
            line.append("\033[49m")
        result.append("".join(line))
    return result
