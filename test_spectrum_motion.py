"""Geometry checks for beat-driven spectrum and stereo motion."""

import math
import re
import unittest

from kodama_viz import viz


class SpectrumMotionTests(unittest.TestCase):
    def setUp(self):
        self.motion = viz.Motion()
        self.levels = self.motion.tips = [0.48] * 72
        self.signal = [
            0.17 * math.sin(math.tau * (i // 2) / 80) for i in range(viz.N * 2)
        ]

    def shape(self, mode):
        rows = viz.draw(
            101,
            33,
            self.levels,
            self.signal,
            [self.levels],
            mode,
            viz.PALETTES[0],
            motion=self.motion,
        )
        return [re.sub(r"\033\[.*?m", "", line) for line in rows]

    def test_motion_changes_geometry_on_a_held_chord(self):
        for mode in (0, 2, 3, 4):
            with self.subTest(view=viz.MODES[mode]):
                self.motion.sweep = self.motion.recoil = 0.0
                neutral = self.shape(mode)
                self.motion.sweep = math.pi
                between = self.shape(mode)
                self.assertNotEqual(neutral, between)
                self.motion.recoil = 1.0
                self.assertNotEqual(between, self.shape(mode))

    def test_wake_moves_outward_and_steady_stays_quieter(self):
        def height(mode, x):
            return sum(row[x] != " " for row in self.shape(mode))

        self.motion.waves.append((0.0, 1.0))
        center = height(0, 50)
        edge = height(0, 19)
        self.assertGreater(center, height(4, 50))
        self.motion.waves[0] = (0.36, 1.0)
        self.assertLess(height(0, 50), center)
        self.assertGreater(height(0, 19), edge)

    def test_stereo_preserves_mono_axis_during_expansion(self):
        normal = self.shape(2)
        self.motion.recoil = 1.0
        expanded = self.shape(2)
        self.assertGreater(
            sum(bool(row.strip()) for row in expanded),
            sum(bool(row.strip()) for row in normal),
        )
        self.assertTrue(all(not (row[:50] + row[51:]).strip() for row in expanded))

    def test_quiet_stereo_gains_reach_without_moving_center(self):
        self.signal = [v * 0.3 for v in self.signal]
        self.motion.reference = 0.3
        loud = self.shape(2)
        self.motion.reference = 0.06
        quiet = self.shape(2)
        self.assertGreater(
            sum(bool(row.strip()) for row in quiet),
            sum(bool(row.strip()) for row in loud),
        )
        self.assertTrue(all(not (row[:50] + row[51:]).strip() for row in quiet))
