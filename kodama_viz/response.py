"""Audio-rate envelopes and phase-aligned Steady trace, with optional Blood kernels."""

import ctypes as ct
import math
from pathlib import Path

import numpy as np


def library_path():
    # Keep compiled libraries out of the platform-independent wheel.
    import hashlib

    src = Path(__file__).with_name("native")
    digest = hashlib.sha256((src / "lib.blood").read_bytes()).hexdigest()[:16]
    return Path.home() / ".local/lib/kodama" / f"response-{digest}.so"


def load():
    try:
        lib = ct.CDLL(str(library_path()))
        pair = [ct.c_void_p, ct.c_size_t] * 2
        lib.kodama_spectrum.argtypes = pair + [ct.c_double] * 4
        lib.kodama_trace.argtypes = pair + [ct.c_double]
        return lib
    except (OSError, AttributeError):
        return None


native = load()


def advance(state, levels, dt):
    attack = -math.expm1(-dt / 0.038)
    release = -math.expm1(-dt / 0.18)
    edge = -math.expm1(-dt / 0.033)
    decay = math.exp(-dt / 0.13)
    values = np.ascontiguousarray(levels, dtype=np.float64)
    if native and native.kodama_spectrum(
        values.ctypes.data,
        values.size,
        state.ctypes.data,
        state.size,
        attack,
        release,
        edge,
        decay,
    ):
        return
    bands, tips, accents, previous = state[:288].reshape(4, 72)
    delta = values - bands
    bands += delta * np.where(delta > 0, attack, release)
    tips += (values - tips) * edge
    rise = np.maximum(0, values - previous)
    accents[:] = np.maximum(accents * decay, np.minimum(1, rise * 3))
    previous[:] = values
    power = values * values
    state[288:] = rise.sum(), rise[45:].sum(), power.sum(), np.arange(72) @ power


def steady_trace(previous, data, dt):
    """Align the last 15.5 ms against up to 20 ms of real audio history."""
    # 1 ms stereo box filter, sampled every eight stereo frames.
    n = 94
    samples = np.asarray(data)[-(96 + (n - 1 + 120) * 16) :]
    sums = np.cumsum(np.r_[0.0, samples], dtype=np.float64)
    signal = np.tanh((sums[96::16] - sums[:-96:16]) * (1.7 / 96))
    if previous is None:
        return tuple(signal[-n:].tolist())
    line = np.array(previous, dtype=np.float64)
    alpha = -math.expm1(-dt / 0.075)
    if native and native.kodama_trace(
        signal.ctypes.data, signal.size, line.ctypes.data, line.size, alpha
    ):
        return tuple(line.tolist())

    windows = np.lib.stride_tricks.sliding_window_view(signal, n)
    energy = np.einsum("ij,ij->i", windows, windows)
    dot = np.correlate(signal, line)
    # Reject stale windows during attacks and rests, prefer newer ties.
    valid = (energy <= 1.6 * energy[-1]) & (energy >= 0.625 * energy[-1]) & (dot > 0)
    scores = np.where(valid, dot * dot / (energy + 1e-6), 0)
    best = -1 - scores[::-1].argmax()
    if scores[best] < 0.36 * (line @ line):
        best = -1
    line += (windows[best] - line) * alpha
    return tuple(line.tolist())


def build():
    """Compile the installed Blood sources for this machine."""
    import subprocess
    import tempfile

    dest = library_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        target = Path(tmp) / "response.so"
        subprocess.run(
            [
                "blood",
                "build",
                "kodama",
                "--release",
                "--opt",
                "1",
                "--emit",
                "cdylib",
                "-o",
                str(target),
            ],
            cwd=Path(__file__).with_name("native"),
            check=True,
        )
        target.replace(dest)
    print(dest)


if __name__ == "__main__":
    build()
