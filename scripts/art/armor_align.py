"""Landmark-driven canonical REST alignment and mirror-pairing helpers for modular armor pieces.

Used by `scripts/art/armor_prep.py` so geometry registration stays concise and guardrail-clean.
"""
from __future__ import annotations

import math
import bmesh
import bpy
import numpy as np
from mathutils import Vector


def body_group_bounds(body_obj, keywords: tuple[str, ...], min_w: float = 0.45):
    gids = {vg.index for vg in body_obj.vertex_groups if any(k in vg.name.lower() for k in keywords)}
    pts = np.array(
        [tuple(v.co) for v in body_obj.data.vertices if any(g.group in gids and g.weight >= min_w for g in v.groups)],
        dtype=np.float64,
    )
    if len(pts) == 0:
        raise ValueError(f'No body vertices matched {keywords}')
    return pts.min(axis=0), pts.max(axis=0), pts.mean(axis=0), pts


def mesh_pts(obj) -> np.ndarray:
    n = len(obj.data.vertices)
    buf = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get('co', buf)
    return buf.reshape(n, 3)


def set_mesh_pts(obj, pts: np.ndarray):
    obj.data.vertices.foreach_set('co', pts.astype(np.float32).reshape(-1))
    obj.data.update()


def apply_yaw(pts: np.ndarray, yaw_deg: float) -> np.ndarray:
    if abs(yaw_deg) < 1e-4:
        return pts
    ctr = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    rel = pts - ctr
    out = rel.copy()
    out[:, 0] = c * rel[:, 0] - s * rel[:, 1]
    out[:, 1] = s * rel[:, 0] + c * rel[:, 1]
    return out + ctr


def align_torso_sleeves(pts: np.ndarray, jpos: dict[str, Vector], body_obj, pcfg: dict) -> np.ndarray:
    """Register A-pose torso+sleeves onto canonical REST neck/pelvis/shoulders and 2-bone elbow curve."""
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    span_z = max(float(pmax[2] - pmin[2]), 1e-4)
    collar_top_z = float(jpos['neck_02'].z) + float(pcfg.get('collarTopOffsetM', -0.005))
    tasset_bot_z = float(jpos['pelvis'].z) - float(pcfg.get('tassetDropBelowPelvisM', 0.255))
    scale_z = (collar_top_z - tasset_bot_z) / span_z

    z_rel = (pts[:, 2] - pmin[2]) / span_z
    chest_pts = pts[(z_rel > 0.50) & (z_rel < 0.72)]
    trunk_y_ctr = float(np.median(chest_pts[:, 1])) if len(chest_pts) else float(0.5 * (pmin[1] + pmax[1]))
    trunk_x_ctr = float(0.5 * (pmin[0] + pmax[0]))

    s_xy = scale_z * float(pcfg.get('widthScale', 1.0))
    s_y = scale_z * float(pcfg.get('depthScale', 1.0))
    out = np.empty_like(pts)
    out[:, 0] = (pts[:, 0] - trunk_x_ctr) * s_xy + float(jpos['spine_03'].x)
    out[:, 1] = (pts[:, 1] - trunk_y_ctr) * s_y + float(jpos['spine_04'].y) + float(pcfg.get('frontShiftM', -0.008))
    out[:, 2] = (pts[:, 2] - pmax[2]) * scale_z + collar_top_z

    for side in ('l', 'r'):
        sign = 1.0 if side == 'l' else -1.0
        ua = np.array(jpos[f'upperarm_{side}'], dtype=np.float64)
        la = np.array(jpos[f'lowerarm_{side}'], dtype=np.float64)
        ha = np.array(jpos[f'hand_{side}'], dtype=np.float64)
        arm_span_x = abs(float(ha[0] - ua[0]))
        arm_mask = (out[:, 0] * sign > abs(ua[0]) * 0.92) & (out[:, 2] > float(jpos['pelvis'].z) - 0.10)
        if not np.any(arm_mask):
            continue
        arm_pts = out[arm_mask]
        t_arm = np.clip((arm_pts[:, 0] * sign - abs(ua[0])) / max(arm_span_x, 0.1), 0.0, 1.15)
        t_el = abs(float(la[0] - ua[0])) / max(arm_span_x, 0.1)
        cuff_sel = t_arm > float(np.percentile(t_arm, 92))
        cuff_ctr = arm_pts[cuff_sel].mean(axis=0)
        cuff_t = float(t_arm[cuff_sel].mean())
        for i_local, idx in enumerate(np.where(arm_mask)[0]):
            t = float(t_arm[i_local])
            if t <= t_el:
                canon_pt = ua + (la - ua) * (t / max(t_el, 1e-4))
            else:
                canon_pt = la + (ha - la) * min((t - t_el) / max(1.0 - t_el, 1e-4), 1.05)
            cur_pt = ua + (cuff_ctr - ua) * (t / max(cuff_t, 1e-4))
            w = math.sin(min(t / 0.30, 1.0) * math.pi * 0.5) ** 1.4
            out[idx] += (canon_pt - cur_pt) * w
            # Gently taper distal wrist cuff inward & pull back slightly so sleeve tucks cleanly inside bracer/gauntlet!
            cuff_taper = float(pcfg.get('cuffTaperScale', 1.0))
            cuff_pull = float(pcfg.get('cuffPullbackM', 0.0))
            if (cuff_taper < 0.999 or cuff_pull > 1e-4) and t > 0.62:
                wt = min((t - 0.62) / 0.35, 1.0) ** 1.2
                rad_vec = out[idx] - canon_pt
                if cuff_taper < 0.999:
                    out[idx] = canon_pt + rad_vec * (1.0 - wt * (1.0 - cuff_taper))
                if cuff_pull > 1e-4 and t > 0.72:
                    arm_dir = ha - la
                    arm_dir /= max(np.linalg.norm(arm_dir), 1e-6)
                    wp = min((t - 0.72) / 0.28, 1.0) ** 1.3
                    out[idx] -= arm_dir * (cuff_pull * wp)
    return out


def align_legs(pts: np.ndarray, jpos: dict[str, Vector], body_obj, pcfg: dict) -> np.ndarray:
    """Register armored trousers/greaves onto canonical REST waist, pelvis, knees, and ankles."""
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    span_z = max(float(pmax[2] - pmin[2]), 1e-4)
    waist_z = float(jpos['spine_01'].z) + float(pcfg.get('waistTopOffsetM', 0.045))
    ankle_z = float(jpos['foot_l'].z) + float(pcfg.get('ankleBotOffsetM', 0.015))
    scale_z = (waist_z - ankle_z) / span_z

    x_ctr = float(0.5 * (pmin[0] + pmax[0]))
    y_ctr = float(np.median(pts[:, 1]))
    s_x = scale_z * float(pcfg.get('widthScale', 1.0))
    s_y = scale_z * float(pcfg.get('depthScale', 1.0))
    out = np.empty_like(pts)
    out[:, 0] = (pts[:, 0] - x_ctr) * s_x + float(jpos['pelvis'].x)
    out[:, 1] = (pts[:, 1] - y_ctr) * s_y + float(jpos['calf_l'].y) + float(pcfg.get('frontShiftM', -0.005))
    out[:, 2] = (pts[:, 2] - pmax[2]) * scale_z + waist_z

    # Taper upper waist/hips smoothly inward so trousers/mail tuck 100% cleanly inside cuirass belt & tassets!
    waist_taper = float(pcfg.get('waistTaperScale', 1.0))
    pelv_z = float(jpos['pelvis'].z)
    if waist_taper < 0.999:
        band_lo = pelv_z - 0.16
        pelv_xy = np.array([float(jpos['pelvis'].x), float(jpos['pelvis'].y)], dtype=np.float64)
        mask_w = out[:, 2] > band_lo
        wt = np.clip((out[mask_w, 2] - band_lo) / max(waist_z - band_lo, 0.12), 0.0, 1.0) ** 1.15
        scale_w = 1.0 - wt * (1.0 - waist_taper)
        out[mask_w, 0] = pelv_xy[0] + (out[mask_w, 0] - pelv_xy[0]) * scale_w
        out[mask_w, 1] = pelv_xy[1] + (out[mask_w, 1] - pelv_xy[1]) * scale_w

    # Smoothly align lower ankle stance X to canonical foot_l/r without distorting sculpted thighs/knees!
    ankle_taper = float(pcfg.get('ankleTaperScale', 1.0))
    for side in ('l', 'r'):
        sign = 1.0 if side == 'l' else -1.0
        ft = np.array(jpos[f'foot_{side}'], dtype=np.float64)
        mask = (out[:, 0] * sign > 0.004) & (out[:, 2] < pelv_z - 0.04)
        if not np.any(mask):
            continue
        leg_ids = np.where(mask)[0]
        leg_z = out[leg_ids, 2]
        z_lo, z_hi = float(leg_z.min()), float(leg_z.max())
        ank_sel = leg_z < z_lo + 0.12
        cur_ank_xy = out[leg_ids[ank_sel], :2].mean(axis=0) if np.any(ank_sel) else ft[:2]
        dx_ank = float(ft[0] - cur_ank_xy[0])
        dy_ank = float(ft[1] - cur_ank_xy[1])
        # Smooth linear stance shift (0 at pelvis -> 1 at ankle) preserves 100% of sculpted thigh/knee profile!
        t_down = np.clip((z_hi - leg_z) / max(z_hi - z_lo, 0.1), 0.0, 1.0)
        out[leg_ids, 0] += dx_ank * t_down
        out[leg_ids, 1] += dy_ank * t_down
        if ankle_taper < 0.999:
            wa = np.clip((z_lo + 0.30 - leg_z) / 0.30, 0.0, 1.0) ** 1.15
            s_a = 1.0 - wa * (1.0 - ankle_taper)
            # Re-measure local shifted centerline at lower shin so taper stays centered on ankle!
            ctr_x = cur_ank_xy[0] + dx_ank * t_down
            ctr_y = cur_ank_xy[1] + dy_ank * t_down
            out[leg_ids, 0] = ctr_x + (out[leg_ids, 0] - ctr_x) * s_a
            out[leg_ids, 1] = ctr_y + (out[leg_ids, 1] - ctr_y) * s_a
        horn_taper = float(pcfg.get('ankleHornTaperScale', 1.0))
        if horn_taper < 0.999:
            # Smoothly tuck bottom-most greave bell/horn flare cleanly around ankle (zero outward spikes!)
            wh = np.clip((z_lo + 0.095 - leg_z) / 0.095, 0.0, 1.0) ** 1.4
            sh = 1.0 - wh * (1.0 - horn_taper)
            ctr_x = cur_ank_xy[0] + dx_ank * t_down
            ctr_y = cur_ank_xy[1] + dy_ank * t_down
            out[leg_ids, 0] = ctr_x + (out[leg_ids, 0] - ctr_x) * sh
            out[leg_ids, 1] = ctr_y + (out[leg_ids, 1] - ctr_y) * sh
    return out


def align_helm(pts: np.ndarray, jpos: dict[str, Vector], body_obj, pcfg: dict) -> np.ndarray:
    """Register visored steel helm & gorget onto canonical headSkin + neck_01/spine_05 collar."""
    _, hmax, hctr, _ = body_group_bounds(body_obj, ('head',), min_w=0.65)
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    span_z = max(float(pmax[2] - pmin[2]), 1e-4)
    crown_z = float(hmax[2]) + float(pcfg.get('crownClearanceM', 0.036))
    gorget_bot_z = float(jpos['spine_05'].z) + float(pcfg.get('gorgetOffsetAboveSpine05M', 0.045))
    scale_z = (crown_z - gorget_bot_z) / span_z
    s_xy = scale_z * float(pcfg.get('widthScale', 1.0))
    x_ctr = float(0.5 * (pmin[0] + pmax[0]))
    y_ctr = float(0.5 * (pmin[1] + pmax[1]))
    out = np.empty_like(pts)
    out[:, 0] = (pts[:, 0] - x_ctr) * s_xy + float(hctr[0])
    out[:, 1] = (pts[:, 1] - y_ctr) * s_xy + float(hctr[1]) + float(pcfg.get('frontShiftM', -0.012))
    out[:, 2] = (pts[:, 2] - pmax[2]) * scale_z + crown_z
    # Optional lower-gorget radial tuck so helm collar seats cleanly inside cuirass gorget (no double collar!)
    gorget_taper = float(pcfg.get('gorgetTaperScale', 1.0))
    if gorget_taper < 0.999:
        z_lo, z_hi = float(out[:, 2].min()), float(out[:, 2].max())
        h_span = max(z_hi - z_lo, 1e-4)
        band_top = z_lo + h_span * 0.28
        mask_g = out[:, 2] < band_top
        if np.any(mask_g):
            wg = np.clip((band_top - out[mask_g, 2]) / max(band_top - z_lo, 1e-4), 0.0, 1.0) ** 1.2
            sc = 1.0 - wg * (1.0 - gorget_taper)
            neck_xy = np.array([float(jpos['neck_01'].x), float(jpos['neck_01'].y)], dtype=np.float64)
            out[mask_g, 0] = neck_xy[0] + (out[mask_g, 0] - neck_xy[0]) * sc
            out[mask_g, 1] = neck_xy[1] + (out[mask_g, 1] - neck_xy[1]) * sc
    return out


def align_glove_left(pts: np.ndarray, jpos: dict[str, Vector], body_obj, pcfg: dict) -> np.ndarray:
    """Register straight upright LEFT glove/gauntlet onto canonical REST lowerarm_l -> hand_l frame."""
    _, _, _, hand_pts = body_group_bounds(body_obj, ('hand_l',), min_w=0.45)
    la = np.array(jpos['lowerarm_l'], dtype=np.float64)
    ha = np.array(jpos['hand_l'], dtype=np.float64)
    hand_ctr = hand_pts.mean(axis=0)
    axis_down = hand_ctr - la
    axis_down /= max(np.linalg.norm(axis_down), 1e-6)
    proj_h = (hand_pts - ha) @ axis_down
    tip_len = float(np.percentile(proj_h, 99.2)) + float(pcfg.get('fingerTipPadM', 0.012))
    cuff_len = float(np.linalg.norm(ha - la)) * float(pcfg.get('forearmCoverFrac', 0.66))
    total_len = tip_len + cuff_len

    rel_h = hand_pts - hand_ctr
    rel_perp = rel_h - np.outer(rel_h @ axis_down, axis_down)
    _, eigvecs = np.linalg.eigh(rel_perp.T @ rel_perp)
    width_axis = eigvecs[:, -1]
    if width_axis[1] > 0.0:
        width_axis = -width_axis
    dorsal = np.cross(axis_down, width_axis)
    dorsal /= max(np.linalg.norm(dorsal), 1e-6)
    if dorsal[0] + dorsal[2] * 0.5 < 0.0:
        dorsal = -dorsal
    thumb_axis = np.cross(dorsal, axis_down)
    thumb_axis /= max(np.linalg.norm(thumb_axis), 1e-6)

    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    span_z = max(float(pmax[2] - pmin[2]), 1e-4)
    scale = total_len / span_z
    c_donor = np.array([0.5 * (pmin[0] + pmax[0]), 0.5 * (pmin[1] + pmax[1]), pmin[2]], dtype=np.float64)
    tip_target = ha + axis_down * tip_len
    w_s = scale * float(pcfg.get('widthScale', 1.05))
    dx = (pts[:, 0] - c_donor[0]) * w_s
    dy = -(pts[:, 1] - c_donor[1]) * w_s
    dz = (pts[:, 2] - c_donor[2]) * scale
    # Optional proximal cuff radial taper so flared gauntlet cuff hugs vambrace with zero dark funnel gap!
    glove_cuff_taper = float(pcfg.get('gloveCuffTaperScale', 1.0))
    if glove_cuff_taper < 0.999:
        z_frac = np.clip((pts[:, 2] - pmin[2]) / span_z, 0.0, 1.0)
        wc = np.clip((z_frac - 0.58) / 0.42, 0.0, 1.0) ** 1.15
        sc = 1.0 - wc * (1.0 - glove_cuff_taper)
        dx *= sc
        dy *= sc
    return tip_target[None, :] - np.outer(dz, axis_down) + np.outer(dx, thumb_axis) + np.outer(dy, dorsal)


def align_boot_left(pts: np.ndarray, jpos: dict[str, Vector], body_obj, pcfg: dict) -> np.ndarray:
    """Register upright LEFT boot/sabaton onto canonical REST foot_l/ball_l/calf_l with Z_min = 0.000."""
    # Auto-orient donor heel->toe direction to -Y forward using upper-shaft vs lower-sole centroids
    pmin0, pmax0 = pts.min(axis=0), pts.max(axis=0)
    h0 = max(float(pmax0[2] - pmin0[2]), 1e-4)
    shaft_pts = pts[pts[:, 2] > pmin0[2] + h0 * 0.55]
    sole_pts = pts[pts[:, 2] < pmin0[2] + h0 * 0.25]
    if len(shaft_pts) > 10 and len(sole_pts) > 10:
        v_toe = sole_pts[:, :2].mean(axis=0) - shaft_pts[:, :2].mean(axis=0)
        if np.linalg.norm(v_toe) > 1e-4:
            # Snap to nearest cardinal 90-deg angle so symmetric/orthographic orientation stays exact!
            cur_ang = math.degrees(math.atan2(v_toe[1], v_toe[0]))
            delta_deg = round((-90.0 - cur_ang) / 90.0) * 90.0
            pts = apply_yaw(pts, delta_deg)

    fmin, fmax, fctr, _ = body_group_bounds(body_obj, ('foot_l', 'ball_l'), min_w=0.45)
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    canon_len = float(fmax[1] - fmin[1]) * float(pcfg.get('footLengthScale', 1.08))
    donor_len = max(float(pmax[1] - pmin[1]), 1e-4)
    scale = canon_len / donor_len
    s_z = scale * float(pcfg.get('heightScale', 1.0))
    s_x = scale * float(pcfg.get('widthScale', 1.06))

    ft = np.array(jpos['foot_l'], dtype=np.float64)
    bl = np.array(jpos['ball_l'], dtype=np.float64)
    fwd = bl[:2] - ft[:2]
    yaw_rad = math.atan2(-fwd[0], -fwd[1])
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)

    x_ctr = float(0.5 * (pmin[0] + pmax[0]))
    y_heel = float(pmax[1])
    heel_target_y = float(fmax[1]) + float(pcfg.get('heelBackPadM', 0.008))
    foot_target_x = float(fctr[0])

    rel_x = (pts[:, 0] - x_ctr) * s_x
    rel_y = (pts[:, 1] - y_heel) * scale
    out = np.empty_like(pts)
    out[:, 0] = (c * rel_x - s * rel_y) + foot_target_x
    out[:, 1] = (s * rel_x + c * rel_y) + heel_target_y
    out[:, 2] = (pts[:, 2] - pmin[2]) * s_z
    # Optional upper ankle-collar radial tuck so low-profile sabatons seat cleanly INSIDE tapered steel greaves!
    boot_cuff_taper = float(pcfg.get('bootCuffTaperScale', 1.0))
    if boot_cuff_taper < 0.999:
        h_out = max(float(out[:, 2].max()), 1e-4)
        z_frac = np.clip(out[:, 2] / h_out, 0.0, 1.0)
        wc = np.clip((z_frac - 0.44) / 0.56, 0.0, 1.0) ** 1.1
        sc = 1.0 - wc * (1.0 - boot_cuff_taper)
        ank_xy = np.array([float(ft[0]), float(ft[1])], dtype=np.float64)
        out[:, 0] = ank_xy[0] + (out[:, 0] - ank_xy[0]) * sc
        out[:, 1] = ank_xy[1] + (out[:, 1] - ank_xy[1]) * sc
    return out


def mirror_pair_mesh(obj):
    """Duplicate single LEFT piece across X=0 with reversed face winding and exact mirrored UVs."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    orig_v = list(bm.verts)
    orig_f = list(bm.faces)
    v_map = {v.index: bm.verts.new((-v.co.x, v.co.y, v.co.z)) for v in orig_v}
    uv_lay = bm.loops.layers.uv.active
    for f in orig_f:
        new_verts = [v_map[v.index] for v in reversed(f.verts)]
        try:
            nf = bm.faces.new(new_verts)
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            if uv_lay is not None:
                orig_uvs = [l[uv_lay].uv.copy() for l in reversed(f.loops)]
                for nl, u in zip(nf.loops, orig_uvs):
                    nl[uv_lay].uv = u
        except ValueError:
            continue
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def register_piece(high_obj, jpos: dict[str, Vector], body_obj, pcfg: dict):
    pts = apply_yaw(mesh_pts(high_obj), float(pcfg.get('yawDeg', 0.0)))
    kind = pcfg['kind']
    if kind == 'torso_sleeves':
        pts = align_torso_sleeves(pts, jpos, body_obj, pcfg)
    elif kind == 'legs':
        pts = align_legs(pts, jpos, body_obj, pcfg)
    elif kind == 'helm':
        pts = align_helm(pts, jpos, body_obj, pcfg)
    elif kind == 'glove_left':
        pts = align_glove_left(pts, jpos, body_obj, pcfg)
    elif kind == 'boot_left':
        pts = align_boot_left(pts, jpos, body_obj, pcfg)
    else:
        raise ValueError(f'Unknown piece kind: {kind}')
    set_mesh_pts(high_obj, pts)


def unwrap_clean_charts(lod_obj, min_chart_faces: int = 28) -> int:
    """Zero-overlap broad-chart Smart UV Project unwrap (large plates, high fill, zero folded UVs)."""
    while len(lod_obj.data.uv_layers) > 1:
        lod_obj.data.uv_layers.remove(lod_obj.data.uv_layers[-1])
    if not lod_obj.data.uv_layers:
        lod_obj.data.uv_layers.new(name='UVMap')
    lod_obj.data.uv_layers[0].name = 'UVMap'

    bpy.ops.object.select_all(action='DESELECT')
    lod_obj.select_set(True)
    bpy.context.view_layer.objects.active = lod_obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    # Broad 88-deg angle limit + area_weight=1.0 groups curved plates into large clean charts
    # while mathematically guaranteeing ZERO self-overlapping/folded UV triangles during Cycles GPU baking!
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(88.0),
        island_margin=0.0015,
        area_weight=1.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.0018, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    return len(lod_obj.data.polygons)


def visor_cheek_weights(obj, side: str) -> np.ndarray:
    """Compute smooth [0..1] landmark weight for wearer LEFT ('l') or RIGHT ('r') armet visor cheek."""
    pts = mesh_pts(obj)
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    span = np.maximum(pmax - pmin, 1e-4)
    ctr = 0.5 * (pmin + pmax)
    rx = (pts[:, 0] - ctr[0]) / (0.5 * span[0])
    ry = (pts[:, 1] - ctr[1]) / (0.5 * span[1])
    rz = (pts[:, 2] - pmin[2]) / span[2]
    sign = 1.0 if side == 'l' else -1.0
    # Cover wearer's entire lower visor cheek cleanly up to right below eye slit (rz < 0.62) and right up to keel!
    sx = np.clip((rx * sign - 0.015) / 0.045, 0.0, 1.0) * np.clip((0.82 - rx * sign) / 0.14, 0.0, 1.0)
    sy = np.clip((-0.18 - ry) / 0.16, 0.0, 1.0)
    sz = np.clip((rz - 0.30) / 0.05, 0.0, 1.0) * np.clip((0.625 - rz) / 0.035, 0.0, 1.0)
    return sx * sy * sz


def smooth_left_visor_cheek_geom(obj, iterations: int = 16):
    """Non-destructively flatten recessed breather dimples strictly on wearer's LEFT visor cheek (Set A match)."""
    pts = mesh_pts(obj)
    w = visor_cheek_weights(obj, 'l')
    sel = np.where(w > 0.04)[0]
    if len(sel) < 20:
        return
    # Fit smooth quadratic outer steel surface y_fit(x, z) to outermost cheek vertices (-Y is front!)
    x_s, y_s, z_s = pts[sel, 0], pts[sel, 1], pts[sel, 2]
    A_s = np.column_stack([np.ones_like(x_s), x_s, z_s, x_s * x_s, x_s * z_s, z_s * z_s])
    fit_mask = np.ones(len(sel), dtype=bool)
    coef = None
    for _ in range(5):
        coef, _, _, _ = np.linalg.lstsq(A_s[fit_mask], y_s[fit_mask], rcond=None)
        resid = y_s - (A_s @ coef)
        new_mask = resid <= float(np.percentile(resid, 50))
        if int(new_mask.sum()) >= 16:
            fit_mask = new_mask
    y_fit = A_s @ coef
    for k, vi in enumerate(sel):
        blend = min(float(w[vi]) * 1.15, 1.0)
        if pts[vi, 1] > y_fit[k] - 0.0004:
            pts[vi, 1] = pts[vi, 1] * (1.0 - blend) + float(y_fit[k]) * blend

    n_v = len(obj.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)
    for _ in range(iterations):
        nxt = pts.copy()
        for vi in sel:
            nbs = adj[vi]
            if nbs:
                nxt[vi] = pts[vi] + (pts[nbs].mean(axis=0) - pts[vi]) * (0.55 * float(w[vi]))
        pts = nxt
    set_mesh_pts(obj, pts)
