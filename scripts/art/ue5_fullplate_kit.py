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
import ue5_plate_kit as pk  # noqa: E402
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
            cx_lo, cy_lo, dx_lo, dy_lo, sx_lo, sy_lo = _fit_affine_band(lo_b, lo_t, lo_g, extra_f + (0.012 if 'F100' in bn else 0.0), 1.75, 1.95, is_heavy)
            cx_hi, cy_hi, dx_hi, dy_hi, sx_hi, sy_hi = _fit_affine_band(hi_b, hi_t, hi_g, extra_f, 1.48, 1.72, is_heavy)
            if is_heavy:
                sy_hi, dy_hi = max(sy_hi, sy_lo * 0.94), min(dy_hi, dy_lo * 0.86)
                sx_hi = max(sx_hi, sx_lo * 0.88)
            zs = g0[:, 2]; t_ch = np.clip((zs - (pel_z + 0.12)) / 0.26, 0.0, 1.0)
            cx0_v, cy0_v = cx_lo * (1.0 - t_ch) + cx_hi * t_ch, cy_lo * (1.0 - t_ch) + cy_hi * t_ch
            dx_v, dy_v = dx_lo * (1.0 - t_ch) + dx_hi * t_ch, dy_lo * (1.0 - t_ch) + dy_hi * t_ch
            sx_v, sy_v = sx_lo * (1.0 - t_ch) + sx_hi * t_ch, sy_lo * (1.0 - t_ch) + sy_hi * t_ch
            t_ts = np.clip((pel_z + 0.04 - zs) / 0.12, 0.0, 1.0)
            sx_v = sx_v * (1.0 - t_ts) + np.minimum(sx_v, 1.16) * t_ts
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
                for vi in np.flatnonzero(((g0[:, 0] > sp_x + ua_span - 0.03) if is_l else (g0[:, 0] < sp_x - ua_span + 0.03)) & (g0[:, 2] > pel_z + 0.05)):
                    p = g0[vi]; w_arm = min(max((abs(p[0] - sp_x) - (ua_span - 0.03)) / 0.08, 0.0), 1.0); w_arm = w_arm * w_arm * (3.0 - 2.0 * w_arm)
                    tu, tf = float(np.dot(p - ua, ax_u) / lu2), float(np.dot(p - la, ax_f) / lf2)
                    s_val = float(np.clip(tu if tu <= 1.0 else (1.0 + max(tf, 0.0)), 0.0, 2.0))
                    c_seg = np.array([np.interp(s_val, s_knots, c0_a[:, d]) for d in range(3)])
                    sh_seg = np.array([np.interp(s_val, s_knots, sh_a[:, d]) for d in range(3)])
                    out[vi] = tr_pts[vi] * (1.0 - w_arm) + (c_seg + (p - c_seg) * float(np.interp(s_val, s_knots, sr_a)) + sh_seg) * w_arm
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
                clr_th, clr_sh = (0.022 if 'F100' in bn else (0.011 if 'F050' in bn else 0.002)), (0.018 if 'F100' in bn else (0.009 if 'F050' in bn else 0.002))
                xc_leg = (sp_x + 0.002, 0.99) if is_l else (-0.99, sp_x - 0.002)
                def _fit_leg_seg(z0_s: float, z1_s: float, clr_s: float, cap_s: float):
                    zm_s = 0.5 * (z0_s + z1_s)
                    # Evaluate upper & lower halves of this rigid segment and take the enclosing union so tapered lower-thigh/calf steel NEVER exposes medial F100 skin!
                    res_a = _fit_affine_band(bm_s & (b_ref0[:, 2] >= z0_s) & (b_ref0[:, 2] <= zm_s), bt_s & (b_tgt[:, 2] >= z0_s) & (b_tgt[:, 2] <= zm_s), gm_s & (~sab_mask) & (g0[:, 2] >= z0_s) & (g0[:, 2] <= zm_s), clr_s, cap_s, cap_s, is_heavy, x_clamp=xc_leg)
                    res_b = _fit_affine_band(bm_s & (b_ref0[:, 2] >= zm_s) & (b_ref0[:, 2] <= z1_s), bt_s & (b_tgt[:, 2] >= zm_s) & (b_tgt[:, 2] <= z1_s), gm_s & (~sab_mask) & (g0[:, 2] >= zm_s) & (g0[:, 2] <= z1_s), clr_s, cap_s, cap_s, is_heavy, x_clamp=xc_leg)
                    return (0.5 * (res_a[0] + res_b[0]), 0.5 * (res_a[1] + res_b[1]), (min(res_a[2], res_b[2]) if is_l else max(res_a[2], res_b[2])) if is_heavy else 0.5 * (res_a[2] + res_b[2]), 0.5 * (res_a[3] + res_b[3]), max(res_a[4], res_b[4]), max(res_a[5], res_b[5]))
                cx_t, cy_t, dx_t, dy_t, sx_t, sy_t = _fit_leg_seg(ca_z + 0.05, pel_z - 0.05, clr_th, 1.80)
                cx_s, cy_s, dx_s, dy_s, sx_s, sy_s = _fit_leg_seg(ft_z + 0.08, ca_z - 0.04, clr_sh, 1.72)
                leg_idx = np.flatnonzero(gm_s & (~sab_mask))
                if len(leg_idx):
                    zs = g0[leg_idx, 2]; t_kn = np.clip((zs - (ca_z - 0.055)) / 0.110, 0.0, 1.0); w_kn = t_kn * t_kn * (3.0 - 2.0 * t_kn)
                    p_th = np.column_stack((cx_t + (g0[leg_idx, 0] - cx_t) * sx_t + dx_t, cy_t + (g0[leg_idx, 1] - cy_t) * sy_t + dy_t))
                    p_sh = np.column_stack((cx_s + (g0[leg_idx, 0] - cx_s) * sx_s + dx_s, cy_s + (g0[leg_idx, 1] - cy_s) * sy_s + dy_s))
                    p_lg = p_sh * (1.0 - w_kn[:, None]) + p_th * w_kn[:, None]
                    t_ank = np.clip((zs - (ft_z + 0.03)) / 0.12, 0.0, 1.0); w_ank = t_ank * t_ank * (3.0 - 2.0 * t_ank)
                    p_ft = np.column_stack((fcx + (g0[leg_idx, 0] - fcx) * fsc + fdx, fcy + (g0[leg_idx, 1] - fcy) * fsc + fdy))
                    out[leg_idx, :2] = p_ft * (1.0 - w_ank[:, None]) + p_lg * w_ank[:, None]
                    out[leg_idx, 2] = np.maximum(0.0, g0[leg_idx, 2])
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
                z_b_ang = z_bot + max(0.0, math.sin(ang)) * (torso_len * 0.14) - front_arch * 0.016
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
    skip_k = ('head', 'hand_', 'wrist_', 'thumb_', 'index_0', 'middle_0', 'ring_0', 'pinky_0', 'metacarpal')
    z_min_d = 0.001
    doublet = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='SK_p01_ArmingDoubletMail',
        bone_filter=lambda bn: not any(k in bn.lower() for k in skip_k),
        offset_m=0.0042, palm_extra_m=0.0, target_tris=0, min_z=z_min_d,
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
            if float((fc_d - la_d).dot(ax_d) / max(float(ax_d.length_squared), 1e-6)) > 1.01:
                drop_wrist.append(f_dt); continue
        if (float(pel.z) + 0.145) < float(fc_d.z) < (float(neck.z) - 0.072) and ax_cd < 0.065:
            drop_wrist.append(f_dt)
        elif (float(ca_l_d.z) + 0.180) < float(fc_d.z) < (float(pel.z) - 0.195) and float(fc_d.y) < float(pel.y) - 0.005 and ax_cd >= 0.115:
            drop_wrist.append(f_dt)
        elif float(fc_d.z) < (float(ca_l_d.z) - 0.078):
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
        o_nk = am.build_head_trapezius_collar(
            head_obj_d, rig, jpos, list(doublet.data.materials), name='_p01_nape_collar', slot_idx=1,
            uv_center=(0.5, 0.5), uv_span=0.38, z_rear_max=float(neck.z) + 0.056, z_front_max=float(neck.z) + 0.058, offset_m=0.0085, max_abs_x=0.112,
        )
        ak._join_preserving_weights(doublet, o_nk)
    ua_l, ua_r, la_l, la_r, ca_l = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['lowerarm_r'], jpos['calf_l']
    voider = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='_p01_mail_voiders_4zone',
        bone_filter=lambda bn: not any(k in bn.lower() for k in (*skip_k, 'hand', 'foot', 'ball', 'toe')),
        offset_m=0.0066, palm_extra_m=0.0, target_tris=0, min_z=z_min_d,
        mat_slots=list(doublet.data.materials), slot_idx=1,
    )
    bm_v = bmesh.new(); bm_v.from_mesh(voider.data)
    # Keep chainmail voiders STRICTLY in true exposed cavities (throat, compact inner armpit, anterior elbow crease, groin) —
    # undecimated 1:1 body topology -> ZERO chord-shortening skin gaps in DeepSquat elbows while staying ~3k tris!
    keep_v = {
        f for f in bm_v.faces
        if (
            ((neck.z - 0.080) <= f.calc_center_median().z <= (neck.z + 0.040) and abs(f.calc_center_median().x - pel.x) < 0.130)
            or (min((f.calc_center_median() - ua_l).length, (f.calc_center_median() - ua_r).length) < 0.165 and (float(ua_l.z) - 0.195) < f.calc_center_median().z < (float(ua_l.z) + 0.025) and 0.085 < abs(f.calc_center_median().x - pel.x) < ua_x_d + 0.065)
            or (min((f.calc_center_median() - la_l).length, (f.calc_center_median() - la_r).length) < 0.115 and f.calc_center_median().y < float(la_l.y) + 0.012)
            or ((float(pel.z) - 0.162) <= f.calc_center_median().z <= (float(pel.z) + 0.032) and abs(f.calc_center_median().x - pel.x) < 0.130)
        )
    }
    drop_v = [f for f in bm_v.faces if f not in keep_v]
    if drop_v and len(drop_v) < len(bm_v.faces):
        bmesh.ops.delete(bm_v, geom=drop_v, context='FACES')
        bmesh.ops.delete(bm_v, geom=[v for v in bm_v.verts if not v.link_faces], context='VERTS')
    bm_v.normal_update()
    bm_v.to_mesh(voider.data)
    bm_v.free()
    voider.data.update()
    fpl.remove_tiny_fragments(voider, min_faces=35)
    ak._join_preserving_weights(doublet, voider)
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
                if float(vd.co.z) > float(neck.z) - 0.055 and abs(float(vd.co.x) - float(pel.x)) < 0.098:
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
    du.clear_mesh_outside_surface(doublet, bh_dbl, min_clearance_m=0.0072, max_search_m=0.055, smooth_iters=2)
    bpy.data.objects.remove(bh_dbl, do_unlink=True)
    bh_dbl_raw = du.make_watertight_body_head_proxy(b_master, head_obj_d, name='_p01_dbl_bh_raw')
    du.clear_mesh_outside_surface(doublet, bh_dbl_raw, min_clearance_m=0.0095, max_search_m=0.035, smooth_iters=1, z_bounds=(float(neck.z) - 0.085, float(neck.z) + 0.08))
    bpy.data.objects.remove(bh_dbl_raw, do_unlink=True)
    # Manifold-decimate hidden plate-covered Slot 0 cloth -> keeps UV fill >= 0.72 + full heel sock & BOTH Closed/Open <= 120k!
    s0_v = {vi for p in doublet.data.polygons if p.material_index == 0 for vi in p.vertices}
    hid_vs = [vi for vi in s0_v if (abs(float(doublet.data.vertices[vi].co.x) - float(pel.x)) < 0.145 and (float(pel.z) + 0.15) < float(doublet.data.vertices[vi].co.z) < (float(neck.z) - 0.08)) or ((float(jpos['foot_l'].z) + 0.10) < float(doublet.data.vertices[vi].co.z) < (float(jpos['calf_l'].z) - 0.04))]
    if hid_vs:
        vg_dec = doublet.vertex_groups.new(name='_dbl_hid'); vg_dec.add(hid_vs, 1.0, 'REPLACE')
        bpy.ops.object.select_all(action='DESELECT'); doublet.select_set(True); bpy.context.view_layer.objects.active = doublet
        dm_d = doublet.modifiers.new('_HidDec', 'DECIMATE'); dm_d.ratio = 0.25; dm_d.vertex_group = vg_dec.name; dm_d.use_collapse_triangulate = True
        bpy.ops.object.modifier_move_to_index(modifier=dm_d.name, index=0); bpy.ops.object.modifier_apply(modifier=dm_d.name)
        if (vg_r := doublet.vertex_groups.get('_dbl_hid')) is not None: doublet.vertex_groups.remove(vg_r)
    doublet.data.update()
    slot_cnt = {i: sum(1 for p in doublet.data.polygons if p.material_index == i) for i in range(len(doublet.data.materials))}
    uv_audit = ah.pack_clean_non_overlapping_uvs(doublet, max_islands=48)
    twill_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g03-setB\g03-setB-macro.png')
    doublet_maps = wc.bake_pbr_set_from_swatch(doublet, tex_dir, 'p01_ArmingDoublet', base_srgb=(0.11, 0.115, 0.125), roughness=0.88, macro_path=twill_macro, macro_crop=(0.05, 0.08, 0.68), normal_gain=0.35, ao_floor=0.62, res=1024)
    mail_maps = bake_chainmail_pom_textures(tex_dir, res=1024)
    # Preserve ALL 341 live UE5 skeleton + RBF corrective bones (`calf_knee_*`, `thigh_fwd/bck/in/out_*`, `upperarm_in/bck_*`,
    # `clavicle_pec/scap_*`) so continuous arming doublet & hose deform in 1:1 lockstep with the body in Run/Overhead/DeepSquat!
    rh.fold_unposed_helper_weights(doublet, rig, strict_lr_x=True, mid_x=float(pel.x), preserve_all_rig_bones=True)
    morphs = wc.transfer_multibuild_morphs_from_body(doublet, b_master, clearance_m=0.0068, compression_weights={})
    rh.regularize_morph_deltas(doublet, iters=6)
    ah.enforce_all_build_body_clearance(doublet, b_master, min_clearance_m=0.0072, compression_weights={}, include_basis=True, head_obj=head_obj_d, max_push_m=0.024)
    b_dk = doublet.data.shape_keys.key_blocks['Basis']
    # Tuck ONLY central front-chest doublet (`|x| < 0.138`, keeping anterior axillary folds proud for 150° Overhead!)
    tp_ch, _ = fpl.load_gate1_p01('p01_torso', '_p01_tp_chest_tuck', gate1_dir); tp_ch.data.calc_loop_triangles()
    bvh_tch = BVHTree.FromPolygons([v.co[:] for v in tp_ch.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in tp_ch.data.loop_triangles], all_triangles=True)
    for id_v, pt_db in enumerate(b_dk.data):
        zb_d = float(pt_db.co.z)
        if (float(pel.z) + 0.10) < zb_d < (float(neck.z) - 0.045) and float(pt_db.co.y) < float(pel.y) + 0.02 and abs(float(pt_db.co.x) - float(pel.x)) < 0.138:
            hf_t = bvh_tch.ray_cast(Vector((pt_db.co.x, -0.55, zb_d)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
            if hf_t is not None and float(pt_db.co.y) < float(hf_t.y) + 0.012:
                dy_in = (float(hf_t.y) + 0.012) - float(pt_db.co.y); doublet.data.vertices[id_v].co.y += dy_in
                for kb_d in doublet.data.shape_keys.key_blocks: kb_d.data[id_v].co.y += dy_in
    bpy.data.objects.remove(tp_ch, do_unlink=True)
    # Keep throat mail collar & full F100 bilateral armpit voiders (`z in ua_z-0.28..+0.05`, `0.125 < |x| < 0.29`) cleanly proud!
    non_neck_dbl = {i for i, pt in enumerate(b_dk.data) if not ((float(pt.co.z) >= float(neck.z) - 0.055 and abs(float(pt.co.x) - float(pel.x)) <= 0.125) or ((float(jpos['upperarm_l'].z) - 0.285) < float(pt.co.z) < (float(jpos['upperarm_l'].z) + 0.05) and 0.125 < abs(float(pt.co.x) - float(pel.x)) < 0.295))}
    ah.enforce_all_build_body_clearance(doublet, b_master, min_clearance_m=0.0135, include_basis=True, smooth_iters=2, skip_verts=non_neck_dbl, head_obj=head_obj_d, max_push_m=0.032)
    for kb_cap in doublet.data.shape_keys.key_blocks:
        for vi_c in range(len(doublet.data.vertices)):
            if float(kb_cap.data[vi_c].co.z) > float(neck.z) + 0.064:
                kb_cap.data[vi_c].co.z = float(neck.z) + 0.064
                if kb_cap.name == 'Basis': doublet.data.vertices[vi_c].co.z = float(neck.z) + 0.064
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
    fpl.remove_tiny_fragments(torso, min_faces=18)
    bm_gt = bmesh.new()
    bm_gt.from_mesh(torso.data)
    bmesh.ops.bisect_plane(bm_gt, geom=list(bm_gt.verts) + list(bm_gt.edges) + list(bm_gt.faces), dist=1e-5, plane_co=Vector((float(pel.x), float(pel.y), float(neck.z) - 0.004)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True)
    bm_gt.normal_update()
    # Recess strictly interior back-facing chest/back inner wall inward (keeps 100% of arm plates, couters & hip tassets intact!).
    in_v_tp, out_v_tp = set(), set()
    for f in bm_gt.faces:
        c = f.calc_center_median()
        ax_f = abs(float(c.x) - float(pel.x))
        if ax_f < 0.205:
            rad_f = Vector((float(c.x) - float(pel.x), float(c.y) - float(pel.y), 0.0))
            is_in_t = (float(pel.z) + 0.12) < float(c.z) < (float(neck.z) - 0.04) and rad_f.length > 0.04 and float(f.normal.dot(rad_f.normalized())) < -0.25
            (in_v_tp if is_in_t else out_v_tp).update(v.index for v in f.verts)
    bm_gt.verts.ensure_lookup_table()
    for vi_in in (in_v_tp - out_v_tp):
        v = bm_gt.verts[vi_in]
        rad_v = Vector((float(v.co.x) - float(pel.x), float(v.co.y) - float(pel.y), 0.0))
        if rad_v.length > 0.04:
            v.co -= rad_v.normalized() * 0.018
    # Clamp excessive elbow couter overhang (<= 68 mm -> 0 dangling triangular elbow blade in DeepSquat & Run!) & fair
    # isolated >8.5 mm pauldron/bicep outlier spikes (0 bright floating shard on right pauldron lower edge in `open_cu.png`!)
    for vt_e in bm_gt.verts:
        if abs(float(vt_e.co.x) - float(pel.x)) > 0.24 and float(vt_e.co.z) > float(pel.z) + 0.14:
            sd_e = 'l' if float(vt_e.co.x) >= float(pel.x) else 'r'
            la_e, ha_e = jpos[f'lowerarm_{sd_e}'], jpos[f'hand_{sd_e}']
            ax_e = ha_e - la_e
            u_e = float((vt_e.co - la_e).dot(ax_e) / max(float(ax_e.length_squared), 1e-6))
            if -0.16 < u_e < 0.28:
                c_e = la_e + ax_e * min(max(u_e, 0.0), 1.0)
                rv_e = vt_e.co - c_e
                if rv_e.length > 0.068:
                    vt_e.co = c_e + rv_e.normalized() * 0.068
    for _ in range(3):
        nxt_ps = []
        for vt_p in bm_gt.verts:
            if abs(float(vt_p.co.x) - float(pel.x)) > 0.165 and float(vt_p.co.z) > float(pel.z) + 0.18 and vt_p.link_edges:
                nbs = [e.other_vert(vt_p).co for e in vt_p.link_edges]
                avg = sum(nbs, Vector()) / float(len(nbs))
                if (vt_p.co - avg).length > 0.0085:
                    nxt_ps.append((vt_p, vt_p.co.lerp(avg, 0.72)))
        for vt_p, co_p in nxt_ps: vt_p.co = co_p
    bm_gt.normal_update()
    bm_gt.to_mesh(torso.data)
    bm_gt.free()
    torso.data.update()
    # Preserve Gate 1 `p01_torso` pristine sculpted steel couters, vambraces, pauldrons & bevels (outer-wall-only Basis clearance).
    ah.enforce_all_build_body_clearance(
        torso, b_master, min_clearance_m=0.0040,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
        include_basis=True, smooth_iters=1, head_obj=head_obj_t, tuck_inner_walls=True, max_push_m=0.010,
    )
    maps_t = am.export_gate1_direct_maps('p01', 'p01_torso', tex_dir, 'p01_Torso', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    import ue5_hand_polish as hp_tp; hp_tp.neutralize_plate_inner_bicep_gap_tex(torso, maps_t, jpos)
    am.assign_unified_pbr_slot(torso, 'MI_p01_TorsoSteel', maps_t)
    fpl.crisp_plate_normals(torso)
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=48, min_fill=0.45)
    armor_rig.skin_armor_piece(torso, b_posed, rig, jpos, 'decoupled_torso_sleeves_plate')
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    ah.smooth_and_limit_weights(torso, smooth_iters=8)
    rh.fold_unposed_helper_weights(torso, rig, strict_lr_x=True, mid_x=float(pel.x), preserve_all_rig_bones=True)
    vg_pel_t = torso.vertex_groups.get('pelvis') or torso.vertex_groups.new(name='pelvis')
    vg_thl_t = torso.vertex_groups.get('thigh_l') or torso.vertex_groups.new(name='thigh_l')
    vg_thr_t = torso.vertex_groups.get('thigh_r') or torso.vertex_groups.new(name='thigh_r')
    vg_sp5_t = torso.vertex_groups.get('spine_05') or torso.vertex_groups.new(name='spine_05')
    arm_ids_t = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
    ua_x_p, th_z_p = 0.5 * abs(float(ua_l.x) - float(ua_r.x)), float(th_l.z)
    for vt_w in torso.data.vertices:
        ax_tw = abs(float(vt_w.co.x) - float(pel.x))
        # Lock faulds strictly above `thigh_l.z - 0.014` to 100% pelvis (kills upward DeepSquat hip spike!), hinge lower outer tassets (`w_th <= 0.64`).
        if float(vt_w.co.z) < float(pel.z) + 0.045 and ax_tw < 0.34:
            if float(vt_w.co.z) < th_z_p - 0.014 and float(vt_w.co.y) < float(pel.y) + 0.035 and ax_tw > 0.095:
                t_tas = min(max((th_z_p - 0.014 - float(vt_w.co.z)) / 0.115, 0.0), 1.0) * min(max((ax_tw - 0.095) / 0.065, 0.0), 1.0)
                w_th_t = 0.64 * t_tas * t_tas * (3.0 - 2.0 * t_tas)
                vg_th_s = vg_thl_t if float(vt_w.co.x) >= float(pel.x) else vg_thr_t
            else:
                w_th_t, vg_th_s = 0.0, None
            for gr in list(vt_w.groups): torso.vertex_groups[gr.group].remove([vt_w.index])
            vg_pel_t.add([vt_w.index], 1.0 - w_th_t, 'REPLACE')
            if w_th_t > 1e-5 and vg_th_s is not None: vg_th_s.add([vt_w.index], w_th_t, 'REPLACE')
        # Keep breastplate/backplate arm-free; smoothly ramp pauldron dome (`spine_05/clavicle -> <=0.58 upperarm`) -> 0 Overhead/Squat shoulder tear!
        elif float(vt_w.co.z) < float(ua_l.z) + 0.025 and ax_tw < ua_x_p - 0.024:
            kept_t = [(gr.group, gr.weight) for gr in vt_w.groups if gr.group not in arm_ids_t and gr.weight > 1e-5]
            tw_k = sum(w for _, w in kept_t)
            for gr in list(vt_w.groups): torso.vertex_groups[gr.group].remove([vt_w.index])
            if tw_k > 1e-5:
                for gi, wn in kept_t: torso.vertex_groups[gi].add([vt_w.index], wn / tw_k, 'REPLACE')
            else: vg_sp5_t.add([vt_w.index], 1.0, 'REPLACE')
        elif ax_tw >= ua_x_p - 0.024 and ax_tw < ua_x_p + 0.105 and float(vt_w.co.z) > float(pel.z) + 0.22:
            sd_p = 'l' if float(vt_w.co.x) >= float(pel.x) else 'r'; ua_p, la_p = jpos[f'upperarm_{sd_p}'], jpos[f'lowerarm_{sd_p}']
            u_ap = float((vt_w.co - ua_p).dot(la_p - ua_p) / max(float((la_p - ua_p).length_squared), 1e-6))
            if u_ap < 0.28:
                t_p = min(max((ax_tw - (ua_x_p - 0.024)) / 0.115, 0.0), 1.0); s_p = t_p * t_p * (3.0 - 2.0 * t_p)
                t_dm = min(max((float(vt_w.co.z) - (float(ua_l.z) - 0.045)) / 0.065, 0.0), 1.0)
                w_ua = s_p * (0.94 * (1.0 - t_dm) + 0.56 * t_dm)
                w_rem = max(1.0 - w_ua, 0.0)
                vg_cl = torso.vertex_groups.get(f'clavicle_{sd_p}') or torso.vertex_groups.new(name=f'clavicle_{sd_p}')
                vg_ua = torso.vertex_groups.get(f'upperarm_{sd_p}') or torso.vertex_groups.new(name=f'upperarm_{sd_p}')
                for gr in list(vt_w.groups): torso.vertex_groups[gr.group].remove([vt_w.index])
                if w_rem * 0.65 > 1e-5: vg_cl.add([vt_w.index], w_rem * 0.65, 'REPLACE')
                if w_rem * 0.35 > 1e-5: vg_sp5_t.add([vt_w.index], w_rem * 0.35, 'REPLACE')
                if w_ua > 1e-5: vg_ua.add([vt_w.index], w_ua, 'REPLACE')
    ah.smooth_and_limit_weights(torso, smooth_iters=4)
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
    torso.data.update(); cp_t = garment_body.build_mutable_clip_proxy(torso, b_posed, rim_inset_m=0.022, name='SM_p01_Torso_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_p01_Torso_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_p01_TorsoPlate.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_torso_plate.blend'))
    return {'torsoPlate': {'tris': fpl.tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': morphs_t, 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_p01_TorsoPlate.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Torso_ClipProxy.fbx').as_posix()}, 'phatSpec': phat_path.as_posix()}


def tuck_vambrace_inside_gauntlets(tp, gt, jpos: dict) -> None:
    """Tuck `SK_p01_TorsoPlate` distal vambrace smoothly `-11 mm` inside `SK_p01_Gauntlets30` in meters (export happens AFTER doublet tuck!)."""
    if gt is None or gt.data.shape_keys is None or tp.data.shape_keys is None: return
    sp_x, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].z); gt.data.calc_loop_triangles()
    gl_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in gt.data.loop_triangles if gt.data.polygons[lt.polygon_index].center.x >= sp_x]
    gr_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in gt.data.loop_triangles if gt.data.polygons[lt.polygon_index].center.x < sp_x]
    b_tp0 = tp.data.shape_keys.key_blocks['Basis']
    for bn_g in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb_tp, kb_gt = tp.data.shape_keys.key_blocks.get(bn_g), gt.data.shape_keys.key_blocks.get(bn_g)
        if kb_tp is None or kb_gt is None: continue
        g_pts = [pt.co[:] for pt in kb_gt.data]; bv_gl, bv_gr = BVHTree.FromPolygons(g_pts, gl_tr, all_triangles=True), BVHTree.FromPolygons(g_pts, gr_tr, all_triangles=True)
        for iv_t, pt0_t in enumerate(b_tp0.data):
            if abs(float(pt0_t.co.x) - sp_x) <= 0.30 or float(pt0_t.co.z) <= pel_z - 0.05: continue
            sd_t = 'l' if float(pt0_t.co.x) >= sp_x else 'r'; la_t, ha_t = jpos[f'lowerarm_{sd_t}'], jpos[f'hand_{sd_t}']; ax_t = ha_t - la_t
            if (u_t := float((pt0_t.co - la_t).dot(ax_t) / max(float(ax_t.length_squared), 1e-6))) < 0.42: continue
            if u_t >= 0.60:
                p_t = kb_tp.data[iv_t].co; c_t = la_t + ax_t * min(max(u_t, 0.0), 0.78); rv_t = p_t - (la_t + ax_t * min(max(u_t, 0.0), 1.0))
                if rv_t.length > 0.014:
                    rd_t = rv_t.normalized(); bv_g = bv_gl if sd_t == 'l' else bv_gr
                    rs_g = [float((h - c_t).dot(rd_t)) for h in (bv_g.ray_cast(c_t + rd_t * 0.18, -rd_t, 0.17)[0], bv_g.ray_cast(c_t, rd_t, 0.17)[0]) if h is not None]
                    if rs_g or u_t >= 0.64:
                        tw_u = min(max((u_t - 0.62) / 0.16, 0.0), 1.0); tw_u = tw_u * tw_u * (3.0 - 2.0 * tw_u)
                        r_cap = 0.044 * (1.0 - tw_u) + 0.036 * tw_u; r_lim_g = max(0.033, min((min(rs_g) - 0.0065) if rs_g else r_cap, r_cap))
                        if rv_t.length > r_lim_g or u_t > 0.78: kb_tp.data[iv_t].co = c_t + rd_t * min(rv_t.length, r_lim_g)
            if bn_g == 'Basis':
                tp.data.vertices[iv_t].co = kb_tp.data[iv_t].co.copy()
                t_twv = min(max((u_t - 0.42) / 0.34, 0.0), 1.0); t_twv = t_twv * t_twv * (3.0 - 2.0 * t_twv)
                for gr in list(tp.data.vertices[iv_t].groups): tp.vertex_groups[gr.group].remove([iv_t])
                (tp.vertex_groups.get(f'lowerarm_twist_02_{sd_t}') or tp.vertex_groups.new(name=f'lowerarm_twist_02_{sd_t}')).add([iv_t], t_twv, 'REPLACE')
                if 1.0 - t_twv > 1e-4: (tp.vertex_groups.get(f'lowerarm_twist_01_{sd_t}') or tp.vertex_groups.new(name=f'lowerarm_twist_01_{sd_t}')).add([iv_t], 1.0 - t_twv, 'REPLACE')
    tp.data.update()


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description='Build UE 5.8 Full Plate Knight Kit (p01) on locked ue5-character-v2.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Body_LOD0.fbx'); p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--gate1-dir', default=str(GATE1_V2_P01_DIR)); p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\fullplate')
    args = p.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    body_fbx, head_fbx, gate1_dir, out_dir = Path(args.body_fbx), Path(args.head_fbx), Path(args.gate1_dir), Path(args.out_dir)
    for chk in (body_fbx, head_fbx, gate1_dir): am.assert_not_forbidden_source(chk)
    verified = am.verify_wardrobe_kit_sources('p01'); tex_dir = out_dir / 'textures'; out_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    receipt = {'masterBodyFbx': body_fbx.as_posix(), 'gate1Dir': gate1_dir.as_posix(), 'verifiedSources': verified, 'armingDoubletMail': build_p01_arming_doublet_and_mail(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir), **build_p01_torso_plate(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir), **fpl.build_p01_legs_gauntlets_helms(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir)}
    fpl.tuck_doublet_and_mail_inside_plate(body_fbx, out_dir)
    base_k = sum(receipt[k]['tris'] for k in ('armingDoubletMail', 'torsoPlate', 'legPlate', 'gauntlets30')) + receipt['armingDoubletMail']['mailCloth']['renderTris']
    receipt['fullKnightArmorTris'], receipt['openKnightArmorTris'] = base_k + receipt['helms']['closed']['tris'], base_k + receipt['helms']['open']['tris']
    am.assert_all_uv_audits_passed(receipt, 'p01_fullplate')
    (out_dir / 'fullplate_build_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8'); print(json.dumps(receipt, indent=2), flush=True); return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
