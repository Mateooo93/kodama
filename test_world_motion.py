"""The large scenes move in space, with separate cues for pulse and attack."""
import math
import unittest

from kodama_viz.canvas import Canvas
from kodama_viz.music import Motion
from kodama_viz.scenes import RENDERERS


class WorldMotionTests(unittest.TestCase):
    def test_motion_changes_geometry_without_random_redraws(self):
        for name, renderer in RENDERERS.items():
            motion = Motion()

            def geometry(renderer=renderer, motion=motion):
                canvas = Canvas(72, 22, 2)
                renderer(canvas, motion)
                return canvas.bits

            rest = geometry()
            for cue, value in (("sweep", math.pi), ("recoil", 0.9), ("lift", 0.7)):
                with self.subTest(scene=name, cue=cue):
                    setattr(motion, cue, value)
                    self.assertNotEqual(rest, geometry())
                    setattr(motion, cue, 0)
                    self.assertEqual(rest, geometry())

            with self.subTest(scene=name, cue="overlapping kicks"):
                motion.waves.extend([(0.24, 0.88), (0.08, 0.53)])
                combined = geometry()
                motion.waves.popleft()
                self.assertNotEqual(combined, geometry())
                self.assertNotEqual(rest, geometry())
