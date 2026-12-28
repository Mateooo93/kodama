import math
import re
import unittest
from unittest.mock import patch

from kodama_viz import viz
from kodama_viz import playback


class VisualizerTests(unittest.TestCase):
    def test_quiet_stereo_spans_multiple_rows(self):
        wave = [.02*math.sin(math.tau*i/100) for i in range(viz.N)]
        raw = [v for x in wave for v in (x, x*.5)]
        data = viz.VisualGain().apply(raw, viz.FRAME)
        self.assertAlmostEqual(max(data), .48)
        self.assertAlmostEqual(data[50], 2*data[51])
        rows = viz.draw(88,33,[],data,[],2,viz.PALETTES[0])
        self.assertGreater(sum(bool(row.strip()) for row in rows), 10)

    def test_visual_gain_keeps_dynamics_and_silence(self):
        gain = viz.VisualGain()
        self.assertIsNone(gain.apply(None, viz.FRAME))
        self.assertIsNone(gain.apply([0., .000001], viz.FRAME))
        self.assertLessEqual(gain.apply([.001], viz.FRAME)[0], .049)
        loud = [.9, -.8]
        self.assertIs(gain.apply(loud, viz.FRAME), loud)
        self.assertEqual(gain.apply([.02], viz.FRAME), [.02])
        self.assertAlmostEqual(gain.apply([.02], 12)[0], .48)

    def test_isolation(self):
        other = dict(index=2, client=1, properties={'node.name':'spotify'})
        self.assertEqual(playback.select_route('spotifast',[],[other]),playback.EMPTY)
        soloist = dict(index=3,sink=5, properties={'node.name':'spotifast.soloist.abc.output'})
        self.assertEqual(playback.select_route('spotifast',[],[other,soloist]),(3,5))

    def test_frequency_and_silence(self):
        fft = viz.Spectrum()
        for hz in (70,440,6000):
            wave = [math.sin(math.tau*hz*i/viz.RATE) for i in range(viz.N)]
            data = [v for x in wave for v in (x,-x)]
            levels = fft.analyze(data)
            peak = levels.index(max(levels))
            self.assertAlmostEqual(peak,71*math.log(hz/46,16000/46),delta=3)
            for _ in range(30):
                levels = fft.analyze([0.]*(2*viz.N))
            self.assertLess(max(levels),.005)

    def test_layout(self):
        levels = [i/71 for i in range(72)]
        for w,h in [(32,4),(77,17),(160,44)]:
            for mode in range(len(viz.MODES)):
                rows = viz.draw(w,h,levels,[.2,-.4]*viz.N,[levels]*140,mode,viz.PALETTES[0])
                self.assertEqual(len(rows),h)
                for row in rows:
                    self.assertEqual(len(re.sub(r'\033\[.*?m','',row)),w)
        self.assertEqual(viz.clip('a\033界xxx',3),'a界')

    def test_headphones(self):
        sink = dict(index=5, properties={'api.bluez5.path':'/dev_test'})
        with patch.object(playback,'listing',return_value=[sink]), patch.object(
                playback,'query',side_effect=['/dev_test/sep1/fd0','q 1500']):
            self.assertEqual(playback.bluetooth_delay(5),150)
            self.assertEqual(playback.bluetooth_delay(6),0)

    def test_sync_and_transients(self):
        delay = viz.sync_delay(150,0)
        self.assertEqual(delay,115)
        self.assertEqual(viz.sync_delay(150,10),125)
        self.assertEqual(viz.sync_delay(0,-10),0)
        queue = viz.deque()
        delivered = []
        for i in range(240):
            now = i * viz.FRAME
            queue.append((now,i))
            for source in viz.due(queue,now,delay):
                if source%30 == 0:
                    delivered.append(i-source)
        self.assertEqual(delivered,[7]*8)

    def test_steady_trace(self):
        loud = [1.]*(2*viz.N)
        flat = viz.steady_trace(None,[0.]*len(loud),viz.FRAME)
        first = viz.steady_trace(flat,loud,viz.FRAME)
        self.assertTrue(0 < max(first) < .21)
        self.assertAlmostEqual(viz.steady_trace(first,loud,viz.FRAME)[0],
                               viz.steady_trace(flat,loud,2*viz.FRAME)[0])
        self.assertLess(max(viz.steady_trace(first,[-1.]*len(loud),viz.FRAME)),max(first))

    def test_dynamics(self):
        fft = viz.Spectrum()
        def tone(hz, amplitude):
            return [amplitude*math.sin(math.tau*hz*(i//2)/viz.RATE) for i in range(2*viz.N)]
        for band,hz in enumerate((85,700,6000)):
            fft.levels = [0.]*72
            quiet = fft.analyze(tone(hz,.01))
            loud = fft.analyze(tone(hz,.5))
            self.assertGreater(max(loud),max(quiet)+.25)
            groups = viz.energy(loud)
            self.assertEqual(groups.index(max(groups)),band)

    def test_full_and_steady_traces_share_feathered_tips(self):
        data = [math.sin(math.tau*240*(i//2)/viz.RATE) for i in range(2*viz.N)]
        def render(mode):
            return viz.draw(90,32,[1.]*72,data,[],mode,viz.PALETTES[0])
        original,steady = render(0),render(4)
        self.assertGreater(sum(viz.WHITE in row for row in original),10)
        self.assertTrue(1 <= sum(viz.WHITE in row for row in steady) <= 5)
        def glyphs(rows):
            return re.sub(r"\033\[.*?m", "", "".join(rows))
        self.assertEqual(glyphs(original[:7]),glyphs(steady[:7]))
        self.assertEqual(glyphs(original[-6:]),glyphs(steady[-6:]))
        self.assertNotIn('▀',''.join(original+steady))
        # A peak straddling a rounding boundary should not hop between rows.
        for mode in (0,4):
            def bars(v,mode=mode):
                rows=viz.draw(90,32,[v]*72,[0.]*4096,[],mode,viz.PALETTES[0])
                return [bool(re.sub(r'\033\[.*?m','',line).strip()) for line in rows]
            self.assertEqual(bars(.4999),bars(.5001))

    def test_display_filters_leave_kicks_intact(self):
        m = viz.Motion()
        m.advance([1.]*72,(1.,1.,1.),viz.FRAME)
        self.assertEqual(m.beats,1)
        self.assertLess(m.bands[0],.4)
        self.assertLess(m.tips[0],.42)
        for _ in range(60):
            m.advance([1.]*72,(1.,1.,1.),viz.FRAME)
        self.assertGreater(min(m.tips),.99)
        self.assertEqual(m.beats,1)

    def test_halo_attack_and_sustain(self):
        motion = viz.halo.Motion()
        sound = [.8]*72
        ages = []
        for i in range(60):
            motion.advance(sound,viz.energy(sound),viz.FRAME)
            if motion.age == 0:
                ages.append(i)
        self.assertEqual(ages,[0])
        self.assertGreater(motion.phase,1)
        phase = motion.phase
        for _ in range(30):
            motion.advance([0.]*72,(0,0,0),viz.FRAME)
        self.assertEqual(motion.phase,phase)
        motion.advance(sound,viz.energy(sound),viz.FRAME)
        self.assertEqual(motion.age,0)

    def test_halo_geometry(self):
        for aspect in (1.5,2.,2.4):
            scale,directions,field = viz.halo.geometry(110,32,aspect)
            for _,x,y,j,t in directions:
                self.assertAlmostEqual(math.hypot(x,y*aspect/2),scale)
                self.assertTrue(0 <= j+t <= 71)
            for x,y,r,index in field:
                self.assertAlmostEqual(r*scale,math.hypot(2*x-109,(2*y-31)*aspect))
            self.assertEqual(directions[0][3],0)

    def test_halo_motion(self):
        m = viz.halo.Motion()
        levels = [.55]*72
        def frame():
            return viz.draw(100,28,levels,[],[],1,viz.PALETTES[0],motion=m)
        for _ in range(60):
            m.advance(levels,viz.energy(levels),viz.FRAME)
        before = frame()
        for _ in range(10):
            m.advance(levels,viz.energy(levels),viz.FRAME)
        self.assertNotEqual(before,frame())
        self.assertNotIn('\033[48;2;', ''.join(before))
        center = re.sub(r'\033\[.*?m','',before[14])
        self.assertEqual(center[47:53].strip(),'')

    def test_new_views_follow_audio(self):
        for mode in (0,1,3,4,5,6):
            def render(v):
                return viz.draw(90,22,[v]*72,[0.]*4096,[],mode,viz.PALETTES[0])
            self.assertNotEqual(render(.1),render(.8))
            self.assertEqual(render(.5),render(.5))

    def test_scenes_move_on_sustained_notes_and_settle_in_silence(self):
        levels = [0.]*72
        levels[37] = .8
        motion = viz.Motion()

        def advance(frames):
            for _ in range(frames):
                motion.advance(levels,viz.energy(levels),viz.FRAME)

        def shapes():
            return [re.sub(r'\033\[.*?m','', ''.join(viz.draw(
                80,22,levels,[],[],mode,viz.PALETTES[0],motion=motion)))
                for mode in range(6,len(viz.MODES))]

        advance(120)
        first = shapes()
        advance(30)
        for before,after in zip(first,shapes()):
            self.assertNotEqual(before,after)
        levels = [0.]*72
        advance(600)
        quiet = shapes()
        advance(30)
        self.assertEqual(quiet,shapes())

    def test_scene_bounds_and_palettes(self):
        for mode in range(6,len(viz.MODES)):
            for aspect in (1.1,2.,3.):
                with patch.object(viz,'cell_aspect',return_value=aspect):
                    renders = set()
                    for palette in viz.PALETTES:
                        rows = viz.draw(48,13,[1.]*72,[],[],mode,palette)
                        self.assertEqual(len(rows),13)
                        for row in rows:
                            self.assertEqual(len(re.sub(r'\033\[.*?m','',row)),48)
                        renders.add(tuple(rows))
                    self.assertEqual(len(renders),len(viz.PALETTES))

    def test_sustained_note_over_kicks(self):
        fft = viz.Spectrum()
        history = []
        for n in range(90):
            start = n*800
            kick = .7 if n%30 < 4 else 0
            samples = [(.085*math.sin(math.tau*760*i/viz.RATE)
                        +kick*math.sin(math.tau*70*i/viz.RATE))
                       for i in range(start,start+viz.N)]
            history.append(fft.analyze([v for v in samples for _ in range(2)]))
        voice = [viz.energy(row)[1] for row in history]
        self.assertGreater(min(voice),.4)
        self.assertLess(max(voice)-min(voice),.04)
        self.assertGreater(viz.energy(history[60])[0],viz.energy(history[59])[0]+.5)
    def test_dusk_softens_a_single_hit(self):
        silence = [0.]*72
        hit = [1.]*72
        def size(frames):
            rows = viz.draw(90,22,hit,[],frames,3,viz.PALETTES[0])
            return ''.join(rows).count('░')
        self.assertLess(size([silence]*9+[hit]),size([hit]*10)/2)

    def test_position_bar(self):
        for width in (32,85,180):
            for pos,total in [(0,0),(0,60000),(30000,60000),(63000,60000)]:
                bar = viz.position_bar(width,pos,total,viz.PALETTES[0])
                plain = re.sub(r'\033\[.*?m','',bar)
                self.assertEqual(len(plain),width)
                self.assertEqual(plain.count('●'),1)
                if pos == 30000:
                    self.assertLessEqual(abs(plain.count('━')-plain.count('─')),1)

    def test_saturn_orbit(self):
        motion = viz.halo.Motion()
        levels = [.55]*72
        def frame():
            return viz.draw(100,30,levels,[],[],5,viz.PALETTES[0],motion=motion)
        before = frame()
        for _ in range(45):
            motion.advance(levels,viz.energy(levels),viz.FRAME)
        after = frame()
        self.assertNotEqual(before,after)
        self.assertIn('▀',''.join(after))
        self.assertRegex(''.join(after),'[⠁-⣿]')
        for _ in range(30):
            motion.advance([0.]*72,(0,0,0),viz.FRAME)
        spin = motion.spin
        motion.advance([0.]*72,(0,0,0),viz.FRAME)
        self.assertEqual(motion.spin,spin)

    def test_halo_movement(self):
        m = viz.halo.Motion()
        for _ in range(60):
            m.advance([.5]*72,(.5,.5,.5),viz.FRAME)
        self.assertGreater(m.phase,1.5)

    def test_pulse_spacing_and_break(self):
        for spacing in (20,30,45):
            m = viz.Motion()
            for n in range(6*spacing):
                low = .85 if n%spacing < 4 else .06
                levels = [low]*16+[.24]*56
                m.advance(levels,viz.energy(levels),viz.FRAME)
            self.assertAlmostEqual(m.period,spacing/60,places=3)
            self.assertGreater(m.rhythm,.75)
            for _ in range(200):
                m.advance([0.]*72,(0,0,0),viz.FRAME)
            self.assertLess(m.rhythm,.1)
            self.assertLess(abs(m.bounce),.001)
            self.assertEqual(m.regularity,0.)

    def test_music_features(self):
        low,high = viz.Motion(),viz.Motion()
        for _ in range(90):
            for m,levels,audio in [(low,[.7]*16+[0.]*56,[.5,.5]*256),
                                   (high,[0.]*56+[.7]*16,[-.5,.5]*256)]:
                m.advance(levels,viz.energy(levels),viz.FRAME,audio)
        self.assertGreater(high.brightness-low.brightness,.6)
        self.assertLess(low.width,.01)
        self.assertGreater(high.width,.95)
        self.assertGreater(high.moon,low.moon)
        self.assertGreater(low.pulse,0.)
        self.assertLess(low.pulse,.01)

    def test_saturn_camera_bounds(self):
        m = viz.Motion()
        positions = []
        for n in range(900):
            v = [.9 if n%30<4 else .1]*16+[.55]*29+[.42]*27
            m.advance(v,viz.energy(v),viz.FRAME,[.5,-.4]*256)
            for w,h,aspect in ((32,4,1.3),(110,30,2.),(60,40,2.4)):
                r,x,y,a,b = viz.saturn.camera(w,h,aspect,v[0],m)
                dx = r*2.12*math.hypot(math.cos(a),b*math.sin(a))
                dy = r*2.12*math.hypot(math.sin(a),b*math.cos(a))/aspect
                self.assertGreaterEqual(min(x-dx,w-1-x-dx,y-dy,h-1-y-dy),-1e-8)
                if w==110:
                    positions.append((x,y,a,b))
        for values,minimum in zip(zip(*positions),(12,3,.4,.15)):
            self.assertGreater(max(values)-min(values),minimum)

    def test_each_view_reacts_to_context(self):
        smooth,sharp = viz.Motion(),viz.Motion()
        for n in range(120):
            for m,v,data in [(smooth,[.18]*72,[.4,.4]*256),
                             (sharp,[.93 if n%30<5 else .12]*72,[.5,-.4]*256)]:
                m.advance(v,viz.energy(v),viz.FRAME,data)
        v = [.55]*72
        for mode in range(len(viz.MODES)):
            def render(m):
                return viz.draw(90,26,v,[.2,.1]*2048,[v]*24,mode,viz.PALETTES[0],motion=m)
            self.assertNotEqual(render(smooth),render(sharp),msg=viz.MODES[mode])

    def test_control_toggle_always_visible(self):
        for width in range(32,220):
            for visible in (True,False):
                line = viz.controls(width,visible,viz.PALETTES[0])
                plain = re.sub(r'\033\[.*?m','',line)
                self.assertEqual(len(plain),width)
                if visible:
                    self.assertTrue(plain.startswith('q quit  h hide controls' if width>=35 else 'q quit  h hide'))
                    self.assertNotIn('sync',plain)
                    self.assertNotIn('reset',plain)
                    self.assertIn('o settings',plain)
                    self.assertNotIn('views',plain)
                    if width >= 80:
                        self.assertIn('c color  m cycle  u auto',plain)
                    if width >= 200:
                        self.assertNotIn('play/pause',plain)
                        self.assertNotIn('album',plain)
                        self.assertNotIn('cinema',plain)
                else:
                    self.assertEqual(plain.rstrip(),'q quit  h show controls')
