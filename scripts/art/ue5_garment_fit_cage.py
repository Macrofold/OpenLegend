#!/usr/bin/env python3
"""Two-sided low-frequency surface-cage garment registration & physically simulated sleeve RBFs.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3 & `AGENTS.md`):
  - One-way outward-only clearance (`clear_mesh_outside_surface`) fixes body pokes but NEVER removes oversized
    `2-6 cm` mannequin-less air gaps on standalone Meshy donors (`g01`, `a01_torso`, `a01_legs`).
  - Per-vertex shrink-wrapping destroys sculpted donor folds, seams, quilting pillows, straps, and buckles.
  - Solving a screened graph-Laplacian displacement field `(W + lam * L) U = W D_raw` on outer garment vertices
    (with `W = 0` on interior thickness lining, buckles, and hardware) pulls broad `2-8 cm` air gaps INWARD
    and pushes pokes OUTWARD to slim tailored `2.5-6 mm` ease while translating high-frequency donor relief
    rigidly with 100% fold/seam/thickness preservation.
  - For hanging skirts and hip tassets (`z < pelvis.z`), targets the 2D XY convex hull of the hip/thigh slice
    (or underlying fitted leg armor) so hems drape cleanly without pinching into the inter-thigh crotch gap.
"""
from __future__ import annotations

import math
from typing import Callable

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import ue5_wardrobe_core as wc


def _convex_hull_2d(pts: np.ndarray) -> np.ndarray:
    """Monotone-chain 2D convex hull of `(N, 2)` points, returning CCW vertices `(M, 2)`."""
    if len(pts) < 3:
        return pts
    order = np.lexsort((pts[:, 1], pts[:, 0]))
    s = pts[order]

    def _cross(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
        return float((a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]))

    lo: list[np.ndarray] = []
    for p in s:
        while len(lo) >= 2 and _cross(lo[-2], lo[-1], p) <= 0.0:
            lo.pop()
        lo.append(p)
    hi: list[np.ndarray] = []
    for p in s[::-1]:
        while len(hi) >= 2 and _cross(hi[-2], hi[-1], p) <= 0.0:
            hi.pop()
        hi.append(p)
    return np.asarray(lo[:-1] + hi[:-1], dtype=np.float64)


def _ray_convex_poly_radius(cx: float, cy: float, dx: float, dy: float, hull: np.ndarray) -> float:
    """Intersect ray `(cx, cy) + t*(dx, dy)` (`t >= 0`) with CCW 2D convex polygon `hull`; return max `t`."""
    n = len(hull)
    if n < 3:
        return 0.0
    best = 0.0
    for i in range(n):
        ax, ay = float(hull[i, 0]) - cx, float(hull[i, 1]) - cy
        bx, by = float(hull[(i + 1) % n, 0]) - cx, float(hull[(i + 1) % n, 1]) - cy
        ex, ey = bx - ax, by - ay
        det = dx * (-ey) - dy * (-ex)
        if abs(det) < 1e-10:
            continue
        t = (ax * (-ey) - ay * (-ex)) / det
        u = (dx * ay - dy * ax) / det
        if t >= 0.0 and -1e-6 <= u <= 1.0 + 1e-6:
            if t > best:
                best = t
    return best


def _build_z_convex_hulls(pts_w: np.ndarray, sp_x: float, z_lo: float, z_hi: float, step_m: float = 0.020, max_abs_x: float = 0.30) -> tuple[np.ndarray, list[np.ndarray]]:
    """Precompute 2D XY convex hulls across Z-slices so skirts/tassets bridge the sternum & inter-thigh valleys cleanly."""
    zs = np.arange(z_lo, z_hi + step_m * 0.5, step_m, dtype=np.float64)
    in_torso = np.abs(pts_w[:, 0] - sp_x) < max_abs_x
    hulls: list[np.ndarray] = []
    for z in zs:
        sl = pts_w[in_torso & (np.abs(pts_w[:, 2] - z) < step_m * 1.15), :2]
        if len(sl) >= 6:
            hulls.append(_convex_hull_2d(sl))
        else:
            hulls.append(np.zeros((0, 2), dtype=np.float64))
    return zs, hulls


def _query_hull_radius(z: float, sp_x: float, sp_y: float, dx: float, dy: float, zs: np.ndarray, hulls: list[np.ndarray]) -> float:
    """Interpolate 2D convex-hull radius at height `z` along horizontal unit ray `(dx, dy)`."""
    if len(zs) == 0:
        return 0.0
    idx = int(np.searchsorted(zs, z))
    if idx <= 0:
        return _ray_convex_poly_radius(sp_x, sp_y, dx, dy, hulls[0])
    if idx >= len(zs):
        return _ray_convex_poly_radius(sp_x, sp_y, dx, dy, hulls[-1])
    z0, z1 = float(zs[idx - 1]), float(zs[idx])
    t = (z - z0) / max(z1 - z0, 1e-6)
    r0 = _ray_convex_poly_radius(sp_x, sp_y, dx, dy, hulls[idx - 1])
    r1 = _ray_convex_poly_radius(sp_x, sp_y, dx, dy, hulls[idx])
    if r0 <= 1e-4:
        return r1
    if r1 <= 1e-4:
        return r0
    return r0 * (1.0 - t) + r1 * t


def _solve_screened_laplacian_cg(
    n_verts: int,
    e0: np.ndarray,
    e1: np.ndarray,
    e_w: np.ndarray,
    w_data: np.ndarray,
    rhs: np.ndarray,
    lam: float,
    max_iters: int = 180,
    tol: float = 1e-6,
) -> np.ndarray:
    """Solve `(diag(w_data) + lam * L) X = rhs` for `(N, 3)` via Jacobi-preconditioned Conjugate Gradient."""
    deg = np.zeros(n_verts, dtype=np.float64)
    np.add.at(deg, e0, e_w)
    np.add.at(deg, e1, e_w)
    diag = w_data + lam * deg + 1e-8
    inv_diag = 1.0 / diag

    def _matvec(x: np.ndarray) -> np.ndarray:
        diff = e_w[:, None] * (x[e0] - x[e1])
        lx = np.zeros_like(x)
        np.add.at(lx, e0, diff)
        np.add.at(lx, e1, -diff)
        return w_data[:, None] * x + lam * lx

    x = np.zeros_like(rhs)
    r = rhs - _matvec(x)
    z = inv_diag[:, None] * r
    p = z.copy()
    rz_old = float(np.sum(r * z))
    rhs_norm = max(float(np.linalg.norm(rhs)), 1e-8)
    for _ in range(max_iters):
        if math.sqrt(max(float(np.sum(r * r)), 0.0)) < tol * rhs_norm:
            break
        ap = _matvec(p)
        pap = float(np.sum(p * ap))
        if pap <= 1e-18:
            break
        alpha = rz_old / pap
        x += alpha * p
        r -= alpha * ap
        z = inv_diag[:, None] * r
        rz_new = float(np.sum(r * z))
        p = z + (rz_new / max(rz_old, 1e-18)) * p
        rz_old = rz_new
    return x


def _find_main_components(obj) -> list[list[int]]:
    """Return connected vertex components sorted largest-first."""
    n = len(obj.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n)]
    for e in obj.data.edges:
        a, b = int(e.vertices[0]), int(e.vertices[1])
        adj[a].append(b)
        adj[b].append(a)
    vis = np.zeros(n, dtype=bool)
    comps: list[list[int]] = []
    for i in range(n):
        if vis[i]:
            continue
        st = [i]
        vis[i] = True
        comp: list[int] = []
        while st:
            u = st.pop()
            comp.append(u)
            for nb in adj[u]:
                if not vis[nb]:
                    vis[nb] = True
                    st.append(nb)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    return comps


def fit_garment_two_sided_cage(
    obj,
    body_obj,
    jpos: dict[str, Vector],
    *,
    mode: str = 'sleeved_torso',
    torso_ease_m: float = 0.0045,
    waist_ease_m: float | None = None,
    sleeve_ease_m: float = 0.0042,
    wrist_ease_m: float = 0.0032,
    skirt_ease_m: float = 0.0070,
    leg_ease_m: float = 0.0045,
    lam: float = 10.0,
    outer_iters: int = 2,
    max_inward_m: float = 0.075,
    max_outward_m: float = 0.045,
    skirt_target_obj=None,
    protect_mask: np.ndarray | None = None,
    extra_ease_fn: Callable[[int, Vector], tuple[float, float]] | None = None,
    min_safety_clr_m: float = 0.0045,
    hang_skirt_straight: bool = False,
    free_skirt_z: bool = False,
    single_wall: bool = False,
    sleeve_max_inward_m: float | None = None,
) -> dict[str, float]:
    """Two-sided low-frequency surface-cage registration preserving 100% of high-frequency donor relief.

    Pulls oversized mannequin-less air gaps INWARD and pushes pokes OUTWARD via a screened graph-Laplacian
    displacement solve `(W + lam * L) U = W D_raw`.

    Args:
      obj: Garment mesh in world-meter rest space (modified in place).
      body_obj: Target body collider mesh (e.g. locked `M050-F000` body).
      jpos: Joint positions dictionary from `load_ue5_master_body`.
      mode: `'sleeved_torso'` (tunic, cuirass+sleeves) or `'legs'` (trousers, leg armor).
      torso_ease_m: Target radial ease on chest/back/ribcage.
      waist_ease_m: Optional tighter ease at natural waist (`pelvis.z + 0.14`).
      sleeve_ease_m: Target radial ease on upperarm/bicep sleeves.
      wrist_ease_m: Target radial ease tapering toward wrist cuff.
      skirt_ease_m: Target radial ease over convex hip/thigh hull below pelvis.
      leg_ease_m: Target radial ease per leg in `'legs'` mode.
      lam: Graph Laplacian smoothness weight (`18-30` keeps 100% of `<5 cm` folds/quilting/buckles rigid!).
      skirt_target_obj: Optional underlying fitted leg mesh (e.g. `SK_a01_RangerLegs`) for hip tassets.
      protect_mask: Optional bool `(N,)` array (`True` -> `w_data = 0`, rides rigidly on solved outer field!).
      extra_ease_fn: Optional `(vi, p) -> (ease_override_m, weight_scale)` per-vertex customization.
      min_safety_clr_m: Protective minimum surface clearance after cage fit (keeps troughs poke-free).
      hang_skirt_straight: If True (`g01`), lower skirt below hip crest hangs vertically (`r >= r_hip_crest`).
    """
    pel, nk = jpos['pelvis'], jpos['neck_01']
    ua_l, ua_r = jpos['upperarm_l'], jpos['upperarm_r']
    sp_x, sp_y, pel_z, nk_z = float(pel.x), float(pel.y), float(pel.z), float(nk.z)
    ua_span = 0.5 * abs(float(ua_l.x) - float(ua_r.x))
    ua_z = 0.5 * (float(ua_l.z) + float(ua_r.z))
    waist_z = pel_z + 0.145
    w_ease = torso_ease_m if waist_ease_m is None else waist_ease_m

    # Build target BVH(s) and convex torso/hip hulls in world meters
    b_mw = body_obj.matrix_world
    body_obj.data.calc_loop_triangles()
    b_pts_w = np.array([(b_mw @ v.co)[:] for v in body_obj.data.vertices], dtype=np.float64)
    b_tris_all = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in body_obj.data.loop_triangles]
    if mode == 'sleeveless_torso':
        # Exclude deltoid/arm triangles (`|x - sp_x| > ua_span - 0.008` above armpit) so sleeveless vests preserve
        # authentic straight diagonal armholes cleanly inboard of the shoulders (`0` football-pad deltoid wrap, `M4.2 #5`!).
        b_tris = [
            t for t in b_tris_all
            if (abs((b_pts_w[t[0], 0] + b_pts_w[t[1], 0] + b_pts_w[t[2], 0]) / 3.0 - sp_x) <= ua_span - 0.008)
            or ((b_pts_w[t[0], 2] + b_pts_w[t[1], 2] + b_pts_w[t[2], 2]) / 3.0 < ua_z - 0.16)
        ] or b_tris_all
    else:
        b_tris = b_tris_all
    bvh_b = BVHTree.FromPolygons(b_pts_w.tolist(), b_tris, all_triangles=True)

    # Combine body + optional skirt_target_obj (e.g. fitted `a01_legs`) for lower hip/tasset convex hull
    if skirt_target_obj is not None:
        st_mw = skirt_target_obj.matrix_world
        st_pts = np.array([(st_mw @ v.co)[:] for v in skirt_target_obj.data.vertices], dtype=np.float64)
        hull_src = np.vstack([b_pts_w, st_pts])
    else:
        hull_src = b_pts_w
    if mode == 'sleeveless_torso':
        # Exclude 45° A-pose arms & deltoids from sleeveless torso convex hulls (`|x - sp_x| <= ua_span - 0.012`
        # above `ua_z - 0.16`) so sleeveless vest armholes NEVER blow out +53 mm onto the shoulders (`M4.2 #5`!).
        hull_src = hull_src[(np.abs(hull_src[:, 0] - sp_x) <= ua_span - 0.012) | (hull_src[:, 2] < ua_z - 0.16)]

    zs_hull, hulls_xy = _build_z_convex_hulls(
        hull_src, sp_x, max(0.0, pel_z - 0.45), nk_z + 0.05, step_m=0.020,
        max_abs_x=(ua_span - 0.010 if mode == 'sleeveless_torso' else 0.30),
    )
    # Precompute hip-crest envelope (`z in pel_z - 0.06 .. pel_z + 0.04`) for straight-hanging linen tunic skirts
    hip_z_lo, hip_z_hi = pel_z - 0.06, pel_z + 0.04
    hip_sl = hull_src[(np.abs(hull_src[:, 0] - sp_x) < 0.30) & (hull_src[:, 2] >= hip_z_lo) & (hull_src[:, 2] <= hip_z_hi), :2]
    hip_hull = _convex_hull_2d(hip_sl) if len(hip_sl) >= 6 else np.zeros((0, 2), dtype=np.float64)

    n_v = len(obj.data.vertices)
    # Build mesh graph edges & anchor small detached hardware components ONCE before outer Gauss-Newton passes
    pts_init = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    comps = _find_main_components(obj)
    edges_a: list[int] = []
    edges_b: list[int] = []
    edges_w: list[float] = []
    for e in obj.data.edges:
        a, b = int(e.vertices[0]), int(e.vertices[1])
        elen = max(float(np.linalg.norm(pts_init[a] - pts_init[b])), 1e-4)
        ew = float(np.clip(0.012 / elen, 0.45, 2.2))
        edges_a.append(a)
        edges_b.append(b)
        edges_w.append(ew)

    detached_vs: set[int] = set()
    main_set = set(comps[0]) if comps else set()
    if len(comps) > 1 and len(main_set) > 100:
        main_idx = np.array(sorted(main_set), dtype=np.int32)
        main_pts = pts_init[main_idx]
        for comp in comps[1:]:
            if len(comp) > int(0.35 * len(main_set)):
                continue
            for vi in comp:
                detached_vs.add(vi)
                d2 = np.sum((main_pts - pts_init[vi]) ** 2, axis=1)
                nb_m = int(main_idx[int(np.argmin(d2))])
                edges_a.append(vi)
                edges_b.append(nb_m)
                edges_w.append(0.35)
    e0_arr = np.asarray(edges_a, dtype=np.int32)
    e1_arr = np.asarray(edges_b, dtype=np.int32)
    ew_arr = np.asarray(edges_w, dtype=np.float64)

    arm_axes: dict[str, tuple[Vector, Vector, Vector, Vector, Vector, float, float]] = {}
    for sd in ('l', 'r'):
        ua, la, ha = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        au, af = la - ua, ha - la
        arm_axes[sd] = (ua, la, ha, au, af, max(float(au.length_squared), 1e-6), max(float(af.length_squared), 1e-6))

    def _fresh_normals() -> np.ndarray:
        bm_n = bmesh.new()
        bm_n.from_mesh(obj.data)
        bm_n.verts.ensure_lookup_table()
        bm_n.normal_update()
        out_n = np.array([v.normal[:] for v in bm_n.verts], dtype=np.float64)
        bm_n.free()
        return out_n

    before_gaps: list[float] = []
    # Stage-1 `strip_cavity=True` single-wall meshes (`g01`, `g02`, `g03`, `a01_torso`, `a01_legs`) ALREADY stripped
    # their inner lining: skip opposing-wall `-f.normal` raycast inner-wall classification so opposite sides of narrow
    # sleeves/collars are NEVER misclassified as inner lining (`0` false `inner_to_outer` vertex teleportations!).
    if single_wall:
        in_mask_arr = np.zeros(n_v, dtype=bool)
        pure_inner_vs: set[int] = set()
        is_outer_mask = np.ones(n_v, dtype=bool)
        inner_to_outer: dict[int, int] = {}
    else:
        import ue5_cloth_rbf as _cr_in
        in_mask_arr = _cr_in._classify_pure_inner_mask(obj, body_obj, pts_init)
        pure_inner_vs = set(np.flatnonzero(in_mask_arr).tolist())
        is_outer_mask = ~in_mask_arr
        # Bind every pure-inner lining vertex 1:1 to its nearest outer-shell vertex so double-wall thickness stays `100%` invariant!
        inner_to_outer = {}
        outer_idx_arr = np.flatnonzero(is_outer_mask)
        if pure_inner_vs and len(outer_idx_arr) > 0:
            from mathutils.kdtree import KDTree as _KDIn
            kd_in = _KDIn(len(outer_idx_arr))
            for ki_o, ovi_o in enumerate(outer_idx_arr):
                kd_in.insert(Vector(pts_init[int(ovi_o)].tolist()), ki_o)
            kd_in.balance()
            for ivi in pure_inner_vs:
                _, ki_hit, _ = kd_in.find(Vector(pts_init[ivi].tolist()))
                inner_to_outer[ivi] = int(outer_idx_arr[int(ki_hit)])
    w_data_last = np.zeros(n_v, dtype=np.float64)

    for it_out in range(max(1, int(outer_iters))):
        pts_cur = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
        nrms = _fresh_normals()
        w_data = np.zeros(n_v, dtype=np.float64)
        d_raw = np.zeros((n_v, 3), dtype=np.float64)

        for vi in range(n_v):
            if vi in detached_vs or (not is_outer_mask[vi]) or (protect_mask is not None and bool(protect_mask[vi])):
                continue
            p = Vector(pts_cur[vi].tolist())
            nv = Vector(nrms[vi].tolist())
            px, py, pz = float(p.x), float(p.y), float(p.z)
            ax = abs(px - sp_x)

            if mode == 'legs':
                if pz < pel_z - 0.025:
                    sd = 'l' if px >= sp_x else 'r'
                    c = wc.leg_axis_point(pz, jpos, sd)
                    rv = Vector((px - float(c.x), py - float(c.y), 0.0))
                    rn = float(rv.length)
                    if rn < 0.018:
                        continue
                    rd = rv / rn
                    if float(nv.dot(rd)) < -0.20:
                        continue
                    is_med = (rd.x * (float(c.x) - sp_x)) < -0.15
                    r_max = min(0.118, max(0.055, abs(float(c.x) - sp_x) - 0.002)) if is_med else 0.24
                    hb = bvh_b.ray_cast(c + rd * r_max, -rd, r_max - 0.008)[0]
                    if hb is None or ((float(hb.x) >= sp_x) != (sd == 'l')):
                        continue
                    r_body = float((hb - c).dot(rd))
                    ease, wt = leg_ease_m, 1.0
                else:
                    c = Vector((sp_x, sp_y, pz))
                    rv = Vector((px - sp_x, py - sp_y, 0.0))
                    rn = float(rv.length)
                    if rn < 0.04:
                        continue
                    rd = rv / rn
                    if float(nv.dot(rd)) < -0.20:
                        continue
                    r_body = _query_hull_radius(pz, sp_x, sp_y, float(rd.x), float(rd.y), zs_hull, hulls_xy)
                    if r_body < 0.04:
                        continue
                    ease, wt = leg_ease_m, 1.0
            else:
                # Top-of-shoulder / trapezius cap (`pz > ua_z - 0.015, ax in 0.065..ua_span+0.055, nv.z > 0.30`):
                if pz > ua_z - 0.015 and 0.065 < ax < ua_span + 0.055 and float(nv.z) > 0.30:
                    hz = bvh_b.ray_cast(Vector((px, py, nk_z + 0.18)), Vector((0.0, 0.0, -1.0)), 0.38)[0]
                    if hz is not None:
                        ease = torso_ease_m + 0.0012
                        wt = 1.0
                        if extra_ease_fn is not None:
                            ease, w_mul = extra_ease_fn(vi, p)
                            wt *= float(w_mul)
                        if wt > 1e-4:
                            gap_z = pz - float(hz.z)
                            if it_out == 0:
                                before_gaps.append(gap_z)
                            dz = float(np.clip((float(hz.z) + ease) - pz, -max_inward_m, max_outward_m))
                            w_data[vi] = wt
                            d_raw[vi] = np.array([0.0, 0.0, dz], dtype=np.float64)
                    continue

                is_arm = False
                sd = 'l' if px >= sp_x else 'r'
                ua, la, ha, au, af, lu2, lf2 = arm_axes[sd]
                tf = 0.0
                if mode != 'sleeveless_torso' and ax > ua_span - 0.005 and pz > pel_z + 0.01:
                    tu = float((p - ua).dot(au) / lu2)
                    tf = float((p - la).dot(af) / lf2)
                    c_u = ua + au * min(max(tu, 0.0), 1.0)
                    c_f = la + af * min(max(tf, 0.0), 1.0)
                    if (p - c_u).length <= (p - c_f).length:
                        c_a, u_seg, d_a = c_u, tu, (p - c_u).length
                    else:
                        c_a, u_seg, d_a = c_f, 1.0 + max(tf, 0.0), (p - c_f).length
                    if d_a < 0.165 or ax > ua_span + 0.045:
                        is_arm = True
                if is_arm and u_seg < 0.08 and pz > ua_z + 0.005 and ax < ua_span + 0.045:
                    is_arm = False
                if is_arm:
                    # Never clamp `c_a` to `hand` (`tf > 0.94`) and raycast axially onto bare hands/fingers, which
                    # previously yanked `SK_g01_LinenTunic`'s 2.5 cm wrist cuff band 10 cm down over the knuckles!
                    if tf > 0.94:
                        continue
                    rv = p - c_a
                    rn = float(rv.length)
                    if rn < 0.016 or rn > 0.175:
                        continue
                    rd = rv / rn
                    if float(nv.dot(rd)) < -0.20:
                        continue
                    hb = bvh_b.ray_cast(c_a + rd * 0.165, -rd, 0.155)[0]
                    if hb is None or abs(float(hb.x) - sp_x) < ua_span - 0.035:
                        continue
                    r_body = float((hb - c_a).dot(rd))
                    if r_body < 0.018:
                        continue
                    t_wr = min(max((u_seg - 1.0) / 0.85, 0.0), 1.0)
                    ease = sleeve_ease_m * (1.0 - t_wr) + wrist_ease_m * t_wr
                    wt = min(max((u_seg - 0.04) / 0.18, 0.30), 1.0)
                else:
                    if pz > nk_z + 0.025:
                        continue
                    c = Vector((sp_x, sp_y, pz))
                    rv = Vector((px - sp_x, py - sp_y, 0.0))
                    rn = float(rv.length)
                    if rn < 0.045:
                        continue
                    rd = rv / rn
                    if float(nv.dot(rd)) < -0.20:
                        continue
                    r_hull = _query_hull_radius(pz, sp_x, sp_y, float(rd.x), float(rd.y), zs_hull, hulls_xy)
                    if r_hull < 0.045:
                        continue
                    if pz < pel_z + 0.025:
                        if free_skirt_z and pz < pel_z - 0.015:
                            # Carry stiff molded double-walled leather hip tassets (`a01_torso`) rigidly down from the
                            # fitted waist belt via the screened Laplacian (`wt = 0.0`) -> ZERO inward hip crushing and
                            # ZERO double-wall inner-through-outer shark-teeth along the pentagonal bottom hem!
                            continue
                        if hang_skirt_straight and len(hip_hull) >= 3:
                            r_hip = _ray_convex_poly_radius(sp_x, sp_y, float(rd.x), float(rd.y), hip_hull)
                            r_body = max(r_hull, r_hip)
                        else:
                            r_body = r_hull
                        ease = skirt_ease_m
                        wt = 0.85
                    else:
                        r_body = r_hull
                        tw = min(max(abs(pz - waist_z) / 0.14, 0.0), 1.0)
                        w_wa = 1.0 - tw * tw * (3.0 - 2.0 * tw)
                        ease = torso_ease_m * (1.0 - w_wa) + w_ease * w_wa
                        wt = 1.0

            if extra_ease_fn is not None:
                ease, w_mul = extra_ease_fn(vi, p)
                wt *= float(w_mul)
            if wt <= 1e-4:
                continue

            gap = rn - r_body
            if it_out == 0:
                before_gaps.append(gap)
            in_cap = (
                sleeve_max_inward_m
                if (mode != 'legs' and is_arm and sleeve_max_inward_m is not None)
                else max_inward_m
            )
            delta_r = float(np.clip((r_body + ease) - rn, -in_cap, max_outward_m))
            w_data[vi] = wt
            d_raw[vi] = np.array([rd.x * delta_r, rd.y * delta_r, rd.z * delta_r], dtype=np.float64)

        rhs = w_data[:, None] * d_raw
        u_step = _solve_screened_laplacian_cg(n_v, e0_arr, e1_arr, ew_arr, w_data, rhs, lam=lam, max_iters=360)
        for ivi, ovi in inner_to_outer.items():
            u_step[ivi] = u_step[ovi]
        pts_nxt = pts_cur + u_step
        for vi in range(n_v):
            obj.data.vertices[vi].co = Vector(pts_nxt[vi].tolist())
        obj.data.update()
        w_data_last = w_data

    # Smooth protective safety pass (`lam = 2.5`) on BOTH outer vertices AND coarse triangle chords (`body -> garment`!)
    # Checking dense `body_obj` vertices against outer garment triangles catches 100% of curved-surface chord pokes
    # across coarse 4-6 cm chest/shoulder/forearm triangles without inflating the entire garment!
    obj.data.calc_loop_triangles()
    out_tris_sf = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in obj.data.loop_triangles
        if all(is_outer_mask[vi] and vi not in detached_vs for vi in lt.vertices)
    ]
    if min_safety_clr_m > 0.0:
        b_nrms_w = np.array([(b_mw.to_3x3() @ v.normal).normalized()[:] for v in body_obj.data.vertices], dtype=np.float64)
        for _sp in range(3):
            pts_cur = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
            nrms_sf = _fresh_normals()
            w_sf = np.zeros(n_v, dtype=np.float64)
            d_sf = np.zeros((n_v, 3), dtype=np.float64)
            n_poke = 0
            # 1) Garment outer vertices vs body BVH (never push inward-facing inner-wall normals outward!)
            for vi in range(n_v):
                if vi in detached_vs or (not is_outer_mask[vi]) or (protect_mask is not None and bool(protect_mask[vi])):
                    continue
                p = Vector(pts_cur[vi].tolist())
                if float(p.z) > nk_z + 0.03:
                    continue
                loc, nrm, _, dist = bvh_b.find_nearest(p[:])
                if loc is not None and nrm is not None and dist < 0.045:
                    if float(Vector(nrms_sf[vi].tolist()).dot(nrm)) < -0.20:
                        continue
                    sd_v = float((p - loc).dot(nrm))
                    if sd_v < min_safety_clr_m:
                        push = min(min_safety_clr_m - sd_v, 0.028)
                        w_sf[vi] = 1.0
                        d_sf[vi] = np.array([nrm.x * push, nrm.y * push, nrm.z * push], dtype=np.float64)
                        n_poke += 1
            # 2) Reverse body-vertex -> outer-garment-triangle check (catches coarse-triangle sagitta pokes!)
            if out_tris_sf:
                bvh_g_out = BVHTree.FromPolygons(pts_cur.tolist(), out_tris_sf, all_triangles=True)
                # Restrict body sample to garment Z bbox so legs don't waste time on head/feet
                g_z0, g_z1 = float(pts_cur[:, 2].min()) + 0.015, min(float(pts_cur[:, 2].max()) - 0.010, nk_z + 0.025)
                b_cand_mask = (b_pts_w[:, 2] >= g_z0) & (b_pts_w[:, 2] <= g_z1)
                if mode == 'sleeveless_torso':
                    b_cand_mask &= (np.abs(b_pts_w[:, 0] - sp_x) <= ua_span - 0.012) | (b_pts_w[:, 2] < ua_z - 0.16)
                elif mode == 'sleeved_torso':
                    # Exclude bare wrist/hand/finger body vertices (`tf > 0.90` past `lowerarm -> hand`) so bare hands
                    # beyond the open wrist cuff rim NEVER drag the 2.5 cm cuff band down over the knuckles!
                    for _sd_h in ('l', 'r'):
                        _ua_h, _la_h, _ha_h, _au_h, _af_h, _lu2_h, _lf2_h = arm_axes[_sd_h]
                        _sgn_h = 1.0 if _sd_h == 'l' else -1.0
                        _la_np = np.array(_la_h[:], dtype=np.float64)
                        _af_np = np.array(_af_h[:], dtype=np.float64)
                        _tf_b = ((b_pts_w - _la_np[None, :]) @ _af_np) / _lf2_h
                        _on_side = ((b_pts_w[:, 0] - sp_x) * _sgn_h > ua_span + 0.04)
                        b_cand_mask &= ~(_on_side & (_tf_b > 0.90))
                b_cand = np.flatnonzero(b_cand_mask)
                for bi in b_cand:
                    pb = Vector(b_pts_w[bi].tolist())
                    nb = Vector(b_nrms_w[bi].tolist())
                    # Skip open V-neck / throat front keyhole on torso & sleeveless vest
                    if mode in ('sleeved_torso', 'sleeveless_torso') and abs(float(pb.x) - sp_x) < 0.055 and float(pb.y) < sp_y - 0.02 and float(pb.z) > nk_z - 0.175:
                        continue
                    loc_g, nrm_g, fi_g, dist_g = bvh_g_out.find_nearest(pb[:])
                    if loc_g is None or fi_g is None or dist_g > 0.028:
                        continue
                    # Only enforce where outer garment triangle actually faces the same outward direction as body skin!
                    if float(nrm_g.dot(nb)) < 0.35:
                        continue
                    # Signed depth of body vertex OUTSIDE garment face (> 0 = poking out; > -min_clr = too close!)
                    depth = float((pb - loc_g).dot(nrm_g))
                    need_push = depth + min_safety_clr_m
                    if need_push > 0.0005:
                        push = min(need_push, 0.024)
                        tri_v = out_tris_sf[int(fi_g)]
                        # Skip if triangle is far from body (open sleeve cuff / collar rim)
                        if all((pts_cur[tv] - b_pts_w[bi]).dot(pts_cur[tv] - b_pts_w[bi]) < 0.085 ** 2 for tv in tri_v):
                            for tv in tri_v:
                                if protect_mask is not None and bool(protect_mask[tv]):
                                    continue
                                vec_p = np.array([nrm_g.x * push, nrm_g.y * push, nrm_g.z * push], dtype=np.float64)
                                if float(np.linalg.norm(vec_p)) > float(np.linalg.norm(d_sf[tv])):
                                    w_sf[tv] = 1.0
                                    d_sf[tv] = vec_p
                                    n_poke += 1
            if n_poke == 0:
                break
            u_sf = _solve_screened_laplacian_cg(n_v, e0_arr, e1_arr, ew_arr, w_sf, w_sf[:, None] * d_sf, lam=2.4, max_iters=160)
            pts_nxt = pts_cur + u_sf
            # Smooth residual lift (`lam = 0.65`) where smoothing damped below `d_sf` — ZERO harsh single-vertex spikes!
            w_res = np.zeros(n_v, dtype=np.float64)
            d_res = np.zeros((n_v, 3), dtype=np.float64)
            for vi in range(n_v):
                if w_sf[vi] > 0.5:
                    dn = float(np.linalg.norm(d_sf[vi]))
                    if dn > 1e-6:
                        udir = d_sf[vi] / dn
                        proj = float(np.dot(u_sf[vi], udir))
                        if proj < dn - 0.0005:
                            w_res[vi] = 1.0
                            d_res[vi] = udir * min(dn - proj, 0.012)
            if np.any(w_res > 0.5):
                pts_nxt = pts_nxt + _solve_screened_laplacian_cg(n_v, e0_arr, e1_arr, ew_arr, w_res, w_res[:, None] * d_res, lam=0.65, max_iters=120)
            for ivi, ovi in inner_to_outer.items():
                pts_nxt[ivi] = pts_cur[ivi] + (pts_nxt[ovi] - pts_cur[ovi])
            for vi in range(n_v):
                obj.data.vertices[vi].co = Vector(pts_nxt[vi].tolist())
            obj.data.update()

    # Keep pure interior double-wall lining vertices recessed strictly `-10.5 mm` inside the final outer shell
    # (keeping 3 cm rolled collar/cuff/hem lips crisp at `-3.5 mm` -> ZERO coarse chest-triangle pokes, ZERO holes!)
    if pure_inner_vs:
        obj.data.calc_loop_triangles()
        out_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in obj.data.loop_triangles
            if all(is_outer_mask[vi] for vi in lt.vertices)
        ]
        if out_tris:
            bvh_out = BVHTree.FromPolygons([v.co[:] for v in obj.data.vertices], out_tris, all_triangles=True)
            z_hem_c = float(pts_init[:, 2].min())
            h_lc, h_rc = jpos.get('hand_l'), jpos.get('hand_r')
            for vi in pure_inner_vs:
                p = obj.data.vertices[vi].co
                p0_c = Vector(pts_init[vi].tolist())
                is_rim_c = (
                    (float(p0_c.z) < z_hem_c + 0.028)
                    or (float(p0_c.z) > nk_z - 0.135 and abs(float(p0_c.x) - sp_x) < 0.088)
                    or (h_lc is not None and h_rc is not None and min((p0_c - h_lc).length, (p0_c - h_rc).length) < 0.055)
                )
                ins_c = 0.0035 if is_rim_c else 0.0105
                loc, nrm, _, dist = bvh_out.find_nearest(p[:])
                if loc is not None and nrm is not None and dist < 0.045:
                    if float((p - loc).dot(nrm)) > -(ins_c - 0.0005):
                        obj.data.vertices[vi].co = loc - nrm * ins_c
            obj.data.update()

    # Measure after stats
    pts_fin = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    after_gaps: list[float] = []
    for vi in range(n_v):
        if w_data_last[vi] <= 1e-4:
            continue
        p = obj.data.vertices[vi].co
        loc, nrm, _, _ = bvh_b.find_nearest(p[:])
        if loc is not None and nrm is not None:
            after_gaps.append(float((p - loc).dot(nrm)))

    bg = np.asarray(before_gaps, dtype=np.float64) if before_gaps else np.zeros(1)
    ag = np.asarray(after_gaps, dtype=np.float64) if after_gaps else np.zeros(1)
    u_tot = pts_fin - pts_init
    stats = {
        'beforeMedMm': round(float(np.median(bg)) * 1000.0, 2),
        'beforeP90Mm': round(float(np.percentile(bg, 90)) * 1000.0, 2),
        'afterMedMm': round(float(np.median(ag)) * 1000.0, 2),
        'afterP90Mm': round(float(np.percentile(ag, 90)) * 1000.0, 2),
        'afterP05Mm': round(float(np.percentile(ag, 5)) * 1000.0, 2),
        'meanDispMm': round(float(np.mean(np.linalg.norm(u_tot, axis=1))) * 1000.0, 2),
    }
    print(f'  [two-sided-cage:{mode}] {obj.name}: med {stats["beforeMedMm"]:+.1f}->{stats["afterMedMm"]:+.1f}mm, p90 {stats["beforeP90Mm"]:+.1f}->{stats["afterP90Mm"]:+.1f}mm, p05={stats["afterP05Mm"]:+.1f}mm (mean|U|={stats["meanDispMm"]:.1f}mm)', flush=True)
    return stats
