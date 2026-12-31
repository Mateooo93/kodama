"""Read Soloist's local playback clock and remember section dynamics on replay."""

import json
import os
import shutil
import time
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile


@dataclass(frozen=True)
class Snapshot:
    key: str
    track: tuple
    observed: float
    speed: float
    command: tuple

    def position(self, now):
        elapsed = (now - self.observed) * self.speed
        return min(self.track[5], max(0, self.track[4] + round(1000 * elapsed)))

    def discontinuity(self, previous):
        return previous is not None and (
            self.key != previous.key
            or abs(self.track[4] - previous.position(self.observed)) > 850
        )


def parse(raw, command, now):
    try:
        d = json.loads(raw)
        if not d["is_active"] or d["status"] not in ("playing", "paused"):
            return None
        item = d["item"]
        meta = item["decorations"]
        title = meta["identity"]["name"]
        artists = ", ".join(
            entry["entity"]["decorations"]["identity"]["name"]
            for entry in meta.get("creators", [])
        )
        duration = int(meta["playback"]["duration_ms"])
        if duration <= 0 or not item["uri"] or not isinstance(title, str):
            return None
        pos = d["position"]
        speed = float(pos["speed"]) if d["status"] == "playing" else 0.0
        if not 0 <= speed <= 4:
            return None
        age = time.time() * 1000 - int(pos.get("timestamp_ms", 0))
        ms = int(pos["position_ms"]) + (round(speed * age) if 0 < age < 1000 else 0)
        track = (
            d["status"].title(),
            title,
            artists,
            "",
            max(0, min(ms, duration)),
            duration,
        )
        key = sha256(f"{item['uri']}/{duration}".encode()).hexdigest()
        return Snapshot(key, track, now, speed, command)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return None


def endpoint(pid):
    """Match the running audio client's PID, never launch a new player."""
    if not str(pid).isdecimal():
        return None
    state = (
        Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        / "spotifast/soloist"
    )
    standard = (
        Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        / "soloist"
    )
    try:
        proc = Path("/proc") / str(pid)
        exe = (proc / "exe").resolve(strict=True)
        if proc.stat().st_uid != os.getuid() or exe.name != "soloist":
            return None
        installed = shutil.which("soloist")
        if not exe.is_relative_to((state / "builds").resolve()) and (
            not installed or exe != Path(installed).resolve()
        ):
            return None
    except OSError:
        return None
    for root in [standard, *(state / "accounts").glob("*")]:
        try:
            if (root / "soloist.pid").read_text().strip() != str(pid):
                continue
            if (root / "ws.addr").read_text().strip() not in (
                "127.0.0.1",
                "::1",
                "localhost",
            ):
                continue
            return str(exe), "ctl", "-D", str(root)
        except OSError:
            continue
    return None


def current(stream, query):
    command = endpoint(stream["properties"].get("application.process.id"))
    if command:
        raw = query(*command[:2], "now", "--json", *command[2:])
        return parse(raw, command, time.monotonic())
    return None


class SongMap:
    """One bounded energy summary per half-second of observed music.

    Future bins exist only when that part has actually been played. No samples,
    artist names, track titles or URIs are written to the cache.
    """

    def __init__(self, key):
        root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        self.key = key
        self.path = root / "kodama" / "phrases" / (key + ".json")
        self.reference = {}
        self.index = None
        self.total = self.count = 0
        self.dirty = False
        try:
            if self.path.stat().st_size < 512000:
                entries = json.loads(self.path.read_text())
                self.reference = {
                    int(k): v
                    for k, v in entries.items()
                    if isinstance(v, (float, int)) and 0 <= v <= 1
                }
        except (OSError, ValueError, AttributeError, RecursionError):
            pass
        # Freeze the earlier listen. Do not compare today's partial intro
        # with yesterday's chorus as if their levels came from the same run.
        self.bins = self.reference.copy()
        values = sorted(self.reference.values())
        self.center = self.span = None
        if len(values) >= 40:
            low, high = values[len(values) // 10], values[9 * len(values) // 10]
            self.center = (low + high) * 0.5
            self.span = max(0.18, high - low)

    def _commit(self):
        if self.index is not None and self.count >= 20:
            self.bins[self.index] = round(self.total / self.count, 4)
            self.dirty = True
        self.total = self.count = 0

    def observe(self, ms, m):
        index = ms // 500
        if index != self.index:
            self._commit()
            self.index = index
        self.count += 1
        self.total += min(
            1.0, 0.52 * m.drive + 0.24 * m.density + 0.14 * m.sustain + 0.10 * m.impact
        )
        # Compare adjacent passages, never bridge a gap left by a seek.
        if not all(i in self.reference for i in range(index - 2, index + 4)):
            return 0.0

        def forecast(i):
            before = (self.reference[i - 2] + self.reference[i - 1]) * 0.5
            after = (self.reference[i + 1] + self.reference[i + 2]) * 0.5
            change = 5 * (after - before)
            # Contrast held passages against the whole recording, including
            # quiet songs whose loudest section never reaches full scale.
            if self.span:
                section = (before + self.reference[i] + after) / 3
                change += 0.58 * (section - self.center) / self.span
            return max(-1.0, min(1.0, change))

        t = (ms % 500) / 500
        return forecast(index) * (1 - t) + forecast(index + 1) * t

    def save(self):
        self._commit()
        if not self.dirty:
            return
        temp = None
        try:
            self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            with NamedTemporaryFile("w", dir=self.path.parent, delete=False) as f:
                temp = Path(f.name)
                json.dump(self.bins, f, separators=(",", ":"))
            os.replace(temp, self.path)
            self.dirty = False
        except OSError:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass
