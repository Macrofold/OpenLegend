"""Build open crowns on the selected woodland meshes during scenery preparation."""

from math import atan2, cos, hypot, pi, sin
from random import Random


def mesh_arrays():
    return {key: [] for key in ("positions", "normals", "uvs", "colors", "indices")}


def points(values):
    return zip(*[iter(values)] * 3)


def offset(origin, direction, distance):
    return tuple(a + b * distance for a, b in zip(origin, direction))


def direction(start, end):
    return unit(tuple(b - a for a, b in zip(start, end)))


def unit(vector):
    length = hypot(*vector)
    return tuple(value / length for value in vector) if length else (0., 1., 0.)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y * w - z * v, z * u - x * w, x * v - y * u)


def average(positions):
    return tuple(sum(axis) / len(axis) for axis in zip(*positions))


def branch_texture(seed):
    """Bake four twig silhouettes with clear air between individual leaves."""
    size, tile = 1024, 512
    birch = seed == 71
    pigment = (114, 132, 78) if birch else (99, 119, 67)
    rgba = bytearray(bytes((*pigment, 0)) * size * size)
    rng = Random(seed)

    for variant in range(4):
        left, top = variant % 2 * tile, variant // 2 * tile

        def paint(x, y, heading, length, width, tone, leaf=False):
            # Rasterize in local coordinates so the vein and serrated edge are
            # continuous at oblique angles, with a one-texel antialiased edge.
            dx, dy = sin(heading), -cos(heading)
            end_x, end_y = x + dx * length, y + dy * length
            bend = rng.uniform(-.12, .12) * length
            margin = abs(bend) + width + 2
            bounds = (int(min(x, end_x) - margin), int(max(x, end_x) + margin),
                      int(min(y, end_y) - margin), int(max(y, end_y) + margin))
            color = pigment if leaf else (119, 107, 81)
            for v in range(max(8, bounds[2]), min(tile - 8, bounds[3] + 1)):
                for u in range(max(8, bounds[0]), min(tile - 8, bounds[1] + 1)):
                    sx, sy = u - x, v - y
                    t = (sx * dx + sy * dy) / length
                    if not 0 <= t <= 1:
                        continue
                    arc = sin(pi * t)
                    across = sx * -dy + sy * dx - bend * arc
                    if leaf:
                        if birch:
                            profile = (min(t / .39, (1 - t) / .61) ** .76 *
                                       (1 + .12 * sin(t * 76)))
                        else:
                            profile = arc ** .68 * (1 + .14 * sin(t * 27))
                    else:
                        profile = 1 - .70 * t
                    edge = width * profile
                    coverage = min(1., edge - abs(across) + .65)
                    if coverage <= 0:
                        continue
                    if leaf:
                        r = abs(across) / max(1., edge)
                        vein = .12 * max(0., 1 - abs(across) * .68) * (1 - .52 * t)
                        vein += .049 * max(0., cos(45 * t - 4.6 * r)) ** 10 * (1 - r)
                        mottling = .022 * sin(u * .26 + v * .33) + .016 * cos(u * .51 - v * .17)
                        tone_at_pixel = tone * (1 - .09 * r + .07 * t + vein + mottling)
                    else:
                        tone_at_pixel = tone
                    i = ((top + v) * size + left + u) * 4
                    alpha = int(coverage * 255)
                    if rgba[i + 3] <= alpha:
                        rgba[i:i + 4] = bytes((*[min(255, int(c * tone_at_pixel)) for c in color], alpha))
            return end_x, end_y, bend

        x, y = 256., 489.
        heading = rng.uniform(-.08, .08)
        for joint in range(6):
            heading = heading * .55 + rng.uniform(-.20, .18)
            x, y, _ = paint(x, y, heading, rng.uniform(45, 58), 3.1 - .29 * joint, .83)
            for side in (-1, 1):
                if (variant + joint * 2 + side) % 7 == 0:
                    continue
                angle = heading + side * rng.uniform(.63, 1.22)
                span = rng.uniform(68, 124) * (1 - .087 * joint)
                u, v, curve = paint(x, y, angle, span, 1.65, .88)
                for i in range(3):
                    t = .23 + i * .24 + rng.uniform(-.055, .055)
                    k = 1 if i % 2 else -1
                    turn = angle + k * rng.uniform(.35, .82)
                    bend = curve * sin(pi * t)
                    a = x + (u - x) * t + cos(angle) * bend
                    b = y + (v - y) * t + sin(angle) * bend
                    length = rng.uniform(39, 79)
                    length *= 1. - .35 * t
                    width = length * rng.uniform(.23, .32 if birch else .38)
                    paint(a, b, turn, length, width, rng.uniform(.86, 1.18), True)
                length = rng.uniform(38, 62)
                paint(u, v, angle, length, length * .24, 1.05, True)
        paint(x, y, heading + rng.uniform(-.24, .24), 51., 13., 1.09, True)
    return {"width": size, "height": size, "rgba": rgba}


def wood_branches(wood):
    """Weld duplicate material-seam vertices and recover the wooden limbs as connected pieces."""
    vertices = list(points(wood["positions"]))
    exact = {}
    parent = [exact.setdefault(tuple(round(value, 5) for value in position), i)
              for i, position in enumerate(vertices)]

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in points(wood["indices"]):
        parent[root(b)] = root(a)
        parent[root(c)] = root(a)
    groups = {}
    for i in exact.values():
        groups.setdefault(root(i), []).append(vertices[i])
    return sorted(groups.values(), key=len, reverse=True)


def twig(mesh, path, radius, color):
    """Add one tapering, opaque twig to the decorative wood section."""
    sides = 5
    base = len(mesh["positions"]) // 3
    steps = len(path) - 1
    for i, centre in enumerate(path):
        axis = direction(path[max(0, i - 1)], path[min(i + 1, steps)])
        reference = (1., 0., 0.) if abs(axis[1]) > .96 else (0., 1., 0.)
        right = unit(cross(reference, axis))
        back = cross(axis, right)
        width = radius * (1 - .94 * i / steps)
        for k in range(sides):
            angle = k * 2 * pi / sides
            radial = offset(tuple(v * cos(angle) for v in right), back, sin(angle))
            mesh["positions"].extend(offset(centre, radial, width))
            mesh["normals"].extend(radial)
            mesh["uvs"].extend((k / sides, i / steps))
            mesh["colors"].extend(color)
        if i != steps:
            for k in range(sides):
                a, b = base + i * sides + k, base + i * sides + (k + 1) % sides
                mesh["indices"].extend((a, b, a + sides, b, b + sides, a + sides))


def spray(mesh, root, heading, length, width, rise, roll, bend, tint, uv, limits):
    """Orient a folded cutout from its twig root, with a distinct front and back."""
    dx, dz = cos(heading), sin(heading)
    face = unit((.5 * (roll * dz - rise * dx), 1., -.5 * (rise * dz + roll * dx)))
    base = len(mesh["positions"]) // 3
    u0, v0, u1, v1 = uv
    vertices = []
    fit = 1.
    for t in (0., .46, 1.):
        distance = length * (t - .038)
        y = rise * distance + bend * length * t * t
        for side in (-1, 1):
            across = side * width * .5
            vector = (distance * dx - across * dz, y + roll * across,
                      distance * dz + across * dx)
            for anchor, delta, (low, high) in zip(root, vector, limits):
                end = anchor + delta
                if end < low:
                    fit = min(fit, (low - anchor) / delta)
                elif end > high:
                    fit = min(fit, (high - anchor) / delta)
            vertices.append(vector)
            mesh["normals"].extend(face)
            mesh["uvs"].extend((u0 if side < 0 else u1, v1 + (v0 - v1) * t))
            mesh["colors"].extend(tint)
    # Pull the whole cutout into the released bounds around its attachment point.
    for vector in vertices:
        mesh["positions"].extend(offset(root, vector, fit))
    mesh["indices"].extend(base + i for i in (0, 1, 2, 2, 1, 3, 2, 3, 4, 4, 3, 5))


def spray_uv(index):
    u, v = (index % 2) * .5, (index // 2) * .5
    # Each tile has an empty gutter. Inset slightly to avoid sampling its neighbor.
    inset = .5 / 1024
    return u + inset, v + inset, u + .5 - inset, v + .5 - inset


def woodland_crown(part, wood, seed):
    """Replace solid masses with separated leaf clusters growing from the released wood.

    Work once during scenery conversion. The returned foliage replaces only the
    old canopy primitive. The new woody tips are separate nonquery decoration.
    """
    rng = Random(seed)
    birch = seed == 71
    leaves, twigs = mesh_arrays(), mesh_arrays()
    limits = [(min(axis), max(axis)) for axis in zip(*points(part["positions"]))]

    def finish(position):
        # Leave room for the outer sprays while keeping wood inside the released extent.
        margins = (.050, .007, .050)
        return tuple(max(low + margin, min(high - margin, value))
                     for value, (low, high), margin in zip(position, limits, margins))

    for i, branch in enumerate(wood_branches(wood)):
        # The uppermost cross-sections of the branch locate its live tip.
        # Estimate the centre just under the cap so the extension grows into the wood.
        ordered = sorted(branch, key=lambda point: point[1])
        sample = max(3, len(ordered) // 11)
        start = average(ordered[-sample:])
        below = average(ordered[-2 * sample:-sample])
        tangent = direction(below, start)
        x, y, z = start
        heading = atan2(z, x) + rng.uniform(-.40, .40)
        spread = rng.uniform(.11, .25) * (.80 if birch else 1.)
        ceiling = limits[1][1] - rng.uniform(.052, .14)
        lift = min(rng.uniform(.128, .213), ceiling - y)
        if i == 0:
            # Keep a smaller crown leader above the broad side branches.
            lift = min(.27, limits[1][1] - .057 - y)
            spread *= .48
        elif y < .54:
            # Lower branches point outward and carry a smaller leaf load.
            lift *= .46
            spread *= 1.09
        sweep = rng.uniform(-.54, .54)
        path = [start]
        for t in (.26, .52, .76, 1.):
            angle = heading + sweep * t
            point = offset(start, (cos(angle), 0., sin(angle)), spread * t ** 1.32)
            drift = (.044 if birch else .054) * sin(pi * t)
            path.append(finish((point[0] + tangent[0] * drift,
                                y + lift * t + tangent[1] * drift,
                                point[2] + tangent[2] * drift)))
        bark = (.25, .22, .17, 1.) if not birch else (.32, .30, .24, 1.)
        twig(twigs, path, rng.uniform(.0040, .0058), bark)

        for joint, origin in enumerate(path[1:]):
            for sign in (-1, 1):
                if (i * 2 + joint + sign) % 9 == 1:
                    continue
                branch_angle = heading + sweep * joint * .22 + sign * rng.uniform(.53, 1.40)
                reach = rng.uniform(.082, .159) * (1 - .103 * joint)
                tip_rise = rng.uniform(-.026, .057) - (.022 if birch else 0.)
                if i == 0:
                    reach *= .82
                elbow = finish(offset(origin, (cos(branch_angle), .27, sin(branch_angle)), reach * .46))
                tip = finish(offset(origin, (cos(branch_angle + .19 * sign), tip_rise / reach,
                                             sin(branch_angle + .19 * sign)), reach))
                if hypot(*(a - b for a, b in zip(tip, elbow))) < .016:
                    continue
                twig(twigs, (origin, elbow, tip), rng.uniform(.0015, .0027), bark)
                fan_count = 4 if birch or y < .54 else 5
                for base, count in ((elbow, fan_count), (tip, fan_count + 1)):
                    for fan in range(count):
                        angle = branch_angle + (fan - (count - 1) * .5) * rng.uniform(.59, .91)
                        length = rng.uniform(.089, .141) if birch else rng.uniform(.114, .170)
                        width = length * rng.uniform(.81, 1.06)
                        tone = rng.uniform(.77, 1.) * (.92 if y < .54 else 1.)
                        tint = (tone * (.98 if birch else 1.), tone, min(1., tone * 1.015), 1.)
                        # Some shoots turn down while others reach up toward a
                        # gap. Give each bough visible depth from below and from the side.
                        rise = rng.uniform(.43, .98) * (-1 if fan % 2 else 1)
                        if birch:
                            rise -= .23
                        spray(leaves, base, angle, length, width,
                              rise, rng.uniform(-.55, .55),
                              rng.uniform(-.25, .18), tint, spray_uv(rng.randrange(4)), limits)
    return {**part, **leaves}, twigs


def fir_sprays(part):
    """Seat lighter, drooping sprays on the released fir's own branch cloud.

    UV rectangles select distinct twig islands in the locked Poly Haven Fir Tree 01
    diffuse and alpha atlases. They are inset from adjacent islands and the bark strip.
    """
    rng = Random(263)
    atlas_rects = (
        (.178, .040, .437, .318),
        (.648, .034, .956, .374),
        (.625, .441, .965, .840),
        (.525, .092, .607, .233),
    )
    limits = [(min(axis), max(axis)) for axis in zip(*points(part["positions"]))]
    cells = {}
    for x, y, z in points(part["positions"]):
        cell = (round(x / .061), round(y / .039), round(z / .061))
        positions = cells.setdefault(cell, [])
        positions.append((x, y, z))
    leaves = mesh_arrays()
    for positions in cells.values():
        if len(positions) < 5:
            continue
        x, y, z = average(positions)
        radius = hypot(x, z)
        if radius < .048 and y < .85:
            continue
        angle = atan2(z, x) + rng.uniform(-.59, .59)
        length = rng.uniform(.100, .154) * (1.05 - .36 * y)
        root = offset((x, y, z), (cos(angle), 0., sin(angle)), -length * .55)
        root = tuple(max(low + .003, min(high - .003, value))
                     for value, (low, high) in zip(root, limits))
        tone = rng.uniform(.80, 1.)
        uv = rng.choice(atlas_rects)
        ratio = (uv[2] - uv[0]) / (uv[3] - uv[1])
        spray(leaves, root, angle, length, length * ratio,
              rng.uniform(-.23, .32), rng.uniform(-.59, .59), rng.uniform(-.22, -.04),
              (tone, tone, min(1., tone * 1.035), 1.), uv, limits)
    return {**part, **leaves}
