"""Kinetic Braille scenes. Geometry follows the presented audio clocks."""

from math import cos, sin, tau

import numpy as np

from .canvas import Canvas
from .music import Motion


def focus(m, delay=0.0):
    """The core drifts sideways, but a held treble note takes over its ascent."""
    travel = (m.flow - delay) * 1.48
    swing = (0.13 + 0.13 * m.intensity) * np.sin(travel) + 0.075 * np.sin(2.34 * travel)
    sway = (0.09 + 0.12 * m.intensity) * np.cos(1.38 * travel) + 0.055 * np.sin(
        2.7 * travel
    )
    rise = m.lift / (1 + 0.70 * delay)
    x = 0.5 + swing + 0.085 * m.bank
    # Smoothly cede vertical movement to the voice, leaving percussion
    # free to spread the filaments without interrupting an ascent.
    y = 0.55 + (1 - rise) ** 4 * (sway - 0.17 * m.bounce) - 0.39 * rise
    return x, y


def vortex(c, m):
    """Orbiting filaments share a core, with a different voice on each arm."""
    w, h = c.width, c.height
    fx, fy = focus(m)
    cx, cy = fx * w, fy * h
    t = m.flow
    size = min(w * 0.62, h)
    tilt = (
        0.58 * sin(t * 1.1)
        + 0.4 * m.bank
        + 0.35 * cos(t * 0.62)
        + 0.45 * m.tone * (m.note - 0.5)
    )
    ct, st = cos(tilt), sin(tilt)
    spin = m.phase + 1.15 * t
    breadth = 0.41 + 0.28 * m.intensity + 0.18 * m.width + 0.2 * m.impact
    stretch = 0.39 + 0.24 * cos(t * 0.94) + 0.14 * m.sustain
    twist = 3.2 + 1.55 * sin(0.75 * t) + 1.9 * m.tone * m.note
    n = min(360, max(64, round(size * 2.15)))
    u = np.arange(n) / n
    # Evaluate all four curves in one pass. Each arm retains its own
    # frequency band and the delayed core position along its length.
    fx, fy = focus(m, 1.8 * u * u)
    ax, ay = w * fx, h * fy
    offset = np.arange(4)[:, None] * tau / 4
    band = np.asarray(m.bands).reshape(4, 18).max(axis=1, keepdims=True)
    reach = 0.76 + 0.36 * band
    a = spin + offset - twist * u + 0.42 * np.sin(6 * u - 2.6 * t + offset)
    ripple = np.sin(10 * u - 3 * t + offset)
    radius = size * (0.032 + u * breadth * reach) * (0.90 + 0.10 * ripple)
    sa = np.sin(a)
    x, y = radius * np.cos(a), radius * (stretch * sa + 0.24 * ripple)
    px, py = ax + ct * x - st * y, ay + ct * y + st * x
    spread = size * u * (1 - u) * (0.28 + 0.23 * band + 0.16 * m.attack * (1 - u))
    b = 2 * a + 5 * u + t
    dx, dy = spread * np.sin(b), spread * np.cos(b) * 0.64
    shine = (1 - u**3) * (56 + 25 * band + 14 * sa + 11 * np.sin(15 * u - 4 * t))
    for scale, exposure in ((0, 1), (1, 0.87), (-1, 0.68)):
        c.dots(px + dx * scale, py + dy * scale, shine * exposure)
    c.dots((px + dx * 1.8)[:, ::5], (py + dy * 1.8)[:, ::5], shine[:, ::5] * 0.52)

    # Beat fronts travel through the knot instead of flashing the whole screen.
    if m.waves:
        ages, powers = np.asarray(m.waves).T
        f = ages[:, None] / 0.72
        r = size * (0.06 + 0.54 * f)
        a = spin + tau * u
        x, y = r * np.cos(a), r * np.sin(a) * (0.65 + 0.16 * np.sin(a * 3 + spin))
        c.dots(
            cx + ct * x - st * y,
            cy + st * x + ct * y,
            (1 - f) * (56 + 39 * powers[:, None]),
        )

    # Orbiting spray flies out on sharp percussion.
    for i in range(min(220, w)):
        u = (0.61803399 * i + 0.67 * t) % 1
        a = 2.399963 * i + 1.52 * t - u * 2
        r = size * (0.08 + u * (0.65 + 0.12 * m.strike))
        x, y = r * cos(a), r * sin(a) * 0.75
        ox, oy = float(ax[int(u * n)]), float(ay[int(u * n)])
        c.dot(
            ox + ct * x - st * y,
            oy + ct * y + st * x,
            (30 + 35 * m.bands[i % 72] + 26 * m.strike) * sin(tau * 0.5 * u),
        )

    r = size * (0.035 + 0.022 * m.impact + 0.033 * m.attack + 0.012 * m.tone)
    a = np.arange(n) * tau / n
    radius = r * (1 + 0.17 * np.sin(a * 3 - spin))
    c.dots(cx + radius * np.cos(a), cy + radius * np.sin(a), 93 + 7 * np.cos(a + spin))
    x, y = 2.2 * radius * np.cos(a), 2.2 * radius * np.sin(a) * 0.46
    c.dots(cx + x * ct - y * st, cy + x * st + y * ct, 68 + 21 * np.sin(a + spin))


def phoenix(c, m):
    """A firebird in flight. Wing tips trail the shoulders on every stroke."""
    w, h = c.width, c.height
    t = m.flow
    size = min(w / 2.33, h * 0.99)
    cx = w * (0.5 + 0.045 * sin(t) + 0.065 * m.bank)
    cy = h * (0.53 - 0.18 * m.lift + 0.04 * sin(1.7 * t))
    roll = 0.10 * sin(1.3 * t) + 0.22 * m.bank
    ct, st = cos(roll), sin(roll)

    def point(x, y, light):
        c.dot(cx + size * (ct * x - st * y), cy + size * (st * x + ct * y), light)

    # Each kick travels out from the breast instead of moving every feather at once.
    # Keep a slow glide beneath the note. A real bass attack flexes the
    # wing before the confirmed kick travels through the outer feathers.
    stroke = 1.9 * t + m.phase
    # Each row samples one feather. Use the same parameterization on
    # both wings, with a small phase offset between their tips.
    u = np.arange(16)[:, None] / 15
    band = np.array([max(m.bands[i : i + 8]) for i in range(0, 64, 4)])[:, None]
    beat = sum(
        power * np.maximum(0, 1 - np.abs(age / 0.72 - 0.62 * (1 - u)) * 5)
        for age, power in m.waves
    )
    flap = np.sin(stroke - 1.6 * (1 - u))
    span = (0.91 - 0.71 * u) * (0.9 + 0.09 * m.width + 0.09 * m.impact + 0.065 * band)
    tip = (
        -0.32
        + 0.72 * u
        + (0.24 * flap + 0.16 * m.attack - 0.10 * beat - 0.06 * band) * (1 - 0.68 * u)
    )
    root = 0.025 + 0.20 * (1 - u)
    f = np.linspace(0, 1, min(156, max(24, round(size * 1.48))))
    curve = f * (1 - f)
    wing_x = root + (span - root) * f + 0.31 * curve
    light = 83 - 54 * f + 18 * band + 20 * beat + 11 * np.cos(9 * f - 4 * t + u * 5)
    for side in (-1, 1):
        ceiling = np.maximum(0.13, (cy - 2) / size + side * span * st)
        end = np.where(tip < 0, ceiling * np.tanh(tip / ceiling), tip)
        y = (
            (-0.15 + 0.24 * u) * (1 - f)
            + end * f
            + curve * (0.58 - 0.94 * u + 0.25 * flap)
            + 0.022 * f * np.sin(7 * f + 5 * u - 4 * t + side * 0.35)
        )
        for stride, delta in ((1, 0), (2, 1)):
            xx = side * (wing_x[:, ::stride] + delta * 0.067 * curve[::stride])
            yy = y[:, ::stride] + delta * 0.14 * curve[::stride]
            c.dots(
                cx + size * (ct * xx - st * yy),
                cy + size * (st * xx + ct * yy),
                light[:, ::stride] - 18 * delta,
            )

        # Arched leading edge, crest, hooked beak and tapered breast.
        for i in range(60):
            fraction = i / 59
            point(
                side * (0.018 + 0.25 * fraction),
                -0.16 * sin(2 * fraction) + 0.018 * fraction,
                94 - 13 * fraction,
            )
            point(
                side * (0.013 + 0.091 * fraction * fraction),
                -0.15 - 0.14 * fraction + 0.03 * fraction * sin(4 * t),
                91 - 55 * fraction,
            )
            y = -0.17 + 0.4 * fraction
            radius = 0.042 * sin(tau * 0.5 * fraction) * (0.95 + 0.22 * cos(4 * t))
            point(side * radius, y, 99 - 26 * fraction)
            point(side * radius * 0.5, y, 96 - 32 * fraction)
            point(0.055 * fraction, -0.145 + 0.032 * fraction * fraction, 96)

        # Long trailing plumes bend with pitch and stereo balance.
        for j in range(5):
            n = max(18, min(120, round(size)))
            for k in range(n):
                fraction = k / n
                x = (0.036 + j * 0.086) * fraction + 0.07 * fraction * sin(
                    6 * fraction - 2.7 * t + j * 0.8
                )
                y = 0.074 + fraction * (0.67 - 0.08 * j + 0.11 * m.note * m.tone)
                point(
                    side * x + 0.12 * fraction * sin(5 * fraction - 2 * t),
                    y,
                    94 - 68 * fraction + 14 * sin(10 * fraction - 4 * t + j),
                )

    # Embers rise from below. Accents scatter them outwards.
    for j in range(min(225, w)):
        f = (j * 0.618034 + 0.42 * t) % 1
        x = ((j * 0.754878) % 1 - 0.5) * (1.8 + 0.46 * m.strike)
        point(
            x + 0.06 * sin(j + 6 * f),
            0.75 - 1.55 * f,
            (24 + 42 * m.strike + 21 * m.bands[j % 72]) * sin(tau * 0.5 * f),
        )


def render(name, w, h, levels, palette, motion, aspect):
    if motion is None:
        motion = Motion()
        motion.bands = levels
        motion.level = motion.drive = max(levels)
    canvas = Canvas(w, h, aspect)
    {"vortex": vortex, "phoenix": phoenix}[name](canvas, motion)
    return canvas.lines(palette)
