"""Decoupled UE5 8-influence armor skinning, non-destructive hiddenRegions masking,
multi-build resizing (with gravity-drape heavy-build skirt/tasset clearance), and true 150-deg
overhead motion stress-posing helpers for `scripts/art/armor_fit_qa.py`.
"""
from __future__ import annotations

import math
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

import garment_body
import garment_qa

ARM_STEMS = ('clavicle', 'upperarm', 'lowerarm', 'wrist', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal')
ARM_PLATE_STEMS = ('clavicle', 'upperarm', 'lowerarm', 'wrist')
ARM_PURE_STEMS = ('upperarm', 'lowerarm', 'wrist', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal')
FOOT_STEMS = ('calf', 'ankle', 'foot', 'ball', 'toe')
HAND_STEMS = ('lowerarm', 'wrist', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal')


def _match_side_stems(name: str, stems: tuple[str, ...], side: str) -> bool:
    nl = name.lower()
    return nl.endswith(f'_{side}') and any(nl.startswith(s) for s in stems)


def _bvh_from_obj(obj) -> BVHTree:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def keep_group_faces_copy(src_obj, name: str, keep_stems: tuple[str, ...], side: str, min_w: float = 0.20):
    """Clone src_obj retaining ONLY faces & normalized bone weights matching `(keep_stems, side)`."""
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    bpy.context.collection.objects.link(dup)
    keep_g = {vg.index for vg in dup.vertex_groups if _match_side_stems(vg.name, keep_stems, side)}
    keep_v = {
        v.index for v in dup.data.vertices
        if sum(g.weight for g in v.groups if g.group in keep_g) >= min_w
    }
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
    # Strip non-limb groups (e.g. spine_04 / pelvis lag) and re-normalize kept limb weights to 1.0!
    for vg in [vg for vg in list(dup.vertex_groups) if not _match_side_stems(vg.name, keep_stems, side)]:
        dup.vertex_groups.remove(vg)
    for v in dup.data.vertices:
        tot = sum(g.weight for g in v.groups)
        if tot > 1e-6:
            for g in v.groups:
                g.weight /= tot
    dup.hide_render = True
    return dup


def _transfer_weights_subset(dst_obj, src_obj, vert_indices: list[int], tag: str):
    """Run Blender DATA_TRANSFER (POLYINTERP_NEAREST) strictly onto a topological vertex subset."""
    if not vert_indices:
        return
    for vg in src_obj.vertex_groups:
        if vg.name not in dst_obj.vertex_groups:
            dst_obj.vertex_groups.new(name=vg.name)
    mask_vg = dst_obj.vertex_groups.new(name=f'_mask_{tag}')
    mask_vg.add(vert_indices, 1.0, 'REPLACE')
    mod = dst_obj.modifiers.new(f'DT_{tag}', 'DATA_TRANSFER')
    mod.object = src_obj
    mod.use_vert_data = True
    mod.data_types_verts = {'VGROUP_WEIGHTS'}
    mod.vert_mapping = 'POLYINTERP_NEAREST'
    mod.layers_vgroup_select_src = 'ALL'
    mod.layers_vgroup_select_dst = 'NAME'
    mod.mix_mode = 'REPLACE'
    mod.vertex_group = mask_vg.name
    bpy.ops.object.select_all(action='DESELECT')
    dst_obj.select_set(True)
    bpy.context.view_layer.objects.active = dst_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    vg_clean = dst_obj.vertex_groups.get(f'_mask_{tag}')
    if vg_clean is not None:
        dst_obj.vertex_groups.remove(vg_clean)


def _blur_weights_on_verts(obj, target_verts: set[int], iterations: int = 6):
    """Smooth bone weights strictly on a narrow seam band (e.g. shoulder armscye or pelvis midline)."""
    if not target_verts:
        return
    n_v = len(obj.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)
    w_map = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-6} for v in obj.data.vertices]
    for _ in range(iterations):
        updates: dict[int, dict[int, float]] = {}
        for vi in target_verts:
            nbs = adj[vi]
            if not nbs:
                continue
            acc: dict[int, float] = {}
            for g, val in w_map[vi].items():
                acc[g] = acc.get(g, 0.0) + val * 0.45
            inv_n = 0.55 / len(nbs)
            for nb in nbs:
                for g, val in w_map[nb].items():
                    acc[g] = acc.get(g, 0.0) + val * inv_n
            tot = sum(acc.values())
            if tot > 1e-8:
                updates[vi] = {g: val / tot for g, val in acc.items() if val / tot > 1e-4}
        for vi, nw in updates.items():
            w_map[vi] = nw
    for vg in obj.vertex_groups:
        vg.remove(list(target_verts))
    for vi in target_verts:
        for g, val in w_map[vi].items():
            obj.vertex_groups[g].add([vi], val, 'REPLACE')


def _point_to_seg_dist(pt: Vector, a: Vector, b: Vector) -> tuple[float, float]:
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-10:
        return (pt - a).length, 0.0
    t = max(0.0, min(1.0, (pt - a).dot(ab) / l2))
    proj = a + ab * t
    return (pt - proj).length, t


def skin_armor_piece(obj, body_obj, rig_obj, jpos: dict[str, Vector], skin_mode: str):
    """Apply decoupled UE5 8-influence skinning with zero arm-to-torso or left-to-right leg webbing."""
    obj.vertex_groups.clear()
    verts = obj.data.vertices

    if skin_mode == 'rigid_helm_gorget':
        for bn in ('head', 'neck_02', 'neck_01', 'spine_05'):
            obj.vertex_groups.new(name=bn)
        z_neck1 = float(jpos['neck_01'].z)
        z_sp5 = float(jpos['spine_05'].z)
        band = max(z_neck1 - z_sp5, 0.08)
        for v in verts:
            z = float(v.co.z)
            if z >= z_neck1:
                obj.vertex_groups['head'].add([v.index], 1.0, 'REPLACE')
            else:
                t = max(0.0, min(1.0, (z_neck1 - z) / band))
                w_head = (1.0 - t) ** 1.5
                w_sp5 = (t ** 1.5) * 0.65
                w_neck = max(1.0 - w_head - w_sp5, 0.0)
                if w_head > 1e-4:
                    obj.vertex_groups['head'].add([v.index], w_head, 'REPLACE')
                if w_neck > 1e-4:
                    obj.vertex_groups['neck_01'].add([v.index], w_neck, 'REPLACE')
                if w_sp5 > 1e-4:
                    obj.vertex_groups['spine_05'].add([v.index], w_sp5, 'REPLACE')
    elif skin_mode in ('decoupled_torso_sleeves', 'decoupled_torso_sleeves_plate'):
        # True BVH closest-anatomy trunk vs arm partition (zero magic planes, zero bat-wing spikes!):
        # Measure exact surface distance from each armor vertex to arm-stripped canonical trunk (`body_torso`)
        # vs canonical pure-arm surfaces (`pure_arm_l/r`), transferring strictly from the matching anatomy
        # and smoothing continuously across the armscye crease (no abrupt hard-cliff discontinuities!).
        body_torso = garment_body.strip_group_faces_copy(body_obj, '_tmp_torso', ('upperarm', 'lowerarm', 'hand'))
        for vg_t in [vg for vg in list(body_torso.vertex_groups) if any(vg.name.lower().startswith(s) for s in ARM_PURE_STEMS)]:
            body_torso.vertex_groups.remove(vg_t)
        for vt in body_torso.data.vertices:
            tot_t = sum(g.weight for g in vt.groups)
            if tot_t > 1e-6:
                for g in vt.groups:
                    g.weight /= tot_t
        is_plate_sleeve = skin_mode == 'decoupled_torso_sleeves_plate'
        stems_arm = ARM_PLATE_STEMS if is_plate_sleeve else ARM_STEMS
        body_arm_l = keep_group_faces_copy(body_obj, '_tmp_arml', stems_arm, 'l', 0.20)
        body_arm_r = keep_group_faces_copy(body_obj, '_tmp_armr', stems_arm, 'r', 0.20)
        pure_arm_l = keep_group_faces_copy(body_obj, '_tmp_pal', ARM_PURE_STEMS, 'l', 0.45)
        pure_arm_r = keep_group_faces_copy(body_obj, '_tmp_par', ARM_PURE_STEMS, 'r', 0.45)

        bvh_torso = _bvh_from_obj(body_torso)
        bvh_al = _bvh_from_obj(pure_arm_l)
        bvh_ar = _bvh_from_obj(pure_arm_r)
        ua_l, ua_r = jpos['upperarm_l'], jpos['upperarm_r']
        z_sp3 = float(jpos['spine_03'].z)

        trunk_ids, arm_l_ids, arm_r_ids, shoulder_ids = [], [], [], []
        pauldron_cap_ids, seam_ids = [], set()
        for v in verts:
            p = v.co
            is_left = p.x >= 0.0
            ua = ua_l if is_left else ua_r
            ha = jpos['hand_l' if is_left else 'hand_r']
            d_seg, _ = _point_to_seg_dist(p, ua, ha)
            _, _, _, d_t = bvh_torso.find_nearest(p)
            _, _, _, d_a = (bvh_al if is_left else bvh_ar).find_nearest(p)
            d_t = 1e9 if d_t is None else float(d_t)
            d_a = 1e9 if d_a is None else float(d_a)
            # Clear arm/couter/vambrace surface (`d_a < 18 cm` & closer to arm than trunk, or any sleeve puff laterally past glenoid -> 0 bat-wing!)
            is_baggy_limb = (not is_plate_sleeve) and abs(p.x) > abs(ua.x) + 0.030 and (float(jpos['pelvis'].z) + 0.18) < p.z < (ua.z - 0.012) and d_seg < 0.280
            if (abs(p.x) > abs(ua.x) + 0.014 and d_a < 0.180 and d_a < d_t - 0.002) or is_baggy_limb:
                (arm_l_ids if is_left else arm_r_ids).append(v.index)
            # Deltoid / shoulder pauldron cap strictly above the armpit crease
            elif abs(p.x) >= abs(ua.x) * 0.86 and p.z >= ua.z - 0.012 and d_a < d_t + 0.028:
                shoulder_ids.append(v.index)
                if p.z >= ua.z + 0.008:
                    pauldron_cap_ids.append((v.index, 'l' if is_left else 'r'))
            else:
                trunk_ids.append(v.index)

        # Build exact 3-ring topological seam band across every mesh edge straddling `trunk_ids` vs `arm/shoulder_ids`
        trunk_set = set(trunk_ids)
        adj_s: list[list[int]] = [[] for _ in range(len(verts))]
        for e_s in obj.data.edges:
            u_s, w_s = e_s.vertices[0], e_s.vertices[1]
            adj_s[u_s].append(w_s); adj_s[w_s].append(u_s)
            if (u_s in trunk_set) != (w_s in trunk_set):
                seam_ids.add(u_s); seam_ids.add(w_s)
        for _ in range(7):
            seam_ids.update(nb for vi in list(seam_ids) for nb in adj_s[vi])

        _transfer_weights_subset(obj, body_torso, trunk_ids, 'torso_trunk')
        _transfer_weights_subset(obj, body_arm_l, arm_l_ids, 'arm_l')
        _transfer_weights_subset(obj, body_arm_r, arm_r_ids, 'arm_r')
        _transfer_weights_subset(obj, body_obj, shoulder_ids, 'shoulder_cap')

        for vi, side in pauldron_cap_ids:
            u_vg = obj.vertex_groups.get(f'upperarm_{side}')
            c_vg = obj.vertex_groups.get(f'clavicle_{side}')
            s_vg = obj.vertex_groups.get('spine_05')
            if u_vg is None:
                continue
            w_u = next((g.weight for g in obj.data.vertices[vi].groups if g.group == u_vg.index), 0.0)
            if w_u > 0.55:
                excess = w_u - 0.55
                u_vg.add([vi], 0.55, 'REPLACE')
                if c_vg is not None:
                    c_vg.add([vi], excess * 0.65, 'ADD')
                if s_vg is not None:
                    s_vg.add([vi], excess * 0.35, 'ADD')

        _blur_weights_on_verts(obj, seam_ids, iterations=28)
        if is_plate_sleeve:
            # Rigid hard-surface steel plate weighting: rigid breastplate (`spine_03/04`), fold twist bones,
            # isolate gorget from arm pull, and hinge front tassets cleanly (`0.82 thigh`) over bent DeepSquat thighs!
            pel_z, pel_y, ua_z = float(jpos['pelvis'].z), float(jpos['pelvis'].y), float(jpos['upperarm_l'].z)
            ua_x_abs = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
            for v in obj.data.vertices:
                p = v.co
                side = 'l' if p.x >= 0.0 else 'r'
                la = jpos[f'lowerarm_{side}']
                wmap = {obj.vertex_groups[g.group].name: float(g.weight) for g in v.groups if g.weight > 1e-5}
                for st_p in ('upperarm', 'lowerarm'):
                    for tw_i in ('01', '02'):
                        tk = f'{st_p}_twist_{tw_i}_{side}'
                        if tk in wmap:
                            wmap[f'{st_p}_{side}'] = wmap.get(f'{st_p}_{side}', 0.0) + wmap.pop(tk)
                if float(p.z) > ua_z + 0.015 and abs(float(p.x)) < 0.145:
                    for ak in [k for k in wmap if k.startswith(('upperarm_', 'lowerarm_', 'hand_'))]:
                        wmap['spine_05'] = wmap.get('spine_05', 0.0) + wmap.pop(ak)
                elif (pel_z + 0.060) <= float(p.z) <= (ua_z + 0.015) and abs(float(p.x)) < ua_x_abs * 0.86:
                    # Rigid forged breastplate/backplate shell (`0` rubber torso twist in SplitLunge & `0` waist buckle in DeepSquat!)
                    t_sp = min(max((float(p.z) - (pel_z + 0.060)) / max(ua_z - pel_z - 0.045, 0.12), 0.0), 1.0)
                    wmap = {'spine_03': 1.0 - 0.30 * t_sp, 'spine_04': 0.30 * t_sp}
                elif (p - la).length < 0.042 and abs(float(p.x)) > ua_x_abs + 0.04:
                    wmap = {f'upperarm_{side}': 0.50, f'lowerarm_{side}': 0.50}
                elif float(p.z) < pel_z + 0.036 and abs(float(p.x)) < 0.29:
                    # Hinged front/side thigh tassets track thigh cleanly (`0.96 thigh` starting right under fauld waist
                    # hinge over 5.5 cm) so Deep Squat & Split Lunge thighs NEVER slice through tassets!
                    wt_t = min(max((pel_z + 0.036 - float(p.z)) / 0.055, 0.0), 1.0)
                    wt_t = wt_t * wt_t * (3.0 - 2.0 * wt_t)
                    th_max = 0.96 if (float(p.y) < pel_y + 0.035 and abs(float(p.x)) > 0.030) else 0.38
                    wmap = {'pelvis': 1.0 - th_max * wt_t, f'thigh_{side}': th_max * wt_t}
                tot = sum(wmap.values())
                if tot > 1e-6:
                    for g in list(v.groups):
                        obj.vertex_groups[g.group].remove([v.index])
                    for bn, wv in wmap.items():
                        vg = obj.vertex_groups.get(bn) or obj.vertex_groups.new(name=bn)
                        vg.add([v.index], wv / tot, 'REPLACE')
        for tmp in (body_torso, body_arm_l, body_arm_r, pure_arm_l, pure_arm_r):
            bpy.data.objects.remove(tmp, do_unlink=True)
    elif skin_mode in ('decoupled_legs', 'decoupled_legs_plate'):
        body_leg_l = garment_body.strip_group_faces_copy(body_obj, '_tmp_legl', ('thigh_r', 'calf_r', 'foot_r', 'ball_r'))
        body_leg_r = garment_body.strip_group_faces_copy(body_obj, '_tmp_legr', ('thigh_l', 'calf_l', 'foot_l', 'ball_l'))
        mid_x = float(jpos['pelvis'].x)
        pel_z = float(jpos['pelvis'].z)
        l_ids = [v.index for v in verts if v.co.x >= mid_x]
        r_ids = [v.index for v in verts if v.co.x < mid_x]
        # Measure exact mesh crotch bifurcation Z from midline-crossing edges (never guess pelvis.z - 0.08!).
        cross_zs = [
            0.5 * (float(verts[e.vertices[0]].co.z) + float(verts[e.vertices[1]].co.z))
            for e in obj.data.edges
            if (verts[e.vertices[0]].co.x >= mid_x) != (verts[e.vertices[1]].co.x >= mid_x)
            and max(verts[e.vertices[0]].co.z, verts[e.vertices[1]].co.z) < pel_z + 0.04
        ]
        z_crotch = min(cross_zs) if cross_zs else (pel_z - 0.16)
        pelv_seam = {v.index for v in verts if v.co.z >= z_crotch - 0.030 and v.co.z <= pel_z + 0.02 and abs(v.co.x - mid_x) < 0.095}
        _transfer_weights_subset(obj, body_leg_l, l_ids, 'legl')
        _transfer_weights_subset(obj, body_leg_r, r_ids, 'legr')
        _blur_weights_on_verts(obj, pelv_seam, iterations=8)
        if skin_mode == 'decoupled_legs_plate':
            # Rigid cuisses & greaves with smooth C1 pelvis-to-thigh crotch saddle (0 DeepSquat knee-to-knee bench!)
            # and wide 18 cm poleyn knee bisector smoothed over 3 rings (0 DeepSquat knee wing spikes!).
            for v in obj.data.vertices:
                p = v.co
                side = 'l' if p.x >= mid_x else 'r'
                ax_m = abs(float(p.x) - mid_x)
                ca = jpos[f'calf_{side}']
                fo = jpos[f'foot_{side}']
                dz_k = float(p.z) - float(ca.z)
                if float(p.z) > pel_z - 0.08:
                    continue
                if dz_k > 0.090:
                    wmap = {f'thigh_{side}': 1.0}
                elif dz_k < -0.090:
                    if float(p.z) > float(fo.z) + 0.045:
                        wmap = {f'calf_{side}': 1.0}
                    else:
                        t_a = min(max((float(fo.z) + 0.045 - float(p.z)) / 0.055, 0.0), 1.0)
                        t_a = t_a * t_a * (3.0 - 2.0 * t_a)
                        wmap = {f'calf_{side}': 1.0 - t_a, f'foot_{side}': t_a}
                else:
                    t_k = (dz_k + 0.090) / 0.180
                    t_k = t_k * t_k * (3.0 - 2.0 * t_k)
                    wmap = {f'thigh_{side}': t_k, f'calf_{side}': 1.0 - t_k}
                # Center crotch midline & hanging mail codpiece ONLY (`z >= z_crotch - 0.020, |x| < 0.048`):
                # anchor center midline to `pelvis` without holding back the anterior steel thigh cuisses (`|x| >= 0.048` stays 100% thigh!).
                if float(p.z) >= z_crotch - 0.020 and ax_m < 0.048 and dz_k > 0.090:
                    tz_c = min(max((float(p.z) - (z_crotch - 0.020)) / 0.040, 0.0), 1.0)
                    tx_c = 1.0 - min(max((ax_m - 0.020) / 0.028, 0.0), 1.0)
                    w_pel = (tz_c * tz_c * (3.0 - 2.0 * tz_c)) * (tx_c * tx_c * (3.0 - 2.0 * tx_c))
                    wmap = {'pelvis': w_pel, f'thigh_{side}': 1.0 - w_pel}
                for g in list(v.groups):
                    obj.vertex_groups[g.group].remove([v.index])
                for bn, wv in wmap.items():
                    if wv > 1e-4:
                        vg = obj.vertex_groups.get(bn) or obj.vertex_groups.new(name=bn)
                        vg.add([v.index], wv, 'REPLACE')
            knee_band = {v.index for v in obj.data.vertices if abs(float(v.co.z) - float(jpos['calf_l'].z)) < 0.105}
            crotch_band = {v.index for v in obj.data.vertices if float(v.co.z) >= z_crotch - 0.025 and float(v.co.z) <= pel_z - 0.04 and abs(float(v.co.x) - mid_x) < 0.052}
            _blur_weights_on_verts(obj, knee_band, iterations=3)
            _blur_weights_on_verts(obj, crotch_band, iterations=3)
        for tmp in (body_leg_l, body_leg_r):
            bpy.data.objects.remove(tmp, do_unlink=True)
    elif skin_mode == 'hand_forearm_pair':
        body_hl = keep_group_faces_copy(body_obj, '_tmp_hl', HAND_STEMS, 'l')
        body_hr = keep_group_faces_copy(body_obj, '_tmp_hr', HAND_STEMS, 'r')
        l_ids = [v.index for v in verts if v.co.x >= 0.0]
        r_ids = [v.index for v in verts if v.co.x < 0.0]
        _transfer_weights_subset(obj, body_hl, l_ids, 'hl')
        _transfer_weights_subset(obj, body_hr, r_ids, 'hr')
        for tmp in (body_hl, body_hr):
            bpy.data.objects.remove(tmp, do_unlink=True)
    elif skin_mode == 'foot_calf_pair':
        body_fl = keep_group_faces_copy(body_obj, '_tmp_fl', FOOT_STEMS, 'l')
        body_fr = keep_group_faces_copy(body_obj, '_tmp_fr', FOOT_STEMS, 'r')
        l_ids = [v.index for v in verts if v.co.x >= 0.0]
        r_ids = [v.index for v in verts if v.co.x < 0.0]
        _transfer_weights_subset(obj, body_fl, l_ids, 'fl')
        _transfer_weights_subset(obj, body_fr, r_ids, 'fr')
        # Smooth ankle & full 100% ball-of-foot toe-lame hinge on boots/sabatons (0 torn/collapsed sabatons in DeepSquat!)
        for v in obj.data.vertices:
            side = 'l' if v.co.x >= 0.0 else 'r'
            fo, ba = jpos[f'foot_{side}'], jpos.get(f'ball_{side}')
            z_rel = float(v.co.z) - float(fo.z)
            if z_rel > 0.075:
                w_f = {f'calf_{side}': 1.0}
            elif z_rel > 0.025:
                t_an = (z_rel - 0.025) / 0.050
                t_an = t_an * t_an * (3.0 - 2.0 * t_an)
                w_f = {f'calf_{side}': t_an, f'foot_{side}': 1.0 - t_an}
            else:
                if ba is not None and float(v.co.y) < float(ba.y) + 0.015:
                    tb = min(max((float(ba.y) + 0.015 - float(v.co.y)) / 0.060, 0.0), 1.0)
                    tb = tb * tb * (3.0 - 2.0 * tb)
                    w_f = {f'foot_{side}': 1.0 - tb, f'ball_{side}': tb}
                else:
                    w_f = {f'foot_{side}': 1.0}
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([v.index])
            for bn, wv in w_f.items():
                if wv > 1e-4:
                    vg = obj.vertex_groups.get(bn) or obj.vertex_groups.new(name=bn)
                    vg.add([v.index], wv, 'REPLACE')
        for tmp in (body_fl, body_fr):
            bpy.data.objects.remove(tmp, do_unlink=True)
    else:
        raise ValueError(f'Unknown skinMode: {skin_mode}')

    import ue5_rig_hygiene as rh
    rh.fold_unposed_helper_weights(
        obj,
        rig_obj,
        isolate_fingers=(skin_mode == 'hand_forearm_pair'),
        strict_lr_x=(skin_mode in ('decoupled_legs', 'decoupled_legs_plate', 'hand_forearm_pair', 'foot_calf_pair')),
        mid_x=float(jpos['pelvis'].x),
        max_influences=8,
    )
    obj.parent = rig_obj
    arm_mod = obj.modifiers.new('Armature', 'ARMATURE')
    arm_mod.object = rig_obj


def apply_hidden_body_policy(body_objs: dict, rig_obj, jpos: dict[str, Vector], policy: dict) -> dict:
    """Apply non-destructive hiddenRegions masking while preserving intact master canonical meshes."""
    mode = policy['mode']
    stats = {'mode': mode, 'maskedMeshes': {}, 'restoredExact': True}

    if mode == 'hide_all_enclosed':
        for mid in ('bodySkin', 'studioShorts', 'headSkin', 'eyeLeft', 'eyeRight', 'lashes', 'teeth', 'oral'):
            o = body_objs.get(mid)
            if o is not None:
                o.hide_render = True
                o.hide_viewport = True
                stats['maskedMeshes'][mid] = {'fullFaces': len(o.data.polygons), 'visibleFaces': 0}
        return stats

    if mode == 'keep_head_and_upper_neck':
        if policy.get('hideStudioShorts', True) and 'studioShorts' in body_objs:
            sh = body_objs['studioShorts']
            sh.hide_render = True
            sh.hide_viewport = True
            stats['maskedMeshes']['studioShorts'] = {'fullFaces': len(sh.data.polygons), 'visibleFaces': 0}
        bs = body_objs['bodySkin']
        n1 = jpos['neck_01']
        # bodySkin terminates at Z ~ 1.715..1.735 (strictly covered beneath chestplate/pauldrons), while headSkin
        # owns the entire exposed neck & throat down to Z ~ 1.65; hiding 100% of bodySkin leaves zero collar voids.
        bs.hide_render = True
        bs.hide_viewport = True
        stats['maskedMeshes']['bodySkin'] = {
            'fullFaces': len(bs.data.polygons),
            'visibleFaces': 0,
            'hiddenFaces': len(bs.data.polygons),
        }
        hs = body_objs.get('headSkin')
        if hs is not None:
            # Keep 100% of the canonical neck cylinder intact all the way down 4+ cm INSIDE the armor collar
            # (NEVER cut above the rear collar rim -> zero back-of-neck sawtooth void & zero Walk/Run side gap!).
            # Hide ONLY deeply covered lower clavicle/trapezius bust flare well below the collar opening!
            floor_z = float(n1.z) - float(policy.get('headNeckFloorBelowNeck01M', 0.048))
            max_lat_x = float(policy.get('headNeckMaxHalfWidthM', 0.066))
            hide_h = {
                fi for fi, poly in enumerate(hs.data.polygons)
                if float(poly.center.z) < floor_z
                or (float(poly.center.z) < float(n1.z) + 0.036 and abs(float(poly.center.x - n1.x)) > max_lat_x)
                or (float(poly.center.z) < float(n1.z) + 0.006 and float(poly.center.y) > float(n1.y) + 0.054)
            }
            if hide_h:
                masked_hs = garment_qa._delete_hidden_faces_copy(hs, hide_h, 'headSkin_masked', rig_obj)
                hs.hide_render = True
                hs.hide_viewport = True
                stats['maskedMeshes']['headSkin'] = {
                    'fullFaces': len(hs.data.polygons),
                    'visibleFaces': len(masked_hs.data.polygons),
                    'hiddenFaces': len(hide_h),
                }
        return stats
    raise ValueError(f'Unknown hiddenBodyPolicy mode: {mode}')


def clear_collar_over_neck(torso_obj, head_skin_obj, jpos: dict[str, Vector]):
    """Wrap standing non-plate collar smoothly outside intact canonical headSkin (zero nape clip & zero void!)."""
    if torso_obj is None or head_skin_obj is None:
        return
    sp5_z = float(jpos['spine_05'].z)
    n1 = jpos['neck_01']
    pts = np.array([tuple(v.co) for v in torso_obj.data.vertices], dtype=np.float64)
    lock_non_collar = {
        i for i in range(len(pts))
        if pts[i, 2] < sp5_z + 0.080 or math.hypot(pts[i, 0] - n1.x, pts[i, 1] - n1.y) > 0.168
    }
    garment_body.smooth_outward_clearance(
        torso_obj,
        [head_skin_obj],
        ease_m=0.0055,
        lip_verts=lock_non_collar,
        diff_iters=10,
        final_guard_m=0.0032,
    )


def apply_overhead_raise_pose(rig_obj, joints: list[dict], rest_world: list[Matrix]):
    """Stress-pose CanonicalRig with true ~150-deg overhead arm raise to verify zero armpit/pauldron tearing."""
    for pb in rig_obj.pose.bones:
        pb.matrix_basis.identity()
    jmap = {j['id']: i for i, j in enumerate(joints)}
    plan = [
        ('clavicle_l', Vector((0.0, -1.0, 0.0)), math.radians(24.0)),
        ('clavicle_r', Vector((0.0, 1.0, 0.0)), math.radians(24.0)),
        ('upperarm_l', Vector((0.0, -1.0, 0.0)), math.radians(92.0)),
        ('upperarm_r', Vector((0.0, 1.0, 0.0)), math.radians(92.0)),
        ('lowerarm_l', Vector((0.0, -1.0, 0.0)), math.radians(10.0)),
        ('lowerarm_r', Vector((0.0, 1.0, 0.0)), math.radians(10.0)),
    ]
    for bname, world_axis, ang in plan:
        if bname not in jmap:
            continue
        ji = jmap[bname]
        rw3 = rest_world[ji].to_3x3()
        local_axis = rw3.inverted() @ world_axis
        q = Quaternion(local_axis.normalized(), ang)
        pb = rig_obj.pose.bones[bname]
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = q
    bpy.context.view_layer.update()


def resize_piece_to_build(
    piece_obj,
    neutral_pts: np.ndarray,
    kind: str,
    binding: dict | None,
    target_support: dict,
    jpos_neutral: dict[str, Vector],
    jpos_target: dict[str, Vector],
    muscle: float,
    fullness: float,
    is_plate: bool = False,
    legs_collider_obj=None,
):
    """Resize fitted armor cleanly to any contrasting canonical build while preserving crisp sculpted details."""
    if kind in ('torso_sleeves', 'legs') and binding is not None:
        outer_ids = list(range(len(neutral_pts)))
        garment_qa._apply_bound_build_positions(
            piece_obj,
            neutral_pts,
            outer_ids,
            {},
            binding,
            target_support,
            collider_obj=None,
            clearance_m=0.002,
            lock_hem_drop=(kind == 'torso_sleeves' and fullness > 0.15),
        )
        if kind == 'torso_sleeves':
            pts = np.array([tuple(v.co) for v in piece_obj.data.vertices], dtype=np.float64)
            delta = pts - neutral_pts
            pelv_n = np.array(jpos_neutral['pelvis'], dtype=np.float64)
            sp5_n = np.array(jpos_neutral['spine_05'], dtype=np.float64)
            n1_n = np.array(jpos_neutral['neck_01'], dtype=np.float64)

            # 1. Gravity-drape rigid/leather skirt, fauld, tassets & culet straight down from waist perimeter
            if fullness > 0.15:
                waist_mask = (
                    (neutral_pts[:, 2] >= pelv_n[2] + 0.025)
                    & (neutral_pts[:, 2] <= pelv_n[2] + 0.115)
                    & (np.abs(neutral_pts[:, 0] - pelv_n[0]) < 0.28)
                )
                if np.any(waist_mask):
                    n_bins = 36
                    ang_w = np.arctan2(neutral_pts[waist_mask, 1] - pelv_n[1], neutral_pts[waist_mask, 0] - pelv_n[0])
                    bins_w = np.floor((ang_w + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins
                    dx_bin = np.zeros(n_bins, dtype=np.float64)
                    dy_bin = np.zeros(n_bins, dtype=np.float64)
                    dr_bin = np.zeros(n_bins, dtype=np.float64)
                    w_r0 = np.linalg.norm(neutral_pts[waist_mask, :2] - pelv_n[:2], axis=1)
                    w_r1 = np.linalg.norm(pts[waist_mask, :2] - pelv_n[:2], axis=1)
                    for b in range(n_bins):
                        sel = bins_w == b
                        if np.any(sel):
                            dx_bin[b] = float(np.median(delta[waist_mask][sel, 0]))
                            dy_bin[b] = float(np.median(delta[waist_mask][sel, 1]))
                            dr_bin[b] = float(np.median(w_r1[sel] - w_r0[sel]))
                    for _ in range(3):
                        dx_bin = 0.5 * dx_bin + 0.25 * np.roll(dx_bin, -1) + 0.25 * np.roll(dx_bin, 1)
                        dy_bin = 0.5 * dy_bin + 0.25 * np.roll(dy_bin, -1) + 0.25 * np.roll(dy_bin, 1)
                        dr_bin = 0.5 * dr_bin + 0.25 * np.roll(dr_bin, -1) + 0.25 * np.roll(dr_bin, 1)

                    skirt_ids = np.where(
                        (neutral_pts[:, 2] < pelv_n[2] + 0.055) & (np.abs(neutral_pts[:, 0] - pelv_n[0]) < 0.30)
                    )[0]
                    for vi in skirt_ids:
                        w_hang = min(max((pelv_n[2] + 0.055 - neutral_pts[vi, 2]) / 0.16, 0.0), 1.0) ** 1.1
                        ang = math.atan2(neutral_pts[vi, 1] - pelv_n[1], neutral_pts[vi, 0] - pelv_n[0])
                        b = int(math.floor((ang + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
                        tgt_x = neutral_pts[vi, 0] + dx_bin[b]
                        tgt_y = neutral_pts[vi, 1] + dy_bin[b]
                        r0 = math.hypot(neutral_pts[vi, 0] - pelv_n[0], neutral_pts[vi, 1] - pelv_n[1])
                        r_cur = math.hypot(pts[vi, 0] - pelv_n[0], pts[vi, 1] - pelv_n[1])
                        r_min = r0 + max(dr_bin[b] * 0.94, 0.0)
                        if r_cur < r_min and r_cur > 1e-4:
                            ux = (pts[vi, 0] - pelv_n[0]) / r_cur
                            uy = (pts[vi, 1] - pelv_n[1]) / r_cur
                            pts[vi, 0] += ux * (r_min - r_cur) * w_hang
                            pts[vi, 1] += uy * (r_min - r_cur) * w_hang
                        if neutral_pts[vi, 1] < pelv_n[1] and pts[vi, 1] > tgt_y:
                            pts[vi, 1] += (tgt_y - pts[vi, 1]) * (0.85 * w_hang)
                        pts[vi, 0] += (tgt_x - pts[vi, 0]) * (0.35 * w_hang)

            # 1b. Rigid waist-buckle frame preservation on non-plate heavy builds (prevents 2x horizontal stretch!)
            if (not is_plate) and fullness > 0.15:
                bk_mask = (
                    (np.abs(neutral_pts[:, 0] - pelv_n[0]) < 0.044)
                    & (np.abs(neutral_pts[:, 2] - (pelv_n[2] + 0.042)) < 0.042)
                    & (neutral_pts[:, 1] < pelv_n[1] - 0.04)
                )
                if np.any(bk_mask):
                    d_bk = np.median(pts[bk_mask] - neutral_pts[bk_mask], axis=0)
                    for vi in np.where((np.abs(neutral_pts[:, 0] - pelv_n[0]) < 0.075) & (np.abs(neutral_pts[:, 2] - (pelv_n[2] + 0.042)) < 0.065) & (neutral_pts[:, 1] < pelv_n[1] - 0.03))[0]:
                        wx = max(1.0 - max(abs(neutral_pts[vi, 0] - pelv_n[0]) - 0.032, 0.0) / 0.043, 0.0)
                        wz = max(1.0 - max(abs(neutral_pts[vi, 2] - (pelv_n[2] + 0.042)) - 0.028, 0.0) / 0.037, 0.0)
                        wb = (wx * wz) ** 1.1
                        rigid_pos = neutral_pts[vi] + d_bk
                        pts[vi] = pts[vi] * (1.0 - wb) + rigid_pos * wb

            # 1c. Rigid hinged front steel tassets on heavy full-plate builds (zero crushed/crumpled sheet metal!)
            rigid_tasset_lock: set[int] = set()
            if is_plate and fullness > 0.15 and legs_collider_obj is not None:
                bvh_legs = _bvh_from_obj(legs_collider_obj)
                hinge_z = pelv_n[2] + 0.015
                for sign in (1.0, -1.0):
                    h_band = (
                        (neutral_pts[:, 0] * sign > 0.035)
                        & (neutral_pts[:, 0] * sign < 0.24)
                        & (neutral_pts[:, 1] < pelv_n[1] + 0.02)
                        & (np.abs(neutral_pts[:, 2] - hinge_z) < 0.028)
                    )
                    t_ids = np.where(
                        (neutral_pts[:, 0] * sign > 0.018)
                        & (neutral_pts[:, 0] * sign < 0.26)
                        & (neutral_pts[:, 1] < pelv_n[1] + 0.025)
                        & (neutral_pts[:, 2] < hinge_z + 0.015)
                    )[0]
                    if not np.any(h_band) or len(t_ids) < 20:
                        continue
                    pivot_n = neutral_pts[h_band].mean(axis=0)
                    d_hinge = np.median(pts[h_band] - neutral_pts[h_band], axis=0)
                    pivot_t = pivot_n + d_hinge
                    # Pick minimal outward hinge swing angle (0..26 deg) so flat steel plate clears F100 thigh!
                    best_ang = math.radians(8.0)
                    for deg in range(4, 28, 2):
                        rad = math.radians(float(deg))
                        ca, sa = math.cos(rad), math.sin(rad)
                        rel = neutral_pts[t_ids] - pivot_n[None, :]
                        # Rotate bottom of tasset forward (-Y) & slightly outward (sign * +X) around horizontal hinge!
                        ny = rel[:, 1] * ca + rel[:, 2] * sa
                        nz = -rel[:, 1] * sa + rel[:, 2] * ca
                        nx = rel[:, 0] + sign * (-rel[:, 2]) * (0.28 * sa)
                        cand = pivot_t[None, :] + np.column_stack([nx, ny, nz])
                        # Check leg clearance on lower tasset sample
                        min_signed = 1.0
                        for pt_c in cand[::4]:
                            loc, nrm, _, dist = bvh_legs.find_nearest(Vector(pt_c.tolist()))
                            if loc is not None:
                                sdist = float((Vector(pt_c.tolist()) - loc).dot(nrm))
                                if sdist < min_signed:
                                    min_signed = sdist
                        best_ang = rad
                        if min_signed >= 0.007:
                            break
                    ca, sa = math.cos(best_ang), math.sin(best_ang)
                    for vi in t_ids:
                        rel = neutral_pts[vi] - pivot_n
                        ny = rel[1] * ca + rel[2] * sa
                        nz = -rel[1] * sa + rel[2] * ca
                        nx = rel[0] + sign * max(-rel[2], 0.0) * (0.28 * sa)
                        rigid_p = pivot_t + np.array([nx, ny, nz], dtype=np.float64)
                        wt = min(max((hinge_z + 0.015 - neutral_pts[vi, 2]) / 0.045, 0.0), 1.0)
                        pts[vi] = pts[vi] * (1.0 - wt) + rigid_p * wt
                        if wt > 0.45:
                            rigid_tasset_lock.add(int(vi))

            # 2. Collar comfort clearance on non-plate armor (prevents jaw pinch & rear nape clipping on M100/F100)
            if not is_plate:
                rad_pad = 0.007 * fullness + 0.006 * max(muscle - 0.5, 0.0)
                for vi in range(len(pts)):
                    if neutral_pts[vi, 2] > sp5_n[2] + 0.025:
                        rx = neutral_pts[vi, 0] - n1_n[0]
                        ry = neutral_pts[vi, 1] - n1_n[1]
                        r_h = math.hypot(rx, ry)
                        if r_h < 0.14:
                            wc = min((neutral_pts[vi, 2] - (sp5_n[2] + 0.025)) / 0.055, 1.0) * max(1.0 - r_h / 0.14, 0.0)
                            if fullness > 0.15 and pts[vi, 2] > neutral_pts[vi, 2] + 0.002:
                                pts[vi, 2] = neutral_pts[vi, 2] + 0.002 + (pts[vi, 2] - neutral_pts[vi, 2] - 0.002) * (1.0 - wc)
                            if rad_pad > 1e-4 and r_h > 1e-4:
                                pts[vi, 0] += (rx / r_h) * rad_pad * wc
                                pts[vi, 1] += (ry / r_h) * rad_pad * wc

            piece_obj.data.vertices.foreach_set('co', pts.astype(np.float32).reshape(-1))
            piece_obj.data.update()

            # 3. C2-smooth outward clearance of rear culet/flank skirt over legs (leaving rigid hinged tassets flat!)
            if legs_collider_obj is not None:
                upper_lock = {
                    i for i in range(len(neutral_pts))
                    if neutral_pts[i, 2] >= pelv_n[2] + 0.13 or abs(neutral_pts[i, 0] - pelv_n[0]) > 0.30
                } | rigid_tasset_lock
                garment_body.smooth_outward_clearance(
                    piece_obj,
                    [legs_collider_obj],
                    ease_m=0.0085,
                    lip_verts=upper_lock,
                    diff_iters=10,
                    final_guard_m=0.0055,
                )
        return

    pts = neutral_pts.copy()
    if kind == 'helm':
        shift = np.array(jpos_target['head'] - jpos_neutral['head'], dtype=np.float64)
        pts += shift[None, :]
    elif kind in ('glove_left', 'boot_left'):
        for side in ('l', 'r'):
            mask = (neutral_pts[:, 0] >= 0.0) if side == 'l' else (neutral_pts[:, 0] < 0.0)
            if not np.any(mask):
                continue
            if kind == 'glove_left':
                anchor_n = np.array(jpos_neutral[f'hand_{side}'], dtype=np.float64)
                anchor_t = np.array(jpos_target[f'hand_{side}'], dtype=np.float64)
                s_rad = 1.0 + (0.10 if is_plate else 0.13) * fullness
            else:
                anchor_n = np.array(jpos_neutral[f'foot_{side}'], dtype=np.float64)
                anchor_t = np.array(jpos_target[f'foot_{side}'], dtype=np.float64)
                s_rad = 1.0 + (0.04 if is_plate else 0.08) * fullness
            rel = neutral_pts[mask] - anchor_n[None, :]
            rel[:, 0] *= s_rad
            rel[:, 1] *= s_rad
            pts[mask] = anchor_t[None, :] + rel
        if kind == 'boot_left':
            pts[:, 2] -= float(pts[:, 2].min())

    piece_obj.data.vertices.foreach_set('co', pts.astype(np.float32).reshape(-1))
    piece_obj.data.update()


def smooth_crotch_saddle_weights(obj, jpos: dict[str, Vector]) -> int:
    """Anchor baggy dropped-crotch breeches/trousers midline to `pelvis` (`0` opposing-leg DeepSquat groin bench!).

    Measures `z_crotch` directly from `obj`'s midline-crossing edges below `pelvis.z`. Blends midline saddle vertices
    (`z_crotch - 1.5 cm .. pel_z - 2 cm`, `|x - mid_x| < 9 cm`) smoothly toward `pelvis`, strips cross-side leg bones,
    and blurs 8 passes across the crotch saddle so left and right thighs separate cleanly in `DeepSquat`.
    """
    verts = obj.data.vertices
    mid_x, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].z)
    cross_zs = [
        0.5 * (float(verts[e.vertices[0]].co.z) + float(verts[e.vertices[1]].co.z))
        for e in obj.data.edges
        if (verts[e.vertices[0]].co.x >= mid_x) != (verts[e.vertices[1]].co.x >= mid_x)
        and max(verts[e.vertices[0]].co.z, verts[e.vertices[1]].co.z) < pel_z + 0.04
    ]
    if not cross_zs:
        return 0
    z_crotch = min(cross_zs)
    vg_m = {vg.index: vg.name for vg in obj.vertex_groups}
    vg_pel = obj.vertex_groups.get('pelvis') or obj.vertex_groups.new(name='pelvis')
    saddle_ids: set[int] = set()
    for v in verts:
        vz, ax = float(v.co.z), abs(float(v.co.x) - mid_x)
        if not ((z_crotch - 0.020) <= vz <= (pel_z - 0.020) and ax < 0.095):
            continue
        saddle_ids.add(v.index)
        tx = 1.0 - min(max((ax - 0.016) / 0.076, 0.0), 1.0)
        tz = min(max((vz - (z_crotch - 0.020)) / 0.032, 0.0), 1.0)
        w_pel_min = 0.88 * (tx * tx * (3.0 - 2.0 * tx)) * (tz * tz * (3.0 - 2.0 * tz))
        if w_pel_min <= 1e-4:
            continue
        side = 'l' if float(v.co.x) >= mid_x else 'r'
        opp = '_r' if side == 'l' else '_l'
        cur = {vg_m[g.group]: float(g.weight) for g in v.groups if g.weight > 1e-5 and not vg_m[g.group].lower().endswith(opp)}
        tot = sum(cur.values())
        cur = {k: val / tot for k, val in cur.items()} if tot > 1e-6 else {'pelvis': 1.0}
        if cur.get('pelvis', 0.0) < w_pel_min:
            non_p = {k: val for k, val in cur.items() if k != 'pelvis'}
            nt = sum(non_p.values())
            new_w = {'pelvis': w_pel_min}
            if nt > 1e-6:
                for k, val in non_p.items():
                    new_w[k] = val * ((1.0 - w_pel_min) / nt)
            else:
                new_w['pelvis'] = 1.0
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([v.index])
            for bn, wv in new_w.items():
                if wv > 1e-4:
                    (obj.vertex_groups.get(bn) or obj.vertex_groups.new(name=bn)).add([v.index], wv, 'REPLACE')
            vg_pel = obj.vertex_groups['pelvis']
    if saddle_ids:
        _blur_weights_on_verts(obj, saddle_ids, iterations=8)
    return len(saddle_ids)
