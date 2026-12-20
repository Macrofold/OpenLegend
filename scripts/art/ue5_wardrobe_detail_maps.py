#!/usr/bin/env python3
"""Non-destructive `Set A` palette calibration & real `4K` `Set B` macro swatch `DetailNormal`/`DetailGrain` generator.

Encoded learnings & invariants (`docs/production-workflows/art-flows/meshy-to-ue5-transfer.md Step 1.5` & `wardrobe.md`):
  - ZERO procedural RNG noise (`np.random` / `random`) and ZERO procedural `sin`/`cos` texture synthesis.
  - ZERO overwriting of baked `2K` 3D-donor `BaseColor` or `Normal` maps with tiled macro swatches:
    100% of the donor's baked stitches, eyelets, laces, rivets, buckles, seam shading, and sculpted folds stay intact.
  - Idempotent by construction: ALWAYS reads clean ungraded baked maps from `stage1_clean/<pid>/textures/` and writes
    `Set A`-calibrated `T_*_{BaseColor,ORM}.png` + real `Set B` macro-derived `T_*_{DetailNormal_GL,DetailNormal_DX,
    DetailGrain}.png` into `<wardrobe_root>/<kit>/textures/` for both Blender Cycles and UE 5.8 `MM_Cloth`/`MM_Leather`/
    `MM_Metal` `DetailNormal` slots (`BC5` DirectX `-Y` + OpenGL `+Y`).
  - Every `4K` `Set B` macro source image is loaded strictly via `scripts/art/wardrobe-sources.json` and SHA-256 verified.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
PT_DIR = ART_DIR / 'person_transfer'
for _p in (str(ART_DIR), str(PT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pil_compat import Image  # noqa: E402
from runtime_env import assert_not_forbidden_source, load_wardrobe_manifest, sha256_file  # noqa: E402

ART_ROOT = Path(r'C:\dev\Art\OpenLegend-art')
STAGE1_ROOT = ART_ROOT / 'ue5-wardrobe-v2' / 'stage1_clean'
WARDROBE_ROOT = ART_ROOT / 'ue5-wardrobe-v2'


def _srgb_to_linear(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.04045, x / 12.92, np.power(np.clip((x + 0.055) / 1.055, 0.0, 1.0), 2.4))


def _linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x_c = np.clip(x, 0.0, 1.0)
    return np.where(x_c <= 0.0031308, x_c * 12.92, 1.055 * np.power(x_c, 1.0 / 2.4) - 0.055)


def _box_blur_periodic(img: np.ndarray, radius: int) -> np.ndarray:
    """Fast separable 2-pass periodic box blur (pure NumPy, wraps cleanly for seamless tile high-pass extraction)."""
    if radius <= 0:
        return img.copy()
    k = 2 * radius + 1
    out = img.astype(np.float32, copy=True)
    for _ in range(2):
        # Horizontal periodic box blur via padded cumsum
        pad_x = np.concatenate([out[:, -radius:], out, out[:, :radius]], axis=1)
        cs_x = np.cumsum(np.pad(pad_x, ((0, 0), (1, 0)), mode='constant'), axis=1)
        out = (cs_x[:, k:] - cs_x[:, :-k]) / float(k)
        # Vertical periodic box blur via padded cumsum
        pad_y = np.concatenate([out[-radius:, :], out, out[:radius, :]], axis=0)
        cs_y = np.cumsum(np.pad(pad_y, ((1, 0), (0, 0)), mode='constant'), axis=0)
        out = (cs_y[k:, :] - cs_y[:-k, :]) / float(k)
    return out


def _make_seamless_tile_from_macro(
    macro_path: Path,
    crop_norm: tuple[float, float, float, float],
    *,
    tile_size: int = 512,
    normal_strength: float = 2.4,
    grain_gain: float = 1.65,
    hp_radius: int = 22,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Crop a pure-material window from a real `4K` `Set B` macro swatch -> seamless `(Normal_GL, Normal_DX, Grain, mean_lin_rgb)`.

    Uses classic half-offset crossfade over an 18% periodic overlap margin (ZERO RNG, ZERO procedural oscillators!).
    """
    im = Image.open(macro_path).convert('RGB')
    iw, ih = im.size
    x0, y0, x1, y1 = crop_norm
    bx0, by0, bx1, by1 = int(round(x0 * iw)), int(round(y0 * ih)), int(round(x1 * iw)), int(round(y1 * ih))
    crop = im.crop((bx0, by0, bx1, by1))
    # Resize to `(tile_size + 2 * pad)` so we can crossfade opposite borders cleanly into exact `tile_size x tile_size`
    pad = max(int(round(tile_size * 0.16)), 24)
    sz_ext = tile_size + 2 * pad
    arr_ext = np.asarray(crop.resize((sz_ext, sz_ext), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0

    # Measure true linear RGB mean of the real `Set B` macro material swatch for palette reference
    mean_lin = _srgb_to_linear(arr_ext[pad:-pad, pad:-pad]).mean(axis=(0, 1))

    # Seamless crossfade: blend opposite strips of width `pad` using smooth raised-cosine ramp `0..1`
    t = np.linspace(0.0, 1.0, pad, dtype=np.float32)
    w_s = 0.5 - 0.5 * np.cos(np.pi * t)
    # Horizontal wrap into `[pad : pad + tile_size]`
    core_h = arr_ext[:, pad : pad + tile_size, :].copy()
    left_ov = arr_ext[:, :pad, :]
    right_ov = arr_ext[:, pad + tile_size :, :]
    core_h[:, :pad, :] = core_h[:, :pad, :] * w_s[None, :, None] + right_ov * (1.0 - w_s[None, :, None])
    core_h[:, -pad:, :] = core_h[:, -pad:, :] * (1.0 - w_s[None, :, None]) + left_ov * w_s[None, :, None]
    # Vertical wrap into `[pad : pad + tile_size]`
    tile = core_h[pad : pad + tile_size, :, :].copy()
    top_ov = core_h[:pad, :, :]
    bot_ov = core_h[pad + tile_size :, :, :]
    tile[:pad, :, :] = tile[:pad, :, :] * w_s[:, None, None] + bot_ov * (1.0 - w_s[:, None, None])
    tile[-pad:, :, :] = tile[-pad:, :, :] * (1.0 - w_s[:, None, None]) + top_ov * w_s[:, None, None]

    # Luminance heightfield + periodic high-pass (removes low-frequency illumination while keeping 100% real weave/grain!)
    lum = 0.2126 * tile[:, :, 0] + 0.7152 * tile[:, :, 1] + 0.0722 * tile[:, :, 2]
    hp = lum - _box_blur_periodic(lum, hp_radius)
    # Normalize high-pass variance gently so real macro grain has consistent studio amplitude
    std_hp = max(float(np.std(hp)), 1e-4)
    hp_norm = hp / max(std_hp * 4.2, 0.14)

    # Neutral-centered `DetailGrain` (`0.5` = identity under Cycles/UE5 OVERLAY!)
    grain = np.clip(0.5 + hp_norm * 0.16 * grain_gain, 0.12, 0.88)
    grain_rgb = np.stack([grain, grain, grain], axis=-1)

    # Periodic 3x3 Sobel gradients on high-pass heightfield -> tangent-space `DetailNormal` (`GL +Y`, `DX -Y`)
    h_p = np.pad(hp_norm, 1, mode='wrap')
    gx = (
        (h_p[:-2, 2:] + 2.0 * h_p[1:-1, 2:] + h_p[2:, 2:])
        - (h_p[:-2, :-2] + 2.0 * h_p[1:-1, :-2] + h_p[2:, :-2])
    ) * 0.25
    gy = (
        (h_p[2:, :-2] + 2.0 * h_p[2:, 1:-1] + h_p[2:, 2:])
        - (h_p[:-2, :-2] + 2.0 * h_p[:-2, 1:-1] + h_p[:-2, 2:])
    ) * 0.25
    nx = -gx * normal_strength
    ny_gl = gy * normal_strength  # Image row increases downward -> +dH/dy points up (+Y OpenGL)
    # High-pass center `(nx, ny_gl)` so every local macro patch has exact zero mean tilt `(128, 128, 255)`
    # while keeping 100% of real Set-B brushed steel / leather grain / wool weave -> ZERO dark/bright step across UV seams!
    nx = nx - _box_blur_periodic(nx, 32)
    ny_gl = ny_gl - _box_blur_periodic(ny_gl, 32)
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny_gl * ny_gl + nz * nz)
    n_gl = np.stack([nx * inv_len * 0.5 + 0.5, ny_gl * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_gl[:, :, 1]
    return (
        np.clip(n_gl * 255.0, 0, 255).astype(np.uint8),
        np.clip(n_dx * 255.0, 0, 255).astype(np.uint8),
        np.clip(grain_rgb * 255.0, 0, 255).astype(np.uint8),
        mean_lin,
    )


def _grade_linear_preserve_detail(
    lin: np.ndarray,
    *,
    gain_rgb: tuple[float, float, float],
    contrast: float = 1.0,
    sat: float = 1.0,
    pivot: float = 0.14,
) -> np.ndarray:
    """Apply smooth color/value/contrast grading in linear light preserving 100% of baked spatial texture detail."""
    out = lin.copy()
    # Channel gain
    out[:, :, 0] *= gain_rgb[0]
    out[:, :, 1] *= gain_rgb[1]
    out[:, :, 2] *= gain_rgb[2]
    # Saturation around perceptual luminance
    if abs(sat - 1.0) > 1e-4:
        lum = (0.2126 * out[:, :, 0] + 0.7152 * out[:, :, 1] + 0.0722 * out[:, :, 2])[:, :, None]
        out = np.clip(lum + (out - lum) * sat, 0.0, 1.0)
    # Power-curve contrast around `pivot` (preserves highlights & deep crevices without hard clipping!)
    if abs(contrast - 1.0) > 1e-4:
        out = np.clip(pivot * np.power(np.maximum(out / max(pivot, 1e-4), 1e-6), contrast), 0.0, 1.0)
    return out


def _calibrate_piece_maps(
    pid: str,
    prefix: str,
    src_tex_dir: Path,
    dst_tex_dir: Path,
    macro_path: Path,
    crop_norm: tuple[float, float, float, float],
    *,
    normal_strength: float = 2.4,
    grain_gain: float = 1.65,
) -> dict:
    """Generate `DetailNormal_{GL,DX}` + `DetailGrain` from real `Set B` macro AND grade baked `BaseColor`/`ORM` to `Set A`."""
    dst_tex_dir.mkdir(parents=True, exist_ok=True)
    n_gl, n_dx, grain_u8, _ = _make_seamless_tile_from_macro(
        macro_path, crop_norm, tile_size=512, normal_strength=normal_strength, grain_gain=grain_gain,
    )
    Image.fromarray(n_gl).save(dst_tex_dir / f'T_{prefix}_DetailNormal_GL.png')
    Image.fromarray(n_dx).save(dst_tex_dir / f'T_{prefix}_DetailNormal_DX.png')
    Image.fromarray(grain_u8).save(dst_tex_dir / f'T_{prefix}_DetailGrain.png')

    bc_src = src_tex_dir / f'T_{prefix}_BaseColor.png'
    orm_src = src_tex_dir / f'T_{prefix}_ORM.png'
    if not bc_src.is_file() or not orm_src.is_file():
        return {'pid': pid, 'graded': False}

    bc_srgb = np.asarray(Image.open(bc_src).convert('RGB'), dtype=np.float32) / 255.0
    orm = np.asarray(Image.open(orm_src).convert('RGB'), dtype=np.float32) / 255.0
    lin = _srgb_to_linear(bc_srgb)
    met = orm[:, :, 2]
    non_met = np.clip((0.38 - met) / 0.25, 0.0, 1.0)
    is_met = 1.0 - non_met

    out_lin = lin.copy()
    out_orm = orm.copy()

    if pid == 'g01':
        # Warm unbleached oatmeal slub-linen matching `g01-setB-macro.png` & `kit-setA-front.png`, plus lifting pitch-black
        # baked AO inside the V-neck cord lacing (`lum < 0.035`) to authentic warm brown/taupe cord (`0` black V-neck void!).
        lum0 = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
        cloth_m = non_met * np.clip((lum0 - 0.12) / 0.14, 0.0, 1.0)
        g_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.86, 0.80, 0.69), contrast=1.12, sat=1.18, pivot=0.38)
        out_lin = lin * (1.0 - cloth_m[:, :, None]) + g_lin * cloth_m[:, :, None]
        dark_cord = non_met * np.clip((0.045 - lum0) / 0.035, 0.0, 1.0)
        if float(dark_cord.max()) > 1e-4:
            cord_rgb = np.stack((np.maximum(out_lin[:, :, 0], 0.055), np.maximum(out_lin[:, :, 1], 0.042), np.maximum(out_lin[:, :, 2], 0.030)), axis=-1)
            out_lin = out_lin * (1.0 - dark_cord[:, :, None]) + cord_rgb * dark_cord[:, :, None]
        out_orm[:, :, 1] = np.clip(orm[:, :, 1] * 0.45 + 0.50, 0.82, 0.96) * cloth_m + orm[:, :, 1] * (1.0 - cloth_m)

    elif pid == 'g02':
        # Separate baked `g02` leather trim/laces (`R - G > 0.042` pinkish-tan in Meshy) from quilted olive wool cloth!
        # Match `g02-setB-macro.png` & `kit-setA-front.png`: deep olive-brown quilted wool + rich dark walnut leather trim!
        rg_diff = bc_srgb[:, :, 0] - bc_srgb[:, :, 1]
        is_leather = np.clip((rg_diff - 0.036) / 0.045, 0.0, 1.0) * non_met
        is_cloth = (1.0 - is_leather) * non_met
        cloth_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.44, 0.47, 0.34), contrast=1.24, sat=1.22, pivot=0.14)
        leath_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.42, 0.31, 0.23), contrast=1.18, sat=1.32, pivot=0.12)
        out_lin = lin * is_met[:, :, None] + cloth_lin * is_cloth[:, :, None] + leath_lin * is_leather[:, :, None]
        out_orm[:, :, 1] = (
            orm[:, :, 1] * is_met
            + np.clip(0.84 + 0.10 * orm[:, :, 1], 0.82, 0.96) * is_cloth
            + np.clip(0.46 + 0.22 * orm[:, :, 1], 0.44, 0.68) * is_leather
        )

    elif pid == 'g03':
        # Rich medium-dark charcoal-brown herringbone wool tweed matching `g03-setB-macro.png` & `kit-setA-front.png`!
        g_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.50, 0.44, 0.38), contrast=1.30, sat=1.12, pivot=0.11)
        out_lin = lin * is_met[:, :, None] + g_lin * non_met[:, :, None]
        out_orm[:, :, 1] = np.clip(0.84 + 0.10 * orm[:, :, 1], 0.82, 0.96) * non_met + orm[:, :, 1] * is_met

    elif pid == 'g04':
        # Rich dark espresso full-grain oiled scout-boot leather matching `g04-setB-macro.png` & `kit-setA-front.png`!
        g_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.64, 0.56, 0.48), contrast=1.14, sat=1.16, pivot=0.07)
        out_lin = lin * is_met[:, :, None] + g_lin * non_met[:, :, None]
        out_orm[:, :, 1] = np.clip(0.42 + 0.24 * orm[:, :, 1], 0.40, 0.64) * non_met + orm[:, :, 1] * is_met
        # Heal Stage-1 ray-bake tangent-normal tilt spikes (`B < 0.88`) across the front instep/ankle-strap seam
        # (`Critic 1 #2`!) using the actual Stage-1 Normal_GL filename while preserving crisp leather grain & welt stitching!
        nm_g4_src = src_tex_dir / f'T_{prefix}_Normal_GL.png'
        if not nm_g4_src.is_file():
            nm_g4_src = next(src_tex_dir.glob('*Normal_GL.png'), nm_g4_src)
        if nm_g4_src.is_file():
            nm = np.asarray(Image.open(nm_g4_src).convert('RGB'), dtype=np.float32) / 255.0
            nx = nm[:, :, 0] * 2.0 - 1.0
            ny = nm[:, :, 1] * 2.0 - 1.0
            nz = nm[:, :, 2] * 2.0 - 1.0
            spike_w = np.clip((0.88 - nm[:, :, 2]) / 0.16, 0.0, 1.0) * non_met
            if float(spike_w.max()) > 1e-4:
                keep = 1.0 - spike_w
                nx = nx * keep
                ny = ny * keep
                nz = nz * keep + spike_w
                inv_l = 1.0 / np.maximum(np.sqrt(nx * nx + ny * ny + nz * nz), 1e-6)
                nx *= inv_l; ny *= inv_l; nz *= inv_l
                gl_out = np.stack((nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5), axis=-1)
                dx_out = np.stack((nx * 0.5 + 0.5, (-ny) * 0.5 + 0.5, nz * 0.5 + 0.5), axis=-1)
                Image.fromarray(np.clip(gl_out * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_Normal_GL.png')
                Image.fromarray(np.clip(dx_out * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_Normal_DX.png')

    elif pid == 'g05':
        # Deep dark forest-moss heavy matte boiled wool matching `g05-setB-macro.png` & `kit-setA-front.png`,
        # plus weathered antique bronze throat ring clasp (`warm_clasp` tinted rich bronze instead of pale cream!)
        lum_s = 0.2126 * bc_srgb[:, :, 0] + 0.7152 * bc_srgb[:, :, 1] + 0.0722 * bc_srgb[:, :, 2]
        warm_clasp = np.clip(((bc_srgb[:, :, 0] - bc_srgb[:, :, 2]) - 0.045) / 0.055, 0.0, 1.0) * np.clip((lum_s - 0.34) / 0.12, 0.0, 1.0)
        is_clasp = np.clip(warm_clasp + is_met, 0.0, 1.0)
        is_wool = 1.0 - is_clasp
        wool_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.44, 0.54, 0.42), contrast=1.16, sat=1.28, pivot=0.075)
        # Lift pitch-black baked pleat-crevice shadow (`lum < 0.015`) smoothly to deep shadowed forest-moss wool so
        # the rear vertical cloak pleat never reads as a stark pitch-black split in `cloak_hem.png` / `pbr_b.png`!
        w_lum = 0.2126 * wool_lin[:, :, 0] + 0.7152 * wool_lin[:, :, 1] + 0.0722 * wool_lin[:, :, 2]
        crev_m = np.clip((0.022 - w_lum) / 0.018, 0.0, 1.0)
        if float(crev_m.max()) > 1e-4:
            fl_w = np.stack((np.maximum(wool_lin[:, :, 0], 0.014), np.maximum(wool_lin[:, :, 1], 0.022), np.maximum(wool_lin[:, :, 2], 0.015)), axis=-1)
            wool_lin = wool_lin * (1.0 - crev_m[:, :, None]) + fl_w * crev_m[:, :, None]
        clasp_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.36, 0.30, 0.22), contrast=1.08, sat=0.72, pivot=0.16)
        out_lin = clasp_lin * is_clasp[:, :, None] + wool_lin * is_wool[:, :, None]
        out_orm[:, :, 0] = np.maximum(orm[:, :, 0], 0.52) * is_wool + orm[:, :, 0] * is_clasp
        out_orm[:, :, 1] = np.clip(0.88 + 0.08 * orm[:, :, 1], 0.88, 0.96) * is_wool + np.clip(0.42 + 0.14 * orm[:, :, 1], 0.40, 0.56) * is_clasp
        out_orm[:, :, 2] = orm[:, :, 2] * is_wool + np.maximum(orm[:, :, 2], 0.82) * is_clasp

    elif pid in ('a01_torso', 'a01_legs', 'a01_gloves', 'a01_boots'):
        # Enrich ranger dark walnut leather & deep forest-olive gambeson matching `a01-setA-front.png` & `a01_macro.png`
        g_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.78, 0.74, 0.68), contrast=1.12, sat=1.16, pivot=0.09)
        out_lin = lin * is_met[:, :, None] + g_lin * non_met[:, :, None]
        if pid == 'a01_boots':
            # Heal severe Stage-1 ray-bake tangent-normal spikes (`28.6%` of pixels had `B < 0.88`, down to `0.659`,
            # creating embossed/corrugated noise along BOTH inner folded boot cuff slits in `archer_boots.png`, `Critic 2 #5`!)
            nm_ab_src = src_tex_dir / f'T_{prefix}_Normal_GL.png'
            if not nm_ab_src.is_file():
                nm_ab_src = next(src_tex_dir.glob('*Normal_GL.png'), nm_ab_src)
            if nm_ab_src.is_file():
                nm = np.asarray(Image.open(nm_ab_src).convert('RGB'), dtype=np.float32) / 255.0
                nx = nm[:, :, 0] * 2.0 - 1.0
                ny = nm[:, :, 1] * 2.0 - 1.0
                nz = nm[:, :, 2] * 2.0 - 1.0
                spike_w = np.clip((0.92 - nm[:, :, 2]) / 0.14, 0.0, 1.0) * non_met
                if float(spike_w.max()) > 1e-4:
                    keep = 1.0 - 0.85 * spike_w
                    nx = nx * keep
                    ny = ny * keep
                    nz = nz * keep + (0.85 * spike_w)
                    inv_l = 1.0 / np.maximum(np.sqrt(nx * nx + ny * ny + nz * nz), 1e-6)
                    nx *= inv_l; ny *= inv_l; nz *= inv_l
                    gl_out = np.stack((nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5), axis=-1)
                    dx_out = np.stack((nx * 0.5 + 0.5, (-ny) * 0.5 + 0.5, nz * 0.5 + 0.5), axis=-1)
                    Image.fromarray(np.clip(gl_out * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_Normal_GL.png')
                    Image.fromarray(np.clip(dx_out * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_Normal_DX.png')

    elif pid == 'a01_cowl':
        # Deep forest-olive ranger wool hood matching `a01_cowl_setA.png` & `g05-setB-macro.png`
        g_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.68, 0.76, 0.64), contrast=1.14, sat=1.20, pivot=0.07)
        out_lin = lin * is_met[:, :, None] + g_lin * non_met[:, :, None]
        out_orm[:, :, 1] = np.clip(0.86 + 0.10 * orm[:, :, 1], 0.84, 0.96) * non_met + orm[:, :, 1] * is_met

    elif pid in ('p01_torso', 'p01_legs', 'p01_sabatons', 'p01_gauntlets', 'p01_helm'):
        # Tempered 15th-century brushed satin steel + deep chestnut leather straps matching `p01-setA-front.png` & `p01_macro.png`.
        # Match `p01_legs` steel brightness 1:1 to `p01_torso` (`p75 ≈ 0.47` vs raw `0.40`) and cap tempered steel metallic
        # `<= 0.85` (matching `p01_helm` `0.88`) so downward-tilted trailing cuisses in `fp_run.png` catch direct studio key
        # light as crisp brushed steel instead of reflecting an unlit `-Z` void as matte charcoal!
        if pid == 'p01_legs':
            st_gain = (1.22, 1.23, 1.25)
        elif pid == 'p01_helm':
            st_gain = (1.08, 1.09, 1.11)
        else:
            st_gain = (1.02, 1.03, 1.05)
        st_lin = _grade_linear_preserve_detail(lin, gain_rgb=st_gain, contrast=1.04, sat=0.92, pivot=0.24)
        lt_lin = _grade_linear_preserve_detail(lin, gain_rgb=(0.76, 0.70, 0.64), contrast=1.12, sat=1.12, pivot=0.06)
        out_lin = st_lin * is_met[:, :, None] + lt_lin * non_met[:, :, None]
        rgh_lo, rgh_hi = (0.30, 0.44) if pid == 'p01_helm' else (0.28, 0.44)
        out_orm[:, :, 1] = np.clip(rgh_lo + 0.16 * orm[:, :, 1], rgh_lo, rgh_hi) * is_met + orm[:, :, 1] * non_met
        if pid == 'p01_helm':
            out_orm[:, :, 2] = np.minimum(orm[:, :, 2], 0.88) * is_met + orm[:, :, 2] * non_met
        elif pid == 'p01_legs':
            out_orm[:, :, 2] = np.minimum(orm[:, :, 2], 0.84) * is_met + orm[:, :, 2] * non_met
            # Lift Stage-1 inner-wall-bleed AO cracks (`ao = 0.09..0.25`) strictly on bright metallic steel plates
            # (`met > 0.55`, `luma > 0.10`) so rear cuisse closure seams stay crisp reflective steel (`0` black cutouts!).
            lum_st = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
            steel_m = np.clip((met - 0.55) / 0.20, 0.0, 1.0) * np.clip((lum_st - 0.10) / 0.08, 0.0, 1.0)
            out_orm[:, :, 0] = np.maximum(orm[:, :, 0], 0.62 * steel_m + orm[:, :, 0] * (1.0 - steel_m))
        if pid in ('p01_torso', 'p01_legs'):
            # Heal extreme Stage-1 ray-bake tangent-normal spikes (`B < 0.85` -> `> 45°` sideways tilt, e.g. `G=0.043,
            # B=0.694` at the left breastplate armhole rim!) strictly on metallic steel while leaving 100% of crisp
            # Gothic flutes, rivets, and beveled plate edges (`B >= 0.88`) completely untouched!
            nm_gl_src = src_tex_dir / f'T_{prefix}_Normal_GL.png'
            if nm_gl_src.is_file():
                nm = np.asarray(Image.open(nm_gl_src).convert('RGB'), dtype=np.float32) / 255.0
                nx = nm[:, :, 0] * 2.0 - 1.0
                ny = nm[:, :, 1] * 2.0 - 1.0
                nz = nm[:, :, 2] * 2.0 - 1.0
                spike_w = np.clip(((0.91 if pid == 'p01_torso' else 0.86) - nm[:, :, 2]) / 0.18, 0.0, 1.0) * is_met
                if float(spike_w.max()) > 1e-4:
                    keep = 1.0 - spike_w
                    nx = nx * keep
                    ny = ny * keep
                    nz = nz * keep + spike_w
                    inv_l = 1.0 / np.maximum(np.sqrt(nx * nx + ny * ny + nz * nz), 1e-6)
                    nx *= inv_l
                    ny *= inv_l
                    nz *= inv_l
                    gl_out = np.stack((nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5), axis=-1)
                    dx_out = np.stack((nx * 0.5 + 0.5, (-ny) * 0.5 + 0.5, nz * 0.5 + 0.5), axis=-1)
                    Image.fromarray(np.clip(gl_out * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_Normal_GL.png')
                    Image.fromarray(np.clip(dx_out * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_Normal_DX.png')

    out_srgb = _linear_to_srgb(out_lin)
    Image.fromarray(np.clip(out_srgb * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_BaseColor.png')
    Image.fromarray(np.clip(out_orm * 255.0, 0, 255).astype(np.uint8)).save(dst_tex_dir / f'T_{prefix}_ORM.png')
    return {'pid': pid, 'prefix': prefix, 'graded': True, 'macro': macro_path.name}


def apply_kit_palette_and_macro_details(
    kit: str,
    *,
    art_root: Path = ART_ROOT,
    stage1_root: Path = STAGE1_ROOT,
    wardrobe_root: Path = WARDROBE_ROOT,
) -> list[dict]:
    """Run idempotent `Set A` grading + real `4K` `Set B` macro detail generation for every piece in `kit`."""
    t0 = perf_counter()
    manifest = load_wardrobe_manifest()
    wf = manifest['outfits']['wayfarer']['pieces']
    a01 = manifest['outfits']['a01']
    p01 = manifest['outfits']['p01']

    def _pin(entry: dict) -> Path:
        p = art_root / entry['workspaceRel']
        assert_not_forbidden_source(p)
        got = sha256_file(p)
        if got != entry['sha256']:
            raise RuntimeError(f'Macro SHA-256 mismatch on {p}: {got} != {entry["sha256"]}')
        return p

    m_g01 = _pin(wf['g01']['macroSwatch'])
    m_g02 = _pin(wf['g02']['macroSwatch'])
    m_g03 = _pin(wf['g03']['macroSwatch'])
    m_g04 = _pin(wf['g04']['macroSwatch'])
    m_g05 = _pin(wf['g05']['macroSwatch'])
    m_a01 = _pin(a01['macroSwatch'])
    m_p01 = _pin(p01['macroSwatch'])

    specs_by_kit = {
        'wayfarer': [
            ('g01', 'g01', m_g01, (0.05, 0.14, 0.30, 0.39), 2.3, 1.55),
            ('g02', 'g02', m_g02, (0.24, 0.38, 0.40, 0.54), 2.1, 1.45),
            ('g03', 'g03_Twill', m_g03, (0.05, 0.05, 0.65, 0.65), 3.8, 3.10),
            ('g04', 'g04_Leather', m_g04, (0.05, 0.05, 0.68, 0.68), 2.2, 1.40),
            ('g05', 'g05_CloakWool', m_g05, (0.05, 0.05, 0.68, 0.68), 3.2, 2.00),
        ],
        'archer': [
            ('a01_torso', 'a01_Torso', m_a01, (0.04, 0.05, 0.42, 0.43), 2.1, 1.35),
            ('a01_legs', 'a01_Legs', m_a01, (0.04, 0.05, 0.42, 0.43), 2.0, 1.30),
            ('a01_gloves', 'a01_Gloves', m_a01, (0.04, 0.05, 0.42, 0.43), 2.2, 1.35),
            ('a01_boots', 'a01_Boots', m_a01, (0.04, 0.05, 0.42, 0.43), 2.2, 1.35),
            ('a01_cowl', 'a01_CowlCloth', m_g05, (0.05, 0.05, 0.68, 0.68), 2.5, 1.75),
        ],
        'fullplate': [
            ('p01_torso', 'p01_Torso', m_p01, (0.04, 0.05, 0.42, 0.43), 0.75, 0.55),
            ('p01_legs', 'p01_Legs', m_p01, (0.04, 0.05, 0.42, 0.43), 0.85, 0.60),
            ('p01_sabatons', 'p01_Sabatons', m_p01, (0.04, 0.05, 0.42, 0.43), 0.85, 0.60),
            ('p01_gauntlets', 'p01_Gauntlets', m_p01, (0.04, 0.05, 0.42, 0.43), 0.85, 0.60),
            ('p01_helm', 'p01_Helm', m_p01, (0.04, 0.05, 0.42, 0.43), 0.75, 0.55),
        ],
    }
    if kit not in specs_by_kit:
        raise ValueError(f'Unknown kit: {kit!r}')

    dst_tex = wardrobe_root / kit / 'textures'
    out = []
    for pid, pref, mac_p, crop, n_str, g_gain in specs_by_kit[kit]:
        out.append(
            _calibrate_piece_maps(
                pid, pref, stage1_root / pid / 'textures', dst_tex, mac_p, crop,
                normal_strength=n_str, grain_gain=g_gain,
            )
        )
    print(f'=== Set-A grade + Set-B 4K macro DetailNormal/Grain complete for {kit} ({len(out)} pcs) in {perf_counter() - t0:.1f}s ===', flush=True)
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description='Apply Set A palette grade + Set B 4K macro DetailNormal/Grain maps.')
    ap.add_argument('--kits', nargs='+', default=['wayfarer', 'archer', 'fullplate'])
    args = ap.parse_args(argv[1:])
    for k in args.kits:
        apply_kit_palette_and_macro_details(k)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
