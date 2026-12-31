"""Causal audio features and animation clocks shared by the terminal views."""

from collections import deque
from copy import copy
from math import exp, expm1, sqrt, tau
from statistics import median
from typing import ClassVar

import numpy as np

from . import response


def clamp(x):
    return min(1.0, max(0.0, x))


def ease(old, target, dt, rise, fall):
    return old + (target - old) * (-expm1(-dt / (rise if target > old else fall)))


class Motion:
    """All motion runs from the presented audio, including during mode switches."""

    def __init__(self):
        self.bands = [0.0] * 72
        self.pan = [0.0] * 72
        self._steady_floor = np.zeros(72)
        self.tips = [0.0] * 72
        self._spectrum = np.zeros(292)
        self.peaks = deque(maxlen=12)
        self._past_tips = deque(maxlen=12)
        self._peak_time = [0.0] * 3
        self.peak_clock = 0.0
        self.accents = [0.0] * 72
        self.phase = self.spin = self.orbit = self.moon = self.rings = 0.0
        self.pulse = self.floor = self.strength = self.flash = 0.0
        self.age = 1.0
        self.armed = True
        self.flux_floor = self.flux_error = 0.0
        self.intervals = deque(maxlen=10)
        self.beat_phase = self.beat_confidence = 0.0
        self._meter_peak = self._meter_floor = 0.0
        self.kick = self.snare = self.hat = self.strike = 0.0
        self.note = self.tone = self.lift_time = self.lift = 0.0
        self.attack = 0.0
        self._ear = self._phrasing = None
        self.tension = self.resolution = 0.0
        self.period = self.regularity = 0.0
        self.drive = self.baseline = self.swell = self.density = 0.0
        self.brightness = self.sustain = self.width = self.balance = 0.0
        self.bounce = self.velocity = self.rhythm = 0.0
        self.build = self.breakdown = self.drop = 0.0
        self.beats = 0
        self.flow = 0.0
        self.lookahead = self.arc = 0.0
        self._rates = {}
        self.intensity = self.road = self.turn = 0.0
        self.waves = deque(maxlen=8)
        self.travel = self.thrust = self.bank = self.pitch = 0.0
        self.impact = self.level = self.reference = 0.0
        self.emphasis = self.phrase = 0.0
        self._crest = self._texture = 0.0
        self._sections = deque(maxlen=5)
        self._duration = self._sum = self._bass_peak = self._gap = 0.0

    def _dynamics(self, loud, bass, onset, dt):
        # Compare short averages, so a single loud kick can't sustain a build.
        self._sum += loud * dt
        self._duration += dt
        if self._duration >= 0.4:
            self._sections.append(self._sum / self._duration)
            self._sum = self._duration = 0.0
        if len(self._sections) == self._sections.maxlen:
            trend = sum(
                b - a > 0.015 for a, b in zip(self._sections, list(self._sections)[1:])
            )
            rise = self._sections[-1] - self._sections[0]
            self.build = ease(
                self.build, clamp(4 * rise) if trend >= 3 else 0, dt, 0.28, 0.5
            )

        # A missing bass line can be meaningful even with strong vocals.
        # Wait longer than the current beat interval before calling it a break.
        self._bass_peak = max(bass, self._bass_peak * exp(-dt / 10))
        threshold = max(0.08, 0.38 * self._bass_peak)
        wait = max(0.85, 1.55 * self.period)
        self.drop *= exp(-dt / 0.42)
        if bass < threshold and self._bass_peak > 0.27:
            self._gap += dt
        else:
            if self._gap >= wait and onset > 0.19 and bass > 0.65 * self._bass_peak:
                self.drop = clamp(1.7 * onset)
            self._gap = 0.0
        self.breakdown = ease(self.breakdown, float(self._gap >= wait), dt, 0.36, 0.09)

    def _expression(self, rms, dt):
        """Keep phrase movement separate from individual exceptional attacks."""
        # Follow a rising melody or a thickening arrangement over several
        # beats. A constant bright mix settles back to its own baseline.
        texture = self.density * (0.5 + self.brightness)
        self._texture = ease(self._texture, texture, dt, 3.0, 1.4)
        gathering = clamp(3 * (texture - self._texture))
        contour = max(self.lift * self.tone, self.build, gathering * self.sustain)
        self.phrase = ease(self.phrase, contour, dt, 0.32, 0.68)

        # Only a transient that clears recent peaks gets extra travel.
        # Compare before updating the crest. Repeated equal hits still get
        # the ordinary beat response, without pumping the entire spectrum.
        threshold = max(0.001, 1.16 * self._crest)
        surprise = clamp((rms - threshold) / max(0.003, threshold))
        self._crest = max(rms, self._crest * exp(-dt / 2.8))
        self.emphasis = max(surprise, self.emphasis * exp(-dt / 0.060))

        # Let expressive notes trail slightly longer as they recede.
        # No change to a rising peak, held level or the underlying FFT.
        release = 0.12 * self.phrase + 0.14 * self.tension + 0.18 * self.resolution
        if release > 0.001 and rms > 0:
            self.tips = [
                tip + release * max(0.0, band - tip)
                for tip, band in zip(self.tips, self.bands)
            ]

    def _prism_peaks(self, previous, dt):
        """Mark the actual crest of a note, once per register per attack."""
        self.peak_clock += dt
        self._past_tips.append(previous)
        earlier = self._past_tips[0]
        while self.peaks and self.peak_clock - self.peaks[0][0] >= 0.84:
            self.peaks.popleft()
        for register, (lo, hi) in enumerate(((0, 16), (16, 45), (45, 72))):
            if self.peak_clock < self._peak_time[register]:
                continue
            # A local crest after a rapid rise separates a note from a
            # sustained bed. A static peak emits nothing.
            best = 0.12
            note = None
            for i in range(lo, hi):
                v = previous[i]
                if v < 0.24 or v <= self.tips[i]:
                    continue
                if (i and previous[i - 1] > v) or (i < 71 and previous[i + 1] > v):
                    continue
                strength = (v - earlier[i]) * (0.45 + 0.55 * self.accents[i])
                if strength > best:
                    best, note = strength, i
            if note is not None:
                self.peaks.append(
                    (self.peak_clock, note, previous[note], min(1.0, 4 * best))
                )
                self._peak_time[register] = self.peak_clock + 0.22

    def steady_view(self, levels):
        """Give repeating sounds a lower resting height in Steady only."""
        tips = np.asarray(self.tips)
        # Keep full travel for a local rise or a strong sustained note.
        # Smoothstep removes the bend at either end of the range.
        rise = (tips - self._steady_floor + 0.02) / 0.18
        crest = (tips - 0.61) / 0.19
        t = np.clip(np.maximum(rise, crest), 0.0, 1.0)
        reduction = 0.31 * tips * (1.0 - t * t * (3.0 - 2.0 * t))
        # Move the live front down by the same amount. Otherwise an attack
        # in another band could lift a completely stationary note.
        view = copy(self)
        view.tips = (tips - reduction).tolist()
        return np.maximum(0.0, levels - reduction).tolist(), view

    @property
    def bar_reach(self):
        return self.emphasis * (0.19 + 0.09 * self.phrase)

    @property
    def steady_tint(self):
        return (
            10 * self.sustain
            + 6 * self.brightness
            + 5 * self.lift
            + 14 * self.tension
            + 5 * max(0.0, self.arc)
        )

    @property
    def reflection(self):
        return round(22 * self.resolution)

    def _timing(self):
        # Vote for a pulse from several inter-onset distances. A quick
        # subdivision and a missing kick can both fit the same grid.
        if self.age > 1.65:
            self.intervals.clear()
            self.period = self.regularity = self.beat_phase = 0.0
            return
        if self.beats:
            self.intervals.append(self.age)
        if len(self.intervals) < 3:
            return
        gaps = list(self.intervals)
        recent = gaps[-3:]
        if min(recent) >= 0.24 and max(recent) - min(recent) < 0.09 * median(recent):
            period = sum(recent) / 3
            # Rapid, even eighth notes still animate individually. At the
            # tempo layer prefer a slower underlying pulse for motion.
            if period < 0.30:
                period *= 2
                if self.period and abs(self.period - period) < 0.08 * period:
                    self.period, self.regularity = period, 1.0
                    self.beat_phase = round(self.beat_phase * 2) / 2 % 1
                    return
            if self.period and abs(period - self.period) > 0.12 * self.period:
                self.intervals = deque(recent, maxlen=10)
            self.period, self.regularity, self.beat_phase = period, 1.0, 0.0
            return
        spans = [
            (sum(gaps[i:j]), j - i)
            for j in range(1, len(gaps) + 1)
            for i in range(max(0, j - 4), j)
        ]
        best = 0.0
        for candidate, _ in spans:
            if not 0.24 <= candidate <= 1.15:
                continue
            score = 0.0
            for span, count in spans:
                multiple = max(1, round(span / candidate))
                deviation = abs(span - multiple * candidate)
                score += max(0.0, 1 - deviation / (0.09 * candidate)) / (
                    count * multiple
                )
            if candidate < 0.30:
                candidate *= 2
            if abs(self.period - candidate) < 0.08 * candidate:
                score *= 1.18
            if score > best:
                best, period = score, candidate
        self.regularity = clamp(best / len(gaps))
        if best and self.regularity > 0.4:
            if not self.period or abs(self.period - period) > 0.1 * period:
                self.beat_phase = 0.0
            self.period = period
            if min(self.beat_phase, 1 - self.beat_phase) < 0.14:
                self.beat_phase = 0.0

    def _carry(self, name, rate, dt):
        """Keep velocity continuous between attacks, with a shorter tail on fast beats."""
        beat = 0.5 + self.beat_confidence * ((self.period or 0.5) - 0.5)
        legato = self.sustain * (1 - self.rhythm)
        # Integrate the smoothed speed. Equal time constants for both
        # directions avoid ratcheting the average speed up on repeated kicks.
        seconds = min(0.14, 0.13 * beat + 0.075 * legato)
        value = ease(self._rates.get(name, rate), rate, dt, seconds, seconds)
        self._rates[name] = value
        return value

    def advance(self, levels, energy, dt, data=None, *, raw=None):
        bass, mids, highs = energy
        dt = min(dt, 0.1)
        # Analyze before visual gain and the display spectrum's long release.
        # Spectrum-only clients still receive the envelope-based detector.
        live = data is not None and len(data) == 4096
        if live:
            if self._ear is None:
                from .perception import Perception
                from .phrasing import Phrasing

                self._ear = Perception()
                self._phrasing = Phrasing()
            ear = self._ear
            ear.advance((raw if raw is not None else data) if max(energy) else None, dt)
            self.attack = ear.attack
            self.note, self.tone = ear.note, ear.tone
            self.lift_time, self.lift = ear.lift_time, ear.lift
            self.kick = max(ear.kick, self.kick * exp(-dt / 0.09))
            self.snare = max(ear.snare, self.snare * exp(-dt / 0.105))
            self.hat = max(ear.hat, self.hat * exp(-dt / 0.065))
            self.strike = max(self.snare, 0.65 * self.hat)
        if self.period:
            self.beat_phase = (self.beat_phase + dt / self.period) % 1
        previous_tips = self.tips
        # Track the resting height on audio time, even while another view
        # is selected. Use the previous hop so a new hit cannot mask itself.
        seconds = 0.48 if max(energy) else 0.095
        self._steady_floor += (previous_tips - self._steady_floor) * (
            -expm1(-dt / seconds)
        )
        response.advance(self._spectrum, levels, dt)
        self.bands, self.tips, self.accents = (
            self._spectrum[:216].reshape(3, 72).tolist()
        )
        flux, upper, power, centroid = self._spectrum[288:].tolist()
        flux /= 72
        # Compare spectral changes against recent variation, not a fixed loudness.
        threshold = self.flux_floor + 1.6 * self.flux_error + 0.004
        accent = clamp((flux - threshold) * 15)
        self.flux_error = ease(
            self.flux_error, abs(flux - self.flux_floor), dt, 0.35, 0.8
        )
        self.flux_floor = ease(self.flux_floor, flux, dt, 0.45, 0.65)
        # A cymbal can raise every treble band at once. Compress that sum
        # and soften both edges instead of flashing white for a single frame.
        sparkle = 0.72 * upper / (upper + 1.6)
        accent = max(accent, self.strike * 0.75, self.kick * 0.65)
        self.density = ease(self.density, accent, dt, 0.11, 1.15)
        self.brightness = ease(
            self.brightness, centroid / (71 * power + 0.00001), dt, 0.14, 0.32
        )
        self.sustain = ease(
            self.sustain, max(mids * (1 - accent), self.tone * 0.85), dt, 0.35, 0.17
        )
        loud = 0.55 * sqrt(power / 72) + 0.45 * max(energy)
        self.drive = ease(self.drive, loud, dt, 0.095, 0.34)
        self.baseline = ease(self.baseline, loud, dt, 2.4, 3.8)
        self.swell = ease(
            self.swell, clamp((self.drive - self.baseline) * 3), dt, 0.22, 0.52
        )

        rms = loud
        if data is not None and len(data):
            # Decimated stereo samples keep this independent of overall volume.
            l2 = r2 = side = 0.0
            for l, r in zip(data[::16], data[1::16]):
                l2 += l * l
                r2 += r * r
                side += (l - r) ** 2
            total = l2 + r2 + 1e-8
            rms = sqrt((l2 + r2) / (2 * ((len(data) + 15) // 16)))
            self.width = ease(self.width, sqrt(side / (2 * total)), dt, 0.12, 0.27)
            self.balance = ease(self.balance, (r2 - l2) / total, dt, 0.23, 0.23)

        onset = max(0.0, bass - self.floor)
        self._dynamics(loud, bass, max(onset, self.kick * 0.5), dt)
        # Follow actual sample dynamics as well as compressed FFT peaks.
        if live:
            # Measure before visual gain, which can normalize a quiet intro
            # and the first loud chord to exactly the same display level.
            source = np.asarray(raw if raw is not None else data)[-960:]
            level = sqrt(float(source @ source) / len(source)) if max(energy) else 0.0
            self._phrasing.advance(source if level > 0 else None, self, dt)
            self.tension = self._phrasing.tension
            self.resolution = self._phrasing.resolution
            # Bridge tiny dips in held notes, but let percussion clear
            # between hits. No extra gain or filtering on rising bars.
            if level and self.sustain > 0.08:
                tail = (0.36 * self.sustain + 0.23 * self.tone) * (
                    1 - 0.65 * self.rhythm
                )
                tips = self._spectrum[72:144]
                for i, current in enumerate(self.tips):
                    prior = previous_tips[i]
                    if current < prior:
                        carry = tail * (1 - self.accents[i])
                        self.tips[i] = tips[i] = current + carry * (prior - current)
            self._expression(level, dt)
            self._prism_peaks(previous_tips, dt)
        self.reference = ease(self.reference, rms, dt, 0.55, 2.4)
        self.level = ease(
            self.level, clamp(rms / (0.018 + 1.65 * self.reference)), dt, 0.032, 0.105
        )
        self.flash = ease(
            self.flash, max(sparkle, 0.44 * self.drop, 0.38 * self.hat), dt, 0.045, 0.16
        )
        self.floor = ease(self.floor, bass, dt, 0.19, 0.19)
        # A soft kick over a quiet bass line needs less contrast than a hit
        # in a dense mix. Keep a minimum level so quiet noise can't launch waves.
        threshold = min(0.14, 0.075 + 0.15 * self.floor)
        self.age += dt
        if onset < min(0.06, 0.45 * threshold):
            self.armed = True
        if live:
            punch = ear.kick
            # A weak syncopated bass note still animates the bass and kick
            # envelopes. Require stronger evidence to reset a steady pulse.
            offbeat = min(self.beat_phase, 1 - self.beat_phase) > 0.16
            threshold = (
                0.18 + 0.055 * clamp((self.beat_confidence - 0.75) / 0.25)
                if offbeat
                else 0.18
            )
            hit = punch > threshold and self.age >= 0.095
        else:
            self.attack = ease(self.attack, clamp(onset * 1.5), dt, 0.012, 0.055)
            punch = clamp(onset * 0.38 / threshold)
            hit = self.armed and bass > 0.12 and onset > threshold and self.age >= 0.095
        if self.waves:
            self.waves = deque(
                (
                    (age + dt, strength)
                    for age, strength in self.waves
                    if age + dt < 0.72
                ),
                maxlen=8,
            )
        self.pulse *= exp(-dt / 0.125)
        if hit:
            self.pulse = max(self.pulse, punch)
            self.armed = False
            self._timing()
            self.strength = punch
            self.age = 0.0
            self.velocity += 7 * self.strength
            self.beats += 1
            self.waves.append((0.0, self.strength))
        self.impact = ease(
            self.impact, max(self.pulse, 0.48 * self.snare), dt, 0.016, 0.095
        )
        if self.age > 1.2:
            self.regularity = 0.0
        # Damped vertical kick. Substeps keep the trajectory stable at low FPS.
        steps = 1 + int(dt * 120)
        for _ in range(steps):
            self.velocity -= (116 * self.bounce + 11 * self.velocity) * dt / steps
            self.bounce += self.velocity * dt / steps
        self.rhythm = ease(self.rhythm, self.regularity, dt, 0.4, 0.7)
        self.beat_confidence = self.regularity * self.rhythm
        # Section energy combines loudness with rhythm and contrast. Quiet
        # passages can still have strong individual notes, even at low speed.
        force = clamp(
            1.52 * self.drive
            + 0.32 * self.density
            + 0.24 * self.rhythm
            + 0.17 * self.level
            + 0.20 * self.impact
            + 0.24 * self.build
            + 0.32 * self.drop
            - 0.27 * self.breakdown
            - 0.27
        )
        if live:
            # Follow local contrast as well as loudness. A compressed master
            # should not pin every section to maximum intensity.
            self._meter_peak = max(loud, self._meter_peak * exp(-dt / 8))
            self._meter_floor = ease(self._meter_floor, loud, dt, 3.8, 0.65)
            contrast = clamp(
                (self.drive - self._meter_floor)
                / max(0.14, self._meter_peak - self._meter_floor)
            )
            force = clamp(
                0.68 * force
                + 0.22 * contrast
                + 0.12 * self.impact
                + 0.14 * self.build
                + 0.27 * self.drop
            )
        self.intensity = ease(self.intensity, force, dt, 0.30, 0.90)
        self.arc = ease(self.arc, self.lookahead, dt, 0.28, 0.28)
        if max(energy) < 0.0001:
            self._rates.clear()
            return
        # Road distance and steering phase are continuous through tempo changes.
        # Keep a cruising speed whenever audio is present, even through a rest
        # in the beat. Silence freezes the simulation above.
        # Continuous motion gathers pace and settles. Never retime a beat,
        # a waveform or an expanding beat front to fit the phrase.
        pace = 1 + 0.16 * self.tension - 0.20 * self.resolution + 0.17 * self.arc
        self.road += dt * self._carry(
            "road",
            pace
            * (
                0.64
                + 0.47 * self.intensity
                + 0.13 * self.impact
                + 0.12 * self.drop
                + 0.09 * self.strike
            ),
            dt,
        )
        self.turn += dt * pace * (0.58 + 2.55 * self.intensity**1.5)
        # An established tempo can outlive the drum part. Keep the tempo
        # estimate for Auto, but only accelerate while there is fresh sound.
        speed = (
            self.rhythm * max(self.pulse, self.strike) / max(0.24, self.period or 0.6)
        )
        # Modulate only the animation clocks, never the timestamps or FFT.
        step = dt
        dt *= self._carry(
            "tempo",
            pace
            * (0.55 + 0.65 * self.level)
            * (1 + 0.18 * self.build + 0.22 * self.drop - 0.35 * self.breakdown),
            step,
        )
        # Integrate velocity instead of moving the camera directly on each onset.
        velocity = (
            0.12 * self.drive + 0.13 * mids + 0.38 * self.impact + 0.15 * self.drop
        )
        self.thrust = ease(self.thrust, velocity, dt, 0.064, 0.18)
        self.flow += dt * self._carry(
            "flow",
            0.18 + 0.82 * self.drive + 0.38 * self.sustain + 0.24 * self.impact,
            step,
        )
        self.travel = (self.travel + dt * 0.31 * self.thrust) % 1
        self.bank = ease(self.bank, self.balance, dt, 0.38, 0.38)
        self.pitch = ease(self.pitch, self.brightness, dt, 0.24, 0.31)
        self.phase = (
            self.phase
            + dt
            * self._carry(
                "phase",
                (
                    0.81 * bass
                    + 1.74 * mids
                    + 0.68 * highs
                    + 0.85 * self.pulse
                    + 0.35 * speed
                    + 0.7 * self.density
                    + 0.8 * self.strike
                    + 0.5 * self.tone
                ),
                step,
            )
        ) % tau
        self.spin = (
            self.spin
            + dt
            * self._carry(
                "spin",
                (0.7 * bass + 1.4 * mids + 0.52 * highs + 0.72 * self.pulse),
                step,
            )
        ) % (12 * tau)
        self.orbit = (
            self.orbit
            + dt
            * self._carry(
                "orbit",
                (
                    1.15 * self.drive
                    + 0.38 * speed
                    + 0.52 * self.sustain
                    + 0.65 * self.strike
                ),
                step,
            )
        ) % (4 * tau)
        self.moon = (
            self.moon
            + dt
            * self._carry(
                "moon", (2.5 * self.drive + 1.7 * highs + 1.2 * self.flash), step
            )
        ) % tau
        self.rings = (
            self.rings
            + dt
            * self._carry("rings", (1.2 * mids + 1.4 * highs + 2 * self.pulse), step)
        ) % (4 * tau)


class Presentation:
    """Resample continuous motion between real audio hops, never predict hits."""

    periods: ClassVar = {
        "phase": tau,
        "spin": 12 * tau,
        "orbit": 4 * tau,
        "moon": tau,
        "rings": 4 * tau,
        "travel": 1.0,
    }
    continuous = (
        *periods,
        "turn",
        "flow",
        "road",
        "bounce",
        "lift",
        "pitch",
        "bank",
        "width",
        "brightness",
        "intensity",
        "sustain",
        "drive",
        "tension",
        "resolution",
    )

    def __init__(self):
        self.stamp = None
        self.before = None

    def capture(self, motion, stamp):
        # Called immediately before each analysis step, including catch-up.
        self.before = {k: getattr(motion, k) for k in self.continuous}
        self.tips = motion.tips
        self.stamp = stamp

    def frame(self, motion, now, step):
        # At 60 Hz a 100 Hz audio clock alternates 10 and 20 ms jumps.
        # Blend only the pose. Use the latest actual attack and raw spectrum.
        if self.stamp is None or now >= self.stamp + step:
            return motion
        mix = clamp((now - self.stamp) / step)
        pose = copy(motion)
        for key, start in self.before.items():
            delta = getattr(motion, key) - start
            if key in self.periods:
                delta %= self.periods[key]
            setattr(pose, key, start + mix * delta)
        pose.tips = [a + mix * (b - a) for a, b in zip(self.tips, motion.tips)]
        return pose
