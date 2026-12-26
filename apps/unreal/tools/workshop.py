"""Model the workshop pieces, ore rocks, clay banks and small piles that have no released art.

They use the campfire's worn stone, split wood and single paint (see hearth.py), so the whole
camp looks like one hand made it. Vertex color is the tint and the second UV channel names the
kind of surface.

- Pieces are in metres, stand on zero and keep their working side toward +X, which Unreal
  also calls forward.
- Map objects fill a one-metre box because the map scales them to each rock's own size. The
  client buries the lowest sixth, so nothing down there is worth detail.
- A low wall is drawn from halves: one from the middle of its square to an edge, turned toward
  each side that it runs to. The client chooses the sides by the server's own rule
  (native/simulation/src/hearth/wall.rs). Halves overlap in the middle, so ends, corners and
  crossings need no models of their own. They reach 0.3 m into the ground for a slope.
- Convex shapes are wound by testing each face against the middle of the shape. Do that rather
  than reasoning about corner order.
"""

from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random

from hearth import ASH, CHAR, STONE, WOOD, mesh, mottling, sphere, unit, worn_fragment

METAL = .875
FIELDSTONE = (.115, .110, .101)
TIMBER, PALE_TIMBER, BARK = (.155, .092, .050), (.235, .150, .083), (.075, .050, .031)
CLAY, BAKED_CLAY, BRICK = (.215, .120, .072), (.265, .130, .070), (.235, .082, .045)
IRON, CORD, HIDE, LEATHER = (.105, .108, .115), (.26, .19, .11), (.36, .235, .145), (.17, .078, .036)
SHADOW = (.006, .005, .004)

# Streaks show from a distance and lumps catch the light nearby: tint, then surface.
ORES = {
    "ore.copper": ((.040, .205, .135), (.55, .215, .085), METAL),
    "ore.tin": ((.350, .335, .300), (.060, .052, .048), METAL),
    "ore.iron": ((.235, .066, .028), (.150, .052, .030), STONE),
    "ore.silver": ((.042, .044, .050), (.66, .66, .64), METAL),
    "ore.gold": ((.470, .440, .390), (.86, .53, .125), METAL),
    "ore.crystal": ((.340, .370, .450), (.36, .60, .92), METAL),
    "ore.star": ((.030, .034, .050), (.17, .20, .29), METAL),
    "ore.mountain-copper": ((.400, .115, .055), (.88, .34, .13), METAL),
}
# What lies on the ground, found there or after breaking, burning, smelting or dropping: shape, tint, surface.
PILES = {
    "stone": ("rubble", (.175, .167, .153), STONE), "knappable_flint": ("lumps", (.040, .042, .048), STONE),
    "bone": ("bones", (.56, .49, .37), ASH),
    "copper_ore": ("lumps", (.12, .20, .13), STONE), "tin_ore": ("lumps", (.085, .076, .070), METAL),
    "iron_ore": ("lumps", (.20, .072, .038), STONE), "silver_ore": ("lumps", (.40, .40, .40), METAL),
    "gold_ore": ("lumps", (.62, .39, .11), METAL), "star_iron": ("lumps", (.12, .14, .20), METAL),
    "mountain_copper_ore": ("lumps", (.62, .235, .095), METAL), "crystal": ("shards", (.36, .60, .92), METAL),
    "clay": ("lumps", CLAY, ASH), "charcoal": ("lumps", (.020, .018, .016), CHAR),
    "brick": ("bars", BRICK, STONE), "plank": ("boards", PALE_TIMBER, CHAR),
    "hide": ("sheets", HIDE, ASH), "leather": ("sheets", LEATHER, ASH),
    "bronze_bar": ("bars", (.55, .30, .115), METAL), "iron_bar": ("bars", (.23, .235, .25), METAL),
    "steel_bar": ("bars", (.47, .49, .52), METAL), "silver_bar": ("bars", (.80, .80, .78), METAL),
    "gold_bar": ("bars", (.95, .62, .17), METAL), "skysteel_bar": ("bars", (.19, .27, .47), METAL),
    "orichalcum_bar": ("bars", (.93, .39, .16), METAL),
}


def new_part():
    return {"material": "hearth", "positions": [], "normals": [], "indices": [], "uvs": [], "colors": []}


def shade(tint, tone):
    return tuple(max(.003, a * tone) for a in tint)


def cross(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])


def minus(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mix(a, b, t):
    return tuple(x + (y - x)*t for x, y in zip(a, b))


def axes(along):
    """Two directions square to this one."""
    side = unit(cross((0., 1., 0.) if abs(along[1]) < .9 else (1., 0., 0.), along))
    return side, cross(along, side)


def convex(part, points, faces, tint, kind, uvs):
    middle = tuple(sum(p[i] for p in points)/len(points) for i in range(3))
    wound = []
    for a, b, c in faces:
        out = cross(minus(points[b], points[a]), minus(points[c], points[a]))
        away = minus(points[a], middle)
        wound.append((a, b, c) if sum(x*y for x, y in zip(out, away)) > 0 else (a, c, b))
    colors = [shade(tint, 1 + .16*mottling(*p, 3.)) for p in points]
    mesh(part, points, wound, colors, uvs, kind)


def block(part, center, size, yaw, tint, kind, bevel=.008, tilt=0., flare=1.):
    """A box with worn edges. `tilt` turns it about its own depth, for the stones of an arch.
    `flare` widens its foot, for a cast bar."""
    half = [a/2 for a in size]
    longest = max(range(3), key=lambda i: size[i])
    points, uvs, where = [], [], {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                for face in range(3):
                    p = [s*(h - (0. if i == face else min(bevel, .45*h)))
                         for i, (s, h) in enumerate(zip((sx, sy, sz), half))]
                    foot = 1. if sy > 0 else flare
                    p[0], p[2] = p[0]*foot, p[2]*foot
                    where[sx, sy, sz, face] = len(points)
                    uvs.append((sum(p[i] for i in range(3) if i != longest), p[longest]))
                    y, z = p[1]*cos(tilt) - p[2]*sin(tilt), p[1]*sin(tilt) + p[2]*cos(tilt)
                    points.append((center[0] + p[0]*cos(yaw) - z*sin(yaw), center[1] + y,
                                   center[2] + p[0]*sin(yaw) + z*cos(yaw)))
    faces = []

    def quad(*ring):
        corners = [where[key] for key in ring]
        faces.extend((corners[:3], [corners[0], *corners[2:]]))

    def at(axis, side, *rest):
        """The corner on this side of one axis, with the other two axes in order."""
        signs = list(rest)
        signs.insert(axis, side)
        return tuple(signs)

    for axis in range(3):
        for side in (-1, 1):
            quad(*((*at(axis, side, a, b), axis) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))))
            # Four worn edges run along this axis, one for each pair of sides around it.
            u, v = [i for i in range(3) if i != axis]
            for turn in (-1, 1):
                quad(*((*at(axis, end, side, turn), face) for end, face in ((-1, u), (1, u), (1, v), (-1, v))))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                faces.append([where[sx, sy, sz, face] for face in range(3)])
    convex(part, points, faces, tint, kind, uvs)


def pole(part, a, b, radius, tint, phase, *, kind=CHAR, ends=PALE_TIMBER, tip=.88, sides=14, bow=.012):
    """A slightly bent, tapering length of wood, cord or metal between two points."""
    along = unit(minus(b, a))
    length = hypot(*minus(b, a))
    side, up = axes(along)
    steps = max(1, min(9, int(length/.12)))
    points, colors, uvs, faces, seams = [], [], [], [], []
    stride = sides + 1
    for row in range(steps + 1):
        t = row/steps
        middle = mix(a, b, t)
        bend = bow*length*sin(pi*t)
        r = radius*(1 + (tip - 1)*t)*(1 + .05*sin(9*t + phase))
        seams.append((row*stride, row*stride + sides))
        for i in range(stride):
            angle = tau*(i % sides)/sides
            knot = 1 + .045*sin(3*angle + phase + 5*t) + .02*sin(7*angle - 9*t)
            u, v = r*knot*cos(angle) + bend*cos(phase), r*knot*sin(angle) + bend*sin(phase)
            points.append(tuple(m + u*s + v*w for m, s, w in zip(middle, side, up)))
            colors.append(shade(tint, .86 + .22*sin(5*angle + 11*t + phase)*sin(17*t + 2*angle) + .10*t))
            uvs.append((tau*radius*i/sides, length*t))
            if row < steps and i < sides:
                j = row*stride + i
                faces.extend(((j, j+1, j+stride), (j+1, j+stride+1, j+stride)))
    mesh(part, points, faces, colors, uvs, kind, seams)
    for row, reverse in ((0, True), (steps, False)):
        middle = mix(a, b, row/steps)
        rim = points[row*stride:row*stride + sides]
        middle = tuple(sum(p[i] for p in rim)/sides for i in range(3))
        cap = [(0, i+1, (i+1) % sides + 1) for i in range(sides)]
        if reverse:
            cap = [(x, z, y) for x, y, z in cap]
        mesh(part, [middle, *rim], cap, [ends]*(sides + 1),
             [(0., 0.), *((radius*cos(tau*i/sides), radius*sin(tau*i/sides)) for i in range(sides))],
             WOOD if kind == CHAR else kind)


def turned(part, profile, tint, kind, *, sides=40, rough=.012, phase=0., tone=lambda x, y, z: 1.):
    """A round wall from its foot to its rim, given as radius and height."""
    points, colors, faces = [], [], []
    for row, (r, y) in enumerate(profile):
        for i in range(sides):
            a = tau*i/sides
            lump = r + rough*(sin(3*a + phase + 4*y) + .6*sin(7*a - 9*y) + .4*sin(13*a + 21*y))
            x, z = lump*cos(a), lump*sin(a)
            points.append((x, y, z))
            colors.append(shade(tint, tone(x, y, z)*(1 + .17*mottling(x, y, z, phase))))
            if row:
                here, after = row*sides + i, row*sides + (i + 1) % sides
                faces.extend(((here - sides, here, after - sides), (after - sides, here, after)))
    mesh(part, points, faces, colors, [(p[0], p[2]) for p in points], kind)


def lid(part, radius, y, tint, kind=ASH, sides=24):
    """A flat round floor, for the dark inside of an oven or a chimney."""
    points = [(0., y, 0.), *((radius*cos(tau*i/sides), y, radius*sin(tau*i/sides)) for i in range(sides))]
    mesh(part, points, [(0, (i + 1) % sides + 1, i + 1) for i in range(sides)], [tint]*len(points),
         [(p[0], p[2]) for p in points], kind)


def mouth(part, rng, topology, distance, width, height, tint):
    """A dark opening toward +X under an arch of stones."""
    block(part, (distance - .06, height*.46, 0.), (.16, height*.92, width), 0., SHADOW, ASH, bevel=.05)
    stones = 9
    for i in range(stones):
        a = pi*i/(stones - 1)
        z, y = .5*(width + .09)*cos(a), .03 + (height - .02)*sin(a)
        size = (.17, rng.uniform(.095, .125), rng.uniform(.095, .13))
        worn_fragment(part, topology, rng, (distance + .01, max(0., y - size[1]/2), z), size,
                      rng.uniform(-.15, .15), STONE, shade(tint, rng.uniform(.75, 1.2)), soot=0.)


def workbench():
    part, rng = new_part(), Random(611)
    for i in range(4):
        block(part, (-.189 + .126*i, .862 + .004*(i % 2), 0.), (.122, .062, 1.44 + .03*(i % 3)), 0.,
              shade(PALE_TIMBER, rng.uniform(.80, 1.12)), CHAR, bevel=.007)
    legs = [(sx*.19, sz*.58) for sx in (-1, 1) for sz in (-1, 1)]
    for i, (x, z) in enumerate(legs):
        pole(part, (x*1.35, 0., z*1.04), (x, .835, z), .043, shade(TIMBER, .9 + .07*i), i*1.7)
    for sz in (-1, 1):
        pole(part, (-.24, .27, sz*.595), (.24, .27, sz*.595), .027, TIMBER, 3. + sz)
    pole(part, (0., .27, -.60), (0., .27, .60), .030, TIMBER, 5.)
    # A mallet, a chisel and an offcut say what the table is for.
    pole(part, (.02, .932, -.36), (.10, .932, -.12), .014, PALE_TIMBER, 1., tip=1.)
    block(part, (.005, .938, -.405), (.085, .080, .145), .32, TIMBER, CHAR, bevel=.012)
    pole(part, (-.10, .907, .10), (-.12, .907, .21), .013, TIMBER, 2., tip=1.1)
    block(part, (-.133, .905, .275), (.020, .006, .13), .18, IRON, METAL, bevel=.002)
    block(part, (.07, .915, .37), (.16, .045, .24), -.4, PALE_TIMBER, CHAR)
    return part


def kiln():
    part, rng, stones = new_part(), Random(1207), sphere(2)
    turned(part, [(.60, 0.), (.60, .22), (.585, .45), (.53, .68), (.43, .89), (.30, 1.06), (.17, 1.18),
                  (.13, 1.26), (.145, 1.30), (.105, 1.30), (.095, 1.20)],
           BAKED_CLAY, STONE, rough=.011, phase=2.,
           tone=lambda x, y, z: (.82 + .18*min(1., y/.25))*(1. - .62*max(0., min(1., (y - 1.05)/.25)))
           * (1. - .5*exp(-((x - .6)**2 + (y - .47)**2 + z*z)/.045)))
    lid(part, .12, 1.21, SHADOW)
    for i in range(15):
        a = tau*(i + .5)/15
        if abs(atan2(sin(a), cos(a))) < .55:
            continue
        size = (rng.uniform(.20, .27), rng.uniform(.13, .20), rng.uniform(.13, .17))
        worn_fragment(part, stones, rng, (.615*cos(a), 0., .615*sin(a)), size, a + pi/2 + rng.uniform(-.2, .2),
                      STONE, shade(FIELDSTONE, rng.uniform(.75, 1.35)), soot=0.)
    mouth(part, rng, stones, .625, .30, .40, FIELDSTONE)
    return part


def furnace():
    part, rng, stones = new_part(), Random(2311), sphere(2)
    # Mortar shows between the courses, and the bricks lean in toward the chimney.
    def radius(y):
        return .60 - .06*y if y < .62 else .563 - .30*min(1., (y - .62)/.62)
    levels = [i*.09 for i in range(20)]
    turned(part, [(radius(y) - .018, y) for y in levels] + [(.17, 1.71), (.16, 1.50)], CLAY, STONE, rough=.004)
    lid(part, .165, 1.55, SHADOW)
    for row, y in enumerate(levels[:-1]):
        r = radius(y + .045) - .035
        count = max(8, round(tau*r/.235))
        for i in range(count):
            a = tau*(i + .5*(row % 2))/count
            facing = atan2(sin(a), cos(a))
            if y < .44 and abs(facing) < .34:
                continue
            soot = 1. - .55*max(0., (y - 1.30)/.45)
            block(part, (r*cos(a), y + .045, r*sin(a)), (.115, .078, tau*r/count - .014), a,
                  shade(BRICK, rng.uniform(.66, 1.25)*soot), STONE, bevel=.009)
    for i in range(13):
        a = .42 + (tau - .84)*i/12
        size = (rng.uniform(.19, .27), rng.uniform(.10, .17), rng.uniform(.13, .17))
        worn_fragment(part, stones, rng, (.645*cos(a), 0., .645*sin(a)), size, a + pi/2, STONE,
                      shade(FIELDSTONE, rng.uniform(.75, 1.3)), soot=0.)
    mouth(part, rng, stones, .575, .30, .42, FIELDSTONE)
    # A clay pipe for the bellows, low on one side.
    pole(part, (.18, .30, .72), (.12, .24, .50), .055, BAKED_CLAY, 1., kind=STONE, ends=SHADOW, tip=.8)
    return part


def tanning_rack():
    part, rng = new_part(), Random(907)
    feet = [(-.03, -.60), (-.03, .60)]
    for i, (x, z) in enumerate(feet):
        pole(part, (x, 0., z), (x + .02, 1.70, z*.97), .038, shade(TIMBER, .92 + .1*i), 1.3*i)
        pole(part, (x - .42, 0., z*1.05), (x + .01, 1.28, z*.98), .030, BARK, 2. + i)
    for y, r in ((1.60, .032), (.24, .030)):
        pole(part, (.0, y, -.70), (.0, y, .70), r, TIMBER, y)
    # Turns of cord hold each joint.
    for z in (-.585, .585):
        for y in (1.60, .24):
            for turn in range(3):
                pole(part, (.055, y - .05 + .03*turn, z - .06), (.055, y - .03 + .03*turn, z + .06), .008,
                     CORD, turn, bow=.05, sides=6)

    def edge(a):
        """A stretched hide: four pulled legs, a neck and a tail."""
        pull = abs(cos(a))**.55, abs(sin(a))**.55
        reach = .10*max(0., cos(4*(a - .62)))**3 + .02*sin(7*a)
        return ((.42 + reach)*pull[0]*(1 if cos(a) > 0 else -1), (.50 + reach)*pull[1]*(1 if sin(a) > 0 else -1))

    sides, rings = 48, 7
    for face in (1, -1):
        points, colors, faces = [], [], []
        # One vertex in the middle, so that the light runs smoothly across it.
        at = lambda row, i: 1 + (row - 1)*sides + i % sides if row else 0
        for row in range(rings + 1):
            f = row/rings
            for i in range(sides if row else 1):
                z, y = edge(tau*i/sides)
                z, y = z*f, y*f
                sag = .022*(1 - f*f) + .006*sin(9*z)*sin(8*y)
                points.append((sag + face*.004*(1.2 - f), .92 + y, z))
                back = exp(-(z/.12)**2)
                colors.append(shade(HIDE, (.86 - .24*back + .13*mottling(z, y, 0., 4.))*(1.06 if face > 0 else .8)))
                if row:
                    ring = [(at(row - 1, i + 1), at(row, i), at(row, i + 1))]
                    if row > 1:
                        ring.append((at(row - 1, i), at(row, i), at(row - 1, i + 1)))
                    faces.extend(ring if face < 0 else [(a, c, b) for a, b, c in ring])
        mesh(part, points, faces, colors, [(p[2], p[1]) for p in points], ASH)
    for i in range(16):
        z, y = edge(tau*(i + .5)/16)
        up = abs(y) > abs(z)
        far = (.0, (1.60 if y > 0 else .24) if up else .92 + y*1.05, z*1.05 if up else (.60 if z > 0 else -.60))
        pole(part, (.004, .92 + y*.97, z*.97), far, .0045, CORD, i, sides=6, bow=.01)
    # A scraper leaning at the foot.
    pole(part, (.16, .0, .30), (.05, .52, .26), .014, PALE_TIMBER, 4., tip=1.)
    return part


def anvil():
    part, rng = new_part(), Random(431)
    pole(part, (0., 0., 0.), (0., .46, 0.), .255, BARK, 2., sides=28, bow=0., tip=.93)
    for i in range(4):
        a = tau*(i + .5)/4
        pole(part, (.205*cos(a), .40, .205*sin(a)), (.14*cos(a), .475, .14*sin(a)), .010, IRON, i, kind=METAL,
             ends=IRON, sides=6, bow=0.)
    # Foot, waist and body, with the horn along the smith's left.
    block(part, (0., .490, 0.), (.20, .070, .30), 0., shade(IRON, .75), METAL, bevel=.012, flare=1.12)
    block(part, (0., .575, 0.), (.115, .115, .17), 0., shade(IRON, .8), METAL, bevel=.014, flare=1.28)
    block(part, (0., .690, .02), (.140, .120, .34), 0., IRON, METAL, bevel=.010)
    block(part, (0., .757, .02), (.146, .020, .345), 0., shade(IRON, 1.9), METAL, bevel=.006)
    pole(part, (0., .706, -.14), (0., .738, -.385), .062, shade(IRON, 1.25), 0., kind=METAL, ends=IRON, tip=.14,
         sides=20, bow=0.)
    pole(part, (-.03, .785, .02), (.27, .782, .13), .013, PALE_TIMBER, 1., tip=1.05, bow=0.)
    block(part, (-.045, .795, .012), (.052, .050, .115), .34, shade(IRON, .9), METAL, bevel=.008)
    return part


def fit_unit_box(part):
    p = part["positions"]
    bounds = [(min(p[i::3]), max(p[i::3])) for i in range(3)]
    sizes = [hi - lo for lo, hi in bounds]
    part["positions"] = [(v - bounds[i % 3][0])/sizes[i % 3] - (0. if i % 3 == 1 else .5) for i, v in enumerate(p)]
    n = part["normals"]
    part["normals"] = [v for at in range(0, len(n), 3)
                       for v in unit(tuple(n[at + i]*sizes[i] for i in range(3)))]
    return part


def ore_rock(key):
    """Several stones grown together, with ore packed along two seams that cross them all."""
    streak, lump, kind = ORES[key]
    part, rng = new_part(), Random("rock " + key)
    stone = (.034, .033, .037) if key == "ore.star" else shade(FIELDSTONE, rng.uniform(.85, 1.1))
    turn = rng.uniform(0., tau)
    heap = [(0., 0., .66, .94, .58, 4), (.23, .08, .50, .66, .54, 4), (-.20, .13, .52, .74, .46, 4),
            (.04, -.26, .54, .50, .44, 3), (-.28, -.20, .34, .34, .38, 3), (.10, .33, .40, .30, .30, 3),
            (.40, -.14, .24, .24, .28, 3)]
    for x, z, w, h, d, detail in heap:
        worn_fragment(part, sphere(detail), rng, (x*cos(turn) - z*sin(turn), 0., x*sin(turn) + z*cos(turn)),
                      (w, h*rng.uniform(.88, 1.06), d), rng.uniform(0., tau), STONE,
                      shade(stone, rng.uniform(.78, 1.2)), soot=0., power=rng.uniform(2.3, 3.3))

    seams = [(unit((rng.uniform(-.6, .6), 1., rng.uniform(-.6, .6))), .50),
             (unit((1., rng.uniform(-.3, .5), rng.uniform(-.9, .9))), .02)]
    points = list(zip(*[iter(part["positions"])]*3))
    depth = []
    for i, p in enumerate(points):
        wander = .055*sin(9*p[0] + 7*p[2]) + .03*mottling(*p, 1.)
        depth.append(min(abs(sum(a*b for a, b in zip(p, n)) - at + wander) for n, at in seams))
        part["colors"][4*i:4*i + 3] = mix(part["colors"][4*i:4*i + 3], shade(streak, .75 + .5*rng.random()),
                                          min(1., 1.3*exp(-(depth[i]/.055)**2)))

    normals = list(zip(*[iter(part["normals"])]*3))
    crystal = key == "ore.crystal"
    reach, gap, most = (.05, .10, 15) if crystal else (.050, .038, 88)
    seats = [i for i, p in enumerate(points) if p[1] > .22 and normals[i][1] > -.15 and depth[i] < reach]
    chosen = []
    for i in rng.sample(seats, len(seats)):
        if all(hypot(*minus(points[i], points[j])) > gap for j in chosen):
            chosen.append(i)
        if len(chosen) == most:
            break
    small = sphere(1)
    for i in chosen:
        p, n = points[i], normals[i]
        tint = shade(lump, rng.uniform(.6, 1.25))
        if crystal:
            for _ in range(rng.choice((2, 3, 4))):
                lean = unit(tuple(a + rng.uniform(-.5, .5) + (.35 if axis == 1 else 0.) for axis, a in enumerate(n)))
                shard(part, minus(p, tuple(.04*a for a in lean)), lean, rng.uniform(.15, .40), rng.uniform(.022, .055), tint)
        else:
            w = rng.uniform(.035, .10)*(1. - 5*depth[i])
            size = (w, w*rng.uniform(.55, .9), w*rng.uniform(.7, 1.2))
            worn_fragment(part, small, rng, (p[0] - .28*w*n[0], p[1] - .28*w*n[1] - size[1]/2, p[2] - .28*w*n[2]), size,
                          rng.uniform(0., tau), kind, tint, soot=0.)
    return fit_unit_box(part)


def shard(part, foot, along, length, radius, tint):
    """A six-sided crystal with a point."""
    side, up = axes(along)
    points, uvs = [], []
    for t, r in ((0., .9), (.74, 1.), (1., .06)):
        for i in range(6):
            a = tau*i/6
            points.append(tuple(f + length*t*n + radius*r*(cos(a)*s + sin(a)*u)
                                for f, n, s, u in zip(foot, along, side, up)))
            uvs.append((radius*a, length*t))
    # Flat facets need their own corners.
    for row in range(2):
        for i in range(6):
            j, k = row*6 + i, row*6 + (i + 1) % 6
            corners = [j, k, k + 6, j + 6]
            mesh(part, [points[c] for c in corners], [(0, 1, 2), (0, 2, 3)],
                 [shade(tint, (.62 + .1*((i*5) % 4))*(1.35 if c >= 6 else .8)) for c in corners],
                 [uvs[c] for c in corners], METAL)


def clay_bank(dug):
    """A low bank of wet clay with a cut face, or the hollow left after digging it out."""
    part, rng = new_part(), Random(77)
    sides, rings = 72, 18
    points, colors, faces = [], [], []
    for row in range(rings + 1):
        f = row/rings
        for i in range(sides):
            a = tau*i/sides
            edge = .46 + .025*sin(3*a + 1.) + .018*sin(5*a) + .010*sin(11*a)
            x, z = edge*f*cos(a), edge*f*sin(a)
            wet = .55 + .45*sin(7*x + 2.)*cos(6*z)
            if dug:
                # A raised lip around a hollow, with the marks of digging in it.
                y = .16 + .84*exp(-((f - .80)/.15)**2) - .10*f + .10*sin(23*x + 6*z)*max(0., 1 - f/.7)
            else:
                top = 1 - max(0., f - .30)**2*1.75
                cut = max(0., x - .10)/.36
                y = top*(1 - .72*min(1., cut)**.6) + .035*sin(19*x)*sin(17*z) + .03*sin(41*z + 9*x)*min(1., cut*3)
            y *= 1 - max(0., f - .9)*9.5
            points.append((x, max(0., y), z))
            tone = (.80 + .22*mottling(x, y, z, 2.) + .12*wet)*(.70 if dug and f < .68 else 1.)
            colors.append(shade(CLAY, tone))
            if row:
                here, after = row*sides + i, row*sides + (i + 1) % sides
                faces.extend(((here - sides, after - sides, here), (after - sides, after, here)))
    mesh(part, points, faces, colors, [(p[0], p[2]) for p in points], ASH)
    lumps = sphere(1)
    for _ in range(26):
        a, r = rng.uniform(0., tau), rng.uniform(.36, .47)
        w = rng.uniform(.03, .075)
        worn_fragment(part, lumps, rng, (r*cos(a), 0., r*sin(a)), (w, w*(3. if dug else 1.5), w), a, ASH,
                      shade(CLAY, rng.uniform(.75, 1.15)), soot=0.)
    return fit_unit_box(part)


def pile(name):
    shape, tint, kind = PILES[name]
    part, rng = new_part(), Random("pile " + name)
    if shape in ("lumps", "rubble"):
        spots = [(0., 0., .02), *((.105*cos(a), 0., .105*sin(a)) for a in (.3, 1.5, 2.8, 4., 5.2)), (.02, .07, -.01)]
        for x, y, z in spots:
            w = rng.uniform(.085, .135)
            worn_fragment(part, sphere(2), rng, (x, y, z), (w, w*rng.uniform(.62, .85), w*rng.uniform(.75, 1.)),
                          rng.uniform(0., tau), kind, shade(tint, rng.uniform(.7, 1.25)), soot=0.,
                          power=6. if shape == "rubble" else 2.3)
    elif shape == "shards":
        worn_fragment(part, sphere(2), rng, (0., 0., 0.), (.20, .07, .17), .4, STONE, FIELDSTONE, soot=0.)
        for i in range(9):
            a = tau*i/9
            shard(part, (.045*cos(a), .035, .045*sin(a)), unit((.6*cos(a), 1., .6*sin(a))), rng.uniform(.10, .19),
                  rng.uniform(.014, .024), shade(tint, rng.uniform(.8, 1.2)))
    elif shape == "bones":
        for i, (yaw, y, reach) in enumerate(((.3, .018, .15), (1.45, .022, .11), (2.5, .046, .13))):
            x, z = reach*cos(yaw), reach*sin(yaw)
            pole(part, (-x, y, -z), (x, y, z), .013, tint, i, kind=kind, ends=tint, tip=1., sides=8, bow=.04)
            for end in (-1, 1):
                worn_fragment(part, sphere(2), rng, (end*x, y - .006, end*z), (.050, .040, .058), -yaw, kind,
                              shade(tint, rng.uniform(.85, 1.1)), soot=0., power=2.3)
    elif shape == "bars":
        for x, y, z, yaw in ((-.055, .026, 0., .04), (.055, .026, .012, -.06), (.004, .078, .003, .55)):
            block(part, (x, y, z), (.075, .050, .20), yaw, shade(tint, rng.uniform(.85, 1.12)), kind, bevel=.007,
                  flare=1. if kind == STONE else 1.18)
    elif shape == "boards":
        for i in range(4):
            block(part, (rng.uniform(-.02, .02) + .09*(i % 2) - .045, .015 + .029*(i // 2), 0.),
                  (.088, .026, .78), rng.uniform(-.05, .05), shade(tint, rng.uniform(.8, 1.1)), kind, bevel=.004)
    else:
        for i in range(3):
            block(part, (.01*i, .012 + .020*i, -.012*i), (.30 - .02*i, .017, .38 - .03*i), .12*i,
                  shade(tint, rng.uniform(.8, 1.1)), kind, bevel=.008)
        pole(part, (-.17, .045, .03), (.17, .045, .03), .006, CORD, 1., sides=6, bow=0., kind=ASH, ends=CORD)
    return part


def wall_half(variant):
    """Dry stone from the middle of a section to its edge along +X."""
    part, rng = new_part(), Random(f"wall {variant}")
    fine, coarse = sphere(2), sphere(1)
    # Nothing shines through the joints: a dark heart fills the wall behind its two faces.
    block(part, (.15, .17, 0.), (.60, .90, .20), 0., shade(FIELDSTONE, .22), STONE)
    y = -.30
    for course, height in enumerate((.17, .15, .16, .14, .125, .12)):
        lean = .012*course
        for side in (-1, 1):
            # It starts behind the middle, so that the outside of a corner is closed too.
            first, second = rng.uniform(-.02, .06), rng.uniform(.23, .33)
            for start, end in ((-.19, first), (first, second), (second, .5)):
                size = (end - start + .035, height*rng.uniform(1.06, 1.20), rng.uniform(.19, .235))
                center = ((start + end)/2, y + rng.uniform(-.006, .006), side*(.105 - lean/2 + rng.uniform(-.008, .008)))
                worn_fragment(part, coarse if course == 0 else fine, rng, center, size, rng.uniform(-.09, .09), STONE,
                              shade(FIELDSTONE, rng.uniform(.62, 1.55)), soot=0., power=rng.uniform(4.5, 8.))
        # The end of a line shows this stone between the two faces.
        worn_fragment(part, coarse if course == 0 else fine, rng, (.455, y, rng.uniform(-.02, .02)),
                      (.11, height*1.12, .20), 0., STONE, shade(FIELDSTONE, rng.uniform(.62, 1.4)), soot=0.)
        y += height
    # Flat stones laid across hold both faces together.
    cut = rng.uniform(.13, .20)
    for start, end in ((-.17, cut), (cut, .5)):
        size = (end - start + .03, rng.uniform(.105, .135), rng.uniform(.34, .40))
        worn_fragment(part, fine, rng, ((start + end)/2, y - .012, rng.uniform(-.012, .012)), size, rng.uniform(-.12, .12),
                      STONE, shade(FIELDSTONE, rng.uniform(.8, 1.6)), soot=0., power=rng.uniform(4.5, 8.))
    return part


def pieces():
    """Placed pieces and piles, by the look that the server sends for each."""
    models = {"workshop.workbench": workbench, "workshop.kiln": kiln, "workshop.tanning-rack": tanning_rack,
              "workshop.furnace": furnace, "workshop.anvil": anvil}
    walls = {f"wall.low-stone#half{i}": wall_half(i) for i in range(3)}
    return {key: build() for key, build in models.items()} | walls | {"pile:" + name: pile(name) for name in PILES}


def grounds():
    """Things the map places, by the look that it gives each."""
    return {key: ore_rock(key) for key in ORES} | {"clay.bank": clay_bank(False), "clay.dug": clay_bank(True)}
