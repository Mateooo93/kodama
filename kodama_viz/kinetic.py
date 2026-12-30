"""Kinetic Braille scenes. Geometry follows the presented audio clocks."""

from math import cos, sin, tanh, tau

from .canvas import Canvas
from .music import Motion


def focus(m, delay=0.0):
    """The core drifts sideways, but a held treble note takes over its ascent."""
    travel = (m.flow - delay) * 1.48 + m.sweep / 14
    swing = (0.13 + 0.13 * m.intensity) * sin(travel) + 0.075 * sin(2.34 * travel)
    sway = (0.09 + 0.12 * m.intensity) * cos(1.38 * travel) + 0.055 * sin(2.7 * travel)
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
    spin = m.phase + 1.15 * t + m.sweep / 9
    breadth = 0.41 + 0.28 * m.intensity + 0.18 * m.width + 0.2 * m.impact
    stretch = 0.43 + 0.27 * cos(t * 0.94 + m.sweep / 8) + 0.14 * m.sustain
    twist = 3.2 + 1.55 * sin(0.75 * t) + 1.9 * m.tone * m.note
    n = min(192, max(36, round(size * 1.24)))

    # Carry the previous sweep along each filament. The tips lag the core
    # more than the roots, so a held note unfurls the arms below the ascent.
    centers = []
    bends = []
    for k in range(n):
        u = k / n
        x, y = focus(m, 1.8 * u * u)
        centers.append((w * x, h * y))
        # A crest moves down each arm in one pulse. The tips trail the
        # core on actual kicks, even before a stable tempo is available.
        crest = sin(m.sweep - tau * u)
        bends.append(
            (0.18 * m.rhythm + 0.12 * m.intensity) * crest + 0.38 * m.recoil * (1 - u)
        )
    # Curvature is continuous along each arm. The travelling peak on each
    # filament responds only to its own strip of the spectrum.
    for arm in range(4):
        offset = arm * tau / 4
        band = max(m.bands[arm * 18 : arm * 18 + 18])
        reach = 0.76 + 0.36 * band
        for k in range(n):
            u = k / n
            a = (
                spin
                + offset
                - twist * u
                + bends[k]
                + 0.42 * sin(6 * u - 2.6 * t + offset)
            )
            ca, sa = cos(a), sin(a)
            ripple = sin(10 * u - 3 * t + offset)
            radius = size * (0.032 + u * breadth * reach) * (0.90 + 0.10 * ripple)
            x = radius * ca
            y = radius * (stretch * sa + 0.24 * ripple)
            ax, ay = centers[k]
            px, py = ax + ct * x - st * y, ay + ct * y + st * x
            spread = size * u * (1 - u) * (0.29 + 0.23 * band + 0.27 * m.strike)
            b = 2 * a + 5 * u + t
            dx, dy = spread * sin(b), spread * cos(b) * 0.64
            shine = (1 - u**3) * (56 + 25 * band + 14 * sa + 11 * sin(15 * u - 4 * t))
            c.dot(px, py, shine)
            c.dot(px + dx, py + dy, shine * 0.87)
            c.dot(px - dx, py - dy, shine * 0.68)
            if k % 4 == 0:
                c.dot(px + dx * 1.8, py + dy * 1.8, shine * 0.52)

    # Beat fronts travel through the knot instead of flashing the whole screen.
    for age, strength in m.waves:
        f = age / 0.72
        r = size * (0.06 + 0.54 * f)
        for k in range(n):
            a = spin + tau * k / n
            x, y = r * cos(a), r * sin(a) * (0.65 + 0.16 * sin(a * 3 + spin))
            c.dot(
                cx + ct * x - st * y,
                cy + ct * y + st * x,
                (1 - f) * (56 + 39 * strength),
            )

    # Orbiting spray flies out on sharp percussion.
    for i in range(min(160, w)):
        u = (0.61803399 * i + 0.67 * t) % 1
        a = 2.399963 * i + 1.52 * t - u * 2
        r = size * (0.08 + u * (0.65 + 0.12 * m.strike))
        x, y = r * cos(a), r * sin(a) * 0.75
        ox, oy = centers[int(u * n)]
        c.dot(
            ox + ct * x - st * y,
            oy + ct * y + st * x,
            (30 + 35 * m.bands[i % 72] + 26 * m.strike) * sin(tau * 0.5 * u),
        )

    r = size * (0.035 + 0.035 * m.impact + 0.012 * m.tone + 0.029 * m.recoil)
    for k in range(n):
        a = k * tau / n
        radius = r * (1 + 0.17 * sin(a * 3 - spin))
        c.dot(cx + radius * cos(a), cy + radius * sin(a), 93 + 7 * cos(a + spin))
        # A tilted band around the core follows the melodic pitch.
        z = 2.2 * radius
        x = z * cos(a)
        y = z * sin(a) * 0.46
        c.dot(cx + x * ct - y * st, cy + x * st + y * ct, 68 + 21 * sin(a + spin))


def phoenix(c, m):
    """A firebird in flight. Wing tips trail the shoulders on every stroke."""
    w, h = c.width, c.height
    t = m.flow
    size = min(w / 2.33, h * 0.99)
    # Bank into a long turn, then lift with the downstroke. A sustained
    # high note suppresses the bob so the ascent remains visible.
    turn = t + m.sweep / 12
    cx = w * (0.5 + 0.073 * sin(turn) + 0.06 * m.bank)
    bob = 0.048 * sin(1.7 * t) - 0.04 * m.rhythm * cos(m.sweep)
    cy = h * (0.53 - 0.23 * m.lift + (1 - m.lift) ** 3 * bob - 0.042 * m.recoil)
    roll = 0.19 * cos(turn) + 0.25 * m.bank
    ct, st = cos(roll), sin(roll)

    def point(x, y, light):
        c.dot(cx + size * (ct * x - st * y), cy + size * (st * x + ct * y), light)

    # Each kick travels out from the breast instead of moving every feather at once.
    stroke = 3.2 * t + m.phase
    for side in (-1, 1):
        for j in range(16):
            u = j / 15
            band = max(m.bands[j * 4 : j * 4 + 8])
            beat = sum(
                power * max(0, 1 - abs(age / 0.72 - 0.62 * (1 - u)) * 5)
                for age, power in m.waves
            )
            lag = 1.35 * (1 - u)
            # A wingbeat follows the tempo only after the beat locks.
            # Blend two positions so changing confidence can't skip a stroke.
            flap = (1 - m.rhythm) * sin(stroke - lag) + m.rhythm * cos(
                m.sweep + 1.1 - lag
            )
            span = (0.91 - 0.71 * u) * (
                0.88
                + 0.08 * m.width
                + 0.07 * m.impact
                + 0.065 * band
                + 0.078 * flap
                + 0.07 * m.recoil
            )
            tip = (
                -0.32
                + 0.72 * u
                + (0.42 * flap - 0.14 * beat - 0.06 * band) * (1 - 0.68 * u)
            )
            # Turn upward strokes outwards as the bird approaches the ceiling.
            ceiling = max(0.13, (cy - 2) / size + side * span * st)
            if tip < 0:
                tip = ceiling * tanh(tip / ceiling)
            root = 0.025 + 0.20 * (1 - u)
            # Keep dot identities fixed as the wing folds.
            n = max(12, min(94, round(size * (1.22 - 0.68 * u))))
            for k in range(n + 1):
                f = k / n
                curve = f * (1 - f)
                x = root + (span - root) * f + 0.31 * curve
                y = (
                    (-0.15 + 0.24 * u) * (1 - f)
                    + tip * f
                    + curve * (0.58 - 0.94 * u + 0.25 * flap)
                )
                y += 0.022 * f * sin(7 * f + 5 * u - 4 * t + side * 0.35)
                light = (
                    83
                    - 54 * f
                    + 18 * band
                    + 20 * beat
                    + 11 * cos(9 * f - 4 * t + u * 5)
                )
                point(side * x, y, light)
                if j % 2 == 0:
                    point(side * (x + 0.067 * curve), y + 0.14 * curve, light - 18)

        # Arched leading edge, crest, hooked beak and tapered breast.
        for i in range(60):
            f = i / 59
            point(
                side * (0.018 + 0.25 * f), -0.16 * sin(2 * f) + 0.018 * f, 94 - 13 * f
            )
            point(
                side * (0.013 + 0.091 * f * f),
                -0.15 - 0.14 * f + 0.03 * f * sin(4 * t),
                91 - 55 * f,
            )
            y = -0.17 + 0.4 * f
            radius = 0.042 * sin(tau * 0.5 * f) * (0.95 + 0.22 * cos(4 * t))
            point(side * radius, y, 99 - 26 * f)
            point(side * radius * 0.5, y, 96 - 32 * f)
            point(0.055 * f, -0.145 + 0.032 * f * f, 96)

        # Long trailing plumes bend with pitch and stereo balance.
        for j in range(5):
            n = max(18, min(120, round(size)))
            for k in range(n):
                f = k / n
                x = (0.036 + j * 0.086) * f + 0.07 * f * sin(6 * f - 2.7 * t + j * 0.8)
                y = 0.074 + f * (0.67 - 0.08 * j + 0.11 * m.note * m.tone)
                point(
                    side * x + 0.17 * f * sin(5 * f - 2 * t - m.sweep / 3),
                    y,
                    94 - 68 * f + 14 * sin(10 * f - 4 * t + j),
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
