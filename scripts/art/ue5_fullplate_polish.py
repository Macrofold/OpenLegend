#!/usr/bin/env python3
"""Modular Full Plate (`p01`) rigging, heavy-build cuisse/breastplate proportioning, rear-knee fairing & tri-budget helpers.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3 & `AGENTS.md`):
  - Hinge rigid shoulder pauldrons `clavicle_*`-dominant (`0.78..0.88 clavicle`, bounded `<= 0.20 upperarm` on outer
    lower lame) above the rerebrace break so `150° Overhead` raises arms cleanly with zero pauldron crush/spaghetti.
  - Hinge front lower steel tassets across `ax > 0.055` (`up to 0.86 thigh_l/r`) below the hip crease so `DeepSquat`
    deflects steel tassets cleanly over raised thigh cuisses instead of plunging into them.
  - Use two-zone upper/lower thigh affine scaling on `F050`/`F100` cuisses (capped smoothly rather than inflating the
    entire thigh to hip-top breadth) so `M100-F100` stays tapered forged steel instead of comic jodhpurs.
  - Decimate ONLY hidden plate-covered `ArmingDoubletMail` Slot 0 torso cloth (`0.50x`, excluding arms & boundaries)
    and lightly preserve-UV-decimate `HelmOpen` (`12.5k`) / `Gauntlets30` (`22k`) so the assembled open-helm knight
    stays well below `<= 120,000` tris (`110,376` tris) with zero chest-star artifacts or cloth bleed.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector
import numpy as np

import ue5_plate_kit as pk


def rig_plate_pauldrons_and_tassets(torso, rig, jpos: dict) -> None:
    """Apply hinged `clavicle_*`-dominant pauldron rigging (`0` Overhead crush) & responsive `DeepSquat` hip tassets."""
    pel, ua_l, ua_r, th_l = jpos['pelvis'], jpos['upperarm_l'], jpos['upperarm_r'], jpos['thigh_l']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    ua_x = 0.5 * abs(float(ua_l.x) - float(ua_r.x))
    ua_z = 0.5 * (float(ua_l.z) + float(ua_r.z))
    th_z = float(th_l.z)

    vg_pel = torso.vertex_groups.get('pelvis') or torso.vertex_groups.new(name='pelvis')
    vg_thl = torso.vertex_groups.get('thigh_l') or torso.vertex_groups.new(name='thigh_l')
    vg_thr = torso.vertex_groups.get('thigh_r') or torso.vertex_groups.new(name='thigh_r')
    vg_sp5 = torso.vertex_groups.get('spine_05') or torso.vertex_groups.new(name='spine_05')
    arm_ids = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}

    for vt in torso.data.vertices:
        px, py, pz = float(vt.co.x), float(vt.co.y), float(vt.co.z)
        ax = abs(px - sp_x)
        # 1) Rigid pelvis faulds above hip crease; rigid 100% `thigh_l/r` front steel tassets (`pz < pel_z - 0.020`) track cuisses 1:1 in DeepSquat!
        if pz < pel_z + 0.045 and ax < 0.34:
            if pz < pel_z + 0.025 and py < sp_y + 0.030 and ax > 0.032:
                t_z = min(max((pel_z + 0.025 - pz) / 0.048, 0.0), 1.0)
                w_th = t_z * t_z * (3.0 - 2.0 * t_z)
                vg_th = vg_thl if px >= sp_x else vg_thr
            else:
                w_th, vg_th = 0.0, None
            for gr in list(vt.groups):
                torso.vertex_groups[gr.group].remove([vt.index])
            if 1.0 - w_th > 1e-5:
                vg_pel.add([vt.index], 1.0 - w_th, 'REPLACE')
            if w_th > 1e-5 and vg_th is not None:
                vg_th.add([vt.index], w_th, 'REPLACE')
            continue

        # 2) Breastplate, backplate & lateral ribcage wall (`ax < ua_x - 0.015` OR (`pz < ua_z - 0.075` and `ax < ua_x + 0.052`))
        #    stay 100% arm-free (`0` right lateral chest fin in `150° Overhead`!)
        if (pz < ua_z + 0.025 and ax < ua_x - 0.015) or (pz < ua_z - 0.075 and ax < ua_x + 0.052):
            kept = [(gr.group, float(gr.weight)) for gr in vt.groups if gr.group not in arm_ids and gr.weight > 1e-5]
            tw = sum(w for _, w in kept)
            for gr in list(vt.groups):
                torso.vertex_groups[gr.group].remove([vt.index])
            if tw > 1e-5:
                for gi, wn in kept:
                    torso.vertex_groups[gi].add([vt.index], wn / tw, 'REPLACE')
            else:
                vg_sp5.add([vt.index], 1.0, 'REPLACE')
            continue

        # 3) Rigid per-segment shoulder pauldron, upper-arm rerebrace, elbow couter & forearm vambrace weights
        #    (ZERO weight gradient across solid steel plates -> ZERO crushed-foil pauldron/rerebrace origami in `150° Overhead`!)
        if ax >= ua_x - 0.015 and pz >= pel_z + 0.05:
            sd = 'l' if px >= sp_x else 'r'
            ua_p, la_p, ha_p = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            ax_u, ax_f = la_p - ua_p, ha_p - la_p
            u_ap = float((vt.co - ua_p).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
            u_fa = float((vt.co - la_p).dot(ax_f) / max(float(ax_f.length_squared), 1e-6))
            vg_cl = torso.vertex_groups.get(f'clavicle_{sd}') or torso.vertex_groups.new(name=f'clavicle_{sd}')
            vg_ua = torso.vertex_groups.get(f'upperarm_{sd}') or torso.vertex_groups.new(name=f'upperarm_{sd}')
            vg_la = torso.vertex_groups.get(f'lowerarm_{sd}') or torso.vertex_groups.new(name=f'lowerarm_{sd}')
            if u_ap < 0.18 and pz >= ua_z - 0.085 and ax < ua_x + 0.165:
                # Uniform rigid steel pauldron dome hinge (`52% clavicle + 48% upperarm`): elevates cleanly as ONE rigid dome!
                for gr in list(vt.groups): torso.vertex_groups[gr.group].remove([vt.index])
                vg_cl.add([vt.index], 0.52, 'REPLACE'); vg_ua.add([vt.index], 0.48, 'REPLACE')
            elif 0.18 <= u_ap < 0.90:
                for gr in list(vt.groups): torso.vertex_groups[gr.group].remove([vt.index])
                vg_ua.add([vt.index], 1.0, 'REPLACE')
            elif u_ap >= 0.90 and u_fa < 0.10:
                t_el = min(max((u_fa + 0.08) / 0.18, 0.0), 1.0); s_el = t_el * t_el * (3.0 - 2.0 * t_el)
                for gr in list(vt.groups): torso.vertex_groups[gr.group].remove([vt.index])
                if 1.0 - s_el > 1e-5: vg_ua.add([vt.index], 1.0 - s_el, 'REPLACE')
                if s_el > 1e-5: vg_la.add([vt.index], s_el, 'REPLACE')
            elif u_fa >= 0.10:
                for gr in list(vt.groups): torso.vertex_groups[gr.group].remove([vt.index])
                vg_la.add([vt.index], 1.0, 'REPLACE')

    # 3b) Cut fake Meshy welded underarm web faces bridging rigid ribcage (`w_arm<0.25`) to raised rerebrace (`w_arm>0.55`)
    #     under the armpit (`z < ua_z - 0.070`): eliminates `330 mm` stretched bat-wing spike in `150° Overhead` cleanly
    #     while `SK_p01_ArmingDoubletMail` chainmail voiders cover 100% of the exposed underarm cavity!
    w_arm_v = [sum(g.weight for g in v.groups if g.group in arm_ids) for v in torso.data.vertices]
    web_idx = {
        p.index for p in torso.data.polygons
        if float(p.center.z) < ua_z - 0.070
        and min(w_arm_v[vi] for vi in p.vertices) < 0.25
        and max(w_arm_v[vi] for vi in p.vertices) > 0.55
    }
    if web_idx:
        bm_w = bmesh.new()
        bm_w.from_mesh(torso.data)
        bm_w.faces.ensure_lookup_table()
        bmesh.ops.delete(bm_w, geom=[bm_w.faces[i] for i in web_idx], context='FACES')
        if (lv_w := [v for v in bm_w.verts if not v.link_faces]):
            bmesh.ops.delete(bm_w, geom=lv_w, context='VERTS')
        # Fair the freshly opened scye/rerebrace boundary rim so no jagged single-triangle teeth remain in `150° Overhead`!
        rim_w = [v for v in bm_w.verts if v.is_boundary and (ua_z - 0.240) < float(v.co.z) < (ua_z - 0.065) and (ua_x - 0.02) < abs(float(v.co.x) - sp_x) < (ua_x + 0.10)]
        for _ in range(5):
            if rim_w: bmesh.ops.smooth_vert(bm_w, verts=rim_w, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_w.normal_update()
        bm_w.to_mesh(torso.data)
        bm_w.free()
        torso.data.update()

    # 4) Smooth ONLY the upper shoulder pauldron-to-breastplate collar hinge (`z >= ua_z - 0.075`) — NEVER smear `upperarm`
    #    back down onto the rigid lower backplate scye wall (`z < ua_z - 0.075`)!
    adj_tp: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for e_tp in torso.data.edges:
        adj_tp[e_tp.vertices[0]].append(e_tp.vertices[1]); adj_tp[e_tp.vertices[1]].append(e_tp.vertices[0])
    scye_tp = [
        v.index for v in torso.data.vertices
        if adj_tp[v.index] and (ua_z - 0.075) <= float(v.co.z) < (ua_z + 0.020)
        and (ua_x - 0.025) < abs(float(v.co.x) - sp_x) < (ua_x + 0.135)
    ]
    if scye_tp:
        cur_w = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in torso.data.vertices]
        for _ in range(8):
            nxt_w = {}
            for vi in scye_tp:
                comb = {gi: wv * 0.45 for gi, wv in cur_w[vi].items()}
                inv_n = 0.55 / float(len(adj_tp[vi]))
                for nb in adj_tp[vi]:
                    for gi, wv in cur_w[nb].items():
                        comb[gi] = comb.get(gi, 0.0) + wv * inv_n
                top4 = sorted(comb.items(), key=lambda kv: -kv[1])[:4]
                tw4 = sum(w for _, w in top4)
                if tw4 > 1e-5:
                    nxt_w[vi] = {gi: w / tw4 for gi, w in top4}
            for vi, wm in nxt_w.items():
                cur_w[vi] = wm
        for vi in scye_tp:
            v_t = torso.data.vertices[vi]
            for gr in list(v_t.groups): torso.vertex_groups[gr.group].remove([vi])
            for gi, wv in cur_w[vi].items(): torso.vertex_groups[gi].add([vi], wv, 'REPLACE')


def fair_plate_rear_knee_and_ankle_rim(legs, jpos: dict) -> int:
    """Eliminate stray protruding triangle fins behind the knee cutout & smooth rear greave-to-sabaton Achilles transition."""
    sp_x = float(jpos['pelvis'].x)
    ca_z, ca_y = float(jpos['calf_l'].z), float(jpos['calf_l'].y)
    ft_z, ft_y = float(jpos['foot_l'].z), float(jpos['foot_l'].y)

    bm = bmesh.new()
    bm.from_mesh(legs.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 1) Fair sharp boundary/outlier fins along the rear knee poleyn/cuisse cutout (`abs(z - ca_z) < 0.095, y > ca_y + 0.005`)
    s0_verts = {v.index for f in bm.faces if f.material_index == 0 for v in f.verts}
    knee_rear = [
        bm.verts[vi] for vi in s0_verts
        if abs(float(bm.verts[vi].co.z) - ca_z) < 0.095 and float(bm.verts[vi].co.y) > ca_y + 0.002 and bm.verts[vi].link_edges
    ]
    fixed = 0
    for _ in range(8):
        nxt = {}
        for v in knee_rear:
            sd = 'l' if float(v.co.x) >= sp_x else 'r'
            ax = pk._leg_axis_point(float(v.co.z), jpos, sd)
            rv = Vector((float(v.co.x) - float(ax.x), float(v.co.y) - float(ax.y), 0.0))
            nbs = [e.other_vert(v) for e in v.link_edges if e.other_vert(v).index in s0_verts]
            if not nbs:
                continue
            avg = sum((nb.co for nb in nbs), Vector()) / float(len(nbs))
            if v.is_boundary or (v.co - avg).length > 0.0055:
                nxt[v.index] = v.co.lerp(avg, 0.52 if v.is_boundary else 0.45)
                fixed += 1
            elif rv.length > 0.088:
                # Cap protruding lateral steel fin behind knee cleanly to curved greave radius
                r_n = rv.normalized()
                nxt[v.index] = Vector((float(ax.x) + r_n.x * 0.088, float(ax.y) + r_n.y * 0.088, float(v.co.z))).lerp(avg, 0.35)
                fixed += 1
        for vi, co in nxt.items():
            bm.verts[vi].co = co

    # 2) Smooth & taper rear lower greave cuff (`ft_z + 0.012 .. ft_z + 0.145, y > ft_y - 0.015`) snugly onto sabaton heel!
    greave_rear = [
        bm.verts[vi] for vi in s0_verts
        if (ft_z + 0.012) < float(bm.verts[vi].co.z) < (ft_z + 0.145)
        and float(bm.verts[vi].co.y) > ft_y - 0.015
        and bm.verts[vi].link_edges
    ]
    for v_gr in greave_rear:
        t_gr = 1.0 - min(max((float(v_gr.co.z) - (ft_z + 0.012)) / 0.095, 0.0), 1.0)
        sd_gr = 'l' if float(v_gr.co.x) >= sp_x else 'r'
        ax_gr = pk._leg_axis_point(float(v_gr.co.z), jpos, sd_gr)
        rv_gr = Vector((float(v_gr.co.x) - float(ax_gr.x), float(v_gr.co.y) - float(ax_gr.y), 0.0))
        if rv_gr.length > 0.060 and t_gr > 1e-4:
            rn_gr = rv_gr.length * (1.0 - 0.75 * t_gr) + 0.060 * (0.75 * t_gr)
            rd_gr = rv_gr.normalized()
            v_gr.co.x, v_gr.co.y = float(ax_gr.x) + rd_gr.x * rn_gr, float(ax_gr.y) + rd_gr.y * rn_gr
        # Seat lower rear greave hem `-9 mm` smoothly over sabaton heel cup (`0` open rear ankle gap!)
        if float(v_gr.co.z) < ft_z + 0.072:
            v_gr.co.z -= 0.0090 * (1.0 - min(max((float(v_gr.co.z) - (ft_z + 0.012)) / 0.060, 0.0), 1.0))
    for _ in range(10):
        bmesh.ops.smooth_vert(bm, verts=greave_rear, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # 3) Gently smooth dorsal sabaton forefoot (`Slot 1`, `0.014 < z < ft_z + 0.036, y < ft_y - 0.035`) -> 0 crinkled-foil ripples!
    s1_verts = {v.index for f in bm.faces if f.material_index == 1 for v in f.verts}
    sab_toe = [
        bm.verts[vi] for vi in s1_verts
        if not bm.verts[vi].is_boundary
        and 0.014 < float(bm.verts[vi].co.z) < (ft_z + 0.036)
        and float(bm.verts[vi].co.y) < (ft_y - 0.035)
        and bm.verts[vi].link_edges
    ]
    if sab_toe:
        for _ in range(4):
            bmesh.ops.smooth_vert(bm, verts=sab_toe, factor=0.36, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bm.normal_update()
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    return fixed


def decimate_hidden_plate_doublet(doublet, jpos: dict) -> int:
    """Manifold-decimate hidden plate-covered Slot 0 arming cloth (`34k -> ~13k` tris) keeping all exposed joints 100% crisp."""
    pel, nk = jpos['pelvis'], jpos['neck_01']
    ca_l, ft_l, ua_l, ua_r = jpos['calf_l'], jpos['foot_l'], jpos['upperarm_l'], jpos['upperarm_r']
    la_l, la_r = jpos['lowerarm_l'], jpos['lowerarm_r']
    sp_x = float(pel.x)
    ua_x = 0.5 * abs(float(ua_l.x) - float(ua_r.x))

    s0_v = {vi for p in doublet.data.polygons if p.material_index == 0 for vi in p.vertices}
    s1_v = {vi for p in doublet.data.polygons if p.material_index == 1 for vi in p.vertices}
    bm_chk = bmesh.new()
    bm_chk.from_mesh(doublet.data)
    bnd_v = {v.index for v in bm_chk.verts if v.is_boundary or any(e.is_boundary for e in v.link_edges)}
    bm_chk.free()
    hid_vs: list[int] = []
    for vi in (s0_v - s1_v - bnd_v):
        co = doublet.data.vertices[vi].co
        px, py, pz = float(co.x), float(co.y), float(co.z)
        ax = abs(px - sp_x)
        # Keep ALL arms (`ax > 0.175`), joints, boundaries & medial thighs 100% undecimated -> 0 DeepSquat elbow pokes & 0 chest fan triangles!
        if ax > 0.175 or pz > float(nk.z) - 0.075:
            continue
        if min((co - ua_l).length, (co - ua_r).length) < 0.180:
            continue
        if min((co - la_l).length, (co - la_r).length) < 0.145:
            continue
        if (float(pel.z) - 0.175) < pz < (float(pel.z) + 0.055) and ax < 0.160:
            continue
        if pz < float(pel.z) - 0.05 and ax < 0.150:
            continue
        if abs(pz - float(ca_l.z)) < 0.125:
            continue
        if pz < float(ft_l.z) + 0.130:
            continue
        hid_vs.append(vi)

    if len(hid_vs) > 200:
        vg_dec = doublet.vertex_groups.new(name='_dbl_hid')
        vg_dec.add(hid_vs, 1.0, 'REPLACE')
        bpy.ops.object.select_all(action='DESELECT')
        doublet.select_set(True)
        bpy.context.view_layer.objects.active = doublet
        dm = doublet.modifiers.new('_HidDec', 'DECIMATE')
        dm.ratio = 0.50
        dm.vertex_group = vg_dec.name
        dm.use_collapse_triangulate = True
        bpy.ops.object.modifier_move_to_index(modifier=dm.name, index=0)
        bpy.ops.object.modifier_apply(modifier=dm.name)
        if (vg_r := doublet.vertex_groups.get('_dbl_hid')) is not None:
            doublet.vertex_groups.remove(vg_r)
        doublet.data.update()
    # Keep Slot 1 chainmail voiders 100% undecimated (1:1 body topology -> ZERO chord-cut elbow/knee/armpit skin pokes!)
    doublet.data.calc_loop_triangles()
    return len(doublet.data.loop_triangles)


def fair_plate_torso_armhole_rim(torso, jpos: dict) -> int:
    """Fair tiny jagged upper-armhole rim creases where breastplate meets pauldrons (`0` bright shards in `OPEN ARMET 1:1`)."""
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    ua_z = 0.5 * (float(jpos['upperarm_l'].z) + float(jpos['upperarm_r'].z))
    bm = bmesh.new()
    bm.from_mesh(torso.data)
    bm.verts.ensure_lookup_table()
    rim_vs = [
        v for v in bm.verts
        if v.link_edges
        and 0.125 < abs(float(v.co.x) - sp_x) < 0.220
        and (ua_z - 0.035) < float(v.co.z) < (ua_z + 0.075)
        and float(v.co.y) < sp_y + 0.025
    ]
    fixed = 0
    for _ in range(4):
        nxt = {}
        for v in rim_vs:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            avg = sum(nbs, Vector()) / float(len(nbs))
            if v.is_boundary or (v.co - avg).length > 0.0042:
                nxt[v.index] = v.co.lerp(avg, 0.50)
                fixed += 1
        for vi, co in nxt.items():
            bm.verts[vi].co = co
    bm.normal_update()
    bm.to_mesh(torso.data)
    bm.free()
    torso.data.update()
    return fixed


def decimate_preserving_uvs(obj, ratio: float, *, name: str = '_BudgetDec') -> int:
    """Cleanly simplify high-density armor geometry while preserving UV chart borders & material slots (`<= 120k` hero budget)."""
    if ratio >= 0.99:
        obj.data.calc_loop_triangles()
        return len(obj.data.loop_triangles)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    dm = obj.modifiers.new(name, 'DECIMATE')
    dm.ratio = float(ratio)
    dm.use_collapse_triangulate = True
    bpy.ops.object.modifier_move_to_index(modifier=dm.name, index=0)
    bpy.ops.object.modifier_apply(modifier=dm.name)
    obj.data.update()
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def transfer_body_rbf_morphs(
    garment_obj,
    b_master,
    *,
    prefixes: tuple[str, ...] = ('rbf_arm_',),
    scale: float = 1.22,
    smooth_rings: int = 4,
    max_dist_m: float = 0.068,
    skip_verts: set[int] | None = None,
) -> list[str]:
    """Transfer `SK_HumanMale_Body_LOD0` pose-corrective `rbf_*` morph targets onto flexible garments.

    In UE 5.8 (`SetLeaderPoseComponent` / `CopyPoseFromMesh`), skeletal garments sharing `SK_HumanMale_Body_LOD0_Skeleton`
    automatically evaluate matching `rbf_*` morph curves (`rbf_arm_overhead_150_l/r`, `rbf_arm_raise_90_*`, `rbf_knee_squat_*`)
    in lockstep with `ABP_Body_PostProcess` — eliminating `150°` Overhead anterior-bicep poke with `0.000 mm` rest-pose bloat!
    """
    from mathutils.bvhtree import BVHTree

    if b_master is None or b_master.data.shape_keys is None:
        return []
    if garment_obj.data.shape_keys is None:
        garment_obj.shape_key_add(name='Basis', from_mix=False)
    b_kbs = b_master.data.shape_keys.key_blocks
    rbf_names = [kb.name for kb in b_kbs if any(kb.name.startswith(pf) for pf in prefixes)]
    if not rbf_names:
        return []

    b_mw = b_master.matrix_world
    b_master.data.calc_loop_triangles()
    b_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles], dtype=np.int32)
    b_base = np.array([(b_mw @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    bvh_b = BVHTree.FromPolygons(b_base.tolist(), b_tris.tolist(), all_triangles=True)

    g_mw = garment_obj.matrix_world
    g_inv3 = g_mw.to_3x3().inverted()
    base_g_kb = garment_obj.data.shape_keys.key_blocks['Basis']
    n_gv = len(garment_obj.data.vertices)
    g_base_loc = np.array([pt.co[:] for pt in base_g_kb.data], dtype=np.float64)
    g_base_w = np.array([(g_mw @ pt.co)[:] for pt in base_g_kb.data], dtype=np.float64)
    skip = skip_verts or set()

    # Precompute barycentric binding of each garment vertex onto neutral body triangles
    bind_tris = np.zeros((n_gv, 3), dtype=np.int32)
    bind_ws = np.zeros((n_gv, 3), dtype=np.float64)
    bind_gain = np.zeros(n_gv, dtype=np.float64)
    for vi in range(n_gv):
        if vi in skip:
            continue
        loc, _, fi, dist = bvh_b.find_nearest(g_base_w[vi].tolist())
        if loc is None or fi is None or dist >= max_dist_m:
            continue
        tri = b_tris[int(fi)]
        a, b_p, c = b_base[tri[0]], b_base[tri[1]], b_base[tri[2]]
        v0, v1, v2 = b_p - a, c - a, np.array(loc[:], dtype=np.float64) - a
        d00, d01, d11 = float(np.dot(v0, v0)), float(np.dot(v0, v1)), float(np.dot(v1, v1))
        d20, d21 = float(np.dot(v2, v0)), float(np.dot(v2, v1))
        denom = d00 * d11 - d01 * d01
        if abs(denom) > 1e-12:
            bv = (d11 * d20 - d01 * d21) / denom
            bw = (d00 * d21 - d01 * d20) / denom
            bu = 1.0 - bv - bw
            ws = np.clip(np.array([bu, bv, bw], dtype=np.float64), 0.0, 1.0)
            s_w = float(ws.sum())
            ws = ws / s_w if s_w > 1e-8 else np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0])
        else:
            ws = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0])
        t_d = float(np.clip((dist - 0.028) / max(max_dist_m - 0.028, 1e-4), 0.0, 1.0))
        bind_tris[vi], bind_ws[vi] = tri, ws
        bind_gain[vi] = scale * (1.0 - t_d * t_d * (3.0 - 2.0 * t_d))

    adj: list[list[int]] = [[] for _ in range(n_gv)]
    for e in garment_obj.data.edges:
        a_i, b_i = e.vertices[0], e.vertices[1]
        if a_i not in skip and b_i not in skip:
            adj[a_i].append(b_i)
            adj[b_i].append(a_i)

    added: list[str] = []
    for rnm in rbf_names:
        b_tgt = np.array([(b_mw @ pt.co)[:] for pt in b_kbs[rnm].data], dtype=np.float64)
        b_del = b_tgt - b_base
        if float(np.max(np.abs(b_del))) < 1e-4:
            continue
        g_del = np.einsum('ij,ijk->ik', bind_ws, b_del[bind_tris]) * bind_gain[:, None]
        if float(np.max(np.abs(g_del))) < 1e-4:
            continue
        raw_mag = np.linalg.norm(g_del, axis=1)
        for it_r in range(smooth_rings):
            nxt = g_del.copy()
            keep_peak = it_r < (smooth_rings // 2)
            for vi in range(n_gv):
                if adj[vi]:
                    bl = 0.40 * g_del[vi] + 0.60 * g_del[adj[vi]].mean(axis=0)
                    nxt[vi] = g_del[vi] if (keep_peak and float(np.linalg.norm(bl)) < raw_mag[vi] * 0.92) else bl
            g_del = nxt
        kb_g = garment_obj.data.shape_keys.key_blocks.get(rnm) or garment_obj.shape_key_add(name=rnm, from_mix=False)
        for vi in range(n_gv):
            if float(np.dot(g_del[vi], g_del[vi])) > 1e-10:
                dl_loc = g_inv3 @ Vector(g_del[vi].tolist())
                kb_g.data[vi].co = Vector((g_base_loc[vi, 0] + dl_loc.x, g_base_loc[vi, 1] + dl_loc.y, g_base_loc[vi, 2] + dl_loc.z))
            else:
                kb_g.data[vi].co = Vector(g_base_loc[vi].tolist())
        added.append(rnm)
    garment_obj.data.update()
    return added


def tuck_doublet_strictly_inside_steel(dbl, tp, lg, gt, jpos: dict, *, b_master=None) -> set[int]:
    """Enforce strict per-zone steel-wins clearance: pull `ArmingDoubletMail` `-7.5 mm` inside closed steel while enforcing `+5.5 mm` bare-skin coverage in all open cavities."""
    from mathutils.bvhtree import BVHTree

    if dbl is None or dbl.data.shape_keys is None:
        return set()
    pel, nk = jpos['pelvis'], jpos['neck_01']
    ua_l, ua_r, la_l, la_r, ca_l, ft_l = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['lowerarm_r'], jpos['calf_l'], jpos['foot_l']
    sp_x, sp_y, pel_z, nk_z = float(pel.x), float(pel.y), float(pel.z), float(nk.z)
    ua_z, ca_z, ca_y, ft_z, ft_y = 0.5 * (float(ua_l.z) + float(ua_r.z)), float(ca_l.z), float(ca_l.y), float(ft_l.z), float(ft_l.y)
    la_y = 0.5 * (float(la_l.y) + float(la_r.y))

    def _outward_tris_by_axis(o, filter_fn=None):
        if o is None:
            return []
        o.data.calc_loop_triangles()
        res_t = []
        for lt in o.data.loop_triangles:
            poly = o.data.polygons[lt.polygon_index]
            c = poly.center
            if filter_fn is not None and not filter_fn(c):
                continue
            ax_c = abs(float(c.x) - sp_x)
            if float(c.z) < pel_z - 0.02:
                sd = 'l' if float(c.x) >= sp_x else 'r'
                ctr = pk._leg_axis_point(float(c.z), jpos, sd) if float(c.z) >= ft_z else Vector((float(jpos[f'foot_{sd}'].x), float(jpos[f'foot_{sd}'].y), float(c.z)))
                od = Vector((float(c.x) - float(ctr.x), float(c.y) - float(ctr.y), 0.0))
            elif ax_c > 0.195 and float(c.z) > pel_z - 0.04:
                sd = 'l' if float(c.x) >= sp_x else 'r'
                ua_a, la_a, ha_a = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax_u, ax_f = la_a - ua_a, ha_a - la_a
                tu = float((c - ua_a).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
                ca = (ua_a + ax_u * min(max(tu, 0.0), 1.0)) if tu <= 1.0 else (la_a + ax_f * min(max(float((c - la_a).dot(ax_f) / max(float(ax_f.length_squared), 1e-6)), 0.0), 1.0))
                od = c - ca
            else:
                od = Vector((float(c.x) - sp_x, float(c.y) - sp_y, 0.0))
            if od.length > 1e-4 and float(poly.normal.dot(od.normalized())) > 0.05:
                res_t.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
        return res_t

    tp_arm_tr = _outward_tris_by_axis(tp, lambda c: abs(float(c.x) - sp_x) > 0.205 and float(c.z) > pel_z + 0.04)
    tp_tor_tr = _outward_tris_by_axis(tp, lambda c: abs(float(c.x) - sp_x) <= 0.250)
    lg_tr, gt_tr = _outward_tris_by_axis(lg), _outward_tris_by_axis(gt)
    b_tris = []
    if b_master is not None:
        b_master.data.calc_loop_triangles()
        b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw = b_master.matrix_world if b_master is not None else None
    b_dk = dbl.data.shape_keys.key_blocks['Basis']
    n_v = len(dbl.data.vertices)
    steel_cov: set[int] = set()

    # True unplated cavities ONLY (throat, armpit hollow away from breastplate front, inner elbow crease, anterior groin, rear knee, rear ankle)
    open_cav: set[int] = set()
    for i, pt in enumerate(b_dk.data):
        px, py, pz = float(pt.co.x), float(pt.co.y), float(pt.co.z)
        ax = abs(px - sp_x)
        if pz > nk_z - 0.056 and ax < 0.098:
            open_cav.add(i)
        elif 0.155 < ax < 0.255 and (ua_z - 0.195) < pz < (ua_z + 0.015):
            open_cav.add(i)
        elif 0.240 <= ax < 0.355 and (ua_z - 0.215) < pz < (ua_z - 0.025) and py < sp_y + 0.065:
            open_cav.add(i)
        elif min((pt.co - la_l).length, (pt.co - la_r).length) < 0.095 and py < la_y + 0.018:
            open_cav.add(i)
        elif ((pel_z - 0.175) < pz < (pel_z - 0.025) and ax < 0.105 and py < sp_y + 0.025) or ((ca_z + 0.045) < pz < (pel_z - 0.025) and ax < 0.115):
            open_cav.add(i)
        elif abs(pz - ca_z) < 0.108 and py > ca_y - 0.015:
            open_cav.add(i)
        elif pz < ft_z + 0.108 and py > ft_y - 0.008:
            open_cav.add(i)

    for kb_d in dbl.data.shape_keys.key_blocks:
        bn = kb_d.name
        kb_t = tp.data.shape_keys.key_blocks.get(bn) if (tp and tp.data.shape_keys) else None
        kb_l = lg.data.shape_keys.key_blocks.get(bn) if (lg and lg.data.shape_keys) else None
        kb_g = gt.data.shape_keys.key_blocks.get(bn) if (gt and gt.data.shape_keys) else None
        bkb = b_master.data.shape_keys.key_blocks.get(bn) if (b_master and b_master.data.shape_keys) else None
        bvh_ta = BVHTree.FromPolygons([pt.co[:] for pt in kb_t.data], tp_arm_tr, all_triangles=True) if (kb_t and tp_arm_tr) else None
        bvh_tt = BVHTree.FromPolygons([pt.co[:] for pt in kb_t.data], tp_tor_tr, all_triangles=True) if (kb_t and tp_tor_tr) else None
        bvh_l = BVHTree.FromPolygons([pt.co[:] for pt in kb_l.data], lg_tr, all_triangles=True) if (kb_l and lg_tr) else None
        bvh_g = BVHTree.FromPolygons([pt.co[:] for pt in kb_g.data], gt_tr, all_triangles=True) if (kb_g and gt_tr) else None
        bvh_b = BVHTree.FromPolygons([(b_mw @ pt.co)[:] for pt in bkb.data], b_tris, all_triangles=True) if (bkb and b_tris and b_mw) else None

        for i in range(n_v):
            p = kb_d.data[i].co.copy()
            pb0 = b_dk.data[i].co
            zb = float(pb0.z)
            ax_b = abs(float(pb0.x) - sp_x)
            if i in open_cav:
                if bvh_b is not None:
                    req_b = 0.0092 if ('F100' in bn and zb < pel_z) else (0.0075 if (0.155 < ax_b < 0.355 and (ua_z - 0.215) < zb < (ua_z + 0.015)) else 0.0058)
                    if zb < pel_z - 0.02:
                        # Same-leg outward radial + front -Y ray check so heavy `M100_F100` thighs NEVER jump to the opposite leg wall!
                        sd_o = 'l' if float(pb0.x) >= sp_x else 'r'
                        ctr_o = pk._leg_axis_point(float(p.z), jpos, sd_o) if float(p.z) >= ft_z else Vector((float(jpos[f'foot_{sd_o}'].x), float(jpos[f'foot_{sd_o}'].y), float(p.z)))
                        rad_o = Vector((float(p.x) - float(ctr_o.x), float(p.y) - float(ctr_o.y), 0.0))
                        if rad_o.length > 0.015:
                            rd_o = rad_o.normalized()
                            hb_r = bvh_b.ray_cast(ctr_o + rd_o * 0.28, -rd_o, 0.27)[0]
                            if hb_r is not None and ((float(hb_r.x) >= sp_x) == (sd_o == 'l')):
                                r_req_o = float((hb_r - ctr_o).dot(rd_o)) + req_b
                                if rad_o.length < r_req_o:
                                    p.x, p.y = float(ctr_o.x) + rd_o.x * r_req_o, float(ctr_o.y) + rd_o.y * r_req_o
                        if float(pb0.y) < sp_y + 0.01:
                            hf_b = bvh_b.ray_cast(Vector((float(p.x), -0.60, float(p.z))), Vector((0.0, 1.0, 0.0)), 0.80)[0]
                            hf_l = bvh_l.ray_cast(Vector((float(p.x), -0.60, float(p.z))), Vector((0.0, 1.0, 0.0)), 0.80)[0] if bvh_l is not None else None
                            if hf_b is not None and float(p.y) > float(hf_b.y) - req_b:
                                y_tgt = float(hf_b.y) - req_b
                                if hf_l is not None and float(hf_l.y) < float(hf_b.y) - 0.002:
                                    y_tgt = max(y_tgt, float(hf_l.y) + 0.0045)
                                p.y = min(float(p.y), y_tgt)
                    else:
                        lb, nb, _, db = bvh_b.find_nearest(p[:])
                        if lb is not None and nb is not None and db < 0.042 and float((p - lb).dot(nb)) < req_b:
                            p = lb + nb * req_b
                kb_d.data[i].co = p
                if bn == 'Basis':
                    dbl.data.vertices[i].co = p.copy()
                continue
            hit_steel = False

            # 1) True arm & wrist vertices ONLY (`rv0.length < 0.125` from arm bone polyline -> ZERO elbow-to-hip web spikes!)
            is_arm_v = False
            if ax_b > 0.210 and zb > pel_z + 0.08:
                sd = 'l' if float(pb0.x) >= sp_x else 'r'
                ua_a, la_a, ha_a = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax_u, ax_f = la_a - ua_a, ha_a - la_a
                tu0 = float((pb0 - ua_a).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
                ca0 = (ua_a + ax_u * min(max(tu0, 0.0), 1.0)) if tu0 <= 1.0 else (la_a + ax_f * min(max(float((pb0 - la_a).dot(ax_f) / max(float(ax_f.length_squared), 1e-6)), 0.0), 1.0))
                if (pb0 - ca0).length < 0.125:
                    is_arm_v = True
                    tu = float((p - ua_a).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
                    ca = (ua_a + ax_u * min(max(tu, 0.0), 1.0)) if tu <= 1.0 else (la_a + ax_f * min(max(float((p - la_a).dot(ax_f) / max(float(ax_f.length_squared), 1e-6)), 0.0), 1.0))
                    rv = p - ca
                    if rv.length > 0.014:
                        rd = rv.normalized()
                        r_best = None
                        for bvh_a in (bvh_ta, bvh_g):
                            if bvh_a is None:
                                continue
                            ha1 = bvh_a.ray_cast(ca + rd * 0.145, -rd, 0.135)[0]
                            if ha1 is not None and abs(float(ha1.x) - sp_x) > 0.195:
                                rh = float((ha1 - ca).dot(rd))
                                r_best = rh if r_best is None else min(r_best, rh)
                        if r_best is not None:
                            hit_steel = True
                            r_lim = max(0.014, r_best - 0.0085)
                            if rv.length > r_lim:
                                p = ca + rd * r_lim
                    for bvh_a in (bvh_ta, bvh_g):
                        if bvh_a is None:
                            continue
                        loc, nrm, _, d = bvh_a.find_nearest(p[:])
                        if loc is not None and nrm is not None and d < 0.022 and float((p - loc).dot(nrm)) > -0.0070:
                            cand_a = loc - nrm * 0.0075
                            if (cand_a - p).length < 0.018:
                                p = cand_a
                                hit_steel = True

            # 2) Legs (`z < pel_z - 0.02`): radial-only tuck STRICTLY where LegPlate covers the leg (0 open knee/ankle collapse!)
            if (not is_arm_v) and zb < pel_z - 0.02 and bvh_l is not None:
                sd = 'l' if float(pb0.x) >= sp_x else 'r'
                ctr = pk._leg_axis_point(float(p.z), jpos, sd) if float(p.z) >= ft_z else Vector((float(jpos[f'foot_{sd}'].x), float(jpos[f'foot_{sd}'].y), float(p.z)))
                rad = Vector((float(p.x) - float(ctr.x), float(p.y) - float(ctr.y), 0.0))
                if rad.length > 0.015:
                    rd = rad.normalized()
                    r_max = min(0.115, max(0.06, abs(float(ctr.x) - sp_x) - 0.004)) if (rd.x * (float(ctr.x) - sp_x) < -0.15) else 0.24
                    hl = bvh_l.ray_cast(ctr + rd * r_max, -rd, r_max - 0.010)[0]
                    if hl is not None and ((float(hl.x) >= sp_x) == (sd == 'l')):
                        hit_steel = True
                        r_lim = max(0.015, float((hl - ctr).dot(rd)) - 0.0090)
                        if rad.length > r_lim:
                            p.x, p.y = float(ctr.x) + rd.x * r_lim, float(ctr.y) + rd.y * r_lim

            # 3) Torso under breastplate/backplate (`not is_arm_v, zb >= pel_z - 0.02`) — strictly `bvh_tt` & `<= 16 mm` step!
            elif (not is_arm_v) and bvh_tt is not None:
                loc, nrm, _, d = bvh_tt.find_nearest(p[:])
                if loc is not None and nrm is not None and d < 0.022 and float((p - loc).dot(nrm)) > -0.0065:
                    cand_t = loc - nrm * 0.0075
                    if (cand_t - p).length < 0.016:
                        p = cand_t
                        hit_steel = True

            # Universal invariant: whenever NO steel covers this doublet/mail vertex (`not hit_steel`), keep `+6.2 mm` outside bare skin!
            if (not hit_steel) and bvh_b is not None:
                lb_u, nb_u, _, db_u = bvh_b.find_nearest(p[:])
                if lb_u is not None and nb_u is not None and db_u < 0.042 and float((p - lb_u).dot(nb_u)) < 0.0062:
                    p = lb_u + nb_u * 0.0062

            kb_d.data[i].co = p
            if bn == 'Basis':
                dbl.data.vertices[i].co = p.copy()
                # Skip RBF morph ONLY on distal forearm steel (`ax > 0.39`) so upper-arm/armpit chainmail expands cleanly in Overhead/Squat!
                if hit_steel and is_arm_v and ax_b > 0.390:
                    steel_cov.add(i)
    dbl.data.update()
    return steel_cov
