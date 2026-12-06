"""Shared UE 5.8 rig-weight hygiene, morph regularization, and watertight hand/cuff/shin helpers.

Encoded learnings & invariants:
  - Preserve animated primary skeleton bones PLUS `*_twist_01_[lr]`, `*_twist_02_[lr]`, and
    `*_metacarpal_[lr]` (`ABP_Body_PostProcess` actively drives twist & metacarpal chains in UE 5.8).
  - Fold ONLY unposed RBF leaf corrective helper bones (`_pip_`, `_dip_`, `_mcp_`, `_bulge_`, `_side_`,
    `_slide_`, `_twistCor_`, `_bck_`, `_fwd_`, `_in_`, `_out_`, `ankle_`, `wrist_`, `knee_`, `elbow_`,
    `bicep_`, `tricep_`, `deltoid_`, `pec_`, `latissimus_`, `scap_`, `trapezius_`, `glute_`, `hip_`)
    onto their nearest animated ancestor bone so posed joints never leave vertices anchored at bind pose.
  - Eliminate cross-finger (`crossFinger == 0`) and cross-left/right (`cross_lr == 0`) weight bleed on
    articulated 30-bone gloves and gauntlets so `FistClench30` and `WeaponGrip30` curl cleanly without spikes.
  - Build solid enclosed mitten+cuff `ClipWithMesh` volumes for 30-bone hand gear so 100% of enclosed finger
    and thumb-web `body_skin` triangles are clipped cleanly without thin-tube voxel gaps.
  - All spatial thresholds derive from skeleton joint positions (`jpos`) — never hardcoded world-Z literals.
"""
from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ANIMATED_CORE_BONES = {
    'pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head',
    *(f'{st}_{s}' for st in (
        'clavicle', 'upperarm', 'upperarm_twist_01', 'upperarm_twist_02',
        'lowerarm', 'lowerarm_twist_01', 'lowerarm_twist_02', 'hand',
        'index_metacarpal', 'middle_metacarpal', 'ring_metacarpal', 'pinky_metacarpal',
        'thigh', 'thigh_twist_01', 'thigh_twist_02', 'calf', 'calf_twist_01', 'calf_twist_02', 'foot', 'ball',
    ) for s in ('l', 'r')),
    *(f'{fn}_{sg}_{s}' for fn in ('thumb', 'index', 'middle', 'ring', 'pinky') for sg in ('01', '02', '03') for s in ('l', 'r')),
}
FINGER_FAMILIES = ('thumb', 'index', 'middle', 'ring', 'pinky')


def is_unposed_leaf_helper(bone_name: str) -> bool:
    """Return True for any bone outside `ANIMATED_CORE_BONES` (all `*correctiveRoot*`, `*_pec_*`, `*_scap_*`, etc.)."""
    return bone_name.lower() not in ANIMATED_CORE_BONES


def _resolve_animated_ancestor(bone, rig_bones) -> str:
    cur = bone
    while cur is not None and is_unposed_leaf_helper(cur.name):
        cur = cur.parent
    if cur is not None:
        return cur.name
    nl = bone.name.lower()
    side = '_l' if nl.endswith('_l') else ('_r' if nl.endswith('_r') else '')
    if side and f'hand{side}' in rig_bones and any(k in nl for k in ('wrist', *FINGER_FAMILIES)):
        return f'hand{side}'
    return 'spine_03' if 'spine_03' in rig_bones else bone.name


def _finger_family(bone_name: str) -> str | None:
    nl = bone_name.lower()
    for fam in FINGER_FAMILIES:
        if nl.startswith(f'{fam}_'):
            return fam
    return None


def fold_unposed_helper_weights(
    obj,
    rig_obj,
    *,
    isolate_fingers: bool = False,
    strict_lr_x: bool = False,
    mid_x: float = 0.0,
    max_influences: int = 8,
) -> dict:
    """Fold unposed RBF leaf helpers onto animated parents and strip cross-finger / cross-LR bleed."""
    bpy.context.view_layer.update()
    rig_bones = rig_obj.data.bones
    bone_names_set = {b.name for b in rig_bones}
    remap: dict[str, str] = {
        b.name: (_resolve_animated_ancestor(b, rig_bones) if is_unposed_leaf_helper(b.name) else b.name)
        for b in rig_bones
    }
    vg_by_idx = {vg.index: vg.name for vg in obj.vertex_groups}
    mw = obj.matrix_world
    folded_verts = 0
    isolated_verts = 0
    rows: list[dict[str, float]] = []
    saved_non_rig: dict[str, list[tuple[int, float]]] = {}

    for vi, v in enumerate(obj.data.vertices):
        wx = float((mw @ v.co).x)
        acc: dict[str, float] = {}
        had_leaf = False
        for g in v.groups:
            nm = vg_by_idx.get(g.group)
            if nm is None or g.weight <= 1e-6:
                continue
            if nm not in bone_names_set:
                saved_non_rig.setdefault(nm, []).append((vi, float(g.weight)))
                continue
            tgt = remap.get(nm, nm)
            if tgt != nm:
                had_leaf = True
            if strict_lr_x:
                tl = tgt.lower()
                if wx > mid_x + 0.018 and tl.endswith('_r'):
                    tgt = tgt[:-2] + '_l' if (tgt[:-2] + '_l') in bone_names_set else tgt
                elif wx < mid_x - 0.018 and tl.endswith('_l'):
                    tgt = tgt[:-2] + '_r' if (tgt[:-2] + '_r') in bone_names_set else tgt
            acc[tgt] = acc.get(tgt, 0.0) + float(g.weight)
        if had_leaf:
            folded_verts += 1

        if isolate_fingers and acc:
            fam_totals: dict[str, float] = {}
            for bn, wv in acc.items():
                fam = _finger_family(bn)
                if fam is not None:
                    fam_totals[fam] = fam_totals.get(fam, 0.0) + wv
            if len(fam_totals) > 1:
                dom_fam = max(fam_totals.items(), key=lambda kv: kv[1])[0]
                acc = {bn: wv for bn, wv in acc.items() if (_finger_family(bn) in (None, dom_fam))}
                isolated_verts += 1

        top = sorted(((bn, wv) for bn, wv in acc.items() if wv > 1e-5), key=lambda kv: -kv[1])[:max_influences]
        tot = sum(wv for _, wv in top)
        if tot > 1e-8:
            rows.append({bn: wv / tot for bn, wv in top})
        else:
            fb = ('hand_l' if wx >= mid_x else 'hand_r') if isolate_fingers else 'spine_03'
            rows.append({fb: 1.0})

    obj.vertex_groups.clear()
    vg_cache: dict[str, bpy.types.VertexGroup] = {}
    for vi, wm in enumerate(rows):
        for bn, wv in wm.items():
            vg = vg_cache.get(bn)
            if vg is None:
                vg = obj.vertex_groups.new(name=bn)
                vg_cache[bn] = vg
            vg.add([vi], float(wv), 'REPLACE')
    for zname, pairs in saved_non_rig.items():
        zvg = obj.vertex_groups.new(name=zname)
        for vi, wv in pairs:
            zvg.add([vi], float(wv), 'REPLACE')
    return {'foldedLeafVerts': folded_verts, 'isolatedFingerVerts': isolated_verts}


def regularize_morph_deltas(
    obj,
    *,
    iters: int = 16,
    strain_threshold: float = 1.40,
    skip_keys: tuple[str, ...] = ('Basis', 'stature_scale', 'tucked_under_bracers', 'tucked_in_boots', 'over_plate'),
) -> None:
    """Smooth localized high-strain morph-target edge spikes (`ratio > strain_threshold`) without shrinking convex shells."""
    if obj.data.shape_keys is None or 'Basis' not in obj.data.shape_keys.key_blocks:
        return
    n_v = len(obj.data.vertices)
    if n_v == 0:
        return
    adj: list[list[int]] = [[] for _ in range(n_v)]
    edges = [(e.vertices[0], e.vertices[1]) for e in obj.data.edges]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    basis_kb = obj.data.shape_keys.key_blocks['Basis']
    base_pts = np.array([pt.co[:] for pt in basis_kb.data], dtype=np.float64)
    ea = np.array([a for a, _ in edges], dtype=np.int32)
    eb = np.array([b for _, b in edges], dtype=np.int32)
    l0 = np.maximum(np.linalg.norm(base_pts[ea] - base_pts[eb], axis=1), 1e-5)

    for kb in obj.data.shape_keys.key_blocks:
        if kb.name in skip_keys:
            continue
        tgt_pts = np.array([pt.co[:] for pt in kb.data], dtype=np.float64)
        delta = tgt_pts - base_pts
        modified = False
        for _ in range(iters):
            cur_pts = base_pts + delta
            l1 = np.linalg.norm(cur_pts[ea] - cur_pts[eb], axis=1)
            ratio = np.maximum(l1 / l0, l0 / np.maximum(l1, 1e-5))
            hot_e = np.flatnonzero(ratio > strain_threshold)
            if len(hot_e) == 0:
                break
            modified = True
            hot_v: set[int] = set(ea[hot_e].tolist()) | set(eb[hot_e].tolist())
            for hv in list(hot_v):
                hot_v.update(adj[hv])
            blend = 0.45
            nxt = delta.copy()
            for vi in hot_v:
                nbs = adj[vi]
                if nbs:
                    nxt[vi] = (1.0 - blend) * delta[vi] + blend * delta[nbs].mean(axis=0)
            delta = nxt
        if modified:
            out_pts = base_pts + delta
            for i in range(n_v):
                kb.data[i].co = Vector(out_pts[i].tolist())


def build_enclosed_hand_clip_proxy(
    glove_obj,
    body_obj,
    jpos: dict[str, Vector],
    *,
    wrist_inset_m: float = 0.022,
    name: str = '',
):
    """Build a 100% solid watertight mitten+bracer clip volume enclosing ALL hand & finger skin triangles."""
    bpy.context.view_layer.update()
    mw_g, mw_b = glove_obj.matrix_world, body_obj.matrix_world
    g_pts = np.array([(mw_g @ v.co)[:] for v in glove_obj.data.vertices], dtype=np.float64)
    sp_x = float(jpos['pelvis'].x)

    # Determine proximal forearm cuff cut `u_min` per side so clip volume stops safely inside the bracer/cuff rim
    u_min_side: dict[str, float] = {}
    for side in ('l', 'r'):
        la, ha = np.array(jpos[f'lowerarm_{side}'][:]), np.array(jpos[f'hand_{side}'][:])
        ax = ha - la
        sl = max(float(np.linalg.norm(ax)), 1e-4)
        mask_s = (g_pts[:, 0] >= sp_x) if side == 'l' else (g_pts[:, 0] < sp_x)
        if np.any(mask_s):
            ug = ((g_pts[mask_s] - la) @ ax) / (sl * sl)
            u_min_side[side] = float(np.percentile(ug, 2)) + (wrist_inset_m / sl)
        else:
            u_min_side[side] = 0.65

    hand_prefixes = ('hand_', 'wrist_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_')
    hand_gids = {
        vg.index for vg in body_obj.vertex_groups
        if vg.name.lower().startswith(hand_prefixes) or 'metacarpal' in vg.name.lower()
    }
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bm.transform(mw_b)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    keep_v: set[int] = set()
    for vi, bv in enumerate(bm.verts):
        src_v = body_obj.data.vertices[vi]
        if sum(g.weight for g in src_v.groups if g.group in hand_gids) >= 0.04:
            keep_v.add(vi)
            continue
        side = 'l' if bv.co.x >= sp_x else 'r'
        la = jpos[f'lowerarm_{side}']
        ha = jpos[f'hand_{side}']
        ax = ha - la
        sl2 = max(float(ax.length_squared), 1e-6)
        u = float((bv.co - la).dot(ax) / sl2)
        if u >= u_min_side[side] and (bv.co - (la + ax * min(max(u, 0.0), 1.2))).length < 0.095:
            keep_v.add(vi)

    drop_f = [f for f in bm.faces if not all(v.index in keep_v for v in f.verts)]
    if drop_f and len(drop_f) < len(bm.faces) - 12:
        bmesh.ops.delete(bm, geom=drop_f, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Extrude thick outer (+30 mm) + inner (-24 mm) shell so voxel remeshing fuses fingers into one solid mitten
    bm_s = bmesh.new()
    v_out, v_in = [], []
    for v in bm.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        v_out.append(bm_s.verts.new(v.co + n * 0.030))
        v_in.append(bm_s.verts.new(v.co - n * 0.024))
    for f in bm.faces:
        for vs_q in ([v_out[v.index] for v in f.verts], [v_in[v.index] for v in reversed(f.verts)]):
            try:
                bm_s.faces.new(vs_q)
            except ValueError:
                pass
    for e in bm.edges:
        if len(e.link_faces) == 1:
            vs_f = list(e.link_faces[0].verts)
            for k, vk in enumerate(vs_f):
                vn_k = vs_f[(k + 1) % len(vs_f)]
                if {vk, vn_k} == {e.verts[0], e.verts[1]}:
                    try:
                        bm_s.faces.new((v_out[vn_k.index], v_out[vk.index], v_in[vk.index], v_in[vn_k.index]))
                    except ValueError:
                        pass
                    break
    bm.free()
    bmesh.ops.recalc_face_normals(bm_s, faces=list(bm_s.faces))
    me = bpy.data.meshes.new(name or f'{glove_obj.name}_ClipProxy')
    bm_s.to_mesh(me)
    bm_s.free()
    me.update()
    pobj = bpy.data.objects.new(me.name, me)
    bpy.context.collection.objects.link(pobj)
    bpy.ops.object.select_all(action='DESELECT')
    pobj.select_set(True)
    bpy.context.view_layer.objects.active = pobj
    rem = pobj.modifiers.new('RemHandClip', 'REMESH')
    rem.mode = 'VOXEL'
    rem.voxel_size = 0.011
    rem.adaptivity = 0.0
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    dec = pobj.modifiers.new('DecHandClip', 'DECIMATE')
    dec.ratio = 0.35
    bpy.ops.object.modifier_apply(modifier=dec.name)
    bm_c = bmesh.new()
    bm_c.from_mesh(pobj.data)
    bmesh.ops.triangulate(bm_c, faces=list(bm_c.faces))
    bmesh.ops.recalc_face_normals(bm_c, faces=list(bm_c.faces))
    bm_c.to_mesh(pobj.data)
    bm_c.free()
    pobj.data.update()
    return pobj


def build_enclosed_torso_sleeve_clip_proxy(
    body_obj,
    jpos: dict[str, Vector],
    *,
    wrist_u_max: float = 0.70,
    name: str = 'SM_a01_Cuirass_ClipProxy',
):
    """Build a 100% solid watertight trunk + armpit + sleeve clip volume (`0` unclipped axilla skin ovals in 150° overhead!)."""
    bpy.context.view_layer.update()
    mw_b = body_obj.matrix_world
    sp_x = float(jpos['pelvis'].x)
    z_lo = float(jpos['pelvis'].z) - 0.065
    z_hi = float(jpos['neck_01'].z) - 0.022
    hand_p = ('hand_', 'wrist_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_', 'thigh_', 'calf_', 'foot_', 'ball_')
    excl_gids = {
        vg.index for vg in body_obj.vertex_groups
        if vg.name.lower().startswith(hand_p) or 'metacarpal' in vg.name.lower() or 'toe' in vg.name.lower()
    }
    bm = bmesh.new(); bm.from_mesh(body_obj.data); bm.transform(mw_b)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table(); bm.normal_update()
    keep_v: set[int] = set()
    for vi, bv in enumerate(bm.verts):
        if bv.co.z < z_lo or (bv.co.z > z_hi and abs(bv.co.x - sp_x) < 0.095):
            continue
        if sum(g.weight for g in body_obj.data.vertices[vi].groups if g.group in excl_gids) >= 0.45:
            continue
        if abs(bv.co.x - sp_x) > 0.22:
            sd = 'l' if bv.co.x >= sp_x else 'r'
            la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            ax = ha - la
            if float((bv.co - la).dot(ax) / max(float(ax.length_squared), 1e-6)) > wrist_u_max:
                continue
        keep_v.add(vi)
    drop_f = [f for f in bm.faces if not all(v.index in keep_v for v in f.verts)]
    if drop_f and len(drop_f) < len(bm.faces) - 20:
        bmesh.ops.delete(bm, geom=drop_f, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table(); bm.normal_update()
    bm_s = bmesh.new(); v_out, v_in = [], []
    for v in bm.verts:
        n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, -1.0, 0.0))
        dz_bk = 0.028 if (v.co.y > float(jpos['spine_03'].y) and v.co.z > z_hi - 0.095) else 0.0
        v_out.append(bm_s.verts.new(v.co + n * 0.038 + Vector((0.0, 0.0, dz_bk))))
        v_in.append(bm_s.verts.new(v.co - n * 0.028))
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
    bm.free(); bmesh.ops.recalc_face_normals(bm_s, faces=list(bm_s.faces))
    me = bpy.data.meshes.new(name); bm_s.to_mesh(me); bm_s.free(); me.update()
    pobj = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(pobj)
    bpy.ops.object.select_all(action='DESELECT'); pobj.select_set(True); bpy.context.view_layer.objects.active = pobj
    rem = pobj.modifiers.new('RemTorsoClip', 'REMESH'); rem.mode = 'VOXEL'; rem.voxel_size = 0.015; rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    dec = pobj.modifiers.new('DecTorsoClip', 'DECIMATE'); dec.ratio = 0.30
    bpy.ops.object.modifier_apply(modifier=dec.name)
    bm_c = bmesh.new(); bm_c.from_mesh(pobj.data)
    bmesh.ops.triangulate(bm_c, faces=list(bm_c.faces)); bmesh.ops.recalc_face_normals(bm_c, faces=list(bm_c.faces))
    bm_c.to_mesh(pobj.data); bm_c.free(); pobj.data.update()
    return pobj


def smooth_30bone_hand_weights(obj, jpos: dict[str, Vector], iters: int = 4, skip_vert_start: int | None = None, protect_distal: bool = True) -> None:
    import ue5_armor_maps as am
    am.smooth_30bone_hand_weights(obj, jpos, iters=iters, skip_vert_start=skip_vert_start, protect_distal=protect_distal)


def boost_tunic_skirt_thigh_weights(obj, jpos: dict[str, Vector]) -> None:
    """Continuously blend `thigh_l`, `thigh_r`, and `pelvis` across `g01` skirt midline (0 Walk Stride hem kink!)."""
    import armor_rig
    pel = jpos['pelvis']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    vg_tl = obj.vertex_groups.get('thigh_l') or obj.vertex_groups.new(name='thigh_l')
    vg_tr = obj.vertex_groups.get('thigh_r') or obj.vertex_groups.new(name='thigh_r')
    vg_pel = obj.vertex_groups.get('pelvis') or obj.vertex_groups.new(name='pelvis')
    skirt_vs: set[int] = set()
    for v in obj.data.vertices:
        if v.co.z >= pel_z + 0.095 or v.co.y > sp_y + 0.095:
            continue
        skirt_vs.add(v.index)
        wz = min(max((pel_z + 0.095 - v.co.z) / 0.140, 0.0), 1.0)
        wz = wz * wz * (3.0 - 2.0 * wz)
        wy = min(max((sp_y + 0.095 - v.co.y) / 0.120, 0.0), 1.0)
        dx = float(v.co.x) - sp_x
        # Continuous C1 smoothstep across midline (`-6.5 cm .. +6.5 cm`) so Walk Stride never steps at `dx = 0`!
        t_lr = min(max((dx + 0.065) / 0.130, 0.0), 1.0)
        alpha_l = t_lr * t_lr * (3.0 - 2.0 * t_lr)
        w_side = min(max(abs(dx) / 0.065, 0.0), 1.0)
        w_side = w_side * w_side * (3.0 - 2.0 * w_side)
        w_th_tot = (0.56 + 0.36 * w_side) * wz * wy
        w_tl = w_th_tot * alpha_l
        w_tr = w_th_tot * (1.0 - alpha_l)
        w_pl = max(0.0, (0.44 * (1.0 - w_side)) * wz * wy)
        cur_w = {g.group: float(g.weight) for g in v.groups if g.weight > 1e-5}
        rem = max(0.0, 1.0 - w_th_tot - w_pl)
        skip_g = {vg_tl.index, vg_tr.index, vg_pel.index}
        cur_rem = sum(w for gi, w in cur_w.items() if gi not in skip_g)
        new_w: dict[int, float] = {}
        if cur_rem > 1e-5 and rem > 1e-5:
            for gi, w in cur_w.items():
                if gi not in skip_g:
                    new_w[gi] = w * (rem / cur_rem)
        if w_tl > 1e-4:
            new_w[vg_tl.index] = w_tl
        if w_tr > 1e-4:
            new_w[vg_tr.index] = w_tr
        if w_pl > 1e-4:
            new_w[vg_pel.index] = new_w.get(vg_pel.index, 0.0) + w_pl
        tot = sum(new_w.values())
        if tot > 1e-6:
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([v.index])
            for gi, wv in new_w.items():
                if wv / tot > 1e-5:
                    obj.vertex_groups[gi].add([v.index], wv / tot, 'REPLACE')
    if skirt_vs:
        armor_rig._blur_weights_on_verts(obj, skirt_vs, iterations=10)


def enforce_cloak_aline_morphs(obj, jpos: dict[str, Vector], *, vert_limit: int | None = None) -> None:
    """Ensure heavy-build cloak morphs hang in a smooth shoulder-draped A-line (0 waist pinch, 0 hip panniers!)."""
    if obj.data.shape_keys is None or 'Basis' not in obj.data.shape_keys.key_blocks:
        return
    pel, sp4 = jpos['pelvis'], jpos['spine_04']
    cx, cy = float(pel.x), float(pel.y)
    z_yoke = float(sp4.z) + 0.06
    z_hip = float(pel.z) - 0.04
    base_kb = obj.data.shape_keys.key_blocks['Basis']
    n_lim = min(len(base_kb.data), vert_limit) if vert_limit is not None else len(base_kb.data)
    b_pts = np.array([base_kb.data[i].co[:] for i in range(n_lim)], dtype=np.float64)
    z_hem = float(b_pts[:, 2].min())
    n_bins = 36
    angs = np.arctan2(b_pts[:, 1] - cy, b_pts[:, 0] - cx)
    bins = np.floor((angs + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins
    r0 = np.hypot(b_pts[:, 0] - cx, b_pts[:, 1] - cy)

    for bname in ('M000_F100', 'M050_F100', 'M100_F100'):
        kb = obj.data.shape_keys.key_blocks.get(bname)
        if kb is None:
            continue
        m_pts = np.array([kb.data[i].co[:] for i in range(n_lim)], dtype=np.float64)
        dr = np.hypot(m_pts[:, 0] - cx, m_pts[:, 1] - cy) - r0
        yoke_dr = np.zeros(n_bins, dtype=np.float64)
        hip_dr = np.zeros(n_bins, dtype=np.float64)
        for b in range(n_bins):
            sy = (bins == b) & (b_pts[:, 2] >= z_yoke - 0.05) & (b_pts[:, 2] <= z_yoke + 0.08)
            sh = (bins == b) & (b_pts[:, 2] >= z_hip - 0.14) & (b_pts[:, 2] <= z_yoke)
            yoke_dr[b] = float(np.percentile(dr[sy], 65)) if np.any(sy) else 0.008
            hip_dr[b] = max(yoke_dr[b], float(np.percentile(dr[sh], 85)) if np.any(sh) else yoke_dr[b] + 0.025)
        for _ in range(4):
            yoke_dr = 0.5 * yoke_dr + 0.25 * np.roll(yoke_dr, -1) + 0.25 * np.roll(yoke_dr, 1)
            hip_dr = 0.5 * hip_dr + 0.25 * np.roll(hip_dr, -1) + 0.25 * np.roll(hip_dr, 1)
        for i in range(n_lim):
            if b_pts[i, 2] < z_yoke and r0[i] > 0.025:
                t_cone = min(max((z_yoke - b_pts[i, 2]) / max(z_yoke - z_hem, 0.20), 0.0), 1.0)
                b = int(bins[i])
                # Smooth conical A-line expansion from shoulder yoke through hip perimeter down to hem
                tgt_dr = yoke_dr[b] + (hip_dr[b] - yoke_dr[b]) * min(t_cone / 0.52, 1.0) * (1.0 + 0.12 * max(t_cone - 0.52, 0.0))
                blend_w = min(max((z_yoke - b_pts[i, 2]) / 0.12, 0.0), 1.0)
                new_r = r0[i] + dr[i] * (1.0 - blend_w) + max(dr[i] * 0.35, tgt_dr) * blend_w
                ux, uy = (b_pts[i, 0] - cx) / r0[i], (b_pts[i, 1] - cy) / r0[i]
                m_pts[i, 0] = cx + ux * new_r
                m_pts[i, 1] = cy + uy * new_r
                m_pts[i, 2] = b_pts[i, 2] + (m_pts[i, 2] - b_pts[i, 2]) * (1.0 - 0.65 * blend_w)
            kb.data[i].co = Vector(m_pts[i].tolist())


def clamp_covered_waistband_inside_host(trousers_obj, host_tunic, body_obj, jpos: dict[str, Vector]) -> None:
    """Keep covered trouser waistband (`z > pel_z - 0.055`) >= 5 mm inside `host_tunic` and >= 2 mm outside `body_obj`."""
    if trousers_obj.data.shape_keys is None or host_tunic.data.shape_keys is None:
        return
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    t_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (host_tunic.data.calc_loop_triangles() or host_tunic.data.loop_triangles)]
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (body_obj.data.calc_loop_triangles() or body_obj.data.loop_triangles)]
    base_t = trousers_obj.data.shape_keys.key_blocks['Basis']
    for bname in ('Basis', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        kb_tr = trousers_obj.data.shape_keys.key_blocks.get(bname)
        kb_tu = host_tunic.data.shape_keys.key_blocks.get(bname)
        kb_bd = body_obj.data.shape_keys.key_blocks.get(bname if bname != 'M050_F100' else 'M000_F100')
        if kb_tr is None or kb_tu is None or kb_bd is None:
            continue
        tu_pts = [pt.co[:] for pt in kb_tu.data]
        if bname == 'M050_F100' and 'M100_F100' in body_obj.data.shape_keys.key_blocks:
            kb_bd2 = body_obj.data.shape_keys.key_blocks['M100_F100']
            bd_pts = [(0.5 * (kb_bd.data[i].co + kb_bd2.data[i].co))[:] for i in range(len(kb_bd.data))]
        else:
            bd_pts = [pt.co[:] for pt in kb_bd.data]
        bvh_tu = BVHTree.FromPolygons(tu_pts, t_tris, all_triangles=True)
        bvh_bd = BVHTree.FromPolygons(bd_pts, b_tris, all_triangles=True)
        for iv, pt0 in enumerate(base_t.data):
            if float(pt0.co.z) <= pel_z - 0.095:
                continue
            w_z = min(max((float(pt0.co.z) - (pel_z - 0.095)) / 0.050, 0.0), 1.0)
            p = kb_tr.data[iv].co.copy()
            ctr = Vector((sp_x, sp_y, p.z))
            rad = Vector((p.x - sp_x, p.y - sp_y, 0.0))
            if rad.length < 0.03:
                continue
            rdir = rad.normalized()
            h_tu = bvh_tu.ray_cast(ctr + rdir * 0.45, -rdir, 0.42)[0]
            if h_tu is not None:
                h_bd = bvh_bd.ray_cast(ctr + rdir * 0.45, -rdir, 0.42)[0]
                r_body_min = (float((h_bd - ctr).dot(rdir)) + 0.0080) if h_bd is not None else 0.04
                r_max = max(r_body_min, float((h_tu - ctr).dot(rdir)) - 0.014)
                if rad.length > r_max:
                    r_new = rad.length * (1.0 - w_z) + r_max * w_z
                    kb_tr.data[iv].co = Vector((sp_x + rdir.x * r_new, sp_y + rdir.y * r_new, p.z))


def keep_cloak_hood_above_mantle(ck_o, sp_x: float, sp_y: float, neck_z: float, hood_v_set: set[int]) -> None:
    """Ensure lowered hood folds (`hood_v_set`) always sit >= 4.0 mm behind (`+Y`) the underlying back mantle."""
    if not hood_v_set:
        return
    ck_o.data.calc_loop_triangles()
    pts = [v.co[:] for v in ck_o.data.vertices]
    m_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in ck_o.data.loop_triangles
        if lt.vertices[0] not in hood_v_set and lt.vertices[1] not in hood_v_set and lt.vertices[2] not in hood_v_set
    ]
    if not m_tris:
        return
    bvh_m = BVHTree.FromPolygons(pts, m_tris, all_triangles=True)
    for vi in hood_v_set:
        p = ck_o.data.vertices[vi].co
        if float(p.y) > sp_y and float(p.z) < neck_z + 0.02 and abs(float(p.x) - sp_x) < 0.18:
            hm = bvh_m.ray_cast(Vector((p.x, sp_y + 0.55, p.z)), Vector((0.0, -1.0, 0.0)), 0.60)[0]
            if hm is not None and float(p.y) < float(hm.y) + 0.0042:
                ck_o.data.vertices[vi].co.y = float(hm.y) + 0.0042
    ck_o.data.update()


def build_cloak_over_plate_morph(ren_o, p01_bl, rig, jpos: dict[str, Vector], clasp_start: int, hood_v_set: set[int] | None = None) -> None:
    """Author smooth `over_plate` morph clearing BOTH `42°` rest and `21°` RelaxedStand `SK_p01_TorsoPlate` shoulders & back."""
    import ue5_donor_upgrade as du, ue5_wayfarer_maps as wm
    from mathutils import Matrix
    sp_x5, sp_y5, neck_z5, pel_z5 = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    base_kb, kb_op = ren_o.data.shape_keys.key_blocks['Basis'], ren_o.shape_key_add(name='over_plate', from_mix=False)
    req_d, hosts = [Vector((0.0, 0.0, 0.0)) for _ in range(len(ren_o.data.vertices))], []
    if p01_bl.is_file() and (p01_h := wm.load_blend_objs(p01_bl, ('SK_p01_TorsoPlate',)).get('SK_p01_TorsoPlate')) is not None:
        sc_p = 0.01 if max(v.co.z for v in p01_h.data.vertices) > 5.0 else 1.0
        for vp in p01_h.data.vertices: vp.co *= sc_p
        p01_h.data.update(); hosts.append(p01_h)
        p21 = p01_h.copy(); p21.data = p01_h.data.copy(); bpy.context.collection.objects.link(p21)
        p21.parent = rig; p21.matrix_parent_inverse = rig.matrix_world.inverted(); p21.modifiers.new('ArmP21', 'ARMATURE').object = rig
        bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE'); mw_i = rig.matrix_world.inverted()
        for bn, dy in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
            if (pb := rig.pose.bones.get(bn)) is not None:
                rw = rig.matrix_world @ pb.bone.matrix_local
                pb.matrix = mw_i @ (Matrix.Translation(rw.translation) @ (Matrix.Rotation(math.radians(dy), 3, 'Y') @ rw.to_3x3()).to_4x4())
        bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
        me21 = bpy.data.meshes.new_from_object(p21.evaluated_get(bpy.context.evaluated_depsgraph_get())); me21.transform(p21.matrix_world)
        o21 = bpy.data.objects.new('_p01_21', me21); bpy.context.collection.objects.link(o21)
        for pb in rig.pose.bones: pb.matrix_basis.identity()
        bpy.context.view_layer.update(); bpy.data.objects.remove(p21, do_unlink=True); hosts.append(o21)
    bvhs = [BVHTree.FromPolygons([v.co[:] for v in h.data.vertices], [list(p.vertices) for p in h.data.polygons]) for h in hosts]
    for vi in range(clasp_start):
        p0 = base_kb.data[vi].co.copy()
        dx_p = p0.x - sp_x5
        sgn = 1.0 if dx_p >= 0 else -1.0
        wz = max(0.0, min(1.0, (p0.z - (pel_z5 - 0.55)) / 0.35)) * max(0.0, min(1.0, ((neck_z5 + 0.05) - p0.z) / 0.08))
        wy = max(0.0, min(1.0, (p0.y - (sp_y5 - 0.05)) / 0.10))
        d_init = Vector((sgn * 0.044 * wz * wy, 0.060 * wz * wy, 0.016 * wz * wy))
        if bvhs and p0.y > sp_y5 - 0.03 and (pel_z5 - 0.68) < p0.z < (neck_z5 + 0.05):
            for bvh in bvhs:
                hp_y = bvh.ray_cast(Vector((p0.x + d_init.x, sp_y5 + 0.65, p0.z + d_init.z)), Vector((0.0, -1.0, 0.0)), 0.75)[0]
                if hp_y is not None:
                    d_init.y = max(d_init.y, (float(hp_y.y) + 0.036) - p0.y)
                if abs(dx_p) > 0.14:
                    hp_x = bvh.ray_cast(Vector((sp_x5 + sgn * 0.55, p0.y + d_init.y * 0.5, p0.z + d_init.z)), Vector((-sgn, 0.0, 0.0)), 0.50)[0]
                    if hp_x is not None:
                        d_init.x = sgn * max(abs(d_init.x), (abs(float(hp_x.x) - sp_x5) + 0.032) - abs(dx_p))
        req_d[vi] = d_init
    adj_op: list[list[int]] = [[] for _ in range(clasp_start)]
    for e_o in ren_o.data.edges:
        if e_o.vertices[0] < clasp_start and e_o.vertices[1] < clasp_start:
            adj_op[e_o.vertices[0]].append(e_o.vertices[1]); adj_op[e_o.vertices[1]].append(e_o.vertices[0])
    sm_d = [d.copy() for d in req_d]
    for _ in range(22):
        sm_d = [sm_d[i] if (i >= clasp_start or not adj_op[i]) else sm_d[i].lerp(sum((sm_d[j] for j in adj_op[i]), Vector()) / float(len(adj_op[i])), 0.50) for i in range(len(sm_d))]
    tmp_c = ren_o.copy(); tmp_c.data = ren_o.data.copy(); tmp_c.shape_key_clear(); bpy.context.collection.objects.link(tmp_c)
    for vi in range(clasp_start):
        tmp_c.data.vertices[vi].co = base_kb.data[vi].co + sm_d[vi]
    tmp_c.data.update()
    for h in hosts:
        du.clear_mesh_outside_surface(tmp_c, h, min_clearance_m=0.022, max_search_m=0.125, smooth_iters=3, z_bounds=(pel_z5 - 0.72, neck_z5 + 0.06))
    # Final hard +Y backplate sweep + upper-mantle fairing (`0` backplate/culet poke across full mid-calf cloak length!)
    if bvhs:
        for vi in range(clasp_start):
            p_c = tmp_c.data.vertices[vi].co
            if p_c.y > sp_y5 + 0.005 and (pel_z5 - 0.72) < p_c.z < (neck_z5 + 0.05):
                for bvh in bvhs:
                    hp_b = bvh.ray_cast(Vector((p_c.x, sp_y5 + 0.65, p_c.z)), Vector((0.0, -1.0, 0.0)), 0.80)[0]
                    if hp_b is not None and float(p_c.y) < float(hp_b.y) + 0.050:
                        p_c.y = float(hp_b.y) + 0.050
        for _ in range(12):
            nxt_p = [tmp_c.data.vertices[i].co.copy() for i in range(clasp_start)]
            for vi in range(clasp_start):
                pv = tmp_c.data.vertices[vi].co
                if adj_op[vi] and (pv.y > sp_y5 + 0.01 or pv.z > neck_z5 - 0.24) and (pel_z5 - 0.55) < pv.z < (neck_z5 + 0.03):
                    nxt_p[vi] = pv.lerp(sum((tmp_c.data.vertices[j].co for j in adj_op[vi]), Vector()) / float(len(adj_op[vi])), 0.46)
            for vi in range(clasp_start):
                tmp_c.data.vertices[vi].co = nxt_p[vi]
        for vi in range(clasp_start):
            p_c = tmp_c.data.vertices[vi].co
            if p_c.y > sp_y5 + 0.005 and (pel_z5 - 0.72) < p_c.z < (neck_z5 + 0.06):
                y_req = 0.072 if p_c.z > pel_z5 + 0.22 else 0.056
                for bvh in bvhs:
                    hp_b = bvh.ray_cast(Vector((p_c.x, sp_y5 + 0.65, p_c.z)), Vector((0.0, -1.0, 0.0)), 0.80)[0]
                    if hp_b is not None and float(p_c.y) < float(hp_b.y) + y_req:
                        p_c.y = float(hp_b.y) + y_req
        tmp_c.data.update()
        for h in hosts:
            du.clear_mesh_outside_surface(tmp_c, h, min_clearance_m=0.024, max_search_m=0.110, smooth_iters=3, z_bounds=(neck_z5 - 0.32, neck_z5 + 0.08))
    if hood_v_set: keep_cloak_hood_above_mantle(tmp_c, sp_x5, sp_y5, neck_z5, hood_v_set)
    # Drop front `g05` collar wrap & clasp strictly BELOW & BEHIND `SK_p01_TorsoPlate` breastplate rim -> 0 green collar strips on bare chest in `MIX`!
    for vi in range(clasp_start):
        pv = tmp_c.data.vertices[vi].co.copy()
        if pv.y < sp_y5 + 0.025 and pv.z > neck_z5 - 0.22: pv.y += 0.058; pv.z = min(pv.z - 0.055, neck_z5 - 0.135)
        kb_op.data[vi].co = pv
    for vi in range(clasp_start, len(ren_o.data.vertices)):
        p_cl = base_kb.data[vi].co.copy(); p_cl.y += 0.068; p_cl.z = min(p_cl.z - 0.065, neck_z5 - 0.145); kb_op.data[vi].co = p_cl
    bpy.data.objects.remove(tmp_c, do_unlink=True)
    for h in hosts: bpy.data.objects.remove(h, do_unlink=True)


def seal_g01_wrist_cuffs_and_m000_collar(g01, b_master, jpos: dict[str, Vector], head_obj=None) -> None:
    """Seal open inner `lip_return` cuff inside forearm skin (0 hollow gap/clip!) & keep `M000_F000` collar clear of skin."""
    import bmesh
    if g01.data.shape_keys is None or b_master.data.shape_keys is None: return
    sp_x, nk_z = float(jpos['pelvis'].x), float(jpos['neck_01'].z)
    bm = bmesh.new(); bm.from_mesh(g01.data); bm.verts.ensure_lookup_table()
    ring0 = {v.index for v in bm.verts if v.is_boundary and abs(float(v.co.x) - sp_x) > 0.35}
    ring1 = {e.other_vert(bm.verts[i]).index for i in ring0 for e in bm.verts[i].link_edges} - ring0
    ring2 = {e.other_vert(bm.verts[i]).index for i in ring1 for e in bm.verts[i].link_edges} - ring0 - ring1
    ring3 = {e.other_vert(bm.verts[i]).index for i in ring2 for e in bm.verts[i].link_edges} - ring0 - ring1 - ring2
    vg_lip = g01.vertex_groups.get('lip_return')
    lip_set = {v.index for v in g01.data.vertices if vg_lip and any(g.group == vg_lip.index and g.weight > 0.1 for g in v.groups)}
    if lip_set and g01.data.uv_layers:
        uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.active
        for f in bm.faces:
            if any(v.index in lip_set for v in f.verts):
                for lp in f.loops: lp[uv_l].uv = (0.24 + 0.04 * (lp.vert.index % 3), 0.24 + 0.04 * ((lp.vert.index // 3) % 2))
        bm.to_mesh(g01.data); g01.data.update()
    bm.free()
    # Lock cuff rings (`ring0..2`) cleanly onto forearm twist bones (strip `hand_`/`thumb_` bleed so cuffs track 1:1!)
    drop_hb = {vg.index for vg in g01.vertex_groups if vg.name.lower().startswith(('hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_'))}
    for vi in ring0 | ring1 | ring2:
        v = g01.data.vertices[vi]
        keep = [(g.group, float(g.weight)) for g in v.groups if g.group not in drop_hb and g.weight > 1e-5]
        tw = sum(w for _, w in keep)
        if tw > 1e-5 and len(keep) < len(v.groups):
            for g in list(v.groups): g01.vertex_groups[g.group].remove([vi])
            for gi, wv in keep: g01.vertex_groups[gi].add([vi], wv / tw, 'REPLACE')
    b_master.data.calc_loop_triangles()
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw, g_kbs, b_kbs = b_master.matrix_world, g01.data.shape_keys.key_blocks, b_master.data.shape_keys.key_blocks
    cuff_specs = ((ring0, 0.838, -0.0115, True), (ring1, 0.875, 0.0016, True), (ring2, 0.876, 0.0038, True), (ring3, None, 0.0054, False))
    for bname in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        gkb, bkb = g_kbs.get(bname), b_kbs.get(bname)
        if gkb is None: continue
        if bkb is None and bname == 'M050_F100' and b_kbs.get('M000_F100') and b_kbs.get('M100_F100'):
            b_pts = [(b_mw @ (0.5 * (b_kbs['M000_F100'].data[i].co + b_kbs['M100_F100'].data[i].co)))[:] for i in range(len(b_master.data.vertices))]
        elif bkb is not None: b_pts = [(b_mw @ bkb.data[i].co)[:] for i in range(len(b_master.data.vertices))]
        else: continue
        bvh_b = BVHTree.FromPolygons(b_pts, b_tris, all_triangles=True)
        for rset, u_fix, r_off, force_r in cuff_specs:
            for vi in rset:
                pt = gkb.data[vi].co.copy(); sd = 'l' if pt.x >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la; sl2 = max(float(ax.length_squared), 1e-6)
                u = u_fix if u_fix is not None else min(max(float((pt - la).dot(ax) / sl2), 0.55), 0.92)
                cp = la + ax * u; rv = pt - (la + ax * min(max(float((pt - la).dot(ax) / sl2), 0.50), 1.0))
                if rv.length > 1e-4:
                    rdir = rv.normalized(); hs = bvh_b.ray_cast(cp + rdir * 0.095, -rdir, 0.095)[0]
                    r_sk = float((hs - cp).dot(rdir)) if hs is not None else 0.024
                    r_tgt = max(0.008, r_sk + r_off) if force_r else max(rv.length, r_sk + r_off)
                    new_p = cp + rdir * r_tgt; gkb.data[vi].co = new_p
                    if bname == 'Basis': g01.data.vertices[vi].co = new_p
        if bname == 'M000_F000':
            # Keep `M000_F000` collar cleanly outside BOTH body AND head clavicle skin (NEVER suck below skin!)
            bvh_m0_chk = bvh_b
            if head_obj is not None:
                head_obj.data.calc_loop_triangles()
                h_mw_m0 = head_obj.matrix_world
                h_kb_m0 = head_obj.data.shape_keys.key_blocks.get('M000_F000') if head_obj.data.shape_keys else None
                h_pts_m0 = [(h_mw_m0 @ (h_kb_m0.data[j].co if h_kb_m0 is not None else head_obj.data.vertices[j].co))[:] for j in range(len(head_obj.data.vertices))]
                h_off_m0 = len(b_pts)
                h_tris_m0 = [[lt.vertices[0] + h_off_m0, lt.vertices[1] + h_off_m0, lt.vertices[2] + h_off_m0] for lt in head_obj.data.loop_triangles if head_obj.data.polygons[lt.polygon_index].material_index == 0]
                bvh_m0_chk = BVHTree.FromPolygons(b_pts + h_pts_m0, b_tris + h_tris_m0, all_triangles=True)
            for vi, pt_b in enumerate(g_kbs['Basis'].data):
                ax_m0 = abs(float(pt_b.co.x) - sp_x)
                if float(pt_b.co.z) > nk_z - 0.140 and ax_m0 < 0.185:
                    pm = gkb.data[vi].co; lb, nb, _, db = bvh_m0_chk.find_nearest(pm[:])
                    if lb is not None and nb is not None and db < 0.045:
                        sd_m0 = float((pm - lb).dot(nb))
                        if sd_m0 < 0.0082:
                            gkb.data[vi].co = lb + nb * 0.0085
                        elif sd_m0 > 0.022:
                            tgt_m0 = lb + nb * 0.0110
                            gkb.data[vi].co = pm.lerp(tgt_m0, 0.55 * min(max((float(pt_b.co.z) - (nk_z - 0.140)) / 0.060, 0.0), 1.0))
    g01.data.update()


def add_g05_front_collar_wrap(ren_o, host_g02, clasp_pts_np, jpos: dict[str, Vector]) -> None:
    """Build continuous Set-A front wool shawl collar wrapping over vest shoulders into brass ring clasp (0 floating clasp!)."""
    import bmesh
    sp_x, sp_y, nk_z = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z)
    cl_y, cl_z = float(clasp_pts_np[:, 1].mean()), float(clasp_pts_np[:, 2].mean())
    bvh_g2 = BVHTree.FromPolygons([v.co[:] for v in host_g02.data.vertices], [list(p.vertices) for p in host_g02.data.polygons])
    bm = bmesh.new(); bm.from_mesh(ren_o.data); uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    nu, nv, rings = 24, 5, []
    for r in range(nv + 1):
        tv, row = r / float(nv), []
        for c in range(nu + 1):
            s_ang = (c / float(nu) - 0.5) * 2.0; abs_s = abs(s_ang); ang = s_ang * math.pi * 0.62
            px = sp_x + (0.095 + 0.092 * tv) * math.sin(ang)
            if abs_s < 0.45:
                tc = abs_s / 0.45
                py_b = cl_y + 0.004 + (0.048 * (tc ** 1.6)) + 0.012 * tv * tc
                pz_b = cl_z + 0.012 - 0.036 * tv * (1.0 - 0.35 * tc) + 0.088 * (tc ** 1.35)
            else:
                ts = (abs_s - 0.45) / 0.55
                py_b = cl_y + 0.052 + 0.145 * (ts ** 1.15) + 0.012 * tv
                pz_b = (cl_z + 0.100 - 0.024 * tv) - 0.048 * (ts ** 1.35) - 0.022 * tv * ts
            p_cand = Vector((px, py_b, pz_b))
            loc, nrm, _, d = bvh_g2.find_nearest(p_cand[:])
            if loc is not None and nrm is not None and d < 0.048:
                od = Vector((px - sp_x, py_b - sp_y, max(pz_b - (nk_z - 0.12), 0.0) * 1.3)).normalized()
                if float(nrm.dot(od)) < 0.0: nrm = -nrm
                if float((p_cand - loc).dot(nrm)) < 0.0155: p_cand = loc + nrm * 0.0155
            hz_g2 = bvh_g2.ray_cast(Vector((p_cand.x, p_cand.y, nk_z + 0.30)), Vector((0.0, 0.0, -1.0)), 0.45)[0]
            if hz_g2 is not None and float(p_cand.z) < float(hz_g2.z) + 0.015: p_cand.z = float(hz_g2.z) + 0.015
            if abs_s < 0.14: p_cand.y = max(p_cand.y, cl_y + 0.005 * (1.0 - abs_s / 0.14))
            row.append(bm.verts.new(p_cand))
        rings.append(row)
    new_fs = []
    for r in range(nv):
        for c in range(nu):
            f = bm.faces.new((rings[r][c], rings[r][c + 1], rings[r + 1][c + 1], rings[r + 1][c])); f.material_index = 0; f.smooth = True
            u0, u1, v0, v1 = 0.46 + 0.08 * (c / float(nu)), 0.46 + 0.08 * ((c + 1) / float(nu)), 0.50 + 0.06 * (r / float(nv)), 0.50 + 0.06 * ((r + 1) / float(nv))
            for lp, uv_c in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))): lp[uv_l].uv = uv_c
            new_fs.append(f)
    bm.normal_update()
    if sum(float(f.normal.dot(Vector((f.calc_center_median().x - sp_x, f.calc_center_median().y - sp_y, max(f.calc_center_median().z - (nk_z - 0.12), 0.0))).normalized())) for f in new_fs) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=new_fs)
    bm.normal_update(); bm.to_mesh(ren_o.data); bm.free(); ren_o.data.update()


def pin_g05_clasp_to_collar_all_builds(ren_o, clasp_start: int, jpos: dict[str, Vector], host_g02=None) -> None:
    """Lift `g05` wool shoulders vertically `+16 mm` above `host_g02` on ALL builds & seat clasp proudly below F100 chin!"""
    if ren_o.data.shape_keys is None or clasp_start >= len(ren_o.data.vertices): return
    sp_x, sp_y, nk_z, kbs = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), ren_o.data.shape_keys.key_blocks
    g2_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (host_g02.data.calc_loop_triangles() or host_g02.data.loop_triangles)] if (host_g02 and host_g02.data.shape_keys) else None
    b_kb = kbs['Basis']; cl_b = [b_kb.data[i].co.copy() for i in range(clasp_start, len(ren_o.data.vertices))]
    cl_y0, cl_z0 = sum(p.y for p in cl_b) / float(len(cl_b)), sum(p.z for p in cl_b) / float(len(cl_b))
    apex_vs = [i for i in range(clasp_start) if abs(float(b_kb.data[i].co.x) - sp_x) < 0.032 and float(b_kb.data[i].co.y) < sp_y - 0.02 and abs(float(b_kb.data[i].co.z) - cl_z0) < 0.055]
    for bname in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        kb = kbs.get(bname)
        if kb is None: continue
        if g2_tris and (kb_g2 := host_g02.data.shape_keys.key_blocks.get(bname)) is not None:
            bvh_2 = BVHTree.FromPolygons([pt.co[:] for pt in kb_g2.data], g2_tris, all_triangles=True)
            for vi in range(clasp_start):
                p = kb.data[vi].co
                if float(p.z) > nk_z - 0.24 and abs(float(p.x) - sp_x) < 0.26:
                    hz = bvh_2.ray_cast(Vector((p.x, p.y, nk_z + 0.35)), Vector((0.0, 0.0, -1.0)), 0.55)[0]
                    if hz is not None and float(p.z) < float(hz.z) + 0.017 and (float(hz.z) - float(p.z)) < 0.090: p.z = float(hz.z) + 0.017
                    if float(p.y) < sp_y:
                        hf = bvh_2.ray_cast(Vector((p.x, -0.60, p.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                        if hf is not None and float(p.y) > float(hf.y) - 0.015 and (float(p.y) - float(hf.y)) < 0.065: p.y = float(hf.y) - 0.015
                if bname == 'Basis': ren_o.data.vertices[vi].co = p.copy()
        if not apex_vs: continue
        ay, az = min(float(kb.data[i].co.y) for i in apex_vs), sum(float(kb.data[i].co.z) for i in apex_vs) / float(len(apex_vs))
        f100_z, f100_y = (-0.020, -0.024) if 'F100' in bname else ((-0.006, -0.012) if bname == 'M100_F000' else (0.0, 0.0))
        if f100_y < 0.0:
            for vi in apex_vs:
                kb.data[vi].co.y += f100_y; kb.data[vi].co.z += f100_z
            ay += f100_y; az += f100_z
        if g2_tris and (kb_g2 := host_g02.data.shape_keys.key_blocks.get(bname)) is not None:
            for dx_c in (-0.026, 0.0, 0.026):
                hf_c = bvh_2.ray_cast(Vector((sp_x + dx_c, -0.60, az)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf_c is not None: ay = min(ay, float(hf_c.y) - 0.008)
        dy = (ay - 0.0125) - cl_y0; dz = ((az - cl_z0) if bname != 'Basis' else 0.0)
        for j, vi in enumerate(range(clasp_start, len(ren_o.data.vertices))):
            kb.data[vi].co = Vector((cl_b[j].x, cl_b[j].y + dy, cl_b[j].z + dz))
            if bname == 'Basis': ren_o.data.vertices[vi].co = kb.data[vi].co.copy()
    ren_o.data.update()
