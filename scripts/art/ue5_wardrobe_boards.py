#!/usr/bin/env python3
"""Matched Cycles OptiX board renderer for Phase 4 / Gate 2 modular wardrobe & armor verification.

Reuses `ue5_cycles_boards.py`'s exact calibrated OptiX GPU Cycles studio, locked `ue5-character-v2`
Body+Head loader, 4K skin/head PBR shaders, and 9-build `(M, F)` shape-key evaluation so every
wardrobe & armor visual check runs in the identical lighting and scale frame as Gate 1.

Supports:
  - Tier 1 (`--tier 1 --kit wayfarer|archer|fullplate`): fast 16-spp single-kit strip
    (`2D Set A Target | Pre-UE5 Cycles Baseline | New v2 PBR Front/Left/Back | Clay Front` +
    multi-build & layering strip) for inner-loop root-cause visual iteration.
  - Tier 2 (`--tier 2 --kit wayfarer|archer|fullplate|all`): full 40-spp Gate 2 comparison boards
    (Front/Left/Back/3/4 vs Set A & Pre-UE5 baseline, 1:1 structural close-ups, 5 contrasting
    builds, dynamic motion poses, 30-bone fist/grip close-ups, and cloak-over-plate mix).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
PT_DIR = ART_DIR / 'person_transfer'
for _p in (str(ART_DIR), str(PT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pil_compat import Image, ImageDraw  # noqa: E402
import ue5_cycles_boards as cb  # noqa: E402

ART_ROOT = Path(r'C:\dev\Art\OpenLegend-art')
CHAR_V2_DIR = ART_ROOT / 'ue5-character-v2' / 'family_9build'
CHAR_V2_TEX = CHAR_V2_DIR / 'textures'
WARDROBE_V2 = ART_ROOT / 'ue5-wardrobe-v2'

SETA_WAYFARER = ART_ROOT / '2026-11-25-garment-authoring-proof' / 'archive-v4' / 'refs' / 'kit-setA'
BASE_WAYFARER = ART_ROOT / '2026-11-25-garment-authoring-proof' / 'v2' / 'verify' / 'wayfarer' / 'renders'
SETA_ARCHER = ART_ROOT / '2026-11-29-modular-armor-sets' / 'refs' / 'a01-setA'
BASE_ARCHER = ART_ROOT / '2026-11-29-modular-armor-sets' / 'gate2' / 'a01' / 'boards' / 'a01_archer_leather_vs_setA.png'
SETA_PLATE = ART_ROOT / '2026-11-29-modular-armor-sets' / 'refs' / 'p01-setA'
BASE_PLATE = ART_ROOT / '2026-11-29-modular-armor-sets' / 'gate2' / 'p01' / 'boards' / 'p01_full_plate_vs_setA.png'


def _fit_panel_image(src_png: Path, out_png: Path, w: int, h: int, crop_box: tuple[float, float, float, float] | None = None) -> Path:
    """Aspect-preserve fit `src_png` (optional normalized crop box) into `(w, h)` neutral studio tile."""
    im = Image.open(src_png).convert('RGB')
    if crop_box is not None:
        iw, ih = im.size
        im = im.crop((int(iw * crop_box[0]), int(ih * crop_box[1]), int(iw * crop_box[2]), int(ih * crop_box[3])))
    iw, ih = im.size
    sc = min(w / max(iw, 1), h / max(ih, 1))
    nw, nh = max(1, int(round(iw * sc))), max(1, int(round(ih * sc)))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    bg = Image.new('RGB', (w, h), (38, 39, 42))
    bg.paste(im, ((w - nw) // 2, (h - nh) // 2))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    bg.save(out_png)
    return out_png


def _make_garment_pbr_mat(
    name: str,
    *,
    base_color: Path | None,
    normal_gl: Path | None = None,
    normal_dx: Path | None = None,
    orm: Path | None = None,
    metallic_override: float | None = None,
    rough_scale: float = 1.0,
    normal_strength: float = 1.0,
) -> bpy.types.Material:
    """Build Cycles Principled PBR shader from exported `T_*_{BaseColor,Normal,ORM}.png` maps."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    if base_color and base_color.is_file():
        t_bc = nt.nodes.new('ShaderNodeTexImage')
        t_bc.image = bpy.data.images.load(str(base_color), check_existing=True)
        t_bc.image.colorspace_settings.name = 'sRGB'
        if orm and orm.is_file():
            t_orm = nt.nodes.new('ShaderNodeTexImage')
            t_orm.image = bpy.data.images.load(str(orm), check_existing=True)
            t_orm.image.colorspace_settings.name = 'Non-Color'
            sep = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(t_orm.outputs['Color'], sep.inputs['Color'])
            # Subtle AO modulation (`0.35 + 0.65 * AO`) preserves baked crease depth without black crush
            ao_ramp = nt.nodes.new('ShaderNodeMath')
            ao_ramp.operation = 'MULTIPLY_ADD'
            ao_ramp.inputs[1].default_value = 0.65
            ao_ramp.inputs[2].default_value = 0.35
            nt.links.new(sep.outputs['Red'], ao_ramp.inputs[0])
            mix_ao = nt.nodes.new('ShaderNodeMix')
            mix_ao.data_type = 'RGBA'
            mix_ao.blend_type = 'MULTIPLY'
            mix_ao.inputs['Factor'].default_value = 0.70
            nt.links.new(t_bc.outputs['Color'], mix_ao.inputs['A'])
            nt.links.new(ao_ramp.outputs['Value'], mix_ao.inputs['B'])
            nt.links.new(mix_ao.outputs['Result'], bsdf.inputs['Base Color'])
            if rough_scale != 1.0:
                rm = nt.nodes.new('ShaderNodeMath')
                rm.operation = 'MULTIPLY'
                rm.use_clamp = True
                rm.inputs[1].default_value = rough_scale
                nt.links.new(sep.outputs['Green'], rm.inputs[0])
                nt.links.new(rm.outputs['Value'], bsdf.inputs['Roughness'])
            else:
                nt.links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
            if metallic_override is not None:
                bsdf.inputs['Metallic'].default_value = metallic_override
            else:
                nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
        else:
            nt.links.new(t_bc.outputs['Color'], bsdf.inputs['Base Color'])
            bsdf.inputs['Roughness'].default_value = 0.72
            if metallic_override is not None:
                bsdf.inputs['Metallic'].default_value = metallic_override
    nmap_p = normal_gl if (normal_gl and normal_gl.is_file()) else normal_dx
    is_dx = (nmap_p is normal_dx) and not (normal_gl and normal_gl.is_file())
    if nmap_p and nmap_p.is_file():
        t_nm = nt.nodes.new('ShaderNodeTexImage')
        t_nm.image = bpy.data.images.load(str(nmap_p), check_existing=True)
        t_nm.image.colorspace_settings.name = 'Non-Color'
        nm_node = nt.nodes.new('ShaderNodeNormalMap')
        nm_node.inputs['Strength'].default_value = normal_strength
        if is_dx:
            sep_n = nt.nodes.new('ShaderNodeSeparateColor')
            inv_g = nt.nodes.new('ShaderNodeMath')
            inv_g.operation = 'SUBTRACT'
            inv_g.inputs[0].default_value = 1.0
            cmb_n = nt.nodes.new('ShaderNodeCombineColor')
            nt.links.new(t_nm.outputs['Color'], sep_n.inputs['Color'])
            nt.links.new(sep_n.outputs['Red'], cmb_n.inputs['Red'])
            nt.links.new(sep_n.outputs['Green'], inv_g.inputs[1])
            nt.links.new(inv_g.outputs['Value'], cmb_n.inputs['Green'])
            nt.links.new(sep_n.outputs['Blue'], cmb_n.inputs['Blue'])
            nt.links.new(cmb_n.outputs['Color'], nm_node.inputs['Color'])
        else:
            nt.links.new(t_nm.outputs['Color'], nm_node.inputs['Color'])
        nt.links.new(nm_node.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def _attach_garment_fbx(
    fbx_path: Path,
    b_arm: bpy.types.Object,
    build_id: str,
    *,
    extra_morphs: dict[str, float] | None = None,
    slot_materials: list[bpy.types.Material] | None = None,
    clay_mat: bpy.types.Material | None = None,
) -> list[bpy.types.Object]:
    """Import a garment FBX, apply `(M, F)` + extra morphs, bind to `b_arm`, and assign PBR or clay shaders."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    added = [o for o in bpy.data.objects if o not in before]
    g_arms = [o for o in added if o.type == 'ARMATURE']
    g_meshes = [o for o in added if o.type == 'MESH']
    for gm in g_meshes:
        cb._set_build_shape_key(gm, build_id, extra_morphs, bake_into_mesh=True)
        gm.parent = b_arm
        gm.matrix_parent_inverse.identity()
        for m in list(gm.modifiers):
            if m.type == 'ARMATURE':
                m.object = b_arm
        if not any(m.type == 'ARMATURE' for m in gm.modifiers):
            mod = gm.modifiers.new('Armature', 'ARMATURE')
            mod.object = b_arm
        if clay_mat is not None:
            if gm.data.materials:
                for si in range(len(gm.data.materials)):
                    gm.data.materials[si] = clay_mat
            else:
                gm.data.materials.append(clay_mat)
        elif slot_materials:
            # Preserve every polygon's original multi-slot `material_index` (calling `materials.clear()` resets all to 0!)
            orig_idx = [p.material_index for p in gm.data.polygons]
            gm.data.materials.clear()
            for sm in slot_materials:
                gm.data.materials.append(sm)
            max_si = len(slot_materials) - 1
            for p, mi in zip(gm.data.polygons, orig_idx):
                p.material_index = min(mi, max_si)
    for ga in g_arms:
        bpy.data.objects.remove(ga, do_unlink=True)
    return g_meshes


def _wayfarer_piece_specs(kit_dir: Path, *, include_cloak: bool = True, over_plate: bool = False) -> tuple[list[dict], dict[str, float]]:
    """Build piece loading & PBR material specs from `wayfarer_build_receipt.json`."""
    tex = kit_dir / 'textures'
    brs = {'base_color': tex / 'T_Wayfarer_Brass_BaseColor.png', 'normal_gl': tex / 'T_Wayfarer_Brass_Normal_GL.png', 'orm': tex / 'T_Wayfarer_Brass_ORM.png', 'metallic_override': 0.92}
    g02_m = {'base_color': tex / 'T_g02_BaseColor.png', 'normal_gl': tex / 'T_g02_Normal_GL.png', 'orm': tex / 'T_g02_ORM.png'}
    pieces = [
        {
            'fbx': kit_dir / 'SK_g01_LinenTunic.fbx',
            'morphs': {},
            'slots': [
                {'base_color': tex / 'T_g01_BaseColor.png', 'normal_gl': tex / 'T_g01_Normal_GL.png', 'orm': tex / 'T_g01_ORM.png'},
                brs,
                {**g02_m, 'rough_scale': 0.85},
            ],
        },
        {
            'fbx': kit_dir / 'SK_g02_ScoutVest.fbx',
            'morphs': {},
            'slots': [g02_m, {**g02_m, 'rough_scale': 0.85}, brs],
        },
        {
            'fbx': kit_dir / 'SK_g03_Trousers.fbx',
            'morphs': {'tucked_in_boots': 1.0},
            'slots': [{'base_color': tex / 'T_g03_Twill_BaseColor.png', 'normal_gl': tex / 'T_g03_Twill_Normal_GL.png', 'orm': tex / 'T_g03_Twill_ORM.png'}],
        },
        {
            'fbx': kit_dir / 'SK_g04_ScoutBoots.fbx',
            'morphs': {},
            'slots': [
                {'base_color': tex / 'T_g04_Leather_BaseColor.png', 'normal_gl': tex / 'T_g04_Leather_Normal_GL.png', 'orm': tex / 'T_g04_Leather_ORM.png'},
                brs,
            ],
        },
    ]
    if include_cloak:
        pieces.append({
            'fbx': kit_dir / 'SK_g05_CloakRender.fbx',
            'morphs': {'over_plate': 1.0} if over_plate else {},
            'slots': [
                {'base_color': tex / 'T_g05_CloakWool_BaseColor.png', 'normal_gl': tex / 'T_g05_CloakWool_Normal_GL.png', 'orm': tex / 'T_g05_CloakWool_ORM.png'},
                brs,
            ],
        })
    comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_under_briefs': 0.0}
    return pieces, comp


def _archer_piece_specs(kit_dir: Path, *, include_cowl: bool = False) -> tuple[list[dict], dict[str, float]]:
    """Build piece loading & PBR specs for Archer Leather (`a01`) + optional hooded cowl."""
    tex = kit_dir / 'textures'
    pieces = [
        {
            'fbx': kit_dir / 'SK_a01_RangerBoots.fbx',
            'morphs': {},
            'slots': [{'base_color': tex / 'T_a01_Boots_BaseColor.png', 'normal_gl': tex / 'T_a01_Boots_Normal_GL.png', 'orm': tex / 'T_a01_Boots_ORM.png'}],
        },
        {
            'fbx': kit_dir / 'SK_a01_RangerLegs.fbx',
            'morphs': {'tucked_in_boots': 1.0},
            'slots': [{'base_color': tex / 'T_a01_Legs_BaseColor.png', 'normal_gl': tex / 'T_a01_Legs_Normal_GL.png', 'orm': tex / 'T_a01_Legs_ORM.png'}],
        },
        {
            'fbx': kit_dir / 'SK_a01_GlovesBracers.fbx',
            'morphs': {},
            'slots': [{'base_color': tex / 'T_a01_Gloves_BaseColor.png', 'normal_gl': tex / 'T_a01_Gloves_Normal_GL.png', 'orm': tex / 'T_a01_Gloves_ORM.png'}],
        },
        {
            'fbx': kit_dir / 'SK_a01_Cuirass.fbx',
            'morphs': {'tucked_under_bracers': 1.0},
            'slots': [{'base_color': tex / 'T_a01_Torso_BaseColor.png', 'normal_gl': tex / 'T_a01_Torso_Normal_GL.png', 'orm': tex / 'T_a01_Torso_ORM.png'}],
        },
    ]
    if include_cowl and (kit_dir / 'SK_a01_HoodedCowl.fbx').is_file():
        pieces.append({
            'fbx': kit_dir / 'SK_a01_HoodedCowl.fbx',
            'morphs': {},
            'slots': [
                {'base_color': tex / 'T_a01_CowlCloth_BaseColor.png', 'normal_gl': tex / 'T_a01_CowlCloth_Normal_GL.png', 'orm': tex / 'T_a01_CowlCloth_ORM.png'},
                {'base_color': tex / 'T_a01_CowlLeather_BaseColor.png', 'normal_gl': tex / 'T_a01_CowlLeather_Normal_GL.png', 'orm': tex / 'T_a01_CowlLeather_ORM.png'},
            ],
        })
    comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_cuff_wrist': 1.0}
    return pieces, comp


def _fullplate_piece_specs(kit_dir: Path, *, helm_mode: str = 'closed', add_wayfarer_cloak: Path | None = None) -> tuple[list[dict], dict[str, float]]:
    """Build piece loading & PBR specs for 15th-Century Full Plate (`p01`) + closed/open armet."""
    tex = kit_dir / 'textures'
    dbl_s = {'base_color': tex / 'T_p01_ArmingDoublet_BaseColor.png', 'normal_gl': tex / 'T_p01_ArmingDoublet_Normal_GL.png', 'orm': tex / 'T_p01_ArmingDoublet_ORM.png'}
    mail_s = {'base_color': tex / 'T_p01_Chainmail_BaseColor.png', 'normal_dx': tex / 'T_p01_Chainmail_Normal_DX.png', 'orm': tex / 'T_p01_Chainmail_ORM.png'}
    pieces = [
        {'fbx': kit_dir / 'SK_p01_ArmingDoubletMail.fbx', 'morphs': {}, 'slots': [dbl_s, mail_s]},
        {'fbx': kit_dir / 'SK_p01_MailSkirtRender.fbx', 'morphs': {}, 'slots': [mail_s]},
        {'fbx': kit_dir / 'SK_p01_TorsoPlate.fbx', 'morphs': {}, 'slots': [{'base_color': tex / 'T_p01_Torso_BaseColor.png', 'normal_gl': tex / 'T_p01_Torso_Normal_GL.png', 'orm': tex / 'T_p01_Torso_ORM.png'}]},
        {
            'fbx': kit_dir / 'SK_p01_LegPlateSabatons.fbx',
            'morphs': {},
            'slots': [
                {'base_color': tex / 'T_p01_Legs_BaseColor.png', 'normal_gl': tex / 'T_p01_Legs_Normal_GL.png', 'orm': tex / 'T_p01_Legs_ORM.png'},
                {'base_color': tex / 'T_p01_Sabatons_BaseColor.png', 'normal_gl': tex / 'T_p01_Sabatons_Normal_GL.png', 'orm': tex / 'T_p01_Sabatons_ORM.png'},
            ],
        },
        {
            'fbx': kit_dir / 'SK_p01_Gauntlets30.fbx',
            'morphs': {},
            'slots': [
                {'base_color': tex / 'T_p01_Gauntlets_BaseColor.png', 'normal_gl': tex / 'T_p01_Gauntlets_Normal_GL.png', 'orm': tex / 'T_p01_Gauntlets_ORM.png'},
            ],
        },
    ]
    if helm_mode in ('closed', 'open'):
        h_fbx = kit_dir / ('SK_p01_HelmClosed.fbx' if helm_mode == 'closed' else 'SK_p01_HelmOpen.fbx')
        pieces.append({
            'fbx': h_fbx,
            'morphs': {},
            'slots': [
                {'base_color': tex / 'T_p01_Helm_BaseColor.png', 'normal_gl': tex / 'T_p01_Helm_Normal_GL.png', 'orm': tex / 'T_p01_Helm_ORM.png'},
                dbl_s,
            ],
        })
    if add_wayfarer_cloak is not None and (add_wayfarer_cloak / 'SK_g05_CloakRender.fbx').is_file():
        w_tex = add_wayfarer_cloak / 'textures'
        pieces.append({
            'fbx': add_wayfarer_cloak / 'SK_g05_CloakRender.fbx',
            'morphs': {'over_plate': 1.0},
            'slots': [
                {'base_color': w_tex / 'T_g05_CloakWool_BaseColor.png', 'normal_gl': w_tex / 'T_g05_CloakWool_Normal_GL.png', 'orm': w_tex / 'T_g05_CloakWool_ORM.png'},
                {'base_color': w_tex / 'T_Wayfarer_Brass_BaseColor.png', 'normal_gl': w_tex / 'T_Wayfarer_Brass_Normal_GL.png', 'orm': w_tex / 'T_Wayfarer_Brass_ORM.png', 'metallic_override': 0.92},
            ],
        })
    comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_cuff_wrist': 1.0}
    return pieces, comp


def render_dressed_views(
    *,
    build_id: str,
    pieces: list[dict],
    comp_morphs: dict[str, float],
    views: list[tuple[str, float, Path]],
    anim_fbx: Path | None = None,
    anim_frame: int = 2,
    clay_mode: bool = False,
    samples: int = 16,
    width: int = 448,
    height: int = 672,
    focus_z_range: tuple[float, float] | None = None,
    focus_center: tuple[float, float, float] | None = None,
    focus_dist: float | None = None,
    hide_head: bool = False,
) -> None:
    """Load locked `ue5-character-v2` + garments once and render all requested camera azimuths."""
    loaded = cb.load_assembled_ue5_character(
        family_dir=CHAR_V2_DIR,
        tex_dir=CHAR_V2_TEX,
        build_id=build_id,
        clay_mode=clay_mode,
        show_briefs=False,
        extra_body_morphs=comp_morphs,
        body_anim_fbx=anim_fbx,
        head_anim_fbx=anim_fbx,
        anim_frame=anim_frame,
        keep_rigged=True,
    )
    b_arm = loaded['b_arm']
    b_obj = loaded['b_obj']
    h_obj = loaded['h_obj']
    if hide_head and h_obj is not None:
        h_obj.hide_render = True
        h_obj.hide_viewport = True

    g_clay = cb.make_clay_material('WardrobeClay', rgb=(0.54, 0.525, 0.505), roughness=0.46) if clay_mode else None
    all_objs = [o for o in (b_obj, h_obj) if o is not None and not o.hide_render]
    for idx, ps in enumerate(pieces):
        mats = None if clay_mode else [_make_garment_pbr_mat(f'WM_{idx}_{si}', **sd) for si, sd in enumerate(ps['slots'])]
        gms = _attach_garment_fbx(ps['fbx'], b_arm, build_id, extra_morphs=ps.get('morphs'), slot_materials=mats, clay_mat=g_clay)
        all_objs.extend(gms)

    bpy.context.view_layer.update()
    scn = bpy.context.scene
    pts = cb._eval_world_verts(all_objs)
    if focus_center is not None and focus_dist is not None:
        cx, cy, cz = focus_center
        dist = focus_dist
    else:
        if focus_z_range is not None:
            z0, z1 = focus_z_range
            sub = pts[(pts[:, 2] >= z0) & (pts[:, 2] <= z1)]
            if len(sub) > 20:
                pts = sub
        cx = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
        cy = 0.5 * (float(pts[:, 1].min()) + float(pts[:, 1].max()))
        z_lo, z_hi = float(pts[:, 2].min()), float(pts[:, 2].max())
        cz = 0.5 * (z_lo + z_hi)
        span_h = max(z_hi - z_lo, 0.28)
        span_w = max(float(pts[:, 0].max() - pts[:, 0].min()), float(pts[:, 1].max() - pts[:, 1].min()), 0.22)
        vfov = 2.0 * math.atan((24.0 / 2.0) / 135.0)
        hfov = 2.0 * math.atan((24.0 * (width / float(height)) / 2.0) / 135.0)
        dist = max((span_h * 1.14) / (2.0 * math.tan(vfov * 0.5)), (span_w * 1.16) / (2.0 * math.tan(hfov * 0.5)))

    lights = cb.configure_cycles_studio(scn, width=width, height=height, samples=samples, aim_z=cz, clay_mode=clay_mode)
    cam = lights['Camera']
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 24.0
    for _, az_deg, out_png in views:
        cb._reorient_lights_for_azimuth(lights, az_deg, cz, clay_mode)
        ang = math.radians(az_deg)
        cam_pos = (cx + dist * math.sin(ang), cy - dist * math.cos(ang), cz)
        cb.look_at(cam, cam_pos, (cx, cy, cz))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        scn.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)


def render_tier1_strip(kit: str, out_dir: Path, samples: int = 16) -> Path:
    """Fast ~25-35s Tier 1 matched strip (`Set A | Pre-UE5 Baseline | New v2 PBR/Clay` + multi-build)."""
    t0 = perf_counter()
    tmp = out_dir / f'_t1_{kit}'
    tmp.mkdir(parents=True, exist_ok=True)
    w, h = 420, 640
    relaxed = WARDROBE_V2 / 'wayfarer' / 'Anim_RelaxedStand_SetA.fbx'
    anim = relaxed if relaxed.is_file() else (CHAR_V2_DIR / 'anims' / 'Anim_Idle.fbx')

    if kit == 'wayfarer':
        kit_dir = WARDROBE_V2 / 'wayfarer'
        pieces_full, comp = _wayfarer_piece_specs(kit_dir, include_cloak=True)
        pieces_no_ck, _ = _wayfarer_piece_specs(kit_dir, include_cloak=False)
        ref_t = _fit_panel_image(SETA_WAYFARER / 'kit-setA-front.png', tmp / 'ref_seta.png', w, h)
        base_t = _fit_panel_image(BASE_WAYFARER / 'ensemble-5pc-pbr-front.png', tmp / 'ref_base.png', w, h)
        render_dressed_views(build_id='M050-F000', pieces=pieces_full, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h,
                             views=[('front', 0.0, tmp / 'v2_front.png'), ('left', -90.0, tmp / 'v2_left.png'), ('back', 180.0, tmp / 'v2_back.png')])
        render_dressed_views(build_id='M050-F000', pieces=pieces_full, comp_morphs=comp, anim_fbx=anim, clay_mode=True, samples=samples, width=w, height=h,
                             views=[('clay', 0.0, tmp / 'v2_clay.png')])
        render_dressed_views(build_id='M050-F000', pieces=pieces_no_ck, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h,
                             views=[('nock_f', 0.0, tmp / 'nock_front.png'), ('nock_b', 180.0, tmp / 'nock_back.png')])
        for bid in ('M000-F000', 'M050-F050', 'M050-F100', 'M100-F100'):
            render_dressed_views(build_id=bid, pieces=pieces_full, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h,
                                 views=[(bid, 0.0, tmp / f'b_{bid}.png')])
        rows = [
            [('2D Set A Target', ref_t), ('Nov 25 Baseline', base_t), ('New v2 PBR Front', tmp / 'v2_front.png'), ('New v2 PBR Left', tmp / 'v2_left.png'), ('New v2 PBR Back', tmp / 'v2_back.png'), ('New v2 Clay Front', tmp / 'v2_clay.png')],
            [('No Cloak Front (g01-g04)', tmp / 'nock_front.png'), ('No Cloak Back (g01-g04)', tmp / 'nock_back.png'), ('M000-F000 Full 5pc', tmp / 'b_M000-F000.png'), ('M050-F050 Midpoint', tmp / 'b_M050-F050.png'), ('M050-F100 Heavy', tmp / 'b_M050-F100.png'), ('M100-F100 Peak Heavy', tmp / 'b_M100-F100.png')],
        ]
        out_png = out_dir / 'tier1_wayfarer_strip.png'
    elif kit == 'archer':
        kit_dir = WARDROBE_V2 / 'archer'
        pieces_base, comp = _archer_piece_specs(kit_dir, include_cowl=False)
        pieces_cowl, _ = _archer_piece_specs(kit_dir, include_cowl=True)
        ref_t = _fit_panel_image(SETA_ARCHER / 'a01-setA-front.png', tmp / 'ref_seta.png', w, h)
        base_t = _fit_panel_image(BASE_ARCHER, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
        render_dressed_views(build_id='M050-F000', pieces=pieces_base, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h,
                             views=[('front', 0.0, tmp / 'v2_front.png'), ('left', -90.0, tmp / 'v2_left.png'), ('back', 180.0, tmp / 'v2_back.png')])
        render_dressed_views(build_id='M050-F000', pieces=pieces_base, comp_morphs=comp, anim_fbx=anim, clay_mode=True, samples=samples, width=w, height=h,
                             views=[('clay', 0.0, tmp / 'v2_clay.png')])
        render_dressed_views(build_id='M050-F000', pieces=pieces_cowl, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h,
                             views=[('cowl_f', 0.0, tmp / 'cowl_front.png'), ('cowl_l', -90.0, tmp / 'cowl_left.png')])
        for bid, use_cowl in (('M000-F000', False), ('M050-F050', True), ('M050-F100', False), ('M100-F100', True)):
            render_dressed_views(build_id=bid, pieces=pieces_cowl if use_cowl else pieces_base, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h,
                                 views=[(bid, 0.0, tmp / f'b_{bid}.png')])
        rows = [
            [('2D Set A Target', ref_t), ('Nov 29 Baseline', base_t), ('New v2 PBR Front', tmp / 'v2_front.png'), ('New v2 PBR Left', tmp / 'v2_left.png'), ('New v2 PBR Back', tmp / 'v2_back.png'), ('New v2 Clay Front', tmp / 'v2_clay.png')],
            [('Cowl Front (M050-F000)', tmp / 'cowl_front.png'), ('Cowl Left (M050-F000)', tmp / 'cowl_left.png'), ('M000-F000 Base', tmp / 'b_M000-F000.png'), ('M050-F050 + Cowl', tmp / 'b_M050-F050.png'), ('M050-F100 Base', tmp / 'b_M050-F100.png'), ('M100-F100 + Cowl', tmp / 'b_M100-F100.png')],
        ]
        out_png = out_dir / 'tier1_archer_strip.png'
    else:
        kit_dir = WARDROBE_V2 / 'fullplate'
        pieces_cl, comp = _fullplate_piece_specs(kit_dir, helm_mode='closed')
        pieces_op, _ = _fullplate_piece_specs(kit_dir, helm_mode='open')
        ref_t = _fit_panel_image(SETA_PLATE / 'p01-setA-front.png', tmp / 'ref_seta.png', w, h)
        base_t = _fit_panel_image(BASE_PLATE, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
        render_dressed_views(build_id='M050-F000', pieces=pieces_cl, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h, hide_head=True,
                             views=[('front', 0.0, tmp / 'v2_front.png'), ('left', -90.0, tmp / 'v2_left.png'), ('back', 180.0, tmp / 'v2_back.png')])
        render_dressed_views(build_id='M050-F000', pieces=pieces_cl, comp_morphs=comp, anim_fbx=anim, clay_mode=True, samples=samples, width=w, height=h, hide_head=True,
                             views=[('clay', 0.0, tmp / 'v2_clay.png')])
        render_dressed_views(build_id='M050-F000', pieces=pieces_op, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h,
                             views=[('open_f', 0.0, tmp / 'open_front.png')])
        render_dressed_views(build_id='M050-F000', pieces=pieces_op, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h, focus_z_range=(1.60, 2.08),
                             views=[('open_cu', 0.0, tmp / 'open_cu.png')])
        for bid, hm in (('M000-F000', 'closed'), ('M050-F050', 'open'), ('M050-F100', 'closed'), ('M100-F100', 'open')):
            render_dressed_views(build_id=bid, pieces=pieces_cl if hm == 'closed' else pieces_op, comp_morphs=comp, anim_fbx=anim, samples=samples, width=w, height=h, hide_head=(hm == 'closed'),
                                 views=[(bid, 0.0, tmp / f'b_{bid}.png')])
        rows = [
            [('2D Set A Target', ref_t), ('Nov 29 Baseline', base_t), ('New v2 Closed Front', tmp / 'v2_front.png'), ('New v2 Closed Left', tmp / 'v2_left.png'), ('New v2 Closed Back', tmp / 'v2_back.png'), ('New v2 Clay Front', tmp / 'v2_clay.png')],
            [('Open Armet Front', tmp / 'open_front.png'), ('Open Armet 1:1 Face', tmp / 'open_cu.png'), ('M000-F000 Closed', tmp / 'b_M000-F000.png'), ('M050-F050 Open', tmp / 'b_M050-F050.png'), ('M050-F100 Closed', tmp / 'b_M050-F100.png'), ('M100-F100 Open', tmp / 'b_M100-F100.png')],
        ]
        out_png = out_dir / 'tier1_fullplate_strip.png'

    cb.compose_labeled_grid(rows, out_png, tile_w=w, tile_h=h, title=f'Tier 1 Cycles Check - {kit.upper()} on Locked ue5-character-v2')
    print(f'Tier 1 {kit} board saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description='Render Tier 1 or Gate 2 Cycles wardrobe verification boards.')
    ap.add_argument('--tier', type=int, choices=(1, 2), default=1)
    ap.add_argument('--kit', choices=('wayfarer', 'archer', 'fullplate', 'all'), default='wayfarer')
    ap.add_argument('--out-dir', default=str(WARDROBE_V2 / 'gate2_boards'))
    ap.add_argument('--samples', type=int, default=0)
    args = ap.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spp = args.samples if args.samples > 0 else (16 if args.tier == 1 else 40)
    kits = ('wayfarer', 'archer', 'fullplate') if args.kit == 'all' else (args.kit,)
    for k in kits:
        render_tier1_strip(k, out_dir, samples=spp)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
