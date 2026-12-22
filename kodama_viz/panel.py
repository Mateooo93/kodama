"""Keyboard settings overlay with live preview and per-profile preferences."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .settings import CHOICES, PALETTES

FIELDS = ("mode", "palette", "album_colors", "offset", "controls", "cinematic")
LABELS = (
    "Visualization",
    "Colors",
    "Album colors",
    "Sync offset",
    "Controls",
    "Cinema",
)
OPTIONS = (CHOICES, PALETTES, (False, True), None, (False, True), (False, True))


def restore(args, defaults):
    args.preferences = args.state_path.with_name(
        args.state_path.name.replace("last-mode", "preferences")
    )
    args.defaults = defaults.copy()
    args.saved = {}
    try:
        stored = json.loads(args.preferences.read_text())
    except (OSError, ValueError):
        return
    if not isinstance(stored, dict):
        return
    for key, choices in zip(FIELDS[1:], OPTIONS[1:]):
        pair = stored.get(key)
        if not isinstance(pair, list) or len(pair) != 2:
            continue
        base, value = pair
        if base != defaults[key] or type(value) is not type(defaults[key]):
            continue
        if value not in choices if choices else not -750 <= value <= 750:
            continue
        args.saved[key] = pair
        if getattr(args, key) is None:
            setattr(args, key, value)


class Panel:
    def __init__(self, *values):
        self.original = values
        self.values = list(values)
        self.row = 0
        self.error = False

    def change(self, key):
        if key in (b"k", b"j", b"\t"):
            self.row = (self.row + (-1 if key == b"k" else 1)) % len(FIELDS)
        elif self.row == 2 and self.values[1].startswith("classic-"):
            return
        elif key in (b"h", b"l", b" "):
            direction = -1 if key == b"h" else 1
            choices = OPTIONS[self.row]
            old = self.values[self.row]
            self.values[self.row] = (
                choices[(choices.index(old) + direction) % len(choices)]
                if choices
                else max(-750, min(750, old + 10 * direction))
            )

    def save(self, args):
        changes = dict(args.saved)
        for key, before, after in zip(FIELDS[1:], self.original[1:], self.values[1:]):
            if before != after:
                changes[key] = [args.defaults[key], after]
        if changes != args.saved:
            path = args.preferences
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(
                    dir=path.parent, mode="w", delete=False
                ) as temp:
                    temp.write(json.dumps(changes))
                try:
                    os.replace(temp.name, path)
                finally:
                    Path(temp.name).unlink(missing_ok=True)
            except OSError:
                self.error = True
                return False
            args.saved = changes
        return True

    def render(self, w, h):
        if w < 32 or h < 11:
            return "\033[1;1H\033[0mResize or Esc to cancel\033[K"
        width = min(44, w - 2)
        top = max(1, (h - 11) // 2 + 1)
        left = (w - width) // 2 + 1
        accent = "\033[38;2;122;233;221m"
        base = "\033[48;2;19;18;39m"
        text = "\033[38;2;218;211;246m"
        lines = [
            accent + "╭" + "─" * (width - 2) + "╮",
            accent + "│" + "  KODAMA   /   SETTINGS".ljust(width - 2) + "│",
        ]
        for i, (label, value) in enumerate(zip(LABELS, self.values)):
            if i == 3:
                value = f"{value:+d} ms"
            elif isinstance(value, bool):
                value = "On" if value else "Off"
            else:
                value = value.replace("-", " ").title()
            if i == 2 and self.values[1].startswith("classic-"):
                value = "Fixed"
            active = i == self.row
            style = "\033[48;2;56;43;93m" + accent if active else text
            row = ("› " if active else " ") + label
            lines.append(
                accent
                + "│"
                + style
                + row.ljust(width - 3 - len(value))
                + value
                + " "
                + base
                + accent
                + "│"
            )
        lines.extend(
            [
                accent
                + "│"
                + text
                + " ↑↓ select   ←→ change".ljust(width - 2)
                + accent
                + "│",
                "│"
                + (
                    " Save failed · Esc cancel"
                    if self.error
                    else " Enter save   Esc cancel"
                ).ljust(width - 2)
                + "│",
                "╰" + "─" * (width - 2) + "╯",
            ]
        )
        return "".join(
            f"\033[{top + i};{left}H" + base + line + "\033[0m"
            for i, line in enumerate(lines)
        )
