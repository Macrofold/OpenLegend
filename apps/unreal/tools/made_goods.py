"""Model tools, weapons, armor and other made things for their menu pictures.

The menu shows each at 34 to 132 pixels (see goods_pictures.py), and nothing else draws these
models, so each has only its front.

- One model per shape serves every metal. A metal is only a tint, so a new one needs no model.
- x runs right, y up and z toward the viewer. A shape is a function of two numbers drawn over a
  grid. A crease, such as the ridge of a blade, must lie on a grid line. Normals are taken
  inside each cell, so that a crease stays sharp and everything between stays smooth.
- Proportions are bolder than life. A sword with true proportions is two pixels wide at 34.
"""

from math import cos, hypot, pi, sin, sqrt, tau

from hearth import ASH, CHAR, STONE, mottling, unit
from workshop import (
    BAKED_CLAY, CORD, IRON, METAL, PALE_TIMBER, PILES, SHADOW, TIMBER, cross, minus, new_part, pole, shade,
)

LEATHER = (.105, .052, .026)
FLINT, GROUND_STONE = (.060, .062, .070), (.150, .146, .135)
SILVER, GOLD, GEM = (.80, .80, .78), (.95, .62, .17), (.30, .06, .08)


def spread(low, high, count):
    return [low + (high - low)*i/count for i in range(count + 1)]


def surface(part, at, us, vs, tint, kind, tone=lambda u, v: 1.):
    """Draw at(u, v) over a grid. Every cell faces the viewer."""
    start = len(part["positions"])//3
    for u0, u1 in zip(us, us[1:]):
        for v0, v1 in zip(vs, vs[1:]):
            cell = []
            for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                # Look into the cell from its corner, never across a crease beside it.
                du, dv = (u1 - u0)*(.2 if u == u0 else -.2), (v1 - v0)*(.2 if v == v0 else -.2)
                here = at(u, v)
                out = cross(minus(at(u + du, v), here), minus(at(u, v + dv), here))
                if hypot(*out) < 1e-14:
                    middle = at((u0 + u1)/2, (v0 + v1)/2)
                    out = cross(minus(at(u1, (v0 + v1)/2), middle), minus(at((u0 + u1)/2, v1), middle))
                if hypot(*out) < 1e-14:
                    out = (0., 0., 1.)
                out = unit(out)
                cell.append((here, out if out[2] >= 0 else tuple(-n for n in out), shade(tint, tone(u, v))))
            (a, _, _), (b, _, _), (c, _, _), (d, _, _) = cell
            turn = (c[0] - a[0])*(d[1] - b[1]) - (c[1] - a[1])*(d[0] - b[0])
            for point, normal, color in cell:
                part["positions"].extend(point)
                part["normals"].extend(normal)
                part["colors"].extend((*color, kind))
                part["uvs"].extend((0., 0.))
            ring = (0, 1, 2, 3) if turn > 0 else (0, 3, 2, 1)
            part["indices"].extend(start + ring[i] for i in (0, 1, 2, 0, 2, 3))
            start += 4


def ball(part, center, radius, tint, kind, squash=(1., 1., 1.), rows=10):
    def at(u, v):
        return tuple(c + radius*s*n for c, s, n in zip(center, squash, (cos(v)*sin(u), sin(v), cos(v)*cos(u))))
    surface(part, at, spread(-pi/2, pi/2, rows), spread(-pi/2, pi/2, rows), tint, kind)


def bar(part, a, b, radius, tint, kind, *, tip=1., ridges=0, swell=0.):
    """A round rod between two points in the plane of the picture. Ridges wrap it."""
    along = unit((b[0] - a[0], b[1] - a[1], 0.))
    side = (along[1], -along[0])
    length = hypot(b[0] - a[0], b[1] - a[1])
    deep = (a[2] if len(a) > 2 else 0., b[2] if len(b) > 2 else 0.)

    def at(u, v):
        r = radius*(1 + (tip - 1)*u + swell*sin(pi*u))
        if ridges:
            r *= 1 + .10*abs(sin(pi*ridges*u + .5*v))
        across = r*sin(v)
        return (a[0] + along[0]*length*u + side[0]*across, a[1] + along[1]*length*u + side[1]*across,
                deep[0] + (deep[1] - deep[0])*u + r*cos(v))
    steps = max(4, 8*ridges)
    surface(part, at, spread(0., 1., steps), spread(-pi/2, pi/2, 10), tint, kind)


def haft(part, bottom, top, radius, phase=.7, tint=TIMBER):
    pole(part, (0., bottom, 0.), (0., top, 0.), radius, tint, phase, kind=CHAR, tip=.92, bow=.006)


def lashing(part, y, height, radius, tint=CORD, kind=CHAR):
    bar(part, (0., y, 0.), (0., y + height, 0.), radius, tint, kind, ridges=5)


def bit(part, tint, kind, *, reach, edge, neck, y, side=1, beard=0., thick=.024, chips=0.):
    """One wing of an axe from its handle to its edge. The last part is ground thin, or the
    whole of it is chipped from flint, one flat scar for each cell."""
    grind = .80
    along, across = [*spread(0., grind, 8), *spread(grind, 1., 3)[1:]], spread(-1., 1., 14)
    if chips:
        along, across = spread(0., 1., 6), spread(-1., 1., 7)

    def scar(u, v):
        a, b = u*6, (v + 1)*3.5
        i, j = min(5, int(a + 1e-9)), min(6, int(b + 1e-9))
        depth = [sin(12.9*(i + di) + 78.2*(j + dj))*437.5 % 1 for di in (0, 1) for dj in (0, 1)]
        a, b = a - i, b - j
        return (depth[0]*(1 - b) + depth[1]*b)*(1 - a) + (depth[2]*(1 - b) + depth[3]*b)*a

    def at(u, v):
        half = neck + (edge - neck)*u**1.7
        lift = -beard*u**2 if v < 0 else beard*.25*u**2
        x = reach*u - reach*.17*u*v*v
        z = thick*(1 - .45*u) if u <= grind else thick*(1 - .45*grind)*(1 - u)/(1 - grind)
        if chips:
            z += chips*scar(u, v)*(1 - u**4)*(1 - v**4)
        return side*x, y + half*v + lift*abs(v), z
    surface(part, at, along, across, tint, kind)


def axe(tint):
    part = new_part()
    haft(part, -.34, .20, .021)
    bar(part, (-.050, .125), (.030, .125), .042, tint, METAL, tip=.95)
    bit(part, tint, METAL, reach=.215, edge=.125, neck=.036, y=.125, beard=.045)
    return part


def battle_axe(tint):
    part = new_part()
    haft(part, -.46, .26, .019, 1.4)
    lashing(part, -.42, .16, .024, LEATHER)
    bar(part, (0., .08), (0., .26), .031, tint, METAL)
    for side in (-1, 1):
        bit(part, tint, METAL, reach=.215, edge=.190, neck=.045, y=.17, side=side, beard=.012)
    blade(part, tint, .27, .11, .020, .014)
    return part


def pick(tint):
    part = new_part()
    haft(part, -.36, .19, .021)

    def at(u, v):
        half = .034*(1 - abs(u)**1.8) + .004
        return .265*u, .165 - .075*u*u + half*v, .034*(1 - .8*abs(u))*(1 - abs(v)) + .002
    surface(part, at, spread(-1., 1., 28), [-1., -.5, 0., .5, 1.], tint, METAL)
    bar(part, (0., .115), (0., .215), .034, tint, METAL)
    return part


def hammer(tint):
    part = new_part()
    haft(part, -.32, .20, .022)

    def at(u, v):
        # Eight flat sides that flare into a face at both ends.
        flare = 1. if abs(u) > .72 else .80
        end = .90 if abs(u) >= 1. else 1.
        side = (v + 1)*2
        step = min(3, int(side)) if v < 1 else 3
        a, b = -pi/2 + step*pi/4, -pi/2 + (step + 1)*pi/4
        t = side - step
        y, z = sin(a)*(1 - t) + sin(b)*t, cos(a)*(1 - t) + cos(b)*t
        return .145*u, .150 + .062*flare*end*y, .062*flare*end*z
    surface(part, at, [-1., -.94, -.74, -.70, -.35, 0., .35, .70, .74, .94, 1.], [-1., -.5, 0., .5, 1.], tint, METAL)
    return part


def blade(part, tint, foot, length, half, thick, *, middle=0., fuller=False, belly=0., taper=.22, back=False):
    """A blade from its foot upward. With `back` only the right side is sharp."""
    def width(u):
        body = 1 + belly*sin(pi*min(1., u*1.15)) - taper*u
        return half*body*(1. if u < .80 else sqrt(max(0., 1 - ((u - .80)/.20)**2))*.92 + .08*(1 - u)/.20)

    def at(u, v):
        w = width(u)
        fade = min(1., (1 - u)/.12)
        if back:
            # The spine runs straight into the point and the edge curves up to meet it.
            x = -half + (w + half)*(v + 1)/2 if u < .999 else -half
            z = thick*fade*(1. if v <= .1 else (1 - v)/.9)
        else:
            x = w*v
            z = thick*fade*(1 - abs(v))
            if fuller and abs(v) <= .3 and u < .62:
                z = thick*fade*(.70 - .30*(1 - abs(v)/.3))
        return middle + x, foot + length*u, z
    across = [-1., -.45, .1, .55, 1.] if back else [-1., -.65, -.3, 0., .3, .65, 1.]
    surface(part, at, [*spread(0., .62, 8), *spread(.62, 1., 16)[1:]], across, tint, METAL)


def knife(tint):
    part = new_part()
    blade(part, tint, 0., .27, .034, .012, back=True)
    bar(part, (-.040, 0.), (.040, 0.), .014, tint, METAL)
    pole(part, (0., -.17, 0.), (0., -.004, 0.), .023, TIMBER, 2.1, kind=CHAR, bow=.01)
    ball(part, (0., -.175, 0.), .026, tint, METAL, (1., .6, 1.))
    return part


def sword(tint):
    part = new_part()
    blade(part, tint, 0., .60, .042, .016, fuller=True)
    bar(part, (-.125, -.004), (.125, -.004), .019, tint, METAL, swell=-.25)
    for side in (-1, 1):
        ball(part, (.125*side, -.004, 0.), .024, tint, METAL)
    bar(part, (0., -.165), (0., -.020), .021, LEATHER, ASH, ridges=7, swell=.12)
    ball(part, (0., -.195, 0.), .037, tint, METAL, (1., 1., .8))
    return part


def spear(tint):
    part = new_part()
    haft(part, -.62, .02, .017, .3, PALE_TIMBER)
    blade(part, tint, .06, .30, .040, .020, belly=.55)
    bar(part, (0., -.05), (0., .09), .023, tint, METAL, tip=.75)
    lashing(part, -.12, .07, .022)
    return part


def mace(tint):
    part = new_part()
    haft(part, -.40, .10, .020, 2.6)
    lashing(part, -.37, .14, .025, LEATHER)

    def at(u, v):
        # Flanges stand out from a round core and are widest at the middle.
        swell = .032 + .060*sin(pi*min(1., max(0., v)))**.8
        flange = abs(cos(3.5*u))**7
        r = .034 + (swell - .034)*flange if swell > .034 else swell
        return r*1.25*sin(u), .06 + .20*v, r*1.25*cos(u)
    surface(part, at, spread(-pi/2, pi/2, 56), spread(0., 1., 12), tint, METAL)
    ball(part, (0., .265, 0.), .028, tint, METAL)
    bar(part, (0., .035), (0., .07), .038, tint, METAL)
    return part


def arrow(tint):
    part = new_part()
    haft(part, -.36, .20, .0125, .4, PALE_TIMBER)
    blade(part, tint, .19, .17, .056, .020, taper=1.05)
    lashing(part, .165, .04, .017)
    for side in (-1, 1):
        def at(u, v, side=side):
            return side*(.010 + .050*v*min(1., 5*u)*(1 - .35*u)), -.35 + .19*u - .035*v, .004 + .010*(1 - v)
        surface(part, at, spread(0., 1., 12), spread(0., 1., 3), (.46, .43, .37), ASH,
                lambda u, v: .75 + .45*(int(u*12) % 2))
    return part


def helm(tint):
    part = new_part()

    def dome(u, v):
        rise = v*pi/2
        r = .150*cos(rise)**.82
        ridge = .010*max(0., 1 - abs(u)/.16)*(1 - v)
        return (r + ridge)*sin(u), .02 + .205*sin(rise)**1.05, (r + ridge)*cos(u)*1.08

    # The dark inside shows through the opening for the face.
    surface(part, lambda u, v: (.140*sin(u), -.16 + .20*v, -.02 + .05*cos(u)),
            spread(-pi/2, pi/2, 12), [0., 1.], SHADOW, ASH)
    surface(part, dome, [*spread(-pi/2, -.16, 10), 0., *spread(.16, pi/2, 10)], spread(0., .985, 14), tint, METAL)
    surface(part, lambda u, v: ((.160 + .006*sin(pi*v))*sin(u), -.012 + .046*v, (.160 + .006*sin(pi*v))*cos(u)*1.08),
            spread(-pi/2, pi/2, 24), spread(0., 1., 4), tint, METAL, lambda u, v: .80)
    for side in (-1, 1):
        def cheek(u, v, side=side):
            a = side*(.62 + (pi/2 - .62)*u) - side*.16*(1 - u)*(1 - v)
            return .152*sin(a), -.175*(1 - v)*(1 - .16*u) - .005, .152*cos(a)*1.08
        surface(part, cheek, spread(0., 1., 8), spread(0., 1., 8), tint, METAL, lambda u, v: .92)
    surface(part, lambda u, v: (.019*u*(1 + .5*(1 - v)), -.115 + .125*v, .186 + .010*(1 - abs(u))),
            [-1., 0., 1.], spread(0., 1., 4), tint, METAL)
    for i in range(-3, 4):
        a = i*.42
        ball(part, (.168*sin(a), .011, .168*cos(a)*1.08), .0085, tint, METAL, rows=5)
    return part


def torso(part, tint, kind, *, waist, chest, bottom, neck, armhole, ridge=0.):
    """The front of a body from the waist to the shoulders, cut out for the neck and arms."""
    def at(u, v):
        broad = waist + (chest - waist)*sin(min(1., v*1.5)*pi/2)
        # Above the armpits the sides come in, and rise again to the shoulders.
        pull = armhole*sin(pi*min(1., max(0., (v - .52)/.48)))**.8 if v > .52 else 0.
        half = broad*(1 - .10*max(0., (v - .7)/.3)) - pull
        a = u*1.45
        x = half*sin(a)/sin(1.45)
        top = .40 - neck*max(0., 1 - (abs(x)/.082)**2) - .05*(abs(x)/.2)**2
        deep = .12*(1 + .35*sin(pi*min(1., v*1.1)))
        return x, bottom + (top - bottom)*v, deep*cos(a)**.7 + ridge*max(0., 1 - abs(u)/.10)*sin(pi*min(1., v*1.2))
    surface(part, at, [*spread(-1., -.10, 14), 0., *spread(.10, 1., 14)], spread(0., 1., 26), tint, kind)


def breastplate(tint):
    part = new_part()
    for side in (-1, 1):
        bar(part, (.115*side, .33, .02), (.098*side, .43, -.02), .024, LEATHER, ASH)
    # Bands hang below the waist, each a little wider and tucked under the one above.
    for i in range(3):
        top, wide = .035 - .050*i, .168 + .016*i
        surface(part, lambda u, v, top=top, wide=wide: (
            (wide + .012*v)*sin(u*1.45), top - .058*v, (.120 + .012*v)*cos(u*1.45)**.7 - .012*(1 - v)),
            spread(-1., 1., 22), spread(0., 1., 3), tint, METAL, lambda u, v: .90)
    torso(part, tint, METAL, waist=.160, chest=.205, bottom=.020, neck=.075, armhole=.045, ridge=.012)
    for side in (-1, 1):
        ball(part, (.112*side, .325, .085), .012, tint, METAL, rows=5)
    return part


def greaves(tint):
    part = new_part()
    for side in (-1, 1):
        off = .098*side

        def at(u, v, off=off):
            a = u*pi/2
            calf = .050 + .028*sin(pi*min(1., v*1.25))**1.2 - .010*v
            ridge = .010*max(0., 1 - abs(u)/.18)
            return off + (calf + ridge)*sin(a), -.24 + .36*v, (calf + ridge)*cos(a)*1.15
        surface(part, at, [*spread(-1., -.18, 8), 0., *spread(.18, 1., 8)], spread(0., 1., 18), tint, METAL)

        def knee(u, v, off=off):
            a, b = u*pi/2, v*pi/2
            return off + .074*sin(a)*cos(b)**.45, .148 + .046*sin(b), .098*cos(a)*cos(b)**.6 + .008*(1 - abs(v))
        surface(part, knee, spread(-1., 1., 14), spread(-1., 1., 12), tint, METAL, lambda u, v: 1.08)

        def foot(u, v, off=off):
            a = u*pi/2
            return off + (.056 + .010*v)*sin(a), -.225 - .075*v, .055 + .110*v*cos(a) + .010*(int(v*3.99) % 2)
        surface(part, foot, spread(-1., 1., 12), spread(0., 1., 4), tint, METAL, lambda u, v: .86)
        for y in (-.15, .02):
            surface(part, lambda u, v, y=y, off=off: (
                off + .083*sin(u*pi/2), y + .020*v, .083*cos(u*pi/2)*1.15 + .003),
                spread(-1., 1., 12), [0., 1.], LEATHER, ASH)
    return part


def shield(tint):
    part = new_part()

    def face(u, v):
        return .30*u*sin(v), .30*u*cos(v), .055*(1 - u*u)
    surface(part, face, spread(.18, .92, 10), spread(0., tau, 48), tint, METAL,
            lambda u, v: .86 + .10*(.5 + .5*cos(8*v)))
    surface(part, lambda u, v: ((.288 + .017*cos(u))*sin(v), (.288 + .017*cos(u))*cos(v), .010 + .022*sin(u)),
            spread(0., pi, 6), spread(0., tau, 48), tint, METAL, lambda u, v: .72)
    ball(part, (0., 0., .045), .078, tint, METAL, (1., 1., .85), rows=16)
    surface(part, lambda u, v: ((.078 + .026*u)*sin(v), (.078 + .026*u)*cos(v), .062 - .012*u),
            [0., 1.], spread(0., tau, 40), tint, METAL, lambda u, v: .74)
    for i in range(8):
        a = tau*(i + .5)/8
        ball(part, (.235*sin(a), .235*cos(a), .025), .014, tint, METAL, rows=5)
    return part


def flint_axe(_):
    part = new_part()
    haft(part, -.32, .20, .021)
    bit(part, FLINT, STONE, reach=.200, edge=.085, neck=.045, y=.12, thick=.036, chips=.030)
    ball(part, (-.045, .12, 0.), .040, FLINT, STONE, (1., .9, .8))
    lashing(part, .055, .035, .034)
    lashing(part, .145, .035, .034)
    return part


def stone_axe(_):
    part = new_part()
    haft(part, -.32, .20, .022, 1.9)
    bit(part, GROUND_STONE, STONE, reach=.185, edge=.090, neck=.062, y=.12, thick=.044)
    ball(part, (-.050, .12, 0.), .058, GROUND_STONE, STONE, (1., .95, .75))
    lashing(part, .035, .035, .036)
    lashing(part, .165, .035, .036)
    return part


def stone_maul(_):
    part = new_part()
    haft(part, -.38, .20, .023, .9)
    ball(part, (0., .15, 0.), .155, GROUND_STONE, STONE, (1., .62, .60), rows=18)
    lashing(part, .055, .19, .030)
    for side in (-1, 1):
        bar(part, (.050*side, .062, .075), (.050*side, .238, .075), .012, CORD, CHAR, ridges=6)
    return part


def wooden_club(_):
    part = new_part()

    def at(u, v):
        r = .020 + .055*u**2.2 if u < .93 else (.020 + .055*u**2.2)*sqrt(max(0., 1 - ((u - .93)/.07)**2))
        r *= 1 + .06*sin(3*v + 7*u) + .04*sin(14*u)
        return r*sin(v), -.36 + .62*u, r*cos(v)
    surface(part, at, [*spread(0., .93, 30), *spread(.93, 1., 5)[1:]], spread(-pi/2, pi/2, 16), TIMBER, CHAR,
            lambda u, v: .95 + .22*sin(9*v + 3*sin(6*u))*sin(5*u + 2*v))
    lashing(part, -.34, .13, .024, LEATHER)
    return part


def leather_cap(_):
    part = new_part()

    def dome(u, v):
        rise = v*pi/2
        r = .150*cos(rise)**.85 + .004*max(0., 1 - abs(u)/.07)
        return r*sin(u), .02 + .17*sin(rise), r*cos(u)
    surface(part, dome, [*spread(-pi/2, -.07, 10), 0., *spread(.07, pi/2, 10)], spread(0., .985, 12), LEATHER, ASH,
            lambda u, v: 1.5 + .3*mottling(u, v, 0., 1.))
    bar(part, (-.158, .012), (.158, .012), .020, LEATHER, ASH)
    surface(part, lambda u, v: (.156*sin(u), -.012 + .046*v, .156*cos(u)), spread(-pi/2, pi/2, 20), spread(0., 1., 3),
            LEATHER, ASH, lambda u, v: .9)
    for side in (-1, 1):
        surface(part, lambda u, v, side=side: (
            .150*sin(side*(.95 + .55*u)), -.13*(1 - v)*(1 - .5*abs(2*u - 1)**3) - .005, .150*cos(side*(.95 + .55*u))),
            spread(0., 1., 8), spread(0., 1., 6), LEATHER, ASH, lambda u, v: 1.3)
    return part


def leather_coat(_):
    part = new_part()
    for side in (-1, 1):
        bar(part, (.128*side, .335, -.02), (.250*side, .02, -.01), .066, shade(LEATHER, 1.25), ASH, tip=.72)
        bar(part, (.238*side, .045, .0), (.250*side, .015, .0), .052, shade(LEATHER, .6), ASH)

    def skirt(u, v):
        a = u*1.45
        fold = .007*sin(9*u)*v
        return (.165 + .070*v)*sin(a), .035 - .235*v, (.115 + .03*v)*cos(a)**.7 + fold
    surface(part, skirt, [*spread(-1., -.02, 16), *spread(.02, 1., 16)], spread(0., 1., 10), LEATHER, ASH,
            lambda u, v: 1.35 if abs(u) > .03 else .35)
    torso(part, shade(LEATHER, 1.6), ASH, waist=.165, chest=.200, bottom=.020, neck=.062, armhole=.030)
    surface(part, lambda u, v: (.178*sin(u*1.45), .020 + .034*v, .128*cos(u*1.45)**.7 + .004),
            spread(-1., 1., 20), [0., 1.], shade(LEATHER, .55), ASH)
    surface(part, lambda u, v: (.024*u, .015 + .044*v, .140), [-1., 1.], [0., 1.], IRON, METAL)
    for i in range(4):
        ball(part, (0., .10 + .055*i, .155), .0085, CORD, ASH, rows=5)
    return part


def leather_leggings(_):
    part = new_part()
    for side in (-1, 1):
        def leg(u, v, side=side):
            a = u*pi/2
            r = .052 + .040*v
            middle = side*(.098 - .022*v)
            return middle + r*sin(a), -.30 + .50*v, r*cos(a) + .004*sin(26*v)*(1 - v)
        surface(part, leg, spread(-1., 1., 14), spread(0., 1., 26), LEATHER, ASH,
                lambda u, v: 1.45 + .25*sin(26*v)*(1 - v))
        surface(part, lambda u, v, side=side: (
            side*.090 + .070*sin(u*pi/2)*cos(v*pi/2)**.4, -.075 + .062*v, .078*cos(u*pi/2)*cos(v*pi/2)**.4 + .012),
            spread(-1., 1., 10), spread(-1., 1., 8), shade(LEATHER, .8), ASH)
    surface(part, lambda u, v: ((.155 - .010*v)*sin(u*pi/2), .175 + .075*v, .105*cos(u*pi/2)),
            spread(-1., 1., 20), spread(0., 1., 3), LEATHER, ASH, lambda u, v: 1.3)
    surface(part, lambda u, v: (.158*sin(u*pi/2), .222 + .034*v, .109*cos(u*pi/2)),
            spread(-1., 1., 20), [0., 1.], shade(LEATHER, .55), ASH)
    return part


def leather_pack(_):
    part = new_part()

    def body(u, v):
        x, y = u, v
        edge = (1 - abs(x)**5)*(1 - abs(y)**5)
        return .165*x*(1 - .08*y), -.03 + .185*y, .085*max(0., edge)**.4
    surface(part, body, spread(-1., 1., 22), spread(-1., 1., 22), LEATHER, ASH,
            lambda u, v: 1.55 + .3*mottling(u, v, 0., 3.))
    surface(part, lambda u, v: (
        .172*u*(1 - .05*(1 - v)), .015*abs(u)**3 + .165*v, .100*max(0., 1 - abs(u)**6)**.4*(1 - .5*v**4) + .006),
        spread(-1., 1., 22), spread(0., 1., 10), LEATHER, ASH, lambda u, v: 1.05)
    for side in (-1, 1):
        bar(part, (.085*side, .14, .085), (.085*side, -.12, .088), .014, shade(LEATHER, .5), ASH)
        surface(part, lambda u, v, side=side: (.085*side + .022*u, -.045 + .036*v, .108),
                [-1., 1.], [0., 1.], IRON, METAL)
    bar(part, (-.060, .16), (.060, .16), .016, shade(LEATHER, .6), ASH)
    return part


def chest(tint):
    """Bound in this metal, or in wood without one."""
    part, bands = new_part(), tint is not None

    def front(u, v):
        return .235*u, -.17 + .20*v, .10 - .006*(abs((v*3) % 1 - .5) > .46)

    def top(u, v):
        a = v*pi/2
        return .245*u, .035 + .115*sin(a), .108*cos(a)
    grain = lambda u, v: .92 + .22*sin(31*v + 2.4*sin(7*u))*sin(5*u + 11*v)
    surface(part, front, spread(-1., 1., 18), spread(0., 1., 36), TIMBER, CHAR, grain)
    surface(part, top, spread(-1., 1., 18), spread(0., 1., 20), TIMBER, CHAR, lambda u, v: 1.15*grain(u, v))
    surface(part, lambda u, v: (.236*u, .024 + .014*v, .112), [-1., 1.], [0., 1.], SHADOW, ASH)
    strips = (-.80, 0., .80) if bands else (-.84, .84)
    metal, kind = (tint, METAL) if bands else (shade(TIMBER, .62), CHAR)
    for x in strips:
        wide = .024 if bands else .018
        surface(part, lambda u, v, x=x: (.235*x + wide*u, -.172 + .204*v, .110),
                [-1., 1.], spread(0., 1., 4), metal, kind)
        surface(part, lambda u, v, x=x: (.245*x + wide*u, .035 + .121*sin(v*pi/2), .114*cos(v*pi/2)),
                [-1., 1.], spread(0., 1., 12), metal, kind)
        if bands:
            for y in (-.15, -.06, .01):
                ball(part, (.235*x, y, .112), .0085, metal, kind, rows=5)
    if bands:
        surface(part, lambda u, v: (.240*u, -.176 + .030*v, .109), spread(-1., 1., 8), [0., 1.], metal, kind)
    surface(part, lambda u, v: (.034*u, -.045 + .085*v, .120), [-1., 1.], [0., 1.], IRON, METAL)
    ball(part, (0., -.012, .120), .011, SHADOW, ASH, rows=5)
    return part


def clay_jar(_):
    part = new_part()

    def at(u, v):
        belly = .072 + .098*sin(pi*min(1., v*1.12))**.9
        neck = belly if v < .80 else .072 + .034*((v - .80)/.20)**2
        r = neck + .0025*sin(70*v)
        return r*sin(u), -.19 + .37*v, r*cos(u)
    surface(part, at, spread(-pi/2, pi/2, 26), spread(0., 1., 44), BAKED_CLAY, STONE,
            lambda u, v: (.60 if .56 < v < .63 else 1.15) + .15*mottling(u, v, 0., 2.))
    surface(part, lambda u, v: (.094*v*sin(u), .180 + .028*v*cos(u), .0), spread(0., tau, 28), [0., 1.], SHADOW, ASH)
    surface(part, lambda u, v: ((.094 + .010*v)*sin(u), .180 + (.028 + .008*v)*cos(u), .012), spread(0., tau, 36),
            [0., 1.], BAKED_CLAY, STONE, lambda u, v: 1.35)
    return part


def ring(part, center, radius, thick, tint, *, tall=1., start=0., end=tau):
    """A round wire bent into a circle or a part of one."""
    def at(u, v):
        r = radius + thick*sin(v)
        return center[0] + r*sin(u), center[1] + tall*r*cos(u), center[2] + thick*cos(v)
    surface(part, at, spread(start, end, 44), spread(-pi/2, pi/2, 8), tint, METAL)


def earrings(tint):
    part = new_part()
    for side in (-1, 1):
        x = .105*side
        ring(part, (x, .10, 0.), .055, .0095, tint, start=.35, end=tau - .12)
        ring(part, (x, .022, 0.), .018, .006, tint)
        blade(part, tint, 0., -.17, .036, .022, middle=x, belly=.55)
    return part


def pendant(tint):
    part = new_part()
    for side in (-1, 1):
        for i in range(17):
            t = i/16
            x, y = side*(.150*sin(t*pi*.52)), .22 - .27*(1 - t)**1.6
            ball(part, (x, y, 0.), .0125, tint, METAL, (1., 1.25, 1.), rows=5)
    ring(part, (0., -.075, .004), .020, .008, tint)
    surface(part, lambda u, v: (.078*u*sin(v), -.165 + .078*u*cos(v), .020*(1 - u*u) + .006),
            spread(0., 1., 8), spread(0., tau, 36), tint, METAL)
    ring(part, (0., -.165, .010), .078, .0105, tint)
    ball(part, (0., -.165, .018), .031, GEM, METAL)
    return part


def crown(tint):
    return circlet(tint, points=True)


def circlet(tint, points=False):
    part = new_part()

    def band(u, v, back=False):
        a = u + (pi if back else 0.)
        wave = max(0., 1 - abs(((u/(pi/2) + 1)*2.5) % 1 - .5)*2.2) if points else max(0., 1 - abs(u)/.5)
        high = .052 + (.125*wave if points else .046*wave)
        return .200*sin(a), -.06 + high*v + .062*-cos(a), .20*cos(a)*.6
    surface(part, lambda u, v: band(u, v, True), spread(-pi/2, pi/2, 50), spread(0., 1., 4), tint, METAL,
            lambda u, v: .42)
    surface(part, band, spread(-pi/2, pi/2, 50), spread(0., 1., 4), tint, METAL)
    for y, thick in ((0., .0085), (.050, .006)):
        ring(part, (0., -.06 + y, .0), .200, thick, tint, tall=.31, start=pi/2, end=3*pi/2)
    if points:
        for i in range(5):
            a = -pi/2 + pi*(i + .5)/5
            ball(part, (.202*sin(a), .125 - .062*cos(a), .125*cos(a)), .0145, tint, METAL, rows=6)
            ball(part, (.203*sin(a), -.030 - .062*cos(a), .125*cos(a) + .01), .0135, GEM, METAL, rows=6)
    else:
        ball(part, (0., -.066, .128), .024, (.36, .60, .92), METAL, (.8, 1.1, .8), rows=8)
    return part


# Long things lie across their picture from the lower left to the upper right.
LONG = (axe, battle_axe, pick, hammer, knife, sword, spear, mace, arrow, flint_axe, stone_axe, stone_maul, wooden_club)
WORN = (helm, breastplate, greaves, shield)
METALS = {name: PILES[f"{name}_bar"][1] for name in ("bronze", "iron", "steel", "skysteel", "orichalcum", "erebite")}
# The top metals aren't made into everything. Skysteel makes tools, orichalcum armor, and erebite its pick.
SHAPES = {"skysteel": LONG[:8], "orichalcum": (knife, sword, spear) + WORN, "erebite": (pick,)}
MADE = {f"{metal}_{shape.__name__}": (shape, tint)
        for metal, tint in METALS.items() for shape in SHAPES.get(metal, LONG[:9] + WORN)} | {
    "flint_axe": (flint_axe, None), "stone_axe": (stone_axe, None), "stone_maul": (stone_maul, None),
    "wooden_club": (wooden_club, None), "leather_cap": (leather_cap, None), "leather_coat": (leather_coat, None),
    "leather_leggings": (leather_leggings, None), "leather_pack": (leather_pack, None),
    "wooden_chest": (chest, None), "iron_bound_chest": (chest, IRON), "clay_jar": (clay_jar, None),
    "silver_earrings": (earrings, SILVER), "gold_earrings": (earrings, GOLD),
    "silver_pendant": (pendant, SILVER), "gold_pendant": (pendant, GOLD),
    "silver_circlet": (circlet, SILVER), "gold_crown": (crown, GOLD),
}


def made(name):
    """The model of this item, and whether it is a long one."""
    shape, tint = MADE[name]
    return shape(tint), shape in LONG
