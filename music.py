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

    def _timing(self):
        # Estimate recurring bass spacing only when several intervals agree.
        # Do not generate any predicted hits during a break.
        if .24 <= self.age <= 1.15:
            self.intervals.append(self.age)
        elif self.age > 1.15:
            self.intervals.clear()
        if len(self.intervals) >= 3:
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
        decay = exp(-dt/.13)
        flux = power = centroid = upper = 0.
        for i,v in enumerate(levels):
            self.bands[i] += (v-self.bands[i])*(attack if v>self.bands[i] else release)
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
        self.flash = max(self.flash*exp(-dt/.105),clamp(upper*.42))
        self.density = ease(self.density,accent,dt,.11,1.15)
        self.brightness = ease(self.brightness,centroid/(71*power+.00001),dt,.14,.32)
        self.sustain = ease(self.sustain,mids*(1-accent),dt,.35,.17)
        loud = .55*sqrt(power/72)+.45*max(energy)
        self.drive = ease(self.drive,loud,dt,.095,.34)
        self.baseline = ease(self.baseline,loud,dt,2.4,3.8)
        self.swell = ease(self.swell,clamp((self.drive-self.baseline)*3),dt,.22,.52)

        if data is not None:
            # Decimated stereo samples keep this independent of overall volume.
            l2 = r2 = side = 0.
            for l,r in zip(data[::16],data[1::16]):
                l2 += l*l
                r2 += r*r
                side += (l-r)**2
            total = l2+r2+1e-8
            self.width = ease(self.width,sqrt(side/(2*total)),dt,.12,.27)
            self.balance = ease(self.balance,(r2-l2)/total,dt,.23,.23)

        onset = max(0.,bass-self.floor)
        self.floor = ease(self.floor,bass,dt,.19,.19)
        self.pulse = max(self.pulse*exp(-dt/.155),clamp(onset*2.7))
        self.age += dt
        if onset < .06:
            self.armed = True
        if self.armed and onset > .14 and self.age > .20:
            self.armed = False
            self._timing()
            self.strength = clamp(onset*2.8)
            self.age = 0.
            self.velocity += 7*self.strength
        if self.age > 1.2:
            self.regularity = 0.
        # Damped vertical kick. Substeps keep the trajectory stable at low FPS.
        steps = 1+int(dt*120)
        for _ in range(steps):
            self.velocity -= (116*self.bounce+11*self.velocity)*dt/steps
            self.bounce += self.velocity*dt/steps
        self.rhythm = ease(self.rhythm,self.regularity,dt,.4,.7)
        if max(energy) < .0001:
            return
        speed = self.rhythm/max(.24,self.period or .6)
        self.phase = (self.phase+dt*(.81*bass+1.74*mids+.68*highs+.85*self.pulse
                                    +.35*speed+.7*self.density)) % tau
        self.spin = (self.spin+dt*(.7*bass+1.4*mids+.52*highs+.72*self.pulse)) % (12*tau)
        self.orbit = (self.orbit+dt*(1.15*self.drive+.38*speed+.52*self.sustain)) % (4*tau)
        self.moon = (self.moon+dt*(2.5*self.drive+1.7*highs+1.2*self.flash)) % tau
        self.rings = (self.rings+dt*(1.2*mids+1.4*highs+2*self.pulse)) % (4*tau)
