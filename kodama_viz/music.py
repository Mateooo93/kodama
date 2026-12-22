"""Causal audio features and animation clocks shared by the terminal views."""
from collections import deque
from math import exp, expm1, sqrt, tau
from statistics import median


def clamp(x):
    return min(1.,max(0.,x))


def ease(old, target, dt, rise, fall):
    return old+(target-old)*(-expm1(-dt/(rise if target>old else fall)))


class Motion:
    """All motion runs from the presented audio, including during mode switches."""
    def __init__(self):
        self.bands = [0.]*72
        self.tips = [0.]*72
        self.previous = [0.]*72
        self.accents = [0.]*72
        self.phase = self.spin = self.orbit = self.moon = self.rings = 0.
        self.pulse = self.floor = self.strength = self.flash = 0.
        self.age = 1.
        self.armed = True
        self.flux_floor = self.flux_error = 0.
        self.intervals = deque(maxlen=7)
        self.period = self.regularity = 0.
        self.drive = self.baseline = self.swell = self.density = 0.
        self.brightness = self.sustain = self.width = self.balance = 0.
        self.bounce = self.velocity = self.rhythm = 0.
        self.build = self.breakdown = self.drop = 0.
        self.beats = 0
        self.flow = 0.
        self.intensity = self.road = self.turn = 0.
        self.waves = deque(maxlen=4)
        self.travel = self.thrust = self.bank = self.pitch = 0.
        self.impact = self.level = self.reference = 0.
        self._sections = deque(maxlen=5)
        self._duration = self._sum = self._bass_peak = self._gap = 0.

    def _dynamics(self, loud, bass, onset, dt):
        # Compare short averages, so a single loud kick can't sustain a build.
        self._sum += loud*dt
        self._duration += dt
        if self._duration >= .4:
            self._sections.append(self._sum/self._duration)
            self._sum = self._duration = 0.
        if len(self._sections) == self._sections.maxlen:
            trend = sum(b-a > .015 for a,b in zip(self._sections,list(self._sections)[1:]))
            rise = self._sections[-1]-self._sections[0]
            self.build = ease(self.build,clamp(4*rise) if trend >= 3 else 0,dt,.28,.5)

        # A missing bass line can be meaningful even with strong vocals.
        # Wait longer than the current beat interval before calling it a break.
        self._bass_peak = max(bass,self._bass_peak*exp(-dt/10))
        threshold = max(.08,.38*self._bass_peak)
        wait = max(.85,1.55*self.period)
        self.drop *= exp(-dt/.42)
        if bass < threshold and self._bass_peak > .27:
            self._gap += dt
        else:
            if self._gap >= wait and onset > .19 and bass > .65*self._bass_peak:
                self.drop = clamp(1.7*onset)
            self._gap = 0.
        self.breakdown = ease(self.breakdown,float(self._gap >= wait),dt,.36,.09)

    def _timing(self):
        # Estimate recurring bass spacing only when several intervals agree.
        # Do not generate any predicted hits during a break.
        if .24 <= self.age <= 1.15:
            self.intervals.append(self.age)
        elif self.age > 1.15:
            self.intervals.clear()
        if len(self.intervals) >= 3:
            # Lock onto a tempo change after three consistent new intervals.
            recent = list(self.intervals)[-3:]
            if (self.period and max(recent)-min(recent) < .09*median(recent)
                    and abs(median(recent)-self.period) > .12*self.period):
                self.intervals = deque(recent,maxlen=7)
            typical = median(self.intervals)
            matches = [t for t in self.intervals if abs(t-typical)<.085*typical]
            self.regularity = len(matches)/len(self.intervals)
            self.period = sum(matches)/len(matches) if matches else 0.
        else:
            self.period = self.regularity = 0.

    def advance(self, levels, energy, dt, data=None):
        bass,mids,highs = energy
        dt = min(dt,.1)
        attack,release = -expm1(-dt/.038),-expm1(-dt/.18)
        edge = -expm1(-dt/.033)
        decay = exp(-dt/.13)
        flux = power = centroid = upper = 0.
        for i,v in enumerate(levels):
            self.bands[i] += (v-self.bands[i])*(attack if v>self.bands[i] else release)
            self.tips[i] += (v-self.tips[i])*edge
            change = max(0.,v-self.previous[i])
            self.accents[i] = max(decay*self.accents[i],clamp(change*3))
            flux += change
            if i>=45:
                upper += change
            power += v*v
            centroid += i*v*v
        self.previous = levels.copy()
        flux /= 72
        # Compare spectral changes against recent variation, not a fixed loudness.
        threshold = self.flux_floor+1.6*self.flux_error+.004
        accent = clamp((flux-threshold)*15)
        self.flux_error = ease(self.flux_error,abs(flux-self.flux_floor),dt,.35,.8)
        self.flux_floor = ease(self.flux_floor,flux,dt,.45,.65)
        # A cymbal can raise every treble band at once. Compress that sum
        # and soften both edges instead of flashing white for a single frame.
        sparkle = .72*upper/(upper+1.6)
        self.density = ease(self.density,accent,dt,.11,1.15)
        self.brightness = ease(self.brightness,centroid/(71*power+.00001),dt,.14,.32)
        self.sustain = ease(self.sustain,mids*(1-accent),dt,.35,.17)
        loud = .55*sqrt(power/72)+.45*max(energy)
        self.drive = ease(self.drive,loud,dt,.095,.34)
        self.baseline = ease(self.baseline,loud,dt,2.4,3.8)
        self.swell = ease(self.swell,clamp((self.drive-self.baseline)*3),dt,.22,.52)

        rms = loud
        if data is not None and len(data):
            # Decimated stereo samples keep this independent of overall volume.
            l2 = r2 = side = 0.
            for l,r in zip(data[::16],data[1::16]):
                l2 += l*l
                r2 += r*r
                side += (l-r)**2
            total = l2+r2+1e-8
            rms = sqrt((l2+r2)/(2*((len(data)+15)//16)))
            self.width = ease(self.width,sqrt(side/(2*total)),dt,.12,.27)
            self.balance = ease(self.balance,(r2-l2)/total,dt,.23,.23)

        onset = max(0.,bass-self.floor)
        self._dynamics(loud,bass,onset,dt)
        # Follow actual sample dynamics as well as compressed FFT peaks.
        self.reference = ease(self.reference,rms,dt,.55,2.4)
        self.level = ease(self.level,clamp(rms/(.018+1.65*self.reference)),dt,.032,.105)
        self.flash = ease(self.flash,max(sparkle,.44*self.drop),dt,.045,.16)
        self.floor = ease(self.floor,bass,dt,.19,.19)
        # A soft kick over a quiet bass line needs less contrast than a hit
        # in a dense mix. Keep a minimum level so quiet noise can't launch waves.
        threshold = min(.14,.075+.15*self.floor)
        punch = clamp(onset*.38/threshold)
        self.pulse = max(self.pulse*exp(-dt/.155),punch)
        self.impact = ease(self.impact,self.pulse,dt,.038,.105)
        # Keep each kick alive as it crosses the tunnel, even on a double hit.
        if self.waves:
            self.waves = deque(((age+dt, strength) for age,strength in self.waves
                               if age+dt < .72),maxlen=4)
        self.age += dt
        if onset < min(.06,.45*threshold):
            self.armed = True
        if self.armed and bass > .12 and onset > threshold and self.age > .20:
            self.armed = False
            self._timing()
            self.strength = punch
            self.age = 0.
            self.velocity += 7*self.strength
            self.beats += 1
            self.waves.append((0.,self.strength))
        if self.age > 1.2:
            self.regularity = 0.
        # Damped vertical kick. Substeps keep the trajectory stable at low FPS.
        steps = 1+int(dt*120)
        for _ in range(steps):
            self.velocity -= (116*self.bounce+11*self.velocity)*dt/steps
            self.bounce += self.velocity*dt/steps
        self.rhythm = ease(self.rhythm,self.regularity,dt,.4,.7)
        # Section energy combines loudness with rhythm and contrast. Quiet
        # passages can still have strong individual notes, even at low speed.
        force = clamp(1.52*self.drive + .32*self.density + .24*self.rhythm
                      + .17*self.level + .20*self.impact + .24*self.build + .32*self.drop
                      - .27*self.breakdown - .27)
        self.intensity = ease(self.intensity,force,dt,.40,1.05)
        if max(energy) < .0001:
            return
        # Road distance and steering phase are continuous through tempo changes.
        # Keep a cruising speed whenever audio is present, even through a rest
        # in the beat. Silence freezes the simulation above.
        self.road += dt*(.64+.47*self.intensity+.13*self.impact+.12*self.drop)
        self.turn += dt*(.58+2.55*self.intensity**1.5)
        speed = self.rhythm/max(.24,self.period or .6)
        # Modulate only the animation clocks, never the timestamps or FFT.
        dt *= (.55+.65*self.level)*(1+.18*self.build+.22*self.drop-.35*self.breakdown)
        # Integrate velocity instead of moving the camera directly on each onset.
        velocity = .12*self.drive + .13*mids + .38*self.impact + .15*self.drop
        self.thrust = ease(self.thrust,velocity,dt,.064,.18)
        self.flow += dt*(.18+.82*self.drive+.38*self.sustain+.24*self.impact)
        self.travel = (self.travel+dt*.31*self.thrust) % 1
        self.bank = ease(self.bank,self.balance,dt,.38,.38)
        self.pitch = ease(self.pitch,self.brightness,dt,.24,.31)
        self.phase = (self.phase+dt*(.81*bass+1.74*mids+.68*highs+.85*self.pulse
                                    +.35*speed+.7*self.density)) % tau
        self.spin = (self.spin+dt*(.7*bass+1.4*mids+.52*highs+.72*self.pulse)) % (12*tau)
        self.orbit = (self.orbit+dt*(1.15*self.drive+.38*speed+.52*self.sustain)) % (4*tau)
        self.moon = (self.moon+dt*(2.5*self.drive+1.7*highs+1.2*self.flash)) % tau
        self.rings = (self.rings+dt*(1.2*mids+1.4*highs+2*self.pulse)) % (4*tau)
