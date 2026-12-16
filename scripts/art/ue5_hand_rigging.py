#!/usr/bin/env python3
"""Topological 30-bone hand rigging, inner cuff plug removal & smooth forearm-cuff morph sizing.

Encoded learnings & invariants (`a01_gloves` & `p01_gauntlets` on locked `ue5-character-v2` 30-bone hands):
  - NEVER amputate sculpted 4K `gate1` hands (`a01_gloves` / `p01_gauntlets`) or substitute a single-pixel-UV
    body-hand copy. Preserve 100% of both intact 4K `gate1` hand meshes, quilted knuckle pads & steel lames.
  - Watertight Meshy hand donors carry closed internal forearm end-caps & deep inner cuff walls (`in_polys=1200..2400`).
    Strip ONLY strictly hidden deep-interior forearm plugs/walls while preserving the crisp open cuff rim lip.
  - Partition all 5 fingers (`thumb`, `index`, `middle`, `ring`, `pinky`) strictly by mesh topology (5-fingertip
    3-ring peak detection + optimal 1-to-1 skeleton bijection + multi-source geodesic Dijkstra) so Euclidean air
    proximity between `thumb` and `index` NEVER splits a finger or creates stretched 60 mm `FistClench30` shards.
  - Assign finger weights strictly within each vertex's own 3-phalanx bone chain (`fm_01`, `fm_02`, `fm_03` +
    `hand`/`fm_metacarpal` at MCP/inter-digital web saddles) with ZERO soft-tissue `_bulge`/`_side_inn` crumpling.
  - Size forearm cuffs smoothly/rigidly around the forearm bone axis across all 9 `(M, F)` builds with C1 smoothstep
    feathering into the hand (NEVER per-vertex `enforce_all_build_body_clearance` explosions creating bracer thorns).
"""
from __future__ import annotations

import heapq
import itertools
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

FAMS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def strip_forearm_inner_cuff_plugs(outer_obj, jpos: dict, *, u_max: float = 0.84) -> int:
    """Cleanly delete hidden closed inner forearm end-cap plugs & deep inner lining while preserving the rolled cuff rim."""
    sp_x = float(jpos['pelvis'].x)
    bm = bmesh.new()
    bm.from_mesh(outer_obj.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    u_min_side: dict[str, float] = {'l': 9.0, 'r': 9.0}
    for v in bm.verts:
        sd = 'l' if v.co.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        u = float((v.co - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if u < u_min_side[sd]:
            u_min_side[sd] = u
    drop_set: set[int] = set()
    for f in bm.faces:
        c = f.calc_center_median()
        sd = 'l' if c.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        u = float((c - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if not (0.02 < u < u_max): continue
        rn = float((c - (la + ax * min(max(u, 0.0), 1.0))).length)
        # Delete ONLY strictly deep-interior closed forearm end-cap disk (`rn < 0.034`, NEVER single-walled outer bracer!)
        if (abs(float(f.normal.dot(ax.normalized()))) > 0.62 and rn < 0.034 and u > u_min_side[sd] + 0.02) or (rn < 0.026 and u > u_min_side[sd] + 0.10):
            drop_set.add(f.index)
    # Absorb 1-2 face boundary slivers whose >=2 edges border deleted cap faces so UV island count stays <= 84!
    for _ in range(3):
        add_s = {f.index for f in bm.faces if f.index not in drop_set and sum(1 for e in f.edges if any(nf.index in drop_set for nf in e.link_faces)) >= 2}
        if not add_s: break
        drop_set |= add_s
    drop_faces = [bm.faces[i] for i in drop_set]
    n_drop = len(drop_faces)
    if drop_faces and n_drop < len(bm.faces) - 100:
        bmesh.ops.delete(bm, geom=drop_faces, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]): bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.faces.ensure_lookup_table()
        seen_c, comps_c = set(), []
        for f0 in bm.faces:
            if f0.index in seen_c: continue
            stk, cmp_f = [f0], []; seen_c.add(f0.index)
            while stk:
                cf = stk.pop(); cmp_f.append(cf)
                for ed in cf.edges:
                    for nf in ed.link_faces:
                        if nf.index not in seen_c: seen_c.add(nf.index); stk.append(nf)
            comps_c.append(cmp_f)
        if len(comps_c) > 2:
            comps_c.sort(key=len, reverse=True)
            sh_drop = [cf for cmp_f in comps_c[2:] if len(cmp_f) < 60 for cf in cmp_f]
            if sh_drop and len(sh_drop) < len(bm.faces) - 100:
                bmesh.ops.delete(bm, geom=sh_drop, context='FACES')
                if (lv2 := [v for v in bm.verts if not v.link_faces]): bmesh.ops.delete(bm, geom=lv2, context='VERTS')
                n_drop += len(sh_drop)
    bm.normal_update()
    bm.to_mesh(outer_obj.data)
    bm.free()
    outer_obj.data.update()
    return n_drop


def _finger_chains(jpos: dict, sd: str) -> dict[str, tuple[list[tuple[np.ndarray, np.ndarray]], float, np.ndarray]]:
    """Return `(segments, total_len, tip_pos)` for all 5 fingers on side `sd`."""
    out = {}
    for fm in FAMS:
        p1 = np.array(jpos[f'{fm}_01_{sd}'][:], dtype=np.float64)
        p2 = np.array(jpos[f'{fm}_02_{sd}'][:], dtype=np.float64)
        p3 = np.array(jpos[f'{fm}_03_{sd}'][:], dtype=np.float64)
        tip = p3 + (p3 - p2) * 0.92
        segs = [(p1, p2), (p2, p3), (p3, tip)]
        tot = sum(float(np.linalg.norm(b - a)) for a, b in segs)
        out[fm] = (segs, tot, tip)
    return out


def _proj_chain(pt: np.ndarray, segs: list[tuple[np.ndarray, np.ndarray]]) -> tuple[float, float]:
    """Return `(min_dist, continuous_phalanx_s in [0..3])` onto a 3-segment finger bone chain."""
    bd, bs = 1e9, 0.0
    for si, (a, b) in enumerate(segs):
        ab = b - a
        l2 = max(float(np.dot(ab, ab)), 1e-8)
        t = float(np.clip(np.dot(pt - a, ab) / l2, 0.0, 1.0))
        d = float(np.linalg.norm(pt - (a + ab * t)))
        if d < bd:
            bd, bs = d, si + t
    return bd, bs


def partition_fingers_topologically(
    outer_obj,
    jpos: dict,
    *,
    complete_distal: bool = True,
) -> tuple[list[str | None], list[float]]:
    """Partition all 5 finger tubes per hand via 5-peak fingertip bijection + multi-source geodesic Dijkstra."""
    n_v = len(outer_obj.data.vertices)
    pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
    adj: list[list[tuple[int, float]]] = [[] for _ in range(n_v)]
    for e in outer_obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        el = float(np.linalg.norm(pts[b] - pts[a]))
        adj[a].append((b, el))
        adj[b].append((a, el))
    sp_x = float(jpos['pelvis'].x)
    v_fam: list[str | None] = [None] * n_v
    v_gdist: list[float] = [1e9] * n_v

    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
        ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        m2 = np.array(jpos[f'middle_02_{sd}'][:], dtype=np.float64)
        ax_fa = ha - la
        fa_l2 = max(float(np.dot(ax_fa, ax_fa)), 1e-6)
        h_ax = m2 - ha
        h_ax /= max(float(np.linalg.norm(h_ax)), 1e-6)
        chains = _finger_chains(jpos, sd)

        hand_set = {
            i for i in range(n_v)
            if ((pts[i, 0] >= sp_x) == is_l) and abs(pts[i, 0] - sp_x) > 0.34
            and float(np.dot(pts[i] - la, ax_fa) / fa_l2) >= 0.88
        }
        cand_ids = [i for i in hand_set if float(np.dot(pts[i] - ha, h_ax)) > 0.045]
        dist_h = {i: float(np.linalg.norm(pts[i] - ha)) for i in cand_ids}
        # Find 4-ring local distance maxima from `hand_{sd}` then apply 18 mm NMS to isolate the exact 5 sculpted fingertips!
        raw_peaks = []
        for i in cand_ids:
            ring = {i}
            for _ in range(4):
                ring |= {nb for u in ring for nb, _ in adj[u] if nb in dist_h}
            if dist_h[i] >= max(dist_h[u] for u in ring) - 1e-6:
                raw_peaks.append((dist_h[i], i))
        raw_peaks.sort(reverse=True)
        peaks: list[int] = []
        for _, pi in raw_peaks:
            if all(float(np.linalg.norm(pts[pi] - pts[qj])) >= 0.018 for qj in peaks):
                peaks.append(pi)
            if len(peaks) == 5:
                break
        if len(peaks) < 5:
            # Fallback if a shorter thumb/pinky peak was merged: seed directly from closest vertex to each missing fingertip
            for fm in FAMS:
                tip_p = chains[fm][2]
                best_v = min(cand_ids, key=lambda idx: float(np.linalg.norm(pts[idx] - tip_p)))
                if all(float(np.linalg.norm(pts[best_v] - pts[qj])) >= 0.016 for qj in peaks):
                    peaks.append(best_v)
                if len(peaks) == 5:
                    break
        if len(peaks) != 5:
            continue
        # Optimal 1-to-1 bijection (`5! = 120`) matching the 5 sculpted fingertips to `(thumb, index, middle, ring, pinky)`!
        best_perm, best_cost = None, 1e18
        for perm in itertools.permutations(peaks):
            cost = sum(float(np.linalg.norm(pts[vi] - chains[fm][2])) for vi, fm in zip(perm, FAMS))
            if cost < best_cost:
                best_cost, best_perm = cost, perm
        assert best_perm is not None
        max_len = {
            fm: (
                float(np.linalg.norm(chains[fm][2] - np.array(jpos[f'thumb_02_{sd}'][:], dtype=np.float64)))
                * (0.94 if complete_distal else 0.90)
                if fm == 'thumb'
                else chains[fm][1] * (1.08 if complete_distal else 0.94)
            )
            for fm in FAMS
        }
        # Multi-source geodesic Dijkstra strictly from the 5 matched fingertips -> 0 cross-finger Euclidean bleed!
        pq: list[tuple[float, int, str]] = []
        for vi_pk, fm in zip(best_perm, FAMS):
            v_fam[vi_pk] = fm
            v_gdist[vi_pk] = 0.0
            heapq.heappush(pq, (0.0, vi_pk, fm))
        while pq:
            gd, u, fm = heapq.heappop(pq)
            if gd > v_gdist[u] + 1e-9:
                continue
            lim_f = max_len[fm]
            for nb, el in adj[u]:
                if nb not in hand_set:
                    continue
                ng = gd + el
                if ng <= lim_f and ng < v_gdist[nb]:
                    d_nb = _proj_chain(pts[nb], chains[fm][0])[0]
                    if d_nb < 0.024 and d_nb <= min(_proj_chain(pts[nb], chains[of][0])[0] for of in FAMS) + 0.004:
                        v_gdist[nb] = ng
                        v_fam[nb] = fm
                        heapq.heappush(pq, (ng, nb, fm))

        if not complete_distal:
            continue

        # Note: `chains['thumb']` starts at wrist-level `thumb_01` (`s=0..1` is the palm thenar mound!).
        # Gate thumb completion strictly at `s >= 0.96` (`thumb_02` MCP) so palm-heel verts stay `v_fam=None` and sample exact `hand`+`thumb_01`+`metacarpal`!
        for _ in range(12):
            changed = False
            for vi in hand_set:
                if v_fam[vi] is not None:
                    continue
                nb_fams = {v_fam[nb] for nb, _ in adj[vi] if v_fam[nb] is not None}
                if len(nb_fams) == 1:
                    fm_c = next(iter(nb_fams))
                    d_c, s_c = _proj_chain(pts[vi], chains[fm_c][0])
                    s_min_a = 0.96 if fm_c == 'thumb' else 0.02
                    if s_c >= s_min_a and d_c < 0.022 and d_c <= min(_proj_chain(pts[vi], chains[of][0])[0] for of in FAMS) + 0.003:
                        v_fam[vi] = fm_c
                        v_gdist[vi] = min(v_gdist[nb] + el for nb, el in adj[vi] if v_fam[nb] == fm_c)
                        changed = True
            if not changed:
                break

        # Distal completion pass B: assign any disconnected rigid sub-components (dorsal steel finger lames, rivets, straps)
        # sitting in the finger zone as coherent single-finger units.
        unassigned = {vi for vi in hand_set if v_fam[vi] is None}
        seen_c: set[int] = set()
        for seed in list(unassigned):
            if seed in seen_c:
                continue
            comp: list[int] = []
            st = [seed]
            seen_c.add(seed)
            touches_assigned = False
            while st:
                u = st.pop()
                comp.append(u)
                for nb, _ in adj[u]:
                    if v_fam[nb] is not None:
                        touches_assigned = True
                    elif nb in unassigned and nb not in seen_c:
                        seen_c.add(nb)
                        st.append(nb)
            if not touches_assigned and len(comp) < 400:
                ctr_c = pts[comp].mean(axis=0)
                best_fm, best_d, best_s = None, 1e9, -1.0
                for fm in FAMS:
                    dc, sc = _proj_chain(ctr_c, chains[fm][0])
                    if sc >= (0.98 if fm == 'thumb' else 0.04) and dc < best_d:
                        best_fm, best_d, best_s = fm, dc, sc
                if best_fm is not None and best_d < 0.028:
                    tip_p = chains[best_fm][2]
                    for vi in comp:
                        v_fam[vi] = best_fm
                        v_gdist[vi] = float(np.linalg.norm(pts[vi] - tip_p))

        # Distal completion pass C: safety sweep — NO distal vertex past the MCP knuckle ever falls back to `hand_*`!
        for vi in hand_set:
            if v_fam[vi] is not None:
                continue
            best_fm, best_d, best_s = None, 1e9, -1.0
            for fm in FAMS:
                dc, sc = _proj_chain(pts[vi], chains[fm][0])
                if sc >= (1.06 if fm == 'thumb' else 0.16) and dc < best_d:
                    best_fm, best_d, best_s = fm, dc, sc
            if best_fm is not None and best_d < 0.024:
                v_fam[vi] = best_fm
                v_gdist[vi] = float(np.linalg.norm(pts[vi] - chains[best_fm][2]))

        # Distal completion pass D: NO edge may directly connect a `hand_*` vertex to a distal phalanx vertex!
        for _ in range(4):
            ch_d = False
            for vi in hand_set:
                if v_fam[vi] is not None:
                    continue
                distal_nbs = [
                    (v_fam[nb], v_gdist[nb] + el)
                    for nb, el in adj[vi]
                    if v_fam[nb] is not None
                    and _proj_chain(pts[nb], chains[v_fam[nb]][0])[1] >= (1.65 if v_fam[nb] == 'thumb' else 0.65)
                ]
                if distal_nbs:
                    distal_nbs.sort(key=lambda t: t[1])
                    v_fam[vi], v_gdist[vi] = distal_nbs[0]
                    ch_d = True
            if not ch_d:
                break
    return v_fam, v_gdist


def _bary_tri_weights(loc: Vector, p0: Vector, p1: Vector, p2: Vector) -> tuple[float, float, float]:
    """Return clamped barycentric weights `(w0, w1, w2)` of `loc` on triangle `(p0, p1, p2)`."""
    v0, v1, v2 = p1 - p0, p2 - p0, loc - p0
    d00, d01, d11 = float(v0.dot(v0)), float(v0.dot(v1)), float(v1.dot(v1))
    d20, d21 = float(v2.dot(v0)), float(v2.dot(v1))
    denom = d00 * d11 - d01 * d01
    if abs(denom) < 1e-12:
        return (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    v = (d11 * d20 - d01 * d21) / denom
    w = (d00 * d21 - d01 * d20) / denom
    u = 1.0 - v - w
    u, v, w = max(u, 0.0), max(v, 0.0), max(w, 0.0)
    s = u + v + w
    return (u / s, v / s, w / s) if s > 1e-9 else (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)


def skin_30bone_hand_topological(
    outer_obj,
    b_posed,
    rig,
    jpos: dict,
    *,
    rigid_plates: bool = False,
    complete_distal: bool = True,
) -> int:
    """Assign exact 30-bone hand + cuff weights using topological finger isolation + same-finger `b_posed` transfer.

    Key invariant: `thumb_01` is the wrist-level thumb metacarpal inside the palm. Sampling `b_posed`'s authored
    MetaHuman hand/thenar/finger corrective weights strictly within each topologically isolated finger family (while
    allowing palm/thenar vertices to share `hand` + `thumb_01` + `*_metacarpal`) eliminates both cross-finger Euclidean
    bleed AND the `thumb_01:1.0 <-> hand:1.0` 43–74 mm cliff tear in WeaponGrip30 / FistClench30 / Walk / Run.
    """
    v_fam, v_gdist = partition_fingers_topologically(outer_obj, jpos, complete_distal=complete_distal)
    n_v = len(outer_obj.data.vertices)
    pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
    sp_x = float(jpos['pelvis'].x)
    rig_bones = {b.name for b in rig.data.bones}
    chains_lr = {sd: _finger_chains(jpos, sd) for sd in ('l', 'r')}

    adj_idx: list[list[int]] = [[] for _ in range(n_v)]
    for e in outer_obj.data.edges:
        adj_idx[e.vertices[0]].append(e.vertices[1])
        adj_idx[e.vertices[1]].append(e.vertices[0])

    if rigid_plates and complete_distal:
        for sd_t in ('l', 'r'):
            ch_th = chains_lr[sd_t]['thumb'][0]
            th_ids = [i for i in range(n_v) if v_fam[i] == 'thumb' and ((pts[i, 0] >= sp_x) == (sd_t == 'l'))]
            if len(th_ids) < 6: continue
            th_pts = pts[th_ids]
            for vi in range(n_v):
                if v_fam[vi] is None and ((pts[vi, 0] >= sp_x) == (sd_t == 'l')) and abs(pts[vi, 0] - sp_x) > 0.42:
                    dt, st = _proj_chain(pts[vi], ch_th)
                    if st >= 0.85 and dt < 0.025 and float(np.min(np.linalg.norm(th_pts - pts[vi], axis=1))) < 0.018: v_fam[vi] = 'thumb'
    outer_obj.vertex_groups.clear()
    vg_cache: dict[str, bpy.types.VertexGroup] = {}

    def _vg(name: str):
        if name not in vg_cache:
            vg_cache[name] = outer_obj.vertex_groups.new(name=name)
        return vg_cache[name]

    # Call #1 (`complete_distal=False`, pre-alignment): fast topological family tags for `fit_donor_30bone_hand_over_body`.
    if not complete_distal:
        for vi in range(n_v):
            sd = 'l' if pts[vi, 0] >= sp_x else 'r'
            fm = v_fam[vi]
            _vg(f'{fm}_01_{sd}' if fm is not None else f'hand_{sd}').add([vi], 1.0, 'REPLACE')
        return sum(1 for vg in outer_obj.vertex_groups if any(vg.name.lower().startswith(f + '_0') for f in FAMS))

    # Call #2 (`complete_distal=True`, post-alignment): exact per-family `b_posed` barycentric weight transfer!
    b_mw = b_posed.matrix_world
    b_pts_v = [b_mw @ v.co for v in b_posed.data.vertices]
    b_pts_list = [p[:] for p in b_pts_v]
    b_vg_names = {vg.index: vg.name for vg in b_posed.vertex_groups}
    b_vweights: list[dict[str, float]] = [
        {b_vg_names[g.group]: float(g.weight) for g in v.groups if b_vg_names.get(g.group) in rig_bones and g.weight > 1e-5}
        for v in b_posed.data.vertices
    ]

    def _body_vert_fam(wm: dict[str, float]) -> str | None:
        best_f, best_w = None, 0.22
        for fm in FAMS:
            if fm == 'thumb':
                w_f = sum(w for bn, w in wm.items() if bn.lower().startswith(('thumb_02', 'thumb_03')))
            else:
                w_f = sum(w for bn, w in wm.items() if bn.lower().startswith(fm + '_') and 'metacarpal' not in bn.lower() and '_palm' not in bn.lower())
            if w_f > best_w:
                best_f, best_w = fm, w_f
        return best_f

    b_fam = [_body_vert_fam(wm) for wm in b_vweights]
    b_posed.data.calc_loop_triangles()
    b_tris = [(lt.vertices[0], lt.vertices[1], lt.vertices[2]) for lt in b_posed.data.loop_triangles]

    bvh_map: dict[tuple[str, str | None], tuple[BVHTree, list[tuple[int, int, int]]]] = {}
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        side_tris = [
            t for t in b_tris
            if ((b_pts_v[t[0]].x >= sp_x) == is_l) and abs(b_pts_v[t[0]].x - sp_x) > 0.24
        ]
        # Palm/thenar/wrist/forearm BVH: excludes distal fingers (`thumb_02/03`, `index/middle/ring/pinky_01..03`), keeps `thumb_01`!
        palm_tris = [t for t in side_tris if b_fam[t[0]] is None and b_fam[t[1]] is None and b_fam[t[2]] is None]
        if palm_tris:
            bvh_map[(sd, None)] = (BVHTree.FromPolygons(b_pts_list, palm_tris, all_triangles=True), palm_tris)
        for fm in FAMS:
            f_tris = [
                t for t in side_tris
                if any(b_fam[vi_t] == fm for vi_t in t) and all(b_fam[vi_t] in (None, fm) for vi_t in t)
            ]
            if f_tris:
                bvh_map[(sd, fm)] = (BVHTree.FromPolygons(b_pts_list, f_tris, all_triangles=True), f_tris)

    import ue5_hand_pose_register as hpr_f

    v_weights: list[dict[str, float]] = [{} for _ in range(n_v)]
    for vi in range(n_v):
        sd = 'l' if pts[vi, 0] >= sp_x else 'r'; fm = v_fam[vi]; p_w = Vector(pts[vi].tolist())
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax_fa = ha - la
        u_fa = float((p_w - la).dot(ax_fa) / max(float(ax_fa.length_squared), 1e-6))
        c_fa = la + ax_fa * min(max(u_fa, 0.0), 1.0)
        b_tw2 = f'lowerarm_twist_02_{sd}' if f'lowerarm_twist_02_{sd}' in rig_bones else f'lowerarm_{sd}'
        b_tw1 = f'lowerarm_twist_01_{sd}' if f'lowerarm_twist_01_{sd}' in rig_bones else f'lowerarm_{sd}'
        b_hd = f'hand_{sd}'
        # Rigid gauntlet cuffs stay 100% on forearm twist up to real wrist hinge (`0.87..1.00`) -> 0 WeaponGrip30 cuff tear!
        u_wr_lo, u_wr_hi = (0.87, 1.00) if rigid_plates else (0.76, 0.94)
        if fm is None and u_fa < u_wr_hi:
            if u_fa < u_wr_lo or (0.02 < u_fa < 0.84 and (p_w - c_fa).length < 0.022):
                t_tw = min(max((u_fa - 0.15) / 0.55, 0.0), 1.0)
                v_weights[vi] = {b_tw2: 0.20 + 0.80 * t_tw, b_tw1: 0.80 * (1.0 - t_tw)} if b_tw1 != b_tw2 else {b_tw2: 1.0}
            else:
                t_wr = (u_fa - u_wr_lo) / max(u_wr_hi - u_wr_lo, 1e-4); w_hd = t_wr * t_wr * (3.0 - 2.0 * t_wr)
                v_weights[vi] = {b_tw2: 1.0 - w_hd, b_hd: w_hd}
            continue
        # Crisp analytical per-phalanx weighting strictly within finger family `fm` (0 cross-finger bleed & 0 206° FistClench LBS collapse!)
        if fm is not None:
            _, s_f = _proj_chain(pts[vi], chains_lr[sd][fm][0])
            b1, b2, b3 = f'{fm}_01_{sd}', f'{fm}_02_{sd}', f'{fm}_03_{sd}'
            hw = 0.16
            def _sm_step(x: float, edge: float) -> float:
                t = min(max((x - (edge - hw)) / (2.0 * hw), 0.0), 1.0); return t * t * (3.0 - 2.0 * t)
            if fm == 'thumb':
                if s_f < 1.0 - hw: wmap = {b1: 1.0}
                elif s_f < 1.0 + hw: t = _sm_step(s_f, 1.0); wmap = {b1: 1.0 - t, b2: t}
                elif s_f < 2.0 - hw: wmap = {b2: 1.0}
                elif s_f < 2.0 + hw: t = _sm_step(s_f, 2.0); wmap = {b2: 1.0 - t, b3: t}
                else: wmap = {b3: 1.0}
            else:
                if s_f < hw: t = _sm_step(s_f, 0.0); wmap = {b_hd: 1.0 - t, b1: t}
                elif s_f < 1.0 - hw: wmap = {b1: 1.0}
                elif s_f < 1.0 + hw: t = _sm_step(s_f, 1.0); wmap = {b1: 1.0 - t, b2: t}
                elif s_f < 2.0 - hw: wmap = {b2: 1.0}
                elif s_f < 2.0 + hw: t = _sm_step(s_f, 2.0); wmap = {b2: 1.0 - t, b3: t}
                else: wmap = {b3: 1.0}
            wmap = {(k if k in rig_bones else b_hd): v for k, v in wmap.items() if v > 1e-5}
            tw_f = sum(wmap.values())
            v_weights[vi] = {k: v / tw_f for k, v in wmap.items()} if tw_f > 1e-6 else {b_hd: 1.0}
            continue
        entry = bvh_map.get((sd, None))
        wmap: dict[str, float] = {}
        if entry is not None:
            bvh_s, tris_s = entry
            loc, _, tidx, _ = bvh_s.find_nearest(pts[vi].tolist())
            if loc is not None and tidx is not None and 0 <= tidx < len(tris_s):
                i0, i1, i2 = tris_s[tidx]
                b0, b1_w, b2_w = _bary_tri_weights(loc, b_pts_v[i0], b_pts_v[i1], b_pts_v[i2])
                for b_idx, bw in ((i0, b0), (i1, b1_w), (i2, b2_w)):
                    if bw <= 1e-5: continue
                    for bn, wv in b_vweights[b_idx].items():
                        for dst_bn, frac in hpr_f.fold_hand_helper_bone_to_core(bn, sd, None, rig_bones):
                            if not any(dst_bn.lower().startswith(f + '_0') for f in FAMS if f != 'thumb'):
                                wmap[dst_bn] = wmap.get(dst_bn, 0.0) + wv * bw * frac
        clean = sorted(((k, v) for k, v in wmap.items() if v > 1e-5), key=lambda kv: -kv[1])[:4]
        tw = sum(v for _, v in clean)
        v_weights[vi] = {k: v / tw for k, v in clean} if tw > 1e-6 else {b_hd: 1.0}

    # Continuity Pass 1: smooth ONLY palm-to-finger MCP seams (`seam_vs`, 4 passes) while strictly keeping every
    # finger vertex inside its own finger family (`0` cross-finger bleed like `index_01` onto thumb!)
    seam_vs = {i for i in range(n_v) if any(v_fam[nb] != v_fam[i] and (v_fam[i] is None or v_fam[nb] is None) for nb in adj_idx[i])}
    for _ in range(4):
        snap = [dict(w) for w in v_weights]
        for vi in seam_vs:
            nbs = [nb for nb in adj_idx[vi] if v_fam[nb] == v_fam[vi] or v_fam[vi] is None or v_fam[nb] is None]
            if not nbs: continue
            acc = {k: v * 0.55 for k, v in snap[vi].items()}; inv_n = 0.45 / float(len(nbs))
            for nb in nbs:
                for k, v in snap[nb].items(): acc[k] = acc.get(k, 0.0) + v * inv_n
            clean = sorted(((k, v) for k, v in acc.items() if v > 1e-5), key=lambda kv: -kv[1])[:4]
            if (tw := sum(v for _, v in clean)) > 1e-6: v_weights[vi] = {k: v / tw for k, v in clean}

    # Continuity Pass 2 (Cliff Killer): eliminate sharp same-family / palm-web cliffs (`L1 > 0.95`) — skip distal
    # `rigid_plates` fingers (`v_fam != None`) so articulated steel lames never soften into 206° FistClench LBS collapse!
    hand_edges = [
        (e.vertices[0], e.vertices[1]) for e in outer_obj.data.edges
        if (abs(pts[e.vertices[0], 0] - sp_x) > 0.34 or abs(pts[e.vertices[1], 0] - sp_x) > 0.34)
        and (v_fam[e.vertices[0]] == v_fam[e.vertices[1]] or v_fam[e.vertices[0]] is None or v_fam[e.vertices[1]] is None)
        and not (v_fam[e.vertices[0]] is not None and v_fam[e.vertices[1]] is not None)
    ]
    for _ in range(5):
        to_blend: dict[int, list[int]] = {}
        for a, b in hand_edges:
            wa, wb = v_weights[a], v_weights[b]
            if sum(abs(wa.get(k, 0.0) - wb.get(k, 0.0)) for k in set(wa) | set(wb)) > 0.95:
                to_blend.setdefault(a, []).append(b); to_blend.setdefault(b, []).append(a)
        if not to_blend: break
        snap = [dict(w) for w in v_weights]
        for vi, nbs in to_blend.items():
            acc = {k: v * 0.60 for k, v in snap[vi].items()}; inv_n = 0.40 / float(len(nbs))
            for nb in nbs:
                for k, v in snap[nb].items(): acc[k] = acc.get(k, 0.0) + v * inv_n
            clean = sorted(((k, v) for k, v in acc.items() if v > 1e-5), key=lambda kv: -kv[1])[:4]
            if (tw := sum(v for _, v in clean)) > 1e-6: v_weights[vi] = {k: v / tw for k, v in clean}

    # Final hard single-family barrier: NO finger vertex may EVER hold another finger's bone (`0` thumb wedge slit!),
    # and gently soften any direct `thumb <-> index` crotch-web bridge edge toward `hand_*` (`0` 21 mm WeaponGrip30 web blade!)
    for vi in range(n_v):
        if (fm_c := v_fam[vi]) is not None:
            sd_c = 'l' if pts[vi, 0] >= sp_x else 'r'
            filt = {k: v for k, v in v_weights[vi].items() if k.lower().startswith((fm_c + '_', 'hand_'))}
            tw_c = sum(filt.values())
            wm_c = {k: v / tw_c for k, v in filt.items()} if tw_c > 1e-5 else {f'hand_{sd_c}': 1.0}
            if rigid_plates and fm_c in ('thumb', 'index') and any(v_fam[nb] == ('index' if fm_c == 'thumb' else 'thumb') for nb in adj_idx[vi]):
                bh_c = f'hand_{sd_c}'; wm_c = {k: v * 0.35 for k, v in wm_c.items()}
                wm_c[bh_c] = wm_c.get(bh_c, 0.0) + 0.65
            v_weights[vi] = wm_c
    for vi, wmap in enumerate(v_weights):
        for bn, wv in wmap.items(): _vg(bn).add([vi], wv, 'REPLACE')

    outer_obj.parent = rig
    outer_obj.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in outer_obj.modifiers):
        outer_obj.modifiers.new('Armature', 'ARMATURE').object = rig
    else:
        for m in outer_obj.modifiers:
            if m.type == 'ARMATURE':
                m.object = rig
    return sum(
        1 for vg in outer_obj.vertex_groups
        if any(vg.name.lower().startswith(f + '_0') for f in FAMS)
    )


def scale_forearm_cuffs_smoothly_all_builds(
    outer_obj,
    b_master,
    jpos: dict,
    *,
    ease_m: float = 0.0080,
    heavy_ease_extra_m: float = 0.008,
    max_scale: float = 1.55,
    compression_weights: dict[str, float] | None = None,
) -> None:
    """Size forearm cuffs smoothly around the forearm bone axis across Basis & all 9 builds (ZERO cuff thorns!)."""
    import ue5_wardrobe_core as wc

    if outer_obj.data.shape_keys is None or b_master.data.shape_keys is None:
        return
    sp_x = float(jpos['pelvis'].x)
    b_mw = b_master.matrix_world
    b_base = np.array([(b_mw @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    comp_d = np.zeros_like(b_base)
    for cn, cw in (compression_weights or {}).items():
        if float(cw) > 1e-4 and (ckb := b_master.data.shape_keys.key_blocks.get(cn)) is not None:
            comp_d += (np.array([(b_mw @ pt.co)[:] for pt in ckb.data], dtype=np.float64) - b_base) * float(cw)
    b_ref0 = b_base + comp_d
    base_kb = outer_obj.data.shape_keys.key_blocks['Basis']
    g0 = np.array([pt.co[:] for pt in base_kb.data], dtype=np.float64)
    u_knots = np.array([0.10, 0.32, 0.55, 0.78, 0.96], dtype=np.float64)

    # First ensure Basis forearm cuff has clean smooth radial ease outside `b_ref0` (without pushing individual verts!)
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
        ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la
        ax_l = max(float(np.linalg.norm(ax)), 1e-4)
        ax_u = ax / ax_l
        bu = ((b_ref0 - la[None, :]) @ ax_u) / ax_l
        gu = ((g0 - la[None, :]) @ ax_u) / ax_l
        b_proj_r = la[None, :] + np.outer(np.clip(bu, 0.0, 1.0), ax)
        # Strictly forearm-only body vertices (`< 13.5 cm` from `(la->ha)` axis -> ZERO F100 belly/chest contamination!)
        bm_s = ((b_ref0[:, 0] >= sp_x) == is_l) & (np.abs(b_ref0[:, 0] - sp_x) > 0.26) & (bu > -0.10) & (bu < 1.12) & (np.linalg.norm(b_ref0 - b_proj_r, axis=1) < 0.135)
        gm_s = ((g0[:, 0] >= sp_x) == is_l) & (np.abs(g0[:, 0] - sp_x) > 0.26)
        # Identify outer-wall cuff vertices (excluding recessed inner cuff plugs) so `rg`/`cg` measure the real outer cuff!
        gn_arr = np.array([v.normal[:] for v in outer_obj.data.vertices], dtype=np.float64)
        g_proj = la[None, :] + np.outer(np.clip(gu, 0.0, 1.0), ax)
        g_rad_v = g0 - g_proj
        g_rad_n = np.linalg.norm(g_rad_v, axis=1)
        g_is_out = (g_rad_n > 0.024) & (np.sum(gn_arr * g_rad_v, axis=1) > -0.004)
        # Build clean orthogonal forearm frame `(ax_u, e1, e2)` for smooth directional radial clearance (no bell-cuff bloat!)
        ref_v = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        e1 = ref_v - ax_u * float(np.dot(ref_v, ax_u))
        e1 /= max(float(np.linalg.norm(e1)), 1e-6)
        e2 = np.cross(ax_u, e1)
        n_th = 16
        # Measure Basis forearm centers (`c0_a`) & 16-sector radii (`rb0`, `rg0`) on outer cuff verts ONLY
        c0_b, r0_b = [], []
        rb0 = np.full((len(u_knots), n_th), 0.036, dtype=np.float64)
        rg0 = np.full((len(u_knots), n_th), 0.044, dtype=np.float64)
        for ki, uk in enumerate(u_knots):
            sl_b = b_ref0[bm_s & (np.abs(bu - uk) < 0.12)]
            cb = sl_b.mean(axis=0) if len(sl_b) >= 8 else (la + ax * uk)
            c0_b.append(cb)
            if len(sl_b) >= 8:
                dp_b = (sl_b - cb) - np.outer((sl_b - cb) @ ax_u, ax_u)
                r0_b.append(float(np.percentile(np.linalg.norm(dp_b, axis=1), 95)))
                ang_b = np.arctan2(dp_b @ e2, dp_b @ e1)
                bin_b = np.floor((ang_b + math.pi) / (2.0 * math.pi) * n_th).astype(np.int32) % n_th
                rn_b = np.linalg.norm(dp_b, axis=1)
                for bi in range(n_th):
                    sel = bin_b == bi
                    if np.any(sel):
                        rb0[ki, bi] = float(np.percentile(rn_b[sel], 96))
            else:
                r0_b.append(0.036)
            sl_g = g0[gm_s & g_is_out & (np.abs(gu - uk) < 0.14)]
            if len(sl_g) >= 8:
                dp_g = (sl_g - cb) - np.outer((sl_g - cb) @ ax_u, ax_u)
                ang_g = np.arctan2(dp_g @ e2, dp_g @ e1)
                bin_g = np.floor((ang_g + math.pi) / (2.0 * math.pi) * n_th).astype(np.int32) % n_th
                rn_g = np.linalg.norm(dp_g, axis=1)
                for bi in range(n_th):
                    sel = bin_g == bi
                    if np.any(sel):
                        rg0[ki, bi] = max(float(np.percentile(rn_g[sel], 15)), 0.024)
        c0_a, r0_a = np.asarray(c0_b), np.asarray(r0_b)

        for bn in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
            kb_g = outer_obj.data.shape_keys.key_blocks.get(bn)
            if kb_g is None:
                continue
            bkb = b_master.data.shape_keys.key_blocks.get(bn)
            if bn == 'Basis':
                b_tgt = b_ref0
            elif bkb is None and bn == 'M050_F100':
                k0, k1 = b_master.data.shape_keys.key_blocks.get('M000_F100'), b_master.data.shape_keys.key_blocks.get('M100_F100')
                if k0 is None or k1 is None:
                    continue
                b_tgt = np.array([(b_mw @ (0.5 * (k0.data[i].co + k1.data[i].co)))[:] for i in range(len(b_base))], dtype=np.float64) + comp_d
            elif bkb is not None:
                b_tgt = np.array([(b_mw @ pt.co)[:] for pt in bkb.data], dtype=np.float64) + comp_d
            else:
                continue

            # Keep Basis sleek (`ease_m` minimum only where arm actually intersects); scale non-Basis smoothly per sector!
            ef = heavy_ease_extra_m if 'F100' in bn else (0.55 * heavy_ease_extra_m if ('F050' in bn or 'M100' in bn) else 0.0)
            sh_k = np.zeros((len(u_knots), 3), dtype=np.float64)
            sr_grid = np.ones((len(u_knots), n_th), dtype=np.float64)
            rt_grid = np.full((len(u_knots), n_th), 0.036, dtype=np.float64)
            for ki, uk in enumerate(u_knots):
                sl_t = b_tgt[bm_s & (np.abs(bu - uk) < 0.12)]
                if len(sl_t) >= 8:
                    ct = sl_t.mean(axis=0)
                    sh_k[ki] = ct - c0_a[ki]
                    dp_t = (sl_t - ct) - np.outer((sl_t - ct) @ ax_u, ax_u)
                    rt_all = float(np.percentile(np.linalg.norm(dp_t, axis=1), 96))
                    sr_base = 1.0 if bn == 'Basis' else float(np.clip((rt_all + ef) / max(r0_a[ki], 0.022), 0.94, max_scale))
                    ang_t = np.arctan2(dp_t @ e2, dp_t @ e1)
                    bin_t = np.floor((ang_t + math.pi) / (2.0 * math.pi) * n_th).astype(np.int32) % n_th
                    rn_t = np.linalg.norm(dp_t, axis=1)
                    for bi in range(n_th):
                        sel = bin_t == bi
                        rt_b = float(np.percentile(rn_t[sel], 97)) if np.any(sel) else rt_all
                        rt_grid[ki, bi] = rt_b
                        # Damp extra ease on medial sectors facing the torso so heavy bracers stay sleek & never balloon into waist/tassets!
                        th_b = -math.pi + (bi + 0.5) * (2.0 * math.pi / n_th)
                        dir_b = e1 * math.cos(th_b) + e2 * math.sin(th_b)
                        med_dot = max(0.0, (-dir_b[0] if is_l else dir_b[0]))
                        ef_b = ef * (1.0 - 0.72 * med_dot)
                        need_r = rt_b + ease_m * (1.0 - 0.30 * med_dot) + ef_b
                        sr_dir = need_r / max(rg0[ki, bi], 0.024)
                        sr_cap = max_scale - 0.18 * med_dot if bn != 'Basis' else max_scale
                        sr_grid[ki, bi] = float(np.clip(max(sr_base * (1.0 - 0.12 * med_dot), sr_dir), 0.92, max(sr_cap, 1.05)))
            # Smooth `(u, theta)` radial scale field so cuff stays 100% smooth & C1 continuous with ZERO thorns!
            for _ in range(4):
                sr_grid = 0.50 * sr_grid + 0.25 * np.roll(sr_grid, -1, axis=1) + 0.25 * np.roll(sr_grid, 1, axis=1)
                sr_grid[1:-1] = 0.50 * sr_grid[1:-1] + 0.25 * sr_grid[:-2] + 0.25 * sr_grid[2:]
                rt_grid = 0.55 * rt_grid + 0.225 * np.roll(rt_grid, -1, axis=1) + 0.225 * np.roll(rt_grid, 1, axis=1)
            for _ in range(2):
                sh_k[1:-1] = 0.50 * sh_k[1:-1] + 0.25 * sh_k[:-2] + 0.25 * sh_k[2:]
            for vi in np.flatnonzero(gm_s):
                uv = float(gu[vi])
                if uv >= 0.98:
                    continue
                t_f = min(max((0.98 - uv) / 0.18, 0.0), 1.0)
                w_f = t_f * t_f * (3.0 - 2.0 * t_f)
                c0_u = np.array([np.interp(uv, u_knots, c0_a[:, d]) for d in range(3)])
                sh_u = np.array([np.interp(uv, u_knots, sh_k[:, d]) for d in range(3)])
                rel = g0[vi] - c0_u
                rel_ax = float(np.dot(rel, ax_u)) * ax_u
                rel_p = rel - rel_ax
                ang_v = math.atan2(float(np.dot(rel_p, e2)), float(np.dot(rel_p, e1)))
                fb = ((ang_v + math.pi) / (2.0 * math.pi) * n_th - 0.5) % n_th
                b0 = int(math.floor(fb)) % n_th
                b1 = (b0 + 1) % n_th
                tb = fb - math.floor(fb)
                sr_0 = float(np.interp(uv, u_knots, sr_grid[:, b0]))
                sr_1 = float(np.interp(uv, u_knots, sr_grid[:, b1]))
                sr_u = sr_0 * (1.0 - tb) + sr_1 * tb
                rel_s = rel_p * sr_u
                # Hard directional radial floor STRICTLY on outer cuff wall (`g_is_out[vi]`): NEVER blast recessed inner
                # cuff lining outward through the outer leather bracer/gauntlet (`0` 28 mm cuff craters!); keep inner wall tucked!
                rt_u = float(np.interp(uv, u_knots, rt_grid[:, b0])) * (1.0 - tb) + float(np.interp(uv, u_knots, rt_grid[:, b1])) * tb
                r_cur_s = float(np.linalg.norm(rel_s))
                if g_is_out[vi]:
                    r_min_s = rt_u + ease_m + (0.45 * ef if bn != 'Basis' else 0.0)
                    if r_cur_s > 1e-4 and r_cur_s < r_min_s:
                        rel_s = rel_s * (r_min_s / r_cur_s)
                elif r_cur_s > 1e-4 and g_rad_n[vi] < 0.030:
                    r_in_cap = max(0.016, rt_u + 0.0010)
                    if r_cur_s > r_in_cap:
                        rel_s = rel_s * (r_in_cap / r_cur_s)
                # Preserve FULL 3D forearm center shift `sh_u` (NEVER strip axial shift, which pulled F100 bracers off the wrist!)
                p_cuff = c0_u + rel_ax + rel_s + sh_u
                p_cur = np.array(kb_g.data[vi].co[:], dtype=np.float64)
                p_new = p_cur * (1.0 - w_f) + p_cuff * w_f
                kb_g.data[vi].co = Vector(p_new.tolist())
                if bn == 'Basis':
                    outer_obj.data.vertices[vi].co = kb_g.data[vi].co.copy()
    outer_obj.data.update()


def clean_sabatons_sole_and_spikes(sabs, jpos: dict, mid_xs: float) -> None:
    """Recess inner sabaton walls, flatten bottom sole teeth flush at `z=0`, & fair isolated toe/sole spikes."""
    bm_sb = bmesh.new(); bm_sb.from_mesh(sabs.data); bm_sb.normal_update()
    in_v_sb, out_v_sb = set(), set()
    for f_sb in bm_sb.faces:
        c_sb = f_sb.calc_center_median()
        sd_sb = 'l' if float(c_sb.x) >= mid_xs else 'r'
        ft_c = Vector((float(jpos[f'foot_{sd_sb}'].x), float(jpos[f'foot_{sd_sb}'].y) - 0.05, 0.045))
        rv_sb = c_sb - ft_c
        # Protect solid rear heel cup (`y > foot.y - 0.015`) from inward recessing -> 0 crumpled rear heel cavity!
        is_in_sb = float(c_sb.y) <= float(jpos[f'foot_{sd_sb}'].y) - 0.015 and rv_sb.length > 0.015 and float(f_sb.normal.dot(rv_sb.normalized())) < -0.25
        (in_v_sb if is_in_sb else out_v_sb).update(v.index for v in f_sb.verts)
    bm_sb.verts.ensure_lookup_table()
    for vi_sb in (in_v_sb - out_v_sb):
        v = bm_sb.verts[vi_sb]
        sd_sb = 'l' if float(v.co.x) >= mid_xs else 'r'
        ft_c = Vector((float(jpos[f'foot_{sd_sb}'].x), float(jpos[f'foot_{sd_sb}'].y) - 0.05, 0.045))
        rv_sb = v.co - ft_c
        if rv_sb.length > 0.015:
            v.co = ft_c + rv_sb * 0.68
    z_min_sb = min(float(v.co.z) for v in bm_sb.verts); z_sole_fl = z_min_sb + 0.0110
    for v in bm_sb.verts:
        vz = float(v.co.z)
        if vz < z_sole_fl: v.co.z = 0.0
        elif vz < z_sole_fl + 0.014:
            t_sf = (vz - z_sole_fl) / 0.014; v.co.z = (vz - z_sole_fl) * (t_sf * t_sf * (3.0 - 2.0 * t_sf))
        else: v.co.z = vz - z_sole_fl
    # Smooth isolated >5mm sole edge outliers AND run 4 tangential-only fairing passes on bumpy dorsal plates
    # (preserving outward radial distance from foot core -> crisp sleek forged steel lames with ZERO toe shrinkage!)
    for _ in range(4):
        nxt_sb = []
        for v in bm_sb.verts:
            if not v.link_edges: continue
            nb_m = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
            if float(v.co.z) < 0.022:
                if (v.co - nb_m).length > 0.0050: nxt_sb.append((v, v.co.lerp(nb_m, 0.50)))
            elif v.index not in (in_v_sb - out_v_sb):
                sd_sb = 'l' if float(v.co.x) >= mid_xs else 'r'
                ft_c = Vector((float(jpos[f'foot_{sd_sb}'].x), float(jpos[f'foot_{sd_sb}'].y) - 0.05, 0.030))
                r0_v = (v.co - ft_c).length; cand_s = v.co.lerp(nb_m, 0.36); dv_s = cand_s - ft_c
                if dv_s.length > 1e-4 and dv_s.length < r0_v: cand_s = ft_c + dv_s.normalized() * r0_v
                nxt_sb.append((v, cand_s))
        for v, co_n in nxt_sb: v.co = co_n; v.co.z = max(0.0, float(v.co.z))
    bm_sb.normal_update(); bm_sb.to_mesh(sabs.data); bm_sb.free(); sabs.data.update()


def fold_sabaton_toe_weights(sabs) -> None:
    """Fold individual `*toe*` bone weights into rigid `ball_l/r` so steel sabaton toe caps never tear into spikes."""
    import ue5_armor_helpers as ah
    vg_ball = {sd: (sabs.vertex_groups.get(f'ball_{sd}') or sabs.vertex_groups.new(name=f'ball_{sd}')) for sd in ('l', 'r')}
    toe_gids = {vg.index: ('l' if vg.name.lower().endswith('_l') else 'r') for vg in sabs.vertex_groups if 'toe' in vg.name.lower()}
    if not toe_gids: return
    for vs_w in sabs.data.vertices:
        toe_sum = {'l': 0.0, 'r': 0.0}
        for gr in list(vs_w.groups):
            if gr.group in toe_gids and gr.weight > 1e-6:
                toe_sum[toe_gids[gr.group]] += float(gr.weight); sabs.vertex_groups[gr.group].remove([vs_w.index])
        for sd_t, w_t in toe_sum.items():
            if w_t > 1e-6: vg_ball[sd_t].add([vs_w.index], w_t, 'ADD')
    ah.smooth_and_limit_weights(sabs, smooth_iters=3)
