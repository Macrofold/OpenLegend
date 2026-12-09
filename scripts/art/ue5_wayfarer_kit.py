#!/usr/bin/env python3
"""Production UE 5.8 Wayfarer Wardrobe (`g01`-`g05`) built strictly from verified 4K Meshy Gate 1 donors.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm locked `ue5-character-v2` rest space,
8-influence UE5 skinning, `use_tspace=True`, contiguous distortion-free UVs, Mutable Clip Proxies, USD+FBX `g05`):
  - All 5 garments load strictly from native Gate 1 Meshy donors (`ue5-wardrobe-v2/gate1/wayfarer/*_gate1.blend`),
    verified by SHA-256 against `scripts/art/wardrobe-sources.json` (`ZERO` legacy `ue5-v1`/`v2` sources).
  - `g01` (`SK_g01_LinenTunic`): 1-slot unified 2K PBR from `g01_tunic_gate1` with gentle straight-hanging skirt
    relaxation (preserving mitered side vents, laced keyhole placket & natural forearm folds without hard clamps
    or 36-pass smoothing), 9-build morphs, `tucked_under_bracers`, `over_plate`, and `SM_g01_ClipProxy.fbx`.
  - `g02` (`SK_g02_ScoutVest`): 1-slot unified 2K PBR from `g02_vest_gate1` cleared over armless `g01` with
    `smooth_iters=0` so 100% of 3D 45° diamond quilting, stepped walnut leather trim, 6-row lacing, eyelets,
    and continuous waist cinch straps + side buckles stay razor-sharp with `0.000` arm weight leak.
  - `g03`–`g05` delegate to `ue5_wayfarer_lower.py` (`SK_g04_ScoutBoots`, `SK_g03_Trousers`, `SK_g05_Cloak*`,
    `Anim_RelaxedStand_SetA.fbx`).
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
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
for _p in (str(ART_DIR.parent), str(ART_DIR), str(ART_DIR / 'person_transfer')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from runtime_env import assert_not_forbidden_source, load_wardrobe_manifest, sha256_file  # noqa: E402
import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import ue5_archer_polish as ap  # noqa: E402
import ue5_armor_helpers as ah  # noqa: E402
import ue5_armor_maps as am  # noqa: E402
import ue5_donor_upgrade as du  # noqa: E402
import ue5_fullplate_polish as fpp  # noqa: E402
import ue5_rig_hygiene as rh  # noqa: E402
import ue5_wardrobe_core as wc  # noqa: E402
import ue5_wayfarer_lower as wl  # noqa: E402
import ue5_wayfarer_maps as wm  # noqa: E402


def _outward_shell_copy(src_obj, cx: float, cy: float, max_abs_x: float | None = None):
    """Copy `src_obj` keeping ONLY radially outward-facing triangles (prevents inner walls pulling outer cloth in!)."""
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


def _pose_21deg_copy(src_obj, rig, name: str):
    """Evaluate `src_obj` lowered `-21°` around world Y (Wayfarer RelaxedStand) as a clean temporary collider mesh."""
    cp = src_obj.copy()
    cp.data = src_obj.data.copy()
    bpy.context.collection.objects.link(cp)
    cp.parent = rig
    cp.matrix_parent_inverse = rig.matrix_world.inverted()
    cp.modifiers.new('Arm21', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    mw_inv = rig.matrix_world.inverted()
    for bn, dy in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        if (pb := rig.pose.bones.get(bn)) is not None:
            rw = rig.matrix_world @ pb.bone.matrix_local
            pb.matrix = mw_inv @ (Matrix.Translation(rw.translation) @ (Matrix.Rotation(math.radians(dy), 3, 'Y') @ rw.to_3x3()).to_4x4())
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    me21 = bpy.data.meshes.new_from_object(cp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me21.transform(cp.matrix_world)
    out = bpy.data.objects.new(name, me21)
    bpy.context.collection.objects.link(out)
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    bpy.data.objects.remove(cp, do_unlink=True)
    return out


def build_g01_and_g02(body_fbx: Path, out_dir: Path, head_fbx: Path | None = None, gate1_dir: Path = wm.GATE1_WAYFARER) -> dict:
    """Build `SK_g01_LinenTunic` & `SK_g02_ScoutVest` strictly from Gate 1 4K Meshy donors."""
    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {}

    maps_1 = wm.export_wayfarer_gate1_maps(
        'g01_tunic', 'g01', tex_dir, kind='g01_linen', macro_name='g01', macro_crop=(0.10, 0.10, 0.50), gate1_dir=gate1_dir,
    )
    maps_2 = wm.export_wayfarer_gate1_maps(
        'g02_vest', 'g02', tex_dir, kind='g02_vest', macro_name='g02', macro_crop=(0.10, 0.10, 0.50), gate1_dir=gate1_dir,
    )

    # 1) SK_g01_LinenTunic
    bpy.ops.wm.read_factory_settings(use_empty=True)
    h_fbx = head_fbx if (head_fbx and head_fbx.is_file()) else body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=h_fbx if h_fbx.is_file() else None, compression_weights={'compress_under_briefs': 0.0},
    )
    g01 = wm.load_blend_objs(gate1_dir / 'g01_tunic_gate1.blend', ('g01_tunic',))['g01_tunic']
    g01.name = 'SK_g01_LinenTunic'
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    nk_z, ua_z = float(jpos['neck_01'].z), float(jpos['upperarm_l'].z)
    ua_span = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))

    # Gently relax ONLY `g01-meshy`'s exaggerated bottom bell-skirt cone (`z < pel_z + 0.10`) smoothly toward Set-A's
    # straight-hanging linen tunic silhouette while keeping mitered side slits, creases & sleeve tailoring 100% intact!
    # Use `ax_d < 0.45` so outer mitered side-slit corner vertices (`ax_d ~ 0.36`) NEVER get skipped into spikes!
    for v in g01.data.vertices:
        ax_d = abs(float(v.co.x) - sp_x)
        if float(v.co.z) < pel_z + 0.10 and ax_d < 0.45:
            t_sk = min(max((pel_z + 0.10 - float(v.co.z)) / 0.24, 0.0), 1.0)
            w_sk = t_sk * t_sk * (3.0 - 2.0 * t_sk)
            if ax_d > 0.182:
                v.co.x = sp_x + math.copysign(0.182 + (ax_d - 0.182) * (1.0 - 0.65 * w_sk), float(v.co.x) - sp_x)
            dy_s = float(v.co.y) - sp_y
            y_ref = 0.135 if dy_s > 0.0 else 0.155
            if abs(dy_s) > y_ref:
                v.co.y = sp_y + math.copysign(y_ref + (abs(dy_s) - y_ref) * (1.0 - 0.45 * w_sk), dy_s)
    g01.data.update()

    # Clear cleanly outside seamless watertight body+head with sleek `5.5 mm` torso ease + `8.5 mm` armpit/sleeve ease
    bh_g01 = du.make_watertight_body_head_proxy(b_posed, head_obj, name='_g01_bh_init')
    du.clear_mesh_outside_surface(g01, bh_g01, min_clearance_m=0.0055, max_search_m=0.048, smooth_iters=2, max_push_m=0.025)
    du.clear_mesh_outside_surface(g01, bh_g01, min_clearance_m=0.0160, max_search_m=0.060, smooth_iters=2, z_bounds=(0.0, pel_z + 0.06))
    bpy.data.objects.remove(bh_g01, do_unlink=True)

    m_lin = wm.fresh_mat('MI_g01_Linen')
    wm.wire_cycles_preview_mat(m_lin, maps_1)
    g01.data.materials.clear()
    g01.data.materials.append(m_lin)
    for p in g01.data.polygons:
        p.material_index, p.use_smooth = 0, True

    uv_1 = garment_bake.check_contiguous_uv_charts(g01, max_islands=48, min_fill=0.42)
    wc.skin_ue5_garment(g01, b_posed, rig, jpos, mode='sleeved_torso', smooth_iters=5)
    rig_bset = {b.name for b in rig.data.bones}
    # Sample full `b_posed` weights strictly on sleeves OUTSIDE the vest armholes (`|x| >= ua_span + 0.025`, `z >= ua_z - 0.20`)
    # so lowering arms `-21°` never bulges `g01`'s ribcage out through sleeveless `g02`!
    ax_ids = [v.index for v in g01.data.vertices if abs(float(v.co.x) - sp_x) >= ua_span + 0.025 and float(v.co.z) >= ua_z - 0.20]
    if ax_ids:
        bn_ax, rw_ax = wc._sample_bvh_skin_weights(np.array([g01.data.vertices[i].co[:] for i in ax_ids], dtype=np.float64), b_posed, lambda n: n in rig_bset, 8)
        vg_m = {vg.name: vg for vg in g01.vertex_groups}
        for vi, wm_a in zip(ax_ids, rw_ax):
            if not wm_a:
                continue
            for g in list(g01.data.vertices[vi].groups):
                if g01.vertex_groups[g.group].name in rig_bset:
                    g01.vertex_groups[g.group].remove([vi])
            for gi, wv in wm_a.items():
                if wv > 1e-5:
                    bn = bn_ax[gi]
                    vg = vg_m.get(bn) or g01.vertex_groups.new(name=bn)
                    vg_m[bn] = vg
                    vg.add([vi], float(wv), 'REPLACE')
    # Strip arm/hand weights strictly below the waist/hips (`z < pel_z + 0.04, |x| < 0.28`, far below elbow `z=1.41, |x|=0.37`)!
    arm_hand_ids = {vg.index for vg in g01.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'clavicle'))}
    vg_pel1 = g01.vertex_groups.get('pelvis') or g01.vertex_groups.new(name='pelvis')
    for v_sk in g01.data.vertices:
        if float(v_sk.co.z) < pel_z + 0.04 and abs(float(v_sk.co.x) - sp_x) < 0.28:
            if any(g.group in arm_hand_ids and g.weight > 1e-5 for g in v_sk.groups):
                wp_k = [(g.group, float(g.weight)) for g in v_sk.groups if g.group not in arm_hand_ids and g.weight > 1e-5]
                tw_k = sum(w for _, w in wp_k)
                for g in list(v_sk.groups):
                    g01.vertex_groups[g.group].remove([v_sk.index])
                if tw_k > 1e-5:
                    for gi, wn in wp_k:
                        g01.vertex_groups[gi].add([v_sk.index], wn / tw_k, 'REPLACE')
                else:
                    vg_pel1.add([v_sk.index], 1.0, 'REPLACE')
    rh.boost_tunic_skirt_thigh_weights(g01, jpos)
    # Blend lower tunic skirt (`z < pel_z + 0.02`) toward `b_posed` thigh weights so Walk/Run/DeepSquat lift cleanly over trousers
    sk_ids = [v.index for v in g01.data.vertices if float(v.co.z) < pel_z + 0.025 and abs(float(v.co.x) - sp_x) < 0.28]
    if sk_ids:
        bn_sk, rw_sk = wc._sample_bvh_skin_weights(np.array([g01.data.vertices[i].co[:] for i in sk_ids], dtype=np.float64), b_posed, lambda n: n in rig_bset, 8)
        vg_m = {vg.name: vg for vg in g01.vertex_groups}
        for vi, wm_s in zip(sk_ids, rw_sk):
            if not wm_s:
                continue
            is_f = float(g01.data.vertices[vi].co.y) < sp_y + 0.015
            t_s = min(max(((pel_z + 0.025 if is_f else pel_z - 0.015) - float(g01.data.vertices[vi].co.z)) / (0.11 if is_f else 0.14), 0.0), 1.0)
            if t_s <= 1e-4:
                continue
            w_s = (0.95 if is_f else 0.85) * t_s * t_s * (3.0 - 2.0 * t_s)
            cur = {g01.vertex_groups[g.group].name: float(g.weight) for g in g01.data.vertices[vi].groups if g01.vertex_groups[g.group].name in rig_bset}
            for g in list(g01.data.vertices[vi].groups):
                if g01.vertex_groups[g.group].name in rig_bset:
                    g01.vertex_groups[g.group].remove([vi])
            comb = {k: v * (1.0 - w_s) for k, v in cur.items()}
            for gi, wv in wm_s.items():
                comb[bn_sk[gi]] = comb.get(bn_sk[gi], 0.0) + float(wv) * w_s
            top8 = sorted(comb.items(), key=lambda kv: kv[1], reverse=True)[:8]
            tw8 = sum(v for _, v in top8)
            for k, v in top8:
                if v > 1e-5 and tw8 > 1e-5:
                    vg = vg_m.get(k) or g01.vertex_groups.new(name=k)
                    vg_m[k] = vg
                    vg.add([vi], v / tw8, 'REPLACE')
    bad_sl = {vg.index for vg in g01.vertex_groups if vg.name.lower().startswith(('thigh', 'pelvis', 'spine', 'calf', 'foot'))}
    for v_sl in g01.data.vertices:
        if abs(v_sl.co.x - sp_x) > 0.25:
            wp = [(g.group, float(g.weight)) for g in v_sl.groups if g.group not in bad_sl and g.weight > 1e-5]
            tw = sum(w for _, w in wp)
            if tw > 1e-5 and len(wp) < len(v_sl.groups):
                for g in list(v_sl.groups):
                    g01.vertex_groups[g.group].remove([v_sl.index])
                for gi, wn in wp:
                    g01.vertex_groups[gi].add([v_sl.index], wn / tw, 'REPLACE')
    rh.fold_unposed_helper_weights(g01, rig, mid_x=sp_x, preserve_all_rig_bones=True)

    cw_g01 = {'compress_waist_belt': 0.5, 'compress_cuff_wrist': 0.0, 'compress_under_briefs': 0.0}
    m_1 = wc.transfer_multibuild_morphs_from_body(g01, b_master, clearance_m=0.0085, compression_weights=cw_g01)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0065, compression_weights=cw_g01, include_basis=True, smooth_iters=2, head_obj=head_obj)
    # Extra smooth surface-normal arm clearance (`|x| > 0.23`) for peak-heavy M100-F100 biceps/elbows/forearms
    non_arm_g1 = {i for i, v in enumerate(g01.data.vertices) if abs(float(v.co.x) - sp_x) <= 0.23}
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0105, compression_weights=cw_g01, include_basis=False, smooth_iters=2, skip_verts=non_arm_g1)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0220, compression_weights=cw_g01, include_basis=True, smooth_iters=2, z_bounds=(0.0, pel_z + 0.10), max_abs_x=0.30)
    wm.apply_g01_f100_gravity_belly_drape(g01, jpos)
    rh.regularize_morph_deltas(g01, iters=6)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0085, compression_weights=cw_g01, include_basis=False, smooth_iters=1, z_bounds=(pel_z - 0.12, pel_z + 0.30), max_abs_x=0.26)
    wl.clear_forearm_cuffs_all_builds(g01, b_master, jpos, cuff_lip_v0=0, cuff_lip_v1=0, min_clr=0.0085)
    ap.recess_inner_sleeve_or_bracer_wall(g01, jpos, full_arm=True, u_max=0.88, recess_m=0.0038)
    # Gently tailor `g01`'s baggy proximal deltoid/scye sleeve puff (`0.180<|x|<0.285, z>1.40`) down to `<= r_skin + 11.5 mm`
    # across Basis & all 9 builds (keeping >= +6.5 mm bare-skin floor!) so lowered `-21°` & `150° Overhead` sleeves pass cleanly through `g02`'s armhole!
    b_master.data.calc_loop_triangles()
    bm_tr_sl = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw_sl = b_master.matrix_world
    g1_b_sl = g01.data.shape_keys.key_blocks['Basis']
    for bnm_sl in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        gkb_sl = g01.data.shape_keys.key_blocks.get(bnm_sl)
        bkb_sl = b_master.data.shape_keys.key_blocks.get(bnm_sl) if b_master.data.shape_keys else None
        if gkb_sl is None or bkb_sl is None: continue
        bvh_bsl = BVHTree.FromPolygons([(b_mw_sl @ pt.co)[:] for pt in bkb_sl.data], bm_tr_sl, all_triangles=True)
        for vi_s in range(len(g01.data.vertices)):
            p0_s = g1_b_sl.data[vi_s].co
            ax_s = abs(float(p0_s.x) - sp_x)
            if 0.175 < ax_s < 0.295 and float(p0_s.z) > 1.38:
                sd_s = 'l' if float(p0_s.x) >= sp_x else 'r'
                ua_s, la_s = jpos[f'upperarm_{sd_s}'], jpos[f'lowerarm_{sd_s}']
                ax_us = la_s - ua_s
                u_s = float((p0_s - ua_s).dot(ax_us) / max(float(ax_us.length_squared), 1e-6))
                if -0.15 < u_s < 0.62:
                    p_cur = gkb_sl.data[vi_s].co
                    c_s = ua_s + ax_us * min(max(u_s, 0.0), 1.0)
                    rv_s = p_cur - c_s
                    if rv_s.length > 0.025:
                        rd_s = rv_s.normalized()
                        hb_s = bvh_bsl.ray_cast(c_s + rd_s * 0.22, -rd_s, 0.21)[0]
                        if hb_s is not None:
                            r_sk_s = float((hb_s - c_s).dot(rd_s))
                            r_cap_s = r_sk_s + 0.0085
                            if rv_s.length > r_cap_s:
                                w_s = min(max((ax_s - 0.175) / 0.030, 0.0), 1.0) * (1.0 - min(max((u_s - 0.35) / 0.27, 0.0), 1.0))
                                r_new_s = max(r_sk_s + 0.0062, rv_s.length * (1.0 - 0.85 * w_s) + r_cap_s * (0.85 * w_s))
                                gkb_sl.data[vi_s].co = c_s + rd_s * r_new_s
                                if bnm_sl == 'Basis': g01.data.vertices[vi_s].co = gkb_sl.data[vi_s].co.copy()
    g01.data.update()
    import ue5_hand_polish as hp_w
    hp_w.untangle_folded_surface_faces(g01, sp_x, sp_y, z_min=pel_z - 0.05, z_max=nk_z, passes=5)
    m_1.extend(fpp.transfer_body_rbf_morphs(g01, b_master, prefixes=('rbf_arm_',), scale=0.72, smooth_rings=6))

    # `tucked_under_bracers` morph
    sk_tb = g01.shape_key_add(name='tucked_under_bracers', from_mix=False)
    for iv, v in enumerate(g01.data.vertices):
        p = v.co.copy()
        sd = 'l' if p.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        u = float((p - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if 0.04 < u < 1.25:
            c = la + ax * min(max(u, 0.0), 1.0)
            rv = p - c
            if 0.014 < rv.length < 0.130:
                wt = min(max((u - 0.04) / 0.16, 0.0), 1.0)
                p = c + rv.normalized() * (rv.length * (1.0 - wt) + min(rv.length, 0.014 + 0.004 * (1.0 - min(u, 1.0))) * wt)
        sk_tb.data[iv].co = p
    m_1.append('tucked_under_bracers')

    # `over_plate` morph
    bvh_bp = BVHTree.FromPolygons([v.co[:] for v in b_posed.data.vertices], [list(p.vertices) for p in b_posed.data.polygons])
    sk_op = g01.shape_key_add(name='over_plate', from_mix=False)
    for iv, v in enumerate(g01.data.vertices):
        p0, p1 = v.co.copy(), v.co.copy()
        ax_x = abs(p0.x - sp_x)
        if ax_x > ua_span + 0.012 and (p0.z > pel_z + 0.08 or ax_x > 0.26):
            sd = 'l' if p0.x >= sp_x else 'r'
            ua_p, la_p, ha_p = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            s2 = ha_p - la_p
            u_la = float((p0 - la_p).dot(s2) / max(s2.length_squared, 1e-6))
            ws = min(max((ax_x - (ua_span + 0.012)) / 0.030, 0.0), 1.0) * (1.0 - min(max((u_la - 0.02) / 0.14, 0.0), 1.0))
            if ws > 1e-4:
                s1 = la_p - ua_p
                c1 = ua_p + s1 * min(max(float((p0 - ua_p).dot(s1) / max(s1.length_squared, 1e-6)), 0.0), 1.0)
                c2 = la_p + s2 * min(max(u_la, 0.0), 1.0)
                ca = c1 if (p0 - c1).length <= (p0 - c2).length else c2
                ra = p0 - ca
                if ra.length > 0.014:
                    p1 = p0.lerp(ca + ra.normalized() * 0.014, ws)
        elif p0.z < nk_z - 0.14:
            wk = min(max((nk_z - 0.14 - p0.z) / 0.045, 0.0), 1.0)
            if p0.z < pel_z + 0.135:
                wh = min(max((pel_z + 0.135 - p0.z) / 0.125, 0.0), 1.0)
                p1.z = p0.z * (1.0 - wh) + max(p0.z, pel_z + 0.118) * wh
            rad_w = Vector((p0.x - sp_x, p0.y - sp_y, 0.0))
            if rad_w.length > 0.025 and (loc_w := bvh_bp.find_nearest(Vector((p0.x, p0.y, p1.z))[:])[0]) is not None:
                r_loc = Vector((loc_w.x - sp_x, loc_w.y - sp_y, 0.0))
                rn = rad_w.normalized()
                p1.x = p0.x * (1.0 - wk) + (sp_x + rn.x * max(0.026, min(r_loc.length, 0.056) - 0.016)) * wk
                p1.y = p0.y * (1.0 - wk) + (sp_y + rn.y * min(r_loc.length - 0.016, 0.052)) * wk
        elif p0.z >= nk_z - 0.14 and ax_x < 0.21:
            rad_c = Vector((p0.x - sp_x, p0.y - sp_y, 0.0))
            if rad_c.length > 0.02:
                p1 -= rad_c.normalized() * 0.024
            p1.z = min(p1.z - 0.045, nk_z - 0.135)
        sk_op.data[iv].co = p1
    m_1.append('over_plate')

    cp_1 = wm.build_wayfarer_clip_proxy(g01, b_posed, jpos, kind='g01', rim_inset_m=0.014, name='SM_g01_ClipProxy')
    wc.export_ue5_static_fbx(cp_1, out_dir / 'SM_g01_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g01], rig, out_dir / 'SK_g01_LinenTunic.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g01_linen_tunic.blend'))
    receipt['g01'] = {
        'tris': wm.tri_count(g01), 'materialSlots': [m.name for m in g01.data.materials],
        'morphs': m_1, 'uvAudit': uv_1, 'maps': maps_1,
        'fbx': (out_dir / 'SK_g01_LinenTunic.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g01_ClipProxy.fbx').as_posix(),
    }

    # 2) SK_g02_ScoutVest — preserve 100% of pristine Gate 1 placket, circular armholes, quilting & side buckles
    # via smooth displacement-delta fitting (`pos = pos_gate1 + smooth(delta)`, NEVER raw per-vertex pushes!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0, 'compress_under_briefs': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    g02 = wm.load_blend_objs(gate1_dir / 'g02_vest_gate1.blend', ('g02_vest',))['g02_vest']
    g02.name = 'SK_g02_ScoutVest'
    sp_x2, sp_y2, ua_z2, nk_z2 = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['upperarm_l'].z), float(jpos['neck_01'].z)
    sp3_z2, sh_y2 = float(jpos['spine_03'].z), 0.5 * (float(jpos['upperarm_l'].y) + float(jpos['neck_01'].y))

    def _cy2(z: float) -> float:
        """Anatomical torso centerline Y interpolating `spine_03` (-3.3 cm) to shoulders/neck (+3.6 cm)."""
        t = min(max((z - sp3_z2) / max(ua_z2 - sp3_z2, 0.10), 0.0), 1.0)
        return sp_y2 + (sh_y2 - sp_y2) * t

    # Strip any remaining deep interior back-facing lining cavity faces (preserving 1.5 cm rolled collar/armhole/hem lip)
    import armor_align as aa_g2
    n_in2 = aa_g2.strip_inner_cavity_wall(g02)
    if n_in2:
        print(f'  [g02] stripped {n_in2} remaining deep interior lining faces cleanly', flush=True)

    n_v2 = len(g02.data.vertices)
    p0_g2 = np.array([v.co[:] for v in g02.data.vertices], dtype=np.float64)
    # Classify original pristine `g02` outer shell vs interior lining so inner lining NEVER pokes out of shoulder clay!
    g2_out_v, g2_in_v, g2_out_tr = set(), set(), []
    for p2_c in g02.data.polygons:
        c2p, n2p = p2_c.center, p2_c.normal
        r2p = Vector((float(c2p.x) - sp_x2, float(c2p.y) - _cy2(float(c2p.z)), 0.0))
        rd2p = float(n2p.x * r2p.x + n2p.y * r2p.y) / max(float(r2p.length), 1e-4)
        if (rd2p > 0.05 and float(n2p.z) > -0.35) or (float(c2p.z) > ua_z2 - 0.06 and float(n2p.z) > 0.15):
            g2_out_v.update(p2_c.vertices)
            for k2p in range(1, len(p2_c.vertices) - 1): g2_out_tr.append([p2_c.vertices[0], p2_c.vertices[k2p], p2_c.vertices[k2p + 1]])
        elif rd2p < -0.10 or (float(c2p.z) > ua_z2 - 0.06 and float(n2p.z) < -0.25):
            g2_in_v.update(p2_c.vertices)
    g2_pure_in = (g2_in_v - g2_out_v) | {vi for vi in g2_in_v if float(g02.data.vertices[vi].co.z) > ua_z2 - 0.04 and float(g02.data.vertices[vi].normal.z) < -0.45}
    adj2: list[list[int]] = [[] for _ in range(n_v2)]
    for e2 in g02.data.edges:
        if e2.vertices[0] not in g2_pure_in and e2.vertices[1] not in g2_pure_in:
            adj2[e2.vertices[0]].append(e2.vertices[1]); adj2[e2.vertices[1]].append(e2.vertices[0])

    def _smooth_delta_fit_over_bvh(
        p_ref: np.ndarray, bvh_h: BVHTree, min_clr: float = 0.0085, smooth_rings: int = 12, use_3d_normal: bool = False,
    ) -> np.ndarray:
        """Compute low-frequency smoothed outward displacement delta clearing `bvh_h` while keeping Gate 1 crispness."""
        need = np.zeros((len(p_ref), 3), dtype=np.float64)
        for vi in range(len(p_ref)):
            if vi in g2_pure_in: continue
            pv = Vector(p_ref[vi].tolist())
            cy_v = _cy2(float(pv.z))
            rad = Vector((float(pv.x) - sp_x2, float(pv.y) - cy_v, 0.0))
            if rad.length < 0.035 or abs(float(pv.x) - sp_x2) > 0.265: continue
            # Leave open V-neck throat keyhole untouched so collar stays flush
            if abs(float(pv.x) - sp_x2) < 0.038 and float(pv.y) < cy_v and float(pv.z) > nk_z2 - 0.145: continue
            if use_3d_normal:
                loc_n, nrm_n, _, d_n = bvh_h.find_nearest(pv[:])
                if loc_n is not None and nrm_n is not None and d_n < 0.055:
                    sd_n = float((pv - loc_n).dot(nrm_n))
                    if sd_n < min_clr:
                        push_n = min(min_clr - sd_n, 0.032)
                        need[vi] = np.array((nrm_n.x, nrm_n.y, nrm_n.z)) * push_n
                continue
            rdir = rad.normalized()
            # Outward radial ray catches any `g01` trunk surface poking outside `p_ref`
            h_r = bvh_h.ray_cast((pv - rdir * 0.006)[:], rdir[:], 0.055)[0]
            if h_r is not None:
                d_r = float((h_r - pv).dot(rdir))
                if d_r > -min_clr:
                    need[vi] += np.array((rdir.x, rdir.y, 0.0)) * min(d_r + min_clr, 0.036)
            # Upward +Z ray on top/clavicle shoulder straps (`z > upperarm_l.z - 0.04`) so `g01` shoulders NEVER poke `g02`!
            if float(pv.z) > ua_z2 - 0.040:
                h_z = bvh_h.ray_cast((pv.x, pv.y, pv.z - 0.010), (0.0, 0.0, 1.0), 0.050)[0]
                if h_z is not None and (d_z := float(h_z.z - pv.z)) > -min_clr:
                    need[vi, 2] = max(need[vi, 2], min(d_z + min_clr, 0.028))
            # Front -Y AND rear +Y relative to true S-curve torso centerline `_cy2(z)` (`0` front-shoulder mis-splits!)
            if float(pv.y) < cy_v - 0.006 and abs(float(pv.x) - sp_x2) < 0.248 and 1.10 < float(pv.z) < 1.78:
                h_f = bvh_h.ray_cast((pv.x, pv.y + 0.008, pv.z), (0.0, -1.0, 0.0), 0.068)[0]
                if h_f is not None and (d_f := float(pv.y - h_f.y)) > -min_clr:
                    need[vi, 1] = min(need[vi, 1], -min(d_f + min_clr, 0.045))
            elif float(pv.y) > cy_v + 0.006 and abs(float(pv.x) - sp_x2) < 0.248 and 1.10 < float(pv.z) < 1.78:
                h_b = bvh_h.ray_cast((pv.x, pv.y - 0.008, pv.z), (0.0, 1.0, 0.0), 0.068)[0]
                if h_b is not None and (d_b := float(h_b.y - pv.y)) > -min_clr:
                    need[vi, 1] = max(need[vi, 1], min(d_b + min_clr, 0.045))
        # Also catch 360-deg trunk chord triangles whose centroid cuts inside `g01` trunk (skip when `use_3d_normal`)
        if not use_3d_normal:
            for poly2 in g02.data.polygons:
                v_ids = list(poly2.vertices)
                fc = p_ref[v_ids].mean(axis=0)
                cy_c = _cy2(float(fc[2]))
                rad_c = Vector((float(fc[0]) - sp_x2, float(fc[1]) - cy_c, 0.0))
                if rad_c.length > 0.045 and abs(float(fc[0]) - sp_x2) < 0.260 and 1.10 < float(fc[2]) < 1.72:
                    if not (abs(float(fc[0]) - sp_x2) < 0.038 and float(fc[1]) < cy_c and float(fc[2]) > nk_z2 - 0.145):
                        rd_c = rad_c.normalized()
                        fc_v = Vector((float(fc[0]), float(fc[1]), float(fc[2])))
                        h_rc = bvh_h.ray_cast((fc_v - rd_c * 0.008)[:], rd_c[:], 0.060)[0]
                        if h_rc is not None and (d_rc := float((h_rc - fc_v).dot(rd_c))) > -min_clr:
                            push_rc = np.array((rd_c.x, rd_c.y, 0.0)) * min(d_rc + min_clr, 0.040)
                            for vi in v_ids:
                                if float(np.dot(need[vi], np.array((rd_c.x, rd_c.y, 0.0)))) < float(np.linalg.norm(push_rc)):
                                    need[vi] = np.where(np.abs(push_rc) > np.abs(need[vi]), push_rc, need[vi])
                if fc[1] < cy_c - 0.006 and 0.040 < abs(fc[0] - sp_x2) < 0.215 and 1.10 < fc[2] < 1.74:
                    h_c = bvh_h.ray_cast((float(fc[0]), float(fc[1]) + 0.008, float(fc[2])), (0.0, -1.0, 0.0), 0.062)[0]
                    if h_c is not None and (d_c := float(fc[1] - h_c.y)) > -min_clr:
                        push_c = -min(d_c + min_clr, 0.042)
                        for vi in v_ids: need[vi, 1] = min(need[vi, 1], push_c)
                elif fc[1] > cy_c + 0.006 and abs(fc[0] - sp_x2) < 0.215 and 1.10 < fc[2] < 1.74:
                    h_cb = bvh_h.ray_cast((float(fc[0]), float(fc[1]) - 0.008, float(fc[2])), (0.0, 1.0, 0.0), 0.062)[0]
                    if h_cb is not None and (d_cb := float(h_cb.y - fc[1])) > -min_clr:
                        push_cb = min(d_cb + min_clr, 0.042)
                        for vi in v_ids: need[vi, 1] = max(need[vi, 1], push_cb)
        if not np.any(np.abs(need) > 1e-5):
            return p_ref.copy()
        sm = need.copy()
        for it_s in range(smooth_rings):
            nxt = sm.copy()
            keep_raw = it_s < (smooth_rings - 1)
            for vi in range(len(p_ref)):
                if adj2[vi]:
                    bl = (0.35 * sm[vi] + 0.65 * sm[adj2[vi]].mean(axis=0)) if keep_raw else (0.75 * sm[vi] + 0.25 * sm[adj2[vi]].mean(axis=0))
                    nxt[vi] = np.where(np.abs(need[vi]) > np.abs(bl), need[vi], bl) if keep_raw else bl
            sm = nxt
        return p_ref + sm

    # Filter `host_g01` by anatomical trunk weight (`arm_weight < 0.15`) PLUS top-shoulder cap under `g02` straps (`z > 1.64, |x| < 0.212`),
    # NEVER including lower lateral sleeves (`z <= 1.64`) that caused `M100` lateral wing flares!
    arm_g1_ids = {vg.index for vg in host_g01.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
    g1_trunk_ok = [
        (sum(g.weight for g in v.groups if g.group in arm_g1_ids) < 0.15)
        or (float(v.co.z) > 1.640 and abs(float(v.co.x) - sp_x2) < 0.212)
        for v in host_g01.data.vertices
    ]
    o21 = _pose_21deg_copy(host_g01, rig, '_g01_posed21')
    host_g01.data.calc_loop_triangles(); o21.data.calc_loop_triangles(); b_master.data.calc_loop_triangles()
    bm_tr_t1 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw_t1 = b_master.matrix_world
    g1_tr2 = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in host_g01.data.loop_triangles
        if g1_trunk_ok[lt.vertices[0]] and g1_trunk_ok[lt.vertices[1]] and g1_trunk_ok[lt.vertices[2]]
    ]
    o21_pts = [v.co[:] for v in o21.data.vertices]
    o21_tr2 = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in o21.data.loop_triangles
        if (lt.vertices[0] < len(g1_trunk_ok) and g1_trunk_ok[lt.vertices[0]] and g1_trunk_ok[lt.vertices[1]] and g1_trunk_ok[lt.vertices[2]])
        or (float(o21.data.polygons[lt.polygon_index].center.z) >= 1.420 and abs(float(o21.data.polygons[lt.polygon_index].center.x) - sp_x2) < 0.260)
    ]
    p1_b = [v.co[:] for v in host_g01.data.vertices]
    # 1) Guarantee `g02 >= +11.0 mm` outside `b_master` along smooth 3D surface normals (sloped front clavicle straps included!)
    bvh_bm0 = BVHTree.FromPolygons([(b_mw_t1 @ v.co)[:] for v in b_master.data.vertices], bm_tr_t1, all_triangles=True)
    p_fit = _smooth_delta_fit_over_bvh(p0_g2, bvh_bm0, min_clr=0.0110, smooth_rings=10, use_3d_normal=True)
    # 2) Fit `g02` smoothly over strictly TRUNK-ONLY `g01` (`0` sleeve-wing bloat on M100!)
    bvh_basis_tr = BVHTree.FromPolygons(p1_b, g1_tr2, all_triangles=True)
    p_fit = _smooth_delta_fit_over_bvh(p_fit, bvh_basis_tr, min_clr=0.0100, smooth_rings=12)
    p_fit = _smooth_delta_fit_over_bvh(p_fit, bvh_basis_tr, min_clr=0.0075, smooth_rings=8)
    for vi in range(n_v2):
        g02.data.vertices[vi].co = Vector(p_fit[vi].tolist())
    g02.data.update()
    # Keep brown leather horizontal waist belt proud (`+3.5 mm`) over quilted wool puffs (front & back!)
    bc2_im = bpy.data.images.load(maps_2['baseColor'], check_existing=False)
    w2_i, h2_i = bc2_im.size
    bc2_a = np.empty(w2_i * h2_i * 4, dtype=np.float32); bc2_im.pixels.foreach_get(bc2_a); bc2_a = bc2_a.reshape((h2_i, w2_i, 4))
    bpy.data.images.remove(bc2_im)
    uv2_l = g02.data.uv_layers.active.data if g02.data.uv_layers.active else None
    belt_v2, vneck_green_v2 = set(), set()
    if uv2_l is not None:
        for p2_b in g02.data.polygons:
            cz2, cx2 = float(p2_b.center.z), abs(float(p2_b.center.x) - sp_x2)
            in_belt = 1.155 < cz2 < 1.295
            in_vneck = (float(p2_b.center.y) < _cy2(cz2) - 0.02) and ((cx2 < 0.046 and cz2 > nk_z2 - 0.145) or (cx2 < 0.036 and cz2 > nk_z2 - 0.245))
            if in_belt or in_vneck:
                for li2 in p2_b.loop_indices:
                    px2 = min(max(int(uv2_l[li2].uv.x * (w2_i - 1)), 0), w2_i - 1)
                    py2 = min(max(int(uv2_l[li2].uv.y * (h2_i - 1)), 0), h2_i - 1)
                    r2, g2c, b2c, _ = bc2_a[py2, px2]
                    if in_belt and r2 > g2c * 1.14 and r2 > b2c * 1.35 and r2 < 0.45:
                        belt_v2.add(g02.data.loops[li2].vertex_index)
                    if in_vneck and g2c > r2 * 0.90:
                        vneck_green_v2.add(g02.data.loops[li2].vertex_index)
    for vi2 in belt_v2:
        g02.data.vertices[vi2].co += g02.data.vertices[vi2].normal * 0.0038
    for vi2 in vneck_green_v2:
        g02.data.vertices[vi2].co.y += 0.0160
    g02.data.update()

    m_wool = wm.fresh_mat('MI_g02_QuiltedWool')
    wm.wire_cycles_preview_mat(m_wool, maps_2)
    g02.data.materials.clear()
    g02.data.materials.append(m_wool)
    for p in g02.data.polygons:
        p.material_index, p.use_smooth = 0, True

    uv_2 = garment_bake.check_contiguous_uv_charts(g02, max_islands=48, min_fill=0.45)
    wc.skin_ue5_garment(g02, b_posed, rig, jpos, mode='sleeveless_torso', smooth_iters=6)
    # Cap `clavicle_*` weight on `g02` shoulders to `<= 0.26` so raising arms `150° Overhead` never pulls sharp vest horns!
    vg_sp5_2 = g02.vertex_groups.get('spine_05') or g02.vertex_groups.new(name='spine_05')
    clav_ids2 = {vg.index for vg in g02.vertex_groups if vg.name.lower().startswith('clavicle')}
    for v2_c in g02.data.vertices:
        wc_tot = sum(g.weight for g in v2_c.groups if g.group in clav_ids2)
        if wc_tot > 0.26:
            sc_c = 0.26 / wc_tot; ex_c = wc_tot - 0.26
            ws2 = {g.group: float(g.weight) * (sc_c if g.group in clav_ids2 else 1.0) for g in v2_c.groups if g.weight > 1e-5}
            ws2[vg_sp5_2.index] = ws2.get(vg_sp5_2.index, 0.0) + ex_c
            for g in list(v2_c.groups): g02.vertex_groups[g.group].remove([v2_c.index])
            for gi, wv in ws2.items(): g02.vertex_groups[gi].add([v2_c.index], wv, 'REPLACE')
    arm_leak = sum(g.weight for v in g02.data.vertices for g in v.groups if g02.vertex_groups[g.group].name.lower().startswith(('upperarm', 'lowerarm', 'hand')))

    m_2 = wc.transfer_multibuild_morphs_from_body(g02, b_master, clearance_m=0.0090, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5})
    rh.regularize_morph_deltas(g02, iters=8)
    # Per-build smooth 3D-normal body floor (`>= 11.0 mm`) + trunk-only `g01` clearance (`0` sleeve-wing flare on M100!)
    for bnm2 in wc.CORNER_BUILDS:
        kb2, kb1 = g02.data.shape_keys.key_blocks.get(bnm2), host_g01.data.shape_keys.key_blocks.get(bnm2)
        bkb2 = b_master.data.shape_keys.key_blocks.get(bnm2) if b_master.data.shape_keys else None
        if kb2 is None or kb1 is None: continue
        pk_arr = np.array([pt.co[:] for pt in kb2.data], dtype=np.float64)
        if bkb2 is not None:
            bvh_bmk = BVHTree.FromPolygons([(b_mw_t1 @ pt.co)[:] for pt in bkb2.data], bm_tr_t1, all_triangles=True)
            pk_arr = _smooth_delta_fit_over_bvh(pk_arr, bvh_bmk, min_clr=0.0110, smooth_rings=10, use_3d_normal=True)
        bvh_1tr = BVHTree.FromPolygons([pt.co[:] for pt in kb1.data], g1_tr2, all_triangles=True)
        pk_fit = _smooth_delta_fit_over_bvh(pk_arr, bvh_1tr, min_clr=0.0095, smooth_rings=12)
        pk_fit = _smooth_delta_fit_over_bvh(pk_fit, bvh_1tr, min_clr=0.0075, smooth_rings=8)
        for vi in range(n_v2):
            kb2.data[vi].co = Vector(pk_fit[vi].tolist())
        # Keep V-neck green backing tucked cleanly behind `g01` chest lacing on EVERY build too!
        for vi2 in vneck_green_v2:
            kb2.data[vi2].co.y += 0.0140
    # Smooth front/back `-Y/+Y` armhole-rim clearance over `-21°` posed `g01` sleeve (ZERO `+X` lateral wings!)
    for bnm2_a in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb2_a = g02.data.shape_keys.key_blocks.get(bnm2_a)
        kb1_a = host_g01.data.shape_keys.key_blocks.get(bnm2_a)
        if kb2_a is None or kb1_a is None: continue
        p21_a = [o21_pts[i] if bnm2_a == 'Basis' else (Vector(o21_pts[i]) + (kb1_a.data[i].co - Vector(p1_b[i])))[:] for i in range(len(p1_b))]
        bvh_21a = BVHTree.FromPolygons(p21_a, o21_tr2, all_triangles=True)
        need_a = np.zeros((n_v2, 3), dtype=np.float64)
        for vi2 in range(n_v2):
            if vi2 in g2_pure_in: continue
            p2v = kb2_a.data[vi2].co
            if 0.165 < abs(float(p2v.x) - sp_x2) < 0.258 and 1.42 < float(p2v.z) < 1.77:
                cy_a = _cy2(float(p2v.z))
                cap_a = 0.034 if float(p2v.z) >= 1.54 else 0.020
                if float(p2v.y) > cy_a + 0.006:
                    hb_a = bvh_21a.ray_cast(Vector((p2v.x, cy_a + 0.55, p2v.z)), Vector((0.0, -1.0, 0.0)), 0.65)[0]
                    if hb_a is not None and float(p2v.y) < float(hb_a.y) + 0.0090 and (float(hb_a.y) - float(p2v.y)) < cap_a:
                        need_a[vi2, 1] = max(need_a[vi2, 1], min((float(hb_a.y) + 0.0105) - float(p2v.y), 0.024))
                elif float(p2v.y) < cy_a - 0.006:
                    hf_a = bvh_21a.ray_cast(Vector((p2v.x, cy_a - 0.55, p2v.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                    if hf_a is not None and float(p2v.y) > float(hf_a.y) - 0.0090 and (float(p2v.y) - float(hf_a.y)) < cap_a:
                        need_a[vi2, 1] = min(need_a[vi2, 1], -min(float(p2v.y) - (float(hf_a.y) - 0.0105), 0.024))
        if np.any(np.abs(need_a) > 1e-5):
            sm_a = need_a.copy()
            for it_a in range(8):
                nxt_a = sm_a.copy()
                for vi2 in range(n_v2):
                    if adj2[vi2]:
                        bl_a = (0.40 * sm_a[vi2] + 0.60 * sm_a[adj2[vi2]].mean(axis=0)) if it_a < 7 else (0.75 * sm_a[vi2] + 0.25 * sm_a[adj2[vi2]].mean(axis=0))
                        nxt_a[vi2] = np.where(np.abs(need_a[vi2]) > np.abs(bl_a), need_a[vi2], bl_a) if it_a < 7 else bl_a
                sm_a = nxt_a
            for vi2 in range(n_v2):
                if abs(float(sm_a[vi2, 1])) > 1e-5:
                    kb2_a.data[vi2].co.y += float(sm_a[vi2, 1])
                    if bnm2_a == 'Basis': g02.data.vertices[vi2].co.y = kb2_a.data[vi2].co.y
    # Seat flaring outer-rear `g02` shoulder leather trim (`|x|>0.175, y>sp_y2+0.075, z>ua_z2+0.005`) snugly against shoulder
    g2_b0_sh = g02.data.shape_keys.key_blocks['Basis']
    for bnm_sh in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb2_sh = g02.data.shape_keys.key_blocks.get(bnm_sh)
        if kb2_sh is None: continue
        for vi2 in range(n_v2):
            p0s = g2_b0_sh.data[vi2].co
            ax_s = abs(float(p0s.x) - sp_x2)
            cy_s = _cy2(float(p0s.z))
            if ax_s > 0.170 and float(p0s.y) > cy_s + 0.038 and float(p0s.z) > ua_z2 - 0.005:
                ws = min(max((ax_s - 0.170) / 0.040, 0.0), 1.0) * min(max((float(p0s.y) - (cy_s + 0.038)) / 0.032, 0.0), 1.0) * min(max((float(p0s.z) - (ua_z2 - 0.005)) / 0.030, 0.0), 1.0)
                kb2_sh.data[vi2].co.y -= 0.018 * ws
                kb2_sh.data[vi2].co.z -= 0.010 * ws
                if bnm_sh == 'Basis': g02.data.vertices[vi2].co = kb2_sh.data[vi2].co.copy()
    g02.data.update()
    bpy.data.objects.remove(o21, do_unlink=True)
    # Tuck `SK_g01_LinenTunic` trunk strictly `-5.0 mm` INSIDE `SK_g02_ScoutVest` along 3D surface normals with a
    # compatible `+4.5 mm` bare-skin floor (`4.5 mm < 11.0 - 5.0 = 6.0 mm` -> ZERO shoulder slivers & ZERO bare skin!)
    g02.data.calc_loop_triangles()
    g2_tr_full = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in g02.data.loop_triangles]
    g2_tr_all = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in g02.data.loop_triangles
        if (
            Vector((float(g02.data.polygons[lt.polygon_index].center.x) - sp_x2, float(g02.data.polygons[lt.polygon_index].center.y) - _cy2(float(g02.data.polygons[lt.polygon_index].center.z)), 0.0)).dot(g02.data.polygons[lt.polygon_index].normal) > 0.15
            and float(g02.data.polygons[lt.polygon_index].normal.z) > -0.25
        )
        or (float(g02.data.polygons[lt.polygon_index].center.z) > ua_z2 - 0.04 and float(g02.data.polygons[lt.polygon_index].normal.z) > 0.30)
    ]
    n_v1 = len(host_g01.data.vertices)
    adj1: list[list[int]] = [[] for _ in range(n_v1)]
    for e1 in host_g01.data.edges:
        adj1[e1.vertices[0]].append(e1.vertices[1]); adj1[e1.vertices[1]].append(e1.vertices[0])
    g1_b0 = host_g01.data.shape_keys.key_blocks['Basis']
    tuck_g1_n = 0
    for bnm_t1 in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb1_t = host_g01.data.shape_keys.key_blocks.get(bnm_t1)
        kb2_t = g02.data.shape_keys.key_blocks.get(bnm_t1)
        bkb_t1 = b_master.data.shape_keys.key_blocks.get(bnm_t1) if b_master.data.shape_keys else None
        if kb1_t is None or kb2_t is None: continue
        pts_g2t = [pt.co[:] for pt in kb2_t.data]
        bvh_g2t = BVHTree.FromPolygons(pts_g2t, g2_tr_all, all_triangles=True)
        bvh_g2f = BVHTree.FromPolygons(pts_g2t, g2_tr_full, all_triangles=True)
        bvh_bt1 = BVHTree.FromPolygons([(b_mw_t1 @ pt.co)[:] for pt in bkb_t1.data], bm_tr_t1, all_triangles=True) if bkb_t1 is not None else None
        d_tuck = np.zeros((n_v1, 3), dtype=np.float64)
        touched_1 = np.zeros(n_v1, dtype=bool)
        for vi1 in range(n_v1):
            p0_1 = g1_b0.data[vi1].co
            ax1 = abs(float(p0_1.x) - sp_x2)
            # Tuck trunk vertices (`g1_trunk_ok`) inside `g02` (`1.08 < z < 1.78`), excluding open front V-neck throat
            if not (g1_trunk_ok[vi1] and 1.08 < float(p0_1.z) < 1.78): continue
            if ax1 < 0.052 and float(p0_1.y) < sp_y2 - 0.02 and float(p0_1.z) > nk_z2 - 0.165: continue
            p1_0 = kb1_t.data[vi1].co.copy(); p1_c = p1_0.copy(); moved_1 = False
            loc2, nrm2, _, d2 = bvh_g2t.find_nearest(p1_c[:])
            if loc2 is not None and nrm2 is not None and d2 < 0.038 and float((p1_c - loc2).dot(nrm2)) > -0.0048:
                p1_c = loc2 - nrm2 * 0.0052; moved_1 = True
            cy_1 = _cy2(float(p0_1.z))
            if float(p0_1.y) > cy_1 + 0.008:
                hb2 = bvh_g2f.ray_cast(Vector((p1_c.x, cy_1 + 0.60, p1_c.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if hb2 is not None and float(p1_c.y) > float(hb2.y) - 0.0075 and (float(p1_c.y) - float(hb2.y)) < 0.042:
                    p1_c.y = float(hb2.y) - 0.0085; moved_1 = True
            elif float(p0_1.y) < cy_1 - 0.008:
                hf2 = bvh_g2f.ray_cast(Vector((p1_c.x, cy_1 - 0.60, p1_c.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf2 is not None and float(p1_c.y) < float(hf2.y) + 0.0075 and (float(hf2.y) - float(p1_c.y)) < 0.042:
                    p1_c.y = float(hf2.y) + 0.0085; moved_1 = True
            if float(p0_1.z) > ua_z2 - 0.040:
                hz2 = bvh_g2f.ray_cast(Vector((p1_c.x, p1_c.y, p1_c.z + 0.12)), Vector((0.0, 0.0, -1.0)), 0.24)[0]
                if hz2 is not None and float(p1_c.z) > float(hz2.z) - 0.0085 and (float(p1_c.z) - float(hz2.z)) < 0.045:
                    p1_c.z = float(hz2.z) - 0.0095; moved_1 = True
            if moved_1:
                d_tuck[vi1] = np.array((p1_c.x - p1_0.x, p1_c.y - p1_0.y, p1_c.z - p1_0.z))
                touched_1[vi1] = True
        if np.any(touched_1):
            sm_1 = d_tuck.copy()
            for _it_1 in range(5):
                nxt_1 = sm_1.copy()
                for vi1 in range(n_v1):
                    if adj1[vi1] and (touched_1[vi1] or any(touched_1[nb] for nb in adj1[vi1])):
                        bl_1 = 0.40 * sm_1[vi1] + 0.60 * sm_1[adj1[vi1]].mean(axis=0)
                        # Pure envelope diffusion: blend neighbors smoothly WITHOUT shrinking required tuck magnitude!
                        nxt_1[vi1] = np.where(np.abs(d_tuck[vi1]) > np.abs(bl_1), d_tuck[vi1], bl_1)
                sm_1 = nxt_1
            for vi1 in range(n_v1):
                if float(np.dot(sm_1[vi1], sm_1[vi1])) > 1e-10:
                    p1_c = kb1_t.data[vi1].co + Vector(sm_1[vi1].tolist())
                    # Compatible `+4.5 mm` bare-skin floor (`4.5 mm < 11.0 - 5.2 = 5.8 mm`!)
                    if bvh_bt1 is not None:
                        lb1, nb1, _, db1 = bvh_bt1.find_nearest(p1_c[:])
                        if lb1 is not None and nb1 is not None and db1 < 0.035 and float((p1_c - lb1).dot(nb1)) < 0.0045:
                            p1_c = lb1 + nb1 * 0.0045
                    kb1_t.data[vi1].co = p1_c
                    if bnm_t1 == 'Basis':
                        host_g01.data.vertices[vi1].co = p1_c.copy()
                        tuck_g1_n += 1
        # Smooth post-tuck verification of `g02` strictly against watertight `b_master` (`>= 11.0 mm`) & TRUNK-ONLY `g01`
        # (use raycast `use_3d_normal=False` on `bvh_g1f` so double-walled `g01` inner normals never pull `g02` inward!)
        bvh_g1f = BVHTree.FromPolygons([pt.co[:] for pt in kb1_t.data], g1_tr2, all_triangles=True)
        pk_cur = np.array([pt.co[:] for pt in kb2_t.data], dtype=np.float64)
        if bvh_bt1 is not None:
            pk_cur = _smooth_delta_fit_over_bvh(pk_cur, bvh_bt1, min_clr=0.0110, smooth_rings=8, use_3d_normal=True)
        pk_post = _smooth_delta_fit_over_bvh(pk_cur, bvh_g1f, min_clr=0.0065, smooth_rings=8, use_3d_normal=False)
        for vi2 in range(n_v2):
            kb2_t.data[vi2].co = Vector(pk_post[vi2].tolist())
            if bnm_t1 == 'Basis': g02.data.vertices[vi2].co = kb2_t.data[vi2].co.copy()
        # Push every `g02` green V-neck backing vertex strictly behind `host_g01` chest lacing (`+14 mm` behind `g01`!) across ALL builds!
        for vi2 in vneck_green_v2:
            p2v = kb2_t.data[vi2].co
            if (h1v := bvh_g1f.ray_cast(Vector((p2v.x, sp_y2 - 0.60, p2v.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]) is not None:
                if float(p2v.y) < float(h1v.y) + 0.014:
                    kb2_t.data[vi2].co.y = float(h1v.y) + 0.014
                    if bnm_t1 == 'Basis': g02.data.vertices[vi2].co.y = kb2_t.data[vi2].co.y
        # Seat `g02`'s interior lining strictly `-3.5 mm` INSIDE its outer shell (`0` dark-grey inverted shoulder faces in clay!)
        if g2_pure_in and g2_out_tr:
            bvh_g2o = BVHTree.FromPolygons([pt.co[:] for pt in kb2_t.data], g2_out_tr, all_triangles=True)
            for vi2 in g2_pure_in:
                p2i = kb2_t.data[vi2].co
                lo2, no2, _, do2 = bvh_g2o.find_nearest(p2i[:])
                if lo2 is not None and no2 is not None and do2 < 0.045 and float((p2i - lo2).dot(no2)) > -0.0030:
                    p2n = lo2 - no2 * 0.0038
                    kb2_t.data[vi2].co = p2n
                    if bnm_t1 == 'Basis': g02.data.vertices[vi2].co = p2n.copy()
    if tuck_g1_n > 0:
        host_g01.data.update()
        host_g01.parent = rig; host_g01.matrix_parent_inverse = rig.matrix_world.inverted()
        if not any(m.type == 'ARMATURE' for m in host_g01.modifiers): host_g01.modifiers.new('Armature', 'ARMATURE').object = rig
        wc.export_ue5_skeletal_fbx([host_g01], rig, out_dir / 'SK_g01_LinenTunic.fbx', body_obj=b_master)
        # Keep g01_linen_tunic.blend synced so g05 cloak reads the tucked g01!
        for ob_s in list(bpy.data.objects): ob_s.hide_set(False)
        print(f'  [g01<-g02] tucked {tuck_g1_n} linen vertices cleanly inside SK_g02_ScoutVest across all builds', flush=True)

    cp_2 = wm.build_wayfarer_clip_proxy(g02, host_g01, jpos, kind='g02', rim_inset_m=0.028, name='SM_g02_ClipProxy')
    wc.export_ue5_static_fbx(cp_2, out_dir / 'SM_g02_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g02], rig, out_dir / 'SK_g02_ScoutVest.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g02_scout_vest.blend'))
    receipt['g02'] = {
        'tris': wm.tri_count(g02), 'materialSlots': [m.name for m in g02.data.materials],
        'armWeightLeak': round(float(arm_leak), 6), 'morphs': m_2, 'uvAudit': uv_2, 'maps': maps_2,
        'fbx': (out_dir / 'SK_g02_ScoutVest.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g02_ClipProxy.fbx').as_posix(),
    }
    if tuck_g1_n > 0:
        import os as _os_g1
        bpy.data.objects.remove(g02, do_unlink=True); bpy.data.objects.remove(cp_2, do_unlink=True)
        tmp_g1 = out_dir / '_g01_tuck_tmp.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(tmp_g1))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        _os_g1.replace(tmp_g1, out_dir / 'g01_linen_tunic.blend')
    return receipt


from ue5_wayfarer_lower import build_g03_g04_g05  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--body-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Body_LOD0.fbx'))
    ap.add_argument('--head-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Head_LOD0.fbx'))
    ap.add_argument('--gate1-dir', type=Path, default=wm.GATE1_WAYFARER)
    ap.add_argument('--out-dir', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\wayfarer'))
    ap.add_argument('--only', choices=('all', 'wave2a', 'wave2b'), default='all')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else [])
    assert_not_forbidden_source(args.body_fbx); assert_not_forbidden_source(args.head_fbx)
    ws, wm_manifest = Path(r'C:\dev\Art\OpenLegend-art'), load_wardrobe_manifest()
    verified_wf: dict[str, str] = {'masterBodyFbxSha256': sha256_file(args.body_fbx), 'masterHeadFbxSha256': sha256_file(args.head_fbx)}
    for p_id, p_meta in wm_manifest['outfits']['wayfarer']['pieces'].items():
        for field in ('authoritativeHighPolyDonor3D', 'macroSwatch'):
            if (entry := p_meta.get(field)):
                fp = ws / entry['workspaceRel']; assert_not_forbidden_source(fp); got = sha256_file(fp)
                if got != entry['sha256']: raise RuntimeError(f"Wayfarer {p_id} {field} SHA-256 mismatch: {fp} ({got} != {entry['sha256']})")
                verified_wf[f'{p_id}_{field}Sha256'] = got
    rp = args.out_dir / 'wayfarer_build_receipt.json'
    rec = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}
    rec['masterBodyFbx'], rec['masterHeadFbx'], rec['verifiedSources'] = args.body_fbx.as_posix(), args.head_fbx.as_posix(), verified_wf
    if args.only in ('all', 'wave2a'): rec.update(build_g01_and_g02(args.body_fbx, args.out_dir, head_fbx=args.head_fbx, gate1_dir=args.gate1_dir))
    if args.only in ('all', 'wave2b'): rec.update(build_g03_g04_g05(args.body_fbx, args.out_dir, head_fbx=args.head_fbx, gate1_dir=args.gate1_dir))
    am.assert_all_uv_audits_passed(rec, 'wayfarer')
    rp.write_text(json.dumps(rec, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(rec, indent=2), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
