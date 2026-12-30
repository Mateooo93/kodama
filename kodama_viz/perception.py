"""Causal percussion and melodic cues from filtered stereo audio, before gain.

The three attack channels describe low thumps, noisy midrange attacks and
bright ticks. They are cues for animation, not instrument classification.
"""

from math import exp, expm1, log2, sqrt

import numpy as np
from scipy.fft import rfft
from scipy.ndimage import maximum_filter1d

from .music import clamp, ease


class _Attack:
    """Compare new energy with local spectral peaks and recent band dynamics."""

    def __init__(self, lo, hi, radius, noisy):
        self.bins = slice(lo, hi)
        self.radius = radius
        self.noisy = noisy
        self.reference = np.zeros(hi - lo, dtype=np.float32)
        self.energy = self.mean = self.deviation = 0.0
        self.active = False

    def detect(self, spectrum, floor, dt):
        band = spectrum[self.bins]
        power = float(band @ band)
        level = sqrt(power)
        # Compare with a *widened* previous spectrum, as in SuperFlux.
        # Vibrato can move energy between nearby bins without a new attack.
        added = np.maximum(0, band - self.reference)
        self.reference = maximum_filter1d(band, self.radius * 2 + 1)
        novelty = sqrt(float(added @ added)) / (level + floor)
        rise = (level - self.energy) / (level + floor)
        self.energy = level
        # A new tone can be a large spectral change but little percussion.
        # Require spread (effective fraction of occupied bins) for noisy cues.
        spread = 1.0
        if self.noisy:
            occupied = float(band.sum()) ** 2 / (len(band) * (power + 1e-14))
            spread = clamp((occupied - 0.22) * 4)
        score = max(0, rise) * 0.6 + novelty * 0.4
        threshold = self.mean + 1.75 * self.deviation + (0.13 if self.noisy else 0.085)
        rate = -expm1(-dt / 0.36)
        self.deviation += rate * (abs(score - self.mean) - self.deviation)
        self.mean += rate * (score - self.mean)
        if rise <= 0.04 or score < threshold * 0.6:
            self.active = False
        if self.active or rise <= 0.075 or score <= threshold or level < floor:
            return 0.0
        strength = clamp(2.4 * (score - threshold) + 0.15) * spread
        if strength < 0.12:
            return 0.0
        self.active = True
        return strength


class Perception:
    """Process a rolling stereo window, keeping only causal feature state."""

    def __init__(self, rate=48000):
        self._size = 2048
        self._hz = rate / self._size
        self._long, self._short = (
            (np.hanning(n) * (4 / n)).astype("f")[:, None]
            for n in (self._size, self._size // 2)
        )
        self._low = _Attack(1, round(165 / self._hz), 1, False)
        self._upper = _Attack(round(86 / self._hz), round(165 / self._hz), 1, False)
        middle = round(4300 / (2 * self._hz))
        self._mid = _Attack(round(220 / (2 * self._hz)), middle, 1, True)
        self._high = _Attack(middle, round(15500 / (2 * self._hz)), 3, True)
        self._harmonics = np.arange(1, 6)
        self._weights = np.array([1.0, 0.8, 0.65, 0.5, 0.4])
        self._mix = self._lost = self._last_pitch = 0.0
        self._age = 1.0
        self._bass_peak = self._upper_reference = self._low_reference = 0.0
        self._body = self._peak = self.attack = 0.0
        self._height = 0.0
        self.kick = self.snare = self.hat = 0.0
        self.note = self.tone = self.lift_time = self.lift = 0.0

    @staticmethod
    def _spectrum(samples, window):
        # Combine *powers* so hard-panned or opposite-phase notes survive.
        x = rfft(samples[-len(window) :] * window, axis=0)
        power = x.real**2 + x.imag**2
        return np.sqrt((power[:, 0] + power[:, 1]) * 0.5)

    def _melody(self, spectrum, floor):
        """Estimate one salient melodic contour above the bass accompaniment."""
        start, end = round(135 / self._hz), round(2100 / self._hz)
        band = spectrum[start:end]
        peaks = (
            np.flatnonzero(
                (band > spectrum[start - 1 : end - 1])
                & (band >= spectrum[start + 1 : end + 1])
                & (band > max(floor, float(band.max()) * 0.12))
            )
            + start
        )
        if not len(peaks):
            return 0.0, 0.0
        # Parabolic interpolation lets a sustained line move between FFT bins.
        a, b, c = np.log(spectrum[peaks + np.array([[-1], [0], [1]])] + 1e-12)
        pitches = peaks + 0.5 * (a - c) / (a - 2 * b + c - 1e-9)
        bins = np.rint(pitches[:, None] * self._harmonics).astype(int)
        partials = spectrum[bins]
        # Harmonic summation and a continuity bonus favor a held melody over
        # a louder second harmonic or a brief competing note.
        strengths = partials @ self._weights
        if self._last_pitch and self.tone > 0.2:
            strengths *= 1 + 0.45 * (abs(pitches / self._last_pitch - 1) < 0.07)
        index = int(strengths.argmax())
        evidence = partials[index]
        region = spectrum[start : round(5300 / self._hz)]
        concentration = float(evidence @ evidence) / (float(region @ region) + floor**2)
        confidence = clamp((concentration - 0.09) / 0.26)
        return float(pitches[index]), confidence

    def advance(self, data, dt):
        """Update with interleaved floats or None and the sample hop in seconds."""
        dt = max(0.0, min(0.1, dt))
        self._age += dt
        self._bass_peak *= exp(-dt / 0.22)
        self._upper_reference *= exp(-dt / 1.8)
        self._low_reference *= exp(-dt / 1.8)
        self.kick = self.snare = self.hat = 0.0
        pressure = 0.0
        pitch = confidence = 0.0
        if data is not None:
            samples = np.asarray(data, dtype=np.float32).reshape(-1, 2)
            if len(samples) < self._size:
                samples = np.pad(samples, ((self._size - len(samples), 0), (0, 0)))
            long = self._spectrum(samples, self._long)
            short = self._spectrum(samples, self._short)
            self._mix = max(float(np.linalg.norm(long)), self._mix * exp(-dt / 0.8))
            short_level = float(np.linalg.norm(short))
            floor = max(0.00009, max(self._mix, short_level) * 0.06)
            # Measure the front of a bass note in the most recent 21 ms.
            # Subtract the sustained bed and normalize to recent peaks. This
            # is a continuous displacement, never a vote for tempo or a cut.
            # Reject low-bin leakage from a high note entering the window.
            pressure = max(0.0, float(np.linalg.norm(short[1:4])) - 0.2 * short_level)
            # A kick over a sustained sub-bass can be hidden in the sum.
            # Test the upper part separately and combine overlapping attacks.
            kick = max(
                self._low.detect(long, floor * 2, dt),
                self._upper.detect(long, floor * 2, dt),
            )
            if kick and self._age >= 0.045:
                # Reject leakage from the first partial window of a higher
                # note or a broadband hit without a distinct low component.
                adjacent = long[self._low.bins.stop : round(400 / self._hz)]
                contrast = self._low.energy / (float(np.linalg.norm(adjacent)) + floor)
                self.kick = (
                    kick
                    * clamp((contrast - 0.55) * 2.5)
                    * clamp((self._low.energy / (self._bass_peak + floor) - 0.42) * 2.5)
                )
                # Compare both ranges against their own slower peaks. This
                # helps distinguish a firm downbeat from weaker bass pickups.
                scale = max(
                    self._upper.energy / (self._upper_reference + floor),
                    0.85 * self._low.energy / (self._low_reference + floor),
                )
                self.kick *= clamp((scale - 0.45) * 5)
                if self.kick > 0.18:
                    self._age = 0.0
                else:
                    self._low.active = self._upper.active = False
            self._low_reference = max(self._low_reference, self._low.energy)
            self._upper_reference = max(self._upper_reference, self._upper.energy)
            self._bass_peak = max(self._bass_peak, self._low.energy)
            self.snare = self._mid.detect(short, floor, dt)
            self.hat = self._high.detect(short, floor, dt)
            if self._mid.energy < 0.18 * self._high.energy:
                self.snare = 0.0
            elif self._high.energy < 0.12 * self._mid.energy:
                self.hat = 0.0
            pitch, confidence = self._melody(long, floor)
        else:
            self._mix *= exp(-dt / 0.8)
            for cue in (self._low, self._upper, self._mid, self._high):
                cue.reference.fill(0)
                cue.energy = 0.0
                cue.active = False
                cue.mean *= exp(-dt / 0.36)
                cue.deviation *= exp(-dt / 0.36)

        self._peak = max(pressure, self._peak * exp(-dt / 0.85))
        excess = max(0.0, pressure - 1.18 * self._body)
        self._body = ease(self._body, pressure, dt, 0.065, 0.11)
        target = clamp(excess / (self._peak + 0.23 * self._mix + 0.00015))
        self.attack = ease(self.attack, target, dt, 0.009, 0.052)

        self.tone = ease(self.tone, confidence, dt, 0.065, 0.15)
        if confidence > 0.18:
            value = clamp(log2(pitch * self._hz / 110) / 4)
            self.note = ease(self.note, value, dt, 0.06, 0.08)
        else:
            value = 0.0
        # Starting around 340 Hz, accumulate travel rather than just following
        # instantaneous loudness. A short gap holds the height, a new contour
        # restarts it. Work in octaves so the tolerance scales with pitch.
        if value > 0.41:
            if self._last_pitch and abs(log2(pitch / self._last_pitch)) > 0.2:
                self.lift_time = self._height = 0.0
            self.lift_time += dt
            self._height += dt * value * 0.6
            self._lost = 0.0
        else:
            self._lost += dt
            if self._lost > 0.105:
                self.lift_time = self._height = 0.0
        if confidence > 0.18:
            self._last_pitch = pitch
        elif self._lost > 0.105:
            self._last_pitch = 0.0
        self.lift = ease(self.lift, -expm1(-self._height), dt, 0.07, 0.26)
        return self
