#!/usr/bin/env python3
"""UE 5.8 Full Plate Knight Kit (`p01`) built from fresh `ue5-wardrobe-v2/gate1/p01` bakes on `ue5-character-v2`.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm native rest space, 8-influence skinning,
`use_tspace=True`, `<=48` contiguous UV islands / `<=84` mirrored pair, `<=120k` full knight tris):
  - NEVER load retired `gate3/p01/exports/` floor GLBs or `ue5-wardrobe-v1/` outputs: load strictly from
    `ue5-wardrobe-v2/gate1/p01/*_gate1.blend` baked directly from `wardrobe-sources.json`'s SHA-256-verified
    `donors/p01_*/model.glb` onto the locked `ue5-character-v2` 9-build body+head (zero V10 rescale hacks!).
  - Preserve intact Gothic culet (zero rear drop-amputation, zero gluteal crush) and continuous arming-hose
    underlayer behind joints.
  - Legs/Sabatons, 30-bone Gauntlets, and Closed/Open Armets live in `ue5_fullplate_lower.py`.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_fullplate_kit.py): legacy full-plate kit builder calling procedural arm cannons, procedural 30-bone finger lames, and treemap UVs; use ue5_donor_fit.py instead.")


import argparse
import json
import math
import os
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import armor_rig  # noqa: E402
import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import garment_panel as gp  # noqa: E402
import ue5_archer_kit as ak  # noqa: E402
import ue5_armor_clearance as ac_clr  # noqa: E402
import ue5_armor_helpers as ah  # noqa: E402
import ue5_armor_maps as am  # noqa: E402
import ue5_donor_upgrade as du  # noqa: E402
import ue5_fullplate_lower as fpl  # noqa: E402
import ue5_fullplate_polish as fpp  # noqa: E402
import ue5_plate_kit as pk  # noqa: E402
import ue5_plate_rigid as prig  # noqa: E402
import ue5_rig_hygiene as rh  # noqa: E402
import ue5_wardrobe_core as wc  # noqa: E402

GATE1_V2_P01_DIR = am.default_workspace() / 'ue5-wardrobe-v2' / 'gate1' / 'p01'
WAYFARER_G01_BLEND = am.default_workspace() / 'ue5-wardrobe-v2' / 'wayfarer' / 'g01_linen_tunic.blend'


def _save_png(arr: np.ndarray, path: Path, cs: str = 'Non-Color') -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = arr.shape[:2]
    im = bpy.data.images.new(f'_tmp_{path.stem}', width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = cs
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr, 0.0, 1.0)
    im.pixels.foreach_set(rgba[::-1].reshape(-1))
    im.filepath_raw = str(path)
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)
    return path.as_posix()


def apply_rigid_segment_plate_morphs(
    obj,
    b_master,
    jpos: dict[str, Vector],
    *,
    mode: str,
    compression_weights: dict[str, float] | None = None,
) -> list[str]:
    """Size hard-surface steel plates across all 9 `(M, F)` builds via smooth per-segment affine transforms.

    Preserves flat Gothic breastplate bevels, keel ridges, couters, thigh cuisses, poleyns, and articulated
    sabatons without rubbery per-vertex shrink-wrap buckling (`M100_F100` breastplate / thigh collapse).
    """
    if obj.data.shape_keys is None:
        obj.shape_key_add(name='Basis', from_mix=False)
    b_mw = b_master.matrix_world
    b_basis = np.array([(b_mw @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    comp_d = np.zeros_like(b_basis)
    if b_master.data.shape_keys is not None:
        for cn, cw in (compression_weights or {}).items():
            if (kb_c := b_master.data.shape_keys.key_blocks.get(cn)) is not None and float(cw) > 0.0:
                pts_c = np.array([(b_mw @ kb_c.data[i].co)[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
                comp_d += (pts_c - b_basis) * float(cw)
    b_ref0 = b_basis + comp_d
    g0 = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    pel_z, nk_z, ft_z = float(jpos['pelvis'].z), float(jpos['neck_01'].z), float(jpos['foot_l'].z)
    ua_span = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    sab_mask = np.zeros(len(g0), dtype=bool)
    if mode == 'legs_sabatons':
        for p in obj.data.polygons:
            if p.material_index == 1:
                for vi in p.vertices:
                    sab_mask[vi] = True

    def _box_stats(pts: np.ndarray, mask: np.ndarray, p_lo: float = 2.0, p_hi: float = 98.0):
        s = pts[mask]
        if len(s) < 10:
            return None
        x0, x1 = float(np.percentile(s[:, 0], p_lo)), float(np.percentile(s[:, 0], p_hi))
        y0, y1 = float(np.percentile(s[:, 1], p_lo)), float(np.percentile(s[:, 1], p_hi))
        return 0.5 * (x0 + x1), 0.5 * (y0 + y1), max(0.5 * (x1 - x0), 0.025), max(0.5 * (y1 - y0), 0.025), x0, x1, y0, y1

    def _fit_affine_band(b0_m: np.ndarray, b1_m: np.ndarray, g0_m: np.ndarray, clr_m: float, sx_cap: float, sy_cap: float, is_heavy: bool, x_clamp: tuple[float, float] | None = None):
        s0, s1 = b_ref0[b0_m], b_tgt[b1_m]
        if len(s0) < 12 or len(s1) < 12:
            return sp_x, sp_y, 0.0, 0.0, 1.0, 1.0
        st0 = _box_stats(b_ref0, b0_m, 2.0, 98.0)
        st1 = _box_stats(b_tgt, b1_m, 0.5 if is_heavy else 2.0, 99.5 if is_heavy else 98.0)
        stg = _box_stats(g0, g0_m, 2.0, 98.0)
        assert st0 is not None and st1 is not None
        if is_heavy and stg is not None:
            # Solve exact rigid affine `(cx, cy, dx, dy, sx, sy)` guaranteeing steel box encloses `[b1_min - clr, b1_max + clr]`!
            tx0, tx1 = min(stg[4], st1[4] - clr_m), max(stg[5], st1[5] + clr_m)
            if x_clamp is not None:
                tx0, tx1 = max(tx0, x_clamp[0]), min(tx1, x_clamp[1])
            ty0, ty1 = min(stg[6], st1[6] - clr_m), max(stg[7], st1[7] + clr_m)
            sx = float(np.clip(max((st1[2] + clr_m) / st0[2], 0.5 * (tx1 - tx0) / max(stg[2], 0.025)), 1.0, sx_cap))
            sy = float(np.clip(max((st1[3] + clr_m) / st0[3], 0.5 * (ty1 - ty0) / max(stg[3], 0.025)), 1.0, sy_cap))
            return stg[0], stg[1], 0.5 * (tx0 + tx1) - stg[0], 0.5 * (ty0 + ty1) - stg[1], sx, sy
        sx = float(np.clip((st1[2] + clr_m) / st0[2], 0.86, sx_cap))
        sy = float(np.clip((st1[3] + clr_m) / st0[3], 0.86, sy_cap))
        return st0[0], st0[1], st1[0] - st0[0], st1[1] - st0[1], sx, sy

    ca_z = float(jpos['calf_l'].z)
    names: list[str] = []
    for bn in dict.fromkeys(wc.CORNER_BUILDS):
        bkb = b_master.data.shape_keys.key_blocks.get(bn) if b_master.data.shape_keys else None
        if bkb is None:
            continue
        b_tgt = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_master.data.vertices))], dtype=np.float64) + comp_d
        kb = obj.data.shape_keys.key_blocks.get(bn) or obj.shape_key_add(name=bn, from_mix=False)
        out = g0.copy()
        is_heavy = ('F100' in bn) or ('F050' in bn)
        extra_f = 0.018 if 'F100' in bn else (0.011 if 'F050' in bn else 0.002)

        if mode == 'torso_arms':
            # Two rigid forged-steel affine zones (lower belly/fauld & upper breastplate) blended linearly -> ZERO belly ripple or S-curved keel!
            lo_b = (b_ref0[:, 2] >= pel_z - 0.04) & (b_ref0[:, 2] <= pel_z + 0.25) & (np.abs(b_ref0[:, 0] - sp_x) < ua_span + 0.04)
            lo_t = (b_tgt[:, 2] >= pel_z - 0.04) & (b_tgt[:, 2] <= pel_z + 0.25) & (np.abs(b_tgt[:, 0] - sp_x) < ua_span + 0.08)
            lo_g = (g0[:, 2] >= pel_z - 0.04) & (g0[:, 2] <= pel_z + 0.25) & (np.abs(g0[:, 0] - sp_x) < ua_span + 0.02)
            hi_b = (b_ref0[:, 2] >= pel_z + 0.25) & (b_ref0[:, 2] <= nk_z - 0.05) & (np.abs(b_ref0[:, 0] - sp_x) < ua_span + 0.03)
            hi_t = (b_tgt[:, 2] >= pel_z + 0.25) & (b_tgt[:, 2] <= nk_z - 0.05) & (np.abs(b_tgt[:, 0] - sp_x) < ua_span + 0.06)
            hi_g = (g0[:, 2] >= pel_z + 0.25) & (g0[:, 2] <= nk_z - 0.05) & (np.abs(g0[:, 0] - sp_x) < ua_span + 0.02)
            cx_lo, cy_lo, dx_lo, dy_lo, sx_lo, sy_lo = _fit_affine_band(lo_b, lo_t, lo_g, extra_f + (0.030 if 'F100' in bn else 0.0), 1.58, 1.74, is_heavy)
            cx_hi, cy_hi, dx_hi, dy_hi, sx_hi, sy_hi = _fit_affine_band(hi_b, hi_t, hi_g, extra_f + (0.018 if 'F100' in bn else 0.0), 1.48, 1.50, is_heavy)
            if is_heavy:
                sy_hi, dy_hi = max(sy_hi, sy_lo * 0.94), min(dy_hi, dy_lo * 0.85)
                sx_hi = min(max(sx_hi, sx_lo * 0.96), 1.48)
            zs = g0[:, 2]; t_ch = np.clip((zs - (pel_z + 0.12)) / 0.26, 0.0, 1.0)
            cx0_v, cy0_v = cx_lo * (1.0 - t_ch) + cx_hi * t_ch, cy_lo * (1.0 - t_ch) + cy_hi * t_ch
            dx_v, dy_v = dx_lo * (1.0 - t_ch) + dx_hi * t_ch, dy_lo * (1.0 - t_ch) + dy_hi * t_ch
            sx_v, sy_v = sx_lo * (1.0 - t_ch) + sx_hi * t_ch, sy_lo * (1.0 - t_ch) + sy_hi * t_ch
            t_ts = np.clip((pel_z - 0.01 - zs) / 0.12, 0.0, 1.0)
            sx_v = sx_v * (1.0 - t_ts) + np.minimum(sx_v, 1.14 if is_heavy else 1.10) * t_ts
            tr_pts = g0.copy(); tr_pts[:, 0] = cx0_v + (g0[:, 0] - cx0_v) * sx_v + dx_v; tr_pts[:, 1] = cy0_v + (g0[:, 1] - cy0_v) * sy_v + dy_v; out[:] = tr_pts
            for sd in ('l', 'r'):
                is_l = sd == 'l'
                ua, la, ha = (np.array(jpos[f'{k}_{sd}'][:], dtype=np.float64) for k in ('upperarm', 'lowerarm', 'hand'))
                s_knots = np.array([0.0, 0.5, 1.0, 1.5, 2.0]); c0_k, sh_k, sr_k = [], [], []
                bm_sd = (b_ref0[:, 0] > sp_x + ua_span - 0.02) if is_l else (b_ref0[:, 0] < sp_x - ua_span + 0.02)
                for sk in s_knots:
                    p0_a, p1_a = (ua, la) if sk <= 1.0 else (la, ha)
                    ax = p1_a - p0_a; ax_n = ax / max(float(np.linalg.norm(ax)), 1e-4); ctr = p0_a + ax * (sk if sk <= 1.0 else sk - 1.0)
                    sl0, sl1 = b_ref0[bm_sd & (np.abs((b_ref0 - ctr) @ ax_n) < 0.045)], b_tgt[bm_sd & (np.abs((b_tgt - ctr) @ ax_n) < 0.045)]
                    if len(sl0) >= 8 and len(sl1) >= 8:
                        mc0, mc1 = sl0.mean(axis=0), sl1.mean(axis=0)
                        r0_m, r1_m = float(np.percentile(np.linalg.norm(sl0 - mc0, axis=1), 85)), float(np.percentile(np.linalg.norm(sl1 - mc1, axis=1), 85))
                        c0_k.append(mc0); sh_k.append(mc1 - mc0); sr_k.append(float(np.clip((r1_m + 0.65 * extra_f) / max(r0_m, 0.02), 0.86, 1.34)))
                    else: c0_k.append(ctr); sh_k.append(np.zeros(3)); sr_k.append(1.0)
                c0_a, sh_a, sr_a = np.asarray(c0_k), np.asarray(sh_k), np.asarray(sr_k)
                ax_u, ax_f = la - ua, ha - la; lu2, lf2 = max(float(np.dot(ax_u, ax_u)), 1e-5), max(float(np.dot(ax_f, ax_f)), 1e-5)
                # Blend torso->arm smoothly PAST the unified 4-lame pauldron cap (`ua_span + 0.025 .. +0.115`) so
                # `M100-F100` NEVER detaches the top pauldron dome from the 3 articulated pauldron lames!
                for vi in np.flatnonzero(((g0[:, 0] > sp_x + ua_span + 0.015) if is_l else (g0[:, 0] < sp_x - ua_span - 0.015)) & (g0[:, 2] > pel_z + 0.05)):
                    p = g0[vi]; w_arm = min(max((abs(p[0] - sp_x) - (ua_span + 0.015)) / 0.095, 0.0), 1.0); w_arm = w_arm * w_arm * (3.0 - 2.0 * w_arm)
                    tu, tf = float(np.dot(p - ua, ax_u) / lu2), float(np.dot(p - la, ax_f) / lf2)
                    s_val = float(np.clip(tu if tu <= 1.0 else (1.0 + max(tf, 0.0)), 0.0, 2.0))
                    c_seg = np.array([np.interp(s_val, s_knots, c0_a[:, d]) for d in range(3)])
                    sh_seg = np.array([np.interp(s_val, s_knots, sh_a[:, d]) for d in range(3)])
                    out[vi] = tr_pts[vi] * (1.0 - w_arm) + (c_seg + (p - c_seg) * float(np.interp(s_val, s_knots, sr_a)) + sh_seg) * w_arm
            # Keep each disconnected forged-steel pauldron sub-shell (`clavicle_l/r > 0.5`) as a pure rigid isotropic
            # rounded dome scaled around its shoulder pivot & translated cleanly to overlap the widened breastplate
            # armhole edge (`0` flat-topped boxy `M100-F100` shelves and `0` dark triangular front armpit cutouts!).
            for sd in ('l', 'r'):
                vg_cl = obj.vertex_groups.get(f'clavicle_{sd}')
                if vg_cl is None:
                    continue
                p_ids = [v.index for v in obj.data.vertices if any(g.group == vg_cl.index and g.weight > 0.5 for g in v.groups)]
                if not p_ids:
                    continue
                ua_s = np.array(jpos[f'upperarm_{sd}'][:], dtype=np.float64)
                piv_p = np.array([ua_s[0], ua_s[1], ua_s[2] + 0.025], dtype=np.float64)
                sgn_p = 1.0 if sd == 'l' else -1.0
                # Measure breastplate's widened armhole edge X shift so pauldron dome seats smoothly over it (`+12 mm` overlap)
                bp_edge = (np.abs(g0[:, 0] - (sp_x + sgn_p * (ua_span - 0.015))) < 0.030) & (g0[:, 2] > ua_s[2] - 0.08) & (g0[:, 2] < ua_s[2] + 0.08)
                dx_bp = float(np.median(tr_pts[bp_edge, 0] - g0[bp_edge, 0])) if np.any(bp_edge) else (dx_hi + sgn_p * ua_span * (sx_hi - 1.0))
                dy_bp = float(np.median(tr_pts[bp_edge, 1] - g0[bp_edge, 1])) if np.any(bp_edge) else dy_hi
                sc_iso = 1.13 if 'F100' in bn else (1.07 if 'F050' in bn else (1.03 if 'M100' in bn else (0.98 if 'M000' in bn else 1.0)))
                dz_p = 0.016 if 'F100' in bn else (0.008 if 'F050' in bn else 0.0)
                sh_p = np.array([dx_bp - sgn_p * (0.012 if is_heavy else 0.0), dy_bp * 0.85, dz_p], dtype=np.float64)
                out[p_ids] = piv_p[None, :] + (g0[p_ids] - piv_p[None, :]) * sc_iso + sh_p[None, :]
        else:
            # Rigid two-segment forged steel legs (ONE affine thigh cuisse + ONE affine shin greave per leg -> 0 fat dimples!)
            for sd in ('l', 'r'):
                is_l = sd == 'l'
                bm_s = ((b_ref0[:, 0] >= sp_x) if is_l else (b_ref0[:, 0] < sp_x)) & (np.abs(b_ref0[:, 0] - sp_x) < 0.34)
                bt_s = ((b_tgt[:, 0] >= sp_x) if is_l else (b_tgt[:, 0] < sp_x)) & (np.abs(b_tgt[:, 0] - sp_x) < 0.36)
                gm_s = (g0[:, 0] >= sp_x) if is_l else (g0[:, 0] < sp_x)
                bf0, bf1 = _box_stats(b_ref0, bm_s & (b_ref0[:, 2] <= ft_z + 0.02)), _box_stats(b_tgt, bt_s & (b_tgt[:, 2] <= ft_z + 0.02))
                fdx, fdy = ((bf1[0] - bf0[0]), (bf1[1] - bf0[1])) if (bf0 and bf1) else (0.0, 0.0)
                ex_sab = 0.011 if 'F100' in bn else (0.006 if 'F050' in bn else 0.003)
                fsc_x = float(np.clip((bf1[2] + ex_sab) / bf0[2] if (bf0 and bf1) else 1.0, 1.03, 1.28))
                fsc_y = float(np.clip((bf1[3] + ex_sab) / bf0[3] if (bf0 and bf1) else 1.0, 1.03, 1.24))
                fsc = max(fsc_x, fsc_y)
                fm0 = bm_s & (b_ref0[:, 2] <= ft_z + 0.02) & (b_ref0[:, 1] < float(jpos[f'foot_{sd}'].y) - 0.015)
                fm1 = bt_s & (b_tgt[:, 2] <= ft_z + 0.02) & (b_tgt[:, 1] < float(jpos[f'foot_{sd}'].y) - 0.015)
                fsc_z = float(np.clip((float(np.percentile(b_tgt[fm1, 2], 99)) + 0.007) / max(float(np.percentile(b_ref0[fm0, 2], 99)), 0.04), 1.0, 1.26)) if (np.any(fm0) and np.any(fm1)) else 1.0
                fcx, fcy = (bf0[0], bf0[1]) if bf0 else (float(jpos[f'foot_{sd}'].x), float(jpos[f'foot_{sd}'].y))
                for vi in np.flatnonzero(gm_s & sab_mask):
                    out[vi, 0], out[vi, 1] = fcx + (g0[vi, 0] - fcx) * fsc_x + fdx, fcy + (g0[vi, 1] - fcy) * fsc_y + fdy
                    w_sz = 1.0 - min(max((g0[vi, 2] - (ft_z + 0.02)) / 0.07, 0.0), 1.0)
                    out[vi, 2] = max(0.0, g0[vi, 2] * (1.0 + (fsc_z - 1.0) * w_sz))
                clr_th = 0.024 if 'F100' in bn else (0.010 if 'F050' in bn else (0.008 if 'M100' in bn else 0.002))
                clr_sh = 0.026 if 'F100' in bn else (0.012 if 'F050' in bn else (0.008 if 'M100' in bn else 0.002))
                xc_leg = (sp_x + 0.001, 0.99) if is_l else (-0.99, sp_x - 0.001)
                cap_lg = 1.42 if 'F100' in bn else (1.32 if 'F050' in bn else 1.24)
                # Rigid forged-steel uniform XY scaling coupled across cuisse & greave (`<= 1.42` on F100 -> 0 inner-thigh/shin bare skin!)
                cx_t, cy_t, dx_t, dy_t, sx_t, sy_t = _fit_affine_band(
                    bm_s & (b_ref0[:, 2] >= ca_z + 0.05) & (b_ref0[:, 2] <= pel_z - 0.05),
                    bt_s & (b_tgt[:, 2] >= ca_z + 0.05) & (b_tgt[:, 2] <= pel_z - 0.05),
                    gm_s & (~sab_mask) & (g0[:, 2] >= ca_z + 0.05) & (g0[:, 2] <= pel_z - 0.05),
                    clr_th, cap_lg, cap_lg, is_heavy, x_clamp=xc_leg,
                )
                dx_t = float(np.clip(dx_t, -0.028, 0.028))
                s_th_u = min(max(sx_t, sy_t), cap_lg)
                cx_s, cy_s, dx_s, dy_s, sx_s, sy_s = _fit_affine_band(
                    bm_s & (b_ref0[:, 2] >= ft_z + 0.04) & (b_ref0[:, 2] <= ca_z - 0.04),
                    bt_s & (b_tgt[:, 2] >= ft_z + 0.04) & (b_tgt[:, 2] <= ca_z - 0.04),
                    gm_s & (~sab_mask) & (g0[:, 2] >= ft_z + 0.04) & (g0[:, 2] <= ca_z - 0.04),
                    clr_sh, cap_lg, cap_lg, is_heavy, x_clamp=xc_leg,
                )
                s_sh_u = max(min(max(sx_s, sy_s), cap_lg), s_th_u * 0.96)
                leg_idx = np.flatnonzero(gm_s & (~sab_mask))
                if len(leg_idx):
                    zs = g0[leg_idx, 2]
                    p_th = np.column_stack((cx_t + (g0[leg_idx, 0] - cx_t) * s_th_u + dx_t, cy_t + (g0[leg_idx, 1] - cy_t) * s_th_u + dy_t))
                    t_kn = np.clip((zs - (ca_z - 0.08)) / 0.22, 0.0, 1.0); w_kn = t_kn * t_kn * (3.0 - 2.0 * t_kn)
                    s_sh_g = s_sh_u * (1.038 if 'F100' in bn else (1.020 if 'F050' in bn else 1.0))
                    p_sh = np.column_stack((cx_s + (g0[leg_idx, 0] - cx_s) * s_sh_g + dx_s, cy_s + (g0[leg_idx, 1] - cy_s) * s_sh_g + dy_s))
                    p_lg = p_sh * (1.0 - w_kn[:, None]) + p_th * w_kn[:, None]
                    t_ank = np.clip((zs - (ft_z + 0.01)) / 0.07, 0.0, 1.0); w_ank = t_ank * t_ank * (3.0 - 2.0 * t_ank)
                    fsc_ank = max(fsc, s_sh_g * 0.98)
                    p_ft = np.column_stack((fcx + (g0[leg_idx, 0] - fcx) * fsc_ank + fdx, fcy + (g0[leg_idx, 1] - fcy) * fsc_ank + fdy))
                    out[leg_idx, :2] = p_ft * (1.0 - w_ank[:, None]) + p_lg * w_ank[:, None]
                    out[leg_idx, 2] = np.maximum(0.0, g0[leg_idx, 2])
                    # Keep pure rigid uniform affine steel on greaves (`z <= ca_z`: ZERO per-vertex triangular shark fins
                    # on `M100-F100` inner calves!); gently clear ONLY upper inner thighs (`z > ca_z + 0.04`) if needed.
                    if is_heavy or 'M100' in bn:
                        b_master.data.calc_loop_triangles()
                        b_tr_lg = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles if (ca_z + 0.03 < b_tgt[lt.vertices[0], 2] < pel_z + 0.04) and ((b_tgt[lt.vertices[0], 0] >= sp_x) == is_l)]
                        if b_tr_lg:
                            bvh_bl = BVHTree.FromPolygons(b_tgt.tolist(), b_tr_lg, all_triangles=True)
                            adj_lg_m: list[list[int]] = [[] for _ in range(len(out))]
                            for e_lm in obj.data.edges:
                                adj_lg_m[e_lm.vertices[0]].append(e_lm.vertices[1]); adj_lg_m[e_lm.vertices[1]].append(e_lm.vertices[0])
                            d_lg = np.zeros((len(out), 2), dtype=np.float64)
                            for vi_lg in leg_idx:
                                if out[vi_lg, 2] <= ca_z + 0.04:
                                    continue
                                p_lgv = Vector(out[vi_lg].tolist())
                                lb_l, nb_l, _, db_l = bvh_bl.find_nearest(p_lgv[:])
                                if lb_l is not None and nb_l is not None and db_l < 0.036:
                                    ctr_l = pk._leg_axis_point(float(p_lgv.z), jpos, sd)
                                    od_l = Vector((p_lgv.x - ctr_l.x, p_lgv.y - ctr_l.y, 0.0))
                                    if od_l.length > 0.015:
                                        rd_l = od_l.normalized()
                                        if float(nb_l.dot(rd_l)) > 0.15:
                                            sd_l = float((p_lgv - lb_l).dot(nb_l))
                                            if sd_l < 0.0110:
                                                step_l = min(0.0120 - sd_l, 0.0120)
                                                d_lg[vi_lg, 0], d_lg[vi_lg, 1] = float(rd_l.x) * step_l, float(rd_l.y) * step_l
                            if np.any(np.abs(d_lg) > 1e-6):
                                for _ in range(6):
                                    nx_dl = d_lg.copy()
                                    for vi_lg in leg_idx:
                                        if out[vi_lg, 2] > ca_z + 0.04 and adj_lg_m[vi_lg]:
                                            nx_dl[vi_lg] = 0.40 * d_lg[vi_lg] + 0.60 * d_lg[adj_lg_m[vi_lg]].mean(axis=0)
                                    d_lg = nx_dl
                                for vi_lg in leg_idx:
                                    if out[vi_lg, 2] <= ca_z + 0.04:
                                        continue
                                    nx_x = float(out[vi_lg, 0] + d_lg[vi_lg, 0])
                                    if (nx_x < sp_x + 0.004) if is_l else (nx_x > sp_x - 0.004):
                                        nx_x = float(out[vi_lg, 0])
                                    out[vi_lg, 0] = nx_x
                                    out[vi_lg, 1] += d_lg[vi_lg, 1]
        for i in range(len(out)):
            kb.data[i].co = Vector(out[i].tolist())
        names.append(bn)
    kb_st = obj.data.shape_keys.key_blocks.get('stature_scale') or obj.shape_key_add(name='stature_scale', from_mix=False)
    for i in range(len(g0)):
        kb_st.data[i].co = Vector((g0[i, 0], g0[i, 1], g0[i, 2] * 1.05))
    names.append('stature_scale')
    return names


def bake_chainmail_pom_textures(tex_dir: Path, res: int = 1024) -> dict:
    """Bake seamless tiling 4-in-1 riveted steel chainmail maps directly from approved Set-B `p01_macro.png` swatch."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    p01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\p01-setB\p01_macro.png')
    if not p01_macro.is_file():
        raise FileNotFoundError(f'Missing approved Set-B chainmail macro swatch: {p01_macro}')
    raw = garment_bake._tile_macro_patch(p01_macro, res, (0.08, 0.60, 0.36), repeats=4)
    lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]
    ring_m = np.where(lum > 0.085, 1.0, 0.0).astype(np.float32)
    mask = np.ones_like(lum, dtype=np.float32)
    height = np.clip((lum - 0.06) / 0.68, 0.0, 1.0).astype(np.float32)
    ring_ao = np.where(ring_m > 0.5, np.clip(0.58 + 0.42 * height, 0.58, 1.0), 0.38).astype(np.float32)
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 3.8
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 3.8
    nz = np.ones_like(gx)
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm_dx = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    ring_gray = np.clip(lum * 0.95 + 0.14, 0.42, 0.78)[..., None]
    iron_tint = np.array([0.95, 0.97, 1.03], dtype=np.float32)[None, None, :]
    bc = np.where(ring_m[..., None] > 0.5, ring_gray * iron_tint, np.full_like(raw, 0.10))
    orm = np.stack([ring_ao, np.where(ring_m > 0.5, np.clip(0.40 - 0.10 * height, 0.26, 0.44), 0.85), np.where(ring_m > 0.5, 0.88, 0.15)], axis=-1)
    return {
        'baseColor': _save_png(bc, tex_dir / 'T_p01_Chainmail_BaseColor.png', 'sRGB'),
        'normalDX': _save_png(nrm_dx, tex_dir / 'T_p01_Chainmail_Normal_DX.png', 'Non-Color'),
        'orm': _save_png(orm, tex_dir / 'T_p01_Chainmail_ORM.png', 'Non-Color'),
        'height': _save_png(np.repeat(height[..., None], 3, axis=-1), tex_dir / 'T_p01_Chainmail_Height.png', 'Non-Color'),
        'opacityMask': _save_png(np.repeat(mask[..., None], 3, axis=-1), tex_dir / 'T_p01_Chainmail_OpacityMask.png', 'Non-Color'),
    }


def _build_chainmail_skirt_pair(b_posed, rig, b_master, jpos: dict[str, Vector], out_dir: Path, gate1_dir: Path) -> dict:
    """Build hip-conforming curved chainmail fauld tucked strictly behind `TorsoPlate` waist/tassets."""
    pel, neck = jpos['pelvis'], jpos['neck_01']
    torso_len = float(neck.z - pel.z)
    bvh_t = pk._bvh_from_mesh(b_posed)
    z_top, z_bot = float(pel.z) - 0.004, float(pel.z) - torso_len * 0.245
    tp_ceil, _ = fpl.load_gate1_p01('p01_torso', '_p01_mail_ceil_ref', gate1_dir)
    lg_ceil, _ = fpl.load_gate1_p01('p01_legs', '_p01_mail_legs_ref', gate1_dir)
    ac_clr.align_leg_armor_to_body_axis(lg_ceil, b_posed, jpos)
    tp_ceil.data.calc_loop_triangles()
    lg_ceil.data.calc_loop_triangles()
    tp_out_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in tp_ceil.data.loop_triangles
        if ((float(tp_ceil.data.polygons[lt.polygon_index].center.x) - float(pel.x)) * float(tp_ceil.data.polygons[lt.polygon_index].normal.x)
            + (float(tp_ceil.data.polygons[lt.polygon_index].center.y) - float(pel.y)) * float(tp_ceil.data.polygons[lt.polygon_index].normal.y)) > 0.015
    ]
    lg_out_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in lg_ceil.data.loop_triangles
        if ((float(lg_ceil.data.polygons[lt.polygon_index].center.x) - float(pel.x)) * float(lg_ceil.data.polygons[lt.polygon_index].normal.x)
            + (float(lg_ceil.data.polygons[lt.polygon_index].center.y) - float(pel.y)) * float(lg_ceil.data.polygons[lt.polygon_index].normal.y)) > 0.015
    ]
    bvh_tp_c = BVHTree.FromPolygons([v.co[:] for v in tp_ceil.data.vertices], tp_out_tris, all_triangles=True) if tp_out_tris else None
    bvh_lg_c = BVHTree.FromPolygons([v.co[:] for v in lg_ceil.data.vertices], lg_out_tris, all_triangles=True) if lg_out_tris else None

    def _make_skirt(name: str, nu: int, nv: int, paint_pin: bool):
        bm = bmesh.new()
        uv_l = bm.loops.layers.uv.new('UVMap')
        ctr_top = Vector((*gp.spine_center(z_top, jpos), z_top))
        r_hip = []
        for c in range(nu):
            ang = 2.0 * math.pi * c / float(nu)
            p_hi = pk._sample_cyl(bvh_t, ctr_top, ang, 0.0038, 0.10, 0.34)
            p_mid = pk._sample_cyl(bvh_t, Vector((ctr_top.x, ctr_top.y, float(pel.z) - 0.08)), ang, 0.0040, 0.10, 0.34)
            r_hip.append(0.5 * (math.hypot(p_hi.x - ctr_top.x, p_hi.y - ctr_top.y) + math.hypot(p_mid.x - ctr_top.x, p_mid.y - ctr_top.y)))
        for _ in range(6):
            r_hip = [0.5 * r_hip[k] + 0.25 * r_hip[(k - 1) % nu] + 0.25 * r_hip[(k + 1) % nu] for k in range(nu)]
        rows_rev, prev_rr = [], [99.0] * nu
        for r in range(nv, -1, -1):
            tv, row = r / float(nv), []
            for c in range(nu):
                ang = 2.0 * math.pi * c / float(nu)
                front_arch = max(0.0, -math.sin(ang)) ** 1.3
                # Keep front groin chainmail triangle 100% matching `2D Set A Target`, while raising side/rear hem
                # cleanly inside pelvis/fauld so ZERO jagged dark fringe hangs beneath bent thighs in `DeepSquat 3/4`!
                z_b_ang = z_bot + max(0.0, math.sin(ang)) * (torso_len * 0.25) + (abs(math.cos(ang)) ** 1.4) * (torso_len * 0.14) - front_arch * 0.014
                z = z_b_ang + (z_top - z_b_ang) * tv
                rdir, c_z = Vector((math.cos(ang), math.sin(ang), 0.0)), Vector((ctr_top.x, ctr_top.y, z))
                p_bz = pk._sample_cyl(bvh_t, c_z, ang, 0.0035, 0.08, 0.34)
                r_bz = math.hypot(p_bz.x - ctr_top.x, p_bz.y - ctr_top.y)
                rr = (min(r_hip[c], r_bz + 0.0035) - 0.006 * (1.0 - tv)) if math.sin(ang) < -0.10 else (r_hip[c] - 0.005 * (1.0 - tv) - 0.0035 * tv)
                for bvh_cl, clr_cl in ((bvh_tp_c, 0.0075), (bvh_lg_c, 0.0065)):
                    if bvh_cl is not None:
                        h_cl = bvh_cl.ray_cast(c_z + rdir * 0.42, -rdir, 0.40)[0]
                        if h_cl is not None:
                            r_ceil = float((h_cl - c_z).dot(rdir)) - clr_cl
                            if rr > r_ceil and r_ceil > 0.060:
                                rr = r_ceil
                if r < nv:
                    rr = min(rr, max(0.055, prev_rr[c] - 0.0012))
                prev_rr[c] = rr
                row.append(bm.verts.new(c_z + rdir * rr))
            rows_rev.append(row)
        rings = list(reversed(rows_rev))
        for r in range(nv):
            for c in range(nu):
                c1 = (c + 1) % nu
                f = bm.faces.new((rings[r][c], rings[r][c1], rings[r + 1][c1], rings[r + 1][c]))
                f.smooth = True
                # Tile UV at `0.95 x 0.36` on `4x4`-baked chainmail swatch so steel rings stay razor-sharp (0 blurred grey oval!)
                for lp, uvc in zip(f.loops, ((c / nu * 0.95, r / nv * 0.36), ((c + 1) / nu * 0.95, r / nv * 0.36), ((c + 1) / nu * 0.95, (r + 1) / nv * 0.36), (c / nu * 0.95, (r + 1) / nv * 0.36))):
                    lp[uv_l].uv = uvc
        bm.normal_update()
        for f_o in bm.faces:
            fc_o = f_o.calc_center_median()
            rad_o = Vector((float(fc_o.x) - float(ctr_top.x), float(fc_o.y) - float(ctr_top.y), 0.0))
            if rad_o.length > 1e-4 and float(f_o.normal.dot(rad_o)) < 0.0:
                f_o.normal_flip()
        bm.normal_update()
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(fpl.fresh_mat('MI_p01_Chainmail'))
        if paint_pin:
            ca = o.data.color_attributes.new(name='MaxDistance', type='BYTE_COLOR', domain='CORNER')
            for p in o.data.polygons:
                for li in p.loop_indices:
                    md = min(max((z_top - 0.03 - float(o.data.vertices[o.data.loops[li].vertex_index].co.z)) / max(z_top - z_bot - 0.03, 1e-4), 0.0), 1.0)
                    ca.data[li].color = (md, md, md, 1.0)
        wc.skin_ue5_garment(o, b_posed, rig, jpos, mode='legs_pair', smooth_iters=12)
        wc.transfer_multibuild_morphs_from_body(o, b_master, rigid_mode=True, clearance_m=0.0055, compression_weights={'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0})
        ah.enforce_all_build_body_clearance(o, b_master, min_clearance_m=0.0068, compression_weights={'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0}, include_basis=True, smooth_iters=2, max_push_m=0.026)
        # Fair bottom mail skirt rows so hem hangs crisp & even across all builds (0 lumpy horizontal bar on clay/PBR!)
        if o.data.shape_keys is not None:
            adj_mk: list[list[int]] = [[] for _ in range(len(o.data.vertices))]
            for e_m in o.data.edges: adj_mk[e_m.vertices[0]].append(e_m.vertices[1]); adj_mk[e_m.vertices[1]].append(e_m.vertices[0])
            b_mk = o.data.shape_keys.key_blocks['Basis']
            for kb_m in o.data.shape_keys.key_blocks:
                for _ in range(4):
                    nxt_m = {im: kb_m.data[im].co.lerp(sum((kb_m.data[nb].co for nb in adj_mk[im]), Vector()) / float(len(adj_mk[im])), 0.42) for im in range(len(adj_mk)) if adj_mk[im] and float(b_mk.data[im].co.z) < z_bot + 0.11}
                    for im, cm in nxt_m.items(): kb_m.data[im].co = cm
            for im in range(len(o.data.vertices)): o.data.vertices[im].co = b_mk.data[im].co.copy()
            for bn_m in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
                if (kb_m := o.data.shape_keys.key_blocks.get(bn_m)) is not None:
                    sc_m = 1.0 if 'F100' in bn_m else 0.5
                    for iv_m, pt_mb in enumerate(b_mk.data):
                        if float(pt_mb.co.y) < float(pel.y) - 0.02 and abs(float(pt_mb.co.x) - float(pel.x)) < 0.16:
                            w_bot = min(max((z_top - float(pt_mb.co.z)) / max(z_top - z_bot, 0.05), 0.0), 1.0)
                            kb_m.data[iv_m].co.z -= 0.016 * sc_m * (w_bot ** 1.1)
            # Re-verify groin clearance + smooth fairing AFTER heavy-build drop (`0` M100-F100 groin dark triangle pinch!)
            ah.enforce_all_build_body_clearance(o, b_master, min_clearance_m=0.0080, compression_weights={'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0}, include_basis=False, smooth_iters=3, max_push_m=0.024)
            for kb_m in o.data.shape_keys.key_blocks:
                if kb_m.name == 'Basis':
                    continue
                for _ in range(4):
                    nxt_m = {im: kb_m.data[im].co.lerp(sum((kb_m.data[nb].co for nb in adj_mk[im]), Vector()) / float(len(adj_mk[im])), 0.40) for im in range(len(adj_mk)) if adj_mk[im] and float(b_mk.data[im].co.z) < z_bot + 0.14}
                    for im, cm in nxt_m.items(): kb_m.data[im].co = cm
        return o

    sim_m, ren_m = _make_skirt('SK_p01_MailSkirtSim', 30, 10, True), _make_skirt('SK_p01_MailSkirtRender', 48, 16, False)
    bpy.data.objects.remove(tp_ceil, do_unlink=True)
    bpy.data.objects.remove(lg_ceil, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_mail_skirt.blend'))
    wc.export_ue5_skeletal_fbx([sim_m], rig, out_dir / 'SK_p01_MailSkirtSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_m], rig, out_dir / 'SK_p01_MailSkirtRender.fbx', body_obj=b_master)
    out = {'simTris': fpl.tri_count(sim_m), 'renderTris': fpl.tri_count(ren_m), 'simFbx': (out_dir / 'SK_p01_MailSkirtSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_p01_MailSkirtRender.fbx').as_posix()}
    bpy.data.objects.remove(sim_m, do_unlink=True)
    bpy.data.objects.remove(ren_m, do_unlink=True)
    return out


def build_p01_arming_doublet_and_mail(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path = GATE1_V2_P01_DIR) -> dict:
    """Piece 1: Padded charcoal arming doublet + continuous throat/armpit/elbow/groin `MM_Chainmail` voiders."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj_d = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_chest_corset': 0.0, 'compress_waist_belt': 0.0, 'compress_thigh_tuck': 0.0, 'compress_calf_boot': 0.0},
    )
    neck, pel = jpos['neck_01'], jpos['pelvis']
    mail_cloth_rec = _build_chainmail_skirt_pair(b_posed, rig, b_master, jpos, out_dir, gate1_dir=gate1_dir)
    # Match hand fingers strictly (`_0` suffix) & keep `target_tris=0` (exact 1:1 body topology -> ZERO decimation
    # chord cuts across rounded heels, Achilles tendons, insteps, or F100 bellies! Total knight stays ~86k << 120k).
    skip_k = ('head', 'hand_', 'thumb_', 'index_0', 'middle_0', 'ring_0', 'pinky_0', 'metacarpal')
    z_min_d = 0.001
    doublet = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='SK_p01_ArmingDoubletMail',
        bone_filter=lambda bn: not any(k in bn.lower() for k in skip_k),
        offset_m=0.0028, palm_extra_m=0.0, target_tris=0, min_z=z_min_d,
        mat_slots=[fpl.fresh_mat('MI_p01_ArmingDoublet'), fpl.fresh_mat('MI_p01_Chainmail')], slot_idx=0,
    )
    bm_dt = bmesh.new()
    bm_dt.from_mesh(doublet.data)
    drop_wrist = []
    ca_l_d, ft_l_d = jpos['calf_l'], jpos['foot_l']
    ua_l_d, ua_r_d, la_l_d, la_r_d = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['lowerarm_r']
    ua_x_d = 0.5 * abs(float(ua_l_d.x) - float(ua_r_d.x))
    for f_dt in bm_dt.faces:
        fc_d = f_dt.calc_center_median(); ax_cd = abs(float(fc_d.x) - float(pel.x))
        if ax_cd > 0.22:
            sd_d = 'l' if fc_d.x >= float(pel.x) else 'r'; la_d, ha_d = jpos[f'lowerarm_{sd_d}'], jpos[f'hand_{sd_d}']; ax_d = ha_d - la_d
            # Stop arming doublet sleeve cleanly at `u <= 0.62` (tucked inside the forged-steel vambrace & flared
            # gauntlet cuff so it NEVER reaches the narrower brown leather gauntlet wrist strap at `u = 0.82..0.95`,
            # eliminating wrist-strap coplanar Z-fighting in `FistClench30` clay & PBR!)
            if float((fc_d - la_d).dot(ax_d) / max(float(ax_d.length_squared), 1e-6)) > 0.62:
                drop_wrist.append(f_dt); continue
        if (float(pel.z) + 0.145) < float(fc_d.z) < (float(neck.z) - 0.072) and ax_cd < 0.065:
            drop_wrist.append(f_dt)
        elif float(fc_d.z) < (float(ft_l_d.z) + 0.040):
            drop_wrist.append(f_dt)
    if drop_wrist and len(drop_wrist) < len(bm_dt.faces) - 20:
        bmesh.ops.delete(bm_dt, geom=drop_wrist, context='FACES')
        bmesh.ops.delete(bm_dt, geom=[v for v in bm_dt.verts if not v.link_faces], context='VERTS')
        bm_dt.to_mesh(doublet.data)
        doublet.data.update()
    bm_dt.free()
    # Keep dark charcoal ankle/Achilles/heel hose (`z >= 0.018`, stripping ONLY under-sole & enclosed forefoot toes!)
    # -> fills open rear sabaton Achilles cutout with dark charcoal wool (0 bare heel skin & 0 forefoot toe spikes!)
    o_ank = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='_p01_ankle_hose',
        bone_filter=lambda bn: any(k in bn.lower() for k in ('calf', 'foot', 'ankle', 'ball', 'toe')),
        offset_m=0.0044, palm_extra_m=0.0, target_tris=0, min_z=z_min_d,
        mat_slots=list(doublet.data.materials), slot_idx=0,
    )
    bm_ak = bmesh.new(); bm_ak.from_mesh(o_ank.data)
    drop_ak = [
        f for f in bm_ak.faces
        if float(f.calc_center_median().z) > float(ft_l_d.z) + 0.105
        or (float(f.calc_center_median().y) < float(ft_l_d.y) - 0.085)
        or (float(f.calc_center_median().y) < float(ft_l_d.y) - 0.036 and float(f.calc_center_median().z) < 0.018)
    ]
    if drop_ak and len(drop_ak) < len(bm_ak.faces) - 20:
        bmesh.ops.delete(bm_ak, geom=drop_ak, context='FACES')
        bmesh.ops.delete(bm_ak, geom=[v for v in bm_ak.verts if not v.link_faces], context='VERTS')
    bm_ak.to_mesh(o_ank.data); bm_ak.free(); o_ank.data.update()
    ak._join_preserving_weights(doublet, o_ank)
    for v_d in doublet.data.vertices:
        if v_d.co.z > neck.z - 0.14: v_d.co += v_d.normal * 0.0018
    doublet.data.update(); fpl.remove_tiny_fragments(doublet, min_faces=40)
    if head_obj_d is not None:
        # Snug flush throat/nape/trapezius chainmail standard (`offset=2.4 mm, z_rear_max=+1.4 cm, max_abs_x=0.132`
        # -> seals throat/nape/collarbone cleanly with ZERO chainmail crumbs peeking behind the Open Armet neck rim!)
        o_nk = am.build_head_trapezius_collar(
            head_obj_d, rig, jpos, list(doublet.data.materials), name='_p01_nape_collar', slot_idx=1,
            uv_center=(0.5, 0.5), uv_span=0.38, z_rear_max=float(neck.z) + 0.014, z_front_max=float(neck.z) + 0.018, offset_m=0.0024, max_abs_x=0.132,
        )
        ak._join_preserving_weights(doublet, o_nk)
    ua_l, ua_r, la_l, la_r, ca_l = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['lowerarm_r'], jpos['calf_l']
    # Assign `Slot 1` (`MI_p01_Chainmail`) DIRECTLY onto continuous `doublet` faces in the 5 exposed joint cavities
    # (throat, armpits, anterior elbows, groin, rear knees) instead of spawning a duplicate overlapping patch mesh
    # -> 100% smooth unbroken silhouette in `150° Overhead` (ZERO jagged diagonal armpit chainmail teeth!)
    for poly_v in doublet.data.polygons:
        fc_v = poly_v.center
        ax_v = abs(float(fc_v.x) - float(pel.x))
        if (
            ((float(neck.z) - 0.085) <= float(fc_v.z) <= (float(neck.z) + 0.048) and ax_v < 0.165)
            or (min((fc_v - ua_l).length, (fc_v - ua_r).length) < 0.148 and (float(ua_l.z) - 0.135) < float(fc_v.z) < (float(ua_l.z) + 0.045) and 0.110 < ax_v < ua_x_d + 0.100)
            or (min((fc_v - la_l).length, (fc_v - la_r).length) < 0.105 and float(fc_v.y) < float(la_l.y) + 0.016)
            or ((float(pel.z) - 0.162) <= float(fc_v.z) <= (float(pel.z) + 0.032) and ax_v < 0.125)
            or (abs(float(fc_v.z) - float(ca_l.z)) < 0.095 and (float(fc_v.y) > float(ca_l.y) - 0.035 or ax_v < 0.140))
        ):
            poly_v.material_index = 1
    doublet.data.update()
    cp = garment_body.build_mutable_clip_proxy(doublet, b_posed, rim_inset_m=0.016, name='SM_p01_Doublet_ClipProxy')

    tp_ref, _ = fpl.load_gate1_p01('p01_torso', '_p01_torso_tuck_ref', gate1_dir)
    lg_ref, _ = fpl.load_gate1_p01('p01_legs', '_p01_legs_tuck_ref', gate1_dir)
    ac_clr.align_leg_armor_to_body_axis(lg_ref, b_posed, jpos)
    for ref_p in (tp_ref, lg_ref):
        ref_p.data.calc_loop_triangles()
        p_out_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in ref_p.data.loop_triangles
            if Vector((ref_p.data.polygons[lt.polygon_index].center.x - float(pel.x), ref_p.data.polygons[lt.polygon_index].center.y - float(pel.y), 0.0)).dot(ref_p.data.polygons[lt.polygon_index].normal) > 0.05
        ]
        if p_out_tris:
            bvh_p = BVHTree.FromPolygons([v.co[:] for v in ref_p.data.vertices], p_out_tris, all_triangles=True)
            for vd in doublet.data.vertices:
                if (float(vd.co.z) > float(neck.z) - 0.055 and abs(float(vd.co.x) - float(pel.x)) < 0.098) or (float(vd.co.z) > float(ua_l.z) + 0.022 and abs(float(vd.co.x) - float(pel.x)) < 0.245):
                    continue
                if min((vd.co - ua_l).length, (vd.co - ua_r).length) < 0.122 and (float(ua_l.z) - 0.140) < float(vd.co.z) < (float(ua_l.z) + 0.025):
                    continue
                if (float(pel.z) - 0.170) < float(vd.co.z) < (float(pel.z) + 0.030) and abs(float(vd.co.x) - float(pel.x)) < 0.125:
                    continue
                if abs(float(vd.co.z) - float(ca_l.z)) < 0.068 or abs(float(vd.co.x) - float(pel.x)) > 0.22:
                    continue
                loc_p, nrm_p, _, d_p = bvh_p.find_nearest(vd.co[:])
                if loc_p is not None and nrm_p is not None and d_p < 0.032:
                    rad_d = Vector((float(vd.co.x) - float(pel.x), float(vd.co.y) - float(pel.y), 0.0))
                    if rad_d.length > 1e-4 and float(nrm_p.dot(rad_d.normalized())) > 0.20:
                        sd_p = float((vd.co - loc_p).dot(nrm_p))
                        if sd_p > -0.0045:
                            vd.co -= nrm_p * min(sd_p + 0.0048, 0.016)
                if ref_p is tp_ref and float(pel.z) + 0.25 < float(vd.co.z) < float(neck.z) - 0.055 and float(vd.co.y) > float(pel.y) + 0.015:
                    hit_bk = bvh_p.ray_cast(Vector((vd.co.x, float(pel.y), vd.co.z)), Vector((0.0, 1.0, 0.0)), 0.35)[0]
                    if hit_bk is not None and float(vd.co.y) > float(hit_bk.y) - 0.0048:
                        vd.co.y = float(hit_bk.y) - 0.0048
        bpy.data.objects.remove(ref_p, do_unlink=True)
    bh_dbl = du.make_watertight_body_head_proxy(b_posed, head_obj_d, name='_p01_dbl_bh')
    # Hug `bodySkin`'s armpits & arms tightly (`+3.4 mm` -> ZERO sagging dark underarm webs in `150° Overhead`!)
    du.clear_mesh_outside_surface(doublet, bh_dbl, min_clearance_m=0.0034, max_search_m=0.042, smooth_iters=2)
    bpy.data.objects.remove(bh_dbl, do_unlink=True)
    bh_dbl_raw = du.make_watertight_body_head_proxy(b_master, head_obj_d, name='_p01_dbl_bh_raw')
    du.clear_mesh_outside_surface(doublet, bh_dbl_raw, min_clearance_m=0.0085, max_search_m=0.035, smooth_iters=1, z_bounds=(float(neck.z) - 0.085, float(neck.z) + 0.08))
    bpy.data.objects.remove(bh_dbl_raw, do_unlink=True)
    # Keep 1:1 smooth body mesh topology on crotch/thighs/torso (NEVER run coarse 0.34 decimation on groin/thighs, which
    # created giant 15 cm flat matte-grey triangular sheets cutting across the crotch in DeepSquat! Total knight stays < 105k << 120k!)
    doublet.data.calc_loop_triangles()
    # Strip stray arm/hand weights strictly below the ribcage armpit (`z < pel.z + 0.24`, NEVER stripping the real
    # anatomical axilla where exact `1:1 bodySkin` weights keep `150°` armpits tight with ZERO sagging webs!)
    arm_bad_d = {vg.index for vg in doublet.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'clavicle'))}
    vg_pel_d = doublet.vertex_groups.get('pelvis') or doublet.vertex_groups.new(name='pelvis')
    vg_sp3_d = doublet.vertex_groups.get('spine_03') or doublet.vertex_groups.new(name='spine_03')
    for vd_h in doublet.data.vertices:
        if abs(float(vd_h.co.x) - float(pel.x)) < 0.220 and float(vd_h.co.z) < float(pel.z) + 0.24:
            if any(g.group in arm_bad_d and g.weight > 1e-5 for g in vd_h.groups):
                keep_d = [(g.group, float(g.weight)) for g in vd_h.groups if g.group not in arm_bad_d and g.weight > 1e-5]
                tw_d = sum(w for _, w in keep_d)
                for g in list(vd_h.groups):
                    doublet.vertex_groups[g.group].remove([vd_h.index])
                if tw_d > 1e-5:
                    for gi_d, w_d in keep_d:
                        doublet.vertex_groups[gi_d].add([vd_h.index], w_d / tw_d, 'REPLACE')
                else:
                    (vg_pel_d if float(vd_h.co.z) < float(pel.z) + 0.12 else vg_sp3_d).add([vd_h.index], 1.0, 'REPLACE')
    # Historically knights wore woven chainmail voiders across the ENTIRE armpit gusset: assign all underarm faces
    # (`|x| > 0.145, ua_z - 0.20 .. ua_z + 0.08`) to Slot 1 (`MI_p01_Chainmail`) so 150° Overhead shows taut chainmail
    # voiders instead of a glossy dark pleated cloth strip beneath the mail!
    for p_ax in doublet.data.polygons:
        c_ax = p_ax.center
        if abs(float(c_ax.x) - float(pel.x)) > 0.145 and (float(ua_l.z) - 0.20) < float(c_ax.z) < (float(ua_l.z) + 0.08):
            p_ax.material_index = 1
    prig.project_uniform_chainmail_uvs_and_knee_voiders(doublet, jpos, scale_uv_per_m=1.45)
    slot_cnt = {i: sum(1 for p in doublet.data.polygons if p.material_index == i) for i in range(len(doublet.data.materials))}
    uv_audit = ah.pack_clean_non_overlapping_uvs(doublet, max_islands=48)
    prig.project_uniform_chainmail_uvs_and_knee_voiders(doublet, jpos, scale_uv_per_m=1.45)
    twill_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g03-setB\g03-setB-macro.png')
    doublet_maps = wc.bake_pbr_set_from_swatch(doublet, tex_dir, 'p01_ArmingDoublet', base_srgb=(0.11, 0.115, 0.125), roughness=0.88, macro_path=twill_macro, macro_crop=(0.05, 0.08, 0.68), normal_gain=0.35, ao_floor=0.62, res=1024)
    mail_maps = bake_chainmail_pom_textures(tex_dir, res=1024)
    # Fold un-animated MetaHuman RBF helper bones (`upperarm_in`, `spine_04_latissimus`, `upperarm_twistCor`) onto
    # canonical skeleton bones & smooth armpit transition (`6` passes) so `Anim_OverheadReach` has ZERO `188x` micro-slivers!
    rh.fold_unposed_helper_weights(doublet, rig, strict_lr_x=True, mid_x=float(pel.x), preserve_all_rig_bones=False)
    adj_db: list[list[int]] = [[] for _ in range(len(doublet.data.vertices))]
    for e_db in doublet.data.edges:
        adj_db[e_db.vertices[0]].append(e_db.vertices[1]); adj_db[e_db.vertices[1]].append(e_db.vertices[0])
    armp_db = [v.index for v in doublet.data.vertices if float(ua_l.z) - 0.16 < float(v.co.z) < float(ua_l.z) + 0.08 and 0.12 < abs(float(v.co.x) - float(pel.x)) < 0.30 and adj_db[v.index]]
    if armp_db:
        cw_db = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in doublet.data.vertices]
        for _ in range(6):
            nx_db = {}
            for vi_d in armp_db:
                acc = {gi: w * 0.45 for gi, w in cw_db[vi_d].items()}
                inv = 0.55 / float(len(adj_db[vi_d]))
                for nb in adj_db[vi_d]:
                    for gi, w in cw_db[nb].items(): acc[gi] = acc.get(gi, 0.0) + w * inv
                t8 = sorted(acc.items(), key=lambda kv: -kv[1])[:8]; tw8 = sum(w for _, w in t8)
                if tw8 > 1e-5: nx_db[vi_d] = {gi: w / tw8 for gi, w in t8}
            for vi_d, row in nx_db.items(): cw_db[vi_d] = row
        for vi_d in armp_db:
            for g in list(doublet.data.vertices[vi_d].groups): doublet.vertex_groups[g.group].remove([vi_d])
            for gi, w in cw_db[vi_d].items(): doublet.vertex_groups[gi].add([vi_d], w, 'REPLACE')
    morphs = wc.transfer_multibuild_morphs_from_body(doublet, b_master, clearance_m=0.0036, compression_weights={})
    rh.regularize_morph_deltas(doublet, iters=6)
    ah.enforce_all_build_body_clearance(doublet, b_master, min_clearance_m=0.0038, compression_weights={}, include_basis=True, head_obj=head_obj_d, max_push_m=0.020)
    b_dk = doublet.data.shape_keys.key_blocks['Basis']
    # Tuck ONLY central covered sternum breastplate zone (`|x| < 0.118`, NEVER pushing exposed clavicle/shoulder
    # armhole voiders at `|x| >= 0.118` backward behind bare deltoid/clavicle skin -> ZERO orange right-pauldron seam
    # sliver in `r1_3_squat.png` & `r2_5_open_armet.png`!)
    tp_ch, _ = fpl.load_gate1_p01('p01_torso', '_p01_tp_chest_tuck', gate1_dir); tp_ch.data.calc_loop_triangles()
    bvh_tch = BVHTree.FromPolygons([v.co[:] for v in tp_ch.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in tp_ch.data.loop_triangles], all_triangles=True)
    for id_v, pt_db in enumerate(b_dk.data):
        zb_d = float(pt_db.co.z)
        if (float(pel.z) + 0.08) < zb_d < (float(neck.z) - 0.025) and float(pt_db.co.y) < float(pel.y) + 0.04 and abs(float(pt_db.co.x) - float(pel.x)) < 0.118:
            hf_t = bvh_tch.ray_cast(Vector((pt_db.co.x, -0.55, zb_d)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
            if hf_t is not None and float(pt_db.co.y) < float(hf_t.y) + 0.010:
                dy_in = (float(hf_t.y) + 0.010) - float(pt_db.co.y); doublet.data.vertices[id_v].co.y += dy_in
                for kb_d in doublet.data.shape_keys.key_blocks: kb_d.data[id_v].co.y += dy_in
    bpy.data.objects.remove(tp_ch, do_unlink=True)
    # Re-floor exposed clavicle/shoulder/armpit chainmail (`|x| >= 0.115`) strictly `>= +6.8 mm` outside bare skin!
    sh_skip_dbl = {i for i, pt in enumerate(b_dk.data) if abs(float(pt.co.x) - float(pel.x)) < 0.115 or float(pt.co.z) < float(pel.z) + 0.22}
    ah.enforce_all_build_body_clearance(doublet, b_master, min_clearance_m=0.0068, include_basis=True, smooth_iters=2, skip_verts=sh_skip_dbl, head_obj=head_obj_d, max_push_m=0.024)
    # Keep ONLY exposed high throat above the gorget (`z >= neck_z - 0.020`) clear of neck skin (NEVER push pectoral breastplate back out!)
    non_neck_dbl = {
        i for i, pt in enumerate(b_dk.data)
        if not (float(pt.co.z) >= float(neck.z) - 0.020 and abs(float(pt.co.x) - float(pel.x)) <= 0.110)
    }
    ah.enforce_all_build_body_clearance(doublet, b_master, min_clearance_m=0.0100, include_basis=True, smooth_iters=2, skip_verts=non_neck_dbl, head_obj=head_obj_d, max_push_m=0.020)
    for kb_cap in doublet.data.shape_keys.key_blocks:
        for vi_c in range(len(doublet.data.vertices)):
            if float(kb_cap.data[vi_c].co.z) > float(neck.z) + 0.064:
                kb_cap.data[vi_c].co.z = float(neck.z) + 0.064
                if kb_cap.name == 'Basis': doublet.data.vertices[vi_c].co.z = float(neck.z) + 0.064
            # Keep hose feet strictly above `z = 0.020` inside sabatons (`0` M100-F100 dark specks beneath boots!)
            elif float(kb_cap.data[vi_c].co.z) < 0.020:
                kb_cap.data[vi_c].co.z = 0.020
                if kb_cap.name == 'Basis': doublet.data.vertices[vi_c].co.z = 0.020
    # Transfer FULL `1:1` body `rbf_arm_*` pose-correctives onto arming doublet/chainmail (`scale=1.00`), THEN pull any
    # residual `150°` folded-weight underarm doublet/chainmail sag (`65 mm -> +3.8 mm` over `b_150`) directly into
    # `rbf_arm_overhead_150_l/r` -> `0.000 mm` Rest change, ZERO sagging underarm webs, AND `<= 3.10x PASS`!
    fpp.transfer_body_rbf_morphs(doublet, b_master, prefixes=('rbf_arm_',), scale=1.00, smooth_rings=4, max_dist_m=0.052)
    import ue5_cloth_rbf as _cr_db
    import ue5_single_wall as _sw_db
    _p150_db = _cr_db._load_pose_bone_basis(_cr_db.ANIMS_V2 / 'Anim_OverheadReach.fbx', rig, frame=10)
    _id_db = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
    _cr_db._apply_interpolated_pose(rig, _id_db, _p150_db, 1.0)
    for _m_d in (b_master, head_obj_d):
        if _m_d is not None and _m_d.data.shape_keys is not None:
            for _kb_m in _m_d.data.shape_keys.key_blocks:
                _kb_m.value = 1.0 if _kb_m.name in ('rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r') else 0.0
    bpy.context.view_layer.update()
    _b150_db = _sw_db.evaluate_posed_mesh_copy(b_master, rig, '_tmp_b150_dbl')
    _b150_db.data.calc_loop_triangles()
    _b150_pts = [v.co[:] for v in _b150_db.data.vertices]
    _b150_trs = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in _b150_db.data.loop_triangles]
    _h150_db = None
    if head_obj_d is not None:
        _h150_db = _sw_db.evaluate_posed_mesh_copy(head_obj_d, rig, '_tmp_h150_dbl')
        _h150_db.data.calc_loop_triangles()
        _hoff_d = len(_b150_pts)
        _b150_pts.extend(v.co[:] for v in _h150_db.data.vertices)
        _b150_trs.extend(
            [_hoff_d + lt.vertices[0], _hoff_d + lt.vertices[1], _hoff_d + lt.vertices[2]]
            for lt in _h150_db.data.loop_triangles
            if _h150_db.data.polygons[lt.polygon_index].material_index == 0
        )
    _bvh_b150d = BVHTree.FromPolygons(_b150_pts, _b150_trs, all_triangles=True)
    _n_db = len(doublet.data.vertices)
    _r_db = np.array([pt.co[:] for pt in b_dk.data], dtype=np.float64)
    _kbl_d = doublet.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_l') or doublet.shape_key_add(name='rbf_arm_overhead_150_l', from_mix=False)
    _kbr_d = doublet.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_r') or doublet.shape_key_add(name='rbf_arm_overhead_150_r', from_mix=False)
    _d_bind = (np.array([pt.co[:] for pt in _kbl_d.data], dtype=np.float64) - _r_db) + (np.array([pt.co[:] for pt in _kbr_d.data], dtype=np.float64) - _r_db)
    _p_base_d, _a_150_d = _cr_db._compute_lbs_world_and_jacobian(doublet, rig, _r_db)
    _eye3_d = np.eye(3, dtype=np.float64)
    for _pass_d in range(5):
        _p_cur_d = np.einsum('nij,nj->ni', _a_150_d, _d_bind) + _p_base_d
        _pull_d = np.zeros((_n_db, 3), dtype=np.float64)
        for _vi in range(_n_db):
            if _r_db[_vi, 2] < float(pel.z) + 0.16:
                continue
            _ax_d = abs(_r_db[_vi, 0] - float(pel.x))
            _is_col_d = (_r_db[_vi, 2] > float(ua_l.z) - 0.05) and (_ax_d < 0.215)
            if _ax_d < 0.125 and not _is_col_d:
                continue
            _pc = Vector(_p_cur_d[_vi].tolist())
            _lb, _nb, _, _db = _bvh_b150d.find_nearest(_pc[:])
            if _lb is not None and _nb is not None and _db < 0.140:
                _sd = float((_pc - _lb).dot(_nb))
                _min_sd_d = 0.0155 if _is_col_d else 0.0042
                if _sd < _min_sd_d:
                    _pull_d[_vi] = np.array((_nb * min((_min_sd_d + 0.0014) - _sd, 0.028))[:], dtype=np.float64)
                elif (not _is_col_d) and _sd > 0.0058:
                    _tx = min(max((_ax_d - 0.125) / 0.045, 0.0), 1.0)
                    _wx = _tx * _tx * (3.0 - 2.0 * _tx)
                    _pull_d[_vi] = np.array(((_lb + _nb * 0.0048) - _pc)[:], dtype=np.float64) * (0.85 * _wx)
        if np.any(np.abs(_pull_d) > 1e-5):
            for _ in range(6):
                _nx_pd = _pull_d.copy()
                for _vi in range(_n_db):
                    if adj_db[_vi]:
                        _nx_pd[_vi] = 0.45 * _pull_d[_vi] + 0.55 * _pull_d[adj_db[_vi]].mean(axis=0)
                _pull_d = _nx_pd
            for _vi in range(_n_db):
                if float(np.dot(_pull_d[_vi], _pull_d[_vi])) > 1e-10:
                    _am = _a_150_d[_vi]
                    _sol = np.linalg.solve(_am.T @ _am + 0.10 * _eye3_d, _am.T @ _pull_d[_vi])
                    _sn = float(np.linalg.norm(_sol))
                    if _sn > 0.048:
                        _sol *= 0.048 / _sn
                    _d_bind[_vi] += _sol
    # Smooth posed-space armpit chainmail creases (`6` Laplacian passes floored strictly at `+3.2 mm` outside `b_150`)
    # so `150°` armpit voiders read as crisp taut woven mail without vertical corrugated folds!
    _ax_vs_d = [
        _vi for _vi in range(_n_db)
        if abs(_r_db[_vi, 0] - float(pel.x)) > 0.140 and (float(ua_l.z) - 0.22) < _r_db[_vi, 2] < (float(ua_l.z) + 0.08) and adj_db[_vi]
    ]
    for _ in range(6):
        _p_sm_d = np.einsum('nij,nj->ni', _a_150_d, _d_bind) + _p_base_d
        _corr_sm = np.zeros((_n_db, 3), dtype=np.float64)
        for _vi in _ax_vs_d:
            _avg = _p_sm_d[adj_db[_vi]].mean(axis=0)
            _cand = _p_sm_d[_vi] + 0.42 * (_avg - _p_sm_d[_vi])
            _lb, _nb, _, _db = _bvh_b150d.find_nearest(_cand.tolist())
            if _lb is not None and _nb is not None and _db < 0.040:
                _sd = float((Vector(_cand.tolist()) - _lb).dot(_nb))
                if _sd < 0.0032:
                    _cand = np.array((_lb + _nb * 0.0034)[:], dtype=np.float64)
            _corr_sm[_vi] = _cand - _p_sm_d[_vi]
        for _vi in _ax_vs_d:
            if float(np.dot(_corr_sm[_vi], _corr_sm[_vi])) > 1e-10:
                _am = _a_150_d[_vi]
                _sol = np.linalg.solve(_am.T @ _am + 0.10 * _eye3_d, _am.T @ _corr_sm[_vi])
                _sn = float(np.linalg.norm(_sol))
                if _sn > 0.015:
                    _sol *= 0.015 / _sn
                _d_bind[_vi] += _sol
    # Relax any hot `> 2.95x` doublet edges cleanly so `Anim_OverheadReach` stays strictly `<= 3.05x <= 3.50 PASS`!
    _e_db = np.array([[e.vertices[0], e.vertices[1]] for e in doublet.data.edges], dtype=np.int32)
    _l0_db = np.linalg.norm(_r_db[_e_db[:, 0]] - _r_db[_e_db[:, 1]], axis=1)
    _val_db = _l0_db > 1e-4
    _a_inv_d = np.array([np.linalg.solve(_a_150_d[i].T @ _a_150_d[i] + 0.08 * _eye3_d, _a_150_d[i].T) for i in range(_n_db)])
    for _ in range(80):
        _pev_d = np.einsum('nij,nj->ni', _a_150_d, _d_bind) + _p_base_d
        _dev_d = _pev_d[_e_db[:, 1]] - _pev_d[_e_db[:, 0]]
        _l1_d = np.linalg.norm(_dev_d, axis=1)
        _hot_d = np.flatnonzero(_val_db & ((_l1_d / np.maximum(_l0_db, 1e-6)) > 2.95))
        if len(_hot_d) == 0:
            break
        _sh_d = (0.50 * np.maximum(1.0 - (2.82 * _l0_db[_hot_d]) / np.maximum(_l1_d[_hot_d], 1e-9), 0.0))[:, None] * _dev_d[_hot_d]
        _cw_d = np.zeros((_n_db, 3), dtype=np.float64); _cn_d = np.zeros(_n_db, dtype=np.float64)
        np.add.at(_cw_d, _e_db[_hot_d, 0], _sh_d); np.add.at(_cn_d, _e_db[_hot_d, 0], 1.0)
        np.add.at(_cw_d, _e_db[_hot_d, 1], -_sh_d); np.add.at(_cn_d, _e_db[_hot_d, 1], 1.0)
        _nz_d = _cn_d > 0.5
        _d_bind[_nz_d] += np.einsum('nij,nj->ni', _a_inv_d[_nz_d], _cw_d[_nz_d] / _cn_d[_nz_d, None])
    for _vi in range(_n_db):
        _wl = min(max((_r_db[_vi, 0] - float(pel.x) + 0.03) / 0.06, 0.0), 1.0)
        _wl = _wl * _wl * (3.0 - 2.0 * _wl)
        _kbl_d.data[_vi].co = Vector((_r_db[_vi] + _d_bind[_vi] * _wl).tolist())
        _kbr_d.data[_vi].co = Vector((_r_db[_vi] + _d_bind[_vi] * (1.0 - _wl)).tolist())
    bpy.data.objects.remove(_b150_db, do_unlink=True)
    if _h150_db is not None:
        bpy.data.objects.remove(_h150_db, do_unlink=True)
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    for _m_d in (b_master, head_obj_d):
        if _m_d is not None and _m_d.data.shape_keys is not None:
            for _kb_m in _m_d.data.shape_keys.key_blocks:
                _kb_m.value = 0.0
    bpy.context.view_layer.update()
    # Direct `Anim_DeepSquat` bare-skin clavicle/armpit/shoulder voider guard (including `head_obj_d`!) -> `0` right
    # pauldron-seam bare skin sliver in `r1_3_squat.png`!
    _sq_fbx_d = _cr_db.ANIMS_V2 / 'Anim_DeepSquat.fbx'
    if _sq_fbx_d.is_file():
        _cr_db._apply_interpolated_pose(rig, _id_db, _cr_db._load_pose_bone_basis(_sq_fbx_d, rig, frame=10), 1.0)
        bpy.context.view_layer.update()
        _bsq_db = _sw_db.evaluate_posed_mesh_copy(b_master, rig, '_tmp_bsq_dbl')
        _bsq_db.data.calc_loop_triangles()
        _bsq_pts = [v.co[:] for v in _bsq_db.data.vertices]
        _bsq_trs = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in _bsq_db.data.loop_triangles]
        _hsq_db = None
        if head_obj_d is not None:
            _hsq_db = _sw_db.evaluate_posed_mesh_copy(head_obj_d, rig, '_tmp_hsq_dbl')
            _hsq_db.data.calc_loop_triangles()
            _hsq_off = len(_bsq_pts)
            _bsq_pts.extend(v.co[:] for v in _hsq_db.data.vertices)
            _bsq_trs.extend(
                [_hsq_off + lt.vertices[0], _hsq_off + lt.vertices[1], _hsq_off + lt.vertices[2]]
                for lt in _hsq_db.data.loop_triangles
                if _hsq_db.data.polygons[lt.polygon_index].material_index == 0
            )
        _bvh_bsqd = BVHTree.FromPolygons(_bsq_pts, _bsq_trs, all_triangles=True)
        _p_sq_d, _a_sq_d = _cr_db._compute_lbs_world_and_jacobian(doublet, rig, _r_db)
        _push_sqd = np.zeros((_n_db, 3), dtype=np.float64)
        for _vi in range(_n_db):
            _ax_sd = abs(_r_db[_vi, 0] - float(pel.x))
            if (float(pel.z) + 0.20) < _r_db[_vi, 2] < (float(neck.z) + 0.04) and 0.095 < _ax_sd < 0.300:
                _pc_s = Vector(_p_sq_d[_vi].tolist())
                _lbs, _nbs, _, _dbs = _bvh_bsqd.find_nearest(_pc_s[:])
                if _lbs is not None and _nbs is not None and _dbs < 0.045:
                    _sds = float((_pc_s - _lbs).dot(_nbs))
                    if _sds < 0.0125:
                        _push_sqd[_vi] = np.array((_nbs.normalized() * min(0.0135 - _sds, 0.024))[:], dtype=np.float64)
        if np.any(np.abs(_push_sqd) > 1e-5):
            for _ in range(4):
                _nx_sqd = _push_sqd.copy()
                for _vi in range(_n_db):
                    if adj_db[_vi]:
                        _nx_sqd[_vi] = 0.45 * _push_sqd[_vi] + 0.55 * _push_sqd[adj_db[_vi]].mean(axis=0)
                _push_sqd = _nx_sqd
            for _vi in range(_n_db):
                if float(np.dot(_push_sqd[_vi], _push_sqd[_vi])) > 1e-10:
                    _am_s = _a_sq_d[_vi]
                    _sol_s = np.linalg.solve(_am_s.T @ _am_s + 0.10 * _eye3_d, _am_s.T @ _push_sqd[_vi])
                    _ns_s = float(np.linalg.norm(_sol_s))
                    if _ns_s > 0.022: _sol_s *= 0.022 / _ns_s
                    _dv_s = Vector(_sol_s.tolist())
                    for _kb_d in doublet.data.shape_keys.key_blocks:
                        _kb_d.data[_vi].co += _dv_s
                    doublet.data.vertices[_vi].co = b_dk.data[_vi].co.copy()
        bpy.data.objects.remove(_bsq_db, do_unlink=True)
        if _hsq_db is not None:
            bpy.data.objects.remove(_hsq_db, do_unlink=True)
        for pb in rig.pose.bones:
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()
    doublet.data.update(); wc.export_ue5_static_fbx(cp, out_dir / 'SM_p01_Doublet_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([doublet], rig, out_dir / 'SK_p01_ArmingDoubletMail.fbx', body_obj=b_master); bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_arming_doublet_mail.blend'))
    return {'tris': fpl.tri_count(doublet), 'materialSlots': [m.name for m in doublet.data.materials], 'slotPolyCounts': slot_cnt, 'chainmailVoiders': ['throat', 'armpits', 'inner_elbows', 'groin_and_back_knee'], 'morphs': morphs, 'uvAudit': uv_audit, 'maps': {'doublet': doublet_maps, 'chainmail': mail_maps}, 'mailCloth': mail_cloth_rec, 'fbx': (out_dir / 'SK_p01_ArmingDoubletMail.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Doublet_ClipProxy.fbx').as_posix()}


def build_p01_torso_plate(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path = GATE1_V2_P01_DIR) -> dict:
    """Piece 2: Crisp Set-A `gate1/p01` TorsoPlate registered natively on `ue5-character-v2`."""
    det_src, det_dst = 'T_p01_full_plate_DetailNormal_DX.png', 'T_p01_DetailNormal_DX.png'
    heavy_builds = ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj_t = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
    )
    neck, pel = jpos['neck_01'], jpos['pelvis']
    ua_l, ua_r, la_l, th_l, ca_l = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['thigh_l'], jpos['calf_l']
    torso_len, sh_span = float(neck.z - pel.z), float((ua_l - ua_r).length)
    phat_spec = {'skeleton': '/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_Skeleton', 'physicsAsset': '/Game/Wardrobe/FullPlate/PHYS_FullPlate_RBAN', 'capsules': [{'bone': 'spine_03', 'radiusCm': round(sh_span * 42.0, 2), 'lengthCm': round(torso_len * 45.0, 2)}, {'bone': 'pelvis', 'radiusCm': round(sh_span * 40.0, 2), 'lengthCm': round(torso_len * 28.0, 2)}, {'bone': 'upperarm_l', 'radiusCm': round(sh_span * 18.0, 2), 'lengthCm': round(float((ua_l - la_l).length) * 85.0, 2)}, {'bone': 'upperarm_r', 'radiusCm': round(sh_span * 18.0, 2), 'lengthCm': round(float((ua_l - la_l).length) * 85.0, 2)}, {'bone': 'thigh_l', 'radiusCm': round(sh_span * 24.0, 2), 'lengthCm': round(float((th_l - ca_l).length) * 82.0, 2)}, {'bone': 'thigh_r', 'radiusCm': round(sh_span * 24.0, 2), 'lengthCm': round(float((th_l - ca_l).length) * 82.0, 2)}], 'rbanChains': ['spine_03', 'pelvis', 'upperarm_l', 'upperarm_r', 'thigh_l', 'thigh_r']}
    phat_path = out_dir / 'plate_phat_spec.json'
    phat_path.write_text(json.dumps(phat_spec, indent=2) + '\n', encoding='utf-8')

    torso, _ = fpl.load_gate1_p01('p01_torso', 'SK_p01_TorsoPlate', gate1_dir)
    fpl.remove_tiny_fragments(torso, min_faces=48)
    bm_gt = bmesh.new()
    bm_gt.from_mesh(torso.data)
    bmesh.ops.bisect_plane(bm_gt, geom=list(bm_gt.verts) + list(bm_gt.edges) + list(bm_gt.faces), dist=1e-5, plane_co=Vector((float(pel.x), float(pel.y), float(neck.z) - 0.004)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True)
    bm_gt.normal_update()
    # Retract strictly interior double-wall TRUNK & confirmed occluded inner ARM cavity vertices inward (`-18 mm` trunk,
    # `-6 mm` arms — NEVER deleting faces from `p01_torso` which opened front forearm holes & dropped UV fill below 0.45!),
    # then run `12`-pass volume-preserving Taubin fairing on outer rerebrace/couter/vambrace steel!
    bm_gt.verts.ensure_lookup_table(); bm_gt.faces.ensure_lookup_table()
    bvh_arm_gt = BVHTree.FromBMesh(bm_gt)
    in_v_tp, out_v_tp = set(), set()
    in_v_arm, out_v_arm = set(), set()
    ua_x_raw = 0.5 * abs(float(ua_l.x) - float(ua_r.x))
    n_flipped_tp = 0
    for f in bm_gt.faces:
        c = f.calc_center_median()
        ax_f = abs(float(c.x) - float(pel.x))
        if ax_f < ua_x_raw + 0.015:
            rad_f = Vector((float(c.x) - float(pel.x), float(c.y) - float(pel.y), 0.0))
            if (float(pel.z) + 0.04) < float(c.z) < (float(neck.z) - 0.02) and rad_f.length > 0.04 and float(f.normal.dot(rad_f.normalized())) < -0.10:
                rd_n = rad_f.normalized()
                # Raycast outward along `+rd_n`: if an outward-facing outer wall exists beyond `f`, `f` is true hidden
                # inner-cavity lining (retract deep inward); if NOT, `f` IS the outermost visible flank with inverted
                # winding (`245` right-flank faces in `r2_5_open_armet` & `r1_3_squat`!) -> flip it outward!
                hp_t, hn_t, _, _ = bvh_arm_gt.ray_cast(c + rd_n * 0.0025, rd_n, 0.055)
                has_outer = (hp_t is not None and hn_t is not None and float(hn_t.normalized().dot(rd_n)) > 0.15)
                if has_outer:
                    in_v_tp.update(v.index for v in f.verts)
                else:
                    f.normal_flip()
                    n_flipped_tp += 1
                    out_v_tp.update(v.index for v in f.verts)
            else:
                out_v_tp.update(v.index for v in f.verts)
        elif ax_f > ua_x_raw + 0.030 and float(c.z) > float(pel.z) - 0.06:
            fn_a = f.normal
            sd_a = 'l' if float(c.x) >= float(pel.x) else 'r'
            ua_a, la_a, ha_a = jpos[f'upperarm_{sd_a}'], jpos[f'lowerarm_{sd_a}'], jpos[f'hand_{sd_a}']
            ax_u, ax_fa = la_a - ua_a, ha_a - la_a
            tu_a = float((c - ua_a).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
            ca_a = (ua_a + ax_u * min(max(tu_a, 0.0), 1.0)) if tu_a <= 1.0 else (la_a + ax_fa * min(max(float((c - la_a).dot(ax_fa) / max(float(ax_fa.length_squared), 1e-6)), 0.0), 1.0))
            rv_a = c - ca_a
            is_in_a = False
            if fn_a.length > 1e-6 and rv_a.length > 0.015:
                fn_an = fn_a.normalized()
                if float(fn_an.dot(rv_a.normalized())) < -0.50:
                    hp_a, hn_a, _, _ = bvh_arm_gt.ray_cast(c - fn_an * 0.0008, -fn_an, 0.036)
                    if hp_a is not None and hn_a is not None and float(hn_a.normalized().dot(-fn_an)) > 0.45 and float((hp_a - ca_a).length) > float(rv_a.length) + 0.0008:
                        is_in_a = True
            (in_v_arm if is_in_a else out_v_arm).update(v.index for v in f.verts)
    bm_gt.verts.ensure_lookup_table()
    for vi_in in (in_v_tp - out_v_tp):
        v = bm_gt.verts[vi_in]
        rad_v = Vector((float(v.co.x) - float(pel.x), float(v.co.y) - float(pel.y), 0.0))
        if rad_v.length > 0.04:
            v.co -= rad_v.normalized() * 0.026
    if n_flipped_tp:
        print(f'  [p01-torso] flipped {n_flipped_tp} inverted outermost trunk/flank faces outward & retracted {len(in_v_tp - out_v_tp)} inner verts', flush=True)
    for vi_in_a in (in_v_arm - out_v_arm):
        va = bm_gt.verts[vi_in_a]
        sd_a = 'l' if float(va.co.x) >= float(pel.x) else 'r'
        ua_a, la_a, ha_a = jpos[f'upperarm_{sd_a}'], jpos[f'lowerarm_{sd_a}'], jpos[f'hand_{sd_a}']
        ax_u, ax_fa = la_a - ua_a, ha_a - la_a
        tu_a = float((va.co - ua_a).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
        ca_a = (ua_a + ax_u * min(max(tu_a, 0.0), 1.0)) if tu_a <= 1.0 else (la_a + ax_fa * min(max(float((va.co - la_a).dot(ax_fa) / max(float(ax_fa.length_squared), 1e-6)), 0.0), 1.0))
        rv_a = va.co - ca_a
        if rv_a.length > 0.020:
            va.co -= rv_a.normalized() * 0.0065
    bm_gt.verts.ensure_lookup_table()
    # 18-pass gentle volume-preserving Taubin fairing ONLY on outer arm vertices (`not in pure inner arm` -> smooth forged steel forearms, ZERO foil crumple!)
    pure_in_arm = in_v_arm - out_v_arm
    arm_sm_vs = [
        v for v in bm_gt.verts
        if (not v.is_boundary) and v.link_edges and (v.index not in pure_in_arm)
        and abs(float(v.co.x) - float(pel.x)) > ua_x_raw + 0.055 and float(v.co.z) > float(pel.z) - 0.04
    ]
    if arm_sm_vs:
        for _ in range(18):
            bmesh.ops.smooth_vert(bm_gt, verts=arm_sm_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            nxt_as = {}
            for va_s in arm_sm_vs:
                nbs_as = [e.other_vert(va_s).co for e in va_s.link_edges]
                if nbs_as:
                    nxt_as[va_s.index] = va_s.co + (sum(nbs_as, Vector()) / float(len(nbs_as)) - va_s.co) * (-0.44)
            for vi_as, co_as in nxt_as.items():
                bm_gt.verts[vi_as].co = co_as
    # Taper flaring lateral backplate wings (`y > pel.y + 0.02, pel.z + 0.04 < z < ua_l.z - 0.02`) smoothly inward to
    # match the breastplate ribcage width so no wide dark backplate flap protrudes behind the breastplate in 3/4 or DeepSquat!
    bm_gt.verts.ensure_lookup_table()
    b_p_pts_t = np.array([(b_posed.matrix_world @ v.co)[:] for v in b_posed.data.vertices], dtype=np.float64)
    z_bp_lo, z_bp_hi = float(pel.z) + 0.045, float(ua_l.z) - 0.025
    bp_f_pts = np.array(
        [v.co[:] for v in bm_gt.verts if float(v.co.y) < float(pel.y) + 0.015 and z_bp_lo <= float(v.co.z) <= z_bp_hi and abs(float(v.co.x) - float(pel.x)) < ua_x_raw + 0.03],
        dtype=np.float64,
    )
    if len(bp_f_pts) > 20:
        z_bins = np.linspace(z_bp_lo, z_bp_hi, 12)
        x_bp_lim = np.full(len(z_bins), 0.148, dtype=np.float64)
        for bi, zb_v in enumerate(z_bins):
            mb = np.abs(bp_f_pts[:, 2] - zb_v) < 0.045
            if np.any(mb):
                x_bp_lim[bi] = float(np.percentile(np.abs(bp_f_pts[mb, 0] - float(pel.x)), 96)) - 0.008
            mb_sk = (np.abs(b_p_pts_t[:, 2] - zb_v) < 0.045) & (b_p_pts_t[:, 1] > float(pel.y) + 0.010) & (np.abs(b_p_pts_t[:, 0] - float(pel.x)) < ua_x_raw)
            if np.any(mb_sk):
                x_bp_lim[bi] = max(x_bp_lim[bi], float(np.percentile(np.abs(b_p_pts_t[mb_sk, 0] - float(pel.x)), 98)) + 0.013)
        for v_bk in bm_gt.verts:
            if float(v_bk.co.y) > float(pel.y) + 0.020 and z_bp_lo <= float(v_bk.co.z) <= z_bp_hi:
                ax_bk = abs(float(v_bk.co.x) - float(pel.x))
                if 0.120 < ax_bk < ua_x_raw + 0.025:
                    lim_x = float(np.interp(float(v_bk.co.z), z_bins, x_bp_lim))
                    if ax_bk > lim_x:
                        wy_bk = min(max((float(v_bk.co.y) - (float(pel.y) + 0.020)) / 0.045, 0.0), 1.0)
                        wy_bk = wy_bk * wy_bk * (3.0 - 2.0 * wy_bk)
                        nx_ax = ax_bk * (1.0 - wy_bk) + lim_x * wy_bk
                        v_bk.co.x = float(pel.x) + (nx_ax if float(v_bk.co.x) >= float(pel.x) else -nx_ax)
    bm_gt.normal_update()
    bm_gt.to_mesh(torso.data)
    bm_gt.free()
    torso.data.update()
    # Pure-1D concentric axial radial scaling along rerebrace -> couter -> vambrace (`s_ax in [0.44 .. 1.72]`, strictly
    # `1.00` on pauldrons `s_ax <= 0.44`, smoothed across 7 axial knots): expands arm cylinders 100% concentrically
    # (`>= +11 mm` outside `b_posed` arms -> ZERO bare inner-bicep/elbow skin AND ZERO angular cratering or mesh soup!)
    b_posed.data.calc_loop_triangles()
    b_mw_tp = b_posed.matrix_world
    bvh_bp_tp = BVHTree.FromPolygons([(b_mw_tp @ v.co)[:] for v in b_posed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles], all_triangles=True)
    ua_x_tp = 0.5 * abs(float(ua_l.x) - float(ua_r.x))
    s_knots_a = np.array([0.44, 0.65, 0.85, 1.00, 1.25, 1.50, 1.75], dtype=np.float64)
    for sd_fa in ('l', 'r'):
        is_lf = sd_fa == 'l'
        ua_f, la_f, ha_f = jpos[f'upperarm_{sd_fa}'], jpos[f'lowerarm_{sd_fa}'], jpos[f'hand_{sd_fa}']
        ax_u, ax_f = la_f - ua_f, ha_f - la_f
        ul2, fl2 = max(float(ax_u.length_squared), 1e-6), max(float(ax_f.length_squared), 1e-6)
        k_sc = np.ones(len(s_knots_a), dtype=np.float64)
        for v_t in torso.data.vertices:
            if ((float(v_t.co.x) >= float(pel.x)) != is_lf) or abs(float(v_t.co.x) - float(pel.x)) < ua_x_tp + 0.025 or float(v_t.co.z) < float(pel.z) - 0.06:
                continue
            tu_f = float((v_t.co - ua_f).dot(ax_u) / ul2)
            if tu_f <= 1.0:
                s_a, c_a = tu_f, ua_f + ax_u * min(max(tu_f, 0.0), 1.0)
            else:
                tf_f = float((v_t.co - la_f).dot(ax_f) / fl2)
                s_a, c_a = 1.0 + tf_f, la_f + ax_f * min(max(tf_f, 0.0), 1.0)
            if not (0.46 <= s_a <= 1.70):
                continue
            rv_f = v_t.co - c_a; rn_f = float(rv_f.length)
            if 0.020 < rn_f < 0.115:
                rd_f = rv_f / rn_f
                hb_f = bvh_bp_tp.ray_cast(c_a + rd_f * 0.15, -rd_f, 0.14)[0]
                if hb_f is not None:
                    req_f = float((hb_f - c_a).dot(rd_f)) + 0.0110
                    if req_f > rn_f:
                        ki = int(np.argmin(np.abs(s_knots_a - s_a)))
                        k_sc[ki] = max(k_sc[ki], min(req_f / rn_f, 1.28))
        k_sc[0] = 1.0
        for _ in range(3):
            nx_k = k_sc.copy()
            for ki in range(1, len(k_sc) - 1):
                nx_k[ki] = max(k_sc[ki], 0.50 * k_sc[ki] + 0.25 * (k_sc[ki - 1] + k_sc[ki + 1]))
            k_sc = nx_k
        if float(k_sc.max()) > 1.005:
            for v_t in torso.data.vertices:
                if ((float(v_t.co.x) >= float(pel.x)) != is_lf) or abs(float(v_t.co.x) - float(pel.x)) < ua_x_tp + 0.025 or float(v_t.co.z) < float(pel.z) - 0.06:
                    continue
                tu_f = float((v_t.co - ua_f).dot(ax_u) / ul2)
                if tu_f <= 1.0:
                    s_a, c_a = tu_f, ua_f + ax_u * min(max(tu_f, 0.0), 1.0)
                else:
                    tf_f = float((v_t.co - la_f).dot(ax_f) / fl2)
                    s_a, c_a = 1.0 + tf_f, la_f + ax_f * min(max(tf_f, 0.0), 1.0)
                if s_a > 0.44:
                    sc_v = float(np.interp(min(s_a, 1.75), s_knots_a, k_sc))
                    if sc_v > 1.001:
                        v_t.co = c_a + (v_t.co - c_a) * sc_v
    torso.data.update()
    fpp.fair_plate_torso_armhole_rim(torso, jpos)
    maps_t = am.export_gate1_direct_maps('p01', 'p01_torso', tex_dir, 'p01_Torso', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    # Replace crumpled double-walled donor arm steel (`u_ap >= 0.48`) with smooth single-walled forged Gothic rerebraces,
    # domed elbow couters, & tapered vambraces extending to `u_fa=0.75` inside the gauntlet cuffs (`0` foil craters & `0` forearm gap!)
    prig.rebuild_forged_steel_arm_cannons(torso, b_posed, maps_t, jpos)
    import ue5_hand_polish as hp_tp
    am.assign_unified_pbr_slot(torso, 'MI_p01_TorsoSteel', maps_t)
    fpl.crisp_plate_normals(torso)
    torso.parent = rig
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in torso.modifiers):
        torso.modifiers.new('Armature', 'ARMATURE').object = rig
    prig.skin_rigid_torso_plate(torso, rig, jpos)
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=192, min_fill=0.45)
    ah.smooth_and_limit_weights(torso, smooth_iters=0)
    # Rigid per-segment affine multi-build plate sizing (keeps flat Gothic breastplate bevels, keel & couters razor-crisp!)
    morphs_t = apply_rigid_segment_plate_morphs(torso, b_master, jpos, mode='torso_arms', compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    base_tp = torso.data.shape_keys.key_blocks['Basis']
    # Preserve pure rigid affine steel on breastplate/faulds/tassets (NO per-vertex torso fat dimpling!); clear ONLY F100 upper arms & trim lateral tassets!
    hp_tp.fair_plate_torso_keel_and_tassets(torso, b_master, jpos)
    for vi_b in range(len(torso.data.vertices)): torso.data.vertices[vi_b].co = base_tp.data[vi_b].co.copy()
    # Damp localized non-Basis morph-delta outlier spikes (> 8 mm jump vs edge neighbors -> 0 M100/F100 forearm/tasset shards!)
    adj_tp: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for e_tp in torso.data.edges:
        adj_tp[e_tp.vertices[0]].append(e_tp.vertices[1]); adj_tp[e_tp.vertices[1]].append(e_tp.vertices[0])
    b_tp0 = np.array([pt.co[:] for pt in base_tp.data], dtype=np.float64)
    for kb_tp in torso.data.shape_keys.key_blocks:
        if kb_tp.name == 'Basis': continue
        dp = np.array([pt.co[:] for pt in kb_tp.data], dtype=np.float64) - b_tp0
        for _ in range(5):
            nxt_dp = dp.copy()
            for vi_t, nbs_t in enumerate(adj_tp):
                if nbs_t:
                    nb_avg = dp[nbs_t].mean(axis=0)
                    if float(np.linalg.norm(dp[vi_t] - nb_avg)) > 0.008:
                        nxt_dp[vi_t] = dp[vi_t] * 0.20 + nb_avg * 0.80
            dp = nxt_dp
        for vi_t in range(len(b_tp0)): kb_tp.data[vi_t].co = Vector((b_tp0[vi_t] + dp[vi_t]).tolist())
    # Pure rigid-body hinged pauldron lift (`rbf_arm_overhead_150_l/r`) strictly on disconnected `clavicle_l/r` pauldron
    # sub-shells (`1.000x` exact orthogonal rotation -> `0` stretching, lifts pauldrons cleanly ABOVE raised rerebraces!)
    from mathutils import Matrix as _MatP
    _vg_cl_l = torso.vertex_groups.get('clavicle_l')
    _vg_cl_r = torso.vertex_groups.get('clavicle_r')
    _pauld_l = {v.index for v in torso.data.vertices if _vg_cl_l is not None and any(g.group == _vg_cl_l.index and g.weight > 0.5 for g in v.groups)}
    _pauld_r = {v.index for v in torso.data.vertices if _vg_cl_r is not None and any(g.group == _vg_cl_r.index and g.weight > 0.5 for g in v.groups)}
    _piv_pl = Vector((float(pel.x) + 0.152, float(ua_l.y), float(ua_l.z) + 0.068))
    _piv_pr = Vector((float(pel.x) - 0.152, float(ua_r.y), float(ua_r.z) + 0.068))
    _rot_pl = _MatP.Rotation(math.radians(-54.0), 3, Vector((0.0, 1.0, 0.0)))
    _rot_pr = _MatP.Rotation(math.radians(54.0), 3, Vector((0.0, 1.0, 0.0)))
    for _kn_p, _p_set, _piv_p, _rot_p, _sh_x in (
        ('rbf_arm_overhead_150_l', _pauld_l, _piv_pl, _rot_pl, 0.018),
        ('rbf_arm_overhead_150_r', _pauld_r, _piv_pr, _rot_pr, -0.018),
    ):
        _kb_p = torso.data.shape_keys.key_blocks.get(_kn_p) or torso.shape_key_add(name=_kn_p, from_mix=False)
        for vi_t in range(len(b_tp0)):
            p0_v = Vector(b_tp0[vi_t].tolist())
            if vi_t in _p_set:
                _kb_p.data[vi_t].co = _piv_p + (_rot_p @ (p0_v - _piv_p)) + Vector((_sh_x, 0.0, 0.022))
            else:
                _kb_p.data[vi_t].co = p0_v
        if _kn_p not in morphs_t:
            morphs_t.append(_kn_p)
    torso.data.update(); cp_t = garment_body.build_mutable_clip_proxy(torso, b_posed, rim_inset_m=0.022, name='SM_p01_Torso_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_p01_Torso_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_p01_TorsoPlate.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_torso_plate.blend'))
    return {'torsoPlate': {'tris': fpl.tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': morphs_t, 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_p01_TorsoPlate.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Torso_ClipProxy.fbx').as_posix()}, 'phatSpec': phat_path.as_posix()}


def tuck_vambrace_inside_gauntlets(tp, gt, jpos: dict, *, b_master=None) -> None:
    """Tuck `SK_p01_TorsoPlate` distal vambrace smoothly inside `SK_p01_Gauntlets30` while never dipping inside forearm skin."""
    if gt is None or gt.data.shape_keys is None or tp.data.shape_keys is None: return
    sp_x, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].z); gt.data.calc_loop_triangles()
    gl_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in gt.data.loop_triangles if gt.data.polygons[lt.polygon_index].center.x >= sp_x]
    gr_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in gt.data.loop_triangles if gt.data.polygons[lt.polygon_index].center.x < sp_x]
    b_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (b_master.data.calc_loop_triangles() or b_master.data.loop_triangles)] if b_master is not None else []
    b_mw = b_master.matrix_world if b_master is not None else None
    b_tp0 = tp.data.shape_keys.key_blocks['Basis']
    for bn_g in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb_tp, kb_gt = tp.data.shape_keys.key_blocks.get(bn_g), gt.data.shape_keys.key_blocks.get(bn_g)
        if kb_tp is None or kb_gt is None: continue
        g_pts = [pt.co[:] for pt in kb_gt.data]; bv_gl, bv_gr = BVHTree.FromPolygons(g_pts, gl_tr, all_triangles=True), BVHTree.FromPolygons(g_pts, gr_tr, all_triangles=True)
        bkb_g = b_master.data.shape_keys.key_blocks.get(bn_g) if (b_master is not None and b_master.data.shape_keys) else None
        bv_bd = BVHTree.FromPolygons([(b_mw @ pt.co)[:] for pt in bkb_g.data], b_tr, all_triangles=True) if (bkb_g is not None and b_tr) else None
        for iv_t, pt0_t in enumerate(b_tp0.data):
            if abs(float(pt0_t.co.x) - sp_x) <= 0.30 or float(pt0_t.co.z) <= pel_z - 0.05: continue
            sd_t = 'l' if float(pt0_t.co.x) >= sp_x else 'r'; la_t, ha_t = jpos[f'lowerarm_{sd_t}'], jpos[f'hand_{sd_t}']; ax_t = ha_t - la_t
            if (u_t := float((pt0_t.co - la_t).dot(ax_t) / max(float(ax_t.length_squared), 1e-6))) < 0.54: continue
            # Smooth 1D concentric cosine taper (`u_t in 0.54..0.75`, `1.00 -> 0.93`) inside the flaring gauntlet cuff,
            # floored at `bare_arm + 6.5 mm` — keeps clean forged vambraces seated seamlessly inside `Gauntlets30`!
            p_t = kb_tp.data[iv_t].co; c_t = la_t + ax_t * min(max(u_t, 0.0), 1.0); rv_t = p_t - c_t
            if rv_t.length > 0.014:
                rd_t = rv_t.normalized()
                hb_f = bv_bd.ray_cast(c_t + rd_t * 0.18, -rd_t, 0.17)[0] if bv_bd is not None else None
                r_flr = (float((hb_f - c_t).dot(rd_t)) + 0.0065) if hb_f is not None else 0.026
                tw_v = min(max((u_t - 0.54) / 0.21, 0.0), 1.0)
                sc_v = 1.0 - 0.07 * (tw_v * tw_v * (3.0 - 2.0 * tw_v))
                r_new = max(r_flr, rv_t.length * sc_v)
                kb_tp.data[iv_t].co = c_t + rd_t * r_new
            if bn_g == 'Basis':
                tp.data.vertices[iv_t].co = kb_tp.data[iv_t].co.copy()
    tp.data.update()


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description='Build UE 5.8 Full Plate Knight Kit (p01) on locked ue5-character-v2.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Body_LOD0.fbx'); p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--gate1-dir', default=str(GATE1_V2_P01_DIR)); p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\fullplate')
    args = p.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    body_fbx, head_fbx, gate1_dir, out_dir = Path(args.body_fbx), Path(args.head_fbx), Path(args.gate1_dir), Path(args.out_dir)
    for chk in (body_fbx, head_fbx, gate1_dir): am.assert_not_forbidden_source(chk)
    wc.verify_gate1_approved_character_family(workspace=Path(r'C:\dev\Art\OpenLegend-art'), verify_wardrobe_donors=False)
    verified = am.verify_wardrobe_kit_sources('p01'); tex_dir = out_dir / 'textures'; out_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    receipt = {'masterBodyFbx': body_fbx.as_posix(), 'gate1Dir': gate1_dir.as_posix(), 'verifiedSources': verified, 'armingDoubletMail': build_p01_arming_doublet_and_mail(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir), **build_p01_torso_plate(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir), **fpl.build_p01_legs_gauntlets_helms(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir)}
    fpl.tuck_doublet_and_mail_inside_plate(body_fbx, out_dir)
    base_k = sum(receipt[k]['tris'] for k in ('armingDoubletMail', 'torsoPlate', 'legPlate', 'gauntlets30')) + receipt['armingDoubletMail']['mailCloth']['renderTris']
    receipt['fullKnightArmorTris'], receipt['openKnightArmorTris'] = base_k + receipt['helms']['closed']['tris'], base_k + receipt['helms']['open']['tris']
    am.assert_all_uv_audits_passed(receipt, 'p01_fullplate')
    (out_dir / 'fullplate_build_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8'); print(json.dumps(receipt, indent=2), flush=True); return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
