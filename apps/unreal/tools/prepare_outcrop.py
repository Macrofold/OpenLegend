"""Prepare the selected Poly Haven glTF scans for the private landscape cook."""

import argparse
import json
from math import hypot
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))


# The glTF scene lays the talus specimens out as a catalog. Select the real
# specimens by node name and discard their catalog positions during centering.
FORMS = (
    ("A", "coastal_cliff_02", "coastal_cliff_02_LOD0", 70_000),
    ("B", "rock_face_02", "rock_face_02", None),
    ("C", "rock_face_01", "rock_face_01", None),
    ("D", "rock_moss_set_02", "rock_moss_set_02_rock10", None),
    ("E", "rock_moss_set_02", "rock_moss_set_02_rock13", None),
    ("F", "rock_moss_set_02", "rock_moss_set_02_rock09", None),
)

# Two decaying wood shapes and the flatter specimens in the mossy set.
# Keep the common buried pivot and unit plan span for slope placement.
FLOOR = (
    ("Trunk", "dead_tree_trunk", "dead_tree_trunk", 12_000),
    ("Stump", "tree_stump_01", "tree_stump_01", 14_000),
    *((f"Moss{i}", "rock_moss_set_01", f"rock_moss_set_01_rock{i:02d}", None)
      for i in (1, 2, 5, 6)),
)


def read_scan(path, node_name=None):
    """Find one primitive and its external geometry buffer without reading the mesh."""
    model = json.loads(path.read_text(encoding="utf-8"))
    nodes = model["nodes"]
    node, = nodes if node_name is None else [node for node in nodes if node["name"] == node_name]
    primitive, = model["meshes"][node["mesh"]]["primitives"]
    buffer, = model["buffers"]
    return model, node, primitive, path.parent / buffer["uri"]


def read_accessor(model, binary, index):
    field = model["accessors"][index]
    view = model["bufferViews"][field["bufferView"]]
    component = {5123: "H", 5125: "I", 5126: "f"}[field["componentType"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[field["type"]]
    offset = view.get("byteOffset", 0) + field.get("byteOffset", 0)
    return struct.unpack_from(f"<{field['count'] * width}{component}", binary, offset)


def reduce_in_blender(source, output, target):
    """Collapse the dense cliff scan offline, preserving loop UVs."""
    import bpy

    bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=True)
    mesh, = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
    bpy.context.view_layer.objects.active = mesh
    mesh.data.calc_loop_triangles()
    modifier = mesh.modifiers.new(name="Cliff triangle budget", type="DECIMATE")
    modifier.ratio = min(1, target / len(mesh.data.loop_triangles))
    modifier.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLTF_SEPARATE",
                              use_selection=True, export_materials="NONE")


def write_form(stem, source, node_name, target, destination, scratch, blender):
    """Read the scan once, normalize its bounds and write an Unreal import with local maps."""
    from prepare_scenery import write_shape

    source_model, source_node, source_primitive, source_buffer = read_scan(source, node_name)
    source_material = source_model["materials"][source_primitive["material"]]
    if target is None:
        model, primitive, buffer = source_model, source_primitive, source_buffer
    else:
        reduced = scratch / "reduced.gltf"
        subprocess.run(
            [str(blender), "--background", "--factory-startup", "--python-exit-code", "1",
             "--python", str(Path(__file__).resolve()), "--", "--decimate", str(source),
             str(reduced), str(target)],
            check=True, env={**os.environ, "TMPDIR": str(scratch)},
        )
        model, _, primitive, buffer = read_scan(reduced)

    binary = buffer.read_bytes()
    attributes = primitive["attributes"]
    positions = read_accessor(model, binary, attributes["POSITION"])
    normals = read_accessor(model, binary, attributes["NORMAL"])
    uvs = read_accessor(model, binary, attributes["TEXCOORD_0"])
    indices = read_accessor(model, binary, primitive["indices"])
    lower = [min(positions[axis::3]) for axis in range(3)]
    upper = [max(positions[axis::3]) for axis in range(3)]
    extents = [high - low for low, high in zip(lower, upper)]
    span = max(extents[0], extents[2])
    # Keep the plan proportions on the unit import. Placement chooses a
    # horizontal span and restores the scan's height-to-span ratio separately.
    scales = (span, extents[1], span)
    origin = ((upper[0] + lower[0]) / 2, lower[1] + extents[1] * .15, (upper[2] + lower[2]) / 2)
    normalized = [(value - origin[i % 3]) / scales[i % 3] for i, value in enumerate(positions)]
    # Transform normals by the inverse transpose of the position transform.
    corrected_normals = []
    for x, y, z in zip(normals[::3], normals[1::3], normals[2::3]):
        normal = (x * span, y * extents[1], z * span)
        length = hypot(*normal)
        corrected_normals.extend(component / length for component in normal)
    shape = {"parts": [{"material": "stone", "positions": normalized, "normals": corrected_normals,
                        "uvs": uvs, "colors": (1, 1, 1, 1) * (len(positions) // 3), "indices": indices}]}
    destination.mkdir(parents=True)

    def copy_map(slot, label):
        image = source_model["images"][source_model["textures"][slot["index"]]["source"]]
        path = source.parent / image["uri"]
        name = stem + label + path.suffix
        shutil.copyfile(path, destination / name)
        return name

    pbr = source_material["pbrMetallicRoughness"]
    textures = {"base": copy_map(pbr["baseColorTexture"], "Base"),
                "normal": copy_map(source_material["normalTexture"], "Normal")}
    # The warmer moss set sits beside cool limestone. Balance the stone
    # in linear colour without altering its scan or the deadwood maps.
    tint = [.69, .94, 1, 1] if stem.startswith("Moss") else [1, 1, 1, 1]
    materials = {"stone": {"role": "Decorative", "baseColor": tint, "canopyNormals": False,
                           "texture": "base", "normal": "normal",
                           "doubleSided": source_material.get("doubleSided", False), "windScale": 0}}
    output = destination / f"{stem}.gltf"
    write_shape(output, shape, materials, textures, set())
    # The shared scenery writer supports a roughness factor. Attach the scan's
    # native map as well. The existing zero metallic factor keeps the stone dielectric.
    gltf = json.loads(output.read_text(encoding="utf-8"))
    roughness = copy_map(pbr["metallicRoughnessTexture"], "Roughness")
    gltf["materials"][0]["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {
        "index": len(gltf["textures"]),
    }
    gltf["textures"].append({"source": len(gltf["images"])})
    gltf["images"].append({"uri": roughness})
    output.write_text(json.dumps(gltf), encoding="utf-8")
    source_scale = source_node.get("scale", [1, 1, 1])
    return {
        "source_node": node_name,
        "triangles": len(indices) // 3,
        "source_dimensions_m_x_y_z": [extent * scale for extent, scale in zip(extents, source_scale)],
        "normalized_dimensions_m_x_y_z": [extent / scale for extent, scale in zip(extents, scales)],
        "unreal_instance_z_scale_at_one_metre_plan_span": extents[1] / span,
    }


def main():
    if "--decimate" in sys.argv:
        source, output, target = sys.argv[sys.argv.index("--decimate") + 1:]
        reduce_in_blender(Path(source), Path(output), int(target))
        return
    from asset_workspace import external_output

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="Directory containing the exact Poly Haven glTF source bundles")
    parser.add_argument("destination", type=Path, help="External directory for the individual mesh folders")
    parser.add_argument("--forest-floor", action="store_true", help="Prepare the 2K timber and mossy stones instead of the 4K cliffs")
    parser.add_argument("--blender", type=Path, required=True, help="Blender 5.2.2 executable")
    parser.add_argument("--scratch", type=Path, required=True, help="External parent directory for temporary conversion files")
    args = parser.parse_args()
    output = external_output(args.destination)
    with TemporaryDirectory(prefix="outcrop-", dir=external_output(args.scratch)) as temp:
        results = {}
        for key, asset, node, target in FLOOR if args.forest_floor else FORMS:
            name = key.lower() if args.forest_floor else f"stone-{key.lower()}"
            stem = key if args.forest_floor else "Stone" + key
            size = "2k" if args.forest_floor else "4k"
            source = args.sources / asset / f"{asset}_{size}.gltf"
            results[name] = write_form(stem, source, node, target, output / name,
                                       Path(temp), args.blender)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
