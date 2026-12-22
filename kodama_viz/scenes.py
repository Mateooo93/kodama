"""Sky and water scenes. All clocks advance on presented audio only."""

import itertools
from functools import lru_cache
from math import cos, exp, hypot, sin, sqrt, tau
from random import Random

from .canvas import Canvas
from .music import Motion


def stars(c, m, limit=1, exclude=None):
    for i in range(min(c.w * c.h // 16, 450)):
        x = c.width * ((0.75487766 * i + 0.05) % 1)
        y = c.height * limit * ((0.56984029 * i + 0.09) % 1)
        if exclude and hypot(x - exclude[0], y - exclude[1]) < exclude[2]:
            continue
        shade = 29 + 10 * cos(i + m.flow) + 26 * m.bands[45 + i % 27]
        c.dot(x, y, shade)
        if i % 29 == 5:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c.dot(x + dx, y + dy, shade + 9)


@lru_cache(maxsize=3)
def disk(count):
    layers = []
    for k in range(13):
        t = k / 12
        radius = 1.12 + 2.6 * t
        arc = []
        for j in range(count + 1):
            u = 2 * j / count - 1
            x = radius * u
            depth = sqrt(max(0, 1 - u * u))
            bend = sqrt(max(0, (1.08 + 0.68 * t) ** 2 - x * x))
            arc.append((x, depth, bend, u))
        layers.append(arc)
    return layers


def orbit(c, m):
    """Keep the lensed rim in frame while the disk rolls and approaches."""
    w, h = c.width, c.height
    turn = m.flow * 1.58
    lift = 0.045 * sin(1.7 * turn) + 0.052 * m.bounce
    cx = w * (0.5 + 0.105 * sin(turn) + 0.065 * m.bank)
    cy = h * (0.5 + lift)
    tilt = 0.52 * sin(turn + 0.6) + 0.19 * sin(m.phase) + 0.29 * m.bank - 0.12
    radius = min(h * 0.202, w * 0.146) * (
        0.81 + 0.22 * m.level + 0.30 * m.impact + 0.14 * m.drop + 0.08 * sin(m.phase)
    )
    r = min(radius, min(cy, h - cy) / 2.13, min(cx, w - cx) / 1.95)
    return cx, cy, r, tilt


def singularity(c, m):
    """A rotating accretion disk, with the far side bent around the shadow."""
    w, h = c.width, c.height
    cx, cy, r, tilt = orbit(c, m)
    ct, st = cos(tilt), sin(tilt)
    # Swirling dust spirals inward as the camera moves around the disk.
    for i in range(min(w, 260)):
        f = (0.754877 * i - 0.25 * m.flow) % 1
        a = i * 2.39996 + 0.48 * m.flow - 2 * f
        radius = r * 1.45 + f * hypot(w, h) * 0.61
        x, y = cos(a) * radius, sin(a) * radius * 0.76
        c.dot(cx + x, cy + y, (32 + 25 * m.bands[i % 72]) * sin(f * tau * 0.5) ** 0.5)
    for j in range(c.h):
        dy = (4 * j + 1.5) / c.scale - cy
        for i in range(c.w):
            dx = 2 * i + 0.5 - cx
            d = hypot(dx, dy) / r
            if d < 0.94:
                continue
            u, v = (dx * ct + dy * st) / r, (dy * ct - dx * st) / r
            light = 36 / (1 + 19 * (d - 1) ** 2)
            light += 25 / (1 + 12 * v * v + u * u * 0.16)
            if light >= 4:
                c.glow[j * c.w + i] = int(light)

    def point(x, y, b):
        c.dot(cx + ct * x - st * y, cy + st * x + ct * y, b)

    n = max(48, round(min(h * 1.74, w * 1.12)))
    for i in range(n):
        a = tau * i / n
        point(r * cos(a), r * sin(a), 80 + 12 * cos(a - m.flow))
    # Radial layers orbit at different speeds. Doppler-like brightening
    # follows the approaching limb; high bands highlight the outer stream.
    for k, arc in enumerate(disk(n)):
        t = k / 12
        spin = m.flow * 5.7 / (1 + 2 * t) ** 1.5
        voice = m.bands[5 * k]
        for offset, depth, bend, u in arc:
            x = r * offset
            angle = u * 2.2 - spin
            light = 59 - 30 * t + 20 * voice + 13 * sin(3 * angle + k * 0.38) - 10 * u
            y = (
                r
                * depth
                * (
                    0.14
                    + 0.32 * t
                    + 0.08 * sin(2 * angle)
                    + 0.14 * m.width
                    + 0.18 * voice
                    + 0.15 * sin(m.phase)
                )
            )
            point(x, y, light + 10)
            # Secondary images of the disk wrap over and under the hole.
            point(x, -y * 0.64 - r * bend, light + 12)
            if k % 2 == 0 and bend:
                point(x, y * 0.35 + r * bend * 0.94, light - 12)

    # A kick sends a pair of opposed jets outward, with a fading tail.
    for age, strength in m.waves:
        progress = age / 0.72
        for sign in (-1, 1):
            for j in range(24):
                t = progress - j * 0.009
                if t < 0:
                    break
                y = sign * r * (1.17 + 2.35 * t)
                x = r * (0.16 + 0.15 * t) * sin(11 * t + sign + m.phase)
                point(
                    x, y, (76 + 19 * strength) * (1 - progress) ** 0.65 * (1 - j / 26)
                )


def rush(c, m):
    """Fly between banks of spectral towers through successive beat gates."""
    w, h = c.width, c.height
    t = m.turn
    bend = 0.035 + 0.965 * m.intensity**1.35
    # The road curves in the distance. Use a single transform for every
    # object at a given depth so the rail, towers and gates stay connected.
    turn = bend * (0.195 * sin(t) + 0.055 * sin(2.35 * t) + 0.10 * m.bank)
    bank = bend * (0.48 * sin(t + 0.65) + 0.12 * sin(2.35 * t) + 0.21 * m.bank)
    climb = bend * (0.112 * cos(1.43 * t) + 0.055 * m.bounce + 0.11 * (m.pitch - 0.3))
    speed = m.road

    def camera(z):
        d = 1 - z
        x = w * (0.5 + turn * d * d + 0.14 * bend * sin(1.3 * t + 3 * z) * z * d)
        y = h * (0.46 + climb * d * d + 0.12 * bend * sin(1.9 * t + 4 * z) * z * d)
        angle = bank * (0.58 + 0.42 * d) + bend * 0.19 * sin(z * 4 + t * 1.35)
        return x, y, cos(angle), sin(angle)

    cx, cy, _, _ = camera(0)
    for j in range(c.h):
        dy = ((4 * j + 1.5) / c.scale - cy) / h
        for i in range(c.w):
            dx = (2 * i + 0.5 - cx) / w
            glow = (46 + 11 * m.level) / (1 + 120 * dx * dx + 350 * dy * dy)
            if glow >= 4:
                c.glow[j * c.w + i] = int(glow)

    # Receding pinpoints stretch into trails in response to treble.
    for i in range(min(225, w)):
        f = (i * 0.56984029 + speed) % 1
        z = f * f
        x, y, ct, st = camera(z)
        a = i * 2.399963
        u, v = w * 0.75 * cos(a), h * 0.84 * sin(a)
        dx, dy = u * ct - v * st, u * st + v * ct
        light = (34 + 42 * m.bands[45 + i % 27] + 14 * m.flash) * sin(f * tau * 0.5)
        for k in range(1 + int(z * (12 + 16 * m.intensity + 16 * m.thrust))):
            tail = z - k * 0.007
            c.dot(x + dx * tail, y + dy * tail, light / (1 + k * 0.11))

    # Ribbon rails and the center lane. Bass widens the track.
    span = w * (0.35 + 0.08 * m.impact)
    floor = h * 0.7
    n = max(48, round(hypot(w, h)))
    for i in range(n):
        z = i / n
        x, y, ct, st = camera(z)
        u, v = span * z, floor * z
        light = 57 + 18 * sin(12 * z - speed * tau) + 14 * m.level
        for lane in (-1, 1):
            c.dot(x + ct * u * lane - st * v, y + st * u * lane + ct * v, light + 10)
            c.dot(
                x + ct * u * lane * 0.87 - st * v,
                y + st * u * lane * 0.87 + ct * v,
                light - 12,
            )
        if (z**0.5 * 8 - speed * 8) % 1 < 0.52:
            c.dot(x - st * v, y + ct * v, light)

    # Traversing chevrons give the road a visible sense of speed.
    for i in range(11):
        f = (speed + i / 11) % 1
        z = f * f
        x, y, ct, st = camera(z)
        v = floor * z
        light = (24 + 20 * m.impact + 10 * m.level) * min(1, f * 7, (1 - f) * 6)
        for j in range(1, 12):
            u = span * z * j / 13
            lift = v - 0.10 * h * z * (1 - j / 13)
            for sign in (-1, 1):
                c.dot(
                    x + ct * sign * u - st * lift, y + st * sign * u + ct * lift, light
                )

    # Keep each tower's band fixed for its entire trip toward the camera.
    for i in range(20):
        f = (speed + i / 20) % 1
        z = 0.035 + 1.23 * f * f
        x, y, ct, st = camera(z)
        for side in (-1, 1):
            band = (i * 17 + side * 11) % 69
            voice = max(m.bands[band : band + 3])
            u = side * span * z * 1.16
            v = floor * z
            length = h * z * (0.58 + 1.13 * voice + 0.38 * m.impact)
            fade = min(1, f * 9, (1 - f) * 7)
            light = (34 + voice * 40 + 12 * m.level) * fade
            base_x = x + ct * u - st * v
            base_y = y + st * u + ct * v
            steps = max(1, int(length))
            for k in range(steps + 1):
                c.dot(
                    base_x + st * k, base_y - ct * k, light * (0.48 + 0.52 * k / steps)
                )
            c.dot(base_x + st * length, base_y - ct * length, light + 11 * fade)

    # One faceted arch per detected kick. Its feet meet the outer rails.
    for age, strength in m.waves:
        f = age / (0.65 - 0.15 * m.intensity)
        if f >= 1:
            continue
        z = 0.04 + 1.6 * f * f
        x, y, ct, st = camera(z)
        u = span * z
        v = floor * z
        light = (71 + 21 * strength) * min(1, f * 9, (1 - f) * 3)
        for side in (-1, 1):
            points = (
                (side * u, v),
                (side * u, -v * 0.55),
                (side * u * 0.55, -v),
                (0, -v),
            )
            for (a, b), (d, e) in itertools.pairwise(points):
                steps = max(1, int(hypot(d - a, e - b)))
                for j in range(steps + 1):
                    px, py = a + (d - a) * j / steps, b + (e - b) * j / steps
                    c.dot(x + ct * px - st * py, y + st * px + ct * py, light)


@lru_cache(maxsize=1)
def tree():
    # Hand-shaped trunk and boughs, then recursive branching with stable tips.
    rng = Random(127)
    wood, flowers = [], []

    def branch(x, y, a, length, depth, width):
        for j in range(3):
            a += rng.uniform(-0.26, 0.26)
            nx, ny = x + length * cos(a) / 3, y + length * sin(a) / 3
            wood.append((x, y, nx, ny, width))
            x, y = nx, ny
            width *= 0.9
        if depth:
            for sign in (-1, 1):
                branch(
                    x,
                    y,
                    a + sign * rng.uniform(0.31, 0.78),
                    length * rng.uniform(0.57, 0.81),
                    depth - 1,
                    width * 0.74,
                )
        else:
            for _ in range(13):
                flowers.append(
                    (x + rng.gauss(0, 0.047), y + rng.gauss(0, 0.023), rng.random())
                )

    trunk = [
        (-0.085, 0.94),
        (-0.014, 0.82),
        (-0.069, 0.68),
        (0.03, 0.57),
        (0.013, 0.47),
        (0.11, 0.35),
    ]
    for i, (p, q) in enumerate(itertools.pairwise(trunk)):
        wood.append((*p, *q, 0.051 - i * 0.008))
    for i, a, length in [
        (2, -2.6, 0.18),
        (3, -2.65, 0.206),
        (4, -1.99, 0.139),
        (3, -0.33, 0.217),
        (5, -0.6, 0.132),
        (4, -0.17, 0.102),
        (4, -2.95, 0.10),
    ]:
        branch(*trunk[i], a, length, 4, 0.018)
    return wood, flowers


def sakura(c, m):
    w, h = c.width, c.height
    size = min(w * 0.77, h * 0.907)
    t = m.flow
    wood, flowers = tree()

    def pos(x, y):
        sway = (1 - y) ** 2 * (
            0.044 * sin(t * 1.4 + 3 * y) + 0.035 * m.bank + 0.029 * m.bounce
        )
        return w * 0.5 + size * (x + sway), h * 0.96 - size * (0.94 - y)

    for x in range(w):
        c.dot(
            x,
            h * (0.965 - 0.045 * exp(-(((x / w - 0.45) * 7) ** 2)))
            + 0.65 * sin(x * 0.24),
            28,
        )
    for x, y, u, v, width in wood:
        start, top = pos(x, y)
        end, bottom = pos(u, v)
        steps = max(1, int(hypot(end - start, bottom - top) * 1.6))
        for i in range(steps + 1):
            f = i / steps
            for k in range(1 + int(width * size)):
                c.dot(
                    start + (end - start) * f + k - width * size * 0.5,
                    top + (bottom - top) * f,
                    36 + 14 * f + 4 * k,
                )
    for i, (x, y, seed) in enumerate(flowers):
        px, py = pos(x, y)
        tone = m.bands[i % 72]
        py += size * 0.012 * sin(t * 2 + 9 * x + seed)
        c.dot(px, py, 42 + seed * 28 + 19 * tone + 7 * cos(t + x * 8))
        ix, iy = int(px // 2), int(py * c.scale // 4)
        if 0 <= ix < c.w and 0 <= iy < c.h:
            c.glow[iy * c.w + ix] = max(
                c.glow[iy * c.w + ix], int(6 + 9 * seed + 7 * tone)
            )
    for i, (age, strength) in enumerate(reversed(m.waves)):
        for j in range(8):
            x, y, seed = flowers[((m.beats - i) * 137 + j * 219) % len(flowers)]
            px, py = pos(x, y)
            f = age / 0.72
            px += size * f * (0.15 * sin(j * 4) + 0.09)
            py += size * (0.32 * f * f - 0.044 * sin(f * tau * 0.5))
            c.dot(px, py, (46 + 43 * strength) * (1 - f * f))
    for i in range(50):
        x, y, _ = flowers[i * 19]
        f = (t * 0.21 + i * 0.618) % 1
        px, py = pos(x, y)
        px += size * f * (
            0.36 + 0.14 * sin(t + i) + 0.24 * m.bank
        ) + size * 0.046 * sin(f * 12 + i)
        py += (h - py) * f
        light = (53 + 31 * m.bands[25 + i % 42]) * sin(f * tau * 0.5) ** 0.4
        c.dot(px, py, light)
        c.dot(px + cos(t * 3 + i), py + 0.7, light)


@lru_cache(maxsize=3)
def galaxy(count):
    rng = Random(43)
    points = []
    for i in range(count):
        radius = rng.random() ** 0.89
        arm = i % 3 * tau / 3 + radius * 5.7
        dust = rng.gauss(0, 0.10 + 0.23 * radius)
        points.append(
            (
                radius,
                arm + dust,
                rng.gauss(0, 0.043) * (1 - radius * 0.76),
                rng.random(),
            )
        )
    return points


def nebula(c, m):
    """Tilted spiral galaxy with differential rotation and a stellar bulge."""
    w, h = c.width, c.height
    stars(c, m)
    t = m.flow
    cx, cy = w * 0.5, h * 0.5
    scale = min(w * 0.477, h * 0.792)
    tilt = 0.22 * sin(0.45 * t) - 0.19 + 0.13 * m.bank
    ct, st = cos(tilt), sin(tilt)
    opening = 0.42 + 0.10 * sin(0.64 * t) + 0.06 * m.sustain
    for j in range(c.h):
        dy = ((4 * j + 1.5) / c.scale - cy) / scale
        for i in range(c.w):
            dx = (2 * i + 0.5 - cx) / scale
            r2 = (ct * dx + st * dy) ** 2 + ((ct * dy - st * dx) / opening) ** 2
            shade = (65 + 12 * m.impact) / (1 + 46 * r2) + 12 / (1 + 5 * r2)
            if shade > 4:
                c.glow[j * c.w + i] = int(shade)
    for i, (r, a, z, seed) in enumerate(
        galaxy(min(6500, max(1750, int(c.w * c.h * 1.55))))
    ):
        band = int(71 * r)
        angle = a + t * 0.32 + 0.46 * sin(0.74 * t - 3 * r)
        radius = scale * r * (0.91 + 0.058 * m.impact + 0.092 * m.bands[band])
        x = radius * cos(angle)
        y = radius * sin(angle) * opening + scale * z
        light = (
            36
            + 24 * seed
            + 24 * (1 - r) ** 3
            + 16 * m.bands[band]
            + 8 * cos(3 * t + seed * 21)
        )
        c.dot(cx + ct * x - st * y, cy + st * x + ct * y, light)
        if i % 103 == 0:
            c.dot(cx + ct * x - st * y + 1, cy + st * x + ct * y, light + 18)


def rain(c, m):
    """A moonlit lake. Drops and their reflections share one trajectory."""
    w, h = c.width, c.height
    t = m.flow
    horizon = h * 0.52
    cx, cy = 0.69 * w, h * 0.206
    r = min(h * 0.094, w * 0.09)
    for j in range(c.h):
        y = (4 * j + 1.5) / c.scale
        for i in range(c.w):
            x = 2 * i + 0.5
            d2 = ((x - cx) ** 2 + (y - cy) ** 2) / r**2
            if d2 < 15:
                c.glow[j * c.w + i] = int(56 / (1 + 0.66 * d2))
    for j in range(-int(r * c.scale), int(r * c.scale) + 1):
        half = sqrt(max(0, r * r - (j / c.scale) ** 2))
        for i in range(-int(half), int(half) + 1):
            c.dot(cx + i, cy + j / c.scale, 86 + 6 * m.level)
    for x in range(w):
        u = x / w
        y = horizon - h * (
            0.047 + 0.027 * sin(u * 24) + 0.022 * cos(u * 49) + 0.021 * sin(x * 2.39)
        )
        c.dot(x, y, 31)
        c.dot(x, horizon, 28 + 9 * sin(17 * u))
    for i in range(c.w * 2):
        f = (i * 0.618034) % 1
        x = cx + (0.07 + 0.14 * f) * w * sin(i * 3.1 + t * 0.62) * sin(i * 0.67)
        y = horizon + h * 0.48 * f + sin(i + t * 2) * 0.7
        light = 32 + 24 * cos(t * 1.1 + i) + 14 * m.level
        for j in range(1 + i % 4):
            c.dot(x + j, y, light)

    def ripple(x, y, f, light, radius):
        radius *= sqrt(f)
        count = max(12, round(radius * 3.5))
        for j in range(count):
            angle = tau * j / count
            c.dot(
                x + radius * cos(angle),
                y + 0.21 * radius * sin(angle),
                light * (1 - f) ** 0.65,
            )

    for i in range(min(175, int(w * 0.71))):
        cycle = t * (0.72 + (i * 0.75488) % 1 * 0.6) + i * 0.56984
        f = cycle % 1
        x = w * ((i * 0.75487766 + 0.17 * int(cycle)) % 1)
        y = horizon + h * (0.035 + 0.39 * ((i * 0.618) % 1))
        light = 33 + 36 * m.bands[40 + i % 32] + 12 * m.flash
        if f < 0.67:
            distance = (1 - (f / 0.67) ** 1.35) * y
            for j in range(3 + i % 4):
                c.dot(
                    x + (distance + j) * (0.27 + 0.12 * m.bank),
                    y - distance - j,
                    light * (1 - j / 7),
                )
        else:
            ripple(x, y, (f - 0.67) / 0.33, light, h * (0.041 + 0.026 * (i % 3)))
    for i, (age, power) in enumerate(reversed(m.waves)):
        beat = m.beats - i
        x = w * (0.18 + 0.64 * ((beat * 0.618) % 1))
        y = h * (0.66 + 0.22 * ((beat * 0.414) % 1))
        for lag in (0, 0.12):
            if age >= lag:
                ripple(x, y, (age - lag) / 0.72, 54 + 38 * power, h * 0.31)


RENDERERS = {fn.__name__: fn for fn in (singularity, rush, sakura, nebula, rain)}


def render(name, w, h, levels, palette, motion, aspect):
    if motion is None:
        motion = Motion()
        motion.bands = levels
        motion.level = motion.drive = max(levels)
    canvas = Canvas(w, h, aspect)
    RENDERERS[name](canvas, motion)
    return canvas.lines(palette)
