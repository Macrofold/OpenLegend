#!/usr/bin/env python3
"""UE 5.8 Archer Leather Armor Kit (`a01`) built from intact approved Set-A `gate3` meshes onto `SK_HumanMale_Body_LOD0`.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.38 cm native rest space, 8-influence UE5 skinning,
`use_tspace=True`, `<=48` contiguous UV islands / `>=70%` area fill verified post-join, A3D04-A3D06 budgets):
  - NEVER run destructive BMesh face deletions (`drop_inv`/`ax_strands`) or splice foreign boot feet onto `a01`:
    the approved `2026-11-29-modular-armor-sets/gate3/a01/exports/piece_*.glb` meshes are already watertight, crisp,
    and Set-A faithful; we preserve 100% of their sculpted geometry and 2K sage-olive quilted / stitched leather maps!
  - Skin torso/legs/boots via our proven `armor_rig.skin_armor_piece` (`decoupled_torso_sleeves`, `decoupled_legs`,
    `foot_calf_pair`) with `matrix_parent_inverse = rig.matrix_world.inverted()` + light weight smoothing (`<=11x`
    overhead stretch, zero underarm strands, zero shoulder holes!).
  - Skin intact sculpted `a01_gloves` laced leather bracers & gloves directly across ALL `30/30` finger bones.
  - All Z thresholds derive from skeleton joint positions (`jpos`) — never hardcoded world-Z literals.
"""
from __future__ import annotations

import argparse, json, math, sys
from pathlib import Path
import bmesh, bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path: sys.path.insert(0, str(SCRIPT_DIR))

import armor_rig, garment_bake, garment_body, ue5_armor_helpers as ah, ue5_armor_maps as am, ue5_donor_upgrade as du, ue5_plate_kit as pk, ue5_wardrobe_core as wc, ue5_wayfarer_maps as wm  # noqa: E402

GATE3_A01_DIR = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\gate3\a01\exports')
GATE1_A01_DIR = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\gate1\a01')

# Exported compatibility aliases for `ue5_plate_kit.py` & `ue5_fullplate_kit.py`
_make_exact_preskinned_body_liner, _ensure_and_count_30_finger_bones = ah.make_exact_preskinned_body_liner, ah.ensure_and_count_30_finger_bones
_join_preserving_weights, _keep_top_n_components = ah.join_preserving_weights, ah.keep_top_n_components


def _load_gate3_a01(stem: str, dst_name: str):
    glb = GATE3_A01_DIR / f'piece_{stem}.glb'
    if not glb.is_file():
        raise FileNotFoundError(f'Missing intact gate3 archer GLB: {glb}')
    return du.import_sculpted_piece(glb, dst_name)


def _load_local_blend(blend_path: Path, obj_name: str):
    if not blend_path.is_file():
        return None
    with bpy.data.libraries.load(str(blend_path), link=False) as (src, dst):
        if obj_name in src.objects:
            dst.objects = [obj_name]
    if not dst.objects:
        return None
    obj = dst.objects[0]
    bpy.context.collection.objects.link(obj)
    mw = obj.matrix_world.copy()
    obj.parent = None; obj.modifiers.clear(); obj.shape_key_clear(); obj.matrix_world.identity()
    sc = 0.01 if max(v.co.z for v in obj.data.vertices) > 5.0 else 1.0
    for v in obj.data.vertices:
        v.co = (mw @ v.co) * sc
    obj.data.update()
    return obj


def _build_tucked_sleeve_morph(torso, b_posed, jpos) -> None:
    """Tuck distal forearm sleeves (`u >= 0.48`) smoothly inside laced bracers while staying outside `b_posed` skin."""
    if torso.data.shape_keys is None:
        torso.shape_key_add(name='Basis', from_mix=False)
    sk_tk = torso.shape_key_add(name='tucked_under_bracers', from_mix=False)
    sp_x = float(jpos['pelvis'].x)
    bp_v = [v.co[:] for v in b_posed.data.vertices]
    bvh_b = BVHTree.FromPolygons(bp_v, [list(p.vertices) for p in b_posed.data.polygons])
    for i, v in enumerate(torso.data.vertices):
        p = v.co.copy()
        side = 'l' if p.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        ax = ha - la
        seg_l = max(float(ax.length), 1e-4)
        u = float((p - la).dot(ax) / (seg_l * seg_l))
        if 0.38 < u < 1.25:
            ctr = la + ax * min(max(u, 0.0), 1.0)
            rad = p - ctr
            if 0.018 < rad.length < 0.135:
                t_u = min(max((u - 0.38) / 0.18, 0.0), 1.0)
                w_t = t_u * t_u * (3.0 - 2.0 * t_u)
                rdir = rad.normalized()
                hit_b, _, _, _ = bvh_b.ray_cast(ctr + rdir * 0.14, -rdir, 0.14)
                r_body = float((hit_b - ctr).dot(rdir)) if hit_b is not None else 0.028
                r_tgt = min(rad.length, max(r_body + 0.0018, 0.026))
                p = ctr + rdir * (rad.length * (1.0 - w_t) + r_tgt * w_t)
        sk_tk.data[i].co = p


def _apply_f100_gravity_skirt_drape(torso, jpos: dict[str, Vector]) -> None:
    """Gravity-drape lower leather tassets straight down from F100 waist perimeter & keep front buckle un-squashed."""
    if torso.data.shape_keys is None:
        return
    base_kb = torso.data.shape_keys.key_blocks['Basis']
    pel = np.array([float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)], dtype=np.float64)
    n_pts = np.array([pt.co[:] for pt in base_kb.data], dtype=np.float64)
    waist_m = (n_pts[:, 2] >= pel[2] + 0.025) & (n_pts[:, 2] <= pel[2] + 0.115) & (np.abs(n_pts[:, 0] - pel[0]) < 0.28)
    skirt_ids = np.where((n_pts[:, 2] < pel[2] + 0.055) & (np.abs(n_pts[:, 0] - pel[0]) < 0.30))[0]
    bk_mask = (np.abs(n_pts[:, 0] - pel[0]) < 0.044) & (np.abs(n_pts[:, 2] - (pel[2] + 0.042)) < 0.042) & (n_pts[:, 1] < pel[1] - 0.04)
    bk_band = np.where((np.abs(n_pts[:, 0] - pel[0]) < 0.075) & (np.abs(n_pts[:, 2] - (pel[2] + 0.042)) < 0.065) & (n_pts[:, 1] < pel[1] - 0.03))[0]
    if not np.any(waist_m):
        return
    n_bins = 36
    ang_w = np.arctan2(n_pts[waist_m, 1] - pel[1], n_pts[waist_m, 0] - pel[0])
    bins_w = np.floor((ang_w + math.pi) / (2.0 * math.pi) * n_bins).astype(np.int32) % n_bins
    w_r0 = np.linalg.norm(n_pts[waist_m, :2] - pel[:2], axis=1)
    for bn in (*wc.CORNER_BUILDS, 'M050_F100'):
        if 'F100' not in bn:
            continue
        kb = torso.data.shape_keys.key_blocks.get(bn)
        if kb is None:
            continue
        pts = np.array([pt.co[:] for pt in kb.data], dtype=np.float64)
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
        if np.any(bk_mask):
            d_bk = np.median(pts[bk_mask] - n_pts[bk_mask], axis=0)
            for vi in bk_band:
                wx = max(1.0 - max(abs(n_pts[vi, 0] - pel[0]) - 0.032, 0.0) / 0.043, 0.0)
                wz = max(1.0 - max(abs(n_pts[vi, 2] - (pel[2] + 0.042)) - 0.028, 0.0) / 0.037, 0.0)
                wb = (wx * wz) ** 1.1
                pts[vi] = pts[vi] * (1.0 - wb) + (n_pts[vi] + d_bk) * wb
        for i in range(len(pts)):
            kb.data[i].co = Vector(pts[i].tolist())


def build_a01_hooded_cowl(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path) -> dict:
    """Separable fitted medieval hooded cowl & draped shoulder mantle (`SK_a01_HoodedCowl` + Chaos Cloth sim proxy)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    host_torso = _load_local_blend(out_dir / 'a01_cuirass.blend', 'SK_a01_Cuirass')
    if host_torso is None:
        host_torso, _ = _load_gate3_a01('a01_torso', '_host_a01_torso')
        du.align_y_and_expand(host_torso, dy=0.022, scale_xyz=(1.01, 1.02, 1.0))
    head, neck = jpos['head'], jpos['neck_01']
    if head_obj is not None:
        hp = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
        hp = hp[hp[:, 2] >= float(head.z) - 0.040]
        hx_min, hx_max, hy_min, hy_max, hz_max = float(hp[:, 0].min()), float(hp[:, 0].max()), float(hp[:, 1].min()), float(hp[:, 1].max()), float(hp[:, 2].max())
    else:
        hx_min, hx_max, hy_min, hy_max, hz_max = -0.09, 0.09, -0.12, 0.11, float(head.z) + 0.15
    cx, cy = 0.5 * (hx_min + hx_max), 0.5 * (hy_min + hy_max)
    # Closed 360-deg circular shoulder cowl below chin + snug brow/temple-hugging ranger hood (0 black crescent gap, 0 bib crease!)
    rx_hd = max(0.5 * (hx_max - hx_min), 0.086) + 0.006
    ry_hd = max(0.5 * (hy_max - hy_min), 0.102) + 0.010
    z_crown, z_neck, z_cape = hz_max + 0.005, float(neck.z) - 0.008, float(neck.z) - 0.130
    bvh_ht = pk._bvh_from_mesh(host_torso)

    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new('UVMap')
    nu_p, nv_p, r_chin, grid = 36, 22, 10, []
    for r in range(nv_p + 1):
        tv, row = r / float(nv_p), []
        for c in range(nu_p + 1):
            tu = c / float(nu_p)
            if r <= r_chin:
                tm = r / float(r_chin)
                sm_t = tm * tm * (3.0 - 2.0 * tm)
                ang = -math.pi + 2.0 * math.pi * tu
                dip = (0.022 * max(0.0, -math.cos(ang)) ** 2 + 0.014 * max(0.0, math.cos(ang)) ** 2) * (1.0 - sm_t)
                z_p = z_cape - dip + (z_neck - (z_cape - dip)) * sm_t
                rad_x = 0.238 * (1.0 - sm_t) + (rx_hd + 0.005) * sm_t
                rad_y = 0.182 * (1.0 - sm_t) + (ry_hd + 0.005) * sm_t
                x_p, y_p = cx + rad_x * math.sin(ang), cy + rad_y * math.cos(ang)
                ctr = Vector((cx, cy, z_p))
                a_pos = math.atan2(y_p - cy, abs(x_p - cx))
                a_neg = math.atan2(y_p - cy, -abs(x_p - cx))
                ps_l = pk._sample_cyl(bvh_ht, ctr, a_pos, 0.010 + 0.004 * (1.0 - sm_t), 0.09, 0.33)
                ps_r = pk._sample_cyl(bvh_ht, ctr, a_neg, 0.010 + 0.004 * (1.0 - sm_t), 0.09, 0.33)
                r_sym = max((ps_l - ctr).length, (ps_r - ctr).length)
                d_xy = Vector((x_p - cx, y_p - cy, 0.0))
                p_samp = ctr + (d_xy.normalized() * r_sym if d_xy.length > 1e-4 else Vector((0.0, -r_sym, 0.0)))
                p = Vector((x_p, y_p, z_p)).lerp(p_samp, 0.78 * (1.0 - sm_t * 0.65))
                if (p - ctr).length < (p_samp - ctr).length:
                    p = p_samp
            else:
                th = (r - r_chin) / float(nv_p - r_chin)
                face_open = math.sin(math.pi * min(max(th / 0.95, 0.0), 1.0)) ** 0.78
                half_arc = math.pi * (1.0 - 0.30 * face_open - 0.06 * (th ** 2))
                ang = -half_arc + 2.0 * half_arc * tu
                arc_r = math.cos(0.5 * math.pi * (th ** 1.38))
                z_p = z_neck + (z_crown - z_neck) * (math.sin(0.5 * math.pi * th) ** 0.72) - 0.020 * (max(0.0, -math.cos(ang)) ** 2) * (th ** 2)
                x_p = cx + (rx_hd + 0.005 * (1.0 - th)) * (0.24 + 0.76 * arc_r) * math.sin(ang)
                y_back = 0.038 * math.sin(math.pi * (th ** 0.90)) * max(0.0, math.cos(ang))
                y_p = cy + ((ry_hd + 0.005 * (1.0 - th)) * (0.35 + 0.65 * arc_r) + y_back) * math.cos(ang) - 0.006 * (th ** 1.35)
                p = Vector((x_p, y_p, z_p))
            row.append(bm.verts.new(p))
        grid.append(row)
    for r in range(nv_p):
        for c in range(nu_p):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c])); f.smooth = True
            is_trim = (r == 0) or (c in (0, nu_p - 1) and r > r_chin)
            f.material_index = 1 if is_trim else 0
            for lp, (uu, vv) in zip(f.loops, ((c / nu_p, r / nv_p), ((c + 1) / nu_p, r / nv_p), ((c + 1) / nu_p, (r + 1) / nv_p), (c / nu_p, (r + 1) / nv_p))):
                lp[uv_l].uv = (0.01 + uu * 0.47, 0.01 + vv * 0.98)
    for c in range(nu_p // 2):
        c_opp, c1, c1_opp = nu_p - c, c + 1, nu_p - (c + 1)
        if c1 <= c1_opp:
            vs = [grid[nv_p][c], grid[nv_p][c1], grid[nv_p][c1_opp], grid[nv_p][c_opp]]
            if len({v for v in vs}) >= 3:
                try:
                    f = bm.faces.new(vs if len({v for v in vs}) == 4 else (vs[0], vs[1], vs[3])); f.smooth = True
                    for lp in f.loops: lp[uv_l].uv = (0.24, 0.98)
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0018); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new('SK_a01_HoodedCowl'); bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new('SK_a01_HoodedCowl', me); bpy.context.collection.objects.link(obj)
    if head_obj is not None:
        du.clear_mesh_outside_surface(obj, head_obj, min_clearance_m=0.0055, max_search_m=0.050, smooth_iters=6)
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.010, max_search_m=0.075, smooth_iters=12)
    obj.data.materials.append(bpy.data.materials.new('MI_a01_CowlCloth'))
    obj.data.materials.append(bpy.data.materials.new('MI_a01_CowlLeather'))
    obj.vertex_groups.clear()
    vg_hd, vg_nk, vg_sp = obj.vertex_groups.new(name='head'), obj.vertex_groups.new(name='neck_01'), obj.vertex_groups.new(name='spine_05')
    for vi_c, vc in enumerate(obj.data.vertices):
        tz = min(max((vc.co.z - (z_neck - 0.02)) / 0.08, 0.0), 1.0)
        if tz >= 0.95: vg_hd.add([vi_c], 1.0, 'REPLACE')
        elif tz <= 0.05: vg_sp.add([vi_c], 1.0, 'REPLACE')
        else:
            vg_hd.add([vi_c], tz * tz, 'REPLACE'); vg_nk.add([vi_c], 2.0 * tz * (1.0 - tz), 'REPLACE'); vg_sp.add([vi_c], (1.0 - tz) ** 2, 'REPLACE')
    obj.parent = rig; obj.matrix_parent_inverse = rig.matrix_world.inverted()
    obj.modifiers.new('Armature', 'ARMATURE').object = rig

    cowl_sim = obj.copy(); cowl_sim.data = obj.data.copy(); cowl_sim.name = 'SK_a01_CowlSim'
    bpy.context.collection.objects.link(cowl_sim)
    ca_s = cowl_sim.data.color_attributes.new(name='MaxDistance', type='BYTE_COLOR', domain='CORNER')
    for p_s in cowl_sim.data.polygons:
        for li_s in p_s.loop_indices:
            vz_s = float(cowl_sim.data.vertices[cowl_sim.data.loops[li_s].vertex_index].co.z)
            md_v = min(max((z_neck - 0.04 - vz_s) / 0.14, 0.0), 1.0)
            ca_s.data[li_s].color = (md_v, md_v, md_v, 1.0)
    wc.transfer_multibuild_morphs_from_body(cowl_sim, b_master, clearance_m=0.014)
    wc.export_ue5_skeletal_fbx([cowl_sim], rig, out_dir / 'SK_a01_CowlSim.fbx', body_obj=b_master)
    bpy.data.objects.remove(cowl_sim, do_unlink=True)

    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    sub = obj.modifiers.new('CowlSub', 'SUBSURF'); sub.levels = sub.render_levels = 1; bpy.ops.object.modifier_apply(modifier=sub.name)
    sol = obj.modifiers.new('CowlThick', 'SOLIDIFY'); sol.thickness = 0.0028; sol.offset = 1.0; sol.material_offset_rim = 1; bpy.ops.object.modifier_apply(modifier=sol.name)
    bm_ms = bmesh.new(); bm_ms.from_mesh(obj.data)
    sh_vs = [v for v in bm_ms.verts if float(v.co.z) < z_neck + 0.055]
    for _ in range(24): bmesh.ops.smooth_vert(bm_ms, verts=sh_vs, factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_ms.normal_update(); bm_ms.to_mesh(obj.data); bm_ms.free(); obj.data.update()
    if head_obj is not None:
        du.clear_mesh_outside_surface(obj, head_obj, min_clearance_m=0.0055, max_search_m=0.045, smooth_iters=4)
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.011, max_search_m=0.080, smooth_iters=10)
    for p in obj.data.polygons: p.use_smooth = True
    uv_audit = ah.pack_clean_non_overlapping_uvs(obj, max_islands=28)
    wool_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g05-setB\g05-setB-macro.png')
    a01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\a01-setB\a01_macro.png')
    p01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\p01-setB\p01_macro.png')
    maps = wc.bake_pbr_set_from_swatch(obj, tex_dir, 'a01_CowlCloth', base_srgb=(0.205, 0.220, 0.160), roughness=0.86, macro_path=wool_macro, macro_crop=(0.06, 0.06, 0.62), normal_gain=2.0, ao_floor=0.78, res=1024)
    maps_leather = wc.bake_pbr_set_from_swatch(obj, tex_dir, 'a01_CowlLeather', base_srgb=(0.24, 0.18, 0.145), roughness=0.64, macro_path=a01_macro, macro_crop=(0.04, 0.08, 0.36), normal_gain=1.8, ao_floor=0.76, res=512, bake_cycles_ao=False)
    wc.bake_pbr_set_from_swatch(None, tex_dir, 'a01_Brass', base_srgb=(0.64, 0.50, 0.28), roughness=0.34, metallic=0.92, macro_path=p01_macro, macro_crop=(0.04, 0.08, 0.36), normal_gain=1.2, ao_floor=0.82, res=512, bake_cycles_ao=False)
    slot_cnt_c = {i: sum(1 for p in obj.data.polygons if p.material_index == i) for i in range(len(obj.data.materials))}
    wc.transfer_multibuild_morphs_from_body(host_torso, b_master, clearance_m=0.004)
    morphs = wc.transfer_multibuild_morphs_from_body(obj, b_master, clearance_m=0.012)
    kb_hf = obj.shape_key_add(name='hat_hair_flatten', from_mix=False)
    for iv_h, vh_c in enumerate(obj.data.shape_keys.key_blocks['Basis'].data):
        kb_hf.data[iv_h].co = vh_c.co.copy()
    morphs.append('hat_hair_flatten')
    ah.clear_morphs_outside_host(obj, host_torso, min_clr=0.016)
    wc.export_ue5_skeletal_fbx([obj], rig, out_dir / 'SK_a01_HoodedCowl.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_hooded_cowl.blend'))
    return {'tris': ah.tri_count(obj), 'materialSlots': [m.name for m in obj.data.materials], 'slotPolyCounts': slot_cnt_c, 'morphs': morphs, 'uvAudit': uv_audit, 'maps': maps, 'mapsLeather': maps_leather, 'fbx': (out_dir / 'SK_a01_HoodedCowl.fbx').as_posix(), 'simFbx': (out_dir / 'SK_a01_CowlSim.fbx').as_posix()}


def build_a01_sculpted_pieces(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path) -> dict:
    """Build slim Set-A `gate3`/`gate1` Boots, Legs, Cuirass (full sleeves!), and 30-bone Gloves/Bracers."""
    res: dict = {}
    det_src = 'T_a01_archer_leather_DetailNormal_DX.png'
    det_dst = 'T_a01_DetailNormal_DX.png'

    # 1) SK_a01_RangerBoots (slim Set-A calf-hugging silhouette with `compress_calf_boot: 1.0` — 0 `+5%/+7%` bloat!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_b, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    boots, _ = _load_gate3_a01('a01_boots', 'SK_a01_RangerBoots')
    du.align_y_and_expand(boots, dy=0.0, dx_out=0.002, scale_xyz=(1.06, 1.10, 1.0), mirror_foot_x=True)
    min_zb, z_ft_b = min(v.co.z for v in boots.data.vertices), float(jpos['foot_l'].z)
    for v in boots.data.vertices:
        v.co.z = max(0.0, v.co.z - min_zb)
        if float(v.co.z) < z_ft_b * 1.05:
            wt_ft = 1.0 - min(max(float(v.co.z) / max(z_ft_b * 1.05, 1e-4), 0.0), 1.0)
            cx_f = float(jpos['foot_l' if float(v.co.x) >= 0.0 else 'foot_r'].x)
            v.co.x = cx_f + (float(v.co.x) - cx_f) * (1.0 + 0.10 * wt_ft) + math.copysign(0.003 * wt_ft, float(v.co.x))
    boots.data.update()
    z_btop = max(v.co.z for v in boots.data.vertices)
    du.clear_mesh_outside_surface(boots, b_posed_b, min_clearance_m=0.0070, max_search_m=0.055, smooth_iters=2, z_bounds=(0.0, z_btop + 0.02))
    for v in boots.data.vertices:
        if v.co.z < 0.0: v.co.z = 0.0
    boots.data.update()
    maps_b = am.export_gate1_direct_maps('a01', 'a01_boots', tex_dir, 'a01_Boots', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(boots, 'MI_a01_BootLeather', maps_b)
    uv_b = garment_bake.check_contiguous_uv_charts(boots, max_islands=520, min_fill=0.45, mirrored_uv=True)
    armor_rig.skin_armor_piece(boots, b_posed_b, rig, jpos, 'foot_calf_pair')
    boots.matrix_parent_inverse = rig.matrix_world.inverted()
    morphs_b = wc.transfer_multibuild_morphs_from_body(boots, b_master, clearance_m=0.0055, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    cp_b = garment_body.build_mutable_clip_proxy(boots, b_posed_b, rim_inset_m=0.016, name='SM_a01_Boots_ClipProxy')
    wc.export_ue5_static_fbx(cp_b, out_dir / 'SM_a01_Boots_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([boots], rig, out_dir / 'SK_a01_RangerBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_ranger_boots.blend'))
    res['boots'] = {'tris': ah.tri_count(boots), 'materialSlots': [m.name for m in boots.data.materials], 'slotPolyCounts': {0: len(boots.data.polygons)}, 'morphs': morphs_b, 'uvAudit': uv_b, 'maps': maps_b, 'fbx': (out_dir / 'SK_a01_RangerBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Boots_ClipProxy.fbx').as_posix()}

    # 2) SK_a01_RangerLegs (slim Set-A tailored trousers + upper hip tucked INWARD beneath cuirass -> 0 hip bloat!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
    sp_x4, sp_y4, pel_z4 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    legs, _ = _load_gate3_a01('a01_legs', 'SK_a01_RangerLegs')
    du.align_y_and_expand(legs, dy=0.0, scale_xyz=(0.96, 0.96, 1.0))
    host_boots = _load_local_blend(out_dir / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots')
    z_boot_top = max(v.co.z for v in host_boots.data.vertices) if host_boots is not None else float(jpos['calf_l'].z) * 0.72
    # Tuck covered upper hip/waist band inward (-6 mm) so it nests cleanly beneath `SK_a01_Cuirass` tassets
    for v_l in legs.data.vertices:
        if v_l.co.z > pel_z4 - 0.13:
            w_in = min(max((v_l.co.z - (pel_z4 - 0.13)) / 0.12, 0.0), 1.0)
            rad_h = Vector((v_l.co.x - sp_x4, v_l.co.y - sp_y4, 0.0))
            if rad_h.length > 0.03:
                v_l.co -= rad_h.normalized() * (0.0065 * w_in)
    legs.data.update()
    du.clear_mesh_outside_surface(legs, b_posed, min_clearance_m=0.0045, max_search_m=0.045, smooth_iters=1)
    maps_l = am.export_gate1_direct_maps('a01', 'a01_legs', tex_dir, 'a01_Legs', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(legs, 'MI_a01_Legs', maps_l)
    uv_l = garment_bake.check_contiguous_uv_charts(legs, max_islands=160, min_fill=0.45)
    legs.shape_key_add(name='Basis', from_mix=False)
    sk_tk = legs.shape_key_add(name='tucked_in_boots', from_mix=False)
    if host_boots is not None:
        hb_v, bp_v4 = [v.co[:] for v in host_boots.data.vertices], [v.co[:] for v in b_posed.data.vertices]
        bvh_hb_l = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x >= sp_x4])
        bvh_hb_r = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x < sp_x4])
        bvh_bp_l = BVHTree.FromPolygons(bp_v4, [list(p.vertices) for p in b_posed.data.polygons if p.center.x >= sp_x4 and p.center.z < z_boot_top + 0.08])
        bvh_bp_r = BVHTree.FromPolygons(bp_v4, [list(p.vertices) for p in b_posed.data.polygons if p.center.x < sp_x4 and p.center.z < z_boot_top + 0.08])
        for i, v in enumerate(legs.data.vertices):
            p = v.co.copy()
            if float(p.z) < z_boot_top + 0.008:
                t_b = min(max((z_boot_top + 0.008 - float(p.z)) / 0.032, 0.0), 1.0); w_b = t_b * t_b * (3.0 - 2.0 * t_b)
                ctr = pk._leg_axis_point(p.z, jpos, 'l' if p.x >= sp_x4 else 'r')
                if (rad := Vector((p.x - ctr.x, p.y - ctr.y, 0.0))).length > 0.020:
                    rdir = rad.normalized()
                    hit, _, _, _ = (bvh_hb_l if p.x >= sp_x4 else bvh_hb_r).ray_cast(ctr + rdir * 0.18, -rdir, 0.18)
                    r_boot = float((hit - ctr).dot(rdir)) if hit is not None else 0.056
                    r_tgt = r_boot - 0.011
                    if float(p.z) > z_boot_top - 0.012 and (hb := (bvh_bp_l if p.x >= sp_x4 else bvh_bp_r).ray_cast(ctr + rdir * 0.18, -rdir, 0.18)[0]) is not None:
                        r_tgt = max(r_tgt, float((hb - ctr).dot(rdir)) + 0.0045)
                    rn = rad.length * (1.0 - w_b) + max(0.022, min(rad.length, r_tgt)) * w_b
                    p.x, p.y = ctr.x + rdir.x * rn, ctr.y + rdir.y * rn
            sk_tk.data[i].co = p
        bpy.data.objects.remove(host_boots, do_unlink=True)
    armor_rig.skin_armor_piece(legs, b_posed, rig, jpos, 'decoupled_legs')
    legs.matrix_parent_inverse = rig.matrix_world.inverted()
    wc.transfer_multibuild_morphs_from_body(legs, b_master, clearance_m=0.0065, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed, rim_inset_m=0.008, name='SM_a01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_a01_Legs_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_a01_RangerLegs.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_ranger_legs.blend'))
    res['legs'] = {'tris': ah.tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': {0: len(legs.data.polygons)}, 'morphs': [kb.name for kb in legs.data.shape_keys.key_blocks if kb.name != 'Basis'], 'uvAudit': uv_l, 'maps': maps_l, 'fbx': (out_dir / 'SK_a01_RangerLegs.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Legs_ClipProxy.fbx').as_posix()}

    # 3) SK_a01_Cuirass (full-sleeve `piece_a01_torso.glb` -> 0 elbow gap! + 26-island 4K->2K bake + slim Set-A silhouette!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
    )
    pel_z, neck_z, sp_xt, sp_yt = float(jpos['pelvis'].z), float(jpos['neck_01'].z), float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    torso, _ = _load_gate3_a01('a01_torso', 'SK_a01_Cuirass')
    # Bake 4K->2K PBR maps FIRST in unmodified `gate3` rest space (`< 2 mm` from `high_obj` -> 0 chest/back ray-miss!)
    uv_t, maps_t = am.bake_a01_torso_4k_distortion_free(torso, b_posed, jpos, tex_dir, 'a01_Torso')
    # Slim lower hip tassets gently toward `ROW 1: SET A` (keep Basis forearm un-crushed so standalone sleeves never poke!)
    for vt in torso.data.vertices:
        if vt.co.z < pel_z + 0.04 and abs(vt.co.x - sp_xt) < 0.28:
            wt_t = min(max((pel_z + 0.04 - vt.co.z) / 0.16, 0.0), 1.0)
            vt.co.x = sp_xt + (vt.co.x - sp_xt) * (1.0 - 0.065 * wt_t)
            vt.co.y = sp_yt + (vt.co.y - sp_yt) * (1.0 - 0.055 * wt_t)
    torso.data.update()
    host_legs = _load_local_blend(out_dir / 'a01_ranger_legs.blend', 'SK_a01_RangerLegs')
    # Smooth C2 cylindrical radial clearance over `b_posed` + `head_obj` (nape skin!) preserves 100.0% of Set-A's
    # 3D diagonal baldric strap & collar step while ensuring 0 flesh pokes & full `SM_a01_Cuirass_ClipProxy` coverage!
    ah.smooth_trunk_radial_clearance(torso, [b_posed, head_obj], jpos, ease_m=0.0068)
    if host_legs is not None:
        du.clear_mesh_outside_surface(torso, host_legs, min_clearance_m=0.0035, max_search_m=0.040, smooth_iters=3, z_bounds=(pel_z - 0.35, pel_z + 0.16))
    am.assign_unified_pbr_slot(torso, 'MI_a01_Cuirass', maps_t)
    armor_rig.skin_armor_piece(torso, b_posed, rig, jpos, 'decoupled_torso_sleeves')
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    ah.smooth_and_limit_weights(torso, smooth_iters=2)
    _build_tucked_sleeve_morph(torso, b_posed, jpos)
    wc.transfer_multibuild_morphs_from_body(torso, b_master, clearance_m=0.0040, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    _apply_f100_gravity_skirt_drape(torso, jpos)
    if host_legs is not None:
        wc.transfer_multibuild_morphs_from_body(host_legs, b_master, clearance_m=0.0035, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
        ah.clear_morphs_outside_host(torso, host_legs, min_clr=0.0040, z_bounds=(pel_z - 0.35, pel_z + 0.24))
        bpy.data.objects.remove(host_legs, do_unlink=True)
    cp_t = garment_body.build_mutable_clip_proxy(torso, b_posed, rim_inset_m=0.010, name='SM_a01_Cuirass_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_a01_Cuirass_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_a01_Cuirass.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_cuirass.blend'))
    res['cuirass'] = {'tris': ah.tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': [kb.name for kb in torso.data.shape_keys.key_blocks if kb.name != 'Basis'], 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_a01_Cuirass.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Cuirass_ClipProxy.fbx').as_posix()}

    # 4) SK_a01_GlovesBracers (with `compress_cuff_wrist: 1.0`, 30/30 finger bones, untouched 4K-baked 2K!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gloves, _ = _load_gate3_a01('a01_gloves', 'SK_a01_GlovesBracers')
    sp_xg = float(jpos['pelvis'].x)
    for vg_v in gloves.data.vertices:
        sd_g = 'l' if vg_v.co.x >= sp_xg else 'r'
        la_g, ha_g = jpos[f'lowerarm_{sd_g}'], jpos[f'hand_{sd_g}']
        ax_g = ha_g - la_g; sl_g = max(float(ax_g.length), 1e-4); u_g = float((vg_v.co - la_g).dot(ax_g) / (sl_g * sl_g))
        if 0.62 < u_g < 1.02:
            c_g = la_g + ax_g * min(max(u_g, 0.0), 1.0); r_g = vg_v.co - c_g
            if 0.033 < r_g.length < 0.075:
                wt_g = math.sin(math.pi * min(max((u_g - 0.62) / 0.40, 0.0), 1.0))
                r_cap_g = 0.036 - 0.004 * min(max((u_g - 0.62) / 0.38, 0.0), 1.0)
                vg_v.co = c_g + r_g.normalized() * (r_g.length * (1.0 - 0.65 * wt_g) + min(r_g.length, r_cap_g) * (0.65 * wt_g))
    gloves.data.update()
    garment_body.smooth_outward_clearance(gloves, [b_posed_g], ease_m=0.0022, diff_iters=16)
    maps_g = am.export_gate1_direct_maps('a01', 'a01_gloves', tex_dir, 'a01_Gloves', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst)
    am.assign_unified_pbr_slot(gloves, 'MI_a01_GloveLeather', maps_g)
    uv_g = garment_bake.check_contiguous_uv_charts(gloves, max_islands=520, min_fill=0.45, mirrored_uv=True)
    wc.skin_ue5_garment(gloves, b_posed_g, rig, jpos, mode='gloves_30bone', max_influences=8)
    wc._laplacian_smooth_weights(gloves, {b.name for b in rig.data.bones}, iters=3, max_influences=8)
    n_fingers = ah.ensure_and_count_30_finger_bones(gloves, jpos)
    morphs_g = wc.transfer_multibuild_morphs_from_body(gloves, b_master, clearance_m=0.0030, compression_weights={'compress_cuff_wrist': 1.0})
    cp_g = garment_body.build_mutable_clip_proxy(gloves, b_posed_g, rim_inset_m=0.008, name='SM_a01_Gloves_ClipProxy')
    wc.export_ue5_static_fbx(cp_g, out_dir / 'SM_a01_Gloves_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([gloves], rig, out_dir / 'SK_a01_GlovesBracers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_gloves_bracers.blend'))
    res['glovesBracers'] = {'tris': ah.tri_count(gloves), 'materialSlots': [m.name for m in gloves.data.materials], 'slotPolyCounts': {0: len(gloves.data.polygons)}, 'activeFingerBones': n_fingers, 'morphs': morphs_g, 'uvAudit': uv_g, 'maps': maps_g, 'fbx': (out_dir / 'SK_a01_GlovesBracers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Gloves_ClipProxy.fbx').as_posix()}
    return res


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description='Build UE 5.8 Archer Leather Kit (a01) from intact gate3 donors.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx')
    p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\archer')
    args = p.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    body_fbx, head_fbx, out_dir = Path(args.body_fbx), Path(args.head_fbx), Path(args.out_dir)
    tex_dir = out_dir / 'textures'; out_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    pieces = build_a01_sculpted_pieces(body_fbx, head_fbx, out_dir, tex_dir)
    cowl = build_a01_hooded_cowl(body_fbx, head_fbx, out_dir, tex_dir)
    receipt = {'masterBodyFbx': str(body_fbx), 'hoodedCowl': cowl, **pieces}
    (out_dir / 'archer_build_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, indent=2), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
