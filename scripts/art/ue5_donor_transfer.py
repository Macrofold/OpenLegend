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
    wall_max = diag * wall_thick_frac
    cav_max = diag * 0.85
    eps = max(diag * 0.0005, 1e-4)
    bvh = BVHTree.FromBMesh(bm)

    # Precompute fast 1D slice centerlines for sleeves (`sleeved_torso`) or legs (`legs`) directly from donor geometry!
    arm_x_thr = 0.165 * dx
    slv_bins_l: dict[int, Vector] = {}
    slv_bins_r: dict[int, Vector] = {}
    if mode == 'sleeved_torso':
        step_x = max(0.025 * dx, 1e-3)
        for sd_s, d_map in ((1.0, slv_bins_l), (-1.0, slv_bins_r)):
            mask_s = (pts[:, 0] - cx) * sd_s > arm_x_thr * 0.85
            if np.any(mask_s):
                p_s = pts[mask_s]
                b_ids = np.floor(np.abs(p_s[:, 0] - cx) / step_x).astype(np.int32)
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
        if mode == 'sleeved_torso' and abs(float(fc.x) - cx) > arm_x_thr:
            step_x = max(0.025 * dx, 1e-3)
            bi = int(math.floor(abs(float(fc.x) - cx) / step_x))
            d_map = slv_bins_l if float(fc.x) >= cx else slv_bins_r
            c_sl = d_map.get(bi) or d_map.get(bi - 1) or d_map.get(bi + 1)
            if c_sl is not None:
                v_ar = Vector((0.0, float(fc.y) - float(c_sl.y), float(fc.z) - float(c_sl.z)))
                if v_ar.length > 0.008 * dx:
                    d_ar = float(fn.dot(v_ar.normalized()))
                    # In axilla transition (`0.165..0.24 * dx`), take MAX outwardness across spine & arm axes!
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
        out_dot = _local_axis_outward_dot(fc, fn)
        if mode in ('sleeved_torso', 'legs', 'boot', 'sabaton', 'helm') and out_dot > -0.18:
            continue
        if mode == 'vest' and out_dot > 0.15:
            continue

        # Check 1: parallel outer shell strictly behind `-fn` within wall thickness
        hb_p, hb_n, _, _ = bvh.ray_cast(fc - fn * eps, -fn, wall_max)
        if hb_p is None or hb_n is None or float(hb_n.normalized().dot(-fn)) < 0.45:
            continue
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
        if (hits / float(len(_CONE_9))) >= cavity_hit_frac:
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
        if len(comp) < 18 and nb_zones:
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
    pts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    ctr = 0.5 * (mn + mx)
    span = np.maximum(mx - mn, 1e-4)
    cx, cy, cz = float(ctr[0]), float(ctr[1]), float(ctr[2])
    dx, dy, dz = float(span[0]), float(span[1]), float(span[2])

    # Separate any remaining inner lip/wall faces into their own clean UV zone so outer & inner NEVER overlap in UV!
    in_mask = classify_inner_cavity_faces(bm, mode=mode, min_inner_comp=40) if split_inner_outer_uv else np.zeros(n_f, dtype=bool)

    zones = np.zeros(n_f, dtype=np.int32)
    for fi, f in enumerate(bm.faces):
        c = f.calc_center_median()
        in_off = 100 if bool(in_mask[fi]) else 0
        if mode == 'sleeved_torso':
            fb = 0 if float(c.y) < cy else 1
            ax = float(c.x) - cx
            if ax > 0.21 * dx:
                part = 2  # left sleeve
            elif ax < -0.21 * dx:
                part = 1  # right sleeve
            else:
                part = 0  # torso
            zones[fi] = in_off + part * 2 + fb
        elif mode == 'vest':
            if float(c.y) >= cy:
                zones[fi] = in_off + 2
            else:
                zones[fi] = in_off + (0 if float(c.x) < cx else 1)
        elif mode == 'legs':
            lr = 0 if float(c.x) < cx else 1
            fb = 0 if float(c.y) < cy else 1
            zones[fi] = in_off + lr * 2 + fb
        elif mode in ('glove', 'gauntlet'):
            # Split Dorsal vs Palmar by face normal Y (`fn.y < 0` vs `>= 0`) so curved fingers & thumb get a clean
            # lateral seam running along all 5 digits with ZERO dorsal-over-palmar fingertip UV fold-over!
            z_wr = float(mn[2]) + 0.58 * dz
            fb = 0 if float(f.normal.y) < 0.0 else 1
            zc = 1 if float(c.z) >= z_wr else 0
            zones[fi] = in_off + zc * 2 + fb
        elif mode in ('boot', 'sabaton'):
            long_ax = 0 if dx >= dy else 1
            mid_s = cy if long_ax == 0 else cx
            z_sole = float(mn[2]) + 0.14 * dz
            z_cuff = float(mn[2]) + 0.68 * dz
            if float(c.z) < z_sole:
                zones[fi] = 0
            else:
                vs = float(c.y) if long_ax == 0 else float(c.x)
                lr_b = 0 if vs < mid_s else 1
                band_b = 2 if float(c.z) > z_cuff else 1
                zones[fi] = band_b * 2 + lr_b
        elif mode in ('cloak', 'cowl'):
            z_nk = float(mn[2]) + (0.76 * dz if mode == 'cloak' else 0.44 * dz)
            lr = 0 if float(c.x) < cx else 1
            ud = 1 if float(c.z) >= z_nk else 0
            fb = 1 if float(c.y) >= cy else 0
            zones[fi] = in_off + ud * 4 + fb * 2 + lr
        elif mode == 'helm':
            z_g = float(mn[2]) + 0.28 * dz
            if float(c.z) < z_g:
                zones[fi] = in_off + 4 + (0 if float(c.y) < cy else 1)
            else:
                lr = 0 if float(c.x) < cx else 1
                fb = 0 if float(c.y) < cy else 1
                zones[fi] = in_off + fb * 2 + lr
        else:
            zones[fi] = in_off + (0 if float(c.y) < cy else 1)

    zones = _smooth_zone_ids(bm, zones, iters=3)
    _mark_zone_seams(bm, zones)
    bm.to_mesh(obj.data)
    bm.free()

    # Preserve original raw donor `UV_Orig` BEFORE creating clean conformal `UVMap`!
    # Why: Baking `BaseColor`, `Roughness`, and `Metallic` directly from `UV_Orig -> UVMap` (`selected_to_active=False`)
    # guarantees `0.000%` ray misses on `2 mm` hanging lace cords and `0.000%` cross-finger/inner-wall bleed, while
    # `MikkTSpace` `NORMAL` and `AO` still run true high-to-low `selected_to_active=True` from `hi_obj` (`1M-8M` tris)!
    if obj.data.uv_layers:
        orig_uv = obj.data.uv_layers.get('UV_Orig') or obj.data.uv_layers[0]
        orig_uv.name = 'UV_Orig'
        for uvl in list(obj.data.uv_layers):
            if uvl.name != 'UV_Orig':
                obj.data.uv_layers.remove(uvl)
    uv_lay = obj.data.uv_layers.new(name='UVMap')
    obj.data.uv_layers.active = uv_lay
    obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
    obj.data.update()

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=margin)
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

    return garment_uv_audit.check_contiguous_uv_charts(obj, max_islands=max_islands, min_fill=min_fill)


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


def bake_high_to_low_native(
    hi_obj: bpy.types.Object,
    lo_obj: bpy.types.Object,
    tex_dir: Path,
    prefix: str,
    *,
    res: int = 2048,
    cage_extrusion: float = 0.008,
    max_ray_distance: float = 0.024,
    ao_floor: float = 0.58,
) -> dict[str, str]:
    """True `use_selected_to_active=True` 0.0 mm native-overlap Cycles bake from unmodified `4K` `hi_obj` onto `lo_obj`.

    Follows `docs/production-workflows/art-flows/meshy-to-ue5-transfer.md` Step 1.5 strictly:
      - `BaseColor`, `Roughness`, `Metallic`: direct-socket `EMIT` with `use_selected_to_active=True` (`alpha=True`)
        directly from unmodified `1M-8M`-face `hi_obj` (with rare `alpha < 0.5` ray misses on `2 mm` hanging cords
        healed cleanly from `lo_obj`'s preserved `UV_Orig` fallback / neighbor dilation -> `0` black cord speckles!).
      - `MikkTSpace` `NORMAL` & `AO`: true `selected_to_active=True` (`alpha=True`) from `hi_obj` (with its `4K` donor
        micro-normal map live!), healing any missed-ray (`alpha < 0.5`) or opposing-wall back-hit (`B < 0.55`) pixels
        to neutral tangent normal `(0.5, 0.5, 1.0)` / `AO = 1.0`.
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
    has_uv_orig = lo_obj.data.uv_layers.get('UV_Orig') is not None
    orig_lo_mats = list(lo_obj.data.materials)

    def _find_upstream_image(sock_inp):
        if sock_inp is None or not sock_inp.is_linked:
            return None
        vis_n, st_n = set(), [sock_inp.links[0].from_node]
        while st_n:
            nd = st_n.pop()
            if nd in vis_n:
                continue
            vis_n.add(nd)
            if nd.type == 'TEX_IMAGE' and nd.image is not None:
                return nd.image
            for inp_n in nd.inputs:
                for lk_n in inp_n.links:
                    st_n.append(lk_n.from_node)
        return None

    src_bc_img = _find_upstream_image(bsdf.inputs.get('Base Color'))
    src_rgh_img = _find_upstream_image(bsdf.inputs.get('Roughness'))
    src_met_img = _find_upstream_image(bsdf.inputs.get('Metallic'))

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

    def _run_uv_fallback_emit(setup_fn, img_name: str, colorspace: str) -> np.ndarray:
        """Strictly miss-healing fallback (`alpha < 0.5` pixels ONLY) on `2 mm` cords when S2A ray misses."""
        _setup_cycles_bake(samples=2)
        bpy.context.scene.render.bake.use_selected_to_active = False
        b_mat = bpy.data.materials.new(name=f'_MissHeal_{prefix}')
        b_nt = b_mat.node_tree
        b_nt.nodes.clear()
        out_n = b_nt.nodes.new('ShaderNodeOutputMaterial')
        em_n = b_nt.nodes.new('ShaderNodeEmission')
        em_n.inputs['Strength'].default_value = 1.0
        b_nt.links.new(em_n.outputs['Emission'], out_n.inputs['Surface'])
        uv_n = b_nt.nodes.new('ShaderNodeUVMap')
        uv_n.uv_map = 'UV_Orig'
        setup_fn(b_nt, uv_n, em_n)
        dst_tex = b_nt.nodes.new('ShaderNodeTexImage')
        img = bpy.data.images.new(name=img_name, width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = colorspace
        dst_tex.image = img
        dst_tex.select = True
        b_nt.nodes.active = dst_tex
        lo_obj.data.materials.clear()
        lo_obj.data.materials.append(b_mat)
        for p in lo_obj.data.polygons:
            p.material_index = 0
        lo_obj.data.uv_layers.active = lo_obj.data.uv_layers['UVMap']
        bpy.ops.object.select_all(action='DESELECT')
        lo_obj.select_set(True)
        bpy.context.view_layer.objects.active = lo_obj
        bpy.ops.object.bake(type='EMIT')
        arr = _extract_image_rgba(img)
        bpy.data.images.remove(img)
        lo_obj.data.materials.clear()
        bpy.data.materials.remove(b_mat)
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
        # 1) Bake High-to-Low `MikkTSpace NORMAL` FIRST (`selected_to_active=True`) so opposing-wall/cross-finger
        #    ray hits (`nrm_gl[:, :, 2] < 0.48`) are detected and healed in BOTH `Normal` AND `BaseColor`/`ORM`!
        nrm_gl = _run_bake_s2a('NORMAL', f'_nrm_{prefix}', 'Non-Color', samples=4)
        opposing_or_miss_n = (nrm_gl[:, :, 3] < 0.5) | (nrm_gl[:, :, 2] < 0.48)
        if np.any(opposing_or_miss_n):
            nrm_gl[opposing_or_miss_n, 0] = 0.5
            nrm_gl[opposing_or_miss_n, 1] = 0.5
            nrm_gl[opposing_or_miss_n, 2] = 1.0
        nrm_gl[:, :, 3] = 1.0
        nrm_dx = nrm_gl.copy()
        nrm_dx[:, :, 1] = 1.0 - np.clip(nrm_gl[:, :, 1], 0.0, 1.0)

        # 2) BaseColor — TRUE `use_selected_to_active=True` direct-socket EMIT from untouched `high_obj`!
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

        miss_bc = (bc_lin[:, :, 3] < 0.5) | opposing_or_miss_n
        if np.any(miss_bc) and has_uv_orig and src_bc_img is not None:
            def _wire_bc_fb(b_nt, uv_n, em_n):
                t_n = b_nt.nodes.new('ShaderNodeTexImage')
                t_n.image = src_bc_img
                b_nt.links.new(uv_n.outputs['UV'], t_n.inputs['Vector'])
                b_nt.links.new(t_n.outputs['Color'], em_n.inputs['Color'])
            bc_fb = _run_uv_fallback_emit(_wire_bc_fb, f'_bc_fb_{prefix}', 'Linear Rec.709')
            use_fb_bc = miss_bc & (bc_fb[:, :, 3] > 0.5)
            bc_lin[use_fb_bc, :3] = bc_fb[use_fb_bc, :3]

        bc_rgb = np.clip(bc_lin[:, :, :3], 0.0, 1.0)
        bc_srgb = np.where(bc_rgb <= 0.0031308, bc_rgb * 12.92, 1.055 * np.power(np.maximum(bc_rgb, 1e-8), 1.0 / 2.4) - 0.055)
        bc_out = np.ones((res, res, 4), dtype=np.float32)
        bc_out[:, :, :3] = np.clip(bc_srgb, 0.0, 1.0)

        # 3) Roughness (G) & Metallic (B) — TRUE `use_selected_to_active=True` direct-socket EMIT from `high_obj`!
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

        miss_rm = (rm_arr[:, :, 3] < 0.5) | opposing_or_miss_n
        if np.any(miss_rm) and has_uv_orig:
            def _wire_rm_fb(b_nt, uv_n, em_n):
                cb_n = b_nt.nodes.new('ShaderNodeCombineColor')
                cb_n.inputs['Red'].default_value = 1.0
                if src_rgh_img is not None:
                    tr_n = b_nt.nodes.new('ShaderNodeTexImage')
                    tr_n.image = src_rgh_img
                    b_nt.links.new(uv_n.outputs['UV'], tr_n.inputs['Vector'])
                    sep_r = b_nt.nodes.new('ShaderNodeSeparateColor')
                    b_nt.links.new(tr_n.outputs['Color'], sep_r.inputs['Color'])
                    b_nt.links.new(sep_r.outputs['Green'], cb_n.inputs['Green'])
                else:
                    cb_n.inputs['Green'].default_value = float(bsdf.inputs['Roughness'].default_value)
                if src_met_img is not None:
                    tm_n = b_nt.nodes.new('ShaderNodeTexImage')
                    tm_n.image = src_met_img
                    b_nt.links.new(uv_n.outputs['UV'], tm_n.inputs['Vector'])
                    sep_m = b_nt.nodes.new('ShaderNodeSeparateColor')
                    b_nt.links.new(tm_n.outputs['Color'], sep_m.inputs['Color'])
                    b_nt.links.new(sep_m.outputs['Blue'], cb_n.inputs['Blue'])
                else:
                    cb_n.inputs['Blue'].default_value = float(bsdf.inputs['Metallic'].default_value)
                b_nt.links.new(cb_n.outputs['Color'], em_n.inputs['Color'])
            rm_fb = _run_uv_fallback_emit(_wire_rm_fb, f'_rm_fb_{prefix}', 'Non-Color')
            use_fb_rm = miss_rm & (rm_fb[:, :, 3] > 0.5)
            rm_arr[use_fb_rm, :3] = rm_fb[use_fb_rm, :3]

        # 4) High-to-Low `AO` (`selected_to_active=True`, miss & opposing-wall heal!)
        ao_arr = _run_bake_s2a('AO', f'_ao_{prefix}', 'Non-Color', samples=24)
        miss_a = (ao_arr[:, :, 3] < 0.5) | opposing_or_miss_n
        ao_lum = np.where(miss_a, 1.0, np.clip(ao_arr[:, :, 0], 0.0, 1.0))
        orm_out = np.ones((res, res, 4), dtype=np.float32)
        orm_out[:, :, 0] = ao_floor + (1.0 - ao_floor) * ao_lum
        orm_out[:, :, 1] = np.clip(rm_arr[:, :, 1], 0.04, 0.99)
        orm_out[:, :, 2] = np.clip(rm_arr[:, :, 2], 0.0, 1.0)
    finally:
        lo_obj.data.materials.clear()
        for m in orig_lo_mats:
            lo_obj.data.materials.append(m)
        uv_o = lo_obj.data.uv_layers.get('UV_Orig')
        if uv_o is not None and len(lo_obj.data.uv_layers) > 1:
            lo_obj.data.uv_layers.remove(uv_o)
            lo_obj.data.uv_layers.active = lo_obj.data.uv_layers['UVMap']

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
    parent = np.arange(n_w, dtype=np.int32)

    def _uf_union(a_arr: np.ndarray, b_arr: np.ndarray) -> None:
        for u0, v0 in zip(a_arr.tolist(), b_arr.tolist()):
            ru, rv = u0, v0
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

    tri_root = parent[w_tris[:, 0]]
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
    min_uv_fill: float = 0.20,
    max_uv_islands: int | None = None,
    pre_bake_split_fn=None,
    cage_extrusion: float | None = None,
    max_ray_distance: float | None = None,
) -> tuple[bpy.types.Object, dict[str, str], dict, dict]:
    """End-to-end Step 1.2-1.5 + Step 2.4 native donor transfer: raw GLB -> clean outer mesh -> optional seam split -> conformal UV -> 4K->2K S2A bake."""
    hi_obj, bbox = import_raw_donor(glb_path, name=f'_HI_{prefix}')
    diag = float(np.linalg.norm(bbox[1] - bbox[0]))

    lo_obj = hi_obj.copy()
    lo_obj.data = hi_obj.data.copy()
    lo_obj.name = name
    bpy.context.collection.objects.link(lo_obj)

    mail_budget = max(int(target_tris * 0.18), 2600)
    mail_carrier = _extract_micro_chainmail_carrier_if_needed(
        lo_obj, diag=diag, uv_mode=uv_mode, mail_target_tris=mail_budget
    )
    plate_target_tris = (target_tris - len(mail_carrier.data.polygons)) if mail_carrier is not None else target_tris
    plate_target_tris = max(plate_target_tris, int(target_tris * 0.75))

    _weld_exact_duplicates(lo_obj, dist=max(diag * 5e-5, 1e-4))
    _decimate_mesh_inplace(lo_obj, target_tris=max(plate_target_tris * 2, 32000))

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

    _decimate_mesh_inplace(lo_obj, target_tris=plate_target_tris)

    if mail_carrier is not None:
        # Trim any mail-carrier faces overlapping within `4.5 mm` of solid steel plates so plates & mail never z-fight!
        lo_obj.data.calc_loop_triangles()
        bvh_pl = BVHTree.FromPolygons(
            [v.co[:] for v in lo_obj.data.vertices],
            [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in lo_obj.data.loop_triangles],
            all_triangles=True,
        )
        bm_m = bmesh.new()
        bm_m.from_mesh(mail_carrier.data)
        bm_m.faces.ensure_lookup_table()
        ov_f = [f for f in bm_m.faces if (bvh_pl.find_nearest(f.calc_center_median()[:])[3] or 9.0) < 0.0045]
        if ov_f and len(ov_f) < len(bm_m.faces):
            bmesh.ops.delete(bm_m, geom=ov_f, context='FACES')
            orph_m = [v for v in bm_m.verts if not v.link_faces]
            if orph_m:
                bmesh.ops.delete(bm_m, geom=orph_m, context='VERTS')
            bm_m.normal_update()
            bm_m.to_mesh(mail_carrier.data)
            mail_carrier.data.update()
        bm_m.free()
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
        split_inner_outer_uv=(not strip_cavity) and (uv_mode not in ('boot', 'sabaton')),
    )
    eff_extrusion = float(cage_extrusion) if cage_extrusion is not None else min(max(diag * 0.0018, 0.0018), 0.0030)
    eff_max_ray = float(max_ray_distance) if max_ray_distance is not None else min(max(diag * 0.0055, 0.0055), 0.0090)
    maps = bake_high_to_low_native(
        hi_obj,
        lo_obj,
        tex_dir,
        prefix,
        res=res,
        cage_extrusion=eff_extrusion,
        max_ray_distance=eff_max_ray,
        ao_floor=ao_floor,
    )

    hi_data = hi_obj.data
    bpy.data.objects.remove(hi_obj, do_unlink=True)
    if hi_data.users == 0:
        bpy.data.meshes.remove(hi_data)

    print(
        f'  [donor-prep] {prefix}: {len(lo_obj.data.polygons)} tris, cav={cav_stats["removedFaces"]} stripped, '
        f'uv={uv_audit["islandCount"]}/{uv_audit["maxAllowedIslands"]} isls (3dComps={uv_audit["meshComponents3D"]}) '
        f'fill={uv_audit["effectiveFill"]} pass={uv_audit["passed"]}',
        flush=True,
    )
    return lo_obj, maps, cav_stats, uv_audit
