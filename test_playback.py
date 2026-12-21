import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kodama_viz import playback
from kodama_viz import settings


class Sources(unittest.TestCase):
    def test_follow_default_and_select_device(self):
        sinks = [dict(index=2,name='speaker',monitor_source='speaker.monitor'),
                 dict(index=3,name='headset',monitor_source=45)]
        for name,index in [('speaker',2),('headset',3)]:
            route = playback.select_route('desktop',sinks,[],name)
            self.assertEqual(route,(name+'.monitor',index))
            self.assertEqual(playback.capture_arg(route[0]),'--device='+name+'.monitor')
        self.assertEqual(playback.select_route('sink:speaker',sinks,[],'headset'),('speaker.monitor',2))
        self.assertEqual(playback.select_route('sink:mic',sinks,[]),playback.EMPTY)

    def test_prefer_active_exact_match(self):
        streams = [dict(index=4,sink=1,corked=False,properties={'application.name':'Web Browser'}),
                   dict(index=5,sink=2,corked=True,properties={'application.name':'Web Browser'}),
                   dict(index=6,sink=2,corked=False,properties={'application.name':'Web Browser Beta'})]
        self.assertEqual(playback.select_route('app:web browser',[],streams),(4,1))
        self.assertEqual(playback.select_route('app:web',[],streams),playback.EMPTY)
        self.assertEqual(playback.select_route('stream:5',[],streams),(5,2))
        self.assertEqual(playback.capture_arg(5),'--monitor-stream=5')
        streams[1]['corked'] = False
        self.assertEqual(playback.select_route('app:Web Browser',[],streams),(5,2))

    def test_mpris(self):
        props = dict(PlaybackStatus={'data':'Playing'},Position={'data':1300000},
                     Metadata={'data':{'xesam:title':{'data':'Track'},
                                       'xesam:artist':{'data':['One','Two']},
                                       'mpris:length':{'data':70000000}}})
        with patch.object(playback,'query',return_value=json.dumps({'data':[props]})):
            self.assertEqual(playback.mpris_track('mpv'),('Playing','Track','One, Two','',1300,70000))

    def test_player_selection(self):
        with patch.object(playback,'players',return_value=['firefox.instance2','mpv']), \
             patch.object(playback,'mpris_track',return_value=('Playing',)):
            self.assertEqual(playback.media('desktop','auto',None),(None,()))
            self.assertEqual(playback.media('app:firefox','auto',None)[0],'firefox.instance2')
            self.assertEqual(playback.media('desktop','mpv',None)[0],'mpv')
            self.assertEqual(playback.media('desktop','none',None),(None,()))
            self.assertEqual(playback.media('app:game','auto',None),(None,()))
        with patch.object(playback,'query',return_value='playing\ttitle\tartist\talbum\t500\t1000'):
            self.assertEqual(playback.media('spotifast','auto',None)[1][1],'title')

    def test_controls(self):
        player = playback.Player('desktop','auto')
        with patch.object(playback,'query') as query:
            player.command(b'n')
            query.assert_not_called()
            player.control = 'mpv'
            player.command(b'n')
            self.assertIn(playback.PREFIX+'mpv',query.call_args.args)
            self.assertEqual(query.call_args.args[-1],'Next')


class Preferences(unittest.TestCase):
    def test_resume_view(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', {
                'XDG_CONFIG_HOME':tmp, 'XDG_STATE_HOME':tmp}):
            args = settings.options([])
            settings.remember_mode(args,'saturn')
            self.assertEqual(settings.options([]).mode,'saturn')
            self.assertEqual(settings.options(['--mode','steady']).mode,'steady')
            profile = Path(tmp)/'custom.toml'
            profile.write_text('mode="eclipse"')
            self.assertEqual(settings.options(['--config',str(profile)]).mode,'eclipse')
            settings.config_path().write_text('mode="halo"')
            self.assertEqual(settings.options([]).mode,'halo')
            args.state_path.write_text('halo unknown')
            self.assertEqual(settings.options([]).mode,'halo')

    def test_defaults_and_overrides(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'XDG_CONFIG_HOME':tmp}):
            self.assertEqual(settings.options([]).source,'desktop')
            with contextlib.redirect_stdout(io.StringIO()):
                settings.options(['--init-config'])
            path = Path(tmp)/'kodama/config.toml'
            path.write_text('source="app:mpv"\nmode="halo"\ncontrols=false\noffset=15\n')
            args = settings.options(['--mode','saturn','--offset','0'])
            self.assertEqual((args.source,args.mode,args.controls,args.offset),('app:mpv','saturn',False,0))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                settings.options(['--init-config'])
            self.assertEqual(settings.options([]).mode,'halo')

    def test_bad_settings(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            path = Path(tmp)/'config.toml'
            for text in ['source="stream:x"','mode="unknown"','controls=1','offset=true','extra="bad"','[']:
                path.write_text(text)
                with self.assertRaises(SystemExit):
                    settings.options(['--config',str(path)])
