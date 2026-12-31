"""Discover PulseAudio playback streams and optional MPRIS controls."""
import json
import subprocess as sp
import time

from . import soloist

PREFIX = 'org.mpris.MediaPlayer2.'
PATH = '/org/mpris/MediaPlayer2'
INTERFACE = 'org.mpris.MediaPlayer2.Player'
EMPTY = (None,None)


def query(*args):
    try:
        return sp.check_output(args,stderr=sp.DEVNULL,text=True,timeout=1).strip()
    except (OSError,sp.SubprocessError,UnicodeError):
        return ''


def listing(kind):
    try:
        return json.loads(query('pactl','-f','json','list',kind) or '[]')
    except ValueError:
        return []


def streams():
    clients = {str(c['index']):c['properties'] for c in listing('clients')}
    for s in listing('sink-inputs'):
        s['properties'] = {**clients.get(str(s.get('client')),{}),**s['properties']}
        yield s


def aliases(s):
    props = s['properties']
    keys = ('application.process.binary','application.name','node.name','application.id')
    return list(dict.fromkeys(props[k] for k in keys if props.get(k)))


def priority(s):
    props = s['properties']
    node = props.get('node.name','')
    binary = props.get('application.process.binary')
    if node.startswith('spotifast.soloist.') and node.endswith('.output'):
        return 3
    if binary == 'spotifast':
        return 2
    return int(binary == 'soloist' and node == 'spotify')


def select_route(source, sinks, inputs, default=''):
    kind,_,name = source.partition(':')
    if kind in ('desktop','sink'):
        output = default if kind == 'desktop' else name
        for s in sinks:
            if output == s['name'] or output == str(s['index']):
                # Only monitor a known playback sink. Never default to a microphone.
                monitor = s.get('monitor_source')
                if not isinstance(monitor,str) or not monitor.endswith('.monitor'):
                    monitor = s['name']+'.monitor'
                return (monitor,s['index'])
        return EMPTY
    def score(s):
        if kind == 'soloist':
            return int(priority(s)==1)
        if kind == 'spotifast':
            return priority(s)
        if kind == 'stream':
            return int(str(s['index']) == name)
        return int(any(a.casefold()==name.casefold() for a in aliases(s)))
    matches = [s for s in inputs if score(s)]
    if not matches:
        return EMPTY
    chosen = max(matches,key=lambda s:(not s.get('corked'),score(s),s['index']))
    sink = chosen['sink']
    if kind == 'soloist':
        # The private EQ stream feeds the physical Bluetooth output.
        sink = next((s['sink'] for s in inputs if priority(s)==3 and not s.get('corked')),sink)
    return (chosen['index'],sink)


def capture_arg(source):
    if isinstance(source,int):
        return f'--monitor-stream={source}'
    return f'--device={source}'


def players():
    rows = query('busctl','--user','--list','--no-legend').splitlines()
    return [row.split()[0][len(PREFIX):] for row in rows if row.startswith(PREFIX)]


def describe():
    sinks = listing('sinks')
    if not sinks:
        raise SystemExit('No playback outputs found. Check pactl info and your audio server.')
    print('desktop  →',query('pactl','get-default-sink'))
    for s in sinks:
        print(f"  sink:{s['name']}  ({s['description']})")
    print('Playback streams')
    for s in streams():
        names = '  '.join('app:'+a for a in aliases(s))
        print(f"  stream:{s['index']}  {names}", ' soloist' if priority(s)==1 else ' spotifast' if priority(s) else '')
    print('MPRIS players:',', '.join(players()) or 'none')


def mpris_track(name):
    raw = query('busctl','--user','--json=short','call',PREFIX+name,PATH,
                'org.freedesktop.DBus.Properties','GetAll','s',INTERFACE)
    try:
        props = json.loads(raw)['data'][0]
        meta = props['Metadata']['data']
        title = meta.get('xesam:title',{}).get('data','') or name
        artist = ', '.join(meta.get('xesam:artist',{}).get('data',[]))
        length = meta.get('mpris:length',{}).get('data',0)//1000
        pos = props.get('Position',{}).get('data',0)//1000
        track = (props['PlaybackStatus']['data'],title,artist,'',pos,length)
        return track
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):
        return ()


def media(source,player,previous):
    if player == 'none':
        return None,()
    if player == 'spotifast' or (player == 'auto' and source == 'spotifast'):
        fields = query('spotifast','now-playing','--raw').split('\t')
        track = tuple(fields[:6]) if len(fields)>=6 else ()
        return 'spotifast',track
    if player == 'auto' and source.startswith(('stream:','sink:')):
        return None,()
    wanted = source[4:] if player == 'auto' and source.startswith('app:') else player
    candidates = []
    for name in players():
        if wanted != 'auto' and wanted.casefold() not in (name.casefold(),name.split('.')[0].casefold()):
            continue
        track = mpris_track(name)
        if track:
            candidates.append((name,track))
    active = [pair for pair in candidates if pair[1][0]=='Playing']
    if len(active)==1:
        return active[0]
    if not active:
        for name,track in candidates:
            if name == previous or (wanted!='auto' and len(candidates)==1):
                return name,track
    return None,()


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
    def __init__(self,source,player):
        self.source,self.player = source,player
        self.solo = None
        self.track,self.route,self.delay,self.control = (),EMPTY,0,None

    def command(self,key):
        name = self.control
        if name == 'soloist':
            snap = self.solo
            if not snap:
                return
            action = {b' ': 'pause' if snap.speed else 'play', b'n':'next',b'p':'prev'}[key]
            query(*snap.command[:2],action,*snap.command[2:])
        elif name == 'spotifast' and (self.player=='spotifast' or
                                      (self.player=='auto' and self.source=='spotifast')):
            query('spotifast',{b' ':'play-pause',b'n':'next',b'p':'previous'}[key])
        elif name:
            method = {b' ':'PlayPause',b'n':'Next',b'p':'Previous'}[key]
            query('busctl','--user','call',PREFIX+name,PATH,INTERFACE,method)

    def _select(self):
        source=self.source
        inputs=[] if source=='desktop' or source.startswith('sink:') else list(streams())
        if source in ('auto','soloist','spotifast'):
            route=select_route('soloist',[],inputs)
            stream=next((s for s in inputs if s['index']==route[0]),None)
            if stream and self.player in ('auto','soloist'):
                snap=soloist.current(stream,query)
                if snap and (source!='auto' or (snap.speed and not stream.get('corked'))):
                    return route,'soloist',snap.track,snap
            if source=='auto':
                source='desktop'
            elif source=='soloist' and self.player in ('auto','soloist'):
                return route,None,(),None
        if source == 'desktop':
            route = select_route(source,listing('sinks'),[],query('pactl','get-default-sink'))
        elif source.startswith('sink:'):
            route = select_route(source,listing('sinks'),[])
        else:
            route = select_route(source,[],inputs)
        control,track=media(source,self.player,self.control)
        return route,control,track,None

    def watch(self):
        check = 0
        while True:
            route,control,track,snap=self._select()
            if route != self.route or time.monotonic() >= check:
                self.delay = bluetooth_delay(route[1]) if route != EMPTY else 0
                check = time.monotonic()+5
            self.route,self.control,self.track,self.solo=route,control,track,snap
            time.sleep(.5)
