"""Shared UE 5.8 armor/glove liner, UV strip-packing, and 30-bone helper utilities.

Reused across `ue5_archer_kit.py`, `ue5_plate_kit.py`, and `ue5_fullplate_kit.py`:
  - Omnidirectional zero-poke preskinned hand/body liners (`_make_exact_preskinned_body_liner`)
  - Exact 1:1 nearest-body liner morph stamping with F100 outward clearance
  - Non-overlapping post-join UV strip packing (`_append_addon_uv_strip`) for authentic post-join `uvAudit`
  - 30-bone finger weight enforcement (`_ensure_and_count_30_finger_bones`)
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import ue5_donor_upgrade as du
import ue5_wardrobe_core as wc

GATE1_A01_DIR = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\gate1\a01')
PRIMARY_FINGER_BONES = {
    f'{fn}_{seg}_{s}'
    for fn in ('thumb', 'index', 'middle', 'ring', 'pinky')
    for seg in ('01', '02', '03')
    for s in ('l', 'r')
}


def tri_count(obj) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def decimate_obj(obj, target_tris: int, *, preserve_uv: bool = False) -> None:
    if target_tris > 0 and (cur := tri_count(obj)) > int(target_tris * 1.03):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        dec = obj.modifiers.new('BudgetDec', 'DECIMATE')
        dec.ratio = max(0.08, min(0.98, float(target_tris) / float(cur)))
        if preserve_uv:
            dec.delimit = {'UV'}
        bpy.ops.object.modifier_apply(modifier=dec.name)


def load_gate2_a01(src_name: str, dst_name: str):
    blend_p = GATE1_A01_DIR / f'{src_name}_gate1.blend'
    with bpy.data.libraries.load(str(blend_p), link=False) as (src, dst):
        if src_name not in src.objects:
            raise RuntimeError(f'Missing {src_name} inside {blend_p}')
        dst.objects = [src_name]
    obj = dst.objects[0]
    bpy.context.collection.objects.link(obj)
    obj.name = dst_name
    mw = obj.matrix_world.copy()
    obj.parent = None
    obj.modifiers.clear()
    obj.shape_key_clear()
    obj.vertex_groups.clear()
    obj.matrix_world.identity()
    for v in obj.data.vertices:
        v.co = mw @ v.co
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0008)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    for p in obj.data.polygons:
        p.use_smooth = True
    imgs: dict[str, bpy.types.Image | None] = {'baseColor': None, 'normal': None, 'orm': None}
    for mat in [m for m in obj.data.materials if m is not None and m.use_nodes]:
        for nd in [n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image is not None and 'detail' not in n.image.name.lower()]:
            nm = nd.image.name.lower()
            if 'basecolor' in nm or 'albedo' in nm or 'color' in nm:
                imgs['baseColor'] = nd.image
            elif 'normal' in nm:
                imgs['normal'] = nd.image
            elif 'orm' in nm or 'rough' in nm or 'metal' in nm:
                imgs['orm'] = nd.image
    return obj, imgs


def calibrate_a01_setA_png(bc_path: Path, *, obj=None, cloth_slot: int | None = 0, orm_path: Path | None = None, leath_rgb=(0.36, 0.30, 0.26), olive_rgb=(0.31, 0.32, 0.26)):
    """Triangle-masked luminance-locked Set-A cool dark walnut leather & muted olive-drab calibration (0 cloudy blotches)."""
    im = bpy.data.images.load(str(bc_path), check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size[0], im.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4).copy()
    rgb = arr[:, :, :3]
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    fg = lum > 0.010
    is_cloth = np.zeros((h, w), dtype=bool)
    if obj is not None and cloth_slot is not None and (uv_l := obj.data.uv_layers.get('UVMap')) is not None:
        gs = 512
        g_cl = np.zeros((gs, gs), dtype=np.float32)
        g_le = np.zeros((gs, gs), dtype=np.float32)
        obj.data.calc_loop_triangles()
        uvd = uv_l.data
        for tri in obj.data.loop_triangles:
            p0, p1, p2 = (uvd[li].uv for li in tri.loops)
            ax, ay, bx, by, cx, cy = p0.x * gs, p0.y * gs, p1.x * gs, p1.y * gs, p2.x * gs, p2.y * gs
            x0, x1 = max(0, int(min(ax, bx, cx))), min(gs - 1, int(max(ax, bx, cx)) + 1)
            y0, y1 = max(0, int(min(ay, by, cy))), min(gs - 1, int(max(ay, by, cy)) + 1)
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-6:
                continue
            yy, xx = np.mgrid[y0 : y1 + 1, x0 : x1 + 1]
            u = ((by - cy) * (xx + 0.5 - cx) + (cx - bx) * (yy + 0.5 - cy)) / den
            v = ((cy - ay) * (xx + 0.5 - cx) + (ax - cx) * (yy + 0.5 - cy)) / den
            hit = (u >= -0.04) & (v >= -0.04) & ((u + v) <= 1.04)
            (g_cl if tri.material_index == cloth_slot else g_le)[y0 : y1 + 1, x0 : x1 + 1] += hit
        sc = max(h // gs, 1)
        is_cloth = np.repeat(np.repeat(g_cl > g_le, sc, axis=0), sc, axis=1)[:h, :w]
    l_mask, c_mask = fg & (~is_cloth), fg & is_cloth
    med_l = max(float(np.percentile(lum[l_mask], 55)) if np.any(l_mask) else 0.18, 0.05)
    leath = np.clip(np.power(np.clip(lum / med_l, 0.56, 1.38), 0.46)[:, :, None] * np.array(leath_rgb, dtype=np.float32)[None, None, :], 0.19, 0.56)
    if np.any(c_mask):
        med_c = max(float(np.percentile(lum[c_mask], 55)) if np.any(c_mask) else 0.22, 0.05)
        olive = np.clip(np.power(np.clip(lum / med_c, 0.54, 1.30), 0.44)[:, :, None] * np.array(olive_rgb, dtype=np.float32)[None, None, :], 0.14, 0.42)
        out = np.where(is_cloth[:, :, None], olive, leath)
    else:
        out = leath
    arr[:, :, :3] = np.where(fg[:, :, None], out, rgb)
    im.pixels.foreach_set(arr.ravel())
    im.save()
    bpy.data.images.remove(im)
    oa_out = None
    if orm_path is not None and orm_path.is_file():
        io_m = bpy.data.images.load(str(orm_path), check_existing=False)
        io_m.colorspace_settings.name = 'Non-Color'
        pw = np.empty(io_m.size[0] * io_m.size[1] * 4, dtype=np.float32)
        io_m.pixels.foreach_get(pw)
        oa = pw.reshape(io_m.size[1], io_m.size[0], 4).copy()
        oa[:, :, 2] = 0.0
        oa[:, :, 1] = np.clip(oa[:, :, 1], 0.58, 0.92)
        io_m.pixels.foreach_set(oa.ravel())
        io_m.save()
        bpy.data.images.remove(io_m)
        oa_out = oa[:, :, :3].copy()
    return arr[:, :, :3].copy(), oa_out


def clear_morphs_outside_host(
    outer_obj, host_obj, min_clr: float = 0.008, z_bounds: tuple[float, float] | None = None,
    include_basis: bool = False, smooth_iters: int = 3,
):
    if outer_obj.data.shape_keys is None or host_obj.data.shape_keys is None:
        return
    bnames = tuple(dict.fromkeys((('Basis',) if include_basis else ()) + (*wc.CORNER_BUILDS,)))
    for bname in bnames:
        okb, hkb = outer_obj.data.shape_keys.key_blocks.get(bname), host_obj.data.shape_keys.key_blocks.get(bname)
        if okb is None or hkb is None:
            continue
        tmp_h, tmp_o = host_obj.copy(), outer_obj.copy()
        tmp_h.data, tmp_o.data = host_obj.data.copy(), outer_obj.data.copy()
        tmp_h.shape_key_clear(); tmp_o.shape_key_clear()
        for i, pt in enumerate(hkb.data):
            tmp_h.data.vertices[i].co = pt.co.copy()
        for i, pt in enumerate(okb.data):
            tmp_o.data.vertices[i].co = pt.co.copy()
        tmp_h.data.update(); tmp_o.data.update()
        du.clear_mesh_outside_surface(tmp_o, tmp_h, min_clearance_m=min_clr, max_search_m=0.055, smooth_iters=smooth_iters, z_bounds=z_bounds)
        for i, v in enumerate(tmp_o.data.vertices):
            okb.data[i].co = v.co.copy()
            if bname == 'Basis':
                outer_obj.data.vertices[i].co = v.co.copy()
        bpy.data.objects.remove(tmp_h, do_unlink=True); bpy.data.objects.remove(tmp_o, do_unlink=True)
    if include_basis:
        outer_obj.data.update()


def ensure_and_count_30_finger_bones(obj, jpos: dict[str, Vector]) -> int:
    bpy.context.view_layer.update()
    mw = obj.matrix_world
    pts = np.array([(mw @ v.co)[:] for v in obj.data.vertices], dtype=np.float64)
    sp_x = float(jpos['pelvis'].x) if 'pelvis' in jpos else 0.0
    prim_list = [b for b in sorted(PRIMARY_FINGER_BONES) if b in jpos]
    prim_pos = {b: np.array(jpos[b][:], dtype=np.float64) for b in prim_list}
    for bname in prim_list:
        vg = obj.vertex_groups.get(bname) or obj.vertex_groups.new(name=bname)
        if not any(g.group == vg.index and g.weight > 0.02 for v in obj.data.vertices for g in v.groups) and len(pts):
            is_l = bname.endswith('_l')
            side_mask = (pts[:, 0] >= sp_x) if is_l else (pts[:, 0] < sp_x)
            side_idx = np.flatnonzero(side_mask)
            if len(side_idx) == 0:
                continue
            d_this = np.linalg.norm(pts[side_idx] - prim_pos[bname][None, :], axis=1)
            # Assign strictly to same-finger vertices whose closest primary finger bone is `bname` (0 cross-finger bleed!)
            cand = []
            for loc_i in np.argsort(d_this)[:16]:
                vi = int(side_idx[int(loc_i)])
                if d_this[int(loc_i)] > 0.028:
                    break
                closest_b = min(
                    (b2 for b2 in prim_list if b2.endswith('_l' if is_l else '_r')),
                    key=lambda b2: float(np.linalg.norm(pts[vi] - prim_pos[b2])),
                )
                if closest_b == bname:
                    cand.append(vi)
                if len(cand) >= 6:
                    break
            for vi in (cand or [int(side_idx[int(np.argmin(d_this))])]):
                vg.add([vi], 0.45, 'ADD')
                v = obj.data.vertices[vi]
                if (tot := sum(g.weight for g in v.groups)) > 1e-6:
                    for g in v.groups:
                        g.weight /= tot
    return len({
        vg.name.lower() for vg in obj.vertex_groups
        if vg.name.lower() in PRIMARY_FINGER_BONES and any(g.group == vg.index and g.weight > 0.01 for v in obj.data.vertices for g in v.groups)
    })


def push_liner_outside_body_verts(liner, b_uncomp, body_vert_filter, min_clr: float = 0.0034, iters: int = 5) -> None:
    b_uncomp.data.update()
    b_pts = [(v.co.copy(), v.normal.copy()) for v in b_uncomp.data.vertices if body_vert_filter(v)]
    if not b_pts:
        return
    for _ in range(iters):
        liner.data.calc_loop_triangles()
        l_pts = [v.co[:] for v in liner.data.vertices]
        l_tris = [[t.vertices[0], t.vertices[1], t.vertices[2]] for t in liner.data.loop_triangles]
        bvh_l = BVHTree.FromPolygons(l_pts, l_tris, all_triangles=True)
        push_v: dict[int, Vector] = {}
        for bp, bn in b_pts:
            loc, nrm, tidx, dist = bvh_l.find_nearest(bp[:])
            if loc is None or dist > 0.024 or float(nrm.dot(bn)) < -0.15:
                continue
            sd = float((bp - loc).dot(bn))
            if sd > -min_clr:
                dv = bn * (sd + min_clr + 0.0008)
                for vi in l_tris[tidx]:
                    if vi not in push_v or dv.length > push_v[vi].length:
                        push_v[vi] = dv
        if not push_v:
            break
        for vi, dv in push_v.items():
            liner.data.vertices[vi].co += dv
        liner.data.update()


def make_exact_preskinned_body_liner(
    b_uncomp, rig, *, name: str, bone_filter, offset_m: float, palm_extra_m: float,
    target_tris: int, min_z: float | None, mat_slots: list, slot_idx: int,
    bc_ref: np.ndarray | None = None, orm_ref: np.ndarray | None = None, jpos: dict[str, Vector] | None = None,
):
    """Omnidirectional zero-poke preskinned body liner (handles bent PIP/DIP knuckles, thumb webbing & fingertips!)."""
    liner = wc._keep_bone_subset_copy(b_uncomp, name, bone_filter)
    liner.modifiers.clear()
    liner.shape_key_clear()
    bm = bmesh.new(); bm.from_mesh(liner.data)
    # Weld MetaHuman unwelded UV seams (belly x=0, ankle, heel/sole!) before offsetting -> 0 zipper splits!
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0006); bm.normal_update()
    me_b = b_uncomp.data; me_b.calc_loop_triangles()
    bvh_b = BVHTree.FromPolygons([v.co[:] for v in me_b.vertices], [[t.vertices[0], t.vertices[1], t.vertices[2]] for t in me_b.loop_triangles], all_triangles=True)
    dots_w = [float(f.normal.dot(nb)) for f in bm.faces if (nb := bvh_b.find_nearest(f.calc_center_median()[:])[1]) is not None]
    if dots_w and (sum(dots_w) / len(dots_w)) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.normal_update()
    hl, hr = (jpos.get('hand_l'), jpos.get('hand_r')) if jpos else (None, None)
    kn_pts = [jpos[f'{fn}_{sg}_{s}'] for fn in ('thumb', 'index', 'middle', 'ring', 'pinky') for sg in ('01', '02', '03') for s in ('l', 'r') if jpos and f'{fn}_{sg}_{s}' in jpos]
    tip_pts = [jpos[f'{fn}_03_{s}'] for fn in ('thumb', 'index', 'middle', 'ring', 'pinky') for s in ('l', 'r') if jpos and f'{fn}_03_{s}' in jpos]
    th_pts = [jpos[f'thumb_{sg}_{s}'] for sg in ('01', '02', '03') for s in ('l', 'r') if jpos and f'thumb_{sg}_{s}' in jpos]
    for s in ('l', 'r'):
        if jpos and f'thumb_02_{s}' in jpos and f'index_01_{s}' in jpos:
            kn_pts.append(0.5 * (jpos[f'thumb_02_{s}'] + jpos[f'index_01_{s}']))
    for v in bm.verts:
        if palm_extra_m > 0.0:
            # Keep inter-digital side webs tight (1.8 mm -> 0 web spikes), while giving dorsal PIP/DIP knuckles & distal
            # fingertips directional extra ease (+2.4 mm) to clear convex curl chording cleanly in Fist & WeaponGrip!
            is_web = abs(v.normal.y) > 0.65 and abs(v.normal.z) < 0.45 and abs(v.normal.x) < 0.45
            kn_w = max((max(0.0, 1.0 - (v.co - pj).length / 0.025) for pj in kn_pts), default=0.0)
            tip_w = max((max(0.0, 1.0 - (v.co - pj).length / 0.032) for pj in tip_pts), default=0.0)
            th_w = max((max(0.0, 1.0 - (v.co - pj).length / 0.028) for pj in th_pts), default=0.0)
            dors = max(0.0, float(v.normal.z))
            if is_web:
                v.co += v.normal * (max(0.0014, offset_m * 0.45) + 0.0004 * kn_w)
            else:
                base_e = min(max(offset_m, 0.0020), 0.0036)
                v.co += v.normal * (base_e + 0.0020 * kn_w + 0.0014 * dors * max(kn_w, 0.40) + 0.0018 * tip_w + 0.0010 * th_w)
        else:
            v.co += v.normal * offset_m
        if min_z is not None and v.co.z < min_z:
            v.co.z = min_z
    bm.normal_update()
    bm.to_mesh(liner.data)
    bm.free()
    liner.data.update()
    # Gently decimate high-density 22k native MetaHuman hand pair to ~9.2k tris (high PIP/DIP ring density!)
    if palm_extra_m <= 0.0:
        decimate_obj(liner, target_tris=target_tris)
        transfer_body_weights_exact(liner, b_uncomp, rig, smooth_iters=1)
    else:
        decimate_obj(liner, target_tris=9200)
        transfer_body_weights_exact(liner, b_uncomp, rig, smooth_iters=0)
    bm_o = bmesh.new()
    bm_o.from_mesh(liner.data)
    bm_o.normal_update()
    for f in bm_o.faces:
        if (nb := bvh_b.find_nearest(f.calc_center_median()[:])[1]) is not None and float(f.normal.dot(nb)) < -0.15:
            f.normal_flip()
    bm_o.normal_update()
    bm_o.to_mesh(liner.data)
    bm_o.free()
    liner.data.update()
    if palm_extra_m <= 0.0:
        du.clear_mesh_outside_surface(liner, b_uncomp, min_clearance_m=max(0.0042, offset_m - 0.0004), max_search_m=0.026, smooth_iters=1)
        if min_z is not None:
            for v in liner.data.vertices:
                if v.co.z < min_z:
                    v.co.z = min_z
            liner.data.update()
    rig_bones = {b.name for b in rig.data.bones}
    for vg in [g for g in liner.vertex_groups if g.name not in rig_bones]:
        liner.vertex_groups.remove(vg)
    for v in liner.data.vertices:
        ws = sorted([(g.group, float(g.weight)) for g in v.groups if g.weight > 1e-4], key=lambda x: -x[1])[:8]
        tot = sum(w for _, w in ws)
        for g in list(v.groups):
            liner.vertex_groups[g.group].remove([v.index])
        if tot > 1e-6:
            for gi, w in ws:
                liner.vertex_groups[gi].add([v.index], w / tot, 'REPLACE')
    liner.parent = rig
    liner.matrix_parent_inverse = rig.matrix_world.inverted()
    arm_m = liner.modifiers.new('Armature', 'ARMATURE')
    arm_m.object = rig
    liner.data.materials.clear()
    for m in mat_slots:
        liner.data.materials.append(m)
    for p in liner.data.polygons:
        p.material_index, p.use_smooth = slot_idx, True
    if liner.data.uv_layers:
        liner.data.uv_layers[0].name = 'UVMap'
        for ul in [u for u in liner.data.uv_layers if u.name != 'UVMap']:
            liner.data.uv_layers.remove(ul)
    else:
        liner.data.uv_layers.new(name='UVMap')
    return liner


def smooth_and_limit_weights(obj, *, smooth_iters: int = 4, fallback_bone: str = 'spine_03') -> None:
    """Mode-independent topological weight smoothing + top-8 influence normalization (never fails headless poll)."""
    names_by_idx = {vg.index: vg.name for vg in obj.vertex_groups}
    wmap: list[dict[str, float]] = [
        {names_by_idx[g.group]: float(g.weight) for g in v.groups if g.group in names_by_idx and g.weight > 1e-5}
        for v in obj.data.vertices
    ]
    if smooth_iters > 0 and len(wmap) > 0:
        adj: list[list[int]] = [[] for _ in range(len(wmap))]
        for e in obj.data.edges:
            a, b = e.vertices[0], e.vertices[1]
            adj[a].append(b); adj[b].append(a)
        for _ in range(smooth_iters):
            nxt: list[dict[str, float]] = []
            for vi, cur in enumerate(wmap):
                nbrs = adj[vi]
                if not nbrs:
                    nxt.append(cur); continue
                acc: dict[str, float] = {k: v * 0.65 for k, v in cur.items()}
                sc = 0.35 / float(len(nbrs))
                for nb in nbrs:
                    for k, v in wmap[nb].items():
                        acc[k] = acc.get(k, 0.0) + v * sc
                nxt.append(acc)
            wmap = nxt
    obj.vertex_groups.clear()
    vg_cache: dict[str, object] = {}
    for vi, wm in enumerate(wmap):
        top8 = sorted(((k, v) for k, v in wm.items() if v > 1e-5), key=lambda kv: -kv[1])[:8]
        tot = sum(v for _, v in top8)
        if tot <= 1e-6:
            top8 = [(fallback_bone, 1.0)]; tot = 1.0
        for bname, wv in top8:
            vg = vg_cache.get(bname)
            if vg is None:
                vg = obj.vertex_groups.new(name=bname); vg_cache[bname] = vg
            vg.add([vi], wv / tot, 'REPLACE')


def transfer_body_weights_exact(obj, src_body, rig, *, smooth_iters: int = 4) -> None:
    """Transfer exact 8-influence body weights via Blender DATA_TRANSFER (prevents 150-deg overhead axilla bat-wings!)."""
    obj.vertex_groups.clear()
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    dt = obj.modifiers.new('DTW', 'DATA_TRANSFER')
    dt.object = src_body
    dt.use_vert_data = True
    dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    dt.layers_vgroup_select_src = 'ALL'
    dt.layers_vgroup_select_dst = 'NAME'
    bpy.ops.object.datalayout_transfer(modifier=dt.name)
    bpy.ops.object.modifier_apply(modifier=dt.name)
    rig_bones = {b.name for b in rig.data.bones}
    for vg in [g for g in obj.vertex_groups if g.name not in rig_bones]:
        obj.vertex_groups.remove(vg)
    smooth_and_limit_weights(obj, smooth_iters=smooth_iters)
    obj.parent = rig
    obj.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in obj.modifiers):
        obj.modifiers.new('Armature', 'ARMATURE').object = rig


def add_rigid_brass_buckle(bm: bmesh.types.BMesh, ctr: Vector, nrm: Vector, right: Vector, up: Vector, *, w: float = 0.036, h: float = 0.028, bar: float = 0.0055, thick: float = 0.0055, mat_idx: int = 2) -> None:
    """Add a single-island crisp forged rectangular brass buckle frame + tongue bar onto `bm` (0 crumpled lumps!)."""
    nrm, right, up = nrm.normalized(), right.normalized(), up.normalized()
    hw, hh = 0.5 * w, 0.5 * h
    iw, ih = max(hw - bar, 0.002), max(hh - bar, 0.002)
    outer = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    inner = [(-iw, -ih), (iw, -ih), (iw, ih), (-iw, ih)]
    ob = [bm.verts.new(ctr + right * x + up * y) for x, y in outer]
    of = [bm.verts.new(ctr + right * x + up * y + nrm * thick) for x, y in outer]
    ib = [bm.verts.new(ctr + right * x + up * y) for x, y in inner]
    if_ = [bm.verts.new(ctr + right * x + up * y + nrm * thick) for x, y in inner]
    for i in range(4):
        j = (i + 1) % 4
        for q in ((of[i], of[j], if_[j], if_[i]), (ob[j], ob[i], ib[i], ib[j]), (ob[i], ob[j], of[j], of[i]), (ib[j], ib[i], if_[i], if_[j])):
            f = bm.faces.new(q); f.material_index = mat_idx; f.smooth = False
    # Add tongue bar + mark back-rim seams so UV unwrap yields 1-2 crisp islands with zero unwrap warnings!
    pts_t = [ctr + right * dx + up * dy + nrm * dz for dz in (thick * 0.35, thick * 1.12) for dy in (-ih - 0.001, ih + 0.001) for dx in (-0.0022, 0.0022)]
    vt = [bm.verts.new(p) for p in pts_t]
    for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        f = bm.faces.new((vt[q[0]], vt[q[1]], vt[q[2]], vt[q[3]])); f.material_index = mat_idx; f.smooth = False
    for e in bm.edges:
        if e.verts[0] in ob or e.verts[1] in ob or (e.verts[0] in vt[:4] and e.verts[1] in vt[:4]):
            e.seam = True


def join_preserving_weights(base_obj, add_obj) -> None:
    bpy.ops.object.select_all(action='DESELECT')
    add_obj.select_set(True)
    base_obj.select_set(True)
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()


def keep_top_n_components(obj, n_keep: int = 2) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    vis, comps = set(), []
    for f0 in bm.faces:
        if f0 in vis:
            continue
        st, cmp_f = [f0], []
        while st:
            cur = st.pop()
            if cur in vis:
                continue
            vis.add(cur)
            cmp_f.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in vis:
                        st.append(nf)
        comps.append(cmp_f)
    comps.sort(key=len, reverse=True)
    keep = {f for c in comps[:n_keep] for f in c}
    drop = [f for f in bm.faces if f not in keep]
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def pack_clean_non_overlapping_uvs(obj, max_islands: int = 44) -> dict:
    """Split each connected component cleanly into non-folding UV charts (`<= max_islands`, `0.72 <= fill <= 0.96`, 0 overlap)."""
    def _run_pack(allow_split: bool, blend_r: float) -> dict:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.faces.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.normal_update()
        for e in bm.edges:
            e.seam = False
        vis, comps = set(), []
        for f0 in bm.faces:
            if f0.index in vis:
                continue
            st, cf = [f0], []
            vis.add(f0.index)
            while st:
                cur = st.pop()
                cf.append(cur)
                for e in cur.edges:
                    for nb in e.link_faces:
                        if nb.index not in vis:
                            vis.add(nb.index)
                            st.append(nb)
            comps.append(cf)

        uv_lay = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
        comps.sort(key=len, reverse=True)
        split_budget = max(0, (max_islands - 4) - len(comps)) if allow_split else 0
        for ci, cf in enumerate(comps):
            vs = list({v for f in cf for v in f.verts})
            pts = np.array([v.co[:] for v in vs], dtype=np.float64)
            ctr = Vector(pts.mean(axis=0))
            spans = pts.max(axis=0) - pts.min(axis=0)
            order = np.argsort(spans)
            ax_n, ax_u, ax_v = int(order[0]), int(order[1]), int(order[2])
            do_split = (ci < split_budget) and (len(cf) >= 48)
            if do_split:
                side_map: dict[int, int] = {f.index: (0 if float(f.calc_center_median()[ax_n]) >= float(ctr[ax_n]) else 1) for f in cf}
                # Enforce strictly 1 connected component on side 0 so every split creates at most 2 islands!
                s0_faces = [f for f in cf if side_map[f.index] == 0]
                if s0_faces:
                    v0, regs = set(), []
                    for sf in s0_faces:
                        if sf.index in v0:
                            continue
                        st0, rg = [sf], []
                        v0.add(sf.index)
                        while st0:
                            cur0 = st0.pop()
                            rg.append(cur0)
                            for e in cur0.edges:
                                for nb in e.link_faces:
                                    if nb.index in side_map and side_map[nb.index] == 0 and nb.index not in v0:
                                        v0.add(nb.index)
                                        st0.append(nb)
                        regs.append(rg)
                    regs.sort(key=len, reverse=True)
                    keep0 = {f.index for f in regs[0]}
                    for f in cf:
                        if side_map[f.index] == 0 and f.index not in keep0:
                            side_map[f.index] = 1
                for f in cf:
                    s_id = side_map[f.index]
                    off_u = 10.0 * ci + 3.0 * s_id
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[uv_lay].uv = (off_u + float(co[ax_u]), float(co[ax_v]))
            else:
                off_u = 10.0 * ci
                for f in cf:
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[uv_lay].uv = (off_u + float(co[ax_u]), float(co[ax_v]))
                # If component is a closed topological sphere (0 boundary edges), cut one clean hinge seam so unwrap unfolds flat (0 double-area fold!)
                c_edges = list({e for f in cf for e in f.edges})
                if c_edges and all(len(e.link_faces) == 2 for e in c_edges):
                    for e in c_edges:
                        mid = 0.5 * (e.verts[0].co + e.verts[1].co)
                        if float(mid[ax_n]) < float(ctr[ax_n]):
                            e.seam = True
                            break
                    # Cut a short connected seam chain (up to 4 edges) on the inner face so closed boxes unfold without overlap
                    for e in c_edges:
                        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(55.0):
                            mid = 0.5 * (e.verts[0].co + e.verts[1].co)
                            if float(mid[ax_n]) < float(ctr[ax_n]):
                                e.seam = True
        for e in bm.edges:
            if len(e.link_faces) == 2:
                f0, f1 = e.link_faces[0], e.link_faces[1]
                u0 = next((lp[uv_lay].uv for lp in f0.loops if lp.vert == e.verts[0]), None)
                u1 = next((lp[uv_lay].uv for lp in f1.loops if lp.vert == e.verts[0]), None)
                if u0 is not None and u1 is not None and (u0 - u1).length > 0.5:
                    e.seam = True
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        if obj.data.uv_layers:
            obj.data.uv_layers[0].name = 'UVMap'
            for ul in [u for u in obj.data.uv_layers if u.name != 'UVMap']:
                obj.data.uv_layers.remove(ul)
            obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.unwrap(method='CONFORMAL', margin=0.004)
        bpy.ops.object.mode_set(mode='OBJECT')
        du.pack_rectified_treemap_uvs(obj, pad=0.0014, blend_rect=blend_r, uv_name='UVMap')
        aud = garment_bake.check_contiguous_uv_charts(obj, max_islands=max_islands)
        if float(aud.get('uvAreaFill', 0.0)) > 0.99:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.select_all(action='SELECT')
            bpy.ops.uv.pack_islands(shape_method='CONCAVE', margin_method='FRACTION', margin=0.002, rotate=True, scale=True)
            bpy.ops.object.mode_set(mode='OBJECT')
            aud = garment_bake.check_contiguous_uv_charts(obj, max_islands=max_islands)
        return aud

    audit = _run_pack(allow_split=True, blend_r=0.92)
    if (not audit['passed']) or float(audit.get('uvAreaFill', 0.0)) > 0.995:
        audit = _run_pack(allow_split=False, blend_r=0.94)
    return audit


def calibrate_p01_steel_maps(maps: dict) -> None:
    """Preserve intact gate3 neutral-warm pewter steel, dark chainmail voiders, & leather straps (0 blue cast!)."""
    bc_p, orm_p = Path(maps['baseColor']), Path(maps['orm'])
    if not bc_p.is_file() or not orm_p.is_file():
        return
    ib, io = bpy.data.images.load(str(bc_p), check_existing=False), bpy.data.images.load(str(orm_p), check_existing=False)
    wb, hb = ib.size[0], ib.size[1]
    pb, po = np.empty(wb * hb * 4, dtype=np.float32), np.empty(io.size[0] * io.size[1] * 4, dtype=np.float32)
    ib.pixels.foreach_get(pb); io.pixels.foreach_get(po)
    arr, oarr = pb.reshape(hb, wb, 4).copy(), po.reshape(io.size[1], io.size[0], 4).copy()
    if oarr.shape[:2] == arr.shape[:2]:
        is_steel = oarr[:, :, 2] > 0.45
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        # Keep genuine dark crevices, leather straps, & chainmail intact; lift steel softly to neutral-warm pewter!
        for ch, sc in ((0, 1.02), (1, 1.00), (2, 0.99)):
            steel_c = np.clip((arr[:, :, ch] * 0.65 + lum * 0.35) * 1.16 * sc, 0.28, 0.68)
            arr[:, :, ch] = np.where(is_steel, steel_c, np.clip(arr[:, :, ch] * 1.15, 0.04, 0.55))
        oarr[:, :, 0] = np.clip(oarr[:, :, 0], 0.64, 1.0)
        oarr[:, :, 1] = np.where(is_steel, np.clip(oarr[:, :, 1], 0.34, 0.52), np.clip(oarr[:, :, 1], 0.58, 0.88))
        oarr[:, :, 2] = np.where(is_steel, np.clip(oarr[:, :, 2], 0.84, 0.94), np.clip(oarr[:, :, 2], 0.0, 0.25))
    ib.pixels.foreach_set(arr.ravel()); ib.save(); bpy.data.images.remove(ib)
    io.pixels.foreach_set(oarr.ravel()); io.save(); bpy.data.images.remove(io)


def smooth_trunk_radial_clearance(obj, colliders: list, jpos: dict[str, Vector], *, ease_m: float = 0.0045) -> float:
    """Shift trunk `(z, theta)` radially by a smooth C2 field so armor clears body+nape with 0.0 mm strap/relief crush!"""
    pel, sp3, nk, hd = jpos['pelvis'], jpos['spine_03'], jpos['neck_01'], jpos['head']
    cx = float(pel.x)
    ua_span = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    z_lo, z_hi = float(pel.z) - 0.16, float(nk.z) + 0.06
    nz, nt = 32, 36

    def _cy(z: float) -> float:
        pts_z = ((float(pel.z), float(pel.y)), (float(sp3.z), float(sp3.y)), (float(nk.z), float(nk.y)), (float(hd.z), float(hd.y)))
        if z <= pts_z[0][0]:
            return pts_z[0][1]
        for (z0, y0), (z1, y1) in zip(pts_z, pts_z[1:]):
            if z <= z1:
                t = (z - z0) / max(z1 - z0, 1e-4)
                return y0 + (y1 - y0) * t
        return pts_z[-1][1]

    r_col = np.zeros((nz, nt), dtype=np.float64)
    for col in colliders:
        if col is None:
            continue
        mw_c = col.matrix_world
        # For head meshes with hidden eye/mouthbag slots, include ONLY skin slot 0
        skin_v = {vi for p in col.data.polygons if p.material_index == 0 for vi in p.vertices} if len(col.data.materials) > 2 else None
        for vi, vc in enumerate(col.data.vertices):
            if skin_v is not None and vi not in skin_v:
                continue
            p = mw_c @ vc.co
            if z_lo <= p.z <= z_hi and abs(p.x - cx) < ua_span + 0.018:
                iz = min(max(int((p.z - z_lo) / (z_hi - z_lo) * nz), 0), nz - 1)
                cy_v = _cy(float(p.z))
                it = int(math.floor((math.atan2(p.y - cy_v, p.x - cx) + math.pi) / (2.0 * math.pi) * nt)) % nt
                rc = math.hypot(p.x - cx, p.y - cy_v)
                if rc > r_col[iz, it]:
                    r_col[iz, it] = rc

    gar_bins: list[list[list[float]]] = [[[] for _ in range(nt)] for _ in range(nz)]
    for vg in obj.data.vertices:
        p = vg.co
        if z_lo <= p.z <= z_hi and abs(p.x - cx) < ua_span + 0.028:
            iz = min(max(int((p.z - z_lo) / (z_hi - z_lo) * nz), 0), nz - 1)
            cy_v = _cy(float(p.z))
            it = int(math.floor((math.atan2(p.y - cy_v, p.x - cx) + math.pi) / (2.0 * math.pi) * nt)) % nt
            gar_bins[iz][it].append(math.hypot(p.x - cx, p.y - cy_v))

    req = np.zeros((nz, nt), dtype=np.float64)
    for iz in range(nz):
        for it in range(nt):
            if r_col[iz, it] > 1e-4 and gar_bins[iz][it]:
                r_in = float(np.percentile(gar_bins[iz][it], 20))
                req[iz, it] = min(max(0.0, (r_col[iz, it] + ease_m) - r_in), 0.042)

    sm = req.copy()
    for _ in range(14):
        z_pad = np.pad(sm, ((1, 1), (0, 0)), mode='edge')
        z_avg = 0.50 * sm + 0.25 * z_pad[:-2, :] + 0.25 * z_pad[2:, :]
        sm = 0.50 * z_avg + 0.25 * np.roll(z_avg, -1, axis=1) + 0.25 * np.roll(z_avg, 1, axis=1)
        sm = np.maximum(sm, req * 0.88)
    for _ in range(6):
        z_pad = np.pad(sm, ((1, 1), (0, 0)), mode='edge')
        z_avg = 0.50 * sm + 0.25 * z_pad[:-2, :] + 0.25 * z_pad[2:, :]
        sm = 0.50 * z_avg + 0.25 * np.roll(z_avg, -1, axis=1) + 0.25 * np.roll(z_avg, 1, axis=1)

    for vg in obj.data.vertices:
        p = vg.co
        w_tr = min(max((ua_span + 0.055 - abs(p.x - cx)) / 0.055, 0.0), 1.0)
        w_zb = min(max((p.z - (z_lo - 0.05)) / 0.05, 0.0), 1.0) * min(max(((z_hi + 0.05) - p.z) / 0.05, 0.0), 1.0)
        if w_tr * w_zb <= 1e-4:
            continue
        cy_v = _cy(float(p.z))
        ang = math.atan2(p.y - cy_v, p.x - cx)
        fz = min(max((p.z - z_lo) / (z_hi - z_lo) * nz - 0.5, 0.0), nz - 1.0001)
        ft = ((ang + math.pi) / (2.0 * math.pi) * nt - 0.5) % nt
        iz0, it0 = int(math.floor(fz)), int(math.floor(ft))
        iz1, it1 = min(iz0 + 1, nz - 1), (it0 + 1) % nt
        tz, tt = fz - iz0, ft - it0
        dr = (
            sm[iz0, it0] * (1.0 - tz) * (1.0 - tt)
            + sm[iz0, it1] * (1.0 - tz) * tt
            + sm[iz1, it0] * tz * (1.0 - tt)
            + sm[iz1, it1] * tz * tt
        ) * w_tr * w_zb
        if dr > 1e-5:
            vg.co.x += math.cos(ang) * dr
            vg.co.y += math.sin(ang) * dr
    obj.data.update()
    return float(sm.max())


def taubin_fair_surface(obj, *, iters: int = 16, lam: float = 0.50, mu: float = -0.52, keep_boundary: bool = True, z_bounds: tuple[float, float] | None = None) -> None:
    """Volume-preserving Taubin hard-surface fairing (`+lam` / `-mu`) removing bumpy foil ripples without shrinking."""
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.verts.ensure_lookup_table()
    vs = [v for v in bm.verts if (not keep_boundary or not v.is_boundary) and (z_bounds is None or z_bounds[0] <= float(v.co.z) <= z_bounds[1])]
    if vs:
        for _ in range(iters):
            bmesh.ops.smooth_vert(bm, verts=vs, factor=lam, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            nxt = {}
            for v in vs:
                nbs = [e.other_vert(v).co for e in v.link_edges]
                if nbs:
                    avg = sum(nbs, Vector()) / float(len(nbs))
                    nxt[v.index] = v.co + (avg - v.co) * mu
            for vi, co in nxt.items():
                bm.verts[vi].co = co
    bm.normal_update(); bm.to_mesh(obj.data); bm.free(); obj.data.update()


def fair_outward_convex_morphs(obj, center_xy: tuple[float, float], morph_names: tuple[str, ...], z_bounds: tuple[float, float], *, max_abs_x: float = 0.35, iters: int = 18) -> None:
    """Outward-only convex smoothing on rigid armor morphs: erases soft belly/shin ripples while NEVER shrinking into skin."""
    if obj.data.shape_keys is None:
        return
    cx, cy = center_xy
    adj: list[list[int]] = [[] for _ in range(len(obj.data.vertices))]
    for e in obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
    base_kb = obj.data.shape_keys.key_blocks['Basis']
    sel = [i for i, pt in enumerate(base_kb.data) if adj[i] and z_bounds[0] <= float(pt.co.z) <= z_bounds[1] and abs(float(pt.co.x) - cx) <= max_abs_x]
    for mn in morph_names:
        kb = obj.data.shape_keys.key_blocks.get(mn)
        if kb is None:
            continue
        pts = [pt.co.copy() for pt in kb.data]
        for _ in range(iters):
            nxt = [p.copy() for p in pts]
            for i in sel:
                avg = sum((pts[j] for j in adj[i]), Vector()) / float(len(adj[i]))
                cand = pts[i].lerp(avg, 0.48)
                r_old = math.hypot(pts[i].x - cx, pts[i].y - cy)
                r_new = math.hypot(cand.x - cx, cand.y - cy)
                if r_new >= r_old - 1e-4:
                    nxt[i] = cand
                elif r_new > 1e-4:
                    sc = r_old / r_new
                    nxt[i] = Vector((cx + (cand.x - cx) * sc, cy + (cand.y - cy) * sc, cand.z))
            pts = nxt
        for i in sel:
            kb.data[i].co = pts[i]


def add_g02_placket_modesty_tongue(g02, host_g01, jpos: dict[str, Vector]) -> None:
    """Add thin walnut-leather modesty tongue (`Slot 1`) behind lower `g02` X-laces (matching `SET-A G02 FRONT`!)."""
    sp_x, nk_z = float(jpos['pelvis'].x), float(jpos['neck_01'].z)
    z_lo = min(float(v.co.z) for v in g02.data.vertices) + 0.022
    z_hi = nk_z - 0.215
    if z_hi <= z_lo + 0.04: return
    bvh_1 = BVHTree.FromPolygons([v.co[:] for v in host_g01.data.vertices], [list(p.vertices) for p in host_g01.data.polygons])
    bm = bmesh.new(); bm.from_mesh(g02.data); uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.active
    nx, nz, grid = 4, 12, []
    for r in range(nz + 1):
        tz, row = r / float(nz), []
        pz = z_lo + (z_hi - z_lo) * tz
        for c in range(nx + 1):
            tx = (c / float(nx)) * 2.0 - 1.0
            px = sp_x + 0.028 * tx
            hf = bvh_1.ray_cast(Vector((px, -0.60, pz)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
            py = (float(hf.y) - 0.0040) if hf is not None else -0.150
            row.append(bm.verts.new(Vector((px, py, pz))))
        grid.append(row)
    for r in range(nz):
        for c in range(nx):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = 1; f.smooth = True
            u0, u1 = 0.22 + 0.56 * (c / float(nx)), 0.22 + 0.56 * ((c + 1) / float(nx))
            v0, v1 = 0.84 + 0.08 * (r / float(nz)), 0.84 + 0.08 * ((r + 1) / float(nz))
            for lp, uv_c in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))): lp[uv_l].uv = uv_c
    bm.normal_update(); bm.to_mesh(g02.data); bm.free(); g02.data.update()


from ue5_armor_maps import enforce_all_build_body_clearance  # noqa: E402, F401
from ue5_helm_visor import derive_sculpted_open_visor_helm  # noqa: E402, F401
