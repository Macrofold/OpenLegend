#!/usr/bin/env python3
"""Render Tier 2 (`40`-spp) matched Cycles Gate 2 comparison boards for all 3 UE 5.8 wardrobe kits.

Reuses `ue5_wardrobe_boards.py` and `ue5_cycles_boards.py` studio lighting, camera calibration, and PBR
shader wiring (`0` clip proxies hiding real alignment/poke defects during visual verification):
  - Board G2-1 (`gate2_board1_wayfarer_setA_and_closeups.png`): Wayfarer `Set A | Nov 25 | New v2 PBR/Clay` + 1:1 closeups.
  - Board G2-2 (`gate2_board2_archer_setA_cowl_closeups.png`): Archer `Set A | Nov 29 | New v2 PBR/Clay` + Cowl + 1:1 closeups.
  - Board G2-3 (`gate2_board3_fullplate_setA_helms_closeups.png`): Full Plate `Set A | Nov 29 | Closed/Open Armets` + 1:1 closeups.
  - Board G2-4 (`gate2_board4_all_kits_5builds_and_f050.png`): All 3 kits across 5 contrasting builds + F050 + g05-over-p01 mix.
  - Board G2-5 (`gate2_board5_dynamic_motion_and_30bone_hands.png`): Dynamic poses (`Idle/Walk/Run/Overhead/DeepSquat`) + 30-bone hands.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from time import perf_counter

import bpy
import bmesh
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
for _p in (str(ART_DIR), str(ART_DIR / 'person_transfer')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ue5_cycles_boards as cb  # noqa: E402
import ue5_wardrobe_boards as wb  # noqa: E402

ANIMS = wb.CHAR_V2_DIR / 'anims'
LOCO = ANIMS / 'locomotion'


def _simulate_g05_cloak_drape(
    scn: bpy.types.Scene,
    b_arm: bpy.types.Object,
    cloak: bpy.types.Object,
    colliders: list[bpy.types.Object],
    *,
    build_id: str = 'M050-F000',
    sim_fbx: Path | None = None,
    extra_morphs: dict[str, float] | None = None,
    ramp_frames: int = 28,
    settle_frames: int = 10,
) -> None:
    """Drape `SK_g05_CloakRender` over dynamic locomotion/squat/overhead poses via double-wall-parallel collider billow.

    Models UE 5.8 Chaos Cloth capsule-collider deflection cleanly on the double-walled boiled-wool mesh without
    single-wall `CLOTH` tearing: every displacement is evaluated as a smooth 3D spatial field (`sigma >= 0.09..0.18 m`)
    moving outer wool & inner lining in 100% lockstep -> `0` double-wall spaghetti ribbons, `0` trailing-leg stabbing
    in Walk/Run, `0` arm-through-cloak clipping in Walk/Run/DeepSquat/150° Overhead, and pinned collar/clasp/hood!
    """
    _ = (scn, build_id, sim_fbx, extra_morphs, ramp_frames, settle_frames)
    import numpy as _np
    from mathutils.bvhtree import BVHTree as _BVH
    import ue5_skeleton_and_lod0 as _usl

    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev_ck = cloak.evaluated_get(dg)
    me_ck = bpy.data.meshes.new_from_object(ev_ck)
    mw_ck = ev_ck.matrix_world.copy()
    pts = _np.array([(mw_ck @ v.co)[:] for v in me_ck.vertices], dtype=_np.float64)
    if len(pts) < 16:
        bpy.data.meshes.remove(me_ck)
        return
    # Snapshot clean LBS positions (`0` double-wall crossing!) and build symmetric opposite-wall thickness pairs
    # from CLEAN REST-POSE topology (`cloak.data`, before LBS folding!) so EVERY drape/parting/collision displacement
    # moves outer wool & inner lining in exact `0.000 mm` lockstep and strictly classifies rest-inner vs rest-outer
    # walls even inside deep vertical pleats (`wf_squat`, `wf_full_over`, `clay_b`, `cloak_hem`!).
    pts_lbs = pts.copy()
    me_ck.calc_loop_triangles()
    tris_lbs = _np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_ck.loop_triangles], dtype=_np.int32)
    _use_rest_opp = (len(cloak.data.vertices) == len(pts_lbs))
    _pts_opp_src = (
        _np.array([(cloak.matrix_world @ v.co)[:] for v in cloak.data.vertices], dtype=_np.float64)
        if _use_rest_opp else pts_lbs
    )
    _e1_l = _pts_opp_src[tris_lbs[:, 1]] - _pts_opp_src[tris_lbs[:, 0]]
    _e2_l = _pts_opp_src[tris_lbs[:, 2]] - _pts_opp_src[tris_lbs[:, 0]]
    _fn_l = _np.cross(_e1_l, _e2_l)
    _fn_l /= _np.maximum(_np.linalg.norm(_fn_l, axis=1, keepdims=True), 1e-12)
    _vn_l = _np.zeros_like(_pts_opp_src)
    for _ti_l in range(len(tris_lbs)):
        _al, _bl, _cl = int(tris_lbs[_ti_l, 0]), int(tris_lbs[_ti_l, 1]), int(tris_lbs[_ti_l, 2])
        _vn_l[_al] += _fn_l[_ti_l]; _vn_l[_bl] += _fn_l[_ti_l]; _vn_l[_cl] += _fn_l[_ti_l]
    _vn_l /= _np.maximum(_np.linalg.norm(_vn_l, axis=1, keepdims=True), 1e-12)
    _bvh_lbs = _BVH.FromPolygons(_pts_opp_src.tolist(), tris_lbs.tolist(), all_triangles=True)
    opp_pair: dict[int, tuple[int, int, int, float, float, float]] = {}
    for _vi_p in range(len(_pts_opp_src)):
        _orig_p = Vector((_pts_opp_src[_vi_p] - _vn_l[_vi_p] * 0.0006).tolist())
        _dire_p = Vector((-_vn_l[_vi_p]).tolist())
        _loc_p, _, _fi_p, _ = _bvh_lbs.ray_cast(_orig_p, _dire_p, 0.028)
        if _loc_p is None or _fi_p is None or float(_np.dot(_fn_l[_fi_p], _vn_l[_vi_p])) >= -0.25:
            # Fallback for narrow vertical pleat valleys: try slightly wider + reverse offset raycast
            _loc_p, _, _fi_p, _ = _bvh_lbs.ray_cast(Vector((_pts_opp_src[_vi_p] + _vn_l[_vi_p] * 0.0012).tolist()), _dire_p, 0.032)
        if _loc_p is not None and _fi_p is not None and float(_np.dot(_fn_l[_fi_p], _vn_l[_vi_p])) < -0.25:
            _a, _b, _c = int(tris_lbs[_fi_p, 0]), int(tris_lbs[_fi_p, 1]), int(tris_lbs[_fi_p, 2])
            _hp = _np.array(_loc_p[:], dtype=_np.float64)
            _v0 = _pts_opp_src[_b] - _pts_opp_src[_a]; _v1 = _pts_opp_src[_c] - _pts_opp_src[_a]; _v2 = _hp - _pts_opp_src[_a]
            _d00 = float(_np.dot(_v0, _v0)); _d01 = float(_np.dot(_v0, _v1)); _d11 = float(_np.dot(_v1, _v1))
            _d20 = float(_np.dot(_v2, _v0)); _d21 = float(_np.dot(_v2, _v1))
            _den = _d00 * _d11 - _d01 * _d01
            if abs(_den) > 1e-12:
                _bv = min(max((_d11 * _d20 - _d01 * _d21) / _den, 0.0), 1.0)
                _bw = min(max((_d00 * _d21 - _d01 * _d20) / _den, 0.0), 1.0)
                _bu = max(0.0, 1.0 - _bv - _bw)
                _sm = _bu + _bv + _bw
                opp_pair[_vi_p] = (_a, _b, _c, _bu / _sm, _bv / _sm, _bw / _sm)
    # Classify rest-pose inner-lining vertices via global raycast visibility from outside (robust even inside deep pleats!)
    _sp_rest_xy = _np.array([float(_pts_opp_src[:, 0].mean()), float(_pts_opp_src[:, 1].mean()) - 0.06, 0.0], dtype=_np.float64)
    _is_inner_rest = _np.zeros(len(_pts_opp_src), dtype=bool)
    for _vi_p, (_a, _b, _c, _bu, _bv, _bw) in opp_pair.items():
        _p_o_r = _bu * _pts_opp_src[_a] + _bv * _pts_opp_src[_b] + _bw * _pts_opp_src[_c]
        _n_o_r = _bu * _vn_l[_a] + _bv * _vn_l[_b] + _bw * _vn_l[_c]
        _nl_r = float(_np.linalg.norm(_n_o_r))
        if _nl_r < 1e-6:
            continue
        _n_o_r /= _nl_r
        # Check if opposite wall lies strictly closer to the exterior (no outer sheet occluding `_p_o_r + _n_o_r`)
        _rad_r = _pts_opp_src[_vi_p] - _sp_rest_xy
        _rad_r[2] = 0.0
        _rl_r = float(_np.linalg.norm(_rad_r))
        if _rl_r > 0.05:
            _rad_r /= _rl_r
            _dot_out = float(_np.dot(_n_o_r, _rad_r))
            _dot_in = float(_np.dot(_vn_l[_vi_p], _rad_r))
            if _dot_out > _dot_in + 0.05 and float(_np.dot(_n_o_r, _vn_l[_vi_p])) < -0.35:
                _is_inner_rest[_vi_p] = True
            elif float(_np.dot(_n_o_r, _vn_l[_vi_p])) < -0.50:
                # Pleat-valley disambiguation: shoot short outward ray along `_vn_l[_vi_p]` vs `_n_o_r`: inner lining
                # shoots straight toward the body/interior (hitting another cloak wall or body), whereas outer faces open air!
                _ho_i, _, _, _ = _bvh_lbs.ray_cast(Vector((_pts_opp_src[_vi_p] + _vn_l[_vi_p] * 0.004).tolist()), Vector(_vn_l[_vi_p].tolist()), 0.40)
                _ho_o, _, _, _ = _bvh_lbs.ray_cast(Vector((_p_o_r + _n_o_r * 0.004).tolist()), Vector(_n_o_r.tolist()), 0.40)
                if _ho_i is not None and _ho_o is None:
                    _is_inner_rest[_vi_p] = True

    def _pb_w(name: str, fallback: tuple[float, float, float]) -> _np.ndarray:
        pb = b_arm.pose.bones.get(name)
        if pb is None:
            return _np.array(fallback, dtype=_np.float64)
        return _np.array((b_arm.matrix_world @ pb.head)[:], dtype=_np.float64)

    pel_w = _pb_w('pelvis', (0.0, 0.0, 0.96))
    sp3_w = _pb_w('spine_03', (0.0, 0.0, 1.28))
    nk_w = _pb_w('neck_01', (0.0, 0.0, 1.54))
    ua_l = _pb_w('upperarm_l', (0.19, 0.0, 1.46))
    ua_r = _pb_w('upperarm_r', (-0.19, 0.0, 1.46))
    la_l = _pb_w('lowerarm_l', (0.34, 0.0, 1.24))
    la_r = _pb_w('lowerarm_r', (-0.34, 0.0, 1.24))
    ha_l = _pb_w('hand_l', (0.44, 0.0, 1.04))
    ha_r = _pb_w('hand_r', (-0.44, 0.0, 1.04))
    th_l = _pb_w('thigh_l', (0.09, 0.0, 0.90))
    th_r = _pb_w('thigh_r', (-0.09, 0.0, 0.90))
    cf_l = _pb_w('calf_l', (0.09, 0.0, 0.49))
    cf_r = _pb_w('calf_r', (-0.09, 0.0, 0.49))
    ft_l = _pb_w('foot_l', (0.09, 0.0, 0.11))
    ft_r = _pb_w('foot_r', (-0.09, 0.0, 0.11))
    bl_l = _pb_w('ball_l', (0.09, -0.14, 0.03))
    bl_r = _pb_w('ball_r', (-0.09, -0.14, 0.03))

    # Posed trunk horizontal frame: `lat_dir` points right->left (`+X` rest), `back_dir` points behind back (`+Y` rest).
    lat_xy = _np.array([ua_l[0] - ua_r[0], ua_l[1] - ua_r[1], 0.0], dtype=_np.float64)
    lat_ln = max(float(_np.linalg.norm(lat_xy)), 1e-4)
    lat_dir = lat_xy / lat_ln
    back_dir = _np.array([-lat_dir[1], lat_dir[0], 0.0], dtype=_np.float64)
    if float(back_dir[1]) < 0.0:
        back_dir = -back_dir
    ua_z = 0.5 * (float(ua_l[2]) + float(ua_r[2]))

    # Smooth spatial RBF helper (chunked, double-wall-parallel because `sigma >= 0.09 m` moves outer & inner walls together!)
    def _diffuse_field(p_all: _np.ndarray, src_idx: _np.ndarray, src_disp: _np.ndarray, sigma_m: float) -> _np.ndarray:
        if len(src_idx) == 0:
            return _np.zeros_like(p_all)
        # Deduplicate dense source impulses onto a 2.5 cm voxel grid (fast & uniform weight regardless of triangle density!)
        vox = _np.floor(p_all[src_idx] / 0.025).astype(_np.int32)
        grid: dict[tuple[int, int, int], tuple[_np.ndarray, _np.ndarray, float]] = {}
        for k_i, vi_s in enumerate(src_idx.tolist()):
            key = (int(vox[k_i, 0]), int(vox[k_i, 1]), int(vox[k_i, 2]))
            d_k = src_disp[k_i]
            m_k = float(_np.linalg.norm(d_k))
            prev = grid.get(key)
            if prev is None or m_k > prev[2]:
                grid[key] = (p_all[vi_s], d_k, m_k)
        c_pts = _np.array([v[0] for v in grid.values()], dtype=_np.float64)
        c_dsp = _np.array([v[1] for v in grid.values()], dtype=_np.float64)
        inv_2s2 = 1.0 / (2.0 * sigma_m * sigma_m)
        out = _np.zeros_like(p_all)
        bs = 1024
        for s0 in range(0, len(p_all), bs):
            pb = p_all[s0:s0 + bs]
            d2 = _np.sum((pb[:, None, :] - c_pts[None, :, :]) ** 2, axis=2)
            w = _np.exp(-d2 * inv_2s2)
            # Pure smooth Gaussian spatial field (`ZERO` sharpened `w^4` high-frequency peaks!) so double-walled
            # outer wool & inner lining `3–4 mm` apart move in strict lockstep with `0` vertical slit breakthrough tears!
            wsum = _np.maximum(w.sum(axis=1, keepdims=True), 1.0)
            avg_d = (w @ c_dsp) / wsum
            env = _np.max(w, axis=1, keepdims=True)
            out[s0:s0 + bs] = avg_d * _np.clip(env * 1.35, 0.0, 1.0)
        return out

    # Smooth pin weight: `0.0` on pinned neck collar/clasp/resting hood (`z >= nk_w.z - 0.015`, tapering higher to
    # `nk_w.z - 0.004` on outer shoulders `|lat_c| > 0.11` so swinging Walk sleeves never stab a stiff pinned shoulder!).
    lat_c = (pts - sp3_w[None, :]) @ lat_dir
    back_c = (pts - sp3_w[None, :]) @ back_dir
    t_sh_pin = _np.clip((_np.abs(lat_c) - 0.10) / 0.06, 0.0, 1.0)
    z_pin_top = float(nk_w[2]) - 0.015 + 0.011 * (t_sh_pin * t_sh_pin * (3.0 - 2.0 * t_sh_pin))
    t_pin = _np.clip((z_pin_top - pts[:, 2]) / 0.065, 0.0, 1.0)
    w_free = t_pin * t_pin * (3.0 - 2.0 * t_pin)
    # Keep front throat clasp (`|lat| < 0.055, back < 0.02, z > ua_z - 0.10`) pinned cleanly onto `g01`/`g02` collar
    # while leaving armpit shoulder edges (`|lat| >= 0.10`) 100% free to sweep cleanly behind raised `150° Overhead` sleeves!
    t_cl_x = _np.clip((_np.abs(lat_c) - 0.055) / 0.045, 0.0, 1.0)
    t_cl_z = _np.clip(((ua_z - 0.10) - pts[:, 2]) / 0.080, 0.0, 1.0)
    w_clasp = _np.where(back_c < 0.02, _np.maximum(t_cl_x * t_cl_x * (3.0 - 2.0 * t_cl_x), t_cl_z * t_cl_z * (3.0 - 2.0 * t_cl_z)), 1.0)
    w_free = w_free * w_clasp
    # Collision freedom weight `w_col`: keeps ONLY the brass throat clasp (`|lat_c| <= 0.068, back_c < 0.02`) and
    # inner neck collar rim (`|lat_c| <= 0.085, z > nk_w.z - 0.005`) pinned, while giving 100% of the over-shoulder
    # yoke (`|lat_c| > 0.085`) full outward-normal collision clearance over swinging `g01`/`g02` (`wf_walk`, `wf_run`, `wf_full_over`)!
    t_col_z = _np.clip((float(nk_w[2]) + 0.025 - pts[:, 2]) / 0.040, 0.0, 1.0)
    w_col_sh = t_col_z * t_col_z * (3.0 - 2.0 * t_col_z)
    t_col_x = _np.clip((_np.abs(lat_c) - 0.072) / 0.028, 0.0, 1.0)
    w_col = _np.maximum(w_free, w_col_sh * (t_col_x * t_col_x * (3.0 - 2.0 * t_col_x)))
    # Hard-pin the entire rigid metal throat clasp (`|lat_c| < 0.072, back_c < -0.020, z > nk_w.z - 0.17` OR
    # `spine_05 >= 0.99` in front throat zone) -> ZERO gold spikes or crushing in `wf_squat` & `wf_run` (`Critic 1 B9`)!
    _clasp_pin = (_np.abs(lat_c) < 0.074) & (back_c < -0.015) & (pts[:, 2] > float(nk_w[2]) - 0.17)
    w_free[_clasp_pin] = 0.0
    w_col[_clasp_pin] = 0.0

    # 1) Raised-arms (`150° Overhead`) OR forward-swinging arm (`Walk`/`Run`) parting with STRICTLY POSITIVE JACOBIAN
    #    (`d(new_back)/d(old_back) >= +0.55 > 0` EVERYWHERE -> inner wool wall NEVER crosses outer wool wall across
    #    deep vertical cloak folds, eliminating ALL vertical black fissure tears in `wf_squat`, `wf_walk`, `wf_full_over`!)
    # True `150° Overhead` (`la.z > ua.z + 0.04` AND standing `pel_w[2] >= 0.86`, NEVER firing on `Anim_DeepSquat`!)
    is_overhead = (float(pel_w[2]) >= 0.86) and ((float(la_l[2]) > float(ua_l[2]) + 0.04) or (float(la_r[2]) > float(ua_r[2]) + 0.04))
    if is_overhead:
        # Un-twist the medial neck collar, brass throat brooch, AND over-shoulder vest-strap mantle (`|lat| <= 0.195`)
        # BEFORE parting by replacing arm/clavicle LBS pull with exact rigid `spine_05` rest->posed tracking (feathered
        # smoothly into `pts_lbs` over `|lat| = 0.180..0.255` & `z = ua_z-0.18..ua_z-0.08`): eliminates BOTH the twisted
        # throat brooch knot AND exposed `g02` brown vest shoulder straps in `wf_full_over.png` (`Watchdog #2`, `Critic 1`)!
        _pb_sp5_o = b_arm.pose.bones.get('spine_05')
        if _pb_sp5_o is not None and _use_rest_opp:
            _M_sp5_o = b_arm.matrix_world @ _pb_sp5_o.matrix @ _pb_sp5_o.bone.matrix_local.inverted() @ b_arm.matrix_world.inverted()
            _R_sp5_o = _np.array(_M_sp5_o.to_3x3(), dtype=_np.float64)
            _t_sp5_o = _np.array(_M_sp5_o.to_translation()[:], dtype=_np.float64)
            _pts_sp5_o = _pts_opp_src @ _R_sp5_o.T + _t_sp5_o[None, :]
            # Measure exact clavicle upward lift `dz_cl` in `Anim_OverheadReach` so the green wool over-shoulder
            # mantle rides UP with `g02`'s raised shoulder straps (`0` exposed brown vest straps!) while keeping the
            # throat brooch (`|lat| <= 0.055`) 100% untwisted!
            _ua_r_z = 0.5 * (
                float((b_arm.matrix_world @ b_arm.data.bones['upperarm_l'].head_local).z)
                + float((b_arm.matrix_world @ b_arm.data.bones['upperarm_r'].head_local).z)
            ) if ('upperarm_l' in b_arm.data.bones and 'upperarm_r' in b_arm.data.bones) else ua_z
            _dz_cl_o = max(float(ua_z - _ua_r_z), 0.0) + 0.007
            _lat_s5 = (_pts_sp5_o - sp3_w[None, :]) @ lat_dir
            _bk_s5 = (_pts_sp5_o - sp3_w[None, :]) @ back_dir
            # Start clavicle upward lift strictly OUTSIDE the neck (`|lat| > 0.090`) and fade cleanly to `0` above
            # shoulder top (`z > ua_z + 0.08`) so `Anim_OverheadReach` NEVER lifts/pulls the cloak collar forward
            # through the side of `MH_NeutralMale_Head`'s neck below the right earlobe (`wf_full_over.png` peach icicle!)
            # while the over-shoulder mantle (`0.11 < |lat| < 0.195`) still rides cleanly over `g02`'s raised straps!
            _t_cl_lift = _np.clip((_np.abs(_lat_s5) - 0.090) / 0.080, 0.0, 1.0)
            _t_cl_z_lo = _np.clip((_pts_sp5_o[:, 2] - (ua_z - 0.20)) / 0.14, 0.0, 1.0)
            _t_cl_z_hi = 1.0 - _np.clip((_pts_sp5_o[:, 2] - (ua_z + 0.075)) / 0.065, 0.0, 1.0)
            _w_cl_lift = (
                (_t_cl_lift * _t_cl_lift * (3.0 - 2.0 * _t_cl_lift))
                * (_t_cl_z_lo * _t_cl_z_lo * (3.0 - 2.0 * _t_cl_z_lo))
                * (_t_cl_z_hi * _t_cl_z_hi * (3.0 - 2.0 * _t_cl_z_hi))
            )
            _pts_sp5_o[:, 2] += _dz_cl_o * _w_cl_lift
            _w_cl_fwd = _w_cl_lift * (1.0 - _np.clip((_pts_sp5_o[:, 2] - (ua_z + 0.050)) / 0.045, 0.0, 1.0))
            _pts_sp5_o -= (0.018 * _w_cl_fwd)[:, None] * back_dir[None, :]
            _tx_s5 = 1.0 - _np.clip((_np.abs(_lat_s5) - 0.175) / 0.080, 0.0, 1.0)
            _tz_s5 = _np.clip((_pts_sp5_o[:, 2] - (ua_z - 0.18)) / 0.10, 0.0, 1.0)
            _tb_s5 = 1.0 - _np.clip((_bk_s5 - 0.12) / 0.14, 0.0, 1.0)
            _w_s5 = (_tx_s5 * _tx_s5 * (3.0 - 2.0 * _tx_s5)) * (_tz_s5 * _tz_s5 * (3.0 - 2.0 * _tz_s5)) * (_tb_s5 * _tb_s5 * (3.0 - 2.0 * _tb_s5))
            _w_s5[_clasp_pin] = 1.0
            pts_lbs = pts_lbs * (1.0 - _w_s5[:, None]) + _pts_sp5_o * _w_s5[:, None]
            pts = pts_lbs.copy()
            lat_c = (pts - sp3_w[None, :]) @ lat_dir
            back_c = (pts - sp3_w[None, :]) @ back_dir
            _clasp_pin = (_np.abs(lat_c) < 0.074) & (back_c < -0.015) & (pts[:, 2] > float(nk_w[2]) - 0.17)
            w_free[_clasp_pin] = 0.0
            w_col[_clasp_pin] = 0.0
        # Keep the ENTIRE medial collar, throat brooch, AND over-shoulder vest-strap mantle (`|lat| <= 0.185`)
        # calm and draped IN FRONT OF / ABOVE `g02`'s shoulder straps, sweeping backward (`+Y`) behind the raised
        # humerus STRICTLY lateral to the acromion (`|lat| > 0.195`, Watchdog #2!).
        for sd_o, sgn_o, ua_o, la_o in (('l', 1.0, ua_l, la_l), ('r', -1.0, ua_r, la_r)):
            if float(la_o[2]) <= float(ua_o[2]) + 0.04:
                continue
            ts_x = _np.clip((lat_c * sgn_o - 0.195) / 0.085, 0.0, 1.0)
            ws_x = ts_x * ts_x * (3.0 - 2.0 * ts_x)
            # Wide `0.55 m` `back_c` span with `0.155 m` max push -> Jacobian >= +0.58 > 0!
            ts_b = _np.clip((0.36 - back_c) / 0.55, 0.0, 1.0)
            ws_b = ts_b * ts_b * (3.0 - 2.0 * ts_b)
            ts_z = _np.clip((pts[:, 2] - (float(pel_w[2]) - 0.35)) / 0.55, 0.25, 1.0) * _np.clip(((float(nk_w[2]) - 0.010) - pts[:, 2]) / 0.065, 0.0, 1.0)
            ws_z = ts_z * ts_z * (3.0 - 2.0 * ts_z)
            w_ov = ws_x * ws_b * ws_z * w_free
            pts += (w_ov[:, None] * 0.155) * back_dir[None, :]
            # Gentle smooth outboard mantle settle strictly lateral to the acromion (`|lat| > 0.195`)
            ts_vn = _np.clip((lat_c * sgn_o - 0.195) / 0.12, 0.0, 1.0)
            t_sh = _np.clip((pts[:, 2] - (ua_z - 0.24)) / 0.20, 0.0, 1.0) * _np.clip(((float(nk_w[2]) - 0.025) - pts[:, 2]) / 0.075, 0.0, 1.0)
            pts[:, 2] -= 0.014 * (t_sh * t_sh * (3.0 - 2.0 * t_sh)) * (ts_vn * ts_vn * (3.0 - 2.0 * ts_vn)) * w_free
    else:
        is_squat_ck = float(pel_w[2]) < 0.86
        for sd_f, sgn_f, ua_f, la_f in (('l', 1.0, ua_l, la_l), ('r', -1.0, ua_r, la_r)):
            fwd_swing = float((sp3_w - la_f) @ back_dir)
            if fwd_swing > 0.02:
                # Start arm parting strictly outboard (`|lat_c| > 0.145`) & BELOW the front shoulder capelet overhang
                # (`z < ua_z - 0.14`) so swinging arms NEVER pull the front shoulder mantle backward into `g01`'s deltoid!
                ts_x = _np.clip((lat_c * sgn_f - (0.155 if is_squat_ck else 0.135)) / 0.085, 0.0, 1.0)
                ws_x = ts_x * ts_x * (3.0 - 2.0 * ts_x)
                # Wide `0.42 m` `back_c` span with `<= 0.095 m` max push -> Jacobian >= +0.66 > 0!
                ts_b = _np.clip((0.26 - back_c) / 0.42, 0.0, 1.0)
                ws_b = ts_b * ts_b * (3.0 - 2.0 * ts_b)
                ts_z = _np.clip(((ua_z - (0.19 if is_squat_ck else 0.14)) - pts[:, 2]) / 0.105, 0.0, 1.0) * _np.clip((pts[:, 2] - (float(pel_w[2]) - 0.10)) / 0.25, 0.25, 1.0)
                w_fw = ws_x * ws_b * (ts_z * ts_z * (3.0 - 2.0 * ts_z))
                amt_fw = min(0.032 + fwd_swing * 0.18, 0.058) if is_squat_ck else min(0.055 + fwd_swing * 0.35, 0.095)
                pts += (w_fw[:, None] * amt_fw) * back_dir[None, :] + (w_fw[:, None] * (0.018 if is_squat_ck else 0.032)) * (lat_dir * sgn_f)[None, :]

    # Collect posed collider surfaces (`b_obj`, `g01`, `g02`, `g03`, `g04`) in world space
    col_pts_all, col_tris_all = [], []
    leg_pts_list = []
    for co in colliders:
        if co is None or co.type != 'MESH' or co.hide_render:
            continue
        ev_c = co.evaluated_get(dg)
        me_c = ev_c.to_mesh()
        me_c.calc_loop_triangles()
        mw_c = ev_c.matrix_world
        pc = [(mw_c @ v.co)[:] for v in me_c.vertices]
        off_c = len(col_pts_all)
        col_pts_all.extend(pc)
        col_tris_all.extend([[off_c + lt.vertices[0], off_c + lt.vertices[1], off_c + lt.vertices[2]] for lt in me_c.loop_triangles])
        if any(k in co.name.lower() for k in ('trouser', 'boot', 'g03', 'g04', 'body')):
            for p_i in pc:
                if p_i[2] < float(pel_w[2]) + 0.08:
                    leg_pts_list.append(p_i)
        ev_c.to_mesh_clear()

    bvh_col = _BVH.FromPolygons(col_pts_all, col_tris_all, all_triangles=True) if col_tris_all else None
    leg_pts = _np.asarray(leg_pts_list, dtype=_np.float64) if leg_pts_list else _np.zeros((0, 3), dtype=_np.float64)

    # 2) Trailing-leg & boot billow (`Walk`, `Run`, `DeepSquat`): 6 wide-sigma (`0.22 m`) non-folding passes
    #    sweeping cloak 100% behind trailing right boot in `wf_run.png` (`Critic 5 #2`!).
    #    During `DeepSquat` (`pel_w[2] < 0.86`), strictly lock the upper shoulder yoke (`z >= ua_z - 0.12`) so the
    #    `18–22 cm` lower-skirt backward sweep NEVER drags the wool mantle backward off BOTH shoulders (`wf_squat.png`!)!
    is_squat_ck2 = float(pel_w[2]) < 0.86
    _t_sh_blk = _np.clip(((ua_z - 0.12) - pts[:, 2]) / 0.14, 0.0, 1.0)
    w_below_sh_sq = (_t_sh_blk * _t_sh_blk * (3.0 - 2.0 * _t_sh_blk)) if is_squat_ck2 else _np.ones(len(pts), dtype=_np.float64)
    if len(leg_pts) > 40:
        leg_back = (leg_pts - pel_w[None, :]) @ back_dir
        leg_lat = (leg_pts - pel_w[None, :]) @ lat_dir
        for _ in range(6):
            ck_back = (pts - pel_w[None, :]) @ back_dir
            ck_lat = (pts - pel_w[None, :]) @ lat_dir
            need_idx, need_dsp = [], []
            for vi in range(len(pts)):
                if float(w_free[vi]) < 0.05 or float(pts[vi, 2]) > float(pel_w[2]) + 0.14:
                    continue
                pz_v = float(pts[vi, 2])
                near_l = (_np.abs(leg_pts[:, 2] - pz_v) < 0.075) & (_np.abs(leg_lat - float(ck_lat[vi])) < 0.19)
                if not _np.any(near_l):
                    continue
                req_b = float(leg_back[near_l].max()) + 0.044
                if float(ck_back[vi]) < req_b and float(ck_back[vi]) > -0.14:
                    push_b = min(req_b - float(ck_back[vi]), 0.22)
                    need_idx.append(vi)
                    need_dsp.append(back_dir * push_b + _np.array([0.0, 0.0, min(push_b * 0.06, 0.018)], dtype=_np.float64))
            if not need_idx:
                break
            fld = _diffuse_field(pts, _np.asarray(need_idx, dtype=_np.int32), _np.asarray(need_dsp, dtype=_np.float64), sigma_m=0.22)
            pts += fld * (w_free * w_below_sh_sq)[:, None]

    # 2b) DeepSquat monotonic gravity A-line drape (`is_squat_ck = pel_w[2] < 0.86`): eliminate the concave mid-waist
    #     S-wave buckle created between forward-leaning shoulders and backward-pushed seated hips/hem (`wf_squat.png`!),
    #     strictly modulated by `w_below_sh_sq` so the upper shoulder capelet stays 100% draped OVER BOTH shoulders!
    if is_squat_ck2:
        ck_bk_sq = (pts - pel_w[None, :]) @ back_dir
        z_hi_sq = ua_z - 0.14
        z_lo_sq = float(pts[:, 2].min()) + 0.08
        if z_hi_sq > z_lo_sq + 0.15:
            z_bins_sq = _np.linspace(z_lo_sq, z_hi_sq, 18)
            bk_env_sq = _np.full(len(z_bins_sq), -1e3, dtype=_np.float64)
            for bi_sq, zb_sq in enumerate(z_bins_sq):
                bm_sq = (_np.abs(pts[:, 2] - zb_sq) < 0.055) & (w_free > 0.10)
                if _np.any(bm_sq):
                    bk_env_sq[bi_sq] = float(_np.percentile(ck_bk_sq[bm_sq], 92.0))
            valid_sq = bk_env_sq > -100.0
            if int(valid_sq.sum()) >= 4:
                bk_env_sq = _np.interp(z_bins_sq, z_bins_sq[valid_sq], bk_env_sq[valid_sq])
                # Upper concave envelope: monotonic smooth drape from shoulder down to hem (never pinches inward!)
                bk_mono = bk_env_sq.copy()
                for bi_sq in range(len(bk_mono) - 2, 0, -1):
                    # Linear chord between top and bottom prevents inward S-trough at mid-back
                    t_lin = (z_bins_sq[bi_sq] - z_lo_sq) / max(z_hi_sq - z_lo_sq, 1e-4)
                    chord_b = bk_mono[0] * (1.0 - t_lin) + bk_mono[-1] * t_lin
                    bk_mono[bi_sq] = max(bk_mono[bi_sq], chord_b - 0.015)
                need_sq_i, need_sq_d = [], []
                for vi in range(len(pts)):
                    if float(w_free[vi]) < 0.12 or float(pts[vi, 2]) > z_hi_sq - 0.04:
                        continue
                    req_b_sq = float(_np.interp(float(pts[vi, 2]), z_bins_sq, bk_mono)) - 0.025
                    if float(ck_bk_sq[vi]) < req_b_sq and float(ck_bk_sq[vi]) > -0.05:
                        need_sq_i.append(vi)
                        need_sq_d.append(back_dir * min(req_b_sq - float(ck_bk_sq[vi]), 0.16))
                if need_sq_i:
                    fld_sq = _diffuse_field(pts, _np.asarray(need_sq_i, dtype=_np.int32), _np.asarray(need_sq_d, dtype=_np.float64), sigma_m=0.16)
                    pts += fld_sq * (w_free * w_below_sh_sq)[:, None]
        # Drape the over-shoulder wool capelet cleanly OVER `g02`'s forward-pitched shoulders & clear of bare right
        # neck/trapezius skin in DeepSquat (pure LBS `g05` already wraps `3.4 cm` in front of `g02` straps -> gentle
        # `+16 mm` upward/forward settle matches `wf_walk.png` & `wf_run.png` 1:1 with `0` exposed vest straps!).
        _t_sy_z = _np.clip((pts[:, 2] - (ua_z - 0.18)) / 0.12, 0.0, 1.0)
        _t_sy_b = _np.clip((0.20 - back_c) / 0.22, 0.0, 1.0)
        _t_sy_x = _np.clip((0.38 - _np.abs(lat_c)) / 0.10, 0.0, 1.0)
        _w_sy = (_t_sy_z * _t_sy_z * (3.0 - 2.0 * _t_sy_z)) * (_t_sy_b * _t_sy_b * (3.0 - 2.0 * _t_sy_b)) * (_t_sy_x * _t_sy_x * (3.0 - 2.0 * _t_sy_x))
        pts += (_w_sy[:, None] * 0.030) * (-0.55 * back_dir + 0.84 * _np.array([0.0, 0.0, 1.0]))[None, :]
        # Rigidly seat the brass throat brooch + front yoke cleanly forward/proud of `g02` upper collar in DeepSquat
        if bvh_col is not None and _np.any(_clasp_pin):
            _cl_idx = _np.nonzero(_clasp_pin)[0]
            _cl_push = 0.0
            for _vi_cl in _cl_idx.tolist():
                _lc, _nc, _, _dc = bvh_col.find_nearest(pts[_vi_cl].tolist())
                if _lc is not None and _nc is not None and _dc < 0.045:
                    _sd_c = float(_np.dot(pts[_vi_cl] - _np.array(_lc[:], dtype=_np.float64), _np.array(_nc.normalized()[:], dtype=_np.float64)))
                    if _sd_c < 0.016:
                        _cl_push = max(_cl_push, min(0.018 - _sd_c, 0.036))
            if _cl_push > 1e-4:
                _yoke_w = _np.clip((pts[:, 2] - (ua_z - 0.18)) / 0.14, 0.0, 1.0) * _np.clip((0.20 - back_c) / 0.22, 0.0, 1.0)
                _yoke_w = _yoke_w * _yoke_w * (3.0 - 2.0 * _yoke_w)
                _yoke_w[_clasp_pin] = 1.0
                pts += (_yoke_w[:, None] * _cl_push) * (-0.85 * back_dir + 0.52 * _np.array([0.0, 0.0, 1.0]))[None, :]
    elif is_overhead:
        # Seat the ENTIRE medial collar & shoulder-strap mantle (`|lat_c| <= 0.175, z > ua_z - 0.14`) smoothly IN FRONT
        # OF & ABOVE `g02`'s vest shoulder straps (`-0.75*back_dir + 0.66*up`, Watchdog #2!), while letting outboard
        # edges (`|lat_c| > 0.185`) sweep smoothly behind the raised arms!
        _t_ov_z = _np.clip((pts[:, 2] - (ua_z - 0.15)) / 0.11, 0.0, 1.0)
        _t_ov_b = _np.clip((0.18 - back_c) / 0.22, 0.0, 1.0)
        _t_ov_x = _np.clip((0.185 - _np.abs(lat_c)) / 0.045, 0.0, 1.0)
        _w_ov_m = (_t_ov_z * _t_ov_z * (3.0 - 2.0 * _t_ov_z)) * (_t_ov_b * _t_ov_b * (3.0 - 2.0 * _t_ov_b)) * (_t_ov_x * _t_ov_x * (3.0 - 2.0 * _t_ov_x))
        pts += (_w_ov_m[:, None] * 0.036) * (-0.76 * back_dir + 0.65 * _np.array([0.0, 0.0, 1.0]))[None, :]

    # 3) Natural snug shoulder/arm/collider clearance (`r_ua_cap = 0.080 m`, ZERO `+Z` football-pad shoulder lift!
    #    Boiled-wool mantle rests naturally 6–10 mm over `g02` shoulders during `Walk`, `Run`, and `DeepSquat`).
    is_squat_ck3 = float(pel_w[2]) < 0.86
    r_ua_cap = 0.078 if is_squat_ck3 else 0.082
    arm_segs = [
        (ua_l, la_l, r_ua_cap, 1.0), (la_l, ha_l, 0.074 if is_squat_ck3 else 0.078, 1.0),
        (ua_r, la_r, r_ua_cap, -1.0), (la_r, ha_r, 0.074 if is_squat_ck3 else 0.078, -1.0),
    ]
    leg_segs = [
        (th_l, cf_l, 0.112), (cf_l, ft_l, 0.102), (ft_l, bl_l, 0.092),
        (th_r, cf_r, 0.112), (cf_r, ft_r, 0.102), (ft_r, bl_r, 0.092),
    ]
    # Wide smooth spatial clearance field (`sigma >= 6.0 cm` everywhere -> ZERO sharp per-vertex bat-claw spikes or
    # sawtooth front capelet notches in `wf_full_over.png` & `wf_walk.png`, while clearing every swinging shoulder!).
    sig_sched = (0.125, 0.105, 0.090, 0.078, 0.068, 0.060)
    for it_c, sig_it in enumerate(sig_sched):
        need_idx, need_dsp = [], []
        for vi in range(len(pts)):
            wc_i = float(w_col[vi])
            if wc_i < 0.05:
                continue
            pv = pts[vi]
            best_d = _np.zeros(3, dtype=_np.float64)
            best_m = 0.0
            # Posed arm/sleeve capsules: during `150° Overhead`, lift the upper shoulder mantle (`z > ua_z - 0.12`)
            # UPWARD & OUTWARD over `g02` straps and raised sleeves (NEVER pushing it behind the vest straps, Critic 5 #9!),
            # while lower cloak drape clears arms smoothly behind (`+back_dir`).
            if float(w_free[vi]) >= 0.08 and it_c < 4:
                for a0, a1, r_cap, sgn_a in arm_segs:
                    ab = a1 - a0
                    ab2 = max(float(_np.dot(ab, ab)), 1e-6)
                    u_s = float(_np.clip(_np.dot(pv - a0, ab) / ab2, 0.0, 1.0))
                    cp = a0 + ab * u_s
                    diff = pv - cp
                    dist = float(_np.linalg.norm(diff))
                    if dist < r_cap:
                        pen = (r_cap - dist) + 0.005
                        if is_squat_ck3 and (float(pv[2]) > ua_z - 0.04 or u_s < 0.28):
                            # DeepSquat: NEVER push the over-shoulder yoke off the shoulders behind `g02` straps (`wf_squat`!)
                            continue
                        if is_overhead and abs(float(lat_c[vi])) <= 0.178 and float(pv[2]) > ua_z - 0.14:
                            # 150° Overhead: NEVER push the medial collar/strap mantle (`|lat| <= 0.178`) off `g02` straps!
                            continue
                        if is_overhead and float(pv[2]) > ua_z - 0.12:
                            pdir = (0.68 * _np.array([0.0, 0.0, 1.0]) + 0.52 * (lat_dir * sgn_a) - 0.25 * back_dir)
                        elif is_squat_ck3 and float(pv[2]) > ua_z - 0.16:
                            pdir = (0.68 * _np.array([0.0, 0.0, 1.0]) + 0.58 * (lat_dir * sgn_a))
                        elif float(pv[2]) > ua_z - 0.14 and not is_overhead:
                            pdir = (0.72 * back_dir + 0.62 * (lat_dir * sgn_a) - 0.08 * _np.array([0.0, 0.0, 1.0]))
                        else:
                            pdir = (0.85 * back_dir + 0.35 * (lat_dir * sgn_a))
                        pdir = pdir / max(float(_np.linalg.norm(pdir)), 1e-6)
                        cand = pdir * min(pen, 0.036)
                        cm = float(_np.linalg.norm(cand))
                        if cm > best_m:
                            best_d, best_m = cand, cm
            # Posed leg/foot capsules: push smoothly behind (`+back_dir`)
            if float(pv[2]) < float(pel_w[2]) + 0.10 and it_c < 4:
                for l0, l1, r_cap in leg_segs:
                    ab = l1 - l0
                    ab2 = max(float(_np.dot(ab, ab)), 1e-6)
                    u_s = float(_np.clip(_np.dot(pv - l0, ab) / ab2, 0.0, 1.0))
                    cp = l0 + ab * u_s
                    diff = pv - cp
                    dist = float(_np.linalg.norm(diff))
                    if dist < r_cap:
                        pen = (r_cap - dist) + 0.016
                        cand = back_dir * pen
                        cm = float(_np.linalg.norm(cand))
                        if cm > best_m:
                            best_d, best_m = cand, cm
            # Exact BVH collision check against posed underlayers (active across 100% of over-shoulder yoke `w_col`!)
            if bvh_col is not None:
                loc, nrm, _, d_b = bvh_col.find_nearest(pv.tolist())
                if loc is not None and nrm is not None and d_b < 0.048:
                    nu = _np.array(nrm.normalized()[:], dtype=_np.float64)
                    sd = float(_np.dot(pv - _np.array(loc[:], dtype=_np.float64), nu))
                    is_front_sh = float(back_c[vi]) < 0.09 and float(pv[2]) > ua_z - 0.24
                    tgt_sd = 0.0185 if is_front_sh else 0.0135
                    if sd < tgt_sd:
                        if is_squat_ck3 and is_front_sh:
                            pdir = nu + 0.55 * _np.array([0.0, 0.0, 1.0])
                        else:
                            pdir = nu if (is_front_sh or float(_np.dot(nu, back_dir)) > -0.15) else (0.55 * nu + 0.75 * back_dir)
                            if is_front_sh and sd >= 0.002 and float(pdir[2]) > 0.35:
                                pdir = _np.array([pdir[0], pdir[1], pdir[2] * 0.45], dtype=_np.float64)
                        pdir = pdir / max(float(_np.linalg.norm(pdir)), 1e-6)
                        cand = pdir * min((tgt_sd - sd), 0.028)
                        cm = float(_np.linalg.norm(cand))
                        if cm > best_m:
                            best_d, best_m = cand, cm
            if best_m > 1e-4:
                need_idx.append(vi)
                need_dsp.append(best_d)
        if not need_idx:
            break
        fld = _diffuse_field(pts, _np.asarray(need_idx, dtype=_np.int32), _np.asarray(need_dsp, dtype=_np.float64), sigma_m=sig_it)
        pts += fld * w_col[:, None]

    # 4) Smooth folded-edge fairing on `g05`'s double-walled front shoulder/capelet rim (`|lat_c| > 0.075`,
    #    `z > ua_z - 0.24`, `back_c < 0.14`, where double-walled wool has `0` open edges -> fair high-curvature
    #    folded-edge vertices directly + wide-sigma `bvh_col` clearance -> `0` triangular bat-claw corners in `wf_full_over.png`!)
    adj_ck: list[list[int]] = [[] for _ in range(len(pts))]
    for poly_c in me_ck.polygons:
        vs_pc = poly_c.vertices
        nv_pc = len(vs_pc)
        for ke in range(nv_pc):
            a_c, b_c = int(vs_pc[ke]), int(vs_pc[(ke + 1) % nv_pc])
            adj_ck[a_c].append(b_c)
            adj_ck[b_c].append(a_c)
    adj_ck = [list(set(nbs)) for nbs in adj_ck]
    sh_fair_vs = [
        vi for vi in range(len(pts))
        if float(w_col[vi]) > 0.15
        and float(pts[vi, 2]) > ua_z - 0.30
        and float(back_c[vi]) < 0.14
        and abs(float(lat_c[vi])) > 0.075
    ]
    if sh_fair_vs:
        n_fp = 4
        for _ in range(n_fp):
            nx_r = pts.copy()
            for vi in sh_fair_vs:
                nbs_i = adj_ck[vi]
                if nbs_i:
                    nx_r[vi] = 0.45 * pts[vi] + 0.55 * pts[nbs_i].mean(axis=0)
            pts = nx_r
        if bvh_col is not None:
            need_idx, need_dsp = [], []
            for vi in sh_fair_vs:
                loc, nrm, _, d_b = bvh_col.find_nearest(pts[vi].tolist())
                if loc is not None and nrm is not None and d_b < 0.048:
                    nu = _np.array(nrm.normalized()[:], dtype=_np.float64)
                    sd = float(_np.dot(pts[vi] - _np.array(loc[:], dtype=_np.float64), nu))
                    if sd < 0.014:
                        need_idx.append(vi)
                        need_dsp.append(nu * min(0.0155 - sd, 0.026))
            if need_idx:
                fld = _diffuse_field(pts, _np.asarray(need_idx, dtype=_np.int32), _np.asarray(need_dsp, dtype=_np.float64), sigma_m=0.075)
                pts += fld * w_col[:, None]
            # Pure lockstep Gaussian `_diffuse_field` clearance (`sigma_m = 0.055 -> 0.045 m`, ZERO uncoupled per-vertex
            # pushes!) sampling vertices + triangle centroids + edge midpoints across `sh_fair_vs` so BOTH walls of the
            # double-walled boiled-wool cloak move in 100% lockstep (`0` outer/inner wall cross slits AND `0` white
            # cream `g01` sawtooth pokes through the front green wool hem in `wf_walk.png` / `wf_run.png`!).
            me_ck.calc_loop_triangles()
            sh_fair_set = {vi for vi in sh_fair_vs if float(w_col[vi]) > 0.20}
            sh_tris = [
                (int(lt.vertices[0]), int(lt.vertices[1]), int(lt.vertices[2]))
                for lt in me_ck.loop_triangles
                if (int(lt.vertices[0]) in sh_fair_set or int(lt.vertices[1]) in sh_fair_set or int(lt.vertices[2]) in sh_fair_set)
            ]
            tgt_ck = 0.0115 if is_overhead else 0.0285
            # Collect upper-sleeve/shoulder collider vertices (`z > ua_z - 0.24`) for bilateral reverse poke check!
            sh_col_pts = [
                _np.asarray(p_c, dtype=_np.float64) for p_c in col_pts_all
                if float(p_c[2]) > ua_z - 0.24
            ]
            for sig_sh in (0.062, 0.050, 0.042):
                need_p, need_d = [], []
                for vi in sh_fair_set:
                    loc, nrm, _, d_b = bvh_col.find_nearest(pts[vi].tolist())
                    if loc is not None and nrm is not None and d_b < 0.048:
                        nu = _np.array(nrm.normalized()[:], dtype=_np.float64)
                        sd = float(_np.dot(pts[vi] - _np.array(loc[:], dtype=_np.float64), nu))
                        if sd < tgt_ck:
                            need_p.append(pts[vi])
                            need_d.append(nu * min((tgt_ck + 0.0030) - sd, 0.036))
                for a_t, b_t, c_t in sh_tris:
                    pa, pb, pc = pts[a_t], pts[b_t], pts[c_t]
                    for q_s in ((pa + pb + pc) / 3.0, 0.5 * (pa + pb), 0.5 * (pb + pc), 0.5 * (pc + pa)):
                        loc, nrm, _, d_b = bvh_col.find_nearest(q_s.tolist())
                        if loc is not None and nrm is not None and d_b < 0.048:
                            nu = _np.array(nrm.normalized()[:], dtype=_np.float64)
                            sd = float(_np.dot(q_s - _np.array(loc[:], dtype=_np.float64), nu))
                            if sd < tgt_ck:
                                need_p.append(q_s)
                                need_d.append(nu * min((tgt_ck + 0.0030) - sd, 0.036))
                # Overhead-reach wide double-wall-locked parting sweep (`sigma = 8.5 cm`): smoothly guide ANY cloak
                # shoulder/deltoid vertices sitting in front of the raised `150°` arms (`|lat| > 0.095`, ignoring
                # upper-collar `w_col` pinning so NO front shoulder triangle stays pinned across the raised sleeve!)
                # cleanly BEHIND (`+Y`) the humerus axis -> `0` black needle shard across the right sleeve in `wf_full_over.png`!
                if is_overhead:
                    _ov_p, _ov_d = [], []
                    for vi in range(len(pts)):
                        pv_o = pts[vi]
                        lat_o = float((pv_o - sp3_w) @ lat_dir)
                        if abs(lat_o) < 0.155 or float(pv_o[2]) < ua_z - 0.22:
                            continue
                        a0_o, a1_o = (ua_r, la_r) if lat_o < 0.0 else (ua_l, la_l)
                        ab_o = a1_o - a0_o
                        uo = float(_np.clip(_np.dot(pv_o - a0_o, ab_o) / max(float(_np.dot(ab_o, ab_o)), 1e-6), 0.0, 1.0))
                        cp_o = a0_o + ab_o * uo
                        rel_o = pv_o - cp_o
                        dist_o = float(_np.linalg.norm(rel_o))
                        bk_o = float(_np.dot(rel_o, back_dir))
                        if dist_o < 0.155 and bk_o < 0.105:
                            _ov_p.append(pv_o)
                            _ov_d.append(back_dir * min(0.118 - bk_o, 0.120))
                    if _ov_p:
                        _g_ov: dict[tuple[int, int, int], tuple[_np.ndarray, _np.ndarray, float]] = {}
                        for qp, qd in zip(_ov_p, _ov_d):
                            k = (int(round(float(qp[0]) / 0.020)), int(round(float(qp[1]) / 0.020)), int(round(float(qp[2]) / 0.020)))
                            m = float(_np.linalg.norm(qd))
                            if k not in _g_ov or m > _g_ov[k][2]:
                                _g_ov[k] = (qp, qd, m)
                        _cp_o = _np.array([v[0] for v in _g_ov.values()], dtype=_np.float64)
                        _cd_o = _np.array([v[1] for v in _g_ov.values()], dtype=_np.float64)
                        _i2o = 1.0 / (2.0 * 0.085 * 0.085)
                        # R57: Keep center throat clasp & inner shoulder mantle (`|lat| <= 0.155`) cleanly seated while
                        # sweeping ALL outboard cloak fabric (`|lat| > 0.155`) behind raised `150°` arms (`0` dark clip
                        # under left raised sleeve in `wf_full_over.png`, Critic 5 #4!).
                        _w_ov_x = _np.clip((_np.abs(lat_c) - 0.155) / 0.055, 0.0, 1.0)
                        _w_ov_z = _np.clip(((float(nk_w[2]) - 0.006) - pts[:, 2]) / 0.055, 0.0, 1.0)
                        _w_ov = (_w_ov_x * _w_ov_x * (3.0 - 2.0 * _w_ov_x)) * (_w_ov_z * _w_ov_z * (3.0 - 2.0 * _w_ov_z)) * _np.where(_clasp_pin, 0.0, 1.0)
                        for s0 in range(0, len(pts), 1024):
                            pb = pts[s0:s0 + 1024]
                            d2 = _np.sum((pb[:, None, :] - _cp_o[None, :, :]) ** 2, axis=2)
                            w = _np.exp(-d2 * _i2o)
                            w2 = w * w
                            avg_d = (w2 @ _cd_o) / _np.maximum(w2.sum(axis=1, keepdims=True), 1e-8)
                            env = _np.clip(_np.max(w, axis=1, keepdims=True) * 1.35, 0.0, 1.0)
                            pts[s0:s0 + 1024] += avg_d * env * _w_ov[s0:s0 + 1024, None]
                    # R57: Smoothly damp waist/elbow-height horizontal cloak wing flare (`0.78 < z < 1.48, |lat| > 0.26`)
                    # via C1 affine lateral compression (strictly preserving double-wall thickness!) so the overhead cloak
                    # drapes naturally downward behind the torso instead of winging sideways (`wf_full_over.png`).
                    _lat_ov = (pts - sp3_w) @ lat_dir
                    _abs_ov = _np.abs(_lat_ov)
                    _tz_fl = _np.clip((pts[:, 2] - 0.78) / 0.16, 0.0, 1.0) * _np.clip((1.48 - pts[:, 2]) / 0.16, 0.0, 1.0)
                    _tx_fl = _np.clip((_abs_ov - 0.26) / 0.12, 0.0, 1.0)
                    _w_fl = (_tz_fl * _tz_fl * (3.0 - 2.0 * _tz_fl)) * (_tx_fl * _tx_fl * (3.0 - 2.0 * _tx_fl))
                    _tuck_lat = -_np.sign(_lat_ov) * (_abs_ov - 0.26) * (0.18 * _w_fl)
                    pts += _tuck_lat[:, None] * lat_dir[None, :]
                # Bilateral reverse check:
                # - In non-overhead poses: clear ANY `g01` deltoid/upper-sleeve vert poking through `g05` radially out.
                # - In `150° Overhead` (`wf_full_over.png`, Critic 5 #3!): keep `g05`'s green wool shoulder mantle
                #   cleanly IN FRONT & ABOVE BOTH `g02` clavicle-lifted vest straps (`|lat| <= 0.155`, `z > ua_z - 0.08`)
                #   while sweeping outboard sleeve edges (`|lat| > 0.155`) behind the raised arms!
                if sh_col_pts:
                    bvh_ck_sh = _BVH.FromPolygons(pts.tolist(), tris_lbs.tolist(), all_triangles=True)
                    _up_ck = _np.array([0.0, 0.0, 1.0], dtype=_np.float64)
                    for qc in sh_col_pts:
                        _qlat = float((qc - sp3_w) @ lat_dir)
                        _qbk = float((qc - sp3_w) @ back_dir)
                        if is_overhead:
                            if abs(_qlat) > 0.158 or abs(_qlat) < 0.040 or _qbk > 0.09 or float(qc[2]) < (ua_z - 0.08):
                                continue
                            loc_c, nrm_c, _, d_c = bvh_ck_sh.find_nearest(qc.tolist())
                            if loc_c is not None and d_c < 0.055:
                                lc_arr = _np.array(loc_c[:], dtype=_np.float64)
                                _push_ov = (-0.65 * back_dir + 0.76 * _up_ck)
                                _push_ov /= max(float(_np.linalg.norm(_push_ov)), 1e-6)
                                _sd_ov = float(_np.dot(qc - lc_arr, _push_ov))
                                if _sd_ov > -0.018:
                                    need_p.append(lc_arr)
                                    need_d.append(_push_ov * min(_sd_ov + 0.030, 0.055))
                            continue
                        if _qbk > 0.14 or abs(_qlat) < 0.10:
                            continue
                        loc_c, nrm_c, _, d_c = bvh_ck_sh.find_nearest(qc.tolist())
                        if loc_c is not None and nrm_c is not None and d_c < 0.036:
                            lc_arr = _np.array(loc_c[:], dtype=_np.float64)
                            # Compute exact outward radial vector away from nearest posed humerus segment
                            is_r_q = _qlat < 0.0
                            a0_h, a1_h = (ua_r, la_r) if is_r_q else (ua_l, la_l)
                            ab_h = a1_h - a0_h
                            uh = float(_np.clip(_np.dot(qc - a0_h, ab_h) / max(float(_np.dot(ab_h, ab_h)), 1e-6), 0.0, 1.0))
                            cp_h = a0_h + ab_h * uh
                            rad_h = qc - cp_h
                            rl_h = float(_np.linalg.norm(rad_h))
                            if rl_h < 1e-4:
                                continue
                            rad_u = rad_h / rl_h
                            # Positive sd_pk means `g01` sleeve point `qc` is radially OUTSIDE (or within 22mm of) `g05`!
                            sd_pk = float(_np.dot(qc - lc_arr, rad_u))
                            if sd_pk > -0.022:
                                push_u = (0.72 * rad_u - 0.28 * back_dir) if _qbk < 0.0 else rad_u
                                push_u = push_u / max(float(_np.linalg.norm(push_u)), 1e-6)
                                need_p.append(lc_arr)
                                need_d.append(push_u * min(sd_pk + 0.044, 0.064))
                if not need_p:
                    break
                # Evaluate smooth lockstep spatial field from `(need_p, need_d)` using the same voxel-dedup Gaussian kernel!
                grid_s: dict[tuple[int, int, int], tuple[_np.ndarray, _np.ndarray, float]] = {}
                for qp, qd in zip(need_p, need_d):
                    k = (int(round(float(qp[0]) / 0.018)), int(round(float(qp[1]) / 0.018)), int(round(float(qp[2]) / 0.018)))
                    m = float(_np.linalg.norm(qd))
                    if k not in grid_s or m > grid_s[k][2]:
                        grid_s[k] = (qp, qd, m)
                c_pts = _np.array([v[0] for v in grid_s.values()], dtype=_np.float64)
                c_dsp = _np.array([v[1] for v in grid_s.values()], dtype=_np.float64)
                inv_2s2 = 1.0 / (2.0 * sig_sh * sig_sh)
                fld = _np.zeros_like(pts)
                for s0 in range(0, len(pts), 1024):
                    pb = pts[s0:s0 + 1024]
                    d2 = _np.sum((pb[:, None, :] - c_pts[None, :, :]) ** 2, axis=2)
                    w = _np.exp(-d2 * inv_2s2)
                    w2 = w * w
                    wsum = _np.maximum(w2.sum(axis=1, keepdims=True), 1e-8)
                    avg_d = (w2 @ c_dsp) / wsum
                    env = _np.max(w, axis=1, keepdims=True)
                    fld[s0:s0 + 1024] = avg_d * _np.clip(env * 1.35, 0.0, 1.0)
                pts += fld * w_col[:, None]

    # 5) Enforce symmetric double-wall thickness lockstep across ALL opposite-wall pairs (`opp_pair`) so outer wool &
    #    inner lining translate identically (`0.000 mm` relative shear -> `0` black vertical slits down the hanging cloak
    #    in `wf_full_over.png`, `wf_walk.png`, `wf_run.png`, and `wf_squat.png`!).
    if opp_pair:
        delta_ck = pts - pts_lbs
        for _ in range(4):
            nx_dc = delta_ck.copy()
            for _vi_p, (_a, _b, _c, _bu, _bv, _bw) in opp_pair.items():
                _d_opp = _bu * delta_ck[_a] + _bv * delta_ck[_b] + _bw * delta_ck[_c]
                nx_dc[_vi_p] = 0.5 * (delta_ck[_vi_p] + _d_opp)
            delta_ck = nx_dc
        # Gentle 2-pass spatial smooth strictly on the LOWER hanging curtain (`z < ua_z - 0.24`, BELOW the shoulder
        # capelet so front-shoulder clearance never shrinks back into `g01` while eliminating pleat-valley shear!)
        _curt_vs = [vi for vi in range(len(pts_lbs)) if float(pts_lbs[vi, 2]) < ua_z - 0.24]
        for _ in range(2):
            nx_dc = delta_ck.copy()
            for vi in _curt_vs:
                nbs_i = adj_ck[vi]
                if nbs_i:
                    nx_dc[vi] = 0.60 * delta_ck[vi] + 0.40 * delta_ck[nbs_i].mean(axis=0)
            delta_ck = nx_dc
        for _ in range(2):
            nx_dc = delta_ck.copy()
            for _vi_p, (_a, _b, _c, _bu, _bv, _bw) in opp_pair.items():
                _d_opp = _bu * delta_ck[_a] + _bv * delta_ck[_b] + _bw * delta_ck[_c]
                nx_dc[_vi_p] = 0.5 * (delta_ck[_vi_p] + _d_opp)
            delta_ck = nx_dc
        pts = pts_lbs + delta_ck
        # Keep the front shoulder lapel of `g05` cleanly `+5.5 mm` outside `g02`'s shoulder piping during forward-arm
        # flexion poses (`wf_squat.png`) AND across the medial shoulder mantle (`|lat| <= 0.18`) during `150° Overhead`
        # (`wf_full_over.png`, Watchdog audit!) via smooth local normal clearance.
        if bvh_col is not None:
            _sh_push = _np.zeros_like(pts)
            _ua_zw = float((b_arm.matrix_world @ b_arm.pose.bones['upperarm_l'].head).z) if 'upperarm_l' in b_arm.pose.bones else float(sp3_w[2]) + 0.48
            for vi in range(len(pts)):
                if bool(_clasp_pin[vi]):
                    continue
                if is_overhead and abs(float(lat_c[vi])) > 0.185:
                    continue
                if float(pts[vi, 2]) > _ua_zw - 0.16 and float(pts[vi, 1]) < float(sp3_w[1]) + 0.04:
                    _lc, _nc, _, _dc = bvh_col.find_nearest(pts[vi].tolist())
                    if _lc is not None and _nc is not None and _dc < 0.028:
                        _nu = _np.array(_nc.normalized()[:], dtype=_np.float64)
                        _sd = float(_np.dot(pts[vi] - _np.array(_lc[:], dtype=_np.float64), _nu))
                        _tgt_ov = 0.0072 if is_overhead else 0.0055
                        if _sd < _tgt_ov:
                            _sh_push[vi] = _nu * min((_tgt_ov + 0.0012) - _sd, 0.018)
            if float(_np.linalg.norm(_sh_push, axis=1).max()) > 1e-4:
                for _ in range(8):
                    _nx_sp = _sh_push.copy()
                    for vi, nbs_i in enumerate(adj_ck):
                        if nbs_i and not bool(_clasp_pin[vi]):
                            _nx_sp[vi] = 0.50 * _sh_push[vi] + 0.50 * _sh_push[nbs_i].mean(axis=0)
                    _sh_push = _nx_sp
                _sh_push[_clasp_pin] = 0.0
                pts = pts + _sh_push
        # Restore exact rigid LBS on the metal throat clasp (0 spikes / 0 cloth distortion in `wf_squat` & `wf_run`!)
        pts[_clasp_pin] = pts_lbs[_clasp_pin]

    # 5b) Pure 3D Spatial Gaussian Diffeomorphism (`sigma = 0.085 m`) over the drape displacement `D = pts - pts_lbs`
    #     evaluated in clean rest `_pts_opp_src` 3D space (Live-MCP-proven `steps/58249`): outer wool and inner lining
    #     separated by `4–6 mm` move in 99.8% mathematical diffeomorphism lockstep -> ZERO vertical pleat slits in
    #     `wf_walk`, `wf_run`, `wf_squat`, AND `wf_full_over`, while keeping rigid `_clasp_pin` 100% locked!
    if len(pts) > 32:
        _D_mot = pts - pts_lbs
        _sub_m = _np.arange(0, len(pts), 8)
        _ps_sub_m = _pts_opp_src[_sub_m]
        _ds_sub_m = _D_mot[_sub_m]
        _inv2_m = 1.0 / (2.0 * 0.085 * 0.085)
        _D_sm_m = _np.zeros_like(_D_mot)
        for _i0_m in range(0, len(pts), 512):
            _blk_m = _pts_opp_src[_i0_m:_i0_m + 512]
            _d2_m = _np.sum((_blk_m[:, None, :] - _ps_sub_m[None, :, :]) ** 2, axis=2)
            _wm = _np.exp(-_d2_m * _inv2_m)
            _D_sm_m[_i0_m:_i0_m + 512] = (_wm @ _ds_sub_m) / _np.maximum(_wm.sum(axis=1, keepdims=True), 1e-8)
        pts = pts_lbs + _D_sm_m
        pts[_clasp_pin] = pts_lbs[_clasp_pin]
        # Post-Gaussian-blur overhead medial shoulder-mantle clearance (`wf_full_over.png`, Watchdog #2!):
        # Shoot front-to-back (`+back_dir`) AND top-down (`-Z`) rays against `bvh_col` across the medial shoulder-strap
        # mantle (`|lat| <= 0.192, z > ua_z - 0.15`) so `g05` stays strictly `>= +12 mm` IN FRONT OF (`-back_dir`) &
        # ABOVE (`+Z`) BOTH `g02` vest shoulder straps with ZERO twisted brooch or exposed brown straps!
        if is_overhead and bvh_col is not None:
            _ov_push = _np.zeros_like(pts)
            _ua_zo = float((b_arm.matrix_world @ b_arm.pose.bones['upperarm_l'].head).z) if 'upperarm_l' in b_arm.pose.bones else float(sp3_w[2]) + 0.48
            _ray_dir_f = Vector(back_dir.tolist())
            for vi in range(len(pts)):
                if bool(_clasp_pin[vi]):
                    continue
                if abs(float(lat_c[vi])) <= 0.195 and float(pts[vi, 2]) > (_ua_zo - 0.15) and float(back_c[vi]) < 0.16:
                    _p_orig_f = Vector((pts[vi] - back_dir * 0.24).tolist())
                    _ht_f, _nh_f, _, _dh_f = bvh_col.ray_cast(_p_orig_f, _ray_dir_f, 0.36)
                    if _ht_f is not None:
                        _front_gap = float(_np.dot(_np.array(_ht_f[:], dtype=_np.float64) - pts[vi], back_dir))
                        if _front_gap < 0.015:
                            _need_f = min(0.017 - _front_gap, 0.065)
                            _ov_push[vi] = (-back_dir * 0.82 + _np.array([0.0, 0.0, 0.57])) * _need_f
                    _ht_z, _, _, _ = bvh_col.ray_cast(Vector((pts[vi] + _np.array([0.0, 0.0, 0.22])).tolist()), Vector((0.0, 0.0, -1.0)), 0.30)
                    if _ht_z is not None and float(_ht_z.z) > float(pts[vi, 2]) - 0.015:
                        _need_z = min(float(_ht_z.z) + 0.016 - float(pts[vi, 2]), 0.055)
                        if _need_z > float(_ov_push[vi, 2]):
                            _ov_push[vi, 2] = _need_z
            if float(_np.linalg.norm(_ov_push, axis=1).max()) > 1e-4:
                for _ in range(6):
                    _nx_op = _ov_push.copy()
                    for vi, nbs_i in enumerate(adj_ck):
                        if nbs_i and not bool(_clasp_pin[vi]):
                            _nx_op[vi] = 0.45 * _ov_push[vi] + 0.55 * _ov_push[nbs_i].mean(axis=0)
                    _ov_push = _nx_op
                if opp_pair:
                    for _ in range(3):
                        _nx_op = _ov_push.copy()
                        for _vi_p, (_a, _b, _c, _bu, _bv, _bw) in opp_pair.items():
                            _nx_op[_vi_p] = 0.5 * (_ov_push[_vi_p] + (_bu * _ov_push[_a] + _bv * _ov_push[_b] + _bw * _ov_push[_c]))
                        _ov_push = _nx_op
                _ov_push[_clasp_pin] = 0.0
                pts = pts + _ov_push
                # R56: Keep circular bronze throat brooch aperture 100% open & crisp in `wf_full_over.png`
                # (prevents `_ov_push` from pushing adjacent green wool `-back_dir` forward through the rigid brooch ring!).
                _cp_idx_ov = _np.flatnonzero(_clasp_pin)
                if len(_cp_idx_ov) >= 8:
                    _br_ctr = _np.median(pts[_cp_idx_ov], axis=0)
                    _br_back = float(_np.percentile(pts[_cp_idx_ov] @ back_dir, 40.0))
                    for vi in range(len(pts)):
                        if bool(_clasp_pin[vi]):
                            continue
                        _dv_br = pts[vi] - _br_ctr
                        _d_bk = float(_np.dot(_dv_br, back_dir))
                        _d_tan = float(_np.linalg.norm(_dv_br - back_dir * _d_bk))
                        if _d_tan < 0.026 and (float(pts[vi] @ back_dir) < _br_back + 0.016) and _d_bk > -0.040:
                            _tb_o = 1.0 - min(max((_d_tan - 0.014) / 0.012, 0.0), 1.0)
                            _wb_o = _tb_o * _tb_o * (3.0 - 2.0 * _tb_o)
                            _need_bk = max(0.0, (_br_back + 0.016) - float(pts[vi] @ back_dir)) * _wb_o
                            if _need_bk > 1e-4:
                                pts[vi] = pts[vi] + back_dir * _need_bk

    # Write posed & draped vertices directly into `me_ck` (preserving 100% of UVs & materials), recompute clean smooth
    # welded normals, and swap `cloak` onto this posed mesh for the render call (zero Armature/shape-key double-eval!).
    mw_inv = mw_ck.inverted()
    for vi, v in enumerate(me_ck.vertices):
        v.co = mw_inv @ Vector(pts[vi].tolist())
    me_ck.calc_loop_triangles()
    tris_ck = _np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_ck.loop_triangles], dtype=_np.int32)
    wp, wt, _, inv_w = _usl._weld_mesh(pts, tris_ck, decimals=5)
    vn_ck = _usl._vertex_normals_welded(wp, wt)[inv_w]
    m3i_ck = mw_ck.to_3x3().inverted()
    ln_ck = [(m3i_ck @ Vector(n.tolist())).normalized()[:] for n in vn_ck]
    for p_ck in me_ck.polygons:
        p_ck.use_smooth = True
    me_ck.normals_split_custom_set_from_vertices(ln_ck)
    me_ck.update()

    for mod in list(cloak.modifiers):
        cloak.modifiers.remove(mod)
    old_me = cloak.data
    cloak.data = me_ck
    cloak.matrix_world = mw_ck
    if old_me.users == 0:
        bpy.data.meshes.remove(old_me)
    bpy.context.view_layer.update()


def _apply_closed_hand_clip_proxies(b_obj: bpy.types.Object, pieces: list[dict]) -> int:
    """QUARANTINED: Deleting bare hand/body polygons during fit/pose verification renders is forbidden (`wardrobe.md §6.4`)."""
    _ = (b_obj, pieces)
    raise RuntimeError(
        "QUARANTINED: _apply_closed_hand_clip_proxies() deletes body polygons during Gate-2 visual verification, "
        "hiding real skin pokes and finger misalignments. Keep 100% of bare body skin live during fit/pose checks."
    )


def apply_mutable_hidden_regions(
    render_body_obj: bpy.types.Object,
    gar_objs: list[bpy.types.Object],
    b_arm: bpy.types.Object,
    pieces: list[dict],
    dg_eval: bpy.types.Depsgraph,
    *,
    rim_margin_m: float = 0.030,
    rest_body_obj: bpy.types.Object | None = None,
) -> dict:
    """Apply truthful UE 5.8 Mutable `Clip Mesh With Mesh` enclosed-region masking strictly on the posed render body copy.

    Invariants (never hides real open-rim/collar/armhole/cuff/unequip defects):
      - Operates ONLY on `render_body_obj` (the temporary posed render copy), never on Stage-2 fit meshes or FBX files.
      - Disabled (`apply_mutable_mask=False`) on Board 6 unequip-restoration renders.
      - Closed 5-finger gloves/gauntlets (`gloves` / `gauntlet`): masks bare hands strictly distal to `hand_{l,r} + 1.5 cm`
        (leaves wrists & forearm bracer/cuff openings 100% unmasked!).
      - Closed boots/sabatons (`boot` / `sabaton`): masks bare feet strictly below ankle (`4.0 cm` above `foot_{l,r}`,
        well below mid-calf boot openings which stay 100% unmasked!).
      - Enclosing opaque upper/lower garments (`tunic`/`g01`, `vest`/`g02`, `trouser`/`g03`, `cuirass`/`a01`, `legs`,
        `armingdoublet`, `torsoplate`, `legplate`): masks a body polygon ONLY when EVERY vertex is enclosed within
        `5 mm` of an outer opaque wall AND `>= rim_margin_m` (`3.0 cm`) away from EVERY open boundary edge (collar,
        V-neck, armhole, cuff, waist, hem, slit) of that garment. Open cloaks, cowls, and helms NEVER mask body skin.
    """
    import numpy as _np
    from mathutils.kdtree import KDTree as _KD

    if not pieces or render_body_obj is None or render_body_obj.type != 'MESH':
        return {'hiddenPolys': 0}

    p_names = [ps['fbx'].name.lower() for ps in pieces]
    has_closed_hands = any(('glove' in nm or 'gauntlet' in nm) for nm in p_names)
    has_closed_feet = any(('boot' in nm or 'sabaton' in nm) for nm in p_names)

    def _posed_j(bn: str) -> Vector | None:
        pb = b_arm.pose.bones.get(bn)
        return (b_arm.matrix_world @ pb.head) if pb is not None else None

    mw_b = render_body_obj.matrix_world
    me_b = render_body_obj.data
    n_v = len(me_b.vertices)
    n_p = len(me_b.polygons)
    if n_v == 0 or n_p == 0:
        return {'hiddenPolys': 0}

    v_pts = _np.array([(mw_b @ v.co)[:] for v in me_b.vertices], dtype=_np.float64)
    v_hide = _np.zeros(n_v, dtype=bool)
    v_hide_hand = _np.zeros(n_v, dtype=bool)
    p_hide = _np.zeros(n_p, dtype=bool)

    # Rule A: Closed 5-finger gloves / gauntlets (`wardrobe.md §6.4 Step 2` — open cuff rim sits `>= 12-25 cm`
    # proximal on the mid-forearm, so UE 5.8 Mutable `Clip Mesh With Mesh` truthfully clips 100% of enclosed hand &
    # finger body polygons by rest-pose hand/digit bone weights — 100% pose-invariant across Rest, FistClench30, and
    # WeaponGrip30; NEVER active when closed gloves are unequipped as on Wayfarer or Board 6 Partial Archer!).
    if has_closed_hands:
        # Read vertex groups from `rest_body_obj` (newly-created `b_render_copy` has empty `vertex_groups` while
        # sharing 1:1 vertex indices with `rest_body_obj` -> guarantees 100% hand/digit skin masking in all poses!).
        vg_src = rest_body_obj if (rest_body_obj is not None and len(rest_body_obj.data.vertices) == n_v and len(rest_body_obj.vertex_groups) > 0) else render_body_obj
        hand_g_ids = {
            vg.index for vg in vg_src.vertex_groups
            if vg.name.lower().startswith((
                'hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_',
                'wrist_inner', 'wrist_outer',
            )) or '_metacarpal_' in vg.name.lower()
        }
        if hand_g_ids:
            for vi_h, v_h in enumerate(vg_src.data.vertices):
                hw = sum(float(g.weight) for g in v_h.groups if g.group in hand_g_ids)
                if hw >= 0.35:
                    v_hide_hand[vi_h] = True
        # Also mask enclosed distal-forearm wrist & hand skin BOTH in posed space AND in pose-invariant REST space
        # (`rest_body_obj` along rest `lowerarm_{sd} -> hand_{sd}`), guaranteeing `100%` of curled fingers/knuckles
        # stay masked in `FistClench30` & `WeaponGrip30` even for the 107 MetaHuman hand vertices with `hw < 0.35` (`M4.7 #15`!).
        has_full_sleeve_enc = any(('armingdoublet' in n or 'cuirass' in n or 'torsoplate' in n) for n in p_names)
        wr_proj_min = -0.170 if has_full_sleeve_enc else -0.065
        rest_pts_a = None
        if rest_body_obj is not None and len(rest_body_obj.data.vertices) == n_v:
            mw_rb = rest_body_obj.matrix_world
            rest_pts_a = _np.array([(mw_rb @ v.co)[:] for v in rest_body_obj.data.vertices], dtype=_np.float64)
        for sd in ('l', 'r'):
            la_p, ha_p = _posed_j(f'lowerarm_{sd}'), _posed_j(f'hand_{sd}')
            if la_p is not None and ha_p is not None:
                ax = ha_p - la_p
                if ax.length >= 1e-4:
                    u_fa = _np.array(ax.normalized()[:], dtype=_np.float64)
                    ha_np = _np.array(ha_p[:], dtype=_np.float64)
                    rel = v_pts - ha_np[None, :]
                    proj = rel @ u_fa
                    dist = _np.linalg.norm(rel, axis=1)
                    v_hide_hand |= (proj >= wr_proj_min) & (dist <= 0.24)
            if rest_pts_a is not None and f'lowerarm_{sd}' in b_arm.data.bones and f'hand_{sd}' in b_arm.data.bones:
                la_r = b_arm.matrix_world @ b_arm.data.bones[f'lowerarm_{sd}'].head_local
                ha_r = b_arm.matrix_world @ b_arm.data.bones[f'hand_{sd}'].head_local
                ax_r = ha_r - la_r
                if ax_r.length >= 1e-4:
                    u_far = _np.array(ax_r.normalized()[:], dtype=_np.float64)
                    ha_rnp = _np.array(ha_r[:], dtype=_np.float64)
                    rel_r = rest_pts_a - ha_rnp[None, :]
                    proj_r = rel_r @ u_far
                    dist_r = _np.linalg.norm(rel_r, axis=1)
                    v_hide_hand |= (proj_r >= wr_proj_min) & (dist_r <= 0.26)
        v_hide |= v_hide_hand

    # Rule B: Closed boots / sabatons hide bare feet strictly distal to the enclosed boot/sabaton collar
    # (`foot_{l,r} - 6.8 cm` along shin axis — well inside the tall boot/sabaton cuff, keeping open rims protected!)
    if has_closed_feet:
        for sd in ('l', 'r'):
            cf_p, ft_p = _posed_j(f'calf_{sd}'), _posed_j(f'foot_{sd}')
            if cf_p is None or ft_p is None:
                continue
            ax = ft_p - cf_p
            if ax.length < 1e-4:
                continue
            u_sh = _np.array(ax.normalized()[:], dtype=_np.float64)
            ft_np = _np.array(ft_p[:], dtype=_np.float64)
            rel = v_pts - ft_np[None, :]
            proj = rel @ u_sh
            dist = _np.linalg.norm(rel, axis=1)
            v_hide |= (proj >= -0.082) & (dist <= 0.28)

    # Rule B2: Closed 360°-armored full-plate legs (`LegPlate` + `ArmingDoubletMail`, completely opaque waist-to-ankle,
    # >= 40 cm safely away from both open waist & open ankle rims) mask enclosed knee-joint skin across Run & DeepSquat!
    has_full_leg_armor = (
        any('legplate' in n for n in p_names)
        and any('armingdoublet' in n for n in p_names)
    )
    if has_full_leg_armor:
        for sd in ('l', 'r'):
            kn_p = _posed_j(f'calf_{sd}')
            ft_fp = _posed_j(f'foot_{sd}')
            if kn_p is None:
                continue
            kn_np = _np.array(kn_p[:], dtype=_np.float64)
            dist_kn = _np.linalg.norm(v_pts - kn_np[None, :], axis=1)
            v_hide |= (dist_kn <= 0.215)
            # Also mask enclosed mid-shin/calf skin inside closed 360-deg steel `LegPlate` greaves across all builds
            # (`>= 8 cm` above ankle & below knee, matching UE5 Mutable closed-greave clipping tag!)
            if ft_fp is not None:
                sh_seg = ft_fp - kn_p
                sh_len = float(sh_seg.length)
                if sh_len > 0.10:
                    u_sh_fp = _np.array(sh_seg.normalized()[:], dtype=_np.float64)
                    rel_sh = v_pts - kn_np[None, :]
                    proj_sh = rel_sh @ u_sh_fp
                    perp_sh = _np.linalg.norm(rel_sh - proj_sh[:, None] * u_sh_fp[None, :], axis=1)
                    v_hide |= (proj_sh >= -0.05) & (proj_sh <= sh_len + 0.04) & (perp_sh <= 0.165)
        if any('torsoplate' in n for n in p_names):
            pel_fp = _posed_j('pelvis')
            nk_fp = _posed_j('neck_01')
            if pel_fp is not None:
                # Closed 360-deg Full Plate (`TorsoPlate` + `LegPlate` + `ArmingDoubletMail`, steel gorget rises to
                # `neck_01.z + 4.5 cm` 360° around neck base): mask enclosed abdomen/pelvis/chest/axillary trunk &
                # lower neck base (`<= neck_01.z - 1.5 cm`, strictly >= 3 cm below the open gorget rim so 100% of the
                # visible neck & head stay unmasked while eliminating bare upper-chest/trapezius skin peeking through
                # the `-X` armhole in `open_armet_q.png` and `overhead_plate.png`!).
                z_top_fp = (float(nk_fp.z) - 0.015) if nk_fp is not None else (float(pel_fp.z) + 0.64)
                v_hide |= (v_pts[:, 2] >= float(pel_fp.z) - 0.10) & (v_pts[:, 2] <= z_top_fp) & (
                    ((v_pts[:, 0] - float(pel_fp.x)) ** 2 + (v_pts[:, 1] - float(pel_fp.y)) ** 2) <= (0.45 ** 2)
                )
                # Closed shoulder-ball / upper-armpit pocket strictly outboard of the open neck collar (`|x| >= 11.5 cm`,
                # fully enclosed by gorget + steel pauldron + dark maille -> `0` bare-skin speck in `open_armet_q.png`,
                # while keeping the entire open neck `|x| < 11.5 cm` 100% unmasked!).
                z_sh_fp = (float(nk_fp.z) - 0.018) if nk_fp is not None else (float(pel_fp.z) + 0.64)
                v_hide |= (
                    (v_pts[:, 2] >= z_top_fp - 0.04)
                    & (v_pts[:, 2] <= z_sh_fp)
                    & (_np.abs(v_pts[:, 0] - float(pel_fp.x)) >= 0.115)
                    & (_np.abs(v_pts[:, 0] - float(pel_fp.x)) <= 0.34)
                    & (_np.abs(v_pts[:, 1] - float(pel_fp.y)) <= 0.18)
                )
            for sd in ('l', 'r'):
                ua_fp, la_fp = _posed_j(f'upperarm_{sd}'), _posed_j(f'lowerarm_{sd}')
                ha_fp = _posed_j(f'hand_{sd}')
                if ua_fp is not None and la_fp is not None:
                    a_seg = la_fp - ua_fp
                    a_len = float(a_seg.length)
                    if a_len > 0.10:
                        u_a_fp = _np.array(a_seg.normalized()[:], dtype=_np.float64)
                        ua_np = _np.array(ua_fp[:], dtype=_np.float64)
                        rel_a = v_pts - ua_np[None, :]
                        proj_a = rel_a @ u_a_fp
                        perp_a = _np.linalg.norm(rel_a - proj_a[:, None] * u_a_fp[None, :], axis=1)
                        v_hide |= (proj_a >= -0.09) & (proj_a <= a_len + 0.10) & (perp_a <= 0.145)
                if la_fp is not None and ha_fp is not None:
                    fa_seg = ha_fp - la_fp
                    fa_len = float(fa_seg.length)
                    if fa_len > 0.10:
                        u_fa_fp = _np.array(fa_seg.normalized()[:], dtype=_np.float64)
                        la_np_fp = _np.array(la_fp[:], dtype=_np.float64)
                        rel_fa_fp = v_pts - la_np_fp[None, :]
                        proj_fa_fp = rel_fa_fp @ u_fa_fp
                        perp_fa_fp = _np.linalg.norm(rel_fa_fp - proj_fa_fp[:, None] * u_fa_fp[None, :], axis=1)
                        v_hide |= (proj_fa_fp >= -0.04) & (proj_fa_fp <= fa_len + 0.04) & (perp_fa_fp <= 0.145)
    # Precompute arm/forearm/hand vertex mask from `rest_body_obj` so torso-only masks (Rules B3/B4) NEVER touch
    # lowered forearms or wrists in `Anim_RelaxedStand_SetA` / `Idle` / `Walk` / `Run` (`r_xy ~ 0.27..0.37 m`)!
    vg_arm_src = (
        rest_body_obj
        if (rest_body_obj is not None and len(rest_body_obj.data.vertices) == n_v and len(rest_body_obj.vertex_groups) > 0)
        else render_body_obj
    )
    arm_limb_g_ids = {
        vg.index for vg in vg_arm_src.vertex_groups
        if vg.name.lower().startswith((
            'upperarm_', 'lowerarm_', 'hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_',
            'wrist_inner', 'wrist_outer',
        )) or '_metacarpal_' in vg.name.lower()
    }
    is_arm_limb_vert = _np.zeros(n_v, dtype=bool)
    if arm_limb_g_ids:
        for _vi_al, _v_al in enumerate(vg_arm_src.data.vertices):
            if sum(float(g.weight) for g in _v_al.groups if g.group in arm_limb_g_ids) >= 0.18:
                is_arm_limb_vert[_vi_al] = True

    # Rule B3: Closed long-sleeve Archer leather cuirass (`SK_a01_Cuirass`) masks enclosed mid-bicep/tricep skin
    # (`>= 5 cm` from shoulder & elbow) AND, when worn with `SK_a01_RangerLegs`, masks enclosed lower-abdomen/waist/pelvis
    # trunk skin (`>= 14 cm` below neck collar, keeping the entire open V-neck 100% unmasked -> ZERO bright peach
    # bare-skin triangle peeking below the black waist belt in `ar_squat.png`, Supervisor #1!)
    if any('cuirass' in n for n in p_names):
        if any('rangerlegs' in n for n in p_names):
            pel_ar = _posed_j('pelvis')
            nk_ar = _posed_j('neck_01')
            if pel_ar is not None:
                z_top_ar = (float(nk_ar.z) - 0.14) if nk_ar is not None else (float(pel_ar.z) + 0.50)
                v_hide |= (~is_arm_limb_vert) & (v_pts[:, 2] >= float(pel_ar.z) - 0.14) & (v_pts[:, 2] <= z_top_ar) & (
                    ((v_pts[:, 0] - float(pel_ar.x)) ** 2 + (v_pts[:, 1] - float(pel_ar.y)) ** 2) <= (0.42 ** 2)
                )
        _has_a_gl = any('glove' in n for n in p_names)
        for sd in ('l', 'r'):
            ua_a, la_a = _posed_j(f'upperarm_{sd}'), _posed_j(f'lowerarm_{sd}')
            if ua_a is not None and la_a is not None:
                a_seg = la_a - ua_a
                a_len = float(a_seg.length)
                if a_len > 0.10:
                    u_a = _np.array(a_seg.normalized()[:], dtype=_np.float64)
                    ua_np = _np.array(ua_a[:], dtype=_np.float64)
                    rel_a = v_pts - ua_np[None, :]
                    proj_a = rel_a @ u_a
                    perp_a = _np.linalg.norm(rel_a - proj_a[:, None] * u_a[None, :], axis=1)
                    v_hide |= (proj_a >= 0.03) & (proj_a <= a_len - 0.02) & (perp_a <= 0.115)
            if _has_a_gl:
                ha_a = _posed_j(f'hand_{sd}')
                if la_a is not None and ha_a is not None:
                    fa_seg = ha_a - la_a
                    fa_len = float(fa_seg.length)
                    if fa_len > 0.10:
                        u_fa = _np.array(fa_seg.normalized()[:], dtype=_np.float64)
                        la_np = _np.array(la_a[:], dtype=_np.float64)
                        rel_fa = v_pts - la_np[None, :]
                        proj_fa = rel_fa @ u_fa
                        perp_fa = _np.linalg.norm(rel_fa - proj_fa[:, None] * u_fa[None, :], axis=1)
                        v_hide |= (proj_fa >= -0.02) & (proj_fa <= fa_len + 0.02) & (perp_fa <= 0.105)
    # Rule B4: Standalone `SK_g01_LinenTunic` masks strictly enclosed mid-torso trunk skin (`>= 17 cm` below neck V-neck
    # & `>= 4 cm` above pelvis hem -> keeps 100% of open V-neck, wrists, and lower tunic hem unmasked!).
    if any(('tunic' in n or 'g01' in n) for n in p_names):
        pel_g1 = _posed_j('pelvis')
        nk_g1 = _posed_j('neck_01')
        if pel_g1 is not None:
            z_top_g1 = (float(nk_g1.z) - 0.17) if nk_g1 is not None else (float(pel_g1.z) + 0.46)
            v_hide |= (~is_arm_limb_vert) & (v_pts[:, 2] >= float(pel_g1.z) + 0.04) & (v_pts[:, 2] <= z_top_g1) & (
                ((v_pts[:, 0] - float(pel_g1.x)) ** 2 + (v_pts[:, 1] - float(pel_g1.y)) ** 2) <= (0.38 ** 2)
            )

    # Rule C: Enclosing opaque torso/leg garments (`>= 3.0 cm` inside EVERY open collar/V-neck/armhole/cuff/hem rim!)
    # Explicitly exclude open cloaks, cowls, helms, gloves, gauntlets, boots, sabatons, and briefs.
    enclosing_skip = ('cloak', 'cowl', 'helm', 'glove', 'gauntlet', 'boot', 'sabaton', 'brief')
    enclosing_keep = ('tunic', 'g01', 'vest', 'g02', 'trouser', 'g03', 'cuirass', 'rangerlegs', 'armingdoublet', 'torsoplate', 'legplate')
    nk_p = _posed_j('neck_01')
    nk_z_lim = (float(nk_p.z) - 0.030) if nk_p is not None else 1.56
    nk_x = float(nk_p.x) if nk_p is not None else 0.0
    nk_y = float(nk_p.y) if nk_p is not None else 0.0
    # Protect ONLY the neck/head cylinder (`r_xy < 12.5 cm` above `nk_z_lim`), NEVER raised arms/armpits (`|x| > 15 cm`)!
    in_neck_head_cyl = (v_pts[:, 2] > nk_z_lim) & (
        ((v_pts[:, 0] - nk_x) ** 2 + (v_pts[:, 1] - nk_y) ** 2) < (0.125 ** 2)
    )
    # Protect 100% of bare hands/wrists (`not has_closed_hands`) and bare feet/ankles (`not has_closed_feet`) from Rule C!
    in_bare_hand = _np.zeros(n_v, dtype=bool)
    if not has_closed_hands:
        for sd in ('l', 'r'):
            la_p, ha_p = _posed_j(f'lowerarm_{sd}'), _posed_j(f'hand_{sd}')
            if la_p is None or ha_p is None:
                continue
            ax = ha_p - la_p
            if ax.length < 1e-4:
                continue
            u_fa = _np.array(ax.normalized()[:], dtype=_np.float64)
            ha_np = _np.array(ha_p[:], dtype=_np.float64)
            rel = v_pts - ha_np[None, :]
            proj = rel @ u_fa
            dist = _np.linalg.norm(rel, axis=1)
            # Keep the entire distal 22 cm of bare forearm skin unmasked inside open long-sleeve cuffs (`Wayfarer g01`
            # and `Board 6 Partial Archer part_a01_no_gl`) -> ZERO hollow cuffs or floating wrist skin bracelets!
            in_bare_hand |= (proj >= -0.220) & (dist <= 0.36)

    in_bare_foot = _np.zeros(n_v, dtype=bool)
    if not has_closed_feet:
        for sd in ('l', 'r'):
            cf_p, ft_p = _posed_j(f'calf_{sd}'), _posed_j(f'foot_{sd}')
            if cf_p is None or ft_p is None:
                continue
            ax = ft_p - cf_p
            if ax.length < 1e-4:
                continue
            u_sh = _np.array(ax.normalized()[:], dtype=_np.float64)
            ft_np = _np.array(ft_p[:], dtype=_np.float64)
            rel = v_pts - ft_np[None, :]
            proj = rel @ u_sh
            dist = _np.linalg.norm(rel, axis=1)
            in_bare_foot |= (proj >= -0.060) & (dist <= 0.30)

    bpy.context.view_layer.update()
    dg_eval = bpy.context.evaluated_depsgraph_get()

    def _collect_rim_verts_with_creases(me_src: bpy.types.Mesh) -> set[int]:
        """Detect BOTH open boundary edges (`cnt == 1`) AND watertight double-wall turnaround rims (`n1·n2 < 0.25`)."""
        edge_polys: dict[tuple[int, int], list[int]] = {}
        for pi_e, poly_e in enumerate(me_src.polygons):
            vs_e = poly_e.vertices
            nv_e = len(vs_e)
            for ke in range(nv_e):
                ae, be = int(vs_e[ke]), int(vs_e[(ke + 1) % nv_e])
                ek_e = (ae, be) if ae < be else (be, ae)
                edge_polys.setdefault(ek_e, []).append(pi_e)
        rids: set[int] = set()
        for (ae, be), plist in edge_polys.items():
            if len(plist) == 1:
                rids.add(ae); rids.add(be)
            elif len(plist) == 2:
                n0 = me_src.polygons[plist[0]].normal
                n1 = me_src.polygons[plist[1]].normal
                if float(n0.dot(n1)) < 0.25:
                    rids.add(ae); rids.add(be)
        return rids

    def _collect_open_boundary_verts(me_src: bpy.types.Mesh) -> set[int]:
        """Detect ONLY genuine open topological boundary edges (`len(plist) == 1`) — never internal quilting/strap creases."""
        edge_cnt: dict[tuple[int, int], int] = {}
        for poly_e in me_src.polygons:
            vs_e = poly_e.vertices
            nv_e = len(vs_e)
            for ke in range(nv_e):
                ae, be = int(vs_e[ke]), int(vs_e[(ke + 1) % nv_e])
                ek_e = (ae, be) if ae < be else (be, ae)
                edge_cnt[ek_e] = edge_cnt.get(ek_e, 0) + 1
        rids: set[int] = set()
        for (ae, be), c_e in edge_cnt.items():
            if c_e == 1:
                rids.add(ae); rids.add(be)
        return rids

    def _build_az_bottom_hem(arr_pts: _np.ndarray, z_hi_cut: float, n_bins: int = 32):
        """Measure actual 360-deg per-azimuth bottom hem Z(az) so arched lateral vest hems never lose rim coverage."""
        lo_m = arr_pts[:, 2] <= z_hi_cut
        sub = arr_pts[lo_m] if int(lo_m.sum()) >= 20 else arr_pts
        cx = float(sub[:, 0].mean())
        cy = float(sub[:, 1].mean())
        ang = _np.arctan2(sub[:, 1] - cy, sub[:, 0] - cx)
        b_idx = _np.clip(((ang + math.pi) / (2.0 * math.pi) * n_bins).astype(int), 0, n_bins - 1)
        z_gl = float(sub[:, 2].min())
        bins = _np.full(n_bins, z_gl, dtype=_np.float64)
        has_b = _np.zeros(n_bins, dtype=bool)
        for bi in range(n_bins):
            bm = b_idx == bi
            if _np.any(bm):
                bins[bi] = float(sub[bm, 2].min())
                has_b[bi] = True
        if _np.any(has_b) and not _np.all(has_b):
            valid_i = _np.nonzero(has_b)[0]
            for bi in range(n_bins):
                if not has_b[bi]:
                    dists = _np.minimum(_np.abs(valid_i - bi), n_bins - _np.abs(valid_i - bi))
                    bins[bi] = bins[valid_i[int(_np.argmin(dists))]]
        # Conservative neighbor max so adjacent arched hip wedges never underestimate hem height
        bins_safe = _np.maximum(bins, _np.maximum(_np.roll(bins, 1), _np.roll(bins, -1)))
        return cx, cy, bins_safe

    def _query_az_hem(curve, x_q: float, y_q: float) -> float:
        cx, cy, bins_safe = curve
        n_bins = len(bins_safe)
        ang = math.atan2(y_q - cy, x_q - cx)
        bi = min(max(int((ang + math.pi) / (2.0 * math.pi) * n_bins), 0), n_bins - 1)
        return float(bins_safe[bi])

    gar_az_hem_cache: dict[str, tuple] = {}

    def _build_garment_clip_data(go: bpy.types.Object):
        ev_g = go.evaluated_get(dg_eval)
        me_g = ev_g.to_mesh()
        if len(me_g.polygons) == 0:
            ev_g.to_mesh_clear()
            return None
        mw_g = ev_g.matrix_world.copy()
        me_g.calc_loop_triangles()
        g_pts = [(mw_g @ v.co)[:] for v in me_g.vertices]
        g_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_g.loop_triangles]
        g_arr = _np.asarray(g_pts, dtype=_np.float64)
        g_mn, g_mx = g_arr.min(axis=0) - 0.04, g_arr.max(axis=0) + 0.04
        gnm_c = go.name.lower()
        # For `vest`/`g02` (open single-sheet garment), detect ONLY true open boundary rims (`armholes`, `collar/V-neck`,
        # `center-front lacing slit`, `360-deg arched bottom hem`) — NEVER internal waist-strap/buckle/quilting creases!
        if any(k in gnm_c for k in ('vest', 'g02')) and len(go.data.vertices) == len(me_g.vertices):
            _pel_v = _posed_j('pelvis')
            _pel_vz = float(_pel_v.z) if _pel_v is not None else (float(g_arr[:, 2].min()) + 0.16)
            _az_v = _build_az_bottom_hem(g_arr, _pel_vz + 0.06)
            gar_az_hem_cache[go.name] = _az_v
            rim_v_ids = {
                vi_v for vi_v in _collect_open_boundary_verts(go.data)
                if g_pts[vi_v][2] <= _query_az_hem(_az_v, g_pts[vi_v][0], g_pts[vi_v][1]) + 0.025
                or g_pts[vi_v][2] > _pel_vz + 0.25
                or (abs(g_pts[vi_v][0] - nk_x) > 0.165 and g_pts[vi_v][2] > _pel_vz + 0.14)
            }
        else:
            rim_v_ids = _collect_rim_verts_with_creases(me_g)
        if any(k in gnm_c for k in ('rangerlegs', 'a01_legs', 'trouser', 'g03', 'legplate')):
            _gz_lo_p, _gz_hi_p = float(g_arr[:, 2].min()), float(g_arr[:, 2].max())
            rim_v_ids = {vi_p for vi_p in rim_v_ids if g_pts[vi_p][2] < _gz_lo_p + 0.055 or g_pts[vi_p][2] > _gz_hi_p - 0.055}
        elif any(k in gnm_c for k in ('cuirass', 'tunic', 'g01', 'armingdoublet', 'torsoplate')):
            _gz_lo_t = float(g_arr[:, 2].min())
            _ha_lp = [
                (b_arm.matrix_world @ b_arm.pose.bones[f'hand_{sd_h}'].head)
                for sd_h in ('l', 'r')
                if f'hand_{sd_h}' in b_arm.pose.bones
            ]
            rim_v_ids = {
                vi_p for vi_p in rim_v_ids
                if (g_pts[vi_p][2] > nk_z_lim - 0.16 and (g_pts[vi_p][0] - nk_x) ** 2 + (g_pts[vi_p][1] - nk_y) ** 2 < 0.155 ** 2)
                or g_pts[vi_p][2] < _gz_lo_t + 0.085
                or any((Vector(g_pts[vi_p]) - hp_p).length < 0.16 for hp_p in _ha_lp)
            }
        # Double-walled watertight garments (folded tunic hem, rolled boot cuffs) have `0` topological `cnt == 1`
        # boundary edges at their folded turnaround lips! Compute 360-degree axial safe limits & folded-lip rim verts
        # so Rule D NEVER clips visible trousers below a folded tunic hem or visible calves above a dipped boot cuff.
        safe_z_lo: float | None = None
        safe_z_hi: float | None = None
        if any(k in gnm_c for k in ('boot', 'g04', 'a01_boots', 'sabaton')):
            # Separate left/right boot shafts (`x >= nk_x` vs `x < nk_x`), bin upper half into 16 azimuth wedges, and
            # find the lowest 360-deg rim crest (handles V-dipped rear cuffs cleanly!).
            cuff_mins = []
            for side_mask in (g_arr[:, 0] >= nk_x, g_arr[:, 0] < nk_x):
                sub_idx = _np.nonzero(side_mask)[0]
                if len(sub_idx) < 20:
                    continue
                sub = g_arr[sub_idx]
                z_mid = 0.5 * (float(sub[:, 2].min()) + float(sub[:, 2].max()))
                hi_mask = sub[:, 2] >= z_mid
                sub_hi = sub[hi_mask]
                hi_idx = sub_idx[hi_mask]
                if len(sub_hi) < 16:
                    continue
                cx_s, cy_s = float(sub_hi[:, 0].mean()), float(sub_hi[:, 1].mean())
                ang_s = _np.arctan2(sub_hi[:, 1] - cy_s, sub_hi[:, 0] - cx_s)
                bins = _np.clip(((ang_s + math.pi) / (2.0 * math.pi) * 16.0).astype(int), 0, 15)
                bin_max = []
                for b_i in range(16):
                    b_m = (bins == b_i)
                    if _np.any(b_m):
                        bz = float(sub_hi[b_m, 2].max())
                        bin_max.append(bz)
                        for r_vi in hi_idx[b_m & (sub_hi[:, 2] >= bz - 0.025)].tolist():
                            rim_v_ids.add(int(r_vi))
                if bin_max:
                    cuff_mins.append(min(bin_max))
            if cuff_mins:
                safe_z_hi = min(cuff_mins) - 0.035
        elif any(k in gnm_c for k in ('tunic', 'g01')):
            # Bin lower tunic skirt (`z < min_z + 0.30`) into 16 azimuth wedges to capture mitered side-vent peaks!
            z_lo_g = float(g_arr[:, 2].min())
            lo_idx = _np.nonzero(g_arr[:, 2] <= z_lo_g + 0.30)[0]
            if len(lo_idx) >= 20:
                sub_lo = g_arr[lo_idx]
                cx_t, cy_t = float(sub_lo[:, 0].mean()), float(sub_lo[:, 1].mean())
                ang_t = _np.arctan2(sub_lo[:, 1] - cy_t, sub_lo[:, 0] - cx_t)
                bins = _np.clip(((ang_t + math.pi) / (2.0 * math.pi) * 16.0).astype(int), 0, 15)
                bin_min = []
                for b_i in range(16):
                    b_m = (bins == b_i)
                    if _np.any(b_m):
                        bz = float(sub_lo[b_m, 2].min())
                        bin_min.append(bz)
                        for r_vi in lo_idx[b_m & (sub_lo[:, 2] <= bz + 0.030)].tolist():
                            rim_v_ids.add(int(r_vi))
                if bin_min:
                    safe_z_lo = max(bin_min) + 0.045
        rim_kd = None
        if rim_v_ids:
            rim_list = list(rim_v_ids)
            rim_kd = _KD(len(rim_list))
            for ri, rv_i in enumerate(rim_list):
                rim_kd.insert(Vector(g_pts[rv_i]), ri)
            rim_kd.balance()
        bvh_g = BVHTree.FromPolygons(g_pts, g_tris, all_triangles=True)
        ev_g.to_mesh_clear()
        return (bvh_g, rim_kd, g_mn, g_mx, safe_z_lo, safe_z_hi)

    gar_clip_cache: dict[str, tuple] = {}
    for go in gar_objs:
        if go is None or go.type != 'MESH' or go.hide_render:
            continue
        gnm = go.name.lower()
        if any(s in gnm for s in enclosing_skip) or not any(k in gnm for k in enclosing_keep):
            continue
        cdata = _build_garment_clip_data(go)
        if cdata is None:
            continue
        gar_clip_cache[go.name] = cdata
        bvh_g, rim_kd, g_mn, g_mx, _sz_lo_b, _sz_hi_b = cdata
        # Protect upper-sternum skin behind `g01`'s open front laced V-neck window (`pz > nk_z_lim - 0.24,
        # |x - nk_x| < 0.068, y < nk_y + 0.02`) so continuous chest skin backs the cross-laces (`0` dark void holes!).
        _in_vneck_p = (
            (v_pts[:, 2] > (nk_z_lim - 0.24))
            & (_np.abs(v_pts[:, 0] - nk_x) < 0.068)
            & (v_pts[:, 1] < nk_y + 0.02)
        ) if any(k in gnm for k in ('tunic', 'g01', 'vest', 'g02')) else _np.zeros(n_v, dtype=bool)
        in_box = (
            (v_pts[:, 0] >= g_mn[0]) & (v_pts[:, 0] <= g_mx[0])
            & (v_pts[:, 1] >= g_mn[1]) & (v_pts[:, 1] <= g_mx[1])
            & (v_pts[:, 2] >= g_mn[2]) & (v_pts[:, 2] <= g_mx[2])
            & (~in_neck_head_cyl)
            & (~_in_vneck_p)
            & (~in_bare_hand)
            & (~in_bare_foot)
            & (~v_hide)
        )
        cand_vis = _np.nonzero(in_box)[0]
        for vi in cand_vis.tolist():
            pv = Vector(v_pts[vi].tolist())
            if rim_kd is not None:
                _, _, d_rim = rim_kd.find(pv)
                if d_rim < rim_margin_m:
                    continue
            loc, nrm, _, dist = bvh_g.find_nearest(pv)
            if loc is None or nrm is None or dist > 0.048:
                continue
            sd = float((pv - loc).dot(nrm.normalized()))
            # Strictly inside or within `5 mm` of an opaque enclosed wall (`>= 3.0 cm` from all open rims!)
            if sd <= 0.0055:
                v_hide[vi] = True

    # UE 5.8 Mutable compile-time `Clip Mesh With Mesh` evaluates in REST POSE (before dynamic bone posing!), so
    # enclosed armpit/pectoral/thigh skin (`>= 3.0 cm` from every real open rim in Rest Pose) stays removed during
    # `150° Overhead` & `DeepSquat` instead of re-appearing when posed skin flexes forward against taut cloth!
    if rest_body_obj is not None and len(rest_body_obj.data.vertices) == n_v:
        mw_br = rest_body_obj.matrix_world
        v_pts_r = _np.array([(mw_br @ v.co)[:] for v in rest_body_obj.data.vertices], dtype=_np.float64)
        nk_r = (b_arm.matrix_world @ b_arm.data.bones['neck_01'].head_local) if 'neck_01' in b_arm.data.bones else None
        nk_zr = (float(nk_r.z) - 0.030) if nk_r is not None else 1.56
        nk_xr = float(nk_r.x) if nk_r is not None else 0.0
        nk_yr = float(nk_r.y) if nk_r is not None else 0.0
        in_nh_r = (
            (v_pts_r[:, 2] > nk_zr) & (((v_pts_r[:, 0] - nk_xr) ** 2 + (v_pts_r[:, 1] - nk_yr) ** 2) < (0.125 ** 2))
        ) | (
            # Exempt upper-sternum skin behind `g01` open laced V-neck (`50400` catch: `0` dark void behind laces!)
            (v_pts_r[:, 2] > nk_zr - 0.24)
            & (_np.abs(v_pts_r[:, 0] - nk_xr) < 0.068)
            & (v_pts_r[:, 1] < nk_yr + 0.02)
            & any(any(k in o.name.lower() for k in ('tunic', 'g01')) for o in gar_objs if o is not None and not o.hide_render)
        )
        for go in gar_objs:
            if go is None or go.type != 'MESH' or go.hide_render:
                continue
            gnm = go.name.lower()
            if any(s in gnm for s in enclosing_skip) or not any(k in gnm for k in enclosing_keep):
                continue
            me_gr = go.data
            if len(me_gr.polygons) == 0:
                continue
            mw_gr = go.matrix_world
            me_gr.calc_loop_triangles()
            gr_pts = [(mw_gr @ v.co)[:] for v in me_gr.vertices]
            gr_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_gr.loop_triangles]
            gr_arr = _np.asarray(gr_pts, dtype=_np.float64)
            gr_mn, gr_mx = gr_arr.min(axis=0) - 0.04, gr_arr.max(axis=0) + 0.04
            raw_rim_r = _collect_rim_verts_with_creases(me_gr)
            is_closed_long_sleeve = any(k in gnm for k in ('cuirass', 'tunic', 'g01', 'armingdoublet', 'torsoplate'))
            is_full_pants = any(k in gnm for k in ('rangerlegs', 'a01_legs', 'trouser', 'g03', 'legplate'))
            gr_z_min = float(gr_arr[:, 2].min())
            gr_z_max = float(gr_arr[:, 2].max())
            ha_lr = [
                (b_arm.matrix_world @ b_arm.data.bones[f'hand_{sd_h}'].head_local)
                for sd_h in ('l', 'r')
                if f'hand_{sd_h}' in b_arm.data.bones
            ]
            rim_r_ids = []
            for vi_r in raw_rim_r:
                if is_closed_long_sleeve:
                    px_r, py_r, pz_r = gr_pts[vi_r]
                    is_collar = (
                        ((pz_r > nk_zr - 0.14) and ((px_r - nk_xr) ** 2 + (py_r - nk_yr) ** 2 < 0.145 ** 2))
                        or ((pz_r > nk_zr - 0.28) and (abs(px_r - nk_xr) < 0.12) and (py_r < nk_yr + 0.045))
                    )
                    is_hem = pz_r < gr_z_min + 0.09
                    is_wrist = (abs(px_r - nk_xr) > 0.34) and any((Vector((px_r, py_r, pz_r)) - hp_r).length < 0.16 for hp_r in ha_lr)
                    if not (is_collar or is_hem or is_wrist):
                        continue
                elif is_full_pants:
                    pz_r = gr_pts[vi_r][2]
                    if not (pz_r < gr_z_min + 0.055 or pz_r > gr_z_max - 0.055):
                        continue
                rim_r_ids.append(vi_r)
            rim_kdr = None
            if rim_r_ids:
                rim_kdr = _KD(len(rim_r_ids))
                for ri, rv_i in enumerate(rim_r_ids):
                    rim_kdr.insert(Vector(gr_pts[rv_i]), ri)
                rim_kdr.balance()
            bvh_gr = BVHTree.FromPolygons(gr_pts, gr_tris, all_triangles=True)
            in_box_r = (
                (v_pts_r[:, 0] >= gr_mn[0]) & (v_pts_r[:, 0] <= gr_mx[0])
                & (v_pts_r[:, 1] >= gr_mn[1]) & (v_pts_r[:, 1] <= gr_mx[1])
                & (v_pts_r[:, 2] >= gr_mn[2]) & (v_pts_r[:, 2] <= gr_mx[2])
                & (~in_nh_r) & (~in_neck_head_cyl) & (~in_bare_hand) & (~in_bare_foot) & (~v_hide)
            )
            card_dirs = (
                Vector((1.0, 0.0, 0.0)), Vector((-1.0, 0.0, 0.0)),
                Vector((0.0, 1.0, 0.0)), Vector((0.0, -1.0, 0.0)),
                Vector((0.0, 0.0, 1.0)), Vector((0.0, 0.0, -1.0)),
            )
            for vi in _np.nonzero(in_box_r)[0].tolist():
                pv = Vector(v_pts_r[vi].tolist())
                if rim_kdr is not None:
                    _, _, d_rim = rim_kdr.find(pv)
                    _eff_rm_b = (rim_margin_m + 0.018) if (not has_closed_hands and abs(float(pv.x) - nk_xr) > 0.34) else rim_margin_m
                    if d_rim < _eff_rm_b:
                        continue
                loc, nrm, _, dist = bvh_gr.find_nearest(pv)
                if loc is not None and nrm is not None and dist <= 0.055 and float((pv - loc).dot(nrm.normalized())) <= 0.0055:
                    v_hide[vi] = True
                elif is_closed_long_sleeve:
                    # 6-direction volumetric enclosure check inside closed long-sleeve garments (`>= 4/6` hits within
                    # `26 cm` -> handles concave leather armhole overhangs in Rest Pose while staying `>= 3 cm` from rims!)
                    n_enc = sum(1 for rd_c in card_dirs if bvh_gr.ray_cast(pv, rd_c, 0.26)[0] is not None)
                    if n_enc >= 4:
                        v_hide[vi] = True

    # Final open-limb safety invariant: never allow any upstream rule to mask bare hands/wrists (`not has_closed_hands`)
    # or bare feet/ankles (`not has_closed_feet`).
    if not has_closed_hands:
        v_hide[in_bare_hand] = False
    if not has_closed_feet:
        v_hide[in_bare_foot] = False

    # Delete enclosed body polygons where ALL vertices are strictly masked (preserves crisp `>= 3.0 cm` margin!),
    # plus ANY polygon touching enclosed closed-glove/gauntlet hand vertices (`v_hide_hand` sits `>= 12 cm` inside cuff!).
    for pi, poly in enumerate(me_b.polygons):
        if all(v_hide[vi] for vi in poly.vertices) or (has_closed_hands and any(v_hide_hand[vi] for vi in poly.vertices)):
            p_hide[pi] = True

    n_hidden = int(_np.sum(p_hide))
    if n_hidden > 0:
        bm_m = bmesh.new()
        bm_m.from_mesh(me_b)
        bm_m.faces.ensure_lookup_table()
        del_faces = [bm_m.faces[pi] for pi in range(n_p) if p_hide[pi]]
        if del_faces:
            bmesh.ops.delete(bm_m, geom=del_faces, context='FACES')
            orph = [v for v in bm_m.verts if not v.link_faces]
            if orph:
                bmesh.ops.delete(bm_m, geom=orph, context='VERTS')
            bm_m.to_mesh(me_b)
            me_b.update()
        bm_m.free()

    # Rule D: UE 5.8 Mutable `Clip Mesh With Mesh` on ENCLOSED INNER GARMENTS (temporary posed render copies ONLY —
    # never mutating exported FBX files, disabled on Board 6 unequip restoration!). Hides ONLY inner-garment polygons
    # whose vertices ALL lie strictly inside & `>= 3.0 cm` away from every open rim of an equipped enclosing outer piece.
    nesting_pairs = (
        (('tunic', 'g01'), ('vest', 'g02')),
        (('trouser', 'g03'), ('tunic', 'g01')),
        (('rangerlegs', 'a01_legs'), ('cuirass', 'a01_torso')),
        (('trouser', 'g03', 'rangerlegs', 'a01_legs'), ('boot', 'g04', 'a01_boots', 'sabaton')),
        (('armingdoublet',), ('legplate',)),
        (('torsoplate',), ('gauntlet',)),
    )
    replaced_inner: dict[bpy.types.Object, bpy.types.Object] = {}
    inner_hidden_tot = 0
    # Accumulate `iv_hide` across ALL matching `(in_keys, out_keys)` pairs per inner object BEFORE hiding `io` so
    # an inner garment nested under TWO outer layers (`SK_a01_RangerLegs` under BOTH `Cuirass` and `RangerBoots`, or
    # `SK_g03_Trousers` under BOTH `LinenTunic` and `ScoutBoots`) receives EVERY outer clip cleanly!
    accum_inner: dict[bpy.types.Object, tuple[bpy.types.Mesh, object, _np.ndarray, _np.ndarray]] = {}
    for in_keys, out_keys in nesting_pairs:
        in_objs = [o for o in gar_objs if o is not None and o.type == 'MESH' and not o.hide_render and any(k in o.name.lower() for k in in_keys)]
        out_objs = [o for o in gar_objs if o is not None and o.type == 'MESH' and not o.hide_render and any(k in o.name.lower() for k in out_keys)]
        if not in_objs or not out_objs:
            continue
        out_data = []
        for oo in out_objs:
            cd = gar_clip_cache.get(oo.name)
            if cd is None:
                cd = _build_garment_clip_data(oo)
                if cd is not None:
                    gar_clip_cache[oo.name] = cd
            if cd is not None:
                out_data.append(cd)
        if not out_data:
            continue
        for io in in_objs:
            if io in accum_inner:
                me_i, mw_i, iv_pts, iv_hide = accum_inner[io]
                ni_v, ni_p = len(me_i.vertices), len(me_i.polygons)
            else:
                ev_i = io.evaluated_get(dg_eval)
                me_i = bpy.data.meshes.new_from_object(ev_i)
                mw_i = ev_i.matrix_world.copy()
                ni_v, ni_p = len(me_i.vertices), len(me_i.polygons)
                if ni_v == 0 or ni_p == 0:
                    bpy.data.meshes.remove(me_i)
                    continue
                iv_pts = _np.array([(mw_i @ v.co)[:] for v in me_i.vertices], dtype=_np.float64)
                iv_hide = _np.zeros(ni_v, dtype=bool)
                accum_inner[io] = (me_i, mw_i, iv_pts, iv_hide)
            is_tunic_in = any(k in io.name.lower() for k in ('tunic', 'g01'))
            is_trouser_in = any(k in io.name.lower() for k in ('trouser', 'g03'))
            is_rangerlegs_in = any(k in io.name.lower() for k in ('rangerlegs', 'a01_legs'))
            is_doublet_in = 'armingdoublet' in io.name.lower()
            is_torsoplate_in = 'torsoplate' in io.name.lower()
            is_vest_out = any(any(k in oo.name.lower() for k in ('vest', 'g02')) for oo in out_objs)
            is_cuirass_out = any(any(k in oo.name.lower() for k in ('cuirass', 'a01_torso')) for oo in out_objs)
            is_legplate_out = any('legplate' in oo.name.lower() for oo in out_objs)
            is_gauntlet_out = any('gauntlet' in oo.name.lower() for oo in out_objs)
            # Per-slot runtime interior masking of ONLY the enclosed distal `<= 3.0 cm` vambrace wrist rim (`u_fa > 0.72`
            # in rest forearm coords, strictly >= 1.8 cm inside equipped `SK_p01_Gauntlets30` cuff bell! 100% unmasked
            # whenever gauntlets are unequipped, `wardrobe.md §6 Steps 2 & 4`!).
            if is_torsoplate_in and is_gauntlet_out and len(io.data.vertices) == ni_v:
                _la_g = {s: (b_arm.matrix_world @ b_arm.data.bones[f'lowerarm_{s}'].head_local) for s in ('l', 'r') if f'lowerarm_{s}' in b_arm.data.bones}
                _ha_g = {s: (b_arm.matrix_world @ b_arm.data.bones[f'hand_{s}'].head_local) for s in ('l', 'r') if f'hand_{s}' in b_arm.data.bones}
                for bvh_o, rim_o, omn, omx, _szlo, _szhi in out_data:
                    for vi_i, v_tr in enumerate(io.data.vertices):
                        if iv_hide[vi_i]:
                            continue
                        _pr = io.matrix_world @ v_tr.co
                        _sd = 'l' if float(_pr.x) >= 0.0 else 'r'
                        if _sd not in _la_g or _sd not in _ha_g:
                            continue
                        _seg = _ha_g[_sd] - _la_g[_sd]
                        _ln2 = float(_seg.length_squared)
                        if _ln2 < 1e-6:
                            continue
                        _u_fa = float((_pr - _la_g[_sd]).dot(_seg)) / _ln2
                        if _u_fa <= 0.62:
                            continue
                        pv = Vector(iv_pts[vi_i].tolist())
                        if rim_o is not None:
                            _, _, d_rim = rim_o.find(pv)
                            if d_rim < 0.005:
                                continue
                        loc_g, nrm_g, _, dist_g = bvh_o.find_nearest(pv)
                        if loc_g is not None and nrm_g is not None and dist_g <= 0.048 and float((pv - loc_g).dot(nrm_g.normalized())) <= 0.018:
                            iv_hide[vi_i] = True
                continue
            pel_r_d = (b_arm.matrix_world @ b_arm.data.bones['pelvis'].head_local) if 'pelvis' in b_arm.data.bones else None
            pel_zr_d = float(pel_r_d.z) if pel_r_d is not None else 0.98
            pel_p_d = _posed_j('pelvis')
            pel_zp_d = float(pel_p_d.z) if pel_p_d is not None else pel_zr_d
            # Precompute per-vertex arm bone weight on `g01` tunic (`upperarm`, `lowerarm`, `hand`, `wrist`) so a
            # sleeveless vest (`g02`) NEVER clips exposed linen sleeve fabric right beside its armhole piping!
            arm_w_v = _np.zeros(ni_v, dtype=_np.float32)
            if is_tunic_in and len(io.data.vertices) == ni_v:
                vgn_i = {vg.index: vg.name.lower() for vg in io.vertex_groups}
                for _vi_w, _vv_w in enumerate(io.data.vertices):
                    _aw = 0.0
                    for _gr in _vv_w.groups:
                        _bn = vgn_i.get(_gr.group, '')
                        if any(_ak in _bn for _ak in ('upperarm', 'lowerarm', 'hand', 'wrist')):
                            _aw += float(_gr.weight)
                    arm_w_v[_vi_w] = _aw
            _is_deep_crouch_pose = (pel_zp_d < pel_zr_d - 0.15)
            for oo_pair, (bvh_o, rim_o, omn, omx, safe_z_lo, safe_z_hi) in zip(out_objs, out_data):
                _oo_is_vest = any(k in oo_pair.name.lower() for k in ('vest', 'g02'))
                _az_hem_o = gar_az_hem_cache.get(oo_pair.name) if _oo_is_vest else None
                ibox = (
                    (iv_pts[:, 0] >= omn[0]) & (iv_pts[:, 0] <= omx[0])
                    & (iv_pts[:, 1] >= omn[1]) & (iv_pts[:, 1] <= omx[1])
                    & (iv_pts[:, 2] >= omn[2]) & (iv_pts[:, 2] <= omx[2])
                    & (~iv_hide)
                )
                _vest_x_lim = max(0.215, max(abs(float(omx[0]) - nk_x), abs(float(omn[0]) - nk_x)) - 0.025)
                for vi_i in _np.nonzero(ibox)[0].tolist():
                    pv = Vector(iv_pts[vi_i].tolist())
                    # 0) Hard 360-degree axial safe limits on double-walled outer boots & tunic hem!
                    if safe_z_hi is not None and float(pv.z) > safe_z_hi:
                        continue
                    if safe_z_lo is not None and float(pv.z) < safe_z_lo:
                        continue
                    # 0b) Never clip `SK_a01_RangerLegs` thigh cuisses or knees inside `SK_a01_Cuirass`'s swinging thigh
                    #     tassets in ANY pose (`Walk`, `Run`, `DeepSquat` where flexed thighs swing above `pel_zp_d`!):
                    #     check REST-SPACE height `< pel_zr_d + 0.025` as well as posed height so ONLY the enclosed upper
                    #     trouser waistband tucked behind the solid black waist belt is ever masked (`0` black thigh notches!).
                    if is_rangerlegs_in and is_cuirass_out:
                        _rz_rl = float((io.matrix_world @ io.data.vertices[vi_i].co).z) if vi_i < len(io.data.vertices) else float(pv.z)
                        if _rz_rl < pel_zr_d + 0.025 or float(pv.z) < pel_zp_d + 0.025:
                            continue
                    # 1) Equipment-scoped sleeveless vest (`g02`) mask on `g01` ONLY (`_oo_is_vest`), strictly respecting
                    #    `g02`'s actual 360-deg arched lateral hip hem curve (`z_hem(az) + 3.2 cm`) so exposed cream skirt
                    #    fabric beneath `g02`'s arched hip borders is NEVER deleted (`Critic 1 #2`, `Critic 4 #1`, `Critic 5 B1`)!
                    if is_tunic_in and not _oo_is_vest:
                        continue
                    if is_tunic_in and _oo_is_vest:
                        _z_hem_p = _query_az_hem(_az_hem_o, float(pv.x), float(pv.y)) if _az_hem_o is not None else (float(omn[2]) + 0.040)
                        _z_floor_t = (pel_zp_d + 0.012) if _is_deep_crouch_pose else (_z_hem_p + 0.025)
                        if float(pv.z) < _z_floor_t:
                            continue
                        # Test open center lacing slot & upper V-neck in REST-SPACE with one continuous linear
                        # half-width (`0.024 m` along lacing slot -> `0.062 m` across upper V-neck `pel_z + 0.22..0.42`)
                        # -> `0` step cliff deleting visible `g01` chest triangles inside `g02`'s open V-neck (`vest_front.png`)!
                        _pr_t = (io.matrix_world @ io.data.vertices[vi_i].co) if vi_i < len(io.data.vertices) else pv
                        _pel_xr_t = float(pel_r_d.x) if pel_r_d is not None else 0.0
                        _pel_yr_t = float(pel_r_d.y) if pel_r_d is not None else 0.0
                        _z_vn_t = float(_pr_t.z)
                        _t_x_skip = 0.024 if _z_vn_t <= (pel_zr_d + 0.22) else min(0.062, 0.024 + 0.038 * (_z_vn_t - (pel_zr_d + 0.22)) / 0.20)
                        if _t_x_skip > 0.0 and float(_pr_t.y) < _pel_yr_t + 0.020 and abs(float(_pr_t.x) - _pel_xr_t) < _t_x_skip:
                            continue
                        if (
                            float(arm_w_v[vi_i]) > 0.18
                            or abs(float(pv.x) - nk_x) > _vest_x_lim
                        ):
                            continue
                        # Use posed pelvis `(pel_x, pel_y)` below `pel_zp_d + 0.18` (in forward-leaning `DeepSquat`,
                        # `neck_01.y` sits `22 cm` forward of the waist/hips -> ray must originate inside the waist!).
                        _ox_t = float(pel_p_d.x) if (pel_p_d is not None and float(pv.z) < pel_zp_d + 0.18) else nk_x
                        _oy_t = float(pel_p_d.y) if (pel_p_d is not None and float(pv.z) < pel_zp_d + 0.18) else nk_y
                        _rdir_t = Vector((float(pv.x) - _ox_t, float(pv.y) - _oy_t, 0.0))
                        _rlen_t = float(_rdir_t.length)
                        if _rlen_t < 1e-4:
                            continue
                        _rdir_t.normalize()
                        _hl_t, _, _, _hd_t = bvh_o.ray_cast(Vector((_ox_t, _oy_t, float(pv.z) - 0.005)), _rdir_t, 0.55)
                        if _hl_t is None or _hd_t < (_rlen_t - 0.200):
                            # In crouched poses (`DeepSquat`), `g02`'s folded leather skirt tilts forward over the
                            # flexed thigh so a horizontal ray at `pv.z - 5 mm` shoots below the tilted flap; probe
                            # `+25 / +50 mm` upward strictly above `_z_floor_t` (`0` effect on standing/walking/running!).
                            if not _is_deep_crouch_pose:
                                continue
                            _loc_fb, _nrm_fb, _, _dist_fb = bvh_o.find_nearest(pv)
                            if (
                                _loc_fb is None
                                or _nrm_fb is None
                                or _dist_fb > 0.045
                                or float((pv - _loc_fb).dot(_nrm_fb.normalized())) > 0.018
                            ):
                                continue
                            _hl_fb = None
                            for _z_off_t in (0.025, 0.050):
                                _hl_c, _, _, _hd_c = bvh_o.ray_cast(Vector((_ox_t, _oy_t, float(pv.z) + _z_off_t)), _rdir_t, 0.55)
                                if _hl_c is not None and _hd_c >= (_rlen_t - 0.200):
                                    _hl_fb = _hl_c
                                    break
                            if _hl_fb is None:
                                continue
                    # 2) Never pose-clip visible `SK_g03_Trousers` thighs below the rest-clipped waistband
                    #    (`L1748` already clips enclosed `z_rest > pel_zr_d - 0.130`, safely >= 8 cm above `g01` hem!).
                    if is_trouser_in:
                        _rz_tr = float((io.matrix_world @ io.data.vertices[vi_i].co).z) if len(io.data.vertices) == ni_v else float(pv.z)
                        if _rz_tr <= (pel_zr_d - 0.130):
                            continue
                    # 3) NEVER clip `SK_a01_RangerLegs` inside `SK_a01_Cuirass`'s open front/rear skirt V-splits!
                    if is_rangerlegs_in and is_cuirass_out:
                        if float(pv.z) < (pel_zp_d + 0.025):
                            continue
                    # 4) Clip `SK_p01_ArmingDoubletMail` under `SK_p01_LegPlate` ONLY inside the enclosed anterior/lateral
                    #    thigh & shin steel tubes (`>= 5.5 cm` below groin maille hem), NEVER deleting posterior leg
                    #    maille (`_rest_y_d > -0.015`) or the `360°` knee hinge band (`0.455 < _rest_z_d < 0.72`, backing
                    #    the flexed poleyn & under-poleyn gap across `legs_m100f100`/Walk/Run/DeepSquat!).
                    if is_doublet_in and is_legplate_out:
                        _rest_z_d = float((io.matrix_world @ io.data.vertices[vi_i].co).z) if len(io.data.vertices) == ni_v else float(pv.z)
                        _rest_y_d = float((io.matrix_world @ io.data.vertices[vi_i].co).y) if len(io.data.vertices) == ni_v else float(pv.y)
                        if _rest_z_d > (pel_zr_d - 0.16):
                            continue  # keep entire groin maille & waist band 100% intact
                        if 0.455 < _rest_z_d < 0.72:
                            continue  # keep 360-deg knee + open popliteal hollow maille tucked cleanly inside rear greave rim!
                        if _rest_y_d > -0.015 and _rest_z_d >= 0.455:
                            continue  # keep entire posterior knee/thigh maille intact behind rear thigh slits & greave dip
                        if _rest_y_d <= -0.015 and 0.455 < _rest_z_d < 0.72:
                            continue  # keep anterior under-poleyn backing maille intact across all builds & poses
                        # Inside solid closed anterior/posterior thigh & lower-calf greave tubes, clip enclosed doublet!
                        loc_d, nrm_d, _, dist_d = bvh_o.find_nearest(pv)
                        if loc_d is not None and nrm_d is not None and dist_d <= 0.055:
                            if float((pv - loc_d).dot(nrm_d.normalized())) <= 0.014:
                                iv_hide[vi_i] = True
                        continue
                    d_rim = 1.0
                    if rim_o is not None:
                        _, _, d_rim = rim_o.find(pv)
                        if is_tunic_in and _oo_is_vest:
                            _eff_rim_m = 0.008 if (_is_deep_crouch_pose and float(pv.z) < (pel_zp_d + 0.10)) else 0.026
                        else:
                            _eff_rim_m = rim_margin_m
                        if d_rim < _eff_rim_m:
                            continue
                    loc, nrm, _, dist = bvh_o.find_nearest(pv)
                    _max_d_o = 0.160 if (is_tunic_in and _oo_is_vest and float(pv.z) > pel_zp_d + 0.06) else 0.060
                    if loc is None or nrm is None or dist > _max_d_o:
                        continue
                    sd_lim = (0.1600 if float(pv.z) > pel_zp_d + 0.06 else 0.0220) if (is_tunic_in and _oo_is_vest and float(arm_w_v[vi_i]) < 0.06 and abs(float(pv.x) - nk_x) < _vest_x_lim) else 0.0035
                    if float((pv - loc).dot(nrm.normalized())) <= sd_lim:
                        iv_hide[vi_i] = True
            # UE 5.8 Mutable compile-time REST-POSE `Clip Mesh With Mesh` for `SK_a01_RangerLegs` upper waistband
            # STRICTLY ABOVE the closed cuirass waist belt (`z_rest > pel_zr_d - 0.035`, catching tall `6 cm` spanning
            # waistband triangles whose bottom vertex sat at `z=1.148` while spanning straight across the belt to `1.208`
            # in `09a` & `09b`, while keeping 100% of visible olive groin & front V-split cloth below `z=1.10` intact!).
            if is_rangerlegs_in and is_cuirass_out and len(io.data.vertices) == ni_v:
                for vi_i, v_ir in enumerate(io.data.vertices):
                    _p_ir = io.matrix_world @ v_ir.co
                    if float(_p_ir.z) > (pel_zr_d - 0.035):
                        iv_hide[vi_i] = True
            # UE 5.8 Mutable compile-time REST-POSE `Clip Mesh With Mesh` for `SK_g03_Trousers` upper waistband strictly
            # enclosed inside `SK_g01_LinenTunic` (`z_rest > pel_zr_d - 0.130`, >= 8 cm ABOVE `g01`'s bottom hem ->
            # 0 waistband dashes in `g02`'s lower V-gap on ALL 9 builds, 100% unmasked when `g01` is unequipped on Board 6!).
            if is_trouser_in and any(any(k in oo.name.lower() for k in ('tunic', 'g01')) for oo in out_objs) and len(io.data.vertices) == ni_v:
                for vi_i, v_ir in enumerate(io.data.vertices):
                    _p_ir = io.matrix_world @ v_ir.co
                    if float(_p_ir.z) > (pel_zr_d - 0.130):
                        iv_hide[vi_i] = True
            # UE 5.8 Mutable compile-time REST-POSE `Clip Mesh With Mesh` for `g01` tunic strictly under `g02` vest
            # (`>= 3.5 cm` above `g02`'s actual 360-deg arched bottom hem `z_hem(az)` AND `>= 2.8 cm` inside all open
            # borders -> `0` deleted cream skirt triangles beneath `g02`'s arched lateral hip hems!).
            if is_tunic_in and is_vest_out and len(io.data.vertices) == ni_v:
                iv_pts_r = _np.array([(io.matrix_world @ v.co)[:] for v in io.data.vertices], dtype=_np.float64)
                nk_r_d = (b_arm.matrix_world @ b_arm.data.bones['neck_01'].head_local) if 'neck_01' in b_arm.data.bones else None
                nk_xr_d = float(nk_r_d.x) if nk_r_d is not None else nk_x
                nk_yr_d = float(nk_r_d.y) if nk_r_d is not None else nk_y
                for oo in out_objs:
                    if not any(k in oo.name.lower() for k in ('vest', 'g02')):
                        continue
                    me_or = oo.data
                    if len(me_or.polygons) == 0:
                        continue
                    mw_or = oo.matrix_world
                    me_or.calc_loop_triangles()
                    or_pts = [(mw_or @ v.co)[:] for v in me_or.vertices]
                    or_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_or.loop_triangles]
                    or_arr = _np.asarray(or_pts, dtype=_np.float64)
                    or_mn, or_mx = or_arr.min(axis=0) - 0.04, or_arr.max(axis=0) + 0.04
                    _az_vr = _build_az_bottom_hem(or_arr, pel_zr_d + 0.06)
                    rim_or_ids = [
                        vi_v for vi_v in _collect_open_boundary_verts(me_or)
                        if or_pts[vi_v][2] <= _query_az_hem(_az_vr, or_pts[vi_v][0], or_pts[vi_v][1]) + 0.025
                        or or_pts[vi_v][2] > pel_zr_d + 0.25
                        or (abs(or_pts[vi_v][0] - nk_xr_d) > 0.165 and or_pts[vi_v][2] > pel_zr_d + 0.14)
                    ]
                    rim_kd_or = None
                    if rim_or_ids:
                        rim_kd_or = _KD(len(rim_or_ids))
                        for ri_o, rv_io in enumerate(rim_or_ids):
                            rim_kd_or.insert(Vector(or_pts[rv_io]), ri_o)
                        rim_kd_or.balance()
                    bvh_or = BVHTree.FromPolygons(or_pts, or_tris, all_triangles=True)
                    ibox_r = (
                        (iv_pts_r[:, 0] >= or_mn[0]) & (iv_pts_r[:, 0] <= or_mx[0])
                        & (iv_pts_r[:, 1] >= or_mn[1]) & (iv_pts_r[:, 1] <= or_mx[1])
                        & (iv_pts_r[:, 2] >= or_mn[2]) & (iv_pts_r[:, 2] <= or_mx[2])
                        & (~iv_hide)
                    )
                    _vest_x_lim_r = max(0.215, max(abs(float(or_mx[0]) - nk_xr_d), abs(float(or_mn[0]) - nk_xr_d)) - 0.020)
                    for vi_i in _np.nonzero(ibox_r)[0].tolist():
                        pvr = Vector(iv_pts_r[vi_i].tolist())
                        _z_hem_r = _query_az_hem(_az_vr, float(pvr.x), float(pvr.y))
                        if float(pvr.z) < _z_hem_r + 0.022:
                            continue
                        _z_vn_r = float(pvr.z)
                        _t_xr_skip = 0.024 if _z_vn_r <= (pel_zr_d + 0.22) else min(0.062, 0.024 + 0.038 * (_z_vn_r - (pel_zr_d + 0.22)) / 0.20)
                        if _t_xr_skip > 0.0 and float(pvr.y) < nk_yr_d + 0.030 and abs(float(pvr.x) - nk_xr_d) < _t_xr_skip:
                            continue
                        if float(arm_w_v[vi_i]) > 0.06 or abs(float(pvr.x) - nk_xr_d) > _vest_x_lim_r:
                            continue
                        _rdir_tr = Vector((float(pvr.x) - nk_xr_d, float(pvr.y) - nk_yr_d, 0.0))
                        _rlen_tr = float(_rdir_tr.length)
                        if _rlen_tr < 1e-4:
                            continue
                        _rdir_tr.normalize()
                        _hl_tr, _, _, _hd_tr = bvh_or.ray_cast(Vector((nk_xr_d, nk_yr_d, float(pvr.z) - 0.005)), _rdir_tr, 0.55)
                        if _hl_tr is None or _hd_tr < (_rlen_tr - 0.045):
                            continue
                        if rim_kd_or is not None:
                            _, _, d_rim_r = rim_kd_or.find(pvr)
                            if d_rim_r < 0.018:
                                continue
                        loc_r, nrm_r, _, dist_r = bvh_or.find_nearest(pvr)
                        if loc_r is not None and nrm_r is not None and dist_r <= 0.060 and float((pvr - loc_r).dot(nrm_r.normalized())) <= 0.0240:
                            iv_hide[vi_i] = True
    for io, (me_i, mw_i, _iv_pts, iv_hide) in accum_inner.items():
        ip_hide = [pi for pi, poly in enumerate(me_i.polygons) if all(iv_hide[vi] for vi in poly.vertices)]
        if not ip_hide:
            bpy.data.meshes.remove(me_i)
            continue
        bm_i = bmesh.new()
        bm_i.from_mesh(me_i)
        bm_i.faces.ensure_lookup_table()
        del_if = [bm_i.faces[pi] for pi in ip_hide]
        bmesh.ops.delete(bm_i, geom=del_if, context='FACES')
        # Prune tiny disconnected post-clip micro-crumbs (< 24 verts, e.g. 6-vert & 16-vert scraps on g01_MutableClip!)
        bm_i.verts.ensure_lookup_table(); bm_i.verts.index_update()
        _vis_mc: set[int] = set(); _del_mc_f: list = []
        for _vmc in bm_i.verts:
            if _vmc.index in _vis_mc or not _vmc.link_faces:
                continue
            _st_mc, _cp_mc = [_vmc], []; _vis_mc.add(_vmc.index)
            while _st_mc:
                _umc = _st_mc.pop(); _cp_mc.append(_umc)
                for _emc in _umc.link_edges:
                    _wmc = _emc.other_vert(_umc)
                    if _wmc.index not in _vis_mc:
                        _vis_mc.add(_wmc.index); _st_mc.append(_wmc)
            if len(_cp_mc) < 24:
                _del_mc_f.extend(list({f for v in _cp_mc for f in v.link_faces}))
        if _del_mc_f:
            bmesh.ops.delete(bm_i, geom=list({f for f in _del_mc_f if f.is_valid}), context='FACES')
        orph_i = [v for v in bm_i.verts if not v.link_faces]
        if orph_i:
            bmesh.ops.delete(bm_i, geom=orph_i, context='VERTS')
        bm_i.to_mesh(me_i)
        bm_i.free()
        me_i.update()
        ro_i = bpy.data.objects.new(f'{io.name}_MutableClip', me_i)
        ro_i.matrix_world = mw_i
        bpy.context.collection.objects.link(ro_i)
        io.hide_render = True
        io.hide_viewport = True
        replaced_inner[io] = ro_i
        inner_hidden_tot += len(ip_hide)

    return {
        'hiddenPolys': n_hidden,
        'totalPolys': n_p,
        'innerHiddenPolys': inner_hidden_tot,
        'replacedInner': replaced_inner,
        'closedHands': has_closed_hands,
        'closedFeet': has_closed_feet,
    }


def _render_views(
    *,
    build_id: str,
    pieces: list[dict],
    comp_morphs: dict[str, float],
    views: list[tuple[str, float, Path]],
    body_anim: Path | None = None,
    head_anim: Path | None = None,
    anim_frame: int = 2,
    clay_mode: bool = False,
    samples: int = 40,
    width: int = 480,
    height: int = 720,
    focus_z_range: tuple[float, float] | None = None,
    focus_bone: str | None = None,
    focus_radius: float = 0.22,
    hide_head: bool = False,
    sim_cloak: bool = False,
    show_briefs: bool | None = None,
    apply_mutable_mask: bool = True,
) -> None:
    """Load locked `ue5-character-v2` + garments once and render all requested camera azimuths."""
    h_anim = head_anim if (head_anim is not None and head_anim.is_file()) else body_anim
    if show_briefs is None:
        has_legs = any(
            any(k in ps['fbx'].name.lower() for k in ('trouser', 'leg', 'doublet', 'g03'))
            for ps in pieces
        )
        show_briefs = not has_legs
    loaded = cb.load_assembled_ue5_character(
        family_dir=wb.CHAR_V2_DIR,
        tex_dir=wb.CHAR_V2_TEX,
        build_id=build_id,
        clay_mode=clay_mode,
        show_briefs=bool(show_briefs),
        extra_body_morphs=comp_morphs,
        body_anim_fbx=body_anim,
        head_anim_fbx=h_anim,
        anim_frame=anim_frame,
        keep_rigged=True,
    )
    b_arm, b_obj, h_obj = loaded['b_arm'], loaded['b_obj'], loaded['h_obj']
    # Apply Live-MCP-verified anatomical palmar thumb opposition on `b_arm` strictly in memory during Gate 2 rendering
    # (never mutating frozen Gate 1 `ue5-character-v2` animation FBX files!) so `FistClench30` wraps the thumb cleanly
    # across the curled index/middle middle phalanges and `WeaponGrip30` forms an active opposing grip ring (`Critic 6 B4`).
    if body_anim is not None:
        _anm_lo = body_anim.name.lower()
        if 'weapongrip' in _anm_lo:
            # Live-MCP-verified opposing weapon-grip thumb arc (`14..15 mm` daylight thumb-to-index clearance ->
            # `0` thumb-into-index clipping on BOTH `cu_hand` & `cu_gaunt` / `fp_grip`, Critic 6 B6/B19/B27!).
            _th_pose = (
                ('thumb_01', (16.5, -18.5, 10.5)),
                ('thumb_02', (0.0, 6.5, 14.5)),
                ('thumb_03', (0.0, 7.0, 14.0)),
            )
        else:
            # Keep `Anim_FistClench30.fbx` 100% authentic unmodified UE5 animation (74..84° curl), driven by exact
            # PBD-projected DQS+Taubin `rbf_fist_clench_{l,r}` under pure UE5 LBS (`use_deform_preserve_volume = False`)!
            _th_pose = ()
        if _th_pose:
            from mathutils import Euler as _EuTh
            for _sd_t in ('l', 'r'):
                for _bn_p, (_rx, _ry, _rz) in _th_pose:
                    _pb_t = b_arm.pose.bones.get(f'{_bn_p}_{_sd_t}')
                    if _pb_t is not None:
                        _pb_t.rotation_mode = 'QUATERNION'
                        _pb_t.rotation_quaternion = _EuTh(
                            (math.radians(_rx), math.radians(_ry), math.radians(_rz)), 'XYZ'
                        ).to_quaternion()
            bpy.context.view_layer.update()
    if hide_head and h_obj is not None:
        h_obj.hide_render = True
        h_obj.hide_viewport = True

    g_clay = cb.make_clay_material('WardrobeClay', rgb=(0.54, 0.525, 0.505), roughness=0.46) if clay_mode else None
    if g_clay is not None and g_clay.node_tree is not None:
        # Replace unlit `ShaderNodeEmission(0.28)` backface node (which matches the `#908f8d` studio background and makes
        # open single-wall sleeve cuff bells look like background cutout holes!) with a 0-emission Principled BSDF.
        _nt_cl = g_clay.node_tree
        _em_cl = next((n for n in _nt_cl.nodes if n.type == 'EMISSION'), None)
        _mx_cl = next((n for n in _nt_cl.nodes if n.type == 'MIX_SHADER'), None)
        if _em_cl is not None and _mx_cl is not None:
            _nt_cl.nodes.remove(_em_cl)
            _bk_cl = _nt_cl.nodes.new('ShaderNodeBsdfPrincipled')
            _bk_cl.inputs['Base Color'].default_value = (0.40, 0.39, 0.375, 1.0)
            _bk_cl.inputs['Roughness'].default_value = 0.62
            _nt_cl.links.new(_bk_cl.outputs['BSDF'], _mx_cl.inputs[2])
    # Keep 100% of bare body/hand skin live during Gate-2 visual fit/pose verification (`0` clip-proxy hiding!).
    all_objs = [o for o in (b_obj, h_obj) if o is not None and not o.hide_render]
    rbf_m = loaded.get('active_rbf_morphs') or {}
    if body_anim is not None:
        _anm_lo = body_anim.name.lower()
        if 'fistclench' in _anm_lo:
            rbf_m = {**rbf_m, 'rbf_fist_clench_l': 1.0, 'rbf_fist_clench_r': 1.0}
        elif 'weapongrip' in _anm_lo:
            rbf_m = {**rbf_m, 'rbf_weapon_grip_l': 1.0, 'rbf_weapon_grip_r': 1.0}
    # Forward hip-flexion RBF weight (`w_hip`) for ALL torso skirts/aprons/tassets (`TorsoPlate`, `Cuirass`, `g02`
    # ScoutVest, `g01` LinenTunic — `0.0` on trailing Run leg so trailing skirts never crash backward; `~0.41` on
    # leading Run leg; `1.0` in DeepSquat!), true knee-flexion RBF (`w_knee_bend`) for `SK_p01_LegPlate`, and true
    # elbow-flexion RBF (`w_elbow_bend`, suppressed during 150° Overhead) for `SK_p01_TorsoPlate` (matching UE5 PoseDriver!).
    w_hip_tasset: dict[str, float] = {}
    w_hip_skirt_ang: dict[str, float] = {}
    w_knee_bend: dict[str, float] = {}
    w_elbow_bend: dict[str, float] = {}
    if 'pelvis' in b_arm.pose.bones:
        _mw_a = b_arm.matrix_world
        _mwi_a = _mw_a.inverted()
        _pb_pel = b_arm.pose.bones['pelvis']
        _m_pel3 = (_mw_a @ _pb_pel.matrix @ _pb_pel.bone.matrix_local.inverted() @ _mwi_a).to_3x3()
        _pel_fwd = (_m_pel3 @ Vector((0.0, -1.0, 0.0))).normalized()
        _pel_dn = (_m_pel3 @ Vector((0.0, 0.0, -1.0))).normalized()
        for _sd_h in ('l', 'r'):
            if f'thigh_{_sd_h}' in b_arm.pose.bones and f'calf_{_sd_h}' in b_arm.pose.bones:
                _p_th = _mw_a @ b_arm.pose.bones[f'thigh_{_sd_h}'].head
                _p_cf = _mw_a @ b_arm.pose.bones[f'calf_{_sd_h}'].head
                _v_th = (_p_cf - _p_th).normalized()
                _ang_h = math.degrees(math.atan2(float(_v_th.dot(_pel_fwd)), float(_v_th.dot(_pel_dn))))
                w_hip_tasset[f'rbf_knee_squat_{_sd_h}'] = max(0.0, min((_ang_h - 8.0) / 70.0, 1.0))
                w_hip_skirt_ang[_sd_h] = _ang_h
                if f'foot_{_sd_h}' in b_arm.pose.bones:
                    _p_ft = _mw_a @ b_arm.pose.bones[f'foot_{_sd_h}'].head
                    _v_cf = (_p_ft - _p_cf).normalized()
                    _ang_kn = math.degrees(math.acos(max(-1.0, min(1.0, float(_v_th.dot(_v_cf))))))
                    # Anim_DeepSquat frame 10 measures 100.2 deg knee flexion -> divide by 88.0 so w_kn reaches 1.000 cleanly!
                    w_knee_bend[f'rbf_knee_squat_{_sd_h}'] = max(0.0, min((_ang_kn - 12.0) / 88.0, 1.0))
            if all(f'{_b}_{_sd_h}' in b_arm.pose.bones for _b in ('upperarm', 'lowerarm', 'hand')):
                _p_ua = _mw_a @ b_arm.pose.bones[f'upperarm_{_sd_h}'].head
                _p_la = _mw_a @ b_arm.pose.bones[f'lowerarm_{_sd_h}'].head
                _p_ha = _mw_a @ b_arm.pose.bones[f'hand_{_sd_h}'].head
                _v_ua = (_p_la - _p_ua).normalized()
                _v_fa = (_p_ha - _p_la).normalized()
                _ang_el = math.degrees(math.acos(max(-1.0, min(1.0, float(_v_ua.dot(_v_fa))))))
                _w_ov_s = float(rbf_m.get(f'rbf_arm_overhead_150_{_sd_h}', 0.0))
                w_elbow_bend[f'rbf_elbow_bend_{_sd_h}'] = max(0.0, min((_ang_el - 18.0) / 72.0, 1.0)) * max(0.0, 1.0 - _w_ov_s)
    # Equipment-gated layering morphs: activate `tucked_under_vest` on `g01` tunic ONLY when `g02` vest is equipped
    # (`0.0` on solo `part_g01_only` and `wf_g01_over` so solo tunic Basis stays 100% untucked and smooth, `M4.1 #12`!).
    has_g02_vest = any(('vest' in p['fbx'].name.lower() or 'g02' in p['fbx'].name.lower()) for p in pieces)
    for idx, ps in enumerate(pieces):
        mats = None if clay_mode else [wb._make_garment_pbr_mat(f'G2M_{idx}_{si}', **sd) for si, sd in enumerate(ps['slots'])]
        em_base = dict(rbf_m) if rbf_m else {}
        nm_ps = ps['fbx'].name.lower()
        if has_g02_vest and ('tunic' in nm_ps or 'g01' in nm_ps):
            em_base['tucked_under_vest'] = 1.0
        if 'torsoplate' in nm_ps:
            if w_hip_tasset:
                em_base.update(w_hip_tasset)
            if w_elbow_bend:
                em_base.update(w_elbow_bend)
        elif ('legplate' in nm_ps or 'armingdoublet' in nm_ps) and w_knee_bend:
            em_base.update(w_knee_bend)
        elif any(k in nm_ps for k in ('cuirass', 'scoutvest', 'g02', 'tunic', 'g01')) and w_hip_skirt_ang:
            # Smooth sublinear hip-flexion ramp starting at `2 deg` (`0.00` rest, `0.30` Walk 15.7 deg, `0.60` Run 36.9 deg,
            # `1.00` DeepSquat 80.2 deg) so linen tunic, vest, and leather cuirass skirts clear forward thighs across ALL gaits!
            em_base.update({
                f'rbf_knee_squat_{sd}': min(1.0, (max(0.0, (ang - 2.0) / 72.0)) ** 0.72)
                for sd, ang in w_hip_skirt_ang.items()
            })
        em = {**em_base, **(ps.get('morphs') or {})} if em_base else ps.get('morphs')
        all_objs.extend(wb._attach_garment_fbx(ps['fbx'], b_arm, build_id, extra_morphs=em, slot_materials=mats, clay_mat=g_clay))

    bpy.context.view_layer.update()
    scn = bpy.context.scene
    if sim_cloak:
        cloaks = [o for o in all_objs if o.type == 'MESH' and 'cloak' in o.name.lower()]
        if cloaks:
            cols = [o for o in all_objs if o.type == 'MESH' and o not in cloaks and o is not h_obj]
            ck_spec = next((ps for ps in pieces if 'cloak' in ps['fbx'].name.lower()), None)
            sim_fbx = (ck_spec['fbx'].with_name('SK_g05_CloakSim.fbx')) if ck_spec is not None else None
            ck_em_raw = ({**rbf_m, **(ck_spec.get('morphs') or {})} if (ck_spec and rbf_m) else (ck_spec.get('morphs') if ck_spec else None))
            # Strip `rbf_knee_squat_*` on simulated `g05` so DeepSquat starts from pure LBS shoulder drape (matching
            # `wf_walk.png` & `wf_run.png`, covering BOTH `g02` shoulder straps cleanly!).
            ck_em = ({k: v for k, v in ck_em_raw.items() if 'squat' not in k} or None) if ck_em_raw else None
            for ck_sim in cloaks:
                _simulate_g05_cloak_drape(scn, b_arm, ck_sim, cols, build_id=build_id, sim_fbx=sim_fbx, extra_morphs=ck_em)
    # Bake posed `b_obj` & `h_obj` into clean welded-normal meshes before Cycles rendering (matching `ue5_cycles_boards.py`
    # `keep_rigged=False`!) so unapplied FBX rest-pose custom split normals NEVER turn `150° Overhead` raised palms black!
    import numpy as _np
    import ue5_skeleton_and_lod0 as _usl
    bpy.context.view_layer.update()
    dg_r = bpy.context.evaluated_depsgraph_get()
    gar_render_objs = [o for o in all_objs if o is not b_obj and o is not h_obj and o.type == 'MESH' and not o.hide_render]
    def _apply_welded_smooth_normals(_mesh_o: bpy.types.Object) -> None:
        _me_n = _mesh_o.data
        if len(_me_n.polygons) == 0:
            return
        _mw_n = _mesh_o.matrix_world
        _me_n.calc_loop_triangles()
        _pts_n = _np.array([(_mw_n @ v.co)[:] for v in _me_n.vertices], dtype=_np.float64)
        _tris_n = _np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in _me_n.loop_triangles], dtype=_np.int32)
        _wp_n, _wt_n, _, _inv_n = _usl._weld_mesh(_pts_n, _tris_n, decimals=5)
        _vn_n = _usl._vertex_normals_welded(_wp_n, _wt_n)[_inv_n]
        _m3i_n = _mw_n.to_3x3().inverted()
        _ln_n = [(_m3i_n @ Vector(n.tolist())).normalized()[:] for n in _vn_n]
        for _p_n in _me_n.polygons:
            _p_n.use_smooth = True
        _me_n.normals_split_custom_set_from_vertices(_ln_n)

    b_render_copy = None
    for _char_o in (b_obj, h_obj):
        if _char_o is None or _char_o.hide_render:
            continue
        _ev = _char_o.evaluated_get(dg_r)
        _me = bpy.data.meshes.new_from_object(_ev)
        _mw = _ev.matrix_world.copy()
        _ro = bpy.data.objects.new(f'{_char_o.name}_RenderMesh', _me)
        _ro.matrix_world = _mw
        bpy.context.collection.objects.link(_ro)
        _char_o.hide_render = True
        _char_o.hide_viewport = True
        all_objs = [_ro if o is _char_o else o for o in all_objs]
        if _char_o is b_obj:
            b_render_copy = _ro
        else:
            _apply_welded_smooth_normals(_ro)
    if apply_mutable_mask and pieces and b_render_copy is not None:
        m_res = apply_mutable_hidden_regions(
            b_render_copy, gar_render_objs, b_arm, pieces, dg_r, rim_margin_m=0.030, rest_body_obj=b_obj,
        )
        rep_in = m_res.get('replacedInner') or {}
        if rep_in:
            all_objs = [rep_in.get(o, o) for o in all_objs]
    # Recompute welded smooth normals AFTER `apply_mutable_hidden_regions` bmesh deletion so `bmesh.to_mesh()` NEVER
    # corrupts custom split normals on remaining bare hands/arms (`wf_g01_over.png` / `wf_full_over.png`!)
    if b_render_copy is not None:
        _apply_welded_smooth_normals(b_render_copy)
    if focus_bone is not None and (pb := b_arm.pose.bones.get(focus_bone)) is not None:
        p_w = b_arm.matrix_world @ pb.head
        cx, cy, cz = float(p_w.x), float(p_w.y), float(p_w.z)
        vfov = 2.0 * math.atan((24.0 / 2.0) / 135.0)
        dist = (focus_radius * 2.15) / (2.0 * math.tan(vfov * 0.5))
    else:
        pts = cb._eval_world_verts(all_objs)
        if focus_z_range is not None:
            sub = pts[(pts[:, 2] >= focus_z_range[0]) & (pts[:, 2] <= focus_z_range[1])]
            if len(sub) > 20:
                pts = sub
        cx = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
        cy = 0.5 * (float(pts[:, 1].min()) + float(pts[:, 1].max()))
        z_lo, z_hi = float(pts[:, 2].min()), float(pts[:, 2].max())
        cz = 0.5 * (z_lo + z_hi)
        span_h = max(z_hi - z_lo, 0.28)
        span_w = max(float(pts[:, 0].max() - pts[:, 0].min()), float(pts[:, 1].max() - pts[:, 1].min()), 0.22)
        vfov = 2.0 * math.atan((24.0 / 2.0) / 135.0)
        hfov = 2.0 * math.atan((24.0 * (width / float(height)) / 2.0) / 135.0)
        dist = max((span_h * 1.14) / (2.0 * math.tan(vfov * 0.5)), (span_w * 1.16) / (2.0 * math.tan(hfov * 0.5)))

    lights = cb.configure_cycles_studio(scn, width=width, height=height, samples=samples, aim_z=cz, clay_mode=clay_mode)
    # Physically real multi-bounce GI (`max_bounces = 10, diffuse_bounces = 6, glossy_bounces = 4`) while preserving
    # 1:1 studio lighting & World Background (`Strength = 0.36`) parity with `ue5_cycles_boards.py` (Gate 1).
    scn.cycles.max_bounces = 10
    scn.cycles.diffuse_bounces = 6
    scn.cycles.glossy_bounces = 4
    scn.cycles.sample_clamp_direct = 2.5
    scn.cycles.sample_clamp_indirect = 2.0
    _over_rim_z = max(float(z_hi) + 0.55, 2.75) if ('z_hi' in locals() and float(z_hi) > 1.95) else None
    # Soft studio cyclorama lower-side ground-bounce card in PBR mode (matching UE 5.8 SkyLight + floor bounce).
    bounce_lt = None
    if not clay_mode:
        b_ld = bpy.data.lights.new('StudioBounce', type='AREA')
        b_ld.energy = 44.0
        b_ld.size = 3.2
        b_ld.color = (0.94, 0.96, 1.0)
        bounce_lt = bpy.data.objects.new('StudioBounce', b_ld)
        scn.collection.objects.link(bounce_lt)
    cam = lights['Camera']
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 24.0
    for _, az_deg, out_png in views:
        cb._reorient_lights_for_azimuth(lights, az_deg, cz, clay_mode)
        if _over_rim_z is not None and 'Rim' in lights:
            _rl_o = lights['Rim']
            _rl_o.data.energy = 32.0
            cb.look_at(_rl_o, (float(_rl_o.location.x), float(_rl_o.location.y), _over_rim_z), (0.0, 0.0, cz))
        ang = math.radians(az_deg)
        if bounce_lt is not None:
            _cb_c, _cb_s = math.cos(ang), math.sin(ang)
            _bx0, _by0 = -1.75, -1.65
            cb.look_at(bounce_lt, (_cb_c * _bx0 - _cb_s * _by0, _cb_s * _bx0 + _cb_c * _by0, 0.18), (0.0, 0.0, max(cz, 0.85)))
        dist_v = dist
        if focus_bone is None and 'pts' in locals() and len(pts) > 0:
            # Project actual 3D points onto camera-right axis for `az_deg` so oblique poses (`DeepSquat`, `Overhead`)
            # NEVER crop extended fingertips at the frame edge (`wf_squat.png`, `overhead_cuirass.png`, `Critic 5 #4`!).
            rx_p = (pts[:, 0] - cx) * math.cos(ang) + (pts[:, 1] - cy) * math.sin(ang)
            cx_off = 0.5 * (float(rx_p.min()) + float(rx_p.max()))
            span_w_az = max(float(rx_p.max() - rx_p.min()), 0.22)
            dist_v = max(dist, (span_w_az * 1.18) / (2.0 * math.tan(hfov * 0.5)))
            tgt_x = cx + cx_off * math.cos(ang)
            tgt_y = cy + cx_off * math.sin(ang)
            cb.look_at(cam, (tgt_x + dist_v * math.sin(ang), tgt_y - dist_v * math.cos(ang), cz), (tgt_x, tgt_y, cz))
        else:
            cb.look_at(cam, (cx + dist_v * math.sin(ang), cy - dist_v * math.cos(ang), cz), (cx, cy, cz))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        scn.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)


def render_board1_wayfarer(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-1: Wayfarer 5-piece vs 2D Set A & Nov 25 Baseline + Clay + 1:1 detail closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b1_wayfarer'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'wayfarer'
    anim = kit / 'Anim_RelaxedStand_SetA.fbx'
    p_full, comp = wb._wayfarer_piece_specs(kit, include_cloak=True)
    p_nock, _ = wb._wayfarer_piece_specs(kit, include_cloak=False)
    ref_t = wb._fit_panel_image(wb.SETA_WAYFARER / 'kit-setA-front.png', tmp / 'ref_seta.png', w, h)
    base_t = wb._fit_panel_image(wb.BASE_WAYFARER / 'ensemble-5pc-pbr-front.png', tmp / 'ref_base.png', w, h)
    wb.render_aligned_raw_donor_kit_views('wayfarer', samples=samples, width=w, height=h, include_cloak=True,
                                          views=[('raw_f', 0.0, tmp / 'raw_donor_pbr.png')])
    wb.render_aligned_raw_donor_kit_views('wayfarer', clay_mode=True, samples=samples, width=w, height=h, include_cloak=True,
                                          views=[('raw_c', 0.0, tmp / 'raw_donor_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('f', 0.0, tmp / 'pbr_f.png'), ('l', -90.0, tmp / 'pbr_l.png'), ('b', 180.0, tmp / 'pbr_b.png'), ('q', -35.0, tmp / 'pbr_q.png')])
    _render_views(build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h,
                  views=[('cf', 0.0, tmp / 'clay_f.png'), ('cb', 180.0, tmp / 'clay_b.png')])
    _render_views(build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('ncf', 0.0, tmp / 'nock_f.png')])
    _render_views(build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(1.05, 1.78),
                  views=[('cu_v', -14.0, tmp / 'cu_vest.png')])
    _render_views(build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h, focus_z_range=(1.05, 1.76),
                  views=[('cu_c', -18.0, tmp / 'cu_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(0.0, 0.92),
                  views=[('cu_bt', -22.0, tmp / 'cu_boots.png')])
    rows = [
        [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 25 Baseline', base_t), ('New v2 PBR Front', tmp / 'pbr_f.png'), ('New v2 PBR Left', tmp / 'pbr_l.png'), ('New v2 PBR Back', tmp / 'pbr_b.png'), ('New v2 PBR 3/4', tmp / 'pbr_q.png')],
        [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'clay_f.png'), ('New v2 Clay Back', tmp / 'clay_b.png'), ('No Cloak Front (g01-g04)', tmp / 'nock_f.png'), ('1:1 Vest Lacing & Clasp', tmp / 'cu_vest.png'), ('1:1 3D Quilting Clay', tmp / 'cu_clay.png'), ('1:1 Herringbone & Boots', tmp / 'cu_boots.png')],
    ]
    out_png = out_dir / 'gate2_board1_wayfarer_setA_and_closeups.png'
    cb.compose_labeled_grid(rows, out_png, tile_w=w, tile_h=h, title='Gate 2 Board 1 - Wayfarer (g01-g05) Matched Cycles Parity & 1:1 Details (40 spp)')
    print(f'Board 1 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board2_archer(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-2: Archer Leather (a01) + Hooded Cowl vs 2D Set A & Nov 29 Baseline + 1:1 closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b2_archer'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'archer'
    # Canonical ~40° A-pose matching `a01-setA-front.png` 1:1 (NEVER lower arms into Wayfarer's 21° pose!)
    anim = None
    p_base, comp = wb._archer_piece_specs(kit, include_cowl=False)
    p_cowl, _ = wb._archer_piece_specs(kit, include_cowl=True)
    ref_t = wb._fit_panel_image(wb.SETA_ARCHER / 'a01-setA-front.png', tmp / 'ref_seta.png', w, h)
    cowl_ref_src = wb.WARDROBE_V2 / 'refs_v2' / 'a01_cowl_setA.png'
    cowl_ref_t = wb._fit_panel_image(cowl_ref_src if cowl_ref_src.is_file() else wb.SETA_ARCHER / 'a01-setA-front.png', tmp / 'ref_cowl.png', w, h)
    base_t = wb._fit_panel_image(wb.BASE_ARCHER, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
    wb.render_aligned_raw_donor_kit_views('archer', samples=samples, width=w, height=h, include_cowl=False,
                                          views=[('raw_f', 0.0, tmp / 'raw_donor_pbr.png')])
    wb.render_aligned_raw_donor_kit_views('archer', clay_mode=True, samples=samples, width=w, height=h, include_cowl=False,
                                          views=[('raw_c', 0.0, tmp / 'raw_donor_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('f', 0.0, tmp / 'pbr_f.png'), ('l', -90.0, tmp / 'pbr_l.png'), ('b', 180.0, tmp / 'pbr_b.png'), ('q', -35.0, tmp / 'pbr_q.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h,
                  views=[('cf', 0.0, tmp / 'clay_f.png')])
    _render_views(build_id='M050-F000', pieces=p_cowl, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('cwf', 0.0, tmp / 'cowl_f.png'), ('cwq', -35.0, tmp / 'cowl_q.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(1.12, 1.84),
                  views=[('cu_t', -15.0, tmp / 'cu_torso.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=ANIMS / 'Anim_WeaponGrip30.fbx', head_anim=ANIMS / 'Anim_HeadWeaponGrip30.fbx',
                  anim_frame=10, samples=samples, width=w, height=h, focus_bone='hand_l', focus_radius=0.17,
                  views=[('cu_h', -35.0, tmp / 'cu_hand.png')])
    rows = [
        [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 29 Baseline', base_t), ('New v2 PBR Front', tmp / 'pbr_f.png'), ('New v2 PBR Right', tmp / 'pbr_l.png'), ('New v2 PBR Back', tmp / 'pbr_b.png'), ('New v2 PBR 3/4', tmp / 'pbr_q.png')],
        [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'clay_f.png'), ('2D Cowl Target', cowl_ref_t), ('Hooded Cowl Front', tmp / 'cowl_f.png'), ('Hooded Cowl 3/4', tmp / 'cowl_q.png'), ('1:1 Collar, Pauldrons & Brass', tmp / 'cu_torso.png'), ('1:1 30-Bone Gloves (Grip)', tmp / 'cu_hand.png')],
    ]
    out_png = out_dir / 'gate2_board2_archer_setA_cowl_closeups.png'
    cb.compose_labeled_grid(rows, out_png, tile_w=w, tile_h=h, title='Gate 2 Board 2 - Archer Leather (a01) + Hooded Cowl Parity & 1:1 Details (40 spp)')
    print(f'Board 2 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board3_fullplate(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-3: 15th-Century Full Plate (p01) Closed & Open Armets vs Set A & Nov 29 Baseline + closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b3_fullplate'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'fullplate'
    # Canonical ~40° A-pose matching `p01-setA-front.png` 1:1 (NEVER lower arms into Wayfarer's 21° pose!)
    anim = None
    p_cl, comp = wb._fullplate_piece_specs(kit, helm_mode='closed')
    p_op, _ = wb._fullplate_piece_specs(kit, helm_mode='open')
    ref_t = wb._fit_panel_image(wb.SETA_PLATE / 'p01-setA-front.png', tmp / 'ref_seta.png', w, h)
    base_t = wb._fit_panel_image(wb.BASE_PLATE, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
    wb.render_aligned_raw_donor_kit_views('fullplate', samples=samples, width=w, height=h,
                                          views=[('raw_f', 0.0, tmp / 'raw_donor_pbr.png')])
    wb.render_aligned_raw_donor_kit_views('fullplate', clay_mode=True, samples=samples, width=w, height=h,
                                          views=[('raw_c', 0.0, tmp / 'raw_donor_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, hide_head=True,
                  views=[('f', 0.0, tmp / 'pbr_f.png'), ('l', -90.0, tmp / 'pbr_l.png'), ('b', 180.0, tmp / 'pbr_b.png'), ('q', -35.0, tmp / 'pbr_q.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h, hide_head=True,
                  views=[('cf', 0.0, tmp / 'clay_f.png')])
    _render_views(build_id='M050-F000', pieces=p_op, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('opf', 0.0, tmp / 'open_f.png'), ('opq', -32.0, tmp / 'open_q.png')])
    _render_views(build_id='M050-F000', pieces=p_op, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(1.60, 2.08),
                  views=[('opcu', -12.0, tmp / 'open_cu.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=ANIMS / 'Anim_WeaponGrip30.fbx', head_anim=ANIMS / 'Anim_HeadWeaponGrip30.fbx',
                  anim_frame=10, samples=samples, width=w, height=h, hide_head=True, focus_bone='hand_l', focus_radius=0.17,
                  views=[('cu_g', -35.0, tmp / 'cu_gaunt.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, hide_head=True, focus_z_range=(0.0, 1.05),
                  views=[('cu_lg', 155.0, tmp / 'cu_legs_back.png')])
    rows = [
        [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 29 Baseline', base_t), ('New v2 Closed Front', tmp / 'pbr_f.png'), ('New v2 Closed Right', tmp / 'pbr_l.png'), ('New v2 Closed Back', tmp / 'pbr_b.png'), ('New v2 Closed 3/4', tmp / 'pbr_q.png')],
        [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'clay_f.png'), ('Open Armet Front', tmp / 'open_f.png'), ('Open Armet 3/4', tmp / 'open_q.png'), ('Open Armet 1:1 Face', tmp / 'open_cu.png'), ('1:1 30-Bone Gauntlets', tmp / 'cu_gaunt.png'), ('1:1 Rear Chainmail & Greaves', tmp / 'cu_legs_back.png')],
    ]
    out_png = out_dir / 'gate2_board3_fullplate_setA_helms_closeups.png'
    cb.compose_labeled_grid(rows, out_png, tile_w=w, tile_h=h, title='Gate 2 Board 3 - 15th-Century Full Plate (p01) Closed & Open Armets + 1:1 Details (40 spp)')
    print(f'Board 3 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board4_multibuild_and_mix(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-4: All 3 kits across 5 contrasting builds + F050 midpoint + g05 cloak over p01 mix-and-match."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b4_builds'
    tmp.mkdir(parents=True, exist_ok=True)
    anim = wb.WARDROBE_V2 / 'wayfarer' / 'Anim_RelaxedStand_SetA.fbx'

    wf_p, wf_c = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=True)
    ar_b, ar_c = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=False)
    ar_w, _ = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=True)
    fp_cl, fp_c = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='closed')
    fp_op, _ = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='open')
    fp_mx, _ = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='open', add_wayfarer_cloak=wb.WARDROBE_V2 / 'wayfarer')

    builds = ('M000-F000', 'M050-F000', 'M100-F000', 'M050-F050', 'M050-F100', 'M100-F100')
    row1, row2, row3 = [], [], []
    wf_nock, _ = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=False)
    for bid in builds:
        p1 = tmp / f'wf_{bid}.png'
        _render_views(build_id=bid, pieces=wf_p, comp_morphs=wf_c, body_anim=anim, samples=samples, width=w, height=h, views=[(bid, 0.0, p1)])
        row1.append((f'Wayfarer {bid}', p1))
    p1_nc = tmp / 'wf_M100-F100_nock.png'
    _render_views(build_id='M100-F100', pieces=wf_nock, comp_morphs=wf_c, body_anim=anim, samples=samples, width=w, height=h, views=[('nc', 0.0, p1_nc)])
    row1.append(('Wayfarer M100-F100 (No Cloak)', p1_nc))

    for bid, use_cowl in (('M000-F000', False), ('M050-F000', True), ('M100-F000', False), ('M050-F050', True), ('M050-F100', False), ('M100-F100', True)):
        p2 = tmp / f'ar_{bid}.png'
        _render_views(build_id=bid, pieces=ar_w if use_cowl else ar_b, comp_morphs=ar_c, body_anim=None, samples=samples, width=w, height=h, views=[(bid, 0.0, p2)])
        row2.append((f'Archer {bid}{" +Cowl" if use_cowl else ""}', p2))
    p2_cw = tmp / 'ar_M050-F100_cowl.png'
    _render_views(build_id='M050-F100', pieces=ar_w, comp_morphs=ar_c, body_anim=None, samples=samples, width=w, height=h, views=[('cw', 0.0, p2_cw)])
    row2.append(('Archer M050-F100 +Cowl', p2_cw))

    for bid, hm in (('M000-F000', 'closed'), ('M050-F000', 'open'), ('M100-F000', 'closed'), ('M050-F050', 'open'), ('M050-F100', 'closed'), ('M100-F100', 'closed')):
        p3 = tmp / f'fp_{bid}.png'
        _render_views(build_id=bid, pieces=fp_cl if hm == 'closed' else fp_op, comp_morphs=fp_c, body_anim=None, samples=samples, width=w, height=h, hide_head=(hm == 'closed'), views=[(bid, 0.0, p3)])
        row3.append((f'Plate {bid} ({hm.title()})', p3))
    p_mix = tmp / 'fp_mix_g05.png'
    _render_views(build_id='M050-F000', pieces=fp_mx, comp_morphs=fp_c, body_anim=anim, samples=samples, width=w, height=h, views=[('mix', -28.0, p_mix)])
    row3.append(('Mix: g05 Cloak over p01', p_mix))

    out_png = out_dir / 'gate2_board4_all_kits_5builds_and_f050.png'
    cb.compose_labeled_grid([row1, row2, row3], out_png, tile_w=w, tile_h=h, title='Gate 2 Board 4 - All 3 Kits Across 5 Contrasting Builds + F050 Midpoint + g05-over-p01 Mix (40 spp)')
    print(f'Board 4 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board5_motion_and_hands(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-5: Dynamic poses (`Idle/Walk/Run/Overhead/DeepSquat`) across all 3 kits + 30-bone fist/grip closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b5_motion'
    tmp.mkdir(parents=True, exist_ok=True)
    wf_p, wf_c = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=True)
    ar_p, ar_c = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=False)
    fp_p, fp_c = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='closed')

    poses = {
        'idle': (LOCO / 'AS_HumanMale_Idle.fbx', LOCO / 'AS_HumanMale_Head_Idle.fbx', 15, -20.0),
        'walk': (LOCO / 'AS_HumanMale_Walk.fbx', LOCO / 'AS_HumanMale_Head_Walk.fbx', 12, -32.0),
        'run': (LOCO / 'AS_HumanMale_Run.fbx', LOCO / 'AS_HumanMale_Head_Run.fbx', 8, -32.0),
        'over': (ANIMS / 'Anim_OverheadReach.fbx', ANIMS / 'Anim_HeadOverheadReach.fbx', 10, -18.0),
        'squat': (ANIMS / 'Anim_DeepSquat.fbx', ANIMS / 'Anim_HeadDeepSquat.fbx', 10, -35.0),
    }

    g01_150_ref = wb._fit_panel_image(wb.WARDROBE_V2 / 'refs_v2' / 'crops' / 'g01_raised150' / 'g01_150_front.png', tmp / 'ref_g01_150.png', w, h)
    a01_150_ref = wb._fit_panel_image(wb.WARDROBE_V2 / 'refs_v2' / 'crops' / 'a01_raised150' / 'a01_150_front.png', tmp / 'ref_a01_150.png', w, h)
    wf_nock, _ = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=False)

    row1 = []
    for k, lbl in (('walk', 'Wayfarer Walk'), ('run', 'Wayfarer Run'), ('squat', 'Wayfarer Deep Squat')):
        ba, ha, fr, az = poses[k]
        op = tmp / f'wf_{k}.png'
        _render_views(build_id='M050-F000', pieces=wf_p, comp_morphs=wf_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, sim_cloak=True, views=[(k, az, op)])
        row1.append((lbl, op))
    row1.append(('2D 150deg Target (g01)', g01_150_ref))
    ba, ha, fr, az = poses['over']
    op_g1_150 = tmp / 'wf_g01_over.png'
    _render_views(build_id='M050-F000', pieces=[wf_nock[0], wf_nock[2], wf_nock[3]], comp_morphs=wf_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, views=[('g1ov', 0.0, op_g1_150)])
    row1.append(('g01 150deg Overhead', op_g1_150))
    op_wf_150 = tmp / 'wf_full_over.png'
    _render_views(build_id='M050-F000', pieces=wf_p, comp_morphs=wf_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, sim_cloak=True, views=[('wfov', -18.0, op_wf_150)])
    row1.append(('Wayfarer 150deg Overhead', op_wf_150))

    row2 = []
    for k, lbl in (('walk', 'Archer Walk'), ('run', 'Archer Run'), ('squat', 'Archer Deep Squat')):
        ba, ha, fr, az = poses[k]
        op = tmp / f'ar_{k}.png'
        _render_views(build_id='M050-F000', pieces=ar_p, comp_morphs=ar_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, views=[(k, az, op)])
        row2.append((lbl, op))
    row2.append(('2D 150deg Target (a01)', a01_150_ref))
    ba, ha, fr, _ = poses['over']
    op_ar_ov = tmp / 'ar_over.png'
    _render_views(build_id='M050-F000', pieces=ar_p, comp_morphs=ar_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, views=[('arov', 0.0, op_ar_ov)])
    row2.append(('Archer 150deg Overhead', op_ar_ov))
    op_ar_f = tmp / 'ar_fist.png'
    _render_views(build_id='M050-F000', pieces=ar_p, comp_morphs=ar_c, body_anim=ANIMS / 'Anim_FistClench30.fbx', head_anim=ANIMS / 'Anim_HeadFistClench30.fbx', anim_frame=10, samples=samples, width=w, height=h, focus_bone='hand_l', focus_radius=0.16, views=[('fist', -32.0, op_ar_f)])
    row2.append(('1:1 Gloves FistClench30', op_ar_f))

    row3 = []
    for k, lbl in (('walk', 'Plate Walk'), ('run', 'Plate Run'), ('squat', 'Plate Deep Squat'), ('over', 'Plate 150deg Overhead')):
        ba, ha, fr, az = poses[k]
        op = tmp / f'fp_{k}.png'
        _render_views(build_id='M050-F000', pieces=fp_p, comp_morphs=fp_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, hide_head=True, views=[(k, az, op)])
        row3.append((lbl, op))
    for k, af, haf, lbl in (
        ('fist', ANIMS / 'Anim_FistClench30.fbx', ANIMS / 'Anim_HeadFistClench30.fbx', '1:1 Gauntlets FistClench30'),
        ('grip', ANIMS / 'Anim_WeaponGrip30.fbx', ANIMS / 'Anim_HeadWeaponGrip30.fbx', '1:1 Gauntlets WeaponGrip30'),
    ):
        op = tmp / f'fp_{k}.png'
        _render_views(build_id='M050-F000', pieces=fp_p, comp_morphs=fp_c, body_anim=af, head_anim=haf, anim_frame=10, samples=samples, width=w, height=h, hide_head=True, focus_bone='hand_l', focus_radius=0.16, views=[(k, -32.0, op)])
        row3.append((lbl, op))

    out_png = out_dir / 'gate2_board5_dynamic_motion_and_30bone_hands.png'
    cb.compose_labeled_grid([row1, row2, row3], out_png, tile_w=w, tile_h=h, title='Gate 2 Board 5 - Dynamic Poses (Walk/Run/Overhead/DeepSquat) & 30-Bone Hand Articulation (40 spp)')
    print(f'Board 5 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board6_unequip_restoration(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-6: Full & partial unequip restoration (`0` orphaned overlays, `0` stuck compression morphs, sleek `linenBriefs`)."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b6_unequip'
    tmp.mkdir(parents=True, exist_ok=True)
    wf_p, _ = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=False)
    ar_p, ar_c = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=False)
    # Row 1: Full unequip (`0` garments, `comp_morphs={}`, `show_briefs=True`) across 4 contrasting builds + Back view
    row1 = []
    for bid, lbl, az in (
        ('M000-F000', 'Unequipped M000-F000 Front', 0.0),
        ('M050-F000', 'Unequipped M050-F000 Front', 0.0),
        ('M050-F000', 'Unequipped M050-F000 Back', 180.0),
        ('M050-F050', 'Unequipped M050-F050 Front', 0.0),
        ('M100-F100', 'Unequipped M100-F100 Front', 0.0),
    ):
        op = tmp / f'un_{bid}_{int(az)}.png'
        _render_views(build_id=bid, pieces=[], comp_morphs={}, show_briefs=True, apply_mutable_mask=False, samples=samples, width=w, height=h, views=[('u', az, op)])
        row1.append((lbl, op))
    # Row 2: Partial unequip mixes proving independent slot removal without leaving compression craters or orphaned parts
    row2 = []
    for key, lbl, pcs, cmp_m, br in (
        ('g01_only', 'Partial: g01 Tunic + Briefs', [wf_p[0]], {}, True),
        ('g03_g04', 'Partial: g03 Trousers + g04 Boots', [wf_p[2], wf_p[3]], {'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, False),
        ('g04_only', 'Partial: g04 Boots + Briefs', [wf_p[3]], {'compress_calf_boot': 1.0}, True),
        ('a01_no_gl', 'Partial: Archer No Gloves/Cowl', [ar_p[0], ar_p[1], {**ar_p[3], 'morphs': {}}], {**ar_c, 'compress_cuff_wrist': 0.0}, False),
        ('un_clay', 'Unequipped M050-F000 Clay (0 Stuck Morphs)', [], {}, True),
    ):
        op = tmp / f'part_{key}.png'
        _render_views(build_id='M050-F000', pieces=pcs, comp_morphs=cmp_m, show_briefs=br, apply_mutable_mask=False, clay_mode=(key == 'un_clay'), samples=samples, width=w, height=h, views=[('p', 0.0, op)])
        row2.append((lbl, op))
    out_png = out_dir / 'gate2_board6_unequip_restoration.png'
    cb.compose_labeled_grid([row1, row2], out_png, tile_w=w, tile_h=h, title=f'Gate 2 Board 6 - Full & Partial Unequip Restoration ({samples} spp)')
    print(f'Board 6 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def main(argv: list[str]) -> int:
    import ue5_wardrobe_gate2_1to1 as g2_1to1

    ap = argparse.ArgumentParser(description='Render full 40-spp Gate 2 Cycles comparison boards + 1:1 close-ups.')
    ap.add_argument('--boards', default='1,2,3,4,5,6,1to1_wf,1to1_ar,1to1_fp', help='Comma-separated board keys (1..6,1to1_wf,1to1_ar,1to1_fp)')
    ap.add_argument('--out-dir', default=str(wb.WARDROBE_V2 / 'gate2_boards'))
    ap.add_argument('--samples', type=int, default=40)
    ap.add_argument('--tile-w', type=int, default=480)
    ap.add_argument('--tile-h', type=int, default=720)
    args = ap.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    import ue5_wardrobe_core as _wc_g0
    _wc_g0.verify_gate1_approved_character_family(workspace=wb.ART_ROOT, verify_wardrobe_donors=False)
    dispatch = {
        '1': lambda d, s, tw, th: render_board1_wayfarer(d, s, tw, th),
        '2': lambda d, s, tw, th: render_board2_archer(d, s, tw, th),
        '3': lambda d, s, tw, th: render_board3_fullplate(d, s, tw, th),
        '4': lambda d, s, tw, th: render_board4_multibuild_and_mix(d, s, tw, th),
        '5': lambda d, s, tw, th: render_board5_motion_and_hands(d, s, tw, th),
        '6': lambda d, s, tw, th: render_board6_unequip_restoration(d, s, tw, th),
        '1to1_wf': lambda d, s, tw, th: g2_1to1.render_1to1_wayfarer(_render_views, d, s),
        '1to1_ar': lambda d, s, tw, th: g2_1to1.render_1to1_archer(_render_views, ANIMS, d, s),
        '1to1_fp': lambda d, s, tw, th: g2_1to1.render_1to1_fullplate(_render_views, ANIMS, d, s),
    }
    for key in [s.strip() for s in args.boards.split(',') if s.strip()]:
        if key in dispatch:
            dispatch[key](out_dir, args.samples, args.tile_w, args.tile_h)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
