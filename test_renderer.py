"""Renderer parity and audio-driven bar expansion."""

import unittest
from unittest.mock import patch

import numpy as np

from kodama_viz import renderer, viz


class RendererTests(unittest.TestCase):
    def test_stereo_lighting_tracks_independent_notes(self):
        fft = viz.Spectrum()
        t = np.arange(viz.N) / viz.RATE
        low, high = [np.sin(2 * np.pi * hz * t) for hz in (375, 3000)]
        stereo = np.column_stack((low, high))
        for _ in range(40):
            levels = fft.analyze(stereo, viz.STEP)
        pan = fft.pan.copy()
        self.assertLess(pan[25], -0.95)
        self.assertGreater(pan[51], 0.95)
        fft.reset()
        for _ in range(40):
            mirrored = fft.analyze(stereo[:, ::-1], viz.STEP)
        np.testing.assert_allclose(fft.pan, -pan)
        self.assertEqual(levels, mirrored)
        fft.reset()
        fft.analyze(np.column_stack((low, -low)), viz.STEP)
        self.assertFalse(fft.pan.any())

    def test_stereo_lighting_preserves_glyphs_and_trace(self):
        import re

        m = viz.Motion()
        m.tips = [0.65] * 72
        for mode in (0, 3, 4, 12):

            def render(direction, mode=mode):
                m.pan = [direction] * 72
                return viz.draw(
                    89,
                    33,
                    m.tips,
                    [0.0] * 4096,
                    [],
                    mode,
                    viz.PALETTES[0],
                    (0.0,) * 94,
                    m,
                )

            left, right = render(-1), render(1)
            self.assertNotEqual(left, right)
            if mode != 3:
                self.assertEqual(left[16], right[16])

            def glyphs(rows):
                return re.sub(r"\x1b\[[0-9;]*m", "", "\n".join(rows))

            self.assertEqual(glyphs(left), glyphs(right))

    def test_steady_lowers_the_bed_without_changing_other_views(self):
        motion = viz.Motion()
        levels = [0.55] * 71 + [0.85]
        for _ in range(250):
            motion.advance(levels, viz.energy(levels), viz.STEP)
        original = motion.tips.copy()
        front, pose = motion.steady_view(levels)
        self.assertAlmostEqual(pose.tips[0], 0.39, delta=0.01)
        self.assertAlmostEqual(pose.tips[71], 0.85)
        self.assertAlmostEqual(front[0], pose.tips[0])
        self.assertEqual(original, motion.tips)
        self.assertEqual(levels, [0.55] * 71 + [0.85])

    def test_steady_expands_local_rises_without_lifting_neighbor(self):
        motion = viz.Motion()
        levels = [0.5] * 72
        for _ in range(200):
            motion.advance(levels, viz.energy(levels), viz.STEP)
        _, before = motion.steady_view(levels)
        levels[8] = 0.68
        for _ in range(10):
            motion.advance(levels, viz.energy(levels), viz.STEP)
        _, after = motion.steady_view(levels)
        self.assertGreater(after.tips[8] - before.tips[8], 0.26)
        self.assertLessEqual(after.tips[8], motion.tips[8])
        self.assertAlmostEqual(after.tips[9], before.tips[9], delta=0.005)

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
        motion._steady_floor[:] = 0.4
        motion.pan = np.linspace(-1, 1, 72).tolist()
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
