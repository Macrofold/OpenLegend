#!/usr/bin/env python3
"""Lower-body & cloak builders (`g04` Boots, `g03` Trousers, `g05` Hooded Cloak) from Gate 1 4K Meshy donors.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm locked `ue5-character-v2` rest space):
  - `g04` (`SK_g04_ScoutBoots`): loads native mirrored 2K `g04_boots_gate1` (folded cuff, ankle strap + outer brass
    buckle, lug outsole) with `0` post-bake UV extrusion, `min Z = 0.000`, and rigid-foot + smooth-calf 9-build sizing.
  - `g03` (`SK_g03_Trousers`): opens solid watertight waist & ankle end-caps cleanly from `g03_trousers_gate1`,
    applies Set-B dark charcoal-walnut herringbone tweed weave over baked donor 3D folds/knee-panels/pockets, and
    builds strictly `L`/`R`-isolated `tucked_in_boots` bloused ankle gathers across all 9 `(M, F)` builds.
  - `g05` (`SK_g05_CloakRender` & `SK_g05_CloakSim`): loads watertight voxel-sealed `g05_cloak_gate1`, preserves
    natural wavy undulating bottom hem, deep vertical organ-pipe flutes, lowered rear hood, and intact brass throat
    ring-pin clasp (`100% spine_05`), with flush shoulder seating (`0` football-pad inflation, `0` flat hem cut).
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import garment_body
import ue5_armor_clearance as ac_clr
import ue5_armor_helpers as ah
import ue5_armor_maps as am
import ue5_donor_upgrade as du
import ue5_rig_hygiene as rh
import ue5_wardrobe_core as wc
import ue5_wardrobe_templates as wt
import ue5_wayfarer_maps as wm


def _outward_shell_copy(src_obj, cx: float, cy: float, max_abs_x: float | None = None):
    """Copy `src_obj` keeping ONLY radially outward-facing triangles."""
    cp = src_obj.copy()
    cp.data = src_obj.data.copy()
    cp.shape_key_clear()
    bpy.context.collection.objects.link(cp)
    bm = bmesh.new()
    bm.from_mesh(cp.data)
    bm.normal_update()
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
        bm.to_mesh(cp.data)
        cp.data.update()
    bm.free()
    return cp


def _open_trouser_waist_and_ankle_caps(g03) -> int:
    """Cleanly delete closed watertight Meshy waist top-cap & ankle bottom-cap faces on `g03_trousers_gate1`."""
    bm = bmesh.new()
    bm.from_mesh(g03.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    zs = [float(v.co.z) for v in bm.verts]
    z_min, z_max = min(zs), max(zs)
    drop = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if float(fc.z) > z_max - 0.028 and float(f.normal.z) > 0.52:
            drop.append(f)
        elif float(fc.z) < z_min + 0.025 and float(f.normal.z) < -0.52:
            drop.append(f)
    if drop and len(drop) < len(bm.faces) - 100:
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.normal_update()
        bm.to_mesh(g03.data)
        g03.data.update()
    bm.free()
    return len(drop)


def _derive_single_layer_cloak_sim(ren_o, sp_x: float, sp_y: float, ua_z: float) -> bpy.types.Object:
    """Derive clean single-layer outer `SK_g05_HoodedCloak_SimProxy` from `ren_o` keeping collar/hood solid."""
    sim_o = ren_o.copy()
    sim_o.data = ren_o.data.copy()
    sim_o.name = 'SK_g05_HoodedCloak_SimProxy'
    bpy.context.collection.objects.link(sim_o)
    bm = bmesh.new()
    bm.from_mesh(sim_o.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    # Keep upper collar/hood solid (`z >= ua_z - 0.06`), strip inward-facing back wall on hanging drape below!
    drop_in = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if float(fc.z) >= ua_z - 0.06:
            continue
        rad = Vector((float(fc.x) - sp_x, float(fc.y) - sp_y, 0.0))
        if rad.length > 0.04 and float(f.normal.dot(rad.normalized())) < -0.18:
            drop_in.append(f)
    if drop_in and len(drop_in) < len(bm.faces) - 200:
        bmesh.ops.delete(bm, geom=drop_in, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.normal_update()
        bm.to_mesh(sim_o.data)
        sim_o.data.update()
    bm.free()
    for p in sim_o.data.polygons:
        p.use_smooth = True
    return sim_o


def build_g03_g04_g05(body_fbx: Path, out_dir: Path, head_fbx: Path | None = None, gate1_dir: Path = wm.GATE1_WAYFARER) -> dict:
    """Build `SK_g04_ScoutBoots`, `SK_g03_Trousers`, `SK_g05_Cloak*`, and `Anim_RelaxedStand_SetA.fbx`."""
    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {}
    all_keys = tuple(dict.fromkeys(('Basis', *wc.CORNER_BUILDS)))
    non_basis = tuple(dict.fromkeys(wc.CORNER_BUILDS))

    # 3) SK_g04_ScoutBoots FIRST (so `g03` tucks inside the exact `g04` boot cuff)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_4, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    g04 = wm.load_blend_objs(gate1_dir / 'g04_boots_gate1.blend', ('g04_boots',))['g04_boots']
    g04.name = 'SK_g04_ScoutBoots'
    sp_x4, z_ft4 = float(jpos['pelvis'].x), float(jpos['foot_l'].z)
    ac_clr.align_footwear_to_body_leg(g04, b_posed_4, jpos, foot_pad_m=0.0062, shaft_pad_m=0.0052)
    min_z4 = min(v.co.z for v in g04.data.vertices)
    for v in g04.data.vertices:
        v.co.z = max(0.0, v.co.z - min_z4)
    g04.data.update()
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0038, max_search_m=0.036, smooth_iters=1, z_bounds=(0.022, 0.55), max_push_m=0.014)

    maps_4 = wm.export_wayfarer_gate1_maps(
        'g04_boots', 'g04_Leather', tex_dir, kind='g04_boots', macro_name='g04', macro_crop=(0.06, 0.08, 0.58), gate1_dir=gate1_dir,
    )
    m_boot = wm.fresh_mat('MI_g04_BootLeather')
    wm.wire_cycles_preview_mat(m_boot, maps_4)
    g04.data.materials.clear()
    g04.data.materials.append(m_boot)
    for p in g04.data.polygons:
        p.material_index, p.use_smooth = 0, True

    uv_4 = garment_bake.check_contiguous_uv_charts(g04, max_islands=84, min_fill=0.45, mirrored_uv=True)
    ah.transfer_body_weights_exact(g04, b_posed_4, rig, smooth_iters=1)
    rh.fold_unposed_helper_weights(g04, rig, strict_lr_x=True, mid_x=sp_x4, preserve_all_rig_bones=True)
    m_4 = wc.transfer_multibuild_morphs_from_body(g04, b_master, clearance_m=0.0040, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)

    # Preserve rigid sole/instep + clean ankle/calf scaling across all 9 `(M, F)` builds
    b_kb4 = g04.data.shape_keys.key_blocks['Basis']
    b_mw4 = b_master.matrix_world
    b_p0 = np.array([(b_mw4 @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    for bn4 in non_basis:
        kb4 = g04.data.shape_keys.key_blocks.get(bn4)
        bkb4 = b_master.data.shape_keys.key_blocks.get(bn4) if b_master.data.shape_keys else None
        if kb4 is None:
            continue
        b_p1 = np.array([(b_mw4 @ pt.co)[:] for pt in bkb4.data], dtype=np.float64) if bkb4 else b_p0
        for sd4 in ('l', 'r'):
            is_l4 = sd4 == 'l'
            ft_ids4 = [i for i, pt in enumerate(b_kb4.data) if float(pt.co.z) < z_ft4 + 0.045 and ((float(pt.co.x) >= sp_x4) == is_l4)]
            if not ft_ids4:
                continue
            d_med4 = Vector((float(np.median([kb4.data[i].co.x - b_kb4.data[i].co.x for i in ft_ids4])), float(np.median([kb4.data[i].co.y - b_kb4.data[i].co.y for i in ft_ids4])), 0.0))
            sc_ft4 = 1.18 if 'F100' in bn4 else (1.09 if 'F050' in bn4 else (1.04 if 'M100' in bn4 else 1.015))
            fm0 = ((b_p0[:, 0] >= sp_x4) == is_l4) & (b_p0[:, 2] <= z_ft4 + 0.02)
            fm1 = ((b_p1[:, 0] >= sp_x4) == is_l4) & (b_p1[:, 2] <= z_ft4 + 0.02)
            sc_z4 = float(np.clip((float(np.percentile(b_p1[fm1, 2], 99)) + 0.006) / max(float(np.percentile(b_p0[fm0, 2], 99)), 0.04), 1.0, 1.22)) if (np.any(fm0) and np.any(fm1)) else 1.0
            ft_cx = float(np.mean([b_kb4.data[i].co.x for i in ft_ids4]))
            ft_cy = float(np.mean([b_kb4.data[i].co.y for i in ft_ids4]))
            for i in ft_ids4:
                p0_4 = b_kb4.data[i].co
                kb4.data[i].co = Vector((ft_cx + (p0_4.x - ft_cx) * sc_ft4 + d_med4.x, ft_cy + (p0_4.y - ft_cy) * sc_ft4 + d_med4.y, max(0.0, float(p0_4.z) * sc_z4)))
            for i, pt in enumerate(b_kb4.data):
                zb4 = float(pt.co.z)
                if ((float(pt.co.x) >= sp_x4) == is_l4) and (z_ft4 + 0.045) <= zb4 < (z_ft4 + 0.165):
                    t4 = (zb4 - (z_ft4 + 0.045)) / 0.120
                    w4 = t4 * t4 * (3.0 - 2.0 * t4)
                    p_rg4 = Vector((ft_cx + (pt.co.x - ft_cx) * sc_ft4 + d_med4.x, ft_cy + (pt.co.y - ft_cy) * sc_ft4 + d_med4.y, pt.co.z))
                    kb4.data[i].co = p_rg4.lerp(kb4.data[i].co, w4)
    z_top4 = max(float(pt.co.z) for pt in b_kb4.data)
    sole_skip4 = {i for i, pt in enumerate(b_kb4.data) if float(pt.co.z) < 0.048 or float(pt.co.z) > z_top4 - 0.090}
    ah.enforce_all_build_body_clearance(g04, b_master, min_clearance_m=0.0055, compression_weights={'compress_calf_boot': 1.0}, include_basis=False, ground_sole_zero=True, smooth_iters=4, skip_verts=sole_skip4, max_push_m=0.016)
    cp_4 = garment_body.build_mutable_clip_proxy(g04, b_posed_4, rim_inset_m=0.036, name='SM_g04_ClipProxy')
    wc.export_ue5_static_fbx(cp_4, out_dir / 'SM_g04_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g04], rig, out_dir / 'SK_g04_ScoutBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g04_scout_boots.blend'))
    receipt['g04'] = {
        'tris': wm.tri_count(g04), 'materialSlots': [m.name for m in g04.data.materials],
        'morphs': m_4, 'uvAudit': uv_4, 'maps': maps_4,
        'fbx': (out_dir / 'SK_g04_ScoutBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g04_ClipProxy.fbx').as_posix(),
    }

    # 4) SK_g03_Trousers — open waist/ankle caps, Set-B herringbone tweed over baked 3D folds & bloused `tucked_in_boots`
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_3, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.8})
    g03 = wm.load_blend_objs(gate1_dir / 'g03_trousers_gate1.blend', ('g03_trousers',))['g03_trousers']
    g03.name = 'SK_g03_Trousers'
    sp_x3, sp_y3, pel_z3 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    n_cap = _open_trouser_waist_and_ankle_caps(g03)
    print(f'  [g03] opened {n_cap} closed waist/ankle end-cap faces cleanly', flush=True)
    ac_clr.align_leg_armor_to_body_axis(g03, b_posed_3, jpos)
    du.clear_mesh_outside_surface(g03, b_posed_3, min_clearance_m=0.0045, max_search_m=0.045, smooth_iters=1)

    maps_3 = wm.export_wayfarer_gate1_maps(
        'g03_trousers', 'g03_Twill', tex_dir, kind='g03_trousers', macro_name='g03', macro_crop=(0.05, 0.08, 0.68), gate1_dir=gate1_dir,
    )
    m_tw = wm.fresh_mat('MI_g03_Twill')
    wm.wire_cycles_preview_mat(m_tw, maps_3)
    g03.data.materials.clear()
    g03.data.materials.append(m_tw)
    for p in g03.data.polygons:
        p.material_index, p.use_smooth = 0, True

    uv_3 = garment_bake.check_contiguous_uv_charts(g03, max_islands=44, min_fill=0.45)
    ah.transfer_body_weights_exact(g03, b_posed_3, rig, smooth_iters=3)
    rh.fold_unposed_helper_weights(g03, rig, strict_lr_x=True, mid_x=sp_x3, preserve_all_rig_bones=True)
    wc.transfer_multibuild_morphs_from_body(g03, b_master, clearance_m=0.0075, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0})
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0085, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0}, include_basis=True, smooth_iters=2)

    host_g01_3 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    rh.clamp_covered_waistband_inside_host(g03, host_g01_3, b_master, jpos)
    host_g01_3.data.calc_loop_triangles()
    g1_tr3 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g01_3.data.loop_triangles]
    kb_b3_init = g03.data.shape_keys.key_blocks['Basis']
    for bnm3 in all_keys:
        kb3_c = g03.data.shape_keys.key_blocks.get(bnm3)
        kb1_c = host_g01_3.data.shape_keys.key_blocks.get(bnm3) if host_g01_3.data.shape_keys else None
        if kb3_c is None or kb1_c is None:
            continue
        bvh_g1_k = BVHTree.FromPolygons([pt.co[:] for pt in kb1_c.data], g1_tr3, all_triangles=True)
        for i3h in range(len(kb3_c.data)):
            p3h = kb3_c.data[i3h].co
            if float(kb_b3_init.data[i3h].co.z) > (pel_z3 - 0.26):
                rad3h = Vector((float(p3h.x) - sp_x3, float(p3h.y) - sp_y3, 0.0))
                if rad3h.length > 0.04:
                    rd3h = rad3h.normalized()
                    c3h = Vector((sp_x3, sp_y3, float(p3h.z)))
                    hg1 = bvh_g1_k.ray_cast(c3h + rd3h * 0.50, -rd3h, 0.48)[0]
                    if hg1 is not None:
                        r_l3 = max(0.055, float((hg1 - c3h).dot(rd3h)) - 0.016)
                        if rad3h.length > r_l3:
                            p3h.x, p3h.y = c3h.x + rd3h.x * r_l3, c3h.y + rd3h.y * r_l3
                            if bnm3 == 'Basis':
                                g03.data.vertices[i3h].co.x, g03.data.vertices[i3h].co.y = p3h.x, p3h.y
    bpy.data.objects.remove(host_g01_3, do_unlink=True)
    rh.regularize_morph_deltas(g03, iters=8)
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0075, compression_weights={'compress_thigh_tuck': 1.0}, include_basis=False, smooth_iters=2, z_bounds=(0.0, pel_z3 - 0.26))

    # Strictly L/R-isolated `tucked_in_boots` morph: soft bloused ankle folds resting right above `g04` top cuff,
    # smoothly tapering inside each boot shaft across Basis and every `(M, F)` build!
    host_g04_sk = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',), keep_shape_keys=True)['SK_g04_ScoutBoots']
    z_cuff = max(float(v.co.z) for v in host_g04_sk.data.vertices)
    host_g04_sk.data.calc_loop_triangles()
    g4_l_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x >= sp_x3]
    g4_r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x < sp_x3]
    kb_b3 = g03.data.shape_keys.key_blocks['Basis']
    sk_tk3 = g03.shape_key_add(name='tucked_in_boots', from_mix=False)
    bvh4_l0 = BVHTree.FromPolygons([v.co[:] for v in host_g04_sk.data.vertices], g4_l_tris, all_triangles=True)
    bvh4_r0 = BVHTree.FromPolygons([v.co[:] for v in host_g04_sk.data.vertices], g4_r_tris, all_triangles=True)
    for iv, pt_b in enumerate(kb_b3.data):
        pt = pt_b.co.copy()
        z = float(pt.z)
        is_l = float(pt.x) >= sp_x3
        ctr = wt._leg_axis_point(z, jpos, 'l' if is_l else 'r')
        rad = Vector((pt.x - ctr.x, pt.y - ctr.y, 0.0))
        if rad.length > 0.018:
            rdir = rad.normalized()
            if (z_cuff - 0.005) < z < (z_cuff + 0.135):
                dz_c = z - z_cuff
                tilt = 0.007 * float(rdir.y) + (0.004 if is_l else -0.004) * float(rdir.x)
                u = dz_c + tilt
                blouse = (
                    0.0080 * math.exp(-((u - 0.022) / 0.016) ** 2)
                    - 0.0032 * math.exp(-((u - 0.048) / 0.013) ** 2)
                    + 0.0055 * math.exp(-((u - 0.074) / 0.016) ** 2)
                )
                w_env = min(max((dz_c + 0.004) / 0.016, 0.0), 1.0) * min(max((0.135 - dz_c) / 0.028, 0.0), 1.0)
                pt.x += rdir.x * (blouse * w_env)
                pt.y += rdir.y * (blouse * w_env)
            if z < z_cuff + 0.015:
                hit = (bvh4_l0 if is_l else bvh4_r0).ray_cast(ctr + rdir * 0.18, -rdir, 0.18)[0]
                if hit is not None:
                    r_lim = max(0.020, float((hit - ctr).dot(rdir)) - 0.014)
                    if rad.length > r_lim:
                        pt.x, pt.y = ctr.x + rdir.x * r_lim, ctr.y + rdir.y * r_lim
        sk_tk3.data[iv].co = pt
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
            p_eval = kb3_m.data[i3].co + (sk_tk3.data[i3].co - kb_b3.data[i3].co)
            is_l3 = float(kb_b3.data[i3].co.x) >= sp_x3
            ctr3 = wt._leg_axis_point(float(p_eval.z), jpos, 'l' if is_l3 else 'r')
            rad3 = Vector((p_eval.x - ctr3.x, p_eval.y - ctr3.y, 0.0))
            if rad3.length > 0.018:
                rdir3 = rad3.normalized()
                hit4 = (bvh4_l if is_l3 else bvh4_r).ray_cast(ctr3 + rdir3 * 0.22, -rdir3, 0.22)[0]
                if hit4 is not None:
                    r_lim4 = max(0.018, float((hit4 - ctr3).dot(rdir3)) - 0.016)
                    if rad3.length > r_lim4:
                        rn3 = rad3.length * (1.0 - w_in) + r_lim4 * w_in
                        kb3_m.data[i3].co += Vector((ctr3.x + rdir3.x * rn3 - p_eval.x, ctr3.y + rdir3.y * rn3 - p_eval.y, 0.0))
    bpy.data.objects.remove(host_g04_sk, do_unlink=True)

    cp_3 = garment_body.build_mutable_clip_proxy(g03, b_posed_3, rim_inset_m=0.008, name='SM_g03_ClipProxy')
    wc.export_ue5_static_fbx(cp_3, out_dir / 'SM_g03_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g03], rig, out_dir / 'SK_g03_Trousers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g03_trousers.blend'))
    receipt['g03'] = {
        'tris': wm.tri_count(g03), 'materialSlots': [m.name for m in g03.data.materials],
        'morphs': [kb.name for kb in g03.data.shape_keys.key_blocks if kb.name != 'Basis'],
        'uvAudit': uv_3, 'maps': maps_3, 'fbx': (out_dir / 'SK_g03_Trousers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g03_ClipProxy.fbx').as_posix(),
    }

    # 5) SK_g05_CloakRender & SK_g05_CloakSim — intact 4K voxel-sealed donor (wavy hem, flutes, hood, brass ring-pin clasp!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    h_fbx5 = head_fbx if (head_fbx and head_fbx.is_file()) else body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, b_posed_5, jpos, head_obj_5 = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=h_fbx5 if h_fbx5.is_file() else None,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    host_g02 = wm.load_blend_objs(out_dir / 'g02_scout_vest.blend', ('SK_g02_ScoutVest',), keep_shape_keys=True)['SK_g02_ScoutVest']
    sp_x5, sp_y5, neck_z5, pel_z5 = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    ua_z5 = float(jpos['upperarm_l'].z)
    ua_x5 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))

    # Create 21°-lowered `g01` reference so cloak clears relaxed arms flush without shoulder inflation
    g01_p21 = host_g01.copy(); g01_p21.data = host_g01.data.copy(); bpy.context.collection.objects.link(g01_p21)
    g01_p21.parent = rig; g01_p21.matrix_parent_inverse = rig.matrix_world.inverted(); g01_p21.modifiers.new('Arm21_5', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    mw_inv5 = rig.matrix_world.inverted()
    for bn5, dy5 in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        if (pb5 := rig.pose.bones.get(bn5)) is not None:
            rw5 = rig.matrix_world @ pb5.bone.matrix_local
            pb5.matrix = mw_inv5 @ (Matrix.Translation(rw5.translation) @ (Matrix.Rotation(math.radians(dy5), 3, 'Y') @ rw5.to_3x3()).to_4x4())
    bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
    me21_5 = bpy.data.meshes.new_from_object(g01_p21.evaluated_get(bpy.context.evaluated_depsgraph_get())); me21_5.transform(g01_p21.matrix_world)
    o21_5 = bpy.data.objects.new('_g01_posed21_5', me21_5); bpy.context.collection.objects.link(o21_5)
    for pb5 in rig.pose.bones:
        pb5.matrix_basis.identity()
    bpy.context.view_layer.update(); bpy.data.objects.remove(g01_p21, do_unlink=True)

    ren_o = wm.load_blend_objs(gate1_dir / 'g05_cloak_gate1.blend', ('g05_cloak',))['g05_cloak']
    ren_o.name = 'SK_g05_HoodedCloak_Render'

    # Open natively-baked `g05_cloak_gate1` (`lapelOpenRad=0.0` -> ZERO black bake blotches, ZERO mushroom shelf!)
    # along its OWN measured per-Z asymmetric ellipse `(ax(z), ay_front(z), ay_back(z))` via strictly monotonic
    # bijection -> front lapels normalize to `r_e ~ 1.0`, opening cleanly to `96 deg` behind & outside BOTH sleeves!
    # Exact measured brass ring-pin center in `g05_cloak_gate1.blend`: `X=[-0.028..+0.026], Y=[-0.130..-0.101], Z=[1.641..1.696]`
    # (`center Z = 1.668 == neck_z5 - 0.082`, since `neck_01` is at `1.750 m` on `ue5-character-v2`!).
    clasp_pt_y5, clasp_pt_z5 = -0.115, neck_z5 - 0.082
    pts5_raw = np.array([v.co[:] for v in ren_o.data.vertices], dtype=np.float64)
    z_lo5, z_hi5 = float(pts5_raw[:, 2].min()), float(pts5_raw[:, 2].max())
    z_knots5 = np.linspace(z_lo5, z_hi5, 24)
    ax_k5, ayf_k5, ayb_k5 = [], [], []
    for zk in z_knots5:
        sl = pts5_raw[np.abs(pts5_raw[:, 2] - zk) < 0.055]
        if len(sl) >= 12:
            ax_k5.append(max(float(np.percentile(np.abs(sl[:, 0] - sp_x5), 98)), 0.12))
            dy_sl = sl[:, 1] - sp_y5
            fr_sl, bk_sl = -dy_sl[dy_sl < 0.0], dy_sl[dy_sl >= 0.0]
            ayf_k5.append(max(float(np.percentile(fr_sl, 96)) if len(fr_sl) >= 6 else 0.12, 0.08))
            ayb_k5.append(max(float(np.percentile(bk_sl, 98)) if len(bk_sl) >= 6 else 0.16, 0.10))
        else:
            ax_k5.append(ax_k5[-1] if ax_k5 else 0.24)
            ayf_k5.append(ayf_k5[-1] if ayf_k5 else 0.12)
            ayb_k5.append(ayb_k5[-1] if ayb_k5 else 0.16)
    ax_k5, ayf_k5, ayb_k5 = np.asarray(ax_k5), np.asarray(ayf_k5), np.asarray(ayb_k5)
    for vc in ren_o.data.vertices:
        zi = float(vc.co.z)
        dx, dy = float(vc.co.x) - sp_x5, float(vc.co.y) - sp_y5
        ax_z = float(np.interp(zi, z_knots5, ax_k5))
        ayf_z = float(np.interp(zi, z_knots5, ayf_k5))
        ayb_z = float(np.interp(zi, z_knots5, ayb_k5))
        ay_in = ayf_z if dy < 0.0 else ayb_z
        ux, vy = dx / ax_z, dy / ay_in
        r_e = math.hypot(ux, vy)
        if r_e < 0.10: continue
        # Anchor the exact measured circular brass ring-pin clasp (`±2.8 cm` around `(0, -0.113, 1.674)` -> `< 5.6 cm` 100% rigid!)
        d_clasp = math.hypot(dx, abs(zi - clasp_pt_z5), abs(dy - (clasp_pt_y5 - sp_y5)) * 0.45)
        cl_r0 = 0.062 if dy < -0.020 else 0.050
        wc5 = min(max((d_clasp - cl_r0) / 0.068, 0.0), 1.0); wc5 = wc5 * wc5 * (3.0 - 2.0 * wc5)
        w_hd = 1.0 - min(max((zi - (neck_z5 + 0.005)) / 0.050, 0.0), 1.0); w_hd = w_hd * w_hd * (3.0 - 2.0 * w_hd)
        w_op = wc5 * w_hd
        phi_e = math.atan2(ux, -vy); aphi_e = abs(phi_e)
        # Strictly monotonic bijection opening front slit smoothly to `96 deg` (`sin(96 deg) = 0.995` -> full native width!)
        phi_open = 1.68 * w_op
        phi_new = math.copysign(phi_open + (math.pi - phi_open) * (aphi_e / math.pi), phi_e) if aphi_e > 1e-5 else 0.0
        r_e_new = min(r_e, 1.0 + (r_e - 1.0) * 0.40) if r_e > 1.0 else r_e
        arm_w = min(max((neck_z5 - 0.04 - zi) / 0.34, 0.0), 1.0); arm_w = arm_w * arm_w * (3.0 - 2.0 * arm_w)
        ax_eff = ax_z * (1.0 + 0.075 * arm_w * w_op)
        cos_n = math.cos(phi_new)
        ay_out = ayf_z if cos_n > 0.0 else ayb_z
        vc.co.x = sp_x5 + ax_eff * r_e_new * math.sin(phi_new)
        # Shift opened front-edge curtain cleanly `+5.2 cm` behind the 21-deg sleeve centerline (zero front bicep overlap!)
        vc.co.y = sp_y5 - ay_out * r_e_new * cos_n + 0.052 * w_op * max(0.0, 1.0 - abs(phi_new - 1.68) / 1.45)
    # Smoothly diffused +Z shoulder dome lift over `host_g02` & `o21_5` top shoulders (10 rings -> ZERO leather peek!)
    n_c5 = len(ren_o.data.vertices)
    adj5: list[list[int]] = [[] for _ in range(n_c5)]
    for e5 in ren_o.data.edges:
        adj5[e5.vertices[0]].append(e5.vertices[1]); adj5[e5.vertices[1]].append(e5.vertices[0])
    host_g02.data.calc_loop_triangles(); o21_5.data.calc_loop_triangles()
    p2_s, p1_s = [v.co[:] for v in host_g02.data.vertices], [v.co[:] for v in o21_5.data.vertices]
    t2_s = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g02.data.loop_triangles]
    t1_s = [[lt.vertices[0] + len(p2_s), lt.vertices[1] + len(p2_s), lt.vertices[2] + len(p2_s)] for lt in o21_5.data.loop_triangles if abs(float(o21_5.data.polygons[lt.polygon_index].center.x) - sp_x5) < 0.25]
    bvh_top5 = BVHTree.FromPolygons(p2_s + p1_s, t2_s + t1_s, all_triangles=True)
    dz5 = np.zeros(n_c5, dtype=np.float64)
    dy5 = np.zeros(n_c5, dtype=np.float64)
    t1_all = [[lt.vertices[0] + len(p2_s), lt.vertices[1] + len(p2_s), lt.vertices[2] + len(p2_s)] for lt in o21_5.data.loop_triangles]
    bvh_back5 = BVHTree.FromPolygons(p2_s + p1_s, t2_s + t1_all, all_triangles=True)
    for vi5, vc in enumerate(ren_o.data.vertices):
        if float(vc.co.z) > ua_z5 - 0.06 and abs(float(vc.co.x) - sp_x5) < 0.28:
            hz = bvh_top5.ray_cast((vc.co.x, vc.co.y, vc.co.z - 0.022), (0.0, 0.0, 1.0), 0.070)[0]
            if hz is not None and (dz_c := float(hz.z - vc.co.z)) > -0.024:
                dz5[vi5] = min(dz_c + 0.026, 0.048)
        # Clear rear cloak smoothly backward (+Y) over 21-deg sleeve backs (`y > sp_y5 - 0.04`) -> ZERO white sleeve poke in back/side!
        if float(vc.co.y) > sp_y5 - 0.040 and 1.25 < float(vc.co.z) < 1.72 and abs(float(vc.co.x) - sp_x5) < 0.36:
            hb = bvh_back5.ray_cast((vc.co.x, vc.co.y - 0.020, vc.co.z), (0.0, 1.0, 0.0), 0.095)[0]
            if hb is not None and (dy_c := float(hb.y - vc.co.y)) > -0.018:
                dy5[vi5] = min(dy_c + 0.022, 0.065)
    if np.any(dz5 > 1e-4) or np.any(dy5 > 1e-4):
        sm_z5, sm_y5 = dz5.copy(), dy5.copy()
        for it5 in range(12):
            nxt_z5, nxt_y5 = sm_z5.copy(), sm_y5.copy()
            for vi5 in range(n_c5):
                if adj5[vi5]:
                    blz = 0.35 * sm_z5[vi5] + 0.65 * float(np.mean([sm_z5[nb] for nb in adj5[vi5]]))
                    bly = 0.35 * sm_y5[vi5] + 0.65 * float(np.mean([sm_y5[nb] for nb in adj5[vi5]]))
                    nxt_z5[vi5] = max(dz5[vi5], blz) if it5 < 6 else blz
                    nxt_y5[vi5] = max(dy5[vi5], bly) if it5 < 6 else bly
            sm_z5, sm_y5 = nxt_z5, nxt_y5
        for vi5 in range(n_c5):
            if sm_z5[vi5] > 1e-4:
                ren_o.data.vertices[vi5].co.z += float(sm_z5[vi5])
            if sm_y5[vi5] > 1e-4:
                ren_o.data.vertices[vi5].co.y += float(sm_y5[vi5])
    ren_o.data.update()

    # Smooth gravity curtain offset (never a localized mid-back sine bubble!): keeps rear profile straight to hem!
    g2_y_back = max((float(v.co.y) for v in host_g02.data.vertices if abs(v.co.x - sp_x5) < 0.16 and 1.14 < v.co.z < 1.42), default=sp_y5 + 0.15)
    g5_bk_ys = [float(v.co.y) for v in ren_o.data.vertices if abs(v.co.x - sp_x5) < 0.09 and 1.16 < v.co.z < 1.42 and float(v.co.y) > sp_y5 + 0.11]
    g5_y_bk = float(np.percentile(g5_bk_ys, 20)) if len(g5_bk_ys) >= 12 else sp_y5 + 0.17
    dy_bk_need = min(max(0.0, (g2_y_back + 0.014) - g5_y_bk), 0.028)
    if dy_bk_need > 1e-4:
        for vc in ren_o.data.vertices:
            ax_c, vz_c = abs(float(vc.co.x) - sp_x5), float(vc.co.z)
            if float(vc.co.y) > sp_y5 + 0.08 and ax_c < 0.28 and vz_c < 1.58:
                t_hang = min(max((1.58 - vz_c) / 0.22, 0.0), 1.0)
                w_bk = (t_hang * t_hang * (3.0 - 2.0 * t_hang)) * max(0.0, 1.0 - ax_c / 0.28)
                vc.co.y += dy_bk_need * w_bk
        ren_o.data.update()

    # Flush shoulder & collar clearance over 21-deg lowered `o21_5` & `g02` vest (NEVER 40-deg raised A-pose deltoids,
    # which inflated hovering shoulder wings outside `|x| = 0.18` when arms lowered in `Set A`!)
    g01_out5 = _outward_shell_copy(o21_5, sp_x5, sp_y5, max_abs_x=0.185)
    g02_out5 = _outward_shell_copy(host_g02, sp_x5, sp_y5, max_abs_x=0.275)
    du.clear_mesh_outside_surface(ren_o, g02_out5, min_clearance_m=0.0140, max_search_m=0.055, smooth_iters=2, max_push_m=0.026)
    du.clear_mesh_outside_surface(ren_o, g01_out5, min_clearance_m=0.0105, max_search_m=0.050, smooth_iters=1, max_push_m=0.022)
    bpy.data.objects.remove(g01_out5, do_unlink=True)
    bpy.data.objects.remove(g02_out5, do_unlink=True)
    # Tuck lower front lapel smoothly behind `g01` side skirt hem (`z < 1.18`) & gently open thin lapel edge (+1.5 mm)
    for vc in ren_o.data.vertices:
        if float(vc.co.z) < 1.22 and float(vc.co.y) < sp_y5 + 0.055:
            w_hem = min(max((1.22 - float(vc.co.z)) / 0.16, 0.0), 1.0) * min(max((sp_y5 + 0.055 - float(vc.co.y)) / 0.06, 0.0), 1.0)
            vc.co.y += 0.022 * w_hem
    ren_o.data.update()
    for v5 in ren_o.data.vertices:
        if float(v5.co.z) < 1.28 and float(v5.co.y) < sp_y5 + 0.038:
            v5.co += v5.normal * 0.0015
    ren_o.data.update()
    # Keep outer back wool wall >= 4.0 mm outside inner back lining (zero deleted faces -> preserves 46 native UV islands
    # and never pushes inner wall inward into g02 cloth colliders, while eliminating back-wall z-fighting streaks!).
    ren_o.data.calc_loop_triangles()
    pts_ck = [v.co[:] for v in ren_o.data.vertices]
    in_tris_ck = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in ren_o.data.loop_triangles
        if 0.45 < float(ren_o.data.polygons[lt.polygon_index].center.z) < 1.66
        and float(ren_o.data.polygons[lt.polygon_index].center.y) > sp_y5 + 0.055
        and float(ren_o.data.polygons[lt.polygon_index].normal.y) < -0.20
    ]
    if in_tris_ck:
        bvh_in_ck = BVHTree.FromPolygons(pts_ck, in_tris_ck, all_triangles=True)
        n_ck = len(ren_o.data.vertices)
        d_sep = np.zeros(n_ck, dtype=np.float64)
        out_dirs: dict[int, Vector] = {}
        is_out_v = [False] * n_ck
        for vi_c, vc_c in enumerate(ren_o.data.vertices):
            if 0.45 < float(vc_c.co.z) < 1.66 and float(vc_c.co.y) > sp_y5 + 0.055 and float(vc_c.normal.y) > 0.15:
                is_out_v[vi_c] = True
                od = Vector((float(vc_c.normal.x) * 0.45, max(float(vc_c.normal.y), 0.45), 0.0)).normalized()
                out_dirs[vi_c] = od
                hi_c = bvh_in_ck.ray_cast(vc_c.co - od * 0.010, od, 0.025)[0]
                if hi_c is not None:
                    need_c = float((hi_c - vc_c.co).dot(od)) + 0.0042
                    if need_c > 0.0:
                        d_sep[vi_c] = min(need_c, 0.015)
        if np.any(d_sep > 1e-5):
            sm_sep = d_sep.copy()
            for it_s in range(6):
                nxt_s = sm_sep.copy()
                for vi_c in out_dirs:
                    nbs_o = [nb for nb in adj5[vi_c] if is_out_v[nb]]
                    if nbs_o:
                        bl_s = 0.40 * sm_sep[vi_c] + 0.60 * float(np.mean([sm_sep[nb] for nb in nbs_o]))
                        nxt_s[vi_c] = max(d_sep[vi_c], bl_s) if it_s < 3 else bl_s
                sm_sep = nxt_s
            for vi_c, od in out_dirs.items():
                if sm_sep[vi_c] > 1e-5:
                    ren_o.data.vertices[vi_c].co += od * float(sm_sep[vi_c])
            ren_o.data.update()

    maps_5 = wm.export_wayfarer_gate1_maps(
        'g05_cloak', 'g05_CloakWool', tex_dir, kind='g05_cloak', macro_name='g05', macro_crop=(0.06, 0.06, 0.62), gate1_dir=gate1_dir,
    )
    m_cwool = wm.fresh_mat('MI_g05_CloakWool')
    wm.wire_cycles_preview_mat(m_cwool, maps_5)
    ren_o.data.materials.clear()
    ren_o.data.materials.append(m_cwool)
    for p in ren_o.data.polygons:
        p.material_index, p.use_smooth = 0, True

    sim_o = _derive_single_layer_cloak_sim(ren_o, sp_x5, sp_y5, ua_z5)
    sim_o.data.materials.clear()
    sim_o.data.materials.append(m_cwool)

    uv_5 = garment_bake.check_contiguous_uv_charts(ren_o, max_islands=48, min_fill=0.40)

    # Narrow collar/clasp/hood MaxDistance=0 pin on `sim_o` (freely draping outer shoulders & wavy bottom hem!)
    z_sim_lo = min(float(v.co.z) for v in sim_o.data.vertices)
    z_pin_cut = ua_z5 - 0.045
    ca_s = sim_o.data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    pin_vs, free_vs = set(), set()
    for poly in sim_o.data.polygons:
        for li in poly.loop_indices:
            vi = sim_o.data.loops[li].vertex_index
            p_s = sim_o.data.vertices[vi].co
            is_collar_anchor = (float(p_s.z) >= z_pin_cut) and (abs(float(p_s.x) - sp_x5) <= 0.132 or (float(p_s.y) > sp_y5 + 0.06 and abs(float(p_s.x) - sp_x5) <= 0.155))
            md = 0.0 if is_collar_anchor else min(max((z_pin_cut - float(p_s.z)) / max(z_pin_cut - z_sim_lo, 1e-4), 0.05), 1.0) * 0.88
            ca_s.data[li].color = (md, md, md, 1.0)
            (pin_vs if md < 0.02 else free_vs).add(vi)

    # Skin `sim_o` & `ren_o`: 0.0 upperarm weight, subtle clavicle shoulder lift, and 100% rigid `spine_05` on brass throat clasp!
    for ck_o in (sim_o, ren_o):
        wc.skin_ue5_garment(ck_o, b_posed_5, rig, jpos, mode='cloak_cape', smooth_iters=10)
        arm_ids5 = {vg.index for vg in ck_o.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'clavicle'))}
        vg_sp5_c = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
        vg_cl5 = {s: (ck_o.vertex_groups.get(f'clavicle_{s}') or ck_o.vertex_groups.new(name=f'clavicle_{s}')) for s in ('l', 'r')}
        for vc5 in ck_o.data.vertices:
            ax5, vy5, vz5 = abs(float(vc5.co.x) - sp_x5), float(vc5.co.y), float(vc5.co.z)
            # Lock throat brass ring-pin clasp & immediate collar bridge strictly 100% to `spine_05`
            if ax5 < 0.055 and vy5 < sp_y5 - 0.04 and (neck_z5 - 0.145) < vz5 < (neck_z5 + 0.02):
                for g in list(vc5.groups):
                    ck_o.vertex_groups[g.group].remove([vc5.index])
                vg_sp5_c.add([vc5.index], 1.0, 'REPLACE')
                continue
            wp5 = [(g.group, float(g.weight)) for g in vc5.groups if g.group not in arm_ids5 and g.weight > 1e-5]
            tw5 = sum(w for _, w in wp5)
            for g in list(vc5.groups):
                ck_o.vertex_groups[g.group].remove([vc5.index])
            w_sh = min(max((vz5 - (ua_z5 - 0.06)) / 0.10, 0.0), 1.0) * min(max((ax5 - 0.07) / 0.11, 0.0), 1.0) * (1.0 if vy5 < sp_y5 + 0.10 else 0.35)
            sd5 = 'l' if float(vc5.co.x) >= sp_x5 else 'r'
            w_cl = 0.44 * w_sh
            rem5 = max(0.0, 1.0 - w_cl)
            if tw5 > 1e-5:
                for gi, wn in wp5:
                    ck_o.vertex_groups[gi].add([vc5.index], (wn / tw5) * rem5, 'REPLACE')
            else:
                vg_sp5_c.add([vc5.index], rem5, 'REPLACE')
            if w_cl > 1e-4:
                vg_cl5[sd5].add([vc5.index], w_cl, 'REPLACE')

    # Multi-build 9-build morphs + clean per-build clearance over `g01`, `g02`, `b_master` & `head_obj_5` (preserving wavy hem!)
    wc.transfer_multibuild_morphs_from_body(sim_o, b_master, clearance_m=0.0060)
    rh.enforce_cloak_aline_morphs(sim_o, jpos)
    rh.regularize_morph_deltas(sim_o, iters=8)
    m_5 = wc.transfer_multibuild_morphs_from_body(ren_o, b_master, clearance_m=0.0060)
    rh.enforce_cloak_aline_morphs(ren_o, jpos)
    rh.regularize_morph_deltas(ren_o, iters=6)

    for ck_cu in (sim_o, ren_o):
        ah.enforce_all_build_body_clearance(ck_cu, b_master, min_clearance_m=0.0070, include_basis=True, z_bounds=(neck_z5 - 0.24, neck_z5 + 0.08), head_obj=head_obj_5)
        if head_obj_5 is not None:
            am.enforce_all_build_head_clearance(ck_cu, head_obj_5, min_clearance_m=0.0065, z_min=neck_z5 - 0.14)
        wm.clear_morphs_host(ck_cu, host_g01, min_clr=0.0105, include_basis=False, smooth_iters=1, max_abs_x=0.178)
        wm.clear_morphs_host(ck_cu, host_g02, min_clr=0.0145, include_basis=True, smooth_iters=2, max_abs_x=0.240)
        # Ensure rear cloak stays >= 18 mm behind `host_g02` waist buckles on ALL 9 builds via smooth shift (0 wall crush!)
        host_g02.data.calc_loop_triangles()
        g2_tr5 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g02.data.loop_triangles]
        for bnm5b in all_keys:
            kb5b = ck_cu.data.shape_keys.key_blocks.get(bnm5b)
            kb2b = host_g02.data.shape_keys.key_blocks.get(bnm5b) if host_g02.data.shape_keys else None
            if kb5b is None or kb2b is None:
                continue
            g2_bk = max((float(pt.co.y) for pt in kb2b.data if abs(float(pt.co.x) - sp_x5) < 0.18 and 1.12 < float(pt.co.z) < 1.44), default=sp_y5 + 0.15)
            g5_ys_b = [float(pt.co.y) for pt in kb5b.data if abs(float(pt.co.x) - sp_x5) < 0.10 and 1.14 < float(pt.co.z) < 1.42 and float(pt.co.y) > sp_y5 + 0.11]
            g5_bk = float(np.percentile(g5_ys_b, 20)) if len(g5_ys_b) >= 12 else sp_y5 + 0.18
            dy_b = min(max(0.0, (g2_bk + 0.014) - g5_bk), 0.032)
            if dy_b > 1e-4:
                for vi5b in range(len(kb5b.data)):
                    p5b = kb5b.data[vi5b].co
                    if float(p5b.y) > sp_y5 + 0.08 and abs(float(p5b.x) - sp_x5) < 0.28 and float(p5b.z) < 1.58:
                        t_hb = min(max((1.58 - float(p5b.z)) / 0.22, 0.0), 1.0)
                        w_b = (t_hb * t_hb * (3.0 - 2.0 * t_hb)) * max(0.0, 1.0 - abs(float(p5b.x) - sp_x5) / 0.28)
                        p5b.y += dy_b * w_b
                        if bnm5b == 'Basis':
                            ck_cu.data.vertices[vi5b].co.y = p5b.y
        ck_cu.data.update()
    clasp_start = wm.polish_g05_shoulders_clasp_and_back(ren_o, sim_o, host_g02, maps_5, jpos, host_g01_21=o21_5)
    bpy.data.objects.remove(o21_5, do_unlink=True)
    # Run 3D surface-normal outer-over-inner shell separation AFTER shoulder polish so ZERO inner-wall faces ever cross
    # outside `SK_g05_CloakRender`'s curved shoulders or vertical back flutes (`0` dark crescents on `NEW V2 CLAY BACK`!)
    for ck_cu in (sim_o, ren_o):
        lim_v = clasp_start if ck_cu is ren_o else len(ck_cu.data.vertices)
        in_tr5, out_tr5, out_bk5, in_bk5 = [], [], set(), set()
        for p5 in ck_cu.data.polygons:
            if any(vi >= lim_v for vi in p5.vertices): continue
            c5p = p5.center
            if float(c5p.y) > sp_y5 + 0.020 and float(c5p.z) < neck_z5 + 0.08:
                r5 = Vector((float(c5p.x) - sp_x5, float(c5p.y) - sp_y5, 0.0))
                out_d = float(p5.normal.x * r5.x + p5.normal.y * r5.y) / max(float(r5.length), 1e-4)
                if float(p5.normal.y) < -0.10:
                    in_bk5.update(p5.vertices)
                    for k5 in range(1, len(p5.vertices) - 1): in_tr5.append([p5.vertices[0], p5.vertices[k5], p5.vertices[k5 + 1]])
                elif (float(p5.normal.y) > 0.10) or (out_d > 0.20) or (float(c5p.z) > ua_z5 + 0.08 and float(p5.normal.z) > 0.35):
                    out_bk5.update(p5.vertices)
                    for k5 in range(1, len(p5.vertices) - 1): out_tr5.append([p5.vertices[0], p5.vertices[k5], p5.vertices[k5 + 1]])
        pure_out5 = out_bk5 - in_bk5
        # Include every inner-lining vertex (even on shoulder fold edges where `vn.y < -0.05`)
        inner_pull5 = {vi for vi in in_bk5 if float(ck_cu.data.vertices[vi].normal.y) < -0.05}
        if pure_out5 and out_tr5 and in_tr5 and ck_cu.data.shape_keys is not None:
            n_ck = len(ck_cu.data.vertices)
            adj_o5: list[list[int]] = [[] for _ in range(n_ck)]
            for e5o in ck_cu.data.edges:
                if e5o.vertices[0] in pure_out5 and e5o.vertices[1] in pure_out5:
                    adj_o5[e5o.vertices[0]].append(e5o.vertices[1]); adj_o5[e5o.vertices[1]].append(e5o.vertices[0])
            for bnm5i in all_keys:
                kb5i = ck_cu.data.shape_keys.key_blocks.get(bnm5i)
                if kb5i is None: continue
                # 1) Pull any protruding inner-lining vertex strictly `-5.5 mm` inside outer shell along 3D outer normal & `-Y`
                # (displace strictly along normal `no5` — NEVER snap tangential coords to `lo5`, which collapses cloth edges to 0.0 mm!)
                bvh_o5 = BVHTree.FromPolygons([pt.co[:] for pt in kb5i.data], out_tr5, all_triangles=True)
                for vi5i in inner_pull5:
                    p5i = kb5i.data[vi5i].co.copy(); chg = False
                    lo5, no5, _, do5 = bvh_o5.find_nearest(p5i[:])
                    if lo5 is not None and no5 is not None and do5 < 0.042:
                        sd5 = float((p5i - lo5).dot(no5))
                        if sd5 > -0.0050:
                            p5i -= no5 * min(sd5 + 0.0055, 0.022); chg = True
                    ho5 = bvh_o5.ray_cast((p5i.x, p5i.y + 0.045, p5i.z), (0.0, -1.0, 0.0), 0.095)[0]
                    if ho5 is not None and float(p5i.y) > float(ho5.y) - 0.0050:
                        p5i.y = float(ho5.y) - 0.0055; chg = True
                    if chg:
                        kb5i.data[vi5i].co = p5i
                        if bnm5i == 'Basis': ck_cu.data.vertices[vi5i].co = p5i.copy()
                # 2) Gently push outer shell `+5.5 mm` behind any remaining inner-wall face (diffused over 6 rings)
                bvh_i5 = BVHTree.FromPolygons([pt.co[:] for pt in kb5i.data], in_tr5, all_triangles=True)
                dy_o5 = np.zeros(n_ck, dtype=np.float64)
                for vi5i in pure_out5:
                    p5i = kb5i.data[vi5i].co
                    hi5 = bvh_i5.ray_cast((p5i.x, p5i.y + 0.032, p5i.z), (0.0, -1.0, 0.0), 0.050)[0]
                    if hi5 is not None and (float(hi5.y) + 0.0055) > float(p5i.y):
                        dy_o5[vi5i] = min((float(hi5.y) + 0.0055) - float(p5i.y), 0.022)
                if np.any(dy_o5 > 1e-4):
                    sm_o = dy_o5.copy()
                    for it_o in range(6):
                        nxt_o = sm_o.copy()
                        for vi5i in pure_out5:
                            if adj_o5[vi5i]:
                                bl_o = 0.40 * sm_o[vi5i] + 0.60 * float(np.mean([sm_o[nb] for nb in adj_o5[vi5i]]))
                                nxt_o[vi5i] = max(dy_o5[vi5i], bl_o) if it_o < 3 else bl_o
                        sm_o = nxt_o
                    for vi5i in pure_out5:
                        if sm_o[vi5i] > 1e-4:
                            kb5i.data[vi5i].co.y += float(sm_o[vi5i])
                            if bnm5i == 'Basis': ck_cu.data.vertices[vi5i].co.y = kb5i.data[vi5i].co.y
            ck_cu.data.update()

    rh.build_cloak_over_plate_morph(ren_o, out_dir.parent / 'fullplate' / 'p01_torso_plate.blend', rig, jpos, clasp_start)
    uv_5 = garment_bake.check_contiguous_uv_charts(ren_o, max_islands=48, min_fill=0.40)
    m_5.append('over_plate')

    for o_usd, nm_u in ((sim_o, 'g05_cloak_sim.usd'), (ren_o, 'g05_cloak_render.usd')):
        bpy.ops.object.select_all(action='DESELECT')
        o_usd.select_set(True)
        bpy.context.view_layer.objects.active = o_usd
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
    min_clr: float = 0.0085,
) -> None:
    """Radially clear `g01` sleeves & wrists around `(lowerarm -> hand)` across all 9 `(M, F)` builds."""
    if g01.data.shape_keys is None or b_master.data.shape_keys is None:
        return
    sp_x = float(jpos['pelvis'].x)
    b_master.data.calc_loop_triangles()
    b_all_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw = b_master.matrix_world
    g_kbs, b_kbs = g01.data.shape_keys.key_blocks, b_master.data.shape_keys.key_blocks
    n_gv = len(g01.data.vertices)
    for bname in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        gkb, bkb = g_kbs.get(bname), b_kbs.get(bname)
        if gkb is None or bkb is None:
            continue
        b_pts = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        for sd in ('l', 'r'):
            is_l = sd == 'l'
            p_la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
            p_ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
            ax = p_ha - p_la
            sl2 = max(float(np.dot(ax, ax)), 1e-6)
            bv_s = {
                i for i in range(len(b_pts))
                if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.24
                and 0.35 <= float(np.dot(b_pts[i] - p_la, ax) / sl2) <= 1.06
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
                if u < 0.42 or u > 1.08:
                    continue
                cp = p_la + ax * min(max(u, 0.0), 1.0)
                rv = pt - cp
                rn = float(np.linalg.norm(rv))
                if rn < 1e-4:
                    continue
                rdir = rv / rn
                w_fade = min(max((u - 0.42) / 0.16, 0.0), 1.0)
                w_fade = w_fade * w_fade * (3.0 - 2.0 * w_fade)
                hs = bvh_arm.ray_cast((cp + rdir * 0.095).tolist(), (-rdir).tolist(), 0.095)
                r_req = rn
                if hs[0] is not None:
                    r_req = max(r_req, float(np.dot(np.array(hs[0][:], dtype=np.float64) - cp, rdir)) + min_clr)
                lb, nb, _, db = bvh_arm.find_nearest(pt.tolist())
                if lb is not None and nb is not None and db < 0.025:
                    lp, nv = np.array(lb[:], dtype=np.float64), np.array(nb[:], dtype=np.float64)
                    nv /= max(float(np.linalg.norm(nv)), 1e-8)
                    if float(np.dot(pt - lp, nv)) < min_clr:
                        r_req = max(r_req, float(np.linalg.norm((lp + nv * min_clr) - cp)))
                r_out = rn + (r_req - rn) * w_fade
                if abs(r_out - rn) > 1e-5:
                    new_v = Vector((cp + rdir * r_out).tolist())
                    gkb.data[vi].co = new_v
                    if bname == 'Basis':
                        g01.data.vertices[vi].co = new_v
    g01.data.update()
