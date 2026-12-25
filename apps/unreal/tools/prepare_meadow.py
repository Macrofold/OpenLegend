"""Package selected source meadow meshes and their photographed cutouts for Unreal."""

import argparse
import json
from math import cos, radians, sin
from pathlib import Path
import shutil
import struct
import sys

from PIL import Image

from prepare_scenery import vectors, write_shape

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from asset_workspace import external_output


def read_accessor(model, binary, index, components):
    entry = model["accessors"][index]
    view = model["bufferViews"][entry["bufferView"]]
    values = {5123: "H", 5125: "I", 5126: "f"}[entry["componentType"]]
    stride = struct.calcsize(values) * components
    offset = view.get("byteOffset", 0) + entry.get("byteOffset", 0)
    if view.get("byteStride", stride) != stride:
        raise ValueError("Expected tightly packed meadow source geometry.")
    return struct.unpack_from(f"<{entry['count'] * components}{values}", binary, offset)


def append_mesh(part, model, binary, node, heading, offset):
    """Append the original surface and texture coordinates at a placed plant root."""
    # The source nodes' translations lay out the specimens for display. The
    # local X/Z origin belongs to each plant, so retain it when placing clumps.
    if set(node) - {"name", "mesh", "translation"}:
        raise ValueError(f"Unsupported transform on {node['name']}.")
    primitive, = model["meshes"][node["mesh"]]["primitives"]
    attrs = primitive["attributes"]
    positions = read_accessor(model, binary, attrs["POSITION"], 3)
    normals = read_accessor(model, binary, attrs["NORMAL"], 3)
    texcoords = read_accessor(model, binary, attrs["TEXCOORD_0"], 2)
    indices = read_accessor(model, binary, primitive["indices"], 1)
    bottom = min(positions[1::3])
    first = len(part["positions"]) // 3
    c, s = cos(radians(heading)), sin(radians(heading))
    dx, dz = offset
    for x, y, z in vectors(positions, 3):
        part["positions"].extend((c * x + s * z + dx, y - bottom, -s * x + c * z + dz))
    for x, y, z in vectors(normals, 3):
        part["normals"].extend((c * x + s * z, y, -s * x + c * z))
    part["uvs"].extend(texcoords)
    part["indices"].extend(first + i for i in indices)
    part["colors"].extend([1.0] * (len(positions) // 3 * 4))


def prepare_variant(source_root, output_root, variant):
    source = source_root / variant["source"]
    directory = variant["directory"]
    if Path(directory).name != directory or directory == "..":
        raise ValueError("Meadow outputs must be direct children of the selected workspace.")
    output = output_root / directory
    name = variant["name"]
    model = json.loads((source / variant["gltf"]).read_text(encoding="utf-8"))
    buffer, = model["buffers"]
    binary = (source / buffer["uri"]).read_bytes()
    nodes = {node["name"]: node for node in model["nodes"]}
    part = {key: [] for key in ("positions", "normals", "uvs", "indices", "colors")}
    part["material"] = "leaf"
    for plant in variant["plants"]:
        node = nodes[plant["node"]]
        append_mesh(part, model, binary, node, plant.get("heading", 0), plant.get("offset", (0, 0)))

    source_material, = model["materials"]
    pbr = source_material["pbrMetallicRoughness"]

    def texture_path(slot):
        texture = model["textures"][slot["index"]]
        return source / model["images"][texture["source"]]["uri"]

    output.mkdir(parents=True, exist_ok=False)
    color_filename = f"MeadowMask{name}.png"
    normal_source = texture_path(source_material["normalTexture"])
    normal_filename = f"MeadowNormal{name}{normal_source.suffix}"
    with Image.open(texture_path(pbr["baseColorTexture"])) as diffuse:
        with Image.open(source / variant["opacity"]) as opacity:
            # Poly Haven stores linear 16-bit cutouts separately from sRGB color.
            # Converting straight to L would clip intermediate coverage to white.
            if opacity.mode not in {"I", "I;16"} or opacity.size != diffuse.size:
                raise ValueError(f"Expected a 16-bit opacity map matching {name}'s albedo.")
            alpha = opacity.convert("I").point(lambda value: value / 257).convert("L")
        rgba = diffuse.convert("RGBA")
    rgba.putalpha(alpha)
    rgba.save(output / color_filename)
    shutil.copyfile(normal_source, output / normal_filename)

    # Share a height scale across the clump. A shorter sprout should bend less
    # than a tall stalk in the same patch, even though they share one instance.
    height = max(part["positions"][1::3])
    material = {"baseColor": [1, 1, 1, 1], "role": "Foliage", "canopyNormals": True,
                "doubleSided": True, "texture": "color", "normal": "normal",
                "roughness": variant["roughness"], "alphaCutoff": variant["cutoff"], "windScale": 1 / height}
    shape = {"parts": [part], "metadata": {"copyright": variant["credit"]}}
    gltf = output / f"{name}.gltf"
    write_shape(gltf, shape, {"leaf": material}, {"color": color_filename, "normal": normal_filename}, set())
    return {
        "file": str(gltf),
        "bounds": {
            "min": [min(part["positions"][i::3]) for i in range(3)],
            "max": [max(part["positions"][i::3]) for i in range(3)],
        },
        "triangles": len(part["indices"]) // 3,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Meadow source recipe beside the downloaded source folders")
    parser.add_argument("output", type=Path, help="External directory for prepared Unreal imports")
    args = parser.parse_args()
    variants = json.loads(args.manifest.read_text(encoding="utf-8"))
    output = external_output(args.output)
    result = [prepare_variant(args.manifest.parent, output, variant) for variant in variants]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
