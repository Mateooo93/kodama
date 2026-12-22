import re
import unittest
from importlib.util import find_spec

from kodama_viz import colors, settings, viz


class AdaptiveTests(unittest.TestCase):
    def test_sections(self):
        motion = viz.Motion()
        director = viz.Director(3)
        seen = []
        for i in range(25 * 60):
            kick = 0.95 if i % 30 < 4 else 0.18
            a, b, c = (
                (0.06, 0.12, 0.02)
                if i < 300
                else (0.1, 0.42, 0.3)
                if i < 660
                else (kick, 0.64, 0.65)
                if i < 1140
                else (0.02, 0.18, 0.27)
            )
            levels = [a] * 16 + [b] * 29 + [c] * 27
            motion.advance(levels, (a, b, c), 1 / 60)
            director.advance(motion, (a, b, c), 1 / 60)
            name = settings.MODES[director.mode]
            if not seen or name != seen[-1]:
                seen.append(name)
        self.assertEqual(seen, ["dusk", "sakura", "rush", "rain"])
        self.assertIsNone(director.outgoing)

    def test_cruise(self):
        quiet, loud = viz.Motion(), viz.Motion()
        for motion, energy in [(quiet, 0.08), (loud, 0.83)]:
            for _ in range(240):
                motion.advance([energy] * 72, (energy,) * 3, 1 / 60)
        self.assertGreater(quiet.road, 2.5)
        self.assertGreater(loud.road, quiet.road)
        self.assertGreater(loud.turn, quiet.turn * 2)

    def test_dissolve(self):
        frames = [
            viz.draw(
                72, 20, [0.55] * 72, [0.2] * (2 * viz.N), [], mode, viz.PALETTES[3]
            )
            for mode in range(12)
        ]
        for old, new in zip(frames, frames[1:] + frames[:1]):
            self.assertEqual(viz.dissolve(old, new, 0), old)
            self.assertEqual(viz.dissolve(old, new, 1), new)
            blend = viz.dissolve(old, new, 0.5)
            self.assertEqual(len(blend), 20)
            for line in blend:
                self.assertEqual(len(re.sub(r"\033\[[0-9;]+m", "", line)), 72)

    def test_color_filters(self):
        for name in settings.MODES:
            for art in ((), ((48, 130, 180),) * 6):
                fields = [
                    colors.palette(name, lens, art)[0] for lens in colors.FILTERS
                ]
                self.assertEqual(len({f[65] for f in fields}), 4)
                for field in fields:
                    self.assertGreater(len({row[65] for row in field.ramps}), 8)

    @unittest.skipUnless(find_spec("scipy"), "requires scipy")
    def test_audibility(self):
        import numpy as np

        from kodama_viz.hearing import Audible

        t = np.arange(24000) / viz.RATE
        for hz in (5, 19, 20, 40, 440, 14000, 17500, 20000, 22000, 0):
            audio = Audible(viz.RATE, viz.N)
            signal = np.sin(2 * np.pi * t * (hz or 440)) * (0.5 if hz else 0.00001)
            data = np.repeat(signal, 2).astype("<f4").tobytes()
            active = []
            for pos in range(0, len(data), 4099):
                audio.push(data[pos : pos + 4099])
                active.append(audio.samples() is not None)
            self.assertEqual(any(active), 20 < hz < 20000, hz)

    @unittest.skipUnless(find_spec("scipy"), "requires scipy")
    def test_mixed_tones(self):
        import numpy as np

        from kodama_viz.hearing import Audible

        t = 2 * np.pi * np.arange(viz.RATE) / viz.RATE
        voice = 0.08 * np.sin(t * 440)
        noise = 0.45 * np.sin(t * 12) + 0.45 * np.sin(t * 21400)
        audio = Audible(viz.RATE, viz.N)
        audio.push(
            np.stack((voice + noise, voice - noise), axis=1).astype("<f4").tobytes()
        )
        left, right = np.array(audio.samples()).reshape(-1, 2).T
        self.assertLess(np.std(left - right), 0.001)
        self.assertGreater(np.std(left + right), 0.1)
