"""Add an in-place paw strike to Vinish.Dev's CC BY 4.0 Grizzly Bear.

The original mesh, skin, materials, attribution and clips are retained.
All coordinates and limb lengths come from the exact source rig (Y up, +Z forward).
"""

import hashlib
import json
import math
import struct
from pathlib import Path

SOURCE_SHA256 = "8dd80eabb177228760d63f8abf0f2b71064d0fa252e980f3dbeb37f339663538"
IDENTITY = (0., 0., 0., 1.)


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(a, scale):
    return tuple(x * scale for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w-z*v, z*u-x*w, x*v-y*u


def unit(a):
    return mul(a, 1. / math.sqrt(dot(a, a)))


def conjugate(q):
    return -q[0], -q[1], -q[2], q[3]


def product(a, b):
    xyz = add(add(mul(a[:3], b[3]), mul(b[:3], a[3])), cross(a[:3], b[:3]))
    return (*xyz, a[3]*b[3] - dot(a[:3], b[:3]))


def rotate(q, v):
    return product(product(q, (*v, 0.)), conjugate(q))[:3]


def axis_rotation(axis, degrees):
    angle = math.radians(degrees) / 2.
    return (*mul(axis, math.sin(angle)), math.cos(angle))


def align(a, b):
    a, b = unit(a), unit(b)
    return unit((*cross(a, b), 1. + dot(a, b)))


def prepare(source: Path, output: Path):
    """Read the pinned source, solve planted-leg poses offline, and write a GLB."""
    if output.resolve() == source.resolve() or any((folder / ".git").exists() for folder in output.resolve().parents):
        raise ValueError("Write the prepared bear to a separate path outside the repository.")
    payload = source.read_bytes()
    if hashlib.sha256(payload).hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected the selected original Grizzly Bear GLB.")
    json_size = struct.unpack_from("<I", payload, 12)[0]
    data = json.loads(payload[20:20 + json_size])
    binary = bytearray(payload[28 + json_size:])
    nodes = data["nodes"]
    indices = {node["name"]: i for i, node in enumerate(nodes)}
    joints = data["skins"][0]["joints"]
    parents = {child: i for i, node in enumerate(nodes) for child in node.get("children", [])}
    translations = {i: tuple(nodes[i]["translation"]) for i in joints}
    rest = {}
    for i in joints:
        rest[i] = add(rest.get(parents.get(i), (0., 0., 0.)), translations[i])

    # Each key is time, hip shift, chest pitch/roll, reaching paw offset and paw pitch.
    # Windup loads the right forepaw, contact sweeps the left paw forward and down,
    # recovery replants it. The eased paths are sampled at 60 Hz for Unreal.
    keys = [
        (0.,   (0., 0., 0.),       (0., 0.),   (0., 0., 0.),       0.),
        (.18,  (-.045, -.02, -.015), (-3., 5.), (.025, .10, .025), -8.),
        (.40,  (-.085, -.015, -.025), (-8., 9.), (.10, .38, .20),  -20.),
        (.50,  (-.065, -.03, .015),   (-3., 5.), (.08, .29, .40),  5.),
        (.60,  (-.055, -.055, .045),  (4., 2.),  (.025, .12, .39), 20.),
        (.78,  (-.03, -.025, .015),   (1., 1.),  (.015, .08, .15), -6.),
        (1.,   (0., 0., 0.),       (0., 0.),   (0., 0., 0.),       0.),
    ]
    rotations = {i: [] for i in joints if i != indices["Root"]}
    hips = []
    for frame in range(61):
        time = frame / 60.
        left, right = next((a, b) for a, b in zip(keys, keys[1:]) if a[0] <= time <= b[0])
        t = (time - left[0]) / (right[0] - left[0])
        t = t*t*(3. - 2.*t)
        shift, (pitch, roll), paw_offset = [
            add(mul(a, 1.-t), mul(b, t)) for a, b in zip(left[1:4], right[1:4])
        ]
        paw_pitch = left[4]*(1.-t) + right[4]*t
        position, world_rotation, local_rotation = {}, {}, {}
        hips.append(add(translations[indices["Hips"]], shift))
        local_rotation[indices["Chest"]] = product(
            axis_rotation((0., 0., 1.), roll), axis_rotation((1., 0., 0.), pitch))
        local_rotation[indices["Neck1"]] = axis_rotation((1., 0., 0.), -.45*pitch)
        local_rotation[indices["Head"]] = axis_rotation((0., 0., 1.), 1.14 - .6*roll)

        for i in range(indices["Tail3"] + 1):
            parent = parents.get(i)
            parent_rotation = world_rotation.get(parent, IDENTITY)
            local = hips[-1] if i == indices["Hips"] else translations[i]
            position[i] = add(position.get(parent, (0., 0., 0.)), rotate(parent_rotation, local))
            world_rotation[i] = product(parent_rotation, local_rotation.get(i, IDENTITY))

        # Two-bone IK positions the pastern while preserving the planted paw's
        # world orientation. The knee's rest bend selects the natural bend plane.
        for side in ("L", "R"):
            for pair in ("Front", "Hind"):
                upper, lower, pastern, paw = (indices[f"{pair}_{part}_{side}"]
                                             for part in ("Upper", "Lower", "Pastern", "Paw"))
                parent = parents[upper]
                start = add(position[parent], rotate(world_rotation[parent], translations[upper]))
                striking = pair == "Front" and side == "L"
                foot = add(rest[paw], paw_offset) if striking else rest[paw]
                foot_rotation = axis_rotation((1., 0., 0.), paw_pitch) if striking else IDENTITY
                end = sub(foot, rotate(foot_rotation, translations[paw]))
                first, second = translations[lower], translations[pastern]
                a, b = math.sqrt(dot(first, first)), math.sqrt(dot(second, second))
                direction = sub(end, start)
                distance = math.sqrt(dot(direction, direction))
                if not abs(a-b) < distance < a+b:
                    raise ValueError(f"Unreachable {pair} {side} paw at strike phase {time:.3f}.")
                direction = unit(direction)
                knee_direction = unit(sub(first, mul(direction, dot(first, direction))))
                along = (a*a - b*b + distance*distance) / (2.*distance)
                knee = add(start, add(mul(direction, along),
                                      mul(knee_direction, math.sqrt(a*a-along*along))))
                upper_rotation = align(first, sub(knee, start))
                lower_rotation = align(second, sub(end, knee))
                local_rotation[upper] = product(conjugate(world_rotation[parent]), upper_rotation)
                local_rotation[lower] = product(conjugate(upper_rotation), lower_rotation)
                local_rotation[pastern] = product(conjugate(lower_rotation), foot_rotation)

        for i, samples in rotations.items():
            q = unit(local_rotation.get(i, IDENTITY))
            if samples and dot(samples[-1], q) < 0.:
                q = mul(q, -1.)
            samples.append(q)

    def accessor(values, kind):
        width = len(values[0])
        binary.extend(b"\0" * (-len(binary) % 4))
        offset = len(binary)
        for row in values:
            binary.extend(struct.pack("<" + "f"*width, *row))
        view = len(data["bufferViews"])
        data["bufferViews"].append({"buffer": 0, "byteOffset": offset, "byteLength": len(binary)-offset})
        index = len(data["accessors"])
        data["accessors"].append({
            "bufferView": view, "componentType": 5126, "count": len(values), "type": kind,
            "min": [min(row[k] for row in values) for k in range(width)],
            "max": [max(row[k] for row in values) for k in range(width)],
        })
        return index

    times = accessor([(frame/60.,) for frame in range(61)], "SCALAR")
    clip = {"name": "Strike", "samplers": [], "channels": []}

    def track(i, path, values, kind):
        index = len(clip["samplers"])
        clip["samplers"].append({"input": times, "output": accessor(values, kind), "interpolation": "LINEAR"})
        clip["channels"].append({"sampler": index, "target": {"node": i, "path": path}})

    track(indices["Root"], "translation", [translations[indices["Root"]]]*61, "VEC3")
    track(indices["Hips"], "translation", hips, "VEC3")
    for i, samples in rotations.items():
        track(i, "rotation", samples, "VEC4")
    data["animations"].append(clip)
    data["buffers"][0]["byteLength"] = len(binary)
    encoded = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("utf-8")
    encoded += b" " * (-len(encoded) % 4)
    output.write_bytes(struct.pack("<III", 0x46546c67, 2, 28+len(encoded)+len(binary))
                       + struct.pack("<I4s", len(encoded), b"JSON") + encoded
                       + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
