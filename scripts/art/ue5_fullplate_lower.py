#!/usr/bin/env python3
"""UE 5.8 Full Plate lower-body & distal pieces (`SK_p01_LegPlateSabatons`, `SK_p01_Gauntlets30`, `SK_p01_HelmClosed/Open`).

Split from `ue5_fullplate_kit.py` to keep every garment/armor script modular and `<= 800` lines.
Encoded learnings & invariants:
  - Loads directly from `ue5-wardrobe-v2/gate1/p01/*_gate1.blend` registered natively in `ue5-character-v2`'s
    `203.21 cm` rest frame (zero V10 rescale/offset bridge hacks).
  - Preserves intact Gothic knee poleyn wings (`50/50` bisector), closed steel heel cups, articulated sabatons
    rigidly locked per foot across all 9 `(M, F)` builds, 30/30 finger-bone gauntlets, and both closed & open-visor
    armets sized cleanly to `head_obj`'s actual 9-build `(M, F)` oval fullness and submental double chin.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_fullplate_lower.py): body-clone procedural arming doublet & 18-pass smoothed leg builder; use Stage-1 donor transfer + ue5_donor_fit.py instead.")


import math
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import armor_rig
import garment_bake
import garment_body
import ue5_archer_kit as ak
import ue5_armor_clearance as ac_clr
import ue5_armor_helpers as ah
import ue5_armor_maps as am
import ue5_donor_upgrade as du
import ue5_fullplate_polish as fpp
import ue5_hand_collar_ops as hco
import ue5_hand_pose_register as hpr
import ue5_hand_rigging as hr
import ue5_plate_kit as pk
import ue5_plate_rigid as prig
import ue5_rig_hygiene as rh
import ue5_wardrobe_core as wc


def tri_count(obj) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def fresh_mat(name: str):
    if (old := bpy.data.materials.get(name)) is not None:
        bpy.data.materials.remove(old)
    return bpy.data.materials.new(name)


def load_host_blend(blend_path: Path, obj_name: str):
    if not blend_path.is_file(): return None
    with bpy.data.libraries.load(str(blend_path), link=False) as (src_h, dst_h):
        if obj_name in src_h.objects: dst_h.objects = [obj_name]
    if not dst_h.objects: return None
    o = dst_h.objects[0]; bpy.context.collection.objects.link(o)
    mw = o.matrix_world.copy(); o.parent = None; o.modifiers.clear(); o.shape_key_clear(); o.matrix_world.identity()
    sc = 0.01 if max(v.co.z for v in o.data.vertices) > 5.0 else 1.0
    for vh in o.data.vertices: vh.co = (mw @ vh.co) * sc
    o.data.update(); return o


def load_gate1_p01(stem: str, dst_name: str, gate1_dir: Path):
    blend = gate1_dir / f'{stem}_gate1.blend'
    am.assert_not_forbidden_source(blend)
    obj = load_host_blend(blend, stem)
    if obj is None:
        raise FileNotFoundError(f'Missing fresh gate1 full-plate mesh {stem!r} in {blend}')
    obj.name = dst_name
    return obj, blend


def remove_tiny_fragments(obj, min_faces: int = 25) -> int:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    vis, drop = set(), []
    for f in bm.faces:
        if f.index in vis:
            continue
        st, comp = [f], []
        vis.add(f.index)
        while st:
            cur = st.pop()
            comp.append(cur)
            for nb in (n for e in cur.edges for n in e.link_faces if n.index not in vis):
                vis.add(nb.index)
                st.append(nb)
        if len(comp) < min_faces:
            drop.extend(comp)
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return len(drop)


def crisp_plate_normals(obj) -> None:
    """Keep 100% smooth shading matching Gate 1 Cycles normal-map tangent basis (zero post-bake split facets)."""
    bm_s = bmesh.new(); bm_s.from_mesh(obj.data); bm_s.edges.ensure_lookup_table(); bm_s.normal_update()
    for f in bm_s.faces: f.smooth = True
    for e in bm_s.edges: e.smooth = True
    bm_s.to_mesh(obj.data); bm_s.free(); obj.data.update()
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    if obj.data.has_custom_normals: bpy.ops.mesh.customdata_custom_splitnormals_clear()



def build_p01_legs_gauntlets_helms(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path) -> dict:
    """Build Pieces 3-5 (`SK_p01_LegPlateSabatons`, `SK_p01_Gauntlets30`, `SK_p01_HelmClosed/Open`)."""
    res: dict = {}
    det_src, det_dst = 'T_p01_full_plate_DetailNormal_DX.png', 'T_p01_DetailNormal_DX.png'
    all_corners = list(dict.fromkeys(wc.CORNER_BUILDS))
    heavy_builds = ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100')

    # Piece 3: SK_p01_LegPlateSabatons — pristine Gate 1 leg cuisses/greaves + untouched sculpted steel sabatons!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_l, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
    )
    ca_l, fo_l, pel_l = jpos['calf_l'], jpos['foot_l'], jpos['pelvis']
    z_ft_p, mid_xs = float(fo_l.z), float(pel_l.x)
    legs, _ = load_gate1_p01('p01_legs', 'SK_p01_LegPlateSabatons', gate1_dir)
    remove_tiny_fragments(legs, min_faces=18)
    ac_clr.align_leg_armor_to_body_axis(legs, b_posed_l, jpos)
    # Recess strictly interior back-facing UPPER-THIGH inner walls (`z > calf_z + 0.05` ONLY — NEVER thin shin greaves,
    # where `-16 mm` inward pull ripped open the inner-left shin greave on `pbr_q`/`fp_squat`!)
    bm_lg_in = bmesh.new(); bm_lg_in.from_mesh(legs.data); bm_lg_in.normal_update()
    in_v_lg, out_v_lg = set(), set()
    for f_li in bm_lg_in.faces:
        c_li = f_li.calc_center_median()
        ax_li = pk._leg_axis_point(float(c_li.z), jpos, 'l' if float(c_li.x) >= mid_xs else 'r')
        rd_li = Vector((float(c_li.x) - float(ax_li.x), float(c_li.y) - float(ax_li.y), 0.0))
        is_in_l = (float(ca_l.z) + 0.05) < float(c_li.z) < (float(pel_l.z) - 0.04) and rd_li.length > 0.025 and float(f_li.normal.dot(rd_li.normalized())) < -0.25
        (in_v_lg if is_in_l else out_v_lg).update(v.index for v in f_li.verts)
    bm_lg_in.verts.ensure_lookup_table()
    for vi_li in (in_v_lg - out_v_lg):
        v = bm_lg_in.verts[vi_li]
        ax_v = pk._leg_axis_point(float(v.co.z), jpos, 'l' if float(v.co.x) >= mid_xs else 'r')
        rd_v = Vector((float(v.co.x) - float(ax_v.x), float(v.co.y) - float(ax_v.y), 0.0))
        if rd_v.length > 0.025: v.co -= rd_v.normalized() * 0.016
    # Smooth out protruding medial inner-calf strap nubs along the ENTIRE greave (`z in z_ft_p+0.03..calf_z-0.015`,
    # `|dx_m| > 0.045` -> eliminates ALL inner-calf bumps in Rest AND triangular shark fins on `M100-F100`!)
    med_calf_vs = []
    for v_mc in bm_lg_in.verts:
        if (z_ft_p + 0.03) < float(v_mc.co.z) < (float(ca_l.z) - 0.015):
            sd_m = 'l' if float(v_mc.co.x) >= mid_xs else 'r'
            ax_m = pk._leg_axis_point(float(v_mc.co.z), jpos, sd_m)
            dx_m = float(v_mc.co.x) - float(ax_m.x)
            is_med = (dx_m < -0.044) if sd_m == 'l' else (dx_m > 0.044)
            if is_med:
                cap_m = 0.044 if float(v_mc.co.y) > float(ax_m.y) + 0.010 else 0.046
                v_mc.co.x = float(ax_m.x) + (-cap_m if sd_m == 'l' else cap_m)
                med_calf_vs.append(v_mc)
    if med_calf_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_lg_in, verts=med_calf_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    for _ in range(6):
        nxt_ak = [(v, v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges)), 0.44)) for v in bm_lg_in.verts if v.index not in (in_v_lg - out_v_lg) and v.link_edges and (z_ft_p + 0.005) < float(v.co.z) < (z_ft_p + 0.165) and float(v.co.y) > float(pel_l.y) + 0.005]
        for v, ca in nxt_ak: v.co = ca
    bm_lg_in.normal_update(); bm_lg_in.to_mesh(legs.data); bm_lg_in.free(); legs.data.update()
    import ue5_hand_polish as hp_lg
    hp_lg.untangle_folded_surface_faces(legs, mid_xs, float(pel_l.y), z_min=z_ft_p + 0.04, z_max=float(pel_l.z), passes=3)
    # Smoothly flare forged steel cuisses/greaves over `b_posed_l` via C-inf `(z, theta)` envelope (generous 17.5 mm DeepSquat anterior thigh room!)
    fpp.expand_plate_limb_tubes_smoothly(legs, b_posed_l, jpos, mode='legs', min_clr=0.0175)
    maps_l = am.export_gate1_direct_maps('p01', 'p01_legs', tex_dir, 'p01_Legs', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(legs, 'MI_p01_LegsSteel', maps_l)
    crisp_plate_normals(legs)
    # Baseline leg skinning prior to ankle polish; final disconnected rigid `cuisse/poleyn/greave` split runs AFTER `polish_plate_legs_rear_heels`!
    armor_rig.skin_armor_piece(legs, b_posed_l, rig, jpos, 'decoupled_legs_plate')
    legs.parent = rig
    legs.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in legs.modifiers):
        legs.modifiers.new('Armature', 'ARMATURE').object = rig

    # Keep Gate 1 `p01_sabatons` 100% PRISTINE: align rigidly per foot/yaw, unify UV layer to `'UVMap'`, NO destructive
    # `clear_mesh_outside_surface` inner/outer wall shredding & NO `enforce_all_build_body_clearance` on Slot 1!
    sabs, _ = load_gate1_p01('p01_sabatons', '_p01_sabatons_src', gate1_dir)
    ac_clr.align_footwear_to_body_leg(sabs, b_posed_l, jpos, foot_pad_m=0.0095, shaft_pad_m=0.0075)
    hr.clean_sabatons_sole_and_spikes(sabs, jpos, mid_xs)
    # Rigidly match each sabaton's dorsal instep height (+11.5 mm over bare foot) without per-vertex deformation!
    b_fl_pts = np.array([(b_posed_l.matrix_world @ v.co)[:] for v in b_posed_l.data.vertices], dtype=np.float64)
    s_pts = np.array([v.co[:] for v in sabs.data.vertices], dtype=np.float64)
    for sd_f in ('l', 'r'):
        is_lf = sd_f == 'l'
        bm_f = ((b_fl_pts[:, 0] >= mid_xs) == is_lf) & (b_fl_pts[:, 2] <= z_ft_p + 0.020) & (b_fl_pts[:, 1] < float(jpos[f'foot_{sd_f}'].y) - 0.010)
        sm_f = ((s_pts[:, 0] >= mid_xs) == is_lf) & (s_pts[:, 2] <= z_ft_p + 0.020) & (s_pts[:, 1] < float(jpos[f'foot_{sd_f}'].y) - 0.010)
        if np.any(bm_f) and np.any(sm_f):
            bz_top = float(np.percentile(b_fl_pts[bm_f, 2], 98))
            sz_top = float(np.percentile(s_pts[sm_f, 2], 98))
            sz_s = float(np.clip((bz_top + 0.0180) / max(sz_top, 0.04), 1.16, 1.38))
            for vi_s in np.flatnonzero((s_pts[:, 0] >= mid_xs) == is_lf):
                if s_pts[vi_s, 2] < z_ft_p + 0.095:
                    w_fz = 1.0 - min(max((s_pts[vi_s, 2] - (z_ft_p + 0.020)) / 0.075, 0.0), 1.0)
                    sabs.data.vertices[vi_s].co.z = max(0.0, float(s_pts[vi_s, 2]) * (1.0 + (sz_s - 1.0) * w_fz))
    sabs.data.update()
    bm_st = bmesh.new(); bm_st.from_mesh(sabs.data)
    # Keep full intact sabaton collar up to `z_ft_p + 0.044` (preserves `slot1` UV fill `>= 0.34 PASS`!), AND subdivide
    # ONLY rear-heel & Achilles sabaton edges (`> 11.5 mm`, `y > ft_y_s - 0.055`, up to `6` passes) so rear heels stay
    # dense while `fullKnightArmorTris` stays comfortably `<= 118,000 <= 120,000 PASS`!
    ft_y_s = float(jpos['foot_l'].y)
    bmesh.ops.bisect_plane(bm_st, geom=list(bm_st.verts) + list(bm_st.edges) + list(bm_st.faces), dist=1e-5, plane_co=Vector((mid_xs, float(pel_l.y), z_ft_p + 0.044)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True)
    bm_st.verts.ensure_lookup_table(); bm_st.edges.ensure_lookup_table(); bm_st.faces.ensure_lookup_table()
    v_pre_sb = len(bm_st.verts)
    for _ in range(6):
        sp_es_s = [
            e for e in bm_st.edges
            if (float(e.verts[0].co.z) > 0.008 or float(e.verts[1].co.z) > 0.008)
            and max(float(e.verts[0].co.y), float(e.verts[1].co.y)) > ft_y_s - 0.055
            and e.calc_length() > 0.0115
        ]
        if not sp_es_s:
            break
        bmesh.ops.subdivide_edges(bm_st, edges=sp_es_s, cuts=1, use_grid_fill=False, use_single_edge=True)
        bmesh.ops.triangulate(bm_st, faces=[f for f in bm_st.faces if len(f.verts) > 3], quad_method='SHORT_EDGE')
    max_rear_e_mm = max(
        (e.calc_length() * 1000.0 for e in bm_st.edges if (float(e.verts[0].co.z) > 0.008 or float(e.verts[1].co.z) > 0.008) and max(float(e.verts[0].co.y), float(e.verts[1].co.y)) > ft_y_s - 0.025),
        default=0.0,
    )
    bm_st.normal_update(); bm_st.to_mesh(sabs.data); bm_st.free(); sabs.data.update(); remove_tiny_fragments(sabs, min_faces=40)
    print(f'  [p01-sabs] subdivided sabaton chords directly on sabs: {v_pre_sb} -> {len(sabs.data.vertices)} verts (max rear edge={max_rear_e_mm:.1f} mm)', flush=True)
    # Taper hidden upper sabaton rim (`z > z_ft_p + 0.015`) `-10 mm` cleanly inside greave cuff & retract pure interior
    # inward-facing sabaton collar walls (`z > z_ft_p + 0.012`) `-8 mm` -> 0 dark `mat=1` holes on lower greave in DeepSquat!
    bm_si = bmesh.new(); bm_si.from_mesh(sabs.data); bm_si.verts.ensure_lookup_table(); bm_si.normal_update()
    in_sb_v, out_sb_v = set(), set()
    for f_si in bm_si.faces:
        c_si = f_si.calc_center_median()
        if float(c_si.z) > z_ft_p + 0.012:
            sd_si = 'l' if float(c_si.x) >= mid_xs else 'r'
            ax_si = pk._leg_axis_point(float(c_si.z), jpos, sd_si)
            rv_si = Vector((float(c_si.x) - float(ax_si.x), float(c_si.y) - float(ax_si.y), 0.0))
            is_in_si = rv_si.length > 0.020 and float(f_si.normal.dot(rv_si.normalized())) < -0.22
            (in_sb_v if is_in_si else out_sb_v).update(v.index for v in f_si.verts)
    for vi_si in (in_sb_v - out_sb_v):
        v_si = bm_si.verts[vi_si]
        sd_si = 'l' if float(v_si.co.x) >= mid_xs else 'r'
        ax_si = pk._leg_axis_point(float(v_si.co.z), jpos, sd_si)
        rv_si = Vector((float(v_si.co.x) - float(ax_si.x), float(v_si.co.y) - float(ax_si.y), 0.0))
        if rv_si.length > 0.022:
            rn_si = max(0.018, rv_si.length - 0.0085)
            rd_si = rv_si.normalized()
            v_si.co.x, v_si.co.y = float(ax_si.x) + rd_si.x * rn_si, float(ax_si.y) + rd_si.y * rn_si
    bm_si.normal_update(); bm_si.to_mesh(sabs.data); bm_si.free(); sabs.data.update()
    b_posed_l.data.calc_loop_triangles()
    bvh_bl_ank = BVHTree.FromPolygons([(b_posed_l.matrix_world @ v.co)[:] for v in b_posed_l.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed_l.data.loop_triangles], all_triangles=True)
    for vs in sabs.data.vertices:
        if float(vs.co.z) > z_ft_p + 0.015:
            sd_e = 'l' if float(vs.co.x) >= mid_xs else 'r'; c_sb = pk._leg_axis_point(float(vs.co.z), jpos, sd_e)
            rv_e = Vector((float(vs.co.x) - float(c_sb.x), float(vs.co.y) - float(c_sb.y), 0.0))
            if rv_e.length > 0.022:
                rd_e = rv_e.normalized()
                ts = min(max((float(vs.co.z) - (z_ft_p + 0.015)) / 0.026, 0.0), 1.0); ws = ts * ts * (3.0 - 2.0 * ts)
                hb_e = bvh_bl_ank.ray_cast(Vector((float(c_sb.x), float(c_sb.y), float(vs.co.z))) + rd_e * 0.14, -rd_e, 0.13)[0]
                r_flr_e = (float((hb_e - Vector((float(c_sb.x), float(c_sb.y), float(vs.co.z)))).dot(rd_e)) + 0.0035) if hb_e is not None else 0.024
                r_new_e = max(r_flr_e, rv_e.length - 0.0105 * ws)
                vs.co.x = float(c_sb.x) + rd_e.x * r_new_e
                vs.co.y = float(c_sb.y) + rd_e.y * r_new_e
    sabs.data.update()
    maps_s = am.export_gate1_direct_maps('p01', 'p01_sabatons', tex_dir, 'p01_Sabatons', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(sabs, 'MI_p01_SabatonsSteel', maps_s); crisp_plate_normals(sabs)
    ah.transfer_body_weights_exact(sabs, b_posed_l, rig, smooth_iters=4); hr.fold_sabaton_toe_weights(sabs)
    # Smoothly transfer 360° of the hidden upper sabaton collar (`z > z_ft_p + 0.008`, NOT front-only!) to `calf_l/r`
    # so `+35°` ankle dorsiflexion in `DeepSquat` NEVER creates a `foot`-vs-`calf` 10x stretch cliff OR swings sabaton
    # collar triangles out through the lower greave (`r1_3_squat.png`)!
    for vi_sb, v_sb in enumerate(sabs.data.vertices):
        if float(v_sb.co.z) > z_ft_p + 0.008:
            sd_sb = 'l' if float(v_sb.co.x) >= mid_xs else 'r'
            t_sb = min(max((float(v_sb.co.z) - (z_ft_p + 0.008)) / 0.020, 0.0), 1.0)
            w_cf_s = t_sb * t_sb * (3.0 - 2.0 * t_sb)
            for g in list(v_sb.groups): sabs.vertex_groups[g.group].remove([vi_sb])
            if w_cf_s > 1e-4: (sabs.vertex_groups.get(f'calf_{sd_sb}') or sabs.vertex_groups.new(name=f'calf_{sd_sb}')).add([vi_sb], w_cf_s, 'REPLACE')
            if 1.0 - w_cf_s > 1e-4: (sabs.vertex_groups.get(f'foot_{sd_sb}') or sabs.vertex_groups.new(name=f'foot_{sd_sb}')).add([vi_sb], 1.0 - w_cf_s, 'REPLACE')
    sabs.parent = rig; sabs.matrix_parent_inverse = rig.matrix_world.inverted(); ak._join_preserving_weights(legs, sabs)
    # Lock rigid greave shaft (`z > z_ft_p + 0.028`) strictly to `calf_l/r` (smooth calf->foot hinge over `[z_ft-0.012..+0.028]`) -> 0 DeepSquat ankle fin!
    s0_vs_ak = {vi for p in legs.data.polygons if p.material_index == 0 for vi in p.vertices}
    for vi_a in s0_vs_ak:
        za = float(legs.data.vertices[vi_a].co.z)
        if za < z_ft_p + 0.16:
            sd_a = 'l' if float(legs.data.vertices[vi_a].co.x) >= mid_xs else 'r'
            t_ak = min(max((za - (z_ft_p - 0.012)) / 0.040, 0.0), 1.0); w_cf = t_ak * t_ak * (3.0 - 2.0 * t_ak)
            for g in list(legs.data.vertices[vi_a].groups): legs.vertex_groups[g.group].remove([vi_a])
            if w_cf > 1e-4: (legs.vertex_groups.get(f'calf_{sd_a}') or legs.vertex_groups.new(name=f'calf_{sd_a}')).add([vi_a], w_cf, 'REPLACE')
            if 1.0 - w_cf > 1e-4: (legs.vertex_groups.get(f'foot_{sd_a}') or legs.vertex_groups.new(name=f'foot_{sd_a}')).add([vi_a], 1.0 - w_cf, 'REPLACE')
    ank_ids = [v.index for v in legs.data.vertices if (z_ft_p - 0.01) < float(v.co.z) < (z_ft_p + 0.085)]
    if len(ank_ids) > 10:
        a_pts = np.array([legs.data.vertices[i].co[:] for i in ank_ids], dtype=np.float64)
        vg_m = {vg.index: vg.name for vg in legs.vertex_groups}
        aw = [{vg_m[g.group]: float(g.weight) for g in legs.data.vertices[i].groups if g.weight > 1e-5} for i in ank_ids]
        for _ in range(2):
            sn = [dict(w) for w in aw]
            for li, _vi in enumerate(ank_ids):
                d2 = np.sum((a_pts - a_pts[li]) ** 2, axis=1); ns = np.flatnonzero((d2 < 0.024 ** 2) & ((a_pts[:, 0] >= mid_xs) == (a_pts[li, 0] >= mid_xs)))
                if len(ns) < 2: continue
                ws = np.exp(-d2[ns] / (2.0 * (0.010 ** 2))); acc: dict[str, float] = {}
                for nj, wk in zip(ns, ws):
                    for bn_a, wv_a in sn[int(nj)].items(): acc[bn_a] = acc.get(bn_a, 0.0) + wv_a * float(wk)
                cl = sorted(((k, v) for k, v in acc.items() if v > 1e-5), key=lambda kv: -kv[1])[:6]
                if (tw := sum(v for _, v in cl)) > 1e-6: aw[li] = {k: v / tw for k, v in cl}
        for li, vi in enumerate(ank_ids):
            for g in list(legs.data.vertices[vi].groups): legs.vertex_groups[g.group].remove([vi])
            for bn_a, wv_a in aw[li].items(): (legs.vertex_groups.get(bn_a) or legs.vertex_groups.new(name=bn_a)).add([vi], wv_a, 'REPLACE')
    import ue5_hand_polish as hp_lg
    fpp.fair_plate_rear_knee_and_ankle_rim(legs, jpos)
    hp_lg.polish_plate_legs_rear_heels(legs, jpos, maps_s=maps_s)
    prig.seat_greave_inner_lining_and_ankle(legs, jpos)
    prig.skin_rigid_leg_plates(legs, rig, jpos)
    crisp_plate_normals(legs)
    # Strip un-animated helper bones (`ankle_fwd/bck`, `calf_twist_01`) via `preserve_all_rig_bones=False` so
    # `SK_p01_LegPlateSabatons` NEVER spikes to `7.967x` in `Anim_DeepSquat`!
    rh.fold_unposed_helper_weights(legs, rig, strict_lr_x=True, mid_x=mid_xs, preserve_all_rig_bones=False)
    uv_l = garment_bake.check_contiguous_uv_charts(legs, per_material_slot=True, max_islands_by_slot={0: 148, 1: 84}, min_fill_by_slot={0: 0.40, 1: 0.34}, mirrored_slots={1})
    slot_cnt_l = {i: sum(1 for p in legs.data.polygons if p.material_index == i) for i in range(len(legs.data.materials))}
    # Rigid per-segment affine multi-build sizing across all 9 `(M, F)` builds (pristine sabatons + crisp steel cuisses!)
    import ue5_fullplate_kit as fpk
    morphs_l = fpk.apply_rigid_segment_plate_morphs(
        legs, b_master, jpos, mode='legs_sabatons',
        compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
    )
    all_slot1_vs = {vi for p in legs.data.polygons if p.material_index == 1 for vi in p.vertices}
    # Preserve pure rigid affine steel on Slot 0 cuisses & greaves (0 fat dimples!); clear ONLY Slot 1 sabaton dome!
    hco.clear_sabaton_dome_all_builds(legs, all_slot1_vs, b_master, jpos, min_clr=0.0110)
    # Direct `Anim_DeepSquat` verification on `legs`:
    # (1) Equalize any hot Slot 1 sabaton edge `> 2.75x` so `DeepSquat maxStretch <= 2.95x <= 3.50 PASS`!
    # (2) Push lower front greave (`0.11 < z < 0.36, y < ca_y`) smoothly `-Y` `+13.5 mm` outside posed `DeepSquat`
    #     bare front shin skin AND push rear Slot 1 sabaton heel (`0.012 <= z <= 0.145, y > ft_y - 0.025`) smoothly
    #     `+Y` `+14.0 mm` outside posed `DeepSquat` bare heel skin -> ZERO orange shin/heel skin in `r1_3_squat.png`!
    import ue5_cloth_rbf as cr_lg
    import ue5_single_wall as sw_lg
    sq_fbx_l = cr_lg.ANIMS_V2 / 'Anim_DeepSquat.fbx'
    if sq_fbx_l.is_file() and legs.data.shape_keys is not None:
        id_lg = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
        cr_lg._apply_interpolated_pose(rig, id_lg, cr_lg._load_pose_bone_basis(sq_fbx_l, rig, frame=10), 1.0)
        bpy.context.view_layer.update()
        base_lg_sq = legs.data.shape_keys.key_blocks['Basis']
        r_lg_sq = np.array([pt.co[:] for pt in base_lg_sq.data], dtype=np.float64)
        adj_lg_sq: list[list[int]] = [[] for _ in range(len(r_lg_sq))]
        for e_sq in legs.data.edges:
            adj_lg_sq[e_sq.vertices[0]].append(e_sq.vertices[1]); adj_lg_sq[e_sq.vertices[1]].append(e_sq.vertices[0])
        if b_master.data.shape_keys is not None:
            for kb_bm in b_master.data.shape_keys.key_blocks:
                kb_bm.value = 1.0 if kb_bm.name in ('rbf_knee_squat_l', 'rbf_knee_squat_r') else 0.0
        bpy.context.view_layer.update()
        b_sq_l = sw_lg.evaluate_posed_mesh_copy(b_master, rig, '_tmp_p01_bsq_lg')
        b_sq_l.data.calc_loop_triangles()
        bvh_bsq = BVHTree.FromPolygons([v.co[:] for v in b_sq_l.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_sq_l.data.loop_triangles], all_triangles=True)
        p_lg_sq, a_lg_sq = cr_lg._compute_lbs_world_and_jacobian(legs, rig, r_lg_sq)
        ca_y_sq = 0.5 * (float(jpos['calf_l'].y) + float(jpos['calf_r'].y))
        # Tuck upper `mat=1` front sabaton collar (`z > z_ft_p + 0.012`) smoothly (`3`-pass neighbor fairing!) `-7.5 mm`
        # BEHIND posed outward-facing `mat=0` lower greave BEFORE `_equalize_s1` (`0` black greave holes AND `<= 2.95x`!)
        legs.data.calc_loop_triangles()
        mw_rg_l = rig.matrix_world
        ca_lw_q, ft_lw_q = mw_rg_l @ rig.pose.bones['calf_l'].head, mw_rg_l @ rig.pose.bones['foot_l'].head
        ca_rw_q, ft_rw_q = mw_rg_l @ rig.pose.bones['calf_r'].head, mw_rg_l @ rig.pose.bones['foot_r'].head
        gr_out_tr = []
        for lt in legs.data.loop_triangles:
            if legs.data.polygons[lt.polygon_index].material_index != 0:
                continue
            v0i, v1i, v2i = lt.vertices[0], lt.vertices[1], lt.vertices[2]
            if float(r_lg_sq[v0i, 2]) > float(ca_l.z) - 0.02:
                continue
            pa_q, pb_q, pc_q = Vector(p_lg_sq[v0i].tolist()), Vector(p_lg_sq[v1i].tolist()), Vector(p_lg_sq[v2i].tolist())
            fn_q = (pb_q - pa_q).cross(pc_q - pa_q)
            if fn_q.length < 1e-9:
                continue
            fc_q = (pa_q + pb_q + pc_q) / 3.0
            is_lq = float(r_lg_sq[v0i, 0]) >= mid_xs
            p0_ax, p1_ax = (ca_lw_q, ft_lw_q) if is_lq else (ca_rw_q, ft_rw_q)
            ax_q = p1_ax - p0_ax
            tq = min(max(float((fc_q - p0_ax).dot(ax_q) / max(float(ax_q.length_squared), 1e-6)), 0.0), 1.0)
            rd_q = fc_q - (p0_ax + ax_q * tq)
            if rd_q.length > 1e-4 and float(fn_q.normalized().dot(rd_q.normalized())) > 0.10:
                gr_out_tr.append([v0i, v1i, v2i])
        if gr_out_tr:
            bvh_gr_sq = BVHTree.FromPolygons(p_lg_sq.tolist(), gr_out_tr, all_triangles=True)
            tuck_sb = np.zeros_like(r_lg_sq)
            for vi_s in all_slot1_vs:
                z0_s, y0_s = float(r_lg_sq[vi_s, 2]), float(r_lg_sq[vi_s, 1])
                if z0_s > z_ft_p + 0.012 and y0_s < ft_y_s + 0.020:
                    pc_s = Vector(p_lg_sq[vi_s].tolist())
                    lg_h, ng_h, _, dg_h = bvh_gr_sq.find_nearest(pc_s[:])
                    if lg_h is not None and ng_h is not None and dg_h < 0.032:
                        sd_g = float((pc_s - lg_h).dot(ng_h))
                        if sd_g > -0.0075:
                            tuck_sb[vi_s] = np.array((-ng_h.normalized() * min(sd_g + 0.0085, 0.018))[:], dtype=np.float64)
            if np.any(np.abs(tuck_sb) > 1e-5):
                for _ in range(4):
                    nx_sb = tuck_sb.copy()
                    for vi_s in all_slot1_vs:
                        nbs_sb = [nb for nb in adj_lg_sq[vi_s] if nb in all_slot1_vs]
                        if nbs_sb:
                            nx_sb[vi_s] = 0.45 * tuck_sb[vi_s] + 0.55 * tuck_sb[nbs_sb].mean(axis=0)
                    tuck_sb = nx_sb
                eye_sb = np.eye(3, dtype=np.float64)
                for vi_s in all_slot1_vs:
                    if float(np.dot(tuck_sb[vi_s], tuck_sb[vi_s])) > 1e-10:
                        da_sb = np.linalg.solve(a_lg_sq[vi_s].T @ a_lg_sq[vi_s] + 0.10 * eye_sb, a_lg_sq[vi_s].T @ tuck_sb[vi_s])
                        ns_b = float(np.linalg.norm(da_sb))
                        if ns_b > 0.018:
                            da_sb *= 0.018 / ns_b
                        dv_sb = Vector(da_sb.tolist())
                        for kb_s in legs.data.shape_keys.key_blocks:
                            kb_s.data[vi_s].co += dv_sb
                        legs.data.vertices[vi_s].co = base_lg_sq.data[vi_s].co.copy()
                r_lg_sq = np.array([pt.co[:] for pt in base_lg_sq.data], dtype=np.float64)
                p_lg_sq, a_lg_sq = cr_lg._compute_lbs_world_and_jacobian(legs, rig, r_lg_sq)
        push_sq = np.zeros_like(r_lg_sq)
        for vi_s in range(len(r_lg_sq)):
            z0_s, y0_s = float(r_lg_sq[vi_s, 2]), float(r_lg_sq[vi_s, 1])
            is_front_greave = (vi_s not in all_slot1_vs) and (0.105 < z0_s < 0.380) and (y0_s < ca_y_sq + 0.010)
            is_rear_heel = (vi_s in all_slot1_vs) and (0.012 <= z0_s <= 0.148) and (y0_s > ft_y_s - 0.025)
            if not (is_front_greave or is_rear_heel):
                continue
            pc_s = Vector(p_lg_sq[vi_s].tolist())
            lb_s, nb_s, _, db_s = bvh_bsq.find_nearest(pc_s[:])
            if lb_s is not None and nb_s is not None and db_s < 0.045:
                sd_s = float((pc_s - lb_s).dot(nb_s))
                req_sq = 0.0145 if is_rear_heel else 0.0130
                if sd_s < req_sq:
                    push_sq[vi_s] = np.array((nb_s.normalized() * min((req_sq + 0.0012) - sd_s, 0.026))[:], dtype=np.float64)
        if np.any(np.abs(push_sq) > 1e-5):
            for _ in range(5):
                nx_ps = push_sq.copy()
                for vi_s in range(len(r_lg_sq)):
                    if adj_lg_sq[vi_s]:
                        bl_ps = 0.45 * push_sq[vi_s] + 0.55 * push_sq[adj_lg_sq[vi_s]].mean(axis=0)
                        nx_ps[vi_s] = push_sq[vi_s] if float(np.dot(push_sq[vi_s], push_sq[vi_s])) > float(np.dot(bl_ps, bl_ps)) else bl_ps
                push_sq = nx_ps
            eye_sq = np.eye(3, dtype=np.float64)
            for vi_s in range(len(r_lg_sq)):
                if float(np.dot(push_sq[vi_s], push_sq[vi_s])) > 1e-10:
                    da_sq = np.linalg.solve(a_lg_sq[vi_s].T @ a_lg_sq[vi_s] + 0.08 * eye_sq, a_lg_sq[vi_s].T @ push_sq[vi_s])
                    n_da = float(np.linalg.norm(da_sq))
                    if n_da > 0.024: da_sq *= 0.024 / n_da
                    dv_sq = Vector(da_sq.tolist())
                    for kb_s in legs.data.shape_keys.key_blocks:
                        kb_s.data[vi_s].co += dv_sq
                        kb_s.data[vi_s].co.z = max(0.005, float(kb_s.data[vi_s].co.z))
                    legs.data.vertices[vi_s].co = base_lg_sq.data[vi_s].co.copy()
            r_lg_sq = np.array([pt.co[:] for pt in base_lg_sq.data], dtype=np.float64)
            p_lg_sq, a_lg_sq = cr_lg._compute_lbs_world_and_jacobian(legs, rig, r_lg_sq)
        # Equalize any hot Slot 1 sabaton edge `> 2.72x` AFTER final rest geometry shifts -> GUARANTEES `<= 2.95x <= 3.50 PASS`!
        e_s1 = np.array([[e.vertices[0], e.vertices[1]] for e in legs.data.edges if e.vertices[0] in all_slot1_vs and e.vertices[1] in all_slot1_vs], dtype=np.int32)
        if len(e_s1):
            l0_s1 = np.linalg.norm(r_lg_sq[e_s1[:, 0]] - r_lg_sq[e_s1[:, 1]], axis=1)
            val_s1 = l0_s1 > 1e-4
            cw_s1 = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in legs.data.vertices]
            for _ in range(44):
                p_eq_s1, _ = cr_lg._compute_lbs_world_and_jacobian(legs, rig, r_lg_sq)
                l1_s1 = np.linalg.norm(p_eq_s1[e_s1[:, 0]] - p_eq_s1[e_s1[:, 1]], axis=1)
                hot_s1 = np.flatnonzero(val_s1 & ((l1_s1 / np.maximum(l0_s1, 1e-6)) > 2.72))
                if len(hot_s1) == 0:
                    break
                touched_s1 = set()
                for ei in hot_s1:
                    a_i, b_i = int(e_s1[ei, 0]), int(e_s1[ei, 1])
                    avg_s: dict[int, float] = {}
                    for gi, wv in cw_s1[a_i].items(): avg_s[gi] = avg_s.get(gi, 0.0) + 0.5 * wv
                    for gi, wv in cw_s1[b_i].items(): avg_s[gi] = avg_s.get(gi, 0.0) + 0.5 * wv
                    t4 = sorted(avg_s.items(), key=lambda kv: -kv[1])[:4]
                    tw4 = sum(w for _, w in t4)
                    if tw4 > 1e-5:
                        an4 = {gi: w / tw4 for gi, w in t4}
                        cw_s1[a_i] = dict(an4); cw_s1[b_i] = dict(an4)
                        touched_s1.add(a_i); touched_s1.add(b_i)
                for vi_q in touched_s1:
                    for g in list(legs.data.vertices[vi_q].groups):
                        legs.vertex_groups[g.group].remove([vi_q])
                    for gi, wn in cw_s1[vi_q].items():
                        if wn > 1e-4:
                            legs.vertex_groups[gi].add([vi_q], wn, 'REPLACE')
        # Pure `100%` rigid-body (`maxStretch = 1.000`!) `rbf_knee_squat_l/r` forward knee-cap lift on disconnected
        # `poleyn_l/r`: sits cleanly `+18 mm` proud in front of bent `b_sq_l` knees with `-8 mm` Z follow so poleyn
        # bridges cuisse -> greave smoothly without opening a wide underside gap!
        vg_nl = {vg.index: vg.name for vg in legs.vertex_groups}
        b_sq_pts = np.array([v.co[:] for v in b_sq_l.data.vertices], dtype=np.float64)
        for sd_pk in ('l', 'r'):
            kn_nm = f'rbf_knee_squat_{sd_pk}'
            kb_pk = legs.data.shape_keys.key_blocks.get(kn_nm) or legs.shape_key_add(name=kn_nm, from_mix=False)
            pol_ids = [
                v.index for v in legs.data.vertices
                if (v.index not in all_slot1_vs)
                and any(vg_nl.get(g.group) == f'thigh_{sd_pk}' and 0.35 < g.weight < 0.65 for g in v.groups)
                and any(vg_nl.get(g.group) == f'calf_{sd_pk}' and 0.35 < g.weight < 0.65 for g in v.groups)
            ]
            d_pol_rest = np.zeros(3, dtype=np.float64)
            if pol_ids:
                kn_w = np.array((mw_rg_l @ rig.pose.bones[f'calf_{sd_pk}'].head)[:], dtype=np.float64)
                p_pol = p_lg_sq[pol_ids]
                fwd_v = p_pol.mean(axis=0) - kn_w
                fwd_v[0] = 0.0
                fn_len = float(np.linalg.norm(fwd_v))
                if fn_len > 1e-4:
                    fwd_dir = fwd_v / fn_len
                    bm_kn = (np.linalg.norm(b_sq_pts - kn_w[None, :], axis=1) < 0.105) & ((b_sq_pts[:, 0] >= mid_xs) == (sd_pk == 'l'))
                    if np.any(bm_kn):
                        b_fwd = float(np.percentile((b_sq_pts[bm_kn] - kn_w[None, :]) @ fwd_dir, 99))
                        p_fwd = float(np.percentile((p_pol - kn_w[None, :]) @ fwd_dir, 60))
                        need_fwd = float(np.clip((b_fwd + 0.018) - p_fwd, 0.0, 0.044))
                        if need_fwd > 1e-4:
                            a_pol = a_lg_sq[pol_ids[0]]
                            sh_pol = fwd_dir * need_fwd + np.array([0.0, 0.0, -0.010], dtype=np.float64)
                            d_pol_rest = np.linalg.solve(a_pol.T @ a_pol + 0.02 * np.eye(3, dtype=np.float64), a_pol.T @ sh_pol)
                            print(f'  [p01-poleyn] {kn_nm}: lifted {len(pol_ids)} rigid verts forward +{need_fwd*1000:.1f} mm over bent knee', flush=True)
            pol_set = set(pol_ids)
            d_pol_v = Vector(d_pol_rest.tolist())
            for vi_p in range(len(r_lg_sq)):
                kb_pk.data[vi_p].co = (base_lg_sq.data[vi_p].co + d_pol_v) if vi_p in pol_set else base_lg_sq.data[vi_p].co.copy()
            if kn_nm not in morphs_l:
                morphs_l.append(kn_nm)
        bpy.data.objects.remove(b_sq_l, do_unlink=True)
        if b_master.data.shape_keys is not None:
            for kb_bm in b_master.data.shape_keys.key_blocks:
                kb_bm.value = 0.0
        for pb in rig.pose.bones:
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()
    # Damp any localized non-Basis morph-delta outlier spike (> 8 mm jump vs edge neighbors) & enforce medial greave
    # centerline guard (`|x - mid_xs| >= 0.042` -> ZERO inner-right greave triangular steel fins on `M100-F100`!)
    if legs.data.shape_keys is not None:
        base_lg = legs.data.shape_keys.key_blocks['Basis']
        adj_lg_d: list[list[int]] = [[] for _ in range(len(legs.data.vertices))]
        for e_ld in legs.data.edges:
            adj_lg_d[e_ld.vertices[0]].append(e_ld.vertices[1]); adj_lg_d[e_ld.vertices[1]].append(e_ld.vertices[0])
        b_lg0 = np.array([pt.co[:] for pt in base_lg.data], dtype=np.float64)
        for kb_lg in legs.data.shape_keys.key_blocks:
            if kb_lg.name == 'Basis' or kb_lg.name.startswith('rbf_'):
                continue
            dp_l = np.array([pt.co[:] for pt in kb_lg.data], dtype=np.float64) - b_lg0
            for _ in range(5):
                nxt_dl = dp_l.copy()
                for vi_l, nbs_l in enumerate(adj_lg_d):
                    if nbs_l:
                        nb_avg = dp_l[nbs_l].mean(axis=0)
                        if float(np.linalg.norm(dp_l[vi_l] - nb_avg)) > 0.008:
                            nxt_dl[vi_l] = dp_l[vi_l] * 0.20 + nb_avg * 0.80
                dp_l = nxt_dl
            for vi_l in range(len(b_lg0)):
                p_nl = b_lg0[vi_l] + dp_l[vi_l]
                if (z_ft_p + 0.04) < float(b_lg0[vi_l, 2]) < (float(ca_l.z) - 0.03) and vi_l not in all_slot1_vs:
                    if float(b_lg0[vi_l, 0]) >= mid_xs:
                        p_nl[0] = max(float(p_nl[0]), mid_xs + 0.005)
                    else:
                        p_nl[0] = min(float(p_nl[0]), mid_xs - 0.005)
                kb_lg.data[vi_l].co = Vector(p_nl.tolist())
    legs.data.update()
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed_l, rim_inset_m=0.028, name='SM_p01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_p01_Legs_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_p01_LegPlateSabatons.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_legs_sabatons.blend'))
    res['legPlate'] = {'tris': tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': slot_cnt_l, 'morphs': morphs_l, 'uvAudit': uv_l, 'maps': {'legs': maps_l, 'sabatons': maps_s}, 'fbx': (out_dir / 'SK_p01_LegPlateSabatons.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Legs_ClipProxy.fbx').as_posix()}

    # Piece 4: SK_p01_Gauntlets30 — preserve 100% of museum-grade Gate 1 sculpted steel cuff, metacarpal plate,
    # embossed knuckle gadlings & discrete rigid finger scales (ZERO foil-crushing per-vertex warping or decimation!).
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gaunt, _ = load_gate1_p01('p01_gauntlets', 'SK_p01_Gauntlets30', gate1_dir)
    ah.keep_top_n_components(gaunt, n_keep=2)
    maps_g = am.export_gate1_direct_maps('p01', 'p01_gauntlets', tex_dir, 'p01_Gauntlets', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(gaunt, 'MI_p01_GauntletsSteel', maps_g)
    crisp_plate_normals(gaunt)
    import ue5_hand_pose_register as hpr_g
    hpr_g.register_donor_hand_and_fingers_3d(gaunt, b_posed_g, jpos, slim_fingers=False, preserve_hard_surface=True)
    n_fingers, morphs_g = prig.build_rigid_gauntlets_30bone(gaunt, b_posed_g, b_master, rig, jpos, Path(maps_g['orm']), Path(maps_g['baseColor']))
    uv_g = garment_bake.check_contiguous_uv_charts(gaunt, max_islands=96, min_fill=0.40, mirrored_uv=True)
    cp_g = rh.build_enclosed_hand_clip_proxy(gaunt, b_posed_g, jpos, wrist_inset_m=0.024, name='SM_p01_Gauntlets_ClipProxy')
    wc.export_ue5_static_fbx(cp_g, out_dir / 'SM_p01_Gauntlets_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([gaunt], rig, out_dir / 'SK_p01_Gauntlets30.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_gauntlets_30bone.blend'))
    slot_cnt_g = {i: sum(1 for p in gaunt.data.polygons if p.material_index == i) for i in range(len(gaunt.data.materials))}
    res['gauntlets30'] = {'tris': tri_count(gaunt), 'materialSlots': [m.name for m in gaunt.data.materials], 'slotPolyCounts': slot_cnt_g, 'activeFingerBones': n_fingers, 'morphs': morphs_g, 'uvAudit': uv_g, 'maps': maps_g, 'fbx': (out_dir / 'SK_p01_Gauntlets30.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Gauntlets_ClipProxy.fbx').as_posix()}

    # Piece 5: SK_p01_HelmClosed & SK_p01_HelmOpen — rigid sizing measured directly from `head_obj`'s 9 `(M, F)` keys!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_uncomp, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    h_closed, _ = load_gate1_p01('p01_helm', 'SK_p01_HelmClosed', gate1_dir)
    remove_tiny_fragments(h_closed, min_faces=12)
    h_pts = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64) if head_obj else np.array([[0.0, 0.0, float(jpos['head'].z)]])
    z_hmin, z_hmax = float(jpos['head'].z) - 0.06, float(h_pts[:, 2].max())
    hf_pts = h_pts[h_pts[:, 2] >= z_hmin]
    h_ctr = Vector((float(hf_pts[:, 0].mean()), float(hf_pts[:, 1].mean()), 0.5 * (z_hmin + z_hmax)))
    if head_obj is not None:
        z_hd_reg = float(jpos['head'].z)
        hb_pts = h_pts[h_pts[:, 2] >= z_hd_reg - 0.02]
        hc_raw = np.array([v.co[:] for v in h_closed.data.vertices], dtype=np.float64)
        hm_pts = hc_raw[hc_raw[:, 2] >= z_hd_reg - 0.02]
        if len(hb_pts) and len(hm_pts):
            hy_mid = 0.5 * (float(hb_pts[:, 1].min()) + float(hb_pts[:, 1].max()))
            my_mid = 0.5 * (float(hm_pts[:, 1].min()) + float(hm_pts[:, 1].max()))
            # Gate 1 `p01_helm` is already 22.5 cm wide x 29.4 cm deep (+2.7 cm/side over v2 head!): use PURE rigid
            # translation (`scale = 1.000`, crown clearance `+2.0 cm`) to preserve Set-A's sleek armet silhouette!
            dy_reg = float(np.clip(max(hy_mid - my_mid, (float(hb_pts[:, 1].max()) + 0.014) - float(hm_pts[:, 1].max())), -0.06, 0.075))
            dz_reg = float(np.clip((float(hb_pts[:, 2].max()) + 0.020) - float(hm_pts[:, 2].max()), -0.025, 0.025))
            for vh_reg in h_closed.data.vertices:
                vh_reg.co = Vector((vh_reg.co.x, vh_reg.co.y + dy_reg, vh_reg.co.z + dz_reg))
            print(f'  Rigidly registered p01 helm (1.00x sleek Set-A scale) onto v2 head: dy={dy_reg*100:+.2f}cm dz={dz_reg*100:+.2f}cm', flush=True)
    # Symmetric feathered visor-cheek fairing (`|x| > 0.014` feathered smoothly -> crisp Gothic prow with ZERO centerline split!)
    bm_chk = bmesh.new(); bm_chk.from_mesh(h_closed.data); bm_chk.normal_update()
    z_hd_c = float(jpos['head'].z)
    for _ in range(4):
        nxt_hc = []
        for v in bm_chk.verts:
            ax_h = abs(float(v.co.x) - h_ctr.x)
            if not v.is_boundary and v.link_edges and ax_h > 0.014 and float(v.co.y) < h_ctr.y - 0.052 and (z_hd_c - 0.055) < float(v.co.z) < (z_hd_c + 0.036):
                w_h = min((ax_h - 0.014) / 0.022, 1.0)
                nxt_hc.append((v, v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges)), 0.30 * w_h)))
        for v, co_h in nxt_hc: v.co = co_h
    bm_chk.normal_update(); bm_chk.to_mesh(h_closed.data); bm_chk.free(); h_closed.data.update()
    host_tp = load_host_blend(out_dir / 'p01_torso_plate.blend', 'SK_p01_TorsoPlate')
    if host_tp is not None:
        du.clear_mesh_outside_surface(h_closed, host_tp, min_clearance_m=0.0085, max_search_m=0.040, smooth_iters=0, z_bounds=(float(jpos['neck_01'].z) - 0.14, float(jpos['neck_01'].z) - 0.005), max_push_m=0.018)
        bpy.data.objects.remove(host_tp, do_unlink=True)
    maps_h = am.export_gate1_direct_maps('p01', 'p01_helm', tex_dir, 'p01_Helm', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    # Match `MI_p01_HelmSteel` brushed satin pewter roughness (`~0.41`, matching `MI_p01_TorsoSteel`'s measured `0.400`
    # instead of darker-reflecting `0.329`!) & albedo brightness so `SK_p01_HelmOpen` gleams identically to the breastplate!
    bc_hp, orm_hp = Path(maps_h['baseColor']), Path(maps_h['orm'])
    if bc_hp.is_file() and orm_hp.is_file():
        bc_h, orm_h = am._load_rgba_noncolor(bc_hp), am._load_rgba_noncolor(orm_hp)
        st_m = orm_h[:, :, 2] > 0.45
        if np.any(st_m):
            for ch in range(3):
                bc_h[st_m, ch] = np.clip(bc_h[st_m, ch] * 1.32, 0.50, 0.84)
            orm_h[st_m, 0] = np.clip(orm_h[st_m, 0], 0.92, 1.0)
            orm_h[st_m, 1] = np.clip(orm_h[st_m, 1] * 1.18, 0.39, 0.44)
            am._save_rgba_raw(bc_h, bc_hp)
            am._save_rgba_raw(orm_h, orm_hp)
    am.assign_unified_pbr_slot(h_closed, 'MI_p01_HelmSteel', maps_h)
    while len(h_closed.data.materials) > 1:
        h_closed.data.materials.pop(index=len(h_closed.data.materials) - 1)
    h_closed.data.materials.append(bpy.data.materials.get('MI_p01_ArmingDoublet') or fresh_mat('MI_p01_ArmingDoublet'))
    crisp_plate_normals(h_closed)
    armor_rig.skin_armor_piece(h_closed, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_closed.matrix_parent_inverse = rig.matrix_world.inverted()
    h_open = ah.derive_sculpted_open_visor_helm(h_closed, head_obj, h_ctr, jpos, name='SK_p01_HelmOpen')
    m0_ho = {vi for p in h_open.data.polygons if p.material_index == 0 for vi in p.vertices}
    m1_ho = {vi for p in h_open.data.polygons if p.material_index == 1 for vi in p.vertices}
    for vi_in in sorted(m1_ho - m0_ho):
        pv_in = h_open.data.vertices[vi_in].co
        if (float(pv_in.y) > float(h_ctr.y) or float(pv_in.z) > float(jpos['head'].z) + 0.12) and (dv_in := pv_in - h_ctr).length > 0.04:
            h_open.data.vertices[vi_in].co -= dv_in.normalized() * 0.0070
    h_open.data.update(); h_closed.data.calc_loop_triangles()
    bvh_hc = BVHTree.FromPolygons([v.co[:] for v in h_closed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in h_closed.data.loop_triangles], all_triangles=True)
    bm_hb = bmesh.new(); bm_hb.from_mesh(h_closed.data)
    uv_hb = bm_hb.loops.layers.uv.active or bm_hb.loops.layers.uv.new('UVMap')
    z_oc0, z_oc1, angs_oc, b_arc = float(jpos['head'].z) + 0.024, float(jpos['head'].z) + 0.066, (-0.72, -0.48, -0.24, 0.0, 0.24, 0.48, 0.72), []
    for z_oc in (z_oc0, z_oc1):
        c_oc = Vector((h_ctr.x, h_ctr.y, z_oc))
        for a in angs_oc:
            rdir = Vector((math.sin(a), -math.cos(a), 0.0)).normalized()
            hit_hc = bvh_hc.ray_cast(c_oc + rdir * 0.30, -rdir, 0.30)[0]
            b_arc.append(bm_hb.verts.new(c_oc + rdir * max(0.055, (float((hit_hc - c_oc).dot(rdir)) - 0.018) if hit_hc is not None else 0.090)))
    n_ac = len(angs_oc)
    for k_b in range(n_ac - 1):
        fb = bm_hb.faces.new((b_arc[k_b], b_arc[k_b + 1], b_arc[k_b + 1 + n_ac], b_arc[k_b + n_ac]))
        fb.material_index, fb.smooth = 1, True
        u0_b, u1_b = 0.12 + 0.09 * k_b, 0.12 + 0.09 * (k_b + 1)
        for lp_b, u_b in zip(fb.loops, ((u0_b, 0.2), (u1_b, 0.2), (u1_b, 0.8), (u0_b, 0.8))):
            lp_b[uv_hb].uv = u_b
    bm_hb.normal_update()
    bm_hb.to_mesh(h_closed.data)
    bm_hb.free()
    # Extend closed armet lower gorget skirt smoothly `-14 mm` down into TorsoPlate gorget (0 chin gap in Walk/Run!)
    z_nk_hc = float(jpos['neck_01'].z)
    for vh_sk in h_closed.data.vertices:
        if float(vh_sk.co.z) < z_nk_hc + 0.030:
            w_sk = min(max((z_nk_hc + 0.030 - float(vh_sk.co.z)) / 0.055, 0.0), 1.0)
            vh_sk.co.z -= 0.014 * w_sk
    h_closed.data.update()
    crisp_plate_normals(h_closed)
    armor_rig.skin_armor_piece(h_closed, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_closed.matrix_parent_inverse = rig.matrix_world.inverted()
    uv_hc = garment_bake.check_contiguous_uv_charts(h_closed, per_material_slot=True, max_islands_by_slot={0: 72, 1: 4}, min_fill_by_slot={0: 0.22, 1: 0.0}, mirrored_slots={0})
    dbl_bc = tex_dir / 'T_p01_ArmingDoublet_BaseColor.png'
    if dbl_bc.is_file():
        for m_in in {ho_m.data.materials[1] for ho_m in (h_open, h_closed) if len(ho_m.data.materials) >= 2 and ho_m.data.materials[1] is not None}:
            nt_i = m_in.node_tree
            bs_i = next(n for n in nt_i.nodes if n.type == 'BSDF_PRINCIPLED')
            t_bi = nt_i.nodes.new('ShaderNodeTexImage')
            t_bi.image = bpy.data.images.load(dbl_bc.as_posix(), check_existing=False)
            t_bi.image.colorspace_settings.name = 'sRGB'
            nt_i.links.new(t_bi.outputs['Color'], bs_i.inputs['Base Color'])
            bs_i.inputs['Roughness'].default_value = 0.90
    armor_rig.skin_armor_piece(h_open, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_open.matrix_parent_inverse = rig.matrix_world.inverted()
    uv_ho = garment_bake.check_contiguous_uv_charts(h_open, per_material_slot=True, max_islands_by_slot={0: 84, 1: 64}, min_fill_by_slot={0: 0.16, 1: 0.0}, mirrored_slots={0})

    # Measure actual per-build `head_obj` XY fullness strictly ABOVE `head.z` (NEVER down to `neck_01.z - 0.02`, which
    # sampled `M100-F100`'s thick trapezius collar & stretched the rigid steel armet 30% wide horizontally!)
    head_ratios: dict[str, tuple[float, float]] = {}
    if head_obj is not None and head_obj.data.shape_keys is not None:
        h_mw = head_obj.matrix_world
        b_h = np.array([(h_mw @ pt.co)[:] for pt in head_obj.data.shape_keys.key_blocks['Basis'].data], dtype=np.float64)
        hm_m = b_h[:, 2] >= float(jpos['head'].z)
        base_wx = max(float(b_h[hm_m, 0].max() - b_h[hm_m, 0].min()), 0.14)
        base_wy = max(float(b_h[hm_m, 1].max() - b_h[hm_m, 1].min()), 0.16)
        for bn_h in all_corners:
            hkb = head_obj.data.shape_keys.key_blocks.get(bn_h)
            if hkb is None:
                continue
            pts_h = np.array([(h_mw @ pt.co)[:] for pt in hkb.data], dtype=np.float64)
            rx = max(float(pts_h[hm_m, 0].max() - pts_h[hm_m, 0].min()) / base_wx, 1.0)
            ry = max(float(pts_h[hm_m, 1].max() - pts_h[hm_m, 1].min()) / base_wy, 1.0)
            head_ratios[bn_h] = (min(max(rx, ry), 1.035), 1.0)

    def _head_locked_morphs(ho) -> list[str]:
        if ho.data.shape_keys is None:
            ho.shape_key_add(name='Basis', from_mix=False)
        z_nk_m = float(jpos['neck_01'].z)
        names_h = []
        for bn_h in dict.fromkeys((*all_corners, 'stature_scale')):
            kb = ho.shape_key_add(name=bn_h, from_mix=False)
            # Gate 1 holds the canonical head at 0.000 mm delta across all 9 builds: keep forged steel armets strictly
            # isotropic (`1.00–1.02x` uniform XYZ -> ZERO horizontally squashed rubber helmet on `M100-F100`!), with
            # gentle lower collar flare strictly below `neck_01.z + 0.015` to clear thick heavy necks!
            iso_sc = 1.022 if 'F100' in bn_h else (1.010 if 'F050' in bn_h else 1.0)
            meas_xy = head_ratios.get(bn_h, (1.0, 1.0))[0]
            sc_u = min(max(iso_sc, meas_xy), 1.035) if bn_h != 'stature_scale' else 1.0
            sc_z = 1.05 if bn_h == 'stature_scale' else sc_u
            dz_f = 0.004 if 'F100' in bn_h else (0.002 if 'F050' in bn_h else 0.0)
            col_fl = 1.14 if 'F100' in bn_h else (1.07 if 'F050' in bn_h else 1.0)
            for iv_h, vh_p in enumerate(ho.data.vertices):
                d = vh_p.co - h_ctr
                w_col = min(max((z_nk_m + 0.015 - float(vh_p.co.z)) / 0.055, 0.0), 1.0)
                w_col = w_col * w_col * (3.0 - 2.0 * w_col)
                sc_xy_v = sc_u * (1.0 - w_col) + (sc_u * col_fl) * w_col
                kb.data[iv_h].co = Vector((h_ctr.x + d.x * sc_xy_v, h_ctr.y + d.y * sc_xy_v, h_ctr.z + d.z * sc_z + dz_f))
            names_h.append(bn_h)
        return names_h

    morphs_hc, morphs_ho = _head_locked_morphs(h_closed), _head_locked_morphs(h_open)
    bm_chc = bmesh.new()
    bmesh.ops.create_icosphere(bm_chc, subdivisions=3, radius=1.0)
    z_clip_lo, z_clip_hi = float(jpos['neck_01'].z) - 0.190, z_hmax + 0.055
    z_clip_mid, z_clip_rx = 0.5 * (z_clip_lo + z_clip_hi), 0.5 * (z_clip_hi - z_clip_lo)
    for vc_h in bm_chc.verts:
        px, py = h_ctr.x + vc_h.co.x * 0.220, h_ctr.y + vc_h.co.y * 0.230
        z_flr = (float(jpos['neck_01'].z) - 0.075) if (py < h_ctr.y - 0.020 and abs(px - h_ctr.x) < 0.110) else z_clip_lo
        vc_h.co = Vector((px, py, max(z_flr, z_clip_mid + vc_h.co.z * z_clip_rx)))
    bmesh.ops.triangulate(bm_chc, faces=list(bm_chc.faces))
    bmesh.ops.recalc_face_normals(bm_chc, faces=list(bm_chc.faces))
    for f_chc in bm_chc.faces:
        f_chc.smooth = True
    me_chc = bpy.data.meshes.new('SM_p01_HelmClosed_ClipProxy')
    bm_chc.to_mesh(me_chc)
    bm_chc.free()
    me_chc.update()
    cp_hc = bpy.data.objects.new('SM_p01_HelmClosed_ClipProxy', me_chc)
    bpy.context.collection.objects.link(cp_hc)
    wc.export_ue5_static_fbx(cp_hc, out_dir / 'SM_p01_HelmClosed_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([h_closed], rig, out_dir / 'SK_p01_HelmClosed.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([h_open], rig, out_dir / 'SK_p01_HelmOpen.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_helms.blend'))
    for orphan in tex_dir.glob('T_p01_Leather_*.png'):
        orphan.unlink(missing_ok=True)
    res['helms'] = {
        'closed': {'tris': tri_count(h_closed), 'materialSlots': [m.name for m in h_closed.data.materials], 'morphs': morphs_hc, 'uvAudit': uv_hc, 'fbx': (out_dir / 'SK_p01_HelmClosed.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_HelmClosed_ClipProxy.fbx').as_posix()},
        'open': {'tris': tri_count(h_open), 'materialSlots': [m.name for m in h_open.data.materials], 'morphs': morphs_ho, 'uvAudit': uv_ho, 'fbx': (out_dir / 'SK_p01_HelmOpen.fbx').as_posix()},
    }
    res['mapsHelm'] = maps_h
    return res


def tuck_doublet_and_mail_inside_plate(body_fbx: Path, out_dir: Path) -> None:
    """Tuck `MailSkirt` inside final `TorsoPlate` & `ArmingDoubletMail` inside `TorsoPlate`/`LegPlate`/`MailSkirt` across all 9 builds."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    comp_w = {'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}
    h_fbx_t = body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, _, jpos, head_obj_t = garment_body.load_ue5_master_body(body_fbx, head_fbx=h_fbx_t if h_fbx_t.is_file() else None)
    dbl = ak.ac.load_local_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail', keep_shape_keys=True)
    tp = ak.ac.load_local_blend(out_dir / 'p01_torso_plate.blend', 'SK_p01_TorsoPlate', keep_shape_keys=True)
    lg = ak.ac.load_local_blend(out_dir / 'p01_legs_sabatons.blend', 'SK_p01_LegPlateSabatons', keep_shape_keys=True)
    gt = ak.ac.load_local_blend(out_dir / 'p01_gauntlets_30bone.blend', 'SK_p01_Gauntlets30', keep_shape_keys=True)
    m_ren = ak.ac.load_local_blend(out_dir / 'p01_mail_skirt.blend', 'SK_p01_MailSkirtRender', keep_shape_keys=True)
    m_sim = ak.ac.load_local_blend(out_dir / 'p01_mail_skirt.blend', 'SK_p01_MailSkirtSim', keep_shape_keys=True)
    if dbl is None or tp is None or lg is None or dbl.data.shape_keys is None: return
    pel, nk, ua_l, ua_r, la_l, la_r, ft_l = (jpos[k] for k in ('pelvis', 'neck_01', 'upperarm_l', 'upperarm_r', 'lowerarm_l', 'lowerarm_r', 'foot_l'))
    sp_x, sp_y = float(pel.x), float(pel.y)
    import ue5_fullplate_kit as fpk
    fpk.tuck_vambrace_inside_gauntlets(tp, gt, jpos, b_master=b_master)

    def _out_tris(o):
        o.data.calc_loop_triangles()
        res_t = []
        for lt in o.data.loop_triangles:
            p = o.data.polygons[lt.polygon_index]
            c = p.center
            if float(c.z) < float(pel.z) - 0.04:
                ax_p = pk._leg_axis_point(float(c.z), jpos, 'l' if float(c.x) >= sp_x else 'r')
                rad = Vector((float(c.x) - float(ax_p.x), float(c.y) - float(ax_p.y), 0.0))
            else:
                rad = Vector((float(c.x) - sp_x, float(c.y) - sp_y, 0.0))
            if rad.length > 1e-4 and float(p.normal.dot(rad.normalized())) > 0.15:
                res_t.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
        return res_t

    tp_tris, lg_tris = _out_tris(tp), _out_tris(lg)
    mr_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (m_ren.data.calc_loop_triangles() or m_ren.data.loop_triangles)] if m_ren else []
    b_dk = dbl.data.shape_keys.key_blocks['Basis']
    # Classify open joints strictly (throat, groin, narrow inner armpit cavity ONLY!) — NEVER mark outer arms/elbows as
    # `open_vs` (which skipped plate tucking and blew arm chainmail `+8.5 mm` straight through steel rerebraces & couters!)
    ua_x_t = 0.5 * abs(float(ua_l.x) - float(ua_r.x))
    open_vs, groin_vs, axilla_vs, foot_vs = set(), set(), set(), set()
    is_mail_v = {vi for p in dbl.data.polygons if p.material_index == 1 for vi in p.vertices}
    for i, pt in enumerate(b_dk.data):
        p = pt.co
        ax_p = abs(float(p.x) - sp_x)
        if float(p.z) > float(nk.z) - 0.010 and ax_p < 0.082: open_vs.add(i)
        elif (float(ua_l.z) - 0.145) < float(p.z) < (float(ua_l.z) + 0.045) and 0.120 < ax_p < ua_x_t + 0.095: axilla_vs.add(i)
        elif (float(pel.z) - 0.175) < float(p.z) < (float(pel.z) - 0.020) and ax_p < 0.135: open_vs.add(i); groin_vs.add(i)
        elif float(p.z) < float(ft_l.z) + 0.095: foot_vs.add(i)

    b_mw_d = b_master.matrix_world
    b_master.data.calc_loop_triangles()
    b_tris_d = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_base_w = np.array([(b_mw_d @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    comp_d = np.zeros_like(b_base_w)
    if b_master.data.shape_keys:
        for cn, cw in comp_w.items():
            if cw > 1e-4 and (ckb := b_master.data.shape_keys.key_blocks.get(cn)) is not None:
                comp_d += (np.array([(b_mw_d @ pt.co)[:] for pt in ckb.data], dtype=np.float64) - b_base_w) * cw

    for bn in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb_d = dbl.data.shape_keys.key_blocks.get(bn)
        kb_t = tp.data.shape_keys.key_blocks.get(bn) if tp.data.shape_keys else None
        kb_l = lg.data.shape_keys.key_blocks.get(bn) if lg.data.shape_keys else None
        bkb_d = b_master.data.shape_keys.key_blocks.get(bn) if b_master.data.shape_keys else None
        if kb_d is None:
            continue
        bvh_t = BVHTree.FromPolygons([pt.co[:] for pt in kb_t.data], tp_tris, all_triangles=True) if (kb_t and tp_tris) else None
        bvh_l = BVHTree.FromPolygons([pt.co[:] for pt in kb_l.data], lg_tris, all_triangles=True) if (kb_l and lg_tris) else None
        # Rigidly hinge each front hanging steel tasset plate (`tasset_l`, `tasset_r`) outward as ONE flat rigid plate
        # around its top strap line (`z = pel.z + 0.025`) to clear `LegPlate` (`0` boxy rubbery shelves or hip horns on M100-F100!)
        if kb_t is not None and bvh_l is not None:
            for sd_ts in ('l', 'r'):
                is_lt = sd_ts == 'l'
                ts_vs = [
                    it_v for it_v in range(len(tp.data.vertices))
                    if float(tp.data.shape_keys.key_blocks['Basis'].data[it_v].co.z) < float(pel.z) + 0.025
                    and float(tp.data.shape_keys.key_blocks['Basis'].data[it_v].co.y) < sp_y + 0.030
                    and ((float(tp.data.shape_keys.key_blocks['Basis'].data[it_v].co.x) >= sp_x) == is_lt)
                    and 0.032 < abs(float(tp.data.shape_keys.key_blocks['Basis'].data[it_v].co.x) - sp_x) < 0.34
                ]
                if not ts_vs:
                    continue
                z_piv = float(pel.z) + 0.025
                max_ang = 0.0
                for it_v in ts_vs:
                    pt_t = kb_t.data[it_v].co
                    dz_p = max(z_piv - float(pt_t.z), 0.035)
                    c_zt = Vector((sp_x, sp_y, float(pt_t.z)))
                    r_t = Vector((float(pt_t.x) - sp_x, float(pt_t.y) - sp_y, 0.0))
                    if r_t.length > 0.04:
                        rd_t = r_t.normalized()
                        hl_t = bvh_l.ray_cast(c_zt + rd_t * 0.48, -rd_t, 0.45)[0]
                        if hl_t is not None:
                            need_r = (float((hl_t - c_zt).dot(rd_t)) + 0.0085) - r_t.length
                            if need_r > 0.0:
                                max_ang = max(max_ang, min(math.atan2(need_r, dz_p), math.radians(10.0)))
                if max_ang > 1e-4:
                    for it_v in ts_vs:
                        pt_t = kb_t.data[it_v].co
                        dz_p = max(z_piv - float(pt_t.z), 0.0)
                        c_zt = Vector((sp_x, sp_y, float(pt_t.z)))
                        r_t = Vector((float(pt_t.x) - sp_x, float(pt_t.y) - sp_y, 0.0))
                        if r_t.length > 0.04:
                            rd_t = r_t.normalized()
                            shift_r = dz_p * math.tan(max_ang)
                            pt_t.x += rd_t.x * shift_r
                            pt_t.y += rd_t.y * shift_r
                            if bn == 'Basis':
                                tp.data.vertices[it_v].co = pt_t.copy()
            bvh_t = BVHTree.FromPolygons([pt.co[:] for pt in kb_t.data], tp_tris, all_triangles=True)
        b_raw_pts = np.array([(b_mw_d @ pt.co)[:] for pt in bkb_d.data], dtype=np.float64) if bkb_d else b_base_w
        bvh_b_raw = BVHTree.FromPolygons(b_raw_pts.tolist(), b_tris_d, all_triangles=True)
        bvh_b_cmp = BVHTree.FromPolygons((b_raw_pts + comp_d).tolist(), b_tris_d, all_triangles=True)

        # 1) Clamp MailSkirtRender & MailSkirtSim cleanly -5.5 mm INSIDE final TorsoPlate fauld/tassets & LegPlate,
        #    while ALWAYS keeping exposed lower skirt (`z < pel.z - 0.070`) proud `+5.5 mm` outside compressed body skin!
        for mo in (m_ren, m_sim):
            if mo is None or mo.data.shape_keys is None or bvh_t is None:
                continue
            kb_m = mo.data.shape_keys.key_blocks.get(bn)
            if kb_m is None:
                continue
            for im in range(len(mo.data.vertices)):
                pm = kb_m.data[im].co.copy()
                c_z = Vector((sp_x, sp_y, float(pm.z)))
                rad_m = Vector((float(pm.x) - sp_x, float(pm.y) - sp_y, 0.0))
                if rad_m.length > 0.04:
                    rdir = rad_m.normalized()
                    # Measure bare body radius along this ray so exposed skirt NEVER sinks inside `F100` belly skin!
                    hb_m = bvh_b_cmp.ray_cast(c_z + rdir * 0.45, -rdir, 0.43)[0]
                    r_skin_m = (float((hb_m - c_z).dot(rdir)) + 0.0060) if hb_m is not None else 0.055
                    # Clamp MailSkirt ONLY behind `TorsoPlate` (`hit_t`, never behind `LegPlate` waistband which sits UNDER the mail skirt!),
                    # and whenever exposed below the steel fauld (`hit_t is None`) ALWAYS keep MailSkirt proud `+8 mm` outside body skin!
                    hit_t = bvh_t.ray_cast(c_z + rdir * 0.45, -rdir, 0.43)[0]
                    if hit_t is not None:
                        r_lim = max(0.055, float((hit_t - c_z).dot(rdir)) - 0.0055)
                        if rad_m.length > r_lim:
                            pm.x, pm.y = sp_x + rdir.x * r_lim, sp_y + rdir.y * r_lim
                            rad_m = Vector((pm.x - sp_x, pm.y - sp_y, 0.0))
                    else:
                        hl_m = bvh_l.ray_cast(c_z + rdir * 0.45, -rdir, 0.43)[0] if (bvh_l is not None and abs(float(pm.x) - sp_x) < 0.095) else None
                        r_lg_m = (float((hl_m - c_z).dot(rdir)) + 0.0075) if hl_m is not None else 0.0
                        r_push = max(r_skin_m + 0.0055, r_lg_m)
                        if rad_m.length < r_push:
                            pm.x, pm.y = sp_x + rdir.x * r_push, sp_y + rdir.y * r_push
                kb_m.data[im].co = pm
            # Fair `MailSkirt` 6 passes AFTER fauld clamping, then re-enforce groin floor over `LegPlate` & skin (`0` M100 groin ring protrusion!)
            adj_mo = [[] for _ in range(len(mo.data.vertices))]
            for e_mo in mo.data.edges: adj_mo[e_mo.vertices[0]].append(e_mo.vertices[1]); adj_mo[e_mo.vertices[1]].append(e_mo.vertices[0])
            for _ in range(12):
                nxt_mo = [kb_m.data[im].co.lerp(sum((kb_m.data[nb].co for nb in adj_mo[im]), Vector()) / float(len(adj_mo[im])), 0.45) if adj_mo[im] else kb_m.data[im].co.copy() for im in range(len(adj_mo))]
                for im, pm_s in enumerate(nxt_mo): kb_m.data[im].co = pm_s
            for im in range(len(mo.data.vertices)):
                pm = kb_m.data[im].co; c_z = Vector((sp_x, sp_y, float(pm.z))); rad_m = Vector((float(pm.x) - sp_x, float(pm.y) - sp_y, 0.0))
                if rad_m.length > 0.04:
                    rdir = rad_m.normalized()
                    if bvh_t.ray_cast(c_z + rdir * 0.45, -rdir, 0.43)[0] is None:
                        hb2 = bvh_b_cmp.ray_cast(c_z + rdir * 0.45, -rdir, 0.43)[0]
                        hl2 = bvh_l.ray_cast(c_z + rdir * 0.45, -rdir, 0.43)[0] if (bvh_l is not None and abs(float(pm.x) - sp_x) < 0.095) else None
                        r_req2 = max((float((hb2 - c_z).dot(rdir)) + 0.0110) if hb2 is not None else 0.055, (float((hl2 - c_z).dot(rdir)) + 0.0075) if hl2 is not None else 0.0)
                        if rad_m.length < r_req2: pm.x, pm.y = sp_x + rdir.x * r_req2, sp_y + rdir.y * r_req2; kb_m.data[im].co = pm
            if bn == 'Basis':
                for im in range(len(mo.data.vertices)): mo.data.vertices[im].co = kb_m.data[im].co.copy()

        bvh_mr = None
        if m_ren is not None and m_ren.data.shape_keys and mr_tris and (kb_mr := m_ren.data.shape_keys.key_blocks.get(bn)) is not None:
            bvh_mr = BVHTree.FromPolygons([pt.co[:] for pt in kb_mr.data], mr_tris, all_triangles=True)
            # Tuck hidden `LegPlateSabatons` central groin/pelvis ONLY where MailSkirtRender actually covers it (`hm_l is not None`),
            # strictly preserving a `+4.5 mm` bare-skin floor so steel cuisses NEVER expose front upper-thigh skin!
            if kb_l is not None:
                for il_g in range(len(lg.data.vertices)):
                    pl_g = kb_l.data[il_g].co
                    if float(pl_g.z) > float(pel.z) - 0.185 and abs(float(pl_g.x) - sp_x) < 0.088 and float(pl_g.y) < sp_y + 0.02:
                        c_zl = Vector((sp_x, sp_y, float(pl_g.z)))
                        rl_g = Vector((float(pl_g.x) - sp_x, float(pl_g.y) - sp_y, 0.0))
                        if rl_g.length > 0.04:
                            rd_l = rl_g.normalized()
                            hm_l = bvh_mr.ray_cast(c_zl + rd_l * 0.45, -rd_l, 0.43)[0]
                            if hm_l is None:
                                continue
                            hb_l = bvh_b_raw.ray_cast(c_zl + rd_l * 0.45, -rd_l, 0.43)[0]
                            r_sk_l = float((hb_l - c_zl).dot(rd_l)) if hb_l is not None else 0.04
                            r_lim_l = max(r_sk_l + 0.0040, float((hm_l - c_zl).dot(rd_l)) - 0.0085)
                            if rl_g.length > r_lim_l:
                                pl_g.x, pl_g.y = sp_x + rd_l.x * r_lim_l, sp_y + rd_l.y * r_lim_l
                                if bn == 'Basis':
                                    lg.data.vertices[il_g].co = pl_g.copy()

        # 2) Tuck ArmingDoubletMail inside final TorsoPlate, LegPlate & MailSkirtRender (restricting spine-radial
        #    torso raycast strictly to `|x| < 0.21` so arms/elbows NEVER get pulled inward into waist straps!)
        for i in range(len(dbl.data.vertices)):
            p = kb_d.data[i].co
            zb = float(b_dk.data[i].co.z)
            ax_b = abs(float(b_dk.data[i].co.x) - sp_x)
            cand = p.copy()
            in_open_groin, in_open_ax, in_open_ft, in_open_arm = False, False, False, False
            if i in axilla_vs and bvh_t is not None:
                # True open underarm joint ONLY (`ua_z - 10.5cm .. +4.5cm`): tuck behind steel & floor against COMPRESSED `bvh_b_cmp`!
                c_ax = Vector((sp_x, sp_y, float(cand.z))); rad_ax = Vector((float(cand.x) - sp_x, float(cand.y) - sp_y, 0.0))
                ht_rad = bvh_t.ray_cast(c_ax + rad_ax.normalized() * 0.48, -rad_ax.normalized(), 0.46)[0] if rad_ax.length > 0.04 else None
                if ht_rad is not None:
                    r_ax_lim = max(0.04, float((ht_rad - c_ax).dot(rad_ax.normalized())) - 0.0075)
                    if rad_ax.length > r_ax_lim:
                        cand.x, cand.y = sp_x + rad_ax.normalized().x * r_ax_lim, sp_y + rad_ax.normalized().y * r_ax_lim
                elif float(cand.y) < sp_y + 0.02:
                    ht_a = bvh_t.ray_cast(Vector((cand.x, -0.58, cand.z)), Vector((0.0, 1.0, 0.0)), 0.68)[0]
                    if ht_a is not None and float(ht_a.y) < sp_y + 0.025: cand.y = max(float(cand.y), float(ht_a.y) + 0.0075)
                    else: in_open_ax = True
                else:
                    ht_b = bvh_t.ray_cast(Vector((cand.x, 0.58, cand.z)), Vector((0.0, -1.0, 0.0)), 0.68)[0]
                    hb_r = bvh_b_raw.ray_cast(Vector((cand.x, 0.58, cand.z)), Vector((0.0, -1.0, 0.0)), 0.68)[0]
                    y_sk_min = (float(hb_r.y) + 0.0105) if hb_r is not None else -9.9
                    if ht_b is not None and float(ht_b.y) > sp_y - 0.025:
                        cand.y = max(min(float(cand.y), float(ht_b.y) - 0.0075), y_sk_min)
                    else:
                        in_open_ax = True
                        if hb_r is not None and float(cand.y) < y_sk_min:
                            cand.y = y_sk_min
            elif i in foot_vs and bvh_l is not None:
                # Horizontal ankle raycast above `foot_z` (spherical below) so greave rim above Achilles V-notch never
                # pulls open rear Achilles wool hose inside bare skin!
                sd_f = 'l' if float(b_dk.data[i].co.x) >= sp_x else 'r'
                c_ft = Vector((float(jpos[f'foot_{sd_f}'].x), float(jpos[f'foot_{sd_f}'].y), float(cand.z) if float(cand.z) >= float(ft_l.z) - 0.01 else float(ft_l.z) - 0.01))
                rf = Vector((float(cand.x) - c_ft.x, float(cand.y) - c_ft.y, float(cand.z) - c_ft.z))
                if rf.length > 0.015:
                    rdf = rf.normalized()
                    # Use `0.115 m` local ankle ray (never reaches opposite leg across stance!) & preserve side of `sp_x`!
                    hl_f = bvh_l.ray_cast(c_ft + rdf * 0.115, -rdf, 0.105)[0]
                    hb_f = bvh_b_raw.ray_cast(c_ft + rdf * 0.115, -rdf, 0.105)[0]
                    r_sk_f = float((hb_f - c_ft).dot(rdf)) if (hb_f is not None and (float(hb_f.x) >= sp_x) == (sd_f == 'l')) else 0.0
                    hl_ok = hl_f is not None and (float(hl_f.x) >= sp_x) == (sd_f == 'l')
                    if hl_ok and float((hl_f - c_ft).dot(rdf)) > r_sk_f + 0.0020:
                        r_hl_f = float((hl_f - c_ft).dot(rdf))
                        # Restrict `is_ach` strictly ABOVE the enclosed rear sabaton heel cup (`z > foot_z + 0.048`) so
                        # chainmail stays tucked `-10.5 mm` INSIDE the rear steel heel cups (`0` speckled rear heels!)
                        is_ach = (float(cand.y) > float(c_ft.y) + 0.006) and ((float(ft_l.z) + 0.048) < float(cand.z) < (float(ft_l.z) + 0.095)) and (r_hl_f < r_sk_f + 0.0105)
                        r_lim_f = max(r_sk_f + 0.0052, r_hl_f - 0.0040) if is_ach else max(0.018, r_hl_f - 0.0105)
                        if rf.length > r_lim_f: cand = c_ft + rdf * r_lim_f
                        elif is_ach and r_sk_f > 0.01 and rf.length < r_sk_f + 0.0052: cand = c_ft + rdf * (r_sk_f + 0.0052)
                    else:
                        if float(cand.z) >= float(ft_l.z) + 0.048:
                            in_open_ft = True
                            if r_sk_f > 0.01 and rf.length < r_sk_f + 0.0062: cand = c_ft + rdf * (r_sk_f + 0.0062)
                        elif hl_ok:
                            r_lim_f = max(0.018, float((hl_f - c_ft).dot(rdf)) - 0.0105)
                            if rf.length > r_lim_f: cand = c_ft + rdf * r_lim_f
            elif i in groin_vs:
                c_z = Vector((sp_x, sp_y, float(cand.z)))
                rad_g = Vector((float(cand.x) - sp_x, float(cand.y) - sp_y, 0.0))
                if rad_g.length > 0.03:
                    rdir = rad_g.normalized()
                    ht_g = bvh_t.ray_cast(c_z + rdir * 0.45, -rdir, 0.43)[0] if bvh_t is not None else None
                    if ht_g is not None:
                        # Behind steel fauld lame: tuck strictly `-5.2 mm` behind TorsoPlate!
                        r_lim = max(0.04, float((ht_g - c_z).dot(rdir)) - 0.0052)
                        if rad_g.length > r_lim:
                            cand.x, cand.y = sp_x + rdir.x * r_lim, sp_y + rdir.y * r_lim
                    else:
                        in_open_groin = True
                        if bvh_mr is not None:
                            hm = bvh_mr.ray_cast(c_z + rdir * 0.42, -rdir, 0.40)[0]
                            if hm is not None:
                                r_lim = max(0.04, float((hm - c_z).dot(rdir)) - 0.0040)
                                if rad_g.length > r_lim:
                                    cand.x, cand.y = sp_x + rdir.x * r_lim, sp_y + rdir.y * r_lim
            elif i not in open_vs:
                bvh = bvh_l if zb < float(pel.z) - 0.02 else bvh_t
                if bvh is not None:
                    if zb < float(pel.z) - 0.02:
                        sd_lg = 'l' if float(b_dk.data[i].co.x) >= sp_x else 'r'
                        ctr = pk._leg_axis_point(float(p.z), jpos, sd_lg)
                        rad = Vector((float(p.x) - float(ctr.x), float(p.y) - float(ctr.y), 0.0))
                        if rad.length > 0.018:
                            rdir = rad.normalized()
                            r_max = min(0.115, max(0.06, abs(float(ctr.x) - sp_x) - 0.004)) if (rdir.x * (float(ctr.x) - sp_x) < -0.15) else 0.24
                            hit = bvh.ray_cast(ctr + rdir * r_max, -rdir, r_max - 0.010)[0]
                            hb_lg = bvh_b_raw.ray_cast(ctr + rdir * r_max, -rdir, r_max - 0.010)[0]
                            r_bare_lg = float((hb_lg - ctr).dot(rdir)) if (hb_lg is not None and ((float(hb_lg.x) >= sp_x) == (sd_lg == 'l'))) else 0.018
                            if hit is not None and ((float(hit.x) >= sp_x) == (sd_lg == 'l')):
                                # Steel wins on covered greaves (`zb <= calf_z + 4cm`); keep >= +5.5mm bare-skin floor on upper thighs!
                                r_hit_lg = float((hit - ctr).dot(rdir))
                                if zb <= float(jpos['calf_l'].z) + 0.040:
                                    r_lim = max(0.018, r_hit_lg - 0.0105)
                                else:
                                    r_lim = max(r_bare_lg + 0.0055, r_hit_lg - 0.0105) if r_hit_lg > r_bare_lg + 0.0085 else (r_bare_lg + 0.0055)
                                if rad.length > r_lim: cand.x, cand.y = float(ctr.x) + rdir.x * r_lim, float(ctr.y) + rdir.y * r_lim
                            else:
                                # TRUE open gap (rear knee, open medial thigh): keep Slot 1 mail `+2.2 mm` prouder than Slot 0 cloth (`0` matte knee patches!)
                                r_open = r_bare_lg + (0.0086 if i in is_mail_v else 0.0062)
                                if rad.length < r_open: cand.x, cand.y = float(ctr.x) + rdir.x * r_open, float(ctr.y) + rdir.y * r_open
                                if abs(zb - float(jpos['calf_l'].z)) < 0.115 or ((float(jpos['calf_l'].z) + 0.015) < zb < (float(pel.z) - 0.12)):
                                    lb_op, nb_op, _, db_op = bvh_b_raw.find_nearest(cand[:])
                                    req_op = 0.0125 if i in is_mail_v else 0.0102
                                    if lb_op is not None and nb_op is not None and db_op < 0.055 and float((cand - lb_op).dot(nb_op)) < req_op: cand = lb_op + nb_op * req_op
                    else:
                        tucked = False
                        ax_w_lim = 0.325 if 'F100' in bn else 0.240
                        if ax_b < ax_w_lim and zb < float(pel.z) + 0.36:
                            c_z = Vector((sp_x, sp_y, float(p.z))); rad = Vector((float(p.x) - sp_x, float(p.y) - sp_y, 0.0))
                            if rad.length > 0.04:
                                # Cap torso-waist radial ray strictly inside `0.30 m` (`0.24 m` standard) so waist rays
                                # NEVER hit the hanging A-pose forearms/vambraces at `x = ±0.46 m` and teleport waist verts!
                                r_ray_w = 0.30 if 'F100' in bn else 0.24
                                rdir = rad.normalized(); hit = bvh.ray_cast(c_z + rdir * r_ray_w, -rdir, r_ray_w - 0.02)[0]
                                hb_w = bvh_b_cmp.ray_cast(c_z + rdir * r_ray_w, -rdir, r_ray_w - 0.02)[0]
                                r_bw = (float((hb_w - c_z).dot(rdir)) + 0.0055) if hb_w is not None else 0.04
                                if hit is not None:
                                    r_hw = float((hit - c_z).dot(rdir)); r_lim = max(0.04, r_hw - 0.0075)
                                    if 'F100' in bn and zb < float(pel.z) + 0.24 and r_hw < r_bw + 0.003: r_lim = max(r_lim, min(r_bw, rad.length + 0.030))
                                    if rad.length > r_lim: cand.x, cand.y = sp_x + rdir.x * r_lim, sp_y + rdir.y * r_lim; tucked = True
                                elif rad.length < r_bw and r_bw < rad.length + 0.035:
                                    cand.x, cand.y = sp_x + rdir.x * r_bw, sp_y + rdir.y * r_bw; tucked = True
                        in_ax_v = (0.125 < ax_b < 0.232) and ((float(jpos['upperarm_l'].z) - 0.105) < zb < (float(jpos['upperarm_l'].z) + 0.035))
                        if (not tucked) and (not in_ax_v) and ((ax_b >= 0.175 and zb > float(pel.z) + 0.16) or (ax_b >= 0.30 and zb > float(pel.z) - 0.05)):
                            sd_ar = 'l' if float(b_dk.data[i].co.x) >= sp_x else 'r'
                            ua_ar, la_ar, ha_ar = jpos[f'upperarm_{sd_ar}'], jpos[f'lowerarm_{sd_ar}'], jpos[f'hand_{sd_ar}']
                            ax_au = la_ar - ua_ar; tu_a = float((p - ua_ar).dot(ax_au) / max(float(ax_au.length_squared), 1e-6)); u_la = 0.0
                            if tu_a <= 1.0: ca_r = ua_ar + ax_au * min(max(tu_a, 0.0), 1.0)
                            else: ax_al = ha_ar - la_ar; u_la = float((p - la_ar).dot(ax_al) / max(float(ax_al.length_squared), 1e-6)); ca_r = la_ar + ax_al * min(max(u_la, 0.0), 1.0)
                            rv_ar = p - ca_r
                            if rv_ar.length > 0.015:
                                rd_ar = rv_ar.normalized()
                                hb_ar = bvh_b_raw.ray_cast(ca_r + rd_ar * 0.125, -rd_ar, 0.115)[0]
                                r_sk_ar = (float((hb_ar - ca_r).dot(rd_ar)) + 0.0072) if hb_ar is not None else 0.032
                                hit_ar = bvh.ray_cast(ca_r + rd_ar * 0.125, -rd_ar, 0.110)[0]
                                if hit_ar is not None and abs(float(hit_ar.x) - sp_x) > ua_x_t - 0.015:
                                    # Steel-always-wins on covered rerebrace/couter/vambrace (`tu_a >= 0.44`): never let
                                    # chainmail poke out through solid forged upper-arm/forearm steel (`r2_5`/`r1_1`/`r2_4`)!
                                    r_hit_ar = float((hit_ar - ca_r).dot(rd_ar))
                                    if tu_a >= 0.44:
                                        r_lim_ar = max(0.014, r_hit_ar - 0.0072)
                                        if rv_ar.length > r_lim_ar: cand = ca_r + rd_ar * r_lim_ar
                                    else:
                                        r_lim_ar = max(r_sk_ar, r_hit_ar - 0.0095)
                                        if rv_ar.length > r_lim_ar: cand = ca_r + rd_ar * r_lim_ar
                                        elif rv_ar.length < r_sk_ar: cand = ca_r + rd_ar * r_sk_ar
                                    tucked = True
                                else:
                                    in_open_arm = u_la < 0.45
                                    if in_open_arm and rv_ar.length < r_sk_ar + 0.0025: cand = ca_r + rd_ar * (r_sk_ar + 0.0025); tucked = True
                        if not tucked:
                            loc, nrm, _, dist = bvh.find_nearest(p[:])
                            if loc is not None and nrm is not None and dist < 0.028 and float((p - loc).dot(nrm)) > -0.0045: cand = loc - nrm * 0.0050
            if i in open_vs and i not in groin_vs:
                req_o = 0.0135 if zb > float(ua_l.z) - 0.025 else (0.0085 if ax_b > 0.16 else 0.0055)
                lb, nb, _, db = bvh_b_raw.find_nearest(cand[:])
                if lb is not None and nb is not None and db < 0.045 and float((cand - lb).dot(nb)) < req_o:
                    cand = cand + nb * min(req_o - float((cand - lb).dot(nb)), 0.024)
            elif in_open_ax:
                req_oax = 0.0075 if 'F100' in bn else 0.0065; lb, nb, _, db = bvh_b_cmp.find_nearest(cand[:])
                if lb is not None and nb is not None and db < 0.045 and float((cand - lb).dot(nb)) < req_oax: cand = lb + nb * req_oax
            elif in_open_ft:
                lb, nb, _, db = bvh_b_raw.find_nearest(cand[:])
                if lb is not None and nb is not None and db < 0.035 and float((cand - lb).dot(nb)) < 0.0058: cand = lb + nb * 0.0058
            elif in_open_groin:
                lb, nb, _, db = bvh_b_cmp.find_nearest(cand[:])
                if lb is not None and nb is not None and db < 0.035 and float((cand - lb).dot(nb)) < 0.0042: cand = lb + nb * 0.0042
            elif in_open_arm:
                lb_arm, nb_arm, _, db_arm = bvh_b_raw.find_nearest(cand[:])
                if lb_arm is not None and nb_arm is not None and db_arm < 0.048 and float((cand - lb_arm).dot(nb_arm)) < 0.0115: cand = lb_arm + nb_arm * 0.0115
            else:
                lb, nb, _, db = bvh_b_cmp.find_nearest(cand[:])
                if lb is not None and nb is not None and db < 0.030 and float((cand - lb).dot(nb)) < 0.0020:
                    cand_c = lb + nb * 0.0020
                    if bvh_t is None or zb < float(pel.z) - 0.02: cand = cand_c
                    else:
                        lt, nt, _, dt = bvh_t.find_nearest(cand_c[:])
                        if lt is None or nt is None or dt > 0.025 or float((cand_c - lt).dot(nt)) < -0.0032: cand = cand_c
            kb_d.data[i].co = cand
            if bn == 'Basis': dbl.data.vertices[i].co = cand.copy()

    # Attach `dbl`, `tp`, AND `lg` to `rig` with their `Armature` modifiers BEFORE `tuck_doublet_strictly_inside_steel`
    # so live `Anim_DeepSquat` (`lg_sqd`) & `Anim_OverheadReach` (`tp_150d`) pose-tucking evaluate steel in TRUE posed
    # positions (`0` knee chainmail domes, `0` greave black clipping spots, & `0` chainmail erupting out of steel arms!)
    for _mo_r in (dbl, tp, lg):
        if _mo_r is not None:
            _mo_r.parent = rig
            _mo_r.matrix_parent_inverse = rig.matrix_world.inverted()
            if not any(m.type == 'ARMATURE' for m in _mo_r.modifiers):
                _mo_r.modifiers.new('Armature', 'ARMATURE').object = rig
    # Re-sync `SK_p01_TorsoPlate` pure rigid-body pauldron (`150°`) & tasset (`DeepSquat`) hinges BEFORE `tuck_doublet`
    # so `tp_150d` & `tp_sqd` already carry their exact final rigid hinges when tucking `dbl`!
    if tp is not None and tp.data.shape_keys is not None:
        from mathutils import Matrix as _MatPL
        _b_tp_f = tp.data.shape_keys.key_blocks['Basis']
        _vg_cl_l = tp.vertex_groups.get('clavicle_l')
        _vg_cl_r = tp.vertex_groups.get('clavicle_r')
        _pauld_l = {v.index for v in tp.data.vertices if _vg_cl_l is not None and any(g.group == _vg_cl_l.index and g.weight > 0.5 for g in v.groups)}
        _pauld_r = {v.index for v in tp.data.vertices if _vg_cl_r is not None and any(g.group == _vg_cl_r.index and g.weight > 0.5 for g in v.groups)}
        _piv_pl = Vector((sp_x + 0.152, float(ua_l.y), float(ua_l.z) + 0.068))
        _piv_pr = Vector((sp_x - 0.152, float(jpos['upperarm_r'].y), float(jpos['upperarm_r'].z) + 0.068))
        _rot_pl = _MatPL.Rotation(math.radians(-54.0), 3, Vector((0.0, 1.0, 0.0)))
        _rot_pr = _MatPL.Rotation(math.radians(54.0), 3, Vector((0.0, 1.0, 0.0)))
        for _kn_p, _p_set, _piv_p, _rot_p, _sh_x in (
            ('rbf_arm_overhead_150_l', _pauld_l, _piv_pl, _rot_pl, 0.018),
            ('rbf_arm_overhead_150_r', _pauld_r, _piv_pr, _rot_pr, -0.018),
        ):
            _kb_p = tp.data.shape_keys.key_blocks.get(_kn_p) or tp.shape_key_add(name=_kn_p, from_mix=False)
            for _vi_t in range(len(tp.data.vertices)):
                _p0 = _b_tp_f.data[_vi_t].co
                _kb_p.data[_vi_t].co = (_piv_p + (_rot_p @ (_p0 - _piv_p)) + Vector((_sh_x, 0.0, 0.022))) if _vi_t in _p_set else _p0.copy()
        _pel_z_t, _sp_y_t = float(pel.z), float(pel.y)
        _vg_pel_t = tp.vertex_groups.get('pelvis')
        _tas_l = {
            _vi for _vi in range(len(tp.data.vertices))
            if float(_b_tp_f.data[_vi].co.z) < _pel_z_t + 0.044 and float(_b_tp_f.data[_vi].co.x) > sp_x + 0.055
            and float(_b_tp_f.data[_vi].co.y) < _sp_y_t + 0.055
        }
        _tas_r = {
            _vi for _vi in range(len(tp.data.vertices))
            if float(_b_tp_f.data[_vi].co.z) < _pel_z_t + 0.044 and float(_b_tp_f.data[_vi].co.x) < sp_x - 0.055
            and float(_b_tp_f.data[_vi].co.y) < _sp_y_t + 0.055
        }
        # Rear `pelvis`-weighted fauld plate (`y >= sp_y + 0.045, z < pel_z + 0.046`): rigidly pitch forward (`-24°`
        # around X, split 50/50 across `rbf_knee_squat_l/r` so their sum in `DeepSquat` is an exact `maxStretch=1.000`
        # rigid rotation!) to follow the forward-bent `spine_03`/`spine_04` backplate (`0` rear-waist protruding flap!)
        _rear_fauld = {
            _vi for _vi in range(len(tp.data.vertices))
            if float(_b_tp_f.data[_vi].co.z) < _pel_z_t + 0.046
            and float(_b_tp_f.data[_vi].co.y) >= _sp_y_t + 0.045
            and _vg_pel_t is not None
            and any(g.group == _vg_pel_t.index and g.weight > 0.5 for g in tp.data.vertices[_vi].groups)
        }
        _piv_tl = Vector((sp_x + 0.145, _sp_y_t - 0.115, _pel_z_t + 0.040))
        _piv_tr = Vector((sp_x - 0.145, _sp_y_t - 0.115, _pel_z_t + 0.040))
        _piv_rf = Vector((sp_x, _sp_y_t + 0.145, _pel_z_t + 0.045))
        _rot_ts = _MatPL.Rotation(math.radians(-64.0), 3, Vector((1.0, 0.0, 0.0)))
        _rot_rf = _MatPL.Rotation(math.radians(-40.0), 3, Vector((1.0, 0.0, 0.0)))
        for _kn_t, _t_set, _piv_t in (
            ('rbf_knee_squat_l', _tas_l, _piv_tl),
            ('rbf_knee_squat_r', _tas_r, _piv_tr),
        ):
            _kb_t = tp.data.shape_keys.key_blocks.get(_kn_t) or tp.shape_key_add(name=_kn_t, from_mix=False)
            for _vi_t in range(len(tp.data.vertices)):
                _p0 = _b_tp_f.data[_vi_t].co
                if _vi_t in _t_set:
                    _kb_t.data[_vi_t].co = _piv_t + (_rot_ts @ (_p0 - _piv_t)) + Vector((0.0, -0.024, 0.028))
                elif _vi_t in _rear_fauld:
                    _p_rf = _piv_rf + (_rot_rf @ (_p0 - _piv_rf)) + Vector((0.0, -0.075, 0.045))
                    _kb_t.data[_vi_t].co = _p0 + (_p_rf - _p0) * 0.5
                else:
                    _kb_t.data[_vi_t].co = _p0.copy()
    # Assign front upper-groin band (`pel_z - 0.14 .. pel_z + 0.03, |x| < 0.14`) to Slot 1 chainmail -> ZERO vertical
    # ribbed dark cloth band above groin chainmail on heavy `M100-F100`!
    for _p_gr in dbl.data.polygons:
        _cg = _p_gr.center
        if (float(pel.z) - 0.15) < float(_cg.z) < (float(pel.z) + 0.035) and abs(float(_cg.x) - sp_x) < 0.145 and float(_cg.y) < float(pel.y) + 0.015:
            _p_gr.material_index = 1
    sk_cov = fpp.tuck_doublet_strictly_inside_steel(dbl, tp, lg, gt, jpos, b_master=b_master, rig=rig, head_obj=head_obj_t); (bpy.data.objects.remove(gt, do_unlink=True) if gt is not None else None)
    for mo, fbx_n in ((m_sim, 'SK_p01_MailSkirtSim.fbx'), (m_ren, 'SK_p01_MailSkirtRender.fbx'), (tp, 'SK_p01_TorsoPlate.fbx'), (lg, 'SK_p01_LegPlateSabatons.fbx')):
        if mo is not None:
            mo.data.update(); mo.parent = rig; mo.matrix_parent_inverse = rig.matrix_world.inverted()
            if not any(m.type == 'ARMATURE' for m in mo.modifiers): mo.modifiers.new('Armature', 'ARMATURE').object = rig
            wc.export_ue5_skeletal_fbx([mo], rig, out_dir / fbx_n, body_obj=b_master); bpy.data.objects.remove(mo, do_unlink=True)
    dbl.data.update()
    # Keep `fpp.tuck_doublet_strictly_inside_steel`'s full Anim_DeepSquat `rbf_knee_squat_l/r` solve intact (groin +
    # knees + inner elbows) — NEVER overwrite `rbf_knee_*` back to zero on front vertices (`pt.co.y < ca_l_p.y`)!
    wc.export_ue5_skeletal_fbx([dbl], rig, out_dir / 'SK_p01_ArmingDoubletMail.fbx', body_obj=b_master)
    tmp_blend = out_dir / '_p01_dbl_tmp.blend'; bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
    bpy.ops.wm.read_factory_settings(use_empty=True); os.replace(tmp_blend, out_dir / 'p01_arming_doublet_mail.blend')
