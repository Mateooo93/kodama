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
        menu = Panel("auto", "natural", False, 750, True, False)
        for key in (b"j", b"l", b"j", b"l", b"j", b"l"):
            menu.change(key)
        self.assertEqual(menu.values[1:4], ["classic-mint", False, 750])
        for w in (32, 36, 80):
            rows = re.split(r"\033\[\d+;\d+H", menu.render(w, 12))[1:]
            self.assertEqual(len(rows), 11)
            for row in rows:
                self.assertEqual(
                    len(re.sub(r"\033\[[0-9;]+m", "", row)), min(w - 2, 44)
                )

    def test_styles(self):
        menu = Panel("eclipse", "natural", False, 0, True, False)
        for expected, option in (
            ("Natural", "None"),
            ("Classic", "Violet"),
            ("Album", "None"),
        ):
            display = menu.render(36, 16)
            self.assertIn(expected, display)
            self.assertIn(option, display)
            self.assertIn("Palette" if expected == "Classic" else "Tint", display)
            menu.row = 1
            menu.change(b"l")
        self.assertEqual(menu.values[1:3], ["natural", False])

    def test_save(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(os.environ, XDG_STATE_HOME=root, XDG_CONFIG_HOME=root),
        ):
            args = settings.options([])
            menu = Panel("auto", "natural", False, 0, True, False)
            menu.change(b"j")
            menu.change(b"l")
            self.assertTrue(menu.save(args))
            self.assertEqual(settings.options([]).palette, "classic-violet")
            self.assertEqual(settings.options(["--palette", "mint"]).palette, "mint")
            path = settings.config_path()
            path.parent.mkdir(exist_ok=True)
            path.write_text('palette = "amber"')
            self.assertEqual(settings.options([]).palette, "amber")
