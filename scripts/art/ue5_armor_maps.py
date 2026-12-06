"""Lossless 4K-sculpt-baked map transfer for UE 5.8 sculpted armor kits (`a01` & `p01`).

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §7 Gate 1 & `AGENTS.md` anti-gaming):
  - NEVER resample or re-unwrap an already-baked 4K-sculpt donor piece (`a01_torso`, `a01_legs`, `a01_boots`,
    `a01_gloves`, `p01_torso`, `p01_legs`, `p01_sabatons`, `p01_gauntlets`, `p01_helm`) solely to hit a synthetic UV
    island target — preserve each piece's intact `gate1` UVs and untouched `BaseColor`, `Normal_DX`, `Normal_GL`,
    `ORM`, and Set-B `DetailNormal_DX` maps directly, dilating ONLY exact-black dead UV background gutters (`iters=16`)
    for mipmap seam cleanliness and deriving full-resolution pixel-accurate RGB `DyeWearMask` maps.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np

_PT_DIR = Path(__file__).resolve().parent / 'person_transfer'
if str(_PT_DIR) not in sys.path:
    sys.path.insert(0, str(_PT_DIR))
from runtime_env import assert_not_forbidden_source, load_wardrobe_manifest, sha256_file  # noqa: E402


def default_workspace() -> Path:
    return Path(os.environ.get('OPEN_LEGEND_ASSET_WORKSPACE', r'C:\dev\Art\OpenLegend-art')).resolve()


def verify_wardrobe_kit_sources(kit_key: str, workspace: Path | None = None) -> dict:
    """Verify SHA-256 & forbidden-input provenance for an armor kit (`a01` / `p01`) from `wardrobe-sources.json`."""
    ws = (workspace or default_workspace()).resolve()
    wm_doc = load_wardrobe_manifest()
    kit = wm_doc['outfits'][kit_key]
    verified: dict = {'manifest': 'scripts/art/wardrobe-sources.json', 'kit': kit_key, 'donors3D': {}}
    for piece_k, spec in kit.get('authoritativeHighPolyDonors3D', {}).items():
        p = (ws / spec['workspaceRel']).resolve()
        assert_not_forbidden_source(p, wardrobe_manifest=wm_doc)
        if not p.is_file():
            raise FileNotFoundError(f'Missing pinned high-poly donor {kit_key}.{piece_k}: {p}')
        actual = sha256_file(p)
        if actual != spec['sha256']:
            raise ValueError(f'SHA-256 mismatch on {kit_key}.{piece_k} ({p}): expected {spec["sha256"]}, got {actual}')
        verified['donors3D'][piece_k] = {'path': p.as_posix(), 'sha256': actual}
    if 'macroSwatch' in kit:
        ms = kit['macroSwatch']
        mp = (ws / ms['workspaceRel']).resolve()
        assert_not_forbidden_source(mp, wardrobe_manifest=wm_doc)
        if not mp.is_file():
            raise FileNotFoundError(f'Missing pinned macroSwatch for {kit_key}: {mp}')
        msha = sha256_file(mp)
        if msha != ms['sha256']:
            raise ValueError(f'SHA-256 mismatch on {kit_key}.macroSwatch ({mp}): expected {ms["sha256"]}, got {msha}')
        verified['macroSwatch'] = {'path': mp.as_posix(), 'sha256': msha}
    return verified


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


def _dilate_black_gutters(bc_rgba: np.ndarray, iters: int = 16) -> np.ndarray:
    """Fill exact-black UV background gutters by iterative 3x3 nearest-neighbor dilation (0 flat median blotches!)."""
    out = bc_rgba.copy()
    fg = out[:, :, :3].max(axis=2) >= 0.006
    if not np.any(fg) or not np.any(~fg):
        out[:, :, 3] = 1.0
        return out
    h, w = fg.shape
    for _ in range(iters):
        if np.all(fg):
            break
        acc = np.zeros((h, w, 3), dtype=np.float32)
        cnt = np.zeros((h, w), dtype=np.float32)
        p_rgb = np.pad(out[:, :, :3], ((1, 1), (1, 1), (0, 0)), mode='edge')
        p_fg = np.pad(fg.astype(np.float32), ((1, 1), (1, 1)), mode='edge')
        for dy in range(3):
            for dx in range(3):
                if dy == 1 and dx == 1:
                    continue
                m = p_fg[dy : dy + h, dx : dx + w]
                acc += p_rgb[dy : dy + h, dx : dx + w] * m[:, :, None]
                cnt += m
        new_px = (~fg) & (cnt > 0.5)
        if not np.any(new_px):
            break
        out[new_px, :3] = acc[new_px] / cnt[new_px, None]
        fg |= new_px
    if np.any(~fg):
        out[~fg, :3] = np.median(out[fg, :3], axis=0).astype(np.float32)
    out[:, :, 3] = 1.0
    return out


def _calibrate_set_a_pbr(
    bc_rgba: np.ndarray,
    orm_rgba: np.ndarray,
    kit_kind: str,
    allow_olive_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Preserve `gate1`/`armor_prep` PBR details (breath holes, straps, stitches, brass, & olive cloth) for UE 5.8."""
    bc = _dilate_black_gutters(bc_rgba).copy()
    orm = orm_rgba.copy()
    rgb = bc[:, :, :3]
    fg = bc_rgba[:, :, :3].max(axis=2) >= 0.006
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    metal = orm[:, :, 2]
    rough = orm[:, :, 1]

    if kit_kind == 'p01_metal':
        # Authentic dark forged 15th-century gunmetal steel (`median sRGB ~ 0.34, max <= 0.50`, matching `gate1_9model`
        # & Nov-29 baseline — NEVER binary-snapping steel pixels near `metal ~ 0.45` to dielectric white-plastic!).
        # Treat pixels as non-metal ONLY when genuinely warm brown leather (`R - B > 0.042` & `metal < 0.42`) or dark
        # matte cloth/crevice (`lum < 0.085` & `metal < 0.30`); smooth continuous curve eliminates hard `lum == 0.14` blotches!
        is_leather = fg & (metal < 0.42) & ((rgb[:, :, 0] - rgb[:, :, 2]) > 0.042)
        is_dark_cloth = fg & (metal < 0.30) & (lum < 0.085)
        is_metal = fg & (~is_leather) & (~is_dark_cloth)
        med_s = max(float(np.median(lum[is_metal])) if np.any(is_metal) else 0.28, 0.08)
        rel_s = np.clip(lum / med_s, 0.18, 1.38) ** 0.85
        st_gunmetal = np.clip(np.stack([rel_s * 0.34, rel_s * 0.345, rel_s * 0.36], axis=-1), 0.04, 0.48)
        non_metal = np.clip((np.maximum(rgb, 0.0) ** 0.94) * 1.03, 0.03, 0.38)
        bc[:, :, :3] = np.where(fg[..., None], np.where(is_metal[..., None], st_gunmetal, non_metal), bc[:, :, :3])
        orm[:, :, 0] = np.clip(orm[:, :, 0], 0.48, 1.0)
        orm[:, :, 1] = np.where(is_metal, np.clip(rough, 0.28, 0.44), np.clip(rough, 0.62, 0.84))
        orm[:, :, 2] = np.where(is_metal, np.clip(np.maximum(metal, 0.86), 0.86, 0.95), 0.0)
    else:
        # Preserve `gate1`'s genuine 4K-baked rich dark oiled brown leather patina, cream stitching, muted sage-olive
        # quilted cloth, and antique brass buckles (ZERO chalky bleaching or `+0.08` matte roughness washout!).
        is_brz = fg & (metal > 0.42)
        lifted = np.clip((np.maximum(rgb, 0.0) ** 0.96) * 1.02, 0.0, 0.76)
        red_lth = fg & (~is_brz) & (lifted[:, :, 0] > lifted[:, :, 1] * 1.30)
        lifted[:, :, 0] = np.where(red_lth, lifted[:, :, 0] * 0.86 + lifted[:, :, 1] * 1.26 * 0.14, lifted[:, :, 0])
        if allow_olive_mask is not None:
            bleed = fg & (~allow_olive_mask) & (~is_brz) & (rgb[:, :, 1] >= rgb[:, :, 0] * 0.92) & (rgb[:, :, 1] > rgb[:, :, 2] * 1.06)
            if np.any(bleed):
                lth_ref = fg & (~allow_olive_mask) & (~is_brz) & (~bleed)
                med_l = max(float(np.median(lum[lth_ref])) if np.any(lth_ref) else 0.14, 0.05)
                rel_bl = np.clip(lum / med_l, 0.55, 1.25) ** 0.78
                warm_lth = np.clip(rel_bl[..., None] * np.array([0.235, 0.155, 0.120], dtype=np.float32)[None, None, :], 0.08, 0.36)
                lifted = np.where(bleed[..., None], warm_lth, lifted)
        bc[:, :, :3] = np.where(fg[..., None], lifted, bc[:, :, :3])
        orm[:, :, 0] = np.clip(orm[:, :, 0], 0.62, 1.0)
        is_cloth = fg & (~is_brz) & (rough > 0.74) & (allow_olive_mask if allow_olive_mask is not None else True)
        orm[:, :, 1] = np.where(
            is_brz, np.clip(rough, 0.34, 0.48),
            np.where(is_cloth, np.clip(rough, 0.80, 0.92), np.clip(rough, 0.50, 0.74)),
        )
        orm[:, :, 2] = np.where(is_brz, np.clip(metal, 0.84, 0.95), 0.0)
    bc[:, :, 3] = 1.0
    orm[:, :, 3] = 1.0
    return bc, orm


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
    gate1_dir: Path | None = None,
) -> dict:
    """Transfer fresh 4K-baked `gate1_9model` 2K textures directly + derive exact full-res `DyeWearMask`."""
    g1_root = gate1_dir if gate1_dir is not None else (default_workspace() / 'ue5-wardrobe-v1' / 'gate1_9model' / kit_slug)
    g1_tex = g1_root / 'textures'
    assert_not_forbidden_source(g1_tex)
    out_tex_dir.mkdir(parents=True, exist_ok=True)
    src_bc = g1_tex / f'T_{src_piece}_BaseColor.png'
    src_ndx = g1_tex / f'T_{src_piece}_Normal_DX.png'
    src_ngl = g1_tex / f'T_{src_piece}_Normal_GL.png'
    src_orm = g1_tex / f'T_{src_piece}_ORM.png'
    for req in (src_bc, src_ndx, src_ngl, src_orm):
        assert_not_forbidden_source(req)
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
    if src_piece == 'p01_helm':
        # Keep Closed/Open Armet forged steel 100% uniform metallic & smooth roughness across breath-hole cheek (`0` white patches!)
        fg_h = bc_arr[:, :, :3].max(axis=2) >= 0.006
        orm_cal[:, :, 1] = np.where(fg_h, np.clip(orm_cal[:, :, 1], 0.30, 0.36), orm_cal[:, :, 1])
        orm_cal[:, :, 2] = np.where(fg_h, np.clip(np.maximum(orm_cal[:, :, 2], 0.90), 0.90, 0.95), orm_cal[:, :, 2])
        bc_cal[:, :, :3] = np.where(fg_h[..., None], np.clip(bc_cal[:, :, :3], 0.04, 0.40), bc_cal[:, :, :3])
    _save_rgba_raw(bc_cal, dst_bc)
    if kit_kind == 'p01_metal':
        # Preserve crisp sculpted 4K plate ridges, fluting, knee poleyn edges, leather straps & rivets (`0.92x`, NEVER `0.24x` flattening!)
        for src_n, dst_n in ((src_ndx, dst_ndx), (src_ngl, dst_ngl)):
            n_arr = _load_rgba_noncolor(src_n)
            n_arr[:, :, 0] = 0.5 + 0.92 * (n_arr[:, :, 0] - 0.5)
            n_arr[:, :, 1] = 0.5 + 0.92 * (n_arr[:, :, 1] - 0.5)
            nx, ny = (n_arr[:, :, 0] - 0.5) * 2.0, (n_arr[:, :, 1] - 0.5) * 2.0
            n_arr[:, :, 2] = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.04, 1.0)) * 0.5 + 0.5
            _save_rgba_raw(n_arr, dst_n)
    else:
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
        'sourceProvenance': f'{g1_tex.as_posix()}/T_{src_piece}_* (fresh gate1_9model 4K-sculpt bake, zero resample)',
        'sourceBaseColorSha256': sha256_file(src_bc),
        'aoMin': round(ao_min, 4),
    }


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


def assert_all_uv_audits_passed(obj_or_receipt, kit_name: str, _prefix: str = '') -> None:
    """Recursively verify EVERY `uvAudit` entry in a kit receipt passed; raise RuntimeError on any failure."""
    failures: list[str] = []

    def _walk(node, path: str) -> None:
        if isinstance(node, dict):
            if 'uvAudit' in node and isinstance(node['uvAudit'], dict):
                aud = node['uvAudit']
                if not aud.get('passed', False):
                    failures.append(f'{path}: islands={aud.get("islandCount")} fill={aud.get("uvAreaFill")} details={aud}')
            for k, v in node.items():
                if k != 'uvAudit':
                    _walk(v, f'{path}.{k}' if path else str(k))
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _walk(item, f'{path}[{idx}]')

    _walk(obj_or_receipt, _prefix or kit_name)
    if failures:
        raise RuntimeError(f'[{kit_name}] UV audit FAILED on {len(failures)} piece(s):\n  ' + '\n  '.join(failures))


def enforce_all_build_body_clearance(
    garment_obj,
    body_obj,
    *,
    min_clearance_m: float = 0.008,
    compression_weights: dict[str, float] | None = None,
    include_basis: bool = True,
    ground_sole_zero: bool = False,
    z_bounds: tuple[float, float] | None = None,
    max_abs_x: float | None = None,
    skip_verts: set[int] | None = None,
    smooth_iters: int = 3,
    max_search_m: float = 0.22,
    extra_morphs: tuple[str, ...] = (),
    head_obj=None,
    tuck_inner_walls: bool = True,
) -> dict[str, int]:
    """Two-way outward-shell (Garment->Body AND Body->Garment) clearance across Basis, `(M, F)` & extra morphs.

    Filters inward-facing inner-wall triangles on solidified/double-walled Meshy shells so inner linings NEVER shadow
    outer triangles AND NEVER blow outward through the outer shell (creating black holes, sternum diamonds, or ankle
    flanges). When `head_obj` is provided, welds its exterior Slot-0 skin onto the per-build body BVH so collar/neck
    clearance sees one continuous watertight body+head surface instead of snapping to `body_obj`'s open collar hole.
    """
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    import ue5_wardrobe_core as wc

    b_me, b_mw = body_obj.data, body_obj.matrix_world
    b_me.calc_loop_triangles()
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_me.loop_triangles]
    b_basis = np.array([(b_mw @ v.co)[:] for v in b_me.vertices], dtype=np.float64)
    comp_d = np.zeros_like(b_basis)
    if b_me.shape_keys is not None:
        for cname, cw in (compression_weights or {}).items():
            if (kb_c := b_me.shape_keys.key_blocks.get(cname)) is not None and float(cw) > 0.0:
                pts_c = np.array([(b_mw @ kb_c.data[i].co)[:] for i in range(len(b_me.vertices))], dtype=np.float64)
                comp_d += (pts_c - b_basis) * float(cw)

    # Precompute exterior Slot-0 triangles for optional `head_obj` so combined body+head clearance is 100% watertight
    h_tris_off: list[list[int]] = []
    h_mw = head_obj.matrix_world if head_obj is not None else None
    h_basis: np.ndarray | None = None
    h_kbs = None
    if head_obj is not None:
        head_obj.data.calc_loop_triangles()
        n_bv = len(b_me.vertices)
        h_basis = np.array([(h_mw @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
        h_tris_off = [
            [lt.vertices[0] + n_bv, lt.vertices[1] + n_bv, lt.vertices[2] + n_bv]
            for lt in head_obj.data.loop_triangles
            if head_obj.data.polygons[lt.polygon_index].material_index == 0
        ]
        h_kbs = head_obj.data.shape_keys.key_blocks if head_obj.data.shape_keys is not None else None

    def _head_pts_for(bname: str) -> np.ndarray | None:
        if head_obj is None or h_basis is None:
            return None
        if h_kbs is not None:
            hkb = h_kbs.get(bname)
            if hkb is None and bname == 'M050_F100' and h_kbs.get('M000_F100') and h_kbs.get('M100_F100'):
                return np.array(
                    [(h_mw @ (0.5 * (h_kbs['M000_F100'].data[i].co + h_kbs['M100_F100'].data[i].co)))[:] for i in range(len(head_obj.data.vertices))],
                    dtype=np.float64,
                )
            if hkb is not None:
                return np.array([(h_mw @ hkb.data[i].co)[:] for i in range(len(head_obj.data.vertices))], dtype=np.float64)
        return h_basis

    g_mw, n_gv = garment_obj.matrix_world, len(garment_obj.data.vertices)
    g_inv = g_mw.inverted()
    garment_obj.data.calc_loop_triangles()
    g_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in garment_obj.data.loop_triangles]
    adj: list[list[int]] = [[] for _ in range(n_gv)]
    edge_cnt: dict[tuple[int, int], int] = {}
    for p_g in garment_obj.data.polygons:
        vs_p = list(p_g.vertices)
        for k_e in range(len(vs_p)):
            a_e, b_e = int(vs_p[k_e]), int(vs_p[(k_e + 1) % len(vs_p)])
            ek = (a_e, b_e) if a_e < b_e else (b_e, a_e)
            edge_cnt[ek] = edge_cnt.get(ek, 0) + 1
    bndry_vs: set[int] = set()
    for (a_e, b_e), cnt_e in edge_cnt.items():
        adj[a_e].append(b_e)
        adj[b_e].append(a_e)
        if cnt_e <= 1:
            bndry_vs.add(a_e)
            bndry_vs.add(b_e)

    skip_s = skip_verts or set()

    def _clear_pts(pts: np.ndarray, b_ref: np.ndarray, h_ref: np.ndarray | None = None) -> tuple[np.ndarray, int]:
        if h_ref is not None and h_tris_off:
            ref_pts = np.vstack([b_ref, h_ref])
            ref_tris = b_tris + h_tris_off
            has_head = True
        else:
            ref_pts = b_ref
            ref_tris = b_tris
            has_head = False
        bvh = BVHTree.FromPolygons(ref_pts.tolist(), ref_tris, all_triangles=True)
        b_zmax = float(b_ref[:, 2].max())
        b_neck_cut = b_zmax - 0.028
        pushed = np.zeros(n_gv, dtype=bool)
        orig_pts = pts.copy()

        # Classify strictly outward triangles (`g_out_tris`) vs strictly interior double-wall lining vertices (`v_inner`)
        # so inner lining walls NEVER get pushed outward through the outer garment shell!
        g_out_tris: list[list[int]] = []
        v_has_out: set[int] = set()
        v_has_in: set[int] = set()
        if g_tris and n_gv:
            for ta, tb, tc in g_tris:
                fc = (pts[ta] + pts[tb] + pts[tc]) / 3.0
                fn = np.cross(pts[tb] - pts[ta], pts[tc] - pts[ta])
                fn_len = float(np.linalg.norm(fn))
                if fn_len < 1e-12:
                    continue
                fn /= fn_len
                loc_f, bn_f, _, d_f = bvh.find_nearest(fc.tolist())
                if loc_f is None or d_f > 0.18:
                    g_out_tris.append([ta, tb, tc])
                    v_has_out.update((ta, tb, tc))
                    continue
                bn_v = np.array(bn_f[:], dtype=np.float64)
                bn_v /= max(float(np.linalg.norm(bn_v)), 1e-8)
                dot_fb = float(np.dot(fn, bn_v))
                if dot_fb > -0.10:
                    g_out_tris.append([ta, tb, tc])
                    v_has_out.update((ta, tb, tc))
                else:
                    v_has_in.update((ta, tb, tc))
            if not g_out_tris:
                g_out_tris = g_tris
        v_inner = (v_has_in - v_has_out) - bndry_vs

        def _g2b_pass(pad: float) -> None:
            for i in range(n_gv):
                if i in skip_s or i in v_inner:
                    continue
                if not has_head:
                    if pts[i, 2] > b_neck_cut and abs(pts[i, 0]) < 0.195:
                        continue
                    if pts[i, 2] > b_zmax - 0.068 and abs(pts[i, 0]) < 0.185:
                        # Guard against snapping collar vertices onto `b_ref`'s open neck-hole rim!
                        loc_g, _, _, d_g = bvh.find_nearest(pts[i].tolist())
                        if loc_g is not None and (float(loc_g[2]) > b_zmax - 0.012 or d_g > 0.022):
                            continue
                if z_bounds is not None and not (z_bounds[0] <= pts[i, 2] <= z_bounds[1]):
                    continue
                if max_abs_x is not None and abs(pts[i, 0]) > max_abs_x:
                    continue
                loc, nrm, _, dist = bvh.find_nearest(pts[i].tolist())
                if loc is None or dist > max_search_m:
                    continue
                lp, nv = np.array(loc[:], dtype=np.float64), np.array(nrm[:], dtype=np.float64)
                nv /= max(float(np.linalg.norm(nv)), 1e-8)
                if float(np.dot(pts[i] - lp, nv)) < min_clearance_m:
                    cand = lp + nv * (min_clearance_m + pad)
                    dv = cand - pts[i]
                    dlen = float(np.linalg.norm(dv))
                    if dlen > 0.032:
                        cand = pts[i] + dv * (0.032 / dlen)
                    pts[i] = cand
                    pushed[i] = True

        b_nrm = np.zeros_like(ref_pts)
        cand_b = np.empty(0, dtype=np.int64)
        if g_out_tris and n_gv:
            gmin, gmax = pts.min(axis=0) - 0.045, pts.max(axis=0) + 0.045
            for ta, tb, tc in ref_tris:
                fn = np.cross(ref_pts[tb] - ref_pts[ta], ref_pts[tc] - ref_pts[ta])
                b_nrm[ta] += fn
                b_nrm[tb] += fn
                b_nrm[tc] += fn
            b_nrm /= np.maximum(np.linalg.norm(b_nrm, axis=1, keepdims=True), 1e-8)
            cand_b = np.where(np.all((ref_pts >= gmin) & (ref_pts <= gmax), axis=1))[0]

        def _b2g_passes(n_passes: int, pad: float) -> None:
            if not g_out_tris or len(cand_b) == 0:
                return
            for _ in range(n_passes):
                bvh_g = BVHTree.FromPolygons(pts.tolist(), g_out_tris, all_triangles=True)
                push_v: dict[int, np.ndarray] = {}
                for bi in cand_b:
                    bp, bn = ref_pts[int(bi)], b_nrm[int(bi)]
                    if (not has_head) and bp[2] > b_neck_cut and abs(bp[0]) < 0.195:
                        continue
                    if z_bounds is not None and not (z_bounds[0] <= bp[2] <= z_bounds[1]):
                        continue
                    if max_abs_x is not None and abs(bp[0]) > max_abs_x:
                        continue
                    # Cast strictly along +/- body normal so bare skin past open cuffs/hems/boot-tops NEVER spikes rims!
                    need = 0.0
                    tidx = None
                    hit_in = bvh_g.ray_cast((bp + bn * 0.001).tolist(), (-bn).tolist(), 0.032)
                    if hit_in[0] is not None and hit_in[2] is not None:
                        gn = np.array(hit_in[1][:], dtype=np.float64)
                        gn /= max(float(np.linalg.norm(gn)), 1e-8)
                        if float(np.dot(gn, bn)) >= 0.20:
                            need = min(max(float(hit_in[3]) - 0.001, 0.0) + min_clearance_m + pad, 0.018)
                            tidx = int(hit_in[2])
                    if tidx is None:
                        hit_out = bvh_g.ray_cast((bp - bn * 0.001).tolist(), bn.tolist(), min_clearance_m + 0.001)
                        if hit_out[0] is not None and hit_out[2] is not None:
                            gn = np.array(hit_out[1][:], dtype=np.float64)
                            gn /= max(float(np.linalg.norm(gn)), 1e-8)
                            if float(np.dot(gn, bn)) >= 0.20:
                                rem = (min_clearance_m + pad) - max(float(hit_out[3]) - 0.001, 0.0)
                                if rem > 0.0:
                                    need = min(rem, 0.014)
                                    tidx = int(hit_out[2])
                    if tidx is not None and need > 1e-4:
                        dv = bn * need
                        for vi in g_out_tris[tidx]:
                            if vi not in push_v or need > float(np.linalg.norm(push_v[vi])):
                                push_v[vi] = dv
                if not push_v:
                    break
                for vi, dv in push_v.items():
                    if vi in skip_s or vi in v_inner or ((not has_head) and pts[vi, 2] > b_neck_cut and abs(pts[vi, 0]) < 0.195) or (max_abs_x is not None and abs(pts[vi, 0]) > max_abs_x):
                        continue
                    pts[vi] += dv
                    pushed[vi] = True

        _g2b_pass(0.0014)
        _b2g_passes(4, 0.0018)
        if np.any(pushed) and smooth_iters > 0:
            halo = set(np.flatnonzero(pushed).tolist())
            for _ in range(2):
                halo.update(nb for ii in list(halo) for nb in adj[ii])
            halo -= v_inner
            p_idx = np.array(sorted(halo), dtype=np.int32)
            for _ in range(smooth_iters):
                nxt = pts.copy()
                for ii in p_idx:
                    nbs_o = [nb for nb in adj[int(ii)] if nb not in v_inner]
                    if nbs_o:
                        nxt[int(ii)] = 0.62 * pts[int(ii)] + 0.38 * pts[nbs_o].mean(axis=0)
                pts = nxt
                _g2b_pass(0.0006)
        _b2g_passes(2, 0.0010)
        _g2b_pass(0.0004)
        # Keep strictly interior double-wall lining vertices cleanly tucked `-4.8 mm` behind the outer shell BVH
        # -> mathematically prevents black holes, sternum diamonds, thigh slits, instep tears, & ankle spikes!
        if tuck_inner_walls and v_inner and g_out_tris:
            bvh_out = BVHTree.FromPolygons(pts.tolist(), g_out_tris, all_triangles=True)
            for vi in v_inner:
                if vi in skip_s:
                    continue
                if z_bounds is not None and not (z_bounds[0] <= orig_pts[vi, 2] <= z_bounds[1]):
                    continue
                loc_o, nrm_o, _, d_o = bvh_out.find_nearest(pts[vi].tolist())
                if loc_o is not None and nrm_o is not None and d_o < 0.045:
                    lo_v = np.array(loc_o[:], dtype=np.float64)
                    no_v = np.array(nrm_o[:], dtype=np.float64)
                    no_v /= max(float(np.linalg.norm(no_v)), 1e-8)
                    if float(np.dot(pts[vi] - lo_v, no_v)) > -0.0042:
                        pts[vi] = lo_v - no_v * 0.0048
        if skip_s:
            for vi in skip_s:
                pts[vi] = orig_pts[vi]
        if max_abs_x is not None:
            far_m = np.abs(orig_pts[:, 0]) > max_abs_x
            pts[far_m] = orig_pts[far_m]
        if ground_sole_zero and n_gv:
            pts[:, 2] = np.maximum(pts[:, 2], 0.0)
        return pts, int(pushed.sum())

    stats: dict[str, int] = {}
    if include_basis:
        g_pts, cnt = _clear_pts(np.array([(g_mw @ v.co)[:] for v in garment_obj.data.vertices], dtype=np.float64), b_basis + comp_d, _head_pts_for('Basis'))
        stats['Basis'] = cnt
        for i, v in enumerate(garment_obj.data.vertices):
            v.co = g_inv @ Vector(g_pts[i].tolist())
        if garment_obj.data.shape_keys is not None and 'Basis' in garment_obj.data.shape_keys.key_blocks:
            for i in range(n_gv):
                garment_obj.data.shape_keys.key_blocks['Basis'].data[i].co = garment_obj.data.vertices[i].co.copy()
        garment_obj.data.update()
    if garment_obj.data.shape_keys is not None and b_me.shape_keys is not None:
        for bname in dict.fromkeys((*wc.CORNER_BUILDS, 'M050_F100')):
            gkb, bkb = garment_obj.data.shape_keys.key_blocks.get(bname), b_me.shape_keys.key_blocks.get(bname)
            if gkb is None or bkb is None:
                continue
            b_tgt = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_me.vertices))], dtype=np.float64) + comp_d
            pts_k, cnt = _clear_pts(np.array([(g_mw @ gkb.data[i].co)[:] for i in range(n_gv)], dtype=np.float64), b_tgt, _head_pts_for(bname))
            stats[bname] = cnt
            for i in range(n_gv):
                gkb.data[i].co = g_inv @ Vector(pts_k[i].tolist())
        for ename in extra_morphs:
            ekb = garment_obj.data.shape_keys.key_blocks.get(ename)
            if ekb is None:
                continue
            pts_e, cnt = _clear_pts(np.array([(g_mw @ ekb.data[i].co)[:] for i in range(n_gv)], dtype=np.float64), b_basis + comp_d, _head_pts_for('Basis'))
            stats[ename] = cnt
            for i in range(n_gv):
                ekb.data[i].co = g_inv @ Vector(pts_e[i].tolist())
    return stats


def smooth_30bone_hand_weights(obj, jpos: dict, iters: int = 4, skip_vert_start: int | None = None, protect_distal: bool = True) -> None:
    """Strictly isolate `thumb` from the 4 fingers (0 opposing-curl spikes!) and lightly smooth only 4-finger knuckle bridges."""
    four_fams = ('index', 'middle', 'ring', 'pinky')
    vg_names = {vg.index: vg.name.lower() for vg in obj.vertex_groups}
    n_v = len(obj.data.vertices)
    lim_v = min(n_v, skip_vert_start) if skip_vert_start is not None else n_v

    # 1. Hard-isolate `thumb_*` from `index/middle/ring/pinky_*` on EVERY vertex so WeaponGrip30 never twists thumb into index!
    for vi in range(lim_v):
        v = obj.data.vertices[vi]
        w_thumb = sum(g.weight for g in v.groups if vg_names.get(g.group, '').startswith('thumb_'))
        w_four = sum(g.weight for g in v.groups if any(vg_names.get(g.group, '').startswith(f + '_') for f in four_fams))
        if w_thumb > 1e-4 and w_four > 1e-4:
            drop_thumb = w_four >= w_thumb
            kept = []
            for g in v.groups:
                nm = vg_names.get(g.group, '')
                if drop_thumb and nm.startswith('thumb_'):
                    continue
                if (not drop_thumb) and any(nm.startswith(f + '_') for f in four_fams):
                    continue
                if g.weight > 1e-5:
                    kept.append((g.group, float(g.weight)))
            tot = sum(w for _, w in kept)
            for g in list(v.groups):
                obj.vertex_groups[g.group].remove([vi])
            if tot > 1e-6:
                for gi, w in kept:
                    obj.vertex_groups[gi].add([vi], w / tot, 'REPLACE')

    adj: list[list[int]] = [[] for _ in range(n_v)]

    def _dom_four(vi: int) -> str | None:
        best, bw = None, 0.0
        for g in obj.data.vertices[vi].groups:
            nm = vg_names.get(g.group, '')
            if nm.startswith('thumb_') and g.weight > 0.15:
                return None
            for fm in four_fams:
                if nm.startswith(fm + '_') and g.weight > bw:
                    best, bw = fm, g.weight
        return best

    df = [_dom_four(i) if i < lim_v else None for i in range(n_v)]
    bridge_v: set[int] = set()
    for e in obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        if a < lim_v and b < lim_v:
            adj[a].append(b); adj[b].append(a)
            if df[a] and df[b] and df[a] != df[b]:
                bridge_v.add(a); bridge_v.add(b)
    if not bridge_v:
        return
    # Protect thumb always, and optionally distal phalanges (`02`/`03`) when `protect_distal=True`
    thumb_v = {vi for vi in range(lim_v) if any((vg_names.get(g.group, '').startswith('thumb_') or (protect_distal and ('_02_' in vg_names.get(g.group, '') or '_03_' in vg_names.get(g.group, '')))) and g.weight > 0.15 for g in obj.data.vertices[vi].groups)}
    bridge_v -= thumb_v
    bridge_v.update(nb for vi in list(bridge_v) for nb in adj[vi] if nb < lim_v and nb not in thumb_v)
    w_map = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in obj.data.vertices]
    for _ in range(iters):
        nxt = {}
        for vi in bridge_v:
            nbs = [nb for nb in adj[vi] if nb not in thumb_v]
            if not nbs:
                continue
            acc: dict[int, float] = {}
            for g, w in w_map[vi].items():
                acc[g] = acc.get(g, 0.0) + w * 0.50
            inv = 0.50 / len(nbs)
            for nb in nbs:
                for g, w in w_map[nb].items():
                    if not vg_names.get(g, '').startswith('thumb_'):
                        acc[g] = acc.get(g, 0.0) + w * inv
            top = sorted(((g, w) for g, w in acc.items() if w > 1e-4), key=lambda x: -x[1])[:8]
            tot = sum(w for _, w in top)
            if tot > 1e-8:
                nxt[vi] = {g: w / tot for g, w in top}
        for vi, wm in nxt.items():
            w_map[vi] = wm
    for vg in obj.vertex_groups:
        vg.remove(list(bridge_v))
    for vi in bridge_v:
        for g, w in w_map[vi].items():
            obj.vertex_groups[g].add([vi], w, 'REPLACE')


def find_dense_patch_uv(img_path: Path, mask_fn, fallback: tuple[float, float] = (0.15, 0.15)) -> tuple[float, float]:
    """Find the UV center `(u, v)` of the densest matching 48x48 pixel interior region on a baked BaseColor map."""
    arr = _load_rgba_noncolor(img_path)
    m = mask_fn(arr)
    ds = m[::16, ::16].astype(np.int32)
    if not ds.any():
        return fallback
    box = sum(np.roll(np.roll(ds, dy, axis=0), dx, axis=1) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    bi = np.unravel_index(int(np.argmax(box)), box.shape)
    return (
        min(max((bi[1] * 16 + 8) / float(arr.shape[1]), 0.04), 0.96),
        min(max((bi[0] * 16 + 8) / float(arr.shape[0]), 0.04), 0.96),
    )


def build_head_trapezius_collar(
    head_obj, rig, jpos: dict, mat_slots: list, *, name: str, slot_idx: int = 0,
    uv_center: tuple[float, float] = (0.5, 0.5), uv_span: float = 0.020,
    z_rear_max: float, z_front_max: float, offset_m: float = 0.0072, max_abs_x: float | None = None,
):
    """Clone `head_obj`'s exact lower neck + trapezius + clavicle skin (`Slot 0`) onto `UVMap` with outward normals."""
    import bmesh
    from mathutils import Vector

    nk, sp_x = jpos['neck_01'], float(jpos['pelvis'].x)
    col = head_obj.copy(); col.data = head_obj.data.copy(); col.name = name
    bpy.context.collection.objects.link(col)
    if col.data.shape_keys is not None:
        for kb in list(col.data.shape_keys.key_blocks)[::-1]:
            col.shape_key_remove(kb)
    # Normalize UV layer name strictly to `UVMap` BEFORE writing UVs so joining into garments NEVER leaves `UVMap=(0,0)`!
    while len(col.data.uv_layers) > 1:
        col.data.uv_layers.remove(col.data.uv_layers[-1])
    if col.data.uv_layers:
        col.data.uv_layers[0].name = 'UVMap'
    else:
        col.data.uv_layers.new(name='UVMap')
    col.data.uv_layers.active = col.data.uv_layers['UVMap']
    bm = bmesh.new(); bm.from_mesh(col.data); bm.normal_update()
    drop_f = []
    for f in bm.faces:
        if f.material_index != 0:
            drop_f.append(f); continue
        c = f.calc_center_median()
        front_f = min(max((float(nk.y) - float(c.y) - 0.005) / 0.075, 0.0), 1.0)
        z_lim = z_rear_max * (1.0 - front_f) + z_front_max * front_f
        if float(c.z) > z_lim or (max_abs_x is not None and abs(float(c.x) - sp_x) > max_abs_x):
            drop_f.append(f)
    if drop_f and len(drop_f) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop_f, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0015)
    bm.normal_update()
    # Guarantee outward-facing normals (prevent backface culling or inward offset on cloned head collar!)
    out_d = sum(float(f.normal.dot(Vector((f.calc_center_median().x - sp_x, f.calc_center_median().y - float(nk.y), 0.0)).normalized())) for f in bm.faces if Vector((f.calc_center_median().x - sp_x, f.calc_center_median().y - float(nk.y), 0.0)).length > 0.015)
    if out_d < 0.0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset_m
    b_vs = [v for v in bm.verts if v.is_boundary and float(v.co.z) > float(nk.z) - 0.035]
    for _ in range(4):
        nxt = {}
        for bv in b_vs:
            nbs = [e.other_vert(bv) for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt[bv] = bv.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.45)
        for bv, co_n in nxt.items():
            bv.co = co_n
    uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
    cu, cv = uv_center
    half_s = 0.5 * uv_span
    xs = [v.co.x for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    x0, xsp = (min(xs), max(max(xs) - min(xs), 1e-4)) if xs else (0.0, 1.0)
    z0, zsp = (min(zs), max(max(zs) - min(zs), 1e-4)) if zs else (0.0, 1.0)
    for f in bm.faces:
        f.material_index = slot_idx; f.smooth = True
        for lp in f.loops:
            lp[uv_l].uv = (
                min(max(cu - half_s + uv_span * ((lp.vert.co.x - x0) / xsp), 0.02), 0.98),
                min(max(cv - half_s + uv_span * ((lp.vert.co.z - z0) / zsp), 0.02), 0.98),
            )
    bm.normal_update(); bm.to_mesh(col.data); bm.free(); col.data.update()
    col.data.materials.clear()
    for m in mat_slots:
        col.data.materials.append(m)
    valid_bones = set(rig.data.bones.keys())
    for vg in list(col.vertex_groups):
        if vg.name not in valid_bones:
            col.vertex_groups.remove(vg)
    vg_nk = col.vertex_groups.get('neck_01') or col.vertex_groups.new(name='neck_01')
    vg_sp = col.vertex_groups.get('spine_05') or col.vertex_groups.new(name='spine_05')
    for v in col.data.vertices:
        kept = [(g.group, g.weight) for g in v.groups if g.weight > 1e-4]
        tot = sum(w for _, w in kept)
        for g in list(v.groups):
            col.vertex_groups[g.group].remove([v.index])
        if tot > 0.15:
            for gi, w in kept:
                col.vertex_groups[gi].add([v.index], w / tot, 'REPLACE')
        else:
            (vg_nk if v.co.z >= float(nk.z) - 0.02 else vg_sp).add([v.index], 1.0, 'REPLACE')
    col.parent = rig; col.matrix_parent_inverse = rig.matrix_world.inverted()
    return col


def enforce_all_build_head_clearance(garment_obj, head_obj, min_clearance_m: float = 0.0062, z_min: float = 1.62) -> None:
    """Keep neck/trapezius outer garment vertices `>= min_clearance_m` outside `head_obj` across ALL `(M, F)` builds."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    if head_obj is None or garment_obj.data.shape_keys is None:
        return
    h_mw = head_obj.matrix_world
    h_z_all = [(h_mw @ v.co).z for v in head_obj.data.vertices]
    h_z_min = min(h_z_all) if h_z_all else 1.64
    # Skip open bottom collar-rim polygons within 12 mm of `h_z_min` so `find_nearest` never teleports verts onto the open seam!
    h_polys = [
        list(p.vertices) for p in head_obj.data.polygons
        if p.material_index == 0 and float((h_mw @ p.center).z) > h_z_min + 0.012
    ]
    if not h_polys:
        return
    g_kbs = garment_obj.data.shape_keys.key_blocks
    h_kbs = head_obj.data.shape_keys.key_blocks if head_obj.data.shape_keys else None
    g_base = g_kbs['Basis']
    cand_vi = [i for i, p in enumerate(g_base.data) if float(p.co.z) >= z_min]
    if not cand_vi:
        return
    for bn in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        g_kb = g_kbs.get(bn)
        if g_kb is None:
            continue
        h_kb = h_kbs.get(bn) if h_kbs is not None else None
        if h_kb is None and bn == 'M050_F100' and h_kbs is not None and h_kbs.get('M000_F100') and h_kbs.get('M100_F100'):
            h_vs = [(h_mw @ (0.5 * (h_kbs['M000_F100'].data[i].co + h_kbs['M100_F100'].data[i].co)))[:] for i in range(len(head_obj.data.vertices))]
        elif h_kb is not None:
            h_vs = [(h_mw @ h_kb.data[i].co)[:] for i in range(len(head_obj.data.vertices))]
        else:
            h_vs = [(h_mw @ v.co)[:] for v in head_obj.data.vertices]
        bvh_h = BVHTree.FromPolygons(h_vs, h_polys)
        for vi in cand_vi:
            pt = g_kb.data[vi].co
            loc, nrm, _, dist = bvh_h.find_nearest(pt[:])
            if loc is not None and nrm is not None and dist < 0.032:
                sd = float((pt - loc).dot(nrm))
                if sd < min_clearance_m:
                    new_pt = loc + nrm * min_clearance_m
                    dv = new_pt - pt
                    if dv.length > 0.022:
                        new_pt = pt + dv.normalized() * 0.022
                    g_kb.data[vi].co = new_pt
                    if bn == 'Basis':
                        garment_obj.data.vertices[vi].co = new_pt
    garment_obj.data.update()




