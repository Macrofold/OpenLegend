"""Model what work on trees and rocks leaves behind: stumps, felled trunks, cut branches, the
small pieces that fly from a blow, and the tools in people's hands.

They share the campfire's bark, split wood and stone (see hearth.py), so cut wood looks the same
in a stump, a trunk and a chip.

- Stumps fill a one-metre box, as every map object does. The map scales them to the tree's size.
- Trunks are in metres and start at the stump, lying toward +X, the way the tree fell. Their key
  ends with how much wood must be left for that size to show, so a trunk shortens as it is used.
- Bits are about one metre across and the client scales each one. Keep them under 40 triangles:
  a landing tree throws a hundred.
- A half-cut trunk wears a band of cut marks (see `cut_mark`).
- Tools stand on +Y with the grip at zero and the working edge toward +X.
- A cut end needs its bark rim modelled. Without the dark line around it, pale wood reads as sand.
"""

from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random

from hearth import ASH, CHAR, STONE, WOOD, mesh, mottling, sphere, unit, worn_fragment
from workshop import (CORD, FIELDSTONE, IRON, METAL, PALE_TIMBER, block, fit_unit_box, mix, new_part, pole, shade)

SAPWOOD, HEARTWOOD = (.40, .265, .145), (.255, .140, .070)
# How each species' bark looks: main tint, tint in the furrows, and whether it has pale paper bark.
BARKS = {
    "conifer": ((.120, .066, .040), (.050, .028, .018), False),
    "birch": ((.430, .410, .370), (.045, .038, .034), True),
    "broadleaf": ((.108, .088, .064), (.040, .031, .023), False),
    "bank-broadleaf": ((.092, .080, .060), (.034, .029, .022), False),
}
# Least wood left, length, thickness at the cut, thickness at the far end, side branches. For conifers.
TRUNKS = ((0, 3.2, .20, .11, 3), (4, 6.4, .34, .19, 6), (12, 9.6, .62, .32, 9))
# Times as thick as a conifer, matching `girth` in packages/domain/src/worlds/base/natural-resources.ts.
GIRTHS = {"conifer": 1., "birch": 2.4, "broadleaf": 2.4, "bank-broadleaf": 2.4}
STUMP_REACH = .62  # From the middle of the stump to the butt, in butt thicknesses.


def bark_tint(species, angle, along, rng_phase):
    main, dark, paper = BARKS[species]
    if paper:
        # Dark dashes run around a birch, and rough black scars break its lower bark.
        dash = max(0., sin(41*along + 2.6*sin(2*angle + rng_phase)))**9 * (sin(3*angle + 13*along) > .1)
        scar = max(0., sin(5*along + rng_phase)*sin(2*angle + 1.7*along))**6
        return shade(mix(main, dark, min(1., .85*dash + .9*scar)), .92 + .12*sin(9*along + angle))
    furrow = .5 + .5*sin(9*angle + 3.1*sin(2.3*along + rng_phase) + rng_phase)
    return shade(mix(dark, main, .25 + .75*furrow), .88 + .2*sin(6.3*along + 2*angle))


def cut_tint(r, angle):
    """Pale sapwood around a darker middle, with rings. `r` runs from the middle to the bark."""
    ring = .5 + .5*sin(33*r + .7*sin(3*angle))
    return shade(mix(HEARTWOOD, SAPWOOD, min(1., max(0., (r - .32)/.30))), .74 + .34*ring)


def stump(species):
    """Cut with an axe: a face on one side, a higher cut behind and torn wood between them."""
    part, rng = new_part(), Random("stump " + species)
    sides, phase = 56, rng.uniform(0., tau)
    roots = [rng.uniform(0., tau) for _ in range(6)]

    def reach(a, y):
        root = max(exp(-(atan2(sin(a - r), cos(a - r))/.34)**2) for r in roots)
        flare = exp(-y/.15)
        return (.345 + .012*sin(3*a + phase) + .008*sin(7*a) + flare*(.035 + .12*root)
                + .007*sin(11*a + phase)*(1 - flare))

    def top(x, z):
        hinge = .045*sin(5*z + phase)
        steps = .014*sin(31*x + 9*z) + .010*sin(23*z - 7*x)
        if x > hinge:
            return .80 - .62*min(.36, x - hinge) + steps
        return .86 + .16*min(.4, hinge - x) + .6*steps

    rows = 11
    points, colors, uvs, faces, seams = [], [], [], [], []
    for row in range(rows + 1):
        t = row/rows
        seams.append((row*(sides + 1), row*(sides + 1) + sides))
        for i in range(sides + 1):
            a = tau*(i % sides)/sides
            rim = reach(a, .8)
            y = t*(top(rim*cos(a), rim*sin(a)) + .012)
            r = reach(a, y)
            points.append((r*cos(a), y, r*sin(a)))
            # Soil and moss darken the foot.
            colors.append(shade(bark_tint(species, a, y*.45, phase), .55 + .45*min(1., y/.22)))
            uvs.append((.45*r*tau*i/sides, .45*y))
            if row and i < sides:
                j = (row - 1)*(sides + 1) + i
                faces.extend(((j, j + sides + 1, j + 1), (j + 1, j + sides + 1, j + sides + 2)))
    mesh(part, points, faces, colors, uvs, CHAR, seams)

    rings = 24
    points, colors, uvs, faces = [], [], [], []
    for row in range(rings + 1):
        f = row/rings
        for i in range(sides if row else 1):
            a = tau*i/sides
            r = f*(reach(a, .8) - .004)
            x, z = r*cos(a), r*sin(a)
            points.append((x, top(x, z) + (.012 if row == rings else 0.), z))
            colors.append(shade(BARKS[species][1], 1.2) if row == rings else cut_tint(f*rings/(rings - 1), a))
            uvs.append((.45*x, .45*z))
            if row == 1:
                faces.append((0, 1 + (i + 1) % sides, 1 + i))
            elif row:
                here, after = 1 + (row - 1)*sides + i, 1 + (row - 1)*sides + (i + 1) % sides
                faces.extend(((here - sides, after, here), (here - sides, after - sides, after)))
    mesh(part, points, faces, colors, uvs, WOOD)
    # Torn splinters stand where the trunk broke free.
    for _ in range(26):
        z = rng.uniform(-.27, .27)
        x = .045*sin(5*z + phase) + rng.uniform(-.02, .02)
        tall = rng.uniform(.02, .15)
        pole(part, (x, .80, z), (x + rng.uniform(-.02, .04), .83 + tall, z + rng.uniform(-.02, .02)),
             rng.uniform(.010, .022), shade(SAPWOOD, rng.uniform(1., 1.3)), z, kind=WOOD, sides=5, tip=.12, bow=0.,
             ends=SAPWOOD)
    return fit_unit_box(part)


def log(part, species, length, butt, tip, start, phase):
    """A lying trunk with an axe-cut wedge at the stump end and bark that stops at each cut."""
    sides, steps = 26, max(12, int(length/.14))
    radius = lambda t: .5*(butt + (tip - butt)*t**.85)
    # Lies a little into the grass and is never quite straight.
    middle = lambda t: (.90*radius(t), .035*length*sin(2.1*t + phase)*t*(1 - .6*t))
    stride = sides + 1
    points, colors, uvs, faces, seams = [], [], [], [], []

    def rim(t, angle, inside=1.):
        r = radius(t)*(1 + .04*sin(3*angle + phase + 4*t) + .02*sin(8*angle - 11*t))*inside
        y, z = middle(t)
        return y + r*sin(angle), z + r*cos(angle)

    def face(t, angle, inside):
        """How far the cut end reaches, for a wedge at the butt and a rough flat end at the tip."""
        if t == 0.:
            high = sin(angle)*inside
            return start - .42*butt*(1 - abs(high)) + .045*butt*sin(13*high + 1.5*cos(angle)*inside)
        return start + length + .06*tip*sin(5*angle + phase)*inside

    for row in range(steps + 1):
        t = row/steps
        seams.append((row*stride, row*stride + sides))
        for i in range(stride):
            a = tau*(i % sides)/sides
            y, z = rim(t, a)
            x = face(t, a, 1.) if row in (0, steps) else start + length*t
            points.append((x, y, z))
            colors.append(shade(bark_tint(species, a, length*t, phase), .62 + .38*min(1., y/(.6*butt))))
            uvs.append((radius(t)*tau*i/sides, length*t))
            if row < steps and i < sides:
                j = row*stride + i
                faces.extend(((j, j + stride, j + 1), (j + 1, j + stride, j + stride + 1)))
    mesh(part, points, faces, colors, uvs, CHAR, seams)
    rings = 14
    for t in (0., 1.):
        points, colors, uvs, faces = [], [], [], []
        for row in range(rings + 1):
            f = row/rings
            for i in range(sides if row else 1):
                a = tau*i/sides
                y, z = rim(t, a, f)
                points.append((face(t, a, f), y, z))
                colors.append(shade(BARKS[species][1], 1.2) if row == rings else cut_tint(f*rings/(rings - 1), a))
                uvs.append((f*radius(t)*cos(a), f*radius(t)*sin(a)))
                if row == 1:
                    ring = [(0, 1 + i, 1 + (i + 1) % sides)]
                elif row:
                    here, after = 1 + (row - 1)*sides + i, 1 + (row - 1)*sides + (i + 1) % sides
                    ring = [(here - sides, here, after), (here - sides, after, after - sides)]
                else:
                    continue
                faces.extend(ring if t == 0. else [(p, r, q) for p, q, r in ring])
        mesh(part, points, faces, colors, uvs, WOOD)
    return radius, middle


def trunk(species, size):
    part, rng = new_part(), Random(f"trunk {species} {size}")
    _, length, butt, tip, branches = TRUNKS[size]
    butt, tip = butt*GIRTHS[species], tip*GIRTHS[species]
    start = STUMP_REACH*butt + .12
    radius, middle = log(part, species, length, butt, tip, start, rng.uniform(0., tau))
    # Branches were lopped off, which leaves short pale-ended stubs toward the top.
    for i in range(branches):
        t = .30 + .66*(i + rng.uniform(.1, .9))/branches
        a = rng.uniform(-.35, pi + .35)
        r, (y, z) = radius(t), middle(t)
        out = (rng.uniform(.25, .6), sin(a), cos(a))
        foot = (start + length*t, y + .7*r*sin(a), z + .7*r*cos(a))
        reach = r*.5 + rng.uniform(.05, .20)
        pole(part, foot, tuple(p + reach*d for p, d in zip(foot, unit(out))), r*rng.uniform(.17, .30),
             shade(BARKS[species][0], .8), rng.uniform(0., tau), ends=SAPWOOD, sides=9, bow=0., tip=.9)
    return part


def branches():
    """Cut boughs thrown together, with twigs and a few leaves still on them."""
    part, rng = new_part(), Random(3301)
    for i in range(13):
        yaw = rng.uniform(-.42, .42) + (pi if i % 2 else 0.)
        length, thick = rng.uniform(1.0, 1.7), rng.uniform(.018, .042)
        lift = .03 + .055*(i // 4) + rng.uniform(0., .02)
        x, z = rng.uniform(-.12, .12), rng.uniform(-.30, .30)
        along = (cos(yaw), 0., sin(yaw))
        a = (x - .5*length*along[0], lift, z - .5*length*along[2])
        b = (x + .5*length*along[0], lift + rng.uniform(.0, .10), z + .5*length*along[2])
        tint = shade(BARKS[rng.choice(("conifer", "broadleaf"))][0], rng.uniform(.8, 1.2))
        pole(part, a, b, thick, tint, rng.uniform(0., tau), ends=SAPWOOD, sides=9, tip=.45, bow=.03)
        for _ in range(3):
            t = rng.uniform(.45, .95)
            foot, turn = mix(a, b, t), yaw + rng.choice((-1, 1))*rng.uniform(.4, .8)
            reach = rng.uniform(.18, .42)
            end = (foot[0] + reach*cos(turn), foot[1] + rng.uniform(.02, .14), foot[2] + reach*sin(turn))
            pole(part, foot, end, thick*.35, tint, t, sides=5, tip=.35, bow=.05, ends=tint)
            for k in range(7):
                at = mix(foot, end, rng.uniform(.3, 1.05))
                leaf(part, tuple(p + rng.uniform(-.045, .045) for p in at), rng.uniform(.05, .085), rng.uniform(0., tau),
                     rng.uniform(-.6, .6), shade((.052, .085, .022), rng.uniform(.7, 1.35)))
    return part


def leaf(part, center, size, yaw, tilt, tint):
    """Two folded halves, drawn on both sides."""
    ridge = [(-.5, 0., 0.), (.55, -.05, 0.)]
    wings = [(.02, .10, -.24), (.02, .10, .24)]
    points = []
    for x, y, z in ridge + wings:
        y, z = y*cos(tilt) - z*sin(tilt), y*sin(tilt) + z*cos(tilt)
        points.append((center[0] + size*(x*cos(yaw) - z*sin(yaw)), center[1] + size*y,
                       center[2] + size*(x*sin(yaw) + z*cos(yaw))))
    colors = [shade(tint, 1.15), shade(tint, .8), tint, shade(tint, .9)]
    for flip in (False, True):
        faces = [(0, 1, 3), (0, 2, 1)]
        mesh(part, points, [(a, c, b) for a, b, c in faces] if flip else faces, colors,
             [(p[0], p[2]) for p in points], ASH)


def bit(kind):
    part, rng = new_part(), Random("bit " + kind)
    if kind == "wood":
        # An axe chip: thin at one end, thick and torn at the other, slightly curled.
        points = [(-.50, .02, -.22), (-.50, .02, .22), (.05, .17, -.27), (.05, .17, .27), (.50, .10, -.18), (.50, .10, .22),
                  (-.50, -.02, -.22), (-.50, -.02, .22), (.05, .01, -.27), (.05, .01, .27), (.50, -.12, -.18), (.50, -.12, .22)]
        quads = [(0, 1, 3, 2), (2, 3, 5, 4), (6, 8, 9, 7), (8, 10, 11, 9), (0, 2, 8, 6), (2, 4, 10, 8), (1, 7, 9, 3),
                 (3, 9, 11, 5), (0, 6, 7, 1), (4, 5, 11, 10)]
        for n, quad in enumerate(quads):
            tint = shade(SAPWOOD, (1.12, 1., .82, .8, .9, .95, .9, .95, .7, 1.25)[n])
            mesh(part, [points[i] for i in quad], [(0, 1, 2), (0, 2, 3)], [tint]*4,
                 [(points[i][2]*.05, points[i][0]*.05) for i in quad], CHAR)
    elif kind == "leaf":
        leaf(part, (0., 0., 0.), 1., 0., 0., (.052, .085, .022))
    else:
        # Clay is wet and round, stone is dry and angular, a spark is a hot speck of metal.
        tint, surface = {"stone": (shade(FIELDSTONE, 1.5), STONE), "clay": ((.215, .120, .072), ASH),
                         "spark": ((1., .55, .16), 1.)}[kind]
        worn_fragment(part, sphere(0), rng, (0., -.35, 0.), (1., .7, .8), 0., surface, tint, soot=0.,
                      power=6. if kind == "stone" else 2.3)
        part["colors"][3::4] = [surface]*(len(part["colors"])//4)
    return part


def cut_mark():
    """One bite out of a trunk that still stands. The client lays several side by side on the bark.

    Nothing can be cut out of the trunk's own model, so this is a thin patch that bulges a little
    and is shaded as if it went in: its upper half faces down and its lower half faces up. It is
    one metre wide and high, with +Z away from the trunk, and bends as a trunk of that girth does.
    """
    part, rng = new_part(), Random("cut")
    columns, rows = 14, 10
    ragged = [rng.uniform(.80, 1.) for _ in range(columns + 1)]
    strokes = [rng.uniform(.80, 1.16) for _ in range(12)]
    points, colors, normals = [], [], []
    for row in range(rows + 1):
        v = 2*row/rows - 1
        for column in range(columns + 1):
            x = column/columns - .5
            tall = .5*ragged[column]*max(.05, 1 - abs(2*x)**3.2)**.5
            points.append((x, v*tall, .055*(1 - v*v)**.5 - .47*x*x - .012))
            into = exp(-(v/.34)**2)
            stroke = strokes[int((x + .5)*4.99 + (6 if v > 0 else 0) + .3*v)]
            colors.append(shade(mix(SAPWOOD, HEARTWOOD, .75*into), 1.25*stroke*(1 - .62*exp(-(v/.13)**2))))
            normals.append(unit((.94*x, -.60*max(-1., min(1., 5*v)), 1.)))
    across = columns + 1
    faces = [face for row in range(rows) for column in range(columns) for at in (row*across + column,)
             for face in ((at, at + 1, at + across + 1), (at, at + across + 1, at + across))]
    mesh(part, points, faces, colors, [(.2*x, .2*y) for x, y, _ in points], CHAR)
    part["normals"] = [a for n in normals for a in n]
    return part


def tool(kind):
    part = new_part()
    haft = lambda length, thick: pole(part, (0., -.10, 0.), (0., length, 0.), thick, (.205, .125, .068), 1., bow=.006,
                                      sides=10, tip=.94, ends=PALE_TIMBER)
    if kind == "stone-axe":
        haft(.62, .015)
        worn_fragment(part, sphere(2), Random(7), (.055, .515, 0.), (.20, .085, .034), 0., STONE, shade(FIELDSTONE, .9),
                      soot=0., power=3.2)
        for turn in range(5):
            y = .505 + .024*turn
            pole(part, (-.022, y, -.021), (.024, y + .008, .021), .006, CORD, turn, sides=5, bow=0., kind=ASH, ends=CORD)
    elif kind == "axe":
        haft(.68, .015)
        block(part, (.015, .615, 0.), (.085, .060, .036), 0., IRON, METAL, bevel=.006)
        block(part, (.085, .612, 0.), (.080, .088, .018), 0., shade(IRON, 1.4), METAL, bevel=.008)
        block(part, (.132, .610, 0.), (.024, .125, .006), 0., shade(IRON, 3.2), METAL, bevel=.002)
    elif kind == "pick":
        haft(.74, .017)
        pole(part, (0., .69, 0.), (.285, .625, 0.), .019, shade(IRON, 1.3), 0., kind=METAL, ends=IRON, tip=.22, bow=.0)
        pole(part, (0., .69, 0.), (-.235, .640, 0.), .019, shade(IRON, 1.3), 0., kind=METAL, ends=IRON, tip=.35, bow=.0)
        block(part, (0., .690, 0.), (.060, .052, .044), 0., IRON, METAL, bevel=.006)
    elif kind == "hammer":
        haft(.34, .013)
        block(part, (.012, .320, 0.), (.125, .050, .048), 0., shade(IRON, 1.2), METAL, bevel=.007)
    elif kind == "maul":
        haft(.70, .019)
        worn_fragment(part, sphere(2), Random(19), (0., .595, 0.), (.225, .135, .135), 0., STONE, FIELDSTONE, soot=0., power=2.8)
        for turn in range(4):
            y = .625 + .024*turn
            pole(part, (-.03, y, -.070), (.03, y, .070), .007, CORD, turn, sides=5, bow=0., kind=ASH, ends=CORD)
    elif kind == "knife":
        pole(part, (0., -.055, 0.), (0., .055, 0.), .013, (.205, .125, .068), 1., sides=9, bow=0., ends=PALE_TIMBER)
        block(part, (.004, .125, 0.), (.026, .140, .004), 0., shade(IRON, 2.6), METAL, bevel=.0015)
    return part


def cut_wood():
    """Placed things, by the look that the server sends for each."""
    trunks = {f"felled-trunk-{species}#from{TRUNKS[size][0]}": trunk(species, size)
              for species in BARKS for size in range(len(TRUNKS))}
    return trunks | {"felled-branches": branches()}


def stumps():
    """Things the map places, by the look that it gives each."""
    return {"stump-" + species: stump(species) for species in BARKS}


def work_parts():
    """Bits and tools, which only the client's own work effects use."""
    return ({"bit." + kind: bit(kind) for kind in ("wood", "stone", "clay", "leaf", "spark")} | {"cut-mark": cut_mark()}
            | {"tool." + kind: tool(kind) for kind in ("stone-axe", "axe", "pick", "hammer", "maul", "knife")})
