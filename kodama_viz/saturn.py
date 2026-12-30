"""Orthographic gas giant with a rotating cloud map and projected rings."""
from math import atan2, cos, hypot, sin, sqrt, tau
from functools import lru_cache

from .halo import DOTS, ramp, columns
from .music import Motion

# Shadow, terminator, cloud belts and the sunlit pole.
COLORS = (
    ((30,22,57),(77,51,106),(172,92,122),(227,148,103),(251,199,136),(255,241,207)),
    ((14,29,59),(26,60,104),(36,120,152),(62,182,179),(146,228,201),(232,255,224)),
    ((48,20,43),(105,33,58),(170,53,40),(237,104,53),(255,170,75),(255,233,174)),
)
INK = [ramp(c,38) for c in COLORS]
FILL = [ramp(c,48) for c in COLORS]


@lru_cache(maxsize=3)
def stars(w,h):
    return [(int((i*.618034 % 1)*w), int((i*.414214 % 1)*h), i)
            for i in range(1,1+w*h//45)]


def globe(u,v,z,opening,tilt,phase):
    # Transform the visible hemisphere into equatorial coordinates. Clouds
    # curve over the limb as their longitude passes the camera.
    lat = v*tilt-z*opening
    lon = atan2(u,z*tilt+v*opening)-phase
    turbulence = .024*sin(4*lon+9*lat)+.011*sin(9*lon-14*lat)
    belt = lat + turbulence
    cloud = 9*sin(17*belt)+5*sin(37*belt+.8)+3*cos(61*belt)
    # A pale oval storm carried round by the surface.
    storm = max(0.,1-32*(1-cos(lon+.6))-145*(lat+.14)**2)
    light = max(0.,.61*z-.62*u-.49*v)
    edge = (1-z)**3
    shadow = 14 if 0 < lat < .10 else 0
    return min(100,max(0,round(10+light**.65*(78+cloud+21*storm-shadow)+19*edge)))


def camera(w,h,aspect,bass,m):
    """Blend a drifting ellipse and a figure eight, with a damped kick."""
    orbit = m.orbit + m.sweep/16
    mix = min(1.,m.rhythm*.72+m.density*.48)
    sway = .36+.34*m.drive+.22*m.width
    x = sway*sin(orbit)+.21*m.bank+.10*sin(2*orbit)
    y = (.25*((1-mix)*cos(orbit)+mix*sin(2*orbit))
         -.48*m.bounce+.11*sin(orbit/2)-.39*m.lift)
    # Broad mixes roll the ring plane. A brighter passage opens it out.
    roll = -.26+(.21+.21*m.width+.13*m.density)*sin(orbit*.75)
    roll += .14*sin(2*orbit)*m.sustain+.16*m.bounce
    # Rock the disk every four beats, but open it on individual attacks.
    roll += .14*m.rhythm*sin(m.sweep/4)
    opening = (.24+.24*m.brightness+.138*sin(orbit+.5)+.07*m.swell
               +.075*m.snare+.08*m.recoil)
    # Fit the projected ellipse, the globe, and the moon even at maximum roll.
    ring_w = 2.12*hypot(cos(roll),opening*sin(roll))
    ring_h = 2.12*hypot(sin(roll),opening*cos(roll))
    radius = min(w*.179,h*aspect*.316)
    radius *= .86+.08*bass+.074*m.pulse+.14*m.swell+.068*sin(orbit*.5)+.07*m.recoil
    radius = min(radius,(w-1)/2/(max(1.99,ring_w)+abs(x)),
                 (h-1)*aspect/2/(max(1.,ring_h)+abs(y)))
    return radius,(w-1)/2+radius*x,(h-1)/2+radius*y/aspect,roll,opening


def render(w,h,energy,palette,motion=None,aspect=2.):
    bass,mids,air = energy
    motion = motion or Motion()
    phase,pulse = motion.spin+motion.sweep/8,motion.pulse
    ink,fill = palette if isinstance(palette,tuple) else (INK[palette],FILL[palette])
    radius,cx,cy,angle,opening = camera(w,h,aspect,bass,motion)
    c,s = cos(angle),sin(angle)
    tilt = sqrt(1-opening**2)
    sky = {}
    for x,y,i in stars(w,h):
        glow = (.5+.5*cos(i*4.3+phase*2))**3
        sky[x,y] = ink[int(13+glow*(22+40*air+20*motion.flash))]+('✦' if i%13==0 else '·')

    # Two independent shaded samples per terminal cell for the globe.
    planet = {}
    for y in range(h):
        dy = (y-cy)*aspect/radius
        if abs(dy) > 1+aspect/radius:
            continue
        for x in range(max(0,int(cx-radius)),min(w,int(cx+radius)+1)):
            dx = (x-cx)/radius
            pair = []
            for py in (dy-.25*aspect/radius,dy+.25*aspect/radius):
                depth = 1-dx*dx-py*py
                if depth < 0:
                    pair.append(None)
                else:
                    pair.append(globe(dx*c+py*s,py*c-dx*s,sqrt(depth),opening,tilt,phase))
            if pair != [None,None]:
                planet[x,y] = pair

    # Ring paths are sampled at Braille resolution. The far side disappears
    # behind the planet. A dark division separates the two brightest belts.
    rings = {}
    count = max(64,round(radius*18))
    belts = [(1.26,34),(1.36,51),(1.45,69),(1.55,85),(1.65,66),
             (1.87,87),(1.95,62),(2.12,45)]
    if radius < 13:
        belts = belts[::2]+[belts[-1]]
    for j in range(count):
        a = tau*j/count
        ca,sa = cos(a),sin(a)
        u,v = ca,sa*opening
        dx,dy = (u*c-v*s)*radius,(u*s+v*c)*radius/aspect
        for k,(distance,tone) in enumerate(belts):
            if sa < 0 and distance*distance*(u*u+v*v) < 1:
                continue
            x = round(2*cx+.5+2*dx*distance)
            y = round(4*cy+1.5+4*dy*distance)
            if not (0 <= x < 2*w and 0 <= y < 4*h):
                continue
            pos = x//2,y//4
            if sa < 0 and pos in planet:
                continue
            gleam = (.5+.5*cos(3*a-motion.rings*(6-k/4)-motion.sweep*.5))**7
            shade = min(100,int(tone*(.76-.17*ca)+gleam*(22+28*mids)+pulse*10
                                +18*motion.accents[k*9]))
            bits,old = rings.get(pos,(0,0))
            rings[pos] = bits | DOTS[x%2][y%4],max(old,shade)

    # A small moon orbits on a different plane and crosses the limb.
    orbit = motion.moon+.4+motion.sweep/8
    mx = round(cx+radius*1.99*cos(orbit))
    my = round(cy+radius*(.54*sin(orbit)+.37*cos(orbit))/aspect)
    field = columns(ink,w)
    rows = []
    for y in range(h):
        row = []
        last_bg = None
        for x in range(w):
            pos = x,y
            top,bottom = planet.get(pos,(None,None))
            bg = None
            if pos == (mx,my) and (sin(orbit)>0 or pos not in planet):
                glyph = ink[99]+'●'
                bg = bottom
            elif pos in rings:
                bits,shade = rings[pos]
                if pos in planet:
                    bg = int(.34*(bottom or top or 0))
                glyph = field[x][shade]+chr(0x2800+bits)
            elif top is not None:
                glyph,bg = ink[top]+'▀',bottom
            elif bottom is not None:
                glyph = ink[bottom]+'▄'
            else:
                glyph = sky.get(pos,' ')
            if bg != last_bg:
                row.append(fill[bg] if bg is not None else '\033[49m')
                last_bg = bg
            row.append(glyph)
        if last_bg is not None:
            row.append('\033[49m')
        rows.append(''.join(row))
    return rows
