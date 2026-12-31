"""Renderer parity and audio-driven bar expansion."""

import unittest
from unittest.mock import patch

import numpy as np

from kodama_viz import renderer, viz


class RendererTests(unittest.TestCase):
    def test_only_a_rising_bar_gets_extra_reach(self):
        motion = viz.Motion()
        motion.reference = 0.1
        data = [0.0] * 4096
        for mode in (0, 4):

            def render(volume, accent, tip, front, mode=mode):
                motion.level, motion.emphasis = volume, accent
                motion.tips = [tip] * 72
                return viz.draw(
                    80, 42, [front] * 72, data, [], mode, viz.PALETTES[0], motion=motion
                )

            for tip, front in [(0, 0), (0.5, 0.5), (0.7, 0.3), (1, 1)]:
                self.assertEqual(render(0.1, 0, tip, front), render(1, 1, tip, front))
            normal = render(0.5, 0, 0.4, 0.95)
            accent = render(1, 1, 0.4, 0.95)

            def top(rows):
                return next(i for i, row in enumerate(rows) if "▓" in row)

            self.assertIn(top(normal) - top(accent), (1, 2))
            self.assertEqual(normal[21], accent[21])

    def test_gain_cannot_hide_a_loud_entry_or_repeat_it_on_a_plateau(self):
        m = viz.Motion()
        tone = np.repeat(np.sin(2 * np.pi * 200 * np.arange(2048) / 48000), 2)

        def advance(volume):
            m.advance([0.5] * 72, (0.5, 0.5, 0.5), 0.01, 0.4 * tone, raw=volume * tone)
            return m.emphasis

        for _ in range(100):
            advance(0.04)
        self.assertLess(advance(0.04), 0.001)
        self.assertGreater(advance(0.3), 0.9)
        for _ in range(60):
            advance(0.3)
        self.assertLess(advance(0.3), 0.001)
        for _ in range(25):
            advance(0.04)
        self.assertLess(advance(0.3), 0.001)

    def test_same_level_different_phrase_release(self):
        m = viz.Motion()
        m.lift = m.tone = 1.0
        for _ in range(80):
            m.tips = [0.2, 0.6, 0.0]
            m.bands = [0.6, 0.2, 0.0]
            m._expression(0.1, 0.01)
        self.assertGreater(m.tips[0], 0.23)
        self.assertLess(m.tips[0], 0.25)
        self.assertEqual(m.tips[1:], [0.6, 0.0])
        m.lift = 0.0
        for _ in range(400):
            m.tips = [0.2, 0.6, 0.0]
            m._expression(0.1, 0.01)
        self.assertEqual(m.tips, [0.2, 0.6, 0.0])

    @unittest.skipUnless(renderer.native, "optional Rust renderer")
    def test_native_rows_match_fallback(self):
        rng = np.random.default_rng(42)
        motion = viz.Motion()
        levels = rng.random(72).tolist()
        motion.advance(levels, viz.energy(levels), viz.STEP)
        motion.level, motion.reference, motion.strike = 0.75, 0.1, 0.53
        motion.emphasis, motion.phrase = 0.83, 0.56
        motion.tension, motion.resolution = 0.35, 0.48
        data = rng.standard_normal(4096).astype("f").tolist()
        for w, h in ((41, 12), (90, 33), (170, 46)):
            for mode in (0, 4, 6, 7, 8, 9, 10, 11, 12):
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
