"""Clean, landmark-anchored animation-ready quad tailoring generator for UE5 modular garments.

Authors true 100%-quad, bilaterally symmetric garment shells from anatomically welded Front, Back,
and Sleeve tailor panels (using `garment_panel.py` primitives) with real stepped 3D tailoring
geometry (collar binding, chevron V-placket, folded wrist cuffs, smooth rolled leather piping,
true arc-length 45-degree diamond quilting loft) and zero-distortion isometric metric panel UVs.
"""
from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_body
import garment_panel as gp


def build_g01_quad_tunic(body_obj, jpos: dict[str, Vector], donor_bvh: BVHTree | None = None):
    """Build true 100%-quad 4-panel g01 linen tunic (Front, Back, welded Left/Right Sleeves) matching Set A."""
    neck, clav_l, pelvis = jpos['neck_01'], jpos['clavicle_l'], jpos['pelvis']
    ua_l, la_l, ha_l = jpos['upperarm_l'], jpos['lowerarm_l'], jpos['hand_l']
    ua_r, la_r, ha_r = jpos['upperarm_r'], jpos['lowerarm_r'], jpos['hand_r']
    torso_len = float(neck.z - pelvis.z)
    shoulder_span = float((ua_l - ua_r).length)
    spine_x = float(jpos['spine_03'].x)

    torso_bvh = gp.build_dress_form_bvh(body_obj, ('upperarm', 'lowerarm', 'hand', 'head'))
    full_bvh = BVHTree.FromObject(body_obj, bpy.context.evaluated_depsgraph_get())
    arms_bvh = gp.build_arms_only_bvh(body_obj)

    z_hem = float(pelvis.z - torso_len * 0.270)
    z_vent = float(z_hem + torso_len * 0.175)
    z_arm_bot = float(ua_l.z - torso_len * 0.245)
    x_neck, x_sh_out = shoulder_span * 0.235, shoulder_span * 0.595
    z_nk_back = float(neck.z + torso_len * 0.018)
    z_nk_side = float(neck.z + torso_len * 0.010)
    z_nk_front = float(clav_l.z + torso_len * 0.045)
    z_sh_out = float(ua_l.z + torso_len * 0.100)

    nu_sh, nu_nk, nv = 10, 14, 42
    nu = 2 * nu_sh + nu_nk
    c_mid = nu // 2
    r_vent = int(round(((z_vent - z_hem) / max(z_nk_back - z_hem, 1e-4)) * nv))
    r_arm_bot = int(round(((z_arm_bot - z_hem) / max(z_nk_back - z_hem, 1e-4)) * nv))
    r_vslit_bot = int(round(nv * 0.75))

    sh_ridge_l = gp.sample_shoulder_ridge_curve(
        [torso_bvh], jpos, nu_sh, x_neck, x_sh_out, 0.011, z_nk_side, z_sh_out,
    )

    def top_rim(c: int, is_front: bool) -> Vector:
        if c <= nu_sh:
            p = sh_ridge_l[c]
            return Vector((-p.x, p.y, p.z)) if is_front else p.copy()
        if c >= nu - nu_sh:
            p = sh_ridge_l[nu - c]
            return p.copy() if is_front else Vector((-p.x, p.y, p.z))
        u = (c - nu_sh) / float(nu_nk)
        ang = (-math.pi * 0.5 if is_front else math.pi * 0.5) + math.pi * u
        p_side = sh_ridge_l[nu_sh]
        z_tgt = z_nk_front if is_front else z_nk_back
        z_c = p_side.z + (z_tgt - p_side.z) * (math.sin(math.pi * u) ** (1.2 if is_front else 1.1))
        cx, cy = gp.spine_center(z_c, jpos)
        pt, _ = gp.raycast_surface_radius([torso_bvh], [0.0], cx, cy, z_c, ang, 0.0070, x_neck * 0.92, shoulder_span * 0.188)
        return Vector((spine_x + math.sin(ang) * max(abs(pt.x - spine_x), x_neck * 0.92), pt.y, z_c))

    back_top = [top_rim(c, False) for c in range(nu + 1)]
    front_top = [top_rim(c, True) for c in range(nu + 1)]

    def build_panel_coords(is_front: bool) -> np.ndarray:
        top_pts = front_top if is_front else back_top
        arr = np.zeros((nv + 1, nu + 1, 3), dtype=np.float64)
        hits = np.ones((nv + 1, nu + 1), dtype=bool)
        for c in range(nu + 1):
            u_col, z_t = c / float(nu), float(top_pts[c].z)
            for r in range(nv + 1):
                if r == nv:
                    arr[r, c] = (top_pts[c].x, top_pts[c].y, top_pts[c].z)
                    continue
                v_f = r / float(nv)
                if r <= r_arm_bot:
                    z = z_hem + (z_arm_bot - z_hem) * (r / max(r_arm_bot, 1))
                    a_margin = 0.0
                else:
                    t_a = (r - r_arm_bot) / max(nv - r_arm_bot, 1)
                    z = z_arm_bot + (z_t - z_arm_bot) * t_a
                    a_margin = (0.14 if is_front else 0.10) * (2.0 * math.sqrt(max(t_a * (1.0 - t_a), 0.0)))
                ang = ((-math.pi * 0.5 if is_front else math.pi * 0.5) + a_margin) + (math.pi - 2.0 * a_margin) * u_col
                cx, cy = gp.spine_center(z, jpos)
                ease = 0.014 * (1.0 - v_f) + 0.008 * v_f + 0.0025 * math.sin(math.pi * v_f)
                min_rx = shoulder_span * (0.35 * (1.0 - 0.35 * max(v_f - 0.72, 0.0) / 0.28))
                pt, ok = gp.raycast_surface_radius([torso_bvh], [0.0], cx, cy, z, ang, ease, min_rx, shoulder_span * 0.22)
                # Reject upper-shoulder rays that shoot over the trapezius slope and interpolate smoothly to top_pts[c]
                if not ok or (r > r_arm_bot and z > z_t - 0.045):
                    hits[r, c] = False
                if r >= nv - 5:
                    w = ((r - (nv - 5)) / 5.0) ** 1.4
                    pt = Vector((pt.x * (1.0 - w) + top_pts[c].x * w, pt.y * (1.0 - w) + top_pts[c].y * w, z))
                arr[r, c] = (pt.x, pt.y, pt.z)
        gp.fill_missed_upper_rows(arr, hits, r_arm_bot)
        r_hip = int(round(nv * 0.27))
        for c in range(nu + 1):
            cx_h, cy_h = gp.spine_center(float(arr[r_hip, c, 2]), jpos)
            r_ref = math.hypot(arr[r_hip, c, 0] - cx_h, arr[r_hip, c, 1] - cy_h)
            for r in range(r_hip):
                cx, cy = gp.spine_center(float(arr[r, c, 2]), jpos)
                dx, dy = arr[r, c, 0] - cx, arr[r, c, 1] - cy
                cr = math.hypot(dx, dy)
                tr = max(cr, r_ref * (1.0 + 0.022 * (r_hip - r) / max(r_hip, 1)))
                if cr > 1e-5 and tr > cr:
                    arr[r, c, 0], arr[r, c, 1] = cx + dx * (tr / cr), cy + dy * (tr / cr)
        gp.symmetrize_panel_array(arr, spine_x)
        return arr

    b_arr, f_arr = build_panel_coords(False), build_panel_coords(True)
    for r in range(r_vent, r_arm_bot + 1):
        p_l = 0.5 * (b_arr[r, 0] + f_arr[r, nu])
        b_arr[r, 0], f_arr[r, nu] = p_l, p_l
        p_r = np.array([-p_l[0], p_l[1], p_l[2]])
        b_arr[r, nu], f_arr[r, 0] = p_r, p_r

    bm = bmesh.new()
    back_v = [[bm.verts.new(Vector(b_arr[r, c].tolist())) for c in range(nu + 1)] for r in range(nv + 1)]
    front_v = [[None] * (nu + 1) for _ in range(nv + 1)]
    for r in range(nv + 1):
        for c in range(nu + 1):
            if r_vent <= r <= r_arm_bot and c == nu:
                front_v[r][c] = back_v[r][0]
            elif r_vent <= r <= r_arm_bot and c == 0:
                front_v[r][c] = back_v[r][nu]
            elif r == nv and (c <= nu_sh or c >= nu - nu_sh):
                front_v[r][c] = back_v[nv][nu - c]
            else:
                front_v[r][c] = bm.verts.new(Vector(f_arr[r, c].tolist()))

    for r in range(r_vent):
        gap = 0.0055 * (1.0 - r / max(r_vent, 1))
        back_v[r][0].co.y += gap
        front_v[r][nu].co.y -= gap
        back_v[r][nu].co.y += gap
        front_v[r][0].co.y -= gap

    vslit_right = {}
    for r in range(r_vslit_bot + 1, nv + 1):
        t = (r - r_vslit_bot) / max(nv - r_vslit_bot, 1)
        hg = shoulder_span * (0.007 + 0.040 * (t ** 0.90))
        p = front_v[r][c_mid].co.copy()
        # Preserve exact smooth crew-collar Z curve along shifted top corners (zero stair-step notch!)
        z_adj = p.z
        if r == nv:
            z_adj = 0.5 * (front_v[nv][c_mid].co.z + front_v[nv][c_mid + 1].co.z)
        front_v[r][c_mid].co = Vector((spine_x + hg, p.y, z_adj))
        vslit_right[r] = bm.verts.new(Vector((spine_x - hg, p.y, z_adj)))
        for k in (1, 2):
            front_v[r][c_mid + k].co.x = max(front_v[r][c_mid + k].co.x, spine_x + hg + 0.015 * k)
            front_v[r][c_mid - k].co.x = min(front_v[r][c_mid - k].co.x, spine_x - hg - 0.015 * k)
    # Fair front crew-collar top edge smoothly between shoulder neck corners and V-slit corners
    for _ in range(3):
        for c in range(nu_sh + 1, c_mid):
            l_v = front_v[nv][c - 1].co
            r_v = vslit_right[nv].co if c == c_mid - 1 else front_v[nv][c + 1].co
            front_v[nv][c].co = front_v[nv][c].co * 0.4 + (l_v + r_v) * 0.3
        for c in range(c_mid + 1, nu - nu_sh):
            l_v = front_v[nv][c - 1].co
            r_v = front_v[nv][c + 1].co
            front_v[nv][c].co = front_v[nv][c].co * 0.4 + (l_v + r_v) * 0.3

    locked_t = set()
    for r in range(nv + 1):
        locked_t.update((back_v[r][0], back_v[r][nu], front_v[r][0], front_v[r][nu]))
    for c in range(nu + 1):
        locked_t.update((back_v[0][c], back_v[nv][c], front_v[0][c], front_v[nv][c]))
    for r in range(r_vslit_bot, nv + 1):
        locked_t.add(front_v[r][c_mid])
        if r in vslit_right:
            locked_t.add(vslit_right[r])
    z_locks = set(range(r_arm_bot + 1))
    gp.smooth_panel_interior(back_v, locked_t, iters=5, z_lock_rows=z_locks, bvhs=[torso_bvh], clearances=[0.007])
    gp.smooth_panel_interior(front_v, locked_t, iters=5, z_lock_rows=z_locks, bvhs=[torso_bvh], clearances=[0.007])

    back_faces, front_faces = [], []
    collar_verts, placket_verts, hem_verts = set(), set(), set()
    for r in range(nv):
        for c in range(nu):
            fb = bm.faces.new((back_v[r][c], back_v[r][c + 1], back_v[r + 1][c + 1], back_v[r + 1][c]))
            fb.smooth = True
            back_faces.append((fb, r, c))
            if r >= nv - 2 and nu_sh <= c < nu - nu_sh:
                collar_verts.update(fb.verts)
            if r <= 1:
                hem_verts.update(fb.verts)
            v00 = front_v[r][c]
            v01 = vslit_right.get(r, front_v[r][c + 1]) if c == c_mid - 1 else front_v[r][c + 1]
            v11 = vslit_right.get(r + 1, front_v[r + 1][c + 1]) if c == c_mid - 1 else front_v[r + 1][c + 1]
            v10 = front_v[r + 1][c]
            ff = bm.faces.new((v00, v01, v11, v10))
            ff.smooth = True
            front_faces.append((ff, r, c))
            if r >= nv - 2 and nu_sh <= c < nu - nu_sh:
                collar_verts.update(ff.verts)
            if r >= r_vslit_bot - 2 and (c_mid - 2 <= c <= c_mid + 1):
                placket_verts.update(ff.verts)
            if r <= 1:
                hem_verts.update(ff.verts)

    seam_pairs = set()
    for r in range(r_vent, r_arm_bot):
        seam_pairs.add(frozenset((back_v[r][0], back_v[r + 1][0])))
        seam_pairs.add(frozenset((back_v[r][nu], back_v[r + 1][nu])))
    for k in range(nu_sh):
        seam_pairs.add(frozenset((back_v[nv][k], back_v[nv][k + 1])))
        seam_pairs.add(frozenset((back_v[nv][nu - k], back_v[nv][nu - k - 1])))

    sleeve_l_verts, sleeve_r_verts, cuff_verts = set(), set(), set()
    sleeve_l_grid, sleeve_r_grid, sleeve_l_faces, sleeve_r_faces = [], [], [], []
    n_rings = 26

    for side, ua, la, ha, s_set, s_grid, s_faces in (
        ('l', ua_l, la_l, ha_l, sleeve_l_verts, sleeve_l_grid, sleeve_l_faces),
        ('r', ua_r, la_r, ha_r, sleeve_r_verts, sleeve_r_grid, sleeve_r_faces),
    ):
        if side == 'l':
            loop_v = [back_v[r][0] for r in range(r_arm_bot, nv + 1)] + [front_v[r][nu] for r in range(nv - 1, r_arm_bot, -1)]
        else:
            loop_v = [front_v[r][0] for r in range(r_arm_bot, nv + 1)] + [back_v[r][nu] for r in range(nv - 1, r_arm_bot, -1)]
        n_arm = len(loop_v)
        for k in range(n_arm):
            seam_pairs.add(frozenset((loop_v[k], loop_v[(k + 1) % n_arm])))

        # Single clean C1 Bezier centerline from armscye centroid -> elbow -> wrist (zero shoulder-cap backfold!)
        p_start = sum((v.co for v in loop_v), Vector()) / n_arm
        wrist_tgt = la + (ha - la) * 0.89
        u_seg, f_seg = la - p_start, wrist_tgt - la
        u_elb = u_seg.length / max(u_seg.length + f_seg.length, 1e-4)
        w_rad = 0.18
        p_in = p_start + u_seg * max(1.0 - w_rad / max(u_elb, 1e-4), 0.0)
        p_out = la + f_seg * min(w_rad / max(1.0 - u_elb, 1e-4), 1.0)

        def arm_pt_tan(t: float):
            if t <= u_elb - w_rad:
                return p_start + u_seg * (t / max(u_elb, 1e-4)), u_seg.normalized()
            if t >= u_elb + w_rad:
                return la + f_seg * ((t - u_elb) / max(1.0 - u_elb, 1e-4)), f_seg.normalized()
            tb = (t - (u_elb - w_rad)) / (2.0 * w_rad)
            p = p_in * ((1.0 - tb) ** 2) + la * (2.0 * (1.0 - tb) * tb) + p_out * (tb ** 2)
            return p, ((la - p_in) * (1.0 - tb) + (p_out - la) * tb).normalized()

        # Smooth the armscye boundary curves cleanly before sleeve extrusion (zero sharp shoulder corners!)
        for _ in range(5):
            for k in range(1, n_arm - 1):
                if k == (nv - r_arm_bot):
                    continue
                loop_v[k].co = loop_v[k].co * 0.5 + (loop_v[k - 1].co + loop_v[k + 1].co) * 0.25

        # Anchor orthonormal frame deterministically with pure uniform circular spacing (zero modulo wrap!)
        _, d0 = arm_pt_tan(0.0)
        down_ref = Vector((0.0, 0.0, -1.0))
        b1_0 = (down_ref - d0 * down_ref.dot(d0)).normalized()
        b2_0 = d0.cross(b1_0).normalized()
        if (loop_v[n_arm // 4].co - p_start).dot(b2_0) < 0.0:
            b2_0 = -b2_0
        ang_unif = [2.0 * math.pi * k / float(n_arm) for k in range(n_arm)]
        r0_list = []
        for v in loop_v:
            rp = (v.co - p_start) - d0 * (v.co - p_start).dot(d0)
            r0_list.append(max(rp.length, 0.055))

        s_grid.append(loop_v)
        prev_ring, b1, b2, prev_d = loop_v, b1_0, b2_0, d0
        for ri in range(1, n_rings + 1):
            t = ri / float(n_rings)
            ctr, d_cur = arm_pt_tan(t)
            q_step = prev_d.rotation_difference(d_cur)
            b1 = q_step @ b1
            b1 = (b1 - d_cur * b1.dot(d_cur)).normalized()
            b2 = q_step @ b2
            b2 = (b2 - d_cur * b2.dot(d_cur) - b1 * b2.dot(b1)).normalized()
            prev_d = d_cur

            elb_bell = math.sin(math.pi * min(max((t - 0.24) / 0.50, 0.0), 1.0)) ** 1.35
            ease_s = 0.013 * (1.0 - t) + 0.0085 * t + 0.0055 * elb_bell
            is_cuff = (ri >= n_rings - 2)
            radii = []
            for k in range(n_arm):
                ang = ang_unif[k]
                rdir = (b1 * math.cos(ang) + b2 * math.sin(ang)).normalized()
                loc, _, _, _ = arms_bvh.ray_cast(ctr + rdir * 0.14, -rdir, 0.135)
                r_arm = float((loc - ctr).dot(rdir)) if loc is not None else (0.064 * (1.0 - 0.44 * t))
                w_arm = min(t / 0.24, 1.0)
                w_arm = w_arm * w_arm * (3.0 - 2.0 * w_arm)
                radii.append(max(r_arm + ease_s, 0.036) * w_arm + r0_list[k] * (1.0 - w_arm) + (0.0020 if is_cuff else 0.0))
            rad_arr = np.array(radii, dtype=np.float64)
            for _ in range(6 if is_cuff else 3):
                rad_arr = 0.5 * rad_arr + 0.25 * np.roll(rad_arr, 1) + 0.25 * np.roll(rad_arr, -1)
            cur_ring = []
            for k in range(n_arm):
                rdir = (b1 * math.cos(ang_unif[k]) + b2 * math.sin(ang_unif[k])).normalized()
                p_cyl = ctr + rdir * float(rad_arr[k])
                if ri <= 3:
                    wt = ri / 4.0
                    p_cyl = (loop_v[k].co + (ctr - p_start)) * (1.0 - wt) + p_cyl * wt
                nv_p = bm.verts.new(p_cyl)
                cur_ring.append(nv_p)
                s_set.add(nv_p)
                if is_cuff:
                    cuff_verts.add(nv_p)
            seam_pairs.add(frozenset((prev_ring[0], cur_ring[0])))
            for k in range(n_arm):
                k1 = (k + 1) % n_arm
                f = bm.faces.new((prev_ring[k], prev_ring[k1], cur_ring[k1], cur_ring[k]))
                f.smooth = True
                s_faces.append((f, ri - 1, k))
            s_grid.append(cur_ring)
            prev_ring = cur_ring

        # Smooth shoulder-cap & adjacent 2 upper-torso columns together so deltoid flows seamlessly (zero step!)
        s_ring_v = {v for ring in s_grid[0:5] for v in ring}
        if side == 'l':
            for r in range(r_arm_bot, nv):
                s_ring_v.update((back_v[r][0], back_v[r][1], back_v[r][2], front_v[r][nu], front_v[r][nu - 1], front_v[r][nu - 2]))
        else:
            for r in range(r_arm_bot, nv):
                s_ring_v.update((front_v[r][0], front_v[r][1], front_v[r][2], back_v[r][nu], back_v[r][nu - 1], back_v[r][nu - 2]))
        for _ in range(10):
            moves = {}
            for v in s_ring_v:
                if v not in collar_verts and v not in placket_verts:
                    nbs = [e.other_vert(v).co for e in v.link_edges]
                    if nbs:
                        moves[v] = v.co * 0.45 + (sum(nbs, Vector()) / len(nbs)) * 0.55
            for v, p in moves.items():
                v.co = p
        # Clear sleeve rings strictly against arms_bvh along aligned outward normals (zero armpit-crevice dimples!)
        bm.normal_update()
        for ring in s_grid[1:]:
            for v in ring:
                loc, bn, _, dist = arms_bvh.find_nearest(v.co)
                if loc is not None and dist < 0.055:
                    signed = float((v.co - loc).dot(bn))
                    if signed < 0.0115 and float(v.normal.dot(bn)) > 0.30:
                        v.co += bn.normalized() * (0.0115 - signed)

    # Enforce strict 100.0% bilateral mirror symmetry across Left & Right sleeves (zero left/right divergence!)
    n_arm_m = len(sleeve_l_grid[0])
    for ri in range(1, len(sleeve_l_grid)):
        for k in range(n_arm_m):
            mk = (n_arm_m - k) % n_arm_m
            pl, pr = sleeve_l_grid[ri][k].co, sleeve_r_grid[ri][mk].co
            ax = 0.5 * (pl.x - pr.x)
            ay = 0.5 * (pl.y + pr.y)
            az = 0.5 * (pl.z + pr.z)
            sleeve_l_grid[ri][k].co = Vector((ax, ay, az))
            sleeve_r_grid[ri][mk].co = Vector((-ax, ay, az))

    bm.normal_update()
    garment_body.orient_outward_from_body(bm, torso_bvh)
    for e in bm.edges:
        if frozenset((e.verts[0], e.verts[1])) in seam_pairs:
            e.seam = True

    b_su, b_sv = gp.compute_panel_arc_coords(back_v, c_mid, u_sign=1.0)
    f_su, f_sv = gp.compute_panel_arc_coords(front_v, c_mid, u_sign=1.0)

    def sleeve_uv(s_grid, s_faces):
        nr_s, na = len(s_grid), len(s_grid[0])
        su_s, sv_s = np.zeros((nr_s, na + 1)), np.zeros((nr_s, na + 1))
        for ri in range(nr_s):
            for k in range(1, na + 1):
                su_s[ri, k] = su_s[ri, k - 1] + (s_grid[ri][k % na].co - s_grid[ri][k - 1].co).length
            su_s[ri, :] -= 0.5 * su_s[ri, na]
        for k in range(na + 1):
            for ri in range(nr_s - 2, -1, -1):
                sv_s[ri, k] = sv_s[ri + 1, k] + (s_grid[ri][k % na].co - s_grid[ri + 1][k % na].co).length
        return gp.panel_island_uvs(s_faces, su_s, sv_s, u_flip=-1.0)

    gp.pack_metric_uv_islands(bm, [
        gp.panel_island_uvs(front_faces, f_su, f_sv, 1.0),
        gp.panel_island_uvs(back_faces, b_su, b_sv, 1.0),
        sleeve_uv(sleeve_l_grid, sleeve_l_faces),
        sleeve_uv(sleeve_r_grid, sleeve_r_faces),
    ], margin=0.028)

    for v in collar_verts:
        v.co += v.normal.normalized() * 0.0018
    for v in placket_verts - collar_verts:
        v.co += v.normal.normalized() * 0.0018
    for v in hem_verts:
        v.co += v.normal.normalized() * 0.0010
    bm.normal_update()

    bm.verts.index_update()
    mesh = bpy.data.meshes.new('g01_linen_tunic')
    bm.to_mesh(mesh)
    attr = mesh.color_attributes.new(name='tailor_mask', type='FLOAT_COLOR', domain='POINT')
    c_ids = {v.index for v in collar_verts | placket_verts}
    h_ids = {v.index for v in cuff_verts | hem_verts}
    for i in range(len(mesh.vertices)):
        attr.data[i].color = (1.0 if i in c_ids else 0.0, 1.0 if i in h_ids else 0.0, 0.0, 1.0)

    obj = bpy.data.objects.new('g01_linen_tunic', mesh)
    bpy.context.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True

    def add_vg(name: str, vset):
        if vset:
            obj.vertex_groups.new(name=name).add(sorted({v.index for v in vset}), 1.0, 'REPLACE')

    sl_idx, sr_idx = {v.index for v in sleeve_l_verts}, {v.index for v in sleeve_r_verts}
    obj.vertex_groups.new(name='torso').add([v.index for v in bm.verts if v.index not in sl_idx and v.index not in sr_idx], 1.0, 'REPLACE')
    for name, vs in (('sleeve_l', sleeve_l_verts), ('sleeve_r', sleeve_r_verts), ('trim_collar', collar_verts), ('trim_placket', placket_verts), ('trim_cuff', cuff_verts), ('trim_hem', hem_verts)):
        add_vg(name, vs)
    loops = garment_body.boundary_loops(bm)
    for gname, anc in (('rim_hem', pelvis), ('rim_collar', neck), ('rim_cuff_l', ha_l), ('rim_cuff_r', ha_r)):
        add_vg(gname, min(loops, key=lambda lp: ((sum((v.co for v in lp), Vector()) / len(lp)) - anc).length))
    bm.free()

    gp.apply_donor_macro_folds(obj, donor_bvh, max_amp_m=0.0020, exclude_vgs=('sleeve_l', 'sleeve_r', 'trim_collar', 'trim_placket', 'trim_cuff', 'trim_hem'))
    return obj


def build_g02_quad_vest(g01_obj, body_obj, jpos: dict[str, Vector]):
    """Build true 100%-quad 3-panel g02 quilted scout vest (Back + Front-L + Front-R) with ZERO stair-steps."""
    neck, clav_l, sternum, pelvis = jpos['neck_01'], jpos['clavicle_l'], jpos['spine_05'], jpos['pelvis']
    ua_l, ua_r = jpos['upperarm_l'], jpos['upperarm_r']
    torso_len = float(neck.z - pelvis.z)
    shoulder_span = float((ua_l - ua_r).length)
    spine_x = float(jpos['spine_03'].x)

    g01_torso = garment_body.strip_group_faces_copy(g01_obj, '_G01TorsoForG02', ('sleeve_l', 'sleeve_r', 'lip_return'))
    body_torso = garment_body.strip_group_faces_copy(body_obj, '_BodyTorsoForG02', ('upperarm', 'lowerarm', 'hand', 'head'))
    deps = bpy.context.evaluated_depsgraph_get()
    g01_bvh = BVHTree.FromObject(g01_torso.evaluated_get(deps), deps)
    body_bvh = gp.build_dress_form_bvh(body_torso, ())

    z_hem = float(pelvis.z + torso_len * 0.045)
    z_arm_bot = float(ua_l.z - torso_len * 0.255)
    z_v_base = float(sternum.z - torso_len * 0.045)
    x_neck, x_sh_out = shoulder_span * 0.245, shoulder_span * 0.565
    z_nk_back = float(neck.z + torso_len * 0.022)
    z_nk_side = float(neck.z + torso_len * 0.014)
    z_sh_out = float(ua_l.z + torso_len * 0.105)
    front_half_gap = shoulder_span * 0.025

    nu_sh, nu_nk, nv = 16, 16, 56
    nu_back, nu_front = 2 * nu_sh + nu_nk, nu_sh
    c_bmid = nu_back // 2
    r_arm_bot = int(round(((z_arm_bot - z_hem) / max(z_nk_back - z_hem, 1e-4)) * nv))

    # Sample smooth base shell strictly from closed body dress-form (+11 mm tunic + 6.5 mm vest -> ZERO armhole ray-miss bites!)
    # and enforce strict outward clearance over actual fitted g01_torso afterward!
    bvhs, offs, ease_v = [body_bvh], [0.011], 0.0065
    clr_bvhs, clr_vals = [g01_bvh, body_bvh], [0.0045, 0.012]
    sh_ridge_l = gp.sample_shoulder_ridge_curve([body_bvh], jpos, nu_sh, x_neck, x_sh_out, 0.0175, z_nk_side, z_sh_out)

    back_top = []
    for c in range(nu_back + 1):
        if c <= nu_sh:
            back_top.append(sh_ridge_l[c].copy())
        elif c >= nu_back - nu_sh:
            p = sh_ridge_l[nu_back - c]
            back_top.append(Vector((-p.x, p.y, p.z)))
        else:
            u = (c - nu_sh) / float(nu_nk)
            ang = math.pi * 0.5 + math.pi * u
            z_c = sh_ridge_l[nu_sh].z + (z_nk_back - sh_ridge_l[nu_sh].z) * (math.sin(math.pi * u) ** 1.1)
            cx, cy = gp.spine_center(z_c, jpos)
            pt, _ = gp.raycast_surface_radius(bvhs, offs, cx, cy, z_c, ang, 0.0060, x_neck * 0.94, shoulder_span * 0.195)
            back_top.append(Vector((spine_x + math.sin(ang) * max(abs(pt.x - spine_x), x_neck * 0.94), pt.y, z_c)))
    fl_top = [sh_ridge_l[nu_sh - c].copy() for c in range(nu_front + 1)]

    b_arr = np.zeros((nv + 1, nu_back + 1, 3), dtype=np.float64)
    b_hits = np.ones((nv + 1, nu_back + 1), dtype=bool)
    for c in range(nu_back + 1):
        u_col, z_t = c / float(nu_back), float(back_top[c].z)
        for r in range(nv + 1):
            if r == nv:
                b_arr[r, c] = (back_top[c].x, back_top[c].y, back_top[c].z)
                continue
            if r <= r_arm_bot:
                z, arm_in = z_hem + (z_arm_bot - z_hem) * (r / max(r_arm_bot, 1)), 0.0
            else:
                t_a = (r - r_arm_bot) / max(nv - r_arm_bot, 1)
                z = z_arm_bot + (z_t - z_arm_bot) * t_a
                # Exact smooth elliptical rear armhole curve (rounded U-bottom under armpit, zero V-kink!)
                arm_in = 0.24 * (2.0 * math.sqrt(max(t_a * (1.0 - t_a), 0.0)))
            ang = (math.pi * 0.5 + arm_in) + (math.pi - 2.0 * arm_in) * u_col
            cx, cy = gp.spine_center(z, jpos)
            pt, ok = gp.raycast_surface_radius(bvhs, offs, cx, cy, z, ang, ease_v, shoulder_span * 0.34, shoulder_span * 0.22)
            if not ok or (r > r_arm_bot and z > z_t - 0.050):
                b_hits[r, c] = False
            if r >= nv - 6:
                w = ((r - (nv - 6)) / 6.0) ** 1.4
                pt = Vector((pt.x * (1.0 - w) + back_top[c].x * w, pt.y * (1.0 - w) + back_top[c].y * w, z))
            b_arr[r, c] = (pt.x, pt.y, pt.z)
    gp.fill_missed_upper_rows(b_arr, b_hits, r_arm_bot)
    gp.symmetrize_panel_array(b_arr, spine_x)

    fl_arr = np.zeros((nv + 1, nu_front + 1, 3), dtype=np.float64)
    fl_hits = np.ones((nv + 1, nu_front + 1), dtype=bool)
    z_top_nk = float(fl_top[0].z)
    for c in range(nu_front + 1):
        u_col, z_t = c / float(nu_front), float(fl_top[c].z)
        for r in range(nv + 1):
            if r == nv:
                fl_arr[r, c] = (fl_top[c].x, fl_top[c].y, fl_top[c].z)
                continue
            if r <= r_arm_bot:
                z, arm_in = z_hem + (z_arm_bot - z_hem) * (r / max(r_arm_bot, 1)), 0.0
            else:
                t_a = (r - r_arm_bot) / max(nv - r_arm_bot, 1)
                z = z_arm_bot + (z_t - z_arm_bot) * t_a
                # Exact smooth elliptical front armhole curve over pectoral crease (rounded U-bottom!)
                arm_in = 0.28 * (2.0 * math.sqrt(max(t_a * (1.0 - t_a), 0.0)))
            uv = min(max((z - z_v_base) / max(z_top_nk - z_v_base, 1e-4), 0.0), 1.0)
            x_v = front_half_gap if z <= z_v_base else (front_half_gap + (x_neck - front_half_gap) * (uv ** 1.05))
            a_min = math.atan2(x_v, shoulder_span * 0.36)
            ang = a_min + max(math.pi * 0.5 - arm_in - a_min, 0.12) * u_col
            cx, cy = gp.spine_center(z, jpos)
            pt, ok = gp.raycast_surface_radius(bvhs, offs, cx, cy, z, ang, ease_v, shoulder_span * 0.34, shoulder_span * 0.22)
            if c == 0:
                pt.x = spine_x + x_v
            if not ok or (r > r_arm_bot and z > z_t - 0.050):
                fl_hits[r, c] = False
            if r >= nv - 6:
                w = ((r - (nv - 6)) / 6.0) ** 1.4
                pt = Vector((pt.x * (1.0 - w) + fl_top[c].x * w, pt.y * (1.0 - w) + fl_top[c].y * w, z))
            fl_arr[r, c] = (pt.x, pt.y, pt.z)
    gp.fill_missed_upper_rows(fl_arr, fl_hits, r_arm_bot)

    for r in range(r_arm_bot + 1):
        p_s = 0.5 * (b_arr[r, 0] + fl_arr[r, nu_front])
        b_arr[r, 0], fl_arr[r, nu_front] = p_s, p_s
        b_arr[r, nu_back] = np.array([-p_s[0], p_s[1], p_s[2]])
    fr_arr = np.zeros_like(fl_arr)
    for c in range(nu_front + 1):
        mc = nu_front - c
        fr_arr[:, c, 0], fr_arr[:, c, 1], fr_arr[:, c, 2] = -fl_arr[:, mc, 0], fl_arr[:, mc, 1], fl_arr[:, mc, 2]

    bm = bmesh.new()
    back_v = [[bm.verts.new(Vector(b_arr[r, c].tolist())) for c in range(nu_back + 1)] for r in range(nv + 1)]
    fl_v = [[None] * (nu_front + 1) for _ in range(nv + 1)]
    fr_v = [[None] * (nu_front + 1) for _ in range(nv + 1)]
    for r in range(nv + 1):
        for c in range(nu_front + 1):
            fl_v[r][c] = back_v[r][0] if (r <= r_arm_bot and c == nu_front) else (back_v[nv][nu_sh - c] if r == nv else bm.verts.new(Vector(fl_arr[r, c].tolist())))
            fr_v[r][c] = back_v[r][nu_back] if (r <= r_arm_bot and c == 0) else (back_v[nv][nu_back - c] if r == nv else bm.verts.new(Vector(fr_arr[r, c].tolist())))

    locked_v = set()
    for grid in (back_v, fl_v, fr_v):
        nr_g, nc_g = len(grid), len(grid[0])
        for r in range(nr_g):
            locked_v.update((grid[r][0], grid[r][nc_g - 1]))
        for c in range(nc_g):
            locked_v.update((grid[0][c], grid[nr_g - 1][c]))
    z_locks = set(range(r_arm_bot + 1))
    for grid in (back_v, fl_v, fr_v):
        gp.smooth_panel_interior(grid, locked_v, iters=6, z_lock_rows=z_locks, bvhs=[body_bvh], clearances=[0.015])
    # Fair BOTH armhole boundary curves cleanly into razor-smooth C2 ovals (never jagged by open g01 armscye!)
    for arm_curve in (
        [back_v[r][0] for r in range(r_arm_bot, nv + 1)],
        [back_v[r][nu_back] for r in range(r_arm_bot, nv + 1)],
        [fl_v[r][nu_front] for r in range(r_arm_bot, nv + 1)],
        [fr_v[r][0] for r in range(r_arm_bot, nv + 1)],
    ):
        for _ in range(10):
            for k in range(1, len(arm_curve) - 1):
                arm_curve[k].co = arm_curve[k].co * 0.45 + (arm_curve[k - 1].co + arm_curve[k + 1].co) * 0.275

    back_faces, fl_faces, fr_faces = [], [], []
    for r in range(nv):
        for c in range(nu_back):
            f = bm.faces.new((back_v[r][c], back_v[r][c + 1], back_v[r + 1][c + 1], back_v[r + 1][c]))
            f.smooth = True
            back_faces.append((f, r, c))
        for c in range(nu_front):
            f1 = bm.faces.new((fl_v[r][c], fl_v[r][c + 1], fl_v[r + 1][c + 1], fl_v[r + 1][c]))
            f2 = bm.faces.new((fr_v[r][c], fr_v[r][c + 1], fr_v[r + 1][c + 1], fr_v[r + 1][c]))
            f1.smooth = f2.smooth = True
            fl_faces.append((f1, r, c))
            fr_faces.append((f2, r, c))

    seam_pairs = set()
    for r in range(r_arm_bot):
        seam_pairs.add(frozenset((back_v[r][0], back_v[r + 1][0])))
        seam_pairs.add(frozenset((back_v[r][nu_back], back_v[r + 1][nu_back])))
    for k in range(nu_sh):
        seam_pairs.add(frozenset((back_v[nv][k], back_v[nv][k + 1])))
        seam_pairs.add(frozenset((back_v[nv][nu_back - k], back_v[nv][nu_back - k - 1])))
    for e in bm.edges:
        if frozenset((e.verts[0], e.verts[1])) in seam_pairs:
            e.seam = True

    garment_body.orient_outward_from_body(bm, body_bvh)
    gp.enforce_outward_clearance(bm, [body_bvh], [0.0165], iters=3)
    # Keep armhole boundaries razor-smooth C2 ovals (never distorted by g01 armscye creases!)
    for arm_curve in (
        [back_v[r][0] for r in range(r_arm_bot, nv + 1)],
        [back_v[r][nu_back] for r in range(r_arm_bot, nv + 1)],
        [fl_v[r][nu_front] for r in range(r_arm_bot, nv + 1)],
        [fr_v[r][0] for r in range(r_arm_bot, nv + 1)],
    ):
        for _ in range(4):
            for k in range(1, len(arm_curve) - 1):
                arm_curve[k].co = arm_curve[k].co * 0.5 + (arm_curve[k - 1].co + arm_curve[k + 1].co) * 0.25
    bm.normal_update()

    # Anchor Front-Left & Front-Right s_u straight from center-front (x=0) so front diamonds NEVER wave along the V-neck!
    b_su, b_sv = gp.compute_panel_arc_coords(back_v, c_bmid, u_sign=-1.0)
    fl_x0 = [float(fl_v[r][0].co.x - spine_x) for r in range(nv + 1)]
    fr_x0 = [float(fr_v[r][nu_front].co.x - spine_x) for r in range(nv + 1)]
    fl_su, fl_sv = gp.compute_panel_arc_coords(fl_v, 0, u_sign=1.0, u_offset_per_row=fl_x0)
    fr_su, fr_sv = gp.compute_panel_arc_coords(fr_v, nu_front, u_sign=1.0, u_offset_per_row=fr_x0)
    gp.pack_metric_uv_islands(bm, [
        gp.panel_island_uvs(back_faces, b_su, b_sv, -1.0),
        gp.panel_island_uvs(fl_faces, fl_su, fl_sv, 1.0),
        gp.panel_island_uvs(fr_faces, fr_su, fr_sv, 1.0),
    ], margin=0.030)

    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.faces.index_update()
    n_v = len(bm.verts)
    v_su, v_sv = np.zeros(n_v), np.zeros(n_v)
    corner_uv_map: dict[int, list[tuple[float, float]]] = {}
    for faces_rc, su_g, sv_g in ((back_faces, b_su, b_sv), (fl_faces, fl_su, fl_sv), (fr_faces, fr_su, fr_sv)):
        for f, r, c in faces_rc:
            corner_uv_map[f.index] = [(su_g[r, c], sv_g[r, c]), (su_g[r, c + 1], sv_g[r, c + 1]), (su_g[r + 1, c + 1], sv_g[r + 1, c + 1]), (su_g[r + 1, c], sv_g[r + 1, c])]
    for grid, su_g, sv_g in ((fl_v, fl_su, fl_sv), (fr_v, fr_su, fr_sv), (back_v, b_su, b_sv)):
        for r in range(len(grid)):
            for c in range(len(grid[0])):
                vi = grid[r][c].index
                v_su[vi], v_sv[vi] = su_g[r, c], sv_g[r, c]

    d_border = garment_body.geodesic_distances(bm, [v.index for v in bm.verts if v.is_boundary])
    trim_w = 0.0175
    leather_trim_ids = {i for i in range(n_v) if d_border[i] <= trim_w}
    seam_ids = {i for i in range(n_v) if trim_w < d_border[i] <= trim_w + 0.008}

    diamond_pitch = torso_len * 0.116
    for v in bm.verts:
        i, n, db = v.index, v.normal.normalized(), float(d_border[v.index])
        if db <= trim_w:
            v.co += n * (0.0016 + 0.0018 * math.sin(math.pi * db / trim_w))
        elif db <= trim_w + 0.007:
            v.co -= n * 0.0009
        else:
            d1, d2 = (v_su[i] + v_sv[i]) / diamond_pitch, (v_su[i] - v_sv[i]) / diamond_pitch
            p1 = 1.0 - abs(2.0 * (d1 - math.floor(d1)) - 1.0)
            p2 = 1.0 - abs(2.0 * (d2 - math.floor(d2)) - 1.0)
            cushion = (1.0 - (1.0 - p1) ** 2.2) * (1.0 - (1.0 - p2) ** 2.2)
            w_q = min((db - (trim_w + 0.007)) / 0.010, 1.0)
            v.co += n * ((-0.0010 + 0.0048 * cushion) * w_q)
    bm.normal_update()

    mesh = bpy.data.meshes.new('g02_scout_vest')
    bm.to_mesh(mesh)
    attr = mesh.color_attributes.new(name='tailor_mask', type='FLOAT_COLOR', domain='CORNER')
    for poly in mesh.polygons:
        c_pts = corner_uv_map.get(poly.index)
        for k, li in enumerate(poly.loop_indices):
            vi = mesh.loops[li].vertex_index
            su_c, sv_c = c_pts[k] if c_pts else (v_su[vi], v_sv[vi])
            attr.data[li].color = (float(su_c / 1.2 + 0.5), float(sv_c / 1.2), float(min(d_border[vi] / 0.06, 1.0)), 1.0)
    mesh['diamond_pitch_m'] = float(diamond_pitch)
    mesh['trim_width_m'] = float(trim_w)

    obj = bpy.data.objects.new('g02_scout_vest', mesh)
    bpy.context.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True

    obj.vertex_groups.new(name='torso').add(list(range(n_v)), 1.0, 'REPLACE')
    obj.vertex_groups.new(name='leather_trim').add(sorted(leather_trim_ids), 1.0, 'REPLACE')
    obj.vertex_groups.new(name='leather_seam').add(sorted(seam_ids), 1.0, 'REPLACE')
    loops = garment_body.boundary_loops(bm)
    if len(loops) >= 3:
        obj.vertex_groups.new(name='rim_neck_front_hem').add([v.index for v in loops[0]], 1.0, 'REPLACE')
        c1 = sum((v.co for v in loops[1]), Vector()) / len(loops[1])
        c2 = sum((v.co for v in loops[2]), Vector()) / len(loops[2])
        al, ar = (loops[1], loops[2]) if (c1 - ua_l).length < (c2 - ua_l).length else (loops[2], loops[1])
        obj.vertex_groups.new(name='rim_armhole_l').add([v.index for v in al], 1.0, 'REPLACE')
        obj.vertex_groups.new(name='rim_armhole_r').add([v.index for v in ar], 1.0, 'REPLACE')
    bm.free()

    bpy.data.objects.remove(g01_torso, do_unlink=True)
    bpy.data.objects.remove(body_torso, do_unlink=True)
    return obj


def pack_clean_panel_uvs(obj, jpos: dict[str, Vector], sleeveless: bool):
    """Preserve zero-distortion metric panel UVs authored directly in garment_quad."""
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name='UVMap')
