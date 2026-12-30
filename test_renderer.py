"""Renderer parity and audio-driven bar expansion."""

import unittest
from unittest.mock import patch

import numpy as np

from kodama_viz import renderer, viz


class RendererTests(unittest.TestCase):
    def test_quiet_and_loud_bars_keep_headroom_and_trace(self):
        motion = viz.Motion()
        motion.reference = 0.1
        data = [0.0] * 4096
        for mode in (0, 4):

            def render(volume, band, mode=mode):
                motion.level = volume
                motion.tips = [band] * 72
                return viz.draw(
                    80, 42, motion.tips, data, [], mode, viz.PALETTES[0], motion=motion
                )

            quiet = render(0.2, 0.5)
            loud = render(0.95, 0.5)

            def top(rows):
                return next(i for i, row in enumerate(rows) if "▓" in row)

            self.assertGreaterEqual(top(quiet) - top(loud), 6)
            self.assertLess(top(render(0.95, 0.85)), top(loud))
            self.assertEqual(render(0.95, 0), render(0.2, 0))
            self.assertEqual(quiet[21], loud[21])

    @unittest.skipUnless(renderer.native, "optional Rust renderer")
    def test_native_rows_match_fallback(self):
        rng = np.random.default_rng(42)
        motion = viz.Motion()
        levels = rng.random(72).tolist()
        motion.advance(levels, viz.energy(levels), viz.STEP)
        motion.level, motion.reference, motion.strike = 0.75, 0.1, 0.53
        data = rng.standard_normal(4096).astype("f").tolist()
        for w, h in ((41, 12), (90, 33), (170, 46)):
            for mode in (0, 4, 6, 7, 8, 9, 10, 11):
                for pal in (viz.PALETTES[0], viz.PALETTES[-1]):
                    with self.subTest(w=w, h=h, mode=mode, ink=pal[0]):
                        args = (w, h, levels, data, [], mode, pal, None, motion)
                        with patch.object(renderer, "native", None):
                            expected = viz.draw(*args)
                        with patch.object(
                            renderer, "native", wraps=renderer.native
                        ) as native:
                            actual = viz.draw(*args)
                            native.assert_called_once()
                        self.assertEqual(actual, expected)
