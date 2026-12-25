"""Prepare the bottom-anchored stone firepit and its two fuel states in metres."""

from math import cos, hypot, pi, sin, sqrt, tau
from random import Random


# Vertex alpha also reaches the Unreal material through the second UV channel.
STONE, ASH, CHAR, HOT_BARK, WOOD, EMBER = 0., .25, .5, .625, .75, 1.


def unit(v):
    length = hypot(*v)
    return tuple(a / length for a in v)


def mesh(part, points, faces, colors, uvs, category, seams=()):
    """Append an indexed surface with area-weighted normals; weld UV seam normals."""
    normals = [[0., 0., 0.] for _ in points]
    for i, j, k in faces:
        a, b, c = points[i], points[j], points[k]
        u, v = [b[t] - a[t] for t in range(3)], [c[t] - a[t] for t in range(3)]
        cross = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        for index in (i, j, k):
            for t in range(3):
                normals[index][t] += cross[t]
    for i, j in seams:
        normals[i] = normals[j] = [a + b for a, b in zip(normals[i], normals[j])]
    offset = len(part["positions"]) // 3
    part["positions"].extend(v for p in points for v in p)
    part["normals"].extend(v for n in normals for v in unit(n))
    part["colors"].extend(v for color in colors for v in (*color, category))
    part["uvs"].extend(v for uv in uvs for v in uv)
    part["indices"].extend(offset + i for face in faces for i in face)


def sphere(level):
    """Use a shared, evenly sampled icosphere topology for worn fractured surfaces."""
    g = (1 + sqrt(5)) / 2
    points = list(map(unit, [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0),
                             (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g),
                             (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]))
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
             (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
             (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
             (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        edges = {}

        def middle(a, b):
            key = tuple(sorted((a, b)))
            if key not in edges:
                edges[key] = len(points)
                points.append(unit(tuple(x + y for x, y in zip(points[a], points[b]))))
            return edges[key]

        refined = []
        for i, j, k in faces:
            a, b, c = middle(i, j), middle(j, k), middle(k, i)
            refined.extend(((i, a, c), (j, b, a), (k, c, b), (a, b, c)))
        faces = refined
    return points, faces


def mottling(x, y, z, phase):
    return (.55 * sin(51*x + 19*y + phase)*sin(38*z - 27*y)
            + .30 * sin(137*x - 67*z + phase)*cos(91*y + 23*x)
            + .15 * cos(273*x + 211*z)*sin(231*y + phase))


def worn_fragment(part, topology, rng, center, size, rotation, category, tint, soot=.363, power=None):
    """Shape a rounded block by asymmetric fracture planes with shallow relief.

    `soot` is how far from the middle a fire has blackened stone, in metres. A lower `power`
    gives a rounder stone.
    """
    directions, faces = topology
    power = power or (rng.uniform(4.0, 8.5) if category == STONE else rng.uniform(2.5, 4.8))
    phase = rng.uniform(0, tau)
    cuts = [(unit(tuple(rng.uniform(-1, 1) for _ in range(3))), rng.uniform(.68, .99))
            for _ in range(7 if category == STONE else 5)]
    if category == STONE:
        cuts.extend((
            (unit((rng.uniform(-.25, .25), 1., rng.uniform(-.35, .35))), rng.uniform(.64, .85)),
            (unit((rng.uniform(-.30, .30), -1., rng.uniform(-.25, .25))), rng.uniform(.65, .8)),
        ))
    local = []
    for d in directions:
        radius = sum(abs(a)**power for a in d)**(-1 / power)
        for n, depth in cuts:
            alignment = sum(a*b for a, b in zip(n, d))
            if alignment > .1:
                plane = depth / alignment
                # Soften the intersections of fracture planes into weathered edges.
                bevel = max(0., .09 - abs(radius - plane))
                radius = min(radius, plane) - bevel*bevel / .36
        x, y, z = (radius * a for a in d)
        ridge = sin(17*y + 2.8*x + phase)
        rough = .016 * sin(12*x + 8*y + phase)*sin(9*z - 4*y) + .008 * ridge
        local.append(tuple((radius + rough)*a for a in d))

    # Fit individual silhouettes to their intended footprints and heights.
    bounds = [(min(p[i] for p in local), max(p[i] for p in local)) for i in range(3)]
    x0, bottom, z0 = center
    points, colors = [], []
    for p in local:
        x, y, z = ((p[i] - lo) / (hi - lo) * size[i] for i, (lo, hi) in enumerate(bounds))
        x -= size[0]/2
        z -= size[2]/2
        x, z = x0 + x*cos(rotation) - z*sin(rotation), z0 + x*sin(rotation) + z*cos(rotation)
        y += bottom
        points.append((x, y, z))
        texture = mottling(x, y, z, phase)
        tone = 1 + .27 * texture
        if category == STONE:
            # Carbon deposits cling to the fire-facing lower stone and irregular cracks.
            inside = min(1., max(0., (soot - hypot(x, z)) / .095))
            carbon = inside * (.85 + .14 * texture) * (1. - .22*y/size[1])
            strata = 1 - .16 * max(0., sin(183*y + 25*x - 17*z + phase))**8
            tone *= (1 - carbon) * strata * (.74 + .26*min(1., y/.032))
        elif category == CHAR:
            tone *= .75 + .25*min(1., (y-bottom)/size[1])
        colors.append(tuple(max(.003, a*tone) for a in tint))
    mesh(part, points, faces, colors, [(x, z) for x, _, z in points], category)


def ash_height(x, z):
    r = hypot(x, z)
    return .006 + .049 * max(0., 1 - (r/.295)**2) + .003 * mottling(x, 0, z, 6.)


def ash_bed(part):
    """A broken ash mound with its low outer edge under the innermost stones."""
    sides, steps = 64, 12
    points = [(0., ash_height(0, 0), 0.)]
    colors = [(.071, .068, .060)]
    faces = []
    for row in range(1, steps + 1):
        for i in range(sides):
            a = tau*i/sides
            edge = .292 + .018*sin(5*a + 2.) + .011*sin(9*a) + .008*cos(17*a + .5)
            radius = edge * row/steps
            x, z = radius*cos(a), radius*sin(a)
            height = ash_height(x, z)
            height *= 1 - .63*max(0., (row/steps - .80)/.2)
            points.append((x, height, z))
            broad = sin(30*x - 14*z)*cos(29*z + 8*x)
            tone = .118 + .057*mottling(x, height, z, 8.) + .03*broad
            tone *= .72 + .28 * min(1., radius/.14)
            colors.append((tone, tone*.97, tone*.88))
            current = 1 + (row - 1)*sides + i
            following = 1 + (row - 1)*sides + (i + 1) % sides
            if row == 1:
                faces.append((0, following, current))
            else:
                faces.extend(((current-sides, following, current),
                              (current-sides, following-sides, following)))
    mesh(part, points, faces, colors, [(x, z) for x, _, z in points], ASH)


def split_log(part, rng, center, angle, length, radius, roll, rise, lit):
    """A tapering split billet with longitudinal char grooves and irregular end grain."""
    x0, y0, z0 = center
    sides, steps = 32, 22
    phase = rng.uniform(0, tau)
    # Flat split at one side, rounded bark around the rest. Rotate the split to
    # face different directions in successive billets.
    profile = []
    for i in range(sides):
        a = tau*i/sides
        u, v = sin(a), cos(a)
        v = min(v, .32 + .08*u)
        r = 1 + .035*sin(7*a + phase) + .014*cos(11*a - phase)
        profile.append((u*r, v*r))
    perimeter = [0.]
    for a, b in zip(profile, profile[1:] + profile[:1]):
        perimeter.append(perimeter[-1] + radius*hypot(a[0]-b[0], a[1]-b[1]))

    def point(t, u, v):
        u, v = u*cos(roll) - v*sin(roll), u*sin(roll) + v*cos(roll)
        return (x0 + length*(t-.5)*cos(angle) - u*sin(angle),
                y0 + rise*(t-.5) + v,
                z0 + length*(t-.5)*sin(angle) + u*cos(angle))

    def contour(t, i):
        a = tau*i/sides
        u, v = profile[i % sides]
        # Bark breaks into lengthwise islands with some transverse checking.
        groove = .043*cos(10*a + .6*sin(6*t + phase)) + .018*cos(5*a + 12*t)
        check = .025*cos(30*t + 4*a + phase)*cos(7*a - 3*t)
        scale = radius*(.96 + .13*(t - .5) + .035*sin(11*t + phase) + groove + check)
        return u*scale + radius*.045*sin(7*t + phase), v*scale

    def broken_end(t, a):
        return t + (.005*cos(3*a + phase) + .0017*sin(7*a + phase))/length

    points, colors, uvs, faces, seams = [], [], [], [], []
    stride = sides + 1
    for row in range(steps + 1):
        t = row/steps
        seams.append((row*stride, row*stride + sides))
        for i in range(sides + 1):
            a = tau*(i % sides)/sides
            u, v = contour(t, i % sides)
            end = t + (broken_end(t, a) - t)*max(0., 1. - 5*min(t, 1-t))
            points.append(point(end, u, v))
            grain = .5 + .35*cos(10*a + .6*sin(6*t + phase)) + .15*cos(29*a + 17*t)
            unburnt = max(0., (abs(t-.5)-.31)/.19)
            split = 1. + .55*max(0., cos(a)-.32)
            tone = (.020 + .019*grain + .037*unburnt) * split
            colors.append((tone, tone*.77, tone*.52))
            uvs.append((perimeter[i], length*t))
            if row < steps and i < sides:
                j = row*stride + i
                faces.extend(((j, j+1, j+stride), (j+1, j+stride+1, j+stride)))
    mesh(part, points, faces, colors, uvs, HOT_BARK if lit else CHAR, seams)

    for t in (0., 1.):
        points, colors, uvs, faces = [point(t, 0., 0.)], [(.28, .18, .097)], [(0., 0.)], []
        rings = 10
        for row in range(1, rings + 1):
            f = row/rings
            for i in range(sides):
                a = tau*i/sides
                u, v = contour(t, i)
                u, v = u*f, v*f
                points.append(point(t + (broken_end(t, a)-t)*f, u, v))
                uvs.append((u, v))
                # The inner heartwood is still visible beyond the charred shell.
                band = .5 + .5*sin(270*hypot(u, v) + .6*sin(3*a + phase))
                scorched = .08 + .92 * min(1., (1-f)/.24)
                pale = (.24 + .095*band)*scorched
                colors.append((pale, pale*.73, pale*.44))
                j = 1 + (row-1)*sides + i
                k = 1 + (row-1)*sides + (i+1) % sides
                if row == 1:
                    faces.append((0, j, k))
                else:
                    faces.extend(((j-sides, j, k), (j-sides, k, k-sides)))
        if t == 0.:
            faces = [(c, b, a) for a, b, c in faces]
        mesh(part, points, faces, colors, uvs, WOOD)


def hearth(lit: bool):
    """Create one material section; cold and lit share the same aged stone and ash."""
    part = {"material": "hearth", "positions": [], "normals": [], "indices": [], "uvs": [], "colors": []}
    rng = Random(28471)
    stone_topology, coal_topology, dust_topology = sphere(3), sphere(1), sphere(0)
    # Unequal spans and heights look like locally collected fieldstone, with a
    # few low chips replacing lost corners. The outer diameter is about 90 cm.
    spans = (33, 26, 37, 41, 23, 35, 27, 29, 36, 18, 30, 25)
    heights = (.105, .132, .092, .150, .080, .135, .108, .143, .118, .060, .145, .110)
    start = .18
    for span, height in zip(spans, heights):
        width = span*pi/180
        a = start + width/2
        start += width
        distance = rng.uniform(.327, .350)
        x, z = distance*cos(a), distance*sin(a)
        tangent = rng.uniform(1.08, 1.22) * 2*distance*sin(width/2)
        depth = rng.uniform(.160, .195)
        value = rng.uniform(.062, .162)
        tint = (value*1.04, value, value*rng.uniform(.86, .99))
        worn_fragment(part, stone_topology, rng, (x, 0., z), (tangent, height, depth),
                      a + pi/2 + rng.uniform(-.19, .19), STONE, tint)

    ash_bed(part)
    for i in range(196):
        # A scattering of fine ash granules and larger carbonized remnants, not fuel logs.
        a, r = rng.uniform(0., tau), .257*sqrt(rng.random())
        x, z = r*cos(a), r*sin(a)
        charcoal = i < 55
        width = rng.uniform(.012, .052) if charcoal else rng.uniform(.004, .019)
        height = width*rng.uniform(.20, .48)
        depth = width*rng.uniform(.34, .86)
        tone = rng.uniform(.019, .052) if charcoal else rng.uniform(.13, .29)
        tint = (tone, tone*.93, tone*.83)
        worn_fragment(part, coal_topology if charcoal else dust_topology, rng,
                      (x, ash_height(x, z)-height*.42, z), (width, height, depth),
                      rng.uniform(0., tau), CHAR if charcoal else ASH, tint)

    # Only the lit state is observable. Keep the same charred wood when
    # extinguished, without suggesting a count of usable fuel.
    split_log(part, rng, (-.048, .111, -.043), .35, .345, .055, .55, .006, lit)
    split_log(part, rng, (.035, .100, .079), .24, .283, .046, -.71, -.011, lit)
    split_log(part, rng, (.027, .164, .002), 1.67, .304, .051, 1.08, -.021, lit)
    if lit:
        for i in range(69):
            a, r = rng.uniform(0., tau), .19*sqrt(rng.random())
            x, z = r*cos(a), r*sin(a)
            width = rng.uniform(.015, .044)
            height = width*rng.uniform(.40, .75)
            glowing = i < 25
            tint = (rng.uniform(.050, .15), rng.uniform(.006, .018), .004) if glowing else (.025, .020, .015)
            worn_fragment(part, coal_topology, rng, (x, ash_height(x, z)-.003, z),
                          (width, height, width*rng.uniform(.65, 1.15)), rng.uniform(0., tau),
                          EMBER if glowing else CHAR, tint)
    return part
