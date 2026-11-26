"""Translate the released, normalized scenery meshes to glTF for Unreal's stock importer."""

import json
from pathlib import Path
import struct
import sys
import zlib


def write_texture(path, pixels):
    width, height = pixels["width"], pixels["height"]
    rgba = bytes(pixels["rgba"])
    stride = width * 4
    if len(rgba) != stride * height:
        raise ValueError("Invalid RGBA scenery texture dimensions.")

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    rows = b"".join(b"\0" + rgba[i:i + stride] for i in range(0, len(rgba), stride))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
                     chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def write_shape(path, shape, materials, textures, opaque_textures):
    data = bytearray()
    views, accessors, primitives, paints, images = [], [], [], [], []
    material_indices, texture_indices = {}, {}

    def accessor(values, size, kind, component, bounds=False):
        offset = len(data)
        data.extend(struct.pack(f"<{len(values)}{'I' if component == 5125 else 'f'}", *values))
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data) - offset})
        entry = {"bufferView": len(views) - 1, "componentType": component,
                 "count": len(values) // size, "type": kind}
        if bounds:
            entry.update(min=[min(values[i::size]) for i in range(size)],
                         max=[max(values[i::size]) for i in range(size)])
        accessors.append(entry)
        return len(accessors) - 1

    def material(key):
        if key in material_indices:
            return material_indices[key]
        source = materials[key]
        pbr = {"baseColorFactor": source["baseColor"], "metallicFactor": 0, "roughnessFactor": 1}
        # In the canopy release wood has no foliage treatment. Some bark uses a
        # masked material with a fully opaque texture; real cutouts must stay open.
        solid = not source["canopyNormals"] and (
            not source.get("alphaCutoff") or source.get("texture") in opaque_textures
        )
        role = "Solid" if solid else "Foliage"
        paint = {"name": f"{role}{len(paints)}", "pbrMetallicRoughness": pbr,
                 "doubleSided": source.get("doubleSided", False)}
        if source.get("alphaCutoff"):
            paint.update(alphaMode="MASK", alphaCutoff=source["alphaCutoff"])
        if texture := source.get("texture"):
            if texture not in texture_indices:
                texture_indices[texture] = len(images)
                images.append({"uri": textures[texture]})
            pbr["baseColorTexture"] = {"index": texture_indices[texture]}
        material_indices[key] = len(paints)
        paints.append(paint)
        return len(paints) - 1

    for part in shape["parts"]:
        attrs = {}
        for semantic, key, size, kind in (
            ("POSITION", "positions", 3, "VEC3"), ("NORMAL", "normals", 3, "VEC3"),
            ("TEXCOORD_0", "uvs", 2, "VEC2"), ("COLOR_0", "colors", 4, "VEC4"),
        ):
            attrs[semantic] = accessor(part[key], size, kind, 5126, semantic == "POSITION")
        # The selected scenery templates are bottom-anchored and one metre tall.
        # A second UV carries normalized height for wind without changing texture UVs.
        weights = [value for y, alpha in zip(part["positions"][1::3], part["colors"][3::4])
                   for value in (min(1, max(0, y)), alpha)]
        attrs["TEXCOORD_1"] = accessor(weights, 2, "VEC2", 5126)
        primitives.append({"attributes": attrs, "indices": accessor(part["indices"], 1, "SCALAR", 5125),
                           "material": material(part["material"])})
    binary = path.with_suffix(".bin")
    binary.write_bytes(data)
    gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0}], "meshes": [{"name": path.stem, "primitives": primitives}],
            "buffers": [{"uri": binary.name, "byteLength": len(data)}], "bufferViews": views,
            "accessors": accessors, "materials": paints}
    if images:
        gltf.update(images=images, textures=[{"source": i} for i in range(len(images))])
    path.write_text(json.dumps(gltf), encoding="utf-8")


def prepare(source, target):
    library = json.loads(source.read_text(encoding="utf-8"))
    target.mkdir()
    textures = {}
    opaque_textures = set()
    for number, (key, pixels) in enumerate(library["textures"].items()):
        texture = target / f"Texture{number}.png"
        write_texture(texture, pixels)
        textures[key] = texture.name
        if min(pixels["rgba"][3::4]) == 255:
            opaque_textures.add(key)
    files = {}
    for number, (appearance, shape) in enumerate(library["shapes"].items()):
        path = target / f"Scenery{number}.gltf"
        write_shape(path, shape, library["materials"], textures, opaque_textures)
        files[appearance] = str(path)
    return files


if __name__ == "__main__":
    print(json.dumps(prepare(Path(sys.argv[1]), Path(sys.argv[2]))))
