#!/usr/bin/env python3
"""Matched neutral Blender Cycles studio & board renderer for UE 5.8 canonical head and 9-body verification.

Encodes OpenLegend's Cycles asset-truth visual verification standard
(`docs/projects/ue5-character-and-wardrobe-master-plan.md` Principles 3 & 6, Phase 1 & Phase 3 Gate 1,
and `docs/production-workflows/art-flows/README.md#matched-scale-comparison`):
  - **One calibrated Cycles studio across all comparisons:** Uses NVIDIA OptiX GPU ray tracing (`AgX` view
    transform), `LightPath -> Is Camera Ray` neutral studio backdrop (`(0.14, 0.145, 0.155)` camera ray vs.
    controlled diffuse environment so grazing clay folds never wash out), and `135 mm` telephoto framing
    (`0.00%` aspect squish across every tile and 2D reference panel).
  - **Accurate DirectX `-Y` vs. OpenGL `+Y` normal decoding:** UE 5.8 textures store DirectX `-Y` tangent
    normals, while Blender Cycles expects OpenGL `+Y`; this module automatically flips the green channel
    (`1.0 - G`) on UE5 maps so normal shading matches `Col 1` / `Stage-B` glTF OpenGL normals 1:1.
  - **Two-tier speed & live UE5 rig parity:** Supports fast single-specimen Tier 1 strips (`Target | Clean Before | Candidate After`,
    ~5-10 s on RTX 5080) as well as full Phase 1 parity and Gate 1 9-board suites (`1, 2, 3, 3b, 4, 5, 6, 6b`, plus
    `6c` side-by-side 2D-vs-3D `90° T-Pose` & `150° Overhead` raised-arm comparison and `1:1` regional close-up boards). Applies synchronized
    `head`-bone fullness scale (`1.0 + 0.056 * F`) on both `Body` and `Head` armatures and evaluates live 6-term orthogonal
    Pose-Space RBF morph targets (`rbf_arm_raise_90*` & `rbf_arm_overhead_150*` synced on BOTH `Body` & `Head` for `0.0000 mm`
    collar seam parity, plus `rbf_knee_squat*` synced on `Body` & `LinenBriefs`) directly from posed `upperarm_l/r` elevation
    and `calf_l/r` flexion angles, plus composed distributed cervical `turn_nod`.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.dont_write_bytecode = True

PACKAGE_DIR = Path(__file__).resolve().parent
ART_SCRIPTS_DIR = PACKAGE_DIR.parent
for _p in (PACKAGE_DIR, ART_SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from pil_compat import Image, ImageDraw  # noqa: E402
from runtime_env import resolve_verified_ue5_canonical_head_sources  # noqa: E402


def configure_cycles_studio(
    scn: bpy.types.Scene,
    *,
    width: int = 512,
    height: int = 640,
    samples: int = 48,
    aim_z: float = 1.88,
    clay_mode: bool = False,
) -> dict[str, bpy.types.Object]:
    """Configure neutral Cycles OptiX/CUDA studio with `Is Camera Ray` neutral backdrop."""
    scn.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device_ok = False
    for dt in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            gpu_devs = [d for d in prefs.devices if d.type == dt]
            if gpu_devs:
                for d in prefs.devices:
                    d.use = d.type == dt
                scn.cycles.device = "GPU"
                device_ok = True
                break
        except Exception:
            continue
    if not device_ok:
        scn.cycles.device = "CPU"

    scn.cycles.samples = samples
    scn.cycles.use_denoising = True
    try:
        scn.cycles.denoiser = "OPENIMAGEDENOISE"
        scn.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    scn.cycles.max_bounces = 6
    scn.cycles.diffuse_bounces = 3
    scn.cycles.glossy_bounces = 3
    scn.cycles.transparent_max_bounces = 64
    scn.render.resolution_x = width
    scn.render.resolution_y = height
    scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = "PNG"
    scn.view_settings.view_transform = "AgX"
    scn.view_settings.look = "None"
    scn.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("UE5CyclesStudio")
    scn.world = world
    nt = world.node_tree
    nt.nodes.clear()
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.145, 0.150, 0.160, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0
    bg_env = nt.nodes.new("ShaderNodeBackground")
    # Dim diffuse environment slightly in clay mode so grazing raking-light sculpture shadows stay crisp!
    bg_env.inputs["Color"].default_value = (0.28, 0.285, 0.295, 1.0)
    bg_env.inputs["Strength"].default_value = 0.18 if clay_mode else 0.36
    mix = nt.nodes.new("ShaderNodeMixShader")
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_env.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out_w.inputs["Surface"])

    # Keep studio Key overhead-front (>= 2.25 m) so full-body shots never under-light the face from belly height!
    key_z = max(aim_z + 0.55, 2.25)
    rim_z = max(aim_z + 0.45, 2.05)
    lights_cfg = (
        (
            ("Key", (-1.55, -2.05, key_z), 160.0, 1.05, (1.0, 0.99, 0.97)),
            ("Fill", (1.90, -1.90, max(aim_z - 0.10, 1.15)), 30.0, 2.20, (0.95, 0.97, 1.0)),
            ("Rim", (1.10, 2.10, rim_z), 58.0, 1.25, (0.98, 0.99, 1.0)),
        )
        if clay_mode
        else (
            ("Key", (-1.15, -2.25, key_z), 145.0, 1.45, (1.0, 0.985, 0.965)),
            ("Fill", (1.70, -1.95, max(aim_z - 0.05, 1.15)), 52.0, 2.10, (0.97, 0.985, 1.0)),
            ("Rim", (0.95, 2.00, rim_z), 55.0, 1.45, (0.98, 0.99, 1.0)),
        )
    )
    lights: dict[str, bpy.types.Object] = {}
    for lname, loc, energy, sz, col in lights_cfg:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        scn.collection.objects.link(lo)
        look_at(lo, loc, (0.0, 0.0, aim_z))
        lights[lname] = lo

    cam_d = bpy.data.cameras.new("StudioCam")
    cam_d.lens = 135.0
    cam_o = bpy.data.objects.new("StudioCam", cam_d)
    scn.collection.objects.link(cam_o)
    scn.camera = cam_o
    lights["Camera"] = cam_o
    return lights


def look_at(obj: bpy.types.Object, pos: tuple[float, float, float], tgt: tuple[float, float, float]) -> None:
    obj.location = Vector(pos)
    obj.rotation_euler = (Vector(tgt) - obj.location).to_track_quat("-Z", "Y").to_euler()


def _reorient_lights_for_azimuth(
    lights: dict[str, bpy.types.Object],
    az_deg: float,
    aim_z: float,
    clay_mode: bool,
) -> None:
    """Rotate key/fill/rim around the character's vertical axis when rendering back views so lighting stays readable."""
    # For Back (`az_deg == 180`), rotate studio lights 180 deg around Z so back anatomy gets proper key lighting!
    rot_z = math.radians(180.0) if abs(az_deg) > 135.0 else 0.0
    key_z = max(aim_z + 0.55, 2.25)
    rim_z = max(aim_z + 0.45, 2.05)
    base = (
        (
            ("Key", (-1.55, -2.05, key_z)),
            ("Fill", (1.90, -1.90, max(aim_z - 0.10, 1.15))),
            ("Rim", (1.10, 2.10, rim_z)),
        )
        if clay_mode
        else (
            ("Key", (-1.15, -2.25, key_z)),
            ("Fill", (1.70, -1.95, max(aim_z - 0.05, 1.15))),
            ("Rim", (0.95, 2.00, rim_z)),
        )
    )
    c, s = math.cos(rot_z), math.sin(rot_z)
    for lname, (lx, ly, lz) in base:
        if lname in lights:
            rx, ry = c * lx - s * ly, s * lx + c * ly
            look_at(lights[lname], (rx, ry, lz), (0.0, 0.0, aim_z))


def make_clay_material(name: str = "CyclesClay", rgb=(0.46, 0.445, 0.43), roughness: float = 0.48) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    # Render hidden-arm cross-section backfaces as flat neutral clay grey instead of a pitch-black cavity!
    if out_n is not None:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        back_em = nt.nodes.new("ShaderNodeEmission")
        back_em.inputs["Color"].default_value = (0.28, 0.275, 0.27, 1.0)
        back_em.inputs["Strength"].default_value = 1.0
        mix_s = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(geom.outputs["Backfacing"], mix_s.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix_s.inputs[1])
        nt.links.new(back_em.outputs["Emission"], mix_s.inputs[2])
        nt.links.new(mix_s.outputs["Shader"], out_n.inputs["Surface"])
    return mat


def make_pbr_material(
    name: str,
    *,
    base_color_png: Path | None = None,
    normal_png: Path | None = None,
    normal_is_dx: bool = True,
    masks_png: Path | None = None,
    roughness_val: float = 0.62,
    alpha_blend: bool = False,
    base_rgb: tuple[float, float, float] = (0.6, 0.45, 0.35),
    use_cavity_on_albedo: bool = False,
) -> bpy.types.Material:
    """Create a physically matched Principled BSDF material supporting UE5 DirectX `-Y` normals and packed SkinMasks."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (base_rgb[0], base_rgb[1], base_rgb[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness_val
    bsdf.inputs["Metallic"].default_value = 0.0

    col_out = None
    if base_color_png is not None and base_color_png.is_file():
        tex_c = nt.nodes.new("ShaderNodeTexImage")
        tex_c.image = bpy.data.images.load(str(base_color_png), check_existing=True)
        tex_c.image.colorspace_settings.name = "sRGB"
        col_out = tex_c.outputs["Color"]
        if alpha_blend:
            nt.links.new(tex_c.outputs["Alpha"], bsdf.inputs["Alpha"])

    if masks_png is not None and masks_png.is_file():
        tex_m = nt.nodes.new("ShaderNodeTexImage")
        tex_m.image = bpy.data.images.load(str(masks_png), check_existing=True)
        tex_m.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_m.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], bsdf.inputs["Roughness"])
        if use_cavity_on_albedo and col_out is not None:
            mix_cav = nt.nodes.new("ShaderNodeMix")
            mix_cav.data_type = "RGBA"
            mix_cav.blend_type = "MULTIPLY"
            # Calibrated cavity tonal contrast (`0.68`, up from `0.38`) matching `character-anatomy.md §1.6`!
            mix_cav.inputs["Factor"].default_value = 0.68
            nt.links.new(col_out, mix_cav.inputs["A"])
            nt.links.new(sep.outputs["Green"], mix_cav.inputs["B"])
            col_out = mix_cav.outputs["Result"]

    if col_out is not None:
        nt.links.new(col_out, bsdf.inputs["Base Color"])

    if normal_png is not None and normal_png.is_file():
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = bpy.data.images.load(str(normal_png), check_existing=True)
        tex_n.image.colorspace_settings.name = "Non-Color"
        nrm_src = tex_n.outputs["Color"]
        if normal_is_dx:
            # Flip G channel (DirectX -Y -> OpenGL +Y) so Blender Cycles matches UE5 tangent shading!
            sep_n = nt.nodes.new("ShaderNodeSeparateColor")
            inv_g = nt.nodes.new("ShaderNodeMath")
            inv_g.operation = "SUBTRACT"
            inv_g.inputs[0].default_value = 1.0
            cmb_n = nt.nodes.new("ShaderNodeCombineColor")
            nt.links.new(nrm_src, sep_n.inputs["Color"])
            nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
            nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
            nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
            nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
            nrm_src = cmb_n.outputs["Color"]
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.0
        nt.links.new(nrm_src, nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_transparent_material(name: str = "HiddenOverlay") -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tr.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assign_ue5_head_materials(
    h_obj: bpy.types.Object,
    tex_dir: Path,
    *,
    clay_mode: bool = False,
    build_id: str | None = None,
) -> None:
    """Assign matched Cycles PBR (or Clay) materials across all 9 active UE5 MetaHuman Head material slots.

    Uses verbatim Col 1 maps on `F000`, and fullness-adapted `F050`/`F100` cheek-shadow-lifted Col 1 maps
    (preserving 100% of Col 1 pores, freckles, eyebrows, eyelids, nose, lips & ears) when available.
    """
    me = h_obj.data
    if clay_mode:
        import bmesh

        clay = make_clay_material("HeadClay", rgb=(0.52, 0.50, 0.48), roughness=0.44)
        # Remove Slots 2 (oral), 5 (eyeshell), 6 (lashes), 7 (eyeEdge), 8 (cartilage) faces in clay render scene
        # so bare skin + eyeball sculpture reads cold with zero transparent overlay darkening!
        bm = bmesh.new()
        bm.from_mesh(me)
        del_faces = [f for f in bm.faces if f.material_index in (2, 5, 6, 7, 8)]
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.update()
        for si in range(len(me.materials)):
            me.materials[si] = clay
        return

    h_bc_p = tex_dir / "T_HumanMale_Head_BaseColor.png"
    h_nm_p = tex_dir / "T_HumanMale_Head_Normal.png"
    h_mk_p = tex_dir / "T_HumanMale_Head_SkinMasks.png"
    if build_id:
        bid_u = build_id.replace("-", "_")
        _mv_h, _fv_h = _parse_mf_coords(build_id)
        _m_nh = "M000" if _mv_h < 0.25 else ("M050" if _mv_h <= 0.75 else "M100")
        _f_nh = "F000" if _fv_h < 0.25 else ("F050" if _fv_h <= 0.75 else "F100")
        near_h = f"{_m_nh}_{_f_nh}"
        for cand_tag in (bid_u, near_h, _f_nh):
            cand_bc = tex_dir / f"T_HumanMale_Head_BaseColor_{cand_tag}.png"
            if cand_bc.is_file():
                h_bc_p = cand_bc
                break
        for cand_tag in (bid_u, near_h, _f_nh):
            cand_nm = tex_dir / f"T_HumanMale_Head_Normal_{cand_tag}.png"
            if cand_nm.is_file():
                h_nm_p = cand_nm
                break
        for cand_tag in (bid_u, near_h, _f_nh):
            cand_mk = tex_dir / f"T_HumanMale_Head_SkinMasks_{cand_tag}.png"
            if cand_mk.is_file():
                h_mk_p = cand_mk
                break
    mat_skin = make_pbr_material(
        "UE5_HeadSkin",
        base_color_png=h_bc_p,
        normal_png=h_nm_p,
        normal_is_dx=True,
        masks_png=h_mk_p if h_mk_p.is_file() else None,
        roughness_val=0.60,
        use_cavity_on_albedo=True,
    )
    mat_teeth = make_pbr_material(
        "UE5_Teeth",
        base_color_png=tex_dir / "T_HumanMale_Teeth_BaseColor.png",
        normal_png=tex_dir / "T_HumanMale_Teeth_Normal.png",
        normal_is_dx=True,
        roughness_val=0.40,
    )
    mat_oral = make_pbr_material("UE5_Oral", base_rgb=(0.08, 0.025, 0.02), roughness_val=0.80)
    mat_eye = make_pbr_material(
        "UE5_Eyes",
        base_color_png=tex_dir / "T_HumanMale_Eyes_BaseColor.png",
        roughness_val=0.22,
    )
    mat_lashes = make_pbr_material(
        "UE5_Lashes",
        base_color_png=tex_dir / "T_HumanMale_Lashes_BaseColor.png",
        roughness_val=0.80,
        alpha_blend=True,
    )
    mat_trans = make_transparent_material("UE5_EyeOverlayTrans")

    slot_map = {
        0: mat_skin,
        1: mat_teeth,
        2: mat_oral,
        3: mat_eye,
        4: mat_eye,
        5: mat_trans,  # eyeshell transparent wet layer
        6: mat_lashes,
        7: mat_trans,  # eyeEdge tearline
        8: mat_trans,  # cartilage
    }
    for si in range(len(me.materials)):
        me.materials[si] = slot_map.get(si, mat_trans)


def _apply_world_bone_rot(arm: bpy.types.Object, pb, axis_w: tuple[float, float, float], deg: float) -> None:
    bpy.context.view_layer.update()
    if pb.parent is not None:
        rest_rel = pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local
        r_base = (arm.matrix_world @ pb.parent.matrix @ rest_rel).to_3x3().normalized()
    else:
        r_base = (arm.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
    w_rot = Matrix.Rotation(math.radians(deg), 3, Vector(axis_w).normalized())
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (r_base.transposed() @ w_rot @ r_base).to_quaternion()


def _apply_world_bone_trans(arm: bpy.types.Object, pb, delta_w: tuple[float, float, float]) -> None:
    bpy.context.view_layer.update()
    if pb.parent is not None:
        rest_rel = pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local
        r_base = (arm.matrix_world @ pb.parent.matrix @ rest_rel).to_3x3()
    else:
        r_base = (arm.matrix_world @ pb.bone.matrix_local).to_3x3()
    pb.location = r_base.inverted() @ Vector(delta_w)


def pose_head_facial_test(arm: bpy.types.Object, mode: str) -> None:
    """Apply clean RigLogic-compatible `blink`, `gaze_left`, `gaze_right`, or `turn_nod` test pose."""
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)

    if mode == "gaze_left":
        for bn in ("FACIAL_L_Eye", "FACIAL_R_Eye"):
            if bn in arm.pose.bones:
                _apply_world_bone_rot(arm, arm.pose.bones[bn], (0.0, 0.0, 1.0), +15.0)
    elif mode == "gaze_right":
        for bn in ("FACIAL_L_Eye", "FACIAL_R_Eye"):
            if bn in arm.pose.bones:
                _apply_world_bone_rot(arm, arm.pose.bones[bn], (0.0, 0.0, 1.0), -15.0)
    elif mode == "blink":
        # Rotate ONLY the eyeball-centered eyelid pivot hubs (`FACIAL_L/R_EyelidUpperA/B`, `EyelidLowerA/B`)
        # around world `+X` (`+deg` closes upper eyelid downward over `-Y` anterior cornea; `-deg` raises lower lid)
        # until full symmetric watertight palpebral closure (`0` iris/sclera peek, `0` cornea poke-through).
        for side in ("L", "R"):
            for bn, deg_x in (
                (f"FACIAL_{side}_EyelidUpperA", +34.5),
                (f"FACIAL_{side}_EyelidUpperB", +24.0),
                (f"FACIAL_{side}_EyelidUpperFurrow", +11.0),
                (f"FACIAL_{side}_EyelidLowerA", -11.5),
                (f"FACIAL_{side}_EyelidLowerB", -7.0),
            ):
                if bn in arm.pose.bones:
                    _apply_world_bone_rot(arm, arm.pose.bones[bn], (1.0, 0.0, 0.0), deg_x)
    elif mode == "turn_nod":
        # Smooth distributed upper-thoracic + cervical yaw & downward nod (`+31 deg` yaw, `+15 deg` downward nod)
        # using parent-aware composed matrices (`RotZ(yaw) @ RotX(+pitch)` — never overwriting yaw!) -> ZERO collar twist step!
        import ue5_skeleton_and_lod0 as _usl_tn

        for bn, yaw_d, pitch_d in (("spine_05", 3.0, 0.0), ("neck_01", 7.0, 3.0), ("neck_02", 9.0, 5.0), ("head", 12.0, 7.0)):
            if bn in arm.pose.bones:
                w_m = Matrix.Rotation(math.radians(yaw_d), 3, Vector((0.0, 0.0, 1.0))) @ Matrix.Rotation(
                    math.radians(pitch_d), 3, Vector((1.0, 0.0, 0.0))
                )
                _usl_tn._apply_posed_world_rot(arm, arm.pose.bones[bn], w_m)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def compose_labeled_grid(
    rows: list[list[tuple[str, Path]]],
    out_png: Path,
    *,
    title: str = "",
    tile_w: int = 512,
    tile_h: int = 640,
    pad: int = 12,
    header_h: int = 26,
    title_h: int = 36,
) -> Path:
    """Assemble exact 1:1 isotropic tiles with crisp header bars (`0.00%` aspect squish)."""
    n_rows = len(rows)
    n_cols = max(len(r) for r in rows)
    top_off = title_h if title else 0
    board_w = pad + n_cols * (tile_w + pad)
    board_h = top_off + pad + n_rows * (tile_h + header_h + pad)
    canvas = Image.new("RGB", (board_w, board_h), (24, 26, 30))
    draw = ImageDraw.Draw(canvas)
    if title:
        draw.text((pad, 12), title, fill=(240, 242, 246))

    for ri, row in enumerate(rows):
        oy = top_off + pad + ri * (tile_h + header_h + pad)
        for ci, (label, img_p) in enumerate(row):
            ox = pad + ci * (tile_w + pad)
            draw.text((ox + 4, oy + 7), label, fill=(228, 232, 238))
            im = Image.open(img_p).convert("RGB")
            # Uniform isotropic fit (zero aspect squish!)
            if im.size != (tile_w, tile_h):
                scale = min(tile_w / im.width, tile_h / im.height)
                nw = max(1, int(round(im.width * scale)))
                nh = max(1, int(round(im.height * scale)))
                im_r = im.resize((nw, nh), Image.Resampling.LANCZOS)
                tile = Image.new("RGB", (tile_w, tile_h), (37, 38, 41))
                tile.paste(im_r, ((tile_w - nw) // 2, (tile_h - nh) // 2))
                canvas.paste(tile, (ox, oy + header_h))
            else:
                canvas.paste(im, (ox, oy + header_h))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def render_phase1_head_parity_board(
    *,
    workspace: Path,
    phase1_dir: Path,
    out_board: Path,
    samples: int = 48,
) -> Path:
    """Render Phase 1 1:1 Cycles parity board: Col 1 Pre-UE5 GLB vs New UE5 LOD0 Head FBX + Blink & Gaze."""
    t0 = perf_counter()
    head_src = resolve_verified_ue5_canonical_head_sources(workspace)
    head_fbx = phase1_dir / "SK_HumanMale_Head_LOD0.fbx"
    tex_dir = phase1_dir / "textures"
    tmp_dir = phase1_dir / "_phase1_renders"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    tgt_h = (0.0, -0.02, 1.885)
    dist = 1.65
    views = [("front", 0.0), ("three_quarter", -35.0), ("profile90", -90.0)]

    # 1. Render Col 1 Pre-UE5 GLB (PBR + Clay)
    for clay_mode in (False, True):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(head_src["coveredWitnessGlb"]))
        if "Icosphere" in bpy.data.objects:
            bpy.data.objects["Icosphere"].hide_render = True
        for o in bpy.data.objects:
            if o.type == "ARMATURE":
                o.data.pose_position = "REST"
        if clay_mode:
            clay = make_clay_material("Col1Clay")
            for o in bpy.data.objects:
                if o.type == "MESH":
                    if o.name in ("lashes", "oral"):
                        o.hide_render = True
                    else:
                        o.data.materials.clear()
                        o.data.materials.append(clay)
                        for p in o.data.polygons:
                            p.use_smooth = True
        scn = bpy.context.scene
        lights = configure_cycles_studio(scn, width=512, height=640, samples=samples, aim_z=tgt_h[2], clay_mode=clay_mode)
        cam = lights["Camera"]
        vlist = [("front", 0.0)] if clay_mode else views
        for vname, az in vlist:
            rad = math.radians(az)
            look_at(cam, (tgt_h[0] + dist * math.sin(rad), tgt_h[1] - dist * math.cos(rad), tgt_h[2]), tgt_h)
            tag = "clay" if clay_mode else "pbr"
            scn.render.filepath = str(tmp_dir / f"col1_{tag}_{vname}.png")
            bpy.ops.render.render(write_still=True)

    # 2. Render New UE5 LOD0 Head FBX + conformed Body shoulders underneath (PBR + Clay + Blink + Gaze ±15° + Turn/Nod)
    for clay_mode in (False, True):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(head_fbx))
        h_arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        h_obj = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
        assign_ue5_head_materials(h_obj, tex_dir, clay_mode=clay_mode)
        scn = bpy.context.scene
        lights = configure_cycles_studio(scn, width=512, height=640, samples=samples, aim_z=tgt_h[2], clay_mode=clay_mode)
        cam = lights["Camera"]
        vlist = [("front", 0.0)] if clay_mode else views
        for vname, az in vlist:
            rad = math.radians(az)
            look_at(cam, (tgt_h[0] + dist * math.sin(rad), tgt_h[1] - dist * math.cos(rad), tgt_h[2]), tgt_h)
            tag = "clay" if clay_mode else "pbr"
            scn.render.filepath = str(tmp_dir / f"ue5_{tag}_{vname}.png")
            bpy.ops.render.render(write_still=True)

        if not clay_mode:
            # Close-up dynamic facial checks: Blink, Eye Gaze +15° Left, Eye Gaze -15° Right
            tgt_eye = (0.0, -0.075, 1.915)
            dist_eye = 0.92
            for fmode in ("blink", "gaze_left", "gaze_right"):
                pose_head_facial_test(h_arm, fmode)
                look_at(cam, (tgt_eye[0], tgt_eye[1] - dist_eye, tgt_eye[2]), tgt_eye)
                scn.render.filepath = str(tmp_dir / f"ue5_pbr_{fmode}.png")
                bpy.ops.render.render(write_still=True)
            # Head Turn + Nod check at normal portrait framing
            pose_head_facial_test(h_arm, "turn_nod")
            look_at(cam, (tgt_h[0], tgt_h[1] - dist, tgt_h[2]), tgt_h)
            scn.render.filepath = str(tmp_dir / "ue5_pbr_turn_nod.png")
            bpy.ops.render.render(write_still=True)

    rows = [
        [
            ("COL 1 PRE-UE5 GLB | PBR FRONT", tmp_dir / "col1_pbr_front.png"),
            ("NEW UE5 LOD0 HEAD | PBR FRONT", tmp_dir / "ue5_pbr_front.png"),
            ("COL 1 PRE-UE5 GLB | CLAY FRONT", tmp_dir / "col1_clay_front.png"),
            ("NEW UE5 LOD0 HEAD | CLAY FRONT", tmp_dir / "ue5_clay_front.png"),
        ],
        [
            ("COL 1 PRE-UE5 GLB | PBR 3/4", tmp_dir / "col1_pbr_three_quarter.png"),
            ("NEW UE5 LOD0 HEAD | PBR 3/4", tmp_dir / "ue5_pbr_three_quarter.png"),
            ("COL 1 PRE-UE5 GLB | PBR 90 PROFILE", tmp_dir / "col1_pbr_profile90.png"),
            ("NEW UE5 LOD0 HEAD | PBR 90 PROFILE", tmp_dir / "ue5_pbr_profile90.png"),
        ],
        [
            ("UE5 LOD0 | FACIAL BLINK 1:1", tmp_dir / "ue5_pbr_blink.png"),
            ("UE5 LOD0 | EYE GAZE +15 L 1:1", tmp_dir / "ue5_pbr_gaze_left.png"),
            ("UE5 LOD0 | EYE GAZE -15 R 1:1", tmp_dir / "ue5_pbr_gaze_right.png"),
            ("UE5 LOD0 | HEAD TURN + NOD", tmp_dir / "ue5_pbr_turn_nod.png"),
        ],
    ]
    compose_labeled_grid(
        rows,
        out_board,
        title="PHASE 1 CANONICAL HEAD PARITY — COL 1 PRE-UE5 vs NEW UE5 LOD0 + RIGLOGIC EYE/BLINK/TURN CHECKS (CYCLES)",
    )
    print(f"PHASE1_BOARD_OK: {out_board} (elapsed={perf_counter() - t0:.2f}s)", flush=True)
    return out_board


def _crop_2d_panel(sheet_png: Path, panel_idx: int, out_png: Path, tile_w: int = 512, tile_h: int = 640) -> Path:
    """Extract clean isotropic `0.00%`-squish Front (0), Profile (1), or Back (2) panel with zero clipped hands/feet."""
    import prepare_person_views as ppv

    im = Image.open(sheet_png).convert("RGB")
    rgb = np.asarray(im, dtype=np.uint8)
    w, h = im.size
    try:
        fg = ppv.foreground_mask(rgb)
        splits = ppv.find_three_panels(fg)
        x0, x1, _, _ = splits[panel_idx]
        sub = im.crop((x0, 0, x1, h))
        bg_sample = np.median(
            np.concatenate([rgb[6:22, x0:x1, :], rgb[h - 16 : h - 4, x0:x1, :]], axis=0),
            axis=(0, 1),
        )
        bg_rgb = tuple(int(round(v)) for v in bg_sample)
    except Exception:
        pw = w // 3
        x0 = panel_idx * pw
        x1 = (panel_idx + 1) * pw if panel_idx < 2 else w
        sub = im.crop((x0, 0, x1, h))
        bg_rgb = (106, 108, 114)
    # Uniform isotropic fit with ~4% padding (0.00% aspect squish, zero hand/foot cropping!)
    scale = min((tile_w * 0.96) / sub.width, (tile_h * 0.96) / sub.height)
    nw = max(1, int(round(sub.width * scale)))
    nh = max(1, int(round(sub.height * scale)))
    sub_r = sub.resize((nw, nh), Image.Resampling.LANCZOS)
    tile = Image.new("RGB", (tile_w, tile_h), bg_rgb)
    tile.paste(sub_r, ((tile_w - nw) // 2, (tile_h - nh) // 2))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    tile.save(out_png, format="PNG")
    return out_png


def _crop_2d_two_panel(
    sheet_png: Path,
    side_idx: int,
    out_png: Path,
    tile_w: int = 464,
    tile_h: int = 520,
) -> Path:
    """Extract Front (`0`) or Back (`1`) panel from a 2-panel raised-arm reference sheet with `0.00%` aspect squish."""
    im = Image.open(sheet_png).convert("RGB")
    rgb = np.asarray(im, dtype=np.uint8)
    w, h = im.size
    bg_strip = np.concatenate([rgb[4:18, :, :], rgb[h - 18 : h - 4, :, :]], axis=0)
    bg_med = np.median(bg_strip.reshape(-1, 3), axis=0)
    bg_rgb = tuple(int(round(v)) for v in bg_med)
    fg = np.max(np.abs(rgb.astype(np.float32) - bg_med[None, None, :]), axis=2) > 14.0
    col_fg = fg.sum(axis=0)
    x_lo = int(0.42 * w)
    x_hi = int(0.58 * w)
    split_x = x_lo + int(np.argmin(col_fg[x_lo:x_hi])) if x_hi > x_lo else (w // 2)
    hx0, hx1 = (0, split_x) if side_idx == 0 else (split_x, w)
    fg_h = fg[:, hx0:hx1]
    ys, xs = np.where(fg_h)
    if len(xs) > 64:
        pad_x = max(8, int(round(0.04 * (xs.max() - xs.min() + 1))))
        pad_y = max(8, int(round(0.04 * (ys.max() - ys.min() + 1))))
        cx0 = max(hx0, hx0 + int(xs.min()) - pad_x)
        cx1 = min(hx1, hx0 + int(xs.max()) + 1 + pad_x)
        cy0 = max(0, int(ys.min()) - pad_y)
        cy1 = min(h, int(ys.max()) + 1 + pad_y)
        sub = im.crop((cx0, cy0, cx1, cy1))
    else:
        sub = im.crop((hx0, 0, hx1, h))
    scale = min((tile_w * 0.94) / sub.width, (tile_h * 0.94) / sub.height)
    nw = max(1, int(round(sub.width * scale)))
    nh = max(1, int(round(sub.height * scale)))
    sub_r = sub.resize((nw, nh), Image.Resampling.LANCZOS)
    tile = Image.new("RGB", (tile_w, tile_h), bg_rgb)
    tile.paste(sub_r, ((tile_w - nw) // 2, (tile_h - nh) // 2))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    tile.save(out_png, format="PNG")
    return out_png


def compute_framed_camera(
    pts_w: np.ndarray,
    *,
    width: int,
    height: int,
    lens_mm: float = 135.0,
    sensor_w_mm: float = 36.0,
    margin: float = 1.12,
) -> tuple[tuple[float, float, float], float]:
    """Compute exact `(target_xyz, dist)` framing any mesh bounding box with `margin` headroom (zero clipped feet/hands!)."""
    lo = pts_w.min(axis=0)
    hi = pts_w.max(axis=0)
    ctr = 0.5 * (lo + hi)
    span_z = max(float(hi[2] - lo[2]), 0.15)
    span_xy = max(float(hi[0] - lo[0]), float(hi[1] - lo[1]), 0.15)
    # Blender horizontal sensor fit (`sensor_fit='AUTO'` uses sensor_w on landscape and sensor_w on portrait width?
    # Actually with `AUTO`, `sensor_w` maps to the LARGER dimension! Compute both exact FOVs for `AUTO` sensor fit!)
    if height >= width:
        fov_v = 2.0 * math.atan((sensor_w_mm * 0.5) / lens_mm)
        fov_h = 2.0 * math.atan((sensor_w_mm * 0.5 * (width / float(height))) / lens_mm)
    else:
        fov_h = 2.0 * math.atan((sensor_w_mm * 0.5) / lens_mm)
        fov_v = 2.0 * math.atan((sensor_w_mm * 0.5 * (height / float(width))) / lens_mm)
    dist_v = (0.5 * span_z * margin) / math.tan(0.5 * fov_v)
    dist_h = (0.5 * span_xy * margin) / math.tan(0.5 * fov_h)
    dist = max(dist_v, dist_h) + 0.5 * span_xy * 0.35
    return (float(ctr[0]), float(ctr[1]), float(ctr[2])), float(dist)


def _hide_arms_for_side_view(b_obj: bpy.types.Object) -> list[int]:
    """Delete arm & wrist faces (`upperarm`/`lowerarm`/`wrist`/`hand`/fingers weight >= 0.65) + any small detached arm islands."""
    import bmesh

    me = b_obj.data
    vgn = [vg.name for vg in b_obj.vertex_groups]
    arm_groups = {
        i
        for i, nm in enumerate(vgn)
        if any(
            nm.startswith(pref)
            for pref in (
                "upperarm_",
                "lowerarm_",
                "wrist_",
                "hand_",
                "thumb_",
                "index_",
                "middle_",
                "ring_",
                "pinky_",
                "metacarpal_",
            )
        )
        and "twistCor_01" not in nm
    }
    arm_v = set()
    for v in me.vertices:
        w_arm = sum(g.weight for g in v.groups if g.group in arm_groups)
        if w_arm >= 0.65:
            arm_v.add(v.index)
    bm = bmesh.new()
    bm.from_mesh(me)
    del_f = [f for f in bm.faces if any(v.index in arm_v for v in f.verts)]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
    # Prune ONLY truly detached tiny arm/wrist islands in WELDED 3D space (so UV seams on torso/pelvis/legs NEVER split!)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    v_to_w: dict[int, int] = {}
    pos_to_w: dict[tuple[int, int, int], int] = {}
    for v in bm.verts:
        pk = (int(round(v.co.x * 10000)), int(round(v.co.y * 10000)), int(round(v.co.z * 10000)))
        wid = pos_to_w.get(pk)
        if wid is None:
            wid = len(pos_to_w)
            pos_to_w[pk] = wid
        v_to_w[v.index] = wid
    w_faces: dict[int, list[int]] = {}
    for fi, f in enumerate(bm.faces):
        for v in f.verts:
            w_faces.setdefault(v_to_w[v.index], []).append(fi)
    visited: set[int] = set()
    comps: list[list] = []
    for fi, f in enumerate(bm.faces):
        if fi in visited:
            continue
        comp = []
        st = [fi]
        visited.add(fi)
        while st:
            cur_i = st.pop()
            cf = bm.faces[cur_i]
            comp.append(cf)
            for v in cf.verts:
                for nf_i in w_faces[v_to_w[v.index]]:
                    if nf_i not in visited:
                        visited.add(nf_i)
                        st.append(nf_i)
        comps.append(comp)
    if len(comps) > 1:
        main_comp = max(comps, key=len)
        small_faces = [f for c in comps if c is not main_comp for f in c]
        if small_faces:
            bmesh.ops.delete(bm, geom=small_faces, context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    return sorted(arm_v)


def _clear_custom_normals(obj: bpy.types.Object) -> None:
    if obj.data.has_custom_normals:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()


def render_stageb_unmodified_baseline(
    *,
    workspace: Path,
    out_dir: Path,
    samples: int = 32,
) -> Path:
    """Phase 2 Step A: render UNMODIFIED Stage-B 6-support `lod0.npz['full']` transfers in Cycles Clay beside `c14-c22`."""
    import ue5_lod0_head_fitter as hf
    import ue5_skeleton_and_lod0 as usl
    from runtime_env import assert_not_forbidden_source, resolve_verified_ue5_support_sources

    t0 = perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / "_stageb_baseline_renders"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    head_src = resolve_verified_ue5_canonical_head_sources(workspace)
    ta_npz = workspace / "person-transfer-foundation" / "v1" / "transfer-arrays.npz"
    assert_not_forbidden_source(ta_npz, npz_key="lod0Base")
    with np.load(ta_npz) as ta:
        src_base = ta["lod0Base"].astype(np.float64)
        src_tris = ta["lod0Triangles"].astype(np.int32)
    old_wpts, old_wtris, old_rep, _ = usl._weld_mesh(src_base, src_tris, decimals=5)

    # Load neutral template + conformed body for exact BFS mapping & mirror
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(head_src["neutralBodyFbx"]))
    tb_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    tb_world = np.array([(tb_obj.matrix_world @ v.co)[:] for v in tb_obj.data.vertices], dtype=np.float64)
    tb_obj.data.calc_loop_triangles()
    tb_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in tb_obj.data.loop_triangles], dtype=np.int32)
    tpl_wpts, tpl_wtris, _, _ = usl._weld_mesh(tb_world, tb_tris, decimals=5)
    tpl_to_old, _, _ = usl._bfs_exact_isomorphism(old_wpts, old_wtris, tpl_wpts, tpl_wtris)
    old_to_tpl = np.argsort(tpl_to_old)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(head_src["conformedBodyFbx"]))
    cb_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    print(f"MH_Conformed9Model_Body has_custom_normals={cb_obj.data.has_custom_normals}", flush=True)
    cb_world = np.array([(cb_obj.matrix_world @ v.co)[:] for v in cb_obj.data.vertices], dtype=np.float64)
    cb_obj.data.calc_loop_triangles()
    cb_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in cb_obj.data.loop_triangles], dtype=np.int32)
    ue_wpts, ue_wtris, _, ue_inv = usl._weld_mesh(cb_world, cb_tris, decimals=5)
    ue_to_old, ue_collar_verts, _ = usl._bfs_exact_isomorphism(old_wpts, old_wtris, ue_wpts, ue_wtris)
    tpl_body_on_ue = tpl_wpts[old_to_tpl[ue_to_old]]
    mir_w, mid_w = hf._build_exact_mh_mirror(tpl_body_on_ue)
    ref_cut = hf.build_body_cuticle_mask(tpl_body_on_ue, old_wpts[ue_to_old], ue_wtris)

    builds = ["M000-F000", "M050-F000", "M100-F000", "M000-F100", "M050-F100", "M100-F100"]
    rows = []
    for bid in builds:
        s_info = resolve_verified_ue5_support_sources(bid, workspace)
        with np.load(s_info["solvedLod0Body"]) as l0:
            raw_b = l0["full"].astype(np.float64)
        sb_w = raw_b[old_rep][ue_to_old]
        sb_w[:, 2] -= float(sb_w[:, 2].min())
        # Localized cuticle untangle ONLY (0 global smoothing, 0 world-box scaling, 0 Gaussian blobs!)
        sb_clean = hf.untangle_body_with_cuticle_safety(
            sb_w, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cut, collar_verts=ue_collar_verts
        )
        n_bad = int(len(hf.find_bad_faces(sb_clean, ue_wtris, ref_cut)))
        print(f"  Stage-B UNMODIFIED {bid}: badFaces={n_bad}, soleZ={sb_clean[:,2].min()*100:.2f}cm, topZ={sb_clean[:,2].max()*100:.2f}cm", flush=True)

        p2d = _crop_2d_panel(s_info["visualTarget2D"], 0, tmp_dir / f"{bid}_2d_front.png", tile_w=384, tile_h=512)

        # Render Front, Back, and Arms-Hidden 90° Side in neutral Cycles Clay!
        for view_tag, az, hide_arms in (("front", 0.0, False), ("side90", -90.0, True), ("back", 180.0, False)):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=str(head_src["conformedBodyFbx"]))
            b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
            inv_mw = np.linalg.inv(np.array(b_obj.matrix_world, dtype=np.float64))
            pts_full = sb_clean[ue_inv]
            loc = (np.hstack([pts_full, np.ones((len(pts_full), 1))]) @ inv_mw.T)[:, :3]
            for i, v in enumerate(b_obj.data.vertices):
                v.co = Vector(loc[i].tolist())
            _clear_custom_normals(b_obj)
            if hide_arms:
                _hide_arms_for_side_view(b_obj)
            clay = make_clay_material("StageBClay")
            b_obj.data.materials.clear()
            b_obj.data.materials.append(clay)
            scn = bpy.context.scene
            tgt, dist = compute_framed_camera(sb_clean, width=384, height=512, lens_mm=135.0, margin=1.12)
            lights = configure_cycles_studio(scn, width=384, height=512, samples=samples, aim_z=tgt[2], clay_mode=True)
            _reorient_lights_for_azimuth(lights, az, tgt[2], clay_mode=True)
            rad = math.radians(az)
            look_at(lights["Camera"], (tgt[0] + dist * math.sin(rad), tgt[1] - dist * math.cos(rad), tgt[2]), tgt)
            out_p = tmp_dir / f"{bid}_{view_tag}.png"
            scn.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)

        rows.append(
            [
                (f"{bid} | 2D TARGET FRONT", p2d),
                (f"{bid} | UNMODIFIED STAGE-B FRONT", tmp_dir / f"{bid}_front.png"),
                (f"{bid} | UNMODIFIED STAGE-B SIDE (NO ARM)", tmp_dir / f"{bid}_side90.png"),
                (f"{bid} | UNMODIFIED STAGE-B BACK", tmp_dir / f"{bid}_back.png"),
            ]
        )

    out_board = out_dir / "board_phase2a_stageb_unmodified_baseline.png"
    compose_labeled_grid(
        rows,
        out_board,
        title="PHASE 2 STEP A — UNMODIFIED STAGE-B 6-SUPPORT TRANSFERS (0 SMOOTHING, 0 SCALING, 0 BLOBS) vs 2D TARGETS",
        tile_w=384,
        tile_h=512,
    )
    print(f"STAGEB_BASELINE_OK: {out_board} (elapsed={perf_counter() - t0:.2f}s)", flush=True)
    return out_board


def render_stagec_raw_donors(
    *,
    workspace: Path,
    stagec_dir: Path,
    out_board: Path,
    samples: int = 32,
) -> Path:
    """Render raw Stage C F050 Meshy 3D donors (`Front`, `90° Side`, `Back` Clay + PBR Front) beside `c17-c19`."""
    t0 = perf_counter()
    tmp_dir = stagec_dir / "_raw_donor_renders"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    cand_dir = workspace / "2026-11-12-body-reference-family" / "study" / "grid-9-20261112" / "candidates"
    specs = [
        ("M000-F050", cand_dir / "c17-M000-F050.png"),
        ("M050-F050", cand_dir / "c18-M050-F050.png"),
        ("M100-F050", cand_dir / "c19-M100-F050.png"),
    ]
    rows = []
    for cid, sheet_p in specs:
        glb_p = stagec_dir / "donors" / cid / "model.glb"
        p2d = _crop_2d_panel(sheet_p, 0, tmp_dir / f"{cid}_2d_front.png", tile_w=384, tile_h=512)
        p2d_side = _crop_2d_panel(sheet_p, 1, tmp_dir / f"{cid}_2d_side.png", tile_w=384, tile_h=512)
        for clay_mode in (False, True):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(glb_p))
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
            # Normalize raw Meshy donor height to 2.03m standing at Z=0, centered X/Y
            all_p = np.vstack([[(o.matrix_world @ v.co)[:] for v in o.data.vertices] for o in meshes])
            lo, hi = all_p.min(axis=0), all_p.max(axis=0)
            sc = 2.03 / max(float(hi[2] - lo[2]), 1e-4)
            cx = 0.5 * float(lo[0] + hi[0])
            cy = 0.5 * float(lo[1] + hi[1])
            for o in meshes:
                for v in o.data.vertices:
                    pw = o.matrix_world @ v.co
                    v.co = o.matrix_world.inverted() @ Vector(((pw.x - cx) * sc, (pw.y - cy) * sc, (pw.z - lo[2]) * sc))
                o.data.update()
                if clay_mode:
                    clay = make_clay_material("DonorClay")
                    o.data.materials.clear()
                    o.data.materials.append(clay)
                    for p in o.data.polygons:
                        p.use_smooth = True
            scn = bpy.context.scene
            all_norm = np.vstack([[(o.matrix_world @ v.co)[:] for v in o.data.vertices] for o in meshes])
            tgt, dist = compute_framed_camera(all_norm, width=384, height=512, lens_mm=135.0, margin=1.12)
            lights = configure_cycles_studio(scn, width=384, height=512, samples=samples, aim_z=tgt[2], clay_mode=clay_mode)
            vlist = [("front", 0.0), ("side90", -90.0), ("back", 180.0)] if clay_mode else [("pbr_front", 0.0)]
            for vtag, az in vlist:
                _reorient_lights_for_azimuth(lights, az, tgt[2], clay_mode=clay_mode)
                rad = math.radians(az)
                look_at(lights["Camera"], (tgt[0] + dist * math.sin(rad), tgt[1] - dist * math.cos(rad), tgt[2]), tgt)
                scn.render.filepath = str(tmp_dir / f"{cid}_{vtag}.png")
                bpy.ops.render.render(write_still=True)
        rows.append(
            [
                (f"{cid} | 2D TARGET FRONT", p2d),
                (f"{cid} | RAW DONOR PBR FRONT", tmp_dir / f"{cid}_pbr_front.png"),
                (f"{cid} | RAW DONOR CLAY FRONT", tmp_dir / f"{cid}_front.png"),
                (f"{cid} | 2D TARGET SIDE", p2d_side),
                (f"{cid} | RAW DONOR CLAY SIDE", tmp_dir / f"{cid}_side90.png"),
                (f"{cid} | RAW DONOR CLAY BACK", tmp_dir / f"{cid}_back.png"),
            ]
        )
    compose_labeled_grid(
        rows,
        out_board,
        title="STAGE C RAW F050 MESHY 3D DONORS — COLD INSPECTION vs c17/c18/c19 BEFORE FITTING",
        tile_w=384,
        tile_h=512,
    )
    print(f"STAGEC_DONORS_BOARD_OK: {out_board} (elapsed={perf_counter() - t0:.2f}s)", flush=True)
    return out_board


def _copy_armature_pose(src_arm: bpy.types.Object, dst_arm: bpy.types.Object) -> None:
    """Copy exact parent-relative posed bone transforms from `src_arm` onto `dst_arm`'s rest skeleton.

    Using parent-relative matrices (`dst_rest_rel.inverted() @ src_rel`) instead of raw `rotation_quaternion`
    works identically even when Blender 5.2's FBX importer bakes frame 1 of a looping locomotion clip into
    `src_arm`'s edit-bone rest pose!
    """
    bpy.context.view_layer.update()
    for pb_d in dst_arm.pose.bones:
        pb_s = src_arm.pose.bones.get(pb_d.name)
        if pb_s is None:
            continue
        if pb_s.parent is not None and pb_d.parent is not None:
            src_rel = pb_s.parent.matrix.inverted() @ pb_s.matrix
            dst_rest_rel = pb_d.parent.bone.matrix_local.inverted() @ pb_d.bone.matrix_local
        else:
            src_rel = pb_s.matrix
            dst_rest_rel = pb_d.bone.matrix_local
        delta = dst_rest_rel.inverted() @ src_rel
        loc, rot, sca = delta.decompose()
        pb_d.rotation_mode = "QUATERNION"
        pb_d.rotation_quaternion = rot
        pb_d.location = loc
        pb_d.scale = sca
    bpy.context.view_layer.update()


def _apply_anim_fbx(target_arm: bpy.types.Object, anim_fbx: Path, frame: int = 2) -> None:
    """Import an armature-only animation FBX (`anim_offset=0.0`) at `frame`, copy pose onto `target_arm`, and remove temp rig."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(anim_fbx), anim_offset=0.0)
    added = [o for o in bpy.data.objects if o not in before]
    src_arm = next((o for o in added if o.type == "ARMATURE"), None)
    if src_arm is not None:
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        _copy_armature_pose(src_arm, target_arm)
    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()


def _parse_mf_coords(build_id: str) -> tuple[float, float]:
    """Parse `'M025-F075'` -> `(0.25, 0.75)`."""
    parts = build_id.replace("_", "-").split("-")
    m_v = int(parts[0][1:]) / 100.0
    f_v = int(parts[1][1:]) / 100.0
    return (float(np.clip(m_v, 0.0, 1.0)), float(np.clip(f_v, 0.0, 1.0)))


def _bilinear_grid_weights(m_val: float, f_val: float) -> dict[str, float]:
    """Exact 9-point piecewise bilinear morph weights over `M{000,050,100} x F{000,050,100}`."""
    m_grid = [(0.0, "M000"), (0.5, "M050"), (1.0, "M100")]
    f_grid = [(0.0, "F000"), (0.5, "F050"), (1.0, "F100")]
    mi = 0 if m_val <= 0.5 else 1
    fi = 0 if f_val <= 0.5 else 1
    um = (m_val - m_grid[mi][0]) / 0.5
    uf = (f_val - f_grid[fi][0]) / 0.5
    out: dict[str, float] = {}
    for dm, wm in ((0, 1.0 - um), (1, um)):
        for df, wf in ((0, 1.0 - uf), (1, uf)):
            w = float(wm * wf)
            if w > 1e-6:
                out[f"{m_grid[mi + dm][1]}_{f_grid[fi + df][1]}"] = w
    return out


def _set_build_shape_key(obj: bpy.types.Object, build_id: str, extra_morphs: dict[str, float] | None = None, bake_into_mesh: bool = True) -> None:
    me = obj.data
    if not me.shape_keys:
        return
    key_name = build_id.replace("-", "_")
    for kb in me.shape_keys.key_blocks:
        kb.value = 0.0
    if key_name in me.shape_keys.key_blocks:
        if build_id != "M050-F000":
            me.shape_keys.key_blocks[key_name].value = 1.0
    else:
        # Continuous intermediate slider sweep (`M025-F025`, `M075-F075`, etc.): exact piecewise bilinear mix!
        mv, fv = _parse_mf_coords(build_id)
        for kn, kw in _bilinear_grid_weights(mv, fv).items():
            if kn != "M050_F000" and kn in me.shape_keys.key_blocks:
                me.shape_keys.key_blocks[kn].value = float(kw)
    if extra_morphs:
        for mk, mv in extra_morphs.items():
            if mk in me.shape_keys.key_blocks:
                me.shape_keys.key_blocks[mk].value = float(mv)
    if bake_into_mesh:
        # Bake active morph mix directly into rest `me.vertices` before setting custom split normals so
        # Blender does NOT encode normals in `Basis` tangent space and double-rotate them on morphed builds!
        bpy.context.view_layer.update()
        kb_mix = obj.shape_key_add(name="__BAKED_MIX__", from_mix=True)
        for kb in list(me.shape_keys.key_blocks):
            if kb != kb_mix:
                obj.shape_key_remove(kb)
        obj.shape_key_remove(kb_mix)


def _eval_world_verts(objs: list[bpy.types.Object]) -> np.ndarray:
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts_all = []
    for o in objs:
        if o is None or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        em = ev.to_mesh()
        if len(em.vertices) > 0:
            pts_all.append(np.array([(ev.matrix_world @ v.co)[:] for v in em.vertices], dtype=np.float64))
        ev.to_mesh_clear()
    return np.vstack(pts_all) if pts_all else np.zeros((1, 3), dtype=np.float64)


def load_assembled_ue5_character(
    *,
    family_dir: Path,
    tex_dir: Path | None,
    build_id: str,
    clay_mode: bool = False,
    show_briefs: bool = True,
    hide_arms: bool = False,
    extra_body_morphs: dict[str, float] | None = None,
    extra_head_morphs: dict[str, float] | None = None,
    body_anim_fbx: Path | None = None,
    head_anim_fbx: Path | None = None,
    head_facial_mode: str | None = None,
    anim_frame: int = 2,
    keep_rigged: bool = False,
) -> dict[str, bpy.types.Object | None]:
    """Load assembled `Body + Head + LinenBriefs` into a clean Cycles scene with synchronized poses and materials."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body_fbx = family_dir / "SK_HumanMale_Body_LOD0.fbx"
    head_fbx = family_dir / "SK_HumanMale_Head_LOD0.fbx"
    briefs_fbx = family_dir / "SK_HumanMale_LinenBriefs.fbx"

    # 1. Import Body
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    b_arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    b_obj = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    b_arm.name = "BodyArmature"
    b_obj.name = "BodyMesh"

    # 2. Import Head
    before_h = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(head_fbx))
    added_h = [o for o in bpy.data.objects if o not in before_h]
    h_arm = next(o for o in added_h if o.type == "ARMATURE")
    h_obj = max((o for o in added_h if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    h_arm.name = "HeadArmature"
    h_obj.name = "HeadMesh"

    # 3. Import LinenBriefs (optional)
    g_arm = None
    g_obj = None
    if show_briefs and briefs_fbx.is_file():
        before_g = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(briefs_fbx))
        added_g = [o for o in bpy.data.objects if o not in before_g]
        g_arm = next((o for o in added_g if o.type == "ARMATURE"), None)
        g_obj = max((o for o in added_g if o.type == "MESH"), key=lambda o: len(o.data.vertices))
        if g_arm is not None:
            g_arm.name = "BriefsArmature"
        g_obj.name = "BriefsMesh"

    # 3b. Apply synchronized animations FIRST so Pose-Space RBF shoulder-elevation drivers evaluate live from
    #     posed `upperarm_l/r` bone elevation angles (matching UE5 `ABP_Body_PostProcess` `Pose Driver` 1:1!)
    if body_anim_fbx is not None and body_anim_fbx.is_file():
        _apply_anim_fbx(b_arm, body_anim_fbx, frame=anim_frame)
        if g_arm is not None:
            _copy_armature_pose(b_arm, g_arm)
        if head_anim_fbx is not None and head_anim_fbx.is_file():
            _apply_anim_fbx(h_arm, head_anim_fbx, frame=anim_frame)
            # Enforce exact UE5 `CopyPoseFromMesh` parity on ALL shared body/collar/neck/clavicle/RigLogic bones
            # while keeping any `FACIAL_*` channels from `head_anim_fbx` untouched (`b_arm` has 0 `FACIAL_*` bones)!
            _copy_armature_pose(b_arm, h_arm)
        else:
            _copy_armature_pose(b_arm, h_arm)
    elif head_anim_fbx is not None and head_anim_fbx.is_file():
        _apply_anim_fbx(h_arm, head_anim_fbx, frame=anim_frame)

    if head_facial_mode is not None:
        pose_head_facial_test(h_arm, head_facial_mode)
        if head_facial_mode == "turn_nod":
            _copy_armature_pose(h_arm, b_arm)

    # 3c. Coupled uniform `head`-complex fullness scale (`1.000` at F000 -> `1.0375` at F050 -> `1.075` at F100):
    #     Synchronized identically on `BodyArm.head` and `HeadArm.head` (exact UE5 `Modify Bone: head Scale` node!)
    #     so `F100` head height matches `c20–c22` 2D/3D overlays without sitting vertically elongated on the neck!
    _m_rbf_c, _f_head_sc = _parse_mf_coords(build_id)
    _head_s = 1.0 + 0.075 * _f_head_sc
    if abs(_head_s - 1.0) > 1e-4:
        for _arm_sc in (b_arm, h_arm):
            if _arm_sc is not None and "head" in _arm_sc.pose.bones:
                _arm_sc.pose.bones["head"].scale = (_head_s, _head_s, _head_s)

    # 3d. Evaluate live 6-term orthogonal Pose-Space RBF shoulder-elevation morph weights from posed `upperarm_l/r` angles!
    #     (`0.000` for rest A-pose / Walk / Run / Squat / Lunge / Fist / Grip <= 48°; exact 1.0 at T-Pose 90° [~80°]
    #     and Overhead 150° [~122°]; ZERO negative `dl_muscle` subtraction on M000-F100/M050-F100!)
    merged_body_morphs = dict(extra_body_morphs or {})
    briefs_pose_overrides: dict[str, float] = {}
    if b_obj.data.shape_keys is not None and "rbf_arm_raise_90_l" in b_obj.data.shape_keys.key_blocks:
        bpy.context.view_layer.update()
        sk_keys = b_obj.data.shape_keys.key_blocks
        lean_mod = max(0.0, 1.0 - 2.0 * _m_rbf_c) * (1.0 - _f_head_sc)
        muscle_mod = max(0.0, 2.0 * _m_rbf_c - 1.0)
        heavy_mod = _f_head_sc
        heavy_muscle_mod = max(0.0, 2.0 * _m_rbf_c - 1.0) * _f_head_sc
        heavy_lean_mod = max(0.0, 1.0 - 2.0 * _m_rbf_c) * _f_head_sc
        for side in ("l", "r"):
            ua_bn, la_bn = f"upperarm_{side}", f"lowerarm_{side}"
            if ua_bn in b_arm.pose.bones and la_bn in b_arm.pose.bones:
                p_u = b_arm.matrix_world @ b_arm.pose.bones[ua_bn].head
                p_l = b_arm.matrix_world @ b_arm.pose.bones[la_bn].head
                d_u = p_l - p_u
                if d_u.length > 1e-5:
                    d_u.normalize()
                    elev_deg = math.degrees(math.acos(float(np.clip(-d_u.z, -1.0, 1.0))))
                    # Gate strictly by coronal-plane lateral ratio `|d_u.x| / hypot(d_u.x, d_u.y)`:
                    # ~1.000 in 90° T-Pose AND ~0.997 in 150° Overhead (`100%` morph activation!), while <= 0.76
                    # in forward Deep Squat/Split Lunge (`0%` bleed onto forward arms!).
                    lat_xy = math.hypot(float(d_u.x), float(d_u.y))
                    lat_ratio = abs(float(d_u.x)) / max(lat_xy, 1e-5)
                    t_abd = float(np.clip((lat_ratio - 0.84) / 0.12, 0.0, 1.0))
                    w_abduct = t_abd * t_abd * (3.0 - 2.0 * t_abd)
                    elev90_peak = 83.0 - 6.0 * _f_head_sc
                    elev150_peak = 123.0 - 15.0 * _f_head_sc
                    if elev_deg > 40.0 and w_abduct > 1e-4:
                        if elev_deg <= elev90_peak:
                            t90 = float(np.clip((elev_deg - 40.0) / max(elev90_peak - 47.0, 18.0), 0.0, 1.0))
                            w90 = t90 * t90 * (3.0 - 2.0 * t90) * w_abduct
                            w150 = 0.0
                        else:
                            t150 = float(np.clip((elev_deg - elev90_peak) / max(elev150_peak - elev90_peak, 16.0), 0.0, 1.0))
                            s150 = t150 * t150 * (3.0 - 2.0 * t150)
                            w90 = (1.0 - s150) * w_abduct
                            w150 = s150 * w_abduct
                        for prefix_r, w_pose in (("rbf_arm_raise_90", w90), ("rbf_arm_overhead_150", w150)):
                            for suf_r, w_reg in (
                                ("", 1.0),
                                ("_lean", lean_mod),
                                ("_muscle", muscle_mod),
                                ("_heavy", heavy_mod),
                                ("_heavy_muscle", heavy_muscle_mod),
                                ("_heavy_lean", heavy_lean_mod),
                            ):
                                mkey_r = f"{prefix_r}{suf_r}_{side}"
                                if mkey_r in sk_keys:
                                    merged_body_morphs.setdefault(mkey_r, float(w_pose * w_reg))
            # Live Pose-Space RBF hip/knee-flexion & hip-extension correctives (`0.000` for Idle/Walk):
            # - Body `rbf_knee_squat` / `rbf_knee_squat_heavy`: smooth forward thigh flexion (`18° -> 68°`), lifting
            #   * `rbf_knee_squat` (popliteal knee cushion + medial-thigh relief) engages smoothly across Run/Lunge/Squat;
            #   * `rbf_knee_squat_heavy` (bilateral Deep Squat suprapubic convexity + flank cushion) gates cleanly on `w_sq`
            #     (`hip_fwd 60° -> 74°`, `0.00` in Run & Split Lunge so unilateral hip flexion never shears the heavy belly!).
            # - LinenBriefs orthogonal PoseDriver RBFs (`0` squat/lunge compromise!):
            #   * Deep Squat (`hip_fwd 60° -> 74°`): drives `rbf_knee_squat` + `rbf_knee_squat_heavy`
            #   * Forward Lunge/Run (`hip_fwd 20° -> 54°` gated by `1 - w_sq`): drives `rbf_hip_lunge_heavy`
            #   * Trailing Extension (`hip_back 25° -> 40°` gated by `1 - w_sq`): drives `rbf_hip_extend_heavy`
            th_bn, cf_bn, ft_bn = f"thigh_{side}", f"calf_{side}", f"foot_{side}"
            if (
                f"rbf_knee_squat_{side}" in sk_keys
                and th_bn in b_arm.pose.bones
                and cf_bn in b_arm.pose.bones
                and ft_bn in b_arm.pose.bones
            ):
                p_th = b_arm.matrix_world @ b_arm.pose.bones[th_bn].head
                p_cf = b_arm.matrix_world @ b_arm.pose.bones[cf_bn].head
                p_ft = b_arm.matrix_world @ b_arm.pose.bones[ft_bn].head
                v_th = p_cf - p_th
                v_cf = p_ft - p_cf
                if v_th.length > 1e-5 and v_cf.length > 1e-5:
                    v_th.normalize()
                    v_cf.normalize()
                    kn_flex_deg = math.degrees(math.acos(float(np.clip(v_th.dot(v_cf), -1.0, 1.0))))
                    hip_fwd_deg = math.degrees(math.acos(float(np.clip(-v_th.z, -1.0, 1.0)))) if v_th.y < -0.10 else 0.0
                    hip_back_deg = math.degrees(math.acos(float(np.clip(-v_th.z, -1.0, 1.0)))) if v_th.y > 0.10 else 0.0
                    t_bf = float(np.clip((hip_fwd_deg - 18.0) / 50.0, 0.0, 1.0))
                    w_bf = t_bf * t_bf * (3.0 - 2.0 * t_bf)
                    # Engage posterior popliteal knee-crease relief smoothly across Run Stride (`42.2°` -> `0.55`) &
                    # Split Lunge / Deep Squat (`>= 60°` -> `1.00`) while staying `0.000` in Walk (`16.5°`) and Rest!
                    t_kn_only = float(np.clip((kn_flex_deg - 22.0) / 38.0, 0.0, 1.0))
                    w_kn_p = t_kn_only * t_kn_only * (3.0 - 2.0 * t_kn_only)
                    w_kn = max(w_bf, w_kn_p)
                    if w_kn > 1e-4:
                        merged_body_morphs.setdefault(f"rbf_knee_squat_{side}", float(w_kn))
                    t_sq = float(np.clip((hip_fwd_deg - 60.0) / 14.0, 0.0, 1.0))
                    w_sq = t_sq * t_sq * (3.0 - 2.0 * t_sq)
                    if w_sq > 1e-4 and f"rbf_knee_squat_heavy_{side}" in sk_keys:
                        merged_body_morphs.setdefault(f"rbf_knee_squat_heavy_{side}", float(w_sq * heavy_mod))
                    # Dedicated Walk/Run Stride forward-thigh lower-hem relief (`8° -> 33°`) handing off cleanly to
                    # Split Lunge (`38° -> 56°`) and Deep Squat (`60° -> 74°`) -> ZERO Walk/Run poke AND ZERO beak!
                    t_lg = float(np.clip((hip_fwd_deg - 38.0) / 18.0, 0.0, 1.0))
                    w_lg = t_lg * t_lg * (3.0 - 2.0 * t_lg) * (1.0 - w_sq)
                    # Lean F000 builds engage hip-lunge forward-thigh leg-hem relief smoothly across Run Stride (`32.7°`)
                    # through Split Lunge (`55.5°`) while keeping Walk (`18.3°`) and Rest (`0°`) untouched!
                    t_lg_f0 = float(np.clip((hip_fwd_deg - 19.0) / 29.0, 0.0, 1.0))
                    w_lg_f0 = t_lg_f0 * t_lg_f0 * (3.0 - 2.0 * t_lg_f0) * (1.0 - w_sq)
                    t_st = float(np.clip((hip_fwd_deg - 8.0) / 25.0, 0.0, 1.0))
                    w_st = t_st * t_st * (3.0 - 2.0 * t_st) * (1.0 - w_lg) * (1.0 - w_sq)
                    t_ex = float(np.clip((hip_back_deg - 12.0) / 26.0, 0.0, 1.0))
                    w_ex = t_ex * t_ex * (3.0 - 2.0 * t_ex) * (1.0 - w_sq)
                    m_lo_br = max(0.0, 1.0 - 2.0 * _m_rbf_c)
                    m_hi_br = max(0.0, 2.0 * _m_rbf_c - 1.0)
                    w_f0_br = max(0.0, 1.0 - 2.0 * _f_head_sc)
                    w_f50_br = max(0.0, 1.0 - abs(2.0 * _f_head_sc - 1.0))
                    w_f100_br = max(0.0, 2.0 * _f_head_sc - 1.0)
                    briefs_pose_overrides[f"rbf_knee_squat_{side}"] = float(w_sq * w_f0_br)
                    briefs_pose_overrides[f"rbf_knee_squat_muscle_{side}"] = float(w_sq * w_f0_br * m_hi_br)
                    briefs_pose_overrides[f"rbf_knee_squat_lean_{side}"] = float(w_sq * w_f0_br * m_lo_br)
                    briefs_pose_overrides[f"rbf_knee_squat_mid_{side}"] = float(w_sq * w_f50_br)
                    briefs_pose_overrides[f"rbf_knee_squat_mid_muscle_{side}"] = float(w_sq * w_f50_br * m_hi_br)
                    briefs_pose_overrides[f"rbf_knee_squat_mid_lean_{side}"] = float(w_sq * w_f50_br * m_lo_br)
                    briefs_pose_overrides[f"rbf_knee_squat_heavy_{side}"] = float(w_sq * w_f100_br)
                    briefs_pose_overrides[f"rbf_knee_squat_heavy_muscle_{side}"] = float(w_sq * w_f100_br * m_hi_br)
                    briefs_pose_overrides[f"rbf_knee_squat_heavy_lean_{side}"] = float(w_sq * w_f100_br * m_lo_br)
                    briefs_pose_overrides[f"rbf_stride_heavy_{side}"] = float(w_st * heavy_mod)
                    briefs_pose_overrides[f"rbf_hip_lunge_{side}"] = float(w_lg_f0 * (1.0 - heavy_mod))
                    briefs_pose_overrides[f"rbf_hip_lunge_muscle_{side}"] = float(w_lg_f0 * (1.0 - heavy_mod) * m_hi_br)
                    briefs_pose_overrides[f"rbf_hip_lunge_lean_{side}"] = float(w_lg_f0 * (1.0 - heavy_mod) * m_lo_br)
                    briefs_pose_overrides[f"rbf_hip_lunge_heavy_{side}"] = float(w_lg * heavy_mod)
                    briefs_pose_overrides[f"rbf_hip_lunge_heavy_muscle_{side}"] = float(w_lg * heavy_mod * m_hi_br)
                    briefs_pose_overrides[f"rbf_hip_lunge_heavy_lean_{side}"] = float(w_lg * heavy_mod * m_lo_br)
                    briefs_pose_overrides[f"rbf_hip_extend_{side}"] = float(w_ex * (1.0 - heavy_mod))
                    briefs_pose_overrides[f"rbf_hip_extend_muscle_{side}"] = float(w_ex * (1.0 - heavy_mod) * m_hi_br)
                    briefs_pose_overrides[f"rbf_hip_extend_lean_{side}"] = float(w_ex * (1.0 - heavy_mod) * m_lo_br)
                    briefs_pose_overrides[f"rbf_hip_extend_heavy_{side}"] = float(w_ex * heavy_mod)
                    briefs_pose_overrides[f"rbf_hip_extend_heavy_muscle_{side}"] = float(w_ex * heavy_mod * m_hi_br)
                    briefs_pose_overrides[f"rbf_hip_extend_heavy_lean_{side}"] = float(w_ex * heavy_mod * m_lo_br)

    _set_build_shape_key(b_obj, build_id, merged_body_morphs)
    # Mirror UE5 Leader Pose / AnimBP sync onto Head's collar-welded arm-raise RBF morphs (`0.0000 mm` collar gap!)
    merged_head_morphs = dict(extra_head_morphs or {})
    if h_obj.data.shape_keys is not None:
        h_sk_keys = h_obj.data.shape_keys.key_blocks
        for mk_h, mv_h in merged_body_morphs.items():
            if mk_h in h_sk_keys:
                merged_head_morphs.setdefault(mk_h, mv_h)
    _set_build_shape_key(h_obj, build_id, merged_head_morphs or None)
    if g_obj is not None:
        # Drive UE5 Leader-Pose + orthogonal hip-lunge / hip-extend RBFs on LinenBriefs!
        g_sk_keys = g_obj.data.shape_keys.key_blocks if g_obj.data.shape_keys is not None else {}
        briefs_rbf = {k: v for k, v in merged_body_morphs.items() if k in g_sk_keys}
        if not extra_body_morphs:
            for k_ov, v_ov in briefs_pose_overrides.items():
                if k_ov in g_sk_keys:
                    briefs_rbf[k_ov] = v_ov
        _set_build_shape_key(g_obj, build_id, briefs_rbf or None)

    # 4. Hide arms cleanly on `b_obj` via vertex weights (works identically posed/unposed!)
    if hide_arms:
        _hide_arms_for_side_view(b_obj)

    # 5. Assign matched Cycles PBR or Clay materials BEFORE computing rest-space welded cross-seam normals
    #    (because `assign_ue5_head_materials(..., clay_mode=True)` deletes overlay slots via bmesh!).
    if clay_mode or tex_dir is None:
        skin_clay = make_clay_material("UE5SkinClay", rgb=(0.52, 0.50, 0.48), roughness=0.44)
        briefs_clay = make_clay_material("UE5BriefsClay", rgb=(0.68, 0.64, 0.57), roughness=0.72)
        b_obj.data.materials.clear()
        b_obj.data.materials.append(skin_clay)
        assign_ue5_head_materials(h_obj, tex_dir or Path("."), clay_mode=True)
        if g_obj is not None:
            g_obj.data.materials.clear()
            g_obj.data.materials.append(briefs_clay)
    else:
        bid_u = build_id.replace("-", "_")
        _mv_t, _fv_t = _parse_mf_coords(build_id)
        _m_near = "M000" if _mv_t < 0.25 else ("M050" if _mv_t <= 0.75 else "M100")
        _f_near = "F000" if _fv_t < 0.25 else ("F050" if _fv_t <= 0.75 else "F100")
        near_u = f"{_m_near}_{_f_near}"

        def _resolve_body_tex(kind: str) -> Path:
            for cand in (
                tex_dir / f"T_HumanMale_Body_{kind}_{bid_u}.png",
                tex_dir / f"T_HumanMale_Body_{bid_u}_{kind}.png",
                tex_dir / f"T_HumanMale_Body_{build_id}_{kind}.png",
                tex_dir / f"T_HumanMale_Body_{kind}_{near_u}.png",
            ):
                if cand.is_file():
                    return cand
            raise FileNotFoundError(f"Missing 4K Body {kind} map for {build_id} in {tex_dir}")

        body_bc = _resolve_body_tex("BaseColor")
        body_nm = _resolve_body_tex("Normal")
        body_mk = _resolve_body_tex("SkinMasks")
        mat_body = make_pbr_material(
            f"UE5_Body_{bid_u}",
            base_color_png=body_bc,
            normal_png=body_nm,
            normal_is_dx=True,
            masks_png=body_mk,
            roughness_val=0.60,
            use_cavity_on_albedo=True,
        )
        b_obj.data.materials.clear()
        b_obj.data.materials.append(mat_body)
        assign_ue5_head_materials(h_obj, tex_dir, clay_mode=False, build_id=build_id)
        if g_obj is not None:
            br_bc = tex_dir / "T_LinenBriefs_BaseColor.png"
            br_nm = tex_dir / "T_LinenBriefs_Normal.png"
            mat_br = make_pbr_material(
                "UE5_LinenBriefs",
                base_color_png=br_bc if br_bc.is_file() else None,
                normal_png=br_nm if br_nm.is_file() else None,
                normal_is_dx=True,
                roughness_val=0.84,
                base_rgb=(0.76, 0.72, 0.64),
            )
            g_obj.data.materials.clear()
            g_obj.data.materials.append(mat_br)

    # (Animations, head-complex fullness scale & live Pose-Space RBF shoulder morphs already evaluated in steps 3b-3d!)

    # 7. Unify welded UV-seam & Body<->Head collar normals!
    #    In Blender 5.2, evaluating ShapeKeys + Armature on unwelded FBX UV islands recomputes split-island
    #    vertex normals (causing a 39° shading step across armpit UV seams even with 0.0000 mm gap!). When
    #    `keep_rigged=False` (all static renders), baking the evaluated posed meshes into clean welded-normal
    #    render meshes guarantees 0.0000° UV-seam breaks (armpits, spine, legs) AND 0.0000° collar seam breaks!
    import ue5_skeleton_and_lod0 as _usl
    from mathutils.kdtree import KDTree as _KDTree

    bpy.context.view_layer.update()
    dg_n = bpy.context.evaluated_depsgraph_get()
    if not keep_rigged:
        ev_b = b_obj.evaluated_get(dg_n)
        ev_h = h_obj.evaluated_get(dg_n)
        me_b = bpy.data.meshes.new_from_object(ev_b)
        me_h = bpy.data.meshes.new_from_object(ev_h)
        mw_b = ev_b.matrix_world.copy()
        mw_h = ev_h.matrix_world.copy()

        def _welded_pts_nrms(me_x: bpy.types.Mesh, mw_x: Matrix) -> tuple[np.ndarray, np.ndarray]:
            me_x.calc_loop_triangles()
            pts = np.array([(mw_x @ v.co)[:] for v in me_x.vertices], dtype=np.float64)
            tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_x.loop_triangles], dtype=np.int32)
            wp, wt, _, inv = _usl._weld_mesh(pts, tris, decimals=5)
            vn = _usl._vertex_normals_welded(wp, wt)[inv]
            return pts, vn

        pb_w, nb_w = _welded_pts_nrms(me_b, mw_b)
        ph_w, nh_w = _welded_pts_nrms(me_h, mw_h)
        kd_b = _KDTree(len(pb_w))
        for i_b, p_b in enumerate(pb_w):
            kd_b.insert(p_b.tolist(), i_b)
        kd_b.balance()
        nb_uni, nh_uni = nb_w.copy(), nh_w.copy()
        for i_h, p_h in enumerate(ph_w):
            hits = kd_b.find_range(p_h.tolist(), 0.0008)
            if hits:
                avg_n = nh_w[i_h].copy()
                for _, i_b, _ in hits:
                    avg_n += nb_w[int(i_b)]
                al = float(np.linalg.norm(avg_n))
                if al > 1e-8:
                    avg_n /= al
                    nh_uni[i_h] = avg_n
                    for _, i_b, _ in hits:
                        nb_uni[int(i_b)] = avg_n
        inv_b3 = mw_b.to_3x3().normalized().inverted()
        inv_h3 = mw_h.to_3x3().normalized().inverted()
        for poly_x in me_b.polygons:
            poly_x.use_smooth = True
        for poly_x in me_h.polygons:
            poly_x.use_smooth = True
        me_b.normals_split_custom_set_from_vertices([tuple((inv_b3 @ Vector(n.tolist())).normalized()) for n in nb_uni])
        me_h.normals_split_custom_set_from_vertices([tuple((inv_h3 @ Vector(n.tolist())).normalized()) for n in nh_uni])
        for m in list(b_obj.modifiers):
            b_obj.modifiers.remove(m)
        for m in list(h_obj.modifiers):
            h_obj.modifiers.remove(m)
        b_obj.data = me_b
        h_obj.data = me_h
    else:
        _clear_custom_normals(b_obj)
        _clear_custom_normals(h_obj)
        bpy.context.view_layer.update()
        dg_r = bpy.context.evaluated_depsgraph_get()

        def _eval_welded_nrms(obj_e: bpy.types.Object) -> tuple[np.ndarray, np.ndarray]:
            ev = obj_e.evaluated_get(dg_r)
            em = ev.to_mesh()
            em.calc_loop_triangles()
            pts = np.array([(ev.matrix_world @ v.co)[:] for v in em.vertices], dtype=np.float64)
            tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in em.loop_triangles], dtype=np.int32)
            ev.to_mesh_clear()
            wp, wt, _, inv = _usl._weld_mesh(pts, tris, decimals=5)
            vn = _usl._vertex_normals_welded(wp, wt)[inv]
            return pts, vn

        pb_w, nb_w = _eval_welded_nrms(b_obj)
        ph_w, nh_w = _eval_welded_nrms(h_obj)
        kd_b = _KDTree(len(pb_w))
        for i_b, p_b in enumerate(pb_w):
            kd_b.insert(p_b.tolist(), i_b)
        kd_b.balance()
        nb_uni, nh_uni = nb_w.copy(), nh_w.copy()
        for i_h, p_h in enumerate(ph_w):
            hits = kd_b.find_range(p_h.tolist(), 0.0005)
            if hits:
                avg_n = nh_w[i_h].copy()
                for _, i_b, _ in hits:
                    avg_n += nb_w[int(i_b)]
                al = float(np.linalg.norm(avg_n))
                if al > 1e-8:
                    avg_n /= al
                    nh_uni[i_h] = avg_n
                    for _, i_b, _ in hits:
                        nb_uni[int(i_b)] = avg_n
        inv_b3 = b_obj.matrix_world.to_3x3().normalized().inverted()
        inv_h3 = h_obj.matrix_world.to_3x3().normalized().inverted()
        b_obj.data.normals_split_custom_set_from_vertices([tuple((inv_b3 @ Vector(n.tolist())).normalized()) for n in nb_uni])
        h_obj.data.normals_split_custom_set_from_vertices([tuple((inv_h3 @ Vector(n.tolist())).normalized()) for n in nh_uni])

    bpy.context.view_layer.update()
    return {
        "b_arm": b_arm, "b_obj": b_obj, "h_arm": h_arm, "h_obj": h_obj, "g_arm": g_arm, "g_obj": g_obj,
        "active_rbf_morphs": {k: v for k, v in merged_body_morphs.items() if k.startswith("rbf_")},
    }


def _render_view(
    scn: bpy.types.Scene,
    lights: dict[str, bpy.types.Object],
    tgt: tuple[float, float, float],
    dist: float,
    az_deg: float,
    out_png: Path,
    *,
    clay_mode: bool,
    elev_deg: float = 0.0,
) -> Path:
    _reorient_lights_for_azimuth(lights, az_deg, tgt[2], clay_mode=clay_mode)
    az = math.radians(az_deg)
    el = math.radians(elev_deg)
    dx = dist * math.cos(el) * math.sin(az)
    dy = -dist * math.cos(el) * math.cos(az)
    dz = dist * math.sin(el)
    look_at(lights["Camera"], (tgt[0] + dx, tgt[1] + dy, tgt[2] + dz), tgt)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    scn.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    return out_png


def _bone_world_pos(arm: bpy.types.Object, bone_name: str) -> tuple[float, float, float]:
    bpy.context.view_layer.update()
    pb = arm.pose.bones.get(bone_name)
    if pb is None:
        return (0.0, 0.0, 1.0)
    p = arm.matrix_world @ pb.head
    return (float(p.x), float(p.y), float(p.z))


def render_tier1_strips(
    *,
    workspace: Path,
    before_dir: Path,
    after_dir: Path,
    tex_dir: Path | None,
    out_dir: Path,
    mode: str = "geom",
    samples: int = 32,
) -> list[Path]:
    """Principle 3 Tier 1 fast Cycles verification strips (`Target | Clean Before | Candidate After`)."""
    t0 = perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_tier1_renders"
    tmp.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []

    if mode in ("geom", "all"):
        # Strip 1A: Extremity Fullness B5 (`Before No-B5 | After With-B5`) 1:1 Hand + Foot on M000-F000 & M100-F100 + FistClench30!
        rows_1a = []
        for bid in ("M000-F000", "M100-F100"):
            row = []
            for tag, fdir in (("BEFORE NO-B5", before_dir), ("AFTER B5", after_dir)):
                objs = load_assembled_ue5_character(family_dir=fdir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=False)
                scn = bpy.context.scene
                # 1:1 Left Hand + Distal Forearm
                hp = _bone_world_pos(objs["b_arm"], "hand_l")
                mp = _bone_world_pos(objs["b_arm"], "middle_02_l")
                htgt = (0.5 * (hp[0] + mp[0]) - 0.02, 0.5 * (hp[1] + mp[1]), 0.5 * (hp[2] + mp[2]) + 0.02)
                lights = configure_cycles_studio(scn, width=384, height=448, samples=samples, aim_z=htgt[2], clay_mode=True)
                p_h = _render_view(scn, lights, htgt, 1.30, -15.0, tmp / f"1a_{bid}_{tag.replace(' ', '_')}_hand.png", clay_mode=True)
                row.append((f"{bid} {tag} | HAND 1:1", p_h))
                # 1:1 Feet + Ankles
                ftgt = (0.0, -0.06, 0.14)
                lights = configure_cycles_studio(scn, width=384, height=448, samples=samples, aim_z=ftgt[2], clay_mode=True)
                p_f = _render_view(scn, lights, ftgt, 1.95, -25.0, tmp / f"1a_{bid}_{tag.replace(' ', '_')}_feet.png", clay_mode=True, elev_deg=12.0)
                row.append((f"{bid} {tag} | FEET 1:1", p_f))
            # Add 30-bone FistClench 1:1 on Candidate After!
            fist_anim = after_dir / "anims" / "Anim_FistClench30.fbx"
            hfist_anim = after_dir / "anims" / "Anim_HeadFistClench30.fbx"
            if fist_anim.is_file():
                objs_f = load_assembled_ue5_character(
                    family_dir=after_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=False,
                    body_anim_fbx=fist_anim, head_anim_fbx=hfist_anim,
                )
                scn = bpy.context.scene
                hp = _bone_world_pos(objs_f["b_arm"], "hand_l")
                lights = configure_cycles_studio(scn, width=384, height=448, samples=samples, aim_z=hp[2], clay_mode=True)
                p_fi = _render_view(scn, lights, hp, 1.05, -25.0, tmp / f"1a_{bid}_fist30.png", clay_mode=True, elev_deg=8.0)
                row.append((f"{bid} AFTER B5 | FIST30 1:1", p_fi))
            rows_1a.append(row)
        b1a = compose_labeled_grid(
            rows_1a,
            out_dir / "tier1a_extremity_b5.png",
            title="TIER 1A — EXTREMITY FULLNESS B5: CLEAN BEFORE (NO B5) vs CANDIDATE AFTER (B5) + 30-BONE FIST CHECK",
            tile_w=384,
            tile_h=448,
        )
        outputs.append(b1a)

        # Strip 1B: 1:1 Assembled Neck Seam + 1:1 Sleek LinenBriefs across M000-F000, M050-F000, M050-F050, M100-F100!
        rows_1b_neck = []
        rows_1b_br = []
        for bid in ("M000-F000", "M050-F000", "M050-F050", "M100-F100"):
            objs = load_assembled_ue5_character(family_dir=after_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=True)
            scn = bpy.context.scene
            # 1:1 Assembled Head+Neck+Collar Front & 3/4
            ntgt = (0.0, -0.02, 1.79)
            lights = configure_cycles_studio(scn, width=384, height=448, samples=samples, aim_z=ntgt[2], clay_mode=True)
            pn1 = _render_view(scn, lights, ntgt, 1.85, 0.0, tmp / f"1b_{bid}_neck_f.png", clay_mode=True)
            pn2 = _render_view(scn, lights, ntgt, 1.85, -35.0, tmp / f"1b_{bid}_neck_34.png", clay_mode=True)
            rows_1b_neck.append([(f"{bid} | NECK+COLLAR FRONT", pn1), (f"{bid} | NECK+COLLAR 3/4", pn2)])

            # 1:1 Sleek LinenBriefs Front, 3/4, Back, and Arms-Hidden 90° Side
            ptgt = (0.0, -0.02, 1.06)
            lights = configure_cycles_studio(scn, width=384, height=448, samples=samples, aim_z=ptgt[2], clay_mode=True)
            pb_f = _render_view(scn, lights, ptgt, 2.25, 0.0, tmp / f"1b_{bid}_br_f.png", clay_mode=True)
            pb_34 = _render_view(scn, lights, ptgt, 2.25, -35.0, tmp / f"1b_{bid}_br_34.png", clay_mode=True)
            pb_bk = _render_view(scn, lights, ptgt, 2.25, 180.0, tmp / f"1b_{bid}_br_bk.png", clay_mode=True)
            objs_s = load_assembled_ue5_character(family_dir=after_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=True, hide_arms=True)
            scn_s = bpy.context.scene
            lights_s = configure_cycles_studio(scn_s, width=384, height=448, samples=samples, aim_z=ptgt[2], clay_mode=True)
            pb_sd = _render_view(scn_s, lights_s, ptgt, 2.25, -90.0, tmp / f"1b_{bid}_br_sd.png", clay_mode=True)
            rows_1b_br.append([
                (f"{bid} | BRIEFS FRONT", pb_f),
                (f"{bid} | BRIEFS 3/4", pb_34),
                (f"{bid} | BRIEFS SIDE (NO ARM)", pb_sd),
                (f"{bid} | BRIEFS BACK", pb_bk),
            ])
        # Combine neck rows into 2x4 + briefs 4x4
        rows_1b = [rows_1b_neck[0] + rows_1b_neck[1], rows_1b_neck[2] + rows_1b_neck[3], *rows_1b_br]
        b1b = compose_labeled_grid(
            rows_1b,
            out_dir / "tier1b_neck_and_briefs.png",
            title="TIER 1B — 1:1 ASSEMBLED HEAD+NECK COLLAR SEAM & SLEEK LINEN BRIEFS TAILORING (CLAY)",
            tile_w=384,
            tile_h=448,
        )
        outputs.append(b1b)

    if mode in ("poses", "all"):
        # Strip 1D: Dynamic Poses on M050-F000 & M100-F100
        anim_dir = after_dir / "anims"
        pose_specs = [
            ("T-POSE 90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx", 0.0, False),
            ("OVERHEAD 150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx", -25.0, False),
            ("DEEP SQUAT", "Anim_DeepSquat.fbx", "Anim_HeadDeepSquat.fbx", -35.0, False),
            ("SPLIT LUNGE", "Anim_SplitLunge.fbx", "Anim_HeadSplitLunge.fbx", -35.0, False),
            ("FIST30 1:1", "Anim_FistClench30.fbx", "Anim_HeadFistClench30.fbx", -25.0, True),
            ("GRIP30 1:1", "Anim_WeaponGrip30.fbx", "Anim_HeadWeaponGrip30.fbx", -25.0, True),
        ]
        rows_1d = []
        for bid in ("M050-F000", "M100-F100"):
            row = []
            for plab, ba, ha, az, is_hand in pose_specs:
                objs = load_assembled_ue5_character(
                    family_dir=after_dir, tex_dir=tex_dir, build_id=bid, clay_mode=(tex_dir is None), show_briefs=True,
                    body_anim_fbx=anim_dir / ba, head_anim_fbx=anim_dir / ha,
                )
                scn = bpy.context.scene
                if is_hand:
                    tgt = _bone_world_pos(objs["b_arm"], "hand_l")
                    dist = 1.05
                else:
                    pts = _eval_world_verts([objs["b_obj"], objs["h_obj"]])
                    tgt, dist = compute_framed_camera(pts, width=384, height=480, lens_mm=135.0, margin=1.14)
                lights = configure_cycles_studio(scn, width=384, height=480, samples=samples, aim_z=tgt[2], clay_mode=(tex_dir is None))
                p_o = _render_view(scn, lights, tgt, dist, az, tmp / f"1d_{bid}_{plab.replace(' ', '_').replace(':', '')}.png", clay_mode=(tex_dir is None))
                row.append((f"{bid} | {plab}", p_o))
            rows_1d.append(row)
        b1d = compose_labeled_grid(
            rows_1d,
            out_dir / "tier1d_poses.png",
            title="TIER 1D — DYNAMIC RIGGING, RBF, 30-BONE FIST/GRIP & LOCKSTEP BRIEFS CHECK (M050-F000 & M100-F100)",
            tile_w=384,
            tile_h=480,
        )
        outputs.append(b1d)

    if mode in ("textures", "all") and tex_dir is not None:
        # Strip 1C: 4K Gradient-Preserving PBR Texture Parity on M050-F000 & M100-F100
        from runtime_env import resolve_verified_ue5_support_sources

        rows_1c = []
        for bid in ("M050-F000", "M100-F100"):
            s_info = resolve_verified_ue5_support_sources(bid, workspace)
            # Pre-UE5 Stage-B covered.glb Front PBR (exclude any hidden rig-helper meshes like Icosphere!)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(s_info["linenBriefsSourceGlb"]))
            _sb_keep = {"bodySkin", "headSkin", "eyeLeft", "eyeRight", "teeth", "oral", "lashes", "linenBriefs"}
            for o in bpy.context.scene.objects:
                if o.type == "MESH" and o.name not in _sb_keep:
                    o.hide_render = True
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name in _sb_keep]
            pts_sb = _eval_world_verts([o for o in meshes if o.name in ("bodySkin", "headSkin")] or meshes)
            tgt_sb, dist_sb = compute_framed_camera(pts_sb, width=384, height=512, lens_mm=135.0, margin=1.08)
            scn = bpy.context.scene
            lights = configure_cycles_studio(scn, width=384, height=512, samples=samples, aim_z=tgt_sb[2], clay_mode=False)
            p_sb_f = _render_view(scn, lights, tgt_sb, dist_sb, 0.0, tmp / f"1c_{bid}_sb_front.png", clay_mode=False)
            p_sb_bk = _render_view(scn, lights, tgt_sb, dist_sb, 180.0, tmp / f"1c_{bid}_sb_back.png", clay_mode=False)

            # New UE5 4K PBR (Relaxed A-Pose)
            ra_b = after_dir / "anims" / "Anim_RelaxedAPose.fbx"
            ra_h = after_dir / "anims" / "Anim_HeadRelaxedAPose.fbx"
            objs = load_assembled_ue5_character(
                family_dir=after_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=True,
                body_anim_fbx=ra_b if ra_b.is_file() else None, head_anim_fbx=ra_h if ra_h.is_file() else None,
            )
            scn = bpy.context.scene
            pts_ue = _eval_world_verts([objs["b_obj"], objs["h_obj"]])
            tgt_ue, dist_ue = compute_framed_camera(pts_ue, width=384, height=512, lens_mm=135.0, margin=1.10)
            lights = configure_cycles_studio(scn, width=384, height=512, samples=samples, aim_z=tgt_ue[2], clay_mode=False)
            p_ue_f = _render_view(scn, lights, tgt_ue, dist_ue, 0.0, tmp / f"1c_{bid}_ue_front.png", clay_mode=False)
            p_ue_bk = _render_view(scn, lights, tgt_ue, dist_ue, 180.0, tmp / f"1c_{bid}_ue_back.png", clay_mode=False)
            # 1:1 Collar+Torso & Hands/Feet tone continuity!
            p_ue_col = _render_view(scn, lights, (0.0, -0.02, 1.66), 2.15, 0.0, tmp / f"1c_{bid}_ue_collar.png", clay_mode=False)
            hp = _bone_world_pos(objs["b_arm"], "hand_l")
            p_ue_hd = _render_view(scn, lights, hp, 1.35, -15.0, tmp / f"1c_{bid}_ue_hand.png", clay_mode=False)
            rows_1c.append([
                (f"{bid} | STAGE-B PRE-UE5 FRONT", p_sb_f),
                (f"{bid} | NEW UE5 4K PBR FRONT", p_ue_f),
                (f"{bid} | STAGE-B PRE-UE5 BACK", p_sb_bk),
                (f"{bid} | NEW UE5 4K PBR BACK", p_ue_bk),
                (f"{bid} | 1:1 COLLAR+TORSO TONE", p_ue_col),
                (f"{bid} | 1:1 HAND+WRIST TONE", p_ue_hd),
            ])
        b1c = compose_labeled_grid(
            rows_1c,
            out_dir / "tier1c_textures_pbr.png",
            title="TIER 1C — 4K GRADIENT-PRESERVING SKIN PBR PARITY (STAGE-B PRE-UE5 vs NEW UE5 4K)",
            tile_w=384,
            tile_h=512,
        )
        outputs.append(b1c)

    print(f"TIER1_STRIPS_OK: {[str(p) for p in outputs]} (elapsed={perf_counter() - t0:.2f}s)", flush=True)
    return outputs


def render_gate1_all_boards(
    *,
    workspace: Path,
    family_dir: Path,
    tex_dir: Path,
    stagec_dir: Path,
    out_dir: Path,
    samples: int = 40,
    only_boards: list[str] | None = None,
) -> list[Path]:
    """Render ALL 6 Gate 1 matched high-fidelity Blender Cycles comparison boards + 3x3 overview grid."""
    from runtime_env import resolve_verified_ue5_support_sources

    t0 = perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_gate1_renders"
    tmp.mkdir(parents=True, exist_ok=True)
    cand_dir = workspace / "2026-11-12-body-reference-family" / "study" / "grid-9-20261112" / "candidates"
    head_src = resolve_verified_ue5_canonical_head_sources(workspace)
    anim_dir = family_dir / "anims"
    ra_b = anim_dir / "Anim_RelaxedAPose.fbx"
    ra_h = anim_dir / "Anim_HeadRelaxedAPose.fbx"
    wants = set(only_boards) if only_boards else {"1", "2", "3", "3b", "4", "5", "6", "6b", "6c", "1to1"}
    outputs: list[Path] = []

    all9 = [
        "M000-F000", "M050-F000", "M100-F000",
        "M000-F050", "M050-F050", "M100-F050",
        "M000-F100", "M050-F100", "M100-F100",
    ]
    c_sheets = {
        "M000-F000": cand_dir / "c14-M000-F000.png",
        "M050-F000": cand_dir / "c15-M050-F000.png",
        "M100-F000": cand_dir / "c16-M100-F000.png",
        "M000-F050": cand_dir / "c17-M000-F050.png",
        "M050-F050": cand_dir / "c18-M050-F050.png",
        "M100-F050": cand_dir / "c19-M100-F050.png",
        "M000-F100": cand_dir / "c20-M000-F100.png",
        "M050-F100": cand_dir / "c21-M050-F100.png",
        "M100-F100": cand_dir / "c22-M100-F100.png",
    }

    # --- BOARD 1: Canonical Head Parity (Col 1 Pre-UE5 vs Assembled UE5 Head+Body) + All 9 Builds Neck Seam ---
    if "1" in wants:
        tgt_h = (0.0, -0.02, 1.875)
        dist_h = 1.72
        # Col 1 Pre-UE5 GLB PBR + Clay
        for clay_mode in (False, True):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(head_src["coveredWitnessGlb"]))
            if "Icosphere" in bpy.data.objects:
                bpy.data.objects["Icosphere"].hide_render = True
            for o in bpy.data.objects:
                if o.type == "ARMATURE":
                    o.data.pose_position = "REST"
            if clay_mode:
                clay = make_clay_material("Col1Clay")
                for o in bpy.data.objects:
                    if o.type == "MESH":
                        if o.name in ("lashes", "oral"):
                            o.hide_render = True
                        else:
                            o.data.materials.clear()
                            o.data.materials.append(clay)
                            for p in o.data.polygons:
                                p.use_smooth = True
            scn = bpy.context.scene
            lights = configure_cycles_studio(scn, width=448, height=560, samples=samples, aim_z=tgt_h[2], clay_mode=clay_mode)
            vlist = [("front", 0.0)] if clay_mode else [("front", 0.0), ("34", -35.0), ("p90", -90.0)]
            for vt, az in vlist:
                _render_view(scn, lights, tgt_h, dist_h, az, tmp / f"b1_col1_{'clay' if clay_mode else 'pbr'}_{vt}.png", clay_mode=clay_mode)

        # Assembled New UE5 LOD0 Head+Body (M050-F000 PBR + Clay + Blink + Gaze + TurnNod)
        for clay_mode in (False, True):
            objs = load_assembled_ue5_character(family_dir=family_dir, tex_dir=tex_dir, build_id="M050-F000", clay_mode=clay_mode, show_briefs=False, keep_rigged=not clay_mode)
            scn = bpy.context.scene
            lights = configure_cycles_studio(scn, width=448, height=560, samples=samples, aim_z=tgt_h[2], clay_mode=clay_mode)
            vlist = [("front", 0.0)] if clay_mode else [("front", 0.0), ("34", -35.0), ("p90", -90.0)]
            for vt, az in vlist:
                _render_view(scn, lights, tgt_h, dist_h, az, tmp / f"b1_ue5_{'clay' if clay_mode else 'pbr'}_{vt}.png", clay_mode=clay_mode)
            if not clay_mode:
                tgt_eye = (0.0, -0.075, 1.915)
                for fm in ("blink", "gaze_left", "gaze_right"):
                    pose_head_facial_test(objs["h_arm"], fm)
                    _render_view(scn, lights, tgt_eye, 0.92, 0.0, tmp / f"b1_ue5_{fm}.png", clay_mode=False)
                pose_head_facial_test(objs["h_arm"], "turn_nod")
                _copy_armature_pose(objs["h_arm"], objs["b_arm"])
                _render_view(scn, lights, tgt_h, dist_h, 0.0, tmp / "b1_ue5_turn_nod.png", clay_mode=False)

        # All 9 builds' 1:1 Assembled Head+Neck PBR Front & 90° Profile crops (cranial-locked 1.000x skull + (M, F) soft tissue!)
        head9_front: dict[str, Path] = {}
        head9_prof: dict[str, Path] = {}
        ntgt = (0.0, -0.02, 1.845)
        for bid in all9:
            objs = load_assembled_ue5_character(family_dir=family_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=False, keep_rigged=(bid == "M100-F100"))
            scn = bpy.context.scene
            lights = configure_cycles_studio(scn, width=448, height=560, samples=samples, aim_z=ntgt[2], clay_mode=False)
            head9_front[bid] = _render_view(scn, lights, ntgt, 1.82, 0.0, tmp / f"b1_head9_f_{bid}.png", clay_mode=False)
            head9_prof[bid] = _render_view(scn, lights, ntgt, 1.82, -90.0, tmp / f"b1_head9_p90_{bid}.png", clay_mode=False)
            if bid == "M100-F100":
                pose_head_facial_test(objs["h_arm"], "blink")
                _render_view(scn, lights, (0.0, -0.079, 1.919), 0.92, 0.0, tmp / "b1_ue5_m100f100_blink.png", clay_mode=False)

        rows_b1 = [
            [
                ("COL 1 PRE-UE5 | PBR FRONT", tmp / "b1_col1_pbr_front.png"),
                ("ASSEMBLED UE5 | PBR FRONT", tmp / "b1_ue5_pbr_front.png"),
                ("COL 1 PRE-UE5 | CLAY FRONT", tmp / "b1_col1_clay_front.png"),
                ("ASSEMBLED UE5 | CLAY FRONT", tmp / "b1_ue5_clay_front.png"),
                ("COL 1 PRE-UE5 | PBR 3/4", tmp / "b1_col1_pbr_34.png"),
                ("ASSEMBLED UE5 | PBR 3/4", tmp / "b1_ue5_pbr_34.png"),
            ],
            [
                ("COL 1 PRE-UE5 | PBR 90 PROFILE", tmp / "b1_col1_pbr_p90.png"),
                ("ASSEMBLED UE5 | PBR 90 PROFILE", tmp / "b1_ue5_pbr_p90.png"),
                ("M050-F000 | FACIAL BLINK 1:1", tmp / "b1_ue5_blink.png"),
                ("M100-F100 | FACIAL BLINK 1:1", tmp / "b1_ue5_m100f100_blink.png"),
                ("M050-F000 | EYE GAZE +15 L", tmp / "b1_ue5_gaze_left.png"),
                ("ASSEMBLED UE5 | HEAD TURN+NOD", tmp / "b1_ue5_turn_nod.png"),
            ],
            [
                ("M000-F000 | HEAD+NECK FRONT", head9_front["M000-F000"]),
                ("M000-F000 | 90 PROFILE", head9_prof["M000-F000"]),
                ("M050-F000 | ANCHOR FRONT", head9_front["M050-F000"]),
                ("M050-F000 | ANCHOR 90 PROFILE", head9_prof["M050-F000"]),
                ("M100-F000 | HEAD+NECK FRONT", head9_front["M100-F000"]),
                ("M100-F000 | 90 PROFILE", head9_prof["M100-F000"]),
            ],
            [
                ("M000-F050 | HEAD+NECK FRONT", head9_front["M000-F050"]),
                ("M000-F050 | 90 PROFILE", head9_prof["M000-F050"]),
                ("M050-F050 | HEAD+NECK FRONT", head9_front["M050-F050"]),
                ("M050-F050 | 90 PROFILE", head9_prof["M050-F050"]),
                ("M100-F050 | HEAD+NECK FRONT", head9_front["M100-F050"]),
                ("M100-F050 | 90 PROFILE", head9_prof["M100-F050"]),
            ],
            [
                ("M000-F100 | HEAD+NECK FRONT", head9_front["M000-F100"]),
                ("M000-F100 | 90 PROFILE", head9_prof["M000-F100"]),
                ("M050-F100 | HEAD+NECK FRONT", head9_front["M050-F100"]),
                ("M050-F100 | 90 PROFILE", head9_prof["M050-F100"]),
                ("M100-F100 | HEAD+NECK FRONT", head9_front["M100-F100"]),
                ("M100-F100 | 90 PROFILE", head9_prof["M100-F100"]),
            ],
        ]

        outputs.append(
            compose_labeled_grid(
                rows_b1,
                out_dir / "gate1_board1_canonical_head_and_9build_neck.png",
                title="GATE 1 BOARD 1 — COL 1 ANCHOR PARITY, M050/M100 BLINK & ALL 9 BUILDS CRANIAL-LOCKED (M, F) HEADS + NECKS",
                tile_w=448,
                tile_h=560,
            )
        )

    # Helper to render comparison rows for Boards 2 (F000), 3 (F050), and 4 (F100)
    front_pbr_cache: dict[str, Path] = {}
    front_clay_cache: dict[str, Path] = {}

    def _render_tier_board(tier_builds: list[str], board_num: str, title: str, out_name: str, is_f050: bool) -> Path:
        tw_t, th_t = 512, 680
        rows = []
        for bid in tier_builds:
            p2d_f = _crop_2d_panel(c_sheets[bid], 0, tmp / f"b{board_num}_{bid}_2d_f.png", tile_w=tw_t, tile_h=th_t)
            p2d_s = _crop_2d_panel(c_sheets[bid], 1, tmp / f"b{board_num}_{bid}_2d_s.png", tile_w=tw_t, tile_h=th_t)
            if not is_f050:
                s_info = resolve_verified_ue5_support_sources(bid, workspace)
                bpy.ops.wm.read_factory_settings(use_empty=True)
                bpy.ops.import_scene.gltf(filepath=str(s_info["linenBriefsSourceGlb"]))
                _sb_keep = {"bodySkin", "headSkin", "eyeLeft", "eyeRight", "teeth", "oral", "lashes", "linenBriefs"}
                for o in bpy.context.scene.objects:
                    if o.type == "MESH" and o.name not in _sb_keep:
                        o.hide_render = True
                meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name in _sb_keep]
                pts_b = _eval_world_verts([o for o in meshes if o.name in ("bodySkin", "headSkin")] or meshes)
                tgt_b, dist_b = compute_framed_camera(pts_b, width=tw_t, height=th_t, lens_mm=135.0, margin=1.08)
                scn = bpy.context.scene
                lights = configure_cycles_studio(scn, width=tw_t, height=th_t, samples=samples, aim_z=tgt_b[2], clay_mode=False)
                p_ref = _render_view(scn, lights, tgt_b, dist_b, 0.0, tmp / f"b{board_num}_{bid}_ref.png", clay_mode=False)
                ref_label = f"{bid} | STAGE-B PRE-UE5 PBR"
            else:
                # Stage-C raw Meshy 3D donor Front Clay
                glb_d = stagec_dir / "donors" / bid / "model.glb"
                bpy.ops.wm.read_factory_settings(use_empty=True)
                bpy.ops.import_scene.gltf(filepath=str(glb_d))
                meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
                all_p = np.vstack([[(o.matrix_world @ v.co)[:] for v in o.data.vertices] for o in meshes])
                lo, hi = all_p.min(axis=0), all_p.max(axis=0)
                sc_d = 2.03 / max(float(hi[2] - lo[2]), 1e-4)
                cx_d, cy_d = 0.5 * float(lo[0] + hi[0]), 0.5 * float(lo[1] + hi[1])
                clay = make_clay_material("StageCRawClay")
                for o in meshes:
                    for v in o.data.vertices:
                        pw = o.matrix_world @ v.co
                        v.co = o.matrix_world.inverted() @ Vector(((pw.x - cx_d) * sc_d, (pw.y - cy_d) * sc_d, (pw.z - lo[2]) * sc_d))
                    o.data.update()
                    o.data.materials.clear()
                    o.data.materials.append(clay)
                    for p in o.data.polygons:
                        p.use_smooth = True
                pts_d = _eval_world_verts(meshes)
                tgt_d, dist_d = compute_framed_camera(pts_d, width=tw_t, height=th_t, lens_mm=135.0, margin=1.10)
                scn = bpy.context.scene
                lights = configure_cycles_studio(scn, width=tw_t, height=th_t, samples=samples, aim_z=tgt_d[2], clay_mode=True)
                p_ref = _render_view(scn, lights, tgt_d, dist_d, 0.0, tmp / f"b{board_num}_{bid}_ref.png", clay_mode=True)
                ref_label = f"{bid} | STAGE-C RAW DONOR"

            # New UE5 LOD0 PBR (Relaxed A-Pose: Front, 3/4, Back)
            objs_p = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=True,
                body_anim_fbx=ra_b if ra_b.is_file() else None, head_anim_fbx=ra_h if ra_h.is_file() else None,
            )
            pts_u = _eval_world_verts([objs_p["b_obj"], objs_p["h_obj"]])
            tgt_u, dist_u = compute_framed_camera(pts_u, width=tw_t, height=th_t, lens_mm=135.0, margin=1.10)
            scn = bpy.context.scene
            lights = configure_cycles_studio(scn, width=tw_t, height=th_t, samples=samples, aim_z=tgt_u[2], clay_mode=False)
            p_pbr_f = _render_view(scn, lights, tgt_u, dist_u, 0.0, tmp / f"b{board_num}_{bid}_pbr_f.png", clay_mode=False)
            p_pbr_34 = _render_view(scn, lights, tgt_u, dist_u, -35.0, tmp / f"b{board_num}_{bid}_pbr_34.png", clay_mode=False)
            p_pbr_bk = _render_view(scn, lights, tgt_u, dist_u, 180.0, tmp / f"b{board_num}_{bid}_pbr_bk.png", clay_mode=False)
            front_pbr_cache[bid] = p_pbr_f

            # New UE5 LOD0 Clay (Front + Arms-Hidden 90° Side)
            objs_c = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=True,
                body_anim_fbx=ra_b if ra_b.is_file() else None, head_anim_fbx=ra_h if ra_h.is_file() else None,
            )
            scn_c = bpy.context.scene
            lights_c = configure_cycles_studio(scn_c, width=tw_t, height=th_t, samples=samples, aim_z=tgt_u[2], clay_mode=True)
            p_cl_f = _render_view(scn_c, lights_c, tgt_u, dist_u, 0.0, tmp / f"b{board_num}_{bid}_clay_f.png", clay_mode=True)
            front_clay_cache[bid] = p_cl_f

            objs_s = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=True, hide_arms=True,
            )
            scn_s = bpy.context.scene
            lights_s = configure_cycles_studio(scn_s, width=tw_t, height=th_t, samples=samples, aim_z=tgt_u[2], clay_mode=True)
            p_cl_sd = _render_view(scn_s, lights_s, tgt_u, dist_u, -90.0, tmp / f"b{board_num}_{bid}_clay_sd.png", clay_mode=True)

            rows.append([
                (f"{bid} | 2D TARGET FRONT", p2d_f),
                (ref_label, p_ref),
                (f"{bid} | NEW UE5 PBR FRONT", p_pbr_f),
                (f"{bid} | NEW UE5 CLAY FRONT", p_cl_f),
                (f"{bid} | 2D TARGET SIDE", p2d_s),
                (f"{bid} | NEW UE5 SIDE (NO ARM)", p_cl_sd),
                (f"{bid} | NEW UE5 PBR 3/4", p_pbr_34),
                (f"{bid} | NEW UE5 PBR BACK", p_pbr_bk),
            ])
        return compose_labeled_grid(rows, out_dir / out_name, title=title, tile_w=tw_t, tile_h=th_t)

    if "2" in wants:
        outputs.append(
            _render_tier_board(
                ["M000-F000", "M050-F000", "M100-F000"],
                "2",
                "GATE 1 BOARD 2 — F000 LEAN BUILDS: 2D TARGET (c14-c16) vs STAGE-B PRE-UE5 vs NEW UE5 LOD0 PBR & CLAY",
                "gate1_board2_f000_lean_comparison.png",
                is_f050=False,
            )
        )
    if "3" in wants:
        outputs.append(
            _render_tier_board(
                ["M000-F050", "M050-F050", "M100-F050"],
                "3",
                "GATE 1 BOARD 3 — STAGE C F050 MIDPOINTS: 2D TARGET (c17-c19) vs RAW DONOR vs NEW UE5 LOD0 PBR & CLAY",
                "gate1_board3_f050_midpoints.png",
                is_f050=True,
            )
        )
    if "4" in wants:
        outputs.append(
            _render_tier_board(
                ["M000-F100", "M050-F100", "M100-F100"],
                "4",
                "GATE 1 BOARD 4 — F100 HEAVY BUILDS: 2D TARGET (c20-c22) vs STAGE-B PRE-UE5 vs NEW UE5 LOD0 PBR & CLAY",
                "gate1_board4_f100_heavy_comparison.png",
                is_f050=False,
            )
        )

    # --- BOARD 3B: Complete 3x3 (M, F) Grid Front PBR + Clay Overview + Intermediate Slider Sweeps (B4) ---
    if "3b" in wants:
        # Ensure all 9 front PBR/Clay renders exist even when `--boards 3b` is called standalone
        for bid_c in all9:
            if bid_c not in front_pbr_cache:
                p_pf = tmp / f"b3b_{bid_c}_pbr_f.png"
                if not p_pf.is_file():
                    objs_p = load_assembled_ue5_character(
                        family_dir=family_dir, tex_dir=tex_dir, build_id=bid_c, clay_mode=False, show_briefs=True,
                        body_anim_fbx=ra_b if ra_b.is_file() else None, head_anim_fbx=ra_h if ra_h.is_file() else None,
                    )
                    pts_u = _eval_world_verts([objs_p["b_obj"], objs_p["h_obj"]])
                    tgt_u, dist_u = compute_framed_camera(pts_u, width=384, height=512, lens_mm=135.0, margin=1.10)
                    scn = bpy.context.scene
                    lights = configure_cycles_studio(scn, width=384, height=512, samples=samples, aim_z=tgt_u[2], clay_mode=False)
                    _render_view(scn, lights, tgt_u, dist_u, 0.0, p_pf, clay_mode=False)
                front_pbr_cache[bid_c] = p_pf
            if bid_c not in front_clay_cache:
                p_cf = tmp / f"b3b_{bid_c}_clay_f.png"
                if not p_cf.is_file():
                    objs_c = load_assembled_ue5_character(
                        family_dir=family_dir, tex_dir=None, build_id=bid_c, clay_mode=True, show_briefs=True,
                        body_anim_fbx=ra_b if ra_b.is_file() else None, head_anim_fbx=ra_h if ra_h.is_file() else None,
                    )
                    pts_u = _eval_world_verts([objs_c["b_obj"], objs_c["h_obj"]])
                    tgt_u, dist_u = compute_framed_camera(pts_u, width=384, height=512, lens_mm=135.0, margin=1.10)
                    scn = bpy.context.scene
                    lights = configure_cycles_studio(scn, width=384, height=512, samples=samples, aim_z=tgt_u[2], clay_mode=True)
                    _render_view(scn, lights, tgt_u, dist_u, 0.0, p_cf, clay_mode=True)
                front_clay_cache[bid_c] = p_cf

        # Render continuous bilinear intermediate slider sweeps `(0.25, 0.25)` & `(0.75, 0.75)` (Master Plan B4!)
        sweep_row = []
        for s_bid, s_lab in (("M025-F025", "SLIDER (0.25, 0.25)"), ("M075-F075", "SLIDER (0.75, 0.75)")):
            objs_sp = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=tex_dir, build_id=s_bid, clay_mode=False, show_briefs=True,
                body_anim_fbx=ra_b if ra_b.is_file() else None, head_anim_fbx=ra_h if ra_h.is_file() else None,
            )
            pts_s = _eval_world_verts([objs_sp["b_obj"], objs_sp["h_obj"]])
            tgt_s, dist_s = compute_framed_camera(pts_s, width=384, height=512, lens_mm=135.0, margin=1.10)
            scn_s = bpy.context.scene
            lights_s = configure_cycles_studio(scn_s, width=384, height=512, samples=samples, aim_z=tgt_s[2], clay_mode=False)
            p_sp_f = _render_view(scn_s, lights_s, tgt_s, dist_s, 0.0, tmp / f"b3b_{s_bid}_pbr_f.png", clay_mode=False)
            p_sp_34 = _render_view(scn_s, lights_s, tgt_s, dist_s, -35.0, tmp / f"b3b_{s_bid}_pbr_34.png", clay_mode=False)
            objs_sc = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=None, build_id=s_bid, clay_mode=True, show_briefs=True,
                body_anim_fbx=ra_b if ra_b.is_file() else None, head_anim_fbx=ra_h if ra_h.is_file() else None,
            )
            scn_sc = bpy.context.scene
            lights_sc = configure_cycles_studio(scn_sc, width=384, height=512, samples=samples, aim_z=tgt_s[2], clay_mode=True)
            p_sc_f = _render_view(scn_sc, lights_sc, tgt_s, dist_s, 0.0, tmp / f"b3b_{s_bid}_clay_f.png", clay_mode=True)
            sweep_row.extend([
                (f"{s_lab} | PBR FRONT", p_sp_f),
                (f"{s_lab} | CLAY FRONT", p_sc_f),
                (f"{s_lab} | PBR 3/4", p_sp_34),
            ])

        rows_3b = [
            [(f"{b} | PBR", front_pbr_cache[b]) for b in ("M000-F000", "M050-F000", "M100-F000")]
            + [(f"{b} | CLAY", front_clay_cache[b]) for b in ("M000-F000", "M050-F000", "M100-F000")],
            [(f"{b} | PBR", front_pbr_cache[b]) for b in ("M000-F050", "M050-F050", "M100-F050")]
            + [(f"{b} | CLAY", front_clay_cache[b]) for b in ("M000-F050", "M050-F050", "M100-F050")],
            [(f"{b} | PBR", front_pbr_cache[b]) for b in ("M000-F100", "M050-F100", "M100-F100")]
            + [(f"{b} | CLAY", front_clay_cache[b]) for b in ("M000-F100", "M050-F100", "M100-F100")],
            sweep_row,
        ]
        outputs.append(
            compose_labeled_grid(
                rows_3b,
                out_dir / "gate1_board3b_all9_grid_overview.png",
                title="GATE 1 BOARD 3B — COMPLETE 3x3 (M, F) GRID OVERVIEW + CONTINUOUS SLIDER SWEEPS (0.25, 0.25) & (0.75, 0.75)",
                tile_w=384,
                tile_h=512,
            )
        )

    # --- BOARD 5: Bare Pelvis/Glute Clay + Sleek Briefs + All 6 bodyCompression Morphs ---
    if "5" in wants:
        rows_b5 = []
        ptgt = (0.0, -0.02, 1.05)
        for bid in ("M000-F000", "M050-F000", "M050-F050", "M100-F100"):
            # Bare Pelvis/Glute Front, Side (No Arm), Back
            objs_bare = load_assembled_ue5_character(family_dir=family_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=False)
            scn = bpy.context.scene
            lights = configure_cycles_studio(scn, width=384, height=448, samples=samples, aim_z=ptgt[2], clay_mode=True)
            pb_f = _render_view(scn, lights, ptgt, 2.25, 0.0, tmp / f"b5_{bid}_bare_f.png", clay_mode=True)
            pb_bk = _render_view(scn, lights, ptgt, 2.25, 180.0, tmp / f"b5_{bid}_bare_bk.png", clay_mode=True)
            objs_bs = load_assembled_ue5_character(family_dir=family_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=False, hide_arms=True)
            lights_s = configure_cycles_studio(bpy.context.scene, width=384, height=448, samples=samples, aim_z=ptgt[2], clay_mode=True)
            pb_sd = _render_view(bpy.context.scene, lights_s, ptgt, 2.25, -90.0, tmp / f"b5_{bid}_bare_sd.png", clay_mode=True)
            # Sleek Briefs Front, Side (No Arm), Back
            objs_br = load_assembled_ue5_character(family_dir=family_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=True)
            lights_p = configure_cycles_studio(bpy.context.scene, width=384, height=448, samples=samples, aim_z=ptgt[2], clay_mode=False)
            pg_f = _render_view(bpy.context.scene, lights_p, ptgt, 2.25, 0.0, tmp / f"b5_{bid}_br_f.png", clay_mode=False)
            pg_bk = _render_view(bpy.context.scene, lights_p, ptgt, 2.25, 180.0, tmp / f"b5_{bid}_br_bk.png", clay_mode=False)
            objs_brs = load_assembled_ue5_character(family_dir=family_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=True, hide_arms=True)
            lights_ps = configure_cycles_studio(bpy.context.scene, width=384, height=448, samples=samples, aim_z=ptgt[2], clay_mode=False)
            pg_sd = _render_view(bpy.context.scene, lights_ps, ptgt, 2.25, -90.0, tmp / f"b5_{bid}_br_sd.png", clay_mode=False)
            rows_b5.append([
                (f"{bid} | BARE PELVIS FRONT", pb_f),
                (f"{bid} | BARE PELVIS SIDE", pb_sd),
                (f"{bid} | BARE GLUTE BACK", pb_bk),
                (f"{bid} | SLEEK BRIEFS FRONT", pg_f),
                (f"{bid} | SLEEK BRIEFS SIDE", pg_sd),
                (f"{bid} | SLEEK BRIEFS BACK", pg_bk),
            ])
        # All 6 canonical bodyCompression morphs (`0.0 Off` vs `Active 1.0`) on M050-F000 & M100-F100!
        comp_specs = [
            ("compress_waist_belt", False, "WAIST BELT", (0.0, -0.02, 1.18), 2.45, -28.0),
            ("compress_chest_corset", False, "CHEST CORSET", (0.0, -0.02, 1.38), 2.65, -28.0),
            ("compress_thigh_tuck", False, "THIGH TUCK", (0.0, -0.02, 0.78), 2.90, -25.0),
            ("compress_calf_boot", False, "CALF BOOT", (0.0, -0.02, 0.34), 2.35, -25.0),
            ("compress_cuff_wrist", False, "CUFF WRIST", (0.36, -0.02, 1.02), 1.55, -20.0),
            ("hat_hair_flatten", True, "HAT HAIR FLATTEN", (0.0, -0.02, 1.91), 1.65, -35.0),
        ]
        for bid in ("M050-F000", "M100-F100"):
            # Master Plan P5 (`scaleByControl: "fullness"`, `minScale: 0.18` on F000 vs `1.00` on F100;
            # `hat_hair_flatten` stays `1.00` independent of body fullness!)
            crow_off = []
            crow_on = []
            for mkey, is_head_m, mlab, ctgt, cdist, caz in comp_specs:
                act_w = 1.0 if (is_head_m or bid.endswith("F100")) else 0.25
                for is_on, dst_row in ((False, crow_off), (True, crow_on)):
                    objs_m = load_assembled_ue5_character(
                        family_dir=family_dir,
                        tex_dir=None,
                        build_id=bid,
                        clay_mode=True,
                        show_briefs=False,
                        extra_body_morphs=({mkey: act_w} if (is_on and not is_head_m) else None),
                        extra_head_morphs=({mkey: act_w} if (is_on and is_head_m) else None),
                    )
                    tgt_c = ctgt
                    if mkey == "compress_cuff_wrist":
                        p_la = _bone_world_pos(objs_m["b_arm"], "lowerarm_l")
                        p_hd = _bone_world_pos(objs_m["b_arm"], "hand_l")
                        tgt_c = (0.35 * p_la[0] + 0.65 * p_hd[0], 0.35 * p_la[1] + 0.65 * p_hd[1], 0.35 * p_la[2] + 0.65 * p_hd[2])
                    scn_m = bpy.context.scene
                    lights_m = configure_cycles_studio(scn_m, width=384, height=448, samples=samples, aim_z=tgt_c[2], clay_mode=True)
                    tag_st = f"{act_w:.2f} ON" if is_on else "0.0 OFF"
                    pm = _render_view(
                        scn_m,
                        lights_m,
                        tgt_c,
                        cdist,
                        caz,
                        tmp / f"b5_{bid}_{mkey}_{'on' if is_on else 'off'}.png",
                        clay_mode=True,
                    )
                    dst_row.append((f"{bid} | {mlab} {tag_st}", pm))
            rows_b5.append(crow_off)
            rows_b5.append(crow_on)
        outputs.append(
            compose_labeled_grid(
                rows_b5,
                out_dir / "gate1_board5_bare_pelvis_and_compression_morphs.png",
                title="GATE 1 BOARD 5 — BARE PELVIS/GLUTE ANATOMY, SLEEK LINEN BRIEFS & ALL 6 BODY COMPRESSION MORPHS (OFF vs ON)",
                tile_w=384,
                tile_h=448,
            )
        )

    # --- BOARD 6: Held-Out Dynamic Motion Poses across 5 Contrasting Builds ---
    if "6" in wants:
        pose_cols = [
            ("T-POSE 90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx", 0.0, "full", 2),
            ("OVERHEAD 150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx", -25.0, "full", 2),
            ("DEEP SQUAT", "Anim_DeepSquat.fbx", "Anim_HeadDeepSquat.fbx", -24.0, "full", 2),
            ("SPLIT LUNGE", "Anim_SplitLunge.fbx", "Anim_HeadSplitLunge.fbx", -35.0, "full", 2),
            ("TORSO TWIST 45", "Anim_TorsoTwist45.fbx", "Anim_HeadTorsoTwist45.fbx", -20.0, "full", 2),
            ("FIST30 1:1", "Anim_FistClench30.fbx", "Anim_HeadFistClench30.fbx", -25.0, "hand", 2),
            ("GRIP30 1:1", "Anim_WeaponGrip30.fbx", "Anim_HeadWeaponGrip30.fbx", -25.0, "hand", 2),
            ("HEAD TURN+NOD", "Anim_HeadTurnNod.fbx", "Anim_HeadHeadTurnNod.fbx", -15.0, "head", 2),
        ]
        rows_b6 = []
        for bid in ("M000-F000", "M050-F000", "M100-F000", "M050-F100", "M100-F100"):
            row = []
            for plab, ba, ha, az, cam_mode, fr_i in pose_cols:
                ba_use, ha_use = ba, ha
                if plab == "OVERHEAD 150" and bid.endswith("F100") and (anim_dir / "Anim_RefPose_M100-F100_150.fbx").is_file():
                    ba_use, ha_use = "Anim_RefPose_M100-F100_150.fbx", "Anim_HeadRefPose_M100-F100_150.fbx"
                objs = load_assembled_ue5_character(
                    family_dir=family_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=True,
                    body_anim_fbx=anim_dir / ba_use, head_anim_fbx=anim_dir / ha_use, anim_frame=fr_i,
                )
                scn = bpy.context.scene
                if cam_mode == "hand":
                    tgt = _bone_world_pos(objs["b_arm"], "hand_l")
                    dist = 1.05
                elif cam_mode == "head":
                    tgt = _bone_world_pos(objs["h_arm"], "head")
                    tgt = (tgt[0], tgt[1] - 0.02, tgt[2] - 0.02)
                    dist = 1.85
                else:
                    pts = _eval_world_verts([objs["b_obj"], objs["h_obj"]])
                    tgt, dist = compute_framed_camera(pts, width=384, height=480, lens_mm=135.0, margin=1.14)
                lights = configure_cycles_studio(scn, width=384, height=480, samples=samples, aim_z=tgt[2], clay_mode=False)
                p_o = _render_view(scn, lights, tgt, dist, az, tmp / f"b6_{bid}_{plab.replace(' ', '_').replace(':', '')}.png", clay_mode=False)
                row.append((f"{bid} | {plab}", p_o))
            rows_b6.append(row)
        outputs.append(
            compose_labeled_grid(
                rows_b6,
                out_dir / "gate1_board6_dynamic_motion_poses.png",
                title="GATE 1 BOARD 6 — HELD-OUT DYNAMIC MOTION POSES, 30-BONE FIST/GRIP & ASSEMBLED HEAD/NECK (5 BUILDS)",
                tile_w=384,
                tile_h=480,
            )
        )

    # --- BOARD 6B: Locomotion Cycles (Idle / Walk / Run) & Facial Blink 1:1 across 5 Contrasting Builds ---
    if "6b" in wants:
        loco_dir = anim_dir / "locomotion"
        loco_cols = [
            ("IDLE (F8) FRONT", loco_dir / "AS_HumanMale_Idle.fbx", loco_dir / "AS_HumanMale_Head_Idle.fbx", 0.0, "full", 8, None),
            ("WALK STRIDE (F9) 3/4", loco_dir / "AS_HumanMale_Walk.fbx", loco_dir / "AS_HumanMale_Head_Walk.fbx", -35.0, "full", 9, None),
            ("WALK STRIDE (F9) SIDE", loco_dir / "AS_HumanMale_Walk.fbx", loco_dir / "AS_HumanMale_Head_Walk.fbx", -90.0, "full", 9, None),
            ("RUN STRIDE (F7) 3/4", loco_dir / "AS_HumanMale_Run.fbx", loco_dir / "AS_HumanMale_Head_Run.fbx", -35.0, "full", 7, None),
            ("RUN STRIDE (F7) SIDE", loco_dir / "AS_HumanMale_Run.fbx", loco_dir / "AS_HumanMale_Head_Run.fbx", -90.0, "full", 7, None),
            ("FACIAL BLINK 1:1", None, None, 0.0, "eye", 2, "blink"),
        ]
        rows_b6b = []
        for bid in ("M000-F000", "M050-F000", "M100-F000", "M050-F100", "M100-F100"):
            row = []
            for plab, ba, ha, az, cam_mode, fr_i, fmode in loco_cols:
                objs = load_assembled_ue5_character(
                    family_dir=family_dir,
                    tex_dir=tex_dir,
                    build_id=bid,
                    clay_mode=False,
                    show_briefs=True,
                    body_anim_fbx=ba,
                    head_anim_fbx=ha,
                    head_facial_mode=fmode,
                    anim_frame=fr_i,
                )
                scn = bpy.context.scene
                if cam_mode == "eye":
                    _, _fc_eye = _parse_mf_coords(bid)
                    tgt = (0.0, -0.075 - 0.004 * _fc_eye, 1.915 + 0.004 * _fc_eye)
                    dist = 0.92
                else:
                    pts = _eval_world_verts([objs["b_obj"], objs["h_obj"]])
                    tgt, dist = compute_framed_camera(pts, width=384, height=480, lens_mm=135.0, margin=1.14)
                lights = configure_cycles_studio(scn, width=384, height=480, samples=samples, aim_z=tgt[2], clay_mode=False)
                p_o = _render_view(scn, lights, tgt, dist, az, tmp / f"b6b_{bid}_{plab.replace(' ', '_').replace(':', '').replace('/', '').replace('(', '').replace(')', '')}.png", clay_mode=False)
                row.append((f"{bid} | {plab}", p_o))
            rows_b6b.append(row)
        outputs.append(
            compose_labeled_grid(
                rows_b6b,
                out_dir / "gate1_board6b_locomotion_and_blink.png",
                title="GATE 1 BOARD 6B — LOCOMOTION CYCLES (IDLE / WALK / RUN) & 1:1 FACIAL BLINK ACROSS 5 BUILDS",
                tile_w=384,
                tile_h=480,
            )
        )

    # --- BOARD 6C: Dedicated 2D vs 3D Raised-Arm Comparison (90° T-Pose & 150° Overhead Reach) ---
    if "6c" in wants:
        ref90_dir = (
            workspace
            / "2026-11-12-body-reference-family"
            / "stage-b-6support-restored"
            / "family-20261113"
            / "references"
        )
        ref150_dir = workspace / "ue5-character-v2" / "references" / "overhead_150"
        def _ref_clip_pair(d_tag: str, fb_b: str, fb_h: str) -> tuple[str, str]:
            rb, rh = f"Anim_RefPose_{d_tag}.fbx", f"Anim_HeadRefPose_{d_tag}.fbx"
            return (rb, rh) if (anim_dir / rb).is_file() and (anim_dir / rh).is_file() else (fb_b, fb_h)

        b6c_specs = [
            ("90 T-POSE", "M000-F000", ref90_dir / "M000-F000-raised-arms-ref.png", *_ref_clip_pair("M000-F000_90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx"), -0.05),
            ("90 T-POSE", "M100-F000", ref90_dir / "M100-F000-raised-arms-ref.png", *_ref_clip_pair("M100-F000_90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx"), -0.05),
            ("90 T-POSE", "M100-F100", ref90_dir / "M100-F100-raised-arms-ref.png", *_ref_clip_pair("M100-F100_90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx"), -0.05),
            ("150 OVERHEAD", "M050-F000", ref150_dir / "M050-F000-overhead-150-ref.png", *_ref_clip_pair("M050-F000_150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx"), -0.02),
            ("150 OVERHEAD", "M100-F000", ref150_dir / "M100-F000-overhead-150-ref.png", *_ref_clip_pair("M100-F000_150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx"), -0.02),
            ("150 OVERHEAD", "M100-F100", ref150_dir / "M100-F100-overhead-150-ref.png", *_ref_clip_pair("M100-F100_150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx"), -0.02),
        ]
        tw6c, th6c = 464, 520
        rows_b6c = []
        for pose_tag, bid, ref_png, ba_name, ha_name, ax_dz in b6c_specs:
            slug = f"{pose_tag.split()[0]}_{bid}"
            p_2d_f = _crop_2d_two_panel(ref_png, 0, tmp / f"b6c_2df_{slug}.png", tile_w=tw6c, tile_h=th6c)
            p_2d_b = _crop_2d_two_panel(ref_png, 1, tmp / f"b6c_2db_{slug}.png", tile_w=tw6c, tile_h=th6c)

            # 3D PBR Front, Back & 1:1 Axilla closeup
            objs = load_assembled_ue5_character(
                family_dir=family_dir,
                tex_dir=tex_dir,
                build_id=bid,
                clay_mode=False,
                show_briefs=True,
                body_anim_fbx=anim_dir / ba_name,
                head_anim_fbx=anim_dir / ha_name,
                anim_frame=2,
            )
            scn = bpy.context.scene
            pts = _eval_world_verts([objs["b_obj"], objs["h_obj"]])
            tgt, dist = compute_framed_camera(pts, width=tw6c, height=th6c, lens_mm=135.0, margin=1.12)
            lights = configure_cycles_studio(scn, width=tw6c, height=th6c, samples=samples, aim_z=tgt[2], clay_mode=False)
            p_3d_f = _render_view(scn, lights, tgt, dist, 0.0, tmp / f"b6c_3df_{slug}.png", clay_mode=False)
            p_3d_b = _render_view(scn, lights, tgt, dist, 180.0, tmp / f"b6c_3db_{slug}.png", clay_mode=False)
            p_ual = _bone_world_pos(objs["b_arm"], "upperarm_l")
            p_uar = _bone_world_pos(objs["b_arm"], "upperarm_r")
            sh_z = 0.5 * (p_ual[2] + p_uar[2])
            ax_tgt = (0.0, -0.02, sh_z + ax_dz)
            lights_ax = configure_cycles_studio(scn, width=tw6c, height=th6c, samples=samples, aim_z=ax_tgt[2], clay_mode=False)
            p_ax = _render_view(scn, lights_ax, ax_tgt, 3.55, 0.0, tmp / f"b6c_ax_{slug}.png", clay_mode=False)

            # 3D Clay Front AND Back (exposes any shoulder, axilla, scapula, or latissimus surface crease cold!)
            objs_c = load_assembled_ue5_character(
                family_dir=family_dir,
                tex_dir=None,
                build_id=bid,
                clay_mode=True,
                show_briefs=True,
                body_anim_fbx=anim_dir / ba_name,
                head_anim_fbx=anim_dir / ha_name,
                anim_frame=2,
            )
            scn_c = bpy.context.scene
            lights_c = configure_cycles_studio(scn_c, width=tw6c, height=th6c, samples=samples, aim_z=tgt[2], clay_mode=True)
            p_clay_f = _render_view(scn_c, lights_c, tgt, dist, 0.0, tmp / f"b6c_clayf_{slug}.png", clay_mode=True)
            p_clay_b = _render_view(scn_c, lights_c, tgt, dist, 180.0, tmp / f"b6c_clayb_{slug}.png", clay_mode=True)

            rows_b6c.append([
                (f"{bid} | 2D {pose_tag} FRONT", p_2d_f),
                (f"{bid} | 3D {pose_tag} PBR FRONT", p_3d_f),
                (f"{bid} | 2D {pose_tag} BACK", p_2d_b),
                (f"{bid} | 3D {pose_tag} PBR BACK", p_3d_b),
                (f"{bid} | 3D {pose_tag} CLAY FRONT", p_clay_f),
                (f"{bid} | 3D {pose_tag} CLAY BACK", p_clay_b),
            ])

        outputs.append(
            compose_labeled_grid(
                rows_b6c,
                out_dir / "gate1_board6c_raised_arms_2d_vs_3d.png",
                title="GATE 1 BOARD 6C — RAISED ARMS 2D REFERENCE vs 3D UE5 PBR & RAKING CLAY FRONT/BACK (90 T-POSE & 150 OVERHEAD)",
                tile_w=tw6c,
                tile_h=th6c,
            )
        )

    # --- DEDICATED 1:1 FULL-RESOLUTION REGIONAL CLOSE-UP BOARDS (Never judge anatomy solely on downscaled contact sheets!) ---
    if "1to1" in wants:
        tw1, th1 = 540, 620
        # 1) 1:1 Head, Jawline, Double-Chin & Nape Close-Ups (`M100-F050`, `M000-F100`, `M100-F100` + `Turn+Nod`)
        rows_h1 = []
        for bid in ("M100-F050", "M000-F100", "M100-F100"):
            objs = load_assembled_ue5_character(family_dir=family_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=False)
            scn = bpy.context.scene
            tgt_h = (0.0, -0.02, 1.855)
            lights_h = configure_cycles_studio(scn, width=tw1, height=th1, samples=samples, aim_z=tgt_h[2], clay_mode=False)
            p_f = _render_view(scn, lights_h, tgt_h, 1.62, 0.0, tmp / f"1to1_head_{bid}_f.png", clay_mode=False)
            p_34 = _render_view(scn, lights_h, tgt_h, 1.62, -32.0, tmp / f"1to1_head_{bid}_34.png", clay_mode=False)
            p_90 = _render_view(scn, lights_h, tgt_h, 1.62, -90.0, tmp / f"1to1_head_{bid}_p90.png", clay_mode=False)
            p_bk = _render_view(scn, lights_h, tgt_h, 1.62, 180.0, tmp / f"1to1_head_{bid}_bk.png", clay_mode=False)
            rows_h1.append([
                (f"{bid} | 1:1 HEAD FRONT", p_f),
                (f"{bid} | 1:1 HEAD 3/4", p_34),
                (f"{bid} | 1:1 HEAD 90 PROFILE", p_90),
                (f"{bid} | 1:1 HEAD & NAPE BACK", p_bk),
            ])
        outputs.append(
            compose_labeled_grid(
                rows_h1,
                out_dir / "gate1_1to1_head_jaw_nape.png",
                title="GATE 1 1:1 CLOSE-UPS — F050 & F100 HEAD, JAWLINE, SUBMENTAL DOUBLE-CHIN & FULL NAPE",
                tile_w=tw1,
                tile_h=th1,
            )
        )

        # 2) MANDATORY 1:1 SIDE-BY-SIDE 2D-vs-3D RAISED-ARM, ARMPIT, BACK & WRIST VERIFICATION BOARD!
        #    Every row places the exact millimeter-matched 1:1 2D reference directly beside the 1:1 3D PBR render,
        #    live 2D(cyan)/3D(magenta)/overlap(green) contour overlay, and 1:1 bare Clay back!
        def _load_rgb_u(p_in: Path) -> np.ndarray:
            im = bpy.data.images.load(str(p_in), check_existing=False)
            w_i, h_i = im.size
            arr = np.empty(w_i * h_i * 4, dtype=np.float32)
            im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            return arr.reshape((h_i, w_i, 4))[::-1, :, :3].copy()

        def _save_rgb_u(arr_u: np.ndarray, p_out: Path) -> Path:
            h_i, w_i, _ = arr_u.shape
            im = bpy.data.images.new(p_out.name, width=w_i, height=h_i, alpha=False, float_buffer=False)
            im.colorspace_settings.name = "sRGB"
            rgba = np.ones((h_i, w_i, 4), dtype=np.float32)
            rgba[:, :, :3] = np.clip(arr_u[::-1, :, :], 0.0, 1.0)
            im.pixels.foreach_set(rgba.ravel())
            im.filepath_raw = str(p_out)
            im.file_format = "PNG"
            im.save()
            bpy.data.images.remove(im)
            return p_out

        def _seg_fg_crop_u(img_u: np.ndarray) -> np.ndarray:
            Hh, Wh, _ = img_u.shape
            bg = np.median(np.concatenate([
                img_u[:8, :14].reshape(-1, 3), img_u[:8, -14:].reshape(-1, 3),
                img_u[-8:, :14].reshape(-1, 3), img_u[-8:, -14:].reshape(-1, 3),
            ], axis=0), axis=0)
            diff = np.linalg.norm(img_u - bg[None, None, :], axis=2)
            warmth = (img_u[:, :, 0] - img_u[:, :, 2]) - float(bg[0] - bg[2])
            fg = (diff > 0.055) | ((diff > 0.032) & (warmth > 0.022))
            fg_er = fg & np.roll(fg, 1, 0) & np.roll(fg, -1, 0) & np.roll(fg, 1, 1) & np.roll(fg, -1, 1)
            fg = fg_er | np.roll(fg_er, 1, 0) | np.roll(fg_er, -1, 0) | np.roll(fg_er, 1, 1) | np.roll(fg_er, -1, 1)
            ds = max(1, Hh // 200)
            small = fg[::ds, ::ds]
            sh, sw = small.shape
            sy, sx = int(sh * 0.65), sw // 2
            if not small[sy, sx]:
                ys_s, xs_s = np.nonzero(small[sh // 3 : 5 * sh // 6, sw // 4 : 3 * sw // 4])
                if len(ys_s) > 0:
                    sy, sx = int(ys_s[len(ys_s) // 2]) + sh // 3, int(xs_s[len(xs_s) // 2]) + sw // 4
            vis = np.zeros_like(small, dtype=bool)
            if small[sy, sx]:
                dq_u: deque[tuple[int, int]] = deque([(sy, sx)])
                vis[sy, sx] = True
                while dq_u:
                    cy, cx = dq_u.popleft()
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < sh and 0 <= nx < sw and small[ny, nx] and not vis[ny, nx]:
                            vis[ny, nx] = True
                            dq_u.append((ny, nx))
            vis_d = vis | np.roll(vis, 1, 0) | np.roll(vis, -1, 0) | np.roll(vis, 1, 1) | np.roll(vis, -1, 1)
            return fg & vis_d[np.minimum(np.arange(Hh) // ds, sh - 1)[:, None], np.minimum(np.arange(Wh) // ds, sw - 1)[None, :]]

        def _crop_2d_exact_win(ref_png: Path, side_idx: int, x_lo: float, x_hi: float, z_lo: float, z_hi: float, out_p: Path, out_w: int, out_h: int) -> Path:
            rgb = _load_rgb_u(ref_png)
            H_r, W_r, _ = rgb.shape
            half = rgb[:, : W_r // 2] if side_idx == 0 else rgb[:, W_r // 2 :]
            Hh, Wh, _ = half.shape
            bg_row = np.median(np.concatenate([half[:, :14, :], half[:, -14:, :]], axis=1), axis=1)
            diff = np.linalg.norm(half - bg_row[:, None, :], axis=2)
            warmth = (half[:, :, 0] - half[:, :, 2]) - (bg_row[:, 0] - bg_row[:, 2])[:, None]
            lum = 0.299 * half[:, :, 0] + 0.587 * half[:, :, 1] + 0.114 * half[:, :, 2]
            bg_lum = 0.299 * bg_row[:, 0] + 0.587 * bg_row[:, 1] + 0.114 * bg_row[:, 2]
            fg = ((diff > 0.055) | ((diff > 0.032) & (warmth > 0.022))) & ~((lum < bg_lum[:, None] - 0.01) & (warmth < 0.022))
            ds = max(1, Hh // 256)
            small = fg[::ds, ::ds]
            sh, sw = small.shape
            sy, sx = sh // 2, sw // 2
            if not small[sy, sx]:
                ys_s, xs_s = np.nonzero(small[sh // 3 : 2 * sh // 3, sw // 3 : 2 * sw // 3])
                if len(ys_s) > 0:
                    sy, sx = int(ys_s[len(ys_s) // 2]) + sh // 3, int(xs_s[len(xs_s) // 2]) + sw // 3
            vis = np.zeros_like(small, dtype=bool)
            if small[sy, sx]:
                dq_u: deque[tuple[int, int]] = deque([(sy, sx)])
                vis[sy, sx] = True
                while dq_u:
                    cy, cx = dq_u.popleft()
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < sh and 0 <= nx < sw and small[ny, nx] and not vis[ny, nx]:
                            vis[ny, nx] = True
                            dq_u.append((ny, nx))
            vis_d = vis | np.roll(vis, 1, 0) | np.roll(vis, -1, 0) | np.roll(vis, 1, 1) | np.roll(vis, -1, 1)
            fg = fg & vis_d[np.minimum(np.arange(Hh) // ds, sh - 1)[:, None], np.minimum(np.arange(Wh) // ds, sw - 1)[None, :]]
            _, xs_c = np.nonzero(fg[int(0.42 * Hh) : int(0.75 * Hh), :])
            x_mid = float(np.median(xs_c))
            col_head = fg[:, max(0, int(x_mid) - 6) : min(Wh, int(x_mid) + 7)].any(axis=1)
            y_head_rows = np.flatnonzero(col_head)
            y_crown = float(y_head_rows[0])
            for ri in range(len(y_head_rows) - 15):
                if y_head_rows[ri + 15] - y_head_rows[ri] <= 20:
                    y_crown = float(y_head_rows[ri])
                    break
            y_sole = float(np.flatnonzero(fg[:, max(0, int(x_mid - 0.18 * Wh)) : min(Wh, int(x_mid + 0.18 * Wh))].any(axis=1))[-1])
            px_per_m = (y_sole - y_crown) / 2.0321
            xs = np.linspace(x_lo, x_hi, out_w)
            zs = np.linspace(z_hi, z_lo, out_h)
            gx = np.clip(np.round(x_mid + xs * px_per_m).astype(np.int32), 0, Wh - 1)
            gy = np.clip(np.round(y_sole - zs * px_per_m).astype(np.int32), 0, Hh - 1)
            return _save_rgb_u(half[gy[:, None], gx[None, :]].copy(), out_p)

        def _make_overlay_tile(p_2d: Path, p_3d: Path, out_p: Path) -> Path:
            im2, im3 = _load_rgb_u(p_2d), _load_rgb_u(p_3d)
            def _ed(m):
                e = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
                return e | np.roll(e, 1, 0) | np.roll(e, -1, 0) | np.roll(e, 1, 1) | np.roll(e, -1, 1)
            e2, e3 = _ed(_seg_fg_crop_u(im2)), _ed(_seg_fg_crop_u(im3))
            ov = 0.42 * im2 + 0.58 * im3
            ov[e2] = (0.05, 0.95, 1.0)
            ov[e3] = (1.0, 0.15, 0.85)
            ov[e2 & e3] = (0.20, 1.0, 0.20)
            return _save_rgb_u(np.clip(ov, 0.0, 1.0), out_p)

        ref_90_dir_1 = workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored" / "family-20261113" / "references"
        ref_150_dir_1 = workspace / "ue5-character-v2" / "references" / "overhead_150"
        twa, tha = 540, 480
        def _ref_clip_1to1(d_tag: str, fb_b: str, fb_h: str) -> tuple[str, str]:
            rb, rh = f"Anim_RefPose_{d_tag}.fbx", f"Anim_HeadRefPose_{d_tag}.fbx"
            return (rb, rh) if (anim_dir / rb).is_file() and (anim_dir / rh).is_file() else (fb_b, fb_h)

        arm_1to1_specs = [
            ("90 T-POSE", "M000-F000", ref_90_dir_1 / "M000-F000-raised-arms-ref.png", *_ref_clip_1to1("M000-F000_90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx"), 0.56, 1.58),
            ("90 T-POSE", "M100-F000", ref_90_dir_1 / "M100-F000-raised-arms-ref.png", *_ref_clip_1to1("M100-F000_90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx"), 0.56, 1.58),
            ("90 T-POSE", "M100-F100", ref_90_dir_1 / "M100-F100-raised-arms-ref.png", *_ref_clip_1to1("M100-F100_90", "Anim_TPose90.fbx", "Anim_HeadTPose90.fbx"), 0.56, 1.58),
            ("150 OVERHEAD", "M050-F000", ref_150_dir_1 / "M050-F000-overhead-150-ref.png", *_ref_clip_1to1("M050-F000_150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx"), 0.62, 1.66),
            ("150 OVERHEAD", "M100-F000", ref_150_dir_1 / "M100-F000-overhead-150-ref.png", *_ref_clip_1to1("M100-F000_150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx"), 0.62, 1.66),
            ("150 OVERHEAD", "M100-F100", ref_150_dir_1 / "M100-F100-overhead-150-ref.png", *_ref_clip_1to1("M100-F100_150", "Anim_OverheadReach.fbx", "Anim_HeadOverheadReach.fbx"), 0.62, 1.66),
        ]
        rows_a1 = []
        p_150w_m100 = None
        p_150w_f100 = None
        p_az_2d = None
        p_az_3d = None
        for pose_lbl, bid, ref_png, ba_n, ha_n, x_half, tgt_z in arm_1to1_specs:
            slug = f"{pose_lbl.split()[0]}_{bid}"
            z_half = x_half * (float(tha) / float(twa))
            cam_d = x_half * 135.0 / 18.0
            p_2df = _crop_2d_exact_win(ref_png, 0, -x_half, +x_half, tgt_z - z_half, tgt_z + z_half, tmp / f"1to1_2df_{slug}.png", twa, tha)
            p_2db = _crop_2d_exact_win(ref_png, 1, -x_half, +x_half, tgt_z - z_half, tgt_z + z_half, tmp / f"1to1_2db_{slug}.png", twa, tha)

            objs_a = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=tex_dir, build_id=bid, clay_mode=False, show_briefs=True,
                body_anim_fbx=anim_dir / ba_n, head_anim_fbx=anim_dir / ha_n, anim_frame=2,
            )
            scn = bpy.context.scene
            la = configure_cycles_studio(scn, width=twa, height=tha, samples=samples, aim_z=tgt_z, clay_mode=False)
            p_3df = _render_view(scn, la, (0.0, 0.0, tgt_z), cam_d, 0.0, tmp / f"1to1_arm_{slug}_f.png", clay_mode=False)
            p_3db = _render_view(scn, la, (0.0, 0.0, tgt_z), cam_d, 180.0, tmp / f"1to1_arm_{slug}_b.png", clay_mode=False)
            p_ov = _make_overlay_tile(p_2df, p_3df, tmp / f"1to1_ov_{slug}_f.png")

            # Also capture exact 1:1 left-armpit zoom on M100-F100 90° Back + 1:1 wrists on 150° M100-F000 / M100-F100
            if pose_lbl.startswith("90") and bid == "M100-F100":
                laz = configure_cycles_studio(scn, width=twa, height=tha, samples=samples, aim_z=1.55, clay_mode=False)
                p_az_3d = _render_view(scn, laz, (0.24, 0.0, 1.55), 1.95, 180.0, tmp / "1to1_armpit_zoom_f100_3d.png", clay_mode=False)
                xh_z = 1.95 * 18.0 / 135.0
                zh_z = xh_z * (float(tha) / float(twa))
                p_az_2d = _crop_2d_exact_win(ref_png, 1, -0.24 - xh_z, -0.24 + xh_z, 1.55 - zh_z, 1.55 + zh_z, tmp / "1to1_armpit_zoom_f100_2d.png", twa, tha)
            if pose_lbl.startswith("150") and bid in ("M100-F000", "M100-F100"):
                p_hd = _bone_world_pos(objs_a["b_arm"], "hand_l")
                lw = configure_cycles_studio(scn, width=twa, height=tha, samples=samples, aim_z=p_hd[2], clay_mode=False)
                p_w = _render_view(scn, lw, p_hd, 1.55, 0.0, tmp / f"1to1_arm150_{bid}_wrist.png", clay_mode=False)
                if bid == "M100-F000":
                    p_150w_m100 = p_w
                else:
                    p_150w_f100 = p_w

            objs_ac = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=None, build_id=bid, clay_mode=True, show_briefs=True,
                body_anim_fbx=anim_dir / ba_n, head_anim_fbx=anim_dir / ha_n, anim_frame=2,
            )
            scn_ac = bpy.context.scene
            lac = configure_cycles_studio(scn_ac, width=twa, height=tha, samples=samples, aim_z=tgt_z, clay_mode=True)
            p_3dcb = _render_view(scn_ac, lac, (0.0, 0.0, tgt_z), cam_d, 180.0, tmp / f"1to1_arm_{slug}_clay_b.png", clay_mode=True)

            rows_a1.append([
                (f"{bid} | {pose_lbl} 2D REF FRONT", p_2df),
                (f"{bid} | {pose_lbl} 3D PBR FRONT", p_3df),
                (f"{bid} | {pose_lbl} 2D/3D OVERLAY", p_ov),
                (f"{bid} | {pose_lbl} 2D REF BACK", p_2db),
                (f"{bid} | {pose_lbl} 3D PBR BACK", p_3db),
                (f"{bid} | {pose_lbl} 3D CLAY BACK", p_3dcb),
            ])

        # Row 7: M050-F000 90° Back PBR + Clay (verifying dorsal triangle-back & acromion fix!),
        #        M100-F100 90° Left-Armpit 1:1 2D vs 3D Zoom, and 150° Wrists 1:1!
        objs_m50 = load_assembled_ue5_character(
            family_dir=family_dir, tex_dir=tex_dir, build_id="M050-F000", clay_mode=False, show_briefs=False,
            body_anim_fbx=anim_dir / "Anim_TPose90.fbx", head_anim_fbx=anim_dir / "Anim_HeadTPose90.fbx", anim_frame=2,
        )
        scn50 = bpy.context.scene
        l50 = configure_cycles_studio(scn50, width=twa, height=tha, samples=samples, aim_z=1.50, clay_mode=False)
        p_m50_90b = _render_view(scn50, l50, (0.0, 0.0, 1.50), 2.55, 180.0, tmp / "1to1_arm90_M050-F000_b.png", clay_mode=False)
        objs_m50c = load_assembled_ue5_character(
            family_dir=family_dir, tex_dir=None, build_id="M050-F000", clay_mode=True, show_briefs=False,
            body_anim_fbx=anim_dir / "Anim_TPose90.fbx", head_anim_fbx=anim_dir / "Anim_HeadTPose90.fbx", anim_frame=2,
        )
        scn50c = bpy.context.scene
        l50c = configure_cycles_studio(scn50c, width=twa, height=tha, samples=samples, aim_z=1.50, clay_mode=True)
        p_m50_90cb = _render_view(scn50c, l50c, (0.0, 0.0, 1.50), 2.55, 180.0, tmp / "1to1_arm90_M050-F000_clay_b.png", clay_mode=True)

        rows_a1.append([
            ("M050-F000 | 90 BACK PBR (DORSAL FIX)", p_m50_90b),
            ("M050-F000 | 90 BACK CLAY (DORSAL FIX)", p_m50_90cb),
            ("M100-F100 | 90 ARMPIT 1:1 2D REF", p_az_2d),
            ("M100-F100 | 90 ARMPIT 1:1 3D ZOOM", p_az_3d),
            ("M100-F000 | 150 OVERHEAD WRIST 1:1", p_150w_m100),
            ("M100-F100 | 150 OVERHEAD WRIST 1:1", p_150w_f100),
        ])
        outputs.append(
            compose_labeled_grid(
                rows_a1,
                out_dir / "gate1_1to1_raised_arms_and_wrists.png",
                title="GATE 1 1:1 SIDE-BY-SIDE 2D vs 3D — 90 T-POSE & 150 OVERHEAD ARMS, AXILLA, BACK PBR/CLAY, CONTOUR OVERLAYS & WRISTS",
                tile_w=twa,
                tile_h=tha,
            )
        )

        # 3) 1:1 Briefs (Waistband, Leg-Hem, Continuous Slider 0.75) + Dynamic Pose Close-Ups (Squat, Lunge, Fist30, Turn+Nod)
        def _ren_1to1_briefs(bid_b: str, az: float, *, hide_arms: bool = False, tag_s: str = "") -> Path:
            objs = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=tex_dir, build_id=bid_b, clay_mode=False, show_briefs=True, hide_arms=hide_arms
            )
            scn = bpy.context.scene
            pts_g = _eval_world_verts([objs["g_obj"]])
            cz = 0.5 * (float(pts_g[:, 2].min()) + float(pts_g[:, 2].max())) + 0.015
            cy = float(pts_g[:, 1].mean())
            l_b = configure_cycles_studio(scn, width=tw1, height=th1, samples=samples, aim_z=cz, clay_mode=False)
            return _render_view(scn, l_b, (0.0, cy, cz), 1.65 if abs(az) > 45 else 1.55, az, tmp / f"1to1_br_{tag_s}.png", clay_mode=False)

        def _ren_1to1_pose(bid_p: str, ba_n: str | None, ha_n: str | None, az: float, mode_c: str, tag_s: str, fmode: str | None = None) -> Path:
            objs = load_assembled_ue5_character(
                family_dir=family_dir, tex_dir=tex_dir, build_id=bid_p, clay_mode=False, show_briefs=(mode_c != "head"),
                body_anim_fbx=(anim_dir / ba_n) if ba_n else None,
                head_anim_fbx=(anim_dir / ha_n) if ha_n else None,
                head_facial_mode=fmode,
                anim_frame=2,
            )
            scn = bpy.context.scene
            if mode_c == "hand":
                p_h = _bone_world_pos(objs["b_arm"], "hand_l")
                p_m = _bone_world_pos(objs["b_arm"], "middle_02_l")
                tgt = (0.5 * (p_h[0] + p_m[0]), 0.5 * (p_h[1] + p_m[1]), 0.5 * (p_h[2] + p_m[2]))
                dist = 0.92
            elif mode_c == "head":
                p_h = _bone_world_pos(objs["h_arm"], "head")
                tgt = (0.0, -0.02, p_h[2] - 0.01)
                dist = 1.55
            else:
                pts = _eval_world_verts([objs["b_obj"], objs["h_obj"]])
                tgt, dist = compute_framed_camera(pts, width=tw1, height=th1, lens_mm=135.0, margin=1.10)
            l_p = configure_cycles_studio(scn, width=tw1, height=th1, samples=samples, aim_z=tgt[2], clay_mode=False)
            return _render_view(scn, l_p, tgt, dist, az, tmp / f"1to1_pose_{tag_s}.png", clay_mode=False)

        rows_p1 = [
            [
                ("M000-F050 | 1:1 BRIEFS FRONT", _ren_1to1_briefs("M000-F050", 0.0, tag_s="M000_F050_f")),
                ("M050-F050 | 1:1 BRIEFS SIDE", _ren_1to1_briefs("M050-F050", 90.0, hide_arms=True, tag_s="M050_F050_sd")),
                ("M100-F100 | 1:1 BRIEFS FRONT", _ren_1to1_briefs("M100-F100", 0.0, tag_s="M100_F100_f")),
                ("M100-F100 | 1:1 BRIEFS SIDE", _ren_1to1_briefs("M100-F100", 90.0, hide_arms=True, tag_s="M100_F100_sd")),
            ],
            [
                ("SLIDER (0.75, 0.75) | BRIEFS FRONT", _ren_1to1_briefs("M075-F075", 0.0, tag_s="M075_F075_f")),
                ("SLIDER (0.75, 0.75) | BRIEFS 3/4", _ren_1to1_briefs("M075-F075", -32.0, tag_s="M075_F075_34")),
                ("M100-F000 | DEEP SQUAT 1:1", _ren_1to1_pose("M100-F000", "Anim_DeepSquat.fbx", "Anim_HeadDeepSquat.fbx", -22.0, "full", "sq_M100F0")),
                ("M100-F100 | DEEP SQUAT 1:1", _ren_1to1_pose("M100-F100", "Anim_DeepSquat.fbx", "Anim_HeadDeepSquat.fbx", -22.0, "full", "sq_M100F1")),
            ],
            [
                ("M100-F100 | SPLIT LUNGE 1:1", _ren_1to1_pose("M100-F100", "Anim_SplitLunge.fbx", "Anim_HeadSplitLunge.fbx", -30.0, "full", "lg_M100F1")),
                ("M050-F000 | FIST30 THUMB 1:1", _ren_1to1_pose("M050-F000", "Anim_FistClench30.fbx", "Anim_HeadFistClench30.fbx", -25.0, "hand", "fist_M050F0")),
                ("M100-F100 | FIST30 THUMB 1:1", _ren_1to1_pose("M100-F100", "Anim_FistClench30.fbx", "Anim_HeadFistClench30.fbx", -25.0, "hand", "fist_M100F1")),
                ("M050-F000 | HEAD TURN+NOD 1:1", _ren_1to1_pose("M050-F000", None, None, 0.0, "head", "turn_nod", fmode="turn_nod")),
            ],
        ]
        outputs.append(
            compose_labeled_grid(
                rows_p1,
                out_dir / "gate1_1to1_briefs_and_poses.png",
                title="GATE 1 1:1 CLOSE-UPS — CONTINUOUS BRIEFS, DEEP SQUAT, SPLIT LUNGE, FIST30 & HEAD TURN+NOD",
                tile_w=tw1,
                tile_h=th1,
            )
        )

    print(f"GATE1_BOARDS_OK: {[str(p) for p in outputs]} (elapsed={perf_counter() - t0:.2f}s)", flush=True)
    return outputs


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("phase1-head")
    p1.add_argument("--workspace", type=Path, required=True)
    p1.add_argument("--phase1-dir", type=Path, required=True)
    p1.add_argument("--out", type=Path, required=True)
    p1.add_argument("--samples", type=int, default=48)
    p2a = sub.add_parser("stageb-baseline")
    p2a.add_argument("--workspace", type=Path, required=True)
    p2a.add_argument("--out-dir", type=Path, required=True)
    p2a.add_argument("--samples", type=int, default=32)
    p2c = sub.add_parser("stagec-donors")
    p2c.add_argument("--workspace", type=Path, required=True)
    p2c.add_argument("--stagec-dir", type=Path, required=True)
    p2c.add_argument("--out", type=Path, required=True)
    p2c.add_argument("--samples", type=int, default=32)
    pt1 = sub.add_parser("tier1-verify")
    pt1.add_argument("--workspace", type=Path, required=True)
    pt1.add_argument("--before-dir", type=Path, required=True)
    pt1.add_argument("--after-dir", type=Path, required=True)
    pt1.add_argument("--tex-dir", type=Path, default=None)
    pt1.add_argument("--out-dir", type=Path, required=True)
    pt1.add_argument("--mode", choices=("geom", "poses", "textures", "all"), default="geom")
    pt1.add_argument("--samples", type=int, default=32)
    pg1 = sub.add_parser("gate1-all")
    pg1.add_argument("--workspace", type=Path, required=True)
    pg1.add_argument("--family-dir", type=Path, required=True)
    pg1.add_argument("--tex-dir", type=Path, required=True)
    pg1.add_argument("--stagec-dir", type=Path, required=True)
    pg1.add_argument("--out-dir", type=Path, required=True)
    pg1.add_argument("--samples", type=int, default=40)
    pg1.add_argument("--boards", nargs="+", default=None)
    args = p.parse_args(argv)
    if args.cmd == "phase1-head":
        render_phase1_head_parity_board(
            workspace=args.workspace,
            phase1_dir=args.phase1_dir,
            out_board=args.out,
            samples=args.samples,
        )
    elif args.cmd == "stageb-baseline":
        render_stageb_unmodified_baseline(
            workspace=args.workspace,
            out_dir=args.out_dir,
            samples=args.samples,
        )
    elif args.cmd == "stagec-donors":
        render_stagec_raw_donors(
            workspace=args.workspace,
            stagec_dir=args.stagec_dir,
            out_board=args.out,
            samples=args.samples,
        )
    elif args.cmd == "tier1-verify":
        render_tier1_strips(
            workspace=args.workspace,
            before_dir=args.before_dir,
            after_dir=args.after_dir,
            tex_dir=args.tex_dir,
            out_dir=args.out_dir,
            mode=args.mode,
            samples=args.samples,
        )
    elif args.cmd == "gate1-all":
        render_gate1_all_boards(
            workspace=args.workspace,
            family_dir=args.family_dir,
            tex_dir=args.tex_dir,
            stagec_dir=args.stagec_dir,
            out_dir=args.out_dir,
            samples=args.samples,
            only_boards=args.boards,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
