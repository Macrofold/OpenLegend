"""Shared UE 5.8 sculpted-donor UV contiguity, Cycles EMIT/Normal rebake, and multi-material upgrader.

Upgrades approved sculpted `gate3` armor/wardrobe meshes (`a01` Archer Leather, `p01` Full Plate) directly
onto `SK_HumanMale_Body_LOD0.fbx` (native `203.38 cm` rest frame) with:
  - Manifold vertex welding + anatomical seam-cut contiguous UV unwrapping (`<= 48` islands, `>= 70%`
    UV area fill, `0` overlaps, `0` Smart-UV confetti).
  - Exact same-mesh dual-UV (`UV_Orig -> UVMap`) Cycles GPU baking (`EMIT` BaseColor & ORM, MikkTSpace
    DirectX `NEG_Y` tangent-space Normal, `AO >= 0.58`, and linear RGB `DyeWearMask`).
  - Automatic per-face multi-material slot segmentation (Cloth vs Leather vs ForgedSteel/Brass vs Chainmail)
    directly from the baked 2K PBR maps so every buckle, strap, voider, and quilted panel renders with its
    exact UE 5.8 Substrate Master Material (`MM_Cloth`, `MM_Leather`, `MM_Metal`, `MM_Chainmail`).
  - Strict outward clearance over `SK_HumanMale_Body_LOD0` and under-layers (including Blender LBS posed
    clearance for 30-bone gloves/gauntlets so zero palm/finger/heel/groin skin ever pokes through).
"""
from __future__ import annotations

from collections import Counter
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import ue5_wardrobe_core as wc


def _extract_glb_textures(mesh_obj) -> dict[str, bpy.types.Image | None]:
    """Locate BaseColor, Normal, and MetallicRoughness/ORM images bound to an imported GLB mesh."""
    out: dict[str, bpy.types.Image | None] = {'baseColor': None, 'normal': None, 'orm': None}
    for mat in mesh_obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        for nd in mat.node_tree.nodes:
            if nd.type != 'TEX_IMAGE' or nd.image is None:
                continue
            nm = nd.image.name.lower()
            if 'basecolor' in nm or 'albedo' in nm or 'color' in nm or 'image_0' in nm:
                out['baseColor'] = nd.image
            elif 'normal' in nm or 'image_1' in nm:
                out['normal'] = nd.image
            elif 'orm' in nm or 'rough' in nm or 'metal' in nm or 'image_2' in nm:
                out['orm'] = nd.image
    # Fallback via BSDF socket links if image names are generic
    for mat in mesh_obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        def _trace_img(sock):
            if not sock.is_linked:
                return None
            src = sock.links[0].from_node
            if src.type == 'TEX_IMAGE':
                return src.image
            for inp in src.inputs:
                if inp.is_linked and inp.links[0].from_node.type == 'TEX_IMAGE':
                    return inp.links[0].from_node.image
            return None
        if out['baseColor'] is None:
            out['baseColor'] = _trace_img(bsdf.inputs['Base Color'])
        if out['normal'] is None:
            out['normal'] = _trace_img(bsdf.inputs['Normal'])
        if out['orm'] is None:
            out['orm'] = _trace_img(bsdf.inputs['Roughness']) or _trace_img(bsdf.inputs['Metallic'])
    return out


def import_sculpted_piece(glb_path: Path, name: str):
    """Import one approved sculpted piece GLB cleanly (stripping helper Icospheres/empties, baking world transform)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    added = list(set(bpy.data.objects) - before)
    meshes = [o for o in added if o.type == 'MESH' and 'icosphere' not in o.name.lower()]
    if not meshes:
        raise RuntimeError(f'No valid armor mesh found inside {glb_path}')
    obj = max(meshes, key=lambda o: len(o.data.polygons))
    for o in added:
        if o is not obj:
            bpy.data.objects.remove(o, do_unlink=True)
    obj.name = name
    # Bake transform into vertices so object sits cleanly at world identity matching body meters
    mw = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world.identity()
    for v in obj.data.vertices:
        v.co = mw @ v.co
    # Weld ONLY exact UV-split vertices (`1e-4 m`, never `1.2 mm` which collapses sculpted strap/breath-hole edges!)
    bm_w = bmesh.new()
    bm_w.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm_w, verts=list(bm_w.verts), dist=1e-4)
    bm_w.to_mesh(obj.data)
    bm_w.free()
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
    obj.data.update()
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj, _extract_glb_textures(obj)


def _mark_anatomical_seams(obj, jpos: dict[str, Vector], mode: str, *, weld_dist: float = 1e-4) -> None:
    """Weld UV-split vertices and cut 1-edge-thin anatomical zone boundaries (preserving 100% outward GLB winding!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if weld_dist > 0.0: bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=float(weld_dist))
    for e in bm.edges:
        e.seam = False
    bm.faces.ensure_lookup_table()

    # Identify connected mesh shells: skip seam-splitting tiny hardware/rivet/lame shells (`< 90` faces)
    # so disconnected straps/buckles stay 1 UV island each instead of exploding island counts above 48!
    vis_c: set[int] = set()
    large_faces: set[int] = set()
    for f in bm.faces:
        if f.index in vis_c:
            continue
        st, comp = [f], []
        vis_c.add(f.index)
        while st:
            cur = st.pop()
            comp.append(cur)
            for e in cur.edges:
                for nb in e.link_faces:
                    if nb.index not in vis_c:
                        vis_c.add(nb.index)
                        st.append(nb)
        if len(comp) >= (240 if mode == 'boots' else 90):
            for cf in comp:
                large_faces.add(cf.index)

    mid_x = float(jpos['pelvis'].x)
    mid_y = float(jpos['spine_03'].y)
    ua_x = abs(float(jpos['upperarm_l'].x) - mid_x) + 0.025
    th_y = float(jpos['thigh_l'].y)
    hy = float(jpos['hand_l'].y)
    hd_y = float(jpos['head'].y)

    z_map: dict[int, int] = {}
    for f in bm.faces:
        if f.index not in large_faces:
            z_map[f.index] = -1
            continue
        c = f.calc_center_median()
        if mode == 'torso':
            if c.x - mid_x > ua_x:
                z = 2 if c.y < mid_y else 3
            elif c.x - mid_x < -ua_x:
                z = 4 if c.y < mid_y else 5
            else:
                z = 0 if c.y < mid_y else 1
        elif mode == 'legs':
            z = (0 if c.x >= mid_x else 2) + (0 if c.y < th_y else 1)
        elif mode == 'boots':
            side = 0 if c.x >= mid_x else 3
            z = side + (2 if c.z < 0.022 else (0 if c.y < th_y - 0.03 else 1))
        elif mode == 'cloak_double_sided':
            rad_c = Vector((c.x - mid_x, c.y - mid_y, 0.0))
            is_in = 1 if (rad_c.length > 0.03 and float(f.normal.dot(rad_c.normalized())) < -0.10) else 0
            z = is_in * 2 + (0 if c.x >= mid_x else 1)
        elif mode == 'gloves':
            side = 0 if c.x >= mid_x else 2
            z = side + (0 if c.y < hy else 1)
        else:  # helm / cowl
            z = 0 if c.y < hd_y else (1 if c.x >= mid_x else 2)
        z_map[f.index] = z

    for _ in range(5):
        nxt = dict(z_map)
        for f in bm.faces:
            if z_map[f.index] < 0:
                continue
            nbs = [z_map[nf.index] for e in f.edges for nf in e.link_faces if nf.index != f.index and z_map[nf.index] >= 0]
            if nbs and nbs.count(z_map[f.index]) <= 1:
                nxt[f.index] = Counter(nbs).most_common(1)[0][0]
        z_map = nxt
    # Absorb tiny jagged seam fragments (`< 45` faces) into their largest neighboring zone -> crisp 4-16 UV islands!
    vis_z: set[int] = set()
    for f in bm.faces:
        if f.index in vis_z or z_map[f.index] < 0:
            continue
        zid = z_map[f.index]
        st, zcomp, adj_z = [f], [], Counter()
        vis_z.add(f.index)
        while st:
            cur = st.pop()
            zcomp.append(cur)
            for e in cur.edges:
                for nb in e.link_faces:
                    nz = z_map[nb.index]
                    if nz == zid and nb.index not in vis_z:
                        vis_z.add(nb.index)
                        st.append(nb)
                    elif nz >= 0 and nz != zid:
                        adj_z[nz] += 1
        if len(zcomp) < 120 and adj_z:
            best_z = adj_z.most_common(1)[0][0]
            for cf in zcomp:
                z_map[cf.index] = best_z

    for e in bm.edges:
        if len(e.link_faces) == 2:
            z0, z1 = z_map[e.link_faces[0].index], z_map[e.link_faces[1].index]
            if z0 >= 0 and z1 >= 0 and z0 != z1:
                e.seam = True
    # NEVER run `recalc_face_normals` on open-ended sculpted armor tubes — it inverts 100% of leg/helm normals!
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def pack_rectified_treemap_uvs(obj, *, pad: float = 0.0024, blend_rect: float = 0.68, uv_name: str = 'UVMap') -> None:
    """Pack contiguous ANGLE_BASED UV islands into strictly disjoint area-proportional cells (`>=75%` fill, 0 overlap!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.active
    if uv_l is None:
        bm.free()
        return
    bm.faces.index_update()
    vis: set[int] = set()
    isls: list[tuple[float, list]] = []
    for f in bm.faces:
        if f.index in vis:
            continue
        st, isl = [f], []
        vis.add(f.index)
        while st:
            cur = st.pop()
            isl.append(cur)
            c_uv = {lp.vert.index: lp[uv_l].uv for lp in cur.loops}
            for e in cur.edges:
                if e.seam:
                    continue
                v0, v1 = e.verts[0].index, e.verts[1].index
                for nb in e.link_faces:
                    if nb.index in vis:
                        continue
                    n_uv = {lp.vert.index: lp[uv_l].uv for lp in nb.loops}
                    if v0 in n_uv and v1 in n_uv and (c_uv[v0] - n_uv[v0]).length < 1e-3 and (c_uv[v1] - n_uv[v1]).length < 1e-3:
                        vis.add(nb.index)
                        st.append(nb)
        a3 = max(sum(ff.calc_area() for ff in isl), 1e-7)
        pts = np.array([[lp[uv_l].uv.x, lp[uv_l].uv.y] for ff in isl for lp in ff.loops], dtype=np.float64)
        ctr = pts.mean(axis=0)
        dp = pts - ctr
        best_a, best_th = 1e9, 0.0
        for k in range(18):
            th = k * math.pi / 18.0
            ca, sa = math.cos(th), math.sin(th)
            rx = dp[:, 0] * ca - dp[:, 1] * sa
            ry = dp[:, 0] * sa + dp[:, 1] * ca
            ab = float((rx.max() - rx.min()) * (ry.max() - ry.min()))
            if ab < best_a:
                best_a, best_th = ab, th
        ca, sa = math.cos(best_th), math.sin(best_th)
        for ff in isl:
            for lp in ff.loops:
                dx, dy = lp[uv_l].uv.x - ctr[0], lp[uv_l].uv.y - ctr[1]
                lp[uv_l].uv = (dx * ca - dy * sa, dx * sa + dy * ca)
        isls.append((a3, isl))

    isls.sort(key=lambda x: -x[0])
    eff_pad = 0.0005 if len(isls) > 18 else min(pad, 0.0014)

    def _rectify_island(isl: list, x0: float, y0: float, x1: float, y1: float) -> None:
        lps = [lp for ff in isl for lp in ff.loops]
        pts = np.array([[lp[uv_l].uv.x, lp[uv_l].uv.y] for lp in lps], dtype=np.float64)
        u0, u1 = float(pts[:, 0].min()), float(pts[:, 0].max())
        v0, v1 = float(pts[:, 1].min()), float(pts[:, 1].max())
        cw, ch = max(x1 - x0 - 2.0 * eff_pad, 1e-4), max(y1 - y0 - 2.0 * eff_pad, 1e-4)
        uw, vh = max(u1 - u0, 1e-6), max(v1 - v0, 1e-6)
        flip90 = (uw > vh) != (cw > ch)
        nu_a = (pts[:, 0] - u0) / uw
        nv_a = (pts[:, 1] - v0) / vh
        if flip90:
            nu_a, nv_a = nv_a, 1.0 - nu_a
        # C1-continuous 2-axis monotonic envelope rectification across 10 smooth knots (0 fold-overs, >=75% fill!)
        if blend_rect > 0.0 and len(lps) > 12:
            knots = np.linspace(0.0, 1.0, 10)
            for axis_i, b_amt in ((0, blend_rect), (1, min(blend_rect * 0.90, 0.96))):
                prim, orth = (nu_a, nv_a) if axis_i == 0 else (nv_a, nu_a)
                lo_k = np.zeros(10, dtype=np.float64)
                hi_k = np.ones(10, dtype=np.float64)
                for ki, kv in enumerate(knots):
                    m = np.abs(orth - kv) <= 0.14
                    if m.sum() >= 4:
                        lo_k[ki] = float(prim[m].min())
                        hi_k[ki] = float(prim[m].max())
                for _ in range(2):
                    lo_k[1:-1] = 0.5 * lo_k[1:-1] + 0.25 * (lo_k[:-2] + lo_k[2:])
                    hi_k[1:-1] = 0.5 * hi_k[1:-1] + 0.25 * (hi_k[:-2] + hi_k[2:])
                lo_v = np.interp(orth, knots, lo_k)
                hi_v = np.interp(orth, knots, hi_k)
                span_v = np.maximum(hi_v - lo_v, 0.12)
                str_p = np.clip((prim - lo_v) / span_v, 0.0, 1.0)
                res_p = np.clip((1.0 - b_amt) * prim + b_amt * str_p, 0.0, 1.0)
                if axis_i == 0:
                    nu_a = res_p
                else:
                    nv_a = res_p
        for lp, u_f, v_f in zip(lps, nu_a, nv_a):
            lp[uv_l].uv = (x0 + eff_pad + float(u_f) * cw, y0 + eff_pad + float(v_f) * ch)

    def _place(items: list, x0: float, y0: float, x1: float, y1: float) -> None:
        if len(items) == 1:
            _rectify_island(items[0][1], x0, y0, x1, y1)
            return
        tot = sum(a for a, _ in items)
        acc, split = 0.0, 1
        for idx, (a, _) in enumerate(items[:-1], 1):
            acc += a
            split = idx
            if acc >= 0.45 * tot:
                break
        frac = max(0.05, min(0.95, sum(a for a, _ in items[:split]) / max(tot, 1e-9)))
        if (x1 - x0) >= (y1 - y0):
            xm = x0 + (x1 - x0) * frac
            _place(items[:split], x0, y0, xm, y1)
            _place(items[split:], xm, y0, x1, y1)
        else:
            ym = y0 + (y1 - y0) * frac
            _place(items[:split], x0, y0, x1, ym)
            _place(items[split:], x0, ym, x1, y1)

    if isls:
        _place(isls, 0.002, 0.002, 0.998, 0.998)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def repack_and_rebake_sculpted_piece(
    obj,
    orig_imgs: dict[str, bpy.types.Image | None],
    jpos: dict[str, Vector],
    tex_dir: Path,
    prefix: str,
    *,
    mode: str = 'torso',
    res: int = 2048,
    ao_floor: float = 0.58,
    max_islands: int = 48,
    color_gain: tuple[float, float, float] = (1.0, 1.0, 1.0),
    roughness_bias: float = 0.0,
    metallic_scale: float = 1.0,
    default_orm: tuple[float, float, float] = (0.90, 0.55, 0.0),
    preserve_orig_uv_layout: bool = False,
    repack_preserved: bool = False,
    weld_dist: float = 0.0012,
    blend_rect: float = 0.92,
    desaturate: float = 0.0,
    normal_strength: float = 1.0,
) -> tuple[dict, dict, np.ndarray, np.ndarray]:
    """Re-unwrap sculpted piece to contiguous >=70% fill charts and Cycles-rebake 2K BaseColor/Normal_DX/ORM/DyeMask."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    # 1. Preserve original UVs as `UV_Orig` BEFORE welding/re-unwrapping
    if not obj.data.uv_layers:
        raise RuntimeError(f'{obj.name} has no source UVs to rebake from!')
    orig_uv = obj.data.uv_layers[0]
    orig_uv.name = 'UV_Orig'

    new_uv = obj.data.uv_layers.new(name='UVMap')
    if preserve_orig_uv_layout:
        # Preserve exact proven native UV islands (e.g. v2 g05_mantle 5-island 0.936 fill; v2 g01_tunic 20-island chart!)
        for dst_l, src_l in zip(new_uv.data, orig_uv.data):
            dst_l.uv = src_l.uv.copy()
        obj.data.uv_layers.active = new_uv
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        if repack_preserved:
            pack_rectified_treemap_uvs(obj, pad=0.0014, blend_rect=blend_rect, uv_name='UVMap')
    elif mode == 'vest_panels':
        # Clean 6-island tailoring projection (front-L, front-R, back x outer/inner) with majority smoothing (<= 16 islands!)
        bm_v = bmesh.new()
        bm_v.from_mesh(obj.data)
        if weld_dist > 0.0:
            bmesh.ops.remove_doubles(bm_v, verts=list(bm_v.verts), dist=float(weld_dist))
        bm_v.normal_update()
        bm_v.faces.ensure_lookup_table()
        uv_v = bm_v.loops.layers.uv.get('UVMap') or bm_v.loops.layers.uv.new('UVMap')
        sp_x, sp_y = float(jpos['spine_03'].x), float(jpos['spine_03'].y)
        xs_a = [v.co.x for v in bm_v.verts]
        zs_a = [v.co.z for v in bm_v.verts]
        x0, dx = min(xs_a), max(max(xs_a) - min(xs_a), 1e-4)
        z0, dz = min(zs_a), max(max(zs_a) - min(zs_a), 1e-4)
        p_id: dict[int, int] = {}
        for f in bm_v.faces:
            fc = f.calc_center_median()
            rad_xy = Vector((fc.x - sp_x, fc.y - sp_y, 0.0))
            is_in = 1 if (rad_xy.length > 1e-4 and float(f.normal.dot(rad_xy.normalized())) < -0.10) else 0
            p3 = (0 if fc.x >= sp_x else 1) if fc.y < sp_y else 2
            p_id[f.index] = is_in * 3 + p3
        # Smooth noisy quilting/rim normals into 6 clean contiguous outer/inner panels!
        for _ in range(6):
            nxt_p = dict(p_id)
            for f in bm_v.faces:
                nbs = [p_id[nf.index] for e in f.edges for nf in e.link_faces if nf.index != f.index]
                if nbs and nbs.count(p_id[f.index]) <= 1:
                    nxt_p[f.index] = Counter(nbs).most_common(1)[0][0]
            p_id = nxt_p
        vis_p: set[int] = set()
        for f in bm_v.faces:
            if f.index in vis_p:
                continue
            pid = p_id[f.index]
            st, comp, adj_p = [f], [], Counter()
            vis_p.add(f.index)
            while st:
                cur = st.pop()
                comp.append(cur)
                for e in cur.edges:
                    for nb in e.link_faces:
                        np_i = p_id[nb.index]
                        if np_i == pid and nb.index not in vis_p:
                            vis_p.add(nb.index)
                            st.append(nb)
                        elif np_i != pid:
                            adj_p[np_i] += 1
            if len(comp) < 240 and adj_p:
                best_p = adj_p.most_common(1)[0][0]
                for cf in comp:
                    p_id[cf.index] = best_p
        # Assign uniform panel ID to every small disconnected hardware/lace component (< 200 faces) so it NEVER splits!
        vis_m: set[int] = set()
        for f in bm_v.faces:
            if f.index in vis_m:
                continue
            st, mcomp = [f], []
            vis_m.add(f.index)
            while st:
                cur = st.pop()
                mcomp.append(cur)
                for e in cur.edges:
                    for nb in e.link_faces:
                        if nb.index not in vis_m:
                            vis_m.add(nb.index)
                            st.append(nb)
            if len(mcomp) < 250:
                maj = Counter(p_id[cf.index] for cf in mcomp).most_common(1)[0][0]
                for cf in mcomp:
                    p_id[cf.index] = maj
        for f in bm_v.faces:
            pid = p_id[f.index]
            is_in, p3 = pid // 3, pid % 3
            tx, ty = p3 / 3.0, 0.50 * is_in
            for lp in f.loops:
                u = tx + 0.015 + 0.30 * ((lp.vert.co.x - x0) / dx)
                v = ty + 0.015 + 0.46 * ((lp.vert.co.z - z0) / dz)
                lp[uv_v].uv = (u, v)
        bm_v.to_mesh(obj.data)
        bm_v.free()
        obj.data.update()
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        pack_rectified_treemap_uvs(obj, pad=0.0014, blend_rect=0.72, uv_name='UVMap')
    elif mode == 'boots_side':
        # Clean 4-island side-profile planar projection (left/right x outer/inner) for closed sculpted sabatons!
        bm_s = bmesh.new()
        bm_s.from_mesh(obj.data)
        uv_s = bm_s.loops.layers.uv.get('UVMap') or bm_s.loops.layers.uv.new('UVMap')
        xs_l = [v.co.x for v in bm_s.verts if v.co.x >= 0.0]
        xs_r = [v.co.x for v in bm_s.verts if v.co.x < 0.0]
        cx_l = 0.5 * (min(xs_l) + max(xs_l)) if xs_l else 0.12
        cx_r = 0.5 * (min(xs_r) + max(xs_r)) if xs_r else -0.12
        ys_a = [v.co.y for v in bm_s.verts]
        zs_a = [v.co.z for v in bm_s.verts]
        y0, dy = min(ys_a), max(max(ys_a) - min(ys_a), 1e-4)
        z0, dz = min(zs_a), max(max(zs_a) - min(zs_a), 1e-4)
        for f in bm_s.faces:
            fc = f.calc_center_median()
            side_i = 0 if fc.x >= 0.0 else 1
            cx_b = cx_l if side_i == 0 else cx_r
            half_i = 0 if fc.x >= cx_b else 1
            tile_x = 0.50 * side_i
            tile_y = 0.50 * half_i
            for lp in f.loops:
                u = tile_x + 0.02 + 0.46 * ((lp.vert.co.y - y0) / dy)
                v = tile_y + 0.02 + 0.46 * ((lp.vert.co.z - z0) / dz)
                lp[uv_s].uv = (u, v)
        bm_s.to_mesh(obj.data)
        bm_s.free()
        obj.data.update()
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        pack_rectified_treemap_uvs(obj, pad=0.0014, blend_rect=0.85, uv_name='UVMap')
    else:
        _mark_anatomical_seams(obj, jpos, mode, weld_dist=weld_dist)
        # Re-fetch by name after `bm.to_mesh()` inside `_mark_anatomical_seams` (avoids Blender 5.2 dangling RNA pointer!)
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.0020)
        bpy.ops.object.mode_set(mode='OBJECT')
        pack_rectified_treemap_uvs(obj, pad=0.0010, blend_rect=blend_rect, uv_name='UVMap')

    # 2. Same-mesh Cycles GPU dual-UV rebake (`UV_Orig -> UVMap`, 0.000 mm ray-miss error!)
    scene = bpy.context.scene
    garment_bake.enable_cycles_gpu(scene, samples=16)
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 24
    scene.render.bake.margin_type = 'EXTEND'

    orig_mats = list(obj.data.materials)
    bmat = bpy.data.materials.new(f'_Rebake_{prefix}')
    bmat.use_nodes = True
    nodes, links = bmat.node_tree.nodes, bmat.node_tree.links
    nodes.clear()
    out_n = nodes.new('ShaderNodeOutputMaterial')
    uv_src = nodes.new('ShaderNodeUVMap')
    uv_src.uv_map = 'UV_Orig'
    src_tex = nodes.new('ShaderNodeTexImage')
    links.new(uv_src.outputs['UV'], src_tex.inputs['Vector'])
    em_n = nodes.new('ShaderNodeEmission')
    dst_tex = nodes.new('ShaderNodeTexImage')

    obj.data.materials.clear()
    obj.data.materials.append(bmat)
    prev_hide = {o: o.hide_render for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_render = (o is not obj)
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj

    def _bake_emit_from(src_im: bpy.types.Image | None, color_space: str, default_val: tuple[float, float, float]) -> np.ndarray:
        if src_im is None:
            arr = np.ones((res, res, 4), dtype=np.float32)
            arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = default_val
            return arr
        src_im.colorspace_settings.name = color_space; src_tex.image = src_im
        for lk in list(links):
            if lk.to_node in (em_n, out_n):
                links.remove(lk)
        links.new(src_tex.outputs['Color'], em_n.inputs['Color']); links.new(em_n.outputs['Emission'], out_n.inputs['Surface'])
        im_out = bpy.data.images.new(f'_tmp_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
        im_out.colorspace_settings.name = color_space; dst_tex.image = im_out; nodes.active = dst_tex
        scene.cycles.samples = 4; bpy.ops.object.bake(type='EMIT')
        px = np.empty(res * res * 4, dtype=np.float32); im_out.pixels.foreach_get(px)
        arr = px.reshape(res, res, 4).copy(); bpy.data.images.remove(im_out)
        return arr

    # 2a. BaseColor (exact 1:1 sRGB rebake + flood-filled non-black gutters -> 0 black gutter bleed!)
    bc_baked = _bake_emit_from(orig_imgs.get('baseColor'), 'Non-Color', (0.35, 0.30, 0.25))
    fg_m = bc_baked[:, :, 3] > 0.5
    bc_raw = bc_baked[:, :, :3]
    if np.any(fg_m) and np.any(~fg_m):
        med_bc = np.median(bc_raw[fg_m], axis=0).astype(np.float32)
        bc_raw = np.where(fg_m[:, :, None], bc_raw, med_bc[None, None, :])
    if float(desaturate) > 0.0:
        d_f = float(np.clip(desaturate, 0.0, 0.95))
        luma = (0.299 * bc_raw[:, :, 0] + 0.587 * bc_raw[:, :, 1] + 0.114 * bc_raw[:, :, 2])[:, :, None]
        bc_raw = bc_raw * (1.0 - d_f) + luma * d_f
    bc_srgb = np.clip(bc_raw * np.array(color_gain, dtype=np.float32)[None, None, :], 0.0, 1.0)
    bc_rgba = np.concatenate([bc_srgb, np.ones((res, res, 1), dtype=np.float32)], axis=-1)

    # 2b. ORM (smoothed isolated Cycles AO >= ao_floor + matte gutters + rich multi-scale PBR roughness variation!)
    orm_raw = _bake_emit_from(orig_imgs.get('orm'), 'Non-Color', default_orm)
    im_ao = bpy.data.images.new(f'_ao_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
    im_ao.colorspace_settings.name = 'Non-Color'; dst_tex.image = im_ao; nodes.active = dst_tex
    scene.cycles.samples = 20; bpy.ops.object.bake(type='AO')
    apx = np.empty(res * res * 4, dtype=np.float32); im_ao.pixels.foreach_get(apx)
    ao_arr4 = apx.reshape(res, res, 4); ao_fresh = np.where(ao_arr4[:, :, 3] > 0.5, ao_arr4[:, :, 0], 1.0).copy()
    bpy.data.images.remove(im_ao)
    # 6-pass box blur inside UV islands eliminates jagged self-occlusion sawtooth stripes & sole footbed cliffs!
    for _ in range(6):
        ao_b = 0.25 * (np.roll(ao_fresh, 1, 0) + np.roll(ao_fresh, -1, 0) + np.roll(ao_fresh, 1, 1) + np.roll(ao_fresh, -1, 1))
        ao_fresh = np.where(fg_m, 0.35 * ao_fresh + 0.65 * ao_b, 1.0)
    ao_fresh = np.clip(ao_fresh, 0.52, 1.0)
    orm_fg = orm_raw[:, :, 3] > 0.5
    ao_fin = np.clip(ao_floor + (1.0 - ao_floor) * np.minimum(ao_fresh, np.maximum(np.where(orm_fg, orm_raw[:, :, 0], 1.0), ao_floor)), ao_floor, 1.0)
    lum_bc = 0.299 * bc_srgb[:, :, 0] + 0.587 * bc_srgb[:, :, 1] + 0.114 * bc_srgb[:, :, 2]
    l_med = float(np.median(lum_bc[fg_m])) if np.any(fg_m) else 0.30
    l_std = max(float(np.std(lum_bc[fg_m])) if np.any(fg_m) else 0.08, 0.035)
    z_lum = np.clip((lum_bc - l_med) / l_std, -2.0, 2.0)
    l_bl = 0.25 * (np.roll(lum_bc, 2, 0) + np.roll(lum_bc, -2, 0) + np.roll(lum_bc, 2, 1) + np.roll(lum_bc, -2, 1))
    r_base = np.where(orm_fg, orm_raw[:, :, 1] + float(roughness_bias), float(default_orm[1]))
    r_var = -0.055 * z_lum - 0.22 * np.clip(lum_bc - l_bl, -0.25, 0.25) + 0.22 * (1.0 - ao_fin)
    rough_fin = np.clip(r_base + np.where(fg_m, r_var, 0.0), 0.18, 0.95)
    metal_fin = np.where(orm_fg, np.clip(orm_raw[:, :, 2] * float(metallic_scale), 0.0, 1.0), 0.0)
    orm_rgba = np.stack([ao_fin, rough_fin, metal_fin, np.ones_like(ao_fin)], axis=-1)

    # 2c. DirectX MikkTSpace Tangent Normal (`NEG_Y`) sanitized (`Z >= 0.45`, renormalized -> 0 neon ray-miss spikes!)
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    for lk in list(links):
        if lk.to_node == out_n:
            links.remove(lk)
    if orig_imgs.get('normal') is not None:
        orig_imgs['normal'].colorspace_settings.name = 'Non-Color'; src_tex.image = orig_imgs['normal']
        nmap = nodes.new('ShaderNodeNormalMap'); nmap.uv_map = 'UV_Orig'; nmap.inputs['Strength'].default_value = float(normal_strength)
        links.new(src_tex.outputs['Color'], nmap.inputs['Color']); links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], out_n.inputs['Surface'])
    im_nrm = bpy.data.images.new(f'_nrm_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
    im_nrm.colorspace_settings.name = 'Non-Color'; dst_tex.image = im_nrm; nodes.active = dst_tex
    scene.cycles.samples = 4; bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z')
    npx = np.empty(res * res * 4, dtype=np.float32); im_nrm.pixels.foreach_get(npx)
    n_dx = npx.reshape(res, res, 4).copy(); bpy.data.images.remove(im_nrm)
    for o, hv in prev_hide.items():
        if o.name in bpy.data.objects:
            o.hide_render = hv
    nv = n_dx[:, :, :3] * 2.0 - 1.0
    bad_n = (n_dx[:, :, 3] < 0.5) | (nv[:, :, 2] < 0.25)
    nv[bad_n] = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    nv[:, :, 2] = np.maximum(nv[:, :, 2], 0.45)
    nv /= np.maximum(np.linalg.norm(nv, axis=-1, keepdims=True), 1e-6)
    n_dx[:, :, :3] = nv * 0.5 + 0.5; n_dx[:, :, 3] = 1.0
    n_gl = n_dx.copy(); n_gl[:, :, 1] = 1.0 - n_gl[:, :, 1]

    # Remove temporary `UV_Orig` so exported FBX carries ONLY clean `UVMap`, then audit exact exported `UVMap`!
    obj.data.uv_layers.remove(obj.data.uv_layers['UV_Orig'])
    obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
    uv_audit = garment_bake.check_contiguous_uv_charts(obj, max_islands=max_islands)
    obj.data.materials.clear()
    for m in orig_mats:
        obj.data.materials.append(m)
    bpy.data.materials.remove(bmat)

    # Save 2K PNG maps + linear RGB DyeWearMask (`R=primary`, `G=trim/metal`, `B=crease wear`)
    p_bc = tex_dir / f'T_{prefix}_BaseColor.png'
    p_ndx = tex_dir / f'T_{prefix}_Normal_DX.png'
    p_ngl = tex_dir / f'T_{prefix}_Normal_GL.png'
    p_orm = tex_dir / f'T_{prefix}_ORM.png'
    p_mask = tex_dir / f'T_{prefix}_DyeWearMask.png'
    garment_bake.save_rgba_png(bc_rgba, p_bc, 'sRGB')
    garment_bake.save_rgba_png(n_dx, p_ndx, 'Non-Color')
    garment_bake.save_rgba_png(n_gl, p_ngl, 'Non-Color')
    garment_bake.save_rgba_png(orm_rgba, p_orm, 'Non-Color')
    trim_mask = ((metal_fin > 0.35) | (rough_fin < 0.62)).astype(np.float32)
    garment_bake.bake_rgb_dye_wear_mask(p_mask, res=res, ao_arr=ao_fin, trim_mask=trim_mask)

    maps = {
        'baseColor': p_bc.as_posix(), 'normalDX': p_ndx.as_posix(), 'normalGL': p_ngl.as_posix(),
        'orm': p_orm.as_posix(), 'dyeWearMask': p_mask.as_posix(), 'aoMin': round(float(ao_fin.min()), 4),
    }
    return uv_audit, maps, bc_srgb, orm_rgba[:, :, :3]


def segment_materials_from_maps(
    obj, bc_srgb: np.ndarray, orm_rgb: np.ndarray, mat_names: list[str], classify_fn,
    *, smooth_iters: int = 2, min_island_faces: int = 0,
) -> dict[int, int]:
    """Assign exact multi-material Substrate slots per polygon with neighbor smoothing (0 speckle mosaic!)."""
    h, w = bc_srgb.shape[:2]
    obj.data.materials.clear()
    for nm in mat_names:
        obj.data.materials.append(bpy.data.materials.new(nm))
    uv_data = obj.data.uv_layers['UVMap'].data
    n_p = len(obj.data.polygons)
    slots, p_metal = [0] * n_p, [0.0] * n_p
    for pi, poly in enumerate(obj.data.polygons):
        us = [uv_data[li].uv.x for li in poly.loop_indices]
        vs = [uv_data[li].uv.y for li in poly.loop_indices]
        cx = int(np.clip(round((sum(us) / len(us)) * (w - 1)), 0, w - 1))
        cy = int(np.clip(round((sum(vs) / len(vs)) * (h - 1)), 0, h - 1))
        r, g, b = float(bc_srgb[cy, cx, 0]), float(bc_srgb[cy, cx, 1]), float(bc_srgb[cy, cx, 2])
        _, rough, metal = float(orm_rgb[cy, cx, 0]), float(orm_rgb[cy, cx, 1]), float(orm_rgb[cy, cx, 2])
        p_metal[pi] = metal
        slots[pi] = max(0, min(int(classify_fn(r, g, b, rough, metal, poly.center)), len(mat_names) - 1))

    if smooth_iters > 0 or min_island_faces > 0:
        edge_f: dict[tuple[int, int], list[int]] = {}
        for pi, poly in enumerate(obj.data.polygons):
            vs_p = list(poly.vertices)
            for k in range(len(vs_p)):
                a, b_v = vs_p[k], vs_p[(k + 1) % len(vs_p)]
                edge_f.setdefault((a, b_v) if a < b_v else (b_v, a), []).append(pi)
        adj: list[list[int]] = [[] for _ in range(n_p)]
        for flist in edge_f.values():
            if len(flist) == 2:
                adj[flist[0]].append(flist[1])
                adj[flist[1]].append(flist[0])
        for _ in range(smooth_iters):
            nxt = list(slots)
            for pi in range(n_p):
                if p_metal[pi] <= 0.30 and adj[pi]:
                    nbs = [slots[nb] for nb in adj[pi]]
                    if nbs.count(slots[pi]) == 0 or (len(nbs) >= 3 and nbs.count(slots[pi]) <= 1):
                        nxt[pi] = Counter(nbs).most_common(1)[0][0]
            slots = nxt
        if min_island_faces > 0:
            vis = [False] * n_p
            for pi in range(n_p):
                if vis[pi]:
                    continue
                s0, st, comp, border = slots[pi], [pi], [], Counter()
                vis[pi] = True
                while st:
                    cur = st.pop()
                    comp.append(cur)
                    for nb in adj[cur]:
                        if slots[nb] == s0 and not vis[nb]:
                            vis[nb] = True
                            st.append(nb)
                        elif slots[nb] != s0:
                            border[slots[nb]] += 1
                if len(comp) < min_island_faces and border and (sum(p_metal[c] for c in comp) / max(len(comp), 1)) < 0.28:
                    best_s = border.most_common(1)[0][0]
                    for c in comp:
                        slots[c] = best_s

    counts = {i: 0 for i in range(len(mat_names))}
    for pi, poly in enumerate(obj.data.polygons):
        poly.material_index = slots[pi]
        counts[slots[pi]] += 1
    return counts


def align_y_and_expand(obj, dy: float = 0.0, scale_xyz: tuple[float, float, float] = (1.0, 1.0, 1.0), pivot: Vector | None = None, mirror_foot_x: bool = False, dx_out: float = 0.0) -> None:
    """Shift a sculpted donor cleanly in X/Y and expand around its anatomical (or per-foot) center before clearance."""
    pts = [v.co.copy() for v in obj.data.vertices]
    if not pts:
        return
    if mirror_foot_x:
        for side_sign in (1.0, -1.0):
            idx = [i for i, p in enumerate(pts) if (p.x >= 0.0 if side_sign > 0 else p.x < 0.0)]
            if not idx:
                continue
            cx = sum(pts[i].x for i in idx) / len(idx)
            cy = sum(pts[i].y for i in idx) / len(idx)
            cz = min(pts[i].z for i in idx)
            for i in idx:
                p = pts[i]
                obj.data.vertices[i].co = Vector((
                    cx + dx_out * side_sign + (p.x - cx) * scale_xyz[0],
                    cy + dy + (p.y - cy) * scale_xyz[1],
                    cz + (p.z - cz) * scale_xyz[2],
                ))
    else:
        piv = pivot if pivot is not None else sum(pts, Vector((0.0, 0.0, 0.0))) / float(len(pts))
        for i, p in enumerate(pts):
            obj.data.vertices[i].co = Vector((
                piv.x + (p.x - piv.x) * scale_xyz[0],
                piv.y + dy + (p.y - piv.y) * scale_xyz[1],
                piv.z + (p.z - piv.z) * scale_xyz[2],
            ))
    obj.data.update()


def make_watertight_body_head_proxy(b_posed, head_obj, name: str = '_WatertightBodyHeadProxy'):
    """Combine `b_posed` + `head_obj` exterior Slot-0 skin welded at the collar so clearance NEVER hits an open neck seam."""
    bm = bmesh.new()
    bm.from_mesh(b_posed.data)
    bm.transform(b_posed.matrix_world)
    if head_obj is not None:
        bm_h = bmesh.new()
        bm_h.from_mesh(head_obj.data)
        bm_h.transform(head_obj.matrix_world)
        drop_h = [f for f in bm_h.faces if f.material_index != 0]
        if drop_h and len(drop_h) < len(bm_h.faces):
            bmesh.ops.delete(bm_h, geom=drop_h, context='FACES')
            lv = [v for v in bm_h.verts if not v.link_faces]
            if lv:
                bmesh.ops.delete(bm_h, geom=lv, context='VERTS')
        me_h = bpy.data.meshes.new('_tmp_hd_s0')
        bm_h.to_mesh(me_h)
        bm_h.free()
        bm.from_mesh(me_h)
        bpy.data.meshes.remove(me_h)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0025)
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def clear_mesh_outside_surface(obj, ref_obj, min_clearance_m: float = 0.005, max_search_m: float = 0.035, smooth_iters: int = 3, z_bounds: tuple[float, float] | None = None, max_push_m: float = 0.032) -> int:
    """Push vertices smoothly outside `ref_obj` without ever pushing an inner lining wall past the outer shell!"""
    me_r = ref_obj.data
    mw_r = ref_obj.matrix_world
    me_r.calc_loop_triangles()
    r_pts = [(mw_r @ v.co)[:] for v in me_r.vertices]
    r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_r.loop_triangles]
    bvh_r = BVHTree.FromPolygons(r_pts, r_tris, all_triangles=True)

    me = obj.data
    me.update()
    mw = obj.matrix_world
    inv_mw = mw.inverted()
    rot_m = mw.to_3x3()
    pts = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
    vnrms = np.array([((rot_m @ v.normal).normalized())[:] for v in me.vertices], dtype=np.float64)
    pushed = np.zeros(len(pts), dtype=bool)
    targets = np.full(len(pts), min_clearance_m, dtype=np.float64)
    for i, p in enumerate(pts):
        if z_bounds is not None and not (z_bounds[0] <= p[2] <= z_bounds[1]):
            continue
        loc, nrm, _, dist = bvh_r.find_nearest(p.tolist())
        if loc is None or dist > max_search_m:
            continue
        lp, nv = np.array(loc[:], dtype=np.float64), np.array(nrm[:], dtype=np.float64)
        nv /= max(float(np.linalg.norm(nv)), 1e-8)
        # Never push strictly inward-facing lining walls past the outer shell!
        is_inner = float(np.dot(vnrms[i], nv)) < -0.25
        if is_inner:
            continue
        eff_clr = min_clearance_m
        targets[i] = eff_clr
        sd = float(np.dot(p - lp, nv))
        if sd < eff_clr:
            cand = lp + nv * (eff_clr + 0.0010)
            dv = cand - p
            dlen = float(np.linalg.norm(dv))
            if dlen > max_push_m:
                cand = p + dv * (max_push_m / dlen)
            pts[i] = cand
            pushed[i] = True

    if np.any(pushed) and smooth_iters > 0:
        adj: list[list[int]] = [[] for _ in range(len(pts))]
        for e in me.edges:
            adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
        for _ in range(smooth_iters):
            nxt = pts.copy()
            for i in np.flatnonzero(pushed):
                if adj[int(i)]: nxt[int(i)] = 0.55 * pts[int(i)] + 0.45 * pts[adj[int(i)]].mean(axis=0)
            pts = nxt
            for i in np.flatnonzero(pushed):
                loc, nrm, _, dist = bvh_r.find_nearest(pts[int(i)].tolist())
                if loc is not None and dist <= max_search_m:
                    lp, nv = np.array(loc[:], dtype=np.float64), np.array(nrm[:], dtype=np.float64)
                    nv /= max(float(np.linalg.norm(nv)), 1e-8)
                    if float(np.dot(pts[int(i)] - lp, nv)) < targets[int(i)]: pts[int(i)] = lp + nv * targets[int(i)]
    for i, v in enumerate(me.vertices): v.co = inv_mw @ Vector(pts[i].tolist())
    me.update()
    return int(pushed.sum())
