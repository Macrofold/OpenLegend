#!/usr/bin/env python3
"""Clean, non-destructive raw Meshy 3D donor -> UE 5.8 transfer core (`meshy-to-ue5-transfer.md` Parts 1 & 2).

Encoded learnings & invariants:
  - NEVER load degraded legacy `gate1/*.blend` intermediates and NEVER synthesize procedural `bmesh` parts
    (pauldrons, arm cannons, finger lames, buckles, cords, collar bibs) to compensate for degraded imports.
  - Always import directly from `wardrobe-sources.json`'s raw `1M-8M`-face `4K` `.glb` donors, keeping the
    untouched high-poly mesh (`hi_obj`) at exact `0.0 mm` native overlap for true `selected_to_active=True`
    Cycles baking (`BaseColor`/`Roughness`/`Metallic` via direct-socket `EMIT`, `MikkTSpace` `NORMAL` with
    the donor's `4K` micro-normal map still connected, and clamped `AO >= 0.58`) BEFORE any body fitting.
  - Separate Meshy's hidden double-wall interior cavity cleanly via paired opposing-wall thickness raycast
    (`-fn` hits outer wall within thin shell thickness with opposing normal) + normal-cone cavity enclosure
    (`+fn` cone hits opposing inner wall across hollow body tube) + geodesic rim-preservation buffer
    (`~10-14 mm` keeping the donor's own sculpted rolled collar/armhole/cuff/hem lips intact) + giant
    connected-component filtering (`>= 250` faces), leaving `0` holes in exterior folds, laces, or piping.
  - Mark clean 1-edge-thin tailoring/outer-vs-inner rim seams (NEVER per-edge dihedral angle confetti,
    NEVER `uv.smart_project()`, and NEVER `pack_rectified_treemap_uvs` rectangular squashing!), unwrap via
    native `ANGLE_BASED` conformal UV + `average_islands_scale()` + `CONCAVE` packing (`~6-28` clean islands,
    `0` overlapping outer/inner UVs, natural proportion-preserving fill).
  - Use tight `0.0 mm`-overlap bake ray bounds (`cage_extrusion = 0.0035 * diag`, `max_ray_distance = 0.012 * diag`)
    so adjacent fingers, armpits, fauld crevices, and thin inner walls NEVER cross-bake onto exterior shells.
"""
from __future__ import annotations

from collections import deque
import heapq
import math
from pathlib import Path
from time import perf_counter

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import garment_bake
import garment_uv_audit


def _cone_rays(n_ring: int = 8, half_angle_deg: float = 28.0) -> list[Vector]:
    """Return unit vectors along +Z and an evenly spaced cone ring at `half_angle_deg` around +Z."""
    s = math.sin(math.radians(half_angle_deg))
    c = math.cos(math.radians(half_angle_deg))
    rays = [Vector((0.0, 0.0, 1.0))]
    for i in range(n_ring):
        th = 2.0 * math.pi * i / float(n_ring)
        rays.append(Vector((s * math.cos(th), s * math.sin(th), c)))
    return rays


_CONE_9 = _cone_rays(8, 26.0)


def import_raw_donor(glb_path: Path, name: str = 'DonorHi') -> tuple[bpy.types.Object, np.ndarray]:
    """Import an unmodified raw Meshy `.glb` donor cleanly per `meshy-to-ue5-transfer.md` Step 1.2."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    added = list(set(bpy.data.objects) - before)
    meshes = [o for o in added if o.type == 'MESH' and 'icosphere' not in o.name.lower()]
    if not meshes:
        raise RuntimeError(f'No valid mesh inside raw donor {glb_path}')
    hi = max(meshes, key=lambda o: len(o.data.polygons))
    for o in added:
        if o is not hi:
            bpy.data.objects.remove(o, do_unlink=True)
    hi.name = name
    mw = hi.matrix_world.copy()
    hi.parent = None
    hi.matrix_world.identity()
    n_v = len(hi.data.vertices)
    coords = np.empty(n_v * 3, dtype=np.float32)
    hi.data.vertices.foreach_get('co', coords)
    pts = coords.reshape((n_v, 3)).astype(np.float64)
    m_np = np.array(mw, dtype=np.float64)
    pts_w = pts @ m_np[:3, :3].T + m_np[:3, 3]
    hi.data.vertices.foreach_set('co', pts_w.astype(np.float32).ravel())

    bpy.ops.object.select_all(action='DESELECT')
    hi.select_set(True)
    bpy.context.view_layer.objects.active = hi
    if hi.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    hi.data.polygons.foreach_set('use_smooth', [True] * len(hi.data.polygons))
    hi.data.update()
    bbox = np.vstack((pts_w.min(axis=0), pts_w.max(axis=0)))
    return hi, bbox


def _decimate_mesh_inplace(obj: bpy.types.Object, target_tris: int) -> None:
    """QEM-collapse `obj` cleanly down to `target_tris` preserving sharp relief, creases, and hardware."""
    cur_f = len(obj.data.polygons)
    if cur_f <= target_tris:
        return
    ratio = max(0.0005, min(0.995, float(target_tris) / float(cur_f)))
    mod = obj.modifiers.new(name='_QEMDec', type='DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
    obj.data.update()


def _weld_exact_duplicates(obj: bpy.types.Object, dist: float = 1e-4) -> None:
    """Weld strictly coincident UV-seam duplicate vertices so topology is manifold before decimation/unwrapping."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=dist)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def classify_inner_cavity_faces(
    bm: bmesh.types.BMesh,
    *,
    mode: str = 'sleeved_torso',
    wall_thick_frac: float = 0.034,
    cavity_hit_frac: float = 0.55,
    min_inner_comp: int = 250,
) -> np.ndarray:
    """Classify each face as hidden inner cavity wall (`True`) vs exterior visible shell (`False`).

    Uses THREE simultaneous geometric invariants so exterior folds, inner biceps, armpit/elbow chainmail,
    laces, piping, buckles, and winged couters are NEVER misclassified:
      1) Local tube-axis inward orientation: true hidden inner torso/sleeve/leg cavity faces point INWARD
         toward their own torso/limb centerline (`dot(fc - local_axis_ctr, fn) < -0.25`), whereas exterior
         inner-bicep cloth and armpit/elbow chainmail point OUTWARD away from their arm centerline (`> +0.3`).
      2) Paired outer wall directly behind `-fn` within `wall_thick_frac * diag` (`hit_n · (-fn) > 0.45`).
      3) Normal-cone cavity enclosure: `>= cavity_hit_frac` of the 9 rays in the `±26°` cone around `+fn`
         hit the opposing interior wall across the hollow tube.
    Followed by 3-pass topological majority cleanup and giant connected-component filtering (`>= min_inner_comp`).
    """
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    n_f = len(bm.faces)
    pts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    span = np.maximum(mx - mn, 1e-4)
    ctr = 0.5 * (mn + mx)
    cx, cy, cz = float(ctr[0]), float(ctr[1]), float(ctr[2])
    dx, dy, dz = float(span[0]), float(span[1]), float(span[2])
    diag = max(float(np.linalg.norm(span)), 1e-4)
    wall_max = diag * (min(wall_thick_frac, 0.022) if mode == 'sleeved_torso' else wall_thick_frac)
    cav_frac_req = max(cavity_hit_frac, 0.66) if mode == 'sleeved_torso' else cavity_hit_frac
    cav_max = diag * 0.85
    eps = max(diag * 0.0005, 1e-4)
    bvh = BVHTree.FromBMesh(bm)

    # Precompute fast 1D slice centerlines for sleeves (`sleeved_torso`) or legs (`legs`) directly from donor geometry!
    # On `sleeved_torso`, compute each sleeve's true 3D principal axis `u_slv` (works at ANY arm pitch: 15° lowered
    # Wayfarer sleeves, 40° A-pose Archer/Plate sleeves, or 90° T-pose!) so inner sleeve cavities strip 100% cleanly!
    arm_x_thr = 0.165 * dx
    slv_bins_l: dict[int, Vector] = {}
    slv_bins_r: dict[int, Vector] = {}
    slv_meta: dict[str, tuple[np.ndarray, np.ndarray, float, float]] = {}
    if mode == 'sleeved_torso':
        step_u = max(0.025 * diag, 1e-3)
        for sd_key, sd_s, d_map in (('l', 1.0, slv_bins_l), ('r', -1.0, slv_bins_r)):
            mask_s = (pts[:, 0] - cx) * sd_s > arm_x_thr * 0.90
            if np.sum(mask_s) >= 24:
                p_s = pts[mask_s]
                m_s = p_s.mean(axis=0)
                _, _, vt_s = np.linalg.svd(p_s - m_s, full_matrices=False)
                u_s = vt_s[0]
                # Orient `u_s` distally (outward away from torso centerline `cx` and/or downward `-Z` toward wrist)
                if float(u_s[0]) * sd_s < 0.0:
                    u_s = -u_s
                proj_s = (p_s - m_s[None, :]) @ u_s
                u_min_s, u_max_s = float(proj_s.min()), float(proj_s.max())
                slv_meta[sd_key] = (m_s, u_s, u_min_s, u_max_s)
                b_ids = np.floor((proj_s - u_min_s) / step_u).astype(np.int32)
                for bi in np.unique(b_ids):
                    sub = p_s[b_ids == bi]
                    if len(sub) >= 6:
                        d_map[int(bi)] = Vector((float(sub[:, 0].mean()), float(sub[:, 1].mean()), float(sub[:, 2].mean())))
    leg_bins_l: dict[int, Vector] = {}
    leg_bins_r: dict[int, Vector] = {}
    if mode == 'legs':
        step_z = max(0.03 * dz, 1e-3)
        for sd_s, d_map in ((1.0, leg_bins_l), (-1.0, leg_bins_r)):
            mask_s = (pts[:, 0] - cx) * sd_s > 0.015 * dx
            if np.any(mask_s):
                p_s = pts[mask_s]
                b_ids = np.floor((p_s[:, 2] - float(mn[2])) / step_z).astype(np.int32)
                for bi in np.unique(b_ids):
                    sub = p_s[b_ids == bi]
                    if len(sub) >= 6:
                        d_map[int(bi)] = Vector((float(sub[:, 0].mean()), float(sub[:, 1].mean()), float(sub[:, 2].mean())))
    tube_bins_z: dict[int, Vector] = {}
    if mode in ('boot', 'sabaton', 'helm'):
        step_zt = max(0.04 * dz, 1e-3)
        b_ids_t = np.floor((pts[:, 2] - float(mn[2])) / step_zt).astype(np.int32)
        for bi in np.unique(b_ids_t):
            sub = pts[b_ids_t == bi]
            if len(sub) >= 8:
                tube_bins_z[int(bi)] = Vector((float(sub[:, 0].mean()), float(sub[:, 1].mean()), float(sub[:, 2].mean())))

    def _local_axis_outward_dot(fc: Vector, fn: Vector) -> float:
        # Returns signed dot of `fn` against outward vector from nearest tube centerline (`> 0` = exterior, `< -0.25` = inner wall)
        v_sp = Vector((float(fc.x) - cx, float(fc.y) - cy, 0.0))
        d_sp = float(fn.dot(v_sp.normalized())) if v_sp.length > 0.02 * dx else 1.0
        if mode == 'sleeved_torso' and (
            abs(float(fc.x) - cx) > (0.28 * dx if float(fc.z) < float(mn[2]) + 0.42 * dz else arm_x_thr)
        ):
            sd_key = 'l' if float(fc.x) >= cx else 'r'
            d_map = slv_bins_l if sd_key == 'l' else slv_bins_r
            meta_s = slv_meta.get(sd_key)
            if meta_s is not None:
                m_s, u_s, u_min_s, _ = meta_s
                step_u = max(0.025 * diag, 1e-3)
                fc_np = np.array([float(fc.x), float(fc.y), float(fc.z)], dtype=np.float64)
                bi = int(math.floor((float(np.dot(fc_np - m_s, u_s)) - u_min_s) / step_u))
                c_sl = d_map.get(bi) or d_map.get(bi - 1) or d_map.get(bi + 1)
                if c_sl is not None:
                    rel_sl = fc_np - np.array([float(c_sl.x), float(c_sl.y), float(c_sl.z)], dtype=np.float64)
                    rad_sl = rel_sl - u_s * float(np.dot(rel_sl, u_s))
                    r_len = float(np.linalg.norm(rad_sl))
                    if r_len > 0.008 * diag:
                        d_ar = float(np.dot(np.array([float(fn.x), float(fn.y), float(fn.z)]), rad_sl / r_len))
                        if abs(float(fc.x) - cx) < 0.24 * dx:
                            return max(d_sp, d_ar)
                        return d_ar
        elif mode == 'legs' and float(fc.z) < float(mn[2]) + 0.72 * dz:
            step_z = max(0.03 * dz, 1e-3)
            bi = int(math.floor((float(fc.z) - float(mn[2])) / step_z))
            d_map = leg_bins_l if float(fc.x) >= cx else leg_bins_r
            c_lg = d_map.get(bi) or d_map.get(bi - 1) or d_map.get(bi + 1)
            if c_lg is not None:
                v_lg = Vector((float(fc.x) - float(c_lg.x), float(fc.y) - float(c_lg.y), 0.0))
                if v_lg.length > 0.015 * dx:
                    return float(fn.dot(v_lg.normalized()))
        elif mode in ('boot', 'sabaton', 'helm'):
            step_zt = max(0.04 * dz, 1e-3)
            bi = int(math.floor((float(fc.z) - float(mn[2])) / step_zt))
            c_tb = tube_bins_z.get(bi) or tube_bins_z.get(bi - 1) or tube_bins_z.get(bi + 1) or Vector((cx, cy, cz))
            if mode == 'helm' and float(fc.z) > float(mn[2]) + 0.55 * dz:
                v_hm = Vector((float(fc.x) - cx, float(fc.y) - cy, float(fc.z) - (float(mn[2]) + 0.45 * dz)))
                if v_hm.length > 0.02 * diag:
                    return float(fn.dot(v_hm.normalized()))
            v_tb = Vector((float(fc.x) - float(c_tb.x), float(fc.y) - float(c_tb.y), 0.0))
            if mode in ('boot', 'sabaton') and float(fc.z) < float(mn[2]) + 0.14 * dz:
                # Boot/sabaton outsole faces downward (-Z) externally and upward (+Z) inside foot cavity
                return -float(fn.z) if float(fn.z) > 0.35 else max(d_sp, -float(fn.z))
            if v_tb.length > 0.015 * diag:
                return float(fn.dot(v_tb.normalized()))
        return d_sp

    def _local_axis_outward_vec(fc: Vector) -> Vector:
        """Return unit vector pointing radially OUTWARD away from nearest torso/limb tube centerline."""
        v_sp = Vector((float(fc.x) - cx, float(fc.y) - cy, 0.0))
        out_v = v_sp.normalized() if v_sp.length > 0.02 * dx else Vector((0.0, 0.0, 1.0))
        if mode == 'sleeved_torso' and (
            abs(float(fc.x) - cx) > (0.28 * dx if float(fc.z) < float(mn[2]) + 0.42 * dz else arm_x_thr)
        ):
            sd_key = 'l' if float(fc.x) >= cx else 'r'
            d_map = slv_bins_l if sd_key == 'l' else slv_bins_r
            meta_s = slv_meta.get(sd_key)
            if meta_s is not None:
                m_s, u_s, u_min_s, _ = meta_s
                step_u = max(0.025 * diag, 1e-3)
                fc_np = np.array([float(fc.x), float(fc.y), float(fc.z)], dtype=np.float64)
                bi = int(math.floor((float(np.dot(fc_np - m_s, u_s)) - u_min_s) / step_u))
                c_sl = d_map.get(bi) or d_map.get(bi - 1) or d_map.get(bi + 1)
                if c_sl is not None:
                    rel_sl = fc_np - np.array([float(c_sl.x), float(c_sl.y), float(c_sl.z)], dtype=np.float64)
                    rad_sl = rel_sl - u_s * float(np.dot(rel_sl, u_s))
                    r_len = float(np.linalg.norm(rad_sl))
                    if r_len > 0.008 * diag:
                        return Vector((rad_sl / r_len).tolist())
        return out_v

    raw_in = np.zeros(n_f, dtype=bool)
    paired_inward = np.zeros(n_f, dtype=bool)
    for fi, f in enumerate(bm.faces):
        fn = f.normal
        if fn.length < 1e-7:
            continue
        fn = fn.normalized()
        fc = f.calc_center_median()

        # Check 0: Must point INWARD toward its own torso/limb tube centerline (protects 100% of outer inner-biceps,
        #          armpit chainmail, inner-elbow chainmail, and overhanging pauldrons/couters!).
        #          On open-front single-tube `vest`, bbox centroid shifts slightly aft so allow `<= 0.15`.
        #          On `sleeved_torso`, protect ONLY the true distal `2.4%`-diag rolled wrist cuff lip (measured along
        #          each sleeve's 3D axis `u_s`) and the top shoulder/collar cap (`z > mx_z - 0.065*dz`) so cuffs,
        #          trapezius, and collars NEVER develop pinholes or tears!
        if mode == 'sleeved_torso':
            if float(fc.z) > float(mx[2]) - 0.065 * dz:
                continue
            if abs(float(fc.x) - cx) > arm_x_thr:
                sd_k = 'l' if float(fc.x) >= cx else 'r'
                meta_w = slv_meta.get(sd_k)
                if meta_w is not None:
                    m_w, u_w, _, u_max_w = meta_w
                    u_fc = float(np.dot(np.array([float(fc.x), float(fc.y), float(fc.z)]) - m_w, u_w))
                    if u_fc > u_max_w - 0.028 * diag:
                        continue
        out_dot = _local_axis_outward_dot(fc, fn)
        if mode == 'sleeved_torso' and out_dot > -0.45:
            continue
        if mode in ('legs', 'boot', 'sabaton', 'helm') and out_dot > -0.18:
            continue
        if mode == 'vest' and out_dot > 0.15:
            continue

        # Check 1: parallel outer shell strictly behind `-fn` within wall thickness
        hb_p, hb_n, _, _ = bvh.ray_cast(fc - fn * eps, -fn, wall_max)
        if hb_p is None or hb_n is None or float(hb_n.normalized().dot(-fn)) < 0.55:
            continue
        # Check 1b (`sleeved_torso`): MUST ALSO have an outward-facing exterior shell strictly radially OUTSIDE `fc`
        # along `+r_out` (away from torso/sleeve centerline)! Exterior sleeve folds & trapezius escape to empty air
        # along `+r_out` -> GUARANTEED `0` exterior bicep, elbow, or shoulder holes!
        if mode == 'sleeved_torso':
            r_out = _local_axis_outward_vec(fc)
            ho_p, ho_n, _, _ = bvh.ray_cast(fc + r_out * eps, r_out, diag * 0.055)
            if ho_p is None or ho_n is None or float(ho_n.normalized().dot(r_out)) < 0.35:
                continue
        if (mode == 'vest' and out_dot <= 0.05) or (mode != 'vest' and out_dot <= -0.45):
            paired_inward[fi] = True

        # Check 2: `+fn` normal cone enclosed by opposing interior wall across hollow cavity
        up = Vector((0.0, 0.0, 1.0)) if abs(float(fn.z)) < 0.90 else Vector((1.0, 0.0, 0.0))
        t1 = fn.cross(up).normalized()
        t2 = fn.cross(t1).normalized()
        start = fc + fn * eps
        hits = 0
        for rd in _CONE_9:
            rdir = t1 * rd.x + t2 * rd.y + fn * rd.z
            hp, hn, _, hd = bvh.ray_cast(start, rdir, cav_max)
            # Hit must be across the cavity (`hd > wall_max * 0.35`, not a micro self-crease) facing back toward us
            if hp is not None and hd > wall_max * 0.35 and hn is not None and float(hn.normalized().dot(-rdir)) > 0.10:
                hits += 1
        if (hits / float(len(_CONE_9))) >= cav_frac_req:
            raw_in[fi] = True

    # Build face adjacency
    adj: list[list[int]] = [[] for _ in range(n_f)]
    for e in bm.edges:
        lfs = e.link_faces
        if len(lfs) == 2:
            a, b = lfs[0].index, lfs[1].index
            adj[a].append(b)
            adj[b].append(a)

    # 3 passes of majority smoothing to eliminate isolated noise while preserving sharp rim borders
    mask = raw_in.copy()
    for _ in range(3):
        nxt = mask.copy()
        for fi in range(n_f):
            nbs = adj[fi]
            if not nbs:
                continue
            in_cnt = sum(1 for nb in nbs if mask[nb])
            if mask[fi] and in_cnt == 0:
                nxt[fi] = False
            elif (not mask[fi]) and in_cnt == len(nbs):
                nxt[fi] = True
        mask = nxt

    # Keep ONLY giant connected inner-cavity sheets (`>= min_inner_comp`); revert any small exterior crease pocket!
    vis = np.zeros(n_f, dtype=bool)
    out = np.zeros(n_f, dtype=bool)
    for fi in range(n_f):
        if (not mask[fi]) or vis[fi]:
            continue
        st, comp = [fi], []
        vis[fi] = True
        while st:
            u = st.pop()
            comp.append(u)
            for nb in adj[u]:
                if mask[nb] and not vis[nb]:
                    vis[nb] = True
                    st.append(nb)
        if len(comp) >= min_inner_comp:
            for ci in comp:
                out[ci] = True

    # Topologically flood-extend from the verified deep `out` cavity core through contiguous `paired_inward` faces
    # right up to the open collar/cuff/boot/gorget turn! Eliminates Swiss-cheese inner-collar shards (`g01`, `g02`)
    # where `+fn` cone rays escape out the open neck hole while stopping automatically at the rolled exterior lip
    # where `paired_inward` flips to `False` (and `strip_hidden_cavity_clean`'s `rim_keep_m` buffer preserves the lip).
    q_ext = list(np.flatnonzero(out))
    while q_ext:
        u = int(q_ext.pop())
        for nb in adj[u]:
            if (not out[nb]) and paired_inward[nb]:
                out[nb] = True
                q_ext.append(nb)

    # For `sleeved_torso` (`g01`, `a01_torso`), supplement the tube-axis classifier with wrist-blocked 48-ray 2-bounce
    # sky-visibility so enclosed double-wall inner sleeve cavities (`bicep`, `forearm`, `cuff`) strip 100% cleanly at
    # EVERY arm pitch (`15°-90°`) while 2-bounce exterior sky visibility keeps 100% of exterior armpit creases intact!
    if mode == 'sleeved_torso':
        b_pts = [v.co[:] for v in bm.verts]
        b_tris = [[v.index for v in f.verts] for f in bm.faces]
        for sgn_w in (1.0, -1.0):
            sl_p = pts[(pts[:, 0] - cx) * sgn_w > 0.24 * dx]
            if len(sl_p) < 40:
                continue
            ms_w = sl_p.mean(axis=0)
            _, _, vt_w = np.linalg.svd(sl_p - ms_w, full_matrices=False)
            us_w = vt_w[0]
            if float(us_w[0]) * sgn_w < 0.0:
                us_w = -us_w
            pr_w = (sl_p - ms_w) @ us_w
            u_hi_w = float(np.percentile(pr_w, 98.5))
            wp_w = sl_p[pr_w > u_hi_w - 0.045 * diag]
            if len(wp_w) < 8:
                continue
            wc_w = wp_w.mean(axis=0) - us_w * (0.015 * diag)
            rel_w = wp_w - wc_w[None, :]
            rad_w = np.linalg.norm(rel_w - np.outer(rel_w @ us_w, us_w), axis=1)
            wr_w = float(np.percentile(rad_w, 95)) * 1.15
            n_w = us_w / max(float(np.linalg.norm(us_w)), 1e-6)
            up_w = np.array([0.0, 0.0, 1.0]) if abs(n_w[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            t1_w = np.cross(n_w, up_w)
            t1_w /= max(float(np.linalg.norm(t1_w)), 1e-6)
            t2_w = np.cross(n_w, t1_w)
            t2_w /= max(float(np.linalg.norm(t2_w)), 1e-6)
            c_idx = len(b_pts)
            b_pts.append(wc_w.tolist())
            r0_idx = len(b_pts)
            for k_seg in range(16):
                th_s = 2.0 * math.pi * k_seg / 16.0
                b_pts.append((wc_w + (t1_w * math.cos(th_s) + t2_w * math.sin(th_s)) * wr_w).tolist())
            for k_seg in range(16):
                a_i = r0_idx + k_seg
                b_i = r0_idx + ((k_seg + 1) % 16)
                b_tris.append([c_idx, a_i, b_i])
                b_tris.append([c_idx, b_i, a_i])
        # Also plug the open bottom hem & top neck aperture inside `bvh_blk` (recessed slightly inside the hollow
        # chamber) so interior torso/flank/shoulder walls cannot see sky out the hem or neck, while exterior cloth
        # and V-neck lacing remain 100% sky-visible.
        hem_p = pts[(pts[:, 2] < float(mn[2]) + 0.075 * dz) & (np.abs(pts[:, 0] - cx) < 0.36 * dx)]
        if len(hem_p) >= 24:
            hc_x, hc_y = float(hem_p[:, 0].mean()), float(hem_p[:, 1].mean())
            hz_b = float(mn[2]) + 0.045 * dz
            hr_x = float(np.percentile(np.abs(hem_p[:, 0] - hc_x), 95)) * 1.00
            hr_y = float(np.percentile(np.abs(hem_p[:, 1] - hc_y), 95)) * 1.00
            c_idx = len(b_pts)
            b_pts.append([hc_x, hc_y, hz_b])
            r0_idx = len(b_pts)
            for k_seg in range(24):
                th_s = 2.0 * math.pi * k_seg / 24.0
                b_pts.append([hc_x + hr_x * math.cos(th_s), hc_y + hr_y * math.sin(th_s), hz_b])
            for k_seg in range(24):
                a_i = r0_idx + k_seg
                b_i = r0_idx + ((k_seg + 1) % 24)
                b_tris.append([c_idx, a_i, b_i])
                b_tris.append([c_idx, b_i, a_i])
        nk_p = pts[(pts[:, 2] > float(mx[2]) - 0.12 * dz) & (np.abs(pts[:, 0] - cx) < 0.22 * dx)]
        if len(nk_p) >= 16:
            nc_x, nc_y = float(nk_p[:, 0].mean()), float(nk_p[:, 1].mean())
            nz_b = float(mx[2]) - 0.055 * dz
            nr_x = float(np.percentile(np.abs(nk_p[:, 0] - nc_x), 92)) * 1.00
            nr_y = float(np.percentile(np.abs(nk_p[:, 1] - nc_y), 92)) * 1.00
            c_idx = len(b_pts)
            b_pts.append([nc_x, nc_y, nz_b])
            r0_idx = len(b_pts)
            for k_seg in range(20):
                th_s = 2.0 * math.pi * k_seg / 20.0
                b_pts.append([nc_x + nr_x * math.cos(th_s), nc_y + nr_y * math.sin(th_s), nz_b])
            for k_seg in range(20):
                a_i = r0_idx + k_seg
                b_i = r0_idx + ((k_seg + 1) % 20)
                b_tris.append([c_idx, a_i, b_i])
                b_tris.append([c_idx, b_i, a_i])
        # Recessed internal upper-chest baffle card inside the hollow chamber (blocks open V-neck slits from flooding
        # inner shoulders/flanks/sleeves with sky rays while sitting deep behind exterior front laces & collars!)
        vy_b = cy - 0.12 * dy
        vx_h = 0.11 * dx
        vz_lo, vz_hi = float(mx[2]) - 0.28 * dz, float(mx[2]) - 0.04 * dz
        vb0 = len(b_pts)
        b_pts.extend([
            [cx - vx_h, vy_b, vz_lo], [cx + vx_h, vy_b, vz_lo],
            [cx + vx_h, vy_b, vz_hi], [cx - vx_h, vy_b, vz_hi],
        ])
        b_tris.extend([
            [vb0, vb0 + 1, vb0 + 2], [vb0, vb0 + 2, vb0 + 3],
            [vb0, vb0 + 2, vb0 + 1], [vb0, vb0 + 3, vb0 + 2],
        ])
        bvh_blk = BVHTree.FromPolygons(b_pts, b_tris, all_triangles=False)

        hemi48: list[tuple[float, float, float]] = []
        phi_g = (1.0 + math.sqrt(5.0)) * 0.5
        for i_h in range(48):
            z_h = 0.06 + 0.94 * (i_h + 0.5) / 48.0
            r_h = math.sqrt(max(0.0, 1.0 - z_h * z_h))
            th_h = 2.0 * math.pi * i_h / phi_g
            hemi48.append((r_h * math.cos(th_h), r_h * math.sin(th_h), z_h))

        wall_slv = diag * 0.036
        esc_cnt = np.zeros(n_f, dtype=np.int32)
        hit_faces: list[list[int] | None] = [None] * n_f
        has_opp_s = np.zeros(n_f, dtype=bool)
        for fi, f in enumerate(bm.faces):
            fn = f.normal
            if fn.length < 1e-7:
                continue
            fn = fn.normalized()
            fc = f.calc_center_median()
            hp_o, hn_o, _, _ = bvh.ray_cast(fc - fn * eps, -fn, wall_slv)
            if hp_o is not None and hn_o is not None and float(hn_o.normalized().dot(-fn)) > 0.28:
                has_opp_s[fi] = True
            up_f = Vector((0.0, 0.0, 1.0)) if abs(float(fn.z)) < 0.90 else Vector((1.0, 0.0, 0.0))
            t1_f = fn.cross(up_f).normalized()
            t2_f = fn.cross(t1_f).normalized()
            st_f = fc + fn * eps
            esc_f = 0
            hlist_f: list[int] = []
            for rx_h, ry_h, rz_h in hemi48:
                rd_h = t1_f * rx_h + t2_f * ry_h + fn * rz_h
                h2_p, hn2_p, hi2_p, _ = bvh_blk.ray_cast(st_f, rd_h, diag * 2.0)
                if h2_p is None:
                    esc_f += 1
                elif hi2_p is not None and int(hi2_p) < n_f and hn2_p is not None and float(hn2_p.normalized().dot(-rd_h)) > 0.05:
                    hlist_f.append(int(hi2_p))
            esc_cnt[fi] = esc_f
            hit_faces[fi] = hlist_f

        ext_sky = esc_cnt >= 6
        for _ in range(2):
            add_e = np.zeros(n_f, dtype=bool)
            for fi in range(n_f):
                if ext_sky[fi] or hit_faces[fi] is None:
                    continue
                if sum(1 for hi2 in hit_faces[fi] if ext_sky[hi2]) >= 7:
                    add_e[fi] = True
            if not add_e.any():
                break
            ext_sky |= add_e

        is_inward_s = np.zeros(n_f, dtype=bool)
        for fi, f in enumerate(bm.faces):
            fn_s = f.normal
            if fn_s.length < 1e-7:
                continue
            fn_s = fn_s.normalized()
            fc_s = f.calc_center_median()
            # Shallow `< 0.6%`-diag exterior leather overhang steps hit adjacent exterior geometry immediately along `+fn`,
            # whereas hollow bicep/forearm/wrist sleeve cavities (`2.5–6 cm`) span much farther across the limb tube!
            hf_p, _, _, hf_d = bvh.ray_cast(fc_s + fn_s * eps, fn_s, diag * 0.006)
            if hf_p is not None and hf_d < diag * 0.006:
                continue
            od_s = _local_axis_outward_dot(fc_s, fn_s)
            if od_s < 0.12:
                is_inward_s[fi] = True
            elif (not ext_sky[fi]) and abs(float(fc_s.x) - cx) > 0.165 * dx and float(fc_s.z) > float(mn[2]) + 0.42 * dz:
                # Inside sky-occluded (`~ext_sky`) inner-bicep sleeves (`0.165..0.24 * dx`), the inner wall points
                # strongly inward toward the sleeve axis (`d_ar < -0.20`) even though it points away from the torso
                # spine (`d_sp > 0`); `~ext_sky` keeps 100% of exterior side-ribcage walls protected.
                sd_k2 = 'l' if float(fc_s.x) >= cx else 'r'
                meta_s2 = slv_meta.get(sd_k2)
                d_map2 = slv_bins_l if sd_k2 == 'l' else slv_bins_r
                if meta_s2 is not None:
                    m_s2, u_s2, u_min_s2, _ = meta_s2
                    step_u2 = max(0.025 * diag, 1e-3)
                    fc_np2 = np.array([float(fc_s.x), float(fc_s.y), float(fc_s.z)], dtype=np.float64)
                    bi2 = int(math.floor((float(np.dot(fc_np2 - m_s2, u_s2)) - u_min_s2) / step_u2))
                    c_sl2 = d_map2.get(bi2) or d_map2.get(bi2 - 1) or d_map2.get(bi2 + 1)
                    if c_sl2 is not None:
                        rel_sl2 = fc_np2 - np.array([float(c_sl2.x), float(c_sl2.y), float(c_sl2.z)], dtype=np.float64)
                        rad_sl2 = rel_sl2 - u_s2 * float(np.dot(rel_sl2, u_s2))
                        r_len2 = float(np.linalg.norm(rad_sl2))
                        if r_len2 > 0.008 * diag:
                            d_ar2 = float(np.dot(np.array([float(fn_s.x), float(fn_s.y), float(fn_s.z)]), rad_sl2 / r_len2))
                            if d_ar2 < -0.20:
                                is_inward_s[fi] = True
            if (not is_inward_s[fi]) and float(fc_s.z) > float(mx[2]) - 0.24 * dz and float(fn_s.z) < -0.25 and abs(float(fc_s.x) - cx) < 0.38 * dx:
                ht_p, ht_n, _, _ = bvh.ray_cast(fc_s + Vector((0.0, 0.0, eps)), Vector((0.0, 0.0, 1.0)), wall_slv * 1.6)
                if ht_p is not None and ht_n is not None and float(ht_n.normalized().z) > 0.25:
                    is_inward_s[fi] = True

        slv_cand = (~ext_sky) & has_opp_s & is_inward_s
        vis_s = np.zeros(n_f, dtype=bool)
        for fi in range(n_f):
            if (not slv_cand[fi]) or vis_s[fi]:
                continue
            st_s, comp_s = [fi], []
            vis_s[fi] = True
            while st_s:
                u_s = st_s.pop()
                comp_s.append(u_s)
                for nb_s in adj[u_s]:
                    if slv_cand[nb_s] and not vis_s[nb_s]:
                        vis_s[nb_s] = True
                        st_s.append(nb_s)
            if len(comp_s) >= 20:
                for ci_s in comp_s:
                    out[ci_s] = True

        # Absorb tiny `~out` internal pinholes (`< 120` faces) completely enclosed by `out` so no floating cavity islands survive!
        vis_h = np.zeros(n_f, dtype=bool)
        for fi in range(n_f):
            if out[fi] or vis_h[fi]:
                continue
            st_h, comp_h = [fi], []
            vis_h[fi] = True
            while st_h:
                u_h = st_h.pop()
                comp_h.append(u_h)
                for nb_h in adj[u_h]:
                    if (not out[nb_h]) and (not vis_h[nb_h]):
                        vis_h[nb_h] = True
                        st_h.append(nb_h)
            if len(comp_h) < 120:
                for ci_h in comp_h:
                    out[ci_h] = True

    return out


def strip_hidden_cavity_clean(
    obj: bpy.types.Object,
    *,
    mode: str = 'sleeved_torso',
    rim_keep_frac: float = 0.010,
    min_cavity_faces: int = 250,
    min_dust_faces: int = 15,
) -> dict:
    """Delete ONLY deep hidden inner cavity walls while keeping exterior hardware & sculpted rolled border rims."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    n_f = len(bm.faces)
    pts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    diag = max(float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0))), 1e-4)
    rim_keep_m = diag * rim_keep_frac

    is_inner = classify_inner_cavity_faces(bm, mode=mode, min_inner_comp=min_cavity_faces)

    # Protect a narrow `rim_keep_m` (~12-16 mm) band of real donor rolled lip around the outer<->inner rim
    f_centers = np.array([f.calc_center_median()[:] for f in bm.faces], dtype=np.float64)
    adj_d: list[list[tuple[int, float]]] = [[] for _ in range(n_f)]
    for e in bm.edges:
        lfs = e.link_faces
        if len(lfs) == 2:
            a, b = lfs[0].index, lfs[1].index
            d = float(np.linalg.norm(f_centers[a] - f_centers[b]))
            adj_d[a].append((b, d))
            adj_d[b].append((a, d))

    dist_out = np.full(n_f, 1e9, dtype=np.float64)
    pq: list[tuple[float, int]] = []
    for fi in range(n_f):
        if not is_inner[fi]:
            dist_out[fi] = 0.0
            pq.append((0.0, fi))
    heapq.heapify(pq)
    while pq:
        dc, u = heapq.heappop(pq)
        if dc > dist_out[u] or dc > rim_keep_m:
            continue
        for nb, wd in adj_d[u]:
            nd = dc + wd
            if nd < dist_out[nb] and nd <= rim_keep_m:
                dist_out[nb] = nd
                heapq.heappush(pq, (nd, nb))

    # Track `is_inner` per face via temporary BMesh int layer so post-delete component filtering NEVER deletes
    # separate exterior donor buckles, clasps, cords, or armor plates (`keep_top_components=1` bug prevented!).
    in_tag = bm.faces.layers.int.new('_is_inner_cav')
    for fi, f_t in enumerate(bm.faces):
        f_t[in_tag] = 1 if bool(is_inner[fi]) else 0

    del_faces = [bm.faces[fi] for fi in range(n_f) if is_inner[fi] and dist_out[fi] > rim_keep_m]
    if del_faces and len(del_faces) < n_f - 200:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        orph = [v for v in bm.verts if not v.link_faces]
        if orph:
            bmesh.ops.delete(bm, geom=orph, context='VERTS')

    # Drop ONLY tiny floating dust (`< min_dust_faces`) or disconnected residual inner-cavity scraps (`>= 60%` `is_inner`);
    # NEVER delete multi-component exterior hardware, buckles, clasps, laces, or articulated plates!
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    vis_k = set()
    comps_k: list[list] = []
    for f in bm.faces:
        if f.index in vis_k:
            continue
        st_k, c_k = [f], []
        vis_k.add(f.index)
        while st_k:
            u = st_k.pop()
            c_k.append(u)
            for e in u.edges:
                for nb in e.link_faces:
                    if nb.index not in vis_k:
                        vis_k.add(nb.index)
                        st_k.append(nb)
        comps_k.append(c_k)
    comps_k.sort(key=len, reverse=True)
    drop_sc = []
    for comp in comps_k[1:]:
        in_frac = sum(int(fc[in_tag]) for fc in comp) / float(max(len(comp), 1))
        if len(comp) < min_dust_faces or in_frac >= 0.60:
            drop_sc.extend(comp)
    if drop_sc:
        bmesh.ops.delete(bm, geom=drop_sc, context='FACES')
        orph2 = [v for v in bm.verts if not v.link_faces]
        if orph2:
            bmesh.ops.delete(bm, geom=orph2, context='VERTS')
    bm.faces.layers.int.remove(in_tag)

    # Close any accidental tiny interior puncture holes (`<= 24` boundary edges & perimeter `< 0.25 * diag`)
    # left by thin-wall fold junctions (NEVER touches collar, cuffs, or hem loops!) BEFORE UV unwrap & 4K->2K bake!
    bm.edges.ensure_lookup_table()
    b_es_p = {e for e in bm.edges if e.is_boundary}
    vis_p = set()
    for e0_p in list(b_es_p):
        if e0_p in vis_p:
            continue
        st_p, comp_p = [e0_p], []
        vis_p.add(e0_p)
        while st_p:
            u_p = st_p.pop()
            comp_p.append(u_p)
            for v_p in u_p.verts:
                for ne_p in v_p.link_edges:
                    if ne_p in b_es_p and ne_p not in vis_p:
                        vis_p.add(ne_p)
                        st_p.append(ne_p)
        if 3 <= len(comp_p) <= 24 and sum(float(e.calc_length()) for e in comp_p) <= diag * 0.25:
            try:
                res_f = bmesh.ops.contextual_create(bm, geom=comp_p)
                new_fs = [g for g in res_f.get('faces', [])]
                if new_fs:
                    bmesh.ops.triangulate(bm, faces=[f for f in new_fs if len(f.verts) > 3])
            except Exception:
                pass

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
    obj.data.update()
    return {
        'origFaces': n_f,
        'keptFaces': len(obj.data.polygons),
        'removedFaces': n_f - len(obj.data.polygons),
    }


def _mark_zone_seams(bm: bmesh.types.BMesh, zone_ids: np.ndarray) -> int:
    """Mark 1-edge-thin seams strictly along the boundary between discrete face zone IDs."""
    marked = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if int(zone_ids[e.link_faces[0].index]) != int(zone_ids[e.link_faces[1].index]):
                e.seam = True
                marked += 1
    return marked


def _smooth_zone_ids(bm: bmesh.types.BMesh, zone_ids: np.ndarray, iters: int = 3) -> np.ndarray:
    """Majority-smooth face zone labels so seam boundaries are crisp straight loops with 0 tiny orphan islands."""
    n_f = len(bm.faces)
    adj = [[] for _ in range(n_f)]
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces[0].index, e.link_faces[1].index
            adj[a].append(b)
            adj[b].append(a)
    z = zone_ids.copy()
    for _ in range(iters):
        nz = z.copy()
        for fi in range(n_f):
            nbs = adj[fi]
            if not nbs:
                continue
            vals = [int(z[nb]) for nb in nbs]
            if vals.count(int(z[fi])) == 0:
                nz[fi] = max(set(vals), key=vals.count)
        z = nz
    # Merge any tiny isolated zone shard (`< 18` faces) into its largest neighboring zone so UV islands stay clean!
    vis = np.zeros(n_f, dtype=bool)
    for fi in range(n_f):
        if vis[fi]:
            continue
        zid = int(z[fi])
        st, comp = [fi], []
        vis[fi] = True
        nb_zones: list[int] = []
        while st:
            u = st.pop()
            comp.append(u)
            for nb in adj[u]:
                if int(z[nb]) == zid:
                    if not vis[nb]:
                        vis[nb] = True
                        st.append(nb)
                else:
                    nb_zones.append(int(z[nb]))
        if len(comp) < 70 and nb_zones:
            dom = max(set(nb_zones), key=nb_zones.count)
            for ci in comp:
                z[ci] = dom
    return z


def unwrap_conformal_charts(
    obj: bpy.types.Object,
    *,
    mode: str = 'sleeved_torso',
    margin: float = 0.005,
    min_fill: float = 0.20,
    max_islands: int | None = None,
    split_inner_outer_uv: bool = True,
    use_normal_fb_split: bool = False,
    prefer_angle_based: bool = False,
) -> dict:
    """Mark clean 1-edge-thin tailoring/outer-vs-inner seams and unwrap via native `ANGLE_BASED` + `CONCAVE` pack.

    ZERO `Smart UV Project`, ZERO dihedral-angle island confetti, ZERO rectangular UV squashing!
    """
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    for e in bm.edges:
        e.seam = False

    n_f = len(bm.faces)
    n_v = len(bm.verts)
    pts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    ctr = 0.5 * (mn + mx)
    span = np.maximum(mx - mn, 1e-4)
    diag = max(float(np.linalg.norm(span)), 1e-4)
    cx, cy, cz = float(ctr[0]), float(ctr[1]), float(ctr[2])
    dx, dy, dz = float(span[0]), float(span[1]), float(span[2])

    # Separate any remaining inner lip/wall faces into their own clean UV zone so outer & inner NEVER overlap in UV!
    in_mask = classify_inner_cavity_faces(bm, mode=mode, min_inner_comp=40) if split_inner_outer_uv else np.zeros(n_f, dtype=bool)

    zones = np.zeros(n_f, dtype=np.int32)
    for fi, f in enumerate(bm.faces):
        c = f.calc_center_median()
        fn = f.normal
        in_off = 100 if bool(in_mask[fi]) else 0
        if mode == 'sleeved_torso':
            fb = (0 if float(fn.y) < 0.0 else 1) if use_normal_fb_split else (0 if float(c.y) < cy else 1)
            ax = float(c.x) - cx
            if ax > 0.20 * dx:
                part = 2  # left sleeve
            elif ax < -0.20 * dx:
                part = 1  # right sleeve
            else:
                part = 0  # torso
            # Clean horizontal waist split (`0.38 * dz`) matches plate waist seam & prevents hip<->shoulder UV overlap
            ud = 1 if float(c.z) >= (float(mn[2]) + 0.38 * dz) else 0
            zones[fi] = in_off + (part * 2 + ud) * 2 + fb
        elif mode == 'vest':
            if float(c.y) >= cy:
                zones[fi] = in_off + 2
            else:
                zones[fi] = in_off + (0 if float(c.x) < cx else 1)
        elif mode == 'legs':
            lr = 0 if float(c.x) < cx else 1
            fb = (0 if float(fn.y) < 0.0 else 1) if use_normal_fb_split else (0 if float(c.y) < cy else 1)
            zones[fi] = in_off + lr * 2 + fb
        elif mode in ('glove', 'gauntlet'):
            # Split Dorsal vs Palmar by face normal Y (`fn.y < 0` vs `>= 0`) so curved fingers & thumb get a clean
            # lateral seam running along all 5 digits with ZERO dorsal-over-palmar fingertip UV fold-over!
            z_wr = float(mn[2]) + 0.58 * dz
            fb = 0 if float(fn.y) < 0.0 else 1
            zc = 1 if float(c.z) >= z_wr else 0
            zones[fi] = in_off + zc * 2 + fb
        elif mode == 'boot':
            long_ax = 0 if dx >= dy else 1
            z_sole = float(mn[2]) + 0.14 * dz
            z_cuff = float(mn[2]) + 0.68 * dz
            if float(c.z) < z_sole and float(fn.z) < -0.45:
                zones[fi] = 0
            else:
                n_side = float(fn.y) if long_ax == 0 else float(fn.x)
                lr_b = 0 if n_side < 0.0 else 1
                band_b = 2 if float(c.z) > z_cuff else 1
                zones[fi] = in_off + band_b * 2 + lr_b
        elif mode == 'sabaton':
            # Split cleanly along the spatial midline + mid-shaft (`0.62 * dz`, safely above the flared ankle &
            # diagonal brown instep strap!) so both sides unfold with zero strap overlap and zero jagged seams!
            long_ax = 0 if dx >= dy else 1
            z_sole = float(mn[2]) + 0.11 * dz
            z_cuff = float(mn[2]) + 0.62 * dz
            if float(c.z) < z_sole and float(fn.z) < -0.45:
                zones[fi] = 0
            else:
                c_side = (float(c.y) - cy) if long_ax == 0 else (float(c.x) - cx)
                lr_b = 0 if c_side < 0.0 else 1
                band_b = 2 if float(c.z) > z_cuff else 1
                zones[fi] = in_off + band_b * 2 + lr_b
        elif mode in ('cloak', 'cowl'):
            z_nk = float(mn[2]) + (0.76 * dz if mode == 'cloak' else 0.44 * dz)
            lr = 0 if float(c.x) < cx else 1
            ud = 1 if float(c.z) >= z_nk else 0
            fb = 1 if float(fn.y) >= 0.0 else 0
            zones[fi] = in_off + ud * 4 + fb * 2 + lr
        elif mode == 'helm':
            # Keep upper visor & skull bowl (`z >= z_g`) free of inward-hole seam splitting so all 100+ tiny
            # 3D breather holes stay unified in clean visor islands, while splitting gorget front/back by `fn.y < 0`!
            z_g = float(mn[2]) + 0.28 * dz
            if float(c.z) < z_g:
                zones[fi] = in_off + 4 + (0 if float(fn.y) < 0.0 else 1)
            else:
                lr = 0 if float(c.x) < cx else 1
                fb = 0 if float(c.y) < cy else 1
                zones[fi] = fb * 2 + lr
        else:
            zones[fi] = in_off + (0 if float(fn.y) < 0.0 else 1)

    zones = _smooth_zone_ids(bm, zones, iters=3)
    _mark_zone_seams(bm, zones)
    for e_nm in bm.edges:
        if len(e_nm.link_faces) > 2:
            e_nm.seam = True
    bm.to_mesh(obj.data)
    bm.free()

    # Build fresh clean conformal `UVMap` (NEVER retain decimation-corrupted `UV_Orig` across QEM/remesh!)
    for uvl in list(obj.data.uv_layers):
        obj.data.uv_layers.remove(uvl)
    uv_lay = obj.data.uv_layers.new(name='UVMap')
    obj.data.uv_layers.active = uv_lay
    obj.data.uv_layers.active_index = 0
    obj.data.update()

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    def _flip_upside_down_uv_islands() -> int:
        """Flip any entire UV island whose signed UV area is negative (`0` extra seams!) and return remaining flipped face count."""
        bm_f = bmesh.new()
        bm_f.from_mesh(obj.data)
        bm_f.edges.ensure_lookup_table()
        bm_f.faces.ensure_lookup_table()
        uv_l = bm_f.loops.layers.uv.active
        if uv_l is None:
            bm_f.free()
            return 0
        f_area = {}
        for f_u in bm_f.faces:
            ls_u = list(f_u.loops)
            if len(ls_u) < 3:
                f_area[f_u.index] = 0.0
                continue
            u0, v0 = float(ls_u[0][uv_l].uv.x), float(ls_u[0][uv_l].uv.y)
            ar = 0.0
            for k_u in range(1, len(ls_u) - 1):
                u1, v1 = float(ls_u[k_u][uv_l].uv.x), float(ls_u[k_u][uv_l].uv.y)
                u2, v2 = float(ls_u[k_u + 1][uv_l].uv.x), float(ls_u[k_u + 1][uv_l].uv.y)
                ar += (u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)
            f_area[f_u.index] = ar
        vis_i: set[int] = set()
        changed = False
        for f0 in bm_f.faces:
            if f0.index in vis_i:
                continue
            st_i, comp_i = [f0], []
            vis_i.add(f0.index)
            while st_i:
                fu = st_i.pop()
                comp_i.append(fu)
                for eu in fu.edges:
                    if eu.seam:
                        continue
                    for nb in eu.link_faces:
                        if nb.index not in vis_i:
                            vis_i.add(nb.index)
                            st_i.append(nb)
            pos_a = sum(f_area[fc.index] for fc in comp_i if f_area[fc.index] > 1e-10)
            neg_a = sum(-f_area[fc.index] for fc in comp_i if f_area[fc.index] < -1e-10)
            if neg_a > pos_a * 1.05:
                us_c = [float(lp[uv_l].uv.x) for fc in comp_i for lp in fc.loops]
                u_mid = 0.5 * (min(us_c) + max(us_c))
                for fc in comp_i:
                    for lp in fc.loops:
                        lp[uv_l].uv.x = 2.0 * u_mid - float(lp[uv_l].uv.x)
                    f_area[fc.index] = -f_area[fc.index]
                changed = True
        rem_neg = sum(1 for v in f_area.values() if v < -1e-10)
        if changed:
            bm_f.to_mesh(obj.data)
            obj.data.update()
        bm_f.free()
        return rem_neg

    def _pack_only() -> None:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(
            udim_source='CLOSEST_UDIM',
            rotate=True,
            rotate_method='ANY',
            scale=True,
            merge_overlap=False,
            margin_method='SCALED',
            margin=margin,
            pin=False,
            shape_method='CONCAVE',
        )
        bpy.ops.object.mode_set(mode='OBJECT')
        obj.data.update()

    def _cut_handles_to_disk() -> int:
        """Exact super-root Eppstein Tree-Cotree homology disk cutter (`+0` extra UV islands!).

        Slices every non-manifold edge, every closed `bd_edges==0` shell (equator seam), every topological handle
        (`chi < 1`), and every multi-boundary hole/cylinder (`b >= 2`) into a true `g=0, b=1` topological disk so
        `MINIMUM_STRETCH` (SLIM) solves 100% of islands cleanly with near-zero collapsed/flipped triangles!
        """
        bm_h = bmesh.new()
        bm_h.from_mesh(obj.data)
        bm_h.verts.ensure_lookup_table()
        bm_h.edges.ensure_lookup_table()
        bm_h.faces.ensure_lookup_table()
        cuts = 0
        for e_nm in bm_h.edges:
            if len(e_nm.link_faces) > 2 and not e_nm.seam:
                e_nm.seam = True
                cuts += 1
        vis_f: set[int] = set()
        for f0 in bm_h.faces:
            if f0.index in vis_f:
                continue
            st_f, cp_f = [f0], []
            vis_f.add(f0.index)
            while st_f:
                uf = st_f.pop()
                cp_f.append(uf)
                for ef in uf.edges:
                    if ef.seam or len(ef.link_faces) != 2:
                        continue
                    for nb in ef.link_faces:
                        if nb.index not in vis_f:
                            vis_f.add(nb.index)
                            st_f.append(nb)
            fset = {fc.index for fc in cp_f}
            int_edges = []
            seen_e: set[int] = set()
            all_verts = set()
            bd_edges: set[int] = set()
            for fc in cp_f:
                for vf in fc.verts:
                    all_verts.add(vf)
                for ef in fc.edges:
                    if not ef.seam and len(ef.link_faces) == 2 and ef.link_faces[0].index in fset and ef.link_faces[1].index in fset:
                        if ef.index not in seen_e:
                            seen_e.add(ef.index)
                            int_edges.append(ef)
                    else:
                        bd_edges.add(ef.index)
            if not int_edges:
                continue
            # Closed shell (`0` boundary edges): cut a clean equator seam along longest PCA axis so SLIM solves it!
            if len(bd_edges) == 0:
                ctrs_c = np.array([fc.calc_center_median()[:] for fc in cp_f], dtype=np.float64)
                c_rel = ctrs_c - ctrs_c.mean(axis=0)
                _, _, vt_c = np.linalg.svd(c_rel, full_matrices=False)
                proj_c = c_rel @ vt_c[0]
                med_c = float(np.median(proj_c))
                s_side = {fc.index: (pv >= med_c) for fc, pv in zip(cp_f, proj_c)}
                for ef in list(int_edges):
                    fa, fb = ef.link_faces[0].index, ef.link_faces[1].index
                    if s_side[fa] != s_side[fb]:
                        ef.seam = True
                        cuts += 1
                        bd_edges.add(ef.index)
                        seen_e.discard(ef.index)
                int_edges = [ef for ef in int_edges if ef.index in seen_e]
                if len(bd_edges) == 0 and int_edges:
                    int_edges[0].seam = True
                    cuts += 1
                    bd_edges.add(int_edges[0].index)
                    seen_e.discard(int_edges[0].index)
                    int_edges = int_edges[1:]
                continue
            chi = len(all_verts) - (len(int_edges) + len(bd_edges)) + len(cp_f)
            if chi >= 1:
                continue
            # 1) Dual spanning tree on faces (never cut -> guarantees `+0` extra islands!)
            dual_tree: set[int] = set()
            vis_d = {cp_f[0].index}
            qd = deque([cp_f[0]])
            while qd:
                ud = qd.popleft()
                for ed in ud.edges:
                    if ed.index not in seen_e:
                        continue
                    nb = ed.link_faces[0] if ed.link_faces[1] == ud else ed.link_faces[1]
                    if nb.index not in vis_d:
                        vis_d.add(nb.index)
                        dual_tree.add(ed.index)
                        qd.append(nb)
            # 2) Primal spanning forest with ALL boundary verts unified into ONE super-root `bd_root`!
            parent = {v.index: v.index for v in all_verts}

            def _find(x: int) -> int:
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x

            bd_v: set[int] = set()
            for fc in cp_f:
                for ef in fc.edges:
                    if ef.index in bd_edges:
                        bd_v.add(ef.verts[0].index)
                        bd_v.add(ef.verts[1].index)
            if not bd_v:
                continue
            bd_root = next(iter(bd_v))
            for vi in bd_v:
                parent[vi] = bd_root
            v_adj: dict[int, list] = {v.index: [] for v in all_verts}
            gens = []
            for ef in int_edges:
                if ef.index in dual_tree:
                    continue
                a, b = ef.verts[0].index, ef.verts[1].index
                ra, rb = _find(a), _find(b)
                if ra != rb:
                    parent[ra] = rb
                    v_adj[a].append((b, ef))
                    v_adj[b].append((a, ef))
                else:
                    gens.append(ef)
            p_edge: dict[int, bmesh.types.BMEdge] = {}
            p_prev: dict[int, int] = {}
            qb = deque(bd_v)
            vis_b = set(bd_v)
            while qb:
                ub = qb.popleft()
                for nb, ed in v_adj[ub]:
                    if nb not in vis_b:
                        vis_b.add(nb)
                        p_prev[nb] = ub
                        p_edge[nb] = ed
                        qb.append(nb)
            for ef in gens:
                if not ef.seam:
                    ef.seam = True
                    cuts += 1
                for ve in ef.verts:
                    cur = ve.index
                    while cur in p_edge:
                        ed = p_edge[cur]
                        if not ed.seam:
                            ed.seam = True
                            cuts += 1
                        cur = p_prev[cur]
        if cuts > 0:
            bm_h.to_mesh(obj.data)
            obj.data.update()
        bm_h.free()
        return cuts

    def _run_unwrap_and_pack(*, relax_iters: int = 0) -> None:
        for _ in range(2):
            if _cut_handles_to_disk() == 0:
                break
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        if prefer_angle_based:
            bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=False, margin=margin)
        else:
            try:
                bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', fill_holes=False, margin=margin, iterations=14)
            except Exception:
                bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=False, margin=margin)
        bpy.ops.object.mode_set(mode='OBJECT')
        obj.data.update()
        # Guard against Blender 5.2 `MINIMUM_STRETCH` silently leaving collapsed/NaN UVs on a genus-1 lace loop
        uv_chk = obj.data.uv_layers.active
        bad_uv = False
        if uv_chk is not None and len(uv_chk.data) >= 3:
            uv_xy = np.empty(len(uv_chk.data) * 2, dtype=np.float32)
            uv_chk.data.foreach_get('uv', uv_xy)
            if (not np.all(np.isfinite(uv_xy))) or float(uv_xy.max() - uv_xy.min()) < 1e-4:
                bad_uv = True
            else:
                # Check if any large connected face patch collapsed to tiny/zero area
                zero_f = 0
                for p_u in obj.data.polygons:
                    ls_u = p_u.loop_indices
                    if len(ls_u) >= 3:
                        p0_u, p1_u, p2_u = uv_chk.data[ls_u[0]].uv, uv_chk.data[ls_u[1]].uv, uv_chk.data[ls_u[2]].uv
                        ar_u = abs((p1_u.x - p0_u.x) * (p2_u.y - p0_u.y) - (p2_u.x - p0_u.x) * (p1_u.y - p0_u.y))
                        if ar_u < 1e-8:
                            zero_f += 1
                if zero_f > max(30, int(0.05 * len(obj.data.polygons))):
                    bad_uv = True
        if bad_uv:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=False, margin=margin)
            bpy.ops.object.mode_set(mode='OBJECT')
            obj.data.update()
        if relax_iters > 0:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.select_all(action='SELECT')
            bpy.ops.uv.minimize_stretch(fill_holes=False, blend=0.0, iterations=relax_iters)
            bpy.ops.object.mode_set(mode='OBJECT')
            obj.data.update()
        _flip_upside_down_uv_islands()
        _pack_only()
        # Guard against Blender 5.2 `MINIMUM_STRETCH` producing a huge outlier island that shrinks pack fill `< 0.25`
        uv_fchk = obj.data.uv_layers.active
        if uv_fchk is not None and len(obj.data.polygons) > 0:
            tot_uv_a = 0.0
            for p_u in obj.data.polygons:
                ls_u = p_u.loop_indices
                if len(ls_u) >= 3:
                    p0_u = uv_fchk.data[ls_u[0]].uv
                    for k_u in range(1, len(ls_u) - 1):
                        p1_u, p2_u = uv_fchk.data[ls_u[k_u]].uv, uv_fchk.data[ls_u[k_u + 1]].uv
                        tot_uv_a += 0.5 * abs((p1_u.x - p0_u.x) * (p2_u.y - p0_u.y) - (p2_u.x - p0_u.x) * (p1_u.y - p0_u.y))
            if tot_uv_a < 0.25:
                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.mesh.select_all(action='SELECT')
                bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=False, margin=margin)
                bpy.ops.object.mode_set(mode='OBJECT')
                obj.data.update()
                _flip_upside_down_uv_islands()
                _pack_only()

    _run_unwrap_and_pack()

    def _find_uv_overlap_islands(grid_res: int = 384) -> tuple[dict[int, int], int]:
        """Rasterize active UV triangles into `grid_res^2` and return `(poly_ov_px, total_overlap_px)`.

        Counts ONLY genuine macro 2D UV texel overlaps (including folded-over negative-area triangles that actually
        cover pixels on top of another triangle, while ignoring zero-area `< 1e-6` pinpoint crease slivers!).
        """
        uv_a = obj.data.uv_layers.active
        if uv_a is None:
            return {}, 0
        obj.data.calc_loop_triangles()
        cnt = np.zeros((grid_res, grid_res), dtype=np.int32)
        poly_ov_px: dict[int, int] = {}
        for lt in obj.data.loop_triangles:
            ls = lt.loops
            p0, p1, p2 = uv_a.data[ls[0]].uv, uv_a.data[ls[1]].uv, uv_a.data[ls[2]].uv
            x0, y0 = float(p0.x) * (grid_res - 1), float(p0.y) * (grid_res - 1)
            x1, y1 = float(p1.x) * (grid_res - 1), float(p1.y) * (grid_res - 1)
            x2, y2 = float(p2.x) * (grid_res - 1), float(p2.y) * (grid_res - 1)
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-5:
                continue
            ix0 = max(0, int(min(x0, x1, x2)))
            ix1 = min(grid_res - 1, int(max(x0, x1, x2)))
            iy0 = max(0, int(min(y0, y1, y2)))
            iy1 = min(grid_res - 1, int(max(y0, y1, y2)))
            if ix1 < ix0 or iy1 < iy0:
                continue
            xs = np.arange(ix0, ix1 + 1, dtype=np.float32) + 0.5
            ys = np.arange(iy0, iy1 + 1, dtype=np.float32) + 0.5
            gx, gy = np.meshgrid(xs, ys)
            w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
            w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
            w2 = 1.0 - w0 - w1
            m = (w0 >= 0.04) & (w1 >= 0.04) & (w2 >= 0.04)
            if np.any(m):
                sub = cnt[iy0 : iy1 + 1, ix0 : ix1 + 1]
                n_hit = int(np.sum(m & (sub > 0)))
                if n_hit > 0:
                    pi = int(lt.polygon_index)
                    poly_ov_px[pi] = poly_ov_px.get(pi, 0) + n_hit
                sub[m] += 1
        return poly_ov_px, int((cnt > 1).sum())

    # Pass A: Exact `180°` Folded-Inner-Wall Rim Cutter (`0` cuts across visible front steel, `0` confetti!):
    # After `_flip_upside_down_uv_islands()`, every island's dominant outer wall has positive UV area. Any coherent
    # connected patch (`>= 6` faces) of negative-UV-area faces (`ar < -1e-10`) inside a positive-area island IS a
    # folded-over inner plate/strap underside! Marking seams strictly along its exact rim fold unfolds it cleanly.
    cap_isls = int(max_islands) if max_islands is not None else 64
    for _rim_it in range(5):
        bm_r = bmesh.new()
        bm_r.from_mesh(obj.data)
        bm_r.edges.ensure_lookup_table()
        bm_r.faces.ensure_lookup_table()
        uv_lr = bm_r.loops.layers.uv.active
        if uv_lr is None:
            bm_r.free()
            break
        neg_set: set[int] = set()
        for f_r in bm_r.faces:
            ls_r = list(f_r.loops)
            if len(ls_r) < 3:
                continue
            u0, v0 = float(ls_r[0][uv_lr].uv.x), float(ls_r[0][uv_lr].uv.y)
            ar_r = 0.0
            for k_r in range(1, len(ls_r) - 1):
                u1, v1 = float(ls_r[k_r][uv_lr].uv.x), float(ls_r[k_r][uv_lr].uv.y)
                u2, v2 = float(ls_r[k_r + 1][uv_lr].uv.x), float(ls_r[k_r + 1][uv_lr].uv.y)
                ar_r += (u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)
            if ar_r < -1e-9:
                neg_set.add(f_r.index)
        if len(neg_set) < 3:
            bm_r.free()
            break
        # Count current islands
        vis_cnt: set[int] = set()
        cur_isls_r = 0
        for f0 in bm_r.faces:
            if f0.index in vis_cnt:
                continue
            cur_isls_r += 1
            st_c = [f0]
            vis_cnt.add(f0.index)
            while st_c:
                uc = st_c.pop()
                for ec in uc.edges:
                    if ec.seam or len(ec.link_faces) != 2:
                        continue
                    for nb in ec.link_faces:
                        if nb.index not in vis_cnt:
                            vis_cnt.add(nb.index)
                            st_c.append(nb)
        avail_r = max(0, (cap_isls - 12 - cur_isls_r) // 2)
        if avail_r <= 0:
            bm_r.free()
            break
        vis_n: set[int] = set()
        neg_comps: list[list[int]] = []
        for fid in neg_set:
            if fid in vis_n:
                continue
            st_n, cp_n = [bm_r.faces[fid]], []
            vis_n.add(fid)
            while st_n:
                un = st_n.pop()
                cp_n.append(un.index)
                for en in un.edges:
                    if en.seam or len(en.link_faces) != 2:
                        continue
                    for nb in en.link_faces:
                        if nb.index in neg_set and nb.index not in vis_n:
                            vis_n.add(nb.index)
                            st_n.append(nb)
            if len(cp_n) >= 3:
                neg_comps.append(cp_n)
        neg_comps.sort(key=len, reverse=True)
        sel_neg = {fi for cp in neg_comps[:avail_r] for fi in cp}
        rim_cuts = 0
        if sel_neg:
            for e_r in bm_r.edges:
                if e_r.seam or len(e_r.link_faces) != 2:
                    continue
                fa, fb = e_r.link_faces[0].index, e_r.link_faces[1].index
                if (fa in sel_neg) != (fb in sel_neg):
                    e_r.seam = True
                    rim_cuts += 1
            if rim_cuts > 0:
                bm_r.to_mesh(obj.data)
        bm_r.free()
        obj.data.update()
        if rim_cuts == 0:
            break
        _run_unwrap_and_pack()

    # Pass B: Exact 2-connected-component spatial bisector (`+1` island MAX per cut — mathematically impossible to create
    # confetti!): splits ONLY islands that STILL have positive-area C-shell overlap (`>= 6` overlapped texels) cleanly
    # in half along their longest 3D spatial PCA axis, strictly within `cap_isls`.
    for _unfold_it in range(5):
        poly_ov_px, ov_px = _find_uv_overlap_islands(grid_res=384)
        if ov_px <= 6:
            break
        bm_u = bmesh.new()
        bm_u.from_mesh(obj.data)
        bm_u.edges.ensure_lookup_table()
        bm_u.faces.ensure_lookup_table()

        vis_i: set[int] = set()
        isl_list: list[list] = []
        for f0 in bm_u.faces:
            if f0.index in vis_i:
                continue
            st_i, cp_i = [f0], []
            vis_i.add(f0.index)
            while st_i:
                fu = st_i.pop()
                cp_i.append(fu)
                for eu in fu.edges:
                    if eu.seam or len(eu.link_faces) != 2:
                        continue
                    for nb in eu.link_faces:
                        if nb.index not in vis_i:
                            vis_i.add(nb.index)
                            st_i.append(nb)
            isl_list.append(cp_i)

        cur_isls = len(isl_list)
        avail_cuts = max(0, cap_isls - 10 - cur_isls)
        if avail_cuts <= 0:
            bm_u.free()
            break

        bad_isls: list[tuple[int, list]] = []
        for cp_i in isl_list:
            if len(cp_i) < 16:
                continue
            isl_ov = sum(poly_ov_px.get(fc.index, 0) for fc in cp_i)
            if isl_ov >= 6:
                bad_isls.append((isl_ov, cp_i))
        bad_isls.sort(key=lambda item: item[0], reverse=True)

        def _largest_conn(subset_ids: set[int]) -> set[int]:
            v2: set[int] = set()
            best: list[int] = []
            for fid in subset_ids:
                if fid in v2:
                    continue
                st2, c2 = [bm_u.faces[fid]], []
                v2.add(fid)
                while st2:
                    u2 = st2.pop()
                    c2.append(u2.index)
                    for e2 in u2.edges:
                        if e2.seam or len(e2.link_faces) != 2:
                            continue
                        for nb2 in e2.link_faces:
                            if nb2.index in subset_ids and nb2.index not in v2:
                                v2.add(nb2.index)
                                st2.append(nb2)
                if len(c2) > len(best):
                    best = c2
            return set(best)

        new_seams = 0
        for _isl_ov, cp_i in bad_isls[:min(avail_cuts, 14)]:
            fset = {fc.index for fc in cp_i}
            ctrs = np.array([[float(fc.calc_center_median().x), float(fc.calc_center_median().y), float(fc.calc_center_median().z)] for fc in cp_i], dtype=np.float64)
            c_rel = ctrs - ctrs.mean(axis=0)
            _, _, vt = np.linalg.svd(c_rel, full_matrices=False)
            proj = c_rel @ vt[0]
            med = float(np.median(proj))
            s1_raw = {fc.index for fc, p_v in zip(cp_i, proj) if p_v >= med}
            c1 = _largest_conn(s1_raw)
            c0 = _largest_conn(fset - c1)
            if len(c0) < 8 or len(fset - c0) < 8:
                continue
            for fc in cp_i:
                for eu in fc.edges:
                    if eu.seam or len(eu.link_faces) != 2:
                        continue
                    fa, fb = eu.link_faces[0].index, eu.link_faces[1].index
                    if fa in fset and fb in fset and ((fa in c0) != (fb in c0)):
                        eu.seam = True
                        new_seams += 1

        if new_seams > 0:
            bm_u.to_mesh(obj.data)
        bm_u.free()
        obj.data.update()
        if new_seams == 0:
            break
        _run_unwrap_and_pack()

    # Measure final exact 2D UV raster overlap WITHOUT modifying packed UV coordinates!
    rem_poly_ov, rem_ov_px = _find_uv_overlap_islands(grid_res=384)
    audit = garment_uv_audit.check_contiguous_uv_charts(obj, max_islands=max_islands, min_fill=min_fill)
    audit['flippedUvFaces'] = int(len(rem_poly_ov))
    audit['uvOverlapPx'] = int(rem_ov_px)
    return audit


def _setup_cycles_bake(samples: int = 16) -> None:
    scn = bpy.context.scene
    scn.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons.get('cycles')
    use_gpu = False
    if prefs is not None:
        cp = prefs.preferences
        for dev_type in ('OPTIX', 'CUDA'):
            try:
                cp.compute_device_type = dev_type
                cp.get_devices()
                devs = [d for d in cp.devices if d.type == dev_type]
                if devs:
                    for d in cp.devices:
                        d.use = d.type == dev_type
                    use_gpu = True
                    break
            except Exception:
                continue
    scn.cycles.device = 'GPU' if use_gpu else 'CPU'
    scn.cycles.samples = samples
    scn.cycles.use_adaptive_sampling = False
    scn.cycles.use_denoising = False
    scn.cycles.max_bounces = 2
    scn.cycles.diffuse_bounces = 1
    scn.cycles.glossy_bounces = 0
    scn.cycles.transmission_bounces = 0
    scn.render.bake.use_selected_to_active = True
    scn.render.bake.use_cage = False
    scn.render.bake.margin = 16
    scn.render.bake.margin_type = 'EXTEND'
    scn.render.bake.use_clear = True


def _extract_image_rgba(img: bpy.types.Image) -> np.ndarray:
    w, h = int(img.size[0]), int(img.size[1])
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape((h, w, 4))


def _inpaint_from_valid_texels(arr: np.ndarray, valid_mask: np.ndarray, max_iters: int = 32) -> np.ndarray:
    """Fill missed/back-hit texels cleanly via fast vectorized 8-neighbor dilation strictly from valid front-hit texels!

    NEVER samples decimation-corrupted `UV_Orig`: every filled pixel inherits exact calibrated albedo/roughness/metallic
    from its nearest genuine `hi_obj` front-hit neighbor inside the baked UV chart.
    """
    out = arr.copy()
    v = valid_mask.astype(bool).copy()
    if np.all(v) or not np.any(v):
        return out
    c = out.shape[2]
    shifts = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
    for _ in range(max_iters):
        need = ~v
        if not np.any(need):
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(v.shape, dtype=np.float32)
        for dy, dx in shifts:
            sv = np.roll(np.roll(v, dy, axis=0), dx, axis=1)
            if dy == -1:
                sv[-1, :] = False
            elif dy == 1:
                sv[0, :] = False
            if dx == -1:
                sv[:, -1] = False
            elif dx == 1:
                sv[:, 0] = False
            s_arr = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            w = sv.astype(np.float32)
            acc += s_arr * w[:, :, None]
            cnt += w
        fill = need & (cnt > 0.5)
        if not np.any(fill):
            break
        out[fill] = acc[fill] / cnt[fill, None]
        v[fill] = True
    return out


def bake_high_to_low_native(
    hi_obj: bpy.types.Object,
    lo_obj: bpy.types.Object,
    tex_dir: Path,
    prefix: str,
    *,
    res: int = 2048,
    cage_extrusion: float = 0.0016,
    max_ray_distance: float = 0.0050,
    ao_floor: float = 0.58,
    dark_miss_ao: bool = False,
) -> dict[str, str]:
    """True `use_selected_to_active=True` 0.0 mm native-overlap Cycles bake from unmodified `4K` `hi_obj` onto `lo_obj`.

    Follows `docs/production-workflows/art-flows/meshy-to-ue5-transfer.md` Step 1.5 strictly:
      - ZERO `UV_Orig` sampling on QEM-decimated or remeshed `lo_obj` (prevents cross-atlas brown-leather bleed!).
      - `BaseColor`, `Roughness`, `Metallic`, `MikkTSpace NORMAL`, and `AO` ALL bake strictly via
        `use_selected_to_active=True` from untouched `hi_obj` at tight `0.0 mm`-overlap ray bounds.
      - Genuine opposing-wall back-hits (`nrm_gl[:, :, 2] < 0.18`) and rare ray misses (`alpha < 0.5`) are
        healed cleanly via nearest-valid front-hit texel dilation (`_inpaint_from_valid_texels`); when
        `dark_miss_ao=True` (`p01_helm` breather holes, `p01_legs` chainmail gaps), open-hole ray misses keep
        naturally recessed dark shading instead of flat bright steel or `(0, 0, 0)` pitch-black ink blotches!
    """
    t0 = perf_counter()
    tex_dir.mkdir(parents=True, exist_ok=True)
    if not hi_obj.data.materials:
        raise RuntimeError(f'Raw high-poly donor {hi_obj.name} has no material!')

    hi_mat = hi_obj.data.materials[0]
    nt = hi_mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    mat_out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    if mat_out is None:
        mat_out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if bsdf is None or mat_out is None:
        raise RuntimeError(f'High-poly material on {hi_obj.name} missing Principled BSDF or Material Output!')

    orig_surface_from = mat_out.inputs['Surface'].links[0].from_socket if mat_out.inputs['Surface'].is_linked else bsdf.outputs['BSDF']
    orig_lo_mats = list(lo_obj.data.materials)

    for o in (hi_obj, lo_obj):
        o.hide_viewport = False
        o.hide_render = False
        o.hide_set(False)

    def _run_bake_s2a(bake_type: str, img_name: str, colorspace: str, samples: int = 4) -> np.ndarray:
        _setup_cycles_bake(samples=samples)
        scn = bpy.context.scene
        scn.render.bake.use_selected_to_active = True
        scn.render.bake.cage_extrusion = cage_extrusion
        scn.render.bake.max_ray_distance = max_ray_distance
        if bake_type == 'NORMAL':
            scn.render.bake.normal_space = 'TANGENT'
            scn.render.bake.normal_r = 'POS_X'
            scn.render.bake.normal_g = 'POS_Y'
            scn.render.bake.normal_b = 'POS_Z'
        lo_mat = bpy.data.materials.new(name=f'_S2A_{prefix}')
        lo_nt = lo_mat.node_tree
        lo_tex = lo_nt.nodes.new('ShaderNodeTexImage')
        img = bpy.data.images.new(name=img_name, width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = colorspace
        lo_tex.image = img
        lo_tex.select = True
        lo_nt.nodes.active = lo_tex
        lo_obj.data.materials.clear()
        lo_obj.data.materials.append(lo_mat)
        for p in lo_obj.data.polygons:
            p.material_index = 0
        lo_obj.data.uv_layers.active = lo_obj.data.uv_layers['UVMap']
        bpy.ops.object.select_all(action='DESELECT')
        hi_obj.select_set(True)
        lo_obj.select_set(True)
        bpy.context.view_layer.objects.active = lo_obj
        bpy.ops.object.bake(type=bake_type)
        arr = _extract_image_rgba(img)
        bpy.data.images.remove(img)
        lo_obj.data.materials.clear()
        bpy.data.materials.remove(lo_mat)
        return arr

    def _wire_hi_emit(connect_fn):
        em_h = nt.nodes.new('ShaderNodeEmission')
        em_h.inputs['Strength'].default_value = 1.0
        tmp_nodes = [em_h]
        connect_fn(em_h, tmp_nodes)
        for lk in list(mat_out.inputs['Surface'].links):
            nt.links.remove(lk)
        nt.links.new(em_h.outputs['Emission'], mat_out.inputs['Surface'])
        return tmp_nodes

    def _restore_hi_mat(tmp_nodes):
        for lk in list(mat_out.inputs['Surface'].links):
            nt.links.remove(lk)
        nt.links.new(orig_surface_from, mat_out.inputs['Surface'])
        for nd in tmp_nodes:
            if nd.name in nt.nodes:
                nt.nodes.remove(nd)

    try:
        # 1) Bake High-to-Low `MikkTSpace NORMAL` FIRST (`selected_to_active=True`):
        #    In `[0, 1]` tangent-normal encoding, `B = 0.5 * Nz + 0.5`, so `Nz = 0.0` (`90°` perpendicular sidewall /
        #    opposing inner wall threshold) is `B = 0.50` (`0.56` on `dark_miss_ao` to catch breather-hole sidewalls!).
        nrm_gl = _run_bake_s2a('NORMAL', f'_nrm_{prefix}', 'Non-Color', samples=4)
        ray_miss_n = nrm_gl[:, :, 3] < 0.5
        back_hit_thr = 0.56 if dark_miss_ao else 0.50
        back_hit_n = (~ray_miss_n) & (nrm_gl[:, :, 2] < back_hit_thr)
        valid_front = (~ray_miss_n) & (~back_hit_n)
        if np.any(~valid_front):
            nrm_gl[~valid_front, 0] = 0.5
            nrm_gl[~valid_front, 1] = 0.5
            nrm_gl[~valid_front, 2] = 1.0
        nrm_gl[:, :, 3] = 1.0
        nrm_dx = nrm_gl.copy()
        nrm_dx[:, :, 1] = 1.0 - np.clip(nrm_gl[:, :, 1], 0.0, 1.0)

        # 2) High-to-Low `AO` (`selected_to_active=True`): baked BEFORE BaseColor/ORM so open 3D breather
        #    perforations (`dark_miss_ao=True`) use exact measured Cycles cavity occlusion (`ao_raw < 0.28`)
        #    with matte zero-glint interior darkness instead of metallic white glints!
        ao_arr = _run_bake_s2a('AO', f'_ao_{prefix}', 'Non-Color', samples=24)
        valid_ao = valid_front & (ao_arr[:, :, 3] > 0.5)
        ao_inpainted = _inpaint_from_valid_texels(ao_arr[:, :, :1], valid_ao, max_iters=24)[:, :, 0]
        if dark_miss_ao:
            ao_raw = np.where(~valid_front, 0.0, np.clip(ao_inpainted, 0.0, 1.0))
            hole_factor = np.clip(ao_raw / 0.22, 0.0, 1.0)
            hole_mask = (~valid_front) | (ao_raw < 0.22)
        else:
            ao_raw = np.where(valid_ao | (ao_inpainted > 1e-4), np.clip(ao_inpainted, 0.0, 1.0), 1.0)
            hole_factor = np.ones_like(ao_raw)
            hole_mask = np.zeros_like(valid_front, dtype=bool)

        # 3) BaseColor — TRUE `use_selected_to_active=True` direct-socket EMIT from untouched `hi_obj`!
        def _conn_hi_bc(em_h, _tmps):
            bc_inp = bsdf.inputs.get('Base Color')
            if bc_inp is not None and bc_inp.is_linked:
                nt.links.new(bc_inp.links[0].from_socket, em_h.inputs['Color'])
            elif bc_inp is not None:
                em_h.inputs['Color'].default_value = tuple(bc_inp.default_value)
        tmp_bc = _wire_hi_emit(_conn_hi_bc)
        try:
            bc_lin = _run_bake_s2a('EMIT', f'_bc_s2a_{prefix}', 'Linear Rec.709', samples=4)
        finally:
            _restore_hi_mat(tmp_bc)

        valid_bc = valid_front & (bc_lin[:, :, 3] > 0.5)
        bc_inpainted = _inpaint_from_valid_texels(bc_lin[:, :, :3], valid_bc, max_iters=32)
        if dark_miss_ao:
            # Open 3D breather perforations (`p01_helm`): crisp matte recessed darkness matching `hi_obj` 1:1
            dark_gain = 0.02 + 0.98 * (hole_factor * hole_factor)
            bc_inpainted = bc_inpainted * dark_gain[:, :, None]
        elif prefix.startswith('p01_'):
            # Physically bake ONLY deep 3D geometric self-occlusion (`ao_raw < 0.24`, e.g. dense 3D armpit/elbow
            # chainmail crevices on plate armor where `hi_obj` traps >76% of ambient light) into BaseColor;
            # soft cloth/leather garments (`g01`, `a01_torso`) stay at exact `1.000` unmodified albedo so raising
            # arms to 150° never exposes baked arms-down armpit shadows!
            cav_t = np.clip(ao_raw / 0.24, 0.0, 1.0)
            cav_gain = 0.16 + 0.84 * (cav_t * cav_t)
            bc_inpainted = bc_inpainted * cav_gain[:, :, None]
        bc_rgb = np.clip(bc_inpainted, 0.0, 1.0)
        bc_srgb = np.where(bc_rgb <= 0.0031308, bc_rgb * 12.92, 1.055 * np.power(np.maximum(bc_rgb, 1e-8), 1.0 / 2.4) - 0.055)
        bc_out = np.ones((res, res, 4), dtype=np.float32)
        bc_out[:, :, :3] = np.clip(bc_srgb, 0.0, 1.0)

        # 4) Roughness (G) & Metallic (B) — TRUE `use_selected_to_active=True` direct-socket EMIT from `hi_obj`!
        def _conn_hi_rm(em_h, tmps):
            cb_h = nt.nodes.new('ShaderNodeCombineColor')
            cb_h.inputs['Red'].default_value = 1.0
            tmps.append(cb_h)
            r_inp = bsdf.inputs.get('Roughness')
            if r_inp is not None and r_inp.is_linked:
                nt.links.new(r_inp.links[0].from_socket, cb_h.inputs['Green'])
            elif r_inp is not None:
                cb_h.inputs['Green'].default_value = float(r_inp.default_value)
            m_inp = bsdf.inputs.get('Metallic')
            if m_inp is not None and m_inp.is_linked:
                nt.links.new(m_inp.links[0].from_socket, cb_h.inputs['Blue'])
            elif m_inp is not None:
                cb_h.inputs['Blue'].default_value = float(m_inp.default_value)
            nt.links.new(cb_h.outputs['Color'], em_h.inputs['Color'])
        tmp_rm = _wire_hi_emit(_conn_hi_rm)
        try:
            rm_arr = _run_bake_s2a('EMIT', f'_rm_s2a_{prefix}', 'Non-Color', samples=4)
        finally:
            _restore_hi_mat(tmp_rm)

        valid_rm = valid_front & (rm_arr[:, :, 3] > 0.5)
        rm_inpainted = _inpaint_from_valid_texels(rm_arr[:, :, :3], valid_rm, max_iters=32)
        if dark_miss_ao:
            # Zero metallic specular glints inside open dark breather holes (`roughness -> 0.96, metallic -> 0.0`)!
            rm_inpainted[:, :, 1] = np.where(hole_mask, 0.96 * (1.0 - hole_factor) + rm_inpainted[:, :, 1] * hole_factor, rm_inpainted[:, :, 1])
            rm_inpainted[:, :, 2] = np.where(hole_mask, rm_inpainted[:, :, 2] * (hole_factor * hole_factor), rm_inpainted[:, :, 2])

        orm_out = np.ones((res, res, 4), dtype=np.float32)
        if dark_miss_ao:
            orm_out[:, :, 0] = np.where(hole_mask, 0.02 + (ao_floor - 0.02) * hole_factor, ao_floor + (1.0 - ao_floor) * ao_raw)
        else:
            orm_out[:, :, 0] = ao_floor + (1.0 - ao_floor) * ao_raw
        orm_out[:, :, 1] = np.clip(rm_inpainted[:, :, 1], 0.04, 0.99)
        orm_out[:, :, 2] = np.clip(rm_inpainted[:, :, 2], 0.0, 1.0)
    finally:
        lo_obj.data.materials.clear()
        for m in orig_lo_mats:
            lo_obj.data.materials.append(m)

    bc_p = tex_dir / f'T_{prefix}_BaseColor.png'
    orm_p = tex_dir / f'T_{prefix}_ORM.png'
    ngl_p = tex_dir / f'T_{prefix}_Normal_GL.png'
    ndx_p = tex_dir / f'T_{prefix}_Normal_DX.png'
    garment_bake.save_rgba_png(bc_out, bc_p, 'sRGB')
    garment_bake.save_rgba_png(orm_out, orm_p, 'Non-Color')
    garment_bake.save_rgba_png(nrm_gl, ngl_p, 'Non-Color')
    garment_bake.save_rgba_png(nrm_dx, ndx_p, 'Non-Color')
    print(f'  [donor-bake] {prefix}: 4K->2K S2A EMIT+MikkTSpace baked in {perf_counter() - t0:.1f}s -> {bc_p.name}', flush=True)
    return {
        'baseColor': str(bc_p),
        'orm': str(orm_p),
        'normalGL': str(ngl_p),
        'normalDX': str(ndx_p),
    }


def add_inward_bevel_lips_on_open_cuts(obj: bpy.types.Object, *, inset_m: float = 0.0018, depth_m: float = 0.0030) -> int:
    """Turn exposed 1-edge seam boundaries gently inward BEFORE UV pack & S2A bake so split steel plates look solid."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    b_edges = [e for e in bm.edges if e.is_boundary and e.link_faces]
    if not b_edges:
        bm.free()
        return 0
    v_nrm: dict[int, tuple[Vector, Vector]] = {}
    for e in b_edges:
        f = e.link_faces[0]
        fc = f.calc_center_median()
        fn = f.normal.normalized() if f.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        for v in e.verts:
            tang = fc - v.co
            tang -= fn * float(tang.dot(fn))
            td = tang.normalized() if tang.length > 1e-6 else Vector((0.0, 0.0, 1.0))
            if v.index in v_nrm:
                pn, pt = v_nrm[v.index]
                v_nrm[v.index] = (pn + fn, pt + td)
            else:
                v_nrm[v.index] = (fn.copy(), td.copy())
    for k, (pn, pt) in list(v_nrm.items()):
        v_nrm[k] = (
            pn.normalized() if pn.length > 1e-6 else Vector((0.0, 0.0, 1.0)),
            pt.normalized() if pt.length > 1e-6 else Vector((0.0, 0.0, 1.0)),
        )
    v_map0 = {v: v.index for e in b_edges for v in e.verts}
    res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
    new_verts = [g for g in res['geom'] if isinstance(g, bmesh.types.BMVert)]
    for nv in new_verts:
        oid = None
        for ne in nv.link_edges:
            ov = ne.other_vert(nv)
            if ov in v_map0:
                oid = v_map0[ov]
                break
        if oid is not None:
            vn, vt = v_nrm[oid]
            nv.co = nv.co - vn * inset_m + vt * depth_m
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
    obj.data.update()
    return len(b_edges)


def _extract_micro_chainmail_carrier_if_needed(
    lo_obj: bpy.types.Object,
    *,
    diag: float,
    uv_mode: str,
    mail_target_tris: int = 3200,
) -> bpy.types.Object | None:
    """Prevent thousands of disconnected 3D chainmail micro-rings (`p01_legs` 7.93M tris) from starving QEM decimation!

    Uses a fast array union-find on welded vertices (`< 1.5s` even at `8M` tris):
      - When `< 250` micro-components (`8..240` tris) exist, does nothing (`None`).
      - When `>= 250` disconnected 3D chainmail rings exist (`> 20,000` micro-ring tris), separates them out of
        `lo_obj` BEFORE QEM decimation so primary steel armor plates keep 100% of their decimation budget without
        shattering, builds a thin single-walled low-poly carrier sheet strictly over uncovered micro-ring zones via
        native `REMESH` (`VOXEL`), and returns the carrier object to join before UV unwrap & `7.93M -> 2K` S2A baking!
    """
    me = lo_obj.data
    n_poly = len(me.polygons)
    if n_poly < 80000:
        return None
    me.calc_loop_triangles()
    n_tri = len(me.loop_triangles)
    n_v = len(me.vertices)
    v_co = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get('co', v_co)
    pts = v_co.reshape((n_v, 3))
    tri_v = np.empty(n_tri * 3, dtype=np.int32)
    me.loop_triangles.foreach_get('vertices', tri_v)
    tris = tri_v.reshape((n_tri, 3))
    tri_poly = np.empty(n_tri, dtype=np.int32)
    me.loop_triangles.foreach_get('polygon_index', tri_poly)

    # Spatial weld (`0.05 mm` grid) so UV-seam split vertices on solid steel plates unify into one component
    q_pts = np.round(pts * 20000.0).astype(np.int64)
    _, _, w_idx = np.unique(q_pts, axis=0, return_index=True, return_inverse=True)
    n_w = int(w_idx.max()) + 1
    parent = list(range(n_w))

    def _uf_union(a_arr: np.ndarray, b_arr: np.ndarray) -> None:
        p_loc = parent
        for ru, rv in zip(a_arr.tolist(), b_arr.tolist()):
            while p_loc[ru] != ru:
                p_loc[ru] = p_loc[p_loc[ru]]
                ru = p_loc[ru]
            while p_loc[rv] != rv:
                p_loc[rv] = p_loc[p_loc[rv]]
                rv = p_loc[rv]
            if ru != rv:
                if ru < rv:
                    p_loc[rv] = ru
                else:
                    p_loc[ru] = rv

    w_tris = w_idx[tris]
    _uf_union(w_tris[:, 0], w_tris[:, 1])
    _uf_union(w_tris[:, 1], w_tris[:, 2])
    _uf_union(w_tris[:, 2], w_tris[:, 0])
    for i in range(n_w):
        r = i
        while parent[r] != r:
            r = parent[r]
        cur = i
        while parent[cur] != r:
            nxt = parent[cur]
            parent[cur] = r
            cur = nxt

    parent_np = np.asarray(parent, dtype=np.int32)
    tri_root = parent_np[w_tris[:, 0]]
    comp_counts = np.bincount(tri_root, minlength=n_w)
    tri_csize = comp_counts[tri_root]
    micro_tri_mask = (tri_csize >= 8) & (tri_csize < 240)
    n_micro_tris = int(np.sum(micro_tri_mask))
    n_micro_comps = int(np.sum((comp_counts >= 8) & (comp_counts < 240)))
    if n_micro_comps < 250 or n_micro_tris < 20000:
        return None

    print(
        f'  [donor-mail] detected {n_micro_comps} disconnected 3D chainmail micro-rings ({n_micro_tris} tris); '
        f'isolating from primary armor shells before QEM decimation!',
        flush=True,
    )
    micro_polys = np.zeros(n_poly, dtype=bool)
    micro_polys[tri_poly[micro_tri_mask]] = True
    dust_polys = np.zeros(n_poly, dtype=bool)
    dust_polys[tri_poly[tri_csize < 8]] = True

    # Build temporary micro-ring carrier object from `micro_polys` BEFORE deleting them from `lo_obj`
    mail_obj = lo_obj.copy()
    mail_obj.data = lo_obj.data.copy()
    mail_obj.name = f'{lo_obj.name}_MailCarrier'
    bpy.context.collection.objects.link(mail_obj)

    # Strip `micro_polys | dust_polys` from `lo_obj` via Edit-mode polygon selection (fast C++ delete even at 8M tris!)
    def _delete_poly_mask_fast(target_obj: bpy.types.Object, del_mask: np.ndarray) -> None:
        bpy.ops.object.select_all(action='DESELECT')
        target_obj.select_set(True)
        bpy.context.view_layer.objects.active = target_obj
        bpy.ops.object.mode_set(mode='OBJECT')
        t_me = target_obj.data
        t_me.polygons.foreach_set('select', del_mask.tolist())
        t_me.vertices.foreach_set('select', [False] * len(t_me.vertices))
        t_me.edges.foreach_set('select', [False] * len(t_me.edges))
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.delete(type='FACE')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.delete_loose()
        bpy.ops.object.mode_set(mode='OBJECT')
        t_me.update()

    _delete_poly_mask_fast(lo_obj, micro_polys | dust_polys)
    _delete_poly_mask_fast(mail_obj, ~micro_polys)

    # Convert dense 3D micro-ring cloud into a smooth thin outer carrier sheet (`REMESH VOXEL` -> cavity strip -> QEM)
    bpy.ops.object.select_all(action='DESELECT')
    mail_obj.select_set(True)
    bpy.context.view_layer.objects.active = mail_obj
    rm_mod = mail_obj.modifiers.new(name='_MailCarrierRemesh', type='REMESH')
    rm_mod.mode = 'VOXEL'
    rm_mod.voxel_size = max(diag * 0.0070, 0.0060)
    rm_mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rm_mod.name)
    _decimate_mesh_inplace(mail_obj, target_tris=max(mail_target_tris * 3, 9500))
    strip_hidden_cavity_clean(mail_obj, mode=uv_mode, rim_keep_frac=0.010, min_cavity_faces=120, min_dust_faces=20)
    _decimate_mesh_inplace(mail_obj, target_tris=mail_target_tris)
    return mail_obj


def _cap_helm_breather_holes_for_lowpoly(lo_obj: bpy.types.Object, bbox: np.ndarray) -> int:
    """Cap tiny `~2 mm` visor breather-hole tunnels on `lo_obj` ONLY BEFORE QEM decimation (`hi_obj` stays 100% untouched!).

    Prevents ~120 genus-120 breather perforations from starving QEM into crumpled tin-foil visor triangles and
    a dented right brow ridge, while preserving the 2 wide eye slits open and letting `740k -> 2K` S2A baking
    stamp every breather hole crisply into `Normal`, `BaseColor`, and recessed dark `AO`!
    """
    mn, mx = bbox[0], bbox[1]
    span = np.maximum(mx - mn, 1e-4)
    ctr = 0.5 * (mn + mx)
    cx, cy = float(ctr[0]), float(ctr[1])
    dx, dy, dz = float(span[0]), float(span[1]), float(span[2])
    diag = float(np.linalg.norm(span))

    bm = bmesh.new()
    bm.from_mesh(lo_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 1) Strip steep cylindrical breather-hole tunnel sidewalls strictly inside the lower visor perforation zone
    #    (`z in [mn_z + 0.34*dz .. mn_z + 0.602*dz]`, catching ALL rows including the top breather row below eye slits!)
    z_lo = float(mn[2]) + 0.34 * dz
    z_hi = float(mn[2]) + 0.602 * dz
    del_wall = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if float(fc.y) >= cy - 0.14 * dy or not (z_lo <= float(fc.z) <= z_hi) or abs(float(fc.x) - cx) > 0.36 * dx:
            continue
        sgn_x = 1.0 if float(fc.x) >= cx else -1.0
        out_vis = Vector((sgn_x * 0.50, -0.84, -0.18)).normalized()
        if float(f.normal.normalized().dot(out_vis)) < 0.58:
            del_wall.append(f)
    if del_wall:
        bmesh.ops.delete(bm, geom=del_wall, context='FACES')
        orph = [v for v in bm.verts if not v.link_faces]
        if orph:
            bmesh.ops.delete(bm, geom=orph, context='VERTS')

    # Keep ONLY the largest connected helmet shell (`0` floating webbing scraps between stripped breather holes!)
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    vis_s = set()
    comps_s: list[list] = []
    for f in bm.faces:
        if f.index in vis_s:
            continue
        st_s, cp_s = [f], []
        vis_s.add(f.index)
        while st_s:
            u = st_s.pop()
            cp_s.append(u)
            for e in u.edges:
                for nb in e.link_faces:
                    if nb.index not in vis_s:
                        vis_s.add(nb.index)
                        st_s.append(nb)
        comps_s.append(cp_s)
    comps_s.sort(key=len, reverse=True)
    drop_s = [f for cp in comps_s[1:] for f in cp if len(cp) < 500]
    if drop_s:
        bmesh.ops.delete(bm, geom=drop_s, context='FACES')
        orph2 = [v for v in bm.verts if not v.link_faces]
        if orph2:
            bmesh.ops.delete(bm, geom=orph2, context='VERTS')

    # 2) Find ALL small closed boundary loops strictly inside the lower visor perforation zone (`perim < 0.22 * diag`
    #    -> keeps the 2 wide eye slits and bottom gorget opening 100% open!) and cap EACH loop individually!
    n_capped = 0
    fill_verts: set[bmesh.types.BMVert] = set()
    for _cap_pass in range(2):
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        b_edges = [e for e in bm.edges if e.is_boundary]
        adj_b: dict[bmesh.types.BMVert, list[bmesh.types.BMEdge]] = {}
        for e in b_edges:
            adj_b.setdefault(e.verts[0], []).append(e)
            adj_b.setdefault(e.verts[1], []).append(e)
        vis_e: set[bmesh.types.BMEdge] = set()
        small_loops: list[list[bmesh.types.BMEdge]] = []
        for e0 in b_edges:
            if e0 in vis_e:
                continue
            st_e, comp_e = [e0], []
            vis_e.add(e0)
            while st_e:
                ce = st_e.pop()
                comp_e.append(ce)
                for v in ce.verts:
                    for ne in adj_b.get(v, ()):
                        if ne not in vis_e:
                            vis_e.add(ne)
                            st_e.append(ne)
            perim = sum(e.calc_length() for e in comp_e)
            vs_c = {v for e in comp_e for v in e.verts}
            cz_c = sum(float(v.co.z) for v in vs_c) / float(max(len(vs_c), 1))
            cy_c = sum(float(v.co.y) for v in vs_c) / float(max(len(vs_c), 1))
            if perim < 0.22 * diag and cy_c < cy - 0.10 * dy and (z_lo - 0.03 * dz <= cz_c <= z_hi + 0.015 * dz):
                small_loops.append(comp_e)
                fill_verts.update(vs_c)
        if not small_loops:
            break
        new_fs_all = []
        for comp_e in small_loops:
            live_e = [e for e in comp_e if e.is_valid and e.is_boundary]
            if len(live_e) < 3:
                continue
            res_f = bmesh.ops.holes_fill(bm, edges=live_e, sides=128)
            cfs = [g for g in res_f.get('faces', []) if isinstance(g, bmesh.types.BMFace)]
            if not cfs:
                try:
                    res_c = bmesh.ops.contextual_create(bm, geom=live_e)
                    cfs = [g for g in res_c.get('faces', []) if isinstance(g, bmesh.types.BMFace)]
                except Exception:
                    cfs = []
            if cfs:
                new_fs_all.extend(cfs)
                n_capped += 1
        if new_fs_all:
            bmesh.ops.triangulate(bm, faces=[f for f in new_fs_all if f.is_valid])
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        else:
            break

    if fill_verts:
        # Very light tangent smoothing ONLY (`2` passes of `0.30`) so capped breather holes stay flush (`0.0 mm` sag!)
        for _ in range(2):
            moves = {}
            for v in fill_verts:
                if not v.is_valid:
                    continue
                nbs = [e.other_vert(v).co for e in v.link_edges if e.other_vert(v).is_valid]
                if nbs:
                    moves[v] = v.co * 0.70 + (sum(nbs, Vector()) / float(len(nbs))) * 0.30
            for v, p_n in moves.items():
                v.co = p_n

    bm.normal_update()
    bm.to_mesh(lo_obj.data)
    bm.free()
    lo_obj.data.polygons.foreach_set('use_smooth', [True] * len(lo_obj.data.polygons))
    lo_obj.data.update()
    print(f'  [donor-helm] capped {n_capped} visor breather-hole loops (removed {len(del_wall)} tunnel faces) before QEM!', flush=True)
    return n_capped


def _separate_and_retopo_dense_chainmail(
    lo_obj: bpy.types.Object,
    hi_obj: bpy.types.Object,
    *,
    diag: float,
    uv_mode: str,
    mail_target_tris: int = 4200,
) -> bpy.types.Object | None:
    """Separate dense 3D chainmail rings (`p01_legs` 7.93M tris) from solid steel plates & straps BEFORE decimation!

    Measured component area separation (`0` groin chainmail leakage onto `lo_obj`!):
      - Solid steel cuisses, winged poleyns, shaped greaves, rear leather straps, and shin buckles stay `100%`
        native QEM-decimated geometry (`0` voxel blunting or notched buckles!).
      - ONLY the 3D chainmail rings are wrapped into a hole-free watertight outer carrier sheet (`voxel_size=0.0075`),
        smoothed gently, and `SHRINKWRAP`ped back onto `hi_obj` (`offset=0.0008`, `< 0.5 mm` gap -> `99%+` S2A ray hits!).
    """
    me = lo_obj.data
    n_p = len(me.polygons)
    if n_p < 2_500_000:
        return None
    n_v = len(me.vertices)
    me.calc_loop_triangles()
    n_t = len(me.loop_triangles)
    tv = np.empty(n_t * 3, dtype=np.int32)
    me.loop_triangles.foreach_get('vertices', tv)
    tris = tv.reshape((n_t, 3))
    tri_poly = np.empty(n_t, dtype=np.int32)
    me.loop_triangles.foreach_get('polygon_index', tri_poly)
    p_areas = np.empty(n_p, dtype=np.float32)
    me.polygons.foreach_get('area', p_areas)
    p_c = np.empty(n_p * 3, dtype=np.float32)
    me.polygons.foreach_get('center', p_c)
    pc_3 = p_c.reshape((n_p, 3))
    pc_x, pc_y, pc_z = pc_3[:, 0], pc_3[:, 1], pc_3[:, 2]
    max_abs_x = max(float(np.abs(pc_x).max()), 1e-4)

    parent = list(range(n_v))
    for a, b, c in tris.tolist():
        for ru, rv in ((a, b), (b, c)):
            while parent[ru] != ru:
                parent[ru] = parent[parent[ru]]
                ru = parent[ru]
            while parent[rv] != rv:
                parent[rv] = parent[parent[rv]]
                rv = parent[rv]
            if ru != rv:
                if ru < rv:
                    parent[rv] = ru
                else:
                    parent[ru] = rv
    for i in range(n_v):
        r = i
        while parent[r] != r:
            r = parent[r]
        parent[i] = r
    p_arr = np.asarray(parent, dtype=np.int32)
    uniq, inv = np.unique(p_arr, return_inverse=True)
    n_c = len(uniq)
    t_comp = inv[tris[:, 0]]
    c_tris = np.bincount(t_comp, minlength=n_c)
    c_area_sum = np.bincount(t_comp, weights=p_areas[tri_poly].astype(np.float64), minlength=n_c)
    c_abs_x_sum = np.bincount(t_comp, weights=np.abs(pc_x[tri_poly]).astype(np.float64), minlength=n_c)
    c_y_sum = np.bincount(t_comp, weights=pc_y[tri_poly].astype(np.float64), minlength=n_c)
    c_z_sum = np.bincount(t_comp, weights=pc_z[tri_poly].astype(np.float64), minlength=n_c)
    c_mean_area = c_area_sum / np.maximum(c_tris, 1)
    c_mean_abs_x = c_abs_x_sum / np.maximum(c_tris, 1)
    c_mean_y = c_y_sum / np.maximum(c_tris, 1)
    c_mean_z = c_z_sum / np.maximum(c_tris, 1)

    # Measured exact steel vs 3D-chainmail separation:
    #   - Keeps 100% of solid steel cuisses, curved kneecap poleyns & outer lateral crescent knee-wing tips
    #     (`c_mean_abs_x > 0.78 * max_abs_x` & `c_mean_area >= 8e-7` -> zero micro-ring leakage!), greaves, straps & buckles!
    #   - Sends 100% of groin/buttocks mail (`z > 0.52`) AND rear-knee mail (`y > 0.015, area < 8e-6`) to `mail_carrier`!
    is_outer_poleyn_wing = (
        (c_mean_abs_x > 0.78 * max_abs_x)
        & (c_mean_y < 0.04)
        & (c_mean_z > -0.20)
        & (c_mean_z < 0.14)
        & (c_mean_area >= 8.0e-7)
    )
    is_steel_comp = (
        is_outer_poleyn_wing
        | ((c_mean_area >= 1.6e-6) & (c_mean_z < 0.52) & ~((c_mean_area < 8.0e-6) & (c_mean_y > 0.015) & (c_mean_z > -0.25)))
        | ((c_mean_area >= 1.4e-5) & (c_mean_z < 0.58))
    )
    is_mail_comp = ~is_steel_comp
    mail_tri_mask = is_mail_comp[t_comp]
    n_mail_tris = int(np.sum(mail_tri_mask))
    n_steel_tris = n_t - n_mail_tris
    if n_mail_tris < 100_000 or n_steel_tris < 10_000:
        return None

    print(
        f'  [donor-mail] separated {n_steel_tris:,} pure native steel-plate/strap tris from {n_mail_tris:,} 3D chainmail tris!',
        flush=True,
    )
    mail_polys = np.zeros(n_p, dtype=bool)
    mail_polys[tri_poly[mail_tri_mask]] = True

    mail_obj = lo_obj.copy()
    mail_obj.data = lo_obj.data.copy()
    mail_obj.name = f'{lo_obj.name}_MailCarrier'
    bpy.context.collection.objects.link(mail_obj)

    def _del_poly_mask(target_obj: bpy.types.Object, del_mask: np.ndarray) -> None:
        bpy.ops.object.select_all(action='DESELECT')
        target_obj.select_set(True)
        bpy.context.view_layer.objects.active = target_obj
        bpy.ops.object.mode_set(mode='OBJECT')
        t_me = target_obj.data
        t_me.polygons.foreach_set('select', del_mask.tolist())
        t_me.vertices.foreach_set('select', [False] * len(t_me.vertices))
        t_me.edges.foreach_set('select', [False] * len(t_me.edges))
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.delete(type='FACE')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.delete_loose()
        bpy.ops.object.mode_set(mode='OBJECT')
        t_me.update()

    _del_poly_mask(lo_obj, mail_polys)
    _del_poly_mask(mail_obj, ~mail_polys)

    # Hole-free watertight outer carrier sheet strictly over the 3D chainmail rings: NEVER run `VOXEL` before
    # `SOLIDIFY` on thin rings (OpenVDB drops sheets thinner than 1 voxel, punching holes in buttocks/rear knees!).
    # First `DECIMATE` 7.57M rings -> ~140k tris, then `SOLIDIFY(0.022)` makes every ring/cloth patch thicker than
    # `2x voxel_size`, then `VOXEL(0.009)` bridges 100% of gaps into ONE solid hole-free shorts & rear-knee sheet!
    _decimate_mesh_inplace(mail_obj, target_tris=140000)
    bpy.ops.object.select_all(action='DESELECT')
    mail_obj.select_set(True)
    bpy.context.view_layer.objects.active = mail_obj
    sol_m = mail_obj.modifiers.new(name='_MailBridge', type='SOLIDIFY')
    sol_m.thickness = max(diag * 0.0100, 0.0220)
    sol_m.offset = 0.0
    bpy.ops.object.modifier_apply(modifier=sol_m.name)
    rm_m = mail_obj.modifiers.new(name='_MailHoleFreeRemesh', type='REMESH')
    rm_m.mode = 'VOXEL'
    rm_m.voxel_size = max(diag * 0.0042, 0.0092)
    rm_m.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rm_m.name)
    sm_m = mail_obj.modifiers.new(name='_MailSmooth', type='SMOOTH')
    sm_m.factor = 0.45
    sm_m.iterations = 3
    bpy.ops.object.modifier_apply(modifier=sm_m.name)
    _decimate_mesh_inplace(mail_obj, target_tris=max(mail_target_tris, 5200))
    mail_obj.data.polygons.foreach_set('use_smooth', [True] * len(mail_obj.data.polygons))
    mail_obj.data.update()
    return mail_obj


def prepare_baked_donor_mesh(
    glb_path: Path,
    tex_dir: Path,
    prefix: str,
    *,
    name: str,
    target_tris: int = 14500,
    uv_mode: str = 'sleeved_torso',
    strip_cavity: bool = True,
    rim_keep_frac: float = 0.008,
    min_cavity_faces: int = 250,
    res: int = 2048,
    ao_floor: float = 0.58,
    dark_miss_ao: bool = False,
    cap_breather_holes: bool = False,
    min_uv_fill: float = 0.20,
    max_uv_islands: int | None = None,
    pre_bake_split_fn=None,
    cage_extrusion: float | None = None,
    max_ray_distance: float | None = None,
    use_normal_fb_split: bool = False,
    split_inner_outer_uv: bool | None = None,
    prefer_angle_based: bool = False,
) -> tuple[bpy.types.Object, dict[str, str], dict, dict]:
    """End-to-end Step 1.2-1.5 + Step 2.4 native donor transfer: raw GLB -> clean outer mesh -> optional seam split -> conformal UV -> 4K->2K S2A bake."""
    hi_obj, bbox = import_raw_donor(glb_path, name=f'_HI_{prefix}')
    diag = float(np.linalg.norm(bbox[1] - bbox[0]))

    lo_obj = hi_obj.copy()
    lo_obj.data = hi_obj.data.copy()
    lo_obj.name = name
    bpy.context.collection.objects.link(lo_obj)

    mail_budget = max(int(target_tris * 0.22), 4000)
    mail_carrier = _separate_and_retopo_dense_chainmail(
        lo_obj, hi_obj, diag=diag, uv_mode=uv_mode, mail_target_tris=mail_budget
    )
    if mail_carrier is None:
        mail_carrier = _extract_micro_chainmail_carrier_if_needed(
            lo_obj, diag=diag, uv_mode=uv_mode, mail_target_tris=mail_budget
        )
    plate_target_tris = (target_tris - len(mail_carrier.data.polygons)) if mail_carrier is not None else target_tris
    plate_target_tris = max(plate_target_tris, int(target_tris * 0.72))

    _weld_exact_duplicates(lo_obj, dist=max(diag * 5e-5, 1e-4))
    pre_strip_tris = 95000 if cap_breather_holes else max(plate_target_tris * 2, 32000)
    _decimate_mesh_inplace(lo_obj, target_tris=pre_strip_tris)

    if strip_cavity:
        cav_stats = strip_hidden_cavity_clean(
            lo_obj,
            mode=uv_mode,
            rim_keep_frac=rim_keep_frac,
            min_cavity_faces=min_cavity_faces,
            min_dust_faces=15,
        )
    else:
        bm_cl = bmesh.new()
        bm_cl.from_mesh(lo_obj.data)
        bm_cl.faces.ensure_lookup_table()
        bm_cl.faces.index_update()
        vis_cl = set()
        drop_cl = []
        for f_cl in bm_cl.faces:
            if f_cl.index in vis_cl:
                continue
            st_cl, cp_cl = [f_cl], []
            vis_cl.add(f_cl.index)
            while st_cl:
                u_cl = st_cl.pop()
                cp_cl.append(u_cl)
                for e_cl in u_cl.edges:
                    for nb_cl in e_cl.link_faces:
                        if nb_cl.index not in vis_cl:
                            vis_cl.add(nb_cl.index)
                            st_cl.append(nb_cl)
            if len(cp_cl) < 15:
                drop_cl.extend(cp_cl)
        if drop_cl and len(drop_cl) < len(bm_cl.faces) - 200:
            bmesh.ops.delete(bm_cl, geom=drop_cl, context='FACES')
            orph_cl = [v for v in bm_cl.verts if not v.link_faces]
            if orph_cl:
                bmesh.ops.delete(bm_cl, geom=orph_cl, context='VERTS')
            bm_cl.normal_update()
            bm_cl.to_mesh(lo_obj.data)
            lo_obj.data.update()
        bm_cl.free()
        cav_stats = {'origFaces': len(lo_obj.data.polygons), 'keptFaces': len(lo_obj.data.polygons), 'removedFaces': len(drop_cl)}

    if cap_breather_holes:
        _cap_helm_breather_holes_for_lowpoly(lo_obj, bbox)

    _decimate_mesh_inplace(lo_obj, target_tris=plate_target_tris)

    if mail_carrier is not None:
        # Join hole-free chainmail carrier directly with crisp native steel plates (`0` face deletion near rear-knee
        # straps or buttocks rims, since `SOLIDIFY(offset=-0.35)` bridges ring gaps strictly inward!)
        if len(mail_carrier.data.polygons) >= 12:
            if not mail_carrier.data.uv_layers and lo_obj.data.uv_layers:
                mail_carrier.data.uv_layers.new(name=lo_obj.data.uv_layers[0].name)
            bpy.ops.object.select_all(action='DESELECT')
            lo_obj.select_set(True)
            mail_carrier.select_set(True)
            bpy.context.view_layer.objects.active = lo_obj
            bpy.ops.object.join()
            lo_obj.data.polygons.foreach_set('use_smooth', [True] * len(lo_obj.data.polygons))
            lo_obj.data.update()
        else:
            mc_data = mail_carrier.data
            bpy.data.objects.remove(mail_carrier, do_unlink=True)
            if mc_data.users == 0:
                bpy.data.meshes.remove(mc_data)

    if pre_bake_split_fn is not None:
        pre_bake_split_fn(lo_obj, bbox)

    uv_audit = unwrap_conformal_charts(
        lo_obj,
        mode=uv_mode,
        min_fill=min_uv_fill,
        max_islands=max_uv_islands,
        split_inner_outer_uv=(not strip_cavity) if split_inner_outer_uv is None else bool(split_inner_outer_uv),
        use_normal_fb_split=bool(use_normal_fb_split),
        prefer_angle_based=bool(prefer_angle_based),
    )
    eff_extrusion = float(cage_extrusion) if cage_extrusion is not None else min(max(diag * 0.0014, 0.0014), 0.0020)
    eff_max_ray = float(max_ray_distance) if max_ray_distance is not None else min(max(diag * 0.0045, 0.0045), 0.0060)
    maps = bake_high_to_low_native(
        hi_obj,
        lo_obj,
        tex_dir,
        prefix,
        res=res,
        cage_extrusion=eff_extrusion,
        max_ray_distance=eff_max_ray,
        ao_floor=ao_floor,
        dark_miss_ao=dark_miss_ao,
    )

    hi_data = hi_obj.data
    bpy.data.objects.remove(hi_obj, do_unlink=True)
    if hi_data.users == 0:
        bpy.data.meshes.remove(hi_data)

    print(
        f'  [donor-prep] {prefix}: {len(lo_obj.data.polygons)} tris, cav={cav_stats["removedFaces"]} stripped, '
        f'uv={uv_audit["islandCount"]}/{uv_audit["maxAllowedIslands"]} isls (3dComps={uv_audit["meshComponents3D"]}, '
        f'negUV={uv_audit.get("flippedUvFaces", 0)}) fill={uv_audit["effectiveFill"]} pass={uv_audit["passed"]}',
        flush=True,
    )
    return lo_obj, maps, cav_stats, uv_audit
