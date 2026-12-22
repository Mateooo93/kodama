"""Filter the monitor stream before visual gain, traces and feature extraction."""

import array
from functools import lru_cache

import numpy as np
from scipy.signal import iirdesign, sosfilt, sosfilt_zi


@lru_cache(maxsize=1)
def _design(rate):
    # Broad transition bands limit ringing. These are engineering limits,
    # not an estimate of the listener's sound pressure level.
    sos = iirdesign((32, 17500), (20, 20000), 0.5, 100, fs=rate, output="sos")
    return sos, sosfilt_zi(sos)


class Audible:
    def __init__(self, rate, size):
        self.rate = rate
        self.sos, self.initial = _design(rate)
        self.state = None
        self.size = size
        self.raw = np.empty((0, 2), dtype=np.float32)
        self.filtered = np.zeros((size, 2), dtype=np.float32)
        self.pending = b""
        self.active = False
        self.limits = np.cos(2 * np.pi * np.array([20.05, 19999.95]) / rate)

    def push(self, chunk):
        # A pipe read may end halfway through a stereo sample.
        block = self.pending + chunk
        n = len(block) // 8 * 8
        self.pending = block[n:]
        if not n:
            return
        data = np.frombuffer(block[:n], dtype="<f4").reshape(-1, 2)
        if not np.isfinite(data).all():
            data = np.where(np.isfinite(data), data, 0.0)
        if self.state is None:
            self.state = self.initial[:, :, None] * data[0]
        filtered, self.state = sosfilt(self.sos, data, axis=0, zi=self.state)
        self.raw = np.concatenate((self.raw, data))[-self.size :]
        self.filtered = np.concatenate((self.filtered, filtered.astype("f")))[
            -self.size :
        ]
        self.active = self._audible()

    def _audible(self):
        if len(self.raw) < 8 or np.max(np.abs(self.filtered)) < 0.00008:
            return False
        # A pure tone obeys x[n-1]+x[n+1] = 2*cos(w)*x[n]. Suppress
        # out-of-band tones even during filter startup and ring-down.
        a = self.raw.astype("d")
        mid = a[1:-1]
        power = np.sum(mid * mid)
        if power < len(mid) * 2 * (0.00004**2):
            return False
        neighbors = (a[2:] + a[:-2]) * 0.5
        cosine = np.sum(mid * neighbors) / power
        outside = cosine >= self.limits[0] or cosine <= self.limits[1]
        if outside and np.sum((neighbors - cosine * mid) ** 2) < power * 1.0e-11:
            return False
        return np.mean(self.filtered**2) >= 0.00004**2

    def samples(self):
        if self.active:
            return array.array("f", self.filtered.tobytes())
        return None
