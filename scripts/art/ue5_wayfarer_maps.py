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
        if vis[vi]:
            continue
        st, comp, vis[vi] = [bv], [], True
        while st:
            cur = st.pop()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if not vis[nb.index]:
                    vis[nb.index] = True
                    st.append(nb)
        out.append(comp)
    return out


def load_blend_objs(blend_path: Path, names: tuple[str, ...]) -> dict[str, bpy.types.Object]:
    """Append approved objects from `blend_path` in world meters (`UVMap` normalized, modifiers/shape-keys cleared)."""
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
        o.shape_key_clear()
        o.matrix_world.identity()
        for v in o.data.vertices:
            v.co = mw @ v.co
        if max((abs(v.co.z) for v in o.data.vertices), default=0.0) > 5.0:
            for v in o.data.vertices:
                v.co *= 0.01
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


def pack_hw_uvs_into_box(hw_obj, box: tuple[float, float, float, float]) -> None:
    """Pack connected hardware components cleanly into `box = (u0, v0, u1, v1)` with zero per-face confetti."""
    u0, v0, u1, v1 = box
    bm = bmesh.new()
    bm.from_mesh(hw_obj.data)
    uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
    comps = vert_components(bm)
    n_c = max(len(comps), 1)
    cols = max(1, int(math.ceil(math.sqrt(n_c))))
    rows = max(1, int(math.ceil(n_c / float(cols))))
    du_c, dv_c = (u1 - u0) / float(cols), (v1 - v0) / float(rows)
    v2cell: dict[int, tuple[float, float]] = {}
    for idx, comp in enumerate(comps):
        r_i, c_i = divmod(idx, cols)
        cu0, cv0 = u0 + (c_i + 0.12) * du_c, v0 + (r_i + 0.12) * dv_c
        cw, ch = du_c * 0.76, dv_c * 0.76
        xs = [v.co.x + 0.37 * v.co.y for v in comp]
        zs = [v.co.z + 0.23 * v.co.y for v in comp]
        x_lo, x_sp = min(xs), max(max(xs) - min(xs), 1e-4)
        z_lo, z_sp = min(zs), max(max(zs) - min(zs), 1e-4)
        for v, xv, zv in zip(comp, xs, zs):
            v2cell[v.index] = (cu0 + ((xv - x_lo) / x_sp) * cw, cv0 + ((zv - z_lo) / z_sp) * ch)
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            lp[uv_l].uv = v2cell.get(lp.vert.index, (0.5 * (u0 + u1), 0.5 * (v0 + v1)))
    bm.to_mesh(hw_obj.data)
    bm.free()
    hw_obj.data.update()


def copy_untouched_gate1_maps(
    src_dir: Path, src_prefix: str, tex_dir: Path, dst_prefix: str, *, dye_mode: str,
) -> dict[str, str]:
    """Copy 100% untouched 2048x2048 `ue5-v1/gate1` PBR + DetailNormal maps and author accurate DyeWearMask."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, str] = {}
    for s_suf, d_suf, key in (
        ('BaseColor', 'BaseColor', 'baseColor'),
        ('Normal_DX', 'Normal_DX', 'normalDX'),
        ('Normal_GL', 'Normal_GL', 'normalGL'),
        ('ORM', 'ORM', 'orm'),
        ('DetailNormal_DX', 'DetailNormal_DX', 'detailNormalDX'),
    ):
        sp = src_dir / f'T_{src_prefix}_{s_suf}.png'
        dp = tex_dir / f'T_{dst_prefix}_{d_suf}.png'
        if sp.is_file():
            shutil.copy2(sp, dp)
            out[key] = dp.as_posix()
    orm_im = bpy.data.images.load(out['orm'], check_existing=False)
    orm_im.colorspace_settings.name = 'Non-Color'
    w, h = orm_im.size[0], orm_im.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    orm_im.pixels.foreach_get(px)
    bpy.data.images.remove(orm_im)
    ao = px.reshape(h, w, 4)[:, :, 0]
    mask = np.zeros((h, w, 4), dtype=np.float32)
    mask[:, :, 3] = 1.0
    mask[:, :, 2] = np.clip((1.0 - ao) * 1.45, 0.04, 0.92)
    if dye_mode == 'g02_wool_only':
        # `V <= 0.75` (rows `0..int(0.75*h)` in bottom-up Blender image space) is quilted wool; `V > 0.75` is walnut leather!
        v_cut = int(round(0.75 * h))
        mask[:v_cut, :, 0] = 0.92
    p_mask = tex_dir / f'T_{dst_prefix}_DyeWearMask.png'
    garment_bake.save_rgba_png(mask, p_mask, 'Non-Color')
    out['dyeWearMask'] = p_mask.as_posix()
    return out


def bake_detail_normal_dx_from_macro(
    macro_path: Path, dst_path: Path, crop: tuple[float, float, float], repeats: int = 4, gain: float = 2.2,
) -> str:
    """Derive seamless 1024x1024 `DetailNormal_DX` directly from an approved Set-B macro swatch."""
    res = 1024
    raw = garment_bake._tile_macro_patch(macro_path, res, crop, repeats=repeats)
    lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]
    blur = lum.copy()
    for _ in range(3):
        blur = (np.roll(blur, -2, axis=0) + blur + np.roll(blur, 2, axis=0)) / 3.0
        blur = (np.roll(blur, -2, axis=1) + blur + np.roll(blur, 2, axis=1)) / 3.0
    hp = lum - blur
    gx = (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1)) * gain
    gy = (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0)) * gain
    nx, ny, nz = -gx, gy, np.ones_like(gx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    n_dx = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5, np.ones_like(nx)], axis=-1)
    garment_bake.save_rgba_png(n_dx, dst_path, 'Non-Color')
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
        # Remove `g04`'s diagonal/horizontal lighting waves (`r=9 px` local envelope) across the entire upper/vamp leather (`u<=0.80`) with zero rectangular halo!
        lin = garment_bake.srgb_to_linear(col[:, :, :3]).astype(np.float64)
        rad = 9
        pad_y = np.pad(lin, ((rad, rad + 1), (0, 0), (0, 0)), mode='reflect')
        cs_y = np.cumsum(pad_y, axis=0)
        by = (cs_y[2 * rad + 1 :] - cs_y[: -(2 * rad + 1)]) / float(2 * rad + 1)
        pad_x = np.pad(by, ((0, 0), (rad, rad + 1), (0, 0)), mode='reflect')
        cs_x = np.cumsum(pad_x, axis=1)
        env = (cs_x[:, 2 * rad + 1 :] - cs_x[:, : -(2 * rad + 1)]) / float(2 * rad + 1)
        uu = np.linspace(0.0, 1.0, w, dtype=np.float64)[None, :, None]
        w_norm = np.clip((0.805 - uu) / 0.020, 0.0, 1.0)
        tgt_lin = np.array([0.033, 0.019, 0.014], dtype=np.float64)[None, None, :]
        dewave = np.clip(tgt_lin * np.clip(lin / np.maximum(env, 0.0018), 0.42, 2.35), 0.005, 0.14)
        lin_out = lin * (1.0 - w_norm) + dewave * w_norm
        col[:, :, :3] = garment_bake.linear_to_srgb(lin_out.astype(np.float32))
    else:
        col[:, :, :3] = np.clip(col[:, :, :3] * 1.12, 0.04, 0.88)

    col[:, :, 3] = 1.0
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    n_dx[:, :, 3] = 1.0
    ao = _bake_mesh_ao(obj, w=w, h=h, ao_floor=ao_floor)
    lum = 0.2126 * col[:, :, 0] + 0.7152 * col[:, :, 1] + 0.0722 * col[:, :, 2]
    rough = np.clip(rough_base + (1.0 - ao) * 0.10 - (lum - float(np.median(lum))) * 0.22, 0.28, 0.94).astype(np.float32)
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


def clear_morphs_host(outer_obj, host_obj, min_clr: float = 0.0055, skip_v: set[int] | None = None) -> None:
    """Guarantee `outer_obj`'s multi-build morph targets stay outside `host_obj`'s matching morph targets."""
    if outer_obj.data.shape_keys is None or host_obj.data.shape_keys is None:
        return
    for bname in (*wc.CORNER_BUILDS, 'M050_F100'):
        okb = outer_obj.data.shape_keys.key_blocks.get(bname)
        hkb = host_obj.data.shape_keys.key_blocks.get(bname)
        if okb is None or hkb is None:
            continue
        th, to = host_obj.copy(), outer_obj.copy()
        th.data, to.data = host_obj.data.copy(), outer_obj.data.copy()
        for i, pt in enumerate(hkb.data):
            th.data.vertices[i].co = pt.co.copy()
        for i, pt in enumerate(okb.data):
            to.data.vertices[i].co = pt.co.copy()
        th.data.update()
        to.data.update()
        du.clear_mesh_outside_surface(to, th, min_clearance_m=min_clr, max_search_m=0.050, smooth_iters=2)
        skip = skip_v or set()
        for i, v in enumerate(to.data.vertices):
            if i not in skip:
                okb.data[i].co = v.co.copy()
        bpy.data.objects.remove(th, do_unlink=True)
        bpy.data.objects.remove(to, do_unlink=True)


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
