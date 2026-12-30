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
