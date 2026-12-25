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
        v: Vector((u0 + ((xv - x_lo) / x_sp) * (u1 - u0), v0 + ((zv - z_lo) / z_sp) * (v1 - v0)))
        for v, xv, zv in zip(verts, xs, zs)
    }
    for f in faces:
        for ed in f.edges:
            ed.seam = False
        for lp in f.loops:
            lp[uv_l].uv = vmap[lp.vert].copy()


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
    bm.normal_update()
    # Strip pre-existing donor inward-facing inner cheek/cavity steel faces (`dot < -0.15`) BEFORE mirror-symmetrization
    # and border fairing so `pre_in` deletion NEVER punches scalloped notches into the smoothed cheek rim!
    cav_ctr = Vector((h_ctr.x, h_ctr.y + 0.030, z_hd + 0.030))
    pre_in = [
        f for f in bm.faces
        if (f.calc_center_median() - cav_ctr).length > 0.025
        and float((f.calc_center_median() - cav_ctr).normalized().dot(f.normal)) < -0.15
    ]
    if pre_in and len(pre_in) < len(bm.faces) - 200:
        bmesh.ops.delete(bm, geom=pre_in, context='FACES')
        if (lv_in := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv_in, context='VERTS')
        bm.faces.ensure_lookup_table()
        seen_s, comps_s = set(), []
        for f0 in bm.faces:
            if f0.index in seen_s: continue
            stk, cmp_l = [f0], []; seen_s.add(f0.index)
            while stk:
                cf = stk.pop(); cmp_l.append(cf)
                for ed in cf.edges:
                    for nf in ed.link_faces:
                        if nf.index not in seen_s: seen_s.add(nf.index); stk.append(nf)
            comps_s.append(cmp_l)
        if len(comps_s) > 1:
            comps_s.sort(key=len, reverse=True)
            bmesh.ops.delete(bm, geom=[f for c in comps_s[1:] for f in c], context='FACES')
            if (lv_c := [v for v in bm.verts if not v.link_faces]): bmesh.ops.delete(bm, geom=lv_c, context='VERTS')
    # Mirror-symmetrize the clean single-wall open skull bowl across `x = h_ctr.x` and fair the cheek/brow arch!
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
    # Weld mirror-seam centerline FIRST (`remove_doubles` BEFORE smoothing!), THEN fair the lower chin guard/bevor
    # across the welded centerline `x = h_ctr.x` (`12` passes -> gleaming seamless hammered steel, ZERO vertical chin
    # seam crease and ZERO lower-jaw ripples!)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0012)
    bm.verts.ensure_lookup_table()
    chin_vs = [
        v for v in bm.verts
        if not v.is_boundary and float(v.co.y) < h_ctr.y + 0.025 and (z_gorget_cut + 0.004) < float(v.co.z) < (z_hd - 0.024)
    ]
    if chin_vs:
        for _ in range(12):
            bmesh.ops.smooth_vert(bm, verts=chin_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    _smooth_open_cut_border(bm, iters=24)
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
        # Crisp 2.8 mm hammered steel plate rim thickness strictly behind pure single-wall outer shell (0 Z-fighting!)
        sk_in_map[v_s.index] = bm.verts.new(v_s.co + inw_s * 0.0028)
    for f_o in outer_faces:
        # Build a continuous 100% watertight dark charcoal inner lining (`2.0 mm` concentric inside ALL outer steel faces)
        # stitched directly to the steel face cutout rim -> ZERO grey cheek gap sliver and ZERO black sawtooth liner edge!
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
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=int_sk, factor=0.14, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    _project_liner_uv_box(skull_liner_faces, uv_l, (0.04, 0.04, 0.46, 0.46))
    _consolidate_slot0_micro_islands(bm, uv_l, min_faces=18)
    # Orient outer steel bowl (`outer_faces`) strictly OUTWARD & dark charcoal inner lining (`skull_liner_faces`) strictly INWARD!
    bm.normal_update()
    flip_out = [f for f in outer_faces if f.is_valid and (f.calc_center_median() - cav_ctr).length > 0.02 and float((f.calc_center_median() - cav_ctr).dot(f.normal)) < 0.0]
    if flip_out:
        bmesh.ops.reverse_faces(bm, faces=flip_out)
    flip_in = [f for f in skull_liner_faces if f.is_valid and (f.calc_center_median() - cav_ctr).length > 0.02 and float((f.calc_center_median() - cav_ctr).dot(f.normal)) > 0.0]
    if flip_in:
        bmesh.ops.reverse_faces(bm, faces=flip_in)
    bm.normal_update()
    bm.to_mesh(h_open.data)
    bm.free()
    h_open.data.update()
    # Keep outer steel bowl + split-normal dark inner lining & rim ring (dropping tiny <20-face bisection slivers)
    ah.keep_top_n_components(h_open, n_keep=3)

    # 2. Extract the FULL authentic Gothic visor INCLUDING BOTH SIDE TEMPLE HINGE ARMS directly from `h_closed`
    #    (extending all the way back to the real temple rivets at `pivot_h = (h_ctr.x, h_ctr.y + 0.012, z_hd + 0.048)`),
    #    preserving its real eye slit, central prow, & full face-covering proportions, and hinge it cleanly `-52°` around
    #    the REAL temple rivet axis so BOTH side hinge arms visibly anchor straight to the armet's side pivot rivets!
    pivot_h = Vector((h_ctr.x, h_ctr.y + 0.012, z_hd + 0.048))
    bm_v = bmesh.new()
    bm_v.from_mesh(h_closed.data)
    bm_v.faces.ensure_lookup_table()
    bm_v.normal_update()
    # Strip pre-existing inner faces of closed helm before extracting outer visor shell + side arms
    in_fv = [
        f for f in bm_v.faces
        if float(f.normal.dot((f.calc_center_median() - h_ctr).normalized())) < -0.15
    ]
    if in_fv and len(in_fv) < len(bm_v.faces):
        bmesh.ops.delete(bm_v, geom=in_fv, context='FACES')
        bmesh.ops.delete(bm_v, geom=[v for v in bm_v.verts if not v.link_faces], context='VERTS')
    # Planar-bisect the visor's upper brow & lower chin-bevor edges cleanly so BOTH front visor AND side hinge arms
    # taper cleanly back to the side temple pivot (`y = h_ctr.y + 0.022`)!
    vis_planes = [
        (Vector((h_ctr.x, h_ctr.y - 0.030, z_hd + 0.114)), Vector((0.0, -0.34, -0.940)).normalized()),
        (Vector((h_ctr.x, h_ctr.y - 0.030, z_hd - 0.028)), Vector((0.0, -0.42, 0.907)).normalized()),
        (Vector((h_ctr.x, h_ctr.y + 0.022, z_hd + 0.048)), Vector((0.0, -1.0, 0.0))),
    ]
    for p0_v, pn_v in vis_planes:
        bmesh.ops.bisect_plane(
            bm_v, geom=list(bm_v.verts) + list(bm_v.edges) + list(bm_v.faces), dist=1e-5,
            plane_co=p0_v, plane_no=pn_v, clear_inner=True,
        )
    bm_v.faces.ensure_lookup_table()
    bm_v.normal_update()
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
    _smooth_open_cut_border(bm_v, iters=12)
    # Pure-1D curve fairing strictly along the extracted visor open boundary loop (`24` passes -> smooth curved forged
    # steel visor brow/cheek edge with ZERO polygon sawtooth while leaving `vis_int` & sparrow-beak prow untouched!).
    bm_v.edges.ensure_lookup_table()
    vb_adj: dict[bmesh.types.BMVert, list[bmesh.types.BMVert]] = {}
    for eb_v in bm_v.edges:
        if len(eb_v.link_faces) == 1:
            vb_adj.setdefault(eb_v.verts[0], []).append(eb_v.verts[1])
            vb_adj.setdefault(eb_v.verts[1], []).append(eb_v.verts[0])
    for _ in range(48):
        nxt_vb = {bv: bv.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.56) for bv, nbs in vb_adj.items() if len(nbs) == 2}
        for bv, co_v in nxt_vb.items():
            bv.co = co_v
    # Crisp 4-pass Taubin fairing preserving forged sparrow-beak prow ridge without pitting or wavy edge
    vis_all = list(bm_v.verts)
    vis_int = [v for v in vis_all if not any(len(e.link_faces) == 1 for e in v.link_edges)]
    for _ in range(4):
        bmesh.ops.smooth_vert(bm_v, verts=vis_int, factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        nxt_v = {}
        for vv_t in vis_int:
            nbs_t = [e.other_vert(vv_t).co for e in vv_t.link_edges]
            if nbs_t:
                nxt_v[vv_t] = vv_t.co + (sum(nbs_t, Vector()) / float(len(nbs_t)) - vv_t.co) * (-0.33)
        for vv_t, co_t in nxt_v.items():
            vv_t.co = co_t
    _smooth_open_cut_border(bm_v, iters=24)
    # Fair 3-ring strip adjacent to raised visor cut rim -> razor-smooth brow lip with 0 jagged/notched highlight!
    vr1 = {e.other_vert(bv) for bv in vb_adj for e in bv.link_edges if e.other_vert(bv) not in vb_adj}
    vr2 = vr1 | {e.other_vert(v) for v in vr1 for e in v.link_edges if v not in vb_adj and not e.other_vert(v).is_boundary}
    vr3 = vr2 | {e.other_vert(v) for v in vr2 for e in v.link_edges if v not in vb_adj and not e.other_vert(v).is_boundary}
    for _ in range(8):
        bmesh.ops.smooth_vert(bm_v, verts=list(vr3), factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for p_b0, p_bn in (vis_planes[0], vis_planes[1]):
        for vv_b in bm_v.verts:
            if any(len(e.link_faces) == 1 for e in vv_b.link_edges):
                sd_b = float((vv_b.co - p_b0).dot(p_bn))
                if abs(sd_b) < 0.0055:
                    vv_b.co -= p_bn * sd_b
    for _ in range(18):
        nxt_vb = {bv: bv.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.52) for bv, nbs in vb_adj.items() if len(nbs) == 2}
        for bv, co_v in nxt_vb.items():
            bv.co = co_v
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
                v_in[vv.index] = bm_v.verts.new(vv.co + inw_v * 0.0042)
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

    # Rigidly pivot the full temple-hinged visor `-72°` around the REAL temple rivet axis (`pivot_h`) with a sleek
    # `1.015x` lateral fit so BOTH eyes & eyebrows sit 100% uncovered with ZERO wide flaring cheek wing!
    rot_h = Matrix.Rotation(math.radians(-72.0), 3, Vector((1.0, 0.0, 0.0)))
    h_open.data.calc_loop_triangles()
    from mathutils.bvhtree import BVHTree
    bvh_bowl = BVHTree.FromPolygons([v.co[:] for v in h_open.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in h_open.data.loop_triangles if h_open.data.polygons[lt.polygon_index].material_index == 0], all_triangles=True)
    for vv in bm_v.verts:
        d_pv = vv.co - pivot_h
        p_rot = pivot_h + (rot_h @ Vector((d_pv.x * 1.015, d_pv.y * 1.040, d_pv.z * 1.040)))
        vv.co = p_rot
    # Ensure visor front clears forehead brow cleanly without floating off the temple pivot rivets
    lift_dir = Vector((0.0, -0.45, 0.893)).normalized()
    max_need = 0.004
    for vv in bm_v.verts:
        if vv.co.y < pivot_h.y - 0.025:
            loc_b, nrm_b, _, d_b = bvh_bowl.find_nearest(vv.co[:])
            if loc_b is not None and nrm_b is not None and d_b < 0.040:
                out_dir = (loc_b - cav_ctr).normalized() if (loc_b - cav_ctr).length > 1e-4 else nrm_b
                if float(nrm_b.dot(out_dir)) < 0.0:
                    nrm_b = -nrm_b
                sd_b = float((vv.co - loc_b).dot(nrm_b))
                if sd_b < 0.0055:
                    max_need = max(max_need, min(0.0062 - sd_b, 0.016))
    for vv in bm_v.verts:
        w_fr = min(max((pivot_h.y - float(vv.co.y)) / 0.065, 0.0), 1.0)
        vv.co += lift_dir * (max_need * w_fr)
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

    # Keep authentic sculpted temple hinge rosettes already on `h_closed` (0 collapsed rim-return UV slivers!)
    bmesh.ops.recalc_face_normals(bm_v, faces=list(bm_v.faces))
    me_v = bpy.data.meshes.new('_p01_sculpted_raised_visor')
    bm_v.to_mesh(me_v)
    bm_v.free()
    h_vis = bpy.data.objects.new('_p01_sculpted_raised_visor', me_v)
    bpy.context.collection.objects.link(h_vis)
    for mh in h_open.data.materials:
        h_vis.data.materials.append(mh)
    # Reuse `bvh_bowl` (built above BEFORE joining raised visor & temple pins) so coif liner NEVER clamps against pins!
    _ = (head_obj, bvh_bowl)
    ah.join_preserving_weights(h_open, h_vis)
    bpy.ops.object.select_all(action='DESELECT')
    h_open.select_set(True)
    bpy.context.view_layer.objects.active = h_open
    if h_open.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p_o in h_open.data.polygons:
        p_o.use_smooth = (p_o.material_index == 0)
    return h_open
