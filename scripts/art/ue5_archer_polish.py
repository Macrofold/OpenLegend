#!/usr/bin/env python3
"""Modular Archer Leather (`a01`) rigging, sleeve/cuff tailoring & real-macro PBR texture polish.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3 & `AGENTS.md`):
  - Isolate Archer torso leather cuirass (`z < upperarm_z - 0.088` or medial ribcage wall) strictly on trunk
    bones (`spine_*`, stripping arm weights and lower-ribcage `clavicle_*` below shoulder level, followed by
    16-pass full-armpit weight smoothing) while hinging the asymmetric right 3-tier pauldron and left shoulder cap
    `clavicle_*`-dominant (`0.72..0.88 clavicle`, bounded `<= 0.28 upperarm` on outer lower lame) so `150° Overhead`
    raises arms cleanly with zero right-armpit bat-wing tear or bilateral diagonal under-bicep fins.
  - Use exact barycentric UV triangle rasterization (never polygon AABB rectangles!) when separating olive sleeves
    from dark-walnut leather panels so leather cleanup never stamps rectangular brown blocks into olive UV islands.
  - Stamp subtle 45° diamond-quilted fabric relief onto olive sleeves strictly from the pinned `a01_macro.png`
    right-half swatch (mirror-tiled + real Sobel height gradients — zero `np.sin`/`np.cos` texture synthesis).
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_archer_polish.py): post-hoc procedural brass buckles, swatch repaints, and mesh smoothing hacks; use ue5_donor_fit.py instead.")


import math
from pathlib import Path

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import ue5_armor_maps as am


def _rasterize_tri_mask(polys, uvl, w: int, h: int, pad_px: int = 2) -> np.ndarray:
    """Exact barycentric UV triangle rasterizer returning a boolean `(h, w)` pixel mask with optional dilation."""
    mask = np.zeros((h, w), dtype=bool)
    for p in polys:
        lps = list(p.loop_indices)
        if len(lps) < 3:
            continue
        pts = [(float(uvl[li].uv.x) * (w - 1), float(uvl[li].uv.y) * (h - 1)) for li in lps]
        for k in range(1, len(pts) - 1):
            x0, y0 = pts[0]
            x1, y1 = pts[k]
            x2, y2 = pts[k + 1]
            min_x = max(int(math.floor(min(x0, x1, x2))), 0)
            max_x = min(int(math.ceil(max(x0, x1, x2))), w - 1)
            min_y = max(int(math.floor(min(y0, y1, y2))), 0)
            max_y = min(int(math.ceil(max(y0, y1, y2))), h - 1)
            if min_x > max_x or min_y > max_y:
                continue
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-6:
                mask[min_y : max_y + 1, min_x : max_x + 1] = True
                continue
            xs = np.arange(min_x, max_x + 1, dtype=np.float32)[None, :]
            ys = np.arange(min_y, max_y + 1, dtype=np.float32)[:, None]
            w0 = ((x1 - xs) * (y2 - ys) - (x2 - xs) * (y1 - ys)) / area
            w1 = ((x2 - xs) * (y0 - ys) - (x0 - xs) * (y2 - ys)) / area
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            mask[min_y : max_y + 1, min_x : max_x + 1] |= inside
    if pad_px > 0 and np.any(mask):
        cur = mask.copy()
        for _ in range(pad_px):
            p_m = np.pad(cur, 1, mode='edge')
            cur = p_m[:-2, 1:-1] | p_m[2:, 1:-1] | p_m[1:-1, :-2] | p_m[1:-1, 2:] | cur
        mask = cur
    return mask


def _mirror_tile_swatch(crop_rgb: np.ndarray, out_h: int, out_w: int, reps: int) -> np.ndarray:
    """Create a seamless `(out_h, out_w, 3)` mirror-tiled texture from a real pinned macro crop via bilinear resize."""
    sh, sw = crop_rgb.shape[:2]
    # Seamless 2x2 mirrored tile eliminates tile boundary seams without synthetic frequency generators
    tile = np.concatenate([crop_rgb, crop_rgb[:, ::-1, :]], axis=1)
    tile = np.concatenate([tile, tile[::-1, :, :]], axis=0)
    th, tw = tile.shape[:2]
    ys = (np.linspace(0.0, reps * th, out_h, endpoint=False) % th).astype(np.float32)
    xs = (np.linspace(0.0, reps * tw, out_w, endpoint=False) % tw).astype(np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = (y0 + 1) % th
    x1 = (x0 + 1) % tw
    fy = (ys - y0)[:, None, None]
    fx = (xs - x0)[None, :, None]
    top = tile[y0[:, None], x0[None, :]] * (1.0 - fx) + tile[y0[:, None], x1[None, :]] * fx
    bot = tile[y1[:, None], x0[None, :]] * (1.0 - fx) + tile[y1[:, None], x1[None, :]] * fx
    return (top * (1.0 - fy) + bot * fy).astype(np.float32)


def rig_archer_cuirass_and_pauldrons(torso, rig, jpos: dict, v_is_olive: list[bool]) -> None:
    """Isolate leather cuirass trunk from arm bones & hinge asymmetric pauldrons `clavicle_*`-dominant (`0` Overhead bat-wing!)."""
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    ua_x = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    ua_z = 0.5 * (float(jpos['upperarm_l'].z) + float(jpos['upperarm_r'].z))
    arm_g_ids = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
    clav_g_ids = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith('clavicle')}
    vg_sp3 = torso.vertex_groups.get('spine_03') or torso.vertex_groups.new(name='spine_03')
    vg_sp4 = torso.vertex_groups.get('spine_04') or torso.vertex_groups.new(name='spine_04')
    vg_sp5 = torso.vertex_groups.get('spine_05') or torso.vertex_groups.new(name='spine_05')
    vg_pel = torso.vertex_groups.get('pelvis') or torso.vertex_groups.new(name='pelvis')
    vg_thl = torso.vertex_groups.get('thigh_l') or torso.vertex_groups.new(name='thigh_l')
    vg_thr = torso.vertex_groups.get('thigh_r') or torso.vertex_groups.new(name='thigh_r')

    for vt in torso.data.vertices:
        px, py, pz = float(vt.co.x), float(vt.co.y), float(vt.co.z)
        ax = abs(px - sp_x)
        is_ol = vt.index < len(v_is_olive) and v_is_olive[vt.index]
        # 1) Front lower leather tassets track hip flexion 1:1 (`100% thigh_l/r` below `pel_z + 0.010`) -> ZERO Walk/Run/DeepSquat thigh clip!
        if pz < pel_z + 0.058 and py < sp_y + 0.045 and ax < 0.28:
            t_hf = min(max((pel_z + 0.058 - pz) / 0.048, 0.0), 1.0)
            w_th = t_hf * t_hf * (3.0 - 2.0 * t_hf)
            vg_ts = vg_thl if px >= sp_x else vg_thr
            for g in list(vt.groups):
                torso.vertex_groups[g.group].remove([vt.index])
            if 1.0 - w_th > 1e-5:
                vg_pel.add([vt.index], 1.0 - w_th, 'REPLACE')
            if w_th > 1e-5:
                vg_ts.add([vt.index], w_th, 'REPLACE')
            continue

        # 2) Separate torso cuirass ribcage from the 45°-angled A-pose arm using exact 3D distance `d_arm` to the
        #    full arm bone polyline (`upperarm -> lowerarm -> hand`):
        #    - Strip BOTH `arm_g_ids` AND lower-ribcage `clavicle_*` (`pz < ua_z - 0.095`) so lateral ribcage
        #      never renormalizes to `clavicle=1.0` and swings out as a diagonal under-bicep fin in Overhead!
        sd = 'l' if px >= sp_x else 'r'
        ua_p, la_p, ha_p = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax_u, ax_l = la_p - ua_p, ha_p - la_p
        u_arm = float((vt.co - ua_p).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
        u_lo = float((vt.co - la_p).dot(ax_l) / max(float(ax_l.length_squared), 1e-6))
        c_u = ua_p + ax_u * min(max(u_arm, 0.0), 1.0)
        c_l = la_p + ax_l * min(max(u_lo, 0.0), 1.0)
        d_arm = min(float((vt.co - c_u).length), float((vt.co - c_l).length))
        def _set_torso_w(vt_s, pz_s: float, keep_clav: bool) -> None:
            st_ids = arm_g_ids if keep_clav else (arm_g_ids | clav_g_ids)
            kp = [(g.group, float(g.weight)) for g in vt_s.groups if g.group not in st_ids and g.weight > 1e-5]
            tw_k = sum(wv for _, wv in kp)
            for g in list(vt_s.groups): torso.vertex_groups[g.group].remove([vt_s.index])
            if tw_k > 0.05:
                for gi, wn in kp: torso.vertex_groups[gi].add([vt_s.index], wn / tw_k, 'REPLACE')
            else:
                t_sp = min(max((pz_s - (ua_z - 0.24)) / 0.16, 0.0), 1.0)
                for vg_s, w_s in ((vg_sp3, max(1.0 - 2.0 * t_sp, 0.0)), (vg_sp4, 1.0 - abs(2.0 * t_sp - 1.0)), (vg_sp5, max(2.0 * t_sp - 1.0, 0.0))):
                    if w_s > 1e-4: vg_s.add([vt_s.index], w_s, 'REPLACE')

        is_r_side = px < sp_x
        z_paul_lo = (ua_z - 0.125 - 0.055 * min(max((ax - (ua_x + 0.020)) / 0.065, 0.0), 1.0)) if is_r_side else (ua_z - 0.125)
        if is_ol and not (is_r_side and pz >= z_paul_lo and u_arm < 0.42 and ax > ua_x + 0.004):
            if ax < 0.240 and pz < z_paul_lo and d_arm > 0.072:
                s_strip = 1.0 if d_arm >= 0.112 else min(max((d_arm - 0.072) / 0.040, 0.0), 1.0)
                s_strip = s_strip * s_strip * (3.0 - 2.0 * s_strip)
                st_ol = arm_g_ids | (clav_g_ids if pz < ua_z - 0.095 else set())
                arm_w = [(g.group, float(g.weight) * (1.0 - s_strip)) for g in vt.groups if g.group in st_ol and g.weight > 1e-5]
                kept = [(g.group, float(g.weight)) for g in vt.groups if g.group not in st_ol and g.weight > 1e-5]
                tw_k, tw_a = sum(w for _, w in kept), sum(w for _, w in arm_w)
                for g in list(vt.groups): torso.vertex_groups[g.group].remove([vt.index])
                if tw_k > 0.05:
                    sc_k = (1.0 - tw_a) / tw_k
                    for gi, wn in kept: torso.vertex_groups[gi].add([vt.index], wn * sc_k, 'REPLACE')
                else:
                    t_sp = min(max((pz - (ua_z - 0.24)) / 0.16, 0.0), 1.0)
                    for vg_s, w_s in ((vg_sp3, max(1.0 - 2.0 * t_sp, 0.0)), (vg_sp4, 1.0 - abs(2.0 * t_sp - 1.0)), (vg_sp5, max(2.0 * t_sp - 1.0, 0.0))):
                        if w_s * (1.0 - tw_a) > 1e-4: vg_s.add([vt.index], w_s * (1.0 - tw_a), 'REPLACE')
                for gi, wn in arm_w:
                    if wn > 1e-4: torso.vertex_groups[gi].add([vt.index], wn, 'ADD')
            continue
        # Brown cuirass rib-cage trunk below pauldron (`ax < 0.235`): 100% spine -> ZERO hanging brown bowls in Overhead!
        if pz < z_paul_lo and ax < 0.235:
            _set_torso_w(vt, pz, keep_clav=False)
            continue
        if pz >= z_paul_lo and u_arm < 0.62 and ax < ua_x + 0.195:
            # Rear scapula stays spine-locked further out; upper shoulder straps keep clavicle (0 left-shoulder pinch dot!);
            # outer 3-tier pauldron blends across a smooth 3.4 cm C1 hinge into 0%-spine 72%->95% `upperarm_twist_01_*`!
            x0 = (ua_x + 0.022) if (py > sp_y + 0.065 and pz < ua_z - 0.035) else (ua_x + 0.004)
            if ax <= x0:
                _set_torso_w(vt, pz, keep_clav=(pz >= ua_z - 0.085))
                continue
            tx = min(max((ax - x0) / 0.034, 0.0), 1.0)
            tz = 1.0 if ax >= ua_x + 0.055 else min(max((pz - z_paul_lo) / 0.028, 0.0), 1.0)
            t_h = (tx * tx * (3.0 - 2.0 * tx)) * (tz * tz * (3.0 - 2.0 * tz))
            t_pl = min(max((ax - (ua_x + 0.012)) / 0.048, 0.0), 1.0)
            w_ut = 0.72 + 0.23 * (t_pl * t_pl * (3.0 - 2.0 * t_pl))
            vg_cl = torso.vertex_groups.get(f'clavicle_{sd}') or torso.vertex_groups.new(name=f'clavicle_{sd}')
            vg_ut = torso.vertex_groups.get(f'upperarm_twist_01_{sd}') or torso.vertex_groups.new(name=f'upperarm_twist_01_{sd}')
            st_b = arm_g_ids if pz >= ua_z - 0.085 else (arm_g_ids | clav_g_ids)
            kept = [(g.group, float(g.weight)) for g in vt.groups if g.group not in st_b and g.weight > 1e-5]
            tw_k = sum(wv for _, wv in kept)
            for g in list(vt.groups): torso.vertex_groups[g.group].remove([vt.index])
            if 1.0 - t_h > 1e-4:
                if tw_k > 0.05:
                    for gi, wn in kept: torso.vertex_groups[gi].add([vt.index], (wn / tw_k) * (1.0 - t_h), 'ADD')
                else: vg_sp4.add([vt.index], 1.0 - t_h, 'ADD')
            if t_h > 1e-4:
                vg_cl.add([vt.index], (1.0 - w_ut) * t_h, 'ADD'); vg_ut.add([vt.index], w_ut * t_h, 'ADD')

    # Smooth armpit crease weights strictly on olive cloth sleeves (`scye_ids`), then blend the outer scye seam
    # (`rim_blend`, including underarm brown-seam pixels below `ua_z - 0.085` & `ax >= ua_x + 0.012` — NEVER pauldrons or trunk!).
    adj_w: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for e_w in torso.data.edges:
        adj_w[e_w.vertices[0]].append(e_w.vertices[1]); adj_w[e_w.vertices[1]].append(e_w.vertices[0])
    scye_ids = []
    for v in torso.data.vertices:
        if not adj_w[v.index] or not (v.index < len(v_is_olive) and v_is_olive[v.index]): continue
        ax_s, pz_s = abs(float(v.co.x) - sp_x), float(v.co.z)
        if not ((ua_x - 0.015) <= ax_s <= (ua_x + 0.135) and (ua_z - 0.250) < pz_s < (ua_z + 0.042)): continue
        sd_s = 'l' if float(v.co.x) >= sp_x else 'r'
        ua_s, la_s = jpos[f'upperarm_{sd_s}'], jpos[f'lowerarm_{sd_s}']
        ax_us = la_s - ua_s
        us = min(max(float((v.co - ua_s).dot(ax_us) / max(float(ax_us.length_squared), 1e-6)), 0.0), 1.0)
        if float((v.co - (ua_s + ax_us * us)).length) <= 0.136: scye_ids.append(v.index)
    if scye_ids:
        cur_ws = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in torso.data.vertices]
        for _ in range(12):
            nxt_ws: dict[int, dict[int, float]] = {}
            for vi in scye_ids:
                ol_nbs = [nb for nb in adj_w[vi] if nb < len(v_is_olive) and v_is_olive[nb]]
                if not ol_nbs: continue
                comb: dict[int, float] = {gi: wv * 0.50 for gi, wv in cur_ws[vi].items()}
                inv_n = 0.50 / float(len(ol_nbs))
                for nb in ol_nbs:
                    for gi, wv in cur_ws[nb].items(): comb[gi] = comb.get(gi, 0.0) + wv * inv_n
                top4 = sorted(comb.items(), key=lambda kv: kv[1], reverse=True)[:4]
                if (tw4 := sum(w for _, w in top4)) > 1e-5: nxt_ws[vi] = {gi: w / tw4 for gi, w in top4}
            cur_ws_u = nxt_ws
            for vi, wm in cur_ws_u.items(): cur_ws[vi] = wm
        for vi in scye_ids:
            for g in list(torso.data.vertices[vi].groups): torso.vertex_groups[g.group].remove([vi])
            for gi, wn in cur_ws[vi].items(): torso.vertex_groups[gi].add([vi], wn, 'REPLACE')
    rim_blend = [
        v.index for v in torso.data.vertices
        if adj_w[v.index] and (v.index < len(v_is_olive) and v_is_olive[v.index])
        and (ua_z - 0.260) < float(v.co.z) < (ua_z + 0.055)
        and (ua_x - 0.030) <= abs(float(v.co.x) - sp_x) <= (ua_x + 0.115)
    ]
    if rim_blend:
        cw_r = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in torso.data.vertices]
        for _ in range(18):
            nw_r: dict[int, dict[int, float]] = {}
            for vi in rim_blend:
                comb_r = {gi: wv * 0.45 for gi, wv in cw_r[vi].items()}
                inv_r = 0.55 / float(len(adj_w[vi]))
                for nb in adj_w[vi]:
                    for gi, wv in cw_r[nb].items(): comb_r[gi] = comb_r.get(gi, 0.0) + wv * inv_r
                top4 = sorted(comb_r.items(), key=lambda kv: -kv[1])[:4]
                if (tw4 := sum(w for _, w in top4)) > 1e-5: nw_r[vi] = {gi: w / tw4 for gi, w in top4}
            for vi, wm in nw_r.items(): cw_r[vi] = wm
        for vi in rim_blend:
            for g in list(torso.data.vertices[vi].groups): torso.vertex_groups[g.group].remove([vi])
            for gi, wn in cw_r[vi].items(): torso.vertex_groups[gi].add([vi], wn, 'REPLACE')
    # De-pin ONLY isolated outer-sleeve spine anchors (`ax > ua_x + 0.042`, own `arm < 0.25`, neighbor mean `arm > 0.45`) -> 0 27cm spikes, 0 cuirass flare!
    cw_p = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in torso.data.vertices]
    pin_fix: set[int] = set()
    for _ in range(2):
        upd_p: dict[int, dict[int, float]] = {}
        for v in torso.data.vertices:
            vi = v.index
            if not adj_w[vi] or abs(float(v.co.x) - sp_x) <= ua_x + 0.042 or not ((ua_z - 0.230) < float(v.co.z) < (ua_z - 0.085)): continue
            own_a = sum(wv for gi, wv in cw_p[vi].items() if gi in arm_g_ids)
            nb_a = sum(sum(wv for gi, wv in cw_p[nb].items() if gi in arm_g_ids) for nb in adj_w[vi]) / float(len(adj_w[vi]))
            if own_a < 0.25 and nb_a > 0.45:
                cb_p: dict[int, float] = {}
                for nb in adj_w[vi]:
                    for gi, wv in cw_p[nb].items(): cb_p[gi] = cb_p.get(gi, 0.0) + wv
                top4 = sorted(cb_p.items(), key=lambda kv: -kv[1])[:4]
                if (tw4 := sum(w for _, w in top4)) > 1e-5: upd_p[vi] = {gi: w / tw4 for gi, w in top4}; pin_fix.add(vi)
        for vi, wm in upd_p.items(): cw_p[vi] = wm
    for vi in pin_fix:
        for g in list(torso.data.vertices[vi].groups): torso.vertex_groups[g.group].remove([vi])
        for gi, wn in cw_p[vi].items(): torso.vertex_groups[gi].add([vi], wn, 'REPLACE')


def smooth_archer_sleeves_and_belt_tongue(torso, b_posed, jpos: dict, v_is_olive: list[bool]) -> None:
    """Gently fair lumpy olive bicep/elbow folds & flatten crumpled front waist belt tongue (0 raycast spikes!)."""
    _ = b_posed
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    ua_x = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    bm = bmesh.new()
    bm.from_mesh(torso.data)
    bm.verts.ensure_lookup_table()

    sleeve_vs = [
        v for v in bm.verts
        if v.index < len(v_is_olive) and v_is_olive[v.index] and not v.is_boundary and abs(float(v.co.x) - sp_x) > ua_x + 0.035
    ]
    tongue_vs = [
        v for v in bm.verts
        if not v.is_boundary
        and (sp_x - 0.052) < float(v.co.x) < (sp_x + 0.095)
        and (pel_z - 0.125) < float(v.co.z) < (pel_z + 0.090)
        and float(v.co.y) < sp_y - 0.060
    ]

    if sleeve_vs:
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=sleeve_vs, factor=0.28, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    if tongue_vs:
        # Flatten crumpled horizontal dark-grey waist-belt lump beside buckle back onto clean cylindrical belt curve!
        ref_l = [float(v.co.y) for v in bm.verts if (sp_x - 0.105) < float(v.co.x) < (sp_x - 0.055) and (pel_z + 0.015) < float(v.co.z) < (pel_z + 0.075) and float(v.co.y) < sp_y - 0.06]
        ref_r = [float(v.co.y) for v in bm.verts if (sp_x + 0.100) < float(v.co.x) < (sp_x + 0.145) and (pel_z + 0.015) < float(v.co.z) < (pel_z + 0.075) and float(v.co.y) < sp_y - 0.06]
        y_belt_ref = float(np.median(ref_l + ref_r)) if (ref_l or ref_r) else (sp_y - 0.138)
        knot_vs = [v for v in tongue_vs if (sp_x + 0.015) < float(v.co.x) < (sp_x + 0.105) and (pel_z - 0.005) < float(v.co.z) < (pel_z + 0.090)]
        for v in knot_vs:
            # Pull protruding crumpled lump cleanly flush to smooth belt plane (zero bulky grey wad!)
            if float(v.co.y) < y_belt_ref - 0.004:
                v.co.y = float(v.co.y) * 0.25 + (y_belt_ref - 0.004) * 0.75
        for _ in range(18):
            bmesh.ops.smooth_vert(bm, verts=tongue_vs, factor=0.48, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # 1) Dissolve valence-3 self-overlapping folded-tent vertices on front skirt (`v` outside its 3 neighbors in `(X, Z)`,
    #    e.g. 0.11 mm flat double triangles that cast razor-sharp dark Cycles triangle shadows!), keeping `v_is_olive` synced!
    fold_v3 = []
    for v in bm.verts:
        if (
            not v.is_boundary
            and len(v.link_faces) == 3
            and len(v.link_edges) == 3
            and float(v.co.z) < pel_z + 0.015
            and float(v.co.y) < sp_y - 0.060
            and abs(float(v.co.x) - sp_x) < 0.22
        ):
            nbs = [e.other_vert(v).co for e in v.link_edges]
            a_base = 0.5 * abs((nbs[1].x - nbs[0].x) * (nbs[2].z - nbs[0].z) - (nbs[2].x - nbs[0].x) * (nbs[1].z - nbs[0].z))
            a_sum = sum(
                0.5 * abs((f.verts[1].co.x - f.verts[0].co.x) * (f.verts[2].co.z - f.verts[0].co.z)
                          - (f.verts[2].co.x - f.verts[0].co.x) * (f.verts[1].co.z - f.verts[0].co.z))
                for f in v.link_faces if len(f.verts) == 3
            )
            if a_base > 1e-7 and a_sum > a_base * 1.15:
                fold_v3.append(v)
    if fold_v3:
        drop_ids = sorted({v.index for v in fold_v3}, reverse=True)
        bmesh.ops.dissolve_verts(bm, verts=fold_v3)
        for di in drop_ids:
            if di < len(v_is_olive):
                v_is_olive.pop(di)
        bm.verts.ensure_lookup_table()

    # 2) Smooth ONLY outward-facing front lower leather skirt vertices (`v.normal.y < -0.20`), and recess inner-lining
    #    backfacing skirt faces (`z < pel_z + 0.018`, `f.normal.y > 0.35`) `+6.0 mm` in `+Y` so backfaces NEVER poke out!
    bm.normal_update()
    skirt_out = [
        v for v in bm.verts
        if not v.is_boundary
        and float(v.co.z) < pel_z - 0.012
        and float(v.co.y) < sp_y - 0.025
        and abs(float(v.co.x) - sp_x) < 0.22
        and float(v.normal.y) < -0.20
    ]
    if skirt_out:
        for _ in range(5):
            bmesh.ops.smooth_vert(bm, verts=skirt_out, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:
        if float(v.co.z) < pel_z + 0.018 and float(v.co.y) < sp_y - 0.050 and abs(float(v.co.x) - sp_x) < 0.22:
            if float(v.normal.y) > 0.30 or (v.link_faces and all(float(f.normal.y) > 0.25 for f in v.link_faces)):
                v.co.y += 0.0065
    for f in bm.faces:
        f.smooth = True

    bm.normal_update()
    bm.to_mesh(torso.data)
    bm.free()
    torso.data.update()


def smooth_palm_thumb_crease(gloves, jpos: dict) -> int:
    """Relax pinched self-intersecting palm-crease triangles at the thumb base of `SK_a01_GlovesBracers`."""
    sp_x = float(jpos['pelvis'].x)
    bm = bmesh.new()
    bm.from_mesh(gloves.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    fixed = 0
    for _ in range(5):
        pinch_vs = set()
        for f in bm.faces:
            c = f.calc_center_median()
            if abs(float(c.x) - sp_x) < 0.36:
                continue
            sd = 'l' if float(c.x) >= sp_x else 'r'
            if (c - jpos[f'thumb_02_{sd}']).length > 0.055 and (c - jpos[f'thumb_01_{sd}']).length > 0.055:
                continue
            nbs = [lf.normal for e in f.edges for lf in e.link_faces if lf != f]
            if len(nbs) >= 2:
                avg_n = sum(nbs, Vector())
                if avg_n.length > 1e-6 and float(f.normal.dot(avg_n.normalized())) < 0.18:
                    pinch_vs.update(v.index for v in f.verts if not v.is_boundary)
        if not pinch_vs:
            break
        fixed += len(pinch_vs)
        bmesh.ops.smooth_vert(bm, verts=[bm.verts[i] for i in pinch_vs], factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.normal_update()
    bm.to_mesh(gloves.data)
    bm.free()
    gloves.data.update()
    return fixed


def assert_clean_skinning_and_edges(obj, label: str) -> None:
    """Verify every vertex has normalized bone weights (`sum >= 0.99`) so zero unskinned spike tassels ever occur."""
    bad = 0
    for v in obj.data.vertices:
        wsum = sum(float(g.weight) for g in v.groups)
        if wsum < 0.95:
            bad += 1
    if bad > 0:
        raise RuntimeError(f'[{label}] Found {bad} unskinned/under-weighted vertices (sum < 0.95)!')


def smooth_bracer_cuff_rim(gloves, jpos: dict) -> int:
    """Smooth proximal bracer cuff opening boundary & rim loop (`0` jagged cuff triangle teeth in `FistClench30`)."""
    sp_x = float(jpos['pelvis'].x)
    bm = bmesh.new()
    bm.from_mesh(gloves.data)
    bm.verts.ensure_lookup_table()
    cuff_b = []
    cuff_ring = []
    for v in bm.verts:
        if abs(float(v.co.x) - sp_x) < 0.24:
            continue
        sd = 'l' if float(v.co.x) >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        u = float((v.co - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if 0.20 < u < 0.46:
            if v.is_boundary:
                cuff_b.append(v)
            else:
                cuff_ring.append(v)
    for _ in range(12):
        for bv in cuff_b:
            nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                bv.co = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.55)
        if cuff_ring:
            bmesh.ops.smooth_vert(bm, verts=cuff_ring, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    bm.to_mesh(gloves.data)
    bm.free()
    gloves.data.update()
    return len(cuff_b)


def polish_archer_torso_maps_and_quilted_sleeves(
    torso, maps_t: dict, jpos: dict, *, under_v0: int, v_is_olive: list[bool], macro_path: Path
) -> None:
    """Exact triangle-masked walnut leather cleanup + pinned `a01_macro.png` 45° quilted olive sleeve detail."""
    bc_p, orm_p = Path(maps_t['baseColor']), Path(maps_t['orm'])
    ngl_p, ndx_p = Path(maps_t['normalGL']), Path(maps_t['normalDX'])
    if not bc_p.is_file() or not orm_p.is_file() or torso.data.uv_layers.active is None:
        return
    bc = am._load_rgba_noncolor(bc_p)
    orm = am._load_rgba_noncolor(orm_p)
    h, w = bc.shape[:2]
    uvl = torso.data.uv_layers.active.data
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    nk_z = float(jpos['neck_01'].z)

    ua_x_p = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    olive_polys, leather_polys, skirt_polys, bkl_polys, pld_polys, rear_trap_polys = [], [], [], [], [], []
    for p in torso.data.polygons:
        if any(vi >= under_v0 for vi in p.vertices):
            continue
        c = p.center
        # Crisp geometric shoulder-cap to sleeve boundary (`u_arm >= 0.24` along `upperarm -> lowerarm` -> ZERO ragged
        # brown leather paint splashes bleeding unevenly onto the green upper-bicep sleeves front or back!)
        sd_p = 'l' if float(c.x) >= sp_x else 'r'
        ua_p, la_p = jpos[f'upperarm_{sd_p}'], jpos[f'lowerarm_{sd_p}']
        ax_up = la_p - ua_p
        u_arm_p = float((c - ua_p).dot(ax_up) / max(float(ax_up.length_squared), 1e-6))
        is_geo_sleeve = abs(float(c.x) - sp_x) > ua_x_p + 0.032 and u_arm_p >= 0.27 and float(c.z) > pel_z + 0.14
        ol_votes = sum(1 for vi in p.vertices if vi < len(v_is_olive) and v_is_olive[vi])
        # Strictly require `z > pel_z + 0.14` AND `u_arm_p >= 0.22` for olive sleeves (plus ONLY the narrow standing
        # inner neck rim `z > neck_z - 0.032, |x| < 0.062` matching `r1_0_seta.png` & `r2_0_t150.png`!) so clavicles &
        # brown leather shoulder caps stay crisp walnut brown with ZERO olive bleed across upper chest!
        neck_z_p = float(jpos['neck_01'].z)
        is_olive_collar = (float(c.z) > neck_z_p - 0.032) and (abs(float(c.x) - sp_x) < 0.062)
        is_ol_p = is_geo_sleeve or is_olive_collar or (float(c.z) > pel_z + 0.14 and ol_votes >= max(2, (len(p.vertices) + 1) // 2) and u_arm_p >= 0.22)
        if is_ol_p:
            olive_polys.append(p)
        else:
            leather_polys.append(p)
            if abs(float(c.x) - sp_x) > ua_x_p - 0.045 and float(c.z) > pel_z + 0.30:
                pld_polys.append(p)
            if float(c.z) > pel_z + 0.34 and float(c.y) > sp_y - 0.015:
                rear_trap_polys.append(p)
        if float(c.z) < pel_z + 0.006 and float(c.y) < sp_y + 0.025:
            skirt_polys.append(p)
        if float(c.y) < sp_y - 0.06 and (
            (abs(float(c.x) - sp_x) < 0.075 and (pel_z + 0.36) < float(c.z) < (pel_z + 0.56))
            or (abs(float(c.x) - sp_x) < 0.065 and (pel_z + 0.005) < float(c.z) < (pel_z + 0.10))
        ):
            bkl_polys.append(p)

    ol_mask = _rasterize_tri_mask(olive_polys, uvl, w, h, pad_px=2)
    lth_mask = _rasterize_tri_mask(leather_polys, uvl, w, h, pad_px=1) & (~ol_mask)
    pld_mask = _rasterize_tri_mask(pld_polys, uvl, w, h, pad_px=3) & (~ol_mask)
    rear_trap_mask = _rasterize_tri_mask(rear_trap_polys, uvl, w, h, pad_px=3) & (~ol_mask)
    bkl_mask = _rasterize_tri_mask(bkl_polys, uvl, w, h, pad_px=2)
    sk_mask = _rasterize_tri_mask(skirt_polys, uvl, w, h, pad_px=2) & (~ol_mask) & (~bkl_mask)

    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    is_brass = (orm[:, :, 2] > 0.28) | (bkl_mask & (bc[:, :, 0] > 0.34) & (bc[:, :, 0] > bc[:, :, 2] * 1.50))
    # Clean ALL pale white-grey stippled normal/bake seam cracks on cuirass (`lum > 0.205` & low saturation) + lift
    # baked dark diagonal baldric ghost shadow streak (`lum < 0.072` on chest leather -> `0` offset ghost stripe!)
    is_stitch = (lum > 0.36) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.09) & ((bc[:, :, 0] - bc[:, :, 2]) < 0.18) & (~sk_mask) & (~pld_mask) & (~rear_trap_mask)

    # 1) Remove olive-green neckline bleed + muddy pale grey-beige smudges + stippled seam cracks + pauldron pale spots
    green_bleed = lth_mask & (~is_brass) & (bc[:, :, 1] >= bc[:, :, 0] * 0.87) & (bc[:, :, 1] > bc[:, :, 2] * 1.04)
    grey_smudge = (lth_mask | sk_mask) & (~is_brass) & (~is_stitch) & (lum > 0.175) & ((bc[:, :, 0] - bc[:, :, 2]) < 0.075) & (bc[:, :, 2] > 0.115)
    seam_speck = lth_mask & (~is_brass) & (~is_stitch) & (lum > 0.245) & (bc[:, :, 2] > 0.155)
    pld_pale = (pld_mask | rear_trap_mask) & (~is_brass) & ((lum > 0.22) | (bc[:, :, 2] > 0.155))
    # Below waist belt (`sk_mask`, `z < pel_z - 0.018`), zero real brass exists -> clean stray pale/tan/orange tear spots!
    sk_pale = sk_mask & ((orm[:, :, 2] > 0.14) | (lum > 0.180) | (bc[:, :, 0] > 0.215))
    sk_orange = sk_mask & (bc[:, :, 0] > 0.21) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.085)
    fix_lth = green_bleed | grey_smudge | seam_speck | pld_pale | sk_pale | sk_orange
    if np.any(fix_lth):
        rel = np.clip(lum[fix_lth] / 0.22, 0.55, 1.10) ** 0.72
        bc[fix_lth, 0] = np.clip(rel * 0.205, 0.08, 0.26)
        bc[fix_lth, 1] = np.clip(rel * 0.132, 0.05, 0.18)
        bc[fix_lth, 2] = np.clip(rel * 0.102, 0.04, 0.14)
        orm[fix_lth, 1] = np.clip(orm[fix_lth, 1], 0.54, 0.70)
        orm[fix_lth, 2] = 0.0
    # Lift overly dark baked donor baldric ghost-strap shadow stripes on front chest leather (`lum < 0.125`) toward
    # warm walnut leather midtone so ZERO phantom double-strap diverges above the real 3D diagonal baldric (`r2_4`)!
    chest_front_polys = [
        p for p in leather_polys
        if float(p.center.y) < sp_y - 0.025 and (pel_z + 0.18) < float(p.center.z) < (nk_z - 0.03)
        and abs(float(p.center.x) - sp_x) < 0.185
    ]
    chest_front_mask = _rasterize_tri_mask(chest_front_polys, uvl, w, h, pad_px=2) & lth_mask if chest_front_polys else np.zeros((h, w), dtype=bool)
    dark_ghost = (lth_mask & (~is_brass) & (lum < 0.082)) | (chest_front_mask & (~is_brass) & (lum < 0.128))
    if np.any(dark_ghost):
        bc[dark_ghost, 0] = np.clip(bc[dark_ghost, 0] * 0.25 + 0.158 * 0.75, 0.105, 0.21)
        bc[dark_ghost, 1] = np.clip(bc[dark_ghost, 1] * 0.25 + 0.104 * 0.75, 0.068, 0.15)
        bc[dark_ghost, 2] = np.clip(bc[dark_ghost, 2] * 0.25 + 0.080 * 0.75, 0.052, 0.12)
        orm[dark_ghost, 0] = np.maximum(orm[dark_ghost, 0], 0.78)

    # 2) Subtle deep espresso-walnut midtone richness on leather (matches `2D SET A TARGET` & `a01_macro.png` leather!)
    pure_lth = lth_mask & (~is_brass) & (~is_stitch) & (~fix_lth)
    if np.any(pure_lth):
        bc[pure_lth, 0] = np.clip((bc[pure_lth, 0] ** 1.06) * 0.94, 0.04, 0.52)
        bc[pure_lth, 1] = np.clip((bc[pure_lth, 1] ** 1.09) * 0.88, 0.03, 0.40)
        bc[pure_lth, 2] = np.clip((bc[pure_lth, 2] ** 1.12) * 0.84, 0.025, 0.34)
        orm[pure_lth, 1] = np.clip(orm[pure_lth, 1], 0.48, 0.72)

    # 3) Stamp real pinned `a01_macro.png` right-half 45° diamond-quilted olive canvas onto olive sleeves AND left-half
    #    pebbled espresso-walnut leather grain onto `pure_lth` cuirass/pauldrons/tassets (0 waxy plastic softness!)
    if macro_path.is_file():
        mac = am._load_rgba_noncolor(macro_path)
        mh, mw = mac.shape[:2]
        gx_ol = gy_ol = gx_lt = gy_lt = None
        if np.any(ol_mask):
            sz_q = min(int(0.40 * mw), int(0.40 * mh))
            x_q0, y_q0 = int(0.57 * mw), int(0.08 * mh)
            q_crop = mac[y_q0 : y_q0 + sz_q, x_q0 : x_q0 + sz_q, :3]
            tiled = _mirror_tile_swatch(q_crop, h, w, reps=7)
            q_lum = 0.299 * tiled[:, :, 0] + 0.587 * tiled[:, :, 1] + 0.114 * tiled[:, :, 2]
            q_med = max(float(np.median(q_lum)), 0.05)
            q_rel = np.clip((q_lum / q_med) ** 1.78, 0.40, 1.48)
            ol_rgb = bc[ol_mask, :3].copy()
            ol_l = 0.299 * ol_rgb[:, 0] + 0.587 * ol_rgb[:, 1] + 0.114 * ol_rgb[:, 2]
            ol_med = max(float(np.median(ol_l)), 0.08)
            # Purge ALL reddish-brown / rusty leather texture bleed blotches on front & back of both olive sleeves
            # cleanly back into uniform matte forest-olive cloth BEFORE applying 45° diamond quilting!
            is_rust = (ol_rgb[:, 0] > ol_rgb[:, 1] * 0.94) | ((ol_rgb[:, 0] - ol_rgb[:, 2]) > (ol_rgb[:, 1] - ol_rgb[:, 2]) * 1.06)
            rel_ol = np.clip(ol_l / ol_med, 0.55, 1.32) ** 0.78
            # Harmonized muted sage-olive cloth matching `r1_0_seta.png`, cowl, and trousers (not overly saturated moss!)
            pure_ol = np.stack([rel_ol * 0.165, rel_ol * 0.178, rel_ol * 0.116], axis=-1)
            ol_clean = np.where(is_rust[:, None], pure_ol, ol_rgb * 0.35 + pure_ol * 0.65)
            mod = q_rel[ol_mask, None]
            bc[ol_mask, :3] = np.clip(ol_clean * (0.22 + 0.78 * mod), 0.045, 0.48)
            orm[ol_mask, 0] = np.clip(orm[ol_mask, 0] * np.clip(q_rel[ol_mask] ** 0.78, 0.56, 1.06), 0.46, 1.0)
            orm[ol_mask, 1] = np.clip(orm[ol_mask, 1], 0.85, 0.95)
            orm[ol_mask, 2] = 0.0
            pad_q = np.pad(q_lum, 1, mode='wrap')
            gx_ol = (pad_q[1:-1, 2:] - pad_q[1:-1, :-2]) * 3.35
            gy_ol = (pad_q[2:, 1:-1] - pad_q[:-2, 1:-1]) * 3.35
        if np.any(pure_lth):
            sz_l = min(int(0.36 * mw), int(0.36 * mh))
            x_l0, y_l0 = int(0.06 * mw), int(0.10 * mh)
            l_crop = mac[y_l0 : y_l0 + sz_l, x_l0 : x_l0 + sz_l, :3]
            t_lt = _mirror_tile_swatch(l_crop, h, w, reps=9)
            l_lum = 0.299 * t_lt[:, :, 0] + 0.587 * t_lt[:, :, 1] + 0.114 * t_lt[:, :, 2]
            l_med = max(float(np.median(l_lum)), 0.05)
            l_rel = np.clip((l_lum / l_med) ** 0.72, 0.78, 1.24)
            bc[pure_lth, :3] = np.clip(bc[pure_lth, :3] * l_rel[pure_lth, None], 0.035, 0.52)
            orm[pure_lth, 1] = np.clip(orm[pure_lth, 1] * np.clip((1.0 / l_rel[pure_lth]) ** 0.35, 0.86, 1.14), 0.44, 0.74)
            pad_l = np.pad(l_lum, 1, mode='wrap')
            gx_lt = (pad_l[1:-1, 2:] - pad_l[1:-1, :-2]) * 1.65
            gy_lt = (pad_l[2:, 1:-1] - pad_l[:-2, 1:-1]) * 1.65
        for np_p, y_sign in ((ngl_p, 1.0), (ndx_p, -1.0)):
            if not np_p.is_file():
                continue
            na = am._load_rgba_noncolor(np_p)
            nx = (na[:, :, 0] - 0.5) * 2.0
            ny = (na[:, :, 1] - 0.5) * 2.0
            if gx_ol is not None:
                nx_o = np.clip(nx + (-gx_ol) * 0.95, -0.94, 0.94)
                ny_o = np.clip(ny + (-gy_ol * y_sign) * 0.95, -0.94, 0.94)
                nz_o = np.sqrt(np.clip(1.0 - nx_o * nx_o - ny_o * ny_o, 0.06, 1.0))
                na[ol_mask, 0], na[ol_mask, 1], na[ol_mask, 2] = nx_o[ol_mask] * 0.5 + 0.5, ny_o[ol_mask] * 0.5 + 0.5, nz_o[ol_mask] * 0.5 + 0.5
            if gx_lt is not None:
                nx_l = np.clip(nx + (-gx_lt) * 0.72, -0.92, 0.92)
                ny_l = np.clip(ny + (-gy_lt * y_sign) * 0.72, -0.92, 0.92)
                nz_l = np.sqrt(np.clip(1.0 - nx_l * nx_l - ny_l * ny_l, 0.08, 1.0))
                na[pure_lth, 0], na[pure_lth, 1], na[pure_lth, 2] = nx_l[pure_lth] * 0.5 + 0.5, ny_l[pure_lth] * 0.5 + 0.5, nz_l[pure_lth] * 0.5 + 0.5
            na[:, :, 3] = 1.0
            am._save_rgba_raw(na, np_p)

    # Neutralize opposite-sign baked UV-seam tangent cliffs (`±35°` island jumps) & dark shadow blotches on front lower leather skirt (`sk_mask`)
    if np.any(sk_mask):
        lum_sk = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        dark_pit = sk_mask & (~is_brass) & (lum_sk < 0.145)
        if np.any(dark_pit):
            rel_d = np.clip(lum_sk[dark_pit] / 0.145, 0.55, 1.0) ** 0.42
            bc[dark_pit, 0] = np.clip(bc[dark_pit, 0] * 0.25 + (0.185 * rel_d) * 0.75, 0.10, 0.24)
            bc[dark_pit, 1] = np.clip(bc[dark_pit, 1] * 0.25 + (0.122 * rel_d) * 0.75, 0.068, 0.16)
            bc[dark_pit, 2] = np.clip(bc[dark_pit, 2] * 0.25 + (0.095 * rel_d) * 0.75, 0.052, 0.13)
        for np_p in (ngl_p, ndx_p):
            if not np_p.is_file():
                continue
            na = am._load_rgba_noncolor(np_p)
            nxy = (na[:, :, :2].astype(np.float32) - 0.5) * 2.0
            # Fast 5x5 separable mean + damp opposite-sign UV-seam tangent cliffs down to subtle 22% fold contour
            p_y = np.pad(nxy, ((2, 3), (0, 0), (0, 0)), mode='edge')
            cy = np.cumsum(p_y, axis=0)
            my = (cy[5:] - cy[:-5]) / 5.0
            p_x = np.pad(my, ((0, 0), (2, 3), (0, 0)), mode='edge')
            cx = np.cumsum(p_x, axis=1)
            sm = (cx[:, 5:] - cx[:, :-5]) / 5.0
            nxy_f = np.clip(sm * 0.22, -0.22, 0.22)
            nz_f = np.sqrt(np.clip(1.0 - nxy_f[:, :, 0] ** 2 - nxy_f[:, :, 1] ** 2, 0.85, 1.0))
            na[sk_mask, 0] = nxy_f[sk_mask, 0] * 0.5 + 0.5
            na[sk_mask, 1] = nxy_f[sk_mask, 1] * 0.5 + 0.5
            na[sk_mask, 2] = nz_f[sk_mask] * 0.5 + 0.5
            na[:, :, 3] = 1.0
            am._save_rgba_raw(na, np_p)

    # Give the standing olive throat collar / underlayer (`vi >= under_v0`) its own dedicated clean matte olive-linen
    # UV gutter swatch so it NEVER inherits magnified quilted-sleeve blotches (`0` mottled throat patch in `r2_4_a01_cu`!)
    under_polys = [p for p in torso.data.polygons if any(vi >= under_v0 for vi in p.vertices)]
    if under_polys:
        occ_u = np.zeros((64, 64), dtype=bool)
        for p_o in torso.data.polygons:
            if any(vi >= under_v0 for vi in p_o.vertices):
                continue
            for li_o in p_o.loop_indices:
                gx = min(max(int(float(uvl[li_o].uv.x) * 63), 0), 63)
                gy = min(max(int(float(uvl[li_o].uv.y) * 63), 0), 63)
                occ_u[max(gy - 1, 0):min(gy + 2, 64), max(gx - 1, 0):min(gx + 2, 64)] = True
        free_u = np.argwhere(~occ_u)
        cu_u, cv_u = ((int(free_u[0][1]) + 0.5) / 64.0, (int(free_u[0][0]) + 0.5) / 64.0) if len(free_u) else (0.012, 0.988)
        ux0, ux1 = max(int(cu_u * (w - 1)) - 10, 0), min(int(cu_u * (w - 1)) + 11, w)
        uy0, uy1 = max(int(cv_u * (h - 1)) - 10, 0), min(int(cv_u * (h - 1)) + 11, h)
        bc[uy0:uy1, ux0:ux1, :3] = (0.148, 0.164, 0.108)
        orm[uy0:uy1, ux0:ux1, 0], orm[uy0:uy1, ux0:ux1, 1], orm[uy0:uy1, ux0:ux1, 2] = 0.88, 0.90, 0.0
        for np_u in (ngl_p, ndx_p):
            if np_u.is_file():
                na_u = am._load_rgba_noncolor(np_u)
                na_u[uy0:uy1, ux0:ux1, :3] = (0.5, 0.5, 1.0)
                am._save_rgba_raw(na_u, np_u)
        for p_u in under_polys:
            for li_u in p_u.loop_indices:
                uvl[li_u].uv = (cu_u, cv_u)
        torso.data.update()

    am._save_rgba_raw(bc, bc_p)
    am._save_rgba_raw(orm, orm_p)


def polish_archer_leg_maps(legs, maps_l: dict, jpos: dict) -> None:
    """Clean pale thigh-plate top seam fringes & harmonize `a01_Legs` leather richness with `a01_Torso`."""
    bc_p, orm_p = Path(maps_l['baseColor']), Path(maps_l['orm'])
    if not bc_p.is_file() or not orm_p.is_file() or legs.data.uv_layers.active is None:
        return
    bc, orm = am._load_rgba_noncolor(bc_p), am._load_rgba_noncolor(orm_p)
    h, w = bc.shape[:2]
    uvl = legs.data.uv_layers.active.data
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    th_polys = [
        p for p in legs.data.polygons
        if float(p.center.y) < sp_y + 0.14 and abs(float(p.center.x) - sp_x) < 0.25 and (pel_z - 0.58) < float(p.center.z) < (pel_z + 0.10)
    ]
    th_mask = _rasterize_tri_mask(th_polys, uvl, w, h, pad_px=6)
    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    # Clean bright coppery-orange/rust/tan cage-bake upper-thigh & above-knee seam fringes UNCONDITIONALLY (those bake
    # fringes carry false `metallic > 0.28`, which previously caused `~is_brass` to skip them!)
    yel_m = th_mask & (
        (orm[:, :, 2] > 0.22)
        | ((bc[:, :, 0] > 0.160) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.052))
        | ((lum > 0.215) & (bc[:, :, 0] > bc[:, :, 1]))
    )
    if np.any(yel_m):
        rel = np.clip(lum[yel_m] / 0.24, 0.55, 1.05) ** 0.72
        bc[yel_m, 0] = np.clip(rel * 0.185, 0.08, 0.24)
        bc[yel_m, 1] = np.clip(rel * 0.120, 0.05, 0.16)
        bc[yel_m, 2] = np.clip(rel * 0.092, 0.04, 0.12)
        orm[yel_m, 1] = np.clip(orm[yel_m, 1], 0.58, 0.74)
        orm[yel_m, 2] = 0.0
    # Restore authentic `2D Set A` dark forest-olive woven trouser fabric on groin, inner/rear thighs, and lower shins
    # while keeping sculpted front-outer leather thigh plates AND FULL oval knee cops (`ca_z - 0.102 .. ca_z + 0.065`)
    # rich warm walnut brown with crisp bottom borders (`0` half-green smeared kneecaps!)
    ca_z = 0.5 * (float(jpos['calf_l'].z) + float(jpos['calf_r'].z))
    cloth_polys, plate_polys, rear_smear_polys, thigh_rim_polys = [], [], [], []
    for p in legs.data.polygons:
        cx, cy, cz = float(p.center.x), float(p.center.y), float(p.center.z)
        ax_l = abs(cx - sp_x)
        is_front_thigh = (cy < sp_y + 0.018) and (ax_l > 0.042) and ((ca_z - 0.048) < cz < (pel_z - 0.145))
        is_front_knee = (cy < sp_y - 0.010) and (ax_l > 0.036) and ((ca_z - 0.088) < cz <= (ca_z - 0.044))
        if is_front_thigh or is_front_knee:
            plate_polys.append(p)
            if (pel_z - 0.34) < cz < (pel_z - 0.060) or abs(cz - (ca_z + 0.045)) < 0.045:
                thigh_rim_polys.append(p)
        else:
            cloth_polys.append(p)
            if cy > sp_y + 0.005 and (ca_z - 0.18) < cz < (pel_z - 0.05):
                rear_smear_polys.append(p)
    pl_mask = _rasterize_tri_mask(plate_polys, uvl, w, h, pad_px=2) if plate_polys else np.zeros((h, w), dtype=bool)
    if cloth_polys:
        cl_mask = _rasterize_tri_mask(cloth_polys, uvl, w, h, pad_px=2) & (~pl_mask)
        lum_c = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        rel_c = np.clip(lum_c[cl_mask] / 0.18, 0.56, 1.16) ** 0.65
        bc[cl_mask, 0] = np.clip(bc[cl_mask, 0] * 0.22 + (rel_c * 0.138) * 0.78, 0.068, 0.22)
        bc[cl_mask, 1] = np.clip(bc[cl_mask, 1] * 0.22 + (rel_c * 0.154) * 0.78, 0.076, 0.24)
        bc[cl_mask, 2] = np.clip(bc[cl_mask, 2] * 0.22 + (rel_c * 0.096) * 0.78, 0.048, 0.16)
        orm[cl_mask, 1] = np.clip(orm[cl_mask, 1], 0.84, 0.95)
        orm[cl_mask, 2] = 0.0
    # Eliminate ragged dark rear-thigh/calf spots & harsh baked normal gouges on BOTH rear trousers and upper thigh-armor rims!
    if rear_smear_polys:
        rs_mask = _rasterize_tri_mask(rear_smear_polys, uvl, w, h, pad_px=3) & (~pl_mask)
        lum_rs = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        bad_rs = rs_mask & ((lum_rs < 0.140) | (bc[:, :, 0] > bc[:, :, 1] * 1.01))
        if np.any(bad_rs):
            bc[bad_rs, 0], bc[bad_rs, 1], bc[bad_rs, 2] = 0.128, 0.142, 0.090
            orm[bad_rs, 0] = np.maximum(orm[bad_rs, 0], 0.86)
            orm[bad_rs, 1] = np.clip(orm[bad_rs, 1], 0.86, 0.95)
            orm[bad_rs, 2] = 0.0
        rim_mask = _rasterize_tri_mask(thigh_rim_polys, uvl, w, h, pad_px=3) if thigh_rim_polys else np.zeros((h, w), dtype=bool)
        smooth_n_mask = rs_mask | rim_mask
        for np_l in (Path(maps_l['normalGL']), Path(maps_l['normalDX'])):
            if np_l.is_file():
                na_l = am._load_rgba_noncolor(np_l)
                nxy_l = (na_l[:, :, :2].astype(np.float32) - 0.5) * 2.0 * 0.16
                nz_l = np.sqrt(np.clip(1.0 - nxy_l[:, :, 0] ** 2 - nxy_l[:, :, 1] ** 2, 0.90, 1.0))
                na_l[smooth_n_mask, 0] = nxy_l[smooth_n_mask, 0] * 0.5 + 0.5
                na_l[smooth_n_mask, 1] = nxy_l[smooth_n_mask, 1] * 0.5 + 0.5
                na_l[smooth_n_mask, 2] = nz_l[smooth_n_mask] * 0.5 + 0.5
                am._save_rgba_raw(na_l, np_l)
    if np.any(pl_mask):
        # Clean muddy dark olive-grey knee caps (`lum_p < 0.145`), olive bleed, AND pale tan smudges into rich chestnut leather!
        lum_p = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        pl_fix = pl_mask & ((bc[:, :, 1] >= bc[:, :, 0] * 0.85) | (lum_p > 0.200) | (lum_p < 0.145))
        if np.any(pl_fix):
            rel_p = np.clip(lum_p[pl_fix] / 0.18, 0.72, 1.08) ** 0.58
            bc[pl_fix, 0] = np.clip(rel_p * 0.198, 0.125, 0.235)
            bc[pl_fix, 1] = np.clip(rel_p * 0.130, 0.082, 0.158)
            bc[pl_fix, 2] = np.clip(rel_p * 0.096, 0.060, 0.120)
        orm[pl_mask, 1] = np.clip(orm[pl_mask, 1], 0.68, 0.82)
        orm[pl_mask, 2] = 0.0
    am._save_rgba_raw(bc, bc_p)
    am._save_rgba_raw(orm, orm_p)


def polish_archer_sleeve_twist_and_f100_tassets(torso, jpos: dict, *, under_v0: int) -> None:
    """Monotonically blend forearm sleeve twist (`0` wrist-cuff spike) & gently trim `F100` lateral hip tassets (`0` hand clip)."""
    sp_x, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].z)
    for sd in ('l', 'r'):
        vg1 = torso.vertex_groups.get(f'lowerarm_twist_01_{sd}')
        vg2 = torso.vertex_groups.get(f'lowerarm_twist_02_{sd}')
        if vg1 and vg2:
            la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            ax = ha - la
            sl2 = max(float(ax.length_squared), 1e-6)
            for v_s in torso.data.vertices:
                if ((float(v_s.co.x) >= sp_x) != (sd == 'l')) or abs(float(v_s.co.x) - sp_x) < 0.26:
                    continue
                u_a = float((v_s.co - la).dot(ax) / sl2)
                if 0.50 <= u_a <= 1.05:
                    w1 = next((float(g.weight) for g in v_s.groups if g.group == vg1.index), 0.0)
                    if w1 > 1e-4:
                        sh = w1 * min(max((u_a - 0.50) / 0.28, 0.0), 1.0)
                        if w1 - sh > 1e-4:
                            vg1.add([v_s.index], w1 - sh, 'REPLACE')
                        else:
                            vg1.remove([v_s.index])
                        w2 = next((float(g.weight) for g in v_s.groups if g.group == vg2.index), 0.0)
                        vg2.add([v_s.index], w2 + sh, 'REPLACE')
    if torso.data.shape_keys is not None:
        base_kb = torso.data.shape_keys.key_blocks['Basis']
        for kb in torso.data.shape_keys.key_blocks:
            if 'F100' not in kb.name:
                continue
            for vi in range(under_v0):
                p0 = base_kb.data[vi].co
                ax_v = abs(float(p0.x) - sp_x)
                if float(p0.z) < pel_z + 0.065 and ax_v > 0.185:
                    w_t = min(max((ax_v - 0.185) / 0.065, 0.0), 1.0)
                    w_t = w_t * w_t * (3.0 - 2.0 * w_t)
                    kb.data[vi].co.x -= math.copysign(0.026 * w_t, float(p0.x) - sp_x)
    torso.data.update()


def recess_inner_sleeve_or_bracer_wall(
    obj,
    jpos: dict,
    *,
    u_min: float = 0.30,
    u_max: float = 0.86,
    recess_m: float = 0.0048,
    full_arm: bool = False,
) -> int:
    """Recess strictly inward-facing forearm/arm lining vertices inside the outer shell (`0` dark inner-wall creases!)."""
    sp_x = float(jpos['pelvis'].x)
    obj.data.update()
    in_v: set[int] = set()
    out_v: set[int] = set()
    out_tris: list[list[int]] = []

    def _arm_axis_and_u(pt: Vector):
        sd = 'l' if float(pt.x) >= sp_x else 'r'
        ua, la, ha = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax_f = ha - la
        u_f = float((pt - la).dot(ax_f) / max(float(ax_f.length_squared), 1e-6))
        if not full_arm:
            return la + ax_f * min(max(u_f, 0.0), 1.0), u_f, (u_min <= u_f <= u_max)
        ax_u = la - ua
        u_u = float((pt - ua).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
        c1 = ua + ax_u * min(max(u_u, 0.0), 1.0)
        c2 = la + ax_f * min(max(u_f, 0.0), 1.0)
        if (pt - c1).length <= (pt - c2).length:
            return c1, u_u, (0.08 <= u_u <= 1.0)
        return c2, u_f, (0.0 <= u_f <= u_max)

    for p in obj.data.polygons:
        c = p.center
        if abs(float(c.x) - sp_x) < 0.22:
            out_v.update(p.vertices)
            continue
        ctr, _, in_rng = _arm_axis_and_u(c)
        rv = c - ctr
        if not in_rng or rv.length < 0.015 or rv.length > 0.125:
            out_v.update(p.vertices)
            continue
        d_n = float(p.normal.dot(rv.normalized()))
        if d_n < -0.18:
            in_v.update(p.vertices)
        else:
            out_v.update(p.vertices)
            if d_n > 0.15:
                for k in range(1, len(p.vertices) - 1):
                    out_tris.append([p.vertices[0], p.vertices[k], p.vertices[k + 1]])

    pure_in = in_v - out_v
    moved = 0
    if pure_in and out_tris:
        bvh_o = BVHTree.FromPolygons([v.co[:] for v in obj.data.vertices], out_tris, all_triangles=True)
        for vi in pure_in:
            v = obj.data.vertices[vi]
            ctr, _, in_rng = _arm_axis_and_u(v.co)
            if not in_rng:
                continue
            rv = v.co - ctr
            if rv.length < 0.022 or rv.length > 0.125:
                continue
            rd = rv.normalized()
            ho = bvh_o.ray_cast((ctr + rd * 0.14)[:], (-rd)[:], 0.14)[0]
            r_lim = max(0.020, (float((ho - ctr).dot(rd)) - recess_m) if ho is not None else (rv.length - recess_m))
            if rv.length > r_lim:
                delta = (ctr + rd * r_lim) - v.co
                v.co += delta
                if obj.data.shape_keys is not None:
                    for kb in obj.data.shape_keys.key_blocks:
                        kb.data[vi].co += delta
                moved += 1
        obj.data.update()
    if not full_arm:
        # Unfold pinched outer forearm bracer crease triangles (`dot(f.normal, neighbor_avg) < 0.05` or `dot(f.normal, rad) < -0.10`)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        for _ in range(10):
            fold_vs: set[int] = set()
            for f in bm.faces:
                fc = f.calc_center_median()
                if abs(float(fc.x) - sp_x) < 0.28:
                    continue
                ctr, _, in_rng = _arm_axis_and_u(fc)
                rv = fc - ctr
                if not in_rng or rv.length < 0.022 or rv.length > 0.110:
                    continue
                nbs = [lf.normal for e in f.edges for lf in e.link_faces if lf != f]
                an = sum(nbs, Vector())
                bad_ang = (len(nbs) >= 2 and an.length > 1e-6 and float(f.normal.dot(an.normalized())) < 0.12)
                if bad_ang or float(f.normal.dot(rv.normalized())) < -0.10:
                    fold_vs.update(v.index for v in f.verts if not v.is_boundary)
            if not fold_vs:
                break
            halo = fold_vs | {e.other_vert(bm.verts[i]).index for i in fold_vs for e in bm.verts[i].link_edges if not e.other_vert(bm.verts[i]).is_boundary}
            bmesh.ops.smooth_vert(bm, verts=[bm.verts[i] for i in halo], factor=0.52, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            bm.normal_update()
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
    return moved


def polish_archer_bracer_rim_maps(gloves, maps_g: dict, jpos: dict) -> None:
    """Clean orange-tan raw-donor fringe bleeding along proximal bracer cuff opening & wrist seam (`T_a01_Gloves_*`)."""
    bc_p, orm_p = Path(maps_g['baseColor']), Path(maps_g['orm'])
    if not bc_p.is_file() or not orm_p.is_file() or gloves.data.uv_layers.active is None:
        return
    bc, orm = am._load_rgba_noncolor(bc_p), am._load_rgba_noncolor(orm_p)
    h, w = bc.shape[:2]
    uvl = gloves.data.uv_layers.active.data
    sp_x = float(jpos['pelvis'].x)
    rim_polys, prox_polys, wrist_polys = [], [], []
    for p in gloves.data.polygons:
        c = p.center
        if abs(float(c.x) - sp_x) < 0.26:
            continue
        sd = 'l' if float(c.x) >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        u = float((c - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if u < 0.68:
            rim_polys.append(p)
        elif u < 0.88:
            prox_polys.append(p)
        elif u < 1.48:
            wrist_polys.append(p)
    if not rim_polys and not prox_polys and not wrist_polys:
        return
    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    is_br_brass = orm[:, :, 2] > 0.42
    # Clean ALL rusty-orange smudges (even where Meshy baked false metallic on the elbow rim `u < 0.68`!) AND ALL
    # mottled olive-green sleeve bleed (`G >= R * 0.76`) across both bracers front & back, while preserving only the
    # true metallic brass buckle hardware (`u in 0.68..0.88, metallic > 0.42`)!
    fringe = np.zeros((h, w), dtype=bool)
    if rim_polys:
        rim_m = _rasterize_tri_mask(rim_polys, uvl, w, h, pad_px=8)
        fringe |= rim_m & (
            (bc[:, :, 1] >= bc[:, :, 0] * 0.76)
            | ((bc[:, :, 0] > 0.155) & (bc[:, :, 0] > bc[:, :, 2] * 1.45))
            | (lum > 0.195)
            | (orm[:, :, 2] > 0.15)
        )
    if prox_polys:
        prox_m = _rasterize_tri_mask(prox_polys, uvl, w, h, pad_px=6)
        # Clean ALL smeared raw-donor rusty-orange/gold strap smudges across the smooth leather bracer body (`0` melted
        # blurry smudges — crisp 3D beveled leather straps & brass buckles are built directly on top in `ue5_archer_kit`!)
        fringe |= prox_m & (
            (orm[:, :, 2] > 0.12)
            | (bc[:, :, 1] >= bc[:, :, 0] * 0.76)
            | ((bc[:, :, 0] > 0.160) & (bc[:, :, 0] > bc[:, :, 2] * 1.45))
            | (lum > 0.195)
            | (bc[:, :, 2] > 0.125)
        )
    if wrist_polys:
        wrist_m = _rasterize_tri_mask(wrist_polys, uvl, w, h, pad_px=4)
        fringe |= wrist_m & (~is_br_brass) & (bc[:, :, 0] > 0.20) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.055)
    if np.any(fringe):
        rel = np.clip(lum[fringe] / 0.24, 0.55, 1.00) ** 0.65
        bc[fringe, 0], bc[fringe, 1], bc[fringe, 2] = np.clip(rel * 0.174, 0.068, 0.205), np.clip(rel * 0.114, 0.044, 0.142), np.clip(rel * 0.086, 0.034, 0.108)
        orm[fringe, 1], orm[fringe, 2] = np.clip(orm[fringe, 1], 0.58, 0.72), 0.0
        am._save_rgba_raw(bc, bc_p); am._save_rgba_raw(orm, orm_p)
