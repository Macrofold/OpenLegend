"""Prepare selected CC0 understory plants for Unreal's scenery importer.

Run with Python, NumPy and Pillow: prepare_thicket.py SOURCES OUTPUT [shrub-a ...]
SOURCES contains each Poly Haven glTF bundle and its 1K opacity image as
alpha.png, and each uncompressed Tevy glTF bundle in <slug>/decoded/.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from prepare_scenery import write_shape

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from asset_workspace import external_output


# The source scenes show alternatives in rows. Use their individual
# rooted meshes and bring the small stems together at their botanical scale.
# Each placement is the authored node, an X/Z offset in source metres and yaw degrees.
PLANTS = {
    "shrub-a": ("shrub_02", 1., [("shrub_02_a", 0., 0., 0.)]),
    "shrub-b": ("fern_02", 1., [("fern_02_b", 0., 0., 0.)]),
    "shrub-c": ("spreading-thornbush", .62, [("spreading_shrub", 0., 0., 0.)]),
    "shrub-d": ("shrub_sorrel_01", 1.5, [
        ("shrub_sorrel_01_d", 0., 0., 18.),
        ("shrub_sorrel_01_b", -.063, .031, 83.),
        ("shrub_sorrel_01_c", .066, -.019, 151.),
        ("shrub_sorrel_01_e", .019, .075, 203.),
        ("shrub_sorrel_01_a", -.013, -.073, 296.),
        ("shrub_sorrel_01_k", .049, .046, 115.),
    ]),
    "shrub-e": ("hazel-shrub", .44, [
        ("leaves", 0., 0., 0.),
        ("stems", 0., 0., 0.),
        ("stool", 0., 0., 0.),
    ]),
    "shrub-f": ("shrub_03", 1., [
        ("shrub_03_a", 0., 0., 7.),
        ("shrub_03_b", -.106, .076, 85.),
        ("shrub_03_c", .119, .056, 149.),
        ("shrub_03_d", .058, -.112, 221.),
        ("shrub_03_c", -.076, -.09, 304.),
    ]),
}

COMPONENTS = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def rotation(quat):
    x, y, z, w = quat
    return np.array([
        [1 - 2 * (y*y + z*z), 2 * (x*y - z*w), 2 * (x*z + y*w)],
        [2 * (x*y + z*w), 1 - 2 * (x*x + z*z), 2 * (y*z - x*w)],
        [2 * (x*z - y*w), 2 * (y*z + x*w), 1 - 2 * (x*x + y*y)],
    ])


def materials_for(model, source, target, name, keys, alpha_file):
    """Write the referenced textures once per slot and map source paints to scenery roles."""
    textures, materials = {}, {}

    def write_image(info, role, mask=None):
        image = model["images"][model["textures"][info["index"]]["source"]]
        filename = f"{role}{name}{info['index']}.png"
        if filename not in textures:
            with Image.open(source.parent / image["uri"]) as pixels:
                if mask:
                    pixels = pixels.convert("RGBA")
                    with Image.open(mask) as opacity:
                        alpha = (np.asarray(opacity, dtype=np.uint32) + 128) // 257
                    pixels.putalpha(Image.fromarray(alpha.astype("u1")))
                pixels.save(target / filename)
            textures[filename] = filename
        return filename

    for key in keys:
        paint = model["materials"][key]
        pbr = paint["pbrMetallicRoughness"]
        foliage = paint.get("alphaMode") == "MASK"
        base_color = pbr.get("baseColorTexture")
        normal = paint.get("normalTexture")
        materials[key] = {
            "role": "Foliage" if foliage else "Decorative",
            "canopyNormals": foliage,
            "alphaCutoff": paint.get("alphaCutoff", .5) if foliage else None,
            "doubleSided": foliage or paint.get("doubleSided", False),
            "baseColor": pbr.get("baseColorFactor", [1, 1, 1, 1]),
            "roughness": pbr.get("roughnessFactor", .81),
            "texture": write_image(base_color, "Branch" if foliage else "Wood",
                                   alpha_file if foliage else None) if base_color else None,
            "normal": write_image(normal, "Normal") if normal else None,
        }
    return materials, textures


def prepare(sources, target, plant):
    """Bake the selected source nodes into one Y-up mesh with metres and root-local wind."""
    slug, scale, placements = PLANTS[plant]
    bundle = sources / slug
    alpha = bundle / "alpha.png"
    scanned = alpha.is_file()
    source = bundle / f"{slug}_1k.gltf" if scanned else bundle / "decoded" / f"{slug}.gltf"
    model = json.loads(source.read_text())
    buffer = (source.parent / model["buffers"][0]["uri"]).read_bytes()
    nodes = {node["name"]: node for node in model["nodes"] if "mesh" in node}

    def read(index):
        spec = model["accessors"][index]
        view = model["bufferViews"][spec["bufferView"]]
        dtype = np.dtype(COMPONENTS[spec["componentType"]])
        width = WIDTHS[spec["type"]]
        offset = view.get("byteOffset", 0) + spec.get("byteOffset", 0)
        stride = view.get("byteStride", width * dtype.itemsize)
        return np.ndarray((spec["count"], width), dtype, buffer, offset, (stride, dtype.itemsize))

    parts_by_material = defaultdict(list)
    for node_name, x, z, degrees in placements:
        node = nodes[node_name]
        angle = np.deg2rad(degrees) / 2.
        yaw = rotation((0., np.sin(angle), 0., np.cos(angle)))
        linear = yaw @ rotation(node.get("rotation", (0., 0., 0., 1.))) @ np.diag(node.get("scale", (1., 1., 1.)))
        # Scan translations lay out the alternatives. Tevy node translations
        # are part of the original assembly (including dequantization).
        origin = (x, 0., z) if scanned else node["translation"]
        for primitive in model["meshes"][node["mesh"]]["primitives"]:
            attr = primitive["attributes"]
            pos = (read(attr["POSITION"]) @ linear.T + origin) * scale
            normal = read(attr["NORMAL"]) @ np.linalg.inv(linear)
            normal /= np.linalg.norm(normal, axis=1)[:, None]
            color = np.ones((len(pos), 4))
            if "COLOR_0" in attr:
                color[:, :3] = read(attr["COLOR_0"])[:, :3]
            wind = .8 + .2 * read(attr["_WIND"])[:, 0] if "_WIND" in attr else np.ones(len(pos))
            uv = read(attr["TEXCOORD_0"]) if "TEXCOORD_0" in attr else np.zeros((len(pos), 2))
            indices = read(primitive["indices"]).ravel().astype(np.uint32)
            section = (pos, normal, uv, color, wind, indices)
            parts_by_material[primitive["material"]].append(section)

    points = np.concatenate([p[0] for group in parts_by_material.values() for p in group])
    ground = points[:, 1].min()
    height = points[:, 1].max() - ground
    # The Poly Haven nodes already mark the plant's root. Recover Tevy's root
    # from its lowest band rather than centering on an asymmetric crown.
    root = np.array([0., ground, 0.])
    if not scanned:
        basal = points[points[:, 1] <= ground + min(.025, height * .05)]
        root[[0, 2]] = np.mean([basal.min(axis=0)[[0, 2]], basal.max(axis=0)[[0, 2]]], axis=0)

    parts = []
    for material, sections in parts_by_material.items():
        pos, normals, uv, color, wind = map(np.concatenate, zip(*(section[:5] for section in sections)))
        pos -= root
        counts = [len(section[0]) for section in sections]
        offsets = np.cumsum([0, *counts[:-1]])
        indices = np.concatenate([section[5] + offset for section, offset in zip(sections, offsets)])
        parts.append({
            "material": material, "positions": pos.ravel(), "normals": normals.ravel(),
            "uvs": uv.ravel(), "colors": color.ravel(), "indices": indices,
            "wind": pos[:, 1] / height * wind,
        })

    name = "".join(word.capitalize() for word in plant.split("-"))
    target.mkdir(parents=True)
    materials, textures = materials_for(model, source, target, name, parts_by_material, alpha if scanned else None)
    write_shape(target / f"{name}.gltf", {"parts": parts}, materials, textures, set())
    dimensions = ", ".join(f"{size:.3f}" for size in np.ptp(points, axis=0))
    print(f"{name}: {dimensions} m XYZ, {sum(len(part['indices']) for part in parts) // 3} triangles")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("plants", nargs="*", metavar="PLANT", help=", ".join(PLANTS))
    options = parser.parse_args()
    output = external_output(options.output)
    for plant in options.plants or PLANTS:
        if plant not in PLANTS:
            parser.error(f"Unknown plant: {plant}")
        prepare(options.sources, output / plant, plant)


if __name__ == "__main__":
    main()
