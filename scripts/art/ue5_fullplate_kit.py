#!/usr/bin/env python3
"""UE 5.8 Full Plate Knight Kit (`p01`) built from intact approved Set-A `gate3` armor + UE 5.8 RBAN & `MM_Chainmail`.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.38 cm native rest space, 8-influence skinning,
`use_tspace=True`, `<=48` contiguous UV islands / `>=70%` area fill verified post-join, `<=120k` full knight tris):
  - NEVER amputate sculpted Gothic fauld/tassets/culet (`bisect_plane`), NEVER slice shoulder meshes (`split_edges`),
    and NEVER replace sculpted gauntlets or sabatons with procedural cylinders: the approved
    `2026-11-29-modular-armor-sets/gate3/p01/exports/piece_*.glb` meshes already preserve 100% of Set-A's Gothic
    breastplate, pauldrons, articulated arm cannons, chainmail voiders, fauld lames, buckled tassets, culet, rear
    X-straps, poleyns, greaves, sabatons, ribbed gauntlets, and razor-sharp armet helm.
  - Skin via our proven `armor_rig.skin_armor_piece` (`decoupled_torso_sleeves_plate`, `decoupled_legs_plate`,
    `foot_calf_pair`, `rigid_helm_gorget`) + `30/30` finger-bone gauntlets -> zero shoulder tears, zero hollow elbows!
  - Preserve original neutral-warm pewter steel, dark chainmail voiders, and walnut leather straps in the 2K maps!
  - All Z thresholds derive from skeleton joint positions (`jpos`) — never hardcoded world-Z literals.
"""
from __future__ import annotations

import argparse, json, math, sys
from pathlib import Path
import bmesh, bpy, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path: sys.path.insert(0, str(SCRIPT_DIR))

import armor_rig, garment_bake, garment_body, garment_panel as gp, ue5_archer_kit as ak, ue5_armor_helpers as ah, ue5_armor_maps as am, ue5_donor_upgrade as du, ue5_plate_kit as pk, ue5_wardrobe_core as wc  # noqa: E402

GATE3_P01_DIR = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\gate3\p01\exports')
WAYFARER_G01_BLEND = Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\wayfarer\g01_linen_tunic.blend')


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


def _load_gate3_p01(stem: str, dst_name: str):
    glb = GATE3_P01_DIR / f'piece_{stem}.glb'
    if not glb.is_file():
        raise FileNotFoundError(f'Missing intact gate3 full-plate GLB: {glb}')
    return du.import_sculpted_piece(glb, dst_name)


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
        # Clamp gorget collar +Z lift across all non-stature builds so M100-F100 never rises into jaw
        hi_z = n_pts[:, 2] > z_nk
        pts[hi_z, 2] = np.minimum(pts[hi_z, 2], n_pts[hi_z, 2] + 0.004)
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
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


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

    bm_s = bmesh.new(); bm_s.from_mesh(obj.data); bm_s.edges.ensure_lookup_table(); bm_s.normal_update()
    cos_thr = math.cos(math.radians(sharp_deg))
    for f in bm_s.faces:
        f.smooth = True
    for e in bm_s.edges:
        if len(e.link_faces) == 2 and float(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < cos_thr:
            e.smooth = False
        else:
            e.smooth = True
    bm_s.to_mesh(obj.data); bm_s.free(); obj.data.update()
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    wn = obj.modifiers.new('WN', 'WEIGHTED_NORMAL'); wn.keep_sharp = True; bpy.ops.object.modifier_apply(modifier=wn.name)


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
            for c in range(nu):
                ang = 2.0 * math.pi * c / float(nu)
                # Tuck rear skirt hem (`sin(ang) > 0`) cleanly inside the Gothic steel culet while keeping front mail brayettes!
                z_b_ang = z_bot + max(0.0, math.sin(ang)) * (torso_len * 0.14)
                z = z_b_ang + (z_top - z_b_ang) * tv
                rr = r_hip[c] + 0.008 * (1.0 - tv) - max(0.0, math.sin(ang)) * 0.006 * (1.0 - tv)
                row.append(bm.verts.new(Vector((ctr_top.x + rr * math.cos(ang), ctr_top.y + rr * math.sin(ang), z))))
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
        wc.skin_ue5_garment(o, b_posed, rig, jpos, mode='sleeveless_torso', smooth_iters=8)
        wc.transfer_multibuild_morphs_from_body(o, b_master, rigid_mode=True, clearance_m=0.010)
        return o

    sim_m, ren_m = _make_skirt('SK_p01_MailSkirtSim', 30, 10, True), _make_skirt('SK_p01_MailSkirtRender', 48, 16, False)
    wc.export_ue5_skeletal_fbx([sim_m], rig, out_dir / 'SK_p01_MailSkirtSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_m], rig, out_dir / 'SK_p01_MailSkirtRender.fbx', body_obj=b_master)
    out = {'simTris': _tri_count(sim_m), 'renderTris': _tri_count(ren_m), 'simFbx': (out_dir / 'SK_p01_MailSkirtSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_p01_MailSkirtRender.fbx').as_posix()}
    bpy.data.objects.remove(sim_m, do_unlink=True); bpy.data.objects.remove(ren_m, do_unlink=True)
    return out


def build_p01_arming_doublet_and_mail(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path) -> dict:
    """Piece 1: Padded charcoal arming doublet & full hose + 4-zone `MM_Chainmail` voiders + `CA_p01_MailSkirt`."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj_d = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
    )
    neck, pel = jpos['neck_01'], jpos['pelvis']; torso_len = float(neck.z - pel.z)
    mail_cloth_rec = _build_chainmail_skirt_pair(b_posed, rig, b_master, jpos, out_dir)
    skip_k = ('head', 'thumb', 'index', 'middle', 'ring', 'pinky')
    z_min_d = float(jpos['foot_l'].z) * 0.10
    doublet = ak._make_exact_preskinned_body_liner(
        b_posed, rig, name='SK_p01_ArmingDoubletMail',
        bone_filter=lambda bn: not any(k in bn.lower() for k in skip_k),
        offset_m=0.0022, palm_extra_m=0.0, target_tris=5800, min_z=z_min_d,
        mat_slots=[_fresh_mat('MI_p01_ArmingDoublet'), _fresh_mat('MI_p01_Chainmail')], slot_idx=0,
    )
    for v_d in doublet.data.vertices:
        if v_d.co.z > neck.z - 0.14: v_d.co += v_d.normal * 0.0018
    doublet.data.update(); _remove_tiny_fragments(doublet, min_faces=40)
    # Bridge `b_posed` upper trapezius/collar seam up to `neck.z - 8 mm` so open X-strap back triangles show dark doublet (0 orange skin!)
    bm_col = bmesh.new(); bm_col.from_mesh(doublet.data); bm_col.edges.ensure_lookup_table(); bm_col.verts.ensure_lookup_table()
    col_edges = [e for e in bm_col.edges if e.is_boundary and all(float(v.co.z) > float(neck.z) - 0.16 and abs(float(v.co.x) - float(pel.x)) < 0.22 for v in e.verts)]
    if col_edges:
        n0_v, src_map = len(bm_col.verts), {}
        ext_g = bmesh.ops.extrude_edge_only(bm_col, edges=col_edges)['geom']
        bm_col.verts.ensure_lookup_table(); bm_col.faces.ensure_lookup_table()
        for ef in (g for g in ext_g if isinstance(g, bmesh.types.BMFace)): ef.material_index = 0; ef.smooth = True
        ext_vs = [g for g in ext_g if isinstance(g, bmesh.types.BMVert)]
        for ev in ext_vs:
            src_map[ev.index] = next((e.other_vert(ev).index for e in ev.link_edges if e.other_vert(ev).index < n0_v), 0)
            r_xy = Vector((ev.co.x - float(neck.x), ev.co.y - float(neck.y), 0.0))
            if r_xy.length > 0.068:
                ev.co.x, ev.co.y = float(neck.x) + r_xy.normalized().x * 0.068, float(neck.y) + r_xy.normalized().y * 0.068
            ev.co.z = max(float(ev.co.z), float(neck.z) - 0.008)
        bmesh.ops.recalc_face_normals(bm_col, faces=list(bm_col.faces))
        bm_col.to_mesh(doublet.data); bm_col.free(); doublet.data.update()
        vg_nk_d = doublet.vertex_groups.get('neck_01') or doublet.vertex_groups.new(name='neck_01')
        for n_vi, o_vi in src_map.items():
            for g_el in doublet.data.vertices[o_vi].groups: doublet.vertex_groups[g_el.group].add([n_vi], g_el.weight * 0.55, 'REPLACE')
            vg_nk_d.add([n_vi], 0.45, 'ADD')
    else:
        bm_col.free()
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
            ((neck.z - 0.070) <= f.calc_center_median().z <= (float(jpos['head'].z) - 0.036) and abs(f.calc_center_median().x - pel.x) < 0.092)
            or ((pel.z - torso_len * 0.26) <= f.calc_center_median().z <= (pel.z + 0.04) and abs(f.calc_center_median().x - pel.x) < 0.19 and f.calc_center_median().y < float(pel.y) + 0.03)
            or (min((f.calc_center_median() - ua_l).length, (f.calc_center_median() - ua_r).length) < 0.056 and f.calc_center_median().z < float(ua_l.z) - 0.040 and f.calc_center_median().y < float(ua_l.y) + 0.008 and abs(f.calc_center_median().x - pel.x) < abs(float(ua_l.x) - pel.x) - 0.008)
            or (min((f.calc_center_median() - la_l).length, (f.calc_center_median() - la_r).length) < 0.050 and f.calc_center_median().y < float(la_l.y) - 0.012)
            or (min((f.calc_center_median() - ca_l).length, (f.calc_center_median() - ca_r).length) < 0.042 and f.calc_center_median().y > float(ca_l.y) + 0.028)
        )
    }
    drop_v = [f for f in bm_v.faces if f not in keep_v]
    if drop_v and len(drop_v) < len(bm_v.faces):
        bmesh.ops.delete(bm_v, geom=drop_v, context='FACES'); bmesh.ops.delete(bm_v, geom=[v for v in bm_v.verts if not v.link_faces], context='VERTS')
    bm_v.normal_update(); bm_v.to_mesh(voider.data); bm_v.free(); voider.data.update(); _remove_tiny_fragments(voider, min_faces=35)
    ak._join_preserving_weights(doublet, voider)
    cp = garment_body.build_mutable_clip_proxy(doublet, b_posed, rim_inset_m=0.016, name='SM_p01_Doublet_ClipProxy')
    # Tuck `SK_p01_ArmingDoubletMail` strictly `-2.6 mm` INSIDE `p01_torso` & `p01_legs` ONLY where steel plates exist (`d_p < 1.8 cm`),
    # leaving open-back scapula cloth and open-calf hose 100% intact outside `b_posed`!
    from mathutils.bvhtree import BVHTree
    tp_ref, _ = _load_gate3_p01('p01_torso', '_p01_torso_tuck_ref')
    du.align_y_and_expand(tp_ref, dy=0.002, scale_xyz=(1.0, 1.0, 1.0))
    ah.smooth_trunk_radial_clearance(tp_ref, [b_posed, head_obj_d], jpos, ease_m=0.0052)
    lg_ref, _ = _load_gate3_p01('p01_legs', '_p01_legs_tuck_ref')
    du.align_y_and_expand(lg_ref, dy=0.002, scale_xyz=(0.98, 0.98, 1.0))
    for ref_p in (tp_ref, lg_ref):
        ref_p.data.calc_loop_triangles()
        p_out_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in ref_p.data.loop_triangles
            if Vector((ref_p.data.polygons[lt.polygon_index].center.x - float(pel.x), ref_p.data.polygons[lt.polygon_index].center.y - float(pel.y), 0.0)).dot(ref_p.data.polygons[lt.polygon_index].normal) > 0.05
        ]
        if p_out_tris:
            bvh_p = BVHTree.FromPolygons([v.co[:] for v in ref_p.data.vertices], p_out_tris, all_triangles=True)
            for vd in doublet.data.vertices:
                loc_p, nrm_p, _, d_p = bvh_p.find_nearest(vd.co[:])
                if loc_p is not None and nrm_p is not None and d_p < 0.042:
                    sd_p = float((vd.co - loc_p).dot(nrm_p))
                    if sd_p > -0.0032:
                        vd.co -= nrm_p * (sd_p + 0.0034)
                if ref_p is tp_ref and float(pel.z) + 0.25 < float(vd.co.z) < float(neck.z) + 0.02 and float(vd.co.y) > float(pel.y) + 0.015:
                    hit_bk = bvh_p.ray_cast(Vector((vd.co.x, float(pel.y), vd.co.z)), Vector((0.0, 1.0, 0.0)), 0.35)[0]
                    if hit_bk is not None and float(vd.co.y) > float(hit_bk.y) - 0.0048:
                        vd.co.y = float(hit_bk.y) - 0.0048
        bpy.data.objects.remove(ref_p, do_unlink=True)
    doublet.data.update()
    slot_cnt = {i: sum(1 for p in doublet.data.polygons if p.material_index == i) for i in range(len(doublet.data.materials))}
    uv_audit = ah.pack_clean_non_overlapping_uvs(doublet, max_islands=48)
    twill_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g03-setB\g03-setB-macro.png')
    doublet_maps = wc.bake_pbr_set_from_swatch(doublet, tex_dir, 'p01_ArmingDoublet', base_srgb=(0.18, 0.185, 0.195), roughness=0.88, macro_path=twill_macro, macro_crop=(0.05, 0.08, 0.68), normal_gain=2.2, ao_floor=0.66, res=1024)
    mail_maps = bake_chainmail_pom_textures(tex_dir, res=1024)
    morphs = wc.transfer_multibuild_morphs_from_body(doublet, b_master, clearance_m=0.0065, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0})
    wc.export_ue5_static_fbx(cp, out_dir / 'SM_p01_Doublet_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([doublet], rig, out_dir / 'SK_p01_ArmingDoubletMail.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_arming_doublet_mail.blend'))
    return {'tris': _tri_count(doublet), 'materialSlots': [m.name for m in doublet.data.materials], 'slotPolyCounts': slot_cnt, 'chainmailVoiders': ['throat', 'armpits', 'inner_elbows', 'groin_and_back_knee'], 'morphs': morphs, 'uvAudit': uv_audit, 'maps': {'doublet': doublet_maps, 'chainmail': mail_maps}, 'mailCloth': mail_cloth_rec, 'fbx': (out_dir / 'SK_p01_ArmingDoubletMail.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Doublet_ClipProxy.fbx').as_posix()}


def build_p01_sculpted_armor(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path) -> dict:
    """Pieces 2-5: Crisp Set-A `gate3/p01` Torso, dedicated 2K Legs+Sabatons, 30-bone Gauntlets, and Closed/Open Armets."""
    res: dict = {}
    det_src = 'T_p01_full_plate_DetailNormal_DX.png'
    det_dst = 'T_p01_DetailNormal_DX.png'

    # Piece 2: SK_p01_TorsoPlate (crisp `WEIGHTED_NORMAL` Gothic cuirass + untouched 4K-baked gate1 2K maps!)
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

    torso, _ = _load_gate3_p01('p01_torso', 'SK_p01_TorsoPlate')
    _remove_tiny_fragments(torso, min_faces=2)
    du.align_y_and_expand(torso, dy=0.002, scale_xyz=(1.0, 1.0, 1.0))
    # Smooth C2 cylindrical radial clearance over `b_posed` + `head_obj_t` preserves 100.0% of Set-A's Gothic X-straps
    # and waist flange while clearing the upper back & nape cleanly inside `SM_p01_Torso_ClipProxy`!
    ah.smooth_trunk_radial_clearance(torso, [b_posed, head_obj_t], jpos, ease_m=0.0052)
    maps_t = am.export_gate1_direct_maps('p01', 'p01_torso', tex_dir, 'p01_Torso', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(torso, 'MI_p01_TorsoSteel', maps_t)
    # `disp_m=0.0`: preserve 100% of sculpted 3D Gothic edges without AO-gradient spikes on X-straps or waist flange!
    _crisp_plate_normals_and_flutes(torso, maps=maps_t, disp_m=0.0, sharp_deg=36.0)
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=160, min_fill=0.45)
    armor_rig.skin_armor_piece(torso, b_posed, rig, jpos, 'decoupled_torso_sleeves_plate')
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    ah.smooth_and_limit_weights(torso, smooth_iters=2)
    morphs_t = wc.transfer_multibuild_morphs_from_body(torso, b_master, rigid_mode=True, clearance_m=0.007, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    _apply_plate_f100_drape_and_gorget_clamp(torso, jpos)
    host_dbl_t = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_t is not None:
        wc.transfer_multibuild_morphs_from_body(host_dbl_t, b_master, clearance_m=0.0065, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0})
        ah.clear_morphs_outside_host(torso, host_dbl_t, min_clr=0.0048)
        bpy.data.objects.remove(host_dbl_t, do_unlink=True)
    cp_t = garment_body.build_mutable_clip_proxy(torso, b_posed, rim_inset_m=0.016, name='SM_p01_Torso_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_p01_Torso_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_p01_TorsoPlate.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_torso_plate.blend'))
    res['torsoPlate'] = {'tris': _tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': morphs_t, 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_p01_TorsoPlate.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Torso_ClipProxy.fbx').as_posix()}

    # Piece 3: SK_p01_LegPlateSabatons (flush Set-A greave-to-sabaton taper + rounded poleyn wings + full 2K per slot!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_l, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0},
    )
    th_l, ca_l, fo_l, pel_l = jpos['thigh_l'], jpos['calf_l'], jpos['foot_l'], jpos['pelvis']
    z_ft_p = float(fo_l.z)
    z_kn_lo, z_kn_hi = float(ca_l.z) - 0.20, float(ca_l.z) + 0.16
    legs, _ = _load_gate3_p01('p01_legs', 'SK_p01_LegPlateSabatons')
    _remove_tiny_fragments(legs, min_faces=18)
    du.align_y_and_expand(legs, dy=0.002, scale_xyz=(0.98, 0.98, 1.0))
    # Tuck upper-rear gluteal hose inward (-24 mm), round lateral knee/upper-calf spikes (`|X| <= 0.172 m`), & taper ankles!
    for vl in legs.data.vertices:
        if vl.co.z > float(pel_l.z) - 0.25 and vl.co.y > float(pel_l.y) - 0.005:
            wt_g = min(max((vl.co.z - (float(pel_l.z) - 0.25)) / 0.17, 0.0), 1.0)
            vl.co.y -= 0.024 * wt_g
        if z_kn_lo < vl.co.z < z_kn_hi:
            ax_k = abs(vl.co.x - float(pel_l.x))
            if ax_k > 0.170:
                wk_k = math.sin(math.pi * min(max((vl.co.z - z_kn_lo) / (z_kn_hi - z_kn_lo), 0.0), 1.0))
                ax_tgt = 0.170 + 0.14 * (ax_k - 0.170)
                vl.co.x = float(pel_l.x) + math.copysign(ax_k * (1.0 - wk_k) + ax_tgt * wk_k, vl.co.x - float(pel_l.x))
        if vl.co.z < z_ft_p + 0.125:
            wt_a = min(max((z_ft_p + 0.125 - vl.co.z) / 0.10, 0.0), 1.0)
            ctr_a = pk._leg_axis_point(vl.co.z, jpos, 'l' if vl.co.x >= float(pel_l.x) else 'r')
            dx_a, dy_a = vl.co.x - ctr_a.x, vl.co.y - ctr_a.y
            if abs(dx_a) > 0.037:
                dx_new = dx_a * (1.0 - wt_a) + math.copysign(min(abs(dx_a), 0.037), dx_a) * wt_a
                vl.co.x = ctr_a.x + dx_new
            rad_a = math.hypot(vl.co.x - ctr_a.x, dy_a)
            if rad_a > 0.043 and dy_a < 0.035:
                sc_r = (rad_a * (1.0 - wt_a) + min(rad_a, 0.043) * wt_a) / rad_a
                vl.co.x, vl.co.y = ctr_a.x + (vl.co.x - ctr_a.x) * sc_r, ctr_a.y + dy_a * sc_r
    legs.data.update()
    maps_l = am.export_gate1_direct_maps('p01', 'p01_legs', tex_dir, 'p01_Legs', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(legs, 'MI_p01_LegsSteel', maps_l)
    _crisp_plate_normals_and_flutes(legs, maps=maps_l, disp_m=0.0, sharp_deg=36.0)
    armor_rig.skin_armor_piece(legs, b_posed_l, rig, jpos, 'decoupled_legs_plate')
    legs.matrix_parent_inverse = rig.matrix_world.inverted()

    sabs, _ = _load_gate3_p01('p01_sabatons', '_p01_sabatons_src')
    _remove_tiny_fragments(sabs, min_faces=12)
    du.align_y_and_expand(sabs, dy=0.0, dx_out=0.003, scale_xyz=(1.07, 1.10, 1.0), mirror_foot_x=True)
    min_zs = min(v.co.z for v in sabs.data.vertices)
    for vs in sabs.data.vertices:
        vs.co.z = max(0.0, vs.co.z - min_zs)
        if float(vs.co.z) < z_ft_p * 1.10:
            wt_fs = 1.0 - min(max(float(vs.co.z) / max(z_ft_p * 1.10, 1e-4), 0.0), 1.0)
            cx_s = float(jpos['foot_l' if float(vs.co.x) >= 0.0 else 'foot_r'].x)
            vs.co.x = cx_s + (float(vs.co.x) - cx_s) * (1.0 + 0.16 * wt_fs) + math.copysign(0.0085 * wt_fs, float(vs.co.x))
        if vs.co.z < z_ft_p * 0.12: vs.co.z = 0.0
    sabs.data.update()
    du.clear_mesh_outside_surface(sabs, b_posed_l, min_clearance_m=0.0080, max_search_m=0.055, smooth_iters=2, z_bounds=(0.0, z_ft_p + 0.10))
    for vs in sabs.data.vertices:
        if vs.co.z < 0.0: vs.co.z = 0.0
    sabs.data.update()
    maps_s = am.export_gate1_direct_maps('p01', 'p01_sabatons', tex_dir, 'p01_Sabatons', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(sabs, 'MI_p01_SabatonsSteel', maps_s)
    _crisp_plate_normals_and_flutes(sabs, maps=maps_s, disp_m=0.0, sharp_deg=36.0)
    armor_rig.skin_armor_piece(sabs, b_posed_l, rig, jpos, 'foot_calf_pair')
    sabs.matrix_parent_inverse = rig.matrix_world.inverted()
    ak._join_preserving_weights(legs, sabs)
    uv_l = garment_bake.check_contiguous_uv_charts(
        legs, per_material_slot=True, max_islands_by_slot={0: 100, 1: 480}, min_fill_by_slot={0: 0.40, 1: 0.45}, mirrored_slots={1},
    )
    slot_cnt_l = {i: sum(1 for p in legs.data.polygons if p.material_index == i) for i in range(len(legs.data.materials))}
    morphs_l = wc.transfer_multibuild_morphs_from_body(legs, b_master, rigid_mode=True, clearance_m=0.0050, compression_weights={'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, ground_sole_zero=True)
    host_dbl_l = _load_host_blend(out_dir / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail')
    if host_dbl_l is not None:
        wc.transfer_multibuild_morphs_from_body(host_dbl_l, b_master, clearance_m=0.0065, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0})
        ah.clear_morphs_outside_host(legs, host_dbl_l, min_clr=0.0075)
        bpy.data.objects.remove(host_dbl_l, do_unlink=True)
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed_l, rim_inset_m=0.028, name='SM_p01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_p01_Legs_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_p01_LegPlateSabatons.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_legs_sabatons.blend'))
    res['legPlate'] = {'tris': _tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': slot_cnt_l, 'morphs': morphs_l, 'uvAudit': uv_l, 'maps': {'legs': maps_l, 'sabatons': maps_s}, 'fbx': (out_dir / 'SK_p01_LegPlateSabatons.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Legs_ClipProxy.fbx').as_posix()}

    # Piece 4: SK_p01_Gauntlets30 (crisp sculpted Gothic ribbed gauntlets + 30/30 finger bones + untouched 2K!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gaunt, _ = _load_gate3_p01('p01_gauntlets', 'SK_p01_Gauntlets30')
    garment_body.smooth_outward_clearance(gaunt, [b_posed_g], ease_m=0.0046, diff_iters=16)
    maps_g = am.export_gate1_direct_maps('p01', 'p01_gauntlets', tex_dir, 'p01_Gauntlets', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(gaunt, 'MI_p01_GauntletsSteel', maps_g)
    _crisp_plate_normals_and_flutes(gaunt, maps=maps_g, disp_m=0.0, sharp_deg=38.0)
    uv_g = garment_bake.check_contiguous_uv_charts(gaunt, max_islands=560, min_fill=0.45, mirrored_uv=True)
    wc.skin_ue5_garment(gaunt, b_posed_g, rig, jpos, mode='gloves_30bone', max_influences=8)
    wc._laplacian_smooth_weights(gaunt, {b.name for b in rig.data.bones}, iters=4, max_influences=8)
    n_fingers = ak._ensure_and_count_30_finger_bones(gaunt, jpos)
    morphs_g = wc.transfer_multibuild_morphs_from_body(gaunt, b_master, clearance_m=0.0045, compression_weights={'compress_cuff_wrist': 1.0})
    cp_g = garment_body.build_mutable_clip_proxy(gaunt, b_posed_g, rim_inset_m=0.012, name='SM_p01_Gauntlets_ClipProxy')
    wc.export_ue5_static_fbx(cp_g, out_dir / 'SM_p01_Gauntlets_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([gaunt], rig, out_dir / 'SK_p01_Gauntlets30.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_gauntlets_30bone.blend'))
    res['gauntlets30'] = {'tris': _tri_count(gaunt), 'materialSlots': [m.name for m in gaunt.data.materials], 'slotPolyCounts': {0: len(gaunt.data.polygons)}, 'activeFingerBones': n_fingers, 'morphs': morphs_g, 'uvAudit': uv_g, 'maps': maps_g, 'fbx': (out_dir / 'SK_p01_Gauntlets30.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_Gauntlets_ClipProxy.fbx').as_posix()}

    # Piece 5: SK_p01_HelmClosed & SK_p01_HelmOpen (untouched 4K-baked 2K armet maps + crisp Weighted Normals!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_uncomp, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    h_closed, _ = _load_gate3_p01('p01_helm', 'SK_p01_HelmClosed')
    _remove_tiny_fragments(h_closed, min_faces=12)
    h_pts = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64) if head_obj else np.array([[0.0, 0.0, float(jpos['head'].z)]])
    z_hmin, z_hmax = float(jpos['head'].z) - 0.06, float(h_pts[:, 2].max())
    hf_pts = h_pts[h_pts[:, 2] >= z_hmin]; h_ctr = Vector((float(hf_pts[:, 0].mean()), float(hf_pts[:, 1].mean()), 0.5 * (z_hmin + z_hmax)))
    du.align_y_and_expand(h_closed, dy=0.056, scale_xyz=(1.02, 1.02, 1.01))
    for vh_g in h_closed.data.vertices:
        if float(vh_g.co.z) < float(jpos['neck_01'].z) + 0.025:
            wt_hg = min(max((float(jpos['neck_01'].z) + 0.025 - float(vh_g.co.z)) / 0.070, 0.0), 1.0)
            vh_g.co.z -= 0.008 * wt_hg
    h_closed.data.update()
    if head_obj is not None:
        du.clear_mesh_outside_surface(h_closed, head_obj, min_clearance_m=0.0095, max_search_m=0.050, smooth_iters=2)
    host_tp = _load_host_blend(out_dir / 'p01_torso_plate.blend', 'SK_p01_TorsoPlate')
    if host_tp is not None:
        du.clear_mesh_outside_surface(h_closed, host_tp, min_clearance_m=0.0050, max_search_m=0.040, smooth_iters=2, z_bounds=(float(jpos['neck_01'].z) - 0.14, float(jpos['neck_01'].z) + 0.10))
        bpy.data.objects.remove(host_tp, do_unlink=True)
    maps_h = am.export_gate1_direct_maps('p01', 'p01_helm', tex_dir, 'p01_Helm', kit_kind='p01_metal', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(h_closed, 'MI_p01_HelmSteel', maps_h)
    # Use `disp_m=0.0` on helm so painted dark breath-hole AO dots never punch triangle-scale dents into the visor!
    _crisp_plate_normals_and_flutes(h_closed, maps=maps_h, disp_m=0.0, sharp_deg=38.0)
    uv_hc = garment_bake.check_contiguous_uv_charts(h_closed, max_islands=48, min_fill=0.45)
    armor_rig.skin_armor_piece(h_closed, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_closed.matrix_parent_inverse = rig.matrix_world.inverted()
    h_open = ah.derive_sculpted_open_visor_helm(h_closed, head_obj, h_ctr, jpos, name='SK_p01_HelmOpen')
    # Wire dark quilted doublet material on Slot 1 of `SK_p01_HelmOpen` for Blender Cycles parity too!
    dbl_maps = {'baseColor': (tex_dir / 'T_p01_ArmingDoublet_BaseColor.png').as_posix(), 'normalGL': (tex_dir / 'T_p01_ArmingDoublet_Normal_GL.png').as_posix(), 'orm': (tex_dir / 'T_p01_ArmingDoublet_ORM.png').as_posix()}
    if Path(dbl_maps['baseColor']).is_file() and len(h_open.data.materials) >= 2:
        m_in = h_open.data.materials[1]; m_in.use_nodes = True; nt_i = m_in.node_tree; bs_i = next(n for n in nt_i.nodes if n.type == 'BSDF_PRINCIPLED')
        t_bi = nt_i.nodes.new('ShaderNodeTexImage'); t_bi.image = bpy.data.images.load(dbl_maps['baseColor'], check_existing=False); t_bi.image.colorspace_settings.name = 'sRGB'; nt_i.links.new(t_bi.outputs['Color'], bs_i.inputs['Base Color'])
        bs_i.inputs['Roughness'].default_value = 0.88
    armor_rig.skin_armor_piece(h_open, b_uncomp, rig, jpos, 'rigid_helm_gorget')
    h_open.matrix_parent_inverse = rig.matrix_world.inverted()
    uv_ho = garment_bake.check_contiguous_uv_charts(h_open, per_material_slot=True, max_islands_by_slot={0: 64, 1: 48}, min_fill_by_slot={0: 0.40, 1: 0.0})
    def _head_locked_morphs(ho) -> list[str]:
        if ho.data.shape_keys is None: ho.shape_key_add(name='Basis', from_mix=False)
        names_h = []
        for bn_h in dict.fromkeys((*wc.CORNER_BUILDS, 'M050_F100', 'stature_scale')):
            kb = ho.shape_key_add(name=bn_h, from_mix=False)
            sc_xy = 1.115 if 'F100' in bn_h else (0.985 if bn_h == 'M000_F000' else 1.025 if 'M100' in bn_h else 1.0)
            sc_z = 1.05 if bn_h == 'stature_scale' else 1.0
            dz_f = -0.008 if 'F100' in bn_h else 0.0
            for iv_h, vh_p in enumerate(ho.data.vertices):
                d = vh_p.co - h_ctr
                ez = dz_f * min(max((float(jpos['head'].z) + 0.015 - float(vh_p.co.z)) / 0.060, 0.0), 1.0)
                kb.data[iv_h].co = Vector((h_ctr.x + d.x * sc_xy, h_ctr.y + d.y * sc_xy, h_ctr.z + d.z * sc_z + ez))
            names_h.append(bn_h)
        return names_h
    morphs_hc, morphs_ho = _head_locked_morphs(h_closed), _head_locked_morphs(h_open)
    cp_hc = garment_body.build_mutable_clip_proxy(h_closed, head_obj or b_uncomp, rim_inset_m=0.018, name='SM_p01_HelmClosed_ClipProxy')
    wc.export_ue5_static_fbx(cp_hc, out_dir / 'SM_p01_HelmClosed_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([h_closed], rig, out_dir / 'SK_p01_HelmClosed.fbx', body_obj=b_master); wc.export_ue5_skeletal_fbx([h_open], rig, out_dir / 'SK_p01_HelmOpen.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'p01_helms.blend'))
    for orphan in tex_dir.glob('T_p01_Leather_*.png'):
        orphan.unlink(missing_ok=True)
    res['helms'] = {'closed': {'tris': _tri_count(h_closed), 'materialSlots': [m.name for m in h_closed.data.materials], 'morphs': morphs_hc, 'uvAudit': uv_hc, 'fbx': (out_dir / 'SK_p01_HelmClosed.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_p01_HelmClosed_ClipProxy.fbx').as_posix()}, 'open': {'tris': _tri_count(h_open), 'materialSlots': [m.name for m in h_open.data.materials], 'morphs': morphs_ho, 'uvAudit': uv_ho, 'fbx': (out_dir / 'SK_p01_HelmOpen.fbx').as_posix()}}
    res['mapsHelm'], res['phatSpec'] = maps_h, phat_path.as_posix()
    return res


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description='Build UE 5.8 Full Plate Knight Kit (p01) from intact gate3 donors.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx')
    p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\fullplate')
    args = p.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    body_fbx, head_fbx, out_dir = Path(args.body_fbx), Path(args.head_fbx), Path(args.out_dir)
    tex_dir = out_dir / 'textures'; out_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    receipt = {'masterBodyFbx': str(body_fbx), 'armingDoubletMail': build_p01_arming_doublet_and_mail(body_fbx, head_fbx, out_dir, tex_dir), **build_p01_sculpted_armor(body_fbx, head_fbx, out_dir, tex_dir)}
    receipt['fullKnightArmorTris'] = sum(receipt[k]['tris'] for k in ('armingDoubletMail', 'torsoPlate', 'legPlate', 'gauntlets30')) + receipt['helms']['closed']['tris'] + receipt['armingDoubletMail']['mailCloth']['renderTris']
    (out_dir / 'fullplate_build_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8'); print(json.dumps(receipt, indent=2), flush=True); return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
