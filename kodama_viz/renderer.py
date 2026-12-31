"""Optional Rust terminal renderer. Keep wheels portable and compile on request."""

import ctypes as ct
import hashlib
from functools import lru_cache
from pathlib import Path

import numpy as np

_PRISM_SIXEL = 0x104
SOURCE = Path(__file__).with_name("native") / "render.rs"


def library_path():
    digest = hashlib.sha256(
        SOURCE.read_bytes() + SOURCE.with_name("prism.rs").read_bytes()
    ).hexdigest()[:16]
    return Path.home() / ".local/lib/kodama" / f"render-{digest}.so"


def load():
    try:
        render = ct.CDLL(str(library_path())).kodama_render
        render.argtypes = [ct.c_uint32, ct.c_size_t, ct.c_size_t] + [
            ct.c_void_p,
            ct.c_size_t,
        ] * 3
        render.restype = ct.c_size_t
        return render
    except (OSError, AttributeError):
        return None


native = load()


@lru_cache(maxsize=48)
def _pack(ramps):
    return bytes(
        int(channel)
        for ramp in ramps
        for code in ramp
        for channel in code[7:-1].split(";")
    )


def _render(mode, w, h, ink, data):
    if w <= 0 or h < 2 or w * h > 1_000_000:
        return None
    # The FFI reads a flat slice of bytes for dots or doubles for bars.
    if (
        data.dtype != (np.uint8 if mode == 1 else np.float64)
        or not data.flags.c_contiguous
    ):
        return None
    palette = _pack(tuple(map(tuple, getattr(ink, "ramps", [ink]))))
    # Bound variable-size Sixel output separately. If the buffer fills,
    # fall back to complete text rows rather than a partial escape sequence.
    buf = ct.create_string_buffer(
        16384 + 100 * w * h if mode == _PRISM_SIXEL else 24 * w * h
    )
    n = native(
        mode, w, h, data.ctypes.data, data.size, palette, len(palette), buf, len(buf)
    )
    if n:
        text = buf[:n].decode()
        return text if mode == _PRISM_SIXEL else text.splitlines()
    return None


def _bar_inputs(levels, motion, reach):
    tips = motion.tips if motion else levels
    accents = motion.accents if motion else [0.0] * 72
    controls = (
        [
            motion.attack,
            motion.strike,
            motion.flash,
            motion.hat,
            motion.steady_tint,
            motion.reflection,
            reach,
        ]
        if motion
        else [0.0] * 7
    )
    return tips, accents, controls


def bars(mode, w, h, ink, levels, motion, reach, signal):
    if not native or len(levels) != 72:
        return None
    tips, accents, controls = _bar_inputs(levels, motion, reach)
    if mode == 12:
        controls.append(motion.flow if motion else 0.0)
    pan = motion.pan if motion else [0.0] * 72
    data = np.concatenate(
        (levels, tips, accents, controls, pan, signal), dtype=np.float64
    )
    return _render(mode, w, h, ink, data)


def prism_image(w, h, ink, levels, motion, trace, history, size):
    if not native or not motion or trace is None or h < 8 or w * h > 16000:
        return None
    cw, ch = size
    if not (5 <= cw <= 11 and 10 <= ch <= 25):
        return None
    # Retain the same controls as the terminal-cell path, then add six
    # earlier spectra for successively deeper layers of the reflection.
    older = list(history)[-4::-4][:6]
    older += [motion.bands] * (6 - len(older))
    tips, accents, controls = _bar_inputs(levels, motion, motion.bar_reach)
    controls.extend([cw, ch, motion.flow, motion.tension, motion.resolution])
    peaks = [
        v
        for stamp, note, height, power in motion.peaks
        for v in (motion.peak_clock - stamp, note, height, power)
    ]
    controls.extend([motion.lift, len(motion.peaks)])
    data = np.concatenate(
        (levels, tips, accents, controls, motion.pan, *older, peaks, trace),
        dtype=np.float64,
    )
    return _render(_PRISM_SIXEL, w, h, ink, data)


def dots(canvas, ink):
    if not native:
        return None
    planes = np.frombuffer(canvas.bits + canvas.light + canvas.glow, dtype=np.uint8)
    return _render(1, canvas.w, canvas.h, ink, planes)


def build():
    import subprocess
    import tempfile

    dest = library_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        target = Path(tmp) / "render.so"
        subprocess.run(
            [
                "rustc",
                "--edition",
                "2021",
                "--crate-type",
                "cdylib",
                "-O",
                str(SOURCE),
                "-o",
                str(target),
            ],
            check=True,
        )
        target.replace(dest)
    print(dest)


if __name__ == "__main__":
    build()
