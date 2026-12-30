"""Audio-driven ring rendered with truecolour light and Braille subpixels."""
from functools import lru_cache
import math
from .music import Motion
from math import cos, sin, tau

# Light ramps are separate from the other views so the core can approach white.
RAMPS = (
    ((22,21,34),(56,35,102),(115,68,218),(224,98,203),(255,167,119),(255,247,218)),
    ((17,28,37),(16,63,86),(16,135,166),(62,209,187),(173,252,174),(248,255,229)),
    ((32,21,24),(88,33,40),(185,55,33),(250,119,38),(255,201,87),(255,250,218)),
)
DOTS = ((1,2,4,64),(8,16,32,128))


def ramp(stops, code):
    colors = []
    for value in range(101):
        i = min(4,value//20)
        t = value/20-i
        rgb = tuple(round(a+(b-a)*t) for a,b in zip(stops[i],stops[i+1]))
        colors.append(f'\033[{code};2;%d;%d;%dm' % rgb)
    return colors


INK = [ramp(stops,38) for stops in RAMPS]
GLOW = [ramp(stops,48) for stops in RAMPS]


@lru_cache(maxsize=3)
def geometry(w,h,aspect):
    # Terminal cells are taller than wide. Work in units of one dot horizontally.
    scale = min(w-1,(h-1)*aspect)
    count = max(96,math.ceil(scale*tau*1.35))
    directions = []
    for i in range(count):
        a = i*tau/count
        # Mirrored spectrum with bass at the base, treble at the crown.
        band = min(i/count,1-i/count)*142
        j = min(70,int(band))
        directions.append((a,sin(a)*scale,cos(a)*scale*2/aspect,j,band-j))
    field = []
    for y in range(h):
        dy = (y-(h-1)/2)*2*aspect/scale
        for x in range(max(0,int(w/2-.56*scale)),min(w,math.ceil(w/2+.56*scale))):
            dx = (x-(w-1)/2)*2/scale
            r = math.hypot(dx,dy)
            if .28 < r < 1.1:
                field.append((x,y,r,round(math.atan2(dx,dy)*count/tau)%count))
    return scale,directions,field


def lit_shade(shade, glow):
    # Terminal backgrounds fill the whole cell, including the gaps between
    # Braille dots. Light only the dots and leave headroom for highlights.
    if not glow:
        return shade
    return shade + (100 - shade) * glow // 112


def columns(ink,width):
    ramps = getattr(ink,'ramps',None)
    if not ramps:
        return [ink]*width
    return [ramps[round(x*(len(ramps)-1)/max(1,width-1))] for x in range(width)]


def render(w,h,levels,energy,palette,motion=None,aspect=2.):
    if motion is None:
        motion = Motion()
        motion.bands = levels
    scale,directions,field = geometry(w,h,aspect)
    bass,mids,air = energy
    phase = motion.phase + motion.sweep/10
    pulse = motion.pulse
    bands = motion.bands
    # Opposite sides flex together, trading height for width across the beat.
    # The fast expansion only comes from a real hit, even on a locked pulse.
    radius = .49+.14*bass+.064*pulse+.039*motion.swell+.078*motion.lift
    radius += .106*motion.recoil
    flex = .03*motion.tone+.058*motion.rhythm+.034*motion.intensity
    bend = motion.sweep + .44*motion.bank
    echoes = []
    if scale > 18:
        for age, strength in motion.waves:
            f = age/.46
            if f < 1:
                echoes.append((.59+.47*f,int(10+55*(1-f)**2*strength)))
    # Keep a bright, continuous inner rim. Weave two finer filaments around it.
    cells = {}
    surface = []
    def dot(dx,dy,shade):
        x,y = round(w-.5+dx),round(h*2-.5+dy)
        if 0 <= x < w*2 and 0 <= y < h*4:
            pos = x//2,y//4
            bits,old = cells.get(pos,(0,0))
            cells[pos] = bits | DOTS[x%2][y%4],max(old,shade)

    for angle,dx,dy,i,t in directions:
        amp = bands[i]+(bands[i+1]-bands[i])*t
        lobes = motion.brightness
        wave = (1-lobes)*sin(3*angle-2*phase)+lobes*sin(7*angle-3*phase)
        twist = sin(5*angle+3*phase)
        flare = (.5+.5*cos(2*angle-2*phase))**5
        rim = radius + flex*cos(2*angle-bend) + .075*mids*wave + .033*air*twist
        corona = rim+.025+amp*(.141+.085*wave+.045*twist)
        corona += .05*motion.accents[i]+.055*motion.strike*amp
        surface.append((rim,corona,flare))
        dot(dx*rim,dy*rim,int(75+18*flare+6*pulse))
        # Two opposed highlights thicken as they sweep over the rim.
        if flare > .42 and scale >= 28:
            inner = rim - (1.3+1.6*air*flare)/scale
            dot(dx*inner,dy*inner,int(59+40*flare))
        if scale >= 15:
            strand = rim-.067+(.035+.076*mids)*wave
            dot(dx*strand,dy*strand,int(33+23*mids+19*flare))
            dot(dx*corona,dy*corona,int(27+34*amp+16*flare))
            if scale > 31:
                fringe = rim+.031+.088*amp*twist
                dot(dx*fringe,dy*fringe,int(38+28*amp))
        for echo, shade in echoes:
            dot(dx*echo,dy*echo,shade)

    # Stable particle identities prevent random flicker. Each one follows a band.
    if scale > 16:
        for i in range(min(160,int(scale*1.7))):
            angle = i*2.399963+phase
            fraction = (i*.754878+phase/tau*2)%1
            r = radius+.09+.28*fraction
            strength = bands[(i*17)%72]*sin(math.pi*fraction)
            if strength > .12:
                dot(scale*r*sin(angle),scale*r*cos(angle)*2/aspect,
                    int(14+strength*(40+26*air+20*motion.flash)))

    # Short, tapered arcs drift on the inside of the ring.
    if scale >= 28 and mids > .06:
        for i in range(3):
            orbit = radius-.132+.024*sin(phase+i*2)
            steps = max(3,int(scale*.36))
            for j in range(steps):
                fraction = j/steps
                a = i*tau/3-phase+fraction*.93
                dot(orbit*scale*sin(a),orbit*scale*cos(a)*2/aspect,
                    int(16+82*mids*(1-fraction)**2))

    # Taper the light on the filaments without painting an opaque ring.
    for x,y,r,index in field:
        if (x,y) not in cells:
            continue
        rim,corona,flare = surface[index]
        d = abs(r-rim)
        if d > .23:
            continue
        glow = (34+15*flare+10*pulse)/(1+(d/.049)**2)
        glow += (5+7*mids)/(1+((r-corona)/.063)**2)
        bits,shade = cells[x,y]
        cells[x,y] = bits,lit_shade(shade,int(glow))

    lines = []
    ink = palette[0] if isinstance(palette,tuple) else INK[palette]
    field = columns(ink,w)
    for y in range(h):
        row = []
        last_fg = None
        for x in range(w):
            point = cells.get((x,y))
            if point:
                bits,shade = point
                color = field[x][shade]
                if color != last_fg:
                    row.append(color)
                    last_fg = color
                row.append(chr(0x2800+bits))
            else:
                row.append(' ')
        lines.append(''.join(row))
    return lines
