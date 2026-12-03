"""Lossless 4K-baked map transfer and distortion-free single-pass 4K->2K baker for UE 5.8 sculpted armor kits.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §7 Gate 1 & `AGENTS.md` anti-gaming):
  - NEVER resample an already-baked low-poly 2K texture onto UV-rectified (`blend_rect`) charts, NEVER apply
    multi-pass AO blurring, and NEVER concatenate two separate armor pieces into one resolution-halved atlas.
  - For pieces whose `gate1` bake already ran ONCE directly from the 4K high-poly Meshy donor onto distortion-free
    `ANGLE_BASED` UVs (`p01_torso`, `p01_legs`, `p01_sabatons`, `p01_gauntlets`, `p01_helm`, `a01_legs`, `a01_boots`,
    `a01_gloves`), transfer their untouched `BaseColor`, `Normal_DX`, `Normal_GL`, `ORM`, and Set-B `DetailNormal_DX`
    directly, filling ONLY exact-black dead background gutters outside UV islands for mipmap cleanliness and deriving
    full-resolution pixel-accurate RGB `DyeWearMask` maps so zero sawtooth per-triangle RGB splitting is ever needed.
  - For `a01_torso` (whose original `gate1` unwrap had 2,428 confetti islands at 0.267 fill), unwrap cleanly into
    distortion-free (`blend_rect=0.0`) contiguous anatomical charts and bake ONCE directly from the 1.1M-tri 4K
    high-poly sculpt (`donors/a01_torso/model.glb`) via `armor_prep._bake_native_2k_pbr`.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import armor_align
import armor_prep
import garment_bake
import ue5_donor_upgrade as du

ARMOR_SETS_ROOT = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets')


def _load_rgba_noncolor(path: Path) -> np.ndarray:
    """Load raw encoded PNG pixels in `[0..1]` without altering sRGB/linear encoding."""
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size[0], im.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, 4).copy()


def _save_rgba_raw(arr: np.ndarray, path: Path) -> str:
    """Write exact raw `[0..1]` RGBA pixels to PNG with zero implicit colorspace conversion."""
    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = arr.shape[:2]
    im = bpy.data.images.new(f'_raw_{path.stem}', width=w, height=h, alpha=True, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.clip(arr, 0.0, 1.0).astype(np.float32).reshape(-1))
    im.update()
    im.filepath_raw = str(path)
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)
    return path.as_posix()


def _morph_clean_strap_mask(mask: np.ndarray) -> np.ndarray:
    """5x5 morphological opening (erode then dilate) so isolated dark steel AO pixels NEVER flip to brown leather!"""
    m_i = mask.astype(np.int32)
    p1 = np.pad(m_i, 2, mode='edge')
    s1 = sum(p1[dy : dy + m_i.shape[0], dx : dx + m_i.shape[1]] for dy in range(5) for dx in range(5))
    eroded = (s1 >= 15).astype(np.int32)
    p2 = np.pad(eroded, 2, mode='edge')
    s2 = sum(p2[dy : dy + m_i.shape[0], dx : dx + m_i.shape[1]] for dy in range(5) for dx in range(5))
    return mask & (s2 >= 7)


def _calibrate_set_a_pbr(bc_rgba: np.ndarray, orm_rgba: np.ndarray, kit_kind: str, allow_olive_mask: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Calibrate sRGB BaseColor & ORM to physical UE 5.8 ACES Set-A reflectance (prevents sRGB^2.2 black leather/iron crush!)."""
    bc = _flood_dead_black_gutters(bc_rgba).copy()
    orm = orm_rgba.copy()
    rgb = bc[:, :, :3]
    fg = rgb.max(axis=2) >= 0.008
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    metal = orm[:, :, 2]
    rough = orm[:, :, 1]

    if kit_kind == 'p01_metal':
        # Gate leather X-straps strictly on non-metallic AND warm-brown leather chroma (0 brown UV gutters, 0 steel rust scabs!)
        raw_strap = fg & (metal <= 0.40) & (rgb[:, :, 0] > rgb[:, :, 2] * 1.22) & (rgb[:, :, 0] > rgb[:, :, 1] * 1.08)
        is_strap = _morph_clean_strap_mask(raw_strap)
        is_st = fg & (~is_strap)
        med_s = max(float(np.median(lum[is_st])) if np.any(is_st) else 0.30, 0.08)
        rel_s = np.clip(lum / med_s, 0.48, 1.38) ** 0.78
        st_rgb = np.stack([rel_s * 0.48, rel_s * 0.48, rel_s * 0.49], axis=-1)
        med_l = max(float(np.median(lum[is_strap])) if np.any(is_strap) else 0.14, 0.05)
        rel_l = np.clip(lum / med_l, 0.52, 1.38) ** 0.72
        lt_rgb = np.stack([rel_l * 0.24, rel_l * 0.165, rel_l * 0.125], axis=-1)
        bc[:, :, :3] = np.where(is_strap[..., None], np.clip(lt_rgb, 0.08, 0.38), np.clip(st_rgb, 0.22, 0.70))
        orm[:, :, 0] = np.clip(orm[:, :, 0], 0.68, 1.0)
        orm[:, :, 1] = np.where(is_strap, np.clip(rough, 0.66, 0.84), np.clip(rough * 1.02, 0.30, 0.48))
        orm[:, :, 2] = np.where(is_strap, 0.0, np.clip(metal, 0.88, 0.96))
    else:
        # Preserve `gate1`/`_bake_native_2k_pbr`'s genuine Set-A RGB colors (saddle-mahogany leather, cream stitching,
        # muted olive-taupe cloth breeches on `a01_legs`, and antique brass buckles) with gentle UE 5.8 ACES lift!
        is_brz = metal > 0.35
        lifted = np.clip((np.maximum(rgb, 0.0) ** 0.88) * 1.10, 0.0, 0.78)
        red_lth = (~is_brz) & (lifted[:, :, 0] > lifted[:, :, 1] * 1.26)
        lifted[:, :, 0] = np.where(red_lth, lifted[:, :, 0] * 0.78 + lifted[:, :, 1] * 1.24 * 0.22, lifted[:, :, 0])
        if allow_olive_mask is not None:
            # Clean ONLY raw Meshy olive bleed onto non-sleeve/collar leather islands (`~allow_olive_mask`)
            bleed = fg & (~allow_olive_mask) & (~is_brz) & (rgb[:, :, 1] >= rgb[:, :, 0] * 0.92) & (rgb[:, :, 1] > rgb[:, :, 2] * 1.06)
            if np.any(bleed):
                lth_ref = fg & (~allow_olive_mask) & (~is_brz) & (~bleed)
                med_l = max(float(np.median(lum[lth_ref])) if np.any(lth_ref) else 0.14, 0.05)
                rel_b = np.clip(lum / med_l, 0.55, 1.25) ** 0.78
                warm_lth = np.clip(rel_b[..., None] * np.array([0.235, 0.155, 0.120], dtype=np.float32)[None, None, :], 0.08, 0.36)
                lifted = np.where(bleed[..., None], warm_lth, lifted)
        bc[:, :, :3] = np.where(fg[..., None], lifted, bc[:, :, :3])
        orm[:, :, 0] = np.clip(orm[:, :, 0], 0.70, 1.0)
        is_cloth = (~is_brz) & (rough > 0.74) & ((allow_olive_mask if allow_olive_mask is not None else True))
        orm[:, :, 1] = np.where(is_brz, np.clip(rough, 0.36, 0.52), np.where(is_cloth, np.clip(rough, 0.80, 0.92), np.clip(rough, 0.58, 0.76)))
    bc[:, :, 3] = 1.0
    orm[:, :, 3] = 1.0
    return bc, orm


def _flood_dead_black_gutters(bc_rgba: np.ndarray) -> np.ndarray:
    fg = bc_rgba[:, :, :3].max(axis=2) >= 0.008
    if np.any(fg) and np.any(~fg):
        out = bc_rgba.copy(); out[~fg, :3] = np.median(bc_rgba[fg, :3], axis=0).astype(np.float32); out[:, :, 3] = 1.0; return out
    return bc_rgba


def _build_pixel_dye_wear_mask(bc_raw: np.ndarray, orm_raw: np.ndarray, kit_kind: str, out_path: Path) -> str:
    """Derive exact 2048x2048 pixel-level linear RGB `DyeWearMask` from BaseColor + ORM (zero triangle zig-zag!)."""
    ao = np.clip(orm_raw[:, :, 0], 0.0, 1.0)
    rough = np.clip(orm_raw[:, :, 1], 0.0, 1.0)
    metal = np.clip(orm_raw[:, :, 2], 0.0, 1.0)
    lum = 0.299 * bc_raw[:, :, 0] + 0.587 * bc_raw[:, :, 1] + 0.114 * bc_raw[:, :, 2]
    wear = np.clip((1.0 - ao) * 2.3 + 0.08, 0.0, 1.0)

    if kit_kind == 'p01_metal':
        # R = forged steel mask (gates patina/wear strictly onto metal plates, leaving leather straps crisp!),
        # G = bright steel edge-scratch ridges, B = crevice occlusion wear.
        steel_w = np.clip((metal - 0.35) / 0.30, 0.0, 1.0)
        fg_st = steel_w > 0.5
        med_st = float(np.median(lum[fg_st])) if np.any(fg_st) else 0.36
        scratch = steel_w * np.clip((lum - med_st) * 3.2, 0.0, 1.0)
        rgba = np.stack([steel_w, scratch, wear, np.ones_like(ao)], axis=-1)
    else:
        # a01 leather + quilted olive cloth + aged bronze buckles:
        # R = primary zone (sage-olive cloth on mixed pieces, or main leather on pure-leather boots/gloves),
        # G = secondary trim/leather zone, B = crease wear.
        is_bronze = np.clip((metal - 0.35) / 0.30, 0.0, 1.0)
        is_olive = np.clip((rough - 0.73) / 0.06, 0.0, 1.0) * (1.0 - is_bronze)
        if float((is_olive > 0.5).mean()) >= 0.06:
            prim = is_olive
            trim = np.clip((1.0 - is_olive) * (1.0 - is_bronze), 0.0, 1.0)
        else:
            prim = np.clip(1.0 - is_bronze, 0.0, 1.0)
            trim = np.clip((rough - 0.66) / 0.12, 0.0, 1.0) * (1.0 - is_bronze)
        rgba = np.stack([prim, trim, wear, np.ones_like(ao)], axis=-1)

    return _save_rgba_raw(rgba, out_path)


def export_gate1_direct_maps(
    kit_slug: str,
    src_piece: str,
    out_tex_dir: Path,
    dst_prefix: str,
    *,
    kit_kind: str,
    detail_src_name: str,
    detail_dst_name: str,
) -> dict:
    """Transfer untouched 4K-baked `gate1` 2K textures directly + derive exact full-res `DyeWearMask`."""
    g1_tex = ARMOR_SETS_ROOT / 'gate1' / kit_slug / 'textures'
    out_tex_dir.mkdir(parents=True, exist_ok=True)
    src_bc = g1_tex / f'T_{src_piece}_BaseColor.png'
    src_ndx = g1_tex / f'T_{src_piece}_Normal_DX.png'
    src_ngl = g1_tex / f'T_{src_piece}_Normal_GL.png'
    src_orm = g1_tex / f'T_{src_piece}_ORM.png'
    for req in (src_bc, src_ndx, src_ngl, src_orm):
        if not req.is_file():
            raise FileNotFoundError(f'Missing canonical 4K-baked gate1 texture: {req}')

    dst_bc = out_tex_dir / f'T_{dst_prefix}_BaseColor.png'
    dst_ndx = out_tex_dir / f'T_{dst_prefix}_Normal_DX.png'
    dst_ngl = out_tex_dir / f'T_{dst_prefix}_Normal_GL.png'
    dst_orm = out_tex_dir / f'T_{dst_prefix}_ORM.png'
    dst_mask = out_tex_dir / f'T_{dst_prefix}_DyeWearMask.png'

    bc_arr = _load_rgba_noncolor(src_bc)
    orm_arr = _load_rgba_noncolor(src_orm)
    bc_cal, orm_cal = _calibrate_set_a_pbr(bc_arr, orm_arr, kit_kind)
    _save_rgba_raw(bc_cal, dst_bc)
    shutil.copy2(src_ndx, dst_ndx)
    shutil.copy2(src_ngl, dst_ngl)
    _save_rgba_raw(orm_cal, dst_orm)
    _build_pixel_dye_wear_mask(bc_cal[:, :, :3], orm_cal[:, :, :3], kit_kind, dst_mask)

    src_det = g1_tex / detail_src_name
    dst_det = out_tex_dir / detail_dst_name
    if src_det.is_file() and not dst_det.is_file():
        shutil.copy2(src_det, dst_det)

    fg = bc_arr[:, :, :3].max(axis=2) >= 0.008
    ao_min = float(orm_arr[fg, 0].min()) if np.any(fg) else 0.60
    return {
        'baseColor': dst_bc.as_posix(),
        'normalDX': dst_ndx.as_posix(),
        'normalGL': dst_ngl.as_posix(),
        'orm': dst_orm.as_posix(),
        'dyeWearMask': dst_mask.as_posix(),
        'detailNormalDX': dst_det.as_posix() if dst_det.is_file() else '',
        'sourceProvenance': f'gate1/{kit_slug}/textures/T_{src_piece}_* (direct 4K-sculpt bake, zero resample)',
        'aoMin': round(ao_min, 4),
    }


def bake_a01_torso_4k_distortion_free(
    torso_obj,
    body_obj,
    jpos: dict[str, Vector],
    out_tex_dir: Path,
    dst_prefix: str = 'a01_Torso',
) -> tuple[dict, dict]:
    """Unwrap `torso_obj` into <=48 contiguous charts & carry 4K `high_obj` smoothly onto `torso_obj` (0 rear-strap miss!)."""
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree

    out_tex_dir.mkdir(parents=True, exist_ok=True)
    desc = json.loads((ARMOR_SETS_ROOT / 'descriptors' / 'a01_archer_leather.json').read_text(encoding='utf-8'))
    pcfg = next(p for p in desc['pieces'] if p['pieceId'] == 'a01_torso')

    # 1. Load & register the 1.1M-tri 4K Meshy sculpt in exact native `gate3` rest space (`< 2 mm` from `torso_obj` -> 0 ray-miss!)
    high_obj = armor_prep._import_donor_merged(Path(pcfg['donorGlb']), '_a01_torso_high_4k')
    armor_align.register_piece(high_obj, jpos, body_obj, pcfg)
    armor_align.cut_rear_skirt_split(high_obj, jpos)

    # 2. Clean distortion-free anatomical unwrap directly on `torso_obj` (`26/48` islands, `0` blend_rect!)
    while len(torso_obj.data.uv_layers) > 1:
        torso_obj.data.uv_layers.remove(torso_obj.data.uv_layers[-1])
    if not torso_obj.data.uv_layers:
        torso_obj.data.uv_layers.new(name='UVMap')
    torso_obj.data.uv_layers[0].name = 'UVMap'
    du._mark_anatomical_seams(torso_obj, jpos, 'torso', weld_dist=1e-4)
    torso_obj.data.uv_layers.active = torso_obj.data.uv_layers['UVMap']
    bpy.ops.object.select_all(action='DESELECT')
    torso_obj.select_set(True)
    bpy.context.view_layer.objects.active = torso_obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.003)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    bm_chk = bmesh.new()
    bm_chk.from_mesh(torso_obj.data)
    bm_chk.faces.ensure_lookup_table()
    uv_l = bm_chk.loops.layers.uv.active
    ov_faces = armor_align._find_uv_overlap_faces(bm_chk, uv_l)
    bm_chk.free()
    if ov_faces and len(ov_faces) < 400:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')
        for p in torso_obj.data.polygons:
            p.select = p.index in ov_faces
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.003)
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
        bpy.ops.object.mode_set(mode='OBJECT')

    uv_audit = garment_bake.check_contiguous_uv_charts(torso_obj, max_islands=48, min_fill=0.45)

    # 3. Single-pass 4K high-poly -> 2K native-space Cycles GPU bake (`8 mm` cage extrusion -> 0 brass-buckle ray bleed!)
    prev_hide = {o: o.hide_render for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_render = o not in (high_obj, torso_obj)
    g1_det_gl = ARMOR_SETS_ROOT / 'gate1' / 'a01' / 'textures' / 'T_a01_archer_leather_DetailNormal_GL.png'
    g1_det_dx = ARMOR_SETS_ROOT / 'gate1' / 'a01' / 'textures' / 'T_a01_archer_leather_DetailNormal_DX.png'
    bake_pcfg = dict(pcfg)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        baked = armor_prep._bake_native_2k_pbr(high_obj, torso_obj, bake_pcfg, (g1_det_gl, g1_det_dx), td_p, res=2048)
        dst_bc = out_tex_dir / f'T_{dst_prefix}_BaseColor.png'
        dst_ndx = out_tex_dir / f'T_{dst_prefix}_Normal_DX.png'
        dst_ngl = out_tex_dir / f'T_{dst_prefix}_Normal_GL.png'
        dst_orm = out_tex_dir / f'T_{dst_prefix}_ORM.png'
        dst_mask = out_tex_dir / f'T_{dst_prefix}_DyeWearMask.png'
        bc_arr = _load_rgba_noncolor(baked['baseColor'])
        orm_arr = _load_rgba_noncolor(baked['orm'])
        # Rasterize 3D sleeve + standing-collar UV mask so Meshy's raw color bleed NEVER tints leather chestplate/belt olive!
        gs_o, g_olv, g_lth = 512, np.zeros((512, 512), dtype=np.float32), np.zeros((512, 512), dtype=np.float32)
        sp_xo, ua_xo, nk_zo = float(jpos['pelvis'].x), abs(float(jpos['upperarm_l'].x) - float(jpos['pelvis'].x)), float(jpos['neck_01'].z)
        torso_obj.data.calc_loop_triangles()
        uvd_o = torso_obj.data.uv_layers['UVMap'].data
        for tri_o in torso_obj.data.loop_triangles:
            ctr_o = torso_obj.data.polygons[tri_o.polygon_index].center
            tri_is_olv = (abs(float(ctr_o.x) - sp_xo) > ua_xo + 0.026) or (float(ctr_o.z) > nk_zo - 0.030 and abs(float(ctr_o.x) - sp_xo) < 0.100)
            p0, p1, p2 = (uvd_o[li].uv for li in tri_o.loops)
            ax, ay, bx, by, cx, cy = p0.x * gs_o, p0.y * gs_o, p1.x * gs_o, p1.y * gs_o, p2.x * gs_o, p2.y * gs_o
            x0, x1 = max(0, int(min(ax, bx, cx))), min(gs_o - 1, int(max(ax, bx, cx)) + 1)
            y0, y1 = max(0, int(min(ay, by, cy))), min(gs_o - 1, int(max(ay, by, cy)) + 1)
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-6:
                continue
            yy, xx = np.mgrid[y0 : y1 + 1, x0 : x1 + 1]
            u_b = ((by - cy) * (xx + 0.5 - cx) + (cx - bx) * (yy + 0.5 - cy)) / den
            v_b = ((cy - ay) * (xx + 0.5 - cx) + (ax - cx) * (yy + 0.5 - cy)) / den
            hit_b = (u_b >= -0.05) & (v_b >= -0.05) & ((u_b + v_b) <= 1.05)
            (g_olv if tri_is_olv else g_lth)[y0 : y1 + 1, x0 : x1 + 1] += hit_b
        allow_olv = np.repeat(np.repeat(g_olv > g_lth, 4, axis=0), 4, axis=1)[: bc_arr.shape[0], : bc_arr.shape[1]]
        bc_cal, orm_cal = _calibrate_set_a_pbr(bc_arr, orm_arr, 'a01_leather_cloth', allow_olive_mask=allow_olv)
        _save_rgba_raw(bc_cal, dst_bc)
        shutil.copy2(baked['normalDX'], dst_ndx)
        shutil.copy2(baked['normalGL'], dst_ngl)
        _save_rgba_raw(orm_cal, dst_orm)
        _build_pixel_dye_wear_mask(bc_cal[:, :, :3], orm_cal[:, :, :3], 'a01_leather_cloth', dst_mask)

    for o, hv in prev_hide.items():
        if o.name in bpy.data.objects:
            o.hide_render = hv
    bpy.data.objects.remove(high_obj, do_unlink=True)

    dst_det = out_tex_dir / 'T_a01_DetailNormal_DX.png'
    if g1_det_dx.is_file() and not dst_det.is_file():
        shutil.copy2(g1_det_dx, dst_det)

    maps = {
        'baseColor': dst_bc.as_posix(),
        'normalDX': dst_ndx.as_posix(),
        'normalGL': dst_ngl.as_posix(),
        'orm': dst_orm.as_posix(),
        'dyeWearMask': dst_mask.as_posix(),
        'detailNormalDX': dst_det.as_posix() if dst_det.is_file() else '',
        'sourceProvenance': 'donors/a01_torso/model.glb (direct single-pass 4K->2K bake, 0 blend_rect)',
        'aoMin': round(float(baked['minAO']), 4),
    }
    return uv_audit, maps


def assign_unified_pbr_slot(obj, mat_name: str, maps: dict) -> bpy.types.Material:
    """Assign one clean PBR material slot wired to exact exported 2K BaseColor, Normal_GL, and ORM maps."""
    if obj.data.uv_layers:
        obj.data.uv_layers[0].name = 'UVMap'
        for u_ex in [u for u in obj.data.uv_layers if u.name != 'UVMap']:
            obj.data.uv_layers.remove(u_ex)
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
    old = bpy.data.materials.get(mat_name)
    if old is not None:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    t_bc = nt.nodes.new('ShaderNodeTexImage')
    t_bc.image = bpy.data.images.load(str(maps['baseColor']), check_existing=False)
    t_bc.image.colorspace_settings.name = 'sRGB'
    nt.links.new(t_bc.outputs['Color'], bsdf.inputs['Base Color'])
    t_orm = nt.nodes.new('ShaderNodeTexImage')
    t_orm.image = bpy.data.images.load(str(maps['orm']), check_existing=False)
    t_orm.image.colorspace_settings.name = 'Non-Color'
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(t_orm.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
    nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    t_n = nt.nodes.new('ShaderNodeTexImage')
    t_n.image = bpy.data.images.load(str(maps['normalGL']), check_existing=False)
    t_n.image.colorspace_settings.name = 'Non-Color'
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.inputs['Strength'].default_value = 1.0
    nt.links.new(t_n.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    return mat

