"""Draw the menu picture of every material and made thing that has no released art.

A material's picture is taken from the same model that lies on the ground (see workshop.py), so
both always agree and a new pile needs no artwork of its own. Tools, armor and other made
things have models only for their pictures (see made_goods.py).

- Model colors are linear light and dark on purpose, because Unreal lights them. The exposure
  here stands in for the sun. It bends all three channels by the brightest one, so that a
  bright metal keeps its hue. Bending each alone turns gold, bronze and steel the same cream.
- Pictures are read at 34 to 48 pixels. One light from the upper left, a dark foot and a thin
  rim separate shapes at that size. Fine surface detail does not.
"""

from math import cos, exp, pi, sin

from hearth import STONE, mottling, unit
from made_goods import MADE, made
from workshop import METAL, PILES, pile

# Found lying in other scenery, so it has a picture here but no pile of its own.
LOOSE = {"knappable_flint": ("lumps", (.040, .042, .048), STONE)}
SIZE, SAMPLES = 128, 2
EXPOSURE = 2.6
# Each view turns a model about its height, tips it toward the viewer, then leans the picture.
PILE, UPRIGHT, LONG = (.62, .62, 0.), (.30, .16, 0.), (.22, .10, -.76)
LIGHT, RIM = unit((-.55, .95, .62)), unit((.8, .35, -.5))


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def view(p, angles):
    """Turn a point so that x runs right, y runs up and z comes toward the viewer."""
    turn, tilt, lean = angles
    x, z = p[0]*cos(turn) - p[2]*sin(turn), p[0]*sin(turn) + p[2]*cos(turn)
    y, z = p[1]*cos(tilt) - z*sin(tilt), p[1]*sin(tilt) + z*cos(tilt)
    return x*cos(lean) - y*sin(lean), x*sin(lean) + y*cos(lean), z


def lit(tint, kind, normal, spot, height, grain):
    key, fill = max(0., dot(normal, LIGHT)), .5 + .5*normal[1]
    half = unit((LIGHT[0], LIGHT[1], LIGHT[2] + 1.))
    shine = max(0., dot(normal, half))
    tone = 1 + grain*(.30*mottling(*spot, 9.) + .20*mottling(*spot, 23.))
    foot = .40 + .60*min(1., height*1.8)
    edge = max(0., dot(normal, RIM))**2*(1 - max(0., normal[2]))
    out = []
    for c in tint:
        if kind == METAL:
            # Polished metal mostly mirrors its surroundings: a bright sky above a dark ground.
            up = 2*normal[2]*normal[1]
            sky = .06 + .50*max(0., normal[1])**2 if grain == 1. else .015 + .50/(1 + exp(-9*(up - .30)))
            v = c*(sky + .34*key**2)*tone*foot + (.60*c + .03)*shine**18 + .35*c*edge
        else:
            v = c*tone*(1.25*key**1.4 + .16*fill)*foot + (.04 if kind == STONE else .008)*shine**14 + .35*c*edge
        out.append(v)
    peak = max(out)
    return [v*(1 - exp(-EXPOSURE*peak))/peak for v in out]


def picture(part, angles=PILE):
    """Return straight RGBA bytes, row by row."""
    points = [view(part["positions"][i:i + 3], angles) for i in range(0, len(part["positions"]), 3)]
    normals = [view(part["normals"][i:i + 3], angles) for i in range(0, len(part["normals"]), 3)]
    spots = [part["positions"][i:i + 3] for i in range(0, len(part["positions"]), 3)]
    colors = [part["colors"][i:i + 4] for i in range(0, len(part["colors"]), 4)]
    low, high = [min(p[i] for p in points) for i in (0, 1)], [max(p[i] for p in points) for i in (0, 1)]
    side = SIZE*SAMPLES
    scale = .90*side/max(high[0] - low[0], high[1] - low[1])
    screen = [((p[0] - (low[0] + high[0])/2)*scale + side/2, side/2 - (p[1] - (low[1] + high[1])/2)*scale, p[2])
              for p in points]
    # Only a pile has a dark foot, where it meets the ground.
    top = max(s[1] for s in spots) if angles is PILE else 0.
    depth, shown = [-1e9]*(side*side), [None]*(side*side)
    indices = part["indices"]
    for t in range(0, len(indices), 3):
        i, j, k = indices[t:t + 3]
        a, b, c = screen[i], screen[j], screen[k]
        area = (b[0] - a[0])*(c[1] - a[1]) - (b[1] - a[1])*(c[0] - a[0])
        # Outward faces wind this way once y points down the picture.
        if area >= -1e-9:
            continue
        for y in range(max(0, int(min(a[1], b[1], c[1]))), min(side - 1, int(max(a[1], b[1], c[1]))) + 1):
            for x in range(max(0, int(min(a[0], b[0], c[0]))), min(side - 1, int(max(a[0], b[0], c[0]))) + 1):
                px, py = x + .5, y + .5
                u = ((b[0] - px)*(c[1] - py) - (b[1] - py)*(c[0] - px))/area
                v = ((c[0] - px)*(a[1] - py) - (c[1] - py)*(a[0] - px))/area
                w = 1 - u - v
                if u < 0 or v < 0 or w < 0:
                    continue
                z = u*a[2] + v*b[2] + w*c[2]
                if z > depth[y*side + x]:
                    depth[y*side + x], shown[y*side + x] = z, (i, j, k, u, v, w)
    samples = [None]*(side*side)
    for at, hit in enumerate(shown):
        if hit:
            i, j, k, u, v, w = hit
            blend = lambda rows, n: tuple(u*rows[i][q] + v*rows[j][q] + w*rows[k][q] for q in range(n))
            spot = blend(spots, 3)
            samples[at] = lit(blend(colors, 3), colors[i][3], unit(blend(normals, 3)), spot,
                              *((max(0., spot[1])/top, 1.) if top else (1., .22)))
    pixels = bytearray()
    for y in range(SIZE):
        for x in range(SIZE):
            hits = [s for dy in range(SAMPLES) for dx in range(SAMPLES)
                    if (s := samples[(y*SAMPLES + dy)*side + x*SAMPLES + dx])]
            for q in range(3):
                mean = sum(s[q] for s in hits)/len(hits) if hits else 0.
                pixels.append(round(255*min(1., mean**(1/2.2))))
            pixels.append(round(255*len(hits)/SAMPLES**2))
    return pixels


def pictures():
    """Every picture, by the look that the client asks for."""
    parts = {name: (pile(name, look), PILE) for name, look in (PILES | LOOSE).items()}
    for name in MADE:
        part, long = made(name)
        parts[name] = part, LONG if long else UPRIGHT
    return {"item:" + name: {"width": SIZE, "height": SIZE, "rgba": picture(*part)} for name, part in parts.items()}
