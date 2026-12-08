#!/usr/bin/env python3
"""Lower-body & cloak builders (`g03` Trousers, `g04` Scout Boots, `g05` Hooded Cloak) for UE 5.8 Wayfarer (`ue5-wardrobe-v2`).

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm locked `ue5-character-v2` rest space):
  - `g04` preserves `v2/g04`'s sleek sculpted riding boots, flat soles, single strap, and brass ankle buckle,
    enforcing zero toe/vamp poke over `b_posed_4` and rigid per-foot translation across all 9 `(M, F)` builds.
  - `g03` preserves `v2/g03` untucked + `tucked_in_boots` morphs across all 9 `(M, F)` builds with healed twill.
  - `g05` preserves Nov-25's sleek natural shoulder seating and full length (`0` football-pad shoulder humps,
    `0` sausage collar, `0` clavicle/arm weight leak) and clears all 9 updated `(M, F)` heads & necks cleanly.
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import garment_body
import ue5_armor_helpers as ah
import ue5_armor_maps as am
import ue5_donor_upgrade as du
import ue5_rig_hygiene as rh
import ue5_wardrobe_core as wc
import ue5_wardrobe_templates as wt
import ue5_wayfarer_maps as wm
import ue5_wayfarer_polish as wp


def _outward_shell_copy(src_obj, cx: float, cy: float, max_abs_x: float | None = None):
    """Copy `src_obj` keeping ONLY radially outward-facing triangles."""
    cp = src_obj.copy(); cp.data = src_obj.data.copy(); cp.shape_key_clear(); bpy.context.collection.objects.link(cp)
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


def build_g03_g04_g05(body_fbx: Path, out_dir: Path, head_fbx: Path | None = None) -> dict:
    """Build `SK_g04_ScoutBoots`, `SK_g03_Trousers`, `SK_g05_Cloak*`, and `Anim_RelaxedStand_SetA.fbx`."""
    tex_dir = out_dir / 'textures'; tex_dir.mkdir(parents=True, exist_ok=True); receipt: dict = {}
    brass_maps = wm.ensure_wayfarer_brass_maps(tex_dir)
    all_keys = tuple(dict.fromkeys(('Basis', *wc.CORNER_BUILDS)))
    non_basis = tuple(dict.fromkeys(wc.CORNER_BUILDS))

    # 3) SK_g04_ScoutBoots FIRST (so `g03` tucks inside the exact sleek `g04` boot cuff)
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
    z_top4 = max(v.co.z for v in g04.data.vertices)
    z_ft4 = float(jpos['foot_l'].z)
    # Sculpt Set-A folded cuff ledge, instep compression creases, sleeker toe, flatter strap & visible outer brass buckle,
    # then enforce strict zero toe/vamp skin poke (`3.0 mm`) & clean top calf cuff clearance over `b_posed_4`!
    wp.sculpt_g04_cuff_creases_and_buckle(g04, hw_4, b_posed_4, jpos)
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0032, max_search_m=0.032, smooth_iters=1, max_push_m=0.012)
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0028, max_search_m=0.042, smooth_iters=1, z_bounds=(z_top4 - 0.055, z_top4 + 0.02))
    bvh_4p = BVHTree.FromPolygons([v.co[:] for v in g04.data.vertices], [list(p.vertices) for p in g04.data.polygons])
    for vh4 in hw_4.data.vertices:
        sd4 = 'l' if vh4.co.x >= float(jpos['pelvis'].x) else 'r'
        c4 = Vector((float(jpos[f'foot_{sd4}'].x), float(jpos[f'foot_{sd4}'].y), float(vh4.co.z)))
        r4 = Vector((vh4.co.x - c4.x, vh4.co.y - c4.y, 0.0))
        if r4.length > 0.025:
            rd4 = r4.normalized()
            h4 = bvh_4p.ray_cast(c4 + rd4 * 0.22, -rd4, 0.22)[0]
            if h4 is not None:
                rs4 = float((h4 - c4).dot(rd4))
                clr4 = 0.0068 if float(vh4.co.y) < float(jpos[f'foot_{sd4}'].y) + 0.01 else 0.0048
                if r4.length < rs4 + clr4:
                    vh4.co.x, vh4.co.y = c4.x + rd4.x * (rs4 + clr4), c4.y + rd4.y * (rs4 + clr4)
    hw_4.data.update()
    bm_c4 = bmesh.new(); bm_c4.from_mesh(g04.data); uv_c4 = bm_c4.loops.layers.uv.get('UVMap') or bm_c4.loops.layers.uv.new('UVMap')
    top_e4 = [e for e in bm_c4.edges if e.is_boundary and 0.5 * (e.verts[0].co.z + e.verts[1].co.z) > z_top4 - 0.030]
    if top_e4:
        ext4 = bmesh.ops.extrude_edge_only(bm_c4, edges=top_e4)['geom']
        for g4 in ext4:
            if isinstance(g4, bmesh.types.BMVert):
                c_ax4 = wt._leg_axis_point(float(g4.co.z), jpos, 'l' if g4.co.x >= float(jpos['pelvis'].x) else 'r')
                rv4 = Vector((g4.co.x - c_ax4.x, g4.co.y - c_ax4.y, 0.0))
                if rv4.length > 0.015:
                    g4.co = Vector((c_ax4.x, c_ax4.y, float(g4.co.z) - 0.006)) + rv4.normalized() * max(0.022, rv4.length - 0.018)
            elif isinstance(g4, bmesh.types.BMFace):
                g4.smooth = True
                for lp4 in g4.loops:
                    lp4[uv_c4].uv = (0.22, 0.22)
        bmesh.ops.recalc_face_normals(bm_c4, faces=list(bm_c4.faces))
        bm_c4.to_mesh(g04.data); g04.data.update()
    bm_c4.free()
    bpy.ops.object.select_all(action='DESELECT')
    soles.select_set(True); g04.select_set(True); bpy.context.view_layer.objects.active = g04
    bpy.ops.object.join()
    g04.name = 'SK_g04_ScoutBoots'
    maps_4 = wm.export_v2_native_maps(
        g04, 'g04', tex_dir, 'g04_Leather', ao_floor=0.72, rough_base=0.68, dye_r=0.0,
        lift_g04_mahogany=True, macro_name='g04', macro_crop=(0.06, 0.08, 0.58),
    )
    m_boot, m_brs4 = wm.fresh_mat('MI_g04_BootLeather'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_boot, maps_4)
    wm.wire_cycles_preview_mat(m_brs4, brass_maps, metallic_override=0.92)
    g04.data.materials.clear(); g04.data.materials.append(m_boot); g04.data.materials.append(m_brs4)
    for p in g04.data.polygons:
        p.material_index, p.use_smooth = 0, True
    wm.pack_hw_uvs_into_box(hw_4, (0.15, 0.15, 0.85, 0.85))
    hw_4.data.materials.clear(); hw_4.data.materials.append(m_boot); hw_4.data.materials.append(m_brs4)
    for p in hw_4.data.polygons:
        p.material_index, p.use_smooth = 1, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_4.select_set(True); g04.select_set(True); bpy.context.view_layer.objects.active = g04
    bpy.ops.object.join()

    uv_4 = garment_bake.check_contiguous_uv_charts(g04, per_material_slot=True, max_islands_by_slot={0: 56, 1: 48}, min_fill_by_slot={0: 0.50, 1: 0.0}, mirrored_slots={0})
    sp_x4b = float(jpos['pelvis'].x)
    ah.transfer_body_weights_exact(g04, b_posed_4, rig, smooth_iters=1)
    # Lock `hw_4` ankle strap & buckle (Slot 1) weights 1:1 to nearest `Slot 0` boot leather vertex -> 0 DeepSquat ankle strap break!
    s1_4 = {vi for p in g04.data.polygons if p.material_index == 1 for vi in p.vertices}
    s0_4 = [v.index for v in g04.data.vertices if v.index not in s1_4]
    if s1_4 and s0_4:
        s0_co4 = np.array([g04.data.vertices[i].co[:] for i in s0_4], dtype=np.float64)
        for vi_h4 in s1_4:
            ni4 = int(np.argmin(np.sum((s0_co4 - np.array(g04.data.vertices[vi_h4].co[:], dtype=np.float64)) ** 2, axis=1)))
            sw4 = [(g.group, float(g.weight)) for g in g04.data.vertices[s0_4[ni4]].groups if g.weight > 1e-5]
            for g in list(g04.data.vertices[vi_h4].groups): g04.vertex_groups[g.group].remove([vi_h4])
            for gi4, gw4 in sw4: g04.vertex_groups[gi4].add([vi_h4], gw4, 'REPLACE')
    rh.fold_unposed_helper_weights(g04, rig, strict_lr_x=True, mid_x=sp_x4b, preserve_all_rig_bones=True)
    m_4 = wc.transfer_multibuild_morphs_from_body(g04, b_master, clearance_m=0.0035, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    b_kb4 = g04.data.shape_keys.key_blocks['Basis']
    b_mw4 = b_master.matrix_world
    b_p0 = np.array([(b_mw4 @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    for bn4 in non_basis:
        kb4 = g04.data.shape_keys.key_blocks.get(bn4)
        bkb4 = b_master.data.shape_keys.key_blocks.get(bn4) if b_master.data.shape_keys else None
        if kb4 is None: continue
        b_p1 = np.array([(b_mw4 @ pt.co)[:] for pt in bkb4.data], dtype=np.float64) if bkb4 else b_p0
        for sd4 in ('l', 'r'):
            is_l4 = sd4 == 'l'
            ft_ids4 = [i for i, pt in enumerate(b_kb4.data) if float(pt.co.z) < z_ft4 + 0.045 and ((float(pt.co.x) >= sp_x4b) == is_l4)]
            if not ft_ids4: continue
            d_med4 = Vector((float(np.median([kb4.data[i].co.x - b_kb4.data[i].co.x for i in ft_ids4])), float(np.median([kb4.data[i].co.y - b_kb4.data[i].co.y for i in ft_ids4])), 0.0))
            sc_ft4 = 1.20 if 'F100' in bn4 else (1.10 if 'F050' in bn4 else (1.045 if 'M100' in bn4 else 1.02))
            fm0 = ((b_p0[:, 0] >= sp_x4b) == is_l4) & (b_p0[:, 2] <= z_ft4 + 0.02)
            fm1 = ((b_p1[:, 0] >= sp_x4b) == is_l4) & (b_p1[:, 2] <= z_ft4 + 0.02)
            sc_z4 = float(np.clip((float(np.percentile(b_p1[fm1, 2], 99)) + 0.007) / max(float(np.percentile(b_p0[fm0, 2], 99)), 0.04), 1.0, 1.25)) if (np.any(fm0) and np.any(fm1)) else 1.0
            ft_cx = float(np.mean([b_kb4.data[i].co.x for i in ft_ids4]))
            ft_cy = float(np.mean([b_kb4.data[i].co.y for i in ft_ids4]))
            for i in ft_ids4:
                p0_4 = b_kb4.data[i].co
                kb4.data[i].co = Vector((ft_cx + (p0_4.x - ft_cx) * sc_ft4 + d_med4.x, ft_cy + (p0_4.y - ft_cy) * sc_ft4 + d_med4.y, max(0.0, float(p0_4.z) * sc_z4)))
            for i, pt in enumerate(b_kb4.data):
                zb4 = float(pt.co.z)
                if ((float(pt.co.x) >= sp_x4b) == is_l4) and (z_ft4 + 0.045) <= zb4 < (z_ft4 + 0.165):
                    t4 = (zb4 - (z_ft4 + 0.045)) / 0.120; w4 = t4 * t4 * (3.0 - 2.0 * t4)
                    p_rg4 = Vector((ft_cx + (pt.co.x - ft_cx) * sc_ft4 + d_med4.x, ft_cy + (pt.co.y - ft_cy) * sc_ft4 + d_med4.y, pt.co.z))
                    kb4.data[i].co = p_rg4.lerp(kb4.data[i].co, w4)
    sole_skip4 = {i for i, pt in enumerate(b_kb4.data) if float(pt.co.z) < z_ft4 + 0.045}
    ah.enforce_all_build_body_clearance(g04, b_master, min_clearance_m=0.0060, compression_weights={'compress_calf_boot': 1.0}, include_basis=False, ground_sole_zero=True, smooth_iters=6, skip_verts=sole_skip4, max_push_m=0.016)
    cp_4 = garment_body.build_mutable_clip_proxy(g04, b_posed_4, rim_inset_m=0.038, name='SM_g04_ClipProxy')
    wc.export_ue5_static_fbx(cp_4, out_dir / 'SM_g04_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g04], rig, out_dir / 'SK_g04_ScoutBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g04_scout_boots.blend'))
    receipt['g04'] = {
        'tris': wm.tri_count(g04), 'materialSlots': [m.name for m in g04.data.materials],
        'morphs': m_4, 'uvAudit': uv_4, 'maps': maps_4,
        'fbx': (out_dir / 'SK_g04_ScoutBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g04_ClipProxy.fbx').as_posix(),
    }

    # 4) SK_g03_Trousers (`untucked` Basis + topology-matched `tucked_in_boots` morph + healed dark herringbone twill)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_3, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.8})
    objs_3 = wm.load_blend_objs(wm.V2_WORK / 'g03' / 'g03-tailored.blend', ('g03_trousers_untucked', 'g03_trousers_tucked'))
    g03, g03_tk = objs_3['g03_trousers_untucked'], objs_3['g03_trousers_tucked']
    wm.subdivide_once_preserve_uvs(g03)
    wm.subdivide_once_preserve_uvs(g03_tk)
    wm.consolidate_lip_uv_islands(g03)
    g03.name = 'SK_g03_Trousers'
    sp_x3, sp_y3, pel_z3 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    for v3 in g03.data.vertices:
        if v3.co.z > pel_z3 - 0.08:
            w_w = min(max((v3.co.z - (pel_z3 - 0.08)) / 0.12, 0.0), 1.0)
            v3.co.z += 0.050 * (w_w * w_w)
            rad3 = Vector((v3.co.x - sp_x3, v3.co.y - sp_y3, 0.0))
            if rad3.length > 0.03:
                v3.co -= rad3.normalized() * (0.0055 * w_w)
    g03.data.update()
    du.clear_mesh_outside_surface(g03, b_posed_3, min_clearance_m=0.0035, max_search_m=0.045, smooth_iters=2)
    maps_3 = wm.export_v2_native_maps(
        g03, 'g03', tex_dir, 'g03_Twill', ao_floor=0.68, rough_base=0.86, dye_r=0.88,
        heal_g03_boxes=True, macro_name='g03', macro_crop=(0.05, 0.08, 0.68),
    )
    host_g04 = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',))['SK_g04_ScoutBoots']
    z_cuff = max(v.co.z for v in host_g04.data.vertices)
    bvh_b4_l = BVHTree.FromPolygons([v.co[:] for v in host_g04.data.vertices], [list(p.vertices) for p in host_g04.data.polygons if p.center.x >= sp_x3])
    bvh_b4_r = BVHTree.FromPolygons([v.co[:] for v in host_g04.data.vertices], [list(p.vertices) for p in host_g04.data.polygons if p.center.x < sp_x3])
    g03.shape_key_add(name='Basis', from_mix=False)
    sk_tk3 = g03.shape_key_add(name='tucked_in_boots', from_mix=False)
    for iv, v3 in enumerate(g03.data.vertices):
        if v3.co.z >= z_cuff + 0.090:
            sk_tk3.data[iv].co = v3.co.copy()
            continue
        w_tk3 = min(max((z_cuff + 0.090 - v3.co.z) / 0.065, 0.0), 1.0)
        pt_raw = g03_tk.data.vertices[iv].co.copy() if len(g03_tk.data.vertices) == len(g03.data.vertices) else v3.co.copy()
        pt = v3.co.lerp(pt_raw, w_tk3)
        if z_cuff - 0.008 < pt.z < z_cuff + 0.115:
            ctr_b = wt._leg_axis_point(pt.z, jpos, 'l' if pt.x >= sp_x3 else 'r')
            rb = Vector((pt.x - ctr_b.x, pt.y - ctr_b.y, 0.0))
            if rb.length > 0.025:
                tb = (pt.z - (z_cuff - 0.008)) / 0.123
                blouse = 0.0085 * ((4.0 * tb * (1.0 - tb)) ** 0.75)
                pt.x += (rb.x / rb.length) * blouse; pt.y += (rb.y / rb.length) * blouse
        if pt.z < z_cuff + 0.018:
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
    g03.data.materials.clear(); g03.data.materials.append(m_tw)
    for p in g03.data.polygons:
        p.material_index, p.use_smooth = 0, True
    uv_3 = garment_bake.check_contiguous_uv_charts(g03, max_islands=24, min_fill=0.70)
    # Transfer exact 341-bone `b_posed_3` weights (`calf_knee_*`, `thigh_fwd/bck/in/out_*` preserved -> 0 bare kneecaps in DeepSquat!)
    ah.transfer_body_weights_exact(g03, b_posed_3, rig, smooth_iters=4)
    rh.fold_unposed_helper_weights(g03, rig, strict_lr_x=True, mid_x=sp_x3, preserve_all_rig_bones=True)
    wc.transfer_multibuild_morphs_from_body(g03, b_master, clearance_m=0.0085, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0})
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0100, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0}, include_basis=True)
    host_g01_3 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',))['SK_g01_LinenTunic']
    rh.clamp_covered_waistband_inside_host(g03, host_g01_3, b_master, jpos)
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0125, compression_weights={'compress_thigh_tuck': 1.0}, include_basis=True)
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0125, compression_weights={}, include_basis=True, z_bounds=(pel_z3 - 0.18, pel_z3 + 0.14))
    bvh_g1_3 = BVHTree.FromPolygons([v.co[:] for v in host_g01_3.data.vertices], [list(p.vertices) for p in host_g01_3.data.polygons])
    for i3h, v3h in enumerate(g03.data.vertices):
        if (pel_z3 - 0.27) < float(v3h.co.z) < (pel_z3 + 0.06):
            rad3h = Vector((float(v3h.co.x) - sp_x3, float(v3h.co.y) - sp_y3, 0.0))
            if rad3h.length > 0.04:
                rd3h = rad3h.normalized(); c3h = Vector((sp_x3, sp_y3, float(v3h.co.z)))
                hg1 = bvh_g1_3.ray_cast(c3h + rd3h * 0.45, -rd3h, 0.42)[0]
                if hg1 is not None and rad3h.length > (r_l3 := max(0.055, float((hg1 - c3h).dot(rd3h)) - 0.0175)) and (rad3h.length - r_l3) < 0.045:
                    dx3, dy3 = (c3h.x + rd3h.x * r_l3) - float(v3h.co.x), (c3h.y + rd3h.y * r_l3) - float(v3h.co.y)
                    for kb3h in g03.data.shape_keys.key_blocks: kb3h.data[i3h].co.x += dx3; kb3h.data[i3h].co.y += dy3
                    v3h.co.x += dx3; v3h.co.y += dy3
    # Smooth woven-cloth drape fairing on F050/F100 trouser deltas so thigh/knee cloth NEVER shrink-wraps skin pinch rings!
    adj_g3: list[list[int]] = [[] for _ in range(len(g03.data.vertices))]
    for e_g3 in g03.data.edges:
        adj_g3[e_g3.vertices[0]].append(e_g3.vertices[1]); adj_g3[e_g3.vertices[1]].append(e_g3.vertices[0])
    kb_b3, kb_tk3 = g03.data.shape_keys.key_blocks['Basis'], g03.data.shape_keys.key_blocks['tucked_in_boots']
    leg_sm3 = [i for i in range(len(g03.data.vertices)) if float(kb_b3.data[i].co.z) < pel_z3 + 0.04 and adj_g3[i]]
    for bn3_f in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        if (kb3_f := g03.data.shape_keys.key_blocks.get(bn3_f)) is None:
            continue
        for _ in range(36 if 'F100' in bn3_f else 22):
            nxt3 = {}
            for vi3 in leg_sm3:
                d_c = kb3_f.data[vi3].co - kb_b3.data[vi3].co
                d_a = sum(((kb3_f.data[nb].co - kb_b3.data[nb].co) for nb in adj_g3[vi3]), Vector()) / float(len(adj_g3[vi3]))
                # Monotonic outward bias in XY so concave horizontal thigh folds bridge smoothly as draped wool!
                sd3 = 'l' if float(kb_b3.data[vi3].co.x) >= sp_x3 else 'r'
                c3 = wt._leg_axis_point(float(kb_b3.data[vi3].co.z), jpos, sd3)
                p_cur = kb3_f.data[vi3].co
                p_avg = kb_b3.data[vi3].co + d_c.lerp(d_a, 0.50)
                if math.hypot(p_avg.x - c3.x, p_avg.y - c3.y) >= math.hypot(p_cur.x - c3.x, p_cur.y - c3.y) - 0.002:
                    nxt3[vi3] = p_avg
                else:
                    nxt3[vi3] = kb_b3.data[vi3].co + d_c.lerp(d_a, 0.25)
            for vi3, co3 in nxt3.items():
                kb3_f.data[vi3].co = co3
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0090, compression_weights={'compress_thigh_tuck': 1.0}, include_basis=False, smooth_iters=6)
    for i3 in range(len(kb_b3.data)):
        if float(kb_b3.data[i3].co.z) >= z_cuff + 0.145:
            kb_tk3.data[i3].co = kb_b3.data[i3].co.copy()
    wp.sculpt_g03_knee_and_ankle_folds(g03, jpos, z_cuff)
    host_g04_sk = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',), keep_shape_keys=True)['SK_g04_ScoutBoots']
    host_g04_sk.data.calc_loop_triangles()
    g4_l_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x >= sp_x3]
    g4_r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x < sp_x3]
    for bn3 in non_basis:
        kb3_m = g03.data.shape_keys.key_blocks.get(bn3)
        kb4_m = host_g04_sk.data.shape_keys.key_blocks.get(bn3) if host_g04_sk.data.shape_keys else None
        if kb3_m is None or kb4_m is None:
            continue
        pts4 = [pt.co[:] for pt in kb4_m.data]
        bvh4_l = BVHTree.FromPolygons(pts4, g4_l_tris, all_triangles=True)
        bvh4_r = BVHTree.FromPolygons(pts4, g4_r_tris, all_triangles=True)
        for i3 in range(len(kb_b3.data)):
            zb3 = float(kb_b3.data[i3].co.z)
            if zb3 >= z_cuff + 0.015:
                continue
            t_in = min(max((z_cuff + 0.015 - zb3) / 0.065, 0.0), 1.0)
            w_in = t_in * t_in * (3.0 - 2.0 * t_in)
            p_eval = kb3_m.data[i3].co + (kb_tk3.data[i3].co - kb_b3.data[i3].co)
            is_l3 = float(kb_b3.data[i3].co.x) >= sp_x3
            ctr3 = wt._leg_axis_point(float(p_eval.z), jpos, 'l' if is_l3 else 'r')
            rad3 = Vector((p_eval.x - ctr3.x, p_eval.y - ctr3.y, 0.0))
            if rad3.length > 0.018:
                rdir3 = rad3.normalized()
                hit4 = (bvh4_l if is_l3 else bvh4_r).ray_cast(ctr3 + rdir3 * 0.22, -rdir3, 0.22)[0]
                if hit4 is not None:
                    r_lim4 = max(0.018, float((hit4 - ctr3).dot(rdir3)) - 0.018)
                    if rad3.length > r_lim4:
                        rn3 = rad3.length * (1.0 - w_in) + r_lim4 * w_in
                        kb3_m.data[i3].co += Vector((ctr3.x + rdir3.x * rn3 - p_eval.x, ctr3.y + rdir3.y * rn3 - p_eval.y, 0.0))
    bpy.data.objects.remove(host_g04_sk, do_unlink=True)
    bpy.data.objects.remove(host_g01_3, do_unlink=True)
    cp_3 = garment_body.build_mutable_clip_proxy(g03, b_posed_3, rim_inset_m=0.008, name='SM_g03_ClipProxy')
    wc.export_ue5_static_fbx(cp_3, out_dir / 'SM_g03_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g03], rig, out_dir / 'SK_g03_Trousers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g03_trousers.blend'))
    receipt['g03'] = {
        'tris': wm.tri_count(g03), 'materialSlots': [m.name for m in g03.data.materials],
        'morphs': [kb.name for kb in g03.data.shape_keys.key_blocks if kb.name != 'Basis'],
        'uvAudit': uv_3, 'maps': maps_3, 'fbx': (out_dir / 'SK_g03_Trousers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g03_ClipProxy.fbx').as_posix(),
    }

    # 5) SK_g05_CloakSim & SK_g05_CloakRender — sleek Nov-25 shoulder seating, 9-build head clearance, 0 football pads!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    h_fbx5 = head_fbx if (head_fbx and head_fbx.is_file()) else body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, b_posed_5, jpos, head_obj_5 = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=h_fbx5 if h_fbx5.is_file() else None,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    host_g02 = wm.load_blend_objs(out_dir / 'g02_scout_vest.blend', ('SK_g02_ScoutVest',), keep_shape_keys=True)['SK_g02_ScoutVest']
    sp_x5, sp_y5, neck_z5, pel_z5 = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    ua_x5 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))

    # Create 21°-lowered `g01` reference so sleek cloak clears relaxed arms cleanly without +3 cm shoulder humps
    g01_p21_5 = host_g01.copy(); g01_p21_5.data = host_g01.data.copy(); bpy.context.collection.objects.link(g01_p21_5)
    g01_p21_5.parent = rig; g01_p21_5.matrix_parent_inverse = rig.matrix_world.inverted(); g01_p21_5.modifiers.new('Arm21_5', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    mw_inv5 = rig.matrix_world.inverted()
    for bn5, dy5 in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        if (pb5 := rig.pose.bones.get(bn5)) is not None:
            rw5 = rig.matrix_world @ pb5.bone.matrix_local
            pb5.matrix = mw_inv5 @ (wm.Matrix.Translation(rw5.translation) @ (wm.Matrix.Rotation(math.radians(dy5), 3, 'Y') @ rw5.to_3x3()).to_4x4())
    bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
    me21_5 = bpy.data.meshes.new_from_object(g01_p21_5.evaluated_get(bpy.context.evaluated_depsgraph_get())); me21_5.transform(g01_p21_5.matrix_world)
    o21_5 = bpy.data.objects.new('_g01_posed21_5', me21_5); bpy.context.collection.objects.link(o21_5)
    for pb5 in rig.pose.bones:
        pb5.matrix_basis.identity()
    bpy.context.view_layer.update(); bpy.data.objects.remove(g01_p21_5, do_unlink=True)

    objs_5 = wm.load_blend_objs(wm.V2_WORK / 'g05' / 'g05-tailored.blend', ('g05_mantle', 'g05_hardware'))
    mantle_raw, hw_5 = objs_5['g05_mantle'], objs_5['g05_hardware']
    bm_h5 = bmesh.new(); bm_h5.from_mesh(mantle_raw.data); bm_h5.faces.ensure_lookup_table(); bm_h5.normal_update()
    hood_comps = [comp for comp in wm.vert_components(bm_h5) if 80 < len(comp) < 500]
    hood_co_set = {(round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3)) for comp in hood_comps for v in comp}
    uv_h5 = bm_h5.loops.layers.uv.active
    if uv_h5 is not None:
        vis_uv, uv_islands = set(), []
        for f0 in bm_h5.faces:
            if f0.index in vis_uv:
                continue
            st_u, comp_u = [f0], []; vis_uv.add(f0.index)
            while st_u:
                cur_u = st_u.pop(); comp_u.append(cur_u)
                for e_u in cur_u.edges:
                    if len(e_u.link_faces) == 2:
                        f1, f2 = e_u.link_faces; v0, v1 = e_u.verts
                        u1 = {l.vert.index: (round(float(l[uv_h5].uv.x), 4), round(float(l[uv_h5].uv.y), 4)) for l in f1.loops if l.vert in (v0, v1)}
                        u2 = {l.vert.index: (round(float(l[uv_h5].uv.x), 4), round(float(l[uv_h5].uv.y), 4)) for l in f2.loops if l.vert in (v0, v1)}
                        if u1 == u2:
                            nb_u = f2 if f1 == cur_u else f1
                            if nb_u.index not in vis_uv:
                                vis_uv.add(nb_u.index); st_u.append(nb_u)
            uv_islands.append(comp_u)
        drop_uv_faces = []
        for comp_u in uv_islands:
            dots_u = []
            for f_u in comp_u:
                fc_u = f_u.calc_center_median()
                rad_u = Vector((fc_u.x - sp_x5, fc_u.y - sp_y5, 0.0))
                if rad_u.length > 0.03:
                    dots_u.append(float(f_u.normal.dot(rad_u.normalized())))
            if dots_u and (sum(dots_u) / float(len(dots_u))) < 0.0:
                drop_uv_faces.extend(comp_u)
        if drop_uv_faces and len(drop_uv_faces) < len(bm_h5.faces) - 100:
            bmesh.ops.delete(bm_h5, geom=drop_uv_faces, context='FACES')
            bmesh.ops.delete(bm_h5, geom=[v for v in bm_h5.verts if not v.link_faces], context='VERTS')
    bmesh.ops.remove_doubles(bm_h5, verts=list(bm_h5.verts), dist=0.0014)
    upper_b_vs = [v for v in bm_h5.verts if v.is_boundary and float(v.co.z) > pel_z5 + 0.34 and abs(float(v.co.x) - sp_x5) < 0.16]
    if len(upper_b_vs) >= 4:
        bmesh.ops.remove_doubles(bm_h5, verts=upper_b_vs, dist=0.0075)
    bm_h5.normal_update(); bm_h5.to_mesh(mantle_raw.data); bm_h5.free(); mantle_raw.data.update()
    hood_v = [v.index for v in mantle_raw.data.vertices if (round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3)) in hood_co_set]
    if hood_v:
        mantle_raw.vertex_groups.new(name='_g05_hood').add(hood_v, 1.0, 'REPLACE')

    ren_o = mantle_raw.copy(); ren_o.data = mantle_raw.data.copy()
    ren_o.name = 'SK_g05_HoodedCloak_Render'
    bpy.context.collection.objects.link(ren_o)
    wm.subdivide_once_preserve_uvs(ren_o)
    sim_o = mantle_raw; sim_o.name = 'SK_g05_HoodedCloak_SimProxy'
    for p in sim_o.data.polygons:
        p.use_smooth = True

    g01_out5 = _outward_shell_copy(host_g01, sp_x5, sp_y5, max_abs_x=ua_x5 + 0.035)
    g02_out5 = _outward_shell_copy(host_g02, sp_x5, sp_y5)
    for ck_o in (ren_o, sim_o):
        ck_hood_set = wm.fair_g05_cloak_shoulders(ck_o, g01_out5, g02_out5, sp_x5, sp_y5, pel_z5, neck_z5)
        rh.keep_cloak_hood_above_mantle(ck_o, sp_x5, sp_y5, neck_z5, ck_hood_set)
        wm.fair_collar_rim(ck_o, neck_z5 - 0.025, iters=6)
        du.clear_mesh_outside_surface(ck_o, o21_5, min_clearance_m=0.0065, max_search_m=0.065, smooth_iters=3, z_bounds=(pel_z5 + 0.08, neck_z5 + 0.04))
        wp.shape_g05_visible_hood_and_brooch(ck_o, ck_hood_set, jpos, hw_5=(hw_5 if ck_o is ren_o else None))
    bpy.data.objects.remove(g01_out5, do_unlink=True)
    bpy.data.objects.remove(g02_out5, do_unlink=True)

    maps_5 = wm.export_v2_native_maps(
        ren_o, 'g05', tex_dir, 'g05_CloakWool', ao_floor=0.76, rough_base=0.92, dye_r=1.0,
        macro_name='g05', macro_crop=(0.06, 0.06, 0.62),
    )
    m_cwool, m_brs5 = wm.fresh_mat('MI_g05_CloakWool'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_cwool, maps_5)
    wm.wire_cycles_preview_mat(m_brs5, brass_maps, metallic_override=0.92)
    sim_o.data.materials.clear(); sim_o.data.materials.append(m_cwool)
    ren_o.data.materials.clear(); ren_o.data.materials.append(m_cwool); ren_o.data.materials.append(m_brs5)
    for p in ren_o.data.polygons:
        p.material_index, p.use_smooth = 0, True

    h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64)
    for v in hw_5.data.vertices:
        v.co.z -= 0.008
    hw_5.data.update()
    h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64); h_ctr = h_pts.mean(axis=0)
    bvh_r5 = BVHTree.FromPolygons([v.co[:] for v in ren_o.data.vertices], [list(p.vertices) for p in ren_o.data.polygons])
    cl_ys = [float(hc.y) for dx_c in (-0.018, 0.018) if (hc := bvh_r5.ray_cast(Vector((sp_x5 + dx_c, -0.50, float(h_ctr[2]))), Vector((0.0, 1.0, 0.0)), 0.60)[0]) is not None]
    if cl_ys:
        dy_cl = (min(cl_ys) - 0.003) - float(h_pts[:, 1].max())
        for v in hw_5.data.vertices:
            v.co.y += dy_cl
        hw_5.data.update()
    h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64)
    rh.add_g05_front_collar_wrap(ren_o, host_g02, h_pts, jpos)
    clasp_start = len(ren_o.data.vertices)
    wm.pack_hw_uvs_into_box(hw_5, (0.15, 0.15, 0.85, 0.85))
    hw_5.data.materials.clear(); hw_5.data.materials.append(m_cwool); hw_5.data.materials.append(m_brs5)
    for p in hw_5.data.polygons:
        p.material_index, p.use_smooth = 1, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_5.select_set(True); ren_o.select_set(True); bpy.context.view_layer.objects.active = ren_o
    bpy.ops.object.join()

    uv_5 = garment_bake.check_contiguous_uv_charts(ren_o, per_material_slot=True, max_islands_by_slot={0: 12, 1: 16}, min_fill_by_slot={0: 0.40, 1: 0.0})
    vgh_s = sim_o.vertex_groups.get('_g05_hood')
    sim_hood = {v.index for v in sim_o.data.vertices if vgh_s and any(g.group == vgh_s.index and g.weight > 0.3 for g in v.groups)}
    z_sim_lo, z_pin_cut = min(v.co.z for v in sim_o.data.vertices), float(jpos['upperarm_l'].z) - 0.115
    ca_s = sim_o.data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    pin_vs, free_vs = set(), set()
    for poly in sim_o.data.polygons:
        for li in poly.loop_indices:
            vi = sim_o.data.loops[li].vertex_index; vz = float(sim_o.data.vertices[vi].co.z)
            md = 0.0 if (vi in sim_hood or vz >= z_pin_cut) else min(max((z_pin_cut - vz) / max(z_pin_cut - z_sim_lo, 1e-4), 0.0), 1.0) * 0.88
            ca_s.data[li].color = (md, md, md, 1.0)
            (pin_vs if md < 0.02 else free_vs).add(vi)

    vgh_r = ren_o.vertex_groups.get('_g05_hood')
    ren_hood = {v.index for v in ren_o.data.vertices if vgh_r and any(g.group == vgh_r.index and g.weight > 0.25 for g in v.groups)}
    for ck_o in (sim_o, ren_o):
        if '_g05_hood' in ck_o.vertex_groups:
            ck_o.vertex_groups.remove(ck_o.vertex_groups['_g05_hood'])
        wc.skin_ue5_garment(ck_o, b_posed_5, rig, jpos, mode='cloak_cape', smooth_iters=14)
        arm_ids5 = {vg.index for vg in ck_o.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'clavicle'))}
        vg_sp5_c = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
        vg_cl5 = {s: (ck_o.vertex_groups.get(f'clavicle_{s}') or ck_o.vertex_groups.new(name=f'clavicle_{s}')) for s in ('l', 'r')}
        vg_ua5 = {s: (ck_o.vertex_groups.get(f'upperarm_{s}') or ck_o.vertex_groups.new(name=f'upperarm_{s}')) for s in ('l', 'r')}
        ua_z5 = float(jpos['upperarm_l'].z)
        for vc5 in ck_o.data.vertices:
            wp5 = [(g.group, float(g.weight)) for g in vc5.groups if g.group not in arm_ids5 and g.weight > 1e-5]
            tw5 = sum(w for _, w in wp5)
            for g in list(vc5.groups): ck_o.vertex_groups[g.group].remove([vc5.index])
            ax5, vz5 = abs(float(vc5.co.x) - sp_x5), float(vc5.co.z)
            # Blend subtle clavicle lift ONLY (0.0 upperarm weight so 150deg Overhead NEVER pulls triangular green armpit fins!)
            w_sh = min(max((vz5 - (ua_z5 - 0.06)) / 0.10, 0.0), 1.0) * min(max((ax5 - 0.07) / 0.11, 0.0), 1.0) * (1.0 if float(vc5.co.y) < sp_y5 + 0.10 else 0.35)
            sd5 = 'l' if float(vc5.co.x) >= sp_x5 else 'r'
            w_cl, w_ua = 0.52 * w_sh, 0.0
            rem5 = max(0.0, 1.0 - w_cl - w_ua)
            if tw5 > 1e-5:
                for gi, wn in wp5: ck_o.vertex_groups[gi].add([vc5.index], (wn / tw5) * rem5, 'REPLACE')
            else:
                vg_sp5_c.add([vc5.index], rem5, 'REPLACE')
            if w_cl > 1e-4: vg_cl5[sd5].add([vc5.index], w_cl, 'REPLACE')
            if w_ua > 1e-4: vg_ua5[sd5].add([vc5.index], w_ua, 'REPLACE')
        if ck_o is ren_o and clasp_start < len(ck_o.data.vertices):
            vg_s5 = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
            for vi in range(clasp_start, len(ck_o.data.vertices)):
                for vg in ck_o.vertex_groups:
                    vg.remove([vi])
                vg_s5.add([vi], 1.0, 'REPLACE')

    wc.transfer_multibuild_morphs_from_body(sim_o, b_master, clearance_m=0.0065)
    rh.enforce_cloak_aline_morphs(sim_o, jpos); rh.regularize_morph_deltas(sim_o, iters=14)
    m_5 = wc.transfer_multibuild_morphs_from_body(ren_o, b_master, clearance_m=0.0065)
    rh.enforce_cloak_aline_morphs(ren_o, jpos, vert_limit=clasp_start); rh.regularize_morph_deltas(ren_o, iters=6)
    clasp_skip = set(range(clasp_start, len(ren_o.data.vertices)))

    # Clear cloak collar & resting hood cleanly outside ALL 9 updated `(M, F)` heads & necks
    ah.enforce_all_build_body_clearance(ren_o, b_master, min_clearance_m=0.0080, include_basis=True, z_bounds=(neck_z5 - 0.24, neck_z5 + 0.08), skip_verts=clasp_skip, head_obj=head_obj_5)
    ah.enforce_all_build_body_clearance(sim_o, b_master, min_clearance_m=0.0080, include_basis=True, z_bounds=(neck_z5 - 0.24, neck_z5 + 0.08), head_obj=head_obj_5)
    if head_obj_5 is not None:
        am.enforce_all_build_head_clearance(ren_o, head_obj_5, min_clearance_m=0.0070, z_min=neck_z5 - 0.14)
        am.enforce_all_build_head_clearance(sim_o, head_obj_5, min_clearance_m=0.0070, z_min=neck_z5 - 0.14)

    # Gentle lower-drape fairing & 21°-posed `g01` sleeve clearance (sleek `7.5 mm`, zero shoulder inflation)
    for ck_cu5, v_lim5 in ((sim_o, len(sim_o.data.vertices)), (ren_o, clasp_start)):
        adj_dr5: list[list[int]] = [[] for _ in range(v_lim5)]
        for e_d5 in ck_cu5.data.edges:
            if e_d5.vertices[0] < v_lim5 and e_d5.vertices[1] < v_lim5:
                adj_dr5[e_d5.vertices[0]].append(e_d5.vertices[1]); adj_dr5[e_d5.vertices[1]].append(e_d5.vertices[0])
        b_ck5 = ck_cu5.data.shape_keys.key_blocks['Basis']
        lower_dr5 = [i for i in range(v_lim5) if float(b_ck5.data[i].co.z) < pel_z5 + 0.14 and adj_dr5[i]]
        for bnm5 in all_keys:
            if (kb5 := ck_cu5.data.shape_keys.key_blocks.get(bnm5)) is None: continue
            for _ in range(20):
                nxt_l5 = {}
                for i in lower_dr5:
                    avg_l = sum((kb5.data[j].co for j in adj_dr5[i]), Vector()) / float(len(adj_dr5[i]))
                    nxt_l5[i] = Vector((kb5.data[i].co.x * 0.85 + avg_l.x * 0.15, kb5.data[i].co.y * 0.60 + avg_l.y * 0.40, kb5.data[i].co.z))
                for i, co_l in nxt_l5.items(): kb5.data[i].co = co_l
            if bnm5 == 'Basis':
                for i in range(v_lim5): ck_cu5.data.vertices[i].co = kb5.data[i].co.copy()
        ck_cu5.data.update()
        # Fair rear/outer shoulder mantle BEFORE host clearance (`z > ua_z - 0.26`, skipping lowered hood) -> silky smooth shoulders & ZERO cream/vest poke!
        hood_skip5 = ren_hood if ck_cu5 is ren_o else set()
        sh_fair5 = [i for i in range(v_lim5) if i not in hood_skip5 and adj_dr5[i] and float(b_ck5.data[i].co.z) > float(jpos['upperarm_l'].z) - 0.26 and (float(b_ck5.data[i].co.y) > sp_y5 + 0.005 or abs(float(b_ck5.data[i].co.x) - sp_x5) > 0.11)]
        for bnm5f in all_keys:
            if (kb5f := ck_cu5.data.shape_keys.key_blocks.get(bnm5f)) is None: continue
            for _ in range(10):
                nxt_s5 = {i: kb5f.data[i].co.lerp(sum((kb5f.data[j].co for j in adj_dr5[i]), Vector()) / float(len(adj_dr5[i])), 0.42) for i in sh_fair5}
                for i, co_s in nxt_s5.items(): kb5f.data[i].co = co_s
            if bnm5f == 'Basis':
                for i in sh_fair5: ck_cu5.data.vertices[i].co = kb5f.data[i].co.copy()
        ck_cu5.data.update()
        # Re-clear smooth faired mantle cleanly outside `host_g01`, `host_g02` & 21°-lowered `o21_5` arms (`0` shoulder poke-through!)
        sk_c5 = clasp_skip if ck_cu5 is ren_o else set()
        wm.clear_morphs_host(ck_cu5, host_g01, min_clr=0.0125, skip_v=sk_c5, include_basis=True, smooth_iters=4)
        wm.clear_morphs_host(ck_cu5, host_g02, min_clr=0.0140, skip_v=sk_c5, include_basis=True, smooth_iters=4)
        tmp_21 = ck_cu5.copy(); tmp_21.data = ck_cu5.data.copy(); tmp_21.shape_key_clear(); bpy.context.collection.objects.link(tmp_21)
        for vi_2 in range(len(tmp_21.data.vertices)): tmp_21.data.vertices[vi_2].co = b_ck5.data[vi_2].co.copy()
        tmp_21.data.update()
        du.clear_mesh_outside_surface(tmp_21, o21_5, min_clearance_m=0.0115, max_search_m=0.070, smooth_iters=4, z_bounds=(pel_z5 + 0.04, neck_z5 + 0.04))
        for vi_2 in range(v_lim5):
            if (d21 := tmp_21.data.vertices[vi_2].co - b_ck5.data[vi_2].co).length > 1e-5:
                for kb_2 in ck_cu5.data.shape_keys.key_blocks: kb_2.data[vi_2].co += d21
                ck_cu5.data.vertices[vi_2].co = b_ck5.data[vi_2].co.copy()
        bpy.data.objects.remove(tmp_21, do_unlink=True)
        # Non-shrinking post-clearance shoulder fairing: smooths rear vertical shoulder creases (`clay_b`) & rounds outer wing flare (`wf_M100-F000`)!
        for bnm5p in all_keys:
            if (kb5p := ck_cu5.data.shape_keys.key_blocks.get(bnm5p)) is None: continue
            for _ in range(12):
                nxt_p5 = {}
                for i in sh_fair5:
                    pc = kb5p.data[i].co; pa = sum((kb5p.data[j].co for j in adj_dr5[i]), Vector()) / float(len(adj_dr5[i]))
                    cand = pc.lerp(pa, 0.44); rc = math.hypot(pc.x - sp_x5, pc.y - sp_y5); ra = math.hypot(cand.x - sp_x5, cand.y - sp_y5)
                    # Preserve top-shoulder Z height (`z > ua_z - 0.04`) & radial floor (`|x| < 0.255`) so smoothing NEVER drops cloak into `g01` shoulders!
                    z_out = max(cand.z, pc.z) if float(pc.z) > float(jpos['upperarm_l'].z) - 0.04 else cand.z
                    if ra < rc and abs(float(pc.x) - sp_x5) < 0.255 and rc > 0.04:
                        ux, uy = (cand.x - sp_x5) / max(ra, 1e-4), (cand.y - sp_y5) / max(ra, 1e-4)
                        cand = Vector((sp_x5 + ux * rc, sp_y5 + uy * rc, z_out))
                    else:
                        cand = Vector((cand.x, cand.y, z_out))
                    nxt_p5[i] = cand
                for i, co_p in nxt_p5.items(): kb5p.data[i].co = co_p
            if bnm5p == 'Basis':
                for i in sh_fair5: ck_cu5.data.vertices[i].co = kb5p.data[i].co.copy()
        ck_cu5.data.update()
    bpy.data.objects.remove(o21_5, do_unlink=True)

    # Guarantee lean `M000_F000`, `M050_F050` & all builds keep cloak collar cleanly proud (`-Y` & radial neck) of `g01`, `g02`, `b_master` & `head_obj_5`!
    def _tris(o):
        o.data.calc_loop_triangles(); return [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in o.data.loop_triangles]
    g1_tr5, g2_tr5, bm_tr5, hd_tr5 = _tris(host_g01), _tris(host_g02), _tris(b_master), (_tris(head_obj_5) if head_obj_5 is not None else [])
    b_ren5 = ren_o.data.shape_keys.key_blocks['Basis']
    f_col5 = [i for i in range(clasp_start) if float(b_ren5.data[i].co.y) < sp_y5 + 0.045 and float(b_ren5.data[i].co.z) > neck_z5 - 0.22]
    b_mw5, h_mw5 = b_master.matrix_world, (head_obj_5.matrix_world if head_obj_5 is not None else None)
    for bnm5c in all_keys:
        kb5c, kb1c, kb2c = (o.data.shape_keys.key_blocks.get(bnm5c) for o in (ren_o, host_g01, host_g02))
        if kb5c is None or kb1c is None or kb2c is None: continue
        kbb = b_master.data.shape_keys.key_blocks.get(bnm5c) if b_master.data.shape_keys else None
        bvhs_c = [BVHTree.FromPolygons([pt.co[:] for pt in kb1c.data], g1_tr5, all_triangles=True), BVHTree.FromPolygons([pt.co[:] for pt in kb2c.data], g2_tr5, all_triangles=True), BVHTree.FromPolygons([(b_mw5 @ pt.co)[:] for pt in (kbb.data if kbb else b_master.data.vertices)], bm_tr5, all_triangles=True)]
        if head_obj_5 is not None and hd_tr5:
            kbh = head_obj_5.data.shape_keys.key_blocks.get(bnm5c) if head_obj_5.data.shape_keys else None
            bvhs_c.append(BVHTree.FromPolygons([(h_mw5 @ pt.co)[:] for pt in (kbh.data if kbh else head_obj_5.data.vertices)], hd_tr5, all_triangles=True))
        for vi5 in f_col5:
            p5 = kb5c.data[vi5].co
            if bnm5c == 'M000_F000' and abs(float(b_ren5.data[vi5].co.x) - sp_x5) < 0.155:
                t_k = min(max((float(b_ren5.data[vi5].co.z) - (neck_z5 - 0.22)) / 0.08, 0.0), 1.0)
                kb5c.data[vi5].co = p5.lerp(b_ren5.data[vi5].co, t_k * t_k * (3.0 - 2.0 * t_k)); p5 = kb5c.data[vi5].co
            ys_f = [float(h.y) for bvh_x in bvhs_c if (h := bvh_x.ray_cast(Vector((p5.x, -0.55, p5.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]) is not None]
            if ys_f and float(p5.y) > min(ys_f) - 0.0145: p5.y = min(ys_f) - 0.0145
            # Bounded radial neck-column push (`<= 12 mm`, `nn.z > -0.20` -> 0 `M050_F050` collarbone spike explosion!)
            if float(p5.z) > neck_z5 - 0.10 and abs(float(p5.x) - sp_x5) < 0.175:
                clr_nh = 0.0160 if ('F050' in bnm5c or 'F100' in bnm5c) else 0.0135
                for bvh_nh in bvhs_c[2:]:
                    ln, nn, _, dn = bvh_nh.find_nearest(p5[:])
                    if ln is not None and nn is not None and dn < 0.030 and float(nn.z) > -0.20:
                        gap_nh = float((p5 - ln).dot(nn))
                        if gap_nh < clr_nh:
                            p5 += nn * min(clr_nh - gap_nh, 0.012)
                kb5c.data[vi5].co = p5
        # Fair collar ring 8 passes AFTER neck push so `M050_F050` & heavy builds stay silky smooth (0 spikes!)
        adj_c5 = [[] for _ in range(clasp_start)]
        for e_c5 in ren_o.data.edges:
            if e_c5.vertices[0] < clasp_start and e_c5.vertices[1] < clasp_start:
                adj_c5[e_c5.vertices[0]].append(e_c5.vertices[1]); adj_c5[e_c5.vertices[1]].append(e_c5.vertices[0])
        for _ in range(8):
            nxt_c5 = {}
            for vi5 in f_col5:
                if adj_c5[vi5]:
                    avg_5 = sum((kb5c.data[nb].co for nb in adj_c5[vi5]), Vector()) / float(len(adj_c5[vi5]))
                    nxt_c5[vi5] = kb5c.data[vi5].co.lerp(avg_5, 0.42)
            for vi5, co5 in nxt_c5.items():
                kb5c.data[vi5].co = co5
        for vi5 in range(clasp_start):
            p5 = kb5c.data[vi5].co
            if (vi5 in f_col5) or (vi5 not in ren_hood and float(p5.z) > float(jpos['upperarm_l'].z) - 0.08 and abs(float(p5.x) - sp_x5) < 0.185 and float(p5.y) < sp_y5 + 0.015):
                ys_f2 = [float(h.y) for bvh_x in bvhs_c if (h := bvh_x.ray_cast(Vector((p5.x, -0.55, p5.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]) is not None]
                if ys_f2 and float(p5.y) > min(ys_f2) - 0.0180:
                    p5.y = min(ys_f2) - 0.0180
        # Post-fairing `+Z` & outward-normal shoulder/nape ceiling over `host_g01`/`host_g02` -> 0 vest specks or nape tips!
        for vi5 in range(clasp_start):
            p5 = kb5c.data[vi5].co
            if vi5 in ren_hood:
                if float(p5.z) > neck_z5 - 0.045 and abs(float(p5.x) - sp_x5) < 0.145:
                    zs_h = [float(h.z) for bvh_x in bvhs_c[:2] if (h := bvh_x.ray_cast(Vector((p5.x, p5.y, neck_z5 + 0.25)), Vector((0.0, 0.0, -1.0)), 0.45)[0]) is not None]
                    if zs_h and float(p5.z) < max(zs_h) + 0.0135 and (max(zs_h) - float(p5.z)) < 0.055:
                        p5.z = max(zs_h) + 0.0135; kb5c.data[vi5].co = p5
                continue
            if float(p5.z) > float(jpos['upperarm_l'].z) - 0.09 and abs(float(p5.x) - sp_x5) < 0.255:
                zs_s = [float(h.z) for bvh_x in bvhs_c[:2] if (h := bvh_x.ray_cast(Vector((p5.x, p5.y, neck_z5 + 0.30)), Vector((0.0, 0.0, -1.0)), 0.50)[0]) is not None]
                if zs_s and float(p5.z) < max(zs_s) + 0.0205 and (max(zs_s) - float(p5.z)) < 0.085:
                    p5.z = max(zs_s) + 0.0205
                for bvh_x in bvhs_c[:2]:
                    ls, ns, _, ds = bvh_x.find_nearest(p5[:])
                    if ls is not None and ns is not None and ds < 0.024 and float(ns.z) > 0.10:
                        gap_s = float((p5 - ls).dot(ns))
                        if gap_s < 0.0185: p5 += ns * min(0.0185 - gap_s, 0.016)
                kb5c.data[vi5].co = p5
        if bnm5c == 'Basis':
            for vi5 in range(clasp_start): ren_o.data.vertices[vi5].co = kb5c.data[vi5].co.copy()
    rh.pin_g05_clasp_to_collar_all_builds(ren_o, clasp_start, jpos, host_g02=host_g02)
    ren_o.data.calc_loop_triangles()
    wool_tris5 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in ren_o.data.loop_triangles if lt.vertices[0] < clasp_start and lt.vertices[1] < clasp_start and lt.vertices[2] < clasp_start]
    if wool_tris5 and clasp_start < len(ren_o.data.vertices):
        for kb_cl in ren_o.data.shape_keys.key_blocks:
            bvh_w5 = BVHTree.FromPolygons([pt.co[:] for pt in kb_cl.data], wool_tris5, all_triangles=True)
            cl_pts = [kb_cl.data[iv].co for iv in range(clasp_start, len(ren_o.data.vertices))]
            cl_z = sum(float(p.z) for p in cl_pts) / float(len(cl_pts))
            cl_max_y = max(float(p.y) for p in cl_pts)
            w_hits = [float(hw.y) for dx_w in (-0.024, -0.012, 0.0, 0.012, 0.024) for dz_w in (-0.016, 0.0, 0.016) if (hw := bvh_w5.ray_cast(Vector((sp_x5 + dx_w, -0.55, cl_z + dz_w)), Vector((0.0, 1.0, 0.0)), 0.65)[0]) is not None]
            if w_hits:
                dy_seat = (min(w_hits) - 0.0035) - cl_max_y
                for iv_cl in range(clasp_start, len(ren_o.data.vertices)):
                    kb_cl.data[iv_cl].co.y += dy_seat
                    if kb_cl.name == 'Basis': ren_o.data.vertices[iv_cl].co = kb_cl.data[iv_cl].co.copy()
    ren_o.data.update()
    rh.build_cloak_over_plate_morph(ren_o, out_dir.parent / 'fullplate' / 'p01_torso_plate.blend', rig, jpos, clasp_start, hood_v_set=ren_hood)
    m_5.append('over_plate')

    for o_usd, nm_u in ((sim_o, 'g05_cloak_sim.usd'), (ren_o, 'g05_cloak_render.usd')):
        bpy.ops.object.select_all(action='DESELECT'); o_usd.select_set(True); bpy.context.view_layer.objects.active = o_usd
        bpy.ops.wm.usd_export(filepath=str(out_dir / nm_u), selected_objects_only=True)
    wc.export_ue5_skeletal_fbx([sim_o], rig, out_dir / 'SK_g05_CloakSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_o], rig, out_dir / 'SK_g05_CloakRender.fbx', body_obj=b_master)
    sim_tris, ren_tris, ren_mats = wm.tri_count(sim_o), wm.tri_count(ren_o), [m.name for m in ren_o.data.materials]
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g05_hooded_cloak.blend'))
    anim_fbx = wm.export_relaxed_stand_setA_anim(body_fbx, out_dir / 'Anim_RelaxedStand_SetA.fbx')
    receipt['g05'] = {
        'simTris': sim_tris, 'renderTris': ren_tris, 'hasVertexColorPinMask': True,
        'pinnedSimVerts': len(pin_vs), 'freeSimVerts': len(free_vs),
        'pinnedFraction': round(len(pin_vs) / max(len(pin_vs) + len(free_vs), 1), 4),
        'materialSlots': ren_mats, 'morphs': m_5, 'uvAudit': uv_5, 'maps': maps_5,
        'simUsd': (out_dir / 'g05_cloak_sim.usd').as_posix(), 'renderUsd': (out_dir / 'g05_cloak_render.usd').as_posix(),
        'simFbx': (out_dir / 'SK_g05_CloakSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_g05_CloakRender.fbx').as_posix(),
        'relaxedStandSetAAnimFbx': anim_fbx,
    }
    return receipt


def clear_forearm_cuffs_all_builds(
    g01,
    b_master,
    jpos: dict,
    *,
    cuff_lip_v0: int,
    cuff_lip_v1: int,
    min_clr: float = 0.0115,
) -> None:
    """Radially clear `g01` sleeves & inner cuff lips around `(lowerarm -> hand)` across all 9 `(M, F)` builds."""
    if g01.data.shape_keys is None or b_master.data.shape_keys is None:
        return
    sp_x = float(jpos['pelvis'].x)
    b_master.data.calc_loop_triangles()
    b_all_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw = b_master.matrix_world
    g_kbs, b_kbs = g01.data.shape_keys.key_blocks, b_master.data.shape_keys.key_blocks
    n_gv = len(g01.data.vertices)
    vg_lip_g = g01.vertex_groups.get('lip_return')
    lip_set_g = {v.index for v in g01.data.vertices if vg_lip_g and any(g.group == vg_lip_g.index and g.weight > 0.1 for g in v.groups)}
    for bname in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        gkb = g_kbs.get(bname)
        if gkb is None:
            continue
        bkb = b_kbs.get(bname)
        if bkb is None and bname == 'M050_F100':
            kb0, kb1 = b_kbs.get('M000_F100'), b_kbs.get('M100_F100')
            if kb0 is None or kb1 is None:
                continue
            b_pts = np.array([(b_mw @ (0.5 * (kb0.data[i].co + kb1.data[i].co)))[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        elif bkb is not None:
            b_pts = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        else:
            continue
        for sd in ('l', 'r'):
            is_l = sd == 'l'
            p_la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
            p_ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
            ax = p_ha - p_la
            sl2 = max(float(np.dot(ax, ax)), 1e-6)
            bv_s = {
                i for i in range(len(b_pts))
                if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.24
                and 0.38 <= float(np.dot(b_pts[i] - p_la, ax) / sl2) <= 1.06
            }
            b_tris = [t for t in b_all_tris if t[0] in bv_s or t[1] in bv_s or t[2] in bv_s]
            if not b_tris:
                continue
            bvh_arm = BVHTree.FromPolygons(b_pts.tolist(), b_tris, all_triangles=True)
            for vi in range(n_gv):
                pt = np.array(gkb.data[vi].co[:], dtype=np.float64)
                if ((pt[0] >= sp_x) != is_l) or abs(pt[0] - sp_x) < 0.26:
                    continue
                u = float(np.dot(pt - p_la, ax) / sl2)
                if u < 0.45 or u > 1.05:
                    continue
                cp = p_la + ax * min(max(u, 0.0), 1.0)
                rv = pt - cp
                rn = float(np.linalg.norm(rv))
                if rn < 1e-4: continue
                rdir = rv / rn; is_lip = (cuff_lip_v0 <= vi < cuff_lip_v1) or (vi in lip_set_g)
                wt_d = min(max((u - 0.72) / 0.14, 0.0), 1.0)
                req_clr = 0.0045 if is_lip else (min_clr * (1.0 - wt_d) + 0.0090 * wt_d)
                hs = bvh_arm.ray_cast((cp + rdir * 0.095).tolist(), (-rdir).tolist(), 0.095)
                r_req, r_snug = rn, rn
                if hs[0] is not None:
                    r_sk = float(np.dot(np.array(hs[0][:], dtype=np.float64) - cp, rdir))
                    r_req = max(r_req, r_sk + req_clr)
                    if u > 0.62:
                        ws = min(max((u - 0.62) / 0.20, 0.0), 1.0); ws = ws * ws * (3.0 - 2.0 * ws)
                        r_snug = rn * (1.0 - ws) + min(rn, r_sk + (0.0045 if is_lip else 0.0092)) * ws
                lb, nb, _, db = bvh_arm.find_nearest(pt.tolist())
                if lb is not None and nb is not None and db < 0.028:
                    lp, nv = np.array(lb[:], dtype=np.float64), np.array(nb[:], dtype=np.float64)
                    nv /= max(float(np.linalg.norm(nv)), 1e-8)
                    if float(np.dot(pt - lp, nv)) < req_clr:
                        r_req = max(r_req, float(np.linalg.norm((lp + nv * req_clr) - cp)))
                r_final = max(r_snug, r_req)
                if abs(r_final - rn) > 1e-5:
                    new_v = Vector((cp + rdir * r_final).tolist())
                    gkb.data[vi].co = new_v
                    if bname == 'Basis': g01.data.vertices[vi].co = new_v
    g01.data.update()


fair_g02_shoulders_and_sculpt_3d_quilt = wm.fair_g02_shoulders_and_sculpt_3d_quilt

