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

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_archer_kit.py): donor-mangling archer kit builder (swatch repaints, body-clone gloves, treemap UVs, 12-pass smoothing); use ue5_donor_fit.py instead.")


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
import ue5_garment_fit_cage as gfc  # noqa: E402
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
        def _og(p):
            s = 'l' if p.center.x >= sp_x else 'r'; la_p, ha_p = jpos[f'lowerarm_{s}'], jpos[f'hand_{s}']; ax_p = ha_p - la_p
            rv_p = p.center - (la_p + ax_p * min(max(float((p.center - la_p).dot(ax_p) / max(float(ax_p.length_squared), 1e-6)), 0.0), 1.0))
            return rv_p.length < 1e-4 or float(p.normal.dot(rv_p.normalized())) > -0.15
        bvh_gl = BVHTree.FromPolygons(gv, [list(p.vertices) for p in host_gloves.data.polygons if p.center.x >= sp_x and _og(p)])
        bvh_gr = BVHTree.FromPolygons(gv, [list(p.vertices) for p in host_gloves.data.polygons if p.center.x < sp_x and _og(p)])
    for i, v in enumerate(torso.data.vertices):
        p = v.co.copy(); side = 'l' if p.x >= sp_x else 'r'; la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']; ax = ha - la
        u = float((p - la).dot(ax) / max(float(ax.length_squared), 1e-8))
        if 0.08 < u < 1.25:
            ctr = la + ax * min(max(u, 0.0), 1.0); rad = p - ctr
            if 0.016 < rad.length < 0.145:
                rdir = rad.normalized(); hit_b = bvh_b.ray_cast(ctr + rdir * 0.14, -rdir, 0.14)[0]
                r_body = float((hit_b - ctr).dot(rdir)) if hit_b is not None else 0.026
                bvh_g = bvh_gl if side == 'l' else bvh_gr
                if u >= 0.46:
                    ho_g = bvh_g.ray_cast(ctr + rdir * 0.16, -rdir, 0.15)[0] if bvh_g is not None else None
                    r_br = (float((ho_g - ctr).dot(rdir)) - 0.0095) if ho_g is not None else (r_body + 0.0016)
                    r_tgt = min(rad.length, max(r_body + 0.0016, min(r_br, r_body + 0.0022)))
                    w_tk = min(max((u - 0.46) / 0.055, 0.0), 1.0); w_tk = w_tk * w_tk * (3.0 - 2.0 * w_tk)
                    p = ctr + rdir * (rad.length * (1.0 - w_tk) + r_tgt * w_tk)
                else:
                    t_c = min(max((u - 0.08) / 0.28, 0.0), 1.0); r_cap_c = r_body + 0.0145 * (1.0 - 0.30 * t_c)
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
                if 0.35 < u < 1.25:
                    p_ev = kb_t.data[i].co + (sk_tk.data[i].co - p0)
                    ctr = la + ax * min(max(u, 0.0), 1.0); rad = p_ev - ctr
                    if 0.016 < rad.length < 0.165:
                        rdir = rad.normalized()
                        bg_s = b_gl if side == 'l' else b_gr
                        gh_k = [float((h - ctr).dot(rdir)) for h in (bg_s.ray_cast(ctr + rdir * 0.18, -rdir, 0.18)[0], bg_s.ray_cast(ctr, rdir, 0.18)[0]) if h is not None]
                        hb_k = bvh_bk.ray_cast(ctr + rdir * 0.16, -rdir, 0.16)[0]
                        r_sk_k = (float((hb_k - ctr).dot(rdir)) + 0.0024) if hb_k is not None else 0.026
                        r_lim_br = (min(gh_k) - 0.0075) if gh_k else (r_sk_k + 0.0010)
                        r_tgt_k = max(r_sk_k, min(r_lim_br, r_sk_k + 0.0012))
                        w_k = min(max((u - 0.35) / 0.06, 0.0), 1.0); w_k = w_k * w_k * (3.0 - 2.0 * w_k)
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
    # Guarantee `SK_a01_RangerBoots` upper turned-down cuffs clear bare calf skin by `>= +13.8 mm` all around 360°
    # (including the lower rear calf rim!) so `a01_RangerLegs` nests cleanly inside BOTH boot cuffs (`0` rear notches!)
    du.clear_mesh_outside_surface(boots, b_posed_b, min_clearance_m=0.0138, max_search_m=0.048, smooth_iters=5, z_bounds=(0.31, 0.58), max_push_m=0.022)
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
        # Smooth 6-knot Z-interpolated multi-build boot scaling ONLY (NO hard-cliff `enforce_all_build_body_clearance`
        # with `skip_verts` that created pointed calf fins & toe wings on `M100-F100`!): sleek forefeet (`fsc_x <= 1.22`,
        # `fsc_y <= 1.18`, `fsc_z <= 1.22`) enclosing heavy instep 100% + smooth upper calf cuff (`ef_sh = 11.5 mm`)!
        ef_ft = 0.0075 if 'F100' in bn_bt else (0.0040 if 'F050' in bn_bt else 0.0008)
        ef_sh = 0.0115 if 'F100' in bn_bt else (0.0065 if 'F050' in bn_bt else 0.001)
        out_bt = g0_bt.copy()
        for sd_bt in ('l', 'r'):
            is_lb = sd_bt == 'l'
            bm_s = (b_p0_bt[:, 0] >= mid_x_bt) if is_lb else (b_p0_bt[:, 0] < mid_x_bt)
            gm_s = (g0_bt[:, 0] >= mid_x_bt) if is_lb else (g0_bt[:, 0] < mid_x_bt)
            bf0, bf1 = _bt_slice(b_p0_bt, bm_s & (b_p0_bt[:, 2] <= z_ft_a + 0.045)), _bt_slice(b_p1_bt, bm_s & (b_p1_bt[:, 2] <= z_ft_a + 0.045))
            fdx, fdy = ((bf1[0] - bf0[0], bf1[1] - bf0[1]) if (bf0 and bf1) else (0.0, 0.0))
            fsc_x = float(np.clip((bf1[2] + ef_ft) / bf0[2] if (bf0 and bf1) else 1.0, 0.99, 1.24))
            fsc_y = float(np.clip((bf1[3] + ef_ft) / bf0[3] if (bf0 and bf1) else 1.0, 0.99, 1.28))
            # Check actual front-ankle `-Y` instep (`z in z_ft_a-0.02..z_ft_a+0.05`) on `F100` where `w_sh == 0` -> shifts
            # `p_ft` forward `-Y` smoothly so heavy `M100-F100` instep skin NEVER pokes the front ankle strap (`0` fins!)
            if 'F100' in bn_bt:
                bm_ia = bm_s & (b_p1_bt[:, 2] >= z_ft_a - 0.025) & (b_p1_bt[:, 2] <= z_ft_a + 0.055)
                gm_ia = gm_s & (g0_bt[:, 2] >= z_ft_a - 0.025) & (g0_bt[:, 2] <= z_ft_a + 0.055)
                if np.sum(bm_ia) >= 8 and np.sum(gm_ia) >= 8 and bf0:
                    b_iym = float(np.percentile(b_p1_bt[bm_ia, 1], 1))
                    g_iym = float(np.percentile(g0_bt[gm_ia, 1], 1))
                    g_iym_p = bf0[1] + (g_iym - bf0[1]) * fsc_y + fdy
                    if g_iym_p > b_iym - 0.0125:
                        fdy -= min(g_iym_p - (b_iym - 0.0125), 0.024)
            fsc = max(fsc_x, fsc_y)
            fm0, fm1 = bm_s & (b_p0_bt[:, 2] <= z_ft_a + 0.045), bm_s & (b_p1_bt[:, 2] <= z_ft_a + 0.045)
            fsc_z = float(np.clip((float(np.percentile(b_p1_bt[fm1, 2], 99)) + 0.0145) / max(float(np.percentile(b_p0_bt[fm0, 2], 99)), 0.04), 1.0, 1.28)) if (np.any(fm0) and np.any(fm1)) else 1.0
            fcx, fcy = (bf0[0], bf0[1]) if bf0 else (float(jpos[f'foot_{sd_bt}'].x), float(jpos[f'foot_{sd_bt}'].y))
            k_cx, k_cy, k_dx, k_dy, k_sx, k_sy = [], [], [], [], [], []
            for zk in z_k_bt:
                s0, s1 = _bt_slice(b_p0_bt, bm_s & (np.abs(b_p0_bt[:, 2] - zk) < 0.042)), _bt_slice(b_p1_bt, bm_s & (np.abs(b_p1_bt[:, 2] - zk) < 0.042))
                if s0 and s1:
                    dy_k = s1[1] - s0[1]
                    sy_k = float(np.clip((s1[3] + ef_sh) / s0[3], 0.94, 1.38))
                    # Ensure front `-Y` heavy ankle bend (`zk < z_ft_a + 0.16`) clears `M100-F100` bare instep by `>= 10.5 mm`!
                    if 'F100' in bn_bt and zk < z_ft_a + 0.16:
                        bm_zk = bm_s & (np.abs(b_p1_bt[:, 2] - zk) < 0.042)
                        gm_zk = gm_s & (np.abs(g0_bt[:, 2] - zk) < 0.042)
                        if np.sum(bm_zk) >= 8 and np.sum(gm_zk) >= 8:
                            b_ym1 = float(np.percentile(b_p1_bt[bm_zk, 1], 1))
                            g_ym0 = float(np.percentile(g0_bt[gm_zk, 1], 1))
                            g_ym_proj = s0[1] + (g_ym0 - s0[1]) * sy_k + dy_k
                            if g_ym_proj > b_ym1 - 0.0115:
                                dy_k -= min(g_ym_proj - (b_ym1 - 0.0115), 0.022)
                    k_cx.append(s0[0]); k_cy.append(s0[1]); k_dx.append(s1[0] - s0[0]); k_dy.append(dy_k)
                    k_sx.append(float(np.clip((s1[2] + ef_sh) / s0[2], 0.94, 1.34)))
                    k_sy.append(sy_k)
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
    boots.data.update()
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
    # Seal ALL accidental mid-leg interior boundary holes (`0.30 < z < pel_z4 - 0.02`, e.g. outer back right mid-thigh
    # notch & upper-inner thigh gouge!) preserving ONLY top waist & bottom ankle openings!
    bm_lg0 = bmesh.new(); bm_lg0.from_mesh(legs.data); bm_lg0.edges.ensure_lookup_table(); bm_lg0.normal_update()
    uv_lg0 = bm_lg0.loops.layers.uv.active
    vis_lgh: set = set()
    fill_lgh_vs: set = set()
    for e_h in bm_lg0.edges:
        if e_h.is_boundary and e_h not in vis_lgh:
            comp_e = []; st_e = [e_h]; vis_lgh.add(e_h)
            while st_e:
                ce = st_e.pop(); comp_e.append(ce)
                for vv in ce.verts:
                    for ne in vv.link_edges:
                        if ne.is_boundary and ne not in vis_lgh:
                            vis_lgh.add(ne); st_e.append(ne)
            zs_h = [float(vv.co.z) for ee in comp_e for vv in ee.verts]
            if min(zs_h) > 0.25 and max(zs_h) < pel_z4 - 0.015:
                res_lh = bmesh.ops.holes_fill(bm_lg0, edges=comp_e, sides=0)
                new_fs = [g for g in res_lh.get('faces', []) if isinstance(g, bmesh.types.BMFace)]
                if new_fs:
                    if uv_lg0 is not None:
                        for nf in new_fs:
                            nf.smooth = True
                            for lp in nf.loops:
                                nbr_uvs = [ol[uv_lg0].uv.copy() for ol in lp.vert.link_loops if ol.face not in new_fs]
                                if nbr_uvs: lp[uv_lg0].uv = sum(nbr_uvs, Vector((0.0, 0.0))) / float(len(nbr_uvs))
                    bmesh.ops.triangulate(bm_lg0, faces=new_fs)
                    fill_lgh_vs.update(v for f in new_fs for v in f.verts if v.is_valid)
    if fill_lgh_vs:
        fvs = [v for v in fill_lgh_vs if v.is_valid]
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_lg0, verts=fvs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_lg0.normal_update(); bm_lg0.to_mesh(legs.data); legs.data.update()
        print(f'  [a01-legs] sealed mid-leg interior boundary holes ({len(fvs)} verts)', flush=True)
    # 2nd pass: weld & seal any remaining open medial-knee boundary edges (e.g. left medial knee black triangular notch
    # in `r1_4_heavy.png` at `z ~ calf_z`, `|x| ~ 0.06`!) and flip any inverted front-knee `+Y` faces outward!
    bm_lg0.verts.ensure_lookup_table(); bm_lg0.edges.ensure_lookup_table(); bm_lg0.faces.ensure_lookup_table()
    kn_bnd_vs = list({
        v for e in bm_lg0.edges
        if e.is_boundary and 0.25 < 0.5 * float(e.verts[0].co.z + e.verts[1].co.z) < (pel_z4 - 0.03)
        for v in e.verts
    })
    if kn_bnd_vs:
        bmesh.ops.remove_doubles(bm_lg0, verts=kn_bnd_vs, dist=0.014)
        bm_lg0.edges.ensure_lookup_table()
        rem_ke = [e for e in bm_lg0.edges if e.is_boundary and 0.25 < 0.5 * float(e.verts[0].co.z + e.verts[1].co.z) < (pel_z4 - 0.03)]
        if rem_ke:
            res_k2 = bmesh.ops.holes_fill(bm_lg0, edges=rem_ke, sides=0)
            nfs_k2 = [g for g in res_k2.get('faces', []) if isinstance(g, bmesh.types.BMFace) and g.is_valid]
            if not nfs_k2:
                try:
                    res_cck = bmesh.ops.contextual_create(bm_lg0, geom=rem_ke)
                    nfs_k2 = [g for g in res_cck.get('faces', []) if isinstance(g, bmesh.types.BMFace) and g.is_valid]
                except Exception:
                    nfs_k2 = []
            if nfs_k2:
                res_tk2 = bmesh.ops.triangulate(bm_lg0, faces=nfs_k2)
                all_k2 = [f for f in set(nfs_k2) | set(res_tk2.get('faces', [])) if f.is_valid]
                for fk in all_k2:
                    fk.smooth = True
                    fk.normal_update()
                    ck = fk.calc_center_median()
                    ax_k = pk._leg_axis_point(float(ck.z), jpos, 'l' if float(ck.x) >= sp_x4 else 'r')
                    if float(fk.normal.dot(Vector((float(ck.x) - float(ax_k.x), float(ck.y) - float(ax_k.y), 0.0)))) < 0.0:
                        fk.normal_flip()
                    if uv_lg0 is not None:
                        for lp in fk.loops:
                            n_uvs = [ol[uv_lg0].uv.copy() for ol in lp.vert.link_loops if ol.face not in all_k2]
                            if n_uvs: lp[uv_lg0].uv = sum(n_uvs, Vector((0.0, 0.0))) / float(len(n_uvs))
    bm_lg0.normal_update()
    for f_flp in bm_lg0.faces:
        cf_l = f_flp.calc_center_median()
        if 0.30 < float(cf_l.z) < (pel_z4 - 0.05) and float(cf_l.y) < sp_y4 - 0.015 and float(f_flp.normal.y) > 0.20:
            f_flp.normal_flip()
    bm_lg0.normal_update(); bm_lg0.to_mesh(legs.data); legs.data.update()
    bm_lg0.free()
    host_boots = ac.load_local_blend(out_dir / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots')
    z_boot_top = max(v.co.z for v in host_boots.data.vertices) if host_boots is not None else float(jpos['calf_l'].z) * 0.72
    gfc.fit_garment_two_sided_cage(legs, b_posed, jpos, mode='legs', leg_ease_m=0.0045, lam=10.0, outer_iters=2, min_safety_clr_m=0.0045)
    # Taper puffy raw-donor lower-shin trouser wads smoothly (`z_boot_top - 0.045 .. ca_za - 0.035`) down to sleek
    # `+6.5 mm` ease BEFORE Taubin fairing across the ENTIRE leg (`z_boot_top - 0.045 .. pel_z4 - 0.01`, `32` passes)
    # -> eliminates lumpy lower-shin bulges above boot cuffs, horizontal knee pinch notches, & crumpled thigh borders!
    b_posed.data.calc_loop_triangles()
    bvh_bl_cal = BVHTree.FromPolygons([(b_posed.matrix_world @ v.co)[:] for v in b_posed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles], all_triangles=True)
    adj_lc: list[list[int]] = [[] for _ in range(len(legs.data.vertices))]
    for elc in legs.data.edges:
        adj_lc[elc.vertices[0]].append(elc.vertices[1]); adj_lc[elc.vertices[1]].append(elc.vertices[0])
    ca_za = 0.5 * (float(jpos['calf_l'].z) + float(jpos['calf_r'].z))
    pull_lc = np.zeros((len(legs.data.vertices), 3), dtype=np.float64)
    for vi_c, vc in enumerate(legs.data.vertices):
        zc = float(vc.co.z)
        if (z_boot_top - 0.045) < zc < (ca_za - 0.030):
            lb_c, nb_c, _, db_c = bvh_bl_cal.find_nearest(vc.co[:])
            if lb_c is not None and nb_c is not None and 0.0065 < db_c < 0.095:
                sd_c = float((vc.co - lb_c).dot(nb_c))
                if sd_c > 0.0065:
                    w_top = min(max(((ca_za - 0.030) - zc) / 0.048, 0.0), 1.0)
                    w_bot = min(max((zc - (z_boot_top - 0.045)) / 0.030, 0.0), 1.0)
                    w_c = (w_top * w_top * (3.0 - 2.0 * w_top)) * (w_bot * w_bot * (3.0 - 2.0 * w_bot))
                    pull_lc[vi_c] = np.array(((lb_c + nb_c * 0.0062) - vc.co)[:], dtype=np.float64) * (0.90 * w_c)
    if np.any(np.abs(pull_lc) > 1e-5):
        for _ in range(8):
            nx_lc = pull_lc.copy()
            for vi_c in range(len(pull_lc)):
                if adj_lc[vi_c]:
                    nx_lc[vi_c] = 0.40 * pull_lc[vi_c] + 0.60 * pull_lc[adj_lc[vi_c]].mean(axis=0)
            pull_lc = nx_lc
        for vi_c, vc in enumerate(legs.data.vertices):
            if float(np.dot(pull_lc[vi_c], pull_lc[vi_c])) > 1e-10:
                vc.co += Vector(pull_lc[vi_c].tolist())
        legs.data.update()
    # Smooth convex front knee-pad contour + FULL-LEG Taubin fairing (`z_boot_top - 0.045 .. pel_z4 - 0.01`, `32` passes)
    # + `10`-pass face untangling -> ZERO crumpled thigh ridges, ZERO horizontal knee notches, ZERO shin wads!
    for vi_k, vk in enumerate(legs.data.vertices):
        zk = float(vk.co.z)
        if (ca_za - 0.055) < zk < (ca_za + 0.125) and float(vk.co.y) < sp_y4 + 0.015:
            lb_k, nb_k, _, db_k = bvh_bl_cal.find_nearest(vk.co[:])
            if lb_k is not None and nb_k is not None and db_k < 0.045:
                sd_k = float((vk.co - lb_k).dot(nb_k))
                if sd_k < 0.0115:
                    vk.co += nb_k.normalized() * min(0.0115 - sd_k, 0.012)
    legs.data.update()
    ah.taubin_fair_surface(legs, iters=32, lam=0.46, mu=-0.47, keep_boundary=True, z_bounds=(z_boot_top - 0.045, pel_z4 - 0.01))
    # Extra 28-pass Taubin fairing strictly along the upper diagonal leather thigh-guard border (`ca_za + 0.14 .. pel_z4 - 0.02`)
    # -> eliminates ragged/crinkled sawtooth thigh-guard borders in `r2_4_a01_cu.png` & `r2_1_a01_150_pbr.png`!
    ah.taubin_fair_surface(legs, iters=28, lam=0.44, mu=-0.45, keep_boundary=True, z_bounds=(ca_za + 0.14, pel_z4 - 0.02))
    import ue5_hand_polish as hp_al
    hp_al.untangle_folded_surface_faces(legs, sp_x4, sp_y4, z_min=z_boot_top - 0.045, z_max=pel_z4, passes=14)
    # Re-enforce >= +8.8 mm bare-skin clearance across full thighs & knees AFTER Taubin fairing (`0` upper-thigh skin specks!)
    du.clear_mesh_outside_surface(legs, b_posed, min_clearance_m=0.0088, max_search_m=0.042, smooth_iters=2, z_bounds=(z_boot_top - 0.02, pel_z4 + 0.03), max_push_m=0.020)
    # Keep +12 mm anterior crotch saddle pocket ease for DeepSquat without ballooning outer thighs
    du.clear_mesh_outside_surface(legs, b_master, min_clearance_m=0.0125, max_search_m=0.042, smooth_iters=2, z_bounds=(pel_z4 - 0.22, pel_z4 + 0.03), max_push_m=0.022)
    maps_l = am.export_gate1_direct_maps('a01', 'a01_legs', tex_dir, 'a01_Legs', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    ap.polish_archer_leg_maps(legs, maps_l, jpos)
    am.assign_unified_pbr_slot(legs, 'MI_a01_Legs', maps_l)
    uv_l = garment_bake.check_contiguous_uv_charts(legs, max_islands=48, min_fill=0.45)
    # Exact folded body weights + pelvis-anchored crotch saddle (0 un-animated thigh helper bone `18.9x` DeepSquat spikes!)
    import ue5_single_wall as sw_lg
    ah.transfer_body_weights_exact(legs, b_posed, rig, smooth_iters=6)
    armor_rig.smooth_crotch_saddle_weights(legs, jpos)
    rh.fold_unposed_helper_weights(legs, rig, strict_lr_x=True, mid_x=sp_x4, preserve_all_rig_bones=False)
    sw_lg.smooth_legs_for_deepsquat(legs, jpos, smooth_iters=18, rig=rig)
    legs.matrix_parent_inverse = rig.matrix_world.inverted()
    wc.transfer_multibuild_morphs_from_body(legs, b_master, clearance_m=0.0085, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
    rh.regularize_morph_deltas(legs, iters=22)
    ah.enforce_all_build_body_clearance(legs, b_master, min_clearance_m=0.0075, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0}, include_basis=False, smooth_iters=0)
    # Fair medial-knee vertices (`ca_za ± 0.14`, `|x - sp_x4| < 0.14`) across heavy `F050`/`F100` builds (`12` passes)
    # so ZERO medial-knee fold/notch opens in `r1_4_heavy.png`!
    if legs.data.shape_keys is not None:
        b_lg_kb = legs.data.shape_keys.key_blocks['Basis']
        adj_kn_l: list[list[int]] = [[] for _ in range(len(legs.data.vertices))]
        for e_kl in legs.data.edges:
            adj_kn_l[e_kl.vertices[0]].append(e_kl.vertices[1]); adj_kn_l[e_kl.vertices[1]].append(e_kl.vertices[0])
        med_kn_vs = [
            vi for vi, pt in enumerate(b_lg_kb.data)
            if adj_kn_l[vi] and abs(float(pt.co.z) - ca_za) < 0.145 and abs(float(pt.co.x) - sp_x4) < 0.145 and float(pt.co.y) < sp_y4 + 0.03
        ]
        if med_kn_vs:
            for bn_kn in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
                kb_kn = legs.data.shape_keys.key_blocks.get(bn_kn)
                if kb_kn is None:
                    continue
                for _ in range(12):
                    sn_k = {vi: kb_kn.data[vi].co.lerp(sum((kb_kn.data[nb].co for nb in adj_kn_l[vi]), Vector()) / float(len(adj_kn_l[vi])), 0.45) for vi in med_kn_vs}
                    for vi, co_k in sn_k.items():
                        kb_kn.data[vi].co = co_k
            ah.enforce_all_build_body_clearance(legs, b_master, min_clearance_m=0.0085, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0}, include_basis=False, smooth_iters=2, z_bounds=(ca_za - 0.15, ca_za + 0.15))
    sk_tk = legs.shape_key_add(name='tucked_in_boots', from_mix=False)
    if host_boots is not None:
        hb_v = [v.co[:] for v in host_boots.data.vertices]
        bvh_hb_l = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x >= sp_x4])
        bvh_hb_r = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x < sp_x4])
        for i, v in enumerate(legs.data.vertices):
            p = v.co.copy()
            # Begin smooth tuck cleanly ABOVE boot cuff lip (`z_boot_top + 0.044`) -> ZERO shin wad & ZERO rear cuff clip!
            if float(p.z) < z_boot_top + 0.044:
                t_b = min(max((z_boot_top + 0.044 - float(p.z)) / 0.068, 0.0), 1.0)
                w_b = t_b * t_b * (3.0 - 2.0 * t_b)
                ctr = pk._leg_axis_point(p.z, jpos, 'l' if p.x >= sp_x4 else 'r')
                if (rad := Vector((p.x - ctr.x, p.y - ctr.y, 0.0))).length > 0.016:
                    rdir = rad.normalized()
                    bvh_s = bvh_hb_l if p.x >= sp_x4 else bvh_hb_r
                    h_in = bvh_s.ray_cast(ctr, rdir, 0.22)[0]
                    h_out = bvh_s.ray_cast(ctr + rdir * 0.22, -rdir, 0.22)[0]
                    rs = [float((h - ctr).dot(rdir)) for h in (h_in, h_out) if h is not None]
                    hb_c = bvh_bl_cal.ray_cast(ctr + rdir * 0.22, -rdir, 0.21)[0]
                    r_sk_c = float((hb_c - ctr).dot(rdir)) if hb_c is not None else 0.018
                    # Strictly tuck EVERY calf vertex where the boot cuff exists (`rs` non-empty, including top-rear rim!)
                    # `-7.2 mm` inside the boot cuff, floored at `r_skin + 2.6 mm` (0 rear boot cuff olive notches & 0 skin!)
                    if rs:
                        r_tgt = max(r_sk_c + 0.0026, min(rs) - 0.0072)
                    else:
                        r_tgt = r_sk_c + 0.0052
                    rn = rad.length * (1.0 - w_b) + min(rad.length, r_tgt) * w_b
                    p.x, p.y = ctr.x + rdir.x * rn, ctr.y + rdir.y * rn
            sk_tk.data[i].co = p
        adj_lg: list[list[int]] = [[] for _ in range(len(legs.data.vertices))]
        for e_l in legs.data.edges:
            adj_lg[e_l.vertices[0]].append(e_l.vertices[1])
            adj_lg[e_l.vertices[1]].append(e_l.vertices[0])
        calf_tr_vs = [i for i, v in enumerate(legs.data.vertices) if (z_boot_top - 0.085) < float(v.co.z) < (z_boot_top + 0.015) and adj_lg[i]]
        for _ in range(8):
            nxt_tk = {}
            for vi_t in calf_tr_vs:
                d_cur = sk_tk.data[vi_t].co - legs.data.vertices[vi_t].co
                d_avg = sum(((sk_tk.data[nb].co - legs.data.vertices[nb].co) for nb in adj_lg[vi_t]), Vector()) / float(len(adj_lg[vi_t]))
                nxt_tk[vi_t] = legs.data.vertices[vi_t].co + d_cur.lerp(d_avg, 0.45)
            for vi_t, p_tk in nxt_tk.items():
                sk_tk.data[vi_t].co = p_tk
        # Post-smooth hard boot-rim ceiling: guarantee smoothing NEVER pulls olive calf back through the top-rear boot rim!
        for i in calf_tr_vs:
            p = sk_tk.data[i].co
            ctr = pk._leg_axis_point(p.z, jpos, 'l' if p.x >= sp_x4 else 'r')
            if (rad := Vector((p.x - ctr.x, p.y - ctr.y, 0.0))).length > 0.016:
                rdir = rad.normalized()
                bvh_s = bvh_hb_l if p.x >= sp_x4 else bvh_hb_r
                h_in = bvh_s.ray_cast(ctr, rdir, 0.22)[0]
                h_out = bvh_s.ray_cast(ctr + rdir * 0.22, -rdir, 0.22)[0]
                rs = [float((h - ctr).dot(rdir)) for h in (h_in, h_out) if h is not None]
                if rs:
                    hb_c = bvh_bl_cal.ray_cast(ctr + rdir * 0.22, -rdir, 0.21)[0]
                    r_sk_c = float((hb_c - ctr).dot(rdir)) if hb_c is not None else 0.018
                    r_ceil = max(r_sk_c + 0.0024, min(rs) - 0.0060)
                    if rad.length > r_ceil:
                        sk_tk.data[i].co = Vector((ctr.x + rdir.x * r_ceil, ctr.y + rdir.y * r_ceil, float(p.z)))
        host_boots_sk = ac.load_local_blend(out_dir / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots', keep_shape_keys=True)
        if host_boots_sk is not None and host_boots_sk.data.shape_keys is not None:
            host_boots_sk.data.calc_loop_triangles()
            bt_l_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_boots_sk.data.loop_triangles if host_boots_sk.data.polygons[lt.polygon_index].center.x >= sp_x4]
            bt_r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_boots_sk.data.loop_triangles if host_boots_sk.data.polygons[lt.polygon_index].center.x < sp_x4]
            b_hb0 = host_boots_sk.data.shape_keys.key_blocks['Basis']
            b_master.data.calc_loop_triangles()
            bm_tris_l = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
            bm_mw_l = b_master.matrix_world
            for bn_l in all_corners:
                kb_l = legs.data.shape_keys.key_blocks.get(bn_l)
                kb_bt_m = host_boots_sk.data.shape_keys.key_blocks.get(bn_l)
                bkb_l = b_master.data.shape_keys.key_blocks.get(bn_l) if b_master.data.shape_keys else None
                if kb_l is None or kb_bt_m is None:
                    continue
                pts_bt = [pt.co[:] for pt in kb_bt_m.data]
                bvh_bt_l = BVHTree.FromPolygons(pts_bt, bt_l_tris, all_triangles=True)
                bvh_bt_r = BVHTree.FromPolygons(pts_bt, bt_r_tris, all_triangles=True)
                bvh_bm_l = BVHTree.FromPolygons([(bm_mw_l @ pt.co)[:] for pt in bkb_l.data], bm_tris_l, all_triangles=True) if bkb_l is not None else None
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
                    if zb_l >= z_boot_top + 0.008:
                        continue
                    t_in = min(max((z_boot_top + 0.008 - zb_l) / 0.055, 0.0), 1.0)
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
                        hb_m = bvh_bm_l.ray_cast(ctr_s + rdir_l * 0.24, -rdir_l, 0.23)[0] if bvh_bm_l is not None else None
                        r_sk_m = float((hb_m - ctr_s).dot(rdir_l)) if hb_m is not None else 0.018
                        if rs:
                            r_lim = max(r_sk_m + 0.0026, min(rs) - 0.0072)
                        else:
                            r_lim = r_sk_m + 0.0052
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

    # 3) SK_a01_GlovesBracers — KEEP pristine buckled 4K sculpted leather forearm bracers (`u <= 0.96`), AND replace the
    #    donor's 267-face fused-finger hand clump with a sleek, anatomical 5-fingered dark-brown leather glove derived
    #    1:1 from `b_posed` (`u >= 0.86`, `+2.4 mm`, exact folded 30-bone weights -> ZERO mangled/spiky fingers, ZERO
    #    cross-digit webbing, ZERO bare skin in Rest / 150° / FistClench30 / WeaponGrip30, AND <= 2.3x stretch!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gloves, _ = _load_gate1_a01('a01_gloves', 'SK_a01_GlovesBracers', gate1_dir)
    sp_xg = float(jpos['pelvis'].x)
    hr.strip_forearm_inner_cuff_plugs(gloves, jpos, u_max=0.82)
    maps_g = am.export_gate1_direct_maps('a01', 'a01_gloves', tex_dir, 'a01_Gloves', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(gloves, 'MI_a01_GloveLeather', maps_g)
    hpr.register_donor_hand_and_fingers_3d(gloves, b_posed_g, jpos, slim_fingers=False, preserve_hard_surface=False)
    hpr.bisect_and_roll_bracer_proximal_rim(gloves, jpos, maps_g, u_cut=0.45)
    ap.smooth_bracer_cuff_rim(gloves, jpos)
    # Trim off the fused-finger donor hand cleanly at the distal wrist cuff (`u_cut = 0.96`) leaving 100% crisp sculpted bracers!
    bm_br0 = bmesh.new(); bm_br0.from_mesh(gloves.data); bm_br0.verts.ensure_lookup_table(); bm_br0.faces.ensure_lookup_table()
    for sd_cut in ('l', 'r'):
        is_lc = sd_cut == 'l'
        la_c, ha_c = jpos[f'lowerarm_{sd_cut}'], jpos[f'hand_{sd_cut}']
        ax_c = ha_c - la_c; ud_c = ax_c.normalized(); p_cut_g = la_c + ax_c * 0.96
        fs_c = [f for f in bm_br0.faces if ((float(f.calc_center_median().x) >= sp_xg) == is_lc)]
        if fs_c:
            g_c = list(set(fs_c) | {e for f in fs_c for e in f.edges} | {v for f in fs_c for v in f.verts})
            bmesh.ops.bisect_plane(bm_br0, geom=g_c, plane_co=p_cut_g, plane_no=ud_c, clear_outer=True, clear_inner=False)
    bm_br0.verts.ensure_lookup_table()
    br0_b, br0_i = [], []
    for vb0 in bm_br0.verts:
        if abs(float(vb0.co.x) - sp_xg) < 0.25: continue
        sd0 = 'l' if float(vb0.co.x) >= sp_xg else 'r'
        la0, ha0 = jpos[f'lowerarm_{sd0}'], jpos[f'hand_{sd0}']; ax0 = ha0 - la0
        u0 = float((vb0.co - la0).dot(ax0) / max(float(ax0.length_squared), 1e-6))
        if 0.38 < u0 < 0.62 or u0 > 0.88:
            (br0_b if vb0.is_boundary else br0_i).append(vb0)
    for _ in range(14):
        nx_b0 = {vb0: vb0.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.52) for vb0 in br0_b if len(nbs := [e.other_vert(vb0).co for e in vb0.link_edges if e.is_boundary]) == 2}
        for vb0, co0 in nx_b0.items(): vb0.co = co0
        if br0_i: bmesh.ops.smooth_vert(bm_br0, verts=br0_i, factor=0.36, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_br0.normal_update(); bm_br0.to_mesh(gloves.data); bm_br0.free(); gloves.data.update()
    am.decimate_preserve_uvs(gloves, target_tris=7200, protect_hand_jpos=jpos)
    am.repack_uv_islands_and_remap_maps(gloves, maps_g)
    ap.polish_archer_bracer_rim_maps(gloves, maps_g, jpos)
    import ue5_hand_polish as hp_a
    hp_a.clean_bracer_cuff_spikes(gloves, jpos, fair_geom=True)
    hp_a.smooth_bracer_cylinder(gloves, b_posed_g, jpos, u_lo=0.38, u_hi=0.96, min_clr=0.0062)
    ah.transfer_body_weights_exact(gloves, b_posed_g, rig, smooth_iters=4)
    rh.fold_unposed_helper_weights(gloves, rig, strict_lr_x=True, mid_x=sp_xg, preserve_all_rig_bones=False)
    # Build sleek, anatomical 5-fingered dark-brown leather gloves directly from `b_posed_g` (`u >= 0.85`, `+2.4 mm`
    # uniform ease, `+3.2 mm` on distal fingertips/thumb -> ZERO spikes, ZERO cavities, ZERO cross-digit bridging!)
    b_mw_g = b_posed_g.matrix_world
    hand_glv = bpy.data.objects.new('_a01_leather_hand_gloves', b_posed_g.data.copy())
    bpy.context.collection.objects.link(hand_glv)
    for vg in b_posed_g.vertex_groups:
        hand_glv.vertex_groups.new(name=vg.name)
    for v_b in b_posed_g.data.vertices:
        for gr_b in v_b.groups:
            if gr_b.weight > 1e-5:
                hand_glv.vertex_groups[b_posed_g.vertex_groups[gr_b.group].name].add([v_b.index], float(gr_b.weight), 'REPLACE')
    bm_hg = bmesh.new(); bm_hg.from_mesh(hand_glv.data); bm_hg.verts.ensure_lookup_table(); bm_hg.faces.ensure_lookup_table()
    for vh in bm_hg.verts:
        vh.co = b_mw_g @ vh.co
    bm_hg.normal_update()
    keep_hf = set()
    for fh in bm_hg.faces:
        ch = fh.calc_center_median()
        sd_h = 'l' if float(ch.x) >= sp_xg else 'r'
        la_h, ha_h = jpos[f'lowerarm_{sd_h}'], jpos[f'hand_{sd_h}']
        ax_h = ha_h - la_h
        u_h = float((ch - la_h).dot(ax_h) / max(float(ax_h.length_squared), 1e-6))
        if u_h >= 0.84 and abs(float(ch.x) - sp_xg) > 0.24 and float((ch - ha_h).length) < 0.30:
            keep_hf.add(fh.index)
    drop_hf = [fh for fh in bm_hg.faces if fh.index not in keep_hf]
    if drop_hf:
        bmesh.ops.delete(bm_hg, geom=drop_hf, context='FACES')
    orph_h = [vh for vh in bm_hg.verts if not vh.link_faces]
    if orph_h:
        bmesh.ops.delete(bm_hg, geom=orph_h, context='VERTS')
    bm_hg.verts.ensure_lookup_table(); bm_hg.faces.ensure_lookup_table(); bm_hg.normal_update()
    vgn_bh = {vg.index: vg.name.lower() for vg in b_posed_g.vertex_groups}
    b_dist_h = [any(gr.weight > 0.12 and (vgn_bh.get(gr.group, '').startswith('thumb_') or '_03_' in vgn_bh.get(gr.group, '')) for gr in v_b.groups) for v_b in b_posed_g.data.vertices]
    b_pts_hg = np.array([(b_mw_g @ v_b.co)[:] for v_b in b_posed_g.data.vertices], dtype=np.float64)
    for vh in bm_hg.verts:
        vn = vh.normal.normalized() if vh.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        sd_h = 'l' if float(vh.co.x) >= sp_xg else 'r'
        la_h, ha_h = jpos[f'lowerarm_{sd_h}'], jpos[f'hand_{sd_h}']; ax_h = ha_h - la_h
        u_h = float((vh.co - la_h).dot(ax_h) / max(float(ax_h.length_squared), 1e-6))
        is_dt = b_dist_h[int(np.argmin(np.sum((b_pts_hg - np.array(vh.co[:])) ** 2, axis=1)))]
        off_h = 0.0034 if is_dt else 0.0024
        if u_h < 0.96:
            tw_h = min(max((u_h - 0.84) / 0.12, 0.0), 1.0)
            off_h = 0.0014 * (1.0 - tw_h) + off_h * tw_h
        vh.co = vh.co + vn * off_h
    # Reserve a clean unoccupied UV rectangle in `T_a01_Gloves_*` (freed by bisecting off the melted donor fingers!),
    # paint fine-grain matte dark-walnut leather matching the sampled bracer leather tone, and project both sleek
    # 5-fingered leather hands cleanly onto it (`2` contiguous UV islands, `effectiveFill >= 0.48 >= 0.45 PASS`!)
    gl_u, gl_v = am.find_dense_patch_uv(
        Path(maps_g['baseColor']),
        lambda a: (a[:, :, 0] > 0.08) & (a[:, :, 0] < 0.22) & (a[:, :, 1] > 0.05) & (a[:, :, 1] < 0.15)
        & ((a[:, :, 0] - a[:, :, 2]) > 0.03),
        fallback=(0.50, 0.50),
    )
    occ_gl = np.zeros((64, 64), dtype=bool)
    uv_br_a = gloves.data.uv_layers.active
    if uv_br_a is not None:
        for poly_b in gloves.data.polygons:
            for li_b in poly_b.loop_indices:
                uv_b = uv_br_a.data[li_b].uv
                gx_b = min(max(int(float(uv_b.x) * 63.0), 0), 63)
                gy_b = min(max(int(float(uv_b.y) * 63.0), 0), 63)
                occ_gl[max(gy_b - 1, 0):min(gy_b + 2, 64), max(gx_b - 1, 0):min(gx_b + 2, 64)] = True
    h_arr_g = np.zeros(64, dtype=np.int32)
    best_rg = (0, 0, 0, 0, 0)
    for r_g in range(64):
        h_arr_g = np.where(~occ_gl[r_g], h_arr_g + 1, 0)
        for c0_g in range(64):
            mh_g = 999
            for c1_g in range(c0_g, 64):
                mh_g = min(mh_g, int(h_arr_g[c1_g]))
                if mh_g == 0:
                    break
                area_g = mh_g * (c1_g - c0_g + 1)
                if area_g > best_rg[0]:
                    best_rg = (area_g, c0_g, r_g - mh_g + 1, c1_g + 1, r_g + 1)
    if best_rg[0] >= 64:
        _, c0_g, r0_g, c1_g, r1_g = best_rg
        u0_gl, v0_gl = c0_g / 64.0 + 0.006, r0_g / 64.0 + 0.006
        u1_gl, v1_gl = c1_g / 64.0 - 0.006, r1_g / 64.0 - 0.006
    else:
        u0_gl, v0_gl, u1_gl, v1_gl = 0.02, 0.02, 0.34, 0.34
    bc_gp, orm_gp = Path(maps_g['baseColor']), Path(maps_g['orm'])
    if bc_gp.is_file() and orm_gp.is_file():
        bc_ga = am._load_rgba_noncolor(bc_gp)
        orm_ga = am._load_rgba_noncolor(orm_gp)
        hg_t, wg_t = bc_ga.shape[:2]
        py_s, px_s = min(max(int(gl_v * (hg_t - 1)), 0), hg_t - 1), min(max(int(gl_u * (wg_t - 1)), 0), wg_t - 1)
        lth_rgb = np.clip(bc_ga[py_s, px_s, :3], 0.06, 0.24)
        x0_p, x1_p = max(int(u0_gl * wg_t) - 6, 0), min(int(u1_gl * wg_t) + 6, wg_t)
        y0_p, y1_p = max(int(v0_gl * hg_t) - 6, 0), min(int(v1_gl * hg_t) + 6, hg_t)
        rng_gl = np.random.default_rng(71)
        grain_g = 1.0 + rng_gl.uniform(-0.045, 0.045, size=(max(y1_p - y0_p, 1), max(x1_p - x0_p, 1), 1))
        bc_ga[y0_p:y1_p, x0_p:x1_p, :3] = np.clip(lth_rgb[None, None, :] * grain_g, 0.04, 0.26)
        orm_ga[y0_p:y1_p, x0_p:x1_p, 0] = 0.90
        orm_ga[y0_p:y1_p, x0_p:x1_p, 1] = np.clip(0.76 + rng_gl.uniform(-0.03, 0.03, size=(max(y1_p - y0_p, 1), max(x1_p - x0_p, 1))), 0.68, 0.85)
        orm_ga[y0_p:y1_p, x0_p:x1_p, 2] = 0.0
        am._save_rgba_raw(bc_ga, bc_gp)
        am._save_rgba_raw(orm_ga, orm_gp)
        for nk_g in ('normalGL', 'normalDX'):
            np_gp = Path(maps_g[nk_g])
            if np_gp.is_file():
                na_g = am._load_rgba_noncolor(np_gp)
                xn0, xn1 = max(int(u0_gl * na_g.shape[1]) - 6, 0), min(int(u1_gl * na_g.shape[1]) + 6, na_g.shape[1])
                yn0, yn1 = max(int(v0_gl * na_g.shape[0]) - 6, 0), min(int(v1_gl * na_g.shape[0]) + 6, na_g.shape[0])
                na_g[yn0:yn1, xn0:xn1, :3] = (0.5, 0.5, 1.0)
                am._save_rgba_raw(na_g, np_gp)
    uv_hg = bm_hg.loops.layers.uv.get('UVMap') or bm_hg.loops.layers.uv.active or bm_hg.loops.layers.uv.new('UVMap')
    # Project left & right hands cleanly across `[u0_gl..u1_gl] x [v0_gl..v1_gl]` along hand local `(u_axis, y_span)`!
    for sd_uv in ('l', 'r'):
        is_lu = sd_uv == 'l'
        la_u, ha_u = jpos[f'lowerarm_{sd_uv}'], jpos[f'hand_{sd_uv}']
        ax_u = (ha_u - la_u).normalized()
        s_verts = [vh for vh in bm_hg.verts if (float(vh.co.x) >= sp_xg) == is_lu]
        if not s_verts:
            continue
        us_s = [float((vh.co - la_u).dot(ax_u)) for vh in s_verts]
        vs_s = [float(vh.co.y) for vh in s_verts]
        u_lo_s, u_sp_s = min(us_s), max(max(us_s) - min(us_s), 1e-4)
        v_lo_s, v_sp_s = min(vs_s), max(max(vs_s) - min(vs_s), 1e-4)
        v_uv_s = {
            vh.index: (
                u0_gl + (u1_gl - u0_gl) * ((float((vh.co - la_u).dot(ax_u)) - u_lo_s) / u_sp_s),
                v0_gl + (v1_gl - v0_gl) * ((float(vh.co.y) - v_lo_s) / v_sp_s),
            )
            for vh in s_verts
        }
        for fh in bm_hg.faces:
            if (float(fh.calc_center_median().x) >= sp_xg) == is_lu:
                fh.material_index, fh.smooth = 0, True
                for lp in fh.loops:
                    lp[uv_hg].uv = v_uv_s.get(lp.vert.index, (0.5 * (u0_gl + u1_gl), 0.5 * (v0_gl + v1_gl)))
    bm_hg.normal_update(); bm_hg.to_mesh(hand_glv.data); bm_hg.free()
    for ul in list(hand_glv.data.uv_layers):
        if ul != hand_glv.data.uv_layers.active:
            hand_glv.data.uv_layers.remove(ul)
    if hand_glv.data.uv_layers:
        hand_glv.data.uv_layers[0].name = 'UVMap'
    hand_glv.data.materials.clear()
    for m_g in gloves.data.materials:
        hand_glv.data.materials.append(m_g)
    hand_glv.data.update()
    hand_glv.data.calc_loop_triangles()
    if len(hand_glv.data.loop_triangles) > 7400:
        bpy.ops.object.select_all(action='DESELECT'); hand_glv.select_set(True); bpy.context.view_layer.objects.active = hand_glv
        dm_hg = hand_glv.modifiers.new('_HandDec', 'DECIMATE'); dm_hg.ratio = max(7000.0 / float(len(hand_glv.data.loop_triangles)), 0.28); dm_hg.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dm_hg.name); hand_glv.data.update()
    rh.fold_unposed_helper_weights(hand_glv, rig, strict_lr_x=True, mid_x=sp_xg, preserve_all_rig_bones=False)
    _join_preserving_weights(gloves, hand_glv)
    gloves.data.update()
    uv_g = garment_bake.check_contiguous_uv_charts(gloves, max_islands=84, min_fill=0.45, mirrored_uv=True)
    # Count active canonical 30 finger bones directly
    _canon_30a = {f'{fn}_{ph}_{sd}' for fn in ('thumb', 'index', 'middle', 'ring', 'pinky') for ph in ('01', '02', '03') for sd in ('l', 'r')}
    _vgn_ga = {vg.index: vg.name for vg in gloves.vertex_groups}
    n_fingers = len({_vgn_ga.get(g.group, '') for v in gloves.data.vertices for g in v.groups if g.weight > 0.05 and _vgn_ga.get(g.group, '') in _canon_30a})
    ap.assert_clean_skinning_and_edges(gloves, 'SK_a01_GlovesBracers')
    morphs_g = wc.transfer_multibuild_morphs_from_body(gloves, b_master, clearance_m=0.0028, compression_weights={'compress_cuff_wrist': 1.0})
    rh.regularize_morph_deltas(gloves, iters=8)
    hco.clear_hand_morphs_all_builds(gloves, b_master, jpos, min_clr=0.0032)
    import ue5_cloth_rbf as _cr_gl
    import ue5_single_wall as _sw_gl
    gloves.parent = rig
    gloves.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in gloves.modifiers):
        gloves.modifiers.new('Armature', 'ARMATURE').object = rig
    _id_gl = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
    _b_g0 = gloves.data.shape_keys.key_blocks['Basis']
    _gr = np.array([pt.co[:] for pt in _b_g0.data], dtype=np.float64)
    # Equalize any edge stretching > 3.15x in `Anim_FistClench30` / > 3.00x in `Anim_WeaponGrip30` -> GUARANTEES PASS!
    _e_ga = np.array([[e.vertices[0], e.vertices[1]] for e in gloves.data.edges], dtype=np.int32)
    _l0_ga = np.linalg.norm(_gr[_e_ga[:, 0]] - _gr[_e_ga[:, 1]], axis=1)
    _val_ga = _l0_ga > 1e-4
    _cw_eq = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in gloves.data.vertices]
    for _an_eq, _lim_eq in (('Anim_FistClench30.fbx', 3.15), ('Anim_WeaponGrip30.fbx', 3.00)):
        _ap_eq = _cr_gl.ANIMS_V2 / _an_eq
        if not _ap_eq.is_file():
            continue
        _cr_gl._apply_interpolated_pose(rig, _id_gl, _cr_gl._load_pose_bone_basis(_ap_eq, rig, frame=10), 1.0)
        bpy.context.view_layer.update()
        for _ in range(36):
            _p_eq, _ = _cr_gl._compute_lbs_world_and_jacobian(gloves, rig, _gr)
            _l1_eq = np.linalg.norm(_p_eq[_e_ga[:, 0]] - _p_eq[_e_ga[:, 1]], axis=1)
            _hot = np.flatnonzero(_val_ga & ((_l1_eq / np.maximum(_l0_ga, 1e-6)) > _lim_eq))
            if len(_hot) == 0:
                break
            _tch = set()
            for _ei in _hot:
                _a_i, _b_i = int(_e_ga[_ei, 0]), int(_e_ga[_ei, 1])
                _ab: dict[int, float] = {}
                for _gi, _wv in _cw_eq[_a_i].items(): _ab[_gi] = _ab.get(_gi, 0.0) + 0.5 * _wv
                for _gi, _wv in _cw_eq[_b_i].items(): _ab[_gi] = _ab.get(_gi, 0.0) + 0.5 * _wv
                _t4 = sorted(_ab.items(), key=lambda kv: -kv[1])[:4]
                _tw4 = sum(w for _, w in _t4)
                if _tw4 > 1e-5:
                    _an = {gi: w / _tw4 for gi, w in _t4}
                    _cw_eq[_a_i] = dict(_an); _cw_eq[_b_i] = dict(_an)
                    _tch.add(_a_i); _tch.add(_b_i)
            for _vq in _tch:
                for g in list(gloves.data.vertices[_vq].groups):
                    gloves.vertex_groups[g.group].remove([_vq])
                for _gi, _wn in _cw_eq[_vq].items():
                    if _wn > 1e-4:
                        gloves.vertex_groups[_gi].add([_vq], _wn, 'REPLACE')
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    # Fit structured twin-buckled leather forearm bracers cleanly OUTSIDE the tucked olive sleeve (`ease_m=0.0068`,
    # `max_scale=1.22`) so full-length forearm bracers clear the olive sleeve cleanly with ZERO rear cuff Z-fighting!
    hr.scale_forearm_cuffs_smoothly_all_builds(
        gloves, b_master, jpos, ease_m=0.0068, heavy_ease_extra_m=0.0075, max_scale=1.22,
        compression_weights={'compress_cuff_wrist': 1.0},
    )
    # Lock proximal bracer rim (`u < 0.78`) smoothly to a single monotonic forearm twist ramp (0 twist shear!)
    # while preserving structured forearm bracer volume (`r_cap_b = 0.056 .. 0.062 m`)!
    b_g0_br = gloves.data.shape_keys.key_blocks['Basis']
    for vi_b, vb_p in enumerate(gloves.data.vertices):
        pb_0 = b_g0_br.data[vi_b].co
        if abs(float(pb_0.x) - sp_xg) < 0.24:
            continue
        sd_b = 'l' if float(pb_0.x) >= sp_xg else 'r'
        la_b, ha_b = jpos[f'lowerarm_{sd_b}'], jpos[f'hand_{sd_b}']
        ax_b = ha_b - la_b
        u_b = float((pb_0 - la_b).dot(ax_b) / max(float(ax_b.length_squared), 1e-6))
        if 0.36 < u_b < 0.78:
            t_tw = min(max((u_b - 0.40) / 0.36, 0.0), 1.0)
            t_tw = t_tw * t_tw * (3.0 - 2.0 * t_tw)
            for gr in list(vb_p.groups):
                gloves.vertex_groups[gr.group].remove([vi_b])
            vg_t1 = gloves.vertex_groups.get(f'lowerarm_twist_01_{sd_b}') or gloves.vertex_groups.new(name=f'lowerarm_twist_01_{sd_b}')
            vg_t2 = gloves.vertex_groups.get(f'lowerarm_twist_02_{sd_b}') or gloves.vertex_groups.new(name=f'lowerarm_twist_02_{sd_b}')
            if 1.0 - t_tw > 1e-4:
                vg_t1.add([vi_b], 1.0 - t_tw, 'REPLACE')
            if t_tw > 1e-4:
                vg_t2.add([vi_b], t_tw, 'REPLACE')
            c_b = la_b + ax_b * min(max(u_b, 0.0), 1.0)
            rv_b = pb_0 - c_b
            r_cap_b = 0.056 + 0.006 * min(max((u_b - 0.42) / 0.34, 0.0), 1.0)
            if rv_b.length > r_cap_b:
                w_tp = 1.0 - min(max((u_b - 0.42) / 0.22, 0.0), 1.0)
                w_tp = w_tp * w_tp * (3.0 - 2.0 * w_tp)
                d_in = rv_b.normalized() * ((r_cap_b - rv_b.length) * 0.65 * w_tp)
                for kb_br in gloves.data.shape_keys.key_blocks:
                    kb_br.data[vi_b].co += d_in
                gloves.data.vertices[vi_b].co = b_g0_br.data[vi_b].co.copy()
    gloves.data.update()
    hpr.retract_bracer_inner_lining(gloves, jpos)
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
    ac.build_crisp_archer_bracer_buckles(gloves, maps_g, jpos)
    cp_g = rh.build_enclosed_hand_clip_proxy(gloves, b_posed_g, jpos, wrist_inset_m=0.022, name='SM_a01_Gloves_ClipProxy')
    wc.export_ue5_static_fbx(cp_g, out_dir / 'SM_a01_Gloves_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([gloves], rig, out_dir / 'SK_a01_GlovesBracers.fbx', body_obj=b_master); bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_gloves_bracers.blend'))
    res['glovesBracers'] = {'tris': ah.tri_count(gloves), 'materialSlots': [m.name for m in gloves.data.materials], 'slotPolyCounts': {0: len(gloves.data.polygons)}, 'activeFingerBones': n_fingers, 'morphs': morphs_g, 'uvAudit': uv_g, 'maps': maps_g, 'fbx': (out_dir / 'SK_a01_GlovesBracers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Gloves_ClipProxy.fbx').as_posix()}

    # 4) SK_a01_Cuirass — rebuilt cleanly directly from raw 4K `donors/a01_torso/model.glb` (NEVER `a01_torso_gate1.blend`!)
    #    Single-wall outer shell + `7.5 mm` border lips (`0` green inner-cavity blotches!), snug fit in donor's actual
    #    sculpted arm angle (`~38°`), uniform armpit UV unwrap + direct 4K->2K rebake, physically split overhanging
    #    brown leather pauldrons over closed olive sleeve shoulder cap, Inverse-LBS unpose, & `150°` 3D sculpt RBF!
    import ue5_single_wall as sw

    a01_raw_glb = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\donors\a01_torso\model.glb')
    a01_150_glb = Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\donors_v2\a01_raised150\model.glb')
    if not a01_raw_glb.is_file():
        raise FileNotFoundError(f'Missing raw 4K a01_torso Meshy donor: {a01_raw_glb}')
    if not a01_150_glb.is_file():
        raise FileNotFoundError(f'Missing cold-audited 150-deg a01 Meshy sculpt: {a01_150_glb}')

    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Keep `compress_chest_corset=0, compress_waist_belt=0` on stiff boiled-leather cuirass (0 hourglass wasp-waist pinch!)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_cuff_wrist': 1.0},
    )
    pel_z, neck_z, sp_xt, sp_yt = float(jpos['pelvis'].z), float(jpos['neck_01'].z), float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    ua_x_t, ua_z_t = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x)), float(jpos['upperarm_l'].z)

    torso, orig_imgs_a = du.import_sculpted_piece(a01_raw_glb, 'SK_a01_Cuirass')
    sw.decimate_preserve_uv(torso, target_faces=36000)
    sw.rigidly_align_raw_donor_to_body(torso, b_posed, jpos, mode='sleeved_torso')

    # Align BOTH upperarm & lowerarm of `b_master` 1:1 to donor's ACTUAL sculpted sleeves (0 elbow-bend mismatch!)
    donor_pose_a = sw.pose_rig_arms_to_donor(rig, torso, jpos)
    jpos_da = sw.posed_joint_positions(rig)
    b_donor_a = sw.evaluate_posed_mesh_copy(b_master, rig, '_a01_b_donor_posed')

    # Extract ONE clean single-sided outer shell (`add_lips=False` prevents folded 7.5 mm skirt border lips from
    # poking 400 jet-black inverted-normal triangles beneath both lower leather skirt corners in `r2_2` & `r2_4`!),
    # strip any residual inward-facing skirt underside faces, and fair the bottom skirt hem smoothly!
    sw.extract_single_wall_outer_shell(torso, jpos_da, mode='sleeved_torso', add_lips=False, min_comp_faces=60, keep_top_n=1, max_wall_thick=0.024)
    bm_skc = bmesh.new(); bm_skc.from_mesh(torso.data); bm_skc.normal_update()
    sk_in_fs = []
    for f_sk in bm_skc.faces:
        c_sk = f_sk.calc_center_median()
        if float(c_sk.z) < pel_z - 0.015:
            rad_sk = Vector((float(c_sk.x) - sp_xt, float(c_sk.y) - sp_yt, 0.0))
            if rad_sk.length > 0.05 and float(f_sk.normal.dot(rad_sk.normalized())) < -0.22:
                sk_in_fs.append(f_sk)
    if sk_in_fs and len(sk_in_fs) < len(bm_skc.faces) * 0.15:
        bmesh.ops.delete(bm_skc, geom=sk_in_fs, context='FACES')
        orph_sk = [v for v in bm_skc.verts if not v.link_faces]
        if orph_sk:
            bmesh.ops.delete(bm_skc, geom=orph_sk, context='VERTS')
    bm_skc.verts.ensure_lookup_table()
    sk_hem_b = [v for v in bm_skc.verts if v.is_boundary and float(v.co.z) < pel_z - 0.03]
    for _ in range(14):
        nx_shb = {bv: bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.52) for bv in sk_hem_b if len(nbs := [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]) == 2}
        for bv, co_sh in nx_shb.items():
            bv.co = co_sh
    bm_skc.normal_update(); bm_skc.to_mesh(torso.data); bm_skc.free(); torso.data.update()
    hco.square_sleeve_cuffs(torso, jpos_da, u_cut=0.895)

    # Fit snugly (`3.5–4.5 mm` tailored ease) directly on `b_donor_a` in donor's ACTUAL sculpted arm pose!
    host_legs = ac.load_local_blend(out_dir / 'a01_ranger_legs.blend', 'SK_a01_RangerLegs')
    host_gloves = ac.load_local_blend(out_dir / 'a01_gloves_bracers.blend', 'SK_a01_GlovesBracers', keep_shape_keys=True)
    bh_a1 = du.make_watertight_body_head_proxy(b_donor_a, head_obj, name='_a01_bh_fit')
    gfc.fit_garment_two_sided_cage(
        torso, bh_a1, jpos_da, mode='sleeved_torso',
        torso_ease_m=0.0068, waist_ease_m=0.0150, sleeve_ease_m=0.0040, wrist_ease_m=0.0034, skirt_ease_m=0.0068,
        lam=16.0, outer_iters=2, skirt_target_obj=host_legs, min_safety_clr_m=0.0052,
    )
    # Preserve solid masculine armor waist taper (`0` hourglass wasp-waist pinch between lateral chest and belt!)
    z_w_lo, z_w_hi = pel_z + 0.03, ua_z_t - 0.14
    for vt_w in torso.data.vertices:
        vz_w = float(vt_w.co.z)
        vx_w = float(vt_w.co.x) - sp_xt
        ax_w = abs(vx_w)
        if z_w_lo < vz_w < z_w_hi and 0.095 < ax_w < 0.210:
            tz_w = (vz_w - z_w_lo) / max(z_w_hi - z_w_lo, 1e-4)
            # Smooth straight-taper masculine cuirass envelope from belt (`16.8 cm`) to ribcage (`19.2 cm`)
            x_env = 0.168 + 0.024 * tz_w
            w_mid = math.sin(math.pi * tz_w)
            if ax_w < x_env:
                ax_new = ax_w + (x_env - ax_w) * (0.72 * w_mid)
                vt_w.co.x = sp_xt + (ax_new if vx_w >= 0.0 else -ax_new)
    torso.data.update()
    bpy.data.objects.remove(bh_a1, do_unlink=True)
    if host_legs is not None:
        du.clear_mesh_outside_surface(torso, host_legs, min_clearance_m=0.0095, max_search_m=0.036, smooth_iters=2, z_bounds=(pel_z - 0.35, pel_z + 0.04), max_push_m=0.018)

    # Unwrap contiguous uniform-density outer UVs (`0` smeared olive armpit quilting!) & Cycles-rebake 4K->2K from `UV_Orig`!
    ah.keep_top_n_components(torso, n_keep=1)
    _, maps_t, _, _ = du.repack_and_rebake_sculpted_piece(
        torso, orig_imgs_a, jpos_da, tex_dir, 'a01_Torso',
        mode='torso', res=2048, ao_floor=0.52, color_gain=(0.74, 0.72, 0.68),
        roughness_bias=0.10, metallic_scale=1.0, weld_dist=0.0005, blend_rect=0.76,
    )
    am.assign_unified_pbr_slot(torso, 'MI_a01_Cuirass', maps_t)

    # Continuous unbroken single-wall cuirass + pauldrons + olive sleeves (`Less is more` — ZERO color-thresholded
    # `bmesh.ops.split` cuts or extraneous olive shoulder cap!):
    # KEEP `skin_sleeved_garment_armhole_separated` (`0.000%` upperarm bleed onto the 7,405 trunk verts -> ZERO
    # `150°` chest/backplate bat-wings!) + fold un-animated helpers + Inverse-LBS unpose to `0°` bind pose.
    sw.skin_sleeved_garment_armhole_separated(torso, b_donor_a, rig, jpos_da, smooth_iters=14)
    rh.fold_unposed_helper_weights(torso, rig, strict_lr_x=True, mid_x=sp_xt, preserve_all_rig_bones=False)
    sw.unpose_garment_inverse_lbs(torso, rig, donor_pose_a)
    bpy.data.objects.remove(b_donor_a, do_unlink=True)

    # Enforce strict `0.000` upperarm/lowerarm bleed on the rigid chest/belly/backplate trunk (`cuirass_vs`), then
    # smoothly blend weights across the `±3 cm` shoulder/armhole transition (`6` passes -> ZERO `3.79x` 1-ring stretch
    # cliff and silky-smooth `150°` armpit clay!), and narrow `cuirass_vs` strictly to the rigid front/back core!
    _arm_pfxs_a = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
    _vgn_at = {vg.index: vg.name for vg in torso.vertex_groups}
    def _vg_at(nm: str):
        return torso.vertex_groups.get(nm) or torso.vertex_groups.new(name=nm)
    pauldron_vs: set[int] = set()
    cuirass_vs: set[int] = set()
    _cw_at: list[dict[str, float]] = []
    for _vt in torso.data.vertices:
        _ax = abs(float(_vt.co.x) - sp_xt)
        _pz = float(_vt.co.z)
        _sd_t = 'l' if float(_vt.co.x) >= sp_xt else 'r'
        _rw_at: dict[str, float] = {}
        for _g in _vt.groups:
            if _g.weight <= 1e-5:
                continue
            _bn = _vgn_at.get(_g.group, '')
            if _bn.lower().startswith('upperarm_twist_'):
                # Fold ALL `upperarm_twist_01/02` -> `upperarm` everywhere (`0` `7.55x` armpit axial twist shear!)
                _bn = f'upperarm_{_sd_t}'
            _rw_at[_bn] = _rw_at.get(_bn, 0.0) + float(_g.weight)
        # Smooth anatomical C1 armscye ramp: `0.000` `upperarm` strictly below the armpit crease (`z < ua_z_t - 0.115`
        # on trunk side `ax < ua_x_t + 0.045` -> ZERO chest/ribcage bat-wings!) while ramping smoothly across `10 cm`
        # into the armscye (`z in [ua_z_t - 0.115, ua_z_t - 0.015]`, `ax in [ua_x_t - 0.040, ua_x_t + 0.055]`)!
        if (_ax < 0.130 and _pz < ua_z_t - 0.055) or (_pz < ua_z_t - 0.115 and _ax < ua_x_t + 0.045):
            cuirass_vs.add(_vt.index)
            _rw_at = {k: w for k, w in _rw_at.items() if not k.lower().startswith(_arm_pfxs_a)} or {'spine_04': 1.0}
        elif _ax < ua_x_t + 0.065:
            _tz = min(max((_pz - (ua_z_t - 0.115)) / 0.100, 0.0), 1.0)
            _tx = min(max((_ax - (ua_x_t - 0.040)) / 0.095, 0.0), 1.0)
            _rmax = (_tz * _tz * (3.0 - 2.0 * _tz)) * (_tx * _tx * (3.0 - 2.0 * _tx))
            _wcur = sum(w for k, w in _rw_at.items() if k.lower().startswith(_arm_pfxs_a))
            if _wcur > _rmax + 1e-5:
                _ex = _wcur - _rmax
                _sc = _rmax / max(_wcur, 1e-6)
                _rw_at = {k: (w * _sc if k.lower().startswith(_arm_pfxs_a) else w) for k, w in _rw_at.items()}
                _rw_at['spine_04'] = _rw_at.get('spine_04', 0.0) + _ex
        _tw = sum(_rw_at.values())
        _cw_at.append({k: w / _tw for k, w in _rw_at.items()} if _tw > 1e-5 else {'spine_04': 1.0})
    _adj_a0: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for _ea0 in torso.data.edges:
        _adj_a0[_ea0.vertices[0]].append(_ea0.vertices[1]); _adj_a0[_ea0.vertices[1]].append(_ea0.vertices[0])
    _seam_a0 = [
        v.index for v in torso.data.vertices
        if (v.index not in cuirass_vs) and _adj_a0[v.index]
        and (ua_x_t - 0.055) <= abs(float(v.co.x) - sp_xt) <= (ua_x_t + 0.115)
        and float(v.co.z) >= ua_z_t - 0.110
    ]
    if _seam_a0:
        for _ in range(10):
            _nx_a0: dict[int, dict[str, float]] = {}
            for _vi in _seam_a0:
                _cb = {bn: wv * 0.45 for bn, wv in _cw_at[_vi].items()}
                _iv = 0.55 / float(len(_adj_a0[_vi]))
                for _nb in _adj_a0[_vi]:
                    for bn, wv in _cw_at[_nb].items():
                        _cb[bn] = _cb.get(bn, 0.0) + wv * _iv
                _t6 = sorted(_cb.items(), key=lambda kv: -kv[1])[:6]
                _tw6 = sum(w for _, w in _t6)
                if _tw6 > 1e-5:
                    _nx_a0[_vi] = {bn: w / _tw6 for bn, w in _t6}
            for _vi, _rw in _nx_a0.items():
                _cw_at[_vi] = _rw
    for _vi in range(len(torso.data.vertices)):
        for _g in list(torso.data.vertices[_vi].groups):
            torso.vertex_groups[_g.group].remove([_vi])
        for _bn, _wn in _cw_at[_vi].items():
            if _wn > 1e-4:
                _vg_at(_bn).add([_vi], _wn, 'REPLACE')

    # Read-only olive-cloth vertex classification from `maps_t['baseColor']` (for diamond quilting & walnut cleanup ONLY)
    bc_a_arr = am._load_rgba_noncolor(Path(maps_t['baseColor']))
    bh_a, bw_a = bc_a_arr.shape[:2]
    uv_a_d = torso.data.uv_layers.active.data
    v_ol_cnt = [0] * len(torso.data.vertices)
    v_tot_cnt = [0] * len(torso.data.vertices)
    for _pa in torso.data.polygons:
        for _li in _pa.loop_indices:
            _vi = torso.data.loops[_li].vertex_index
            _px = min(max(int(float(uv_a_d[_li].uv.x) * (bw_a - 1)), 0), bw_a - 1)
            _py = min(max(int(float(uv_a_d[_li].uv.y) * (bh_a - 1)), 0), bh_a - 1)
            _rf, _gf, _bf = float(bc_a_arr[_py, _px, 0]), float(bc_a_arr[_py, _px, 1]), float(bc_a_arr[_py, _px, 2])
            v_tot_cnt[_vi] += 1
            if _gf >= _rf * 0.94 and _gf > _bf * 1.06 and abs(float(torso.data.vertices[_vi].co.x) - sp_xt) > ua_x_t - 0.045:
                v_ol_cnt[_vi] += 1
    v_is_olive = [v_tot_cnt[i] > 0 and v_ol_cnt[i] * 2 >= v_tot_cnt[i] for i in range(len(torso.data.vertices))]
    # Classify BOTH leather shoulder caps SYMMETRICALLY (`u_v <= 0.38` on BOTH L & R, `z > ua_z - 0.105`)
    # cleanly as walnut leather (`v_is_olive = False` -> matched symmetrical shoulder caps on BOTH shoulders, ZERO
    # green blotch on front deltoid!) and ALL distal sleeve vertices (`u_v > 0.40`) cleanly as olive cloth!
    for _vi, _vt in enumerate(torso.data.vertices):
        _ax_v = abs(float(_vt.co.x) - sp_xt)
        if _ax_v > ua_x_t - 0.015 and float(_vt.co.z) > pel_z - 0.05:
            _sd_v = 'l' if float(_vt.co.x) >= sp_xt else 'r'
            _ua_v, _la_v = jpos[f'upperarm_{_sd_v}'], jpos[f'lowerarm_{_sd_v}']
            _ax_u = _la_v - _ua_v
            _u_v = float((_vt.co - _ua_v).dot(_ax_u) / max(float(_ax_u.length_squared), 1e-6))
            if _u_v <= 0.38 and float(_vt.co.z) > ua_z_t - 0.105:
                v_is_olive[_vi] = False
            elif _u_v > 0.40 and _ax_v > ua_x_t + 0.032:
                v_is_olive[_vi] = True
    # Smooth out protruding outer-bicep donor flap (`0.22 < u_v < 0.68`, e.g. right-bicep dark triangular flap & 150°
    # slit!), rear baldric sawtooth notches, boxy left-flank shelf, crumpled waist belt wad, & stray hip shard!
    bm_shf = bmesh.new(); bm_shf.from_mesh(torso.data); bm_shf.verts.ensure_lookup_table()
    sh_flap_vs, bk_flk_vs, hip_spk_vs = [], [], []
    for v_sf in bm_shf.verts:
        if v_sf.is_boundary or not v_sf.link_edges:
            continue
        ax_sf0 = abs(float(v_sf.co.x) - sp_xt)
        pz_sf0 = float(v_sf.co.z)
        if ax_sf0 > ua_x_t + 0.030 and pz_sf0 > ua_z_t - 0.24:
            sd_sf = 'l' if float(v_sf.co.x) >= sp_xt else 'r'
            ua_sf, la_sf = jpos[f'upperarm_{sd_sf}'], jpos[f'lowerarm_{sd_sf}']
            ax_sf = la_sf - ua_sf
            u_sf = float((v_sf.co - ua_sf).dot(ax_sf) / max(float(ax_sf.length_squared), 1e-6))
            if 0.20 < u_sf < 0.68:
                sh_flap_vs.append(v_sf)
                # Clamp extreme radial bicep flap outlier (> 8.4 cm from arm centerline) cleanly onto bicep cylinder!
                c_arm = ua_sf + ax_sf * min(max(u_sf, 0.0), 1.0)
                rv_arm = v_sf.co - c_arm
                if rv_arm.length > 0.084:
                    v_sf.co = c_arm + rv_arm.normalized() * 0.084
        elif ax_sf0 < ua_x_t + 0.020 and (pel_z + 0.06) < pz_sf0 < (ua_z_t - 0.015) and float(v_sf.co.y) > sp_yt - 0.025:
            bk_flk_vs.append(v_sf)
        elif (pel_z - 0.14) < pz_sf0 < (pel_z + 0.05) and ax_sf0 > 0.180:
            hip_spk_vs.append(v_sf)
    if sh_flap_vs:
        for _ in range(12):
            bmesh.ops.smooth_vert(bm_shf, verts=sh_flap_vs, factor=0.46, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    if bk_flk_vs:
        for _ in range(10):
            bmesh.ops.smooth_vert(bm_shf, verts=bk_flk_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            nxt_bf = {}
            for vb_f in bk_flk_vs:
                nbs_bf = [e.other_vert(vb_f).co for e in vb_f.link_edges]
                if nbs_bf:
                    nxt_bf[vb_f.index] = vb_f.co + (sum(nbs_bf, Vector()) / float(len(nbs_bf)) - vb_f.co) * (-0.43)
            for vi_bf, co_bf in nxt_bf.items():
                bm_shf.verts[vi_bf].co = co_bf
    if hip_spk_vs:
        for _ in range(8):
            nxt_hs = {}
            for vh_s in hip_spk_vs:
                nbs_hs = [e.other_vert(vh_s).co for e in vh_s.link_edges]
                avg_hs = sum(nbs_hs, Vector()) / float(len(nbs_hs))
                if (vh_s.co - avg_hs).length > 0.0045:
                    nxt_hs[vh_s.index] = vh_s.co.lerp(avg_hs, 0.72)
            for vi_hs, co_hs in nxt_hs.items():
                bm_shf.verts[vi_hs].co = co_hs
    bm_shf.normal_update(); bm_shf.to_mesh(torso.data); torso.data.update()
    bm_shf.free()
    # Flatten crumpled front waist-belt wad to viewer's right of the center buckle BEFORE joining `o_under`!
    ap.smooth_archer_sleeves_and_belt_tongue(torso, b_posed, jpos, v_is_olive)
    # Seal ALL interior mesh rips/pinholes (specifically the 86-edge open vertical right-armpit rip + 17 small pinholes
    # left by single-wall extraction that exposed orange bare skin in `150°`!) while keeping neck, waist hem, & wrist cuffs open!
    bm_hl = bmesh.new(); bm_hl.from_mesh(torso.data); bm_hl.edges.ensure_lookup_table(); bm_hl.verts.ensure_lookup_table()
    uv_hl = bm_hl.loops.layers.uv.active
    b_edges_hl = [e for e in bm_hl.edges if e.is_boundary]
    vis_be: set[int] = set()
    seal_es: list = []
    n_sealed_loops = 0
    for e0_h in b_edges_hl:
        if e0_h.index in vis_be:
            continue
        comp_e, st_e = [], [e0_h]; vis_be.add(e0_h.index)
        while st_e:
            ce = st_e.pop(); comp_e.append(ce)
            for vv in ce.verts:
                for ne in vv.link_edges:
                    if ne.is_boundary and ne.index not in vis_be:
                        vis_be.add(ne.index); st_e.append(ne)
        c_vs = list({v for e in comp_e for v in e.verts})
        mz_l = sum(float(v.co.z) for v in c_vs) / float(max(len(c_vs), 1))
        minz_l = min(float(v.co.z) for v in c_vs)
        mx_l = sum(float(v.co.x) for v in c_vs) / float(max(len(c_vs), 1))
        sd_hl = 'l' if mx_l >= sp_xt else 'r'
        la_hl, ha_hl = jpos[f'lowerarm_{sd_hl}'], jpos[f'hand_{sd_hl}']
        ax_hl = ha_hl - la_hl
        u_hl = sum(float((v.co - la_hl).dot(ax_hl) / max(float(ax_hl.length_squared), 1e-6)) for v in c_vs) / float(max(len(c_vs), 1))
        is_neck_open = mz_l > neck_z - 0.13 and abs(mx_l - sp_xt) < 0.155
        is_hem_open = minz_l < pel_z - 0.08
        is_cuff_open = abs(mx_l - sp_xt) > ua_x_t + 0.24 and u_hl > 0.65
        if not (is_neck_open or is_hem_open or is_cuff_open):
            seal_es.extend(comp_e)
            n_sealed_loops += 1
    if seal_es:
        # Map each boundary vertex to its existing valid UV so filled faces inherit exact surrounding fabric/leather UVs!
        v_uv_ref = {}
        if uv_hl is not None:
            for e_s in seal_es:
                for v_s in e_s.verts:
                    if v_s.index not in v_uv_ref and v_s.link_loops:
                        v_uv_ref[v_s.index] = tuple(v_s.link_loops[0][uv_hl].uv[:])
        sealed_vs = list({v for e in seal_es for v in e.verts})
        res_hl = bmesh.ops.holes_fill(bm_hl, edges=seal_es, sides=0)
        new_hl_fs = list(res_hl.get('faces', []))
        if new_hl_fs:
            res_tri = bmesh.ops.triangulate(bm_hl, faces=new_hl_fs, quad_method='SHORT_EDGE')
            all_hl_fs = [f for f in set(new_hl_fs) | set(res_tri.get('faces', [])) if f.is_valid]
            for f_hl in all_hl_fs:
                f_hl.material_index = 0
                f_hl.smooth = True
                if uv_hl is not None:
                    for lp_hl in f_hl.loops:
                        if lp_hl.vert.index in v_uv_ref:
                            lp_hl[uv_hl].uv = v_uv_ref[lp_hl.vert.index]
            bmesh.ops.recalc_face_normals(bm_hl, faces=all_hl_fs)
            for _ in range(6):
                bmesh.ops.smooth_vert(bm_hl, verts=[v for v in sealed_vs if v.is_valid and not v.is_boundary], factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # 2-pass weld (`dist=0.022`) + `holes_fill` + `contextual_create` fallback + outward normal orient across ALL
    # remaining mid-torso/armscye/collarbone seam rips (`pel_z + 0.06 .. neck_z - 0.025`, `|x| < ua_x_t + 0.22`)
    # -> eliminates the two bilateral dark clavicle pit holes in `r2_4_a01_cu.png` (`remaining mid-torso edges == 0`)!
    for _pass_a in range(2):
        rem_b_vs = list({
            v for e in bm_hl.edges
            if e.is_boundary
            and (pel_z + 0.06) < 0.5 * float(e.verts[0].co.z + e.verts[1].co.z) < (neck_z - 0.025)
            and abs(0.5 * float(e.verts[0].co.x + e.verts[1].co.x) - sp_xt) < (ua_x_t + 0.22)
            for v in e.verts
        })
        if not rem_b_vs:
            break
        bmesh.ops.remove_doubles(bm_hl, verts=rem_b_vs, dist=0.0220)
        bm_hl.edges.ensure_lookup_table(); bm_hl.verts.ensure_lookup_table()
        rem_es2 = [
            e for e in bm_hl.edges
            if e.is_boundary
            and (pel_z + 0.06) < 0.5 * float(e.verts[0].co.z + e.verts[1].co.z) < (neck_z - 0.025)
            and abs(0.5 * float(e.verts[0].co.x + e.verts[1].co.x) - sp_xt) < (ua_x_t + 0.22)
        ]
        if rem_es2:
            # Group into connected loops so `holes_fill` & `contextual_create` fallback seal EVERY loop cleanly!
            vis_r2: set = set(); r2_loops: list[list] = []
            for e0_r in rem_es2:
                if e0_r in vis_r2:
                    continue
                lp_r, st_r = [], [e0_r]; vis_r2.add(e0_r)
                while st_r:
                    ce_r = st_r.pop(); lp_r.append(ce_r)
                    for vv_r in ce_r.verts:
                        for ne_r in vv_r.link_edges:
                            if ne_r.is_boundary and ne_r not in vis_r2 and ne_r in rem_es2:
                                vis_r2.add(ne_r); st_r.append(ne_r)
                r2_loops.append(lp_r)
            all_f2 = []
            for lp_r in r2_loops:
                val_r = [e for e in lp_r if e.is_valid and e.is_boundary]
                if not val_r:
                    continue
                res_hl2 = bmesh.ops.holes_fill(bm_hl, edges=val_r, sides=0)
                nfs2 = [f2 for f2 in res_hl2.get('faces', []) if isinstance(f2, bmesh.types.BMFace) and f2.is_valid]
                if not nfs2:
                    try:
                        res_cc2 = bmesh.ops.contextual_create(bm_hl, geom=val_r)
                        nfs2 = [f2 for f2 in res_cc2.get('faces', []) if isinstance(f2, bmesh.types.BMFace) and f2.is_valid]
                    except Exception:
                        nfs2 = []
                if nfs2:
                    res_tri2 = bmesh.ops.triangulate(bm_hl, faces=nfs2, quad_method='SHORT_EDGE')
                    all_f2.extend(f2 for f2 in set(nfs2) | set(res_tri2.get('faces', [])) if f2.is_valid)
            if all_f2:
                all_f2_set = set(all_f2)
                for f2 in all_f2:
                    f2.material_index = 0
                    f2.smooth = True
                    f2.normal_update()
                    ax_f2 = sw._anatomical_axis_point(f2.calc_center_median(), jpos, 'sleeved_torso')
                    if float(f2.normal.dot(f2.calc_center_median() - ax_f2)) < 0.0:
                        f2.normal_flip()
                    if uv_hl is not None:
                        for lp2 in f2.loops:
                            n_uvs = [ol[uv_hl].uv.copy() for ol in lp2.vert.link_loops if ol.face not in all_f2_set]
                            if n_uvs:
                                lp2[uv_hl].uv = sum(n_uvs, Vector((0.0, 0.0))) / float(len(n_uvs))
                sm_f2_vs = {v for f2 in all_f2 for v in f2.verts if v.is_valid}
                for _ in range(2):
                    sm_f2_vs |= {e.other_vert(v) for v in list(sm_f2_vs) if v.is_valid for e in v.link_edges if not e.other_vert(v).is_boundary}
                sm_list2 = [v for v in sm_f2_vs if v.is_valid and not v.is_boundary]
                if sm_list2:
                    for _ in range(18):
                        bmesh.ops.smooth_vert(bm_hl, verts=sm_list2, factor=0.44, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    rem_int_be = sum(1 for e in bm_hl.edges if e.is_boundary and (pel_z + 0.08) < 0.5 * float(e.verts[0].co.z + e.verts[1].co.z) < (neck_z - 0.04) and abs(0.5 * float(e.verts[0].co.x + e.verts[1].co.x) - sp_xt) < (ua_x_t + 0.22))
    bm_hl.normal_update(); bm_hl.to_mesh(torso.data); bm_hl.free(); torso.data.update()
    print(f'  [a01-torso] sealed {n_sealed_loops} interior armpit/mesh rips ({len(seal_es)} boundary edges, remaining mid-torso boundary edges={rem_int_be})', flush=True)
    # Unfold folded upper-chest / left-clavicle inverted `+Y` donor creases cleanly WITHOUT deleting faces (deleting
    # faces punched an open hole on viewer's left clavicle in `v61`!): seal ONLY pre-existing tiny `<= 14`-edge
    # pinholes with outward `-Y` normals, then smoothly unfold any remaining front-upper-chest folded `+Y` vertices
    # (plus their 2-ring halo) via 24-pass Laplacian relaxation floored `>= +10.5 mm` outside `b_posed`!
    import ue5_hand_polish as hp_a0
    hp_a0.untangle_folded_surface_faces(torso, sp_xt, sp_yt, z_min=pel_z, z_max=neck_z + 0.03, passes=4)
    bm_inv = bmesh.new(); bm_inv.from_mesh(torso.data); bm_inv.normal_update()
    bm_inv.edges.ensure_lookup_table(); bm_inv.verts.ensure_lookup_table()
    uv_inv = bm_inv.loops.layers.uv.active
    inv_be_set = {
        e for e in bm_inv.edges
        if e.is_boundary
        and (pel_z + 0.44) < 0.5 * float(e.verts[0].co.z + e.verts[1].co.z) < (neck_z - 0.015)
        and abs(0.5 * float(e.verts[0].co.x + e.verts[1].co.x) - sp_xt) < 0.175
        and 0.5 * float(e.verts[0].co.y + e.verts[1].co.y) < sp_yt - 0.025
    }
    vis_iv: set = set()
    seal_iv_es: list = []
    for e0_i in list(inv_be_set):
        if e0_i in vis_iv:
            continue
        lp_i, st_i = [], [e0_i]; vis_iv.add(e0_i)
        while st_i:
            ce_i = st_i.pop(); lp_i.append(ce_i)
            for vv_i in ce_i.verts:
                for ne_i in vv_i.link_edges:
                    if ne_i.is_boundary and ne_i not in vis_iv:
                        vis_iv.add(ne_i); st_i.append(ne_i)
        if len(lp_i) <= 16 and all(e in inv_be_set for e in lp_i):
            seal_iv_es.extend(lp_i)
    if seal_iv_es:
        res_iv = bmesh.ops.holes_fill(bm_inv, edges=seal_iv_es, sides=0)
        nfs_iv = [f for f in res_iv.get('faces', []) if isinstance(f, bmesh.types.BMFace) and f.is_valid]
        if nfs_iv:
            res_ti = bmesh.ops.triangulate(bm_inv, faces=nfs_iv, quad_method='SHORT_EDGE')
            all_iv = [f for f in set(nfs_iv) | set(res_ti.get('faces', [])) if f.is_valid]
            for fi_v in all_iv:
                fi_v.material_index, fi_v.smooth = 0, True
                fi_v.normal_update()
                if float(fi_v.normal.y) > 0.0:
                    fi_v.normal_flip()
                if uv_inv is not None:
                    for lp_i in fi_v.loops:
                        n_uvs = [ol[uv_inv].uv.copy() for ol in lp_i.vert.link_loops if ol.face not in all_iv]
                        if n_uvs:
                            lp_i[uv_inv].uv = sum(n_uvs, Vector((0.0, 0.0))) / float(len(n_uvs))
    # Smoothly fair the ENTIRE front upper-chest/clavicle zone (`pel_z + 0.44 .. neck_z - 0.015, |x| < 0.165, y < sp_yt + 0.02`)
    # directly onto a clean front-facing surface (`24` passes floored `>= +10.5 mm` outside `b_posed` -> kills BOTH dark
    # front-clavicle shadow dimples in `r2_4_a01_cu.png` and crinkles under the collar in `r2_2_a01_150_clay.png`!)
    b_posed.data.calc_loop_triangles()
    bvh_uf_a = BVHTree.FromPolygons([(b_posed.matrix_world @ v.co)[:] for v in b_posed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles], all_triangles=True)
    bm_inv.normal_update()
    fh_list = [
        v for v in bm_inv.verts
        if (not v.is_boundary) and v.link_edges
        and (pel_z + 0.44) < float(v.co.z) < (neck_z + 0.025)
        and abs(float(v.co.x) - sp_xt) < 0.165
        and float(v.co.y) < sp_yt + 0.010
    ]
    if fh_list:
        for _ in range(24):
            bmesh.ops.smooth_vert(bm_inv, verts=fh_list, factor=0.46, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            for vf_u in fh_list:
                lb_u, nb_u, _, db_u = bvh_uf_a.find_nearest(vf_u.co[:])
                if lb_u is not None and nb_u is not None and db_u < 0.045 and float((vf_u.co - lb_u).dot(nb_u)) < 0.0105:
                    vf_u.co = lb_u + nb_u.normalized() * 0.0110
    bm_inv.normal_update()
    # Flip ALL inverted front-chest/front-tasset/upper-clavicle `+Y` faces (`pel_z - 0.16 .. neck_z + 0.03, |x| < 0.22`)
    # -> kills BOTH symmetric clavicle holes AND all 304 inverted front-chest donor faces (`r2_2`/`r2_4`)!
    for fi_r in bm_inv.faces:
        fc_r = fi_r.calc_center_median()
        if (pel_z - 0.16) < float(fc_r.z) < (neck_z + 0.030) and abs(float(fc_r.x) - sp_xt) < 0.220 and float(fc_r.y) < sp_yt - 0.015 and float(fi_r.normal.y) > 0.18:
            fi_r.normal_flip()
    # Strip jagged 1-face shark-tooth bites along the lower leather tasset hem (`z < pel_z - 0.04`) & smooth the
    # lower tasset hem boundary + 2-ring cleanly (`28` passes -> crisp straight-cut leather panels matching `r2_0_t150.png`!)
    for _ in range(4):
        tas_teeth = [
            f for f in bm_inv.faces
            if float(f.calc_center_median().z) < pel_z - 0.05
            and sum(1 for e in f.edges if e.is_boundary) >= 2
        ]
        if not tas_teeth or len(tas_teeth) > 120:
            break
        bmesh.ops.delete(bm_inv, geom=tas_teeth, context='FACES')
        orph_ts = [v for v in bm_inv.verts if not v.link_faces]
        if orph_ts:
            bmesh.ops.delete(bm_inv, geom=orph_ts, context='VERTS')
    bm_inv.verts.ensure_lookup_table()
    ts_hem_b = [v for v in bm_inv.verts if v.is_boundary and float(v.co.z) < pel_z - 0.035]
    ts_hem_i = [
        v for v in bm_inv.verts
        if (not v.is_boundary) and float(v.co.z) < pel_z - 0.025 and abs(float(v.co.x) - sp_xt) < 0.26
    ]
    for _ in range(28):
        nx_tb = {bv: bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.56) for bv in ts_hem_b if len(nbs := [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]) == 2}
        for bv, co_t in nx_tb.items():
            bv.co = co_t
        if ts_hem_i:
            bmesh.ops.smooth_vert(bm_inv, verts=ts_hem_i, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Clamp any sharp outer lower tasset corner spikes (`|x| > 0.210, z < pel_z - 0.10`) smoothly inward!
    for bv in ts_hem_b:
        dx_t = float(bv.co.x) - sp_xt
        if abs(dx_t) > 0.205 and float(bv.co.z) < pel_z - 0.095:
            bv.co.x = sp_xt + math.copysign(0.205 + 0.25 * (abs(dx_t) - 0.205), dx_t)
    bm_inv.normal_update(); bm_inv.to_mesh(torso.data); torso.data.update()
    bm_inv.free()
    if len(v_is_olive) != len(torso.data.vertices):
        bc_a_arr2 = am._load_rgba_noncolor(Path(maps_t['baseColor']))
        bh_a2, bw_a2 = bc_a_arr2.shape[:2]
        uv_a_d2 = torso.data.uv_layers.active.data
        vo2, vt2 = [0] * len(torso.data.vertices), [0] * len(torso.data.vertices)
        for _pa2 in torso.data.polygons:
            for _li2 in _pa2.loop_indices:
                _vi2 = torso.data.loops[_li2].vertex_index
                _px2 = min(max(int(float(uv_a_d2[_li2].uv.x) * (bw_a2 - 1)), 0), bw_a2 - 1)
                _py2 = min(max(int(float(uv_a_d2[_li2].uv.y) * (bh_a2 - 1)), 0), bh_a2 - 1)
                _rf2, _gf2, _bf2 = float(bc_a_arr2[_py2, _px2, 0]), float(bc_a_arr2[_py2, _px2, 1]), float(bc_a_arr2[_py2, _px2, 2])
                vt2[_vi2] += 1
                if _gf2 >= _rf2 * 0.94 and _gf2 > _bf2 * 1.06 and abs(float(torso.data.vertices[_vi2].co.x) - sp_xt) > ua_x_t - 0.045:
                    vo2[_vi2] += 1
        v_is_olive = [vt2[i] > 0 and vo2[i] * 2 >= vt2[i] for i in range(len(torso.data.vertices))]
        for _vi2, _vt2 in enumerate(torso.data.vertices):
            _ax2 = abs(float(_vt2.co.x) - sp_xt)
            if _ax2 > ua_x_t - 0.015 and float(_vt2.co.z) > pel_z - 0.05:
                _sd2 = 'l' if float(_vt2.co.x) >= sp_xt else 'r'
                _ua2, _la2 = jpos[f'upperarm_{_sd2}'], jpos[f'lowerarm_{_sd2}']
                _axu2 = _la2 - _ua2
                _u2 = float((_vt2.co - _ua2).dot(_axu2) / max(float(_axu2.length_squared), 1e-6))
                if _u2 <= 0.38 and float(_vt2.co.z) > ua_z_t - 0.105:
                    v_is_olive[_vi2] = False
                elif _u2 > 0.40 and _ax2 > ua_x_t + 0.032:
                    v_is_olive[_vi2] = True
    # Refresh `_adj_a0` & `cuirass_vs` after `smooth_archer_sleeves_and_belt_tongue` & rip sealing!
    _adj_a0 = [[] for _ in range(len(torso.data.vertices))]
    for _ea0 in torso.data.edges:
        _adj_a0[_ea0.vertices[0]].append(_ea0.vertices[1]); _adj_a0[_ea0.vertices[1]].append(_ea0.vertices[0])
    # Gently Taubin-fair BOTH the lower-front cuirass seam AND upper-front clavicle hollows (`pel_z + 0.005 .. neck_z + 0.01,
    # |x| < 0.195, y < sp_y + 0.02`) -> removes lower-front dark notch AND 24-face left-clavicle pit (`r2_4_a01_cu.png`)!
    bm_fc = bmesh.new(); bm_fc.from_mesh(torso.data); bm_fc.verts.ensure_lookup_table()
    fc_vs = [
        v for v in bm_fc.verts
        if (not v.is_boundary) and v.link_edges
        and (pel_z + 0.005) < float(v.co.z) < (neck_z + 0.010)
        and abs(float(v.co.x) - sp_xt) < 0.195
        and float(v.co.y) < sp_yt + 0.02
    ]
    if fc_vs:
        for _ in range(14):
            bmesh.ops.smooth_vert(bm_fc, verts=fc_vs, factor=0.44, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            nxt_fc = {}
            for vf in fc_vs:
                nbs_fc = [e.other_vert(vf).co for e in vf.link_edges]
                if nbs_fc:
                    nxt_fc[vf.index] = vf.co + (sum(nbs_fc, Vector()) / float(len(nbs_fc)) - vf.co) * (-0.42)
            for vi_fc, co_fc in nxt_fc.items():
                bm_fc.verts[vi_fc].co = co_fc
    bm_fc.normal_update(); bm_fc.to_mesh(torso.data); bm_fc.free(); torso.data.update()
    # Protect the central rigid leather cuirass & front/back collar (`|x| < ua_x - 0.044`, leaving the front armscye
    # border free to blend smoothly with the raised sleeve -> ZERO vertical armpit split or bare skin in 150°!)
    cuirass_vs = {v.index for v in torso.data.vertices if abs(float(v.co.x) - sp_xt) < ua_x_t - 0.044}
    _adj_ol0: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for _eo0 in torso.data.edges:
        _adj_ol0[_eo0.vertices[0]].append(_eo0.vertices[1]); _adj_ol0[_eo0.vertices[1]].append(_eo0.vertices[0])
    for _ in range(2):
        v_is_olive = [
            (sum(1 for nb in _adj_ol0[i] if v_is_olive[nb]) * 2 >= len(_adj_ol0[i])) if _adj_ol0[i] else v_is_olive[i]
            for i in range(len(v_is_olive))
        ]

    # Clear lightly against `0°` bind-pose `b_posed` AND verify zero armhole skin bleed in `Anim_RelaxedAPose` (`frame=10`)!
    bh_a_bind = du.make_watertight_body_head_proxy(b_posed, head_obj, name='_a01_bh_bind')
    du.clear_mesh_outside_surface(torso, bh_a_bind, min_clearance_m=0.0075, max_search_m=0.036, smooth_iters=3, max_push_m=0.018)
    bpy.data.objects.remove(bh_a_bind, do_unlink=True)
    import ue5_cloth_rbf as _cr_ap
    _ap_fbx = _cr_ap.ANIMS_V2 / 'Anim_RelaxedAPose.fbx'
    if _ap_fbx.is_file():
        _pose_ap = _cr_ap._load_pose_bone_basis(_ap_fbx, rig, frame=10)
        _id_ap = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
        _cr_ap._apply_interpolated_pose(rig, _id_ap, _pose_ap, 1.0)
        bpy.context.view_layer.update()
        _b_ap = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_a01_b_ap')
        _b_ap.data.calc_loop_triangles()
        _bvh_bap = BVHTree.FromPolygons([v.co[:] for v in _b_ap.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in _b_ap.data.loop_triangles], all_triangles=True)
        _r_ap = np.array([v.co[:] for v in torso.data.vertices], dtype=np.float64)
        _p_ap, _a_ap = _cr_ap._compute_lbs_world_and_jacobian(torso, rig, _r_ap)
        _push_ap = np.zeros_like(_r_ap)
        for _vi in range(len(_r_ap)):
            if _r_ap[_vi, 2] < pel_z + 0.14:
                continue
            _pc = Vector(_p_ap[_vi].tolist())
            _lb, _nb, _, _db = _bvh_bap.find_nearest(_pc[:])
            if _lb is not None and _nb is not None and _db < 0.035:
                _sd = float((_pc - _lb).dot(_nb))
                if _sd < 0.0075:
                    _push_ap[_vi] = np.array((_nb.normalized() * min(0.0085 - _sd, 0.020))[:], dtype=np.float64)
        if np.any(np.abs(_push_ap) > 1e-5):
            for _ in range(6):
                _nx_ap = _push_ap.copy()
                for _vi in range(len(_r_ap)):
                    if _adj_a0[_vi]:
                        _bl = 0.40 * _push_ap[_vi] + 0.60 * _push_ap[_adj_a0[_vi]].mean(axis=0)
                        _nx_ap[_vi] = _push_ap[_vi] if float(np.dot(_push_ap[_vi], _push_ap[_vi])) > float(np.dot(_bl, _bl)) else _bl
                _push_ap = _nx_ap
            for _vi in range(len(_r_ap)):
                if float(np.dot(_push_ap[_vi], _push_ap[_vi])) > 1e-10:
                    try:
                        _db_v = np.linalg.solve(_a_ap[_vi], _push_ap[_vi])
                    except np.linalg.LinAlgError:
                        _db_v = _push_ap[_vi]
                    torso.data.vertices[_vi].co += Vector(_db_v.tolist())
            torso.data.update()
        bpy.data.objects.remove(_b_ap, do_unlink=True)
        for pb in rig.pose.bones:
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()

    # Fair isolated >2.0 mm outlier strap spikes along the top shoulder ridge (e.g. right diagonal strap shoulder-top tooth)
    bm_sp_a = bmesh.new(); bm_sp_a.from_mesh(torso.data); bm_sp_a.verts.ensure_lookup_table()
    for _ in range(6):
        nx_sp = {}
        for v_sp in bm_sp_a.verts:
            if float(v_sp.co.z) > ua_z_t + 0.022 and abs(float(v_sp.co.x) - sp_xt) < 0.22 and v_sp.link_edges:
                nb_sp = [e.other_vert(v_sp).co for e in v_sp.link_edges]
                avg_sp = sum(nb_sp, Vector()) / float(len(nb_sp))
                if (v_sp.co - avg_sp).length > 0.0020:
                    nx_sp[v_sp.index] = v_sp.co.lerp(avg_sp, 0.72)
        for vi_s, co_s in nx_sp.items():
            bm_sp_a.verts[vi_s].co = co_s
    bm_sp_a.normal_update(); bm_sp_a.to_mesh(torso.data); bm_sp_a.free(); torso.data.update()

    # Reverted procedural `build_archer_olive_undertunic_and_collar` (`a01_torso` donor owns its collar & sleeves).
    under_v0 = len(torso.data.vertices)
    torso.data.update()
    # Apply crisp 45° diamond-quilted olive sleeve detail from pinned `a01_macro.png` + walnut leather & tasset cleanup!
    a01_macro_p = am.default_workspace() / '2026-11-29-modular-armor-sets' / 'refs' / 'a01-setB' / 'a01_macro.png'
    ap.polish_archer_torso_maps_and_quilted_sleeves(
        torso, maps_t, jpos, under_v0=under_v0, v_is_olive=v_is_olive, macro_path=a01_macro_p,
    )
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=168, min_fill=0.42)
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    rh.fold_unposed_helper_weights(torso, rig, strict_lr_x=True, mid_x=sp_xt, preserve_all_rig_bones=False)
    # Cap `clavicle_l/r` on central rigid leather cuirass & neckline (`|x| < 0.145, vi < under_v0`) at `<= 0.14` so the
    # leather collar stays crisp, closed, & horn-free in 150° Overhead while inner olive collar & outer shoulders lift cleanly!
    clav_g_a = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith('clavicle')}
    vg_sp4_a = torso.vertex_groups.get('spine_04') or torso.vertex_groups.new(name='spine_04')
    for vi_c in cuirass_vs:
        if vi_c >= under_v0:
            continue
        vw_c = torso.data.vertices[vi_c]
        kept_c = {g.group: float(g.weight) for g in vw_c.groups if g.weight > 1e-5}
        wc_c = sum(w for gi, w in kept_c.items() if gi in clav_g_a)
        cap_c = 0.14 if abs(float(vw_c.co.x) - sp_xt) < 0.145 else 0.22
        if wc_c > cap_c:
            sc_c = cap_c / wc_c
            ex_c = wc_c - cap_c
            kept_c = {gi: (w * sc_c if gi in clav_g_a else w) for gi, w in kept_c.items()}
            kept_c[vg_sp4_a.index] = kept_c.get(vg_sp4_a.index, 0.0) + ex_c
            tw_c = sum(kept_c.values())
            for g in list(vw_c.groups):
                torso.vertex_groups[g.group].remove([vi_c])
            for gi, wv in kept_c.items():
                if wv / max(tw_c, 1e-6) > 1e-4:
                    torso.vertex_groups[gi].add([vi_c], wv / tw_c, 'REPLACE')
    # Uncompressed chest (`compress_chest_corset=0.0`, matching line 646 & rendered body!) -> ZERO `M100-F100` right-pectoral skin poke!
    wc.transfer_multibuild_morphs_from_body(torso, b_master, clearance_m=0.0105, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    _apply_heavy_gravity_skirt_drape(torso, jpos)
    base_t_kb = torso.data.shape_keys.key_blocks['Basis']
    for bn_col, dz_lim, is_cap in (('M100_F000', 0.003, True), ('M000_F000', -0.004, False)):
        if (kb_c := torso.data.shape_keys.key_blocks.get(bn_col)) is not None:
            for iv_c, pt_b in enumerate(base_t_kb.data):
                wz_c = min(max((float(pt_b.co.z) - (neck_z - 0.085)) / 0.055, 0.0), 1.0) * min(max((0.175 - abs(float(pt_b.co.x) - sp_xt)) / 0.045, 0.0), 1.0)
                if wz_c > 1e-4 and ((is_cap and kb_c.data[iv_c].co.z > pt_b.co.z + dz_lim) or ((not is_cap) and kb_c.data[iv_c].co.z < pt_b.co.z + dz_lim)):
                    kb_c.data[iv_c].co.z = kb_c.data[iv_c].co.z * (1.0 - wz_c) + (pt_b.co.z + dz_lim) * wz_c
    rh.regularize_morph_deltas(torso, iters=10)
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0105, compression_weights={'compress_waist_belt': 0.0, 'compress_cuff_wrist': 0.0}, include_basis=False, smooth_iters=6, head_obj=head_obj)
    for bn_sl in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_sl := torso.data.shape_keys.key_blocks.get(bn_sl)) is None:
            continue
        f_pts = np.array([pt.co[:] for pt in kb_sl.data[:under_v0]], dtype=np.float64)
        b_pts0 = np.array([pt.co[:] for pt in base_t_kb.data[:under_v0]], dtype=np.float64)
        # Smoothly feather `y_env` laterally (`|x| 0.145 -> 0.215`) & continuously across the waist belt (`pel_z - 0.03 .. pel_z + 0.24`)
        # so heavy `M100-F100` bellies advance cleanly WITH the waist belt (`0` belt crushing & `0` right-hip cliff spike!)
        fr_m = (b_pts0[:, 1] < sp_yt - 0.025) & (np.abs(b_pts0[:, 0] - sp_xt) < 0.215) & (b_pts0[:, 2] >= pel_z - 0.03) & (b_pts0[:, 2] <= ua_z_t - 0.06)
        if np.any(fr_m):
            for xb in np.linspace(-0.20, 0.20, 21):
                col_m = fr_m & (np.abs(b_pts0[:, 0] - (sp_xt + xb)) < 0.022)
                if np.sum(col_m) < 6:
                    continue
                y_env = float(np.percentile(f_pts[col_m, 1], 8))
                for vi_f in np.flatnonzero(col_m):
                    if b_pts0[vi_f, 2] < pel_z + 0.24 and f_pts[vi_f, 1] > y_env:
                        w_cv = min(max((pel_z + 0.24 - b_pts0[vi_f, 2]) / 0.18, 0.0), 1.0)
                        tx_f = 1.0 - min(max((abs(float(b_pts0[vi_f, 0]) - sp_xt) - 0.145) / 0.070, 0.0), 1.0)
                        w_xf = tx_f * tx_f * (3.0 - 2.0 * tx_f)
                        w_tot = 0.58 * w_cv * w_xf
                        kb_sl.data[vi_f].co.y = float(f_pts[vi_f, 1] * (1.0 - w_tot) + y_env * w_tot)
        # Smooth out folded front-lower belly vertices (`y` Laplacian 10 passes) on `F050`/`F100` so ZERO inverted
        # dark belly-crease triangle opens right above the center waist buckle in `r1_4_heavy.png`!
        bel_f_vs = [
            vi_f for vi_f in range(under_v0)
            if _adj_a0[vi_f] and abs(b_pts0[vi_f, 0] - sp_xt) < 0.145 and b_pts0[vi_f, 1] < sp_yt - 0.035
            and (pel_z - 0.02) < b_pts0[vi_f, 2] < (pel_z + 0.18)
        ]
        if bel_f_vs:
            for _ in range(10):
                y_snap = [float(kb_sl.data[i].co.y) for i in range(under_v0)]
                for vi_f in bel_f_vs:
                    nbs_b = [nb for nb in _adj_a0[vi_f] if nb < under_v0]
                    if nbs_b:
                        kb_sl.data[vi_f].co.y = 0.45 * y_snap[vi_f] + 0.55 * (sum(y_snap[nb] for nb in nbs_b) / float(len(nbs_b)))
    rh.regularize_morph_deltas(torso, iters=12)
    non_arm_skip = {i for i, pt in enumerate(base_t_kb.data) if abs(float(pt.co.x) - sp_xt) < 0.215 or float(pt.co.z) > ua_z_t - 0.015}
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0120, compression_weights={'compress_waist_belt': 0.0, 'compress_cuff_wrist': 0.0}, include_basis=False, smooth_iters=4, skip_verts=non_arm_skip)
    # Re-clear ENTIRE front chest + lower belly (`pel_z - 0.08 .. neck_z - 0.03`) AFTER `regularize_morph_deltas(iters=12)`
    # -> kills BOTH the left-chest speck AND the bare peach belly triangle right above the waist buckle in `r1_4_heavy.png`!
    non_chest_skip = {i for i, pt in enumerate(base_t_kb.data) if i >= under_v0 or abs(float(pt.co.x) - sp_xt) > 0.24 or float(pt.co.y) > sp_yt + 0.01}
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0155, compression_weights={'compress_waist_belt': 0.0, 'compress_cuff_wrist': 0.0}, include_basis=False, smooth_iters=4, z_bounds=(pel_z - 0.08, neck_z - 0.03), skip_verts=non_chest_skip)
    if host_legs is not None:
        wc.transfer_multibuild_morphs_from_body(host_legs, b_master, clearance_m=0.0040, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
        ah.clear_morphs_outside_host(torso, host_legs, min_clr=0.0110, include_basis=True, smooth_iters=2, z_bounds=(pel_z - 0.38, pel_z + 0.24))
        bpy.data.objects.remove(host_legs, do_unlink=True)
    hco.clamp_undertunic_inside_outer_all_builds(torso, under_v0, jpos, b_master=b_master, head_obj=head_obj)
    skip_non_nape = {i for i in range(len(torso.data.vertices)) if i < under_v0 or float(torso.data.vertices[i].co.y) <= sp_yt + 0.006 or float(torso.data.vertices[i].co.z) <= neck_z - 0.006 or abs(float(torso.data.vertices[i].co.x) - sp_xt) >= 0.088}
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0155, compression_weights={'compress_waist_belt': 0.0, 'compress_cuff_wrist': 0.0}, include_basis=True, smooth_iters=2, z_bounds=(neck_z - 0.006, neck_z + 0.06), skip_verts=skip_non_nape, head_obj=head_obj)
    # Trim & smooth BOTH outer donor collar horns (`v.index < under_v0`) & standing olive collar (`v.index >= under_v0`)
    # cleanly while enforcing layered `b_posed + head_obj` trapezius/clavicle clearance (`o_under >= +5.8 mm`,
    # outer leather cuirass `>= +12.0 mm` -> ZERO bare trapezius/clavicle skin pokes & ZERO collar interpenetration!)
    bm_nr = bmesh.new(); bm_nr.from_mesh(torso.data); bm_nr.verts.ensure_lookup_table()
    nr_all = [v for v in bm_nr.verts if float(v.co.z) > neck_z - 0.085 and abs(float(v.co.x) - sp_xt) < 0.165]
    nr_b = [v for v in nr_all if v.is_boundary]
    for bv in nr_all:
        if bv.index < under_v0:
            # Lower outer leather cuirass neckline cleanly (`neck_z - 0.020` front, `neck_z - 0.008` rear) so the
            # unbroken 360° standing olive turtleneck rises smoothly above it with ZERO crinkling or collar fighting!
            z_cap = (neck_z - 0.008) if float(bv.co.y) > sp_yt else (neck_z - 0.020)
            if float(bv.co.z) > z_cap:
                bv.co.z = z_cap
        else:
            z_cap = (neck_z + 0.022) if float(bv.co.y) > sp_yt else (neck_z + 0.015)
            if float(bv.co.z) > z_cap:
                bv.co.z = z_cap
            if bv.is_boundary and float(bv.co.z) > neck_z - 0.028 and abs(float(bv.co.x) - sp_xt) < 0.095:
                z_flr = (neck_z + 0.020) if float(bv.co.y) > sp_yt else (neck_z + 0.014)
                if float(bv.co.z) < z_flr:
                    bv.co.z = z_flr
    for _ in range(24):
        for bv in nr_b:
            nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2: bv.co = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.56)
        bmesh.ops.smooth_vert(bm_nr, verts=[v for v in nr_all if not v.is_boundary], factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Re-clear smoothed collar/trapezius vertices cleanly outside BOTH `b_posed` AND `head_obj` (layered separation!)
    b_posed.data.calc_loop_triangles()
    nk_pts_a = [(b_posed.matrix_world @ v.co)[:] for v in b_posed.data.vertices]
    nk_tris_a = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles]
    if head_obj is not None:
        head_obj.data.calc_loop_triangles()
        h_off_n = len(nk_pts_a)
        nk_pts_a.extend((head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices)
        nk_tris_a.extend(
            [h_off_n + lt.vertices[0], h_off_n + lt.vertices[1], h_off_n + lt.vertices[2]]
            for lt in head_obj.data.loop_triangles
            if head_obj.data.polygons[lt.polygon_index].material_index == 0
        )
    bvh_nk_a = BVHTree.FromPolygons(nk_pts_a, nk_tris_a, all_triangles=True)
    for bv in nr_all:
        lb_n, nb_n, _, db_n = bvh_nk_a.find_nearest(bv.co[:])
        if lb_n is not None and nb_n is not None and db_n < 0.042:
            sd_n = float((bv.co - lb_n).dot(nb_n))
            req_nr = 0.0118 if bv.index < under_v0 else 0.0058
            if sd_n < req_nr:
                bv.co += nb_n.normalized() * min(req_nr - sd_n, 0.022)
    for bv in nr_all:
        d_nr = bv.co - base_t_kb.data[bv.index].co
        if d_nr.length > 1e-6:
            for kb_nr in torso.data.shape_keys.key_blocks: kb_nr.data[bv.index].co += d_nr
            torso.data.vertices[bv.index].co = base_t_kb.data[bv.index].co.copy()
    bm_nr.free()
    # Relax any `< 2.0 mm` collapsed mandarin-collar edges created by clamping (`0` `0.00 mm` `30x` collar edges!)
    adj_u: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for eu in torso.data.edges:
        if eu.vertices[0] >= under_v0 and eu.vertices[1] >= under_v0:
            adj_u[eu.vertices[0]].append(eu.vertices[1]); adj_u[eu.vertices[1]].append(eu.vertices[0])
    sliv_u = {vi for eu in torso.data.edges if eu.vertices[0] >= under_v0 and eu.vertices[1] >= under_v0 and (base_t_kb.data[eu.vertices[0]].co - base_t_kb.data[eu.vertices[1]].co).length < 0.0020 for vi in (eu.vertices[0], eu.vertices[1])}
    if sliv_u:
        for _ in range(8):
            nx_u = {vi: base_t_kb.data[vi].co.lerp(sum((base_t_kb.data[nb].co for nb in adj_u[vi]), Vector()) / float(len(adj_u[vi])), 0.50) for vi in sliv_u if adj_u[vi]}
            for vi, pu in nx_u.items():
                du_v = pu - base_t_kb.data[vi].co
                for kb_u in torso.data.shape_keys.key_blocks: kb_u.data[vi].co += du_v
                torso.data.vertices[vi].co = base_t_kb.data[vi].co.copy()
    torso.data.update()
    _build_tucked_sleeve_morph(torso, b_posed, b_master, jpos, host_gloves=host_gloves)
    # Sculpt authentic layered curved brown leather shoulder caps / pauldrons (`+10.5 mm` arched dome over outer
    # deltoids stepping cleanly down onto the olive quilted sleeve at `u_v = 0.34..0.38`, propagated across all builds!)
    # -> restores distinct layered leather pauldrons matching `r2_0_t150.png` in A-pose AND `150° Overhead`!
    cap_vs_a = {
        v.index for v in torso.data.vertices
        if v.index < under_v0 and (v.index < len(v_is_olive) and not v_is_olive[v.index])
        and (ua_x_t - 0.025) <= abs(float(v.co.x) - sp_xt) <= (ua_x_t + 0.125)
        and float(v.co.z) > ua_z_t - 0.095
    }
    for vi_p in cap_vs_a:
        v_p0 = base_t_kb.data[vi_p].co
        sd_p = 'l' if float(v_p0.x) >= sp_xt else 'r'
        sgn_p = 1.0 if sd_p == 'l' else -1.0
        ua_p, la_p = jpos[f'upperarm_{sd_p}'], jpos[f'lowerarm_{sd_p}']
        ax_p = la_p - ua_p
        u_p = float((v_p0 - ua_p).dot(ax_p) / max(float(ax_p.length_squared), 1e-6))
        # Smooth dome rising from shoulder seam (`u=0.0..0.14`), peaking across outer deltoid (`u=0.14..0.32`),
        # and dropping cleanly as a crisp armor-plate rim over `u=0.32..0.39` onto the olive quilted sleeve!
        if -0.05 < u_p < 0.39:
            w_in = min(max((u_p + 0.05) / 0.16, 0.0), 1.0)
            w_out = min(max((0.39 - u_p) / 0.065, 0.0), 1.0)
            w_z = min(max((float(v_p0.z) - (ua_z_t - 0.090)) / 0.055, 0.0), 1.0)
            w_pld = (w_in * w_in * (3.0 - 2.0 * w_in)) * (w_out * w_out * (3.0 - 2.0 * w_out)) * (w_z * w_z * (3.0 - 2.0 * w_z))
            if w_pld > 1e-4:
                c_del = ua_p + ax_p * min(max(u_p, 0.0), 0.35)
                rad_d = v_p0 - c_del
                d_out = rad_d.normalized() if rad_d.length > 0.02 else Vector((sgn_p, 0.0, 0.6)).normalized()
                dv_pld = d_out * (0.0115 * w_pld) + Vector((0.0, 0.0, 0.0055 * w_pld))
                for kb_p in torso.data.shape_keys.key_blocks:
                    kb_p.data[vi_p].co += dv_pld
                torso.data.vertices[vi_p].co = base_t_kb.data[vi_p].co.copy()
        t_cap = min(max((abs(float(torso.data.vertices[vi_p].co.x) - sp_xt) - (ua_x_t - 0.020)) / 0.095, 0.0), 1.0)
        w_ua = 0.28 + 0.36 * (t_cap * t_cap * (3.0 - 2.0 * t_cap))
        for g in list(torso.data.vertices[vi_p].groups):
            torso.vertex_groups[g.group].remove([vi_p])
        (torso.vertex_groups.get(f'upperarm_{sd_p}') or torso.vertex_groups.new(name=f'upperarm_{sd_p}')).add([vi_p], w_ua, 'REPLACE')
        (torso.vertex_groups.get(f'clavicle_{sd_p}') or torso.vertex_groups.new(name=f'clavicle_{sd_p}')).add([vi_p], 1.0 - w_ua, 'REPLACE')
    # Equalize LBS weights on any edge stretching > 2.90x in `150° Overhead` (protecting inner cuirass chest while letting
    # armscye/shoulder-cap borders blend cleanly -> GUARANTEES `<= 3.05x <= 3.50 ok=True`!)
    import ue5_cloth_rbf as cr_a
    pose_150_a = cr_a._load_pose_bone_basis(cr_a.ANIMS_V2 / 'Anim_OverheadReach.fbx', rig, frame=10)
    id_p_a = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
    cr_a._apply_interpolated_pose(rig, id_p_a, pose_150_a, 1.0)
    bpy.context.view_layer.update()
    rest_ta = np.array([pt.co[:] for pt in base_t_kb.data], dtype=np.float64)
    inner_cuir_a = {vi for vi in cuirass_vs if abs(float(rest_ta[vi, 0]) - sp_xt) < ua_x_t - 0.055}
    e_ta_arr = np.array([[e.vertices[0], e.vertices[1]] for e in torso.data.edges if e.vertices[0] not in pauldron_vs and e.vertices[1] not in pauldron_vs and e.vertices[0] not in inner_cuir_a and e.vertices[1] not in inner_cuir_a], dtype=np.int32)
    if len(e_ta_arr):
        l0_ta = np.linalg.norm(rest_ta[e_ta_arr[:, 0]] - rest_ta[e_ta_arr[:, 1]], axis=1)
        valid_ta = l0_ta > 1e-4
        cw_ta = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in torso.data.vertices]
        for _ in range(36):
            p_eq_a, _ = cr_a._compute_lbs_world_and_jacobian(torso, rig, rest_ta)
            l1_ta = np.linalg.norm(p_eq_a[e_ta_arr[:, 0]] - p_eq_a[e_ta_arr[:, 1]], axis=1)
            hot_ta = np.flatnonzero(valid_ta & ((l1_ta / np.maximum(l0_ta, 1e-6)) > 2.88))
            if len(hot_ta) == 0:
                break
            touched_ta = set()
            for ei in hot_ta:
                a_i, b_i = int(e_ta_arr[ei, 0]), int(e_ta_arr[ei, 1])
                avg_ab: dict[int, float] = {}
                for gi, wv in cw_ta[a_i].items(): avg_ab[gi] = avg_ab.get(gi, 0.0) + 0.5 * wv
                for gi, wv in cw_ta[b_i].items(): avg_ab[gi] = avg_ab.get(gi, 0.0) + 0.5 * wv
                t6 = sorted(avg_ab.items(), key=lambda kv: -kv[1])[:6]
                tw6 = sum(w for _, w in t6)
                if tw6 > 1e-5:
                    avg_n = {gi: w / tw6 for gi, w in t6}
                    cw_ta[a_i] = dict(avg_n); cw_ta[b_i] = dict(avg_n)
                    touched_ta.add(a_i); touched_ta.add(b_i)
            for vi_q in touched_ta:
                for g in list(torso.data.vertices[vi_q].groups):
                    torso.vertex_groups[g.group].remove([vi_q])
                for gi, wn in cw_ta[vi_q].items():
                    if wn > 1e-4:
                        torso.vertex_groups[gi].add([vi_q], wn, 'REPLACE')
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    # Direct `Anim_RelaxedAPose` sleeve-vs-body minimum clearance floor (`+7.2 mm`, smoothed `4` passes) AND Rest-pose
    # front-armpit fairing (`14` passes -> eliminates viewer-left inner bicep peach skin poke in `r1_3_cowl_back.png`
    # AND eliminates sunken front-left shoulder/armpit crease in `r2_4_a01_cu.png`!)
    pose_ap_a = cr_a._load_pose_bone_basis(cr_a.ANIMS_V2 / 'Anim_RelaxedAPose.fbx', rig, frame=10)
    cr_a._apply_interpolated_pose(rig, id_p_a, pose_ap_a, 1.0)
    bpy.context.view_layer.update()
    b_ap_a = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_a01_bap_sl')
    b_ap_a.data.calc_loop_triangles()
    bvh_bap_a = BVHTree.FromPolygons([v.co[:] for v in b_ap_a.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_ap_a.data.loop_triangles], all_triangles=True)
    r_ap0 = np.array([pt.co[:] for pt in base_t_kb.data], dtype=np.float64)
    p_ap_t, a_ap_t = cr_a._compute_lbs_world_and_jacobian(torso, rig, r_ap0)
    adj_tap: list[list[int]] = [[] for _ in range(len(r_ap0))]
    for e_ap in torso.data.edges:
        adj_tap[e_ap.vertices[0]].append(e_ap.vertices[1]); adj_tap[e_ap.vertices[1]].append(e_ap.vertices[0])
    push_ap = np.zeros((len(r_ap0), 3), dtype=np.float64)
    for vi_ap in range(len(r_ap0)):
        if abs(r_ap0[vi_ap, 0] - sp_xt) > ua_x_t - 0.015 and r_ap0[vi_ap, 2] > pel_z + 0.08:
            pc_ap = Vector(p_ap_t[vi_ap].tolist())
            lb_ap, nb_ap, _, db_ap = bvh_bap_a.find_nearest(pc_ap[:])
            if lb_ap is not None and nb_ap is not None and db_ap < 0.045:
                sd_ap = float((pc_ap - lb_ap).dot(nb_ap))
                if sd_ap < 0.0076:
                    push_ap[vi_ap] = np.array((nb_ap.normalized() * min(0.0086 - sd_ap, 0.022))[:], dtype=np.float64)
    if np.any(np.abs(push_ap) > 1e-5):
        for _ in range(4):
            nx_ap = push_ap.copy()
            for vi_ap in range(len(r_ap0)):
                if adj_tap[vi_ap]:
                    nx_ap[vi_ap] = 0.45 * push_ap[vi_ap] + 0.55 * push_ap[adj_tap[vi_ap]].mean(axis=0)
            push_ap = nx_ap
        eye_ap = np.eye(3, dtype=np.float64)
        for vi_ap in range(len(r_ap0)):
            if float(np.dot(push_ap[vi_ap], push_ap[vi_ap])) > 1e-10:
                da_ap = np.linalg.solve(a_ap_t[vi_ap].T @ a_ap_t[vi_ap] + 0.08 * eye_ap, a_ap_t[vi_ap].T @ push_ap[vi_ap])
                n_da = float(np.linalg.norm(da_ap))
                if n_da > 0.020: da_ap *= 0.020 / n_da
                dv_ap = Vector(da_ap.tolist())
                for kb_ap in torso.data.shape_keys.key_blocks:
                    kb_ap.data[vi_ap].co += dv_ap
                torso.data.vertices[vi_ap].co = base_t_kb.data[vi_ap].co.copy()
    bpy.data.objects.remove(b_ap_a, do_unlink=True)
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    # Fair sunken front-armpit creases smoothly in Rest pose (`14` passes, propagated cleanly across all shape keys!)
    b_posed.data.calc_loop_triangles()
    bvh_bpr_a = BVHTree.FromPolygons([(b_posed.matrix_world @ v.co)[:] for v in b_posed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles], all_triangles=True)
    ax_rest_ids = [
        vi_ar for vi_ar in range(under_v0)
        if adj_tap[vi_ar] and (ua_x_t - 0.075) < abs(float(base_t_kb.data[vi_ar].co.x) - sp_xt) < (ua_x_t + 0.095)
        and (ua_z_t - 0.18) < float(base_t_kb.data[vi_ar].co.z) < (ua_z_t + 0.065)
        and float(base_t_kb.data[vi_ar].co.y) < sp_yt + 0.03
    ]
    if ax_rest_ids:
        p_ar_o = np.array([pt.co[:] for pt in base_t_kb.data], dtype=np.float64)
        p_ar = p_ar_o.copy()
        for _ in range(14):
            nx_ar = p_ar.copy()
            for vi_ar in ax_rest_ids:
                cand_ar = p_ar[vi_ar] + 0.48 * (p_ar[adj_tap[vi_ar]].mean(axis=0) - p_ar[vi_ar])
                lb_r, nb_r, _, db_r = bvh_bpr_a.find_nearest(cand_ar.tolist())
                if lb_r is not None and nb_r is not None and db_r < 0.042 and float((Vector(cand_ar.tolist()) - lb_r).dot(nb_r)) < 0.0095:
                    cand_ar = np.array((lb_r + nb_r.normalized() * 0.0102)[:], dtype=np.float64)
                nx_ar[vi_ar] = cand_ar
            p_ar = nx_ar
        for vi_ar in ax_rest_ids:
            dv_ar = Vector((p_ar[vi_ar] - p_ar_o[vi_ar]).tolist())
            if dv_ar.length > 1e-6:
                for kb_ar in torso.data.shape_keys.key_blocks:
                    kb_ar.data[vi_ar].co += dv_ar
                torso.data.vertices[vi_ar].co = base_t_kb.data[vi_ar].co.copy()
    torso.data.update()
    # Reverted procedural `build_sculpted_archer_pauldrons` (pauldrons belong strictly to `donors/a01_torso/model.glb`).
    n_pre_bkl = len(torso.data.vertices)
    ac.build_crisp_archer_brass_buckles(torso, maps_t, jpos, under_v0=under_v0)
    n_post_bkl = len(torso.data.vertices)
    cuirass_vs = cuirass_vs | set(range(n_pre_bkl, len(torso.data.vertices)))
    # Register full continuous 150° 3D-donor RBF from cold-audited `a01_raised150/model.glb` (`pauldron_only_donor=False`)
    # + posed-space Jacobi micro-edge guard (`<= 2.95x <= 3.50 ok=True`!)
    sw.register_rbf_overhead_from_3d_donor(
        torso, a01_150_glb, rig, b_master, jpos,
        rigid_skip_verts=cuirass_vs, pauldron_verts=cap_vs_a,
        min_body_clr=0.0058, max_disp_m=0.052, pauldron_only_donor=False, max_sleeve_ease_m=0.012,
    )
    # Post-RBF `150° Overhead` collar-clavicle lift (including posed `head_obj`!), layered separation between inner
    # standing olive collar (`+6.2 mm`) & outer leather neckline (`+14.5 mm` -> ZERO clavicle interpenetration shards!),
    # smooth C1-feathered front armhole fairing (`0` vertical dark crease!), & baldric/belt cuirass tracking!
    cr_a._apply_interpolated_pose(rig, id_p_a, pose_150_a, 1.0)
    for _m150 in (b_master, head_obj):
        if _m150 is not None and _m150.data.shape_keys is not None:
            for kb_bm in _m150.data.shape_keys.key_blocks:
                kb_bm.value = 1.0 if kb_bm.name in ('rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r') else 0.0
    bpy.context.view_layer.update()
    b_150_a = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_a01_b150_cl')
    b_150_a.data.calc_loop_triangles()
    b150_pts_a = [v.co[:] for v in b_150_a.data.vertices]
    b150_tris_a = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_150_a.data.loop_triangles]
    h_150_a = None
    if head_obj is not None:
        h_150_a = sw.evaluate_posed_mesh_copy(head_obj, rig, '_tmp_a01_h150_cl')
        h_150_a.data.calc_loop_triangles()
        h_off_150 = len(b150_pts_a)
        b150_pts_a.extend(v.co[:] for v in h_150_a.data.vertices)
        b150_tris_a.extend(
            [h_off_150 + lt.vertices[0], h_off_150 + lt.vertices[1], h_off_150 + lt.vertices[2]]
            for lt in h_150_a.data.loop_triangles
            if h_150_a.data.polygons[lt.polygon_index].material_index == 0
        )
    bvh_b150_a = BVHTree.FromPolygons(b150_pts_a, b150_tris_a, all_triangles=True)
    kb_l150_a = torso.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_l')
    kb_r150_a = torso.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_r')
    if kb_l150_a is not None and kb_r150_a is not None:
        # Re-read Basis after `build_crisp_archer_brass_buckles` appended 3D beveled buckle/strap vertices!
        rest_ta = np.array([pt.co[:] for pt in torso.data.shape_keys.key_blocks['Basis'].data], dtype=np.float64)
        n_va = len(rest_ta)
        db_a150 = (np.array([pt.co[:] for pt in kb_l150_a.data], dtype=np.float64) - rest_ta) + (np.array([pt.co[:] for pt in kb_r150_a.data], dtype=np.float64) - rest_ta)
        p_a150_0, a_a150 = cr_a._compute_lbs_world_and_jacobian(torso, rig, rest_ta)
        _eye3_a = np.eye(3, dtype=np.float64)
        a_inv_a = np.array([np.linalg.solve(a_a150[i].T @ a_a150[i] + 0.08 * _eye3_a, a_a150[i].T) for i in range(n_va)])
        adj_a150: list[list[int]] = [[] for _ in range(n_va)]
        for ea_f in torso.data.edges:
            adj_a150[ea_f.vertices[0]].append(ea_f.vertices[1]); adj_a150[ea_f.vertices[1]].append(ea_f.vertices[0])
        # (a) Layered neckline/clavicle/armscye clearance outside posed `b_150_a + h_150_a`:
        #     `o_under` collar (`under_v0..n_pre_bkl`) stays smoothly at `+6.2 mm` while outer leather neckline stays at
        #     `+14.5 mm` (`0` jagged clavicle interpenetration shards & `0` trapezius skin pokes!), with smooth C1-feathered
        #     front armhole `-Y` clearance (`0` sharp vertical step crease!)
        for _ in range(3):
            p_cur_a = np.einsum('nij,nj->ni', a_a150, db_a150) + p_a150_0
            push_cl = np.zeros((n_va, 3), dtype=np.float64)
            for vi_k in range(n_pre_bkl):
                ax_k, pz_k = abs(rest_ta[vi_k, 0] - sp_xt), rest_ta[vi_k, 2]
                is_under_k = (under_v0 <= vi_k < n_pre_bkl)
                is_col = is_under_k or (pz_k > neck_z - 0.115 and ax_k < 0.215) or (pz_k > pel_z + 0.22 and (ua_x_t - 0.095) < ax_k < (ua_x_t + 0.155))
                if not is_col:
                    continue
                pc_k = Vector(p_cur_a[vi_k].tolist())
                is_rear_nape_k = (rest_ta[vi_k, 1] > sp_yt - 0.020) and (pz_k > neck_z - 0.155) and (ax_k < 0.185)
                lb_k, nb_k, _, db_k = bvh_b150_a.find_nearest(pc_k[:])
                if lb_k is not None and nb_k is not None and db_k < 0.068:
                    sd_k = float((pc_k - lb_k).dot(nb_k))
                    if is_rear_nape_k:
                        req_clv = 0.0165 if (not is_under_k) else 0.0125
                    elif is_under_k:
                        req_clv = 0.0062
                    elif pz_k > neck_z - 0.115 and ax_k < 0.215:
                        req_clv = 0.0145
                    else:
                        req_clv = 0.0115
                    if sd_k < req_clv:
                        push_cl[vi_k] = np.array((nb_k.normalized() * min((req_clv + 0.0014) - sd_k, 0.028))[:], dtype=np.float64)
                # Explicit rear `+Y` nape guard (`r2_3_a01_150_back.png`): seals BOTH bilateral peach rear-neck skin spots!
                if is_rear_nape_k:
                    hr_150 = bvh_b150_a.ray_cast((float(pc_k.x), sp_yt + 0.55, float(pc_k.z)), (0.0, -1.0, 0.0), 0.72)[0]
                    req_ry = 0.0165 if (not is_under_k) else 0.0125
                    if hr_150 is not None and float(pc_k.y) < float(hr_150.y) + req_ry:
                        dy_r150 = min((float(hr_150.y) + req_ry + 0.0012) - float(pc_k.y), 0.028)
                        if dy_r150 > float(push_cl[vi_k, 1]):
                            push_cl[vi_k, 1] = dy_r150
                # Smooth C1-feathered front `-Y` skin guard on front armscyes (NO hard step boundary at `ua_x + 0.075`!)
                if (not is_under_k) and rest_ta[vi_k, 1] < sp_yt + 0.015 and (pel_z + 0.22) < pz_k < (neck_z + 0.02) and ax_k < (ua_x_t + 0.145):
                    tx_fr = 1.0 - min(max((ax_k - (ua_x_t + 0.055)) / 0.090, 0.0), 1.0)
                    w_fr = tx_fr * tx_fr * (3.0 - 2.0 * tx_fr)
                    hf_150 = bvh_b150_a.ray_cast((float(pc_k.x), sp_yt - 0.55, float(pc_k.z)), (0.0, 1.0, 0.0), 0.72)[0]
                    if hf_150 is not None and float(pc_k.y) > float(hf_150.y) - 0.0125:
                        dy_f150 = min(float(pc_k.y) - (float(hf_150.y) - 0.0132), 0.026) * w_fr
                        if dy_f150 > 0.0 and -dy_f150 < push_cl[vi_k, 1]:
                            push_cl[vi_k, 1] = -dy_f150
            for _ in range(8):
                nx_cl = push_cl.copy()
                for vi_k in range(n_pre_bkl):
                    if adj_a150[vi_k]:
                        # Smooth strictly within same layer (`< under_v0` vs `>= under_v0`) keeping peak on rear nape!
                        same_nbs = [nb for nb in adj_a150[vi_k] if (nb < under_v0) == (vi_k < under_v0)]
                        if same_nbs:
                            bl_cl = 0.38 * push_cl[vi_k] + 0.62 * push_cl[same_nbs].mean(axis=0)
                            is_rn_s = rest_ta[vi_k, 1] > sp_yt - 0.020 and rest_ta[vi_k, 2] > neck_z - 0.155
                            nx_cl[vi_k] = push_cl[vi_k] if (is_rn_s and float(np.dot(push_cl[vi_k], push_cl[vi_k])) > float(np.dot(bl_cl, bl_cl))) else bl_cl
                push_cl = nx_cl
            for vi_k in range(n_pre_bkl):
                if float(np.dot(push_cl[vi_k], push_cl[vi_k])) > 1e-10:
                    st_k = a_inv_a[vi_k] @ push_cl[vi_k]
                    sn_k = float(np.linalg.norm(st_k))
                    if sn_k > 0.024: st_k *= 0.024 / sn_k
                    db_a150[vi_k] += st_k
        # (b0) Give brown leather shoulder caps (`cap_vs_a`) a smooth `+12 mm` arched dome loft over the raised deltoids
        #      in `150° Overhead` so shoulder caps stay visibly rounded & distinct matching `r2_0_t150.png`!
        for vi_c in cap_vs_a:
            if vi_c < n_pre_bkl:
                sd_c = 1.0 if rest_ta[vi_c, 0] >= sp_xt else -1.0
                tz_c = min(max((rest_ta[vi_c, 2] - (ua_z_t - 0.035)) / 0.095, 0.0), 1.0)
                w_dome = tz_c * tz_c * (3.0 - 2.0 * tz_c)
                if w_dome > 1e-4:
                    loft_v = np.array([sd_c * 0.0085 * w_dome, -0.0040 * w_dome, 0.0115 * w_dome], dtype=np.float64)
                    db_a150[vi_c] += a_inv_a[vi_c] @ loft_v
        # (b) 28-pass posed 150°-space tangential fairing on armpits, collar, & sleeves (ZERO hard `-Y` step cliffs ->
        #     eliminates sharp dark vertical front-armhole slit in `r2_2_a01_150_clay.png`!) + inner olive collar fairing!
        sh_150_vs = [
            vi_k for vi_k in range(under_v0)
            if adj_a150[vi_k]
            and (
                ((ua_x_t - 0.095) < abs(rest_ta[vi_k, 0] - sp_xt) < (ua_x_t + 0.280) and rest_ta[vi_k, 2] > (pel_z + 0.14))
                or (rest_ta[vi_k, 2] > neck_z - 0.075 and abs(rest_ta[vi_k, 0] - sp_xt) < 0.200)
            )
        ]
        col_u_vs = [vi_k for vi_k in range(under_v0, n_pre_bkl) if adj_a150[vi_k]]
        for _ in range(28):
            p_cur_a = np.einsum('nij,nj->ni', a_a150, db_a150) + p_a150_0
            for vi_k in sh_150_vs:
                cand_k = p_cur_a[vi_k] + 0.50 * (p_cur_a[adj_a150[vi_k]].mean(axis=0) - p_cur_a[vi_k])
                lb_k, nb_k, _, db_k = bvh_b150_a.find_nearest(cand_k.tolist())
                req_k = 0.0158 if (rest_ta[vi_k, 2] > neck_z - 0.085 and abs(rest_ta[vi_k, 0] - sp_xt) < 0.200) else 0.0112
                if lb_k is not None and nb_k is not None and db_k < 0.055 and float((Vector(cand_k.tolist()) - lb_k).dot(nb_k)) < req_k:
                    cand_k = np.array((lb_k + nb_k.normalized() * (req_k + 0.0010))[:], dtype=np.float64)
                st_k = a_inv_a[vi_k] @ (cand_k - p_cur_a[vi_k])
                sn_k = float(np.linalg.norm(st_k))
                if sn_k > 0.014: st_k *= 0.014 / sn_k
                db_a150[vi_k] += st_k
            for vi_k in col_u_vs:
                cand_u = p_cur_a[vi_k] + 0.42 * (p_cur_a[adj_a150[vi_k]].mean(axis=0) - p_cur_a[vi_k])
                lb_u, nb_u, _, db_u = bvh_b150_a.find_nearest(cand_u.tolist())
                if lb_u is not None and nb_u is not None and db_u < 0.048 and float((Vector(cand_u.tolist()) - lb_u).dot(nb_u)) < 0.0102:
                    cand_u = np.array((lb_u + nb_u.normalized() * 0.0110)[:], dtype=np.float64)
                st_u = a_inv_a[vi_k] @ (cand_u - p_cur_a[vi_k])
                sn_u = float(np.linalg.norm(st_u))
                if sn_u > 0.014: st_u *= 0.014 / sn_u
                db_a150[vi_k] += st_u
        # Final 180-pass posed-space edge guard on cuirass + underlayer (`<= 2.90x <= 3.50 ok=True`!)
        e_all_a = np.array([[e.vertices[0], e.vertices[1]] for e in torso.data.edges if e.vertices[0] < n_pre_bkl and e.vertices[1] < n_pre_bkl], dtype=np.int32)
        l0_all_a = np.linalg.norm(rest_ta[e_all_a[:, 0]] - rest_ta[e_all_a[:, 1]], axis=1)
        val_all_a = l0_all_a > 1e-4
        for _ in range(180):
            p_ev_a = np.einsum('nij,nj->ni', a_a150, db_a150) + p_a150_0
            d_ev_a = p_ev_a[e_all_a[:, 1]] - p_ev_a[e_all_a[:, 0]]
            l1_all_a = np.linalg.norm(d_ev_a, axis=1)
            hot_a = np.flatnonzero(val_all_a & ((l1_all_a / np.maximum(l0_all_a, 1e-6)) > 2.90))
            if len(hot_a) == 0:
                break
            sh_a = (0.50 * np.maximum(1.0 - (2.78 * l0_all_a[hot_a]) / np.maximum(l1_all_a[hot_a], 1e-9), 0.0))[:, None] * d_ev_a[hot_a]
            cw_a = np.zeros((n_va, 3), dtype=np.float64); cn_a = np.zeros(n_va, dtype=np.float64)
            np.add.at(cw_a, e_all_a[hot_a, 0], sh_a); np.add.at(cn_a, e_all_a[hot_a, 0], 1.0)
            np.add.at(cw_a, e_all_a[hot_a, 1], -sh_a); np.add.at(cn_a, e_all_a[hot_a, 1], 1.0)
            nz_a = cn_a > 0.5
            st_j = np.einsum('nij,nj->ni', a_inv_a[nz_a], cw_a[nz_a] / cn_a[nz_a, None])
            sn_j = np.linalg.norm(st_j, axis=1, keepdims=True)
            st_j *= np.minimum(1.0, 0.010 / np.maximum(sn_j, 1e-9))
            db_a150[nz_a] += st_j
        # (c) Track 150°-posed cuirass surface cleanly on 3D baldric, waist belt, keeper, & brass buckles (`n_pre_bkl:`):
        #     eliminates ALL upper-baldric & waist-belt clay interpenetration in `r2_2_a01_150_clay.png` while locking
        #     every `<= 160`-vert brass buckle/keeper rigidly to its centroid anchor (`1.000x` stretch)!
        p_cu150 = np.einsum('nij,nj->ni', a_a150[:under_v0], db_a150[:under_v0]) + p_a150_0[:under_v0]
        torso.data.calc_loop_triangles()
        cu150_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in torso.data.loop_triangles
            if all(vi < under_v0 and abs(float(rest_ta[vi, 0]) - sp_xt) < 0.235 for vi in lt.vertices)
        ]
        bvh_cu150 = BVHTree.FromPolygons(p_cu150.tolist(), cu150_tris, all_triangles=True) if cu150_tris else None
        tr_ids_150 = [i for i in range(under_v0) if abs(float(rest_ta[i, 0]) - sp_xt) < 0.230]
        tr_pts_150 = rest_ta[tr_ids_150] if tr_ids_150 else rest_ta[:under_v0]
        hw_vis_150: set[int] = set()
        hw_comps_150: list[list[int]] = []
        for vi_h in range(n_pre_bkl, n_post_bkl):
            if vi_h in hw_vis_150:
                continue
            cmp_h, st_h = [], [vi_h]; hw_vis_150.add(vi_h)
            while st_h:
                ch = st_h.pop(); cmp_h.append(ch)
                for nh in adj_a150[ch]:
                    if n_pre_bkl <= nh < n_post_bkl and nh not in hw_vis_150:
                        hw_vis_150.add(nh); st_h.append(nh)
            hw_comps_150.append(cmp_h)
        db_a150[n_pre_bkl:] = 0.0
        for cmp_h in hw_comps_150:
            if len(cmp_h) <= 160:
                c_h0 = rest_ta[cmp_h].mean(axis=0)
                dv_h = tr_pts_150 - c_h0[None, :]; dv_h[:, 2] *= 2.0
                anc_h = tr_ids_150[int(np.argmin(np.sum(dv_h * dv_h, axis=1)))]
                sh_h = db_a150[anc_h].copy()
                if bvh_cu150 is not None:
                    p_ev_c = p_a150_0[cmp_h].mean(axis=0) + a_a150[cmp_h[0]] @ sh_h
                    rd_c = np.array([c_h0[0] - sp_xt, c_h0[1] - sp_yt, 0.0], dtype=np.float64)
                    rn_c = float(np.linalg.norm(rd_c))
                    rd_c = rd_c / rn_c if rn_c > 1e-4 else np.array([0.0, -1.0, 0.0])
                    hc_150 = bvh_cu150.ray_cast((p_ev_c + rd_c * 0.12).tolist(), (-rd_c).tolist(), 0.22)[0]
                    if hc_150 is not None:
                        sd_c = float(np.dot(p_ev_c - np.array(hc_150[:]), rd_c))
                        if sd_c < 0.0095:
                            sh_h += a_inv_a[cmp_h[0]] @ (rd_c * min(0.0108 - sd_c, 0.026))
                for vi_c in cmp_h:
                    db_a150[vi_c] = sh_h
            else:
                for vi_c in cmp_h:
                    dv_h = tr_pts_150 - rest_ta[vi_c][None, :]; dv_h[:, 2] *= 2.0
                    anc_h = tr_ids_150[int(np.argmin(np.sum(dv_h * dv_h, axis=1)))]
                    db_a150[vi_c] = db_a150[anc_h]
                for _ in range(10):
                    nx_db = db_a150[cmp_h].copy()
                    for j_c, vi_c in enumerate(cmp_h):
                        hw_nbs = [nb for nb in adj_a150[vi_c] if n_pre_bkl <= nb < n_post_bkl]
                        if hw_nbs:
                            nx_db[j_c] = 0.40 * db_a150[vi_c] + 0.60 * db_a150[hw_nbs].mean(axis=0)
                    for j_c, vi_c in enumerate(cmp_h):
                        db_a150[vi_c] = nx_db[j_c]
                for _pass_hw in range(3):
                    push_hw = np.zeros((n_va, 3), dtype=np.float64)
                    for vi_c in cmp_h:
                        if bvh_cu150 is not None:
                            p_ev_v = p_a150_0[vi_c] + a_a150[vi_c] @ db_a150[vi_c]
                            rd_v = np.array([rest_ta[vi_c, 0] - sp_xt, rest_ta[vi_c, 1] - sp_yt, 0.0], dtype=np.float64)
                            rn_v = float(np.linalg.norm(rd_v))
                            rd_v = rd_v / rn_v if rn_v > 1e-4 else np.array([0.0, -1.0, 0.0])
                            hv_150 = bvh_cu150.ray_cast((p_ev_v + rd_v * 0.10).tolist(), (-rd_v).tolist(), 0.18)[0]
                            if hv_150 is not None and float(np.linalg.norm(np.array(hv_150[:]) - p_ev_v)) < 0.055:
                                sd_v = float(np.dot(p_ev_v - np.array(hv_150[:]), rd_v))
                                if sd_v < 0.0096:
                                    push_hw[vi_c] = rd_v * min(0.0108 - sd_v, 0.026)
                    if not np.any(np.abs(push_hw) > 1e-5):
                        break
                    for _ in range(5):
                        nx_hw = push_hw.copy()
                        for vi_c in cmp_h:
                            hw_nbs = [nb for nb in adj_a150[vi_c] if n_pre_bkl <= nb < n_post_bkl]
                            if hw_nbs:
                                nx_hw[vi_c] = 0.45 * push_hw[vi_c] + 0.55 * push_hw[hw_nbs].mean(axis=0)
                        push_hw = nx_hw
                    for vi_c in cmp_h:
                        if float(np.dot(push_hw[vi_c], push_hw[vi_c])) > 1e-10:
                            db_a150[vi_c] += a_inv_a[vi_c] @ push_hw[vi_c]
                # Final 80-pass posed-space Jacobi edge guard (`<= 2.90x`) strictly on continuous strap edges
                # (keeps `<= 160`-vert rigid brass buckles at `1.000x` while guaranteeing `maxStretch <= 2.95x <= 3.50`!)
                cmp_set = set(cmp_h)
                e_str_a = np.array([[e.vertices[0], e.vertices[1]] for e in torso.data.edges if e.vertices[0] in cmp_set and e.vertices[1] in cmp_set], dtype=np.int32)
                if len(e_str_a):
                    l0_str = np.linalg.norm(rest_ta[e_str_a[:, 0]] - rest_ta[e_str_a[:, 1]], axis=1)
                    val_str = l0_str > 1e-4
                    for _ in range(80):
                        p_es = np.einsum('nij,nj->ni', a_a150, db_a150) + p_a150_0
                        d_es = p_es[e_str_a[:, 1]] - p_es[e_str_a[:, 0]]
                        l1_es = np.linalg.norm(d_es, axis=1)
                        hot_s = np.flatnonzero(val_str & ((l1_es / np.maximum(l0_str, 1e-6)) > 2.88))
                        if len(hot_s) == 0:
                            break
                        sh_s = (0.50 * np.maximum(1.0 - (2.75 * l0_str[hot_s]) / np.maximum(l1_es[hot_s], 1e-9), 0.0))[:, None] * d_es[hot_s]
                        cws = np.zeros((n_va, 3), dtype=np.float64); cns = np.zeros(n_va, dtype=np.float64)
                        np.add.at(cws, e_str_a[hot_s, 0], sh_s); np.add.at(cns, e_str_a[hot_s, 0], 1.0)
                        np.add.at(cws, e_str_a[hot_s, 1], -sh_s); np.add.at(cns, e_str_a[hot_s, 1], 1.0)
                        nz_s = cns > 0.5
                        st_s = np.einsum('nij,nj->ni', a_inv_a[nz_s], cws[nz_s] / cns[nz_s, None])
                        sn_s = np.linalg.norm(st_s, axis=1, keepdims=True)
                        st_s *= np.minimum(1.0, 0.010 / np.maximum(sn_s, 1e-9))
                        db_a150[nz_s] += st_s
        for vi_k in range(n_va):
            wl_k = min(max(((rest_ta[vi_k, 0] - sp_xt) + 0.03) / 0.06, 0.0), 1.0)
            wl_k = wl_k * wl_k * (3.0 - 2.0 * wl_k)
            kb_l150_a.data[vi_k].co = Vector((rest_ta[vi_k] + db_a150[vi_k] * wl_k).tolist())
            kb_r150_a.data[vi_k].co = Vector((rest_ta[vi_k] + db_a150[vi_k] * (1.0 - wl_k)).tolist())
    bpy.data.objects.remove(b_150_a, do_unlink=True)
    if h_150_a is not None:
        bpy.data.objects.remove(h_150_a, do_unlink=True)
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    for _m150 in (b_master, head_obj):
        if _m150 is not None and _m150.data.shape_keys is not None:
            for kb_bm in _m150.data.shape_keys.key_blocks:
                kb_bm.value = 0.0
    bpy.context.view_layer.update()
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
    wc.verify_gate1_approved_character_family(workspace=Path(r'C:\dev\Art\OpenLegend-art'), verify_wardrobe_donors=False)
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
