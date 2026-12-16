"""Clean, landmark-anchored animation-ready quad tailoring generator for g01 (Wayfarer Linen Tunic).

Authors a 100%-quad, bilaterally symmetric g01 tunic from anatomically welded Front, Back, and
Sleeves with natural sloped shoulders sampled over the full posed deltoid dome, relaxed Set-A
plumb linen drape (zero lumbar shrink-wrap), snug tailored wrist cuffs, subtle donor linen folds,
and real stepped 3D tailoring relief (crew collar band, pointed chevron V-placket shield, folded
wrist cuffs, and stitched hem/vent border) with zero-distortion isometric metric panel UVs.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (garment_quad.py): procedural cylindrical quad-grid garment synthesizer; use ue5_donor_transfer.py instead.")


import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_body
import garment_panel as gp


def build_g01_quad_tunic(body_obj, jpos: dict[str, Vector], donor_bvh: BVHTree | None = None):
    """Build true 100%-quad 4-panel g01 linen tunic matching Set A silhouette, drape, and 3D trims."""
    neck, clav_l, pelvis = jpos['neck_01'], jpos['clavicle_l'], jpos['pelvis']
    ua_l, la_l, ha_l = jpos['upperarm_l'], jpos['lowerarm_l'], jpos['hand_l']
    ua_r, la_r, ha_r = jpos['upperarm_r'], jpos['lowerarm_r'], jpos['hand_r']
    torso_len = float(neck.z - pelvis.z)
    shoulder_span = float((ua_l - ua_r).length)
    spine_x = float(jpos['spine_03'].x)

    torso_bvh = gp.build_dress_form_bvh(body_obj, ('upperarm', 'lowerarm', 'hand', 'head'))
    full_bvh = BVHTree.FromObject(body_obj, bpy.context.evaluated_depsgraph_get())
    arms_bvh = gp.build_arms_only_bvh(body_obj)

    z_hem = float(pelvis.z - torso_len * 0.285)
    z_vent = float(z_hem + torso_len * 0.175)
    z_arm_bot = float(ua_l.z - torso_len * 0.240)
    # Anchor shoulder seam right on the true Set-A acromion cap (NEVER out past the deltoid into mid-air!)
    x_neck, x_sh_out = shoulder_span * 0.215, shoulder_span * 0.505
    z_nk_back = float(neck.z + torso_len * 0.016)
    z_nk_side = float(neck.z + torso_len * 0.010)
    z_nk_front = float(clav_l.z + torso_len * 0.044)
    z_sh_out = float(ua_l.z + torso_len * 0.070)

    nu_sh, nu_nk, nv = 10, 14, 42
    nu = 2 * nu_sh + nu_nk
    c_mid = nu // 2
    r_vent = int(round(((z_vent - z_hem) / max(z_nk_back - z_hem, 1e-4)) * nv))
    r_arm_bot = int(round(((z_arm_bot - z_hem) / max(z_nk_back - z_hem, 1e-4)) * nv))
    r_vslit_bot = int(round(nv * 0.74))

    # Sample sloped shoulder ridge against FULL posed body (so outer acromion slopes naturally down onto deltoid!)
    sh_ridge_l = gp.sample_shoulder_ridge_curve(
        [full_bvh, torso_bvh], jpos, nu_sh, x_neck, x_sh_out, 0.0095, z_nk_side, z_sh_out,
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
        pt, _ = gp.raycast_surface_radius([torso_bvh], [0.0], cx, cy, z_c, ang, 0.0065, x_neck * 0.90, shoulder_span * 0.184)
        return Vector((spine_x + math.sin(ang) * max(abs(pt.x - spine_x), x_neck * 0.90), pt.y, z_c))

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
                    a_margin = (0.10 if is_front else 0.06) * math.sin(math.pi * t_a) * (1.0 - 0.35 * t_a)
                ang = ((-math.pi * 0.5 if is_front else math.pi * 0.5) + a_margin) + (math.pi - 2.0 * a_margin) * u_col
                cx, cy = gp.spine_center(z, jpos)
                ease = 0.015 * (1.0 - v_f) + 0.009 * v_f + 0.003 * math.sin(math.pi * v_f)
                min_rx = shoulder_span * (0.34 * (1.0 - 0.30 * max(v_f - 0.72, 0.0) / 0.28))
                pt, ok = gp.raycast_surface_radius([torso_bvh], [0.0], cx, cy, z, ang, ease, min_rx, shoulder_span * 0.215)
                if not ok or (r > r_arm_bot and z > z_t - 0.042):
                    hits[r, c] = False
                if r >= nv - 5:
                    w = ((r - (nv - 5)) / 5.0) ** 1.35
                    pt = Vector((pt.x * (1.0 - w) + top_pts[c].x * w, pt.y * (1.0 - w) + top_pts[c].y * w, z))
                arr[r, c] = (pt.x, pt.y, pt.z)
        gp.fill_missed_upper_rows(arr, hits, r_arm_bot)

        # Relaxed Set-A straight-hanging linen gravity drape (bridges waist & lumbar hollow cleanly; zero hourglass pinch!)
        r_hip = int(round(nv * 0.27))
        for c in range(nu + 1):
            cx_u, cy_u = gp.spine_center(float(arr[r_arm_bot, c, 2]), jpos)
            r_upper = math.hypot(arr[r_arm_bot, c, 0] - cx_u, arr[r_arm_bot, c, 1] - cy_u)
            cx_h, cy_h = gp.spine_center(float(arr[r_hip, c, 2]), jpos)
            r_hip_c = math.hypot(arr[r_hip, c, 0] - cx_h, arr[r_hip, c, 1] - cy_h)
            r_base = max(r_hip_c, r_upper * 0.96)
            for r in range(r_arm_bot):
                cx, cy = gp.spine_center(float(arr[r, c, 2]), jpos)
                dx, dy = arr[r, c, 0] - cx, arr[r, c, 1] - cy
                cr = math.hypot(dx, dy)
                if r >= r_hip:
                    t_w = (r - r_hip) / max(r_arm_bot - r_hip, 1)
                    r_plumb = r_base * (1.0 - t_w) + r_upper * t_w
                    # Allow only subtle 6% natural linen inward drape at mid-waist (never vacuum-wrapped to lumbar spine!)
                    waist_dip = 0.055 * math.sin(math.pi * t_w)
                    tr = max(cr, r_plumb * (1.0 - waist_dip))
                else:
                    # Hang straight down from hip to hem with gentle 1.5% natural hem release
                    tr = max(cr, r_base * (1.0 + 0.015 * (r_hip - r) / max(r_hip, 1)))
                if cr > 1e-5 and tr > cr:
                    arr[r, c, 0] = cx + dx * (tr / cr)
                    arr[r, c, 1] = cy + dy * (tr / cr)
        # Smooth drape profile vertically so chest -> waist -> hip -> hem flows like heavy woven linen
        for _ in range(4):
            for r in range(1, r_arm_bot):
                arr[r, :, 0] = 0.45 * arr[r, :, 0] + 0.275 * (arr[r - 1, :, 0] + arr[r + 1, :, 0])
                arr[r, :, 1] = 0.45 * arr[r, :, 1] + 0.275 * (arr[r - 1, :, 1] + arr[r + 1, :, 1])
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
        gap = 0.0060 * (1.0 - r / max(r_vent, 1))
        back_v[r][0].co.y += gap
        front_v[r][nu].co.y -= gap
        back_v[r][nu].co.y += gap
        front_v[r][0].co.y -= gap

    vslit_right = {}
    for r in range(r_vslit_bot + 1, nv + 1):
        t = (r - r_vslit_bot) / max(nv - r_vslit_bot, 1)
        hg = shoulder_span * (0.007 + 0.038 * (t ** 0.90))
        p = front_v[r][c_mid].co.copy()
        z_adj = 0.5 * (front_v[nv][c_mid].co.z + front_v[nv][c_mid + 1].co.z) if r == nv else p.z
        front_v[r][c_mid].co = Vector((spine_x + hg, p.y, z_adj))
        vslit_right[r] = bm.verts.new(Vector((spine_x - hg, p.y, z_adj)))
        for k in (1, 2):
            front_v[r][c_mid + k].co.x = max(front_v[r][c_mid + k].co.x, spine_x + hg + 0.014 * k)
            front_v[r][c_mid - k].co.x = min(front_v[r][c_mid - k].co.x, spine_x - hg - 0.014 * k)
    for _ in range(3):
        for c in range(nu_sh + 1, c_mid):
            l_v = front_v[nv][c - 1].co
            r_v = vslit_right[nv].co if c == c_mid - 1 else front_v[nv][c + 1].co
            front_v[nv][c].co = front_v[nv][c].co * 0.4 + (l_v + r_v) * 0.3
        for c in range(c_mid + 1, nu - nu_sh):
            front_v[nv][c].co = front_v[nv][c].co * 0.4 + (front_v[nv][c - 1].co + front_v[nv][c + 1].co) * 0.3

    locked_t = set()
    for r in range(nv + 1):
        locked_t.update((back_v[r][0], back_v[r][nu], front_v[r][0], front_v[r][nu]))
    for c in range(nu + 1):
        locked_t.update((back_v[0][c], back_v[nv][c], front_v[0][c], front_v[nv][c]))
    # Smooth V-taper on the lower chevron shield columns so V-placket converges to a clean pointed V (zero stair-step!)
    x_plk_w = max(front_v[r_vslit_bot + 1][c_mid + 2].co.x - spine_x, 0.036)
    for row_off, w_outer, w_inner in ((0, 0.88, 0.44), (-1, 0.44, 0.22), (-2, 0.10, 0.05)):
        rr = r_vslit_bot + row_off
        front_v[rr][c_mid + 2].co.x = spine_x + x_plk_w * w_outer
        front_v[rr][c_mid - 2].co.x = spine_x - x_plk_w * w_outer
        front_v[rr][c_mid + 1].co.x = spine_x + x_plk_w * w_inner
        front_v[rr][c_mid - 1].co.x = spine_x - x_plk_w * w_inner
    for r in range(r_vslit_bot - 2, nv + 1):
        locked_t.add(front_v[r][c_mid])
        if r <= r_vslit_bot:
            locked_t.update((front_v[r][c_mid - 2], front_v[r][c_mid - 1], front_v[r][c_mid + 1], front_v[r][c_mid + 2]))
        if r in vslit_right:
            locked_t.add(vslit_right[r])
    z_locks = set(range(r_arm_bot + 1))
    gp.smooth_panel_interior(back_v, locked_t, iters=6, z_lock_rows=z_locks, bvhs=[torso_bvh], clearances=[0.008])
    gp.smooth_panel_interior(front_v, locked_t, iters=6, z_lock_rows=z_locks, bvhs=[torso_bvh], clearances=[0.008])

    back_faces, front_faces = [], []
    collar_faces, placket_faces, hem_faces = [], [], []
    for r in range(nv):
        for c in range(nu):
            fb = bm.faces.new((back_v[r][c], back_v[r][c + 1], back_v[r + 1][c + 1], back_v[r + 1][c]))
            fb.smooth = True
            back_faces.append((fb, r, c))
            if r >= nv - 2 and nu_sh <= c < nu - nu_sh:
                collar_faces.append(fb)
            if r <= 1 or (r < r_vent and (c == 0 or c == nu - 1)):
                hem_faces.append(fb)

            v00 = front_v[r][c]
            v01 = vslit_right.get(r, front_v[r][c + 1]) if c == c_mid - 1 else front_v[r][c + 1]
            v11 = vslit_right.get(r + 1, front_v[r + 1][c + 1]) if c == c_mid - 1 else front_v[r + 1][c + 1]
            v10 = front_v[r + 1][c]
            ff = bm.faces.new((v00, v01, v11, v10))
            ff.smooth = True
            front_faces.append((ff, r, c))
            if r >= nv - 2 and nu_sh <= c < nu - nu_sh:
                collar_faces.append(ff)
            # Continuous tapered chevron V-placket shield below collar band (matches g01-setA-front.png!)
            elif r >= r_vslit_bot - 2 and (c_mid - 2 <= c <= c_mid + 1):
                placket_faces.append(ff)
            if r <= 1 or (r < r_vent and (c == 0 or c == nu - 1)):
                hem_faces.append(ff)

    seam_pairs = set()
    for r in range(r_vent, r_arm_bot):
        seam_pairs.add(frozenset((back_v[r][0], back_v[r + 1][0])))
        seam_pairs.add(frozenset((back_v[r][nu], back_v[r + 1][nu])))
    for k in range(nu_sh):
        seam_pairs.add(frozenset((back_v[nv][k], back_v[nv][k + 1])))
        seam_pairs.add(frozenset((back_v[nv][nu - k], back_v[nv][nu - k - 1])))

    sleeve_l_verts, sleeve_r_verts = set(), set()
    cuff_faces = []
    sleeve_l_grid, sleeve_r_grid, sleeve_l_faces, sleeve_r_faces = [], [], [], []
    n_rings = 28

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

        # Smooth armscye boundary slightly BEFORE computing sleeve centerline (keep exact top acromion anchored)
        for _ in range(4):
            for k in range(1, n_arm - 1):
                if k == (nv - r_arm_bot):
                    continue
                loop_v[k].co = loop_v[k].co * 0.5 + (loop_v[k - 1].co + loop_v[k + 1].co) * 0.25

        # Anchor sleeve centerline smoothly from shoulder joint (ua) -> elbow (la) -> wrist (89% to hand)
        p_start = 0.55 * ua + 0.45 * (sum((v.co for v in loop_v), Vector()) / n_arm)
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

        _, d0 = arm_pt_tan(0.0)
        down_ref = Vector((0.0, 0.0, -1.0))
        b1_0 = (down_ref - d0 * down_ref.dot(d0)).normalized()
        b2_0 = d0.cross(b1_0).normalized()
        # Deterministic anatomical winding: Left loop goes underarm -> BACK (+Y); Right loop goes underarm -> FRONT (-Y)!
        if (b2_0.y < 0.0) if side == 'l' else (b2_0.y > 0.0):
            b2_0 = -b2_0

        # Exact untwisted uniform circular parameterization anchored at underarm k=0 (+b1_0) -> back (+b2_0) -> top (-b1_0) -> front (-b2_0)!
        ang_unif = [2.0 * math.pi * k / float(n_arm) for k in range(n_arm)]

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

            # Relaxed Set-A upper-arm/elbow linen ease tapering smoothly to snug 6.6 mm wrist cuff (zero skin poke!)
            elb_bell = math.sin(math.pi * min(max((t - 0.22) / 0.50, 0.0), 1.0)) ** 1.35
            cuff_taper = min(max((t - 0.76) / 0.24, 0.0), 1.0)
            ease_s = (0.0110 * (1.0 - cuff_taper) + 0.0066 * cuff_taper) + 0.0052 * elb_bell
            is_cuff = (ri >= n_rings - 2)
            # Clean built-in 3D stepped folded wrist cuff (ri=n_rings-3 recessed ditch -0.7mm; ri>=n_rings-2 proud +2.4mm!)
            cuff_step = 0.0024 if ri >= n_rings - 2 else (-0.0007 if ri == n_rings - 3 else 0.0)
            radii = []
            for k in range(n_arm):
                rdir = (b1 * math.cos(ang_unif[k]) + b2 * math.sin(ang_unif[k])).normalized()
                loc, _, _, _ = arms_bvh.ray_cast(ctr + rdir * 0.16, -rdir, 0.155)
                r_arm = float((loc - ctr).dot(rdir)) if loc is not None else (0.062 * (1.0 - 0.44 * t))
                radii.append(max(r_arm + ease_s, 0.034) + cuff_step)
            rad_arr = np.array(radii, dtype=np.float64)
            for _ in range(6 if is_cuff else 4):
                rad_arr = 0.5 * rad_arr + 0.25 * np.roll(rad_arr, 1) + 0.25 * np.roll(rad_arr, -1)
            cur_ring = []
            for k in range(n_arm):
                rdir = (b1 * math.cos(ang_unif[k]) + b2 * math.sin(ang_unif[k])).normalized()
                p_cyl = ctr + rdir * float(rad_arr[k])
                if ri == 1:
                    p_cyl = (loop_v[k].co + (ctr - p_start)) * 0.42 + p_cyl * 0.58
                elif ri == 2:
                    p_cyl = (loop_v[k].co + (ctr - p_start)) * 0.15 + p_cyl * 0.85
                nv_p = bm.verts.new(p_cyl)
                cur_ring.append(nv_p)
                s_set.add(nv_p)
            seam_pairs.add(frozenset((prev_ring[0], cur_ring[0])))
            for k in range(n_arm):
                k1 = (k + 1) % n_arm
                f = bm.faces.new((prev_ring[k], prev_ring[k1], cur_ring[k1], cur_ring[k]))
                # Flat-shade ONLY the narrow 1-ring cuff step-up (ri == n_rings - 2) for a crisp spike-free 3D cuff band!
                f.smooth = (ri != n_rings - 2)
                s_faces.append((f, ri - 1, k))
                if ri >= n_rings - 1:
                    cuff_faces.append(f)
            s_grid.append(cur_ring)
            prev_ring = cur_ring

        # Smooth shoulder dome fairing across outer 3 torso cols + top 5 sleeve rings over full_bvh (zero balloon bulge!)
        s_ring_v = {v for ring in s_grid[0:5] for v in ring}
        if side == 'l':
            for r in range(r_arm_bot, nv + 1):
                for cc in (0, 1, 2, 3):
                    s_ring_v.add(back_v[r][cc])
                    s_ring_v.add(front_v[r][nu - cc])
        else:
            for r in range(r_arm_bot, nv + 1):
                for cc in (0, 1, 2, 3):
                    s_ring_v.add(front_v[r][cc])
                    s_ring_v.add(back_v[r][nu - cc])
        collar_v_guard = {v for f in collar_faces + placket_faces for v in f.verts}
        for _ in range(16):
            bm.normal_update()
            moves = {}
            for v in s_ring_v:
                if v not in collar_v_guard:
                    nbs = [e.other_vert(v).co for e in v.link_edges]
                    if nbs:
                        moves[v] = v.co * 0.40 + (sum(nbs, Vector()) / len(nbs)) * 0.60
            for v, p in moves.items():
                v.co = p
            bm.normal_update()
            for v in s_ring_v:
                if v in collar_v_guard:
                    continue
                loc, bn, _, dist = full_bvh.find_nearest(v.co)
                if loc is not None and dist < 0.045:
                    signed = float((v.co - loc).dot(bn))
                    if signed < 0.0102 and float(v.normal.dot(bn)) > 0.25:
                        v.co += bn.normalized() * (0.0102 - signed)

        # Clear sleeve rings against arms_bvh with wrist-tapered clearance (10.5 mm upper -> 6.6 mm snug cuff!)
        bm.normal_update()
        for ri, ring in enumerate(s_grid[1:], start=1):
            t_r = ri / float(n_rings)
            cuff_t = min(max((t_r - 0.76) / 0.24, 0.0), 1.0)
            clr_r = 0.0105 * (1.0 - cuff_t) + 0.0066 * cuff_t + (0.0020 if ri >= n_rings - 2 else 0.0)
            for v in ring:
                loc, bn, _, dist = arms_bvh.find_nearest(v.co)
                if loc is not None and dist < 0.050:
                    signed = float((v.co - loc).dot(bn))
                    if signed < clr_r and float(v.normal.dot(bn)) > 0.30:
                        v.co += bn.normalized() * (clr_r - signed)

    # Enforce strict 100.0% bilateral mirror symmetry across Left & Right sleeves
    n_arm_m = len(sleeve_l_grid[0])
    for ri in range(1, len(sleeve_l_grid)):
        for k in range(n_arm_m):
            mk = (n_arm_m - k) % n_arm_m
            pl, pr = sleeve_l_grid[ri][k].co, sleeve_r_grid[ri][mk].co
            ax, ay, az = 0.5 * (pl.x - pr.x), 0.5 * (pl.y + pr.y), 0.5 * (pl.z + pr.z)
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

    # Real stepped 3D tailoring relief via BMesh inset_region on collar, pointed V-placket & hem
    # (wrist cuffs already use a 100%-symmetric radial step ring -> zero seam notch possible!)
    placket_v, placket_ditch = gp.raise_stepped_tailoring_band(bm, placket_faces, bevel_w_m=0.0020, height_m=0.0024, recess_ditch_m=0.0005)
    collar_v, collar_ditch = gp.raise_stepped_tailoring_band(bm, collar_faces, bevel_w_m=0.0020, height_m=0.0020, recess_ditch_m=0.0003)
    # Feather the 2 shoulder-neck corner vertices smoothly so collar band terminates flush into shoulder seam!
    bm.normal_update()
    for sv in (back_v[nv][nu_sh - 1], back_v[nv][nu - nu_sh + 1]):
        if sv.is_valid:
            sv.co += sv.normal.normalized() * 0.0010
    hem_v, hem_ditch = gp.raise_stepped_tailoring_band(bm, hem_faces, bevel_w_m=0.0018, height_m=0.0018, recess_ditch_m=0.0004)
    cuff_v = {v for f in cuff_faces for v in f.verts if v.is_valid}
    cuff_ditch = {v for ring in (sleeve_l_grid[n_rings - 3], sleeve_r_grid[n_rings - 3]) for v in ring if v.is_valid}
    all_ditch = placket_ditch | collar_ditch | cuff_ditch | hem_ditch
    # Update sleeve vertex sets to include all raised & bevel-wall vertices belonging to cuffs (zero torso bleed!)
    for v in cuff_v | cuff_ditch:
        if v.co.x >= spine_x:
            sleeve_l_verts.add(v)
        else:
            sleeve_r_verts.add(v)
    # Remove any deleted/invalidated BMesh refs before indexing
    sleeve_l_verts = {v for v in sleeve_l_verts if v.is_valid}
    sleeve_r_verts = {v for v in sleeve_r_verts if v.is_valid}

    bm.verts.index_update()
    mesh = bpy.data.meshes.new('g01_linen_tunic')
    bm.to_mesh(mesh)

    # Encode continuous crisp stitch-ditch & raised-band channels for 2K texture baking!
    attr = mesh.color_attributes.new(name='tailor_mask', type='FLOAT_COLOR', domain='POINT')
    c_ids = {v.index for v in collar_v | placket_v if v.is_valid}
    h_ids = {v.index for v in cuff_v | hem_v if v.is_valid}
    d_ids = {v.index for v in all_ditch if v.is_valid}
    for i in range(len(mesh.vertices)):
        attr.data[i].color = (
            1.0 if i in c_ids else 0.0,
            1.0 if i in h_ids else 0.0,
            1.0 if i in d_ids else 0.0,
            1.0,
        )

    obj = bpy.data.objects.new('g01_linen_tunic', mesh)
    bpy.context.collection.objects.link(obj)
    # Preserve per-face smooth flags (smooth cloth + crisp flat-shaded 2.2 mm step bevel walls on trims!)

    def add_vg(name: str, vset):
        ids = sorted({v.index for v in vset if v.is_valid})
        if ids:
            obj.vertex_groups.new(name=name).add(ids, 1.0, 'REPLACE')

    sl_idx, sr_idx = {v.index for v in sleeve_l_verts}, {v.index for v in sleeve_r_verts}
    sh_cap_v = {v for ring in sleeve_l_grid[0:4] + sleeve_r_grid[0:4] for v in ring if v.is_valid}
    obj.vertex_groups.new(name='torso').add([v.index for v in bm.verts if v.index not in sl_idx and v.index not in sr_idx], 1.0, 'REPLACE')
    for name, vs in (
        ('sleeve_l', sleeve_l_verts), ('sleeve_r', sleeve_r_verts),
        ('shoulder_cap', sh_cap_v),
        ('trim_collar', collar_v), ('trim_placket', placket_v),
        ('trim_cuff', cuff_v), ('trim_hem', hem_v),
    ):
        add_vg(name, vs)
    loops = garment_body.boundary_loops(bm)
    for gname, anc in (('rim_hem', pelvis), ('rim_collar', neck), ('rim_cuff_l', ha_l), ('rim_cuff_r', ha_r)):
        add_vg(gname, min(loops, key=lambda lp: ((sum((v.co for v in lp), Vector()) / len(lp)) - anc).length))
    bm.free()

    # Subtle natural woven-linen drape folds from Meshy donor on torso only (sleeves stay smooth, zero A-pose bumps!)
    gp.apply_donor_macro_folds(
        obj, donor_bvh, max_amp_m=0.0018,
        exclude_vgs=('sleeve_l', 'sleeve_r', 'shoulder_cap', 'trim_collar', 'trim_placket', 'trim_cuff', 'trim_hem'),
    )
    return obj


def pack_clean_panel_uvs(obj, jpos: dict[str, Vector], sleeveless: bool):
    """Preserve zero-distortion metric panel UVs authored directly in garment_quad / garment_vest."""
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name='UVMap')
