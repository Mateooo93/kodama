"""Steady's high-resolution renderer and pitch-local peak events."""

import unittest
from unittest.mock import patch

from kodama_viz import playback, renderer, viz


class SteadyTests(unittest.TestCase):
    def test_only_new_crests_emit_and_expire_on_audio_time(self):
        motion = viz.Motion()
        previous = [0.0] * 72
        for height in (0.1, 0.3, 0.5, 0.5, 0.45):
            motion.tips = [0.0] * 72
            motion.tips[28] = height
            motion._steady_peaks(previous, 0.01)
            previous = motion.tips
        self.assertEqual(len(motion.peaks), 1)
        self.assertEqual(motion.peaks[0][1:3], (28, 0.5))
        for _ in range(90):
            motion._steady_peaks(previous, 0.01)
        self.assertFalse(motion.peaks)

    def setUp(self):
        self.m = viz.Motion()
        self.m.tips = [0.55] * 72
        self.args = (
            playback.Player("desktop", "none"),
            (self.m.tips, [0.0] * 4096),
            [self.m.tips] * 24,
            4,
            0,
            0,
            0,
            (0.0,) * 94,
            self.m,
            True,
        )

    @patch.object(viz.os, "get_terminal_size", return_value=(93, 41))
    @patch.object(viz, "cell_size", return_value=(7, 17))
    def test_missing_native_renderer_uses_text(self, *_):
        with patch.object(renderer, "native", None):
            self.assertEqual(
                viz.screen(*self.args, graphics=True), viz.screen(*self.args)
            )

    @unittest.skipUnless(renderer.native, "optional Rust renderer")
    @patch.object(viz.os, "get_terminal_size", return_value=(93, 41))
    def test_sixel_body_fits_and_leaves_controls(self, _):
        for cw, ch in [(5, 10), (7, 17), (11, 25)]:
            with patch.object(viz, "cell_size", return_value=(cw, ch)):
                frame = viz.screen(*self.args, graphics=True)
                self.assertIn("hide controls", frame)
                self.assertIn(
                    f'\033[5;3H\033P7;1q"1;1;{89 * cw};{33 * ch // 6 * 6}#', frame
                )
                full = viz.screen(*self.args, graphics=True, cinematic=True)
                self.assertIn(
                    f'\033[H\033P7;1q"1;1;{93 * cw};{41 * ch // 6 * 6}#', full
                )
                self.assertTrue(full.endswith("\033\\"))
        with patch.object(viz, "cell_size", return_value=(4, 9)):
            self.assertNotIn("\033P", viz.screen(*self.args, graphics=True))

    @unittest.skipUnless(renderer.native, "optional Rust renderer")
    def test_reflection_has_memory_but_skyline_is_live(self):
        def draw(history):
            return renderer.steady_image(
                80,
                30,
                viz.PALETTES[0],
                self.m.tips,
                self.m,
                (0.0,) * 94,
                history,
                (7, 16),
            )

        now = draw([self.m.tips] * 24)
        then = draw([[0.0] * 72] * 23 + [self.m.tips])
        self.assertEqual(now, draw([self.m.tips] * 24))
        self.assertNotEqual(now, then)
        # Compare all six-pixel strips above the center, including the
        # gradient and pixel-precise cap. A hyphen advances one strip.
        self.assertEqual(now.split("-")[:40], then.split("-")[:40])
