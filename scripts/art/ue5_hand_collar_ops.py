#!/usr/bin/env python3
"""Donor-preserving 30-bone per-finger hand fitter, Archer olive undertunic/collar, & g02 shoulder/quilt sculptors.

Invariants:
  - NEVER deletes sculpted 4K donor `a01_gloves` or `p01_gauntlets` hands and NEVER injects a duplicate 4k-10k
    brown body-hand inner shell that bursts through curled steel plates in `WeaponGrip30` / `FistClench30`.
  - Fits each sculpted donor finger family (`thumb`, `index`, `middle`, `ring`, `pinky`) independently around
    its matching `b_posed` finger skin so zero bare fingertips poke through while keeping 100% intact 4K UVs/maps.
  - For Archer (`a01`), provides a tailored 1:1 preskinned quilted-olive collar & axilla gussets clamped ONLY where
    actually covered by cuirass leather across `Basis` & all `(M, F)` builds (never shoving exposed clavicle/back skin!).
  - For Wayfarer (`g02`), fairs upper shoulder caps & armhole rims (`0` black cavities/notches!) + 3D diamond quilting.
"""
from __future__ import annotations

from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def align_donor_hand_scale_to_body(outer_obj, b_posed, jpos: dict) -> None:
    """Rigidly scale each donor hand (`u >= 0.85` past `hand_l/r`) to match `b_posed`'s exact fingertip reach.

    Prevents longer `gate1_9model` donor gloves/gauntlets (`x_max=0.63 m` vs V10 body `0.592 m`) from getting pulled
    backward/sideways into curled mitten-clubs during per-finger clearance.
    """
    sp_x = float(jpos['pelvis'].x)
    b_mw = b_posed.matrix_world
    b_pts = np.array([(b_mw @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    g_pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
        ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la; ax_l = max(float(np.linalg.norm(ax)), 1e-4); ax_u = ax / ax_l
        b_mask = ((b_pts[:, 0] >= sp_x) == is_l) & (np.abs(b_pts[:, 0] - sp_x) > 0.36) & (((b_pts - ha[None, :]) @ ax_u) > 0.005)
        g_mask = ((g_pts[:, 0] >= sp_x) == is_l) & (np.abs(g_pts[:, 0] - sp_x) > 0.36) & (((g_pts - ha[None, :]) @ ax_u) > 0.005)
        if not np.any(b_mask) or not np.any(g_mask):
            continue
        b_len = float(np.percentile((b_pts[b_mask] - ha[None, :]) @ ax_u, 99.5))
        g_len = float(np.percentile((g_pts[g_mask] - ha[None, :]) @ ax_u, 99.5))
        if g_len < 0.06 or b_len < 0.06:
            continue
        sc = float(np.clip((b_len + 0.006) / g_len, 0.80, 1.06))
        if abs(sc - 1.0) < 0.015:
            continue
        for vi in np.flatnonzero(((g_pts[:, 0] >= sp_x) == is_l) & (np.abs(g_pts[:, 0] - sp_x) > 0.36)):
            u_fa = float(np.dot(g_pts[vi] - la, ax) / (ax_l * ax_l))
            if u_fa > 0.85:
                w = min(max((u_fa - 0.85) / 0.22, 0.0), 1.0)
                w = w * w * (3.0 - 2.0 * w)
                # Scale smoothly along the hand axis around `hand_*` wrist pivot (keeps crisp separated fingers!)
                rel = g_pts[vi] - ha
                p_sc = ha + rel * (1.0 + (sc - 1.0) * w)
                g_pts[vi] = p_sc
    for i, v in enumerate(outer_obj.data.vertices):
        v.co = Vector(g_pts[i].tolist())
    outer_obj.data.update()


def _subdivide_coarse_hand_edges(outer_obj, jpos: dict, *, max_edge_m: float = 0.011, u_min: float = 0.86) -> int:
    """Subdivide sparse >11 mm palm/thumb donor triangles in-place (preserves 100% UVs, islands & weights)."""
    sp_x, added = float(jpos['pelvis'].x), 0
    for _ in range(2):
        bm = bmesh.new(); bm.from_mesh(outer_obj.data)
        long_edges = []
        for e in bm.edges:
            mid = 0.5 * (e.verts[0].co + e.verts[1].co)
            if abs(float(mid.x) - sp_x) < 0.36: continue
            sd = 'l' if mid.x >= sp_x else 'r'
            la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            ax = ha - la
            if float((mid - la).dot(ax) / max(float(ax.length_squared), 1e-6)) >= u_min and float(e.calc_length()) > max_edge_m:
                long_edges.append(e)
        if not long_edges:
            bm.free(); break
        v0 = len(bm.verts)
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        added += len(bm.verts) - v0
        bm.normal_update(); bm.to_mesh(outer_obj.data); bm.free(); outer_obj.data.update()
    return added


def _reverse_enclose_hand_skin(
    g_pts: np.ndarray, g_tris: list[list[int]], g_fam: list[str | None],
    b_pts: np.ndarray, b_nrms: np.ndarray, b_fam: list[str | None],
    jpos: dict, adj: list[list[int]], *, min_clr: float, passes: int = 4,
) -> int:
    """Guarantee ZERO bare hand/palm/thumb skin pokes outside glove/gauntlet shell without gluing thumb to 4 fingers."""
    sp_x = float(jpos['pelvis'].x)
    b_hand_side: dict[str, list[int]] = {'l': [], 'r': []}
    g_hand_side: dict[str, list[int]] = {'l': [], 'r': []}
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la, ha = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64), np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la; sl2 = max(float(np.dot(ax, ax)), 1e-6)
        b_hand_side[sd] = [i for i in range(len(b_pts)) if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.34 and float(np.dot(b_pts[i] - la, ax) / sl2) >= 0.84]
        g_hand_side[sd] = [i for i in range(len(g_pts)) if ((g_pts[i, 0] >= sp_x) == is_l) and abs(g_pts[i, 0] - sp_x) > 0.34 and float(np.dot(g_pts[i] - la, ax) / sl2) >= 0.80]
    exposed_last, rad_cap, clr_t = 0, 0.020, min_clr + 0.0042
    for p_i in range(passes):
        gbvh = BVHTree.FromPolygons(g_pts.tolist(), g_tris, all_triangles=True)
        # Compute approximate per-vertex outward normals on garment hand so palmar skin NEVER pulls dorsal knuckles!
        g_vn = np.zeros_like(g_pts)
        for t0, t1, t2 in g_tris:
            fn = np.cross(g_pts[t1] - g_pts[t0], g_pts[t2] - g_pts[t0])
            g_vn[t0] += fn; g_vn[t1] += fn; g_vn[t2] += fn
        gn_l = np.linalg.norm(g_vn, axis=1, keepdims=True)
        g_vn = np.divide(g_vn, np.maximum(gn_l, 1e-8))
        exposed_last, pushed_all = 0, set()
        for sd in ('l', 'r'):
            gh_ids = g_hand_side[sd]
            if not gh_ids: continue
            gh_arr = np.array(gh_ids, dtype=np.int32)
            gh_pts, gh_nrm = g_pts[gh_arr], g_vn[gh_arr]
            gh_fam = [g_fam[i] for i in gh_ids]
            acc, wsum = np.zeros((len(gh_ids), 3), dtype=np.float64), np.zeros(len(gh_ids), dtype=np.float64)
            for bi in b_hand_side[sd]:
                co, nrm = b_pts[bi], b_nrms[bi]
                if gbvh.ray_cast((co + nrm * 0.0005).tolist(), nrm.tolist(), 0.065)[0] is not None: continue
                exposed_last += 1
                dists = np.linalg.norm(gh_pts - co[None, :], axis=1)
                same_side = (gh_nrm @ nrm) > 0.15
                bf = b_fam[bi]
                fam_ok = np.array([(gf == bf or gf is None) if bf is not None else (gf is None) for gf in gh_fam], dtype=bool)
                sel = np.where((dists < rad_cap) & fam_ok & same_side)[0]
                if len(sel) == 0: sel = np.where((dists < 0.026) & fam_ok)[0]
                for si in sel:
                    need = clr_t - float(np.dot(gh_pts[si] - co, nrm))
                    if need > 0.0002:
                        w = max(1.0 - float(dists[si]) / rad_cap, 0.12) ** 2
                        acc[si] += nrm * (need * w); wsum[si] += w
            for k, gi in enumerate(gh_ids):
                if wsum[k] > 1e-6:
                    g_pts[gi] += (acc[k] / wsum[k]) * 0.85; pushed_all.add(gi)
        if pushed_all:
            g_hand_set = set(g_hand_side['l']) | set(g_hand_side['r'])
            halo = pushed_all | {nb for vi in pushed_all for nb in adj[vi] if nb in g_hand_set}
            for _ in range(3):
                nxt = g_pts.copy()
                for vi in halo:
                    nbs = [nb for nb in adj[vi] if nb in g_hand_set and (g_fam[nb] == g_fam[vi] or g_fam[nb] is None or g_fam[vi] is None)]
                    if nbs: nxt[vi] = 0.72 * g_pts[vi] + 0.28 * g_pts[nbs].mean(axis=0)
                g_pts[:] = nxt
    return exposed_last


def fit_donor_30bone_hand_over_body(
    outer_obj,
    b_posed,
    jpos: dict,
    *,
    min_clr: float = 0.0038,
    preserve_hard_surface: bool = False,
) -> int:
    """Concentrically align and radially clear each 4K sculpted donor finger & palm around its exact 30-bone skeleton.

    When `preserve_hard_surface=True` (for rigid articulated steel gauntlets `p01`), caps lateral finger shift and palm
    inflation so crisp sculpted knuckle/finger steel plates stay intact instead of crumpling into bumpy claws.
    """
    if not preserve_hard_surface:
        _subdivide_coarse_hand_edges(outer_obj, jpos, max_edge_m=0.011, u_min=0.86)
    sp_x = float(jpos['pelvis'].x)
    fams = ('thumb', 'index', 'middle', 'ring', 'pinky')
    g_vg = {vg.index: vg.name.lower() for vg in outer_obj.vertex_groups}
    b_vg = {vg.index: vg.name.lower() for vg in b_posed.vertex_groups}

    def _dom_fam(v, vg_map: dict[int, str], min_w: float) -> str | None:
        best, bw = None, min_w
        for g in v.groups:
            nm = vg_map.get(g.group, '')
            for fm in fams:
                if nm.startswith(fm + '_') and 'metacarpal' not in nm and g.weight > bw:
                    best, bw = fm, float(g.weight)
        return best

    n_gv = len(outer_obj.data.vertices)
    g_pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
    b_mw = b_posed.matrix_world
    b_m3 = b_mw.to_3x3()
    b_pts = np.array([(b_mw @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    b_nrms = np.array([(b_m3 @ v.normal).normalized()[:] for v in b_posed.data.vertices], dtype=np.float64)

    g_fam = [_dom_fam(v, g_vg, 0.22) for v in outer_obj.data.vertices]
    b_fam = [_dom_fam(v, b_vg, 0.35) for v in b_posed.data.vertices]

    b_posed.data.calc_loop_triangles()
    b_all_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles]
    outer_obj.data.calc_loop_triangles()
    g_all_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in outer_obj.data.loop_triangles]

    adj: list[list[int]] = [[] for _ in range(n_gv)]
    for e in outer_obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1])
        adj[e.vertices[1]].append(e.vertices[0])

    for side in ('l', 'r'):
        is_l = side == 'l'
        for fm in fams:
            gv_ids = [i for i in range(n_gv) if g_fam[i] == fm and ((g_pts[i, 0] >= sp_x) == is_l)]
            bv_ids = [i for i in range(len(b_pts)) if b_fam[i] == fm and ((b_pts[i, 0] >= sp_x) == is_l)]
            if len(gv_ids) < 8 or len(bv_ids) < 8:
                continue
            j1 = jpos.get(f'{fm}_01_{side}')
            j2 = jpos.get(f'{fm}_02_{side}')
            j3 = jpos.get(f'{fm}_03_{side}')
            if j1 is None or j3 is None:
                continue
            p_base = np.array(j1[:], dtype=np.float64)
            p_mid = np.array(j2[:], dtype=np.float64) if j2 is not None else 0.5 * (p_base + np.array(j3[:], dtype=np.float64))
            p_tip_j = np.array(j3[:], dtype=np.float64)
            # Extend axis from `j1` through `j3` to the body finger's actual distal fingertip
            axis_v = p_tip_j - p_base
            ax_len = max(float(np.linalg.norm(axis_v)), 1e-4)
            ax_u = axis_v / ax_len
            b_proj = (b_pts[bv_ids] - p_base[None, :]) @ ax_u
            b_tip_u = float(np.percentile(b_proj, 99.5))
            g_proj = (g_pts[gv_ids] - p_base[None, :]) @ ax_u
            g_tip_u = float(np.percentile(g_proj, 99.0))

            fm_clr = min_clr + ((0.0014 if fm == 'thumb' else 0.0005) if preserve_hard_surface else (0.0038 if fm == 'thumb' else 0.0010))
            # Step 1: Smoothly center the donor finger laterally onto the skeleton bone axis (0 knuckle crease kink!)
            distal_b = b_pts[bv_ids][b_proj > 0.20 * b_tip_u]
            distal_g = g_pts[gv_ids][g_proj > 0.20 * b_tip_u]
            if len(distal_b) >= 6 and len(distal_g) >= 6:
                d_mean = distal_b.mean(axis=0) - distal_g.mean(axis=0)
                d_perp = d_mean - ax_u * float(np.dot(d_mean, ax_u))
                d_norm = float(np.linalg.norm(d_perp))
                max_shift = (0.010 if fm == 'thumb' else 0.007) if preserve_hard_surface else (0.032 if fm == 'thumb' else 0.022)
                if d_norm > max_shift:
                    d_perp = d_perp * (max_shift / d_norm)
                gv_set0 = set(gv_ids)
                seam_0 = {vi for vi in gv_ids if any(g_fam[nb] not in (None, fm) for nb in adj[vi])}
                seam_1 = {nb for vi in seam_0 for nb in adj[vi] if nb in gv_set0} - seam_0
                for vi in gv_ids:
                    u_v = float(np.dot(g_pts[vi] - p_base, ax_u))
                    w_lat = min(max((u_v + 0.006) / max(0.38 * b_tip_u, 0.015), 0.0), 1.0)
                    w_lat = w_lat * w_lat * (3.0 - 2.0 * w_lat) * (0.0 if vi in seam_0 else (0.35 if vi in seam_1 else 1.0))
                    g_pts[vi] += d_perp * w_lat

            # Step 2: Ensure axial fingertip reach extends `>= fm_clr + 2.5 mm` past the body fingernail
            need_ax = (b_tip_u + fm_clr + 0.0025) - g_tip_u
            if need_ax > 0.0005:
                need_ax = min(need_ax, 0.028)
                for vi in gv_ids:
                    u_v = float(np.dot(g_pts[vi] - p_base, ax_u))
                    w_ax = min(max((u_v - 0.15 * b_tip_u) / max(0.75 * b_tip_u, 0.015), 0.0), 1.0)
                    g_pts[vi] += ax_u * (need_ax * w_ax)

            # Step 3: Exact radial-from-bone-centerline clearance against THIS finger's body skin BVH (0 pokes!)
            bv_set = set(bv_ids)
            b_ftris = [t for t in b_all_tris if t[0] in bv_set or t[1] in bv_set or t[2] in bv_set]
            if not b_ftris:
                continue
            bvh_b = BVHTree.FromPolygons(b_pts.tolist(), b_ftris, all_triangles=True)
            seg_a, seg_b, seg_c = p_base, p_mid, p_base + ax_u * b_tip_u

            def _closest_bone_pt(pt: np.ndarray) -> np.ndarray:
                best_p, best_d = seg_a, 1e9
                for s0, s1 in ((seg_a, seg_b), (seg_b, seg_c)):
                    sv = s1 - s0
                    l2 = max(float(np.dot(sv, sv)), 1e-8)
                    t = min(max(float(np.dot(pt - s0, sv) / l2), 0.0), 1.0)
                    cp = s0 + sv * t
                    d = float(np.linalg.norm(pt - cp))
                    if d < best_d:
                        best_d, best_p = d, cp
                return best_p

            gv_set = set(gv_ids)
            for pass_i in range(3):
                pushed_f: set[int] = set()
                for vi in gv_ids:
                    pt = g_pts[vi]
                    cp = _closest_bone_pt(pt)
                    rv = pt - cp
                    r_cur = float(np.linalg.norm(rv))
                    if r_cur < 1e-4:
                        continue
                    rdir = rv / r_cur
                    hit_s = bvh_b.ray_cast((cp + rdir * 0.055).tolist(), (-rdir).tolist(), 0.055)
                    if hit_s[0] is not None:
                        r_skin = float(np.dot(np.array(hit_s[0][:], dtype=np.float64) - cp, rdir))
                        r_req = r_skin + fm_clr + (0.0012 if pass_i < 2 else 0.0005)
                        if r_cur < r_req:
                            g_pts[vi] = cp + rdir * r_req
                            pushed_f.add(vi)
                    loc_b, nrm_b, _, dist_b = bvh_b.find_nearest(g_pts[vi].tolist())
                    if loc_b is not None and nrm_b is not None and dist_b < 0.022:
                        lp, nv = np.array(loc_b[:], dtype=np.float64), np.array(nrm_b[:], dtype=np.float64)
                        nv /= max(float(np.linalg.norm(nv)), 1e-8)
                        sd = float(np.dot(g_pts[vi] - lp, nv))
                        if sd < fm_clr:
                            g_pts[vi] = lp + nv * (fm_clr + 0.0005)
                            pushed_f.add(vi)
                if pass_i < 2 and pushed_f:
                    halo = pushed_f | {nb for vi in pushed_f for nb in adj[vi] if nb in gv_set}
                    for _ in range(2):
                        nxt = g_pts.copy()
                        for vi in halo:
                            nbs = [nb for nb in adj[vi] if nb in gv_set]
                            if nbs:
                                nxt[vi] = 0.72 * g_pts[vi] + 0.28 * g_pts[nbs].mean(axis=0)
                        g_pts = nxt

        # Step 4: Whole-palm + metacarpal + thumb-web clearance (`hand` + `*_metacarpal` + `thumb_01` saddle)
        j_la, j_hd = jpos.get(f'lowerarm_{side}'), jpos.get(f'hand_{side}')
        j_m1, j_t1 = jpos.get(f'middle_01_{side}'), jpos.get(f'thumb_01_{side}')
        if j_la is not None and j_hd is not None and j_m1 is not None:
            p_la, p_hd, p_m1 = np.array(j_la[:], dtype=np.float64), np.array(j_hd[:], dtype=np.float64), np.array(j_m1[:], dtype=np.float64)
            ax_fa = p_hd - p_la
            fa_l2 = max(float(np.dot(ax_fa, ax_fa)), 1e-6)
            p_ctr = 0.5 * (p_hd + p_m1)
            palm_bv = {
                i for i in range(len(b_pts))
                if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.36
                and float(np.dot(b_pts[i] - p_la, ax_fa) / fa_l2) >= 0.90
            }
            palm_btris = [t for t in b_all_tris if t[0] in palm_bv or t[1] in palm_bv or t[2] in palm_bv]
            palm_gv = [
                i for i in range(n_gv)
                if ((g_pts[i, 0] >= sp_x) == is_l) and abs(g_pts[i, 0] - sp_x) > 0.36
                and float(np.dot(g_pts[i] - p_la, ax_fa) / fa_l2) >= 0.86
                and (g_fam[i] is None or g_fam[i] == 'thumb')
            ]
            if palm_btris and palm_gv:
                bvh_p = BVHTree.FromPolygons(b_pts.tolist(), palm_btris, all_triangles=True)
                palm_clr = min_clr + (0.0012 if preserve_hard_surface else 0.0055)
                for _ in range(1 if preserve_hard_surface else 3):
                    for vi in palm_gv:
                        pt = g_pts[vi]
                        rv = pt - p_ctr
                        rn = float(np.linalg.norm(rv))
                        if rn > 1e-4:
                            rdir = rv / rn
                            hs = bvh_p.ray_cast((p_ctr + rdir * 0.090).tolist(), (-rdir).tolist(), 0.090)
                            if hs[0] is not None:
                                r_sk = float(np.dot(np.array(hs[0][:], dtype=np.float64) - p_ctr, rdir))
                                if rn < r_sk + palm_clr:
                                    g_pts[vi] = p_ctr + rdir * (r_sk + palm_clr)
                        lb, nb, _, db = bvh_p.find_nearest(g_pts[vi].tolist())
                        if lb is not None and nb is not None and db < 0.028:
                            lp, nv = np.array(lb[:], dtype=np.float64), np.array(nb[:], dtype=np.float64)
                            nv /= max(float(np.linalg.norm(nv)), 1e-8)
                            if float(np.dot(g_pts[vi] - lp, nv)) < palm_clr:
                                g_pts[vi] = lp + nv * palm_clr

    # Step 5: Direct reverse skin-enclosure guarantee across EVERY distal body hand vertex (`0` exposed peach skin!)
    _reverse_enclose_hand_skin(g_pts, g_all_tris, g_fam, b_pts, b_nrms, b_fam, jpos, adj, min_clr=min_clr, passes=1 if preserve_hard_surface else 4)

    for i, v in enumerate(outer_obj.data.vertices):
        v.co = Vector(g_pts[i].tolist())
    outer_obj.data.update()
    return sum(
        1
        for vg in outer_obj.vertex_groups
        if any(vg.name.lower().startswith(f + '_') for f in fams)
    )


def clear_hand_morphs_all_builds(outer_obj, b_master, jpos: dict, *, min_clr: float = 0.0042) -> None:
    """Enforce zero exposed palm/thumb/finger skin across ALL `(M, F)` shape keys on 30-bone gloves & gauntlets."""
    if outer_obj.data.shape_keys is None or b_master.data.shape_keys is None:
        return
    fams = ('thumb', 'index', 'middle', 'ring', 'pinky')
    g_vg = {vg.index: vg.name.lower() for vg in outer_obj.vertex_groups}
    b_vg = {vg.index: vg.name.lower() for vg in b_master.vertex_groups}

    def _dom_fam(v, vg_map: dict[int, str], min_w: float) -> str | None:
        best, bw = None, min_w
        for g in v.groups:
            nm = vg_map.get(g.group, '')
            for fm in fams:
                if nm.startswith(fm + '_') and 'metacarpal' not in nm and g.weight > bw:
                    best, bw = fm, float(g.weight)
        return best

    g_fam = [_dom_fam(v, g_vg, 0.22) for v in outer_obj.data.vertices]
    b_fam = [_dom_fam(v, b_vg, 0.35) for v in b_master.data.vertices]
    outer_obj.data.calc_loop_triangles()
    g_all_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in outer_obj.data.loop_triangles]
    adj: list[list[int]] = [[] for _ in range(len(outer_obj.data.vertices))]
    for e in outer_obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1])
        adj[e.vertices[1]].append(e.vertices[0])
    b_mw = b_master.matrix_world
    b_m3 = b_mw.to_3x3()
    b_nrms = np.array([(b_m3 @ v.normal).normalized()[:] for v in b_master.data.vertices], dtype=np.float64)
    g_kbs = outer_obj.data.shape_keys.key_blocks
    b_kbs = b_master.data.shape_keys.key_blocks
    for bname in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        gkb = g_kbs.get(bname)
        if gkb is None:
            continue
        bkb = b_kbs.get(bname)
        if bkb is None and bname == 'M050_F100':
            kb0, kb1 = b_kbs.get('M000_F100'), b_kbs.get('M100_F100')
            if kb0 is None or kb1 is None:
                continue
            b_pts = np.array([(b_mw @ (0.5 * (kb0.data[i].co + kb1.data[i].co)))[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        elif bkb is not None:
            b_pts = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        else:
            continue
        g_pts = np.array([gkb.data[i].co[:] for i in range(len(outer_obj.data.vertices))], dtype=np.float64)
        _reverse_enclose_hand_skin(g_pts, g_all_tris, g_fam, b_pts, b_nrms, b_fam, jpos, adj, min_clr=min_clr, passes=3)
        for i in range(len(outer_obj.data.vertices)):
            gkb.data[i].co = Vector(g_pts[i].tolist())
            if bname == 'Basis':
                outer_obj.data.vertices[i].co = Vector(g_pts[i].tolist())
    outer_obj.data.update()


def build_archer_olive_undertunic_and_collar(
    b_posed,
    head_obj,
    outer_torso,
    rig,
    jpos: dict,
    base_color_path: Path,
    mat_slots: list,
    *,
    name: str = '_a01_olive_undertunic',
):
    """Build 1:1 preskinned quilted-olive standing crew collar & axilla/shoulder gussets strictly tucked inside cuirass."""
    import ue5_archer_kit as ak
    import ue5_armor_maps as am

    pel, nk, ua_l = jpos['pelvis'], jpos['neck_01'], jpos['upperarm_l']
    sp_x = float(pel.x)
    ua_x = abs(float(ua_l.x) - sp_x)
    under = ak._make_exact_preskinned_body_liner(
        b_posed,
        rig,
        name=name,
        bone_filter=lambda bn: any(k in bn.lower() for k in ('spine_03', 'spine_04', 'spine_05', 'clavicle', 'upperarm', 'neck', 'trapezius', 'scap', 'deltoid', 'latissimus')),
        offset_m=0.0030,
        palm_extra_m=0.0,
        target_tris=0,
        min_z=float(pel.z) + 0.24,
        mat_slots=mat_slots,
        slot_idx=0,
    )
    bm_u = bmesh.new()
    bm_u.from_mesh(under.data)
    drop_u = []
    sp_y_u = float(pel.y)
    # Keep front open throat below `nk.z - 0.028` while keeping rear nape/trapezius covered up to
    # `nk.z + 0.010` so ZERO pink trapezius skin triangles poke out on the upper back collar!
    for f in bm_u.faces:
        c = f.calc_center_median()
        ax_d = abs(c.x - sp_x)
        z_top_u = (float(nk.z) + 0.010) if c.y > sp_y_u + 0.005 else (float(nk.z) - 0.028)
        if c.z > z_top_u:
            drop_u.append(f)
            continue
        if c.z < float(nk.z) - 0.165 and ax_d < ua_x - 0.068:
            drop_u.append(f)
            continue
        if c.y < sp_y_u - 0.015 and c.z < float(nk.z) - 0.062 and ax_d < ua_x - 0.068:
            drop_u.append(f)
            continue
        if ax_d > ua_x + 0.015:
            sd = 'l' if c.x >= sp_x else 'r'
            ua, la = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}']
            ax = la - ua
            # Stop olive undertunic sleeves right under the pauldron (`u <= 0.18`) -> ZERO torn rectangular flap poking out rear elbow!
            if float((c - ua).dot(ax) / max(float(ax.length_squared), 1e-6)) > 0.18:
                drop_u.append(f)
    if drop_u and len(drop_u) < len(bm_u.faces) - 20:
        bmesh.ops.delete(bm_u, geom=drop_u, context='FACES')
        bmesh.ops.delete(bm_u, geom=[v for v in bm_u.verts if not v.link_faces], context='VERTS')

    ov_u, ov_v = am.find_dense_patch_uv(
        base_color_path,
        lambda a: (a[:, :, 1] > a[:, :, 0] * 0.96) & (a[:, :, 1] > a[:, :, 2] * 1.15) & (a[:, :, 1] > 0.14),
        fallback=(0.75, 0.25),
    )
    uv_u = bm_u.loops.layers.uv.get('UVMap') or bm_u.loops.layers.uv.active or bm_u.loops.layers.uv.new('UVMap')
    xs = [v.co.x for v in bm_u.verts]
    zs = [v.co.z for v in bm_u.verts]
    x0, xsp = (min(xs), max(max(xs) - min(xs), 1e-4)) if xs else (0.0, 1.0)
    z0, zsp = (min(zs), max(max(zs) - min(zs), 1e-4)) if zs else (0.0, 1.0)
    for f in bm_u.faces:
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            lp[uv_u].uv = (
                min(max(ov_u - 0.008 + 0.016 * ((lp.vert.co.x - x0) / xsp), 0.02), 0.98),
                min(max(ov_v - 0.008 + 0.016 * ((lp.vert.co.z - z0) / zsp), 0.02), 0.98),
            )
    bmesh.ops.remove_doubles(bm_u, verts=list(bm_u.verts), dist=0.0015)
    bm_u.normal_update()
    # Ease ONLY exposed rear nape (`z > nk.z - 0.014`, strictly ABOVE leather backplate!) AND the front armhole bridge
    # (`ua_x - 0.056 < |x| < ua_x + 0.036`) -> closes ALL front armhole voids without ever poking through front chest leather!
    for vu in bm_u.verts:
        if float(vu.co.y) > float(pel.y) + 0.005 and float(vu.co.z) > float(nk.z) - 0.014:
            vu.co += vu.normal * 0.0075
        elif float(vu.co.y) < float(pel.y) - 0.005 and float(ua_l.z) - 0.175 < float(vu.co.z) < float(ua_l.z) + 0.045 and (ua_x - 0.056) < abs(float(vu.co.x) - sp_x) < (ua_x + 0.036):
            vu.co += vu.normal * 0.0095
    bm_u.to_mesh(under.data); bm_u.free(); under.data.update()
    # Cover `head_obj`'s lower posterior trapezius cleanly up to `nk.z + 0.018` (`offset_m=11.0 mm`) & tuck the top rear
    # boundary cleanly inward into the nape hairline so ZERO 4-px rear neck skin dot peeks above the collar!
    if head_obj is not None:
        o_trap = am.build_head_trapezius_collar(
            head_obj, rig, jpos, mat_slots, name='_a01_head_trapezius_liner', slot_idx=0,
            uv_center=(ov_u, ov_v), uv_span=0.014,
            z_rear_max=float(nk.z) + 0.024, z_front_max=float(nk.z) - 0.052,
            offset_m=0.0115, max_abs_x=0.195,
        )
        bm_tr = bmesh.new(); bm_tr.from_mesh(o_trap.data); bm_tr.normal_update()
        # Ease ONLY the exposed rear nape edge strictly ABOVE the leather cuirass collar (`z > nk.z - 0.002`) so the
        # tiny rear nape skin dot is covered with ZERO olive poking through the upper back leather cuirass!
        for vt_r in bm_tr.verts:
            if float(vt_r.co.z) > float(nk.z) - 0.002 and float(vt_r.co.y) > float(pel.y) and abs(float(vt_r.co.x) - sp_x) < 0.072:
                vt_r.co.y += 0.0055
        bm_tr.normal_update(); bm_tr.to_mesh(o_trap.data); bm_tr.free(); o_trap.data.update()
        ak._join_preserving_weights(under, o_trap)
    import ue5_armor_helpers as ah_u
    ah_u.keep_top_n_components(under, n_keep=4)
    return under


def clamp_undertunic_inside_outer_all_builds(
    torso_obj,
    under_v_start: int,
    jpos: dict,
    b_master=None,
    head_obj=None,
) -> None:
    """Clamp Archer undertunic ONLY where covered by cuirass/pauldrons; outer cuirass clearance ALWAYS beats skin floor!"""
    if torso_obj.data.shape_keys is None or under_v_start <= 0 or under_v_start >= len(torso_obj.data.vertices):
        return
    nk_z = float(jpos['neck_01'].z)
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['spine_03'].y)
    torso_obj.data.calc_loop_triangles()
    # Filter `out_tris` to radially outward-facing cuirass triangles only so inner cuirass walls never block clamping!
    out_tris = []
    for lt in torso_obj.data.loop_triangles:
        if lt.vertices[0] < under_v_start and lt.vertices[1] < under_v_start and lt.vertices[2] < under_v_start:
            p_o = torso_obj.data.polygons[lt.polygon_index]
            rd_o = (float(p_o.center.x) - sp_x) * float(p_o.normal.x) + (float(p_o.center.y) - sp_y) * float(p_o.normal.y)
            if rd_o > -0.01:
                out_tris.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
    if not out_tris:
        return
    b_tris = None
    if b_master is not None:
        b_master.data.calc_loop_triangles()
        b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    h_polys = [list(p.vertices) for p in head_obj.data.polygons if p.material_index == 0] if head_obj is not None else None
    kbs = torso_obj.data.shape_keys.key_blocks
    base_kb = kbs['Basis']
    # Never clamp the exposed standing olive collar, rear nape, OR front axilla armhole bridge (closes M000-F000 dark armhole slivers!)
    ua_x_c = abs(float(jpos['upperarm_l'].x) - sp_x)
    ua_z_c = float(jpos['upperarm_l'].z)
    cand_vi = []
    for i in range(under_v_start, len(torso_obj.data.vertices)):
        p0 = base_kb.data[i].co
        # Skip ONLY the tight standing mandarin neck cylinder strictly ABOVE the leather neckline (front AND back!) ->
        # ZERO gray-green bleed on the upper-back brown leather backplate!
        in_throat_v = float(p0.y) < sp_y - 0.01 and abs(float(p0.x) - sp_x) < 0.036 and float(p0.z) > nk_z - 0.052
        in_belt_backing = float(p0.z) < float(jpos['pelvis'].z) + 0.155 and float(p0.y) > sp_y + 0.025
        is_front = float(p0.y) < sp_y + 0.01
        z_stand = (nk_z - 0.018) if is_front else (nk_z - 0.016)
        x_stand = 0.068 if is_front else 0.088
        if in_throat_v or in_belt_backing or (float(p0.z) > z_stand and abs(float(p0.x) - sp_x) < x_stand):
            continue
        cand_vi.append(i)
    for bname in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        kb = kbs.get(bname)
        if kb is None:
            continue
        pts_all = [kb.data[i].co[:] for i in range(len(torso_obj.data.vertices))]
        bvh_o = BVHTree.FromPolygons(pts_all, out_tris, all_triangles=True)
        bvh_b = None
        if b_master is not None and b_tris:
            b_mw = b_master.matrix_world
            bkb = b_master.data.shape_keys.key_blocks.get(bname) if b_master.data.shape_keys else None
            if bkb is None and bname == 'M050_F100' and b_master.data.shape_keys:
                kb0, kb1 = b_master.data.shape_keys.key_blocks.get('M000_F100'), b_master.data.shape_keys.key_blocks.get('M100_F100')
                if kb0 and kb1:
                    b_pts = [(b_mw @ (0.5 * (kb0.data[j].co + kb1.data[j].co)))[:] for j in range(len(b_master.data.vertices))]
                    bvh_b = BVHTree.FromPolygons(b_pts, b_tris, all_triangles=True)
            elif bkb is not None:
                bvh_b = BVHTree.FromPolygons([(b_mw @ pt.co)[:] for pt in bkb.data], b_tris, all_triangles=True)
            else:
                bvh_b = BVHTree.FromPolygons([(b_mw @ v.co)[:] for v in b_master.data.vertices], b_tris, all_triangles=True)
        bvh_h = None
        if head_obj is not None and h_polys:
            hkb = head_obj.data.shape_keys.key_blocks.get(bname) if head_obj.data.shape_keys else None
            h_pts = [pt.co[:] for pt in hkb.data] if hkb is not None else [v.co[:] for v in head_obj.data.vertices]
            bvh_h = BVHTree.FromPolygons(h_pts, h_polys)
        for vi in cand_vi:
            pt = kb.data[vi].co
            p0_v = base_kb.data[vi].co
            # Front armhole gap check: keep olive cloth seated close (`-2.2 mm` behind leather rim where covered, or
            # proud `+9.5 mm` outside `b_master` wherever an armhole cutout opens!) so ZERO black vertical crescent void
            # ever opens between the breastplate rim and olive sleeve on `M000-F000`, `M050-F100`, or `M100-F100`!
            in_armhole_band = (
                float(p0_v.y) < sp_y - 0.005
                and (ua_z_c - 0.185) < float(p0_v.z) < (ua_z_c + 0.045)
                and (ua_x_c - 0.082) < abs(float(p0_v.x) - sp_x) < (ua_x_c + 0.045)
            )
            if in_armhole_band:
                hf_a = bvh_o.ray_cast(Vector((pt.x, -0.55, pt.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                if hf_a is None or float(hf_a.y) > float(pt.y) + 0.012:
                    if bvh_b is not None:
                        lb_a, nb_a, _, db_a = bvh_b.find_nearest(pt[:])
                        if lb_a is not None and nb_a is not None and db_a < 0.045 and float((pt - lb_a).dot(nb_a)) < 0.0095:
                            kb.data[vi].co = lb_a + nb_a * 0.0095
                            if bname == 'Basis':
                                torso_obj.data.vertices[vi].co = kb.data[vi].co.copy()
                    continue
                else:
                    # Covered right inside armhole rim: pull gently forward to `-2.4 mm` behind cuirass (0 deep black shadow pocket!)
                    tgt_y_a = float(hf_a.y) + 0.0024
                    if float(pt.y) > tgt_y_a + 0.002:
                        kb.data[vi].co.y = tgt_y_a
                        if bname == 'Basis':
                            torso_obj.data.vertices[vi].co.y = tgt_y_a
                    continue
            rad = Vector((float(pt.x) - sp_x, float(pt.y) - sp_y, 0.75 * max(float(pt.z) - (nk_z - 0.15), 0.0)))
            if rad.length < 0.025:
                continue
            rdir = rad.normalized()
            # Probe outward/inward ray + nearest leather shoulder/baldric face so horizontal straps NEVER get buried by olive cloth!
            hit_o = bvh_o.ray_cast(pt + rdir * 0.045, -rdir, 0.095)
            if hit_o[0] is None:
                hit_o = bvh_o.ray_cast(pt - rdir * 0.045, rdir, 0.095)
            loc, nrm = (hit_o[0], hit_o[1]) if hit_o[0] is not None else (None, None)
            if loc is None or nrm is None or float(nrm.dot(rdir)) < 0.12:
                ln, nn, _, dn = bvh_o.find_nearest(pt[:])
                if ln is not None and nn is not None and dn < 0.026 and float(nn.dot(rdir)) >= 0.12:
                    loc, nrm = ln, nn
            if loc is None or nrm is None or float(nrm.dot(rdir)) < 0.12:
                continue
            sd = float((pt - loc).dot(nrm))
            clr_in = 0.0140 if 'F100' in bname else 0.0085
            if sd > -clr_in + 0.0006:
                new_pt = loc - nrm * clr_in
                # Protect neck/collarbones against sinking inside skin — NEVER let hidden front chest (`z < nk_z - 0.050,
                # y < sp_y - 0.01, |x| < 0.15`) override `loc - nrm * clr_in` and poke olive cloth through brown leather!
                is_covered_chest = float(p0_v.y) < sp_y - 0.01 and abs(float(p0_v.x) - sp_x) < 0.155 and float(p0_v.z) < nk_z - 0.048
                if bvh_b is not None and not is_covered_chest:
                    lb, nb, _, db = bvh_b.find_nearest(new_pt[:])
                    if lb is not None and nb is not None and db < 0.028 and float((new_pt - lb).dot(nb)) < 0.0055:
                        cand_p = lb + nb * 0.0055
                        if float((cand_p - loc).dot(nrm)) <= -0.0035:
                            new_pt = cand_p
                if bvh_h is not None and float(new_pt.z) > nk_z - 0.16:
                    lh, nh, _, dh = bvh_h.find_nearest(new_pt[:])
                    if lh is not None and nh is not None and dh < 0.028 and float((new_pt - lh).dot(nh)) < 0.0062:
                        cand_h = lh + nh * 0.0062
                        if float((cand_h - loc).dot(nrm)) <= -0.0035:
                            new_pt = cand_h
                kb.data[vi].co = new_pt
                if bname == 'Basis':
                    torso_obj.data.vertices[vi].co = new_pt
    torso_obj.data.update()


def square_sleeve_cuffs(obj, jpos: dict[str, Vector], *, u_cut: float = 0.895) -> None:
    """Square slanted distal sleeve cuff openings perpendicular to forearm axis `(hand - lowerarm)` at `u_cut`."""
    sp_x = float(jpos['pelvis'].x)
    for v in obj.data.vertices:
        if abs(v.co.x - sp_x) < 0.28:
            continue
        side = 'l' if v.co.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        ax = ha - la
        sl2 = max(float(ax.length_squared), 1e-6)
        u = float((v.co - la).dot(ax) / sl2)
        if u > u_cut:
            c_old = la + ax * u
            c_new = la + ax * u_cut
            v.co = c_new + (v.co - c_old)
    obj.data.update()


def clear_forearm_cuffs_all_builds(
    g01,
    b_master,
    jpos: dict,
    *,
    cuff_lip_v0: int,
    cuff_lip_v1: int,
    min_clr: float = 0.0115,
) -> None:
    """Radially clear `g01` sleeves & inner cuff lips around `(lowerarm -> hand)` across ALL `(M, F)` builds (`0` wrist pokes!)."""
    if g01.data.shape_keys is None or b_master.data.shape_keys is None:
        return
    sp_x = float(jpos['pelvis'].x)
    b_master.data.calc_loop_triangles()
    b_all_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw = b_master.matrix_world
    g_kbs, b_kbs = g01.data.shape_keys.key_blocks, b_master.data.shape_keys.key_blocks
    n_gv = len(g01.data.vertices)
    vg_lip_g = g01.vertex_groups.get('lip_return')
    lip_set_g = {v.index for v in g01.data.vertices if vg_lip_g and any(g.group == vg_lip_g.index and g.weight > 0.1 for g in v.groups)}
    for bname in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        gkb = g_kbs.get(bname)
        if gkb is None:
            continue
        bkb = b_kbs.get(bname)
        if bkb is None and bname == 'M050_F100':
            kb0, kb1 = b_kbs.get('M000_F100'), b_kbs.get('M100_F100')
            if kb0 is None or kb1 is None:
                continue
            b_pts = np.array([(b_mw @ (0.5 * (kb0.data[i].co + kb1.data[i].co)))[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        elif bkb is not None:
            b_pts = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        else:
            continue
        for sd in ('l', 'r'):
            is_l = sd == 'l'
            p_la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
            p_ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
            ax = p_ha - p_la
            sl2 = max(float(np.dot(ax, ax)), 1e-6)
            bv_s = {
                i for i in range(len(b_pts))
                if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.24
                and 0.38 <= float(np.dot(b_pts[i] - p_la, ax) / sl2) <= 1.06
            }
            b_tris = [t for t in b_all_tris if t[0] in bv_s or t[1] in bv_s or t[2] in bv_s]
            if not b_tris:
                continue
            bvh_arm = BVHTree.FromPolygons(b_pts.tolist(), b_tris, all_triangles=True)
            for vi in range(n_gv):
                pt = np.array(gkb.data[vi].co[:], dtype=np.float64)
                if ((pt[0] >= sp_x) != is_l) or abs(pt[0] - sp_x) < 0.26:
                    continue
                u = float(np.dot(pt - p_la, ax) / sl2)
                if u < 0.45 or u > 1.05:
                    continue
                cp = p_la + ax * min(max(u, 0.0), 1.0)
                rv = pt - cp
                rn = float(np.linalg.norm(rv))
                if rn < 1e-4:
                    continue
                rdir = rv / rn
                is_lip = (cuff_lip_v0 <= vi < cuff_lip_v1) or (vi in lip_set_g)
                # Taper distal cuff clearance safely (`9.0 mm` outer / `4.5 mm` inner lip -> 0 bare wrist skin notches in RelaxedStand or Mutable!)
                wt_d = min(max((u - 0.72) / 0.14, 0.0), 1.0)
                outer_clr = min_clr * (1.0 - wt_d) + 0.0090 * wt_d
                req_clr = 0.0045 if is_lip else outer_clr
                hs = bvh_arm.ray_cast((cp + rdir * 0.095).tolist(), (-rdir).tolist(), 0.095)
                r_req, r_snug = rn, rn
                if hs[0] is not None:
                    r_sk = float(np.dot(np.array(hs[0][:], dtype=np.float64) - cp, rdir))
                    r_req = max(r_req, r_sk + req_clr)
                    # Smoothly cinch loose distal cuff rim cleanly to `9.2 mm` outside wrist (0 wrist skin poke notches!)
                    if u > 0.62:
                        ws = min(max((u - 0.62) / 0.20, 0.0), 1.0)
                        ws = ws * ws * (3.0 - 2.0 * ws)
                        r_cap = r_sk + (0.0045 if is_lip else 0.0092)
                        r_snug = rn * (1.0 - ws) + min(rn, r_cap) * ws
                lb, nb, _, db = bvh_arm.find_nearest(pt.tolist())
                if lb is not None and nb is not None and db < 0.028:
                    lp, nv = np.array(lb[:], dtype=np.float64), np.array(nb[:], dtype=np.float64)
                    nv /= max(float(np.linalg.norm(nv)), 1e-8)
                    if float(np.dot(pt - lp, nv)) < req_clr:
                        cand = lp + nv * req_clr
                        r_req = max(r_req, float(np.linalg.norm(cand - cp)))
                r_final = max(r_snug, r_req)
                if abs(r_final - rn) > 1e-5:
                    new_v = Vector((cp + rdir * r_final).tolist())
                    gkb.data[vi].co = new_v
                    if bname == 'Basis':
                        g01.data.vertices[vi].co = new_v
    g01.data.update()


def fair_g02_shoulders_and_sculpt_3d_quilt(g02, orm_path_str: str, jpos: dict, hw2_v0: int | None = None) -> None:
    """Fair `g02` upper collar/shoulder rims (`0` sawtooth!), sculpt 3D quilting, & seat `hw_2` side buckles proud."""
    ua_z = float(jpos['upperarm_l'].z)
    pel_z = float(jpos['pelvis'].z)
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['spine_03'].y)
    v_lim = hw2_v0 if (hw2_v0 is not None and 0 < hw2_v0 < len(g02.data.vertices)) else len(g02.data.vertices)
    bm = bmesh.new()
    bm.from_mesh(g02.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    # Smooth ONLY cloth/trim shoulder & collar vertices (`< v_lim`) gently — preserving continuous rolled leather binding!
    sh_vs = [v for v in bm.verts if v.index < v_lim and float(v.co.z) > ua_z - 0.030 and not v.is_boundary]
    for _ in range(8):
        bmesh.ops.smooth_vert(bm, verts=sh_vs, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Tangentially fair ALL upper boundary rims (collar + armholes) and level tiny bottom-center placket notch!
    top_rim = [v for v in bm.verts if v.index < v_lim and v.is_boundary and float(v.co.z) > ua_z - 0.065]
    for _ in range(12):
        nxt_r: dict[int, Vector] = {}
        for rv in top_rim:
            nbs_r = [e.other_vert(rv) for e in rv.link_edges if e.is_boundary and e.other_vert(rv).index < v_lim]
            if len(nbs_r) == 2:
                nxt_r[rv.index] = rv.co.lerp(0.5 * (nbs_r[0].co + nbs_r[1].co), 0.55)
        for ri, rco in nxt_r.items():
            bm.verts[ri].co = rco
    # Level bottom-center placket hem (`|x| < 0.048, z < pel_z + 0.09`) so 0 bottom placket V-notch survives!
    hem_z = [float(v.co.z) for v in bm.verts if v.index < v_lim and v.is_boundary and float(v.co.z) < pel_z + 0.12 and 0.05 < abs(float(v.co.x) - sp_x) < 0.14]
    if hem_z:
        z_lvl = float(np.median(hem_z))
        for v in bm.verts:
            if v.index < v_lim and float(v.co.z) < z_lvl + 0.025 and abs(float(v.co.x) - sp_x) < 0.048 and float(v.co.y) < sp_y:
                w_h = min(max((z_lvl + 0.025 - float(v.co.z)) / 0.025, 0.0), 1.0)
                v.co.z = float(v.co.z) * (1.0 - 0.75 * w_h) + z_lvl * (0.75 * w_h)
    bm.normal_update()
    # Apply subtle 2.0 mm 3D diamond quilting displacement from `T_g02_ORM.png` AO on `Slot 0` front/back torso!
    orm_p = Path(orm_path_str)
    if orm_p.is_file() and g02.data.uv_layers:
        im = bpy.data.images.load(str(orm_p), check_existing=False)
        im.colorspace_settings.name = 'Non-Color'
        w, h = im.size[0], im.size[1]
        px = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        ao = px.reshape(h, w, 4)[:, :, 0]
        blur = ao.copy()
        for _ in range(4):
            blur = 0.25 * (np.roll(blur, 1, 0) + np.roll(blur, -1, 0) + np.roll(blur, 1, 1) + np.roll(blur, -1, 1))
        hp = np.clip((ao - blur) / 0.14, -1.0, 1.0)
        uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.active
        s0_acc = np.zeros(len(bm.verts), dtype=np.float64)
        s0_cnt = np.zeros(len(bm.verts), dtype=np.int32)
        for f in bm.faces:
            if f.material_index != 0:
                continue
            for lp in f.loops:
                if lp.vert.index < v_lim:
                    uu, vv = float(lp[uv_l].uv.x), float(lp[uv_l].uv.y)
                    if vv <= 0.74:
                        xi, yi = int(np.clip(round(uu * (w - 1)), 0, w - 1)), int(np.clip(round(vv * (h - 1)), 0, h - 1))
                        s0_acc[lp.vert.index] += float(hp[yi, xi])
                        s0_cnt[lp.vert.index] += 1
        base_co = [v.co.copy() for v in bm.verts]
        for vi, bv in enumerate(bm.verts):
            if vi < v_lim and s0_cnt[vi] > 0 and not bv.is_boundary and (pel_z + 0.035) < float(bv.co.z) < (ua_z - 0.030):
                bv.co += bv.normal * (0.0022 * float(s0_acc[vi] / s0_cnt[vi]))
        bm.normal_update()
        deltas = [bm.verts[i].co - base_co[i] for i in range(len(bm.verts))]
        bm.to_mesh(g02.data)
        bm.free()
        if g02.data.shape_keys is not None:
            for kb in g02.data.shape_keys.key_blocks:
                for i, dv in enumerate(deltas):
                    kb.data[i].co = g02.data.vertices[i].co.copy() if kb.name == 'Basis' else (kb.data[i].co + dv)
    else:
        bm.to_mesh(g02.data)
        bm.free()
    # Seat `hw_2` side-waist straps/buckles FLUSH (`+2.4 mm` along nearest surface normal -> 0 floating tabs, 0 buried buckles!)
    if v_lim < len(g02.data.vertices) and g02.data.shape_keys is not None:
        g02.data.calc_loop_triangles()
        body_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in g02.data.loop_triangles if lt.vertices[0] < v_lim and lt.vertices[1] < v_lim and lt.vertices[2] < v_lim]
        if body_tris:
            for kb in g02.data.shape_keys.key_blocks:
                bpts = [kb.data[i].co[:] for i in range(len(g02.data.vertices))]
                bvh_v = BVHTree.FromPolygons(bpts, body_tris, all_triangles=True)
                for vi in range(v_lim, len(g02.data.vertices)):
                    p = kb.data[vi].co
                    loc_v, nrm_v, _, d_v = bvh_v.find_nearest(p[:])
                    if loc_v is None or nrm_v is None or d_v > 0.085:
                        continue
                    nrm_u = nrm_v.normalized()
                    if float(nrm_u.dot(Vector((float(loc_v.x) - sp_x, float(loc_v.y) - sp_y, 0.0)))) < 0.0:
                        nrm_u = -nrm_u
                    sd_v = float((p - loc_v).dot(nrm_u))
                    # Seat side waist straps & brass buckles (`|x| > 0.09`) proudly `+10.5..14.5 mm` OUTSIDE 3D quilting pillows (visible Front & Back!)
                    is_side = abs(float(p.x) - sp_x) > 0.09
                    tgt_clr = 0.0105 if is_side else 0.0035
                    max_clr = 0.0145 if is_side else 0.0065
                    if sd_v < tgt_clr or (is_side and sd_v > max_clr):
                        new_p = loc_v + nrm_u * min(max(sd_v, tgt_clr), max_clr)
                        kb.data[vi].co = new_p
                        if kb.name == 'Basis':
                            g02.data.vertices[vi].co = new_p
    g02.data.update()
