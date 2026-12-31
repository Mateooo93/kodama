"""Equal-level musical contrasts and the visual response to them."""

import unittest

import numpy as np

from kodama_viz import settings, viz
from kodama_viz.phrasing import Phrasing, chroma


def chord(notes, hops, amplitude=0.15):
    t = np.arange(480 * hops) / 48000
    mono = sum(np.sin(2 * np.pi * note * t) for note in notes)
    mono *= amplitude / np.sqrt(np.mean(mono**2))
    # Opposite polarity must not erase the harmony.
    return np.column_stack((mono, -mono)).astype("f")


HOME = (261.63, 329.63, 392)
AWAY = (277.18, 369.99, 415.3)


class PhrasingTests(unittest.TestCase):
    def test_equal_level_departure_and_return(self):
        motion = viz.Motion()
        data = np.concatenate([chord(HOME, 250), chord(AWAY, 180), chord(HOME, 250)])
        stream = viz.AnalysisStream()
        fft, gain = viz.Spectrum(), viz.VisualGain()
        curve = []
        for i in range(0, len(data), 480):
            for _, raw in stream.feed(data[i : i + 480].tobytes(), (i + 480) / 48000):
                audio = gain.apply(raw, 0.01)
                levels = fft.analyze(audio, 0.01)
                motion.advance(levels, viz.energy(levels), 0.01, audio, raw=raw)
                curve.append((motion.tension, motion.resolution))
        tension, release = np.array(curve).T
        self.assertLess(max(tension[100:240]), 0.12)
        self.assertGreater(max(tension[320:430]), 0.35)
        self.assertLess(max(release[:400]), 0.12)
        self.assertGreater(max(release[450:550]), 0.3)
        self.assertLess(tension[-1], 0.1)
        self.assertLess(release[-1], 0.12)

    def test_level_change_does_not_change_pitch_classes(self):
        a, b = (chroma(chord(HOME, 16, amp)) for amp in (0.01, 0.5))
        self.assertGreater(a @ b, 0.999)
        rng = np.random.default_rng(42)
        for _ in range(32):
            self.assertIsNone(chroma(rng.standard_normal((7680, 2))))

    def test_motion_needs_context_and_silence_cannot_resolve(self):
        m = viz.Motion()
        state = Phrasing()
        for notes in [HOME, AWAY]:
            for block in chord(notes, 180).reshape(-1, 960):
                state.advance(block, m, 0.01)
        self.assertGreater(state.tension, 0.25)
        before = state.resolution
        for _ in range(170):
            state.advance(None, m, 0.01)
        self.assertLessEqual(state.resolution, before)
        self.assertIsNone(state.context)
        for block in chord(AWAY, 60).reshape(-1, 960):
            state.advance(block, m, 0.01)
        self.assertLess(state.tension, 0.05)

    def test_auto_holds_a_resolution_but_a_true_drop_can_cut(self):
        m = viz.Motion()
        director = viz.Director(settings.MODES.index("steady"))
        m.intensity = 0.7
        m.resolution = 0.6
        for _ in range(300):
            director.advance(m, (0.55, 0.55, 0.55), 0.01)
        self.assertEqual(settings.MODES[director.mode], "steady")
        m.drop = 0.95
        director.advance(m, (0.9, 0.55, 0.55), 0.01)
        self.assertEqual(settings.MODES[director.mode], "rush")

    def test_steady_color_follows_phrase_without_amplifying_held_notes(self):
        m = viz.Motion()
        m.tips = [0.55] * 72

        def frame():
            return viz.draw(
                80, 32, m.tips, [0.0] * 4096, [], 4, viz.PALETTES[0], motion=m
            )

        base = frame()
        m.tension = 0.8
        raised = frame()
        m.tension, m.resolution = 0, 0.8
        settled = frame()
        self.assertNotEqual(base[:16], raised[:16])
        self.assertNotEqual(base[17:], settled[17:])
        self.assertEqual(base[16], settled[16])
        self.assertEqual(base[16], raised[16])
        for rows in (raised, settled):
            self.assertEqual(
                [row.count("▓") for row in rows], [row.count("▓") for row in base]
            )
