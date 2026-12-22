"""Keyboard settings overlay with live preview and per-profile preferences."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import colors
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


STYLES = ("Natural", "Classic", "Album")
TINTS = ("natural", "violet", "mint", "amber")


def style(lens, album):
    if lens.startswith("classic-"):
        return "Classic"
    return "Album" if album else "Natural"


def next_color(lens, direction=1):
    if lens.startswith("classic-"):
        choices = tuple("classic-" + name for name in TINTS[1:])
    else:
        choices = TINTS
    return choices[(choices.index(lens) + direction) % len(choices)]


class Panel:
    def __init__(self, *values):
        self.original = values
        self.values = list(values)
        self.row = 0
        self.error = False
        self.lenses = {
            "Natural": "natural",
            "Album": "natural",
            "Classic": "classic-violet",
        }
        self.lenses[style(*values[1:3])] = values[1]

    def change(self, key):
        if key in (b"k", b"j", b"\t"):
            self.row = (self.row + (-1 if key == b"k" else 1)) % len(FIELDS)
        elif key in (b"h", b"l", b" "):
            direction = -1 if key == b"h" else 1
            if self.row in (1, 2):
                current = style(*self.values[1:3])
                if self.row == 1:
                    current = STYLES[(STYLES.index(current) + direction) % len(STYLES)]
                else:
                    self.lenses[current] = next_color(self.values[1], direction)
                self.values[1:3] = [self.lenses[current], current == "Album"]
                return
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

    def render(self, w, h, scene=None, cover=None):
        if w < 32 or h < 11:
            return "\033[1;1H\033[0mResize or Esc to cancel\033[K"
        width = min(44, w - 2)
        detail = h >= 13
        top = max(1, (h - (13 if detail else 11)) // 2 + 1)
        lens = self.values[1]
        source = style(lens, self.values[2])
        classic = source == "Classic"
        shade = lens.removeprefix("classic-").title() if lens != "natural" else "None"
        hint = {
            "Natural": "Each view has its own colors",
            "Classic": "Original color palettes",
            "Album": "Colors from the cover" if cover else "No cover · using Natural",
        }[source]
        if self.row == 2:
            hint = (
                "Pick an original palette" if classic else "Tint adds a wash of color"
            )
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
            if i == 1:
                label, value = "Color style", source
            if i == 2:
                label, value = ("Palette" if classic else "Tint"), shade
            active = i == self.row
            highlight = "\033[48;2;56;43;93m" + accent if active else text
            row = ("› " if active else " ") + label
            lines.append(
                accent
                + "│"
                + highlight
                + row.ljust(width - 3 - len(value))
                + value
                + " "
                + base
                + accent
                + "│"
            )
            if i == 2 and detail:
                name = scene or ("dusk" if self.values[0] == "auto" else self.values[0])
                art = colors.cover_colors(cover) if source == "Album" else ()
                ink = colors.palette(name, lens, art)[0]
                size = width - 4
                strip = "".join(
                    ink[round(12 + 84 * j / (size - 1))] + "━" for j in range(size)
                )
                lines.append(accent + "│ " + strip + accent + " │")
                lines.append(
                    accent + "│" + text + hint.center(width - 2) + accent + "│"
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
