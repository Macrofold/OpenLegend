#!/usr/bin/env python3
"""Production UE 5.8 Wayfarer Wardrobe (`g01`-`g05`) built from approved `ue5-v1` & `v2` tailored sources.

Invariants (`SK_HumanMale_Body_LOD0.fbx` 203.38 cm native rest space, 8-influence UE5 skinning,
`use_tspace=True`, contiguous distortion-free UVs, Mutable Clip Proxies, USD+FBX ChaosCloth `g05`):
  - `g01` (`SK_g01_LinenTunic`): intact `ue5-v1/gate2/g01_linen_tunic` (folded cuffs, mitered side vents, 3D collar,
    open keyhole V-slit, antique brass open-bore eyelets, and waxed leather over/under X-laces) + untouched 2K maps.
  - `g02` (`SK_g02_ScoutVest`): intact `ue5-v1/gate2/g02_scout_vest` (3D 45-deg diamond quilting pillows in bare clay,
    topological rolled walnut leather bindings, brass side buckles, and leather laces/straps) + untouched 2K maps.
  - `g03` (`SK_g03_Trousers`): intact `v2/g03` (`untucked` + `tucked` topology-shared morph) + native flat-panel UVs
    and authentic dark walnut-charcoal herringbone twill (healed of square dashed knee boxes).
  - `g04` (`SK_g04_ScoutBoots`): sleek `v2/g04` riding boots (`compress_calf_boot: 1.0`, zero clown-shoe toe bloat,
    zero flat color-wipe) preserving burnished chestnut-mahogany leather, stitched seams, welt, and brass ankle buckle.
  - `g05` (`SK_g05_CloakSim` / `SK_g05_CloakRender`): intact `v2/g05` mantle, lowered hood, and brass ring-pin clasp
    with native 5-island `0.936`-fill UVs, forest-green brushed wool maps, and smooth `over_plate` drape.
  - Also exports `Anim_RelaxedStand_SetA.fbx` (`21°` lowered arms from `pose-rig-calibration.json`) for 1:1 Set-A poses.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
for _p in (str(ART_DIR.parent), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import garment_bake, garment_body, ue5_donor_upgrade as du, ue5_wardrobe_core as wc, ue5_wardrobe_templates as wt, ue5_wayfarer_maps as wm  # noqa: E402


def _outward_shell_copy(src_obj, cx: float, cy: float, max_abs_x: float | None = None):
    """Copy `src_obj` keeping ONLY radially outward-facing triangles (prevents inner lip/tube backfaces pulling outer cloth in!)."""
    cp = src_obj.copy(); cp.data = src_obj.data.copy(); bpy.context.collection.objects.link(cp)
    bm = bmesh.new(); bm.from_mesh(cp.data); bm.normal_update()
    drop = []
    for f in bm.faces:
        fc = f.calc_center_median()
        rad = Vector((fc.x - cx, fc.y - cy, 0.25 * max(fc.z - 1.55, 0.0)))
        if (max_abs_x is not None and abs(fc.x - cx) > max_abs_x) or (rad.length > 1e-4 and float(f.normal.dot(rad.normalized())) < 0.12):
            drop.append(f)
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.to_mesh(cp.data); cp.data.update()
    bm.free()
    return cp


def build_g01_and_g02(body_fbx: Path, out_dir: Path) -> dict:
    """Build `SK_g01_LinenTunic` & `SK_g02_ScoutVest` directly from intact `ue5-v1` Gate 1/2 masters."""
    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {}

    maps_1 = wm.copy_untouched_gate1_maps(wm.UE5_V1_GATE1 / 'g01_linen_tunic', 'g01_linen_tunic', tex_dir, 'g01', dye_mode='none')
    maps_2 = wm.copy_untouched_gate1_maps(wm.UE5_V1_GATE1 / 'g02_scout_vest', 'g02_scout_vest', tex_dir, 'g02', dye_mode='g02_wool_only')
    brass_maps = {
        'baseColor': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_BaseColor.png'),
        'orm': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_ORM.png'),
    }

    # 1) SK_g01_LinenTunic
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, compression_weights={'compress_under_briefs': 1.0},
    )
    objs_1 = wm.load_blend_objs(wm.UE5_V1_GATE2 / 'g01_linen_tunic' / 'g01_linen_tunic-fit.blend', ('g01_linen_tunic', 'g01_linen_tunic_hardware'))
    g01, hw_1 = objs_1['g01_linen_tunic'], objs_1['g01_linen_tunic_hardware']
    g01.name = 'SK_g01_LinenTunic'
    # Smoothly settle anterior axilla/inner-bicep ease (`|X| ~ ua..ua+8.5 cm`, `Y < ua.y`) toward `b_posed + 2.5 mm`
    # so lowering arms `21°` into Set-A relaxed stance never bunches two cream fold triangles out through `g02`!
    ua_l0 = jpos['upperarm_l']; sp_x0, pel_z0 = float(jpos['pelvis'].x), float(jpos['pelvis'].z); ua_sp0 = abs(float(ua_l0.x) - sp_x0)
    bvh_b0 = BVHTree.FromPolygons([v.co[:] for v in b_posed.data.vertices], [list(p.vertices) for p in b_posed.data.polygons])
    for v_ax in g01.data.vertices:
        ax_d = abs(v_ax.co.x - sp_x0)
        if (ua_sp0 - 0.025) < ax_d < (ua_sp0 + 0.095) and v_ax.co.y < float(ua_l0.y) + 0.015 and (float(ua_l0.z) - 0.22) < v_ax.co.z < (float(ua_l0.z) + 0.02):
            wx_a = math.sin(math.pi * min(max((ax_d - (ua_sp0 - 0.025)) / 0.120, 0.0), 1.0))
            wz_a = math.sin(math.pi * min(max((v_ax.co.z - (float(ua_l0.z) - 0.22)) / 0.240, 0.0), 1.0))
            loc_a, nrm_a, _, _ = bvh_b0.find_nearest(v_ax.co[:])
            if loc_a is not None and nrm_a is not None:
                v_ax.co = v_ax.co.lerp(loc_a + nrm_a * 0.0028, 0.72 * wx_a * wz_a)
        elif v_ax.co.z < pel_z0 + 0.055 and ax_d < 0.24:
            wh_s = min(max((pel_z0 + 0.055 - v_ax.co.z) / 0.12, 0.0), 1.0)
            v_ax.co.z -= 0.040 * wh_s
    g01.data.update()
    du.clear_mesh_outside_surface(g01, b_posed, min_clearance_m=0.0058, max_search_m=0.050, smooth_iters=4)

    m_lin, m_brs, m_lth = wm.fresh_mat('MI_g01_Linen'), wm.fresh_mat('MI_Wayfarer_Brass'), wm.fresh_mat('MI_g02_LeatherTrim')
    wm.wire_cycles_preview_mat(m_lin, maps_1)
    wm.wire_cycles_preview_mat(m_brs, brass_maps, metallic_override=0.92)
    wm.wire_cycles_preview_mat(m_lth, maps_2, rough_scale=0.85)
    g01.data.materials.clear()
    for m in (m_lin, m_brs, m_lth):
        g01.data.materials.append(m)
    for p in g01.data.polygons:
        p.material_index, p.use_smooth = 0, True

    # Separate `hw_1` into Slot 1 (antique brass eyelets) and Slot 2 (waxed leather cord mapped to walnut strip)
    hw_mat_names = [m.name.lower() if m else '' for m in hw_1.data.materials]
    wm.pack_hw_uvs_into_box(hw_1, (0.14, 0.82, 0.86, 0.93))
    poly_slots_hw1 = [
        2 if ('leather' in hw_mat_names[min(p.material_index, len(hw_mat_names) - 1)] or 'cord' in hw_mat_names[min(p.material_index, len(hw_mat_names) - 1)]) else 1
        for p in hw_1.data.polygons
    ]
    hw_1.data.materials.clear()
    for m in (m_lin, m_brs, m_lth):
        hw_1.data.materials.append(m)
    for p, si in zip(hw_1.data.polygons, poly_slots_hw1):
        p.material_index, p.use_smooth = si, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_1.select_set(True); g01.select_set(True); bpy.context.view_layer.objects.active = g01
    bpy.ops.object.join()

    uv_1 = garment_bake.check_contiguous_uv_charts(g01, per_material_slot=True, max_islands_by_slot={0: 12, 1: 32, 2: 32}, min_fill_by_slot={0: 0.45, 1: 0.0, 2: 0.0})
    wc.skin_ue5_garment(g01, b_posed, rig, jpos, mode='sleeved_torso', smooth_iters=6)
    # Keep torso chest/back across the entire `g02` vest shoulder/armhole overlap (`|X| < ua_span1 + 0.010`) strictly
    # bound to spine/clavicle in 100% lockstep with `g02` (`sleeveless_torso`) so 21° arm-lowering never pokes `g01`!
    ua_span1 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    arm_ids1 = {vg.index for vg in g01.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
    vg_sp5_1 = g01.vertex_groups.get('spine_05') or g01.vertex_groups.new(name='spine_05')
    sp_x1, sp_y1, nk_z1, pel_z1 = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    for v_lk in g01.data.vertices:
        ax_x = abs(v_lk.co.x - sp_x1)
        if ax_x < ua_span1 - 0.006:
            keep_arm_f = min(max((ax_x - (ua_span1 - 0.022)) / 0.016, 0.0), 1.0)
            w_pairs = []
            for g in v_lk.groups:
                wn = g.weight * keep_arm_f if g.group in arm_ids1 else g.weight
                if wn > 1e-5:
                    w_pairs.append((g.group, wn))
            tot_w = sum(w for _, w in w_pairs)
            for g in list(v_lk.groups):
                g01.vertex_groups[g.group].remove([v_lk.index])
            if tot_w > 1e-5:
                for gi, wn in w_pairs:
                    g01.vertex_groups[gi].add([v_lk.index], wn / tot_w, 'REPLACE')
            else:
                vg_sp5_1.add([v_lk.index], 1.0, 'REPLACE')
    m_1 = wc.transfer_multibuild_morphs_from_body(
        g01, b_master, clearance_m=0.0075, compression_weights={'compress_waist_belt': 0.5, 'compress_under_briefs': 1.0},
    )
    # Keep lower tunic hem (`z < pel_z1 + 0.06`) draping straight down on heavy F100 builds so zero belly slit appears!
    for bn1 in ('M000_F100', 'M050_F100', 'M100_F100'):
        kb1 = g01.data.shape_keys.key_blocks.get(bn1)
        if kb1 is not None:
            for iv1, v1_b in enumerate(g01.data.vertices):
                if v1_b.co.z < pel_z1 + 0.06:
                    kb1.data[iv1].co.z = min(kb1.data[iv1].co.z, v1_b.co.z - 0.012)
    sk_tb1 = g01.shape_key_add(name='tucked_under_bracers', from_mix=False)
    for iv1, v1 in enumerate(g01.data.vertices):
        p1 = v1.co.copy(); sd1 = 'l' if p1.x >= sp_x1 else 'r'; la1, ha1 = jpos[f'lowerarm_{sd1}'], jpos[f'hand_{sd1}']
        ax1 = ha1 - la1; sl1 = max(float(ax1.length), 1e-4); u1 = float((p1 - la1).dot(ax1) / (sl1 * sl1))
        if 0.04 < u1 < 1.25:
            c1 = la1 + ax1 * min(max(u1, 0.0), 1.0); r1 = p1 - c1
            if 0.014 < r1.length < 0.130:
                wt1 = min(max((u1 - 0.04) / 0.16, 0.0), 1.0)
                p1 = c1 + r1.normalized() * (r1.length * (1.0 - wt1) + min(r1.length, 0.014 + 0.004 * (1.0 - min(u1, 1.0))) * wt1)
        sk_tb1.data[iv1].co = p1
    m_1.append('tucked_under_bracers')

    # `over_plate` morph on `g01`: tucks upper-arm/elbow linen (`u_la <= 0.18`, seamlessly handing off to `tucked_under_bracers`
    # on the forearm so `over_plate=1 + tucked_under_bracers=1` NEVER double-tucks or inverts wrists!) + tucks lower torso skirt!
    bvh_bp1 = BVHTree.FromPolygons([v.co[:] for v in b_posed.data.vertices], [list(p.vertices) for p in b_posed.data.polygons])
    sk_op1 = g01.shape_key_add(name='over_plate', from_mix=False)
    for iv1, v1 in enumerate(g01.data.vertices):
        p0_1 = v1.co.copy()
        p1 = p0_1.copy()
        ax_x1 = abs(p0_1.x - sp_x1)
        if ax_x1 > ua_span1 + 0.012:
            sd_p = 'l' if p0_1.x >= sp_x1 else 'r'
            ua_p, la_p, ha_p = jpos[f'upperarm_{sd_p}'], jpos[f'lowerarm_{sd_p}'], jpos[f'hand_{sd_p}']
            s2_v = ha_p - la_p
            u_la = float((p0_1 - la_p).dot(s2_v) / max(s2_v.length_squared, 1e-6))
            w_fore = 1.0 - min(max((u_la - 0.02) / 0.14, 0.0), 1.0)
            ws_p = min(max((ax_x1 - (ua_span1 + 0.012)) / 0.030, 0.0), 1.0) * w_fore
            if ws_p > 1e-4:
                s1_v = la_p - ua_p; t1 = min(max(float((p0_1 - ua_p).dot(s1_v) / max(s1_v.length_squared, 1e-6)), 0.0), 1.0); c_ua = ua_p + s1_v * t1
                t2 = min(max(u_la, 0.0), 1.0); c_la = la_p + s2_v * t2
                c_arm = c_ua if (p0_1 - c_ua).length <= (p0_1 - c_la).length else c_la
                r_arm = p0_1 - c_arm
                if r_arm.length > 0.014:
                    p1 = p0_1.lerp(c_arm + r_arm.normalized() * 0.014, ws_p)
        elif p0_1.z < nk_z1 - 0.095:
            wk_p = min(max((nk_z1 - 0.095 - p0_1.z) / 0.055, 0.0), 1.0)
            if p0_1.z < pel_z1 + 0.105:
                w_hem = min(max((pel_z1 + 0.105 - p0_1.z) / 0.125, 0.0), 1.0)
                p1.z = p0_1.z * (1.0 - w_hem) + max(p0_1.z, pel_z1 + 0.088) * w_hem
            rad_w = Vector((p0_1.x - sp_x1, p0_1.y - sp_y1, 0.0))
            if rad_w.length > 0.025:
                loc_w = bvh_bp1.find_nearest(Vector((p0_1.x, p0_1.y, p1.z))[:])[0]
                if loc_w is not None:
                    r_loc = Vector((loc_w.x - sp_x1, loc_w.y - sp_y1, 0.0))
                    r_cap_w = max(0.030, min(r_loc.length, 0.062) - 0.012)
                    rn_w = rad_w.normalized()
                    p1.x = p0_1.x * (1.0 - wk_p) + (sp_x1 + rn_w.x * r_cap_w) * wk_p
                    p1.y = p0_1.y * (1.0 - wk_p) + (sp_y1 + rn_w.y * min(r_loc.length - 0.012, 0.058)) * wk_p
        sk_op1.data[iv1].co = p1
    m_1.append('over_plate')

    # Keep chest skin intact behind open keyhole V-slit in `SM_g01_ClipProxy`
    g01_cp = g01.copy(); g01_cp.data = g01.data.copy(); bpy.context.collection.objects.link(g01_cp)
    bm_cp1 = bmesh.new(); bm_cp1.from_mesh(g01_cp.data)
    kh_f = [f for f in bm_cp1.faces if f.calc_center_median().z > nk_z1 - 0.22 and f.calc_center_median().y < sp_y1 and abs(f.calc_center_median().x - sp_x1) < 0.095]
    if kh_f:
        bmesh.ops.delete(bm_cp1, geom=kh_f, context='FACES')
        if (lv := [v for v in bm_cp1.verts if not v.link_faces]):
            bmesh.ops.delete(bm_cp1, geom=lv, context='VERTS')
    bm_cp1.to_mesh(g01_cp.data); bm_cp1.free(); g01_cp.data.update()
    cp_1 = garment_body.build_mutable_clip_proxy(g01_cp, b_posed, rim_inset_m=0.056, name='SM_g01_ClipProxy')
    bpy.data.objects.remove(g01_cp, do_unlink=True)
    wc.export_ue5_static_fbx(cp_1, out_dir / 'SM_g01_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g01], rig, out_dir / 'SK_g01_LinenTunic.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g01_linen_tunic.blend'))
    receipt['g01'] = {
        'tris': wm.tri_count(g01), 'materialSlots': [m.name for m in g01.data.materials],
        'morphs': m_1, 'uvAudit': uv_1, 'maps': maps_1,
        'fbx': (out_dir / 'SK_g01_LinenTunic.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g01_ClipProxy.fbx').as_posix(),
    }

    # 2) SK_g02_ScoutVest (topological UV split: Slot 0 QuiltedWool `V<=0.75`, Slot 1 LeatherTrim `V>0.75` + laces/straps, Slot 2 Brass)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0, 'compress_under_briefs': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',))['SK_g01_LinenTunic']
    objs_2 = wm.load_blend_objs(wm.UE5_V1_GATE2 / 'g02_scout_vest' / 'g02_scout_vest-fit.blend', ('g02_scout_vest', 'g02_scout_vest_hardware'))
    g02, hw_2 = objs_2['g02_scout_vest'], objs_2['g02_scout_vest_hardware']
    g02.name = 'SK_g02_ScoutVest'

    # Clear vest cleanly over `SK_g01_LinenTunic` with `smooth_iters=0` so 100% of 3D 45° quilting relief stays razor-sharp in bare clay!
    g01_out = _outward_shell_copy(host_g01, float(jpos['pelvis'].x), float(jpos['spine_03'].y), max_abs_x=0.220)
    du.clear_mesh_outside_surface(g02, g01_out, min_clearance_m=0.0065, max_search_m=0.055, smooth_iters=0)
    bpy.data.objects.remove(g01_out, do_unlink=True)
    # Also clear `g02` front armholes over `21°`-lowered `SK_g01_LinenTunic` (`|X| <= 0.212 m`) with `smooth_iters=0`!
    g01_p21 = host_g01.copy(); g01_p21.data = host_g01.data.copy(); bpy.context.collection.objects.link(g01_p21)
    g01_p21.parent = rig; g01_p21.matrix_parent_inverse = rig.matrix_world.inverted()
    g01_p21.modifiers.new('Arm21', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    mw_inv2 = rig.matrix_world.inverted()
    for bn2, dy2 in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        pb2 = rig.pose.bones.get(bn2)
        if pb2 is not None:
            rw2 = rig.matrix_world @ pb2.bone.matrix_local
            pb2.matrix = mw_inv2 @ (wm.Matrix.Translation(rw2.translation) @ (wm.Matrix.Rotation(math.radians(dy2), 3, 'Y') @ rw2.to_3x3()).to_4x4())
    bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
    ev21 = g01_p21.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me21 = bpy.data.meshes.new_from_object(ev21); me21.transform(g01_p21.matrix_world)
    o21 = bpy.data.objects.new('_g01_posed21', me21); bpy.context.collection.objects.link(o21)
    o21_out = _outward_shell_copy(o21, float(jpos['pelvis'].x), float(jpos['spine_03'].y), max_abs_x=0.212)
    du.clear_mesh_outside_surface(g02, o21_out, min_clearance_m=0.0050, max_search_m=0.040, smooth_iters=0, z_bounds=(1.40, 1.72))
    for pb2 in rig.pose.bones:
        pb2.matrix_basis.identity()
    bpy.context.view_layer.update()
    for tmp_o in (g01_p21, o21, o21_out):
        bpy.data.objects.remove(tmp_o, do_unlink=True)

    m_wool, m_trim, m_brs2 = wm.fresh_mat('MI_g02_QuiltedWool'), wm.fresh_mat('MI_g02_LeatherTrim'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_wool, maps_2)
    wm.wire_cycles_preview_mat(m_trim, maps_2, rough_scale=0.85)
    wm.wire_cycles_preview_mat(m_brs2, brass_maps, metallic_override=0.92)
    g02.data.materials.clear()
    for m in (m_wool, m_trim, m_brs2):
        g02.data.materials.append(m)
    uvd_2 = g02.data.uv_layers['UVMap'].data
    for p in g02.data.polygons:
        mean_v = sum(float(uvd_2[li].uv.y) for li in p.loop_indices) / float(len(p.loop_indices))
        p.material_index = 1 if mean_v > 0.75 else 0
        p.use_smooth = True

    hw2_names = [m.name.lower() if m else '' for m in hw_2.data.materials]
    wm.pack_hw_uvs_into_box(hw_2, (0.14, 0.82, 0.86, 0.93))
    poly_slots_hw2 = [1 if 'leather' in hw2_names[min(p.material_index, len(hw2_names) - 1)] else 2 for p in hw_2.data.polygons]
    hw_2.data.materials.clear()
    for m in (m_wool, m_trim, m_brs2):
        hw_2.data.materials.append(m)
    for p, si in zip(hw_2.data.polygons, poly_slots_hw2):
        p.material_index, p.use_smooth = si, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_2.select_set(True); g02.select_set(True); bpy.context.view_layer.objects.active = g02
    bpy.ops.object.join()

    # Post-join front/back Y-raycast clearance over `SK_g01_LinenTunic` (`|X| <= 0.205 m`) so `0` cream linen triangles
    # ever peek inside `g02`'s front upper-pectoral armholes (`x=0.15..0.19, z=1.54..1.62`)!
    bvh_g1_y = BVHTree.FromPolygons([v.co[:] for v in host_g01.data.vertices], [list(p.vertices) for p in host_g01.data.polygons])
    sp_x2, sp_y2, sp_z2 = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['spine_03'].z)
    dy_2 = [0.0] * len(g02.data.vertices)
    for vi2, v2 in enumerate(g02.data.vertices):
        p2 = v2.co
        if p2.z > sp_z2 + 0.12 and abs(p2.x - sp_x2) < 0.210:
            if p2.y < sp_y2:
                h_f = bvh_g1_y.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if h_f is not None and h_f.y < p2.y + 0.009 and (p2.y - h_f.y) < 0.042:
                    dy_2[vi2] = (float(h_f.y) - 0.0105) - float(p2.y)
            else:
                h_b = bvh_g1_y.ray_cast(Vector((p2.x, 0.60, p2.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if h_b is not None and h_b.y > p2.y - 0.007 and (h_b.y - p2.y) < 0.040:
                    dy_2[vi2] = (float(h_b.y) + 0.0075) - float(p2.y)
    adj2: list[list[int]] = [[] for _ in range(len(g02.data.vertices))]
    for e2 in g02.data.edges:
        adj2[e2.vertices[0]].append(e2.vertices[1]); adj2[e2.vertices[1]].append(e2.vertices[0])
    for _ in range(5):
        dy_2 = [dy_2[i] if not adj2[i] else 0.55 * dy_2[i] + 0.45 * (sum(dy_2[j] for j in adj2[i]) / float(len(adj2[i]))) for i in range(len(dy_2))]
    for vi2, d2_y in enumerate(dy_2):
        if abs(d2_y) > 1e-5:
            g02.data.vertices[vi2].co.y += d2_y
    g02.data.update()

    uv_2 = garment_bake.check_contiguous_uv_charts(g02, per_material_slot=True, max_islands_by_slot={0: 12, 1: 40, 2: 40}, min_fill_by_slot={0: 0.35, 1: 0.0, 2: 0.0})
    slot_cnt_2 = {i: sum(1 for p in g02.data.polygons if p.material_index == i) for i in range(len(g02.data.materials))}
    wc.skin_ue5_garment(g02, b_posed, rig, jpos, mode='sleeveless_torso', smooth_iters=5)
    arm_leak = sum(g.weight for v in g02.data.vertices for g in v.groups if g02.vertex_groups[g.group].name.lower().startswith(('upperarm', 'lowerarm', 'hand')))
    wc.transfer_multibuild_morphs_from_body(host_g01, b_master, clearance_m=0.0045, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    m_2 = wc.transfer_multibuild_morphs_from_body(g02, b_master, clearance_m=0.0085, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5})
    wm.clear_morphs_host(g02, host_g01, min_clr=0.0110)
    g02_cp = g02.copy(); g02_cp.data = g02.data.copy(); bpy.context.collection.objects.link(g02_cp)
    bm_cp2 = bmesh.new(); bm_cp2.from_mesh(g02_cp.data)
    nk_z2, sp_y2, sp_x2 = float(jpos['neck_01'].z), float(jpos['spine_03'].y), float(jpos['pelvis'].x)
    kh_f2 = [f for f in bm_cp2.faces if f.calc_center_median().z > nk_z2 - 0.225 and f.calc_center_median().y < sp_y2 and abs(f.calc_center_median().x - sp_x2) < 0.065]
    if kh_f2:
        bmesh.ops.delete(bm_cp2, geom=kh_f2, context='FACES')
        if (lv2 := [v for v in bm_cp2.verts if not v.link_faces]): bmesh.ops.delete(bm_cp2, geom=lv2, context='VERTS')
    bm_cp2.to_mesh(g02_cp.data); bm_cp2.free(); g02_cp.data.update()
    cp_2 = garment_body.build_mutable_clip_proxy(g02_cp, host_g01, rim_inset_m=0.028, name='SM_g02_ClipProxy')
    bpy.data.objects.remove(g02_cp, do_unlink=True)
    wc.export_ue5_static_fbx(cp_2, out_dir / 'SM_g02_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g02], rig, out_dir / 'SK_g02_ScoutVest.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g02_scout_vest.blend'))
    receipt['g02'] = {
        'tris': wm.tri_count(g02), 'materialSlots': [m.name for m in g02.data.materials],
        'slotPolyCounts': slot_cnt_2, 'armWeightLeak': round(float(arm_leak), 6),
        'morphs': m_2, 'uvAudit': uv_2, 'maps': maps_2,
        'fbx': (out_dir / 'SK_g02_ScoutVest.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g02_ClipProxy.fbx').as_posix(),
    }
    return receipt


def build_g03_g04_g05(body_fbx: Path, out_dir: Path) -> dict:
    """Build `SK_g03_Trousers`, `SK_g04_ScoutBoots`, `SK_g05_Cloak*`, and `Anim_RelaxedStand_SetA.fbx`."""
    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {}
    brass_maps = {
        'baseColor': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_BaseColor.png'),
        'orm': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_ORM.png'),
    }

    # 3) SK_g04_ScoutBoots FIRST (so `g03` tucks inside the exact sleek `g04` boot cuff!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_4, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    objs_4 = wm.load_blend_objs(wm.V2_WORK / 'g04' / 'g04-tailored.blend', ('g04_boots_shaft', 'g04_boots_soles', 'g04_hardware'))
    min_z4 = min(v.co.z for o in objs_4.values() for v in o.data.vertices)
    for o in objs_4.values():
        for v in o.data.vertices:
            v.co.z = max(0.0, v.co.z - min_z4)
        o.data.update()
    g04, soles, hw_4 = objs_4['g04_boots_shaft'], objs_4['g04_boots_soles'], objs_4['g04_hardware']
    wm.subdivide_once_preserve_uvs(g04)
    wm.subdivide_once_preserve_uvs(soles)
    z_top4 = max(v.co.z for v in g04.data.vertices)
    # Sleek Set-A boot silhouette: clear ONLY the top 5.5 cm unmasked calf cuff (`2.5 mm`), NEVER ballooning the toe box!
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0025, max_search_m=0.042, smooth_iters=1, z_bounds=(z_top4 - 0.055, z_top4 + 0.02))
    bpy.ops.object.select_all(action='DESELECT')
    soles.select_set(True); g04.select_set(True); bpy.context.view_layer.objects.active = g04
    bpy.ops.object.join()
    g04.name = 'SK_g04_ScoutBoots'
    maps_4 = wm.export_v2_native_maps(
        g04, 'g04', tex_dir, 'g04_Leather', ao_floor=0.72, rough_base=0.48, dye_r=0.0,
        lift_g04_mahogany=True, macro_name='g04', macro_crop=(0.06, 0.08, 0.58),
    )

    m_boot, m_brs4 = wm.fresh_mat('MI_g04_BootLeather'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_boot, maps_4)
    wm.wire_cycles_preview_mat(m_brs4, brass_maps, metallic_override=0.92)
    g04.data.materials.clear()
    g04.data.materials.append(m_boot); g04.data.materials.append(m_brs4)
    for p in g04.data.polygons:
        p.material_index, p.use_smooth = 0, True
    wm.pack_hw_uvs_into_box(hw_4, (0.15, 0.15, 0.85, 0.85))
    hw_4.data.materials.clear()
    hw_4.data.materials.append(m_boot); hw_4.data.materials.append(m_brs4)
    for p in hw_4.data.polygons:
        p.material_index, p.use_smooth = 1, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_4.select_set(True); g04.select_set(True); bpy.context.view_layer.objects.active = g04
    bpy.ops.object.join()

    uv_4 = garment_bake.check_contiguous_uv_charts(g04, per_material_slot=True, max_islands_by_slot={0: 44, 1: 24}, min_fill_by_slot={0: 0.55, 1: 0.0}, mirrored_slots={0})
    wc.skin_ue5_garment(g04, b_posed_4, rig, jpos, mode='boots_pair', smooth_iters=2)
    m_4 = wc.transfer_multibuild_morphs_from_body(g04, b_master, clearance_m=0.0035, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    cp_4 = garment_body.build_mutable_clip_proxy(g04, b_posed_4, rim_inset_m=0.038, name='SM_g04_ClipProxy')
    wc.export_ue5_static_fbx(cp_4, out_dir / 'SM_g04_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g04], rig, out_dir / 'SK_g04_ScoutBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g04_scout_boots.blend'))
    receipt['g04'] = {
        'tris': wm.tri_count(g04), 'materialSlots': [m.name for m in g04.data.materials],
        'morphs': m_4, 'uvAudit': uv_4, 'maps': maps_4,
        'fbx': (out_dir / 'SK_g04_ScoutBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g04_ClipProxy.fbx').as_posix(),
    }

    # 4) SK_g03_Trousers (`untucked` Basis + topology-matched `tucked_in_boots` morph + clean dark herringbone twill!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_3, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.8})
    objs_3 = wm.load_blend_objs(wm.V2_WORK / 'g03' / 'g03-tailored.blend', ('g03_trousers_untucked', 'g03_trousers_tucked'))
    g03, g03_tk = objs_3['g03_trousers_untucked'], objs_3['g03_trousers_tucked']
    wm.subdivide_once_preserve_uvs(g03)
    wm.subdivide_once_preserve_uvs(g03_tk)
    wm.consolidate_lip_uv_islands(g03)
    g03.name = 'SK_g03_Trousers'
    sp_x3, sp_y3, pel_z3 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    # Tuck upper waistband slightly inward (-5 mm) so it nests cleanly inside `SK_g01_LinenTunic` lower skirt
    for v3 in g03.data.vertices:
        if v3.co.z > pel_z3 - 0.08:
            w_w = min(max((v3.co.z - (pel_z3 - 0.08)) / 0.12, 0.0), 1.0)
            rad3 = Vector((v3.co.x - sp_x3, v3.co.y - sp_y3, 0.0))
            if rad3.length > 0.03:
                v3.co -= rad3.normalized() * (0.0055 * w_w)
    g03.data.update()
    du.clear_mesh_outside_surface(g03, b_posed_3, min_clearance_m=0.0035, max_search_m=0.045, smooth_iters=2)
    maps_3 = wm.export_v2_native_maps(
        g03, 'g03', tex_dir, 'g03_Twill', ao_floor=0.68, rough_base=0.86, dye_r=0.0,
        heal_g03_boxes=True, macro_name='g03', macro_crop=(0.05, 0.08, 0.68),
    )

    host_g04 = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',))['SK_g04_ScoutBoots']
    z_cuff = max(v.co.z for v in host_g04.data.vertices)
    bvh_b4_l = BVHTree.FromPolygons([v.co[:] for v in host_g04.data.vertices], [list(p.vertices) for p in host_g04.data.polygons if p.center.x >= sp_x3])
    bvh_b4_r = BVHTree.FromPolygons([v.co[:] for v in host_g04.data.vertices], [list(p.vertices) for p in host_g04.data.polygons if p.center.x < sp_x3])
    g03.shape_key_add(name='Basis', from_mix=False)
    sk_tk3 = g03.shape_key_add(name='tucked_in_boots', from_mix=False)
    for iv, v3 in enumerate(g03.data.vertices):
        # Keep upper thigh & knee (`z > z_cuff + 0.09`) 100% untouched by `tucked_in_boots` (0 anterior thigh pokes!)
        if v3.co.z >= z_cuff + 0.090:
            sk_tk3.data[iv].co = v3.co.copy()
            continue
        w_tk3 = min(max((z_cuff + 0.090 - v3.co.z) / 0.065, 0.0), 1.0)
        pt_raw = g03_tk.data.vertices[iv].co.copy() if len(g03_tk.data.vertices) == len(g03.data.vertices) else v3.co.copy()
        pt = v3.co.lerp(pt_raw, w_tk3)
        if pt.z < z_cuff + 0.030:
            ctr = wt._leg_axis_point(pt.z, jpos, 'l' if pt.x >= sp_x3 else 'r')
            rad = Vector((pt.x - ctr.x, pt.y - ctr.y, 0.0))
            if rad.length > 0.020:
                rdir = rad.normalized()
                hit = (bvh_b4_l if pt.x >= sp_x3 else bvh_b4_r).ray_cast(ctr + rdir * 0.16, -rdir, 0.16)[0]
                if hit is not None:
                    r_lim = max(0.024, float((hit - ctr).dot(rdir)) - 0.012)
                    if rad.length > r_lim:
                        pt.x, pt.y = ctr.x + rdir.x * r_lim, ctr.y + rdir.y * r_lim
        sk_tk3.data[iv].co = pt
    bpy.data.objects.remove(g03_tk, do_unlink=True)
    bpy.data.objects.remove(host_g04, do_unlink=True)

    m_tw = wm.fresh_mat('MI_g03_Twill')
    wm.wire_cycles_preview_mat(m_tw, maps_3)
    g03.data.materials.clear()
    g03.data.materials.append(m_tw)
    for p in g03.data.polygons:
        p.material_index, p.use_smooth = 0, True
    uv_3 = garment_bake.check_contiguous_uv_charts(g03, max_islands=24, min_fill=0.70)
    wc.skin_ue5_garment(g03, b_posed_3, rig, jpos, mode='legs_pair', smooth_iters=8)
    wc.transfer_multibuild_morphs_from_body(g03, b_master, clearance_m=0.0045, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.8})
    cp_3 = garment_body.build_mutable_clip_proxy(g03, b_posed_3, rim_inset_m=0.008, name='SM_g03_ClipProxy')
    wc.export_ue5_static_fbx(cp_3, out_dir / 'SM_g03_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g03], rig, out_dir / 'SK_g03_Trousers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g03_trousers.blend'))
    receipt['g03'] = {
        'tris': wm.tri_count(g03), 'materialSlots': [m.name for m in g03.data.materials],
        'morphs': [kb.name for kb in g03.data.shape_keys.key_blocks if kb.name != 'Basis'],
        'uvAudit': uv_3, 'maps': maps_3, 'fbx': (out_dir / 'SK_g03_Trousers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g03_ClipProxy.fbx').as_posix(),
    }

    # 5) SK_g05_CloakSim & SK_g05_CloakRender (intact `v2/g05` 5-island 0.936-fill UVs, 0 lettuce bridge, smooth `over_plate`)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_5, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',))['SK_g01_LinenTunic']
    host_g02 = wm.load_blend_objs(out_dir / 'g02_scout_vest.blend', ('SK_g02_ScoutVest',))['SK_g02_ScoutVest']
    # Pose a full-sleeve copy of `host_g01` into the `21°` `Anim_RelaxedStand_SetA` stance BEFORE trimming `host_g01`!
    sp_x5, sp_y5, neck_z5, pel_z5 = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    ua_x5 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    g01_p21_5 = host_g01.copy(); g01_p21_5.data = host_g01.data.copy(); bpy.context.collection.objects.link(g01_p21_5)
    g01_p21_5.parent = rig; g01_p21_5.matrix_parent_inverse = rig.matrix_world.inverted()
    g01_p21_5.modifiers.new('Arm21_5', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    mw_inv5 = rig.matrix_world.inverted()
    for bn5, dy5 in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        pb5 = rig.pose.bones.get(bn5)
        if pb5 is not None:
            rw5 = rig.matrix_world @ pb5.bone.matrix_local
            pb5.matrix = mw_inv5 @ (wm.Matrix.Translation(rw5.translation) @ (wm.Matrix.Rotation(math.radians(dy5), 3, 'Y') @ rw5.to_3x3()).to_4x4())
    bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
    ev21_5 = g01_p21_5.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me21_5 = bpy.data.meshes.new_from_object(ev21_5); me21_5.transform(g01_p21_5.matrix_world)
    o21_5 = bpy.data.objects.new('_g01_posed21_5', me21_5); bpy.context.collection.objects.link(o21_5)
    for pb5 in rig.pose.bones:
        pb5.matrix_basis.identity()
    bpy.context.view_layer.update()
    bpy.data.objects.remove(g01_p21_5, do_unlink=True)
    bm_t1 = bmesh.new(); bm_t1.from_mesh(host_g01.data)
    drop_sl = [f for f in bm_t1.faces if abs(f.calc_center_median().x - sp_x5) > ua_x5 + 0.035]
    if drop_sl and len(drop_sl) < len(bm_t1.faces):
        bmesh.ops.delete(bm_t1, geom=drop_sl, context='FACES')
        if (lv := [v for v in bm_t1.verts if not v.link_faces]):
            bmesh.ops.delete(bm_t1, geom=lv, context='VERTS')
    bm_t1.to_mesh(host_g01.data); bm_t1.free(); host_g01.data.update()

    objs_5 = wm.load_blend_objs(wm.V2_WORK / 'g05' / 'g05-tailored.blend', ('g05_mantle', 'g05_hardware'))
    mantle_raw, hw_5 = objs_5['g05_mantle'], objs_5['g05_hardware']
    bm_h5 = bmesh.new(); bm_h5.from_mesh(mantle_raw.data)
    hood_v = [v.index for comp in wm.vert_components(bm_h5) if 80 < len(comp) < 500 for v in comp]
    bm_h5.free()
    if hood_v:
        mantle_raw.vertex_groups.new(name='_g05_hood').add(hood_v, 1.0, 'REPLACE')

    ren_o = mantle_raw.copy(); ren_o.data = mantle_raw.data.copy()
    ren_o.name = 'SK_g05_HoodedCloak_Render'
    bpy.context.collection.objects.link(ren_o)
    wm.subdivide_once_preserve_uvs(ren_o)
    sim_o = mantle_raw
    sim_o.name = 'SK_g05_HoodedCloak_SimProxy'
    for p in sim_o.data.polygons:
        p.use_smooth = True

    g01_out5 = _outward_shell_copy(host_g01, sp_x5, sp_y5)
    g02_out5 = _outward_shell_copy(host_g02, sp_x5, sp_y5)
    bvh_g01_full = BVHTree.FromPolygons([v.co[:] for v in o21_5.data.vertices], [list(p.vertices) for p in o21_5.data.polygons])
    bvh_g02_full = BVHTree.FromPolygons([v.co[:] for v in host_g02.data.vertices], [list(p.vertices) for p in host_g02.data.polygons])
    for ck_o in (ren_o, sim_o):
        du.clear_mesh_outside_surface(ck_o, g01_out5, min_clearance_m=0.0120, max_search_m=0.065, smooth_iters=2)
        du.clear_mesh_outside_surface(ck_o, g02_out5, min_clearance_m=0.0115, max_search_m=0.065, smooth_iters=3)
        # Exact rear/shoulder `+Y` & `+X` envelope clearance over `g02` & `21°`-posed `g01` (`z >= pel_z5 + 0.28`)!
        sh_d = [Vector((0.0, 0.0, 0.0)) for _ in range(len(ck_o.data.vertices))]
        for vi5, vc5 in enumerate(ck_o.data.vertices):
            p5 = vc5.co
            if p5.z > pel_z5 + 0.28 and p5.y > sp_y5 - 0.02 and abs(p5.x - sp_x5) > 0.12:
                sgn5 = 1.0 if p5.x >= sp_x5 else -1.0
                best_y = None
                for dx_q in (0.0, -0.012 * sgn5, -0.024 * sgn5):
                    for bvh_h in (bvh_g02_full, bvh_g01_full):
                        hb5 = bvh_h.ray_cast(Vector((p5.x + dx_q, 0.65, p5.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                        if hb5 is not None and hb5.y > sp_y5:
                            best_y = float(hb5.y) if best_y is None else max(best_y, float(hb5.y))
                if best_y is not None and best_y + 0.012 > p5.y and (best_y - p5.y) < 0.065:
                    dy_n = (best_y + 0.013) - float(p5.y)
                    sh_d[vi5] = Vector((sgn5 * min(dy_n * 0.85, 0.022), dy_n, min(dy_n * 0.25, 0.005)))
        adj5: list[list[int]] = [[] for _ in range(len(ck_o.data.vertices))]
        for e5 in ck_o.data.edges:
            adj5[e5.vertices[0]].append(e5.vertices[1]); adj5[e5.vertices[1]].append(e5.vertices[0])
        for _ in range(10):
            sh_d = [sh_d[i] if not adj5[i] else sh_d[i].lerp(sum((sh_d[j] for j in adj5[i]), Vector()) / float(len(adj5[i])), 0.50) for i in range(len(sh_d))]
        for vi5, d5 in enumerate(sh_d):
            if d5.length > 1e-5:
                ck_o.data.vertices[vi5].co += d5
        ck_o.data.update()
    bpy.data.objects.remove(o21_5, do_unlink=True)
    bpy.data.objects.remove(g01_out5, do_unlink=True)
    bpy.data.objects.remove(g02_out5, do_unlink=True)

    maps_5 = wm.export_v2_native_maps(
        ren_o, 'g05', tex_dir, 'g05_CloakWool', ao_floor=0.76, rough_base=0.88, dye_r=0.92,
        macro_name='g05', macro_crop=(0.06, 0.06, 0.62),
    )
    m_cwool, m_brs5 = wm.fresh_mat('MI_g05_CloakWool'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_cwool, maps_5)
    wm.wire_cycles_preview_mat(m_brs5, brass_maps, metallic_override=0.92)
    sim_o.data.materials.clear(); sim_o.data.materials.append(m_cwool)
    ren_o.data.materials.clear(); ren_o.data.materials.append(m_cwool); ren_o.data.materials.append(m_brs5)
    for p in ren_o.data.polygons:
        p.material_index, p.use_smooth = 0, True

    # Seat brass ring-pin clasp cleanly at throat front of `ren_o`
    clasp_start = len(ren_o.data.vertices)
    bvh_r5 = BVHTree.FromPolygons([v.co[:] for v in ren_o.data.vertices], [list(p.vertices) for p in ren_o.data.polygons])
    h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64)
    h_ctr = h_pts.mean(axis=0)
    hit_cl = bvh_r5.ray_cast(Vector((sp_x5, -0.50, float(h_ctr[2]))), Vector((0.0, 1.0, 0.0)), 0.60)[0]
    if hit_cl is not None:
        dy_cl = (float(hit_cl.y) - 0.004) - float(h_pts[:, 1].max())
        for v in hw_5.data.vertices:
            v.co.y += dy_cl
        hw_5.data.update()
    wm.pack_hw_uvs_into_box(hw_5, (0.15, 0.15, 0.85, 0.85))
    hw_5.data.materials.clear(); hw_5.data.materials.append(m_cwool); hw_5.data.materials.append(m_brs5)
    for p in hw_5.data.polygons:
        p.material_index, p.use_smooth = 1, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_5.select_set(True); ren_o.select_set(True); bpy.context.view_layer.objects.active = ren_o
    bpy.ops.object.join()

    uv_5 = garment_bake.check_contiguous_uv_charts(ren_o, per_material_slot=True, max_islands_by_slot={0: 12, 1: 16}, min_fill_by_slot={0: 0.85, 1: 0.0})
    vgh_s = sim_o.vertex_groups.get('_g05_hood')
    sim_hood = {v.index for v in sim_o.data.vertices if vgh_s and any(g.group == vgh_s.index and g.weight > 0.3 for g in v.groups)}
    z_sim_lo, z_pin_cut = min(v.co.z for v in sim_o.data.vertices), float(jpos['upperarm_l'].z) - 0.065
    ca_s = sim_o.data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    pin_vs, free_vs = set(), set()
    for poly in sim_o.data.polygons:
        for li in poly.loop_indices:
            vi = sim_o.data.loops[li].vertex_index; vz = float(sim_o.data.vertices[vi].co.z)
            md = 0.0 if (vi in sim_hood or vz >= z_pin_cut) else min(max((z_pin_cut - vz) / max(z_pin_cut - z_sim_lo, 1e-4), 0.0), 1.0) * 0.88
            ca_s.data[li].color = (md, md, md, 1.0)
            (pin_vs if md < 0.02 else free_vs).add(vi)

    for ck_o in (sim_o, ren_o):
        if '_g05_hood' in ck_o.vertex_groups:
            ck_o.vertex_groups.remove(ck_o.vertex_groups['_g05_hood'])
        wc.skin_ue5_garment(ck_o, b_posed_5, rig, jpos, mode='cloak_cape', smooth_iters=14)
        # Keep upper shoulder yoke (`z >= upperarm.z - 0.04`, `|X| < ua_x5 + 0.045`) strictly on clavicle/spine in lockstep with `g02`!
        arm_ids5 = {vg.index for vg in ck_o.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
        vg_sp5_c = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
        z_sh_cut = float(jpos['upperarm_l'].z) - 0.040
        for vc5 in ck_o.data.vertices:
            if vc5.co.z >= z_sh_cut and abs(vc5.co.x - sp_x5) < ua_x5 + 0.045:
                wp5 = [(g.group, g.weight) for g in vc5.groups if g.group not in arm_ids5 and g.weight > 1e-5]
                tw5 = sum(w for _, w in wp5)
                for g in list(vc5.groups):
                    ck_o.vertex_groups[g.group].remove([vc5.index])
                if tw5 > 1e-5:
                    for gi, wn in wp5:
                        ck_o.vertex_groups[gi].add([vc5.index], wn / tw5, 'REPLACE')
                else:
                    vg_sp5_c.add([vc5.index], 1.0, 'REPLACE')
        if ck_o is ren_o and clasp_start < len(ck_o.data.vertices):
            vg_s5 = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
            for vi in range(clasp_start, len(ck_o.data.vertices)):
                for vg in ck_o.vertex_groups:
                    vg.remove([vi])
                vg_s5.add([vi], 1.0, 'REPLACE')

    wc.transfer_multibuild_morphs_from_body(sim_o, b_master, clearance_m=0.008)
    m_5 = wc.transfer_multibuild_morphs_from_body(ren_o, b_master, clearance_m=0.008)

    # Smooth spike-free `over_plate` morph (`32`-pass Laplacian smooth AFTER `+26 mm` clearance margin -> 0 jellyfish spikes!)
    base_kb = ren_o.data.shape_keys.key_blocks['Basis']
    kb_op = ren_o.shape_key_add(name='over_plate', from_mix=False)
    req_d = [Vector((0.0, 0.0, 0.0)) for _ in range(len(ren_o.data.vertices))]
    p01_bl = out_dir.parent / 'fullplate' / 'p01_torso_plate.blend'
    bvh_p01, p01_h = None, None
    if p01_bl.is_file():
        p01_h = wm.load_blend_objs(p01_bl, ('SK_p01_TorsoPlate',)).get('SK_p01_TorsoPlate')
        if p01_h is not None:
            sc_p = 0.01 if max(v.co.z for v in p01_h.data.vertices) > 5.0 else 1.0
            for vp in p01_h.data.vertices:
                vp.co *= sc_p
            p01_h.data.update()
            bvh_p01 = BVHTree.FromPolygons([v.co[:] for v in p01_h.data.vertices], [list(p.vertices) for p in p01_h.data.polygons])
    for vi in range(clasp_start):
        p0 = base_kb.data[vi].co.copy()
        dx_p = p0.x - sp_x5
        wz = max(0.0, min(1.0, (p0.z - (pel_z5 - 0.55)) / 0.35)) * max(0.0, min(1.0, ((neck_z5 + 0.05) - p0.z) / 0.08))
        wy = max(0.0, min(1.0, (p0.y - (sp_y5 - 0.05)) / 0.10))
        d_init = Vector(((1.0 if dx_p >= 0 else -1.0) * 0.032 * wz * wy, 0.038 * wz * wy, 0.012 * wz * wy))
        if bvh_p01 is not None and p0.y > sp_y5 - 0.02 and (pel_z5 - 0.34) < p0.z < (neck_z5 + 0.05):
            hp = bvh_p01.ray_cast(Vector((p0.x + d_init.x, sp_y5 + 0.65, p0.z + d_init.z)), Vector((0.0, -1.0, 0.0)), 0.75)[0]
            if hp is not None:
                d_init.y = max(d_init.y, (float(hp.y) + 0.026) - p0.y)
        req_d[vi] = d_init
    if p01_h is not None:
        bpy.data.objects.remove(p01_h, do_unlink=True)
    adj_op: list[list[int]] = [[] for _ in range(clasp_start)]
    for e_o in ren_o.data.edges:
        if e_o.vertices[0] < clasp_start and e_o.vertices[1] < clasp_start:
            adj_op[e_o.vertices[0]].append(e_o.vertices[1])
            adj_op[e_o.vertices[1]].append(e_o.vertices[0])
    sm_d = [d.copy() for d in req_d]
    for _ in range(32):
        sm_d = [
            sm_d[i] if (i >= clasp_start or not adj_op[i]) else sm_d[i].lerp(sum((sm_d[j] for j in adj_op[i]), Vector()) / float(len(adj_op[i])), 0.55)
            for i in range(len(sm_d))
        ]
    for vi in range(clasp_start):
        kb_op.data[vi].co = base_kb.data[vi].co + sm_d[vi]
    m_5.append('over_plate')

    for o_usd, nm_u in ((sim_o, 'g05_cloak_sim.usd'), (ren_o, 'g05_cloak_render.usd')):
        bpy.ops.object.select_all(action='DESELECT')
        o_usd.select_set(True); bpy.context.view_layer.objects.active = o_usd
        bpy.ops.wm.usd_export(filepath=str(out_dir / nm_u), selected_objects_only=True)
    wc.export_ue5_skeletal_fbx([sim_o], rig, out_dir / 'SK_g05_CloakSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_o], rig, out_dir / 'SK_g05_CloakRender.fbx', body_obj=b_master)
    sim_tris, ren_tris, ren_mats = wm.tri_count(sim_o), wm.tri_count(ren_o), [m.name for m in ren_o.data.materials]
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g05_hooded_cloak.blend'))

    anim_fbx = wm.export_relaxed_stand_setA_anim(body_fbx, out_dir / 'Anim_RelaxedStand_SetA.fbx')
    receipt['g05'] = {
        'simTris': sim_tris, 'renderTris': ren_tris,
        'hasVertexColorPinMask': True, 'pinnedSimVerts': len(pin_vs), 'freeSimVerts': len(free_vs),
        'pinnedFraction': round(len(pin_vs) / max(len(pin_vs) + len(free_vs), 1), 4),
        'materialSlots': ren_mats, 'morphs': m_5, 'uvAudit': uv_5, 'maps': maps_5,
        'simUsd': (out_dir / 'g05_cloak_sim.usd').as_posix(), 'renderUsd': (out_dir / 'g05_cloak_render.usd').as_posix(),
        'simFbx': (out_dir / 'SK_g05_CloakSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_g05_CloakRender.fbx').as_posix(),
        'relaxedStandSetAAnimFbx': anim_fbx,
    }
    return receipt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--body-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx'))
    ap.add_argument('--out-dir', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\wayfarer'))
    ap.add_argument('--only', choices=('all', 'wave2a', 'wave2b'), default='all')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else [])
    rp = args.out_dir / 'wayfarer_build_receipt.json'
    rec = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}
    rec['masterBodyFbx'] = args.body_fbx.as_posix()
    if args.only in ('all', 'wave2a'):
        rec.update(build_g01_and_g02(args.body_fbx, args.out_dir))
    if args.only in ('all', 'wave2b'):
        rec.update(build_g03_g04_g05(args.body_fbx, args.out_dir))
    rp.write_text(json.dumps(rec, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(rec, indent=2), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
