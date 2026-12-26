"""Translate the released, normalized scenery meshes to glTF for Unreal's stock importer."""

import json
from math import hypot, sin
from pathlib import Path
from random import Random
import shutil
import struct
import sys
import zlib

from crown import branch_texture, fir_sprays, woodland_crown
from felled import cut_wood, stumps, work_parts
from field_grass import meadow_blades, sward
from goods_pictures import pictures
from hearth import hearth
from work_sounds import work_sounds
from workshop import grounds, pieces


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

    def texture_slot(texture):
        if texture not in texture_indices:
            texture_indices[texture] = len(images)
            images.append({"uri": textures[texture]})
        return {"index": texture_indices[texture]}

    def material(key):
        if key in material_indices:
            return material_indices[key]
        source = materials[key]
        pbr = {"baseColorFactor": source["baseColor"], "metallicFactor": 0,
               "roughnessFactor": source.get("roughness", 1)}
        # In the canopy release wood has no foliage treatment. Some bark uses a
        # masked material with a fully opaque texture; real cutouts must stay open.
        solid = not source["canopyNormals"] and (
            not source.get("alphaCutoff") or source.get("texture") in opaque_textures
        )
        role = source.get("role", "Solid" if solid else "Foliage")
        paint = {"name": f"{role}{len(paints)}", "pbrMetallicRoughness": pbr,
                 "doubleSided": source.get("doubleSided", False)}
        if source.get("alphaCutoff"):
            paint.update(alphaMode="MASK", alphaCutoff=source["alphaCutoff"])
        if texture := source.get("texture"):
            pbr["baseColorTexture"] = texture_slot(texture)
        if normal := source.get("normal"):
            paint["normalTexture"] = texture_slot(normal)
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
        if "tangents" in part:
            attrs["TANGENT"] = accessor(part["tangents"], 4, "VEC4", 5126)
        # The selected scenery templates are bottom-anchored and one metre tall.
        # A second UV carries normalized height for wind without changing texture UVs.
        weight = materials[part["material"]].get("windScale", 1.)
        weights = [value for y, alpha in zip(part.get("wind", part["positions"][1::3]), part["colors"][3::4])
                   for value in (min(1, max(0, y * weight)), alpha)]
        attrs["TEXCOORD_1"] = accessor(weights, 2, "VEC2", 5126)
        primitives.append({"attributes": attrs, "indices": accessor(part["indices"], 1, "SCALAR", 5125),
                           "material": material(part["material"])})
    binary = path.with_suffix(".bin")
    binary.write_bytes(data)
    gltf = {"asset": {"version": "2.0", **shape.get("metadata", {})}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0}], "meshes": [{"name": path.stem, "primitives": primitives}],
            "buffers": [{"uri": binary.name, "byteLength": len(data)}], "bufferViews": views,
            "accessors": accessors, "materials": paints}
    if images:
        gltf.update(images=images, textures=[{"source": i} for i in range(len(images))])
    path.write_text(json.dumps(gltf), encoding="utf-8")


def vectors(values, size):
    return list(zip(*[iter(values)] * size))


def crown_tone(x, y, z, phase):
    return .87 + .13 * sin(15 * x + 12 * y + phase) * sin(13 * z - 11 * y)


def write_quiet_shape(path, source, atlases):
    """Convert a released single-node quiet scenery GLB, recovering the original full-resolution diffuse maps."""
    raw = memoryview(source.read_bytes())
    magic, version, size, json_size, json_tag = struct.unpack_from("<4sIII4s", raw)
    bin_header = 20 + json_size
    bin_size, bin_tag = struct.unpack_from("<I4s", raw, bin_header)
    if (magic, version, size, json_tag, bin_tag) != (b"glTF", 2, len(raw), b"JSON", b"BIN\0"):
        raise ValueError(f"Expected a glTF 2.0 binary scenery source: {source}")
    model = json.loads(bytes(raw[20:bin_header]))
    binary = raw[bin_header + 8:]
    node, = model["nodes"]
    scale = node.pop("scale", [1, 1, 1])
    node.pop("translation", None)
    # Every selected source has only translation and positive uniform scale,
    # which cancel when re-centering and normalizing its mesh.
    if set(node) - {"mesh", "name"} or not 0 < scale[0] == scale[1] == scale[2] or len(binary) != bin_size:
        raise ValueError(f"Unsupported quiet scenery export: {source}")
    mesh = model["meshes"][node["mesh"]]
    mesh["name"] = path.stem
    views, accessors = model["bufferViews"], model["accessors"]

    image_views = set()
    # Resolve by material, never by the order of the embedded GLB thumbnails.
    full = {}
    for paint in model["materials"]:
        slot = paint["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        full[model["textures"][slot]["source"]] = Path(atlases[paint["name"]])
    for index, image in enumerate(model["images"]):
        view = image.pop("bufferView")
        image_views.add(view)
        image.pop("mimeType")
        texture = path.with_name(f"{path.stem}Texture{index}.jpg")
        texture.write_bytes(full[index].read_bytes())
        image.update(name=texture.stem, uri=texture.name)

    data = bytearray()
    output_views, view_indices = [], {}

    def append_view(payload, target):
        data.extend(b"\0" * (-len(data) % 4))
        index = len(output_views)
        output_views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(payload), "target": target})
        data.extend(payload)
        return index

    for index, view in enumerate(views):
        if index not in image_views:
            offset = view.get("byteOffset", 0)
            view_indices[index] = append_view(binary[offset:offset + view["byteLength"]], view["target"])
    for entry in accessors:
        entry["bufferView"] = view_indices[entry["bufferView"]]

    def floats(index, size):
        entry = accessors[index]
        view = output_views[entry["bufferView"]]
        length = entry["count"] * size
        if entry["componentType"] != 5126 or entry.get("byteOffset", 0) or view["byteLength"] != 4 * length:
            raise ValueError(f"Expected packed float geometry in {source}")
        return struct.unpack_from(f"<{length}f", data, view["byteOffset"])

    def replace_floats(index, values):
        offset = output_views[accessors[index]["bufferView"]]["byteOffset"]
        struct.pack_into(f"<{len(values)}f", data, offset, *values)

    def append_accessor(values, size, kind, component=5126, bounds=False):
        index = len(accessors)
        code, target = ("H", 34963) if component == 5123 else ("f", 34962)
        view = append_view(struct.pack(f"<{len(values)}{code}", *values), target)
        entry = {"bufferView": view, "componentType": component, "count": len(values) // size, "type": kind}
        if bounds:
            entry.update(min=[min(values[i::size]) for i in range(size)],
                         max=[max(values[i::size]) for i in range(size)])
        accessors.append(entry)
        return index

    primitives = mesh["primitives"]
    positions = [accessors[part["attributes"]["POSITION"]] for part in primitives]
    low = [min(entry["min"][i] for entry in positions) for i in range(3)]
    high = [max(entry["max"][i] for entry in positions) for i in range(3)]
    width = max(high[0] - low[0], high[2] - low[2])
    extent = (width, high[1] - low[1], width)
    pivot = ((low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2)
    if any(paint["name"] == "tree_small_02_trunk" for paint in model["materials"]):
        # A crooked tree stands where its trunk meets the ground, which is this scan's
        # origin. Under the middle of its crown, people would cut and fell it beside itself.
        pivot = (0, low[1], 0)
    uv_transforms, grass_material, scan_leaves = {}, None, None
    for index, paint in enumerate(model["materials"]):
        name = paint["name"]
        role = {
            "grass_medium_01": "Foliage",
            "shrub_04": "Foliage",
            "tree_small_02_trunk": "Decorative",
            "tree_small_02_branches": "Decorative",
            "tree_small_02_leaves": "Foliage",
            "boulder_01.002": "Decorative",
            "fern_02.002": "Foliage",
        }[name]
        paint["name"] = f"{role}{index}"
        if name == "grass_medium_01":
            grass_material = index
            paint.update(alphaMode="MASK", alphaCutoff=0.33)
        if name == "tree_small_02_leaves":
            scan_leaves = index
        if index in (grass_material, scan_leaves):
            # These two scan atlases have RGB colour and black padding, without an alpha channel.
            paint.setdefault("extras", {})["scanBlackClip"] = True
        if paint.get("alphaMode") == "MASK":
            paint.setdefault("alphaCutoff", 0.5)
        pbr = paint["pbrMetallicRoughness"]
        pbr.setdefault("baseColorFactor", [1, 1, 1, 1])
        if name == "grass_medium_01":
            # Lift the backlit blades against the lighter ground. The black
            # padding is keyed out independently of this multiplier.
            paint["extras"]["meadow"] = True
        uv_transforms[index] = pbr["baseColorTexture"].pop("extensions", {}).get("KHR_texture_transform")

    for part in primitives:
        attrs = part["attributes"]
        position = attrs["POSITION"]
        vertices = [(value - pivot[i % 3]) / extent[i % 3]
                    for i, value in enumerate(floats(position, 3))]
        replace_floats(position, vertices)
        accessors[position].update(min=[min(vertices[i::3]) for i in range(3)],
                                   max=[max(vertices[i::3]) for i in range(3)])

        normal = attrs["NORMAL"]
        source_normals = floats(normal, 3)
        normals = []
        # The inverse transpose of the position normalization scales each
        # normal axis by its previous extent before restoring unit length.
        for x, y, z in zip(source_normals[0::3], source_normals[1::3], source_normals[2::3]):
            vector = (x * extent[0], y * extent[1], z * extent[2])
            length = hypot(*vector)
            normals.extend(value / length for value in vector)
        replace_floats(normal, normals)

        if transform := uv_transforms[part["material"]]:
            # Bake the branch atlas scale and offset into the base UVs.
            uv_scale = transform["scale"]
            uv_offset = transform["offset"]
            uv = attrs["TEXCOORD_0"]
            replace_floats(uv, [value * uv_scale[i % 2] + uv_offset[i % 2]
                                for i, value in enumerate(floats(uv, 2))])
        # Match the existing wind and opacity UVs, retaining texture alpha.
        heights = vertices[1::3]
        weights = [value for y in heights for value in (y, 1.0)]
        attrs["TEXCOORD_1"] = append_accessor(weights, 2, "VEC2")
        if part["material"] == grass_material:
            # Unreal combines both grass sections into one mesh. Make the
            # textured scan's neutral vertex color explicit beside the painted blades.
            attrs["COLOR_0"] = append_accessor([1.0] * (len(heights) * 4), 4, "VEC4")
        elif part["material"] == scan_leaves:
            # Follow the scanned leaf normals, with soft differences between the boughs.
            colors = []
            points = vectors(vertices, 3)
            for x, y, z in points:
                tone = crown_tone(x, y, z, 31)
                colors.extend((tone, tone, min(1, tone * 1.05), 1.0))
            attrs["COLOR_0"] = append_accessor(colors, 4, "VEC4")
        elif scan_leaves is not None:
            attrs["COLOR_0"] = append_accessor([1.0] * (len(heights) * 4), 4, "VEC4")

    if grass_material is not None:
        blades = meadow_blades()
        weights = [value for y in blades["positions"][1::3] for value in (y, 1.0)]
        material = len(model["materials"])
        model["materials"].append({"name": f"Foliage{material}", "doubleSided": True,
                                   "extras": {"meadow": True}, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1],
                                                            "metallicFactor": 0, "roughnessFactor": 1}})
        primitives.append({"material": material, "indices": append_accessor(blades["indices"], 1, "SCALAR", 5123),
                           "attributes": {"POSITION": append_accessor(blades["positions"], 3, "VEC3", bounds=True),
                                          "NORMAL": append_accessor(blades["normals"], 3, "VEC3"),
                                          "COLOR_0": append_accessor(blades["colors"], 4, "VEC4"),
                                          "TEXCOORD_0": append_accessor(blades["uvs"], 2, "VEC2"),
                                          "TEXCOORD_1": append_accessor(weights, 2, "VEC2")}})

    for key in ("extensionsUsed", "extensionsRequired"):
        if "KHR_texture_transform" in model.get(key, ()):
            model[key].remove("KHR_texture_transform")
            if not model[key]:
                del model[key]
    model["asset"].setdefault("copyright", "Poly Haven, CC0")
    output = path.with_suffix(".bin")
    output.write_bytes(data)
    model.update(buffers=[{"uri": output.name, "byteLength": len(data)}], bufferViews=output_views)
    path.write_text(json.dumps(model), encoding="utf-8")


def prepare(source, target, sources):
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
    extra_sources = sources["models"]
    # Keep the released trunk vertices for camera and pointer tests, but
    # replace the flat colour cutouts with fine alpha and branch structure.
    families = {"tree-broadleaf":59, "tree-birch":71, "tree-conifer":23}
    for name, seed in families.items():
        if name in sources["queryOnly"]:
            shape = library["shapes"][name]
            shape["parts"] = [part for part in shape["parts"]
                              if not library["materials"][part["material"]]["canopyNormals"]]
            continue
        texture = target / f"Branch{seed}.png"
        if seed == 23:
            shutil.copyfile(sources["atlases"]["firTwig"], texture)
        else:
            write_texture(texture, branch_texture(seed))
        textures[name] = texture.name
        for part in library["shapes"][name]["parts"]:
            finish = library["materials"][part["material"]]
            if finish["canopyNormals"]:
                finish.update(texture=name, alphaCutoff=.31, doubleSided=True, baseColor=[1, 1, 1, 1])
    for number, appearance in enumerate(library["shapes"] | extra_sources):
        path = target / f"Scenery{number}.gltf"
        if appearance in extra_sources:
            write_quiet_shape(path, Path(extra_sources[appearance]), sources["atlases"])
        else:
            shape = library["shapes"][appearance]
            if appearance in families:
                materials = library["materials"]
                wood, = [part for part in shape["parts"] if not materials[part["material"]]["canopyNormals"]]
                parts = []
                for part in shape["parts"]:
                    if part is wood:
                        parts.append(wood)
                    elif appearance == "tree-conifer":
                        parts.append(fir_sprays(part))
                    else:
                        leaves, twigs = woodland_crown(part, wood, families[appearance])
                        parts.append(leaves)
                        if twigs["indices"]:
                            materials["twigs"] = {"role": "Decorative", "canopyNormals": False,
                                                  "baseColor": [1, 1, 1, 1], "doubleSided": True}
                            parts.append({**twigs, "material": "twigs"})
                shape = {**shape, "parts": parts}
            write_shape(path, shape, library["materials"], textures, opaque_textures)
        files[appearance] = str(path)
    # Both companion meshes share the parent clump's masked foliage graph.
    # Their roots are at zero and their wind UVs refer to the smaller tuft.
    for key in ("lowGrass", "bloomGrass"):
        path = target / f"Scenery{len(files)}.gltf"
        patch = sward(flowers=key == "bloomGrass")
        patch["material"] = key
        paint = {"baseColor": [1, 1, 1, 1], "canopyNormals": True, "doubleSided": True, "windScale": 3.35}
        write_shape(path, {"parts": [patch]}, {key: paint}, {}, set())
        files[key] = str(path)
    # Models written by our own scripts share one paint. Keep them in the contact catalogue,
    # outside scatter and its placement rules.
    placed = {"station:campfire": hearth(False), "station:campfire#lit": hearth(True), **pieces(), **cut_wood()}
    ground = {**grounds(), **stumps(), **work_parts()}
    modeled = {}
    for number, (key, part) in enumerate((placed | ground).items()):
        path = target / f"Modeled{number}.gltf"
        write_shape(path, {"parts": [part]}, {"hearth": {"baseColor": [1, 1, 1, 1], "canopyNormals": False}}, {}, set())
        modeled[key] = str(path)

    # Adjacent slices of the volume's noise field share one filtered RG lookup.
    field = Random(957).randbytes(256 * 256)
    noise = target / "Draft.png"
    pixels = bytearray()
    for i, value in enumerate(field):
        x, y = i % 256, i // 256
        pixels.extend((value, field[((y + 17) % 256) * 256 + (x + 37) % 256], 0, 255))
    write_texture(noise, {"width": 256, "height": 256, "rgba": pixels})
    goods = {}
    for key, pixels in pictures().items():
        goods[key] = str(target / f"{key.removeprefix('item:')}.png")
        write_texture(Path(goods[key]), pixels)
    return {"scenery": files, "modeled": modeled, "grounds": list(ground), "draft": str(noise), "goods": goods,
            "sounds": {name: list(map(str, takes)) for name, takes in work_sounds(target).items()}}


if __name__ == "__main__":
    extra_sources = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
    print(json.dumps(prepare(Path(sys.argv[1]), Path(sys.argv[2]), extra_sources)))
