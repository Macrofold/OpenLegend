#!/usr/bin/env python3
"""Tailoring, fold, hardware, and material polish helpers for UE 5.8 Wayfarer (`g01`-`g05`).

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm locked `ue5-character-v2` rest space):
  - `g01`: brown-piped split V-neck rim framing the upper X-tie inside `g02`'s V-opening, plus subtle anatomical
    elbow/forearm linen drape breaks (without disturbing wrist-cuff clearance or `over_plate` morphs).
  - `g02`: snug waist taper + subtle center-front V-point hem dip; preserved native brown leather armhole bindings
    (`rim_armhole_l/r`, seated proud of quilted wool across all 9 builds); flat matte brown leather front plackets
    meeting cleanly at the bottom hem over a dark-brown inner leather backing tongue behind all 6 laced eyelet rows;
    preserved horizontal waist cord + raised matte brown leather side cinch straps & front-lateral antique-brass
    buckles at the natural waist; full-height 3D diamond quilting pillows up through upper chest & shoulders.
  - `g03`: fine `2x`-density un-stretched diagonal herringbone weave (zero vertical corduroy striping) with tailored
    horizontal stitched knee-reinforcement panel seams above/below knee, subtle 3D knee folds, and gathered/bloused
    ankle cloth pleats resting cleanly above the `g04` folded boot cuff.
  - `g04`: preserves native `g04-normal.png` horizontal ankle/instep compression folds & stitched seams (filtering
    ONLY the bottom `v < 0.15` sole-edge comb artifact) with worn dark espresso/chestnut patina + matte-satin
    roughness (`0.56-0.76`, zero plastic rainboot wipe); adds 3D stepped folded-over top cuff band, sculpted instep
    folds, sleek toe silhouette, flatter buckled ankle strap, and front-lateral visible antique-brass buckle.
  - `g05`: restores visible folded hood bulk framing BOTH sides of the neck/collarbones in Front view behind a
    full-scale (`1.22x`) antique-bronze penannular ring-pin brooch, plus soft vertical inner drape flutes while
    maintaining strict `>= 8 mm` clearance outside all 9 updated `(M, F)` heads and necks.
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import ue5_wardrobe_core as wc
import ue5_wardrobe_templates as wt


def _box_mean(arr3: np.ndarray, rad: int) -> np.ndarray:
    """Separable reflect-padded box mean over `(H, W, C)` array."""
    py = np.pad(arr3, ((rad, rad + 1), (0, 0), (0, 0)), mode='reflect')
    cy = np.cumsum(py, axis=0)
    by = (cy[2 * rad + 1 :] - cy[: -(2 * rad + 1)]) / float(2 * rad + 1)
    px = np.pad(by, ((0, 0), (rad, rad + 1), (0, 0)), mode='reflect')
    cx = np.cumsum(px, axis=1)
    return (cx[:, 2 * rad + 1 :] - cx[:, : -(2 * rad + 1)]) / float(2 * rad + 1)


def calibrate_g02_wool_and_trim_maps(bc_arr: np.ndarray, orm_arr: np.ndarray, v_cut: int) -> tuple[np.ndarray, np.ndarray]:
    """Calibrate `g02` wool (`:v_cut`) to deep matte olive-moss & leather trim (`v_cut:`) to dark matte walnut."""
    w_rgb = bc_arr[:v_cut, :, :3]
    is_brn = (w_rgb[:, :, 0] > w_rgb[:, :, 1] * 1.24) & (w_rgb[:, :, 0] > w_rgb[:, :, 2] * 1.48)
    lin_w = garment_bake.srgb_to_linear(w_rgb).astype(np.float64)
    # Deepen and enrich toward Set-A matte olive-moss wool while preserving 100% of diamond stitch lines & weave.
    olive_lin = np.clip(lin_w * np.array([0.72, 0.78, 0.56], dtype=np.float64)[None, None, :], 0.004, 0.38)
    olive_srgb = garment_bake.linear_to_srgb(olive_lin.astype(np.float32))
    bc_arr[:v_cut, :, :3] = np.where(is_brn[:, :, None], w_rgb * 0.85, olive_srgb)

    tr = bc_arr[v_cut:, :, :3]
    tr_lum = (0.299 * tr[:, :, 0] + 0.587 * tr[:, :, 1] + 0.114 * tr[:, :, 2])[:, :, None]
    rel_tr = np.clip(tr_lum / max(float(np.median(tr_lum)), 0.08), 0.55, 1.32) ** 0.78
    bc_arr[v_cut:, :, :3] = np.clip(rel_tr * np.array([0.148, 0.090, 0.056], dtype=np.float32)[None, None, :], 0.035, 0.26)
    # Matte worn saddle leather (`0.60-0.74`, never plastic gloss) + matte fulled wool (`0.88-0.95`).
    orm_arr[v_cut:, :, 1] = np.clip(orm_arr[v_cut:, :, 1] * 0.96, 0.60, 0.74)
    orm_arr[:v_cut, :, 1] = np.clip(orm_arr[:v_cut, :, 1], 0.88, 0.95)
    return bc_arr, orm_arr


def process_g03_herringbone_and_knee_seams(col: np.ndarray, n_gl: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Refine `g03` to fine `2x` un-stretched diagonal herringbone twill + tailored horizontal stitched knee panels."""
    h, w = col.shape[0], col.shape[1]
    # 1) Heal old square dotted knee patches cleanly first from clean adjacent twill.
    for u0, u1, src_u0 in ((0.024, 0.214, 0.246), (0.524, 0.714, 0.746)):
        c0, c1, sc0 = int(round(u0 * w)), int(round(u1 * w)), int(round(src_u0 * w))
        r0, r1 = int(round(0.300 * h)), int(round(0.580 * h))
        bw, bh = c1 - c0, r1 - r0
        wy = np.minimum(np.minimum(np.arange(bh) / 14.0, np.arange(bh)[::-1] / 14.0), 1.0)[:, None, None]
        wx = np.minimum(np.minimum(np.arange(bw) / 14.0, np.arange(bw)[::-1] / 14.0), 1.0)[None, :, None]
        wb = np.clip(wx * wy, 0.0, 1.0).astype(np.float32)
        col[r0:r1, c0:c1, :3] = col[r0:r1, c0:c1, :3] * (1.0 - wb) + col[r0:r1, sc0 : sc0 + bw, :3] * wb
        n_gl[r0:r1, c0:c1, :3] = n_gl[r0:r1, c0:c1, :3] * (1.0 - wb) + n_gl[r0:r1, sc0 : sc0 + bw, :3] * wb

    # 2) Extract pure interior herringbone swatch (`2x` finer spatial scale -> ZERO coarse vertical corduroy striping!)
    # while preserving low-frequency native seam/fly/waistband detail via frequency split.
    lin_raw = garment_bake.srgb_to_linear(col[:, :, :3]).astype(np.float64)
    low_c = _box_mean(lin_raw, rad=10)
    sw_c = lin_raw[int(0.10 * h) : int(0.35 * h), int(0.27 * w) : int(0.45 * w), :]
    sw_n = (n_gl[int(0.10 * h) : int(0.35 * h), int(0.27 * w) : int(0.45 * w), :2].astype(np.float64) - 0.5) * 2.0
    sw_c_hp = sw_c / np.maximum(_box_mean(sw_c, rad=10), 0.008)
    # Downsample swatch 2x (halves herringbone column period from ~10 mm to ~4-5 mm fine wool!) and tile seamlessly.
    sw_c2 = sw_c_hp[::2, ::2, :]
    sw_n2 = sw_n[::2, ::2, :]
    # Mirror-tile so tile boundaries have zero jump.
    mt_c = np.concatenate([sw_c2, sw_c2[:, ::-1, :]], axis=1)
    mt_c = np.concatenate([mt_c, mt_c[::-1, :, :]], axis=0)
    mt_n = np.concatenate([sw_n2, sw_n2[:, ::-1, :]], axis=1)
    mt_n = np.concatenate([mt_n, mt_n[::-1, :, :]], axis=0)
    th, tw = mt_c.shape[0], mt_c.shape[1]
    fine_c = np.tile(mt_c, (h // th + 2, w // tw + 2, 1))[:h, :w, :]
    fine_n = np.tile(mt_n, (h // th + 2, w // tw + 2, 1))[:h, :w, :]

    # Keep native low-frequency seams/fly/waistband shading (`low_c`) + crisp fine `2x` herringbone twill texture.
    lin_g3 = low_c * (np.clip(fine_c, 0.65, 1.42) ** 1.38)
    lum_g3 = (0.2126 * lin_g3[:, :, 0] + 0.7152 * lin_g3[:, :, 1] + 0.0722 * lin_g3[:, :, 2])[:, :, None]
    desat_g3 = lin_g3 * 0.62 + lum_g3 * 0.38
    med_g3 = max(float(np.median(lum_g3)), 0.015)
    taupe_g3 = med_g3 * ((desat_g3 / med_g3) ** 1.12) * np.array([1.22, 1.12, 1.00], dtype=np.float64)[None, None, :]

    # Preserve native structural seam normals (`rad=4` low-pass of `n_gl`) + crisp fine herringbone normal (`0.64`).
    nxy_raw = (n_gl[:, :, :2].astype(np.float64) - 0.5) * 2.0
    nxy_seam = _box_mean(nxy_raw, rad=4)
    nxy3 = np.clip(nxy_seam * 0.88 + fine_n * 0.64, -0.74, 0.74)

    # 3) Tailored horizontal stitched knee-reinforcement panel seams above (`V=0.565`) & below (`V=0.385`) knee
    # across each front leg panel (`U in [0.02, 0.24]` and `[0.52, 0.74]`), matching Set A!
    for v_seam, sign_step in ((0.385, 1.0), (0.565, -1.0)):
        ry = int(round(v_seam * h))
        for u_lo, u_hi in ((0.020, 0.245), (0.520, 0.745)):
            c0, c1 = int(round(u_lo * w)), int(round(u_hi * w))
            # Crisp recessed horizontal tailor seam groove (4 px dark shadow + crisp normal bevel + fine stitch dashes).
            taupe_g3[ry - 2 : ry + 2, c0:c1, :] *= 0.70
            nxy3[ry - 3 : ry, c0:c1, 1] = np.clip(nxy3[ry - 3 : ry, c0:c1, 1] + 0.44 * sign_step, -0.82, 0.82)
            nxy3[ry + 1 : ry + 4, c0:c1, 1] = np.clip(nxy3[ry + 1 : ry + 4, c0:c1, 1] - 0.44 * sign_step, -0.82, 0.82)
            st_y = ry + (5 if sign_step > 0 else -5)
            xs_d = np.arange(c0, c1)
            dash = ((xs_d % 10) < 5)
            taupe_g3[st_y : st_y + 2, c0:c1, :][:, dash, :] *= 0.76
    # Slightly richer knee-panel reinforcement tone (`0.91x`) between the two horizontal seams on front legs.
    r_k0, r_k1 = int(round(0.388 * h)), int(round(0.562 * h))
    for u_lo, u_hi in ((0.020, 0.245), (0.520, 0.745)):
        c0, c1 = int(round(u_lo * w)), int(round(u_hi * w))
        taupe_g3[r_k0:r_k1, c0:c1, :] *= 0.91

    col[:, :, :3] = garment_bake.linear_to_srgb(np.clip(taupe_g3, 0.008, 0.45).astype(np.float32))
    nz3 = np.sqrt(np.clip(1.0 - nxy3[:, :, 0] ** 2 - nxy3[:, :, 1] ** 2, 0.04, 1.0))
    n_gl[:, :, 0] = (nxy3[:, :, 0] * 0.5 + 0.5).astype(np.float32)
    n_gl[:, :, 1] = (nxy3[:, :, 1] * 0.5 + 0.5).astype(np.float32)
    n_gl[:, :, 2] = (nz3 * 0.5 + 0.5).astype(np.float32)
    return col, n_gl


def process_g04_worn_espresso_leather(col: np.ndarray, n_gl: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Restore rich dark espresso/chestnut worn leather + native ankle creases on `g04` (cleaning ONLY `v < 0.15` comb!)."""
    h, w = col.shape[0], col.shape[1]
    lin = garment_bake.srgb_to_linear(col[:, :, :3]).astype(np.float64)
    uu = np.linspace(0.0, 1.0, w, dtype=np.float64)[None, :, None]
    vv = np.linspace(0.0, 1.0, h, dtype=np.float64)[:, None, None]

    # Mask ONLY the defective sole-edge comb band (`v < 0.145` inside `0.032 < u < 0.502`)!
    w_comb = (
        np.clip((uu - 0.030) / 0.008, 0.0, 1.0)
        * np.clip((0.502 - uu) / 0.008, 0.0, 1.0)
        * np.clip((0.150 - vv) / 0.035, 0.0, 1.0)
    )
    # Keep leather panels (`u < 0.805`) rich dark espresso/chestnut; preserve dark stacked sole welt (`u >= 0.805`).
    w_leather = np.clip((0.805 - uu) / 0.020, 0.0, 1.0)

    # Preserve genuine leather fold shading (`env_mid` rad=18) + fine pore grain (`rad=3`), eliminating horizontal
    # low toe-box zebra stripes (`v < 0.31`) while preserving crisp sculptural ankle creases above!
    env_wide = _box_mean(lin, rad=72)
    rel_detail = np.clip(lin / np.maximum(env_wide, 0.0015), 0.56, 1.44) ** 0.72
    rel_fine = np.clip(lin / np.maximum(_box_mean(lin, rad=3), 0.002), 0.86, 1.14)
    w_toe_band = np.clip((0.315 - vv) / 0.055, 0.0, 1.0) * np.clip((0.505 - uu) / 0.025, 0.0, 1.0)
    # Deep worn espresso-chestnut base with smooth warm burnish at toe (`v ~ 0.16-0.28`) & folded cuff rim (`u > 0.52`).
    burnish = 1.0 + 0.22 * np.exp(-((vv - 0.22) / 0.12) ** 2) * np.clip((0.50 - uu) / 0.08, 0.0, 1.0)
    cuff_lift = 1.0 + 0.16 * np.clip((uu - 0.515) / 0.025, 0.0, 1.0) * w_leather
    tgt_lin = np.array([0.036, 0.0165, 0.0088], dtype=np.float64)[None, None, :]
    rel_clean = rel_detail * (1.0 - 0.82 * w_toe_band) + rel_fine * (0.82 * w_toe_band)
    worn_lin = np.clip(tgt_lin * rel_clean * burnish * cuff_lift, 0.004, 0.18)
    # Clean bottom comb zone softly from above so sole seam looks crisp without comb streaks.
    comb_clean = np.clip(tgt_lin * 0.78 * rel_fine, 0.004, 0.12)
    worn_lin = worn_lin * (1.0 - w_comb) + comb_clean * w_comb
    lin_out = lin * (1.0 - w_leather) * 0.75 + worn_lin * w_leather
    col[:, :, :3] = garment_bake.linear_to_srgb(np.clip(lin_out, 0.003, 0.28).astype(np.float32))

    # Preserve 100% of native `g04-normal.png` ankle/instep horizontal creases, cuff seam, & stitching;
    # calm ONLY the bottom `w_comb` strip (`v < 0.15`) & low toe-box zebra bands (`w_toe_band`)!
    nxy = (n_gl[:, :, :2].astype(np.float64) - 0.5) * 2.0
    nxy_hp = np.clip((nxy - _box_mean(nxy, rad=2)) * 1.05, -0.38, 0.38)
    w_nc = np.clip(w_comb + 0.65 * w_toe_band, 0.0, 1.0)
    nxy_out = np.clip(nxy * 1.15 * (1.0 - w_nc) + nxy_hp * w_nc, -0.82, 0.82)
    nz_out = np.sqrt(np.clip(1.0 - nxy_out[:, :, 0] ** 2 - nxy_out[:, :, 1] ** 2, 0.04, 1.0))
    n_gl[:, :, 0] = (nxy_out[:, :, 0] * 0.5 + 0.5).astype(np.float32)
    n_gl[:, :, 1] = (nxy_out[:, :, 1] * 0.5 + 0.5).astype(np.float32)
    n_gl[:, :, 2] = (nz_out * 0.5 + 0.5).astype(np.float32)

    # Matte-satin worn leather roughness (`0.60-0.76`, lightly burnished `0.50` on toe & folded cuff crests, 0 plastic!).
    r_map = np.clip(0.68 - 0.12 * (burnish - 1.0) / 0.24 - 0.08 * (cuff_lift - 1.0) / 0.16, 0.50, 0.78).astype(np.float32)[:, :, 0]
    return col, n_gl, r_map


def polish_g01_collar_piping_and_sleeves(g01, bc_path: Path, jpos: dict[str, Vector]) -> None:
    """Add crisp warm-brown piping along `g01`'s split V-neck rim & natural subtle elbow/forearm linen folds."""
    sp_x, sp_y, nk_z = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z)
    # 1) Assign the 1-ring V-neck collar boundary edge faces (`z > nk_z - 0.17`, front/side collar opening) to
    # Slot 2 (`MI_g02_LeatherTrim`, brown stitched piping!) with clean leather-strip UVs so V-neck piping reads crisply!
    bm = bmesh.new()
    bm.from_mesh(g01.data)
    uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.active
    b_col = {
        v.index for v in bm.verts
        if v.is_boundary and float(v.co.z) > nk_z - 0.175 and abs(float(v.co.x) - sp_x) < 0.115
    }
    if b_col and uv_l is not None:
        for f in bm.faces:
            if f.material_index != 0:
                continue
            if any(v.index in b_col for v in f.verts):
                fc = f.calc_center_median()
                if float(fc.z) > nk_z - 0.175 and abs(float(fc.x) - sp_x) < 0.115:
                    f.material_index = 2
                    for lp in f.loops:
                        u_p = 0.18 + 0.64 * min(max((float(lp.vert.co.x) - sp_x + 0.12) / 0.24, 0.0), 1.0)
                        v_p = 0.80 + 0.08 * min(max((float(lp.vert.co.z) - (nk_z - 0.18)) / 0.18, 0.0), 1.0)
                        lp[uv_l].uv = (u_p, v_p)
    # 2) Subtle anatomical linen elbow/forearm creases along both sleeves (real 3D breaks in clay & PBR).
    bm.normal_update()
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        ua, la, ha = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax_u, ax_f = la - ua, ha - la
        su2, sf2 = max(float(ax_u.length_squared), 1e-6), max(float(ax_f.length_squared), 1e-6)
        for v in bm.verts:
            if ((float(v.co.x) >= sp_x) != is_l) or v.is_boundary or abs(float(v.co.x) - sp_x) < abs(float(ua.x) - sp_x) + 0.04: continue
            uu, uf, fold = float((v.co - ua).dot(ax_u) / su2), float((v.co - la).dot(ax_f) / sf2), 0.0
            if 0.65 < uu < 1.05:
                for u_c, amp, wid in ((0.78, 0.0026, 0.055), (0.90, -0.0028, 0.045), (0.98, 0.0024, 0.050)): fold += amp * math.exp(-((uu - u_c) / wid) ** 2)
            if 0.02 < uf < 0.55:
                for u_c, amp, wid in ((0.14, 0.0025, 0.055), (0.30, -0.0022, 0.055), (0.44, 0.0018, 0.055)): fold += amp * math.exp(-((uf - u_c) / wid) ** 2)
            if abs(fold) > 1e-5: v.co += v.normal * fold
    bm.normal_update(); bm.to_mesh(g01.data); bm.free(); g01.data.update()


def tailor_g02_vest_and_hardware(g02, hw_2, host_g01, jpos: dict[str, Vector]) -> tuple[set[int], set[int]]:
    """Apply Set-A `g02` waist taper, V-hem dip, wide meeting front plackets, brown backing tongue, 6 laces & side straps.

    Returns `(armhole_trim_vs, backing_vs)` vertex-index sets (for `g02` BEFORE joining `hw_2`) so subsequent
    clearance loops never bury `armhole_trim_vs` or distort the inner placket backing tongue.
    """
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['spine_03'].y)
    pel_z, nk_z, ua_z = float(jpos['pelvis'].z), float(jpos['neck_01'].z), float(jpos['upperarm_l'].z)
    waist_z = pel_z + 0.145  # Natural waist (`~1.28 m`, right where Set A cinches & places side buckles)

    # 1) Identify existing native armhole leather binding components (`rim_armhole_l`, `rim_armhole_r`) BEFORE edits!
    vg_al = g02.vertex_groups.get('rim_armhole_l')
    vg_ar = g02.vertex_groups.get('rim_armhole_r')
    bm_tag = bmesh.new()
    bm_tag.from_mesh(g02.data)
    bm_tag.verts.ensure_lookup_table()
    # Expand connected components of `rim_armhole_l/r` (each is a clean 189-vert continuous leather armhole binding!).
    seed_arm = {
        v.index for v in g02.data.vertices
        if (vg_al and any(g.group == vg_al.index and g.weight > 0.1 for g in v.groups))
        or (vg_ar and any(g.group == vg_ar.index and g.weight > 0.1 for g in v.groups))
    }
    armhole_trim_vs: set[int] = set(seed_arm)
    st_a = [bm_tag.verts[i] for i in seed_arm]
    while st_a:
        cur = st_a.pop()
        for e in cur.link_edges:
            nb = e.other_vert(cur)
            if nb.index not in armhole_trim_vs:
                armhole_trim_vs.add(nb.index)
                st_a.append(nb)
    bm_tag.free()

    # 2) Snug waist taper + subtle center-front V-point bottom hem dip (matching `ref_seta.png` silhouette!).
    # Apply identically to `g02` and `hw_2` so eyelets, laces, waist cord & side straps stay in lockstep.
    def _taper_and_vdip(co: Vector, is_hw: bool = False) -> None:
        dz_w = float(co.z) - waist_z
        # Smooth Gaussian waist cinch centered at `waist_z` (`~14 mm` radial pinch at flank, `~8 mm` front/back).
        w_pinch = math.exp(-((dz_w / 0.125) ** 2))
        dx, dy = float(co.x) - sp_x, float(co.y) - sp_y
        ax = abs(dx)
        if ax > 0.025 and float(co.z) < ua_z - 0.08:
            # Stronger inward waist shaping on lateral flanks so silhouette reads tailored hourglass, not barrel!
            fx = 0.082 * w_pinch
            fy = 0.045 * w_pinch
            co.x = sp_x + dx * (1.0 - fx)
            co.y = sp_y + dy * (1.0 - fy)
        # Subtle center-front V-point hem dip (`-13 mm Z` at `|x| = 0` tapering smoothly to `0` by `|x| = 0.15`).
        if not is_hw and float(co.y) < sp_y + 0.01 and float(co.z) < waist_z + 0.02:
            w_hem = min(max((waist_z + 0.02 - float(co.z)) / 0.13, 0.0), 1.0)
            w_v = max(0.0, 1.0 - ax / 0.155) ** 1.4
            co.z -= 0.0135 * (w_hem * w_hem) * w_v

    for v in g02.data.vertices:
        _taper_and_vdip(v.co, is_hw=False)
    g02.data.update()

    # 3) Shape front center plackets to narrow Set-A seam (`±4 mm` at bottom hem, `±11 mm` across laces, V-neck above top eyelet)
    # keeping ONLY clean native straight-edge leather quads as Slot 1 (`0` diagonal-triangle sawtooth along placket borders!),
    # plus widening the native front leather placket strips cleanly to ~2.2 cm each side!
    bm = bmesh.new()
    bm.from_mesh(g02.data)
    uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.active
    z_top_eye = pel_z + 0.435  # ~1.572 m (top eyelet)
    for f in bm.faces:
        if any(v.index in armhole_trim_vs for v in f.verts):
            f.material_index = 1
            f.smooth = True
    # Identify native Slot-1 front leather placket vertices (`material_index == 1`, front center, not armhole trim).
    placket_vs = {
        v.index for f in bm.faces if f.material_index == 1
        for v in f.verts
        if v.index not in armhole_trim_vs and float(v.co.y) < sp_y - 0.04 and abs(float(v.co.x) - sp_x) < 0.055 and float(v.co.z) > pel_z + 0.055
    }
    for v in bm.verts:
        if v.index in armhole_trim_vs:
            continue
        if float(v.co.y) < sp_y - 0.04 and float(v.co.z) < z_top_eye + 0.015:
            ax = abs(float(v.co.x) - sp_x)
            if 0.002 < ax < 0.042:
                # Pull lower front hem edges gently inward so left & right brown leather plackets nearly meet at hem!
                t_low = min(max((waist_z + 0.06 - float(v.co.z)) / 0.15, 0.0), 1.0)
                t_low = t_low * t_low * (3.0 - 2.0 * t_low)
                w_edge = max(0.0, 1.0 - (ax - 0.004) / 0.036)
                pull_x = 0.0070 * t_low * w_edge
                if ax > pull_x + 0.0030:
                    v.co.x = sp_x + math.copysign(ax - pull_x, float(v.co.x) - sp_x)
            # Widen outer edge of native straight-edge leather placket smoothly by +7 mm (`~2.2 cm` flat matte placket band!).
            if v.index in placket_vs and ax > 0.018:
                v.co.x += math.copysign(0.0070, float(v.co.x) - sp_x)

    # 4) Build two laser-straight vertical flat stitched dark-brown leather outer placket facings (`±0.004..±0.028 m`
    # below top eyelet, framing the eyelets cleanly!) + wide dark-brown inner leather backing tongue (`±0.036 m`)
    # directly behind the laced opening (`z = bottom hem .. z_top_eye - 0.012`), closing the belly slit on ALL builds!
    bvh_g1 = BVHTree.FromPolygons([v.co[:] for v in host_g01.data.vertices], [list(p.vertices) for p in host_g01.data.polygons])
    bvh_g2o = BVHTree.FromPolygons([v.co[:] for v in g02.data.vertices], [list(p.vertices) for p in g02.data.polygons])
    z_bk0, z_bk1 = pel_z + 0.036, z_top_eye - 0.014
    n_bx, n_bz = 8, 14
    bk_v0 = len(bm.verts)
    bk_grid: list[list[bmesh.types.BMVert]] = []
    for iz in range(n_bz + 1):
        zz = z_bk0 + (z_bk1 - z_bk0) * (iz / float(n_bz))
        row: list[bmesh.types.BMVert] = []
        for ix in range(n_bx + 1):
            xx = sp_x + (-0.036 + 0.072 * (ix / float(n_bx)))
            h1 = bvh_g1.ray_cast(Vector((xx, -0.55, zz)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
            h2 = bvh_g2o.ray_cast(Vector((xx, -0.55, zz)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
            if h1 is not None and h2 is not None:
                yy = max(float(h2.y) + 0.0025, min(float(h1.y) - 0.0045, 0.5 * (float(h1.y) + float(h2.y))))
            elif h1 is not None:
                yy = float(h1.y) - 0.0055
            else:
                yy = sp_y - 0.145
            row.append(bm.verts.new(Vector((xx, yy, zz))))
        bk_grid.append(row)
    bm.verts.ensure_lookup_table()
    backing_vs = set(range(bk_v0, len(bm.verts)))
    for iz in range(n_bz):
        for ix in range(n_bx):
            fb = bm.faces.new((bk_grid[iz][ix], bk_grid[iz][ix + 1], bk_grid[iz + 1][ix + 1], bk_grid[iz + 1][ix]))
            fb.smooth = True
            fb.material_index = 1
            if uv_l is not None:
                u0 = 0.20 + 0.60 * (iz / float(n_bz))
                u1 = 0.20 + 0.60 * ((iz + 1) / float(n_bz))
                v0 = 0.87 + 0.05 * (ix / float(n_bx))
                v1 = 0.87 + 0.05 * ((ix + 1) / float(n_bx))
                for lp, uvc in zip(fb.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                    lp[uv_l].uv = uvc
    # Add two laser-straight flat stitched brown leather outer placket panels (`~2.0 cm` wide each side, `Slot 1`)
    # running cleanly from the V-dipped bottom hem up to the top eyelet (`0` diagonal sawtooth wool edges!).
    z_pl0, z_pl1 = pel_z + 0.032, z_top_eye + 0.025
    n_pz = 16
    for sgn_p in (-1.0, 1.0):
        pl_rows: list[list[bmesh.types.BMVert]] = []
        for iz in range(n_pz + 1):
            t_z = iz / float(n_pz)
            zz = z_pl0 + (z_pl1 - z_pl0) * t_z
            t_low = min(max((waist_z + 0.06 - zz) / 0.15, 0.0), 1.0)
            t_low = t_low * t_low * (3.0 - 2.0 * t_low)
            x_in = 0.0028 * t_low + 0.0110 * (1.0 - t_low)
            x_out = x_in + 0.0215
            row_p: list[bmesh.types.BMVert] = []
            for ix, xr in enumerate((x_in, 0.5 * (x_in + x_out), x_out)):
                xx = sp_x + sgn_p * xr
                h2 = bvh_g2o.ray_cast(Vector((xx, -0.55, zz)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                h1 = bvh_g1.ray_cast(Vector((xx, -0.55, zz)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                if h2 is not None:
                    yy = float(h2.y) - (0.0028 if ix < 2 else 0.0014)
                elif h1 is not None:
                    yy = float(h1.y) - 0.0110
                else:
                    yy = sp_y - 0.158
                row_p.append(bm.verts.new(Vector((xx, yy, zz))))
            pl_rows.append(row_p)
        for iz in range(n_pz):
            for ix in range(2):
                a, b, c, d = pl_rows[iz][ix], pl_rows[iz][ix + 1], pl_rows[iz + 1][ix + 1], pl_rows[iz + 1][ix]
                fp = bm.faces.new((a, b, c, d) if sgn_p > 0 else (b, a, d, c))
                fp.smooth = True
                fp.material_index = 1
                if uv_l is not None:
                    u0 = 0.12 + 0.76 * (iz / float(n_pz))
                    u1 = 0.12 + 0.76 * ((iz + 1) / float(n_pz))
                    v0 = 0.795 + 0.055 * (ix / 2.0)
                    v1 = 0.795 + 0.055 * ((ix + 1) / 2.0)
                    uvs_p = ((u0, v0), (u0, v1), (u1, v1), (u1, v0)) if sgn_p > 0 else ((u0, v1), (u0, v0), (u1, v0), (u1, v1))
                    for lp, uvc in zip(fp.loops, uvs_p):
                        lp[uv_l].uv = uvc
    # Assign the exact outer 2 watertight `Slot 0` armhole quad rings (`~1.5 cm` visible front+rear bias tape!) directly
    # to `Slot 1` (`MI_g02_LeatherTrim`, mapped cleanly onto leather strip UVs) -> ZERO floating ribbons or detached flaps!
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    s0_faces_ah = [f for f in bm.faces if f.material_index == 0]
    b0_ah = {v.index for f in s0_faces_ah for e in f.edges if len(e.link_faces) == 1 for v in e.verts if abs(float(v.co.x) - sp_x) > 0.140 and float(v.co.z) > ua_z - 0.220}
    f_r1_ah = [f for f in s0_faces_ah if any(v.index in b0_ah for v in f.verts)]
    v_r1_ah = {v.index for f in f_r1_ah for v in f.verts}
    f_r2_ah = [f for f in s0_faces_ah if any(v.index in v_r1_ah for v in f.verts) and f not in f_r1_ah]
    arm_ring_vs: set[int] = set()
    for ring_i, r_faces in enumerate((f_r1_ah, f_r2_ah)):
        for fa in r_faces:
            fa.material_index, fa.smooth = 1, True
            arm_ring_vs.update(v.index for v in fa.verts)
            if uv_l is not None:
                for lp in fa.loops:
                    co_l = lp.vert.co
                    ang_a = math.atan2(float(co_l.z) - (ua_z - 0.04), float(co_l.y) - sp_y)
                    u_a = 0.08 + 0.84 * ((ang_a + math.pi) / (2.0 * math.pi))
                    v_a = 0.805 + 0.025 * (ring_i + (0.0 if lp.vert.index in (b0_ah if ring_i == 0 else v_r1_ah) else 1.0))
                    lp[uv_l].uv = (u_a, v_a)
    for vi_a in (v_r1_ah - b0_ah):
        bm.verts[vi_a].co += bm.verts[vi_a].normal * 0.0016
    # Do NOT add watertight vest-body `arm_ring_vs` to `armhole_trim_vs` so `g02` keeps full `g01` clearance & armhole ease in `150° Overhead`!
    print(f'  [g02-armhole] assigned {len(f_r1_ah) + len(f_r2_ah)} watertight outer armhole quads to MI_g02_LeatherTrim', flush=True)
    bm.normal_update(); bm.to_mesh(g02.data); bm.free(); g02.data.update()

    # 5) Upgrade `hw_2`: KEEP all 6 eyelet pairs, KEEP bottom horizontal lace (`1.251`) + ADD missing lower X-lace pair
    # (`1.251 -> 1.315`), KEEP horizontal waist cord (`10v` comps!), RAISE waist cord + side straps + side buckles `+2.2 cm`
    # 5) Upgrade `hw_2`: keep all 6 eyelet pairs, bottom lace + missing lower X-lace pair, replace 20 fragmented waist
    # dashes with 2 continuous waist cords, raise straps + enlarged front-lateral rectangular antique-brass buckles!
    bm_h = bmesh.new(); bm_h.from_mesh(hw_2.data); bm_h.verts.ensure_lookup_table()
    vis = [False] * len(bm_h.verts); comps: list[list[bmesh.types.BMVert]] = []
    for i, v in enumerate(bm_h.verts):
        if vis[i]: continue
        st, c, vis[i] = [v], [], True
        while st:
            u = st.pop(); c.append(u)
            for e in u.link_edges:
                nb = e.other_vert(u)
                if not vis[nb.index]: vis[nb.index] = True; st.append(nb)
        comps.append(c)

    def _sweep_cord(pts_c: list[Vector], n_a: Vector, rx_c: float, ry_c: float, mat_i: int) -> None:
        rings: list[list[bmesh.types.BMVert]] = []
        for idx_p, pt_p in enumerate(pts_c):
            t_v = (pts_c[min(idx_p + 1, len(pts_c) - 1)] - pts_c[max(idx_p - 1, 0)]).normalized()
            bn = t_v.cross(n_a).normalized() if t_v.cross(n_a).length > 1e-4 else Vector((0.0, 0.0, 1.0))
            na_o = bn.cross(t_v).normalized()
            rings.append([bm_h.verts.new(pt_p + bn * (math.cos(2.0 * math.pi * ir / 6.0) * rx_c) + na_o * (math.sin(2.0 * math.pi * ir / 6.0) * ry_c)) for ir in range(6)])
        for idx_p in range(len(rings) - 1):
            rA, rB = rings[idx_p], rings[idx_p + 1]
            for ir in range(6):
                irn = (ir + 1) % 6
                fc = bm_h.faces.new((rA[ir], rA[irn], rB[irn], rB[ir])); fc.smooth = True; fc.material_index = mat_i

    bvh_v2 = BVHTree.FromPolygons([v.co[:] for v in g02.data.vertices], [list(p.vertices) for p in g02.data.polygons])
    dz_waist_lift, drop_f, kept_lace_z, eyelet_zs, sample_x_lace_mat = 0.022, [], [], [], 1
    buckle_comps: dict[str, list[list[bmesh.types.BMVert]]] = {'l': [], 'r': []}
    for c in comps:
        xs, zs = [float(v.co.x) for v in c], [float(v.co.z) for v in c]
        mx, mz, n_v = sum(xs) / len(xs), sum(zs) / len(zs), len(c)
        if n_v == 72:
            t_low = min(max((waist_z + 0.08 - mz) / 0.16, 0.0), 1.0); dx_in = math.copysign(0.0035 * t_low, sp_x - mx)
            for v in c: _taper_and_vdip(v.co, is_hw=True); v.co.x += dx_in
            eyelet_zs.append(mz)
        elif n_v == 18 and abs(mx - sp_x) < 0.06:
            z_span = max(zs) - min(zs)
            if max(zs) < pel_z + 0.090: drop_f.extend(f for v in c for f in v.link_faces)
            elif z_span < 0.020:
                for v in c: _taper_and_vdip(v.co, is_hw=True)
            elif abs(mx - sp_x) > 0.0085 or sum(1 for rz in kept_lace_z if abs(rz - mz) < 0.025) >= 2:
                drop_f.extend(f for v in c for f in v.link_faces)
            else:
                kept_lace_z.append(mz)
                for f in c[0].link_faces: sample_x_lace_mat = f.material_index
                for v in c: _taper_and_vdip(v.co, is_hw=True)
        elif n_v == 10:
            drop_f.extend(f for v in c for f in v.link_faces)
        elif n_v in (52, 8):
            for v in c:
                v.co.z += dz_waist_lift; _taper_and_vdip(v.co, is_hw=True)
                rad = Vector((float(v.co.x) - sp_x, float(v.co.y) - sp_y, 0.0))
                if rad.length > 0.04:
                    rd = rad.normalized(); ctr = Vector((sp_x, sp_y, float(v.co.z)))
                    ht = bvh_v2.ray_cast(ctr + rd * 0.40, -rd, 0.36)[0]
                    if ht is not None: r_t = float((ht - ctr).dot(rd)) + 0.0038; v.co.x, v.co.y = ctr.x + rd.x * r_t, ctr.y + rd.y * r_t
        elif n_v == 12 and abs(mx - sp_x) > 0.12:
            buckle_comps['l' if mx >= sp_x else 'r'].append(c)
        else:
            for v in c: _taper_and_vdip(v.co, is_hw=True)

    for sd in ('l', 'r'):
        all_bvs = [v for c in buckle_comps[sd] for v in c]
        if not all_bvs: continue
        sgn = 1.0 if sd == 'l' else -1.0
        b_ctr = sum((v.co for v in all_bvs), Vector()) / float(len(all_bvs))
        dir_fl = Vector((sgn * 0.90, -0.43, 0.0)).normalized(); z_b = float(b_ctr.z) + dz_waist_lift; c_b = Vector((sp_x, sp_y, z_b))
        ht_b = bvh_v2.ray_cast(c_b + dir_fl * 0.45, -dir_fl, 0.40)[0]
        tgt_b = (ht_b + dir_fl * 0.0045) if ht_b is not None else Vector((b_ctr.x, sp_y - 0.048, z_b))
        rot_b = Matrix.Rotation(math.radians(-24.0 * sgn), 3, 'Z')
        for v in all_bvs: v.co = tgt_b + (rot_b @ ((v.co - b_ctr) * 1.18))

    if eyelet_zs:
        z_r1 = min(eyelet_zs); z_r2 = z_r1 + 0.064
        for sgn_d in (-1.0, 1.0):
            p0, p1 = Vector((sp_x - 0.017 * sgn_d, sp_y - 0.160, z_r1)), Vector((sp_x + 0.017 * sgn_d, sp_y - 0.160, z_r2))
            y_off = 0.0036 if sgn_d > 0 else 0.0056; l_pts = []
            for iseg in range(6):
                pt = p0.lerp(p1, iseg / 5.0)
                h_l = bvh_v2.ray_cast(Vector((pt.x, -0.55, pt.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                if h_l is not None: pt.y = float(h_l.y) - y_off
                l_pts.append(pt)
            _sweep_cord(l_pts, Vector((0.0, -1.0, 0.0)), 0.0021, 0.0021, sample_x_lace_mat)

    if drop_f:
        bmesh.ops.delete(bm_h, geom=list({f for f in drop_f}), context='FACES')
        if (lv := [v for v in bm_h.verts if not v.link_faces]): bmesh.ops.delete(bm_h, geom=lv, context='VERTS')
    bm_h.normal_update(); bm_h.to_mesh(hw_2.data); bm_h.free(); hw_2.data.update()
    return armhole_trim_vs, backing_vs


def seat_g02_armhole_bindings_all_builds(
    g02, armhole_trim_vs: set[int], hw2_v0: int, jpos: dict[str, Vector], *, backing_vs: set[int] | None = None, host_g01=None,
) -> None:
    """Keep native `g02` leather armhole rims proud & center leather backing cleanly outside `g01` across all builds."""
    if g02.data.shape_keys is None: return
    sp_x, sp_y, ua_z = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['upperarm_l'].z)
    g02.data.calc_loop_triangles()
    wool_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in g02.data.loop_triangles if g02.data.polygons[lt.polygon_index].material_index == 0 and max(lt.vertices) < hw2_v0]
    g1_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (host_g01.data.calc_loop_triangles() or host_g01.data.loop_triangles)] if (host_g01 is not None and host_g01.data.shape_keys is not None) else []
    s0_vs = {vi for p in g02.data.polygons if p.material_index == 0 for vi in p.vertices if vi < hw2_v0}
    for kb in g02.data.shape_keys.key_blocks:
        pts = [pt.co[:] for pt in kb.data]
        bvh_w = BVHTree.FromPolygons(pts, wool_tris, all_triangles=True) if wool_tris else None
        if bvh_w is not None and armhole_trim_vs:
            # Keep non-shared outer armhole leather vertices softly stepped `+1.5 mm` proud over quilted wool!
            for vi in armhole_trim_vs:
                if vi >= hw2_v0 or vi in s0_vs: continue
                p = kb.data[vi].co; loc, nrm, _, dist = bvh_w.find_nearest(p[:])
                if loc is None or nrm is None or dist > 0.040: continue
                nu = nrm.normalized(); rad = Vector((float(loc.x) - sp_x, float(loc.y) - sp_y, 0.20 * max(float(loc.z) - ua_z, 0.0)))
                if rad.length > 1e-4 and float(nu.dot(rad)) < 0.0: nu = -nu
                gap = float((p - loc).dot(nu))
                if gap < 0.0018: p += nu * min(0.0018 - gap, 0.004)
                kb.data[vi].co = p
                if kb.name == 'Basis': g02.data.vertices[vi].co = p.copy()
        if backing_vs and g1_tris and (kb_g1 := host_g01.data.shape_keys.key_blocks.get(kb.name)) is not None:
            bvh_1 = BVHTree.FromPolygons([pt.co[:] for pt in kb_g1.data], g1_tris, all_triangles=True)
            for vi in backing_vs:
                if vi >= hw2_v0: continue
                pb = kb.data[vi].co; h1 = bvh_1.ray_cast(Vector((pb.x, -0.55, pb.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                if h1 is not None and float(pb.y) > float(h1.y) - 0.0045:
                    pb.y = float(h1.y) - 0.0045
                    if kb.name == 'Basis': g02.data.vertices[vi].co.y = pb.y
    g02.data.update()


def sculpt_g03_knee_and_ankle_folds(g03, jpos: dict[str, Vector], z_cuff: float) -> None:
    """Sculpt subtle tailored 3D knee-panel creases on Basis & gathered/bloused horizontal ankle pleats on `tucked_in_boots`."""
    sp_x = float(jpos['pelvis'].x)
    calf_z = float(jpos['calf_l'].z)
    kb_b = g03.data.shape_keys.key_blocks['Basis'] if g03.data.shape_keys else None
    kb_tk = g03.data.shape_keys.key_blocks.get('tucked_in_boots') if g03.data.shape_keys else None
    if kb_b is None:
        return
    # 1) Subtle 3D knee-reinforcement panel step & diagonal/horizontal knee creases on Basis (propagated to all builds!).
    bm = bmesh.new()
    bm.from_mesh(g03.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    deltas_knee: list[Vector] = [Vector((0.0, 0.0, 0.0)) for _ in range(len(bm.verts))]
    for vi, bv in enumerate(bm.verts):
        z = float(bv.co.z)
        sd = 'l' if float(bv.co.x) >= sp_x else 'r'
        c_leg = wt._leg_axis_point(z, jpos, sd)
        is_front = float(bv.co.y) < float(c_leg.y) + 0.015
        # Subtle outward knee-panel relief (`+1.2 mm` inside `calf_z - 0.095 .. calf_z + 0.095` on front knee).
        disp = 0.0
        if is_front and (calf_z - 0.11) < z < (calf_z + 0.11):
            w_pan = min(max((z - (calf_z - 0.10)) / 0.015, 0.0), 1.0) * min(max(((calf_z + 0.10) - z) / 0.015, 0.0), 1.0)
            disp += 0.0012 * w_pan
            # Natural horizontal knee break folds just above & below patella.
            for zc, amp, wid in ((calf_z + 0.055, 0.0024, 0.022), (calf_z - 0.018, -0.0020, 0.018), (calf_z - 0.068, 0.0026, 0.024)):
                disp += amp * math.exp(-((z - zc) / wid) ** 2)
        if abs(disp) > 1e-5:
            d = bv.normal * disp
            deltas_knee[vi] = d
            bv.co += d
    bm.free()
    for kb in g03.data.shape_keys.key_blocks:
        for vi, d in enumerate(deltas_knee):
            if d.length_squared > 0.0:
                kb.data[vi].co += d
                if kb.name == 'Basis':
                    g03.data.vertices[vi].co = kb.data[vi].co.copy()

    # 2) Gathered / bloused horizontal ankle cloth folds resting directly above the folded `g04` boot cuff (`tucked_in_boots`).
    if kb_tk is not None:
        for vi in range(len(kb_tk.data)):
            p = kb_tk.data[vi].co
            z = float(p.z)
            if (z_cuff - 0.005) < z < (z_cuff + 0.145):
                sd = 'l' if float(p.x) >= sp_x else 'r'
                c_leg = wt._leg_axis_point(z, jpos, sd)
                rad = Vector((float(p.x) - c_leg.x, float(p.y) - c_leg.y, 0.0))
                if rad.length > 0.020:
                    rdir = rad.normalized()
                    # Three stacked gravity folds blousing right over the top of the boot cuff (matching Set A!).
                    dz_c = z - z_cuff
                    # Slight natural front/back tilt so pleats feel like draped wool, not lathe rings.
                    tilt = 0.008 * (float(rdir.y)) + (0.004 if sd == 'l' else -0.004) * float(rdir.x)
                    u = dz_c + tilt
                    pleat = (
                        0.0075 * math.exp(-((u - 0.022) / 0.014) ** 2)
                        - 0.0038 * math.exp(-((u - 0.044) / 0.011) ** 2)
                        + 0.0062 * math.exp(-((u - 0.068) / 0.015) ** 2)
                        - 0.0030 * math.exp(-((u - 0.092) / 0.012) ** 2)
                        + 0.0042 * math.exp(-((u - 0.114) / 0.015) ** 2)
                    )
                    w_env = min(max((dz_c + 0.004) / 0.015, 0.0), 1.0) * min(max((0.145 - dz_c) / 0.025, 0.0), 1.0)
                    p.x += rdir.x * (pleat * w_env)
                    p.y += rdir.y * (pleat * w_env)
                    kb_tk.data[vi].co = p
    g03.data.update()


def sculpt_g04_cuff_creases_and_buckle(g04, hw_4, b_posed_4, jpos: dict[str, Vector]) -> None:
    """Sculpt Set-A thick squared folded-over boot cuff, ankle creases, sleeker toe, flatter strap & visible outer buckle."""
    sp_x = float(jpos['pelvis'].x)
    ft_z = float(jpos['foot_l'].z)
    z_top = max(float(v.co.z) for v in g04.data.vertices)
    z_cuff_bot = z_top - 0.082  # Thick ~8.2 cm folded-over top cuff band matching `ref_seta.png`!

    # Identify shaft components vs separate ankle strap components (`len < 300`).
    bm = bmesh.new(); bm.from_mesh(g04.data); bm.verts.ensure_lookup_table(); bm.normal_update()
    vis = [False] * len(bm.verts); strap_vs: set[int] = set()
    for i, v in enumerate(bm.verts):
        if vis[i]: continue
        st, c, vis[i] = [v], [], True
        while st:
            u = st.pop(); c.append(u)
            for e in u.link_edges:
                nb = e.other_vert(u)
                if not vis[nb.index]: vis[nb.index] = True; st.append(nb)
        if 40 <= len(c) <= 600 and max(float(v2.co.z) for v2 in c) < z_cuff_bot - 0.04:
            strap_vs.update(v2.index for v2 in c)

    for v in bm.verts:
        z = float(v.co.z)
        sd = 'l' if float(v.co.x) >= sp_x else 'r'
        ft = jpos[f'foot_{sd}']
        c_leg = wt._leg_axis_point(z, jpos, sd)
        rad = Vector((float(v.co.x) - c_leg.x, float(v.co.y) - c_leg.y, 0.0))
        rn = rad.length
        rdir = rad.normalized() if rn > 1e-4 else Vector((1.0, 0.0, 0.0))

        if v.index in strap_vs:
            # Keep continuous flat buckled leather ankle strap seated `+2.4 mm` proud around front & outer ankle!
            if rn > 0.03:
                v.co.x += rdir.x * 0.0024
                v.co.y += rdir.y * 0.0024
            continue

        # 1) Thick squared-off folded-over top cuff band (`z >= z_cuff_bot`) with crisp bottom overhang ledge!
        if z >= z_cuff_bot - 0.012:
            t_step = min(max((z - (z_cuff_bot - 0.006)) / 0.014, 0.0), 1.0)
            t_sm = t_step * t_step * (3.0 - 2.0 * t_step)
            # Squared-off crisp cuff rim (`+6.5 mm` outward cuff thickness, slight inward tuck just below ledge!).
            under_tuck = -0.0022 * math.exp(-((z - (z_cuff_bot - 0.010)) / 0.008) ** 2)
            cuff_out = 0.0068 * t_sm + under_tuck
            if rn > 0.025:
                v.co.x += rdir.x * cuff_out
                v.co.y += rdir.y * cuff_out

        # 2) Three crisp sculpted horizontal ankle/instep compression folds across front ankle (`ft_z + 0.025..0.115`).
        if (ft_z + 0.015) < z < (ft_z + 0.135) and float(v.co.y) < float(ft.y) - 0.005:
            w_front = min(max((float(ft.y) - 0.005 - float(v.co.y)) / 0.055, 0.0), 1.0)
            dz_f = z - ft_z
            crease = (
                0.0032 * math.exp(-((dz_f - 0.042) / 0.011) ** 2)
                - 0.0026 * math.exp(-((dz_f - 0.062) / 0.009) ** 2)
                + 0.0034 * math.exp(-((dz_f - 0.082) / 0.011) ** 2)
                - 0.0022 * math.exp(-((dz_f - 0.102) / 0.009) ** 2)
                + 0.0024 * math.exp(-((dz_f - 0.118) / 0.011) ** 2)
            )
            v.co += v.normal * (crease * w_front)

        # 3) Sleeker Set-A toe silhouette: gently lower bulbous upward toe dome (`y < ft.y - 0.08`, `z < ft_z - 0.01`).
        if float(v.co.y) < float(ft.y) - 0.085 and 0.022 < z < ft_z - 0.005:
            w_toe = min(max(((float(ft.y) - 0.085) - float(v.co.y)) / 0.08, 0.0), 1.0)
            v.co.z -= 0.0055 * w_toe

    bm.normal_update()
    bm.to_mesh(g04.data)
    bm.free()
    g04.data.update()
    # Seat continuous ankle strap (`strap_vs`) strictly `+3.6 mm` outside sculpted ankle creases wrapping cleanly into the buckle!
    if strap_vs:
        shaft_polys = [list(p.vertices) for p in g04.data.polygons if not any(vi in strap_vs for vi in p.vertices)]
        if shaft_polys:
            bvh_sh = BVHTree.FromPolygons([v.co[:] for v in g04.data.vertices], shaft_polys)
            for vi in strap_vs:
                v_s = g04.data.vertices[vi]; sd = 'l' if float(v_s.co.x) >= sp_x else 'r'; c_l = wt._leg_axis_point(float(v_s.co.z), jpos, sd)
                rv = Vector((float(v_s.co.x) - c_l.x, float(v_s.co.y) - c_l.y, 0.0))
                if rv.length > 0.025:
                    rd = rv.normalized(); hs = bvh_sh.ray_cast(c_l + rd * 0.22, -rd, 0.20)[0]
                    if hs is not None:
                        r_req = float((hs - c_l).dot(rd)) + 0.0036; v_s.co.x, v_s.co.y = c_l.x + rd.x * r_req, c_l.y + rd.y * r_req
            g04.data.update()

    # 4) Rotate & scale outer rectangular antique-brass ankle buckles (`hw_4`) seated flush on the continuous ankle strap!
    bvh_g4 = BVHTree.FromPolygons([v.co[:] for v in g04.data.vertices], [list(p.vertices) for p in g04.data.polygons])
    for sd in ('l', 'r'):
        sgn = 1.0 if sd == 'l' else -1.0; ft = jpos[f'foot_{sd}']
        bvs = [v for v in hw_4.data.vertices if ((float(v.co.x) >= sp_x) == (sd == 'l'))]
        if not bvs: continue
        b_ctr = sum((v.co for v in bvs), Vector()) / float(len(bvs)); ank = Vector((float(ft.x), float(ft.y), float(b_ctr.z)))
        rot_ank = Matrix.Rotation(math.radians(-18.0 * sgn), 3, 'Z'); new_ctr = ank + (rot_ank @ (b_ctr - ank))
        rdir_b = Vector((new_ctr.x - ank.x, new_ctr.y - ank.y, 0.0)).normalized()
        hb = bvh_g4.ray_cast(ank + rdir_b * 0.22, -rdir_b, 0.20)[0]
        if hb is not None: new_ctr = hb + rdir_b * 0.0032
        for v in bvs: v.co = new_ctr + (rot_ank @ ((v.co - b_ctr) * 1.20))
    hw_4.data.update()


def shape_g05_visible_hood_and_brooch(ck_o, hood_set: set[int], jpos: dict[str, Vector], *, hw_5=None) -> None:
    """Restore visible Set-A folded hood bulk framing BOTH sides of the neck + full-scale `1.22x` bronze brooch + flutes."""
    sp_x, sp_y, neck_z, pel_z = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    for vi in hood_set:
        v = ck_o.data.vertices[vi]; dx = float(v.co.x) - sp_x; ax = abs(dx)
        w_lat = min(max((ax - 0.020) / 0.080, 0.0), 1.0); w_up = min(max((float(v.co.z) - (neck_z - 0.14)) / 0.12, 0.0), 1.0)
        v.co.z += (0.032 + 0.026 * w_lat) * w_up
        if ax > 0.045: v.co.x = sp_x + dx * 1.10; v.co.y -= 0.046 * min(max((ax - 0.045) / 0.075, 0.0), 1.0) * w_up
        else: v.co.y += 0.008 * w_up
    z_min_c = min((float(v.co.z) for v in ck_o.data.vertices if v.index not in hood_set), default=0.40)
    for v in ck_o.data.vertices:
        if v.index in hood_set: continue
        z = float(v.co.z)
        if z < pel_z + 0.22:
            w_fl = min(max(((pel_z + 0.22) - z) / max((pel_z + 0.22) - z_min_c, 0.10), 0.0), 1.0); w_fl = w_fl * w_fl * (3.0 - 2.0 * w_fl); ax = abs(float(v.co.x) - sp_x)
            flute = 0.011 * math.exp(-((ax - 0.09) / 0.032) ** 2) - 0.010 * math.exp(-((ax - 0.16) / 0.032) ** 2) + 0.012 * math.exp(-((ax - 0.24) / 0.036) ** 2) - 0.010 * math.exp(-((ax - 0.32) / 0.038) ** 2)
            v.co.y += flute * w_fl
    ck_o.data.update()
    if hw_5 is not None and len(hw_5.data.vertices) > 0:
        ctr_h = sum((v.co for v in hw_5.data.vertices), Vector()) / float(len(hw_5.data.vertices))
        for v in hw_5.data.vertices: v.co = ctr_h + (v.co - ctr_h) * 1.22
        hw_5.data.update()
