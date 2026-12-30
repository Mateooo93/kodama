"""Integration with irregular capture reads and a slower display."""

import unittest
from importlib.util import find_spec

from kodama_viz import viz
from kodama_viz.kinetic import focus


@unittest.skipUnless(find_spec("scipy"), "requires scipy")
class StreamTests(unittest.TestCase):
    def test_fragmented_kicks_and_climbing_note(self):
        import numpy as np

        t = np.arange(3 * viz.RATE) / viz.RATE
        beat = t % 0.14
        wave = np.sin(2 * np.pi * 90 * beat) * np.exp(-beat / 0.035)
        wave += 0.6 * np.sin(2 * np.pi * 45 * t) + np.sin(2 * np.pi * 880 * t)
        pcm = np.column_stack((wave, -wave)).astype("<f4").tobytes()
        stream, motion = viz.AnalysisStream(), viz.Motion()
        fft, gain = viz.Spectrum(), viz.VisualGain()
        hits, heights, stamps = [], [], []
        # Split stereo samples across reads. Each redraw spans 3–4 hops.
        for start in range(0, len(pcm), 12913):
            end = min(start + 12913, len(pcm))
            for stamp, raw in stream.feed(pcm[start:end], end / (8 * viz.RATE)):
                data = gain.apply(raw, viz.STEP)
                levels = fft.analyze(data, viz.STEP)
                motion.advance(levels, viz.energy(levels), viz.STEP, data, raw=raw)
                stamps.append(stamp)
                if motion.age == 0:
                    hits.append(stamp)
                if len(stamps) % 50 == 0:
                    heights.append(focus(motion)[1])
        np.testing.assert_allclose(stamps, np.arange(1, 301) * viz.STEP)
        np.testing.assert_allclose(hits, np.arange(0, 3, 0.14), atol=0.04)
        self.assertTrue(np.all(np.diff(heights) < 0), heights)

    def test_motion_speed_peaks_near_the_sound_after_lock(self):
        import numpy as np

        for bpm in (90, 150):
            with self.subTest(bpm=bpm):
                period = 60 / bpm
                seconds = np.arange(round(14 * period * viz.RATE)) / viz.RATE
                beat = seconds % period
                wave = 0.34 * np.sin(2 * np.pi * 90 * beat) * np.exp(-beat / 0.035)
                wave += 0.16 * np.sin(2 * np.pi * 440 * seconds) + 0.06 * np.sin(
                    2 * np.pi * 45 * seconds
                )
                stereo = np.column_stack((wave, wave)).astype("<f4")
                motion, stream = viz.Motion(), viz.AnalysisStream()
                fft, gain = viz.Spectrum(), viz.VisualGain()
                positions = []
                for start in range(0, len(stereo), viz.HOP):
                    chunk = stereo[start : start + viz.HOP]
                    for _, raw in stream.feed(
                        chunk.tobytes(), (start + len(chunk)) / viz.RATE
                    ):
                        data = gain.apply(raw, viz.STEP)
                        levels = fft.analyze(data, viz.STEP)
                        motion.advance(
                            levels, viz.energy(levels), viz.STEP, data, raw=raw
                        )
                        positions.append(motion.sweep)
                self.assertGreater(motion.beat_confidence, 0.9)
                speed = np.diff(positions)
                self.assertTrue(np.all(speed > 0))
                # The finite difference measures speed halfway between samples.
                time = (np.arange(len(speed)) + 1.5) * viz.STEP
                for expected in np.arange(9, 14) * period:
                    region = abs(time - expected) < period / 3
                    peak = time[region][np.argmax(speed[region])]
                    self.assertLess(abs(peak - expected), 0.035)

    def test_subdivision_and_tempo_change_never_snap_or_invent_hits(self):
        m = viz.Motion()
        previous = 0
        # The last expected hit is deliberately absent. Keep a chord playing.
        beats = {*range(0, 500, 50), 325, *range(500, 860, 36)}
        for i in range(895):
            bass = 0.85 if i in beats else 0.02
            m.advance([bass] * 16 + [0.2] * 56, (bass, 0.2, 0.2), 0.01)
            self.assertGreater(m.sweep, previous)
            self.assertLess(m.sweep - previous, 0.4)
            previous = m.sweep
        self.assertAlmostEqual(m.period, 0.36)
        self.assertEqual(m.beats, len(beats))
        self.assertLess(m.recoil, 0.001)
        for _ in range(100):
            m.advance([0.0] * 72, (0.0, 0.0, 0.0), 0.01)
        self.assertEqual(previous, m.sweep)
