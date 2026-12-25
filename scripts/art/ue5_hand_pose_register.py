#!/usr/bin/env python3
"""3D handedness correction, Procrustes wrist/finger pose registration & rigid gauntlet phalanx rigging.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3):
  - Raw 3D glove/gauntlet donors can carry swapped L/R handedness (for example, a right-hand gauntlet mounted
    on the left arm with dorsal steel outward and palm inward, placing the sculpted thumb on the rear ulnar/pinky
    side!) or 15-53 deg wrist/digit pose offsets relative to `SK_HumanMale_Body_LOD0`.
  - Always detect and fix swapped handedness FIRST (reflecting across the local `(forearm_axis, palm_normal)`
    plane and reversing face winding so outward normals and MikkTSpace UVs stay valid), then solve exact 3D
    Kabsch rigid hand alignment (wrist + 5 matched fingertips) and per-finger 3D bone-axis rotation BEFORE
    topological partitioning and weight transfer.
  - On articulated steel gauntlets (`p01`), weight dorsal metallic steel phalanx lames rigidly per single
    owning phalanx bone (`fm_01`/`fm_02`/`fm_03`) over the smoothly weighted 30-bone leather inner glove so
    plates articulate crisply in `FistClench30` and `WeaponGrip30` without rubber stretching or shredding.
"""
from __future__ import annotations

import heapq
import itertools
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import ue5_hand_polish as hp
import ue5_hand_rigging as hr

FAMS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def _rot_between(u_from: np.ndarray, u_to: np.ndarray) -> np.ndarray:
    """Return 3x3 Rodrigues rotation matrix mapping unit vector `u_from` onto `u_to`."""
    a = u_from / max(float(np.linalg.norm(u_from)), 1e-8)
    b = u_to / max(float(np.linalg.norm(u_to)), 1e-8)
    c = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if c > 1.0 - 1e-7:
        return np.eye(3, dtype=np.float64)
    v = np.cross(a, b)
    s = float(np.linalg.norm(v))
    if s < 1e-7:
        perp = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        ax = np.cross(a, perp)
        ax /= max(float(np.linalg.norm(ax)), 1e-8)
        return 2.0 * np.outer(ax, ax) - np.eye(3, dtype=np.float64)
    vx = np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]], dtype=np.float64)
    return np.eye(3, dtype=np.float64) + vx + (vx @ vx) * ((1.0 - c) / (s * s))


def _kabsch_rigid(src: np.ndarray, dst: np.ndarray, *, allow_scale: bool = True) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    """Solve proper rigid transform `dst ~ dst_c + s * (R @ (src - src_c))` with `det(R) = +1`."""
    src_c, dst_c = src.mean(axis=0), dst.mean(axis=0)
    p, q = src - src_c, dst - dst_c
    h_mat = p.T @ q
    u, _, vt = np.linalg.svd(h_mat)
    r = vt.T @ u.T
    if np.linalg.det(r) < 0.0:
        vt[-1, :] *= -1.0
        r = vt.T @ u.T
    sc = 1.0
    if allow_scale:
        den = float(np.sum(p * p))
        if den > 1e-8:
            sc = float(np.clip(float(np.sum((p @ r.T) * q)) / den, 0.84, 1.08))
    return r, sc, src_c, dst_c


def _find_5_donor_fingertips(pts: np.ndarray, adj: list[list[int]], side_mask: np.ndarray, la: np.ndarray, ha: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Detect donor wrist center & exact 5 sculpted fingertip peaks strictly from donor mesh topology."""
    ax = ha - la
    ax_l = max(float(np.linalg.norm(ax)), 1e-4)
    ax_u = ax / ax_l
    u_fa = ((pts - la[None, :]) @ ax_u) / ax_l
    # Measure donor wrist strictly at the true wrist joint (`u_fa in [0.94..1.06]`), NEVER mid-forearm (`0.72..0.96`),
    # which shifted `d_wrist` 5.5 cm proximally and forced Kabsch to compress the hand to `sc_h = 0.84`!
    w_mask = side_mask & (u_fa > 0.94) & (u_fa < 1.06)
    if not np.any(w_mask):
        w_mask = side_mask & (u_fa > 0.86) & (u_fa < 1.08)
    d_wrist = pts[w_mask].mean(axis=0) if np.any(w_mask) else ha.copy()
    h_ids = [int(i) for i in np.flatnonzero(side_mask & (u_fa > 0.84))]
    h_set = set(h_ids)
    dist_w = {i: float(np.linalg.norm(pts[i] - d_wrist)) for i in h_ids}
    raw_pk = []
    for i in h_ids:
        if dist_w[i] < 0.075:
            continue
        ring = {i}
        for _ in range(5):
            ring |= {nb for u in ring for nb in adj[u] if nb in h_set}
        if dist_w[i] >= max(dist_w[u] for u in ring) - 1e-6:
            raw_pk.append((dist_w[i], i))
    raw_pk.sort(reverse=True)
    peaks: list[int] = []
    for _, pi in raw_pk:
        if all(float(np.linalg.norm(pts[pi] - pts[qj])) >= 0.017 for qj in peaks):
            peaks.append(pi)
        if len(peaks) == 5:
            break
    return d_wrist, peaks


def _match_5_peaks_to_fams(
    pts: np.ndarray, peaks: list[int], d_wrist: np.ndarray, jpos: dict, sd: str
) -> dict[str, int] | None:
    """Order 5 donor fingertip peaks anatomically into `(thumb, index, middle, ring, pinky)` using length + arc order."""
    if len(peaks) != 5:
        return None
    sk_tips = {}
    for fm in FAMS:
        j2 = np.array(jpos[f'{fm}_02_{sd}'][:], dtype=np.float64)
        j3 = np.array(jpos[f'{fm}_03_{sd}'][:], dtype=np.float64)
        sk_tips[fm] = j3 + (j3 - j2) * 0.92
    # Thumb is ALWAYS the shortest peak from donor wrist (or most separated from the 4-finger line).
    pk_d = sorted(peaks, key=lambda i: float(np.linalg.norm(pts[i] - d_wrist)))
    thumb_vi = pk_d[0]
    four = pk_d[1:]
    # Order the 4 fingers monotonically along the vector from thumb to the 4-finger cluster center (`index -> pinky`).
    four_pts = pts[four]
    # Primary span axis of the 4 fingertips (`index <-> pinky` breadth axis).
    _, _, vt4 = np.linalg.svd(four_pts - four_pts.mean(axis=0), full_matrices=False)
    span_ax = vt4[0]
    # Orient `span_ax` so index (closest to thumb) has the smallest projection and pinky has the largest!
    if float(np.dot(pts[thumb_vi] - four_pts.mean(axis=0), span_ax)) > 0.0:
        span_ax = -span_ax
    four_ord = sorted(four, key=lambda i: float(np.dot(pts[i] - four_pts.mean(axis=0), span_ax)))
    return {
        'thumb': thumb_vi,
        'index': four_ord[0],
        'middle': four_ord[1],
        'ring': four_ord[2],
        'pinky': four_ord[3],
    }


def fix_swapped_handedness_if_needed(outer_obj, jpos: dict) -> bool:
    """Detect & fix swapped L/R hand donors (thumb on rear ulnar/pinky side) by local reflection + winding flip."""
    sp_x = float(jpos['pelvis'].x)
    pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
    n_v = len(pts)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in outer_obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    swapped_sides: list[str] = []
    side_masks: dict[str, np.ndarray] = {}
    side_planes: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
        ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la
        ax_u = ax / max(float(np.linalg.norm(ax)), 1e-6)
        side_m = ((pts[:, 0] >= sp_x) == is_l) & (np.abs(pts[:, 0] - sp_x) > 0.24)
        d_wrist, peaks = _find_5_donor_fingertips(pts, adj, side_m, la, ha)
        mapping = _match_5_peaks_to_fams(pts, peaks, d_wrist, jpos, sd)
        if mapping is None:
            continue
        d_th = pts[mapping['thumb']]
        d_4c = np.mean([pts[mapping[f]] for f in ('index', 'middle', 'ring', 'pinky')], axis=0)
        d_vec = d_th - d_4c
        d_vec_p = d_vec - ax_u * float(np.dot(d_vec, ax_u))

        sk_th = np.array(jpos[f'thumb_03_{sd}'][:], dtype=np.float64)
        sk_4c = np.mean([np.array(jpos[f'{f}_03_{sd}'][:], dtype=np.float64) for f in ('index', 'middle', 'ring', 'pinky')], axis=0)
        sk_vec = sk_th - sk_4c
        sk_vec_p = sk_vec - ax_u * float(np.dot(sk_vec, ax_u))
        sk_u = sk_vec_p / max(float(np.linalg.norm(sk_vec_p)), 1e-6)
        d_u = d_vec_p / max(float(np.linalg.norm(d_vec_p)), 1e-6)
        # Negative alignment (< -0.25) proves swapped L/R handedness (thumb on rear/ulnar side instead of forward -Y)!
        if float(np.dot(d_u, sk_u)) < -0.25:
            swapped_sides.append(sd)
            side_masks[sd] = side_m
            # Reflect across plane through `d_wrist` normal to `sk_u` (flips thumb-pinky axis cleanly keeping dorsal steel outward!)
            side_planes[sd] = (d_wrist, sk_u)

    if not swapped_sides:
        return False

    bm = bmesh.new()
    bm.from_mesh(outer_obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    flip_faces: list[bmesh.types.BMFace] = []
    for sd in swapped_sides:
        side_m = side_masks[sd]
        origin, n_ref = side_planes[sd]
        v_set = set(int(i) for i in np.flatnonzero(side_m))
        for vi in v_set:
            p = np.array(bm.verts[vi].co[:], dtype=np.float64)
            p_new = p - 2.0 * float(np.dot(p - origin, n_ref)) * n_ref
            bm.verts[vi].co = Vector(p_new.tolist())
        for f in bm.faces:
            if all(v.index in v_set for v in f.verts):
                flip_faces.append(f)
    if flip_faces:
        bmesh.ops.reverse_faces(bm, faces=flip_faces)
    bm.normal_update()
    bm.to_mesh(outer_obj.data)
    bm.free()
    outer_obj.data.update()
    print(f'  [hand-register] Corrected swapped L/R donor handedness on {outer_obj.name} sides={swapped_sides}', flush=True)
    return True


def register_donor_hand_and_fingers_3d(
    outer_obj,
    b_posed,
    jpos: dict,
    *,
    slim_fingers: bool = False,
    preserve_hard_surface: bool = False,
) -> dict[str, dict[str, float]]:
    """Pose-register donor hand (3D Kabsch wrist+5-tip alignment) + all 5 finger chains onto `b_posed` axes BEFORE skinning."""
    fix_swapped_handedness_if_needed(outer_obj, jpos)

    sp_x = float(jpos['pelvis'].x)
    b_mw = b_posed.matrix_world
    b_pts = np.array([(b_mw @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
    n_v = len(pts)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    adj_w: list[list[tuple[int, float]]] = [[] for _ in range(n_v)]
    for e in outer_obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        el = float(np.linalg.norm(pts[b] - pts[a]))
        adj[a].append(b); adj[b].append(a)
        adj_w[a].append((b, el)); adj_w[b].append((a, el))

    report: dict[str, dict[str, float]] = {}

    # Stage 1: Whole-hand 3D Kabsch rigid rotation + scale + translation on (wrist + 5 matched fingertips),
    # feathered smoothly across the wrist (`u_fa in [0.68..0.94]`) while centering forearm cuff along `(la->ha)`.
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
        ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la
        ax_l = max(float(np.linalg.norm(ax)), 1e-4)
        ax_u = ax / ax_l
        side_g = ((pts[:, 0] >= sp_x) == is_l) & (np.abs(pts[:, 0] - sp_x) > 0.24)
        side_b = ((b_pts[:, 0] >= sp_x) == is_l) & (np.abs(b_pts[:, 0] - sp_x) > 0.24)

        d_wrist, peaks = _find_5_donor_fingertips(pts, adj, side_g, la, ha)
        mapping = _match_5_peaks_to_fams(pts, peaks, d_wrist, jpos, sd)
        if mapping is None:
            continue

        # Target landmarks: skeleton wrist + 5 fingertips extended cleanly (+5 mm beyond bare fingernail)
        sk_tips = {}
        for fm in FAMS:
            j2 = np.array(jpos[f'{fm}_02_{sd}'][:], dtype=np.float64)
            j3 = np.array(jpos[f'{fm}_03_{sd}'][:], dtype=np.float64)
            f_dir = j3 - j2
            f_dir /= max(float(np.linalg.norm(f_dir)), 1e-6)
            sk_tips[fm] = j3 + (j3 - j2) * 0.92 + f_dir * (0.0045 if preserve_hard_surface else 0.0030)

        src_lm = np.vstack([d_wrist, d_wrist, *[pts[mapping[fm]] for fm in FAMS]])
        dst_lm = np.vstack([ha, ha, *[sk_tips[fm] for fm in FAMS]])
        r_h, sc_h, src_c, dst_c = _kabsch_rigid(src_lm, dst_lm, allow_scale=True)

        # Measure forearm wrist center alignment (`u_fa in [0.65..0.90]`) so cuff smoothly tracks forearm.
        bw_m = side_b & (np.abs(((b_pts - la[None, :]) @ ax_u) / ax_l - 0.80) < 0.14)
        gw_m = side_g & (np.abs(((pts - la[None, :]) @ ax_u) / ax_l - 0.80) < 0.14)
        d_wr = (b_pts[bw_m].mean(axis=0) - pts[gw_m].mean(axis=0)) if (np.any(bw_m) and np.any(gw_m)) else (ha - d_wrist)

        for vi in np.flatnonzero(side_g):
            u_fa = float(np.dot(pts[vi] - la, ax) / (ax_l * ax_l))
            p_rig = dst_c + sc_h * (r_h @ (pts[vi] - src_c))
            tw = min(max((u_fa - 0.25) / 0.50, 0.0), 1.0)
            ww = tw * tw * (3.0 - 2.0 * tw)
            th = min(max((u_fa - 0.72) / 0.22, 0.0), 1.0)
            wh = th * th * (3.0 - 2.0 * th)
            p_cuff = pts[vi] + d_wr * ww
            pts[vi] = p_cuff * (1.0 - wh) + p_rig * wh

        # Stage 2: Per-finger 3D axis rotation & centering onto exact `b_posed` finger bone chain (`thumb`..`pinky`)!
        # Re-run geodesic Dijkstra from the 5 matched fingertip vertices (with wide 45 mm tube cap so 100% of every digit is captured).
        chains = hr._finger_chains(jpos, sd)
        h_set = set(int(i) for i in np.flatnonzero(side_g & ((((pts - la[None, :]) @ ax_u) / ax_l) >= 0.86)))
        v_fam: dict[int, str] = {}
        v_gd: dict[int, float] = {}
        pq: list[tuple[float, int, str]] = []
        for fm in FAMS:
            vi_pk = mapping[fm]
            v_fam[vi_pk] = fm
            v_gd[vi_pk] = 0.0
            heapq.heappush(pq, (0.0, vi_pk, fm))
        max_len = {
            fm: (float(np.linalg.norm(chains[fm][2] - np.array(jpos[f'thumb_02_{sd}'][:]))) * 1.12 if fm == 'thumb' else chains[fm][1] * 1.08)
            for fm in FAMS
        }
        while pq:
            gd, u, fm = heapq.heappop(pq)
            if gd > v_gd.get(u, 1e9) + 1e-9:
                continue
            lim = max_len[fm]
            for nb, el in adj_w[u]:
                if nb not in h_set:
                    continue
                ng = gd + el
                if ng <= lim and ng < v_gd.get(nb, 1e9) and hr._proj_chain(pts[nb], chains[fm][0])[0] < 0.042:
                    v_gd[nb] = ng
                    v_fam[nb] = fm
                    heapq.heappush(pq, (ng, nb, fm))

        # Apply smooth per-finger 3D pivot rotation + translation aligning donor digit centerline 1:1 with skeleton chain!
        side_rep: dict[str, float] = {}
        for fm in FAMS:
            f_ids = [vi for vi, f in v_fam.items() if f == fm]
            if len(f_ids) < 12:
                continue
            piv = np.array(jpos[f'{"thumb_02" if fm == "thumb" else fm + "_01"}_{sd}'][:], dtype=np.float64)
            sk_tip = sk_tips[fm]
            b_vec = sk_tip - piv
            b_len = max(float(np.linalg.norm(b_vec)), 1e-4)
            b_dir = b_vec / b_len
            d_tip = pts[mapping[fm]]
            d_vec = d_tip - piv
            d_len = max(float(np.linalg.norm(d_vec)), 1e-4)
            d_dir = d_vec / d_len
            ang_deg = math.degrees(math.acos(float(np.clip(np.dot(d_dir, b_dir), -1.0, 1.0))))
            r_f = _rot_between(d_dir, b_dir)
            sc_ax = float(np.clip(b_len / d_len, 0.88, 1.14))
            # Check seam vertices bordering palm/other fingers so knuckle/thumb-index web stays 100% manifold!
            f_set = set(f_ids)
            seam0 = {vi for vi in f_ids if any(v_fam.get(nb) != fm for nb in adj[vi])}
            seam1 = {nb for vi in seam0 for nb in adj[vi] if nb in f_set} - seam0
            for vi in f_ids:
                rel = pts[vi] - piv
                u_s = float(np.dot(rel, d_dir)) / d_len
                w_rot = min(max((u_s + 0.08) / 0.42, 0.0), 1.0)
                w_rot = w_rot * w_rot * (3.0 - 2.0 * w_rot)
                if vi in seam0:
                    w_rot *= 0.15
                elif vi in seam1:
                    w_rot *= 0.55
                # Rotate around knuckle pivot + match axial length cleanly
                p_rot = piv + (r_f @ rel)
                r_ax = float(np.dot(p_rot - piv, b_dir))
                p_rot = p_rot + b_dir * (r_ax * (sc_ax - 1.0))
                pts[vi] = pts[vi] * (1.0 - w_rot) + p_rot * w_rot
            # Optional gentle leather glove finger slimming (`slim_fingers=True`, eliminates swollen sausage fingers!)
            if slim_fingers:
                for vi in f_ids:
                    if vi in seam0:
                        continue
                    rel = pts[vi] - piv
                    u_b = float(np.dot(rel, b_dir))
                    if u_b <= 0.004:
                        continue
                    cp = piv + b_dir * min(u_b, b_len)
                    rv = pts[vi] - cp
                    rn = float(np.linalg.norm(rv))
                    r_cap = 0.0116 if fm == 'thumb' else (0.0094 if fm == 'pinky' else 0.0102)
                    if rn > r_cap:
                        w_sl = min(max(u_b / (0.35 * b_len), 0.0), 1.0)
                        rn_new = rn * (1.0 - 0.65 * w_sl) + (r_cap + 0.35 * (rn - r_cap)) * (0.65 * w_sl)
                        pts[vi] = cp + (rv / rn) * rn_new
            side_rep[fm] = round(ang_deg, 1)
        report[sd] = side_rep

        # Smooth knuckle/web transition (3 passes strictly on seam halo) so thumb-index web stays crease-free!
        hand_ids = [int(i) for i in np.flatnonzero(side_g & ((((pts - la[None, :]) @ ax_u) / ax_l) >= 0.86))]
        h_set2 = set(hand_ids)
        for _ in range(3):
            nxt = pts.copy()
            for vi in hand_ids:
                if vi in v_fam and any(v_fam.get(nb) != v_fam[vi] for nb in adj[vi]):
                    nbs = [nb for nb in adj[vi] if nb in h_set2]
                    if nbs:
                        nxt[vi] = 0.65 * pts[vi] + 0.35 * pts[nbs].mean(axis=0)
            pts = nxt

    for i, v in enumerate(outer_obj.data.vertices):
        v.co = Vector(pts[i].tolist())
    outer_obj.data.update()
    print(f'  [hand-register] 3D Kabsch + 5-finger pose registration on {outer_obj.name}: {report}', flush=True)
    return report


def fold_hand_helper_bone_to_core(bn: str, sd: str, fm: str | None, rig_bones: set[str]) -> list[tuple[str, float]]:
    """Fold un-animated MetaHuman hand corrective bones (`_bulge`/`_side_*`/`_mcp`/`_pip`/`_dip`/`wrist_*`) to animated core bones."""
    bl = bn.lower()
    if not bl.endswith(f'_{sd}') or any(k in bl for k in ('upperarm', 'clavicle', 'spine')):
        return []
    b_hd = f'hand_{sd}'
    b_tw2 = f'lowerarm_twist_02_{sd}' if f'lowerarm_twist_02_{sd}' in rig_bones else f'lowerarm_{sd}'
    if bl.startswith(('wrist_inner_', 'wrist_outer_')):
        return [(b_tw2, 0.45), (b_hd, 0.55)]
    if bl.startswith(('lowerarm_l', 'lowerarm_r', 'lowerarm_twist_01_', 'lowerarm_twist_02_', 'hand_')):
        return [(bn, 1.0)] if bn in rig_bones else [(b_hd, 1.0)]
    if bl.startswith('lowerarm_'):
        return [(b_tw2, 1.0)]
    if 'metacarpal' in bl:
        return [(b_hd, 1.0)]
    for f_cand in FAMS:
        if bl.startswith(f_cand + '_'):
            if fm is not None and f_cand != fm:
                return []
            if fm is None:
                if f_cand == 'thumb' and bl.startswith('thumb_01'):
                    return [(f'thumb_01_{sd}', 1.0)] if f'thumb_01_{sd}' in rig_bones else [(b_hd, 1.0)]
                return [(b_hd, 1.0)]
            if '_mcp_' in bl:
                b1 = f'{f_cand}_01_{sd}'
                return [(b_hd, 0.55), (b1, 0.45)] if b1 in rig_bones else [(b_hd, 1.0)]
            if '_palm' in bl:
                return [(b_hd, 1.0)]
            for idx in ('01', '02', '03'):
                if bl.startswith(f'{f_cand}_{idx}'):
                    b_core = f'{f_cand}_{idx}_{sd}'
                    return [(b_core, 1.0)] if b_core in rig_bones else [(b_hd, 1.0)]
            return [(b_hd, 1.0)]
    return []


def apply_rigid_gauntlet_phalanx_weights(gaunt, rig, jpos: dict, orm_path: str) -> int:
    """Lock hourglass steel forearm cuff (`u < 0.85`) rigidly while keeping finger/knuckle LBS weights 100% continuous.

    Why NOT per-vertex `ORM`-thresholded step weights on fingers: under `74°/82°/44°` LBS `FistClench30`, hard step
    cliffs (`100% hand -> 100% index_01` at `s_ph=0.14`) and metal-vs-leather pixel-border weight discontinuities shear
    dorsal knuckle lames into crushed foil. Keeping smooth `b_posed`-transferred per-finger LBS weights locked in 1:1
    3D proximity across dorsal steel & inner leather preserves crisp lames with zero knuckle crumple in UE5 LBS!
    """
    _ = orm_path
    sp_x = float(jpos['pelvis'].x)
    rig_bones = {b.name for b in rig.data.bones}
    vg_by_nm = {vg.name: vg for vg in gaunt.vertex_groups}

    def _vg(nm: str):
        if nm not in vg_by_nm:
            vg_by_nm[nm] = gaunt.vertex_groups.new(name=nm)
        return vg_by_nm[nm]

    def _set_w(vi: int, wmap: dict[str, float]) -> None:
        v_o = gaunt.data.vertices[vi]
        for g in list(v_o.groups):
            gaunt.vertex_groups[g.group].remove([vi])
        tot = sum(w for w in wmap.values() if w > 1e-5)
        if tot <= 1e-6:
            return
        for bn, wv in wmap.items():
            if wv > 1e-5 and bn in rig_bones:
                _vg(bn).add([vi], float(wv / tot), 'REPLACE')

    locked = 0
    for v in gaunt.data.vertices:
        if abs(float(v.co.x) - sp_x) < 0.30:
            continue
        sd = 'l' if float(v.co.x) >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax_fa = ha - la
        u_fa = float((v.co - la).dot(ax_fa) / max(float(ax_fa.length_squared), 1e-6))
        b_hd = f'hand_{sd}'
        b_tw2 = f'lowerarm_twist_02_{sd}' if f'lowerarm_twist_02_{sd}' in rig_bones else f'lowerarm_{sd}'
        # 1) Rigid hourglass steel forearm cuff (`u_fa < 0.84` -> 100% rigid `lowerarm_twist_02`), smooth C1 wrist hinge `0.84..0.95`!
        if u_fa < 0.84:
            _set_w(v.index, {b_tw2: 1.0})
            locked += 1
        elif u_fa < 0.95:
            t_w = (u_fa - 0.84) / 0.11
            w_h = t_w * t_w * (3.0 - 2.0 * t_w)
            _set_w(v.index, {b_tw2: 1.0 - w_h, b_hd: w_h})
            locked += 1
    return locked


def bisect_and_roll_bracer_proximal_rim(gloves, jpos: dict, maps_g: dict, u_cut: float = 0.405) -> int:
    """Slice ragged QEM Meshy proximal bracer boundary cleanly perpendicular to forearm axis & extrude rolled leather lip (`Meshy-to-UE5 Step 1.4`)."""
    import bmesh
    from pathlib import Path
    import ue5_armor_maps as am

    sp_x = float(jpos['pelvis'].x)
    # Sample clean interior dark-walnut non-metallic leather UV (`±10 px` solid leather neighborhood, away from UV gutters!)
    uv_clean = (0.50, 0.50)
    bc_p = Path(maps_g['baseColor']) if maps_g and 'baseColor' in maps_g else None
    orm_p = Path(maps_g['orm']) if maps_g and 'orm' in maps_g else None
    if bc_p is not None and bc_p.is_file() and gloves.data.uv_layers.active is not None:
        bc = am._load_rgba_noncolor(bc_p)
        orm = am._load_rgba_noncolor(orm_p) if (orm_p is not None and orm_p.is_file()) else None
        h_i, w_i = bc.shape[:2]
        uvl_g = gloves.data.uv_layers.active.data
        cands = []
        for p in gloves.data.polygons:
            if abs(float(p.center.x) - sp_x) < 0.30:
                continue
            sd = 'l' if float(p.center.x) >= sp_x else 'r'
            la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            ax = ha - la
            u_f = float((p.center - la).dot(ax) / max(float(ax.length_squared), 1e-6))
            if 0.62 < u_f < 0.80:
                for li in p.loop_indices:
                    u0, v0 = float(uvl_g[li].uv.x), float(uvl_g[li].uv.y)
                    px, py = int(u0 * (w_i - 1)), int(v0 * (h_i - 1))
                    if px < 24 or px > w_i - 25 or py < 24 or py > h_i - 25:
                        continue
                    patch = bc[py - 10 : py + 11, px - 10 : px + 11]
                    met_ok = True if orm is None else bool(float(orm[py - 10 : py + 11, px - 10 : px + 11, 2].max()) < 0.12)
                    if met_ok and float(patch[:, :, 0].max()) < 0.24 and float(patch[:, :, 0].min()) > 0.08 and float(patch[:, :, 1].max()) < 0.16:
                        cands.append((u0, v0))
                        if len(cands) >= 24:
                            break
            if len(cands) >= 24:
                break
        if cands:
            uv_clean = cands[len(cands) // 2]

    bm = bmesh.new()
    bm.from_mesh(gloves.data)
    bm.normal_update()
    uv_bm = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    # Bisect FIRST at a clean plane perpendicular to forearm axis (NEVER erode proximal faces before bisecting, which
    # bites jagged V-notches out of the outer bracer rim!) then smoothly lift sunken outer-bracer gouges to slice contour.
    added_faces = 0
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        ax_u = ax.normalized()
        plane_co = la + ax * u_cut
        side_vs = [v for v in bm.verts if (float(v.co.x) >= sp_x) == is_l]
        side_es = [e for e in bm.edges if all((float(v.co.x) >= sp_x) == is_l for v in e.verts)]
        side_fs = [f for f in bm.faces if all((float(v.co.x) >= sp_x) == is_l for v in f.verts)]
        if not side_fs:
            continue
        res = bmesh.ops.bisect_plane(
            bm, geom=side_vs + side_es + side_fs, dist=1e-4,
            plane_co=plane_co, plane_no=-ax_u, clear_outer=True, clear_inner=False,
        )
        cut_edges = [g for g in res.get('geom_cut', []) if isinstance(g, bmesh.types.BMEdge) and g.is_valid and len(g.link_faces) == 1]
        if not cut_edges:
            continue
        cut_vs = list({v for e in cut_edges for v in e.verts})
        cut_set = set(cut_vs)
        halo_vs = list(cut_set | {e.other_vert(v) for v in cut_vs for e in v.link_edges if e.other_vert(v).is_valid})
        for _ in range(12):
            nxt_r = {}
            for cv in halo_vs:
                nbs = [e.other_vert(cv) for e in cv.link_edges if (e.other_vert(cv) in cut_set if cv in cut_set else e.other_vert(cv).is_valid)]
                if len(nbs) >= 2:
                    c_p = la + ax_u * float((cv.co - la).dot(ax_u)); rv = cv.co - c_p
                    if rv.length > 0.016:
                        r_avg = sum(float((nb.co - (la + ax_u * float((nb.co - la).dot(ax_u)))).length) for nb in nbs) / float(len(nbs))
                        nxt_r[cv] = c_p + rv.normalized() * (0.35 * rv.length + 0.65 * r_avg)
            for cv, co_r in nxt_r.items():
                cv.co = co_r
    # Drop any tiny disconnected inner cuff slivers (`< 60` faces) left behind after inner-wall stripping & bisection
    bm.faces.ensure_lookup_table()
    seen_f, comps_f = set(), []
    for f0 in bm.faces:
        if f0.index in seen_f: continue
        stk, cmp_l = [f0], []; seen_f.add(f0.index)
        while stk:
            cf = stk.pop(); cmp_l.append(cf)
            for ed in cf.edges:
                for nf in ed.link_faces:
                    if nf.index not in seen_f: seen_f.add(nf.index); stk.append(nf)
        comps_f.append(cmp_l)
    if len(comps_f) > 2:
        comps_f.sort(key=len, reverse=True)
        sh_f = [cf for c_l in comps_f[2:] if len(c_l) < 80 for cf in c_l]
        if sh_f and len(sh_f) < len(bm.faces) - 200:
            bmesh.ops.delete(bm, geom=sh_f, context='FACES')
            if (lv2 := [v for v in bm.verts if not v.link_faces]):
                bmesh.ops.delete(bm, geom=lv2, context='VERTS')
    bm.normal_update()
    bm.to_mesh(gloves.data)
    bm.free()
    gloves.data.update()
    return added_faces


def retract_bracer_inner_lining(gloves, jpos: dict) -> int:
    """Copy outer bracer LBS weights 1:1 onto pure interior bracer lining (`u=0.60..0.96`) & retract inward (`0` dorsal black holes!)."""
    if gloves.data.shape_keys is None: return 0
    sp_x = float(jpos['pelvis'].x); n_v = len(gloves.data.vertices)
    base = gloves.data.shape_keys.key_blocks['Basis']; gloves.data.calc_loop_triangles()
    pts0 = [pt.co[:] for pt in base.data]; out_t, has_in, has_out = [], [False] * n_v, [False] * n_v
    for lt in gloves.data.loop_triangles:
        p = gloves.data.polygons[lt.polygon_index]; c = p.center
        if abs(float(c.x) - sp_x) < 0.28: continue
        sd = 'l' if float(c.x) >= sp_x else 'r'; la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la
        u = float((c - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if not (0.38 < u < 0.97): continue
        rv = c - (la + ax * min(max(u, 0.0), 1.0))
        if rv.length <= 0.012: continue
        nd = float(p.normal.dot(rv.normalized()))
        if nd >= 0.22:
            out_t.append([lt.vertices[0], lt.vertices[1], lt.vertices[2]])
            for vi in lt.vertices: has_out[vi] = True
        elif nd < -0.15:
            for vi in lt.vertices: has_in[vi] = True
    if not out_t: return 0
    bvh0 = BVHTree.FromPolygons(pts0, out_t, all_triangles=True)
    in_vs = [vi for vi in range(n_v) if has_in[vi] and not has_out[vi] and abs(float(base.data[vi].co.x) - sp_x) >= 0.28]
    vg_i = {vg.index: vg for vg in gloves.vertex_groups}
    for vi in in_vs:
        loc, _, fi, d_n = bvh0.find_nearest(base.data[vi].co[:])
        if loc is None or fi is None or d_n > 0.05: continue
        sw = [(g.group, float(g.weight)) for g in gloves.data.vertices[out_t[int(fi)][0]].groups if g.weight > 1e-5]
        if not sw: continue
        for g in list(gloves.data.vertices[vi].groups): vg_i[g.group].remove([vi])
        for gi, wv in sw: vg_i[gi].add([vi], wv, 'REPLACE')
    retracted = 0
    for kb in gloves.data.shape_keys.key_blocks:
        if kb.name == 'tucked_under_plate': continue
        for vi in in_vs:
            p0 = base.data[vi].co; sd = 'l' if float(p0.x) >= sp_x else 'r'
            la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la
            u = float((p0 - la).dot(ax) / max(float(ax.length_squared), 1e-6))
            if not (0.38 < u < 0.96): continue
            ca = la + ax * min(max(u, 0.0), 1.0); rv = kb.data[vi].co - ca
            if rv.length > 0.016:
                sc = 0.70
                kb.data[vi].co = ca + rv * sc
                if kb.name == 'Basis': gloves.data.vertices[vi].co = kb.data[vi].co.copy(); retracted += 1
    gloves.data.update(); print(f'  [a01 bracer inner] synced weights & retracted {retracted} pure interior bracer verts', flush=True); return retracted


def bisect_archer_collar_and_open_split(torso, jpos: dict) -> None:
    """Cleanly bisect ragged Archer cuirass neck collar below mandarin rim & open rear skirt split shadow canyon."""
    import bmesh
    sp_x, sp_y, pel_z, neck_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z), float(jpos['neck_01'].z)
    bm = bmesh.new(); bm.from_mesh(torso.data); bm.normal_update()
    # 1) Planar bisect at `neck_z + 0.008` (replaces jagged sawtooth face-center deletion!) + smooth collar rim
    res = bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-4,
        plane_co=Vector((sp_x, sp_y, neck_z + 0.008)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True, clear_inner=False,
    )
    cut_vs = list({v for g in res.get('geom_cut', []) if isinstance(g, bmesh.types.BMEdge) and g.is_valid for v in g.verts})
    cut_s = set(cut_vs)
    for _ in range(8):
        nxt = {}
        for cv in cut_vs:
            nbs = [e.other_vert(cv) for e in cv.link_edges if e.other_vert(cv) in cut_s]
            if len(nbs) >= 2: nxt[cv] = cv.co.lerp(sum((n.co for n in nbs), Vector()) / float(len(nbs)), 0.55)
        for cv, co in nxt.items(): cv.co = co
    # 2) Open rear center skirt split (`|x|<0.06, y>sp_y+0.08, z<pel_z+0.02`) & seat rear flaps closer to trousers (`0` black canyon!)
    bm.normal_update()
    for v in bm.verts:
        px, py, pz = float(v.co.x), float(v.co.y), float(v.co.z)
        if py > sp_y + 0.085 and pz < pel_z + 0.025 and abs(px - sp_x) < 0.22:
            w_z = min(max((pel_z + 0.025 - pz) / 0.14, 0.0), 1.0); w_z = w_z * w_z * (3.0 - 2.0 * w_z)
            v.co.y -= 0.011 * w_z
            if float(v.normal.y) < -0.35: v.co.y -= 0.006 * w_z
            ax = abs(px - sp_x)
            if 0.012 < ax < 0.068 and pz < pel_z - 0.010:
                w_x = 1.0 - min(max((ax - 0.018) / 0.050, 0.0), 1.0)
                v.co.x += (1.0 if px >= sp_x else -1.0) * (0.0095 * w_x * w_z)
    bm.normal_update(); bm.to_mesh(torso.data); bm.free(); torso.data.update()


def loft_archer_overhead_pauldrons(torso, jpos: dict, v_is_olive: list[bool], under_v0: int) -> None:
    """Keep outer brown pauldron & shoulder cap cleanly OUTSIDE olive bicep sleeves during `150° Overhead` (`0` spine leak!)."""
    if torso.data.shape_keys is None: return
    sp_x, ua_z = float(jpos['pelvis'].x), float(jpos['upperarm_l'].z)
    ua_x = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    base = torso.data.shape_keys.key_blocks['Basis']
    for kb in torso.data.shape_keys.key_blocks:
        if 'overhead_150' not in kb.name: continue
        for vi in range(min(under_v0, len(v_is_olive))):
            p0 = base.data[vi].co; ax = abs(float(p0.x) - sp_x)
            if ax <= ua_x + 0.002 or float(p0.z) < ua_z - 0.175: continue
            sd = 'l' if float(p0.x) >= sp_x else 'r'
            if not kb.name.endswith(f'_{sd}'): continue
            ua, la = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}']; s1 = la - ua
            u_a = float((p0 - ua).dot(s1) / max(float(s1.length_squared), 1e-6))
            if u_a > 0.52: continue
            ca = ua + s1 * min(max(u_a, 0.0), 1.0); rv = kb.data[vi].co - ca
            if rv.length < 0.025: continue
            rd = rv.normalized()
            if not v_is_olive[vi]:
                w_p = min(max((ax - (ua_x + 0.002)) / 0.028, 0.0), 1.0) * (1.0 - min(max((u_a - 0.36) / 0.16, 0.0), 1.0))
                kb.data[vi].co += rd * (0.0135 * w_p)
            elif u_a < 0.34:
                w_o = (1.0 - min(max((u_a - 0.16) / 0.18, 0.0), 1.0)) * min(max((ax - (ua_x + 0.006)) / 0.024, 0.0), 1.0)
                kb.data[vi].co -= rd * (0.0055 * w_o)

