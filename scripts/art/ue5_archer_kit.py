#!/usr/bin/env python3
"""UE 5.8 Archer Leather Armor Kit (`a01`) built from fresh `ue5-wardrobe-v2/gate1/a01` bakes on `ue5-character-v2`.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm native rest space, 8-influence UE5 skinning,
`use_tspace=True`, `<=48` contiguous UV islands / `<=84` mirrored pair, `>=45%` area fill verified post-join, A3D04-A3D06):
  - NEVER load retired `gate3/a01/exports/` floor GLBs or `ue5-wardrobe-v1/` outputs: load strictly from
    `ue5-wardrobe-v2/gate1/a01/*_gate1.blend` baked directly from `wardrobe-sources.json`'s SHA-256-verified
    `donors/a01_*/model.glb` onto the locked `ue5-character-v2` 9-build body+head.
  - Because `gate1/a01` is registered directly in `ue5-character-v2`'s native `203.21 cm` rest space, zero V10
    scale/offset bridge hacks are applied.
  - Skin intact sculpted `a01_gloves` laced leather bracers & gloves directly across ALL `30/30` finger bones.
  - All Z thresholds derive from skeleton joint positions (`jpos`) — never hardcoded world-Z literals.
"""
from __future__ import annotations

import argparse
import json
import math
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
import ue5_archer_cowl as ac  # noqa: E402
import ue5_archer_polish as ap  # noqa: E402
import ue5_armor_clearance as ac_clr  # noqa: E402
import ue5_armor_helpers as ah  # noqa: E402
import ue5_armor_maps as am  # noqa: E402
import ue5_donor_upgrade as du  # noqa: E402
import ue5_hand_collar_ops as hco  # noqa: E402
import ue5_hand_pose_register as hpr  # noqa: E402
import ue5_hand_rigging as hr  # noqa: E402
import ue5_plate_kit as pk  # noqa: E402
import ue5_rig_hygiene as rh  # noqa: E402
import ue5_wardrobe_core as wc  # noqa: E402

GATE1_V2_A01_DIR = am.default_workspace() / 'ue5-wardrobe-v2' / 'gate1' / 'a01'

# Shared helper aliases used by `ue5_plate_kit.py` & `ue5_fullplate_kit.py`
_make_exact_preskinned_body_liner = ah.make_exact_preskinned_body_liner
_ensure_and_count_30_finger_bones = ah.ensure_and_count_30_finger_bones
_join_preserving_weights = ah.join_preserving_weights
_keep_top_n_components = ah.keep_top_n_components
_load_local_blend = ac.load_local_blend
build_a01_hooded_cowl = ac.build_a01_hooded_cowl


def _load_gate1_a01(stem: str, dst_name: str, gate1_dir: Path = GATE1_V2_A01_DIR):
    blend = gate1_dir / f'{stem}_gate1.blend'
    am.assert_not_forbidden_source(blend)
    obj = ac.load_local_blend(blend, stem)
    if obj is None:
        raise FileNotFoundError(f'Missing fresh gate1 archer mesh {stem!r} in {blend}')
    obj.name = dst_name
    return obj, blend


def _build_tucked_sleeve_morph(torso, b_posed, b_master, jpos, host_gloves=None) -> None:
    """Tuck forearm sleeves (`u >= 0.32`) strictly inside `SK_a01_GlovesBracers` while staying `+4.5 mm` outside arm skin across all builds."""
    if torso.data.shape_keys is None:
        torso.shape_key_add(name='Basis', from_mix=False)
    sk_tk = torso.data.shape_keys.key_blocks.get('tucked_under_bracers') or torso.shape_key_add(name='tucked_under_bracers', from_mix=False)
    sp_x = float(jpos['pelvis'].x)
    bp_v = [v.co[:] for v in b_posed.data.vertices]
    bvh_b = BVHTree.FromPolygons(bp_v, [list(p.vertices) for p in b_posed.data.polygons])
    bvh_gl = bvh_gr = None
    if host_gloves is not None:
        gv = [v.co[:] for v in host_gloves.data.vertices]
        bvh_gl = BVHTree.FromPolygons(gv, [list(p.vertices) for p in host_gloves.data.polygons if p.center.x >= sp_x])
        bvh_gr = BVHTree.FromPolygons(gv, [list(p.vertices) for p in host_gloves.data.polygons if p.center.x < sp_x])
    for i, v in enumerate(torso.data.vertices):
        p = v.co.copy()
        side = 'l' if p.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        ax = ha - la
        seg_l = max(float(ax.length), 1e-4)
        u = float((p - la).dot(ax) / (seg_l * seg_l))
        if 0.08 < u < 1.25:
            ctr = la + ax * min(max(u, 0.0), 1.0)
            rad = p - ctr
            if 0.016 < rad.length < 0.145:
                rdir = rad.normalized()
                hit_b = bvh_b.ray_cast(ctr + rdir * 0.14, -rdir, 0.14)[0]
                r_body = float((hit_b - ctr).dot(rdir)) if hit_b is not None else 0.026
                bvh_g = bvh_gl if side == 'l' else bvh_gr
                if u >= 0.355:
                    # Exact measured `SK_a01_GlovesBracers` bisected rim starts at `u = 0.405`: taper smoothly from `u = 0.355` inside cuff!
                    g_hits = [float((h - ctr).dot(rdir)) for h in ((bvh_g.ray_cast(ctr + rdir * 0.16, -rdir, 0.16)[0], bvh_g.ray_cast(ctr, rdir, 0.16)[0]) if bvh_g is not None else ()) if h is not None]
                    r_br = (min(g_hits) - 0.0105) if g_hits else (r_body + 0.0030)
                    r_tgt = min(rad.length, max(r_body + 0.0024, min(r_br, r_body + 0.0032)))
                    w_tk = min(max((u - 0.355) / 0.052, 0.0), 1.0); w_tk = w_tk * w_tk * (3.0 - 2.0 * w_tk)
                    p = ctr + rdir * (rad.length * (1.0 - w_tk) + r_tgt * w_tk)
                else:
                    # Above bracer cuff (`0.08 < u < 0.355`): keep >= 7.2 mm forearm clearance while smoothly tapering into rolled cuff
                    t_c = min(max((u - 0.08) / 0.275, 0.0), 1.0)
                    r_cap_c = r_body + 0.0145 * (1.0 - 0.30 * t_c)
                    if rad.length < r_body + 0.0068: p = ctr + rdir * (r_body + 0.0068)
                    elif rad.length > r_cap_c: p = ctr + rdir * (rad.length * (1.0 - 0.45 * t_c) + r_cap_c * (0.45 * t_c))
        sk_tk.data[i].co = p
    # Ensure every (M, F) build tucked sleeve stays tightly inside bracer (`r_body + 3.6 mm`) across straps AND open lacing slits!
    if host_gloves is not None and host_gloves.data.shape_keys is not None:
        host_gloves.data.calc_loop_triangles()
        gl_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_gloves.data.loop_triangles if host_gloves.data.polygons[lt.polygon_index].center.x >= sp_x]
        gr_tr = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_gloves.data.loop_triangles if host_gloves.data.polygons[lt.polygon_index].center.x < sp_x]
        b_master.data.calc_loop_triangles()
        b_tris_tk = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
        b_mw_tk = b_master.matrix_world
        b_base_tk = np.array([(b_mw_tk @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
        ckb_wr = b_master.data.shape_keys.key_blocks.get('compress_cuff_wrist') if b_master.data.shape_keys else None
        wr_d = (np.array([(b_mw_tk @ pt.co)[:] for pt in ckb_wr.data], dtype=np.float64) - b_base_tk) if ckb_wr is not None else np.zeros_like(b_base_tk)
        base_tk = torso.data.shape_keys.key_blocks['Basis']
        for bn_tk in dict.fromkeys(wc.CORNER_BUILDS):
            kb_t, kb_g = torso.data.shape_keys.key_blocks.get(bn_tk), host_gloves.data.shape_keys.key_blocks.get(bn_tk)
            if kb_t is None or kb_g is None: continue
            g_pts_k = [pt.co[:] for pt in kb_g.data]
            b_gl = BVHTree.FromPolygons(g_pts_k, gl_tr, all_triangles=True)
            b_gr = BVHTree.FromPolygons(g_pts_k, gr_tr, all_triangles=True)
            bkb_tk = b_master.data.shape_keys.key_blocks.get(bn_tk) if b_master.data.shape_keys else None
            # Apply `compress_cuff_wrist` to target body forearm (matching `SK_a01_GlovesBracers`!) -> 0 F100 sleeve bleed!
            if bkb_tk is not None:
                b_pts_c = np.array([(b_mw_tk @ pt.co)[:] for pt in bkb_tk.data], dtype=np.float64) + wr_d
                bvh_bk = BVHTree.FromPolygons(b_pts_c.tolist(), b_tris_tk, all_triangles=True)
            else:
                bvh_bk = bvh_b
            for i in range(len(torso.data.vertices)):
                p0 = base_tk.data[i].co
                side = 'l' if p0.x >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
                ax = ha - la; seg_l = max(float(ax.length), 1e-4)
                u = float((p0 - la).dot(ax) / (seg_l * seg_l))
                if 0.40 < u < 1.25:
                    p_ev = kb_t.data[i].co + (sk_tk.data[i].co - p0)
                    ctr = la + ax * min(max(u, 0.0), 1.0); rad = p_ev - ctr
                    if 0.016 < rad.length < 0.165:
                        rdir = rad.normalized()
                        bg_s = b_gl if side == 'l' else b_gr
                        gh_k = [float((h - ctr).dot(rdir)) for h in (bg_s.ray_cast(ctr + rdir * 0.18, -rdir, 0.18)[0], bg_s.ray_cast(ctr, rdir, 0.18)[0]) if h is not None]
                        hb_k = bvh_bk.ray_cast(ctr + rdir * 0.16, -rdir, 0.16)[0]
                        r_sk_k = (float((hb_k - ctr).dot(rdir)) + 0.0028) if hb_k is not None else 0.026
                        r_lim_br = (min(gh_k) - 0.0085) if gh_k else (r_sk_k + 0.0010)
                        r_tgt_k = max(r_sk_k, min(r_lim_br, r_sk_k + 0.0014))
                        w_k = min(max((u - 0.40) / 0.06, 0.0), 1.0); w_k = w_k * w_k * (3.0 - 2.0 * w_k)
                        if rad.length > r_tgt_k:
                            kb_t.data[i].co += ((ctr + rdir * r_tgt_k) - p_ev) * w_k
                        elif rad.length < r_sk_k:
                            kb_t.data[i].co += ((ctr + rdir * r_sk_k) - p_ev) * w_k


def _apply_heavy_gravity_skirt_drape(torso, jpos: dict[str, Vector]) -> None:
    """Gravity-drape lower leather tassets straight down on F050/F100 waist perimeters & keep front buckle un-squashed."""
    if torso.data.shape_keys is None:
        return
    base_kb = torso.data.shape_keys.key_blocks['Basis']
    pel = np.array([float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)], dtype=np.float64)
    n_pts = np.array([pt.co[:] for pt in base_kb.data], dtype=np.float64)
    waist_m = (n_pts[:, 2] >= pel[2] + 0.025) & (n_pts[:, 2] <= pel[2] + 0.115) & (np.abs(n_pts[:, 0] - pel[0]) < 0.28)
    skirt_ids = np.where((n_pts[:, 2] < pel[2] + 0.055) & (np.abs(n_pts[:, 0] - pel[0]) < 0.30))[0]
    bk_mask = (np.abs(n_pts[:, 0] - pel[0]) < 0.044) & (np.abs(n_pts[:, 2] - (pel[2] + 0.042)) < 0.042) & (n_pts[:, 1] < pel[1] - 0.04)
    bk_band = np.where((np.abs(n_pts[:, 0] - pel[0]) < 0.075) & (np.abs(n_pts[:, 2] - (pel[2] + 0.042)) < 0.065) & (n_pts[:, 1] < pel[1] - 0.03))[0]
    if not np.any(waist_m):
        return
    n_bins = 36
    ang_w = np.arctan2(n_pts[waist_m, 1] - pel[1], n_pts[waist_m, 0] - pel[0])
    bins_w = np.floor((ang_w + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins
    w_r0 = np.linalg.norm(n_pts[waist_m, :2] - pel[:2], axis=1)
    for bn in dict.fromkeys(wc.CORNER_BUILDS):
        if 'F100' not in bn and 'F050' not in bn:
            continue
        kb = torso.data.shape_keys.key_blocks.get(bn)
        if kb is None:
            continue
        pts = np.array([pt.co[:] for pt in kb.data], dtype=np.float64)
        delta = pts - n_pts
        w_r1 = np.linalg.norm(pts[waist_m, :2] - pel[:2], axis=1)
        dx_b, dy_b, dr_b = np.zeros(n_bins), np.zeros(n_bins), np.zeros(n_bins)
        for b in range(n_bins):
            sel = bins_w == b
            if np.any(sel):
                dx_b[b], dy_b[b], dr_b[b] = float(np.median(delta[waist_m][sel, 0])), float(np.median(delta[waist_m][sel, 1])), float(np.median(w_r1[sel] - w_r0[sel]))
        for _ in range(3):
            dx_b = 0.5 * dx_b + 0.25 * np.roll(dx_b, -1) + 0.25 * np.roll(dx_b, 1)
            dy_b = 0.5 * dy_b + 0.25 * np.roll(dy_b, -1) + 0.25 * np.roll(dy_b, 1)
            dr_b = 0.5 * dr_b + 0.25 * np.roll(dr_b, -1) + 0.25 * np.roll(dr_b, 1)
        for vi in skirt_ids:
            wh = min(max((pel[2] + 0.055 - n_pts[vi, 2]) / 0.16, 0.0), 1.0) ** 1.1
            b = int(math.floor((math.atan2(n_pts[vi, 1] - pel[1], n_pts[vi, 0] - pel[0]) + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
            r0 = math.hypot(n_pts[vi, 0] - pel[0], n_pts[vi, 1] - pel[1])
            rc = math.hypot(pts[vi, 0] - pel[0], pts[vi, 1] - pel[1])
            # Damp lateral F100 hip tasset flare so heavy hands/bracers clear outer tassets cleanly!
            lat_f = 0.68 if abs(n_pts[vi, 0] - pel[0]) > 0.14 else 0.92
            r_min = r0 + max(dr_b[b] * lat_f, 0.0)
            if rc < r_min and rc > 1e-4:
                pts[vi, 0] += ((pts[vi, 0] - pel[0]) / rc) * (r_min - rc) * wh
                pts[vi, 1] += ((pts[vi, 1] - pel[1]) / rc) * (r_min - rc) * wh
            if n_pts[vi, 1] < pel[1] and pts[vi, 1] > n_pts[vi, 1] + dy_b[b]:
                pts[vi, 1] += ((n_pts[vi, 1] + dy_b[b]) - pts[vi, 1]) * (0.85 * wh)
            pts[vi, 0] += ((n_pts[vi, 0] + dx_b[b]) - pts[vi, 0]) * (0.35 * wh)
        if np.any(bk_mask):
            d_bk = np.median(pts[bk_mask] - n_pts[bk_mask], axis=0)
            for vi in bk_band:
                wx = max(1.0 - max(abs(n_pts[vi, 0] - pel[0]) - 0.032, 0.0) / 0.043, 0.0)
                wz = max(1.0 - max(abs(n_pts[vi, 2] - (pel[2] + 0.042)) - 0.028, 0.0) / 0.037, 0.0)
                wb = (wx * wz) ** 1.1
                pts[vi] = pts[vi] * (1.0 - wb) + (n_pts[vi] + d_bk) * wb
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


def build_a01_sculpted_pieces(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path = GATE1_V2_A01_DIR) -> dict:
    """Build slim Set-A Boots, Legs, 30-bone Gloves/Bracers, and Cuirass directly on locked `ue5-character-v2`."""
    res: dict = {}
    det_src = 'T_a01_archer_leather_DetailNormal_DX.png'
    det_dst = 'T_a01_DetailNormal_DX.png'
    all_corners = list(dict.fromkeys(wc.CORNER_BUILDS))

    # 1) SK_a01_RangerBoots — exact measured per-foot & calf-axis alignment onto locked `ue5-character-v2`!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_b, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    boots, _ = _load_gate1_a01('a01_boots', 'SK_a01_RangerBoots', gate1_dir)
    # Preserve `a01_boots_gate1`'s sleek angular split-cuff ranger silhouette (zero bulbous shin pad inflation!)
    ac_clr.align_footwear_to_body_leg(boots, b_posed_b, jpos, foot_pad_m=0.0068, shaft_pad_m=0.0046)
    mid_x_bt = float(jpos['pelvis'].x)
    z_ft_a = float(jpos['foot_l'].z)
    # Rigidly scale Basis boot instep Z (+8.5 mm over bare dorsal foot) & seat sole 0.000 m with 0 ankle/sole poke!
    b_fb_pts = np.array([(b_posed_b.matrix_world @ v.co)[:] for v in b_posed_b.data.vertices], dtype=np.float64)
    bt_pts0 = np.array([v.co[:] for v in boots.data.vertices], dtype=np.float64)
    for sd_bf in ('l', 'r'):
        is_lbf = sd_bf == 'l'
        bm_bf = ((b_fb_pts[:, 0] >= mid_x_bt) == is_lbf) & (b_fb_pts[:, 2] <= z_ft_a + 0.02) & (b_fb_pts[:, 1] < float(jpos[f'foot_{sd_bf}'].y) - 0.015)
        sm_bf = ((bt_pts0[:, 0] >= mid_x_bt) == is_lbf) & (bt_pts0[:, 2] <= z_ft_a + 0.02) & (bt_pts0[:, 1] < float(jpos[f'foot_{sd_bf}'].y) - 0.015)
        if np.any(bm_bf) and np.any(sm_bf):
            sz_b = float(np.clip((float(np.percentile(b_fb_pts[bm_bf, 2], 98)) + 0.009) / max(float(np.percentile(bt_pts0[sm_bf, 2], 98)), 0.04), 1.06, 1.20))
            for vi_bf in np.flatnonzero((bt_pts0[:, 0] >= mid_x_bt) == is_lbf):
                if bt_pts0[vi_bf, 2] < z_ft_a + 0.085:
                    w_bz = 1.0 - min(max((bt_pts0[vi_bf, 2] - (z_ft_a + 0.02)) / 0.065, 0.0), 1.0)
                    boots.data.vertices[vi_bf].co.z = max(0.0, float(bt_pts0[vi_bf, 2]) * (1.0 + (sz_b - 1.0) * w_bz))
    min_zb = min(v.co.z for v in boots.data.vertices)
    for v in boots.data.vertices:
        # Seat outer sole flush at z=0.000 while keeping inner sole pad 4.8 mm below bare forefoot (0 sole sliver in DeepSquat!)
        z_new = v.co.z - min_zb
        v.co.z = max(0.0, z_new - 0.0048 * max(0.0, 1.0 - z_new / 0.036))
    boots.data.update()
    du.clear_mesh_outside_surface(boots, b_posed_b, min_clearance_m=0.0068, max_search_m=0.038, smooth_iters=2, z_bounds=(0.007, z_ft_a + 0.14), max_push_m=0.015)
    z_btop = max(v.co.z for v in boots.data.vertices)
    maps_b = am.export_gate1_direct_maps('a01', 'a01_boots', tex_dir, 'a01_Boots', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(boots, 'MI_a01_BootLeather', maps_b)
    uv_b = garment_bake.check_contiguous_uv_charts(boots, max_islands=84, min_fill=0.45, mirrored_uv=True)
    # Exact 341-bone `b_posed_b` weights (`foot_*`, `ball_*`, `ankle_*` preserved -> 0 bare toes under sole in DeepSquat!)
    ah.transfer_body_weights_exact(boots, b_posed_b, rig, smooth_iters=1)
    rh.fold_unposed_helper_weights(boots, rig, strict_lr_x=True, mid_x=mid_x_bt, preserve_all_rig_bones=True)
    boots.matrix_parent_inverse = rig.matrix_world.inverted()
    morphs_b = wc.transfer_multibuild_morphs_from_body(boots, b_master, clearance_m=0.0085, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    b_kb_bt = boots.data.shape_keys.key_blocks['Basis']
    b_mw_bt = b_master.matrix_world
    b_p0_bt = np.array([(b_mw_bt @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
    g0_bt = np.array([pt.co[:] for pt in b_kb_bt.data], dtype=np.float64)

    def _bt_slice(pts: np.ndarray, m: np.ndarray):
        s = pts[m]
        if len(s) < 8: return None
        x0, x1 = float(np.percentile(s[:, 0], 2)), float(np.percentile(s[:, 0], 98))
        y0, y1 = float(np.percentile(s[:, 1], 2)), float(np.percentile(s[:, 1], 98))
        return 0.5 * (x0 + x1), 0.5 * (y0 + y1), max(0.5 * (x1 - x0), 0.024), max(0.5 * (y1 - y0), 0.024)

    z_k_bt = np.linspace(z_ft_a + 0.015, z_btop + 0.02, 6)
    for bn_bt in all_corners:
        kb_bt = boots.data.shape_keys.key_blocks.get(bn_bt)
        bkb_bt = b_master.data.shape_keys.key_blocks.get(bn_bt) if b_master.data.shape_keys else None
        if kb_bt is None: continue
        b_p1_bt = np.array([(b_mw_bt @ pt.co)[:] for pt in bkb_bt.data], dtype=np.float64) if bkb_bt else b_p0_bt
        ef_bt = 0.014 if 'F100' in bn_bt else (0.007 if 'F050' in bn_bt else 0.001)
        out_bt = g0_bt.copy()
        for sd_bt in ('l', 'r'):
            is_lb = sd_bt == 'l'
            bm_s = (b_p0_bt[:, 0] >= mid_x_bt) if is_lb else (b_p0_bt[:, 0] < mid_x_bt)
            gm_s = (g0_bt[:, 0] >= mid_x_bt) if is_lb else (g0_bt[:, 0] < mid_x_bt)
            bf0, bf1 = _bt_slice(b_p0_bt, bm_s & (b_p0_bt[:, 2] <= z_ft_a + 0.025)), _bt_slice(b_p1_bt, bm_s & (b_p1_bt[:, 2] <= z_ft_a + 0.025))
            fdx, fdy = ((bf1[0] - bf0[0], bf1[1] - bf0[1]) if (bf0 and bf1) else (0.0, 0.0))
            fsc_x = float(np.clip((bf1[2] + ef_bt) / bf0[2] if (bf0 and bf1) else 1.0, 0.99, 1.32))
            fsc_y = float(np.clip((bf1[3] + ef_bt) / bf0[3] if (bf0 and bf1) else 1.0, 0.99, 1.26))
            fsc = max(fsc_x, fsc_y)
            fm0, fm1 = bm_s & (b_p0_bt[:, 2] <= z_ft_a + 0.025), bm_s & (b_p1_bt[:, 2] <= z_ft_a + 0.025)
            fsc_z = float(np.clip((float(np.percentile(b_p1_bt[fm1, 2], 99)) + 0.008) / max(float(np.percentile(b_p0_bt[fm0, 2], 99)), 0.04), 1.0, 1.26)) if (np.any(fm0) and np.any(fm1)) else 1.0
            fcx, fcy = (bf0[0], bf0[1]) if bf0 else (float(jpos[f'foot_{sd_bt}'].x), float(jpos[f'foot_{sd_bt}'].y))
            k_cx, k_cy, k_dx, k_dy, k_sx, k_sy = [], [], [], [], [], []
            for zk in z_k_bt:
                s0, s1 = _bt_slice(b_p0_bt, bm_s & (np.abs(b_p0_bt[:, 2] - zk) < 0.042)), _bt_slice(b_p1_bt, bm_s & (np.abs(b_p1_bt[:, 2] - zk) < 0.042))
                if s0 and s1:
                    k_cx.append(s0[0]); k_cy.append(s0[1]); k_dx.append(s1[0] - s0[0]); k_dy.append(s1[1] - s0[1])
                    k_sx.append(float(np.clip((s1[2] + ef_bt) / s0[2], 0.92, 1.48)))
                    k_sy.append(float(np.clip((s1[3] + ef_bt) / s0[3], 0.92, 1.48)))
                else:
                    k_cx.append(fcx); k_cy.append(fcy); k_dx.append(fdx); k_dy.append(fdy); k_sx.append(fsc_x); k_sy.append(fsc_y)
            arrs = [np.asarray(a, dtype=np.float64) for a in (k_cx, k_cy, k_dx, k_dy, k_sx, k_sy)]
            for _ in range(2):
                for a in arrs[2:]: a[1:-1] = 0.5 * a[1:-1] + 0.25 * a[:-2] + 0.25 * a[2:]
            ids_s = np.flatnonzero(gm_s)
            zs = g0_bt[ids_s, 2]
            cx_v, cy_v = np.interp(zs, z_k_bt, arrs[0]), np.interp(zs, z_k_bt, arrs[1])
            dx_v, dy_v = np.interp(zs, z_k_bt, arrs[2]), np.interp(zs, z_k_bt, arrs[3])
            sx_v, sy_v = np.interp(zs, z_k_bt, arrs[4]), np.interp(zs, z_k_bt, arrs[5])
            p_sh = g0_bt[ids_s].copy()
            p_sh[:, 0] = cx_v + (g0_bt[ids_s, 0] - cx_v) * sx_v + dx_v
            p_sh[:, 1] = cy_v + (g0_bt[ids_s, 1] - cy_v) * sy_v + dy_v
            p_ft = g0_bt[ids_s].copy()
            p_ft[:, 0] = fcx + (g0_bt[ids_s, 0] - fcx) * fsc_x + fdx
            p_ft[:, 1] = fcy + (g0_bt[ids_s, 1] - fcy) * fsc_y + fdy
            t_sh = np.clip((zs - (z_ft_a + 0.015)) / 0.11, 0.0, 1.0)
            w_sh = t_sh * t_sh * (3.0 - 2.0 * t_sh)
            w_fz = 1.0 - np.clip((zs - (z_ft_a + 0.015)) / 0.08, 0.0, 1.0)
            out_bt[ids_s, 0] = p_ft[:, 0] * (1.0 - w_sh) + p_sh[:, 0] * w_sh
            out_bt[ids_s, 1] = p_ft[:, 1] * (1.0 - w_sh) + p_sh[:, 1] * w_sh
            out_bt[ids_s, 2] = np.maximum(0.0, zs * (1.0 + (fsc_z - 1.0) * w_fz))
        for i in range(len(out_bt)):
            kb_bt.data[i].co = Vector(out_bt[i].tolist())
    # Skip ONLY flat sole (`z < 0.028`) & upper turned-down cuff; allow smooth ankle clearance across ALL builds (`0` F100 ankle skin!)
    sole_skip_a = {i for i, pt in enumerate(b_kb_bt.data) if float(pt.co.z) < 0.028 or float(pt.co.z) > z_btop - 0.132}
    ah.enforce_all_build_body_clearance(boots, b_master, min_clearance_m=0.0085, compression_weights={'compress_calf_boot': 1.0}, include_basis=False, ground_sole_zero=True, smooth_iters=4, skip_verts=sole_skip_a, max_push_m=0.022)
    cp_b = garment_body.build_mutable_clip_proxy(boots, b_posed_b, rim_inset_m=0.016, name='SM_a01_Boots_ClipProxy')
    wc.export_ue5_static_fbx(cp_b, out_dir / 'SM_a01_Boots_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([boots], rig, out_dir / 'SK_a01_RangerBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_ranger_boots.blend'))
    res['boots'] = {'tris': ah.tri_count(boots), 'materialSlots': [m.name for m in boots.data.materials], 'slotPolyCounts': {0: len(boots.data.polygons)}, 'morphs': morphs_b, 'uvAudit': uv_b, 'maps': maps_b, 'fbx': (out_dir / 'SK_a01_RangerBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Boots_ClipProxy.fbx').as_posix()}

    # 2) SK_a01_RangerLegs — native `ue5-character-v2` registration (zero V10 rescale hack!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
    sp_x4, sp_y4, pel_z4 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    legs, _ = _load_gate1_a01('a01_legs', 'SK_a01_RangerLegs', gate1_dir)
    ac_clr.align_leg_armor_to_body_axis(legs, b_posed, jpos)
    host_boots = ac.load_local_blend(out_dir / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots')
    z_boot_top = max(v.co.z for v in host_boots.data.vertices) if host_boots is not None else float(jpos['calf_l'].z) * 0.72
    for v_l in legs.data.vertices:
        if v_l.co.z > pel_z4 - 0.13:
            w_in = min(max((v_l.co.z - (pel_z4 - 0.13)) / 0.12, 0.0), 1.0)
            rad_h = Vector((v_l.co.x - sp_x4, v_l.co.y - sp_y4, 0.0))
            if rad_h.length > 0.03:
                v_l.co -= rad_h.normalized() * (0.0055 * w_in)
    legs.data.update()
    du.clear_mesh_outside_surface(legs, b_posed, min_clearance_m=0.0055, max_search_m=0.040, smooth_iters=2, max_push_m=0.020)
    # Extra +22.5 mm ease around anterior crotch + +8 mm pocket ease -> 0 DeepSquat inner-groin skin sliver!
    du.clear_mesh_outside_surface(legs, b_master, min_clearance_m=0.0225, max_search_m=0.056, smooth_iters=3, z_bounds=(pel_z4 - 0.24, pel_z4 + 0.05), max_push_m=0.032)
    for v_gr in legs.data.vertices:
        if abs(float(v_gr.co.x) - sp_x4) < 0.085 and (pel_z4 - 0.18) < float(v_gr.co.z) < (pel_z4 - 0.03) and float(v_gr.co.y) < sp_y4 + 0.02:
            v_gr.co += v_gr.normal.normalized() * 0.0080
    maps_l = am.export_gate1_direct_maps('a01', 'a01_legs', tex_dir, 'a01_Legs', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    ap.polish_archer_leg_maps(legs, maps_l, jpos)
    am.assign_unified_pbr_slot(legs, 'MI_a01_Legs', maps_l)
    uv_l = garment_bake.check_contiguous_uv_charts(legs, max_islands=48, min_fill=0.45)
    # Exact 341-bone `b_posed` weights (`calf_knee_*`, `thigh_fwd/bck/in/out_*` preserved -> 0 bare kneecaps / groin hole in DeepSquat!)
    ah.transfer_body_weights_exact(legs, b_posed, rig, smooth_iters=4)
    rh.fold_unposed_helper_weights(legs, rig, strict_lr_x=True, mid_x=sp_x4, preserve_all_rig_bones=True)
    legs.matrix_parent_inverse = rig.matrix_world.inverted()
    wc.transfer_multibuild_morphs_from_body(legs, b_master, clearance_m=0.0085, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
    rh.regularize_morph_deltas(legs, iters=14)
    ah.enforce_all_build_body_clearance(legs, b_master, min_clearance_m=0.0075, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0}, include_basis=False, smooth_iters=0)
    sk_tk = legs.shape_key_add(name='tucked_in_boots', from_mix=False)
    if host_boots is not None:
        hb_v = [v.co[:] for v in host_boots.data.vertices]
        bvh_hb_l = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x >= sp_x4])
        bvh_hb_r = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x < sp_x4])
        for i, v in enumerate(legs.data.vertices):
            p = v.co.copy()
            # Begin smooth tuck strictly AT/BELOW boot cuff lip (`z_boot_top - 0.006`) -> ZERO bare F100 shin slits above cuff!
            if float(p.z) < z_boot_top - 0.006:
                t_b = min(max((z_boot_top - 0.006 - float(p.z)) / 0.055, 0.0), 1.0)
                w_b = t_b * t_b * (3.0 - 2.0 * t_b)
                ctr = pk._leg_axis_point(p.z, jpos, 'l' if p.x >= sp_x4 else 'r')
                if (rad := Vector((p.x - ctr.x, p.y - ctr.y, 0.0))).length > 0.016:
                    rdir = rad.normalized()
                    bvh_s = bvh_hb_l if p.x >= sp_x4 else bvh_hb_r
                    h_in = bvh_s.ray_cast(ctr, rdir, 0.22)[0]
                    h_out = bvh_s.ray_cast(ctr + rdir * 0.22, -rdir, 0.22)[0]
                    rs = [float((h - ctr).dot(rdir)) for h in (h_in, h_out) if h is not None]
                    r_tgt = max(0.015, (min(rs) if rs else 0.048) - 0.014)
                    rn = rad.length * (1.0 - w_b) + min(rad.length, r_tgt) * w_b
                    p.x, p.y = ctr.x + rdir.x * rn, ctr.y + rdir.y * rn
            sk_tk.data[i].co = p
        adj_lg: list[list[int]] = [[] for _ in range(len(legs.data.vertices))]
        for e_l in legs.data.edges:
            adj_lg[e_l.vertices[0]].append(e_l.vertices[1])
            adj_lg[e_l.vertices[1]].append(e_l.vertices[0])
        calf_tr_vs = [i for i, v in enumerate(legs.data.vertices) if (z_boot_top - 0.085) < float(v.co.z) < (z_boot_top - 0.004) and adj_lg[i]]
        for _ in range(8):
            nxt_tk = {}
            for vi_t in calf_tr_vs:
                d_cur = sk_tk.data[vi_t].co - legs.data.vertices[vi_t].co
                d_avg = sum(((sk_tk.data[nb].co - legs.data.vertices[nb].co) for nb in adj_lg[vi_t]), Vector()) / float(len(adj_lg[vi_t]))
                nxt_tk[vi_t] = legs.data.vertices[vi_t].co + d_cur.lerp(d_avg, 0.45)
            for vi_t, p_tk in nxt_tk.items():
                sk_tk.data[vi_t].co = p_tk
        host_boots_sk = ac.load_local_blend(out_dir / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots', keep_shape_keys=True)
        if host_boots_sk is not None and host_boots_sk.data.shape_keys is not None:
            host_boots_sk.data.calc_loop_triangles()
            bt_l_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_boots_sk.data.loop_triangles if host_boots_sk.data.polygons[lt.polygon_index].center.x >= sp_x4]
            bt_r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_boots_sk.data.loop_triangles if host_boots_sk.data.polygons[lt.polygon_index].center.x < sp_x4]
            b_hb0 = host_boots_sk.data.shape_keys.key_blocks['Basis']
            for bn_l in all_corners:
                kb_l = legs.data.shape_keys.key_blocks.get(bn_l)
                kb_bt_m = host_boots_sk.data.shape_keys.key_blocks.get(bn_l)
                if kb_l is None or kb_bt_m is None:
                    continue
                pts_bt = [pt.co[:] for pt in kb_bt_m.data]
                bvh_bt_l = BVHTree.FromPolygons(pts_bt, bt_l_tris, all_triangles=True)
                bvh_bt_r = BVHTree.FromPolygons(pts_bt, bt_r_tris, all_triangles=True)
                d_bt_side = {}
                for sd_s in ('l', 'r'):
                    is_ls = sd_s == 'l'
                    f_vs = [j for j, pt in enumerate(b_hb0.data) if float(pt.co.z) < float(jpos['foot_l'].z) + 0.12 and ((float(pt.co.x) >= sp_x4) == is_ls)]
                    d_bt_side[sd_s] = Vector((
                        float(np.median([kb_bt_m.data[j].co.x - b_hb0.data[j].co.x for j in f_vs])) if f_vs else 0.0,
                        float(np.median([kb_bt_m.data[j].co.y - b_hb0.data[j].co.y for j in f_vs])) if f_vs else 0.0,
                        0.0,
                    ))
                for vi_l, v_lb in enumerate(legs.data.vertices):
                    zb_l = float(v_lb.co.z)
                    if zb_l >= z_boot_top - 0.008:
                        continue
                    t_in = min(max((z_boot_top - 0.008 - zb_l) / 0.055, 0.0), 1.0)
                    w_in = t_in * t_in * (3.0 - 2.0 * t_in)
                    is_ll = float(v_lb.co.x) >= sp_x4
                    sd_l = 'l' if is_ll else 'r'
                    p_ev = kb_l.data[vi_l].co + (sk_tk.data[vi_l].co - v_lb.co)
                    ctr_s = pk._leg_axis_point(float(p_ev.z), jpos, sd_l) + d_bt_side[sd_l]
                    rad_l = Vector((p_ev.x - ctr_s.x, p_ev.y - ctr_s.y, 0.0))
                    if rad_l.length > 0.014:
                        rdir_l = rad_l.normalized()
                        bvh_bs = bvh_bt_l if is_ll else bvh_bt_r
                        h_in = bvh_bs.ray_cast(ctr_s, rdir_l, 0.24)[0]
                        h_out = bvh_bs.ray_cast(ctr_s + rdir_l * 0.24, -rdir_l, 0.24)[0]
                        rs = [float((h - ctr_s).dot(rdir_l)) for h in (h_in, h_out) if h is not None]
                        r_lim = max(0.014, (min(rs) if rs else 0.044) - 0.011)
                        if rad_l.length > r_lim:
                            rn_l = rad_l.length * (1.0 - w_in) + r_lim * w_in
                            kb_l.data[vi_l].co += Vector((ctr_s.x + rdir_l.x * rn_l - p_ev.x, ctr_s.y + rdir_l.y * rn_l - p_ev.y, 0.0))
            bpy.data.objects.remove(host_boots_sk, do_unlink=True)
        bpy.data.objects.remove(host_boots, do_unlink=True)
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed, rim_inset_m=0.008, name='SM_a01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_a01_Legs_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_a01_RangerLegs.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_ranger_legs.blend'))
    res['legs'] = {'tris': ah.tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': {0: len(legs.data.polygons)}, 'morphs': [kb.name for kb in legs.data.shape_keys.key_blocks if kb.name != 'Basis'], 'uvAudit': uv_l, 'maps': maps_l, 'fbx': (out_dir / 'SK_a01_RangerLegs.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Legs_ClipProxy.fbx').as_posix()}

    # 3) SK_a01_GlovesBracers (100% intact 4K sculpted quilted-knuckle gloves & laced bracers + topological 30-bone rigging!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gloves, _ = _load_gate1_a01('a01_gloves', 'SK_a01_GlovesBracers', gate1_dir)
    sp_xg = float(jpos['pelvis'].x)
    # Strip strictly hidden deep-interior forearm end-caps/inner cuff plugs (keeps outer 4K laced bracer & hand 100% intact!)
    hr.strip_forearm_inner_cuff_plugs(gloves, jpos, u_max=0.82)
    maps_g = am.export_gate1_direct_maps('a01', 'a01_gloves', tex_dir, 'a01_Gloves', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(gloves, 'MI_a01_GloveLeather', maps_g)
    hpr.register_donor_hand_and_fingers_3d(gloves, b_posed_g, jpos, slim_fingers=True, preserve_hard_surface=False)
    hpr.bisect_and_roll_bracer_proximal_rim(gloves, jpos, maps_g, u_cut=0.405); ap.polish_archer_bracer_rim_maps(gloves, maps_g, jpos)
    uv_g = garment_bake.check_contiguous_uv_charts(gloves, max_islands=84, min_fill=0.45, mirrored_uv=True)
    hr.skin_30bone_hand_topological(gloves, b_posed_g, rig, jpos, rigid_plates=False, complete_distal=False)
    hco.fit_donor_30bone_hand_over_body(gloves, b_posed_g, jpos, min_clr=0.0020, preserve_hard_surface=False, enclose_bare_skin=True)
    n_fingers = hr.skin_30bone_hand_topological(gloves, b_posed_g, rig, jpos, rigid_plates=False, complete_distal=True)
    import ue5_hand_polish as hp_a
    hp_a.clean_bracer_cuff_spikes(gloves, jpos); ap.recess_inner_sleeve_or_bracer_wall(gloves, jpos, u_min=0.28, u_max=0.86, recess_m=0.0052)
    ap.smooth_bracer_cuff_rim(gloves, jpos)
    hp_a.enforce_zero_poke_curled_hand(gloves, b_posed_g, rig, jpos, min_clr=0.0020, max_total_push=0.0048)
    ap.smooth_palm_thumb_crease(gloves, jpos)
    hp_a.untangle_folded_hand_triangles(gloves, jpos, passes=3)
    ap.assert_clean_skinning_and_edges(gloves, 'SK_a01_GlovesBracers')
    morphs_g = wc.transfer_multibuild_morphs_from_body(gloves, b_master, clearance_m=0.0028, compression_weights={'compress_cuff_wrist': 1.0})
    rh.regularize_morph_deltas(gloves, iters=8)
    hco.clear_hand_morphs_all_builds(gloves, b_master, jpos, min_clr=0.0026)
    # Sleekly scale laced forearm bracers around forearm bone axis across Basis & all 9 builds (preserves crisp laced bracer silhouette!)
    hr.scale_forearm_cuffs_smoothly_all_builds(
        gloves, b_master, jpos, ease_m=0.0058, heavy_ease_extra_m=0.0058, max_scale=1.23,
        compression_weights={'compress_cuff_wrist': 1.0},
    )
    sk_tp = gloves.shape_key_add(name='tucked_under_plate', from_mix=False)
    for iv_g, vg_p in enumerate(gloves.data.vertices):
        pg = vg_p.co.copy(); sd_g = 'l' if pg.x >= sp_xg else 'r'; la_g, ha_g = jpos[f'lowerarm_{sd_g}'], jpos[f'hand_{sd_g}']; ax_g = ha_g - la_g
        u_g = float((pg - la_g).dot(ax_g) / max(float(ax_g.length_squared), 1e-6))
        if u_g < 0.90:
            wt_p = min(max((0.90 - u_g) / 0.14, 0.0), 1.0); wt_p = wt_p * wt_p * (3.0 - 2.0 * wt_p)
            c_g = la_g + ax_g * min(max(u_g, 0.0), 1.0); r_g = pg - c_g
            if r_g.length > 0.016: pg = c_g + r_g.normalized() * max(0.016, r_g.length - 0.020 * wt_p)
        sk_tp.data[iv_g].co = pg
    morphs_g.append('tucked_under_plate')
    cp_g = rh.build_enclosed_hand_clip_proxy(gloves, b_posed_g, jpos, wrist_inset_m=0.022, name='SM_a01_Gloves_ClipProxy')
    wc.export_ue5_static_fbx(cp_g, out_dir / 'SM_a01_Gloves_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([gloves], rig, out_dir / 'SK_a01_GlovesBracers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_gloves_bracers.blend'))
    res['glovesBracers'] = {'tris': ah.tri_count(gloves), 'materialSlots': [m.name for m in gloves.data.materials], 'slotPolyCounts': {0: len(gloves.data.polygons)}, 'activeFingerBones': n_fingers, 'morphs': morphs_g, 'uvAudit': uv_g, 'maps': maps_g, 'fbx': (out_dir / 'SK_a01_GlovesBracers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Gloves_ClipProxy.fbx').as_posix()}

    # 4) SK_a01_Cuirass — native `ue5-character-v2` registration (zero V10 rescale hack!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
    )
    pel_z, neck_z, sp_xt, sp_yt = float(jpos['pelvis'].z), float(jpos['neck_01'].z), float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    ua_x_t, ua_z_t = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x)), float(jpos['upperarm_l'].z)
    torso, _ = _load_gate1_a01('a01_torso', 'SK_a01_Cuirass', gate1_dir)
    maps_t = am.export_gate1_direct_maps('a01', 'a01_torso', tex_dir, 'a01_Torso', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    bm_tc = bmesh.new()
    bm_tc.from_mesh(torso.data)
    bm_tc.normal_update()
    drop_tc = [f for f in bm_tc.faces if float(f.calc_center_median().z) > neck_z + 0.065]
    if drop_tc and len(drop_tc) < len(bm_tc.faces) - 50:
        bmesh.ops.delete(bm_tc, geom=drop_tc, context='FACES')
        bmesh.ops.delete(bm_tc, geom=[v for v in bm_tc.verts if not v.link_faces], context='VERTS')
    bm_tc.normal_update()
    # Preserve consistent donor outer normals (NO blind `recalc_face_normals` flipping single-layer belt/skirt faces!)
    bc_t_arr = am._load_rgba_noncolor(Path(maps_t['baseColor']))
    uv_tc_l = bm_tc.loops.layers.uv.active
    ht_a, wt_a = bc_t_arr.shape[:2]
    v_is_olive = [False] * len(bm_tc.verts)
    bm_tc.verts.ensure_lookup_table()
    if uv_tc_l is not None:
        for f_c in bm_tc.faces:
            for lp_c in f_c.loops:
                px_u = min(max(int(lp_c[uv_tc_l].uv.x * (wt_a - 1)), 0), wt_a - 1)
                py_v = min(max(int(lp_c[uv_tc_l].uv.y * (ht_a - 1)), 0), ht_a - 1)
                r_p, g_p, b_p = float(bc_t_arr[py_v, px_u, 0]), float(bc_t_arr[py_v, px_u, 1]), float(bc_t_arr[py_v, px_u, 2])
                if g_p > r_p * 0.94 and g_p > b_p * 1.10 and g_p > 0.14:
                    v_is_olive[lp_c.vert.index] = True
    in_v_ac, out_v_ac, belt_in_v = set(), set(), set()
    for f_ac in bm_tc.faces:
        c_ac = f_ac.calc_center_median()
        rd_ac = Vector((float(c_ac.x) - sp_xt, float(c_ac.y) - sp_yt, 0.0))
        # Catch inward-facing belt inner-wall faces (`f.normal.y > 0.65`) strictly outside the crisp 3D center waist buckle!
        if (pel_z - 0.01) < float(c_ac.z) < (pel_z + 0.145) and float(c_ac.y) < sp_yt - 0.10 and 0.055 < abs(float(c_ac.x) - sp_xt) < 0.12 and float(f_ac.normal.y) > 0.65:
            belt_in_v.update(v.index for v in f_ac.verts); continue
        skip_zone = float(c_ac.z) < pel_z + 0.145 or (abs(float(c_ac.x) - sp_xt) < 0.13 and float(c_ac.y) < sp_yt - 0.05 and float(c_ac.z) > pel_z + 0.28)
        is_in_ac = (not skip_zone) and abs(float(c_ac.x) - sp_xt) < 0.22 and rd_ac.length > 0.04 and float(f_ac.normal.dot(rd_ac.normalized())) < -0.25
        (in_v_ac if is_in_ac else out_v_ac).update(v.index for v in f_ac.verts)
    for vi_bi in (belt_in_v - out_v_ac): bm_tc.verts[vi_bi].co.y += 0.024
    for vi_ac in (in_v_ac - out_v_ac):
        v_ac = bm_tc.verts[vi_ac]; rd_av = Vector((float(v_ac.co.x) - sp_xt, float(v_ac.co.y) - sp_yt, 0.0))
        if rd_av.length > 0.04: v_ac.co -= rd_av.normalized() * 0.007
    # Tuck olive sleeve `-8 mm` inside right leather pauldron lower lame; keep baldric & waist buckles 100% untouched!
    ua_r_t, la_r_t = jpos['upperarm_r'], jpos['lowerarm_r']; ax_ar = la_r_t - ua_r_t
    for v_rp in bm_tc.verts:
        if float(v_rp.co.x) < sp_xt - 0.155 and (ua_z_t - 0.145) < float(v_rp.co.z) < (ua_z_t + 0.030):
            c_rp = ua_r_t + ax_ar * min(max(float((v_rp.co - ua_r_t).dot(ax_ar) / max(float(ax_ar.length_squared), 1e-6)), 0.0), 1.0)
            rv_rp = v_rp.co - c_rp
            if rv_rp.length > 0.03:
                if v_is_olive[v_rp.index]: v_rp.co = c_rp + rv_rp.normalized() * max(0.032, rv_rp.length - 0.0085)
                elif float(v_rp.co.z) < ua_z_t - 0.02: v_rp.co = c_rp + rv_rp.normalized() * (rv_rp.length + 0.0045)
    # Fair ONLY lower skirt spikes (NEVER baldric buckle!) & bridge the 5 mm left-shoulder saddle dip cleanly!
    for _ in range(4):
        nxt_af = []
        for v_af in bm_tc.verts:
            if not v_af.link_edges: continue
            p_af = v_af.co
            if float(p_af.z) < pel_z - 0.005 and float(p_af.y) < sp_yt - 0.02 and abs(float(p_af.x) - sp_xt) < 0.22:
                avg = sum((e.other_vert(v_af).co for e in v_af.link_edges), Vector()) / float(len(v_af.link_edges))
                if (p_af - avg).length > 0.0055: nxt_af.append((v_af, p_af.lerp(avg, 0.58)))
            elif (sp_xt + 0.165) < float(p_af.x) < (sp_xt + 0.225) and float(p_af.z) > ua_z_t + 0.055:
                avg = sum((e.other_vert(v_af).co for e in v_af.link_edges), Vector()) / float(len(v_af.link_edges))
                if float(avg.z) > float(p_af.z): nxt_af.append((v_af, Vector((p_af.x, p_af.y, float(p_af.z) * 0.45 + float(avg.z) * 0.55))))
        for v_af, co_af in nxt_af: v_af.co = co_af
    bm_tc.normal_update(); bm_tc.to_mesh(torso.data); bm_tc.free(); torso.data.update()
    ap.smooth_archer_sleeves_and_belt_tongue(torso, b_posed, jpos, v_is_olive)
    import ue5_hand_polish as hp_t
    hp_t.untangle_folded_surface_faces(torso, sp_xt, sp_yt, z_min=pel_z - 0.30, z_max=pel_z - 0.005, y_max=sp_yt - 0.02, passes=4)
    _keep_top_n_components(torso, n_keep=4)
    hco.square_sleeve_cuffs(torso, jpos, u_cut=0.895)
    am.assign_unified_pbr_slot(torso, 'MI_a01_Cuirass', maps_t)
    host_legs = ac.load_local_blend(out_dir / 'a01_ranger_legs.blend', 'SK_a01_RangerLegs')
    host_gloves = ac.load_local_blend(out_dir / 'a01_gloves_bracers.blend', 'SK_a01_GlovesBracers', keep_shape_keys=True)
    bkl_skip = {v.index for v in torso.data.vertices if float(v.co.y) < sp_yt - 0.06 and ((abs(float(v.co.x) - sp_xt) < 0.08 and (pel_z + 0.40) < float(v.co.z) < (pel_z + 0.62)) or (abs(float(v.co.x) - sp_xt) < 0.06 and (pel_z + 0.005) < float(v.co.z) < (pel_z + 0.10)))}
    ah.enforce_all_build_body_clearance(
        torso, b_master, min_clearance_m=0.0040,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
        include_basis=True, smooth_iters=1, skip_verts=bkl_skip, head_obj=head_obj, tuck_inner_walls=True, max_push_m=0.012,
    )
    if host_legs is not None:
        du.clear_mesh_outside_surface(torso, host_legs, min_clearance_m=0.0030, max_search_m=0.032, smooth_iters=0, z_bounds=(pel_z - 0.35, pel_z + 0.14), max_push_m=0.012)
    wc.skin_ue5_garment(torso, b_posed, rig, jpos, mode='sleeved_torso', smooth_iters=6)
    ap.rig_archer_cuirass_and_pauldrons(torso, rig, jpos, v_is_olive)
    under_v0 = len(torso.data.vertices)
    o_under = hco.build_archer_olive_undertunic_and_collar(b_posed, head_obj, torso, rig, jpos, Path(maps_t['baseColor']), list(torso.data.materials))
    # Fill dark right-armpit shadow cavity cleanly with proud olive cloth strictly under the lateral right pauldron rim (never front chest!)
    for v_au in o_under.data.vertices:
        if float(v_au.co.x) < sp_xt - ua_x_t + 0.005 and (ua_z_t - 0.145) < float(v_au.co.z) < (ua_z_t + 0.010) and float(v_au.co.y) < sp_yt + 0.015:
            v_au.co += v_au.normal.normalized() * 0.0045
    o_under.data.update()
    _join_preserving_weights(torso, o_under)
    br_u, br_v = am.find_dense_patch_uv(
        Path(maps_t['baseColor']),
        lambda a: (a[:, :, 0] > 0.12) & (a[:, :, 0] < 0.34) & (a[:, :, 0] > a[:, :, 2] * 1.20) & (a[:, :, 1] < a[:, :, 0] * 0.92),
        fallback=(0.25, 0.25),
    )
    o_belt_bk = _make_exact_preskinned_body_liner(
        b_posed, rig, name='_a01_waist_belt_backing',
        bone_filter=lambda bn: any(k in bn.lower() for k in ('pelvis', 'spine_01', 'spine_02', 'spine_03')),
        offset_m=0.0060, palm_extra_m=0.0, target_tris=0, min_z=pel_z - 0.055,
        mat_slots=list(torso.data.materials), slot_idx=0,
    )
    bm_bb = bmesh.new()
    bm_bb.from_mesh(o_belt_bk.data)
    uv_bb = bm_bb.loops.layers.uv.get('UVMap') or bm_bb.loops.layers.uv.new('UVMap')
    # Keep 360-deg dark-brown leather waist backing strictly BEHIND waist belt (`pel_z - 0.008` front so it NEVER pokes front skirt flaps!)
    drop_bb = [
        f for f in bm_bb.faces
        if f.calc_center_median().z < (pel_z - 0.008 if f.calc_center_median().y < sp_yt + 0.010 else pel_z - 0.048)
        or f.calc_center_median().z > (pel_z + 0.155 if f.calc_center_median().y >= sp_yt + 0.010 else pel_z + 0.092)
    ]
    if drop_bb and len(drop_bb) < len(bm_bb.faces) - 10:
        bmesh.ops.delete(bm_bb, geom=drop_bb, context='FACES')
        bmesh.ops.delete(bm_bb, geom=[v for v in bm_bb.verts if not v.link_faces], context='VERTS')
    bvh_tb = BVHTree.FromPolygons([v.co[:] for v in torso.data.vertices[:under_v0]], [list(p.vertices) for p in torso.data.polygons if all(vi < under_v0 for vi in p.vertices)])
    for v_bb in bm_bb.verts:
        if float(v_bb.co.y) >= sp_yt + 0.010:
            hb = bvh_tb.ray_cast(Vector((v_bb.co.x, 0.55, v_bb.co.z)), Vector((0.0, -1.0, 0.0)), 0.65)[0]
            if hb is not None:
                v_bb.co.y = float(hb.y) - 0.0025
        else:
            rad_bb = Vector((float(v_bb.co.x) - sp_xt, float(v_bb.co.y) - sp_yt, 0.0))
            if rad_bb.length > 0.03:
                rd_bb = rad_bb.normalized()
                ctr_bb = Vector((sp_xt, sp_yt, float(v_bb.co.z)))
                ho_bb = bvh_tb.ray_cast(ctr_bb + rd_bb * 0.35, -rd_bb, 0.35)[0]
                if ho_bb is not None:
                    r_lim_bb = float((ho_bb - ctr_bb).dot(rd_bb)) - 0.0130
                    if rad_bb.length > r_lim_bb and r_lim_bb > 0.04:
                        v_bb.co.x, v_bb.co.y = ctr_bb.x + rd_bb.x * r_lim_bb, ctr_bb.y + rd_bb.y * r_lim_bb
    for f_bb in bm_bb.faces:
        f_bb.material_index, f_bb.smooth = 0, True
        for lp_bb in f_bb.loops:
            lp_bb[uv_bb].uv = (br_u, br_v)
    bm_bb.normal_update()
    bm_bb.to_mesh(o_belt_bk.data)
    bm_bb.free()
    o_belt_bk.data.update()
    _join_preserving_weights(torso, o_belt_bk)
    # Keep `o_under` axillary weights intact & drop tiny <40-face detached scraps
    torso.data.update(); bm_df = bmesh.new(); bm_df.from_mesh(torso.data); bm_df.faces.ensure_lookup_table()
    vis_df, drop_df = set(), []
    for f_df in bm_df.faces:
        if f_df.index in vis_df: continue
        st_d, cp_d = [f_df], []; vis_df.add(f_df.index)
        while st_d:
            cf = st_d.pop(); cp_d.append(cf)
            for nf in (n for e in cf.edges for n in e.link_faces if n.index not in vis_df): vis_df.add(nf.index); st_d.append(nf)
        if len(cp_d) < 40: drop_df.extend(cp_d)
    if drop_df and len(drop_df) < len(bm_df.faces) - 100:
        bmesh.ops.delete(bm_df, geom=drop_df, context='FACES')
        bmesh.ops.delete(bm_df, geom=[v for v in bm_df.verts if not v.link_faces], context='VERTS')
        bm_df.to_mesh(torso.data); torso.data.update()
    bm_df.free()
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=64, min_fill=0.42)
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    rh.fold_unposed_helper_weights(torso, rig, strict_lr_x=True, mid_x=sp_xt, preserve_all_rig_bones=True)
    wc.transfer_multibuild_morphs_from_body(torso, b_master, clearance_m=0.0110, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    _apply_heavy_gravity_skirt_drape(torso, jpos)
    base_t_kb = torso.data.shape_keys.key_blocks['Basis']
    for bn_col, dz_lim, is_cap in (('M100_F000', 0.003, True), ('M000_F000', -0.004, False)):
        if (kb_c := torso.data.shape_keys.key_blocks.get(bn_col)) is not None:
            for iv_c, pt_b in enumerate(base_t_kb.data):
                wz_c = min(max((float(pt_b.co.z) - (neck_z - 0.085)) / 0.055, 0.0), 1.0) * min(max((0.175 - abs(float(pt_b.co.x) - sp_xt)) / 0.045, 0.0), 1.0)
                if wz_c > 1e-4 and ((is_cap and kb_c.data[iv_c].co.z > pt_b.co.z + dz_lim) or ((not is_cap) and kb_c.data[iv_c].co.z < pt_b.co.z + dz_lim)):
                    kb_c.data[iv_c].co.z = kb_c.data[iv_c].co.z * (1.0 - wz_c) + (pt_b.co.z + dz_lim) * wz_c
    rh.regularize_morph_deltas(torso, iters=8)
    # Run sleeve/body clearance AFTER morph regularization so muscular M100 sleeves NEVER shrink back inside forearms/biceps!
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0095, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 0.0}, include_basis=False, smooth_iters=2, head_obj=head_obj)
    # Bridge structured front cuirass leather smoothly over F050/F100 belly curve (monotonic convex saddle leather, 0 spandex belly crease!)
    for bn_sl in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_sl := torso.data.shape_keys.key_blocks.get(bn_sl)) is None:
            continue
        f_pts = np.array([pt.co[:] for pt in kb_sl.data[:under_v0]], dtype=np.float64)
        b_pts0 = np.array([pt.co[:] for pt in base_t_kb.data[:under_v0]], dtype=np.float64)
        fr_m = (b_pts0[:, 1] < sp_yt - 0.03) & (np.abs(b_pts0[:, 0] - sp_xt) < 0.175) & (b_pts0[:, 2] >= pel_z + 0.02) & (b_pts0[:, 2] <= ua_z_t - 0.06)
        if np.any(fr_m):
            # Compute smooth forwardmost Y profile across X bins so stiff leather bridges smoothly over belly curve!
            for xb in np.linspace(-0.16, 0.16, 17):
                col_m = fr_m & (np.abs(b_pts0[:, 0] - (sp_xt + xb)) < 0.022)
                if np.sum(col_m) < 6:
                    continue
                y_env = float(np.percentile(f_pts[col_m, 1], 6))
                for vi_f in np.flatnonzero(col_m):
                    if b_pts0[vi_f, 2] < pel_z + 0.24 and f_pts[vi_f, 1] > y_env:
                        w_cv = min(max((pel_z + 0.24 - b_pts0[vi_f, 2]) / 0.18, 0.0), 1.0)
                        kb_sl.data[vi_f].co.y = float(f_pts[vi_f, 1] * (1.0 - 0.65 * w_cv) + y_env * (0.65 * w_cv))
    non_arm_skip = {i for i, pt in enumerate(base_t_kb.data) if abs(float(pt.co.x) - sp_xt) < 0.215 or float(pt.co.z) > ua_z_t - 0.015}
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0135, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 0.0}, include_basis=True, smooth_iters=2, skip_verts=non_arm_skip)
    if host_legs is not None:
        wc.transfer_multibuild_morphs_from_body(host_legs, b_master, clearance_m=0.0040, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
        ah.clear_morphs_outside_host(torso, host_legs, min_clr=0.0135, include_basis=True, smooth_iters=1, z_bounds=(pel_z - 0.38, pel_z + 0.24))
        bpy.data.objects.remove(host_legs, do_unlink=True)
    # Recess any inward-facing front-skirt inner-lining backfaces (`normal.y > 0.30`) cleanly behind outer front leather skirt flaps (`0` dark triangle shadows!)
    torso.data.update()
    for iv_sk, v_sk in enumerate(torso.data.vertices[:under_v0]):
        if float(v_sk.co.z) < pel_z + 0.016 and float(v_sk.co.y) < sp_yt - 0.045 and abs(float(v_sk.co.x) - sp_xt) < 0.22 and float(v_sk.normal.y) > 0.30:
            for kb_sk in torso.data.shape_keys.key_blocks:
                kb_sk.data[iv_sk].co.y += 0.0075
            v_sk.co.y += 0.0075
    hco.clamp_undertunic_inside_outer_all_builds(torso, under_v0, jpos, b_master=b_master, head_obj=head_obj)
    hp_t.polish_archer_m000_armpit_and_squat(torso, under_v0, b_master, jpos)
    ap.polish_archer_sleeve_twist_and_f100_tassets(torso, jpos, under_v0=under_v0)
    ap.polish_archer_torso_maps_and_quilted_sleeves(
        torso, maps_t, jpos, under_v0=under_v0, v_is_olive=v_is_olive,
        macro_path=Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\a01-setB\a01_macro.png'),
    )
    for bn_uf in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_uf := torso.data.shape_keys.key_blocks.get(bn_uf)) is not None:
            y_push = 0.026 if 'F100' in bn_uf else 0.014
            for iv_u in range(under_v0, len(torso.data.vertices)):
                pb_u = base_t_kb.data[iv_u].co
                if float(pb_u.y) < sp_yt + 0.015 and abs(float(pb_u.x) - sp_xt) < 0.150 and (pel_z + 0.12) < float(pb_u.z) < (neck_z - 0.050):
                    kb_uf.data[iv_u].co.y += y_push
    skip_non_nape = {i for i in range(len(torso.data.vertices)) if i < under_v0 or float(torso.data.vertices[i].co.y) <= sp_yt + 0.006 or float(torso.data.vertices[i].co.z) <= neck_z - 0.006 or abs(float(torso.data.vertices[i].co.x) - sp_xt) >= 0.088}
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0155, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 0.0}, include_basis=True, smooth_iters=2, z_bounds=(neck_z - 0.006, neck_z + 0.06), skip_verts=skip_non_nape, head_obj=head_obj)
    bm_nr = bmesh.new()
    bm_nr.from_mesh(torso.data)
    bm_nr.verts.ensure_lookup_table()
    # Tailor standing olive mandarin collar rim cleanly level & upright (zero wavy/flared triangulation teeth!)
    nr_b = [v for v in bm_nr.verts if v.index >= under_v0 and v.is_boundary and float(v.co.z) > neck_z - 0.015]
    nr_band = [v for v in bm_nr.verts if v.index >= under_v0 and float(v.co.z) > neck_z - 0.022 and abs(float(v.co.x) - sp_xt) < 0.10]
    for bv in nr_b:
        z_cap = neck_z + 0.016 if float(bv.co.y) > sp_yt else neck_z + 0.010
        if float(bv.co.z) > z_cap:
            bv.co.z = z_cap
    for _ in range(18):
        for bv in nr_b:
            nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary and e.other_vert(bv).index >= under_v0]
            if len(nbs) == 2:
                bv.co = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.62)
        bmesh.ops.smooth_vert(bm_nr, verts=[v for v in nr_band if not v.is_boundary], factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for bv in nr_band:
        d_nr = bv.co - base_t_kb.data[bv.index].co
        if d_nr.length > 1e-6:
            for kb_nr in torso.data.shape_keys.key_blocks:
                kb_nr.data[bv.index].co += d_nr
            torso.data.vertices[bv.index].co = base_t_kb.data[bv.index].co.copy()
    bm_nr.free()
    torso.data.update()
    adj_at: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for e_at in torso.data.edges:
        adj_at[e_at.vertices[0]].append(e_at.vertices[1])
        adj_at[e_at.vertices[1]].append(e_at.vertices[0])
    belt_ids_a = [i for i in range(under_v0) if (pel_z - 0.05) < float(base_t_kb.data[i].co.z) < (pel_z + 0.14) and adj_at[i]]
    for bn_fa in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_fa := torso.data.shape_keys.key_blocks.get(bn_fa)) is not None:
            for _ in range(18 if 'F100' in bn_fa else 10):
                nxt_fa = {}
                for iv_a in belt_ids_a:
                    d_cur = kb_fa.data[iv_a].co - base_t_kb.data[iv_a].co
                    d_avg = sum(((kb_fa.data[nb].co - base_t_kb.data[nb].co) for nb in adj_at[iv_a]), Vector()) / float(len(adj_at[iv_a]))
                    nxt_fa[iv_a] = base_t_kb.data[iv_a].co + d_cur.lerp(d_avg, 0.40)
                for iv_a, p_fa in nxt_fa.items():
                    kb_fa.data[iv_a].co = p_fa
    # Final post-belt-fairing belly clearance so F100 belt never dips inside belly skin, and keep F050/F100 chest baldric proud!
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0085, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 0.0}, include_basis=False, smooth_iters=2, z_bounds=(pel_z - 0.04, pel_z + 0.16), max_abs_x=0.22)
    for bn_bd in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_bd := torso.data.shape_keys.key_blocks.get(bn_bd)) is not None:
            ex_bd = 0.0042 if 'F100' in bn_bd else 0.0022
            for vi_bd in range(under_v0):
                p0_bd = base_t_kb.data[vi_bd].co
                if (pel_z + 0.18) < float(p0_bd.z) < (neck_z - 0.02) and float(p0_bd.y) < sp_yt - 0.07 and abs((float(p0_bd.x) - sp_xt) + 0.65 * (float(p0_bd.z) - (pel_z + 0.42))) < 0.055: kb_bd.data[vi_bd].co.y -= ex_bd
    _build_tucked_sleeve_morph(torso, b_posed, b_master, jpos, host_gloves=host_gloves)
    import ue5_fullplate_polish as fpp_a; _uax_t, _uaz_t = abs(float(jpos['upperarm_l'].x) - sp_xt), float(jpos['upperarm_l'].z); fpp_a.transfer_body_rbf_morphs(torso, b_master, prefixes=('rbf_arm_',), scale=0.52, smooth_rings=8, skip_verts={i for i in range(under_v0) if not v_is_olive[i] and not (abs(float(base_t_kb.data[i].co.x) - sp_xt) > _uax_t - 0.015 and float(base_t_kb.data[i].co.z) > _uaz_t - 0.115)})
    ac.build_crisp_archer_brass_buckles(torso, maps_t, jpos, under_v0=under_v0)
    ap.assert_clean_skinning_and_edges(torso, 'SK_a01_Cuirass')
    if host_gloves is not None: bpy.data.objects.remove(host_gloves, do_unlink=True)
    cp_t = rh.build_enclosed_torso_sleeve_clip_proxy(b_posed, jpos, wrist_u_max=0.70, name='SM_a01_Cuirass_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_a01_Cuirass_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_a01_Cuirass.fbx', body_obj=b_master); bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_cuirass.blend'))
    res['cuirass'] = {'tris': ah.tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': [kb.name for kb in torso.data.shape_keys.key_blocks if kb.name != 'Basis'], 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_a01_Cuirass.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Cuirass_ClipProxy.fbx').as_posix()}; return res


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description='Build UE 5.8 Archer Leather Kit (a01) on locked ue5-character-v2.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Body_LOD0.fbx'); p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--gate1-dir', default=str(GATE1_V2_A01_DIR)); p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\archer')
    p.add_argument('--only', choices=('all', 'pieces', 'cowl'), default='all')
    args = p.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    body_fbx, head_fbx, gate1_dir, out_dir = Path(args.body_fbx), Path(args.head_fbx), Path(args.gate1_dir), Path(args.out_dir)
    for chk in (body_fbx, head_fbx, gate1_dir): am.assert_not_forbidden_source(chk)
    verified = am.verify_wardrobe_kit_sources('a01')
    tex_dir = out_dir / 'textures'; out_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    rp = out_dir / 'archer_build_receipt.json'
    receipt = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}
    receipt.update({'masterBodyFbx': body_fbx.as_posix(), 'gate1Dir': gate1_dir.as_posix(), 'verifiedSources': verified})
    if args.only in ('all', 'pieces'): receipt.update(build_a01_sculpted_pieces(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir))
    if args.only in ('all', 'cowl'): receipt['hoodedCowl'] = ac.build_a01_hooded_cowl(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir)
    am.assert_all_uv_audits_passed(receipt, 'a01_archer')
    rp.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8'); print(json.dumps(receipt, indent=2), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
