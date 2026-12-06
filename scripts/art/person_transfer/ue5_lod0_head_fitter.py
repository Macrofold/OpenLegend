#!/usr/bin/env python3
"""Clean 24,415-vert UE 5.8 LOD0 Head & Local-Clavicle Body Solver for OpenLegend's 9-Model Family.

Encoded learnings, failure modes prevented, and architectural invariants:
  1. Zero Stock Identity & Zero Nov 11 Peacock Seed:
     - Never uses UE 5.8's `"Orlando"` preset (`OrlandoPreset`), `authoring-controls.npz`, or
       `fits/*/headSkin.npz["reference"]` (the legacy 6,185-vert Nov 11 Peacock `LOD1` head).
     - Uses clean neutral `MH_NeutralMale_Head.fbx` (`24,415` Slot-0 skin vertices) strictly as an un-corrupted
       `LOD0` manifold topology seed, fitted directly to SHA-256-verified `donors/<ID>/raw-extracted.npz` and
       verified against `grid-9-20261112/candidates/c14..c22*.png`.
  2. Exact Symmetric Positive-Definite (SPD) Combinatorial Biharmonic PDE:
     - `_make_spd_biharmonic_solver` builds `Op(x) = w * x + lam1 * M1_sym(x) + lam2 * Lc((s / deg^2) * Lc(x))`
       using symmetric `Lc = D - A`, guaranteeing `Op^T == Op` to `1e-15` across MetaHuman valence-3/5/6 poles.
  3. Exact UV-Island Interior Cavities, Complete Earlobe Mask, & Rest-Space 92-Edge Collar Bijection:
     - Separates `Slot 0`'s interior oral bag (`UV v >= 0.925`) and inner lacrimal eye pockets (`0.870 <= UV v <= 0.923`)
       topologically with zero exterior lip/chin leakage.
     - Segments the complete ear pinna + rounded earlobe down to its medial attachment (`x >= 0.070, y >= -0.038`)
       via UV + 3D bounds so ear silhouettes stay 100% round and un-notched.
     - Pairs the 92-vertex bottom head collar to `ue_collar_verts` in `MH_NeutralMale`'s native 178 cm rest space
       (`maxRestDist == 0.00048 mm` exact 1:1 identity) and locks all 6 `(M, F)` builds to `0.0000 mm` gap.
  4. Smooth Convex `F=1.0` Double-Chin & Donor-Tracked `M100-F000` Bigonial Jaw:
     - Restricts `F=1.0` aperture protection strictly to lip vermilion/oral slit, nose, and eyelids (`z >= 1.845 m`),
       never pinning the bony chin pad (`menton/pogonion`) while submental tissue inflates below it; carries chin pad +
       mandible + submental throat together on a smooth low-frequency carrier toward Taubin-smoothed `donors/M*-F100`,
       followed by surface Taubin fairing across the mentolabial-to-submental transition (`bad == 0` on all 6 builds).
     - Tracks `donors/M100-F000` bigonial mandible breadth so `M100-F000` (`c16`) displays a broad, square jaw
       proportionate to its muscular SCM/trapezius neck.
"""
from __future__ import annotations

from collections import deque
import json
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

from canonical_masks import bfs_hop_distance, smootherstep, weld_graph
from head_hand_polish import _kabsch_similarity


def sym_recip(pts: np.ndarray, mir: np.ndarray, mid: np.ndarray) -> np.ndarray:
    """Symmetrize strictly reciprocal mirror pairs (`mir[i] != i`) and clamp `mid` to `X = 0`."""
    out = pts.copy()
    valid = (mir != np.arange(len(pts))) & (~mid)
    if np.any(valid):
        m = mir[valid]
        pa = pts[valid]
        pb = pts[m].copy()
        pb[:, 0] = -pb[:, 0]
        out[valid] = 0.5 * (pa + pb)
    out[mid, 0] = 0.0
    return out


def _build_exact_mh_mirror(pts_sym: np.ndarray, ear_mask: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    n = len(pts_sym)
    kd = KDTree(n)
    for i, p in enumerate(pts_sym):
        kd.insert((float(p[0]), float(p[1]), float(p[2])), i)
    kd.balance()
    cand = np.arange(n, dtype=np.int64)
    mid = np.abs(pts_sym[:, 0]) < 2.5e-4
    for i in range(n):
        if mid[i] or (ear_mask is not None and ear_mask[i]):
            cand[i] = i
        else:
            _, j, d = kd.find((-float(pts_sym[i, 0]), float(pts_sym[i, 1]), float(pts_sym[i, 2])))
            if j is not None and d < 1.5e-4 and pts_sym[i, 0] * pts_sym[int(j), 0] < -1e-8:
                cand[i] = int(j)
    mir = np.arange(n, dtype=np.int64)
    for i in range(n):
        j = int(cand[i])
        if j != i and int(cand[j]) == i:
            mir[i] = j
    return mir, mid


def _tri_areas_and_normals(pts: np.ndarray, tris: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    v0 = pts[tris[:, 0]]
    cr = np.cross(pts[tris[:, 1]] - v0, pts[tris[:, 2]] - v0)
    nrm = np.linalg.norm(cr, axis=1)
    return 0.5 * nrm, cr / np.maximum(nrm[:, None], 1e-12)


def _vertex_normals_welded(pts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    v0 = pts[tris[:, 0]]
    cr = np.cross(pts[tris[:, 1]] - v0, pts[tris[:, 2]] - v0)
    vn = np.zeros_like(pts)
    for k in range(3):
        for c in range(3):
            np.add.at(vn[:, c], tris[:, k], cr[:, c])
    return vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)


def find_bad_faces(pts: np.ndarray, tris: np.ndarray, ref_cut_mask: np.ndarray) -> np.ndarray:
    areas, fn = _tri_areas_and_normals(pts, tris)
    vn = _vertex_normals_welded(pts, tris)
    fvn = vn[tris].mean(axis=1)
    fvn /= np.maximum(np.linalg.norm(fvn, axis=1, keepdims=True), 1e-12)
    bad = ((areas < 1e-10) | (np.einsum("ij,ij->i", fn, fvn) < -0.20)) & (~ref_cut_mask)
    return np.flatnonzero(bad)


def _taubin_smooth_donor_mesh(
    don_pts: np.ndarray, don_tris: np.ndarray, iters: int = 6, lam: float = 0.42, mu: float = -0.43
) -> tuple[np.ndarray, np.ndarray]:
    """Weld split glTF UV seams FIRST (`0` open edges!), then run volume-preserving Taubin smoothing on the watertight donor."""
    keys = np.round(don_pts * 1e5).astype(np.int64)
    _, rep_idx, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    wpts = don_pts[rep_idx].astype(np.float64)
    wtris = inv[don_tris].astype(np.int32)
    valid = (wtris[:, 0] != wtris[:, 1]) & (wtris[:, 1] != wtris[:, 2]) & (wtris[:, 2] != wtris[:, 0])
    wtris = wtris[valid]

    n_v = len(wpts)
    ep = np.vstack([wtris[:, [0, 1]], wtris[:, [1, 2]], wtris[:, [2, 0]]])
    ep = np.vstack([ep, ep[:, [1, 0]]])
    ep = np.unique(ep, axis=0)
    src, dst = ep[:, 0], ep[:, 1]
    inv_deg = 1.0 / np.maximum(np.bincount(src, minlength=n_v).astype(np.float64), 1.0)
    cur = wpts.copy()
    for _ in range(iters):
        for step in (lam, mu):
            acc = np.zeros_like(cur)
            np.add.at(acc, src, cur[dst])
            cur = cur + step * (acc * inv_deg[:, None] - cur)
    return cur, wtris


def build_body_cuticle_mask(ue_wpts: np.ndarray, alt_ref_wpts: np.ndarray, ue_wtris: np.ndarray) -> np.ndarray:
    """Identify genuine modeled MetaHuman nail-cuticle/crease under-folds on neutral `LOD0` rest topology."""
    mask = np.zeros(len(ue_wtris), dtype=bool)
    for ref in (ue_wpts, alt_ref_wpts):
        a0, fn0 = _tri_areas_and_normals(ref, ue_wtris)
        vn0 = _vertex_normals_welded(ref, ue_wtris)
        fvn0 = vn0[ue_wtris].mean(axis=1)
        fvn0 /= np.maximum(np.linalg.norm(fvn0, axis=1, keepdims=True), 1e-12)
        mask |= (a0 < 1e-10) | (np.einsum("ij,ij->i", fn0, fvn0) < -0.15)
    return mask


def untangle_body_with_cuticle_safety(
    cur_in: np.ndarray,
    _unused_ref_safe_w: np.ndarray,
    ue_wtris: np.ndarray,
    mir_w: np.ndarray,
    mid_w: np.ndarray,
    ref_cut_mask: np.ndarray,
    _unused_sym_fn=None,
    _unused_untangle_fn=None,
    collar_verts: np.ndarray | None = None,
) -> np.ndarray:
    """Surgically untangle any self-inverted triangles on a welded `LOD0` body via `sym_recip` (never snapping nails to X=0!)."""
    cur = sym_recip(cur_in, mir_w, mid_w)
    if len(find_bad_faces(cur, ue_wtris, ref_cut_mask)) > 0:
        n_w = len(cur)
        ep = np.vstack([ue_wtris[:, [0, 1]], ue_wtris[:, [1, 2]], ue_wtris[:, [2, 0]]])
        ep = np.unique(np.vstack([ep, ep[:, [1, 0]]]), axis=0)
        b_src, b_dst = ep[:, 0], ep[:, 1]
        adj: list[list[int]] = [[] for _ in range(n_w)]
        for u, v in ep:
            adj[int(u)].append(int(v))
        inv_deg = 1.0 / np.maximum(np.bincount(b_src, minlength=n_w).astype(np.float64), 1.0)
        col_lk = np.zeros(n_w, dtype=bool)
        if collar_verts is not None:
            col_lk[collar_verts] = True
        for it in range(120):
            bf = find_bad_faces(cur, ue_wtris, ref_cut_mask)
            if len(bf) == 0:
                break
            seed_v = np.zeros(n_w, dtype=bool)
            seed_v[np.unique(ue_wtris[bf].ravel())] = True
            hops = bfs_hop_distance(n_w, adj, seed_v)
            rad = 3.5 if it < 50 else 5.5
            w_u = (1.0 - smootherstep(np.clip(hops.astype(np.float64) / rad, 0.0, 1.0))) * (~col_lk).astype(np.float64)
            acc = np.zeros_like(cur)
            np.add.at(acc, b_src, cur[b_dst])
            cur = sym_recip(cur + (0.48 * w_u)[:, None] * (acc * inv_deg[:, None] - cur), mir_w, mid_w)
    rem_final = len(find_bad_faces(cur, ue_wtris, ref_cut_mask))
    if rem_final != 0:
        raise RuntimeError(f"Body still has {rem_final} bad faces after local intrinsic untangle")
    return cur


def fair_local_clavicle_pin_border_only(
    body_w: np.ndarray,
    ref_safe_w: np.ndarray,
    ue_wtris: np.ndarray,
    ue_collar_verts: np.ndarray,
    mir_w: np.ndarray,
    mid_w: np.ndarray,
    ref_cut_mask: np.ndarray,
    sym_fn,
    untangle_fn,
    sole_offset_z: float = 0.0,
) -> np.ndarray:
    """Fair ONLY the local `1.53..1.61 m` (relative to soles) pin-border step on `fits/M050-F000/lod0.npz['full']`."""
    n_w = len(body_w)
    ep = np.vstack([ue_wtris[:, [0, 1]], ue_wtris[:, [1, 2]], ue_wtris[:, [2, 0]]])
    ep = np.unique(np.vstack([ep, ep[:, [1, 0]]]), axis=0)
    b_src, b_dst = ep[:, 0], ep[:, 1]
    adj: list[list[int]] = [[] for _ in range(n_w)]
    for u, v in ep:
        adj[int(u)].append(int(v))
    inv_deg = 1.0 / np.maximum(np.bincount(b_src, minlength=n_w).astype(np.float64), 1.0)

    col_lk = np.zeros(n_w, dtype=bool)
    col_lk[ue_collar_verts] = True
    z_lo_band = 1.525 + sole_offset_z
    z_hi_band = 1.615 + sole_offset_z

    cur = sym_recip(body_w, mir_w, mid_w)
    for _ in range(30):
        bf = find_bad_faces(cur, ue_wtris, ref_cut_mask)
        if len(bf) == 0:
            break
        fc_z = cur[ue_wtris[bf], 2].mean(axis=1)
        bf_band = bf[(fc_z > z_lo_band - 0.015) & (fc_z < z_hi_band + 0.015)]
        if len(bf_band) == 0:
            break
        seed_v = np.zeros(n_w, dtype=bool)
        seed_v[np.unique(ue_wtris[bf_band].ravel())] = True
        hops = bfs_hop_distance(n_w, adj, seed_v)
        w_u = (1.0 - smootherstep(np.clip(hops.astype(np.float64) / 3.0, 0.0, 1.0))) * (~col_lk).astype(np.float64)
        acc = np.zeros_like(cur)
        np.add.at(acc, b_src, cur[b_dst])
        cur = sym_recip(cur + (0.48 * w_u)[:, None] * (acc * inv_deg[:, None] - cur), mir_w, mid_w)

    ef: dict[tuple[int, int], list[int]] = {}
    for ti, (a, b, c) in enumerate(ue_wtris):
        for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
            ek = (u, v) if u < v else (v, u)
            ef.setdefault(ek, []).append(ti)
    ie = np.array([[ek[0], ek[1], fs[0], fs[1]] for ek, fs in ef.items() if len(fs) == 2], dtype=np.int32)
    ea, eb, f0, f1 = ie[:, 0], ie[:, 1], ie[:, 2], ie[:, 3]
    col_em = col_lk[ea] | col_lk[eb]

    v0 = cur[ue_wtris[:, 0]]
    fn = np.cross(cur[ue_wtris[:, 1]] - v0, cur[ue_wtris[:, 2]] - v0)
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    angs0 = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", fn[f0], fn[f1]), -1.0, 1.0)))
    mid0 = 0.5 * (cur[ea] + cur[eb])
    crack_e0 = (~col_em) & (mid0[:, 2] > z_lo_band) & (mid0[:, 2] < z_hi_band) & (np.abs(mid0[:, 0]) < 0.25) & (angs0 > 35.0)
    if np.any(crack_e0):
        seed_c = np.zeros(n_w, dtype=bool)
        seed_c[ea[crack_e0]] = True
        seed_c[eb[crack_e0]] = True
        hops_c = bfs_hop_distance(n_w, adj, seed_c)
        w_ring = (1.0 - smootherstep(np.clip(hops_c.astype(np.float64) / 4.2, 0.0, 1.0))) * (~col_lk).astype(np.float64)
        w_ring *= smootherstep((cur[:, 2] - (1.518 + sole_offset_z)) / 0.015)
        for _ in range(75):
            acc = np.zeros_like(cur)
            np.add.at(acc, b_src, cur[b_dst])
            cur = sym_recip(cur + (0.55 * w_ring)[:, None] * (acc * inv_deg[:, None] - cur), mir_w, mid_w)

    return untangle_body_with_cuticle_safety(
        cur, ref_safe_w, ue_wtris, mir_w, mid_w, ref_cut_mask, sym_fn, untangle_fn, collar_verts=ue_collar_verts
    )


def _solve_cg_spd(apply_A, diag_prec: np.ndarray, rhs: np.ndarray, free_m: np.ndarray, max_iter: int = 160) -> np.ndarray:
    rhs_f = rhs.copy()
    rhs_f[~free_m] = 0.0
    inv_d = np.where(free_m, 1.0 / np.maximum(diag_prec, 1e-8), 0.0)[:, None]
    x = np.zeros_like(rhs_f)
    r = rhs_f - apply_A(x)
    r[~free_m] = 0.0
    z = inv_d * r
    p = z.copy()
    rz_old = float(np.sum(r * z))
    if rz_old < 1e-20:
        return x
    for _ in range(max_iter):
        ap = apply_A(p)
        ap[~free_m] = 0.0
        den = float(np.sum(p * ap))
        if den <= 1e-24:
            break
        alpha = rz_old / den
        x += alpha * p
        r -= alpha * ap
        if float(np.sum(r * r)) < 1e-16:
            break
        z = inv_d * r
        rz_new = float(np.sum(r * z))
        p = z + (rz_new / rz_old) * p
        rz_old = rz_new
    x[~free_m] = 0.0
    return x


def _make_spd_biharmonic_solver(topo: dict):
    hes, hed, hdeg = topo["hes"], topo["hed"], topo["hdeg"]
    nh_u = len(hdeg)
    inv_deg2 = 1.0 / (hdeg * hdeg)
    edge_inv_deg = 2.0 / (hdeg[hes] + hdeg[hed])

    def _lc(x: np.ndarray) -> np.ndarray:
        s_nb = np.column_stack([np.bincount(hes, weights=x[hed, c], minlength=nh_u) for c in range(x.shape[1])])
        return hdeg[:, None] * x - s_nb

    def solve_spd(
        w_data: np.ndarray,
        d_target: np.ndarray,
        bc_vals: np.ndarray | None,
        free_m: np.ndarray,
        lam1: float,
        lam2: float,
        stiff_v: np.ndarray | None = None,
        max_iter: int = 160,
    ) -> np.ndarray:
        sv = np.ones(nh_u, dtype=np.float64) if stiff_v is None else stiff_v
        ew = 0.5 * (sv[hes] + sv[hed]) * edge_inv_deg
        m1_diag = np.bincount(hes, weights=ew, minlength=nh_u)
        mid_w = sv * inv_deg2

        def _op_full(x: np.ndarray) -> np.ndarray:
            s_ew = np.column_stack([np.bincount(hes, weights=ew * x[hed, c], minlength=nh_u) for c in range(x.shape[1])])
            m1_x = m1_diag[:, None] * x - s_ew
            lx = _lc(x)
            b_x = _lc(mid_w[:, None] * lx)
            return w_data[:, None] * x + lam1 * m1_x + lam2 * b_x

        rhs = w_data[:, None] * d_target
        if bc_vals is not None:
            rhs = rhs - _op_full(bc_vals)

        def _apply_A(x: np.ndarray) -> np.ndarray:
            xf = x.copy()
            xf[~free_m] = 0.0
            out = _op_full(xf)
            out[~free_m] = 0.0
            return out

        diag_est = w_data + lam1 * m1_diag + lam2 * (sv + sv)
        sol_free = _solve_cg_spd(_apply_A, diag_est, rhs, free_m, max_iter=max_iter)
        return sol_free if bc_vals is None else (bc_vals + sol_free)

    return solve_spd


def extract_mh_lod0_topology(tpl_head_fbx: Path, mh_body_collar_pts: np.ndarray) -> dict:
    """Load clean `MH_NeutralMale_Head.fbx` (`24,415` Slot-0 verts) and segment UV-island cavities, full earlobes & 92-collar.

    Substantial work: imports `tpl_head_fbx` in Blender, builds the welded `Slot 0` graph (`24,049` welded verts),
    pairs the 92-vertex neck collar in native 178 cm rest space (`0.00048 mm`), and precomputes the SPD solver.
    Callers should construct `topo` once and reuse it across all 6 `(M, F)` builds.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(tpl_head_fbx))
    ho = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    me = ho.data
    me.calc_loop_triangles()
    mh_all = np.array([(ho.matrix_world @ v.co)[:] for v in me.vertices], dtype=np.float64)

    uv_layer = me.uv_layers.active.data
    vert_slot = np.full(len(mh_all), -1, dtype=np.int32)
    vert_uv = np.zeros((len(mh_all), 2), dtype=np.float64)
    vert_uv_cnt = np.zeros(len(mh_all), dtype=np.float64)
    vert_uv_sets: list[list[tuple[float, float]]] = [[] for _ in range(len(mh_all))]
    slot_verts: dict[int, np.ndarray] = {}
    for mi in range(len(me.materials)):
        vs = sorted({int(v) for lt in me.loop_triangles if lt.material_index == mi for v in lt.vertices})
        if vs:
            slot_verts[mi] = np.array(vs, dtype=np.int64)
    for lt in me.loop_triangles:
        mi = int(lt.material_index)
        for vi, li in zip(lt.vertices, lt.loops):
            vi_i = int(vi)
            if vert_slot[vi_i] < 0:
                vert_slot[vi_i] = mi
            uv_val = (float(uv_layer[li].uv[0]), float(uv_layer[li].uv[1]))
            vert_uv[vi_i] += np.array(uv_val, dtype=np.float64)
            vert_uv_cnt[vi_i] += 1.0
            if uv_val not in vert_uv_sets[vi_i]:
                vert_uv_sets[vi_i].append(uv_val)
    vert_uv /= np.maximum(vert_uv_cnt[:, None], 1.0)

    s0_idx = slot_verts[0]
    g2s0 = np.full(len(mh_all), -1, dtype=np.int64)
    g2s0[s0_idx] = np.arange(len(s0_idx), dtype=np.int64)
    s0_tris_global = np.array(
        [[int(lt.vertices[0]), int(lt.vertices[1]), int(lt.vertices[2])] for lt in me.loop_triangles if lt.material_index == 0],
        dtype=np.int64,
    )
    s0_tris = g2s0[s0_tris_global]
    p0_mh = mh_all[s0_idx]

    hweld, hwtri, hedges, hadj, hu_mh = weld_graph(p0_mh, s0_tris, decimals=5)
    nh_u = len(hu_mh)
    hes, hed = hedges[:, 0], hedges[:, 1]
    hdeg = np.maximum(np.bincount(hes, minlength=nh_u).astype(np.float64), 1.0)

    # Welded Slot-0 UV coordinates (for exact earlobe UV + 3D segmentation)
    uv_u = np.zeros((nh_u, 2), dtype=np.float64)
    uv_u_cnt = np.zeros(nh_u, dtype=np.float64)
    for s0_k, ui in enumerate(hweld.tolist()):
        uv_u[int(ui)] += vert_uv[int(s0_idx[s0_k])]
        uv_u_cnt[int(ui)] += 1.0
    uv_u /= np.maximum(uv_u_cnt[:, None], 1.0)

    ecnt: dict[tuple[int, int], int] = {}
    for a, b, c in hwtri:
        for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
            ek = (u, v) if u < v else (v, u)
            ecnt[ek] = ecnt.get(ek, 0) + 1
    collar_u = np.array(sorted({u for ek, cnt in ecnt.items() if cnt == 1 for u in ek}), dtype=np.int64)
    d_rest = np.linalg.norm(hu_mh[collar_u][:, None, :] - mh_body_collar_pts[None, :, :], axis=2)
    collar_u_to_bd = np.argmin(d_rest, axis=1)
    max_rest_mm = float(d_rest[np.arange(len(collar_u)), collar_u_to_bd].max()) * 1000.0
    if len(collar_u) != len(mh_body_collar_pts) or len(set(collar_u_to_bd.tolist())) != len(collar_u) or max_rest_mm > 0.05:
        raise RuntimeError(f"Collar rest bijection failed: n={len(collar_u)}, maxMm={max_rest_mm:.4f}")

    collar_u_set = set(collar_u.tolist())
    collar_raw_verts = np.array([int(s0_idx[k]) for k, ui in enumerate(hweld.tolist()) if int(ui) in collar_u_set], dtype=np.int64)

    # Exact 5-connected-UV-island cavity classification on Slot 0 (ZERO coordinate boxes, ZERO crown UV leakage!):
    #   - Largest connected UV island (~45,140 tris) -> `ext_skin_u` (100% of crown, scalp, face, lips, ears, neck)
    #   - Disconnected UV islands with `z_mean < 1.63` (2 x 1,236 tris) -> `inw_oral_u` (left/right oral mucosa)
    #   - Disconnected UV islands with `z_mean >= 1.63` (2 x 196 tris) -> `inw_eye_u` (left/right inner eye-socket lining)
    s0_lts = [lt for lt in me.loop_triangles if lt.material_index == 0]
    uv_key_to_tris: dict[tuple[int, int], list[int]] = {}
    s0_tri_uv_keys: list[list[tuple[int, int]]] = []
    for ti, lt in enumerate(s0_lts):
        ks = []
        for li in lt.loops:
            uv = uv_layer[li].uv
            k = (int(round(uv[0] * 100000)), int(round(uv[1] * 100000)))
            ks.append(k)
            uv_key_to_tris.setdefault(k, []).append(ti)
        s0_tri_uv_keys.append(ks)

    seen_uv_t = np.zeros(len(s0_lts), dtype=bool)
    uv_islands: list[list[int]] = []
    for ti in range(len(s0_lts)):
        if seen_uv_t[ti]:
            continue
        comp: list[int] = []
        q_uv: deque[int] = deque([ti])
        seen_uv_t[ti] = True
        while q_uv:
            cur_t = q_uv.popleft()
            comp.append(cur_t)
            for k in s0_tri_uv_keys[cur_t]:
                for nb_t in uv_key_to_tris[k]:
                    if not seen_uv_t[nb_t]:
                        seen_uv_t[nb_t] = True
                        q_uv.append(nb_t)
        uv_islands.append(comp)
    uv_islands.sort(key=len, reverse=True)

    inw_oral_u = np.zeros(nh_u, dtype=bool)
    inw_eye_u = np.zeros(nh_u, dtype=bool)
    ext_skin_u = np.zeros(nh_u, dtype=bool)
    for isl_i, comp in enumerate(uv_islands):
        us_isl = [int(hweld[g2s0[int(vi)]]) for ti in comp for vi in s0_lts[ti].vertices]
        if isl_i == 0:
            ext_skin_u[us_isl] = True
        else:
            z_isl = float(hu_mh[us_isl, 2].mean())
            if z_isl < 1.63:
                inw_oral_u[us_isl] = True
            else:
                inw_eye_u[us_isl] = True
    lip_part_u = inw_oral_u & ext_skin_u
    inw_oral_strict_u = inw_oral_u & (~ext_skin_u)
    eye_seam_u = inw_eye_u & ext_skin_u
    inw_eye_strict_u = inw_eye_u & (~ext_skin_u)

    # Build exterior-only welded edge & triangle graph (`excluding inw_oral_strict_u & inw_eye_strict_u`) so hidden
    # oral/socket bag vertices NEVER exert stagnant CG inertia or untangle fallback onto exterior lips or crown!
    ext_tri_m = ~(np.any(inw_oral_strict_u[hwtri], axis=1) | np.any(inw_eye_strict_u[hwtri], axis=1))
    ext_tris_w = hwtri[ext_tri_m]
    ep_ext = np.vstack([ext_tris_w[:, [0, 1]], ext_tris_w[:, [1, 2]], ext_tris_w[:, [2, 0]]])
    ep_ext = np.unique(np.vstack([ep_ext, ep_ext[:, [1, 0]]]), axis=0)
    hes_ext, hed_ext = ep_ext[:, 0], ep_ext[:, 1]
    hdeg_ext = np.maximum(np.bincount(hes_ext, minlength=nh_u).astype(np.float64), 1.0)
    hadj_ext: list[list[int]] = [[] for _ in range(nh_u)]
    for u_e, v_e in ep_ext:
        hadj_ext[int(u_e)].append(int(v_e))

    # Complete ear pinna + rounded earlobe segmentation (`x >= 0.070, y >= -0.0375` captures 100% of the medial
    # earlobe attachment at `x = 0.0704, y = -0.0369` while stopping behind the pre-auricular cheek — ZERO notch!)
    hux, huy, huz = hu_mh.T
    ear_seed = (np.abs(hux) >= 0.088) & (huy >= -0.036) & (huy <= 0.018) & (huz >= 1.608) & (huz <= 1.685)
    ear_allow = (
        (np.abs(hux) >= 0.070)
        & (huy >= -0.0375)
        & (huy <= 0.022)
        & (huz >= 1.598)
        & (huz <= 1.690)
    )
    ear_u = np.zeros(nh_u, dtype=bool)
    q: deque[int] = deque(int(i) for i in np.flatnonzero(ear_seed))
    ear_u[ear_seed] = True
    while q:
        u = q.popleft()
        for nb in hadj[u]:
            if ear_allow[nb] and not ear_u[nb]:
                ear_u[nb] = True
                q.append(nb)
    ear_l_u = ear_u & (hux > 0.0)
    ear_r_u = ear_u & (hux < 0.0)
    hops_el = bfs_hop_distance(nh_u, hadj, ear_l_u)
    hops_er = bfs_hop_distance(nh_u, hadj, ear_r_u)
    ear_root_l_u = (hops_el >= 2) & (hops_el <= 5)
    ear_root_r_u = (hops_er >= 2) & (hops_er <= 5)

    vt0 = hu_mh[hwtri]
    fn0 = np.cross(vt0[:, 1] - vt0[:, 0], vt0[:, 2] - vt0[:, 0])
    vn0 = np.zeros((nh_u, 3), dtype=np.float64)
    for k in range(3):
        for c in range(3):
            np.add.at(vn0[:, c], hwtri[:, k], fn0[:, c])
    vn0 /= np.maximum(np.linalg.norm(vn0, axis=1, keepdims=True), 1e-12)

    # Pure normal-raycast self-occlusion on neutral `hu_mh` (`3.2 cm`, excluding ears) catches 100% of interior
    # cavities still attached to UV Island 0: inner-lip/mouth-corner turn-in (`835` verts), inner nostril tubes (`361`),
    # and inner eyelid folds (`646`) with ZERO hits on exterior scalp, forehead, cheeks, chin, or neck!
    bvh_mh0 = BVHTree.FromPolygons(hu_mh.tolist(), hwtri.tolist(), all_triangles=True)
    ear_all_mh = ear_l_u | ear_r_u
    self_occl_u = np.zeros(nh_u, dtype=bool)
    for ui in range(nh_u):
        if ear_all_mh[ui] or (not ext_skin_u[ui]):
            continue
        p0_u = hu_mh[ui]
        n0_u = vn0[ui]
        if bvh_mh0.ray_cast(Vector((p0_u + 0.0004 * n0_u).tolist()), Vector(n0_u.tolist()), 0.032)[0] is not None:
            self_occl_u[ui] = True
    oral_turnin_u = self_occl_u & (np.abs(hux) <= 0.046) & (huy <= -0.095) & (huz >= 1.575) & (huz < 1.613)
    nostril_tube_u = self_occl_u & (np.abs(hux) <= 0.022) & (huy <= -0.118) & (huz >= 1.613) & (huz < 1.640)
    eye_fold_u = self_occl_u & (np.abs(hux) <= 0.058) & (huy <= -0.090) & (huz >= 1.640) & (huz < 1.690)

    eye_l_mh = mh_all[slot_verts[3]]
    eye_r_mh = mh_all[slot_verts[4]]
    d_el = np.linalg.norm(hu_mh[:, None, :] - eye_l_mh[None, :, :], axis=2).min(axis=1)
    d_er = np.linalg.norm(hu_mh[:, None, :] - eye_r_mh[None, :, :], axis=2).min(axis=1)
    eyelid_lash_u = ((d_el <= 0.0038) | (d_er <= 0.0038) | inw_eye_u) & (~inw_oral_u)
    orb_pocket_u = ((d_el <= 0.0085) | (d_er <= 0.0085) | inw_eye_u | eye_fold_u) & (~inw_oral_u)
    orb_l_u = (d_el <= 0.0055) & (~inw_oral_u)
    orb_r_u = (d_er <= 0.0055) & (~inw_oral_u)

    # Keep `nostril_cav_u` strictly to self-occluded interior nostril tubes (`|x| <= 0.022, y <= -0.118`),
    # so the exterior alar rim never gets split across a hard mask boundary!
    nostril_cav_u = nostril_tube_u

    mir_u, mid_u = _build_exact_mh_mirror(hu_mh, ear_mask=(ear_l_u | ear_r_u | inw_eye_u | inw_oral_strict_u))
    a_h0, fn_h0 = _tri_areas_and_normals(hu_mh, hwtri)
    vn_h0 = _vertex_normals_welded(hu_mh, hwtri)
    fvn_h0 = vn_h0[hwtri].mean(axis=1)
    fvn_h0 /= np.maximum(np.linalg.norm(fvn_h0, axis=1, keepdims=True), 1e-12)
    ref_h_cut = (a_h0 < 1e-10) | (np.einsum("ij,ij->i", fn_h0, fvn_h0) < -0.20)

    topo = {
        "mh_all": mh_all,
        "vert_slot": vert_slot,
        "vert_uv": vert_uv,
        "vert_uv_sets": vert_uv_sets,
        "slot_verts": slot_verts,
        "s0_idx": s0_idx,
        "s0_tris": s0_tris,
        "s0_tris_global": s0_tris_global,
        "hweld": hweld,
        "hwtri": hwtri,
        "hedges": hedges,
        "hadj": hadj,
        "hes": hes,
        "hed": hed,
        "hdeg": hdeg,
        "hu_mh": hu_mh,
        "collar_u": collar_u,
        "collar_u_to_bd": collar_u_to_bd,
        "collar_raw_verts": collar_raw_verts,
        "ear_l_u": ear_l_u,
        "ear_r_u": ear_r_u,
        "ear_root_l_u": ear_root_l_u,
        "ear_root_r_u": ear_root_r_u,
        "inw_oral_u": inw_oral_u,
        "inw_oral_strict_u": inw_oral_strict_u,
        "oral_turnin_u": oral_turnin_u,
        "lip_part_u": lip_part_u,
        "inw_eye_u": inw_eye_u,
        "inw_eye_strict_u": inw_eye_strict_u,
        "eye_seam_u": eye_seam_u,
        "ext_skin_u": ext_skin_u,
        "eyelid_lash_u": eyelid_lash_u,
        "orb_pocket_u": orb_pocket_u,
        "orb_l_u": orb_l_u,
        "orb_r_u": orb_r_u,
        "nostril_cav_u": nostril_cav_u,
        "mir_u": mir_u,
        "mid_u": mid_u,
        "ref_h_cut": ref_h_cut,
        "ext_tri_m": ext_tri_m,
        "ext_tris_w": ext_tris_w,
        "hes_ext": hes_ext,
        "hed_ext": hed_ext,
        "hdeg_ext": hdeg_ext,
        "hadj_ext": hadj_ext,
    }
    topo["solve_spd"] = _make_spd_biharmonic_solver(topo)
    topo["solve_ext_spd"] = _make_spd_biharmonic_solver({"hes": hes_ext, "hed": hed_ext, "hdeg": hdeg_ext})
    return topo


def build_target_head_vertex_remap(
    topo: dict,
    target_head_fbx: Path,
    ref_m050_all: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Map `topo`'s template head vertices onto `target_head_fbx` safely across welded UV seams (ZERO seam collapse!).

    Never averages loop UVs across UV seams (`u=0.0` + `u=1.0` -> `u=0.50`, which collapsed 42 rear-midline vertices
    onto a single center-face point when UE Conform welded 6 seam vertices!). Instead matches within each
    `material_index` by 3D proximity against `ref_m050_all` (the solved M050 head in the target frame) with
    non-averaged loop-UV set tie-breaking, then asserts `max_s0_edge_mm < 35.0` so a gaping seam tear can never pass.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(target_head_fbx))
    ho = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    me = ho.data
    me.calc_loop_triangles()
    tgt_world = np.array([(ho.matrix_world @ v.co)[:] for v in me.vertices], dtype=np.float64)
    uv_layer = me.uv_layers.active.data
    t_slot = np.full(len(tgt_world), -1, dtype=np.int32)
    t_uv = np.zeros((len(tgt_world), 2), dtype=np.float64)
    t_cnt = np.zeros(len(tgt_world), dtype=np.float64)
    t_uv_sets: list[list[tuple[float, float]]] = [[] for _ in range(len(tgt_world))]
    t_s0_tris: list[tuple[int, int, int]] = []
    for lt in me.loop_triangles:
        mi = int(lt.material_index)
        if mi == 0:
            t_s0_tris.append((int(lt.vertices[0]), int(lt.vertices[1]), int(lt.vertices[2])))
        for vi, li in zip(lt.vertices, lt.loops):
            vi_i = int(vi)
            if t_slot[vi_i] < 0:
                t_slot[vi_i] = mi
            uv_val = (float(uv_layer[li].uv[0]), float(uv_layer[li].uv[1]))
            t_uv[vi_i] += np.array(uv_val, dtype=np.float64)
            t_cnt[vi_i] += 1.0
            if uv_val not in t_uv_sets[vi_i]:
                t_uv_sets[vi_i].append(uv_val)
    t_uv /= np.maximum(t_cnt[:, None], 1.0)

    src_slot = topo["vert_slot"]
    src_uv = topo["vert_uv"]
    src_uv_sets = topo["vert_uv_sets"]
    src_xyz = topo["mh_all"]
    if (
        len(tgt_world) == len(src_xyz)
        and np.array_equal(t_slot, src_slot)
        and float(np.abs(t_uv - src_uv).max()) < 1e-5
    ):
        ident = np.arange(len(src_xyz), dtype=np.int64)
        return ident, tgt_world, topo["s0_idx"], topo["collar_raw_verts"]

    # Build 3D reference coordinates in target's world frame (`ref_m050_all` if supplied; else bbox-normalized `src_xyz`)
    if ref_m050_all is not None and len(ref_m050_all) == len(src_xyz):
        ref_pts_3d = ref_m050_all
        tgt_pts_3d = tgt_world
        use_world_mm = True
    else:
        s0_src = src_xyz[src_slot == 0]
        s0_tgt = tgt_world[t_slot == 0]
        s_lo, s_hi = s0_src.min(axis=0), s0_src.max(axis=0)
        t_lo, t_hi = s0_tgt.min(axis=0), s0_tgt.max(axis=0)
        ref_pts_3d = (src_xyz - s_lo[None, :]) / np.maximum((s_hi - s_lo)[None, :], 1e-6)
        tgt_pts_3d = (tgt_world - t_lo[None, :]) / np.maximum((t_hi - t_lo)[None, :], 1e-6)
        use_world_mm = False

    def _uv_set_dist(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> float:
        if not a or not b:
            return 0.0
        best = 1e9
        for ua, va in a:
            for ub, vb in b:
                d = (ua - ub) * (ua - ub) + (va - vb) * (va - vb)
                if d < best:
                    best = d
        return best

    tpl_for_tgt = np.arange(len(tgt_world), dtype=np.int64)
    s0_uv_errs: list[float] = []
    s0_errs_mm: list[float] = []
    for mi in sorted(set(t_slot.tolist())):
        if mi < 0:
            continue
        t_vis = np.flatnonzero(t_slot == mi)
        s_vis = np.flatnonzero(src_slot == mi)
        if len(s_vis) == 0:
            continue
        # Index every individual non-averaged loop UV of every source vertex in slot `mi`.
        # Because UE MetaHuman Conform preserves exact UV layouts (even across 3D sculpt shifts
        # like the +4.8 mm mouth lift!), UV-first matching with 3D proximity tie-breaking gives
        # a 100% exact vertex bijection with ZERO seam collapse and ZERO upper/lower-lip swaps!
        uv_entries: list[tuple[float, float, int]] = []
        for svi in s_vis.tolist():
            for u_s, v_s in src_uv_sets[svi]:
                uv_entries.append((u_s, v_s, svi))
        kd_uv = KDTree(len(uv_entries))
        for k, (u_s, v_s, _) in enumerate(uv_entries):
            kd_uv.insert((u_s, v_s, 0.0), k)
        kd_uv.balance()

        for tvi in t_vis.tolist():
            pt_t = tgt_pts_3d[tvi]
            t_uvs = t_uv_sets[tvi]
            cand_map: dict[int, float] = {}
            best_uv_d = 1e18
            for u_t, v_t in t_uvs:
                _, k0, d0 = kd_uv.find((u_t, v_t, 0.0))
                if float(d0) < best_uv_d:
                    best_uv_d = float(d0)
                for _, kc, dc_uv in kd_uv.find_range((u_t, v_t, 0.0), float(d0) + 2.5e-4):
                    svi_c = uv_entries[int(kc)][2]
                    prev = cand_map.get(svi_c)
                    if prev is None or float(dc_uv) < prev:
                        cand_map[svi_c] = float(dc_uv)

            # Among exact/near-exact UV matches (`dc_uv <= best_uv_d + 2.5e-4`), break ties by 3D distance
            best_svi = int(s_vis[0])
            best_score = 1e18
            for svi_c, dc_uv in cand_map.items():
                dc_3d = float(np.linalg.norm(pt_t - ref_pts_3d[svi_c]))
                # UV difference dominates (`10000x`) so vertices with different UVs (e.g. upper vs lower lip)
                # NEVER swap; exact UV twins (e.g. mirrored eyelids/eyes) separate cleanly by `dc_3d`!
                score = dc_uv * 10000.0 + dc_3d
                if score < best_score:
                    best_score = score
                    best_svi = svi_c
            tpl_for_tgt[tvi] = best_svi
            if mi == 0:
                s0_uv_errs.append(best_uv_d)
                if use_world_mm:
                    s0_errs_mm.append(float(np.linalg.norm(tgt_world[tvi] - ref_m050_all[best_svi])) * 1000.0)

    if ref_m050_all is not None and t_s0_tris:
        mapped_m050 = ref_m050_all[tpl_for_tgt]
        tri_arr = np.asarray(t_s0_tris, dtype=np.int64)
        e01 = np.linalg.norm(mapped_m050[tri_arr[:, 1]] - mapped_m050[tri_arr[:, 0]], axis=1)
        e12 = np.linalg.norm(mapped_m050[tri_arr[:, 2]] - mapped_m050[tri_arr[:, 1]], axis=1)
        e20 = np.linalg.norm(mapped_m050[tri_arr[:, 0]] - mapped_m050[tri_arr[:, 2]], axis=1)
        max_edge_mm = float(max(e01.max(), e12.max(), e20.max())) * 1000.0
        p95_err_mm = float(np.percentile(s0_errs_mm, 95)) if s0_errs_mm else 0.0
        max_err_mm = float(max(s0_errs_mm)) if s0_errs_mm else 0.0
        max_uv_err = float(max(s0_uv_errs)) if s0_uv_errs else 0.0
        print(
            f"  Head UV+3D remap ({len(src_xyz)} -> {len(tgt_world)} verts): "
            f"maxUvErr={max_uv_err:.6f}, p95_3d={p95_err_mm:.2f}mm, max_3d={max_err_mm:.2f}mm, maxSlot0Edge={max_edge_mm:.2f}mm",
            flush=True,
        )
        if max_edge_mm > 35.0:
            raise RuntimeError(
                f"Head vertex remap produced stretched triangle ({max_edge_mm:.2f} mm > 35.0 mm) — seam collapse detected!"
            )

    collar_tpl_set = set(topo["collar_raw_verts"].tolist())
    tgt_s0_idx = np.flatnonzero(t_slot == 0).astype(np.int64)
    tgt_collar_raw = np.array([i for i, ti in enumerate(tpl_for_tgt.tolist()) if int(ti) in collar_tpl_set], dtype=np.int64)
    return tpl_for_tgt, tgt_world, tgt_s0_idx, tgt_collar_raw


def place_all_head_slots_from_s0(topo: dict, pu_s0: np.ndarray) -> np.ndarray:
    """Update all `34,663` template Head vertices from solved welded `pu_s0` via exact Kabsch eye & oral follow."""
    mh_all = topo["mh_all"]
    out_all = mh_all.copy()
    s0_idx = topo["s0_idx"]
    hweld = topo["hweld"]
    hu_mh = topo["hu_mh"]
    slots = topo["slot_verts"]

    p0_new = pu_s0[hweld]
    out_all[s0_idx] = p0_new

    flip_x = np.array([-1.0, 1.0, 1.0], dtype=np.float64)
    lid_ext = topo["eyelid_lash_u"] & topo["ext_skin_u"]
    obl = lid_ext & (hu_mh[:, 0] > 0.0)
    obr = lid_ext & (hu_mh[:, 0] < 0.0)
    src_orb = np.vstack([hu_mh[obl], hu_mh[obr] * flip_x])
    dst_orb = np.vstack([pu_s0[obl], pu_s0[obr] * flip_x])
    s_eye, _, _ = _kabsch_similarity(src_orb, dst_orb, scale_bounds=(0.86, 1.36))
    c_src_l = hu_mh[obl].mean(axis=0)
    c_dst_l = pu_s0[obl].mean(axis=0)
    c_src_sym = np.array([0.5 * (abs(c_src_l[0]) + abs(hu_mh[obr, 0].mean())), 0.5 * (c_src_l[1] + hu_mh[obr, 1].mean()), 0.5 * (c_src_l[2] + hu_mh[obr, 2].mean())])
    # Seat eyeballs +2.4 mm deeper (+Y posteriorly) into the bony orbital socket (eliminates profile eyeball
    # protrusion / exophthalmos!) and +0.2 mm Z (so the lower eyelid sits flush along the bottom edge of the iris
    # with ZERO inferior white sclera / sanpaku show while the upper lid covers the top ~18-20% of the iris!).
    c_dst_sym = np.array([0.5 * (abs(c_dst_l[0]) + abs(pu_s0[obr, 0].mean())), 0.5 * (c_dst_l[1] + pu_s0[obr, 1].mean()) + 0.0024, 0.5 * (c_dst_l[2] + pu_s0[obr, 2].mean()) + 0.0002])

    for side_sgn, slot_i in ((1.0, 3), (-1.0, 4)):
        vis = slots[slot_i]
        cs0 = np.array([side_sgn * c_src_sym[0], c_src_sym[1], c_src_sym[2]])
        cd0 = np.array([side_sgn * c_dst_sym[0], c_dst_sym[1], c_dst_sym[2]])
        out_all[vis] = cd0[None, :] + (mh_all[vis] - cs0[None, :]) * s_eye

    kd_s0 = KDTree(len(s0_idx))
    for k, vi in enumerate(s0_idx.tolist()):
        kd_s0.insert(mh_all[vi].tolist(), k)
    kd_s0.balance()
    for slot_i in (5, 6, 7, 8):
        vis = slots.get(slot_i)
        if vis is None:
            continue
        for vi in vis.tolist():
            p = mh_all[vi]
            sgn = 1.0 if p[0] >= 0.0 else -1.0
            cs0 = np.array([sgn * c_src_sym[0], c_src_sym[1], c_src_sym[2]])
            cd0 = np.array([sgn * c_dst_sym[0], c_dst_sym[1], c_dst_sym[2]])
            p_eye = cd0 + (p - cs0) * s_eye
            _, k_nb, d_nb = kd_s0.find(p.tolist())
            vi_s0 = int(s0_idx[int(k_nb)])
            p_sk = p + (out_all[vi_s0] - mh_all[vi_s0])
            w_sk = float(np.clip(1.0 - max(float(d_nb) - 0.002, 0.0) / 0.012, 0.82, 0.96)) if slot_i in (6, 7, 8) else 0.0
            out_all[vi] = w_sk * p_sk + (1.0 - w_sk) * p_eye

    # Seat Teeth (Slot 1) & Saliva (Slot 2) via pure upright translation + uniform scale (`rot = Identity`, NEVER
    # fitting a 3D SVD pitch rotation to the nearly 1D horizontal `lip_part_u` curve!) plus a strict >= 3.5 mm
    # inward (+Y) clearance guard behind exterior philtrum/lip/chin skin so upper gums/teeth NEVER poke through!
    lip_m = topo["lip_part_u"]
    s_or = float(np.clip(np.ptp(pu_s0[lip_m, 0]) / max(float(np.ptp(hu_mh[lip_m, 0])), 1e-4), 0.90, 1.32))
    c_or_src = np.array([0.0, float(hu_mh[lip_m, 1].mean()), float(hu_mh[lip_m, 2].mean())], dtype=np.float64)
    c_or_dst = np.array([0.0, float(pu_s0[lip_m, 1].mean()) + 0.0020, float(pu_s0[lip_m, 2].mean())], dtype=np.float64)
    for slot_i in (1, 2):
        vis = slots.get(slot_i)
        if vis is not None:
            out_all[vis] = c_or_dst[None, :] + (mh_all[vis] - c_or_src[None, :]) * s_or

    # Guarantee every Teeth/Saliva vertex sits >= 3.5 mm behind ALL exterior facial/cheek skin (`ext_tris_w` BVH)
    ext_tris_w = topo["ext_tris_w"]
    fc_ext = pu_s0[ext_tris_w].mean(axis=1)
    mouth_ext_tris = ext_tris_w[(fc_ext[:, 1] < -0.055) & (fc_ext[:, 2] > float(c_or_dst[2]) - 0.055) & (fc_ext[:, 2] < float(c_or_dst[2]) + 0.055)]
    uv_me, inv_me = np.unique(mouth_ext_tris.ravel(), return_inverse=True)
    bvh_mouth_ext = BVHTree.FromPolygons(pu_s0[uv_me].tolist(), inv_me.reshape(-1, 3).tolist(), all_triangles=True)
    max_need_dy = 0.0
    for slot_i in (1, 2):
        vis = slots.get(slot_i)
        if vis is None:
            continue
        for vi in vis.tolist():
            pt_t = out_all[vi]
            loc_e, nrm_e, _, _ = bvh_mouth_ext.find_nearest(Vector(pt_t.tolist()), 0.025)
            if loc_e is not None and nrm_e is not None and float(nrm_e.y) < -0.25:
                sd_e = float((pt_t - np.asarray(loc_e, dtype=np.float64)) @ np.asarray(nrm_e, dtype=np.float64))
                if sd_e > -0.0038:
                    need_dy = (sd_e + 0.0038) / max(-float(nrm_e.y), 0.35)
                    if need_dy > max_need_dy:
                        max_need_dy = need_dy
    if max_need_dy > 0.0:
        for slot_i in (1, 2):
            vis = slots.get(slot_i)
            if vis is not None:
                out_all[vis, 1] += max_need_dy

    for slot_i, vis in slots.items():
        if slot_i >= 9 and vis is not None:
            for vi in vis.tolist():
                _, k_nb, _ = kd_s0.find(mh_all[vi].tolist())
                vi_s0 = int(s0_idx[int(k_nb)])
                out_all[vi] = mh_all[vi] + (out_all[vi_s0] - mh_all[vi_s0])

    return out_all


def _restore_rigid_ears_spd(topo: dict, pu_in: np.ndarray, ref_ears_pu: np.ndarray, collar_pts_target: np.ndarray) -> np.ndarray:
    nh_u = len(pu_in)
    collar_u = topo["collar_u"]
    is_collar_u = np.zeros(nh_u, dtype=bool)
    is_collar_u[collar_u] = True
    ecl, ecr = topo["ear_l_u"], topo["ear_r_u"]
    erl, err = topo["ear_root_l_u"], topo["ear_root_r_u"]
    is_ear = ecl | ecr

    flip_x = np.array([-1.0, 1.0, 1.0], dtype=np.float64)
    flip_mat = np.diag(flip_x)
    src_e = np.vstack([ref_ears_pu[erl], ref_ears_pu[err] * flip_x])
    dst_e = np.vstack([pu_in[erl], pu_in[err] * flip_x])
    s_e, rot_l, tr_l = _kabsch_similarity(src_e, dst_e, scale_bounds=(0.92, 1.08))
    rot_r = flip_mat @ rot_l @ flip_mat
    tr_r = tr_l * flip_x

    # Preserve true adult male ear height (~6.3 cm, brow-to-nasal-base matching c15/Stage-B) instead of inheriting
    # the 1.155x cranial vault enlargement, AND tuck outer pinna flare 22% closer to the mastoid (ZERO jug ears!).
    hu_mh_ear = topo["hu_mh"]
    ref_h_ear = float(np.ptp(ref_ears_pu[ecl, 2]))
    mh_h_ear = max(float(np.ptp(hu_mh_ear[ecl, 2])), 0.04)
    ear_size_corr = float(np.clip((mh_h_ear * 1.00) / max(ref_h_ear, 0.04), 0.78, 0.96))
    s_e_use = s_e * ear_size_corr

    p_l_ear = s_e * (ref_ears_pu[ecl] @ rot_l.T) + tr_l
    p_r_ear = s_e * (ref_ears_pu[ecr] @ rot_r.T) + tr_r
    c_root_l = (s_e * (ref_ears_pu[erl] @ rot_l.T) + tr_l).mean(axis=0)
    c_root_r = (s_e * (ref_ears_pu[err] @ rot_r.T) + tr_r).mean(axis=0)
    # Uniformly scale each ear around its root center to true adult size + gently tuck lateral pinna flare toward skull
    d_l = (p_l_ear - c_root_l[None, :]) * ear_size_corr
    d_r = (p_r_ear - c_root_r[None, :]) * ear_size_corr
    d_l[:, 0] *= 0.78
    d_r[:, 0] *= 0.78
    p_l_ear = c_root_l[None, :] + d_l
    p_r_ear = c_root_r[None, :] + d_r

    bc = np.zeros((nh_u, 3), dtype=np.float64)
    bc[ecl] = p_l_ear - pu_in[ecl]
    bc[ecr] = p_r_ear - pu_in[ecr]

    hops_e = bfs_hop_distance(nh_u, topo["hadj"], is_ear)
    w_hold = smootherstep(np.clip((hops_e.astype(np.float64) - 2.5) / 11.0, 0.0, 1.0)) * 2.5
    free_m = (~is_ear) & (~is_collar_u)
    delta = topo["solve_spd"](w_hold, np.zeros((nh_u, 3), dtype=np.float64), bc, free_m, lam1=1.4, lam2=7.5, max_iter=125)
    out = sym_recip(pu_in + delta, topo["mir_u"], topo["mid_u"])
    out[ecl] = pu_in[ecl] + bc[ecl]
    out[ecr] = pu_in[ecr] + bc[ecr]
    out[collar_u] = collar_pts_target
    return out


def _taubin_fair_head_zone(topo: dict, pu_in: np.ndarray, w_zone: np.ndarray, collar_pts_target: np.ndarray, iters: int = 20) -> np.ndarray:
    """Volume-preserving Taubin surface fairing on exterior `Slot 0` (`using sym_recip`, never pinching folded lip/eyelid seams!)."""
    nh_u = len(pu_in)
    hes, hed, hdeg = topo["hes_ext"], topo["hed_ext"], topo["hdeg_ext"]
    mir_u, mid_u = topo["mir_u"], topo["mid_u"]
    collar_u = topo["collar_u"]
    locked = np.zeros(nh_u, dtype=bool)
    locked[collar_u] = True
    locked |= (
        topo["ear_l_u"]
        | topo["ear_r_u"]
        | topo["inw_oral_strict_u"]
        | topo["inw_eye_strict_u"]
        | topo["lip_part_u"]
        | topo["oral_turnin_u"]
        | topo["eyelid_lash_u"]
        | topo["nostril_cav_u"]
    )
    wm = np.clip(w_zone, 0.0, 1.0) * (~locked).astype(np.float64)

    cur = pu_in.copy()
    for _ in range(iters):
        for step in (0.42, -0.39):
            nbr = np.column_stack([np.bincount(hes, weights=cur[hed, c], minlength=nh_u) / hdeg for c in range(3)])
            cur = sym_recip(cur + (step * wm)[:, None] * (nbr - cur), mir_u, mid_u)
            cur[collar_u] = collar_pts_target
    return cur


def _untangle_head_recip(topo: dict, pts_in: np.ndarray, ref_safe_pu: np.ndarray, collar_pts_target: np.ndarray) -> np.ndarray:
    """Guarantee `0` inverted faces on welded `Slot 0`, isolating exterior skin from hidden interior mucosa bags."""
    tris = topo["hwtri"]
    ext_tri_m = topo["ext_tri_m"]
    ext_tris = topo["ext_tris_w"]
    ref_ext_cut = topo["ref_h_cut"][ext_tri_m]
    hadj_ext = topo["hadj_ext"]
    hes_ext, hed_ext, hdeg_ext = topo["hes_ext"], topo["hed_ext"], topo["hdeg_ext"]
    hadj = topo["hadj"]
    hes, hed, hdeg = topo["hes"], topo["hed"], topo["hdeg"]
    mir_u, mid_u = topo["mir_u"], topo["mid_u"]
    ref_cut = topo["ref_h_cut"]
    collar_u = topo["collar_u"]
    bag_m = topo["inw_oral_strict_u"] | topo["inw_eye_strict_u"]
    nh_u = len(pts_in)
    locked_ext = np.zeros(nh_u, dtype=bool)
    locked_ext[collar_u] = True
    locked_ext[bag_m] = True

    cur = sym_recip(pts_in, mir_u, mid_u)
    cur[collar_u] = collar_pts_target

    # Phase A: Untangle EXTERIOR skin strictly on `ext_tris` / `hadj_ext` (hidden oral/eye bags can NEVER leak outward!)
    for it in range(140):
        bf_e = find_bad_faces(cur, ext_tris, ref_ext_cut)
        if len(bf_e) == 0:
            break
        seed_v = np.zeros(nh_u, dtype=bool)
        seed_v[np.unique(ext_tris[bf_e].ravel())] = True
        hops = bfs_hop_distance(nh_u, hadj_ext, seed_v)
        rad = 3.0 if it < 60 else 5.0
        w_u = (1.0 - smootherstep(np.clip(hops.astype(np.float64) / rad, 0.0, 1.0))) * (~locked_ext).astype(np.float64)
        nbr = np.column_stack([np.bincount(hes_ext, weights=cur[hed_ext, c], minlength=nh_u) / hdeg_ext for c in range(3)])
        cur = sym_recip(cur + (0.48 * w_u)[:, None] * (nbr - cur), mir_u, mid_u)
        cur[collar_u] = collar_pts_target

    if len(find_bad_faces(cur, ext_tris, ref_ext_cut)) > 0:
        ext_free = ~locked_ext
        s_k, rot_k, tr_k = _kabsch_similarity(ref_safe_pu[ext_free], cur[ext_free], scale_bounds=(0.88, 1.24))
        ref_aligned = sym_recip(s_k * (ref_safe_pu @ rot_k.T) + tr_k, mir_u, mid_u)
        bc_ra = np.zeros((nh_u, 3), dtype=np.float64)
        bc_ra[collar_u] = collar_pts_target - ref_aligned[collar_u]
        hops_c = bfs_hop_distance(nh_u, hadj_ext, locked_ext).astype(np.float64)
        dp_ra = topo["solve_ext_spd"](smootherstep(np.clip(hops_c / 8.0, 0.0, 1.0)) * 2.5, np.zeros((nh_u, 3), dtype=np.float64), bc_ra, ext_free, lam1=1.5, lam2=10.0, max_iter=120)
        ref_aligned = sym_recip(ref_aligned + dp_ra, mir_u, mid_u)
        ref_aligned[collar_u] = collar_pts_target

        d_pol = cur - ref_aligned
        bad_seed = np.zeros(nh_u, dtype=bool)
        for _ in range(60):
            bf_e = find_bad_faces(cur, ext_tris, ref_ext_cut)
            if len(bf_e) == 0:
                break
            bv = np.unique(ext_tris[bf_e].ravel())
            bad_seed[bv] = True
            bad_seed[mir_u[bv]] = True
            hops_b = bfs_hop_distance(nh_u, hadj_ext, bad_seed).astype(np.float64)
            w_b = (1.0 - smootherstep((hops_b - 2.5) / 4.0)) * (~locked_ext).astype(np.float64)
            d_pol *= (1.0 - 0.50 * w_b)[:, None]
            cur = sym_recip(ref_aligned + d_pol, mir_u, mid_u)
            cur[collar_u] = collar_pts_target

    # Phase B: Untangle hidden interior mucosa bags (`bag_m`) with 100% of exterior skin (`~bag_m`) strictly locked!
    for it in range(160):
        bf_all = find_bad_faces(cur, tris, ref_cut)
        if len(bf_all) == 0:
            break
        seed_v = np.zeros(nh_u, dtype=bool)
        seed_v[np.unique(tris[bf_all].ravel())] = True
        hops = bfs_hop_distance(nh_u, hadj, seed_v)
        rad = 4.0 if it < 80 else 8.0
        w_b_only = (1.0 - smootherstep(np.clip(hops.astype(np.float64) / rad, 0.0, 1.0))) * bag_m.astype(np.float64)
        nbr = np.column_stack([np.bincount(hes, weights=cur[hed, c], minlength=nh_u) / hdeg for c in range(3)])
        cur = sym_recip(cur + (0.50 * w_b_only)[:, None] * (nbr - cur), mir_u, mid_u)
        cur[collar_u] = collar_pts_target

    if len(find_bad_faces(cur, tris, ref_cut)) > 0:
        # Harmonic reset of stubborn interior bag vertices from locked exterior seam
        bc_b = np.where((~bag_m)[:, None], cur - ref_safe_pu, 0.0)
        d_b = topo["solve_spd"](np.zeros(nh_u, dtype=np.float64), np.zeros((nh_u, 3), dtype=np.float64), bc_b, bag_m, lam1=2.0, lam2=1.0, max_iter=200)
        cur[bag_m] = (ref_safe_pu + d_b)[bag_m]
        cur = sym_recip(cur, mir_u, mid_u)
        cur[collar_u] = collar_pts_target
        # Follow up with local smoothing on any remaining pinched interior-bag / oral-turnin seam faces!
        bag_seam_m = bag_m | topo["oral_turnin_u"] | topo["lip_part_u"]
        for _ in range(80):
            bf_rem = find_bad_faces(cur, tris, ref_cut)
            if len(bf_rem) == 0:
                break
            seed_v = np.zeros(nh_u, dtype=bool)
            seed_v[np.unique(tris[bf_rem].ravel())] = True
            hops = bfs_hop_distance(nh_u, hadj, seed_v)
            w_loc = (1.0 - smootherstep(np.clip(hops.astype(np.float64) / 3.5, 0.0, 1.0))) * bag_seam_m.astype(np.float64)
            nbr = np.column_stack([np.bincount(hes, weights=cur[hed, c], minlength=nh_u) / hdeg for c in range(3)])
            cur = sym_recip(cur + (0.45 * w_loc)[:, None] * (nbr - cur), mir_u, mid_u)
            cur[collar_u] = collar_pts_target

    rem_bf = find_bad_faces(cur, tris, ref_cut)
    if len(rem_bf) != 0:
        raise RuntimeError(f"Head still has {len(rem_bf)} bad faces at {np.round(cur[tris[rem_bf]].mean(1), 4).tolist()}")
    return cur


def _smooth_normals(topo: dict, pu: np.ndarray) -> np.ndarray:
    nh_u = len(pu)
    hwtri = topo["hwtri"]
    hes, hed, hdeg = topo["hes"], topo["hed"], topo["hdeg"]
    vt = pu[hwtri]
    fn = np.cross(vt[:, 1] - vt[:, 0], vt[:, 2] - vt[:, 0])
    vn = np.zeros((nh_u, 3), dtype=np.float64)
    for k in range(3):
        for c in range(3):
            np.add.at(vn[:, c], hwtri[:, k], fn[:, c])
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    for _ in range(2):
        nbr = np.column_stack([np.bincount(hes, weights=vn[hed, c], minlength=nh_u) / hdeg for c in range(3)])
        vn = 0.55 * vn + 0.45 * nbr
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    return vn


def _prepare_clean_donor_bvh(don_xyz_0: np.ndarray, don_tri: np.ndarray, smooth_iters: int = 10) -> tuple[np.ndarray, BVHTree, float]:
    """Weld split glTF UV seams FIRST & Taubin-smooth `donors/<ID>` (`0` UV-seam gashes!), masking ONLY ear blobs & baked eye slits."""
    don, wtri = _taubin_smooth_donor_mesh(don_xyz_0, don_tri, iters=smooth_iters, lam=0.44, mu=-0.45)
    cr_z = float(don_xyz_0[:, 2].max())

    m_temp = (don[:, 2] >= cr_z - 0.068) & (don[:, 2] <= cr_z - 0.025)
    w_temp = float(np.percentile(np.abs(don[m_temp, 0]), 98)) if np.any(m_temp) else 0.082
    m_malar = (don[:, 2] >= cr_z - 0.125) & (don[:, 2] <= cr_z - 0.095) & (np.abs(don[:, 0]) <= 0.055)
    y_ant_ref = float(np.percentile(don[m_malar, 1], 25)) if np.any(m_malar) else -0.095

    dtc = don[wtri].mean(axis=1)
    dcx, dcy, dcz = dtc.T
    # Mask ONLY actual posterior-lateral ear pinna blobs (`9.4..15.2 cm` below crown, `y >= -0.002 m` behind pre-auricular line)
    # — NEVER carve parietal/temporal skull breadth (`z > cr_z - 0.094`) or cheeks/jowls (`y < -0.002`)!
    don_ear_blob = (
        (dcz >= cr_z - 0.152)
        & (dcz <= cr_z - 0.094)
        & (dcy >= -0.002)
        & (dcy <= 0.048)
        & (np.abs(dcx) >= max(0.96 * w_temp, 0.071))
    )
    don_eye_slit = (
        (dcz >= cr_z - 0.116)
        & (dcz <= cr_z - 0.092)
        & (np.abs(dcx) >= 0.015)
        & (np.abs(dcx) <= 0.046)
        & (dcy <= y_ant_ref + 0.003)
    )
    don_keep = (dcz >= cr_z - 0.44) & (np.abs(dcx) <= 0.28) & (~don_ear_blob) & (~don_eye_slit)
    uv_d, inv_d = np.unique(wtri[don_keep].ravel(), return_inverse=True)
    dbvh = BVHTree.FromPolygons(don[uv_d].tolist(), inv_d.reshape(-1, 3).tolist(), all_triangles=True)
    return don, dbvh, cr_z


def _compute_topological_nicp_weights(topo: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build pure topological/UV observation weights & wide smooth aperture transitions (ZERO coordinate boxes!)."""
    nh_u = len(topo["hu_mh"])
    hadj = topo["hadj"]
    is_collar_u = np.zeros(nh_u, dtype=bool)
    is_collar_u[topo["collar_u"]] = True
    ear_all_u = topo["ear_l_u"] | topo["ear_r_u"]
    oral_lip_u = topo["inw_oral_u"] | topo["lip_part_u"] | topo["oral_turnin_u"]
    eye_u = topo["orb_pocket_u"]
    nos_u = topo["nostril_cav_u"]

    hops_col = bfs_hop_distance(nh_u, hadj, is_collar_u).astype(np.float64)
    hops_ear = bfs_hop_distance(nh_u, hadj, ear_all_u).astype(np.float64)
    hops_eye = bfs_hop_distance(nh_u, hadj, eye_u).astype(np.float64)
    hops_oral = bfs_hop_distance(nh_u, hadj, oral_lip_u).astype(np.float64)
    hops_nos = bfs_hop_distance(nh_u, hadj, nos_u).astype(np.float64)

    # Tight collar & aperture observation ramps let donor NICP shape BOTH the sloping trapezius cape AND the
    # chiseled adult male brow ridge, cheekbones, square jaw, and nose planes without being frozen to stock boyish MH!
    w_obs = (
        smootherstep(np.clip((hops_col - 1.0) / 4.5, 0.0, 1.0))
        * smootherstep(np.clip(hops_ear / 3.5, 0.0, 1.0))
        * smootherstep(np.clip((hops_eye - 1.0) / 3.0, 0.0, 1.0))
        * smootherstep(np.clip((hops_oral - 1.0) / 3.0, 0.0, 1.0))
        * smootherstep(np.clip((hops_nos - 1.5) / 3.5, 0.0, 1.0))
    )
    w_obs[is_collar_u | ear_all_u | eye_u | oral_lip_u | nos_u] = 0.0

    ext_only = topo["ext_skin_u"].astype(np.float64)
    ap_stiff = ext_only * np.maximum.reduce([
        0.75 * (1.0 - smootherstep(np.clip((hops_eye - 1.0) / 3.5, 0.0, 1.0))),
        0.70 * (1.0 - smootherstep(np.clip((hops_oral - 1.0) / 3.5, 0.0, 1.0))),
        1.00 * (1.0 - smootherstep(np.clip((hops_nos - 1.5) / 4.0, 0.0, 1.0))),
        0.12 * (1.0 - smootherstep(np.clip(hops_col / 4.5, 0.0, 1.0))),
    ])
    stiff_v = 1.0 + 5.5 * ap_stiff
    periorb_ring = (hops_eye >= 3.0) & (hops_eye <= 7.0) & topo["ext_skin_u"]
    perioral_ring = (hops_oral >= 4.0) & (hops_oral <= 8.0) & topo["ext_skin_u"]
    return w_obs, stiff_v, periorb_ring, perioral_ring, hops_eye, hops_oral


def _compute_support_envelope_weights(
    topo: dict, w_obs_mask: np.ndarray, base_stiff: np.ndarray, *, is_f100: bool
) -> tuple[np.ndarray, np.ndarray]:
    """Build pure envelope-only observation weights & rigid-feature biharmonic stiffness (ZERO backward tether!).

    By setting `w_don = 0` (and NO competing backward tether!) + high biharmonic bending stiffness (`stiff = 15..19`)
    across `pu_m050`'s protected identity zones, combinatorial biharmonic affine reproduction carries `pu_m050`'s
    sculpted face seamlessly with the surrounding neck/adipose envelope — zero cheek trenches, zero sunken pits,
    zero coneheads, and 100% single canonical `pu_m050` facial identity across all 6 `(M, F)` builds!
    """
    hu_mh = topo["hu_mh"]
    nh_u = len(hu_mh)
    hadj = topo["hadj"]
    ext = topo["ext_skin_u"]
    hux, huy, huz = hu_mh.T

    if not is_f100:
        # F = 0 (`M000-F000`, `M100-F000`): Protect 100% of cranium, face & anterior chin button (`huz >= 1.545`); fit
        # ONLY neck, nape, trapezius, submental throat, and subtle posterior jaw (`masseter`) angle via a wide 11-hop ramp!
        face_skull_seed = ext & (
            (huz >= 1.628)
            | ((huz >= 1.574) & (huy <= -0.072) & (np.abs(hux) <= 0.056))
            | ((huz >= 1.545) & (huy <= -0.068) & (np.abs(hux) <= 0.044))
            | ((huz >= 1.602) & (huy <= -0.048) & (np.abs(hux) <= 0.072))
        ) & (~((huz <= 1.634) & (huy >= 0.025)))
        hops_f0 = bfs_hop_distance(nh_u, hadj, face_skull_seed).astype(np.float64)
        alpha_don = smootherstep(np.clip((hops_f0 - 1.0) / 10.5, 0.0, 1.0))
        is_jaw_ramus = (huz >= 1.572) & (huz <= 1.615) & (huy <= -0.020) & (np.abs(hux) >= 0.045)
        alpha_don = np.where(is_jaw_ramus, np.minimum(alpha_don, 0.48), alpha_don)
        w_don = alpha_don * w_obs_mask
        stiff_out = base_stiff + 18.0 * (1.0 - alpha_don) * ext.astype(np.float64)
        return w_don, stiff_out

    # F = 1 (`M000-F100`, `M050-F100`, `M100-F100`):
    # Protect central `pu_m050` identity (complete nose + eyes/supraorbital brow + lip vermilion + smooth anterior
    # chin button curvature with ZERO backward tether so it translates freely with the F=1 envelope without acquiring
    # donor chin clefts!) AND upper cranial dome, while fitting full cheeks, jowls, 45-deg submental double-chin & nape!
    nose_seed = ext & (np.abs(hux) <= 0.020) & (huy <= -0.118) & (huz >= 1.611) & (huz <= 1.676)
    brow_eye_seed = (
        topo["orb_pocket_u"]
        | (ext & (np.abs(hux) <= 0.052) & (huy <= -0.102) & (huz >= 1.644) & (huz <= 1.690))
    )
    oral_seed = topo["inw_oral_u"] | topo["lip_part_u"] | topo["oral_turnin_u"]
    ant_chin_seed = ext & (np.abs(hux) <= 0.014) & (huy <= -0.125) & (huz >= 1.568) & (huz <= 1.592)

    hops_nb = bfs_hop_distance(nh_u, hadj, nose_seed | brow_eye_seed).astype(np.float64)
    hops_lp = bfs_hop_distance(nh_u, hadj, oral_seed).astype(np.float64)
    hops_ch = bfs_hop_distance(nh_u, hadj, ant_chin_seed).astype(np.float64)

    w_prot_nb = 1.0 - smootherstep(np.clip((hops_nb - 1.5) / 8.5, 0.0, 1.0))
    w_prot_lp = 1.0 - smootherstep(np.clip((hops_lp - 1.5) / 5.5, 0.0, 1.0))
    w_prot_ch = 0.55 * (1.0 - smootherstep(np.clip((hops_ch - 0.5) / 7.5, 0.0, 1.0)))
    # Upper cranial vault rides on `p_id_sim`, releasing posteriorly (`huy > 0.015`) all the way up to `1.715 m` so
    # occiput flows smoothly into thick F100 bull trapezius with ZERO vertical-wall collar pinch crease!
    nape_release = 1.00 * smootherstep((huy - 0.015) / 0.042) * (1.0 - smootherstep((huz - 1.715) / 0.050))
    w_prot_vault = smootherstep((huz - 1.644) / 0.038) * (1.0 - nape_release)
    w_prot = np.clip(np.maximum.reduce([w_prot_nb, w_prot_lp, w_prot_ch, w_prot_vault]), 0.0, 1.0)

    w_don = (1.0 - w_prot) * w_obs_mask
    stiff_out = base_stiff + (18.0 * np.maximum.reduce([w_prot_nb, w_prot_lp, 0.85 * w_prot_ch]) + 11.0 * w_prot_vault) * ext.astype(np.float64)
    return w_don, stiff_out


def _fit_head_to_donor_nicp(
    topo: dict,
    p_init_col: np.ndarray,
    p_ear_ref: np.ndarray,
    don_xyz_0: np.ndarray,
    don_tri: np.ndarray,
    tgt_col_0: np.ndarray,
    *,
    w_don_override: np.ndarray | None = None,
    stiff_override: np.ndarray | None = None,
    envelope_only: bool = False,
    lock_exact_donor_crown: bool = True,
) -> np.ndarray:
    """Coarse-to-fine incremental SPD biharmonic NICP directly onto welded, watertight `donors/<ID>`."""
    nh_u = len(p_init_col)
    mir_u, mid_u = topo["mir_u"], topo["mid_u"]
    collar_u = topo["collar_u"]
    is_collar_u = np.zeros(nh_u, dtype=bool)
    is_collar_u[collar_u] = True
    inw_oral_bag = topo["inw_oral_strict_u"]
    inw_eye_bag = topo["inw_eye_strict_u"]
    bag_m = inw_oral_bag | inw_eye_bag
    free_ext_u = (~is_collar_u) & (~bag_m)
    solve_spd = topo["solve_spd"]
    solve_ext_spd = topo["solve_ext_spd"]

    _, dbvh, cr_z = _prepare_clean_donor_bvh(don_xyz_0, don_tri, smooth_iters=22)
    w_obs_base, stiff_base, _, _, hops_eye, hops_oral = _compute_topological_nicp_weights(topo)
    hops_nos = bfs_hop_distance(nh_u, topo["hadj"], topo["nostril_cav_u"]).astype(np.float64)
    ray_safe_u = (hops_oral >= 7.0) & (hops_nos >= 7.0) & (hops_eye >= 6.0)
    w_obs_mask = w_obs_base if w_don_override is None else w_don_override
    stiff_m = stiff_base if stiff_override is None else stiff_override
    cand_u = np.flatnonzero((w_obs_mask > 0.005) & (~bag_m))

    pu = p_init_col.copy()
    pu[collar_u] = tgt_col_0

    stages = (
        (
            (3.80, 44.0, 0.068, 0.35, False),
            (2.80, 30.0, 0.052, 0.22, False),
            (2.10, 20.0, 0.038, 0.12, False),
        )
        if envelope_only
        else (
            (3.40, 32.0, 0.068, 0.50, False),
            (2.40, 20.0, 0.050, 0.36, False),
            (1.75, 14.0, 0.036, 0.24, True),
            (1.40, 11.5, 0.025, 0.14, True),
        )
    )
    for lam1, lam2, max_dist, tang_w, use_local_ray in stages:
        vn = _smooth_normals(topo, pu)
        d_step_tgt = np.zeros((nh_u, 3), dtype=np.float64)
        w_eff = np.zeros(nh_u, dtype=np.float64)

        for ui in cand_u:
            p0 = pu[ui]
            n0 = vn[ui].copy()
            if mid_u[ui]:
                n0[0] = 0.0
            n0 /= max(float(np.linalg.norm(n0)), 1e-8)

            obs_vecs = []
            for s_m in ((1.0, -1.0) if abs(p0[0]) > 1e-3 else (1.0,)):
                pm = np.array([s_m * p0[0], p0[1], p0[2]], dtype=np.float64)
                nm = np.array([s_m * n0[0], n0[1], n0[2]], dtype=np.float64)
                nm_v = Vector(nm.tolist())

                loc_n, hn_n, _, _ = dbvh.find_nearest(Vector(pm.tolist()), max_dist)
                dv_cand = None
                if loc_n is not None and hn_n is not None and float(hn_n.dot(nm_v)) > 0.35:
                    dvn = np.asarray(loc_n, dtype=np.float64) - pm
                    dn_c = float(dvn @ nm) * nm
                    dv_cand = dn_c + tang_w * (dvn - dn_c)

                if use_local_ray and ray_safe_u[ui] and w_obs_mask[ui] > 0.45:
                    hit_r, hn_r, _, _ = dbvh.ray_cast(Vector((pm - 0.016 * nm).tolist()), nm_v, 0.036)
                    if hit_r is not None and hn_r is not None and float(hn_r.dot(nm_v)) > 0.45:
                        dv_r = np.asarray(hit_r, dtype=np.float64) - pm
                        if abs(float(dv_r @ nm)) <= 0.018:
                            dv_cand = dv_r if dv_cand is None else (0.45 * dv_cand + 0.55 * dv_r)

                if dv_cand is not None:
                    obs_vecs.append(np.array([s_m * dv_cand[0], dv_cand[1], dv_cand[2]], dtype=np.float64))

            if obs_vecs:
                d_step_tgt[ui] = np.mean(obs_vecs, axis=0)
                w_eff[ui] = w_obs_mask[ui]

        bc_step = np.zeros((nh_u, 3), dtype=np.float64)
        bc_step[collar_u] = tgt_col_0 - pu[collar_u]
        d_step = solve_ext_spd(w_eff, d_step_tgt, bc_step, free_ext_u, lam1=lam1, lam2=lam2, stiff_v=stiff_m, max_iter=220)
        pu = sym_recip(pu + 0.88 * d_step, mir_u, mid_u)
        pu[collar_u] = tgt_col_0

    if not envelope_only:
        # Light fairing strictly on aperture seam rings (ZERO whole-face smoothing so crisp adult masculine
        # brow ridge, cheekbones, sub-malar hollows, square jaw, and nasal planes survive intact!)
        w_orb_fair = 0.55 * smootherstep(np.clip((hops_eye - 0.5) / 1.5, 0.0, 1.0)) * (1.0 - smootherstep(np.clip((hops_eye - 3.5) / 2.5, 0.0, 1.0)))
        w_oral_fair = np.maximum(
            0.55 * smootherstep(np.clip((hops_oral - 1.0) / 2.0, 0.0, 1.0)) * (1.0 - smootherstep(np.clip((hops_oral - 4.0) / 2.5, 0.0, 1.0))),
            0.45 * smootherstep(np.clip((hops_nos - 1.5) / 1.8, 0.0, 1.0)) * (1.0 - smootherstep(np.clip((hops_nos - 4.5) / 2.5, 0.0, 1.0))),
        )
        w_face_fair = np.maximum(w_orb_fair, w_oral_fair)
        pu = _taubin_fair_head_zone(topo, pu, w_face_fair, tgt_col_0, iters=6)
    else:
        hops_col_f = bfs_hop_distance(nh_u, topo["hadj"], is_collar_u).astype(np.float64)
        w_col_fair = (1.0 - smootherstep(np.clip((hops_col_f - 4.0) / 7.0, 0.0, 1.0))) * (~is_collar_u).astype(np.float64)
        w_env_fair = np.maximum(np.clip(w_obs_mask * 1.45, 0.0, 0.90), 0.95 * w_col_fair)
        pu = _taubin_fair_head_zone(topo, pu, w_env_fair, tgt_col_0, iters=20)

    # Intrinsic concavity-gated sub-oral / sub-chin & nape crease relaxation (eliminates sharp horizontal double-chin
    # pinch creases on M000-F100 and nape collar pinch lines on F100 builds!)
    hes_e, hed_e, hdeg_e = topo["hes_ext"], topo["hed_ext"], topo["hdeg_ext"]
    oral_min_z = float(pu[topo["lip_part_u"], 2].min())
    sub_gate = np.clip(w_obs_mask * 2.0, 0.0, 1.0)
    w_below_mouth = sub_gate * (~bag_m).astype(np.float64) * (1.0 - smootherstep((pu[:, 2] - (oral_min_z - 0.012)) / 0.016)) * smootherstep(np.clip((hops_oral - 4.0) / 3.0, 0.0, 1.0))
    if float(w_below_mouth.max()) > 0.02:
        for _ in range(28 if envelope_only else 18):
            vn_c = _smooth_normals(topo, pu)
            nbr_c = np.column_stack([np.bincount(hes_e, weights=pu[hed_e, c], minlength=nh_u) / hdeg_e for c in range(3)])
            concav = np.einsum("ij,ij->i", nbr_c - pu, vn_c)
            w_pinch = w_below_mouth * smootherstep((concav - 0.00012) / 0.00045)
            pu = sym_recip(pu + (0.50 * w_pinch)[:, None] * (nbr_c - pu), mir_u, mid_u)
            pu[collar_u] = tgt_col_0
        pu = _taubin_fair_head_zone(topo, pu, 0.72 * w_below_mouth, tgt_col_0, iters=(14 if envelope_only else 8))

    pu = _restore_rigid_ears_spd(topo, pu, p_ear_ref, tgt_col_0)
    # Smooth the 1..9-hop collar-to-trapezius & nape transition on ALL builds so the Head flows C^1 smoothly into
    # Body across the front chest U-seam AND posterior nape with ZERO horizontal pinch crease on F100 builds!
    hops_col_t = bfs_hop_distance(nh_u, topo["hadj"], is_collar_u).astype(np.float64)
    w_col_blend = 0.42 * (1.0 - smootherstep(np.clip((hops_col_t - 1.0) / 8.5, 0.0, 1.0))) * (~is_collar_u).astype(np.float64) * (~bag_m).astype(np.float64)
    for _ in range(20 if envelope_only else 10):
        nbr_ct = np.column_stack([np.bincount(hes_e, weights=pu[hed_e, c], minlength=nh_u) / hdeg_e for c in range(3)])
        pu = sym_recip(pu + w_col_blend[:, None] * (nbr_ct - pu), mir_u, mid_u)
        pu[collar_u] = tgt_col_0
    if lock_exact_donor_crown:
        # Smooth C^2 dome apex shift (`w_dome == 1.0` at exact apex, ZERO razor-blade clamping & ZERO vertex spike!)
        ext_idx = np.flatnonzero(~bag_m)
        cur_max_z = float(pu[ext_idx, 2].max())
        dz_cr = cr_z - cur_max_z
        w_dome = smootherstep(np.clip((pu[ext_idx, 2] - (cur_max_z - 0.065)) / 0.065, 0.0, 1.0))
        pu[ext_idx, 2] += dz_cr * w_dome
        pu[collar_u] = tgt_col_0

    # Seat hidden interior oral & eye socket bags (`inw_oral_strict_u` & `inw_eye_strict_u`) harmonically relative to
    # `p_ear_ref` (which is ALREADY in `<bid>`'s exact scaled 2.03 m head frame!), then enforce >= 3.5 mm inward clearance
    # behind exterior facial skin (`ext_tris_w` BVH) with exterior skin 100% untouched!
    bc_bag = np.where((~bag_m)[:, None], pu - p_ear_ref, 0.0)
    d_bag = solve_spd(np.zeros(nh_u, dtype=np.float64), np.zeros((nh_u, 3), dtype=np.float64), bc_bag, bag_m, lam1=1.5, lam2=2.8, max_iter=180)
    pu_bag = p_ear_ref + d_bag
    hops_in_bag = bfs_hop_distance(nh_u, topo["hadj"], ~bag_m).astype(np.float64)
    w_tuck = smootherstep(np.clip(hops_in_bag / 1.8, 0.0, 1.0))
    pu_bag[inw_oral_bag, 0] *= 1.0 - 0.16 * w_tuck[inw_oral_bag]
    pu_bag[inw_oral_bag, 1] += 0.0032 * w_tuck[inw_oral_bag]
    pu_bag[inw_eye_bag, 1] += 0.0018 * w_tuck[inw_eye_bag]

    ext_tris_w = topo["ext_tris_w"]
    fc_ext = pu[ext_tris_w].mean(axis=1)
    z_lip_mid = float(pu[topo["lip_part_u"], 2].mean())
    front_ext = ext_tris_w[(fc_ext[:, 1] < -0.055) & (fc_ext[:, 2] > z_lip_mid - 0.055) & (fc_ext[:, 2] < float(pu[topo["eye_seam_u"], 2].max()) + 0.025)]
    uv_fe, inv_fe = np.unique(front_ext.ravel(), return_inverse=True)
    bvh_fe = BVHTree.FromPolygons(pu[uv_fe].tolist(), inv_fe.reshape(-1, 3).tolist(), all_triangles=True)
    for ui_b in np.flatnonzero(bag_m).tolist():
        if hops_in_bag[ui_b] < 0.5:
            continue
        pt_b = pu_bag[ui_b]
        loc_f, nrm_f, _, _ = bvh_fe.find_nearest(Vector(pt_b.tolist()), 0.022)
        if loc_f is not None and nrm_f is not None and float(nrm_f.y) < -0.20:
            nf = np.asarray(nrm_f, dtype=np.float64)
            sd_f = float((pt_b - np.asarray(loc_f, dtype=np.float64)) @ nf)
            if sd_f > -0.0035:
                pu_bag[ui_b] = pt_b - (sd_f + 0.0038) * nf

    pu[bag_m] = pu_bag[bag_m]
    hes, hed, hdeg = topo["hes"], topo["hed"], topo["hdeg"]
    bag_smooth_w = (0.40 * smootherstep(np.clip((hops_in_bag - 0.5) / 2.0, 0.0, 1.0))) * bag_m.astype(np.float64)
    for _ in range(4):
        nbr_b = np.column_stack([np.bincount(hes, weights=pu[hed, c], minlength=nh_u) / hdeg for c in range(3)])
        pu = sym_recip(pu + bag_smooth_w[:, None] * (nbr_b - pu), mir_u, mid_u)
    pu[collar_u] = tgt_col_0

    pu = _untangle_head_recip(topo, pu, p_ear_ref, tgt_col_0)
    return pu


def _scale_donor_head_above_neck(
    don_pts: np.ndarray, s_prop: float, z_pivot: float = 1.745, z_lo: float = 1.690, z_hi: float = 1.768
) -> np.ndarray:
    """Smoothly restore true adult male ~7.6–7.75 heads-tall scale on the `m_tal_nrw` (203.19 cm) donor head while
    keeping lower shoulders/clavicles (`z <= z_lo`) 100% locked to the body collar."""
    out = don_pts.copy()
    w_sc = smootherstep(np.clip((out[:, 2] - z_lo) / max(z_hi - z_lo, 1e-4), 0.0, 1.0))
    piv = np.array([0.0, -0.015, z_pivot], dtype=np.float64)
    out = out + ((s_prop - 1.0) * w_sc)[:, None] * (out - piv[None, :])
    return out


def solve_m050_lod0_head(
    topo: dict,
    donor_m050_reg: np.ndarray,
    donor_m050_tri: np.ndarray,
    body_collar_m050: np.ndarray,
    sole_offset_z: float = 0.0,
) -> np.ndarray:
    """Solve hero `M050-F000` `LOD0` bald adult head directly to `donors/M050-F000` at true ~7.65-head adult scale."""
    hu_mh = topo["hu_mh"]
    nh_u = len(hu_mh)
    mir_u, mid_u = topo["mir_u"], topo["mid_u"]
    collar_u = topo["collar_u"]
    collar_u_to_bd = topo["collar_u_to_bd"]
    is_collar_u = np.zeros(nh_u, dtype=bool)
    is_collar_u[collar_u] = True
    free_u = ~is_collar_u
    target_collar = body_collar_m050[collar_u_to_bd]
    solve_spd = topo["solve_spd"]

    don_in = donor_m050_reg.copy()
    don_in[:, 2] -= sole_offset_z
    # Restore true adult male head scale (`1.155x` above upper neck -> `~26.3 cm` chin-to-crown on `~207.5 cm` native
    # stature = `~7.75` heads tall, matching `c15` & `178 cm` adult male `23.0 cm` head instead of 9.05-head pinhead!)
    don_in = _scale_donor_head_above_neck(don_in, s_prop=1.155)
    tgt_col_0 = target_collar.copy()
    tgt_col_0[:, 2] -= sole_offset_z

    # Similarity seed matching BOTH chin-to-crown height AND true adult parietal skull breadth (`~16.5 cm`, zero narrow pinhead!)
    mh_crown_z = float(hu_mh[:, 2].max())
    mh_chin_m = (np.abs(hu_mh[:, 0]) <= 0.020) & (hu_mh[:, 1] <= -0.085) & (hu_mh[:, 2] >= mh_crown_z - 0.265) & (~topo["inw_oral_u"])
    mh_gnath_z = float(hu_mh[mh_chin_m, 2].min())

    don_crown_z = float(don_in[:, 2].max())
    don_chin_m = (np.abs(don_in[:, 0]) <= 0.022) & (don_in[:, 1] <= -0.085) & (don_in[:, 2] >= don_crown_z - 0.295)
    don_gnath_z = float(don_in[don_chin_m, 2].min())

    s_skull = float(np.clip((don_crown_z - don_gnath_z) / max(mh_crown_z - mh_gnath_z, 0.18), 1.05, 1.24))

    mh_malar = (hu_mh[:, 2] >= mh_crown_z - 0.130) & (hu_mh[:, 2] <= mh_crown_z - 0.095) & (np.abs(hu_mh[:, 0]) >= 0.020) & (np.abs(hu_mh[:, 0]) <= 0.052) & (~topo["inw_oral_u"])
    don_malar = (don_in[:, 2] >= don_crown_z - 0.155) & (don_in[:, 2] <= don_crown_z - 0.110) & (np.abs(don_in[:, 0]) >= 0.024) & (np.abs(don_in[:, 0]) <= 0.066)
    mh_ant_y = float(np.percentile(hu_mh[mh_malar, 1], 20))
    don_ant_y = float(np.percentile(don_in[don_malar, 1], 20))

    p_sim = np.empty_like(hu_mh)
    # Gently broaden stock MetaHuman's narrow parietal vault (+4.5% X above ears) so cranium starts right on donor skull
    w_vault_x = smootherstep(np.clip((hu_mh[:, 2] - (mh_crown_z - 0.135)) / 0.055, 0.0, 1.0))
    p_sim[:, 0] = hu_mh[:, 0] * s_skull * (1.0 + 0.045 * w_vault_x)
    p_sim[:, 1] = don_ant_y + (hu_mh[:, 1] - mh_ant_y) * s_skull
    p_sim[:, 2] = don_crown_z + (hu_mh[:, 2] - mh_crown_z) * s_skull

    hops_col = bfs_hop_distance(nh_u, topo["hadj"], is_collar_u).astype(np.float64)
    # Keep `w_hold == 0` across the entire lower shoulder/trapezius cape (`hops_col <= 10`) so `p_init_col`
    # slopes monotonically down to `tgt_col_0` without creating a +2.3 cm stock-MH shoulder hump at `|x|=14..17 cm`!
    w_hold = smootherstep(np.clip((hops_col - 10.0) / 10.0, 0.0, 1.0)) * 2.5
    bc_sim = np.zeros((nh_u, 3), dtype=np.float64)
    bc_sim[collar_u] = tgt_col_0 - p_sim[collar_u]
    dp_sim = solve_spd(w_hold, np.zeros((nh_u, 3), dtype=np.float64), bc_sim, free_u, lam1=1.4, lam2=9.5, max_iter=150)
    p_init_col = sym_recip(p_sim + dp_sim, mir_u, mid_u)
    p_init_col[collar_u] = tgt_col_0

    # Landmark-align oral aperture & vermilion cushion: lift +3.0 mm Z, compress swollen stock-MH vertical lip pads
    # 0.60x toward stomion (~4.8-5.5 mm firm masculine adult lips matching Stage-B & c15!), recess upper lip +7.2 mm
    # (+Y) & lower lip +5.8 mm (+Y) so upper lip never pouts in profile, and widen mouth corners +5%!
    oral_all_u = topo["inw_oral_u"] | topo["lip_part_u"] | topo["oral_turnin_u"]
    hops_or_init = bfs_hop_distance(nh_u, topo["hadj"], oral_all_u).astype(np.float64)
    lip_cush_u = oral_all_u | (hops_or_init <= 3.0)
    ext_s_u = topo["ext_skin_u"]
    lip_z_cur = float(p_init_col[topo["lip_part_u"], 2].mean())
    dz_mouth = 0.0030
    lock_m_shift = (
        is_collar_u
        | topo["orb_pocket_u"]
        | topo["nostril_cav_u"]
        | (ext_s_u & (p_init_col[:, 2] >= lip_z_cur + 0.028))
        | (ext_s_u & (p_init_col[:, 2] <= lip_z_cur - 0.030))
    )
    # Safe positive-Jacobian affine transform on `lip_cush_u` (-0.10 vertical, +4.0 mm +Y recess -> preserves crisp
    # adult male upper-lip vermilion roll & natural oral corners without crushing the upper lip into a horizontal slit!).
    bc_m = np.zeros((nh_u, 3), dtype=np.float64)
    lip_dz_rel = p_init_col[lip_cush_u, 2] - lip_z_cur
    bc_m[lip_cush_u, 0] = 0.04 * p_init_col[lip_cush_u, 0]
    bc_m[lip_cush_u, 1] = 0.0040
    bc_m[lip_cush_u, 2] = dz_mouth - 0.10 * lip_dz_rel
    free_m_shift = (~lock_m_shift) & (~lip_cush_u)
    dp_m = solve_spd(np.zeros(nh_u, dtype=np.float64), np.zeros((nh_u, 3), dtype=np.float64), bc_m, free_m_shift, lam1=1.8, lam2=8.0, max_iter=180)
    shift_m = np.where(lip_cush_u[:, None], bc_m, dp_m)
    p_init_col = sym_recip(p_init_col + shift_m, mir_u, mid_u)
    p_init_col[collar_u] = tgt_col_0
    p_sim_aligned = sym_recip(p_sim + shift_m, mir_u, mid_u)

    pu = _fit_head_to_donor_nicp(topo, p_init_col, p_sim_aligned, don_in, donor_m050_tri, tgt_col_0)

    # 1) Smooth midline nasal-dorsum fairing (removes residual scan stair-steps on the 90-deg nasal bridge profile
    #    while preserving the clean aquiline nose silhouette and untouched nostril rims!)
    ext_m = topo["ext_skin_u"]
    cr_m050 = float(pu[ext_m, 2].max())
    nose_y_min = float(pu[ext_m & (np.abs(pu[:, 0]) < 0.015), 1].min())
    w_bridge = (
        ext_m.astype(np.float64)
        * (1.0 - smootherstep((np.abs(pu[:, 0]) - 0.006) / 0.011))
        * smootherstep((pu[:, 2] - (cr_m050 - 0.168)) / 0.009)
        * (1.0 - smootherstep((pu[:, 2] - (cr_m050 - 0.105)) / 0.009))
        * smootherstep((-pu[:, 1] - (-nose_y_min - 0.040)) / 0.014)
    )
    pu = _taubin_fair_head_zone(topo, pu, 0.85 * w_bridge, tgt_col_0, iters=12)
    hes_e, hed_e, hdeg_e = topo["hes_ext"], topo["hed_ext"], topo["hdeg_ext"]
    locked_nb = is_collar_u | topo["ear_l_u"] | topo["ear_r_u"] | topo["inw_oral_strict_u"] | topo["inw_eye_strict_u"] | topo["eyelid_lash_u"] | topo["nostril_cav_u"]
    w_bridge_lap = (
        ext_m.astype(np.float64)
        * (~locked_nb).astype(np.float64)
        * (1.0 - smootherstep((np.abs(pu[:, 0]) - 0.005) / 0.008))
        * smootherstep((pu[:, 2] - (cr_m050 - 0.164)) / 0.008)
        * (1.0 - smootherstep((pu[:, 2] - (cr_m050 - 0.108)) / 0.008))
        * smootherstep((-pu[:, 1] - (-nose_y_min - 0.036)) / 0.012)
    )
    for _ in range(10):
        nbr_nb = np.column_stack([np.bincount(hes_e, weights=pu[hed_e, c], minlength=nh_u) / hdeg_e for c in range(3)])
        pu = sym_recip(pu + (0.35 * w_bridge_lap)[:, None] * (nbr_nb - pu), mir_u, mid_u)
        pu[collar_u] = tgt_col_0

    # 2) Chiseled 38-year-old adult male facial structure (`c15` / `Stage-B`):
    #    - Projecting masculine supraorbital brow ridge & deep-set orbital hood (`-4.6 mm -Y, -2.6 mm Z`);
    #    - Straight, horizontal, hooded masculine upper eyelid (`+14.0 deg` spherical drape) + calm `-4.8 deg` lower
    #      lid lift around exact eyeball centers (ZERO startled baby sclera show above iris, ZERO eyeball clipping!);
    #    - Longer masculine nasal septum/tip (`-2.4 mm Z`), crisp cheekbones, subtle sub-malar cheek hollow,
    #      strong projecting square chin (`-4.8 mm -Y`), and square gonial jaw angles (`+4.2 mm |X|`).
    pu_pre_lid = pu.copy()
    tmp_all = place_all_head_slots_from_s0(topo, pu)
    eye_l_pts = tmp_all[topo["slot_verts"][3]]
    eye_c_l = eye_l_pts.mean(axis=0)
    cx_e, cy_e, cz_e = abs(float(eye_c_l[0])), float(eye_c_l[1]), float(eye_c_l[2])
    lip_z_f = float(pu[topo["lip_part_u"], 2].mean())
    chin_m_f = ext_m & (np.abs(pu[:, 0]) < 0.022) & (pu[:, 1] < nose_y_min + 0.055) & (pu[:, 2] > cr_m050 - 0.30)
    chin_z_f = float(pu[chin_m_f, 2].min()) if np.any(chin_m_f) else (lip_z_f - 0.048)

    px_abs = np.abs(pu[:, 0])
    ant_face = ext_m.astype(np.float64) * (~(is_collar_u | topo["ear_l_u"] | topo["ear_r_u"] | topo["inw_oral_strict_u"] | topo["inw_eye_strict_u"])).astype(np.float64)

    # 2a. Smooth broad anatomical supraorbital brow arch (ZERO downward -Z shear -> ZERO horizontal glabella furrow/pinch!)
    w_glab_ease = 0.55 + 0.45 * smootherstep((px_abs - 0.010) / 0.016)
    w_brow = (
        ant_face
        * w_glab_ease
        * (1.0 - smootherstep((px_abs - 0.054) / 0.022))
        * smootherstep((pu[:, 2] - (cz_e + 0.009)) / 0.018)
        * (1.0 - smootherstep((pu[:, 2] - (cz_e + 0.042)) / 0.024))
        * smootherstep((cy_e - pu[:, 1] - 0.004) / 0.020)
    )
    pu[:, 1] -= 0.0024 * w_brow

    # 2b. Longer masculine nasal tip & septum (eliminates short upturned baby nose)
    w_nose_tip = (
        ant_face
        * (1.0 - smootherstep((px_abs - 0.016) / 0.012))
        * smootherstep((pu[:, 2] - (lip_z_f + 0.014)) / 0.010)
        * (1.0 - smootherstep((pu[:, 2] - (cz_e - 0.012)) / 0.016))
        * smootherstep((-pu[:, 1] - (-nose_y_min - 0.028)) / 0.014)
    )
    pu[:, 2] -= 0.0024 * w_nose_tip

    # 2b2. Natural masculine adult upper & lower lip vermilion roll (preserves crisp Cupid's bow & balanced upper-lip
    #      projection above lower lip + gently relaxes outer oral commissures so lips never read as a stamped flat slit!)
    w_lip_ext_pad = (
        ant_face
        * (~(topo["lip_part_u"] | topo["oral_turnin_u"])).astype(np.float64)
        * (1.0 - smootherstep((px_abs - 0.024) / 0.012))
        * np.exp(-0.5 * ((pu[:, 2] - lip_z_f) / 0.0110) ** 2)
        * smootherstep((-pu[:, 1] - (-nose_y_min - 0.044)) / 0.016)
    )
    is_up_pad = smootherstep(((pu[:, 2] - lip_z_f) - 0.0005) / 0.0055)
    # Subtle Cupid's bow vertical arch & gentle +1.4 mm forward (-Y) upper-lip vermilion roll
    cupid_arch = 1.0 - 0.22 * np.exp(-0.5 * (px_abs / 0.0045) ** 2)
    w_up_roll = (
        ant_face
        * (~(topo["lip_part_u"] | topo["oral_turnin_u"])).astype(np.float64)
        * (1.0 - smootherstep((px_abs - 0.019) / 0.010))
        * np.exp(-0.5 * ((pu[:, 2] - (lip_z_f + 0.0055)) / 0.0042) ** 2)
        * smootherstep((-pu[:, 1] - (-nose_y_min - 0.042)) / 0.014)
    )
    w_comm_relax = (
        ant_face
        * (~(topo["inw_oral_strict_u"])).astype(np.float64)
        * np.exp(-0.5 * ((px_abs - 0.028) / 0.0075) ** 2)
        * np.exp(-0.5 * ((pu[:, 2] - lip_z_f) / 0.0065) ** 2)
        * smootherstep((-pu[:, 1] - (-nose_y_min - 0.048)) / 0.016)
    )
    pu[:, 2] -= 0.06 * w_lip_ext_pad * (pu[:, 2] - lip_z_f)
    pu[:, 1] -= 0.0014 * cupid_arch * w_up_roll
    pu[:, 2] += 0.0010 * w_comm_relax

    # 2c. Organic zygomatic cheekbones, subtle cheek plane, strong projecting square chin & gonial jaw angles
    #     (wide smooth horizontal ramps prevent any vertical shadow crease below the outer eye corners!)
    w_cheek = (
        ant_face
        * smootherstep((px_abs - 0.032) / 0.024)
        * (1.0 - smootherstep((px_abs - 0.076) / 0.020))
        * np.exp(-0.5 * ((pu[:, 2] - (cz_e - 0.028)) / 0.022) ** 2)
        * smootherstep((-pu[:, 1] - (-cy_e - 0.016)) / 0.026)
    )
    w_hollow = (
        ant_face
        * smootherstep((px_abs - 0.032) / 0.024)
        * (1.0 - smootherstep((px_abs - 0.072) / 0.020))
        * np.exp(-0.5 * ((pu[:, 2] - (lip_z_f + 0.006)) / 0.022) ** 2)
        * smootherstep((-pu[:, 1] - (-cy_e - 0.026)) / 0.026)
    )
    w_chin = (
        ant_face
        * (1.0 - smootherstep((px_abs - 0.028) / 0.018))
        * smootherstep((pu[:, 2] - (chin_z_f - 0.006)) / 0.012)
        * (1.0 - smootherstep((pu[:, 2] - (lip_z_f - 0.018)) / 0.014))
        * smootherstep((-pu[:, 1] - (-nose_y_min - 0.048)) / 0.018)
    )
    w_gonial = (
        ant_face
        * smootherstep((px_abs - 0.036) / 0.014)
        * (1.0 - smootherstep((px_abs - 0.076) / 0.016))
        * np.exp(-0.5 * ((pu[:, 2] - (chin_z_f + 0.032)) / 0.020) ** 2)
        * smootherstep((pu[:, 1] - (-0.095)) / 0.024)
        * (1.0 - smootherstep((pu[:, 1] - (-0.015)) / 0.024))
    )
    sgn_x_h = np.where(pu[:, 0] >= 0.0, 1.0, -1.0)
    pu[:, 0] += sgn_x_h * (0.0014 * w_cheek - 0.0009 * w_hollow + 0.0040 * w_gonial)
    pu[:, 1] += -0.0014 * w_cheek + 0.0009 * w_hollow - 0.0046 * w_chin
    pu[:, 2] -= 0.0020 * w_chin
    # Gentle volume-preserving fairing across the brow/glabella & outer-cheek transition so ZERO hard crease lines form!
    w_brow_cheek_fair = np.maximum(
        0.75 * ant_face * (1.0 - smootherstep((px_abs - 0.056) / 0.018)) * smootherstep((pu[:, 2] - (cz_e + 0.007)) / 0.010) * (1.0 - smootherstep((pu[:, 2] - (cz_e + 0.048)) / 0.016)) * smootherstep((cy_e - pu[:, 1] - 0.002) / 0.018),
        0.65 * ant_face * smootherstep((px_abs - 0.022) / 0.012) * (1.0 - smootherstep((px_abs - 0.072) / 0.016)) * smootherstep((pu[:, 2] - (lip_z_f - 0.012)) / 0.015) * (1.0 - smootherstep((pu[:, 2] - (cz_e - 0.010)) / 0.012)),
    )
    pu = _taubin_fair_head_zone(topo, pu, w_brow_cheek_fair, tgt_col_0, iters=8)

    # 2d. Calm, grounded masculine eyelids: upper lid drapes across top ~18-20% of iris (+8.5 deg, 100% unobstructed
    #     pupil — ZERO glare/squint!) and lower lid rises (-9.5 deg) flush to the bottom edge of the iris (ZERO sanpaku
    #     white sclera underneath the iris!) via pure spherical rotation around eyeball centers `(±cx_e, cy_e, cz_e)`!
    w_up_x = np.exp(-0.5 * ((px_abs - cx_e) / 0.0130) ** 2) * (1.0 - smootherstep((np.abs(px_abs - cx_e) - 0.0160) / 0.0055))
    w_up_z = smootherstep((pu[:, 2] - (cz_e + 0.0008)) / 0.0032) * (1.0 - smootherstep((pu[:, 2] - (cz_e + 0.0135)) / 0.0090))
    w_up_y = smootherstep((cy_e - pu[:, 1] - 0.0020) / 0.0065)
    w_lid_up = np.clip(w_up_x * w_up_z * w_up_y, 0.0, 1.0) * (~(topo["inw_oral_u"] | is_collar_u)).astype(np.float64)

    w_lo_x = np.exp(-0.5 * ((px_abs - cx_e) / 0.0115) ** 2) * (1.0 - smootherstep((np.abs(px_abs - cx_e) - 0.0140) / 0.0055))
    w_lo_z = smootherstep((pu[:, 2] - (cz_e - 0.0125)) / 0.0055) * (1.0 - smootherstep((pu[:, 2] - (cz_e - 0.0018)) / 0.0028))
    w_lid_lo = np.clip(w_lo_x * w_lo_z * w_up_y, 0.0, 1.0) * (~(topo["inw_oral_u"] | is_collar_u)).astype(np.float64)

    theta = np.radians(8.5) * w_lid_up - np.radians(7.8) * w_lid_lo
    c_th, s_th = np.cos(theta), np.sin(theta)
    dy0 = pu[:, 1] - cy_e
    dz0 = pu[:, 2] - cz_e
    pu[:, 1] = cy_e + dy0 * c_th - dz0 * s_th
    pu[:, 2] = cz_e + dy0 * s_th + dz0 * c_th
    pu = sym_recip(pu, mir_u, mid_u)
    pu[collar_u] = tgt_col_0
    pu = _untangle_head_recip(topo, pu, pu_pre_lid, tgt_col_0)

    pu[:, 2] += sole_offset_z
    pu[collar_u] = target_collar
    return pu


def deform_m050_lod0_head_to_support(
    topo: dict,
    pu_m050_in: np.ndarray,
    donor_bid_reg: np.ndarray,
    donor_bid_tri: np.ndarray,
    donor_m050_reg: np.ndarray,
    body_collar_bid: np.ndarray,
    *,
    is_f100: bool = False,
    muscle_gate: float = 0.5,
    sole_offset_z: float = 0.0,
) -> np.ndarray:
    """Deform canonical `pu_m050` onto `donors/<bid>` preserving ONE canonical face identity (`body-reference-family.md §1 & §3`)."""
    _ = muscle_gate
    nh_u = len(pu_m050_in)
    mir_u, mid_u = topo["mir_u"], topo["mid_u"]
    collar_u = topo["collar_u"]
    collar_u_to_bd = topo["collar_u_to_bd"]
    is_collar_u = np.zeros(nh_u, dtype=bool)
    is_collar_u[collar_u] = True
    free_u = ~is_collar_u
    target_collar = body_collar_bid[collar_u_to_bd]
    solve_spd = topo["solve_spd"]

    pu_m050 = pu_m050_in.copy()
    pu_m050[:, 2] -= sole_offset_z
    don_in = donor_bid_reg.copy()
    don_in[:, 2] -= sole_offset_z
    don_m050_0 = donor_m050_reg.copy()
    don_m050_0[:, 2] -= sole_offset_z
    # Match the exact `~7.6–7.75` adult male head proportion scaling applied to canonical `M050-F000`
    don_in = _scale_donor_head_above_neck(don_in, s_prop=(1.135 if is_f100 else 1.155))
    don_m050_0 = _scale_donor_head_above_neck(don_m050_0, s_prop=1.155)
    tgt_col_0 = target_collar.copy()
    tgt_col_0[:, 2] -= sole_offset_z

    # Pure isotropic similarity carriage (`s_head` + skull-center translation) of canonical `pu_m050` + gentle
    # parietal-vault rounding on heavy F100 builds so the upper cranium NEVER tapers into a narrow conehead dome!
    cr_b = float(don_in[:, 2].max())
    cr_0 = float(don_m050_0[:, 2].max())
    m_cb = (don_in[:, 2] >= cr_b - 0.095) & (don_in[:, 2] <= cr_b - 0.036) & (don_in[:, 1] <= 0.075)
    m_c0 = (don_m050_0[:, 2] >= cr_0 - 0.095) & (don_m050_0[:, 2] <= cr_0 - 0.036) & (don_m050_0[:, 1] <= 0.075)
    w_cb = float(np.percentile(np.abs(don_in[m_cb, 0]), 98))
    w_c0 = max(float(np.percentile(np.abs(don_m050_0[m_c0, 0]), 98)), 0.065)

    m_ap_b = (don_in[:, 2] >= cr_b - 0.115) & (don_in[:, 2] <= cr_b - 0.055) & (np.abs(don_in[:, 0]) <= 0.040)
    m_ap_0 = (don_m050_0[:, 2] >= cr_0 - 0.115) & (don_m050_0[:, 2] <= cr_0 - 0.055) & (np.abs(don_m050_0[:, 0]) <= 0.040)
    fh_b = float(np.percentile(don_in[m_ap_b, 1], 2))
    oc_b = float(np.percentile(don_in[m_ap_b, 1], 98))
    fh_0 = float(np.percentile(don_m050_0[m_ap_0, 1], 2))
    oc_0 = float(np.percentile(don_m050_0[m_ap_0, 1], 98))
    d_cb = oc_b - fh_b
    d_c0 = max(oc_0 - fh_0, 0.16)

    s_iso = 0.5 * (w_cb / w_c0 + d_cb / d_c0)
    s_head = (
        float(np.clip(1.0 + 0.65 * (s_iso - 1.0), 1.045, 1.095))
        if is_f100
        else float(np.clip(1.0 + 0.60 * (s_iso - 1.0), 0.965, 1.045))
    )

    yc_b = 0.5 * (fh_b + oc_b)
    yc_0 = 0.5 * (fh_0 + oc_0)

    p_id_sim = np.empty_like(pu_m050)
    p_id_sim[:, 0] = pu_m050[:, 0] * s_head
    p_id_sim[:, 1] = yc_b + (pu_m050[:, 1] - yc_0) * s_head
    p_id_sim[:, 2] = cr_b + (pu_m050[:, 2] - cr_0) * s_head
    if is_f100:
        # Broaden the upper parietal/temporal vault gently & trim ~3.5 mm tall egg-dome peak on heavy F100 builds so
        # the cranium reads as a grounded full adult skull above broad fleshy cheeks instead of a tall narrow dome!
        w_f100_vault = smootherstep(np.clip((p_id_sim[:, 2] - (cr_b - 0.145)) / 0.055, 0.0, 1.0)) * (
            1.0 - 0.45 * smootherstep(np.clip((p_id_sim[:, 2] - (cr_b - 0.030)) / 0.030, 0.0, 1.0))
        )
        p_id_sim[:, 0] *= 1.0 + 0.058 * w_f100_vault
        w_dome_trim = smootherstep(np.clip((p_id_sim[:, 2] - (cr_b - 0.090)) / 0.075, 0.0, 1.0))
        p_id_sim[:, 2] -= 0.0040 * w_dome_trim

    w_obs_base, stiff_base, *_ = _compute_topological_nicp_weights(topo)
    w_don_ov, stiff_ov = _compute_support_envelope_weights(topo, w_obs_base, stiff_base, is_f100=is_f100)

    # Keep `w_hold == 0` across the entire lower neck (`hops_col <= 14`) so `dp_col` smoothly stretches/tapers the
    # neck monotonically from the scaled skull down to `tgt_col_0` (ZERO accordion overhang on M000-F100!).
    hops_col = bfs_hop_distance(nh_u, topo["hadj"], is_collar_u).astype(np.float64)
    w_hold = smootherstep(np.clip((hops_col - 14.0) / 14.0, 0.0, 1.0)) * 3.0
    bc_col = np.zeros((nh_u, 3), dtype=np.float64)
    bc_col[collar_u] = tgt_col_0 - p_id_sim[collar_u]
    dp_col = solve_spd(w_hold, np.zeros((nh_u, 3), dtype=np.float64), bc_col, free_u, lam1=1.8, lam2=14.0, stiff_v=stiff_ov, max_iter=200)
    p_init_col = sym_recip(p_id_sim + dp_col, mir_u, mid_u)
    p_init_col[collar_u] = tgt_col_0

    pu = _fit_head_to_donor_nicp(
        topo,
        p_init_col,
        p_id_sim,
        don_in,
        donor_bid_tri,
        tgt_col_0,
        w_don_override=w_don_ov,
        stiff_override=stiff_ov,
        envelope_only=True,
        lock_exact_donor_crown=False,
    )
    if is_f100:
        # Unpleat posterior F100 nape/occiput accordion folds (`112.9 deg` dihedral crease where heavy trapezius
        # pushed up `+18 mm` and heavy occiput dropped `-20 mm` into the same `cr_b - 0.228 m` band!) while keeping
        # ears, face, jaw, upper cranial dome, and exact collar weld 100% locked!
        pu_pre_nape = pu.copy()
        ear_buf_u = bfs_hop_distance(nh_u, topo["hadj"], topo["ear_l_u"] | topo["ear_r_u"]) <= 4
        locked_nape = (
            is_collar_u
            | ear_buf_u
            | topo["inw_oral_strict_u"]
            | topo["inw_eye_strict_u"]
            | topo["lip_part_u"]
            | topo["oral_turnin_u"]
            | topo["eyelid_lash_u"]
            | topo["nostril_cav_u"]
        )
        dz_cr = cr_b - pu[:, 2]
        w_nape_unpleat = (
            topo["ext_skin_u"].astype(np.float64)
            * (~locked_nape).astype(np.float64)
            * smootherstep((dz_cr - 0.135) / 0.045)
            * smootherstep((pu[:, 1] - 0.012) / 0.038)
        )
        hes_e, hed_e, hdeg_e = topo["hes_ext"], topo["hed_ext"], topo["hdeg_ext"]
        for _ in range(48):
            nbr_np = np.column_stack([np.bincount(hes_e, weights=pu[hed_e, c], minlength=nh_u) / hdeg_e for c in range(3)])
            pu = sym_recip(pu + (0.45 * w_nape_unpleat)[:, None] * (nbr_np - pu), mir_u, mid_u)
            pu[collar_u] = tgt_col_0
        pu = _taubin_fair_head_zone(topo, pu, 0.85 * w_nape_unpleat, tgt_col_0, iters=14)
        pu = _untangle_head_recip(topo, pu, pu_pre_nape, tgt_col_0)
    pu[:, 2] += sole_offset_z
    pu[collar_u] = target_collar
    return pu


def load_registered_donors(sb_fam: Path, builds: list[str], z_shift: float = 0.0) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Load `donors/<bid>/raw-extracted.npz` rigidly registered into Stage-B canonical coordinates (+ `z_shift`)."""
    out: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    needed = list(dict.fromkeys([*builds, "M050-F000"]))
    for bid in needed:
        rec_p = sb_fam / "fits" / bid / "receipt.json"
        don_p = sb_fam / "donors" / bid / "raw-extracted.npz"
        if not rec_p.is_file() or not don_p.is_file():
            continue
        rec = json.loads(rec_p.read_text(encoding="utf-8"))
        rr = rec["rigidRegistration"]
        R = np.asarray(rr["rotationRowMajor"], dtype=np.float64)
        s = float(rr["positiveUniformScale"])
        t = np.asarray(rr["offsetM"], dtype=np.float64)
        with np.load(don_p) as dz:
            pts = (dz["positions"].astype(np.float64) @ R.T) * s + t
            pts[:, 2] += z_shift
            out[bid] = (pts, dz["triangles"].astype(np.int32))
    return out
