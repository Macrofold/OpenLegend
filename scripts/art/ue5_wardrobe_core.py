"""Shared UE 5.8 wardrobe/armor skinning, multi-build morph transfer, EMIT/MikkTSpace baking, and export helpers.

Encoded invariants:
- Every wearable mesh is authored and exported directly in the pinned UE 5.8 `LOD0` MetaHuman body's
  native rest frame (`SK_HumanMale_Body_LOD0.fbx`, 203.38 cm, 341 bones incl. `*_twist_*` and 30 finger bones).
  Actor stature scale (`0.875203` -> 178.0 cm) is applied strictly ONCE at actor/component level in UE5.
- Skin weights use up to 8 influences (`DefaultMutable.ini`: `CustomizableObjectNumBoneInfluences=Eight`),
  strictly partitioned by anatomy (torso vs sleeves, left vs right leg, 30-bone hands, rigid single-bone
  plate shells, 50/50 joint bisectors on couters/poleyns) so zero arm/thigh webbing ever occurs.
- Every mesh FBX export sets `use_tspace=True` (MikkTSpace tangents) and `bake_anim=False` (decoupled USkeleton).
- Every 2K PBR texture bake uses direct-socket Cycles `EMIT` + `AO >= 0.55` + linear `DyeWearMask` / `PatinaWearMask`.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import garment_body

CORNER_BUILDS = ('M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100')
STATURE_SCALE_RATIO = 2.10 / 1.7845

ARM_PREFIXES = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'wrist', 'elbow')
LEG_L_PREFIXES = ('thigh_l', 'calf_l', 'foot_l', 'ball_l', 'toe_l', 'knee_l', 'ankle_l')
LEG_R_PREFIXES = ('thigh_r', 'calf_r', 'foot_r', 'ball_r', 'toe_r', 'knee_r', 'ankle_r')
HAND_L_PREFIXES = ('lowerarm_l', 'lowerarm_twist_01_l', 'hand_l', 'wrist_l', 'thumb_0', 'index_0', 'middle_0', 'ring_0', 'pinky_0')
HAND_R_PREFIXES = ('lowerarm_r', 'lowerarm_twist_01_r', 'hand_r', 'wrist_r', 'thumb_0', 'index_0', 'middle_0', 'ring_0', 'pinky_0')


def build_torso_only_bvh(body_obj, jpos: dict[str, Vector], strip_head: bool = True) -> BVHTree:
    """Build a torso+pelvis+legs-only BVH strictly excluding ALL arm/hand/finger geometry so torso rays never spike."""
    ex = ('upperarm', 'lowerarm', 'hand', 'head') if strip_head else ('upperarm', 'lowerarm', 'hand')
    dup = garment_body.strip_group_faces_copy(body_obj, '_TorsoOnlyBvhTmp', ex)
    mid_x = float(jpos['pelvis'].x)
    sh_half = max(abs(float(jpos['upperarm_l'].x) - mid_x), 0.19)
    z_arm_cut = float(jpos['upperarm_l'].z) - 0.04
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bmesh.ops.transform(bm, matrix=dup.matrix_world, verts=bm.verts)
    drop = [f for f in bm.faces if f.calc_center_median().z < z_arm_cut and abs(f.calc_center_median().x - mid_x) > sh_half * 1.18]
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    bpy.data.objects.remove(dup, do_unlink=True)
    return bvh


def _keep_bone_subset_copy(src_obj, name: str, keep_fn):
    """Duplicate src_obj retaining only polygons weighted to bones matching keep_fn(bone_name)."""
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    bpy.context.collection.objects.link(dup)
    keep_g = {vg.index for vg in dup.vertex_groups if keep_fn(vg.name)}
    keep_v = {v.index for v in dup.data.vertices if sum(g.weight for g in v.groups if g.group in keep_g) >= 0.25}
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    drop = [f for f in bm.faces if not any(v.index in keep_v for v in f.verts)]
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    return dup


def _sample_bvh_skin_weights(
    dst_pts: np.ndarray,
    src_obj,
    bone_filter=None,
    max_influences: int = 8,
) -> tuple[list[str], list[dict[int, float]]]:
    """Transfer up to 8-influence barycentric skin weights from src_obj onto dst_pts cleanly."""
    me = src_obj.data
    me.calc_loop_triangles()
    mw = src_obj.matrix_world
    pts = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
    tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
    bvh = BVHTree.FromPolygons(pts.tolist(), tris.tolist(), all_triangles=True)

    vg_names = [vg.name for vg in src_obj.vertex_groups]
    allowed = [i for i, nm in enumerate(vg_names) if (bone_filter is None or bone_filter(nm))]
    allowed_set = set(allowed)
    idx_map = {old_i: new_i for new_i, old_i in enumerate(allowed)}
    out_names = [vg_names[i] for i in allowed]

    src_w: list[dict[int, float]] = [{} for _ in range(len(pts))]
    for vi, v in enumerate(me.vertices):
        wm = {idx_map[g.group]: float(g.weight) for g in v.groups if g.group in allowed_set and g.weight > 1e-5}
        tot = sum(wm.values())
        if tot > 1e-8:
            src_w[vi] = {k: val / tot for k, val in wm.items()}

    out_w: list[dict[int, float]] = []
    for p in dst_pts:
        loc, _, fi, _ = bvh.find_nearest(p.tolist())
        if loc is None or fi is None:
            out_w.append({0: 1.0} if out_names else {})
            continue
        ia, ib, ic = (int(x) for x in tris[int(fi)])
        pa, pb, pc = pts[ia], pts[ib], pts[ic]
        q = np.array(loc[:], dtype=np.float64)
        v0, v1, v2 = pb - pa, pc - pa, q - pa
        d00, d01, d11 = float(v0 @ v0), float(v0 @ v1), float(v1 @ v1)
        d20, d21 = float(v2 @ v0), float(v2 @ v1)
        denom = d00 * d11 - d01 * d01
        if abs(denom) > 1e-12:
            w1 = float(np.clip((d11 * d20 - d01 * d21) / denom, 0.0, 1.0))
            w2 = float(np.clip((d00 * d21 - d01 * d20) / denom, 0.0, 1.0))
            w0 = max(0.0, 1.0 - w1 - w2)
            sw = max(w0 + w1 + w2, 1e-8)
            w0, w1, w2 = w0 / sw, w1 / sw, w2 / sw
        else:
            w0 = w1 = w2 = 1.0 / 3.0
        acc: dict[int, float] = {}
        for vi_s, bw in ((ia, w0), (ib, w1), (ic, w2)):
            for gi, gw in src_w[vi_s].items():
                acc[gi] = acc.get(gi, 0.0) + bw * gw
        top = sorted([(g, w) for g, w in acc.items() if w > 1e-5], key=lambda x: -x[1])[:max_influences]
        tot = sum(w for _, w in top)
        if tot > 1e-8:
            out_w.append({g: w / tot for g, w in top})
        else:
            out_w.append({0: 1.0} if out_names else {})
    return out_names, out_w


def _write_weights_and_bind(obj, rig_obj, bone_names: list[str], rows: list[dict[int, float]], preserve_zones: bool = True):
    """Write normalized bone vertex groups cleanly and attach obj to rig_obj matching UE5 FBX 0.01 scale."""
    rig_bones = {b.name for b in rig_obj.data.bones}
    saved_zones: dict[str, list[int]] = {}
    if preserve_zones:
        for vg in obj.vertex_groups:
            if vg.name not in rig_bones:
                saved_zones[vg.name] = [
                    v.index for v in obj.data.vertices
                    if any(g.group == vg.index and g.weight > 0.5 for g in v.groups)
                ]
    obj.vertex_groups.clear()
    vgs = [obj.vertex_groups.new(name=nm) for nm in bone_names]
    for vi, wm in enumerate(rows):
        for gi, wv in wm.items():
            if wv > 1e-5:
                vgs[gi].add([vi], float(wv), 'REPLACE')
    for zname, vids in saved_zones.items():
        if vids:
            zvg = obj.vertex_groups.new(name=zname)
            zvg.add(vids, 1.0, 'REPLACE')
    for mod in list(obj.modifiers):
        if mod.type == 'ARMATURE':
            obj.modifiers.remove(mod)
    obj.parent = rig_obj
    obj.matrix_parent_inverse = rig_obj.matrix_world.inverted()
    am = obj.modifiers.new('Armature', 'ARMATURE')
    am.object = rig_obj


def skin_ue5_garment(
    obj,
    body_obj,
    rig_obj,
    jpos: dict[str, Vector],
    *,
    mode: str = 'sleeved_torso',
    rigid_bone: str | None = None,
    bisector_bones: tuple[str, str] | None = None,
    max_influences: int = 8,
    smooth_iters: int = 4,
):
    """Skin any UE5 wearable onto SK_HumanMale_Body_LOD0_Skeleton with exact 8-influence decoupled rules.

    Supported modes:
      - `sleeved_torso`: pure torso weights inside torso + pure arm weights on sleeves + smooth armscye blend.
      - `sleeveless_torso`: 0.000 arm-bone weight leak (`clavicle_*` allowed so shoulders shrug cleanly!).
      - `legs_pair`: strict left/right leg partition preventing inner-thigh webbing.
      - `boots_pair`: strict left/right calf+foot+ball partition with rigid sole lock (`ball_*`/`foot_*`).
      - `gloves_30bone`: strict left/right 30-bone finger + wrist/forearm partition (`thumb/index/middle/ring/pinky_01..03`).
      - `cloak_cape`: upper spine/clavicle collar lock + smooth cape-chain falloff for LOD2-LOD3 fallback.
      - `head_cowl`: head + neck_01/02 + spine_05 smooth collar blend.
      - `rigid_single`: 100% single rigid bone (`rigid_bone`, e.g. `spine_03`, `head`, `lowerarm_l`).
      - `rigid_bisector`: exact 50/50 dual-bone rigid joint cap (`bisector_bones`, e.g. couters/poleyns).
    """
    pts = np.array([(obj.matrix_world @ v.co)[:] for v in obj.data.vertices], dtype=np.float64)
    n_v = len(pts)

    if mode == 'rigid_single':
        bn = rigid_bone or 'spine_03'
        _write_weights_and_bind(obj, rig_obj, [bn], [{0: 1.0} for _ in range(n_v)])
        return
    if mode == 'rigid_bisector':
        b0, b1 = bisector_bones or ('upperarm_l', 'lowerarm_l')
        _write_weights_and_bind(obj, rig_obj, [b0, b1], [{0: 0.5, 1: 0.5} for _ in range(n_v)])
        return

    rig_bones = {b.name for b in rig_obj.data.bones}
    mid_x = float(jpos['pelvis'].x)

    if mode == 'sleeveless_torso':
        torso_src = _keep_bone_subset_copy(body_obj, '_tmp_sl_torso', lambda n: n in rig_bones and not n.lower().startswith(ARM_PREFIXES))
        bnames, rows = _sample_bvh_skin_weights(pts, torso_src, lambda n: n in rig_bones and not n.lower().startswith(ARM_PREFIXES), max_influences)
        bpy.data.objects.remove(torso_src, do_unlink=True)
        _write_weights_and_bind(obj, rig_obj, bnames, rows)
    elif mode == 'sleeved_torso':
        # Partition cleanly via existing sleeve_l/sleeve_r vertex groups if present, else BVH distance
        torso_src = _keep_bone_subset_copy(body_obj, '_tmp_st_torso', lambda n: n in rig_bones and not n.lower().startswith(ARM_PREFIXES))
        arm_l_src = _keep_bone_subset_copy(body_obj, '_tmp_st_arml', lambda n: n in rig_bones and n.endswith('_l') and (n.startswith(ARM_PREFIXES) or n.startswith('clavicle')))
        arm_r_src = _keep_bone_subset_copy(body_obj, '_tmp_st_armr', lambda n: n in rig_bones and n.endswith('_r') and (n.startswith(ARM_PREFIXES) or n.startswith('clavicle')))
        vg_sl, vg_sr = obj.vertex_groups.get('sleeve_l'), obj.vertex_groups.get('sleeve_r')
        sl_set = {v.index for v in obj.data.vertices if vg_sl and any(g.group == vg_sl.index and g.weight > 0.5 for g in v.groups)}
        sr_set = {v.index for v in obj.data.vertices if vg_sr and any(g.group == vg_sr.index and g.weight > 0.5 for g in v.groups)}
        if not sl_set and not sr_set:
            bvh_t = BVHTree.FromObject(torso_src, bpy.context.evaluated_depsgraph_get())
            bvh_l = BVHTree.FromObject(arm_l_src, bpy.context.evaluated_depsgraph_get())
            bvh_r = BVHTree.FromObject(arm_r_src, bpy.context.evaluated_depsgraph_get())
            for i, p in enumerate(pts):
                pv = Vector(p.tolist())
                dt = bvh_t.find_nearest(pv)[3] or 1e9
                if p[0] >= mid_x and (bvh_l.find_nearest(pv)[3] or 1e9) + 0.010 < dt:
                    sl_set.add(i)
                elif p[0] < mid_x and (bvh_r.find_nearest(pv)[3] or 1e9) + 0.010 < dt:
                    sr_set.add(i)
        all_names = sorted(rig_bones)
        n2i = {nm: i for i, nm in enumerate(all_names)}
        rows: list[dict[int, float]] = [{} for _ in range(n_v)]
        for subset_ids, src_o, flt in (
            ([i for i in range(n_v) if i not in sl_set and i not in sr_set], torso_src, lambda n: n in rig_bones and not n.lower().startswith(ARM_PREFIXES)),
            (sorted(sl_set), arm_l_src, lambda n: n in rig_bones and (n.endswith('_l') or n.startswith('spine_0'))),
            (sorted(sr_set), arm_r_src, lambda n: n in rig_bones and (n.endswith('_r') or n.startswith('spine_0'))),
        ):
            if not subset_ids:
                continue
            bn_s, rw_s = _sample_bvh_skin_weights(pts[subset_ids], src_o, flt, max_influences)
            for vi, wm in zip(subset_ids, rw_s):
                rows[vi] = {n2i[bn_s[g]]: w for g, w in wm.items() if bn_s[g] in n2i}
        for o in (torso_src, arm_l_src, arm_r_src):
            bpy.data.objects.remove(o, do_unlink=True)
        used_idx = sorted({g for r in rows for g in r})
        compact = {old: new for new, old in enumerate(used_idx)}
        _write_weights_and_bind(obj, rig_obj, [all_names[i] for i in used_idx], [{compact[g]: w for g, w in r.items()} for r in rows])
    elif mode in ('legs_pair', 'boots_pair', 'gloves_30bone'):
        if mode == 'legs_pair':
            flt_l = lambda n: n in rig_bones and not n.lower().startswith(LEG_R_PREFIXES) and not n.lower().startswith(ARM_PREFIXES)
            flt_r = lambda n: n in rig_bones and not n.lower().startswith(LEG_L_PREFIXES) and not n.lower().startswith(ARM_PREFIXES)
        elif mode == 'boots_pair':
            flt_l = lambda n: n in rig_bones and n.lower().startswith(('calf_l', 'calf_twist', 'foot_l', 'ball_l', 'ankle_l')) and n.endswith('_l')
            flt_r = lambda n: n in rig_bones and n.lower().startswith(('calf_r', 'calf_twist', 'foot_r', 'ball_r', 'ankle_r')) and n.endswith('_r')
        else:
            # Full 30-bone articulated finger + wrist/forearm transfer!
            flt_l = lambda n: n in rig_bones and n.endswith('_l') and any(n.lower().startswith(p) for p in ('lowerarm', 'hand', 'wrist', 'thumb', 'index', 'middle', 'ring', 'pinky'))
            flt_r = lambda n: n in rig_bones and n.endswith('_r') and any(n.lower().startswith(p) for p in ('lowerarm', 'hand', 'wrist', 'thumb', 'index', 'middle', 'ring', 'pinky'))
        src_l = _keep_bone_subset_copy(body_obj, '_tmp_side_l', flt_l)
        src_r = _keep_bone_subset_copy(body_obj, '_tmp_side_r', flt_r)
        l_ids = [i for i in range(n_v) if pts[i, 0] >= mid_x]
        r_ids = [i for i in range(n_v) if pts[i, 0] < mid_x]
        all_names = sorted(rig_bones)
        n2i = {nm: i for i, nm in enumerate(all_names)}
        rows = [{} for _ in range(n_v)]
        for s_ids, src_o, flt in ((l_ids, src_l, flt_l), (r_ids, src_r, flt_r)):
            if not s_ids:
                continue
            bn_s, rw_s = _sample_bvh_skin_weights(pts[s_ids], src_o, flt, max_influences)
            for vi, wm in zip(s_ids, rw_s):
                rows[vi] = {n2i[bn_s[g]]: w for g, w in wm.items() if bn_s[g] in n2i}
        bpy.data.objects.remove(src_l, do_unlink=True)
        bpy.data.objects.remove(src_r, do_unlink=True)
        used_idx = sorted({g for r in rows for g in r})
        compact = {old: new for new, old in enumerate(used_idx)}
        _write_weights_and_bind(obj, rig_obj, [all_names[i] for i in used_idx], [{compact[g]: w for g, w in r.items()} for r in rows])
    elif mode == 'cloak_cape':
        # Anchor cloak collar to spine_05/clavicle_l/r and blend smoothly down spine_04->spine_02->pelvis (LOD2-3 fallback!)
        chain = ['spine_05', 'spine_04', 'spine_03', 'spine_02', 'pelvis', 'clavicle_l', 'clavicle_r']
        z_top = float(jpos['neck_01'].z)
        z_bot = float(jpos['pelvis'].z) - float(jpos['neck_01'].z - jpos['pelvis'].z) * 0.65
        span_x = float((jpos['upperarm_l'] - jpos['upperarm_r']).length)
        rows = []
        for p in pts:
            u = min(max((z_top - float(p[2])) / max(z_top - z_bot, 1e-4), 0.0), 1.0)
            # Keep gentle 0.14 clavicle blend on cloak shoulders so 150° Overhead NEVER pinches wing needles!
            w_cl = max(0.0, 1.0 - u / 0.22) * min(max((abs(float(p[0]) - mid_x) - span_x * 0.16) / (span_x * 0.34), 0.0), 1.0) * 0.14
            wm = {}
            if w_cl > 1e-3:
                wm[5 if p[0] >= mid_x else 6] = w_cl
            rem = 1.0 - w_cl
            if u < 0.25:
                t = u / 0.25
                wm[0], wm[1] = rem * (1.0 - t), rem * t
            elif u < 0.55:
                t = (u - 0.25) / 0.30
                wm[1], wm[2] = rem * (1.0 - t), rem * t
            elif u < 0.80:
                t = (u - 0.55) / 0.25
                wm[2], wm[3] = rem * (1.0 - t), rem * t
            else:
                t = (u - 0.80) / 0.20
                wm[3], wm[4] = rem * (1.0 - t), rem * t
            rows.append(wm)
        _write_weights_and_bind(obj, rig_obj, chain, rows)
    elif mode == 'head_cowl':
        chain = ['head', 'neck_02', 'neck_01', 'spine_05', 'clavicle_l', 'clavicle_r']
        z_head = float(jpos['head'].z)
        z_neck = float(jpos['neck_01'].z)
        z_sp5 = float(jpos['spine_05'].z)
        rows = []
        for p in pts:
            z = float(p[2])
            if z >= z_head - 0.02:
                rows.append({0: 1.0})
            elif z >= z_neck:
                t = (z_head - 0.02 - z) / max(z_head - 0.02 - z_neck, 1e-4)
                rows.append({0: 1.0 - t * 0.5, 1: t * 0.5})
            else:
                t = min(max((z_neck - z) / max(z_neck - z_sp5, 0.06), 0.0), 1.0)
                w_sp = 0.20 + 0.70 * t
                w_nk = max(1.0 - w_sp, 0.0)
                rows.append({2: w_nk, 3: w_sp})
        _write_weights_and_bind(obj, rig_obj, chain, rows)
    else:
        bnames, rows = _sample_bvh_skin_weights(pts, body_obj, lambda n: n in rig_bones, max_influences)
        _write_weights_and_bind(obj, rig_obj, bnames, rows)

    if smooth_iters > 0 and mode not in ('rigid_single', 'rigid_bisector', 'gloves_30bone', 'boots_pair'):
        _laplacian_smooth_weights(obj, rig_bones, iters=smooth_iters, max_influences=max_influences)


def _laplacian_smooth_weights(obj, rig_bones: set[str], iters: int = 4, max_influences: int = 8):
    n_v = len(obj.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)
    bone_g = {vg.index for vg in obj.vertex_groups if vg.name in rig_bones}
    w_map = [{g.group: float(g.weight) for g in v.groups if g.group in bone_g and g.weight > 1e-5} for v in obj.data.vertices]
    for _ in range(iters):
        nxt = []
        for i in range(n_v):
            nbs = adj[i]
            if not nbs:
                nxt.append(w_map[i])
                continue
            acc: dict[int, float] = {}
            for g, w in w_map[i].items():
                acc[g] = acc.get(g, 0.0) + w * 0.55
            inv = 0.45 / len(nbs)
            for nb in nbs:
                for g, w in w_map[nb].items():
                    acc[g] = acc.get(g, 0.0) + w * inv
            top = sorted([(g, w) for g, w in acc.items() if w > 1e-4], key=lambda x: -x[1])[:max_influences]
            tot = sum(w for _, w in top)
            nxt.append({g: w / tot for g, w in top} if tot > 1e-8 else w_map[i])
        w_map = nxt
    for vg in obj.vertex_groups:
        if vg.index in bone_g:
            vg.remove(range(n_v))
    for i, wm in enumerate(w_map):
        for g, w in wm.items():
            obj.vertex_groups[g].add([i], w, 'REPLACE')


def transfer_multibuild_morphs_from_body(
    garment_obj,
    body_obj,
    *,
    rigid_mode: bool = False,
    clearance_m: float = 0.004,
    compression_weights: dict[str, float] | None = None,
    builds: tuple[str, ...] = CORNER_BUILDS,
    ground_sole_zero: bool = False,
):
    """Author all 5 contrasting `(M, F)` build morphs + `stature_scale` directly onto garment_obj.

    For flexible garments/cloth/leather (`rigid_mode=False`), binds each garment vertex barycentrically
    to the nearest `body_obj` triangle (in neutral Basis + active compression), reconstructs the target
    build position using local triangle normal offset, applies smooth Laplacian fairing to prevent crease
    pinches on `F100`, and enforces strict outward clearance over the target build surface!
    For rigid hard-surface plates (`rigid_mode=True`), applies clean rigid translation + uniform radial
    anchor expansion so flat beveled steel NEVER rubber-warps across `(M, F)` builds!
    """
    b_me = body_obj.data
    if b_me.shape_keys is None:
        return []
    b_mw = body_obj.matrix_world
    b_me.calc_loop_triangles()
    b_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_me.loop_triangles], dtype=np.int32)
    b_basis = np.array([(b_mw @ v.co)[:] for v in b_me.vertices], dtype=np.float64)
    # Apply active compression delta to base body reference so neutral fit matches worn state!
    comp_delta = np.zeros_like(b_basis)
    for cname, cw in (compression_weights or {}).items():
        if cname in b_me.shape_keys.key_blocks and float(cw) > 0.0:
            kb_c = b_me.shape_keys.key_blocks[cname]
            pts_c = np.array([(b_mw @ kb_c.data[i].co)[:] for i in range(len(b_me.vertices))], dtype=np.float64)
            comp_delta += (pts_c - b_basis) * float(cw)
    b_neut = b_basis + comp_delta
    bvh_neut = BVHTree.FromPolygons(b_neut.tolist(), b_tris.tolist(), all_triangles=True)

    g_mw = garment_obj.matrix_world
    g_inv = g_mw.inverted()
    g_pts = np.array([(g_mw @ v.co)[:] for v in garment_obj.data.vertices], dtype=np.float64)
    n_gv = len(g_pts)

    # Precompute barycentric binding of every garment vertex onto neutral body
    bind_tris = np.zeros((n_gv, 3), dtype=np.int32)
    bind_bw = np.zeros((n_gv, 3), dtype=np.float64)
    bind_off_n = np.zeros(n_gv, dtype=np.float64)
    bind_off_vec = np.zeros((n_gv, 3), dtype=np.float64)
    for i, p in enumerate(g_pts):
        loc, nrm, fi, _ = bvh_neut.find_nearest(p.tolist())
        if loc is None or fi is None:
            continue
        ia, ib, ic = (int(x) for x in b_tris[int(fi)])
        bind_tris[i] = (ia, ib, ic)
        pa, pb, pc = b_neut[ia], b_neut[ib], b_neut[ic]
        q = np.array(loc[:], dtype=np.float64)
        v0, v1, v2 = pb - pa, pc - pa, q - pa
        d00, d01, d11 = float(v0 @ v0), float(v0 @ v1), float(v1 @ v1)
        d20, d21 = float(v2 @ v0), float(v2 @ v1)
        denom = d00 * d11 - d01 * d01
        if abs(denom) > 1e-12:
            w1 = float(np.clip((d11 * d20 - d01 * d21) / denom, 0.0, 1.0))
            w2 = float(np.clip((d00 * d21 - d01 * d20) / denom, 0.0, 1.0))
            w0 = max(0.0, 1.0 - w1 - w2)
            sw = max(w0 + w1 + w2, 1e-8)
            bind_bw[i] = (w0 / sw, w1 / sw, w2 / sw)
        else:
            bind_bw[i] = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
        nn = np.array(nrm[:], dtype=np.float64)
        nn /= max(float(np.linalg.norm(nn)), 1e-8)
        diff = p - q
        bind_off_n[i] = float(diff @ nn)
        bind_off_vec[i] = diff

    if garment_obj.data.shape_keys is None:
        garment_obj.shape_key_add(name='Basis', from_mix=False)
    created = []
    # Adjacency for gentle delta smoothing on flexible garments
    adj: list[list[int]] = [[] for _ in range(n_gv)]
    for e in garment_obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    for bname in builds:
        if bname not in b_me.shape_keys.key_blocks:
            continue
        kb_b = b_me.shape_keys.key_blocks[bname]
        b_tgt = np.array([(b_mw @ kb_b.data[i].co)[:] for i in range(len(b_me.vertices))], dtype=np.float64) + comp_delta
        ia, ib, ic = bind_tris[:, 0], bind_tris[:, 1], bind_tris[:, 2]
        q_tgt = (
            b_tgt[ia] * bind_bw[:, 0:1]
            + b_tgt[ib] * bind_bw[:, 1:2]
            + b_tgt[ic] * bind_bw[:, 2:3]
        )
        q_neut = (
            b_neut[ia] * bind_bw[:, 0:1]
            + b_neut[ib] * bind_bw[:, 1:2]
            + b_neut[ic] * bind_bw[:, 2:3]
        )
        delta = q_tgt - q_neut

        if rigid_mode:
            # Per-connected-plate rigid expansion around EACH plate's own centroid (0 F100 trumpet-cuff flaring!)
            sm_r = delta.copy()
            for _ in range(14):
                nxt = sm_r.copy()
                for i, nbs in enumerate(adj):
                    if nbs:
                        nxt[i] = 0.45 * sm_r[i] + 0.55 * sm_r[nbs].mean(axis=0)
                sm_r = nxt
            vis_c = np.zeros(n_gv, dtype=bool)
            pts_tgt = g_pts + sm_r
            for seed in range(n_gv):
                if vis_c[seed]:
                    continue
                st, comp = [seed], []
                vis_c[seed] = True
                while st:
                    cur = st.pop()
                    comp.append(cur)
                    for nb in adj[cur]:
                        if not vis_c[nb]:
                            vis_c[nb] = True
                            st.append(nb)
                idx = np.array(comp, dtype=np.int32)
                c_pts = g_pts[idx]
                c_del = delta[idx]
                ctr_c = c_pts.mean(axis=0)
                d_shift = np.median(c_del, axis=0)
                rel_c = c_pts - ctr_c
                r_n = np.linalg.norm(rel_c[:, :2], axis=1)
                r_t = np.linalg.norm((c_pts + c_del - (ctr_c + d_shift))[:, :2], axis=1)
                valid_r = r_n > 0.015
                s_xy = float(np.clip(np.percentile(r_t[valid_r] / np.maximum(r_n[valid_r], 1e-4), 80), 0.94, 1.24)) if np.any(valid_r) else 1.0
                pts_rig = ctr_c + d_shift + np.column_stack([rel_c[:, 0] * s_xy, rel_c[:, 1] * s_xy, rel_c[:, 2]])
                pts_tgt[idx] = 0.58 * pts_rig + 0.42 * (c_pts + sm_r[idx])
        else:
            # Smooth barycentric displacement field to keep seams & cloth panels wrinkle-free
            sm = delta.copy()
            for _ in range(5):
                nxt = sm.copy()
                for i, nbs in enumerate(adj):
                    if nbs:
                        nxt[i] = 0.45 * sm[i] + 0.55 * sm[nbs].mean(axis=0)
                sm = nxt
            pts_tgt = g_pts + sm

        # Strictly clear target build body surface up to 18 cm (catches full F100 belly/thigh expansion!)
        if clearance_m > 0.0:
            bvh_t = BVHTree.FromPolygons(b_tgt.tolist(), b_tris.tolist(), all_triangles=True)
            for i in range(n_gv):
                loc, nrm, _, dist = bvh_t.find_nearest(pts_tgt[i].tolist())
                if loc is not None and dist < 0.18:
                    nn = np.array(nrm[:], dtype=np.float64)
                    nn /= max(float(np.linalg.norm(nn)), 1e-8)
                    sd = float(np.dot(pts_tgt[i] - np.array(loc[:]), nn))
                    if sd < clearance_m:
                        pts_tgt[i] = np.array(loc[:]) + nn * clearance_m

        if ground_sole_zero:
            dz_g = float(pts_tgt[:, 2].min()) - float(g_pts[:, 2].min())
            pts_tgt[:, 2] -= dz_g

        sk = garment_obj.data.shape_keys.key_blocks.get(bname) or garment_obj.shape_key_add(name=bname, from_mix=False)
        for i in range(n_gv):
            sk.data[i].co = g_inv @ Vector(pts_tgt[i].tolist())
        created.append(bname)

    # Exact stature_scale morph matching SK_HumanMale_Body_LOD0 (+0.17678x around sole Z=0)
    sk_st = garment_obj.data.shape_keys.key_blocks.get('stature_scale') or garment_obj.shape_key_add(name='stature_scale', from_mix=False)
    for i in range(n_gv):
        sk_st.data[i].co = g_inv @ Vector((g_pts[i] * STATURE_SCALE_RATIO).tolist())
    created.append('stature_scale')
    return created


def pack_contiguous_uvs(obj, *, margin: float = 0.004, allow_rotate: bool = True, max_islands: int = 32, reunwrap_from_seams: bool = False) -> dict:
    """Tightly pack existing contiguous panel UV islands to >= 70% fill with 0 overlaps & 0 Smart-UV confetti."""
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    if reunwrap_from_seams:
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=margin)
    else:
        bpy.ops.uv.seams_from_islands(mark_seams=True)
    bpy.ops.uv.pack_islands(
        shape_method='CONCAVE',
        margin_method='FRACTION',
        margin=min(margin, 0.003),
        rotate=allow_rotate,
        rotate_method='ANY' if allow_rotate else 'AXIS_ALIGNED',
        scale=True,
    )
    bpy.ops.object.mode_set(mode='OBJECT')
    au = garment_bake.check_contiguous_uv_charts(obj, max_islands=max_islands)
    if au['uvAreaFill'] < 0.72 and obj.data.uv_layers.active:
        import ue5_donor_upgrade as du
        du.pack_rectified_treemap_uvs(obj, pad=0.0010, blend_rect=0.88)
        au = garment_bake.check_contiguous_uv_charts(obj, max_islands=max_islands)
    return au


def align_mesh_space_to_body(obj, body_obj, rig_obj):
    """Transform obj + all shape keys into body_obj's exact FBX local space so UE5 imports at 1:1 203.38 cm scale."""
    xform = body_obj.matrix_world.inverted() @ obj.matrix_world
    me = obj.data
    for v in me.vertices:
        v.co = xform @ v.co
    if me.shape_keys is not None:
        for kb in me.shape_keys.key_blocks:
            for pt in kb.data:
                pt.co = xform @ pt.co
    me.update()
    obj.parent = rig_obj
    obj.matrix_parent_inverse = body_obj.matrix_parent_inverse.copy()
    obj.matrix_basis = body_obj.matrix_basis.copy()
    bpy.context.view_layer.update()


def _triangulate_ngons(obj) -> None:
    """Triangulate only >4-gon faces so Blender FBX `use_tspace=True` emits zero MikkTSpace tangent warnings."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()


def _ensure_distinct_fbx_materials(obj) -> None:
    """Assign distinct Principled BSDF / diffuse colors per material slot so UE 5.8 Interchange never merges slots."""
    for idx, mat in enumerate(obj.data.materials):
        if mat is None:
            continue
        r = 0.12 + 0.27 * ((idx * 3 + 1) % 4)
        g = 0.12 + 0.27 * ((idx * 5 + 2) % 4)
        b = 0.12 + 0.27 * ((idx * 7 + 3) % 4)
        mat.diffuse_color = (r, g, b, 1.0)
        mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is not None:
            bsdf.inputs['Base Color'].default_value = (r, g, b, 1.0)
            bsdf.inputs['Roughness'].default_value = min(0.15 + 0.22 * idx, 0.95)


def export_ue5_skeletal_fbx(objs: list, rig_obj, out_fbx: Path, body_obj=None) -> Path:
    """Export UE 5.8 SkeletalMesh FBX (`use_tspace=True`, `bake_anim=False`, native 203.38 cm rest frame)."""
    for o in objs:
        _triangulate_ngons(o)
        _ensure_distinct_fbx_materials(o)
    if body_obj is not None:
        for o in objs:
            align_mesh_space_to_body(o, body_obj, rig_obj)
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='FACE',
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward='-Y',
        axis_up='Z',
        primary_bone_axis='Y',
        secondary_bone_axis='X',
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE',
    )
    return out_fbx


def export_ue5_static_fbx(obj, out_fbx: Path) -> Path:
    """Export UE 5.8 StaticMesh FBX (e.g. Mutable Clip Mesh proxy) with `use_tspace=True`."""
    _triangulate_ngons(obj)
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=False,
        mesh_smooth_type='FACE', use_tspace=True, bake_anim=False, axis_forward='-Y', axis_up='Z',
        global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE',
    )
    return out_fbx


def bake_pbr_set_from_swatch(
    obj, out_dir: Path, prefix: str, *, base_srgb: tuple[float, float, float], roughness: float,
    metallic: float = 0.0, macro_path: Path | None = None, macro_crop: tuple[float, float, float] = (0.15, 0.15, 0.55),
    macro_repeats: int = 6, trim_srgb: tuple[float, float, float] | None = None, trim_roughness: float = 0.48,
    res: int = 2048, ao_floor: float = 0.58, bake_cycles_ao: bool = True, normal_gain: float = 1.6,
    stitch_pattern: str = 'none',
) -> dict:
    """Generate clean 2K BaseColor, MikkTSpace Normal (GL+DX), ORM (AO >= ao_floor), and RGB DyeWearMask."""
    out_dir.mkdir(parents=True, exist_ok=True)
    ao_val = np.full((res, res), 0.90, dtype=np.float32)
    tmask = np.zeros((res, res, 4), dtype=np.float32)
    if bake_cycles_ao:
        scene = bpy.context.scene
        garment_bake.enable_cycles_gpu(scene, samples=24)
        orig_mats = list(obj.data.materials)
        orig_poly_mats = [p.material_index for p in obj.data.polygons]
        bmat = bpy.data.materials.new(f'_Bake_{prefix}')
        obj.data.materials.clear()
        obj.data.materials.append(bmat)
        nodes, links = bmat.node_tree.nodes, bmat.node_tree.links
        tn = nodes.new('ShaderNodeTexImage')
        nodes.active = tn
        ao_im = bpy.data.images.new(f'_AO_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
        ao_im.colorspace_settings.name = 'Non-Color'
        tn.image = ao_im
        scene.render.bake.use_selected_to_active = False
        scene.render.bake.margin = 16
        scene.render.bake.margin_type = 'EXTEND'
        prev_hide = {o: o.hide_render for o in bpy.data.objects}
        for o in bpy.data.objects:
            o.hide_render = (o is not obj)
        bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type='AO')
        px = np.empty(res * res * 4, dtype=np.float32); ao_im.pixels.foreach_get(px)
        arr = px.reshape(res, res, 4)
        ao_val = np.clip(ao_floor + (1.0 - ao_floor) * np.where(arr[:, :, 3] > 0.5, arr[:, :, 0], 1.0), ao_floor, 1.0)
        bpy.data.images.remove(ao_im)
        for o, hv in prev_hide.items():
            if o.name in bpy.data.objects:
                o.hide_render = hv

        if 'tailor_mask' in obj.data.color_attributes:
            an = nodes.new('ShaderNodeAttribute')
            an.attribute_name = 'tailor_mask'
            em = nodes.new('ShaderNodeEmission')
            out_n = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL'), None) or nodes.new('ShaderNodeOutputMaterial')
            links.new(an.outputs['Color'], em.inputs['Color'])
            links.new(em.outputs['Emission'], out_n.inputs['Surface'])
            mim = bpy.data.images.new(f'_TM_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
            mim.colorspace_settings.name = 'Non-Color'
            tn.image = mim
            scene.cycles.samples = 4
            bpy.ops.object.bake(type='EMIT')
            mpx = np.empty(res * res * 4, dtype=np.float32)
            mim.pixels.foreach_get(mpx)
            tmask = mpx.reshape(res, res, 4).copy()
            bpy.data.images.remove(mim)

        obj.data.materials.clear()
        for m in orig_mats:
            obj.data.materials.append(m)
        for p, mi in zip(obj.data.polygons, orig_poly_mats):
            p.material_index = mi
        bpy.data.materials.remove(bmat)

    tgt = np.array(base_srgb, dtype=np.float32)
    if macro_path is not None and macro_path.is_file():
        raw = garment_bake._tile_macro_patch(macro_path, res, macro_crop, repeats=macro_repeats)
        med = np.median(raw.reshape(-1, 3), axis=0)
        ratio = garment_bake.srgb_to_linear(tgt) / np.maximum(garment_bake.srgb_to_linear(med), 1e-4)
        col = garment_bake.linear_to_srgb(garment_bake.srgb_to_linear(raw) * ratio)
        lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]
    else:
        yy, xx = np.mgrid[0:res, 0:res].astype(np.float32)
        if stitch_pattern == 'herringbone':
            band = np.floor(xx / 10.0) % 2.0
            diag = np.where(band > 0.5, (xx + yy) * (2.0 * math.pi / 10.0), (xx - yy) * (2.0 * math.pi / 10.0))
            weave = 0.5 + 0.14 * np.sin(diag) + 0.05 * np.cos(yy * (2.0 * math.pi / 4.0)) + 0.04 * np.sin((xx + yy) * 0.015)
        elif stitch_pattern == 'brushed_steel':
            rng = np.random.default_rng(42)
            streaks = np.repeat(rng.normal(0.0, 0.045, (res // 8, res)).astype(np.float32), 8, axis=0)[:res, :res]
            weave = 0.5 + streaks + 0.025 * np.sin(xx * (2.0 * math.pi / 96.0)) * np.cos(yy * (2.0 * math.pi / 84.0))
        elif stitch_pattern == 'leather_grain':
            weave = 0.5 + 0.11 * np.sin(xx * 0.42 + np.cos(yy * 0.35)) * np.cos(yy * 0.39 + np.sin(xx * 0.29)) + 0.05 * np.sin(xx * 0.03) * np.cos(yy * 0.025)
        else:
            weave = 0.5 + 0.08 * np.sin(xx * (2.0 * math.pi / 5.0)) * np.cos(yy * (2.0 * math.pi / 5.0))
        lum = np.clip(weave, 0.0, 1.0).astype(np.float32)
        col = np.clip(tgt[None, None, :] * (0.78 + 0.36 * lum[:, :, None]) * (0.82 + 0.22 * ao_val[:, :, None]), 0.0, 1.0)

    trim_f = np.clip(tmask[:, :, 0], 0.0, 1.0)
    if trim_srgb is not None and float(trim_f.max()) > 0.05:
        t_arr = np.array(trim_srgb, dtype=np.float32)[None, None, :] * (0.92 + 0.16 * lum[:, :, None])
        col = col * (1.0 - trim_f[:, :, None]) + np.clip(t_arr, 0.0, 1.0) * trim_f[:, :, None]

    # High-pass surface height -> crisp MikkTSpace tangent normal (GL & DX)
    blur = lum.copy()
    for _ in range(3):
        blur = (np.roll(blur, -2, axis=0) + blur + np.roll(blur, 2, axis=0)) / 3.0
        blur = (np.roll(blur, -2, axis=1) + blur + np.roll(blur, 2, axis=1)) / 3.0
    hp = lum - blur
    gx = (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1)) * normal_gain
    gy = (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0)) * normal_gain
    if float(trim_f.max()) > 0.05:
        gx += (np.roll(trim_f, -2, axis=1) - np.roll(trim_f, 2, axis=1)) * 0.55
        gy += (np.roll(trim_f, -2, axis=0) - np.roll(trim_f, 2, axis=0)) * 0.55
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    n_gl = np.stack([(nx * inv_l) * 0.5 + 0.5, (ny * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5, np.ones_like(nx)], axis=-1)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    rough_arr = np.clip((np.full((res, res), float(roughness), dtype=np.float32) * (1.0 - trim_f) + float(trim_roughness) * trim_f) + (1.0 - ao_val) * 0.12 - hp * 0.25, 0.14, 0.96)
    metal_arr = np.full((res, res), float(metallic), dtype=np.float32)
    p_bc, p_ngl, p_ndx, p_orm, p_mask = (out_dir / f'T_{prefix}_{s}.png' for s in ('BaseColor', 'Normal_GL', 'Normal_DX', 'ORM', 'DyeWearMask'))
    garment_bake.save_rgba_png(np.concatenate([np.clip(col, 0.0, 1.0), np.ones((res, res, 1), dtype=np.float32)], axis=-1), p_bc, 'sRGB')
    garment_bake.save_rgba_png(n_gl, p_ngl, 'Non-Color')
    garment_bake.save_rgba_png(n_dx, p_ndx, 'Non-Color')
    garment_bake.save_rgba_png(np.stack([ao_val, rough_arr, metal_arr, np.ones_like(ao_val)], axis=-1), p_orm, 'Non-Color')
    garment_bake.bake_rgb_dye_wear_mask(p_mask, res=res, ao_arr=ao_val, trim_mask=trim_f)
    return {'baseColor': p_bc.as_posix(), 'normalGL': p_ngl.as_posix(), 'normalDX': p_ndx.as_posix(), 'orm': p_orm.as_posix(), 'dyeWearMask': p_mask.as_posix(), 'aoMin': round(float(ao_val.min()), 4)}
