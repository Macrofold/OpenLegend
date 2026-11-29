"""Bake opt-in combat pose clips into a copy of an existing released GLB."""

import json
import math
import struct
from pathlib import Path

ZERO = (0.0, 0.0, 0.0)
IDENTITY = (0.0, 0.0, 0.0, 1.0)


def add(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def scale(vector, amount):
    return tuple(value * amount for value in vector)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])


def length(vector):
    return math.sqrt(dot(vector, vector))


def unit(vector):
    return scale(vector, 1 / length(vector))


def multiply(a, b):
    xyz = add(add(scale(a[:3], b[3]), scale(b[:3], a[3])), cross(a, b))
    return unit((*xyz, a[3]*b[3] - dot(a[:3], b[:3])))


def inverse(q):
    return (*scale(q[:3], -1), q[3])


def rotate(q, direction):
    intermediate = scale(cross(q, direction), 2)
    return add(direction, add(scale(intermediate, q[3]), cross(q, intermediate)))


def turn(a, b):
    a, b = unit(a), unit(b)
    cosine = dot(a, b)
    if cosine <= -0.999999:
        axis = min(((1, 0, 0), (0, 1, 0), (0, 0, 1)), key=lambda v: abs(dot(v, a)))
        return (*unit(cross(a, axis)), 0.0)
    return unit((*cross(a, b), 1 + cosine))


class Rig:
    def __init__(self, model, binary):
        self.nodes = model["nodes"]
        self.parents = {child: i for i, node in enumerate(self.nodes) for child in node.get("children", [])}
        self.names = {node.get("name"): i for i, node in enumerate(self.nodes)}
        self.local = [{"translation": node.get("translation", ZERO),
                       "rotation": unit(node.get("rotation", IDENTITY)),
                       "scale": node.get("scale", (1, 1, 1))[0]} for node in self.nodes]
        (idle,) = (animation for animation in model["animations"] if animation["name"] == "Idle")
        for channel in idle["channels"]:
            node = channel["target"]["node"]
            field = channel["target"]["path"]
            accessor = model["accessors"][idle["samplers"][channel["sampler"]]["output"]]
            view = model["bufferViews"][accessor["bufferView"]]
            if accessor["componentType"] != 5126 or "sparse" in accessor or "matrix" in self.nodes[node]:
                raise ValueError("Combat posing requires ordinary baked joint transforms.")
            at = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
            values = struct.unpack_from("<4f" if field == "rotation" else "<3f", binary, at)
            if field == "scale" and max(values) - min(values) > 1e-5:
                raise ValueError(f"Bake uniform scale on {self.nodes[node]['name']} before posing combat.")
            self.local[node][field] = unit(values) if field == "rotation" else values[0] if field == "scale" else values

    def world(self, bone):
        local = self.local[bone]
        parent = self.parents.get(bone)
        if parent is None:
            return local["translation"], local["rotation"], local["scale"]
        point, rotation, size = self.world(parent)
        return (add(point, rotate(rotation, scale(local["translation"], size))),
                multiply(rotation, local["rotation"]), size * local["scale"])

    def set_world_orientation(self, bone, rotation):
        parent = self.parents.get(bone)
        self.local[bone]["rotation"] = rotation if parent is None else multiply(inverse(self.world(parent)[1]), rotation)

    def orient(self, bone, tip, direction, weight=1):
        at, rotation, _ = self.world(bone)
        current = add(self.world(tip)[0], scale(at, -1))
        chosen = add(scale(unit(current), 1 - weight), scale(unit(direction), weight))
        self.set_world_orientation(bone, multiply(turn(current, chosen), rotation))

    def plant(self, chain, original):
        upper, knee, foot = chain
        start, old_knee, end = (original[joint][0] for joint in chain)
        first = length(add(old_knee, scale(start, -1)))
        second = length(add(end, scale(old_knee, -1)))
        at = self.world(upper)[0]
        direct = add(end, scale(at, -1))
        axis = unit(direct)
        distance = min(length(direct), first + second)
        offset = (first * first - second * second + distance * distance) / (2 * distance)
        bend = add(old_knee, scale(start, -1))
        bend = add(bend, scale(axis, -dot(axis, bend)))
        hinge = add(scale(axis, offset), scale(unit(bend), math.sqrt(max(0, first * first - offset * offset))))
        self.orient(upper, knee, hinge)
        self.orient(knee, foot, add(direct, scale(hinge, -1)))
        self.set_world_orientation(foot, original[foot][1])

    def apply(self, pose, weight, height):
        if weight == 0:
            return
        chains = [tuple(self.names[name] for name in chain) for chain in pose.get("plantedLegs", [])]
        original = {bone: self.world(bone) for chain in chains for bone in chain}
        if "lower" in pose:
            hip = self.names[pose["lower"][0]]
            _, orientation, size = self.world(self.parents[hip])
            shift = rotate(inverse(orientation), (0, -height * pose["lower"][1] * weight / size, 0))
            self.local[hip]["translation"] = add(self.local[hip]["translation"], shift)
        for chain in chains:
            self.plant(chain, original)
        for start, tip, direction in pose.get("aim", []):
            self.orient(self.names[start], self.names[tip], direction, weight)


def bake(source: Path, output: Path, gestures, height):
    """Retain every original channel and append only the trial's authored poses."""
    output = output.resolve()
    if any((parent / ".git").exists() for parent in output.parents):
        raise ValueError("Write prepared combat art outside Git checkouts.")
    data = source.read_bytes()
    if data[:8] != b"glTF\x02\0\0\0":
        raise ValueError(f"Expected a released GLB at {source}.")
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    model = json.loads(data[20:end])
    binary = bytearray(data[end + 8:])
    if len(model["buffers"]) != 1 or model["buffers"][0].get("uri"):
        raise ValueError("Expected one embedded buffer in the released combat model.")

    def add_accessor(values, size):
        offset = len(binary)
        binary.extend(struct.pack(f"<{len(values)}f", *values))
        views = model["bufferViews"]
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(binary) - offset})
        accessor = {"bufferView": len(views)-1, "componentType": 5126, "count": len(values)//size,
                    "type": "SCALAR" if size == 1 else f"VEC{size}"}
        if size == 1:
            accessor.update(min=[values[0]], max=[values[-1]])
        model["accessors"].append(accessor)
        return len(model["accessors"])-1

    rig = Rig(model, binary)
    original = rig.local
    joints = sorted({bone for skin in model["skins"] for bone in skin["joints"]})
    for name, pose in gestures.items():
        if any(clip["name"] == name for clip in model["animations"]):
            raise ValueError(f"Trial gesture {name} would replace a released clip.")
        phases = [i / 8 for i in range(9)]
        time = add_accessor([phase * pose["seconds"] for phase in phases], 1)
        sampled = []
        for phase in phases:
            rig.local = [dict(local) for local in original]
            rig.apply(pose, phase * phase * (3 - 2 * phase), height)
            sampled.append(rig.local)
        animation = {"name": name, "channels": [], "samplers": []}
        for bone in joints:
            for field, size in [("translation", 3), ("rotation", 4)]:
                values = [value for frame in sampled for value in frame[bone][field]]
                sampler = len(animation["samplers"])
                animation["samplers"].append({"input": time, "output": add_accessor(values, size), "interpolation": "LINEAR"})
                animation["channels"].append({"sampler": sampler, "target": {"node": bone, "path": field}})
        model["animations"].append(animation)
    model["buffers"][0]["byteLength"] = len(binary)
    header = json.dumps(model, separators=(",", ":"), allow_nan=False).encode()
    header += b" " * (-len(header) % 4)
    with output.open("xb") as file:
        file.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(binary), len(header), b"JSON"))
        file.write(header)
        file.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        file.write(binary)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("fit", type=Path)
    parser.add_argument("appearance")
    parser.add_argument("height", type=float)
    args = parser.parse_args()
    fit = json.loads(args.fit.read_text(encoding="utf-8"))[args.appearance]
    bake(args.source, args.output, fit["gestures"], args.height)
