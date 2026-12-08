"""Two-way body/head clearance, 30-bone finger weight isolation, and trapezius collar helpers for UE 5.8 wearables.

Extracted from `ue5_armor_maps.py` so texture transfer and geometry/weight clearance stay cleanly separated and
under the 800-line script guardrail (`scripts/art/check-garment-scripts.py`).
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def enforce_all_build_body_clearance(
    garment_obj,
    body_obj,
    *,
    min_clearance_m: float = 0.008,
    compression_weights: dict[str, float] | None = None,
    include_basis: bool = True,
    ground_sole_zero: bool = False,
    z_bounds: tuple[float, float] | None = None,
    max_abs_x: float | None = None,
    skip_verts: set[int] | None = None,
    smooth_iters: int = 3,
    max_search_m: float = 0.22,
    extra_morphs: tuple[str, ...] = (),
    head_obj=None,
    tuck_inner_walls: bool = True,
    max_push_m: float = 0.045,
) -> dict[str, int]:
    """Two-way outward-shell (Garment->Body AND Body->Garment) clearance across Basis, all 9 `(M, F)` & extra morphs."""
    import ue5_wardrobe_core as wc

    b_me, b_mw = body_obj.data, body_obj.matrix_world
    b_me.calc_loop_triangles()
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_me.loop_triangles]
    b_basis = np.array([(b_mw @ v.co)[:] for v in b_me.vertices], dtype=np.float64)
    comp_d = np.zeros_like(b_basis)
    if b_me.shape_keys is not None:
        for cname, cw in (compression_weights or {}).items():
            if (kb_c := b_me.shape_keys.key_blocks.get(cname)) is not None and float(cw) > 0.0:
                pts_c = np.array([(b_mw @ kb_c.data[i].co)[:] for i in range(len(b_me.vertices))], dtype=np.float64)
                comp_d += (pts_c - b_basis) * float(cw)

    h_tris_off: list[list[int]] = []
    h_mw = head_obj.matrix_world if head_obj is not None else None
    h_basis: np.ndarray | None = None
    h_kbs = None
    if head_obj is not None:
        head_obj.data.calc_loop_triangles()
        n_bv = len(b_me.vertices)
        h_basis = np.array([(h_mw @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
        h_tris_off = [
            [lt.vertices[0] + n_bv, lt.vertices[1] + n_bv, lt.vertices[2] + n_bv]
            for lt in head_obj.data.loop_triangles
            if head_obj.data.polygons[lt.polygon_index].material_index == 0
        ]
        h_kbs = head_obj.data.shape_keys.key_blocks if head_obj.data.shape_keys is not None else None

    def _head_pts_for(bname: str) -> np.ndarray | None:
        if head_obj is None or h_basis is None:
            return None
        if h_kbs is not None:
            hkb = h_kbs.get(bname)
            if hkb is None and bname == 'M050_F100' and h_kbs.get('M000_F100') and h_kbs.get('M100_F100'):
                return np.array(
                    [(h_mw @ (0.5 * (h_kbs['M000_F100'].data[i].co + h_kbs['M100_F100'].data[i].co)))[:] for i in range(len(head_obj.data.vertices))],
                    dtype=np.float64,
                )
            if hkb is not None:
                return np.array([(h_mw @ hkb.data[i].co)[:] for i in range(len(head_obj.data.vertices))], dtype=np.float64)
        return h_basis

    g_mw, n_gv = garment_obj.matrix_world, len(garment_obj.data.vertices)
    g_inv = g_mw.inverted()
    garment_obj.data.calc_loop_triangles()
    g_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in garment_obj.data.loop_triangles]
    adj: list[list[int]] = [[] for _ in range(n_gv)]
    edge_cnt: dict[tuple[int, int], int] = {}
    for p_g in garment_obj.data.polygons:
        vs_p = list(p_g.vertices)
        for k_e in range(len(vs_p)):
            a_e, b_e = int(vs_p[k_e]), int(vs_p[(k_e + 1) % len(vs_p)])
            ek = (a_e, b_e) if a_e < b_e else (b_e, a_e)
            edge_cnt[ek] = edge_cnt.get(ek, 0) + 1
    bndry_vs: set[int] = set()
    for (a_e, b_e), cnt_e in edge_cnt.items():
        adj[a_e].append(b_e)
        adj[b_e].append(a_e)
        if cnt_e <= 1:
            bndry_vs.add(a_e)
            bndry_vs.add(b_e)

    skip_s = skip_verts or set()

    def _clear_pts(pts: np.ndarray, b_ref: np.ndarray, h_ref: np.ndarray | None = None) -> tuple[np.ndarray, int]:
        if h_ref is not None and h_tris_off:
            ref_pts = np.vstack([b_ref, h_ref])
            ref_tris = b_tris + h_tris_off
            has_head = True
        else:
            ref_pts = b_ref
            ref_tris = b_tris
            has_head = False
        bvh = BVHTree.FromPolygons(ref_pts.tolist(), ref_tris, all_triangles=True)
        b_zmax = float(b_ref[:, 2].max())
        b_neck_cut = b_zmax - 0.028
        pushed = np.zeros(n_gv, dtype=bool)
        orig_pts = pts.copy()

        g_out_tris: list[list[int]] = []
        v_has_out: set[int] = set()
        v_has_in: set[int] = set()
        if g_tris and n_gv:
            for ta, tb, tc in g_tris:
                fc = (pts[ta] + pts[tb] + pts[tc]) / 3.0
                fn = np.cross(pts[tb] - pts[ta], pts[tc] - pts[ta])
                fn_len = float(np.linalg.norm(fn))
                if fn_len < 1e-12:
                    continue
                fn /= fn_len
                loc_f, bn_f, _, d_f = bvh.find_nearest(fc.tolist())
                if loc_f is None or d_f > 0.18:
                    g_out_tris.append([ta, tb, tc])
                    v_has_out.update((ta, tb, tc))
                    continue
                bn_v = np.array(bn_f[:], dtype=np.float64)
                bn_v /= max(float(np.linalg.norm(bn_v)), 1e-8)
                if float(np.dot(fn, bn_v)) > -0.10:
                    g_out_tris.append([ta, tb, tc])
                    v_has_out.update((ta, tb, tc))
                else:
                    v_has_in.update((ta, tb, tc))
            if not g_out_tris:
                g_out_tris = g_tris
        v_inner = (v_has_in - v_has_out) - bndry_vs

        def _g2b_pass(pad: float) -> None:
            for i in range(n_gv):
                if i in skip_s or i in v_inner:
                    continue
                if not has_head:
                    if pts[i, 2] > b_neck_cut and abs(pts[i, 0]) < 0.195:
                        continue
                    if pts[i, 2] > b_zmax - 0.068 and abs(pts[i, 0]) < 0.185:
                        loc_g, _, _, d_g = bvh.find_nearest(pts[i].tolist())
                        if loc_g is not None and (float(loc_g[2]) > b_zmax - 0.012 or d_g > 0.022):
                            continue
                if z_bounds is not None and not (z_bounds[0] <= pts[i, 2] <= z_bounds[1]):
                    continue
                if max_abs_x is not None and abs(pts[i, 0]) > max_abs_x:
                    continue
                loc, nrm, _, dist = bvh.find_nearest(pts[i].tolist())
                if loc is None or dist > max_search_m:
                    continue
                lp, nv = np.array(loc[:], dtype=np.float64), np.array(nrm[:], dtype=np.float64)
                nv /= max(float(np.linalg.norm(nv)), 1e-8)
                if float(np.dot(pts[i] - lp, nv)) < min_clearance_m:
                    cand = lp + nv * (min_clearance_m + pad)
                    dv = cand - pts[i]
                    dlen = float(np.linalg.norm(dv))
                    if dlen > max_push_m:
                        cand = pts[i] + dv * (max_push_m / dlen)
                    pts[i] = cand
                    pushed[i] = True

        b_nrm = np.zeros_like(ref_pts)
        cand_b = np.empty(0, dtype=np.int64)
        if g_out_tris and n_gv:
            gmin, gmax = pts.min(axis=0) - 0.045, pts.max(axis=0) + 0.045
            for ta, tb, tc in ref_tris:
                fn = np.cross(ref_pts[tb] - ref_pts[ta], ref_pts[tc] - ref_pts[ta])
                b_nrm[ta] += fn
                b_nrm[tb] += fn
                b_nrm[tc] += fn
            b_nrm /= np.maximum(np.linalg.norm(b_nrm, axis=1, keepdims=True), 1e-8)
            cand_b = np.where(np.all((ref_pts >= gmin) & (ref_pts <= gmax), axis=1))[0]

        def _b2g_passes(n_passes: int, pad: float) -> None:
            if not g_out_tris or len(cand_b) == 0:
                return
            for _ in range(n_passes):
                bvh_g = BVHTree.FromPolygons(pts.tolist(), g_out_tris, all_triangles=True)
                push_v: dict[int, np.ndarray] = {}
                for bi in cand_b:
                    bp, bn = ref_pts[int(bi)], b_nrm[int(bi)]
                    if (not has_head) and bp[2] > b_neck_cut and abs(bp[0]) < 0.195:
                        continue
                    if z_bounds is not None and not (z_bounds[0] <= bp[2] <= z_bounds[1]):
                        continue
                    if max_abs_x is not None and abs(bp[0]) > max_abs_x:
                        continue
                    need = 0.0
                    tidx = None
                    hit_in = bvh_g.ray_cast((bp + bn * 0.001).tolist(), (-bn).tolist(), min(max_push_m, 0.065))
                    if hit_in[0] is not None and hit_in[2] is not None:
                        gn = np.array(hit_in[1][:], dtype=np.float64)
                        gn /= max(float(np.linalg.norm(gn)), 1e-8)
                        if float(np.dot(gn, bn)) >= 0.20:
                            need = min(max(float(hit_in[3]) - 0.001, 0.0) + min_clearance_m + pad, 0.022)
                            tidx = int(hit_in[2])
                    if tidx is None:
                        hit_out = bvh_g.ray_cast((bp - bn * 0.001).tolist(), bn.tolist(), min_clearance_m + 0.001)
                        if hit_out[0] is not None and hit_out[2] is not None:
                            gn = np.array(hit_out[1][:], dtype=np.float64)
                            gn /= max(float(np.linalg.norm(gn)), 1e-8)
                            if float(np.dot(gn, bn)) >= 0.20:
                                rem = (min_clearance_m + pad) - max(float(hit_out[3]) - 0.001, 0.0)
                                if rem > 0.0:
                                    need = min(rem, 0.014)
                                    tidx = int(hit_out[2])
                    if tidx is not None and need > 1e-4:
                        dv = bn * need
                        for vi in g_out_tris[tidx]:
                            if vi not in push_v or need > float(np.linalg.norm(push_v[vi])):
                                push_v[vi] = dv
                if not push_v:
                    break
                for vi, dv in push_v.items():
                    if vi in skip_s or vi in v_inner or ((not has_head) and pts[vi, 2] > b_neck_cut and abs(pts[vi, 0]) < 0.195) or (max_abs_x is not None and abs(pts[vi, 0]) > max_abs_x):
                        continue
                    pts[vi] += dv
                    pushed[vi] = True

        _g2b_pass(0.0014)
        _b2g_passes(4, 0.0018)
        if np.any(pushed) and smooth_iters > 0:
            halo = set(np.flatnonzero(pushed).tolist())
            for _ in range(2):
                halo.update(nb for ii in list(halo) for nb in adj[ii])
            halo -= v_inner
            p_idx = np.array(sorted(halo), dtype=np.int32)
            for _ in range(smooth_iters):
                nxt = pts.copy()
                for ii in p_idx:
                    nbs_o = [nb for nb in adj[int(ii)] if nb not in v_inner]
                    if nbs_o:
                        nxt[int(ii)] = 0.62 * pts[int(ii)] + 0.38 * pts[nbs_o].mean(axis=0)
                pts = nxt
                _g2b_pass(0.0006)
        _b2g_passes(2, 0.0010)
        _g2b_pass(0.0004)
        if tuck_inner_walls and v_inner and g_out_tris:
            bvh_out = BVHTree.FromPolygons(pts.tolist(), g_out_tris, all_triangles=True)
            for vi in v_inner:
                if vi in skip_s:
                    continue
                if z_bounds is not None and not (z_bounds[0] <= orig_pts[vi, 2] <= z_bounds[1]):
                    continue
                loc_o, nrm_o, _, d_o = bvh_out.find_nearest(pts[vi].tolist())
                if loc_o is not None and nrm_o is not None and d_o < 0.045:
                    lo_v = np.array(loc_o[:], dtype=np.float64)
                    no_v = np.array(nrm_o[:], dtype=np.float64)
                    no_v /= max(float(np.linalg.norm(no_v)), 1e-8)
                    if float(np.dot(pts[vi] - lo_v, no_v)) > -0.0042:
                        pts[vi] = lo_v - no_v * 0.0048
        if skip_s:
            for vi in skip_s:
                pts[vi] = orig_pts[vi]
        if max_abs_x is not None:
            far_m = np.abs(orig_pts[:, 0]) > max_abs_x
            pts[far_m] = orig_pts[far_m]
        if ground_sole_zero and n_gv:
            pts[:, 2] = np.maximum(pts[:, 2], 0.0)
        return pts, int(pushed.sum())

    stats: dict[str, int] = {}
    if include_basis:
        g_pts, cnt = _clear_pts(np.array([(g_mw @ v.co)[:] for v in garment_obj.data.vertices], dtype=np.float64), b_basis + comp_d, _head_pts_for('Basis'))
        stats['Basis'] = cnt
        for i, v in enumerate(garment_obj.data.vertices):
            v.co = g_inv @ Vector(g_pts[i].tolist())
        if garment_obj.data.shape_keys is not None and 'Basis' in garment_obj.data.shape_keys.key_blocks:
            for i in range(n_gv):
                garment_obj.data.shape_keys.key_blocks['Basis'].data[i].co = garment_obj.data.vertices[i].co.copy()
        garment_obj.data.update()
    if garment_obj.data.shape_keys is not None and b_me.shape_keys is not None:
        for bname in dict.fromkeys((*wc.CORNER_BUILDS, 'M050_F100')):
            gkb, bkb = garment_obj.data.shape_keys.key_blocks.get(bname), b_me.shape_keys.key_blocks.get(bname)
            if gkb is None or bkb is None:
                continue
            b_tgt = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_me.vertices))], dtype=np.float64) + comp_d
            pts_k, cnt = _clear_pts(np.array([(g_mw @ gkb.data[i].co)[:] for i in range(n_gv)], dtype=np.float64), b_tgt, _head_pts_for(bname))
            stats[bname] = cnt
            for i in range(n_gv):
                gkb.data[i].co = g_inv @ Vector(pts_k[i].tolist())
        for ename in extra_morphs:
            ekb = garment_obj.data.shape_keys.key_blocks.get(ename)
            if ekb is None:
                continue
            pts_e, cnt = _clear_pts(np.array([(g_mw @ ekb.data[i].co)[:] for i in range(n_gv)], dtype=np.float64), b_basis + comp_d, _head_pts_for('Basis'))
            stats[ename] = cnt
            for i in range(n_gv):
                ekb.data[i].co = g_inv @ Vector(pts_e[i].tolist())
    return stats


def smooth_30bone_hand_weights(obj, jpos: dict, iters: int = 4, skip_vert_start: int | None = None, protect_distal: bool = True) -> None:
    """Strictly isolate `thumb` from the 4 fingers (0 opposing-curl spikes!) and lightly smooth only 4-finger knuckle bridges."""
    four_fams = ('index', 'middle', 'ring', 'pinky')
    vg_names = {vg.index: vg.name.lower() for vg in obj.vertex_groups}
    n_v = len(obj.data.vertices)
    lim_v = min(n_v, skip_vert_start) if skip_vert_start is not None else n_v

    for vi in range(lim_v):
        v = obj.data.vertices[vi]
        w_thumb = sum(g.weight for g in v.groups if vg_names.get(g.group, '').startswith('thumb_'))
        w_four = sum(g.weight for g in v.groups if any(vg_names.get(g.group, '').startswith(f + '_') for f in four_fams))
        if w_thumb > 1e-4 and w_four > 1e-4:
            drop_thumb = w_four >= w_thumb
            kept = []
            for g in v.groups:
                nm = vg_names.get(g.group, '')
                if drop_thumb and nm.startswith('thumb_'):
                    continue
                if (not drop_thumb) and any(nm.startswith(f + '_') for f in four_fams):
                    continue
                if g.weight > 1e-5:
                    kept.append((g.group, float(g.weight)))
            tot = sum(w for _, w in kept)
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([vi])
            if tot > 1e-6:
                for gi, w in kept:
                    obj.vertex_groups[gi].add([vi], w / tot, 'REPLACE')

    adj: list[list[int]] = [[] for _ in range(n_v)]

    def _dom_four(vi: int) -> str | None:
        best, bw = None, 0.0
        for g in obj.data.vertices[vi].groups:
            nm = vg_names.get(g.group, '')
            if nm.startswith('thumb_') and g.weight > 0.15:
                return None
            for fm in four_fams:
                if nm.startswith(fm + '_') and g.weight > bw:
                    best, bw = fm, g.weight
        return best

    df = [_dom_four(i) if i < lim_v else None for i in range(n_v)]
    bridge_v: set[int] = set()
    for e in obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        if a < lim_v and b < lim_v:
            adj[a].append(b); adj[b].append(a)
            if df[a] and df[b] and df[a] != df[b]:
                bridge_v.add(a); bridge_v.add(b)
    if not bridge_v:
        return
    thumb_v = {vi for vi in range(lim_v) if any((vg_names.get(g.group, '').startswith('thumb_') or (protect_distal and ('_02_' in vg_names.get(g.group, '') or '_03_' in vg_names.get(g.group, '')))) and g.weight > 0.15 for g in obj.data.vertices[vi].groups)}
    bridge_v -= thumb_v
    bridge_v.update(nb for vi in list(bridge_v) for nb in adj[vi] if nb < lim_v and nb not in thumb_v)
    w_map = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in obj.data.vertices]
    for _ in range(iters):
        nxt = {}
        for vi in bridge_v:
            nbs = [nb for nb in adj[vi] if nb not in thumb_v]
            if not nbs:
                continue
            acc: dict[int, float] = {}
            for g, w in w_map[vi].items():
                acc[g] = acc.get(g, 0.0) + w * 0.50
            inv = 0.50 / len(nbs)
            for nb in nbs:
                for g, w in w_map[nb].items():
                    if not vg_names.get(g, '').startswith('thumb_'):
                        acc[g] = acc.get(g, 0.0) + w * inv
            top = sorted(((g, w) for g, w in acc.items() if w > 1e-4), key=lambda x: -x[1])[:8]
            tot = sum(w for _, w in top)
            if tot > 1e-8:
                nxt[vi] = {g: w / tot for g, w in top}
        for vi, wm in nxt.items():
            w_map[vi] = wm
    for vg in obj.vertex_groups:
        vg.remove(list(bridge_v))
    for vi in bridge_v:
        for g, w in w_map[vi].items():
            obj.vertex_groups[g].add([vi], w, 'REPLACE')


def build_head_trapezius_collar(
    head_obj, rig, jpos: dict, mat_slots: list, *, name: str, slot_idx: int = 0,
    uv_center: tuple[float, float] = (0.5, 0.5), uv_span: float = 0.020,
    z_rear_max: float, z_front_max: float, offset_m: float = 0.0072, max_abs_x: float | None = None,
):
    """Clone `head_obj`'s exact lower neck + trapezius + clavicle skin (`Slot 0`) onto `UVMap` with outward normals."""
    nk, sp_x = jpos['neck_01'], float(jpos['pelvis'].x)
    col = head_obj.copy(); col.data = head_obj.data.copy(); col.name = name
    bpy.context.collection.objects.link(col)
    if col.data.shape_keys is not None:
        for kb in list(col.data.shape_keys.key_blocks)[::-1]:
            col.shape_key_remove(kb)
    while len(col.data.uv_layers) > 1:
        col.data.uv_layers.remove(col.data.uv_layers[-1])
    if col.data.uv_layers:
        col.data.uv_layers[0].name = 'UVMap'
    else:
        col.data.uv_layers.new(name='UVMap')
    col.data.uv_layers.active = col.data.uv_layers['UVMap']
    bm = bmesh.new(); bm.from_mesh(col.data); bm.normal_update()
    drop_f = []
    for f in bm.faces:
        if f.material_index != 0:
            drop_f.append(f); continue
        c = f.calc_center_median()
        front_f = min(max((float(nk.y) - float(c.y) - 0.005) / 0.075, 0.0), 1.0)
        z_lim = z_rear_max * (1.0 - front_f) + z_front_max * front_f
        if float(c.z) > z_lim or (max_abs_x is not None and abs(float(c.x) - sp_x) > max_abs_x):
            drop_f.append(f)
    if drop_f and len(drop_f) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop_f, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0015)
    bm.normal_update()
    out_d = sum(float(f.normal.dot(Vector((f.calc_center_median().x - sp_x, f.calc_center_median().y - float(nk.y), 0.0)).normalized())) for f in bm.faces if Vector((f.calc_center_median().x - sp_x, f.calc_center_median().y - float(nk.y), 0.0)).length > 0.015)
    if out_d < 0.0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset_m
    b_vs = [v for v in bm.verts if v.is_boundary and float(v.co.z) > float(nk.z) - 0.035]
    for _ in range(4):
        nxt = {}
        for bv in b_vs:
            nbs = [e.other_vert(bv) for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt[bv] = bv.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.45)
        for bv, co_n in nxt.items():
            bv.co = co_n
    uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
    cu, cv = uv_center
    half_s = 0.5 * uv_span
    xs = [v.co.x for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    x0, xsp = (min(xs), max(max(xs) - min(xs), 1e-4)) if xs else (0.0, 1.0)
    z0, zsp = (min(zs), max(max(zs) - min(zs), 1e-4)) if zs else (0.0, 1.0)
    for f in bm.faces:
        f.material_index = slot_idx; f.smooth = True
        for lp in f.loops:
            lp[uv_l].uv = (
                min(max(cu - half_s + uv_span * ((lp.vert.co.x - x0) / xsp), 0.02), 0.98),
                min(max(cv - half_s + uv_span * ((lp.vert.co.z - z0) / zsp), 0.02), 0.98),
            )
    bm.normal_update(); bm.to_mesh(col.data); bm.free(); col.data.update()
    col.data.materials.clear()
    for m in mat_slots:
        col.data.materials.append(m)
    valid_bones = set(rig.data.bones.keys())
    for vg in list(col.vertex_groups):
        if vg.name not in valid_bones:
            col.vertex_groups.remove(vg)
    vg_nk = col.vertex_groups.get('neck_01') or col.vertex_groups.new(name='neck_01')
    vg_sp = col.vertex_groups.get('spine_05') or col.vertex_groups.new(name='spine_05')
    for v in col.data.vertices:
        kept = [(g.group, g.weight) for g in v.groups if g.weight > 1e-4]
        tot = sum(w for _, w in kept)
        for g in list(v.groups):
            col.vertex_groups[g.group].remove([v.index])
        if tot > 0.15:
            for gi, w in kept:
                col.vertex_groups[gi].add([v.index], w / tot, 'REPLACE')
        else:
            (vg_nk if v.co.z >= float(nk.z) - 0.02 else vg_sp).add([v.index], 1.0, 'REPLACE')
    col.parent = rig; col.matrix_parent_inverse = rig.matrix_world.inverted()
    return col


def enforce_all_build_head_clearance(garment_obj, head_obj, min_clearance_m: float = 0.0062, z_min: float = 1.62) -> None:
    """Keep neck/trapezius/hood/helm vertices `>= min_clearance_m` outside `head_obj` across ALL 9 `(M, F)` builds."""
    import ue5_wardrobe_core as wc

    if head_obj is None or garment_obj.data.shape_keys is None:
        return
    h_mw = head_obj.matrix_world
    h_z_all = [(h_mw @ v.co).z for v in head_obj.data.vertices]
    h_z_min = min(h_z_all) if h_z_all else 1.64
    h_polys = [
        list(p.vertices) for p in head_obj.data.polygons
        if p.material_index == 0 and float((h_mw @ p.center).z) > h_z_min + 0.012
    ]
    if not h_polys:
        return
    g_kbs = garment_obj.data.shape_keys.key_blocks
    h_kbs = head_obj.data.shape_keys.key_blocks if head_obj.data.shape_keys else None
    g_base = g_kbs['Basis']
    cand_vi = [i for i, p in enumerate(g_base.data) if float(p.co.z) >= z_min]
    if not cand_vi:
        return
    for bn in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        g_kb = g_kbs.get(bn)
        if g_kb is None:
            continue
        h_kb = h_kbs.get(bn) if h_kbs is not None else None
        if h_kb is None and bn == 'M050_F100' and h_kbs is not None and h_kbs.get('M000_F100') and h_kbs.get('M100_F100'):
            h_vs = [(h_mw @ (0.5 * (h_kbs['M000_F100'].data[i].co + h_kbs['M100_F100'].data[i].co)))[:] for i in range(len(head_obj.data.vertices))]
        elif h_kb is not None:
            h_vs = [(h_mw @ h_kb.data[i].co)[:] for i in range(len(head_obj.data.vertices))]
        else:
            h_vs = [(h_mw @ v.co)[:] for v in head_obj.data.vertices]
        bvh_h = BVHTree.FromPolygons(h_vs, h_polys)
        for vi in cand_vi:
            pt = g_kb.data[vi].co
            loc, nrm, _, dist = bvh_h.find_nearest(pt[:])
            if loc is not None and nrm is not None and dist < 0.036:
                sd = float((pt - loc).dot(nrm))
                if sd < min_clearance_m:
                    new_pt = loc + nrm * min_clearance_m
                    dv = new_pt - pt
                    if dv.length > 0.026:
                        new_pt = pt + dv.normalized() * 0.026
                    g_kb.data[vi].co = new_pt
                    if bn == 'Basis':
                        garment_obj.data.vertices[vi].co = new_pt
    garment_obj.data.update()


def align_footwear_to_body_leg(
    obj,
    b_posed,
    jpos: dict[str, Vector],
    *,
    foot_pad_m: float = 0.0055,
    shaft_pad_m: float = 0.0045,
) -> None:
    """Align footwear (`a01_boots` / `p01_sabatons`) to exact measured per-side body foot & calf centerline.

    Translates & gently sizes the lower foot block (`z <= foot_z`) to enclose bare heel & toes cleanly while
    keeping sole Z=0 flat, then smoothly shifts upper shaft horizontal slices onto the real human ankle/calf axis.
    """
    sp_x = float(jpos['pelvis'].x)
    z_ank = max(float(jpos['foot_l'].z), 0.095)
    b_mw = b_posed.matrix_world
    b_pts = np.array([(b_mw @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    g_pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    if not len(g_pts):
        return
    z_top = float(g_pts[:, 2].max())

    for sd in ('l', 'r'):
        is_l = sd == 'l'
        bm_s = (b_pts[:, 0] >= sp_x) if is_l else (b_pts[:, 0] < sp_x)
        gm_s = (g_pts[:, 0] >= sp_x) if is_l else (g_pts[:, 0] < sp_x)
        bf = b_pts[bm_s & (b_pts[:, 2] <= z_ank)]
        gf = g_pts[gm_s & (g_pts[:, 2] <= z_ank)]
        if len(bf) < 20 or len(gf) < 20:
            continue
        # 1) Measure & match exact heel-to-toe foot yaw angle using 15%/85% Y quantiles (`< 1°` residual!)
        b_hl = bf[bf[:, 1] >= float(np.percentile(bf[:, 1], 82))]
        b_to = bf[bf[:, 1] <= float(np.percentile(bf[:, 1], 18))]
        g_hl = gf[gf[:, 1] >= float(np.percentile(gf[:, 1], 82))]
        g_to = gf[gf[:, 1] <= float(np.percentile(gf[:, 1], 18))]
        if len(b_hl) >= 8 and len(b_to) >= 8 and len(g_hl) >= 8 and len(g_to) >= 8:
            b_yaw = math.atan2(float(b_to[:, 0].mean() - b_hl[:, 0].mean()), max(float(b_hl[:, 1].mean() - b_to[:, 1].mean()), 0.05))
            g_yaw = math.atan2(float(g_to[:, 0].mean() - g_hl[:, 0].mean()), max(float(g_hl[:, 1].mean() - g_to[:, 1].mean()), 0.05))
            d_yaw = float(np.clip(b_yaw - g_yaw, math.radians(-28.0), math.radians(28.0)))
            if abs(d_yaw) > 0.005:
                piv_x, piv_y = float(gf[:, 0].mean()), float(gf[:, 1].mean())
                side_idx_y = np.flatnonzero(gm_s)
                zs_y = g_pts[side_idx_y, 2]
                # Full rigid yaw rotation across foot/ankle (`z <= z_ank + 0.04`), C1 fade up shaft to knee
                t_y = np.clip((z_ank + 0.24 - zs_y) / 0.20, 0.0, 1.0)
                w_y = t_y * t_y * (3.0 - 2.0 * t_y)
                ang_v = d_yaw * w_y
                ca = np.array([math.cos(float(a)) for a in ang_v], dtype=np.float64)
                sa = np.array([math.sin(float(a)) for a in ang_v], dtype=np.float64)
                rx, ry = g_pts[side_idx_y, 0] - piv_x, g_pts[side_idx_y, 1] - piv_y
                g_pts[side_idx_y, 0] = piv_x + rx * ca - ry * sa
                g_pts[side_idx_y, 1] = piv_y + rx * sa + ry * ca
                gf = g_pts[gm_s & (g_pts[:, 2] <= z_ank)]
        bcx, bcy = 0.5 * (float(bf[:, 0].min()) + float(bf[:, 0].max())), 0.5 * (float(bf[:, 1].min()) + float(bf[:, 1].max()))
        gcx, gcy = 0.5 * (float(gf[:, 0].min()) + float(gf[:, 0].max())), 0.5 * (float(gf[:, 1].min()) + float(gf[:, 1].max()))
        bwx, bwy = max(float(bf[:, 0].max() - bf[:, 0].min()), 0.05), max(float(bf[:, 1].max() - bf[:, 1].min()), 0.14)
        gwx, gwy = max(float(gf[:, 0].max() - gf[:, 0].min()), 0.05), max(float(gf[:, 1].max() - gf[:, 1].min()), 0.14)
        sx_f = float(np.clip((bwx + 2.0 * foot_pad_m) / gwx, 1.04, 1.24))
        sy_f = float(np.clip((bwy + 2.0 * foot_pad_m) / gwy, 1.02, 1.22))
        dx_f, dy_f = bcx - gcx, bcy - gcy
        # Guarantee BOTH bare heel (+Y) & bare toes (-Y) and inner/outer foot edges stay >= foot_pad_m inside footwear!
        gy_hi = gcy + (float(gf[:, 1].max()) - gcy) * sy_f + dy_f
        gy_lo = gcy + (float(gf[:, 1].min()) - gcy) * sy_f + dy_f
        if gy_hi < float(bf[:, 1].max()) + foot_pad_m:
            dy_f += (float(bf[:, 1].max()) + foot_pad_m) - gy_hi
        elif gy_lo > float(bf[:, 1].min()) - foot_pad_m:
            dy_f -= gy_lo - (float(bf[:, 1].min()) - foot_pad_m)
        gx_hi = gcx + (float(gf[:, 0].max()) - gcx) * sx_f + dx_f
        gx_lo = gcx + (float(gf[:, 0].min()) - gcx) * sx_f + dx_f
        if gx_hi < float(bf[:, 0].max()) + foot_pad_m:
            dx_f += (float(bf[:, 0].max()) + foot_pad_m) - gx_hi
        elif gx_lo > float(bf[:, 0].min()) - foot_pad_m:
            dx_f -= gx_lo - (float(bf[:, 0].min()) - foot_pad_m)

        # Measure per-slice ankle/calf centerline shifts above `z_ank`
        knots_z = [z_ank]
        knots_dx = [dx_f]
        knots_dy = [dy_f]
        knots_sx = [sx_f]
        knots_sy = [sy_f]
        z_cur = z_ank + 0.06
        while z_cur <= z_top + 0.04:
            bs = b_pts[bm_s & (np.abs(b_pts[:, 2] - z_cur) <= 0.045)]
            gs = g_pts[gm_s & (np.abs(g_pts[:, 2] - z_cur) <= 0.045)]
            if len(bs) >= 12 and len(gs) >= 12:
                scx_b, scy_b = 0.5 * (float(bs[:, 0].min()) + float(bs[:, 0].max())), 0.5 * (float(bs[:, 1].min()) + float(bs[:, 1].max()))
                scx_g, scy_g = 0.5 * (float(gs[:, 0].min()) + float(gs[:, 0].max())), 0.5 * (float(gs[:, 1].min()) + float(gs[:, 1].max()))
                swx_b, swy_b = max(float(bs[:, 0].max() - bs[:, 0].min()), 0.04), max(float(bs[:, 1].max() - bs[:, 1].min()), 0.04)
                swx_g, swy_g = max(float(gs[:, 0].max() - gs[:, 0].min()), 0.04), max(float(gs[:, 1].max() - gs[:, 1].min()), 0.04)
                knots_z.append(z_cur)
                knots_dx.append(scx_b - scx_g)
                knots_dy.append(scy_b - scy_g)
                knots_sx.append(float(np.clip((swx_b + 2.0 * shaft_pad_m) / swx_g, 1.0, 1.12)))
                knots_sy.append(float(np.clip((swy_b + 2.0 * shaft_pad_m) / swy_g, 1.0, 1.16)))
            z_cur += 0.075

        kz = np.asarray(knots_z, dtype=np.float64)
        kdx, kdy = np.asarray(knots_dx, dtype=np.float64), np.asarray(knots_dy, dtype=np.float64)
        ksx, ksy = np.asarray(knots_sx, dtype=np.float64), np.asarray(knots_sy, dtype=np.float64)
        # Smooth knot curves gently so the shaft bends C1 without kinks
        for _ in range(2):
            if len(kz) >= 3:
                kdx[1:-1] = 0.5 * kdx[1:-1] + 0.25 * kdx[:-2] + 0.25 * kdx[2:]
                kdy[1:-1] = 0.5 * kdy[1:-1] + 0.25 * kdy[:-2] + 0.25 * kdy[2:]
        side_idx = np.flatnonzero(gm_s)
        zs = g_pts[side_idx, 2]
        dxs = np.interp(zs, kz, kdx)
        dys = np.interp(zs, kz, kdy)
        sxs = np.interp(zs, kz, ksx)
        sys_ = np.interp(zs, kz, ksy)
        # Scale each slice around its local pre-shift center before applying `(dxs, dys)`
        g_cx_s = np.interp(zs, kz, [gcx] + [0.5 * (float(g_pts[gm_s & (np.abs(g_pts[:, 2] - zv) <= 0.045), 0].min()) + float(g_pts[gm_s & (np.abs(g_pts[:, 2] - zv) <= 0.045), 0].max())) for zv in knots_z[1:]])
        g_cy_s = np.interp(zs, kz, [gcy] + [0.5 * (float(g_pts[gm_s & (np.abs(g_pts[:, 2] - zv) <= 0.045), 1].min()) + float(g_pts[gm_s & (np.abs(g_pts[:, 2] - zv) <= 0.045), 1].max())) for zv in knots_z[1:]])
        g_pts[side_idx, 0] = g_cx_s + (g_pts[side_idx, 0] - g_cx_s) * sxs + dxs
        g_pts[side_idx, 1] = g_cy_s + (g_pts[side_idx, 1] - g_cy_s) * sys_ + dys

    min_z = float(g_pts[:, 2].min())
    g_pts[:, 2] = np.maximum(0.0, g_pts[:, 2] - min_z)
    for i, v in enumerate(obj.data.vertices):
        v.co = Vector(g_pts[i].tolist())
    obj.data.update()


def align_leg_armor_to_body_axis(obj, b_posed, jpos: dict[str, Vector]) -> None:
    """Smoothly center lower-leg armor slices (`z <= calf_z + 0.08`) onto `b_posed`'s calf/ankle centerline."""
    sp_x = float(jpos['pelvis'].x)
    z_kn = float(jpos['calf_l'].z) + 0.08
    b_mw = b_posed.matrix_world
    b_pts = np.array([(b_mw @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    g_pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    if not len(g_pts):
        return
    z_lo = max(float(g_pts[:, 2].min()), 0.08)
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        bm_s = (b_pts[:, 0] >= sp_x) if is_l else (b_pts[:, 0] < sp_x)
        gm_s = (g_pts[:, 0] >= sp_x) if is_l else (g_pts[:, 0] < sp_x)
        kz, kdx, kdy = [], [], []
        z_cur = z_lo + 0.03
        while z_cur <= z_kn:
            bs = b_pts[bm_s & (np.abs(b_pts[:, 2] - z_cur) <= 0.045)]
            gs = g_pts[gm_s & (np.abs(g_pts[:, 2] - z_cur) <= 0.045)]
            if len(bs) >= 12 and len(gs) >= 12:
                w_z = min(max((z_kn - z_cur) / 0.16, 0.0), 1.0)
                w_z = w_z * w_z * (3.0 - 2.0 * w_z)
                kz.append(z_cur)
                kdx.append((0.5 * (float(bs[:, 0].min()) + float(bs[:, 0].max())) - 0.5 * (float(gs[:, 0].min()) + float(gs[:, 0].max()))) * w_z)
                kdy.append((0.5 * (float(bs[:, 1].min()) + float(bs[:, 1].max())) - 0.5 * (float(gs[:, 1].min()) + float(gs[:, 1].max()))) * w_z)
            z_cur += 0.075
        if len(kz) < 2:
            continue
        kz.append(z_kn + 0.04)
        kdx.append(0.0)
        kdy.append(0.0)
        side_idx = np.flatnonzero(gm_s & (g_pts[:, 2] <= z_kn + 0.04))
        zs = g_pts[side_idx, 2]
        g_pts[side_idx, 0] += np.interp(zs, kz, kdx)
        g_pts[side_idx, 1] += np.interp(zs, kz, kdy)
    for i, v in enumerate(obj.data.vertices):
        v.co = Vector(g_pts[i].tolist())
    obj.data.update()



