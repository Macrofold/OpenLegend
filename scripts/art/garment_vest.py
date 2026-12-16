"""True 45-degree diamond-edge 3D quilted vest & U-wrapped rolled leather binding generator (g02).

Authors `g02_scout_vest` over fitted `g01_linen_tunic` with:
  - Smooth Set-A sloped shoulder straps & C-curve armholes (zero flared shoulder wings)
  - True 45-degree rotated 4x4-quad-per-diamond quilted wool topology so BOTH +45 and -45
    stitch valleys are exact creased mesh edge loops and every diamond puffs in bare clay
  - Real 3D U-wrapped rolled leather piping (armholes, V-neck, back neck, bottom hem) plus
    wider flat-beveled vertical front leather placket bands (26 mm) matching g02-setA-front
  - Balanced 2-row wool + top leather-strip metric 2K UV packing (~80% texel fill)
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (garment_vest.py): procedural cylindrical vest synthesizer + trim cutter; use ue5_donor_transfer.py instead.")


import json
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_body
import garment_panel as gp


def _build_panel_2d_lookup(arr: np.ndarray, su: np.ndarray, sv: np.ndarray):
    """Build a 2D (su, sv) BVH + triangle attribute tables for exact smooth 3D surface & normal lift."""
    nr, nc = arr.shape[0], arr.shape[1]
    # Compute smooth per-grid-vertex outward normals from grid tangents
    nrm = np.zeros_like(arr)
    for r in range(nr):
        r0, r1 = max(r - 1, 0), min(r + 1, nr - 1)
        for c in range(nc):
            c0, c1 = max(c - 1, 0), min(c + 1, nc - 1)
            du = arr[r, c1] - arr[r, c0]
            dv = arr[r1, c] - arr[r0, c]
            n = np.cross(du, dv)
            ln = float(np.linalg.norm(n))
            nrm[r, c] = n / ln if ln > 1e-8 else np.array([0.0, 1.0, 0.0])

    bm2 = bmesh.new()
    v2 = [[bm2.verts.new(Vector((float(su[r, c]), float(sv[r, c]), 0.0))) for c in range(nc)] for r in range(nr)]
    tris_p3, tris_n3, tris_uv2 = [], [], []
    for r in range(nr - 1):
        for c in range(nc - 1):
            for (r0, c0), (r1, c1), (r2, c2) in (
                ((r, c), (r, c + 1), (r + 1, c + 1)),
                ((r, c), (r + 1, c + 1), (r + 1, c)),
            ):
                p2_0, p2_1, p2_2 = v2[r0][c0].co, v2[r1][c1].co, v2[r2][c2].co
                if (p2_1 - p2_0).cross(p2_2 - p2_0).length < 1e-9:
                    continue
                bm2.faces.new((v2[r0][c0], v2[r1][c1], v2[r2][c2]))
                tris_uv2.append((p2_0.copy(), p2_1.copy(), p2_2.copy()))
                tris_p3.append((Vector(arr[r0, c0].tolist()), Vector(arr[r1, c1].tolist()), Vector(arr[r2, c2].tolist())))
                tris_n3.append((Vector(nrm[r0, c0].tolist()), Vector(nrm[r1, c1].tolist()), Vector(nrm[r2, c2].tolist())))
    bm2.faces.ensure_lookup_table()
    bvh2 = BVHTree.FromBMesh(bm2)
    bm2.free()
    return bvh2, tris_uv2, tris_p3, tris_n3


def _eval_2d_surface(bvh2: BVHTree, tris_uv2, tris_p3, tris_n3, u: float, v: float):
    """Map 2D metric (u, v) cleanly onto 3D (pos, normal, snapped_u, snapped_v, dist_outside)."""
    loc, _, fi, dist = bvh2.find_nearest(Vector((u, v, 0.0)))
    if loc is None or fi is None:
        return None
    a, b, c = tris_uv2[fi]
    v0, v1, v2 = b - a, c - a, loc - a
    d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
    d20, d21 = v2.dot(v0), v2.dot(v1)
    denom = d00 * d11 - d01 * d01
    if abs(denom) < 1e-12:
        w1 = w2 = 1.0 / 3.0
    else:
        w1 = (d11 * d20 - d01 * d21) / denom
        w2 = (d00 * d21 - d01 * d20) / denom
    w0 = 1.0 - w1 - w2
    w0, w1, w2 = max(0.0, min(1.0, w0)), max(0.0, min(1.0, w1)), max(0.0, min(1.0, w2))
    ws = max(w0 + w1 + w2, 1e-8)
    w0, w1, w2 = w0 / ws, w1 / ws, w2 / ws
    p0, p1, p2 = tris_p3[fi]
    n0, n1, n2 = tris_n3[fi]
    pos = p0 * w0 + p1 * w1 + p2 * w2
    nrm = (n0 * w0 + n1 * w1 + n2 * w2)
    nrm = nrm.normalized() if nrm.length > 1e-6 else Vector((0.0, 1.0, 0.0))
    return pos, nrm, float(loc.x), float(loc.y), float(dist)


def _add_45deg_quilted_panel(
    bm: bmesh.types.BMesh,
    arr: np.ndarray,
    su: np.ndarray,
    sv: np.ndarray,
    body_bvh: BVHTree,
    pitch: float,
    open_border_pts: list[Vector],
    open_border_w: list[float],
    sub_k: int = 4,
    u_flip_uv: float = 1.0,
) -> tuple[list[tuple[bmesh.types.BMFace, list[tuple[float, float]]]], list[tuple[bmesh.types.BMFace, list[tuple[float, float]]]]]:
    """Generate a true 45-degree diamond-edge 3D quilted wool panel tucked cleanly underneath all rolled leather trim."""
    bvh2, tris_uv2, tris_p3, tris_n3 = _build_panel_2d_lookup(arr, su, sv)

    # Orient grid normals strictly outward against body_bvh
    mid_r, mid_c = arr.shape[0] // 2, arr.shape[1] // 2
    p_chk = Vector(arr[mid_r, mid_c].tolist())
    res_chk = _eval_2d_surface(bvh2, tris_uv2, tris_p3, tris_n3, float(su[mid_r, mid_c]), float(sv[mid_r, mid_c]))
    loc_b, bn_b, _, _ = body_bvh.find_nearest(p_chk)
    flip_n = bool(res_chk is not None and loc_b is not None and res_chk[1].dot(bn_b) < 0.0)

    b_pts_arr = np.array([[p.x, p.y, p.z] for p in open_border_pts], dtype=np.float64)
    b_w_arr = np.array(open_border_w, dtype=np.float64)

    # Diamond coordinates a = (u + v) / pitch, b = (u - v) / pitch
    a_all = (su + sv) / pitch
    b_all = (su - sv) / pitch
    a0, a1 = int(math.floor(float(a_all.min()) * sub_k)) - 1, int(math.ceil(float(a_all.max()) * sub_k)) + 1
    b0, b1 = int(math.floor(float(b_all.min()) * sub_k)) - 1, int(math.ceil(float(b_all.max()) * sub_k)) + 1

    # Cache snapped lattice vertices (ia, ib) -> (BMVert, su_c, sv_c, is_inside)
    v_cache: dict[tuple[int, int], tuple[bmesh.types.BMVert, float, float, bool]] = {}

    def get_vert(ia: int, ib: int):
        key = (ia, ib)
        if key in v_cache:
            return v_cache[key]
        a_f, b_f = ia / float(sub_k), ib / float(sub_k)
        u_raw = 0.5 * pitch * (a_f + b_f)
        v_raw = 0.5 * pitch * (a_f - b_f)
        ev = _eval_2d_surface(bvh2, tris_uv2, tris_p3, tris_n3, u_raw, v_raw)
        if ev is None:
            return None
        pos, nrm, u_c, v_c, dist = ev
        if flip_n:
            nrm = -nrm
        inside = (dist <= 1e-4)
        # Measure distance to nearest open leather-trimmed border; tuck wool smoothly to -1.2 mm UNDER leather trim!
        dists_b = np.linalg.norm(b_pts_arr - np.array([pos.x, pos.y, pos.z]), axis=1)
        idx_b = int(np.argmin(dists_b))
        d_open = float(dists_b[idx_b])
        w_trim = float(b_w_arr[idx_b])
        # Fade cushion cleanly from 0.0 inside leather trim (d_open <= w_trim * 0.95) -> 1.0 in quilted interior!
        w_q = min(max((d_open - w_trim * 0.95) / 0.014, 0.0), 1.0)
        ac = (u_c + v_c) / pitch
        bc = (u_c - v_c) / pitch
        pa = 1.0 - abs(2.0 * (ac - math.floor(ac)) - 1.0)
        pb = 1.0 - abs(2.0 * (bc - math.floor(bc)) - 1.0)
        cushion = (1.0 - (1.0 - pa) ** 2.15) * (1.0 - (1.0 - pb) ** 2.15)
        # 6.6 mm real peak-to-valley 3D quilted pillows inside field; cleanly tucked (-1.8 mm) beneath rolled leather!
        if not inside:
            disp = -0.0018 if d_open < w_trim + 0.010 else 0.0002
        else:
            disp = -0.0018 * (1.0 - w_q) + (-0.0017 + 0.0066 * cushion) * w_q
        bv = bm.verts.new(pos + nrm * disp)
        v_cache[key] = (bv, u_c, v_c, inside)
        return v_cache[key]

    panel_uvs = []
    panel_masks = []
    crease_edges_pairs = set()
    for ia in range(a0, a1):
        for ib in range(b0, b1):
            # Test quad center + corners: keep any diamond sub-quad intersecting the panel interior
            ac_m = (ia + 0.5) / float(sub_k)
            bc_m = (ib + 0.5) / float(sub_k)
            uc_m = 0.5 * pitch * (ac_m + bc_m)
            vc_m = 0.5 * pitch * (ac_m - bc_m)
            ev_c = _eval_2d_surface(bvh2, tris_uv2, tris_p3, tris_n3, uc_m, vc_m)
            if ev_c is None:
                continue
            # Strictly trim wool quads inside leather-covered borders (zero overhang!), while keeping full border quads
            # along closed side & shoulder seams so front/back panels weld 100% watertight with ZERO pinholes!
            d_open_c = float(np.min(np.linalg.norm(b_pts_arr - np.array([ev_c[0].x, ev_c[0].y, ev_c[0].z]), axis=1)))
            max_out = 1e-4 if d_open_c < 0.018 else (pitch / float(sub_k) * 0.48)
            if ev_c[4] > max_out:
                continue
            pts = [get_vert(ia, ib), get_vert(ia + 1, ib), get_vert(ia + 1, ib + 1), get_vert(ia, ib + 1)]
            if any(p is None for p in pts):
                continue
            # Require at least one vertex strictly inside and non-degenerate 3D area
            if not any(p[3] for p in pts):
                continue
            bvs = [p[0] for p in pts]
            if len({id(v) for v in bvs}) < 4:
                continue
            # Check positive winding against surface normal & skip tiny snapped sliver quads
            e01 = bvs[1].co - bvs[0].co
            e02 = bvs[2].co - bvs[0].co
            e03 = bvs[3].co - bvs[0].co
            area = 0.5 * (e01.cross(e02).length + e02.cross(e03).length)
            if area < 1.5e-6:
                continue
            c_nrm = -ev_c[1] if flip_n else ev_c[1]
            if (e01.cross(e02) + e02.cross(e03)).dot(c_nrm) < 0.0:
                bvs = list(reversed(bvs))
                pts = list(reversed(pts))
            try:
                f = bm.faces.new(tuple(bvs))
            except ValueError:
                continue
            f.smooth = True
            uv_coords = [(u_flip_uv * p[1], p[2]) for p in pts]
            mask_coords = [(p[1], p[2]) for p in pts]
            panel_uvs.append((f, uv_coords))
            panel_masks.append((f, mask_coords))

            # Tag exact +45° (ia % sub_k == 0) and -45° (ib % sub_k == 0) stitch crease edges!
            if ia % sub_k == 0:
                crease_edges_pairs.add(frozenset((v_cache[(ia, ib)][0], v_cache[(ia, ib + 1)][0])))
            if (ia + 1) % sub_k == 0:
                crease_edges_pairs.add(frozenset((v_cache[(ia + 1, ib)][0], v_cache[(ia + 1, ib + 1)][0])))
            if ib % sub_k == 0:
                crease_edges_pairs.add(frozenset((v_cache[(ia, ib)][0], v_cache[(ia + 1, ib)][0])))
            if (ib + 1) % sub_k == 0:
                crease_edges_pairs.add(frozenset((v_cache[(ia, ib + 1)][0], v_cache[(ia + 1, ib + 1)][0])))

    for e in bm.edges:
        if frozenset((e.verts[0], e.verts[1])) in crease_edges_pairs:
            e.smooth = False
    return panel_uvs, panel_masks


def _resample_loop_uniform(
    pts: list[Vector], nrms: list[Vector], widths: list[float], step_m: float = 0.024,
) -> tuple[list[Vector], list[Vector], list[float]]:
    """Resample a closed 3D curve + analytical outward normals cleanly to uniform segments."""
    n = len(pts)
    cum = [0.0]
    for i in range(n):
        cum.append(cum[-1] + (pts[(i + 1) % n] - pts[i]).length)
    tot = cum[-1]
    m = max(int(round(tot / max(step_m, 0.005))), 16)
    out_p, out_n, out_w = [], [], []
    j = 0
    for k in range(m):
        s = tot * (k / float(m))
        while j < n - 1 and cum[j + 1] < s:
            j += 1
        seg = max(cum[j + 1] - cum[j], 1e-8)
        t = (s - cum[j]) / seg
        i1 = (j + 1) % n
        out_p.append(pts[j].lerp(pts[i1], t))
        nm = nrms[j].lerp(nrms[i1], t)
        out_n.append(nm.normalized() if nm.length > 1e-6 else nrms[j])
        out_w.append(widths[j] * (1.0 - t) + widths[i1] * t)
    return out_p, out_n, out_w


def _add_rolled_leather_binding(
    bm: bmesh.types.BMesh,
    pts: list[Vector],
    nrms: list[Vector],
    inwards: list[Vector],
    widths: list[float],
    closed: bool = True,
    crown_h: float = 0.0044,
    lip_depth: float = 0.0036,
    tuck_in: float = 0.0080,
):
    """Sweep a lean 7-point 3D U-wrapped rolled/beveled leather binding around an open vest border."""
    n_seg = len(pts)
    # 7-point cross-section (6 quads/seg -> crisp seam step, rounded crown, U-wrapped lip return, lean tris!)
    profile = [
        (1.06, -0.0014, 0.00, False),  # buried inside wool seam ditch
        (0.92, crown_h * 0.86, 0.14, False),  # crisp raised seam bevel wall
        (0.46, crown_h * 1.00, 0.45, False),  # mid leather crown
        (0.04, crown_h * 0.88, 0.74, False),  # outer leather shoulder
        (-0.18, -0.0008, 0.90, False),  # outer edge apex wrapping cleanly past tucked wool edge!
        (0.02, -lip_depth, 0.96, True),  # inner return corner (lip_return)
        (0.02, -lip_depth - 0.0008, 1.00, True),  # inner hidden tuck (tuck_in along inward!)
    ]
    n_p = len(profile)
    s_along = [0.0]
    for i in range(1, n_seg):
        s_along.append(s_along[-1] + (pts[i] - pts[i - 1]).length)
    total_len = s_along[-1] + ((pts[0] - pts[-1]).length if closed else 0.0)

    rings = []
    lip_parent_bm: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    rim_verts = []
    trim_verts = set()
    for i in range(n_seg):
        p, n, inw, w = pts[i], nrms[i].normalized(), inwards[i].normalized(), widths[i]
        ring = []
        for k, (sf, hm, _, _) in enumerate(profile):
            s_off = (tuck_in if k == n_p - 1 else sf * w)
            v = bm.verts.new(p + inw * s_off + n * hm)
            ring.append(v)
            trim_verts.add(v)
        rim_verts.append(ring[4])
        lip_parent_bm[ring[5]] = ring[4]
        lip_parent_bm[ring[6]] = ring[4]
        rings.append(ring)

    n_steps = n_seg if closed else (n_seg - 1)
    flip_w = False
    if n_steps > 0:
        t0 = rings[1 % n_seg][2].co - rings[0][2].co
        s0 = rings[0][3].co - rings[0][2].co
        if t0.cross(s0).dot(nrms[0]) < 0.0:
            flip_w = True

    strip_faces = []
    for i in range(n_steps):
        i1 = (i + 1) % n_seg
        s0 = s_along[i]
        s1 = total_len if (closed and i == n_seg - 1) else s_along[i1]
        r0, r1 = rings[i], rings[i1]
        for k in range(n_p - 1):
            u0, u1 = profile[k][2], profile[k + 1][2]
            quad = (r0[k], r0[k + 1], r1[k + 1], r1[k]) if flip_w else (r0[k], r1[k], r1[k + 1], r0[k + 1])
            coords = [(s0, u0), (s0, u1), (s1, u1), (s1, u0)] if flip_w else [(s0, u0), (s1, u0), (s1, u1), (s0, u1)]
            f = bm.faces.new(quad)
            f.smooth = (k not in (0, 4))
            strip_faces.append((f, coords, widths[i]))
    return strip_faces, rim_verts, trim_verts, lip_parent_bm


def _compute_curve_frames(pts: list[Vector], init_nrms: list[Vector], centroid_hint: Vector, closed: bool):
    """Smooth analytical outward panel normals along a closed garment opening and build panel-inward tangents."""
    n = len(pts)
    nrms = [nm.normalized() for nm in init_nrms]
    for _ in range(4):
        nxt = []
        for i in range(n):
            a = nrms[(i - 1) % n] if closed else nrms[max(i - 1, 0)]
            b = nrms[(i + 1) % n] if closed else nrms[min(i + 1, n - 1)]
            sm = nrms[i] * 0.5 + (a + b) * 0.25
            nxt.append(sm.normalized() if sm.length > 1e-6 else nrms[i])
        nrms = nxt
    inwards = []
    for i in range(n):
        p0 = pts[(i - 1) % n] if closed else pts[max(i - 1, 0)]
        p1 = pts[(i + 1) % n] if closed else pts[min(i + 1, n - 1)]
        tang = (p1 - p0)
        tang = tang.normalized() if tang.length > 1e-6 else Vector((1.0, 0.0, 0.0))
        inw = nrms[i].cross(tang)
        inw = inw.normalized() if inw.length > 1e-6 else (centroid_hint - pts[i]).normalized()
        inwards.append(inw)
    return nrms, inwards


def _panel_outward_normals(arr: np.ndarray, body_bvh: BVHTree) -> np.ndarray:
    """Compute smooth C2 outward unit normals directly on a structured (nr, nc, 3) garment panel grid."""
    nr, nc = arr.shape[0], arr.shape[1]
    nrm = np.zeros_like(arr)
    for r in range(nr):
        r0, r1 = max(r - 1, 0), min(r + 1, nr - 1)
        for c in range(nc):
            c0, c1 = max(c - 1, 0), min(c + 1, nc - 1)
            n = np.cross(arr[r, c1] - arr[r, c0], arr[r1, c] - arr[r0, c])
            ln = float(np.linalg.norm(n))
            nrm[r, c] = n / ln if ln > 1e-8 else np.array([0.0, 1.0, 0.0])
    mid_r, mid_c = nr // 2, nc // 2
    loc_m, bn_m, _, _ = body_bvh.find_nearest(Vector(arr[mid_r, mid_c].tolist()))
    if loc_m is not None and float(Vector(nrm[mid_r, mid_c].tolist()).dot(bn_m)) < 0.0:
        nrm = -nrm
    return nrm


def _orient_inwards_toward_surface(pts: list[Vector], inwards: list[Vector], panel_bvh: BVHTree):
    """Ensure every binding's inward tangent vector points INTO the quilted vest panel (never outward into air)."""
    pos_votes = 0
    neg_votes = 0
    for p, inw in zip(pts, inwards):
        _, _, _, d_pos = panel_bvh.find_nearest(p + inw * 0.014)
        _, _, _, d_neg = panel_bvh.find_nearest(p - inw * 0.014)
        if d_pos < d_neg:
            pos_votes += 1
        else:
            neg_votes += 1
    if neg_votes > pos_votes:
        return [-v for v in inwards]
    return inwards


def _enforce_panel_clearance(
    arr: np.ndarray,
    dress_bvh: BVHTree,
    body_bvh: BVHTree,
    min_clr: float = 0.0088,
):
    """Push reference panel grid uniformly along outward normal proud of the watertight armless g01 dress form."""
    nr, nc = arr.shape[0], arr.shape[1]
    for _pass in range(2):
        nrm = _panel_outward_normals(arr, body_bvh)
        for r in range(nr):
            for c in range(nc):
                p = Vector(arr[r, c].tolist())
                nv_v = Vector(nrm[r, c].tolist()).normalized()
                push = 0.0
                hit, hn, _, _ = dress_bvh.ray_cast(p + nv_v * 0.042, -nv_v, 0.068)
                if hit is not None and float(hn.normalized().dot(nv_v)) > 0.25:
                    signed = float((p - hit).dot(nv_v))
                    if signed < min_clr:
                        push = max(push, min(min_clr - signed, 0.024))
                loc, gn, _, dist = dress_bvh.find_nearest(p)
                if loc is not None and dist < 0.028:
                    gnn = gn.normalized()
                    if float(gnn.dot(nv_v)) > 0.28:
                        signed = float((p - loc).dot(gnn))
                        if signed < min_clr:
                            push = max(push, min(min_clr - signed, 0.022))
                if push > 0.0:
                    p += nv_v * push
                arr[r, c] = (p.x, p.y, p.z)
        if _pass == 0:
            for _ in range(4):
                arr[1:-1, 1:-1] = 0.55 * arr[1:-1, 1:-1] + 0.1125 * (
                    arr[:-2, 1:-1] + arr[2:, 1:-1] + arr[1:-1, :-2] + arr[1:-1, 2:]
                )


def build_g02_quilted_vest(g01_obj, body_obj, jpos: dict[str, Vector]):
    """Build true 45-degree 3D quilted wool + real U-wrapped rolled leather scout vest matching Set A."""
    neck, sternum, pelvis = jpos['neck_01'], jpos['spine_05'], jpos['pelvis']
    ua_l, ua_r = jpos['upperarm_l'], jpos['upperarm_r']
    torso_len = float(neck.z - pelvis.z)
    shoulder_span = float((ua_l - ua_r).length)
    spine_x = float(jpos['spine_03'].x)

    # Drape 100% on a watertight armless g01 tailor's dress form (armscye loops fan-capped cleanly!):
    # 100% ray hit rate everywhere, ZERO hanging-arm cap-sleeves, ZERO sunken open-hole armhole cliffs!
    g01_dress = garment_body.copy_capped_torso_dress_form(g01_obj, '_G01DressFormForG02')
    body_torso = garment_body.strip_group_faces_copy(body_obj, '_BodyTorsoForG02', ('upperarm', 'lowerarm', 'hand', 'head'))
    deps = bpy.context.evaluated_depsgraph_get()
    g01_dress_bvh = BVHTree.FromObject(g01_dress.evaluated_get(deps), deps)
    full_body_bvh = BVHTree.FromObject(body_obj.evaluated_get(deps), deps)
    body_bvh = gp.build_dress_form_bvh(body_torso, ())

    z_hem = float(pelvis.z + torso_len * 0.040)
    z_arm_bot = float(ua_l.z - torso_len * 0.255)
    z_v_base = float(sternum.z - torso_len * 0.015)
    # Exact Set-A sleeveless strap width stopping cleanly at acromion crease; front (70 deg) & back (122 deg)
    # armhole C-curves hug g01's full 17 cm armscye (73..119 deg) cleanly with zero cream clipping!
    x_neck, x_sh_out = shoulder_span * 0.220, shoulder_span * 0.495
    z_nk_back = float(neck.z + torso_len * 0.018)
    z_nk_side = float(neck.z + torso_len * 0.012)
    z_sh_out = float(ua_l.z + torso_len * 0.072)
    front_half_gap = shoulder_span * 0.010

    nu_sh, nu_nk, nv = 14, 14, 44
    nu_back, nu_front = 2 * nu_sh + nu_nk, nu_sh
    c_bmid = nu_back // 2
    r_arm_bot = int(round(((z_arm_bot - z_hem) / max(z_nk_back - z_hem, 1e-4)) * nv))

    bvhs, offs, ease_v = [g01_dress_bvh, body_bvh], [0.0, 0.0135], 0.0096
    sh_ridge_l = gp.sample_shoulder_ridge_curve(
        [g01_dress_bvh, full_body_bvh], jpos, nu_sh, x_neck, x_sh_out, 0.0110, z_nk_side, z_sh_out,
    )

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
            pt, _ = gp.raycast_surface_radius(bvhs, offs, cx, cy, z_c, ang, 0.0082, x_neck * 0.92, shoulder_span * 0.192)
            back_top.append(Vector((spine_x + math.sin(ang) * max(abs(pt.x - spine_x), x_neck * 0.92), pt.y, z_c)))
    fl_top = [sh_ridge_l[nu_sh - c].copy() for c in range(nu_front + 1)]

    # Sample smooth C2 reference panels on watertight g01_dress_bvh (zero open-hole misses, zero cap-sleeves!)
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
                arm_in = 0.54 * ((0.5 - 0.5 * math.cos(2.0 * math.pi * t_a)) ** 0.78)
            ang = (math.pi * 0.5 + arm_in) + (math.pi - 2.0 * arm_in) * u_col
            cx, cy = gp.spine_center(z, jpos)
            pt, ok = gp.raycast_surface_radius(bvhs, offs, cx, cy, z, ang, ease_v, shoulder_span * 0.34, shoulder_span * 0.22)
            if not ok or (r > r_arm_bot and z > z_t - 0.036):
                b_hits[r, c] = False
            if r >= nv - 5:
                w = ((r - (nv - 5)) / 5.0) ** 1.35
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
                arm_in = 0.34 * ((0.5 - 0.5 * math.cos(2.0 * math.pi * t_a)) ** 0.78)
            uv = min(max((z - z_v_base) / max(z_top_nk - z_v_base, 1e-4), 0.0), 1.0)
            x_v = front_half_gap if z <= z_v_base else (front_half_gap + (x_neck - front_half_gap) * (uv ** 1.04))
            a_min = math.atan2(x_v, shoulder_span * 0.36)
            ang = a_min + max(math.pi * 0.5 - arm_in - a_min, 0.12) * u_col
            cx, cy = gp.spine_center(z, jpos)
            pt, ok = gp.raycast_surface_radius(bvhs, offs, cx, cy, z, ang, ease_v, shoulder_span * 0.34, shoulder_span * 0.22)
            if c == 0:
                pt.x = spine_x + x_v
            if not ok or (r > r_arm_bot and z > z_t - 0.036):
                fl_hits[r, c] = False
            if r >= nv - 5:
                w = ((r - (nv - 5)) / 5.0) ** 1.35
                pt = Vector((pt.x * (1.0 - w) + fl_top[c].x * w, pt.y * (1.0 - w) + fl_top[c].y * w, z))
            fl_arr[r, c] = (pt.x, pt.y, pt.z)
    gp.fill_missed_upper_rows(fl_arr, fl_hits, r_arm_bot)

    # Weld side seams, fair smooth interior rows FIRST, then enforce exact g01 dress-form clearance LAST!
    for r in range(r_arm_bot + 1):
        p_s = 0.5 * (b_arr[r, 0] + fl_arr[r, nu_front])
        b_arr[r, 0], fl_arr[r, nu_front] = p_s, p_s
        b_arr[r, nu_back] = np.array([-p_s[0], p_s[1], p_s[2]])
    gp.symmetrize_panel_array(b_arr, spine_x)
    for arr in (b_arr, fl_arr):
        for _ in range(5):
            arr[1:-1, 1:-1] = 0.50 * arr[1:-1, 1:-1] + 0.125 * (arr[:-2, 1:-1] + arr[2:, 1:-1] + arr[1:-1, :-2] + arr[1:-1, 2:])
    _enforce_panel_clearance(b_arr, g01_dress_bvh, body_bvh, min_clr=0.0090)
    _enforce_panel_clearance(fl_arr, g01_dress_bvh, body_bvh, min_clr=0.0090)
    # Re-weld shoulder seam & side seam cleanly so Back & Front meet seamlessly!
    for c in range(nu_sh + 1):
        p_top = 0.5 * (b_arr[nv, c] + fl_arr[nv, nu_front - c])
        b_arr[nv, c], fl_arr[nv, nu_front - c] = p_top, p_top
    for r in range(r_arm_bot + 1):
        p_s = 0.5 * (b_arr[r, 0] + fl_arr[r, nu_front])
        b_arr[r, 0], fl_arr[r, nu_front] = p_s, p_s
    gp.symmetrize_panel_array(b_arr, spine_x)

    fr_arr = np.zeros_like(fl_arr)
    for c in range(nu_front + 1):
        mc = nu_front - c
        fr_arr[:, c, 0], fr_arr[:, c, 1], fr_arr[:, c, 2] = -fl_arr[:, mc, 0], fl_arr[:, mc, 1], fl_arr[:, mc, 2]

    # Compute exact isometric metric arc-length grids (su, sv) on each panel (anchored straight to center-front!)
    def arr_arc(arr: np.ndarray, anchor_c: int, u_sign: float, u_off_row: list[float] | None = None):
        nr_a, nc_a = arr.shape[0], arr.shape[1]
        su_a, sv_a = np.zeros((nr_a, nc_a)), np.zeros((nr_a, nc_a))
        for r in range(nr_a):
            su_a[r, anchor_c] = u_off_row[r] if u_off_row is not None else 0.0
            for c in range(anchor_c + 1, nc_a):
                su_a[r, c] = su_a[r, c - 1] + u_sign * float(np.linalg.norm(arr[r, c] - arr[r, c - 1]))
            for c in range(anchor_c - 1, -1, -1):
                su_a[r, c] = su_a[r, c + 1] - u_sign * float(np.linalg.norm(arr[r, c + 1] - arr[r, c]))
        for c in range(nc_a):
            for r in range(1, nr_a):
                sv_a[r, c] = sv_a[r - 1, c] + float(np.linalg.norm(arr[r, c] - arr[r - 1, c]))
        return su_a, sv_a

    b_su, b_sv = arr_arc(b_arr, c_bmid, u_sign=-1.0)
    fl_x0 = [float(fl_arr[r, 0, 0] - spine_x) for r in range(nv + 1)]
    fr_x0 = [float(fr_arr[r, nu_front, 0] - spine_x) for r in range(nv + 1)]
    fl_su, fl_sv = arr_arc(fl_arr, 0, u_sign=1.0, u_off_row=fl_x0)
    fr_su, fr_sv = arr_arc(fr_arr, nu_front, u_sign=1.0, u_off_row=fr_x0)

    # Compute exact smooth analytical outward panel normals for EVERY border curve (100% zero-flip leather piping!)
    b_nrm = _panel_outward_normals(b_arr, body_bvh)
    fl_nrm = _panel_outward_normals(fl_arr, body_bvh)
    fr_nrm = _panel_outward_normals(fr_arr, body_bvh)
    # Shoulder ridge normals blend smoothly upward (+Z) so shoulder strap leather lies 100% flat across the top!
    for c in range(nu_sh + 1):
        n_top = (Vector(b_nrm[nv, c].tolist()) + Vector(fl_nrm[nv, nu_front - c].tolist()) + Vector((0.0, 0.0, 1.4))).normalized()
        b_nrm[nv, c], fl_nrm[nv, nu_front - c] = (n_top.x, n_top.y, n_top.z), (n_top.x, n_top.y, n_top.z)
        b_nrm[nv, nu_back - c], fr_nrm[nv, c] = (-n_top.x, n_top.y, n_top.z), (-n_top.x, n_top.y, n_top.z)

    # Assemble exact smooth border loops + analytical outward normals BEFORE building wool & rolled leather!
    main_pts, main_nrms, main_widths = [], [], []
    for r in range(nv + 1):
        p = Vector(fl_arr[r, 0].tolist())
        t_v = min(max((p.z - z_v_base) / max(0.050, 1e-4), 0.0), 1.0)
        main_pts.append(p)
        main_nrms.append(Vector(fl_nrm[r, 0].tolist()))
        main_widths.append(0.023 * (1.0 - t_v) + 0.0135 * t_v)
    for c in range(nu_sh + 1, nu_back - nu_sh + 1):
        main_pts.append(Vector(b_arr[nv, c].tolist()))
        main_nrms.append(Vector(b_nrm[nv, c].tolist()))
        main_widths.append(0.0135)
    for r in range(nv - 1, -1, -1):
        p = Vector(fr_arr[r, nu_front].tolist())
        t_v = min(max((p.z - z_v_base) / max(0.050, 1e-4), 0.0), 1.0)
        main_pts.append(p)
        main_nrms.append(Vector(fr_nrm[r, nu_front].tolist()))
        main_widths.append(0.023 * (1.0 - t_v) + 0.0135 * t_v)
    for c in range(nu_front - 1, -1, -1):
        main_pts.append(Vector(fr_arr[0, c].tolist()))
        main_nrms.append(Vector(fr_nrm[0, c].tolist()))
        main_widths.append(0.0145)
    for c in range(nu_back - 1, -1, -1):
        main_pts.append(Vector(b_arr[0, c].tolist()))
        main_nrms.append(Vector(b_nrm[0, c].tolist()))
        main_widths.append(0.0145)
    for c in range(nu_front - 1, 0, -1):
        main_pts.append(Vector(fl_arr[0, c].tolist()))
        main_nrms.append(Vector(fl_nrm[0, c].tolist()))
        main_widths.append(0.0145)

    # Smooth ONLY neck-corner normals (keep main_pts 100% ON the panel edge so wool never peeks past collar!)
    n_main = len(main_pts)
    nk_corners = (nv, nv + (nu_back - 2 * nu_sh))
    for _ in range(3):
        for ci in nk_corners:
            for off in (-1, 0, 1):
                i = (ci + off) % n_main
                main_nrms[i] = (main_nrms[i] * 0.50 + (main_nrms[(i - 1) % n_main] + main_nrms[(i + 1) % n_main]) * 0.25).normalized()

    arm_l_pts = [Vector(b_arr[r, 0].tolist()) for r in range(r_arm_bot, nv + 1)] + [Vector(fl_arr[r, nu_front].tolist()) for r in range(nv - 1, r_arm_bot, -1)]
    arm_l_nrms = [Vector(b_nrm[r, 0].tolist()) for r in range(r_arm_bot, nv + 1)] + [Vector(fl_nrm[r, nu_front].tolist()) for r in range(nv - 1, r_arm_bot, -1)]
    arm_r_pts = [Vector(fr_arr[r, 0].tolist()) for r in range(r_arm_bot, nv + 1)] + [Vector(b_arr[r, nu_back].tolist()) for r in range(nv - 1, r_arm_bot, -1)]
    arm_r_nrms = [Vector(fr_nrm[r, 0].tolist()) for r in range(r_arm_bot, nv + 1)] + [Vector(b_nrm[r, nu_back].tolist()) for r in range(nv - 1, r_arm_bot, -1)]

    all_open_pts = main_pts + arm_l_pts + arm_r_pts
    all_open_w = main_widths + [0.0145] * (len(arm_l_pts) + len(arm_r_pts))

    # Build the 45-degree diamond-edge 3D quilted wool panels (strictly inside panel + tucked under rolled leather!)
    pitch = torso_len * 0.118
    bm = bmesh.new()
    b_uvs, b_masks = _add_45deg_quilted_panel(bm, b_arr, b_su, b_sv, body_bvh, pitch, all_open_pts, all_open_w, sub_k=4, u_flip_uv=-1.0)
    fl_uvs, fl_masks = _add_45deg_quilted_panel(bm, fl_arr, fl_su, fl_sv, body_bvh, pitch, all_open_pts, all_open_w, sub_k=4, u_flip_uv=1.0)
    fr_uvs, fr_masks = _add_45deg_quilted_panel(bm, fr_arr, fr_su, fr_sv, body_bvh, pitch, all_open_pts, all_open_w, sub_k=4, u_flip_uv=1.0)
    # Weld touching front/back side-seam & shoulder-seam boundary vertices cleanly (keep V-neck gap untouched!)
    op_arr = np.array([[p.x, p.y, p.z] for p in all_open_pts], dtype=np.float64)
    seam_bvs = [v for v in bm.verts if v.is_boundary and float(np.min(np.linalg.norm(op_arr - np.array(v.co), axis=1))) >= 0.016]
    if seam_bvs:
        bmesh.ops.remove_doubles(bm, verts=seam_bvs, dist=0.0035)
    b_uvs, b_masks = [(f, c) for f, c in b_uvs if f.is_valid], [(f, c) for f, c in b_masks if f.is_valid]
    fl_uvs, fl_masks = [(f, c) for f, c in fl_uvs if f.is_valid], [(f, c) for f, c in fl_masks if f.is_valid]
    fr_uvs, fr_masks = [(f, c) for f, c in fr_uvs if f.is_valid], [(f, c) for f, c in fr_masks if f.is_valid]

    bm.normal_update()
    wool_bvh = BVHTree.FromBMesh(bm)
    torso_ctr = Vector((spine_x, float(jpos['spine_03'].y), 0.5 * (z_hem + z_nk_back)))

    # Build all 3 real 3D U-wrapped rolled leather bindings directly from analytical outward panel normals!
    leather_strips = []
    lip_parent_bm: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    rim_groups_bm: dict[str, list[bmesh.types.BMVert]] = {}
    all_trim_verts = set()
    for gname, raw_pts, raw_nrms, raw_w in (
        ('rim_neck_front_hem', main_pts, main_nrms, main_widths),
        ('rim_armhole_l', arm_l_pts, arm_l_nrms, [0.0150] * len(arm_l_pts)),
        ('rim_armhole_r', arm_r_pts, arm_r_nrms, [0.0150] * len(arm_r_pts)),
    ):
        lpts, lnrms, lwidths = _resample_loop_uniform(raw_pts, raw_nrms, raw_w, step_m=0.025)
        nrms_l, inw_l = _compute_curve_frames(lpts, lnrms, torso_ctr, closed=True)
        inw_l = _orient_inwards_toward_surface(lpts, inw_l, wool_bvh)
        s_faces, r_verts, t_verts, lp_map = _add_rolled_leather_binding(
            bm, lpts, nrms_l, inw_l, lwidths, closed=True, crown_h=0.0052, lip_depth=0.0036, tuck_in=0.0080,
        )
        leather_strips.append((gname, s_faces))
        rim_groups_bm[gname] = r_verts
        all_trim_verts.update(t_verts)
        lip_parent_bm.update(lp_map)

    # Panel base already rides >= 9.0 mm proud of watertight g01_dress_bvh (NEVER push wool past leather trim!)
    bm.normal_update()

    # Pack UVs at ~85% 2K utilization: [Back] left + [Front-L, Front-R] right across V=0.02..0.75, leather strips V=0.77..0.98!
    uv_lay = bm.loops.layers.uv.verify()
    wool_islands = [b_uvs, fl_uvs, fr_uvs]
    boxes, norm_isl = [], []
    for isl in wool_islands:
        us = [u for _, cs in isl for u, _ in cs]
        vs = [v for _, cs in isl for _, v in cs]
        u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
        boxes.append((u1 - u0, v1 - v0))
        norm_isl.append([(f, [(u - u0, v - v0) for u, v in cs]) for f, cs in isl])
    margin = 0.022
    tot_w = boxes[0][0] + boxes[1][0] + boxes[2][0]
    max_h = max(boxes[0][1], boxes[1][1], boxes[2][1])
    sc_w = min((1.0 - 4.0 * margin) / max(tot_w, 1e-4), (0.74 - 2.0 * margin) / max(max_h, 1e-4))
    x_cur = 0.5 * (1.0 - (tot_w * sc_w + 2.0 * margin))
    for idx in (0, 1, 2):
        y_base = margin + 0.5 * ((0.74 - 2.0 * margin) - boxes[idx][1] * sc_w)
        for f, cs in norm_isl[idx]:
            for lp, (u, v) in zip(f.loops, cs):
                lp[uv_lay].uv = Vector((x_cur + u * sc_w, y_base + v * sc_w))
        x_cur += boxes[idx][0] * sc_w + margin

    # Place the 3 leather trim strips neatly in horizontal bands across V in [0.77, 0.98]
    v_bands = [(0.775, 0.840), (0.855, 0.910), (0.925, 0.980)]
    for (_, s_faces), (va, vb) in zip(leather_strips, v_bands):
        max_s = max((s for _, cs, _ in s_faces for s, _ in cs), default=1.0)
        for f, cs, _ in s_faces:
            for lp, (s_al, u_ac) in zip(f.loops, cs):
                lp[uv_lay].uv = Vector((0.02 + 0.96 * (s_al / max(max_s, 1e-4)), va + (vb - va) * u_ac))

    bm.normal_update()
    bm.verts.index_update()
    bm.faces.index_update()

    # Build lookup for CORNER tailor_mask: wool -> (su, sv, 0.0), leather -> (s_along/3.5, u_across, 1.0)
    corner_mask: dict[int, list[tuple[float, float, float]]] = {}
    for mask_list in (b_masks, fl_masks, fr_masks):
        for f, pts_m in mask_list:
            corner_mask[f.index] = [(float(su_c / 1.2 + 0.5), float(sv_c / 1.2), 0.0) for su_c, sv_c in pts_m]
    for _, s_faces in leather_strips:
        for f, cs, _ in s_faces:
            corner_mask[f.index] = [(float(s_al / 3.5), float(u_ac), 1.0) for s_al, u_ac in cs]

    lip_parent_idx = {v.index: p.index for v, p in lip_parent_bm.items()}
    mesh = bpy.data.meshes.new('g02_scout_vest')
    bm.to_mesh(mesh)
    attr = mesh.color_attributes.new(name='tailor_mask', type='FLOAT_COLOR', domain='CORNER')
    for poly in mesh.polygons:
        c_pts = corner_mask.get(poly.index)
        for k, li in enumerate(poly.loop_indices):
            r_v, g_v, b_v = c_pts[k] if c_pts else (0.5, 0.5, 0.0)
            attr.data[li].color = (r_v, g_v, b_v, 1.0)
    mesh['diamond_pitch_m'] = float(pitch)
    mesh['prebuilt_lip_parent_json'] = json.dumps({str(k): int(v) for k, v in lip_parent_idx.items()})

    obj = bpy.data.objects.new('g02_scout_vest', mesh)
    bpy.context.collection.objects.link(obj)
    obj.vertex_groups.new(name='torso').add(list(range(len(mesh.vertices))), 1.0, 'REPLACE')
    obj.vertex_groups.new(name='leather_trim').add(sorted({v.index for v in all_trim_verts}), 1.0, 'REPLACE')
    obj.vertex_groups.new(name='lip_return').add(sorted(lip_parent_idx.keys()), 1.0, 'REPLACE')
    for gname, r_verts in rim_groups_bm.items():
        obj.vertex_groups.new(name=gname).add(sorted({v.index for v in r_verts}), 1.0, 'REPLACE')

    bm.free()
    bpy.data.objects.remove(g01_dress, do_unlink=True)
    bpy.data.objects.remove(body_torso, do_unlink=True)
    return obj
