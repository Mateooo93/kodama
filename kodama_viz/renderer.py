"""Optional Rust terminal renderer. Keep wheels portable and compile on request."""

import ctypes as ct
import hashlib
from functools import lru_cache
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).with_name("native") / "render.rs"


def library_path():
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:16]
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
    # Longest cell is one truecolor escape plus a UTF-8 glyph and newline.
    buf = ct.create_string_buffer(24 * w * h)
    n = native(
        mode, w, h, data.ctypes.data, data.size, palette, len(palette), buf, len(buf)
    )
    if n:
        return buf[:n].decode().splitlines()
    return None


def bars(mode, w, h, ink, levels, motion, contrast, signal):
    if not native or len(levels) != 72:
        return None
    tips = motion.tips if motion else levels
    accents = motion.accents if motion else [0.0] * 72
    controls = (
        [
            motion.attack,
            motion.strike,
            motion.flash,
            motion.hat,
            10 * motion.sustain + 6 * motion.brightness + 5 * motion.lift,
            contrast,
        ]
        if motion
        else [0.0] * 6
    )
    data = np.concatenate((levels, tips, accents, controls, signal), dtype=np.float64)
    return _render(mode, w, h, ink, data)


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
