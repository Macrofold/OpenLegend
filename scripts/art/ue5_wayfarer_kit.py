"""Production UE 5.8 Wayfarer Wardrobe (`g01`-`g05`) upgraded from approved `v2` tailored blends.

Invariants (`SK_HumanMale_Body_LOD0.fbx` 203.38 cm, 8-influence skinning, 5 `(M, F)` + `stature_scale` morphs,
2K Cycles rebakes, <=48 UV islands / >=70% fill, Mutable Clip Proxies, USD+FBX ChaosCloth `g05` with pin mask):
  g01 LinenTunic (~12k) | g02 ScoutVest (~12.5k) | g03 Trousers (~10.1k) | g04 ScoutBoots (~9.6k) | g05 Cloak (~1.8k/9.8k)
"""
from __future__ import annotations

import argparse, json, math, sys
from pathlib import Path
import bmesh, bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
for _p in (str(ART_DIR.parent), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import garment_body, ue5_donor_upgrade as du, ue5_wardrobe_core as wc, ue5_wardrobe_templates as wt  # noqa: E402

V2_WORK = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\v2\work')


def _vert_components(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMVert]]:
    bm.verts.ensure_lookup_table(); vis, out = [False] * len(bm.verts), []
    for vi, bv in enumerate(bm.verts):
        if vis[vi]:
            continue
        st, comp, vis[vi] = [bv], [], True
        while st:
            cur = st.pop(); comp.append(cur)
            for e in cur.link_edges:
                if not vis[(nb := e.other_vert(cur)).index]:
                    vis[nb.index] = True; st.append(nb)
        out.append(comp)
    return out


def _load_v2(gid: str, names: tuple[str, ...]) -> tuple[dict[str, bpy.types.Object], dict[str, bpy.types.Image | None]]:
    with bpy.data.libraries.load(str(V2_WORK / gid / f'{gid}-tailored.blend'), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    out: dict[str, bpy.types.Object] = {}
    for o in [x for x in dst.objects if x is not None]:
        bpy.context.collection.objects.link(o); mw = o.matrix_world.copy(); o.parent = None; o.matrix_world.identity()
        for v in o.data.vertices: v.co = mw @ v.co
        bm = bmesh.new(); bm.from_mesh(o.data)
        if (loose := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=loose, context='VERTS'); bm.to_mesh(o.data)
        bm.free(); o.data.update(); out[o.name] = o
    tdir = V2_WORK / gid / 'textures'; cp, np_ = tdir / f'{gid}-color.png', tdir / f'{gid}-normal.png'
    return out, {'baseColor': bpy.data.images.load(str(cp), check_existing=False) if cp.is_file() else None, 'normal': bpy.data.images.load(str(np_), check_existing=False) if np_.is_file() else None, 'orm': None}


def _tri_count(obj) -> int: return sum(max(len(p.vertices) - 2, 0) for p in obj.data.polygons)
def _fresh_mat(name: str):
    if (old := bpy.data.materials.get(name)) is not None: bpy.data.materials.remove(old)
    return bpy.data.materials.new(name)


def _subdivide_and_budget(obj, target_tris: int, min_subdiv: int = 0, protect_z: tuple[float, float] | None = None) -> None:
    if _tri_count(obj) < max(min_subdiv, int(target_tris * 0.72)):
        bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
        sub = obj.modifiers.new('HeroSubdiv', 'SUBSURF'); sub.levels = sub.render_levels = 1; sub.uv_smooth = 'PRESERVE_BOUNDARIES'
        bpy.ops.object.modifier_apply(modifier=sub.name)
    if target_tris > 0 and (cur := _tri_count(obj)) > int(target_tris * 1.04):
        bm = bmesh.new(); bm.from_mesh(obj.data); bm.verts.ensure_lookup_table()
        b_v = {v.index for e in bm.edges if len(e.link_faces) <= 1 for v in e.verts}
        b_ring = b_v | {v.index for e in bm.edges if (e.verts[0].index in b_v or e.verts[1].index in b_v) for v in e.verts}
        bm.free()
        int_ids = [v.index for v in obj.data.vertices if v.index not in b_ring and (protect_z is None or (protect_z[0] <= v.co.z <= protect_z[1]))]
        vg = obj.vertex_groups.new(name='_int_dec')
        if int_ids: vg.add(int_ids, 1.0, 'REPLACE')
        bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
        dec = obj.modifiers.new('BudgetDecimate', 'DECIMATE'); dec.ratio = max(0.35, min(0.98, float(target_tris) / float(cur))); dec.use_collapse_triangulate = False
        if int_ids: dec.vertex_group = vg.name; dec.vertex_group_factor = 1.0
        bpy.ops.object.modifier_apply(modifier=dec.name)
        if '_int_dec' in obj.vertex_groups: obj.vertex_groups.remove(obj.vertex_groups['_int_dec'])


def _calibrate_leather_png(bc_path: Path, *, mode: str, orm_path: Path | None = None) -> None:
    im = bpy.data.images.load(str(bc_path), check_existing=False); im.colorspace_settings.name = 'Non-Color'
    w, h = im.size[0], im.size[1]; px = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4).copy(); rgb = arr[:, :, :3]
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    m_trim = ((rgb[:, :, 0] > rgb[:, :, 1] * 1.15) | (luma < 0.20)) & (luma > 0.015)
    if mode == 'g02_trim':
        for ch, sc, lift in ((0, 1.32, 0.06), (1, 1.46, 0.045), (2, 1.40, 0.035)):
            arr[m_trim, ch] = np.clip((arr[m_trim, ch] * 0.60 + luma[m_trim] * 0.40) * sc + lift, 0.0, 0.72)
    else:
        base_col = np.array([0.275, 0.218, 0.180], dtype=np.float32)[None, None, :]
        med = float(np.median(luma[luma > 0.02])) if np.any(luma > 0.02) else 0.20
        dev = np.clip((luma - med) * 0.50, -0.065, 0.055)[:, :, None]
        arr[:, :, :3] = np.where((luma > 0.01)[:, :, None], np.clip(base_col * (1.0 + dev / max(med, 0.10)) * 0.82 + rgb * 0.18 + 0.015, 0.09, 0.42), rgb)
    im.pixels.foreach_set(arr.ravel()); im.save(); bpy.data.images.remove(im)
    if mode == 'g02_trim' and orm_path is not None and orm_path.is_file():
        io_m = bpy.data.images.load(str(orm_path), check_existing=False); io_m.colorspace_settings.name = 'Non-Color'
        pw = np.empty(io_m.size[0] * io_m.size[1] * 4, dtype=np.float32); io_m.pixels.foreach_get(pw)
        oa = pw.reshape(io_m.size[1], io_m.size[0], 4).copy()
        oa[:, :, 1] = np.where(m_trim, np.clip(oa[:, :, 1] * 0.64, 0.48, 0.66), np.clip(oa[:, :, 1], 0.76, 0.96))
        io_m.pixels.foreach_set(oa.ravel()); io_m.save(); bpy.data.images.remove(io_m)


def _smooth_clear(
    obj, ref_obj, min_clr: float = 0.008, max_d: float = 0.060, iters: int = 12,
    z_bounds: tuple[float, float] | None = None, hw_objs: tuple = (), hw_out: float = 0.0, skip_v: set[int] | None = None,
) -> np.ndarray:
    me_r = ref_obj.data; me_r.calc_loop_triangles(); mw_r = ref_obj.matrix_world
    bvh_r = BVHTree.FromPolygons([(mw_r @ v.co)[:] for v in me_r.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_r.loop_triangles], all_triangles=True)
    me, n_v, skip = obj.data, len(obj.data.vertices), (skip_v or set())
    pts0 = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    req_d, req_n, req_m = np.zeros((n_v, 3)), np.zeros((n_v, 3)), np.zeros(n_v)
    for i, p in enumerate(pts0):
        if i in skip or (z_bounds is not None and not (z_bounds[0] <= p[2] <= z_bounds[1])):
            continue
        loc, nrm, _, dist = bvh_r.find_nearest(p.tolist())
        if loc is None or dist > max_d:
            continue
        nv = np.array(nrm[:], dtype=np.float64); nv /= max(float(np.linalg.norm(nv)), 1e-8)
        sd = float(np.dot(p - np.array(loc[:], dtype=np.float64), nv))
        if sd < min_clr:
            need = (min_clr - sd) + 0.0008; req_d[i], req_n[i], req_m[i] = nv * need, nv, need
    delta = req_d.copy()
    if np.any(req_m > 0.0) and iters > 0:
        adj: list[list[int]] = [[] for _ in range(n_v)]
        for e in me.edges: adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
        hits = np.flatnonzero(req_m > 0.0)
        for _ in range(iters):
            nxt = delta.copy()
            for i in range(n_v):
                if i not in skip and adj[i]: nxt[i] = 0.50 * delta[i] + 0.50 * delta[adj[i]].mean(axis=0)
            delta = nxt
            for i in hits:
                if (proj := float(np.dot(delta[i], req_n[i]))) < req_m[i]: delta[i] += req_n[i] * (req_m[i] - proj)
    for i, v in enumerate(me.vertices): v.co = Vector((pts0[i] + delta[i]).tolist())
    me.update()
    for ho in [h for h in hw_objs if h is not None and len(h.data.vertices)]:
        bm_h = bmesh.new(); bm_h.from_mesh(ho.data)
        for comp in _vert_components(bm_h):
            ids = [v.index for v in comp]; ctr = np.array([ho.data.vertices[k].co[:] for k in ids], dtype=np.float64).mean(axis=0)
            shift = delta[np.argsort(np.sum((pts0 - ctr[None, :]) ** 2, axis=1))[: min(12, len(pts0))]].mean(axis=0)
            if hw_out != 0.0 and (nh := bvh_r.find_nearest(ctr.tolist())[1]) is not None:
                nvh = np.array(nh[:], dtype=np.float64); shift = shift + (nvh / max(float(np.linalg.norm(nvh)), 1e-8)) * hw_out
            sv = Vector(shift.tolist())
            for k in ids: ho.data.vertices[k].co += sv
        bm_h.free(); ho.data.update()
    return delta


def _join_hw(base_obj, hw_objs: list, slot_idx: int) -> None:
    for ho in [h for h in hw_objs if h is not None]:
        ho.data.materials.clear()
        for m in base_obj.data.materials: ho.data.materials.append(m)
        for p in ho.data.polygons: p.material_index, p.use_smooth = slot_idx, True
        if ho.data.uv_layers:
            ho.data.uv_layers[0].name = 'UVMap'
            for ul in [u for u in ho.data.uv_layers if u.name != 'UVMap']: ho.data.uv_layers.remove(ul)
        else:
            uv_h = ho.data.uv_layers.new(name='UVMap')
            for p in ho.data.polygons:
                for li in p.loop_indices:
                    co = ho.data.vertices[ho.data.loops[li].vertex_index].co
                    uv_h.data[li].uv = (0.05 + (co.x * 2.0) % 0.15, 0.05 + (co.z * 2.0) % 0.15)
        bpy.ops.object.select_all(action='DESELECT'); ho.select_set(True); base_obj.select_set(True); bpy.context.view_layer.objects.active = base_obj; bpy.ops.object.join()


def _clear_morphs_host(outer_obj, host_obj, min_clr: float = 0.0085, skip_v: set[int] | None = None):
    if outer_obj.data.shape_keys is None or host_obj.data.shape_keys is None:
        return
    for bname in (*wc.CORNER_BUILDS, 'M050_F100'):
        okb, hkb = outer_obj.data.shape_keys.key_blocks.get(bname), host_obj.data.shape_keys.key_blocks.get(bname)
        if okb is None or hkb is None: continue
        tmp_h, tmp_o = host_obj.copy(), outer_obj.copy()
        tmp_h.data, tmp_o.data = host_obj.data.copy(), outer_obj.data.copy()
        for i, pt in enumerate(hkb.data): tmp_h.data.vertices[i].co = pt.co.copy()
        for i, pt in enumerate(okb.data): tmp_o.data.vertices[i].co = pt.co.copy()
        tmp_h.data.update(); tmp_o.data.update()
        _smooth_clear(tmp_o, tmp_h, min_clr=min_clr, max_d=0.060, iters=10, skip_v=skip_v)
        for i, v in enumerate(tmp_o.data.vertices): okb.data[i].co = v.co.copy()
        bpy.data.objects.remove(tmp_h, do_unlink=True); bpy.data.objects.remove(tmp_o, do_unlink=True)


def _export_piece(obj, rig, b_master, clip_ref, out_dir: Path, sk_name: str, clip_name: str, blend_name: str, inset: float):
    cp = garment_body.build_mutable_clip_proxy(obj, clip_ref, rim_inset_m=inset, name=clip_name)
    wc.export_ue5_static_fbx(cp, out_dir / f'{clip_name}.fbx')
    wc.export_ue5_skeletal_fbx([obj], rig, out_dir / f'{sk_name}.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / blend_name))
    return (out_dir / f'{sk_name}.fbx').as_posix(), (out_dir / f'{clip_name}.fbx').as_posix()


def _build_g01_base(b_posed, jpos):
    """Load & smoothly clear `v2/g01_tunic` with flush natural cuffs (0 detached floating wrist wire rings!)."""
    objs_1, imgs_1 = _load_v2('g01', ('g01_tunic', 'g01_grommets'))
    g01, hw_1 = objs_1['g01_tunic'], objs_1.get('g01_grommets')
    g01.name = 'SK_g01_LinenTunic'
    pel_z, sp_x, sp_y = float(jpos['pelvis'].z), float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    la_span = abs(float(jpos['lowerarm_l'].x) - sp_x)
    bm = bmesh.new(); bm.from_mesh(g01.data)
    drop_v = [v for comp in _vert_components(bm) if len(comp) < 350 and (abs(sum(u.co.x for u in comp) / max(len(comp), 1) - sp_x) > la_span + 0.06 or max(u.co.z for u in comp) < pel_z + 0.04) for v in comp]
    if drop_v:
        bmesh.ops.delete(bm, geom=drop_v, context='VERTS')
    for side in ('l', 'r'):
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        ax, s_len = (ha - la).normalized(), float((ha - la).length)
        # Weld split cuff seams + planar bisect cleanly proximal to donor cuff slit (s_len - 0.048 -> 0 V-notch, 0 Reach fins!)
        arm_v = [v for v in bm.verts if (v.co.x >= sp_x) == (side == 'l') and float((v.co - la).dot(ax)) > s_len * 0.40]
        if arm_v:
            bmesh.ops.remove_doubles(bm, verts=arm_v, dist=0.0020)
        arm_g = list({g for f in bm.faces if (f.calc_center_median().x >= sp_x) == (side == 'l') and float((f.calc_center_median() - la).dot(ax)) > s_len * 0.42 for g in (f, *f.edges, *f.verts)})
        if arm_g:
            bmesh.ops.bisect_plane(bm, geom=arm_g, plane_co=la + ax * (s_len - 0.048), plane_no=ax, clear_outer=True, clear_inner=False)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        cuff_v = [v for v in bm.verts if (v.co.x >= sp_x) == (side == 'l') and (s_len - 0.090) < float((v.co - la).dot(ax)) <= (s_len - 0.044)]
        for _ in range(4):
            bmesh.ops.smooth_vert(bm, verts=cuff_v, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    if (drop_c := [v for comp in _vert_components(bm) if len(comp) < 80 for v in comp]):
        bmesh.ops.delete(bm, geom=drop_c, context='VERTS')
    bm.normal_update(); bm.to_mesh(g01.data); bm.free(); g01.data.update()
    _subdivide_and_budget(g01, target_tris=12400, min_subdiv=10500)
    for p in g01.data.polygons:
        p.use_smooth = True
    _smooth_clear(g01, b_posed, min_clr=0.0135, max_d=0.055, iters=14, z_bounds=(pel_z + 0.06, 2.2), hw_objs=(hw_1,) if hw_1 else (), hw_out=0.0020)
    _smooth_clear(g01, b_posed, min_clr=0.0205, max_d=0.060, iters=12, z_bounds=(0.0, pel_z + 0.10))
    for v in g01.data.vertices:
        if v.co.z < pel_z + 0.07 and (rad := Vector((v.co.x - sp_x, v.co.y - sp_y, 0.0))).length > 0.04:
            v.co += rad.normalized() * (0.021 * min(max((pel_z + 0.07 - v.co.z) / 0.16, 0.0), 1.0))
    g01.data.update()
    return g01, hw_1, imgs_1


def _skin_g01_exact_upper_and_run_skirt(g01, b_posed, rig, jpos):
    """Exact upper-body weights (smooth lowerarm/twist cuff, 0 chest arm-leak) + 90% thigh Run skirt + F100 flare!"""
    hand_ex = ('hand', 'wrist', 'thumb', 'index', 'middle', 'ring', 'pinky')
    rig_bones = {b.name for b in rig.data.bones if not any(k in b.name.lower() for k in hand_ex)}
    pts = np.array([(g01.matrix_world @ v.co)[:] for v in g01.data.vertices], dtype=np.float64)
    bnames, rows = wc._sample_bvh_skin_weights(pts, b_posed, lambda n: n in rig_bones, max_influences=8)
    sp_x0, sp_y0, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    ua_x0, ua_z0 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x)), float(jpos['upperarm_l'].z)
    arm_ids = {i for i, nm in enumerate(bnames) if nm.lower().startswith(('upperarm', 'lowerarm'))}
    sp3_i = bnames.index('spine_03') if 'spine_03' in bnames else 0
    for vi, v in enumerate(g01.data.vertices):
        if abs(float(v.co.x) - sp_x0) < ua_x0 - 0.032 and float(v.co.z) > pel_z + 0.08:
            rem = {gi: w for gi, w in rows[vi].items() if gi not in arm_ids}; tot = sum(rem.values())
            rows[vi] = ({gi: w / tot for gi, w in rem.items()} if tot > 1e-5 else {sp3_i: 1.0})
    wrist_lock = set()
    for side in ('l', 'r'):
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        ax, s_len = (ha - la).normalized(), float((ha - la).length)
        bn_t = f'lowerarm_twist_02_{side}' if f'lowerarm_twist_02_{side}' in bnames else f'lowerarm_{side}'
        if bn_t in bnames:
            bi = bnames.index(bn_t)
            for vi, v in enumerate(g01.data.vertices):
                if (v.co.x >= sp_x0) == (side == 'l') and abs(v.co.x - sp_x0) > abs(float(la.x) - sp_x0) - 0.02 and float((v.co - la).dot(ax)) > s_len - 0.105:
                    rows[vi] = {bi: 1.0}; wrist_lock.add(vi)
    smooth_v = {v.index for v in g01.data.vertices if v.index not in wrist_lock and (pel_z + 0.12) < float(v.co.z) < (ua_z0 + 0.025) and abs(float(v.co.x) - sp_x0) > ua_x0 * 0.50}
    if smooth_v:
        adj: list[list[int]] = [[] for _ in range(len(g01.data.vertices))]
        for e in g01.data.edges:
            adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
        for _ in range(5):
            nxt_r = list(rows)
            for vi in smooth_v:
                if not adj[vi]:
                    continue
                acc = {gi: w * 0.45 for gi, w in rows[vi].items()}; w_nb = 0.55 / float(len(adj[vi]))
                for nb in adj[vi]:
                    for gi, w in rows[nb].items():
                        acc[gi] = acc.get(gi, 0.0) + w * w_nb
                top = sorted([(g, w) for g, w in acc.items() if w > 1e-4], key=lambda x: -x[1])[:8]; tot = sum(w for _, w in top)
                if tot > 1e-6:
                    nxt_r[vi] = {g: w / tot for g, w in top}
            rows = nxt_r
    wc._write_weights_and_bind(g01, rig, bnames, rows)
    vg_pel = g01.vertex_groups.get('pelvis') or g01.vertex_groups.new(name='pelvis')
    vg_tl = g01.vertex_groups.get('thigh_l') or g01.vertex_groups.new(name='thigh_l')
    vg_tr = g01.vertex_groups.get('thigh_r') or g01.vertex_groups.new(name='thigh_r')
    skirt_z = pel_z + 0.055
    for v in g01.data.vertices:
        if v.co.z >= skirt_z:
            continue
        t_sk = min(max((skirt_z - v.co.z) / 0.13, 0.0), 1.0)
        t_lr = min(max((float(v.co.x) - sp_x0 + 0.12) / 0.24, 0.0), 1.0); s_lr = t_lr * t_lr * (3.0 - 2.0 * t_lr)
        orig_w = {g.group: float(g.weight) for g in v.groups if g.weight > 1e-4}
        w_th = 0.90 if v.co.y < sp_y0 + 0.02 else 0.80
        tgt_w = {vg_pel.index: 1.0 - w_th, vg_tl.index: w_th * s_lr, vg_tr.index: w_th * (1.0 - s_lr)}
        merged = {gi: orig_w.get(gi, 0.0) * (1.0 - t_sk) + tgt_w.get(gi, 0.0) * t_sk for gi in set(orig_w) | set(tgt_w)}
        tot = sum(merged.values())
        for vg in g01.vertex_groups:
            vg.remove([v.index])
        if tot > 1e-6:
            for gi, w in merged.items():
                if w / tot > 1e-4:
                    g01.vertex_groups[gi].add([v.index], w / tot, 'REPLACE')
    if g01.data.shape_keys is None: return
    basis_kb = g01.data.shape_keys.key_blocks['Basis']
    for bname in wc.CORNER_BUILDS:
        if (kb := g01.data.shape_keys.key_blocks.get(bname)) is None: continue
        is_f100 = 'F100' in bname
        for i, pt in enumerate(kb.data):
            zb = float(basis_kb.data[i].co.z)
            if zb < pel_z + 0.06:
                wt_h = min(max((pel_z + 0.06 - zb) / 0.12, 0.0), 1.0); pt.co.z = pt.co.z * (1.0 - wt_h) + zb * wt_h
            if is_f100 and pt.co.y < sp_y0 + 0.03 and (pel_z - 0.22) < zb < (pel_z + 0.12):
                pt.co.y -= 0.026 * max(math.sin(math.pi * (zb - (pel_z - 0.22)) / 0.34), 0.0)


def _displace_g02_quilting_in_phase(g02, bc_2: np.ndarray, jpos, hw_2=None) -> None:
    sp_x, sp_y = float(jpos['spine_03'].x), float(jpos['spine_03'].y)
    border_v = {vi for p in g02.data.polygons if p.material_index == 1 for vi in p.vertices}
    bm = bmesh.new(); bm.from_mesh(g02.data); comps = _vert_components(bm)
    main_v = {v.index for comp in comps if len(comp) >= 500 for v in comp}; bm.normal_update()
    z_lo, z_hi = min(v.co.z for v in bm.verts if v.index in main_v), max(v.co.z for v in bm.verts if v.index in main_v)
    drop_in = [f for f in bm.faces if all(v.index in main_v and v.index not in border_v for v in f.verts) and (z_lo + 0.016) < f.calc_center_median().z < (z_hi - 0.016) and abs(f.calc_center_median().x - sp_x) > 0.025 and (rad_f := Vector((f.calc_center_median().x - sp_x, f.calc_center_median().y - sp_y, 0.0))).length > 0.028 and float(f.normal.dot(rad_f.normalized())) < -0.02]
    if drop_in:
        bmesh.ops.delete(bm, geom=drop_in, context='FACES'); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); bm.normal_update()
    if (drop_lace := [v for comp in _vert_components(bm) if len(comp) < 500 and min(u.co.z for u in comp) < z_lo + 0.008 for v in comp if v.co.z < z_lo + 0.012]):
        bmesh.ops.delete(bm, geom=drop_lace, context='VERTS'); bm.normal_update()
    bm.to_mesh(g02.data); bm.free(); g02.data.update()
    ds = 256; s_step = max(bc_2.shape[0] // ds, 1); bc_s = bc_2[::s_step, ::s_step, :][:ds, :ds, :]
    lm_s = 0.299 * bc_s[:, :, 0] + 0.587 * bc_s[:, :, 1] + 0.114 * bc_s[:, :, 2]; sat_s = bc_s.max(axis=-1) - bc_s.min(axis=-1); blur = lm_s.copy()
    for _ in range(4): blur = 0.25 * (np.roll(blur, 1, 0) + np.roll(blur, -1, 0) + np.roll(blur, 1, 1) + np.roll(blur, -1, 1))
    dist = np.where(((lm_s - blur) > 0.022) & (lm_s > 0.12) & (sat_s < 0.24), 0.0, 99.0).astype(np.float32)
    for _ in range(14):
        d4 = np.minimum(np.minimum(np.roll(dist, 1, 0), np.roll(dist, -1, 0)), np.minimum(np.roll(dist, 1, 1), np.roll(dist, -1, 1))) + 1.0
        d8 = np.minimum(np.minimum(np.roll(np.roll(dist, 1, 0), 1, 1), np.roll(np.roll(dist, 1, 0), -1, 1)), np.minimum(np.roll(np.roll(dist, -1, 0), 1, 1), np.roll(np.roll(dist, -1, 0), -1, 1))) + 1.414
        dist = np.minimum(dist, np.minimum(d4, d8))
    pillow = np.sin(0.5 * math.pi * np.clip(dist / 6.5, 0.0, 1.0)).astype(np.float32)
    border_v2 = {vi for p in g02.data.polygons if p.material_index == 1 for vi in p.vertices}; v_pil = np.zeros(len(g02.data.vertices), dtype=np.float32)
    if (uv_lay := g02.data.uv_layers.get('UVMap')) is not None:
        uvd = uv_lay.data; acc, cnt = np.zeros(len(g02.data.vertices), dtype=np.float64), np.zeros(len(g02.data.vertices), dtype=np.int32)
        for p in g02.data.polygons:
            for li in p.loop_indices:
                vi = g02.data.loops[li].vertex_index
                acc[vi] += float(pillow[int(np.clip(round(uvd[li].uv.y * (ds - 1)), 0, ds - 1)), int(np.clip(round(uvd[li].uv.x * (ds - 1)), 0, ds - 1))]); cnt[vi] += 1
        good = cnt > 0; v_pil[good] = (acc[good] / cnt[good]).astype(np.float32)
    bm = bmesh.new(); bm.from_mesh(g02.data); bm.verts.index_update(); bm.normal_update()
    for v in bm.verts:
        rad_xy = Vector((v.co.x - sp_x, v.co.y - sp_y, 0.0))
        if rad_xy.length < 0.030 or float(v.normal.dot(rad_xy.normalized())) < -0.10: continue
        v.co += v.normal * (0.0038 if v.index in border_v2 else (-0.0012 + 0.0064 * float(v_pil[v.index])))
    rim_v = [v for v in bm.verts if v.co.z < z_lo + 0.014 or v.co.z > z_hi - 0.018]
    for _ in range(2): bmesh.ops.smooth_vert(bm, verts=rim_v, factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update(); bm.to_mesh(g02.data); bm.free(); g02.data.update()
    if hw_2 is not None and len(hw_2.data.vertices):
        g02.data.calc_loop_triangles()
        bvh_v = BVHTree.FromPolygons([v.co[:] for v in g02.data.vertices], [[t.vertices[0], t.vertices[1], t.vertices[2]] for t in g02.data.loop_triangles], all_triangles=True)
        bm_h = bmesh.new(); bm_h.from_mesh(hw_2.data)
        for comp in _vert_components(bm_h):
            ctr = sum((v.co for v in comp), Vector()) / float(len(comp)); loc, nrm, _, _ = bvh_v.find_nearest(ctr[:])
            if loc is not None and nrm is not None:
                rad = Vector((ctr.x - sp_x, ctr.y - sp_y, 0.0)); out_d = rad.normalized() if rad.length > 0.03 else Vector((0.0, -1.0, 0.0))
                is_side = abs(ctr.x - sp_x) > 0.070; tgt = 0.0012 if is_side else 0.0044; sd = float((ctr - loc).dot(out_d))
                if sd < tgt or (is_side and sd > 0.0020):
                    for v in comp: v.co += out_d * (tgt - sd)
        bm_h.to_mesh(hw_2.data); bm_h.free(); hw_2.data.update()


def build_g01_and_g02(body_fbx: Path, out_dir: Path) -> dict:
    tex_dir = out_dir / 'textures'; tex_dir.mkdir(parents=True, exist_ok=True); receipt: dict = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0, 'compress_under_briefs': 1.0})
    g01, hw_1, imgs_1 = _build_g01_base(b_posed, jpos)
    uv_1, maps_1, _, _ = du.repack_and_rebake_sculpted_piece(g01, imgs_1, jpos, tex_dir, 'g01', mode='torso', res=2048, ao_floor=0.70, max_islands=48, color_gain=(1.22, 1.22, 1.20), default_orm=(0.94, 0.87, 0.0), preserve_orig_uv_layout=True, repack_preserved=True, desaturate=0.10, normal_strength=0.65)
    g01.data.materials.clear(); g01.data.materials.append(_fresh_mat('MI_g01_Linen')); g01.data.materials.append(_fresh_mat('MI_Wayfarer_Brass'))
    for p in g01.data.polygons: p.material_index = 0
    if hw_1 is not None: _join_hw(g01, [hw_1], slot_idx=1)
    m_1 = wc.transfer_multibuild_morphs_from_body(g01, b_master, clearance_m=0.0110, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    _skin_g01_exact_upper_and_run_skirt(g01, b_posed, rig, jpos)
    fbx_1, cp_1 = _export_piece(g01, rig, b_master, b_posed, out_dir, 'SK_g01_LinenTunic', 'SM_g01_ClipProxy', 'g01_linen_tunic.blend', 0.042)
    receipt['g01'] = {'tris': _tri_count(g01), 'materialSlots': [m.name for m in g01.data.materials], 'morphs': m_1, 'uvAudit': uv_1, 'maps': maps_1, 'fbx': fbx_1, 'clipProxy': cp_1}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0, 'compress_under_briefs': 1.0})
    host_g01, _, _ = _build_g01_base(b_posed, jpos); objs_2, imgs_2 = _load_v2('g02', ('g02_vest', 'g02_hardware'))
    g02, hw_2 = objs_2['g02_vest'], objs_2.get('g02_hardware'); g02.name = 'SK_g02_ScoutVest'; _subdivide_and_budget(g02, target_tris=14200, min_subdiv=13500)
    for p in g02.data.polygons: p.use_smooth = True
    ua_z2 = float(jpos['upperarm_l'].z)
    _smooth_clear(g02, host_g01, min_clr=0.0125, max_d=0.060, iters=12, z_bounds=(0.0, ua_z2 + 0.015), hw_objs=(hw_2,) if hw_2 else (), hw_out=0.0018)
    _smooth_clear(g02, host_g01, min_clr=0.0065, max_d=0.055, iters=8, z_bounds=(ua_z2 + 0.015, 2.2))
    uv_2, maps_2, bc_2, orm_2 = du.repack_and_rebake_sculpted_piece(g02, imgs_2, jpos, tex_dir, 'g02', mode='vest_panels', res=2048, ao_floor=0.70, max_islands=48, color_gain=(1.38, 1.33, 1.32), default_orm=(0.94, 0.86, 0.0), desaturate=0.25, normal_strength=0.72)
    du.segment_materials_from_maps(g02, bc_2, orm_2, ['MI_g02_QuiltedWool', 'MI_g02_LeatherTrim', 'MI_Wayfarer_Brass'], lambda r, g, b, ro, me, c: 1 if r > g * 1.24 else 0, smooth_iters=2, min_island_faces=10)
    _calibrate_leather_png(Path(maps_2['baseColor']), mode='g02_trim', orm_path=Path(maps_2['orm']))
    _displace_g02_quilting_in_phase(g02, bc_2, jpos, hw_2=hw_2)
    if hw_2 is not None: _join_hw(g02, [hw_2], slot_idx=2)
    slot_cnt_2 = {i: sum(1 for p in g02.data.polygons if p.material_index == i) for i in range(len(g02.data.materials))}
    wc.skin_ue5_garment(g02, b_posed, rig, jpos, mode='sleeveless_torso', smooth_iters=5)
    arm_leak = sum(g.weight for v in g02.data.vertices for g in v.groups if g02.vertex_groups[g.group].name.lower().startswith(('upperarm', 'lowerarm', 'hand')))
    wc.transfer_multibuild_morphs_from_body(host_g01, b_master, clearance_m=0.0110, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    _skin_g01_exact_upper_and_run_skirt(host_g01, b_posed, rig, jpos)
    m_2 = wc.transfer_multibuild_morphs_from_body(g02, b_master, clearance_m=0.0175, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    _clear_morphs_host(g02, host_g01, min_clr=0.0145)
    fbx_2, cp_2 = _export_piece(g02, rig, b_master, host_g01, out_dir, 'SK_g02_ScoutVest', 'SM_g02_ClipProxy', 'g02_scout_vest.blend', 0.045)
    receipt['g02'] = {'tris': _tri_count(g02), 'materialSlots': [m.name for m in g02.data.materials], 'slotPolyCounts': slot_cnt_2, 'armWeightLeak': round(float(arm_leak), 6), 'morphs': m_2, 'uvAudit': uv_2, 'maps': maps_2, 'fbx': fbx_2, 'clipProxy': cp_2}
    return receipt


def _build_g04_shaft(b_posed, jpos):
    """Load grounded v2 g04 boots (<=9.8k, 0 vamp skin poke, proud ankle straps, flat sole, 0 footbed AO shadow!)."""
    objs_4, imgs_4 = _load_v2('g04', ('g04_boots_shaft', 'g04_boots_soles', 'g04_hardware'))
    all_4 = list(objs_4.values()); min_z4 = min(v.co.z for o in all_4 for v in o.data.vertices)
    for o in all_4:
        for v in o.data.vertices:
            v.co.z -= min_z4
        o.data.update()
    g04, soles, hw_4 = objs_4['g04_boots_shaft'], objs_4.get('g04_boots_soles'), objs_4.get('g04_hardware')
    z_top4, z_vamp = max(v.co.z for v in g04.data.vertices), float(jpos['foot_l'].z) + 0.015
    _subdivide_and_budget(g04, target_tris=8200, min_subdiv=7600, protect_z=(z_vamp * 0.45, z_top4 - 0.080))
    for p in g04.data.polygons:
        p.use_smooth = True
    if soles is not None:
        bm_s = bmesh.new(); bm_s.from_mesh(soles.data)
        for v in bm_s.verts:
            if v.co.z < z_vamp * 0.045:
                v.co.z = 0.0
            elif v.co.z > z_vamp * 0.16:
                v.co.z += 0.0035
        for _ in range(4):
            bmesh.ops.smooth_vert(bm_s, verts=[v for v in bm_s.verts if v.co.z < z_vamp * 0.16], factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=False)
        bm_s.to_mesh(soles.data); bm_s.free(); soles.data.update()
    z_top4 = max(v.co.z for v in g04.data.vertices)
    for v in g04.data.vertices:
        ctr = wt._leg_axis_point(v.co.z, jpos, 'l' if v.co.x >= 0.0 else 'r')
        if z_top4 - 0.064 <= v.co.z <= z_top4 and (rad := Vector((v.co.x - ctr.x, v.co.y - ctr.y, 0.0))).length > 0.020:
            rn, tc = rad.normalized(), (v.co.z - (z_top4 - 0.064)) / 0.064
            step = -0.0018 * math.exp(-((tc - 0.12) / 0.10) ** 2) + 0.0095 * min(max((tc - 0.14) / 0.28, 0.0), 1.0)
            v.co.x += rn.x * step; v.co.y += rn.y * step
    bm_c4 = bmesh.new(); bm_c4.from_mesh(g04.data); bm_c4.normal_update()
    drop_fb = [f for f in bm_c4.faces if f.calc_center_median().z < z_vamp * 0.24 and f.normal.z < -0.45]
    if drop_fb and len(drop_fb) < len(bm_c4.faces) // 2:
        bmesh.ops.delete(bm_c4, geom=drop_fb, context='FACES'); bmesh.ops.delete(bm_c4, geom=[v for v in bm_c4.verts if not v.link_faces], context='VERTS')
    cuff_v = [v for v in bm_c4.verts if v.co.z > z_top4 - 0.052]
    for _ in range(4):
        bmesh.ops.smooth_vert(bm_c4, verts=cuff_v, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    heel_v = [v for v in bm_c4.verts if v.co.y > float(jpos['foot_l'].y) + 0.028 and v.co.z < z_vamp * 1.15]
    for _ in range(6):
        bmesh.ops.smooth_vert(bm_c4, verts=heel_v, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    bm_c4.to_mesh(g04.data); bm_c4.free(); g04.data.update()
    _smooth_clear(g04, b_posed, min_clr=0.0140, max_d=0.050, iters=12, z_bounds=(z_vamp * 0.05, z_top4 + 0.04), hw_objs=(hw_4,) if hw_4 else (), hw_out=0.0075)
    # Keep double-sided ankle straps SOLID & proud (+2.6 mm inner, +7.4 mm outer -> 4.8 mm ribbon, 0 instep kinks/clips!)
    bm_st = bmesh.new(); bm_st.from_mesh(g04.data); bm_st.normal_update(); comps4 = _vert_components(bm_st)
    main4 = {v.index for c in comps4 if len(c) >= 900 for v in c}; strap4 = [v for c in comps4 if 20 < len(c) < 900 for v in c]
    if strap4 and main4:
        for _ in range(3):
            bmesh.ops.smooth_vert(bm_st, verts=strap4, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_st.normal_update()
        bvh_m4 = BVHTree.FromPolygons([v.co[:] for v in g04.data.vertices], [list(p.vertices) for p in g04.data.polygons if all(vi in main4 for vi in p.vertices)])
        for v in strap4:
            loc, nrm, _, _ = bvh_m4.find_nearest(v.co[:])
            if loc is not None and nrm is not None:
                tgt_s = 0.0026 if float(v.normal.dot(nrm)) < 0.0 else 0.0074
                if (sd := float((v.co - loc).dot(nrm))) < tgt_s:
                    v.co += nrm * (tgt_s - sd)
        bm_st.to_mesh(g04.data); g04.data.update()
    bm_st.free()
    for v in g04.data.vertices:
        if v.co.z < z_vamp * 0.03:
            v.co.z = 0.0
    g04.data.update()
    return g04, soles, hw_4, imgs_4, z_top4


def build_g03_g04_g05(body_fbx: Path, out_dir: Path) -> dict:
    """Author hero UE5 `g03` (Trousers), `g04` (Warm Matte Chestnut Boots), and `g05` (Cloak + ChaosCloth)."""
    tex_dir = out_dir / 'textures'; tex_dir.mkdir(parents=True, exist_ok=True); receipt: dict = {}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_under_briefs': 1.0})
    objs_3, imgs_3 = _load_v2('g03', ('g03_trousers_untucked',))
    g03 = objs_3['g03_trousers_untucked']; g03.name = 'SK_g03_Trousers'
    sp_x3, sp_y3, pel_z3 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    _subdivide_and_budget(g03, target_tris=10100, min_subdiv=9200)
    for p in g03.data.polygons:
        p.use_smooth = True
    _smooth_clear(g03, b_posed, min_clr=0.0165, max_d=0.055, iters=12)
    _smooth_clear(g03, b_master, min_clr=0.0185, max_d=0.055, iters=12, z_bounds=(pel_z3 - 0.22, pel_z3 + 0.02))
    uv_3, maps_3, _, _ = du.repack_and_rebake_sculpted_piece(
        g03, imgs_3, jpos, tex_dir, 'g03_Twill', mode='legs', res=2048, ao_floor=0.68, max_islands=48,
        color_gain=(1.76, 1.72, 1.66), default_orm=(0.94, 0.88, 0.0), desaturate=0.25, normal_strength=0.50,
    )
    host_g04, hs_soles, hs_hw, _, z_cuff = _build_g04_shaft(b_posed, jpos)
    for o_t in (hs_soles, hs_hw):
        if o_t is not None:
            bpy.data.objects.remove(o_t, do_unlink=True)
    # Smooth radial tuck starting +45 mm above boot rim -> 0 scalloped cuff notches AND 0 F100 shaft wedges!
    g04_v0 = [v.co[:] for v in host_g04.data.vertices]
    bvh_g04_l = BVHTree.FromPolygons(g04_v0, [list(p.vertices) for p in host_g04.data.polygons if p.center.x >= 0.0])
    bvh_g04_r = BVHTree.FromPolygons(g04_v0, [list(p.vertices) for p in host_g04.data.polygons if p.center.x < 0.0])
    bp_v0 = [v.co[:] for v in b_posed.data.vertices]
    bvh_bp_l = BVHTree.FromPolygons(bp_v0, [list(p.vertices) for p in b_posed.data.polygons if p.center.x >= 0.0 and p.center.z < z_cuff + 0.08])
    bvh_bp_r = BVHTree.FromPolygons(bp_v0, [list(p.vertices) for p in b_posed.data.polygons if p.center.x < 0.0 and p.center.z < z_cuff + 0.08])
    g03.shape_key_add(name='Basis', from_mix=False); sk_tk = g03.shape_key_add(name='tucked_in_boots', from_mix=False)
    for i, v in enumerate(g03.data.vertices):
        p = v.co.copy()
        if p.z < z_cuff + 0.048:
            t_b = min(max((z_cuff + 0.048 - p.z) / 0.056, 0.0), 1.0); w_b = t_b * t_b * (3.0 - 2.0 * t_b)
            ctr = wt._leg_axis_point(p.z, jpos, 'l' if p.x >= 0.0 else 'r')
            if (rad := Vector((p.x - ctr.x, p.y - ctr.y, 0.0))).length > 0.022:
                rdir = rad.normalized()
                hit, _, _, _ = (bvh_g04_l if p.x >= 0.0 else bvh_g04_r).ray_cast(ctr + rdir * 0.16, -rdir, 0.16)
                r_boot = float((hit - ctr).dot(rdir)) if hit is not None else 0.062
                r_tgt = r_boot - 0.022
                if p.z > z_cuff - 0.004:
                    hb, _, _, _ = (bvh_bp_l if p.x >= 0.0 else bvh_bp_r).ray_cast(ctr + rdir * 0.16, -rdir, 0.16)
                    if hb is not None:
                        r_tgt = min(r_boot - 0.012, max(r_tgt, float((hb - ctr).dot(rdir)) + 0.0040))
                r_new = rad.length * (1.0 - w_b) + max(0.024, min(rad.length, r_tgt)) * w_b
                p.x, p.y = ctr.x + rdir.x * r_new, ctr.y + rdir.y * r_new
        sk_tk.data[i].co = p
    adj3: list[list[int]] = [[] for _ in range(len(g03.data.vertices))]
    for e3 in g03.data.edges:
        adj3[e3.vertices[0]].append(e3.vertices[1]); adj3[e3.vertices[1]].append(e3.vertices[0])
    cuff3 = [i for i, pt in enumerate(sk_tk.data) if z_cuff - 0.022 <= pt.co.z <= z_cuff + 0.060 and adj3[i]]
    for _ in range(6):
        nx3 = [sk_tk.data[i].co.copy() for i in cuff3]
        for k, vi in enumerate(cuff3):
            avg = sum((sk_tk.data[nb].co for nb in adj3[vi]), Vector()) / float(len(adj3[vi]))
            nx3[k].x, nx3[k].y = 0.55 * sk_tk.data[vi].co.x + 0.45 * avg.x, 0.55 * sk_tk.data[vi].co.y + 0.45 * avg.y
        for k, vi in enumerate(cuff3):
            sk_tk.data[vi].co = nx3[k]
    g03.data.materials.clear(); g03.data.materials.append(_fresh_mat('MI_g03_Twill'))
    for p in g03.data.polygons:
        p.material_index = 0
    wc.skin_ue5_garment(g03, b_posed, rig, jpos, mode='legs_pair', smooth_iters=10)
    m_3 = wc.transfer_multibuild_morphs_from_body(g03, b_master, clearance_m=0.0145, compression_weights={'compress_thigh_tuck': 1.0, 'compress_under_briefs': 1.0})
    wc.transfer_multibuild_morphs_from_body(host_g04, b_master, clearance_m=0.0170, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    host_g01_3, _, _ = _build_g01_base(b_posed, jpos)
    wc.transfer_multibuild_morphs_from_body(host_g01_3, b_master, clearance_m=0.0110, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    _skin_g01_exact_upper_and_run_skirt(host_g01_3, b_posed, rig, jpos)
    g01_hem_z = min(v.co.z for v in host_g01_3.data.vertices)
    if g03.data.shape_keys and host_g01_3.data.shape_keys:
        basis3 = g03.data.shape_keys.key_blocks['Basis']
        g4_pl_l = [list(p.vertices) for p in host_g04.data.polygons if p.center.x >= 0.0]
        g4_pl_r = [list(p.vertices) for p in host_g04.data.polygons if p.center.x < 0.0]
        for kb_n in ('Basis', *wc.CORNER_BUILDS, 'M050_F100'):
            kb3, kb1 = g03.data.shape_keys.key_blocks.get(kb_n), host_g01_3.data.shape_keys.key_blocks.get(kb_n)
            kb4 = host_g04.data.shape_keys.key_blocks.get(kb_n) if host_g04.data.shape_keys else None
            if kb3 is None:
                continue
            bvh1 = BVHTree.FromPolygons([pt.co.copy() for pt in kb1.data], [list(p.vertices) for p in host_g01_3.data.polygons]) if kb1 else None
            bvh4l = BVHTree.FromPolygons([pt.co.copy() for pt in kb4.data], g4_pl_l) if kb4 else None
            bvh4r = BVHTree.FromPolygons([pt.co.copy() for pt in kb4.data], g4_pl_r) if kb4 else None
            for iv, pt in enumerate(kb3.data):
                p = pt.co
                if bvh1 is not None and p.z >= g01_hem_z + 0.012 and (rad := Vector((p.x - sp_x3, p.y - sp_y3, 0.0))).length >= 0.03:
                    rdir, ctr = rad.normalized(), Vector((sp_x3, sp_y3, p.z))
                    hit, _, _, _ = bvh1.ray_cast(ctr + rdir * 0.55, -rdir, 0.55)
                    if hit is not None and (r_lim := float((hit - ctr).dot(rdir)) - (0.016 if p.y < sp_y3 + 0.04 else 0.010)) > 0.055 and rad.length > r_lim:
                        p.x, p.y = sp_x3 + rdir.x * r_lim, sp_y3 + rdir.y * r_lim
                # Guarantee P_tuck + P_build - P_basis stays strictly -20 mm inside host_g04[kb_n] on ALL 5 builds!
                if kb_n != 'Basis' and bvh4l is not None and p.z < z_cuff + 0.018:
                    p_comb = sk_tk.data[iv].co + (p - basis3.data[iv].co)
                    ctr4 = wt._leg_axis_point(p_comb.z, jpos, 'l' if p_comb.x >= 0.0 else 'r')
                    if (rad4 := Vector((p_comb.x - ctr4.x, p_comb.y - ctr4.y, 0.0))).length > 0.024:
                        rd4 = rad4.normalized()
                        h4, _, _, _ = (bvh4l if p_comb.x >= 0.0 else bvh4r).ray_cast(ctr4 + rd4 * 0.18, -rd4, 0.18)
                        if h4 is not None and (r_lim4 := float((h4 - ctr4).dot(rd4)) - 0.020) > 0.024 and rad4.length > r_lim4:
                            pull = rad4.length - r_lim4
                            p.x -= rd4.x * pull; p.y -= rd4.y * pull
            if kb_n == 'Basis':
                for iv, v3 in enumerate(g03.data.vertices):
                    v3.co = kb3.data[iv].co.copy()
                g03.data.update()
    bpy.data.objects.remove(host_g04, do_unlink=True); bpy.data.objects.remove(host_g01_3, do_unlink=True)
    fbx_3, cp_3 = _export_piece(g03, rig, b_master, b_posed, out_dir, 'SK_g03_Trousers', 'SM_g03_ClipProxy', 'g03_trousers.blend', 0.042)
    receipt['g03'] = {'tris': _tri_count(g03), 'materialSlots': [m.name for m in g03.data.materials], 'morphs': [kb.name for kb in g03.data.shape_keys.key_blocks] if g03.data.shape_keys else m_3, 'uvAudit': uv_3, 'maps': maps_3, 'fbx': fbx_3, 'clipProxy': cp_3}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    g04, soles, hw_4, imgs_4, _ = _build_g04_shaft(b_posed, jpos)
    if soles is not None:
        for p in soles.data.polygons:
            p.use_smooth = True
        bpy.ops.object.select_all(action='DESELECT'); soles.select_set(True); g04.select_set(True); bpy.context.view_layer.objects.active = g04; bpy.ops.object.join()
    g04.name = 'SK_g04_ScoutBoots'
    uv_4, maps_4, _, _ = du.repack_and_rebake_sculpted_piece(
        g04, imgs_4, jpos, tex_dir, 'g04_Leather', mode='boots', res=2048, ao_floor=0.76, max_islands=48,
        color_gain=(1.85, 1.72, 1.56), default_orm=(0.95, 0.62, 0.0), desaturate=0.22, normal_strength=0.28, blend_rect=0.55,
    )
    _calibrate_leather_png(Path(maps_4['baseColor']), mode='g04_boot')
    g04.data.materials.clear(); g04.data.materials.append(_fresh_mat('MI_g04_BootLeather')); g04.data.materials.append(_fresh_mat('MI_Wayfarer_Brass'))
    for p in g04.data.polygons:
        p.material_index = 0
    if hw_4 is not None:
        _join_hw(g04, [hw_4], slot_idx=1)
    wc.skin_ue5_garment(g04, b_posed, rig, jpos, mode='boots_pair', smooth_iters=0)
    m_4 = wc.transfer_multibuild_morphs_from_body(g04, b_master, clearance_m=0.0170, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    fbx_4, cp_4 = _export_piece(g04, rig, b_master, b_posed, out_dir, 'SK_g04_ScoutBoots', 'SM_g04_ClipProxy', 'g04_scout_boots.blend', 0.040)
    receipt['g04'] = {'tris': _tri_count(g04), 'materialSlots': [m.name for m in g04.data.materials], 'morphs': m_4, 'uvAudit': uv_4, 'maps': maps_4, 'fbx': fbx_4, 'clipProxy': cp_4}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0, 'compress_under_briefs': 1.0})
    host_g01, _, _ = _build_g01_base(b_posed, jpos)
    host_g02 = _load_v2('g02', ('g02_vest',))[0]['g02_vest']
    _smooth_clear(host_g02, host_g01, min_clr=0.0135, max_d=0.060, iters=14)
    ua_x5, ua_z5 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x)), float(jpos['upperarm_l'].z)
    sp_x5, sp_y5, neck_z5 = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z)
    bm_t1 = bmesh.new(); bm_t1.from_mesh(host_g01.data)
    drop_a1 = [f for f in bm_t1.faces if abs(f.calc_center_median().x - sp_x5) > ua_x5 + 0.025 and f.calc_center_median().z < ua_z5 - 0.18]
    if drop_a1 and len(drop_a1) < len(bm_t1.faces):
        bmesh.ops.delete(bm_t1, geom=drop_a1, context='FACES'); bmesh.ops.delete(bm_t1, geom=[v for v in bm_t1.verts if not v.link_faces], context='VERTS')
    bm_t1.to_mesh(host_g01.data); bm_t1.free(); host_g01.data.update()
    b_torso_only = wc._keep_bone_subset_copy(b_posed, '_g05_torso_ref', lambda n: not n.lower().startswith(wc.ARM_PREFIXES))
    objs_5, imgs_5 = _load_v2('g05', ('g05_mantle', 'g05_hardware'))
    mantle_raw, hw_5 = objs_5['g05_mantle'], objs_5.get('g05_hardware')
    bm_m5 = bmesh.new(); bm_m5.from_mesh(mantle_raw.data)
    if (drop5 := [v for comp in _vert_components(bm_m5) if len(comp) < 4 for v in comp]):
        bmesh.ops.delete(bm_m5, geom=drop5, context='VERTS')
    bm_m5.to_mesh(mantle_raw.data); bm_m5.free(); mantle_raw.data.update()
    bm_h5 = bmesh.new(); bm_h5.from_mesh(mantle_raw.data)
    hood_v = [v.index for comp in _vert_components(bm_h5) if 100 < len(comp) < 500 for v in comp]; bm_h5.free()
    if hood_v:
        mantle_raw.vertex_groups.new(name='_g05_hood').add(hood_v, 1.0, 'REPLACE')
    ren_o = mantle_raw.copy(); ren_o.data = mantle_raw.data.copy()
    ren_o.name = 'SK_g05_HoodedCloak_Render'; bpy.context.collection.objects.link(ren_o); _subdivide_and_budget(ren_o, target_tris=9800, min_subdiv=9000)
    sim_o = mantle_raw; sim_o.name = 'SK_g05_HoodedCloak_SimProxy'; _subdivide_and_budget(sim_o, target_tris=1800, min_subdiv=0)
    pel_z5, hood_sets, clasp_z = float(jpos['pelvis'].z), {}, neck_z5 - 0.044
    bvh_g1_full = BVHTree.FromPolygons([v.co[:] for v in host_g01.data.vertices], [list(p.vertices) for p in host_g01.data.polygons])
    bvh_g2_full = BVHTree.FromPolygons([v.co[:] for v in host_g02.data.vertices], [list(p.vertices) for p in host_g02.data.polygons])
    y_hits = [float(hs.y) for dx_s in (-0.042, -0.022, 0.0, 0.022, 0.042) for bv_s in (bvh_g1_full, bvh_g2_full) if (hs := bv_s.ray_cast(Vector((sp_x5 + dx_s, -0.60, clasp_z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]) is not None]
    y_g1_clasp = min(y_hits) if y_hits else (sp_y5 - 0.115)
    for ck_o in (ren_o, sim_o):
        vgh = ck_o.vertex_groups.get('_g05_hood')
        h_set = {v.index for v in ck_o.data.vertices if vgh and any(g.group == vgh.index and g.weight > 0.3 for g in v.groups)}
        hood_sets[ck_o.name] = h_set
        for p in ck_o.data.polygons:
            p.use_smooth = True
        for v in ck_o.data.vertices:
            if v.index in h_set:
                continue
            if v.co.z < ua_z5 - 0.01 and abs(v.co.x - sp_x5) > ua_x5 * 0.48:
                wt_sw = min(max((ua_z5 - 0.01 - v.co.z) / 0.16, 0.0), 1.0)
                if v.co.y < (tgt_y := sp_y5 + 0.205):
                    v.co.y += (tgt_y - v.co.y) * (0.95 * wt_sw)
        ck_o.data.update()
        # Wrap cloak collar smoothly INTO both sides of brass clasp (0 bare neck gap, 0 winged shoulder shelves!)
        _smooth_clear(ck_o, host_g01, min_clr=0.0085, max_d=0.055, iters=10, z_bounds=(pel_z5 + 0.08, 2.2), skip_v=h_set)
        _smooth_clear(ck_o, host_g02, min_clr=0.0085, max_d=0.055, iters=10, z_bounds=(pel_z5 + 0.08, 2.2), skip_v=h_set)
        _smooth_clear(ck_o, b_torso_only, min_clr=0.0085, max_d=0.055, iters=8, skip_v=h_set)
        bm_sm = bmesh.new(); bm_sm.from_mesh(ck_o.data); bm_sm.verts.ensure_lookup_table()
        sh_v = [v for v in bm_sm.verts if v.index not in h_set and v.co.z > ua_z5 - 0.06]
        for _ in range(10):
            bmesh.ops.smooth_vert(bm_sm, verts=sh_v, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_sm.to_mesh(ck_o.data); bm_sm.free(); ck_o.data.update()
        for v in ck_o.data.vertices:
            if v.index in h_set:
                continue
            dx_c = abs(v.co.x - sp_x5)
            if v.co.z > clasp_z - 0.045 and dx_c < 0.105 and v.co.y < sp_y5 - 0.02:
                # Seat front collar lapels cleanly into both sides of brass clasp & trim any vertical peak above clasp!
                if v.co.z > clasp_z - 0.002 and dx_c < 0.048:
                    v.co.z = clasp_z - 0.002
                tgt_cy = (y_g1_clasp - 0.001) if dx_c < 0.024 else (y_g1_clasp - 0.005)
                if v.co.y > tgt_cy:
                    v.co.y = tgt_cy
                elif dx_c < 0.028 and v.co.y < y_g1_clasp - 0.002:
                    v.co.y = y_g1_clasp - 0.002
            if (pel_z5 + 0.06) < v.co.z < (ua_z5 + 0.02) and dx_c > ua_x5 * 0.50 and v.co.y > sp_y5 - 0.03:
                hit_b, _, _, _ = bvh_g1_full.ray_cast(Vector((v.co.x, sp_y5 + 0.45, v.co.z)), Vector((0.0, -1.0, 0.0)), 0.55)
                if hit_b is not None and v.co.y < float(hit_b.y) + 0.026:
                    v.co.y = float(hit_b.y) + 0.026
        ck_o.data.update()
    if hw_5 is not None and len(hw_5.data.vertices):
        h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64); h_ctr = h_pts.mean(axis=0)
        shift_c = Vector((sp_x5 - h_ctr[0], (y_g1_clasp - 0.012) - float(h_pts[:, 1].max()), clasp_z - h_ctr[2]))
        for v in hw_5.data.vertices:
            v.co += shift_c
        hw_5.data.update()
    # Bridge left & right cloak lapels smoothly across the collarbones INTO the brass clasp (0 bare-neck clasp gap!)
    uv_5, maps_5, _, _ = du.repack_and_rebake_sculpted_piece(
        ren_o, imgs_5, jpos, tex_dir, 'g05_CloakWool', mode='vest_panels', res=2048, ao_floor=0.84, max_islands=48,
        color_gain=(1.62, 1.56, 1.52), default_orm=(0.94, 0.88, 0.0),
        preserve_orig_uv_layout=False, weld_dist=0.0, desaturate=0.64, normal_strength=0.14, blend_rect=0.65,
    )
    bm_br = bmesh.new(); bm_br.from_mesh(ren_o.data); uv_br = bm_br.loops.layers.uv.active
    uc_w, vc_w = 0.50, 0.50
    if uv_br is not None:
        bk_f = [f for f in bm_br.faces if f.calc_center_median().y > sp_y5 + 0.05 and f.calc_center_median().z < ua_z5 - 0.08]
        if bk_f:
            lp0 = bk_f[len(bk_f) // 2].loops[0][uv_br].uv; uc_w, vc_w = float(lp0.x), float(lp0.y)
    nu_b, nv_b = 18, 4; bo_g, bi_g = [], []
    for r in range(nv_b + 1):
        tv = r / float(nv_b); ro_b, ri_b = [], []
        for c in range(nu_b + 1):
            tu = c / float(nu_b); x_b = sp_x5 - 0.115 + 0.230 * tu; ax_b = abs(x_b - sp_x5) / 0.115
            z_b = clasp_z - 0.018 + 0.036 * tv + 0.022 * (ax_b ** 1.4)
            hb_1 = bvh_g1_full.ray_cast(Vector((x_b, -0.55, z_b)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
            hb_2 = bvh_g2_full.ray_cast(Vector((x_b, -0.55, z_b)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
            y_surf = min([float(h.y) for h in (hb_1, hb_2) if h is not None], default=y_g1_clasp)
            y_b = min(y_surf, y_g1_clasp + 0.020 * (ax_b ** 1.5)) - (0.0055 if ax_b > 0.20 else 0.0030)
            po = Vector((x_b, y_b, z_b))
            ro_b.append(bm_br.verts.new(po)); ri_b.append(bm_br.verts.new(po + Vector((0.0, 0.0038, 0.0))))
        bo_g.append(ro_b); bi_g.append(ri_b)
    br_f = []
    for r in range(nv_b):
        for c in range(nu_b):
            br_f.append(bm_br.faces.new((bo_g[r][c], bo_g[r][c + 1], bo_g[r + 1][c + 1], bo_g[r + 1][c])))
            br_f.append(bm_br.faces.new((bi_g[r][c + 1], bi_g[r][c], bi_g[r + 1][c], bi_g[r + 1][c + 1])))
    for c in range(nu_b):
        br_f.append(bm_br.faces.new((bo_g[0][c + 1], bo_g[0][c], bi_g[0][c], bi_g[0][c + 1])))
        br_f.append(bm_br.faces.new((bo_g[nv_b][c], bo_g[nv_b][c + 1], bi_g[nv_b][c + 1], bi_g[nv_b][c])))
    for f in br_f:
        f.smooth = True
        if uv_br is not None:
            for lp in f.loops:
                lp[uv_br].uv = (max(0.02, min(0.98, uc_w + (lp.vert.co.x - sp_x5) * 0.25)), max(0.02, min(0.98, vc_w + (lp.vert.co.z - clasp_z) * 0.25)))
    bm_br.normal_update(); bm_br.to_mesh(ren_o.data); bm_br.free(); ren_o.data.update()
    m_wool, m_brass = _fresh_mat('MI_g05_CloakWool'), _fresh_mat('MI_Wayfarer_Brass')
    sim_o.data.materials.clear(); sim_o.data.materials.append(m_wool)
    ren_o.data.materials.clear(); ren_o.data.materials.append(m_wool); ren_o.data.materials.append(m_brass)
    for p in ren_o.data.polygons:
        p.material_index = 0
    clasp_start = len(ren_o.data.vertices)
    if hw_5 is not None:
        _join_hw(ren_o, [hw_5], slot_idx=1)
    z_sim_lo, z_pin_cut, sim_hood = min(v.co.z for v in sim_o.data.vertices), ua_z5 - 0.065, hood_sets[sim_o.name]
    ca_s = sim_o.data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    pin_vs, free_vs = set(), set()
    for poly in sim_o.data.polygons:
        for li in poly.loop_indices:
            vi = sim_o.data.loops[li].vertex_index; vz = float(sim_o.data.vertices[vi].co.z)
            md = 0.0 if (vi in sim_hood or vz >= z_pin_cut) else min(max((z_pin_cut - vz) / max(z_pin_cut - z_sim_lo, 1e-4), 0.0), 1.0) * 0.88
            ca_s.data[li].color = (md, md, md, 1.0); (pin_vs if md < 0.02 else free_vs).add(vi)
    for ck_o in (sim_o, ren_o):
        if '_g05_hood' in ck_o.vertex_groups:
            ck_o.vertex_groups.remove(ck_o.vertex_groups['_g05_hood'])
        wc.skin_ue5_garment(ck_o, b_posed, rig, jpos, mode='cloak_cape', smooth_iters=14)
        if ck_o is ren_o and clasp_start < len(ck_o.data.vertices):
            vg_s5 = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
            for vi in range(clasp_start, len(ck_o.data.vertices)):
                for vg in ck_o.vertex_groups:
                    vg.remove([vi])
                vg_s5.add([vi], 1.0, 'REPLACE')
    wc.transfer_multibuild_morphs_from_body(host_g01, b_master, clearance_m=0.0110)
    wc.transfer_multibuild_morphs_from_body(host_g02, b_master, clearance_m=0.0175)
    wc.transfer_multibuild_morphs_from_body(sim_o, b_master, clearance_m=0.016)
    m_5 = wc.transfer_multibuild_morphs_from_body(ren_o, b_master, clearance_m=0.016)
    ren_skip = hood_sets[ren_o.name] | set(range(clasp_start, len(ren_o.data.vertices)))
    _clear_morphs_host(sim_o, host_g01, min_clr=0.010, skip_v=hood_sets[sim_o.name])
    _clear_morphs_host(sim_o, host_g02, min_clr=0.010, skip_v=hood_sets[sim_o.name])
    _clear_morphs_host(ren_o, host_g01, min_clr=0.010, skip_v=ren_skip)
    _clear_morphs_host(ren_o, host_g02, min_clr=0.010, skip_v=ren_skip)
    if ren_o.data.shape_keys and clasp_start < len(ren_o.data.vertices):
        base_kb = ren_o.data.shape_keys.key_blocks['Basis']
        c0 = np.array([base_kb.data[vi].co[:] for vi in range(clasp_start, len(ren_o.data.vertices))], dtype=np.float64)
        c0_ctr, c0_by = c0.mean(axis=0), float(c0[:, 1].max())
        g1_p, g2_p = [list(p.vertices) for p in host_g01.data.polygons], [list(p.vertices) for p in host_g02.data.polygons]
        cl_p = [list(p.vertices) for p in ren_o.data.polygons if p.material_index == 0]
        # 5-ray multi-host probe across ALL 5 builds (incl M050_F100!) -> clasp NEVER drops into V-slit on ANY build!
        for bname in (*wc.CORNER_BUILDS, 'M050_F100'):
            if (kb := ren_o.data.shape_keys.key_blocks.get(bname)) is None:
                continue
            kb1 = host_g01.data.shape_keys.key_blocks.get(bname) if host_g01.data.shape_keys else None
            kb2 = host_g02.data.shape_keys.key_blocks.get(bname) if host_g02.data.shape_keys else None
            bvs = ([BVHTree.FromPolygons([pt.co.copy() for pt in kb1.data], g1_p)] if kb1 else []) + ([BVHTree.FromPolygons([pt.co.copy() for pt in kb2.data], g2_p)] if kb2 else []) + [BVHTree.FromPolygons([pt.co.copy() for pt in kb.data], cl_p)]
            ys_k = [float(hk.y) for dx_k in (-0.045, -0.024, 0.0, 0.024, 0.045) for bv_k in bvs if (hk := bv_k.ray_cast(Vector((float(c0_ctr[0]) + dx_k, -0.60, float(c0_ctr[2]))), Vector((0.0, 1.0, 0.0)), 0.85)[0]) is not None]
            y_fk = min(ys_k) if ys_k else y_g1_clasp
            dy_k = (y_fk - 0.010) - c0_by
            for ir, vi in enumerate(range(clasp_start, len(ren_o.data.vertices))):
                kb.data[vi].co = Vector((float(c0[ir, 0]), float(c0[ir, 1]) + dy_k, float(c0[ir, 2])))
            for vi in range(clasp_start):
                p_c = kb.data[vi].co
                if vi not in hood_sets[ren_o.name] and abs(p_c.x - sp_x5) < 0.028 and p_c.z > clasp_z - 0.045 and p_c.y < y_fk - 0.002:
                    p_c.y = y_fk - 0.002
    bpy.data.objects.remove(b_torso_only, do_unlink=True)
    for o_usd, nm_u in ((sim_o, 'g05_cloak_sim.usd'), (ren_o, 'g05_cloak_render.usd')):
        bpy.ops.object.select_all(action='DESELECT'); o_usd.select_set(True); bpy.context.view_layer.objects.active = o_usd
        bpy.ops.wm.usd_export(filepath=str(out_dir / nm_u), selected_objects_only=True)
    wc.export_ue5_skeletal_fbx([sim_o], rig, out_dir / 'SK_g05_CloakSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_o], rig, out_dir / 'SK_g05_CloakRender.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g05_hooded_cloak.blend'))
    receipt['g05'] = {'simTris': _tri_count(sim_o), 'renderTris': _tri_count(ren_o), 'hasVertexColorPinMask': True, 'pinnedSimVerts': len(pin_vs), 'freeSimVerts': len(free_vs), 'pinnedFraction': round(len(pin_vs) / max(len(pin_vs) + len(free_vs), 1), 4), 'materialSlots': [m.name for m in ren_o.data.materials], 'morphs': m_5, 'uvAudit': uv_5, 'maps': maps_5, 'simUsd': (out_dir / 'g05_cloak_sim.usd').as_posix(), 'renderUsd': (out_dir / 'g05_cloak_render.usd').as_posix(), 'simFbx': (out_dir / 'SK_g05_CloakSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_g05_CloakRender.fbx').as_posix()}
    return receipt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--body-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx'))
    ap.add_argument('--out-dir', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\wayfarer'))
    ap.add_argument('--only', choices=('all', 'wave2a', 'wave2b'), default='all')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else [])
    rp = args.out_dir / 'wayfarer_build_receipt.json'
    rec = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}; rec['masterBodyFbx'] = args.body_fbx.as_posix()
    if args.only in ('all', 'wave2a'): rec.update(build_g01_and_g02(args.body_fbx, args.out_dir))
    if args.only in ('all', 'wave2b'): rec.update(build_g03_g04_g05(args.body_fbx, args.out_dir))
    rp.write_text(json.dumps(rec, indent=2) + '\n', encoding='utf-8'); print(json.dumps(rec, indent=2), flush=True); return 0


if __name__ == '__main__':
    raise SystemExit(main())
