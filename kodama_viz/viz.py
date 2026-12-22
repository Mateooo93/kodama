"""Kodama • a live terminal visualizer for Linux."""
from . import settings
from .panel import Panel, next_color, style
from . import playback
import shutil
import fcntl
import struct
from . import halo
from . import saturn
from . import flux, artwork, scenes, colors as scene_colors
from .music import Motion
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
        self.window = [math.sin(math.pi*i/N)**2 for i in range(N)]
        self.levels = [0.] * 72
        self.bands = []
        for i in range(72):
            hz = 46 * (16000/46)**(i/71)
            center = hz*N/RATE
            lo, hi = max(1, round(center*.96)), round(center*1.04)+1
            # De-emphasize the extremes rather than boosting inaudible hiss.
            rolloff = min(1., (10000/hz)**2)
            self.bands.append((lo, hi, (hz/160)**.26 * rolloff))

    def analyze(self, data, dt=FRAME):
        power = [0.] * (N//2)
        for channel in (data[::2], data[1::2]):
            for i, sample in enumerate(channel):
                self.buf[i] = sample * self.window[i]
            self.execute(self.plan)
            for i in range(1, 720):
                power[i] += self.out[2*i]**2 + self.out[2*i+1]**2
        amps = [math.sqrt(sum(power[a:b])*.5)*gain*4/N for a,b,gain in self.bands]
        # Compress each band independently. A loud kick must not pull down
        # a sustained upper note by changing a shared peak reference.
        release = math.exp(-dt/.09)
        for i, amp in enumerate(amps):
            level = min(1., math.log1p(70*amp)/math.log1p(63))
            self.levels[i] = max(level, self.levels[i]*release)
        return self.levels.copy()


class Monitor:
    def __init__(self):
        # Load the streaming filter only for an interactive session.
        from .hearing import Audible
        self.filter_type = Audible

    process = None
    route = None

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
            self.audio = self.filter_type(RATE,N)
            self.retry = now + 1
            self.last = now
            if route[0] is not None:
                self.process = sp.Popen(['parec', '--raw', '--format=float32le',
                    '--rate=48000', '--channels=2', '--latency-msec=10',
                    playback.capture_arg(route[0])], stdout=sp.PIPE, stderr=sp.DEVNULL)
                os.set_blocking(self.process.stdout.fileno(), False)
        if self.process:
            chunk = self.process.stdout.read()
            if chunk:
                self.last = now
                self.audio.push(chunk)
            if now - self.last < .085:
                return self.audio.samples()
        return None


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


def steady_trace(previous, data, dt):
    """Filter only the trace, leaving all 72 spectrum bands untouched."""
    # Average overlapping 1 ms windows, then ease between successive traces.
    start = len(data)-2*768
    values = [math.tanh(sum(data[i-48:i+48])*1.7/96)
              for i in range(start,len(data)-47,16)]
    alpha = -math.expm1(-dt/.075)
    return tuple(old+(new-old)*alpha for old,new in zip(previous or values,values))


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
            offset = math.tanh(2.4*value)*min(7,mid)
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
    while queue and queue[0][0] <= now-delay/1000+FRAME/2:
        yield queue.popleft()[1]


def dusk(grid, levels, history, pal, motion):
    """Eclipse with a muted reflection and a slow, rounded spectral envelope."""
    w,h = len(grid[0]),len(grid)
    mid = h//2
    # Lengthen the reflection in sparse, sustained passages.
    span = round(10+14*motion.sustain*(1-motion.density)) if motion else 10
    field = halo.columns(pal,w)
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
        height = v*(mid-1)*(.73+.19*motion.drive if motion else .84)
        for y in range(round(height)+1):
            shade = round(8+(25+16*motion.drive if motion else 32)*min(1,max(0,height-y+.25)))
            grid[mid-y][x] = field[x][shade] + '░'
            if y:
                grid[mid+y][x] = field[x][shade//2]+'░'


def cell_aspect():
    try:
        rows,cols,width,height = struct.unpack('HHHH',fcntl.ioctl(1,termios.TIOCGWINSZ,bytes(8)))
        if rows and width:
            ratio = height*cols/(width*rows)
            if 1.1 <= ratio <= 3:
                return round(ratio,2)
    except OSError:
        pass
    return 2.


def draw(w, h, levels, data, history, mode, pal, trace=None, motion=None, cover=None):
    if isinstance(pal,tuple):
        cover,lens = pal,'natural'
    else:
        lens = settings.PALETTES[PALETTES.index(pal)]
    colors = scene_colors.palette(settings.MODES[mode],lens,scene_colors.cover_colors(cover))
    pal = colors[0]
    if mode >= 7:
        return scenes.render(settings.MODES[mode],w,h,levels,colors,motion,cell_aspect())
    if mode == 6:
        return flux.render(w,h,levels,energy(levels),colors,motion,cell_aspect())
    if mode == 5:
        return saturn.render(w,h,energy(levels),colors,motion,cell_aspect())
    if mode == 1:
        return halo.render(w,h,levels,energy(levels),colors,motion,cell_aspect())
    grid = [[' ']*w for _ in range(h)]
    mid = h//2
    field = halo.columns(pal,w)
    if mode in (0,4):
        tips = motion.tips if motion else levels
        for x in range(w):
            p = abs((2*x+1)/w-1)*71
            i = int(p)
            v = tips[i]+(tips[min(71,i+1)]-tips[i])*(p-i)
            height = v*(mid-1)
            tint = 0
            if motion:
                # The two Eclipse variants keep identical spectral heights.
                tint = (17*motion.accents[i]+5*motion.flash if mode == 0
                        else 10*motion.sustain+6*motion.brightness)
            # Feather the last cell and its reflection instead of toggling
            # a boosted half-block whenever the peak crosses a row boundary.
            for y in range(math.ceil(height)+1):
                coverage = min(1.,height-y+1)
                intensity = int(min(100,10+87*y/max(1,mid-1)+tint))
                glyph = ' ░▒▓'[min(3,1+int(3*y/max(1,height)))]
                # Preserve the peak hue and glyph as the row fills. Moving
                # through the palette here produces a flash at every boundary.
                step = round(32*coverage)
                grid[mid-y][x] = dim(field[x][intensity],step)+glyph
                if y:
                    grid[mid+y][x] = dim(field[x][intensity//2],step)+'░▒'[y%2]
        if mode == 4 and trace is None:
            trace = steady_trace(None,data,FRAME)
        waveform(grid,data,trace if mode == 4 else None)
    elif mode == 3:
        dusk(grid,levels,history,pal,motion)
    else:
        # Keep the stereo axes truthful while adapting the trace exposure.
        width = motion.width if motion else 0.
        exposure = .6+.65*width
        peak = 99 if not motion else 72+23*width+4*motion.flash
        for i in range(0,len(data),2):
            l,r = data[i],data[i+1]
            x = round((w-1)*(.5+.48*math.tanh((l-r)*2)))
            y = round((h-1)*(.5-.48*math.tanh(l+r)))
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


def controls(width, visible, pal, media=True, lens="color"):
    # Reserve the left edge so the toggle stays visible at every supported size.
    toggle = 'h hide controls' if visible else 'h show controls'
    shortcuts = ''
    if visible:
        views = '1–0 - = views' if width >= 38 else '1–0 - ='
        for item in (views, 'q quit', 'o settings', 'u auto', 'f cinema', 'c '+lens, 'a album', 'm cycle', '[] sync',
                     's reset', 'space play/pause', 'p/n prev/next'):
            if not media and item.startswith(('space','p/n')):
                continue
            candidate = (shortcuts+'  '+item).strip()
            if len(candidate)+1+len(toggle) <= width:
                shortcuts = candidate
    gap = min(2,width-len(toggle)-len(shortcuts))
    return pal[78]+toggle+DIM+(" "*gap+shortcuts).ljust(width-len(toggle))


def screen(player, sample, history, mode, palette, delay, offset, trace, motion, hints,
           cinematic=False, cover=None, album_colors=False, director=None):
    def body_rows(width,height):
        def render(index):
            return draw(width,height,*sample,history,index,PALETTES[palette],trace,motion,cover)
        current = render(mode)
        if director and director.outgoing is not None:
            return dissolve(render(director.outgoing),current,director.mix)
        return current

    w,h = os.get_terminal_size()
    if cinematic and w >= 32 and h >= 4:
        rows = (body_rows(w,h)
                if sample else ['']*h)
        return ''.join(f'\033[{i};1H'+(line or '\033[K') for i,line in enumerate(rows,1))
    w -= 4
    if w < 32 or h < 12:
        return '\033[H\033[2JResize to 36 × 12'
    pal = scene_colors.palette(settings.MODES[mode],settings.PALETTES[palette],
                               scene_colors.cover_colors(cover))[0]
    track = player.track
    status = clip(track[0].upper(),8) if track else ('LIVE' if sample else 'WAITING')
    name = ('AUTO / ' if director else '') + MODES[mode]
    sync = 'SYNC' if not offset else f'TRIM {offset:+d}'
    if album_colors:
        status += ' · ART' if cover else ' · NO ART'
    right = f'{status}  /  {sync} {delay} ms'
    if len(right)+len(name)+1 > w:
        right = f'{sync} {delay} ms'
    left = '◢ KODAMA   ' + name
    rows = [pal[80]+left.ljust(w-len(right))+DIM+right if w >= len(left)+len(right)+1
            else pal[80]+name+DIM+right.rjust(w-len(name))]
    title = 'Desktop audio' if player.source == 'desktop' else player.source
    progress = pal[0]+'─'*w
    if track:
        title = '  /  '.join(part for part in track[1:3] if part)
        try:
            pos,total = map(int,track[4:6])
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
    lens = settings.PALETTES[palette]
    shade = lens.removeprefix('classic-') if lens!='natural' else 'off'
    label = ('palette ' if lens.startswith('classic-') else 'tint ') + shade
    rows += [progress,'',controls(w,hints,pal,player.control is not None,label)]
    return ('\033[H\033[K'+''.join(f'\033[{i};1H  '+row+'\033[K' for i,row in enumerate(rows,2))
            +f'\033[{h};1H\033[K')


def run(args):
    offset = args.offset
    mode = settings.MODES.index('dusk' if args.mode=='auto' else args.mode)
    director = Director(mode) if args.mode=='auto' else None
    player, monitor, fft = playback.Player(args.source,args.player), Monitor(), Spectrum()
    threading.Thread(target=player.watch,daemon=True).start()
    history, queue = deque(maxlen=24), deque(maxlen=64)
    palette = settings.PALETTES.index(args.palette)
    hints = args.controls
    covers = artwork.Covers()
    album_colors, cinematic = args.album_colors, args.cinematic
    motion = Motion()
    gain = VisualGain()
    trace = None
    last = time.monotonic()
    presented = None
    track_id = None
    silence = array.array('f',[0.])*(2*N)
    sample = previous = None
    menu = None
    before_album = None
    saved = termios.tcgetattr(0)
    try:
        tty.setcbreak(0)
        settings.remember_mode(args, args.mode)
        print('\033[?1049h\033[?25l',end='')
        while True:
            now = time.monotonic()
            dt, last = now-last, now
            delay = sync_delay(player.delay, offset)
            route = player.route
            track = player.track
            identity = tuple(track[1:4]) if track else track_id
            changed = track_id and identity != track_id
            track_id = identity
            if monitor.route != route or changed:
                if director:
                    director = Director(mode)
                queue.clear()
                history.clear()
                presented = None
                motion = Motion()
                gain = VisualGain()
                fft.levels = [0.]*72
                trace = None
                sample = None
            data = gain.apply(monitor.read(route, now), dt)
            current = None
            if data is not None:
                current = (fft.analyze(data,dt),data)
            elif route[0] is not None:
                # A rest in a song should decay without flashing a waiting message.
                fft.levels = [v*math.exp(-dt/.09) for v in fft.levels]
                current = (fft.levels.copy(),silence)
            queue.append((now,(now,current)))
            for timestamp,sample in due(queue,now,delay):
                if sample:
                    history.append(sample[0])
                    elapsed = timestamp-presented if presented is not None else FRAME
                    presented = timestamp
                    trace = steady_trace(trace,sample[1],elapsed)
                    energies = (0.,0.,0.) if sample[1] is silence else energy(sample[0])
                    motion.advance(sample[0],energies,elapsed,sample[1])
                    if director:
                        director.advance(motion,energies,elapsed)
                        mode = director.mode
            classic = settings.PALETTES[palette].startswith('classic-')
            use_art = album_colors and not classic
            cover = covers.get(track[6]) if use_art and len(track)>6 else None
            frame = screen(player,sample,history,mode,palette,delay,offset,trace,motion,hints,
                           cinematic,cover,use_art,director)
            if menu:
                frame += menu.render(*os.get_terminal_size(),settings.MODES[mode],cover)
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
                    closing = key in (b'\r',b'\n',b'\x1b',b'q',b'o')
                    if key in (b'\r',b'\n'):
                        if not menu.save(args):
                            continue
                        settings.remember_mode(args,menu.values[0])
                        before_album = None
                    elif closing:
                        menu.values = list(menu.original)
                    else:
                        menu.change(key)
                    choice,lens,album_colors,offset,hints,cinematic = menu.values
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
                                 settings.PALETTES[palette],album_colors,offset,hints,cinematic)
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
                if key == b's':
                    offset = 0
                if key == b'f':
                    cinematic = not cinematic
                if key == b'a':
                    if style(settings.PALETTES[palette],album_colors)=='Album':
                        album_colors = False
                        if before_album is not None:
                            palette = before_album
                        before_album = None
                    else:
                        before_album = palette
                        palette = settings.PALETTES.index('natural')
                        album_colors = True
                if key == b'c':
                    palette = settings.PALETTES.index(next_color(settings.PALETTES[palette]))
                if key in (b'[',b']'):
                    offset = max(0,min(750,delay+(10 if key==b']' else -10))) - max(0,player.delay-PIPELINE_MS)
                if key in (b' ',b'n',b'p'):
                    player.command(key)
    finally:
        termios.tcsetattr(0,termios.TCSADRAIN,saved)
        print('\033[0m\033[?25h\033[?1049l',end='',flush=True)
        monitor.close()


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
