"""Flux: a twisting tunnel of spectral ribbons in Braille subpixels."""

from math import cos, exp, hypot, log, sin, tau

from .canvas import Canvas
from .music import Motion


def render(w, h, levels, energy, palette, motion=None, aspect=2.0):
    c = Canvas(w, h, aspect)
    if motion is None:
        motion = Motion()
        motion.bands = levels
        motion.drive = max(energy)
    m = motion
    dot = c.dot
    width, height = c.width, c.height
    scale = min(width, height)
    near = 0.65 * hypot(width, height)
    far = scale * (0.091 + 0.022 * m.drive + 0.010 * m.impact)
    span = log(near / far)
    travel = tau * m.travel
    yaw = m.spin / 6
    # The far end leans with the stereo field and the melodic center.
    dx = width * (0.10 * sin(yaw) + 0.075 * m.bank)
    dy = height * (0.082 * cos(yaw * 2) + 0.18 * (0.32 - m.pitch))
    center = (width - 1) * 0.5
    middle = (height - 1) * 0.5
    twist = 2.85 + 0.09 * sin(m.phase) + 0.34 * m.sustain
    voices = [max(m.bands[j : j + 12]) for j in range(0, 72, 12)]

    def axis(z):
        bend = (1 - z) ** 2
        curve = 0.09 * scale * sin(z * tau / 2)
        return center + dx * bend + curve * sin(
            4 * z + yaw
        ), middle + dy * bend + curve * cos(5 * z + yaw)

    steps = max(60, round(near * 1.25))
    waves = [(age / 0.61, strength) for age, strength in m.waves]
    # Sample in screen space. A logarithmic depth coordinate makes each wave
    # accelerate toward the viewer as it approaches the edge of the screen.
    for i in range(steps):
        r = far + (near - far) * i / steps
        z = log(r / far) / span
        wave = travel - tau * z
        cx, cy = axis(z)
        pulse = 0.0
        for front, strength in waves:
            pulse += strength / (1 + ((z - front) * 12) ** 2)
        angle = z * twist - yaw + 0.075 * sin(wave)
        for arm, voice in enumerate(voices):
            a = angle + arm * tau / 6
            fold = sin(arm * 2 + wave + 0.8 * sin(m.phase + arm))
            a += 0.055 * fold + 0.045 * voice
            x, y = r * cos(a), r * sin(a)
            if not (
                -0.27 * r < cx + x < width + 0.27 * r
                and -0.27 * r < cy + y < height + 0.27 * r
            ):
                continue
            breadth = (0.085 + 0.105 * voice + 0.025 * m.width) * cos(wave + arm * 2)
            power = (0.5 + 0.5 * cos(wave * 2 + arm * 2)) ** 3
            light = 35 + 28 * (1 - z) + 16 * voice + 10 * power + 17 * pulse
            dot(cx + x, cy + y, light)
            for k in (-1, 1):
                offset = k * breadth
                dot(cx + x - y * offset, cy + y + x * offset, light - 19)
                if i % 2 == 0:
                    dot(
                        cx + x - y * offset * 2.15,
                        cy + y + x * offset * 2.15,
                        light - 33,
                    )

    # Deform each advancing wavefront using a circular, mirrored spectrum.
    # Only a measured attack launches a ring. Keep its vertices fixed as
    # it grows so changing the radius doesn't reshuffle all the samples.
    for z, strength in waves:
        if z >= 1:
            continue
        radius = far * exp(z * span)
        cx, cy = axis(z)
        count = max(64, round(scale * 2.4))
        for i in range(count):
            a = tau * i / count
            band = abs(i / count - 0.5) * 140
            j = int(band)
            voice = m.bands[j] + (band - j) * (m.bands[j + 1] - m.bands[j])
            ripple = sin(3 * a + z * 4 - m.phase)
            rad = radius * (1 + 0.062 * ripple + 0.095 * voice)
            light = (23 + 16 * voice + 7 * ripple + 9 * m.drive) * strength
            dot(
                cx + rad * cos(a),
                cy + rad * sin(a),
                light * min(1, z * 7, (1 - z) * 3),
            )

    # Tiny comets pass through the gaps between strands.
    for i in range(min(200, w)):
        z = (m.travel + i * 0.75487766) % 1
        a = i * 2.399963 + yaw
        r = far * exp(z * span)
        x, y = r * cos(a), r * sin(a)
        cx, cy = axis(z)
        if not (-12 < cx + x < width + 12 and -12 < cy + y < height + 12):
            continue
        shine = (32 + 43 * m.bands[45 + i % 27] + 18 * m.flash) * sin(z * tau / 2)
        length = 1 + int(z * z * (5 + 13 * m.thrust))
        for j in range(length):
            f = 1 - j / r
            dot(cx + x * f, cy + y * f, shine * (1 - j / length))

    # Curl each ribbon into the vanishing point. Leave the terminal
    # background intact instead of painting a solid oval behind the dots.
    cx,cy=axis(0.)
    count=max(8,round(far*2))
    for arm,voice in enumerate(voices):
        fold=sin(arm*2+travel+.8*sin(m.phase+arm))
        angle=-yaw+.075*sin(travel)+arm*tau/6+.055*fold+.045*voice
        for i in range(count):
            f=i/count
            a=angle-(1-f)*(1.8+.4*m.sustain)
            r=far*f
            dot(cx+r*cos(a),cy+r*sin(a),76+12*voice+8*(1-f))
    # All eight dots of a Braille glyph share one foreground color. Avoid
    # a bright strand lighting every dim dot as they cross in a single cell.
    coverage = (0, 0, 0, 3, 7, 10, 13, 16, 19)
    for i, bits in enumerate(c.bits):
        if bits:
            shade = c.light[i]
            c.light[i] = shade - (shade * coverage[bits.bit_count()] // 100)
    return c.lines(palette)
