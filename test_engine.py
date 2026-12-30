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

    def test_drawn_frames_follow_the_actual_kick(self):
        """Two identical passages, except for one bass attack after six beats."""
        import re
        from collections import deque

        import numpy as np

        def passage(add_hit):
            t = np.arange(round(2.5 * viz.RATE)) / viz.RATE
            lead = 0.12 * np.sin(2 * np.pi * 440 * t)
            phase = (np.arange(len(t)) % 19200) / viz.RATE
            kick = 0.35 * np.sin(2 * np.pi * 85 * phase) * np.exp(-phase / 0.055)
            if not add_hit:
                kick[t >= 2.4] = 0
            stereo = np.column_stack((lead + kick, 0.86 * lead + kick)).astype("<f4")
            stream, motion = viz.AnalysisStream(), viz.Motion()
            fft, gain = viz.Spectrum(), viz.VisualGain()
            history, trace = deque(maxlen=24), None
            frames, pressure = {}, []
            for n in range(250):
                pcm = stereo[n * viz.HOP : (n + 1) * viz.HOP]
                for _, raw in stream.feed(pcm.tobytes(), (n + 1) * viz.STEP):
                    data = gain.apply(raw, viz.STEP)
                    levels = fft.analyze(data, viz.STEP)
                    motion.advance(levels, viz.energy(levels), viz.STEP, data, raw=raw)
                    history.append(levels)
                    trace = viz.steady_trace(trace, data, viz.STEP)
                    if n >= 240:
                        pressure.append(motion.attack)
                    if n in (239, 241, 242, 243):
                        frames[n] = []
                        for mode in range(len(viz.MODES)):
                            rows = viz.draw(
                                80,
                                22,
                                levels,
                                data,
                                history,
                                mode,
                                viz.PALETTES[0],
                                trace,
                                motion,
                            )
                            # Compare glyphs, ignoring all changes in color.
                            frames[n].append(re.sub(r"\033\[.*?m", "", "".join(rows)))
            return frames, pressure, motion.beats

        quiet, absent, before = passage(False)
        loud, present, after = passage(True)
        self.assertEqual(before, 6)
        self.assertEqual(after, 7)
        self.assertLess(max(absent), 0.01)
        self.assertGreater(max(present[:3]), 0.3)
        self.assertEqual(loud[239], quiet[239])
        for i, name in enumerate(viz.MODES):
            with self.subTest(view=name):
                difference = max(
                    sum(a != b for a, b in zip(loud[n][i], quiet[n][i]))
                    for n in (241, 242, 243)
                )
                self.assertGreater(difference, 8)

    def test_no_buffer_when_sync_delay_is_zero(self):
        from collections import deque

        q = deque([(1.01, "ready"), (1.02, "latest")])
        self.assertEqual(list(viz.due(q, 1.0, 0)), ["ready", "latest"])
