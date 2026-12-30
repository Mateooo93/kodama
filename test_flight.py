"""Beat phase and real attack responses should be visible in the geometry."""

import re
import unittest
from math import pi

from kodama_viz import halo, kinetic, saturn
from kodama_viz.music import Motion


class FlightTests(unittest.TestCase):
    def test_sweep_and_kick_independently_move_each_shape(self):
        motion = Motion()
        motion.bands = [0.46] * 72
        motion.rhythm = 1.0
        energy = (0.46,) * 3

        def shape(name):
            if name == "halo":
                rows = halo.render(80, 22, motion.bands, energy, 0, motion)
            elif name == "saturn":
                rows = saturn.render(80, 22, energy, 0, motion)
            else:
                rows = kinetic.render(name, 80, 22, motion.bands, 0, motion, 2)
            return re.sub(r"\033\[.*?m", "", "".join(rows))

        for name in ("halo", "saturn", "vortex", "phoenix"):
            with self.subTest(scene=name):
                motion.sweep = motion.recoil = 0.0
                start = shape(name)
                motion.sweep = pi
                between = shape(name)
                motion.recoil = 0.75
                hit = shape(name)
                self.assertEqual(hit, shape(name))
                self.assertNotEqual(start, between)
                self.assertNotEqual(between, hit)

    def test_saturn_camera_stays_continuous_across_clock_wrap(self):
        motion = Motion()
        motion.sweep = 7.3
        motion.rhythm = 1.0
        motion.orbit = 8 * pi
        end = saturn.camera(100, 26, 2, 0.6, motion)
        motion.orbit = 0
        start = saturn.camera(100, 26, 2, 0.6, motion)
        for right, left in zip(end, start):
            self.assertAlmostEqual(right, left)
