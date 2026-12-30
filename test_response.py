"""Presentation timing, phase lock and native kernel equivalence."""

import unittest
from unittest.mock import patch

import numpy as np

from kodama_viz import response, viz
from kodama_viz.music import Motion, Presentation


class ResponseTests(unittest.TestCase):
    def test_steady_preserves_held_notes_and_releases(self):
        for hz in (55, 110, 440, 523.25):
            with self.subTest(hz=hz):
                trace = None
                frames = []
                samples = np.repeat(
                    0.42 * np.sin(2 * np.pi * hz * np.arange(48000) / 48000), 2
                )
                for end in range(4096, len(samples), 960):
                    trace = response.steady_trace(
                        trace, samples[end - 4096 : end], 0.01
                    )
                    frames.append(trace)
                self.assertGreater(np.std(frames[-1]), 0.2)
                self.assertLess(np.std(np.diff(frames[30:], axis=0)), 0.005)
                for _ in range(40):
                    trace = response.steady_trace(trace, np.zeros(4096), 0.01)
                self.assertLess(max(map(abs, trace)), 0.005)

    def test_irregular_hops_preserve_constant_velocity_and_hits(self):
        m, view = Motion(), Presentation()
        m.phase = np.pi * 2 - 0.025
        values = []
        for tick in range(1, 61):
            now = tick / 60
            while m.flow + 0.01 <= now + 1e-10:
                view.capture(m, m.flow + 0.01)
                m.flow += 0.01
                m.phase = (m.phase + 0.01) % (2 * np.pi)
            m.attack = 0.91
            frame = view.frame(m, now, 0.01)
            self.assertEqual(frame.attack, 0.91)
            self.assertAlmostEqual(np.sin(frame.phase), np.sin(frame.flow - 0.025))
            values.append(frame.flow)
        np.testing.assert_allclose(np.diff(values), 1 / 60)

    def test_narrow_bar_views_retain_every_band(self):
        for mode in (0, 4):
            for band in range(72):
                levels = [0.0] * 72
                levels[band] = 1.0
                rows = viz.draw(40, 24, levels, [0.0] * 4096, [], mode, viz.PALETTES[0])
                self.assertIn("▓", rows[1], (mode, band))

    @unittest.skipUnless(response.native, "optional Blood library")
    def test_blood_matches_fallback(self):
        rng = np.random.default_rng(42)
        old = None
        a, b = np.zeros(292), np.zeros(292)
        for _ in range(100):
            data = rng.standard_normal(4096)
            levels = rng.random(72)
            response.advance(a, levels, 0.01)
            line = response.steady_trace(old, data, 0.01)
            with patch.object(response, "native", None):
                response.advance(b, levels, 0.01)
                expected = response.steady_trace(old, data, 0.01)
            np.testing.assert_allclose(line, expected, atol=1e-12)
            np.testing.assert_allclose(a, b, atol=1e-12)
            old = line
