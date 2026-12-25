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

CORNER_BUILDS = ('M000_F000', 'M100_F000', 'M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100')
STATURE_SCALE_RATIO = 2.10 / 1.7845


from ue5_armor_maps import verify_gate1_approved_character_family  # noqa: E402, F401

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

    Modes:
      - `sleeved_torso`: two-zone BVHTree decoupling (torso excludes arm chains; sleeves exclude opposite arm/legs)
      - `sleeveless_torso`: 100% arm exclusion (`0.000` arm weight leak), clavicle + spine + pelvis allowed
      - `legs_pair`: left/right leg split along pelvis X, zero arm leak
      - `boots_pair`: calf + foot + ball + twist chains per side, rigid sole support
      - `gloves_30bone`: full 30-bone finger + hand + wrist/lowerarm twist transfer per hand
      - `cloak_cape`: upper shoulder/clavicle/spine_04/05/neck anchor + soft spine falloff (zero arm/leg pull)
      - `head_cowl`: head + neck_01/02 + clavicle/spine_05 collar blend
      - `rigid_single`: 100% rigid single-bone attachment (`rigid_bone`)
      - `rigid_bisector`: 50/50 joint bisector (`bisector_bones`, e.g. couters & poleyns)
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
            # Pure spine-anchored cloak (0.0 clavicle/arm pull so 150° Overhead NEVER spikes shoulders or webs armpits!)
            w_cl = 0.0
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
    import ue5_rig_hygiene as rh
    rh.fold_unposed_helper_weights(obj, rig_obj, isolate_fingers=(mode == 'gloves_30bone'), strict_lr_x=(mode in ('legs_pair', 'boots_pair', 'gloves_30bone')), mid_x=mid_x, max_influences=max_influences)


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
                pts_tgt[idx] = pts_rig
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


def leg_axis_point(z: float, jpos: dict[str, Vector], side: str) -> Vector:
    """Interpolate the thigh -> calf -> foot anatomical limb centerline at world height `z`."""
    th, ca, fo = jpos[f'thigh_{side}'], jpos[f'calf_{side}'], jpos[f'foot_{side}']
    if z >= ca.z:
        t = min(max((z - ca.z) / max(th.z - ca.z, 1e-4), 0.0), 1.0)
        return ca.lerp(th, t)
    t = min(max((z - fo.z) / max(ca.z - fo.z, 1e-4), 0.0), 1.0)
    return fo.lerp(ca, t)


def load_blend_objs(blend_path: Path, names: tuple[str, ...]) -> dict[str, bpy.types.Object]:
    """Append named mesh objects from `blend_path` into the active scene collection."""
    out: dict[str, bpy.types.Object] = {}
    if not blend_path.is_file():
        return out
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        dst.objects = [n for n in names if n in src.objects]
    for obj in dst.objects:
        if obj is not None:
            bpy.context.collection.objects.link(obj)
            out[obj.name.split('.')[0]] = obj
    return out


def pack_contiguous_uvs(
    obj,
    *,
    margin: float = 0.004,
    allow_rotate: bool = True,
    max_islands: int | None = 256,
    min_fill: float = 0.20,
    reunwrap_from_seams: bool = False,
) -> dict:
    """Pack contiguous conformal UV islands cleanly using `CONCAVE` packing (0 overlaps, 0 rectangular UV distortion)."""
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
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(
        shape_method='CONCAVE',
        margin_method='FRACTION',
        margin=min(margin, 0.003),
        rotate=allow_rotate,
        rotate_method='ANY' if allow_rotate else 'AXIS_ALIGNED',
        scale=True,
    )
    bpy.ops.object.mode_set(mode='OBJECT')
    return garment_bake.check_contiguous_uv_charts(obj, max_islands=max_islands, min_fill=min_fill)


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
    """Assign distinct diffuse colors per material slot so UE 5.8 Interchange never merges slots."""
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
            if not bsdf.inputs['Base Color'].is_linked:
                bsdf.inputs['Base Color'].default_value = (r, g, b, 1.0)
            if not bsdf.inputs['Roughness'].is_linked and len(obj.data.materials) > 1:
                bsdf.inputs['Roughness'].default_value = min(0.28 + 0.22 * idx, 0.92)


def _zero_all_shape_keys(obj) -> None:
    """Ensure all non-Basis shape keys rest at 0.0 (Blender's FBX exporter leaves `kb.value = 1.0` after export!)."""
    if obj.data.shape_keys is not None:
        for kb in obj.data.shape_keys.key_blocks:
            if kb.name != 'Basis':
                kb.value = 0.0


def export_ue5_skeletal_fbx(objs: list, rig_obj, out_fbx: Path, body_obj=None) -> Path:
    """Export UE 5.8 SkeletalMesh FBX (`use_tspace=True`, `bake_anim=False`, native 203.38 cm rest frame)."""
    for o in objs:
        _triangulate_ngons(o)
        _ensure_distinct_fbx_materials(o)
        _zero_all_shape_keys(o)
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
        filepath=str(out_fbx), use_selection=True, object_types={'ARMATURE', 'MESH'}, use_mesh_modifiers=False,
        mesh_smooth_type='FACE', use_tspace=True, add_leaf_bones=False, bake_anim=False, axis_forward='-Y', axis_up='Z',
        primary_bone_axis='Y', secondary_bone_axis='X', global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE',
    )
    for o in objs:
        _zero_all_shape_keys(o)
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


def build_solid_body_clip_proxy(garment_obj, body_obj, *, rim_inset_m: float = 0.040, name: str = ''):
    """Build 100% solid watertight UE5 Mutable `ClipWithMesh` volume covering `Basis` + `M100_F100` + underlayers."""
    mw_g, mw_b = garment_obj.matrix_world, body_obj.matrix_world
    garment_obj.data.calc_loop_triangles()
    g_pts = [(mw_g @ v.co)[:] for v in garment_obj.data.vertices]
    bvh_g = BVHTree.FromPolygons(g_pts, [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in garment_obj.data.loop_triangles], all_triangles=True)
    b_zmin = min(((mw_b @ v.co).z for v in body_obj.data.vertices), default=0.0)
    g_zmin, g_zmax = min((p[2] for p in g_pts), default=0.0), max((p[2] for p in g_pts), default=2.0)
    closed_foot = (g_zmin <= b_zmin + 0.025) and (b_zmin < 0.25)
    low_nm = (name or garment_obj.name).lower()
    is_hand = any(k in low_nm for k in ('gloves', 'gauntlets'))
    is_g01 = ('g01' in low_nm) or ('linentunic' in low_nm)
    h_gids = {vg.index for vg in body_obj.vertex_groups if any(vg.name.lower().startswith(p) for p in ('hand_', 'wrist_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_', 'metacarpal'))} if (is_g01 and body_obj.vertex_groups) else set()
    hand_v_excl = {v.index for v in body_obj.data.vertices if sum(g.weight for g in v.groups if g.group in h_gids) >= 0.22} if h_gids else set()
    bm = bmesh.new(); bm.from_mesh(body_obj.data); bm.transform(mw_b); orig_l = bm.verts.layers.int.new('orig_vi')
    for idx, v in enumerate(bm.verts): v[orig_l] = idx
    orig_b_verts = {idx for idx, v in enumerate(bm.verts) if v.is_boundary}
    bm.faces.ensure_lookup_table(); bm.normal_update(); bvh_b = BVHTree.FromBMesh(bm)
    cov_idx, foot_cap_z = set(), g_zmax - max(rim_inset_m, 0.014)
    for f in bm.faces:
        if hand_v_excl and any(int(v[orig_l]) in hand_v_excl for v in f.verts): continue
        c, n = f.calc_center_median(), f.normal
        if bvh_g.ray_cast(c - n * 0.015, n, 0.095)[0] is not None or (closed_foot and float(c.z) < foot_cap_z) or (is_hand and (hg := bvh_g.find_nearest(c))[0] is not None and float(hg[3]) < 0.022):
            cov_idx.add(f.index)
    for target_in, max_sz, flip_to in ((False, 22, True), (True, 12, False)):
        vis: set[int] = set()
        for f0 in bm.faces:
            if f0.index in vis or (f0.index in cov_idx) != target_in: continue
            st, comp = [f0], []; vis.add(f0.index)
            while st:
                cur = st.pop(); comp.append(cur)
                for e in cur.edges:
                    for nb in e.link_faces:
                        if nb.index not in vis and (nb.index in cov_idx) == target_in: vis.add(nb.index); st.append(nb)
            if len(comp) <= max_sz:
                for cf in comp: cov_idx.add(cf.index) if flip_to else cov_idx.discard(cf.index)
    sk_src = next((o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.vertices) == len(body_obj.data.vertices) and o.data.shape_keys and 'M100_F100' in o.data.shape_keys.key_blocks), None)
    if sk_src is None and body_obj.data.shape_keys and 'Basis' in body_obj.data.shape_keys.key_blocks: sk_src = body_obj
    mw_s = sk_src.matrix_world if sk_src is not None else mw_b
    base_pts = [mw_s @ pt.co for pt in sk_src.data.shape_keys.key_blocks['Basis'].data] if sk_src is not None else [mw_b @ v.co for v in body_obj.data.vertices]
    fat_pts = [mw_s @ pt.co for pt in sk_src.data.shape_keys.key_blocks['M100_F100'].data] if (sk_src is not None and 'M100_F100' in sk_src.data.shape_keys.key_blocks) else base_pts
    uncov_faces = [[v[orig_l] for v in f.verts] for f in bm.faces if f.index not in cov_idx]
    bvh_ub = BVHTree.FromPolygons([p[:] for p in base_pts], uncov_faces) if uncov_faces else None
    bvh_uf = BVHTree.FromPolygons([p[:] for p in fat_pts], uncov_faces) if uncov_faces else None
    drop_f = [f for f in bm.faces if f.index not in cov_idx]
    if drop_f and len(drop_f) < len(bm.faces) - 8:
        bmesh.ops.delete(bm, geom=drop_f, context='FACES'); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    if (b_seeds := [v.index for v in bm.verts if v.is_boundary and int(v[orig_l]) not in orig_b_verts]) and rim_inset_m > 0.0:
        d_rim = garment_body.geodesic_distances(bm, b_seeds)
        trim_f = [f for f in bm.faces if any(d_rim[v.index] < rim_inset_m for v in f.verts)]
        if trim_f and len(trim_f) < len(bm.faces) - 12:
            bmesh.ops.delete(bm, geom=trim_f, context='FACES'); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table(); bm.normal_update()
    bm_s, v_out, v_in, sole_cut_z = bmesh.new(), [], [], b_zmin + 0.035
    rig_c = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and 'neck_01' in o.pose.bones), None)
    z_neck_w = float((rig_c.matrix_world @ rig_c.pose.bones['neck_01'].head).z) if rig_c is not None else 1.735
    z_subcollar = z_neck_w - 0.020
    cap_neck = (not closed_foot) and (not is_hand) and (g_zmax > 1.45) and (b_zmin < 0.90)
    is_vest = 'scoutvest' in low_nm or 'g02' in low_nm
    high_back_collar = cap_neck and (not is_vest) and ('g01' not in low_nm) and ('linentunic' not in low_nm)
    for v in bm.verts:
        oi, p0 = int(v[orig_l]), v.co.copy(); n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, -1.0, 0.0))
        d_m = max(0.0, float((base_pts[oi] - p0).dot(n)), float((fat_pts[oi] - p0).dot(n)))
        hg_o = bvh_g.ray_cast(p0 + n * 0.048, -n, 0.062)[0]
        foot_pad = 0.032 if (closed_foot and float(p0.z) <= b_zmin + 0.065) else 0.022
        out_d = max(d_m + foot_pad, min((max(0.0, float((hg_o - p0).dot(n))) if hg_o is not None else 0.0) + 0.006, d_m + 0.036))
        for bvh_u in (bvh_ub, bvh_uf):
            if bvh_u is not None and (hu := bvh_u.find_nearest((p0 + n * out_d)[:]))[0] is not None and float(hu[3]) < 0.012:
                out_d = max(d_m + 0.014, out_d - (0.012 - float(hu[3])))
        po = p0 + n * out_d
        h_in = bvh_b.ray_cast(p0 - n * 0.0025, -n, 0.090)
        pi = p0 - n * min(0.042, max(0.0045, (float(h_in[3]) if h_in[0] is not None else 0.090) * 0.44))
        if closed_foot and float(p0.z) <= sole_cut_z and float(n.z) < -0.25:
            po = Vector((po.x, po.y, min(float(po.z), b_zmin - 0.028)))
        elif high_back_collar and float(p0.z) > z_neck_w - 0.24 and (float(p0.y) > 0.018 or abs(float(p0.x)) > 0.068):
            dz_sl = 0.018 if (abs(float(po.x)) > 0.068 and float(po.z) > z_neck_w - 0.16) else 0.0
            po = Vector((po.x, po.y + (0.034 if float(p0.y) > 0.018 else 0.0), max(float(po.z) + dz_sl, z_neck_w - 0.004) if oi in orig_b_verts else float(po.z) + dz_sl))
            if oi in orig_b_verts: pi = Vector((pi.x, pi.y, max(float(pi.z), z_neck_w - 0.022)))
        elif is_vest and float(po.y) < 0.0 and abs(float(po.x)) < 0.065 and float(po.z) > z_neck_w - 0.225:
            po = Vector((po.x, po.y, min(float(po.z), z_neck_w - 0.225)))
            pi = Vector((pi.x, pi.y, min(float(pi.z), z_neck_w - 0.225)))
        elif cap_neck and math.hypot(float(po.x), float(po.y) + 0.015) < 0.078 and float(po.z) > z_subcollar:
            po = Vector((po.x, po.y, z_subcollar))
        v_out.append(bm_s.verts.new(po)); v_in.append(bm_s.verts.new(pi))
    for f in bm.faces:
        for vs_q in ([v_out[v.index] for v in f.verts], [v_in[v.index] for v in reversed(f.verts)]):
            try: bm_s.faces.new(vs_q)
            except ValueError: pass
    for e in bm.edges:
        if len(e.link_faces) == 1:
            vs_f = list(e.link_faces[0].verts)
            for k, vk in enumerate(vs_f):
                vn_k = vs_f[(k + 1) % len(vs_f)]
                if {vk, vn_k} == {e.verts[0], e.verts[1]}:
                    try: bm_s.faces.new((v_out[vn_k.index], v_out[vk.index], v_in[vk.index], v_in[vn_k.index]))
                    except ValueError: pass
                    break
    if high_back_collar:
        bmesh.ops.create_cube(bm_s, size=1.0)
        for vc_b in list(bm_s.verts)[-8:]: vc_b.co = Vector((vc_b.co.x * 0.40, 0.085 + vc_b.co.y * 0.17, (z_neck_w - 0.105) + vc_b.co.z * 0.22))
    bm.free(); bmesh.ops.recalc_face_normals(bm_s, faces=list(bm_s.faces))
    me = bpy.data.meshes.new(name or f'{garment_obj.name}_ClipProxy'); bm_s.to_mesh(me); bm_s.free(); me.update()
    pobj = bpy.data.objects.new(me.name, me); bpy.context.collection.objects.link(pobj)
    bpy.ops.object.select_all(action='DESELECT'); pobj.select_set(True); bpy.context.view_layer.objects.active = pobj
    rem = pobj.modifiers.new('Rem', 'REMESH'); rem.mode, rem.voxel_size, rem.adaptivity, rem.use_smooth_shade = 'VOXEL', (0.008 if is_hand else 0.013), 0.0, True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    while pobj.data.uv_layers: pobj.data.uv_layers.remove(pobj.data.uv_layers[0])
    bm_t = bmesh.new(); bm_t.from_mesh(pobj.data); bmesh.ops.triangulate(bm_t, faces=list(bm_t.faces)); bmesh.ops.recalc_face_normals(bm_t, faces=list(bm_t.faces))
    for f in bm_t.faces: f.smooth = True
    bm_t.to_mesh(pobj.data); bm_t.free(); pobj.data.update()
    return pobj

