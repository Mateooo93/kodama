#!/usr/bin/env python3
"""Kodama • a live terminal companion for Spotifast."""
import argparse
import fcntl
import struct
import halo
import saturn
from music import Motion
import array
import ctypes as ct
import json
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


def query(*args):
    try:
        return sp.check_output(args, stderr=sp.DEVNULL, text=True, timeout=1).strip()
    except (OSError, sp.SubprocessError):
        return ''


def listing(kind):
    return json.loads(query('pactl', '-f', 'json', 'list', kind) or '[]')


def target(inputs, clients):
    owners = {str(c['index']): c['properties'].get('application.process.binary')
              for c in clients}

    def priority(s):
        name = s['properties'].get('node.name', '')
        if name.startswith('spotifast.soloist.') and name.endswith('.output'):
            return 3
        binary = owners.get(str(s.get('client')))
        if binary == 'spotifast':
            return 2
        if binary == 'soloist' and name == 'spotify':
            return 1
        return 0

    best = max(inputs, key=lambda s: (priority(s), not s.get('corked')), default=None)
    return best if best and priority(best) else None


def bluetooth_delay(sink):
    for s in listing('sinks'):
        if str(s['index']) != str(sink):
            continue
        device = s['properties'].get('api.bluez5.path')
        if not device:
            break
        for path in query('busctl', '--list', 'tree', 'org.bluez').splitlines():
            if path.startswith(device + '/') and '/fd' in path:
                delay = query('busctl', 'get-property', 'org.bluez', path,
                              'org.bluez.MediaTransport1', 'Delay')
                if delay.startswith('q '):
                    return round(int(delay.split()[1]) / 10)
    return 0


class Player:
    track = ()
    route = (None, None)
    delay = 0

    def watch(self):
        # Keep IPC off the render path, including during Bluetooth reconnects.
        refresh = 0
        while True:
            fields = query('spotifast', 'now-playing', '--raw').split('\t')
            self.track = fields if len(fields) >= 6 else ()
            if time.monotonic() >= refresh:
                stream = target(listing('sink-inputs'), listing('clients'))
                route = (stream['index'], stream['sink']) if stream else (None, None)
                if route != self.route or time.monotonic() >= getattr(self, 'check', 0):
                    self.delay = bluetooth_delay(route[1]) if stream else 0
                    self.check = time.monotonic() + 5
                self.route = route
                refresh = time.monotonic() + 1
            time.sleep(.45)


class Spectrum:
    def __init__(self):
        lib = ct.CDLL('libfftw3f.so.3')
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
            self.bands.append((lo, hi, (hz/160)**.26))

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
            self.audio = bytearray(N*8)
            self.retry = now + 1
            self.last = now
            if route[0] is not None:
                self.process = sp.Popen(['parec', '--raw', '--format=float32le',
                    '--rate=48000', '--channels=2', '--latency-msec=10',
                    '--monitor-stream=' + str(route[0])], stdout=sp.PIPE, stderr=sp.DEVNULL)
                os.set_blocking(self.process.stdout.fileno(), False)
        if self.process:
            chunk = self.process.stdout.read()
            if chunk:
                self.last = now
                self.audio.extend(chunk)
                del self.audio[:max(0, len(self.audio)-N*8)//8*8]
            if now - self.last < .085:
                return array.array('f', self.audio[:N*8])
        return None


def color(rgb):
    return '\033[38;2;%d;%d;%dm' % rgb


def gradient(stops):
    result = []
    for i in range(101):
        t = i*(len(stops)-1)/100
        j = min(int(t), len(stops)-2)
        result.append(color(tuple(round(a+(b-a)*(t-j)) for a,b in zip(stops[j], stops[j+1]))))
    return result


PALETTES = [
    gradient([(53,57,99),(103,91,224),(185,123,255),(255,129,143),(255,226,169)]),
    gradient([(30,60,78),(21,125,155),(41,204,182),(148,247,153),(242,255,194)]),
    gradient([(80,44,55),(168,56,69),(251,90,51),(255,173,68),(255,244,208)])]
WHITE = color((246,240,229))
DIM = color((139,145,167))
MODES = ['ECLIPSE', 'HALO', 'STEREO', 'DUSK', 'STEADY', 'SATURN']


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
            grid[mid-y][x] = pal[shade] + '░'
            if y:
                grid[mid+y][x] = pal[shade//2]+'░'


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


def draw(w, h, levels, data, history, mode, pal, trace=None, motion=None):
    if mode == 5:
        return saturn.render(w,h,energy(levels),PALETTES.index(pal),motion,cell_aspect())
    if mode == 1:
        return halo.render(w,h,levels,energy(levels),PALETTES.index(pal),motion,cell_aspect())
    grid = [[' ']*w for _ in range(h)]
    mid = h//2
    if mode in (0,4):
        for x in range(w):
            p = abs((2*x+1)/w-1)*71
            i = int(p)
            v = levels[i]+(levels[min(71,i+1)]-levels[i])*(p-i)
            height = round(v*(mid-1))
            tint = 0
            if motion:
                # The two Eclipse variants keep identical spectral heights.
                tint = (17*motion.accents[i]+5*motion.flash if mode == 0
                        else 10*motion.sustain+6*motion.brightness)
            for y in range(height+1):
                intensity = min(100,int(10 + 87*y/max(1,mid-1)+tint))
                edge = y == height and height > 0
                glyph = '▀' if edge else ' ░▒▓█'[min(4,1+int(3*y/max(1,height)))]
                grid[mid-y][x] = pal[min(100,intensity+24*edge)] + glyph
                if y:
                    grid[mid+y][x] = pal[intensity//2] + ('·' if edge else '░▒'[y%2])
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
            grid[y][x] = pal[int(peak*(i/len(data))**exposure)] + '·:+✦'[i//1024]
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
    # Reserve the left edge so the toggle stays visible at every supported size.
    toggle = 'h hide controls' if visible else 'h show controls'
    shortcuts = ''
    if visible:
        for item in ('1–6 view', 'q quit', 'm cycle', 'c color', '[] sync',
                     's auto', 'space play/pause', 'p/n prev/next'):
            candidate = (shortcuts+'  '+item).strip()
            if len(candidate)+1+len(toggle) <= width:
                shortcuts = candidate
    gap = min(2,width-len(toggle)-len(shortcuts))
    return pal[78]+toggle+DIM+(" "*gap+shortcuts).ljust(width-len(toggle))


def screen(player, sample, history, mode, palette, delay, offset, trace, motion, hints):
    w,h = os.get_terminal_size()
    w -= 4
    if w < 32 or h < 12:
        return '\033[H\033[2JResize to 36 × 12'
    pal = PALETTES[palette]
    track = player.track
    status = track[0].upper() if track else 'WAITING'
    sync = 'AUTO' if not offset else f'TRIM {offset:+d}'
    right = f'{status}  /  {sync} {delay} ms'
    if len(right)+len(MODES[mode])+1 > w:
        right = f'{sync} {delay} ms'
    left = '◢ KODAMA   ' + MODES[mode]
    rows = [pal[80]+left.ljust(w-len(right))+DIM+right if w >= len(left)+len(right)+1
            else pal[80]+MODES[mode]+DIM+right.rjust(w-len(MODES[mode]))]
    title = 'Play a song locally in Spotifast'
    progress = pal[0]+'─'*w
    if track:
        title = track[1]+'  /  '+track[2]
        try:
            pos,total = map(int,track[4:6])
            progress = position_bar(w,pos,total,pal)
        except ValueError:
            pass
    rows += ['', WHITE+'\033[1m'+clip(title,w)+'\033[22m']
    if sample:
        rows += draw(w,h-8,*sample,history,mode,pal,trace,motion)
    else:
        body = ['']*(h-8)
        body[len(body)//2] = DIM+clip('Waiting for local Spotifast audio',w).center(w)
        rows += body
    rows += [progress,'',controls(w,hints,pal)]
    return '\033[H\033[K'+''.join(f'\033[{i};1H\033[K  '+row for i,row in enumerate(rows,2))


def run(offset, mode):
    player, monitor, fft = Player(), Monitor(), Spectrum()
    threading.Thread(target=player.watch,daemon=True).start()
    history, queue = deque(maxlen=24), deque(maxlen=64)
    palette = 0
    hints = True
    motion = Motion()
    trace = None
    last = time.monotonic()
    presented = None
    track_id = None
    silence = array.array('f',[0.])*(2*N)
    sample = previous = None
    saved = termios.tcgetattr(0)
    try:
        tty.setcbreak(0)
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
                queue.clear()
                history.clear()
                presented = None
                motion = Motion()
                fft.levels = [0.]*72
                trace = None
                sample = None
            data = monitor.read(route, now)
            current = None
            if data is not None and (max(data) > .00001 or min(data) < -.00001):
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
                    motion.advance(sample[0],energy(sample[0]),elapsed,sample[1])
            frame = screen(player,sample,history,mode,palette,delay,offset,trace,motion,hints)
            if frame != previous:
                sys.stdout.write('\033[?2026h'+frame+'\033[?2026l')
                sys.stdout.flush()
                previous = frame
            if select.select([0],[],[],max(0,now+FRAME-time.monotonic()))[0]:
                key = os.read(0,1)
                if key in (b'q',b'\x1b',b''):
                    break
                if key in (b'h',b'?'):
                    hints = not hints
                if key == b'm':
                    mode = (mode+1)%len(MODES)
                if key.isdigit() and 1 <= int(key) <= len(MODES):
                    mode = int(key)-1
                if key == b's':
                    offset = 0
                if key == b'c':
                    palette = (palette+1)%3
                if key in (b'[',b']'):
                    offset = max(0,min(750,delay+(10 if key==b']' else -10))) - max(0,player.delay-PIPELINE_MS)
                if key in (b' ',b'n',b'p'):
                    query('spotifast',{b' ':'play-pause',b'n':'next',b'p':'previous'}[key])
    finally:
        termios.tcsetattr(0,termios.TCSADRAIN,saved)
        print('\033[0m\033[?25h\033[?1049l',end='',flush=True)
        monitor.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offset', type=int, default=0, help='adjust automatic sync by signed milliseconds')
    parser.add_argument('--mode',choices=[m.lower() for m in MODES],default='eclipse')
    args = parser.parse_args()
    if not (os.isatty(0) and os.isatty(1)):
        parser.error('run in an interactive terminal')
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    try:
        run(args.offset, MODES.index(args.mode.upper()))
    except KeyboardInterrupt:
        pass
