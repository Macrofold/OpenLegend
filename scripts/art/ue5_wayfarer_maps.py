#!/usr/bin/env python3
"""Gate 1 Meshy donor map calibration, UV, clip-proxy & pose helpers for UE 5.8 Wayfarer (`g01`-`g05`).

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm locked `ue5-character-v2` rest space):
  - All 5 Wayfarer garments (`g01_tunic`, `g02_vest`, `g03_trousers`, `g04_boots`, `g05_cloak`) load directly
    from native 2K Gate 1 Meshy donor bakes (`ue5-wardrobe-v2/gate1/wayfarer/`) with ZERO legacy `ue5-v1`/`v2`
    procedural mesh or texture fallback.
  - `g02` separates solid walnut leather piping/plackets/waist-straps (morphological box-mean of warm-brown mask)
    and brass eyelets/buckles (`metallic=0.88`) from quilted wool panels so brown weathering speckles inside the
    wool diamonds are neutralized to Set-A deep matte olive-moss while 100% of 3D diamond quilting stitch shadows,
    leather trim, eyelets, lacing, and continuous waist straps stay razor-sharp with zero false metallic leather.
  - `g03` composites real Set-B macro (`g03-setB-macro.png`) fine diagonal dark walnut-charcoal herringbone tweed
    weave + high-pass tangent normal detail over the baked 3D donor trouser folds, pockets, and articulated knee
    panels (ZERO fake horizontal thigh lines!).
  - `g04` & `g05` grade non-metallic leather/wool cleanly to Set-A deep espresso leather & deep forest-pine wool
    while preserving metallic brass ankle buckles and throat ring-pin clasp untouched via `ORM.B` masks.
  - `export_relaxed_stand_setA_anim` exports `21.0°` lowered arms matching Wayfarer `kit-setA-front.png`.
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import garment_bake
import ue5_donor_upgrade as du
import ue5_wardrobe_core as wc

PROOF_ROOT = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof')
GATE1_WAYFARER = Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\gate1\wayfarer')
MACRO_REFS = PROOF_ROOT / 'archive-v4' / 'refs'


def tri_count(obj) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def fresh_mat(name: str):
    if (old := bpy.data.materials.get(name)) is not None:
        bpy.data.materials.remove(old)
    return bpy.data.materials.new(name)


def _box_mean2d(arr: np.ndarray, rad: int) -> np.ndarray:
    """Separable reflect-padded box mean over `(H, W)` or `(H, W, C)` float64 array."""
    if arr.ndim == 2:
        py = np.pad(arr, ((rad, rad + 1), (0, 0)), mode='reflect')
        cy = np.cumsum(py, axis=0)
        by = (cy[2 * rad + 1 :] - cy[: -(2 * rad + 1)]) / float(2 * rad + 1)
        px = np.pad(by, ((0, 0), (rad, rad + 1)), mode='reflect')
        cx = np.cumsum(px, axis=1)
        return (cx[:, 2 * rad + 1 :] - cx[:, : -(2 * rad + 1)]) / float(2 * rad + 1)
    py = np.pad(arr, ((rad, rad + 1), (0, 0), (0, 0)), mode='reflect')
    cy = np.cumsum(py, axis=0)
    by = (cy[2 * rad + 1 :] - cy[: -(2 * rad + 1)]) / float(2 * rad + 1)
    px = np.pad(by, ((0, 0), (rad, rad + 1), (0, 0)), mode='reflect')
    cx = np.cumsum(px, axis=1)
    return (cx[:, 2 * rad + 1 :] - cx[:, : -(2 * rad + 1)]) / float(2 * rad + 1)


def _load_rgba_raw(path: Path) -> np.ndarray:
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size[0], im.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, 4).copy()


def _mirror_tile_macro(macro_path: Path, h: int, w: int, crop: tuple[float, float, float], tile_px: int = 256) -> np.ndarray:
    """Extract a seamless mirror-tiled `tile_px` macro swatch tiled cleanly to `(h, w, 3)` linear RGB."""
    raw = garment_bake._tile_macro_patch(macro_path, tile_px, crop, repeats=1)[:, :, :3]
    lin = garment_bake.srgb_to_linear(raw).astype(np.float64)
    mt = np.concatenate([lin, lin[:, ::-1, :]], axis=1)
    mt = np.concatenate([mt, mt[::-1, :, :]], axis=0)
    th, tw = mt.shape[0], mt.shape[1]
    return np.tile(mt, (h // th + 2, w // tw + 2, 1))[:h, :w, :]


def bake_detail_normal_dx_from_macro(macro_path: Path, dst_path: Path, crop: tuple[float, float, float], repeats: int = 4, gain: float = 2.2) -> str:
    """Derive seamless 1024x1024 `DetailNormal_DX` directly from an approved Set-B macro swatch."""
    raw = garment_bake._tile_macro_patch(macro_path, 1024, crop, repeats=repeats)
    lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]
    blur = lum.copy()
    for _ in range(3):
        blur = (np.roll(blur, -2, axis=0) + blur + np.roll(blur, 2, axis=0)) / 3.0
        blur = (np.roll(blur, -2, axis=1) + blur + np.roll(blur, 2, axis=1)) / 3.0
    hp = lum - blur
    gx = (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1)) * gain
    gy = (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0)) * gain
    nz = np.ones_like(gx)
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    garment_bake.save_rgba_png(
        np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5, np.ones_like(gx)], axis=-1),
        dst_path,
        'Non-Color',
    )
    return dst_path.as_posix()


def load_blend_objs(blend_path: Path, names: tuple[str, ...], *, keep_shape_keys: bool = False) -> dict[str, bpy.types.Object]:
    """Append approved objects from `blend_path` in world meters (`UVMap` normalized; optional preserved shape keys)."""
    if not blend_path.is_file():
        raise FileNotFoundError(f'Missing approved Wayfarer source blend: {blend_path}')
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    out: dict[str, bpy.types.Object] = {}
    for o in [x for x in dst.objects if x is not None]:
        bpy.context.collection.objects.link(o)
        mw = o.matrix_world.copy()
        o.parent = None
        o.modifiers.clear()
        if not keep_shape_keys:
            o.shape_key_clear()
        o.matrix_world.identity()
        sc = 0.01 if max((abs((mw @ v.co).z) for v in o.data.vertices), default=0.0) > 5.0 else 1.0
        for v in o.data.vertices:
            v.co = (mw @ v.co) * sc
        if keep_shape_keys and o.data.shape_keys is not None:
            for kb in o.data.shape_keys.key_blocks:
                for pt in kb.data:
                    pt.co = (mw @ pt.co) * sc
        else:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            if (loose := [v for v in bm.verts if not v.link_faces]):
                bmesh.ops.delete(bm, geom=loose, context='VERTS')
                bm.to_mesh(o.data)
            bm.free()
        if o.data.uv_layers:
            o.data.uv_layers[0].name = 'UVMap'
            for ul in [u for u in o.data.uv_layers if u.name != 'UVMap']:
                o.data.uv_layers.remove(ul)
        o.data.update()
        out[o.name] = o
    return out


def export_wayfarer_gate1_maps(
    pid_g1: str,
    dst_prefix: str,
    tex_dir: Path,
    *,
    kind: str,
    macro_name: str,
    macro_crop: tuple[float, float, float],
    gate1_dir: Path = GATE1_WAYFARER,
) -> dict[str, str]:
    """Export calibrated 2K PBR + DetailNormal + DyeWearMask directly from Gate 1 Wayfarer Meshy donor maps."""
    src_tex = gate1_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    col = _load_rgba_raw(src_tex / f'T_{pid_g1}_BaseColor.png')
    n_gl = _load_rgba_raw(src_tex / f'T_{pid_g1}_Normal_GL.png')
    orm = _load_rgba_raw(src_tex / f'T_{pid_g1}_ORM.png')
    h, w = col.shape[0], col.shape[1]
    ao = np.clip(orm[:, :, 0].astype(np.float64), 0.52, 1.0)
    rough = orm[:, :, 1].astype(np.float64)
    metal = orm[:, :, 2].astype(np.float64)
    lin = garment_bake.srgb_to_linear(col[:, :, :3]).astype(np.float64)
    nxy = (n_gl[:, :, :2].astype(np.float64) - 0.5) * 2.0
    nz_mask = (col[:, :, :3].sum(axis=-1) > 0.015)
    dye_r = np.zeros((h, w), dtype=np.float32)
    macro_p = MACRO_REFS / f'{macro_name}-setB' / f'{macro_name}-setB-macro.png'

    if kind == 'g01_linen':
        # Warm natural oatmeal woven linen matching kit-setA (`~[0.74, 0.69, 0.61]` sRGB) + subtle linen macro weave
        lum = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
        med_l = max(float(np.median(lum[nz_mask])) if np.any(nz_mask) else 0.45, 0.05)
        # Preserve darker laced cord / eyelets (`lum < 0.35 * med_l`) untouched while warming oatmeal linen cloth
        is_cord = lum < (0.42 * med_l)
        mac_l = _mirror_tile_macro(macro_p, h, w, macro_crop, tile_px=192)
        mac_lum = 0.2126 * mac_l[:, :, 0] + 0.7152 * mac_l[:, :, 1] + 0.0722 * mac_l[:, :, 2]
        mac_hp = np.clip(mac_lum / np.maximum(_box_mean2d(mac_lum, rad=10), 0.02), 0.80, 1.22)
        linen_lin = lin * np.array([0.96, 0.90, 0.78], dtype=np.float64)[None, None, :] * (0.78 + 0.22 * mac_hp[:, :, None])
        lin = np.where(is_cord[:, :, None], lin * np.array([0.85, 0.78, 0.68])[None, None, :], linen_lin)
        # Add gentle linen weave micro-normal on cloth only
        gx_m = (np.roll(mac_hp, -1, axis=1) - np.roll(mac_hp, 1, axis=1)) * 0.45
        gy_m = (np.roll(mac_hp, -1, axis=0) - np.roll(mac_hp, 1, axis=0)) * 0.45
        nxy[:, :, 0] = np.clip(nxy[:, :, 0] + np.where(is_cord, 0.0, -gx_m), -0.85, 0.85)
        nxy[:, :, 1] = np.clip(nxy[:, :, 1] + np.where(is_cord, 0.0, -gy_m), -0.85, 0.85)
        rough = np.where(is_cord, np.clip(rough, 0.65, 0.85), np.clip(0.84 + (1.0 - ao) * 0.12, 0.82, 0.95))
        metal = np.zeros_like(metal)
        dye_r = np.where(is_cord, 0.0, 0.88).astype(np.float32)

    elif kind == 'g02_vest':
        # Surgical separation of solid walnut leather trim/plackets/waist-straps + brass eyelets/buckles vs quilted wool!
        # Solid leather bands have warm brown chroma (`r > b + 0.085 & r > g * 1.12`) across a continuous >=12px width,
        # whereas muddy splatters inside the quilted wool diamonds fail the spatial continuity density threshold!
        srgb = col[:, :, :3].astype(np.float64)
        lum_s = 0.299 * srgb[:, :, 0] + 0.587 * srgb[:, :, 1] + 0.114 * srgb[:, :, 2]
        # True walnut leather trim/piping/placket/straps are rich saturated chestnut (`R-B > 0.155 & R > 1.26*G`);
        # morphological opening (`erode rad=4 -> dilate rad=3`) erases ragged V-neck & back speckles cleanly!
        warm_brn = ((srgb[:, :, 0] - srgb[:, :, 2]) > 0.155) & (srgb[:, :, 0] > srgb[:, :, 1] * 1.26) & (lum_s > 0.17) & nz_mask
        core_lth = _box_mean2d(warm_brn.astype(np.float64), rad=4) > 0.74
        is_leather = (_box_mean2d(core_lth.astype(np.float64), rad=3) > 0.18) & (warm_brn | (_box_mean2d(warm_brn.astype(np.float64), rad=8) > 0.68))
        # Antique brass eyelets & rectangular side belt buckle frames sit bright golden-amber inside leather zones
        is_brass = (
            (_box_mean2d(is_leather.astype(np.float64), rad=6) > 0.12)
            & (srgb[:, :, 0] > 0.36)
            & (srgb[:, :, 1] > 0.24)
            & ((srgb[:, :, 0] - srgb[:, :, 2]) > 0.15)
            & (lum_s > 0.28)
        )
        # Wool panels: preserve 100% of baked 3D diamond quilting stitch shadows (neutralized green-channel luminance!)
        # while erasing muddy reddish splatters and dialing strictly to Set-A deep matte olive-moss wool!
        g_lin = np.clip(lin[:, :, 1], 0.002, 0.60)
        wool_mask = nz_mask & (~is_leather) & (~is_brass)
        med_g = max(float(np.median(g_lin[wool_mask])) if np.any(wool_mask) else 0.048, 0.015)
        # Neutralize local reddish dirt darkening inside wool by replacing warm speck pixels' low-frequency drop gently
        rel_q = np.clip(g_lin / med_g, 0.25, 1.55)
        # Neutralize all muddy brown weathering spots inside wool diamonds while keeping 100% of diamond stitch shadows!
        is_mud = wool_mask & ((srgb[:, :, 0] - srgb[:, :, 2]) > 0.030) & (srgb[:, :, 0] > srgb[:, :, 1] * 1.03)
        q_env = _box_mean2d(rel_q, rad=8)
        rel_q_clean = np.where(is_mud, np.maximum(rel_q, q_env * 0.96), rel_q) ** 0.92
        olive_tgt = np.array([0.031, 0.039, 0.017], dtype=np.float64)[None, None, :]  # Deep Set-A forest-olive moss!
        wool_lin = np.clip(olive_tgt * rel_q_clean[:, :, None], 0.004, 0.19)
        # Rich dark matte-satin walnut leather trim/straps/laces (ZERO false bronze metallic sheen!)
        lth_lum = np.clip(0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2], 0.004, 0.40)
        med_lth = max(float(np.median(lth_lum[is_leather])) if np.any(is_leather) else 0.045, 0.015)
        rel_lth = np.clip(lth_lum / med_lth, 0.35, 1.45) ** 0.82
        lth_lin = np.clip(np.array([0.068, 0.032, 0.015], dtype=np.float64)[None, None, :] * rel_lth[:, :, None], 0.006, 0.20)
        # Antique brass hardware
        brs_lin = np.clip(lin * np.array([1.15, 1.02, 0.65], dtype=np.float64)[None, None, :], 0.04, 0.55)
        lin = np.where(is_brass[:, :, None], brs_lin, np.where(is_leather[:, :, None], lth_lin, wool_lin))
        rough = np.where(is_brass, 0.34, np.where(is_leather, np.clip(0.64 + (1.0 - ao) * 0.12, 0.58, 0.76), np.clip(0.88 + (1.0 - ao) * 0.10, 0.85, 0.96)))
        metal = np.where(is_brass, 0.88, 0.0)
        dye_r = np.where(wool_mask, 0.90, 0.0).astype(np.float32)

    elif kind == 'g03_trousers':
        # Composite real Set-B fine dark walnut-charcoal herringbone tweed weave + high-pass detail normal over donor folds!
        lum = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
        med_l = max(float(np.median(lum[nz_mask])) if np.any(nz_mask) else 0.075, 0.015)
        rel_fold = np.clip(lum / med_l, 0.35, 1.45) ** 0.88
        # Tile fine 2x herringbone tweed cleanly across 2K UV space (`tile_px=128` -> crisp Set-A diagonal twill!)
        mac_l = _mirror_tile_macro(macro_p, h, w, macro_crop, tile_px=128)
        mac_lum = 0.2126 * mac_l[:, :, 0] + 0.7152 * mac_l[:, :, 1] + 0.0722 * mac_l[:, :, 2]
        mac_med = max(float(np.median(mac_lum)), 0.01)
        mac_hp = np.clip(mac_lum / np.maximum(_box_mean2d(mac_lum, rad=8), 0.008), 0.55, 1.55)
        # Deep charcoal-walnut Set-A herringbone tweed modulated by baked folds & crisp diagonal twill!
        tweed_col = np.array([0.042, 0.035, 0.030], dtype=np.float64)[None, None, :]
        mac_col_norm = np.clip((mac_l / mac_med) ** 1.35, 0.42, 1.75)
        lin = np.clip(tweed_col * (0.20 + 0.80 * mac_col_norm) * rel_fold[:, :, None], 0.004, 0.24)
        gx_t = (np.roll(mac_hp, -1, axis=1) - np.roll(mac_hp, 1, axis=1)) * 1.25
        gy_t = (np.roll(mac_hp, -1, axis=0) - np.roll(mac_hp, 1, axis=0)) * 1.25
        nxy[:, :, 0] = np.clip(nxy[:, :, 0] * 0.92 - gx_t, -0.82, 0.82)
        nxy[:, :, 1] = np.clip(nxy[:, :, 1] * 0.92 - gy_t, -0.82, 0.82)
        rough = np.clip(0.86 + (1.0 - ao) * 0.10, 0.84, 0.95)
        metal = np.zeros_like(metal)
        dye_r = np.full((h, w), 0.88, dtype=np.float32)

    elif kind == 'g04_boots':
        # Rich Set-A dark espresso-chestnut worn leather (eliminating plum cast) + untouched antique brass ankle buckle!
        is_brass = metal > 0.25
        lum = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
        lth_m = nz_mask & (~is_brass)
        med_l = max(float(np.median(lum[lth_m])) if np.any(lth_m) else 0.036, 0.008)
        rel_b = np.clip(lum / med_l, 0.32, 1.65) ** 0.86
        esp_lin = np.clip(np.array([0.044, 0.020, 0.0105], dtype=np.float64)[None, None, :] * rel_b[:, :, None], 0.003, 0.22)
        brs_lin = np.clip(lin * np.array([1.20, 1.05, 0.62], dtype=np.float64)[None, None, :], 0.04, 0.55)
        lin = np.where(is_brass[:, :, None], brs_lin, esp_lin)
        # Matte-satin saddle leather (`0.54-0.74`, subtle burnish on brighter crests, 0 plastic sheen!)
        rough = np.where(is_brass, 0.34, np.clip(0.64 + (1.0 - ao) * 0.14 - (rel_b - 1.0) * 0.08, 0.52, 0.76))
        metal = np.where(is_brass, 0.88, 0.0)
        dye_r = np.zeros((h, w), dtype=np.float32)

    elif kind == 'g05_cloak':
        # Set-A deep forest-pine fulled wool + fine brushed wool macro texture + untouched antique brass throat ring-pin clasp!
        # Fill isolated black Cycles bake ray-miss pinholes inside valid wool UV islands cleanly from pine-wool base!
        miss_g05 = (~nz_mask) & (_box_mean2d(nz_mask.astype(np.float64), rad=6) > 0.35)
        nz_mask = nz_mask | miss_g05
        srgb = col[:, :, :3].astype(np.float64)
        is_brass = (~miss_g05) & ((metal > 0.20) | ((srgb[:, :, 0] > srgb[:, :, 1] * 1.16) & ((srgb[:, :, 0] - srgb[:, :, 2]) > 0.09) & nz_mask))
        lum = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
        wool_m = nz_mask & (~is_brass) & (~miss_g05)
        med_l = max(float(np.median(lum[wool_m])) if np.any(wool_m) else 0.034, 0.008)
        lum = np.where(miss_g05, med_l, lum)
        rel_c = np.clip(lum / med_l, 0.38, 1.48) ** 0.90
        mac_l = _mirror_tile_macro(macro_p, h, w, macro_crop, tile_px=192)
        mac_lum = 0.2126 * mac_l[:, :, 0] + 0.7152 * mac_l[:, :, 1] + 0.0722 * mac_l[:, :, 2]
        mac_hp = np.clip(mac_lum / np.maximum(_box_mean2d(mac_lum, rad=10), 0.008), 0.82, 1.18)
        pine_lin = np.clip(np.array([0.022, 0.033, 0.020], dtype=np.float64)[None, None, :] * rel_c[:, :, None] * (0.80 + 0.20 * mac_hp[:, :, None]), 0.004, 0.18)
        brs_lin = np.clip(np.array([0.36, 0.24, 0.08], dtype=np.float64)[None, None, :] * np.clip(lum[:, :, None] / max(med_l, 0.02), 0.5, 1.5), 0.06, 0.58)
        lin = np.where(is_brass[:, :, None], brs_lin, pine_lin)
        nxy = np.where(miss_g05[:, :, None], 0.0, nxy)
        gx_c = (np.roll(mac_hp, -1, axis=1) - np.roll(mac_hp, 1, axis=1)) * 0.40
        gy_c = (np.roll(mac_hp, -1, axis=0) - np.roll(mac_hp, 1, axis=0)) * 0.40
        nxy[:, :, 0] = np.clip(nxy[:, :, 0] + np.where(is_brass, 0.0, -gx_c), -0.82, 0.82)
        nxy[:, :, 1] = np.clip(nxy[:, :, 1] + np.where(is_brass, 0.0, -gy_c), -0.82, 0.82)
        rough = np.where(is_brass, 0.32, np.clip(0.88 + (1.0 - ao) * 0.10, 0.85, 0.96))
        metal = np.where(is_brass, 0.88, 0.0)
        dye_r = np.where(is_brass, 0.0, 1.0).astype(np.float32)

    col_out = np.ones((h, w, 4), dtype=np.float32)
    col_out[:, :, :3] = np.where(nz_mask[:, :, None], garment_bake.linear_to_srgb(np.clip(lin, 0.0, 1.0).astype(np.float32)), col[:, :, :3])
    nz_n = np.sqrt(np.clip(1.0 - nxy[:, :, 0] ** 2 - nxy[:, :, 1] ** 2, 0.04, 1.0))
    ngl_out = np.stack([(nxy[:, :, 0] * 0.5 + 0.5), (nxy[:, :, 1] * 0.5 + 0.5), (nz_n * 0.5 + 0.5), np.ones((h, w))], axis=-1).astype(np.float32)
    ndx_out = ngl_out.copy()
    ndx_out[:, :, 1] = 1.0 - ndx_out[:, :, 1]
    orm_out = np.stack([ao, rough, metal, np.ones((h, w))], axis=-1).astype(np.float32)
    mask_out = np.zeros((h, w, 4), dtype=np.float32)
    mask_out[:, :, 0] = dye_r
    mask_out[:, :, 2] = np.clip((1.0 - ao) * 1.40, 0.04, 0.90).astype(np.float32)
    mask_out[:, :, 3] = 1.0

    p_bc, p_ngl, p_ndx, p_orm, p_mask, p_det = (
        tex_dir / f'T_{dst_prefix}_{s}.png' for s in ('BaseColor', 'Normal_GL', 'Normal_DX', 'ORM', 'DyeWearMask', 'DetailNormal_DX')
    )
    garment_bake.save_rgba_png(col_out, p_bc, 'sRGB')
    garment_bake.save_rgba_png(ngl_out, p_ngl, 'Non-Color')
    garment_bake.save_rgba_png(ndx_out, p_ndx, 'Non-Color')
    garment_bake.save_rgba_png(orm_out, p_orm, 'Non-Color')
    garment_bake.save_rgba_png(mask_out, p_mask, 'Non-Color')
    bake_detail_normal_dx_from_macro(macro_p, p_det, macro_crop)
    return {
        'baseColor': p_bc.as_posix(), 'normalGL': p_ngl.as_posix(), 'normalDX': p_ndx.as_posix(),
        'orm': p_orm.as_posix(), 'dyeWearMask': p_mask.as_posix(), 'detailNormalDX': p_det.as_posix(),
    }


def wire_cycles_preview_mat(mat, maps: dict[str, str], rough_scale: float = 1.0, metallic_override: float | None = None) -> None:
    """Wire Principled BSDF nodes on `mat` so `.blend` masters render directly in matched Cycles A/B verification."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    if 'baseColor' in maps and Path(maps['baseColor']).is_file():
        tc = nt.nodes.new('ShaderNodeTexImage')
        tc.image = bpy.data.images.load(maps['baseColor'], check_existing=False)
        tc.image.colorspace_settings.name = 'sRGB'
        nt.links.new(tc.outputs['Color'], bsdf.inputs['Base Color'])
    if 'orm' in maps and Path(maps['orm']).is_file():
        to = nt.nodes.new('ShaderNodeTexImage')
        to.image = bpy.data.images.load(maps['orm'], check_existing=False)
        to.image.colorspace_settings.name = 'Non-Color'
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(to.outputs['Color'], sep.inputs['Color'])
        mr = nt.nodes.new('ShaderNodeMath')
        mr.operation = 'MULTIPLY'
        mr.inputs[1].default_value = rough_scale
        nt.links.new(sep.outputs['Green'], mr.inputs[0])
        nt.links.new(mr.outputs['Value'], bsdf.inputs['Roughness'])
        if metallic_override is None:
            nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    if metallic_override is not None:
        bsdf.inputs['Metallic'].default_value = metallic_override
    n_key = 'normalGL' if 'normalGL' in maps else 'normalDX'
    if n_key in maps and Path(maps[n_key]).is_file():
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.image = bpy.data.images.load(maps[n_key], check_existing=False)
        tn.image.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])


def clear_morphs_host(
    outer_obj,
    host_obj,
    min_clr: float = 0.0055,
    skip_v: set[int] | None = None,
    include_basis: bool = False,
    smooth_iters: int = 1,
    max_abs_x: float | None = None,
) -> None:
    """Guarantee `outer_obj`'s multi-build morph targets stay outside `host_obj`'s matching morph targets."""
    if outer_obj.data.shape_keys is None or host_obj.data.shape_keys is None:
        return
    bnames = tuple(dict.fromkeys((('Basis',) if include_basis else ()) + (*wc.CORNER_BUILDS,)))
    for bname in bnames:
        okb = outer_obj.data.shape_keys.key_blocks.get(bname)
        hkb = host_obj.data.shape_keys.key_blocks.get(bname)
        if okb is None or hkb is None:
            continue
        th, to = host_obj.copy(), outer_obj.copy()
        th.data, to.data = host_obj.data.copy(), outer_obj.data.copy()
        th.shape_key_clear(); to.shape_key_clear()
        for i, pt in enumerate(hkb.data):
            th.data.vertices[i].co = pt.co.copy()
        for i, pt in enumerate(okb.data):
            to.data.vertices[i].co = pt.co.copy()
        th.data.update(); to.data.update()
        # Strip inward-facing double-wall lining (and optional arm sleeves `|x| > max_abs_x`) on `th`!
        bm_th = bmesh.new(); bm_th.from_mesh(th.data); bm_th.normal_update()
        cx_h = sum(v.co.x for v in bm_th.verts) / max(len(bm_th.verts), 1)
        cy_h = sum(v.co.y for v in bm_th.verts) / max(len(bm_th.verts), 1)
        drop_h = [
            f for f in bm_th.faces
            if (max_abs_x is not None and abs(float(f.calc_center_median().x) - cx_h) > max_abs_x)
            or (
                f.normal.z < 0.35
                and Vector((f.calc_center_median().x - cx_h, f.calc_center_median().y - cy_h, 0.35 * max(f.calc_center_median().z - 1.50, 0.0))).dot(f.normal) < 0.05
            )
        ]
        if drop_h and len(drop_h) < len(bm_th.faces) - 20:
            bmesh.ops.delete(bm_th, geom=drop_h, context='FACES')
            bm_th.to_mesh(th.data); th.data.update()
        bm_th.free()
        du.clear_mesh_outside_surface(to, th, min_clearance_m=min_clr, max_search_m=0.065, smooth_iters=smooth_iters)
        skip = skip_v or set()
        for i, v in enumerate(to.data.vertices):
            if i not in skip:
                okb.data[i].co = v.co.copy()
                if bname == 'Basis':
                    outer_obj.data.vertices[i].co = v.co.copy()
        bpy.data.objects.remove(th, do_unlink=True); bpy.data.objects.remove(to, do_unlink=True)
    if include_basis:
        outer_obj.data.update()


def apply_g01_f100_gravity_belly_drape(g01, jpos: dict[str, Vector]) -> None:
    """Hang `g01` lower front linen skirt smoothly down from widest F050/F100 belly equator (0 belly dimpling!)."""
    if g01.data.shape_keys is None or 'Basis' not in g01.data.shape_keys.key_blocks:
        return
    pel = jpos['pelvis']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    base_kb = g01.data.shape_keys.key_blocks['Basis']
    n_pts = np.array([pt.co[:] for pt in base_kb.data], dtype=np.float64)
    eq_m = (n_pts[:, 2] >= pel_z + 0.040) & (n_pts[:, 2] <= pel_z + 0.165) & (np.abs(n_pts[:, 0] - sp_x) < 0.25)
    sk_ids = np.where((n_pts[:, 2] < pel_z + 0.095) & (np.abs(n_pts[:, 0] - sp_x) < 0.28))[0]
    if not np.any(eq_m) or len(sk_ids) == 0:
        return
    n_bins = 36
    ang_e = np.arctan2(n_pts[eq_m, 1] - sp_y, n_pts[eq_m, 0] - sp_x)
    bins_e = np.floor((ang_e + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins
    for bname in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
        kb = g01.data.shape_keys.key_blocks.get(bname)
        if kb is None:
            continue
        pts = np.array([pt.co[:] for pt in kb.data], dtype=np.float64)
        r1_e = np.hypot(pts[eq_m, 0] - sp_x, pts[eq_m, 1] - sp_y)
        r_max_b = np.zeros(n_bins, dtype=np.float64)
        dy_min_b = np.zeros(n_bins, dtype=np.float64)
        for b in range(n_bins):
            sel = bins_e == b
            if np.any(sel):
                r_max_b[b] = float(np.percentile(r1_e[sel], 92))
                dy_min_b[b] = float(np.percentile(pts[eq_m][sel, 1], 8))
        for _ in range(4):
            r_max_b = 0.5 * r_max_b + 0.25 * np.roll(r_max_b, -1) + 0.25 * np.roll(r_max_b, 1)
            dy_min_b = 0.5 * dy_min_b + 0.25 * np.roll(dy_min_b, -1) + 0.25 * np.roll(dy_min_b, 1)
        for vi in sk_ids:
            wh = min(max((pel_z + 0.095 - n_pts[vi, 2]) / 0.11, 0.0), 1.0)
            wh = wh * wh * (3.0 - 2.0 * wh)
            b = int(math.floor((math.atan2(n_pts[vi, 1] - sp_y, n_pts[vi, 0] - sp_x) + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
            rc = math.hypot(pts[vi, 0] - sp_x, pts[vi, 1] - sp_y)
            r_tgt = max(rc, r_max_b[b] + 0.004)
            if rc > 1e-4 and r_tgt > rc:
                pts[vi, 0] += ((pts[vi, 0] - sp_x) / rc) * (r_tgt - rc) * (0.90 * wh)
                pts[vi, 1] += ((pts[vi, 1] - sp_y) / rc) * (r_tgt - rc) * (0.90 * wh)
            if n_pts[vi, 1] < sp_y - 0.02 and pts[vi, 1] > dy_min_b[b]:
                pts[vi, 1] += (dy_min_b[b] - pts[vi, 1]) * (0.90 * wh)
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


def build_wayfarer_clip_proxy(src_obj, host_obj, jpos: dict[str, Vector], *, kind: str, rim_inset_m: float, name: str):
    """Build `SM_g01_ClipProxy` / `SM_g02_ClipProxy` keeping keyhole chest skin & distal wrists/waist unclipped."""
    import garment_body
    cp_src = src_obj.copy(); cp_src.data = src_obj.data.copy(); bpy.context.collection.objects.link(cp_src)
    bm = bmesh.new(); bm.from_mesh(cp_src.data)
    sp_x, sp_y, nk_z = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z)
    ua_sp = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    min_z = min((v.co.z for v in cp_src.data.vertices), default=0.0)
    drop = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if kind == 'g01':
            if fc.z > nk_z - 0.22 and fc.y < sp_y and abs(fc.x - sp_x) < 0.036:
                drop.append(f); continue
            if abs(fc.x - sp_x) > ua_sp + 0.08:
                sd = 'l' if fc.x >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax = ha - la
                if float((fc - la).dot(ax) / max(float(ax.length_squared), 1e-6)) > 0.42:
                    drop.append(f)
        else:
            if (fc.z > nk_z - 0.235 and fc.y < sp_y and abs(fc.x - sp_x) < 0.068) or fc.z < min_z + 0.038:
                drop.append(f)
    if drop:
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
    bm.to_mesh(cp_src.data); bm.free(); cp_src.data.update()
    cp = garment_body.build_mutable_clip_proxy(cp_src, host_obj, rim_inset_m=rim_inset_m, name=name)
    if kind == 'g01':
        for vc_p in cp.data.vertices:
            if abs(vc_p.co.x - sp_x) > ua_sp + 0.08:
                sd = 'l' if vc_p.co.x >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax = ha - la
                u = float((vc_p.co - la).dot(ax) / max(float(ax.length_squared), 1e-6))
                if u > 0.48:
                    vc_p.co = (la + ax * 0.48) + (vc_p.co - (la + ax * min(u, 1.0))) * 0.85
        cp.data.update()
    bpy.data.objects.remove(cp_src, do_unlink=True)
    return cp


def export_relaxed_stand_setA_anim(body_fbx: Path, out_fbx: Path) -> str:
    """Export 2-frame `Anim_RelaxedStand_SetA.fbx` lowering 42° A-pose arms by `21.0°` around world Y."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    for o in [o for o in bpy.data.objects if o is not rig]:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    mw_inv = rig.matrix_world.inverted()
    for bname, deg_y in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        pb = rig.pose.bones.get(bname)
        if pb is None:
            continue
        rest_w = rig.matrix_world @ pb.bone.matrix_local
        rot_w = Matrix.Rotation(math.radians(deg_y), 3, 'Y')
        pb.matrix = mw_inv @ (Matrix.Translation(rest_w.translation) @ (rot_w @ rest_w.to_3x3()).to_4x4())
        bpy.context.view_layer.update()
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 2
    for fr in (1, 2):
        bpy.context.scene.frame_set(fr)
        for pb in rig.pose.bones:
            pb.keyframe_insert(data_path='location', frame=fr)
            pb.keyframe_insert(data_path='rotation_quaternion', frame=fr)
    bpy.ops.object.mode_set(mode='OBJECT')
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={'ARMATURE'},
        add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
        axis_forward='-Y', axis_up='Z', global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE',
    )
    return out_fbx.as_posix()


def polish_g05_shoulders_clasp_and_back(ren_o, sim_o, host_g02, maps_5: dict, jpos: dict, host_g01_21=None) -> int:
    """Clear `g05` cloak shoulders smoothly over `host_g02` & `g01` (`0` pokes, `0` spikes), repaint smeared collar yellow to wool, and seat crisp vertical 3D bronze penannular brooch (`spine_05` rigid)."""
    from mathutils.bvhtree import BVHTree

    sp_x, sp_y = float(jpos['spine_03'].x), float(jpos['spine_03'].y)
    ua_z, nk_z = float(jpos['upperarm_l'].z), float(jpos['neck_01'].z)
    host_g02.data.calc_loop_triangles()
    g2_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g02.data.loop_triangles]
    g1_pts_21, g1_tris_21 = [], []
    if host_g01_21 is not None:
        host_g01_21.data.calc_loop_triangles()
        g1_pts_21 = [v.co[:] for v in host_g01_21.data.vertices]
        g1_tris_21 = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in host_g01_21.data.loop_triangles
            if float(host_g01_21.data.polygons[lt.polygon_index].center.z) > ua_z - 0.16
            and abs(float(host_g01_21.data.polygons[lt.polygon_index].center.x) - sp_x) < 0.34
        ]

    # Repaint stretched flat Meshy yellow throat smear back to forest-green wool & stamp clean 24×24 bronze swatch at corner `(0.004..0.010)`!
    bc_path, orm_path, nrm_gl_p, nrm_dx_p = maps_5.get('baseColor', ''), maps_5.get('orm', ''), maps_5.get('normalGL', ''), maps_5.get('normalDX', '')
    if bc_path and Path(bc_path).is_file() and ren_o.data.uv_layers.active is not None:
        im_bc = bpy.data.images.load(bc_path, check_existing=False)
        w5, h5 = im_bc.size
        bc5 = np.empty(w5 * h5 * 4, dtype=np.float32); im_bc.pixels.foreach_get(bc5); bc5 = bc5.reshape((h5, w5, 4))
        im_or = bpy.data.images.load(orm_path, check_existing=False) if (orm_path and Path(orm_path).is_file()) else None
        or5 = None
        if im_or is not None:
            or5 = np.empty(im_or.size[0] * im_or.size[1] * 4, dtype=np.float32); im_or.pixels.foreach_get(or5); or5 = or5.reshape((im_or.size[1], im_or.size[0], 4))
        uvl = ren_o.data.uv_layers.active.data
        for poly in ren_o.data.polygons:
            if float(poly.center.z) > 1.50 and float(poly.center.y) < sp_y - 0.03:
                us = [float(uvl[li].uv.x) for li in poly.loop_indices]
                vs = [float(uvl[li].uv.y) for li in poly.loop_indices]
                x0, x1 = max(0, int(min(us) * (w5 - 1)) - 12), min(w5, int(max(us) * (w5 - 1)) + 13)
                y0, y1 = max(0, int(min(vs) * (h5 - 1)) - 12), min(h5, int(max(vs) * (h5 - 1)) + 13)
                sub = bc5[y0:y1, x0:x1]
                ym = (sub[:, :, 0] > 0.28) & (sub[:, :, 1] > 0.20) & ((sub[:, :, 0] - sub[:, :, 2]) > 0.10)
                if np.any(ym):
                    lum_y = np.clip((0.30 * sub[:, :, 0] + 0.59 * sub[:, :, 1] + 0.11 * sub[:, :, 2])[ym] / 0.32, 0.65, 1.15)
                    sub[ym, 0], sub[ym, 1], sub[ym, 2] = np.clip(lum_y * 0.165, 0.08, 0.22), np.clip(lum_y * 0.215, 0.10, 0.28), np.clip(lum_y * 0.145, 0.07, 0.19)
                    if or5 is not None and or5.shape[:2] == bc5.shape[:2]:
                        sub_o = or5[y0:y1, x0:x1]; sub_o[ym, 1] = 0.86; sub_o[ym, 2] = 0.0
        # Write clean burnished-bronze swatch in bottom-left margin (`0..28 px`) for the 1-island 3D penannular brooch
        sw_n = max(16, min(32, w5 // 64))
        bc5[:sw_n, :sw_n, 0], bc5[:sw_n, :sw_n, 1], bc5[:sw_n, :sw_n, 2], bc5[:sw_n, :sw_n, 3] = 0.72, 0.54, 0.24, 1.0
        im_bc.pixels.foreach_set(bc5.ravel()); im_bc.save(); bpy.data.images.remove(im_bc)
        if im_or is not None and or5 is not None:
            sw_o = max(16, min(32, or5.shape[1] // 64))
            or5[:sw_o, :sw_o, 0], or5[:sw_o, :sw_o, 1], or5[:sw_o, :sw_o, 2], or5[:sw_o, :sw_o, 3] = 0.92, 0.30, 0.94, 1.0
            im_or.pixels.foreach_set(or5.ravel()); im_or.save(); bpy.data.images.remove(im_or)
        for np_p in (nrm_gl_p, nrm_dx_p):
            if np_p and Path(np_p).is_file():
                im_n = bpy.data.images.load(np_p, check_existing=False)
                wn, hn = im_n.size; sw_nn = max(16, min(32, wn // 64))
                an = np.empty(wn * hn * 4, dtype=np.float32); im_n.pixels.foreach_get(an); an = an.reshape((hn, wn, 4))
                an[:sw_nn, :sw_nn, 0], an[:sw_nn, :sw_nn, 1], an[:sw_nn, :sw_nn, 2], an[:sw_nn, :sw_nn, 3] = 0.5, 0.5, 1.0, 1.0
                im_n.pixels.foreach_set(an.ravel()); im_n.save(); bpy.data.images.remove(im_n)

    for ck in (ren_o, sim_o):
        if ck is None or ck.data.shape_keys is None or host_g02.data.shape_keys is None:
            continue
        n_v = len(ck.data.vertices)
        adj: list[list[int]] = [[] for _ in range(n_v)]
        for e in ck.data.edges:
            adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
        b_ck = ck.data.shape_keys.key_blocks['Basis']
        for kb_c in ck.data.shape_keys.key_blocks:
            bn = kb_c.name
            kb_2 = host_g02.data.shape_keys.key_blocks.get(bn)
            if kb_2 is None:
                continue
            pts_u = [pt.co[:] for pt in kb_2.data]
            tris_u = list(g2_tris)
            if bn == 'Basis' and g1_pts_21 and g1_tris_21:
                off1 = len(pts_u); pts_u.extend(g1_pts_21)
                tris_u.extend([[t[0] + off1, t[1] + off1, t[2] + off1] for t in g1_tris_21])
            bvh2 = BVHTree.FromPolygons(pts_u, tris_u, all_triangles=True)
            z_base_c = 1.772 if bn == 'Basis' else (1.800 if 'F100' in bn else 1.786)
            x_sh_lim = 0.242 if bn == 'Basis' else (0.282 if 'F100' in bn else 0.262)
            # Curve shoulder ceiling downward past `g02`'s shoulder crest (`ax > 0.200`) & tuck origami flaps (`> x_sh_lim`)!
            for vi in range(n_v):
                p0, pv_i = b_ck.data[vi].co, kb_c.data[vi].co
                ax_i = abs(float(pv_i.x) - sp_x)
                if ax_i > 0.105 and float(p0.y) < sp_y + 0.115 and float(pv_i.z) > 1.54:
                    if ax_i > x_sh_lim:
                        w_in = min(max((float(pv_i.z) - 1.54) / 0.14, 0.0), 1.0)
                        pv_i.x = sp_x + math.copysign(x_sh_lim + (ax_i - x_sh_lim) * (1.0 - 0.68 * w_in), float(pv_i.x) - sp_x)
                        ax_i = abs(float(pv_i.x) - sp_x)
                    z_cap_i = z_base_c - max(0.0, ax_i - 0.200) * 0.82
                    if float(pv_i.z) > z_cap_i:
                        pv_i.z = z_cap_i
            for _pass_sh in range(3):
                need = np.zeros((n_v, 3), dtype=np.float64)
                # Restrict lift to front/top (`y < sp_y+0.095` center, `sp_y+0.125` outer shoulder cap `ax>0.175`) -> 0 back-clay bleed & 0 g02 shoulder poke!
                for vi in range(n_v):
                    p0 = b_ck.data[vi].co
                    ax0 = abs(float(p0.x) - sp_x)
                    y_lim_v = (sp_y + 0.125) if ax0 > 0.175 else (sp_y + 0.095)
                    if float(p0.z) < ua_z - 0.18 or ax0 > 0.36 or float(p0.y) >= y_lim_v:
                        continue
                    w_y = 1.0 - min(max((float(p0.y) - (y_lim_v - 0.050)) / 0.050, 0.0), 1.0)
                    w_y = w_y * w_y * (3.0 - 2.0 * w_y)
                    if w_y <= 1e-4:
                        continue
                    pv = kb_c.data[vi].co
                    z_cap_v = z_base_c - max(0.0, abs(float(pv.x) - sp_x) - 0.215) * 0.78
                    hz = bvh2.ray_cast((pv.x, pv.y, pv.z - 0.045), (0.0, 0.0, 1.0), 0.145)[0]
                    if hz is not None:
                        z_req = min(float(hz.z) + 0.0155, z_cap_v)
                        if float(pv.z) < z_req:
                            need[vi, 2] = max(need[vi, 2], (z_req - float(pv.z)) * w_y)
                    if ax0 > 0.13 and float(p0.z) > ua_z - 0.12:
                        sgn_v = 1.0 if float(pv.x) >= sp_x else -1.0
                        hx = bvh2.ray_cast((sp_x + sgn_v * 0.55, pv.y, pv.z), (-sgn_v, 0.0, 0.0), 0.50)[0]
                        if hx is not None and abs(float(pv.x) - sp_x) < abs(float(hx.x) - sp_x) + 0.0145:
                            dx_r = ((abs(float(hx.x) - sp_x) + 0.0145) - abs(float(pv.x) - sp_x)) * w_y
                            if dx_r > abs(float(need[vi, 0])):
                                need[vi, 0] = sgn_v * min(dx_r, 0.036)
                for poly_c in ck.data.polygons:
                    v_ids = list(poly_c.vertices)
                    c0 = sum((b_ck.data[i].co for i in v_ids), Vector()) / float(len(v_ids))
                    y_lim_c = (sp_y + 0.125) if abs(float(c0.x) - sp_x) > 0.175 else (sp_y + 0.095)
                    if float(c0.z) < ua_z - 0.16 or abs(float(c0.x) - sp_x) > 0.36 or float(c0.y) >= y_lim_c:
                        continue
                    w_yc = 1.0 - min(max((float(c0.y) - (y_lim_c - 0.050)) / 0.050, 0.0), 1.0)
                    w_yc = w_yc * w_yc * (3.0 - 2.0 * w_yc)
                    if w_yc <= 1e-4:
                        continue
                    pts_tri = [kb_c.data[i].co for i in v_ids]
                    samps = [sum(pts_tri, Vector()) / float(len(pts_tri))] + [0.5 * (pts_tri[k] + pts_tri[(k + 1) % len(pts_tri)]) for k in range(len(pts_tri))]
                    for sp_t in samps:
                        hz_t = bvh2.ray_cast((sp_t.x, sp_t.y, sp_t.z - 0.045), (0.0, 0.0, 1.0), 0.145)[0]
                        if hz_t is not None and float(sp_t.z) < float(hz_t.z) + 0.015:
                            z_req_t = min(float(hz_t.z) + 0.0165, z_base_c - max(0.0, abs(float(sp_t.x) - sp_x) - 0.215) * 0.78)
                            for vi in v_ids:
                                if float(kb_c.data[vi].co.z) < z_req_t:
                                    need[vi, 2] = max(need[vi, 2], (z_req_t - float(kb_c.data[vi].co.z)) * w_yc)
                        if abs(float(sp_t.x) - sp_x) > 0.14 and float(sp_t.z) > ua_z - 0.12:
                            sgn_t = 1.0 if float(sp_t.x) >= sp_x else -1.0
                            hx_t = bvh2.ray_cast((sp_x + sgn_t * 0.55, sp_t.y, sp_t.z), (-sgn_t, 0.0, 0.0), 0.50)[0]
                            if hx_t is not None and abs(float(sp_t.x) - sp_x) < abs(float(hx_t.x) - sp_x) + 0.0145:
                                x_req_t = abs(float(hx_t.x) - sp_x) + 0.0150
                                for vi in v_ids:
                                    if abs(float(kb_c.data[vi].co.x) - sp_x) < x_req_t:
                                        dx_t = (x_req_t - abs(float(kb_c.data[vi].co.x) - sp_x)) * w_yc
                                        if dx_t > abs(float(need[vi, 0])):
                                            need[vi, 0] = sgn_t * min(dx_t, 0.038)
                if np.any(np.abs(need) > 1e-5):
                    sm = need.copy()
                    for it in range(8):
                        nxt = sm.copy()
                        for vi in range(n_v):
                            y_lm = (sp_y + 0.125) if abs(float(b_ck.data[vi].co.x) - sp_x) > 0.175 else (sp_y + 0.095)
                            if adj[vi] and float(b_ck.data[vi].co.y) < y_lm:
                                bl = 0.40 * sm[vi] + 0.60 * sm[adj[vi]].mean(axis=0)
                                nxt[vi] = np.where(np.abs(need[vi]) > np.abs(bl), need[vi], bl) if it < 6 else bl
                        sm = nxt
                    for vi in range(n_v):
                        y_lm = (sp_y + 0.125) if abs(float(b_ck.data[vi].co.x) - sp_x) > 0.175 else (sp_y + 0.095)
                        if float(b_ck.data[vi].co.y) < y_lm and float(np.dot(sm[vi], sm[vi])) > 1e-10:
                            kb_c.data[vi].co += Vector(sm[vi].tolist())
                            if abs(float(kb_c.data[vi].co.x) - sp_x) > 0.105 and float(b_ck.data[vi].co.y) < y_lm:
                                kb_c.data[vi].co.z = min(float(kb_c.data[vi].co.z), z_base_c - max(0.0, abs(float(kb_c.data[vi].co.x) - sp_x) - 0.215) * 0.78)
            if bn == 'Basis':
                for vi in range(n_v): ck.data.vertices[vi].co = kb_c.data[vi].co.copy()
        # Preserve double-walled `ren_o` outer/inner wall separation (never apply unguarded `smooth_vert` on solidified cloak!)
        ck.data.update()

    # Append crisp vertical 3.6 cm burnished-bronze penannular ring-pin brooch (`2` welded UV islands <= 48, `100%` rigid `spine_05`, proud of throat!)
    clasp_start = len(ren_o.data.vertices)
    if ren_o.data.shape_keys is not None:
        b_ren = ren_o.data.shape_keys.key_blocks['Basis']
        cl_z0 = nk_z - 0.040
        col_vs = [i for i in range(clasp_start) if abs(float(b_ren.data[i].co.x) - sp_x) < 0.052 and float(b_ren.data[i].co.y) < sp_y - 0.04 and abs(float(b_ren.data[i].co.z) - cl_z0) < 0.042]
        g2_b0 = host_g02.data.shape_keys.key_blocks['Basis']
        bvh_g2_b0 = BVHTree.FromPolygons([pt.co[:] for pt in g2_b0.data], g2_tris, all_triangles=True)
        ys_col = [float(b_ren.data[i].co.y) for i in col_vs] if col_vs else [sp_y - 0.100]
        hg2_c = bvh_g2_b0.ray_cast(Vector((sp_x, -0.60, cl_z0)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
        cl_y0 = min(min(ys_col), (float(hg2_c.y) if hg2_c is not None else sp_y - 0.100)) - 0.0065
        # Pull front green cloak collar lapels (`0.01..0.145`) directly into the bronze brooch on the collar join (`0` floating gap!)
        for kb_lp in ren_o.data.shape_keys.key_blocks:
            for i_lp in range(clasp_start):
                p_lp = kb_lp.data[i_lp].co
                ax_lp = abs(float(p_lp.x) - sp_x)
                if 0.008 < ax_lp < 0.145 and float(p_lp.y) < sp_y - 0.015 and (cl_z0 - 0.045) < float(p_lp.z) < (cl_z0 + 0.055):
                    w_lp = (1.0 - min(max((ax_lp - 0.008) / 0.137, 0.0), 1.0)) * (1.0 - min(abs(float(p_lp.z) - cl_z0) / 0.052, 1.0))
                    p_lp.x = sp_x + (float(p_lp.x) - sp_x) * (1.0 - 0.48 * w_lp)
                    p_lp.y = float(p_lp.y) * (1.0 - 0.72 * w_lp) + (cl_y0 + 0.0045) * (0.72 * w_lp)
                    p_lp.z = float(p_lp.z) * (1.0 - 0.55 * w_lp) + cl_z0 * (0.55 * w_lp)
                    if kb_lp.name == 'Basis': ren_o.data.vertices[i_lp].co = p_lp.copy()
        saved_kbs_c = {kb.name: [pt.co.copy() for pt in kb.data] for kb in ren_o.data.shape_keys.key_blocks}
        ren_o.shape_key_clear(); bm_b = bmesh.new(); bm_b.from_mesh(ren_o.data)
        uv_b = bm_b.loops.layers.uv.active or bm_b.loops.layers.uv.new('UVMap')
        n_maj, n_min, r_maj, r_min, tilt, ctr_cl = 24, 8, 0.0175, 0.0028, Matrix.Rotation(math.radians(14.0), 3, 'X'), Vector((sp_x, cl_y0, cl_z0))
        def _brooch_uv(v_co: Vector) -> tuple[float, float]:
            rel = v_co - ctr_cl
            return (0.0042 + max(min((rel.x + 0.028) / 0.056, 1.0), 0.0) * 0.0026, 0.0042 + max(min((rel.z + 0.028) / 0.056, 1.0), 0.0) * 0.0026)

        ring_grid = [[bm_b.verts.new(ctr_cl + tilt @ Vector(((r_maj + r_min * math.cos(2.0 * math.pi * j / n_min)) * math.cos(2.0 * math.pi * i / n_maj), r_min * math.sin(2.0 * math.pi * j / n_min), (r_maj + r_min * math.cos(2.0 * math.pi * j / n_min)) * math.sin(2.0 * math.pi * i / n_maj)))) for j in range(n_min)] for i in range(n_maj)]
        for i_m in range(n_maj):
            ni = (i_m + 1) % n_maj
            for j_m in range(n_min):
                nj = (j_m + 1) % n_min
                f_r = bm_b.faces.new((ring_grid[i_m][j_m], ring_grid[ni][j_m], ring_grid[ni][nj], ring_grid[i_m][nj])); f_r.smooth, f_r.material_index = True, 0
                for lp_r in f_r.loops: lp_r[uv_b].uv = _brooch_uv(lp_r.vert.co)
        pin_dir, pin_perp, pin_nrm = Vector((0.88, 0.0, 0.47)).normalized(), Vector((-0.47, 0.0, 0.88)).normalized(), Vector((0.0, -1.0, 0.0))
        pin_rings = [[bm_b.verts.new(ctr_cl + tilt @ (pin_dir * t_p + (pin_perp * math.cos(2.0 * math.pi * k / 6.0) + pin_nrm * math.sin(2.0 * math.pi * k / 6.0)) * 0.0022 + Vector((0.0, -0.0018, 0.0)))) for k in range(6)] for t_p in (-0.023, 0.023)]
        for k_p in range(6):
            nk = (k_p + 1) % 6
            fp_b = bm_b.faces.new((pin_rings[0][k_p], pin_rings[1][k_p], pin_rings[1][nk], pin_rings[0][nk])); fp_b.smooth, fp_b.material_index = True, 0
            for lp_p in fp_b.loops: lp_p[uv_b].uv = _brooch_uv(lp_p.vert.co)
        for end_i in (0, 1):
            fe_b = bm_b.faces.new(tuple(pin_rings[end_i] if end_i == 1 else reversed(pin_rings[end_i]))); fe_b.smooth, fe_b.material_index = True, 0
            for lp_e in fe_b.loops: lp_e[uv_b].uv = _brooch_uv(lp_e.vert.co)
        bm_b.normal_update(); bm_b.to_mesh(ren_o.data); bm_b.free(); ren_o.data.update()
        vg_sp5_b = ren_o.vertex_groups.get('spine_05') or ren_o.vertex_groups.new(name='spine_05')
        for vi_b in range(clasp_start, len(ren_o.data.vertices)): vg_sp5_b.add([vi_b], 1.0, 'REPLACE')
        ren_o.shape_key_add(name='Basis', from_mix=False)
        brooch_b0 = [ren_o.data.vertices[i].co.copy() for i in range(clasp_start, len(ren_o.data.vertices))]
        for kname, pts_old in saved_kbs_c.items():
            if kname == 'Basis': continue
            kb_new = ren_o.shape_key_add(name=kname, from_mix=False)
            for i_k in range(clasp_start): kb_new.data[i_k].co = pts_old[i_k].copy()
            kb2_k = host_g02.data.shape_keys.key_blocks.get(kname)
            dy_k, dz_k = 0.0, 0.0
            if col_vs:
                y_col_k, z_col_k = min(float(pts_old[i].y) for i in col_vs), sum(float(pts_old[i].z) for i in col_vs) / float(len(col_vs))
                dz_k = (z_col_k - sum(float(saved_kbs_c['Basis'][i].z) for i in col_vs) / float(len(col_vs))) - (0.012 if 'F100' in kname else (0.006 if 'F050' in kname else 0.0))
                y_tgt_k = y_col_k - 0.0085
                if kb2_k is not None:
                    h2k = BVHTree.FromPolygons([pt.co[:] for pt in kb2_k.data], g2_tris, all_triangles=True).ray_cast(Vector((sp_x, -0.60, cl_z0 + dz_k)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                    if h2k is not None: y_tgt_k = min(y_tgt_k, float(h2k.y) - 0.0085)
                dy_k = y_tgt_k - cl_y0
            for j_b, vi_b in enumerate(range(clasp_start, len(ren_o.data.vertices))):
                kb_new.data[vi_b].co = Vector((brooch_b0[j_b].x, brooch_b0[j_b].y + dy_k, brooch_b0[j_b].z + dz_k))
        ren_o.data.update()
    return clasp_start
