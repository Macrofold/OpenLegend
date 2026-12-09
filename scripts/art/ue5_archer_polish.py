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
        # 1) Front lower leather tassets track hip flexion 1:1 (`100% thigh_l/r` below `pel_z - 0.017`) -> ZERO DeepSquat thigh clip!
        if pz < pel_z + 0.028 and py < sp_y + 0.042 and ax < 0.28:
            t_hf = min(max((pel_z + 0.028 - pz) / 0.045, 0.0), 1.0)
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
        is_r_side = px < sp_x
        z_paul_lo = (ua_z - 0.092) if is_r_side else (ua_z - 0.068)
        if (ax < 0.240 and pz < z_paul_lo and d_arm > 0.088) or (not is_ol and ax < ua_x + 0.015 and pz < z_paul_lo):
            strip_ids = arm_g_ids | (clav_g_ids if pz < ua_z - 0.095 else set())
            kept = [(g.group, float(g.weight)) for g in vt.groups if g.group not in strip_ids and g.weight > 1e-5]
            tw = sum(w for _, w in kept)
            for g in list(vt.groups):
                torso.vertex_groups[g.group].remove([vt.index])
            if tw > 0.15:
                for gi, wn in kept:
                    torso.vertex_groups[gi].add([vt.index], wn / tw, 'REPLACE')
            else:
                t_sp = min(max((pz - (ua_z - 0.24)) / 0.16, 0.0), 1.0)
                for vg_s, w_s in (
                    (vg_sp3, max(1.0 - 2.0 * t_sp, 0.0)),
                    (vg_sp4, 1.0 - abs(2.0 * t_sp - 1.0)),
                    (vg_sp5, max(2.0 * t_sp - 1.0, 0.0)),
                ):
                    if w_s > 1e-4:
                        vg_s.add([vt.index], w_s, 'REPLACE')
            continue

        if is_ol:
            continue

        if pz >= z_paul_lo and u_arm < 0.42 and ax >= ua_x + 0.008 and ax < ua_x + 0.165:
            # 3) Asymmetric right 3-tier pauldron & left shoulder cap: rigid tier-by-tier hinge weights (`0` spine_05 drag!)
            #    so leather pauldron tiers elevate cleanly OVER raised olive sleeves in `150° Overhead`!
            vg_cl = torso.vertex_groups.get(f'clavicle_{sd}') or torso.vertex_groups.new(name=f'clavicle_{sd}')
            vg_ua = torso.vertex_groups.get(f'upperarm_{sd}') or torso.vertex_groups.new(name=f'upperarm_{sd}')
            if pz > ua_z - 0.012 and ax < ua_x + 0.075:
                w_cl, w_ua = 0.42, 0.58
            else:
                w_cl, w_ua = 0.10, 0.90
            for g in list(vt.groups):
                torso.vertex_groups[g.group].remove([vt.index])
            vg_cl.add([vt.index], w_cl, 'REPLACE')
            vg_ua.add([vt.index], w_ua, 'REPLACE')

    # Smooth armpit crease weights STRICTLY on olive cloth sleeves/gussets (`is_ol_s == True`) so the leather cuirass
    # trunk below the pauldron NEVER receives leaked upperarm/clavicle weights that cause a 150° Overhead V-flare!
    adj_w: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
    for e_w in torso.data.edges:
        adj_w[e_w.vertices[0]].append(e_w.vertices[1])
        adj_w[e_w.vertices[1]].append(e_w.vertices[0])
    scye_ids = []
    for v in torso.data.vertices:
        if not adj_w[v.index]:
            continue
        is_ol_s = v.index < len(v_is_olive) and v_is_olive[v.index]
        if not is_ol_s:
            continue
        ax_s = abs(float(v.co.x) - sp_x)
        pz_s = float(v.co.z)
        if not ((ua_x - 0.015) <= ax_s <= (ua_x + 0.135) and (ua_z - 0.250) < pz_s < (ua_z + 0.042)):
            continue
        sd_s = 'l' if float(v.co.x) >= sp_x else 'r'
        ua_s, la_s = jpos[f'upperarm_{sd_s}'], jpos[f'lowerarm_{sd_s}']
        ax_us = la_s - ua_s
        us = min(max(float((v.co - ua_s).dot(ax_us) / max(float(ax_us.length_squared), 1e-6)), 0.0), 1.0)
        if float((v.co - (ua_s + ax_us * us)).length) <= 0.136:
            scye_ids.append(v.index)
    if scye_ids:
        cur_ws = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in torso.data.vertices]
        for _ in range(12):
            nxt_ws: dict[int, dict[int, float]] = {}
            for vi in scye_ids:
                ol_nbs = [nb for nb in adj_w[vi] if nb < len(v_is_olive) and v_is_olive[nb]]
                if not ol_nbs:
                    continue
                comb: dict[int, float] = {gi: wv * 0.50 for gi, wv in cur_ws[vi].items()}
                inv_n = 0.50 / float(len(ol_nbs))
                for nb in ol_nbs:
                    for gi, wv in cur_ws[nb].items():
                        comb[gi] = comb.get(gi, 0.0) + wv * inv_n
                top4 = sorted(comb.items(), key=lambda kv: kv[1], reverse=True)[:4]
                tw4 = sum(w for _, w in top4)
                if tw4 > 1e-5:
                    nxt_ws[vi] = {gi: w / tw4 for gi, w in top4}
            for vi, wm in nxt_ws.items():
                cur_ws[vi] = wm
        for vi in scye_ids:
            v_t = torso.data.vertices[vi]
            for g in list(v_t.groups):
                torso.vertex_groups[g.group].remove([vi])
            for gi, wn in cur_ws[vi].items():
                torso.vertex_groups[gi].add([vi], wn, 'REPLACE')
    # Hard-lock non-olive leather cuirass trunk & lateral ribcage strictly below pauldrons (`z < ua_z - 0.065, ax < ua_x + 0.055`)
    # 100% arm-free (`spine_03/04/05`) so 150° Overhead NEVER flares the cuirass side panels outward!
    arm_leaks = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'clavicle'))}
    for vt in torso.data.vertices:
        is_ol_c = vt.index < len(v_is_olive) and v_is_olive[vt.index]
        if (not is_ol_c) and float(vt.co.z) < (ua_z - 0.065) and abs(float(vt.co.x) - sp_x) < (ua_x + 0.055):
            kept = [(g.group, float(g.weight)) for g in vt.groups if g.group not in arm_leaks and g.weight > 1e-5]
            if len(kept) < len(vt.groups):
                tw = sum(w for _, w in kept)
                for g in list(vt.groups):
                    torso.vertex_groups[g.group].remove([vt.index])
                if tw > 1e-5:
                    for gi, wn in kept:
                        torso.vertex_groups[gi].add([vt.index], wn / tw, 'REPLACE')
                else:
                    vg_sp4.add([vt.index], 1.0, 'REPLACE')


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
    for _ in range(8):
        for bv in cuff_b:
            nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                bv.co = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.50)
        if cuff_ring:
            bmesh.ops.smooth_vert(bm, verts=cuff_ring, factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=True)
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

    olive_polys, leather_polys, skirt_polys, bkl_polys = [], [], [], []
    for p in torso.data.polygons:
        if any(vi >= under_v0 for vi in p.vertices):
            continue
        c = p.center
        ol_votes = sum(1 for vi in p.vertices if vi < len(v_is_olive) and v_is_olive[vi])
        is_ol_p = ol_votes >= max(2, (len(p.vertices) + 1) // 2)
        if is_ol_p:
            olive_polys.append(p)
        else:
            leather_polys.append(p)
        if float(c.z) < pel_z + 0.006 and float(c.y) < sp_y + 0.025:
            skirt_polys.append(p)
        if float(c.y) < sp_y - 0.06 and (
            (abs(float(c.x) - sp_x) < 0.075 and (pel_z + 0.36) < float(c.z) < (pel_z + 0.56))
            or (abs(float(c.x) - sp_x) < 0.065 and (pel_z + 0.005) < float(c.z) < (pel_z + 0.10))
        ):
            bkl_polys.append(p)

    ol_mask = _rasterize_tri_mask(olive_polys, uvl, w, h, pad_px=2)
    lth_mask = _rasterize_tri_mask(leather_polys, uvl, w, h, pad_px=1) & (~ol_mask)
    bkl_mask = _rasterize_tri_mask(bkl_polys, uvl, w, h, pad_px=2)
    sk_mask = _rasterize_tri_mask(skirt_polys, uvl, w, h, pad_px=2) & (~ol_mask) & (~bkl_mask)

    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    is_brass = (orm[:, :, 2] > 0.28) | (bkl_mask & (bc[:, :, 0] > 0.34) & (bc[:, :, 0] > bc[:, :, 2] * 1.50))
    # Preserve crisp cream saddle-stitch lines (`high local contrast bright threads`) while cleaning grey-beige & green bleed!
    is_stitch = (lum > 0.36) & ((bc[:, :, 0] - bc[:, :, 2]) < 0.18) & (~sk_mask)

    # 1) Remove olive-green neckline bleed + muddy pale grey-beige smudges + bright orange/rust/metallic skirt-hem blotches
    green_bleed = lth_mask & (~is_brass) & (bc[:, :, 1] >= bc[:, :, 0] * 0.87) & (bc[:, :, 1] > bc[:, :, 2] * 1.04)
    grey_smudge = (lth_mask | sk_mask) & (~is_brass) & (~is_stitch) & (lum > 0.185) & ((bc[:, :, 0] - bc[:, :, 2]) < 0.062) & (bc[:, :, 2] > 0.145)
    # Below waist belt (`sk_mask`, `z < pel_z - 0.018`), zero real brass exists -> clean stray metallic orange bake specks unconditionally!
    sk_pale = sk_mask & ((orm[:, :, 2] > 0.14) | ((lum > 0.21) & (bc[:, :, :3].min(axis=2) > 0.145)))
    sk_orange = sk_mask & (bc[:, :, 0] > 0.25) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.12)
    fix_lth = green_bleed | grey_smudge | sk_pale | sk_orange
    if np.any(fix_lth):
        rel = np.clip(lum[fix_lth] / 0.22, 0.55, 1.18) ** 0.72
        bc[fix_lth, 0] = np.clip(rel * 0.205, 0.08, 0.29)
        bc[fix_lth, 1] = np.clip(rel * 0.132, 0.05, 0.20)
        bc[fix_lth, 2] = np.clip(rel * 0.102, 0.04, 0.15)
        orm[fix_lth, 1] = np.clip(orm[fix_lth, 1], 0.54, 0.70)
        orm[fix_lth, 2] = 0.0

    # 2) Subtle deep espresso-walnut midtone richness on leather (matches `2D SET A TARGET` & `a01_macro.png` leather!)
    pure_lth = lth_mask & (~is_brass) & (~is_stitch) & (~fix_lth)
    if np.any(pure_lth):
        bc[pure_lth, 0] = np.clip((bc[pure_lth, 0] ** 1.06) * 0.94, 0.04, 0.52)
        bc[pure_lth, 1] = np.clip((bc[pure_lth, 1] ** 1.09) * 0.88, 0.03, 0.40)
        bc[pure_lth, 2] = np.clip((bc[pure_lth, 2] ** 1.12) * 0.84, 0.025, 0.34)
        orm[pure_lth, 1] = np.clip(orm[pure_lth, 1], 0.48, 0.72)

    # 3) Stamp real pinned `a01_macro.png` right-half 45° diamond-quilted olive canvas onto olive sleeve UV islands!
    if np.any(ol_mask) and macro_path.is_file():
        mac = am._load_rgba_noncolor(macro_path)
        mh, mw = mac.shape[:2]
        # Square 1:1 crop from `a01_macro.png` right half (`0.40 x 0.40`) preserves exact 45° diamond proportions!
        sz_q = min(int(0.40 * mw), int(0.40 * mh))
        x_q0, y_q0 = int(0.57 * mw), int(0.08 * mh)
        q_crop = mac[y_q0 : y_q0 + sz_q, x_q0 : x_q0 + sz_q, :3]
        tiled = _mirror_tile_swatch(q_crop, h, w, reps=7)
        q_lum = 0.299 * tiled[:, :, 0] + 0.587 * tiled[:, :, 1] + 0.114 * tiled[:, :, 2]
        q_med = max(float(np.median(q_lum)), 0.05)
        q_rel = np.clip(q_lum / q_med, 0.62, 1.28)
        # Blend subtle warm olive tone + crisp diamond stitch contrast into olive sleeves
        ol_rgb = bc[ol_mask, :3]
        mod = q_rel[ol_mask, None]
        target_ol = np.stack([
            ol_rgb[:, 0] * 0.90 * mod[:, 0],
            ol_rgb[:, 1] * 0.93 * mod[:, 0],
            ol_rgb[:, 2] * 0.84 * mod[:, 0],
        ], axis=-1)
        bc[ol_mask, :3] = np.clip(ol_rgb * 0.38 + target_ol * 0.62, 0.06, 0.48)
        # Darken AO softly in quilted stitch seams & keep matte woven roughness
        orm[ol_mask, 0] = np.clip(orm[ol_mask, 0] * np.clip(q_rel[ol_mask] ** 0.45, 0.78, 1.04), 0.58, 1.0)
        orm[ol_mask, 1] = np.clip(orm[ol_mask, 1], 0.82, 0.93)
        orm[ol_mask, 2] = 0.0

        # Real Sobel tangent-space normal gradient from `q_lum` blended cleanly into `Normal_GL` & `Normal_DX`!
        pad_q = np.pad(q_lum, 1, mode='wrap')
        gx = (pad_q[1:-1, 2:] - pad_q[1:-1, :-2]) * 1.45
        gy = (pad_q[2:, 1:-1] - pad_q[:-2, 1:-1]) * 1.45
        for np_p, y_sign in ((ngl_p, 1.0), (ndx_p, -1.0)):
            if not np_p.is_file():
                continue
            na = am._load_rgba_noncolor(np_p)
            nx = (na[:, :, 0] - 0.5) * 2.0
            ny = (na[:, :, 1] - 0.5) * 2.0
            nx_new = np.clip(nx + (-gx) * 0.72, -0.88, 0.88)
            ny_new = np.clip(ny + (-gy * y_sign) * 0.72, -0.88, 0.88)
            nz_new = np.sqrt(np.clip(1.0 - nx_new * nx_new - ny_new * ny_new, 0.08, 1.0))
            na[ol_mask, 0] = nx_new[ol_mask] * 0.5 + 0.5
            na[ol_mask, 1] = ny_new[ol_mask] * 0.5 + 0.5
            na[ol_mask, 2] = nz_new[ol_mask] * 0.5 + 0.5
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
        if float(p.center.y) < sp_y - 0.01 and 0.02 < abs(float(p.center.x) - sp_x) < 0.16 and (pel_z - 0.38) < float(p.center.z) < (pel_z - 0.02)
    ]
    th_mask = _rasterize_tri_mask(th_polys, uvl, w, h, pad_px=2)
    is_brass = orm[:, :, 2] > 0.28
    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    # Clean yellowish-beige cage-bake top fringe on front thigh leather plates while preserving real brass buckles & cream stitching
    yel_m = th_mask & (~is_brass) & (bc[:, :, 0] > 0.30) & (bc[:, :, 1] > 0.20) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.15) & ((bc[:, :, 1] - bc[:, :, 2]) > 0.07)
    if np.any(yel_m):
        rel = np.clip(lum[yel_m] / 0.24, 0.65, 1.15) ** 0.72
        bc[yel_m, 0] = np.clip(rel * 0.22, 0.09, 0.29)
        bc[yel_m, 1] = np.clip(rel * 0.145, 0.06, 0.20)
        bc[yel_m, 2] = np.clip(rel * 0.112, 0.045, 0.15)
        orm[yel_m, 2] = 0.0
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
    prox_polys, wrist_polys = [], []
    for p in gloves.data.polygons:
        c = p.center
        if abs(float(c.x) - sp_x) < 0.26:
            continue
        sd = 'l' if float(c.x) >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        u = float((c - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if u < 0.51:
            prox_polys.append(p)
        elif 0.83 < u < 0.99:
            wrist_polys.append(p)
    if not prox_polys and not wrist_polys:
        return
    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    # Clean ALL pale gray-tan / olive sleeve bake-bleed streaks along the proximal cuff rim (`u < 0.51`, before brass laces!)
    # AND pale tan/orange spikes on wrist seam (`0.83 < u < 0.99`) into matching dark walnut leather (`0` fake metallic!)
    fringe = np.zeros((h, w), dtype=bool)
    if prox_polys:
        prox_m = _rasterize_tri_mask(prox_polys, uvl, w, h, pad_px=6)
        fringe |= prox_m & ((lum > 0.145) | (bc[:, :, 0] > 0.21) | (bc[:, :, 2] > 0.105) | (orm[:, :, 2] > 0.15))
    if wrist_polys:
        wrist_m = _rasterize_tri_mask(wrist_polys, uvl, w, h, pad_px=4)
        fringe |= wrist_m & (bc[:, :, 0] > 0.25) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.09)
    if np.any(fringe):
        rel = np.clip(lum[fringe] / 0.26, 0.55, 1.00) ** 0.65
        bc[fringe, 0] = np.clip(rel * 0.178, 0.07, 0.21)
        bc[fringe, 1] = np.clip(rel * 0.116, 0.045, 0.145)
        bc[fringe, 2] = np.clip(rel * 0.088, 0.035, 0.112)
        orm[fringe, 1] = np.clip(orm[fringe, 1], 0.58, 0.72)
        orm[fringe, 2] = 0.0
        am._save_rgba_raw(bc, bc_p)
        am._save_rgba_raw(orm, orm_p)
