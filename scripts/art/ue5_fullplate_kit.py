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


def _calibrate_forged_steel_maps(maps: dict[str, str], exclude_mask: np.ndarray | None = None) -> None:
    """Calibrate donor `p01` plate maps to authentic burnished European forged steel (Metallic 0.94..0.98,
    brushed Roughness 0.34..0.46, bright cool steel BaseColor 0.44..0.82 sRGB, softened low-freq clay normals),
    strictly preserving warm brown leather straps and any explicit matte rear-hose mask (`exclude_mask`)."""
    bc_p, orm_p = Path(maps['baseColor']), Path(maps['orm'])
    if not bc_p.is_file() or not orm_p.is_file():
        return
    bc = _load_png_rgb(bc_p)
    orm = _load_png_rgb(orm_p)
    lum = 0.2126 * bc[:, :, 0] + 0.7152 * bc[:, :, 1] + 0.0722 * bc[:, :, 2]
    # Warm dark-brown leather straps & buckles ONLY (saturated chestnut brown non-metal -> preserves straps &
    # buckles while lifting ALL muted grey/taupe smudges on hip tassets cleanly to bright forged steel!)
    sat = bc.max(axis=2) - bc.min(axis=2)
    warm_leather = (sat > 0.075) & ((bc[:, :, 0] - bc[:, :, 2]) > 0.068) & ((bc[:, :, 0] - bc[:, :, 1]) > 0.018) & (lum < 0.16) & (orm[:, :, 2] < 0.22)
    steel_m = ~warm_leather
    if exclude_mask is not None and exclude_mask.shape == steel_m.shape:
        steel_m = steel_m & (~exclude_mask)
    if np.any(steel_m):
        # Lift ALL non-leather grey/charcoal smudges & baked shadow stains on steel islands to clean burnished
        # European forged steel (`0.58..0.82` sRGB -> ZERO muddy dark-brown/black tasset, shin, or brow blotches!)
        l_norm = np.clip((lum[steel_m] - 0.08) / 0.56, 0.0, 1.0)
        l_tgt = 0.58 + 0.24 * (l_norm ** 0.62)
        bc_new = bc.copy()
        bc_new[steel_m, 0] = np.clip(l_tgt * 0.95, 0.54, 0.82)
        bc_new[steel_m, 1] = np.clip(l_tgt * 0.97, 0.55, 0.84)
        bc_new[steel_m, 2] = np.clip(l_tgt * 1.00, 0.57, 0.86)
        _save_png(bc_new, bc_p, cs='sRGB')
        # True solid metal (`B = 0.94..0.98`) + clean brushed satin steel roughness (`0.34..0.46`) + lifted AO floor (`>= 0.65`)
        orm_new = orm.copy()
        orm_new[steel_m, 0] = np.clip(orm[steel_m, 0] * 0.55 + 0.45, 0.65, 1.0)
        r_var = np.clip((orm[steel_m, 1] - 0.34) / 0.30, 0.0, 1.0)
        orm_new[steel_m, 1] = np.clip(0.35 + 0.11 * r_var, 0.34, 0.48)
        orm_new[steel_m, 2] = np.clip(0.94 + 0.04 * l_norm, 0.94, 0.98)
        _save_png(orm_new, orm_p, cs='Non-Color')
    # Attenuate lumpy low-frequency donor clay normal bumps 62% toward flat tangent normal on steel pixels
    for nkey in ('normalDX', 'normalGL'):
        if nkey in maps and Path(maps[nkey]).is_file():
            np_p = Path(maps[nkey])
            nm = _load_png_rgb(np_p)
            if nm.shape[:2] == steel_m.shape:
                nm_new = nm.copy()
                nm_new[steel_m, 0] = 0.5 + (nm[steel_m, 0] - 0.5) * 0.38
                nm_new[steel_m, 1] = 0.5 + (nm[steel_m, 1] - 0.5) * 0.38
                nm_new[steel_m, 2] = np.clip(0.5 + (nm[steel_m, 2] - 0.5) * 0.38 + 0.31, 0.5, 1.0)
                _save_png(nm_new, np_p, cs='Non-Color')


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
            for vi in skirt_ids:
                wh = min(max((pel[2] + 0.055 - n_pts[vi, 2]) / 0.16, 0.0), 1.0) ** 1.1
                b = int(math.floor((math.atan2(n_pts[vi, 1] - pel[1], n_pts[vi, 0] - pel[0]) + math.pi) / (2.0 * math.pi) * n_bins)) % n_bins
                r0 = math.hypot(n_pts[vi, 0] - pel[0], n_pts[vi, 1] - pel[1])
                rc = math.hypot(pts[vi, 0] - pel[0], pts[vi, 1] - pel[1])
                r_min = r0 + max(dr_b[b] * 0.94, 0.0)
                if rc < r_min and rc > 1e-4:
                    pts[vi, 0] += ((pts[vi, 0] - pel[0]) / rc) * (r_min - rc) * wh
                    pts[vi, 1] += ((pts[vi, 1] - pel[1]) / rc) * (r_min - rc) * wh
                if n_pts[vi, 1] < pel[1] and pts[vi, 1] > n_pts[vi, 1] + dy_b[b]:
                    pts[vi, 1] += ((n_pts[vi, 1] + dy_b[b]) - pts[vi, 1]) * (0.85 * wh)
                pts[vi, 0] += ((n_pts[vi, 0] + dx_b[b]) - pts[vi, 0]) * (0.35 * wh)
                # Drop front/side fauld rim `-3.8 cm` on F100 so steel overlaps mail skirt cleanly (`0` dark waist crescent gap!)
                if n_pts[vi, 1] < pel[1] + 0.06 and abs(n_pts[vi, 0] - pel[0]) < 0.24:
                    pts[vi, 2] -= 0.038 * wh
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


def _tone_p01_legs_rear_mail_hose(legs, maps_l: dict, jpos: dict[str, Vector]) -> np.ndarray:
    """Smooth upper rear seat & rasterize ONLY exact concealed rear-glute/behind-knee triangles to dark charcoal hose
    (exact barycentric triangle rasterization — ZERO UV bounding-box bleed onto front shin greaves!), returning
    the top-down boolean `hose_mask` for `_calibrate_forged_steel_maps`."""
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
    legs.data.calc_loop_triangles()
    mask = np.zeros((h, w), dtype=bool)
    for lt in legs.data.loop_triangles:
        p_t = legs.data.polygons[lt.polygon_index]
        c = p_t.center
        # Restrict strictly to concealed upper pelvis (`z > th_z + 0.032`) and true rear-knee bend (`y > ca_y + 0.032`)
        # so ZERO front thigh or front shin greave texel is EVER darkened!
        is_pelvis_mail = (float(c.z) > th_z + 0.032) or (float(c.z) > th_z - 0.075 and float(c.y) > pel_y + 0.025)
        is_rear_knee = (ca_z - 0.045 <= float(c.z) <= ca_z + 0.075) and float(c.y) > ca_y + 0.032
        if not (is_pelvis_mail or is_rear_knee):
            continue
        u0, v0 = float(uvd[lt.loops[0]].uv.x) * (w - 1), float(uvd[lt.loops[0]].uv.y) * (h - 1)
        u1, v1 = float(uvd[lt.loops[1]].uv.x) * (w - 1), float(uvd[lt.loops[1]].uv.y) * (h - 1)
        u2, v2 = float(uvd[lt.loops[2]].uv.x) * (w - 1), float(uvd[lt.loops[2]].uv.y) * (h - 1)
        x0 = max(0, int(math.floor(min(u0, u1, u2)))); x1 = min(w - 1, int(math.ceil(max(u0, u1, u2))))
        y0 = max(0, int(math.floor(min(v0, v1, v2)))); y1 = min(h - 1, int(math.ceil(max(v0, v1, v2))))
        if x1 < x0 or y1 < y0 or (x1 - x0) > 120 or (y1 - y0) > 120:
            continue
        det = (v1 - v2) * (u0 - u2) + (u2 - u1) * (v0 - v2)
        if abs(det) < 1e-6:
            continue
        xs = np.arange(x0, x1 + 1, dtype=np.float32)[None, :]
        ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
        l0 = ((v1 - v2) * (xs - u2) + (u2 - u1) * (ys - v2)) / det
        l1 = ((v2 - v0) * (xs - u2) + (u0 - u2) * (ys - v2)) / det
        l2 = 1.0 - l0 - l1
        inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        mask[y0 : y1 + 1, x0 : x1 + 1] |= inside
    # Preserve warm brown leather rear knee straps (R > B) & subtle woven fabric luminance grain
    not_strap = (bc[:, :, 0] - bc[:, :, 2]) < 0.040
    sel = mask & not_strap
    if np.any(sel):
        lum_l = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        med_l = float(np.median(lum_l[sel]))
        grain = 0.72 + 0.56 * np.clip(lum_l[sel] / max(med_l, 0.05), 0.35, 1.45)
        bc[sel, 0] = np.clip(0.245 * grain, 0.14, 0.34)
        bc[sel, 1] = np.clip(0.252 * grain, 0.14, 0.35)
        bc[sel, 2] = np.clip(0.268 * grain, 0.15, 0.37)
        orm[sel, 1] = 0.88
        orm[sel, 2] = 0.02
        ndx[sel, 0] = 0.5 + 0.32 * (ndx[sel, 0] - 0.5); ndx[sel, 1] = 0.5 + 0.32 * (ndx[sel, 1] - 0.5); ndx[sel, 2] = 1.0
        ngl[sel, 0] = 0.5 + 0.32 * (ngl[sel, 0] - 0.5); ngl[sel, 1] = 0.5 + 0.32 * (ngl[sel, 1] - 0.5); ngl[sel, 2] = 1.0
        am._save_rgba_raw(bc, bc_p)
        am._save_rgba_raw(orm, orm_p)
        am._save_rgba_raw(ndx, ndx_p)
        am._save_rgba_raw(ngl, ngl_p)
    return sel[::-1, :].copy()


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
    raw = garment_bake._tile_macro_patch(p01_macro, res, (0.60, 0.08, 0.36), repeats=4)
    lum = 0.2126 * raw[:, :, 0] + 0.7152 * raw[:, :, 1] + 0.0722 * raw[:, :, 2]
    mask = np.where(lum > 0.085, 1.0, 0.0).astype(np.float32)
    height = np.clip((lum - 0.06) / 0.68, 0.0, 1.0).astype(np.float32)
    ring_ao = np.where(mask > 0.5, np.clip(0.58 + 0.42 * height, 0.58, 1.0), 0.45).astype(np.float32)
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 3.8
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 3.8
    nz = np.ones_like(gx); inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm_dx = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    bc = np.where(mask[..., None] > 0.5, np.clip(raw * 1.08, 0.08, 0.85), raw * 0.25 + 0.03)
    orm = np.stack([ring_ao, np.where(mask > 0.5, np.clip(0.42 - 0.10 * height, 0.28, 0.52), 0.86), np.where(mask > 0.5, 0.90, 0.0)], axis=-1)
    return {
        'baseColor': _save_png(bc, tex_dir / 'T_p01_Chainmail_BaseColor.png', 'sRGB'),
        'normalDX': _save_png(nrm_dx, tex_dir / 'T_p01_Chainmail_Normal_DX.png', 'Non-Color'),
        'orm': _save_png(orm, tex_dir / 'T_p01_Chainmail_ORM.png', 'Non-Color'),
        'height': _save_png(np.repeat(height[..., None], 3, axis=-1), tex_dir / 'T_p01_Chainmail_Height.png', 'Non-Color'),
        'opacityMask': _save_png(np.repeat(mask[..., None], 3, axis=-1), tex_dir / 'T_p01_Chainmail_OpacityMask.png', 'Non-Color'),
    }


def _build_chainmail_skirt_pair(b_posed, rig, b_master, jpos: dict[str, Vector], out_dir: Path) -> dict:
    """Build straight-hanging conical mail haubergeon skirt (0 gluteal cleft / butt-cheek indentation!)."""
    pel, neck = jpos['pelvis'], jpos['neck_01']; torso_len = float(neck.z - pel.z); bvh_t = pk._bvh_from_mesh(b_posed)
    z_top, z_bot = float(pel.z) + torso_len * 0.03, float(pel.z) - torso_len * 0.25

    def _make_skirt(name: str, nu: int, nv: int, paint_pin: bool):
        bm = bmesh.new(); uv_l = bm.loops.layers.uv.new('UVMap'); rings = []
        ctr_top = Vector((*gp.spine_center(z_top, jpos), z_top))
        # Sample smooth convex/monotonic hip perimeter at `z_top` & `pel.z - 0.04` so skirt hangs STRAIGHT under gravity!
        r_hip = []
        for c in range(nu):
            ang = 2.0 * math.pi * c / float(nu)
            p_hi = pk._sample_cyl(bvh_t, ctr_top, ang, 0.008, 0.12, 0.34)
            p_mid = pk._sample_cyl(bvh_t, Vector((ctr_top.x, ctr_top.y, float(pel.z) - 0.04)), ang, 0.010, 0.13, 0.36)
            r_hip.append(max(math.hypot(p_hi.x - ctr_top.x, p_hi.y - ctr_top.y), math.hypot(p_mid.x - ctr_top.x, p_mid.y - ctr_top.y)))
        for _ in range(6):
            r_hip = [0.5 * r_hip[k] + 0.25 * r_hip[(k - 1) % nu] + 0.25 * r_hip[(k + 1) % nu] for k in range(nu)]
        for r in range(nv + 1):
            tv = r / float(nv)  # 0 at bottom, 1 at top
            row = []
            # Compute flat anterior tangent Y at anterior hip crests (`ang ~ -0.30*pi` & `-0.70*pi`) so front groin apron hangs flat!
            y_ant_flat = min(
                ctr_top.y + (r_hip[int(round(nu * 0.68)) % nu] + 0.008 * (1.0 - tv)) * math.sin(-0.64 * math.pi),
                ctr_top.y + (r_hip[int(round(nu * 0.82)) % nu] + 0.008 * (1.0 - tv)) * math.sin(-0.36 * math.pi),
            )
            for c in range(nu):
                ang = 2.0 * math.pi * c / float(nu)
                z_b_ang = z_bot + max(0.0, math.sin(ang)) * (torso_len * 0.14)
                z = z_b_ang + (z_top - z_b_ang) * tv
                # Tuck left & right lateral flanks (`|cos(ang)| > 0.42`) cleanly `-2.2cm` INSIDE steel hip tassets
                # so the chainmail skirt NEVER juts out sideways through viewer's-left or right steel hip plate!
                flank_w = min(max((abs(math.cos(ang)) - 0.38) / 0.35, 0.0), 1.0)
                rr = r_hip[c] + 0.004 * (1.0 - tv) - max(0.0, math.sin(ang)) * 0.006 * (1.0 - tv) - 0.022 * flank_w
                px_m, py_m = ctr_top.x + rr * math.cos(ang), ctr_top.y + rr * math.sin(ang)
                if math.sin(ang) < -0.55:
                    w_fl = min(max((-math.sin(ang) - 0.55) / 0.42, 0.0), 1.0) * (0.35 + 0.65 * (1.0 - tv))
                    py_m = py_m * (1.0 - w_fl) + max(py_m, y_ant_flat + 0.004) * w_fl
                    # Keep center open groin arch (`|x| < 8.5cm`) gently proud (-9mm Y) so ChaosCloth mail fills 100% of arch!
                    w_gr = 1.0 - min(max(abs(px_m - ctr_top.x) / 0.090, 0.0), 1.0)
                    py_m -= 0.009 * (w_gr * w_gr) * (1.0 - 0.4 * tv)
                row.append(bm.verts.new(Vector((px_m, py_m, z))))
            rings.append(row)
        for r in range(nv):
            for c in range(nu):
                c1 = (c + 1) % nu; f = bm.faces.new((rings[r][c], rings[r][c1], rings[r + 1][c1], rings[r + 1][c])); f.smooth = True
                for lp, uvc in zip(f.loops, ((c / nu * 4.5, r / nv), ((c + 1) / nu * 4.5, r / nv), ((c + 1) / nu * 4.5, (r + 1) / nv), (c / nu * 4.5, (r + 1) / nv))):
                    lp[uv_l].uv = uvc
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update()
        o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(_fresh_mat('MI_p01_Chainmail'))
        if paint_pin:
            ca = o.data.color_attributes.new(name='MaxDistance', type='BYTE_COLOR', domain='CORNER')
            for p in o.data.polygons:
                for li in p.loop_indices:
                    md = min(max((z_top - 0.03 - float(o.data.vertices[o.data.loops[li].vertex_index].co.z)) / max(z_top - z_bot - 0.03, 1e-4), 0.0), 1.0)
                    ca.data[li].color = (md, md, md, 1.0)
        wc.skin_ue5_garment(o, b_posed, rig, jpos, mode='legs_pair', smooth_iters=12)
        wc.transfer_multibuild_morphs_from_body(o, b_master, rigid_mode=True, clearance_m=0.010)
        # Tuck F100 upper front mail-skirt waistband strictly inside the barrel-chested steel cuirass/fauld
        # (`y >= -0.215` above lower hem) so ZERO chainmail ring band ever protrudes through the F100 belly!
        kb_ms_b = o.data.shape_keys.key_blocks['Basis']
        for bn_ms in ('M000_F100', 'M050_F100', 'M100_F100'):
            if (kb_ms := o.data.shape_keys.key_blocks.get(bn_ms)) is not None:
                for iv_m, pt_mb in enumerate(kb_ms_b.data):
                    tz_m = min(max((float(pt_mb.co.z) - z_bot) / max(z_top - z_bot, 1e-4), 0.0), 1.0)
                    if tz_m > 0.15 and float(pt_mb.co.y) < float(ctr_top.y) + 0.02:
                        wm_t = min(max((tz_m - 0.15) / 0.55, 0.0), 1.0)
                        y_lim = -0.215 * wm_t + float(kb_ms.data[iv_m].co.y) * (1.0 - wm_t)
                        if float(kb_ms.data[iv_m].co.y) < y_lim:
                            kb_ms.data[iv_m].co.y = y_lim
        return o

    sim_m, ren_m = _make_skirt('SK_p01_MailSkirtSim', 30, 10, True), _make_skirt('SK_p01_MailSkirtRender', 48, 16, False)
    wc.export_ue5_skeletal_fbx([sim_m], rig, out_dir / 'SK_p01_MailSkirtSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_m], rig, out_dir / 'SK_p01_MailSkirtRender.fbx', body_obj=b_master)
    # Persist `SK_p01_MailSkirtRender` with all build shape keys so `SK_p01_LegPlateSabatons` clamps its anterior
    # groin dome strictly `>=32mm` behind the live mail skirt across every build (100% riveted chainmail in groin arch!)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_mail_skirt_ref.blend'))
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
    mail_cloth_rec = _build_chainmail_skirt_pair(b_posed, rig, b_master, jpos, out_dir)
    skip_k = ('head', 'hand_', 'wrist_', 'thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal')
    # Stop arming doublet cleanly at hip/pelvis (`pelvis.z - 12 cm`, fully concealed under steel fauld
    # & chainmail skirt while `SK_p01_LegPlateSabatons` encloses 100% of thighs/knees/calves/rear-knee hose) ->
    # MATHEMATICALLY ZERO horizontal knee/thigh hem spikes and ZERO shin/sabaton twill bleed across all 9 builds!
    z_min_d = max(0.55, float(pel.z) - 0.12)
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
        # Keep riveted chainmail throat/clavicle standard (`|x|<=11.5cm`, `offset_m=4.2mm`) sealing
        # the full collarbone rim cleanly behind `SK_p01_TorsoPlate`'s steel gorget (0 bare skin flecks!).
        o_nk = am.build_head_trapezius_collar(
            head_obj_d, rig, jpos, list(doublet.data.materials), name='_p01_nape_collar', slot_idx=1,
            uv_center=(0.5, 0.5), uv_span=0.38, z_rear_max=float(neck.z) + 0.042, z_front_max=float(neck.z) + 0.020, offset_m=0.0042, max_abs_x=0.115,
        )
        ak._join_preserving_weights(doublet, o_nk)
    ua_l, ua_r, la_l, la_r, ca_l, ca_r = jpos['upperarm_l'], jpos['upperarm_r'], jpos['lowerarm_l'], jpos['lowerarm_r'], jpos['calf_l'], jpos['calf_r']
    voider = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='_p01_mail_voiders_4zone',
        bone_filter=lambda bn: not any(k in bn.lower() for k in (*skip_k, 'hand', 'foot', 'ball', 'toe')),
        offset_m=0.0024, palm_extra_m=0.0, target_tris=2400, min_z=None,
        mat_slots=list(doublet.data.materials), slot_idx=1,
    )
    bm_v = bmesh.new(); bm_v.from_mesh(voider.data)
    keep_v = {
        f for f in bm_v.faces
        if (
            ((neck.z - 0.070) <= f.calc_center_median().z <= (neck.z - 0.015) and abs(f.calc_center_median().x - pel.x) < 0.088)
            or ((pel.z - torso_len * 0.28) <= f.calc_center_median().z <= (pel.z + 0.06) and abs(f.calc_center_median().x - pel.x) < 0.21)
            or (min((f.calc_center_median() - ua_l).length, (f.calc_center_median() - ua_r).length) < 0.056 and f.calc_center_median().z < float(ua_l.z) - 0.040 and f.calc_center_median().y < float(ua_l.y) + 0.008 and abs(f.calc_center_median().x - pel.x) < abs(float(ua_l.x) - pel.x) - 0.008)
            or (min((f.calc_center_median() - la_l).length, (f.calc_center_median() - la_r).length) < 0.050 and f.calc_center_median().y < float(la_l.y) - 0.012)
        )
    }
    drop_v = [f for f in bm_v.faces if f not in keep_v]
    if drop_v and len(drop_v) < len(bm_v.faces):
        bmesh.ops.delete(bm_v, geom=drop_v, context='FACES'); bmesh.ops.delete(bm_v, geom=[v for v in bm_v.verts if not v.link_faces], context='VERTS')
    bm_v.normal_update(); bm_v.to_mesh(voider.data); bm_v.free(); voider.data.update(); _remove_tiny_fragments(voider, min_faces=35)
    ak._join_preserving_weights(doublet, voider)
    cp = garment_body.build_mutable_clip_proxy(doublet, b_posed, rim_inset_m=0.016, name='SM_p01_Doublet_ClipProxy')
    # Tuck `SK_p01_ArmingDoubletMail` strictly `-2.6 mm` INSIDE `p01_torso` & `p01_legs` ONLY where steel plates exist (`d_p < 4.2 cm`),
    # leaving open-back scapula cloth and continuous behind-knee hose 100% intact outside `b_posed`!
    from mathutils.bvhtree import BVHTree
    tp_ref, _ = _load_gate1_p01('p01_torso', '_p01_torso_tuck_ref', gate1_dir)
    du.clear_mesh_outside_surface(tp_ref, b_posed, min_clearance_m=0.0032, max_search_m=0.040, smooth_iters=2)
    lg_ref, _ = _load_gate1_p01('p01_legs', '_p01_legs_tuck_ref', gate1_dir)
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
                # Tuck ALL doublet + collar vertices `-6 mm` INSIDE steel everywhere plate covers them (ONLY skip tight exposed inner throat!)
                if float(vd.co.z) > float(neck.z) - 0.042 and abs(float(vd.co.x) - float(pel.x)) < 0.058:
                    continue
                loc_p, nrm_p, _, d_p = bvh_p.find_nearest(vd.co[:])
                if loc_p is not None and nrm_p is not None and d_p < 0.040:
                    sd_p = float((vd.co - loc_p).dot(nrm_p))
                    if sd_p > -0.0055:
                        vd.co -= nrm_p * (sd_p + 0.0058)
                # Taper bottom 6 cm of thigh hose cleanly inward so open hem NEVER pokes out of thigh cuisses/knees!
                if ref_p is lg_ref and float(vd.co.z) < z_min_d + 0.060:
                    wt_b = min(max((z_min_d + 0.060 - float(vd.co.z)) / 0.060, 0.0), 1.0)
                    sd_b = 'l' if float(vd.co.x) >= float(pel.x) else 'r'
                    c_th = jpos[f'thigh_{sd_b}'].lerp(jpos[f'calf_{sd_b}'], 0.85)
                    rv_b = Vector((float(vd.co.x) - float(c_th.x), float(vd.co.y) - float(c_th.y), 0.0))
                    if rv_b.length > 0.030:
                        vd.co.x -= (rv_b.x / rv_b.length) * (0.012 * wt_b)
                        vd.co.y -= (rv_b.y / rv_b.length) * (0.012 * wt_b)
                if ref_p is tp_ref and float(pel.z) + 0.25 < float(vd.co.z) < float(neck.z) - 0.055 and float(vd.co.y) > float(pel.y) + 0.015:
                    hit_bk = bvh_p.ray_cast(Vector((vd.co.x, float(pel.y), vd.co.z)), Vector((0.0, 1.0, 0.0)), 0.35)[0]
                    if hit_bk is not None and float(vd.co.y) > float(hit_bk.y) - 0.0048:
                        vd.co.y = float(hit_bk.y) - 0.0048
        bpy.data.objects.remove(ref_p, do_unlink=True)
    # Assign riveted chainmail (`slot 1`) to BOTH the upper collar/clavicle band AND the groin/hip skirt (`z < pel.z + 0.05`)
    # so ZERO flat brown doublet rectangle ever shows inside the center tasset arch or behind the steel hip tassets!
    for p_nk in doublet.data.polygons:
        if (float(p_nk.center.z) > float(neck.z) - 0.095 and abs(float(p_nk.center.x) - float(pel.x)) < 0.15) or float(p_nk.center.z) < float(pel.z) + 0.05:
            p_nk.material_index = 1
    # Re-enforce `>= 8.5 mm` uncompressed shoulder/deltoid & `>= 8.2 mm` head clearance AFTER tucking -> 0 peach shoulder skin in OpenVisor/SplitLunge/DeepSquat!
    du.clear_mesh_outside_surface(doublet, b_posed, min_clearance_m=0.0058, max_search_m=0.065, smooth_iters=2)
    du.clear_mesh_outside_surface(doublet, b_master, min_clearance_m=0.0085, max_search_m=0.075, smooth_iters=2, z_bounds=(float(ua_l.z) - 0.09, float(neck.z) + 0.04))
    if head_obj_d is not None:
        du.clear_mesh_outside_surface(doublet, head_obj_d, min_clearance_m=0.0082, max_search_m=0.065, smooth_iters=2, z_bounds=(float(neck.z) - 0.16, float(jpos['head'].z) + 0.04))
    doublet.data.update()
    slot_cnt = {i: sum(1 for p in doublet.data.polygons if p.material_index == i) for i in range(len(doublet.data.materials))}
    uv_audit = ah.pack_clean_non_overlapping_uvs(doublet, max_islands=48)
    twill_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g03-setB\g03-setB-macro.png')
    doublet_maps = wc.bake_pbr_set_from_swatch(doublet, tex_dir, 'p01_ArmingDoublet', base_srgb=(0.27, 0.275, 0.29), roughness=0.86, macro_path=twill_macro, macro_crop=(0.05, 0.08, 0.68), normal_gain=2.4, ao_floor=0.66, res=1024)
    mail_maps = bake_chainmail_pom_textures(tex_dir, res=1024)
    rh.fold_unposed_helper_weights(doublet, rig, mid_x=float(pel.x))
    morphs = wc.transfer_multibuild_morphs_from_body(doublet, b_master, clearance_m=0.0055, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0})
    rh.regularize_morph_deltas(doublet, iters=10)
    ah.enforce_all_build_body_clearance(doublet, b_master, min_clearance_m=0.0065, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, include_basis=True)
    am.enforce_all_build_head_clearance(doublet, head_obj_d, min_clearance_m=0.0085, z_min=float(neck.z) - 0.16)
    # Clamp inner-cheek `+Z` ONLY on `M100_F000` (`|x| < 0.088`) so `M100_F100` chainmail neck standard stays outside trapezius!
    b_dk = doublet.data.shape_keys.key_blocks['Basis']
    if (kb_d := doublet.data.shape_keys.key_blocks.get('M100_F000')) is not None:
        for id_v, pt_db in enumerate(b_dk.data):
            if float(pt_db.co.z) > float(neck.z) - 0.095 and abs(float(pt_db.co.x) - float(pel.x)) < 0.088 and float(kb_d.data[id_v].co.z) > float(pt_db.co.z) + 0.007:
                kb_d.data[id_v].co.z = float(pt_db.co.z) + 0.007
    # Tuck F100 doublet across FULL front torso & lower belly (`pel.z - 0.14 .. neck.z - 0.025`) strictly
    # beneath steel cuirass & fauld -> MATHEMATICALLY ZERO F100 belly/chest doublet poke!
    for bn_f in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_f := doublet.data.shape_keys.key_blocks.get(bn_f)) is not None:
            for id_v, pt_db in enumerate(b_dk.data):
                pf = kb_f.data[id_v].co
                if float(pt_db.co.z) < float(ca_l.z) - 0.01:
                    sd_c = 'l' if pt_db.co.x >= float(pel.x) else 'r'
                    c_leg = jpos[f'calf_{sd_c}'].lerp(jpos[f'foot_{sd_c}'], min(max((float(ca_l.z) - float(pt_db.co.z)) / max(float(ca_l.z - jpos[f'foot_{sd_c}'].z), 0.1), 0.0), 1.0))
                    rv = Vector((pf.x - c_leg.x, pf.y - c_leg.y, 0.0))
                    if rv.length > 0.025: pf.x -= (rv.x / rv.length) * 0.008; pf.y -= (rv.y / rv.length) * 0.008
                elif float(pel.z) - 0.14 < float(pt_db.co.z) < float(neck.z) - 0.105 and float(pt_db.co.y) < float(pel.y) + 0.03 and abs(float(pt_db.co.x) - float(pel.x)) < 0.27:
                    # Tuck F100 front doublet strictly behind the barrel-chested forged cuirass (`y >= -0.215`)!
                    w_belly = 1.0 - min(max(abs(float(pt_db.co.z) - (float(pel.z) + 0.12)) / 0.32, 0.0), 1.0)
                    w_top_f = min(max((float(neck.z) - 0.105 - float(pt_db.co.z)) / 0.035, 0.0), 1.0)
                    pf.y += (0.038 + 0.036 * w_belly) * w_top_f
                    xn_db = min(abs(float(pt_db.co.x) - float(pel.x)) / 0.24, 1.0)
                    y_db_lim = -0.215 * (1.0 - 0.28 * (xn_db ** 2))
                    if w_top_f >= 0.5 and float(pf.y) < y_db_lim:
                        pf.y = y_db_lim
    # Tuck lower pelvis/upper-thigh doublet `-12 mm` radially inward AND smoothly tuck mid/lower front chest doublet `+14 mm`
    # below `neck.z - 0.105` so ZERO chainmail peeks through the breastplate/tassets while the throat standard stays proud over neck skin!
    for kb_dt_all in doublet.data.shape_keys.key_blocks:
        if kb_dt_all.name == 'stature_scale': continue
        for id_v, pt_db in enumerate(b_dk.data):
            p_dt = kb_dt_all.data[id_v].co
            if float(pt_db.co.z) < float(pel.z) + 0.06:
                rv_dt = Vector((float(p_dt.x) - float(pel.x), float(p_dt.y) - float(pel.y), 0.0))
                if rv_dt.length > 0.04:
                    wt_dt = min(max((float(pel.z) + 0.06 - float(pt_db.co.z)) / 0.10, 0.0), 1.0)
                    p_dt.x -= (rv_dt.x / rv_dt.length) * (0.012 * wt_dt)
                    p_dt.y -= (rv_dt.y / rv_dt.length) * (0.012 * wt_dt)
            elif (float(pel.z) + 0.14) < float(pt_db.co.z) < (float(neck.z) - 0.105) and float(pt_db.co.y) < float(pel.y) and abs(float(pt_db.co.x) - float(pel.x)) < 0.20:
                wt_ct = min(max((float(neck.z) - 0.105 - float(pt_db.co.z)) / 0.035, 0.0), 1.0)
                p_dt.y += 0.014 * wt_ct
            elif (float(neck.z) - 0.108) <= float(pt_db.co.z) <= (float(neck.z) - 0.015) and float(pt_db.co.y) < float(pel.y) and abs(float(pt_db.co.x) - float(pel.x)) < 0.115:
                # Seat riveted chainmail throat standard solidly forward (-6mm Y) behind the rolled steel gorget lip
                # so ZERO pitch-black sternal-notch cavity appears below the open helm bevor (`11`, `20`)!
                wx_nk = 1.0 - min(max(abs(float(pt_db.co.x) - float(pel.x)) / 0.115, 0.0), 1.0)
                p_dt.y -= 0.006 * (wx_nk * wx_nk)
    for id_v, pt_db in enumerate(b_dk.data):
        doublet.data.vertices[id_v].co = pt_db.co.copy()
    doublet.data.update()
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
    _remove_tiny_fragments(torso, min_faces=2)
    # Planar-bisect gorget top cleanly (`z <= neck.z - 0.022`, preserving full >=0.45 baked collar UV area!),
    # strip front inner chest backfaces, shape a smooth symmetric sternal collar arch, roll a clean 10mm inward
    # steel gorget lip with real UV strip area into the chainmail throat standard, and smooth lateral ribcage rims!
    bm_gt = bmesh.new(); bm_gt.from_mesh(torso.data)
    bmesh.ops.bisect_plane(bm_gt, geom=list(bm_gt.verts) + list(bm_gt.edges) + list(bm_gt.faces), dist=1e-5, plane_co=Vector((float(pel.x), float(pel.y), float(neck.z) - 0.022)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=True)
    # Remove invisible interior back-facing lining behind the solid front breastplate & gorget so ZERO
    # back-facing inner triangles can ever poke through the upper chest (`z=1.56..1.68`) as black diamonds!
    bm_gt.faces.ensure_lookup_table(); bm_gt.normal_update()
    drop_inner_ch = [
        f for f in bm_gt.faces
        if (float(pel.z) + 0.08) < float(f.calc_center_median().z) < (float(neck.z) + 0.02)
        and float(f.calc_center_median().y) < float(pel.y) - 0.025
        and abs(float(f.calc_center_median().x) - float(pel.x)) < sh_span * 0.44
        and float(f.normal.y) > 0.25
    ]
    if drop_inner_ch and len(drop_inner_ch) < len(bm_gt.faces) - 200:
        bmesh.ops.delete(bm_gt, geom=drop_inner_ch, context='FACES')
        bmesh.ops.delete(bm_gt, geom=[v for v in bm_gt.verts if not v.link_faces], context='VERTS')
    # Smooth jagged collarbone tabs along top gorget opening (`z > neck.z - 0.115, |x| < 0.165`) and gently dip
    # only the front collar rim cleanly to meet the open-visor chin bevor without deleting collar UV area!
    bm_gt.verts.ensure_lookup_table(); bm_gt.edges.ensure_lookup_table(); bm_gt.normal_update()
    gorget_b_vs = [v for v in bm_gt.verts if v.is_boundary and float(v.co.z) > float(neck.z) - 0.115 and abs(float(v.co.x) - float(pel.x)) < 0.165]
    for bv in gorget_b_vs:
        if float(bv.co.y) < float(pel.y) and float(bv.co.z) > float(neck.z) - 0.048:
            bv.co.z = float(neck.z) - 0.036 - 0.012 * math.exp(-((float(bv.co.x) - float(pel.x)) / 0.085) ** 2)
    for _ in range(28):
        nxt_gb = {}
        for bv in gorget_b_vs:
            nbs = [e.other_vert(bv) for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt_gb[bv] = bv.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.55)
        for bv, co_g in nxt_gb.items():
            bv.co = co_g
    # Extrude a crisp 10mm inward-tucked steel collar return lip with real non-degenerate UV strip coordinates -> ZERO black cavity!
    gorget_b_es = [
        e for e in bm_gt.edges
        if e.is_boundary
        and 0.5 * (float(e.verts[0].co.z) + float(e.verts[1].co.z)) > float(neck.z) - 0.105
        and abs(0.5 * (float(e.verts[0].co.x) + float(e.verts[1].co.x)) - float(pel.x)) < 0.155
    ]
    if gorget_b_es:
        uv_gt = bm_gt.loops.layers.uv.active or bm_gt.loops.layers.uv.new('UVMap')
        ext_g = bmesh.ops.extrude_edge_only(bm_gt, edges=gorget_b_es)['geom']
        for ge in ext_g:
            if isinstance(ge, bmesh.types.BMVert):
                rv_g = Vector((float(ge.co.x) - float(neck.x), float(ge.co.y) - float(neck.y), 0.0))
                if rv_g.length > 0.02:
                    ge.co.x -= (rv_g.x / rv_g.length) * 0.018
                    ge.co.y -= (rv_g.y / rv_g.length) * 0.018
                ge.co.z -= 0.014
            elif isinstance(ge, bmesh.types.BMFace):
                ge.smooth = True
                ref_f = next((nb for ed in ge.edges for nb in ed.link_faces if nb is not ge), None)
                if ref_f is not None:
                    r_uv = {lp.vert.index: lp[uv_gt].uv.copy() for lp in ref_f.loops}
                    ctr_uv = sum(r_uv.values(), Vector((0.0, 0.0))) / float(max(len(r_uv), 1))
                    # Pair each new inner lip vertex with its adjacent shared outer rim vertex + small offset toward `ctr_uv`
                    for lp in ge.loops:
                        if lp.vert.index in r_uv:
                            lp[uv_gt].uv = r_uv[lp.vert.index].copy()
                        else:
                            nb_u = next((r_uv[ed.other_vert(lp.vert).index] for ed in lp.vert.link_edges if ed.other_vert(lp.vert).index in r_uv), ctr_uv)
                            d_uv = ctr_uv - nb_u
                            off_uv = d_uv.normalized() * min(0.006, max(d_uv.length * 0.35, 0.002)) if d_uv.length > 1e-6 else Vector((0.0, 0.003))
                            lp[uv_gt].uv = Vector((min(max(nb_u.x + off_uv.x, 0.002), 0.998), min(max(nb_u.y + off_uv.y, 0.002), 0.998)))
    rib_b_vs = [
        v for v in bm_gt.verts
        if v.is_boundary
        and (float(pel.z) + 0.10) < float(v.co.z) < (float(ua_l.z) - 0.02)
        and 0.125 < abs(float(v.co.x) - float(pel.x)) < 0.245
    ]
    for _ in range(20):
        nxt_rb = {}
        for bv in rib_b_vs:
            nbs = [e.other_vert(bv) for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt_rb[bv] = bv.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.50)
        for bv, co_r in nxt_rb.items():
            bv.co = co_r
    for vt_p in bm_gt.verts:
        if float(vt_p.co.y) > float(pel.y) + 0.025 and float(vt_p.co.z) < float(pel.z) + 0.045 and abs(float(vt_p.co.x) - float(pel.x)) < 0.21:
            wc_b = min(max((float(pel.z) + 0.045 - float(vt_p.co.z)) / 0.12, 0.0), 1.0)
            vt_p.co.z -= 0.032 * wc_b
    bmesh.ops.recalc_face_normals(bm_gt, faces=list(bm_gt.faces))
    bm_gt.normal_update(); bm_gt.to_mesh(torso.data); bm_gt.free(); torso.data.update()
    import ue5_wayfarer_maps as _wm_p
    _wm_p.fair_collar_rim(torso, float(neck.z) - 0.055, iters=28)
    # Fill deeply concave donor pinch pockets on front breastplate & fauld (eliminates the two black fauld holes
    # & wavy melted chest dents while preserving crisp forged Gothic breastplate ridges!).
    for z_sl_lo, z_sl_hi in ((float(pel.z) - 0.12, float(pel.z) + 0.14), (float(pel.z) + 0.14, float(neck.z) - 0.06)):
        sl_vs = [
            v for v in torso.data.vertices
            if z_sl_lo <= float(v.co.z) <= z_sl_hi
            and float(v.co.y) < float(pel.y) - 0.015
            and abs(float(v.co.x) - float(pel.x)) < sh_span * 0.42
        ]
        if len(sl_vs) > 40:
            nz_b, nx_b = 10, 14
            y_env = [[0.0] * nx_b for _ in range(nz_b)]
            for vs_p in sl_vs:
                iz = int(min(max((float(vs_p.co.z) - z_sl_lo) / max(z_sl_hi - z_sl_lo, 1e-4) * nz_b, 0), nz_b - 1))
                ix = int(min(max((float(vs_p.co.x) - (float(pel.x) - sh_span * 0.42)) / max(sh_span * 0.84, 1e-4) * nx_b, 0), nx_b - 1))
                if float(vs_p.co.y) < y_env[iz][ix]:
                    y_env[iz][ix] = float(vs_p.co.y)
            for _ in range(2):
                y_sm = [[y_env[r][c] for c in range(nx_b)] for r in range(nz_b)]
                for r in range(nz_b):
                    for c in range(nx_b):
                        nbs_y = [y_env[rr][cc] for rr in range(max(0, r - 1), min(nz_b, r + 2)) for cc in range(max(0, c - 1), min(nx_b, c + 2)) if y_env[rr][cc] < -0.01]
                        if nbs_y: y_sm[r][c] = sum(nbs_y) / float(len(nbs_y))
                y_env = y_sm
            for vs_p in sl_vs:
                iz = int(min(max((float(vs_p.co.z) - z_sl_lo) / max(z_sl_hi - z_sl_lo, 1e-4) * nz_b, 0), nz_b - 1))
                ix = int(min(max((float(vs_p.co.x) - (float(pel.x) - sh_span * 0.42)) / max(sh_span * 0.84, 1e-4) * nx_b, 0), nx_b - 1))
                if y_env[iz][ix] < -0.02 and float(vs_p.co.y) > y_env[iz][ix] + 0.014:
                    vs_p.co.y = y_env[iz][ix] + 0.008
    torso.data.update()
    # Stable crisp Taubin fairing (`lam=0.33, mu=-0.34, 16 iters` -> crisp forged steel, ZERO wavy clay ringing!)
    ah.taubin_fair_surface(torso, iters=16, lam=0.33, mu=-0.34)
    # Iron out the 120-160 deg crumpled vertical folds on the Basis upper breastplate directly below the gorget
    # (`pel.z + 0.04 .. neck.z - 0.015`, outer front shell only!) so daytime & firelight show a smooth forged cuirass!
    bm_bf = bmesh.new(); bm_bf.from_mesh(torso.data); bm_bf.verts.ensure_lookup_table(); bm_bf.normal_update()
    b_in_vs = set()
    for iv_b, v_b in enumerate(bm_bf.verts):
        pb = v_b.co
        if (float(pel.z) - 0.16) < float(pb.z) < (float(neck.z) + 0.01) and abs(float(pb.x) - float(pel.x)) < sh_span * 0.56:
            rb = Vector((float(pb.x) - float(pel.x), float(pb.y) - float(pel.y), 0.0))
            if rb.length > 0.03 and float(v_b.normal.dot(rb.normalized())) < -0.22:
                b_in_vs.add(iv_b)
    b_out_adj: list[list[int]] = [[] for _ in range(len(bm_bf.verts))]
    for ed_b in bm_bf.edges:
        a_b, c_b = ed_b.verts[0].index, ed_b.verts[1].index
        if a_b not in b_in_vs and c_b not in b_in_vs:
            b_out_adj[a_b].append(c_b); b_out_adj[c_b].append(a_b)
    z_bf0, z_bf1 = float(pel.z) + 0.04, float(neck.z) - 0.002
    bf_w: dict[int, float] = {}
    for iv_b, v_b in enumerate(bm_bf.verts):
        if iv_b in b_in_vs or not b_out_adj[iv_b]: continue
        pb = v_b.co
        ax_b = abs(float(pb.x) - float(pel.x))
        if z_bf0 < float(pb.z) < z_bf1 and float(pb.y) < float(pel.y) - 0.015 and ax_b < sh_span * 0.45:
            tx = 1.0 - min(max((ax_b - sh_span * 0.34) / max(sh_span * 0.11, 1e-4), 0.0), 1.0)
            wx = tx * tx * (3.0 - 2.0 * tx)
            tz_lo = min(max((float(pb.z) - z_bf0) / 0.04, 0.0), 1.0)
            tz_hi = min(max((z_bf1 - float(pb.z)) / 0.005, 0.0), 1.0)
            wz = (tz_lo * tz_lo * (3.0 - 2.0 * tz_lo)) * (tz_hi * tz_hi * (3.0 - 2.0 * tz_hi))
            if wx * wz > 1e-4:
                bf_w[iv_b] = wx * wz
    for _ in range(56):
        nxt_bf = {}
        for iv_b, wb in bf_w.items():
            nbs_b = b_out_adj[iv_b]
            avg_b = sum((bm_bf.verts[nb].co for nb in nbs_b), Vector()) / float(len(nbs_b))
            nxt_bf[iv_b] = bm_bf.verts[iv_b].co.lerp(avg_b, 0.48 * wb)
        for iv_b, co_b in nxt_bf.items():
            bm_bf.verts[iv_b].co = co_b
    # Restore +8mm smooth convex forward crown and clamp Basis inner wall >=12mm behind outer steel wall!
    for iv_b, wb in bf_w.items():
        bm_bf.verts[iv_b].co.y -= 0.008 * wb
    bm_bf.normal_update(); bm_bf.to_mesh(torso.data); bm_bf.free(); torso.data.update()
    from mathutils.bvhtree import BVHTree as _BVH_B
    torso.data.calc_loop_triangles()
    b_out_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in torso.data.loop_triangles
        if lt.vertices[0] not in b_in_vs and lt.vertices[1] not in b_in_vs and lt.vertices[2] not in b_in_vs
    ]
    if b_in_vs and b_out_tris:
        bvh_bo = _BVH_B.FromPolygons([v.co[:] for v in torso.data.vertices], b_out_tris, all_triangles=True)
        for iv_bi in b_in_vs:
            pbi = torso.data.vertices[iv_bi].co
            if float(pbi.y) < float(pel.y) - 0.01:
                h_bo = bvh_bo.ray_cast(Vector((float(pbi.x), -0.75, float(pbi.z))), Vector((0.0, 1.0, 0.0)), 0.85)[0]
                if h_bo is not None and float(pbi.y) < float(h_bo.y) + 0.012:
                    pbi.y = float(h_bo.y) + 0.012
        torso.data.update()
    du.clear_mesh_outside_surface(torso, b_posed, min_clearance_m=0.0110, max_search_m=0.080, smooth_iters=2)
    du.clear_mesh_outside_surface(torso, b_posed, min_clearance_m=0.0145, max_search_m=0.085, smooth_iters=2, z_bounds=(float(ua_l.z) - 0.08, float(neck.z) + 0.02))
    if head_obj_t is not None:
        du.clear_mesh_outside_surface(torso, head_obj_t, min_clearance_m=0.0145, max_search_m=0.065, smooth_iters=2, z_bounds=(float(ua_l.z) - 0.08, float(neck.z) + 0.02))
    maps_t = am.export_gate1_direct_maps('p01', 'p01_torso', tex_dir, 'p01_Torso', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    _calibrate_forged_steel_maps(maps_t)
    am.assign_unified_pbr_slot(torso, 'MI_p01_TorsoSteel', maps_t)
    _crisp_plate_normals_and_flutes(torso, maps=maps_t, disp_m=0.0, sharp_deg=48.0)
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=48, min_fill=0.45)
    armor_rig.skin_armor_piece(torso, b_posed, rig, jpos, 'decoupled_torso_sleeves_plate')
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    ah.smooth_and_limit_weights(torso, smooth_iters=2)
    rh.fold_unposed_helper_weights(torso, rig, mid_x=float(pel.x))
    # Piecewise-rigid forged plate skinning: rigid breastplate core (`spine_03`), rigid hip fauld/tassets
    # (`pelvis` across FULL hip width `|x| < 0.30` so arms NEVER steal side tassets!), and sharp elbow hinges!
    vg_sp3_t = torso.vertex_groups.get('spine_03') or torso.vertex_groups.new(name='spine_03')
    vg_pel_t = torso.vertex_groups.get('pelvis') or torso.vertex_groups.new(name='pelvis')
    vg_sp1_t = torso.vertex_groups.get('spine_01') or torso.vertex_groups.new(name='spine_01')
    for vt_r in torso.data.vertices:
        pt_r = vt_r.co
        ax_r = abs(float(pt_r.x) - float(pel.x))
        if ax_r < 0.30 and float(pt_r.z) < float(pel.z) + 0.085:
            for g in list(vt_r.groups): torso.vertex_groups[g.group].remove([vt_r.index])
            if float(pt_r.z) < float(pel.z) + 0.060 and ax_r > 0.065:
                # Hinged hip tasset lames swing smoothly with thigh flexion (`0% -> 58% thigh_*` from `pel.z + 0.060`
                # down to `pel.z - 0.145`) so running stride (`18`) keeps tassets snug with ZERO wrist-side gap!
                sd_t = 'l' if float(pt_r.x) >= float(pel.x) else 'r'
                vg_th_t = torso.vertex_groups.get(f'thigh_{sd_t}') or torso.vertex_groups.new(name=f'thigh_{sd_t}')
                t_ht = min(max((float(pel.z) + 0.060 - float(pt_r.z)) / 0.205, 0.0), 1.0)
                w_th = (t_ht * t_ht * (3.0 - 2.0 * t_ht)) * 0.58
                vg_pel_t.add([vt_r.index], 1.0 - w_th, 'REPLACE')
                if w_th > 1e-4: vg_th_t.add([vt_r.index], w_th, 'REPLACE')
            else:
                w_s1 = min(max((float(pt_r.z) - (float(pel.z) + 0.02)) / 0.065, 0.0), 1.0) * 0.18
                vg_pel_t.add([vt_r.index], 1.0 - w_s1, 'REPLACE')
                if w_s1 > 1e-4: vg_sp1_t.add([vt_r.index], w_s1, 'REPLACE')
        elif ax_r < sh_span * 0.42 and (float(pel.z) + 0.14) < float(pt_r.z) < (float(neck.z) - 0.055):
            # Blend 75% toward rigid `spine_03` across solid breastplate core
            cur_w = {g.group: float(g.weight) for g in vt_r.groups if g.weight > 1e-5}
            for g in list(vt_r.groups): torso.vertex_groups[g.group].remove([vt_r.index])
            cur_w = {gi: gw * 0.25 for gi, gw in cur_w.items()}
            cur_w[vg_sp3_t.index] = cur_w.get(vg_sp3_t.index, 0.0) + 0.75
            tot_w = sum(cur_w.values())
            for gi, gw in cur_w.items():
                if gw / tot_w > 1e-4: torso.vertex_groups[gi].add([vt_r.index], gw / tot_w, 'REPLACE')
        elif ax_r > sh_span * 0.48 and float(pt_r.z) > float(pel.z) + 0.12:
            sd_a = 'l' if float(pt_r.x) >= float(pel.x) else 'r'
            ua_a, la_a, ha_a = jpos[f'upperarm_{sd_a}'], jpos[f'lowerarm_{sd_a}'], jpos[f'hand_{sd_a}']
            ax_u = (la_a - ua_a).normalized()
            d_el = float((pt_r - la_a).dot(ax_u))
            if abs(d_el) > 0.032 and float((pt_r - ua_a).dot(ax_u)) > 0.075:
                vg_ua = torso.vertex_groups.get(f'upperarm_{sd_a}') or torso.vertex_groups.new(name=f'upperarm_{sd_a}')
                vg_la = torso.vertex_groups.get(f'lowerarm_{sd_a}') or torso.vertex_groups.new(name=f'lowerarm_{sd_a}')
                for g in list(vt_r.groups): torso.vertex_groups[g.group].remove([vt_r.index])
                (vg_la if d_el > 0.0 else vg_ua).add([vt_r.index], 1.0, 'REPLACE')
    morphs_t = wc.transfer_multibuild_morphs_from_body(torso, b_master, rigid_mode=False, clearance_m=0.0100, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    _apply_plate_f100_drape_and_gorget_clamp(torso, jpos)
    rh.regularize_morph_deltas(torso, iters=48, strain_threshold=1.18)
    host_dbl_t = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_t is not None:
        ah.clear_morphs_outside_host(torso, host_dbl_t, min_clr=0.0085, z_bounds=(float(pel.z) - 0.16, float(neck.z) + 0.01), include_basis=True, smooth_iters=3)
        bpy.data.objects.remove(host_dbl_t, do_unlink=True)
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0135, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0}, smooth_iters=4)
    am.enforce_all_build_head_clearance(torso, head_obj_t, min_clearance_m=0.0115, z_min=float(neck.z) - 0.14)
    # Run outward-only convex steel dome fairing across the FULL torso, then smooth ONLY the outer steel
    # dome with smoothstep |X|/Z falloff (ZERO hard step cliff!), expand smoothly outside the doublet, and
    # strictly clamp EVERY back-facing inner-wall vertex >=14mm behind the outer steel BVH (ZERO BACKHIT holes!).
    ah.fair_outward_convex_morphs(torso, (float(pel.x), float(pel.y)), ('M000_F100', 'M050_F100', 'M100_F100'), (float(pel.z) - 0.16, float(neck.z) - 0.01), max_abs_x=sh_span * 0.56, iters=48)
    base_tp = torso.data.shape_keys.key_blocks['Basis']
    bm_cls = bmesh.new(); bm_cls.from_mesh(torso.data); bm_cls.verts.ensure_lookup_table(); bm_cls.faces.ensure_lookup_table()
    for iv_c, v_c in enumerate(bm_cls.verts): v_c.co = base_tp.data[iv_c].co.copy()
    bm_cls.normal_update()
    inner_wall_vs = set()
    for iv_c, v_c in enumerate(bm_cls.verts):
        pc = v_c.co
        if (float(pel.z) - 0.22) < float(pc.z) < (float(neck.z) + 0.05) and abs(float(pc.x) - float(pel.x)) < sh_span * 0.58:
            rc = Vector((float(pc.x) - float(pel.x), float(pc.y) - float(pel.y), 0.0))
            if (rc.length > 0.03 and float(v_c.normal.dot(rc.normalized())) < -0.10) or (float(pc.y) < float(pel.y) - 0.02 and float(v_c.normal.y) > 0.05):
                inner_wall_vs.add(iv_c)
    torso.data.calc_loop_triangles()
    outer_tris = []
    for lt_t in torso.data.loop_triangles:
        if lt_t.vertices[0] in inner_wall_vs or lt_t.vertices[1] in inner_wall_vs or lt_t.vertices[2] in inner_wall_vs:
            continue
        p0, p1, p2 = base_tp.data[lt_t.vertices[0]].co, base_tp.data[lt_t.vertices[1]].co, base_tp.data[lt_t.vertices[2]].co
        fc_t = (p0 + p1 + p2) / 3.0
        fn_t = (p1 - p0).cross(p2 - p0)
        rc_t = Vector((float(fc_t.x) - float(pel.x), float(fc_t.y) - float(pel.y), 0.0))
        if fn_t.length > 1e-10 and (rc_t.length <= 0.03 or float(fn_t.normalized().dot(rc_t.normalized())) >= -0.05):
            outer_tris.append([lt_t.vertices[0], lt_t.vertices[1], lt_t.vertices[2]])
    bm_cls.free()

    outer_adj: list[list[int]] = [[] for _ in range(len(base_tp.data))]
    for ed_t in torso.data.edges:
        a_t, b_t = ed_t.vertices[0], ed_t.vertices[1]
        if a_t not in inner_wall_vs and b_t not in inner_wall_vs:
            outer_adj[a_t].append(b_t); outer_adj[b_t].append(a_t)
    z_d0, z_d1 = float(pel.z) - 0.16, float(neck.z) - 0.002
    f100_outer_w: dict[int, float] = {}
    for i, pt_b in enumerate(base_tp.data):
        if i in inner_wall_vs or not outer_adj[i]: continue
        zb, ax = float(pt_b.co.z), abs(float(pt_b.co.x) - float(pel.x))
        if z_d0 < zb < z_d1 and ax < sh_span * 0.56:
            tx = 1.0 - min(max((ax - sh_span * 0.40) / max(sh_span * 0.16, 1e-4), 0.0), 1.0)
            wx = tx * tx * (3.0 - 2.0 * tx)
            tz_lo = min(max((zb - z_d0) / 0.045, 0.0), 1.0)
            tz_hi = min(max((z_d1 - zb) / 0.006, 0.0), 1.0)
            wz = (tz_lo * tz_lo * (3.0 - 2.0 * tz_lo)) * (tz_hi * tz_hi * (3.0 - 2.0 * tz_hi))
            if wx * wz > 1e-4:
                f100_outer_w[i] = wx * wz
    arm_f100_vs = [
        i for i, pt_b in enumerate(base_tp.data)
        if abs(float(pt_b.co.x) - float(pel.x)) > sh_span * 0.44 and outer_adj[i]
    ]
    from mathutils.bvhtree import BVHTree as _BVH_T
    host_dbl_f100 = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_f100 is not None:
        host_dbl_f100.data.calc_loop_triangles()
        dbl_tris_f = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_dbl_f100.data.loop_triangles]
    else:
        dbl_tris_f = []
    for bn_f100 in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_fh := torso.data.shape_keys.key_blocks.get(bn_f100)) is not None:
            for _ in range(36):
                nxt_d = {}
                for iv_d, w_d in f100_outer_w.items():
                    nbs_d = outer_adj[iv_d]
                    avg_d = sum((kb_fh.data[nb].co for nb in nbs_d), Vector()) / float(len(nbs_d))
                    nxt_d[iv_d] = kb_fh.data[iv_d].co.lerp(avg_d, 0.45 * w_d)
                for iv_d, co_d in nxt_d.items():
                    kb_fh.data[iv_d].co = co_d
            # Smoothly expand the outer F100 steel dome radially outward (with smoothstep |X|/Z falloff)
            # AND lift upper gorget collar +10mm Z to meet the heavy-build helmet gorget with ZERO shoulder gap!
            for iv_d, w_d in f100_outer_w.items():
                pf_d = kb_fh.data[iv_d].co
                rv_d = Vector((float(pf_d.x) - float(pel.x), float(pf_d.y) - float(pel.y), 0.0))
                if rv_d.length > 0.04:
                    wf_d = (0.026 if float(pf_d.y) < float(pel.y) else 0.010) * w_d
                    pf_d.x += (rv_d.x / rv_d.length) * wf_d
                    pf_d.y += (rv_d.y / rv_d.length) * wf_d
            for iv_g, pt_b in enumerate(base_tp.data):
                if float(pt_b.co.z) > float(neck.z) - 0.085 and abs(float(pt_b.co.x) - float(pel.x)) < 0.19:
                    wg_z = min(max((float(pt_b.co.z) - (float(neck.z) - 0.085)) / 0.065, 0.0), 1.0)
                    kb_fh.data[iv_g].co.z += 0.010 * wg_z
            # Guarantee >=12mm front clearance over F100 doublet across entire front chest & lower belly!
            if host_dbl_f100 is not None and host_dbl_f100.data.shape_keys and bn_f100 in host_dbl_f100.data.shape_keys.key_blocks:
                kb_df = host_dbl_f100.data.shape_keys.key_blocks[bn_f100]
                bvh_df = _BVH_T.FromPolygons([pt.co[:] for pt in kb_df.data], dbl_tris_f, all_triangles=True)
                dy_clr = {iv_d: 0.0 for iv_d in f100_outer_w}
                for iv_d, w_d in f100_outer_w.items():
                    pf_d = kb_fh.data[iv_d].co
                    if float(pf_d.y) < float(pel.y) - 0.02:
                        hd_f = bvh_df.ray_cast(Vector((float(pf_d.x), -0.75, float(pf_d.z))), Vector((0.0, 1.0, 0.0)), 0.85)[0]
                        if hd_f is not None and float(pf_d.y) > float(hd_f.y) - 0.014:
                            dy_clr[iv_d] = (float(hd_f.y) - 0.014) - float(pf_d.y)
                for _ in range(6):
                    nxt_c = {}
                    for iv_d in dy_clr:
                        nbs_c = [nb for nb in outer_adj[iv_d] if nb in dy_clr]
                        if nbs_c:
                            nxt_c[iv_d] = min(dy_clr[iv_d], 0.5 * dy_clr[iv_d] + 0.5 * (sum(dy_clr[nb] for nb in nbs_c) / float(len(nbs_c))))
                        else:
                            nxt_c[iv_d] = dy_clr[iv_d]
                    dy_clr = nxt_c
                for iv_d, dc in dy_clr.items():
                    if dc < -1e-5:
                        kb_fh.data[iv_d].co.y += dc
                for _ in range(10):
                    nxt_s = {}
                    for iv_d, w_d in f100_outer_w.items():
                        nbs_d = outer_adj[iv_d]
                        avg_d = sum((kb_fh.data[nb].co for nb in nbs_d), Vector()) / float(len(nbs_d))
                        nxt_s[iv_d] = kb_fh.data[iv_d].co.lerp(avg_d, 0.40 * w_d)
                    for iv_d, co_d in nxt_s.items():
                        kb_fh.data[iv_d].co = co_d
            # Enforce HEROIC BARREL-CHESTED GLOBOSE GOTHIC CUIRASS silhouette on F100 front torso:
            # smooth chest dome tapering gently inward toward the waist (`y >= -0.275` chest -> `-0.256` waist)
            # so there is ZERO pear-shaped overhanging beer-belly ledge crushing the waist & mail skirt!
            for iv_d, w_d in f100_outer_w.items():
                pf_d = kb_fh.data[iv_d].co
                if float(pf_d.y) < float(pel.y) - 0.05 and float(pf_d.z) < float(pel.z) + 0.36:
                    # Arch across X (fullest at sternum x=0, smoothly curving back toward flanks)
                    xn_b = min(abs(float(pf_d.x) - float(pel.x)) / max(sh_span * 0.48, 1e-4), 1.0)
                    # Gentle taper from mid-chest (`pel.z+0.32`: -0.280) down to lower waist (`pel.z+0.04`: -0.264)
                    tz_b = min(max((float(pf_d.z) - (float(pel.z) + 0.04)) / 0.28, 0.0), 1.0)
                    y_cap = -(0.264 + 0.018 * tz_b) * (1.0 - 0.24 * (xn_b ** 2))
                    if float(pf_d.y) < y_cap:
                        pf_d.y = float(pf_d.y) * (1.0 - 0.85 * w_d) + y_cap * (0.85 * w_d)
            for _ in range(18):
                nxt_g = {}
                for iv_d, w_d in f100_outer_w.items():
                    nbs_d = outer_adj[iv_d]
                    avg_d = sum((kb_fh.data[nb].co for nb in nbs_d), Vector()) / float(len(nbs_d))
                    nxt_g[iv_d] = kb_fh.data[iv_d].co.lerp(avg_d, 0.45 * w_d)
                for iv_d, co_d in nxt_g.items():
                    kb_fh.data[iv_d].co = co_d
            # Clear arm/forearm sleeves +3.4cm laterally outward (smoothly across FULL arm length `z > pel.z - 0.12`
            # -> ZERO elbow-height step spike!), keep F100 front fauld/tasset top rim 100% FLUSH (`y = -0.264`) with
            # the barrel cuirass waist, and flare F100 hip tassets broadly over the heavy thighs (NO `max_dx` crush!)
            for iv_h, pt_b in enumerate(base_tp.data):
                dx_b = float(pt_b.co.x) - float(pel.x)
                pf_h = kb_fh.data[iv_h].co
                if abs(dx_b) > sh_span * 0.46 and (float(pel.z) - 0.12) < float(pt_b.co.z) < (float(ua_l.z) + 0.06):
                    t_arm = min(max((abs(dx_b) - sh_span * 0.46) / 0.09, 0.0), 1.0)
                    w_arm = t_arm * t_arm * (3.0 - 2.0 * t_arm)
                    pf_h.x += math.copysign(0.034 * w_arm, dx_b)
                elif float(pt_b.co.z) < float(pel.z) + 0.08 and abs(dx_b) <= 0.30:
                    # Keep F100 front fauld/tasset top rim 100% flush with barrel cuirass (`-0.264`) -> ZERO dark belly gap!
                    if float(pt_b.co.y) < float(pel.y) - 0.04 and float(pt_b.co.z) > float(pel.z) - 0.14 and abs(dx_b) < sh_span * 0.50:
                        wf_f = min(max((float(pt_b.co.z) - (float(pel.z) - 0.14)) / 0.18, 0.0), 1.0)
                        xn_f = min(abs(dx_b) / max(sh_span * 0.50, 1e-4), 1.0)
                        y_fauld_tgt = -(0.264 * (1.0 - 0.24 * (xn_f ** 2)))
                        if float(pf_h.y) > y_fauld_tgt:
                            pf_h.y = float(pf_h.y) * (1.0 - 0.90 * wf_f) + y_fauld_tgt * (0.90 * wf_f)
            # Smooth F100 arm/elbow sleeves AFTER lateral arm shift (20 Taubin passes -> ZERO elbow cuff spike!)
            for _ in range(20):
                for lam_a in (0.34, -0.35):
                    nxt_a = {}
                    for iv_a in arm_f100_vs:
                        nbs_a = outer_adj[iv_a]
                        avg_a = sum((kb_fh.data[nb].co for nb in nbs_a), Vector()) / float(len(nbs_a))
                        nxt_a[iv_a] = kb_fh.data[iv_a].co + (avg_a - kb_fh.data[iv_a].co) * lam_a
                    for iv_a, co_a in nxt_a.items():
                        kb_fh.data[iv_a].co = co_a
    if host_dbl_f100 is not None:
        bpy.data.objects.remove(host_dbl_f100, do_unlink=True)
    # Final post-clearance outer-chest fairing on Basis too (irons out any localized gorget/chest dents left by host clearance!)
    for _ in range(36):
        nxt_b_fin = {}
        for iv_d, w_d in f100_outer_w.items():
            pb_f = base_tp.data[iv_d].co
            if float(pb_f.z) > float(pel.z) + 0.06 and float(pb_f.y) < float(pel.y) - 0.02:
                nbs_d = outer_adj[iv_d]
                avg_d = sum((base_tp.data[nb].co for nb in nbs_d), Vector()) / float(len(nbs_d))
                nxt_b_fin[iv_d] = pb_f.lerp(avg_d, 0.42 * w_d)
        for iv_d, co_d in nxt_b_fin.items():
            base_tp.data[iv_d].co = co_d
    # Restore +10mm forward crown on smoothed Basis front chest so 36 fairing passes never shrink onto doublet chainmail;
    # keep Basis/F000 hip tassets snug (+4mm -> ZERO running gap under wrist in `18`) while giving F100 broad +22mm hip clearance!
    for iv_d, w_d in f100_outer_w.items():
        pb_f = base_tp.data[iv_d].co
        if float(pb_f.z) > float(pel.z) + 0.06 and float(pb_f.y) < float(pel.y) - 0.02:
            pb_f.y -= 0.010 * w_d
    for kb_ts in torso.data.shape_keys.key_blocks:
        if kb_ts.name == 'stature_scale': continue
        flare_m = 0.022 if 'F100' in kb_ts.name else 0.004
        for iv_t, pt_tb in enumerate(base_tp.data):
            if float(pt_tb.co.z) < float(pel.z) + 0.04 and abs(float(pt_tb.co.x) - float(pel.x)) > 0.10:
                pt_k = kb_ts.data[iv_t].co
                rv_t = Vector((float(pt_k.x) - float(pel.x), float(pt_k.y) - float(pel.y), 0.0))
                if rv_t.length > 0.08:
                    wt_t = min(max((float(pel.z) + 0.04 - float(pt_tb.co.z)) / 0.12, 0.0), 1.0)
                    pt_k.x += (rv_t.x / rv_t.length) * (flare_m * wt_t)
                    pt_k.y += (rv_t.y / rv_t.length) * (flare_m * wt_t)
    if (kb_m1 := torso.data.shape_keys.key_blocks.get('M100_F000')) is not None:
        for iv_g, pt_b in enumerate(base_tp.data):
            if float(pt_b.co.z) > float(neck.z) - 0.095 and abs(float(pt_b.co.x) - float(pel.x)) < 0.165 and float(kb_m1.data[iv_g].co.z) > float(pt_b.co.z):
                kb_m1.data[iv_g].co.z = float(pt_b.co.z)
    # FINAL ALL-BUILD STRICT INNER-WALL CLAMP (Basis + ALL 5 build morphs!): pull EVERY back-facing
    # inner-wall vertex >=15mm behind the final outer steel shell BVH -> MATHEMATICALLY ZERO gorget
    # black diamond holes and ZERO chest/belly backface pokes across ALL builds!
    if inner_wall_vs and outer_tris:
        for kb_all in torso.data.shape_keys.key_blocks:
            if kb_all.name == 'stature_scale':
                continue
            bvh_out = _BVH_T.FromPolygons([pt.co[:] for pt in kb_all.data], outer_tris, all_triangles=True)
            for iv_in in inner_wall_vs:
                pi = kb_all.data[iv_in].co
                ri = Vector((float(pi.x) - float(pel.x), float(pi.y) - float(pel.y), 0.0))
                if ri.length > 0.03:
                    rdir = ri.normalized()
                    orig_r = Vector((float(pel.x), float(pel.y), float(pi.z))) + rdir * 0.65
                    hr = bvh_out.ray_cast(orig_r, -rdir, 0.65)[0]
                    if hr is not None:
                        r_hit = Vector((float(hr.x) - float(pel.x), float(hr.y) - float(pel.y), 0.0)).length
                        r_max = max(0.03, r_hit - 0.015)
                        if ri.length > r_max:
                            pi.x = float(pel.x) + rdir.x * r_max
                            pi.y = float(pel.y) + rdir.y * r_max
                if float(pi.y) < float(pel.y) - 0.01:
                    hf_o = bvh_out.ray_cast(Vector((float(pi.x), -0.75, float(pi.z))), Vector((0.0, 1.0, 0.0)), 0.85)[0]
                    if hf_o is not None and float(pi.y) < float(hf_o.y) + 0.015:
                        pi.y = float(hf_o.y) + 0.015
        for iv_b_sync, pt_bs in enumerate(base_tp.data):
            torso.data.vertices[iv_b_sync].co = pt_bs.co.copy()
        torso.data.update()
    cp_t = garment_body.build_mutable_clip_proxy(torso, b_posed, rim_inset_m=0.022, name='SM_p01_Torso_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_p01_Torso_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_p01_TorsoPlate.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_torso_plate.blend'))
    res['torsoPlate'] = {'tris': _tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': morphs_t, 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_p01_TorsoPlate.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Torso_ClipProxy.fbx').as_posix()}

    # Piece 3: SK_p01_LegPlateSabatons (intact Set-A greaves + sabatons + continuous dark inner shin hose liner -> 0 gluteal crush!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_l, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
    )
    th_l, ca_l, fo_l, pel_l = jpos['thigh_l'], jpos['calf_l'], jpos['foot_l'], jpos['pelvis']
    z_ft_p = float(fo_l.z)
    z_kn_lo, z_kn_hi = float(ca_l.z) - 0.20, float(ca_l.z) + 0.16
    legs, _ = _load_gate1_p01('p01_legs', 'SK_p01_LegPlateSabatons', gate1_dir)
    _remove_tiny_fragments(legs, min_faces=18)
    for vl in legs.data.vertices:
        if z_kn_lo < vl.co.z < z_kn_hi:
            ax_k = abs(vl.co.x - float(pel_l.x))
            if ax_k > 0.170:
                wk_k = math.sin(math.pi * min(max((vl.co.z - z_kn_lo) / (z_kn_hi - z_kn_lo), 0.0), 1.0))
                ax_tgt = 0.170 + 0.14 * (ax_k - 0.170)
                vl.co.x = float(pel_l.x) + math.copysign(ax_k * (1.0 - wk_k) + ax_tgt * wk_k, vl.co.x - float(pel_l.x))
        # Taper lower greave rim cleanly inward over the sabaton ankle collar (eliminating stiff floating stovepipe cuffs!)
        if vl.co.z < z_ft_p + 0.125:
            wa_g = min(max((z_ft_p + 0.125 - float(vl.co.z)) / 0.095, 0.0), 1.0)
            vl.co.z = max(0.032, float(vl.co.z) - 0.022 * wa_g)
            sd_g = 'l' if vl.co.x >= float(pel_l.x) else 'r'
            ank_g = jpos[f'foot_{sd_g}']
            rv_g = Vector((float(vl.co.x) - float(ank_g.x), float(vl.co.y) - float(ank_g.y), 0.0))
            if rv_g.length > 0.047:
                shrink_g = min(0.022 * wa_g, rv_g.length - 0.045)
                vl.co.x -= (rv_g.x / rv_g.length) * shrink_g
                vl.co.y -= (rv_g.y / rv_g.length) * shrink_g
    legs.data.update()
    # Tuck the very top upper-hip rim of `legs` (`z > pel_l.z - 0.11`) smoothly -10mm radially inward so
    # upper-thigh leather/padding stays cleanly concealed underneath `SK_p01_TorsoPlate`'s steel hip tassets!
    for vl_h in legs.data.vertices:
        if float(vl_h.co.z) > float(pel_l.z) - 0.11:
            wh_l = min(max((float(vl_h.co.z) - (float(pel_l.z) - 0.11)) / 0.10, 0.0), 1.0)
            rv_hl = Vector((float(vl_h.co.x) - float(pel_l.x), float(vl_h.co.y) - float(pel_l.y), 0.0))
            if rv_hl.length > 0.08:
                vl_h.co.x -= (rv_hl.x / rv_hl.length) * (0.010 * wh_l)
                vl_h.co.y -= (rv_hl.y / rv_hl.length) * (0.010 * wh_l)
    legs.data.update()
    # Strip spiky donor buckle/strap outlier nubs along the outer greaves/calves (`z = z_ft_p + 0.04 .. ca_l.z - 0.03`)
    # by clamping radial outliers above ring p75 + 6mm, followed by 24 Taubin fairing passes -> smooth forged greaves!
    for sd_g in ('l', 'r'):
        ca_g, fo_g = jpos[f'calf_{sd_g}'], jpos[f'foot_{sd_g}']
        for iz_g in range(12):
            z0_g = z_ft_p + 0.04 + (float(ca_g.z) - 0.03 - (z_ft_p + 0.04)) * (iz_g / 12.0)
            z1_g = z_ft_p + 0.04 + (float(ca_g.z) - 0.03 - (z_ft_p + 0.04)) * ((iz_g + 1) / 12.0)
            t_g = (0.5 * (z0_g + z1_g) - float(fo_g.z)) / max(float(ca_g.z - fo_g.z), 0.1)
            c_g = fo_g.lerp(ca_g, min(max(t_g, 0.0), 1.0))
            ring_vs = [
                v for v in legs.data.vertices
                if z0_g <= float(v.co.z) < z1_g and ((float(v.co.x) >= float(pel_l.x)) if sd_g == 'l' else (float(v.co.x) < float(pel_l.x)))
            ]
            if len(ring_vs) > 20:
                rs_g = [math.hypot(float(v.co.x) - float(c_g.x), float(v.co.y) - float(c_g.y)) for v in ring_vs]
                r_cap = float(np.percentile(rs_g, 75)) + 0.006
                for v, rr in zip(ring_vs, rs_g):
                    if rr > r_cap:
                        sc_c = r_cap / rr
                        v.co.x = float(c_g.x) + (float(v.co.x) - float(c_g.x)) * sc_c
                        v.co.y = float(c_g.y) + (float(v.co.y) - float(c_g.y)) * sc_c
    legs.data.update()
    ah.taubin_fair_surface(legs, iters=24, lam=0.33, mu=-0.34)
    du.clear_mesh_outside_surface(legs, b_posed_l, min_clearance_m=0.0090, max_search_m=0.075, smooth_iters=2)
    maps_l = am.export_gate1_direct_maps('p01', 'p01_legs', tex_dir, 'p01_Legs', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    hose_mask_td = _tone_p01_legs_rear_mail_hose(legs, maps_l, jpos)
    _calibrate_forged_steel_maps(maps_l, exclude_mask=hose_mask_td)
    am.assign_unified_pbr_slot(legs, 'MI_p01_LegsSteel', maps_l)
    _crisp_plate_normals_and_flutes(legs, maps=maps_l, disp_m=0.0, sharp_deg=48.0)
    armor_rig.skin_armor_piece(legs, b_posed_l, rig, jpos, 'decoupled_legs_plate')
    legs.matrix_parent_inverse = rig.matrix_world.inverted()
    ah.smooth_and_limit_weights(legs, smooth_iters=2)
    # Piecewise-rigid leg plate skinning: pelvis-anchored upper hip hose (`z > th_l.z - 0.055`, up to 85% pelvis
    # so running hip flexion NEVER swings thigh rim out from under the right hip tasset in `18`!), rigid cuisses
    # (`100% thigh_*`), rigid greaves (`100% calf_*`), narrow articulated knee cop, and smooth lower ankle cuff!
    vg_pel_l = legs.vertex_groups.get('pelvis') or legs.vertex_groups.new(name='pelvis')
    for vl_r in legs.data.vertices:
        z_lr = float(vl_r.co.z)
        sd_lr = 'l' if float(vl_r.co.x) >= float(pel_l.x) else 'r'
        vg_th = legs.vertex_groups.get(f'thigh_{sd_lr}') or legs.vertex_groups.new(name=f'thigh_{sd_lr}')
        vg_ca = legs.vertex_groups.get(f'calf_{sd_lr}') or legs.vertex_groups.new(name=f'calf_{sd_lr}')
        vg_ft = legs.vertex_groups.get(f'foot_{sd_lr}') or legs.vertex_groups.new(name=f'foot_{sd_lr}')
        if z_lr >= float(th_l.z) - 0.055:
            tp_l = min(max((z_lr - (float(th_l.z) - 0.055)) / 0.100, 0.0), 1.0)
            wp_l = (tp_l * tp_l * (3.0 - 2.0 * tp_l)) * 0.85
            for g in list(vl_r.groups): legs.vertex_groups[g.group].remove([vl_r.index])
            vg_pel_l.add([vl_r.index], wp_l, 'REPLACE')
            vg_th.add([vl_r.index], 1.0 - wp_l, 'REPLACE')
        elif (float(ca_l.z) + 0.055) < z_lr < (float(th_l.z) - 0.055):
            for g in list(vl_r.groups): legs.vertex_groups[g.group].remove([vl_r.index])
            vg_th.add([vl_r.index], 1.0, 'REPLACE')
        elif (z_ft_p + 0.065) < z_lr < (float(ca_l.z) - 0.055):
            for g in list(vl_r.groups): legs.vertex_groups[g.group].remove([vl_r.index])
            vg_ca.add([vl_r.index], 1.0, 'REPLACE')
        elif z_lr <= z_ft_p + 0.065:
            wf_c = min(max((z_ft_p + 0.065 - z_lr) / 0.055, 0.0), 1.0) * 0.35
            for g in list(vl_r.groups): legs.vertex_groups[g.group].remove([vl_r.index])
            vg_ca.add([vl_r.index], 1.0 - wf_c, 'REPLACE')
            if wf_c > 1e-4: vg_ft.add([vl_r.index], wf_c, 'REPLACE')

    sabs, _ = _load_gate1_p01('p01_sabatons', '_p01_sabatons_src', gate1_dir)
    _remove_tiny_fragments(sabs, min_faces=45)
    min_zs = min(v.co.z for v in sabs.data.vertices)
    for vs in sabs.data.vertices:
        vs.co.z = max(0.005, vs.co.z - min_zs + 0.005)
        if vs.co.z > z_ft_p + 0.012: vs.co.z += 0.018 * min(max((vs.co.z - (z_ft_p + 0.012)) / 0.055, 0.0), 1.0)
    # Fill & round out the donor vertical outer-toe cleft on BOTH sabaton toe boxes by lifting concave
    # indented toe vertices smoothly out onto the convex toe-cap envelope + 20 passes forged Gothic fairing!
    mid_xs = float(pel_l.x)
    for sd_sb in ('l', 'r'):
        ft_c = jpos[f'foot_{sd_sb}']
        toe_ids = [
            v.index for v in sabs.data.vertices
            if ((v.co.x >= mid_xs) if sd_sb == 'l' else (v.co.x < mid_xs))
            and float(v.co.y) < float(ft_c.y) - 0.025
            and 0.004 < float(v.co.z) < 0.072
        ]
        if len(toe_ids) > 30:
            cx_t = sum(float(sabs.data.vertices[i].co.x) for i in toe_ids) / float(len(toe_ids))
            cy_t = float(ft_c.y) - 0.020
            nbins_t = 24
            r_hull = [0.0] * nbins_t
            z_hull = [0.020] * nbins_t
            v_bins: list[tuple[int, int, float, float, float]] = []
            for vi_t in toe_ids:
                vt = sabs.data.vertices[vi_t]
                dx_t, dy_t = float(vt.co.x) - cx_t, float(vt.co.y) - cy_t
                ang_t = math.atan2(dx_t, -dy_t)
                b_i = int(min(max((ang_t + math.pi) / (2.0 * math.pi) * nbins_t, 0.0), nbins_t - 1))
                rr_t = math.hypot(dx_t, dy_t)
                if rr_t > r_hull[b_i]:
                    r_hull[b_i] = rr_t
                if float(vt.co.z) > z_hull[b_i]:
                    z_hull[b_i] = float(vt.co.z)
                v_bins.append((vi_t, b_i, dx_t, dy_t, rr_t))
            for _ in range(6):
                r_hull = [0.25 * r_hull[(k - 1) % nbins_t] + 0.50 * r_hull[k] + 0.25 * r_hull[(k + 1) % nbins_t] for k in range(nbins_t)]
            for vi_t, b_i, dx_t, dy_t, rr_t in v_bins:
                vt = sabs.data.vertices[vi_t]
                if dy_t < -0.025 and rr_t > 0.015 and rr_t < r_hull[b_i] * 0.98:
                    if float(vt.co.z) < 0.068:
                        sc_r = (r_hull[b_i] * 0.99) / rr_t
                        vt.co.x = cx_t + dx_t * sc_r
                        vt.co.y = cy_t + dy_t * sc_r
                        vt.co.z = max(float(vt.co.z), 0.016)
    sabs.data.update(); ah.taubin_fair_surface(sabs, iters=18, lam=0.33, mu=-0.34)
    bm_sb = bmesh.new(); bm_sb.from_mesh(sabs.data)
    toe_cap_vs = [v for v in bm_sb.verts if float(v.co.z) < 0.070 and float(v.co.y) < float(fo_l.y) - 0.025]
    for _ in range(16):
        bmesh.ops.smooth_vert(bm_sb, verts=toe_cap_vs, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    sole_vs = [v for v in bm_sb.verts if float(v.co.z) < 0.032]
    for _ in range(8): bmesh.ops.smooth_vert(bm_sb, verts=sole_vs, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    bm_sb.normal_update(); bm_sb.to_mesh(sabs.data); bm_sb.free(); sabs.data.update()
    du.clear_mesh_outside_surface(sabs, b_posed_l, min_clearance_m=0.0130, max_search_m=0.085, smooth_iters=2, z_bounds=(0.0, z_ft_p + 0.14))
    for vs in sabs.data.vertices:
        if vs.co.z < 0.005: vs.co.z = 0.005
    sabs.data.update()
    # Snug the upper sabaton ankle cuff (`z > z_ft_p + 0.030`) smoothly inward around the ankle/greave axis
    # (`r_max = 0.050m`) so ZERO loose open-topped tin-can gap juts off the planted shin during Run (`18`)!
    for vs in sabs.data.vertices:
        if float(vs.co.z) > z_ft_p + 0.030:
            sd_ak = 'l' if float(vs.co.x) >= mid_xs else 'r'
            t_ak = min(max((float(vs.co.z) - (z_ft_p + 0.030)) / 0.090, 0.0), 1.0)
            w_ak = t_ak * t_ak * (3.0 - 2.0 * t_ak)
            c_ak = jpos[f'foot_{sd_ak}'].lerp(jpos[f'calf_{sd_ak}'], min(max((float(vs.co.z) - float(jpos[f'foot_{sd_ak}'].z)) / max(float(jpos[f'calf_{sd_ak}'].z - jpos[f'foot_{sd_ak}'].z), 0.1), 0.0), 1.0))
            rv_ak = Vector((float(vs.co.x) - float(c_ak.x), float(vs.co.y) - float(c_ak.y), 0.0))
            r_lim_ak = 0.056 - 0.008 * w_ak
            if rv_ak.length > r_lim_ak:
                sc_ak = (rv_ak.length * (1.0 - 0.85 * w_ak) + r_lim_ak * (0.85 * w_ak)) / rv_ak.length
                vs.co.x = float(c_ak.x) + rv_ak.x * sc_ak
                vs.co.y = float(c_ak.y) + rv_ak.y * sc_ak
    sabs.data.update()
    maps_s = am.export_gate1_direct_maps('p01', 'p01_sabatons', tex_dir, 'p01_Sabatons', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    _calibrate_forged_steel_maps(maps_s)
    am.assign_unified_pbr_slot(sabs, 'MI_p01_SabatonsSteel', maps_s); _crisp_plate_normals_and_flutes(sabs, maps=maps_s, disp_m=0.0, sharp_deg=42.0)
    # Ground-flush articulated sabaton skinning matching `SK_g04_ScoutBoots`: 100% `foot_*` behind ball,
    # smoothstep `0.0 -> 1.0` `ball_*` across `[ball.y + 0.025, ball.y - 0.035]` (100% `ball_*` on toe box!),
    # AND smooth `0% -> 58% calf_*` on upper ankle cuff (`z > z_ft_p + 0.045`) so cuff hugs the shin in Run (`18`)!
    sabs.vertex_groups.clear()
    for bn_s in ('calf_l', 'calf_r', 'foot_l', 'foot_r', 'ball_l', 'ball_r'):
        sabs.vertex_groups.new(name=bn_s)
    for vs in sabs.data.vertices:
        sd_s = 'l' if float(vs.co.x) >= mid_xs else 'r'
        if float(vs.co.z) > z_ft_p + 0.045:
            tc_s = min(max((float(vs.co.z) - (z_ft_p + 0.045)) / 0.075, 0.0), 1.0)
            wc_s = (tc_s * tc_s * (3.0 - 2.0 * tc_s)) * 0.58
            sabs.vertex_groups[f'calf_{sd_s}'].add([vs.index], wc_s, 'REPLACE')
            sabs.vertex_groups[f'foot_{sd_s}'].add([vs.index], 1.0 - wc_s, 'REPLACE')
            continue
        ball_p = jpos.get(f'ball_{sd_s}', jpos[f'foot_{sd_s}'] + Vector((0.0, -0.12, 0.0)))
        tb_s = min(max((float(ball_p.y) + 0.025 - float(vs.co.y)) / 0.060, 0.0), 1.0)
        wb_s = tb_s * tb_s * (3.0 - 2.0 * tb_s)
        if 1.0 - wb_s > 1e-4:
            sabs.vertex_groups[f'foot_{sd_s}'].add([vs.index], 1.0 - wb_s, 'REPLACE')
        if wb_s > 1e-4:
            sabs.vertex_groups[f'ball_{sd_s}'].add([vs.index], wb_s, 'REPLACE')
    sabs.parent = rig; sabs.matrix_parent_inverse = rig.matrix_world.inverted()
    ak._join_preserving_weights(legs, sabs); _crisp_plate_normals_and_flutes(legs, disp_m=0.0, sharp_deg=42.0)
    rh.fold_unposed_helper_weights(legs, rig, strict_lr_x=True, mid_x=float(pel_l.x))
    uv_l = garment_bake.check_contiguous_uv_charts(legs, per_material_slot=True, max_islands_by_slot={0: 48, 1: 84}, min_fill_by_slot={0: 0.40, 1: 0.45}, mirrored_slots={1})
    slot_cnt_l = {i: sum(1 for p in legs.data.polygons if p.material_index == i) for i in range(len(legs.data.materials))}
    morphs_l = wc.transfer_multibuild_morphs_from_body(legs, b_master, rigid_mode=False, clearance_m=0.0095, compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, ground_sole_zero=True)
    rh.regularize_morph_deltas(legs, iters=36)
    host_dbl_l = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_l is not None:
        ah.clear_morphs_outside_host(legs, host_dbl_l, min_clr=0.0125, smooth_iters=3); bpy.data.objects.remove(host_dbl_l, do_unlink=True)
    ah.enforce_all_build_body_clearance(legs, b_master, min_clearance_m=0.0145, compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, ground_sole_zero=True, smooth_iters=4)
    # Keep rigid steel sabaton toe caps (`slot 1`, `z < foot.z + 0.06`) uniformly scaled per build
    # (ZERO per-toe morph warping on `M100_F100` heavy builds!) + fair F100 steel calf/thigh plate smoothly.
    b_lk = legs.data.shape_keys.key_blocks['Basis']
    sab_vset = {vi for p in legs.data.polygons if p.material_index == 1 for vi in p.vertices}
    for bn_all in (*wc.CORNER_BUILDS, 'M050_F100'):
        if (kb_al := legs.data.shape_keys.key_blocks.get(bn_all)) is not None:
            sc_sab = 1.035 if 'F100' in bn_all else (1.015 if 'M100' in bn_all else (0.985 if bn_all == 'M000_F000' else 1.0))
            for iv_s in sab_vset:
                pt_sb = b_lk.data[iv_s].co
                sd_sb = 'l' if float(pt_sb.x) >= float(pel_l.x) else 'r'
                ank_sb = jpos[f'foot_{sd_sb}']
                kb_al.data[iv_s].co = Vector((
                    float(ank_sb.x) + (float(pt_sb.x) - float(ank_sb.x)) * sc_sab,
                    float(ank_sb.y) + (float(pt_sb.y) - float(ank_sb.y)) * sc_sab,
                    max(0.0, float(pt_sb.z) * sc_sab),
                ))
    for bn_fl in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_fl := legs.data.shape_keys.key_blocks.get(bn_fl)) is not None:
            for il_v, pt_lb in enumerate(b_lk.data):
                if float(fo_l.z) + 0.04 < float(pt_lb.co.z) < float(ca_l.z) + 0.02:
                    sd_l = 'l' if pt_lb.co.x >= float(pel_l.x) else 'r'
                    c_l = jpos[f'calf_{sd_l}'].lerp(jpos[f'foot_{sd_l}'], min(max((float(ca_l.z) - float(pt_lb.co.z)) / max(float(ca_l.z - jpos[f'foot_{sd_l}'].z), 0.1), 0.0), 1.0))
                    rv_l = Vector((kb_fl.data[il_v].co.x - c_l.x, kb_fl.data[il_v].co.y - c_l.y, 0.0))
                    if rv_l.length > 0.025: kb_fl.data[il_v].co.x += (rv_l.x / rv_l.length) * 0.006; kb_fl.data[il_v].co.y += (rv_l.y / rv_l.length) * 0.006
    # CRITICAL F100/ALL-BUILD PELVIS & CENTER GROIN-ARCH CLAMP:
    # 1) Keep `SK_p01_LegPlateSabatons`'s upper pelvis/hip hose (`z > pel_l.z - 0.14`) strictly `>= 20mm` INSIDE
    #    `SK_p01_TorsoPlate`'s cuirass waist & hip tassets across EVERY build (`Basis` + `F100`), AND
    # 2) Inside the open center groin arch (`|x| < 11.5cm`, where `SK_p01_TorsoPlate` has zero polygons!), clamp
    #    `SK_p01_LegPlateSabatons`'s dark anterior groin dome strictly `>= 32mm` BEHIND `SK_p01_MailSkirtRender`
    #    across EVERY build so live ChaosCloth riveted silver chainmail fills 100% of the open groin arch!
    host_tp_l = None
    if (out_dir / 'p01_torso_plate.blend').is_file():
        with bpy.data.libraries.load(str(out_dir / 'p01_torso_plate.blend'), link=False) as (st_s, dt_s):
            if 'SK_p01_TorsoPlate' in st_s.objects: dt_s.objects = ['SK_p01_TorsoPlate']
        host_tp_l = dt_s.objects[0] if dt_s.objects else None
    host_ms_l = None
    if (out_dir / 'p01_mail_skirt_ref.blend').is_file():
        with bpy.data.libraries.load(str(out_dir / 'p01_mail_skirt_ref.blend'), link=False) as (sm_s, dm_s):
            if 'SK_p01_MailSkirtRender' in sm_s.objects: dm_s.objects = ['SK_p01_MailSkirtRender']
        host_ms_l = dm_s.objects[0] if dm_s.objects else None
    if host_tp_l is not None or host_ms_l is not None:
        from mathutils.bvhtree import BVHTree as _BVH_LP
        sc_tp, tp_tris_l = 1.0, []
        if host_tp_l is not None:
            bpy.context.collection.objects.link(host_tp_l)
            sc_tp = 0.01 if max(v.co.z for v in host_tp_l.data.vertices) > 5.0 else 1.0
            host_tp_l.data.calc_loop_triangles()
            tp_tris_l = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_tp_l.data.loop_triangles]
        sc_ms, ms_tris_l = 1.0, []
        if host_ms_l is not None:
            bpy.context.collection.objects.link(host_ms_l)
            sc_ms = 0.01 if max(v.co.z for v in host_ms_l.data.vertices) > 5.0 else 1.0
            host_ms_l.data.calc_loop_triangles()
            ms_tris_l = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_ms_l.data.loop_triangles]
        for kb_leg in legs.data.shape_keys.key_blocks:
            if kb_leg.name == 'stature_scale':
                continue
            is_f100_l = 'F100' in kb_leg.name
            bvh_tp_l = None
            if host_tp_l is not None and tp_tris_l:
                kb_tp_m = (host_tp_l.data.shape_keys.key_blocks.get(kb_leg.name) if host_tp_l.data.shape_keys else None)
                tp_pts = [(pt.co * sc_tp)[:] for pt in kb_tp_m.data] if kb_tp_m is not None else [(v.co * sc_tp)[:] for v in host_tp_l.data.vertices]
                bvh_tp_l = _BVH_LP.FromPolygons(tp_pts, tp_tris_l, all_triangles=True)
            bvh_ms_l = None
            if host_ms_l is not None and ms_tris_l:
                kb_ms_m = (host_ms_l.data.shape_keys.key_blocks.get(kb_leg.name) if host_ms_l.data.shape_keys else None)
                ms_pts = [(pt.co * sc_ms)[:] for pt in kb_ms_m.data] if kb_ms_m is not None else [(v.co * sc_ms)[:] for v in host_ms_l.data.vertices]
                bvh_ms_l = _BVH_LP.FromPolygons(ms_pts, ms_tris_l, all_triangles=True)
            for il_v, pt_lb in enumerate(b_lk.data):
                pl_k = kb_leg.data[il_v].co
                # (a) Center groin-arch tuck strictly >=38mm behind live ChaosCloth `SK_p01_MailSkirtRender` across
                # FULL open arch height (`z > th_l.z - 0.20`, `|x| < 11.5cm`) so ZERO dark leg-pelvis dome pokes out
                # through the riveted silver chainmail skirt in `10`, `11`, `18`, `20`, `22`, `23`!
                ax_gr = abs(float(pt_lb.co.x) - float(pel_l.x))
                if ax_gr < 0.115 and float(pt_lb.co.z) > float(th_l.z) - 0.20 and float(pl_k.y) < float(pel_l.y) - 0.010:
                    tz_gr = min(max((float(pt_lb.co.z) - (float(th_l.z) - 0.20)) / 0.075, 0.0), 1.0)
                    tx_gr = 1.0 - min(max((ax_gr - 0.082) / 0.033, 0.0), 1.0)
                    w_gr_l = (tz_gr * tz_gr * (3.0 - 2.0 * tz_gr)) * (tx_gr * tx_gr * (3.0 - 2.0 * tx_gr))
                    y_back_ms = -0.132 if not is_f100_l else -0.175
                    if bvh_ms_l is not None:
                        hit_ms = bvh_ms_l.ray_cast(Vector((float(pl_k.x), -0.75, float(pl_k.z))), Vector((0.0, 1.0, 0.0)), 0.85)[0]
                        if hit_ms is not None:
                            y_back_ms = max(y_back_ms, float(hit_ms.y) + 0.038)
                    if float(pl_k.y) < y_back_ms:
                        pl_k.y = float(pl_k.y) * (1.0 - w_gr_l) + y_back_ms * w_gr_l
                if float(pt_lb.co.z) <= float(pel_l.z) - 0.14:
                    continue
                tz_pl = min(max((float(pt_lb.co.z) - (float(pel_l.z) - 0.14)) / 0.12, 0.0), 1.0)
                w_pl = tz_pl * tz_pl * (3.0 - 2.0 * tz_pl)
                # (b) Hard F100 anterior belly tuck strictly behind cuirass (`y >= -0.205`)
                if is_f100_l and float(pl_k.y) < float(pel_l.y) - 0.02:
                    xn_pl = min(abs(float(pl_k.x) - float(pel_l.x)) / 0.25, 1.0)
                    y_floor_pl = -0.205 * (1.0 - 0.24 * (xn_pl ** 2))
                    if float(pl_k.y) < y_floor_pl:
                        pl_k.y = float(pl_k.y) * (1.0 - w_pl) + y_floor_pl * w_pl
                # (c) Radial inward clamp `>= 24mm` (F100) / `>= 14mm` (Basis) inside TorsoPlate outer shell along hips/waist
                if bvh_tp_l is not None:
                    rv_pl = Vector((float(pl_k.x) - float(pel_l.x), float(pl_k.y) - float(pel_l.y), 0.0))
                    if rv_pl.length > 0.04:
                        rdir_pl = rv_pl.normalized()
                        orig_pl = Vector((float(pel_l.x), float(pel_l.y), float(pl_k.z))) + rdir_pl * 0.65
                        hit_pl = bvh_tp_l.ray_cast(orig_pl, -rdir_pl, 0.65)[0]
                        if hit_pl is not None:
                            r_tp = Vector((float(hit_pl.x) - float(pel_l.x), float(hit_pl.y) - float(pel_l.y), 0.0)).length
                            r_lim_pl = max(0.04, r_tp - (0.024 if is_f100_l else 0.014))
                            if rv_pl.length > r_lim_pl:
                                r_new = rv_pl.length * (1.0 - w_pl) + r_lim_pl * w_pl
                                pl_k.x = float(pel_l.x) + rdir_pl.x * r_new
                                pl_k.y = float(pel_l.y) + rdir_pl.y * r_new
        for il_v, pt_lb in enumerate(b_lk.data):
            legs.data.vertices[il_v].co = pt_lb.co.copy()
        legs.data.update()
        if host_tp_l is not None: bpy.data.objects.remove(host_tp_l, do_unlink=True)
        if host_ms_l is not None: bpy.data.objects.remove(host_ms_l, do_unlink=True)
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed_l, rim_inset_m=0.028, name='SM_p01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_p01_Legs_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_p01_LegPlateSabatons.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_legs_sabatons.blend'))
    res['legPlate'] = {'tris': _tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': slot_cnt_l, 'morphs': morphs_l, 'uvAudit': uv_l, 'maps': {'legs': maps_l, 'sabatons': maps_s}, 'fbx': (out_dir / 'SK_p01_LegPlateSabatons.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Legs_ClipProxy.fbx').as_posix()}

    # Piece 4: SK_p01_Gauntlets30 (clean intact donor gauntlets + 30/30 isolated finger bones + folded forearm twist -> 0 thumb fin, 0 palm dot, 0 wrist pinch!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gaunt, _ = _load_gate1_p01('p01_gauntlets', 'SK_p01_Gauntlets30', gate1_dir); ah.keep_top_n_components(gaunt, n_keep=2)
    garment_body.smooth_outward_clearance(gaunt, [b_posed_g], ease_m=0.0085, diff_iters=16)
    maps_g = am.export_gate1_direct_maps('p01', 'p01_gauntlets', tex_dir, 'p01_Gauntlets', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    _calibrate_forged_steel_maps(maps_g)
    am.assign_unified_pbr_slot(gaunt, 'MI_p01_GauntletsSteel', maps_g); _crisp_plate_normals_and_flutes(gaunt, maps=maps_g, disp_m=0.0, sharp_deg=38.0)
    uv_g = garment_bake.check_contiguous_uv_charts(gaunt, max_islands=84, min_fill=0.45, mirrored_uv=True)
    import ue5_hand_collar_ops as hco_p
    sp_xgp = float(jpos['pelvis'].x)
    wc.skin_ue5_garment(gaunt, b_posed_g, rig, jpos, mode='gloves_30bone', max_influences=8); rh.fold_unposed_helper_weights(gaunt, rig, isolate_fingers=False, strict_lr_x=True, mid_x=sp_xgp)
    n_fingers = hco_p.fit_donor_30bone_hand_over_body(gaunt, b_posed_g, jpos, min_clr=0.0052)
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
    ah.enforce_all_build_body_clearance(gaunt, b_master, min_clearance_m=0.0085, compression_weights={'compress_cuff_wrist': 1.0}, include_basis=True, skip_verts=skip_hand_p)
    hco_p.clear_hand_morphs_all_builds(gaunt, b_master, jpos, min_clr=0.0052)
    # Match `SK_p01_TorsoPlate`'s +3.4cm F100 lateral forearm clearance so gauntlets clear heavy-build hips cleanly!
    for bn_gf in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_gf := gaunt.data.shape_keys.key_blocks.get(bn_gf)) is not None:
            for iv_gf, pt_gb in enumerate(gaunt.data.shape_keys.key_blocks['Basis'].data):
                kb_gf.data[iv_gf].co.x += math.copysign(0.034, float(pt_gb.co.x) - sp_xgp)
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
    for vh_g in h_closed.data.vertices:
        if float(vh_g.co.z) < float(jpos['neck_01'].z) + 0.025:
            wt_hg = min(max((float(jpos['neck_01'].z) + 0.025 - float(vh_g.co.z)) / 0.070, 0.0), 1.0)
            vh_g.co.z -= 0.006 * wt_hg
    h_closed.data.update()
    if head_obj is not None:
        du.clear_mesh_outside_surface(h_closed, head_obj, min_clearance_m=0.0175, max_search_m=0.065, smooth_iters=3)
        # Extra rear-cranium & nape clearance (`+6.5 mm`, `z < head.z + 0.135`) -> 0 occipital skull speck in Split Lunge/Deep Squat!
        for vh_r in h_closed.data.vertices:
            if float(vh_r.co.y) > float(jpos['neck_01'].y) + 0.01 and float(vh_r.co.z) < float(jpos['head'].z) + 0.135:
                vh_r.co.y += 0.0065
        h_closed.data.update()
    host_tp = _load_host_blend(out_dir / 'p01_torso_plate.blend', 'SK_p01_TorsoPlate')
    if host_tp is not None:
        du.clear_mesh_outside_surface(h_closed, host_tp, min_clearance_m=0.0085, max_search_m=0.048, smooth_iters=4, z_bounds=(float(jpos['neck_01'].z) - 0.14, float(jpos['neck_01'].z) + 0.10))
        bpy.data.objects.remove(host_tp, do_unlink=True)
    maps_h = am.export_gate1_direct_maps('p01', 'p01_helm', tex_dir, 'p01_Helm', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    _calibrate_forged_steel_maps(maps_h)
    am.assign_unified_pbr_slot(h_closed, 'MI_p01_HelmSteel', maps_h)
    while len(h_closed.data.materials) > 1:
        h_closed.data.materials.pop(index=len(h_closed.data.materials) - 1)
    h_closed.data.materials.append(bpy.data.materials.get('MI_p01_ArmingDoublet') or _fresh_mat('MI_p01_ArmingDoublet'))
    # Classify outer steel shell vs interior back-facing lining on `h_closed` (WITHOUT deleting inner faces so
    # baked UV fill stays >=0.26 and islands <=66!): ONLY lift outer brow/temple faces onto the smooth convex
    # Gothic ellipsoidal dome, then strictly clamp EVERY inner-wall vertex >=14mm INSIDE the outer shell BVH
    # -> 100% eliminates the black brow dent in `10`, `18`, `22`, `23` while preserving intact helmet UVs!
    z_hd_c = float(jpos['head'].z)
    bm_hin = bmesh.new(); bm_hin.from_mesh(h_closed.data); bm_hin.verts.ensure_lookup_table(); bm_hin.normal_update()
    h_in_vs = {
        v.index for v in bm_hin.verts
        if float(v.co.z) > float(jpos['neck_01'].z) + 0.015
        and (v.co - h_ctr).length > 0.03
        and float(v.normal.dot((v.co - h_ctr).normalized())) < -0.12
    }
    bm_hin.free()
    for vh_t in h_closed.data.vertices:
        if vh_t.index in h_in_vs:
            continue
        dx_t = float(vh_t.co.x) - h_ctr.x
        dy_t = float(vh_t.co.y) - h_ctr.y
        dz_t = float(vh_t.co.z) - (z_hd_c + 0.045)
        if abs(dx_t) > 0.048 and dy_t < 0.015 and (z_hd_c - 0.005) < float(vh_t.co.z) < (z_hd_c + 0.105):
            e_r = math.sqrt((dx_t / 0.104) ** 2 + (dy_t / 0.132) ** 2 + (dz_t / 0.115) ** 2)
            if 0.45 < e_r < 0.96:
                sc_e = 0.97 / e_r
                vh_t.co.x = h_ctr.x + dx_t * sc_e
                vh_t.co.y = h_ctr.y + dy_t * sc_e
        # Lift any sunken concave outer brow dent above the ocular slit (`z_hd + 0.048 .. z_hd + 0.132`)
        if dy_t < 0.005 and (z_hd_c + 0.048) < float(vh_t.co.z) < (z_hd_c + 0.132) and abs(dx_t) < 0.105:
            e_b = math.sqrt((dx_t / 0.102) ** 2 + (dy_t / 0.130) ** 2 + ((float(vh_t.co.z) - (z_hd_c + 0.052)) / 0.118) ** 2)
            if 0.55 < e_b < 0.985:
                sc_b = 0.99 / e_b
                vh_t.co.x = h_ctr.x + dx_t * sc_b
                vh_t.co.y = h_ctr.y + dy_t * sc_b
                vh_t.co.z = (z_hd_c + 0.052) + (float(vh_t.co.z) - (z_hd_c + 0.052)) * sc_b
    h_closed.data.update()
    # Smooth forged steel shading + cranium clearance FIRST, THEN final bit-for-bit `+X -> -X` mirror symmetry!
    ah.taubin_fair_surface(h_closed, iters=22, lam=0.33, mu=-0.34)
    if head_obj is not None:
        du.clear_mesh_outside_surface(h_closed, head_obj, min_clearance_m=0.0155, max_search_m=0.065, smooth_iters=2)
    bm_hm = bmesh.new(); bm_hm.from_mesh(h_closed.data); uv_hm = bm_hm.loops.layers.uv.active or bm_hm.loops.layers.uv.new('UVMap')
    bmesh.ops.bisect_plane(
        bm_hm, geom=list(bm_hm.verts) + list(bm_hm.edges) + list(bm_hm.faces), dist=1e-5,
        plane_co=Vector((h_ctr.x, h_ctr.y, z_hd_c)), plane_no=Vector((-1.0, 0.0, 0.0)), clear_outer=True,
    )
    bm_hm.verts.index_update(); bm_hm.verts.ensure_lookup_table(); bm_hm.faces.ensure_lookup_table()
    orig_hv, orig_hf = list(bm_hm.verts), list(bm_hm.faces)
    v_mir_h = {}
    for vh_o in orig_hv:
        if abs(float(vh_o.co.x) - h_ctr.x) < 0.0005:
            vh_o.co.x = h_ctr.x
            v_mir_h[vh_o.index] = vh_o
        else:
            v_mir_h[vh_o.index] = bm_hm.verts.new(Vector((2.0 * h_ctr.x - vh_o.co.x, vh_o.co.y, vh_o.co.z)))
    for fo_h in orig_hf:
        mvs_h = [v_mir_h[v.index] for v in reversed(fo_h.verts)]
        try:
            fm_h = bm_hm.faces.new(tuple(mvs_h))
            fm_h.smooth = True
            fm_h.material_index = fo_h.material_index
            for lm_h, lo_h in zip(fm_h.loops, reversed(list(fo_h.loops))):
                lm_h[uv_hm].uv = lo_h[uv_hm].uv.copy()
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm_hm, verts=list(bm_hm.verts), dist=0.0008)
    bmesh.ops.recalc_face_normals(bm_hm, faces=list(bm_hm.faces))
    bm_hm.to_mesh(h_closed.data); bm_hm.free(); h_closed.data.update()
    # Final inner-wall radial clamp on mirrored `h_closed`: pull EVERY back-facing interior vertex >=14mm
    # strictly INSIDE the outer helmet shell BVH so ZERO dark interior faces ever poke out above the eye slit!
    from mathutils.bvhtree import BVHTree as _BVH_HCL
    bm_hi2 = bmesh.new(); bm_hi2.from_mesh(h_closed.data); bm_hi2.verts.ensure_lookup_table(); bm_hi2.normal_update()
    hi2_vs = {
        v.index for v in bm_hi2.verts
        if float(v.co.z) > float(jpos['neck_01'].z) + 0.015
        and (v.co - h_ctr).length > 0.03
        and float(v.normal.dot((v.co - h_ctr).normalized())) < -0.10
    }
    bm_hi2.free()
    h_closed.data.calc_loop_triangles()
    ho_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in h_closed.data.loop_triangles
        if lt.vertices[0] not in hi2_vs and lt.vertices[1] not in hi2_vs and lt.vertices[2] not in hi2_vs
    ]
    if hi2_vs and ho_tris:
        bvh_ho = _BVH_HCL.FromPolygons([v.co[:] for v in h_closed.data.vertices], ho_tris, all_triangles=True)
        for iv_hi in hi2_vs:
            phi = h_closed.data.vertices[iv_hi].co
            dv_h = phi - h_ctr
            if dv_h.length > 0.03:
                dh_n = dv_h.normalized()
                hh_o = bvh_ho.ray_cast(h_ctr + dh_n * 0.35, -dh_n, 0.35)[0]
                if hh_o is not None:
                    r_max_h = max(0.04, float((hh_o - h_ctr).length) - 0.014)
                    if dv_h.length > r_max_h:
                        h_closed.data.vertices[iv_hi].co = h_ctr + dh_n * r_max_h
        h_closed.data.update()
    _crisp_plate_normals_and_flutes(h_closed, maps=maps_h, disp_m=0.0, sharp_deg=52.0)
    armor_rig.skin_armor_piece(h_closed, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_closed.matrix_parent_inverse = rig.matrix_world.inverted()
    h_open = ah.derive_sculpted_open_visor_helm(h_closed, head_obj, h_ctr, jpos, name='SK_p01_HelmOpen')
    # Place dark ocular shadow baffle strictly INSIDE `h_closed` (`>= 10 mm` inside outer steel shell!) yet IN FRONT of
    # face/eyelids (raycast-clamped against `h_closed` BVH so ZERO baffle corner can EVER protrude outside the visor!)
    from mathutils.bvhtree import BVHTree as _BVH_H
    h_closed.data.calc_loop_triangles()
    bvh_hc = _BVH_H.FromPolygons([v.co[:] for v in h_closed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in h_closed.data.loop_triangles], all_triangles=True)
    bm_hb = bmesh.new(); bm_hb.from_mesh(h_closed.data); uv_hb = bm_hb.loops.layers.uv.active or bm_hb.loops.layers.uv.new('UVMap')
    z_oc0, z_oc1 = float(jpos['head'].z) + 0.005, float(jpos['head'].z) + 0.088
    angs_oc = (-1.15, -0.82, -0.48, -0.16, 0.16, 0.48, 0.82, 1.15)
    b_arc = []
    for z_oc in (z_oc0, z_oc1):
        c_oc = Vector((h_ctr.x, h_ctr.y, z_oc))
        for a in angs_oc:
            rdir = Vector((math.sin(a), -math.cos(a), 0.0)).normalized()
            hit_hc = bvh_hc.ray_cast(c_oc + rdir * 0.30, -rdir, 0.30)[0]
            r_in = max(0.055, (float((hit_hc - c_oc).dot(rdir)) - 0.014) if hit_hc is not None else 0.095)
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
    # `h_open` is a trimmed subset sharing `h_closed`'s verified mirrored `T_p01_Helm_*` atlas without repacking!
    uv_ho = garment_bake.check_contiguous_uv_charts(h_open, per_material_slot=True, max_islands_by_slot={0: 84, 1: 64}, min_fill_by_slot={0: 0.16, 1: 0.0}, mirrored_slots={0})
    def _head_locked_morphs(ho) -> list[str]:
        if ho.data.shape_keys is None: ho.shape_key_add(name='Basis', from_mix=False)
        names_h = []
        for bn_h in dict.fromkeys((*wc.CORNER_BUILDS, 'M050_F100', 'stature_scale')):
            kb = ho.shape_key_add(name=bn_h, from_mix=False)
            sc_xy = 1.115 if 'F100' in bn_h else (0.985 if bn_h == 'M000_F000' else 1.055 if 'M100' in bn_h else 1.0)
            sc_z = 1.05 if bn_h == 'stature_scale' else 1.0
            dz_f = 0.016 if 'F100' in bn_h else 0.0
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
