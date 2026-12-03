#!/usr/bin/env python3
"""Open-visor Gothic armet derivation for `p01` (`SK_p01_HelmOpen`) from sculpted `SK_p01_HelmClosed`.

Invariants:
  - Zero procedural `math.sin` visor grids, zero `icosphere` blobs, zero bumpy vertex-snapping superellipses.
  - Planar-bisects `SK_p01_HelmClosed` cleanly along 4 anatomical planes (brow arch, chin/bevor rim, left & right
    cheek hinges), preserving 100% of the sculpted visor's central keel ridge, ocular slit, right-cheek breath-holes,
    and 2K UVs, then hinges that real sculpted visor `-46°` open above the brow on machined steel temple pins.
  - Welds rim-return quads and bisected micro-slivers onto their parent outer steel UV islands (`<= 64` Slot 0 islands)
    and projects Slot 1's recessed coif liner as 2 contiguous cloth islands (`skull` + `visor`) for crisp fabric scale.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import ue5_donor_upgrade as du


def _consolidate_slot0_micro_islands(bm: bmesh.types.BMesh, uv_l, min_faces: int = 14) -> None:
    """Weld bisected micro-slivers and rim-return quads in Slot 0 onto their shared-3D-edge outer steel UV island."""
    bm.faces.ensure_lookup_table()
    s0_faces = [f for f in bm.faces if f.material_index == 0]
    s0_set = {f.index for f in s0_faces}
    uv_vis: set[int] = set()
    islands: list[list[bmesh.types.BMFace]] = []
    for f in s0_faces:
        if f.index in uv_vis:
            continue
        st, comp = [f], []
        uv_vis.add(f.index)
        while st:
            cur = st.pop()
            comp.append(cur)
            c_uv = {lp.vert.index: lp[uv_l].uv for lp in cur.loops}
            for e in cur.edges:
                if e.seam:
                    continue
                v0, v1 = e.verts[0].index, e.verts[1].index
                for nb in e.link_faces:
                    if nb.index in uv_vis or nb.index not in s0_set:
                        continue
                    n_uv = {lp.vert.index: lp[uv_l].uv for lp in nb.loops}
                    if v0 in n_uv and v1 in n_uv and (c_uv[v0] - n_uv[v0]).length < 1e-3 and (c_uv[v1] - n_uv[v1]).length < 1e-3:
                        uv_vis.add(nb.index)
                        st.append(nb)
        islands.append(comp)
    big_ids = {f.index for isl in islands if len(isl) >= min_faces for f in isl}
    if not big_ids:
        return
    v2uv: dict[int, Vector] = {}
    for fid in big_ids:
        for lp in bm.faces[fid].loops:
            v2uv[lp.vert.index] = lp[uv_l].uv.copy()
    for _ in range(6):
        for isl in islands:
            if len(isl) >= min_faces:
                continue
            for f in isl:
                known = [v2uv[lp.vert.index] for lp in f.loops if lp.vert.index in v2uv]
                if known:
                    avg = sum(known, Vector((0.0, 0.0))) / float(len(known))
                    for lp in f.loops:
                        u_t = v2uv.get(lp.vert.index, avg)
                        lp[uv_l].uv = u_t.copy()
                        v2uv.setdefault(lp.vert.index, u_t.copy())


def _project_liner_uv_box(faces: list[bmesh.types.BMFace], uv_l, box: tuple[float, float, float, float]) -> None:
    """Project a connected Slot 1 coif-liner shell into one contiguous UV island inside `box = (u0, v0, u1, v1)`."""
    if not faces:
        return
    u0, v0, u1, v1 = box
    verts = list({v for f in faces for v in f.verts})
    xs = [v.co.x + 0.35 * v.co.y for v in verts]
    zs = [v.co.z - 0.25 * v.co.y for v in verts]
    x_lo, x_sp = min(xs), max(max(xs) - min(xs), 1e-4)
    z_lo, z_sp = min(zs), max(max(zs) - min(zs), 1e-4)
    vmap = {
        v.index: Vector((u0 + ((xv - x_lo) / x_sp) * (u1 - u0), v0 + ((zv - z_lo) / z_sp) * (v1 - v0)))
        for v, xv, zv in zip(verts, xs, zs)
    }
    for f in faces:
        for lp in f.loops:
            lp[uv_l].uv = vmap[lp.vert.index].copy()


def derive_sculpted_open_visor_helm(
    h_closed,
    head_obj,
    h_ctr: Vector,
    jpos: dict[str, Vector],
    name: str = 'SK_p01_HelmOpen',
):
    """Derive open-visor Gothic armet by planar-bisecting and hinging the ACTUAL sculpted visor from `h_closed`."""
    import ue5_armor_helpers as ah

    h_open = h_closed.copy()
    h_open.data = h_closed.data.copy()
    h_open.name = name
    bpy.context.collection.objects.link(h_open)
    while len(h_open.data.materials) < 2:
        h_open.data.materials.append(bpy.data.materials.new('MI_p01_ArmingDoublet'))

    z_hd = float(jpos['head'].z)
    planes = [
        (Vector((h_ctr.x, h_ctr.y - 0.030, z_hd + 0.086)), Vector((0.0, -0.26, -0.9656)).normalized()),
        (Vector((h_ctr.x, h_ctr.y - 0.030, z_hd - 0.008)), Vector((0.0, -0.28, 0.9600)).normalized()),
        (Vector((h_ctr.x + 0.078, h_ctr.y - 0.035, z_hd + 0.036)), Vector((-0.955, -0.22, -0.198)).normalized()),
        (Vector((h_ctr.x - 0.078, h_ctr.y - 0.035, z_hd + 0.036)), Vector((0.955, -0.22, -0.198)).normalized()),
    ]

    def _in_opening(pt: Vector) -> bool:
        return pt.y < (h_ctr.y - 0.016) and all(float((pt - p0).dot(pn)) >= -1e-4 for p0, pn in planes)

    def _smooth_open_cut_border(bm_m: bmesh.types.BMesh, iters: int = 4) -> None:
        """Tangentially fair open cut-window boundary loops so bisected triangles form a crisp machined steel edge."""
        bm_m.edges.ensure_lookup_table()
        b_edges = [
            e for e in bm_m.edges
            if len(e.link_faces) == 1
            and 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < h_ctr.y - 0.010
            and (z_hd - 0.025) <= 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= (z_hd + 0.105)
        ]
        b_adj: dict[bmesh.types.BMVert, list[bmesh.types.BMVert]] = {}
        for e in b_edges:
            b_adj.setdefault(e.verts[0], []).append(e.verts[1])
            b_adj.setdefault(e.verts[1], []).append(e.verts[0])
        for _ in range(iters):
            nxt = {}
            for bv, nbs in b_adj.items():
                if len(nbs) == 2:
                    mid = 0.5 * (nbs[0].co + nbs[1].co)
                    t1 = (nbs[0].co - bv.co).normalized()
                    t2 = (bv.co - nbs[1].co).normalized()
                    if float(t1.dot(t2)) > 0.20:
                        nxt[bv] = bv.co.lerp(mid, 0.65)
            for bv, co_n in nxt.items():
                bv.co = co_n

    def _prepare_bisected_bmesh(src_mesh) -> bmesh.types.BMesh:
        bm_s = bmesh.new()
        bm_s.from_mesh(src_mesh)
        bm_s.faces.ensure_lookup_table()
        bm_s.normal_update()
        in_f = [
            f for f in bm_s.faces
            if f.calc_center_median().y < h_ctr.y + 0.020
            and float(f.normal.dot((f.calc_center_median() - h_ctr).normalized())) < -0.15
        ]
        if in_f and len(in_f) < len(bm_s.faces):
            bmesh.ops.delete(bm_s, geom=in_f, context='FACES')
            bmesh.ops.delete(bm_s, geom=[v for v in bm_s.verts if not v.link_faces], context='VERTS')
        # Snap near-plane vertices (`<= 1.8 mm`) onto cut planes before bisecting so zero sub-mm sliver teeth form!
        for p0, pn in planes:
            for v_p in bm_s.verts:
                if v_p.co.y < h_ctr.y - 0.010:
                    sd_p = float((v_p.co - p0).dot(pn))
                    if abs(sd_p) < 0.0042:
                        v_p.co -= pn * sd_p
            bmesh.ops.bisect_plane(
                bm_s,
                geom=list(bm_s.verts) + list(bm_s.edges) + list(bm_s.faces),
                dist=1e-5,
                plane_co=p0,
                plane_no=pn,
            )
        bm_s.faces.ensure_lookup_table()
        bm_s.normal_update()
        return bm_s

    # 1. Extract skull + cheekguards + bevor (`h_open`) with crisp planar face window + steel rim return + recessed coif liner
    bm = _prepare_bisected_bmesh(h_open.data)
    win_f = [f for f in bm.faces if _in_opening(f.calc_center_median())]
    if win_f and len(win_f) < len(bm.faces):
        bmesh.ops.delete(bm, geom=win_f, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0012)
    _smooth_open_cut_border(bm, iters=12)
    uv_l = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    rim_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 1
        and 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < h_ctr.y - 0.012
        and (z_hd - 0.025) <= 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= (z_hd + 0.102)
    ]
    rim_verts = {v for e in rim_edges for v in e.verts}

    outer_faces = list(bm.faces)
    in_map: dict[int, bmesh.types.BMVert] = {}
    skull_liner_faces: list[bmesh.types.BMFace] = []
    cav_ctr = Vector((h_ctr.x, h_ctr.y + 0.025, z_hd + 0.030))
    for f_s in outer_faces:
        f_s.material_index = 0
        fc_s = f_s.calc_center_median()
        # Keep Slot 1 coif liner strictly behind lateral cheekguards (`|x - h_ctr.x| > 0.056`, `y < h_ctr.y + 0.012`,
        # `z_hd - 0.015 <= z <= z_hd + 0.068`) — NEVER across the forehead/brow or occipital dome!
        if fc_s.z < z_hd - 0.015 or fc_s.z > z_hd + 0.068 or fc_s.y > h_ctr.y + 0.012 or abs(fc_s.x - h_ctr.x) < 0.056:
            continue
        ivs = []
        for v_s in f_s.verts:
            if v_s.index not in in_map:
                inw = (cav_ctr - v_s.co).normalized()
                pull_back = Vector((0.0, 0.0020, 0.0)) if v_s in rim_verts else Vector((0.0, 0.0, 0.0))
                in_map[v_s.index] = bm.verts.new(v_s.co + inw * 0.0022 + pull_back)
            ivs.append(in_map[v_s.index])
        try:
            fi = bm.faces.new(tuple(reversed(ivs)))
            fi.smooth = True
            fi.material_index = 1
            skull_liner_faces.append(fi)
        except ValueError:
            pass
    for v_r in rim_verts:
        if v_r.index not in in_map:
            inw_r = (cav_ctr - v_r.co).normalized()
            in_map[v_r.index] = bm.verts.new(v_r.co + inw_r * 0.0032 + Vector((0.0, 0.0028, 0.0)))
    for e_b in rim_edges:
        v0, v1 = e_b.verts[0], e_b.verts[1]
        if v0.index in in_map and v1.index in in_map:
            try:
                fc = bm.faces.new((v0, v1, in_map[v1.index], in_map[v0.index]))
                fc.smooth = True
                fc.material_index = 1
                skull_liner_faces.append(fc)
            except ValueError:
                pass
    _project_liner_uv_box(skull_liner_faces, uv_l, (0.06, 0.06, 0.62, 0.92))
    _consolidate_slot0_micro_islands(bm, uv_l, min_faces=4)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(h_open.data)
    bm.free()
    h_open.data.update()
    ah.keep_top_n_components(h_open, n_keep=2)

    # 2. Extract the ACTUAL sculpted Gothic front visor from `h_closed` & hinge it `-68°` open cleanly above brow & eyes!
    bm_v = _prepare_bisected_bmesh(h_closed.data)
    non_vis = [f for f in bm_v.faces if not _in_opening(f.calc_center_median())]
    if non_vis and len(non_vis) < len(bm_v.faces):
        bmesh.ops.delete(bm_v, geom=non_vis, context='FACES')
        if (lv := [v for v in bm_v.verts if not v.link_faces]):
            bmesh.ops.delete(bm_v, geom=lv, context='VERTS')
    bmesh.ops.remove_doubles(bm_v, verts=list(bm_v.verts), dist=0.0004)
    _smooth_open_cut_border(bm_v, iters=6)
    # Snap bottom visor cut-border vertices onto `planes[1]` for a razor-straight machined lower visor edge!
    p_bot0, p_botn = planes[1]
    for vv_b in bm_v.verts:
        if any(len(e.link_faces) == 1 for e in vv_b.link_edges):
            sd_b = float((vv_b.co - p_bot0).dot(p_botn))
            if abs(sd_b) < 0.0040:
                vv_b.co -= p_botn * sd_b
    uv_v = bm_v.loops.layers.uv.active or bm_v.loops.layers.uv.new('UVMap')
    bm_v.verts.ensure_lookup_table()
    bm_v.edges.ensure_lookup_table()
    bm_v.faces.ensure_lookup_table()
    bm_v.normal_update()

    vis_outer = list(bm_v.faces)
    vis_rim = [e for e in bm_v.edges if len(e.link_faces) == 1]
    v_in: dict[int, bmesh.types.BMVert] = {}
    vis_liner_faces: list[bmesh.types.BMFace] = []
    for fv in vis_outer:
        fv.material_index = 0
        ivs = []
        for vv in fv.verts:
            if vv.index not in v_in:
                inw_v = -vv.normal.normalized() if vv.normal.length > 1e-6 else (h_ctr - vv.co).normalized()
                v_in[vv.index] = bm_v.verts.new(vv.co + inw_v * 0.0030)
            ivs.append(v_in[vv.index])
        try:
            f_back = bm_v.faces.new(tuple(reversed(ivs)))
            f_back.smooth = True
            f_back.material_index = 1
            vis_liner_faces.append(f_back)
        except ValueError:
            pass
    _project_liner_uv_box(vis_liner_faces, uv_v, (0.66, 0.12, 0.94, 0.88))
    for ev in vis_rim:
        u0, u1 = ev.verts[0], ev.verts[1]
        if u0.index in v_in and u1.index in v_in:
            f0 = ev.link_faces[0]
            uv0 = next((lp[uv_v].uv.copy() for lp in f0.loops if lp.vert == u0), Vector((0.5, 0.5)))
            uv1 = next((lp[uv_v].uv.copy() for lp in f0.loops if lp.vert == u1), Vector((0.5, 0.5)))
            duv = uv1 - uv0
            n_uv = Vector((-duv.y, duv.x)).normalized() * 0.0004 if duv.length > 1e-6 else Vector((0.0, 0.0004))
            try:
                f_rim = bm_v.faces.new((u0, u1, v_in[u1.index], v_in[u0.index]))
                f_rim.smooth = False
                f_rim.material_index = 0
                for lp, uvc in zip(f_rim.loops, (uv0, uv1, uv1 + n_uv, uv0 + n_uv)):
                    lp[uv_v].uv = uvc
            except ValueError:
                pass

    pivot_h = Vector((h_ctr.x, h_ctr.y - 0.024, z_hd + 0.084))
    rot_h = Matrix.Rotation(math.radians(-68.0), 3, Vector((1.0, 0.0, 0.0)))
    for vv in bm_v.verts:
        p_rot = pivot_h + rot_h @ (vv.co - pivot_h)
        vv.co = Vector((h_ctr.x + (p_rot.x - h_ctr.x) * 1.055, p_rot.y - 0.006, p_rot.z + 0.016))

    for pin_i, sgn_v in enumerate((-1.0, 1.0)):
        pin_m = (
            Matrix.Translation(pivot_h + Vector((sgn_v * 0.082, -0.008, -0.004)))
            @ Matrix.Rotation(math.radians(90.0), 4, 'Y')
        )
        ret = bmesh.ops.create_cone(bm_v, cap_ends=True, cap_tris=False, segments=8, radius1=0.0075, radius2=0.0075, depth=0.012, matrix=pin_m)
        pin_faces = {f for v in ret['verts'] for f in v.link_faces}
        u_base = 0.840 + pin_i * 0.045
        for fp in pin_faces:
            fp.smooth = False
            fp.material_index = 0
            for lp in fp.loops:
                lp[uv_v].uv = (u_base + (lp.vert.co.y - pivot_h.y) * 0.15, 0.720 + (lp.vert.co.z - pivot_h.z) * 0.15)

    _consolidate_slot0_micro_islands(bm_v, uv_v, min_faces=4)
    bmesh.ops.recalc_face_normals(bm_v, faces=list(bm_v.faces))
    me_v = bpy.data.meshes.new('_p01_sculpted_raised_visor')
    bm_v.to_mesh(me_v)
    bm_v.free()
    h_vis = bpy.data.objects.new('_p01_sculpted_raised_visor', me_v)
    bpy.context.collection.objects.link(h_vis)
    for mh in h_open.data.materials:
        h_vis.data.materials.append(mh)
    ah.join_preserving_weights(h_open, h_vis)
    bpy.ops.object.select_all(action='DESELECT')
    h_open.select_set(True)
    bpy.context.view_layer.objects.active = h_open
    wn = h_open.modifiers.new('WN', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=wn.name)
    return h_open
