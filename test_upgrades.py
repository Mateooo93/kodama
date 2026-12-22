import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from kodama_viz import artwork, playback, settings, viz


class Upgrades(unittest.TestCase):
    def test_scene_shortcuts_and_resume(self):
        self.assertEqual(len(set(settings.MODE_KEYS)), len(settings.MODES))
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict("os.environ", {"XDG_STATE_HOME": root, "XDG_CONFIG_HOME": root}),
        ):
            for key, name in zip(
                b"890-=", ("singularity", "rush", "sakura", "nebula", "rain")
            ):
                self.assertEqual(settings.MODES[settings.MODE_KEYS.index(key)], name)
                args = settings.options(["--mode", name])
                settings.remember_mode(args, args.mode)
                self.assertEqual(settings.options([]).mode, name)

    def test_rush_replaces_saved_aurora(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "last-mode"
            path.write_text("eclipse aurora")
            self.assertEqual(settings.restored_mode(path, "eclipse"), "rush")
            self.assertEqual(settings.MODES[settings.MODE_KEYS.index(b"9")], "rush")

    def test_singularity_moves_and_keeps_shadow_visible(self):
        c = viz.flux.Canvas(92, 33, 2)
        m = viz.Motion()
        positions = []
        for i in range(360):
            bass = 0.86 if i % 30 < 4 else 0.06
            m.advance([bass] * 16 + [0.4] * 56, (bass, 0.4, 0.4), 1 / 60)
            x, y, r, tilt = viz.scenes.orbit(c, m)
            self.assertGreater(min(x, c.width - x, y, c.height - y), r)
            positions.append((x, y, r, tilt))
        for values, minimum in zip(zip(*positions), (22, 7, 3, 0.75)):
            self.assertGreater(max(values) - min(values), minimum)

    def test_scenes_follow_separate_beats(self):
        m = viz.Motion()
        for i in range(24):
            bass = 0.9 if i in (0, 17) else 0.02
            m.advance([bass] * 16 + [0.3] * 56, (bass, 0.3, 0.3), 1 / 60)
        self.assertEqual(m.beats, 2)
        for name in ("singularity", "rush", "sakura", "rain"):

            def draw(name=name):
                return viz.scenes.render(name, 90, 28, m.bands, 0, m, 2.0)

            both = draw()
            first = m.waves.popleft()
            self.assertNotEqual(both, draw())
            m.waves.appendleft(first)
            self.assertEqual(both, draw())

    def test_flux_core_stays_lit_without_a_kick(self):
        m = viz.Motion()
        colors = (viz.halo.INK[0], viz.halo.GLOW[0])
        for palette in (0, 1, 2, colors):
            with patch.object(viz.flux.Canvas, "lines", lambda canvas, _: canvas):
                c = viz.flux.render(92, 41, [0.0] * 72, (0, 0, 0), palette, m)
            center = round(40 * 0.5 + 41 * (0.082 + 0.18 * 0.32)) * 92 + 46
            self.assertFalse(any(c.glow))
            self.assertTrue(c.bits[center])
            self.assertGreater(c.light[center],55)
            self.assertNotIn('\033[48;', ''.join(c.lines(palette)))

    def test_gentle_kicks_and_treble(self):
        m = viz.Motion()
        hits = []
        for i in range(120):
            bass = 0.20 if i % 30 < 4 else 0.08
            m.advance([bass] * 16 + [0.3] * 56, (bass, 0.3, 0.3), 1 / 60)
            if m.age == 0:
                hits.append(i)
        self.assertEqual(hits, [0, 30, 60, 90])
        m.advance([0.08] * 16 + [0.3] * 29 + [1.0] * 27, (0.08, 0.3, 1.0), 1 / 60)
        self.assertLess(m.flash, 0.25)
        self.assertGreater(m.age, 0.4)

    def test_sample_dynamics_change_motion_with_same_spectrum(self):
        m = viz.Motion()

        def play(value, frames):
            for _ in range(frames):
                m.advance(
                    [0.35] * 72, (0.35, 0.35, 0.35), 1 / 60, [value, -value] * 256
                )
            return m.level

        steady = play(0.12, 100)
        quiet = play(0.012, 30)
        self.assertLess(quiet, steady * 0.4)
        self.assertGreater(play(0.22, 6), steady)

    def test_retired_modes_restore_to_flux(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "last-mode"
            for name in ("bloom", "horizon", "drift"):
                path.write_text(f"eclipse {name}")
                self.assertEqual(settings.restored_mode(path, "eclipse"), "flux")
                path.write_text(f"{name} steady")
                self.assertEqual(settings.restored_mode(path, "flux"), "steady")

    def test_flux_keeps_independent_kicks(self):
        m = viz.Motion()
        for i in range(22):
            bass = 0.86 if i in (0, 20) else 0.02
            levels = [bass] * 16 + [0.2] * 56
            m.advance(levels, viz.energy(levels), 1 / 60)
        self.assertEqual(len(m.waves), 2)
        self.assertAlmostEqual(m.waves[0][0] - m.waves[1][0], 20 / 60)
        for _ in range(60):
            m.advance([0.0] * 72, (0, 0, 0), 1 / 60)
        self.assertFalse(m.waves)
        paused = m.travel
        m.advance([0.0] * 72, (0, 0, 0), 1 / 60)
        self.assertEqual(m.travel, paused)

    def test_artwork_metadata(self):
        url = "https://i.scdn.co/image/example"
        props = {
            "PlaybackStatus": {"data": "Playing"},
            "Metadata": {"data": {"mpris:artUrl": {"data": url}}},
        }
        with patch.object(
            playback, "query", return_value=json.dumps({"data": [props]})
        ):
            self.assertEqual(playback.mpris_track("mpv")[6], url)
        raw = "playing\tsong\tartist\talbum\t0\t50\t100\t0\t0\t" + url
        with patch.object(playback, "query", return_value=raw):
            self.assertEqual(playback.media("spotifast", "auto", None)[1][6], url)

    @unittest.skipUnless(find_spec("PIL"), "Install Pillow to test cover decoding")
    def test_cover_loading(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "art.png"
            Image.new("RGB", (16, 16), "#e52428").save(path)
            ink, glow = artwork.load(path.as_uri())
            self.assertEqual(len(glow), 101)
            self.assertIn("38;2;", ink[55])
            self.assertNotEqual(ink, viz.halo.INK[0])
            self.assertIsNone(artwork.read_cover("https://localhost/image"))
            self.assertIsNone(artwork.read_cover("file://remote/path"))
            covers = artwork.Covers()
            covers.result = ("old", (ink, glow))
            with patch.object(artwork, "load", side_effect=TimeoutError):
                self.assertIsNone(covers.get("new"))
                covers.worker.join(1)
                self.assertIsNone(covers.get("new"))

    def test_cinema_and_palette(self):
        colors = (viz.halo.INK[1], viz.halo.GLOW[1])
        player = playback.Player("desktop", "auto")
        with patch.object(viz.os, "get_terminal_size", return_value=(72, 24)):
            for mode in range(len(viz.MODES)):
                args = (
                    player,
                    ([0.6] * 72, [0.2, 0.3] * 2048),
                    [],
                    mode,
                    0,
                    0,
                    0,
                    None,
                    viz.Motion(),
                    True,
                )
                for _ in range(24):
                    args[8].advance(args[1][0], (.6, .6, .6), viz.FRAME, args[1][1])
                normal = viz.screen(*args)
                self.assertIn("h hide controls", normal)
                full = viz.screen(*args, cinematic=True, cover=colors)
                self.assertNotIn("KODAMA", full)
                self.assertNotIn("controls", full)
                self.assertNotIn("\033[K", full)
                for row in range(1, 25):
                    self.assertIn(f"\033[{row};1H", full)
                self.assertNotIn("\033[K  ", normal)
                self.assertNotEqual(full, viz.screen(*args, cinematic=True))
                self.assertTrue(normal.endswith("\033[24;1H\033[K"))

    def test_startup(self):
        with tempfile.TemporaryDirectory() as root:
            config = Path(root) / "test.toml"
            config.write_text("cinematic=true\nalbum_colors=true\n")
            args = ["--config", str(config)]
            options = settings.options(args)
            self.assertTrue(options.cinematic and options.album_colors)
            options = settings.options(args + ["--no-cinematic", "--no-album-colors"])
            self.assertFalse(options.cinematic or options.album_colors)

    def test_dynamics(self):
        motion = viz.Motion()

        def step(bass, other):
            levels = [bass] * 16 + [other] * 56
            motion.advance(levels, viz.energy(levels), 1 / 60)

        for i in range(180):
            step(0.8 if i % 30 < 4 else 0.06, 0.15)
            self.assertEqual(motion.drop, 0.0)
        for i in range(150):
            step(0.04, 0.18 + 0.004 * i)
        self.assertGreater(motion.build, 0.65)
        self.assertGreater(motion.breakdown, 0.8)
        step(0.9, 0.6)
        self.assertGreater(motion.drop, 0.8)
        for i in range(180):
            step(0.45, 0.5)
        self.assertLess(motion.drop, 0.01)
        self.assertLess(motion.build, 0.05)

    def test_tempo_change(self):
        m = viz.Motion()
        for spacing, count in [(30, 9), (20, 4)]:
            for i in range(spacing * count):
                bass = 0.8 if i % spacing < 4 else 0.05
                m.advance([bass] * 16 + [0.1] * 56, (bass, 0.1, 0.1), 1 / 60)
            self.assertAlmostEqual(m.period, spacing / 60)
