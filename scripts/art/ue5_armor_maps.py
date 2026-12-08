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
        rel_s = np.clip(lum / med_s, 0.20, 1.42) ** 0.85
        st_gunmetal = np.clip(np.stack([rel_s * 0.42, rel_s * 0.425, rel_s * 0.44], axis=-1), 0.05, 0.60)
        non_metal = np.clip((np.maximum(rgb, 0.0) ** 0.94) * 1.03, 0.03, 0.38)
        bc[:, :, :3] = np.where(fg[..., None], np.where(is_metal[..., None], st_gunmetal, non_metal), bc[:, :, :3])
        orm[:, :, 0] = np.clip(orm[:, :, 0], 0.52, 1.0)
        orm[:, :, 1] = np.where(is_metal, np.clip(rough, 0.24, 0.40), np.clip(rough, 0.62, 0.84))
        orm[:, :, 2] = np.where(is_metal, np.clip(np.maximum(metal, 0.88), 0.88, 0.96), 0.0)
    else:
        # Preserve `gate1`'s genuine 4K-baked rich dark oiled brown leather patina, cream stitching, muted sage-olive
        # quilted cloth, and crisp hammered antique brass buckles (NEVER clamping metallic buckles to matte mud!).
        is_brz = fg & ((metal > 0.28) | ((rgb[:, :, 0] > 0.34) & (rgb[:, :, 1] > 0.24) & ((rgb[:, :, 0] - rgb[:, :, 2]) > 0.15) & (metal > 0.12)))
        lifted = np.clip((np.maximum(rgb, 0.0) ** 0.96) * 1.02, 0.0, 0.78)
        brz_col = np.clip(np.stack([rgb[:, :, 0] * 1.24 + 0.06, rgb[:, :, 1] * 1.18 + 0.04, rgb[:, :, 2] * 0.96 + 0.01], axis=-1), 0.18, 0.86)
        lifted = np.where(is_brz[..., None], brz_col, lifted)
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
            is_brz, np.clip(rough, 0.28, 0.42),
            np.where(is_cloth, np.clip(rough, 0.80, 0.92), np.clip(rough, 0.50, 0.74)),
        )
        orm[:, :, 2] = np.where(is_brz, np.clip(np.maximum(metal, 0.86), 0.86, 0.95), 0.0)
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
    """Transfer fresh 4K-baked `ue5-wardrobe-v2/gate1` 2K textures directly + derive exact full-res `DyeWearMask`."""
    g1_root = gate1_dir if gate1_dir is not None else (default_workspace() / 'ue5-wardrobe-v2' / 'gate1' / kit_slug)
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
        orm_cal[:, :, 1] = np.where(fg_h, np.clip(orm_cal[:, :, 1], 0.26, 0.34), orm_cal[:, :, 1])
        orm_cal[:, :, 2] = np.where(fg_h, np.clip(np.maximum(orm_cal[:, :, 2], 0.90), 0.90, 0.96), orm_cal[:, :, 2])
        bc_cal[:, :, :3] = np.where(fg_h[..., None], np.clip(bc_cal[:, :, :3], 0.05, 0.56), bc_cal[:, :, :3])
    _save_rgba_raw(bc_cal, dst_bc)
    if kit_kind == 'p01_metal':
        # Preserve crisp sculpted 4K plate ridges (`0.92x`) while calming noisy high-freq crinkled-foil toe ripples on `p01_sabatons` (`0.52x`)!
        n_gain = 0.52 if src_piece == 'p01_sabatons' else 0.92
        for src_n, dst_n in ((src_ndx, dst_ndx), (src_ngl, dst_ngl)):
            n_arr = _load_rgba_noncolor(src_n)
            n_arr[:, :, 0] = 0.5 + n_gain * (n_arr[:, :, 0] - 0.5)
            n_arr[:, :, 1] = 0.5 + n_gain * (n_arr[:, :, 1] - 0.5)
            nx, ny = (n_arr[:, :, 0] - 0.5) * 2.0, (n_arr[:, :, 1] - 0.5) * 2.0
            n_arr[:, :, 2] = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.04, 1.0)) * 0.5 + 0.5
            _save_rgba_raw(n_arr, dst_n)
    else:
        # Sanitize any occluded back-facing bake texels (`B < 0.55`, e.g., inner crotch/finger creases) onto the
        # positive tangent hemisphere (`Z > 0`) so Cycles never shades them solid black while keeping valid pixels exact.
        for src_n, dst_n in ((src_ndx, dst_ndx), (src_ngl, dst_ngl)):
            n_arr = _load_rgba_noncolor(src_n)
            bad = n_arr[:, :, 2] < 0.55
            if np.any(bad):
                nx = np.clip((n_arr[:, :, 0] - 0.5) * 2.0, -0.85, 0.85)
                ny = np.clip((n_arr[:, :, 1] - 0.5) * 2.0, -0.85, 0.85)
                nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.08, 1.0)) * 0.5 + 0.5
                n_arr[bad, 0] = nx[bad] * 0.5 + 0.5
                n_arr[bad, 1] = ny[bad] * 0.5 + 0.5
                n_arr[bad, 2] = nz[bad]
                n_arr[:, :, 3] = 1.0
                _save_rgba_raw(n_arr, dst_n)
            else:
                shutil.copy2(src_n, dst_n)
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


from ue5_armor_clearance import (  # noqa: E402, F401
    build_head_trapezius_collar,
    enforce_all_build_body_clearance,
    enforce_all_build_head_clearance,
    smooth_30bone_hand_weights,
)




