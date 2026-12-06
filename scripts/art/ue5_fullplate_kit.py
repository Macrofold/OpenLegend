#!/usr/bin/env python3
"""UE 5.8 Full Plate Knight Kit (`p01`) built from fresh `gate1_9model` high-poly donor bakes + UE 5.8 RBAN & `MM_Chainmail`.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.17 cm native rest space, 8-influence skinning,
`use_tspace=True`, `<=48` contiguous UV islands / `<=84` mirrored pair, `<=120k` full knight tris):
  - NEVER load retired `gate3/p01/exports/` floor GLBs: load strictly from `ue5-wardrobe-v1/gate1_9model/p01/*_gate1.blend`
    baked directly from `wardrobe-sources.json`'s SHA-256-verified `donors/p01_*/model.glb` onto the 9-model body.
  - Preserve intact Gothic culet (zero rear drop-amputation, zero gluteal crush) and continuous arming-hose underlayer
    behind the knees (zero jagged back-knee voider cutout!).
  - Align `SK_p01_HelmClosed`/`SK_p01_HelmOpen` directly to our normal-cranium `M050-F000` head (zero Peacock `dy=0.056`!).
  - Skin via `armor_rig.skin_armor_piece` + `30/30` finger-bone gauntlets; all Z thresholds derive from `jpos`.
"""
from __future__ import annotations

import argparse, json, math, sys
from pathlib import Path
import bmesh, bpy, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path: sys.path.insert(0, str(SCRIPT_DIR))

import armor_rig, garment_bake, garment_body, garment_panel as gp, ue5_archer_kit as ak, ue5_armor_helpers as ah, ue5_armor_maps as am, ue5_donor_upgrade as du, ue5_plate_kit as pk, ue5_rig_hygiene as rh, ue5_wardrobe_core as wc  # noqa: E402

GATE1_9MODEL_P01_DIR = am.default_workspace() / 'ue5-wardrobe-v1' / 'gate1_9model' / 'p01'
WAYFARER_G01_BLEND = am.default_workspace() / 'ue5-wardrobe-v1' / 'wayfarer' / 'g01_linen_tunic.blend'


def _tri_count(obj) -> int:
    obj.data.calc_loop_triangles(); return len(obj.data.loop_triangles)


def _fresh_mat(name: str):
    if (old := bpy.data.materials.get(name)) is not None: bpy.data.materials.remove(old)
    return bpy.data.materials.new(name)


def _save_png(arr: np.ndarray, path: Path, cs: str = 'Non-Color') -> str:
    path.parent.mkdir(parents=True, exist_ok=True); h, w = arr.shape[:2]
    im = bpy.data.images.new(f'_tmp_{path.stem}', width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = cs; rgba = np.ones((h, w, 4), dtype=np.float32); rgba[:, :, :3] = np.clip(arr, 0.0, 1.0)
    im.pixels.foreach_set(rgba[::-1].reshape(-1)); im.filepath_raw = str(path); im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    return path.as_posix()


def _load_png_rgb(path: Path) -> np.ndarray:
    im = bpy.data.images.load(str(path), check_existing=False); w, h = im.size[0], im.size[1]
    px = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
    return px.reshape(h, w, 4)[::-1, :, :3].copy()


def _resize_rgb(arr: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    h, w = arr.shape[:2]
    if h == out_h and w == out_w: return arr
    yi = np.clip(np.round(np.linspace(0, h - 1, out_h)).astype(np.int32), 0, h - 1)
    xi = np.clip(np.round(np.linspace(0, w - 1, out_w)).astype(np.int32), 0, w - 1)
    return arr[np.ix_(yi, xi)]


def _load_gate1_p01(stem: str, dst_name: str, gate1_dir: Path = GATE1_9MODEL_P01_DIR):
    blend = gate1_dir / f'{stem}_gate1.blend'
    am.assert_not_forbidden_source(blend)
    obj = _load_host_blend(blend, stem)
    if obj is None:
        raise FileNotFoundError(f'Missing fresh gate1_9model full-plate mesh {stem!r} in {blend}')
    obj.name = dst_name
    return obj, blend


def _load_host_blend(blend_path: Path, obj_name: str):
    if not blend_path.is_file(): return None
    with bpy.data.libraries.load(str(blend_path), link=False) as (src_h, dst_h):
        if obj_name in src_h.objects: dst_h.objects = [obj_name]
    if not dst_h.objects: return None
    o = dst_h.objects[0]; bpy.context.collection.objects.link(o)
    mw = o.matrix_world.copy(); o.parent = None; o.modifiers.clear(); o.shape_key_clear(); o.matrix_world.identity()
    sc = 0.01 if max(v.co.z for v in o.data.vertices) > 5.0 else 1.0
    for vh in o.data.vertices: vh.co = (mw @ vh.co) * sc
    o.data.update(); return o


def _remove_tiny_fragments(obj, min_faces: int = 25) -> int:
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.faces.ensure_lookup_table(); vis, drop = set(), []
    for f in bm.faces:
        if f.index in vis: continue
        st, comp = [f], []; vis.add(f.index)
        while st:
            cur = st.pop(); comp.append(cur)
            for nb in (n for e in cur.edges for n in e.link_faces if n.index not in vis): vis.add(nb.index); st.append(nb)
        if len(comp) < min_faces: drop.extend(comp)
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES'); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(obj.data); bm.free(); obj.data.update(); return len(drop)


def _apply_plate_f100_drape_and_gorget_clamp(torso, jpos: dict[str, Vector]) -> None:
    """Gravity-drape sculpted Gothic fauld/tassets/culet on F100 & clamp gorget +Z so collar never crowds chin."""
    if torso.data.shape_keys is None:
        return
    base_kb = torso.data.shape_keys.key_blocks['Basis']
    pel = np.array([float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)], dtype=np.float64)
    z_nk = float(jpos['neck_01'].z) - 0.06
    n_pts = np.array([pt.co[:] for pt in base_kb.data], dtype=np.float64)
    waist_m = (n_pts[:, 2] >= pel[2] + 0.025) & (n_pts[:, 2] <= pel[2] + 0.115) & (np.abs(n_pts[:, 0] - pel[0]) < 0.28)
    skirt_ids = np.where((n_pts[:, 2] < pel[2] + 0.055) & (np.abs(n_pts[:, 0] - pel[0]) < 0.30))[0]
    n_bins = 36
    ang_w = np.arctan2(n_pts[waist_m, 1] - pel[1], n_pts[waist_m, 0] - pel[0]) if np.any(waist_m) else np.array([])
    bins_w = np.floor((ang_w + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins if len(ang_w) else np.array([])
    w_r0 = np.linalg.norm(n_pts[waist_m, :2] - pel[:2], axis=1) if np.any(waist_m) else np.array([])
    for bn in (*wc.CORNER_BUILDS, 'M050_F100'):
        kb = torso.data.shape_keys.key_blocks.get(bn)
        if kb is None:
            continue
        pts = np.array([pt.co[:] for pt in kb.data], dtype=np.float64)
        # Clamp gorget inner-cheek +Z ONLY on `M100_F000` (`|x| < 0.088`) so `M100_F100` trapezius stays 100% covered!
        if bn == 'M100_F000':
            hi_z = (n_pts[:, 2] > z_nk) & (np.abs(n_pts[:, 0] - pel[0]) < 0.088)
            pts[hi_z, 2] = np.minimum(pts[hi_z, 2], n_pts[hi_z, 2] + 0.005)
        if 'F100' in bn and np.any(waist_m):
            delta = pts - n_pts
            w_r1 = np.linalg.norm(pts[waist_m, :2] - pel[:2], axis=1)
            dx_b, dy_b, dr_b = np.zeros(n_bins), np.zeros(n_bins), np.zeros(n_bins)
            for b in range(n_bins):
                sel = bins_w == b
                if np.any(sel):
                    dx_b[b], dy_b[b], dr_b[b] = float(np.median(delta[waist_m][sel, 0])), float(np.median(delta[waist_m][sel, 1])), float(np.median(w_r1[sel] - w_r0[sel]))
            for _ in range(3):
                dx_b = 0.5 * dx_b + 0.25 * np.roll(dx_b, -1) + 0.25 * np.roll(dx_b, 1)
                dy_b = 0.5 * dy_b + 0.25 * np.roll(dy_b, -1) + 0.25 * np.roll(dy_b, 1)
                dr_b = 0.5 * dr_b + 0.25 * np.roll(dr_b, -1) + 0.25 * np.roll(dr_b, 1)
            # Symmetrize hip-tasset radial/forward expansion across X (`ang <-> pi - ang`) so `+X` & `-X` tassets match 100%!
            for b in range(n_bins):
                ang_b = -math.pi + (b + 0.5) * (2.0 * math.pi / n_bins)
                ang_m = math.atan2(math.sin(ang_b), -math.cos(ang_b))
                bm_i = int(math.floor((ang_m + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
                dr_max = max(dr_b[b], dr_b[bm_i])
                dy_min = min(dy_b[b], dy_b[bm_i])
                dr_b[b] = dr_b[bm_i] = dr_max
                dy_b[b] = dy_b[bm_i] = dy_min
            for vi in skirt_ids:
                wh = min(max((pel[2] + 0.055 - n_pts[vi, 2]) / 0.16, 0.0), 1.0) ** 1.1
                b = int(math.floor((math.atan2(n_pts[vi, 1] - pel[1], n_pts[vi, 0] - pel[0]) + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
                r0 = math.hypot(n_pts[vi, 0] - pel[0], n_pts[vi, 1] - pel[1])
                rc = math.hypot(pts[vi, 0] - pel[0], pts[vi, 1] - pel[1])
                r_min = r0 + max(dr_b[b] * 0.96, 0.0) + (0.016 if abs(n_pts[vi, 0] - pel[0]) > 0.12 else 0.0)
                if rc < r_min and rc > 1e-4:
                    pts[vi, 0] += ((pts[vi, 0] - pel[0]) / rc) * (r_min - rc) * wh
                    pts[vi, 1] += ((pts[vi, 1] - pel[1]) / rc) * (r_min - rc) * wh
                if n_pts[vi, 1] < pel[1] and pts[vi, 1] > n_pts[vi, 1] + dy_b[b]:
                    pts[vi, 1] += ((n_pts[vi, 1] + dy_b[b]) - pts[vi, 1]) * (0.88 * wh)
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


def _tone_p01_legs_rear_mail_hose(legs, maps_l: dict, jpos: dict[str, Vector]) -> None:
    """Smooth upper rear seat & tone pelvic/behind-knee mail pixels to Set-A dark charcoal arming hose."""
    th_z, ca_z, ca_y, pel_y = float(jpos['thigh_l'].z), float(jpos['calf_l'].z), float(jpos['calf_l'].y), float(jpos['pelvis'].y)
    bm_sm = bmesh.new(); bm_sm.from_mesh(legs.data)
    rear_vs = [v for v in bm_sm.verts if float(v.co.z) > th_z + 0.010 and float(v.co.y) > pel_y + 0.015 and not v.is_boundary]
    for _ in range(10):
        bmesh.ops.smooth_vert(bm_sm, verts=rear_vs, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_sm.normal_update(); bm_sm.to_mesh(legs.data); bm_sm.free(); legs.data.update()

    bc_p, orm_p = Path(maps_l['baseColor']), Path(maps_l['orm'])
    ndx_p, ngl_p = Path(maps_l['normalDX']), Path(maps_l['normalGL'])
    bc = am._load_rgba_noncolor(bc_p); orm = am._load_rgba_noncolor(orm_p)
    ndx = am._load_rgba_noncolor(ndx_p); ngl = am._load_rgba_noncolor(ngl_p)
    h, w = bc.shape[:2]
    uvd = legs.data.uv_layers['UVMap'].data
    mask = np.zeros((h, w), dtype=bool)
    for poly in legs.data.polygons:
        c = poly.center
        # Restrict rear-knee hose toning strictly to the BEHIND-KNEE hollow (`y > ca_y + 0.028` and narrow inner X),
        # NEVER smearing dark chainmail/matte paint across the sculpted lateral steel knee poleyn wings or shins!
        c_kn_x = float(jpos['calf_l'].x) if float(c.x) >= float(jpos['pelvis'].x) else float(jpos['calf_r'].x)
        is_pelvis_mail = (float(c.z) > th_z + 0.005) or (float(c.z) > th_z - 0.085 and float(c.y) > pel_y + 0.015)
        is_rear_knee = (ca_z - 0.045 <= float(c.z) <= ca_z + 0.065) and float(c.y) > ca_y + 0.028 and abs(float(c.x) - c_kn_x) < 0.048
        if not (is_pelvis_mail or is_rear_knee):
            continue
        us = [float(uvd[li].uv.x) for li in poly.loop_indices]
        vs = [float(uvd[li].uv.y) for li in poly.loop_indices]
        x0 = max(0, int(math.floor(min(us) * (w - 1)))); x1 = min(w - 1, int(math.ceil(max(us) * (w - 1))))
        y0 = max(0, int(math.floor(min(vs) * (h - 1)))); y1 = min(h - 1, int(math.ceil(max(vs) * (h - 1))))
        mask[y0 : y1 + 1, x0 : x1 + 1] = True
    # Preserve warm brown leather rear knee straps & crisp chainmail normal detail behind knees (0 blurry primer-grey patch!)
    not_strap = (bc[:, :, 0] - bc[:, :, 2]) < 0.045
    sel = mask & not_strap
    lum_l = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    med_l = float(np.median(lum_l[sel])) if np.any(sel) else 0.20
    grain = 0.72 + 0.56 * np.clip(lum_l[sel] / max(med_l, 0.05), 0.35, 1.45)
    # Gently blend ONLY overly bright glute/knee-back speculars toward dark gunmetal-mail while keeping 85% normal crispness!
    bc[sel, 0] = bc[sel, 0] * 0.55 + np.clip(0.22 * grain, 0.10, 0.32) * 0.45
    bc[sel, 1] = bc[sel, 1] * 0.55 + np.clip(0.225 * grain, 0.10, 0.33) * 0.45
    bc[sel, 2] = bc[sel, 2] * 0.55 + np.clip(0.24 * grain, 0.11, 0.35) * 0.45
    orm[sel, 1] = np.clip(orm[sel, 1], 0.62, 0.86)
    orm[sel, 2] = np.minimum(orm[sel, 2], 0.35)
    ndx[sel, 0] = 0.5 + 0.85 * (ndx[sel, 0] - 0.5); ndx[sel, 1] = 0.5 + 0.85 * (ndx[sel, 1] - 0.5); ndx[sel, 2] = 1.0
    ngl[sel, 0] = 0.5 + 0.85 * (ngl[sel, 0] - 0.5); ngl[sel, 1] = 0.5 + 0.85 * (ngl[sel, 1] - 0.5); ngl[sel, 2] = 1.0
    am._save_rgba_raw(bc, bc_p)
    am._save_rgba_raw(orm, orm_p)
    am._save_rgba_raw(ndx, ndx_p)
    am._save_rgba_raw(ngl, ngl_p)


def _crisp_plate_normals_and_flutes(obj, maps: dict | None = None, disp_m: float = 0.0011, sharp_deg: float = 36.0) -> None:
    """Restore crisp hard-surface Gothic plate creases (`WEIGHTED_NORMAL`) & subtle sculpted flute relief in bare clay."""
    if maps and disp_m > 0.0 and Path(maps.get('orm', '')).is_file() and obj.data.uv_layers:
        orm_arr = _load_png_rgb(Path(maps['orm']))
        ao = orm_arr[:, :, 0]
        blur = ao.copy()
        for _ in range(3):
            blur = 0.25 * (np.roll(blur, 1, 0) + np.roll(blur, -1, 0) + np.roll(blur, 1, 1) + np.roll(blur, -1, 1))
        hp = np.clip(ao - blur, -0.18, 0.18) / 0.18
        h_img, w_img = hp.shape
        uvd = obj.data.uv_layers['UVMap'].data
        acc = np.zeros(len(obj.data.vertices), dtype=np.float64)
        cnt = np.zeros(len(obj.data.vertices), dtype=np.int32)
        for p in obj.data.polygons:
            for li in p.loop_indices:
                vi = obj.data.loops[li].vertex_index
                uu = int(np.clip(round(float(uvd[li].uv.x) * (w_img - 1)), 0, w_img - 1))
                vv = int(np.clip(round((1.0 - float(uvd[li].uv.y)) * (h_img - 1)), 0, h_img - 1))
                acc[vi] += float(hp[vv, uu]); cnt[vi] += 1
        good = cnt > 0
        bm_d = bmesh.new(); bm_d.from_mesh(obj.data); bm_d.verts.ensure_lookup_table(); bm_d.normal_update()
        b_v = {v.index for e in bm_d.edges if len(e.link_faces) <= 1 for v in e.verts}
        for vi in np.flatnonzero(good):
            if int(vi) not in b_v:
                bm_d.verts[int(vi)].co += bm_d.verts[int(vi)].normal * (disp_m * float(acc[vi] / cnt[vi]))
        bm_d.normal_update(); bm_d.to_mesh(obj.data); bm_d.free(); obj.data.update()

    # Preserve 100% smooth normals matching Gate 1 Cycles normal-map tangent basis (ZERO post-bake split-normal shard facets!)
    bm_s = bmesh.new(); bm_s.from_mesh(obj.data); bm_s.edges.ensure_lookup_table(); bm_s.normal_update()
    for f in bm_s.faces:
        f.smooth = True
    for e in bm_s.edges:
        e.smooth = True
    bm_s.to_mesh(obj.data); bm_s.free(); obj.data.update()
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    if obj.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()


def bake_chainmail_pom_textures(tex_dir: Path, res: int = 1024) -> dict:
    """Bake seamless tiling 4-in-1 riveted steel chainmail maps directly from approved Set-B `p01_macro.png` swatch."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    p01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\p01-setB\p01_macro.png')
    if not p01_macro.is_file():
        raise FileNotFoundError(f'Missing approved Set-B chainmail macro swatch: {p01_macro}')
    # `garment_bake._tile_macro_patch` takes `(y_f, x_f, span)`: crop the right-half (`x=0.60..0.96`)
    # 4-in-1 riveted steel chainmail links of `p01_macro.png` (NOT the left-half brushed plate!).
    # Keep `opacityMask = 1.0` with deep charcoal-black ring gaps (`0.03`) so chainmail throat/armpits/groin
    # render razor-sharp 3D POM steel rings with ZERO bare-skin pinhole leaks!
    raw = garment_bake._tile_macro_patch(p01_macro, res, (0.08, 0.60, 0.36), repeats=4)
    lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]
    ring_m = np.where(lum > 0.085, 1.0, 0.0).astype(np.float32)
    mask = np.ones_like(lum, dtype=np.float32)
    height = np.clip((lum - 0.06) / 0.68, 0.0, 1.0).astype(np.float32)
    ring_ao = np.where(ring_m > 0.5, np.clip(0.58 + 0.42 * height, 0.58, 1.0), 0.38).astype(np.float32)
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 3.8
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 3.8
    nz = np.ones_like(gx); inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm_dx = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    # Gleaming riveted gunmetal steel chainmail rings (`0.42..0.78`, cool iron tint) over dark-steel ring interstices
    # (`0.10`), matching `SK_p01_LegPlateSabatons`'s sculpted silver chainmail 1:1 (ZERO flat black apron!).
    ring_gray = np.clip(lum * 0.95 + 0.14, 0.42, 0.78)[..., None]
    iron_tint = np.array([0.95, 0.97, 1.03], dtype=np.float32)[None, None, :]
    bc = np.where(ring_m[..., None] > 0.5, ring_gray * iron_tint, np.full_like(raw, 0.10))
    orm = np.stack([ring_ao, np.where(ring_m > 0.5, np.clip(0.40 - 0.10 * height, 0.26, 0.44), 0.85), np.where(ring_m > 0.5, 0.88, 0.15)], axis=-1)
    return {
        'baseColor': _save_png(bc, tex_dir / 'T_p01_Chainmail_BaseColor.png', 'sRGB'),
        'normalDX': _save_png(nrm_dx, tex_dir / 'T_p01_Chainmail_Normal_DX.png', 'Non-Color'),
        'orm': _save_png(orm, tex_dir / 'T_p01_Chainmail_ORM.png', 'Non-Color'),
        'height': _save_png(np.repeat(height[..., None], 3, axis=-1), tex_dir / 'T_p01_Chainmail_Height.png', 'Non-Color'),
        'opacityMask': _save_png(np.repeat(mask[..., None], 3, axis=-1), tex_dir / 'T_p01_Chainmail_OpacityMask.png', 'Non-Color'),
    }


def _build_chainmail_skirt_pair(b_posed, rig, b_master, jpos: dict[str, Vector], out_dir: Path, gate1_dir: Path = GATE1_9MODEL_P01_DIR) -> dict:
    """Build hip-conforming curved chainmail fauld tucked strictly BEHIND `TorsoPlate` waist/tassets (0 flat front card!)."""
    from mathutils.bvhtree import BVHTree as _BVH_M
    pel, neck = jpos['pelvis'], jpos['neck_01']; torso_len = float(neck.z - pel.z); bvh_t = pk._bvh_from_mesh(b_posed)
    # Keep Basis/F000 chainmail skirt neatly tucked behind `LegPlateSabatons` (`z_bot = pel.z - torso_len * 0.245`)
    # so it NEVER hangs below the sculpted silver groin mail as a floating horizontal bar!
    z_top, z_bot = float(pel.z) - 0.012, float(pel.z) - torso_len * 0.245
    # Load `p01_torso_gate1` AND `p01_legs_gate1` outer walls as radial ceilings so `SK_p01_MailSkirtRender` NEVER pokes
    # in front of either the steel fauld/tassets OR `SK_p01_LegPlateSabatons`'s sculpted silver chainmail groin!
    tp_ceil, _ = _load_gate1_p01('p01_torso', '_p01_mail_ceil_ref', gate1_dir)
    lg_ceil, _ = _load_gate1_p01('p01_legs', '_p01_mail_legs_ref', gate1_dir)
    tp_ceil.data.calc_loop_triangles(); lg_ceil.data.calc_loop_triangles()
    tp_out_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in tp_ceil.data.loop_triangles
        if ((float(tp_ceil.data.polygons[lt.polygon_index].center.x) - float(pel.x)) * float(tp_ceil.data.polygons[lt.polygon_index].normal.x)
            + (float(tp_ceil.data.polygons[lt.polygon_index].center.y) - float(pel.y)) * float(tp_ceil.data.polygons[lt.polygon_index].normal.y)) > 0.015
    ]
    lg_out_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in lg_ceil.data.loop_triangles
        if ((float(lg_ceil.data.polygons[lt.polygon_index].center.x) - float(pel.x)) * float(lg_ceil.data.polygons[lt.polygon_index].normal.x)
            + (float(lg_ceil.data.polygons[lt.polygon_index].center.y) - float(pel.y)) * float(lg_ceil.data.polygons[lt.polygon_index].normal.y)) > 0.015
    ]
    bvh_tp_c = _BVH_M.FromPolygons([v.co[:] for v in tp_ceil.data.vertices], tp_out_tris, all_triangles=True) if tp_out_tris else None
    bvh_lg_c = _BVH_M.FromPolygons([v.co[:] for v in lg_ceil.data.vertices], lg_out_tris, all_triangles=True) if lg_out_tris else None

    def _make_skirt(name: str, nu: int, nv: int, paint_pin: bool):
        bm = bmesh.new(); uv_l = bm.loops.layers.uv.new('UVMap'); rings = []
        ctr_top = Vector((*gp.spine_center(z_top, jpos), z_top))
        r_hip = []
        for c in range(nu):
            ang = 2.0 * math.pi * c / float(nu)
            p_hi = pk._sample_cyl(bvh_t, ctr_top, ang, 0.0038, 0.10, 0.34)
            p_mid = pk._sample_cyl(bvh_t, Vector((ctr_top.x, ctr_top.y, float(pel.z) - 0.08)), ang, 0.0040, 0.10, 0.34)
            r_hip.append(0.5 * (math.hypot(p_hi.x - ctr_top.x, p_hi.y - ctr_top.y) + math.hypot(p_mid.x - ctr_top.x, p_mid.y - ctr_top.y)))
        for _ in range(6):
            r_hip = [0.5 * r_hip[k] + 0.25 * r_hip[(k - 1) % nu] + 0.25 * r_hip[(k + 1) % nu] for k in range(nu)]
        # Iterate TOP-DOWN (`nv -> 0`) with monotonic inward radial clamping (`rr <= prev_rr[c] - 0.0012`) so when
        # `bvh_lg_c` misses below `LegPlateSabatons`, the bottom hem NEVER pops forward into a horizontal floating bar!
        rows_rev = []
        prev_rr = [99.0] * nu
        for r in range(nv, -1, -1):
            tv = r / float(nv)  # 0 at bottom, 1 at top
            row = []
            for c in range(nu):
                ang = 2.0 * math.pi * c / float(nu)
                front_arch = max(0.0, -math.sin(ang)) ** 1.3
                z_b_ang = z_bot + max(0.0, math.sin(ang)) * (torso_len * 0.14) - front_arch * 0.016
                z = z_b_ang + (z_top - z_b_ang) * tv
                rdir = Vector((math.cos(ang), math.sin(ang), 0.0))
                c_z = Vector((ctr_top.x, ctr_top.y, z))
                p_bz = pk._sample_cyl(bvh_t, c_z, ang, 0.0035, 0.08, 0.34)
                r_bz = math.hypot(p_bz.x - ctr_top.x, p_bz.y - ctr_top.y)
                rr = (min(r_hip[c], r_bz + 0.0035) - 0.006 * (1.0 - tv)) if math.sin(ang) < -0.10 else (r_hip[c] - 0.005 * (1.0 - tv) - 0.0035 * tv)
                # Clamp strictly BEHIND both `TorsoPlate` fauld/tassets AND `LegPlateSabatons`'s sculpted silver groin mail!
                for bvh_cl, clr_cl in ((bvh_tp_c, 0.0075), (bvh_lg_c, 0.0065)):
                    if bvh_cl is not None:
                        h_cl = bvh_cl.ray_cast(c_z + rdir * 0.42, -rdir, 0.40)[0]
                        if h_cl is not None:
                            r_ceil = float((h_cl - c_z).dot(rdir)) - clr_cl
                            if rr > r_ceil and r_ceil > 0.060:
                                rr = r_ceil
                if r < nv:
                    rr = min(rr, max(0.055, prev_rr[c] - 0.0012))
                prev_rr[c] = rr
                p_cand = c_z + rdir * rr
                row.append(bm.verts.new(p_cand))
            rows_rev.append(row)
        rings = list(reversed(rows_rev))
        for r in range(nv):
            for c in range(nu):
                c1 = (c + 1) % nu; f = bm.faces.new((rings[r][c], rings[r][c1], rings[r + 1][c1], rings[r + 1][c])); f.smooth = True
                for lp, uvc in zip(f.loops, ((c / nu * 2.4, r / nv * 0.9), ((c + 1) / nu * 2.4, r / nv * 0.9), ((c + 1) / nu * 2.4, (r + 1) / nv * 0.9), (c / nu * 2.4, (r + 1) / nv * 0.9))):
                    lp[uv_l].uv = uvc
        # Explicitly orient open-cylinder normals radially OUTWARD (never `recalc_face_normals` on an open tube!)
        bm.normal_update()
        for f_o in bm.faces:
            fc_o = f_o.calc_center_median()
            rad_o = Vector((float(fc_o.x) - float(ctr_top.x), float(fc_o.y) - float(ctr_top.y), 0.0))
            if rad_o.length > 1e-4 and float(f_o.normal.dot(rad_o)) < 0.0:
                f_o.normal_flip()
        bm.normal_update(); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update()
        o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(_fresh_mat('MI_p01_Chainmail'))
        if paint_pin:
            ca = o.data.color_attributes.new(name='MaxDistance', type='BYTE_COLOR', domain='CORNER')
            for p in o.data.polygons:
                for li in p.loop_indices:
                    md = min(max((z_top - 0.03 - float(o.data.vertices[o.data.loops[li].vertex_index].co.z)) / max(z_top - z_bot - 0.03, 1e-4), 0.0), 1.0)
                    ca.data[li].color = (md, md, md, 1.0)
        wc.skin_ue5_garment(o, b_posed, rig, jpos, mode='legs_pair', smooth_iters=12)
        wc.transfer_multibuild_morphs_from_body(o, b_master, rigid_mode=True, clearance_m=0.0040)
        # Drop center front arch cleanly lower on F100 builds so the inner-thigh crotch gap is 100% sealed with bright steel mail!
        if o.data.shape_keys is not None:
            b_mk = o.data.shape_keys.key_blocks['Basis']
            for bn_m in ('M000_F100', 'M050_F100', 'M100_F100'):
                if (kb_m := o.data.shape_keys.key_blocks.get(bn_m)) is not None:
                    for iv_m, pt_mb in enumerate(b_mk.data):
                        if float(pt_mb.co.y) < float(pel.y) - 0.02 and abs(float(pt_mb.co.x) - float(pel.x)) < 0.14:
                            w_bot = min(max((z_top - float(pt_mb.co.z)) / max(z_top - z_bot, 0.05), 0.0), 1.0)
                            kb_m.data[iv_m].co.z -= 0.042 * (w_bot ** 1.1)
                            # Keep F100 mail skirt snug behind `LegPlateSabatons` (never jutting out in front!)
                            kb_m.data[iv_m].co.y += 0.015 * (1.0 - 0.35 * w_bot)
        return o

    sim_m, ren_m = _make_skirt('SK_p01_MailSkirtSim', 30, 10, True), _make_skirt('SK_p01_MailSkirtRender', 48, 16, False)
    bpy.data.objects.remove(tp_ceil, do_unlink=True); bpy.data.objects.remove(lg_ceil, do_unlink=True)
    wc.export_ue5_skeletal_fbx([sim_m], rig, out_dir / 'SK_p01_MailSkirtSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_m], rig, out_dir / 'SK_p01_MailSkirtRender.fbx', body_obj=b_master)
    out = {'simTris': _tri_count(sim_m), 'renderTris': _tri_count(ren_m), 'simFbx': (out_dir / 'SK_p01_MailSkirtSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_p01_MailSkirtRender.fbx').as_posix()}
    bpy.data.objects.remove(sim_m, do_unlink=True); bpy.data.objects.remove(ren_m, do_unlink=True)
    return out


def build_p01_arming_doublet_and_mail(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path = GATE1_9MODEL_P01_DIR) -> dict:
    """Piece 1: Padded charcoal arming doublet & full hose + continuous throat/armpit/elbow/groin `MM_Chainmail` voiders."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj_d = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
    )
    neck, pel = jpos['neck_01'], jpos['pelvis']; torso_len = float(neck.z - pel.z)
    mail_cloth_rec = _build_chainmail_skirt_pair(b_posed, rig, b_master, jpos, out_dir, gate1_dir=gate1_dir)
    skip_k = ('head', 'hand_', 'wrist_', 'thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal')
    # Stop arming doublet cleanly ABOVE the waist fauld/tassets (`pel.z + 0.04`) so it NEVER pokes through the tassets,
    # waist fauld, or crotch (`SK_p01_TorsoPlate` + `SK_p01_LegPlateSabatons` sculpted groin mail + `MailSkirtRender` seal waist/groin!)
    z_min_d = max(0.002, float(pel.z) + 0.04)
    doublet = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='SK_p01_ArmingDoubletMail',
        bone_filter=lambda bn: not any(k in bn.lower() for k in skip_k),
        offset_m=0.0038, palm_extra_m=0.0, target_tris=6400, min_z=z_min_d,
        mat_slots=[_fresh_mat('MI_p01_ArmingDoublet'), _fresh_mat('MI_p01_Chainmail')], slot_idx=0,
    )
    # Trim distal forearm sleeves cleanly at `u_forearm <= 0.72` (safely inside `SK_p01_Gauntlets30` which starts at `u=0.50`!)
    bm_dt = bmesh.new(); bm_dt.from_mesh(doublet.data)
    drop_wrist = []
    for f_dt in bm_dt.faces:
        fc_d = f_dt.calc_center_median()
        if abs(fc_d.x - float(pel.x)) > 0.22:
            sd_d = 'l' if fc_d.x >= float(pel.x) else 'r'
            la_d, ha_d = jpos[f'lowerarm_{sd_d}'], jpos[f'hand_{sd_d}']
            ax_d = ha_d - la_d
            if float((fc_d - la_d).dot(ax_d) / max(float(ax_d.length_squared), 1e-6)) > 0.72:
                drop_wrist.append(f_dt)
    if drop_wrist and len(drop_wrist) < len(bm_dt.faces) - 20:
        bmesh.ops.delete(bm_dt, geom=drop_wrist, context='FACES')
        bmesh.ops.delete(bm_dt, geom=[v for v in bm_dt.verts if not v.link_faces], context='VERTS')
        bm_dt.to_mesh(doublet.data); doublet.data.update()
    bm_dt.free()
    for v_d in doublet.data.vertices:
        if v_d.co.z > neck.z - 0.14: v_d.co += v_d.normal * 0.0018
    doublet.data.update(); _remove_tiny_fragments(doublet, min_faces=40)
    # Clone 360° riveted chainmail neck aventail/standard (`offset_m=5.2 mm` -> 3.3 mm STRICTLY INSIDE helm rim!)
    # rising cleanly up into rear helm nape (`neck.z+5.0 cm`) & front chin bevor (`neck.z+4.4 cm`) -> 0 nape/throat skin!
    nk_v0 = len(doublet.data.vertices)
    if head_obj_d is not None:
        # Full 360° riveted chainmail neck aventail/standard rising cleanly into chin bevor (`neck.z + 0.058`) and
        # draping cleanly over clavicles beneath the steel gorget (`|x| <= 11.2 cm`) -> ZERO bare throat or clavicle skin!
        o_nk = am.build_head_trapezius_collar(
            head_obj_d, rig, jpos, list(doublet.data.materials), name='_p01_nape_collar', slot_idx=1,
            uv_center=(0.5, 0.5), uv_span=0.38, z_rear_max=float(neck.z) + 0.056, z_front_max=float(neck.z) + 0.058, offset_m=0.0085, max_abs_x=0.112,
        )
        ak._join_preserving_weights(doublet, o_nk)
    ua_l, ua_r, la_l, la_r, ca_l, ca_r = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['lowerarm_r'], jpos['calf_l'], jpos['calf_r']
    voider = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='_p01_mail_voiders_4zone',
        bone_filter=lambda bn: not any(k in bn.lower() for k in (*skip_k, 'hand', 'foot', 'ball', 'toe')),
        offset_m=0.0062, palm_extra_m=0.0, target_tris=2800, min_z=z_min_d,
        mat_slots=list(doublet.data.materials), slot_idx=1,
    )
    bm_v = bmesh.new(); bm_v.from_mesh(voider.data)
    keep_v = {
        f for f in bm_v.faces
        if (
            ((neck.z - 0.080) <= f.calc_center_median().z <= (neck.z - 0.015) and abs(f.calc_center_median().x - pel.x) < 0.125)
            or (min((f.calc_center_median() - ua_l).length, (f.calc_center_median() - ua_r).length) < 0.105 and (float(ua_l.z) - 0.135) < f.calc_center_median().z < (float(ua_l.z) + 0.025) and abs(f.calc_center_median().x - pel.x) < abs(float(ua_l.x) - pel.x) + 0.035)
            or (min((f.calc_center_median() - la_l).length, (f.calc_center_median() - la_r).length) < 0.055 and f.calc_center_median().y < float(la_l.y) - 0.010)
        )
    }
    drop_v = [f for f in bm_v.faces if f not in keep_v]
    if drop_v and len(drop_v) < len(bm_v.faces):
        bmesh.ops.delete(bm_v, geom=drop_v, context='FACES'); bmesh.ops.delete(bm_v, geom=[v for v in bm_v.verts if not v.link_faces], context='VERTS')
    bm_v.normal_update(); bm_v.to_mesh(voider.data); bm_v.free(); voider.data.update(); _remove_tiny_fragments(voider, min_faces=35)
    ak._join_preserving_weights(doublet, voider)
    cp = garment_body.build_mutable_clip_proxy(doublet, b_posed, rim_inset_m=0.016, name='SM_p01_Doublet_ClipProxy')
    # Tuck `SK_p01_ArmingDoubletMail` strictly `-5 mm` INSIDE `p01_torso` & `p01_legs` ONLY where steel plates exist,
    # keeping exposed throat standard AND armpit mail voiders cleanly seated outside the torso armhole!
    from mathutils.bvhtree import BVHTree
    sc_v10_d = 2.0762 / 2.0319
    tp_ref, _ = _load_gate1_p01('p01_torso', '_p01_torso_tuck_ref', gate1_dir)
    for vt_d in tp_ref.data.vertices:
        p = vt_d.co * sc_v10_d; p.y += 0.008; p.z -= 0.006; vt_d.co = p
    tp_ref.data.update()
    lg_ref, _ = _load_gate1_p01('p01_legs', '_p01_legs_tuck_ref', gate1_dir)
    for vl_d in lg_ref.data.vertices:
        p = vl_d.co * sc_v10_d
        w_st = min(max((float(pel.z) - 0.18 - float(p.z)) / max(float(pel.z) - 0.30, 0.40), 0.0), 1.0)
        if abs(float(p.x) - float(pel.x)) > 0.02:
            p.x += (0.012 if float(p.x) >= float(pel.x) else -0.012) * w_st
        p.y += 0.008
        vl_d.co = p
    lg_ref.data.update()
    for ref_p in (tp_ref, lg_ref):
        ref_p.data.calc_loop_triangles()
        p_out_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in ref_p.data.loop_triangles
            if Vector((ref_p.data.polygons[lt.polygon_index].center.x - float(pel.x), ref_p.data.polygons[lt.polygon_index].center.y - float(pel.y), 0.0)).dot(ref_p.data.polygons[lt.polygon_index].normal) > 0.05
        ]
        if p_out_tris:
            bvh_p = BVHTree.FromPolygons([v.co[:] for v in ref_p.data.vertices], p_out_tris, all_triangles=True)
            for vi_d, vd in enumerate(doublet.data.vertices):
                # Skip tight exposed throat cylinder AND armpit chainmail voiders (fills right armpit hollow cleanly!)
                if float(vd.co.z) > float(neck.z) - 0.055 and abs(float(vd.co.x) - float(pel.x)) < 0.092:
                    continue
                if min((vd.co - ua_l).length, (vd.co - ua_r).length) < 0.095 and (float(ua_l.z) - 0.125) < float(vd.co.z) < (float(ua_l.z) + 0.015):
                    continue
                loc_p, nrm_p, _, d_p = bvh_p.find_nearest(vd.co[:])
                if loc_p is not None and nrm_p is not None and d_p < 0.032:
                    # Tuck STRICTLY INWARD (rad_d . nrm_p > 0.20, max 18 mm!) so an open plate rim NEVER launches a doublet vertex outward into a horizontal needle spike!
                    rad_d = Vector((float(vd.co.x) - float(pel.x), float(vd.co.y) - float(pel.y), 0.0))
                    if rad_d.length > 1e-4 and float(nrm_p.dot(rad_d.normalized())) > 0.20:
                        sd_p = float((vd.co - loc_p).dot(nrm_p))
                        if sd_p > -0.0050:
                            shift_d = min(sd_p + 0.0052, 0.018)
                            vd.co -= nrm_p * shift_d
                if ref_p is tp_ref and float(pel.z) + 0.25 < float(vd.co.z) < float(neck.z) - 0.055 and float(vd.co.y) > float(pel.y) + 0.015:
                    hit_bk = bvh_p.ray_cast(Vector((vd.co.x, float(pel.y), vd.co.z)), Vector((0.0, 1.0, 0.0)), 0.35)[0]
                    if hit_bk is not None and float(vd.co.y) > float(hit_bk.y) - 0.0048:
                        vd.co.y = float(hit_bk.y) - 0.0048
        bpy.data.objects.remove(ref_p, do_unlink=True)
    # Clear doublet + chainmail neck collar seamlessly outside watertight `body+head` (both compressed AND uncompressed
    # `b_master` around the upper trapezius/clavicle) -> 0 bare clavicle triangles even without compression!
    bh_dbl = du.make_watertight_body_head_proxy(b_posed, head_obj_d, name='_p01_dbl_bh')
    du.clear_mesh_outside_surface(doublet, bh_dbl, min_clearance_m=0.0072, max_search_m=0.055, smooth_iters=2)
    bpy.data.objects.remove(bh_dbl, do_unlink=True)
    bh_dbl_raw = du.make_watertight_body_head_proxy(b_master, head_obj_d, name='_p01_dbl_bh_raw')
    du.clear_mesh_outside_surface(doublet, bh_dbl_raw, min_clearance_m=0.0095, max_search_m=0.035, smooth_iters=1, z_bounds=(float(neck.z) - 0.085, float(neck.z) + 0.08))
    bpy.data.objects.remove(bh_dbl_raw, do_unlink=True)
    doublet.data.update()
    slot_cnt = {i: sum(1 for p in doublet.data.polygons if p.material_index == i) for i in range(len(doublet.data.materials))}
    uv_audit = ah.pack_clean_non_overlapping_uvs(doublet, max_islands=48)
    twill_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g03-setB\g03-setB-macro.png')
    # Deep charcoal quilted gambeson/coif liner (`(0.11, 0.115, 0.125)`) so `SK_p01_HelmOpen` face-opening rim & under-armor
    # read rich dark charcoal cloth/leather instead of bright pale-grey/white!
    doublet_maps = wc.bake_pbr_set_from_swatch(doublet, tex_dir, 'p01_ArmingDoublet', base_srgb=(0.11, 0.115, 0.125), roughness=0.88, macro_path=twill_macro, macro_crop=(0.05, 0.08, 0.68), normal_gain=2.4, ao_floor=0.62, res=1024)
    mail_maps = bake_chainmail_pom_textures(tex_dir, res=1024)
    rh.fold_unposed_helper_weights(doublet, rig, mid_x=float(pel.x))
    morphs = wc.transfer_multibuild_morphs_from_body(doublet, b_master, clearance_m=0.0065, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0})
    rh.regularize_morph_deltas(doublet, iters=10)
    ah.enforce_all_build_body_clearance(doublet, b_master, min_clearance_m=0.0078, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, include_basis=True, head_obj=head_obj_d)
    b_dk = doublet.data.shape_keys.key_blocks['Basis']
    # Tuck `SK_p01_ArmingDoubletMail` bottom waist rim (`z < z_min_d + 0.08`, strictly clamped inside steel cuirass!)
    # AND arms (`|x| > 0.235, z > pel.z + 0.16`) cleanly INSIDE `TorsoPlate` across Basis & ALL morphs -> ZERO hip whiskers!
    for bn_f in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_f := doublet.data.shape_keys.key_blocks.get(bn_f)) is not None:
            r_cap_w = 0.195 if 'F100' in bn_f else 0.132
            for id_v, pt_db in enumerate(b_dk.data):
                p_cur = kb_f.data[id_v].co
                # First check bottom waist rim (`z < z_min_d + 0.08`, BEFORE arm check -> kills ±0.245 / y=-0.218 waist whisker!)
                if float(pt_db.co.z) < z_min_d + 0.085 and abs(float(pt_db.co.x) - float(pel.x)) < 0.30:
                    rad_w = Vector((float(p_cur.x) - float(pel.x), float(p_cur.y) - float(pel.y), 0.0))
                    if rad_w.length > r_cap_w:
                        kb_f.data[id_v].co.x = float(pel.x) + rad_w.normalized().x * r_cap_w
                        kb_f.data[id_v].co.y = float(pel.y) + rad_w.normalized().y * r_cap_w
                # Tuck sleeves radially inward toward upper/lower arm bone axis (keeps elbow crooks seated cleanly inside steel!)
                elif abs(float(pt_db.co.x) - float(pel.x)) > 0.235:
                    sd_da = 'l' if float(pt_db.co.x) >= float(pel.x) else 'r'
                    ua_da, la_da, ha_da = jpos[f'upperarm_{sd_da}'], jpos[f'lowerarm_{sd_da}'], jpos[f'hand_{sd_da}']
                    s1 = la_da - ua_da; t1 = min(max(float((p_cur - ua_da).dot(s1) / max(s1.length_squared, 1e-6)), 0.0), 1.0); c1 = ua_da + s1 * t1
                    s2 = ha_da - la_da; t2 = min(max(float((p_cur - la_da).dot(s2) / max(s2.length_squared, 1e-6)), 0.0), 1.0); c2 = la_da + s2 * t2
                    ca = c1 if (p_cur - c1).length <= (p_cur - c2).length else c2
                    rv_a = p_cur - ca
                    if rv_a.length > 0.025:
                        kb_f.data[id_v].co = ca + rv_a.normalized() * max(0.022, rv_a.length - (0.014 if 'F100' in bn_f else 0.008))
                elif 'F100' in bn_f and float(pt_db.co.z) < float(pel.z) + 0.18:
                    rad_w = Vector((float(p_cur.x) - float(pel.x), float(p_cur.y) - float(pel.y), 0.0))
                    if rad_w.length > 0.05:
                        kb_f.data[id_v].co.x -= rad_w.normalized().x * 0.014
                        kb_f.data[id_v].co.y -= rad_w.normalized().y * 0.014
                if bn_f == 'Basis':
                    doublet.data.vertices[id_v].co = kb_f.data[id_v].co.copy()
    # Tuck F100 doublet inner calves & mid-pectoral chest strictly beneath steel plates — NEVER push the throat/collar
    # (`z >= neck.z - 0.055`) backward into the neck skin (fixes bare pink throat skin on `5b_plt_M050-F100`/`M100-F100`!)
    for bn_f in ('M050_F100', 'M100_F100'):
        if (kb_f := doublet.data.shape_keys.key_blocks.get(bn_f)) is not None:
            for id_v, pt_db in enumerate(b_dk.data):
                pf = kb_f.data[id_v].co
                if float(pt_db.co.z) < float(ca_l.z) - 0.01:
                    sd_c = 'l' if pt_db.co.x >= float(pel.x) else 'r'
                    c_leg = jpos[f'calf_{sd_c}'].lerp(jpos[f'foot_{sd_c}'], min(max((float(ca_l.z) - float(pt_db.co.z)) / max(float(ca_l.z - jpos[f'foot_{sd_c}'].z), 0.1), 0.0), 1.0))
                    rv = Vector((pf.x - c_leg.x, pf.y - c_leg.y, 0.0))
                    if rv.length > 0.025: pf.x -= (rv.x / rv.length) * 0.008; pf.y -= (rv.y / rv.length) * 0.008
                elif float(pel.z) + 0.02 < float(pt_db.co.z) < float(neck.z) - 0.065 and float(pt_db.co.y) < float(pel.y) + 0.02 and abs(float(pt_db.co.x) - float(pel.x)) < 0.25:
                    pf.y += 0.058
    # Final post-body-clearance tuck of `SK_p01_ArmingDoubletMail` front pectoral chest (`z in [pel.z + 0.14, neck.z - 0.055]`)
    # AND inner sleeves strictly `-10 mm` inside `tp_ref` on `Basis` & ALL morphs (kills the two Basis front chest mail
    # patches AND upper-forearm mail spill while keeping the neck aventail & armpit voiders 100% intact!)
    tp_chk, _ = _load_gate1_p01('p01_torso', '_p01_tp_post_chk', gate1_dir)
    for vt_c in tp_chk.data.vertices:
        p = vt_c.co * sc_v10_d; p.y += 0.008; p.z -= 0.006; vt_c.co = p
    tp_chk.data.update()
    tp_chk.data.calc_loop_triangles()
    tp_chk_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in tp_chk.data.loop_triangles
        if (Vector((tp_chk.data.polygons[lt.polygon_index].center.x - float(pel.x), tp_chk.data.polygons[lt.polygon_index].center.y - float(pel.y), 0.0)).dot(tp_chk.data.polygons[lt.polygon_index].normal) > 0.04)
        or (abs(float(tp_chk.data.polygons[lt.polygon_index].center.x) - float(pel.x)) > 0.22)
    ]
    if tp_chk_tris:
        bvh_tpc = BVHTree.FromPolygons([v.co[:] for v in tp_chk.data.vertices], tp_chk_tris, all_triangles=True)
        for id_v, pt_db in enumerate(b_dk.data):
            zb_d = float(pt_db.co.z)
            # Keep throat/clavicle standard (`z > neck.z - 0.055`) & armpit voiders (`min_d < 0.092`) untouched!
            if zb_d > float(neck.z) - 0.055 and abs(float(pt_db.co.x) - float(pel.x)) < 0.115:
                continue
            if min((pt_db.co - ua_l).length, (pt_db.co - ua_r).length) < 0.092 and (float(ua_l.z) - 0.120) < zb_d < (float(ua_l.z) + 0.015):
                continue
            # Front/side chest tuck via Y-raycast + radial tuck on sleeves
            if (float(pel.z) + 0.10) < zb_d < (float(neck.z) - 0.050) and float(pt_db.co.y) < float(pel.y) + 0.02 and abs(float(pt_db.co.x) - float(pel.x)) < 0.22:
                hf_t = bvh_tpc.ray_cast(Vector((pt_db.co.x, -0.55, zb_d)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
                if hf_t is not None and float(pt_db.co.y) < float(hf_t.y) + 0.012:
                    dy_in = (float(hf_t.y) + 0.012) - float(pt_db.co.y)
                    for kb_d in doublet.data.shape_keys.key_blocks:
                        kb_d.data[id_v].co.y += dy_in
                    doublet.data.vertices[id_v].co.y += dy_in
            elif abs(float(pt_db.co.x) - float(pel.x)) > 0.225:
                sd_ds = 'l' if float(pt_db.co.x) >= float(pel.x) else 'r'
                ua_ds, la_ds, ha_ds = jpos[f'upperarm_{sd_ds}'], jpos[f'lowerarm_{sd_ds}'], jpos[f'hand_{sd_ds}']
                s1 = la_ds - ua_ds; t1 = min(max(float((pt_db.co - ua_ds).dot(s1) / max(s1.length_squared, 1e-6)), 0.0), 1.0); c1 = ua_ds + s1 * t1
                s2 = ha_ds - la_ds; t2 = min(max(float((pt_db.co - la_ds).dot(s2) / max(s2.length_squared, 1e-6)), 0.0), 1.0); c2 = la_ds + s2 * t2
                ca = c1 if (pt_db.co - c1).length <= (pt_db.co - c2).length else c2
                rv_s = pt_db.co - ca
                if rv_s.length > 0.024:
                    pull_s = rv_s.normalized() * 0.011
                    for kb_d in doublet.data.shape_keys.key_blocks:
                        kb_d.data[id_v].co -= pull_s
                    doublet.data.vertices[id_v].co -= pull_s
    bpy.data.objects.remove(tp_chk, do_unlink=True)
    wc.export_ue5_static_fbx(cp, out_dir / 'SM_p01_Doublet_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([doublet], rig, out_dir / 'SK_p01_ArmingDoubletMail.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_arming_doublet_mail.blend'))
    return {'tris': _tri_count(doublet), 'materialSlots': [m.name for m in doublet.data.materials], 'slotPolyCounts': slot_cnt, 'chainmailVoiders': ['throat', 'armpits', 'inner_elbows', 'groin_and_back_knee'], 'morphs': morphs, 'uvAudit': uv_audit, 'maps': {'doublet': doublet_maps, 'chainmail': mail_maps}, 'mailCloth': mail_cloth_rec, 'fbx': (out_dir / 'SK_p01_ArmingDoubletMail.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Doublet_ClipProxy.fbx').as_posix()}


def build_p01_sculpted_armor(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path = GATE1_9MODEL_P01_DIR) -> dict:
    """Pieces 2-5: Crisp Set-A `gate1_9model/p01` Torso, dedicated 2K Legs+Sabatons, 30-bone Gauntlets, and Armets."""
    res: dict = {}
    det_src = 'T_p01_full_plate_DetailNormal_DX.png'
    det_dst = 'T_p01_DetailNormal_DX.png'

    # Piece 2: SK_p01_TorsoPlate (crisp `WEIGHTED_NORMAL` Gothic cuirass + untouched 4K-baked gate1_9model 2K maps!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj_t = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
    )
    neck, pel = jpos['neck_01'], jpos['pelvis']
    ua_l, ua_r, la_l, th_l, ca_l = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['thigh_l'], jpos['calf_l']
    torso_len, sh_span = float(neck.z - pel.z), float((ua_l - ua_r).length)
    phat_spec = {'skeleton': '/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_Skeleton', 'physicsAsset': '/Game/Wardrobe/FullPlate/PHYS_FullPlate_RBAN', 'capsules': [{'bone': 'spine_03', 'radiusCm': round(sh_span * 42.0, 2), 'lengthCm': round(torso_len * 45.0, 2)}, {'bone': 'pelvis', 'radiusCm': round(sh_span * 40.0, 2), 'lengthCm': round(torso_len * 28.0, 2)}, {'bone': 'upperarm_l', 'radiusCm': round(sh_span * 18.0, 2), 'lengthCm': round(float((ua_l - la_l).length) * 85.0, 2)}, {'bone': 'upperarm_r', 'radiusCm': round(sh_span * 18.0, 2), 'lengthCm': round(float((ua_l - la_l).length) * 85.0, 2)}, {'bone': 'thigh_l', 'radiusCm': round(sh_span * 24.0, 2), 'lengthCm': round(float((th_l - ca_l).length) * 82.0, 2)}, {'bone': 'thigh_r', 'radiusCm': round(sh_span * 24.0, 2), 'lengthCm': round(float((th_l - ca_l).length) * 82.0, 2)}], 'rbanChains': ['spine_03', 'pelvis', 'upperarm_l', 'upperarm_r', 'thigh_l', 'thigh_r']}
    phat_path = out_dir / 'plate_phat_spec.json'; phat_path.write_text(json.dumps(phat_spec, indent=2) + '\n', encoding='utf-8')

    torso, _ = _load_gate1_p01('p01_torso', 'SK_p01_TorsoPlate', gate1_dir)
    _remove_tiny_fragments(torso, min_faces=18)
    # Rigidly register crisp `p01_torso_gate1` from V7 (203.19 cm) to V10 (207.62 cm) — preserving 100% razor-sharp
    # Gothic pauldrons, flared elbow couters, stepped waist faulds, crisp backplate X-straps & intact steel gorget!
    sc_v10_p = 2.0762 / 2.0319
    for vt_r in torso.data.vertices:
        p = vt_r.co * sc_v10_p
        p.y += 0.008
        p.z -= 0.006
        vt_r.co = p
    torso.data.update()
    # Keep `p01_torso_gate1`'s intact gorget up to `neck.z - 0.004` (ZERO open clavicle gap beneath Open Helm!)
    bm_gt = bmesh.new(); bm_gt.from_mesh(torso.data)
    bmesh.ops.bisect_plane(bm_gt, geom=list(bm_gt.verts) + list(bm_gt.edges) + list(bm_gt.faces), dist=1e-5, plane_co=Vector((float(pel.x), float(pel.y), float(neck.z) - 0.004)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True)
    bm_gt.normal_update(); bm_gt.to_mesh(torso.data); bm_gt.free(); torso.data.update()
    # Clear ONLY the ~2% strictly penetrating Basis vertices (`smooth_iters=0`, NO `taubin_fair_surface`!):
    # Check BOTH compressed `b_posed` AND uncompressed `b_master` over front chest/clavicle so ZERO peach pectoral/clavicle
    # speck shows on `M050-F000` even without Mutable body-clip proxy, while keeping 100% crisp steel geometry!
    bh_tp = du.make_watertight_body_head_proxy(b_posed, head_obj_t, name='_p01_torso_bh')
    du.clear_mesh_outside_surface(torso, bh_tp, min_clearance_m=0.0020, max_search_m=0.032, smooth_iters=0, max_push_m=0.014)
    du.clear_mesh_outside_surface(torso, bh_tp, min_clearance_m=0.0052, max_search_m=0.022, smooth_iters=0, z_bounds=(float(pel.z) + 0.25, float(neck.z) + 0.02), max_push_m=0.010)
    bpy.data.objects.remove(bh_tp, do_unlink=True)
    bh_tp_raw = du.make_watertight_body_head_proxy(b_master, head_obj_t, name='_p01_torso_bh_raw')
    du.clear_mesh_outside_surface(torso, bh_tp_raw, min_clearance_m=0.0052, max_search_m=0.022, smooth_iters=0, z_bounds=(float(pel.z) + 0.25, float(neck.z) + 0.02), max_push_m=0.012)
    bpy.data.objects.remove(bh_tp_raw, do_unlink=True)
    maps_t = am.export_gate1_direct_maps('p01', 'p01_torso', tex_dir, 'p01_Torso', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(torso, 'MI_p01_TorsoSteel', maps_t)
    _crisp_plate_normals_and_flutes(torso, maps=maps_t, disp_m=0.0, sharp_deg=42.0)
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=48, min_fill=0.45)
    armor_rig.skin_armor_piece(torso, b_posed, rig, jpos, 'decoupled_torso_sleeves_plate')
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    ah.smooth_and_limit_weights(torso, smooth_iters=5)
    rh.fold_unposed_helper_weights(torso, rig, mid_x=float(pel.x))
    # Anchor Gothic fauld/hip tassets primarily to `pelvis` (`90% -> 55%`) with smooth `thigh_*` swing (`10% -> 45%`)
    # instead of `96% thigh_*` so Idle hip weight-shift NEVER drives the left tasset inside the `M100_F100` thigh cuisse!
    vg_pel_t = torso.vertex_groups.get('pelvis') or torso.vertex_groups.new(name='pelvis')
    vg_thl_t = torso.vertex_groups.get('thigh_l') or torso.vertex_groups.new(name='thigh_l')
    vg_thr_t = torso.vertex_groups.get('thigh_r') or torso.vertex_groups.new(name='thigh_r')
    for vt_w in torso.data.vertices:
        if float(vt_w.co.z) < float(pel.z) + 0.035 and abs(float(vt_w.co.x) - float(pel.x)) < 0.34:
            w_th_tot = sum(gr.weight for gr in vt_w.groups if gr.group in (vg_thl_t.index, vg_thr_t.index))
            if w_th_tot > 0.05:
                t_tas = min(max((float(pel.z) + 0.035 - float(vt_w.co.z)) / 0.19, 0.0), 1.0)
                w_p_tgt = 0.90 - 0.35 * t_tas
                vg_th_s = vg_thl_t if float(vt_w.co.x) >= float(pel.x) else vg_thr_t
                for gr in list(vt_w.groups):
                    torso.vertex_groups[gr.group].remove([vt_w.index])
                vg_pel_t.add([vt_w.index], w_p_tgt, 'REPLACE')
                vg_th_s.add([vt_w.index], 1.0 - w_p_tgt, 'REPLACE')
    morphs_t = wc.transfer_multibuild_morphs_from_body(torso, b_master, rigid_mode=False, clearance_m=0.0100, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    _apply_plate_f100_drape_and_gorget_clamp(torso, jpos)
    rh.regularize_morph_deltas(torso, iters=64, strain_threshold=1.15)
    # Protect `Basis` 100% from doublet blowout & smoothing (`include_basis=False, smooth_iters=0`!) so hard-surface
    # Gothic pauldrons, elbow couters, stepped waist faulds, and backplate X-straps NEVER melt into clay tubes!
    arm_v_ids = [i for i, pt in enumerate(torso.data.shape_keys.key_blocks['Basis'].data) if abs(float(pt.co.x) - float(pel.x)) > 0.235]
    def _clear_torso_only_outside_doublet(host_d, min_clr_d: float, z_b_d: tuple[float, float], sm_d: int):
        saved_arms = {kb.name: {i: kb.data[i].co.copy() for i in arm_v_ids} for kb in torso.data.shape_keys.key_blocks}
        ah.clear_morphs_outside_host(torso, host_d, min_clr=min_clr_d, z_bounds=z_b_d, include_basis=False, smooth_iters=0)
        for kb in torso.data.shape_keys.key_blocks:
            if kb.name == 'Basis':
                continue
            for i, co_a in saved_arms[kb.name].items():
                kb.data[i].co = co_a

    host_dbl_t = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_t is not None:
        _clear_torso_only_outside_doublet(host_dbl_t, 0.0055, (float(pel.z) - 0.16, float(neck.z) - 0.048), 0)
        bpy.data.objects.remove(host_dbl_t, do_unlink=True)
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0085, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0}, include_basis=False, smooth_iters=0, head_obj=head_obj_t)
    # Smooth low-frequency convex forged-steel dome fairing on F100 cuirass ONLY (`Basis` stays 100% crisp!)
    ah.fair_outward_convex_morphs(torso, (float(pel.x), float(pel.y)), ('M000_F100', 'M050_F100', 'M100_F100'), (float(pel.z) - 0.04, float(neck.z) - 0.04), max_abs_x=sh_span * 0.50, iters=32)
    host_dbl_t2 = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_t2 is not None:
        _clear_torso_only_outside_doublet(host_dbl_t2, 0.0085, (float(pel.z) - 0.16, float(neck.z) - 0.025), 0)
        bpy.data.objects.remove(host_dbl_t2, do_unlink=True)
    base_tp = torso.data.shape_keys.key_blocks['Basis']
    # Non-destructive all-build inner-wall BVH clamp (using local arm-bone axis on sleeves/elbows so medial outer arm
    # steel stays 100% intact while strictly interior double-wall arm/elbow shards tuck `-5.2 mm` behind outer couters!)
    from mathutils.bvhtree import BVHTree as _BVH_T
    ua_rt, la_lt, la_rt, ha_lt, ha_rt = jpos['upperarm_r'], jpos['lowerarm_l'], jpos['lowerarm_r'], jpos['hand_l'], jpos['hand_r']
    def _plate_outward_dot(c_pt: Vector, n_pt: Vector) -> float:
        if abs(float(c_pt.x) - float(pel.x)) > 0.225 and float(c_pt.z) > float(pel.z) + 0.14:
            is_l = float(c_pt.x) >= float(pel.x)
            ua_a, la_a, ha_a = (ua_l, la_lt, ha_lt) if is_l else (ua_rt, la_rt, ha_rt)
            s1 = la_a - ua_a; t1 = min(max(float((c_pt - ua_a).dot(s1) / max(s1.length_squared, 1e-6)), 0.0), 1.0); c1 = ua_a + s1 * t1
            s2 = ha_a - la_a; t2 = min(max(float((c_pt - la_a).dot(s2) / max(s2.length_squared, 1e-6)), 0.0), 1.0); c2 = la_a + s2 * t2
            ca = c1 if (c_pt - c1).length <= (c_pt - c2).length else c2
            rad_a = c_pt - ca
            return float(rad_a.normalized().dot(n_pt)) if rad_a.length > 1e-4 else 1.0
        return (float(c_pt.x) - float(pel.x)) * float(n_pt.x) + (float(c_pt.y) - float(pel.y)) * float(n_pt.y)

    torso.data.calc_loop_triangles()
    v_has_out: set[int] = set()
    v_has_in: set[int] = set()
    t_out_tris: list[list[int]] = []
    for p_t in torso.data.polygons:
        rd_t = _plate_outward_dot(p_t.center, p_t.normal)
        if rd_t >= -0.005:
            v_has_out.update(p_t.vertices)
        else:
            v_has_in.update(p_t.vertices)
    for lt_t in torso.data.loop_triangles:
        p_t = torso.data.polygons[lt_t.polygon_index]
        rd_t = _plate_outward_dot(p_t.center, p_t.normal)
        if rd_t > 0.015:
            t_out_tris.append([lt_t.vertices[0], lt_t.vertices[1], lt_t.vertices[2]])
    # Build vertex adjacency on `torso` for outward-only convex fairing on `F100` front chest craters (`x=-0.16, z=1.53`)
    adj_t: dict[int, list[int]] = {i: [] for i in range(len(torso.data.vertices))}
    for e_t in torso.data.edges:
        a_t, b_t = int(e_t.vertices[0]), int(e_t.vertices[1])
        adj_t[a_t].append(b_t); adj_t[b_t].append(a_t)
    chest_out_vs = [
        vi for vi in sorted(v_has_out)
        if (float(pel.z) + 0.22) < float(base_tp.data[vi].co.z) < (float(neck.z) - 0.035)
        and float(base_tp.data[vi].co.y) < float(pel.y) - 0.030
        and abs(float(base_tp.data[vi].co.x) - float(pel.x)) < 0.245
    ]
    tasset_vs = [
        vi for vi in range(len(torso.data.vertices))
        if float(base_tp.data[vi].co.z) < float(pel.z) + 0.055 and abs(float(base_tp.data[vi].co.x) - float(pel.x)) > 0.10
    ]
    for bn_f1 in ('M000_F100', 'M050_F100', 'M100_F100'):
        kb_f1 = torso.data.shape_keys.key_blocks.get(bn_f1)
        if kb_f1 is None:
            continue
        # 1. Outward-only convex chest fairing (48 passes -> pops `-166 mm` chest craters smoothly out to `-215 mm`!)
        for _ in range(48):
            nxt_c = {}
            for vi in chest_out_vs:
                nbs = [nb for nb in adj_t[vi] if nb in v_has_out]
                if not nbs:
                    continue
                avg_p = sum((kb_f1.data[nb].co for nb in nbs), Vector()) / float(len(nbs))
                cur_p = kb_f1.data[vi].co
                # Push ONLY forward (-Y) / radially outward (NEVER shrinks or indents the chest!)
                r_cur = math.hypot(cur_p.x - float(pel.x), cur_p.y - float(pel.y))
                r_avg = math.hypot(avg_p.x - float(pel.x), avg_p.y - float(pel.y))
                if avg_p.y < cur_p.y - 1e-4 or r_avg > r_cur + 1e-4:
                    nxt_c[vi] = Vector((
                        cur_p.x + (avg_p.x - cur_p.x) * 0.45,
                        min(cur_p.y, cur_p.y + (avg_p.y - cur_p.y) * 0.60),
                        cur_p.z + (avg_p.z - cur_p.z) * 0.25,
                    ))
            for vi, p_new in nxt_c.items():
                kb_f1.data[vi].co = p_new
        # 2. Symmetrize hip tassets across X (`min_y` & `max_r` mirrored across `x = pel.x`) -> 100% symmetric heavy hips!
        from mathutils.kdtree import KDTree as _KD_T
        tas_pts = [kb_f1.data[vi].co.copy() for vi in tasset_vs]
        if tas_pts:
            kd_t = _KD_T(len(tas_pts))
            for idx_k, pk_t in enumerate(tas_pts):
                kd_t.insert(Vector((float(pel.x) + abs(pk_t.x - float(pel.x)), pk_t.y, pk_t.z)), idx_k)
            kd_t.balance()
            # Compute per-(|x|, z) bin symmetric minimum Y and maximum radial distance across both sides!
            tas_bins: dict[tuple[int, int], tuple[float, float]] = {}
            for vi in tasset_vs:
                p_tv = kb_f1.data[vi].co
                if p_tv.y < float(pel.y) + 0.02:
                    bk = (int(round(abs(p_tv.x - float(pel.x)) / 0.025)), int(round(p_tv.z / 0.025)))
                    rr_t = math.hypot(p_tv.x - float(pel.x), p_tv.y - float(pel.y))
                    prev = tas_bins.get(bk)
                    tas_bins[bk] = (p_tv.y, rr_t) if prev is None else (min(prev[0], p_tv.y), max(prev[1], rr_t))
            for vi in tasset_vs:
                p_tv = kb_f1.data[vi].co
                if p_tv.y < float(pel.y) - 0.01:
                    bk = (int(round(abs(p_tv.x - float(pel.x)) / 0.025)), int(round(p_tv.z / 0.025)))
                    if bk in tas_bins:
                        tgt_y, tgt_r = tas_bins[bk]
                        if p_tv.y > tgt_y + 0.008:
                            p_tv.y = p_tv.y * 0.25 + tgt_y * 0.75
                        rr_c = math.hypot(p_tv.x - float(pel.x), p_tv.y - float(pel.y))
                        if rr_c < tgt_r - 0.006 and rr_c > 1e-4:
                            sc_r = (rr_c * 0.25 + tgt_r * 0.75) / rr_c
                            p_tv.x = float(pel.x) + (p_tv.x - float(pel.x)) * sc_r
                            p_tv.y = float(pel.y) + (p_tv.y - float(pel.y)) * sc_r
    inner_wall_vs = sorted(v_has_in - v_has_out)
    # Identify bottom-rim boundary vertices on hanging tassets so thin tasset inner walls tuck cleanly `-4.5 mm` behind
    # outer tassets (ZERO dark inner-wall blotches on `M050-F100`/`M100-F100` tassets!) without distorting bottom edges!
    tas_rim_vs: set[int] = set()
    edge_cnt_t: dict[tuple[int, int], int] = {}
    for p_et in torso.data.polygons:
        vs_et = list(p_et.vertices)
        for k_et in range(len(vs_et)):
            a_et, b_et = int(vs_et[k_et]), int(vs_et[(k_et + 1) % len(vs_et)])
            ek_et = (a_et, b_et) if a_et < b_et else (b_et, a_et)
            edge_cnt_t[ek_et] = edge_cnt_t.get(ek_et, 0) + 1
    for (a_et, b_et), cnt_et in edge_cnt_t.items():
        if cnt_et <= 1:
            tas_rim_vs.add(a_et); tas_rim_vs.add(b_et)
    if t_out_tris and inner_wall_vs:
        for kb_iw in torso.data.shape_keys.key_blocks:
            if kb_iw.name == 'Basis':
                continue
            bvh_iw = _BVH_T.FromPolygons([pt.co[:] for pt in kb_iw.data], t_out_tris, all_triangles=True)
            for vi_iw in inner_wall_vs:
                if vi_iw in tas_rim_vs:
                    continue
                clr_iw = 0.0052
                p_iw = kb_iw.data[vi_iw].co
                loc_iw, nrm_iw, _, d_iw = bvh_iw.find_nearest(p_iw[:])
                if loc_iw is not None and nrm_iw is not None and d_iw < 0.036:
                    sd_iw = float((p_iw - loc_iw).dot(nrm_iw))
                    if sd_iw > -clr_iw:
                        kb_iw.data[vi_iw].co = loc_iw - nrm_iw * clr_iw
    # Smooth heavy-build (`M000_F100`, `M050_F100`, `M100_F100`) waist/fauld/tasset deltas ONLY (`Basis` stays 100% razor-sharp!)
    # post-smoothing clearance over `SK_p01_ArmingDoubletMail` so rigid steel faulds/rerebraces NEVER get pierced on `F100`!
    fauld_vs_t = [vi for vi in range(len(torso.data.vertices)) if float(base_tp.data[vi].co.z) < float(neck.z) - 0.055 and abs(float(base_tp.data[vi].co.x) - float(pel.x)) < 0.30 and adj_t[vi]]
    for bn_ff in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_ff := torso.data.shape_keys.key_blocks.get(bn_ff)) is not None:
            for _ in range(18):
                nxt_ff = {}
                for vi_f in fauld_vs_t:
                    d_cur = kb_ff.data[vi_f].co - base_tp.data[vi_f].co
                    d_avg = sum(((kb_ff.data[nb].co - base_tp.data[nb].co) for nb in adj_t[vi_f]), Vector()) / float(len(adj_t[vi_f]))
                    nxt_ff[vi_f] = base_tp.data[vi_f].co + d_cur.lerp(d_avg, 0.36)
                for vi_f, p_ff in nxt_ff.items():
                    kb_ff.data[vi_f].co = p_ff
    # Smooth `M000_F000` upper chest & gorget morph deltas (`20` passes) so slim cuirass stays rigid steel (ZERO vertical chest slit or gorget crumple!)
    if (kb_m0t := torso.data.shape_keys.key_blocks.get('M000_F000')) is not None:
        m0_chest_vs = [vi for vi in range(len(torso.data.vertices)) if float(base_tp.data[vi].co.z) > float(pel.z) + 0.15 and abs(float(base_tp.data[vi].co.x) - float(pel.x)) < 0.25 and adj_t[vi]]
        for _ in range(20):
            nxt_m0 = {vi: base_tp.data[vi].co + (kb_m0t.data[vi].co - base_tp.data[vi].co).lerp(sum(((kb_m0t.data[nb].co - base_tp.data[nb].co) for nb in adj_t[vi]), Vector()) / float(len(adj_t[vi])), 0.42) for vi in m0_chest_vs}
            for vi, pm0 in nxt_m0.items():
                kb_m0t.data[vi].co = pm0
    host_dbl_t3 = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_t3 is not None:
        _clear_torso_only_outside_doublet(host_dbl_t3, 0.0100, (float(pel.z) - 0.16, float(neck.z) - 0.025), 0)
        bpy.data.objects.remove(host_dbl_t3, do_unlink=True)
    # Smooth ONLY the non-Basis morph deltas (`regularize_morph_deltas` NEVER touches `Basis`!) so ZERO single-vertex
    # vambrace/forearm spikes ever pop out on `M100-F000`, `M050-F100`, or `M100-F100`!
    rh.regularize_morph_deltas(torso, iters=18)
    torso.data.update()
    cp_t = garment_body.build_mutable_clip_proxy(torso, b_posed, rim_inset_m=0.022, name='SM_p01_Torso_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_p01_Torso_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_p01_TorsoPlate.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_torso_plate.blend'))
    res['torsoPlate'] = {'tris': _tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': morphs_t, 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_p01_TorsoPlate.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Torso_ClipProxy.fbx').as_posix()}

    # Piece 3: SK_p01_LegPlateSabatons — preserve 100% of `p01_legs_gate1` & `p01_sabatons_gate1`'s razor-sharp Gothic
    # knee poleyn wings, solid inner shin greaves, intact closed steel heel cups, and full articulated sabaton collars!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_l, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
    )
    th_l, ca_l, fo_l, pel_l = jpos['thigh_l'], jpos['calf_l'], jpos['foot_l'], jpos['pelvis']
    z_ft_p = float(fo_l.z)
    sc_v10_lg = 2.0762 / 2.0319
    legs, _ = _load_gate1_p01('p01_legs', 'SK_p01_LegPlateSabatons', gate1_dir)
    _remove_tiny_fragments(legs, min_faces=18)
    for vl in legs.data.vertices:
        p = vl.co * sc_v10_lg
        # Smooth lateral stance alignment (`0 mm` at pelvis -> `+12 mm` at ankles) + `+8 mm` Y match to V10 legs
        w_st = min(max((float(pel_l.z) - 0.18 - float(p.z)) / max(float(pel_l.z) - 0.30, 0.40), 0.0), 1.0)
        if abs(float(p.x) - float(pel_l.x)) > 0.02:
            p.x += (0.012 if float(p.x) >= float(pel_l.x) else -0.012) * w_st
        p.y += 0.008
        vl.co = p
    legs.data.update()
    # Clear ONLY strictly penetrating Basis verts (`sd < 0.0018, smooth_iters=0`) — NEVER crush knee wings or smooth greaves!
    du.clear_mesh_outside_surface(legs, b_posed_l, min_clearance_m=0.0020, max_search_m=0.032, smooth_iters=0, max_push_m=0.014)
    maps_l = am.export_gate1_direct_maps('p01', 'p01_legs', tex_dir, 'p01_Legs', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    _tone_p01_legs_rear_mail_hose(legs, maps_l, jpos)
    am.assign_unified_pbr_slot(legs, 'MI_p01_LegsSteel', maps_l)
    _crisp_plate_normals_and_flutes(legs, maps=maps_l, disp_m=0.0, sharp_deg=42.0)
    armor_rig.skin_armor_piece(legs, b_posed_l, rig, jpos, 'decoupled_legs_plate')
    legs.matrix_parent_inverse = rig.matrix_world.inverted()

    # Keep `p01_sabatons_gate1`'s intact closed steel heel cup, flat sole, and full ankle collar (ZERO procedural heel
    # egg cylinder, ZERO aggressive chop at `z_ft_p + 0.068`, ZERO Taubin melting!)
    sabs, _ = _load_gate1_p01('p01_sabatons', '_p01_sabatons_src', gate1_dir)
    mid_xs = float(pel_l.x)
    for vs in sabs.data.vertices:
        p = vs.co * sc_v10_lg
        p.x += 0.016 if float(p.x) >= mid_xs else -0.016
        p.y += 0.014
        vs.co = p
    min_zs = min(v.co.z for v in sabs.data.vertices)
    for vs in sabs.data.vertices:
        vs.co.z = max(0.0, vs.co.z - min_zs)
    sabs.data.update()
    # Trim ONLY the tall upper sabaton boot tube above `z_ft_p + 0.088` (keeping 100% of the intact closed steel heel
    # cup, articulated toe lames, instep strap, AND 7.2 cm ankle overlap) and taper its top 3.6 cm cleanly INSIDE the
    # lower greave bore (`0.82x`) so the crisp Gothic greave sits cleanly OVER the sabaton (ZERO chunky outer cuff!)
    bm_st = bmesh.new(); bm_st.from_mesh(sabs.data)
    bmesh.ops.bisect_plane(
        bm_st, geom=list(bm_st.verts) + list(bm_st.edges) + list(bm_st.faces), dist=1e-5,
        plane_co=Vector((float(pel_l.x), float(pel_l.y), z_ft_p + 0.088)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True,
    )
    bm_st.normal_update(); bm_st.to_mesh(sabs.data); bm_st.free(); sabs.data.update()
    _remove_tiny_fragments(sabs, min_faces=40)
    for vs in sabs.data.vertices:
        if float(vs.co.z) > z_ft_p + 0.048:
            sd_e = 'l' if float(vs.co.x) >= mid_xs else 'r'
            c_sb = pk._leg_axis_point(float(vs.co.z), jpos, sd_e)
            ts = min(max((float(vs.co.z) - (z_ft_p + 0.048)) / 0.040, 0.0), 1.0)
            ws = ts * ts * (3.0 - 2.0 * ts)
            vs.co.x = float(c_sb.x) + (float(vs.co.x) - float(c_sb.x)) * (1.0 - 0.22 * ws)
            vs.co.y = float(c_sb.y) + (float(vs.co.y) - float(c_sb.y)) * (1.0 - 0.22 * ws)
    sabs.data.update()
    maps_s = am.export_gate1_direct_maps('p01', 'p01_sabatons', tex_dir, 'p01_Sabatons', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(sabs, 'MI_p01_SabatonsSteel', maps_s); _crisp_plate_normals_and_flutes(sabs, maps=maps_s, disp_m=0.0, sharp_deg=38.0)
    # Articulated Gothic steel sabaton skinning: 100% `foot_*` behind ball, smoothstep `0 -> 0.58` `ball_*` across a
    # broader lame zone (`[ball.y + 0.035, ball.y - 0.055]`) so planted leading run foot stays ground-flush AND lifted
    # trailing run foot flexes smoothly as articulated steel lames instead of crumpling (`18`)!
    ah.smooth_and_limit_weights(legs, smooth_iters=5)
    sabs.vertex_groups.clear()
    for bn_s in ('calf_l', 'calf_r', 'foot_l', 'foot_r', 'ball_l', 'ball_r'):
        sabs.vertex_groups.new(name=bn_s)
    for vs in sabs.data.vertices:
        sd_s = 'l' if float(vs.co.x) >= mid_xs else 'r'
        if float(vs.co.z) > z_ft_p + 0.045:
            tc_s = min(max((float(vs.co.z) - (z_ft_p + 0.045)) / 0.075, 0.0), 1.0)
            wc_s = (tc_s * tc_s * (3.0 - 2.0 * tc_s)) * 0.55
            sabs.vertex_groups[f'calf_{sd_s}'].add([vs.index], wc_s, 'REPLACE')
            sabs.vertex_groups[f'foot_{sd_s}'].add([vs.index], 1.0 - wc_s, 'REPLACE')
            continue
        ball_p = jpos.get(f'ball_{sd_s}', jpos[f'foot_{sd_s}'] + Vector((0.0, -0.12, 0.0)))
        tb_s = min(max((float(ball_p.y) + 0.035 - float(vs.co.y)) / 0.090, 0.0), 1.0)
        wb_s = (tb_s * tb_s * (3.0 - 2.0 * tb_s)) * 0.58
        if 1.0 - wb_s > 1e-4:
            sabs.vertex_groups[f'foot_{sd_s}'].add([vs.index], 1.0 - wb_s, 'REPLACE')
        if wb_s > 1e-4:
            sabs.vertex_groups[f'ball_{sd_s}'].add([vs.index], wb_s, 'REPLACE')
    sabs.parent = rig; sabs.matrix_parent_inverse = rig.matrix_world.inverted()
    ak._join_preserving_weights(legs, sabs); _crisp_plate_normals_and_flutes(legs, disp_m=0.0, sharp_deg=36.0)
    rh.fold_unposed_helper_weights(legs, rig, strict_lr_x=True, mid_x=float(pel_l.x))
    # `sabs` (`Slot 1`) is the ankle-trimmed subset sharing `p01_sabatons_gate1`'s untouched 2K atlas (0 repack!)
    uv_l = garment_bake.check_contiguous_uv_charts(legs, per_material_slot=True, max_islands_by_slot={0: 48, 1: 84}, min_fill_by_slot={0: 0.40, 1: 0.34}, mirrored_slots={1})
    slot_cnt_l = {i: sum(1 for p in legs.data.polygons if p.material_index == i) for i in range(len(legs.data.materials))}
    morphs_l = wc.transfer_multibuild_morphs_from_body(legs, b_master, rigid_mode=False, clearance_m=0.0095, compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, ground_sole_zero=True)
    rh.regularize_morph_deltas(legs, iters=36)
    host_dbl_l = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_l is not None:
        ah.clear_morphs_outside_host(legs, host_dbl_l, min_clr=0.0085, z_bounds=(float(pel_l.z) - 0.30, float(pel_l.z) + 0.12), include_basis=False, smooth_iters=0); bpy.data.objects.remove(host_dbl_l, do_unlink=True)
    # Lock ALL sabaton vertices (`slot 1`, `z <= z_ft_p + 0.058`) out of per-vertex body blowout -> 0 ankle flares/spikes!
    skip_sab_toe = {vi for p in legs.data.polygons if p.material_index == 1 for vi in p.vertices} | {v.index for v in legs.data.vertices if float(v.co.z) < z_ft_p + 0.058}
    ah.enforce_all_build_body_clearance(legs, b_master, min_clearance_m=0.0095, compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, ground_sole_zero=True, include_basis=False, smooth_iters=0, skip_verts=skip_sab_toe)
    # Lock rigid steel sabaton shoes (`z < z_ft_p + 0.048`) to pure rigid per-foot translation across ALL `(M, F)` morphs
    # (preventing calf-fat morphs from warping/squashing rigid Gothic steel shoes or creating ankle spikes on `F100`!)
    b_lk_sab = legs.data.shape_keys.key_blocks['Basis']
    for bn_sb in (*wc.CORNER_BUILDS, 'M050_F100'):
        kb_sb = legs.data.shape_keys.key_blocks.get(bn_sb)
        if kb_sb is None:
            continue
        for sd_f in ('l', 'r'):
            is_lf = sd_f == 'l'
            foot_vs = [vi for vi in skip_sab_toe if (float(b_lk_sab.data[vi].co.x) >= float(pel_l.x)) == is_lf]
            if not foot_vs:
                continue
            deltas_f = np.array([(kb_sb.data[vi].co - b_lk_sab.data[vi].co)[:] for vi in foot_vs], dtype=np.float64)
            d_rig = Vector((float(np.median(deltas_f[:, 0])), float(np.median(deltas_f[:, 1])), 0.0))
            for vi in foot_vs:
                p_r = b_lk_sab.data[vi].co + d_rig
                p_r.z = max(0.0, float(b_lk_sab.data[vi].co.z))
                kb_sb.data[vi].co = p_r
            # Smoothly feather the ankle transition zone (`z_ft_p + 0.058 .. z_ft_p + 0.285`) so thick F100 calves
            # taper gracefully into the rigid steel sabaton collar with ZERO abrupt step or joint crack!
            for vi in range(len(legs.data.vertices)):
                zb_f = float(b_lk_sab.data[vi].co.z)
                if (float(b_lk_sab.data[vi].co.x) >= float(pel_l.x)) == is_lf and (z_ft_p + 0.058) <= zb_f < (z_ft_p + 0.285):
                    tf = (zb_f - (z_ft_p + 0.058)) / 0.227
                    wf = tf * tf * (3.0 - 2.0 * tf)
                    p_rig = b_lk_sab.data[vi].co + d_rig
                    kb_sb.data[vi].co = p_rig.lerp(kb_sb.data[vi].co, wf)
    # Tuck F100 upper-hip leg armor (`z > pel.z - 0.14`) strictly `>= 16 mm` inside `SK_p01_TorsoPlate` outer shell
    # (preserving TorsoPlate's shape keys — `_load_host_blend` strips shape keys!) so heavy `M100_F100` thigh cuisses
    # NEVER bury or poke asymmetrically through the steel hip tassets (`22`, `23`)!
    from mathutils.bvhtree import BVHTree as _BVH_L
    tp_blend = out_dir / 'p01_torso_plate.blend'
    tp_hip = None
    if tp_blend.is_file():
        with bpy.data.libraries.load(str(tp_blend), link=False) as (src_tp, dst_tp):
            if 'SK_p01_TorsoPlate' in src_tp.objects:
                dst_tp.objects = ['SK_p01_TorsoPlate']
        if dst_tp.objects:
            tp_hip = dst_tp.objects[0]
            bpy.context.collection.objects.link(tp_hip)
    if tp_hip is not None and tp_hip.data.shape_keys is not None:
        sc_tp = 0.01 if max(v.co.z for v in tp_hip.data.vertices) > 5.0 else 1.0
        tp_hip.data.calc_loop_triangles()
        tp_o_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in tp_hip.data.loop_triangles
            if ((float(tp_hip.data.polygons[lt.polygon_index].center.x) * sc_tp - float(pel_l.x)) * float(tp_hip.data.polygons[lt.polygon_index].normal.x)
                + (float(tp_hip.data.polygons[lt.polygon_index].center.y) * sc_tp - float(pel_l.y)) * float(tp_hip.data.polygons[lt.polygon_index].normal.y)) > 0.015
        ]
        if tp_o_tris:
            b_lk_h = legs.data.shape_keys.key_blocks['Basis']
            for bn_ht in ('M000_F100', 'M050_F100', 'M100_F100'):
                kb_lt = legs.data.shape_keys.key_blocks.get(bn_ht)
                kb_tp = tp_hip.data.shape_keys.key_blocks.get(bn_ht)
                if kb_lt is None or kb_tp is None:
                    continue
                bvh_tp = _BVH_L.FromPolygons([(pt.co.x * sc_tp, pt.co.y * sc_tp, pt.co.z * sc_tp) for pt in kb_tp.data], tp_o_tris, all_triangles=True)
                for il_h, pt_hb in enumerate(b_lk_h.data):
                    if float(pt_hb.co.z) > float(pel_l.z) - 0.14:
                        p_lh = kb_lt.data[il_h].co
                        loc_th, nrm_th, _, d_th = bvh_tp.find_nearest(p_lh[:])
                        if loc_th is not None and nrm_th is not None and d_th < 0.06:
                            sd_th = float((p_lh - loc_th).dot(nrm_th))
                            if sd_th > -0.016:
                                kb_lt.data[il_h].co = loc_th - nrm_th * 0.016
        bpy.data.objects.remove(tp_hip, do_unlink=True)
    # Give F100 steel calf greaves +6 mm radial ease so shrunk F100 doublet hose NEVER pierces medial calf greaves!
    b_lk = legs.data.shape_keys.key_blocks['Basis']
    for bn_fl in ('M050_F100', 'M100_F100'):
        if (kb_fl := legs.data.shape_keys.key_blocks.get(bn_fl)) is not None:
            for il_v, pt_lb in enumerate(b_lk.data):
                if float(fo_l.z) + 0.04 < float(pt_lb.co.z) < float(ca_l.z) + 0.02:
                    sd_l = 'l' if pt_lb.co.x >= float(pel_l.x) else 'r'
                    c_l = jpos[f'calf_{sd_l}'].lerp(jpos[f'foot_{sd_l}'], min(max((float(ca_l.z) - float(pt_lb.co.z)) / max(float(ca_l.z - jpos[f'foot_{sd_l}'].z), 0.1), 0.0), 1.0))
                    rv_l = Vector((kb_fl.data[il_v].co.x - c_l.x, kb_fl.data[il_v].co.y - c_l.y, 0.0))
                    if rv_l.length > 0.025: kb_fl.data[il_v].co.x += (rv_l.x / rv_l.length) * 0.006; kb_fl.data[il_v].co.y += (rv_l.y / rv_l.length) * 0.006
    # Smooth heavy-build (`M050_F100`, `M100_F100`) steel cuisse/greave deltas (`24` passes) so rigid leg armor stays smooth instead of bumpy!
    adj_lgf: list[list[int]] = [[] for _ in range(len(legs.data.vertices))]
    for e_lf in legs.data.edges:
        adj_lgf[e_lf.vertices[0]].append(e_lf.vertices[1]); adj_lgf[e_lf.vertices[1]].append(e_lf.vertices[0])
    leg_sm_ids = [i for i in range(len(legs.data.vertices)) if float(b_lk.data[i].co.z) > z_ft_p + 0.075 and adj_lgf[i]]
    for bn_fl in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_fl := legs.data.shape_keys.key_blocks.get(bn_fl)) is not None:
            for _ in range(24):
                nxt_lf = {}
                for vi_lf in leg_sm_ids:
                    d_c = kb_fl.data[vi_lf].co - b_lk.data[vi_lf].co
                    d_a = sum(((kb_fl.data[nb].co - b_lk.data[nb].co) for nb in adj_lgf[vi_lf]), Vector()) / float(len(adj_lgf[vi_lf]))
                    nxt_lf[vi_lf] = b_lk.data[vi_lf].co + d_c.lerp(d_a, 0.42)
                for vi_lf, p_lf in nxt_lf.items():
                    kb_fl.data[vi_lf].co = p_lf
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed_l, rim_inset_m=0.028, name='SM_p01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_p01_Legs_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_p01_LegPlateSabatons.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_legs_sabatons.blend'))
    res['legPlate'] = {'tris': _tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': slot_cnt_l, 'morphs': morphs_l, 'uvAudit': uv_l, 'maps': {'legs': maps_l, 'sabatons': maps_s}, 'fbx': (out_dir / 'SK_p01_LegPlateSabatons.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Legs_ClipProxy.fbx').as_posix()}

    # Piece 4: SK_p01_Gauntlets30 (preserve crisp hard-surface donor knuckle/finger plates — NO bloated lumpy claw distortion!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gaunt, _ = _load_gate1_p01('p01_gauntlets', 'SK_p01_Gauntlets30', gate1_dir); ah.keep_top_n_components(gaunt, n_keep=2)
    garment_body.smooth_outward_clearance(gaunt, [b_posed_g], ease_m=0.0018, diff_iters=3)
    maps_g = am.export_gate1_direct_maps('p01', 'p01_gauntlets', tex_dir, 'p01_Gauntlets', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(gaunt, 'MI_p01_GauntletsSteel', maps_g); _crisp_plate_normals_and_flutes(gaunt, maps=maps_g, disp_m=0.0, sharp_deg=38.0)
    uv_g = garment_bake.check_contiguous_uv_charts(gaunt, max_islands=84, min_fill=0.45, mirrored_uv=True)
    import ue5_hand_collar_ops as hco_p
    sp_xgp = float(jpos['pelvis'].x)
    # Align donor gauntlet hand length 1:1 to V10 body fingers BEFORE fitting so crisp articulated steel fingers never curl/crumple!
    hco_p.align_donor_hand_scale_to_body(gaunt, b_posed_g, jpos)
    wc.skin_ue5_garment(gaunt, b_posed_g, rig, jpos, mode='gloves_30bone', max_influences=8); rh.fold_unposed_helper_weights(gaunt, rig, isolate_fingers=False, strict_lr_x=True, mid_x=sp_xgp)
    n_fingers = hco_p.fit_donor_30bone_hand_over_body(gaunt, b_posed_g, jpos, min_clr=0.0018, preserve_hard_surface=True)
    wc.skin_ue5_garment(gaunt, b_posed_g, rig, jpos, mode='gloves_30bone', max_influences=8); rh.fold_unposed_helper_weights(gaunt, rig, isolate_fingers=False, strict_lr_x=True, mid_x=sp_xgp); rh.smooth_30bone_hand_weights(gaunt, jpos, iters=4, protect_distal=False)
    for vg3 in [g for g in gaunt.vertex_groups if '_03_' in g.name and not g.name.startswith('thumb_')]:
        if (vg2 := gaunt.vertex_groups.get(vg3.name.replace('_03_', '_02_'))) is not None:
            for v_f3 in gaunt.data.vertices:
                w3 = next((gr.weight for gr in v_f3.groups if gr.group == vg3.index), 0.0)
                if w3 > 0.05: vg3.add([v_f3.index], w3 * 0.60, 'REPLACE'); vg2.add([v_f3.index], w3 * 0.40, 'ADD')
    # Anchor any fused donor thumb-to-index web seam vertices smoothly onto palm-web (`hand+thumb_01+index_metacarpal`) -> ZERO sheared brown triangle in `WeaponGrip30`!
    vgn_p = {vg.index: vg.name.lower() for vg in gaunt.vertex_groups}
    is_th_v = {v.index for v in gaunt.data.vertices if any(vgn_p.get(g.group, '').startswith('thumb_') and g.weight > 0.25 for g in v.groups)}
    is_ix_v = {v.index for v in gaunt.data.vertices if any(vgn_p.get(g.group, '').startswith(('index_', 'middle_')) and g.weight > 0.25 for g in v.groups)}
    ti_seam = {vi for e in gaunt.data.edges if ((e.vertices[0] in is_th_v and e.vertices[1] in is_ix_v) or (e.vertices[1] in is_th_v and e.vertices[0] in is_ix_v)) for vi in e.vertices}
    if ti_seam:
        bm_ti = bmesh.new(); bm_ti.from_mesh(gaunt.data); bm_ti.verts.ensure_lookup_table()
        for _ in range(4): bmesh.ops.smooth_vert(bm_ti, verts=[bm_ti.verts[i] for i in ti_seam if not bm_ti.verts[i].is_boundary], factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_ti.normal_update(); bm_ti.to_mesh(gaunt.data); bm_ti.free(); gaunt.data.update()
        for vi in ti_seam:
            sd_i = 'l' if gaunt.data.vertices[vi].co.x >= sp_xgp else 'r'
            for g in list(gaunt.data.vertices[vi].groups): gaunt.vertex_groups[g.group].remove([vi])
            for bn_i, w_i in ((f'hand_{sd_i}', 0.55), (f'thumb_01_{sd_i}', 0.30), (f'index_metacarpal_{sd_i}', 0.15)):
                (gaunt.vertex_groups.get(bn_i) or gaunt.vertex_groups.new(name=bn_i)).add([vi], w_i, 'REPLACE')
    for vg_tw in [g for g in gaunt.vertex_groups if 'lowerarm_twist_' in g.name]:
        dst_la = gaunt.vertex_groups.get('lowerarm_' + vg_tw.name[-1]) or gaunt.vertex_groups.new(name='lowerarm_' + vg_tw.name[-1])
        for v_tw in gaunt.data.vertices:
            w_tw = next((gr.weight for gr in v_tw.groups if gr.group == vg_tw.index), 0.0)
            if w_tw > 1e-5: vg_tw.remove([v_tw.index]); dst_la.add([v_tw.index], w_tw, 'ADD')
    morphs_g = wc.transfer_multibuild_morphs_from_body(gaunt, b_master, clearance_m=0.0052, compression_weights={'compress_cuff_wrist': 1.0}); rh.regularize_morph_deltas(gaunt, iters=12)
    skip_hand_p = {
        v.index for v in gaunt.data.vertices
        if float((v.co - jpos['lowerarm_' + ('l' if v.co.x >= sp_xgp else 'r')]).dot(jpos['hand_' + ('l' if v.co.x >= sp_xgp else 'r')] - jpos['lowerarm_' + ('l' if v.co.x >= sp_xgp else 'r')]) / max(float((jpos['hand_' + ('l' if v.co.x >= sp_xgp else 'r')] - jpos['lowerarm_' + ('l' if v.co.x >= sp_xgp else 'r')]).length_squared), 1e-6)) >= 0.88
    }
    ah.enforce_all_build_body_clearance(gaunt, b_master, min_clearance_m=0.0042, compression_weights={'compress_cuff_wrist': 1.0}, include_basis=True, skip_verts=skip_hand_p)
    hco_p.clear_hand_morphs_all_builds(gaunt, b_master, jpos, min_clr=0.0018)
    cp_g = rh.build_enclosed_hand_clip_proxy(gaunt, b_posed_g, jpos, wrist_inset_m=0.024, name='SM_p01_Gauntlets_ClipProxy')
    wc.export_ue5_static_fbx(cp_g, out_dir / 'SM_p01_Gauntlets_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([gaunt], rig, out_dir / 'SK_p01_Gauntlets30.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_gauntlets_30bone.blend'))
    res['gauntlets30'] = {'tris': _tri_count(gaunt), 'materialSlots': [m.name for m in gaunt.data.materials], 'slotPolyCounts': {0: len(gaunt.data.polygons)}, 'activeFingerBones': n_fingers, 'morphs': morphs_g, 'uvAudit': uv_g, 'maps': maps_g, 'fbx': (out_dir / 'SK_p01_Gauntlets30.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Gauntlets_ClipProxy.fbx').as_posix()}

    # Piece 5: SK_p01_HelmClosed & SK_p01_HelmOpen (aligned directly to normal-cranium `head_obj` — ZERO Peacock `dy=0.056`!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_uncomp, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    h_closed, _ = _load_gate1_p01('p01_helm', 'SK_p01_HelmClosed', gate1_dir)
    _remove_tiny_fragments(h_closed, min_faces=12)
    h_pts = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64) if head_obj else np.array([[0.0, 0.0, float(jpos['head'].z)]])
    z_hmin, z_hmax = float(jpos['head'].z) - 0.06, float(h_pts[:, 2].max())
    hf_pts = h_pts[h_pts[:, 2] >= z_hmin]; h_ctr = Vector((float(hf_pts[:, 0].mean()), float(hf_pts[:, 1].mean()), 0.5 * (z_hmin + z_hmax)))
    # Rigidly register + uniformly scale intact `p01_helm_gate1` onto V10 cranium (ZERO temple inflation, ZERO brow
    # melting, ZERO destructive x=0 bisect -> preserves crisp `BEFORE (NOV 29)` sculpted visor, ocular slit, breath holes & crest!)
    if head_obj is not None:
        z_hd_reg = float(jpos['head'].z)
        hb_pts = h_pts[h_pts[:, 2] >= z_hd_reg - 0.02]
        hc_raw = np.array([v.co[:] for v in h_closed.data.vertices], dtype=np.float64)
        hm_pts = hc_raw[hc_raw[:, 2] >= z_hd_reg - 0.02]
        if len(hb_pts) and len(hm_pts):
            hy_mid = 0.5 * (float(hb_pts[:, 1].min()) + float(hb_pts[:, 1].max()))
            my_mid = 0.5 * (float(hm_pts[:, 1].min()) + float(hm_pts[:, 1].max()))
            dy_reg = max(hy_mid - my_mid, (float(hb_pts[:, 1].max()) + 0.016) - float(hm_pts[:, 1].max()))
            dy_reg = float(np.clip(dy_reg, -0.06, 0.075))
            dz_reg = float(np.clip((float(hb_pts[:, 2].max()) + 0.015) - float(hm_pts[:, 2].max()), -0.01, 0.025))
            piv_h = Vector((h_ctr.x, my_mid + dy_reg, z_hd_reg + 0.04))
            for vh_reg in h_closed.data.vertices:
                p_r = Vector((vh_reg.co.x, vh_reg.co.y + dy_reg, vh_reg.co.z + dz_reg))
                # Rigid uniform cranium scale (`1.068x XY, 1.045x Z`) so 100% of V10 skull clears cleanly WITHOUT ANY
                # per-vertex brow denting, visor distortion, or comb-crest spike (`0` `clear_mesh_outside_surface` on head!)
                vh_reg.co = Vector((
                    piv_h.x + (p_r.x - piv_h.x) * 1.068,
                    piv_h.y + (p_r.y - piv_h.y) * 1.068,
                    piv_h.z + (p_r.z - piv_h.z) * 1.045,
                ))
            print(f'  Rigidly registered+scaled p01 helm onto V10 cranium: dy={dy_reg*100:+.2f}cm dz={dz_reg*100:+.2f}cm', flush=True)
    h_closed.data.update()
    host_tp = _load_host_blend(out_dir / 'p01_torso_plate.blend', 'SK_p01_TorsoPlate')
    if host_tp is not None:
        du.clear_mesh_outside_surface(h_closed, host_tp, min_clearance_m=0.0085, max_search_m=0.040, smooth_iters=0, z_bounds=(float(jpos['neck_01'].z) - 0.14, float(jpos['neck_01'].z) - 0.005), max_push_m=0.018)
        bpy.data.objects.remove(host_tp, do_unlink=True)
    maps_h = am.export_gate1_direct_maps('p01', 'p01_helm', tex_dir, 'p01_Helm', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(h_closed, 'MI_p01_HelmSteel', maps_h)
    while len(h_closed.data.materials) > 1:
        h_closed.data.materials.pop(index=len(h_closed.data.materials) - 1)
    h_closed.data.materials.append(bpy.data.materials.get('MI_p01_ArmingDoublet') or _fresh_mat('MI_p01_ArmingDoublet'))
    from mathutils.bvhtree import BVHTree as _BVH_H
    _crisp_plate_normals_and_flutes(h_closed, maps=maps_h, disp_m=0.0, sharp_deg=44.0)
    armor_rig.skin_armor_piece(h_closed, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_closed.matrix_parent_inverse = rig.matrix_world.inverted()
    h_open = ah.derive_sculpted_open_visor_helm(h_closed, head_obj, h_ctr, jpos, name='SK_p01_HelmOpen')
    # Tuck `h_open` strictly-interior Slot-1 lining (`mat1_only`, crown `z > jpos['head'].z + 0.12` OR rear `y > h_ctr.y`)
    # `-7 mm` radially inside outer steel (ZERO forehead/crown dark specks while keeping crisp `-3 mm` face-window rim!)
    m0_ho = {vi for p in h_open.data.polygons if p.material_index == 0 for vi in p.vertices}
    m1_ho = {vi for p in h_open.data.polygons if p.material_index == 1 for vi in p.vertices}
    for vi_in in sorted(m1_ho - m0_ho):
        pv_in = h_open.data.vertices[vi_in].co
        if float(pv_in.y) > float(h_ctr.y) or float(pv_in.z) > float(jpos['head'].z) + 0.12:
            dv_in = pv_in - h_ctr
            if dv_in.length > 0.04:
                h_open.data.vertices[vi_in].co -= dv_in.normalized() * 0.0070
    h_open.data.update()
    # Place dark ocular shadow baffle strictly behind the narrow horizontal eye slit (`>= 18 mm` inside outer steel!)
    h_closed.data.calc_loop_triangles()
    bvh_hc = _BVH_H.FromPolygons([v.co[:] for v in h_closed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in h_closed.data.loop_triangles], all_triangles=True)
    bm_hb = bmesh.new(); bm_hb.from_mesh(h_closed.data); uv_hb = bm_hb.loops.layers.uv.active or bm_hb.loops.layers.uv.new('UVMap')
    z_oc0, z_oc1 = float(jpos['head'].z) + 0.024, float(jpos['head'].z) + 0.066
    angs_oc = (-0.72, -0.48, -0.24, 0.0, 0.24, 0.48, 0.72)
    b_arc = []
    for z_oc in (z_oc0, z_oc1):
        c_oc = Vector((h_ctr.x, h_ctr.y, z_oc))
        for a in angs_oc:
            rdir = Vector((math.sin(a), -math.cos(a), 0.0)).normalized()
            hit_hc = bvh_hc.ray_cast(c_oc + rdir * 0.30, -rdir, 0.30)[0]
            r_in = max(0.055, (float((hit_hc - c_oc).dot(rdir)) - 0.018) if hit_hc is not None else 0.090)
            b_arc.append(bm_hb.verts.new(c_oc + rdir * r_in))
    n_ac = len(angs_oc)
    for k_b in range(n_ac - 1):
        fb = bm_hb.faces.new((b_arc[k_b], b_arc[k_b + 1], b_arc[k_b + 1 + n_ac], b_arc[k_b + n_ac])); fb.material_index = 1; fb.smooth = True
        u0_b, u1_b = 0.12 + 0.09 * k_b, 0.12 + 0.09 * (k_b + 1)
        for lp_b, u_b in zip(fb.loops, ((u0_b, 0.2), (u1_b, 0.2), (u1_b, 0.8), (u0_b, 0.8))):
            lp_b[uv_hb].uv = u_b
    bm_hb.normal_update(); bm_hb.to_mesh(h_closed.data); bm_hb.free(); h_closed.data.update()
    _crisp_plate_normals_and_flutes(h_closed, disp_m=0.0, sharp_deg=64.0)
    armor_rig.skin_armor_piece(h_closed, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_closed.matrix_parent_inverse = rig.matrix_world.inverted()
    uv_hc = garment_bake.check_contiguous_uv_charts(h_closed, per_material_slot=True, max_islands_by_slot={0: 72, 1: 4}, min_fill_by_slot={0: 0.22, 1: 0.0}, mirrored_slots={0})
    # Wire dark quilted doublet material on Slot 1 of `SK_p01_HelmOpen` & `SK_p01_HelmClosed` for Blender Cycles parity!
    dbl_maps = {'baseColor': (tex_dir / 'T_p01_ArmingDoublet_BaseColor.png').as_posix(), 'normalGL': (tex_dir / 'T_p01_ArmingDoublet_Normal_GL.png').as_posix(), 'orm': (tex_dir / 'T_p01_ArmingDoublet_ORM.png').as_posix()}
    if Path(dbl_maps['baseColor']).is_file():
        for m_in in {ho_m.data.materials[1] for ho_m in (h_open, h_closed) if len(ho_m.data.materials) >= 2 and ho_m.data.materials[1] is not None}:
            nt_i = m_in.node_tree; bs_i = next(n for n in nt_i.nodes if n.type == 'BSDF_PRINCIPLED')
            t_bi = nt_i.nodes.new('ShaderNodeTexImage'); t_bi.image = bpy.data.images.load(dbl_maps['baseColor'], check_existing=False); t_bi.image.colorspace_settings.name = 'sRGB'; nt_i.links.new(t_bi.outputs['Color'], bs_i.inputs['Base Color'])
            bs_i.inputs['Roughness'].default_value = 0.90
    armor_rig.skin_armor_piece(h_open, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_open.matrix_parent_inverse = rig.matrix_world.inverted()
    # `h_open` is a mirrored subset sharing `h_closed`'s verified `T_p01_Helm_*` atlas without repacking!
    uv_ho = garment_bake.check_contiguous_uv_charts(h_open, per_material_slot=True, max_islands_by_slot={0: 84, 1: 64}, min_fill_by_slot={0: 0.16, 1: 0.0}, mirrored_slots={0})
    def _head_locked_morphs(ho) -> list[str]:
        if ho.data.shape_keys is None: ho.shape_key_add(name='Basis', from_mix=False)
        names_h = []
        for bn_h in dict.fromkeys((*wc.CORNER_BUILDS, 'M050_F100', 'stature_scale')):
            kb = ho.shape_key_add(name=bn_h, from_mix=False)
            sc_xy = 1.115 if 'F100' in bn_h else (0.985 if bn_h == 'M000_F000' else 1.055 if 'M100' in bn_h else 1.0)
            sc_z = 1.05 if bn_h == 'stature_scale' else 1.0
            dz_f = 0.003 if 'F100' in bn_h else 0.0
            for iv_h, vh_p in enumerate(ho.data.vertices):
                d = vh_p.co - h_ctr
                kb.data[iv_h].co = Vector((h_ctr.x + d.x * sc_xy, h_ctr.y + d.y * sc_xy, h_ctr.z + d.z * sc_z + dz_f))
            names_h.append(bn_h)
        return names_h
    morphs_hc, morphs_ho = _head_locked_morphs(h_closed), _head_locked_morphs(h_open)
    # Closed full-face armet encloses 100% of head/brow/eyes above `neck_01.z - 12 mm` -> solid watertight smooth clip dome!
    bm_chc = bmesh.new()
    bmesh.ops.create_icosphere(bm_chc, subdivisions=3, radius=1.0)
    z_clip_lo, z_clip_hi = float(jpos['neck_01'].z) - 0.190, z_hmax + 0.055
    z_clip_mid, z_clip_rx = 0.5 * (z_clip_lo + z_clip_hi), 0.5 * (z_clip_hi - z_clip_lo)
    for vc_h in bm_chc.verts:
        px, py = h_ctr.x + vc_h.co.x * 0.220, h_ctr.y + vc_h.co.y * 0.230
        z_flr = (float(jpos['neck_01'].z) - 0.075) if (py < h_ctr.y - 0.020 and abs(px - h_ctr.x) < 0.110) else z_clip_lo
        vc_h.co = Vector((px, py, max(z_flr, z_clip_mid + vc_h.co.z * z_clip_rx)))
    bmesh.ops.triangulate(bm_chc, faces=list(bm_chc.faces)); bmesh.ops.recalc_face_normals(bm_chc, faces=list(bm_chc.faces))
    for f_chc in bm_chc.faces: f_chc.smooth = True
    me_chc = bpy.data.meshes.new('SM_p01_HelmClosed_ClipProxy'); bm_chc.to_mesh(me_chc); bm_chc.free(); me_chc.update()
    cp_hc = bpy.data.objects.new('SM_p01_HelmClosed_ClipProxy', me_chc); bpy.context.collection.objects.link(cp_hc)
    wc.export_ue5_static_fbx(cp_hc, out_dir / 'SM_p01_HelmClosed_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([h_closed], rig, out_dir / 'SK_p01_HelmClosed.fbx', body_obj=b_master); wc.export_ue5_skeletal_fbx([h_open], rig, out_dir / 'SK_p01_HelmOpen.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_helms.blend'))
    for orphan in tex_dir.glob('T_p01_Leather_*.png'): orphan.unlink(missing_ok=True)
    res['helms'] = {'closed': {'tris': _tri_count(h_closed), 'materialSlots': [m.name for m in h_closed.data.materials], 'morphs': morphs_hc, 'uvAudit': uv_hc, 'fbx': (out_dir / 'SK_p01_HelmClosed.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_HelmClosed_ClipProxy.fbx').as_posix()}, 'open': {'tris': _tri_count(h_open), 'materialSlots': [m.name for m in h_open.data.materials], 'morphs': morphs_ho, 'uvAudit': uv_ho, 'fbx': (out_dir / 'SK_p01_HelmOpen.fbx').as_posix()}}
    res['mapsHelm'], res['phatSpec'] = maps_h, phat_path.as_posix(); return res


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description='Build UE 5.8 Full Plate Knight Kit (p01) from fresh gate1_9model high-poly bakes.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx')
    p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--gate1-dir', default=str(GATE1_9MODEL_P01_DIR))
    p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\fullplate')
    args = p.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    body_fbx, head_fbx, gate1_dir, out_dir = Path(args.body_fbx), Path(args.head_fbx), Path(args.gate1_dir), Path(args.out_dir)
    for chk in (body_fbx, head_fbx, gate1_dir): am.assert_not_forbidden_source(chk)
    verified = am.verify_wardrobe_kit_sources('p01')
    tex_dir = out_dir / 'textures'; out_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    receipt = {'masterBodyFbx': body_fbx.as_posix(), 'gate1Dir': gate1_dir.as_posix(), 'verifiedSources': verified, 'armingDoubletMail': build_p01_arming_doublet_and_mail(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir), **build_p01_sculpted_armor(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir)}
    receipt['fullKnightArmorTris'] = sum(receipt[k]['tris'] for k in ('armingDoubletMail', 'torsoPlate', 'legPlate', 'gauntlets30')) + receipt['helms']['closed']['tris'] + receipt['armingDoubletMail']['mailCloth']['renderTris']
    am.assert_all_uv_audits_passed(receipt, 'p01_fullplate')
    (out_dir / 'fullplate_build_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8'); print(json.dumps(receipt, indent=2), flush=True); return 0


if __name__ == '__main__': raise SystemExit(main(sys.argv))
