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


def body_group_bounds(body_obj, keywords: tuple[str, ...], min_w: float = 0.45, suffix: str | None = None):
    gids = {
        vg.index
        for vg in body_obj.vertex_groups
        if any(k in vg.name.lower() for k in keywords)
        and (suffix is None or vg.name.lower().endswith(suffix))
    }
    pts = np.array(
        [tuple(v.co) for v in body_obj.data.vertices if any(g.group in gids and g.weight >= min_w for g in v.groups)],
        dtype=np.float64,
    )
    if len(pts) == 0:
        raise ValueError(f'No body vertices matched {keywords} (suffix={suffix})')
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
    chest_pts = pts[(z_rel > 0.50) & (z_rel < 0.78) & (np.abs(pts[:, 0] - 0.5 * (pmin[0] + pmax[0])) < 0.22 * span_z)]
    if len(chest_pts) < 20:
        chest_pts = pts[(z_rel > 0.50) & (z_rel < 0.72)]
    trunk_y_ctr = float(0.5 * (chest_pts[:, 1].min() + chest_pts[:, 1].max())) if len(chest_pts) else float(0.5 * (pmin[1] + pmax[1]))
    donor_chest_y_span = max(float(chest_pts[:, 1].max() - chest_pts[:, 1].min()), 0.14) if len(chest_pts) else 0.24
    trunk_x_ctr = float(0.5 * (pmin[0] + pmax[0]))

    # Measure ACTUAL `body_obj` ribcage/back Y center & depth (`spine_03..spine_05`, `|x| < 0.18`) so armor
    # encloses BOTH chest and upper back cleanly with >= 14 mm clearance on any stature/posture!
    bpts = mesh_pts(body_obj)
    b_ch = bpts[(bpts[:, 2] >= float(jpos['spine_02'].z)) & (bpts[:, 2] <= float(jpos['neck_01'].z) - 0.04) & (np.abs(bpts[:, 0] - float(jpos['spine_03'].x)) < 0.18)]
    if len(b_ch) >= 20:
        body_y_min = float(np.percentile(b_ch[:, 1], 1))
        body_y_max = float(np.percentile(b_ch[:, 1], 99))
        body_y_ctr = 0.5 * (body_y_min + body_y_max)
        min_sy = ((body_y_max - body_y_min) + 0.032) / donor_chest_y_span
    else:
        body_y_ctr = float(jpos['spine_04'].y)
        min_sy = scale_z

    s_xy = scale_z * float(pcfg.get('widthScale', 1.0))
    s_y = max(scale_z * float(pcfg.get('depthScale', 1.0)), min_sy)
    out = np.empty_like(pts)
    out[:, 0] = (pts[:, 0] - trunk_x_ctr) * s_xy + float(jpos['spine_03'].x)
    out[:, 1] = (pts[:, 1] - trunk_y_ctr) * s_y + body_y_ctr + float(pcfg.get('frontShiftM', 0.0))
    out[:, 2] = (pts[:, 2] - pmax[2]) * scale_z + collar_top_z

    for side in ('l', 'r'):
        sign = 1.0 if side == 'l' else -1.0
        ua = np.array(jpos[f'upperarm_{side}'], dtype=np.float64)
        la = np.array(jpos[f'lowerarm_{side}'], dtype=np.float64)
        ha = np.array(jpos[f'hand_{side}'], dtype=np.float64)
        if pcfg.get('pivotSleeves', False):
            # Smooth rigid 3D shoulder-pivot raise strictly on the sleeve cylinder (NEVER grabbing hips or skirt hem!).
            # 1) Measure cuff direction strictly from distal forearm points (`|x| > 1.55 * |ua.x|`, well outside torso/skirt).
            cuff_cand = (out[:, 0] * sign > abs(ua[0]) * 1.55)
            if not np.any(cuff_cand):
                continue
            cand_pts = out[cuff_cand]
            rad_c = cand_pts[:, 0] * sign - abs(ua[0])
            cuff_ctr = cand_pts[rad_c > float(np.percentile(rad_c, 92))].mean(axis=0)
            v_cur = cuff_ctr - ua
            v_tgt = (ha - ua) * float(pcfg.get('sleeveLenFrac', 0.95))
            lc, lt = max(float(np.linalg.norm(v_cur)), 1e-4), max(float(np.linalg.norm(v_tgt)), 1e-4)
            u_cur, u_tgt = v_cur / lc, v_tgt / lt
            # 2) Select ONLY true sleeve vertices inside the cylindrical sleeve corridor around `ua -> cuff_ctr`
            #    (perp_dist < 0.145 m & proj > -0.025 m -> includes 100% of wrist cuff while excluding hips & skirt hem!).
            rel_all = out - ua[None, :]
            proj_all = rel_all @ u_cur
            clamped_proj = np.clip(proj_all, 0.0, lc * 1.25)
            perp_all = np.linalg.norm(rel_all - np.outer(clamped_proj, u_cur), axis=1)
            arm_mask = (
                (out[:, 0] * sign > abs(ua[0]) * 0.92)
                & (proj_all > -0.025)
                & (perp_all < float(pcfg.get('sleeveMaxRadiusM', 0.145)))
            )
            if not np.any(arm_mask):
                continue
            arm_ids = np.where(arm_mask)[0]
            axis = np.cross(u_cur, u_tgt)
            an = float(np.linalg.norm(axis))
            ang_full = math.acos(max(-1.0, min(1.0, float(np.dot(u_cur, u_tgt))))) if an > 1e-6 else 0.0
            ax_u = axis / an if an > 1e-6 else np.array([0.0, 1.0, 0.0], dtype=np.float64)
            s_len = float(np.clip(lt / lc, 0.85, 1.15))
            for idx in arm_ids:
                rel = out[idx] - ua
                proj = float(np.dot(rel, u_cur))
                t_a = min(max((out[idx, 0] * sign - abs(ua[0]) * 0.92) / max(abs(ua[0]) * 0.45, 0.07), 0.0), 1.0)
                w = t_a * t_a * (3.0 - 2.0 * t_a)
                rel_s = rel + u_cur * (max(proj, 0.0) * (s_len - 1.0) * w)
                th = ang_full * w
                ct, st = math.cos(th), math.sin(th)
                rot = rel_s * ct + np.cross(ax_u, rel_s) * st + ax_u * float(np.dot(ax_u, rel_s)) * (1.0 - ct)
                # Subtle elbow bend matching canonical 2-bone elbow curve
                t_el_p = min(max(float(np.dot(rot, u_tgt)) / lt, 0.0), 1.05)
                el_proj = ua + u_tgt * (t_el_p * lt)
                t_el_f = float(np.linalg.norm(la - ua)) / max(float(np.linalg.norm(la - ua)) + float(np.linalg.norm(ha - la)), 1e-4)
                canon_pt = (ua + (la - ua) * (t_el_p / max(t_el_f, 1e-4))) if t_el_p <= t_el_f else (la + (ha - la) * min((t_el_p - t_el_f) / max(1.0 - t_el_f, 1e-4), 1.05))
                out[idx] = ua + rot + (canon_pt - el_proj) * (w * 0.85)
            continue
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

    # Optional cleanup for `p01_legs`: remove Meshy's phantom horizontal square buttock skirt-slab shelf
    # (`+6.1 cm` behind glutes!) and expand/smooth the recessed pitted rear knee hollow onto clean cylindrical mail!
    bpts = mesh_pts(body_obj)
    if pcfg.get('removeButtockShelf', False):
        z_gl_lo = pelv_z - 0.28
        z_gl_hi = waist_z + 0.02
        # Build smooth per-Z-slice body back Y profile (`99th percentile +Y`)
        z_bins = np.linspace(z_gl_lo, z_gl_hi, 24)
        by_prof = np.zeros(len(z_bins), dtype=np.float64)
        for bi, zb in enumerate(z_bins):
            bm_s = (bpts[:, 2] >= zb - 0.022) & (bpts[:, 2] <= zb + 0.022) & (np.abs(bpts[:, 0] - float(jpos['pelvis'].x)) < 0.20)
            by_prof[bi] = float(np.percentile(bpts[bm_s, 1], 99)) if np.any(bm_s) else float(jpos['pelvis'].y) + 0.09
        for _ in range(3):
            by_prof[1:-1] = 0.25 * by_prof[:-2] + 0.50 * by_prof[1:-1] + 0.25 * by_prof[2:]
        m_sh = (out[:, 2] >= z_gl_lo) & (out[:, 2] <= z_gl_hi) & (out[:, 1] > float(jpos['pelvis'].y) + 0.015)
        if np.any(m_sh):
            idx_s = np.where(m_sh)[0]
            body_back_z = np.interp(out[idx_s, 2], z_bins, by_prof)
            wz_sh = np.clip((out[idx_s, 2] - z_gl_lo) / 0.065, 0.0, 1.0)
            y_cap = body_back_z + 0.014
            over = np.maximum(out[idx_s, 1] - y_cap, 0.0)
            out[idx_s, 1] -= over * wz_sh

    if pcfg.get('cleanKneeBacks', False):
        calf_z = float(jpos['calf_l'].z)
        z_kn_lo, z_kn_hi = calf_z - 0.095, calf_z + 0.095
        for side in ('l', 'r'):
            sign = 1.0 if side == 'l' else -1.0
            k_ctr = np.array(jpos[f'calf_{side}'], dtype=np.float64)
            bm_k = (bpts[:, 2] >= z_kn_lo) & (bpts[:, 2] <= z_kn_hi) & (bpts[:, 0] * sign > 0.01)
            if not np.any(bm_k):
                continue
            b_k_y_max = float(np.percentile(bpts[bm_k, 1], 98))
            m_kb = (
                (out[:, 2] >= z_kn_lo)
                & (out[:, 2] <= z_kn_hi)
                & (out[:, 0] * sign > 0.01)
                & (np.abs(out[:, 0] - k_ctr[0]) < 0.062)
                & (out[:, 1] > k_ctr[1] + 0.018)
            )
            if np.any(m_kb):
                idx_k = np.where(m_kb)[0]
                tk_z = np.clip((out[idx_k, 2] - z_kn_lo) / (z_kn_hi - z_kn_lo), 0.0, 1.0)
                wz_k = 4.0 * tk_z * (1.0 - tk_z)
                tk_x = np.clip(np.abs(out[idx_k, 0] - k_ctr[0]) / 0.062, 0.0, 1.0)
                wx_k = (1.0 - tk_x * tk_x) ** 2
                w_k = wz_k * wx_k
                y_tgt_k = b_k_y_max + 0.010 - 0.012 * (1.0 - wx_k)
                # Blend pitted/recessed knee backs smoothly onto a clean rounded cylinder behind the knee!
                out[idx_k, 1] = out[idx_k, 1] * (1.0 - 0.85 * w_k) + np.maximum(out[idx_k, 1], y_tgt_k) * (0.85 * w_k)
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
    """Register straight upright LEFT glove/gauntlet onto canonical REST lowerarm_l -> hand_l + 5 fingers frame."""
    _, _, _, hand_pts = body_group_bounds(
        body_obj,
        ('hand_l', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_'),
        min_w=0.35,
        suffix='_l',
    )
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

    fmin, fmax, fctr, _ = body_group_bounds(
        body_obj,
        ('foot_l', 'ball_l', 'toe'),
        min_w=0.35,
        suffix='_l',
    )
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    canon_len = float(fmax[1] - fmin[1]) * float(pcfg.get('footLengthScale', 1.12))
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


def align_vest(pts: np.ndarray, jpos: dict[str, Vector], body_obj, pcfg: dict) -> np.ndarray:
    """Register sleeveless sculpted vest cleanly to canonical neck, chest Y envelope, and pelvis hem."""
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    span_z = max(float(pmax[2] - pmin[2]), 1e-4)
    collar_top_z = float(jpos['neck_01'].z) + float(pcfg.get('collarTopOffsetM', 0.006))
    hem_bot_z = float(jpos['pelvis'].z) - float(pcfg.get('hemDropBelowPelvisM', 0.040))
    scale_z = (collar_top_z - hem_bot_z) / span_z

    z_rel = (pts[:, 2] - pmin[2]) / span_z
    chest_pts = pts[(z_rel > 0.35) & (z_rel < 0.78)]
    trunk_y_ctr = float(0.5 * (chest_pts[:, 1].min() + chest_pts[:, 1].max())) if len(chest_pts) else float(0.5 * (pmin[1] + pmax[1]))
    donor_y_span = max(float(chest_pts[:, 1].max() - chest_pts[:, 1].min()), 0.14) if len(chest_pts) else 0.24
    trunk_x_ctr = float(0.5 * (pmin[0] + pmax[0]))

    bpts = mesh_pts(body_obj)
    b_ch = bpts[(bpts[:, 2] >= float(jpos['spine_02'].z)) & (bpts[:, 2] <= float(jpos['neck_01'].z) - 0.04) & (np.abs(bpts[:, 0] - float(jpos['spine_03'].x)) < 0.18)]
    if len(b_ch) >= 20:
        body_y_min = float(np.percentile(b_ch[:, 1], 1))
        body_y_max = float(np.percentile(b_ch[:, 1], 99))
        body_y_ctr = 0.5 * (body_y_min + body_y_max)
        min_sy = ((body_y_max - body_y_min) + 0.044) / donor_y_span
    else:
        body_y_ctr = float(jpos['spine_04'].y)
        min_sy = scale_z

    s_x = scale_z * float(pcfg.get('widthScale', 0.86))
    s_y = max(scale_z * float(pcfg.get('depthScale', 0.90)), min_sy)
    out = np.empty_like(pts)
    out[:, 0] = (pts[:, 0] - trunk_x_ctr) * s_x + float(jpos['spine_03'].x)
    out[:, 1] = (pts[:, 1] - trunk_y_ctr) * s_y + body_y_ctr + float(pcfg.get('frontShiftM', 0.0))
    out[:, 2] = (pts[:, 2] - pmax[2]) * scale_z + collar_top_z
    return out


def align_cloak(pts: np.ndarray, jpos: dict[str, Vector], body_obj, pcfg: dict) -> np.ndarray:
    """Register hooded cloak onto shoulders/neck with preserved wavy bottom hem, clasp & open front lapels."""
    pmin, pmax = pts.min(axis=0), pts.max(axis=0)
    span_x0 = max(float(pmax[0] - pmin[0]), 1e-4)
    x_ctr = 0.5 * float(pmin[0] + pmax[0])
    sh_sel = (np.abs(pts[:, 0] - x_ctr) > 0.18 * span_x0) & (np.abs(pts[:, 0] - x_ctr) < 0.34 * span_x0)
    sh_z_donor = float(np.percentile(pts[sh_sel, 2], 99.5)) if np.any(sh_sel) else float(pmax[2] - 0.05 * (pmax[2] - pmin[2]))
    span_sh_hem = max(sh_z_donor - float(pmin[2]), 1e-4)

    sh_top_tgt = float(jpos['neck_01'].z) + float(pcfg.get('shoulderTopOffsetM', -0.015))
    hem_bot_tgt = float(jpos['calf_l'].z) * float(pcfg.get('hemCalfFrac', 0.58))
    scale_z = (sh_top_tgt - hem_bot_tgt) / span_sh_hem

    # Align front clasp & shoulders cleanly to body chest/neck Y
    bpts = mesh_pts(body_obj)
    b_ch = bpts[(bpts[:, 2] >= float(jpos['spine_03'].z)) & (bpts[:, 2] <= float(jpos['neck_01'].z) - 0.03) & (np.abs(bpts[:, 0] - float(jpos['spine_03'].x)) < 0.22)]
    body_y_ctr = 0.5 * (float(np.percentile(b_ch[:, 1], 1)) + float(np.percentile(b_ch[:, 1], 99))) if len(b_ch) >= 20 else float(jpos['spine_04'].y)
    # Measure donor neck-clasp + shoulder Y center near top of cloak (excluding lowered rear hood bulge!)
    top_sh = pts[(pts[:, 2] > sh_z_donor - 0.22 * span_sh_hem) & (np.abs(pts[:, 0] - x_ctr) > 0.16 * span_x0)]
    y_ctr_d = float(np.median(top_sh[:, 1])) if len(top_sh) >= 20 else float(0.5 * (pmin[1] + pmax[1]))

    s_x = scale_z * float(pcfg.get('widthScale', 1.02))
    s_y = scale_z * float(pcfg.get('depthScale', 1.00))
    out = np.empty_like(pts)
    out[:, 0] = (pts[:, 0] - x_ctr) * s_x + float(jpos['spine_03'].x)
    out[:, 1] = (pts[:, 1] - y_ctr_d) * s_y + body_y_ctr + float(pcfg.get('frontShiftM', 0.015))
    out[:, 2] = (pts[:, 2] - sh_z_donor) * scale_z + sh_top_tgt

    open_rad = float(pcfg.get('lapelOpenRad', 1.44))
    if open_rad > 1e-4:
        sp_x, sp_y = float(jpos['spine_03'].x), body_y_ctr
        clasp_z = float(jpos['neck_01'].z) + 0.030
        clasp_pt_y = body_y_ctr - 0.12
        clasp_pt_z = float(jpos['neck_01'].z) - 0.045
        for i in range(len(out)):
            zi = float(out[i, 2])
            if zi >= clasp_z: continue
            dx, dy = float(out[i, 0]) - sp_x, float(out[i, 1]) - sp_y
            r = math.hypot(dx, dy)
            if r < 0.03: continue
            # Smooth 3D spherical anchor on the brass throat clasp & collarbone yoke (`< 8.5 cm` fixed, fading over `9 cm`)
            # with NO sharp horizontal Z-cutoff at deltoid height -> zero cap-sleeve overhang lip in front/side/back!
            d_clasp = math.hypot(dx, abs(zi - clasp_pt_z) * 1.15, abs(dy - (clasp_pt_y - sp_y)) * 0.45)
            wc = min(max((d_clasp - 0.085) / 0.095, 0.0), 1.0); wc = wc * wc * (3.0 - 2.0 * wc)
            tz = min(max((clasp_z - zi) / 0.055, 0.0), 1.0); wz = tz * tz * (3.0 - 2.0 * tz) * wc
            phi = math.atan2(dx, -dy); aphi = abs(phi)
            dphi = open_rad * wz * ((1.0 - aphi / math.pi) ** 1.24)
            phi_new = math.copysign(min(aphi + dphi, math.pi), phi) if aphi > 1e-5 else 0.0
            # Smooth C2 lateral flare (`z <= 1.72`) compensating for `sin(phi_new)` so shoulder->bicep->elbow->hem
            # widens monotonically outside both 21-deg sleeves while sitting cleanly behind the entire arm in side view!
            arm_w = min(max((float(jpos['neck_01'].z) - 0.025 - zi) / 0.30, 0.0), 1.0); arm_w = arm_w * arm_w * (3.0 - 2.0 * arm_w)
            hem_w = min(max((clasp_z - 0.22 - zi) / max(clasp_z - hem_bot_tgt, 0.4), 0.0), 1.0)
            lat_w = math.sin(abs(phi_new)) ** 2
            r_new = r * (1.0 + (0.175 * arm_w * lat_w + 0.045 * hem_w) * wz)
            out[i, 0] = sp_x + r_new * math.sin(phi_new)
            out[i, 1] = sp_y - r_new * math.cos(phi_new)
            if zi < 1.38 and out[i, 1] < sp_y + 0.055:
                out[i, 1] += 0.024 * min(max((1.38 - zi) / 0.14, 0.0), 1.0)

    # Organic heavy-wool wavy bottom hem driven by vertical organ-pipe flutes + soft corner drape hang (~2.5-3.6 cm wave!)
    hem_wave = float(pcfg.get('hemWaveM', 0.036))
    if hem_wave > 1e-4:
        sp_x, sp_y = float(jpos['spine_03'].x), body_y_ctr
        z_hem_min = float(out[:, 2].min())
        hem_sel = out[:, 2] < (z_hem_min + 0.12)
        if np.any(hem_sel):
            n_bins = 64
            ang_h = np.arctan2(out[hem_sel, 0] - sp_x, -(out[hem_sel, 1] - sp_y))
            r_h = np.hypot(out[hem_sel, 0] - sp_x, out[hem_sel, 1] - sp_y)
            b_idx = np.floor((ang_h + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins
            r_bin = np.array([float(np.median(r_h[b_idx == b])) if np.any(b_idx == b) else float(np.median(r_h)) for b in range(n_bins)])
            r_sm = r_bin.copy()
            for _ in range(12): r_sm = 0.5 * r_sm + 0.25 * np.roll(r_sm, -1) + 0.25 * np.roll(r_sm, 1)
            r_std = max(float(np.std(r_bin - r_sm)), 0.008)
            for i in range(len(out)):
                zi = float(out[i, 2])
                if zi >= z_hem_min + 0.38: continue
                t_w = 1.0 - min(max((zi - z_hem_min) / 0.38, 0.0), 1.0); w_z = t_w * t_w * (3.0 - 2.0 * t_w)
                ai = math.atan2(float(out[i, 0]) - sp_x, -(float(out[i, 1]) - sp_y))
                ri = math.hypot(float(out[i, 0]) - sp_x, float(out[i, 1]) - sp_y)
                bi = int(math.floor((ai + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
                flute_u = float(np.clip((ri - r_sm[bi]) / (1.5 * r_std), -1.0, 1.0))
                corner_hang = -0.45 * math.exp(-((abs(ai) - 1.55) / 0.42) ** 2)
                wave_u = 0.55 * flute_u + 0.45 * (0.70 * math.sin(6.0 * ai + 0.4) + 0.30 * math.cos(11.0 * ai - 0.7)) + corner_hang
                out[i, 2] += hem_wave * wave_u * w_z
    return out


def strip_inner_cavity_wall(lod_obj) -> int:
    """Delete hidden interior-cavity lining faces on double-walled AI shells (`g02_vest`) while keeping rolled rims."""
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(lod_obj.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    pts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    if len(pts) < 20: bm.free(); return 0
    cx, cy = float(pts[:, 0].mean()), float(pts[:, 1].mean())
    z_lo, z_hi = float(pts[:, 2].min()), float(pts[:, 2].max())
    bvh = BVHTree.FromBMesh(bm)
    in_f = []
    for f in bm.faces:
        fc = f.calc_center_median()
        rad = Vector((float(fc.x) - cx, float(fc.y) - cy, 0.0))
        if rad.length < 0.02 or float(fc.z) > z_hi - 0.018 or float(fc.z) < z_lo + 0.015: continue
        rdir = rad.normalized()
        if float(f.normal.dot(rdir)) < -0.42:
            h_loc, h_nrm, _, _ = bvh.ray_cast(fc + rdir * 0.0015, rdir, 0.040)
            if h_loc is not None and h_nrm is not None and float(h_nrm.dot(rdir)) > 0.20: in_f.append(f)
    n_drop = len(in_f)
    if in_f and n_drop < len(bm.faces) - 200:
        bmesh.ops.delete(bm, geom=in_f, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        # Drop tiny detached inner-wall micro-shards (< 24 faces) so UV islands stay clean & unfragmented
        bm.faces.ensure_lookup_table()
        seen_f, drop_sh = set(), []
        for f0 in bm.faces:
            if f0.index in seen_f: continue
            stk, comp = [f0], []
            seen_f.add(f0.index)
            while stk:
                cf = stk.pop(); comp.append(cf)
                for ed in cf.edges:
                    for nf in ed.link_faces:
                        if nf.index not in seen_f: seen_f.add(nf.index); stk.append(nf)
            if len(comp) < 24: drop_sh.extend(comp)
        if drop_sh and len(drop_sh) < len(bm.faces) - 200:
            bmesh.ops.delete(bm, geom=drop_sh, context='FACES')
            if (lv2 := [v for v in bm.verts if not v.link_faces]):
                bmesh.ops.delete(bm, geom=lv2, context='VERTS')
            n_drop += len(drop_sh)
        bm.normal_update(); bm.to_mesh(lod_obj.data); lod_obj.data.update()
    bm.free()
    return n_drop


def register_piece(high_obj, jpos: dict[str, Vector], body_obj, pcfg: dict):
    pts = apply_yaw(mesh_pts(high_obj), float(pcfg.get('yawDeg', 0.0)))
    kind = pcfg['kind']
    if kind == 'torso_sleeves':
        pts = align_torso_sleeves(pts, jpos, body_obj, pcfg)
    elif kind == 'vest':
        pts = align_vest(pts, jpos, body_obj, pcfg)
    elif kind == 'cloak':
        pts = align_cloak(pts, jpos, body_obj, pcfg)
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


from armor_uv import unwrap_clean_charts  # noqa: E402, F401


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

    adj: list[list[int]] = [[] for _ in range(len(obj.data.vertices))]
    for e in obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
    for _ in range(iterations):
        nxt = pts.copy()
        for vi in sel:
            if adj[vi]: nxt[vi] = pts[vi] + (pts[adj[vi]].mean(axis=0) - pts[vi]) * (0.55 * float(w[vi]))
        pts = nxt
    set_mesh_pts(obj, pts)
