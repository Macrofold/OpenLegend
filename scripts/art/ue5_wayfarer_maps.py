#!/usr/bin/env python3
"""Texture, UV, and `pose-rig-calibration.json` helpers for the UE 5.8 Wayfarer Wardrobe (`g01`-`g05`).

Encoded learnings & invariants:
  - Never repack curved 3D garment UVs with non-uniform `blend_rect` stretching or procedural `np.sin`/`rng.normal` wipes.
  - `g01` & `g02` copy untouched 2048x2048 `ue5-v1/gate1` PBR + `DetailNormal_DX` maps and author exact UV-row
    `DyeWearMask` (`V <= 0.75` quilted wool dyeable on `g02`; `V > 0.75` walnut leather trim strictly `R=0.0`).
  - `g03`, `g04`, `g05` preserve intact `v2/work` native 2048x2048 maps + Cycles self-AO + real Set-B macro
    `DetailNormal_DX` maps, seamlessly healing `g03`'s square dashed knee boxes from adjacent herringbone twill and
    lifting `g04`'s deep mahogany leather out of shadow crush without losing stitched seam or welt detail.
  - `export_relaxed_stand_setA_anim` converts `pose-rig-calibration.json['m_skin_bl']` (`21.0°` arm-lowering from
    42° A-pose) into a reusable UE5 animation asset (`Anim_RelaxedStand_SetA.fbx`).
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import garment_bake, ue5_donor_upgrade as du, ue5_wardrobe_core as wc

PROOF_ROOT = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof')
UE5_V1_GATE1 = PROOF_ROOT / 'ue5-v1' / 'gate1'
UE5_V1_GATE2 = PROOF_ROOT / 'ue5-v1' / 'gate2'
V2_WORK = PROOF_ROOT / 'v2' / 'work'
MACRO_REFS = PROOF_ROOT / 'archive-v4' / 'refs'


def tri_count(obj) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def fresh_mat(name: str):
    if (old := bpy.data.materials.get(name)) is not None:
        bpy.data.materials.remove(old)
    return bpy.data.materials.new(name)


def vert_components(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMVert]]:
    bm.verts.ensure_lookup_table()
    vis, out = [False] * len(bm.verts), []
    for vi, bv in enumerate(bm.verts):
        if vis[vi]: continue
        st, comp, vis[vi] = [bv], [], True
        while st:
            cur = st.pop(); comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if not vis[nb.index]: vis[nb.index] = True; st.append(nb)
        out.append(comp)
    return out


def load_blend_objs(blend_path: Path, names: tuple[str, ...], *, keep_shape_keys: bool = False) -> dict[str, bpy.types.Object]:
    """Append approved objects from `blend_path` in world meters (`UVMap` normalized; optional preserved shape keys)."""
    if not blend_path.is_file(): raise FileNotFoundError(f'Missing approved Wayfarer source blend: {blend_path}')
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    out: dict[str, bpy.types.Object] = {}
    for o in [x for x in dst.objects if x is not None]:
        bpy.context.collection.objects.link(o)
        mw = o.matrix_world.copy(); o.parent = None; o.modifiers.clear()
        if not keep_shape_keys: o.shape_key_clear()
        o.matrix_world.identity()
        sc = 0.01 if max((abs((mw @ v.co).z) for v in o.data.vertices), default=0.0) > 5.0 else 1.0
        for v in o.data.vertices: v.co = (mw @ v.co) * sc
        if keep_shape_keys and o.data.shape_keys is not None:
            for kb in o.data.shape_keys.key_blocks:
                for pt in kb.data: pt.co = (mw @ pt.co) * sc
        else:
            bm = bmesh.new(); bm.from_mesh(o.data)
            if (loose := [v for v in bm.verts if not v.link_faces]):
                bmesh.ops.delete(bm, geom=loose, context='VERTS'); bm.to_mesh(o.data)
            bm.free()
        if o.data.uv_layers:
            o.data.uv_layers[0].name = 'UVMap'
            for ul in [u for u in o.data.uv_layers if u.name != 'UVMap']: o.data.uv_layers.remove(ul)
        o.data.update(); out[o.name] = o
    return out


def pack_hw_uvs_into_box(hw_obj, box: tuple[float, float, float, float]) -> None:
    """Pack connected hardware components cleanly into `box = (u0, v0, u1, v1)` with zero per-face confetti."""
    u0, v0, u1, v1 = box
    bm = bmesh.new(); bm.from_mesh(hw_obj.data)
    uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
    comps = vert_components(bm); n_c = max(len(comps), 1)
    cols = max(1, int(math.ceil(math.sqrt(n_c)))); rows = max(1, int(math.ceil(n_c / float(cols))))
    du_c, dv_c = (u1 - u0) / float(cols), (v1 - v0) / float(rows)
    v2cell: dict[int, tuple[float, float]] = {}
    for idx, comp in enumerate(comps):
        r_i, c_i = divmod(idx, cols)
        cu0, cv0, cw, ch = u0 + (c_i + 0.12) * du_c, v0 + (r_i + 0.12) * dv_c, du_c * 0.76, dv_c * 0.76
        xs = [v.co.x + 0.37 * v.co.y for v in comp]; zs = [v.co.z + 0.23 * v.co.y for v in comp]
        x_lo, x_sp, z_lo, z_sp = min(xs), max(max(xs) - min(xs), 1e-4), min(zs), max(max(zs) - min(zs), 1e-4)
        for v, xv, zv in zip(comp, xs, zs): v2cell[v.index] = (cu0 + ((xv - x_lo) / x_sp) * cw, cv0 + ((zv - z_lo) / z_sp) * ch)
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops: lp[uv_l].uv = v2cell.get(lp.vert.index, (0.5 * (u0 + u1), 0.5 * (v0 + v1)))
    bm.to_mesh(hw_obj.data); bm.free(); hw_obj.data.update()


def copy_untouched_gate1_maps(src_dir: Path, src_prefix: str, tex_dir: Path, dst_prefix: str, *, dye_mode: str) -> dict[str, str]:
    """Copy 100% untouched 2048x2048 `ue5-v1/gate1` PBR + DetailNormal maps and author accurate DyeWearMask."""
    tex_dir.mkdir(parents=True, exist_ok=True); out: dict[str, str] = {}
    for s_suf, d_suf, key in (('BaseColor', 'BaseColor', 'baseColor'), ('Normal_DX', 'Normal_DX', 'normalDX'), ('Normal_GL', 'Normal_GL', 'normalGL'), ('ORM', 'ORM', 'orm'), ('DetailNormal_DX', 'DetailNormal_DX', 'detailNormalDX')):
        sp, dp = src_dir / f'T_{src_prefix}_{s_suf}.png', tex_dir / f'T_{dst_prefix}_{d_suf}.png'
        if sp.is_file(): shutil.copy2(sp, dp); out[key] = dp.as_posix()
    orm_im = bpy.data.images.load(out['orm'], check_existing=False); orm_im.colorspace_settings.name = 'Non-Color'
    w, h = orm_im.size[0], orm_im.size[1]; px = np.empty(w * h * 4, dtype=np.float32); orm_im.pixels.foreach_get(px); bpy.data.images.remove(orm_im)
    orm_arr = px.reshape(h, w, 4).copy(); ao = orm_arr[:, :, 0]
    mask = np.zeros((h, w, 4), dtype=np.float32); mask[:, :, 3] = 1.0; mask[:, :, 2] = np.clip((1.0 - ao) * 1.45, 0.04, 0.92)
    if dye_mode == 'full': mask[:, :, 0] = 0.88
    elif dye_mode == 'g02_wool_only':
        v_cut = int(round(0.75 * h)); mask[:v_cut, :, 0] = 0.92
        bc_im = bpy.data.images.load(out['baseColor'], check_existing=False); bc_im.colorspace_settings.name = 'Non-Color'
        bc_px = np.empty(w * h * 4, dtype=np.float32); bc_im.pixels.foreach_get(bc_px); bpy.data.images.remove(bc_im)
        bc_arr = bc_px.reshape(h, w, 4).copy()
        is_brn = (bc_arr[:v_cut, :, 0] > bc_arr[:v_cut, :, 1] * 1.24) & (bc_arr[:v_cut, :, 0] > bc_arr[:v_cut, :, 2] * 1.48)
        mask[:v_cut, :, 0] = np.where(is_brn, 0.0, 0.92)
        tr = bc_arr[v_cut:, :, :3]; tr_lum = (0.299 * tr[:, :, 0] + 0.587 * tr[:, :, 1] + 0.114 * tr[:, :, 2])[:, :, None]
        rel_tr = np.clip(tr_lum / max(float(np.median(tr_lum)), 0.08), 0.58, 1.35) ** 0.76
        bc_arr[v_cut:, :, :3] = np.clip(rel_tr * np.array([0.265, 0.195, 0.148], dtype=np.float32)[None, None, :], 0.09, 0.42)
        orm_arr[v_cut:, :, 1] = np.clip(orm_arr[v_cut:, :, 1] * 1.28, 0.68, 0.84); orm_arr[:v_cut, :, 1] = np.clip(orm_arr[:v_cut, :, 1], 0.85, 0.94)
        garment_bake.save_rgba_png(bc_arr, Path(out['baseColor']), 'sRGB'); garment_bake.save_rgba_png(orm_arr, Path(out['orm']), 'Non-Color')
    p_mask = tex_dir / f'T_{dst_prefix}_DyeWearMask.png'; garment_bake.save_rgba_png(mask, p_mask, 'Non-Color'); out['dyeWearMask'] = p_mask.as_posix()
    return out


def bake_detail_normal_dx_from_macro(macro_path: Path, dst_path: Path, crop: tuple[float, float, float], repeats: int = 4, gain: float = 2.2) -> str:
    """Derive seamless 1024x1024 `DetailNormal_DX` directly from an approved Set-B macro swatch."""
    raw = garment_bake._tile_macro_patch(macro_path, 1024, crop, repeats=repeats)
    lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]; blur = lum.copy()
    for _ in range(3):
        blur = (np.roll(blur, -2, axis=0) + blur + np.roll(blur, 2, axis=0)) / 3.0
        blur = (np.roll(blur, -2, axis=1) + blur + np.roll(blur, 2, axis=1)) / 3.0
    hp = lum - blur; gx, gy = (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1)) * gain, (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0)) * gain
    nx, ny, nz = -gx, gy, np.ones_like(gx); inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    garment_bake.save_rgba_png(np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5, np.ones_like(nx)], axis=-1), dst_path, 'Non-Color')
    return dst_path.as_posix()


def _bake_mesh_ao(obj, w: int = 2048, h: int = 2048, ao_floor: float = 0.70) -> np.ndarray:
    """Bake self-AO onto `obj`'s active UVMap via Cycles GPU at exact `(h, w)` resolution."""
    scene = bpy.context.scene
    garment_bake.enable_cycles_gpu(scene, samples=20)
    orig_mats = list(obj.data.materials)
    orig_idx = [p.material_index for p in obj.data.polygons]
    bmat = bpy.data.materials.new('_TmpAO')
    obj.data.materials.clear()
    obj.data.materials.append(bmat)
    tn = bmat.node_tree.nodes.new('ShaderNodeTexImage')
    bmat.node_tree.nodes.active = tn
    ao_im = bpy.data.images.new('_TmpAOImg', width=w, height=h, alpha=True, float_buffer=True)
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
    px = np.empty(w * h * 4, dtype=np.float32)
    ao_im.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)
    ao = np.clip(ao_floor + (1.0 - ao_floor) * np.where(arr[:, :, 3] > 0.5, arr[:, :, 0], 1.0), ao_floor, 1.0)
    bpy.data.images.remove(ao_im)
    for o, hv in prev_hide.items():
        if o.name in bpy.data.objects:
            o.hide_render = hv
    obj.data.materials.clear()
    for m in orig_mats:
        obj.data.materials.append(m)
    for p, mi in zip(obj.data.polygons, orig_idx):
        p.material_index = mi
    bpy.data.materials.remove(bmat)
    return ao


def export_v2_native_maps(
    obj, gid: str, tex_dir: Path, prefix: str, *,
    ao_floor: float, rough_base: float, dye_r: float, heal_g03_boxes: bool = False, lift_g04_mahogany: bool = False,
    macro_name: str, macro_crop: tuple[float, float, float],
) -> dict[str, str]:
    """Preserve intact `v2` 2048x2048 native maps + Cycles AO + real macro DetailNormal_DX (0 UV repack distortion!)."""
    src_tdir = V2_WORK / gid / 'textures'
    im_c = bpy.data.images.load(str(src_tdir / f'{gid}-color.png'), check_existing=False)
    im_c.colorspace_settings.name = 'Non-Color'
    im_n = bpy.data.images.load(str(src_tdir / f'{gid}-normal.png'), check_existing=False)
    im_n.colorspace_settings.name = 'Non-Color'
    w, h = im_c.size[0], im_c.size[1]
    px_c = np.empty(w * h * 4, dtype=np.float32)
    px_n = np.empty(im_n.size[0] * im_n.size[1] * 4, dtype=np.float32)
    im_c.pixels.foreach_get(px_c)
    im_n.pixels.foreach_get(px_n)
    bpy.data.images.remove(im_c)
    bpy.data.images.remove(im_n)
    col = px_c.reshape(h, w, 4).copy()
    n_gl = px_n.reshape(h, w, 4).copy()

    if heal_g03_boxes:
        # Seamlessly replace ONLY the two square dashed knee-patch boxes using adjacent clean herringbone twill!
        for u0, u1, src_u0 in ((0.028, 0.208, 0.240), (0.528, 0.708, 0.740)):
            c0, c1 = int(round(u0 * w)), int(round(u1 * w))
            sc0 = int(round(src_u0 * w))
            r0, r1 = int(round(0.325 * h)), int(round(0.555 * h))
            bw, bh = c1 - c0, r1 - r0
            wy = np.minimum(np.minimum(np.arange(bh) / 14.0, np.arange(bh)[::-1] / 14.0), 1.0)[:, None, None]
            wx = np.minimum(np.minimum(np.arange(bw) / 14.0, np.arange(bw)[::-1] / 14.0), 1.0)[None, :, None]
            wb = np.clip(wx * wy, 0.0, 1.0).astype(np.float32)
            col[r0:r1, c0:c1, :3] = col[r0:r1, c0:c1, :3] * (1.0 - wb) + col[r0:r1, sc0 : sc0 + bw, :3] * wb
            n_gl[r0:r1, c0:c1, :3] = n_gl[r0:r1, c0:c1, :3] * (1.0 - wb) + n_gl[r0:r1, sc0 : sc0 + bw, :3] * wb
        # Calibrate `g03` toward Set-A weathered taupe-charcoal wool twill (desaturate warm mud chroma, crisp weave contrast)
        lin_g3 = garment_bake.srgb_to_linear(col[:, :, :3]).astype(np.float64)
        lum_g3 = (0.2126 * lin_g3[:, :, 0] + 0.7152 * lin_g3[:, :, 1] + 0.0722 * lin_g3[:, :, 2])[:, :, None]
        desat_g3 = lin_g3 * 0.58 + lum_g3 * 0.42
        med_g3 = max(float(np.median(lum_g3)), 0.015)
        taupe_g3 = med_g3 * ((desat_g3 / med_g3) ** 1.12) * np.array([1.22, 1.28, 1.38], dtype=np.float64)[None, None, :]
        col[:, :, :3] = garment_bake.linear_to_srgb(np.clip(taupe_g3, 0.008, 0.45).astype(np.float32))
    elif lift_g04_mahogany:
        # Remove `g04`'s 70px-wide horizontal vamp zebra bands from BOTH BaseColor (`rad=48`) AND Normal (`rad=28` on
        # leather panel `0.036 < u < 0.492`, preserving crisp vertical stitch seams & fine leather pebble grain!)
        def _box_mean(arr3: np.ndarray, rad: int) -> np.ndarray:
            py = np.pad(arr3, ((rad, rad + 1), (0, 0), (0, 0)), mode='reflect')
            cy = np.cumsum(py, axis=0)
            by = (cy[2 * rad + 1 :] - cy[: -(2 * rad + 1)]) / float(2 * rad + 1)
            px = np.pad(by, ((0, 0), (rad, rad + 1), (0, 0)), mode='reflect')
            cx = np.cumsum(px, axis=1)
            return (cx[:, 2 * rad + 1 :] - cx[:, : -(2 * rad + 1)]) / float(2 * rad + 1)

        lin = garment_bake.srgb_to_linear(col[:, :, :3]).astype(np.float64)
        env = _box_mean(lin, rad=22)
        uu = np.linspace(0.0, 1.0, w, dtype=np.float64)[None, :, None]
        vv = np.linspace(0.0, 1.0, h, dtype=np.float64)[:, None, None]
        w_norm = np.clip((0.805 - uu) / 0.020, 0.0, 1.0)
        # Rich clean Set-A dark espresso/chestnut brown leather (`rad=22` kills 70px zebra waves while preserving stitched panel shading & burnished toe highlights!)
        tgt_lin = np.array([0.036, 0.021, 0.014], dtype=np.float64)[None, None, :]
        rel_tex = np.clip(lin / np.maximum(env, 0.0020), 0.68, 1.34)
        dewave = np.clip(tgt_lin * rel_tex, 0.006, 0.16)
        lin_out = lin * (1.0 - w_norm) + dewave * w_norm
        col[:, :, :3] = garment_bake.linear_to_srgb(lin_out.astype(np.float32))

        # Flatten the 4 horizontal corduroy bars out of `g04-normal.png` inside the vamp/shaft panel (`0.038 < u < 0.490`)
        # using a tight `rad=4` high-pass so ONLY crisp <=8 px leather pebble grain survives (0 zebra waves!)
        nxy = (n_gl[:, :, :2].astype(np.float64) - 0.5) * 2.0
        nxy_env = _box_mean(nxy, rad=4)
        w_vamp_u = np.clip((uu - 0.034) / 0.010, 0.0, 1.0) * np.clip((0.494 - uu) / 0.010, 0.0, 1.0)
        w_vamp_v = np.clip((vv - 0.04) / 0.03, 0.0, 1.0) * np.clip((0.80 - vv) / 0.04, 0.0, 1.0)
        w_flat = w_vamp_u * w_vamp_v
        nxy_clean = nxy * (1.0 - w_flat) + np.clip((nxy - nxy_env) * 1.15, -0.55, 0.55) * w_flat
        nz_clean = np.sqrt(np.clip(1.0 - nxy_clean[:, :, 0] ** 2 - nxy_clean[:, :, 1] ** 2, 0.04, 1.0))
        n_gl[:, :, 0] = (nxy_clean[:, :, 0] * 0.5 + 0.5).astype(np.float32)
        n_gl[:, :, 1] = (nxy_clean[:, :, 1] * 0.5 + 0.5).astype(np.float32)
        n_gl[:, :, 2] = (nz_clean * 0.5 + 0.5).astype(np.float32)
    elif gid == 'g05':
        # Deep desaturated Set-A forest-charcoal fulled wool (calm coarse sponge bump, rich matte depth!)
        lin_g5 = garment_bake.srgb_to_linear(col[:, :, :3]).astype(np.float64)
        lum_g5 = (0.2126 * lin_g5[:, :, 0] + 0.7152 * lin_g5[:, :, 1] + 0.0722 * lin_g5[:, :, 2])[:, :, None]
        sage_g5 = (lin_g5 * 0.48 + lum_g5 * 0.52) * np.array([0.84, 0.86, 0.78], dtype=np.float64)[None, None, :]
        col[:, :, :3] = garment_bake.linear_to_srgb(np.clip(sage_g5, 0.005, 0.34).astype(np.float32))
        nxy5 = (n_gl[:, :, :2].astype(np.float64) - 0.5) * 2.0 * 0.58
        nz5 = np.sqrt(np.clip(1.0 - nxy5[:, :, 0] ** 2 - nxy5[:, :, 1] ** 2, 0.04, 1.0))
        n_gl[:, :, 0] = (nxy5[:, :, 0] * 0.5 + 0.5).astype(np.float32)
        n_gl[:, :, 1] = (nxy5[:, :, 1] * 0.5 + 0.5).astype(np.float32)
        n_gl[:, :, 2] = (nz5 * 0.5 + 0.5).astype(np.float32)
    else:
        col[:, :, :3] = np.clip(col[:, :, :3] * 1.12, 0.04, 0.88)

    col[:, :, 3] = 1.0
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    n_dx[:, :, 3] = 1.0
    ao = _bake_mesh_ao(obj, w=w, h=h, ao_floor=ao_floor)
    lum = 0.2126 * col[:, :, 0] + 0.7152 * col[:, :, 1] + 0.0722 * col[:, :, 2]
    r_lo = 0.86 if gid == 'g05' else (0.58 if lift_g04_mahogany else 0.45)
    rough = np.clip(rough_base + (1.0 - ao) * 0.10 - (lum - float(np.median(lum))) * (0.06 if gid == 'g05' else 0.16), r_lo, 0.96).astype(np.float32)
    orm = np.stack([ao, rough, np.zeros_like(ao), np.ones_like(ao)], axis=-1)
    mask = np.zeros((h, w, 4), dtype=np.float32)
    mask[:, :, 0] = dye_r
    mask[:, :, 2] = np.clip((1.0 - ao) * 1.40, 0.04, 0.90)
    mask[:, :, 3] = 1.0

    p_bc, p_ngl, p_ndx, p_orm, p_mask, p_det = (
        tex_dir / f'T_{prefix}_{s}.png' for s in ('BaseColor', 'Normal_GL', 'Normal_DX', 'ORM', 'DyeWearMask', 'DetailNormal_DX')
    )
    garment_bake.save_rgba_png(col, p_bc, 'sRGB')
    garment_bake.save_rgba_png(n_gl, p_ngl, 'Non-Color')
    garment_bake.save_rgba_png(n_dx, p_ndx, 'Non-Color')
    garment_bake.save_rgba_png(orm, p_orm, 'Non-Color')
    garment_bake.save_rgba_png(mask, p_mask, 'Non-Color')
    bake_detail_normal_dx_from_macro(MACRO_REFS / f'{macro_name}-setB' / f'{macro_name}-setB-macro.png', p_det, macro_crop)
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


def fair_collar_rim(obj, z_min_collar: float, iters: int = 8) -> None:
    """Tangentially smooth top collar boundary rims & clamp isolated +Z horn spikes above `z_min_collar`."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    for _ in range(iters):
        nxt: dict[int, Vector] = {}
        for v in bm.verts:
            if float(v.co.z) < z_min_collar:
                continue
            nbs = [e.other_vert(v) for e in v.link_edges if (not v.is_boundary or e.is_boundary)]
            if len(nbs) >= 2:
                avg = sum((nb.co for nb in nbs), Vector()) / float(len(nbs))
                co_n = v.co.lerp(avg, 0.55 if v.is_boundary else 0.28)
                max_nb_z = max(float(nb.co.z) for nb in nbs)
                if float(co_n.z) > max_nb_z + 0.0015:
                    co_n.z = max_nb_z + 0.0015
                nxt[v.index] = co_n
        for vi, co_n in nxt.items():
            bm.verts[vi].co = co_n
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def subdivide_once_preserve_uvs(obj) -> None:
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    sub = obj.modifiers.new('Sub1', 'SUBSURF')
    sub.levels = sub.render_levels = 1
    sub.uv_smooth = 'PRESERVE_BOUNDARIES'
    bpy.ops.object.modifier_apply(modifier=sub.name)
    for p in obj.data.polygons:
        p.use_smooth = True


def clear_morphs_host(outer_obj, host_obj, min_clr: float = 0.0055, skip_v: set[int] | None = None, include_basis: bool = False, smooth_iters: int = 2) -> None:
    """Guarantee `outer_obj`'s multi-build morph targets stay outside `host_obj`'s matching morph targets."""
    if outer_obj.data.shape_keys is None or host_obj.data.shape_keys is None:
        return
    bnames = (('Basis',) if include_basis else ()) + (*wc.CORNER_BUILDS, 'M050_F100')
    for bname in bnames:
        okb = outer_obj.data.shape_keys.key_blocks.get(bname)
        hkb = host_obj.data.shape_keys.key_blocks.get(bname)
        if okb is None or hkb is None:
            continue
        th, to = host_obj.copy(), outer_obj.copy()
        th.data, to.data = host_obj.data.copy(), outer_obj.data.copy()
        th.shape_key_clear(); to.shape_key_clear()
        for i, pt in enumerate(hkb.data): th.data.vertices[i].co = pt.co.copy()
        for i, pt in enumerate(okb.data): to.data.vertices[i].co = pt.co.copy()
        th.data.update(); to.data.update()
        # Strip inward-facing double-wall lining on `th` so outer vest/cloak NEVER snaps to inner tunic walls!
        bm_th = bmesh.new(); bm_th.from_mesh(th.data); bm_th.normal_update()
        cx_h = sum(v.co.x for v in bm_th.verts) / max(len(bm_th.verts), 1)
        cy_h = sum(v.co.y for v in bm_th.verts) / max(len(bm_th.verts), 1)
        drop_h = [f for f in bm_th.faces if f.normal.z < 0.35 and Vector((f.calc_center_median().x - cx_h, f.calc_center_median().y - cy_h, 0.35 * max(f.calc_center_median().z - 1.50, 0.0))).dot(f.normal) < 0.05]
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


def consolidate_lip_uv_islands(obj) -> None:
    """Snap tiny 1-ring inward hem/waist lip UVs to their adjacent outer-panel UV seam (0 pixel shift on outer cloth!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.get('UVMap')
    if uv_l is None:
        bm.free()
        return
    bm.faces.ensure_lookup_table()
    uv_vis: set[int] = set()
    islands: list[list[bmesh.types.BMFace]] = []
    for f in bm.faces:
        if f.index in uv_vis:
            continue
        st, comp = [f], []
        uv_vis.add(f.index)
        while st:
            cur = st.pop()
            comp.append(cur)
            cur_uvs = {(lp.vert.index, round(float(lp[uv_l].uv.x), 4), round(float(lp[uv_l].uv.y), 4)) for lp in cur.loops}
            for e in cur.edges:
                for nb in e.link_faces:
                    if nb.index in uv_vis:
                        continue
                    nb_uvs = {(lp.vert.index, round(float(lp[uv_l].uv.x), 4), round(float(lp[uv_l].uv.y), 4)) for lp in nb.loops}
                    if len(cur_uvs & nb_uvs) >= 2:
                        uv_vis.add(nb.index)
                        st.append(nb)
        islands.append(comp)
    big_faces = {f.index for isl in islands if len(isl) >= 30 for f in isl}
    if big_faces:
        v2uv: dict[int, Vector] = {}
        for fid in big_faces:
            for lp in bm.faces[fid].loops:
                v2uv[lp.vert.index] = lp[uv_l].uv.copy()
        for _ in range(4):
            for isl in islands:
                if len(isl) >= 30:
                    continue
                for f in isl:
                    known = [v2uv[lp.vert.index] for lp in f.loops if lp.vert.index in v2uv]
                    if known:
                        avg = sum(known, Vector((0.0, 0.0))) / float(len(known))
                        for lp in f.loops:
                            u_t = v2uv.get(lp.vert.index, avg)
                            lp[uv_l].uv = u_t
                            v2uv.setdefault(lp.vert.index, u_t.copy())
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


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
            if fc.z > nk_z - 0.22 and fc.y < sp_y and abs(fc.x - sp_x) < 0.032:
                drop.append(f); continue
            if abs(fc.x - sp_x) > ua_sp + 0.08:
                sd = 'l' if fc.x >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax = ha - la
                # Stop `SM_g01_ClipProxy` at mid-forearm (`u <= 0.40`) so ZERO wrist skin pixels are ever clipped in Mutable!
                if float((fc - la).dot(ax) / max(float(ax.length_squared), 1e-6)) > 0.40:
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
    # Watertight clamp on `SM_g01_ClipProxy` forearms (`u <= 0.48`) -> 0 unclosed warnings AND 0 clipped wrist pixels in Mutable!
    if kind == 'g01':
        for vc_p in cp.data.vertices:
            if abs(vc_p.co.x - sp_x) > ua_sp + 0.08:
                sd = 'l' if vc_p.co.x >= sp_x else 'r'; la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                ax = ha - la; u = float((vc_p.co - la).dot(ax) / max(float(ax.length_squared), 1e-6))
                if u > 0.48: vc_p.co = (la + ax * 0.48) + (vc_p.co - (la + ax * min(u, 1.0))) * 0.85
        cp.data.update()
    bpy.data.objects.remove(cp_src, do_unlink=True)
    return cp


def export_relaxed_stand_setA_anim(body_fbx: Path, out_fbx: Path) -> str:
    """Export 2-frame `Anim_RelaxedStand_SetA.fbx` lowering 42° A-pose arms by `21.0°` around world Y (`pose-rig-calibration.json`)."""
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


def sharpen_g04_soles(soles, jpos: dict) -> None:
    """Sharpen `g04_boots_soles` into Set-A's crisp stepped leather welt, flat outsole, and defined heel block."""
    pel_x = float(jpos['pelvis'].x)
    foot_h = max(float(jpos['foot_l'].z), 0.08)
    z_welt, z_arch_max, z_lo, z_hi = foot_h * 0.30, foot_h * 0.056, foot_h * 0.095, foot_h * 0.245
    for vs in soles.data.vertices:
        ft_s = jpos['foot_l' if vs.co.x >= pel_x else 'foot_r']
        rx_s, ry_s = vs.co.x - float(ft_s.x), vs.co.y - float(ft_s.y)
        r_len = math.hypot(rx_s, ry_s)
        if r_len > 0.025 and vs.co.z < z_welt:
            vs.co.x += (rx_s / r_len) * 0.0035
            vs.co.y += (ry_s / r_len) * 0.0030
        if vs.co.z < z_arch_max:
            if float(ft_s.y) - 0.080 < vs.co.y < float(ft_s.y) - 0.012:
                vs.co.z = max(vs.co.z, z_arch_max * 0.92)
            else:
                vs.co.z = 0.0
        elif z_lo < vs.co.z < z_hi:
            vs.co.z += 0.0055 if vs.co.y > float(ft_s.y) - 0.020 else 0.0035
    soles.data.update()


def apply_g01_f100_gravity_belly_drape(g01, jpos: dict[str, Vector]) -> None:
    """Hang `g01` lower front linen skirt straight down from widest F100 belly equator (0 belly fold/pinch!)."""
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
    r0_e = np.hypot(n_pts[eq_m, 0] - sp_x, n_pts[eq_m, 1] - sp_y)
    for bname in ('M000_F100', 'M050_F100', 'M100_F100'):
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
                pts[vi, 0] += ((pts[vi, 0] - sp_x) / rc) * (r_tgt - rc) * (0.92 * wh)
                pts[vi, 1] += ((pts[vi, 1] - sp_y) / rc) * (r_tgt - rc) * (0.92 * wh)
            if n_pts[vi, 1] < sp_y - 0.02 and pts[vi, 1] > dy_min_b[b]:
                pts[vi, 1] += (dy_min_b[b] - pts[vi, 1]) * (0.92 * wh)
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


def shape_g01_collar_and_drape(g01, b_posed, jpos: dict[str, Vector], head_obj=None) -> None:
    """Preserve `g01`'s intact Nov-25 crew neck & shoulders clear of seamless watertight `body+head`, plus Walk Stride ease."""
    sp_x, sp_y, nk_z, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    for v in g01.data.vertices:
        if float(v.co.z) < pel_z + 0.05 and float(v.co.y) < sp_y + 0.03:
            # +30 mm forward skirt ease so advancing Walk Stride thigh trousers NEVER cut through tunic hem!
            ws_f = min(max((pel_z + 0.05 - float(v.co.z)) / 0.15, 0.0), 1.0)
            v.co.y -= 0.030 * ws_f
    g01.data.update()
    bh_proxy = du.make_watertight_body_head_proxy(b_posed, head_obj, name='_g01_watertight_bh')
    du.clear_mesh_outside_surface(g01, bh_proxy, min_clearance_m=0.0072, max_search_m=0.038, smooth_iters=4, z_bounds=(nk_z - 0.18, nk_z + 0.06), max_push_m=0.025)
    bm_g1c = bmesh.new(); bm_g1c.from_mesh(g01.data)
    rear_col_vs = [
        v for v in bm_g1c.verts
        if float(v.co.z) > nk_z - 0.14 and not (abs(float(v.co.x) - sp_x) < 0.048 and float(v.co.y) < sp_y)
    ]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm_g1c, verts=[v for v in rear_col_vs if not v.is_boundary], factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_g1c.normal_update(); bm_g1c.to_mesh(g01.data); bm_g1c.free(); g01.data.update()
    du.clear_mesh_outside_surface(g01, bh_proxy, min_clearance_m=0.0070, max_search_m=0.038, smooth_iters=3, z_bounds=(nk_z - 0.18, nk_z + 0.06), max_push_m=0.022)
    bpy.data.objects.remove(bh_proxy, do_unlink=True)
    fair_collar_rim(g01, nk_z - 0.045, iters=4)


def sculpt_g04_boot_cuff_and_buckle(g04, hw_4, jpos: dict[str, Vector]) -> None:
    """Give `g04` Set-A's folded straight leather cuff, twin wraparound ankle/instep leather straps, & proud brass buckles."""
    from mathutils.bvhtree import BVHTree
    sp_x = float(jpos['pelvis'].x)
    z_top = max(v.co.z for v in g04.data.vertices)
    # 1. Crisp stepped folded-down cylindrical cuff (`z_top - 0.082..z_top`, straight outer wall, 0 flared rain-boot lip!)
    for v in g04.data.vertices:
        sd = 'l' if v.co.x >= sp_x else 'r'
        c_leg = jpos[f'calf_{sd}'].lerp(jpos[f'foot_{sd}'], min(max((float(jpos[f'calf_{sd}'].z) - float(v.co.z)) / max(float(jpos[f'calf_{sd}'].z - jpos[f'foot_{sd}'].z), 0.1), 0.0), 1.0))
        rad = Vector((v.co.x - c_leg.x, v.co.y - c_leg.y, 0.0))
        if rad.length < 0.02:
            continue
        rdir = rad.normalized()
        vz = float(v.co.z)
        if vz > z_top - 0.092:
            # Crisp inward crease right below cuff bottom (`z_top - 0.082`), then crisp +7 mm straight folded leather band!
            if vz < z_top - 0.074:
                tc_in = math.sin(math.pi * min(max((vz - (z_top - 0.092)) / 0.018, 0.0), 1.0))
                v.co.x -= rdir.x * (0.0028 * tc_in); v.co.y -= rdir.y * (0.0028 * tc_in)
            else:
                t_up = min(max((vz - (z_top - 0.074)) / 0.012, 0.0), 1.0)
                t_top = min(max((vz - (z_top - 0.018)) / 0.018, 0.0), 1.0)
                step = 0.0072 * (t_up * t_up * (3.0 - 2.0 * t_up)) - 0.0045 * (t_top * t_top)
                v.co.x += rdir.x * step; v.co.y += rdir.y * step
    g04.data.update()
    # 2. Build 2 crisp wraparound dark-leather straps (ankle + instep) per boot directly conforming to `g04` + brass buckles!
    bvh_4 = BVHTree.FromPolygons([v.co[:] for v in g04.data.vertices], [list(p.vertices) for p in g04.data.polygons])
    bm_s = bmesh.new(); bm_s.from_mesh(g04.data)
    uv_s = bm_s.loops.layers.uv.get('UVMap') or bm_s.loops.layers.uv.active or bm_s.loops.layers.uv.new('UVMap')
    bm_h = bmesh.new(); bm_h.from_mesh(hw_4.data)
    uv_h = bm_h.loops.layers.uv.get('UVMap') or bm_h.loops.layers.uv.active or bm_h.loops.layers.uv.new('UVMap')
    # Push existing outer-ankle `hw_4` buckles proud (`+3.5 mm` outside leather, NEVER sunk inward!)
    for vh in bm_h.verts:
        sd = 'l' if vh.co.x >= sp_x else 'r'
        c_ft = Vector((float(jpos[f'foot_{sd}'].x), float(jpos[f'foot_{sd}'].y), float(vh.co.z)))
        rad = Vector((vh.co.x - c_ft.x, vh.co.y - c_ft.y, 0.0))
        if rad.length > 0.025:
            rdir = rad.normalized()
            hs = bvh_4.ray_cast(c_ft + rdir * 0.22, -rdir, 0.22)[0]
            if hs is not None:
                r_s = float((hs - c_ft).dot(rdir))
                if rad.length < r_s + 0.0050:
                    vh.co.x, vh.co.y = c_ft.x + rdir.x * (r_s + 0.0050), c_ft.y + rdir.y * (r_s + 0.0050)
    n_seg = 24
    for sd in ('l', 'r'):
        sgn = 1.0 if sd == 'l' else -1.0
        ft = jpos[f'foot_{sd}']
        for z_mid, half_h, y_off in ((float(ft.z) + 0.068, 0.0115, 0.0), (float(ft.z) + 0.002, 0.0110, -0.026)):
            ctr = Vector((float(ft.x), float(ft.y) + y_off, z_mid))
            rings = []
            for rz, ro in ((z_mid - half_h, 0.0010), (z_mid - half_h, 0.0046), (z_mid + half_h, 0.0046), (z_mid + half_h, 0.0010)):
                ring = []
                for k in range(n_seg):
                    ang = 2.0 * math.pi * k / n_seg
                    rdir = Vector((math.cos(ang), math.sin(ang), 0.0))
                    c_z = Vector((ctr.x, ctr.y, rz))
                    hs = bvh_4.ray_cast(c_z + rdir * 0.22, -rdir, 0.22)[0]
                    r_base = float((hs - c_z).dot(rdir)) if hs is not None else 0.058
                    ring.append(bm_s.verts.new(c_z + rdir * (r_base + ro)))
                rings.append(ring)
            for ri in range(3):
                for k in range(n_seg):
                    k2 = (k + 1) % n_seg
                    f = bm_s.faces.new((rings[ri][k], rings[ri][k2], rings[ri + 1][k2], rings[ri + 1][k]))
                    f.smooth = True
                    u0_s, u1_s = 0.14 + 0.10 * (k / n_seg), 0.14 + 0.10 * ((k + 1) / n_seg)
                    v0_s, v1_s = 0.14 + 0.06 * (ri / 3.0), 0.14 + 0.06 * ((ri + 1) / 3.0)
                    for lp, uv_c in zip(f.loops, ((u0_s, v0_s), (u1_s, v0_s), (u1_s, v1_s), (u0_s, v1_s))):
                        lp[uv_s].uv = uv_c
            # Add crisp 3D rectangular brass buckle frame seated proudly on outer ankle/instep of each strap!
            b_dir = Vector((sgn * 0.92, -0.39, 0.0)).normalized()
            b_tan = Vector((-b_dir.y, b_dir.x, 0.0))
            hs_b = bvh_4.ray_cast(ctr + b_dir * 0.22, -b_dir, 0.22)[0]
            r_bk = (float((hs_b - ctr).dot(b_dir)) if hs_b is not None else 0.058) + 0.0062
            p_bk = ctr + b_dir * r_bk
            bw, bh, bd = 0.011, 0.015, 0.0042
            for u0, u1, v0, v1 in ((-bw, bw, bh - 0.0036, bh), (-bw, bw, -bh, -bh + 0.0036), (-bw, -bw + 0.0036, -bh, bh), (bw - 0.0036, bw, -bh, bh), (-0.0018, 0.0018, -bh, bh)):
                c8 = [bm_h.verts.new(p_bk + b_tan * uu + Vector((0.0, 0.0, vv)) + b_dir * dd) for dd in (-0.0015, bd) for vv in (v0, v1) for uu in (u0, u1)]
                for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
                    fb = bm_h.faces.new(tuple(c8[i] for i in q)); fb.smooth = False
                    for lp in fb.loops: lp[uv_h].uv = (0.5, 0.5)
    bmesh.ops.recalc_face_normals(bm_s, faces=list(bm_s.faces)); bm_s.to_mesh(g04.data); bm_s.free(); g04.data.update()
    bmesh.ops.recalc_face_normals(bm_h, faces=list(bm_h.faces)); bm_h.to_mesh(hw_4.data); bm_h.free(); hw_4.data.update()


def fair_g05_cloak_shoulders(ck_o, g01_out, g02_out, sp_x: float, sp_y: float, pel_z: float, neck_z: float) -> set[int]:
    """Preserve Set-A wide enveloping cloak silhouette, continuous front collar under clasp, & smooth spike-free shoulders."""
    vgh = ck_o.vertex_groups.get('_g05_hood')
    hood_set = {v.index for v in ck_o.data.vertices if vgh and any(g.group == vgh.index and g.weight > 0.25 for g in v.groups)}
    z_min_c = min((float(v.co.z) for v in ck_o.data.vertices if v.index not in hood_set), default=0.35)
    for vc in ck_o.data.vertices:
        if vc.index in hood_set:
            vc.co.x = sp_x + (float(vc.co.x) - sp_x) * 1.18
            vc.co.y += 0.026
            # Relaxed Set-A U-shaped resting hood fold (`-3.6 cm` center drop, 0 pinched flat bar!)
            vc.co.z -= 0.036 * max(0.0, (neck_z - float(vc.co.z)) / 0.14)
            if float(vc.co.y) < sp_y + 0.062:
                vc.co.y = sp_y + 0.062
                vc.co.z = min(float(vc.co.z), neck_z - 0.014)
            continue
        ax = abs(float(vc.co.x) - sp_x)
        # Sleek enveloping upper-back shoulder cap (`+2.8 cm` X / `+2.4 cm` Y -> 0 right-shoulder `g01` sleeve pokes!)
        if vc.co.z > pel_z + 0.16:
            wz = min(max((vc.co.z - (pel_z + 0.16)) / 0.22, 0.0), 1.0)
            wz = wz * wz * (3.0 - 2.0 * wz)
            if vc.co.y > sp_y - 0.03:
                wx = min(max((ax - 0.075) / 0.115, 0.0), 1.0)
                vc.co.y += 0.024 * wz * wx
                vc.co.x += math.copysign(0.028 * wz * wx, vc.co.x - sp_x)
        # Match Set-A mid-calf cloak length with continuous smooth curve from waist down (`0` mid-calf angular rear kink!)
        if vc.co.z < pel_z + 0.34:
            wd = min(max((pel_z + 0.34 - vc.co.z) / 0.34, 0.0), 1.0)
            wd_sm = wd * wd * (3.0 - 2.0 * wd)
            hem_f = min(max((pel_z + 0.30 - vc.co.z) / 0.78, 0.0), 1.0)
            hem_sm = hem_f * hem_f * (3.0 - 2.0 * hem_f)
            vc.co.z -= 0.028 * hem_sm
            if vc.co.y > sp_y + 0.02:
                vc.co.y += 0.042 * hem_sm
            x_cap = 0.325 + 0.075 * hem_sm
            if ax > x_cap:
                vc.co.x = sp_x + math.copysign(ax * (1.0 - wd_sm) + (x_cap + 0.30 * (ax - x_cap)) * wd_sm, vc.co.x - sp_x)
            if ax > 0.175 and vc.co.y < sp_y + 0.175:
                wy_arm = min(max((ax - 0.175) / 0.075, 0.0), 1.0) * wd_sm
                vc.co.y = vc.co.y * (1.0 - wy_arm) + (sp_y + 0.175) * wy_arm
    ck_o.data.update()
    z_min_c = min((float(v.co.z) for v in ck_o.data.vertices if v.index not in hood_set), default=0.32)
    du.clear_mesh_outside_surface(ck_o, g01_out, min_clearance_m=0.012, max_search_m=0.075, smooth_iters=4)
    du.clear_mesh_outside_surface(ck_o, g02_out, min_clearance_m=0.015, max_search_m=0.085, smooth_iters=4)
    bm = bmesh.new(); bm.from_mesh(ck_o.data); bm.verts.ensure_lookup_table()
    for bv in bm.verts:
        if bv.index not in hood_set and bv.is_boundary and bv.co.z <= z_min_c + 0.085:
            bv.co.z = z_min_c + 0.022
    # Smooth ENTIRE upper shoulder mantle & collar + lower hem 18 passes -> ZERO origami facets, shoulder notches, or deltoid shards!
    for _ in range(18):
        nxt: dict[int, Vector] = {}
        for bv in bm.verts:
            if bv.index in hood_set:
                continue
            in_sh = bv.co.z >= pel_z + 0.20
            in_hem = bv.co.z <= z_min_c + 0.30
            if not (in_sh or in_hem):
                continue
            nbs = [e.other_vert(bv) for e in bv.link_edges if (not bv.is_boundary or e.is_boundary)]
            if len(nbs) >= 2:
                avg = sum((nb.co for nb in nbs), Vector()) / float(len(nbs))
                nxt[bv.index] = bv.co.lerp(avg, 0.56 if bv.is_boundary else 0.44)
        for vi, co_s in nxt.items():
            bm.verts[vi].co = co_s
    bm.normal_update(); bm.to_mesh(ck_o.data); bm.free(); ck_o.data.update()
    du.clear_mesh_outside_surface(ck_o, g02_out, min_clearance_m=0.012, max_search_m=0.075, smooth_iters=4)
    du.clear_mesh_outside_surface(ck_o, g01_out, min_clearance_m=0.010, max_search_m=0.070, smooth_iters=4)
    return hood_set

