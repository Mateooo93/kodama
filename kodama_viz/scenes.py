"""Sky and water scenes. All clocks advance on presented audio only."""

import itertools
import math
from functools import lru_cache
from math import cos, hypot, sin, sqrt, tau
from random import Random

import numpy as np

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
    k = np.arange(13)[:, None]
    t = k / 12
    u = np.linspace(-1.0, 1.0, count + 1)
    x = (1.12 + 2.6 * t) * u
    depth = np.sqrt(np.maximum(0, 1 - u * u))
    bend = np.sqrt(np.maximum(0, (1.08 + 0.68 * t) ** 2 - x * x))
    return k, t, u, x, depth, bend


def orbit(c, m):
    """Keep the lensed rim in frame while the disk rolls and approaches."""
    w, h = c.width, c.height
    turn = m.flow * 1.58
    lift = 0.045 * sin(1.7 * turn) + 0.052 * m.bounce - 0.105 * m.lift
    cx = w * (0.5 + 0.105 * sin(turn) + 0.065 * m.bank)
    cy = h * (0.5 + lift)
    tilt = 0.52 * sin(turn + 0.6) + 0.19 * sin(m.phase) + 0.29 * m.bank - 0.12
    radius = min(h * 0.202, w * 0.146) * (
        0.81
        + 0.22 * m.level
        + 0.18 * m.impact
        + 0.16 * m.attack
        + 0.14 * m.drop
        + 0.08 * sin(m.phase)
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
    gx, gy = c.grid()
    dx, dy = (gx - cx) / r, (gy - cy) / r
    d = np.hypot(dx, dy)
    u, v = dx * ct + dy * st, dy * ct - dx * st
    light = 36 / (1 + 19 * (d - 1) ** 2) + 25 / (1 + 12 * v * v + u * u * 0.16)
    c.lighting(np.where(d < 0.94, 0, light))

    def point(x, y, b):
        c.dot(cx + ct * x - st * y, cy + st * x + ct * y, b)

    def layer(x, y, light):
        c.dots(cx + ct * x - st * y, cy + st * x + ct * y, light)

    n = max(48, round(min(h * 2.2, w * 1.5)))
    a = tau * np.arange(n) / n
    layer(r * np.cos(a), r * np.sin(a), 80 + 12 * np.cos(a - m.flow))
    k, t, u, offset, depth, bend = disk(n)
    x = r * offset
    angle = u * 2.2 - m.flow * 5.7 / (1 + 2 * t) ** 1.5
    voice = np.asarray(m.bands)[5 * k]
    light = 59 - 30 * t + 20 * voice + 13 * np.sin(3 * angle + k * 0.38) - 10 * u
    y = (
        r
        * depth
        * (
            0.14
            + 0.32 * t
            + 0.08 * np.sin(2 * angle)
            + 0.14 * m.width
            + 0.18 * voice
            + 0.15 * sin(m.phase)
        )
    )
    layer(x, y, light + 10)
    layer(x, -y * 0.64 - r * bend, light + 12)
    visible = (k % 2 == 0) & (bend > 0)
    layer(x[visible], (y * 0.35 + r * bend * 0.94)[visible], light[visible] - 12)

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
    climb -= 0.12 * m.lift
    speed = m.road

    def camera(z):
        trig = np if isinstance(z, np.ndarray) else math
        d = 1 - z
        x = w * (0.5 + turn * d * d + 0.14 * bend * trig.sin(1.3 * t + 3 * z) * z * d)
        y = h * (0.46 + climb * d * d + 0.12 * bend * trig.sin(1.9 * t + 4 * z) * z * d)
        angle = bank * (0.58 + 0.42 * d) + bend * 0.19 * trig.sin(z * 4 + t * 1.35)
        return x, y, trig.cos(angle), trig.sin(angle)

    cx, cy, _, _ = camera(0)
    gx, gy = c.grid()
    c.lighting(
        (46 + 11 * m.level)
        / (1 + 120 * ((gx - cx) / w) ** 2 + 350 * ((gy - cy) / h) ** 2)
    )

    # Project all trails together so denser streaks do not cost a Python
    # call for each sample along each ray.
    i = np.arange(min(225, w))[:, None]
    f = (i * 0.56984029 + speed) % 1
    z = f * f
    x, y, ct, st = camera(z)
    a = i * 2.399963
    u, v = w * 0.75 * np.cos(a), h * 0.84 * np.sin(a)
    dx, dy = u * ct - v * st, u * st + v * ct
    light = (34 + 42 * np.asarray(m.bands)[45 + i % 27] + 14 * m.flash) * np.sin(
        f * tau * 0.5
    )
    lengths = z * (12 + 16 * m.intensity + 16 * m.thrust + 12 * m.hat)
    k = np.arange(int(lengths.max()) + 1)
    tail = z - k * 0.007
    keep = k <= lengths
    c.dots((x + dx * tail)[keep], (y + dy * tail)[keep], (light / (1 + k * 0.11))[keep])

    # Ribbon rails and the center lane. Bass widens the track.
    span = w * (0.35 + 0.05 * m.impact + 0.048 * m.attack)
    floor = h * 0.7
    n = max(48, round(hypot(w, h)))
    z = np.arange(n) / n
    x, y, ct, st = camera(z)
    v = floor * z
    light = 57 + 18 * np.sin(12 * z - speed * tau) + 14 * m.level
    u = span * z * np.array([[-1], [1], [-0.87], [0.87]])
    c.dots(
        x + ct * u - st * v,
        y + st * u + ct * v,
        light + np.array([[10], [10], [-12], [-12]]),
    )
    dash = (np.sqrt(z) * 8 - speed * 8) % 1 < 0.52
    c.dots((x - st * v)[dash], (y + ct * v)[dash], light[dash])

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
    i = np.arange(20)[:, None]
    f = (speed + i / 20) % 1
    z = 0.035 + 1.23 * f * f
    x, y, ct, st = camera(z)
    side = np.array([-1, 1])
    band = (i * 17 + side * 11) % 69
    voice = np.asarray(m.bands)[band[..., None] + np.arange(3)].max(axis=-1)
    u = side * span * z * 1.16
    v = floor * z
    length = h * z * (0.58 + 1.13 * voice + 0.28 * m.impact + 0.16 * m.strike)
    fade = np.minimum(1, np.minimum(f * 9, (1 - f) * 7))
    light = (34 + voice * 40 + 12 * m.level) * fade
    base_x = x + ct * u - st * v
    base_y = y + st * u + ct * v
    steps = np.maximum(1, length.astype(int))
    k = np.arange(steps.max() + 1)[:, None, None]
    keep = k <= steps
    c.dots(
        (base_x + st * k)[keep],
        (base_y - ct * k)[keep],
        (light * (0.48 + 0.52 * k / steps))[keep],
    )
    c.dots(base_x + st * length, base_y - ct * length, light + 11 * fade)

    # One faceted arch per detected kick. Its feet meet the outer rails.
    for age, strength in m.waves:
        f = age / (0.65 - 0.15 * m.intensity)
        if f >= 1:
            continue
        z = 0.12 + 1.52 * f * f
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
    return np.asarray(points).T


def nebula(c, m):
    """Tilted spiral galaxy with differential rotation and a stellar bulge."""
    w, h = c.width, c.height
    stars(c, m)
    t = m.flow
    cx, cy = w * 0.5, h * 0.5
    scale = min(w * 0.477, h * 0.792)
    tilt = 0.22 * sin(0.45 * t) - 0.19 + 0.13 * m.bank
    ct, st = cos(tilt), sin(tilt)
    opening = 0.42 + 0.10 * sin(0.64 * t) + 0.06 * m.sustain + 0.14 * m.lift
    gx, gy = c.grid()
    dx, dy = (gx - cx) / scale, (gy - cy) / scale
    r2 = (ct * dx + st * dy) ** 2 + ((ct * dy - st * dx) / opening) ** 2
    c.lighting((65 + 12 * m.impact) / (1 + 46 * r2) + 12 / (1 + 5 * r2))
    r, a, z, seed = galaxy(min(6500, max(1750, int(c.w * c.h * 1.55))))
    band = np.asarray(m.bands)[(71 * r).astype(int)]
    angle = a + t * 0.32 + 0.46 * np.sin(0.74 * t - 3 * r)
    radius = (
        scale
        * r
        * (
            0.91
            + 0.038 * m.impact
            + 0.095 * m.attack * (1 - r)
            + 0.092 * band
            + 0.048 * m.snare
        )
    )
    x = radius * np.cos(angle)
    y = radius * np.sin(angle) * opening + scale * z
    light = (
        36 + 24 * seed + 24 * (1 - r) ** 3 + 16 * band + 8 * np.cos(3 * t + seed * 21)
    )
    px, py = cx + ct * x - st * y, cy + st * x + ct * y
    c.dots(px, py, light)
    c.dots(px[::103] + 1, py[::103], light[::103] + 18)


def rain(c, m):
    """A moonlit lake. Drops and their reflections share one trajectory."""
    w, h = c.width, c.height
    t = m.flow
    horizon = h * 0.52
    cx, cy = 0.69 * w, h * (0.206 - 0.072 * m.lift)
    r = min(h * 0.094, w * 0.09)
    gx, gy = c.grid()
    d2 = ((gx - cx) ** 2 + (gy - cy) ** 2) / r**2
    c.lighting(np.where(d2 < 15, 56 / (1 + 0.66 * d2), 0))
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
        # A bass onset spreads the reflection before the broad ripple.
        x = cx + (0.07 + 0.14 * f + 0.057 * m.attack) * w * sin(
            i * 3.1 + t * 0.62
        ) * sin(i * 0.67)
        y = horizon + h * 0.48 * f + sin(i + t * 2) * 0.7
        light = 32 + 24 * cos(t * 1.1 + i) + 14 * m.level
        for j in range(1 + i % 4):
            c.dot(x + j, y, light)

    def ripple(x, y, f, light, radius):
        radius *= sqrt(f)
        count = max(12, round(radius * 4.8))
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
        light = 33 + 36 * m.bands[40 + i % 32] + 12 * m.flash + 10 * m.hat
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


RENDERERS = {fn.__name__: fn for fn in (singularity, rush, nebula, rain)}


def render(name, w, h, levels, palette, motion, aspect):
    if motion is None:
        motion = Motion()
        motion.bands = levels
        motion.level = motion.drive = max(levels)
    canvas = Canvas(w, h, aspect)
    RENDERERS[name](canvas, motion)
    return canvas.lines(palette)
