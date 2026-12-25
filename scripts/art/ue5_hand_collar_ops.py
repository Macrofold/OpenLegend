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

import math
from pathlib import Path
import bmesh, bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def align_donor_hand_scale_to_body(outer_obj, b_posed, jpos: dict) -> None:
    """Rigidly register (3D translate + axial scale) each sculpted donor hand onto `b_posed`'s exact hand pose."""
    sp_x, b_mw = float(jpos['pelvis'].x), b_posed.matrix_world
    b_pts = np.array([(b_mw @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    g_pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
        ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la; ax_l = max(float(np.linalg.norm(ax)), 1e-4); ax_u = ax / ax_l
        side_b = ((b_pts[:, 0] >= sp_x) == is_l) & (np.abs(b_pts[:, 0] - sp_x) > 0.36)
        side_g = ((g_pts[:, 0] >= sp_x) == is_l) & (np.abs(g_pts[:, 0] - sp_x) > 0.36)
        b_mask = side_b & (((b_pts - ha[None, :]) @ ax_u) > 0.005)
        g_mask = side_g & (((g_pts - ha[None, :]) @ ax_u) > 0.005)
        if not np.any(b_mask) or not np.any(g_mask):
            continue
        # 1) Measure exact 3D hand-center shift (perpendicular + Z alignment onto bare palm & fingers!)
        bh_pts, gh_pts = b_pts[b_mask], g_pts[g_mask]
        b_ctr = 0.5 * (bh_pts.min(axis=0) + bh_pts.max(axis=0))
        g_ctr = 0.5 * (gh_pts.min(axis=0) + gh_pts.max(axis=0))
        d_hand = b_ctr - g_ctr
        # Also align wrist collar (`u_fa in [0.65..0.92]`) cleanly to bare wrist center
        bw_m = side_b & (np.abs(((b_pts - la[None, :]) @ ax_u) / ax_l - 0.85) < 0.12)
        gw_m = side_g & (np.abs(((g_pts - la[None, :]) @ ax_u) / ax_l - 0.85) < 0.12)
        d_wrist = (b_pts[bw_m].mean(axis=0) - g_pts[gw_m].mean(axis=0)) if (np.any(bw_m) and np.any(gw_m)) else d_hand * 0.65
        for vi in np.flatnonzero(side_g):
            u_fa = float(np.dot(g_pts[vi] - la, ax) / (ax_l * ax_l))
            t_w = min(max((u_fa - 0.25) / 0.55, 0.0), 1.0)
            w_w = t_w * t_w * (3.0 - 2.0 * t_w)
            t_h = min(max((u_fa - 0.82) / 0.24, 0.0), 1.0)
            w_h = t_h * t_h * (3.0 - 2.0 * t_h)
            g_pts[vi] += d_wrist * w_w * (1.0 - w_h) + d_hand * w_h
        # 2) Match axial fingertip reach + gentle cross-sectional ease around `ha`
        gh_pts2 = g_pts[g_mask]
        b_len = float(np.percentile((bh_pts - ha[None, :]) @ ax_u, 99.5))
        g_len = float(np.percentile((gh_pts2 - ha[None, :]) @ ax_u, 99.5))
        if g_len >= 0.06 and b_len >= 0.06:
            sc_ax = float(np.clip((b_len + 0.004) / g_len, 0.85, 1.05))
            b_perp = np.linalg.norm((bh_pts - ha[None, :]) - np.outer((bh_pts - ha[None, :]) @ ax_u, ax_u), axis=1)
            g_perp = np.linalg.norm((gh_pts2 - ha[None, :]) - np.outer((gh_pts2 - ha[None, :]) @ ax_u, ax_u), axis=1)
            sc_rad = float(np.clip((float(np.percentile(b_perp, 95)) + 0.003) / max(float(np.percentile(g_perp, 95)), 0.02), 0.96, 1.06))
            for vi in np.flatnonzero(side_g):
                u_fa = float(np.dot(g_pts[vi] - la, ax) / (ax_l * ax_l))
                if u_fa > 0.82:
                    w = min(max((u_fa - 0.82) / 0.22, 0.0), 1.0)
                    w = w * w * (3.0 - 2.0 * w)
                    rel = g_pts[vi] - ha
                    rel_ax = float(np.dot(rel, ax_u)) * ax_u
                    rel_p = rel - rel_ax
                    g_pts[vi] = ha + rel_ax * (1.0 + (sc_ax - 1.0) * w) + rel_p * (1.0 + (sc_rad - 1.0) * w)
    for i, v in enumerate(outer_obj.data.vertices):
        v.co = Vector(g_pts[i].tolist())
    outer_obj.data.update()


def _subdivide_coarse_hand_edges(outer_obj, jpos: dict, *, max_edge_m: float = 0.011, u_min: float = 0.86, skip_verts: set[int] | None = None) -> int:
    """Subdivide sparse >11 mm palm/thumb donor triangles in-place (preserves 100% UVs, islands & weights)."""
    sp_x, added = float(jpos['pelvis'].x), 0
    for _ in range(2):
        bm = bmesh.new(); bm.from_mesh(outer_obj.data); bm.verts.ensure_lookup_table()
        long_edges = []
        for e in bm.edges:
            if skip_verts and (e.verts[0].index in skip_verts or e.verts[1].index in skip_verts): continue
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
    jpos: dict, adj: list[list[int]], *, min_clr: float, passes: int = 4, skip_verts: set[int] | None = None,
) -> int:
    """Guarantee ZERO bare hand/palm/thumb skin pokes outside glove/gauntlet shell without gluing thumb to 4 fingers."""
    sp_x = float(jpos['pelvis'].x)
    b_hand_side: dict[str, list[int]] = {'l': [], 'r': []}
    g_hand_side: dict[str, list[int]] = {'l': [], 'r': []}
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la, ha = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64), np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la; sl2 = max(float(np.dot(ax, ax)), 1e-6)
        b_hand_side[sd] = [i for i in range(len(b_pts)) if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.34 and float(np.dot(b_pts[i] - la, ax) / sl2) >= 0.66]
        g_hand_side[sd] = [i for i in range(len(g_pts)) if ((g_pts[i, 0] >= sp_x) == is_l) and abs(g_pts[i, 0] - sp_x) > 0.34 and float(np.dot(g_pts[i] - la, ax) / sl2) >= 0.62]
    exposed_last, rad_cap, clr_t = 0, 0.024, min_clr + 0.0016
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
                # When bare palm/MCP skin (`bf is None`) pokes out, allow ANY same-normal leather/MCP vertex over it
                # (never dorsal steel thanks to `same_side`), fixing MCP palm crease pokes without gluing fingers!
                fam_ok = np.array([(gf == bf or gf is None) for gf in gh_fam], dtype=bool) if bf is not None else np.ones(len(gh_fam), dtype=bool)
                sel = np.where((dists < rad_cap) & fam_ok & same_side)[0]
                if len(sel) == 0: sel = np.where((dists < 0.044) & fam_ok & ((gh_nrm @ nrm) > -0.15))[0]
                for si in sel:
                    need = clr_t - float(np.dot(gh_pts[si] - co, nrm))
                    if need > 0.0002:
                        w = max(1.0 - float(dists[si]) / max(rad_cap, 0.044), 0.14) ** 2
                        acc[si] += nrm * (need * w); wsum[si] += w
            for k, gi in enumerate(gh_ids):
                if wsum[k] > 1e-6 and not (skip_verts and gi in skip_verts):
                    g_pts[gi] += (acc[k] / wsum[k]) * 0.85; pushed_all.add(gi)
        if pushed_all and p_i < passes - 1:
            g_hand_set = (set(g_hand_side['l']) | set(g_hand_side['r'])) - (skip_verts or set())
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
    skip_verts: set[int] | None = None,
    enclose_bare_skin: bool = True,
) -> int:
    """Concentrically align and radially clear each 4K sculpted donor finger & palm around its exact 30-bone skeleton.

    When `preserve_hard_surface=True` (for rigid articulated steel gauntlets `p01`), caps lateral finger shift and palm
    inflation so crisp sculpted knuckle/finger steel plates stay intact instead of crumpling into bumpy claws.
    """
    # Subdivide ONLY truly coarse >18 mm palm triangles (keeps decimated 14k 30-bone hands inside <= 15,000 tri budget!)
    _subdivide_coarse_hand_edges(outer_obj, jpos, max_edge_m=0.018, u_min=0.84)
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
    g_pts_orig = g_pts.copy()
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

            fm_clr = min_clr + ((0.0018 if fm == 'thumb' else 0.0014) if preserve_hard_surface else (0.0022 if fm == 'thumb' else 0.0014))
            # Step 1: Smoothly center the donor finger laterally onto the skeleton bone axis (0 knuckle crease kink!)
            distal_b = b_pts[bv_ids][b_proj > 0.20 * b_tip_u]
            distal_g = g_pts[gv_ids][g_proj > 0.20 * b_tip_u]
            if len(distal_b) >= 6 and len(distal_g) >= 6:
                d_mean = distal_b.mean(axis=0) - distal_g.mean(axis=0)
                d_perp = d_mean - ax_u * float(np.dot(d_mean, ax_u))
                d_norm = float(np.linalg.norm(d_perp))
                max_shift = (0.016 if fm == 'thumb' else 0.012) if (not enclose_bare_skin) else ((0.042 if fm == 'thumb' else 0.032) if preserve_hard_surface else (0.048 if fm == 'thumb' else 0.036))
                if d_norm > max_shift:
                    d_perp = d_perp * (max_shift / d_norm)
                gv_set0 = set(gv_ids)
                seam_0 = {vi for vi in gv_ids if any(g_fam[nb] not in (None, fm) for nb in adj[vi])}
                seam_1 = {nb for vi in seam_0 for nb in adj[vi] if nb in gv_set0} - seam_0
                for vi in gv_ids:
                    u_v = float(np.dot(g_pts[vi] - p_base, ax_u))
                    w_lat = min(max((u_v + 0.002) / max(0.55 * b_tip_u, 0.020), 0.0), 1.0)
                    w_lat = w_lat * w_lat * (3.0 - 2.0 * w_lat) * (0.0 if vi in seam_0 else (0.35 if vi in seam_1 else 1.0))
                    g_pts[vi] += d_perp * w_lat

            # Step 2: Ensure axial fingertip reach extends past the body fingernail, AND cap outlier spikes <= +5.5 mm past tip!
            need_ax = (b_tip_u + (0.0030 if not enclose_bare_skin else (fm_clr + 0.0025))) - g_tip_u
            if need_ax > 0.0005:
                need_ax = min(need_ax, 0.014 if not enclose_bare_skin else 0.028)
                for vi in gv_ids:
                    u_v = float(np.dot(g_pts[vi] - p_base, ax_u))
                    w_ax = min(max((u_v - 0.15 * b_tip_u) / max(0.75 * b_tip_u, 0.015), 0.0), 1.0)
                    g_pts[vi] += ax_u * (need_ax * w_ax)
            u_cap = b_tip_u + fm_clr + 0.0055
            for vi in gv_ids:
                u_v = float(np.dot(g_pts[vi] - p_base, ax_u))
                if u_v > u_cap:
                    g_pts[vi] -= ax_u * (u_v - u_cap)
            if not enclose_bare_skin:
                continue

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
        if not enclose_bare_skin:
            continue
        j_la, j_hd = jpos.get(f'lowerarm_{side}'), jpos.get(f'hand_{side}')
        j_m1, j_t1 = jpos.get(f'middle_01_{side}'), jpos.get(f'thumb_01_{side}')
        if j_la is not None and j_hd is not None and j_m1 is not None:
            p_la, p_hd, p_m1 = np.array(j_la[:], dtype=np.float64), np.array(j_hd[:], dtype=np.float64), np.array(j_m1[:], dtype=np.float64)
            ax_fa = p_hd - p_la
            fa_l2 = max(float(np.dot(ax_fa, ax_fa)), 1e-6)
            p_ctr = 0.5 * (p_hd + p_m1)
            palm_bv = {
                i for i in range(len(b_pts))
                if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.34
                and float(np.dot(b_pts[i] - p_la, ax_fa) / fa_l2) >= 0.68
            }
            palm_btris = [t for t in b_all_tris if t[0] in palm_bv or t[1] in palm_bv or t[2] in palm_bv]
            palm_gv = [
                i for i in range(n_gv)
                if ((g_pts[i, 0] >= sp_x) == is_l) and abs(g_pts[i, 0] - sp_x) > 0.34
                and float(np.dot(g_pts[i] - p_la, ax_fa) / fa_l2) >= 0.64
                and (g_fam[i] is None or g_fam[i] == 'thumb')
            ]
            if palm_btris and palm_gv:
                bvh_p = BVHTree.FromPolygons(b_pts.tolist(), palm_btris, all_triangles=True)
                palm_clr = min_clr + (0.0030 if preserve_hard_surface else 0.0034)
                for _ in range(2 if preserve_hard_surface else 3):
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

    # Step 4b: Smooth ONLY the fitting displacement delta (`g_pts - g_pts_orig`) across knuckle/finger-root seams
    # so 4K sculpted stitches & steel lames stay crisp while shear crumples vanish completely!
    hand_sm_ids = [i for i in range(n_gv) if abs(g_pts_orig[i, 0] - sp_x) > 0.36]
    if hand_sm_ids:
        hand_sm_set = set(hand_sm_ids)
        delta_h = g_pts - g_pts_orig
        for _ in range(4 if not preserve_hard_surface else 2):
            nxt_d = delta_h.copy()
            for vi in hand_sm_ids:
                nbs = [nb for nb in adj[vi] if nb in hand_sm_set]
                if nbs:
                    nxt_d[vi] = 0.55 * delta_h[vi] + 0.45 * delta_h[nbs].mean(axis=0)
            delta_h = nxt_d
        g_pts[hand_sm_ids] = g_pts_orig[hand_sm_ids] + delta_h[hand_sm_ids]

    # Step 5: Direct reverse skin-enclosure guarantee across distal hand (only when bare hand is NOT clipped by Mutable ClipProxy!)
    if enclose_bare_skin:
        _reverse_enclose_hand_skin(g_pts, g_all_tris, g_fam, b_pts, b_nrms, b_fam, jpos, adj, min_clr=min_clr + 0.0022, passes=6, skip_verts=skip_verts)
    _cap_fingertips_distal(g_pts, b_pts, g_fam, b_fam, jpos, sp_x, min_clr)
    for i, v in enumerate(outer_obj.data.vertices): v.co = Vector(g_pts[i].tolist())
    outer_obj.data.update()
    return sum(1 for vg in outer_obj.vertex_groups if any(vg.name.lower().startswith(f + '_') for f in fams))


def _cap_fingertips_distal(g_pts: np.ndarray, b_pts: np.ndarray, g_fam: list, b_fam: list, jpos: dict, sp_x: float, min_clr: float) -> None:
    """Clamp distal finger-tip vertices cleanly to bare fingertip + `min_clr + 4.2 mm` across Basis & morphs (0 needle claws!)."""
    for side in ('l', 'r'):
        is_l = side == 'l'
        for fm in ('thumb', 'index', 'middle', 'ring', 'pinky'):
            j1 = jpos.get(f'thumb_02_{side}') if fm == 'thumb' else jpos.get(f'{fm}_01_{side}')
            j3 = jpos.get(f'{fm}_03_{side}')
            if j1 is None or j3 is None: continue
            gv_f = [i for i in range(len(g_pts)) if g_fam[i] == fm and ((g_pts[i, 0] >= sp_x) == is_l)]
            bv_f = [i for i in range(len(b_pts)) if b_fam[i] == fm and ((b_pts[i, 0] >= sp_x) == is_l)]
            if len(gv_f) < 8 or len(bv_f) < 8: continue
            p_b = np.array(j1[:], dtype=np.float64); ax_f = np.array(j3[:], dtype=np.float64) - p_b
            ax_l = max(float(np.linalg.norm(ax_f)), 1e-4); ax_u = ax_f / ax_l
            u_lim = float(np.percentile((b_pts[bv_f] - p_b[None, :]) @ ax_u, 99.5)) + min_clr + (0.0015 if fm == 'thumb' else 0.0042)
            bp_f = b_pts[bv_f]
            for vi in gv_f:
                if (u_v := float(np.dot(g_pts[vi] - p_b, ax_u))) > u_lim: g_pts[vi] -= ax_u * (u_v - u_lim)
                if fm == 'thumb' and u_v > 0.70 * ax_l:
                    dv = g_pts[vi] - bp_f[int(np.argmin(np.sum((bp_f - g_pts[vi][None, :]) ** 2, axis=1)))]
                    if (dn := float(np.linalg.norm(dv))) > min_clr + 0.0038: g_pts[vi] -= dv * (1.0 - (min_clr + 0.0038) / dn)


def clear_hand_morphs_all_builds(outer_obj, b_master, jpos: dict, *, min_clr: float = 0.0042, skip_verts: set[int] | None = None) -> None:
    """Enforce zero exposed palm/thumb/finger skin across ALL `(M, F)` shape keys on 30-bone gloves & gauntlets."""
    if outer_obj.data.shape_keys is None or b_master.data.shape_keys is None: return
    fams = ('thumb', 'index', 'middle', 'ring', 'pinky')
    g_vg = {vg.index: vg.name.lower() for vg in outer_obj.vertex_groups}
    b_vg = {vg.index: vg.name.lower() for vg in b_master.vertex_groups}
    def _dom_fam(v, vg_map: dict[int, str], min_w: float) -> str | None:
        best, bw = None, min_w
        for g in v.groups:
            nm = vg_map.get(g.group, '')
            for fm in fams:
                if nm.startswith(fm + '_') and 'metacarpal' not in nm and g.weight > bw: best, bw = fm, float(g.weight)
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
    import ue5_wardrobe_core as wc
    g_kbs = outer_obj.data.shape_keys.key_blocks
    b_kbs = b_master.data.shape_keys.key_blocks
    for bname in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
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
        _reverse_enclose_hand_skin(g_pts, g_all_tris, g_fam, b_pts, b_nrms, b_fam, jpos, adj, min_clr=min_clr, passes=3, skip_verts=skip_verts)
        _cap_fingertips_distal(g_pts, b_pts, g_fam, b_fam, jpos, float(jpos['pelvis'].x), min_clr)
        for i in range(len(outer_obj.data.vertices)):
            gkb.data[i].co = Vector(g_pts[i].tolist())
            if bname == 'Basis':
                outer_obj.data.vertices[i].co = Vector(g_pts[i].tolist())
    outer_obj.data.update()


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
        # ZERO green blotches bleeding through front brown leather neckline (`r2_4_a01_cu.png`)!
        in_throat_v = float(p0.y) < sp_y - 0.01 and abs(float(p0.x) - sp_x) < 0.045 and float(p0.z) > nk_z - 0.018
        in_belt_backing = float(p0.z) < float(jpos['pelvis'].z) + 0.155 and float(p0.y) > sp_y + 0.025
        is_front = float(p0.y) < sp_y + 0.01
        z_stand = (nk_z - 0.016) if is_front else (nk_z - 0.045)
        x_stand = 0.072 if is_front else 0.155
        if in_throat_v or in_belt_backing or (float(p0.z) > z_stand and abs(float(p0.x) - sp_x) < x_stand):
            continue
        cand_vi.append(i)
    import ue5_wardrobe_core as wc_h
    for bname in dict.fromkeys(('Basis', *wc_h.CORNER_BUILDS)):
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
                float(p0_v.y) < sp_y + 0.165
                and (ua_z_c - 0.285) < float(p0_v.z) < (ua_z_c - 0.015)
                and (ua_x_c - 0.046) < abs(float(p0_v.x) - sp_x) < (ua_x_c + 0.210)
            )
            if in_armhole_band:
                ax_p0 = abs(float(p0_v.x) - sp_x)
                hf_a = bvh_o.ray_cast(Vector((pt.x, -0.55, pt.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                p_arm = pt.copy()
                if bvh_b is not None:
                    lb_a, nb_a, _, db_a = bvh_b.find_nearest(p_arm[:])
                    if lb_a is not None and nb_a is not None and db_a < 0.065:
                        sd_b = float((p_arm - lb_a).dot(nb_a))
                        if sd_b < 0.0065 or sd_b > 0.0105:
                            p_arm = lb_a + nb_a * 0.0068
                if ax_p0 < ua_x_c - 0.018:
                    # Strictly inside brown chestplate: tuck behind leather (`+5.5 mm`) so zero olive teeth poke chest!
                    if hf_a is not None and float(pt.y) < float(hf_a.y) + 0.0055:
                        p_arm = Vector((pt.x, float(hf_a.y) + 0.0055, pt.z))
                elif ax_p0 < ua_x_c + 0.004:
                    # Smooth C1 bridge across armhole rim -> ZERO black armpit gap on M000-F000 & ZERO skin dot on DeepSquat!
                    t_br = (ax_p0 - (ua_x_c - 0.018)) / 0.022
                    w_br = t_br * t_br * (3.0 - 2.0 * t_br)
                    p_ch = Vector((pt.x, max(float(pt.y), float(hf_a.y) + 0.0045), pt.z)) if hf_a is not None else p_arm
                    p_arm = p_ch.lerp(p_arm, w_br)
                kb.data[vi].co = p_arm
                if bname == 'Basis':
                    torso_obj.data.vertices[vi].co = p_arm.copy()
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
                is_covered_chest = float(p0_v.y) < sp_y - 0.01 and abs(float(p0_v.x) - sp_x) < 0.185 and float(p0_v.z) < nk_z - 0.048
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
    # Relax any sub-millimeter collapsed `o_under` armpit vertices (prevents 0.18 mm sliver edges spiking overhead stretch!)
    adj_u: dict[int, list[int]] = {}
    for e_u in torso_obj.data.edges:
        a, b = e_u.vertices[0], e_u.vertices[1]
        if a >= under_v_start and b >= under_v_start:
            adj_u.setdefault(a, []).append(b); adj_u.setdefault(b, []).append(a)
    for _ in range(3):
        for vi, nbs in adj_u.items():
            if len(nbs) >= 2 and abs(float(base_kb.data[vi].co.x) - sp_x) > ua_x_c - 0.03:
                avg_p = sum((base_kb.data[nb].co for nb in nbs), Vector()) / float(len(nbs))
                d_s = (avg_p - base_kb.data[vi].co) * 0.35
                for kb_s in kbs: kb_s.data[vi].co += d_s
                torso_obj.data.vertices[vi].co = base_kb.data[vi].co.copy()
    torso_obj.data.update()


def square_sleeve_cuffs(obj, jpos: dict[str, Vector], *, u_cut: float = 0.895) -> None:
    """Square slanted distal sleeve cuff openings perpendicular to forearm axis `(hand - lowerarm)` at `u_cut`."""
    sp_x = float(jpos['pelvis'].x)
    for v in obj.data.vertices:
        if abs(v.co.x - sp_x) < 0.28: continue
        side = 'l' if v.co.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']; ax = ha - la
        u = float((v.co - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if u > u_cut: v.co = (la + ax * u_cut) + (v.co - (la + ax * u))
    obj.data.update()


def clear_sabaton_dome_all_builds(legs, slot1_vs: set[int], b_master, jpos: dict, *, min_clr: float = 0.0105) -> None:
    """Guarantee forged steel sabaton dorsal instep & toe dome clears bare foot/toe skin `+10.5 mm` across ALL 9 builds."""
    import ue5_wardrobe_core as wc
    if legs.data.shape_keys is None or b_master.data.shape_keys is None or not slot1_vs: return
    b_mw = b_master.matrix_world; b_master.data.calc_loop_triangles()
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    base_l = legs.data.shape_keys.key_blocks['Basis']
    adj: list[list[int]] = [[] for _ in range(len(legs.data.vertices))]
    for e in legs.data.edges:
        if e.vertices[0] in slot1_vs and e.vertices[1] in slot1_vs:
            adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
    ca_z_s = 0.5 * (float(jpos['calf_l'].z) + float(jpos['calf_r'].z))
    ca_y_s = 0.5 * (float(jpos['calf_l'].y) + float(jpos['calf_r'].y))
    dome_vs = [
        vi for vi in range(len(legs.data.vertices))
        if (vi in slot1_vs and float(base_l.data[vi].co.z) >= 0.012)
        or (vi not in slot1_vs and 0.12 < float(base_l.data[vi].co.z) < (ca_z_s - 0.08) and float(base_l.data[vi].co.y) < ca_y_s - 0.015)
    ]
    for bn in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        if (kb_l := legs.data.shape_keys.key_blocks.get(bn)) is None: continue
        bkb = b_master.data.shape_keys.key_blocks.get(bn) if bn != 'Basis' else None
        b_pts_k = [(b_mw @ pt.co)[:] for pt in (bkb.data if bkb is not None else b_master.data.vertices)]
        bvh_b = BVHTree.FromPolygons(b_pts_k, b_tris, all_triangles=True)
        # Measure each foot's true rear-most Achilles/heel bulb Y (`z in 0.030..0.065` & `0.105..0.140`) so we bridge
        # straight across the anatomical Achilles pinch (`z = 0.075..0.105`) as a solid forged-steel heel cup (ZERO
        # concave rear-heel pinch or orange Achilles dot in `r2_4_back.png`!)
        sp_xs = float(jpos['pelvis'].x)
        heel_env: dict[str, tuple[float, float]] = {}
        for sd_h in ('l', 'r'):
            is_lh = sd_h == 'l'
            ys_lo = [p[1] for p in b_pts_k if ((p[0] >= sp_xs) == is_lh) and 0.028 <= p[2] <= 0.068]
            ys_hi = [p[1] for p in b_pts_k if ((p[0] >= sp_xs) == is_lh) and 0.105 <= p[2] <= 0.145]
            y_lo = (max(ys_lo) + min_clr + 0.0085) if ys_lo else (float(jpos['foot_l'].y) + 0.038)
            y_hi = (max(ys_hi) + min_clr + 0.0085) if ys_hi else (float(jpos['foot_l'].y) + 0.028)
            heel_env[sd_h] = (y_lo, y_hi)

        def _min_heel_y(px: float, pz: float) -> float:
            ylo, yhi = heel_env['l' if px >= sp_xs else 'r']
            t_hz = min(max((pz - 0.050) / 0.075, 0.0), 1.0)
            return ylo * (1.0 - t_hz) + yhi * t_hz

        for _ in range(2):
            for vi in dome_vs:
                p = kb_l.data[vi].co; loc, nrm, _, dist = bvh_b.find_nearest(p[:])
                if loc is not None and nrm is not None and dist < 0.045 and (sd := float((p - loc).dot(nrm))) < min_clr:
                    p = p + nrm * min(min_clr - sd + 0.0005, 0.024); p.z = max(0.008, float(p.z)); kb_l.data[vi].co = p
                # Rear `+Y` forged-steel heel cup envelope (`0.012 <= z <= 0.148`, `y > foot_y - 0.018`): bridges straight
                # across the concave Achilles pinch (`z = 0.075..0.105`) -> ZERO bare heel dots in `r2_4_back.png`!
                if vi in slot1_vs and 0.012 <= float(p.z) <= 0.148 and float(p.y) > float(jpos['foot_l'].y) - 0.018:
                    hb_r = bvh_b.ray_cast((float(p.x), float(p.y) + 0.16, float(p.z)), (0.0, -1.0, 0.0), 0.24)[0]
                    y_req = (float(hb_r.y) + min_clr + 0.0075) if hb_r is not None else float(p.y)
                    if 0.045 <= float(p.z) <= 0.128 and float(p.y) > float(jpos['foot_l'].y) + 0.008:
                        # Taper bridge envelope smoothly across rear-heel width so lateral ankle edges stay sleek
                        ft_x = float(jpos['foot_l' if float(p.x) >= sp_xs else 'foot_r'].x)
                        wx_h = max(0.0, 1.0 - (abs(float(p.x) - ft_x) / 0.048) ** 2)
                        y_req = max(y_req, float(p.y) * (1.0 - wx_h) + _min_heel_y(float(p.x), float(p.z)) * wx_h)
                    if float(p.y) < y_req:
                        kb_l.data[vi].co.y = y_req
                # Direct front `-Y` lower-shin raycast on Slot 0 greaves (`0.12 <= z <= 0.34`): `+19.5 mm` clears `DeepSquat` tibia sliver!
                elif vi not in slot1_vs and 0.120 <= float(p.z) <= 0.340 and float(p.y) < ca_y_s - 0.005:
                    hb_f = bvh_b.ray_cast((float(p.x), float(p.y) - 0.16, float(p.z)), (0.0, 1.0, 0.0), 0.24)[0]
                    if hb_f is not None and float(p.y) > float(hb_f.y) - (min_clr + 0.0085):
                        kb_l.data[vi].co.y = float(hb_f.y) - (min_clr + 0.0085)
            for _sm_s in range(3):
                snap = {vi: kb_l.data[vi].co.copy() for vi in dome_vs}
                for vi in dome_vs:
                    if (nb_d := [snap[nb] for nb in adj[vi] if nb in snap]):
                        kb_l.data[vi].co = snap[vi].lerp(sum(nb_d, Vector()) / float(len(nb_d)), 0.25); kb_l.data[vi].co.z = max(0.006, float(kb_l.data[vi].co.z))
        for vi in dome_vs:
            p = kb_l.data[vi].co; loc, nrm, _, dist = bvh_b.find_nearest(p[:])
            if loc is not None and nrm is not None and dist < 0.045 and float((p - loc).dot(nrm)) < min_clr:
                kb_l.data[vi].co = p + nrm * min(min_clr - float((p - loc).dot(nrm)), 0.024)
            if vi in slot1_vs and 0.012 <= float(kb_l.data[vi].co.z) <= 0.148 and float(kb_l.data[vi].co.y) > float(jpos['foot_l'].y) - 0.018:
                px_f, py_f, pz_f = float(kb_l.data[vi].co.x), float(kb_l.data[vi].co.y), float(kb_l.data[vi].co.z)
                hb_r = bvh_b.ray_cast((px_f, py_f + 0.16, pz_f), (0.0, -1.0, 0.0), 0.24)[0]
                y_req = (float(hb_r.y) + min_clr + 0.0075) if hb_r is not None else py_f
                if 0.045 <= pz_f <= 0.128 and py_f > float(jpos['foot_l'].y) + 0.008:
                    ft_x = float(jpos['foot_l' if px_f >= sp_xs else 'foot_r'].x)
                    wx_h = max(0.0, 1.0 - (abs(px_f - ft_x) / 0.048) ** 2)
                    y_req = max(y_req, py_f * (1.0 - wx_h) + _min_heel_y(px_f, pz_f) * wx_h)
                if py_f < y_req:
                    kb_l.data[vi].co.y = y_req
            elif vi not in slot1_vs and 0.120 <= float(kb_l.data[vi].co.z) <= 0.340 and float(kb_l.data[vi].co.y) < ca_y_s - 0.005:
                hb_f = bvh_b.ray_cast((float(kb_l.data[vi].co.x), float(kb_l.data[vi].co.y) - 0.16, float(kb_l.data[vi].co.z)), (0.0, 1.0, 0.0), 0.24)[0]
                if hb_f is not None and float(kb_l.data[vi].co.y) > float(hb_f.y) - (min_clr + 0.0085):
                    kb_l.data[vi].co.y = float(hb_f.y) - (min_clr + 0.0085)
            kb_l.data[vi].co.z = max(0.005, float(kb_l.data[vi].co.z))
            if bn == 'Basis': legs.data.vertices[vi].co = kb_l.data[vi].co.copy()
    legs.data.update()


