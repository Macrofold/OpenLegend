#!/usr/bin/env python3
"""Cycles AO + real Set-B macro-swatch 2K PBR texture baker for UE 5.8 wardrobe helpers.

Invariants:
  - Strictly requires an approved high-resolution `macro_path` swatch image on disk (zero procedural
    `np.sin` / `np.cos` / `rng.normal` weave, leather, or metal synthesis).
  - Generates 2048² (or caller `res`) `BaseColor` (sRGB), `MikkTSpace` tangent `Normal_GL` + `Normal_DX`,
    packed `ORM` (`R=AO >= ao_floor`, `G=Roughness`, `B=Metallic`), and `DyeWearMask`.
  - Restores scene visibility (`hide_render`) and original object materials cleanly after Cycles AO/EMIT bakes.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_swatch_baker.py): procedural RNG swatch texture synthesizer that overwrites real 4K donor textures; use selected_to_active donor baking instead.")


from pathlib import Path

import bpy
import numpy as np

import garment_bake


def bake_pbr_set_from_swatch(
    obj,
    out_dir: Path,
    prefix: str,
    *,
    base_srgb: tuple[float, float, float],
    roughness: float,
    macro_path: Path,
    metallic: float = 0.0,
    macro_crop: tuple[float, float, float] = (0.06, 0.08, 0.38),
    macro_repeats: int = 6,
    trim_srgb: tuple[float, float, float] | None = None,
    trim_roughness: float = 0.48,
    res: int = 2048,
    ao_floor: float = 0.58,
    bake_cycles_ao: bool = True,
    normal_gain: float = 1.8,
) -> dict:
    """Bake 2K BaseColor, MikkTSpace Normal (GL+DX), ORM, and RGB DyeWearMask from an approved Set-B macro swatch."""
    macro_path = Path(macro_path)
    if not macro_path.is_file():
        raise FileNotFoundError(f'Approved macro swatch image is required and missing: {macro_path}')

    out_dir.mkdir(parents=True, exist_ok=True)
    ao_val = np.full((res, res), 0.90, dtype=np.float32)
    tmask = np.zeros((res, res, 4), dtype=np.float32)
    if bake_cycles_ao and obj is not None:
        scene = bpy.context.scene
        garment_bake.enable_cycles_gpu(scene, samples=24)
        orig_mats = list(obj.data.materials)
        orig_poly_mats = [p.material_index for p in obj.data.polygons]
        bmat = bpy.data.materials.new(f'_Bake_{prefix}')
        obj.data.materials.clear()
        obj.data.materials.append(bmat)
        nodes, links = bmat.node_tree.nodes, bmat.node_tree.links
        tn = nodes.new('ShaderNodeTexImage')
        nodes.active = tn
        ao_im = bpy.data.images.new(f'_AO_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
        ao_im.colorspace_settings.name = 'Non-Color'
        tn.image = ao_im
        scene.render.bake.use_selected_to_active = False
        scene.render.bake.margin = 16
        scene.render.bake.margin_type = 'EXTEND'
        prev_hide = {o: o.hide_render for o in bpy.data.objects}
        for o in bpy.data.objects:
            o.hide_render = (o is not obj)
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type='AO')
        px = np.empty(res * res * 4, dtype=np.float32)
        ao_im.pixels.foreach_get(px)
        arr = px.reshape(res, res, 4)
        ao_val = np.clip(ao_floor + (1.0 - ao_floor) * np.where(arr[:, :, 3] > 0.5, arr[:, :, 0], 1.0), ao_floor, 1.0)
        bpy.data.images.remove(ao_im)
        for o, hv in prev_hide.items():
            if o.name in bpy.data.objects:
                o.hide_render = hv

        if 'tailor_mask' in obj.data.color_attributes:
            an = nodes.new('ShaderNodeAttribute')
            an.attribute_name = 'tailor_mask'
            em = nodes.new('ShaderNodeEmission')
            out_n = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL'), None) or nodes.new('ShaderNodeOutputMaterial')
            links.new(an.outputs['Color'], em.inputs['Color'])
            links.new(em.outputs['Emission'], out_n.inputs['Surface'])
            mim = bpy.data.images.new(f'_TM_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
            mim.colorspace_settings.name = 'Non-Color'
            tn.image = mim
            scene.cycles.samples = 4
            bpy.ops.object.bake(type='EMIT')
            mpx = np.empty(res * res * 4, dtype=np.float32)
            mim.pixels.foreach_get(mpx)
            tmask = mpx.reshape(res, res, 4).copy()
            bpy.data.images.remove(mim)

        obj.data.materials.clear()
        for m in orig_mats:
            obj.data.materials.append(m)
        for p, mi in zip(obj.data.polygons, orig_poly_mats):
            p.material_index = mi
        bpy.data.materials.remove(bmat)

    tgt = np.array(base_srgb, dtype=np.float32)
    raw = garment_bake._tile_macro_patch(macro_path, res, macro_crop, repeats=macro_repeats)
    med = np.median(raw.reshape(-1, 3), axis=0)
    ratio = garment_bake.srgb_to_linear(tgt) / np.maximum(garment_bake.srgb_to_linear(med), 1e-4)
    col = garment_bake.linear_to_srgb(garment_bake.srgb_to_linear(raw) * ratio)
    col = np.clip(col * (0.86 + 0.14 * ao_val[:, :, None]), 0.0, 1.0)
    lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]

    trim_f = np.clip(tmask[:, :, 0], 0.0, 1.0)
    if trim_srgb is not None and float(trim_f.max()) > 0.05:
        t_arr = np.array(trim_srgb, dtype=np.float32)[None, None, :] * (0.92 + 0.16 * lum[:, :, None])
        col = col * (1.0 - trim_f[:, :, None]) + np.clip(t_arr, 0.0, 1.0) * trim_f[:, :, None]

    # High-pass real macro surface height -> crisp MikkTSpace tangent normal (GL & DX)
    blur = lum.copy()
    for _ in range(3):
        blur = (np.roll(blur, -2, axis=0) + blur + np.roll(blur, 2, axis=0)) / 3.0
        blur = (np.roll(blur, -2, axis=1) + blur + np.roll(blur, 2, axis=1)) / 3.0
    hp = lum - blur
    gx = (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1)) * normal_gain
    gy = (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0)) * normal_gain
    if float(trim_f.max()) > 0.05:
        gx += (np.roll(trim_f, -2, axis=1) - np.roll(trim_f, 2, axis=1)) * 0.55
        gy += (np.roll(trim_f, -2, axis=0) - np.roll(trim_f, 2, axis=0)) * 0.55
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    n_gl = np.stack([(nx * inv_l) * 0.5 + 0.5, (ny * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5, np.ones_like(nx)], axis=-1)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    rough_arr = np.clip(
        (np.full((res, res), float(roughness), dtype=np.float32) * (1.0 - trim_f) + float(trim_roughness) * trim_f)
        + (1.0 - ao_val) * 0.12 - hp * 0.25,
        0.14,
        0.96,
    )
    metal_arr = np.full((res, res), float(metallic), dtype=np.float32)
    p_bc, p_ngl, p_ndx, p_orm, p_mask = (out_dir / f'T_{prefix}_{s}.png' for s in ('BaseColor', 'Normal_GL', 'Normal_DX', 'ORM', 'DyeWearMask'))
    garment_bake.save_rgba_png(np.concatenate([np.clip(col, 0.0, 1.0), np.ones((res, res, 1), dtype=np.float32)], axis=-1), p_bc, 'sRGB')
    garment_bake.save_rgba_png(n_gl, p_ngl, 'Non-Color')
    garment_bake.save_rgba_png(n_dx, p_ndx, 'Non-Color')
    garment_bake.save_rgba_png(np.stack([ao_val, rough_arr, metal_arr, np.ones_like(ao_val)], axis=-1), p_orm, 'Non-Color')
    garment_bake.bake_rgb_dye_wear_mask(p_mask, res=res, ao_arr=ao_val, trim_mask=trim_f)
    return {
        'baseColor': p_bc.as_posix(),
        'normalGL': p_ngl.as_posix(),
        'normalDX': p_ndx.as_posix(),
        'orm': p_orm.as_posix(),
        'dyeWearMask': p_mask.as_posix(),
        'aoMin': round(float(ao_val.min()), 4),
    }
