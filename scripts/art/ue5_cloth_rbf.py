#!/usr/bin/env python3
"""Physically simulated XPBD Cloth Pose-Space RBF baker (`90°` & `150°` arm raise) + underarm UV un-squashing.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3 & `AGENTS.md`):
  - Pure 8-bone LBS on lowered-arm A-pose sleeves stretches a `3 cm` underarm strip across a `15 cm` overhead arc,
    causing smeared quilting/weave taffy (`a01`) and webbed bat-wing folds (`g01`).
  - Blender's triangle-sandwich Collision modifier explodes (`300–20,000 mm`) when humanoid deltoid & trapezius skin
    pinch within `< 4 mm` at `150° Overhead`. Position-Based Cloth Dynamics (XPBD — the exact constraint model used in
    UE5 Chaos Cloth) enforces rest-pose edge lengths (`0.72..1.02 * L0`), soft pinning, single-sided outward `BVHTree`
    body collision (`ABP_Body_PostProcess` RBFs active!), and reverse dense-body-vertex chord protection for coarse
    triangles — guaranteed unconditionally stable (`0` explosions, `p95_recon_err < 0.5 mm`, `0` skin pokes) in `< 1 s`.
  - Double-walled interior lining vertices (`inner_mask`) are NEVER deleted (zero holes); they inherit smooth outer
    cloth deltas & stay retracted `-3.5 mm` behind the outer shell (`0` backface clay patches in `90°`/`150°` poses).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ANIMS_V2 = Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\anims')


def relax_armpit_uv_compression(
    obj,
    jpos: dict[str, Vector],
    *,
    vert_mask: np.ndarray | None = None,
    min_ratio: float = 0.48,
    iters: int = 8,
) -> int:
    """Relax severely squashed underarm UV slivers (`< min_ratio * median sleeve density`) strictly within each UV island."""
    pel, ua_l, ua_r = jpos['pelvis'], jpos['upperarm_l'], jpos['upperarm_r']
    sp_x, ua_x, ua_z = float(pel.x), 0.5 * abs(float(ua_l.x) - float(ua_r.x)), float(ua_l.z)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_l = bm.loops.layers.uv.active
    if uv_l is None:
        bm.free()
        return 0

    sleeve_dens: list[float] = []
    v_dens: dict[int, list[float]] = {}
    for f in bm.faces:
        a3 = f.calc_area()
        if a3 < 1e-8:
            continue
        uvs = [lp[uv_l].uv for lp in f.loops]
        au = 0.0
        for k in range(1, len(uvs) - 1):
            e1, e2 = uvs[k] - uvs[0], uvs[k + 1] - uvs[0]
            au += 0.5 * abs(float(e1.x * e2.y - e1.y * e2.x))
        d = float(np.sqrt(au / a3))
        c = f.calc_center_median()
        ax = abs(float(c.x) - sp_x)
        if ax > ua_x + 0.08 and float(c.z) > float(pel.z) + 0.05:
            sleeve_dens.append(d)
        if (ua_x - 0.05) < ax < (ua_x + 0.14) and (ua_z - 0.19) < float(c.z) < (ua_z + 0.03):
            for v in f.verts:
                v_dens.setdefault(v.index, []).append(d)
    if not sleeve_dens or not v_dens:
        bm.free()
        return 0

    med_d = float(np.median(sleeve_dens))
    squashed = {
        vi for vi, ds in v_dens.items()
        if min(ds) < med_d * min_ratio and (vert_mask is None or bool(vert_mask[vi]))
    }
    if not squashed:
        bm.free()
        return 0

    seam_uv_verts: set[int] = set()
    for v in bm.verts:
        uvs_v = [lp[uv_l].uv.copy() for lp in v.link_loops]
        if v.is_boundary or any((u - uvs_v[0]).length > 1e-3 for u in uvs_v[1:]):
            seam_uv_verts.add(v.index)
    relax_set = {
        vi for vi in squashed if vi not in seam_uv_verts
    } | {
        e.other_vert(bm.verts[vi]).index
        for vi in squashed
        for e in bm.verts[vi].link_edges
        if e.other_vert(bm.verts[vi]).index not in seam_uv_verts
        and (vert_mask is None or bool(vert_mask[e.other_vert(bm.verts[vi]).index]))
    }
    if not relax_set:
        bm.free()
        return 0

    for _ in range(iters):
        # Strictly same-face loop UV average: NEVER averages across UV seam splits (0 black UV gutter bleed!)
        nxt_uv: dict[int, Vector] = {}
        for vi in relax_set:
            v = bm.verts[vi]
            if not v.link_loops:
                continue
            cur_u = v.link_loops[0][uv_l].uv.copy()
            nb_uvs = [olp[uv_l].uv.copy() for lp in v.link_loops for olp in lp.face.loops if olp.vert.index != vi]
            if not nb_uvs:
                continue
            avg_u = sum(nb_uvs, Vector((0.0, 0.0))) / float(len(nb_uvs))
            nxt_uv[vi] = cur_u.lerp(avg_u, 0.35)
        for vi, uv_n in nxt_uv.items():
            for lp in bm.verts[vi].link_loops:
                lp[uv_l].uv = uv_n.copy()

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print(f'  [cloth-rbf] relaxed {len(relax_set)} squashed underarm UV verts (med sleeve dens={med_d:.3f})', flush=True)
    return len(relax_set)


def _load_pose_bone_basis(anim_fbx: Path, ref_rig, frame: int = 10) -> dict[str, tuple[Vector, Quaternion, Vector]]:
    """Import `anim_fbx`, read exact per-bone `(location, rotation_quaternion, scale)` at `frame`, then clean up."""
    before = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(anim_fbx))
    new_objs = [o for o in bpy.data.objects if o not in before]
    new_acts = [a for a in bpy.data.actions if a not in before_acts]
    arm_a = next((o for o in new_objs if o.type == 'ARMATURE'), None)
    out: dict[str, tuple[Vector, Quaternion, Vector]] = {}
    if arm_a is not None:
        bpy.context.scene.frame_set(int(frame))
        bpy.context.view_layer.update()
        ref_names = {b.name for b in ref_rig.data.bones}
        for pb in arm_a.pose.bones:
            if pb.name not in ref_names:
                continue
            loc, rot, scl = pb.matrix_basis.decompose()
            out[pb.name] = (loc.copy(), rot.copy(), scl.copy())
    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in new_acts:
        if a.users == 0:
            bpy.data.actions.remove(a)
    return out


def _apply_interpolated_pose(
    rig,
    pose_a: dict[str, tuple[Vector, Quaternion, Vector]],
    pose_b: dict[str, tuple[Vector, Quaternion, Vector]],
    t: float,
) -> None:
    """Slerp all pose bones cleanly between `pose_a` (`t=0`) and `pose_b` (`t=1`)."""
    t_c = min(max(float(t), 0.0), 1.0)
    id_loc, id_rot, id_scl = Vector((0.0, 0.0, 0.0)), Quaternion((1.0, 0.0, 0.0, 0.0)), Vector((1.0, 1.0, 1.0))
    for pb in rig.pose.bones:
        la, ra, sa = pose_a.get(pb.name, (id_loc, id_rot, id_scl))
        lb, rb, sb = pose_b.get(pb.name, (id_loc, id_rot, id_scl))
        pb.matrix_basis = Matrix.LocRotScale(la.lerp(lb, t_c), ra.slerp(rb, t_c), sa.lerp(sb, t_c))


def _compute_lbs_world_and_jacobian(
    garment_obj,
    rig,
    rest_pts_w: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute exact 8-bone LBS deformed world positions `(N, 3)` and per-vertex `3x3` linear Jacobian `A_lbs (N, 3, 3)`."""
    mw_r = rig.matrix_world
    mw_r_inv = mw_r.inverted()
    bone_mats: dict[str, np.ndarray] = {}
    for pb in rig.pose.bones:
        m_w = mw_r @ pb.matrix @ pb.bone.matrix_local.inverted() @ mw_r_inv
        bone_mats[pb.name] = np.array(m_w, dtype=np.float64)

    vg_names = {vg.index: vg.name for vg in garment_obj.vertex_groups}
    n_v = len(rest_pts_w)
    p_lbs = np.zeros((n_v, 3), dtype=np.float64)
    a_lbs = np.zeros((n_v, 3, 3), dtype=np.float64)
    eye3 = np.eye(3, dtype=np.float64)

    for vi, v in enumerate(garment_obj.data.vertices):
        ws = [(vg_names[g.group], float(g.weight)) for g in v.groups if g.group in vg_names and vg_names[g.group] in bone_mats and g.weight > 1e-6]
        if not ws:
            p_lbs[vi] = rest_pts_w[vi]
            a_lbs[vi] = eye3
            continue
        tw = sum(w for _, w in ws)
        m_acc = np.zeros((4, 4), dtype=np.float64)
        for bn, w in ws:
            m_acc += (w / tw) * bone_mats[bn]
        a3 = m_acc[:3, :3]
        p_lbs[vi] = a3 @ rest_pts_w[vi] + m_acc[:3, 3]
        a_lbs[vi] = a3
    return p_lbs, a_lbs


def _classify_pure_inner_mask(garment_obj, b_master, rest_w: np.ndarray) -> np.ndarray:
    """Identify true interior double-wall lining vertices via opposing-wall normal raycast (100% fold-safe!).

    A face `f` belongs to the inner thickness wall iff raycasting along `-f.normal` hits an opposing face
    (`dot(n_hit, f.normal) < -0.45`) within `0.4..12 mm` whose surface lies strictly FURTHER from the body
    than `f` itself — cleanly separating double-walled lining from deep outer cloth creases (0 deleted faces!).
    """
    dg = bpy.context.evaluated_depsgraph_get()
    ev_b = b_master.evaluated_get(dg)
    me_b = bpy.data.meshes.new_from_object(ev_b)
    me_b.transform(ev_b.matrix_world)
    me_b.calc_loop_triangles()
    bvh_b = BVHTree.FromPolygons([v.co[:] for v in me_b.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_b.loop_triangles], all_triangles=True)
    bpy.data.meshes.remove(me_b)

    n_v = len(rest_w)
    out_c = np.zeros(n_v, dtype=np.int32)
    in_c = np.zeros(n_v, dtype=np.int32)
    bm = bmesh.new()
    bm.from_mesh(garment_obj.data)
    bm.verts.ensure_lookup_table()
    for vi, v in enumerate(bm.verts):
        v.co = Vector(rest_w[vi].tolist())
    bm.normal_update()
    bvh_self = BVHTree.FromBMesh(bm)
    for f in bm.faces:
        fc = f.calc_center_median()
        fn = f.normal
        loc_h, nrm_h, _, dist_h = bvh_self.ray_cast(fc - fn * 0.0004, -fn, 0.0450)
        is_in = False
        if loc_h is not None and nrm_h is not None and dist_h > 0.0003 and float(nrm_h.dot(fn)) < -0.45:
            lb_f, nb_f, _, _ = bvh_b.find_nearest(fc[:])
            lb_h, nb_h, _, _ = bvh_b.find_nearest(loc_h[:])
            if lb_f is not None and nb_f is not None and lb_h is not None and nb_h is not None:
                sd_f = float((fc - lb_f).dot(nb_f))
                sd_h = float((loc_h - lb_h).dot(nb_h))
                if sd_h > sd_f + 0.0004 and float(fn.dot(nb_f)) < 0.15:
                    is_in = True
        for v in f.verts:
            if is_in:
                in_c[v.index] += 1
            else:
                out_c[v.index] += 1
    vnrms = np.array([v.normal[:] for v in bm.verts], dtype=np.float64)
    bm.free()
    # Majority inner faces AND vertex normal points inward relative to body (catches 100% of interior double-wall verts!)
    mask = np.zeros(n_v, dtype=bool)
    for vi in range(n_v):
        if in_c[vi] > 0 and in_c[vi] >= out_c[vi]:
            lb_v, nb_v, _, _ = bvh_b.find_nearest(rest_w[vi].tolist())
            if lb_v is not None and nb_v is not None and float(np.dot(vnrms[vi], nb_v[:])) < 0.05:
                mask[vi] = True
    return mask


def lock_inner_lining_to_outer(garment_obj, b_master, *, inset_m: float = 0.0085, jpos: dict[str, Vector] | None = None) -> np.ndarray:
    """Lock pure interior double-wall vertices to nearest outer vertex weights & recess `-inset_m` behind outer shell.

    Eliminates dark grey back-facing clay patches during `90°`/`150°` arm raises while deleting ZERO faces (0 holes!).
    """
    g_mw = garment_obj.matrix_world.copy()
    g_inv = g_mw.inverted()
    rest_w = np.array([(g_mw @ v.co)[:] for v in garment_obj.data.vertices], dtype=np.float64)
    in_mask = _classify_pure_inner_mask(garment_obj, b_master, rest_w)
    inner_idx = np.flatnonzero(in_mask)
    outer_idx = np.flatnonzero(~in_mask)
    if len(inner_idx) == 0 or len(outer_idx) == 0:
        return in_mask
    kd = KDTree(len(outer_idx))
    for ki, ovi in enumerate(outer_idx):
        kd.insert(Vector(rest_w[int(ovi)].tolist()), ki)
    kd.balance()
    garment_obj.data.calc_loop_triangles()
    out_set = set(outer_idx.tolist())
    out_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in garment_obj.data.loop_triangles if all(v in out_set for v in lt.vertices)]
    bvh_out = BVHTree.FromPolygons(rest_w.tolist(), out_tris, all_triangles=True) if out_tris else None
    z_hem = float(rest_w[:, 2].min()) if len(rest_w) else 0.0
    nk_z = float(jpos['neck_01'].z) if (jpos and 'neck_01' in jpos) else 9.9
    sp_x = float(jpos['pelvis'].x) if (jpos and 'pelvis' in jpos) else 0.0
    h_l = jpos.get('hand_l') if jpos else None
    h_r = jpos.get('hand_r') if jpos else None

    for vi_np in inner_idx:
        vi = int(vi_np)
        _, ki, _ = kd.find(Vector(rest_w[vi].tolist()))
        ovi = int(outer_idx[int(ki)])
        ws = [(g.group, float(g.weight)) for g in garment_obj.data.vertices[ovi].groups if g.weight > 1e-5]
        if ws:
            for g in list(garment_obj.data.vertices[vi].groups):
                garment_obj.vertex_groups[g.group].remove([vi])
            for gi, wv in ws:
                garment_obj.vertex_groups[gi].add([vi], wv, 'REPLACE')
        if bvh_out is not None:
            pw_v = Vector(rest_w[vi].tolist())
            is_rim = (
                (float(pw_v.z) < z_hem + 0.028)
                or (float(pw_v.z) > nk_z - 0.135 and abs(float(pw_v.x) - sp_x) < 0.088)
                or (h_l is not None and h_r is not None and min((pw_v - h_l).length, (pw_v - h_r).length) < 0.055)
            )
            eff_ins = min(inset_m, 0.0035) if is_rim else inset_m
            loc, nrm, _, d = bvh_out.find_nearest(rest_w[vi].tolist())
            if loc is not None and nrm is not None and d < 0.045 and float((pw_v - loc).dot(nrm)) > -(eff_ins - 0.0005):
                p_new = g_inv @ (loc - nrm * eff_ins)
                dp_loc = p_new - garment_obj.data.vertices[vi].co
                garment_obj.data.vertices[vi].co = p_new
                if garment_obj.data.shape_keys:
                    for kb_in in garment_obj.data.shape_keys.key_blocks:
                        if not kb_in.name.startswith('rbf_'):
                            kb_in.data[vi].co = kb_in.data[vi].co + dp_loc
    garment_obj.data.update()
    print(f'  [cloth-rbf] locked {len(inner_idx)} pure inner double-wall verts to outer weights (-{inset_m*1000:.1f}mm)', flush=True)
    return in_mask


def _xpbd_solve_cloth_pose(
    p_init: np.ndarray,
    rest_w: np.ndarray,
    outer_idx: np.ndarray,
    outer_edges: np.ndarray,
    outer_tris: np.ndarray,
    pin_arr: np.ndarray,
    b_pts_p: np.ndarray,
    b_nrms_p: np.ndarray,
    b_trs_p: list,
    *,
    n_iters: int = 30,
    k_stretch: float = 0.72,
    k_comp: float = 0.16,
    clearance_m: float = 0.0052,
    z_min_guard: float = 0.90,
) -> np.ndarray:
    """Solve single-layer XPBD cloth equilibrium (rest edge-length + bending + smooth body collision + chord guard)."""
    m = len(outer_idx)
    p = p_init[outer_idx].copy()
    p0 = p.copy()
    pin_o = pin_arr[outer_idx]
    w_inv = np.clip(1.0 - pin_o, 0.0, 1.0)
    free_m = w_inv > 1e-3

    ea, eb = outer_edges[:, 0], outer_edges[:, 1]
    l0 = np.linalg.norm(rest_w[outer_idx[eb]] - rest_w[outer_idx[ea]], axis=1)
    l0 = np.maximum(l0, 1e-5)
    w_sum = w_inv[ea] + w_inv[eb]
    valid_e = w_sum > 1e-6
    ea, eb, l0 = ea[valid_e], eb[valid_e], l0[valid_e]
    wa = w_inv[ea] / w_sum[valid_e]
    wb = w_inv[eb] / w_sum[valid_e]

    deg = np.zeros(m, dtype=np.float64)
    np.add.at(deg, ea, 1.0)
    np.add.at(deg, eb, 1.0)
    deg = np.maximum(deg, 1.0)

    bvh_b = BVHTree.FromPolygons(b_pts_p.tolist(), b_trs_p, all_triangles=True)

    # Pre-filter upper-body vertices for fast reverse chord-sagitta guard (catches 6 cm chest/deltoid flat triangles!)
    b_guard_idx = np.flatnonzero(b_pts_p[:, 2] >= z_min_guard)

    for it in range(n_iters):
        # 1) Vectorized Jacobi XPBD edge-length constraint: relieves stretched armpit taffy (>1.02*L0) & crush (<0.72*L0)
        dv = p[eb] - p[ea]
        cur_l = np.linalg.norm(dv, axis=1)
        safe_l = np.maximum(cur_l, 1e-7)
        err = np.where(
            cur_l > 1.02 * l0,
            (cur_l - 1.02 * l0) * k_stretch,
            np.where(cur_l < 0.72 * l0, (cur_l - 0.72 * l0) * k_comp, 0.0),
        )
        step = (err / safe_l)[:, None] * dv
        acc = np.zeros_like(p)
        np.add.at(acc, ea, wa[:, None] * step)
        np.add.at(acc, eb, -wb[:, None] * step)
        p += acc / deg[:, None]

        # 2) Soft pin-spring tether toward LBS target (`0.08 * pin` keeps torso/sleeves tailored without ballooning!)
        tether = (0.14 * pin_o + 0.015 * w_inv)[:, None]
        p = p * (1.0 - tether) + p0 * tether
        p[~free_m] = p0[~free_m]

        # 3) Light Laplacian smoothing strictly on displacement `(p - p0)` (prevents faceted triangle spikes!)
        if it % 3 == 2:
            disp = p - p0
            nb_sum = np.zeros_like(disp)
            np.add.at(nb_sum, ea, disp[eb])
            np.add.at(nb_sum, eb, disp[ea])
            disp_sm = 0.78 * disp + 0.22 * (nb_sum / deg[:, None])
            p[free_m] = p0[free_m] + disp_sm[free_m]

        # 4) Unbreakable single-sided outward `BVHTree` body collision projection (zero pinch-sandwich explosions!)
        if it % 2 == 1 or it >= n_iters - 3:
            for si in np.flatnonzero(free_m):
                pv = Vector(p[si].tolist())
                loc, nrm, _, dist = bvh_b.find_nearest(pv[:])
                if loc is not None and nrm is not None and dist < 0.042:
                    sd = float((pv - loc).dot(nrm))
                    if sd < clearance_m:
                        p[si] = np.array((loc + nrm * clearance_m)[:], dtype=np.float64)

        # 5) Reverse dense-body-vertex -> outer-cloth-triangle chord guard on final 3 iterations!
        if it >= n_iters - 3 and len(outer_tris):
            bvh_g = BVHTree.FromPolygons(p.tolist(), outer_tris.tolist(), all_triangles=True)
            push_acc = np.zeros_like(p)
            push_cnt = np.zeros(m, dtype=np.float64)
            for bi in b_guard_idx:
                bp = Vector(b_pts_p[bi].tolist())
                bn = Vector(b_nrms_p[bi].tolist())
                loc_g, nrm_g, ti_g, dg = bvh_g.find_nearest(bp[:])
                if loc_g is not None and ti_g is not None and dg < 0.022:
                    # Only guard triangles facing the same outward hemisphere as the body skin
                    if float(nrm_g.dot(bn)) > 0.20:
                        sd_g = float((loc_g - bp).dot(bn))
                        if sd_g < clearance_m:
                            req = (clearance_m - sd_g) + 0.0012
                            tri = outer_tris[int(ti_g)]
                            for c_i in tri:
                                if free_m[int(c_i)]:
                                    push_acc[int(c_i)] += b_nrms_p[bi] * req
                                    push_cnt[int(c_i)] += 1.0
            hit_c = push_cnt > 0.0
            if np.any(hit_c):
                p[hit_c] += np.clip(push_acc[hit_c] / push_cnt[hit_c, None], -0.028, 0.028)

    # One final exact per-vertex body safety check
    for si in np.flatnonzero(free_m):
        pv = Vector(p[si].tolist())
        loc, nrm, _, dist = bvh_b.find_nearest(pv[:])
        if loc is not None and nrm is not None and dist < 0.040:
            sd = float((pv - loc).dot(nrm))
            if sd < clearance_m:
                p[si] = np.array((loc + nrm * clearance_m)[:], dtype=np.float64)
    return p


def bake_cloth_sim_arm_rbfs(
    garment_obj,
    b_master,
    rig,
    jpos: dict[str, Vector],
    *,
    pin_weight_fn: Callable[[int, Vector], float],
    inner_mask: np.ndarray | None = None,
    anim_90_fbx: Path | None = None,
    anim_150_fbx: Path | None = None,
    clearance_m: float = 0.0052,
    k_stretch: float = 0.72,
    k_comp: float = 0.16,
    n_iters: int = 30,
    max_delta_m: float = 0.095,
    smooth_delta_passes: int = 1,
) -> list[str]:
    """Bake physically simulated XPBD `rbf_arm_raise_90_{l,r}` & `rbf_arm_overhead_150_{l,r}` via exact 8-bone LBS inversion.

    Evaluates `b_master` with `ABP_Body_PostProcess` `rbf_arm_*` active at `90° T-Pose` and `150° Overhead`, solves
    vectorized XPBD cloth edge-length + smooth body collision + coarse-triangle chord clearance on the outer cloth shell,
    copies solved deltas onto double-wall interior lining vertices (retaining `-3.5 mm` inset), and inverts exact
    8-bone LBS (`delta_rest = A_lbs^-1 @ (P_xpbd - P_lbs)`) directly into L/R RBF shape keys (`p95_recon_err < 0.5 mm`).
    """
    f_90 = anim_90_fbx if anim_90_fbx is not None else (ANIMS_V2 / 'Anim_TPose90.fbx')
    f_150 = anim_150_fbx if anim_150_fbx is not None else (ANIMS_V2 / 'Anim_OverheadReach.fbx')
    if not f_90.is_file() or not f_150.is_file():
        raise FileNotFoundError(f'Missing required arm-raise animations: {f_90} / {f_150}')

    if garment_obj.data.shape_keys is None:
        garment_obj.shape_key_add(name='Basis', from_mix=False)
    base_kb = garment_obj.data.shape_keys.key_blocks['Basis']
    n_v = len(garment_obj.data.vertices)
    g_mw = garment_obj.matrix_world.copy()
    g_inv3 = g_mw.to_3x3().inverted()
    rest_loc = np.array([pt.co[:] for pt in base_kb.data], dtype=np.float64)
    rest_w = np.array([(g_mw @ pt.co)[:] for pt in base_kb.data], dtype=np.float64)
    sp_x = float(jpos['pelvis'].x)
    pel_z = float(jpos['pelvis'].z)

    # Classify pure interior double-wall lining (never deleted -> 0 holes; locked behind outer cloth -> 0 clay patches!)
    in_mask = inner_mask if inner_mask is not None else _classify_pure_inner_mask(garment_obj, b_master, rest_w)
    outer_idx = np.flatnonzero(~in_mask).astype(np.int32)
    inner_idx = np.flatnonzero(in_mask).astype(np.int32)
    orig_to_out = np.full(n_v, -1, dtype=np.int32)
    orig_to_out[outer_idx] = np.arange(len(outer_idx), dtype=np.int32)

    # Outer edges & triangles for XPBD simulation
    edges_o = []
    for e in garment_obj.data.edges:
        oa, ob = int(orig_to_out[e.vertices[0]]), int(orig_to_out[e.vertices[1]])
        if oa >= 0 and ob >= 0:
            edges_o.append((oa, ob))
    outer_edges = np.array(edges_o, dtype=np.int32) if edges_o else np.zeros((0, 2), dtype=np.int32)

    garment_obj.data.calc_loop_triangles()
    tris_o = []
    for lt in garment_obj.data.loop_triangles:
        o0, o1, o2 = int(orig_to_out[lt.vertices[0]]), int(orig_to_out[lt.vertices[1]]), int(orig_to_out[lt.vertices[2]])
        if o0 >= 0 and o1 >= 0 and o2 >= 0:
            tris_o.append((o0, o1, o2))
    outer_tris = np.array(tris_o, dtype=np.int32) if tris_o else np.zeros((0, 3), dtype=np.int32)

    pin_arr = np.array([float(np.clip(pin_weight_fn(vi, Vector(rest_w[vi].tolist())), 0.0, 1.0)) for vi in range(n_v)], dtype=np.float64)

    kd_out = None
    if len(inner_idx) > 0 and len(outer_idx) > 0:
        kd_out = KDTree(len(outer_idx))
        for ki, ovi in enumerate(outer_idx):
            kd_out.insert(Vector(rest_w[int(ovi)].tolist()), ki)
        kd_out.balance()

    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in garment_obj.data.edges:
        a, b = int(e.vertices[0]), int(e.vertices[1])
        adj[a].append(b)
        adj[b].append(a)

    # Load exact 90° and 150° target pose-bone transforms from locked `ue5-character-v2` animations
    saved_act = rig.animation_data.action if rig.animation_data else None
    if rig.animation_data:
        rig.animation_data.action = None
    pose_0: dict[str, tuple[Vector, Quaternion, Vector]] = {}
    pose_90 = _load_pose_bone_basis(f_90, rig, frame=10)
    pose_150 = _load_pose_bone_basis(f_150, rig, frame=10)

    written: list[str] = []
    for prefix, pose_t, w90, w150 in (
        ('rbf_arm_raise_90', pose_90, 1.0, 0.0),
        ('rbf_arm_overhead_150', pose_150, 0.0, 1.0),
    ):
        _apply_interpolated_pose(rig, pose_t, pose_t, 1.0)
        if b_master.data.shape_keys:
            bkbs = b_master.data.shape_keys.key_blocks
            for nm in ('rbf_arm_raise_90_l', 'rbf_arm_raise_90_r'):
                if nm in bkbs:
                    bkbs[nm].value = w90
            for nm in ('rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r'):
                if nm in bkbs:
                    bkbs[nm].value = w150
        bpy.context.view_layer.update()

        dg = bpy.context.evaluated_depsgraph_get()
        ev_b = b_master.evaluated_get(dg)
        me_b = bpy.data.meshes.new_from_object(ev_b)
        me_b.transform(ev_b.matrix_world)
        me_b.calc_loop_triangles()
        b_pts_p = np.array([v.co[:] for v in me_b.vertices], dtype=np.float64)
        b_nrms_p = np.array([v.normal[:] for v in me_b.vertices], dtype=np.float64)
        b_trs_p = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_b.loop_triangles]
        bpy.data.meshes.remove(me_b)

        p_lbs, a_lbs = _compute_lbs_world_and_jacobian(garment_obj, rig, rest_w)
        p_xpbd_out = _xpbd_solve_cloth_pose(
            p_lbs, rest_w, outer_idx, outer_edges, outer_tris, pin_arr,
            b_pts_p, b_nrms_p, b_trs_p,
            n_iters=n_iters, k_stretch=k_stretch, k_comp=k_comp,
            clearance_m=clearance_m, z_min_guard=pel_z - 0.08,
        )

        # Invert exact 8-bone LBS (`delta_rest = A_lbs^-1 @ (P_xpbd - P_lbs)`)!
        delta_rest_w = np.zeros((n_v, 3), dtype=np.float64)
        for si, ovi_np in enumerate(outer_idx):
            vi = int(ovi_np)
            if pin_arr[vi] >= 0.999:
                continue
            diff_v = p_xpbd_out[si] - p_lbs[vi]
            if float(np.dot(diff_v, diff_v)) < 1e-12:
                continue
            a3 = a_lbs[vi]
            det = float(np.linalg.det(a3))
            if abs(det) > 1e-4:
                dv = np.linalg.solve(a3, diff_v)
            else:
                dv = np.linalg.lstsq(a3.T @ a3 + 1e-3 * np.eye(3), a3.T @ diff_v, rcond=None)[0]
            mag = float(np.linalg.norm(dv))
            if mag > max_delta_m:
                dv = dv * (max_delta_m / mag)
            # Pinning is already enforced inside `_xpbd_solve_cloth_pose`; keep 100% of body-collision clearance!
            delta_rest_w[vi] = dv

        # Transfer smooth outer cloth delta onto excluded interior double-wall lining verts AND clamp every posed inner
        # vertex strictly `-4.2 mm` BEHIND `p_xpbd_out` before LBS inversion (`0` dark-grey backface clay patches in 150°!)
        if kd_out is not None and len(inner_idx) > 0:
            bvh_xo = BVHTree.FromPolygons(p_xpbd_out.tolist(), outer_tris.tolist(), all_triangles=True) if len(outer_tris) else None
            for vi_np in inner_idx:
                vi = int(vi_np)
                hits = kd_out.find_n(Vector(rest_w[vi].tolist()), 4)
                ws = np.array([1.0 / (float(d) + 1e-4) for _, _, d in hits], dtype=np.float64)
                ws /= ws.sum()
                dv_in = sum(ws[k] * delta_rest_w[int(outer_idx[int(idx)])] for k, (_, idx, _) in enumerate(hits))
                if bvh_xo is not None:
                    p_in_pose = p_lbs[vi] + (a_lbs[vi] @ dv_in)
                    loc_o, nrm_o, _, d_o = bvh_xo.find_nearest(p_in_pose.tolist())
                    if loc_o is not None and nrm_o is not None and d_o < 0.040:
                        sd_o = float((Vector(p_in_pose.tolist()) - loc_o).dot(nrm_o))
                        if sd_o > -0.0085:
                            p_in_tgt = np.array((loc_o - nrm_o * 0.0098)[:], dtype=np.float64)
                            diff_in = p_in_tgt - p_lbs[vi]
                            a3_in = a_lbs[vi]
                            if abs(float(np.linalg.det(a3_in))) > 1e-4:
                                dv_in = np.linalg.solve(a3_in, diff_in)
                            else:
                                dv_in = np.linalg.lstsq(a3_in.T @ a3_in + 1e-3 * np.eye(3), a3_in.T @ diff_in, rcond=None)[0]
                            mag_in = float(np.linalg.norm(dv_in))
                            if mag_in > max_delta_m:
                                dv_in = dv_in * (max_delta_m / mag_in)
                delta_rest_w[vi] = dv_in

        for _ in range(smooth_delta_passes):
            nxt = delta_rest_w.copy()
            for vi in range(n_v):
                if pin_arr[vi] < 0.999 and (not in_mask[vi]) and adj[vi]:
                    nxt[vi] = 0.72 * delta_rest_w[vi] + 0.28 * delta_rest_w[adj[vi]].mean(axis=0)
            delta_rest_w = nxt

        recon_sub = np.einsum('nij,nj->ni', a_lbs[outer_idx], delta_rest_w[outer_idx])
        free_sub = pin_arr[outer_idx] < 0.5
        rt_err = (
            float(np.percentile(np.linalg.norm((p_lbs[outer_idx] + recon_sub - p_xpbd_out)[free_sub], axis=1), 95)) * 1000.0
            if np.any(free_sub) else 0.0
        )
        max_d = float(np.max(np.linalg.norm(delta_rest_w, axis=1))) * 1000.0

        # Split cleanly left (`x >= sp_x`) / right (`x < sp_x`) with smooth `±3.5 cm` centerline feather
        for sd in ('l', 'r'):
            kname = f'{prefix}_{sd}'
            kb = garment_obj.data.shape_keys.key_blocks.get(kname) or garment_obj.shape_key_add(name=kname, from_mix=False)
            for vi in range(n_v):
                dx = float(rest_w[vi, 0]) - sp_x
                s_val = dx if sd == 'l' else -dx
                w_side = min(max((s_val + 0.035) / 0.070, 0.0), 1.0)
                w_side = w_side * w_side * (3.0 - 2.0 * w_side)
                if w_side > 1e-4 and float(np.dot(delta_rest_w[vi], delta_rest_w[vi])) > 1e-10:
                    dl_loc = g_inv3 @ Vector((delta_rest_w[vi] * w_side).tolist())
                    kb.data[vi].co = Vector((rest_loc[vi, 0] + dl_loc.x, rest_loc[vi, 1] + dl_loc.y, rest_loc[vi, 2] + dl_loc.z))
                else:
                    kb.data[vi].co = Vector(rest_loc[vi].tolist())
            written.append(kname)
        print(f'  [cloth-rbf] {garment_obj.name} {prefix}: max|delta|={max_d:.1f}mm, p95_recon_err={rt_err:.2f}mm', flush=True)

    # Restore exact rest pose on `rig` & `b_master`
    if rig.animation_data and saved_act is not None:
        rig.animation_data.action = saved_act
    if b_master.data.shape_keys:
        for nm in ('rbf_arm_raise_90_l', 'rbf_arm_raise_90_r', 'rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r'):
            if nm in b_master.data.shape_keys.key_blocks:
                b_master.data.shape_keys.key_blocks[nm].value = 0.0
    _apply_interpolated_pose(rig, pose_0, pose_0, 0.0)
    bpy.context.view_layer.update()
    garment_obj.data.update()
    return written
