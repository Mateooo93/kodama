"""Kinetic Braille scenes. Geometry follows the presented audio clocks."""

from functools import lru_cache
from math import cos, sin, tau

from .canvas import Canvas
from .music import Motion


def focus(m, delay=0.0):
    """The core drifts sideways, but a held treble note takes over its ascent."""
    travel = (m.flow - delay) * 1.48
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
    spin = m.phase + 1.15 * t
    breadth = 0.41 + 0.28 * m.intensity + 0.18 * m.width + 0.2 * m.impact
    stretch = 0.39 + 0.24 * cos(t * 0.94) + 0.14 * m.sustain
    twist = 3.2 + 1.55 * sin(0.75 * t) + 1.9 * m.tone * m.note
    n = min(192, max(36, round(size * 1.24)))

    # Carry the previous sweep along each filament. The tips lag the core
    # more than the roots, so a held note unfurls the arms below the ascent.
    centers = []
    for k in range(n):
        u = k / n
        x, y = focus(m, 1.8 * u * u)
        centers.append((w * x, h * y))
    # Curvature is continuous along each arm. The travelling peak on each
    # filament responds only to its own strip of the spectrum.
    for arm in range(4):
        offset = arm * tau / 4
        band = max(m.bands[arm * 18 : arm * 18 + 18])
        reach = 0.76 + 0.36 * band
        for k in range(n):
            u = k / n
            a = spin + offset - twist * u + 0.42 * sin(6 * u - 2.6 * t + offset)
            ca, sa = cos(a), sin(a)
            ripple = sin(10 * u - 3 * t + offset)
            radius = size * (0.032 + u * breadth * reach) * (0.90 + 0.10 * ripple)
            x = radius * ca
            y = radius * (stretch * sa + 0.24 * ripple)
            ax, ay = centers[k]
            px, py = ax + ct * x - st * y, ay + ct * y + st * x
            spread = size * u * (1 - u) * (0.28 + 0.23 * band)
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

    r = size * (0.035 + 0.035 * m.impact + 0.012 * m.tone)
    for k in range(n):
        a = k * tau / n
        radius = r * (1 + 0.17 * sin(a * 3 - spin))
        c.dot(cx + radius * cos(a), cy + radius * sin(a), 93 + 7 * cos(a + spin))
        # A tilted band around the core follows the melodic pitch.
        z = 2.2 * radius
        x = z * cos(a)
        y = z * sin(a) * 0.46
        c.dot(cx + x * ct - y * st, cy + x * st + y * ct, 68 + 21 * sin(a + spin))


@lru_cache(maxsize=8)
def strand(count):
    """Precompute the cubic basis for one smooth section of a breaker."""
    out = []
    for i in range(count):
        u = i / count
        v = 1 - u
        out.append((v**3, 3 * v * v * u, 3 * v * u * u, u**3))
    return out


def tide(c, m):
    """A rolling breaker, a rising sun and independent bands of moving water."""
    w, h = c.width, c.height
    t = m.flow
    swell = max(m.bands[:16])
    mid = max(m.bands[16:45])
    air = max(m.bands[45:])
    horizon = h * 0.55
    # Reflected light follows the sun as a high phrase rises.
    sun = w * (0.73 + 0.05 * m.bank)
    top = h * (0.41 - 0.21 * m.lift)
    r = min(h * 0.126, w * 0.092) * (1 + 0.12 * m.tone)
    for j in range(-int(r * c.scale), int(r * c.scale) + 1):
        v = j / c.scale / r
        if v > 0.15 and j % 4 == 1:
            continue
        half = int(r * max(0.0, 1 - v * v) ** 0.5)
        for i in range(-half, half + 1):
            c.dot(sun + i, top + j / c.scale, 83 - 15 * v)
    for i in range(min(65, w // 2)):
        x = (i * 0.618034 + 0.008 * t) % 1
        y = (i * 0.754877) % 1
        c.dot(w * x, y * h * 0.42, 18 + 25 * air + 10 * sin(i + t))

    peak = h * (0.34 + 0.076 * sin(t * 2.35) - 0.092 * swell - 0.085 * m.impact)
    crest = w * (0.34 + 0.084 * sin(1.42 * t) + 0.06 * m.bank)
    width = min(w * 0.35, h * 0.54) * (0.88 + 0.19 * mid)
    # A distant swell with a band of glitter below the sun.
    for i in range(w):
        x = i / w
        y = horizon - h * (0.028 * sin(21 * x + t) + 0.012 * sin(47 * x - t * 2))
        if i > crest - 0.055 * width or i < crest - 0.91 * width:
            c.dot(i, y, 26 + 11 * mid)
    for i in range(min(170, w)):
        f = (0.754877 * i + t * 0.19) % 1
        x = sun + sin(i * 114.94 + t * 0.85) * r * (0.82 + 1.42 * f)
        y = horizon + h * f * 0.21
        if x > crest + width * 0.22:
            c.dot(x, y, (1 - f) * (57 + 20 * air))
            c.dot(x + 1, y, (1 - f) * (36 + 18 * air))

    # Parallel cubic contours curl over and back under the breaking lip.
    steps = min(94, max(18, round(width * 1.12)))
    for j in range(7):
        d = j / 7
        root = h * (0.86 + 0.102 * d)
        lip = peak + h * (0.22 * d + 0.025 * sin(4 * d + t * 2))
        amp = root - lip
        end = crest + width * (
            0.36 - 0.51 * d + 0.07 * m.strike + 0.1 * m.tone * (m.note - 0.5)
        )
        bottom = lip + amp * (0.26 + 0.14 * m.sustain + 0.11 * sin(t * 1.8))
        controls = [
            (
                (-w * 0.1, root),
                (crest - width, root),
                (crest - width * 0.68, lip),
                (crest, lip),
            ),
            (
                (crest, lip),
                (end, lip),
                (end + 0.05 * width, bottom - 0.13 * amp),
                (end, bottom),
            ),
            (
                (end, bottom),
                (end - width * 0.14, bottom - 0.25 * amp),
                (crest - width * (0.46 + 0.33 * d), root),
                (crest + width * 0.57, root),
            ),
            (
                (crest + width * 0.57, root),
                (crest + width, root),
                (w * 0.95, h * 0.56),
                (w * 1.1, h * 0.72),
            ),
        ]
        for points in controls:
            (x0, y0), (x1, y1), (x2, y2), (x3, y3) = points
            for a, b, q, s in strand(steps):
                x = x0 * a + x1 * b + x2 * q + x3 * s
                y = y0 * a + y1 * b + y2 * q + y3 * s
                z = x / w
                y += h * 0.018 * sin(z * 24 + 3 * d - 2.5 * t)
                light = (
                    27 + 49 * (1 - d) ** 3 + 13 * cos(24 * z - 4 * t + 4 * d) + 12 * mid
                )
                c.dot(x, y, light)
    # Foam breaks into staggered, ballistic droplets; the effect is phase
    # locked to the flow so consecutive frames move the same particles.
    for i in range(min(210, w)):
        f = (i * 0.618034 + 0.91 * t) % 1
        speed = (i * 0.754877) % 1
        x = crest + width * (0.06 + f * (0.36 + 0.44 * speed))
        y = peak + h * (
            0.21 * f * f - f * (1 - f) * (0.26 + 0.52 * air + 0.34 * m.strike) * speed
        )
        c.dot(x, y, (1 - f * f) * (54 + 27 * speed + 15 * m.flash))

    # Each kick throws a separate fan of foam off the crest. The fall
    # follows the age of the hit even as the tempo or intensity changes.
    for age, strength in m.waves:
        f = age / 0.72
        for i in range(24):
            speed = 0.3 + 0.68 * (i * 0.754877 % 1)
            x = crest + width * (
                0.23 + f * (0.36 + 0.56 * speed) + 0.075 * sin(i * 3.1)
            )
            y = peak + h * (0.07 + 0.45 * f * f - f * (0.24 + 0.32 * strength) * speed)
            c.dot(x, y, (1 - f) * (46 + 44 * strength))

    for j in range(5):
        d = j / 5
        band = max(m.bands[14 * j : 14 * j + 16])
        for i in range(w):
            x = i / w
            y = (
                0.85
                + 0.17 * d
                + (0.058 + 0.047 * band) * sin(9 * x + 2 * d + 1.8 * t)
                + 0.024 * sin(23 * x - 4 * t + d)
            )
            c.dot(i, y * h, 19 + 19 * band + 13 * d + 9 * cos(14 * x + t))


def render(name, w, h, levels, palette, motion, aspect):
    if motion is None:
        motion = Motion()
        motion.bands = levels
        motion.level = motion.drive = max(levels)
    canvas = Canvas(w, h, aspect)
    {"vortex": vortex, "tide": tide}[name](canvas, motion)
    return canvas.lines(palette)
