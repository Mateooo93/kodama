"""Geometry and response checks for the two kinetic views."""

import math
import unittest
from itertools import pairwise

from kodama_viz import kinetic
from kodama_viz.canvas import Canvas
from kodama_viz.music import Motion


class KineticTests(unittest.TestCase):
    def test_batched_dots_match_individual_dots(self):
        points = [
            (-1, 0, 60),
            (0, 0, 86),
            (0, 0, 32),
            (1, 1, 12),
            (2.5, 3.75, 120),
            (5, 9, 65.8),
            (6, 9, 2),
            (4, 10, 4),
        ]
        scalar, batch = Canvas(3, 2, 2.5), Canvas(3, 2, 2.5)
        for point in points:
            scalar.dot(*point)
        batch.dots(*zip(*points))
        self.assertEqual(batch.bits, scalar.bits)
        self.assertEqual(batch.light, scalar.light)

    def test_sustained_ascent(self):
        motion = Motion()
        motion.tone = 1.0
        motion.note = 0.75
        heights = []
        for i in range(1, 13):
            motion.flow = i * 0.39
            motion.lift = 1 - math.exp(-0.45 * i / 2)
            heights.append(kinetic.focus(motion)[1])
        self.assertTrue(all(b < a for a, b in pairwise(heights)))
        self.assertGreater(heights[0] - heights[-1], 0.3)

    def test_wrap_and_repeat(self):
        motion = Motion()
        motion.flow = 2.67
        motion.tone = 0.9
        motion.note = 0.6
        a, b = Canvas(91, 29, 2), Canvas(91, 29, 2)
        kinetic.vortex(a, motion)
        motion.phase = math.tau
        kinetic.vortex(b, motion)
        self.assertEqual(a.bits, b.bits)
        self.assertEqual(a.light, b.light)

    def test_separate_sound_cues(self):
        def render(draw, motion):
            c = Canvas(96, 27, 2.0)
            draw(c, motion)
            return c.bits

        for scene in (kinetic.vortex, kinetic.phoenix):
            motion = Motion()
            motion.flow = 1.7
            motion.tone = 0.8
            base = render(scene, motion)
            for cue in ("strike", "note", "lift"):
                with self.subTest(scene=scene.__name__, cue=cue):
                    setattr(motion, cue, 0.9)
                    self.assertNotEqual(base, render(scene, motion))
                    setattr(motion, cue, 0.0)
            motion.waves.extend([(0.36, 0.8), (0.13, 0.6)])
            both = render(scene, motion)
            motion.waves.popleft()
            self.assertNotEqual(both, render(scene, motion))
            self.assertNotEqual(base, render(scene, motion))
