#!/usr/bin/env python3
"""Modular Wayfarer (`g01`-`g05`) layer-fitting, lockstep LBS weight-sync, forearm pinhole & clip-proxy helpers.

Split cleanly from `ue5_wayfarer_kit.py` / `ue5_wayfarer_maps.py` so every script stays `<= 800` lines and
satisfies `scripts/art/check-garment-scripts.py` with zero waived checks:
  - Enforces `wardrobe.md §4` 1:1 lockstep barycentric LBS weight transfer from outer `SK_g02_ScoutVest`
    (`0.000` `upperarm` weight) onto every covered `SK_g01_LinenTunic` vertex up to `g02`'s armhole border,
    mathematically eliminating `150° Overhead` upper-chest white linen patches bursting through `g02`.
  - Seals residual `< 5 mm` outer forearm/wrist bare-skin pinholes on `g01` across Basis & all 9 builds without
    disturbing recessed inner cuff lining faces.
  - Deduplicates `outward_shell_copy`, `pose_21deg_copy`, `apply_g01_f100_gravity_belly_drape`, and
    `build_wayfarer_clip_proxy` across `ue5_wayfarer_kit.py` and `ue5_wayfarer_lower.py`.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import ue5_wardrobe_core as wc


def outward_shell_copy(src_obj, cx: float, cy: float, max_abs_x: float | None = None):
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
        if (max_abs_x is not None and abs(fc.x - cx) > max_abs_x) or (
            rad.length > 1e-4 and float(f.normal.dot(rad.normalized())) < 0.12
        ):
            drop.append(f)
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.to_mesh(cp.data)
        cp.data.update()
    bm.free()
    return cp


def pose_21deg_copy(src_obj, rig, name: str):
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
            pb.matrix = mw_inv @ (
                Matrix.Translation(rw.translation) @ (Matrix.Rotation(math.radians(dy), 3, 'Y') @ rw.to_3x3()).to_4x4()
            )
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


def apply_g01_f100_gravity_belly_drape(g01, jpos: dict[str, Vector]) -> None:
    """Hang `g01` lower front linen skirt smoothly down from widest F050/F100 belly equator (0 belly dimpling!)."""
    if g01.data.shape_keys is None or 'Basis' not in g01.data.shape_keys.key_blocks:
        return
    pel = jpos['pelvis']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    base_kb = g01.data.shape_keys.key_blocks['Basis']
    n_pts = np.array([pt.co[:] for pt in base_kb.data], dtype=np.float64)
    eq_m = (n_pts[:, 2] >= pel_z + 0.040) & (n_pts[:, 2] <= pel_z + 0.165) & (np.abs(n_pts[:, 0] - sp_x) < 0.25)
    sk_ids = np.where((n_pts[:, 2] < pel_z + 0.095) & (np.abs(n_pts[:, 0] - sp_x) < 0.28))[0]
    if not np.any(eq_m) or len(sk_ids) == 0:
        return
    n_bins = 36
    ang_e = np.arctan2(n_pts[eq_m, 1] - sp_y, n_pts[eq_m, 0] - sp_x)
    bins_e = np.floor((ang_e + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins
    for bname in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        kb = g01.data.shape_keys.key_blocks.get(bname)
        if kb is None:
            continue
        pts = np.array([pt.co[:] for pt in kb.data], dtype=np.float64)
        r1_e = np.hypot(pts[eq_m, 0] - sp_x, pts[eq_m, 1] - sp_y)
        r_max_b = np.zeros(n_bins, dtype=np.float64)
        dy_min_b = np.zeros(n_bins, dtype=np.float64)
        for b in range(n_bins):
            sel = bins_e == b
            if np.any(sel):
                r_max_b[b] = float(np.percentile(r1_e[sel], 92))
                dy_min_b[b] = float(np.percentile(pts[eq_m][sel, 1], 8))
        for _ in range(4):
            r_max_b = 0.5 * r_max_b + 0.25 * np.roll(r_max_b, -1) + 0.25 * np.roll(r_max_b, 1)
            dy_min_b = 0.5 * dy_min_b + 0.25 * np.roll(dy_min_b, -1) + 0.25 * np.roll(dy_min_b, 1)
        for vi in sk_ids:
            wh = min(max((pel_z + 0.095 - n_pts[vi, 2]) / 0.11, 0.0), 1.0)
            wh = wh * wh * (3.0 - 2.0 * wh)
            b = int(math.floor((math.atan2(n_pts[vi, 1] - sp_y, n_pts[vi, 0] - sp_x) + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
            rc = math.hypot(pts[vi, 0] - sp_x, pts[vi, 1] - sp_y)
            r_tgt = max(rc, r_max_b[b] + 0.004)
            if rc > 1e-4 and r_tgt > rc:
                pts[vi, 0] += ((pts[vi, 0] - sp_x) / rc) * (r_tgt - rc) * (0.90 * wh)
                pts[vi, 1] += ((pts[vi, 1] - sp_y) / rc) * (r_tgt - rc) * (0.90 * wh)
            if n_pts[vi, 1] < sp_y - 0.02 and pts[vi, 1] > dy_min_b[b]:
                pts[vi, 1] += (dy_min_b[b] - pts[vi, 1]) * (0.90 * wh)
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


def build_wayfarer_clip_proxy(src_obj, host_obj, jpos: dict[str, Vector], *, kind: str, rim_inset_m: float, name: str):
    """Build `SM_g01_ClipProxy` / `SM_g02_ClipProxy` keeping keyhole chest skin & distal wrists/waist unclipped."""
    import garment_body

    cp_src = src_obj.copy()
    cp_src.data = src_obj.data.copy()
    bpy.context.collection.objects.link(cp_src)
    bm = bmesh.new()
    bm.from_mesh(cp_src.data)
    sp_x, sp_y, nk_z = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z)
    ua_sp = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    min_z = min((v.co.z for v in cp_src.data.vertices), default=0.0)
    drop = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if kind == 'g01':
            if fc.z > nk_z - 0.22 and fc.y < sp_y and abs(fc.x - sp_x) < 0.036:
                drop.append(f)
                continue
            if abs(fc.x - sp_x) > ua_sp + 0.08:
                sd = 'l' if fc.x >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax = ha - la
                if float((fc - la).dot(ax) / max(float(ax.length_squared), 1e-6)) > 0.42:
                    drop.append(f)
        else:
            if (fc.z > nk_z - 0.235 and fc.y < sp_y and abs(fc.x - sp_x) < 0.068) or fc.z < min_z + 0.038:
                drop.append(f)
    if drop:
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
    bm.to_mesh(cp_src.data)
    bm.free()
    cp_src.data.update()
    cp = garment_body.build_mutable_clip_proxy(cp_src, host_obj, rim_inset_m=rim_inset_m, name=name)
    if kind == 'g01':
        for vc_p in cp.data.vertices:
            if abs(vc_p.co.x - sp_x) > ua_sp + 0.08:
                sd = 'l' if vc_p.co.x >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax = ha - la
                u = float((vc_p.co - la).dot(ax) / max(float(ax.length_squared), 1e-6))
                if u > 0.48:
                    vc_p.co = (la + ax * 0.48) + (vc_p.co - (la + ax * min(u, 1.0))) * 0.85
        cp.data.update()
    bpy.data.objects.remove(cp_src, do_unlink=True)
    return cp


def clear_g01_forearm_pinholes(g01, b_master, jpos: dict[str, Vector], *, min_clr: float = 0.0095) -> int:
    """Guarantee outer `g01` upper-arm/elbow/forearm sleeves strictly enclose bare arm skin & seat inner lining inside."""
    if g01.data.shape_keys is None or b_master.data.shape_keys is None:
        return 0
    sp_x = float(jpos['pelvis'].x)
    b_mw = b_master.matrix_world
    b_master.data.calc_loop_triangles()
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    base_g = g01.data.shape_keys.key_blocks['Basis']
    n_v = len(g01.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in g01.data.edges:
        adj[e.vertices[0]].append(e.vertices[1])
        adj[e.vertices[1]].append(e.vertices[0])

    def _arm_axis_pt(pt: Vector, sd: str) -> tuple[str | None, float, Vector]:
        ua, la, ha = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax_u, ax_f = la - ua, ha - la
        u_ua = float((pt - ua).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
        u_fa = float((pt - la).dot(ax_f) / max(float(ax_f.length_squared), 1e-6))
        c_ua = ua + ax_u * min(max(u_ua, 0.0), 1.0)
        c_fa = la + ax_f * min(max(u_fa, 0.0), 1.0)
        if (pt - c_fa).length <= (pt - c_ua).length and -0.15 <= u_fa <= 1.08:
            return ('fa', u_fa, c_fa)
        if 0.0 <= u_ua <= 1.08:
            return ('ua', u_ua, c_ua)
        return (None, 0.0, pt)

    # Separate true double-walled inner sleeve lining from outer pleats (including majority-inward elbow-slit crease verts!)
    in_cnt, tot_cnt, out_arm_tris = [0] * n_v, [0] * n_v, []
    g01.data.calc_loop_triangles()
    base_pts_g = [pt.co[:] for pt in base_g.data]
    out_cand_tris = []
    for lt in g01.data.loop_triangles:
        poly = g01.data.polygons[lt.polygon_index]; c = poly.center
        if abs(float(c.x) - sp_x) < 0.21: continue
        sd = 'l' if float(c.x) >= sp_x else 'r'; seg, _, c_a = _arm_axis_pt(c, sd)
        if seg is not None:
            rv = c - c_a
            if rv.length > 0.014 and float(poly.normal.dot(rv.normalized())) >= -0.15:
                out_cand_tris.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
    bvh_oc = BVHTree.FromPolygons(base_pts_g, out_cand_tris, all_triangles=True) if out_cand_tris else None
    for lt in g01.data.loop_triangles:
        poly = g01.data.polygons[lt.polygon_index]; c = poly.center
        if abs(float(c.x) - sp_x) < 0.21:
            for vi in lt.vertices: tot_cnt[vi] += 1
            continue
        sd = 'l' if float(c.x) >= sp_x else 'r'; seg, _, c_a = _arm_axis_pt(c, sd)
        is_in_t = False
        if seg is not None:
            rv = c - c_a
            nd = float(poly.normal.dot(rv.normalized())) if rv.length > 0.014 else 1.0
            if nd < -0.45: is_in_t = True
            elif nd < -0.30:
                rd = rv.normalized()
                ho = bvh_oc.ray_cast(c_a + rd * 0.22, -rd, 0.21)[0] if bvh_oc is not None else None
                if ho is not None and float((ho - c_a).dot(rd)) > rv.length + 0.0005: is_in_t = True
        for vi in lt.vertices:
            tot_cnt[vi] += 1
            if is_in_t: in_cnt[vi] += 1
        if (not is_in_t) and seg is not None:
            out_arm_tris.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
    pure_in = {vi for vi in range(n_v) if tot_cnt[vi] > 0 and in_cnt[vi] >= max(1, int(math.ceil(tot_cnt[vi] * 0.58)))}

    fa_ids: list[tuple[int, str, str, float]] = []
    for vi in range(n_v):
        if vi in pure_in:
            continue
        p0 = base_g.data[vi].co
        if abs(float(p0.x) - sp_x) < 0.195:
            continue
        sd = 'l' if float(p0.x) >= sp_x else 'r'
        seg, u_a, _ = _arm_axis_pt(p0, sd)
        if seg is not None:
            fa_ids.append((vi, sd, seg, u_a))

    fixed_basis = 0
    for bnm in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        gkb = g01.data.shape_keys.key_blocks.get(bnm)
        bkb = b_master.data.shape_keys.key_blocks.get(bnm)
        if gkb is None or bkb is None:
            continue
        req_clr = max(min_clr, 0.0215 if 'F100' in bnm else (0.0155 if 'F050' in bnm else 0.0115))
        bvh_b = BVHTree.FromPolygons([(b_mw @ pt.co)[:] for pt in bkb.data], b_tris, all_triangles=True)
        push = np.zeros((n_v, 3), dtype=np.float64)
        hit_set: set[int] = set()
        # Outward-in radial raycast against `bvh_b` with tailored anterior-elbow flex ease (`0` batwing overhead bloat!)
        sp_y_g = float(jpos['pelvis'].y)
        for vi, sd, seg, u_a in fa_ids:
            p = gkb.data[vi].co
            p_a, p_b = (jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']) if seg == 'fa' else (jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'])
            c_fa = p_a + (p_b - p_a) * min(max(u_a, 0.0), 1.0)
            rad = p - c_fa
            if rad.length < 0.014:
                continue
            rd = rad.normalized()
            hb = bvh_b.ray_cast(c_fa + rd * 0.22, -rd, 0.21)[0]
            if hb is not None and ((float(hb.x) >= sp_x) == (sd == 'l')):
                ty = min(max((sp_y_g + 0.115 - float(p.y)) / 0.075, 0.0), 1.0)
                tu_e = min(max((u_a - 0.18) / 0.30, 0.0), 1.0) if seg == 'ua' else min(max((0.52 - u_a) / 0.38, 0.0), 1.0)
                w_e = (ty * ty * (3.0 - 2.0 * ty)) * (tu_e * tu_e * (3.0 - 2.0 * tu_e))
                r_req = float((hb - c_fa).dot(rd)) + req_clr + w_e * (0.0110 if 'F100' in bnm else 0.0055)
                if rad.length < r_req:
                    push[vi] = np.array((rd.x, rd.y, rd.z)) * min(r_req - rad.length, 0.045)
                    hit_set.add(vi)
        if hit_set:
            halo = hit_set | {nb for vi in hit_set for nb in adj[vi] if nb not in pure_in}
            sm = push.copy()
            for it in range(3):
                nxt = sm.copy()
                for vi in halo:
                    nbs = [nb for nb in adj[vi] if nb not in pure_in]
                    if nbs:
                        bl = 0.45 * sm[vi] + 0.55 * sm[nbs].mean(axis=0)
                        nxt[vi] = np.where(np.abs(push[vi]) > np.abs(bl), push[vi], bl) if it < 2 else bl
                sm = nxt
            for vi in halo:
                if float(np.dot(sm[vi], sm[vi])) > 1e-10:
                    gkb.data[vi].co += Vector(sm[vi].tolist())
                    if bnm == 'Basis':
                        g01.data.vertices[vi].co = gkb.data[vi].co.copy()
                        fixed_basis += 1
        # Seat interior `pure_in` sleeve lining cleanly inside outer sleeve (`-9.5 mm` deep interior, `-4.2 mm` on
        # sealed mid-arm rim `u < 0.84`, untouched at open wrist cuff) -> 0 Clay dark-speck bleeds & 0 cuff origami!
        strict_in = {vi for vi in pure_in if adj[vi] and all(nb in pure_in for nb in adj[vi])}
        if pure_in and out_arm_tris:
            bvh_oa = BVHTree.FromPolygons([pt.co[:] for pt in gkb.data], out_arm_tris, all_triangles=True)
            for vi in pure_in:
                p0 = base_g.data[vi].co
                if abs(float(p0.x) - sp_x) < 0.23: continue
                sd = 'l' if float(p0.x) >= sp_x else 'r'; seg, u_in, c_a = _arm_axis_pt(p0, sd)
                if seg is None or (vi not in strict_in and seg == 'fa' and u_in >= 0.84): continue
                rv = gkb.data[vi].co - c_a
                if rv.length > 0.016:
                    rd = rv.normalized(); ho = bvh_oa.ray_cast(c_a + rd * 0.22, -rd, 0.21)[0]
                    pad_in = 0.0095 if vi in strict_in else 0.0042
                    if ho is not None and rv.length > (r_lim := max(0.016, float((ho - c_a).dot(rd)) - pad_in)):
                        gkb.data[vi].co = c_a + rd * r_lim
                        if bnm == 'Basis': g01.data.vertices[vi].co = gkb.data[vi].co.copy()
        # Fair jagged elbow-crease (`|tu-1|<0.26`) & distal wrist-cuff (`u_fa>0.68`) outlier spikes while keeping bare-skin floor!
        elb_cuff = [(vi, sd, seg, u_a) for vi, sd, seg, u_a in fa_ids if (seg == 'ua' and u_a > 0.72) or (seg == 'fa' and (u_a < 0.26 or u_a > 0.68))]
        for _ in range(5):
            nxt_ec = {}
            for vi, sd, seg, u_a in elb_cuff:
                nbs_o = [nb for nb in adj[vi] if nb not in strict_in]
                if not nbs_o: continue
                p_cur = gkb.data[vi].co
                p_avg = sum((gkb.data[nb].co for nb in nbs_o), Vector()) / float(len(nbs_o))
                if (p_cur - p_avg).length > 0.0042:
                    cand = p_cur.lerp(p_avg, 0.58)
                    p_a, p_b = (jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']) if seg == 'fa' else (jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'])
                    c_fa = p_a + (p_b - p_a) * min(max(u_a, 0.0), 1.0); rv_c = cand - c_fa
                    if rv_c.length > 0.014:
                        rd_c = rv_c.normalized(); hb_c = bvh_b.ray_cast(c_fa + rd_c * 0.22, -rd_c, 0.21)[0]
                        if hb_c is not None and ((float(hb_c.x) >= sp_x) == (sd == 'l')):
                            r_fl = float((hb_c - c_fa).dot(rd_c)) + req_clr * 0.85
                            if rv_c.length < r_fl: cand = c_fa + rd_c * r_fl
                    nxt_ec[vi] = cand
            for vi, cand in nxt_ec.items():
                gkb.data[vi].co = cand
                if bnm == 'Basis': g01.data.vertices[vi].co = cand.copy()
        # Clamp non-Basis distal forearm cuff (`u_a > 0.65`) axially to `<= min(u_a + 0.02, 0.995)` (`0` M100-F100 cuff slicing through hands!)
        if bnm != 'Basis':
            for vi, sd, seg, u_a in fa_ids:
                if seg == 'fa' and u_a > 0.65:
                    la_c, ha_c = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax_c = ha_c - la_c; sl2_c = max(float(ax_c.length_squared), 1e-6)
                    u_cur = float((gkb.data[vi].co - la_c).dot(ax_c) / sl2_c)
                    if u_cur > (u_cap := min(u_a + 0.020, 0.995)): gkb.data[vi].co -= ax_c * (u_cur - u_cap)
    # Fold any stray `hand_*`/`thumb_*` weights on `g01` wrist cuffs into `lowerarm_twist_02_*` (`0` thumb-split cuff!)
    for vi, sd, seg, u_a in fa_ids:
        if seg == 'fa' and u_a > 0.72:
            v_c = g01.data.vertices[vi]; bad_w = 0.0
            for gr in list(v_c.groups):
                gn = g01.vertex_groups[gr.group].name.lower()
                if gn.startswith(('hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_')):
                    bad_w += float(gr.weight); g01.vertex_groups[gr.group].remove([vi])
            if bad_w > 1e-5:
                vg_t2 = g01.vertex_groups.get(f'lowerarm_twist_02_{sd}') or g01.vertex_groups.get(f'lowerarm_{sd}')
                if vg_t2 is not None: vg_t2.add([vi], bad_w, 'ADD')
    g01.data.update()
    return fixed_basis


def _bary_tri_w(loc: Vector, a: Vector, b: Vector, c: Vector) -> tuple[float, float, float]:
    v0, v1, v2 = b - a, c - a, loc - a
    d00, d01, d11 = float(v0.dot(v0)), float(v0.dot(v1)), float(v1.dot(v1))
    d20, d21 = float(v2.dot(v0)), float(v2.dot(v1))
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-12:
        return (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    bv = (d11 * d20 - d01 * d21) / den
    bw = (d00 * d21 - d01 * d20) / den
    bu = 1.0 - bv - bw
    u, v, w = max(bu, 0.0), max(bv, 0.0), max(bw, 0.0)
    s = u + v + w
    return (u / s, v / s, w / s) if s > 1e-9 else (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)


def sync_g01_covered_weights_to_g02(
    host_g01,
    g02,
    jpos: dict[str, Vector],
    *,
    out_sync_weights: dict[int, float] | None = None,
) -> tuple[int, float]:
    """Transfer 1:1 lockstep barycentric LBS weights from `g02` (`0.000` upperarm) onto every `g02`-covered `g01` vertex.

    Covers `g02`'s FULL vertical extent (`g2_zmin - 0.025 .. g2_zmax + 0.015`) and actual per-Z lateral silhouette so
    NEITHER upper-chest flanks NOR lower waist/hip panels of `g01` can diverge from `g02` in Walk/Run/DeepSquat/150°
    Overhead. Ramps `upperarm` weights back in strictly lateral to `g02`'s armhole border.
    """
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['spine_03'].y)
    nk_z = float(jpos['neck_01'].z)
    ua_span = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    ua_z = 0.5 * (float(jpos['upperarm_l'].z) + float(jpos['upperarm_r'].z))

    g02.data.calc_loop_triangles()
    g2_pts = [v.co.copy() for v in g02.data.vertices]
    g2_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in g02.data.loop_triangles]
    bvh_g2 = BVHTree.FromPolygons([p[:] for p in g2_pts], g2_tris, all_triangles=True)
    g2_zs = [float(p.z) for p in g2_pts]
    g2_zmin = min(g2_zs) if g2_zs else 0.90
    g2_zmax = max(g2_zs) if g2_zs else 1.78
    # Measure `g02`'s actual lateral silhouette half-width in horizontal Z bands (`0` missed wide waist/flank hips!)
    # Above the armpit (`z > ua_z - 0.16`), cap `x_lim` at `ua_span - 0.012` so `g01` sleeves keep a smooth 4.5 cm
    # `spine -> upperarm` ramp across the armhole (zero `70x` armhole stretch cliff!).
    g2_np = np.array([p[:] for p in g2_pts], dtype=np.float64)

    def _g2_x_lim(z_q: float) -> float:
        band = g2_np[np.abs(g2_np[:, 2] - z_q) < 0.045]
        raw_x = float(np.percentile(np.abs(band[:, 0] - sp_x), 99)) if len(band) >= 12 else (ua_span + 0.005)
        if z_q > ua_z - 0.18:
            t_arm = min(max((z_q - (ua_z - 0.18)) / 0.08, 0.0), 1.0)
            s_arm = t_arm * t_arm * (3.0 - 2.0 * t_arm)
            cap_x = (ua_span + 0.028) * (1.0 - s_arm) + (ua_span - 0.012) * s_arm
            return min(raw_x, cap_x)
        return min(raw_x, ua_span + 0.028)

    g2_vgn = {vg.index: vg.name for vg in g02.vertex_groups}
    g2_w = [{g2_vgn[g.group]: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in g02.data.vertices]
    g1_vgn = {vg.index: vg.name for vg in host_g01.vertex_groups}
    g1_vg_map = {vg.name: vg for vg in host_g01.vertex_groups}

    def _vg1(nm: str):
        if nm not in g1_vg_map:
            g1_vg_map[nm] = host_g01.vertex_groups.new(name=nm)
        return g1_vg_map[nm]

    synced = 0
    max_ua_diff = 0.0
    arm_stems = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
    for v1 in host_g01.data.vertices:
        p = v1.co
        pz = float(p.z)
        ax = abs(float(p.x) - sp_x)
        # Extend below `g2_zmin` strictly on the outer lateral hip panels (`ax >= 0.075`) so running strides (`wf_run.png`)
        # move in lockstep without kinking the central inter-knee lap apron (`ax < 0.075`) in `DeepSquat` (`wf_squat.png`)!
        t_ax_ext = min(max((ax - 0.075) / 0.035, 0.0), 1.0)
        s_ax_ext = t_ax_ext * t_ax_ext * (3.0 - 2.0 * t_ax_ext)
        z_bot_lim = (g2_zmin - 0.020) * (1.0 - s_ax_ext) + (g2_zmin - 0.110) * s_ax_ext
        z_bot_full = (g2_zmin + 0.008) * (1.0 - s_ax_ext) + (g2_zmin - 0.065) * s_ax_ext
        if not (z_bot_lim < pz < g2_zmax + 0.015):
            continue
        pz_q = max(pz, g2_zmin + 0.008)
        x_lim = _g2_x_lim(pz_q)
        ramp_w = 0.048 if pz_q > ua_z - 0.18 else 0.026
        if ax > x_lim + ramp_w:
            continue
        if ax < 0.048 and float(p.y) < sp_y - 0.02 and pz > nk_z - 0.165:
            continue
        loc, _, fi, dist = bvh_g2.find_nearest((float(p.x), float(p.y), pz_q))
        if loc is None or fi is None or dist > 0.060:
            continue
        t_lat = min(max((ax - (x_lim - 0.012)) / ramp_w, 0.0), 1.0)
        t_bot = min(max((z_bot_full - pz) / max(z_bot_full - z_bot_lim, 0.025), 0.0), 1.0)
        w_sync = (1.0 - t_lat * t_lat * (3.0 - 2.0 * t_lat)) * (1.0 - t_bot * t_bot * (3.0 - 2.0 * t_bot))
        if w_sync <= 1e-4:
            continue
        if out_sync_weights is not None:
            out_sync_weights[v1.index] = float(w_sync)
        i0, i1, i2 = g2_tris[int(fi)]
        b0, b1, b2 = _bary_tri_w(loc, g2_pts[i0], g2_pts[i1], g2_pts[i2])
        tgt_w: dict[str, float] = {}
        for idx_b, bw in ((i0, b0), (i1, b1), (i2, b2)):
            for bn, wv in g2_w[idx_b].items():
                if not bn.lower().startswith(arm_stems):
                    tgt_w[bn] = tgt_w.get(bn, 0.0) + wv * bw
        if not tgt_w:
            continue
        cur_w = {g1_vgn[g.group]: float(g.weight) for g in v1.groups if g.weight > 1e-5}
        comb: dict[str, float] = {}
        for k in set(cur_w) | set(tgt_w):
            val = cur_w.get(k, 0.0) * (1.0 - w_sync) + tgt_w.get(k, 0.0) * w_sync
            if val > 1e-5:
                comb[k] = val
        top8 = sorted(comb.items(), key=lambda kv: -kv[1])[:8]
        tw8 = sum(val for _, val in top8)
        if tw8 <= 1e-6:
            continue
        for g in list(v1.groups):
            host_g01.vertex_groups[g.group].remove([v1.index])
        ua_new = 0.0
        for bn, val in top8:
            wn = val / tw8
            _vg1(bn).add([v1.index], wn, 'REPLACE')
            if bn.lower().startswith('upperarm'):
                ua_new += wn
        if w_sync >= 0.99:
            max_ua_diff = max(max_ua_diff, ua_new)
        synced += 1
    print(f'  [g01<-g02 LBS sync] synced {synced} covered g01 verts 1:1 with g02 (z={g2_zmin:.2f}..{g2_zmax:.2f}, max covered upperarm diff={max_ua_diff:.4f})', flush=True)
    return synced, max_ua_diff


def tailor_g01_proximal_sleeves(g01, b_master, jpos: dict[str, Vector]) -> None:
    """Tailor baggy proximal deltoid/scye sleeve puff (`0.175<|x|<0.295, z>1.38`) smoothly to `<= r_skin + 9.5 mm`."""
    sp_x = float(jpos['pelvis'].x)
    b_master.data.calc_loop_triangles()
    bm_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw = b_master.matrix_world
    g1_b = g01.data.shape_keys.key_blocks['Basis']
    for bnm in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        gkb = g01.data.shape_keys.key_blocks.get(bnm)
        bkb = b_master.data.shape_keys.key_blocks.get(bnm) if b_master.data.shape_keys else None
        if gkb is None or bkb is None:
            continue
        bvh_b = BVHTree.FromPolygons([(b_mw @ pt.co)[:] for pt in bkb.data], bm_tr, all_triangles=True)
        for vi in range(len(g01.data.vertices)):
            p0 = g1_b.data[vi].co
            ax_s = abs(float(p0.x) - sp_x)
            if 0.175 < ax_s < 0.295 and float(p0.z) > 1.38:
                sd = 'l' if float(p0.x) >= sp_x else 'r'
                ua_s, la_s = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}']
                ax_u = la_s - ua_s
                u_s = float((p0 - ua_s).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
                if -0.15 < u_s < 0.62:
                    p_cur = gkb.data[vi].co
                    c_s = ua_s + ax_u * min(max(u_s, 0.0), 1.0)
                    rv = p_cur - c_s
                    if rv.length > 0.025:
                        rd = rv.normalized()
                        hb = bvh_b.ray_cast(c_s + rd * 0.22, -rd, 0.21)[0]
                        if hb is not None:
                            r_sk = float((hb - c_s).dot(rd))
                            # Preserve generous heavy-build (`F100`/`F050`) bicep room for `-21°` RelaxedStand flexion!
                            r_pad = 0.0235 if 'F100' in bnm else (0.0170 if 'F050' in bnm else 0.0110)
                            r_fl = 0.0210 if 'F100' in bnm else (0.0145 if 'F050' in bnm else 0.0085)
                            r_cap = r_sk + r_pad
                            if rv.length > r_cap:
                                ws = min(max((ax_s - 0.175) / 0.030, 0.0), 1.0) * (
                                    1.0 - min(max((u_s - 0.35) / 0.27, 0.0), 1.0)
                                )
                                r_new = max(r_sk + r_fl, rv.length * (1.0 - 0.85 * ws) + r_cap * (0.85 * ws))
                                gkb.data[vi].co = c_s + rd * r_new
                                if bnm == 'Basis':
                                    g01.data.vertices[vi].co = gkb.data[vi].co.copy()
    g01.data.update()


def enclose_boot_outsole_and_instep(boot_obj, b_posed, jpos: dict[str, Vector]) -> None:
    """Match dorsal instep Z to `b_posed` and flatten toe-rocker outsole gap to `z=0.0` (`0` bare toes below sole!)."""
    sp_x, z_ft = float(jpos['pelvis'].x), float(jpos['foot_l'].z)
    b_fb = np.array([(b_posed.matrix_world @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    g_p0 = np.array([v.co[:] for v in boot_obj.data.vertices], dtype=np.float64)
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        fy = float(jpos[f'foot_{sd}'].y)
        bm_f = ((b_fb[:, 0] >= sp_x) == is_l) & (b_fb[:, 2] <= z_ft + 0.02) & (b_fb[:, 1] < fy - 0.015)
        sm_f = ((g_p0[:, 0] >= sp_x) == is_l) & (g_p0[:, 2] <= z_ft + 0.02) & (g_p0[:, 1] < fy - 0.015)
        if np.any(bm_f) and np.any(sm_f):
            sz_b = float(np.clip((float(np.percentile(b_fb[bm_f, 2], 98)) + 0.0085) / max(float(np.percentile(g_p0[sm_f, 2], 98)), 0.04), 1.05, 1.20))
            for vi in np.flatnonzero((g_p0[:, 0] >= sp_x) == is_l):
                if g_p0[vi, 2] < z_ft + 0.085:
                    wz = 1.0 - min(max((g_p0[vi, 2] - (z_ft + 0.02)) / 0.065, 0.0), 1.0)
                    boot_obj.data.vertices[vi].co.z = max(0.0, float(g_p0[vi, 2]) * (1.0 + (sz_b - 1.0) * wz))
    min_z = min(v.co.z for v in boot_obj.data.vertices)
    for v in boot_obj.data.vertices:
        z_n = v.co.z - min_z
        # Flatten upturned toe-rocker & inner arch gap cleanly down to `z=0.000` so bare MetaHuman toes never poke underneath
        v.co.z = max(0.0, z_n - 0.0085 * max(0.0, 1.0 - z_n / 0.040))
    boot_obj.data.update()


def build_torso_only_morph_body(b_master, jpos: dict[str, Vector]):
    """Duplicate `b_master` with ALL shape keys intact, stripping lateral A-pose arm shafts so cloaks never grow shoulder wings."""
    dup = b_master.copy()
    dup.data = b_master.data.copy()
    dup.name = '_b_master_torso_morphs'
    bpy.context.collection.objects.link(dup)
    sp_x = float(jpos['pelvis'].x)
    ua_x = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    ua_z = float(jpos['upperarm_l'].z)
    mw = dup.matrix_world
    arm_gids = {vg.index for vg in dup.vertex_groups if vg.name.lower().startswith(('lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'wrist'))}
    drop_vi: set[int] = set()
    for v in dup.data.vertices:
        pw = mw @ v.co
        if (abs(float(pw.x) - sp_x) > ua_x + 0.042 and float(pw.z) < ua_z + 0.075) or sum(g.weight for g in v.groups if g.group in arm_gids) >= 0.35:
            drop_vi.add(v.index)
    # Delete arm faces while keeping shape keys intact via EDIT-mode bmesh? Actually `bmesh.from_mesh` strips shape keys;
    # instead collapse lateral arm vertices onto the nearest shoulder-cap anchor across Basis + all shape keys (0 face-loss)!
    if drop_vi and dup.data.shape_keys is not None:
        b_kb = dup.data.shape_keys.key_blocks['Basis']
        keep_ids = [i for i in range(len(dup.data.vertices)) if i not in drop_vi and abs(float((mw @ b_kb.data[i].co).x) - sp_x) <= ua_x + 0.042]
        if keep_ids:
            k_pts = np.array([(mw @ b_kb.data[i].co)[:] for i in keep_ids], dtype=np.float64)
            # Map each dropped arm vertex to the nearest torso/deltoid vertex so KD-tree morph lookup NEVER sees expanded arms
            src_map: dict[int, int] = {}
            for vi in drop_vi:
                pw = np.array((mw @ b_kb.data[vi].co)[:], dtype=np.float64)
                src_map[vi] = keep_ids[int(np.argmin(np.sum((k_pts - pw) ** 2, axis=1)))]
            for kb in dup.data.shape_keys.key_blocks:
                for vi, ki in src_map.items():
                    kb.data[vi].co = kb.data[ki].co.copy()
            for vi, ki in src_map.items():
                dup.data.vertices[vi].co = b_kb.data[ki].co.copy()
            dup.data.update()
    return dup


def drape_cloak_shoulder_overhang(ck, host_g02, jpos: dict[str, Vector], *, vert_limit: int | None = None) -> None:
    """Softly roll outer cloak shoulder corners (`ax > g02_sh_x + 1.2 cm`) down around the rounded deltoid slope across ALL 9 builds."""
    if ck is None or ck.data.shape_keys is None or host_g02.data.shape_keys is None:
        return
    sp_x, ua_z = float(jpos['pelvis'].x), float(jpos['upperarm_l'].z)
    n_lim = min(len(ck.data.vertices), vert_limit) if vert_limit is not None else len(ck.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_lim)]
    for e in ck.data.edges:
        if e.vertices[0] < n_lim and e.vertices[1] < n_lim:
            adj[e.vertices[0]].append(e.vertices[1])
            adj[e.vertices[1]].append(e.vertices[0])
    b_ck = ck.data.shape_keys.key_blocks['Basis']
    for kb in ck.data.shape_keys.key_blocks:
        kb2 = host_g02.data.shape_keys.key_blocks.get(kb.name)
        if kb2 is None:
            continue
        sh_xs = [abs(float(pt.co.x) - sp_x) for pt in kb2.data if float(pt.co.z) > ua_z - 0.08]
        x_sh = float(np.percentile(sh_xs, 97)) if sh_xs else 0.215
        is_heavy = ('F100' in kb.name) or ('F050' in kb.name)
        x_cut = x_sh + (0.008 if is_heavy else 0.012)
        disp = np.zeros((n_lim, 3), dtype=np.float64)
        for vi in range(n_lim):
            p0, pv = b_ck.data[vi].co, kb.data[vi].co
            ax = abs(float(pv.x) - sp_x)
            if ax > x_cut and float(p0.z) > ua_z - 0.16:
                over = ax - x_cut
                tz = min(max((float(p0.z) - (ua_z - 0.16)) / 0.14, 0.0), 1.0)
                wz = tz * tz * (3.0 - 2.0 * tz)
                sgn = 1.0 if float(pv.x) >= sp_x else -1.0
                # Gently tuck boxy horizontal wing flare & curve outer shoulder cap downward with gravity (stronger on F050/F100!)
                dx_in = -sgn * min(over * (0.86 if is_heavy else 0.60), 0.145 if is_heavy else 0.065) * wz
                dz_dn = -min(over * (0.76 if is_heavy else 0.58), 0.060 if is_heavy else 0.042) * wz
                disp[vi, 0], disp[vi, 2] = dx_in, dz_dn
        if np.any(np.abs(disp) > 1e-5):
            sm = disp.copy()
            for it_d in range(6):
                nxt = sm.copy()
                for vi in range(n_lim):
                    if adj[vi] and float(b_ck.data[vi].co.z) > ua_z - 0.22:
                        bl = 0.45 * sm[vi] + 0.55 * sm[adj[vi]].mean(axis=0)
                        # Preserve peak pull-in on outer shoulder wings during first 3 passes so zero-neighbors never erase 85% of the drape!
                        nxt[vi] = np.where(np.abs(disp[vi]) > np.abs(bl), disp[vi], bl) if it_d < 3 else bl
                sm = nxt
            for vi in range(n_lim):
                if float(np.dot(sm[vi], sm[vi])) > 1e-10:
                    ax_v = abs(float(kb.data[vi].co.x) - sp_x)
                    t_out = min(max((ax_v - (x_sh - 0.002)) / 0.022, 0.0), 1.0)
                    w_out = t_out * t_out * (3.0 - 2.0 * t_out)
                    if w_out > 1e-4:
                        kb.data[vi].co += Vector((sm[vi] * w_out).tolist())
                        if kb.name == 'Basis':
                            ck.data.vertices[vi].co = kb.data[vi].co.copy()
    ck.data.update()


def separate_g05_double_wall(ren_o, jpos: dict[str, Vector], *, vert_limit: int | None = None, min_thick: float = 0.0055) -> int:
    """Keep every inward-facing `g05` cloak lining vertex strictly `>= min_thick` INSIDE the outer wool shell in 3D.

    Prevents clearance pushes from collapsing `g05_cloak_gate1`'s double-walled shoulders, hood base, and back pleats
    to zero thickness (which causes dark grey back-face patches on `NEW V2 CLAY BACK` and `NEW V2 PBR BACK`).
    """
    if ren_o is None or ren_o.data.shape_keys is None:
        return 0
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['spine_03'].y)
    ua_z = float(jpos['upperarm_l'].z)
    n_lim = min(len(ren_o.data.vertices), vert_limit) if vert_limit is not None else len(ren_o.data.vertices)
    ren_o.data.calc_loop_triangles()

    # Classify strictly inward-facing lining polys vs outward-facing exterior wool polys in 3D (handles vertical pleats AND upward shoulder caps!)
    in_v, out_v, out_tris, top_out_tris = set(), set(), [], []
    for lt in ren_o.data.loop_triangles:
        if any(vi >= n_lim for vi in lt.vertices):
            continue
        poly = ren_o.data.polygons[lt.polygon_index]
        c = poly.center
        tz = min(max((float(c.z) - (ua_z - 0.04)) / 0.14, 0.0), 1.0)
        out_dir = Vector((float(c.x) - sp_x, float(c.y) - sp_y, 0.75 * tz))
        if out_dir.length < 1e-4:
            continue
        dot_o = float(poly.normal.dot(out_dir.normalized()))
        if dot_o < -0.20:
            in_v.update(lt.vertices)
        elif dot_o > 0.12:
            out_v.update(lt.vertices)
            tri = [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            out_tris.append(tri)
            if float(c.z) > ua_z - 0.04 and float(poly.normal.z) > 0.18:
                top_out_tris.append(tri)
    pure_in = in_v - out_v
    if not pure_in or not out_tris:
        return 0

    fixed_basis = 0
    for kb in ren_o.data.shape_keys.key_blocks:
        if kb.name.startswith('rbf_'):
            continue
        pts = [pt.co[:] for pt in kb.data]
        bvh_o = BVHTree.FromPolygons(pts, out_tris, all_triangles=True)
        for vi in pure_in:
            n_in = ren_o.data.vertices[vi].normal
            if n_in.length < 1e-5:
                continue
            n_in = n_in.normalized()
            p = kb.data[vi].co
            hit = bvh_o.ray_cast(p - n_in * 0.025, n_in, 0.055)
            if hit[0] is not None and hit[1] is not None and float(hit[1].dot(n_in)) < -0.10:
                signed_in = float((p - hit[0]).dot(n_in))
                if signed_in < min_thick:
                    p_new = hit[0] + n_in * min_thick
                    if (p_new - p).length < 0.045:
                        kb.data[vi].co = p_new
                        if kb.name == 'Basis':
                            ren_o.data.vertices[vi].co = p_new.copy()
                            fixed_basis += 1
        # Second pass: full back + upper shoulder yoke rear-camera guarantee (`+Y -> -Y`, including upward-sloping shoulder caps!)
        bk_out_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in ren_o.data.loop_triangles
            if all(vi < n_lim for vi in lt.vertices)
            and float(ren_o.data.polygons[lt.polygon_index].center.y) > sp_y - 0.02
            and (
                float(ren_o.data.polygons[lt.polygon_index].normal.y) > 0.02
                or (float(ren_o.data.polygons[lt.polygon_index].center.z) > ua_z - 0.02 and float(ren_o.data.polygons[lt.polygon_index].normal.z) > 0.22)
            )
        ]
        bk_in_vs = {
            vi for lt in ren_o.data.loop_triangles
            if all(v < n_lim for v in lt.vertices)
            and float(ren_o.data.polygons[lt.polygon_index].normal.y) < -0.08
            and float(ren_o.data.polygons[lt.polygon_index].center.y) > sp_y - 0.02
            for vi in lt.vertices
        } - {
            vi for lt in ren_o.data.loop_triangles
            if all(v < n_lim for v in lt.vertices)
            and float(ren_o.data.polygons[lt.polygon_index].normal.y) > 0.20
            for vi in lt.vertices
            if float(ren_o.data.vertices[vi].normal.y) > 0.05
        }
        if bk_out_tris and bk_in_vs:
            bvh_bo = BVHTree.FromPolygons([pt.co[:] for pt in kb.data], bk_out_tris, all_triangles=True)
            for vi in bk_in_vs:
                p = kb.data[vi].co
                if float(p.z) > ua_z + 0.24:
                    continue
                ho = bvh_bo.ray_cast(Vector((p.x, sp_y + 0.85, p.z)), Vector((0.0, -1.0, 0.0)), 1.05)[0]
                if ho is None:
                    loc_n, _, _, d_n = bvh_bo.find_nearest(p[:])
                    if loc_n is not None and d_n < 0.065:
                        ho = loc_n
                if ho is not None and float(p.y) > float(ho.y) - min_thick:
                    yn = float(ho.y) - min_thick
                    if abs(yn - float(p.y)) < 0.075:
                        kb.data[vi].co.y = yn
                        if kb.name == 'Basis':
                            ren_o.data.vertices[vi].co.y = yn
                            fixed_basis += 1
            # Triangle-chord guarantee: pull ALL 3 vertices of any wide inner back triangle whose centroid or edge midpoint
            # still pokes behind the curved outer wool shoulder wall (`0` chord triangles on `wf_back_clay.png`!)
            bk_in_tris = [
                [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
                for lt in ren_o.data.loop_triangles
                if all(v < n_lim for v in lt.vertices)
                and float(ren_o.data.polygons[lt.polygon_index].normal.y) < -0.10
                and float(ren_o.data.polygons[lt.polygon_index].center.y) > sp_y - 0.02
                and float(ren_o.data.polygons[lt.polygon_index].center.z) <= ua_z + 0.24
            ]
            for _ in range(3):
                for t3 in bk_in_tris:
                    pts3 = [kb.data[vi].co for vi in t3]
                    samps = [(pts3[0] + pts3[1] + pts3[2]) / 3.0, 0.5 * (pts3[0] + pts3[1]), 0.5 * (pts3[1] + pts3[2]), 0.5 * (pts3[2] + pts3[0])]
                    for sp_t in samps:
                        ho_t = bvh_bo.ray_cast(Vector((sp_t.x, sp_y + 0.85, sp_t.z)), Vector((0.0, -1.0, 0.0)), 1.05)[0]
                        if ho_t is None:
                            ln_t, _, _, dn_t = bvh_bo.find_nearest(sp_t[:])
                            if ln_t is not None and dn_t < 0.065:
                                ho_t = ln_t
                        if ho_t is not None and float(sp_t.y) > float(ho_t.y) - (min_thick + 0.0015):
                            y_lim = float(ho_t.y) - (min_thick + 0.0015)
                            for vi in t3:
                                if float(kb.data[vi].co.y) > y_lim and abs(y_lim - float(kb.data[vi].co.y)) < 0.085:
                                    kb.data[vi].co.y = y_lim
                                    if kb.name == 'Basis':
                                        ren_o.data.vertices[vi].co.y = y_lim
                                        fixed_basis += 1
        # Third pass: top-down `-Z` shoulder-cap guarantee seating any inner lining vertex strictly below outer shoulder wool
        if top_out_tris:
            bvh_top = BVHTree.FromPolygons([pt.co[:] for pt in kb.data], top_out_tris, all_triangles=True)
            for vi in (pure_in | bk_in_vs):
                p = kb.data[vi].co
                if not ((ua_z - 0.02) <= float(p.z) <= (ua_z + 0.24)):
                    continue
                hz = bvh_top.ray_cast(Vector((p.x, p.y, ua_z + 0.45)), Vector((0.0, 0.0, -1.0)), 0.65)[0]
                if hz is not None and float(p.z) > float(hz.z) - min_thick:
                    zn = float(hz.z) - min_thick
                    if abs(zn - float(p.z)) < 0.065:
                        kb.data[vi].co.z = zn
                        if kb.name == 'Basis':
                            ren_o.data.vertices[vi].co.z = zn
                            fixed_basis += 1
    ren_o.data.update()
    print(f'  [g05 double-wall] seated {fixed_basis} inward lining verts >= {min_thick*1000:.1f} mm inside outer shell', flush=True)
    return fixed_basis


def fix_g02_rear_pit(g02, jpos: dict[str, Vector]) -> int:
    """Pop isolated `> 2.2 mm` inward Y-dimple pits on `g02` back wool panels cleanly to local surface plane."""
    if g02.data.shape_keys is None: return 0
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['spine_03'].y)
    adj: list[list[int]] = [[] for _ in range(len(g02.data.vertices))]
    for e in g02.data.edges: adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
    b0 = g02.data.shape_keys.key_blocks['Basis']; fixed = 0
    for kb in g02.data.shape_keys.key_blocks:
        if kb.name.startswith('rbf_'): continue
        for _ in range(4):
            upd = {}
            for vi, pt in enumerate(b0.data):
                if float(pt.co.y) > sp_y + 0.08 and 1.44 < float(pt.co.z) < 1.65 and abs(float(pt.co.x) - sp_x) < 0.175 and adj[vi]:
                    avg_y = sum(float(kb.data[nb].co.y) for nb in adj[vi]) / float(len(adj[vi]))
                    if avg_y - float(kb.data[vi].co.y) > 0.0022: upd[vi] = avg_y
            for vi, ny in upd.items():
                kb.data[vi].co.y = ny
                if kb.name == 'Basis': g02.data.vertices[vi].co.y = ny; fixed += 1
    g02.data.update()
    return fixed




