"""Make the sounds of work: axe, falling tree, stone, clay, metal, saw, scraper and furnace.

They are computed here from noise and decaying tones, so there is nothing to license or download.

- A struck thing is a few decaying tones on a very short click. The tones say what was hit: low
  and dead for a trunk, high and dry for stone, long and ringing for an anvil.
- Splitting and creaking wood is a run of tiny slips through the wood's own tones. A smooth
  noise there sounds like wind.
- Blows repeat every second or so. Each has several takes, and the client also shifts the pitch,
  because a repeated identical sample is heard at once as a machine.
- Every take ends in silence and stays under PEAK. Loudness is set by the loudest twentieth of a
  second, which is what a listener compares, not by the average of a mostly silent file.
"""

from array import array
from math import cos, exp, pi, sin, sqrt, tanh, tau
from pathlib import Path
from random import Random
import struct
import sys

RATE = 32000
PEAK = .82
# How many takes of each, and its loudest twentieth of a second. How loud each plays in the
# world is the world's own choice, in its art data.
TAKES = {"chop": (5, .26), "crack": (3, .24), "rush": (2, .20), "thump": (3, .30), "stone": (5, .22), "dig": (4, .20),
         "metal": (4, .22), "saw": (3, .17), "scrape": (3, .15), "roar": (1, .16)}


def silence(seconds):
    return [0.]*int(RATE*seconds)


def tone(out, at, hertz, decay, level, phase=0.):
    """A tone that starts at once and loses two thirds of its strength every `decay` seconds."""
    start = int(at*RATE)
    turn, keep = cos(tau*hertz/RATE), exp(-1./(decay*RATE))
    a, b = level*sin(phase), level*sin(phase - tau*hertz/RATE)/keep
    for i in range(start, min(len(out), start + int(7*decay*RATE))):
        out[i] += a
        a, b = 2*keep*turn*a - keep*keep*b, a


def band(noise, hertz, width):
    """Keep what lies near one pitch."""
    r = exp(-pi*width/RATE)
    gain, a1, a2 = (1 - r)*sqrt(1 - 2*r*cos(2*tau*hertz/RATE) + r*r), 2*r*cos(tau*hertz/RATE), r*r
    y1 = y2 = 0.
    out = []
    for x in noise:
        y = gain*x + a1*y1 - a2*y2
        out.append(y)
        y1, y2 = y, y1
    return out


def low(noise, hertz):
    k = 1 - exp(-tau*hertz/RATE)
    y, out = 0., []
    for x in noise:
        y += k*(x - y)
        out.append(y)
    return out


def high(noise, hertz):
    return [x - y for x, y in zip(noise, low(noise, hertz))]


def hiss(rng, seconds):
    return [rng.uniform(-1., 1.) for _ in range(int(RATE*seconds))]


def add(out, at, sound, level=1.):
    start = int(at*RATE)
    for i in range(max(0, -start), min(len(sound), len(out) - start)):
        out[start + i] += level*sound[i]


def burst(rng, seconds, decay, attack=.0004):
    """A puff of noise with a sharp front."""
    return [x*min(1., i/(attack*RATE + 1))*exp(-i/(decay*RATE)) for i, x in enumerate(hiss(rng, seconds))]


def snap(out, rng, at, level, pitch=1.):
    """One fibre or twig giving way."""
    add(out, at, high(burst(rng, .03, .0035), 700*pitch), .8*level)
    for hertz, decay, share in ((640, .010, .5), (1430, .007, .4), (2600, .004, .3)):
        tone(out, at, hertz*pitch*rng.uniform(.85, 1.2), decay, share*level)


def chop(rng, take):
    out, body = silence(.46), rng.uniform(.90, 1.12)
    add(out, 0., low(burst(rng, .02, .0022), 6500), .75)
    for hertz, decay, level in ((118, .055, .75), (187, .046, .85), (342, .030, .55), (596, .019, .42), (985, .011, .30), (1720, .006, .22)):
        tone(out, .0006, hertz*body*rng.uniform(.97, 1.03), decay*rng.uniform(.85, 1.15), level, rng.uniform(0., .6))
    # The edge bites and tears, then chips patter down.
    add(out, .001, band(burst(rng, .09, .016), 1500*body, 1500), 2.6)
    for _ in range(rng.choice((2, 3, 4))):
        snap(out, rng, rng.uniform(.10, .33), rng.uniform(.02, .06), 1.5)
    return out


def creak(rng, seconds, slow, fast):
    """Wood under strain slips in tiny steps. The steps quicken as it gives."""
    steps, at, n = silence(seconds), .02, 0
    while at < seconds - .05:
        along = at/seconds
        rate = slow + (fast - slow)*along**1.5 + 9*sin(11*along)
        steps[int(at*RATE)] = rng.uniform(.5, 1.)*(1 if n % 2 else -.7)*sin(pi*along)**.6
        at += 1/rate*rng.uniform(.80, 1.25)
        n += 1
    voices = [band(steps, hertz*rng.uniform(.93, 1.07), width) for hertz, width in ((310, 55), (690, 80), (1240, 130), (2150, 260))]
    return [22*(a + .8*b + .55*c + .3*d) for a, b, c, d in zip(*voices)]


def crack(rng, take):
    out = silence(2.1)
    # One loud break carries far. The rest follows it unevenly.
    snap(out, rng, 0., 1.5, .75)
    for hertz, decay, level in ((165, .06, .8), (410, .035, .7), (880, .018, .5)):
        tone(out, .0005, hertz*rng.uniform(.92, 1.08), decay, level)
    at = .10
    while at < 1.75:
        snap(out, rng, at, rng.uniform(.10, .55), rng.uniform(.7, 1.3))
        at += rng.uniform(.05, .28)
    add(out, .12, creak(rng, 1.9, 24, 78), .8)
    return out


def rush(rng, take):
    """Leaves and air as the crown comes down. It ends at its loudest, on the ground."""
    seconds = 2.4
    air = hiss(rng, seconds)
    leaves, rumble = band(air, 2300, 2600), low(air, 240)
    flutter = low([abs(x) for x in hiss(rng, seconds)], 14)
    out = []
    for i, (a, b, c) in enumerate(zip(leaves, rumble, flutter)):
        t = i/RATE/seconds
        out.append((1.5*a*(.35 + 2.6*max(0., c - .32)) + 1.4*b*t)*(.03 + t*t))
    for _ in range(22):
        snap(out, rng, seconds*rng.random()**.45*.97, rng.uniform(.01, .07), 1.4)
    fade = int(.05*RATE)
    for i in range(fade):
        out[-1 - i] *= i/fade
    return out


def thump(rng, take):
    out = silence(1.9)
    # The ground gives a falling low note; small speakers need the knock above it.
    phase = 0.
    for i in range(int(.75*RATE)):
        t = i/RATE
        phase += tau*(41 + 46*exp(-t/.055))/RATE
        out[i] += 1.15*sin(phase)*exp(-t/.17)*min(1., t/.003)
    for hertz, decay, level in ((132, .075, .75), (214, .05, .55), (388, .03, .4)):
        tone(out, .002, hertz*rng.uniform(.93, 1.07), decay, level)
    add(out, 0., low(burst(rng, .30, .05), 620), 1.6)
    second = rng.uniform(.17, .25)  # The top end lands just after.
    for hertz, decay, level in ((97, .08, .36), (171, .05, .26)):
        tone(out, second, hertz, decay, level)
    add(out, second, low(burst(rng, .2, .04), 700), .5)
    for _ in range(34):
        at = rng.random()**2*.95
        snap(out, rng, at, rng.uniform(.04, .26)*(1 - .8*at), rng.uniform(.8, 1.5))
    settle = band(hiss(rng, 1.8), 2600, 2800)
    add(out, .02, [x*exp(-i/RATE/.42)*min(1., i/(.03*RATE)) for i, x in enumerate(settle)], .75)
    return out


def stone(rng, take):
    out, size = silence(.42), rng.uniform(.88, 1.16)
    add(out, 0., high(burst(rng, .012, .0012), 900), .9)
    for hertz, decay, level in ((236, .016, .6), (905, .018, .55), (1640, .021, .5), (2510, .017, .42), (3720, .012, .33), (5230, .008, .24)):
        tone(out, .0002, hertz*size*rng.uniform(.96, 1.04), decay*rng.uniform(.8, 1.25), level, rng.uniform(0., .8))
    add(out, .002, high(burst(rng, .14, .030), 2400), .16)
    for _ in range(rng.choice((2, 3, 4))):
        at, pitch, level = rng.uniform(.08, .32), rng.uniform(2300, 4600), rng.uniform(.03, .09)
        tone(out, at, pitch, .006, level)
        tone(out, at + rng.uniform(.03, .05), pitch*1.02, .005, .5*level)
    return out


def dig(rng, take):
    """A push into wet ground, then the lump pulling free."""
    seconds = .56
    grains = hiss(rng, seconds)
    soft, grit = low(low(grains, 520), 900), band(grains, 1700, 1500)
    rough = low([abs(x) for x in hiss(rng, seconds)], 46)
    out = []
    for i, (a, b, c) in enumerate(zip(soft, grit, rough)):
        t = i/RATE
        push = min(1., t/.018)*exp(-t/.085)
        lift = .55*exp(-((t - .33)/.055)**2)
        out.append((2.6*a*(push + .7*lift) + 1.1*b*(push + lift)*(.4 + 2.4*max(0., c - .36))))
    tone(out, 0., 92*rng.uniform(.9, 1.1), .035, .5)
    for i in range(5):  # The wet suck as it comes away.
        tone(out, .31 + .012*i, 260 + 55*i + rng.uniform(-20, 20), .012, .09)
    return out


def metal(rng, take):
    out, heft = silence(1.15), rng.uniform(.975, 1.03)
    add(out, 0., high(burst(rng, .010, .0010), 1500), .8)
    for hertz, decay, level in ((205, .022, .55), (1165, .34, .30), (1888, .27, .34), (2954, .20, .26), (4110, .13, .20), (5506, .085, .15), (7180, .05, .10)):
        # Two close tones beat slowly, as a real anvil's do.
        tone(out, .0002, hertz*heft, decay, .6*level)
        tone(out, .0002, hertz*heft*1.0021, decay*.9, .4*level)
    # The hammer often taps once more as it rests.
    at = rng.uniform(.17, .24)
    for hertz, decay, level in ((1888, .10, .07), (2954, .07, .06), (4110, .05, .04)):
        tone(out, at, hertz*heft, decay, level)
    return out


def rasp(rng, seconds, teeth, pitch, width, back):
    """An edge drawn over fibres: noise broken up by its teeth, louder on the way out."""
    grains = hiss(rng, seconds)
    bright, hollow = band(grains, pitch, width), band(grains, pitch*.29, 240)
    out, turn = [], 0.
    for i, (a, b) in enumerate(zip(bright, hollow)):
        t = i/RATE/seconds
        out_stroke, in_stroke = sin(pi*min(1., t/.56))**.7, back*sin(pi*max(0., (t - .56)/.44))**.8
        turn += tau*teeth*(.65 + .5*out_stroke + .35*in_stroke)/RATE
        out.append((1.5*a + 2.2*b)*(out_stroke + in_stroke)*(.30 + .70*max(0., sin(turn))**1.5))
    return out


def saw(rng, take):
    return rasp(rng, .82, rng.uniform(88, 104), rng.uniform(2500, 2900), 2200, .5)


def scrape(rng, take):
    return rasp(rng, .56, rng.uniform(150, 190), rng.uniform(1500, 1800), 1300, .12)


def roar(rng, take):
    """A fire drawing hard. Its end is folded into its start, so that it repeats without a seam."""
    seconds, fold = 5., .8
    air = hiss(rng, seconds + fold)
    deep, body, breath = low(low(air, 90), 160), band(air, 260, 260), band(air, 950, 900)
    drift = low(low(hiss(rng, seconds + fold), 2.2), 4)
    top = max(map(abs, drift))
    whole = [(7*a + 1.5*b + .30*c)*(1 + .45*d/top) for a, b, c, d in zip(deep, body, breath, drift)]
    for _ in range(26):
        snap(whole, rng, rng.uniform(.0, seconds + fold - .05), rng.uniform(.02, .10), rng.uniform(.8, 1.7))
    n, m = int(seconds*RATE), int(fold*RATE)
    return [whole[i]*sqrt(i/m) + whole[n + i]*sqrt(1 - i/m) if i < m else whole[i] for i in range(n)]


MAKERS = {make.__name__: make for make in (chop, crack, rush, thump, stone, dig, metal, saw, scrape, roar)}


def loudest(sound, window=.05):
    n = int(window*RATE)
    return max(sqrt(sum(x*x for x in sound[i:i + n])/n) for i in range(0, max(1, len(sound) - n), n//2))


def finish(sound, level, loops):
    # Remove any standing offset, reach the wanted loudness and round off only what would clip.
    mean = sum(sound)/len(sound)
    sound = [x - mean for x in sound]
    gain = level/loudest(sound)
    knee = .6*PEAK
    out = []
    for x in (gain*x for x in sound):
        size = abs(x)
        if size > knee:
            size = knee + (PEAK - knee)*tanh((size - knee)/(PEAK - knee))
        out.append(size if x > 0 else -size)
    if not loops:
        fade = int(.02*RATE)
        for i in range(fade):
            out[-1 - i] *= i/fade
        for i in range(12):
            out[i] *= i/12
    return out


def write(path, sound):
    data = array("h", (int(round(32767*x)) for x in sound))
    if sys.byteorder == "big":
        data.byteswap()
    raw = data.tobytes()
    path.write_bytes(b"RIFF" + struct.pack("<I", 36 + len(raw)) + b"WAVEfmt " +
                     struct.pack("<IHHIIHH", 16, 1, 1, RATE, 2*RATE, 2, 16) + b"data" + struct.pack("<I", len(raw)) + raw)


def work_sounds(folder):
    """Write every take and return their paths by name."""
    folder.mkdir(parents=True, exist_ok=True)
    made = {}
    for name, (takes, level) in TAKES.items():
        made[name] = []
        for take in range(takes):
            path = folder / f"Work{name.title()}{take}.wav"
            write(path, finish(MAKERS[name](Random(f"{name} {take}"), take), level, name == "roar"))
            made[name].append(str(path))
    return made
