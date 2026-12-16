#!/usr/bin/env python3
"""Modular Full Plate (`p01`) rigging, heavy-build cuisse/breastplate proportioning, rear-knee fairing & tri-budget helpers.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3 & `AGENTS.md`):
  - Hinge shoulder pauldrons `upperarm_*`-dominant (`70%->94% upperarm` with clavicle/spine-hinged rear backplate lip) so
    `150° Overhead` keeps pauldrons riding ON TOP of raised arms without under-armpit steel spears or origami.
  - Hinge front lower steel tassets (`100% thigh_l/r` below hip crease) so `DeepSquat` tracks cuisses 1:1.
  - Use two-zone upper/lower thigh affine scaling on `F050`/`F100` cuisses so `M100-F100` stays tapered forged steel.
  - Keep hidden covered `ArmingDoubletMail` tucked behind plate (`d < 36 mm`) while protecting exposed thigh, elbow,
    open trapezius/anterior armpit (`+7.5 mm`), and heavy `F050`/`F100` lateral waist (`+8.5 mm`) from bare skin pokes.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_fullplate_polish.py): post-hoc procedural chainmail skirt, collar fill, and mesh hacks; use ue5_donor_fit.py instead.")


import math
import bmesh, bpy
from mathutils import Vector
import numpy as np
import ue5_plate_kit as pk


def rig_plate_pauldrons_and_tassets(torso, rig, jpos: dict) -> None:
    """Delegate rigid Full Plate pauldron, arm, breastplate, and tasset skinning to `ue5_plate_rigid`."""
    import ue5_plate_rigid as prig

    prig.skin_rigid_torso_plate(torso, rig, jpos)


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

    # 1b) Smooth & tuck jagged posterior half-cuisse rim along the hamstring (`ca_z + 0.045 .. pel_z - 0.03`, `y > leg_ctr.y + 0.01`)
    #     so `P01 DeepSquat 3/4` has a sleek forged steel under-thigh edge (`0` serrated dangling posterior steel teeth!)
    pel_z_f = float(jpos['pelvis'].z)
    cuisse_rear = [
        bm.verts[vi] for vi in s0_verts
        if (ca_z + 0.045) < float(bm.verts[vi].co.z) < (pel_z_f - 0.030)
        and bm.verts[vi].link_edges
        and float(bm.verts[vi].co.y) > float(pk._leg_axis_point(float(bm.verts[vi].co.z), jpos, 'l' if float(bm.verts[vi].co.x) >= sp_x else 'r').y) + 0.012
    ]
    for _ in range(10):
        nxt_cr = {}
        for v in cuisse_rear:
            nbs = [e.other_vert(v) for e in v.link_edges if e.other_vert(v).index in s0_verts]
            if not nbs:
                continue
            avg = sum((nb.co for nb in nbs), Vector()) / float(len(nbs))
            if v.is_boundary or (v.co - avg).length > 0.0040:
                nxt_cr[v.index] = v.co.lerp(avg, 0.62 if v.is_boundary else 0.45)
                fixed += 1
        for vi, co in nxt_cr.items():
            bm.verts[vi].co = co
    for v in cuisse_rear:
        if v.is_boundary:
            sd_cr = 'l' if float(v.co.x) >= sp_x else 'r'
            ax_cr = pk._leg_axis_point(float(v.co.z), jpos, sd_cr)
            rv_cr = Vector((float(v.co.x) - float(ax_cr.x), float(v.co.y) - float(ax_cr.y), 0.0))
            if rv_cr.length > 0.065:
                v.co -= rv_cr.normalized() * 0.0055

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
        if (float(pel.z) - 0.185) < pz < (float(pel.z) + 0.055) and ax < 0.160:
            continue
        if (float(pel.z) - 0.05) < pz < (float(pel.z) + 0.36) and ax > 0.115:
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
        dm.ratio = 0.34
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
        and 0.095 < abs(float(v.co.x) - sp_x) < 0.225
        and (ua_z - 0.035) < float(v.co.z) < (ua_z + 0.095)
        and float(v.co.y) < sp_y + 0.045
    ]
    fixed = 0
    for _ in range(8):
        nxt = {}
        for v in rim_vs:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            avg = sum(nbs, Vector()) / float(len(nbs))
            if v.is_boundary or (v.co - avg).length > 0.0036:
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


def tuck_doublet_strictly_inside_steel(dbl, tp, lg, gt, jpos: dict, *, b_master=None, rig=None, head_obj=None) -> set[int]:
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
    import ue5_plate_rigid as prig

    prig.flare_tassets_outside_legs(tp, lg, jpos, clr_m=0.0070)

    n_v = len(dbl.data.vertices)
    steel_cov: set[int] = set()
    th_steel_cov: set[int] = set()

    # True unplated cavities ONLY (throat, armpit voiders, inner elbow crease, medial groin cutout, rear knee, rear ankle)
    # — solid outer rerebrace arms & plated thighs stay strictly steel-always-wins so chainmail NEVER bleeds through plate!
    open_cav: set[int] = set()
    for i, pt in enumerate(b_dk.data):
        px, py, pz = float(pt.co.x), float(pt.co.y), float(pt.co.z)
        ax = abs(px - sp_x)
        if pz > nk_z - 0.018 and ax < 0.085:
            open_cav.add(i)
        # End `open_cav` cleanly BEFORE the rerebrace top rim (`ax < 0.252`) so there is ZERO abrupt jump / horizontal
        # comb-teeth fringe between `open_cav` and `tu >= 0.44` rerebrace in `r2_5_open_armet.png`!
        elif 0.155 < ax < 0.252 and py > sp_y - 0.065 and (ua_z - 0.145) < pz < (ua_z + 0.035):
            open_cav.add(i)
        elif min((pt.co - la_l).length, (pt.co - la_r).length) < 0.088 and py < la_y + 0.018:
            open_cav.add(i)
        elif (pel_z - 0.185) < pz < (pel_z - 0.020) and ax < 0.072:
            open_cav.add(i)
        elif abs(pz - ca_z) < 0.095:
            open_cav.add(i)
        # Do NOT mark the rear sabaton heel cup (`pz < ft_z + 0.055`) as `open_cav` — `LegPlateSabatons` encloses the
        # entire heel cup, so leaving it out of `open_cav` lets `bvh_l` tuck chainmail `-10 mm` inside the steel heel
        # cup (`0` speckled cratered chainmail erupting out of rear sabaton heels in `r2_4_back.png`!)
        elif (ft_z + 0.055) < pz < (ft_z + 0.105) and py > ft_y - 0.008:
            open_cav.add(i)

    for kb_d in dbl.data.shape_keys.key_blocks:
        bn = kb_d.name
        if bn.startswith('rbf_'):
            continue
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
                        # Explicit rear under-pauldron armpit `+Y >= body_y + 0.0095` guard (`r2_4_back.png` bare skin!)
                        if float(pb0.y) > sp_y + 0.015 and 0.165 < ax_b < 0.295 and (ua_z - 0.150) < zb < (ua_z + 0.040):
                            hb_ra = bvh_b.ray_cast(Vector((float(p.x), 0.58, float(p.z))), Vector((0.0, -1.0, 0.0)), 0.72)[0]
                            if hb_ra is not None and float(p.y) < float(hb_ra.y) + 0.0095:
                                p.y = float(hb_ra.y) + 0.0095
                kb_d.data[i].co = p
                if bn == 'Basis':
                    dbl.data.vertices[i].co = p.copy()
                continue
            hit_steel = False

            # 1) True arm & wrist vertices ONLY (`ax_b > 0.192`, `tu0 > 0.04`, `rv0.length < 0.112` -> covers upper bicep
            #    slits right under the rerebrace edge without EVER grabbing F100 lateral ribcage!)
            is_arm_v = False
            if ax_b > 0.192 and zb > pel_z + 0.08:
                sd = 'l' if float(pb0.x) >= sp_x else 'r'
                ua_a, la_a, ha_a = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax_u, ax_f = la_a - ua_a, ha_a - la_a
                tu0 = float((pb0 - ua_a).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
                ca0 = (ua_a + ax_u * min(max(tu0, 0.0), 1.0)) if tu0 <= 1.0 else (la_a + ax_f * min(max(float((pb0 - la_a).dot(ax_f) / max(float(ax_f.length_squared), 1e-6)), 0.0), 1.0))
                if tu0 > 0.04 and (pb0 - ca0).length < 0.112:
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
                            # Smoothly blend bare-arm floor -> steel-always-wins over `tu in [0.34 .. 0.46]` so the
                            # chainmail sleeve glides cleanly inside the rerebrace top rim (`0` horizontal comb teeth!)
                            r_steel_lim = max(0.014, r_best - 0.0068)
                            r_skin_a = None
                            if bvh_b is not None:
                                hb_a = bvh_b.ray_cast(ca + rd * 0.145, -rd, 0.135)[0]
                                if hb_a is not None and abs(float(hb_a.x) - sp_x) > 0.175:
                                    r_skin_a = float((hb_a - ca).dot(rd)) + 0.0072
                            t_st = min(max((tu - 0.34) / 0.12, 0.0), 1.0)
                            w_st = t_st * t_st * (3.0 - 2.0 * t_st)
                            if r_skin_a is not None:
                                r_lim = r_steel_lim * w_st + max(r_steel_lim, r_skin_a) * (1.0 - w_st)
                            else:
                                r_lim = r_steel_lim
                            if rv.length > r_lim:
                                p = ca + rd * r_lim
                            elif r_skin_a is not None and tu < 0.44 and rv.length < r_skin_a:
                                p = ca + rd * min(r_skin_a, r_lim)
                    for bvh_a in (bvh_ta, bvh_g):
                        if bvh_a is None:
                            continue
                        loc, nrm, _, d = bvh_a.find_nearest(p[:])
                        if loc is not None and nrm is not None and d < 0.022 and float((p - loc).dot(nrm)) > -0.0062:
                            cand_a = loc - nrm * 0.0065
                            if (cand_a - p).length < 0.022:
                                if tu < 0.44 and bvh_b is not None:
                                    lb_ck, nb_ck, _, db_ck = bvh_b.find_nearest(cand_a[:])
                                    if lb_ck is not None and nb_ck is not None and db_ck < 0.025 and float((cand_a - lb_ck).dot(nb_ck)) < 0.0065:
                                        cand_a = lb_ck + nb_ck.normalized() * 0.0068
                                p = cand_a
                                hit_steel = True

            # 2) Legs (`z < pel_z - 0.02`): radial-only tuck STRICTLY where LegPlate covers the leg (0 open knee/ankle collapse!)
            if (not is_arm_v) and zb < pel_z - 0.02 and bvh_l is not None:
                sd = 'l' if float(pb0.x) >= sp_x else 'r'
                ctr = pk._leg_axis_point(float(p.z), jpos, sd) if float(p.z) >= ft_z else Vector((float(jpos[f'foot_{sd}'].x), float(jpos[f'foot_{sd}'].y), float(p.z)))
                rad = Vector((float(p.x) - float(ctr.x), float(p.y) - float(ctr.y), 0.0))
                if rad.length > 0.015:
                    rd = rad.normalized()
                    r_max = 0.24 if (zb < ca_z - 0.04 or rd.x * (float(ctr.x) - sp_x) >= -0.15) else min(0.115, max(0.06, abs(float(ctr.x) - sp_x) - 0.004))
                    hl = bvh_l.ray_cast(ctr + rd * r_max, -rd, r_max - 0.010)[0]
                    if hl is not None and ((float(hl.x) >= sp_x) == (sd == 'l')):
                        hit_steel = True
                        tuck_leg = 0.0170 if ((ft_z + 0.04) <= zb <= (ca_z - 0.02)) else (0.0110 if ((ca_z + 0.025) < zb < (pel_z - 0.02) and float(pb0.y) < sp_y + 0.032) else 0.0085)
                        r_lim = max(0.015, float((hl - ctr).dot(rd)) - tuck_leg)
                        # Never tuck ANY thigh/knee/shin hose inside bare leg skin (`+6.2 mm` thigh / `+4.6 mm` shin floor ->
                        # ZERO bare thigh/groin/shin skin in `DeepSquat`, `Rest`, OR `M100-F100`!)
                        if zb < pel_z + 0.02 and bvh_b is not None:
                            hb_sh = bvh_b.ray_cast(ctr + rd * 0.24, -rd, 0.23)[0]
                            if hb_sh is not None and ((float(hb_sh.x) >= sp_x) == (sd == 'l')):
                                leg_flr = 0.0046 if zb < ca_z - 0.02 else 0.0062
                                r_lim = max(r_lim, float((hb_sh - ctr).dot(rd)) + leg_flr)
                        if rad.length > r_lim:
                            p.x, p.y = float(ctr.x) + rd.x * r_lim, float(ctr.y) + rd.y * r_lim

            # 2b) Tuck lower doublet skirt (`zb < pel_z + 0.048`) strictly `-6.5 mm` behind `bvh_tt` front/side steel tassets
            #     across `Basis` AND all 8 corner builds (`0` black doublet bleed through `M100-F000`/`150°` steel tassets!)
            if (not is_arm_v) and (pel_z - 0.22) <= zb < (pel_z + 0.048) and bvh_tt is not None:
                rad_ts = Vector((float(p.x) - sp_x, float(p.y) - sp_y, 0.0))
                if rad_ts.length > 0.04:
                    rd_ts = rad_ts.normalized()
                    c_zts = Vector((sp_x, sp_y, float(p.z)))
                    hts = bvh_tt.ray_cast(c_zts + rd_ts * 0.52, -rd_ts, 0.49)[0]
                    if hts is not None:
                        r_ts = float((hts - c_zts).dot(rd_ts))
                        if r_ts > 0.055 and rad_ts.length > r_ts - 0.0065:
                            r_cl = max(0.040, r_ts - 0.0065)
                            p.x, p.y = sp_x + float(rd_ts.x) * r_cl, sp_y + float(rd_ts.y) * r_cl
                            hit_steel = True
            # 3) Torso/gorget/armscye under breastplate/backplate (`not is_arm_v, zb >= pel_z - 0.02`):
            #    Check BOTH radial raycast `ht_out` AND front `-Y` raycast against `bvh_tt`: wherever steel breastplate/
            #    gorget/backplate covers `p`, ALWAYS clamp `-8.5 mm` behind steel (`0` breastplate/gorget punctures!)
            ax_pre, nk_z_f = abs(float(p.x) - sp_x), float(jpos['neck_01'].z)
            is_lat_w = ('F100' in bn or 'F050' in bn) and (not is_arm_v) and (pel_z - 0.03) <= zb <= (pel_z + 0.36) and ax_pre > 0.145
            is_trap = zb >= (ua_z + 0.025) and float(p.y) >= (sp_y - 0.065) and 0.045 < ax_pre < 0.235
            is_open_ax = False
            if (not is_arm_v) and zb >= pel_z - 0.02 and bvh_tt is not None:
                rad_t = Vector((float(p.x) - sp_x, float(p.y) - sp_y, 0.0))
                cov_ray = False
                if rad_t.length > 0.04:
                    rd_t = rad_t.normalized()
                    c_zt = Vector((sp_x, sp_y, float(p.z)))
                    ht_out = bvh_tt.ray_cast(c_zt + rd_t * 0.52, -rd_t, 0.49)[0]
                    if ht_out is not None:
                        r_steel = float((ht_out - c_zt).dot(rd_t))
                        if r_steel > 0.055:
                            cov_ray = True
                            hit_steel = True
                            r_lim_t = max(0.040, r_steel - 0.0088)
                            if rad_t.length > r_lim_t:
                                p.x = sp_x + float(rd_t.x) * r_lim_t
                                p.y = sp_y + float(rd_t.y) * r_lim_t
                # Direct front `-Y` breastplate/gorget guard so angled pectoral/shoulder straps NEVER leak chainmail!
                if float(p.y) < sp_y + 0.035 and ax_pre < 0.245 and zb < nk_z_f + 0.02:
                    hf_tt = bvh_tt.ray_cast(Vector((float(p.x), -0.58, float(p.z))), Vector((0.0, 1.0, 0.0)), 0.72)[0]
                    if hf_tt is not None and float(hf_tt.y) < sp_y + 0.035:
                        cov_ray = True
                        hit_steel = True
                        if float(p.y) < float(hf_tt.y) + 0.0095:
                            p.y = float(hf_tt.y) + 0.0095
                if (not cov_ray) and (0.135 < ax_pre < 0.245) and ((ua_z - 0.125) < zb < (ua_z + 0.035)):
                    is_open_ax = True
            # Universal bare-skin floor: keep ALL exposed cavities (inner elbow, rear knee, exposed trapezius/collarbone
            # outside front gorget, and wrist cuff gap) strictly `>= +4.2..7.2 mm` outside bare skin -> `0` bare-skin slits!
            is_inner_elb = is_arm_v and (
                ((p - la_l).length < 0.095 and float(p.y) < float(la_l.y) + 0.018)
                or ((p - la_r).length < 0.095 and float(p.y) < float(la_r.y) + 0.018)
            )
            is_rear_kn = (not is_arm_v) and abs(zb - ca_z) < 0.092 and float(pb0.y) > ca_y - 0.015
            # Protect outer shoulder/trapezius seam (`zb >= ua_z - 0.015`, `0.135 < ax_pre < 0.245`) so exposed
            # pauldron-to-gorget joints ALWAYS stay covered in Rest & DeepSquat (`0` right-shoulder orange sliver!)
            is_trap_exp = (not is_arm_v) and (
                (zb >= (ua_z + 0.015) and (0.068 < ax_pre < 0.245 or float(pb0.y) > sp_y - 0.015))
                or (zb >= (ua_z - 0.045) and 0.135 < ax_pre < 0.245)
            )
            # Restrict wrist-gap skin floor strictly to the distal wrist seam (`ax_b > 0.515`), NEVER across mid-forearm
            # (`ax_b > 0.36`, which overrode `hit_steel` and pushed grey chainmail smudges out through `M100-F100` vambraces!)
            is_wr_gap = is_arm_v and ax_b > 0.515
            if bvh_b is not None and ((not hit_steel) or is_rear_kn or is_trap_exp or is_wr_gap):
                lb_u, nb_u, _, db_u = bvh_b.find_nearest(p[:])
                is_elb, is_hwr = is_arm_v and min((p - la_l).length, (p - la_r).length) < 0.095, is_arm_v and ('F100' in bn or 'F050' in bn) and ax_b > 0.515
                is_thigh = (not is_arm_v) and (ca_z + 0.04) < zb < (pel_z - 0.02)
                fl_u = 0.0135 if is_hwr else (0.0046 if is_open_ax else (0.0085 if is_thigh else (0.0062 if is_rear_kn else (0.0095 if is_trap_exp else (0.0050 if is_wr_gap else (0.0072 if (is_elb or is_inner_elb) else (0.0105 if is_lat_w else 0.0056)))))))
                if lb_u is not None and nb_u is not None and db_u < (0.060 if is_hwr else 0.045):
                    sd_u = float((p - lb_u).dot(nb_u))
                    if sd_u < fl_u:
                        p = p + nb_u * min(fl_u - sd_u, 0.026)
            kb_d.data[i].co = p
            if bn == 'Basis':
                dbl.data.vertices[i].co = p.copy()
                if hit_steel and is_arm_v and ax_b > 0.390: steel_cov.add(i)
                if hit_steel and (not is_arm_v) and (ca_z + 0.045) <= zb <= (pel_z - 0.025) and float(pb0.y) < sp_y + 0.025: th_steel_cov.add(i)
    # Lock covered chest ONLY to TorsoPlate TRUNK bones (`spine_*`/`pelvis` — NEVER arm/forearm bones -> 0 diagonal hip-to-wrist spikes!),
    # steel-covered anterior thigh to `LegPlateSabatons` thigh/pelvis bones, & shins to `calf`, then smooth 8x across boundaries!
    _vg = lambda nm: dbl.vertex_groups.get(nm) or dbl.vertex_groups.new(name=nm)
    ua_x_d, ua_z_d = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x)), float(jpos['upperarm_l'].z)
    trunk_bones = {'pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05'}
    tp_vgn = {vg.index: vg.name for vg in tp.vertex_groups} if tp is not None else {}
    tp_trunk_ids = [
        v.index for v in tp.data.vertices
        if any(tp_vgn.get(g.group, '') in trunk_bones and g.weight > 0.5 for g in v.groups)
    ] if tp is not None else []
    tp_pts_w = np.array([tp.data.vertices[vi].co[:] for vi in tp_trunk_ids], dtype=np.float64) if tp_trunk_ids else np.zeros((0, 3))
    lg_pts_w = np.array([v.co[:] for v in lg.data.vertices], dtype=np.float64) if lg is not None else np.zeros((0, 3))
    lg_vgn = {vg.index: vg.name for vg in lg.vertex_groups} if lg is not None else {}
    for i, pt in enumerate(b_dk.data):
        if i in open_cav: continue
        pz_w, py_w, ax_w = float(pt.co.z), float(pt.co.y), abs(float(pt.co.x) - sp_x)
        if tp is not None and len(tp_pts_w) and (
            ((pel_z + 0.035) <= pz_w <= (ua_z_d - 0.045) and ax_w < ua_x_d - 0.025)
        ):
            vi_tp = tp_trunk_ids[int(np.argmin(np.sum((tp_pts_w - np.array(pt.co[:])) ** 2, axis=1)))]
            if (tws := [(tp_vgn[g.group], float(g.weight)) for g in tp.data.vertices[vi_tp].groups if g.weight > 1e-4 and tp_vgn.get(g.group, '') in trunk_bones]):
                tw_sum = sum(w for _, w in tws)
                for g in list(dbl.data.vertices[i].groups): dbl.vertex_groups[g.group].remove([i])
                for bnm_t, wv_t in tws: _vg(bnm_t).add([i], wv_t / tw_sum, 'REPLACE')
        elif lg is not None and len(lg_pts_w) and (
            ((ca_z + 0.045) <= pz_w <= (pel_z - 0.085) and py_w < sp_y + 0.028 and 0.075 < ax_w < 0.24)
        ):
            sd_th = 'l' if float(pt.co.x) >= sp_x else 'r'
            for g in list(dbl.data.vertices[i].groups): dbl.vertex_groups[g.group].remove([i])
            _vg(f'thigh_{sd_th}').add([i], 1.0, 'REPLACE')
        elif (ft_z + 0.045) <= pz_w <= (ca_z - 0.025) and (py_w < ca_y + 0.012 or pz_w <= ca_z - 0.075):
            sd_sh = 'l' if float(pt.co.x) >= sp_x else 'r'
            for g in list(dbl.data.vertices[i].groups): dbl.vertex_groups[g.group].remove([i])
            _vg(f'calf_{sd_sh}').add([i], 1.0, 'REPLACE')
    # Hard safety sanitize + 8-pass topological weight smoothing across ALL continuous doublet boundaries so ZERO
    # sharp 0->1.0 skin transitions or stray arm-on-trunk weights ever survive into `Anim_OverheadReach`/`Anim_DeepSquat`!
    arm_bad_i = {vg.index for vg in dbl.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'clavicle'))}
    trunk_bad_i = {vg.index for vg in dbl.vertex_groups if vg.name.lower().startswith(('spine', 'pelvis', 'thigh'))}
    adj_d2: list[list[int]] = [[] for _ in range(n_v)]
    for e_d2 in dbl.data.edges:
        adj_d2[e_d2.vertices[0]].append(e_d2.vertices[1]); adj_d2[e_d2.vertices[1]].append(e_d2.vertices[0])
    vgn_d2 = {vg.index: vg.name for vg in dbl.vertex_groups}
    cw_d2: list[dict[int, float]] = []
    for vi_c, v_c in enumerate(dbl.data.vertices):
        pt_c = b_dk.data[vi_c].co
        ax_c, pz_c = abs(float(pt_c.x) - sp_x), float(pt_c.z)
        in_ax_f = ax_c < ua_x_d + 0.145 and pz_c < ua_z_d + 0.10
        row_d: dict[int, float] = {}
        for g in v_c.groups:
            if g.weight <= 1e-5: continue
            gi = g.group
            bn = vgn_d2.get(gi, '')
            if in_ax_f and bn.startswith('upperarm_twist_'):
                gi = _vg(f'upperarm_{bn[-1]}').index
            row_d[gi] = row_d.get(gi, 0.0) + float(g.weight)
        tw_d0 = sum(row_d.values())
        cw_d2.append({gi: w / tw_d0 for gi, w in row_d.items()} if tw_d0 > 1e-5 else {_vg('spine_03').index: 1.0})
    for vi_c in range(n_v):
        pt_c = b_dk.data[vi_c].co
        ax_c, pz_c = abs(float(pt_c.x) - sp_x), float(pt_c.z)
        # Keep `b_posed`'s OWN clean anatomical shoulder/axilla weights above `ua_z - 0.13`! Only zero stray arm bleed
        # strictly below the ribcage armpit (`ua_z - 0.13`) and stray trunk bleed distally past mid-deltoid (`ua_x + 0.10`)!
        if ax_c < ua_x_d + 0.015 and pz_c < ua_z_d - 0.130:
            kept_c = {gi: w for gi, w in cw_d2[vi_c].items() if gi not in arm_bad_i}
            tw_c = sum(kept_c.values())
            cw_d2[vi_c] = ({gi: w / tw_c for gi, w in kept_c.items()} if tw_c > 1e-5 else {_vg('pelvis' if pz_c < pel_z + 0.12 else 'spine_03').index: 1.0})
        elif ax_c > ua_x_d + 0.105 and pz_c > pel_z + 0.06:
            kept_c = {gi: w for gi, w in cw_d2[vi_c].items() if gi not in trunk_bad_i}
            tw_c = sum(kept_c.values())
            if tw_c > 1e-5:
                cw_d2[vi_c] = {gi: w / tw_c for gi, w in kept_c.items()}
    bdy_d2 = set()
    e_face_cnt: dict[tuple[int, int], int] = {}
    for poly_d in dbl.data.polygons:
        vs_p = poly_d.vertices
        nv_p = len(vs_p)
        for ki_p in range(nv_p):
            ek = (min(vs_p[ki_p], vs_p[(ki_p + 1) % nv_p]), max(vs_p[ki_p], vs_p[(ki_p + 1) % nv_p]))
            e_face_cnt[ek] = e_face_cnt.get(ek, 0) + 1
    for (ea_b, eb_b), cnt_b in e_face_cnt.items():
        if cnt_b < 2:
            bdy_d2.add(ea_b); bdy_d2.add(eb_b)
    # Gentle 4-pass seam transition ONLY on upper-body & open knee voiders (NEVER blur covered front thigh/shin hose
    # back into 50/50 knee blend — keeps `DeepSquat` hose 100% locked behind rigid steel cuisse & upper greave!)
    rigid_leg_v = {
        vi_c for vi_c in range(n_v)
        if vi_c not in open_cav
        and float(b_dk.data[vi_c].co.y) < sp_y + 0.024
        and (
            ((ca_z + 0.045) <= float(b_dk.data[vi_c].co.z) <= (pel_z - 0.085) and abs(float(b_dk.data[vi_c].co.x) - sp_x) > 0.075)
            or ((ft_z + 0.045) <= float(b_dk.data[vi_c].co.z) <= (ca_z - 0.025))
        )
    }
    for _ in range(4):
        nx_d2 = []
        for vi_c in range(n_v):
            nbs = adj_d2[vi_c]
            if not nbs or vi_c in rigid_leg_v:
                nx_d2.append(cw_d2[vi_c]); continue
            acc = {gi: w * 0.55 for gi, w in cw_d2[vi_c].items()}
            inv = 0.45 / float(len(nbs))
            for nb in nbs:
                for gi, w in cw_d2[nb].items(): acc[gi] = acc.get(gi, 0.0) + w * inv
            t6 = sorted(acc.items(), key=lambda kv: -kv[1])[:6]; tw6 = sum(w for _, w in t6)
            nx_d2.append({gi: w / tw6 for gi, w in t6} if tw6 > 1e-5 else cw_d2[vi_c])
        cw_d2 = nx_d2
    for vi_c, v_c in enumerate(dbl.data.vertices):
        for g in list(v_c.groups): dbl.vertex_groups[g.group].remove([vi_c])
        for gi, w in cw_d2[vi_c].items():
            if w > 1e-4: dbl.vertex_groups[gi].add([vi_c], w, 'REPLACE')
    # Separate `< 2.2 mm` rest-edge slivers gently
    for _ in range(4):
        for e_s in dbl.data.edges:
            a_s, b_s = e_s.vertices[0], e_s.vertices[1]
            pa_s, pb_s = b_dk.data[a_s].co, b_dk.data[b_s].co
            if float(pa_s.z) > ua_z_d - 0.035 and (a_s in bdy_d2 or b_s in bdy_d2):
                continue
            dv_s = pb_s - pa_s
            ln_s = float(dv_s.length)
            if 1e-6 < ln_s < 0.0022:
                push_s = dv_s.normalized() * (0.5 * (0.0024 - ln_s))
                for kb_s in dbl.data.shape_keys.key_blocks:
                    if not kb_s.name.startswith('rbf_'):
                        kb_s.data[a_s].co -= push_s
                        kb_s.data[b_s].co += push_s
                dbl.data.vertices[a_s].co = b_dk.data[a_s].co.copy()
                dbl.data.vertices[b_s].co = b_dk.data[b_s].co.copy()

    # Build Basis steel BVHs (`bvh_tt0`, `bvh_lg0`) so NO collarbone/pose-clearance pass EVER shoves chainmail back
    # OUT through solid steel breastplate, gorget, cuisse, or greave!
    kb_t0 = tp.data.shape_keys.key_blocks.get('Basis') if (tp and tp.data.shape_keys) else None
    kb_l0 = lg.data.shape_keys.key_blocks.get('Basis') if (lg and lg.data.shape_keys) else None
    bvh_tt0 = BVHTree.FromPolygons([pt.co[:] for pt in kb_t0.data], tp_tor_tr, all_triangles=True) if (kb_t0 and tp_tor_tr) else None
    bvh_lg0 = BVHTree.FromPolygons([pt.co[:] for pt in kb_l0.data], lg_tr, all_triangles=True) if (kb_l0 and lg_tr) else None

    def _is_covered_by_torso_steel(pt_q: Vector) -> bool:
        if bvh_tt0 is None:
            return False
        ax_q = abs(float(pt_q.x) - sp_x)
        if ax_q > 0.255 or float(pt_q.z) > nk_z + 0.025:
            return False
        if float(pt_q.y) < sp_y + 0.045:
            hf = bvh_tt0.ray_cast(Vector((float(pt_q.x), -0.58, float(pt_q.z))), Vector((0.0, 1.0, 0.0)), 0.72)[0]
            if hf is not None and float(hf.y) < sp_y + 0.045:
                return True
        rad_q = Vector((float(pt_q.x) - sp_x, float(pt_q.y) - sp_y, 0.0))
        if rad_q.length > 0.04:
            rd_q = rad_q.normalized()
            c_q = Vector((sp_x, sp_y, float(pt_q.z)))
            ht_q = bvh_tt0.ray_cast(c_q + rd_q * 0.52, -rd_q, 0.49)[0]
            if ht_q is not None and float((ht_q - c_q).dot(rd_q)) > 0.055:
                return True
        return False

    # Enforce bare-skin floor on heavy-build (`F050`/`F100`) lateral flanks & upper breastplate side seams against
    # THAT build's actual morphed `TorsoPlate` (`kb_tf`, NOT Basis `bvh_tt0` -> `0` bare flank skin on `M100-F100`!)
    if b_master is not None and b_tris and b_mw is not None:
        for bnm_fl in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
            kb_df = dbl.data.shape_keys.key_blocks.get(bnm_fl)
            kb_bf = b_master.data.shape_keys.key_blocks.get(bnm_fl) if b_master.data.shape_keys else None
            kb_tf = tp.data.shape_keys.key_blocks.get(bnm_fl) if (tp and tp.data.shape_keys) else None
            if kb_df is None or kb_bf is None:
                continue
            bvh_bf = BVHTree.FromPolygons([(b_mw @ pt.co)[:] for pt in kb_bf.data], b_tris, all_triangles=True)
            bvh_tf = BVHTree.FromPolygons([pt.co[:] for pt in kb_tf.data], tp_tor_tr, all_triangles=True) if (kb_tf and tp_tor_tr) else None
            for vi_f in range(n_v):
                p0_f = b_dk.data[vi_f].co
                if (pel_z - 0.03) < float(p0_f.z) < (ua_z_d + 0.025) and abs(float(p0_f.x) - sp_x) > 0.130:
                    pf = kb_df.data[vi_f].co
                    cov_f = False
                    if bvh_tf is not None:
                        rad_f = Vector((float(pf.x) - sp_x, float(pf.y) - sp_y, 0.0))
                        if rad_f.length > 0.04:
                            rd_f = rad_f.normalized()
                            c_zf = Vector((sp_x, sp_y, float(pf.z)))
                            ht_f = bvh_tf.ray_cast(c_zf + rd_f * 0.56, -rd_f, 0.52)[0]
                            if ht_f is not None and float((ht_f - c_zf).dot(rd_f)) > rad_f.length + 0.0120:
                                cov_f = True
                    if not cov_f:
                        lf, nf, _, df = bvh_bf.find_nearest(pf[:])
                        if lf is not None and nf is not None and df < 0.068:
                            sd_f = float((pf - lf).dot(nf))
                            if sd_f < 0.0105:
                                kb_df.data[vi_f].co = pf + nf * min(0.0115 - sd_f, 0.036)
        # Keep collarbone/gorget chainmail STRICTLY recessed inside the steel gorget (ZERO `+12 mm` outward pushes above
        # `ua_z_d + 0.015`, which previously shoved bumpy chainmail blobs up over both collarbone edges of the gorget!)
        pass

    # Preserve `build_p01_arming_doublet_and_mail`'s clean Tikhonov-damped `rbf_arm_overhead_150` + smooth armpit
    # fairing, and run strictly damped post-tuck verification (`0` raw `np.linalg.solve` spikes & `0` gorget blobs!)
    rig_d = rig or (dbl.parent if (dbl.parent is not None and dbl.parent.type == 'ARMATURE') else next((m.object for m in dbl.modifiers if m.type == 'ARMATURE' and m.object), None))
    if b_master is not None:
        transfer_body_rbf_morphs(dbl, b_master, prefixes=('rbf_arm_', 'rbf_knee_squat_'), scale=0.85, smooth_rings=6, max_dist_m=0.052)
        if rig_d is not None:
            import ue5_cloth_rbf as cr_d
            import ue5_single_wall as sw_d
            _eye3_p = np.eye(3, dtype=np.float64)
            id_pd = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig_d.pose.bones}
            # (1b) Anim_DeepSquat (TRUE UE5 LBS!): solve `rbf_knee_squat_l/r` on groin, inner thighs, knees, inner elbows,
            #      and unplated anterior armpits (`0.000 mm` Rest bloat & ZERO breastplate bleed!) so DeepSquat has 0 bare skin!
            anim_sq = cr_d.ANIMS_V2 / 'Anim_DeepSquat.fbx'
            if anim_sq.is_file():
                pose_sq = cr_d._load_pose_bone_basis(anim_sq, rig_d, frame=10)
                cr_d._apply_interpolated_pose(rig_d, id_pd, pose_sq, 1.0)
                # Activate `rbf_knee_squat_l/r = 1.0` on `b_master`, `tp` (lifted tassets + pitched rear fauld), AND
                # `lg` (forward-lifted rigid steel poleyns!) so `dbl` tucks against exact FINAL posed steel!
                for _sq_o in (b_master, tp, lg):
                    if _sq_o is not None and _sq_o.data.shape_keys is not None:
                        for kb_b in _sq_o.data.shape_keys.key_blocks:
                            kb_b.value = 1.0 if kb_b.name in ('rbf_knee_squat_l', 'rbf_knee_squat_r') else 0.0
                bpy.context.view_layer.update()
                b_sqd = sw_d.evaluate_posed_mesh_copy(b_master, rig_d, '_tmp_bsq_dbl')
                b_sqd.data.calc_loop_triangles()
                bvh_bsq = BVHTree.FromPolygons([v.co[:] for v in b_sqd.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_sqd.data.loop_triangles], all_triangles=True)
                lg_sqd = sw_d.evaluate_posed_mesh_copy(lg, rig_d, '_tmp_lgsq_dbl') if lg is not None else None
                tp_sqd = sw_d.evaluate_posed_mesh_copy(tp, rig_d, '_tmp_tpsq_dbl') if tp is not None else None
                mw_rgq = rig_d.matrix_world
                pel_wq = mw_rgq @ rig_d.pose.bones['pelvis'].head
                sp3_wq = mw_rgq @ rig_d.pose.bones['spine_03'].head
                nk_wq = mw_rgq @ rig_d.pose.bones['neck_01'].head
                th_lw, ca_lw, ft_lw = (mw_rgq @ rig_d.pose.bones[k].head for k in ('thigh_l', 'calf_l', 'foot_l'))
                th_rw, ca_rw, ft_rw = (mw_rgq @ rig_d.pose.bones[k].head for k in ('thigh_r', 'calf_r', 'foot_r'))
                ua_lw, la_lw, ha_lw = (mw_rgq @ rig_d.pose.bones[k].head for k in ('upperarm_l', 'lowerarm_l', 'hand_l'))
                ua_rw, la_rw, ha_rw = (mw_rgq @ rig_d.pose.bones[k].head for k in ('upperarm_r', 'lowerarm_r', 'hand_r'))

                def _seg_pt(pt_v: Vector, a_v: Vector, b_v: Vector) -> Vector:
                    ab = b_v - a_v
                    return a_v + ab * min(max(float((pt_v - a_v).dot(ab) / max(float(ab.length_squared), 1e-6)), 0.0), 1.0)

                # Build STRICTLY OUTWARD-FACING posed steel BVHs (`bvh_lgsq`, `bvh_tpsq`) so inner double-wall backfaces
                # NEVER invert `sd` and shove chainmail OUTWARD through steel knees, greaves, shoulders, or tassets!
                bvh_lgsq = None
                if lg_sqd is not None:
                    lg_sqd.data.calc_loop_triangles()
                    lg_out_sq = []
                    for lt in lg_sqd.data.loop_triangles:
                        poly = lg_sqd.data.polygons[lt.polygon_index]
                        fc = poly.center
                        is_lq = float(fc.x) >= float(pel_wq.x)
                        p_th, p_ca, p_ft = (th_lw, ca_lw, ft_lw) if is_lq else (th_rw, ca_rw, ft_rw)
                        c_th, c_ca = _seg_pt(fc, p_th, p_ca), _seg_pt(fc, p_ca, p_ft)
                        c_ax = c_th if (fc - c_th).length <= (fc - c_ca).length else c_ca
                        od = fc - c_ax
                        if od.length > 1e-4 and float(poly.normal.dot(od.normalized())) > 0.08:
                            lg_out_sq.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
                    if lg_out_sq:
                        bvh_lgsq = BVHTree.FromPolygons([v.co[:] for v in lg_sqd.data.vertices], lg_out_sq, all_triangles=True)
                bvh_tpsq = None
                if tp_sqd is not None:
                    tp_sqd.data.calc_loop_triangles()
                    tp_out_sq = []
                    for lt in tp_sqd.data.loop_triangles:
                        poly = tp_sqd.data.polygons[lt.polygon_index]
                        fc = poly.center
                        c_tr = _seg_pt(fc, pel_wq, nk_wq)
                        c_al1, c_al2 = _seg_pt(fc, ua_lw, la_lw), _seg_pt(fc, la_lw, ha_lw)
                        c_ar1, c_ar2 = _seg_pt(fc, ua_rw, la_rw), _seg_pt(fc, la_rw, ha_rw)
                        c_best = min((c_tr, c_al1, c_al2, c_ar1, c_ar2), key=lambda cv: (fc - cv).length)
                        od = fc - c_best
                        if od.length > 1e-4 and float(poly.normal.dot(od.normalized())) > 0.08:
                            tp_out_sq.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
                    if tp_out_sq:
                        bvh_tpsq = BVHTree.FromPolygons([v.co[:] for v in tp_sqd.data.vertices], tp_out_sq, all_triangles=True)
                rest_sq = np.array([pt.co[:] for pt in b_dk.data], dtype=np.float64)
                kb_sql = dbl.data.shape_keys.key_blocks.get('rbf_knee_squat_l') or dbl.shape_key_add(name='rbf_knee_squat_l', from_mix=False)
                kb_sqr = dbl.data.shape_keys.key_blocks.get('rbf_knee_squat_r') or dbl.shape_key_add(name='rbf_knee_squat_r', from_mix=False)
                db_sq = (np.array([pt.co[:] for pt in kb_sql.data], dtype=np.float64) - rest_sq) + (np.array([pt.co[:] for pt in kb_sqr.data], dtype=np.float64) - rest_sq)
                p_sq0, a_sq = cr_d._compute_lbs_world_and_jacobian(dbl, rig_d, rest_sq)
                a_inv_sq = np.array([np.linalg.solve(a_sq[i].T @ a_sq[i] + 0.09 * _eye3_p, a_sq[i].T) for i in range(n_v)])
                for _ in range(5):
                    p_sq = np.einsum('nij,nj->ni', a_sq, db_sq) + p_sq0
                    push_sq = np.zeros((n_v, 3), dtype=np.float64)
                    for vi_q in range(n_v):
                        p0_q = Vector(rest_sq[vi_q].tolist())
                        ax_q, pz_q, py_q = abs(float(p0_q.x) - sp_x), float(p0_q.z), float(p0_q.y)
                        is_groin = (pel_z - 0.24) < pz_q < (pel_z + 0.08) and ax_q < 0.145
                        is_rear_knee = abs(pz_q - ca_z) < 0.135 and py_q > ca_y - 0.015
                        is_sh_sq = (0.130 < ax_q < 0.255) and (ua_z_d - 0.140) < pz_q < (ua_z_d + 0.055)
                        is_arm_sq = ax_q > 0.135 and (ua_z_d - 0.55) < pz_q < (ua_z_d + 0.045) and not _is_covered_by_torso_steel(p0_q)
                        if not (is_groin or is_rear_knee or is_sh_sq or is_arm_sq):
                            continue
                        pc_q = Vector(p_sq[vi_q].tolist())
                        lb_q, nb_q, _, db_q = bvh_bsq.find_nearest(pc_q[:])
                        if lb_q is not None and nb_q is not None and db_q < 0.120:
                            sd_q = float((pc_q - lb_q).dot(nb_q))
                            req_sq = 0.0135 if is_groin else (0.0085 if is_sh_sq else (0.0055 if is_rear_knee else 0.0080))
                            if sd_q < req_sq:
                                step_n = nb_q.normalized() * min(req_sq + 0.0015 - sd_q, 0.036)
                                if (is_sh_sq or is_arm_sq) and bvh_tpsq is not None:
                                    # NEVER push chainmail outside posed pauldrons/rerebraces/breastplate across ANY `ax_q`!
                                    lt_q, nt_q, _, dt_q = bvh_tpsq.find_nearest((pc_q + step_n)[:])
                                    if lt_q is not None and nt_q is not None and dt_q < 0.024 and float(((pc_q + step_n) - lt_q).dot(nt_q)) > -0.0035:
                                        continue
                                push_sq[vi_q] = np.array(step_n[:], dtype=np.float64)
                    if not np.any(np.abs(push_sq) > 1e-5):
                        break
                    for _ in range(5):
                        nx_sq = push_sq.copy()
                        for vi_q in range(n_v):
                            if adj_d2[vi_q]:
                                ax_qm = abs(float(rest_sq[vi_q, 0]) - sp_x)
                                if ax_qm < 0.135 and _is_covered_by_torso_steel(Vector(rest_sq[vi_q].tolist())):
                                    continue
                                bl_q = 0.45 * push_sq[vi_q] + 0.55 * push_sq[adj_d2[vi_q]].mean(axis=0)
                                nx_sq[vi_q] = push_sq[vi_q] if float(np.dot(push_sq[vi_q], push_sq[vi_q])) > float(np.dot(bl_q, bl_q)) else bl_q
                        push_sq = nx_sq
                    for vi_q in range(n_v):
                        if float(np.dot(push_sq[vi_q], push_sq[vi_q])) > 1e-10:
                            d_bq = a_inv_sq[vi_q] @ push_sq[vi_q]
                            sn_q = float(np.linalg.norm(d_bq))
                            if sn_q > 0.042:
                                d_bq *= 0.042 / sn_q
                            db_sq[vi_q] += d_bq
                # Strictly steel-always-wins tuck (`4` passes) against outward-only posed `bvh_tpsq` & `bvh_lgsq` ONLY
                # where steel genuinely covers `dbl` (`dt_q < 0.020` / `dl_q < 0.022`), followed by a surgical bare-skin
                # floor strictly in UNPLATED exposed gaps (under-pauldron upper-deltoid gap & bent-knee under-poleyn gap)
                # -> ZERO bare shoulder/knee skin AND ZERO chainmail erupting over knees/shoulders/greaves in `r1_3_squat`!
                if bvh_tpsq is not None or bvh_lgsq is not None:
                    for _ in range(4):
                        p_sq = np.einsum('nij,nj->ni', a_sq, db_sq) + p_sq0
                        tuck_sq = np.zeros((n_v, 3), dtype=np.float64)
                        for vi_q in range(n_v):
                            pz_q = float(rest_sq[vi_q, 2])
                            py_q = float(rest_sq[vi_q, 1])
                            ax_q = abs(float(rest_sq[vi_q, 0]) - sp_x)
                            pc_q = Vector(p_sq[vi_q].tolist())
                            if bvh_tpsq is not None and (pel_z - 0.24) < pz_q < (nk_z - 0.025):
                                lt_q, nt_q, _, dt_q = bvh_tpsq.find_nearest(pc_q[:])
                                if lt_q is not None and nt_q is not None and dt_q < 0.022:
                                    sd_tq = float((pc_q - lt_q).dot(nt_q))
                                    if sd_tq > -0.0075:
                                        cand_t = pc_q - nt_q.normalized() * min(sd_tq + 0.0085, 0.032)
                                        # Only push below bare shoulder skin if steel covers that exact point within 12 mm!
                                        if ax_q > 0.155 and pz_q > ua_z_d - 0.14:
                                            lb_c, nb_c, _, db_c = bvh_bsq.find_nearest(cand_t[:])
                                            if lb_c is not None and nb_c is not None and db_c < 0.035 and float((cand_t - lb_c).dot(nb_c)) < 0.0040:
                                                # Check if steel is genuinely OUTSIDE bare skin at `lb_c`
                                                ls_b, ns_b, _, ds_b = bvh_tpsq.find_nearest(lb_c[:])
                                                if ls_b is None or ds_b > 0.016 or float((lb_c - ls_b).dot(ns_b)) > -0.0020:
                                                    cand_t = lb_c + nb_c.normalized() * 0.0055
                                        tuck_sq[vi_q] = np.array((cand_t - pc_q)[:], dtype=np.float64)
                                        continue
                            if bvh_lgsq is not None and (ft_z - 0.015) < pz_q < (pel_z - 0.020) and ax_q > 0.055:
                                if abs(pz_q - ca_z) < 0.095 and py_q > ca_y + 0.015:
                                    continue
                                ll_q, nl_q, _, dl_q = bvh_lgsq.find_nearest(pc_q[:])
                                if ll_q is not None and nl_q is not None and dl_q < 0.028:
                                    sd_lq = float((pc_q - ll_q).dot(nl_q))
                                    if sd_lq > -0.0085:
                                        cand_q = pc_q - nl_q.normalized() * min(sd_lq + 0.0095, 0.034)
                                        # At the bent knee (`abs(pz_q - ca_z) < 0.11`), keep chainmail >= +4.2 mm outside
                                        # bare knee skin ONLY if `bvh_lgsq` leaves an open gap directly in front of `lb_c`!
                                        if abs(pz_q - ca_z) < 0.115:
                                            lb_k, nb_k, _, db_k = bvh_bsq.find_nearest(cand_q[:])
                                            if lb_k is not None and nb_k is not None and db_k < 0.035 and float((cand_q - lb_k).dot(nb_k)) < 0.0042:
                                                ll_k, nl_k, _, dl_k = bvh_lgsq.find_nearest(lb_k[:])
                                                if ll_k is None or dl_k > 0.016 or float((lb_k - ll_k).dot(nl_k)) > -0.0025:
                                                    cand_q = lb_k + nb_k.normalized() * 0.0052
                                        tuck_sq[vi_q] = np.array((cand_q - pc_q)[:], dtype=np.float64)
                        if not np.any(np.abs(tuck_sq) > 1e-5):
                            break
                        for _ in range(3):
                            nx_lq = tuck_sq.copy()
                            for vi_q in range(n_v):
                                if adj_d2[vi_q]:
                                    nx_lq[vi_q] = 0.50 * tuck_sq[vi_q] + 0.50 * tuck_sq[adj_d2[vi_q]].mean(axis=0)
                            tuck_sq = nx_lq
                        for vi_q in range(n_v):
                            if float(np.dot(tuck_sq[vi_q], tuck_sq[vi_q])) > 1e-10:
                                d_lq = a_inv_sq[vi_q] @ tuck_sq[vi_q]
                                sn_l = float(np.linalg.norm(d_lq))
                                if sn_l > 0.034:
                                    d_lq *= 0.034 / sn_l
                                db_sq[vi_q] += d_lq
                # Final unplated-gap bare-skin seal in `Anim_DeepSquat` (upper-deltoid pauldron-to-rerebrace gap &
                # bent-knee under-poleyn gap ONLY where steel does NOT cover that bare skin vertex!)
                p_sq = np.einsum('nij,nj->ni', a_sq, db_sq) + p_sq0
                gap_sq = np.zeros((n_v, 3), dtype=np.float64)
                for vi_q in range(n_v):
                    pz_q, ax_q = float(rest_sq[vi_q, 2]), abs(float(rest_sq[vi_q, 0]) - sp_x)
                    is_sh_g = (0.145 < ax_q < 0.305) and (ua_z_d - 0.145) < pz_q < (ua_z_d + 0.055)
                    is_kn_g = abs(pz_q - ca_z) < 0.125 and ax_q > 0.055
                    if not (is_sh_g or is_kn_g):
                        continue
                    pc_q = Vector(p_sq[vi_q].tolist())
                    lb_g, nb_g, _, db_g = bvh_bsq.find_nearest(pc_q[:])
                    if lb_g is not None and nb_g is not None and db_g < 0.045:
                        sd_g = float((pc_q - lb_g).dot(nb_g))
                        if sd_g < 0.0065:
                            bvh_chk = bvh_tpsq if is_sh_g else bvh_lgsq
                            cov_g = False
                            if bvh_chk is not None:
                                ls_g, ns_g, _, ds_g = bvh_chk.find_nearest((lb_g + nb_g.normalized() * 0.006)[:])
                                if ls_g is not None and ns_g is not None and ds_g < 0.015 and float(((lb_g + nb_g.normalized() * 0.006) - ls_g).dot(ns_g)) < -0.0020:
                                    cov_g = True
                            if not cov_g:
                                gap_sq[vi_q] = np.array((nb_g.normalized() * min(0.0075 - sd_g, 0.026))[:], dtype=np.float64)
                if np.any(np.abs(gap_sq) > 1e-5):
                    for _ in range(3):
                        nx_gs = gap_sq.copy()
                        for vi_q in range(n_v):
                            if adj_d2[vi_q]:
                                bl_gs = 0.50 * gap_sq[vi_q] + 0.50 * gap_sq[adj_d2[vi_q]].mean(axis=0)
                                nx_gs[vi_q] = gap_sq[vi_q] if float(np.dot(gap_sq[vi_q], gap_sq[vi_q])) > float(np.dot(bl_gs, bl_gs)) else bl_gs
                        gap_sq = nx_gs
                    for vi_q in range(n_v):
                        if float(np.dot(gap_sq[vi_q], gap_sq[vi_q])) > 1e-10:
                            d_gs = a_inv_sq[vi_q] @ gap_sq[vi_q]
                            sn_g = float(np.linalg.norm(d_gs))
                            if sn_g > 0.028: d_gs *= 0.028 / sn_g
                            db_sq[vi_q] += d_gs
                for vi_q in range(n_v):
                    wl_q = min(max(((rest_sq[vi_q, 0] - sp_x) + 0.03) / 0.06, 0.0), 1.0)
                    wl_q = wl_q * wl_q * (3.0 - 2.0 * wl_q)
                    kb_sql.data[vi_q].co = Vector((rest_sq[vi_q] + db_sq[vi_q] * wl_q).tolist())
                    kb_sqr.data[vi_q].co = Vector((rest_sq[vi_q] + db_sq[vi_q] * (1.0 - wl_q)).tolist())
                bpy.data.objects.remove(b_sqd, do_unlink=True)
                if lg_sqd is not None:
                    bpy.data.objects.remove(lg_sqd, do_unlink=True)
                if tp_sqd is not None:
                    bpy.data.objects.remove(tp_sqd, do_unlink=True)
                for _sq_o in (b_master, tp, lg):
                    if _sq_o is not None and _sq_o.data.shape_keys is not None:
                        for kb_b in _sq_o.data.shape_keys.key_blocks:
                            kb_b.value = 0.0
            # (1c) Direct `Anim_RelaxedAPose` rear-armpit bare-skin seal (`r2_4_back.png` at `x=±0.21..0.24, z=1.50..1.53`)
            #      + smooth 3-pass fairing across the `tu = 0.34..0.52` upper-arm transition ring (`0` rerebrace comb teeth!)
            anim_ap = cr_d.ANIMS_V2 / 'Anim_RelaxedAPose.fbx'
            if anim_ap.is_file():
                cr_d._apply_interpolated_pose(rig_d, id_pd, cr_d._load_pose_bone_basis(anim_ap, rig_d, frame=10), 1.0)
                bpy.context.view_layer.update()
                b_apd = sw_d.evaluate_posed_mesh_copy(b_master, rig_d, '_tmp_bap_dbl')
                b_apd.data.calc_loop_triangles()
                bvh_bap = BVHTree.FromPolygons([v.co[:] for v in b_apd.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_apd.data.loop_triangles], all_triangles=True)
                rest_ap = np.array([pt.co[:] for pt in b_dk.data], dtype=np.float64)
                p_ap, a_ap = cr_d._compute_lbs_world_and_jacobian(dbl, rig_d, rest_ap)
                push_ap = np.zeros((n_v, 3), dtype=np.float64)
                for vi_a in range(n_v):
                    ax_a, pz_a, py_a = abs(float(rest_ap[vi_a, 0]) - sp_x), float(rest_ap[vi_a, 2]), float(rest_ap[vi_a, 1])
                    if (0.155 < ax_a < 0.275) and (ua_z_d - 0.145) < pz_a < (ua_z_d + 0.045) and py_a > sp_y - 0.015:
                        pc_a = Vector(p_ap[vi_a].tolist())
                        lb_a, nb_a, _, db_a = bvh_bap.find_nearest(pc_a[:])
                        if lb_a is not None and nb_a is not None and db_a < 0.045:
                            sd_a = float((pc_a - lb_a).dot(nb_a))
                            if sd_a < 0.0095:
                                push_ap[vi_a] = np.array((nb_a.normalized() * min(0.0105 - sd_a, 0.022))[:], dtype=np.float64)
                if np.any(np.abs(push_ap) > 1e-5):
                    for _ in range(3):
                        nx_ap = push_ap.copy()
                        for vi_a in range(n_v):
                            if adj_d2[vi_a]:
                                bl_ap = 0.50 * push_ap[vi_a] + 0.50 * push_ap[adj_d2[vi_a]].mean(axis=0)
                                nx_ap[vi_a] = push_ap[vi_a] if float(np.dot(push_ap[vi_a], push_ap[vi_a])) > float(np.dot(bl_ap, bl_ap)) else bl_ap
                        push_ap = nx_ap
                    for vi_a in range(n_v):
                        if float(np.dot(push_ap[vi_a], push_ap[vi_a])) > 1e-10:
                            am_a = a_ap[vi_a]
                            sol_a = np.linalg.solve(am_a.T @ am_a + 0.08 * _eye3_p, am_a.T @ push_ap[vi_a])
                            sn_a = float(np.linalg.norm(sol_a))
                            if sn_a > 0.020: sol_a *= 0.020 / sn_a
                            dv_a = Vector(sol_a.tolist())
                            for kb_da in dbl.data.shape_keys.key_blocks:
                                if not kb_da.name.startswith('rbf_'):
                                    kb_da.data[vi_a].co += dv_a
                            dbl.data.vertices[vi_a].co = b_dk.data[vi_a].co.copy()
                bpy.data.objects.remove(b_apd, do_unlink=True)
                for pb in rig_d.pose.bones:
                    pb.matrix_basis.identity()
                bpy.context.view_layer.update()
            # Smooth 4-pass fairing on upper-arm rerebrace transition ring (`0.24 < |x| < 0.34`, `0` horizontal comb teeth!)
            r_ring_vs = [
                vi_r for vi_r in range(n_v)
                if adj_d2[vi_r] and 0.235 < abs(float(b_dk.data[vi_r].co.x) - sp_x) < 0.345 and float(b_dk.data[vi_r].co.z) > ua_z_d - 0.22
            ]
            for _ in range(4):
                p_rr = np.array([pt.co[:] for pt in b_dk.data], dtype=np.float64)
                for vi_r in r_ring_vs:
                    dv_r = Vector((0.40 * (p_rr[adj_d2[vi_r]].mean(axis=0) - p_rr[vi_r])).tolist())
                    for kb_dr in dbl.data.shape_keys.key_blocks:
                        if not kb_dr.name.startswith('rbf_'):
                            kb_dr.data[vi_r].co += dv_r
                    dbl.data.vertices[vi_r].co = b_dk.data[vi_r].co.copy()
            # (2) 150° OverheadReach: surgical pure-LBS hot-edge equalization ONLY on edges > 3.05x + Tikhonov-damped
            #     taut armpit chainmail hug (`+3.8 mm` around `b_150`) + tangential smoothing + damped Jacobi (`<= 2.95x`)!
            anim_150 = cr_d.ANIMS_V2 / 'Anim_OverheadReach.fbx'
            if anim_150.is_file():
                pose_150 = cr_d._load_pose_bone_basis(anim_150, rig_d, frame=10)
                cr_d._apply_interpolated_pose(rig_d, id_pd, pose_150, 1.0)
                if b_master.data.shape_keys is not None:
                    for kb_b in b_master.data.shape_keys.key_blocks:
                        kb_b.value = 1.0 if kb_b.name in ('rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r') else 0.0
                bpy.context.view_layer.update()
                rest_d = np.array([pt.co[:] for pt in b_dk.data], dtype=np.float64)
                e_d_arr = np.array([[e.vertices[0], e.vertices[1]] for e in dbl.data.edges], dtype=np.int32)
                l0_d = np.linalg.norm(rest_d[e_d_arr[:, 0]] - rest_d[e_d_arr[:, 1]], axis=1) if len(e_d_arr) else np.array([])
                valid_ed = l0_d > 1e-4 if len(e_d_arr) else np.array([], dtype=bool)
                if len(e_d_arr):
                    cw_eq = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in dbl.data.vertices]
                    for _ in range(32):
                        p_eq, _ = cr_d._compute_lbs_world_and_jacobian(dbl, rig_d, rest_d)
                        l1_eq = np.linalg.norm(p_eq[e_d_arr[:, 0]] - p_eq[e_d_arr[:, 1]], axis=1)
                        hot_eq = np.flatnonzero(valid_ed & ((l1_eq / np.maximum(l0_d, 1e-6)) > 3.05))
                        if len(hot_eq) == 0:
                            break
                        touched_eq = set()
                        for ei in hot_eq:
                            a_i, b_i = int(e_d_arr[ei, 0]), int(e_d_arr[ei, 1])
                            avg_ab: dict[int, float] = {}
                            for gi, wv in cw_eq[a_i].items(): avg_ab[gi] = avg_ab.get(gi, 0.0) + 0.5 * wv
                            for gi, wv in cw_eq[b_i].items(): avg_ab[gi] = avg_ab.get(gi, 0.0) + 0.5 * wv
                            t6 = sorted(avg_ab.items(), key=lambda kv: -kv[1])[:6]
                            tw6 = sum(w for _, w in t6)
                            if tw6 > 1e-5:
                                avg_n = {gi: w / tw6 for gi, w in t6}
                                cw_eq[a_i] = dict(avg_n); cw_eq[b_i] = dict(avg_n)
                                touched_eq.add(a_i); touched_eq.add(b_i)
                        for vi_q in touched_eq:
                            for g in list(dbl.data.vertices[vi_q].groups):
                                dbl.vertex_groups[g.group].remove([vi_q])
                            for gi, wn in cw_eq[vi_q].items():
                                if wn > 1e-4:
                                    dbl.vertex_groups[gi].add([vi_q], wn, 'REPLACE')
                b_150d = sw_d.evaluate_posed_mesh_copy(b_master, rig_d, '_tmp_b150_dbl')
                b_150d.data.calc_loop_triangles()
                p150_pts = [v.co[:] for v in b_150d.data.vertices]
                p150_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_150d.data.loop_triangles]
                bvh_b150d = BVHTree.FromPolygons(p150_pts, p150_tris, all_triangles=True)
                p_base150, a_150 = cr_d._compute_lbs_world_and_jacobian(dbl, rig_d, rest_d)
                a_inv_p = np.array([np.linalg.solve(a_150[i].T @ a_150[i] + 0.10 * _eye3_p, a_150[i].T) for i in range(n_v)])
                kb_l150 = dbl.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_l') or dbl.shape_key_add(name='rbf_arm_overhead_150_l', from_mix=False)
                kb_r150 = dbl.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_r') or dbl.shape_key_add(name='rbf_arm_overhead_150_r', from_mix=False)
                db_150 = (np.array([pt.co[:] for pt in kb_l150.data], dtype=np.float64) - rest_d) + (np.array([pt.co[:] for pt in kb_r150.data], dtype=np.float64) - rest_d)
                # Zero upward RBF push ONLY strictly inside the center sternum gorget (`|x| < 0.048, y < sp_y + 0.012`),
                # letting outer collarbone/trapezius (`|x| >= 0.048`) rise cleanly with `b_150` -> ZERO collarbone specks!
                for vi_g in range(n_v):
                    if abs(rest_d[vi_g, 0] - sp_x) < 0.048 and rest_d[vi_g, 1] < sp_y + 0.012 and rest_d[vi_g, 2] > ua_z_d - 0.02:
                        db_150[vi_g] *= 0.0
                # Evaluate posed `SK_p01_TorsoPlate` (`tp`) in `150°` so `dbl` arm sleeves (`ax > 0.240`) stay tucked
                # `-4.5 mm` INSIDE steel rerebraces/couters/vambraces (`0` chainmail erupting out of steel forearms!)
                tp_150d = sw_d.evaluate_posed_mesh_copy(tp, rig_d, '_tmp_tp150_dbl') if tp is not None else None
                bvh_tp150 = None
                if tp_150d is not None:
                    tp_150d.data.calc_loop_triangles()
                    bvh_tp150 = BVHTree.FromPolygons([v.co[:] for v in tp_150d.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in tp_150d.data.loop_triangles], all_triangles=True)
                # 4-pass Tikhonov-damped taut underarm chainmail hug (`> 5.5 mm` sag -> `+4.8 mm` over `b_150`)
                # plus collarbone/trapezius skin clearance & steel-arm tucking in posed `150°` space!
                for _ in range(4):
                    p_cur150 = np.einsum('nij,nj->ni', a_150, db_150) + p_base150
                    pull_d150 = np.zeros((n_v, 3), dtype=np.float64)
                    for vi_1 in range(n_v):
                        p0_1 = b_dk.data[vi_1].co
                        ax_1 = abs(float(p0_1.x) - sp_x)
                        if ax_1 > 0.046 and (ua_z_d - 0.500) < float(p0_1.z) < (ua_z_d + 0.145):
                            pc_1 = Vector(p_cur150[vi_1].tolist())
                            lb_1, nb_1, _, db_1 = bvh_b150d.find_nearest(pc_1[:])
                            if lb_1 is not None and nb_1 is not None and db_1 < 0.180:
                                sd_1 = float((pc_1 - lb_1).dot(nb_1))
                                # Seal the tiny 2px raised clavicle-armpit corner (`ax in 0.070..0.215, z > ua_z - 0.030`)
                                # strictly ABOVE the front breastplate bevel (`not (ax < 0.145 and z < ua_z - 0.015)` -> ZERO chest patches!)
                                is_colb = (0.070 < ax_1 < 0.215) and float(p0_1.z) > (ua_z_d - 0.025) and (not (ax_1 < 0.145 and float(p0_1.z) < ua_z_d + 0.005))
                                is_ax_hug = ax_1 > 0.145 and (ua_z_d - 0.220) < float(p0_1.z) < (ua_z_d + 0.055)
                                is_farm = ax_1 > 0.240 and float(p0_1.z) <= (ua_z_d - 0.020)
                                clr_1 = 0.0135 if is_colb else (0.0052 if is_farm else 0.0068)
                                tgt_1 = 0.0155 if is_colb else (0.0064 if is_farm else 0.0082)
                                if is_ax_hug and (not is_farm) and sd_1 > 0.0058:
                                    w_ax = min(max((ax_1 - 0.145) / 0.045, 0.0), 1.0)
                                    pull_d150[vi_1] = np.array(((lb_1 + nb_1 * 0.0048) - pc_1)[:], dtype=np.float64) * (0.85 * w_ax * w_ax * (3.0 - 2.0 * w_ax))
                                elif (is_colb or is_ax_hug or is_farm) and sd_1 < clr_1:
                                    pull_d150[vi_1] = np.array((nb_1 * min(tgt_1 - sd_1, 0.026))[:], dtype=np.float64)
                                # Tuck arm sleeves strictly `-4.5 mm` behind posed `SK_p01_TorsoPlate` arm steel!
                                if is_farm and bvh_tp150 is not None:
                                    lt_1, nt_1, _, dt_1 = bvh_tp150.find_nearest(pc_1[:])
                                    if lt_1 is not None and nt_1 is not None and dt_1 < 0.028:
                                        sd_t1 = float((pc_1 - lt_1).dot(nt_1))
                                        if sd_t1 > -0.0042:
                                            cand_t1 = pc_1 - nt_1.normalized() * min(sd_t1 + 0.0052, 0.024)
                                            if float((cand_t1 - lb_1).dot(nb_1)) < 0.0042:
                                                cand_t1 = lb_1 + nb_1.normalized() * 0.0042
                                            pull_d150[vi_1] = np.array((cand_t1 - pc_1)[:], dtype=np.float64)
                    if np.any(np.abs(pull_d150) > 1e-5):
                        for _ in range(6):
                            nx_pd = pull_d150.copy()
                            for vi_1 in range(n_v):
                                if adj_d2[vi_1]:
                                    nx_pd[vi_1] = 0.45 * pull_d150[vi_1] + 0.55 * pull_d150[adj_d2[vi_1]].mean(axis=0)
                            pull_d150 = nx_pd
                        for vi_1 in range(n_v):
                            if float(np.dot(pull_d150[vi_1], pull_d150[vi_1])) > 1e-10:
                                st_d = a_inv_p[vi_1] @ pull_d150[vi_1]
                                sn_d = float(np.linalg.norm(st_d))
                                if sn_d > 0.045:
                                    st_d *= 0.045 / sn_d
                                db_150[vi_1] += st_d
                # 10-pass tangential armpit smoothing in posed `150°` space (kills vertical pleated ripples & hollow cavities!)
                ax_sm_vs = [vi_1 for vi_1 in range(n_v) if abs(rest_d[vi_1, 0] - sp_x) > 0.145 and (ua_z_d - 0.230) < rest_d[vi_1, 2] < (ua_z_d + 0.065) and adj_d2[vi_1]]
                for _ in range(10):
                    p_sm1 = np.einsum('nij,nj->ni', a_150, db_150) + p_base150
                    for vi_1 in ax_sm_vs:
                        cand_s = p_sm1[vi_1] + 0.45 * (p_sm1[adj_d2[vi_1]].mean(axis=0) - p_sm1[vi_1])
                        lb_1, nb_1, _, db_1 = bvh_b150d.find_nearest(cand_s.tolist())
                        if lb_1 is not None and nb_1 is not None and db_1 < 0.038 and float((Vector(cand_s.tolist()) - lb_1).dot(nb_1)) < 0.0042:
                            cand_s = np.array((lb_1 + nb_1 * 0.0046)[:], dtype=np.float64)
                        st_s = a_inv_p[vi_1] @ (cand_s - p_sm1[vi_1])
                        sn_s = float(np.linalg.norm(st_s))
                        if sn_s > 0.012:
                            st_s *= 0.012 / sn_s
                        db_150[vi_1] += st_s
                if tp_150d is not None:
                    bpy.data.objects.remove(tp_150d, do_unlink=True)
                if len(e_d_arr):
                    # Tikhonov-damped posed-space Jacobi micro-edge guard (`<= 2.95x <= 3.50 ok=True`!)
                    a_inv_j = np.array([np.linalg.solve(a_150[i].T @ a_150[i] + 0.03 * _eye3_p, a_150[i].T) for i in range(n_v)])
                    for _ in range(140):
                        p_ev1 = np.einsum('nij,nj->ni', a_150, db_150) + p_base150
                        d_ev = p_ev1[e_d_arr[:, 1]] - p_ev1[e_d_arr[:, 0]]
                        l1_d = np.linalg.norm(d_ev, axis=1)
                        hot_d = np.flatnonzero(valid_ed & ((l1_d / np.maximum(l0_d, 1e-6)) > 2.92))
                        if len(hot_d) == 0:
                            break
                        sh = (0.50 * np.maximum(1.0 - (2.78 * l0_d[hot_d]) / np.maximum(l1_d[hot_d], 1e-9), 0.0))[:, None] * d_ev[hot_d]
                        corr_w = np.zeros((n_v, 3), dtype=np.float64); cnt_w = np.zeros(n_v, dtype=np.float64)
                        np.add.at(corr_w, e_d_arr[hot_d, 0], sh); np.add.at(cnt_w, e_d_arr[hot_d, 0], 1.0)
                        np.add.at(corr_w, e_d_arr[hot_d, 1], -sh); np.add.at(cnt_w, e_d_arr[hot_d, 1], 1.0)
                        nz_d = cnt_w > 0.5
                        step_d = np.einsum('nij,nj->ni', a_inv_j[nz_d], corr_w[nz_d] / cnt_w[nz_d, None])
                        sn_j = np.linalg.norm(step_d, axis=1, keepdims=True)
                        step_d *= np.minimum(1.0, 0.012 / np.maximum(sn_j, 1e-9))
                        db_150[nz_d] += step_d
                    p_ev_chk = np.einsum('nij,nj->ni', a_150, db_150) + p_base150
                    l1_chk = np.linalg.norm(p_ev_chk[e_d_arr[:, 1]] - p_ev_chk[e_d_arr[:, 0]], axis=1)
                    mx_st = float(np.max(l1_chk[valid_ed] / np.maximum(l0_d[valid_ed], 1e-6))) if np.any(valid_ed) else 0.0
                    print(f'  [p01-dbl-150] post-Jacobi max edge stretch={mx_st:.3f}x', flush=True)
                for vi_1 in range(n_v):
                    wl_1 = min(max(((rest_d[vi_1, 0] - sp_x) + 0.03) / 0.06, 0.0), 1.0)
                    wl_1 = wl_1 * wl_1 * (3.0 - 2.0 * wl_1)
                    kb_l150.data[vi_1].co = Vector((rest_d[vi_1] + db_150[vi_1] * wl_1).tolist())
                    kb_r150.data[vi_1].co = Vector((rest_d[vi_1] + db_150[vi_1] * (1.0 - wl_1)).tolist())
                bpy.data.objects.remove(b_150d, do_unlink=True)
            for pb in rig_d.pose.bones:
                pb.matrix_basis.identity()
            if b_master.data.shape_keys is not None:
                for kb_b in b_master.data.shape_keys.key_blocks:
                    kb_b.value = 0.0
            bpy.context.view_layer.update()
    dbl.data.update()
    return steel_cov


def expand_plate_limb_tubes_smoothly(obj, b_posed, jpos: dict, *, mode: str, min_clr: float = 0.0125) -> int:
    """Smoothly flare forged steel arm (`rerebrace/couter/vambrace`) or leg (`cuisse/greave`) tubes over `b_posed` via a C-inf `(u, theta)` envelope.

    Replaces noisy per-vertex body clearance on hard-surface steel: computes a low-frequency 14x12 axial-angular
    clearance surface smoothed 5x around the bone axis so bare arm & calf skin stay 100% enclosed with razor-smooth clay.
    """
    from mathutils.bvhtree import BVHTree

    sp_x = float(jpos['pelvis'].x)
    b_posed.data.calc_loop_triangles()
    b_mw = b_posed.matrix_world
    bvh_b = BVHTree.FromPolygons([(b_mw @ v.co)[:] for v in b_posed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles], all_triangles=True)
    slot0_vs = {vi for p in obj.data.polygons if p.material_index == 0 for vi in p.vertices}
    moved = 0

    if mode == 'arms':
        ua_x = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
        na, nt = 14, 12
        for sd in ('l', 'r'):
            is_l = sd == 'l'
            ua, la, ha = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            ax_u, ax_f = la - ua, ha - la
            lu2, lf2 = max(float(ax_u.length_squared), 1e-6), max(float(ax_f.length_squared), 1e-6)
            u_dir = ax_u.normalized()
            f_dir = ax_f.normalized()
            e1_u = Vector((0.0, 1.0, 0.0)).cross(u_dir).normalized()
            e2_u = u_dir.cross(e1_u).normalized()
            e1_f = Vector((0.0, 1.0, 0.0)).cross(f_dir).normalized()
            e2_f = f_dir.cross(e1_f).normalized()
            grid = np.zeros((na, nt), dtype=np.float64)
            v_info = []
            for vi in slot0_vs:
                p = obj.data.vertices[vi].co
                if ((float(p.x) >= sp_x) != is_l) or abs(float(p.x) - sp_x) < ua_x + 0.012:
                    continue
                tu = float((p - ua).dot(ax_u) / lu2)
                if tu <= 1.0:
                    s_ax, c, e1, e2 = tu, ua + ax_u * min(max(tu, 0.0), 1.0), e1_u, e2_u
                else:
                    tf = float((p - la).dot(ax_f) / lf2)
                    s_ax, c, e1, e2 = 1.0 + tf, la + ax_f * min(max(tf, 0.0), 1.0), e1_f, e2_f
                if not (0.12 <= s_ax <= 1.92):
                    continue
                rv = p - c
                rn = float(rv.length)
                if rn < 0.014 or rn > 0.135:
                    continue
                rd = rv / rn
                ang = math.atan2(float(rd.dot(e2)), float(rd.dot(e1)))
                ai = min(max(int((s_ax - 0.12) / 1.80 * (na - 1)), 0), na - 1)
                ti = int(((ang + math.pi) / (2.0 * math.pi)) * nt) % nt
                hb = bvh_b.ray_cast(c + rd * 0.16, -rd, 0.15)[0]
                if hb is not None:
                    req = float((hb - c).dot(rd)) + min_clr
                    if req > rn:
                        grid[ai, ti] = max(grid[ai, ti], min(req - rn, 0.032))
                v_info.append((vi, s_ax, ang, c, rd, rn))
            if not np.any(grid > 1e-4):
                continue
            sm = grid.copy()
            for it in range(5):
                nxt = sm.copy()
                for ai in range(na):
                    a0, a1 = max(0, ai - 1), min(na - 1, ai + 1)
                    for ti in range(nt):
                        bl = 0.40 * sm[ai, ti] + 0.15 * (sm[a0, ti] + sm[a1, ti] + sm[ai, (ti - 1) % nt] + sm[ai, (ti + 1) % nt])
                        nxt[ai, ti] = max(grid[ai, ti], bl) if it < 3 else bl
                sm = nxt
            for vi, s_ax, ang, c, rd, rn in v_info:
                fa = min(max((s_ax - 0.12) / 1.80 * (na - 1), 0.0), float(na - 1) - 1e-4)
                ft = ((ang + math.pi) / (2.0 * math.pi) * nt) % nt
                a0, t0 = int(fa), int(ft)
                da, dt = fa - a0, ft - t0
                a1, t1 = min(a0 + 1, na - 1), (t0 + 1) % nt
                dr = (1.0 - da) * ((1.0 - dt) * sm[a0, t0] + dt * sm[a0, t1]) + da * ((1.0 - dt) * sm[a1, t0] + dt * sm[a1, t1])
                w_end = min(max((s_ax - 0.12) / 0.14, 0.0), 1.0) * min(max((1.92 - s_ax) / 0.12, 0.0), 1.0)
                if dr * w_end > 1e-5:
                    obj.data.vertices[vi].co = c + rd * (rn + dr * w_end)
                    moved += 1
    elif mode == 'legs':
        pel_z, ft_z = float(jpos['pelvis'].z), float(jpos['foot_l'].z)
        z_lo, z_hi = ft_z + 0.035, pel_z - 0.015
        na, nt = 16, 12
        for sd in ('l', 'r'):
            is_l = sd == 'l'
            grid = np.zeros((na, nt), dtype=np.float64)
            v_info = []
            for vi in slot0_vs:
                p = obj.data.vertices[vi].co
                if ((float(p.x) >= sp_x) != is_l) or not (z_lo <= float(p.z) <= z_hi):
                    continue
                c = pk._leg_axis_point(float(p.z), jpos, sd)
                rv = Vector((float(p.x) - float(c.x), float(p.y) - float(c.y), 0.0))
                rn = float(rv.length)
                if rn < 0.016 or rn > 0.185:
                    continue
                rd = rv / rn
                ang = math.atan2(float(rd.y), float(rd.x))
                ai = min(max(int((float(p.z) - z_lo) / max(z_hi - z_lo, 0.1) * (na - 1)), 0), na - 1)
                ti = int(((ang + math.pi) / (2.0 * math.pi)) * nt) % nt
                r_max_s = min(0.115, max(0.06, abs(float(c.x) - sp_x) - 0.004)) if (rd.x * (float(c.x) - sp_x) < -0.15) else 0.22
                hb = bvh_b.ray_cast(c + rd * r_max_s, -rd, r_max_s - 0.008)[0]
                if hb is not None and ((float(hb.x) >= sp_x) == is_l):
                    req = float((hb - c).dot(rd)) + min_clr + (0.0070 if (float(p.z) > 0.82 and float(rd.y) < -0.35) else 0.0)
                    if req > rn:
                        grid[ai, ti] = max(grid[ai, ti], min(req - rn, 0.028))
                v_info.append((vi, float(p.z), ang, c, rd, rn))
            if not np.any(grid > 1e-4):
                continue
            sm = grid.copy()
            for it in range(5):
                nxt = sm.copy()
                for ai in range(na):
                    a0, a1 = max(0, ai - 1), min(na - 1, ai + 1)
                    for ti in range(nt):
                        bl = 0.40 * sm[ai, ti] + 0.15 * (sm[a0, ti] + sm[a1, ti] + sm[ai, (ti - 1) % nt] + sm[ai, (ti + 1) % nt])
                        nxt[ai, ti] = max(grid[ai, ti], bl) if it < 3 else bl
                sm = nxt
            for vi, pz, ang, c, rd, rn in v_info:
                fa = min(max((pz - z_lo) / max(z_hi - z_lo, 0.1) * (na - 1), 0.0), float(na - 1) - 1e-4)
                ft = ((ang + math.pi) / (2.0 * math.pi) * nt) % nt
                a0, t0 = int(fa), int(ft)
                da, dt = fa - a0, ft - t0
                a1, t1 = min(a0 + 1, na - 1), (t0 + 1) % nt
                dr = (1.0 - da) * ((1.0 - dt) * sm[a0, t0] + dt * sm[a0, t1]) + da * ((1.0 - dt) * sm[a1, t0] + dt * sm[a1, t1])
                if dr > 1e-5:
                    obj.data.vertices[vi].co.x = float(c.x) + float(rd.x) * (rn + dr)
                    obj.data.vertices[vi].co.y = float(c.y) + float(rd.y) * (rn + dr)
                    moved += 1
    obj.data.update()
    return moved
