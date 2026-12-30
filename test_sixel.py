"""Small-cell terminal rendering checks."""

import os
import unittest
from unittest.mock import patch

from kodama_viz import playback, sixel, viz


class DotTests(unittest.TestCase):
    def test_small_dots_stay_inside_each_cell(self):
        for offset in range(6):
            for bit in range(8):
                size = 0
                for band, pixels in sixel._stamp(1 << bit, 7, 17, offset):
                    self.assertEqual(len(pixels), 7)
                    for ch in pixels:
                        for shift in range(6):
                            if (ord(ch) - 63) & (1 << shift):
                                self.assertIn(band * 6 + shift - offset, range(17))
                                size += 1
                self.assertEqual(size, 4)

    def test_encode_uses_transparency_and_correct_color(self):
        self.assertEqual(sixel.encode(["  "], 7, 17), "")
        self.assertEqual(sixel.encode(["Text"], 7, 17), "")
        red = "\033[38;2;255;0;0m⠁"
        image = sixel.encode([red + "  " + red], 7, 17)
        self.assertIn('P7;1q"1;1;28;17#0;2;100;0;0', image)
        self.assertIn("!14?", image)
        full = sixel.encode([red] * 3, 7, 17, fullscreen=True)
        self.assertIn('P7;1q"1;1;7;48#0', full)
        self.assertTrue(image.endswith("\033\\"))

    def test_plain_fallback_and_switches(self):
        with patch.dict(os.environ, {"TMUX": "1"}, clear=True):
            self.assertFalse(sixel.enabled())
        with patch.dict(os.environ, {"KODAMA_SIXEL": "0"}):
            self.assertFalse(sixel.enabled())
        with patch.dict(os.environ, {"KODAMA_SIXEL": "1"}):
            self.assertTrue(sixel.enabled())

    @patch.object(viz.os, "get_terminal_size", return_value=(93, 41))
    def test_only_the_braille_body_changes(self, _):
        player = playback.Player("desktop", "none")
        args = (
            player,
            ([0.4] * 72, [0.0] * 4096),
            [],
            6,
            0,
            0,
            0,
            None,
            viz.Motion(),
            True,
        )
        with patch.object(viz, "cell_size", return_value=(7, 17)):
            plain = viz.screen(*args)
            rich = viz.screen(*args, graphics=True)
            self.assertIn("VORTEX", rich)
            self.assertIn("hide controls", rich)
            self.assertIn("\033[5;3H\033P", rich)
            self.assertNotIn("\033P", plain)
            self.assertTrue(
                viz.screen(*args, cinematic=True, graphics=True).startswith(
                    "\033[2J\033[H\033P"
                )
            )
        with patch.object(viz, "cell_size", return_value=None):
            self.assertEqual(viz.screen(*args), viz.screen(*args, graphics=True))
