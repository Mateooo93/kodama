import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from kodama_viz import playback, soloist, settings
from kodama_viz.music import Motion


def snapshot(position=1000, now=1.0, status="playing", active=True):
    identity = {"identity": {"name": "Artist"}}
    meta = {
        "identity": {"name": "Title"},
        "playback": {"duration_ms": 90000},
        "creators": [{"entity": {"decorations": identity}}],
    }
    item = {"decorations": meta, "uri": "spotify:track:example"}
    raw = json.dumps(
        dict(
            status=status,
            is_active=active,
            item=item,
            position={"speed": 1, "position_ms": position},
        )
    )
    return soloist.parse(raw, ("soloist", "ctl", "-D", "example"), now)


class PlaybackClock(unittest.TestCase):
    def test_pause_seek_and_disconnect(self):
        a = snapshot()
        self.assertEqual(a.track[:3], ("Playing", "Title", "Artist"))
        self.assertEqual(a.position(1.25), 1250)
        self.assertEqual(a.position(200), 90000)
        b = snapshot(1500, 1.5, "paused")
        self.assertEqual(b.position(50), 1500)
        self.assertFalse(b.discontinuity(a))
        self.assertTrue(snapshot(8000, 2).discontinuity(b))
        self.assertIsNone(snapshot(active=False))
        self.assertIsNone(soloist.parse("{}", (), 0))
        self.assertIsNone(soloist.parse("", (), 0))

    def test_direct_and_desktop_fallback(self):
        streams = [
            dict(
                index=9,
                sink=2,
                properties={
                    "application.process.binary": "soloist",
                    "node.name": "spotify",
                },
            ),
            dict(
                index=10,
                sink=7,
                properties={"node.name": "spotifast.soloist.eq.output"},
            ),
        ]
        player = playback.Player("auto", "auto")
        with (
            patch.object(playback, "streams", return_value=streams),
            patch.object(soloist, "current", return_value=snapshot()) as current,
            patch.object(
                playback, "listing", return_value=[dict(name="speaker", index=3)]
            ),
            patch.object(playback, "query", return_value="speaker") as query,
            patch.object(playback, "media", return_value=(None, ())),
        ):
            route, player.control, player.track, player.solo = player._select()
            self.assertEqual(route, (9, 7))
            player.command(b" ")
            query.assert_called_once_with("soloist", "ctl", "pause", "-D", "example")
            current.return_value = snapshot(status="paused")
            self.assertEqual(player._select()[0], ("speaker.monitor", 3))
            player.source = "soloist"
            self.assertEqual(player._select()[0], (9, 7))
            current.return_value = None
            self.assertIsNone(player._select()[1])
            streams.clear()
            self.assertEqual(player._select()[0], playback.EMPTY)


class Replay(unittest.TestCase):
    def test_listen_replay_and_unknown_gap(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict("os.environ", {"XDG_CACHE_HOME": d}),
        ):
            song = soloist.SongMap(snapshot().key)
            for ms in range(0, 30000, 10):
                if 24000 <= ms < 25500:
                    continue
                x = 0.15 if ms < 10000 or ms >= 20000 else 0.75
                m = SimpleNamespace(drive=x, density=x, sustain=x, impact=x)
                self.assertEqual(song.observe(ms, m), 0.0)
            song.save()
            self.assertNotIn("spotify", str(song.path))
            self.assertNotIn("Title", song.path.read_text())
            repeat = soloist.SongMap(song.key)
            self.assertLess(repeat.observe(5000, m), 0.0)
            self.assertGreater(repeat.observe(9500, m), 0.7)
            self.assertGreater(repeat.observe(15000, m), 0.0)
            self.assertLess(repeat.observe(19500, m), -0.7)
            self.assertEqual(repeat.observe(23500, m), 0.0)
            song.path.write_text("invalid")
            self.assertEqual(soloist.SongMap(song.key).observe(5000, m), 0.0)

    def test_prediction_guides_motion_without_inventing_a_beat(self):
        fast, slow = Motion(), Motion()
        fast.lookahead, slow.lookahead = 1.0, -1.0
        for m in (fast, slow):
            for i in range(120):
                m.advance([0.3] * 72, (0.3, 0.3, 0.3), 0.01)
            road = m.road
            m.advance([0.0] * 72, (0.0, 0.0, 0.0), 0.01)
            self.assertEqual(road, m.road)
        self.assertGreater(fast.road, slow.road)
        self.assertEqual(fast.beats, slow.beats)
        self.assertEqual(fast.tips, slow.tips)
        self.assertEqual(fast.pulse, slow.pulse)

    def test_steady_stays_on_five(self):
        for key, name in [(b"5", "steady"), (b"v", "prism")]:
            self.assertEqual(settings.MODES[settings.MODE_KEYS.index(key)], name)
