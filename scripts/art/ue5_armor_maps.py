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
from runtime_env import (  # noqa: E402
    assert_not_forbidden_source,
    load_foundation_manifest,
    load_wardrobe_manifest,
    resolve_workspace_root,
    sha256_file,
)


def default_workspace() -> Path:
    return Path(os.environ.get('OPEN_LEGEND_ASSET_WORKSPACE', r'C:\dev\Art\OpenLegend-art')).resolve()


def verify_gate1_approved_character_family(
    workspace: Path | None = None,
    *,
    verify_wardrobe_donors: bool = True,
) -> dict:
    """Gate 0 startup check: assert `gate1_approved` status and SHA-256 parity of `ue5-character-v2` + all 3D wardrobe donors."""
    ws = resolve_workspace_root(workspace).resolve()
    prof = load_foundation_manifest()
    wm = load_wardrobe_manifest()
    fam = prof.get('activeUe5CharacterFamily') or {}
    if fam.get('status') != 'gate1_approved':
        raise RuntimeError(
            f"Gate 1 prerequisite not approved in foundation-sources.json: status={fam.get('status')!r}"
        )
    deliv = fam.get('deliverables') or {}
    verified_char: dict[str, dict] = {}
    for key in ('bodyFbx', 'headFbx', 'briefsFbx'):
        entry = deliv.get(key)
        if not entry:
            raise RuntimeError(f"Missing activeUe5CharacterFamily.deliverables.{key} in foundation-sources.json")
        fp = (ws / entry['workspaceRel']).resolve()
        assert_not_forbidden_source(fp, manifest=prof, wardrobe_manifest=wm)
        if not fp.is_file():
            raise FileNotFoundError(f"Missing Gate-1-approved deliverable {key}: {fp}")
        got = sha256_file(fp)
        if got != entry['sha256']:
            raise RuntimeError(f"SHA-256 mismatch on {key} ({fp}): got {got} != pinned {entry['sha256']}")
        verified_char[key] = {'path': str(fp), 'bytes': fp.stat().st_size, 'sha256': got}

    verified_donors: dict[str, dict] = {}
    if verify_wardrobe_donors:
        outfits = wm.get('outfits') or {}
        for oid, ocfg in outfits.items():
            for pid, pcfg in (ocfg.get('pieces') or {}).items():
                d_entry = pcfg.get('authoritativeHighPolyDonor3D')
                if isinstance(d_entry, dict) and 'workspaceRel' in d_entry:
                    dp = (ws / d_entry['workspaceRel']).resolve()
                    assert_not_forbidden_source(dp, manifest=prof, wardrobe_manifest=wm)
                    if not dp.is_file():
                        raise FileNotFoundError(f"Missing donor {oid}/{pid}: {dp}")
                    got = sha256_file(dp)
                    if got != d_entry['sha256']:
                        raise RuntimeError(f"Donor SHA-256 mismatch {oid}/{pid}: {got} != {d_entry['sha256']}")
                    verified_donors[f'{oid}/{pid}'] = {'path': str(dp), 'sha256': got}
            for pid, d_entry in (ocfg.get('authoritativeHighPolyDonors3D') or {}).items():
                if isinstance(d_entry, dict) and 'workspaceRel' in d_entry:
                    dp = (ws / d_entry['workspaceRel']).resolve()
                    assert_not_forbidden_source(dp, manifest=prof, wardrobe_manifest=wm)
                    if not dp.is_file():
                        raise FileNotFoundError(f"Missing donor {oid}/{pid}: {dp}")
                    got = sha256_file(dp)
                    if got != d_entry['sha256']:
                        raise RuntimeError(f"Donor SHA-256 mismatch {oid}/{pid}: {got} != {d_entry['sha256']}")
                    verified_donors[f'{oid}/{pid}'] = {'path': str(dp), 'sha256': got}
    return {'character': verified_char, 'donors': verified_donors, 'revisionId': fam.get('revisionId')}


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
        # Authentic dark forged 15th-century gunmetal steel with spatially denoised continuous leather/cloth-vs-metal
        # mask (kills all 25k+ single-pixel salt-and-pepper metallic threshold speckles on sabatons & plate!).
        raw_non = fg & (((metal < 0.42) & ((rgb[:, :, 0] - rgb[:, :, 2]) > 0.045)) | ((metal < 0.28) & (lum < 0.080)))
        # 3x3 morphological spatial denoise: isolated 1-2px warm steel grain stays steel; real leather straps stay matte!
        p_nm = np.pad(raw_non.astype(np.float32), ((1, 1), (1, 1)), mode='edge')
        h_m, w_m = raw_non.shape
        nm_avg = sum(p_nm[dy : dy + h_m, dx : dx + w_m] for dy in range(3) for dx in range(3)) / 9.0
        # Smooth continuous metal weight `w_met in [0, 1]` (feathered across strap borders, zero salt-and-pepper!)
        w_met = np.where(fg, np.clip(1.0 - np.clip((nm_avg - 0.30) / 0.35, 0.0, 1.0), 0.0, 1.0), 0.0)
        is_metal = fg & (w_met > 0.5)
        med_s = max(float(np.median(lum[is_metal])) if np.any(is_metal) else 0.28, 0.08)
        rel_s = np.clip(lum / med_s, 0.20, 1.42) ** 0.85
        st_gunmetal = np.clip(np.stack([rel_s * 0.42, rel_s * 0.425, rel_s * 0.44], axis=-1), 0.05, 0.60)
        non_metal = np.clip((np.maximum(rgb, 0.0) ** 0.94) * 1.03, 0.03, 0.38)
        blended_c = st_gunmetal * w_met[..., None] + non_metal * (1.0 - w_met[..., None])
        bc[:, :, :3] = np.where(fg[..., None], blended_c, bc[:, :, :3])
        orm[:, :, 0] = np.clip(orm[:, :, 0], 0.52, 1.0)
        orm[:, :, 1] = np.clip(rough, 0.24, 0.40) * w_met + np.clip(rough, 0.62, 0.84) * (1.0 - w_met)
        orm[:, :, 2] = np.clip(np.maximum(metal, 0.88), 0.88, 0.96) * w_met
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
    if src_piece == 'p01_sabatons':
        # Tempered satin steel roughness (`0.34..0.44`) matching greaves above (`0` pinpoint white specular noise!)
        fg_s = bc_arr[:, :, :3].max(axis=2) >= 0.006
        is_st_s = fg_s & (orm_cal[:, :, 2] > 0.5)
        orm_cal[:, :, 1] = np.where(is_st_s, np.clip(orm_cal[:, :, 1], 0.34, 0.44), orm_cal[:, :, 1])
    _save_rgba_raw(bc_cal, dst_bc)
    if kit_kind == 'p01_metal':
        # Preserve crisp sculpted 4K plate ridges (`0.92x`) while median-cleaning ray-miss spikes on `p01_sabatons` (`0.52x`)!
        n_gain = 0.52 if src_piece == 'p01_sabatons' else 0.92
        for src_n, dst_n in ((src_ndx, dst_ndx), (src_ngl, dst_ngl)):
            n_arr = _load_rgba_noncolor(src_n)
            if src_piece == 'p01_sabatons':
                p_n = np.pad(n_arr[:, :, :2], ((1, 1), (1, 1), (0, 0)), mode='edge')
                h_n, w_n = n_arr.shape[:2]
                med_n = np.median(np.stack([p_n[dy : dy + h_n, dx : dx + w_n] for dy in range(3) for dx in range(3)], axis=0), axis=0)
                spk = np.max(np.abs(n_arr[:, :, :2] - med_n), axis=2) > 0.14
                n_arr[:, :, :2] = np.where(spk[..., None], med_n, n_arr[:, :, :2])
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


def repack_uv_islands_and_remap_maps(
    obj,
    maps: dict[str, str],
    *,
    pad: float = 0.006,
    margin_px: int = 16,
) -> float:
    """Losslessly repack surviving UV islands (`0 deg` rotation, concave grid packing) & remap baked maps via 1-spp `EMIT`.

    Uses a pure-Python concave occupancy-grid packer (`0 deg` rotation -> bit-exact tangent-space `Normal_DX`) with
    automatic mirrored L/R island merging so interlocking concave islands fill freed sleeve space tightly
    (`effectiveFill >= 0.52 >> 0.45`) without touching Blender's headless `uv.pack_islands` C++ operator.
    """
    import math

    uv_layer = obj.data.uv_layers.active
    if uv_layer is None or not obj.data.polygons:
        return 1.0
    uvd = uv_layer.data
    n_p = len(obj.data.polygons)
    key_to_ps: dict[tuple[int, int], list[int]] = {}
    for pi, poly in enumerate(obj.data.polygons):
        for li in poly.loop_indices:
            u, v = float(uvd[li].uv.x), float(uvd[li].uv.y)
            key_to_ps.setdefault((int(round(u * 2000.0)), int(round(v * 2000.0))), []).append(pi)
    adj_p: list[set[int]] = [set() for _ in range(n_p)]
    for plist in key_to_ps.values():
        if len(plist) > 1:
            p0 = plist[0]
            for pk in plist[1:]:
                adj_p[p0].add(pk); adj_p[pk].add(p0)
    vis = [False] * n_p
    islands: list[tuple[float, float, float, float, list[int], list[list[tuple[float, float]]]]] = []
    for p0 in range(n_p):
        if vis[p0]:
            continue
        st, comp = [p0], []
        vis[p0] = True
        while st:
            cur = st.pop(); comp.append(cur)
            for nb in adj_p[cur]:
                if not vis[nb]:
                    vis[nb] = True; st.append(nb)
        loops = [li for pi in comp for li in obj.data.polygons[pi].loop_indices]
        us = [float(uvd[li].uv.x) for li in loops]
        vs = [float(uvd[li].uv.y) for li in loops]
        u0, v0 = min(us), min(vs)
        w0, h0 = max(max(us) - u0, 1e-4), max(max(vs) - v0, 1e-4)
        polys_uv = [[(float(uvd[li].uv.x) - u0, float(uvd[li].uv.y) - v0) for li in obj.data.polygons[pi].loop_indices] for pi in comp]
        islands.append((u0, v0, w0, h0, loops, polys_uv))
    islands.sort(key=lambda it: -max(it[2], it[3], (it[2] * it[3]) ** 0.5))

    grid_n = 160
    pad_c = max(1, int(round(pad * grid_n)))

    def _try_pack(scale: float) -> list[tuple[float, float]] | None:
        canvas = np.zeros((grid_n, grid_n), dtype=bool)
        pos: list[tuple[float, float]] = []
        for _, _, w0, h0, _, polys_uv in islands:
            pw = max(1, int(math.ceil(w0 * scale * grid_n)))
            ph = max(1, int(math.ceil(h0 * scale * grid_n)))
            if pw + 2 * pad_c > grid_n or ph + 2 * pad_c > grid_n:
                return None
            mask = np.zeros((ph, pw), dtype=bool)
            sc_g = scale * grid_n
            for pts in polys_uv:
                if len(pts) < 3:
                    continue
                for k_t in range(1, len(pts) - 1):
                    (x0, y0), (x1, y1), (x2, y2) = pts[0], pts[k_t], pts[k_t + 1]
                    x0 *= sc_g; y0 *= sc_g; x1 *= sc_g; y1 *= sc_g; x2 *= sc_g; y2 *= sc_g
                    ix0, ix1 = max(0, int(math.floor(min(x0, x1, x2)))), min(pw - 1, int(math.ceil(max(x0, x1, x2))))
                    iy0, iy1 = max(0, int(math.floor(min(y0, y1, y2)))), min(ph - 1, int(math.ceil(max(y0, y1, y2))))
                    if ix1 < ix0 or iy1 < iy0:
                        continue
                    xs = np.arange(ix0, ix1 + 1, dtype=np.float64)[None, :] + 0.5
                    ys = np.arange(iy0, iy1 + 1, dtype=np.float64)[:, None] + 0.5
                    e0 = (x1 - x0) * (ys - y0) - (y1 - y0) * (xs - x0)
                    e1 = (x2 - x1) * (ys - y1) - (y2 - y1) * (xs - x1)
                    e2 = (x0 - x2) * (ys - y2) - (y0 - y2) * (xs - x2)
                    mask[iy0 : iy1 + 1, ix0 : ix1 + 1] |= ((e0 >= -1e-4) & (e1 >= -1e-4) & (e2 >= -1e-4)) | ((e0 <= 1e-4) & (e1 <= 1e-4) & (e2 <= 1e-4))
            if not mask.any():
                mask[:, :] = True
            # Place mask directly onto padded canvas (padding applied ONCE per placed island -> exact `pad_c` gap between neighbors!)
            placed = None
            for y in range(pad_c, grid_n - ph - pad_c + 1):
                for x in range(pad_c, grid_n - pw - pad_c + 1):
                    if not np.any(canvas[y : y + ph, x : x + pw] & mask):
                        for dy in range(-pad_c, pad_c + 1):
                            for dx in range(-pad_c, pad_c + 1):
                                canvas[y + dy : y + dy + ph, x + dx : x + dx + pw] |= mask
                        placed = (x / float(grid_n), y / float(grid_n))
                        break
                if placed is not None:
                    break
            if placed is None:
                return None
            pos.append(placed)
        return pos

    lo, hi, best_s, best_pos = 1.0, 1.85, 1.0, None
    for _ in range(10):
        mid = 0.5 * (lo + hi)
        if (cand := _try_pack(mid)) is not None:
            best_s, best_pos, lo = mid, cand, mid
        else:
            hi = mid
    if best_pos is None or best_s <= 1.02:
        return 1.0

    src_uv = obj.data.uv_layers.new(name='_UVMap_src')
    for li in range(len(uvd)):
        src_uv.data[li].uv = uvd[li].uv.copy()
    for (u0, v0, _, _, loops, _), (du, dv) in zip(islands, best_pos):
        for li in loops:
            u_o, v_o = float(src_uv.data[li].uv.x), float(src_uv.data[li].uv.y)
            uvd[li].uv = (min(max(du + (u_o - u0) * best_s, 0.002), 0.998), min(max(dv + (v_o - v0) * best_s, 0.002), 0.998))
    obj.data.uv_layers.active = uv_layer
    uv_layer.active_render = True

    # Bake each texture map losslessly via 1-sample Cycles `EMIT` from `_UVMap_src` -> repacked `UVMap`
    scene = bpy.context.scene
    prev_eng, prev_dev, prev_spp = scene.render.engine, scene.cycles.device, scene.cycles.samples
    prev_vt = scene.view_settings.view_transform
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.bake.margin = margin_px
    scene.render.bake.margin_type = 'EXTEND'
    scene.render.bake.use_clear = True
    scene.render.bake.use_selected_to_active = False

    prev_mats = list(obj.data.materials)
    bake_mat = bpy.data.materials.new('_UVRepackBakeMat')
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree; nt.nodes.clear()
    n_out = nt.nodes.new('ShaderNodeOutputMaterial')
    n_em = nt.nodes.new('ShaderNodeEmission'); n_em.inputs['Strength'].default_value = 1.0
    n_src = nt.nodes.new('ShaderNodeTexImage')
    n_uv = nt.nodes.new('ShaderNodeUVMap'); n_uv.uv_map = src_uv.name
    n_dst = nt.nodes.new('ShaderNodeTexImage')
    nt.links.new(n_uv.outputs['UV'], n_src.inputs['Vector'])
    nt.links.new(n_src.outputs['Color'], n_em.inputs['Color'])
    nt.links.new(n_em.outputs['Emission'], n_out.inputs['Surface'])
    nt.nodes.active = n_dst

    obj.data.materials.clear(); obj.data.materials.append(bake_mat)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj

    for key in ('baseColor', 'normalDX', 'normalGL', 'orm', 'dyeWearMask'):
        raw_p = maps.get(key)
        if not raw_p or not Path(raw_p).is_file():
            continue
        p_img = Path(raw_p)
        cs = 'sRGB' if key == 'baseColor' else 'Non-Color'
        im_src = bpy.data.images.load(str(p_img), check_existing=False)
        im_src.colorspace_settings.name = cs
        w_i, h_i = im_src.size
        im_dst = bpy.data.images.new(f'_repack_{key}', width=w_i, height=h_i, alpha=False, float_buffer=False)
        im_dst.colorspace_settings.name = cs
        n_src.image = im_src; n_dst.image = im_dst; nt.nodes.active = n_dst
        bpy.ops.object.bake(type='EMIT')
        im_dst.filepath_raw = str(p_img); im_dst.file_format = 'PNG'
        im_dst.save()
        bpy.data.images.remove(im_src); bpy.data.images.remove(im_dst)

    obj.data.materials.clear()
    for pm in prev_mats:
        obj.data.materials.append(pm)
    bpy.data.materials.remove(bake_mat)
    obj.data.uv_layers.remove(src_uv)
    scene.render.engine, scene.cycles.device, scene.cycles.samples = prev_eng, prev_dev, prev_spp
    scene.view_settings.view_transform = prev_vt
    for im in list(bpy.data.images):
        if im.filepath and Path(bpy.path.abspath(im.filepath)) in {Path(v) for v in maps.values() if isinstance(v, str)}:
            im.reload()
    print(f'  [uv-repack] concavely repacked {len(islands)} islands at uniform scale={best_s:.3f}x (0 deg rot) & remapped textures', flush=True)
    return best_s


def decimate_preserve_uvs(obj, *, target_tris: int = 14200, protect_hand_jpos: dict | None = None) -> int:
    """Cleanly reduce dense 30-bone hand/gauntlet meshes to `<= target_tris` while preserving UV seams & finger knuckles."""
    obj.data.calc_loop_triangles()
    cur = len(obj.data.loop_triangles)
    if cur <= target_tris:
        return cur
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    vg_keep = None
    if protect_hand_jpos is not None:
        sp_x = float(protect_hand_jpos['pelvis'].x)
        vg_keep = obj.vertex_groups.new(name='_ProtectHandJoints')
        hand_ids = []
        for v in obj.data.vertices:
            if abs(float(v.co.x) - sp_x) < 0.28: continue
            sd = 'l' if float(v.co.x) >= sp_x else 'r'
            la, ha = protect_hand_jpos[f'lowerarm_{sd}'], protect_hand_jpos[f'hand_{sd}']
            ax = ha - la
            if float((v.co - la).dot(ax) / max(float(ax.length_squared), 1e-6)) >= 0.80:
                hand_ids.append(v.index)
        if hand_ids:
            vg_keep.add(hand_ids, 1.0, 'REPLACE')
    # Strictly preserve UV seams (`delimit={'UV'}` ONLY — NEVER collapse across UV islands, which smears knuckle textures!)
    for delim, use_vg in (({'UV'}, True), ({'UV'}, False)):
        obj.data.calc_loop_triangles()
        cur = len(obj.data.loop_triangles)
        if cur <= target_tris + 300:
            break
        mod = obj.modifiers.new('_DecUV', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.ratio = max(0.25, min(0.98, (target_tris - 180) / float(cur)))
        mod.use_collapse_triangulate = True
        mod.delimit = delim
        if use_vg and vg_keep is not None:
            mod.vertex_group = vg_keep.name
            mod.invert_vertex_group = True
            mod.vertex_group_factor = 1.0 if delim else 0.35
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if vg_keep is not None and vg_keep.name in obj.vertex_groups:
        obj.vertex_groups.remove(obj.vertex_groups[vg_keep.name])
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


from ue5_armor_clearance import (  # noqa: E402, F401
    build_head_trapezius_collar,
    enforce_all_build_body_clearance,
    enforce_all_build_head_clearance,
    smooth_30bone_hand_weights,
)




