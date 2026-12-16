"""Garment visual inspection, 2D ruler-sheet, and ensemble turnaround helper.

IMPORTANT — PRODUCTION WEARABLE AUTHORING:
  All 3D clothing, footwear, cloaks, armor, and accessories for OpenLegend follow
  `docs/production-workflows/art-flows/wardrobe.md` using the generic modifier fitter
  `scripts/art/garment-fit.py` (which defaults to the pinned canonical body in
  `scripts/art/person_transfer/foundation-sources.json` and enforces `people.validate_body_family()`),
  `scripts/art/people.py` (`bind_surface`, `surface_skin_weights`, `hiddenRegions`, `bodyCompression`),
  and Unreal Engine 5 Mutable / MetaHuman Outfit / Chaos Cloth workflows. Do NOT use
  `mannequin` or `finish --conform-over` to author wearables. `views-sheet`, `inspect`,
  and `ensemble` remain reusable for 2D alignment ruler checks and Cycles clay/PBR boards.

Run from Blender 5.2+ in background mode:

  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \\
    --python scripts/art/garment-tool.py -- <subcommand> [options]

Subcommands:
  mannequin --out GLB [--height 1.80] [--arm-angle-deg 42]
      Export a calibrated anthropometric A-pose tailor's dress-form dummy used
      strictly as a fallback measurement gauge when no sculpted character body
      exists (never a shipped character body).

  views-sheet --out PNG --images IMG ... [--labels A,B,C,D] [--title TEXT]
      Stitch 2D orthographic reference views side-by-side with horizontal
      alignment ruler lines before spending 3D generation credits.

  inspect --in MODEL --out-dir DIR [--class torso|vest|trousers|cloak|boots]
          [--views FRONT,BACK,LEFT,RIGHT] [--mannequin GLB] [--underlayer GLB]
          [--benchmark GLB] [--label NAME] [--samples 24]
      Render GPU Cycles OptiX visual inspection boards (overview 2D-vs-Clay-vs-PBR,
      close-up cavity/opening & backface diagnostics, wireframe & on-body fit)
      plus a structural garment-report.json.

  finish --in MODEL --out GLB --height M --top-z M [options]
      Scale, hollow/preserve cavities, decimate or quad-retopo, align limbs to
      a real body armature, conform over underlayers, calibrate PBR, and export
      GLB / FBX / .blend / optional sim-shell (implemented in garment_finish.py).

  ensemble --mannequin BODY_GLB --garments G1 [G2 ...] --out-dir DIR [--benchmark GLB]
      Render full multi-garment Clay + PBR turntables on a fitting body, side-by-side
      scale/look benchmark views, and stature-scaled multi-layer close-ups.

All outputs are guarded by `scripts/asset_workspace.py` (`external_output`) so
asset payloads never enter Git (`docs/asset-workflow.md#where-files-belong`).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from asset_workspace import external_output  # noqa: E402

# Native Unreal Engine 5 desktop envelopes from docs/limits/3d-pixel-art.md (A3D02, A3D04, A3D05).
A3D_BUDGETS = {
    "skinned_character_triangles_max": 120_000,
    "garment_triangles_max": 15_000,
    "render_root_triangles_max": 250_000,
    "texture_edge_max": 4_096,
    "texture_pixels_max": 67_108_864,
    "materials_max": 16,
    "bytes_max": 128 * 1024 * 1024,
}

IMPORTER_HELPERS = "glTF_not_exported"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def model_format(path: Path) -> str:
    head = path.open("rb").read(32)
    if head.startswith(b"glTF"):
        return ".glb"
    if head.startswith(b"Kaydara FBX Binary"):
        return ".fbx"
    return path.suffix.lower()


def import_model(path: Path, prefix: str = "") -> list[bpy.types.Object]:
    before = set(bpy.context.scene.objects)
    suffix = model_format(path)
    if suffix in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path), anim_offset=0)
    elif suffix == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported model format: {path}")
    added = [o for o in bpy.context.scene.objects if o not in before]
    for obj in added:
        if any(c.name == IMPORTER_HELPERS for c in obj.users_collection):
            obj.hide_render = True
            obj.hide_viewport = True
        # Clear auto-assigned glTF animation actions (e.g. Head left 25) so animated body GLBs evaluate in bind rest pose.
        if obj.animation_data is not None:
            obj.animation_data.action = None
            for track in obj.animation_data.nla_tracks:
                track.mute = True
        if obj.type == "ARMATURE":
            obj.data.pose_position = "REST"
            for pb in obj.pose.bones:
                pb.location = (0.0, 0.0, 0.0)
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                pb.rotation_euler = (0.0, 0.0, 0.0)
                pb.scale = (1.0, 1.0, 1.0)
        if prefix:
            obj.name = f"{prefix}_{obj.name}"
    bpy.context.view_layer.update()
    return [
        o
        for o in added
        if not any(c.name == IMPORTER_HELPERS for c in o.users_collection)
    ]


def mesh_objects(objs: list[bpy.types.Object]) -> list[bpy.types.Object]:
    return [o for o in objs if o.type == "MESH" and not o.hide_render and "icosphere" not in o.name.lower()]


def world_bounds(meshes: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    deps = bpy.context.evaluated_depsgraph_get()
    pts: list[Vector] = []
    for obj in meshes:
        ev = obj.evaluated_get(deps)
        for c in ev.bound_box:
            pts.append(ev.matrix_world @ Vector(c))
    if not pts:
        return Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 0.0))
    low = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    high = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return low, high


def combined_world_mesh(meshes: list[bpy.types.Object]) -> tuple[np.ndarray, np.ndarray, list[bpy.types.Object]]:
    """Return concatenated world-space vertices (N,3) and triangle indices (M,3)."""
    deps = bpy.context.evaluated_depsgraph_get()
    all_v = []
    all_t = []
    offset = 0
    for obj in meshes:
        ev = obj.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        nv = len(me.vertices)
        if nv == 0:
            ev.to_mesh_clear()
            continue
        verts = np.empty(nv * 3, dtype=np.float64)
        me.vertices.foreach_get("co", verts)
        verts = verts.reshape(nv, 3)
        mat = np.array(ev.matrix_world, dtype=np.float64)
        verts_w = (verts @ mat[:3, :3].T) + mat[:3, 3]
        nt = len(me.loop_triangles)
        tris = np.empty(nt * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", tris)
        tris = tris.reshape(nt, 3) + offset
        all_v.append(verts_w)
        all_t.append(tris)
        offset += nv
        ev.to_mesh_clear()
    if not all_v:
        return np.zeros((0, 3), dtype=np.float64), np.zeros((0, 3), dtype=np.int32), meshes
    return np.vstack(all_v), np.vstack(all_t), meshes


# ---------------------------------------------------------------------------
# Calibrated 1.80 m A-pose tailoring mannequin (measurement gauge only)
# ---------------------------------------------------------------------------

def _add_loft_tube(
    bm: bmesh.types.BMesh,
    rings: list[tuple[Vector, Vector, Vector, float, float]],
    segments: int = 24,
    cap_start: bool = True,
    cap_end: bool = True,
) -> None:
    """Loft elliptical cross-section rings: (center, right_axis, fwd_axis, rx, ry)."""
    vert_rings = []
    for center, ax_r, ax_f, rx, ry in rings:
        ring_v = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            pt = center + ax_r * (math.cos(ang) * rx) + ax_f * (math.sin(ang) * ry)
            ring_v.append(bm.verts.new(pt))
        vert_rings.append(ring_v)
    for r0, r1 in zip(vert_rings[:-1], vert_rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    if cap_start and vert_rings:
        bm.faces.new(list(reversed(vert_rings[0])))
    if cap_end and vert_rings:
        bm.faces.new(vert_rings[-1])


def build_tailoring_mannequin(
    height: float = 1.80,
    arm_angle_deg: float = 42.0,
    elbow_forward_m: float = 0.0,
) -> tuple[bpy.types.Object, dict]:
    """Create a neutral anthropometric 1.80 m A-pose tailoring dress-form dummy.

    Facing -Y in Blender (+Z in glTF), soles at Z = 0, centered on X = 0.
    Measurements follow standard adult athletic-average proportions (1.80 m):
      - Neck base ~1.47 m (dia ~12.4 cm), shoulder acromion ~1.46 m (span ~43 cm)
      - Chest ~1.31 m (width ~33.5 cm, depth ~23.5 cm, ~96 cm circ)
      - Natural waist ~1.10 m (width ~28.5 cm, depth ~21.0 cm, ~80 cm circ)
      - Pelvis/hip ~0.92 m (width ~34.5 cm, depth ~23.0 cm, ~94 cm circ)
      - Crotch ~0.84 m, knee ~0.49 m, ankle ~0.085 m
      - A-pose arms sloped downward by `arm_angle_deg` from horizontal.
    """
    s = height / 1.80
    bm = bmesh.new()
    rx_axis = Vector((1.0, 0.0, 0.0))
    ry_axis = Vector((0.0, 1.0, 0.0))  # +Y is back, -Y is front

    # Torso + neck + head centerline (z, y_offset, rx_half_width, ry_half_depth)
    torso_stations = [
        (0.845, 0.005, 0.085, 0.085),   # perineum base
        (0.900, 0.010, 0.168, 0.115),   # lower hip / glute
        (0.960, 0.005, 0.172, 0.112),   # iliac / hip peak
        (1.030, 0.000, 0.152, 0.105),   # lower abdomen
        (1.100, -0.002, 0.142, 0.103),  # natural waist
        (1.200, -0.004, 0.158, 0.112),  # lower ribcage
        (1.310, -0.006, 0.172, 0.120),  # chest / pectoral
        (1.400, -0.004, 0.195, 0.108),  # upper chest / deltoid root
        (1.455, 0.002, 0.165, 0.085),   # shoulder top / trapezius
        (1.485, 0.005, 0.066, 0.064),   # neck base
        (1.565, 0.002, 0.058, 0.060),   # upper neck
        (1.610, -0.008, 0.072, 0.088),  # jaw
        (1.690, -0.005, 0.082, 0.102),  # head mid
        (1.765, 0.000, 0.070, 0.088),   # upper cranium
        (1.798, 0.002, 0.024, 0.028),   # crown cap
    ]
    torso_rings = [
        (Vector((0.0, y * s, z * s)), rx_axis, ry_axis, rx * s, ry * s)
        for z, y, rx, ry in torso_stations
    ]
    _add_loft_tube(bm, torso_rings, segments=32, cap_start=True, cap_end=True)

    # Arms in canonical A-pose (downward angle from horizontal)
    ang = math.radians(arm_angle_deg)
    landmarks = {
        "height_m": round(height, 4),
        "arm_angle_deg": arm_angle_deg,
        "neck_base_z": round(1.485 * s, 4),
        "shoulder_z": round(1.425 * s, 4),
        "shoulder_span_m": round(0.43 * s, 4),
        "chest_z": round(1.310 * s, 4),
        "waist_z": round(1.100 * s, 4),
        "hip_z": round(0.950 * s, 4),
        "crotch_z": round(0.845 * s, 4),
        "knee_z": round(0.490 * s, 4),
        "ankle_z": round(0.085 * s, 4),
        "wrists": [],
    }

    for side in (-1.0, 1.0):
        sh = Vector((side * 0.168 * s, 0.014 * s, 1.405 * s))
        arm_dir = Vector((side * math.cos(ang), -0.03, -math.sin(ang))).normalized()
        ax1 = Vector((0.0, 1.0, 0.0))
        ax2 = arm_dir.cross(ax1).normalized()
        ax1 = ax2.cross(arm_dir).normalized()
        # (dist_along_arm, radius_depth, radius_height)
        # Slightly slimmed inside-sleeve forearm gauge so clothed ensemble tests never show bare-elbow clip
        arm_stations = [
            (-0.025, 0.052, 0.056),  # deltoid root tucked into shoulder
            (0.045, 0.049, 0.052),   # deltoid cap
            (0.160, 0.039, 0.041),   # mid biceps
            (0.295, 0.031, 0.032),   # elbow
            (0.380, 0.031, 0.032),   # upper forearm
            (0.540, 0.026, 0.024),   # wrist
            (0.610, 0.033, 0.017),   # palm
            (0.680, 0.029, 0.014),   # fingers mid
            (0.710, 0.018, 0.009),   # rounded hand tip
        ]
        arm_rings = []
        for d, r1, r2 in arm_stations:
            # Optional natural anatomical forward elbow bend starting at real elbow (d > 0.25 m)
            fwd = 0.0
            if elbow_forward_m > 1e-4 and d > 0.25:
                t_el = min(1.0, (d - 0.25) / 0.35)
                fwd = -elbow_forward_m * (t_el * t_el) * s
            pt = sh + arm_dir * (d * s) + Vector((0.0, fwd, 0.0))
            arm_rings.append((pt, ax1, ax2, r1 * s, r2 * s))
        _add_loft_tube(bm, arm_rings, segments=20, cap_start=True, cap_end=True)
        wrist_fwd = -elbow_forward_m * (min(1.0, (0.540 - 0.25) / 0.35) ** 2) * s if elbow_forward_m > 1e-4 else 0.0
        wrist_pt = sh + arm_dir * (0.540 * s) + Vector((0.0, wrist_fwd, 0.0))
        landmarks["wrists"].append([round(wrist_pt.x, 4), round(wrist_pt.y, 4), round(wrist_pt.z, 4)])

    # Legs (slight natural A-stance separation so inner thighs stay distinct)
    for side in (-1.0, 1.0):
        leg_stations = [
            (0.920, side * 0.095, 0.004, 0.084, 0.088),  # hip joint root
            (0.820, side * 0.102, 0.002, 0.080, 0.082),  # upper thigh
            (0.660, side * 0.108, 0.000, 0.066, 0.068),  # mid thigh
            (0.490, side * 0.112, -0.004, 0.048, 0.050), # knee
            (0.350, side * 0.116, 0.006, 0.044, 0.046),  # calf peak (boot-shaft clearance)
            (0.180, side * 0.118, 0.004, 0.035, 0.037),  # lower shin (inside boot shaft)
            (0.085, side * 0.120, 0.002, 0.033, 0.035),  # ankle
            (0.035, side * 0.122, -0.026, 0.036, 0.078), # foot mid (inside boot vamp)
            (0.000, side * 0.122, -0.036, 0.035, 0.088), # sole
        ]
        leg_rings = [
            (Vector((x * s, y * s, z * s)), rx_axis, ry_axis, rx * s, ry * s)
            for z, x, y, rx, ry in leg_stations
        ]
        _add_loft_tube(bm, leg_rings, segments=24, cap_start=True, cap_end=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("TailoringMannequin")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True

    mat = bpy.data.materials.new("MannequinPlaster")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.52, 0.49, 0.46, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72
        bsdf.inputs["Metallic"].default_value = 0.0
    me.materials.append(mat)

    obj = bpy.data.objects.new("TailoringMannequin", me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj, landmarks


def cmd_mannequin(args: argparse.Namespace) -> int:
    out = external_output(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    clear_scene()
    obj, landmarks = build_tailoring_mannequin(args.height, args.arm_angle_deg, args.elbow_forward_m)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=str(out),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
    )
    meta_path = out.with_suffix(".landmarks.json")
    meta_path.write_text(json.dumps(landmarks, indent=2) + "\n")
    print(f"Mannequin written: {out} (height={args.height} m, arm_angle={args.arm_angle_deg} deg)")
    return 0


# ---------------------------------------------------------------------------
# Cycles OptiX studio rendering & board compositing
# ---------------------------------------------------------------------------

def configure_cycles_studio(scene: bpy.types.Scene, width: int, height: int, samples: int = 24) -> None:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2

    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    used_gpu = False
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            gpu_devs = [d for d in prefs.devices if d.type == backend]
            if gpu_devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                used_gpu = True
                break
        except Exception:
            continue
    if not used_gpu:
        scene.cycles.device = "CPU"

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    # Neutral studio world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.36, 0.37, 0.39, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out_n.inputs["Surface"])

    # Clean 3-point soft area lights (neutral daylight)
    lights = [
        ("KeyLight", (2.4, -2.6, 2.8), (52, 0, 42), 180.0, 1.8, (1.0, 0.98, 0.95)),
        ("FillLight", (-2.6, -2.0, 1.8), (65, 0, -52), 85.0, 2.4, (0.94, 0.97, 1.0)),
        ("RimLight", (0.2, 2.8, 2.6), (125, 0, 180), 110.0, 1.8, (0.98, 0.99, 1.0)),
        ("UnderBounce", (0.0, -1.0, -1.8), (155, 0, 0), 35.0, 2.5, (0.96, 0.96, 0.96)),
    ]
    for name, loc, rot_deg, energy, size, col in lights:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(lo)


def make_clay_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("DiagnosticClay")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.08
    ao.inputs["Color"].default_value = (0.64, 0.62, 0.60, 1.0)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.45
    mix.inputs[6].default_value = (0.64, 0.62, 0.60, 1.0)
    nt.links.new(ao.outputs["Color"], mix.inputs[6])
    nt.links.new(ao.outputs["AO"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_backface_diagnostic_material() -> bpy.types.Material:
    """Front faces = neutral cool grey; Back faces = bright red (exposes single-sided/inverted walls)."""
    mat = bpy.data.materials.new("BackfaceDiagnostic")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.58, 0.62, 0.66, 1.0)  # front face (OK)
    mix.inputs[7].default_value = (0.90, 0.14, 0.14, 1.0)  # back face (EXPOSED!)
    nt.links.new(geom.outputs["Backfacing"], mix.inputs["Factor"])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_wireframe_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("WireframeOverlay")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    wf = nt.nodes.new("ShaderNodeWireframe")
    wf.use_pixel_size = True
    wf.inputs["Size"].default_value = 1.15
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.72, 0.72, 0.74, 1.0)
    mix.inputs[7].default_value = (0.08, 0.12, 0.18, 1.0)
    nt.links.new(wf.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.65
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def render_image_array(scene: bpy.types.Scene, camera: bpy.types.Object, tmp_path: Path) -> np.ndarray:
    scene.camera = camera
    scene.render.filepath = str(tmp_path)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(tmp_path))
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = np.flipud(buf.reshape(h, w, 4)).copy()
    bpy.data.images.remove(img)
    return arr


def load_image_fit_tile(path: Path, tile_w: int, tile_h: int, bg_rgba=(0.24, 0.25, 0.27, 1.0)) -> np.ndarray:
    img = bpy.data.images.load(str(path))
    iw, ih = img.size[0], img.size[1]
    buf = np.empty(iw * ih * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    src = np.flipud(buf.reshape(ih, iw, 4)).copy()
    bpy.data.images.remove(img)
    # Letterbox/pillarbox with nearest-bilinear numpy resample
    scale = min(tile_w / iw, tile_h / ih)
    nw = max(1, int(round(iw * scale)))
    nh = max(1, int(round(ih * scale)))
    ys = np.linspace(0, ih - 1, nh)
    xs = np.linspace(0, iw - 1, nw)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    y1 = np.minimum(y0 + 1, ih - 1)
    x1 = np.minimum(x0 + 1, iw - 1)
    wy = (ys - y0)[:, None, None]
    wx = (xs - x0)[None, :, None]
    resized = (
        src[y0[:, None], x0[None, :]] * (1 - wy) * (1 - wx)
        + src[y0[:, None], x1[None, :]] * (1 - wy) * wx
        + src[y1[:, None], x0[None, :]] * wy * (1 - wx)
        + src[y1[:, None], x1[None, :]] * wy * wx
    )
    canvas = np.empty((tile_h, tile_w, 4), dtype=np.float32)
    canvas[:, :] = bg_rgba
    oy = (tile_h - nh) // 2
    ox = (tile_w - nw) // 2
    # Alpha composite over neutral studio background
    alpha = resized[:, :, 3:4]
    canvas[oy : oy + nh, ox : ox + nw, :3] = (
        resized[:, :, :3] * alpha + canvas[oy : oy + nh, ox : ox + nw, :3] * (1.0 - alpha)
    )
    canvas[oy : oy + nh, ox : ox + nw, 3] = 1.0
    return canvas


def save_rgba_png(arr: np.ndarray, out_path: Path) -> None:
    h, w = arr.shape[:2]
    img = bpy.data.images.new("BoardOut", width=w, height=h, alpha=True)
    clipped = np.clip(arr, 0.0, 1.0).astype(np.float32)
    img.pixels.foreach_set(np.flipud(clipped).reshape(-1))
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def render_banner_bar(text: str, width: int, height: int, tmp_path: Path, bg=(0.14, 0.15, 0.17)) -> np.ndarray:
    """Fast Workbench header label bar (works without PIL/fonts)."""
    label_scene = bpy.data.scenes.new("BannerScene")
    label_scene.render.engine = "BLENDER_WORKBENCH"
    label_scene.render.resolution_x = width
    label_scene.render.resolution_y = height
    label_scene.render.resolution_percentage = 100
    label_scene.display.shading.light = "FLAT"
    label_scene.display.shading.color_type = "OBJECT"
    wld = bpy.data.worlds.new("BannerWorld")
    wld.color = bg
    label_scene.world = wld

    curve = bpy.data.curves.new("BannerText", "FONT")
    curve.body = text
    curve.size = 0.12
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    tobj = bpy.data.objects.new("BannerText", curve)
    tobj.rotation_euler = (math.radians(90), 0.0, 0.0)
    tobj.color = (0.94, 0.95, 0.97, 1.0)
    label_scene.collection.objects.link(tobj)

    cam_d = bpy.data.cameras.new("BannerCam")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("BannerCam", cam_d)
    label_scene.collection.objects.link(cam)
    label_scene.camera = cam

    bpy.context.window.scene = label_scene
    bpy.context.view_layer.update()
    corners = [tobj.matrix_world @ Vector(c) for c in tobj.bound_box]
    span_x = max(c.x for c in corners) - min(c.x for c in corners)
    span_z = max(c.z for c in corners) - min(c.z for c in corners)
    cx = 0.5 * (max(c.x for c in corners) + min(c.x for c in corners))
    cz = 0.5 * (max(c.z for c in corners) + min(c.z for c in corners))
    aspect = width / max(1, height)
    cam_d.ortho_scale = max(span_x * 1.08, span_z * 1.45 * aspect)
    cam.location = (cx, -4.0, cz)
    cam.rotation_euler = (math.radians(90), 0.0, 0.0)

    arr = render_image_array(label_scene, cam, tmp_path)
    bpy.data.scenes.remove(label_scene)
    bpy.data.objects.remove(tobj, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.curves.remove(curve)
    bpy.data.cameras.remove(cam_d)
    bpy.data.worlds.remove(wld)
    return arr


def add_tile_caption(tile: np.ndarray, caption: str, tmp_path: Path) -> np.ndarray:
    h, w = tile.shape[:2]
    bar_h = max(32, h // 14)
    bar = render_banner_bar(caption, w, bar_h, tmp_path)
    return np.concatenate([bar, tile], axis=0)


# ---------------------------------------------------------------------------
# Structural garment geometry & opening-cavity analysis
# ---------------------------------------------------------------------------

def analyze_garment_structure(
    garment_meshes: list[bpy.types.Object],
    garment_class: str,
    model_path: Path,
    mannequin_meshes: list[bpy.types.Object] | None = None,
) -> dict:
    low, high = world_bounds(garment_meshes)
    size = high - low
    verts_w, tris_w, _ = combined_world_mesh(garment_meshes)

    tri_count = int(len(tris_w))
    vert_count = int(len(verts_w))
    quad_faces = 0
    tri_faces = 0
    ngon_faces = 0
    loose_verts = 0
    loose_edges = 0
    non_manifold = 0
    boundary_edges = 0
    welded_boundary_edges = 0
    welded_non_manifold = 0
    zero_area = 0
    uv_layers = 0
    boundary_loops_info = []

    for obj in garment_meshes:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        for f in bm.faces:
            nv = len(f.verts)
            if nv == 4:
                quad_faces += 1
            elif nv == 3:
                tri_faces += 1
            else:
                ngon_faces += 1
            if f.calc_area() < 1e-10:
                zero_area += 1
        loose_verts += sum(1 for v in bm.verts if not v.link_edges)
        loose_edges += sum(1 for e in bm.edges if not e.link_faces)
        non_manifold += sum(1 for e in bm.edges if e.link_faces and not e.is_manifold)
        b_edges = [e for e in bm.edges if len(e.link_faces) == 1]
        boundary_edges += len(b_edges)

        # Measure true geometric manifoldness after welding glTF UV-seam vertex splits
        bm_w = bm.copy()
        bmesh.ops.remove_doubles(bm_w, verts=bm_w.verts, dist=0.0002)
        bm_w.edges.ensure_lookup_table()
        welded_boundary_edges += sum(1 for e in bm_w.edges if len(e.link_faces) == 1)
        welded_non_manifold += sum(1 for e in bm_w.edges if e.link_faces and not e.is_manifold)
        bm_w.free()

        # Trace connected boundary loops (for open single-sided or cut rims)
        visited = set()
        mat = obj.matrix_world
        for e in b_edges:
            if e.index in visited:
                continue
            loop_verts = []
            stack = [e]
            while stack:
                ce = stack.pop()
                if ce.index in visited:
                    continue
                visited.add(ce.index)
                for v in ce.verts:
                    loop_verts.append(mat @ v.co)
                    for ne in v.link_edges:
                        if len(ne.link_faces) == 1 and ne.index not in visited:
                            stack.append(ne)
            if len(loop_verts) >= 6:
                pts = np.array([[p.x, p.y, p.z] for p in loop_verts])
                c = pts.mean(axis=0)
                r = float(np.linalg.norm(pts - c, axis=1).mean())
                boundary_loops_info.append({
                    "verts": len(loop_verts) // 2,
                    "center": [round(float(c[0]), 4), round(float(c[1]), 4), round(float(c[2]), 4)],
                    "meanRadiusMm": round(r * 1000.0, 1),
                })
        bm.free()
        uv_layers = max(uv_layers, len(obj.data.uv_layers))

    # Build BVH to probe whether anatomical openings are actually OPEN passages vs SOLID caps!
    bvh = BVHTree.FromPolygons(
        [tuple(v) for v in verts_w.tolist()],
        [tuple(t) for t in tris_w.tolist()],
    ) if len(tris_w) > 0 else None

    def probe_passage(origin: Vector, direction: Vector, max_dist: float) -> dict:
        if bvh is None:
            return {"hits": 0, "openPassage": False}
        d = direction.normalized()
        hits = []
        pos = origin.copy()
        traveled = 0.0
        for _ in range(12):
            hit_loc, hit_norm, hit_idx, hit_dist = bvh.ray_cast(pos, d, max_dist - traveled)
            if hit_loc is None:
                break
            traveled += hit_dist
            hits.append({
                "distM": round(traveled, 4),
                "dotNormal": round(float(hit_norm.dot(d)), 3),
                "pos": [round(hit_loc.x, 4), round(hit_loc.y, 4), round(hit_loc.z, 4)],
            })
            pos = hit_loc + d * 0.0008
            traveled += 0.0008
            if traveled >= max_dist:
                break
        return {
            "hits": len(hits),
            "openPassage": len(hits) == 0,
            "firstHit": hits[0] if hits else None,
        }

    cx = 0.5 * (low.x + high.x)
    cy = 0.5 * (low.y + high.y)
    cz = 0.5 * (low.z + high.z)
    h_span = max(0.05, size.z)
    w_span = max(0.05, size.x)

    opening_probes = {}
    if garment_class in ("torso", "vest"):
        # Central vertical torso axis from above collar straight through bottom hem
        opening_probes["neckToHemCenterAxis"] = probe_passage(
            Vector((cx, cy, high.z + 0.15)), Vector((0.0, 0.0, -1.0)), h_span + 0.30
        )
        # Left/right offset torso interior checks (scaled to garment width)
        opening_probes["torsoInteriorLeft"] = probe_passage(
            Vector((cx - 0.08 * w_span, cy, high.z + 0.15)), Vector((0.0, 0.0, -1.0)), h_span + 0.30
        )
        opening_probes["torsoInteriorRight"] = probe_passage(
            Vector((cx + 0.08 * w_span, cy, high.z + 0.15)), Vector((0.0, 0.0, -1.0)), h_span + 0.30
        )
        # Side-to-side horizontal through chest (counts walls: 2 = single-sided hollow, 4 = double-walled hollow!)
        opening_probes["chestHorizontalWalls"] = probe_passage(
            Vector((low.x - 0.15, cy, low.z + 0.65 * h_span)), Vector((1.0, 0.0, 0.0)), w_span + 0.30
        )
        opening_probes["frontToBackChestWalls"] = probe_passage(
            Vector((cx, low.y - 0.15, low.z + 0.65 * h_span)), Vector((0.0, 1.0, 0.0)), size.y + 0.30
        )
    elif garment_class == "trousers":
        for side_name, sx in (("leftLegAxis", -0.22 * w_span), ("rightLegAxis", 0.22 * w_span)):
            opening_probes[side_name] = probe_passage(
                Vector((cx + sx, cy, high.z + 0.15)), Vector((0.0, 0.0, -1.0)), h_span + 0.30
            )
        opening_probes["interThighCrotchGap"] = probe_passage(
            Vector((cx, low.y - 0.15, low.z + 0.45 * h_span)), Vector((0.0, 1.0, 0.0)), size.y + 0.30
        )
    else:
        opening_probes["verticalCenterAxis"] = probe_passage(
            Vector((cx, cy, high.z + 0.15)), Vector((0.0, 0.0, -1.0)), h_span + 0.30
        )
        opening_probes["frontToBackMidWalls"] = probe_passage(
            Vector((cx, low.y - 0.15, cz)), Vector((0.0, 1.0, 0.0)), size.y + 0.30
        )

    # Estimate wall thickness on thickened double-walled meshes via inward normal raycasts
    thickness_samples_mm = []
    if bvh is not None and len(tris_w) > 0:
        sample_step = max(1, len(tris_w) // 800)
        for ti in range(0, len(tris_w), sample_step):
            a, b, c = verts_w[tris_w[ti]]
            v0, v1, v2 = Vector(a), Vector(b), Vector(c)
            n = (v1 - v0).cross(v2 - v0)
            if n.length < 1e-10:
                continue
            n.normalize()
            center = (v0 + v1 + v2) / 3.0
            hit_loc, hit_norm, _, hit_dist = bvh.ray_cast(center - n * 0.0003, -n, 0.030)
            if hit_loc is not None and hit_norm.dot(n) < -0.45:
                thickness_samples_mm.append((hit_dist + 0.0003) * 1000.0)

    thickness_summary = {
        "pairedWallSamples": len(thickness_samples_mm),
        "medianMm": round(float(np.median(thickness_samples_mm)), 2) if thickness_samples_mm else 0.0,
        "p10Mm": round(float(np.percentile(thickness_samples_mm, 10)), 2) if thickness_samples_mm else 0.0,
        "p90Mm": round(float(np.percentile(thickness_samples_mm, 90)), 2) if thickness_samples_mm else 0.0,
    }

    # Material / texture audit
    materials = {m for o in garment_meshes for m in o.data.materials if m}
    textures = {}
    for mat in materials:
        if mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image and node.image.size[0]:
                    im = node.image
                    textures[im.name] = {
                        "size": [int(im.size[0]), int(im.size[1])],
                        "colorSpace": im.colorspace_settings.name,
                    }

    # Optional mannequin penetration check
    mannequin_clearance = None
    if mannequin_meshes and bvh is not None:
        mv, mt, _ = combined_world_mesh(mannequin_meshes)
        # Check how many mannequin vertices inside garment's Z-span fall OUTSIDE garment or poke through
        mbvh = BVHTree.FromPolygons([tuple(v) for v in mv.tolist()], [tuple(t) for t in mt.tolist()])
        # Sample garment vertices against mannequin surface (signed distance via mannequin normal)
        inside_count = 0
        min_clear_mm = 999.0
        dists_mm = []
        g_step = max(1, len(verts_w) // 2500)
        for vi in range(0, len(verts_w), g_step):
            p = Vector(verts_w[vi])
            loc, norm, _, dist = mbvh.find_nearest(p)
            if loc is not None:
                signed = (p - loc).dot(norm)
                d_mm = signed * 1000.0
                dists_mm.append(d_mm)
                if d_mm < 0.0:
                    inside_count += 1
                if d_mm < min_clear_mm:
                    min_clear_mm = d_mm
        mannequin_clearance = {
            "sampledGarmentVerts": len(dists_mm),
            "penetratingSamples": inside_count,
            "penetrationPct": round(100.0 * inside_count / max(1, len(dists_mm)), 2),
            "minClearanceMm": round(min_clear_mm, 2) if dists_mm else None,
            "medianClearanceMm": round(float(np.median(dists_mm)), 2) if dists_mm else None,
        }

    file_bytes = model_path.stat().st_size
    max_tex_edge = max((max(t["size"]) for t in textures.values()), default=0)
    total_tex_pixels = sum(int(t["size"][0]) * int(t["size"][1]) for t in textures.values())
    tri_status = (
        "over"
        if tri_count > A3D_BUDGETS["skinned_character_triangles_max"]
        else "pass"
    )
    budgets = {
        "trianglesVsSkinnedCharacter": {
            "value": tri_count,
            "max": A3D_BUDGETS["skinned_character_triangles_max"],
            "renderRootMax": A3D_BUDGETS["render_root_triangles_max"],
            "limitId": "A3D04",
            "status": tri_status,
        },
        "textureEdge": {
            "value": max_tex_edge,
            "max": A3D_BUDGETS["texture_edge_max"],
            "limitId": "A3D05",
            "status": "over" if max_tex_edge > A3D_BUDGETS["texture_edge_max"] else "pass",
        },
        "texturePixels": {
            "value": total_tex_pixels,
            "max": A3D_BUDGETS["texture_pixels_max"],
            "limitId": "A3D05",
            "status": "over" if total_tex_pixels > A3D_BUDGETS["texture_pixels_max"] else "pass",
        },
        "materials": {
            "value": len(materials),
            "max": A3D_BUDGETS["materials_max"],
            "limitId": "A3D05",
            "status": "over" if len(materials) > A3D_BUDGETS["materials_max"] else "pass",
        },
        "bytes": {
            "value": file_bytes,
            "max": A3D_BUDGETS["bytes_max"],
            "limitId": "A3D02",
            "status": "over" if file_bytes > A3D_BUDGETS["bytes_max"] else "pass",
        },
    }

    return {
        "file": model_path.name,
        "bytes": file_bytes,
        "garmentClass": garment_class,
        "dimensionsMetres": {
            "widthX": round(size.x, 4),
            "depthY": round(size.y, 4),
            "heightZ": round(size.z, 4),
            "minZ": round(low.z, 4),
            "maxZ": round(high.z, 4),
        },
        "geometry": {
            "triangles": tri_count,
            "vertices": vert_count,
            "meshObjects": len(garment_meshes),
            "quadFaces": quad_faces,
            "triFaces": tri_faces,
            "ngonFaces": ngon_faces,
            "quadPct": round(100.0 * quad_faces / max(1, quad_faces + tri_faces + ngon_faces), 1),
            "looseVertices": loose_verts,
            "looseEdges": loose_edges,
            "nonManifoldEdges": non_manifold,
            "boundaryEdges": boundary_edges,
            "weldedNonManifoldEdges": welded_non_manifold,
            "weldedBoundaryEdges": welded_boundary_edges,
            "boundaryLoopCount": len(boundary_loops_info),
            "boundaryLoops": boundary_loops_info[:12],
            "zeroAreaFaces": zero_area,
            "uvLayers": uv_layers,
        },
        "openings": opening_probes,
        "shellThickness": thickness_summary,
        "materials": {
            "count": len(materials),
            "textures": textures,
        },
        "budgets": budgets,
        "mannequinClearance": mannequin_clearance,
    }


# ---------------------------------------------------------------------------
# Camera placement helpers & visual inspection boards
# ---------------------------------------------------------------------------

def aim_ortho_camera(
    cam: bpy.types.Object,
    target: Vector,
    direction: Vector,
    ortho_scale: float,
    dist: float = 3.5,
) -> None:
    d = direction.normalized()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho_scale
    cam.data.clip_start = 0.01
    cam.data.clip_end = 50.0
    cam.location = target + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


def aim_persp_camera(
    cam: bpy.types.Object,
    location: Vector,
    target: Vector,
    lens: float = 55.0,
) -> None:
    cam.data.type = "PERSP"
    cam.data.lens = lens
    cam.data.clip_start = 0.005
    cam.data.clip_end = 50.0
    cam.location = location
    cam.rotation_euler = (target - location).normalized().to_track_quat("-Z", "Y").to_euler()


def override_materials(objs: list[bpy.types.Object], mat: bpy.types.Material | None) -> dict:
    saved = {}
    for obj in objs:
        if obj.type != "MESH":
            continue
        saved[obj.name] = list(obj.data.materials)
        if mat is not None:
            obj.data.materials.clear()
            obj.data.materials.append(mat)
    return saved


def restore_materials(objs: list[bpy.types.Object], saved: dict) -> None:
    for obj in objs:
        if obj.name in saved:
            obj.data.materials.clear()
            for m in saved[obj.name]:
                obj.data.materials.append(m)


def cmd_inspect(args: argparse.Namespace) -> int:
    model_path = Path(args.input).expanduser().resolve()
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    label = args.label or model_path.stem
    g_class = args.garment_class

    clear_scene()
    scene = bpy.context.scene
    tile = args.tile
    configure_cycles_studio(scene, tile, tile, samples=args.samples)

    garment_objs = import_model(model_path, prefix="garment")
    g_meshes = mesh_objects(garment_objs)
    if not g_meshes:
        raise RuntimeError(f"No mesh objects found in {model_path}")

    low, high = world_bounds(g_meshes)
    center = 0.5 * (low + high)
    size = high - low
    span = max(size.x, size.y, size.z, 0.25) * 1.18

    # Optional mannequin & underlayer (hidden during standalone boards)
    mannequin_meshes: list[bpy.types.Object] = []
    if args.mannequin:
        m_objs = import_model(Path(args.mannequin).expanduser().resolve(), prefix="mannequin")
        mannequin_meshes = mesh_objects(m_objs)
        for o in mannequin_meshes:
            o.hide_render = True

    underlayer_meshes: list[bpy.types.Object] = []
    if args.underlayer:
        u_objs = import_model(Path(args.underlayer).expanduser().resolve(), prefix="underlayer")
        underlayer_meshes = mesh_objects(u_objs)
        for o in underlayer_meshes:
            o.hide_render = True

    benchmark_meshes: list[bpy.types.Object] = []
    if args.benchmark:
        b_objs = import_model(Path(args.benchmark).expanduser().resolve(), prefix="benchmark")
        benchmark_meshes = mesh_objects(b_objs)
        b_low, _ = world_bounds(benchmark_meshes)
        _, subj_high = world_bounds(g_meshes + mannequin_meshes + underlayer_meshes)
        shift_x = subj_high.x + 0.35 - b_low.x
        for o in b_objs:
            if o.parent is None:
                o.location.x += shift_x
        for o in benchmark_meshes:
            o.hide_render = True
        bpy.context.view_layer.update()

    # Structural report
    report = analyze_garment_structure(
        g_meshes,
        g_class,
        model_path,
        mannequin_meshes=mannequin_meshes if mannequin_meshes else None,
    )
    report_path = out_dir / f"{label}.garment-report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n")

    clay_mat = make_clay_material()
    backface_mat = make_backface_diagnostic_material()
    wire_mat = make_wireframe_material()

    cam_data = bpy.data.cameras.new("InspectCam")
    cam = bpy.data.objects.new("InspectCam", cam_data)
    scene.collection.objects.link(cam)

    views_ortho = [
        ("Front", Vector((0.0, -1.0, 0.0))),
        ("Back", Vector((0.0, 1.0, 0.0))),
        ("Left Side", Vector((1.0, 0.0, 0.0))),
        ("Right Side", Vector((-1.0, 0.0, 0.0))),
        ("Front 3/4", Vector((-0.65, -0.76, 0.14))),
        ("Rear 3/4", Vector((0.65, 0.76, 0.14))),
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # ---- BOARD 1: Overview (optional 2D Refs + Clay + Textured PBR) ----
        rows = []
        if args.views:
            ref_paths = [Path(p.strip()).expanduser().resolve() for p in args.views.split(",") if p.strip()]
            ref_tiles = []
            ref_names = ["2D Ref: Front", "2D Ref: Back", "2D Ref: Left", "2D Ref: Right", "2D Ref: Extra 1", "2D Ref: Extra 2"]
            for idx in range(len(views_ortho)):
                if idx < len(ref_paths) and ref_paths[idx].is_file():
                    t_img = load_image_fit_tile(ref_paths[idx], tile, tile)
                    ref_tiles.append(add_tile_caption(t_img, ref_names[idx], tmp_dir / f"cap_r{idx}.png"))
                else:
                    blank = np.full((tile, tile, 4), (0.20, 0.21, 0.23, 1.0), dtype=np.float32)
                    ref_tiles.append(add_tile_caption(blank, "(No 2D view)", tmp_dir / f"cap_rb{idx}.png"))
            rows.append(np.concatenate(ref_tiles, axis=1))

        # Clay row
        saved_mats = override_materials(g_meshes, clay_mat)
        clay_tiles = []
        for idx, (vname, vdir) in enumerate(views_ortho):
            aim_ortho_camera(cam, center, vdir, span)
            arr = render_image_array(scene, cam, tmp_dir / f"clay_{idx}.png")
            clay_tiles.append(add_tile_caption(arr, f"Clay: {vname}", tmp_dir / f"cap_c{idx}.png"))
        rows.append(np.concatenate(clay_tiles, axis=1))
        restore_materials(g_meshes, saved_mats)

        # Textured PBR row
        pbr_tiles = []
        for idx, (vname, vdir) in enumerate(views_ortho):
            aim_ortho_camera(cam, center, vdir, span)
            arr = render_image_array(scene, cam, tmp_dir / f"pbr_{idx}.png")
            pbr_tiles.append(add_tile_caption(arr, f"PBR: {vname}", tmp_dir / f"cap_p{idx}.png"))
        rows.append(np.concatenate(pbr_tiles, axis=1))

        board1 = np.concatenate(rows, axis=0)
        hdr1 = render_banner_bar(
            f"{label} | {g_class} | {report['geometry']['triangles']} tris | "
            f"{size.x:.2f}x{size.y:.2f}x{size.z:.2f}m | wall med {report['shellThickness']['medianMm']}mm",
            board1.shape[1],
            44,
            tmp_dir / "hdr1.png",
        )
        board1_path = out_dir / f"{label}-01-overview.png"
        save_rgba_png(np.concatenate([hdr1, board1], axis=0), board1_path)

        # ---- BOARD 2: Cavity / Opening Close-Ups (PBR + Backface Red Diagnostic) ----
        # Construct opening cameras tailored to garment class
        cavity_cams = []
        if g_class in ("torso", "vest"):
            collar_t = Vector((center.x, center.y - 0.02 * size.y, high.z - 0.04 * size.z))
            hem_t = Vector((center.x, center.y, low.z + 0.06 * size.z))
            left_open_t = Vector((low.x + 0.08 * size.x, center.y, low.z + (0.42 if g_class == "torso" else 0.72) * size.z))
            right_open_t = Vector((high.x - 0.08 * size.x, center.y, low.z + (0.42 if g_class == "torso" else 0.72) * size.z))
            cavity_cams = [
                ("Collar Opening (Top-Down)", collar_t + Vector((0.0, -0.34 * span, 0.56 * span)), collar_t, 52.0),
                ("Bottom Hem (Looking Up)", hem_t + Vector((0.0, -0.32 * span, -0.62 * span)), hem_t, 50.0),
                ("Left Sleeve/Armhole", left_open_t + Vector((-0.55 * span, -0.22 * span, -0.18 * span)), left_open_t, 55.0),
                ("Right Sleeve/Armhole", right_open_t + Vector((0.55 * span, -0.22 * span, -0.18 * span)), right_open_t, 55.0),
            ]
        elif g_class == "trousers":
            waist_t = Vector((center.x, center.y, high.z - 0.04 * size.z))
            crotch_t = Vector((center.x, center.y, low.z + 0.52 * size.z))
            hem_l = Vector((center.x - 0.20 * size.x, center.y, low.z + 0.04 * size.z))
            hem_r = Vector((center.x + 0.20 * size.x, center.y, low.z + 0.04 * size.z))
            cavity_cams = [
                ("Waist Opening (Top-Down)", waist_t + Vector((0.0, -0.30 * span, 0.55 * span)), waist_t, 52.0),
                ("Crotch / Inner Thighs", crotch_t + Vector((0.0, -0.52 * span, -0.08 * span)), crotch_t, 60.0),
                ("Left Ankle Cuff (Up)", hem_l + Vector((-0.15 * span, -0.25 * span, -0.52 * span)), hem_l, 55.0),
                ("Right Ankle Cuff (Up)", hem_r + Vector((0.15 * span, -0.25 * span, -0.52 * span)), hem_r, 55.0),
            ]
        else:
            top_t = Vector((center.x, center.y, high.z - 0.10 * size.z))
            mid_t = Vector((center.x, center.y, center.z))
            bot_t = Vector((center.x, center.y, low.z + 0.08 * size.z))
            cavity_cams = [
                ("Top / Collar / Hood", top_t + Vector((0.0, -0.45 * span, 0.45 * span)), top_t, 52.0),
                ("Front Detail Close-Up", mid_t + Vector((0.0, -0.60 * span, 0.15 * span)), mid_t, 60.0),
                ("Underside / Interior", bot_t + Vector((0.0, -0.35 * span, -0.60 * span)), bot_t, 50.0),
                ("Rear Detail Close-Up", mid_t + Vector((0.0, 0.65 * span, 0.15 * span)), mid_t, 60.0),
            ]

        cav_pbr = []
        for idx, (cname, cloc, ctgt, clens) in enumerate(cavity_cams):
            aim_persp_camera(cam, cloc, ctgt, clens)
            arr = render_image_array(scene, cam, tmp_dir / f"cav_pbr_{idx}.png")
            cav_pbr.append(add_tile_caption(arr, f"PBR: {cname}", tmp_dir / f"cap_cp{idx}.png"))

        saved_mats = override_materials(g_meshes, backface_mat)
        cav_bf = []
        for idx, (cname, cloc, ctgt, clens) in enumerate(cavity_cams):
            aim_persp_camera(cam, cloc, ctgt, clens)
            arr = render_image_array(scene, cam, tmp_dir / f"cav_bf_{idx}.png")
            cav_bf.append(add_tile_caption(arr, f"Red=Backface: {cname}", tmp_dir / f"cap_cb{idx}.png"))
        restore_materials(g_meshes, saved_mats)

        board2 = np.concatenate([np.concatenate(cav_pbr, axis=1), np.concatenate(cav_bf, axis=1)], axis=0)
        hdr2 = render_banner_bar(
            f"{label} — Opening Cavities, Rim Thickness & Backface Check (RED = exposed single-sided backface)",
            board2.shape[1],
            44,
            tmp_dir / "hdr2.png",
        )
        board2_path = out_dir / f"{label}-02-openings.png"
        save_rgba_png(np.concatenate([hdr2, board2], axis=0), board2_path)

        # ---- BOARD 3: Wireframe + On-Mannequin / Layering Check ----
        saved_mats = override_materials(g_meshes, wire_mat)
        wf_tiles = []
        for idx, (vname, vdir) in enumerate(views_ortho[:4]):
            aim_ortho_camera(cam, center, vdir, span)
            arr = render_image_array(scene, cam, tmp_dir / f"wf_{idx}.png")
            wf_tiles.append(add_tile_caption(arr, f"Wire: {vname}", tmp_dir / f"cap_w{idx}.png"))
        restore_materials(g_meshes, saved_mats)
        b3_rows = [np.concatenate(wf_tiles, axis=1)]

        if mannequin_meshes or underlayer_meshes or benchmark_meshes:
            for o in mannequin_meshes + underlayer_meshes + benchmark_meshes:
                o.hide_render = False
            fit_objs = g_meshes + mannequin_meshes + underlayer_meshes + benchmark_meshes
            f_low, f_high = world_bounds(fit_objs)
            f_center = 0.5 * (f_low + f_high)
            f_size = f_high - f_low
            f_span = max(f_size.x, f_size.y, f_size.z, 0.4) * 1.12
            fit_views = [
                ("Fit: Front", Vector((0.0, -1.0, 0.0))),
                ("Fit: Back", Vector((0.0, 1.0, 0.0))),
                ("Fit: Left", Vector((1.0, 0.0, 0.0))),
                ("Fit: 3/4", Vector((-0.65, -0.76, 0.14))),
            ]
            fit_tiles = []
            for idx, (vname, vdir) in enumerate(fit_views):
                aim_ortho_camera(cam, f_center, vdir, f_span)
                arr = render_image_array(scene, cam, tmp_dir / f"fit_{idx}.png")
                fit_tiles.append(add_tile_caption(arr, vname, tmp_dir / f"cap_f{idx}.png"))
            b3_rows.append(np.concatenate(fit_tiles, axis=1))

        board3 = np.concatenate(b3_rows, axis=0)
        hdr3 = render_banner_bar(
            f"{label} — Wireframe ({report['geometry']['quadPct']}% quads, "
            f"{report['geometry']['weldedNonManifoldEdges']} welded non-manifold) & Fit Check",
            board3.shape[1],
            44,
            tmp_dir / "hdr3.png",
        )
        board3_path = out_dir / f"{label}-03-wireframe-fit.png"
        save_rgba_png(np.concatenate([hdr3, board3], axis=0), board3_path)

    print(
        f"Inspected {label}: {report['geometry']['triangles']} tris, "
        f"{report['geometry']['quadPct']}% quads, "
        f"wall median {report['shellThickness']['medianMm']} mm, "
        f"openings={ {k: v['openPassage'] for k, v in report['openings'].items()} }"
    )
    print(f"  Boards: {board1_path.name}, {board2_path.name}, {board3_path.name}")
    return 0


def cmd_views_sheet(args: argparse.Namespace) -> int:
    """Stitch 2D reference views side-by-side with horizontal alignment ruler lines."""
    out = external_output(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tile = args.tile
    clear_scene()
    labels = args.labels.split(",") if args.labels else [Path(p).stem for p in args.images]
    tiles = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for idx, p_str in enumerate(args.images):
            p = Path(p_str).expanduser().resolve()
            arr = load_image_fit_tile(p, tile, tile)
            # Draw subtle horizontal alignment ruler lines every 10% height (red at 50%, cyan at 10% steps)
            for pct in range(10, 100, 10):
                y = int(round(tile * pct / 100.0))
                col = (0.95, 0.25, 0.25) if pct == 50 else (0.18, 0.78, 0.92)
                arr[max(0, y - 1) : min(tile, y + 1), :, :3] = (
                    0.55 * arr[max(0, y - 1) : min(tile, y + 1), :, :3] + 0.45 * np.array(col, dtype=np.float32)
                )
            cap = labels[idx] if idx < len(labels) else p.stem
            tiles.append(add_tile_caption(arr, cap, tmp_dir / f"vcap_{idx}.png"))
        sheet = np.concatenate(tiles, axis=1)
        hdr = render_banner_bar(
            args.title or "2D Multi-View Proportion & Horizontal Alignment Check",
            sheet.shape[1],
            46,
            tmp_dir / "vhdr.png",
        )
        save_rgba_png(np.concatenate([hdr, sheet], axis=0), out)
    print(f"2D views alignment sheet written: {out}")
    return 0


def cmd_ensemble(args: argparse.Namespace) -> int:
    """Render full multi-garment dressed ensemble on a fitting body plus optional scale/look benchmark."""
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    label = args.label or "ensemble"
    tile = args.tile

    clear_scene()
    scene = bpy.context.scene
    configure_cycles_studio(scene, tile, tile, samples=args.samples)
    cam_data = bpy.data.cameras.new("EnsembleCam")
    cam = bpy.data.objects.new("EnsembleCam", cam_data)
    scene.collection.objects.link(cam)

    mannequin_objs = import_model(Path(args.mannequin).expanduser().resolve(), prefix="mann")
    mann_meshes = mesh_objects(mannequin_objs)

    garment_groups: list[tuple[str, list[bpy.types.Object]]] = []
    all_garment_meshes: list[bpy.types.Object] = []
    garment_stats = []
    for idx, g_str in enumerate(args.garments):
        gp = Path(g_str).expanduser().resolve()
        gobjs = import_model(gp, prefix=f"g{idx+1}")
        gms = mesh_objects(gobjs)
        garment_groups.append((gp.stem, gms))
        all_garment_meshes.extend(gms)
        tris = 0
        for o in gms:
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
        low_g, high_g = world_bounds(gms)
        garment_stats.append({
            "file": gp.name,
            "bytes": gp.stat().st_size,
            "triangles": tris,
            "minZ": round(low_g.z, 4),
            "maxZ": round(high_g.z, 4),
        })

    mlow, mhigh = world_bounds(mann_meshes + all_garment_meshes)
    center = 0.5 * (mlow + mhigh)
    ortho_full = max(mhigh.z - mlow.z, mhigh.x - mlow.x) * 1.15

    bench_meshes: list[bpy.types.Object] = []
    if args.benchmark:
        bobjs = import_model(Path(args.benchmark).expanduser().resolve(), prefix="bench")
        bench_meshes = mesh_objects(bobjs)
        blow, bhigh = world_bounds(bench_meshes)
        # Place benchmark beside the dressed subject with a clean 0.35 m lateral gap regardless of stature or pose
        dx = mhigh.x + 0.35 - blow.x
        dy = center.y - 0.5 * (blow.y + bhigh.y)
        dz = mlow.z - blow.z
        for o in bobjs:
            if o.parent is None:
                o.location.x += dx
                o.location.y += dy
                o.location.z += dz
        bpy.context.view_layer.update()
        for o in bench_meshes:
            o.hide_render = True

    clay_mat = make_clay_material()

    turntable_views = [
        ("Front", Vector((0.0, -1.0, 0.0))),
        ("Back", Vector((0.0, 1.0, 0.0))),
        ("Left Side", Vector((1.0, 0.0, 0.0))),
        ("Front 3/4", Vector((-0.68, -0.73, 0.10))),
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        clay_tiles, pbr_tiles = [], []

        # Row 1: Clay turntable of full dressed ensemble
        saved_g = override_materials(all_garment_meshes, clay_mat)
        for i, (vname, vdir) in enumerate(turntable_views):
            aim_ortho_camera(cam, center, vdir, ortho_full)
            arr = render_image_array(scene, cam, tmp_dir / f"ec_{i}.png")
            clay_tiles.append(add_tile_caption(arr, f"Clay: {vname}", tmp_dir / f"cap_ec_{i}.png"))
        restore_materials(all_garment_meshes, saved_g)

        # Row 2: PBR turntable of full dressed ensemble
        for i, (vname, vdir) in enumerate(turntable_views):
            aim_ortho_camera(cam, center, vdir, ortho_full)
            arr = render_image_array(scene, cam, tmp_dir / f"ep_{i}.png")
            pbr_tiles.append(add_tile_caption(arr, f"PBR: {vname}", tmp_dir / f"cap_ep_{i}.png"))

        b1_body = np.concatenate([
            np.concatenate(clay_tiles, axis=1),
            np.concatenate(pbr_tiles, axis=1),
        ], axis=0)
        tot_tris = sum(s["triangles"] for s in garment_stats)
        tot_mib = sum(s["bytes"] for s in garment_stats) / (1024 * 1024)
        hdr1 = render_banner_bar(
            f"{label} — Full Modular Ensemble ({len(garment_stats)} garments | {tot_tris} tris | {tot_mib:.1f} MiB total)",
            b1_body.shape[1], 48, tmp_dir / "ehdr1.png",
        )
        b1_path = out_dir / f"{label}-01-ensemble-turntable.png"
        save_rgba_png(np.concatenate([hdr1, b1_body], axis=0), b1_path)

        # Board 2: Row 1 = Side-by-side Benchmark (when provided); Row 2 = 4 Stature-Scaled Close-Up Checks
        bench_tiles = []
        bench_name = Path(args.benchmark).stem if args.benchmark else ""
        if bench_meshes:
            for o in bench_meshes:
                o.hide_render = False
            all_low, all_high = world_bounds(mann_meshes + all_garment_meshes + bench_meshes)
            b_center = 0.5 * (all_low + all_high)
            b_ortho = max(all_high.z - all_low.z, all_high.x - all_low.x) * 1.12

            # Clay Front side-by-side
            sv_g = override_materials(all_garment_meshes, clay_mat)
            sv_b = override_materials(bench_meshes, clay_mat)
            aim_ortho_camera(cam, b_center, Vector((0.0, -1.0, 0.0)), b_ortho)
            arr = render_image_array(scene, cam, tmp_dir / "bm_c0.png")
            bench_tiles.append(add_tile_caption(arr, "Clay: Ensemble vs Benchmark", tmp_dir / "cap_bm0.png"))
            restore_materials(all_garment_meshes, sv_g)
            restore_materials(bench_meshes, sv_b)

            # PBR Front, Back, 3/4 side-by-side
            for bi, (bname, bdir) in enumerate([
                ("PBR Front: Ensemble vs Benchmark", Vector((0.0, -1.0, 0.0))),
                ("PBR Back: Ensemble vs Benchmark", Vector((0.0, 1.0, 0.0))),
                ("PBR 3/4: Ensemble vs Benchmark", Vector((-0.55, -0.82, 0.10))),
            ]):
                aim_ortho_camera(cam, b_center, bdir, b_ortho)
                arr = render_image_array(scene, cam, tmp_dir / f"bm_p{bi}.png")
                bench_tiles.append(add_tile_caption(arr, bname, tmp_dir / f"cap_bmp{bi}.png"))
            for o in bench_meshes:
                o.hide_render = True

        # Row 2: 4 Stature-Scaled Close-Up Seam & Multi-Layer Framing Shots (scales cleanly across 1.58-2.05 m bodies)
        body_low, body_high = world_bounds(mann_meshes) if mann_meshes else (mlow, mhigh)
        body_h = max(0.50, body_high.z - body_low.z)
        body_cx = 0.5 * (body_low.x + body_high.x)
        body_cy = 0.5 * (body_low.y + body_high.y) - 0.02
        s_body = body_h / 1.83
        closeups = [
            ("Close-Up: Collar / Lacing / Clasp", Vector((body_cx, body_cy, body_low.z + 0.809 * body_h)), Vector((-0.18, -0.85, 0.14)), 0.54 * s_body),
            ("Close-Up: Upper Layer over Base (3/4)", Vector((body_cx, body_cy, body_low.z + 0.645 * body_h)), Vector((-0.55, -0.82, 0.06)), 0.74 * s_body),
            ("Close-Up: Hem & Lower Garment", Vector((body_cx, body_cy, body_low.z + 0.437 * body_h)), Vector((0.38, -0.92, 0.05)), 0.72 * s_body),
            ("Close-Up: Lower Legs & Footwear", Vector((body_cx, body_cy, body_low.z + 0.142 * body_h)), Vector((-0.45, -0.88, 0.12)), 0.58 * s_body),
        ]
        cu_tiles = []
        for ci, (cname, ctgt, cdir, cscale) in enumerate(closeups):
            aim_ortho_camera(cam, ctgt, cdir, cscale)
            arr = render_image_array(scene, cam, tmp_dir / f"cu_{ci}.png")
            cu_tiles.append(add_tile_caption(arr, cname, tmp_dir / f"cap_cu_{ci}.png"))

        rows2 = [np.concatenate(bench_tiles, axis=1), np.concatenate(cu_tiles, axis=1)] if bench_tiles else [np.concatenate(cu_tiles, axis=1)]
        b2_body = np.concatenate(rows2, axis=0)
        hdr2_title = (
            f"{label} — Scale/Look Benchmark ({bench_name}) & Multi-Layer Close-Ups"
            if bench_name
            else f"{label} — Multi-Layer Seam & Fit Close-Ups"
        )
        hdr2 = render_banner_bar(hdr2_title, b2_body.shape[1], 48, tmp_dir / "ehdr2.png")
        b2_path = out_dir / f"{label}-02-benchmark-closeups.png"
        save_rgba_png(np.concatenate([hdr2, b2_body], axis=0), b2_path)

    total_tris = sum(s["triangles"] for s in garment_stats)
    total_bytes = sum(s["bytes"] for s in garment_stats)
    report = {
        "label": label,
        "garments": garment_stats,
        "totalTriangles": total_tris,
        "totalBytes": total_bytes,
        "runtimeBudgets": {
            "skinnedCharacterTriangles": {
                "value": total_tris,
                "max": A3D_BUDGETS["skinned_character_triangles_max"],
                "limitId": "A3D04",
                "status": "over" if total_tris > A3D_BUDGETS["skinned_character_triangles_max"] else "pass",
            },
            "renderRootTriangles": {
                "value": total_tris,
                "max": A3D_BUDGETS["render_root_triangles_max"],
                "limitId": "A3D04",
                "status": "over" if total_tris > A3D_BUDGETS["render_root_triangles_max"] else "pass",
            },
            "payloadBytes": {
                "value": total_bytes,
                "max": A3D_BUDGETS["bytes_max"],
                "limitId": "A3D02",
                "status": "over" if total_bytes > A3D_BUDGETS["bytes_max"] else "pass",
            },
        },
        "boards": [b1_path.name, b2_path.name],
    }
    (out_dir / f"{label}.ensemble-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OpenLegend modular garment authoring & inspection helper")
    sub = p.add_subparsers(dest="cmd", required=True)

    pm = sub.add_parser("mannequin", help="Export calibrated 1.80 m A-pose tailoring dummy")
    pm.add_argument("--out", required=True, help="Output GLB path (outside Git)")
    pm.add_argument("--height", type=float, default=1.80)
    pm.add_argument("--arm-angle-deg", type=float, default=42.0)
    pm.add_argument("--elbow-forward-m", type=float, default=0.0,
                    help="Natural forward forearm curve in metres (e.g. 0.075 for relaxed A-pose)")

    pv = sub.add_parser("views-sheet", help="Stitch 2D reference views with horizontal alignment rulers")
    pv.add_argument("--out", required=True)
    pv.add_argument("--images", nargs="+", required=True)
    pv.add_argument("--labels", default="")
    pv.add_argument("--title", default="")
    pv.add_argument("--tile", type=int, default=640)

    pi = sub.add_parser("inspect", help="Render visual garment audit boards and structural report")
    pi.add_argument("--in", dest="input", required=True, help="Input garment model (.glb/.fbx/.obj)")
    pi.add_argument("--out-dir", required=True, help="Output directory (outside Git)")
    pi.add_argument("--class", dest="garment_class", default="torso",
                    choices=["torso", "vest", "trousers", "cloak", "boots"])
    pi.add_argument("--views", default="", help="Optional comma-separated 2D ref images (front,back,left,right)")
    pi.add_argument("--mannequin", default="", help="Optional mannequin GLB for fit check")
    pi.add_argument("--underlayer", default="", help="Optional inner garment GLB for layering check")
    pi.add_argument("--benchmark", default="", help="Optional scale/look benchmark GLB")
    pi.add_argument("--label", default="", help="Candidate/revision label")
    pi.add_argument("--tile", type=int, default=512, help="Per-view tile resolution (px)")
    pi.add_argument("--samples", type=int, default=24, help="Cycles samples per view")

    pf = sub.add_parser("finish", help="Scale, hollow/open tunnels, decimate, thicken, calibrate PBR, export")
    pf.add_argument("--in", dest="input", required=True)
    pf.add_argument("--out", required=True, help="Output finished GLB path (outside Git)")
    pf.add_argument("--out-fbx", default="", help="Optional UE5-ready FBX output")
    pf.add_argument("--out-blend", default="", help="Optional editable .blend output")
    pf.add_argument("--out-sim-shell", default="", help="Optional single-sided proxy simulation shell GLB")
    pf.add_argument("--name", default="")
    pf.add_argument("--hollow-mode", default="outer-shell", choices=["outer-shell", "preserve-cavity"])
    pf.add_argument("--retopo", default="decimate", choices=["decimate", "quad"],
                    help="decimate = UV-preserving collapse (default); quad = QuadriFlow + Shrinkwrap + Cycles 2K PBR bake")
    pf.add_argument("--height", type=float, required=True, help="Target real-world garment height in metres")
    pf.add_argument("--top-z", type=float, required=True, help="Target world Z of garment top on target fitting body")
    pf.add_argument("--y-offset", type=float, default=0.0)
    pf.add_argument("--rotate-deg", type=float, default=0.0)
    pf.add_argument("--target-tris", type=int, default=15000)
    pf.add_argument("--escape-threshold", type=float, default=0.25)
    pf.add_argument("--cone-deg", type=float, default=52.0)
    pf.add_argument("--voxel-mm", type=float, default=3.2)
    pf.add_argument("--thickness-mm", type=float, default=2.4)
    pf.add_argument("--lining-darken", type=float, default=0.52)
    pf.add_argument("--max-texture", type=int, default=2048)
    pf.add_argument("--min-roughness", type=float, default=0.45)
    pf.add_argument("--max-roughness", type=float, default=0.96)
    pf.add_argument("--conform-over", default="", help="Optional comma-separated underlayer/mannequin GLBs to clear smoothly")
    pf.add_argument("--clearance-mm", type=float, default=5.0)
    pf.add_argument("--conform-axis", default="torso", choices=["torso", "torso_and_arms", "trousers", "cloak", "boots"])
    pf.add_argument("--exclude-underlayer-x", type=float, default=0.0,
                    help="Optional unrigged fallback: ignore underlayer triangles with |x| > X (rigged bodies auto-exclude sleeves along arm bones)")
    pf.add_argument("--max-push-mm", type=float, default=55.0)
    pf.add_argument("--min-conform-z", type=float, default=-10.0)
    pf.add_argument("--post-pair-conform", action="store_true", default=False,
                    help="Run layer conform AFTER mirror-pairing (for boot shafts over trousers)")
    pf.add_argument("--scale-x", type=float, default=1.0, help="Smooth X grading multiplier during alignment")
    pf.add_argument("--scale-y", type=float, default=1.0, help="Smooth Y grading multiplier during alignment")
    pf.add_argument("--pre-thicken-mm", type=float, default=0.0,
                    help="Pre-decimate normal-outward wall thickening (mm) on closed double-walled garments")
    pf.add_argument("--align-limbs-body", default="",
                    help="Optional real body GLB whose arm/leg curves sleeves or trouser legs follow before conform")
    pf.add_argument("--align-limbs-mode", default="", choices=["", "arms", "legs"])
    pf.add_argument("--sleeve-wrist-scale", type=float, default=0.0,
                    help="Optional target forearm-sleeve length ratio to body forearm (e.g. 0.88; 0 = preserve authored length)")
    pf.add_argument("--apose-cloak-lift", action="store_true", default=False,
                    help="Static A-pose preview only: lift cloak side hems just enough to clear abducted rest-pose arms")
    pf.add_argument("--mirror-pair-spacing-x", type=float, default=0.0,
                    help="If >0, mirror a single authored boot into a left+right pair spaced by X metres")
    pf.add_argument("--ankle-center-x", type=float, default=0.0,
                    help="If >0, smoothly align trouser ankle centers below crotch to +/-X metres")
    pf.add_argument("--tuck-below-z", type=float, default=0.0,
                    help="If >0, smoothly taper trouser lower legs below Z inward to tuck cleanly into boots")
    pf.add_argument("--tuck-scale", type=float, default=0.76)
    pf.add_argument("--keep-openings", type=int, default=4,
                    help="Number of canonical anatomical openings to preserve in outer-shell mode (4=torso, 3=trousers, 1=cloak)")
    pf.add_argument("--strip-inner-lips", action="store_true", default=False,
                    help="Strip surviving inward-facing folded inner hem ribbons in outer-shell torso mode")
    pf.add_argument("--dehighlight-albedo", type=float, default=0.0,
                    help="Optional luminance knee (e.g. 0.28) to suppress baked-in white specular streaks in matte cloth BaseColor")
    pf.add_argument("--metal-threshold", type=float, default=0.25,
                    help="ORM metallic cutoff separating metal hardware clasps/buckles from matte cloth noise")

    pe = sub.add_parser("ensemble", help="Render full multi-garment dressed ensemble & benchmark boards")
    pe.add_argument("--mannequin", required=True)
    pe.add_argument("--garments", nargs="+", required=True)
    pe.add_argument("--benchmark", default="")
    pe.add_argument("--out-dir", required=True)
    pe.add_argument("--label", default="ensemble")
    pe.add_argument("--tile", type=int, default=512)
    pe.add_argument("--samples", type=int, default=28)
    return p


def main(argv: list[str]) -> int:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = argv[1:]
    args = build_parser().parse_args(argv)
    if args.cmd == "mannequin":
        raise RuntimeError(
            "QUARANTINED: garment-tool.py 'mannequin' is retired. Fit all wearables directly to the "
            "pinned canonical UE 5.8 body family (ue5_donor_fit.py)."
        )
    if args.cmd == "views-sheet":
        return cmd_views_sheet(args)
    if args.cmd == "inspect":
        return cmd_inspect(args)
    if args.cmd == "finish":
        raise RuntimeError(
            "QUARANTINED: garment-tool.py 'finish' (garment_finish.py) is a retired Nov 25 study command. "
            "Use ue5_stage1_donor_cache.py (ue5_donor_transfer.py) + ue5_donor_fit.py instead."
        )
    if args.cmd == "ensemble":
        return cmd_ensemble(args)
    raise ValueError(f"Unknown command: {args.cmd}")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
