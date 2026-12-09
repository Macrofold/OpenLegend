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
    # Smooth out protruding medial inner-calf strap nub (`z in 0.24..calf_z-0.03`, `r_med > 0.056 m`) -> 0 dark inner-shin tab!
    for v_mc in bm_lg_in.verts:
        if (z_ft_p + 0.14) < float(v_mc.co.z) < (float(ca_l.z) - 0.02):
            sd_m = 'l' if float(v_mc.co.x) >= mid_xs else 'r'
            ax_m = pk._leg_axis_point(float(v_mc.co.z), jpos, sd_m)
            dx_m = float(v_mc.co.x) - float(ax_m.x)
            is_med = (dx_m < -0.048) if sd_m == 'l' else (dx_m > 0.048)
            if is_med:
                v_mc.co.x = float(ax_m.x) + (-0.048 if sd_m == 'l' else 0.048)
    for _ in range(6):
        nxt_ak = [(v, v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges)), 0.44)) for v in bm_lg_in.verts if v.index not in (in_v_lg - out_v_lg) and v.link_edges and (z_ft_p + 0.005) < float(v.co.z) < (z_ft_p + 0.165) and float(v.co.y) > float(pel_l.y) + 0.005]
        for v, ca in nxt_ak: v.co = ca
    bm_lg_in.normal_update(); bm_lg_in.to_mesh(legs.data); bm_lg_in.free(); legs.data.update()
    import ue5_hand_polish as hp_lg
    hp_lg.untangle_folded_surface_faces(legs, mid_xs, float(pel_l.y), z_min=z_ft_p + 0.04, z_max=float(pel_l.z), passes=3)
    ah.enforce_all_build_body_clearance(
        legs, b_master, min_clearance_m=0.0045,
        compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
        include_basis=True, smooth_iters=1, tuck_inner_walls=False, max_push_m=0.010,
    )
    maps_l = am.export_gate1_direct_maps('p01', 'p01_legs', tex_dir, 'p01_Legs', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(legs, 'MI_p01_LegsSteel', maps_l)
    crisp_plate_normals(legs)
    # Transfer exact 8-influence `b_posed_l` weights including `calf_knee_*` & `thigh_fwd/bck/in/out_*` corrective bones
    # (`smooth_iters=8` keeps front knee poleyn rigid & smooth in DeepSquat with ZERO bare knee/shin skin protrusion!)
    ah.transfer_body_weights_exact(legs, b_posed_l, rig, smooth_iters=8)
    legs.matrix_parent_inverse = rig.matrix_world.inverted()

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
    bmesh.ops.bisect_plane(bm_st, geom=list(bm_st.verts) + list(bm_st.edges) + list(bm_st.faces), dist=1e-5, plane_co=Vector((mid_xs, float(pel_l.y), z_ft_p + 0.082)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True)
    bm_st.normal_update(); bm_st.to_mesh(sabs.data); bm_st.free(); sabs.data.update(); remove_tiny_fragments(sabs, min_faces=40)
    # Taper hidden upper sabaton rim cleanly inside greave cuff (`z > z_ft_p + 0.054`) -> 0 dark vertical rear ankle flaps!
    for vs in sabs.data.vertices:
        if float(vs.co.z) > z_ft_p + 0.054:
            sd_e = 'l' if float(vs.co.x) >= mid_xs else 'r'; c_sb = pk._leg_axis_point(float(vs.co.z), jpos, sd_e)
            ts = min(max((float(vs.co.z) - (z_ft_p + 0.054)) / 0.028, 0.0), 1.0); ws = ts * ts * (3.0 - 2.0 * ts)
            vs.co.x = float(c_sb.x) + (float(vs.co.x) - float(c_sb.x)) * (1.0 - 0.10 * ws)
            vs.co.y = float(c_sb.y) + (float(vs.co.y) - float(c_sb.y)) * (1.0 - 0.10 * ws)
    sabs.data.update()
    maps_s = am.export_gate1_direct_maps('p01', 'p01_sabatons', tex_dir, 'p01_Sabatons', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(sabs, 'MI_p01_SabatonsSteel', maps_s); crisp_plate_normals(sabs)
    ah.transfer_body_weights_exact(sabs, b_posed_l, rig, smooth_iters=4); hr.fold_sabaton_toe_weights(sabs)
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
    crisp_plate_normals(legs)
    rh.fold_unposed_helper_weights(legs, rig, strict_lr_x=True, mid_x=mid_xs, preserve_all_rig_bones=True)
    uv_l = garment_bake.check_contiguous_uv_charts(legs, per_material_slot=True, max_islands_by_slot={0: 48, 1: 84}, min_fill_by_slot={0: 0.40, 1: 0.34}, mirrored_slots={1})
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
    legs.data.update()
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed_l, rim_inset_m=0.028, name='SM_p01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_p01_Legs_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_p01_LegPlateSabatons.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_legs_sabatons.blend'))
    res['legPlate'] = {'tris': tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': slot_cnt_l, 'morphs': morphs_l, 'uvAudit': uv_l, 'maps': {'legs': maps_l, 'sabatons': maps_s}, 'fbx': (out_dir / 'SK_p01_LegPlateSabatons.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Legs_ClipProxy.fbx').as_posix()}

    # Piece 4: SK_p01_Gauntlets30 — 100% intact 4K articulated steel lames & oiled leather palm + topological 30-bone rigging!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gaunt, _ = load_gate1_p01('p01_gauntlets', 'SK_p01_Gauntlets30', gate1_dir)
    ah.keep_top_n_components(gaunt, n_keep=2)
    # Delete hidden deep-interior gauntlet forearm end-cap plugs while preserving rolled steel hourglass cuff rim!
    hr.strip_forearm_inner_cuff_plugs(gaunt, jpos, u_max=0.84)
    fpp.decimate_preserving_uvs(gaunt, 0.72, name='_GauntBudget')
    maps_g = am.export_gate1_direct_maps('p01', 'p01_gauntlets', tex_dir, 'p01_Gauntlets', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(gaunt, 'MI_p01_GauntletsSteel', maps_g)
    crisp_plate_normals(gaunt)
    uv_g = garment_bake.check_contiguous_uv_charts(gaunt, max_islands=84, min_fill=0.45, mirrored_uv=True)
    import ue5_hand_polish as hp_p
    hpr.register_donor_hand_and_fingers_3d(gaunt, b_posed_g, jpos, slim_fingers=False, preserve_hard_surface=True)
    hr.skin_30bone_hand_topological(gaunt, b_posed_g, rig, jpos, rigid_plates=True, complete_distal=False)
    met_vs_g = hp_p.metallic_vertex_set(gaunt, maps_g['orm'], thresh=0.35)
    hco.fit_donor_30bone_hand_over_body(gaunt, b_posed_g, jpos, min_clr=0.0020, preserve_hard_surface=True, skip_verts=met_vs_g, enclose_bare_skin=True)
    n_fingers = hr.skin_30bone_hand_topological(gaunt, b_posed_g, rig, jpos, rigid_plates=True, complete_distal=True)
    met_vs_g = hp_p.metallic_vertex_set(gaunt, maps_g['orm'], thresh=0.35)
    hpr.apply_rigid_gauntlet_phalanx_weights(gaunt, rig, jpos, maps_g['orm'])
    hp_p.clean_bracer_cuff_spikes(gaunt, jpos)
    hp_p.enforce_zero_poke_curled_hand(gaunt, b_posed_g, rig, jpos, min_clr=0.0024, max_total_push=0.0045, skip_verts=met_vs_g)
    hp_p.untangle_folded_hand_triangles(gaunt, jpos, passes=3, skip_verts=met_vs_g)
    morphs_g = wc.transfer_multibuild_morphs_from_body(gaunt, b_master, clearance_m=0.0030, compression_weights={'compress_cuff_wrist': 1.0})
    rh.regularize_morph_deltas(gaunt, iters=8)
    # Smoothly scale flared hourglass steel cuffs around forearm bone axis across all 9 builds (0 M100-F100 wrist poke!)
    hr.scale_forearm_cuffs_smoothly_all_builds(
        gaunt, b_master, jpos, ease_m=0.0055, heavy_ease_extra_m=0.0130, max_scale=1.36,
        compression_weights={'compress_cuff_wrist': 1.0},
    )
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
            dy_reg = float(np.clip(max(hy_mid - my_mid, (float(hb_pts[:, 1].max()) + 0.014) - float(hm_pts[:, 1].max())), -0.06, 0.075))
            dz_reg = float(np.clip((float(hb_pts[:, 2].max()) + 0.014) - float(hm_pts[:, 2].max()), -0.01, 0.025))
            piv_h = Vector((h_ctr.x, my_mid + dy_reg, z_hd_reg + 0.04))
            for vh_reg in h_closed.data.vertices:
                p_r = Vector((vh_reg.co.x, vh_reg.co.y + dy_reg, vh_reg.co.z + dz_reg))
                vh_reg.co = Vector((piv_h.x + (p_r.x - piv_h.x) * 1.055, piv_h.y + (p_r.y - piv_h.y) * 1.055, piv_h.z + (p_r.z - piv_h.z) * 1.038))
            print(f'  Rigidly registered+scaled p01 helm onto v2 head: dy={dy_reg*100:+.2f}cm dz={dz_reg*100:+.2f}cm', flush=True)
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
    am.assign_unified_pbr_slot(h_closed, 'MI_p01_HelmSteel', maps_h)
    while len(h_closed.data.materials) > 1:
        h_closed.data.materials.pop(index=len(h_closed.data.materials) - 1)
    h_closed.data.materials.append(bpy.data.materials.get('MI_p01_ArmingDoublet') or fresh_mat('MI_p01_ArmingDoublet'))
    crisp_plate_normals(h_closed)
    armor_rig.skin_armor_piece(h_closed, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_closed.matrix_parent_inverse = rig.matrix_world.inverted()
    h_open = ah.derive_sculpted_open_visor_helm(h_closed, head_obj, h_ctr, jpos, name='SK_p01_HelmOpen')
    fpp.decimate_preserving_uvs(h_open, 0.74, name='_HelmOpenBudget')
    m0_ho = {vi for p in h_open.data.polygons if p.material_index == 0 for vi in p.vertices}
    m1_ho = {vi for p in h_open.data.polygons if p.material_index == 1 for vi in p.vertices}
    for vi_in in sorted(m1_ho - m0_ho):
        pv_in = h_open.data.vertices[vi_in].co
        if (float(pv_in.y) > float(h_ctr.y) or float(pv_in.z) > float(jpos['head'].z) + 0.12) and (dv_in := pv_in - h_ctr).length > 0.04:
            h_open.data.vertices[vi_in].co -= dv_in.normalized() * 0.0070
    for p_ho in h_open.data.polygons:
        if p_ho.material_index == 1 and float(p_ho.normal.dot((p_ho.center - h_ctr).normalized())) > 0.15: p_ho.material_index = 0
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

    # Measure actual per-build `head_obj` XY/Z fullness ratios so rigid armets clear F050/F100 cheeks & double chin!
    head_ratios: dict[str, tuple[float, float]] = {}
    if head_obj is not None and head_obj.data.shape_keys is not None:
        h_mw = head_obj.matrix_world
        b_h = np.array([(h_mw @ pt.co)[:] for pt in head_obj.data.shape_keys.key_blocks['Basis'].data], dtype=np.float64)
        hm_m = b_h[:, 2] >= float(jpos['neck_01'].z) - 0.02
        base_wx = max(float(b_h[hm_m, 0].max() - b_h[hm_m, 0].min()), 0.14)
        base_wy = max(float(b_h[hm_m, 1].max() - b_h[hm_m, 1].min()), 0.16)
        for bn_h in all_corners:
            hkb = head_obj.data.shape_keys.key_blocks.get(bn_h)
            if hkb is None:
                continue
            pts_h = np.array([(h_mw @ pt.co)[:] for pt in hkb.data], dtype=np.float64)
            rx = max(float(pts_h[hm_m, 0].max() - pts_h[hm_m, 0].min()) / base_wx, 1.0)
            ry = max(float(pts_h[hm_m, 1].max() - pts_h[hm_m, 1].min()) / base_wy, 1.0)
            head_ratios[bn_h] = (max(rx, ry), 1.0)

    def _head_locked_morphs(ho) -> list[str]:
        if ho.data.shape_keys is None:
            ho.shape_key_add(name='Basis', from_mix=False)
        names_h = []
        for bn_h in dict.fromkeys((*all_corners, 'stature_scale')):
            kb = ho.shape_key_add(name=bn_h, from_mix=False)
            base_xy = 1.125 if 'F100' in bn_h else (1.065 if 'F050' in bn_h else (0.985 if bn_h == 'M000_F000' else (1.045 if 'M100' in bn_h else 1.0)))
            meas_xy = head_ratios.get(bn_h, (1.0, 1.0))[0]
            sc_xy = max(base_xy, meas_xy * 1.03) if bn_h != 'stature_scale' else 1.0
            sc_z = 1.05 if bn_h == 'stature_scale' else (1.035 if 'F100' in bn_h else (1.018 if 'F050' in bn_h else 1.0))
            dz_f = -0.004 if 'F100' in bn_h else (-0.002 if 'F050' in bn_h else 0.0)
            for iv_h, vh_p in enumerate(ho.data.vertices):
                d = vh_p.co - h_ctr
                kb.data[iv_h].co = Vector((h_ctr.x + d.x * sc_xy, h_ctr.y + d.y * sc_xy, h_ctr.z + d.z * sc_z + dz_f))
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
    rig, b_master, _, jpos, _ = garment_body.load_ue5_master_body(body_fbx)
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
    fpk.tuck_vambrace_inside_gauntlets(tp, gt, jpos)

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
        if float(p.z) > float(nk.z) - 0.058 and ax_p < 0.115: open_vs.add(i)
        elif (float(ua_l.z) - 0.315) < float(p.z) < (float(ua_l.z) + 0.050) and 0.090 < ax_p < ua_x_t + 0.045: axilla_vs.add(i)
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
            for _ in range(6):
                nxt_mo = [kb_m.data[im].co.lerp(sum((kb_m.data[nb].co for nb in adj_mo[im]), Vector()) / float(len(adj_mo[im])), 0.42) if adj_mo[im] else kb_m.data[im].co.copy() for im in range(len(adj_mo))]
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
                # Front breastplate (`ht_a.y < sp_y + 0.025`) vs rear backplate (`ht_b.y > sp_y - 0.025`): ALWAYS tuck behind steel!
                if float(cand.y) < sp_y + 0.02:
                    ht_a = bvh_t.ray_cast(Vector((cand.x, -0.58, cand.z)), Vector((0.0, 1.0, 0.0)), 0.68)[0]
                    if ht_a is not None and float(ht_a.y) < sp_y + 0.025:
                        cand.y = max(float(cand.y), float(ht_a.y) + 0.0060)
                        if 0.125 <= ax_b < 0.295:
                            req_ax_f = 0.0145 if 'F100' in bn else 0.0105; lb_a, nb_a, _, db_a = bvh_b_raw.find_nearest(cand[:])
                            if lb_a is not None and nb_a is not None and db_a < 0.045 and float((cand - lb_a).dot(nb_a)) < req_ax_f: cand = lb_a + nb_a * req_ax_f
                        if ax_b < 0.165: cand.y = max(float(cand.y), float(ht_a.y) + 0.0060)
                        else:
                            cand.y = max(float(cand.y), float(ht_a.y) + 0.0035); lb_ap, nb_ap, _, db_ap = bvh_b_raw.find_nearest(cand[:])
                            if lb_ap is not None and nb_ap is not None and db_ap < 0.045 and float((cand - lb_ap).dot(nb_ap)) < 0.0065: cand = lb_ap + nb_ap * 0.0065
                    else: in_open_ax = True
                else:
                    ht_b = bvh_t.ray_cast(Vector((cand.x, 0.58, cand.z)), Vector((0.0, -1.0, 0.0)), 0.68)[0]
                    if ht_b is not None and float(ht_b.y) > sp_y - 0.025:
                        cand.y = min(float(cand.y), float(ht_b.y) - 0.0065); req_ax_b = 0.0145 if 'F100' in bn else 0.0095
                        lb_b, nb_b, _, db_b = bvh_b_raw.find_nearest(cand[:])
                        if lb_b is not None and nb_b is not None and db_b < 0.045 and float((cand - lb_b).dot(nb_b)) < req_ax_b: cand = lb_b + nb_b * req_ax_b
                        cand.y = min(float(cand.y), float(ht_b.y) - 0.0065)
                    else: in_open_ax = True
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
                        is_ach = (float(cand.y) > float(c_ft.y) + 0.006) and (float(cand.z) < float(ft_l.z) + 0.088) and (r_hl_f < r_sk_f + 0.0105)
                        r_lim_f = max(r_sk_f + 0.0052, r_hl_f - 0.0040) if is_ach else max(0.018, r_hl_f - 0.0105)
                        if rf.length > r_lim_f: cand = c_ft + rdf * r_lim_f
                        elif is_ach and r_sk_f > 0.01 and rf.length < r_sk_f + 0.0052: cand = c_ft + rdf * (r_sk_f + 0.0052)
                    else:
                        in_open_ft = True
                        if r_sk_f > 0.01 and rf.length < r_sk_f + 0.0062: cand = c_ft + rdf * (r_sk_f + 0.0062)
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
                                # Recess strictly `-10.5 mm` inside closed steel greaves & front/outer cuisses (`0` dark-cloth bleed in `cu_legs_back` & `fp_squat`!);
                                # keep bare-skin floor ONLY on medial `F100` inner thigh edges (`ax <= 0.158`) where cuisse margins are tight!
                                r_hit_lg = float((hit - ctr).dot(rdir))
                                is_med_f100 = ('F100' in bn) and (zb > float(jpos['calf_l'].z) - 0.055) and (abs(float(p.x) - sp_x) <= 0.180)
                                r_lim = max(r_bare_lg + 0.0062, r_hit_lg - 0.0085) if is_med_f100 else max(0.018, r_hit_lg - 0.0105)
                                if r_hit_lg > r_lim + 0.0038: r_lim = min(r_lim, r_hit_lg - 0.0038)
                                if rad.length > r_lim: cand.x, cand.y = float(ctr.x) + rdir.x * r_lim, float(ctr.y) + rdir.y * r_lim
                                elif is_med_f100 and rad.length < r_bare_lg + 0.0062: cand.x, cand.y = float(ctr.x) + rdir.x * (r_bare_lg + 0.0062), float(ctr.y) + rdir.y * (r_bare_lg + 0.0062)
                            else:
                                # TRUE open gap (rear knee, open medial thigh): keep Slot 1 mail `+2.2 mm` prouder than Slot 0 cloth (`0` matte knee patches!)
                                r_open = r_bare_lg + (0.0086 if i in is_mail_v else 0.0062)
                                if rad.length < r_open: cand.x, cand.y = float(ctr.x) + rdir.x * r_open, float(ctr.y) + rdir.y * r_open
                                if abs(zb - float(jpos['calf_l'].z)) < 0.115 or ((float(jpos['calf_l'].z) + 0.015) < zb < (float(pel.z) - 0.14)):
                                    lb_op, nb_op, _, db_op = bvh_b_raw.find_nearest(cand[:])
                                    req_op = 0.0096 if i in is_mail_v else 0.0072
                                    if lb_op is not None and nb_op is not None and db_op < 0.055 and float((cand - lb_op).dot(nb_op)) < req_op: cand = lb_op + nb_op * req_op
                    else:
                        tucked = False
                        ax_w_lim = 0.285 if 'F100' in bn else 0.220
                        if ax_b < ax_w_lim and zb < float(pel.z) + 0.30:
                            c_z = Vector((sp_x, sp_y, float(p.z))); rad = Vector((float(p.x) - sp_x, float(p.y) - sp_y, 0.0))
                            if rad.length > 0.04:
                                rdir = rad.normalized(); hit = bvh.ray_cast(c_z + rdir * 0.48, -rdir, 0.46)[0]
                                hb_w = bvh_b_raw.ray_cast(c_z + rdir * 0.48, -rdir, 0.46)[0]
                                r_bw = (float((hb_w - c_z).dot(rdir)) + 0.0055) if hb_w is not None else 0.04
                                if hit is not None:
                                    r_hw = float((hit - c_z).dot(rdir)); r_lim = max(0.04, r_hw - 0.0052)
                                    if 'F100' in bn and r_hw < r_bw + 0.0040: r_lim = max(r_lim, r_bw)
                                    if rad.length > r_lim: cand.x, cand.y = sp_x + rdir.x * r_lim, sp_y + rdir.y * r_lim; tucked = True
                                elif rad.length < r_bw:
                                    cand.x, cand.y = sp_x + rdir.x * r_bw, sp_y + rdir.y * r_bw; tucked = True
                        in_ax_v = (0.125 < ax_b < 0.232) and ((float(jpos['upperarm_l'].z) - 0.305) < zb < (float(jpos['upperarm_l'].z) + 0.035))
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
                                    r_hit_ar = float((hit_ar - ca_r).dot(rd_ar))
                                    # Distal forearm (`u_la >= 0.40`) recesses inside steel EXCEPT where `F100` steel margin leaves bare skin exposed!
                                    if u_la >= 0.40: r_lim_ar = max(r_sk_ar - 0.0018, r_hit_ar - 0.0055) if ('F100' in bn and r_hit_ar < r_sk_ar - 0.0010) else max(0.018, r_hit_ar - 0.0055)
                                    else:
                                        r_lim_ar = max(r_sk_ar, r_hit_ar - 0.0055)
                                        if r_hit_ar > r_sk_ar + 0.0032: r_lim_ar = min(r_lim_ar, r_hit_ar - 0.0032)
                                    if rv_ar.length > r_lim_ar: cand = ca_r + rd_ar * r_lim_ar
                                    elif (u_la < 0.40 or ('F100' in bn and r_hit_ar < r_sk_ar - 0.0010)) and rv_ar.length < r_lim_ar: cand = ca_r + rd_ar * r_lim_ar
                                    tucked = True
                                else:
                                    in_open_arm = u_la < 0.45
                                    if in_open_arm and rv_ar.length < r_sk_ar + 0.0025: cand = ca_r + rd_ar * (r_sk_ar + 0.0025); tucked = True
                        if not tucked:
                            loc, nrm, _, dist = bvh.find_nearest(p[:])
                            if loc is not None and nrm is not None and dist < 0.028 and float((p - loc).dot(nrm)) > -0.0045: cand = loc - nrm * 0.0050
            if i in open_vs and i not in groin_vs:
                req_o = 0.0085 if ax_b > 0.16 else 0.0055; lb, nb, _, db = bvh_b_raw.find_nearest(cand[:])
                if lb is not None and nb is not None and db < 0.035 and float((cand - lb).dot(nb)) < req_o: cand = lb + nb * req_o
            elif in_open_ax:
                req_oax = 0.0145 if 'F100' in bn else 0.0105; lb, nb, _, db = bvh_b_raw.find_nearest(cand[:])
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

    sk_cov = fpp.tuck_doublet_strictly_inside_steel(dbl, tp, lg, gt, jpos, b_master=b_master); (bpy.data.objects.remove(gt, do_unlink=True) if gt is not None else None)
    for mo, fbx_n in ((m_sim, 'SK_p01_MailSkirtSim.fbx'), (m_ren, 'SK_p01_MailSkirtRender.fbx'), (tp, 'SK_p01_TorsoPlate.fbx'), (lg, 'SK_p01_LegPlateSabatons.fbx')):
        if mo is not None:
            mo.data.update(); mo.parent = rig; mo.matrix_parent_inverse = rig.matrix_world.inverted()
            if not any(m.type == 'ARMATURE' for m in mo.modifiers): mo.modifiers.new('Armature', 'ARMATURE').object = rig
            wc.export_ue5_skeletal_fbx([mo], rig, out_dir / fbx_n, body_obj=b_master); bpy.data.objects.remove(mo, do_unlink=True)
    dbl.data.update(); fpp.transfer_body_rbf_morphs(dbl, b_master, prefixes=('rbf_arm_', 'rbf_knee_'), scale=0.72, smooth_rings=8, skip_verts=sk_cov)
    dbl.parent = rig; dbl.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in dbl.modifiers): dbl.modifiers.new('Armature', 'ARMATURE').object = rig
    wc.export_ue5_skeletal_fbx([dbl], rig, out_dir / 'SK_p01_ArmingDoubletMail.fbx', body_obj=b_master)
    tmp_blend = out_dir / '_p01_dbl_tmp.blend'; bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
    bpy.ops.wm.read_factory_settings(use_empty=True); os.replace(tmp_blend, out_dir / 'p01_arming_doublet_mail.blend')
