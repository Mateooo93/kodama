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
        self.assertEqual(seen, ["dusk", "phoenix", "rush", "rain"])
        self.assertIsNone(director.outgoing)

    def test_auto_waits_for_confirmed_beat_or_timeout(self):
        for beat_present in (True, False):
            m = viz.Motion()
            m.intensity = 0.37
            m.period = 0.5
            m.rhythm = m.beat_confidence = 0.9
            d = viz.Director(settings.MODES.index("halo"))
            for i in range(500):
                m.age = (i % 50) / 100
                m.beat_phase = m.age / m.period
                d.advance(m, (0.27, 0.28, 0.16), 0.01)
            self.assertEqual(settings.MODES[d.mode], "halo")
            # A change in the stereo image alone can mark a section.
            m.width = 0.9
            for i in range(200):
                m.beat_phase = (i % 50) / 50
                m.age = (i % 50) / 100 if beat_present else i / 100
                d.advance(m, (0.27, 0.28, 0.16), 0.01)
                if settings.MODES[d.mode] == "stereo":
                    break
            self.assertEqual(settings.MODES[d.mode], "stereo")
            self.assertGreaterEqual(i, 75)
            if beat_present:
                self.assertLess(m.age, 0.055)
            else:
                self.assertGreater(i, 120)

    def test_auto_rejects_small_changes_and_single_accents(self):
        m = viz.Motion()
        m.intensity = 0.42
        d = viz.Director(settings.MODES.index("saturn"))
        for i in range(2000):
            m.width = 0.57 if (i // 600) % 2 == 0 else 0.59
            m.strike = float(i % 200 < 8)
            d.advance(m, (0.27, 0.28, 0.16), 0.01)
            self.assertEqual(settings.MODES[d.mode], "saturn")

    def test_auto_held_note_and_drop(self):
        m = viz.Motion()
        d = viz.Director(settings.MODES.index("phoenix"))
        m.intensity = 0.31
        for i in range(800):
            m.tone = 0.85
            m.note = 0.25 if i < 400 else 0.84
            m.lift_time = max(0.0, (i - 400) / 100)
            d.advance(m, (0.05, 0.43, 0.09), 0.01)
            if i == 440:
                self.assertEqual(settings.MODES[d.mode], "phoenix")
        self.assertEqual(settings.MODES[d.mode], "vortex")
        # A confirmed return after a break needn't wait for another beat.
        m.drop = 0.95
        m.intensity = 0.85
        d.advance(m, (0.91, 0.54, 0.42), 0.01)
        self.assertEqual(settings.MODES[d.mode], "rush")
        self.assertEqual(settings.MODES[d.outgoing], "vortex")
        for _ in range(7):
            d.advance(m, (0.91, 0.54, 0.42), 0.01)
        self.assertGreater(d.mix, 0.5)
        for _ in range(250):
            d.advance(m, (0.0, 0.0, 0.0), 0.01)
        self.assertIsNone(d.outgoing)
        self.assertEqual(settings.MODES[d.mode], "rush")

    def test_auto_distinguishes_build_from_drop(self):
        m = viz.Motion()
        d = viz.Director(settings.MODES.index("vortex"))
        m.rhythm = 0.85
        for i in range(600):
            # A bright drum roll gets louder while the bass stays low.
            rise = min(1.0, max(0.0, (i - 400) / 120))
            m.intensity = 0.55 + 0.22 * rise
            d.advance(m, (0.27, 0.38, 0.12 + 0.35 * rise), 0.01)
            self.assertEqual(settings.MODES[d.mode], "vortex")
        m.drop = 0.84
        d.advance(m, (0.91, 0.54, 0.42), 0.01)
        self.assertEqual(settings.MODES[d.mode], "rush")

    def test_bass_note_in_a_quiet_section_is_not_a_drop(self):
        m = viz.Motion()
        d = viz.Director(settings.MODES.index("phoenix"))
        m.intensity = 0.28
        for _ in range(500):
            d.advance(m, (0.05, 0.38, 0.09), 0.01)
        m.drop = 0.9
        d.advance(m, (0.51, 0.38, 0.09), 0.01)
        self.assertEqual(settings.MODES[d.mode], "phoenix")

    def test_auto_tracks_relative_peak(self):
        m = viz.Motion()
        d = viz.Director(settings.MODES.index("halo"))
        m.rhythm = 0.75
        for i in range(800):
            m.intensity = 0.28 if i < 600 else 0.56
            d.advance(m, (0.27, 0.28, 0.16), 0.01)
        self.assertEqual(settings.MODES[d.mode], "rush")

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

    def test_vivid_scene_ramps(self):
        def stats(ink):
            rgb = [tuple(map(int, entry[7:-1].split(";"))) for entry in ink]
            self.assertTrue(all(0 <= v <= 255 for row in rgb for v in row))
            return sum(max(row) for row in rgb), sum(max(row) - min(row) for row in rgb)

        for name in settings.MODES:
            for lens in settings.PALETTES:
                with self.subTest(scene=name, palette=lens):
                    old = stats(colors.palette(name, lens)[0])
                    new = stats(colors.palette(name, lens, visual=True)[0])
                    self.assertGreater(new[0], old[0])
                    self.assertGreater(new[1], old[1])

    def test_color_filters(self):
        for name in settings.MODES:
            fields = [colors.palette(name, lens)[0] for lens in colors.FILTERS]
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
