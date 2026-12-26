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
TURF, DRESSED_STONE = (.062, .096, .038), (.165, .158, .144)
OLD_TIMBER, ANTLER = (.092, .058, .035), (.36, .30, .22)
EREBITE_ORE, EREBITE_BAR, EREBITE_VEIN = (.036, .024, .062), (.046, .032, .076), (.13, .058, .22)
LIMESTONE_PALE, LIMESTONE_SEAM, LIME_WHITE = (.58, .54, .44), (.41, .37, .29), (.78, .76, .70)
SLATE_DARK, SLATE_CLEAVE, SLATE_SPLIT = (.078, .105, .148), (.135, .175, .235), (.115, .148, .200)
NIGHT_GLASS, NIGHT_GLASS_EDGE, BASALT_ASH = (.014, .016, .022), (.042, .054, .072), (.048, .046, .044)
BOG_OAK, BOG_HEART, BOG_PEAT, BOG_WATER, BOG_MOSS = (
    (.022, .018, .015), (.054, .038, .024), (.068, .054, .038), (.012, .010, .007), (.058, .092, .034)
)
AMBER_GOLD, AMBER_HONEY, AMBER_DEEP, GRAVEL_DARK, PINE_NEEDLE = (
    (.88, .34, .022), (.98, .56, .065), (.54, .14, .012), (.092, .086, .076), (.165, .095, .040)
)
PEARL_SHEEN, PEARL_ROSE, MUSSEL_DARK, MUSSEL_NACRE, RIVER_SILT = (
    (.95, .93, .87), (.92, .84, .84), (.040, .048, .072), (.48, .54, .60), (.082, .090, .088)
)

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
    "erebite_ore": ("lumps", EREBITE_ORE, METAL),
    "clay": ("lumps", CLAY, ASH), "charcoal": ("lumps", (.020, .018, .016), CHAR),
    "limestone": ("rubble", LIMESTONE_PALE, STONE), "lime": ("lumps", LIME_WHITE, ASH),
    "slate": ("slabs", SLATE_DARK, STONE), "slates": ("slates", SLATE_SPLIT, STONE),
    "great_antler": ("antler", ANTLER, ASH),
    "night_glass": ("glass", NIGHT_GLASS, METAL),
    "black_oak": ("timber", BOG_OAK, CHAR),
    "amber": ("amber", AMBER_GOLD, METAL),
    "river_pearl": ("pearls", PEARL_SHEEN, METAL),
    "brick": ("bars", BRICK, STONE), "plank": ("boards", PALE_TIMBER, CHAR),
    "hide": ("sheets", HIDE, ASH), "leather": ("sheets", LEATHER, ASH),
    "bronze_bar": ("bars", (.55, .30, .115), METAL), "iron_bar": ("bars", (.23, .235, .25), METAL),
    "steel_bar": ("bars", (.47, .49, .52), METAL), "silver_bar": ("bars", (.80, .80, .78), METAL),
    "gold_bar": ("bars", (.95, .62, .17), METAL), "skysteel_bar": ("bars", (.19, .27, .47), METAL),
    "orichalcum_bar": ("bars", (.93, .39, .16), METAL), "erebite_bar": ("bars", EREBITE_BAR, METAL),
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
    elif shape == "slabs":
        # Rough cleaved angular slate slabs leaned together in a pile.
        for i, (x, y, z, yaw, tilt) in enumerate((
            (-.05, .032, .01, .25, .28), (.06, .038, -.03, -1.1, .34), (.00, .062, .04, .92, -.22),
            (-.07, .052, -.05, 1.85, .30), (.05, .078, .01, -.45, .24),
        )):
            block(part, (x, y, z), (.17, .028, .22), yaw, shade(tint, .85 + .12 * (i % 3)), kind, bevel=.005, tilt=tilt)
    elif shape == "slates":
        # Neat overlapping stack of thin split flat roofing slates.
        for i in range(6):
            row, col = i // 2, i % 2
            block(part, ((col - .5) * .13 + rng.uniform(-.012, .012), .010 + row * .017, rng.uniform(-.02, .02)),
                  (.16, .012, .22), rng.uniform(-.08, .08), shade(tint, .88 + .10 * ((i + row) % 3)), kind, bevel=.003)
    elif shape == "glass":
        # Glossy jet-black conchoidal obsidian chunks and sharp fractured volcanic glass flakes (no bricks or pencils).
        chunks = [
            ((-.05, .00, .02), (.14, .11, .12), .30, NIGHT_GLASS),
            ((.07, .00, -.03), (.13, .10, .15), -1.15, NIGHT_GLASS_EDGE),
            ((.00, .00, -.09), (.12, .08, .11), .85, NIGHT_GLASS),
            ((-.09, .00, -.06), (.10, .07, .12), 2.10, NIGHT_GLASS_EDGE),
            ((.08, .00, .08), (.11, .07, .10), -.55, NIGHT_GLASS),
            ((.01, .065, .01), (.13, .09, .11), .50, NIGHT_GLASS_EDGE),
            ((-.04, .055, -.04), (.09, .065, .10), -1.65, NIGHT_GLASS),
        ]
        for center, size, yaw, tint_c in chunks:
            worn_fragment(part, sphere(2), rng, center, size, yaw, METAL,
                          shade(tint_c, rng.uniform(.85, 1.20)), soot=0., power=7.5)
        # Thin curved razor flakes spilled around the base of the obsidian pile.
        for i in range(6):
            a = tau * i / 6 + .25
            r = rng.uniform(.11, .16)
            worn_fragment(part, sphere(1), rng, (r * cos(a), .005, r * sin(a)),
                          (.085, .026, .052), a + .4, METAL,
                          shade(NIGHT_GLASS_EDGE, rng.uniform(.9, 1.25)), soot=0., power=7.0)
    elif shape == "antler":
        # Full sweeping royal stag antler lying mostly flat so top-down menu icons and ground piles
        # show every curved tine clearly against the background.
        worn_fragment(part, sphere(2), rng, (-.16, .022, -.06), (.048, .036, .048), .2, ASH, shade(tint, .72), soot=0., power=2.4)
        beam = [(-.15, .024, -.06), (-.05, .026, -.08), (.06, .028, -.05), (.15, .034, .01), (.20, .042, .10)]
        rads = [.018, .016, .014, .011, .006]
        for i in range(len(beam) - 1):
            pole(part, beam[i], beam[i + 1], rads[i], shade(tint, .88 + .05 * i), 1. + i,
                 kind=kind, ends=shade(tint, .82), tip=rads[i + 1] / rads[i], bow=.02)
        # Wide sweeping tines curving across the XZ plane (visible from top-down AND 3/4 view).
        for pts, r in (
            ([(-.11, .025, -.07), (-.13, .034, .03), (-.10, .046, .11)], .012),
            ([(-.02, .026, -.07), (-.02, .038, .04), (.02, .052, .13)], .011),
            ([(.08, .030, -.04), (.08, .044, .07), (.12, .058, .15)], .010),
            ([(.15, .034, .01), (.22, .048, .03), (.27, .056, .08)], .009),
            ([(.18, .038, .06), (.16, .052, .15)], .008),
        ):
            for k in range(len(pts) - 1):
                pole(part, pts[k], pts[k + 1], r * (.68 ** k), shade(tint, 1.04 + .06 * k), 2.5 + k,
                     kind=kind, ends=shade(tint, 1.14), tip=.62 if k == 0 else .26, bow=.02)
    elif shape == "timber":
        # Heavy jet-dark waterlogged bog-oak logs/billets with darker heartwood ends.
        logs = [
            ((-.17, .042, -.055), (.17, .042, -.045), .044, .96, .01),
            ((-.16, .044, .050), (.18, .044, .055), .046, .84, .015),
            ((-.15, .112, -.005), (.16, .112, .005), .042, 1.08, .012),
        ]
        for idx, (a, b, r, tone, bow) in enumerate(logs):
            pole(part, a, b, r, shade(tint, tone), 1.5 + idx, kind=kind, ends=shade(BOG_HEART, tone), tip=.94, bow=bow)
    elif shape == "amber":
        # Glossy honey-gold and warm burnt-cognac fossilized resin tear-drops and smooth tumbled nuggets.
        nuggets = [
            ((-.05, .00, .02), (.11, .075, .095), .25, AMBER_HONEY),
            ((.06, .00, -.03), (.12, .082, .090), -1.10, AMBER_GOLD),
            ((-.01, .00, -.08), (.095, .068, .085), .75, AMBER_DEEP),
            ((-.09, .00, -.05), (.085, .058, .075), 1.90, AMBER_GOLD),
            ((.07, .00, .07), (.090, .062, .082), -.45, AMBER_HONEY),
            ((.01, .055, .00), (.105, .076, .088), .40, AMBER_HONEY),
            ((-.04, .048, -.03), (.082, .056, .074), -1.45, AMBER_DEEP),
        ]
        for center, size, yaw, tint_c in nuggets:
            worn_fragment(part, sphere(2), rng, center, size, yaw, METAL,
                          shade(tint_c, rng.uniform(.90, 1.12)), soot=0., power=4.2)
    elif shape == "pearls":
        # A parted dark freshwater mussel shell showing pale silvery nacre cradling smooth lustrous round river pearls.
        worn_fragment(part, sphere(2), rng, (.00, .00, .00), (.32, .042, .22), .22, STONE, MUSSEL_DARK, soot=0., power=2.6)
        worn_fragment(part, sphere(2), rng, (.00, .018, .00), (.25, .024, .17), .22, METAL, MUSSEL_NACRE, soot=0., power=2.4)
        sp_pts, sp_faces = sphere(2)
        for center, r, tint_c in (
            ((-.052, .054, -.016), .036, PEARL_SHEEN),
            ((.026, .058, .014), .039, PEARL_ROSE),
            ((.056, .050, -.032), .031, PEARL_SHEEN),
            ((-.018, .052, .042), .033, PEARL_SHEEN),
            ((-.004, .082, -.004), .035, PEARL_ROSE),
        ):
            pts = [(center[0] + x * r, center[1] + y * r, center[2] + z * r) for x, y, z in sp_pts]
            cols = [shade(tint_c, .92 + .12 * max(0., y)) for _, y, _ in sp_pts]
            uvs = [(x * .5 + .5, z * .5 + .5) for x, _, z in sp_pts]
            mesh(part, pts, sp_faces, cols, uvs, METAL)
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


def mine_mouth(stage):
    """A squared stone doorway set into a grassy earthen bank, in each of its five stages.
    Fitted to a unit box so the map scales it to MINE_MOUTH (2.2 x 1.7 m)."""
    part, rng = new_part(), Random("mine " + stage)
    coarse, fine = sphere(2), sphere(3)
    # Earthen bank wrapping the back and sides, sloping naturally up behind the lintel.
    mound = [
        (-.26, .00, .74, .96, .92), (-.16, -.36, .62, .76, .54), (-.16, .36, .62, .76, .54),
        (-.36, -.24, .58, .86, .56), (-.36, .24, .58, .86, .56), (.02, -.44, .44, .54, .34),
        (.02, .44, .44, .54, .34), (-.18, .00, .60, .34, .82),
    ]
    for i, (x, z, w, h, d) in enumerate(mound):
        top = i == len(mound) - 1
        y = .62 if top else 0.
        tint = shade(TURF if top or i < 5 else FIELDSTONE, rng.uniform(.82, 1.16))
        worn_fragment(part, fine if i < 3 else coarse, rng, (x, y, z), (w, h, d),
                      rng.uniform(-.15, .15), ASH if top else STONE, tint, soot=0., power=2.4)
    # Squared dressed-stone jambs and heavy lintel facing +X so the doorway reads at a glance.
    for side in (-1, 1):
        for course in range(4):
            y = .10 + course * .165
            block(part, (.18, y, side * .28), (.20, .155, .14), rng.uniform(-.03, .03),
                  shade(DRESSED_STONE, rng.uniform(.86, 1.12)), STONE, bevel=.012)
    block(part, (.19, .76, 0.), (.24, .145, .74), .01, shade(DRESSED_STONE, 1.04), STONE, bevel=.014)
    # Dark interior backing behind the lintel so every open stage has depth.
    block(part, (-.02, .37, 0.), (.26, .68, .44), 0., SHADOW, ASH, bevel=.02)

    if stage == "rubble":
        # Fallen rock packed almost to the lintel and spilling out in front of the posts.
        stones = [
            (.20, .02, .00, .28, .26, .38), (.26, .00, -.16, .24, .22, .22), (.26, .00, .15, .24, .24, .24),
            (.22, .20, -.10, .26, .24, .28), (.22, .22, .11, .26, .22, .26), (.18, .40, .00, .24, .24, .34),
            (.18, .46, -.12, .20, .20, .20), (.18, .46, .12, .20, .20, .20), (.34, .00, .02, .22, .15, .28),
            (.38, .00, -.14, .16, .11, .16), (.37, .00, .16, .15, .10, .17),
        ]
        for x, y, z, w, h, d in stones:
            worn_fragment(part, coarse, rng, (x, y, z), (w, h, d), rng.uniform(0., tau), STONE,
                          shade(FIELDSTONE, rng.uniform(.75, 1.25)), soot=0., power=4.8)
    elif stage == "timber":
        # Crossed seasoned timber props jammed in the doorway with roof stones and a scrap bronze glint.
        beams = [
            ((.16, .02, -.20), (.24, .68, .12), .046), ((.24, .02, .19), (.14, .66, -.14), .044),
            ((.19, .18, -.22), (.26, .34, .22), .038), ((.14, .46, -.20), (.22, .52, .20), .040),
            ((.28, .03, -.16), (.34, .10, .16), .034),
        ]
        for i, (a, b, r) in enumerate(beams):
            pole(part, a, b, r, shade(OLD_TIMBER, .85 + .1 * (i % 3)), i * 1.4, kind=CHAR, ends=TIMBER)
        for x, y, z, w in ((.22, .00, -.06, .18), (.20, .00, .14, .16), (.16, .24, .02, .18)):
            worn_fragment(part, coarse, rng, (x, y, z), (w, w * .72, w * .9), rng.uniform(0., tau),
                          STONE, shade(FIELDSTONE, rng.uniform(.8, 1.15)), soot=0., power=4.5)
        block(part, (.27, .055, -.02), (.05, .032, .14), .38, (.55, .30, .115), METAL, bevel=.005)
    elif stage == "seam":
        # Exposed black rock face with violet metallic veins filling the recessed doorway.
        seam_blocks = [
            (.11, .02, .00, .20, .30, .42), (.10, .26, -.08, .20, .28, .26), (.10, .28, .10, .20, .26, .24),
            (.08, .48, .00, .18, .22, .40),
        ]
        for x, y, z, w, h, d in seam_blocks:
            worn_fragment(part, fine, rng, (x, y, z), (w, h, d), rng.uniform(-.3, .3), METAL,
                          shade(EREBITE_ORE, rng.uniform(.85, 1.2)), soot=0., power=4.2)
        for y, z, yaw in ((.16, -.08, .2), (.28, .06, -.3), (.42, -.03, .15), (.54, .09, -.2)):
            worn_fragment(part, sphere(1), rng, (.18, y, z), (.09, .07, .15), yaw, METAL,
                          shade(EREBITE_VEIN, rng.uniform(.8, 1.25)), soot=0., power=3.0)
    elif stage == "deep":
        # Recessed deep face: obsidian-violet rock studded with gold grains and violet crystals.
        for x, y, z, w, h, d in ((.05, .02, .00, .18, .32, .40), (.04, .30, .00, .18, .34, .40)):
            worn_fragment(part, fine, rng, (x, y, z), (w, h, d), rng.uniform(-.2, .2), METAL,
                          shade(EREBITE_ORE, rng.uniform(.75, 1.1)), soot=0., power=4.6)
        for y, z in ((.18, -.10), (.36, .08), (.50, -.04)):
            shard(part, (.10, y, z), unit((1., .22, z * .6)), .16, .024, (.36, .60, .92))
            shard(part, (.11, y + .04, z - .04), unit((1., -.15, -.3)), .12, .018, EREBITE_VEIN)
        for y, z in ((.14, .11), (.29, -.12), (.45, .10), (.56, -.08), (.24, .02)):
            worn_fragment(part, sphere(1), rng, (.12, y, z), (.055, .048, .055), rng.uniform(0., tau),
                          METAL, (.86, .53, .125), soot=0., power=2.5)
    else:
        # Worked-out doorway: empty dark interior, intact cut posts/lintel and a few chips on the sill.
        block(part, (.16, .02, 0.), (.26, .04, .44), 0., shade(DRESSED_STONE, .75), STONE, bevel=.008)
        for x, z, w in ((.28, -.12, .08), (.32, .09, .07), (.24, .03, .06)):
            worn_fragment(part, sphere(1), rng, (x, .01, z), (w, w * .55, w * .85), rng.uniform(0., tau),
                          STONE, shade(FIELDSTONE, rng.uniform(.8, 1.1)), soot=0., power=5.0)
    return fit_unit_box(part)


def mine_spoil():
    """Grassy mound of angular tool-broken stone (1.6 m across, 0.55 m high)."""
    part, rng = new_part(), Random("clue spoil")
    sides, rings = 48, 12
    points, colors, faces = [], [], []
    for row in range(rings + 1):
        f = row / rings
        for i in range(sides):
            a = tau * i / sides
            r = (.78 + .07 * sin(3 * a) + .04 * cos(5 * a + 1.)) * f
            x, z = r * cos(a), r * sin(a) * .82
            y = .46 * max(0., 1. - f * f * 1.04) * (1. + .08 * sin(7 * x + 5 * z))
            points.append((x, max(0., y), z))
            tone = .85 + .22 * mottling(x, y, z, 1.5)
            tint = mix(FIELDSTONE, TURF, max(0., min(1., (y - .12) / .24)))
            colors.append(shade(tint, tone))
            if row:
                here, after = row * sides + i, row * sides + (i + 1) % sides
                faces.extend(((here - sides, after - sides, here), (after - sides, after, here)))
    mesh(part, points, faces, colors, [(p[0], p[2]) for p in points], ASH)
    coarse = sphere(2)
    for k in range(22):
        a = tau * (k + .3 * rng.random()) / 22
        r = rng.uniform(.18, .72)
        h = max(0., .42 * (1. - (r / .78) ** 2))
        w = rng.uniform(.10, .20)
        worn_fragment(part, coarse, rng, (r * cos(a), h, r * sin(a) * .82), (w, w * .7, w * .85),
                      rng.uniform(0., tau), STONE, shade(FIELDSTONE, rng.uniform(.78, 1.32)), soot=0., power=6.0)
    return part


def mine_hollow():
    """Sunken grass-grown shaft ring (1.9 m across) with dark collapsed centre and rim stones."""
    part, rng = new_part(), Random("clue hollow")
    sides, rings = 56, 14
    points, colors, faces = [], [], []
    for row in range(rings + 1):
        f = row / rings
        for i in range(sides):
            a = tau * i / sides
            r = (.95 + .05 * sin(3 * a + .8) + .03 * cos(5 * a)) * f
            x, z = r * cos(a), r * sin(a)
            # Raised lip at f ~ 0.68 dipping to a dark flat floor inside.
            y = .02 + .24 * exp(-((f - .68) / .17) ** 2) - .04 * (1. - f)
            y *= 1. - max(0., f - .90) * 9.5
            points.append((x, max(0., y), z))
            tint = mix(SHADOW, TURF, max(0., min(1., (f - .28) / .35)))
            colors.append(shade(tint, .85 + .20 * mottling(x, y, z, 2.2)))
            if row:
                here, after = row * sides + i, row * sides + (i + 1) % sides
                faces.extend(((here - sides, after - sides, here), (after - sides, after, here)))
    mesh(part, points, faces, colors, [(p[0], p[2]) for p in points], ASH)
    coarse = sphere(2)
    for k in range(14):
        a = tau * k / 14 + rng.uniform(-.15, .15)
        r = rng.uniform(.46, .68)
        w = rng.uniform(.12, .22)
        worn_fragment(part, coarse, rng, (r * cos(a), .09, r * sin(a)), (w, w * .55, w * .85), a,
                      STONE, shade(FIELDSTONE, rng.uniform(.72, 1.25)), soot=0., power=5.2)
    return part


def mine_hammer():
    """Heavy grooved ovoid stone pounding maul resting half-buried on mossy turf."""
    part, rng = new_part(), Random("clue hammer")
    worn_fragment(part, sphere(2), rng, (0., 0., 0.), (.44, .08, .36), .3, ASH, shade(TURF, .9), soot=0., power=2.2)
    # Turned cobble lying on its side with a pecked central hafting groove and battered poles.
    sides = 24
    profile = [
        (-.16, .048), (-.15, .072), (-.11, .092), (-.055, .095),
        (-.032, .073), (.0, .068), (.032, .073),
        (.055, .095), (.11, .092), (.15, .072), (.16, .048),
    ]
    points, colors, faces = [], [], []
    yaw = .32
    cy, sy = cos(yaw), sin(yaw)
    for row, (lx, r) in enumerate(profile):
        groove = abs(lx) < .038
        end = abs(lx) > .145
        base = shade(FIELDSTONE, .62) if groove else (shade(DRESSED_STONE, 1.06) if end else shade(FIELDSTONE, 1.02))
        for i in range(sides):
            a = tau * i / sides
            bump = 1. + .04 * sin(3 * a + 9 * lx) + .025 * cos(5 * a - 7 * lx)
            ly, lz = r * bump * .88 * sin(a), r * bump * cos(a)
            px = lx * cy - lz * sy
            pz = lx * sy + lz * cy
            py = .105 + ly
            points.append((px, py, pz))
            colors.append(shade(base, .88 + .18 * mottling(px, py, pz, 2.5)))
            if row:
                here, after = row * sides + i, row * sides + (i + 1) % sides
                faces.extend(((here - sides, here, after - sides), (after - sides, here, after)))
    # Cap both battered ends.
    for end_row, lx, rev in ((0, -.162, False), (len(profile) - 1, .162, True)):
        center = len(points)
        points.append((lx * cy, .105, lx * sy))
        colors.append(shade(DRESSED_STONE, 1.08))
        for i in range(sides):
            a, b = end_row * sides + i, end_row * sides + (i + 1) % sides
            faces.append((center, b, a) if rev else (center, a, b))
    mesh(part, points, faces, colors, [(p[0], p[2]) for p in points], STONE)
    return part


def mine_antler():
    """Curved weathered stag antler pick with gnarled burr and worn brow tine on a flat stone."""
    part, rng = new_part(), Random("clue antler")
    worn_fragment(part, sphere(2), rng, (0., 0., 0.), (.54, .07, .42), -.2, STONE, shade(FIELDSTONE, .88), soot=0., power=4.0)
    # Burr crown at the base of the beam.
    worn_fragment(part, sphere(2), rng, (-.25, .085, -.07), (.068, .062, .068), .4, ASH, shade(ANTLER, .84), soot=0., power=2.5)
    # Sweeping curved main beam tapering gently toward the broken tip.
    beam = [(-.24, .09, -.06), (-.11, .11, .00), (.04, .125, .02), (.17, .12, -.02), (.26, .105, -.09)]
    radii = [.024, .021, .018, .015, .011]
    for i in range(len(beam) - 1):
        pole(part, beam[i], beam[i + 1], radii[i], shade(ANTLER, .92 + .04 * i), 1. + i,
             kind=ASH, ends=shade(ANTLER, .85), tip=radii[i + 1] / radii[i], bow=.02)
    # Curved worn brow tine curving forward like a pick point.
    pole(part, (-.19, .095, -.03), (-.16, .09, .10), .019, shade(ANTLER, .88), 3.1, kind=ASH, ends=ANTLER, tip=.78, bow=.03)
    pole(part, (-.16, .09, .10), (-.10, .082, .19), .015, shade(ANTLER, .96), 4.0, kind=ASH, ends=shade(ANTLER, 1.08), tip=.48, bow=.02)
    # Short secondary bez tine.
    pole(part, (.02, .122, .02), (.07, .135, .13), .013, shade(ANTLER, 1.02), 5.0, kind=ASH, ends=ANTLER, tip=.45, bow=.02)
    return part


def mine_step():
    """Three narrow stone steps cut square into a small grassy bank."""
    part, rng = new_part(), Random("clue step")
    worn_fragment(part, sphere(2), rng, (-.30, 0., 0.), (.58, .42, 1.02), 0., ASH, TURF, soot=0., power=2.5)
    for i in range(3):
        block(part, (.22 - i * .17, .07 + i * .135, rng.uniform(-.015, .015)), (.22, .135, .86 - i * .06),
              rng.uniform(-.02, .02), shade(DRESSED_STONE, .94 + .06 * i), STONE, bevel=.014)
    return part


def slate_shingle():
    """Scattered flat blue-gray slate shingles and damp river pebbles on a wash patch (0.9 m)."""
    part, rng = new_part(), Random("clue slate shingle v2")
    coarse = sphere(2)
    # Irregular mossy-silt wash apron with small rounded stream cobbles.
    worn_fragment(part, coarse, rng, (0., -.005, 0.), (.84, .055, .66), .35, ASH, shade(TURF, .62), soot=0., power=2.2)
    worn_fragment(part, coarse, rng, (.12, -.004, -.08), (.62, .05, .54), -.5, ASH, shade(FIELDSTONE, .68), soot=0., power=2.4)
    for x, z, w in ((-.24, .12, .11), (.26, -.08, .09), (-.04, -.22, .10), (.18, .20, .08)):
        worn_fragment(part, coarse, rng, (x, .012, z), (w, w * .45, w * .82), rng.uniform(0., tau),
                      STONE, shade(FIELDSTONE, rng.uniform(.75, 1.05)), soot=0., power=2.8)
    # Overlapping fractured flat blue-slate chips washed along the runnel.
    for i in range(14):
        a = tau * i / 14 + rng.uniform(-.25, .25)
        r = rng.uniform(.04, .33)
        w, d = rng.uniform(.10, .20), rng.uniform(.12, .22)
        base = SLATE_CLEAVE if i % 3 else SLATE_DARK
        worn_fragment(part, coarse, rng, (r * cos(a), .018 + .012 * (i % 3), r * sin(a) * .80),
                      (w, .026, d), rng.uniform(0., tau), STONE, shade(base, rng.uniform(.78, 1.12)),
                      soot=0., power=6.5)
    return part


def mine_pillar():
    """Weathered ancient coursed-stone roof pillar inside an old gallery, with a flush dark vein."""
    part, rng = new_part(), Random("clue mine pillar v2")
    coarse = sphere(2)
    # Uneven weathered base slab + four slightly offset coursed stone blocks (ancient dry-laid feel).
    block(part, (0., .09, 0.), (.76, .18, .76), .04, shade(DRESSED_STONE, .80), STONE, bevel=.025)
    courses = [
        ((.00, .28, .00), (.56, .24, .56), .02, .90),
        ((.01, .52, -.01), (.53, .24, .55), -.03, .96),
        ((-.01, .76, .01), (.55, .24, .53), .03, .88),
        ((.00, .99, .00), (.52, .22, .54), -.01, .93),
    ]
    for pos, size, yaw, tone in courses:
        block(part, pos, size, yaw, shade(DRESSED_STONE, tone), STONE, bevel=.026)
    # Broad cap stone bearing the weight of the roof.
    block(part, (0., 1.19, 0.), (.68, .18, .68), .02, shade(DRESSED_STONE, .82), STONE, bevel=.024)
    # Subtle flush dark mineral streak cutting diagonally across two middle courses (not a protruding lump).
    for i in range(5):
        t = (i - 2) / 2.0
        block(part, (.265, .58 + t * .11, t * .09), (.025, .075, .055), .15,
              shade(EREBITE_VEIN, .48 + .10 * (i % 2)), METAL, bevel=.006)
    # Broken stone chips and fallen mortar rubble tucked around the foot of the plinth.
    for x, z, w in ((-.40, .26, .16), (.42, -.20, .15), (.26, .38, .14), (-.32, -.36, .15), (.08, -.42, .12)):
        worn_fragment(part, coarse, rng, (x, .01, z), (w, w * .52, w * .85), rng.uniform(0., tau),
                      STONE, shade(FIELDSTONE, rng.uniform(.74, 1.06)), soot=.04, power=4.8)
    return part


def gallery_fall():
    """Massive choked mine rockfall: angular fallen roof boulders jammed floor-to-ceiling over a talus apron."""
    part, rng = new_part(), Random("mine.gallery-fall.v2")
    fine, coarse = sphere(3), sphere(2)
    # Build in roughly equal X and Z (~0.92 x 0.92) so fit_unit_box preserves natural chunky rock proportions
    # without stretching any side blocks into thin spikes.
    boulders = [
        # Heavy interlocking lower boulders packed tightly across the full base
        ((-.24, .00, -.22), (.42, .42, .42), .25, .90, fine),
        ((.22, .00, -.20), (.44, .44, .40), -.32, .84, fine),
        ((-.22, .00, .24), (.42, .40, .42), .48, .96, fine),
        ((.24, .00, .22), (.40, .46, .42), -.18, .88, fine),
        ((.00, .00, .00), (.48, .50, .48), .12, .78, fine),
        # Middle jammed collapse tier of broken roof slabs and dressed stones
        ((-.18, .34, -.06), (.40, .42, .42), -.22, .94, fine),
        ((.18, .36, .08), (.42, .44, .40), .31, .82, fine),
        ((.02, .32, -.22), (.38, .38, .36), .16, .86, coarse),
        ((-.04, .34, .22), (.38, .40, .36), -.28, .92, coarse),
        # High wedged crown stones reaching the roof
        ((-.10, .64, -.08), (.36, .36, .34), .20, .80, coarse),
        ((.12, .66, .08), (.36, .34, .36), -.19, .90, coarse),
        ((.00, .74, .00), (.32, .26, .32), .42, .85, coarse),
    ]
    for center, size, yaw, tone, m in boulders:
        base = DRESSED_STONE if tone > .90 else FIELDSTONE
        worn_fragment(part, m, rng, center, size, yaw, STONE, shade(base, tone), soot=.08, power=4.6)
    # Natural polygonal scree collar around the foot (all roughly equidimensional, never thin).
    for i in range(14):
        a = tau * i / 14 + rng.uniform(-.15, .15)
        r = rng.uniform(.34, .44)
        w = rng.uniform(.13, .21)
        worn_fragment(part, coarse, rng, (r * cos(a), .01, r * sin(a)),
                      (w, w * rng.uniform(.55, .78), w * rng.uniform(.82, 1.15)),
                      rng.uniform(0., tau), STONE, shade(FIELDSTONE, rng.uniform(.70, 1.08)), soot=.05, power=5.0)
    return fit_unit_box(part)


def bog_stain():
    """Tea-black tannin-stained bog seep with irregular peat banks, low dark moss, and sunken black oak snags."""
    part, rng = new_part(), Random("clue bog stain v2")
    coarse = sphere(2)
    # Irregular overlapping wet peat banks forming a natural hollow (not a round pancake).
    worn_fragment(part, coarse, rng, (-.08, .00, .04), (.78, .085, .64), .32, ASH, shade(BOG_PEAT, .86), soot=.06, power=3.2)
    worn_fragment(part, coarse, rng, (.16, .00, -.08), (.62, .080, .54), -.48, ASH, shade(BOG_PEAT, .78), soot=.06, power=3.4)
    # Glossy tea-black tannin pool lying visibly on top of the dark peat hollow.
    worn_fragment(part, coarse, rng, (.02, .068, -.01), (.62, .026, .48), .15, METAL, BOG_WATER, soot=0., power=2.6)
    worn_fragment(part, coarse, rng, (-.12, .069, .08), (.34, .024, .28), -.35, METAL, BOG_WATER, soot=0., power=2.6)
    # Jagged blackened oak snags and broken bark slabs poking visibly out of the dark bog water.
    for a, b, r in (
        ((-.22, .075, -.06), (.16, .145, .04), .036),
        ((-.06, .075, .14), (.22, .115, -.08), .026),
        ((-.20, .072, .10), (-.04, .128, -.12), .022),
        ((.06, .070, .14), (.18, .105, .18), .020),
    ):
        pole(part, a, b, r, shade(BOG_OAK, 1.05), 2.2, kind=CHAR, ends=BOG_HEART, tip=.62, bow=.025)
    # Low ragged dark-olive bog moss mats hugging the peat edge (flat & irregular, never round balls).
    for x, z, w, d, yaw in (
        (-.30, .18, .28, .18, .4), (.28, .20, .26, .16, -.6),
        (.32, -.16, .24, .19, .9), (-.26, -.20, .26, .15, -.3),
    ):
        worn_fragment(part, coarse, rng, (x, .04, z), (w, .052, d), yaw,
                      ASH, shade(BOG_MOSS, rng.uniform(.78, 1.12)), soot=0., power=3.6)
    return part


def pieces():
    """Placed pieces, mine clues and piles, by the look that the server sends for each."""
    models = {
        "workshop.workbench": workbench, "workshop.kiln": kiln, "workshop.tanning-rack": tanning_rack,
        "workshop.furnace": furnace, "workshop.anvil": anvil,
        "clue.mine-spoil": mine_spoil, "clue.mine-hollow": mine_hollow,
        "clue.mine-hammer": mine_hammer, "clue.mine-antler": mine_antler, "clue.mine-step": mine_step,
        "clue.mine-pillar": mine_pillar,
        "clue.slate-shingle": slate_shingle,
        "clue.bog-stain": bog_stain,
    }
    walls = {f"wall.low-stone#half{i}": wall_half(i) for i in range(3)}
    return {key: build() for key, build in models.items()} | walls | {"pile:" + name: pile(name) for name in PILES}


def limestone_outcrop():
    """Weathered pale cream-ivory limestone ledge: irregular stepped sedimentary strata and talus."""
    part, rng = new_part(), Random("stone.limestone.v2")
    fine, coarse = sphere(3), sphere(2)
    # Asymmetric overlapping flat-topped weathered strata (wide, low, fractured horizontal beds)
    # so it reads immediately as natural layered limestone rather than cut masonry or round ore rock.
    strata = [
        # Lower broad base shelf (two fused fractured slabs)
        ((-.08, .00, .02), (.88, .30, .74), .14, 1.00, 4.2),
        ((.22, .00, -.12), (.54, .26, .58), -.22, .93, 4.6),
        # Middle overhanging sedimentary beds with shadow bedding seam beneath
        ((-.10, .20, .04), (.76, .08, .62), .10, .68, 4.0),
        ((-.12, .27, .05), (.74, .26, .60), .18, 1.06, 4.4),
        ((.18, .22, .14), (.46, .22, .44), -.35, .96, 4.8),
        # Upper weathered cap shelf shifted off-centre for a natural stepped rock profile
        ((-.16, .46, .02), (.54, .07, .44), .12, .66, 4.0),
        ((-.18, .53, .03), (.50, .22, .42), .26, 1.10, 4.5),
    ]
    for i, (center, size, yaw, tone, power) in enumerate(strata):
        tint = shade(LIMESTONE_SEAM if tone < .75 else LIMESTONE_PALE, tone if tone >= .75 else 1.0)
        worn_fragment(part, fine if i in (0, 3, 6) else coarse, rng, center, size, yaw, STONE, tint, soot=0., power=power)
    # Angular broken limestone chunks resting around the stepped apron.
    apron = [
        (.36, .00, .22, .24, .16, .20),
        (-.38, .00, -.24, .26, .18, .22),
        (.28, .00, -.34, .20, .13, .18),
        (-.34, .00, .28, .22, .14, .19),
        (.04, .00, .38, .18, .12, .16),
    ]
    for x, y, z, w, h, d in apron:
        worn_fragment(part, coarse, rng, (x, y, z), (w, h, d), rng.uniform(0., tau), STONE,
                      shade(LIMESTONE_PALE, rng.uniform(.86, 1.08)), soot=0., power=5.2)
    return fit_unit_box(part)


def slate_ledge():
    """Dark blue-gray cleaved slate outcrop: jagged parallel dipping rock strata and flat talus chips."""
    part, rng = new_part(), Random("stone.slate.v2")
    fine, coarse = sphere(3), sphere(2)

    def dipped_slab(center, size, yaw, dip, tint, seed_mesh):
        """A fractured angular stone slab tilted along one cleavage dip, seated cleanly at y>=0."""
        tmp = new_part()
        worn_fragment(tmp, seed_mesh, rng, (0., 0., 0.), size, 0., STONE, tint, soot=0., power=5.8)
        cd, sd = cos(dip), sin(dip)
        cy, sy = cos(yaw), sin(yaw)
        base_v = len(part["positions"]) // 3
        p, n = tmp["positions"], tmp["normals"]
        for k in range(0, len(p), 3):
            x, y, z = p[k], p[k + 1], p[k + 2]
            tx, ty = x * cd - y * sd, x * sd + y * cd
            part["positions"].extend((center[0] + tx * cy - z * sy, max(0., center[1] + ty), center[2] + tx * sy + z * cy))
            nx, ny, nz = n[k], n[k + 1], n[k + 2]
            tnx, tny = nx * cd - ny * sd, nx * sd + ny * cd
            part["normals"].extend(unit((tnx * cy - nz * sy, tny, tnx * sy + nz * cy)))
        part["colors"].extend(tmp["colors"])
        part["uvs"].extend(tmp["uvs"])
        part["indices"].extend(i + base_v for i in tmp["indices"])

    # Broad dark slate bedrock collar anchoring the dipping plates to the ground.
    worn_fragment(part, coarse, rng, (-.04, .00, .02), (.86, .24, .78), .20, STONE, shade(SLATE_DARK, .80), soot=0., power=4.6)
    worn_fragment(part, coarse, rng, (.22, .00, -.12), (.52, .20, .54), -.30, STONE, shade(SLATE_DARK, .74), soot=0., power=5.0)
    # Parallel steeply dipping fractured slate leaves (natural chipped tops, flat cleavage planes).
    slabs = [
        ((-.22, .06, -.02), (.20, .74, .66), .20, .38, shade(SLATE_DARK, .96), fine),
        ((-.06, .08, .04), (.19, .86, .74), .18, .40, shade(SLATE_CLEAVE, .95), fine),
        ((.10, .06, .06), (.18, .68, .62), .22, .39, shade(SLATE_DARK, 1.06), fine),
        ((.24, .04, -.04), (.17, .50, .52), .16, .36, shade(SLATE_CLEAVE, .88), coarse),
        ((-.30, .04, .16), (.16, .46, .42), .25, .35, shade(SLATE_DARK, .90), coarse),
        ((-.02, .05, -.28), (.16, .48, .38), .14, .37, shade(SLATE_CLEAVE, .92), coarse),
    ]
    for center, size, yaw, dip, tint, m in slabs:
        dipped_slab(center, size, yaw, dip, tint, m)
    # Flat cleaved slate flakes resting naturally on the ground apron.
    for x, z, w, d, yaw in (
        (.36, .18, .22, .24, .5), (.28, -.26, .18, .22, 1.2),
        (-.36, -.22, .22, .18, -.7), (-.26, .34, .20, .24, .9),
        (.08, .38, .18, .20, -.3),
    ):
        worn_fragment(part, coarse, rng, (x, .01, z), (w, .055, d), yaw, STONE,
                      shade(SLATE_CLEAVE, rng.uniform(.82, 1.12)), soot=0., power=6.2)
    return fit_unit_box(part)


def antler_shed(bare=False):
    """A full branching royal stag antler resting firmly on a mossy fallen-root stag rub (or bare rub).
    Seated solidly with zero air gap: the antler beam lies directly on the mossy earth and rub root."""
    part, rng = new_part(), Random("antler rub v2" if bare else "antler shed v2")
    coarse = sphere(2)
    # Low uneven mossy-earth floor with dark scraped soil and a weathered debarked rubbing root/branch.
    worn_fragment(part, coarse, rng, (0., .00, 0.), (.96, .14, .80), .22, ASH, shade(TURF, .78), soot=0., power=2.6)
    worn_fragment(part, coarse, rng, (.08, .01, -.06), (.66, .12, .52), -.45, ASH, shade(OLD_TIMBER, .65), soot=0., power=2.8)
    # Scuffed pale wood rubbing branch/root across the earth bed (gives the bare rub clear shape!).
    pole(part, (-.30, .095, -.14), (.26, .105, .12), .038, shade(OLD_TIMBER, .92), 1.2,
         kind=CHAR, ends=PALE_TIMBER, tip=.70, bow=.04)
    pole(part, (-.06, .10, -.02), (.16, .098, -.20), .024, shade(PALE_TIMBER, .85), 2.4,
         kind=WOOD, ends=PALE_TIMBER, tip=.55, bow=.03)
    if bare:
        return fit_unit_box(part)
    # Gnarled burr/coronet resting directly ON the mossy earth bed (y=0.115 overlaps mound top y=0.125 -> zero gap!).
    worn_fragment(part, coarse, rng, (-.34, .115, -.08), (.095, .085, .095), .4, ASH, shade(ANTLER, .72), soot=0., power=2.5)
    # Heavy sweeping ivory-bone main beam resting along the earth/root and curving gracefully up to the royal crown.
    beam = [
        (-.33, .125, -.08), (-.16, .135, .01), (.02, .170, .05),
        (.19, .235, .01), (.32, .320, -.08), (.41, .410, -.18),
    ]
    rads = [.038, .033, .029, .024, .018, .009]
    for i in range(len(beam) - 1):
        pole(part, beam[i], beam[i + 1], rads[i], shade(ANTLER, .85 + .05 * i), 1. + i,
             kind=ASH, ends=shade(ANTLER, .92), tip=rads[i + 1] / rads[i], bow=.025)
    # Curved multi-segment stag tines (brow, bez, trez, royal crown fork) sweeping upward.
    tine_curves = [
        ([(-.26, .130, -.04), (-.21, .185, .14), (-.14, .285, .24)], .026),
        ([(-.08, .150, .03), (-.02, .245, .18), (.05, .365, .24)], .024),
        ([(.10, .195, .03), (.17, .315, .16), (.23, .445, .20)], .022),
        ([(.25, .270, -.03), (.34, .405, .08), (.40, .520, .10)], .019),
        ([(.32, .320, -.08), (.43, .455, -.07), (.49, .545, -.08)], .016),
    ]
    for idx, (pts, r) in enumerate(tine_curves):
        for k in range(len(pts) - 1):
            pole(part, pts[k], pts[k + 1], r * (.66 ** k), shade(ANTLER, .94 + .06 * k), 3. + idx + k,
                 kind=ASH, ends=shade(ANTLER, 1.14), tip=.62 if k == 0 else .26, bow=.02)
    return fit_unit_box(part)


def night_glass_flow():
    """Frozen glossy black volcanic glass flow: swept jagged obsidian fins breaking through a dark basalt crust."""
    part, rng = new_part(), Random("stone.night-glass.v3")
    fine, coarse = sphere(3), sphere(2)

    def swept_lobe(center, size, yaw, dip, tint, seed_mesh, pw=3.2):
        """A sharp tapered obsidian ridge tilted along the frozen lava flow, seated cleanly at y>=0."""
        tmp = new_part()
        worn_fragment(tmp, seed_mesh, rng, (0., 0., 0.), size, 0., METAL, tint, soot=0., power=pw)
        cd, sd = cos(dip), sin(dip)
        cy, sy = cos(yaw), sin(yaw)
        base_v = len(part["positions"]) // 3
        p, n = tmp["positions"], tmp["normals"]
        for k in range(0, len(p), 3):
            x, y, z = p[k], p[k + 1], p[k + 2]
            # Taper sharply toward the crest so obsidian fins end in keen glassy ridges instead of flat blocks.
            taper = max(.16, 1.0 - .78 * max(0., y / max(.01, size[1])))
            x *= taper
            tx, ty = x * cd - y * sd, x * sd + y * cd
            part["positions"].extend((center[0] + tx * cy - z * sy, max(0., center[1] + ty), center[2] + tx * sy + z * cy))
            nx, ny, nz = n[k], n[k + 1], n[k + 2]
            tnx, tny = nx * cd - ny * sd, nx * sd + ny * cd
            part["normals"].extend(unit((tnx * cy - nz * sy, tny, tnx * sy + nz * cy)))
        part["colors"].extend(tmp["colors"])
        part["uvs"].extend(tmp["uvs"])
        part["indices"].extend(i + base_v for i in tmp["indices"])

    # Low rough basalt flow apron anchoring the volcanic glass to the ground.
    worn_fragment(part, coarse, rng, (-.04, .00, .02), (.94, .19, .84), .24, STONE, shade(BASALT_ASH, .74), soot=.14, power=3.8)
    worn_fragment(part, coarse, rng, (.22, .00, -.12), (.54, .16, .56), -.40, STONE, shade(BASALT_ASH, .66), soot=.14, power=4.0)
    # Sweeping glossy obsidian flow ridges leaning in one volcanic surge direction (keen glassy crests, conchoidal gloss).
    ridges = [
        ((-.06, .04, .00), (.40, .86, .66), .28, .36, NIGHT_GLASS, fine, 3.0),
        ((.14, .04, .08), (.34, .68, .56), .18, .42, NIGHT_GLASS_EDGE, fine, 3.2),
        ((-.22, .03, .14), (.32, .56, .48), .40, .34, NIGHT_GLASS_EDGE, fine, 3.1),
        ((.06, .03, -.24), (.34, .62, .44), .12, .38, NIGHT_GLASS, coarse, 3.0),
        ((.26, .02, -.10), (.28, .44, .38), .05, .44, NIGHT_GLASS_EDGE, coarse, 3.4),
        ((-.24, .02, -.16), (.28, .48, .36), .46, .32, NIGHT_GLASS, coarse, 3.2),
    ]
    for center, size, yaw, dip, tint, m, pw in ridges:
        swept_lobe(center, size, yaw, dip, shade(tint, rng.uniform(.86, 1.16)), m, pw)
    # Sharp spalled obsidian flakes littered around the frozen lava toe.
    for i in range(10):
        a = tau * i / 10 + rng.uniform(-.22, .22)
        r = rng.uniform(.34, .46)
        w = rng.uniform(.11, .19)
        worn_fragment(part, coarse, rng, (r * cos(a), .01, r * sin(a)),
                      (w, w * .30, w * .68), rng.uniform(0., tau), METAL,
                      shade(NIGHT_GLASS_EDGE if i % 2 else NIGHT_GLASS, rng.uniform(.85, 1.25)), soot=0., power=4.2)
    return fit_unit_box(part)


def black_oak_log():
    """Long jet-dark ancient bog oak trunk half-buried in low wet peat with gnarled root flare and broken limbs."""
    part, rng = new_part(), Random("bog.black-oak.v2")
    coarse = sphere(2)
    # Low, wide, irregular wet peat apron and dark tea-black seep puddle (keeps profile low and grounded).
    worn_fragment(part, coarse, rng, (-.04, .00, .02), (.94, .095, .70), .12, ASH, shade(BOG_PEAT, .84), soot=.06, power=3.4)
    worn_fragment(part, coarse, rng, (.18, .00, -.10), (.56, .085, .52), -.32, ASH, shade(BOG_PEAT, .76), soot=.06, power=3.6)
    worn_fragment(part, coarse, rng, (.08, .035, .18), (.58, .028, .30), -.08, METAL, BOG_WATER, soot=0., power=2.6)
    # Long, gnarled ebony bog-oak trunk running nearly the full width (sleek log proportion, half-sunk in peat).
    trunk = [(-.42, .115, -.06), (-.16, .125, -.02), (.14, .135, .02), (.46, .130, .08)]
    rads = [.108, .102, .092, .078]
    for i in range(len(trunk) - 1):
        pole(part, trunk[i], trunk[i + 1], rads[i], shade(BOG_OAK, .96 + .05 * i), 1.3 + i,
             kind=CHAR, ends=shade(BOG_HEART, .98), tip=rads[i + 1] / rads[i], bow=.02)
    # Sweeping broken ancient oak boughs rising cleanly above the trunk so the silhouette reads as a sunken oak.
    pole(part, (-.04, .155, .00), (.16, .34, .16), .054, shade(BOG_OAK, 1.08), 2.5,
         kind=CHAR, ends=BOG_HEART, tip=.52, bow=.03)
    pole(part, (.10, .28, .11), (.26, .42, .20), .030, shade(BOG_OAK, 1.12), 2.9,
         kind=CHAR, ends=BOG_HEART, tip=.45, bow=.025)
    pole(part, (-.20, .150, -.03), (-.08, .28, -.18), .042, shade(BOG_OAK, .92), 3.3,
         kind=CHAR, ends=BOG_HEART, tip=.46, bow=.025)
    # Spreading gnarly oak buttress roots gripping down into the bog peat on the left end.
    for end, r in (
        ((-.48, .04, -.26), .062),
        ((-.52, .035, -.04), .068),
        ((-.44, .04, .22), .058),
        ((-.36, .045, -.30), .044),
    ):
        pole(part, (-.38, .13, -.05), end, r, shade(BOG_OAK, .86), 4.1,
             kind=CHAR, ends=BOG_PEAT, tip=.42, bow=.03)
    # Low flat dark-olive moss strips tucked along the damp bark seams (no round green balls).
    for x, y, z, w, d, yaw in (
        (-.18, .05, .14, .28, .14, .25), (.16, .05, -.12, .30, .15, -.40),
        (-.04, .195, -.01, .22, .10, .15), (.24, .185, .04, .18, .09, -.20),
    ):
        worn_fragment(part, coarse, rng, (x, y, z), (w, .045, d), yaw,
                      ASH, shade(BOG_MOSS, rng.uniform(.78, 1.12)), soot=0., power=3.8)
    return fit_unit_box(part)


def amber_bed(dug=False):
    """Dark conifer-floor gravel wash studded with gleaming honey-amber resin nuggets (or raked hollow when searched)."""
    part, rng = new_part(), Random("amber dug v2" if dug else "amber bed v2")
    coarse = sphere(2)
    # Sculpted irregular gravel-and-pine-needle wash bed in unit-box height (mirrors clay_bank so world scaling
    # to 1.25 x 0.38 m full / 1.25 x 0.14 m dug keeps crisp natural gravel proportions and a true scooped crater).
    sides, rings = 48, 12
    points, colors, faces = [], [], []
    for row in range(rings + 1):
        f = row / rings
        for i in range(sides):
            a = tau * i / sides
            edge = .46 + .035 * sin(3 * a + .6) + .022 * sin(5 * a - .4)
            x, z = edge * f * cos(a), edge * f * sin(a)
            if dug:
                y = .14 + .82 * exp(-((f - .76) / .18) ** 2) - .08 * f + .05 * sin(17 * x + 9 * z)
            else:
                y = .54 * (1. - max(0., f - .35) ** 2 * 1.45) + .04 * sin(19 * x) * cos(15 * z)
            y *= 1. - max(0., f - .88) * 8.0
            points.append((x, max(0., y), z))
            mix = .5 + .5 * sin(6 * x - 5 * z)
            base_c = tuple(GRAVEL_DARK[c] * (1. - .42 * mix) + PINE_NEEDLE[c] * (.42 * mix) for c in range(3))
            tone = (.82 + .24 * mottling(x, y, z, 2.)) * (.62 if dug and f < .62 else 1.)
            colors.append(shade(base_c, tone))
            if row:
                here, after = row * sides + i, row * sides + (i + 1) % sides
                faces.extend(((here - sides, after - sides, here), (after - sides, after, here)))
    mesh(part, points, faces, colors, [(p[0], p[2]) for p in points], STONE)
    # Small dull river pebbles embedded around the gravel wash rim.
    for i in range(16):
        a = tau * i / 16 + rng.uniform(-.18, .18)
        r = rng.uniform(.26 if dug else .18, .44)
        w = rng.uniform(.065, .115)
        h = w * (2.6 if dug else 1.45)
        worn_fragment(part, sphere(1), rng, (r * cos(a), .10 if dug else .16, r * sin(a)),
                      (w, h, w * .85), rng.uniform(0., tau), STONE,
                      shade(GRAVEL_DARK, rng.uniform(.72, 1.32)), soot=0., power=3.8)
    if dug:
        return fit_unit_box(part)
    # Gleaming warm honey-gold and burnt-amber resin nuggets nestled across the top of the dark gravel bed.
    lumps = [
        ((-.14, .44, .06), (.17, .40, .14), .30, AMBER_HONEY),
        ((.08, .46, -.05), (.19, .44, .16), -.85, AMBER_GOLD),
        ((.19, .38, .14), (.14, .34, .12), 1.15, AMBER_DEEP),
        ((-.04, .42, -.17), (.16, .38, .13), -.40, AMBER_HONEY),
        ((-.24, .34, -.08), (.13, .30, .11), .75, AMBER_GOLD),
        ((.24, .32, -.14), (.12, .28, .10), 2.05, AMBER_HONEY),
        ((.02, .45, .15), (.15, .36, .12), -.15, AMBER_GOLD),
        ((-.10, .38, .22), (.12, .28, .10), 1.40, AMBER_DEEP),
    ]
    for center, size, yaw, tint_c in lumps:
        worn_fragment(part, coarse, rng, center, size, yaw, METAL,
                      shade(tint_c, rng.uniform(.90, 1.12)), soot=0., power=4.0)
    return fit_unit_box(part)


def pearl_bed(empty=False):
    """Wet riverbank shingle shoal clustered with dark blue-black freshwater mussels and lustrous pearls (or resting hollow)."""
    part, rng = new_part(), Random("pearl empty v1" if empty else "pearl bed v1")
    coarse = sphere(2)
    # Sculpted irregular wet riverbank shingle shoal in unit-box height (scaled by 1.30 x 0.34 m full / 1.30 x 0.14 m empty).
    sides, rings = 48, 12
    points, colors, faces = [], [], []
    for row in range(rings + 1):
        f = row / rings
        for i in range(sides):
            a = tau * i / sides
            edge = .46 + .030 * sin(3 * a - .5) + .020 * sin(5 * a + .8)
            x, z = edge * f * cos(a), edge * f * sin(a)
            if empty:
                y = .14 + .78 * exp(-((f - .75) / .18) ** 2) - .06 * f + .04 * sin(16 * x - 11 * z)
            else:
                y = .48 * (1. - max(0., f - .36) ** 2 * 1.45) + .04 * sin(17 * x + 13 * z)
            y *= 1. - max(0., f - .88) * 8.0
            points.append((x, max(0., y), z))
            tone = (.78 + .26 * mottling(x, y, z, 2.)) * (.68 if empty and f < .62 else 1.)
            colors.append(shade(RIVER_SILT, tone))
            if row:
                here, after = row * sides + i, row * sides + (i + 1) % sides
                faces.extend(((here - sides, after - sides, here), (after - sides, after, here)))
    mesh(part, points, faces, colors, [(p[0], p[2]) for p in points], STONE)
    # Dark blue-black freshwater mussel shells clustered across the wet cobble bed.
    shells = [
        ((-.14, .40, .06), (.22, .30, .13), .35),
        ((.12, .42, -.06), (.23, .32, .14), -.75),
        ((.04, .38, .18), (.20, .28, .12), 1.15),
        ((-.06, .40, -.18), (.21, .28, .13), -.25),
        ((-.24, .32, -.08), (.18, .24, .11), .85),
        ((.24, .32, .10), (.18, .24, .11), -1.35),
    ]
    if empty:
        # Only a few closed/scattered dark mussel shells left around the resting silt rim, no gleaming pearls.
        for (x, _, z), (w, h, d), yaw in shells[3:]:
            worn_fragment(part, sphere(1), rng, (x, .24, z), (w * .9, h * 1.1, d * .9), yaw, STONE,
                          shade(MUSSEL_DARK, rng.uniform(.85, 1.15)), soot=0., power=2.6)
        return fit_unit_box(part)
    for idx, (center, size, yaw) in enumerate(shells):
        worn_fragment(part, coarse, rng, center, size, yaw, STONE,
                      shade(MUSSEL_DARK, rng.uniform(.82, 1.18)), soot=0., power=2.6)
        # First four shells lie slightly parted showing silvery nacre and a bright lustrous cream/rose river pearl!
        if idx < 4:
            px, py, pz = center[0], center[1] + size[1] * .58, center[2]
            worn_fragment(part, sphere(1), rng, (px, py - .04, pz), (size[0] * .72, .12, size[2] * .72),
                          yaw, METAL, MUSSEL_NACRE, soot=0., power=2.4)
            worn_fragment(part, coarse, rng, (px, py + .08, pz), (.095, .36, .095), 0., METAL,
                          PEARL_ROSE if idx % 2 else PEARL_SHEEN, soot=0., power=2.0)
    return fit_unit_box(part)


def grounds():
    """Things the map places, by the look that it gives each."""
    mines = {f"mine.{stage}": mine_mouth(stage) for stage in ("rubble", "timber", "seam", "deep", "worked-out")}
    mines["mine.gallery-fall"] = gallery_fall()
    return (
        {key: ore_rock(key) for key in ORES}
        | {
            "clay.bank": clay_bank(False),
            "clay.dug": clay_bank(True),
            "stone.limestone": limestone_outcrop(),
            "stone.slate": slate_ledge(),
            "stone.night-glass": night_glass_flow(),
            "bog.black-oak": black_oak_log(),
            "amber.bed": amber_bed(False),
            "amber.dug": amber_bed(True),
            "pearl.bed": pearl_bed(False),
            "pearl.empty": pearl_bed(True),
            "antler.shed": antler_shed(False),
            "antler.rub": antler_shed(True),
        }
        | mines
    )
