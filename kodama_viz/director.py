"""Section-aware scene selection and terminal transitions."""

import re
from functools import lru_cache
from math import expm1
from typing import NamedTuple

from .settings import MODES


class _Passage(NamedTuple):
    bass: float
    mid: float
    air: float
    intensity: float
    rhythm: float
    tempo: float
    width: float
    percussion: float
    melody: float

    def follow(self, frame, dt, seconds):
        gain = -expm1(-dt / seconds)
        return _Passage(*(a + gain * (b - a) for a, b in zip(self, frame)))

    def distance(self, other):
        # Energy and spectral shape carry more weight than a single stereo pan.
        weights = (1, 1, 1, 1, 0.32, 0.25, 0.48, 0.64, 0.72)
        return sum(w * (a - b) ** 2 for w, a, b in zip(weights, self, other)) ** 0.5


class Director:
    """Compare the active phrase with both its surroundings and the last cut."""

    def __init__(self, mode):
        self.mode = mode
        self.outgoing = None
        self.mix = 1.0
        self.held = self.confidence = self.waiting = self.quiet = 0.0
        self.candidate = None
        self.recent = self.context = self.anchor = None

    def _drop(self, m):
        # A bass note after a sparse piano phrase can also trip the gap
        # detector. Reserve immediate cuts for a rhythmic or energetic return.
        return m.drop > 0.42 and (
            self.recent.rhythm > 0.35 or max(m.intensity, self.recent.intensity) > 0.42
        )

    def choose(self, m):
        p = self.recent
        # A melodic peak should keep climbing even as its backing fades.
        if self._drop(m):
            return "rush"
        # Let the current view carry a resolution. A real bass return
        # above can still cut immediately, even during a decaying tail.
        if m.resolution > 0.24 and m.tension < 0.20:
            return MODES[self.mode]
        if m.lift_time > 0.45 and m.tone > 0.25 and m.note > 0.30:
            return "vortex"
        if m.breakdown > 0.65:
            return "rain" if p.air > 0.21 else "dusk"
        if m.tension > 0.5 and p.melody > 0.19 and p.percussion < 0.24:
            return "phoenix"
        if m.build > 0.22:
            return "vortex"

        # Recognize the loudest section even in a relatively quiet mix.
        rise = p.intensity - self.context.intensity
        driving = p.rhythm > 0.45 or p.percussion > 0.24
        if driving and p.melody > 0.32 and p.bass < p.mid:
            return "vortex"
        # Sparse upper harmonics over a deep pulse suit the orbiting disk.
        # Keep the more kinetic scenes available when the full mix arrives.
        heavy_bass = p.bass > 0.30 and p.bass > 1.25 * p.mid
        if heavy_bass and p.air < p.bass * 0.55:
            return "singularity" if driving else "saturn"
        if rise < -0.1 and p.mid > p.bass and p.air < p.mid:
            return "phoenix"
        # A tightening drum roll can saturate the rhythm cue before the
        # low end lands. Keep following the build until the bass catches up.
        if (
            driving
            and rise > 0.08
            and p.air > self.context.air + 0.05
            and p.bass < p.mid * 1.1
            and p.intensity < 0.80
        ):
            return "vortex"
        if p.intensity > 0.69 or (driving and p.intensity > 0.45 and rise > 0.18):
            return "rush" if driving or p.air > 0.32 else "singularity"
        if p.intensity < 0.22:
            if p.mid > 0.24 and p.mid > p.bass * 1.35:
                return "phoenix"
            return "rain" if p.air > p.bass else "dusk"
        if heavy_bass:
            return "singularity" if driving else "saturn"
        if p.width > 0.58:
            return "stereo"
        if driving:
            return "halo" if p.intensity < 0.5 else "vortex"
        if p.mid > p.bass * 1.24:
            return "nebula" if p.width > 0.28 else "phoenix"
        if p.air > 0.29:
            return "prism" if p.melody > 0.24 and p.percussion < 0.16 else "eclipse"
        return "steady" if p.intensity < 0.35 else "saturn"

    def advance(self, m, energy, dt):
        dt = min(dt, 0.1)
        if self.outgoing is not None:
            self.mix = min(1.0, self.mix + dt / self.duration)
            if self.mix == 1:
                self.outgoing = None
        if max(energy) < 0.005:
            self.quiet += dt
            if self.quiet > 0.25:
                self.confidence = self.waiting = 0.0
            return

        # A causal approximation of section novelty. Compare roughly one beat
        # of timbre, dynamics and rhythm to the preceding several seconds.
        locked = m.beat_confidence > 0.55 and 0.24 <= m.period <= 1.15
        beat = m.period if locked else 0.5
        frame = _Passage(
            *energy,
            m.intensity,
            m.rhythm,
            0.25 / beat if locked else 0.0,
            m.width,
            m.strike,
            m.tone * m.note,
        )
        if self.recent is None or self.quiet > 1.2:
            self.recent = self.context = frame
            self.held = 0.0
            self.anchor = None
        self.quiet = 0.0
        self.held += dt
        self.recent = self.recent.follow(frame, dt, 0.20 + 0.25 * beat)
        self.context = self.context.follow(self.recent, dt, 6.0)
        target = MODES.index(self.choose(m))
        if self.candidate != target:
            self.candidate = target
            self.confidence = self.waiting = 0.0
        self.confidence += dt
        if self.outgoing is not None:
            return
        if target == self.mode:
            if self.anchor is None and self.held >= 0.85:
                self.anchor = self.recent
            return

        # A returning bass line can switch on its first hit. Other candidates
        # must survive longer than a brief accent or single note change.
        drop = self._drop(m) and self.held >= 2.2
        if not drop:
            first = self.anchor is None
            novelty = self.recent.distance(self.context)
            strong = novelty > 0.32 or m.build > 0.58 or m.breakdown > 0.65
            # A learned change can shorten the wait only once live audio
            # also departs from its recent context. Never cut on a forecast.
            if abs(m.arc) > 0.38 and novelty > 0.20:
                strong = True
            if first:
                dwell = 0.75
            elif strong:
                dwell = max(2.4, 4 * beat)
            else:
                dwell = max(5.0, 8 * beat)
            required = 0.42 if first or strong else 0.95
            if self.held < dwell or self.confidence < required:
                return
            # A class boundary alone (e.g. pan hovering near .58) should
            # never start alternating views, even in a long steady passage.
            if not first and self.recent.distance(self.anchor) < 0.16:
                self.waiting = 0.0
                return
            # Only actual attacks can cue a beat-aligned transition. Do not
            # stall on a missed beat, a rubato passage or a disappearing kick.
            self.waiting += dt
            on_beat = m.age < 0.055 and min(m.beat_phase, 1 - m.beat_phase) <= 0.16
            if locked and not on_beat and self.waiting < beat:
                return

        self.outgoing, self.mode = self.mode, target
        self.anchor = self.recent
        self.held = self.mix = self.confidence = self.waiting = 0.0
        # A long dissolve hides the arriving scene until well after the
        # first kick. Keep ordinary changes soft, but show a drop early.
        if drop:
            self.duration = min(0.22, max(0.14, 0.32 * beat))
            self.mix = 0.2
        else:
            self.duration = max(0.6, min(1.2, 2 * beat))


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
            back = dim(nb, step) if nb and (not ob or incoming) else dim(ob, 32 - step)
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
