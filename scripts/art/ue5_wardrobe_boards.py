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
    detail_normal_gl: Path | None = None,
    detail_grain: Path | None = None,
    detail_scale: float = 9.0,
    detail_normal_strength: float = 0.34,
    detail_grain_strength: float = 0.28,
    metallic_override: float | None = None,
    rough_scale: float = 1.0,
    normal_strength: float = 1.0,
) -> bpy.types.Material:
    """Build Cycles Principled PBR shader from exported `T_*` maps + optional tiled `Set B` macro `DetailNormal`/`Grain`."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')

    # Shared scaled UV coordinate node strictly for secondary tiled real `Set B` macro detail layer (`0` base overwrite!)
    det_uv_out = None
    has_det_nm = bool(detail_normal_gl and detail_normal_gl.is_file() and detail_normal_strength > 1e-4)
    has_det_gr = bool(detail_grain and detail_grain.is_file() and detail_grain_strength > 1e-4)
    if has_det_nm or has_det_gr:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (detail_scale, detail_scale, 1.0)
        nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])
        det_uv_out = mp.outputs['Vector']

    if base_color and base_color.is_file():
        t_bc = nt.nodes.new('ShaderNodeTexImage')
        t_bc.image = bpy.data.images.load(str(base_color), check_existing=True)
        t_bc.image.colorspace_settings.name = 'sRGB'
        bc_out = t_bc.outputs['Color']
        if has_det_gr and det_uv_out is not None:
            t_gr = nt.nodes.new('ShaderNodeTexImage')
            t_gr.image = bpy.data.images.load(str(detail_grain), check_existing=True)
            t_gr.image.colorspace_settings.name = 'Non-Color'
            nt.links.new(det_uv_out, t_gr.inputs['Vector'])
            mix_gr = nt.nodes.new('ShaderNodeMix')
            mix_gr.data_type = 'RGBA'
            mix_gr.blend_type = 'OVERLAY'
            mix_gr.clamp_result = True
            mix_gr.inputs['Factor'].default_value = detail_grain_strength
            nt.links.new(bc_out, mix_gr.inputs['A'])
            nt.links.new(t_gr.outputs['Color'], mix_gr.inputs['B'])
            bc_out = mix_gr.outputs['Result']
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
            nt.links.new(bc_out, mix_ao.inputs['A'])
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
            nt.links.new(bc_out, bsdf.inputs['Base Color'])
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
        if is_dx or (has_det_nm and det_uv_out is not None):
            sep_b = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(t_nm.outputs['Color'], sep_b.inputs['Color'])
            r_out = sep_b.outputs['Red']
            g_out = sep_b.outputs['Green']
            b_out = sep_b.outputs['Blue']
            if is_dx:
                inv_g = nt.nodes.new('ShaderNodeMath')
                inv_g.operation = 'SUBTRACT'
                inv_g.inputs[0].default_value = 1.0
                nt.links.new(g_out, inv_g.inputs[1])
                g_out = inv_g.outputs['Value']
            if has_det_nm and det_uv_out is not None:
                # Tangent-space UDN detail-normal blend matching UE 5.8 `BlendAngleCorrectedNormals` (`R/G += (det-0.5)*str`)
                t_dn = nt.nodes.new('ShaderNodeTexImage')
                t_dn.image = bpy.data.images.load(str(detail_normal_gl), check_existing=True)
                t_dn.image.colorspace_settings.name = 'Non-Color'
                nt.links.new(det_uv_out, t_dn.inputs['Vector'])
                sep_d = nt.nodes.new('ShaderNodeSeparateColor')
                nt.links.new(t_dn.outputs['Color'], sep_d.inputs['Color'])
                for ch_name, base_s in (('Red', r_out), ('Green', g_out)):
                    sub_d = nt.nodes.new('ShaderNodeMath')
                    sub_d.operation = 'SUBTRACT'
                    sub_d.inputs[1].default_value = 0.5
                    nt.links.new(sep_d.outputs[ch_name], sub_d.inputs[0])
                    ma_d = nt.nodes.new('ShaderNodeMath')
                    ma_d.operation = 'MULTIPLY_ADD'
                    ma_d.use_clamp = True
                    ma_d.inputs[1].default_value = detail_normal_strength
                    nt.links.new(sub_d.outputs['Value'], ma_d.inputs[0])
                    nt.links.new(base_s, ma_d.inputs[2])
                    if ch_name == 'Red':
                        r_out = ma_d.outputs['Value']
                    else:
                        g_out = ma_d.outputs['Value']
            cmb_n = nt.nodes.new('ShaderNodeCombineColor')
            nt.links.new(r_out, cmb_n.inputs['Red'])
            nt.links.new(g_out, cmb_n.inputs['Green'])
            nt.links.new(b_out, cmb_n.inputs['Blue'])
            nt.links.new(cmb_n.outputs['Color'], nm_node.inputs['Color'])
        else:
            nt.links.new(t_nm.outputs['Color'], nm_node.inputs['Color'])
        nt.links.new(nm_node.outputs['Normal'], bsdf.inputs['Normal'])
    # Physically accurate `0`-emission Two-Sided interior parity (matching UE 5.8 `M_Wardrobe_Master`, `0` self-glow!):
    # - Cloth & leather (`g01..g05`, `a01`): drive `Backfacing` from the EXACT SAME `4K` `BaseColor` texture scaled
    #   by `0.78` (`0` flat untextured RGB camo blotches!) so grazed hems & cuffs preserve warm shaded `4K` weave.
    # - Steel armor (`p01`): drive `Backfacing` with a `0`-emission matte dark oiled-charcoal/leather `Principled BSDF`
    #   (`linear RGB = (0.045, 0.042, 0.040), Metallic = 0.12, Roughness = 0.80`).
    bc_nm_l = (base_color.name.lower() if base_color else '')
    out_n = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if out_n is not None and any(k in bc_nm_l for k in ('p01_', 'g01_', 'g02_', 'g03_', 'g04_', 'g05_', 'a01_')):
        geom_n = nt.nodes.new('ShaderNodeNewGeometry')
        bsdf_bk = nt.nodes.new('ShaderNodeBsdfPrincipled')
        if 'p01_' in bc_nm_l:
            # R58: Match front-facing oiled-iron inner-liner swatch (`sRGB 118,120,126 ~ linear 0.184`, `0` emission!)
            # so backfacing inner pauldron/armhole walls render as consistent matte oiled-iron lining instead of `#000000`.
            bsdf_bk.inputs['Base Color'].default_value = (0.180, 0.180, 0.190, 1.0)
            bsdf_bk.inputs['Metallic'].default_value = 0.12
            bsdf_bk.inputs['Roughness'].default_value = 0.78
        else:
            if 'bc_out' in locals():
                dim_bk = nt.nodes.new('ShaderNodeMix')
                dim_bk.data_type = 'RGBA'
                dim_bk.blend_type = 'MULTIPLY'
                dim_bk.inputs['Factor'].default_value = 1.0
                dim_bk.inputs['B'].default_value = (0.78, 0.78, 0.78, 1.0)
                nt.links.new(bc_out, dim_bk.inputs['A'])
                nt.links.new(dim_bk.outputs['Result'], bsdf_bk.inputs['Base Color'])
            else:
                bsdf_bk.inputs['Base Color'].default_value = (0.08, 0.08, 0.075, 1.0)
            bsdf_bk.inputs['Metallic'].default_value = 0.0
            bsdf_bk.inputs['Roughness'].default_value = 0.88
        mix_sh = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(geom_n.outputs['Backfacing'], mix_sh.inputs['Fac'])
        nt.links.new(bsdf.outputs['BSDF'], mix_sh.inputs[1])
        nt.links.new(bsdf_bk.outputs['BSDF'], mix_sh.inputs[2])
        nt.links.new(mix_sh.outputs['Shader'], out_n.inputs['Surface'])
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
        # Clear frozen FBX rest-pose `custom_split_normals` so Blender 5.2 Cycles computes true posed normals
        # dynamically under large `ARMATURE` bone swings (`+35°` trailing `SK_p01_LegPlate` cuisses in `fp_run.png`
        # stay mirror-polished steel instead of shading matte charcoal from stale rest normals!).
        bpy.ops.object.select_all(action='DESELECT')
        gm.select_set(True)
        bpy.context.view_layer.objects.active = gm
        orig_sm = [bool(p.use_smooth) for p in gm.data.polygons]
        if gm.data.has_custom_normals:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        if 'tunic' in fbx_path.name.lower() and any(not s for s in orig_sm):
            gm.data.polygons.foreach_set('use_smooth', orig_sm)
        else:
            gm.data.polygons.foreach_set('use_smooth', [True] * len(gm.data.polygons))
        # R61/R62: Use `52 deg` auto-sharp split on `g01` linen tunic AND explicitly mark any opposing-normal fold
        # edge (`dot(n0, n1) < 0.25`) sharp so rolled wrist cuffs & mitered side-vent hems NEVER produce
        # `dot(corner_normal, face_normal) = -1.0` Cycles `#000000` shadow-terminator black holes (`vest_front`, `g01_sleeves`!).
        sharp_deg = 52.0 if 'g01_linentunic' in fbx_path.name.lower() else 88.0
        gm.data.set_sharp_from_angle(angle=math.radians(sharp_deg))
        if 'g01_linentunic' in fbx_path.name.lower():
            _e_polys: dict[tuple[int, int], list[int]] = {}
            for _pi_g1, _p_g1 in enumerate(gm.data.polygons):
                _vs_g1 = _p_g1.vertices
                for _k_g1 in range(len(_vs_g1)):
                    _a1, _b1 = int(_vs_g1[_k_g1]), int(_vs_g1[(_k_g1 + 1) % len(_vs_g1)])
                    _ek1 = (_a1, _b1) if _a1 < _b1 else (_b1, _a1)
                    _e_polys.setdefault(_ek1, []).append(_pi_g1)
            for _e_g1 in gm.data.edges:
                _a1, _b1 = int(_e_g1.vertices[0]), int(_e_g1.vertices[1])
                _fps1 = _e_polys.get((_a1, _b1) if _a1 < _b1 else (_b1, _a1), ())
                if len(_fps1) == 2 and float(gm.data.polygons[_fps1[0]].normal.dot(gm.data.polygons[_fps1[1]].normal)) < 0.25:
                    _e_g1.use_edge_sharp = True
            for _p_g1 in gm.data.polygons:
                _c_g1 = gm.matrix_world @ _p_g1.center
                if abs(float(_c_g1.x)) > 0.455 and 1.04 < float(_c_g1.z) < 1.25 and _p_g1.area < 8e-5:
                    _p_g1.use_smooth = False
        gm.data.update()
        gm.parent = b_arm
        gm.matrix_parent_inverse.identity()
        # Match UE 5.8 GPUSkinVertexFactory & `SK_HumanMale_Body_LOD0` (`ue5_cycles_boards.py`) 1:1: standard Linear
        # Blend Skinning (`use_deform_preserve_volume = False`) — never Blender Dual-Quaternion mismatch over LBS RBF!
        for m in list(gm.modifiers):
            if m.type == 'ARMATURE':
                m.object = b_arm
                m.use_deform_preserve_volume = False
        if not any(m.type == 'ARMATURE' for m in gm.modifiers):
            mod = gm.modifiers.new('Armature', 'ARMATURE')
            mod.object = b_arm
            mod.use_deform_preserve_volume = False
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


def _slot_spec(tex: Path, prefix: str, *, detail_scale: float = 9.0, detail_normal_strength: float = 0.34, detail_grain_strength: float = 0.28) -> dict:
    """Build one PBR slot dict pairing baked 2K donor maps with real `Set B` 4K macro `DetailNormal` & `DetailGrain`."""
    return {
        'base_color': tex / f'T_{prefix}_BaseColor.png',
        'normal_gl': tex / f'T_{prefix}_Normal_GL.png',
        'orm': tex / f'T_{prefix}_ORM.png',
        'detail_normal_gl': tex / f'T_{prefix}_DetailNormal_GL.png',
        'detail_grain': tex / f'T_{prefix}_DetailGrain.png',
        'detail_scale': detail_scale,
        'detail_normal_strength': detail_normal_strength,
        'detail_grain_strength': detail_grain_strength,
    }


def _wayfarer_piece_specs(kit_dir: Path, *, include_cloak: bool = True, over_plate: bool = False) -> tuple[list[dict], dict[str, float]]:
    """Build piece loading & unified 2K donor PBR + Set B macro detail material specs for Wayfarer (`g01`-`g05`)."""
    tex = kit_dir / 'textures'
    pieces = [
        {
            'fbx': kit_dir / 'SK_g01_LinenTunic.fbx',
            'morphs': {},
            'slots': [_slot_spec(tex, 'g01', detail_scale=12.0, detail_normal_strength=0.36, detail_grain_strength=0.30)],
        },
        {
            'fbx': kit_dir / 'SK_g02_ScoutVest.fbx',
            'morphs': {},
            'slots': [_slot_spec(tex, 'g02', detail_scale=10.0, detail_normal_strength=0.34, detail_grain_strength=0.26)],
        },
        {
            'fbx': kit_dir / 'SK_g03_Trousers.fbx',
            'morphs': {'tucked_in_boots': 1.0},
            'slots': [_slot_spec(tex, 'g03_Twill', detail_scale=9.0, detail_normal_strength=0.44, detail_grain_strength=0.48)],
        },
        {
            'fbx': kit_dir / 'SK_g04_ScoutBoots.fbx',
            'morphs': {},
            'slots': [_slot_spec(tex, 'g04_Leather', detail_scale=9.0, detail_normal_strength=0.32, detail_grain_strength=0.22)],
        },
    ]
    if include_cloak:
        pieces.append({
            'fbx': kit_dir / 'SK_g05_CloakRender.fbx',
            'morphs': {'over_plate': 1.0} if over_plate else {},
            'slots': [_slot_spec(tex, 'g05_CloakWool', detail_scale=11.0, detail_normal_strength=0.40, detail_grain_strength=0.36)],
        })
    comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_under_briefs': 0.0}
    return pieces, comp


def _archer_piece_specs(kit_dir: Path, *, include_cowl: bool = False) -> tuple[list[dict], dict[str, float]]:
    """Build piece loading & PBR + Set B macro detail specs for Archer Leather (`a01`) + optional hooded cowl."""
    tex = kit_dir / 'textures'
    pieces = [
        {
            'fbx': kit_dir / 'SK_a01_RangerBoots.fbx',
            'morphs': {},
            'slots': [_slot_spec(tex, 'a01_Boots', detail_scale=9.0, detail_normal_strength=0.34, detail_grain_strength=0.24)],
        },
        {
            'fbx': kit_dir / 'SK_a01_RangerLegs.fbx',
            'morphs': {'tucked_in_boots': 1.0},
            'slots': [_slot_spec(tex, 'a01_Legs', detail_scale=10.0, detail_normal_strength=0.34, detail_grain_strength=0.26)],
        },
        {
            'fbx': kit_dir / 'SK_a01_GlovesBracers.fbx',
            'morphs': {},
            'slots': [_slot_spec(tex, 'a01_Gloves', detail_scale=9.0, detail_normal_strength=0.34, detail_grain_strength=0.24)],
        },
        {
            'fbx': kit_dir / 'SK_a01_Cuirass.fbx',
            'morphs': {'tucked_under_bracers': 1.0},
            'slots': [_slot_spec(tex, 'a01_Torso', detail_scale=10.0, detail_normal_strength=0.34, detail_grain_strength=0.24)],
        },
    ]
    if include_cowl and (kit_dir / 'SK_a01_HoodedCowl.fbx').is_file():
        pieces.append({
            'fbx': kit_dir / 'SK_a01_HoodedCowl.fbx',
            'morphs': {},
            'slots': [_slot_spec(tex, 'a01_CowlCloth', detail_scale=11.0, detail_normal_strength=0.38, detail_grain_strength=0.34)],
        })
    comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_cuff_wrist': 1.0}
    return pieces, comp


def _fullplate_piece_specs(kit_dir: Path, *, helm_mode: str = 'closed', add_wayfarer_cloak: Path | None = None) -> tuple[list[dict], dict[str, float]]:
    """Build piece loading & PBR + Set B macro detail specs for 15th-Century Full Plate (`p01`) + closed/open armet."""
    tex = kit_dir / 'textures'
    dbl_s = {'base_color': tex / 'T_p01_ArmingDoublet_BaseColor.png', 'normal_gl': tex / 'T_p01_ArmingDoublet_Normal_GL.png', 'orm': tex / 'T_p01_ArmingDoublet_ORM.png'}
    mail_s = {'base_color': tex / 'T_p01_Chainmail_BaseColor.png', 'normal_dx': tex / 'T_p01_Chainmail_Normal_DX.png', 'orm': tex / 'T_p01_Chainmail_ORM.png'}
    pieces: list[dict] = []
    if (kit_dir / 'SK_p01_ArmingDoubletMail.fbx').is_file():
        pieces.append({'fbx': kit_dir / 'SK_p01_ArmingDoubletMail.fbx', 'morphs': {}, 'slots': [dbl_s, mail_s]})
    if (kit_dir / 'SK_p01_MailSkirtRender.fbx').is_file():
        pieces.append({'fbx': kit_dir / 'SK_p01_MailSkirtRender.fbx', 'morphs': {}, 'slots': [mail_s]})
    pieces.append({
        'fbx': kit_dir / 'SK_p01_TorsoPlate.fbx',
        'morphs': {},
        'slots': [_slot_spec(tex, 'p01_Torso', detail_scale=7.0, detail_normal_strength=0.06, detail_grain_strength=0.06)],
    })
    if (kit_dir / 'SK_p01_LegPlateSabatons.fbx').is_file():
        pieces.append({
            'fbx': kit_dir / 'SK_p01_LegPlateSabatons.fbx',
            'morphs': {},
            'slots': [
                _slot_spec(tex, 'p01_Legs', detail_scale=7.0, detail_normal_strength=0.12, detail_grain_strength=0.09),
                _slot_spec(tex, 'p01_Sabatons', detail_scale=7.0, detail_normal_strength=0.12, detail_grain_strength=0.09),
            ],
        })
    else:
        if (kit_dir / 'SK_p01_LegPlate.fbx').is_file():
            pieces.append({
                'fbx': kit_dir / 'SK_p01_LegPlate.fbx',
                'morphs': {},
                'slots': [_slot_spec(tex, 'p01_Legs', detail_scale=7.0, detail_normal_strength=0.12, detail_grain_strength=0.09)],
            })
        if (kit_dir / 'SK_p01_Sabatons.fbx').is_file():
            pieces.append({
                'fbx': kit_dir / 'SK_p01_Sabatons.fbx',
                'morphs': {},
                'slots': [_slot_spec(tex, 'p01_Sabatons', detail_scale=7.0, detail_normal_strength=0.12, detail_grain_strength=0.09)],
            })
    pieces.append({
        'fbx': kit_dir / 'SK_p01_Gauntlets30.fbx',
        'morphs': {},
        'slots': [_slot_spec(tex, 'p01_Gauntlets', detail_scale=7.0, detail_normal_strength=0.12, detail_grain_strength=0.09)],
    })
    if helm_mode in ('closed', 'open'):
        h_fbx = kit_dir / ('SK_p01_HelmClosed.fbx' if helm_mode == 'closed' else 'SK_p01_HelmOpen.fbx')
        h_slots = [_slot_spec(tex, 'p01_Helm', detail_scale=7.0, detail_normal_strength=0.10, detail_grain_strength=0.08)]
        if (tex / 'T_p01_ArmingDoublet_BaseColor.png').is_file():
            h_slots.append(dbl_s)
        pieces.append({'fbx': h_fbx, 'morphs': {}, 'slots': h_slots})
    if add_wayfarer_cloak is not None and (add_wayfarer_cloak / 'SK_g05_CloakRender.fbx').is_file():
        w_tex = add_wayfarer_cloak / 'textures'
        pieces.append({
            'fbx': add_wayfarer_cloak / 'SK_g05_CloakRender.fbx',
            'morphs': {'over_plate': 1.0},
            'slots': [
                {'base_color': w_tex / 'T_g05_CloakWool_BaseColor.png', 'normal_gl': w_tex / 'T_g05_CloakWool_Normal_GL.png', 'orm': w_tex / 'T_g05_CloakWool_ORM.png'},
            ],
        })
    comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_cuff_wrist': 1.0}
    return pieces, comp


def _rigidly_place_unmodified_raw_donor(
    hi_obj: bpy.types.Object,
    b_obj: bpy.types.Object,
    h_obj: bpy.types.Object | None,
    jpos: dict[str, Vector],
    *,
    role: str,
) -> list[bpy.types.Object]:
    """Place an UNMODIFIED raw `4K` `.glb` donor onto `M050-F000` using strictly rigid `(R, s, t)` ONLY!

    Zero decimation, zero vertex smoothing, zero cavity deletion, zero UV repack, and zero texture rebake:
    shows the literal raw `1M-8M`-face `4K` Meshy `.glb` mesh in the exact same studio camera frame as `New v2`.
    """
    import ue5_single_wall as sw

    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    pel_z, nk_z = float(jpos['pelvis'].z), float(jpos['neck_01'].z)
    ank_z = 0.5 * (float(jpos['foot_l'].z) + float(jpos['foot_r'].z))
    placed = [hi_obj]

    n_v = len(hi_obj.data.vertices)
    buf = np.empty(n_v * 3, dtype=np.float32)
    hi_obj.data.vertices.foreach_get('co', buf)
    pts = buf.reshape((n_v, 3)).astype(np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    dz = max(float(mx[2] - mn[2]), 1e-4)
    cx_d, cy_d = 0.5 * (float(mn[0]) + float(mx[0])), 0.5 * (float(mn[1]) + float(mx[1]))

    if role in ('sleeved_torso', 'open_cloak', 'hooded_cowl'):
        sw.rigidly_align_raw_donor_to_body(hi_obj, b_obj, jpos, mode=role, head_obj=h_obj)
    elif role == 'vest':
        z_top, z_bot = nk_z - 0.014, pel_z - 0.140
        sc = (z_top - z_bot) / dz
        pts_w = (pts - np.array([[cx_d, cy_d, float(mx[2])]])) * sc + np.array([[sp_x, sp_y, z_top]])
        hi_obj.data.vertices.foreach_set('co', pts_w.astype(np.float32).ravel())
        hi_obj.data.update()
    elif role == 'legs':
        z_top = pel_z + 0.10
        z_bot = max(ank_z + 0.015, 0.095)
        sc = (z_top - z_bot) / dz
        pts_w = (pts - np.array([[cx_d, cy_d, float(mx[2])]])) * sc + np.array([[sp_x, sp_y, z_top]])
        hi_obj.data.vertices.foreach_set('co', pts_w.astype(np.float32).ravel())
        hi_obj.data.update()
    elif role == 'helm' and h_obj is not None:
        hd_j = jpos['head']
        h_pts = np.array([(h_obj.matrix_world @ v.co)[:] for v in h_obj.data.vertices], dtype=np.float64)
        h_cran = h_pts[h_pts[:, 2] >= float(hd_j.z) - 0.05]
        h_mn, h_mx = h_cran.min(axis=0), h_cran.max(axis=0)
        up_pts = pts[pts[:, 2] > mn[2] + 0.42 * dz]
        d_w = max(float(up_pts[:, 0].max() - up_pts[:, 0].min()), 1e-4)
        d_d = max(float(up_pts[:, 1].max() - up_pts[:, 1].min()), 1e-4)
        sc = max((float(h_mx[0] - h_mn[0]) + 0.036) / d_w, (float(h_mx[1] - h_mn[1]) + 0.040) / d_d)
        ucx = 0.5 * (float(up_pts[:, 0].min()) + float(up_pts[:, 0].max()))
        ucy = 0.5 * (float(up_pts[:, 1].min()) + float(up_pts[:, 1].max()))
        hcx = 0.5 * (float(h_mn[0]) + float(h_mx[0]))
        hcy = 0.5 * (float(h_mn[1]) + float(h_mx[1]))
        pts_w = (pts - np.array([[ucx, ucy, float(mx[2])]])) * sc + np.array([[hcx, hcy - 0.006, float(h_mx[2]) + 0.024]])
        hi_obj.data.vertices.foreach_set('co', pts_w.astype(np.float32).ravel())
        hi_obj.data.update()
    elif role == 'boot_single_left':
        ft_l, bl_l = np.array(jpos['foot_l'][:], dtype=np.float64), np.array(jpos['ball_l'][:], dtype=np.float64)
        t_dir = bl_l[:2] - ft_l[:2]
        t_dir /= max(float(np.linalg.norm(t_dir)), 1e-6)
        top_xy = pts[pts[:, 2] > mn[2] + 0.65 * dz, :2].mean(axis=0)
        low_xy = pts[pts[:, 2] < mn[2] + 0.25 * dz, :2]
        toe_xy = low_xy[int(np.argmax(np.sum((low_xy - top_xy[None, :]) ** 2, axis=1)))]
        d_dir = (toe_xy - top_xy) / max(float(np.linalg.norm(toe_xy - top_xy)), 1e-6)
        da = math.atan2(float(t_dir[1]), float(t_dir[0])) - math.atan2(float(d_dir[1]), float(d_dir[0]))
        ca, sa = math.cos(da), math.sin(da)
        rot_xy = np.array([[ca, -sa], [sa, ca]], dtype=np.float64)
        pts_r = pts.copy()
        pts_r[:, :2] = (pts[:, :2] - top_xy[None, :]) @ rot_xy.T
        proj_d = pts_r[pts_r[:, 2] < mn[2] + 0.25 * dz, :2] @ t_dir
        sc = 0.30 / max(float(proj_d.max() - proj_d.min()), 1e-4)
        pts_s = pts_r * sc
        pts_s[:, 0] += float(ft_l[0])
        pts_s[:, 1] += float(ft_l[1])
        pts_s[:, 2] += -float(pts_s[:, 2].min())
        hi_obj.data.vertices.foreach_set('co', pts_s.astype(np.float32).ravel())
        hi_obj.data.update()
        mir = hi_obj.copy()
        mir.data = hi_obj.data.copy()
        mir.name = f'{hi_obj.name}_MirR'
        bpy.context.collection.objects.link(mir)
        mir.scale.x = -1.0
        mir.location.x = 2.0 * sp_x
        placed.append(mir)
    elif role == 'hand_single_left':
        la_l, ha_l = np.array(jpos['lowerarm_l'][:], dtype=np.float64), np.array(jpos['hand_l'][:], dtype=np.float64)
        j_mid3 = np.array(jpos['middle_03_l'][:], dtype=np.float64)
        j_idx1, j_pnk1 = np.array(jpos['index_01_l'][:], dtype=np.float64), np.array(jpos['pinky_01_l'][:], dtype=np.float64)
        j_thb2 = np.array(jpos['thumb_02_l'][:], dtype=np.float64)
        e_dist = (j_mid3 - ha_l) / max(float(np.linalg.norm(j_mid3 - ha_l)), 1e-6)
        e_rad = (j_idx1 - j_pnk1) - e_dist * float(np.dot(j_idx1 - j_pnk1, e_dist))
        e_rad /= max(float(np.linalg.norm(e_rad)), 1e-6)
        if float(np.dot(j_thb2 - ha_l, e_rad)) < 0.0:
            e_rad = -e_rad
        e_dors = np.cross(e_dist, e_rad)
        e_dors /= max(float(np.linalg.norm(e_dors)), 1e-6)
        if e_dors[2] < 0.0:
            e_dors = -e_dors
        z_wr = float(mn[2]) + 0.50 * dz
        wr_sl = pts[np.abs(pts[:, 2] - z_wr) < 0.06 * dz]
        wr_d = wr_sl.mean(axis=0) if len(wr_sl) >= 10 else np.array([cx_d, cy_d, z_wr])
        sc_h = (float(np.linalg.norm(j_mid3 - ha_l)) * 1.18) / max(float(wr_d[2] - mn[2]), 1e-4)
        xp_s = pts[pts[:, 0] > wr_d[0] + 0.25 * (mx[0] - mn[0])]
        xn_s = pts[pts[:, 0] < wr_d[0] - 0.25 * (mx[0] - mn[0])]
        d_ts = 1.0 if (float(xp_s[:, 2].min()) if len(xp_s) > 10 else 0.0) > (float(xn_s[:, 2].min()) if len(xn_s) > 10 else 0.0) else -1.0
        d_dist, d_rad, d_dors = np.array([0.0, 0.0, -1.0]), np.array([d_ts, 0.0, 0.0]), np.array([0.0, -1.0, 0.0])
        pts_use = pts.copy()
        if float(np.linalg.det(np.column_stack([d_dist, d_rad, d_dors]))) * float(np.linalg.det(np.column_stack([e_dist, e_rad, e_dors]))) < 0.0:
            pts_use[:, 0] = 2.0 * float(wr_d[0]) - pts_use[:, 0]
            d_rad = -d_rad
            hi_obj.scale.x = 1.0
        r_al = np.column_stack([e_dist, e_rad, e_dors]) @ np.column_stack([d_dist, d_rad, d_dors]).T
        pts_w = (pts_use - wr_d[None, :]) @ (r_al.T * sc_h) + ha_l[None, :]
        hi_obj.data.vertices.foreach_set('co', pts_w.astype(np.float32).ravel())
        hi_obj.data.update()
        mir = hi_obj.copy()
        mir.data = hi_obj.data.copy()
        mir.name = f'{hi_obj.name}_MirR'
        bpy.context.collection.objects.link(mir)
        mir.scale.x = -1.0
        mir.location.x = 2.0 * sp_x
        placed.append(mir)
    return placed


def render_aligned_raw_donor_kit_views(
    kit: str,
    *,
    views: list[tuple[str, float, Path]],
    clay_mode: bool = False,
    samples: int = 16,
    width: int = 448,
    height: int = 672,
    include_cloak: bool = True,
    include_cowl: bool = False,
) -> None:
    """Render UNMODIFIED raw `4K` `.glb` donors rigidly aligned over `M050-F000` in the matched Cycles studio!"""
    from runtime_env import load_wardrobe_manifest
    import ue5_donor_transfer as dt
    import ue5_single_wall as sw

    manifest = load_wardrobe_manifest()
    hide_head = kit == 'fullplate'
    loaded = cb.load_assembled_ue5_character(
        family_dir=CHAR_V2_DIR,
        tex_dir=CHAR_V2_TEX,
        build_id='M050-F000',
        clay_mode=clay_mode,
        show_briefs=False,
        keep_rigged=True,
    )
    b_arm, b_obj, h_obj = loaded['b_arm'], loaded['b_obj'], loaded['h_obj']
    jpos = sw.posed_joint_positions(b_arm)
    if hide_head and h_obj is not None:
        h_obj.hide_render = True
        h_obj.hide_viewport = True

    donor_specs: list[tuple[str, Path, str]] = []
    if kit == 'wayfarer':
        wf = manifest['outfits']['wayfarer']['pieces']
        donor_specs = [
            ('g01', ART_ROOT / wf['g01']['authoritativeHighPolyDonor3D']['workspaceRel'], 'sleeved_torso'),
            ('g02', ART_ROOT / wf['g02']['authoritativeHighPolyDonor3D']['workspaceRel'], 'vest'),
            ('g03', ART_ROOT / wf['g03']['authoritativeHighPolyDonor3D']['workspaceRel'], 'legs'),
            ('g04', ART_ROOT / wf['g04']['authoritativeHighPolyDonor3D']['workspaceRel'], 'boot_single_left'),
        ]
        if include_cloak:
            donor_specs.append(('g05', ART_ROOT / wf['g05']['authoritativeHighPolyDonor3D']['workspaceRel'], 'open_cloak'))
    elif kit == 'archer':
        a_d = manifest['outfits']['a01']['authoritativeHighPolyDonors3D']
        donor_specs = [
            ('a01_torso', ART_ROOT / a_d['torso']['workspaceRel'], 'sleeved_torso'),
            ('a01_legs', ART_ROOT / a_d['legs']['workspaceRel'], 'legs'),
            ('a01_gloves', ART_ROOT / a_d['gloves']['workspaceRel'], 'hand_single_left'),
            ('a01_boots', ART_ROOT / a_d['boots']['workspaceRel'], 'boot_single_left'),
        ]
        if include_cowl:
            donor_specs.append(('a01_cowl', ART_ROOT / a_d['cowl']['workspaceRel'], 'hooded_cowl'))
    else:
        p_d = manifest['outfits']['p01']['authoritativeHighPolyDonors3D']
        donor_specs = [
            ('p01_torso', ART_ROOT / p_d['torso']['workspaceRel'], 'sleeved_torso'),
            ('p01_legs', ART_ROOT / p_d['legs']['workspaceRel'], 'legs'),
            ('p01_gauntlets', ART_ROOT / p_d['gauntlets']['workspaceRel'], 'hand_single_left'),
            ('p01_sabatons', ART_ROOT / p_d['sabatons']['workspaceRel'], 'boot_single_left'),
            ('p01_helm', ART_ROOT / p_d['helm']['workspaceRel'], 'helm'),
        ]

    g_clay = cb.make_clay_material('RawDonorClay', rgb=(0.54, 0.525, 0.505), roughness=0.46) if clay_mode else None
    all_objs = [o for o in (b_obj, h_obj) if o is not None and not o.hide_render]
    for d_nm, glb_p, role in donor_specs:
        hi_o, _ = dt.import_raw_donor(glb_p, name=f'_RawKit_{d_nm}')
        placed = _rigidly_place_unmodified_raw_donor(hi_o, b_obj, h_obj, jpos, role=role)
        if g_clay is not None:
            for po in placed:
                po.data.materials.clear()
                po.data.materials.append(g_clay)
                for _poly_c in po.data.polygons:
                    _poly_c.material_index = 0
                for _ms_c in po.material_slots:
                    _ms_c.material = g_clay
        all_objs.extend(placed)

    bpy.context.view_layer.update()
    scn = bpy.context.scene
    pts = cb._eval_world_verts(all_objs)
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
        cb.look_at(cam, (cx + dist * math.sin(ang), cy - dist * math.cos(ang), cz), (cx, cy, cz))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        scn.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)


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
    # Mirror UE5 `ABP_Body_PostProcess` for unkeyed MetaHuman hand/finger corrective helper bones (`*_bulge_*`,
    # `*_side_inn_*`, `*_side_out_*`, `*_palm_*`, `*_palmMid_*`): when primary finger bones curl in `Anim_OverheadReach`
    # (`24°–26°`), unkeyed helpers left at `0°` create serrated/spiky bare fingers in Cycles (`r2_1`/`r2_2`/`r2_3`)!
    if anim_fbx is not None and b_arm is not None:
        import re as _re_hb
        from mathutils import Quaternion as _Quat_hb

        _hb_pat = _re_hb.compile(r'^(thumb|index|middle|ring|pinky)_(\d\d)_(?:[a-zA-Z0-9_]+)_(l|r)$')
        _id_q = _Quat_hb((1.0, 0.0, 0.0, 0.0))
        for pb_h in b_arm.pose.bones:
            m_hb = _hb_pat.match(pb_h.name)
            if not m_hb:
                continue
            if pb_h.matrix_basis.to_quaternion().angle > 1e-3:
                continue
            drv_pb = b_arm.pose.bones.get(f'{m_hb.group(1)}_{m_hb.group(2)}_{m_hb.group(3)}')
            if drv_pb is not None and pb_h.parent is not drv_pb:
                dq_h = drv_pb.matrix_basis.to_quaternion()
                if dq_h.angle > 1e-3:
                    # Convert driver rotation into helper's local rest frame before slerping `0.55` (matches UE5 RBF)!
                    r_drv = drv_pb.bone.matrix_local.to_3x3()
                    r_hlp = pb_h.bone.matrix_local.to_3x3()
                    q_loc = (r_hlp.inverted() @ r_drv @ dq_h.to_matrix() @ r_drv.inverted() @ r_hlp).to_quaternion()
                    pb_h.matrix_basis = _id_q.slerp(q_loc, 0.55).to_matrix().to_4x4()
        bpy.context.view_layer.update()
    # Clear stale rest-pose custom split normals on animated `b_obj` so Cycles evaluates true posed smooth normals on
    # `150°` raised hands (prevents rest-pose custom normals from pointing backward and blacking out palms/fingers!)
    if anim_fbx is not None and b_obj is not None and b_obj.data.has_custom_normals:
        bpy.ops.object.select_all(action='DESELECT')
        b_obj.select_set(True)
        bpy.context.view_layer.objects.active = b_obj
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
        b_obj.data.polygons.foreach_set('use_smooth', [True] * len(b_obj.data.polygons))
        b_obj.data.update()
    if hide_head and h_obj is not None:
        h_obj.hide_render = True
        h_obj.hide_viewport = True

    g_clay = cb.make_clay_material('WardrobeClay', rgb=(0.54, 0.525, 0.505), roughness=0.46) if clay_mode else None
    all_objs = [o for o in (b_obj, h_obj) if o is not None and not o.hide_render]
    rbf_m = loaded.get('active_rbf_morphs') or {}
    for idx, ps in enumerate(pieces):
        mats = None if clay_mode else [_make_garment_pbr_mat(f'WM_{idx}_{si}', **sd) for si, sd in enumerate(ps['slots'])]
        em = {**rbf_m, **(ps.get('morphs') or {})} if rbf_m else ps.get('morphs')
        gms = _attach_garment_fbx(ps['fbx'], b_arm, build_id, extra_morphs=em, slot_materials=mats, clay_mat=g_clay)
        all_objs.extend(gms)

    bpy.context.view_layer.update()
    scn = bpy.context.scene
    pts = cb._eval_world_verts(all_objs)
    z_hi_all = float(pts[:, 2].max()) if len(pts) else 2.0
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
        if z_hi_all > 2.08 and focus_center is None and focus_z_range is None:
            # Lift studio Key/Rim above overhead-raised hands (`z_hi ~ 2.45 m`) so raised palms stay cleanly lit!
            rot_l = math.radians(180.0) if abs(az_deg) > 135.0 else 0.0
            cl, sl = math.cos(rot_l), math.sin(rot_l)
            for lnm, (lx, ly, lz) in (
                ('Key', (-1.40, -2.35, z_hi_all + 0.55)),
                ('Fill', (1.85, -2.15, max(cz + 0.25, 1.50))),
                ('Rim', (1.05, 2.15, z_hi_all + 0.35)),
            ):
                if lnm in lights:
                    cb.look_at(lights[lnm], (cl * lx - sl * ly, sl * lx + cl * ly, lz), (cx, cy, cz + 0.15))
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
    # Match each kit's exact Set A neutral arm pose: Wayfarer ~21° relaxed stand vs Archer/Full Plate canonical ~40° A-pose!
    anim = relaxed if (kit == 'wayfarer' and relaxed.is_file()) else None

    if kit == 'wayfarer':
        kit_dir = WARDROBE_V2 / 'wayfarer'
        pieces_full, comp = _wayfarer_piece_specs(kit_dir, include_cloak=True)
        pieces_no_ck, _ = _wayfarer_piece_specs(kit_dir, include_cloak=False)
        ref_t = _fit_panel_image(SETA_WAYFARER / 'kit-setA-front.png', tmp / 'ref_seta.png', w, h)
        base_t = _fit_panel_image(BASE_WAYFARER / 'ensemble-5pc-pbr-front.png', tmp / 'ref_base.png', w, h)
        render_aligned_raw_donor_kit_views('wayfarer', samples=samples, width=w, height=h, include_cloak=True,
                                           views=[('raw_pbr', 0.0, tmp / 'raw_donor_pbr.png')])
        render_aligned_raw_donor_kit_views('wayfarer', clay_mode=True, samples=samples, width=w, height=h, include_cloak=True,
                                           views=[('raw_clay', 0.0, tmp / 'raw_donor_clay.png')])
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
            [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 25 Baseline', base_t), ('New v2 PBR Front', tmp / 'v2_front.png'), ('New v2 PBR Left', tmp / 'v2_left.png'), ('New v2 PBR Back', tmp / 'v2_back.png')],
            [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'v2_clay.png'), ('No Cloak Front (g01-g04)', tmp / 'nock_front.png'), ('No Cloak Back (g01-g04)', tmp / 'nock_back.png'), ('M000-F000 Full 5pc', tmp / 'b_M000-F000.png'), ('M100-F100 Peak Heavy', tmp / 'b_M100-F100.png')],
        ]
        out_png = out_dir / 'tier1_wayfarer_strip.png'
    elif kit == 'archer':
        kit_dir = WARDROBE_V2 / 'archer'
        pieces_base, comp = _archer_piece_specs(kit_dir, include_cowl=False)
        pieces_cowl, _ = _archer_piece_specs(kit_dir, include_cowl=True)
        ref_t = _fit_panel_image(SETA_ARCHER / 'a01-setA-front.png', tmp / 'ref_seta.png', w, h)
        base_t = _fit_panel_image(BASE_ARCHER, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
        render_aligned_raw_donor_kit_views('archer', samples=samples, width=w, height=h, include_cowl=False,
                                           views=[('raw_pbr', 0.0, tmp / 'raw_donor_pbr.png')])
        render_aligned_raw_donor_kit_views('archer', clay_mode=True, samples=samples, width=w, height=h, include_cowl=False,
                                           views=[('raw_clay', 0.0, tmp / 'raw_donor_clay.png')])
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
            [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 29 Baseline', base_t), ('New v2 PBR Front', tmp / 'v2_front.png'), ('New v2 PBR Left', tmp / 'v2_left.png'), ('New v2 PBR Back', tmp / 'v2_back.png')],
            [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'v2_clay.png'), ('Cowl Front (M050-F000)', tmp / 'cowl_front.png'), ('Cowl Left (M050-F000)', tmp / 'cowl_left.png'), ('M000-F000 Base', tmp / 'b_M000-F000.png'), ('M100-F100 + Cowl', tmp / 'b_M100-F100.png')],
        ]
        out_png = out_dir / 'tier1_archer_strip.png'
    else:
        kit_dir = WARDROBE_V2 / 'fullplate'
        pieces_cl, comp = _fullplate_piece_specs(kit_dir, helm_mode='closed')
        pieces_op, _ = _fullplate_piece_specs(kit_dir, helm_mode='open')
        ref_t = _fit_panel_image(SETA_PLATE / 'p01-setA-front.png', tmp / 'ref_seta.png', w, h)
        base_t = _fit_panel_image(BASE_PLATE, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
        render_aligned_raw_donor_kit_views('fullplate', samples=samples, width=w, height=h,
                                           views=[('raw_pbr', 0.0, tmp / 'raw_donor_pbr.png')])
        render_aligned_raw_donor_kit_views('fullplate', clay_mode=True, samples=samples, width=w, height=h,
                                           views=[('raw_clay', 0.0, tmp / 'raw_donor_clay.png')])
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
            [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 29 Baseline', base_t), ('New v2 Closed Front', tmp / 'v2_front.png'), ('New v2 Closed Left', tmp / 'v2_left.png'), ('New v2 Closed Back', tmp / 'v2_back.png')],
            [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'v2_clay.png'), ('Open Armet Front', tmp / 'open_front.png'), ('Open Armet 1:1 Face', tmp / 'open_cu.png'), ('M000-F000 Closed', tmp / 'b_M000-F000.png'), ('M100-F100 Open', tmp / 'b_M100-F100.png')],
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
