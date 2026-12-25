"""Generate the bundled meadow and its low, instanced ground cover for glTF export."""

from math import cos, hypot, pi, sin, sqrt
from random import Random


_GOLDEN_ANGLE = pi * (3 - sqrt(5))

# Distance along the blade, rise, forward reach and relative half-width.
_UPRIGHT = ((0, 0, 0, .55), (.37, .46, .14, 1), (.73, .82, .46, .65), (1, 1, 1, 0))
_ARCHED = ((0, 0, 0, .48), (.30, .54, .08, .96), (.59, .90, .34, 1),
           (.83, 1, .69, .57), (1, .86, 1, 0))
_SPREADING = ((0, 0, 0, .48), (.27, .60, .16, 1), (.53, .92, .40, .86),
              (.75, 1, .67, .54), (1, .79, 1, 0))
_STEM = ((0, 0, 0, 1), (.39, .39, .12, .85), (.73, .73, .49, .62), (1, 1, 1, 0))
_BRANCH = ((0, 0, 0, .85), (.52, .54, .42, .63), (1, 1, 1, 0))
_GRAIN = ((0, 0, 0, .29), (.47, .49, .42, 1), (1, 1, 1, 0))

# Linear reflectance colors, from the base of each blade to its tip.
_GRASSES = (
    ((.063, .109, .038), (.185, .283, .091)),  # fresh green
    ((.080, .101, .035), (.227, .258, .084)),  # olive
    ((.103, .109, .042), (.289, .273, .109)),  # drying edges
)
_SHORT_GRASS = ((.053, .080, .028), (.153, .208, .061))
_GOLD_GRASS = ((.079, .095, .028), (.365, .297, .093))
_STALK = ((.057, .094, .027), (.202, .207, .068))
_HUSK = ((.206, .156, .052), (.445, .346, .130))
_LEAF = ((.027, .060, .022), (.086, .143, .046))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(v):
    length = hypot(*v)
    return tuple(component / length for component in v)


class _Mesh:
    """Build one double-sided primitive in metres, with Y up and linear RGBA colors."""

    def __init__(self, seed):
        self.rng = Random(seed)
        self.part = {key: [] for key in ("positions", "normals", "colors", "uvs", "indices")}

    def vertex(self, point, normal, color, uv):
        index = len(self.part["positions"]) // 3
        self.part["positions"].extend(point)
        self.part["normals"].extend(normal)
        self.part["colors"].extend((*color, 1.0))
        self.part["uvs"].extend(uv)
        return index

    def triangle(self, a, b, c):
        self.part["indices"].extend((a, b, c))

    def ribbon(self, root, heading, height, reach, width, profile, pigment, *, folded=False, sky_lift=0.):
        """Sweep a tapered leaf around a curved, twisting stem line. Return its centerline."""
        x, y, z = root
        dx, dz = cos(heading), sin(heading)
        curl = self.rng.uniform(-.24, .24) * reach
        twist = self.rng.uniform(-.56, .56)
        tint = self.rng.uniform(.84, 1.12)
        centers = [(x + dx * reach * advance - dz * curl * t * t, y + height * rise,
                    z + dz * reach * advance + dx * curl * t * t)
                   for t, rise, advance, _ in profile]
        across = (-1, 0, 1) if folded else (-1, 1)
        previous = ()
        for row, ((t, _, _, taper), center) in enumerate(zip(profile, centers)):
            before, after = centers[max(0, row - 1)], centers[min(row + 1, len(centers) - 1)]
            tangent = _unit(tuple(b - a for a, b in zip(before, after)))
            yaw = heading + twist * t
            normal = _unit(_cross((-sin(yaw), 0, cos(yaw)), tangent))
            side = _cross(tangent, normal)
            current = []
            for edge in across if taper else (0,):
                ridge = .28 * width * taper if folded and edge == 0 else 0
                position = tuple(p + axis * edge * width * taper + face * ridge
                                 for p, axis, face in zip(center, side, normal))
                flank = edge * .23 if folded else 0
                nx, ny, nz = (face + axis * flank for face, axis in zip(normal, side))
                direction = _unit((nx, ny + sky_lift, nz))
                light = t * (.71 + .29 * t)
                line = 1.06 if folded and edge == 0 else 1
                color = tuple((base + (tip - base) * light) * tint * line for base, tip in zip(*pigment))
                current.append(self.vertex(position, direction, color, ((edge + 1) / 2, t)))
            for edge, (left, right) in enumerate(zip(previous, previous[1:])):
                if taper:
                    self.triangle(left, right, current[edge])
                    self.triangle(right, current[edge + 1], current[edge])
                else:
                    self.triangle(left, right, current[0])
            previous = current
        return centers


def _cover(mesh, count, radius, height, *, folded_count):
    # The even spacing keeps some foliage between clumps. Jitter, curl and heading
    # break the spiral, and the edge can overlap neighboring instances.
    rng = mesh.rng
    for blade in range(count):
        angle = blade * _GOLDEN_ANGLE + rng.uniform(-.25, .25)
        spread = radius * sqrt((blade + .45) / count) * rng.uniform(.94, 1.05)
        root = (spread * cos(angle), 0, spread * sin(angle))
        heading = angle + rng.uniform(-1.51, 1.51)
        folded = blade < folded_count
        upright = not folded and blade % 5 == 0
        profile = _ARCHED if folded else _UPRIGHT if upright else _SPREADING
        blade_height = height * rng.uniform(.50, 1.04)
        if upright:
            reach = blade_height * rng.uniform(.50, .78)
            width = rng.uniform(.0034, .0068)
        else:
            reach = blade_height * rng.uniform(.78, 1.27)
            width = rng.uniform(.0042, .0081)
        pigment = rng.choice(_GRASSES[:2])
        if blade % 11 == 7:
            pigment = _GOLD_GRASS
        elif blade % 3 == 0:
            pigment = _SHORT_GRASS
        # The bent leaves expose their wide faces near the ground. Soften the
        # changing normal across a fold so adjacent leaves gather the same sky light.
        mesh.ribbon(root, heading, blade_height, reach, width, profile, pigment,
                    folded=folded, sky_lift=.68)


def _seed_head(mesh, root, height, heading, *, open_panicle):
    rng = mesh.rng
    nodes = mesh.ribbon(root, heading, height, height * .20, .0017, _STEM, _STALK)
    for n in range(4):
        fraction = .08 + n * .25
        joint = tuple(a + (b - a) * fraction for a, b in zip(nodes[-2], nodes[-1]))
        direction = heading + (n + 1) * _GOLDEN_ANGLE
        # Branches on the open heads carry separate narrow grains.
        if open_panicle:
            joint = mesh.ribbon(joint, direction, rng.uniform(.023, .043),
                                .051 - n * .007, .0012, _BRANCH, _STALK)[-1]
        mesh.ribbon(joint, direction + .52, rng.uniform(.019, .043),
                    rng.uniform(.012, .025), rng.uniform(.004, .006), _GRAIN, _HUSK, sky_lift=.36)


def _flower(mesh, root, height, heading, radius, pigment):
    nodes = mesh.ribbon(root, heading, height, .035, .0019, _STEM, _LEAF)
    mesh.ribbon(nodes[1], heading - 1.4, .035, .048, .009, _GRAIN, _LEAF)
    mesh.ribbon(nodes[2], heading + 1.9, .029, .041, .007, _GRAIN, _LEAF)

    x, y, z = nodes[-1]
    dx, dz = cos(heading), sin(heading)
    # Slant the cup toward its stem's lean so the petals read from above and in profile.
    normal = _unit((dx * .48, 1, dz * .48))
    side = (-dz, 0, dx)
    forward = _cross(normal, side)
    center = mesh.vertex((x, y + radius * .09, z), normal, (.57, .34, .056), (.5, .5))

    def rim(angle, distance, lift, color):
        u, v = distance * cos(angle), distance * sin(angle)
        point = tuple(p + radius * (a * u + b * v + n * lift)
                      for p, a, b, n in zip((x, y, z), side, forward, normal))
        return mesh.vertex(point, normal, color, (.5 + .5 * u, .5 + .5 * v))

    phase = mesh.rng.uniform(0, 2 * pi)
    for i in range(5):
        angle = phase + i * 2 * pi / 5
        size = mesh.rng.uniform(.88, 1.0)
        inner = rim(angle, .25, 0, tuple(value * .76 for value in pigment))
        left = rim(angle - .48, size * .79, .17, pigment)
        outer = rim(angle + .02, size, .30, pigment)
        right = rim(angle + .48, size * .85, .20, pigment)
        mesh.triangle(center, left, inner)
        mesh.triangle(inner, left, outer)
        mesh.triangle(inner, outer, right)
        mesh.triangle(center, inner, right)


def meadow_blades():
    """Make the taller grass detail for the existing meadow mesh."""
    mesh = _Mesh(73)
    rng = mesh.rng
    _cover(mesh, 53, .44, .27, folded_count=11)
    for x, z, height, count, pigment in (
        (-.30, .13, .43, 7, _GRASSES[0]), (-.21, -.20, .43, 10, _GRASSES[1]),
        (-.14, .30, .33, 7, _GRASSES[1]), (-.07, .08, .49, 12, _GRASSES[0]),
        (.06, -.27, .39, 9, _GRASSES[2]), (.18, .21, .49, 11, _GRASSES[0]),
        (.27, -.12, .41, 10, _GRASSES[1]), (.34, .04, .32, 8, _GRASSES[2]),
    ):
        phase = rng.uniform(0, 2 * pi)
        for blade in range(count):
            heading = phase + blade * _GOLDEN_ANGLE + rng.uniform(-.34, .34)
            dx, dz = cos(heading), sin(heading)
            spread = rng.uniform(.028, .071)
            folded = blade % 3 == 0
            mesh.ribbon((x + spread * dx, 0, z + spread * dz), heading,
                        height * rng.uniform(.55, 1.11), rng.uniform(.07, .19),
                        rng.uniform(.0048, .0102), _ARCHED if folded else _UPRIGHT, pigment,
                        folded=folded)
    for x, z, height, heading, open_panicle in (
        (-.24, .15, .58, 2.6, True), (-.20, -.06, .47, .4, False),
        (.04, -.18, .62, .8, True), (.15, .14, .53, 4.2, False),
        (.28, -.09, .56, -.2, False),
    ):
        _seed_head(mesh, (x, 0, z), height, heading, open_panicle=open_panicle)
    return mesh.part


def sward(*, flowers=False):
    """Make one low patch for ground-cover instancing, optionally with small blossoms."""
    mesh = _Mesh(310 if flowers else 147)
    _cover(mesh, 48, .255, .254, folded_count=7)
    if flowers:
        # One loose colony with cream flowers and a smaller flushed blossom.
        for x, z, height, heading, radius, pigment in (
            (-.09, -.04, .247, 3.8, .019, (.78, .72, .56)),
            (-.04, .034, .27, .2, .021, (.86, .81, .66)),
            (.037, .013, .204, 1.7, .0165, (.72, .39, .46)),
        ):
            _flower(mesh, (x, 0, z), height, heading, radius, pigment)
    else:
        _seed_head(mesh, (-.10, 0, -.07), .275, .3, open_panicle=False)
        _seed_head(mesh, (.105, 0, .085), .242, 3.7, open_panicle=True)
    return mesh.part
