"""Causal estimates of tension and release, independent of the beat clock."""

from collections import deque
from math import exp, expm1

import numpy as np
from scipy.fft import rfft

from .music import clamp, ease

# 16 stereo hops at 48 kHz. Keep this slower tonal analysis off the
# transient path. The most recent hop still drives the percussion directly.
_HOPS = 16
_WINDOW = np.hanning(_HOPS * 480).astype("f")[:, None]
_BIN_HZ = 48000 / len(_WINDOW)


def chroma(samples):
    """Fold prominent, interpolated spectral peaks into 12 pitch classes."""
    transform = rfft(samples * _WINDOW, axis=0)
    power = (transform.real**2 + transform.imag**2).sum(axis=1)
    lo, hi = 20, 320  # 125–2000 Hz
    band = power[lo:hi]
    floor = max(0.02 * band.max(), 10 * np.median(band))
    peaks = (
        np.flatnonzero(
            (band > power[lo - 1 : hi - 1])
            & (band >= power[lo + 1 : hi + 1])
            & (band > floor)
        )
        + lo
    )
    if not len(peaks):
        return None
    # Diffuse percussion should not establish a tonal centre.
    if power[peaks].sum() < 0.38 * band.sum():
        return None
    a, b, c = np.log(power[peaks + np.array([[-1], [0], [1]])] + 1e-20)
    hz = (peaks + 0.5 * (a - c) / (a - 2 * b + c - 1e-9)) * _BIN_HZ
    notes = 12 * np.log2(hz / 440)
    index = np.floor(notes).astype(int)
    part = notes - index
    weight = np.sqrt(power[peaks])
    profile = np.bincount(index % 12, weight * (1 - part), minlength=12)
    profile += np.bincount((index + 1) % 12, weight * part, minlength=12)
    return profile / np.linalg.norm(profile)


class Phrasing:
    """Compare the active sonority and articulation with their recent context."""

    def __init__(self):
        self.audio = deque(maxlen=_HOPS)
        self.context = None
        self.age = self.quiet = self.elapsed = self.voiced = 0.0
        self.departure = self.rise = self.activity = 0.0
        self.register = self.pace = None
        self.tension = self.resolution = self.crest = 0.0

    def _harmony(self, dt):
        profile = chroma(np.concatenate(self.audio))
        if profile is None:
            self.departure *= exp(-dt / 0.3)
            return
        if self.context is None:
            self.context = profile
        concentration = float(np.linalg.norm(self.context))
        similarity = float(profile @ self.context) / max(1e-9, concentration)
        # A stable history makes a departure more meaningful. Avoid locking
        # onto the first note forever when the harmony really changes.
        contrast = clamp((0.93 - similarity) / 0.82)
        certainty = clamp((concentration - 0.32) / 0.5)
        self.departure = contrast * certainty * clamp(self.age / 1.4)
        self.context += (profile - self.context) * -expm1(-dt / 6.0)
        self.age += dt

    def advance(self, source, m, dt):
        if source is None:
            self.quiet += dt
            self.audio.clear()
            self.elapsed = 0.0
            # A breath may separate an unresolved chord from its answer.
            # Silence alone should never produce a resolution.
            self.crest *= exp(-dt / 0.55)
            self.voiced = 0.0
            self.rise *= exp(-dt / 0.46)
            self.activity *= exp(-dt / 0.45)
            if self.quiet > 1.2:
                self.context = self.register = self.pace = None
                self.age = self.crest = self.departure = 0.0
                self.tension = self.resolution = self.rise = self.activity = 0.0
            self.tension *= exp(-dt / 0.55)
            self.resolution *= exp(-dt / 0.35)
            return
        self.quiet = 0.0
        # Copy only new stereo samples, not the overlapping FFT windows.
        self.audio.append(np.asarray(source[-960:], dtype="f").reshape(-1, 2).copy())
        self.elapsed += dt
        if self.elapsed >= 0.05 and len(self.audio) == _HOPS:
            self._harmony(self.elapsed)
            self.elapsed = 0.0

        # A line climbing above its recent register matters more than a
        # high but stationary note. Ignore uncertain pitch between notes.
        confidence = clamp((m.tone - 0.25) / 0.55)
        rise = 0.0
        if confidence:
            self.voiced += dt
            if self.register is None or self.voiced < 0.25:
                self.register = m.note
            rise = confidence * clamp((m.note - self.register - 0.025) * 5)
            self.register = ease(self.register, m.note, dt * confidence, 2.4, 1.2)
        self.rise = ease(self.rise, rise, dt, 0.2, 0.46)
        if self.pace is None:
            self.pace = m.density
        self.pace = ease(self.pace, m.density, dt, 3.8, 1.8)
        activity = clamp((m.density - self.pace - 0.04) * 3.2)
        self.activity = ease(self.activity, activity, dt, 0.30, 0.45)

        # Combine independent evidence. One volume spike cannot by itself
        # generate a climax. Resolve only after a sustained departure.
        target = clamp(
            0.52 * self.departure
            + 0.36 * self.rise
            + 0.30 * self.activity
            + 0.26 * m.build
            + 0.15 * self.rise * self.departure
        )
        self.tension = ease(self.tension, target, dt, 0.39, 0.32)
        # Spend the stored contrast as the phrase settles, so one cadence
        # cannot repeatedly fire on each following quiet note.
        self.crest = max(self.tension, self.crest * exp(-dt / 5))
        release = clamp((self.crest - self.tension - 0.06) * 4.8)
        self.crest -= min(self.crest, dt * release * 0.52)
        self.resolution = ease(self.resolution, release, dt, 0.14, 0.50)
