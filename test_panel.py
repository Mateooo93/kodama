import os
import re
import tempfile
import unittest
from unittest.mock import patch

from kodama_viz import colors, halo, saturn, settings
from kodama_viz.panel import Panel


class PanelTests(unittest.TestCase):
    def test_classic(self):
        self.assertEqual(colors.palette("halo", "classic-violet")[0], halo.INK[0])
        self.assertEqual(colors.palette("saturn", "classic-mint")[0], saturn.INK[1])
        self.assertEqual(
            colors.palette("steady", "classic-amber")[0][50], "\033[38;2;251;90;51m"
        )

    def test_navigation(self):
        menu = Panel("auto", "natural", 750, True, False)
        for key in (b"j", b"l", b"j", b"l", b"j", b"l"):
            menu.change(key)
        self.assertEqual(menu.values[1:3], ["classic-mint", 750])
        menu.change(b"s")
        self.assertEqual(menu.values[2], 0)
        self.assertIn("s reset", menu.render(36, 12))
        for w in (32, 36, 80):
            rows = re.split(r"\033\[\d+;\d+H", menu.render(w, 12))[1:]
            self.assertEqual(len(rows), 11)
            for row in rows:
                self.assertEqual(
                    len(re.sub(r"\033\[[0-9;]+m", "", row)), min(w - 2, 44)
                )

    def test_view_shortcuts(self):
        menu = Panel("auto", "natural", 0, True, False)
        for height in (12, 24):
            self.assertIn("1–9  0  -  =", menu.render(36, height))
        for key, name in zip(settings.MODE_KEYS, settings.MODES):
            menu.change(bytes([key]))
            self.assertEqual(menu.values[0], name)
        self.assertEqual(menu.original[0], "auto")

    def test_styles(self):
        menu = Panel("eclipse", "natural", 0, True, False)
        for expected, option in (
            ("Natural", "None"),
            ("Classic", "Violet"),
        ):
            display = menu.render(36, 16)
            self.assertIn(expected, display)
            self.assertIn(option, display)
            self.assertIn("Palette" if expected == "Classic" else "Tint", display)
            menu.row = 1
            menu.change(b"l")
        self.assertEqual(menu.values[1], "natural")

    def test_shortcuts(self):
        menu = Panel("eclipse", "natural", 0, True, False)
        menu.change(b"\t")
        for w, h in [(32, 11), (80, 24)]:
            view = menu.render(w, h)
            self.assertNotIn("Album", view)
            self.assertIn("Play / pause", view)
            self.assertNotIn("Play / pause", menu.render(w, h, media=False))
            rows = re.split(r"\033\[\d+;\d+H", view)[1:]
            self.assertLessEqual(len(rows), h)
            for row in rows:
                self.assertEqual(
                    len(re.sub(r"\033\[[0-9;]+m", "", row)), min(w - 2, 44)
                )
        menu.change(b"c")
        menu.change(b"f")
        self.assertEqual(menu.values[1], "violet")
        self.assertTrue(menu.values[-1])
        self.assertFalse(menu.shortcuts)

    def test_save(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(os.environ, XDG_STATE_HOME=root, XDG_CONFIG_HOME=root),
        ):
            args = settings.options([])
            menu = Panel("auto", "natural", 0, True, False)
            menu.change(b"j")
            menu.change(b"l")
            self.assertTrue(menu.save(args))
            self.assertEqual(settings.options([]).palette, "classic-violet")
            self.assertEqual(settings.options(["--palette", "mint"]).palette, "mint")
            path = settings.config_path()
            path.parent.mkdir(exist_ok=True)
            path.write_text('palette = "amber"')
            self.assertEqual(settings.options([]).palette, "amber")
