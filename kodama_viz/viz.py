"""Kodama • a live terminal visualizer for Linux."""
from . import renderer, settings, sixel
from .panel import Panel, next_color
from . import playback
from .soloist import SongMap
import shutil
import fcntl
from functools import lru_cache
import struct
from . import halo
from . import saturn
from . import scenes, colors as scene_colors
from .music import Motion, Presentation
from .response import steady_trace
from .director import Director, dim, dissolve
import array
import ctypes as ct
import math
import os
import select
import signal
import subprocess as sp
import sys
import termios
import threading
import time
import tty
import unicodedata
from collections import deque

RATE, N = 48000, 2048
FRAME = 1 / 60
HOP = RATE // 100
STEP = HOP / RATE
# Hann window centre + half a redraw interval + estimated monitor delivery.
PIPELINE_MS = round(500 * N / RATE + 500 * FRAME + 5)


class VisualGain:
    """Keep quiet desktop mixes visible without changing playback volume."""
    peak = 0.

    def apply(self, data, dt):
        if data is None:
            return None
        peak = max(max(data), -min(data))
        if peak <= .00001:
            return None
        # Follow loud attacks immediately. Let the reference fall slowly so
        # softer notes still look softer and both channels keep their balance.
        self.peak = max(peak, self.peak * math.exp(-dt / 2.5))
        gain = min(48., .48 / self.peak)
        if gain <= 1:
            return data
        return array.array('f', (v * gain for v in data))


class Spectrum:
    def __init__(self):
        try:
            lib = ct.CDLL('libfftw3f.so.3')
        except OSError as exc:
            raise SystemExit('Install single-precision FFTW (libfftw3f.so.3) to run Kodama.') from exc
        self.buf = (ct.c_float * N)()
        self.out = (ct.c_float * (N + 2))()
        lib.fftwf_plan_dft_r2c_1d.restype = ct.c_void_p
        self.plan = ct.c_void_p(lib.fftwf_plan_dft_r2c_1d(N, self.buf, self.out, 64))
        self.execute = lib.fftwf_execute
        import numpy as np
        self.np = np
        self.window = np.sin(np.arange(N)*math.pi/N).astype("f")**2
        self.input = np.ctypeslib.as_array(self.buf)
        self.output = np.ctypeslib.as_array(self.out).reshape(-1,2)
        self.power = np.empty(N//2+1,dtype="f")
        self.reset()
        self.bands = []
        for i in range(72):
            hz = 46 * (16000/46)**(i/71)
            center = hz*N/RATE
            lo, hi = max(1, round(center*.96)), round(center*1.04)+1
            # De-emphasize the extremes rather than boosting inaudible hiss.
            rolloff = min(1., (10000/hz)**2)
            self.bands.append((lo, hi, (hz/160)**.26 * rolloff))

        # Direction uses the same FFT bins as the bars. Widen by one
        # neighbour to keep a panning note stable across column boundaries.
        lo,hi,_ = zip(*self.bands)
        self.left_edges = np.array((lo[0],)+lo[:-1])-1
        self.right_edges = np.array(hi[1:]+(hi[-1],))-1

    def reset(self):
        self.levels = [0.] * 72
        self.pan = self.np.zeros(72)

    def analyze(self, data, dt=FRAME):
        np = self.np
        samples = np.asarray(data,dtype="f").reshape(N,2)
        channels = []
        for channel in samples.T:
            np.multiply(channel,self.window,out=self.input)
            self.execute(self.plan)
            power = np.einsum("ij,ij->i",self.output,self.output)
            channels.append(power)
        np.add(*channels,out=self.power)
        # Reuse both transforms. A centered kick and an off-center guitar
        # can coexist even when their combined balance is nearly centered.
        cumulative = np.cumsum(channels,axis=1,dtype=np.float64)
        left,right = cumulative[:,self.right_edges]-cumulative[:,self.left_edges]
        floor = max(0.01,float(self.power.max()) * 0.0004)
        target = (right-left)/(right+left+floor)
        self.pan += (target-self.pan)*(-math.expm1(-dt/.095))
        amps = [math.sqrt(float(self.power[a:b].sum())*.5)*gain*4/N for a,b,gain in self.bands]
        # Compress each band independently. A loud kick must not pull down
        # a sustained upper note by changing a shared peak reference.
        release = math.exp(-dt/.09)
        for i, amp in enumerate(amps):
            level = min(1., math.log1p(70*amp)/math.log1p(63))
            self.levels[i] = max(level, self.levels[i]*release)
        return self.levels.copy()


class AnalysisStream:
    """Consume each stereo sample once, even if a redraw spans several hits."""

    def __init__(self):
        self.reset()

    def reset(self):
        from .hearing import Audible
        self.audio = Audible(RATE, N)
        self.pending = b''
        self.end = None

    def feed(self, chunk, now):
        size = HOP * 8
        data = self.pending + chunk
        # Bound catch-up after suspending the terminal. Keep stereo alignment.
        if len(data) >= 16*size:
            data = data[(len(data)//size-12)*size:]
            self.reset()
        count, tail = divmod(len(data), size)
        self.pending = data[count*size:]
        # Timestamp by audio position. Only re-anchor on a discontinuity,
        # never speed up or slow down the beat clock with the display.
        edge = now - tail / (8*RATE)
        if self.end is None or abs(self.end + count*STEP - edge) > .05:
            self.end = edge - count*STEP
        for start in range(0, count*size, size):
            self.audio.push(data[start:start+size])
            self.end += STEP
            yield self.end, self.audio.samples()


class Monitor:
    process = None
    route = None
    stream = None

    def close(self):
        if self.process:
            self.process.terminate()
            self.process.wait()
            self.process.stdout.close()
            self.process = None

    def read(self, route, now):
        if self.route != route or (self.process and now >= self.retry and self.process.poll() is not None):
            self.close()
            self.route = route
            self.stream = AnalysisStream()
            self.retry = now + 1
            self.last = now
            self.corked = False
            if route[0] is not None:
                self.process = sp.Popen(['parec', '--raw', '--format=float32le',
                    '--rate=48000', '--channels=2', '--latency-msec=10',
                    playback.capture_arg(route[0])], stdout=sp.PIPE, stderr=sp.DEVNULL)
                os.set_blocking(self.process.stdout.fileno(), False)
        if self.process:
            chunk = self.process.stdout.read()
            if chunk:
                self.last = now
                self.corked = False
                yield from self.stream.feed(chunk, now)
            elif now-self.last > .085:
                # A corked stream can stop sending bytes altogether.
                if not self.corked:
                    end = self.stream.end
                    self.stream.reset()
                    self.stream.end = end if end is not None else now-STEP
                    self.corked = True
                self.stream.end = max(now-.1, self.stream.end)
                while self.stream.end+STEP <= now:
                    self.stream.end += STEP
                    yield self.stream.end, None


def color(rgb):
    return '\033[38;2;%d;%d;%dm' % rgb


PALETTES = [scene_colors.palette('eclipse',lens)[0] for lens in settings.PALETTES]
WHITE = color((246,240,229))
DIM = color((139,145,167))
MODES = [name.upper() for name in settings.MODES]


def clip(text, width):
    out = ''
    for c in text:
        if not c.isprintable():
            continue
        width -= 2 if unicodedata.east_asian_width(c) in 'WF' else 1
        if width < 0:
            break
        out += c
    return out


def energy(levels):
    # Three broad ranges, with enough weight on narrow notes to follow melody.
    return tuple(.64*max(group) + .36*math.sqrt(sum(v*v for v in group)/len(group))
                 for group in (levels[:16],levels[16:45],levels[45:]))


def waveform(grid, data, trace=None):
    w,mid = len(grid[0]),len(grid)//2
    dots = ((1,2,4,64),(8,16,32,128))
    cells = {}
    last = None
    for x in range(2*w):
        if trace is None:
            i = 2*(N-768 + x*768//(2*w))
            offset = math.tanh((data[i]+data[i+1])*.85)*mid*2
        else:
            p = x*(len(trace)-1)/(2*w-1)
            j = min(int(p),len(trace)-2)
            value = trace[j]+(trace[j+1]-trace[j])*(p-j)
            offset = math.tanh(1.35*value)*min(5,mid)
        y = max(0,min(4*len(grid)-1,round(4*mid+2-offset)))
        if last is None:
            last = y
        for row in range(min(y,last),max(y,last)+1):
            cell = row//4,x//2
            cells[cell] = cells.get(cell,0) | dots[x%2][row%4]
        last = y
    for (row,col),bits in cells.items():
        grid[row][col] = WHITE + chr(0x2800+bits)


def sync_delay(reported, offset):
    return min(750,max(0,max(0,reported-PIPELINE_MS)+offset))


def due(queue, now, delay):
    # On a local output every captured block is already available. Clock
    # jitter must not send a complete block back to wait another frame.
    while queue and (delay <= 0 or queue[0][0] <= now-delay/1000+FRAME/2):
        yield queue.popleft()[1]


def dusk(grid, levels, history, pal, motion):
    """Eclipse with a muted reflection and a slow, rounded spectral envelope."""
    w,h = len(grid[0]),len(grid)
    mid = h//2
    # Lengthen the reflection in sparse, sustained passages.
    span = round(10+14*motion.sustain*(1-motion.density)) if motion else 10
    field = halo.columns(pal,w)
    reflection = motion.reflection if motion else 0
    recent = list(history)[-span:] or [levels]
    # Give new notes more weight while retaining a soft tail.
    weights = range(1,len(recent)+1)
    total = sum(weights)
    smoothed = [sum(a*b for a,b in zip(weights,col))/total for col in zip(*recent)]
    for x in range(w):
        p = abs((2*x+1)/w-1)*71
        center = round(p)
        local = [(smoothed[j],4-abs(j-p))
                 for j in range(max(0,center-3),min(72,center+4))]
        v = sum(a*b for a,b in local)/sum(b for _,b in local)
        if motion:
            # Keep the trailing reflection, but let a new bass note reach
            # the skyline immediately instead of waiting for the history.
            fresh = max(0.,levels[center]-v)
            v += fresh*motion.attack*max(0.,1-p/24)
        height = v*(mid-1)*(.73+.19*motion.drive if motion else .84)
        side = (2*x+1 > w) - (2*x+1 < w)
        bias = round(6*motion.pan[center]*side) if motion else 0
        for y in range(round(height)+1):
            shade = bias + round(8+(25+16*motion.drive if motion else 32)*min(1,max(0,height-y+.25)))
            grid[mid-y][x] = field[x][shade] + '░'
            if y:
                grid[mid+y][x] = field[x][shade//2+reflection]+'░'


def cell_size():
    try:
        rows,cols,width,height = struct.unpack('HHHH',fcntl.ioctl(1,termios.TIOCGWINSZ,bytes(8)))
        if rows and cols and width and height:
            return round(width/cols), round(height/rows)
    except OSError:
        pass
    return None


def cell_aspect():
    size = cell_size()
    if size and size[0] and 1.1 <= size[1]/size[0] <= 3:
        return round(size[1]/size[0],2)
    return 2.


@lru_cache(maxsize=8)
def bar_columns(w):
    """Both sides share heights, but keep independent palette colors."""
    columns = []
    for x in range((w+1)//2):
        p = (w-2*x-1)*71/w
        # A narrow terminal can fit multiple spectral peaks in one column.
        lo = max(0,math.ceil(p-71/w))
        hi = min(72,math.floor(p+71/w)+1)
        columns.append((x,w-1-x,p,int(p),lo,hi))
    return columns


def draw(w, h, levels, data, history, mode, pal, trace=None, motion=None):
    lens = settings.PALETTES[PALETTES.index(pal)]
    colors = scene_colors.palette(settings.MODES[mode],lens,visual=True)
    pal = colors[0]
    if mode in (6,9):
        from . import kinetic
        return kinetic.render(settings.MODES[mode],w,h,levels,colors,motion,cell_aspect())
    if 7 <= mode <= 11:
        return scenes.render(settings.MODES[mode],w,h,levels,colors,motion,cell_aspect())
    if mode == 5:
        return saturn.render(w,h,energy(levels),colors,motion,cell_aspect())
    if mode == 1:
        return halo.render(w,h,levels,energy(levels),colors,motion,cell_aspect())
    if mode == 4 and motion:
        levels,motion = motion.steady_view(levels)
    if mode in (0,4,12):
        if mode in (4,12) and trace is None:
            trace = steady_trace(None,data,FRAME) if len(data) else (0.,)*94
        reach = motion.bar_reach if motion else 0.
        rows = renderer.bars(mode,w,h,pal,levels,motion,reach,trace if mode!=0 else data[-1536:])
        if rows is not None:
            return rows
    grid = [[' ']*w for _ in range(h)]
    mid = h//2
    field = halo.columns(pal,w)
    if mode in (0,4,12):
        tips = motion.tips if motion else levels
        reflection = motion.reflection if motion else 0
        for x,mirror,p,i,lo,hi in bar_columns(w):
            v = tips[i]+(tips[min(71,i+1)]-tips[i])*(p-i)
            if w < 142:
                v = max(v,max(tips[lo:hi],default=0.))
            if motion:
                # The actual band sets the ceiling. No travelling wave or
                # guessed beat can lift a bar whose sound is absent.
                front = levels[i]+(levels[min(71,i+1)]-levels[i])*(p-i)
                if w < 142:
                    front = max(front,max(levels[lo:hi],default=0.))
                cue = max(motion.attack*max(0.,1-p/22),motion.strike*min(1.,p/34))
                v += max(0.,front-v)*cue*(.86 if mode==0 else .52)
                # Give only rising bands a little more of their actual peak.
                v += min(.08,reach*max(0.,front-v))
            height = v*(mid-1)
            tint = 0
            if motion:
                # Steady lets sustained tones carry the color.
                tint = (17*motion.accents[i]+5*motion.flash+8*motion.hat*(i/71) if mode == 0
                        else motion.steady_tint)
            # Feather the last cell and its reflection instead of toggling
            # a boosted half-block whenever the peak crosses a row boundary.
            bias = round(13*motion.pan[i]) if motion and x != mirror else 0
            for y in range(math.ceil(height)+1):
                coverage = min(1.,height-y+1)
                light = 10+87*y/max(1,mid-1)+tint
                if mode == 12:
                    # Keep short notes colorful on the text renderer too.
                    light = 10+36*y/max(1,mid-1)+39*min(1,y/max(1,height))+tint
                intensity = int(min(100,light))
                left = max(0,min(100,intensity-bias))
                right = max(0,min(100,intensity+bias))
                glyph = ' ░▒▓'[min(3,1+int(3*y/max(1,height)))]
                # Preserve the peak hue and glyph as the row fills. Moving
                # through the palette here produces a flash at every boundary.
                step = round(32*coverage)
                grid[mid-y][x] = dim(field[x][left],step)+glyph
                grid[mid-y][mirror] = dim(field[mirror][right],step)+glyph
                if y:
                    glyph = '░▒'[y%2]
                    if mode == 12:
                        drift = int((motion.flow if motion else 0)*5+y*1.7+x*.22)
                        glyph = '─╌┄┈'[drift%4]
                    grid[mid+y][x] = dim(field[x][left//2+reflection],step)+glyph
                    grid[mid+y][mirror] = dim(field[mirror][right//2+reflection],step)+glyph
        waveform(grid,data,trace if mode != 0 else None)
    elif mode == 3:
        dusk(grid,levels,history,pal,motion)
    else:
        # Keep the stereo axes truthful while adapting the trace exposure.
        width = motion.width if motion else 0.
        exposure = .6+.65*width
        peak = 99 if not motion else min(100,72+23*width+4*motion.flash+10*motion.tension)
        # Follow the same stereo samples, expanding only on a real onset.
        zoom = 1.+.38*motion.attack+.14*motion.snare if motion else 1.
        for i in range(0,len(data),2):
            l,r = data[i],data[i+1]
            x = round((w-1)*(.5+.48*math.tanh((l-r)*2*zoom)))
            y = round((h-1)*(.5-.48*math.tanh((l+r)*zoom)))
            grid[y][x] = field[x][int(peak*(i/len(data))**exposure)] + '·:+✦'[i//1024]
    # Emit one color escape per run, especially on wide spectrum displays.
    lines = []
    for row in grid:
        last = ''
        line = []
        for cell in row:
            if len(cell) > 1 and cell[:-1] != last:
                last = cell[:-1]
                line.append(last)
            line.append(cell[-1])
        lines.append(''.join(line))
    return lines


def stamp(ms):
    return '%d:%02d' % divmod(ms//1000,60)


def position_bar(w, pos, total, pal):
    pos = max(0,min(pos,total)) if total > 0 else max(0,pos)
    a,b = stamp(pos),stamp(total) if total > 0 else '--:--'
    length = max(0,w-len(a)-len(b)-5)
    played = round(length*pos/total) if total > 0 else 0
    return (DIM+a+'  '+pal[73]+'━'*played+WHITE+'●'
            +pal[0]+'─'*(length-played)+'  '+DIM+b)


def controls(width, visible, pal):
    groups = [[('q','quit'),('h','show controls')]]
    if visible:
        groups = [
            [('q','quit'),('h','hide controls' if width >= 35 else 'hide'),('o','settings')],
            [('c','color'),('m','cycle'),('u','auto')],
        ]
    parts = []
    used = 0
    for group in groups:
        for i,(key,label) in enumerate(group):
            gap = ('' if not parts else '  ' if i else '  ·  ')
            size = len(gap)+len(key)+1+len(label)
            if used+size > width:
                return ''.join(parts)+' '*(width-used)
            parts.append(gap+pal[78]+key+DIM+' '+label)
            used += size
    return ''.join(parts)+' '*(width-used)


def screen(player, sample, history, mode, palette, delay, offset, trace, motion, hints,
           cinematic=False, director=None, graphics=False):
    overlay = ''
    def body_rows(width,height):
        nonlocal overlay
        def render(index):
            return draw(width,height,*sample,history,index,PALETTES[palette],trace,motion)
        if graphics and mode == 12 and (not director or director.outgoing is None):
            size = cell_size()
            if size:
                ink = scene_colors.palette("prism",settings.PALETTES[palette],visual=True)[0]
                image = renderer.prism_image(width,height,ink,sample[0],motion,trace,history,size)
                if image:
                    overlay = ('\033[H' if cinematic else '\033[5;3H') + image
                    return ['']*height
        current = render(mode)
        if director and director.outgoing is not None:
            current = dissolve(render(director.outgoing),current,director.mix)
        if graphics and mode in (1,6,7,8,9,10,11):
            size = cell_size()
            if size and 5 <= size[0] <= 11 and 10 <= size[1] <= 25:
                image = sixel.encode(current,*size,fullscreen=cinematic)
                if image:
                    overlay = ('\033[H' if cinematic else '\033[5;3H') + image
                    return ['']*height
        return current

    w,h = os.get_terminal_size()
    if cinematic and w >= 32 and h >= 4:
        rows = (body_rows(w,h)
                if sample else ['']*h)
        if overlay:
            return '\033[2J' + overlay
        return ''.join(f'\033[{i};1H'+(line or '\033[K') for i,line in enumerate(rows,1))
    w -= 4
    if w < 32 or h < 12:
        return '\033[H\033[2JResize to 36 × 12'
    pal = scene_colors.palette(settings.MODES[mode],settings.PALETTES[palette])[0]
    track = player.track
    status = clip(track[0].upper(),8) if track else ('LIVE' if sample else 'WAITING')
    name = ('AUTO / ' if director else '') + MODES[mode]
    snap = getattr(player, 'solo', None)
    right = status + (' · SOLOIST' if snap and snap.track == track else '')
    if len(right)+len(name)+1 > w:
        right = status
    left = '◢ KODAMA   ' + name
    rows = [pal[80]+left.ljust(w-len(right))+DIM+right if w >= len(left)+len(right)+1
            else pal[80]+name+DIM+right.rjust(w-len(name))]
    title = 'Desktop audio' if player.source in ('desktop','auto') else player.source
    progress = pal[0]+'─'*w
    if track:
        title = '  /  '.join(part for part in track[1:3] if part)
        try:
            pos,total = map(int,track[4:6])
            if snap and snap.track == track:
                pos = snap.position(time.monotonic())
            progress = position_bar(w,pos,total,pal)
        except ValueError:
            pass
    rows += ['', WHITE+'\033[1m'+clip(title,w)+'\033[22m']
    if sample:
        rows += body_rows(w,h-8)
    else:
        body = ['']*(h-8)
        body[len(body)//2] = DIM+clip('Waiting for '+player.source,w).center(w)
        rows += body
    rows += [progress,'',controls(w,hints,pal)]
    # Erase an old sixel as a unit. Clipping it row by row stalls Foot.
    clear = '\033[2J' if overlay else '\033[H\033[K'
    return (clear+''.join(f'\033[{i};1H  '+row+'\033[K' for i,row in enumerate(rows,2))
            +f'\033[{h};1H\033[K' + overlay)


def run(args):
    graphics = sixel.enabled()
    offset = args.offset
    mode = settings.MODES.index('dusk' if args.mode=='auto' else args.mode)
    director = Director(mode) if args.mode=='auto' else None
    player, monitor, fft = playback.Player(args.source,args.player), Monitor(), Spectrum()
    threading.Thread(target=player.watch,daemon=True).start()
    history, queue = deque(maxlen=24), deque(maxlen=128)
    palette = settings.PALETTES.index(args.palette)
    hints = args.controls
    cinematic = args.cinematic
    motion = Motion()
    presentation = Presentation()
    gain = VisualGain()
    trace = None
    track_id = None
    song = previous_clock = None
    silence = array.array('f',[0.])*(2*N)
    sample = previous = None
    menu = None
    saved = termios.tcgetattr(0)
    try:
        tty.setcbreak(0)
        settings.remember_mode(args, args.mode)
        print('\033[?1049h\033[?25l',end='')
        while True:
            now = time.monotonic()
            delay = sync_delay(player.delay, offset)
            route = player.route
            track = player.track
            identity = tuple(track[1:4]) if track else track_id
            snap = player.solo
            seek = snap and snap is not previous_clock and snap.discontinuity(previous_clock)
            previous_clock = snap
            if song and (not snap or snap.key != song.key or seek):
                song.save()
                song = None
            if snap and song is None:
                song = SongMap(snap.key)
            changed = seek or (track_id and identity != track_id)
            track_id = identity
            if changed and monitor.route == route and monitor.stream is not None:
                monitor.stream.reset()
            if monitor.route != route or changed:
                if director:
                    director = Director(mode)
                queue.clear()
                history.clear()
                motion = Motion()
                presentation = Presentation()
                gain = VisualGain()
                fft.reset()
                trace = None
                sample = None
            for timestamp,raw in monitor.read(route,now):
                data = gain.apply(raw,STEP)
                if data is not None:
                    levels = fft.analyze(data,STEP)
                else:
                    fft.levels = [v*math.exp(-STEP/.09) for v in fft.levels]
                    levels,data = fft.levels.copy(),silence
                    fft.pan *= math.exp(-STEP/.095)
                queue.append((timestamp,(timestamp,levels,data,raw,fft.pan.tolist())))
            for stamp,levels,data,raw,pan in due(queue,now,delay):
                sample = levels,data
                history.append(levels)
                trace = steady_trace(trace,data,STEP)
                energies = (0.,0.,0.) if data is silence else energy(levels)
                presentation.capture(motion,stamp)
                motion.pan = pan
                motion.advance(levels,energies,STEP,data,raw=raw)
                # Match the capture timestamp, even when a Bluetooth delay
                # queues many hops. Never train on a stale or paused clock.
                motion.lookahead = 0.
                if song and snap.speed and not monitor.corked and abs(stamp-snap.observed) < 2:
                    motion.lookahead = song.observe(snap.position(stamp),motion)
                if director:
                    director.advance(motion,energies,STEP)
                    mode = director.mode
            clock = now-delay/1000+(FRAME/2 if delay else 0)
            pose = presentation.frame(motion,clock,STEP)
            frame = screen(player,sample,history,mode,palette,delay,offset,trace,pose,hints,
                           cinematic,director,graphics and not menu)
            if menu:
                frame += menu.render(*os.get_terminal_size(),settings.MODES[mode],player.control is not None)
            if frame != previous:
                sys.stdout.write('\033[?2026h'+frame+'\033[?2026l')
                sys.stdout.flush()
                previous = frame
            if select.select([0],[],[],max(0,now+FRAME-time.monotonic()))[0]:
                key = os.read(0,1)
                if menu and key:
                    if key == b'\x1b' and select.select([0],[],[],.03)[0]:
                        prefix = os.read(0,1)
                        if prefix in (b'[',b'O') and select.select([0],[],[],.03)[0]:
                            key = {b'A':b'k',b'B':b'j',b'C':b'l',b'D':b'h'}.get(os.read(0,1),b'?')
                    if menu.shortcuts and key in (b' ', b'n', b'p'):
                        player.command(key)
                        continue
                    closing = key in (b'\r',b'\n',b'\x1b',b'q',b'o')
                    if key in (b'\r',b'\n'):
                        if not menu.save(args):
                            continue
                        settings.remember_mode(args,menu.values[0])
                    elif closing:
                        menu.values = list(menu.original)
                    else:
                        menu.change(key,settings.MODES[mode])
                    choice,lens,offset,hints,cinematic = menu.values
                    palette = settings.PALETTES.index(lens)
                    if choice == 'auto':
                        director = director or Director(mode)
                    else:
                        director = None
                        mode = settings.MODES.index(choice)
                    if closing:
                        menu = None
                    continue
                if key == b'o':
                    menu = Panel('auto' if director else settings.MODES[mode],
                                 settings.PALETTES[palette],offset,hints,cinematic)
                    continue
                if key in (b'q',b'\x1b',b''):
                    break
                if key in (b'h',b'?'):
                    hints = not hints
                if key == b'u':
                    director = None if director else Director(mode)
                    settings.remember_mode(args,'auto' if director else settings.MODES[mode])
                elif key == b'm' or key in settings.MODE_KEYS:
                    director = None
                    mode = ((mode+1)%len(MODES) if key == b'm'
                            else settings.MODE_KEYS.index(key))
                    settings.remember_mode(args,settings.MODES[mode])
                if key == b'f':
                    cinematic = not cinematic
                if key == b'c':
                    palette = settings.PALETTES.index(next_color(settings.PALETTES[palette]))
                if key in (b' ',b'n',b'p'):
                    player.command(key)
    finally:
        termios.tcsetattr(0,termios.TCSADRAIN,saved)
        print('\033[0m\033[?25h\033[?1049l',end='',flush=True)
        monitor.close()
        if song:
            song.save()


def main():
    args = settings.options()
    if args.init_config:
        sys.exit(0)
    if args.list_sources:
        playback.describe()
        sys.exit(0)
    if not (os.isatty(0) and os.isatty(1)):
        sys.exit('Run Kodama in an interactive terminal.')
    if not all(shutil.which(exe) for exe in ('parec','pactl')):
        sys.exit('Install pactl and parec to monitor playback.')
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    try:
        run(args)
    except KeyboardInterrupt:
        pass
