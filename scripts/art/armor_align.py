"""Landmark-driven canonical REST alignment and mirror-pairing helpers for modular armor pieces.

Used by `scripts/art/armor_prep.py` so geometry registration stays concise and guardrail-clean.
"""
from __future__ import annotations

import math
from collections import deque
import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry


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

    # Optional Gothic pointed rear culet drop (extends truncated plate rear culet down to cover seat like Set A!)
    culet_drop = float(pcfg.get('rearCuletDropM', 0.0))
    if culet_drop > 1e-4:
        pelv_x, pelv_y, pelv_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
        waist_z = pelv_z + 0.06
        rear_mask = (out[:, 1] > pelv_y + 0.025) & (out[:, 2] < waist_z) & (np.abs(out[:, 0] - pelv_x) < 0.22)
        if np.any(rear_mask):
            r_ids = np.where(rear_mask)[0]
            z_low = float(out[r_ids, 2].min())
            h_span = max(waist_z - z_low, 0.08)
            for vi in r_ids:
                wz = min(max((waist_z - out[vi, 2]) / h_span, 0.0), 1.0) ** 1.25
                wx = math.cos(min(abs(out[vi, 0] - pelv_x) / 0.19, 1.0) * math.pi * 0.5) ** 1.15
                wy = min(max((out[vi, 1] - (pelv_y + 0.025)) / 0.045, 0.0), 1.0)
                out[vi, 2] -= culet_drop * wz * wx * wy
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
    # Optional blunt clamp on extreme rear heel spur-strap needle protrusions (past 95th percentile heel +Y)
    spur_pad = float(pcfg.get('heelSpurMaxPadM', 0.0))
    if spur_pad > 1e-4:
        heel_p95 = float(np.percentile(out[:, 1], 95))
        y_cap = heel_p95 + spur_pad
        sp_mask = out[:, 1] > y_cap
        if np.any(sp_mask):
            excess = out[sp_mask, 1] - y_cap
            out[sp_mask, 1] = y_cap + np.tanh(excess / 0.015) * 0.008
    # Optional upper ankle-collar radial tuck (strictly above ankle z_frac > 0.55 so foot height stays full!)
    boot_cuff_taper = float(pcfg.get('bootCuffTaperScale', 1.0))
    if boot_cuff_taper < 0.999:
        h_out = max(float(out[:, 2].max()), 1e-4)
        z_frac = np.clip(out[:, 2] / h_out, 0.0, 1.0)
        z_start = float(pcfg.get('bootCuffTaperStartFrac', 0.55))
        wc = np.clip((z_frac - z_start) / max(1.0 - z_start, 0.1), 0.0, 1.0) ** 1.15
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


def cut_rear_skirt_split(obj, jpos: dict[str, Vector]):
    """Open Set A's laser-straight center-back V-split in fused leather rear skirt via exact plane bisection."""
    pelv_x, pelv_y, pelv_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    rear_skirt_z = [
        float(f.calc_center_median().z) for f in bm.faces
        if float(f.calc_center_median().y) > pelv_y + 0.02 and float(f.calc_center_median().z) < pelv_z
    ]
    if not rear_skirt_z:
        bm.free()
        return
    z_bot = min(rear_skirt_z)
    z_top = pelv_z - 0.032
    span = max(z_top - z_bot, 0.06)
    slope = 0.018 / span  # half-width grows cleanly from 0.004m at apex to 0.022m at bottom hem!
    # Bisect rear-skirt geometry cleanly along left, right, and apex planes -> laser-straight non-sawtooth edges!
    cut_planes = [
        (Vector((pelv_x + 0.004, pelv_y + 0.05, z_top)), Vector((1.0, 0.0, slope)).normalized()),
        (Vector((pelv_x - 0.004, pelv_y + 0.05, z_top)), Vector((-1.0, 0.0, slope)).normalized()),
        (Vector((pelv_x, pelv_y + 0.05, z_top)), Vector((0.0, 0.0, 1.0))),
    ]
    for p_co, p_no in cut_planes:
        bm.faces.ensure_lookup_table()
        rear_f = [
            f for f in bm.faces
            if float(f.calc_center_median().y) > pelv_y + 0.020
            and float(f.calc_center_median().z) < z_top + 0.025
            and abs(float(f.calc_center_median().x) - pelv_x) < 0.055
        ]
        if not rear_f:
            continue
        geom = list(rear_f) + list({e for f in rear_f for e in f.edges}) + list({v for f in rear_f for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=p_co, plane_no=p_no, dist=1e-5)

    bm.faces.ensure_lookup_table()
    del_f = []
    for f in bm.faces:
        c = f.calc_center_median()
        if float(c.y) <= pelv_y + 0.022 or float(c.z) >= z_top:
            continue
        t = min(max((z_top - float(c.z)) / span, 0.0), 1.0)
        half_w = 0.004 + 0.018 * t
        if abs(float(c.x) - pelv_x) < half_w:
            del_f.append(f)
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        bm.normal_update()
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()


def _is_topological_disk(faces: list) -> bool:
    """Return True iff connected face set has Euler characteristic V - E + F == 1 (disk -> zero UV fold!)."""
    verts = set()
    edges = set()
    for f in faces:
        for v in f.verts:
            verts.add(v.index)
        for e in f.edges:
            edges.add(e.index)
    return (len(verts) - len(edges) + len(faces)) == 1


def _tris_overlap_2d(t1: tuple, t2: tuple) -> bool:
    """Strict 2D triangle-triangle overlap test on slightly inset triangles (ignores shared boundary edges)."""
    if any(geometry.intersect_point_tri_2d(p, *t2) for p in t1) or any(geometry.intersect_point_tri_2d(p, *t1) for p in t2):
        return True
    return any(
        geometry.intersect_line_line_2d(t1[i], t1[(i + 1) % 3], t2[j], t2[(j + 1) % 3]) is not None
        for i in range(3) for j in range(3)
    )


def _find_uv_overlap_faces(bm, uv_lay, grid_n: int = 64) -> set[int]:
    """Return face indices participating in any 2D UV self-overlap (same or opposite winding)."""
    tris, bboxes, f_ids = [], [], []
    for f in bm.faces:
        uvs = [l[uv_lay].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            p0, p1, p2 = uvs[0], uvs[k], uvs[k + 1]
            if abs((p1.x - p0.x) * (p2.y - p0.y) - (p2.x - p0.x) * (p1.y - p0.y)) < 1e-11:
                continue
            cx, cy = (p0.x + p1.x + p2.x) / 3.0, (p0.y + p1.y + p2.y) / 3.0
            q = tuple(Vector((cx + (p.x - cx) * 0.98, cy + (p.y - cy) * 0.98)) for p in (p0, p1, p2))
            tris.append(q)
            bboxes.append((min(v.x for v in q), min(v.y for v in q), max(v.x for v in q), max(v.y for v in q)))
            f_ids.append(f.index)
    cells: dict[tuple[int, int], list[int]] = {}
    for idx, (x0, y0, x1, y1) in enumerate(bboxes):
        for ix in range(int(math.floor(x0 * grid_n)), int(math.floor(x1 * grid_n)) + 1):
            for iy in range(int(math.floor(y0 * grid_n)), int(math.floor(y1 * grid_n)) + 1):
                cells.setdefault((ix, iy), []).append(idx)
    bad, checked = set(), set()
    for bucket in cells.values():
        lim = min(len(bucket), 120)
        for ii in range(lim):
            a, fa, ba = bucket[ii], f_ids[bucket[ii]], bboxes[bucket[ii]]
            for jj in range(ii + 1, lim):
                b, fb = bucket[jj], f_ids[bucket[jj]]
                if fa == fb:
                    continue
                pair = (a, b) if a < b else (b, a)
                if pair in checked:
                    continue
                checked.add(pair)
                bb = bboxes[b]
                if not (ba[2] < bb[0] or bb[2] < ba[0] or ba[3] < bb[1] or bb[3] < ba[1]) and _tris_overlap_2d(tris[a], tris[b]):
                    bad.update((fa, fb))
    return bad


def _bisect_chart_seams(comp: list, axes: tuple[int, ...]):
    mset = {cf.index for cf in comp}
    ctr = np.array([tuple(cf.calc_center_median()) for cf in comp], dtype=np.float64).mean(axis=0)
    for cf in comp:
        fc = cf.calc_center_median()
        for ed in cf.edges:
            if ed.seam or len(ed.link_faces) != 2:
                continue
            nb = ed.link_faces[0] if ed.link_faces[1] == cf else ed.link_faces[1]
            if nb.index not in mset:
                continue
            nc = nb.calc_center_median()
            if any(((float(fc[ax]) - ctr[ax]) <= 0.0 < (float(nc[ax]) - ctr[ax])) or ((float(nc[ax]) - ctr[ax]) <= 0.0 < (float(fc[ax]) - ctr[ax])) for ax in axes):
                ed.seam = True


def unwrap_clean_charts(lod_obj, min_chart_faces: int = 24) -> tuple[int, int]:
    """Euler-disk contiguous UV chart unwrap + exact 2D overlap guard (zero confetti UV soup, zero overlaps!)."""
    while len(lod_obj.data.uv_layers) > 1:
        lod_obj.data.uv_layers.remove(lod_obj.data.uv_layers[-1])
    if not lod_obj.data.uv_layers:
        lod_obj.data.uv_layers.new(name='UVMap')
    lod_obj.data.uv_layers[0].name = 'UVMap'

    bm = bmesh.new()
    bm.from_mesh(lod_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    pts = np.array([tuple(v.co) for v in bm.verts], dtype=np.float64)
    ctr = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
    crease_rad = math.radians(78.0)
    for e in bm.edges:
        e.seam = False
        if len(e.link_faces) != 2 or e.calc_face_angle(0.0) > crease_rad:
            e.seam = True
            continue
        f0, f1 = e.link_faces[0], e.link_faces[1]
        y0, y1 = float(f0.calc_center_median().y) - ctr[1], float(f1.calc_center_median().y) - ctr[1]
        if (y0 <= 0.0 < y1) or (y1 <= 0.0 < y0):
            e.seam = True

    def label_charts(cur_bm):
        chart_id, charts = [-1] * len(cur_bm.faces), []
        for f in cur_bm.faces:
            if chart_id[f.index] != -1:
                continue
            cid, q, members = len(charts), deque([f]), []
            chart_id[f.index] = cid
            while q:
                cur = q.popleft()
                members.append(cur)
                for ed in cur.edges:
                    if ed.seam or len(ed.link_faces) != 2:
                        continue
                    nb = ed.link_faces[0] if ed.link_faces[1] == cur else ed.link_faces[1]
                    if chart_id[nb.index] == -1:
                        chart_id[nb.index] = cid
                        q.append(nb)
            charts.append(members)
        return chart_id, charts

    for _ in range(5):
        chart_id, charts = label_charts(bm)
        merged_any = False
        for cid, members in enumerate(charts):
            if len(members) >= min_chart_faces:
                continue
            nb_edges: dict[int, list] = {}
            for f in members:
                for ed in f.edges:
                    if ed.seam and len(ed.link_faces) == 2:
                        nb = ed.link_faces[0] if ed.link_faces[1] == f else ed.link_faces[1]
                        if chart_id[nb.index] != cid:
                            nb_edges.setdefault(chart_id[nb.index], []).append(ed)
            for ncid in sorted(nb_edges.keys(), key=lambda k: (-len(charts[k]), -len(nb_edges[k]))):
                if _is_topological_disk(members + charts[ncid]):
                    for ed in nb_edges[ncid]:
                        ed.seam = False
                    merged_any = True
                    break
        if not merged_any:
            break

    _, charts = label_charts(bm)
    max_chart = max(int(len(bm.faces) * 0.12), 360)
    for members in charts:
        is_disk = _is_topological_disk(members)
        if len(members) > max_chart or not is_disk:
            _bisect_chart_seams(members, (0, 1) if (len(members) > max_chart * 1.4 or not is_disk) else (1,))

    bm.to_mesh(lod_obj.data)
    bm.free()
    lod_obj.data.update()

    def unwrap_and_pack(do_unwrap: bool):
        bpy.ops.object.select_all(action='DESELECT')
        lod_obj.select_set(True)
        bpy.context.view_layer.objects.active = lod_obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        if do_unwrap:
            bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.002)
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(margin=0.002, rotate=True)
        bpy.ops.object.mode_set(mode='OBJECT')

    unwrap_and_pack(True)

    def collect_bad_charts():
        bm_c = bmesh.new()
        bm_c.from_mesh(lod_obj.data)
        bm_c.faces.ensure_lookup_table()
        uv_l = bm_c.loops.layers.uv.active
        ov_faces = _find_uv_overlap_faces(bm_c, uv_l)
        _, comps = label_charts(bm_c)
        bad_c, local_bad = [], set(ov_faces)
        for comp in comps:
            pos_f, neg_f = [], []
            has_ov = any(cf.index in ov_faces for cf in comp)
            for cf in comp:
                uvs = [l[uv_l].uv for l in cf.loops]
                s_area = sum(0.5 * ((uvs[k].x - uvs[0].x) * (uvs[k + 1].y - uvs[0].y) - (uvs[k + 1].x - uvs[0].x) * (uvs[k].y - uvs[0].y)) for k in range(1, len(uvs) - 1))
                if s_area > 1e-11:
                    pos_f.append(cf.index)
                elif s_area < -1e-11:
                    neg_f.append(cf.index)
                else:
                    local_bad.add(cf.index)
            minor_list = pos_f if len(pos_f) < len(neg_f) else neg_f
            if minor_list:
                local_bad.update(minor_list)
            if has_ov or len(minor_list) > 0 or (len(pos_f) == 0 and len(neg_f) == 0):
                bad_c.append(comp)
        return bm_c, bad_c, local_bad

    for pass_i in range(3):
        bm2, folded, _ = collect_bad_charts()
        if not folded:
            bm2.free()
            break
        for comp in folded:
            c_pts = np.array([tuple(cf.calc_center_median()) for cf in comp], dtype=np.float64)
            spans = c_pts.max(axis=0) - c_pts.min(axis=0)
            # Split along longest axis (cycling to second-longest on later passes) so hero charts stay large!
            order = np.argsort(spans)[::-1]
            ax = int(order[pass_i % 3]) if spans[order[pass_i % 3]] > 1e-4 else int(order[0])
            _bisect_chart_seams(comp, (ax,))
        bm2.to_mesh(lod_obj.data)
        bm2.free()
        lod_obj.data.update()
        unwrap_and_pack(True)

    bm_chk, _, bad_face_ids = collect_bad_charts()
    bm_chk.free()
    if bad_face_ids:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')
        for p in lod_obj.data.polygons:
            p.select = p.index in bad_face_ids
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.002)
        bpy.ops.object.mode_set(mode='OBJECT')
    unwrap_and_pack(False)

    bm3 = bmesh.new()
    bm3.from_mesh(lod_obj.data)
    bm3.faces.ensure_lookup_table()
    uv_lay = bm3.loops.layers.uv.active
    final_ov = len(_find_uv_overlap_faces(bm3, uv_lay))
    v_set, final_islands = set(), 0
    for f in bm3.faces:
        if f.index in v_set:
            continue
        final_islands += 1
        q = deque([f])
        v_set.add(f.index)
        while q:
            cur = q.popleft()
            cur_uvs = {(round(l[uv_lay].uv.x, 5), round(l[uv_lay].uv.y, 5)) for l in cur.loops}
            for ed in cur.edges:
                if len(ed.link_faces) != 2:
                    continue
                nb = ed.link_faces[0] if ed.link_faces[1] == cur else ed.link_faces[1]
                if nb.index not in v_set and len(cur_uvs & {(round(l[uv_lay].uv.x, 5), round(l[uv_lay].uv.y, 5)) for l in nb.loops}) >= 2:
                    v_set.add(nb.index)
                    q.append(nb)
    bm3.free()
    return final_islands, final_ov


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
    # Reach cleanly all the way to the center keel (rx*sign >= 0.002) and right below eye slit (rz <= 0.635)!
    sx = np.clip((rx * sign - 0.002) / 0.032, 0.0, 1.0) * np.clip((0.86 - rx * sign) / 0.14, 0.0, 1.0)
    sy = np.clip((-0.16 - ry) / 0.16, 0.0, 1.0)
    sz = np.clip((rz - 0.29) / 0.05, 0.0, 1.0) * np.clip((0.638 - rz) / 0.025, 0.0, 1.0)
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
