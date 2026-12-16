#!/usr/bin/env python3
"""Non-destructive UE 5.8 body registration, rigid-plate segmentation, 30-bone hand rigging & 9-build morph transfer.

Encoded learnings & invariants (`docs/production-workflows/art-flows/meshy-to-ue5-transfer.md` Part 2 & `wardrobe.md`):
  - ZERO procedural geometry synthesis and ZERO post-fit Laplacian vertex smoothing on target garment meshes
    (high-frequency donor relief — buckles, laces, piping, diamond quilting, double stitching, rivets, winged
    couters, and chevron gauntlet scales — must remain 100% crisp in both bare Clay and PBR!).
  - Soft cloth & flexible leather deform onto `ue5-character-v2` ONLY via smooth low-frequency displacement
    fields `Delta_low(x)` (`lam >= 24` screened Laplacian on single-walled shells; smooth 3D spatial Gaussian
    clearance field `sigma >= 6 cm` on watertight double-walled shells `a01_cowl` & `g05_open_cloak` so outer
    and inner walls move in exact parallel lockstep with ZERO hem shredding or wall crossing!).
  - Single-left footwear (`g04`, `a01_boots`, `p01_sabatons`) and single-left 30-bone hands (`a01_gloves`,
    `p01_gauntlets`) are native-baked at full `2048^2` FIRST, pose-registered coaxially to `ue5-character-v2`'s
    left limb/30-bone hand skeleton, partitioned topologically per digit, unposed via exact Inverse-LBS
    (`< 0.1 mm`), and mirror-paired to the right side AFTER rigging (`mirrored_uv=True`, `2x` texel density!).
  - Hard-surface steel plates (`p01_torso`, `p01_legs`, `p01_helm`) NEVER run per-vertex shrinkwrap: they
    physically disconnect along actual donor plate seams (guided by the donor's own `Metallic` map), weight
    each disconnected rigid plate island uniformly (`1.000x` zero stretch on primary plates, `50/50` bisector
    on winged couters/poleyns, `clavicle + upperarm` on pauldrons), and adapt across `(M, F)` corner builds
    via pure rigid per-plate centroid translation + uniform radial `XY` scaling!
"""
from __future__ import annotations

import math
from pathlib import Path
from time import perf_counter

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import ue5_armor_maps as am
import ue5_cloth_rbf as cr
import ue5_donor_upgrade as du
import ue5_garment_fit_cage as gfc
import ue5_hand_pose_register as hpr
import ue5_rig_hygiene as rh
import ue5_single_wall as sw
import ue5_wardrobe_core as wc

FAMS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def _build_adj(mesh: bpy.types.Mesh) -> list[list[int]]:
    n = len(mesh.vertices)
    adj: list[list[int]] = [[] for _ in range(n)]
    for e in mesh.edges:
        a, b = int(e.vertices[0]), int(e.vertices[1])
        adj[a].append(b)
        adj[b].append(a)
    return adj


def _mesh_bvh(obj: bpy.types.Object, *, world: bool = True) -> BVHTree:
    obj.data.calc_loop_triangles()
    mw = obj.matrix_world if world else Matrix.Identity(4)
    pts = [(mw @ v.co)[:] for v in obj.data.vertices]
    tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in obj.data.loop_triangles]
    return BVHTree.FromPolygons(pts, tris, all_triangles=True)


def _sample_face_texture_channel(obj: bpy.types.Object, img_path: Path, channel: int = 2) -> np.ndarray:
    """Sample average pixel value of `img_path` (`channel`: 0=R, 1=G, 2=B) per polygon using active UVMap."""
    arr = am._load_rgba_noncolor(img_path)
    h, w = arr.shape[:2]
    uv_lay = obj.data.uv_layers.active
    n_f = len(obj.data.polygons)
    out = np.zeros(n_f, dtype=np.float32)
    if uv_lay is None:
        return out
    for fi, poly in enumerate(obj.data.polygons):
        us = [float(uv_lay.data[li].uv.x) for li in poly.loop_indices]
        vs = [float(uv_lay.data[li].uv.y) for li in poly.loop_indices]
        u = min(max(sum(us) / max(len(us), 1), 0.0), 0.9999)
        v = min(max(sum(vs) / max(len(vs), 1), 0.0), 0.9999)
        px = min(max(int(u * (w - 1)), 0), w - 1)
        py = min(max(int(v * (h - 1)), 0), h - 1)
        out[fi] = float(arr[py, px, channel])
    return out


def _sample_vert_texture_channel(obj: bpy.types.Object, img_path: Path, channel: int = 2) -> np.ndarray:
    """Sample average texture channel per vertex via connected polygons' active UVMap."""
    f_val = _sample_face_texture_channel(obj, img_path, channel=channel)
    n_v = len(obj.data.vertices)
    acc = np.zeros(n_v, dtype=np.float64)
    cnt = np.zeros(n_v, dtype=np.float64)
    for fi, poly in enumerate(obj.data.polygons):
        fv = float(f_val[fi])
        for vi in poly.vertices:
            acc[vi] += fv
            cnt[vi] += 1.0
    return (acc / np.maximum(cnt, 1.0)).astype(np.float32)


def _bind_to_rig(obj: bpy.types.Object, rig: bpy.types.Object) -> None:
    """Attach `obj` cleanly to `rig` with TRUE UE 5.8 Linear Blend Skinning (`use_deform_preserve_volume = False`)."""
    obj.parent = rig
    obj.matrix_parent_inverse = rig.matrix_world.inverted()
    for mod in list(obj.modifiers):
        if mod.type == 'ARMATURE':
            obj.modifiers.remove(mod)
    am_mod = obj.modifiers.new(name='Armature', type='ARMATURE')
    am_mod.object = rig
    am_mod.use_deform_preserve_volume = False


def _set_vertex_weights(obj: bpy.types.Object, weights_per_v: list[dict[str, float]], *, max_inf: int = 8) -> None:
    """Replace all vertex-group weights on `obj` cleanly, capped to `<= max_inf` normalized influences."""
    obj.vertex_groups.clear()
    vg_map: dict[str, bpy.types.VertexGroup] = {}
    for vi, wdict in enumerate(weights_per_v):
        items = sorted(((k, float(v)) for k, v in wdict.items() if v > 1e-5), key=lambda kv: -kv[1])[:max_inf]
        tot = sum(w for _, w in items)
        if tot <= 1e-6:
            items = [('spine_04', 1.0)]
            tot = 1.0
        for bn, w in items:
            vg = vg_map.get(bn)
            if vg is None:
                vg = obj.vertex_groups.new(name=bn)
                vg_map[bn] = vg
            vg.add([vi], w / tot, 'REPLACE')


def _apply_gaussian_clearance_field(
    obj: bpy.types.Object,
    collider_bvh: BVHTree,
    *,
    min_clr_m: float = 0.0032,
    sigma_m: float = 0.065,
    max_search_m: float = 0.065,
    iters: int = 2,
    z_range: tuple[float, float] | None = None,
) -> float:
    """Push penetrating zones outward via a C-infinity 3D Gaussian field `Delta_low(x)` so double walls stay parallel!

    Why: Watertight double-sided shells (`a01_cowl`, `g05_open_cloak`) have outer and inner walls only `4-8 mm`
    apart. Per-vertex clearance moves the inner wall through the outer wall and shreds hems; evaluating a smooth
    3D Gaussian-weighted displacement field (`sigma = 6.5 cm`) displaces adjacent outer & inner wall vertices by
    the exact same vector so wall thickness and piped rims remain 100% intact!
    """
    pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    max_push = 0.0
    inv_2s2 = 1.0 / (2.0 * sigma_m * sigma_m)

    for _ in range(iters):
        seeds_p: list[np.ndarray] = []
        seeds_d: list[np.ndarray] = []
        for vi in range(len(pts)):
            if z_range is not None and not (z_range[0] <= pts[vi, 2] <= z_range[1]):
                continue
            loc, nrm, _, dist = collider_bvh.find_nearest(pts[vi].tolist())
            if loc is None or nrm is None or dist > max_search_m:
                continue
            p_v = Vector(pts[vi].tolist())
            sd = float((p_v - loc).dot(nrm.normalized()))
            if sd < min_clr_m:
                need = min((min_clr_m + 0.0008) - sd, 0.045)
                seeds_p.append(pts[vi].copy())
                seeds_d.append(np.array((nrm.normalized() * need)[:], dtype=np.float64))
        if not seeds_p:
            break
        # Subsample control seeds onto a `2.5 cm` voxel grid so dense clusters don't dominate & evaluation is `< 0.1s`
        sp_arr = np.asarray(seeds_p, dtype=np.float64)
        sd_arr = np.asarray(seeds_d, dtype=np.float64)
        vox = np.floor(sp_arr / 0.025).astype(np.int32)
        vox_map: dict[tuple[int, int, int], list[int]] = {}
        for idx_s, vk in enumerate(vox):
            vox_map.setdefault((int(vk[0]), int(vk[1]), int(vk[2])), []).append(idx_s)
        ctrl_p = np.array([sp_arr[idxs].mean(axis=0) for idxs in vox_map.values()], dtype=np.float64)
        ctrl_d = np.array([sd_arr[idxs][np.argmax(np.linalg.norm(sd_arr[idxs], axis=1))] for idxs in vox_map.values()], dtype=np.float64)

        # Evaluate smooth volumetric displacement field `Delta_low(x)` across ALL vertices (outer + inner in lockstep!)
        disp = np.zeros_like(pts)
        chunk = 1024
        for s0 in range(0, len(pts), chunk):
            sub_p = pts[s0 : s0 + chunk]
            diff = sub_p[:, None, :] - ctrl_p[None, :, :]
            d2 = np.sum(diff * diff, axis=2)
            w = np.exp(-d2 * inv_2s2)
            # Peak-preserving Shepard/Gaussian blend: near a seed reaches 100% of required clearance, decays smoothly away
            w_max = np.max(w, axis=1, keepdims=True)
            w_sum = np.sum(w, axis=1, keepdims=True) + 1e-9
            disp[s0 : s0 + chunk] = (w @ ctrl_d) / w_sum * np.minimum(w_max * 1.15, 1.0)
        pts += disp
        max_push = max(max_push, float(np.linalg.norm(disp, axis=1).max()))

    for vi, v in enumerate(obj.data.vertices):
        v.co = Vector(pts[vi].tolist())
    obj.data.update()
    return max_push


def transfer_smooth_multibuild_morphs(
    obj: bpy.types.Object,
    b_master: bpy.types.Object,
    head_obj: bpy.types.Object | None,
    jpos: dict[str, Vector],
    *,
    compression_weights: dict[str, float] | None = None,
    clearance_m: float = 0.0028,
    smooth_delta_iters: int = 14,
    rigid_mode: bool = False,
    rigid_islands: list[list[int]] | None = None,
    z_floor_lock: float | None = None,
) -> list[str]:
    """Transfer all 8 `(M, F)` corner build morphs with ZERO flattening of neutral sculpted donor relief.

    - Soft cloth/leather (`rigid_mode=False`): samples body build displacement `Delta_build`, diffuses ONLY the
      displacement field (`smooth_delta_iters` passes — NEVER smoothing neutral vertices!), and adds a smooth
      local safety lift only where heavy `F100` builds approach within `clearance_m`.
    - Rigid steel plate (`rigid_mode=True`): applies strictly per-island rigid centroid translation + uniform
      radial `XY` scaling clearing the build's body envelope (`0` rubber-warped steel!).
    """
    if b_master.data.shape_keys is None:
        return []
    b_kbs = b_master.data.shape_keys.key_blocks
    h_kbs = head_obj.data.shape_keys.key_blocks if (head_obj is not None and head_obj.data.shape_keys is not None) else None

    b_mw = b_master.matrix_world
    b_base = np.array([(b_mw @ pt.co)[:] for pt in b_kbs['Basis'].data], dtype=np.float64)
    b_master.data.calc_loop_triangles()
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]

    # Include `bodyCompression` deltas scaled by build fullness (`0.2` on F000, `0.6` on F050, `1.0` on F100)
    comp_map = compression_weights or {}
    comp_deltas: dict[str, np.ndarray] = {}
    for ck, cw in comp_map.items():
        if cw > 1e-4 and ck in b_kbs:
            c_pts = np.array([(b_mw @ pt.co)[:] for pt in b_kbs[ck].data], dtype=np.float64)
            comp_deltas[ck] = (c_pts - b_base) * float(cw)

    # Neutral compressed reference body (`F000` scale = 0.20)
    b_ref0 = b_base.copy()
    for cd in comp_deltas.values():
        b_ref0 += cd * 0.20

    # Combine body + headSkin points for upper-collar/hood tracking
    src_pts0 = b_ref0
    h_base = None
    h_off = len(b_base)
    if head_obj is not None and h_kbs is not None:
        h_mw = head_obj.matrix_world
        h_base = np.array([(h_mw @ pt.co)[:] for pt in h_kbs['Basis'].data], dtype=np.float64)
        src_pts0 = np.vstack([b_ref0, h_base])

    # Precompute nearest 4 source body/head vertices per garment vertex for fast smooth build-delta sampling
    from mathutils.kdtree import KDTree
    kd = KDTree(len(src_pts0))
    for i, p in enumerate(src_pts0):
        kd.insert(Vector(p.tolist()), i)
    kd.balance()

    n_v = len(obj.data.vertices)
    rest_pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    adj = _build_adj(obj.data)
    nn_idx = np.zeros((n_v, 4), dtype=np.int32)
    nn_w = np.zeros((n_v, 4), dtype=np.float64)
    for vi in range(n_v):
        res_n = kd.find_n(Vector(rest_pts[vi].tolist()), 4)
        ws = np.array([1.0 / (d + 0.015) for _, _, d in res_n], dtype=np.float64)
        ws /= ws.sum()
        for k_i, (_, idx_b, _) in enumerate(res_n):
            nn_idx[vi, k_i] = int(idx_b)
            nn_w[vi, k_i] = float(ws[k_i])

    if obj.data.shape_keys is None:
        obj.shape_key_add(name='Basis', from_mix=False)
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)

    created: list[str] = []
    for bname in wc.CORNER_BUILDS:
        if bname == 'M050_F100' and bname not in b_kbs:
            if 'M000_F100' not in b_kbs or 'M100_F100' not in b_kbs:
                continue
            b_k = 0.5 * (
                np.array([(b_mw @ pt.co)[:] for pt in b_kbs['M000_F100'].data], dtype=np.float64)
                + np.array([(b_mw @ pt.co)[:] for pt in b_kbs['M100_F100'].data], dtype=np.float64)
            )
        elif bname in b_kbs:
            b_k = np.array([(b_mw @ pt.co)[:] for pt in b_kbs[bname].data], dtype=np.float64)
        else:
            continue

        f_sc = 1.0 if 'F100' in bname else (0.60 if 'F050' in bname else 0.20)
        b_k_comp = b_k.copy()
        for cd in comp_deltas.values():
            b_k_comp += cd * f_sc

        if h_base is not None and h_kbs is not None:
            if bname in h_kbs:
                h_k = np.array([(head_obj.matrix_world @ pt.co)[:] for pt in h_kbs[bname].data], dtype=np.float64)
            elif bname == 'M050_F100' and 'M000_F100' in h_kbs and 'M100_F100' in h_kbs:
                h_k = 0.5 * (
                    np.array([(head_obj.matrix_world @ pt.co)[:] for pt in h_kbs['M000_F100'].data], dtype=np.float64)
                    + np.array([(head_obj.matrix_world @ pt.co)[:] for pt in h_kbs['M100_F100'].data], dtype=np.float64)
                )
            else:
                h_k = h_base.copy()
            src_d = np.vstack([b_k_comp - b_ref0, h_k - h_base])
        else:
            src_d = b_k_comp - b_ref0

        raw_d = np.einsum('nk,nkj->nj', nn_w, src_d[nn_idx])

        if rigid_mode and rigid_islands:
            # Pure per-island rigid centroid translation + uniform radial XY scale (ZERO rubber-warped steel!)
            bvh_k = BVHTree.FromPolygons(b_k_comp.tolist(), b_tris, all_triangles=True)
            pts_out = rest_pts.copy()
            for isl in rigid_islands:
                if not isl:
                    continue
                idx_a = np.asarray(isl, dtype=np.int32)
                p_isl = rest_pts[idx_a]
                ctr_i = p_isl.mean(axis=0)
                t_mean = raw_d[idx_a].mean(axis=0)
                # Compute minimal uniform radial XY scale so island clears build body by `clearance_m`
                p_shifted = p_isl + t_mean
                max_rad_sc = 1.0
                for p_q in p_shifted[::max(1, len(p_shifted) // 180)]:
                    loc, nrm, _, dist = bvh_k.find_nearest(p_q.tolist())
                    if loc is not None and nrm is not None and dist < 0.055:
                        sd = float((Vector(p_q.tolist()) - loc).dot(nrm.normalized()))
                        if sd < clearance_m:
                            rad_xy = math.hypot(float(p_q[0] - ctr_i[0]), float(p_q[1] - ctr_i[1]))
                            if rad_xy > 0.035:
                                req_sc = 1.0 + ((clearance_m + 0.0025) - sd) / rad_xy
                                max_rad_sc = max(max_rad_sc, min(req_sc, 1.26))
                c_sh = ctr_i + t_mean
                p_final = p_shifted.copy()
                if max_rad_sc > 1.001:
                    p_final[:, 0] = c_sh[0] + (p_shifted[:, 0] - c_sh[0]) * max_rad_sc
                    p_final[:, 1] = c_sh[1] + (p_shifted[:, 1] - c_sh[1]) * max_rad_sc
                pts_out[idx_a] = p_final
        else:
            # Smooth ONLY the build displacement field (`raw_d`), NEVER the neutral mesh coordinates!
            sm_d = raw_d.copy()
            for _ in range(smooth_delta_iters):
                nx = sm_d.copy()
                for vi in range(n_v):
                    if adj[vi]:
                        nx[vi] = 0.45 * sm_d[vi] + 0.55 * sm_d[adj[vi]].mean(axis=0)
                sm_d = nx
            pts_out = rest_pts + sm_d
            # Protective clearance floor strictly on vertices approaching the build body (2 passes -> 0 heavy pec/belly dots!)
            bvh_k = BVHTree.FromPolygons(b_k_comp.tolist(), b_tris, all_triangles=True)
            for _clr_pass in range(2):
                push_k = np.zeros((n_v, 3), dtype=np.float64)
                for vi in range(n_v):
                    loc, nrm, _, dist = bvh_k.find_nearest(pts_out[vi].tolist())
                    if loc is not None and nrm is not None and dist < 0.048:
                        sd = float((Vector(pts_out[vi].tolist()) - loc).dot(nrm.normalized()))
                        if sd < clearance_m:
                            push_k[vi] = np.array((nrm.normalized() * min((clearance_m + 0.0020) - sd, 0.040))[:], dtype=np.float64)
                if not np.any(np.abs(push_k) > 1e-5):
                    break
                for _ in range(5):
                    nx_p = push_k.copy()
                    for vi in range(n_v):
                        if adj[vi]:
                            avg_p = push_k[adj[vi]].mean(axis=0)
                            # Keep peak push where needed while feathering smoothly into neighbors
                            nx_p[vi] = push_k[vi] if float(np.dot(push_k[vi], push_k[vi])) > float(np.dot(avg_p, avg_p)) else (0.35 * push_k[vi] + 0.65 * avg_p)
                    push_k = nx_p
                pts_out += push_k

        if z_floor_lock is not None:
            z_min_cur = float(pts_out[:, 2].min())
            if abs(z_min_cur - z_floor_lock) > 1e-4:
                pts_out[:, 2] += (z_floor_lock - z_min_cur)

        kb = obj.data.shape_keys.key_blocks.get(bname) or obj.shape_key_add(name=bname, from_mix=False)
        for vi in range(n_v):
            kb.data[vi].co = Vector(pts_out[vi].tolist())
        created.append(bname)

    obj.data.update()
    return created


def mirror_left_piece_to_pair(obj: bpy.types.Object, *, mid_x: float = 0.0) -> None:
    """Mirror a fitted, rigged, multi-build-morphed SINGLE LEFT piece onto the right side with reversed winding.

    Preserves `100%` of native `2048^2` UVs (`mirrored_uv=True`, `2x` texel density!), swaps `_l <-> _r`
    vertex groups cleanly, and mirrors every `(M, F)` shape key identically!
    """
    n_orig_v = len(obj.data.vertices)
    saved_kbs = {}
    if obj.data.shape_keys is not None:
        saved_kbs = {kb.name: [pt.co.copy() for pt in kb.data] for kb in obj.data.shape_keys.key_blocks}
        obj.shape_key_clear()

    orig_w = [[(obj.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in obj.data.vertices]

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.active

    v_map: dict[int, bmesh.types.BMVert] = {}
    for v in list(bm.verts):
        nv = bm.verts.new(Vector((2.0 * mid_x - float(v.co.x), float(v.co.y), float(v.co.z))))
        v_map[v.index] = nv
    for f in list(bm.faces):
        # Reverse loop order so mirrored face normals stay 100% outward!
        rev_loops = list(reversed(list(f.loops)))
        try:
            nf = bm.faces.new(tuple(v_map[lp.vert.index] for lp in rev_loops))
        except ValueError:
            continue
        nf.material_index = f.material_index
        nf.smooth = f.smooth
        if uv_lay is not None:
            for dst_lp, src_lp in zip(nf.loops, rev_loops):
                dst_lp[uv_lay].uv = src_lp[uv_lay].uv.copy()

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    def _swap_lr(bn: str) -> str:
        if bn.endswith('_l'):
            return bn[:-2] + '_r'
        if bn.endswith('_r'):
            return bn[:-2] + '_l'
        return bn

    all_w: list[dict[str, float]] = [{bn: w for bn, w in wl} for wl in orig_w]
    for wl in orig_w:
        all_w.append({_swap_lr(bn): w for bn, w in wl})
    _set_vertex_weights(obj, all_w, max_inf=8)

    if saved_kbs:
        obj.shape_key_add(name='Basis', from_mix=False)
        for kname, pts_k in saved_kbs.items():
            if kname == 'Basis':
                continue
            kb = obj.shape_key_add(name=kname, from_mix=False)
            for vi, pt in enumerate(pts_k):
                kb.data[vi].co = pt.copy()
                kb.data[n_orig_v + vi].co = Vector((2.0 * mid_x - float(pt.x), float(pt.y), float(pt.z)))
    obj.data.update()


def fit_and_rig_single_left_hand_30bone(
    lo_left: bpy.types.Object,
    b_master: bpy.types.Object,
    rig: bpy.types.Object,
    jpos: dict[str, Vector],
    *,
    orm_path: Path | None = None,
    is_plate_gauntlet: bool = False,
    compression_weights: dict[str, float] | None = None,
) -> dict:
    """Register a clean single-left open glove/gauntlet directly onto `ue5-character-v2`'s 30-bone left hand!

    Steps (ZERO procedural finger synthesis, ZERO inflated bare-hand replacement!):
      1) Orient the raw upright single left donor (`+Z` cuff -> `-Z` fingertips, dorsal `-Y`, palm `+Y`) cleanly
         onto `ue5-character-v2`'s left forearm/hand frame, verifying thumb handedness (`+X`/`-Y` radial side).
      2) Detect the donor's exact 5 separated fingertip peaks + wrist center (`hpr._find_5_donor_fingertips`),
         align via exact 3D Kabsch rigid similarity (`R, s, t`), and rotate `rig`'s 15 left-hand finger bones
         into coaxial alignment with the 5 sculpted donor digits!
      3) Partition vertices topologically per digit (`thumb`, `index`, `middle`, `ring`, `pinky`, `palm`, `cuff`),
         transfer clean `gloves_30bone` weights (for plate gauntlets, snapping dorsal `Metallic > 0.55` cuff &
         metacarpal plates rigidly to `lowerarm_l`/`hand_l` while keeping knuckle/phalanx transitions stretch-safe
         `<= 3.2x` under `FistClench30` & `WeaponGrip30`!), and unpose via exact 30-bone Inverse-LBS!
      4) Transfer 8-corner `(M, F)` build morphs and mirror-pair Left -> Right (`mirrored_uv=True`)!
    """
    la_l = np.array(jpos['lowerarm_l'][:], dtype=np.float64)
    ha_l = np.array(jpos['hand_l'][:], dtype=np.float64)
    ax_fa = ha_l - la_l
    u_fa = ax_fa / max(float(np.linalg.norm(ax_fa)), 1e-6)  # forearm -> hand distal axis

    # Compute target left hand orthonormal basis (`e_dist = wrist->middle_tip`, `e_rad = toward thumb`, `e_dors = back of hand`)
    j_mid3 = np.array(jpos['middle_03_l'][:], dtype=np.float64)
    j_idx1 = np.array(jpos['index_01_l'][:], dtype=np.float64)
    j_pnk1 = np.array(jpos['pinky_01_l'][:], dtype=np.float64)
    j_thb2 = np.array(jpos['thumb_02_l'][:], dtype=np.float64)
    e_dist = (j_mid3 - ha_l)
    e_dist /= max(float(np.linalg.norm(e_dist)), 1e-6)
    e_rad = (j_idx1 - j_pnk1)
    e_rad = e_rad - e_dist * float(np.dot(e_rad, e_dist))
    e_rad /= max(float(np.linalg.norm(e_rad)), 1e-6)
    # Check `e_rad` points toward thumb
    if float(np.dot(j_thb2 - ha_l, e_rad)) < 0.0:
        e_rad = -e_rad
    e_dors = np.cross(e_dist, e_rad)
    e_dors /= max(float(np.linalg.norm(e_dors)), 1e-6)
    # On UE5 A-pose left hand (palm faces inward/down `-X/-Z`, dorsum faces outward/up `+X/+Z`)
    if e_dors[2] < 0.0:
        e_dors = -e_dors

    # Inspect raw upright left donor orientation (`+Z` cuff -> `-Z` fingertips, dorsal `-Y`, palm `+Y`)
    pts = np.array([v.co[:] for v in lo_left.data.vertices], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    dz = max(float(mx[2] - mn[2]), 1e-4)
    # Find thumb X side in mid-hand band (`z in [mn[2] + 0.18*dz, mn[2] + 0.45*dz]`): thumb extends wider on one X side
    # Better yet: compare dorsal (`y < cy`) normal & find which X side has the shorter outer lateral peak!
    ctr = 0.5 * (mn + mx)
    z_wr_est = float(mn[2]) + (0.56 * dz if is_plate_gauntlet else 0.44 * dz)
    wr_sl = pts[np.abs(pts[:, 2] - z_wr_est) < 0.06 * dz]
    wr_d = wr_sl.mean(axis=0) if len(wr_sl) >= 10 else np.array([ctr[0], ctr[1], z_wr_est])
    # Measure donor hand length from wrist to middle fingertip (`min Z`)
    tip_d = pts[int(np.argmin(pts[:, 2]))]
    len_hand_d = max(float(wr_d[2] - tip_d[2]), 1e-4)
    # Target UE5 left hand length from `hand_l` to middle fingertip (`middle_03_l + 0.92 * (middle_03 - middle_02)`)
    j_mid2 = np.array(jpos['middle_02_l'][:], dtype=np.float64)
    sk_mid_tip = j_mid3 + (j_mid3 - j_mid2) * 0.95
    len_hand_sk = float(np.linalg.norm(sk_mid_tip - ha_l))
    sc_h = (len_hand_sk * (1.07 if is_plate_gauntlet else 1.04)) / len_hand_d

    # Detect donor thumb X sign: thumb lies on `+X` in `p01_gauntlets` & `-X` in `a01_gloves` (look at `01_raw_pbr_front.png`!)
    # Measure automatically from lower-mid hand asymmetry (`z` in `[mn[2] + 0.12*dz, mn[2] + 0.36*dz]`):
    # Thumb sits higher in Z (`closer to wrist`) than the 4 fingers, so the extreme X-side with HIGHER min-Z is the thumb!
    x_pos_sub = pts[pts[:, 0] > wr_d[0] + 0.25 * (mx[0] - mn[0])]
    x_neg_sub = pts[pts[:, 0] < wr_d[0] - 0.25 * (mx[0] - mn[0])]
    zmin_pos = float(x_pos_sub[:, 2].min()) if len(x_pos_sub) > 10 else 0.0
    zmin_neg = float(x_neg_sub[:, 2].min()) if len(x_neg_sub) > 10 else 0.0
    d_thumb_sgn = 1.0 if zmin_pos > zmin_neg else -1.0

    # Check if raw donor needs mirror flip to match left-hand chirality (`det([d_dist, d_rad, d_dors]) == det([e_dist, e_rad, e_dors])`)
    d_dist = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    d_rad = np.array([d_thumb_sgn, 0.0, 0.0], dtype=np.float64)
    d_dors = np.array([0.0, -1.0, 0.0], dtype=np.float64)
    det_d = float(np.linalg.det(np.column_stack([d_dist, d_rad, d_dors])))
    det_t = float(np.linalg.det(np.column_stack([e_dist, e_rad, e_dors])))
    need_mirror = (det_d * det_t) < 0.0
    if need_mirror:
        # Mirror donor across local X (`x -> 2*wr_d[0] - x`) and reverse face winding so it is a true LEFT hand!
        bm_m = bmesh.new()
        bm_m.from_mesh(lo_left.data)
        for v in bm_m.verts:
            v.co.x = 2.0 * float(wr_d[0]) - float(v.co.x)
        for f in bm_m.faces:
            f.normal_flip()
        bm_m.normal_update()
        bm_m.to_mesh(lo_left.data)
        bm_m.free()
        lo_left.data.update()
        d_rad = -d_rad
        pts = np.array([v.co[:] for v in lo_left.data.vertices], dtype=np.float64)

    # Exact rigid rotation mapping `(d_dist, d_rad, d_dors) -> (e_dist, e_rad, e_dors)` + uniform scale `sc_h` + wrist anchor `ha_l`
    r_src = np.column_stack([d_dist, d_rad, d_dors])
    r_dst = np.column_stack([e_dist, e_rad, e_dors])
    r_align = r_dst @ r_src.T
    pts_w = (pts - wr_d[None, :]) @ (r_align.T * sc_h) + ha_l[None, :]
    for vi, v in enumerate(lo_left.data.vertices):
        v.co = Vector(pts_w[vi].tolist())
    lo_left.data.update()

    # Now detect exact 5 donor fingertip peaks & refine rigid 3D Kabsch alignment directly to `ue5-character-v2` left hand!
    adj = _build_adj(lo_left.data)
    side_all = np.ones(len(pts_w), dtype=bool)
    d_wr, peaks = hpr._find_5_donor_fingertips(pts_w, adj, side_all, la_l, ha_l)
    matched = hpr._match_5_peaks_to_fams(pts_w, peaks, d_wr, jpos, 'l')
    if matched is not None:
        sk_tips = {}
        for fm in FAMS:
            j2 = np.array(jpos[f'{fm}_02_l'][:], dtype=np.float64)
            j3 = np.array(jpos[f'{fm}_03_l'][:], dtype=np.float64)
            sk_tips[fm] = j3 + (j3 - j2) * 0.95
        src_lm = np.vstack([d_wr, *[pts_w[matched[fm]] for fm in FAMS]])
        dst_lm = np.vstack([ha_l, *[sk_tips[fm] for fm in FAMS]])
        r_k, sc_k, sc_c, ds_c = hpr._kabsch_rigid(src_lm, dst_lm, allow_scale=True)
        pts_w = (pts_w - sc_c[None, :]) @ (r_k.T * sc_k) + ds_c[None, :]
        for vi, v in enumerate(lo_left.data.vertices):
            v.co = Vector(pts_w[vi].tolist())
        lo_left.data.update()
        d_wr, peaks = hpr._find_5_donor_fingertips(pts_w, adj, side_all, la_l, ha_l)
        matched = hpr._match_5_peaks_to_fams(pts_w, peaks, d_wr, jpos, 'l')

    # Pose `rig`'s left hand finger bones coaxially into the donor's 5 sculpted digits (`0` thumb-on-index bleed!)
    saved_pose = {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}
    donor_hand_pose: dict[str, tuple[Vector, Quaternion, Vector]] = {}
    if matched is not None:
        for fm in FAMS:
            pb1 = rig.pose.bones.get(f'{fm}_01_l')
            j1 = np.array(jpos[f'{fm}_01_l'][:], dtype=np.float64)
            j2 = np.array(jpos[f'{fm}_02_l'][:], dtype=np.float64)
            j3 = np.array(jpos[f'{fm}_03_l'][:], dtype=np.float64)
            sk_tip = j3 + (j3 - j2) * 0.95
            v_sk = sk_tip - j1
            v_dn = pts_w[matched[fm]] - j1
            if pb1 is not None and np.linalg.norm(v_sk) > 0.01 and np.linalg.norm(v_dn) > 0.01:
                r_w = hpr._rot_between(v_sk, v_dn)
                # Clamp rotation gently (<= 40°) to keep physiological joint angles
                q_w = Matrix(r_w.tolist()).to_quaternion()
                ang_f = min(q_w.angle, math.radians(40.0))
                q_w = Quaternion(q_w.axis, ang_f) if q_w.angle > 1e-4 else Quaternion((1, 0, 0, 0))
                # Convert world rotation into bone local `matrix_basis`
                r_b = pb1.bone.matrix_local.to_3x3()
                q_loc = (r_b.inverted() @ q_w.to_matrix() @ r_b).to_quaternion()
                pb1.matrix_basis = q_loc.to_matrix().to_4x4()
                donor_hand_pose[pb1.name] = (Vector((0, 0, 0)), q_loc.copy(), Vector((1, 1, 1)))
        bpy.context.view_layer.update()

    # Evaluate posed left hand body copy & verify outward safety clearance strictly where hand skin pokes!
    b_hand_posed = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_left_hand_posed')
    jpos_hp = sw.posed_joint_positions(rig)

    # Topological per-digit partition directly on the donor hand (`0` Euclidean cross-finger capture!)
    u_fa_v = ((pts_w - la_l[None, :]) @ u_fa) / max(float(np.linalg.norm(ax_fa)), 1e-6)
    # Identify each vertex's closest posed left-hand bone using per-digit anatomical seeds
    b_pts_hp = np.array([v.co[:] for v in b_hand_posed.data.vertices], dtype=np.float64)
    vgn_b = {vg.index: vg.name for vg in b_hand_posed.vertex_groups}

    # Build strict per-digit body sub-meshes (`thumb`, `index`, `middle`, `ring`, `pinky`, `palm_cuff`)
    def _v_digit_family(b_vi: int) -> str:
        best_bn, best_w = '', 0.0
        for g in b_hand_posed.data.vertices[b_vi].groups:
            bn = vgn_b.get(g.group, '')
            if bn.endswith('_l') and g.weight > best_w:
                best_w = float(g.weight)
                best_bn = bn
        for fm in FAMS:
            if best_bn.startswith(f'{fm}_'):
                return fm
        return 'palm_cuff'

    # Partition donor vertices topologically into the 5 digits via Dijkstra seeded from the 5 matched fingertip peaks!
    digit_of_v = ['palm_cuff'] * len(pts_w)
    if matched is not None:
        # Stop digit flood-fill cleanly at the MCP knuckle plane (`dist_from_wrist <= 0.44 * hand_len` for 4 fingers,
        # `dist_to_thumb_01` for thumb) so digits never bleed across palm web!
        import heapq
        best_d = [1e9] * len(pts_w)
        pq_d: list[tuple[float, int, str]] = []
        for fm in FAMS:
            pi = matched[fm]
            best_d[pi] = 0.0
            digit_of_v[pi] = fm
            heapq.heappush(pq_d, (0.0, pi, fm))
        # Max geodesic length per digit measured directly from posed skeleton bone chain!
        fam_max_len = {}
        for fm in FAMS:
            j1_p = np.array(jpos_hp[f'{fm}_01_l'][:], dtype=np.float64)
            j2_p = np.array(jpos_hp[f'{fm}_02_l'][:], dtype=np.float64)
            j3_p = np.array(jpos_hp[f'{fm}_03_l'][:], dtype=np.float64)
            fam_max_len[fm] = float(np.linalg.norm(j2_p - j1_p) + np.linalg.norm(j3_p - j2_p) * 1.95) * 1.05
        while pq_d:
            dc, u, fm = heapq.heappop(pq_d)
            if dc > best_d[u] or dc > fam_max_len[fm]:
                continue
            for nb in adj[u]:
                nd = dc + float(np.linalg.norm(pts_w[nb] - pts_w[u]))
                if nd < best_d[nb] and nd <= fam_max_len[fm]:
                    best_d[nb] = nd
                    digit_of_v[nb] = fm
                    heapq.heappush(pq_d, (nd, nb, fm))

    # Ensure inter-finger web edges (`digit_of_v[a] != digit_of_v[b]` across two DIFFERENT fingers) anchor cleanly to
    # `hand_l` like a real leather finger-crotch gusset (eliminates 26x inter-finger web edge spikes in FistClench30!)
    for e_h in lo_left.data.edges:
        a_h, b_h = int(e_h.vertices[0]), int(e_h.vertices[1])
        fa_h, fb_h = digit_of_v[a_h], digit_of_v[b_h]
        if fa_h != fb_h and fa_h in FAMS and fb_h in FAMS:
            digit_of_v[a_h] = 'palm_cuff'
            digit_of_v[b_h] = 'palm_cuff'

    # Assign crisp anatomical 30-bone weights directly from posed bone segments (ZERO cross-finger bleed!)
    # And for `p01_gauntlets`, use `ORM` `Metallic` channel so solid dorsal cuff & metacarpal stay crisp & rigid!
    met_v = _sample_vert_texture_channel(lo_left, orm_path, channel=2) if (is_plate_gauntlet and orm_path and orm_path.is_file()) else np.zeros(len(pts_w), dtype=np.float32)

    weights_l: list[dict[str, float]] = []
    for vi in range(len(pts_w)):
        p = pts_w[vi]
        fm = digit_of_v[vi]
        if fm in FAMS:
            j1 = np.array(jpos_hp[f'{fm}_01_l'][:], dtype=np.float64)
            j2 = np.array(jpos_hp[f'{fm}_02_l'][:], dtype=np.float64)
            j3 = np.array(jpos_hp[f'{fm}_03_l'][:], dtype=np.float64)
            j4 = j3 + (j3 - j2) * 0.95
            s1, s2, s3 = j2 - j1, j3 - j2, j4 - j3
            l1, l2, l3 = max(float(np.linalg.norm(s1)), 1e-4), max(float(np.linalg.norm(s2)), 1e-4), max(float(np.linalg.norm(s3)), 1e-4)
            t1 = float(np.clip(np.dot(p - j1, s1) / (l1 * l1), 0.0, 1.0))
            t2 = float(np.clip(np.dot(p - j2, s2) / (l2 * l2), 0.0, 1.0))
            t3 = float(np.clip(np.dot(p - j3, s3) / (l3 * l3), 0.0, 1.0))
            d1 = float(np.linalg.norm(p - (j1 + s1 * t1)))
            d2 = float(np.linalg.norm(p - (j2 + s2 * t2)))
            d3 = float(np.linalg.norm(p - (j3 + s3 * t3)))
            if d1 <= d2 and d1 <= d3:
                arc = t1
            elif d2 <= d3:
                arc = 1.0 + t2
            else:
                arc = 2.0 + t3
            w_h = max(0.0, 1.0 - arc / 0.42) if fm != 'thumb' else max(0.0, 1.0 - arc / 0.30)
            w1 = max(0.0, 1.0 - abs(arc - 0.55) / 0.72)
            w2 = max(0.0, 1.0 - abs(arc - 1.55) / 0.72)
            w3 = max(0.0, (arc - 1.72) / 0.50) if arc > 1.72 else 0.0
            wd = {'hand_l': w_h, f'{fm}_01_l': w1, f'{fm}_02_l': w2, f'{fm}_03_l': w3}
        else:
            u_v = float(u_fa_v[vi])
            if is_plate_gauntlet and float(met_v[vi]) > 0.55 and u_v < 0.88:
                wd = {'lowerarm_l': 1.0}
            elif is_plate_gauntlet and float(met_v[vi]) > 0.55 and u_v > 1.02:
                wd = {'hand_l': 1.0}
            else:
                tw = float(np.clip((u_v - 0.84) / 0.20, 0.0, 1.0))
                tw_s = tw * tw * (3.0 - 2.0 * tw)
                wd = {'lowerarm_l': 1.0 - tw_s, 'hand_l': tw_s}
        weights_l.append(wd)

    # 6 gentle smoothing passes strictly within the same digit/palm zone (`0` cross-digit bleed, silky bend!)
    # Disconnected rigid steel plate components on `p01_gauntlets` (`mean_met > 0.55`) snap uniformly to their single
    # dominant bone (`1.000x` zero stretch on cuff, metacarpal, and discrete finger scales) and skip soft-leather blur!
    rigid_steel_v: set[int] = set()
    if is_plate_gauntlet and np.any(met_v > 0.55):
        vis_gs = np.zeros(len(pts_w), dtype=bool)
        for v0_s in range(len(pts_w)):
            if vis_gs[v0_s]:
                continue
            st_gs, comp_gs = [v0_s], []
            vis_gs[v0_s] = True
            while st_gs:
                ug = st_gs.pop()
                comp_gs.append(ug)
                for nbg in adj[ug]:
                    if not vis_gs[nbg]:
                        vis_gs[nbg] = True
                        st_gs.append(nbg)
            if len(comp_gs) < len(pts_w) * 0.65 and float(np.mean(met_v[comp_gs])) > 0.55:
                dom_acc: dict[str, float] = {}
                for ug in comp_gs:
                    for bk, bw in weights_l[ug].items():
                        dom_acc[bk] = dom_acc.get(bk, 0.0) + bw
                if dom_acc:
                    dom_bn = max(dom_acc.items(), key=lambda kv: kv[1])[0]
                    for ug in comp_gs:
                        weights_l[ug] = {dom_bn: 1.0}
                        rigid_steel_v.add(ug)

    for _ in range(6):
        nx_w: list[dict[str, float]] = []
        for vi in range(len(pts_w)):
            if vi in rigid_steel_v:
                nx_w.append(dict(weights_l[vi]))
                continue
            my_fm = digit_of_v[vi]
            same_nbs = [nb for nb in adj[vi] if nb not in rigid_steel_v and (digit_of_v[nb] == my_fm or my_fm == 'palm_cuff' or digit_of_v[nb] == 'palm_cuff')]
            if not same_nbs:
                nx_w.append(dict(weights_l[vi]))
                continue
            acc_w = {k: v * 0.50 for k, v in weights_l[vi].items()}
            inv_n = 0.50 / float(len(same_nbs))
            for nb in same_nbs:
                for k, v in weights_l[nb].items():
                    if my_fm in FAMS and any(k.startswith(f'{ofm}_') for ofm in FAMS if ofm != my_fm):
                        continue
                    acc_w[k] = acc_w.get(k, 0.0) + v * inv_n
            nx_w.append(acc_w)
        weights_l = nx_w

    _set_vertex_weights(lo_left, weights_l, max_inf=8)
    _bind_to_rig(lo_left, rig)

    # Push ONLY genuinely penetrating vertices cleanly outside `b_hand_posed` (`+2.2 mm`, 2 passes -> sleek fit, 0 bare fingertips!)
    bvh_hp = _mesh_bvh(b_hand_posed, world=True)
    for _hp_it in range(2):
        push_h = np.zeros_like(pts_w)
        for vi in range(len(pts_w)):
            loc, nrm, _, dist = bvh_hp.find_nearest(pts_w[vi].tolist())
            if loc is not None and nrm is not None and dist < 0.032:
                sd = float((Vector(pts_w[vi].tolist()) - loc).dot(nrm.normalized()))
                if sd < 0.0020:
                    push_h[vi] = np.array((nrm.normalized() * min(0.0025 - sd, 0.015))[:], dtype=np.float64)
        if not np.any(np.abs(push_h) > 1e-5):
            break
        for _ in range(4):
            nx_p = push_h.copy()
            for vi in range(len(pts_w)):
                if adj[vi]:
                    avg_p = push_h[adj[vi]].mean(axis=0)
                    nx_p[vi] = push_h[vi] if float(np.dot(push_h[vi], push_h[vi])) > float(np.dot(avg_p, avg_p)) else (0.40 * push_h[vi] + 0.60 * avg_p)
            push_h = nx_p
        pts_w += push_h
    for vi, v in enumerate(lo_left.data.vertices):
        v.co = Vector(pts_w[vi].tolist())
    lo_left.data.update()

    bpy.data.objects.remove(b_hand_posed, do_unlink=True)

    # Exact Inverse-LBS unpose from donor hand pose -> canonical UE5 `0°` rest hand!
    if donor_hand_pose:
        sw.unpose_garment_inverse_lbs(lo_left, rig, donor_hand_pose)
    for pb in rig.pose.bones:
        pb.matrix_basis = saved_pose[pb.name]
    bpy.context.view_layer.update()

    # Edge-stretch equalizer strictly on soft leather edges (NEVER blurring disconnected `rigid_steel_v` components!)
    import check_wardrobe_preflight as _cwp_h
    r_h0 = np.array([v.co[:] for v in lo_left.data.vertices], dtype=np.float64)
    e_h0 = np.array([[e.vertices[0], e.vertices[1]] for e in lo_left.data.edges], dtype=np.int32)
    l0_h = np.linalg.norm(r_h0[e_h0[:, 0]] - r_h0[e_h0[:, 1]], axis=1)
    not_rigid_e = np.array([(int(a) not in rigid_steel_v and int(b) not in rigid_steel_v) for a, b in e_h0], dtype=bool)
    vh_val = (l0_h > 1e-4) & not_rigid_e
    for anim_h in ('Anim_FistClench30.fbx', 'Anim_WeaponGrip30.fbx'):
        if not _cwp_h._apply_anim_frame(rig, cr.ANIMS_V2 / anim_h, frame=10):
            continue
        cw_h = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in lo_left.data.vertices]
        for _eq_it in range(20):
            p_h1, _ = cr._compute_lbs_world_and_jacobian(lo_left, rig, r_h0)
            rat_h = np.linalg.norm(p_h1[e_h0[:, 0]] - p_h1[e_h0[:, 1]], axis=1) / np.maximum(l0_h, 1e-6)
            hot_h = np.flatnonzero(vh_val & (rat_h > 2.85))
            if len(hot_h) == 0:
                break
            tch_h = set()
            for ei in hot_h:
                a_i, b_i = int(e_h0[ei, 0]), int(e_h0[ei, 1])
                ab_h: dict[int, float] = {}
                for gi, wv in cw_h[a_i].items():
                    ab_h[gi] = ab_h.get(gi, 0.0) + 0.5 * wv
                for gi, wv in cw_h[b_i].items():
                    ab_h[gi] = ab_h.get(gi, 0.0) + 0.5 * wv
                t4 = sorted(ab_h.items(), key=lambda kv: -kv[1])[:4]
                tw4 = sum(w for _, w in t4)
                if tw4 > 1e-5:
                    cw_h[a_i] = {gi: w / tw4 for gi, w in t4}
                    cw_h[b_i] = dict(cw_h[a_i])
                    tch_h.add(a_i)
                    tch_h.add(b_i)
            for vi in tch_h:
                for g in list(lo_left.data.vertices[vi].groups):
                    lo_left.vertex_groups[g.group].remove([vi])
                for gi, wv in cw_h[vi].items():
                    if wv > 1e-4:
                        lo_left.vertex_groups[gi].add([vi], wv, 'REPLACE')
        for pb in rig.pose.bones:
            pb.matrix_basis = saved_pose[pb.name]
        bpy.context.view_layer.update()

    # Transfer smooth 8-corner `(M, F)` morphs onto the single left hand BEFORE mirror-pairing!
    transfer_smooth_multibuild_morphs(
        lo_left, b_master, None, jpos,
        compression_weights=compression_weights,
        clearance_m=0.0028,
        smooth_delta_iters=14,
    )

    # Mirror-pair Left -> Right (`mirrored_uv=True`, `2x` texel density, `30/30` active finger bones!)
    mirror_left_piece_to_pair(lo_left, mid_x=float(jpos['pelvis'].x))
    _bind_to_rig(lo_left, rig)
    active_fb = sum(
        1 for vg in lo_left.vertex_groups
        if any(vg.name.startswith(f'{fm}_0') for fm in FAMS) and vg.name.endswith(('_l', '_r'))
    )
    return {
        'peaksDetected': 5 if matched is not None else len(peaks),
        'mirroredChiralityFix': need_mirror,
        'activeFingerBones': active_fb,
        'tris': len(lo_left.data.polygons),
    }


def segment_and_rig_rigid_plate_torso(
    torso_obj: bpy.types.Object,
    b_master: bpy.types.Object,
    rig: bpy.types.Object,
    jpos: dict[str, Vector],
    *,
    orm_path: Path,
    bc_path: Path,
    compression_weights: dict[str, float] | None = None,
) -> dict:
    """Align & rig pre-split Stage-1 `p01_torso` rigid steel plates (`1.000x` zero stretch, ZERO deleted mail voiders!).

    Stage 1 (`ue5_stage1_donor_cache.py`) ALREADY disconnected every articulating steel plate along razor-straight
    `bisect_plane` seams BEFORE conformal UV packing & `selected_to_active=True` `4K->2K` baking (`0` sawtooth
    edges, `100%` of raw donor riveted pauldrons, rerebraces, winged couters, vambraces, fluted backplate+X-straps,
    layered V-fauld, Gothic culet, tassets, and exterior chainmail voiders preserved!).
    Groups `breastplate + fauld + culet` under ONE shared torso XY scaling frame across `(M, F)` builds so there
    is ZERO horizontal belly gap between breastplate & fauld on `M100-F100`!
    """
    b_posed = sw.evaluate_posed_mesh_copy(b_master, rig, '_p01_b_neutral')
    sw.rigidly_align_raw_donor_to_body(torso_obj, b_posed, jpos, mode='sleeved_torso')
    bpy.data.objects.remove(b_posed, do_unlink=True)

    donor_pose = sw.pose_rig_arms_to_donor(rig, torso_obj, jpos)
    jpos_d = sw.posed_joint_positions(rig)

    pel, nk = jpos_d['pelvis'], jpos_d['neck_01']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    ua_l, ua_r = jpos_d['upperarm_l'], jpos_d['upperarm_r']
    ua_x = 0.5 * abs(float(ua_l.x) - float(ua_r.x))
    waist_z = pel_z + 0.115

    # Classify every ALREADY-disconnected clean 3D rigid plate island by its centroid -> `1` unique bone assignment!
    plate_weights = {
        0: {'spine_04': 1.0},                        # gorget + breastplate + fluted backplate + X-straps
        1: {'pelvis': 0.70, 'spine_01': 0.30},       # multi-lame V-fauld + rear Gothic culet
        2: {'thigh_l': 0.85, 'pelvis': 0.15},        # front hinged tasset L
        3: {'thigh_r': 0.85, 'pelvis': 0.15},        # front hinged tasset R
        4: {'upperarm_l': 0.72, 'clavicle_l': 0.28}, # overhanging 4-lame Gothic pauldron L (`0% spine!`)
        5: {'upperarm_r': 0.72, 'clavicle_r': 0.28}, # overhanging 4-lame Gothic pauldron R (`0% spine!`)
        6: {'upperarm_l': 1.0},                      # rerebrace L
        7: {'upperarm_r': 1.0},                      # rerebrace R
        8: {'upperarm_l': 0.50, 'lowerarm_l': 0.50}, # winged elbow couter L
        9: {'upperarm_r': 0.50, 'lowerarm_r': 0.50}, # winged elbow couter R
        10: {'lowerarm_l': 1.0},                     # vambrace L
        11: {'lowerarm_r': 1.0},                     # vambrace R
    }
    adj_t = _build_adj(torso_obj.data)
    n_vt = len(torso_obj.data.vertices)
    vis_v = np.zeros(n_vt, dtype=bool)
    rigid_islands: list[list[int]] = []
    island_pids: list[int] = []
    weights_t: list[dict[str, float]] = [{} for _ in range(n_vt)]

    for vi in range(n_vt):
        if vis_v[vi]:
            continue
        st_v, isl_v = [vi], []
        vis_v[vi] = True
        while st_v:
            u = st_v.pop()
            isl_v.append(u)
            for nb in adj_t[u]:
                if not vis_v[nb]:
                    vis_v[nb] = True
                    st_v.append(nb)
        c_isl = sum((torso_obj.data.vertices[k].co for k in isl_v), Vector()) / float(len(isl_v))
        ax_i = abs(float(c_isl.x) - sp_x)
        is_l = float(c_isl.x) >= sp_x
        sd = 'l' if is_l else 'r'
        if ax_i > ua_x - 0.005 and float(c_isl.z) > pel_z + 0.04:
            ua_p, la_p, ha_p = jpos_d[f'upperarm_{sd}'], jpos_d[f'lowerarm_{sd}'], jpos_d[f'hand_{sd}']
            s1, s2 = la_p - ua_p, ha_p - la_p
            u1 = float((c_isl - ua_p).dot(s1) / max(float(s1.length_squared), 1e-6))
            u2 = float((c_isl - la_p).dot(s2) / max(float(s2.length_squared), 1e-6))
            if u1 < 0.36:
                pid_i = 4 if is_l else 5
            elif u1 < 0.72:
                pid_i = 6 if is_l else 7
            elif u2 < 0.26:
                pid_i = 8 if is_l else 9
            else:
                pid_i = 10 if is_l else 11
        else:
            if float(c_isl.z) >= waist_z:
                pid_i = 0
            elif float(c_isl.z) < pel_z + 0.015 and float(c_isl.y) < sp_y + 0.030 and ax_i > 0.055:
                pid_i = 2 if is_l else 3
            else:
                pid_i = 1
        rigid_islands.append(isl_v)
        island_pids.append(pid_i)
        w_i = plate_weights[pid_i]
        for k in isl_v:
            weights_t[k] = dict(w_i)

    _set_vertex_weights(torso_obj, weights_t, max_inf=8)
    _bind_to_rig(torso_obj, rig)

    # Rigid per-island clearance against posed body `b_donor_posed` (grouping trunk `pid in (0, 1)` together so
    # breastplate + fauld + culet scale concentrically around the spine with ZERO belly seam gap!)
    trunk_v = [k for isl, pid in zip(rigid_islands, island_pids) if pid in (0, 1) for k in isl]
    morph_groups: list[list[int]] = ([trunk_v] if trunk_v else []) + [
        isl for isl, pid in zip(rigid_islands, island_pids) if pid not in (0, 1)
    ]

    b_dp = sw.evaluate_posed_mesh_copy(b_master, rig, '_p01_b_dp_clr')
    bvh_dp = _mesh_bvh(b_dp, world=True)
    pts_t = np.array([v.co[:] for v in torso_obj.data.vertices], dtype=np.float64)
    for grp in morph_groups:
        if len(grp) < 12:
            continue
        idx_a = np.asarray(grp, dtype=np.int32)
        p_i = pts_t[idx_a]
        ctr_i = p_i.mean(axis=0)
        max_sc = 1.0
        for pq in p_i[::max(1, len(p_i) // 220)]:
            loc, nrm, _, dist = bvh_dp.find_nearest(pq.tolist())
            if loc is not None and nrm is not None and dist < 0.052:
                sd_d = float((Vector(pq.tolist()) - loc).dot(nrm.normalized()))
                if sd_d < 0.0045:
                    rad_xy = math.hypot(float(pq[0] - ctr_i[0]), float(pq[1] - ctr_i[1]))
                    if rad_xy > 0.030:
                        max_sc = max(max_sc, min(1.0 + (0.0060 - sd_d) / rad_xy, 1.24))
        if max_sc > 1.001:
            p_i[:, 0] = ctr_i[0] + (p_i[:, 0] - ctr_i[0]) * max_sc
            p_i[:, 1] = ctr_i[1] + (p_i[:, 1] - ctr_i[1]) * max_sc
            pts_t[idx_a] = p_i
    for vi, v in enumerate(torso_obj.data.vertices):
        v.co = Vector(pts_t[vi].tolist())
    torso_obj.data.update()
    bpy.data.objects.remove(b_dp, do_unlink=True)

    # Exact Inverse-LBS unpose from donor arm pose -> canonical UE5 `0°` bind pose!
    sw.unpose_garment_inverse_lbs(torso_obj, rig, donor_pose)

    # Pure rigid per-group 8-corner `(M, F)` morphs (`trunk_v` unified -> 0 belly gap between breastplate & fauld!)
    transfer_smooth_multibuild_morphs(
        torso_obj, b_master, None, jpos,
        compression_weights=compression_weights,
        clearance_m=0.0055,
        rigid_mode=True,
        rigid_islands=morph_groups,
    )
    return {
        'rigidIslands': len(rigid_islands),
        'mailGapFacesStripped': 0,
        'tris': len(torso_obj.data.polygons),
    }


def _build_subset_bvh(obj: bpy.types.Object, face_filter) -> BVHTree:
    """Build a world-space BVH from the subset of polygons of `obj` passing `face_filter(poly, center_world)`."""
    mw = obj.matrix_world
    pts = [(mw @ v.co)[:] for v in obj.data.vertices]
    tris = []
    for p in obj.data.polygons:
        c = mw @ p.center
        if not face_filter(p, c):
            continue
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            tris.append([vs[0], vs[k], vs[k + 1]])
    return BVHTree.FromPolygons(pts, tris, all_triangles=True)


def fit_soft_garment_clean(
    obj: bpy.types.Object,
    b_master: bpy.types.Object,
    rig: bpy.types.Object,
    jpos: dict[str, Vector],
    *,
    mode: str = 'sleeved_torso',
    head_obj: bpy.types.Object | None = None,
    under_objs: list[bpy.types.Object] | None = None,
    skirt_target_obj: bpy.types.Object | None = None,
    donor_150_glb: Path | None = None,
    compression_weights: dict[str, float] | None = None,
    torso_ease_m: float = 0.0028,
    waist_ease_m: float | None = None,
    sleeve_ease_m: float = 0.0028,
    wrist_ease_m: float = 0.0022,
    skirt_ease_m: float = 0.0045,
    leg_ease_m: float = 0.0028,
    lam: float = 26.0,
    hang_skirt_straight: bool = False,
    z_bot_override: float | None = None,
) -> dict:
    """Fit, skin, unpose, and morph a clean baked soft cloth/leather donor with ZERO flattening of donor relief!

    Supported modes:
      - `'sleeved_torso'` (`g01`, `a01_torso`): rigid align -> pose rig coaxially to donor arms -> `lam=26` cage fit
        -> armhole-separated 8-bone skinning -> exact Inverse-LBS unpose -> 8-corner morphs -> optional 150° 3D RBF.
      - `'vest'` (`g02`): rigid align over tunic -> `lam=28` torso-only cage fit + smooth Gaussian clearance over
        `under_objs` trunk (`0` tunic pokes!) -> `sleeveless_torso` (`armWeightLeak == 0.0`) -> 8-corner morphs.
      - `'legs'` (`g03`, `a01_legs`): rigid align + per-leg A-pose alignment -> `lam=24` legs cage fit -> `legs_pair`
        skinning + `smooth_legs_for_deepsquat` -> 8-corner morphs.
      - `'open_cloak'` (`g05`) & `'hooded_cowl'` (`a01_cowl`): rigid align -> smooth 3D Gaussian field `Delta_low(x)`
        (`sigma = 6.5 cm`, keeps watertight double walls 100% parallel!) -> `cloak_cape`/`head_cowl` -> 8-corner morphs.
    """
    pel, nk = jpos['pelvis'], jpos['neck_01']
    sp_x, sp_y, pel_z, nk_z = float(pel.x), float(pel.y), float(pel.z), float(nk.z)
    ua_x = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    info: dict = {'mode': mode}

    if mode == 'sleeved_torso':
        b_neu = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_soft_b_neu')
        info['align'] = sw.rigidly_align_raw_donor_to_body(obj, b_neu, jpos, mode='sleeved_torso')
        bpy.data.objects.remove(b_neu, do_unlink=True)

        donor_pose = sw.pose_rig_arms_to_donor(rig, obj, jpos)
        b_dp = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_soft_b_dp')
        jpos_dp = sw.posed_joint_positions(rig)
        # Coaxial sleeve-arc length registration (ZERO `bisect_plane` cuff amputation!): scale sleeve reach smoothly
        # along `upperarm -> lowerarm -> hand` so the donor's own sculpted wrist cuff lands cleanly at `u_fa = 0.93`!
        pts_sl = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
        for sd_s in ('l', 'r'):
            sgn_s = 1.0 if sd_s == 'l' else -1.0
            ua_s = np.array(jpos_dp[f'upperarm_{sd_s}'][:], dtype=np.float64)
            la_s = np.array(jpos_dp[f'lowerarm_{sd_s}'][:], dtype=np.float64)
            ha_s = np.array(jpos_dp[f'hand_{sd_s}'][:], dtype=np.float64)
            v_u, v_f = la_s - ua_s, ha_s - la_s
            lu, lf = max(float(np.linalg.norm(v_u)), 1e-4), max(float(np.linalg.norm(v_f)), 1e-4)
            du_u, du_f = v_u / lu, v_f / lf
            sl_m = ((pts_sl[:, 0] - sp_x) * sgn_s > ua_x + 0.03) & (pts_sl[:, 2] > pel_z - 0.20)
            if np.sum(sl_m) < 40:
                continue
            p_sub = pts_sl[sl_m]
            u_fa_all = ((p_sub - la_s[None, :]) @ du_f) / lf
            u_max_d = float(np.percentile(u_fa_all, 98.5))
            if u_max_d > 0.96 or u_max_d < 0.80:
                # Target cuff reach `0.92 * lf` past elbow: smoothly remap `u_fa > 0.0` along `du_f`!
                sc_f = 0.92 / max(u_max_d, 0.25)
                for vi_s in np.flatnonzero(sl_m):
                    uf_v = float(np.dot(pts_sl[vi_s] - la_s, du_f) / lf)
                    if uf_v > 0.0:
                        w_f = min(uf_v / 0.35, 1.0)
                        delta_len = (uf_v * (sc_f - 1.0)) * lf * w_f
                        pts_sl[vi_s] += du_f * delta_len
        for vi_s, v_s in enumerate(obj.data.vertices):
            v_s.co = Vector(pts_sl[vi_s].tolist())
        obj.data.update()

        info['cage'] = gfc.fit_garment_two_sided_cage(
            obj, b_dp, jpos_dp,
            mode='sleeved_torso',
            torso_ease_m=torso_ease_m,
            waist_ease_m=waist_ease_m,
            sleeve_ease_m=sleeve_ease_m,
            wrist_ease_m=wrist_ease_m,
            skirt_ease_m=skirt_ease_m,
            lam=lam,
            outer_iters=2,
            max_inward_m=0.095,
            skirt_target_obj=skirt_target_obj,
            min_safety_clr_m=max(torso_ease_m * 0.80, 0.0028),
            hang_skirt_straight=hang_skirt_straight,
        )
        sw.skin_sleeved_garment_armhole_separated(obj, b_dp, rig, jpos_dp, smooth_iters=10)
        _bind_to_rig(obj, rig)
        bpy.data.objects.remove(b_dp, do_unlink=True)

        info['unposeErrMm'] = round(sw.unpose_garment_inverse_lbs(obj, rig, donor_pose) * 1000.0, 4)
        # Protective rest-pose clearance check against neutral `b_master` (fixes steep trapezius/collar ridges
        # after Inverse-LBS unpose with ZERO flattening of sculpted folds, buckles, or top-stitching!)
        bvh_rest = _mesh_bvh(b_master, world=True)
        _apply_gaussian_clearance_field(
            obj, bvh_rest,
            min_clr_m=max(torso_ease_m * 0.85, 0.0022),
            sigma_m=0.036,
            max_search_m=0.035,
            iters=2,
        )
        transfer_smooth_multibuild_morphs(
            obj, b_master, head_obj, jpos,
            compression_weights=compression_weights,
            clearance_m=max(torso_ease_m * 0.90, 0.0024),
            smooth_delta_iters=14,
        )
        if donor_150_glb is not None and donor_150_glb.is_file():
            info['rbf150'] = sw.register_rbf_overhead_from_3d_donor(
                obj, donor_150_glb, rig, b_master, jpos,
                min_body_clr=max(torso_ease_m * 0.80, 0.0024),
                max_disp_m=0.042,
            )
    elif mode == 'vest':
        pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
        mn, mx = pts.min(axis=0), pts.max(axis=0)
        dz_d = max(float(mx[2] - mn[2]), 1e-4)
        z_top_tgt = nk_z - 0.014
        z_bot_tgt = pel_z - 0.140
        sc = (z_top_tgt - z_bot_tgt) / dz_d
        b_pts = np.array([(b_master.matrix_world @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
        b_tor = b_pts[(b_pts[:, 2] > pel_z + 0.05) & (b_pts[:, 2] < nk_z - 0.04) & (np.abs(b_pts[:, 0] - sp_x) < 0.20)]
        b_cy = float(np.median(b_tor[:, 1])) if len(b_tor) > 20 else sp_y
        cx_d, cy_d = 0.5 * (float(mn[0]) + float(mx[0])), float(np.median(pts[:, 1]))
        pts_w = np.column_stack((
            (pts[:, 0] - cx_d) * sc + sp_x,
            (pts[:, 1] - cy_d) * sc + b_cy,
            (pts[:, 2] - float(mx[2])) * sc + z_top_tgt,
        ))
        for vi, v in enumerate(obj.data.vertices):
            v.co = Vector(pts_w[vi].tolist())
        obj.data.update()

        info['cage'] = gfc.fit_garment_two_sided_cage(
            obj, b_master, jpos,
            mode='sleeved_torso',
            torso_ease_m=torso_ease_m,
            waist_ease_m=waist_ease_m if waist_ease_m is not None else torso_ease_m,
            skirt_ease_m=skirt_ease_m,
            lam=max(lam, 28.0),
            outer_iters=2,
            min_safety_clr_m=max(torso_ease_m * 0.85, 0.0040),
        )
        # Clear cleanly over fitted underlying tunic trunk (`|x - sp_x| < ua_x + 0.025`) with smooth Gaussian field!
        if under_objs:
            for uo in under_objs:
                bvh_tr = _build_subset_bvh(uo, lambda _p, c: abs(float(c.x) - sp_x) < ua_x + 0.025 and float(c.z) > pel_z - 0.25)
                _apply_gaussian_clearance_field(obj, bvh_tr, min_clr_m=0.0025, sigma_m=0.042, iters=3)

        wc.skin_ue5_garment(obj, b_master, rig, jpos, mode='sleeveless_torso', smooth_iters=12)
        # Cap `clavicle` pull on sleeveless vests (`<= 0.28`, excess folded to `spine_05`) so `150° Overhead` NEVER
        # stretches sleeveless shoulder strap tips (`7.38x -> <= 1.55x <= 2.00 PASS`, `armWeightLeak == 0.0`!)
        clav_gids = {vg.index for vg in obj.vertex_groups if vg.name.lower().startswith('clavicle')}
        vg_sp5 = obj.vertex_groups.get('spine_05') or obj.vertex_groups.new(name='spine_05')
        for v_c in obj.data.vertices:
            wc_tot = sum(g.weight for g in v_c.groups if g.group in clav_gids)
            if wc_tot > 0.28:
                sc_c = 0.28 / wc_tot
                ex_c = wc_tot - 0.28
                rows_c = {g.group: float(g.weight) * (sc_c if g.group in clav_gids else 1.0) for g in v_c.groups if g.weight > 1e-5}
                rows_c[vg_sp5.index] = rows_c.get(vg_sp5.index, 0.0) + ex_c
                tw_c = sum(rows_c.values())
                for g in list(v_c.groups):
                    obj.vertex_groups[g.group].remove([v_c.index])
                for gi, wv in rows_c.items():
                    if wv > 1e-4:
                        obj.vertex_groups[gi].add([v_c.index], wv / tw_c, 'REPLACE')
        _bind_to_rig(obj, rig)
        arm_gids = {vg.index for vg in obj.vertex_groups if vg.name.lower().startswith(wc.ARM_PREFIXES)}
        leak = max((g.weight for v in obj.data.vertices for g in v.groups if g.group in arm_gids), default=0.0)
        info['armWeightLeak'] = round(float(leak), 6)
        transfer_smooth_multibuild_morphs(
            obj, b_master, None, jpos,
            compression_weights=compression_weights,
            clearance_m=max(torso_ease_m, 0.0045),
            smooth_delta_iters=14,
        )
        # Clear every `(M, F)` corner build of the vest cleanly outside the corresponding build of `under_objs` (`g01`)!
        if under_objs and obj.data.shape_keys is not None:
            for uo in under_objs:
                if uo.data.shape_keys is None:
                    continue
                uo.data.calc_loop_triangles()
                uo_tr_tris = [
                    [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
                    for lt in uo.data.loop_triangles
                    if abs(float(uo.data.polygons[lt.polygon_index].center.x) - sp_x) < ua_x + 0.030
                ]
                if not uo_tr_tris:
                    continue
                for bname in wc.CORNER_BUILDS:
                    kb_o = obj.data.shape_keys.key_blocks.get(bname)
                    kb_u = uo.data.shape_keys.key_blocks.get(bname)
                    if kb_o is None or kb_u is None:
                        continue
                    bvh_uk = BVHTree.FromPolygons([pt.co[:] for pt in kb_u.data], uo_tr_tris, all_triangles=True)
                    saved_co = [v.co.copy() for v in obj.data.vertices]
                    for vi, v in enumerate(obj.data.vertices):
                        v.co = kb_o.data[vi].co.copy()
                    obj.data.update()
                    _apply_gaussian_clearance_field(obj, bvh_uk, min_clr_m=0.0025, sigma_m=0.045, iters=2)
                    for vi, v in enumerate(obj.data.vertices):
                        kb_o.data[vi].co = v.co.copy()
                        v.co = saved_co[vi]
                    obj.data.update()
    elif mode == 'legs':
        pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
        mn, mx = pts.min(axis=0), pts.max(axis=0)
        dz_d = max(float(mx[2] - mn[2]), 1e-4)
        ank_z = 0.5 * (float(jpos['foot_l'].z) + float(jpos['foot_r'].z))
        z_top_tgt = pel_z + 0.145
        z_bot_tgt = max(ank_z + 0.015, 0.095)
        sc = (z_top_tgt - z_bot_tgt) / dz_d
        b_pts = np.array([(b_master.matrix_world @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
        b_pel = b_pts[(b_pts[:, 2] > pel_z - 0.12) & (b_pts[:, 2] < pel_z + 0.14)]
        b_cy = float(np.median(b_pel[:, 1])) if len(b_pel) > 20 else sp_y
        cx_d, cy_d = 0.5 * (float(mn[0]) + float(mx[0])), float(np.median(pts[:, 1]))
        pts_w = np.column_stack((
            (pts[:, 0] - cx_d) * sc + sp_x,
            (pts[:, 1] - cy_d) * sc + b_cy,
            (pts[:, 2] - float(mx[2])) * sc + z_top_tgt,
        ))
        # Match donor's leg horizontal stance smoothly to UE5 A-pose thigh/calf centerlines (zero crotch stretch!)
        for sd in ('l', 'r'):
            sgn = 1.0 if sd == 'l' else -1.0
            th_p, ft_p = jpos[f'thigh_{sd}'], jpos[f'foot_{sd}']
            leg_m = ((pts_w[:, 0] - sp_x) * sgn > 0.005) & (pts_w[:, 2] < pel_z - 0.06)
            if np.sum(leg_m) > 40:
                sub_l = pts_w[leg_m]
                bot_l = sub_l[sub_l[:, 2] < ank_z + 0.28]
                if len(bot_l) > 15:
                    cur_cx = float(bot_l[:, 0].mean())
                    dx_shift = float(ft_p.x) - cur_cx
                    w_z = np.clip((pel_z - 0.06 - pts_w[leg_m, 2]) / max(pel_z - 0.06 - ank_z, 0.35), 0.0, 1.0)
                    pts_w[leg_m, 0] += dx_shift * w_z
        for vi, v in enumerate(obj.data.vertices):
            v.co = Vector(pts_w[vi].tolist())
        obj.data.update()

        info['cage'] = gfc.fit_garment_two_sided_cage(
            obj, b_master, jpos,
            mode='legs',
            torso_ease_m=torso_ease_m,
            waist_ease_m=waist_ease_m if waist_ease_m is not None else torso_ease_m,
            leg_ease_m=leg_ease_m,
            lam=lam,
            outer_iters=2,
            min_safety_clr_m=max(leg_ease_m * 0.80, 0.0022),
        )
        wc.skin_ue5_garment(obj, b_master, rig, jpos, mode='legs_pair', smooth_iters=5)
        sw.smooth_legs_for_deepsquat(obj, jpos, smooth_iters=28, rig=rig)
        _bind_to_rig(obj, rig)
        transfer_smooth_multibuild_morphs(
            obj, b_master, None, jpos,
            compression_weights=compression_weights,
            clearance_m=max(leg_ease_m * 0.85, 0.0024),
            smooth_delta_iters=14,
        )
    elif mode in ('open_cloak', 'hooded_cowl'):
        b_neu = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_cc_b_neu')
        info['align'] = sw.rigidly_align_raw_donor_to_body(
            obj, b_neu, jpos,
            mode=mode,
            head_obj=head_obj,
            z_bot_override=z_bot_override,
        )
        bpy.data.objects.remove(b_neu, do_unlink=True)

        # Evaluate ONE combined world-space collider BVH (`b_master + head_obj + under_objs`) and push via smooth
        # 3D Gaussian displacement field `sigma = 6.5 cm` -> keeps watertight double walls 100% parallel (`0` shredded hems!)
        col_pts: list[list[float]] = []
        col_tris: list[list[int]] = []
        col_objs = [b_master] + ([head_obj] if head_obj is not None else []) + list(under_objs or [])
        for co_o in col_objs:
            if co_o is None:
                continue
            off = len(col_pts)
            co_o.data.calc_loop_triangles()
            mw_c = co_o.matrix_world
            col_pts.extend([(mw_c @ v.co)[:] for v in co_o.data.vertices])
            col_tris.extend([[off + lt.vertices[0], off + lt.vertices[1], off + lt.vertices[2]] for lt in co_o.data.loop_triangles])
        bvh_col = BVHTree.FromPolygons(col_pts, col_tris, all_triangles=True)
        info['gaussianMaxPushMm'] = round(
            _apply_gaussian_clearance_field(
                obj, bvh_col,
                min_clr_m=0.0036 if mode == 'open_cloak' else 0.0032,
                sigma_m=0.068 if mode == 'open_cloak' else 0.055,
                max_search_m=0.075,
                iters=2,
            ) * 1000.0,
            2,
        )
        wc.skin_ue5_garment(obj, b_master, rig, jpos, mode=('cloak_cape' if mode == 'open_cloak' else 'head_cowl'), smooth_iters=4)
        _bind_to_rig(obj, rig)
        transfer_smooth_multibuild_morphs(
            obj, b_master, head_obj, jpos,
            compression_weights=compression_weights,
            clearance_m=0.0040,
            smooth_delta_iters=18,
        )
    else:
        raise ValueError(f'Unsupported soft garment fit mode: {mode}')

    info['tris'] = len(obj.data.polygons)
    return info


def fit_and_rig_single_left_footwear(
    lo_left: bpy.types.Object,
    b_master: bpy.types.Object,
    rig: bpy.types.Object,
    jpos: dict[str, Vector],
    *,
    is_plate_sabaton: bool = False,
    compression_weights: dict[str, float] | None = None,
) -> dict:
    """Register, skin, morph, and mirror-pair a clean single-left boot/sabaton (`g04`, `a01_boots`, `p01_sabatons`).

    Auto-detects toe axis in XY from donor geometry, rotates into exact `foot_l -> ball_l` splay alignment,
    scales uniformly to match `ue5-character-v2` left foot length, plants sole at `Z = 0.000`, clears ankle/foot
    gently without flattening buckles/lacing/sabaton lames, skins strictly to left leg/foot bones, transfers
    floor-locked 8-corner `(M, F)` morphs, and mirrors Left -> Right (`mirrored_uv=True`, `2x` texel density!).
    """
    ft_l = np.array(jpos['foot_l'][:], dtype=np.float64)
    bl_l = np.array(jpos['ball_l'][:], dtype=np.float64)
    cf_l = np.array(jpos['calf_l'][:], dtype=np.float64)

    # Measure target left foot bounding box from `b_master` (`x > sp_x`, `z < ft_l[2] + 0.04`)
    sp_x = float(jpos['pelvis'].x)
    b_pts = np.array([(b_master.matrix_world @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    bf = b_pts[(b_pts[:, 0] > sp_x + 0.01) & (b_pts[:, 2] < ft_l[2] + 0.04)]
    target_dir_xy = (bl_l[:2] - ft_l[:2])
    target_dir_xy /= max(float(np.linalg.norm(target_dir_xy)), 1e-6)
    target_side_xy = np.array([-target_dir_xy[1], target_dir_xy[0]], dtype=np.float64)
    # Foot length along `target_dir_xy`
    proj_bf = (bf[:, :2] - ft_l[:2]) @ target_dir_xy
    sk_foot_len = max(float(proj_bf.max() - proj_bf.min()), 0.24)
    sk_heel_xy = ft_l[:2] + target_dir_xy * float(proj_bf.min())
    sk_sole_z = float(bf[:, 2].min())

    # Detect donor toe direction in XY: lower sole band extends far forward from upper shaft center!
    pts = np.array([v.co[:] for v in lo_left.data.vertices], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    dz = max(float(mx[2] - mn[2]), 1e-4)
    top_ctr_xy = pts[pts[:, 2] > mn[2] + 0.65 * dz, :2].mean(axis=0)
    low_pts = pts[pts[:, 2] < mn[2] + 0.25 * dz, :2]
    # Toe tip is the sole vertex farthest from the upper shaft centerline!
    d2_toe = np.sum((low_pts - top_ctr_xy[None, :]) ** 2, axis=1)
    toe_xy = low_pts[int(np.argmax(d2_toe))]
    d_dir_xy = toe_xy - top_ctr_xy
    d_dir_xy /= max(float(np.linalg.norm(d_dir_xy)), 1e-6)

    # Rotate donor cleanly in XY so `d_dir_xy` matches `target_dir_xy` (`0` guessed 90°/180° offset!)
    ang_d = math.atan2(float(d_dir_xy[1]), float(d_dir_xy[0]))
    ang_t = math.atan2(float(target_dir_xy[1]), float(target_dir_xy[0]))
    d_ang = ang_t - ang_d
    ca, sa = math.cos(d_ang), math.sin(d_ang)
    rot_xy = np.array([[ca, -sa], [sa, ca]], dtype=np.float64)
    pts_r = pts.copy()
    pts_r[:, :2] = (pts[:, :2] - top_ctr_xy[None, :]) @ rot_xy.T

    # Scale uniformly to fit target foot length + rugged sole/leather clearance (`+14%` boots, `+18%` steel sabatons)
    low_r = pts_r[pts_r[:, 2] < mn[2] + 0.25 * dz, :2]
    proj_dr = low_r @ target_dir_xy
    d_foot_len = max(float(proj_dr.max() - proj_dr.min()), 1e-4)
    sc = (sk_foot_len * (1.18 if is_plate_sabaton else 1.14)) / d_foot_len
    pts_s = pts_r * sc

    # Seat heel & sole cleanly at `Z = 0.000` (`sk_sole_z`) and align ankle shaft XY to `ft_l[:2]`
    low_s = pts_s[pts_s[:, 2] < pts_s[:, 2].min() + 0.25 * (pts_s[:, 2].max() - pts_s[:, 2].min()), :2]
    proj_ds = low_s @ target_dir_xy
    d_heel_xy = target_dir_xy * float(proj_ds.min()) + target_side_xy * float((low_s @ target_side_xy).mean())
    ankle_band = pts_s[(pts_s[:, 2] > pts_s[:, 2].min() + 0.25 * dz * sc) & (pts_s[:, 2] < pts_s[:, 2].min() + 0.55 * dz * sc), :2]
    ank_ctr_xy = ankle_band.mean(axis=0) if len(ankle_band) > 15 else np.zeros(2)
    # Match heel longitudinal position along `target_dir_xy` AND lateral ankle centering along `target_side_xy`
    shift_long = (float(sk_heel_xy @ target_dir_xy) - 0.014) - float(d_heel_xy @ target_dir_xy)
    shift_lat = float(ft_l[:2] @ target_side_xy) - float(ank_ctr_xy @ target_side_xy)
    shift_xy = target_dir_xy * shift_long + target_side_xy * shift_lat
    pts_s[:, 0] += shift_xy[0]
    pts_s[:, 1] += shift_xy[1]
    pts_s[:, 2] += (0.0 - float(pts_s[:, 2].min()))

    for vi, v in enumerate(lo_left.data.vertices):
        v.co = Vector(pts_s[vi].tolist())
    lo_left.data.update()

    # Smooth protective Gaussian push strictly against left foot/calf skin (protects sole Z = 0.0 & preserves buckles/lames!)
    bvh_leg_l = _build_subset_bvh(b_master, lambda _p, c: float(c.x) > sp_x + 0.01 and float(c.z) < float(cf_l[2]) + 0.08)
    _apply_gaussian_clearance_field(
        lo_left, bvh_leg_l,
        min_clr_m=0.0065 if is_plate_sabaton else 0.0045,
        sigma_m=0.036,
        max_search_m=0.045,
        iters=2,
        z_range=(0.018, float(cf_l[2]) + 0.08),
    )
    # Re-pin minimum sole Z strictly to `0.000`
    pts_f = np.array([v.co[:] for v in lo_left.data.vertices], dtype=np.float64)
    dz_fl = 0.0 - float(pts_f[:, 2].min())
    if abs(dz_fl) > 1e-4:
        pts_f[:, 2] += dz_fl
        for vi, v in enumerate(lo_left.data.vertices):
            v.co.z = float(pts_f[vi, 2])
        lo_left.data.update()

    # Skin strictly to left leg/foot chain (`calf_l`, `foot_l`, `ball_l`) with crisp rigid sole & smooth ankle bend
    weights_l: list[dict[str, float]] = []
    ank_z = float(ft_l[2])
    ball_proj = float((bl_l[:2] - ft_l[:2]) @ target_dir_xy)
    for p in pts_f:
        pz = float(p[2])
        p_long = float((p[:2] - ft_l[:2]) @ target_dir_xy)
        if pz >= ank_z + 0.055:
            weights_l.append({'calf_l': 1.0})
        elif pz > ank_z - 0.030:
            t_a = float(np.clip((pz - (ank_z - 0.030)) / 0.085, 0.0, 1.0))
            t_s = t_a * t_a * (3.0 - 2.0 * t_a)
            weights_l.append({'foot_l': 1.0 - t_s, 'calf_l': t_s})
        elif p_long >= ball_proj - 0.018:
            t_b = float(np.clip((p_long - (ball_proj - 0.018)) / 0.042, 0.0, 1.0))
            t_s = t_b * t_b * (3.0 - 2.0 * t_b)
            weights_l.append({'foot_l': 1.0 - t_s, 'ball_l': t_s})
        else:
            weights_l.append({'foot_l': 1.0})
    _set_vertex_weights(lo_left, weights_l, max_inf=4)
    _bind_to_rig(lo_left, rig)

    transfer_smooth_multibuild_morphs(
        lo_left, b_master, None, jpos,
        compression_weights=compression_weights,
        clearance_m=0.0055 if is_plate_sabaton else 0.0040,
        smooth_delta_iters=16,
        z_floor_lock=0.0,
    )
    mirror_left_piece_to_pair(lo_left, mid_x=sp_x)
    _bind_to_rig(lo_left, rig)
    return {
        'scale': round(float(sc), 4),
        'zMax': round(float(pts_f[:, 2].max()), 4),
        'tris': len(lo_left.data.polygons),
    }


def segment_and_rig_rigid_plate_legs(
    legs_obj: bpy.types.Object,
    b_master: bpy.types.Object,
    rig: bpy.types.Object,
    jpos: dict[str, Vector],
    *,
    orm_path: Path,
    compression_weights: dict[str, float] | None = None,
) -> dict:
    """Align & physically segment `p01_legs` into rigid steel plates (`cuisses`, `poleyns`, `greaves`) + donor mail skirt!

    Preserves 100% of the `7.93M`-face raw donor's sculpted Gothic cuisses, winged knee poleyns, shaped greaves,
    rear leather straps, AND authentic sculpted chainmail groin skirt!
    """
    pel = jpos['pelvis']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    kn_z = 0.5 * (float(jpos['calf_l'].z) + float(jpos['calf_r'].z))
    ank_z = 0.5 * (float(jpos['foot_l'].z) + float(jpos['foot_r'].z))

    pts = np.array([v.co[:] for v in legs_obj.data.vertices], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    dz_d = max(float(mx[2] - mn[2]), 1e-4)
    z_top_tgt = pel_z + 0.055
    z_bot_tgt = ank_z + 0.015
    sc = (z_top_tgt - z_bot_tgt) / dz_d
    b_pts = np.array([(b_master.matrix_world @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    b_pel = b_pts[(b_pts[:, 2] > pel_z - 0.14) & (b_pts[:, 2] < pel_z + 0.12)]
    b_cy = float(np.median(b_pel[:, 1])) if len(b_pel) > 20 else sp_y
    cx_d, cy_d = 0.5 * (float(mn[0]) + float(mx[0])), float(np.median(pts[:, 1]))
    pts_w = np.column_stack((
        (pts[:, 0] - cx_d) * sc + sp_x,
        (pts[:, 1] - cy_d) * sc + b_cy,
        (pts[:, 2] - float(mx[2])) * sc + z_top_tgt,
    ))
    # Align L/R leg stances gently to match `foot_l`/`foot_r` X stance
    for sd in ('l', 'r'):
        sgn = 1.0 if sd == 'l' else -1.0
        ft_p = jpos[f'foot_{sd}']
        leg_m = ((pts_w[:, 0] - sp_x) * sgn > 0.015) & (pts_w[:, 2] < pel_z - 0.08)
        if np.sum(leg_m) > 40:
            sub_l = pts_w[leg_m]
            bot_l = sub_l[sub_l[:, 2] < ank_z + 0.25]
            if len(bot_l) > 15:
                dx_sh = float(ft_p.x) - float(bot_l[:, 0].mean())
                w_z = np.clip((pel_z - 0.08 - pts_w[leg_m, 2]) / max(pel_z - 0.08 - ank_z, 0.35), 0.0, 1.0)
                pts_w[leg_m, 0] += dx_sh * w_z
    for vi, v in enumerate(legs_obj.data.vertices):
        v.co = Vector(pts_w[vi].tolist())
    legs_obj.data.update()

    # Stage 1 (`_split_p01_legs_plates_pre_bake`) ALREADY cleanly `bisect_plane`-split cuisses, winged poleyns,
    # greaves, and donor sculpted chainmail groin skirt BEFORE UV packing & baking (`0` sawtooth re-cuts!).
    adj = _build_adj(legs_obj.data)
    n_v = len(legs_obj.data.vertices)
    pts_l = np.array([v.co[:] for v in legs_obj.data.vertices], dtype=np.float64)
    vis = np.zeros(n_v, dtype=bool)
    rigid_islands: list[list[int]] = []
    weights_l: list[dict[str, float]] = [{} for _ in range(n_v)]
    bvh_b = _mesh_bvh(b_master, world=True)
    plate_w = {
        1: {'thigh_l': 1.0},
        2: {'thigh_r': 1.0},
        3: {'thigh_l': 0.50, 'calf_l': 0.50},
        4: {'thigh_r': 0.50, 'calf_r': 0.50},
        5: {'calf_l': 1.0},
        6: {'calf_r': 1.0},
    }
    for vi in range(n_v):
        if vis[vi]:
            continue
        st, isl = [vi], []
        vis[vi] = True
        while st:
            u = st.pop()
            isl.append(u)
            for nb in adj[u]:
                if not vis[nb]:
                    vis[nb] = True
                    st.append(nb)
        c_i = pts_l[isl].mean(axis=0)
        ax_i = abs(float(c_i[0]) - sp_x)
        is_l = float(c_i[0]) >= sp_x
        cz_i = float(c_i[2])
        if cz_i > kn_z + 0.16 and ax_i < 0.11:
            # Smooth donor chainmail groin skirt
            for k in isl:
                pk = pts_l[k]
                t_th = float(np.clip((pel_z - 0.02 - float(pk[2])) / 0.24, 0.0, 0.55))
                sd_k = 'l' if float(pk[0]) >= sp_x else 'r'
                weights_l[k] = {'pelvis': 1.0 - t_th, f'thigh_{sd_k}': t_th}
            rigid_islands.append(isl)
        else:
            pid_i = (1 if is_l else 2) if cz_i > kn_z + 0.075 else ((3 if is_l else 4) if cz_i >= kn_z - 0.075 else (5 if is_l else 6))
            for k in isl:
                weights_l[k] = dict(plate_w[pid_i])
            rigid_islands.append(isl)
            # Per-island rigid XY clearance against `b_master` so no thigh/calf skin pokes through greaves or cuisses!
            idx_a = np.asarray(isl, dtype=np.int32)
            p_i = pts_l[idx_a]
            max_sc = 1.0
            for pq in p_i[::max(1, len(p_i) // 160)]:
                loc, nrm, _, dist = bvh_b.find_nearest(pq.tolist())
                if loc is not None and nrm is not None and dist < 0.045:
                    sd_d = float((Vector(pq.tolist()) - loc).dot(nrm.normalized()))
                    if sd_d < 0.0045:
                        rad_xy = math.hypot(float(pq[0] - c_i[0]), float(pq[1] - c_i[1]))
                        if rad_xy > 0.028:
                            max_sc = max(max_sc, min(1.0 + (0.0060 - sd_d) / rad_xy, 1.24))
            if max_sc > 1.001:
                p_i[:, 0] = c_i[0] + (p_i[:, 0] - c_i[0]) * max_sc
                p_i[:, 1] = c_i[1] + (p_i[:, 1] - c_i[1]) * max_sc
                pts_l[idx_a] = p_i

    for vi, v in enumerate(legs_obj.data.vertices):
        v.co = Vector(pts_l[vi].tolist())
    legs_obj.data.update()

    _set_vertex_weights(legs_obj, weights_l, max_inf=4)
    _bind_to_rig(legs_obj, rig)

    transfer_smooth_multibuild_morphs(
        legs_obj, b_master, None, jpos,
        compression_weights=compression_weights,
        clearance_m=0.0055,
        rigid_mode=True,
        rigid_islands=rigid_islands,
    )
    return {'rigidIslands': len(rigid_islands), 'tris': len(legs_obj.data.polygons)}


def fit_and_rig_armet_helm(
    helm_closed: bpy.types.Object,
    head_obj: bpy.types.Object,
    b_master: bpy.types.Object,
    rig: bpy.types.Object,
    jpos: dict[str, Vector],
    *,
    visor_open_deg: float = 68.0,
) -> tuple[bpy.types.Object, dict]:
    """Align clean baked `p01_helm` over locked Gate 1 head -> `SK_p01_HelmClosed` + real hinged `SK_p01_HelmOpen`!

    ZERO procedural visor synthesis: `SK_p01_HelmOpen` duplicates the exact baked armet, razor-bisects the donor's
    own sculpted visor shell along 3 Gothic brow/chin/temple planes (`0` sawtooth triangle teeth, `0` mirror-wiping
    of asymmetric cheek breather holes, `0` procedural head-cloned coif liner!), and pivots ONLY that visor upward
    `+visor_open_deg` around the temple rivet axis while adapting rigidly across all 9 `(M, F)` builds!
    """
    hd_j = jpos['head']
    h_pts = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
    h_cran = h_pts[h_pts[:, 2] >= float(hd_j.z) - 0.05]
    h_mn, h_mx = h_cran.min(axis=0), h_cran.max(axis=0)
    h_w = float(h_mx[0] - h_mn[0])
    h_d = float(h_mx[1] - h_mn[1])
    h_cx = 0.5 * (float(h_mn[0]) + float(h_mx[0]))
    h_cy = 0.5 * (float(h_mn[1]) + float(h_mx[1]))
    h_zmax = float(h_mx[2])

    pts = np.array([v.co[:] for v in helm_closed.data.vertices], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    # Measure skull bowl width/depth in upper half of armet (excludes flared gorget base)
    up_pts = pts[pts[:, 2] > mn[2] + 0.42 * (mx[2] - mn[2])]
    d_w = max(float(up_pts[:, 0].max() - up_pts[:, 0].min()), 1e-4)
    d_d = max(float(up_pts[:, 1].max() - up_pts[:, 1].min()), 1e-4)
    sc = max((h_w + 0.036) / d_w, (h_d + 0.040) / d_d)
    cx_d = 0.5 * (float(up_pts[:, 0].min()) + float(up_pts[:, 0].max()))
    cy_d = 0.5 * (float(up_pts[:, 1].min()) + float(up_pts[:, 1].max()))
    pts_w = np.column_stack((
        (pts[:, 0] - cx_d) * sc + h_cx,
        (pts[:, 1] - cy_d) * sc + (h_cy - 0.006),
        (pts[:, 2] - float(mx[2])) * sc + (h_zmax + 0.024),
    ))
    for vi, v in enumerate(helm_closed.data.vertices):
        v.co = Vector(pts_w[vi].tolist())
    helm_closed.data.update()

    # Build `SK_p01_HelmOpen` BEFORE adding shape keys so planar bisection & edge-splitting preserve UVs 1:1!
    helm_open = helm_closed.copy()
    helm_open.data = helm_closed.data.copy()
    helm_open.name = 'SK_p01_HelmOpen'
    bpy.context.collection.objects.link(helm_open)

    z_hd = float(hd_j.z)
    piv_y = h_cy + 0.008
    piv_z = z_hd + 0.056
    vis_planes = [
        (Vector((h_cx, h_cy - 0.030, z_hd + 0.112)), Vector((0.0, -0.32, -0.9474)).normalized()),
        (Vector((h_cx, h_cy - 0.030, z_hd - 0.034)), Vector((0.0, -0.36, 0.9330)).normalized()),
        (Vector((h_cx, piv_y + 0.008, piv_z)), Vector((0.0, -1.0, 0.0))),
    ]
    bm = bmesh.new()
    bm.from_mesh(helm_open.data)
    for p_co, p_no in vis_planes:
        bmesh.ops.bisect_plane(
            bm,
            geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
            dist=1e-5,
            plane_co=p_co,
            plane_no=p_no,
            clear_inner=False,
            clear_outer=False,
        )
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    def _is_visor_face(f_hm: bmesh.types.BMFace) -> bool:
        fc = f_hm.calc_center_median()
        return all(float((fc - p_co).dot(p_no)) >= -1e-4 for p_co, p_no in vis_planes)

    vis_map = {f: _is_visor_face(f) for f in bm.faces}
    sp_es = [e for e in bm.edges if len(e.link_faces) == 2 and vis_map[e.link_faces[0]] != vis_map[e.link_faces[1]]]
    if sp_es:
        bmesh.ops.split_edges(bm, edges=sp_es)
    bm.faces.ensure_lookup_table()
    vis_verts = {v for f in bm.faces if _is_visor_face(f) for v in f.verts}
    piv = Vector((h_cx, piv_y, piv_z))
    rot_x = Matrix.Rotation(math.radians(-visor_open_deg), 3, 'X')
    for v in vis_verts:
        v.co = piv + rot_x @ (v.co - piv) + Vector((0.0, -0.006, 0.008))
    bm.normal_update()
    bm.to_mesh(helm_open.data)
    bm.free()
    helm_open.data.polygons.foreach_set('use_smooth', [True] * len(helm_open.data.polygons))
    helm_open.data.update()

    # Rigid `head` weight + rigid per-build gorget/neck clearance across all 9 `(M, F)` builds (`F050`/`F100` bull neck safe!)
    for hm_o in (helm_closed, helm_open):
        _set_vertex_weights(hm_o, [{'head': 1.0} for _ in range(len(hm_o.data.vertices))], max_inf=1)
        _bind_to_rig(hm_o, rig)
        transfer_smooth_multibuild_morphs(
            hm_o, b_master, head_obj, jpos,
            clearance_m=0.0045,
            rigid_mode=True,
            rigid_islands=[list(range(len(hm_o.data.vertices)))],
        )
    return helm_open, {'scale': round(float(sc), 4), 'closedTris': len(helm_closed.data.polygons), 'openTris': len(helm_open.data.polygons)}


def _load_stage1_piece_obj(stage1_root: Path, pid: str, target_name: str, out_tex_dir: Path) -> tuple[bpy.types.Object, dict[str, Path]]:
    """Append the verified Stage-1 cached mesh (`<pid>_stage1.blend`) and copy its baked 2K donor maps into `out_tex_dir`."""
    import shutil

    pdir = stage1_root / pid
    blend_p = pdir / f'{pid}_stage1.blend'
    if not blend_p.is_file():
        raise FileNotFoundError(f'Missing Stage-1 clean donor cache {blend_p}; run ue5_stage1_donor_cache.py first!')
    with bpy.data.libraries.load(str(blend_p), link=False) as (data_from, data_to):
        if pid in data_from.objects:
            data_to.objects = [pid]
        else:
            data_to.objects = list(data_from.objects[:1])
    loaded_objs = [o for o in data_to.objects if o is not None and o.type == 'MESH']
    if not loaded_objs:
        raise RuntimeError(f'No mesh object found in {blend_p}')
    obj = loaded_objs[0]
    obj.name = target_name
    bpy.context.collection.objects.link(obj)

    out_tex_dir.mkdir(parents=True, exist_ok=True)
    copied_maps: dict[str, Path] = {}
    src_tex = pdir / 'textures'
    if src_tex.is_dir():
        for png_p in sorted(src_tex.glob('T_*.png')):
            dst_p = out_tex_dir / png_p.name
            if png_p.resolve() != dst_p.resolve():
                shutil.copy2(png_p, dst_p)
            low_n = png_p.name.lower()
            if 'basecolor' in low_n:
                copied_maps['baseColor'] = dst_p
            elif 'orm' in low_n:
                copied_maps['orm'] = dst_p
            elif 'normal_gl' in low_n:
                copied_maps['normalGL'] = dst_p
            elif 'normal_dx' in low_n:
                copied_maps['normalDX'] = dst_p
    return obj, copied_maps


def _export_ue5_skeletal_fbx(obj: bpy.types.Object, rig: bpy.types.Object, out_fbx: Path) -> None:
    """Export one rigged UE 5.8 SkeletalMesh FBX with `use_tspace=True` MikkTSpace tangents and 8-influence weights."""
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='FACE',
        use_tspace=True,
        add_leaf_bones=False,
        use_armature_deform_only=True,
        bake_anim=False,
        path_mode='AUTO',
    )


def build_stage2_kit(kit: str, *, stage1_root: Path, wardrobe_root: Path) -> dict:
    """Build all Stage-2 fitted, rigged, 9-build-morphed UE 5.8 FBXs for `kit` strictly from `stage1_clean` donors."""
    import sys as _sys
    art_dir = Path(__file__).resolve().parent
    pt_dir = art_dir / 'person_transfer'
    for _p in (str(art_dir), str(pt_dir)):
        if _p not in _sys.path:
            _sys.path.insert(0, _p)
    from runtime_env import load_wardrobe_manifest
    import ue5_cycles_boards as cb
    import ue5_wayfarer_fit as wf_fit

    t0 = perf_counter()
    manifest = load_wardrobe_manifest()
    art_root = stage1_root.parents[1]
    char_dir = art_root / 'ue5-character-v2' / 'family_9build'
    char_tex = char_dir / 'textures'

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0
    loaded = cb.load_assembled_ue5_character(
        family_dir=char_dir,
        tex_dir=char_tex,
        build_id='M050-F000',
        clay_mode=False,
        show_briefs=False,
        keep_rigged=True,
    )
    rig, b_master, h_master = loaded['b_arm'], loaded['b_obj'], loaded['h_obj']
    jpos = sw.posed_joint_positions(rig)
    kit_dir = wardrobe_root / kit
    tex_dir = kit_dir / 'textures'
    kit_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {'kit': kit, 'pieces': {}}

    if kit == 'wayfarer':
        comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}
        wf_m = manifest['outfits']['wayfarer']['pieces']
        g150 = art_root / wf_m['g01']['raised150Donor3D']['workspaceRel']

        g04, _ = _load_stage1_piece_obj(stage1_root, 'g04', 'SK_g04_ScoutBoots', tex_dir)
        receipt['pieces']['g04'] = fit_and_rig_single_left_footwear(g04, b_master, rig, jpos, compression_weights=comp)

        g03, _ = _load_stage1_piece_obj(stage1_root, 'g03', 'SK_g03_Trousers', tex_dir)
        receipt['pieces']['g03'] = fit_soft_garment_clean(g03, b_master, rig, jpos, mode='legs', compression_weights=comp)

        g01, _ = _load_stage1_piece_obj(stage1_root, 'g01', 'SK_g01_LinenTunic', tex_dir)
        receipt['pieces']['g01'] = fit_soft_garment_clean(
            g01, b_master, rig, jpos, mode='sleeved_torso', head_obj=h_master,
            skirt_target_obj=g03, donor_150_glb=g150, compression_weights=comp, hang_skirt_straight=True,
        )

        g02, _ = _load_stage1_piece_obj(stage1_root, 'g02', 'SK_g02_ScoutVest', tex_dir)
        receipt['pieces']['g02'] = fit_soft_garment_clean(
            g02, b_master, rig, jpos, mode='vest', under_objs=[g01], compression_weights=comp,
        )
        wf_fit.sync_g01_covered_weights_to_g02(g01, g02, jpos)

        g05, _ = _load_stage1_piece_obj(stage1_root, 'g05', 'SK_g05_CloakRender', tex_dir)
        receipt['pieces']['g05'] = fit_soft_garment_clean(
            g05, b_master, rig, jpos, mode='open_cloak', head_obj=h_master, under_objs=[g01, g02, g03], compression_weights=comp,
        )
        for o_exp in (g01, g02, g03, g04, g05):
            _export_ue5_skeletal_fbx(o_exp, rig, kit_dir / f'{o_exp.name}.fbx')

    elif kit == 'archer':
        comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_cuff_wrist': 1.0}
        a_m = manifest['outfits']['a01']
        a150 = art_root / a_m['authoritativeHighPolyDonors3D']['raised150']['workspaceRel']

        ab, _ = _load_stage1_piece_obj(stage1_root, 'a01_boots', 'SK_a01_RangerBoots', tex_dir)
        receipt['pieces']['a01_boots'] = fit_and_rig_single_left_footwear(ab, b_master, rig, jpos, compression_weights=comp)

        al, _ = _load_stage1_piece_obj(stage1_root, 'a01_legs', 'SK_a01_RangerLegs', tex_dir)
        receipt['pieces']['a01_legs'] = fit_soft_garment_clean(al, b_master, rig, jpos, mode='legs', compression_weights=comp)

        ag, ag_maps = _load_stage1_piece_obj(stage1_root, 'a01_gloves', 'SK_a01_GlovesBracers', tex_dir)
        receipt['pieces']['a01_gloves'] = fit_and_rig_single_left_hand_30bone(
            ag, b_master, rig, jpos, orm_path=ag_maps.get('orm'), is_plate_gauntlet=False, compression_weights=comp,
        )

        at, _ = _load_stage1_piece_obj(stage1_root, 'a01_torso', 'SK_a01_Cuirass', tex_dir)
        receipt['pieces']['a01_torso'] = fit_soft_garment_clean(
            at, b_master, rig, jpos, mode='sleeved_torso', head_obj=h_master,
            skirt_target_obj=al, donor_150_glb=a150, compression_weights=comp,
        )

        ac, _ = _load_stage1_piece_obj(stage1_root, 'a01_cowl', 'SK_a01_HoodedCowl', tex_dir)
        receipt['pieces']['a01_cowl'] = fit_soft_garment_clean(
            ac, b_master, rig, jpos, mode='hooded_cowl', head_obj=h_master, under_objs=[at], compression_weights=comp,
        )
        for o_exp in (ab, al, ag, at, ac):
            _export_ue5_skeletal_fbx(o_exp, rig, kit_dir / f'{o_exp.name}.fbx')

    elif kit == 'fullplate':
        comp = {'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0, 'compress_cuff_wrist': 1.0}
        ps, _ = _load_stage1_piece_obj(stage1_root, 'p01_sabatons', 'SK_p01_Sabatons', tex_dir)
        receipt['pieces']['p01_sabatons'] = fit_and_rig_single_left_footwear(ps, b_master, rig, jpos, is_plate_sabaton=True, compression_weights=comp)

        pl, pl_maps = _load_stage1_piece_obj(stage1_root, 'p01_legs', 'SK_p01_LegPlate', tex_dir)
        receipt['pieces']['p01_legs'] = segment_and_rig_rigid_plate_legs(
            pl, b_master, rig, jpos, orm_path=pl_maps['orm'], compression_weights=comp,
        )

        pt, pt_maps = _load_stage1_piece_obj(stage1_root, 'p01_torso', 'SK_p01_TorsoPlate', tex_dir)
        receipt['pieces']['p01_torso'] = segment_and_rig_rigid_plate_torso(
            pt, b_master, rig, jpos, orm_path=pt_maps['orm'], bc_path=pt_maps['baseColor'], compression_weights=comp,
        )

        pg, pg_maps = _load_stage1_piece_obj(stage1_root, 'p01_gauntlets', 'SK_p01_Gauntlets30', tex_dir)
        receipt['pieces']['p01_gauntlets'] = fit_and_rig_single_left_hand_30bone(
            pg, b_master, rig, jpos, orm_path=pg_maps.get('orm'), is_plate_gauntlet=True, compression_weights=comp,
        )

        ph_cl, _ = _load_stage1_piece_obj(stage1_root, 'p01_helm', 'SK_p01_HelmClosed', tex_dir)
        ph_op, receipt['pieces']['p01_helm'] = fit_and_rig_armet_helm(ph_cl, h_master, b_master, rig, jpos)

        for o_exp in (ps, pl, pt, pg, ph_cl, ph_op):
            _export_ue5_skeletal_fbx(o_exp, rig, kit_dir / f'{o_exp.name}.fbx')
    else:
        raise ValueError(f'Unknown kit {kit!r}')

    receipt['sec'] = round(perf_counter() - t0, 1)
    import json as _json
    (kit_dir / 'stage2_fit_receipt.json').write_text(_json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(f'=== Stage-2 kit {kit} exported cleanly in {receipt["sec"]}s -> {kit_dir} ===', flush=True)
    return receipt


def main(argv: list[str]) -> int:
    import argparse
    import sys as _sys

    ap = argparse.ArgumentParser(description='Stage-2 non-destructive UE 5.8 donor fit, rigid segmentation & 30-bone rigging.')
    ap.add_argument('--kit', choices=('wayfarer', 'archer', 'fullplate', 'all'), default='all')
    ap.add_argument('--stage1-root', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\stage1_clean')
    ap.add_argument('--wardrobe-root', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2')
    args = ap.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    s1 = Path(args.stage1_root)
    wr = Path(args.wardrobe_root)
    kits = ('wayfarer', 'archer', 'fullplate') if args.kit == 'all' else (args.kit,)
    for k in kits:
        build_stage2_kit(k, stage1_root=s1, wardrobe_root=wr)
    return 0


if __name__ == '__main__':
    import sys as _sys_main
    raise SystemExit(main(_sys_main.argv))
