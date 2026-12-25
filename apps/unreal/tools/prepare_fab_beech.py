"""Prepare ulnkaa's Fab European beech GLB for the Unreal scenery importer.

Run with Python, NumPy and Pillow: prepare_fab_beech.py SOURCE.glb NEW_OUTPUT_DIR
Keep the source and generated files in the approved private asset workspace.
"""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from prepare_scenery import write_shape


def prepare(source, target):
    """Bake the Fab node hierarchy into one trunk-anchored mesh and four PNGs."""
    raw = source.read_bytes()
    magic, version, size, json_size, json_tag = struct.unpack_from("<4sIII4s", raw)
    bin_header = 20 + json_size
    bin_size, bin_tag = struct.unpack_from("<I4s", raw, bin_header)
    binary = memoryview(raw)[bin_header + 8:]
    if (magic, version, size, json_tag, bin_size, bin_tag) != (
        b"glTF", 2, len(raw), b"JSON", len(binary), b"BIN\0"
    ):
        raise ValueError(f"Expected an intact Fab glTF 2.0 binary: {source}")
    model = json.loads(raw[20:bin_header])

    def read(index, width):
        entry = model["accessors"][index]
        view = model["bufferViews"][entry["bufferView"]]
        dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[entry["componentType"]])
        offset = view.get("byteOffset", 0) + entry.get("byteOffset", 0)
        stride = view.get("byteStride", width * dtype.itemsize)
        return np.ndarray((entry["count"], width), dtype, binary, offset, (stride, dtype.itemsize))

    def geometry(index, parent):
        node = model["nodes"][index]
        world = parent @ np.asarray(node.get("matrix", np.eye(4).ravel())).reshape(4, 4).T
        if "mesh" in node:
            for primitive in model["meshes"][node["mesh"]]["primitives"]:
                yield primitive, world
        for child in node.get("children", ()):
            yield from geometry(child, world)

    scene = model["scenes"][model["scene"]]
    sections = []
    for index in scene["nodes"]:
        for primitive, world in geometry(index, np.eye(4)):
            paint = model["materials"][primitive["material"]]
            positions = read(primitive["attributes"]["POSITION"], 3) @ world[:3, :3].T + world[:3, 3]
            sections.append((primitive, paint, world, positions))
    bark, leaf = sorted(sections, key=lambda section: section[1].get("alphaMode") == "BLEND")

    # The Fab trunk's bottom ring marks the local ground point. The crown is
    # asymmetric, so centering the combined bounds would offset the trunk.
    trunk = bark[3]
    ground = trunk[:, 1].min()
    basal_ring = trunk[trunk[:, 1] <= ground + 0.0001]
    pivot = (basal_ring.min(axis=0) + basal_ring.max(axis=0)) / 2
    points = np.vstack([section[3] for section in (bark, leaf)])
    height = points[:, 1].max() - ground
    embed_depth = 0.01
    pivot[1] = ground + height * embed_depth
    width = np.ptp(points[:, (0, 2)], axis=0).max()
    extent = np.array([width, height * (1 - embed_depth), width])

    if any((folder / ".git").exists() for folder in target.resolve().parents):
        raise ValueError("Write the prepared beech to a new directory outside the repository.")
    target.mkdir(parents=True)
    textures, materials, parts = {}, {}, []

    def write_image(texture, filename, mode):
        image = model["images"][model["textures"][texture["index"]]["source"]]
        view = model["bufferViews"][image["bufferView"]]
        begin = view.get("byteOffset", 0)
        payload = binary[begin:begin + view["byteLength"]]
        with Image.open(BytesIO(payload)) as pixels:
            pixels.convert(mode).save(target / filename)
        textures[filename] = filename
        return filename

    for primitive, paint, world, positions in (bark, leaf):
        is_leaf = paint.get("alphaMode") == "BLEND"
        pbr = paint["pbrMetallicRoughness"]
        key = primitive["material"]
        materials[key] = {
            "role": "Foliage" if is_leaf else "Decorative",
            "canopyNormals": is_leaf,
            "doubleSided": paint.get("doubleSided", False),
            "alphaCutoff": 0.4 if is_leaf else None,
            "roughness": pbr["roughnessFactor"],
            "baseColor": pbr.get("baseColorFactor", [1, 1, 1, 1]),
            "texture": write_image(pbr["baseColorTexture"],
                                   "BranchBeech.png" if is_leaf else "WoodBeech.png",
                                   "RGBA" if is_leaf else "RGB"),
            "normal": write_image(paint["normalTexture"],
                                  "NormalBeechLeaf.png" if is_leaf else "NormalBeechBark.png", "RGB"),
        }

        attributes = primitive["attributes"]
        linear = world[:3, :3] / extent[:, None]
        normals = read(attributes["NORMAL"], 3) @ np.linalg.inv(linear)
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        # Keep the authoring tangent frame used by the baked normal maps.
        source_tangents = read(attributes["TANGENT"], 4)
        tangent = source_tangents[:, :3] @ linear.T
        tangent -= np.einsum("ij,ij->i", tangent, normals)[:, None] * normals
        tangent /= np.linalg.norm(tangent, axis=1)[:, None]
        tangents = np.column_stack((tangent, source_tangents[:, 3]))

        parts.append({
            "material": key, "tangents": tangents.astype("<f4").ravel().tolist(),
            "positions": ((positions - pivot) / extent).astype("<f4").ravel().tolist(),
            "normals": normals.astype("<f4").ravel().tolist(),
            "indices": read(primitive["indices"], 1).ravel().tolist(),
            "uvs": read(attributes["TEXCOORD_0"], 2).ravel().tolist(),
            "colors": [1.0] * (4 * len(positions)),
        })

    metadata = {"copyright": "ulnkaa, Fab Standard License",
                "extras": {"sourceSha256": sha256(raw).hexdigest()}}
    write_shape(target / "Beech.gltf", {"parts": parts, "metadata": metadata}, materials, textures, set())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.target)
