"""Reusable landmark-anchored tailor-panel geometry and isometric metric-UV primitives.

Shared by `garment_quad.py` across modular garment builders so every panel (Front, Back, Sleeves)
projects cleanly onto the posed canonical body/host surface with sloped shoulders, outward clearance,
bilateral symmetry, and zero-distortion uniform-scale UVs.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (garment_panel.py): procedural cylindrical cloth/sleeve panel generator; use ue5_donor_transfer.py instead.")


import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_body


def spine_center(z: float, jpos: dict[str, Vector]) -> tuple[float, float]:
    """Interpolate the skeleton spine centerline (x, y) smoothly at height z."""
    chain = [jpos[k] for k in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'head') if k in jpos]
    chain.sort(key=lambda v: v.z)
    if z <= chain[0].z:
        return float(chain[0].x), float(chain[0].y)
    if z >= chain[-1].z:
        return float(chain[-1].x), float(chain[-1].y)
    for a, b in zip(chain[:-1], chain[1:]):
        if a.z <= z <= b.z:
            t = (z - a.z) / max(b.z - a.z, 1e-6)
            return float(a.x + (b.x - a.x) * t), float(a.y + (b.y - a.y) * t)
    return float(jpos['spine_03'].x), float(jpos['spine_03'].y)


def build_dress_form_bvh(body_obj, strip_groups: tuple[str, ...] = ('upperarm', 'lowerarm', 'hand')):
    """Build a watertight smooth tailor's dress-form BVH (sealing stripped arm/neck openings so rays never miss!)."""
    eff_strip = tuple(strip_groups)
    if any(g in ('hand', 'lowerarm', 'upperarm') for g in eff_strip):
        eff_strip = eff_strip + ('thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal', 'wrist')
    src = garment_body.strip_group_faces_copy(body_obj, '_DressFormTmp', eff_strip) if eff_strip else body_obj
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bm.verts.ensure_lookup_table()
    # Seal EVERY open armhole/neck/leg socket left by stripping limbs so the torso dress-form is 100% watertight!
    for _ in range(2):
        b_edges = [e for e in bm.edges if e.is_boundary]
        if not b_edges:
            break
        res = bmesh.ops.holes_fill(bm, edges=b_edges, sides=256)
        if res.get('faces'):
            bmesh.ops.triangulate(bm, faces=res['faces'])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    # Subdivide long armhole-cap edges once so smoothing rounds the dress-form shoulder cap cleanly!
    long_e = [e for e in bm.edges if e.calc_length() > 0.035]
    if long_e:
        bmesh.ops.subdivide_edges(bm, edges=long_e, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    for _ in range(18):
        moves = {}
        for v in bm.verts:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            if not nbs:
                continue
            avg = sum(nbs, Vector()) / len(nbs)
            proj = float((avg - v.co).dot(v.normal))
            if proj > 0.0:
                moves[v] = v.co + v.normal * min(proj * 0.70, 0.006)
        for v, p in moves.items():
            v.co = p
        bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    if src is not body_obj:
        bpy.data.objects.remove(src, do_unlink=True)
    return bvh


def build_arms_only_bvh(body_obj):
    """Build a BVH containing strictly arm/hand faces so sleeve raycasts never hit hips or shorts."""
    arm_keys = ('upperarm', 'lowerarm', 'hand')
    keep_groups = {vg.index for vg in body_obj.vertex_groups if any(k in vg.name.lower() for k in arm_keys)}
    tmp = body_obj.copy()
    tmp.data = body_obj.data.copy()
    tmp.name = '_ArmsOnlyTmp'
    bpy.context.collection.objects.link(tmp)
    arm_v = {v.index for v in tmp.data.vertices if any(g.group in keep_groups and g.weight > 0.25 for g in v.groups)}
    bm = bmesh.new()
    bm.from_mesh(tmp.data)
    del_f = [f for f in bm.faces if not any(v.index in arm_v for v in f.verts)]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context='FACES')
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    bpy.data.objects.remove(tmp, do_unlink=True)
    return bvh


def sample_shoulder_ridge_curve(
    bvhs: list[BVHTree],
    jpos: dict[str, Vector],
    nu_sh: int,
    x_neck: float,
    x_outer: float,
    lift_m: float,
    z_fallback_neck: float,
    z_fallback_outer: float,
) -> list[Vector]:
    """Measure and fair the sloped +X human shoulder-top ridge from acromion (k=0) to clavicle neck base (k=nu_sh)."""
    neck, clav_l, ua_l = jpos['neck_01'], jpos['clavicle_l'], jpos['upperarm_l']
    torso_len = float(neck.z - jpos['pelvis'].z)
    # Stay strictly above the real trapezius ridge (~neck.z+0.02m) and strictly below the skull/jaw!
    z_cap = float(neck.z + torso_len * 0.036)
    z_hi = z_cap + 0.030
    z_lo_lim = float(ua_l.z - 0.04)
    ridge = []
    for k in range(nu_sh + 1):
        t = k / float(nu_sh)
        x_abs = x_outer * (1.0 - t) + x_neck * t
        y_est = float(ua_l.y * (1.0 - t) + neck.y * t)
        z_lin = z_fallback_outer * (1.0 - t) + z_fallback_neck * t
        best_z, best_y = None, y_est
        for dy in (-0.022, -0.011, 0.0, 0.011, 0.022):
            for bvh in bvhs:
                loc, nrm, _, _ = bvh.ray_cast(Vector((x_abs, y_est + dy, z_hi)), Vector((0.0, 0.0, -1.0)), z_hi - z_lo_lim)
                if loc is not None and nrm.z > 0.25 and loc.z <= z_cap and (best_z is None or loc.z > best_z):
                    best_z, best_y = float(loc.z), float(loc.y)
        z_final = min(max(best_z, z_lin), z_cap) if best_z is not None else z_lin
        ridge.append(Vector((x_abs, best_y, z_final + lift_m)))
    for _ in range(4):
        for k in range(1, nu_sh):
            ridge[k] = ridge[k] * 0.4 + (ridge[k - 1] + ridge[k + 1]) * 0.3
    return ridge


def raycast_surface_radius(
    bvhs: list[BVHTree],
    extra_offsets: list[float],
    cx: float,
    cy: float,
    z: float,
    ang: float,
    ease_m: float,
    min_rx: float,
    min_ry: float,
) -> tuple[Vector, bool]:
    """Cast an inward horizontal ray at (z, ang) against host BVHs; returns (point, did_hit)."""
    dx, dy = math.sin(ang), -math.cos(ang)
    rdir = Vector((dx, dy, 0.0)).normalized()
    orig = Vector((cx, cy, z)) + rdir * 0.55
    r_floor = math.sqrt((min_rx * dx) ** 2 + (min_ry * dy) ** 2)
    r_hit = r_floor
    did_hit = False
    for bvh, off in zip(bvhs, extra_offsets):
        loc, _, _, _ = bvh.ray_cast(orig, -rdir, 0.54)
        if loc is not None:
            r_cur = float((loc - Vector((cx, cy, z))).dot(rdir)) + off
            if r_cur > 0.04:
                did_hit = True
                if r_cur > r_hit:
                    r_hit = r_cur
    r_fin = r_hit + ease_m
    return Vector((cx + dx * r_fin, cy + dy * r_fin, z)), did_hit


def fill_missed_upper_rows(arr: np.ndarray, hit_mask: np.ndarray, r_start: int):
    """Interpolate any upper-shoulder rows where horizontal rays shot over the sloping shoulder cleanly to the top rim."""
    nv = arr.shape[0] - 1
    nu = arr.shape[1] - 1
    for c in range(nu + 1):
        # Find highest clean hit row below top rim
        r = r_start
        while r < nv:
            if not hit_mask[r, c]:
                r0 = max(r - 1, 0)
                r1 = r + 1
                while r1 < nv and not hit_mask[r1, c]:
                    r1 += 1
                p0, p1 = arr[r0, c].copy(), arr[r1, c].copy()
                span = max(r1 - r0, 1)
                for rk in range(r0 + 1, r1):
                    t = (rk - r0) / float(span)
                    arr[rk, c, 0] = p0[0] * (1.0 - t) + p1[0] * t
                    arr[rk, c, 1] = p0[1] * (1.0 - t) + p1[1] * t
                r = r1
            else:
                r += 1
        # Smooth upper shoulder column profile (x, y) monotonically into top rim so ZERO jagged overhang teeth occur!
        for _ in range(6):
            for rk in range(max(r_start, 1), nv):
                arr[rk, c, 0] = 0.4 * arr[rk, c, 0] + 0.3 * (arr[rk - 1, c, 0] + arr[rk + 1, c, 0])
                arr[rk, c, 1] = 0.4 * arr[rk, c, 1] + 0.3 * (arr[rk - 1, c, 1] + arr[rk + 1, c, 1])


def symmetrize_panel_array(arr: np.ndarray, spine_x: float):
    """Enforce strict +/-X bilateral symmetry across columns c <-> nu - c."""
    nu = arr.shape[1] - 1
    for c in range(nu // 2):
        mc = nu - c
        ax = 0.5 * (arr[:, c, 0] - arr[:, mc, 0])
        ay = 0.5 * (arr[:, c, 1] + arr[:, mc, 1])
        az = 0.5 * (arr[:, c, 2] + arr[:, mc, 2])
        arr[:, c, 0], arr[:, mc, 0] = ax, -ax
        arr[:, c, 1], arr[:, mc, 1] = ay, ay
        arr[:, c, 2], arr[:, mc, 2] = az, az
    if nu % 2 == 0:
        arr[:, nu // 2, 0] = spine_x


def enforce_outward_clearance(bm: bmesh.types.BMesh, bvhs: list[BVHTree], clearances: list[float], iters: int = 3):
    """Push any vertex encroaching closer than clearance strictly outward along the host surface normal."""
    for _ in range(iters):
        bm.normal_update()
        moved = 0
        for v in bm.verts:
            for bvh, clr in zip(bvhs, clearances):
                loc, bn, _, dist = bvh.find_nearest(v.co)
                if loc is None or dist > 0.08:
                    continue
                signed = float((v.co - loc).dot(bn))
                if signed < clr and float(v.normal.dot(bn)) > -0.25:
                    v.co += bn.normalized() * (clr - signed)
                    moved += 1
        if moved == 0:
            break
    bm.normal_update()


def smooth_panel_interior(
    grid: list[list[bmesh.types.BMVert]],
    locked: set[bmesh.types.BMVert],
    iters: int = 5,
    z_lock_rows: set[int] = (),
    bvhs: list[BVHTree] = (),
    clearances: list[float] = (),
):
    """Fair a rectangular panel grid smoothly while locking boundary/seam/hem positions."""
    nr, nc = len(grid), len(grid[0])
    for _ in range(iters):
        moves = {}
        for r in range(nr):
            for c in range(nc):
                v = grid[r][c]
                if v in locked:
                    continue
                nbs = []
                if r > 0:
                    nbs.append(grid[r - 1][c].co)
                if r < nr - 1:
                    nbs.append(grid[r + 1][c].co)
                if c > 0:
                    nbs.append(grid[r][c - 1].co)
                if c < nc - 1:
                    nbs.append(grid[r][c + 1].co)
                if not nbs:
                    continue
                avg = sum(nbs, Vector()) / len(nbs)
                moves[v] = Vector((
                    0.45 * v.co.x + 0.55 * avg.x,
                    0.45 * v.co.y + 0.55 * avg.y,
                    v.co.z if r in z_lock_rows else (0.45 * v.co.z + 0.55 * avg.z),
                ))
        for v, p in moves.items():
            v.co = p
        if bvhs:
            for v in moves:
                for bvh, clr in zip(bvhs, clearances):
                    loc, bn, _, dist = bvh.find_nearest(v.co)
                    if loc is not None and dist < 0.05:
                        signed = float((v.co - loc).dot(bn))
                        if signed < clr:
                            v.co += bn.normalized() * (clr - signed)


def compute_panel_arc_coords(
    grid: list[list[bmesh.types.BMVert]],
    u_anchor_col: int,
    u_sign: float = 1.0,
    u_offset_per_row: list[float] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute true 3D isometric arc-length coordinates (s_u, s_v) in meters on a (nr, nc) panel grid."""
    nr, nc = len(grid), len(grid[0])
    su = np.zeros((nr, nc), dtype=np.float64)
    sv = np.zeros((nr, nc), dtype=np.float64)
    for r in range(nr):
        su[r, u_anchor_col] = u_offset_per_row[r] if u_offset_per_row is not None else 0.0
        for c in range(u_anchor_col + 1, nc):
            su[r, c] = su[r, c - 1] + u_sign * (grid[r][c].co - grid[r][c - 1].co).length
        for c in range(u_anchor_col - 1, -1, -1):
            su[r, c] = su[r, c + 1] - u_sign * (grid[r][c + 1].co - grid[r][c].co).length
    for c in range(nc):
        sv[0, c] = 0.0
        for r in range(1, nr):
            sv[r, c] = sv[r - 1, c] + (grid[r][c].co - grid[r - 1][c].co).length
    return su, sv


def panel_island_uvs(faces_rc, su: np.ndarray, sv: np.ndarray, u_flip: float = 1.0):
    """Build positive-winding per-face UV loops for a grid panel."""
    return [
        (f, [
            (u_flip * su[r, c], sv[r, c]),
            (u_flip * su[r, c + 1], sv[r, c + 1]),
            (u_flip * su[r + 1, c + 1], sv[r + 1, c + 1]),
            (u_flip * su[r + 1, c], sv[r + 1, c]),
        ])
        for f, r, c in faces_rc
    ]


def pack_metric_uv_islands(bm: bmesh.types.BMesh, islands, margin: float = 0.030):
    """Write zero-distortion, uniform-scale metric panel UVs into [0, 1]^2 with 2-row shelf packing."""
    uv_lay = bm.loops.layers.uv.verify()
    boxes, norm_islands = [], []
    for isl in islands:
        us = [u for _, coords in isl for u, _ in coords]
        vs = [v for _, coords in isl for _, v in coords]
        u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
        boxes.append((u1 - u0, v1 - v0))
        norm_islands.append([(f, [(u - u0, v - v0) for u, v in coords]) for f, coords in isl])

    # Choose optimal 1-row or 2-row shelf split across ALL split indices to maximize 2K texel utilization!
    n = len(norm_islands)
    best_cfg = None
    for split in range(1, n + 1):
        r0, r1 = list(range(split)), list(range(split, n))
        w0, h0 = sum(boxes[i][0] for i in r0), max((boxes[i][1] for i in r0), default=0.0)
        w1, h1 = sum(boxes[i][0] for i in r1), max((boxes[i][1] for i in r1), default=0.0)
        aw = 1.0 - margin * (max(len(r0), len(r1)) + 1)
        ah = 1.0 - margin * (3 if r1 else 2)
        sc = min(aw / max(w0, w1, 1e-4), ah / max(h0 + h1, 1e-4))
        if best_cfg is None or sc > best_cfg[0]:
            best_cfg = (sc, r0, r1, h0)
    scale, row0, row1, h0 = best_cfg

    def place_row(idxs: list[int], y_base: float):
        x_cur = margin
        for idx in idxs:
            for f, coords in norm_islands[idx]:
                for lp, (u, v) in zip(f.loops, coords):
                    lp[uv_lay].uv = Vector((x_cur + u * scale, y_base + v * scale))
            x_cur += boxes[idx][0] * scale + margin

    place_row(row0, margin)
    if row1:
        place_row(row1, margin * 2.0 + h0 * scale)


def raise_stepped_tailoring_band(
    bm: bmesh.types.BMesh,
    faces: list[bmesh.types.BMFace],
    bevel_w_m: float = 0.0022,
    height_m: float = 0.0026,
    recess_ditch_m: float = 0.0007,
) -> tuple[set[bmesh.types.BMVert], set[bmesh.types.BMVert]]:
    """Raise a tailored trim band (collar, V-placket, cuff, hem) into crisp 3D stepped relief (spike-free!)."""
    if not faces:
        return set(), set()
    fset = set(faces)
    outer_border_edges = [
        e for e in bm.edges
        if not e.is_boundary and sum(1 for lf in e.link_faces if lf in fset) == 1
    ]
    ditch_verts = {v for e in outer_border_edges for v in e.verts}
    # Snapshot pre-inset positions of border verts so we can guarantee zero corner-miter spikes!
    bm.normal_update()
    pre_pos = {v: v.co.copy() for v in bm.verts}
    res = bmesh.ops.inset_region(
        bm,
        faces=list(fset),
        thickness=bevel_w_m,
        depth=height_m,
        use_boundary=False,
        use_even_offset=False,
        use_interpolate=True,
        use_relative_offset=False,
        use_edge_rail=False,
    )
    wall_faces = set(res.get('faces', ()))
    # Clamp any newly inset vertex that miter-overshot its nearest border anchor beyond 3x bevel+height
    max_step = bevel_w_m * 2.8 + height_m * 2.2
    for f in wall_faces:
        for v in f.verts:
            if v in pre_pos:
                d = v.co - pre_pos[v]
                if d.length > max_step:
                    v.co = pre_pos[v] + d.normalized() * max_step
            else:
                anchors = [pre_pos[e.other_vert(v)] for e in v.link_edges if e.other_vert(v) in pre_pos]
                if anchors:
                    ref = min(anchors, key=lambda p: (v.co - p).length)
                    d = v.co - ref
                    if d.length > max_step:
                        v.co = ref + d.normalized() * max_step
    for f in wall_faces:
        f.smooth = False
        for e in f.edges:
            if not e.is_boundary:
                l_in = sum(1 for lf in e.link_faces if lf in wall_faces)
                if l_in == 1:
                    e.smooth = False
    if recess_ditch_m > 0.0:
        bm.normal_update()
        for v in ditch_verts:
            if v.is_valid and not v.is_boundary:
                v.co -= v.normal.normalized() * recess_ditch_m
    raised_verts = {v for f in fset for v in f.verts if v.is_valid}
    bm.normal_update()
    return raised_verts, ditch_verts


def apply_donor_macro_folds(obj, donor_bvh: BVHTree | None, max_amp_m: float = 0.0020, exclude_vgs: tuple[str, ...] = ()):
    """Project subtle band-passed cloth fold relief from Meshy outer shell onto interior torso cloth only."""
    if donor_bvh is None or max_amp_m <= 0.0:
        return
    mesh = obj.data
    n_v = len(mesh.vertices)
    ex_idxs = {vg.index for vg in obj.vertex_groups if vg.name in exclude_vgs}
    locked = {v.index for v in mesh.vertices if any(g.group in ex_idxs and g.weight > 0.25 for g in v.groups)}
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    for v in bm.verts:
        if v.is_boundary:
            locked.add(v.index)
            for e in v.link_edges:
                locked.add(e.other_vert(v).index)
    raw = np.zeros(n_v, dtype=np.float64)
    for v in bm.verts:
        if v.index in locked:
            continue
        loc, dn, _, dist = donor_bvh.find_nearest(v.co)
        if loc is not None and dist < 0.028 and float(v.normal.dot(dn)) > 0.55:
            raw[v.index] = float((loc - v.co).dot(v.normal))
    adj = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    low = raw.copy()
    for _ in range(12):
        nxt = low.copy()
        for i, nbs in enumerate(adj):
            if nbs:
                nxt[i] = 0.4 * low[i] + 0.6 * float(np.mean(low[nbs]))
        low = nxt
    hp = raw - low
    for _ in range(2):
        nxt = hp.copy()
        for i, nbs in enumerate(adj):
            if nbs:
                nxt[i] = 0.5 * hp[i] + 0.5 * float(np.mean(hp[nbs]))
        hp = nxt
    for v in bm.verts:
        if v.index not in locked:
            d = max(-max_amp_m * 0.40, min(max_amp_m, float(hp[v.index]) * 0.45))
            v.co += v.normal.normalized() * d
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
