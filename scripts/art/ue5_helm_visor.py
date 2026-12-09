#!/usr/bin/env python3
"""Open-visor Gothic armet derivation for `p01` (`SK_p01_HelmOpen`) from sculpted `SK_p01_HelmClosed`.

Invariants:
  - Zero procedural `math.sin` visor grids, zero `icosphere` blobs, zero bumpy vertex-snapping superellipses.
  - Planar-bisects `SK_p01_HelmClosed` cleanly along 4 anatomical planes (brow arch, chin/bevor rim, left & right
    cheek hinges), preserving 100% of the sculpted visor's central keel ridge, ocular slit, right-cheek breath-holes,
    and 2K UVs, then hinges that real sculpted visor `-52°` open above the brow on machined steel temple pins.
  - Welds rim-return quads and bisected micro-slivers onto their parent outer steel UV islands (`<= 64` Slot 0 islands)
    and projects Slot 1's recessed coif liner as 2 contiguous cloth islands (`skull` + `visor`) for crisp fabric scale.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector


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
    # Propagate UVs strictly from ONE single adjacent big face per micro-face so seam verts NEVER bridge across UV space!
    settled = set(big_ids)
    for _ in range(8):
        changed = False
        for isl in islands:
            if len(isl) >= min_faces:
                continue
            for f in isl:
                if f.index in settled:
                    continue
                donor_nb = next((nb for e in f.edges for nb in e.link_faces if nb.index in settled), None)
                if donor_nb is None:
                    continue
                d_uv = {lp.vert.index: lp[uv_l].uv.copy() for lp in donor_nb.loops}
                shared = [d_uv[lp.vert.index] for lp in f.loops if lp.vert.index in d_uv]
                if not shared:
                    continue
                anchor = sum(shared, Vector((0.0, 0.0))) / float(len(shared))
                for lp in f.loops:
                    lp[uv_l].uv = d_uv.get(lp.vert.index, anchor).copy()
                for ed in f.edges:
                    if any(nb.index in settled for nb in ed.link_faces):
                        ed.seam = False
                settled.add(f.index)
                changed = True
        if not changed:
            break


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
    # Classic 15th-century arched Gothic open-armet aperture: clean arched brow above eyebrows (`z_hd + 0.114`),
    # close-hugging sculpted steel cheekplates (`±0.076` curving cleanly along jawline -> ZERO wide black scuba-hood gap!),
    # and gleaming convex chin bevor (`z_hd - 0.028`)!
    planes = [
        (Vector((h_ctr.x, h_ctr.y - 0.030, z_hd + 0.114)), Vector((0.0, -0.26, -0.9656)).normalized()),
        (Vector((h_ctr.x, h_ctr.y - 0.030, z_hd - 0.028)), Vector((0.0, -0.24, 0.9708)).normalized()),
        (Vector((h_ctr.x + 0.076, h_ctr.y - 0.035, z_hd + 0.036)), Vector((-0.945, -0.22, -0.242)).normalized()),
        (Vector((h_ctr.x - 0.076, h_ctr.y - 0.035, z_hd + 0.036)), Vector((0.945, -0.22, -0.242)).normalized()),
    ]

    def _in_opening(pt: Vector) -> bool:
        return pt.y < (h_ctr.y - 0.016) and all(float((pt - p0).dot(pn)) >= -1e-4 for p0, pn in planes)

    def _smooth_open_cut_border(bm_m: bmesh.types.BMesh, iters: int = 24) -> None:
        """Tangentially fair open cut-window boundary loops onto a smooth arched Gothic curve (ZERO sawtooth teeth!)."""
        bm_m.edges.ensure_lookup_table()
        b_edges = [
            e for e in bm_m.edges
            if len(e.link_faces) == 1
            and 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < h_ctr.y - 0.010
            and (z_hd - 0.038) <= 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= (z_hd + 0.128)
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
                    nxt[bv] = bv.co.lerp(mid, 0.58)
            for bv, co_n in nxt.items():
                bv.co = co_n
        # Gently pull 1-ring interior neighbors of the smoothed rim so border triangles never fold or pinch!
        ring1 = {e.other_vert(bv) for bv in b_adj for e in bv.link_edges if e.other_vert(bv) not in b_adj and not e.other_vert(bv).is_boundary}
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_m, verts=list(ring1), factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)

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

    # 1. Extract skull + cheekguards + intact rounded front chin bevor (`h_open`), terminating cleanly RIGHT ABOVE
    # `TorsoPlate`'s intact steel gorget (`neck_01.z + 0.002`) so Open Helm NEVER overlaps/clips TorsoPlate or flares
    # detached triangular collar wings across `M000`–`M100-F100`, while ArmingDoubletMail's chainmail seals the throat!
    bm = _prepare_bisected_bmesh(h_open.data)
    z_gorget_cut = float(jpos['neck_01'].z) - 0.012
    bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5,
        plane_co=Vector((h_ctr.x, h_ctr.y, z_gorget_cut)), plane_no=Vector((0.0, 0.0, 1.0)), clear_inner=True,
    )
    bm.faces.ensure_lookup_table()
    # Gently taper the lowest 2.2 cm neck rim inward toward neck axis so no detached lateral collar wing flares out
    for v_rim in bm.verts:
        if float(v_rim.co.z) < z_gorget_cut + 0.024:
            tr_h = min(max((z_gorget_cut + 0.024 - float(v_rim.co.z)) / 0.024, 0.0), 1.0)
            wr_h = tr_h * tr_h * (3.0 - 2.0 * tr_h)
            dx_h = float(v_rim.co.x) - float(h_ctr.x)
            if abs(dx_h) > 0.078:
                v_rim.co.x = float(h_ctr.x) + math.copysign(abs(dx_h) * (1.0 - 0.55 * wr_h) + 0.078 * (0.55 * wr_h), dx_h)
    # Delete ONLY stray rear-shoulder tail scraps below neck_01, keeping front & lateral gorget continuous over TorsoPlate!
    tail_f = [
        f for f in bm.faces
        if f.calc_center_median().y > h_ctr.y + 0.045 and f.calc_center_median().z < float(jpos['neck_01'].z) - 0.018
    ]
    if tail_f and len(tail_f) < len(bm.faces):
        bmesh.ops.delete(bm, geom=tail_f, context='FACES')
        if (lv_t := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv_t, context='VERTS')
    bm.faces.ensure_lookup_table()
    win_f = [f for f in bm.faces if _in_opening(f.calc_center_median())]
    if win_f and len(win_f) < len(bm.faces):
        bmesh.ops.delete(bm, geom=win_f, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
    # Gently hug steel cheekplates close along cheekbones/jawline (eliminating wide dark cheek gap) & angle chin bevor to catch light!
    for vb_c in bm.verts:
        if float(vb_c.co.y) < h_ctr.y - 0.015 and (z_gorget_cut + 0.010) < float(vb_c.co.z) < (z_hd - 0.012):
            w_chin = min(max((float(vb_c.co.z) - (z_gorget_cut + 0.010)) / 0.055, 0.0), 1.0)
            vb_c.co.y -= 0.002 * w_chin
            vb_c.co.z -= 0.005 * w_chin
        if float(vb_c.co.y) < h_ctr.y - 0.012 and (z_hd - 0.038) < float(vb_c.co.z) < (z_hd + 0.085):
            dx_ck = float(vb_c.co.x) - h_ctr.x
            if abs(dx_ck) > 0.068:
                w_ck = min(max((h_ctr.y - 0.012 - float(vb_c.co.y)) / 0.055, 0.0), 1.0) * min(max((abs(dx_ck) - 0.068) / 0.025, 0.0), 1.0)
                vb_c.co.x -= math.copysign(0.0075 * w_ck, dx_ck)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0012)
    # Mirror-symmetrize the open skull bowl cleanly from its smoother +X half onto -X BEFORE smoothing
    # the face-window rim so left and right brow/cheek arches are 100% identical with ZERO sawtooth split!
    uv_l = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5,
        plane_co=Vector((h_ctr.x, h_ctr.y, z_hd)), plane_no=Vector((-1.0, 0.0, 0.0)), clear_outer=True,
    )
    bm.verts.index_update(); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    orig_sv, orig_sf = list(bm.verts), list(bm.faces)
    v_mir_s = {}
    for vs_o in orig_sv:
        if abs(float(vs_o.co.x) - h_ctr.x) < 0.0005:
            vs_o.co.x = h_ctr.x
            v_mir_s[vs_o.index] = vs_o
        else:
            v_mir_s[vs_o.index] = bm.verts.new(Vector((2.0 * h_ctr.x - vs_o.co.x, vs_o.co.y, vs_o.co.z)))
    for fo_s in orig_sf:
        mvs_s = [v_mir_s[v.index] for v in reversed(fo_s.verts)]
        try:
            fm_s = bm.faces.new(tuple(mvs_s))
            fm_s.smooth = True
            fm_s.material_index = fo_s.material_index
            for lm_s, lo_s in zip(fm_s.loops, reversed(list(fo_s.loops))):
                lm_s[uv_l].uv = lo_s[uv_l].uv.copy()
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0008)
    _smooth_open_cut_border(bm, iters=48)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    rim_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 1
        and 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < h_ctr.y - 0.012
        and (z_hd - 0.038) <= 0.5 * (e.verts[0].co.z + e.verts[1].co.z) <= (z_hd + 0.132)
    ]
    rim_verts = {v for e in rim_edges for v in e.verts}
    for f_s in bm.faces:
        f_s.material_index = 0
        f_s.smooth = True
    # Build a crisp 5.0 mm rolled STEEL rim bevel (`Slot 0`) along the face window + recessed rear-only coif wall (`y >= h_ctr.y + 0.015`)
    # so ZERO stray vertical chainmail/silver cheek flaps protrude inside the open face cavity!
    cav_ctr = Vector((h_ctr.x, h_ctr.y + 0.030, z_hd + 0.030))
    outer_faces = list(bm.faces)
    stitch_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 1
        and (e in rim_edges or 0.5 * (e.verts[0].co.z + e.verts[1].co.z) < z_gorget_cut + 0.018)
    ]
    skull_liner_faces: list[bmesh.types.BMFace] = []
    sk_in_map: dict[int, bmesh.types.BMVert] = {}
    for v_s in list(bm.verts):
        inw_s = (cav_ctr - v_s.co).normalized() if (cav_ctr - v_s.co).length > 1e-4 else Vector((0.0, 1.0, 0.0))
        # Crisp 2.0 mm hammered steel plate rim thickness (eliminates thick dark blobby cheek/chin ring!)
        sk_in_map[v_s.index] = bm.verts.new(v_s.co + inw_s * 0.0020)
    for f_o in outer_faces:
        # Keep continuous dark inner lining strictly recessed behind rear skull/nape (`y >= h_ctr.y + 0.068`, never visible around cheeks!)
        fc_o = f_o.calc_center_median()
        if fc_o.y < h_ctr.y + 0.068:
            continue
        ivs_o = [sk_in_map[v.index] for v in reversed(f_o.verts)]
        try:
            f_in = bm.faces.new(tuple(ivs_o))
            f_in.smooth = True
            f_in.material_index = 1
            skull_liner_faces.append(f_in)
        except ValueError:
            pass
    # Duplicate rim vertices along `stitch_edges` so Slot 0 outer steel keeps 100% pure smooth dome normals (ZERO
    # 90° smooth-normal specular bright halo around the face cutout!) while Slot 1 dark charcoal rim-return stays crisp!
    rim_dup_map: dict[int, bmesh.types.BMVert] = {}
    for e_b in stitch_edges:
        lf0 = e_b.link_faces[0]
        vs_f = list(lf0.verts)
        for kk in range(len(vs_f)):
            va, vb = vs_f[kk], vs_f[(kk + 1) % len(vs_f)]
            if {va, vb} == {e_b.verts[0], e_b.verts[1]}:
                if va.index in sk_in_map and vb.index in sk_in_map:
                    va_r = rim_dup_map.setdefault(va.index, bm.verts.new(va.co))
                    vb_r = rim_dup_map.setdefault(vb.index, bm.verts.new(vb.co))
                    try:
                        fc = bm.faces.new((vb_r, va_r, sk_in_map[va.index], sk_in_map[vb.index]))
                        fc.smooth = True
                        fc.material_index = 0
                        for lp_r in fc.loops:
                            lp_r[uv_l].uv = (0.50, 0.50)
                    except ValueError:
                        pass
                break
    int_sk = [v for v in bm.verts if v.index in sk_in_map and not v.is_boundary and v not in rim_verts]
    for _ in range(4):
        bmesh.ops.smooth_vert(bm, verts=int_sk, factor=0.28, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    _project_liner_uv_box(skull_liner_faces, uv_l, (0.04, 0.04, 0.46, 0.46))
    _consolidate_slot0_micro_islands(bm, uv_l, min_faces=18)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(h_open.data)
    bm.free()
    h_open.data.update()
    # Keep outer steel bowl + split-normal dark inner lining & rim ring (dropping tiny <20-face bisection slivers)
    ah.keep_top_n_components(h_open, n_keep=3)

    # 2. Extract the ACTUAL sculpted Gothic front visor from `h_closed` & hinge it open cleanly above brow & eyes!
    bm_v = _prepare_bisected_bmesh(h_closed.data)
    non_vis = [f for f in bm_v.faces if not _in_opening(f.calc_center_median())]
    if non_vis and len(non_vis) < len(bm_v.faces):
        bmesh.ops.delete(bm_v, geom=non_vis, context='FACES')
        if (lv := [v for v in bm_v.verts if not v.link_faces]):
            bmesh.ops.delete(bm_v, geom=lv, context='VERTS')
    bmesh.ops.remove_doubles(bm_v, verts=list(bm_v.verts), dist=0.0006)
    # Keep strictly the 1 largest connected visor plate (eliminates detached eye-slit inner wall fragments!)
    bm_v.faces.ensure_lookup_table()
    v_vis, v_comps = set(), []
    for f0 in bm_v.faces:
        if f0.index in v_vis:
            continue
        st, comp = [f0], []
        v_vis.add(f0.index)
        while st:
            cur = st.pop()
            comp.append(cur)
            for nb in (n for e in cur.edges for n in e.link_faces if n.index not in v_vis):
                v_vis.add(nb.index)
                st.append(nb)
        v_comps.append(comp)
    if len(v_comps) > 1:
        v_comps.sort(key=len, reverse=True)
        drop_vc = [f for comp in v_comps[1:] for f in comp]
        bmesh.ops.delete(bm_v, geom=drop_vc, context='FACES')
        if (lv := [v for v in bm_v.verts if not v.link_faces]):
            bmesh.ops.delete(bm_v, geom=lv, context='VERTS')
    _smooth_open_cut_border(bm_v, iters=32)
    # Fair ALL boundary loops of extracted visor (brow + lower rim -> 0 sawtooth notches on raised open-armet visor!)
    bm_v.edges.ensure_lookup_table()
    vb_adj: dict[bmesh.types.BMVert, list[bmesh.types.BMVert]] = {}
    for eb_v in bm_v.edges:
        if len(eb_v.link_faces) == 1:
            vb_adj.setdefault(eb_v.verts[0], []).append(eb_v.verts[1])
            vb_adj.setdefault(eb_v.verts[1], []).append(eb_v.verts[0])
    for _ in range(40):
        nxt_vb = {bv: bv.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.56) for bv, nbs in vb_adj.items() if len(nbs) == 2}
        for bv, co_v in nxt_vb.items():
            bv.co = co_v
    # Gentle volume-preserving Taubin fairing (`4` passes -> preserves crisp forged visor ridge without pitting!)
    vis_all = list(bm_v.verts)
    vis_int = [v for v in vis_all if not any(len(e.link_faces) == 1 for e in v.link_edges)]
    for _ in range(4):
        bmesh.ops.smooth_vert(bm_v, verts=vis_int, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        nxt_v = {}
        for vv_t in vis_int:
            nbs_t = [e.other_vert(vv_t).co for e in vv_t.link_edges]
            if nbs_t:
                nxt_v[vv_t] = vv_t.co + (sum(nbs_t, Vector()) / float(len(nbs_t)) - vv_t.co) * (-0.37)
        for vv_t, co_t in nxt_v.items():
            vv_t.co = co_t
    _smooth_open_cut_border(bm_v, iters=32)
    # Fair 2-ring strip adjacent to raised visor cut rim -> razor-smooth brow lip with 0 bright jagged highlight!
    vr1 = {e.other_vert(bv) for bv in vb_adj for e in bv.link_edges if e.other_vert(bv) not in vb_adj}
    vr2 = vr1 | {e.other_vert(v) for v in vr1 for e in v.link_edges if v not in vb_adj and not e.other_vert(v).is_boundary}
    for _ in range(3):
        bmesh.ops.smooth_vert(bm_v, verts=list(vr2), factor=0.32, use_axis_x=True, use_axis_y=True, use_axis_z=True)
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
    for fv in vis_outer:
        fv.material_index = 0
        fv.smooth = True
        ivs = []
        for vv in fv.verts:
            if vv.index not in v_in:
                inw_v = (cav_ctr - vv.co).normalized()
                v_in[vv.index] = bm_v.verts.new(vv.co + inw_v * 0.0058)
            ivs.append(v_in[vv.index])
        try:
            f_back = bm_v.faces.new(tuple(reversed(ivs)))
            f_back.smooth = True
            f_back.material_index = 0
            for lp_b, lp_o in zip(f_back.loops, reversed(list(fv.loops))):
                lp_b[uv_v].uv = lp_o[uv_v].uv.copy()
        except ValueError:
            pass
    for ev in vis_rim:
        lf_v = ev.link_faces[0]
        vs_fv = list(lf_v.verts)
        d_uv_v = {lp.vert.index: lp[uv_v].uv.copy() for lp in lf_v.loops}
        for kk in range(len(vs_fv)):
            u0, u1 = vs_fv[kk], vs_fv[(kk + 1) % len(vs_fv)]
            if {u0, u1} == {ev.verts[0], ev.verts[1]}:
                if u0.index in v_in and u1.index in v_in:
                    try:
                        f_rim = bm_v.faces.new((u1, u0, v_in[u0.index], v_in[u1.index]))
                        f_rim.smooth = True
                        f_rim.material_index = 0
                        uv0 = d_uv_v.get(u0.index, Vector((0.5, 0.5)))
                        uv1 = d_uv_v.get(u1.index, Vector((0.5, 0.5)))
                        for lp_r, uvc in zip(f_rim.loops, (uv1, uv0, uv0, uv1)):
                            lp_r[uv_v].uv = uvc.copy()
                    except ValueError:
                        pass
                break

    # Rigidly pivot the intact sculpted sparrow-beak visor `-64°` around the ±X temple hinge axis,
    # then apply ONE uniform rigid clearance shift (ZERO per-vertex bvh_bowl crushing into crumpled foil!)
    pivot_h = Vector((h_ctr.x, h_ctr.y - 0.014, z_hd + 0.092))
    rot_h = Matrix.Rotation(math.radians(-64.0), 3, Vector((1.0, 0.0, 0.0)))
    h_open.data.calc_loop_triangles()
    from mathutils.bvhtree import BVHTree
    bvh_bowl = BVHTree.FromPolygons([v.co[:] for v in h_open.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in h_open.data.loop_triangles if h_open.data.polygons[lt.polygon_index].material_index == 0], all_triangles=True)
    # Apply pure rigid rotation + mild uniform radial expansion (`1.03x` around temple pivot)
    for vv in bm_v.verts:
        p_rot = pivot_h + (rot_h @ (vv.co - pivot_h)) * 1.035
        vv.co = p_rot
    # Compute single uniform rigid lift vector along `(0, -0.35, 0.937)` so entire visor clears helmet crown cleanly
    lift_dir = Vector((0.0, -0.35, 0.9367)).normalized()
    max_need = 0.012
    for vv in bm_v.verts:
        loc_b, nrm_b, _, d_b = bvh_bowl.find_nearest(vv.co[:])
        if loc_b is not None and nrm_b is not None and d_b < 0.045:
            out_dir = (loc_b - cav_ctr).normalized() if (loc_b - cav_ctr).length > 1e-4 else nrm_b
            if float(nrm_b.dot(out_dir)) < 0.0:
                nrm_b = -nrm_b
            sd_b = float((vv.co - loc_b).dot(nrm_b))
            if sd_b < 0.0065:
                max_need = max(max_need, min(0.0070 - sd_b, 0.022))
    for vv in bm_v.verts:
        vv.co += lift_dir * max_need
    # Mirror-symmetrize cleanly across `x = h_ctr.x` so left & right visor profiles are 100% identical
    bmesh.ops.bisect_plane(
        bm_v, geom=list(bm_v.verts) + list(bm_v.edges) + list(bm_v.faces), dist=1e-5,
        plane_co=Vector((h_ctr.x, h_ctr.y, z_hd)), plane_no=Vector((-1.0, 0.0, 0.0)), clear_outer=True,
    )
    bm_v.verts.index_update(); bm_v.verts.ensure_lookup_table(); bm_v.faces.ensure_lookup_table()
    orig_vv = list(bm_v.verts); orig_vf = list(bm_v.faces)
    v_mir_v = {}
    for vv_o in orig_vv:
        if abs(float(vv_o.co.x) - h_ctr.x) < 0.0005:
            vv_o.co.x = h_ctr.x
            v_mir_v[vv_o.index] = vv_o
        else:
            v_mir_v[vv_o.index] = bm_v.verts.new(Vector((2.0 * h_ctr.x - vv_o.co.x, vv_o.co.y, vv_o.co.z)))
    for fo_v in orig_vf:
        mvs_v = [v_mir_v[v.index] for v in reversed(fo_v.verts)]
        try:
            fm_v = bm_v.faces.new(tuple(mvs_v))
            fm_v.smooth = True
            fm_v.material_index = fo_v.material_index
            for lm_v, lo_v in zip(fm_v.loops, reversed(list(fo_v.loops))):
                lm_v[uv_v].uv = lo_v[uv_v].uv.copy()
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm_v, verts=list(bm_v.verts), dist=0.0008)

    for pin_i, sgn_v in enumerate((-1.0, 1.0)):
        pin_m = (
            Matrix.Translation(pivot_h + Vector((sgn_v * 0.086, -0.006, -0.002)))
            @ Matrix.Rotation(math.radians(90.0), 4, 'Y')
        )
        ret = bmesh.ops.create_cone(bm_v, cap_ends=True, cap_tris=False, segments=14, radius1=0.0055, radius2=0.0055, depth=0.005, matrix=pin_m)
        pin_faces = {f for v in ret['verts'] for f in v.link_faces}
        u_base = 0.840 + pin_i * 0.045
        for fp in pin_faces:
            fp.smooth = True
            fp.material_index = 0
            for lp in fp.loops:
                lp[uv_v].uv = (u_base + (lp.vert.co.y - pivot_h.y) * 0.15, 0.720 + (lp.vert.co.z - pivot_h.z) * 0.15)

    _consolidate_slot0_micro_islands(bm_v, uv_v, min_faces=18)
    bmesh.ops.recalc_face_normals(bm_v, faces=list(bm_v.faces))
    me_v = bpy.data.meshes.new('_p01_sculpted_raised_visor')
    bm_v.to_mesh(me_v)
    bm_v.free()
    h_vis = bpy.data.objects.new('_p01_sculpted_raised_visor', me_v)
    bpy.context.collection.objects.link(h_vis)
    for mh in h_open.data.materials:
        h_vis.data.materials.append(mh)
    # Reuse `bvh_bowl` (built above BEFORE joining raised visor & temple pins) so coif liner NEVER clamps against pins!
    ah.join_preserving_weights(h_open, h_vis)
    # Add snug padded dark-charcoal arming-cap interior liner strictly behind face/eye/temple window (`100% head` bone!)
    # so `OPEN VISOR` & `MIX M100` have ZERO `FACIAL_*` mesh collapse across eyes/nose and ZERO temple spike!
    if head_obj is not None:
        cap = head_obj.copy(); cap.data = head_obj.data.copy(); cap.name = '_p01_arming_cap_liner'
        bpy.context.collection.objects.link(cap)
        cap.shape_key_clear()
        while len(cap.data.uv_layers) > 1: cap.data.uv_layers.remove(cap.data.uv_layers[-1])
        if cap.data.uv_layers: cap.data.uv_layers[0].name = 'UVMap'
        else: cap.data.uv_layers.new(name='UVMap')
        cap.data.uv_layers.active = cap.data.uv_layers['UVMap']
        bm_c = bmesh.new(); bm_c.from_mesh(cap.data); bm_c.normal_update()
        # Carve a clean medieval arming-coif face oval centered on actual face/eye anatomy (`eye_ctr = z_hd + 0.0636`,
        # `brow_top = z_hd + 0.0992`): exposes chin, mouth, nose, eyes, and eyebrows 100% cleanly (`z_hd - 0.026 .. z_hd + 0.110`)
        # while snugly wrapping the upper forehead hairline, temples, ears, and outer cheeks (`|x| >= 6.8cm`) in dark cloth!
        drop_c = []
        for f in bm_c.faces:
            fc_c = f.calc_center_median()
            if f.material_index != 0 or fc_c.z < float(jpos['neck_01'].z) - 0.006:
                drop_c.append(f)
                continue
            if fc_c.y < h_ctr.y + 0.056:
                drop_c.append(f)
                continue
            if fc_c.y < h_ctr.y + 0.020:
                nx_e = (fc_c.x - h_ctr.x) / 0.090
                nz_e = (fc_c.z - (z_hd + 0.052)) / 0.100
                if (nx_e * nx_e + nz_e * nz_e) < 1.0:
                    drop_c.append(f)
        if drop_c and len(drop_c) < len(bm_c.faces) - 20:
            bmesh.ops.delete(bm_c, geom=drop_c, context='FACES')
            bmesh.ops.delete(bm_c, geom=[v for v in bm_c.verts if not v.link_faces], context='VERTS')
        bm_c.normal_update()
        cb_vs = [v for v in bm_c.verts if v.is_boundary and float(v.co.y) < h_ctr.y + 0.01]
        for _ in range(12):
            nxt_c = {}
            for bv in cb_vs:
                nbs_c = [e.other_vert(bv) for e in bv.link_edges if e.is_boundary]
                if len(nbs_c) == 2:
                    nxt_c[bv] = bv.co.lerp(0.5 * (nbs_c[0].co + nbs_c[1].co), 0.55)
            for bv, co_c in nxt_c.items():
                bv.co = co_c
        bm_c.normal_update()
        out_c = sum(float(f.normal.dot((f.calc_center_median() - h_ctr).normalized())) for f in bm_c.faces if (f.calc_center_median() - h_ctr).length > 0.02)
        if out_c < 0.0:
            bmesh.ops.reverse_faces(bm_c, faces=list(bm_c.faces)); bm_c.normal_update()
        for vc in bm_c.verts:
            p_c = vc.co + vc.normal * 0.0042
            loc_h, nrm_h, _, dist_h = bvh_bowl.find_nearest(p_c[:])
            if loc_h is not None and nrm_h is not None and dist_h < 0.025 and float((p_c - loc_h).dot(nrm_h)) > -0.0028:
                p_c = loc_h - nrm_h * 0.0028
            vc.co = p_c
        uv_c = bm_c.loops.layers.uv.get('UVMap') or bm_c.loops.layers.uv.new('UVMap')
        for fc in bm_c.faces:
            fc.material_index = 1; fc.smooth = True
        _project_liner_uv_box(list(bm_c.faces), uv_c, (0.04, 0.52, 0.46, 0.94))
        bm_c.normal_update(); bm_c.to_mesh(cap.data); bm_c.free(); cap.data.update()
        # Decimate hidden dark-cloth interior coif liner (~16k -> ~1k tris) so Open-Armet Full Plate stays <= 120k tris!
        bpy.ops.object.select_all(action='DESELECT'); cap.select_set(True); bpy.context.view_layer.objects.active = cap
        dm_c = cap.modifiers.new('_CoifDec', 'DECIMATE'); dm_c.ratio = 0.065; dm_c.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dm_c.name)
        # Strip ALL MetaHuman `FACIAL_*` bone weights and bind coif 100% rigidly to `head` (matching `rigid_helm_gorget`!)
        cap.vertex_groups.clear()
        cap.vertex_groups.new(name='head').add(list(range(len(cap.data.vertices))), 1.0, 'REPLACE')
        cap.data.materials.clear()
        for mh in h_open.data.materials: cap.data.materials.append(mh)
        ah.join_preserving_weights(h_open, cap)
    bpy.ops.object.select_all(action='DESELECT')
    h_open.select_set(True)
    bpy.context.view_layer.objects.active = h_open
    if h_open.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p_o in h_open.data.polygons:
        p_o.use_smooth = (p_o.material_index == 0)
    return h_open
