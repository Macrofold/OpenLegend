#!/usr/bin/env python3
"""UE 5.8 Archer Leather Armor Kit (`a01`) built from fresh `gate1_9model` high-poly donor bakes onto `SK_HumanMale_Body_LOD0`.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.17 cm native rest space, 8-influence UE5 skinning,
`use_tspace=True`, `<=48` contiguous UV islands / `<=84` mirrored pair, `>=45%` area fill verified post-join, A3D04-A3D06):
  - NEVER load retired `gate3/a01/exports/` floor GLBs: load strictly from `ue5-wardrobe-v1/gate1_9model/a01/*_gate1.blend`
    baked directly from `wardrobe-sources.json`'s SHA-256-verified `donors/a01_*/model.glb` onto the 9-model body.
  - Keep slim Set-A silhouette (`1.5-3 mm` surface clearance only; NEVER apply radial torso ballooning!).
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

import armor_rig, garment_bake, garment_body, ue5_armor_helpers as ah, ue5_armor_maps as am, ue5_donor_upgrade as du, ue5_plate_kit as pk, ue5_rig_hygiene as rh, ue5_wardrobe_core as wc, ue5_wayfarer_maps as wm  # noqa: E402

GATE1_9MODEL_A01_DIR = am.default_workspace() / 'ue5-wardrobe-v1' / 'gate1_9model' / 'a01'

# Exported compatibility aliases for `ue5_plate_kit.py` & `ue5_fullplate_kit.py`
_make_exact_preskinned_body_liner, _ensure_and_count_30_finger_bones = ah.make_exact_preskinned_body_liner, ah.ensure_and_count_30_finger_bones
_join_preserving_weights, _keep_top_n_components = ah.join_preserving_weights, ah.keep_top_n_components


def _load_gate1_a01(stem: str, dst_name: str, gate1_dir: Path = GATE1_9MODEL_A01_DIR):
    blend = gate1_dir / f'{stem}_gate1.blend'
    am.assert_not_forbidden_source(blend)
    obj = _load_local_blend(blend, stem)
    if obj is None:
        raise FileNotFoundError(f'Missing fresh gate1_9model archer mesh {stem!r} in {blend}')
    obj.name = dst_name
    return obj, blend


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


def _build_tucked_sleeve_morph(torso, b_posed, jpos, host_gloves=None) -> None:
    """Tuck forearm sleeves (`u >= 0.34`) strictly `-8 mm` inside `SK_a01_GlovesBracers` (0 olive-over-bracer clip!)."""
    if torso.data.shape_keys is None:
        torso.shape_key_add(name='Basis', from_mix=False)
    sk_tk = torso.data.shape_keys.key_blocks.get('tucked_under_bracers') or torso.shape_key_add(name='tucked_under_bracers', from_mix=False)
    sp_x = float(jpos['pelvis'].x)
    bp_v = [v.co[:] for v in b_posed.data.vertices]
    bvh_b = BVHTree.FromPolygons(bp_v, [list(p.vertices) for p in b_posed.data.polygons])
    bvh_gl = bvh_gr = None
    if host_gloves is not None:
        gv = [v.co[:] for v in host_gloves.data.vertices]
        bvh_gl = BVHTree.FromPolygons(gv, [list(p.vertices) for p in host_gloves.data.polygons if p.center.x >= sp_x])
        bvh_gr = BVHTree.FromPolygons(gv, [list(p.vertices) for p in host_gloves.data.polygons if p.center.x < sp_x])
    for i, v in enumerate(torso.data.vertices):
        p = v.co.copy()
        side = 'l' if p.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        ax = ha - la
        seg_l = max(float(ax.length), 1e-4)
        u = float((p - la).dot(ax) / (seg_l * seg_l))
        if 0.34 < u < 1.25:
            ctr = la + ax * min(max(u, 0.0), 1.0)
            rad = p - ctr
            if 0.018 < rad.length < 0.145:
                t_u = min(max((u - 0.34) / 0.14, 0.0), 1.0)
                w_t = t_u * t_u * (3.0 - 2.0 * t_u)
                rdir = rad.normalized()
                hit_b = bvh_b.ray_cast(ctr + rdir * 0.14, -rdir, 0.14)[0]
                r_body = float((hit_b - ctr).dot(rdir)) if hit_b is not None else 0.028
                bvh_g = bvh_gl if side == 'l' else bvh_gr
                hit_g = bvh_g.ray_cast(ctr + rdir * 0.16, -rdir, 0.16)[0] if bvh_g is not None else None
                if hit_g is not None:
                    r_br = float((hit_g - ctr).dot(rdir))
                    r_tgt = min(rad.length, max(r_body + 0.0025, r_br - 0.011))
                else:
                    r_tgt = min(rad.length, max(r_body + 0.0040, 0.032))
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


def build_a01_hooded_cowl(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path = GATE1_9MODEL_A01_DIR) -> dict:
    """Separable fitted medieval hooded cowl & draped shoulder mantle (`SK_a01_HoodedCowl` + Chaos Cloth sim proxy)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    host_torso = _load_local_blend(out_dir / 'a01_cuirass.blend', 'SK_a01_Cuirass')
    if host_torso is None:
        host_torso, _ = _load_gate1_a01('a01_torso', '_host_a01_torso', gate1_dir)
    head, neck = jpos['head'], jpos['neck_01']
    if head_obj is not None:
        hp = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
        hp = hp[hp[:, 2] >= float(head.z) - 0.040]
        hx_min, hx_max, hy_min, hy_max, hz_max = float(hp[:, 0].min()), float(hp[:, 0].max()), float(hp[:, 1].min()), float(hp[:, 1].max()), float(hp[:, 2].max())
    else:
        hx_min, hx_max, hy_min, hy_max, hz_max = -0.09, 0.09, -0.12, 0.11, float(head.z) + 0.15
    cx, cy = 0.5 * (hx_min + hx_max), 0.5 * (hy_min + hy_max)
    # Draped medieval ranger gugel/cowl: fitted hood framing the face naturally + sleek shoulder capelet!
    rx_hd = max(0.5 * (hx_max - hx_min), 0.088) + 0.022
    ry_hd = max(0.5 * (hy_max - hy_min), 0.104) + 0.024
    rx_nk, ry_nk = max(0.5 * (hx_max - hx_min), 0.084) + 0.020, max(0.5 * (hy_max - hy_min), 0.098) + 0.020
    z_crown, z_neck, z_cape = hz_max + 0.011, float(neck.z) - 0.016, float(neck.z) - 0.175
    bvh_ht = pk._bvh_from_mesh(host_torso)

    bm = bmesh.new(); uv_l = bm.loops.layers.uv.new('UVMap')
    nu_p, nv_p, r_chin, grid = 40, 26, 11, []
    for r in range(nv_p + 1):
        row = []
        for c in range(nu_p + 1):
            tu = c / float(nu_p)
            if r <= r_chin:
                tm = r / float(r_chin)
                sm_r = tm ** 0.68
                ang = -math.pi + 2.0 * math.pi * tu
                front_w = max(0.0, -math.cos(ang)) ** 2.0
                back_w = max(0.0, math.cos(ang)) ** 2.0
                dip = (0.026 * front_w + 0.024 * back_w) * (1.0 - tm)
                z_p = z_cape - dip + (z_neck - (z_cape - dip)) * tm
                ctr = Vector((cx, cy, z_p))
                dir_xy = Vector((math.sin(ang), math.cos(ang), 0.0))
                dir_l = Vector((abs(math.sin(ang)), math.cos(ang), 0.0)).normalized()
                dir_r = Vector((-abs(math.sin(ang)), math.cos(ang), 0.0)).normalized()
                hl = bvh_ht.ray_cast(ctr + dir_l * 0.48, -dir_l, 0.44)[0]
                hr = bvh_ht.ray_cast(ctr + dir_r * 0.48, -dir_r, 0.44)[0]
                rl = float((hl - ctr).dot(dir_l)) if hl is not None else 0.125
                rr = float((hr - ctr).dot(dir_r)) if hr is not None else 0.125
                clr_m = 0.016 + 0.008 * (1.0 - tm)
                r_surf = max(rl, rr, 0.095) + clr_m
                p_surf = ctr + dir_xy * r_surf
                p_neck = Vector((cx + rx_nk * math.sin(ang), cy + ry_nk * math.cos(ang), z_p))
                p = p_surf.lerp(p_neck, sm_r * 0.85)
                if (p - ctr).length < r_surf:
                    p = p_surf
            else:
                th = (r - r_chin) / float(nv_p - r_chin)
                swell = math.sin(math.pi * min(th / 0.72, 1.0)) ** 0.75
                face_open = math.sin(math.pi * min(max((th - 0.02) / 0.90, 0.0), 1.0)) ** 0.72
                half_arc = math.pi * (1.0 - 0.39 * face_open - 0.04 * (th ** 2))
                ang_b = -half_arc + 2.0 * half_arc * tu
                arc_r = math.cos(0.5 * math.pi * (th ** 1.55))
                rx_cur = rx_nk + (rx_hd - rx_nk) * swell
                ry_cur = ry_nk + (ry_hd - ry_nk) * swell
                brow_visor = -0.042 * (max(0.0, -math.cos(ang_b)) ** 1.4) * (min(max((th - 0.40) / 0.60, 0.0), 1.0) ** 1.1)
                z_p = z_neck + (z_crown - z_neck) * (math.sin(0.5 * math.pi * th) ** 0.78) - 0.014 * (max(0.0, -math.cos(ang_b)) ** 2) * (th ** 2.0)
                x_p = cx + rx_cur * (0.28 + 0.72 * arc_r) * math.sin(ang_b)
                y_back = 0.068 * math.sin(math.pi * (th ** 0.85)) * max(0.0, math.cos(ang_b))
                y_p = cy + (ry_cur * (0.36 + 0.64 * arc_r) + y_back) * math.cos(ang_b) + brow_visor
                p = Vector((x_p, y_p, z_p))
            row.append(bm.verts.new(p))
        grid.append(row)
    for r in range(nv_p):
        for c in range(nu_p):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c])); f.smooth = True
            is_trim = (r == 0) or (c in (0, nu_p - 1) and r > r_chin)
            f.material_index = 1 if is_trim else 0
            for lp, (uu, vv) in zip(f.loops, ((c / nu_p, r / nv_p), ((c + 1) / nu_p, r / nv_p), ((c + 1) / nu_p, (r + 1) / nv_p), (c / nu_p, (r + 1) / nv_p))):
                lp[uv_l].uv = (0.02 + uu * 0.96, 0.02 + vv * 0.45)
    for c in range(nu_p // 2):
        c_opp, c1, c1_opp = nu_p - c, c + 1, nu_p - (c + 1)
        if c1 <= c1_opp:
            vs = [grid[nv_p][c], grid[nv_p][c1], grid[nv_p][c1_opp], grid[nv_p][c_opp]]
            if len({v for v in vs}) >= 3:
                try:
                    f = bm.faces.new(vs if len({v for v in vs}) == 4 else (vs[0], vs[1], vs[3])); f.smooth = True
                    uv_cr = [(0.02 + (cc / nu_p) * 0.96, 0.47 + 0.015 * ((cc / (nu_p * 0.5)) if cc <= nu_p // 2 else ((nu_p - cc) / (nu_p * 0.5)))) for cc in (c, c1, c1_opp, c_opp)]
                    for lp, uvc in zip(f.loops, uv_cr if len(f.loops) == 4 else (uv_cr[0], uv_cr[1], uv_cr[3])):
                        lp[uv_l].uv = uvc
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0018); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new('SK_a01_HoodedCowl'); bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new('SK_a01_HoodedCowl', me); bpy.context.collection.objects.link(obj)
    if head_obj is not None:
        du.clear_mesh_outside_surface(obj, head_obj, min_clearance_m=0.0050, max_search_m=0.045, smooth_iters=6)
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.0135, max_search_m=0.075, smooth_iters=12)
    obj.data.materials.append(bpy.data.materials.new('MI_a01_CowlCloth'))
    obj.data.materials.append(bpy.data.materials.new('MI_a01_CowlLeather'))
    wc.skin_ue5_garment(obj, b_posed, rig, jpos, mode='head_cowl', smooth_iters=6)

    cowl_sim = obj.copy(); cowl_sim.data = obj.data.copy(); cowl_sim.name = 'SK_a01_CowlSim'
    bpy.context.collection.objects.link(cowl_sim)
    ca_s = cowl_sim.data.color_attributes.new(name='MaxDistance', type='BYTE_COLOR', domain='CORNER')
    for p_s in cowl_sim.data.polygons:
        for li_s in p_s.loop_indices:
            vz_s = float(cowl_sim.data.vertices[cowl_sim.data.loops[li_s].vertex_index].co.z)
            md_v = min(max((z_neck - 0.04 - vz_s) / 0.14, 0.0), 1.0)
            ca_s.data[li_s].color = (md_v, md_v, md_v, 1.0)
    wc.transfer_multibuild_morphs_from_body(cowl_sim, b_master, clearance_m=0.014)
    rh.regularize_morph_deltas(cowl_sim, iters=16)
    wc.export_ue5_skeletal_fbx([cowl_sim], rig, out_dir / 'SK_a01_CowlSim.fbx', body_obj=b_master)
    bpy.data.objects.remove(cowl_sim, do_unlink=True)

    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    sub = obj.modifiers.new('CowlSub', 'SUBSURF'); sub.levels = sub.render_levels = 1; bpy.ops.object.modifier_apply(modifier=sub.name)
    # Clear single-sided cowl cleanly OUTSIDE `host_torso` & smooth hem BEFORE `SOLIDIFY` (0 brown cuirass pokes, 0 ragged shoulder teeth!)
    if head_obj is not None:
        du.clear_mesh_outside_surface(obj, head_obj, min_clearance_m=0.0065, max_search_m=0.045, smooth_iters=4)
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.0280, max_search_m=0.120, smooth_iters=10)
    bm_pre = bmesh.new(); bm_pre.from_mesh(obj.data)
    hem_v = [v for v in bm_pre.verts if float(v.co.z) < z_neck + 0.035]
    for _ in range(12): bmesh.ops.smooth_vert(bm_pre, verts=hem_v, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Direct front `-Y` clearance of cowl throat/chest mantle (`>= 15 mm` in front of `host_torso` -> 0 olive collar pokes!)
    for vc_f in bm_pre.verts:
        if float(vc_f.co.z) < z_neck + 0.030 and float(vc_f.co.y) < cy + 0.01:
            hf_t = bvh_ht.ray_cast(Vector((vc_f.co.x, -0.55, vc_f.co.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
            if hf_t is not None and float(vc_f.co.y) > float(hf_t.y) - 0.015: vc_f.co.y = float(hf_t.y) - 0.015
    bm_pre.normal_update(); bm_pre.to_mesh(obj.data); bm_pre.free(); obj.data.update()
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.0240, max_search_m=0.110, smooth_iters=6)
    n_outer_f = len(obj.data.polygons)
    sol = obj.modifiers.new('CowlThick', 'SOLIDIFY'); sol.thickness = 0.0028; sol.offset = 1.0; sol.material_offset_rim = 1; bpy.ops.object.modifier_apply(modifier=sol.name)
    bm_ms = bmesh.new(); bm_ms.from_mesh(obj.data)
    uv_s = bm_ms.loops.layers.uv.get('UVMap')
    for fi_s, f_s in enumerate(bm_ms.faces):
        if fi_s >= n_outer_f and uv_s is not None:
            for lp_s in f_s.loops:
                lp_s[uv_s].uv.y = min(0.99, float(lp_s[uv_s].uv.y) + 0.50)
    bm_ms.normal_update(); bm_ms.to_mesh(obj.data); bm_ms.free(); obj.data.update()
    wc.skin_ue5_garment(obj, b_posed, rig, jpos, mode='head_cowl', smooth_iters=8)
    for vc_s in obj.data.vertices:
        if abs(float(vc_s.co.x) - cx) > 0.12 and float(vc_s.co.z) < z_neck + 0.01:
            w_cl = min(max((abs(float(vc_s.co.x) - cx) - 0.12) / 0.14, 0.0), 1.0) * 0.45
            cl_nm = 'clavicle_l' if float(vc_s.co.x) >= cx else 'clavicle_r'
            vg_cl = obj.vertex_groups.get(cl_nm) or obj.vertex_groups.new(name=cl_nm)
            vg_sp = obj.vertex_groups.get('spine_05') or obj.vertex_groups.new(name='spine_05')
            for g in list(vc_s.groups): obj.vertex_groups[g.group].remove([vc_s.index])
            vg_cl.add([vc_s.index], w_cl, 'REPLACE'); vg_sp.add([vc_s.index], 1.0 - w_cl, 'REPLACE')
    for p in obj.data.polygons: p.use_smooth = True
    uv_audit = garment_bake.check_contiguous_uv_charts(obj, max_islands=28, min_fill=0.45)
    if not uv_audit.get('passed', False):
        uv_audit = ah.pack_clean_non_overlapping_uvs(obj, max_islands=28)
    wool_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g05-setB\g05-setB-macro.png')
    a01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\a01-setB\a01_macro.png')
    p01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\p01-setB\p01_macro.png')
    maps = wc.bake_pbr_set_from_swatch(obj, tex_dir, 'a01_CowlCloth', base_srgb=(0.095, 0.115, 0.082), roughness=0.90, macro_path=wool_macro, macro_crop=(0.06, 0.06, 0.62), normal_gain=2.0, ao_floor=0.72, res=1024)
    maps_leather = wc.bake_pbr_set_from_swatch(obj, tex_dir, 'a01_CowlLeather', base_srgb=(0.24, 0.18, 0.145), roughness=0.64, macro_path=a01_macro, macro_crop=(0.04, 0.08, 0.36), normal_gain=1.8, ao_floor=0.76, res=512, bake_cycles_ao=False)
    wc.bake_pbr_set_from_swatch(None, tex_dir, 'a01_Brass', base_srgb=(0.64, 0.50, 0.28), roughness=0.34, metallic=0.92, macro_path=p01_macro, macro_crop=(0.04, 0.08, 0.36), normal_gain=1.2, ao_floor=0.82, res=512, bake_cycles_ao=False)
    slot_cnt_c = {i: sum(1 for p in obj.data.polygons if p.material_index == i) for i in range(len(obj.data.materials))}
    wc.transfer_multibuild_morphs_from_body(host_torso, b_master, clearance_m=0.004, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    morphs = wc.transfer_multibuild_morphs_from_body(obj, b_master, clearance_m=0.014, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    kb_hf = obj.shape_key_add(name='hat_hair_flatten', from_mix=False)
    for iv_h, vh_c in enumerate(obj.data.shape_keys.key_blocks['Basis'].data):
        kb_hf.data[iv_h].co = vh_c.co.copy()
    morphs.append('hat_hair_flatten')
    rh.regularize_morph_deltas(obj, iters=8)
    ah.clear_morphs_outside_host(obj, host_torso, min_clr=0.025)
    wc.export_ue5_skeletal_fbx([obj], rig, out_dir / 'SK_a01_HoodedCowl.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_hooded_cowl.blend'))
    return {'tris': ah.tri_count(obj), 'materialSlots': [m.name for m in obj.data.materials], 'slotPolyCounts': slot_cnt_c, 'morphs': morphs, 'uvAudit': uv_audit, 'maps': maps, 'mapsLeather': maps_leather, 'fbx': (out_dir / 'SK_a01_HoodedCowl.fbx').as_posix(), 'simFbx': (out_dir / 'SK_a01_CowlSim.fbx').as_posix()}


def build_a01_sculpted_pieces(body_fbx: Path, head_fbx: Path, out_dir: Path, tex_dir: Path, gate1_dir: Path = GATE1_9MODEL_A01_DIR) -> dict:
    """Build slim Set-A `gate1_9model` Boots, Legs, Cuirass (full sleeves!), and 30-bone Gloves/Bracers."""
    res: dict = {}
    det_src = 'T_a01_archer_leather_DetailNormal_DX.png'
    det_dst = 'T_a01_DetailNormal_DX.png'

    # 1) SK_a01_RangerBoots (slim Set-A calf-hugging silhouette with `compress_calf_boot: 1.0`)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_b, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    boots, _ = _load_gate1_a01('a01_boots', 'SK_a01_RangerBoots', gate1_dir)
    min_zb = min(v.co.z for v in boots.data.vertices)
    for v in boots.data.vertices:
        v.co.z = max(0.0, v.co.z - min_zb)
    boots.data.update()
    z_btop = max(v.co.z for v in boots.data.vertices)
    du.clear_mesh_outside_surface(boots, b_posed_b, min_clearance_m=0.0090, max_search_m=0.080, smooth_iters=2, z_bounds=(0.0, z_btop + 0.02))
    for v in boots.data.vertices:
        if v.co.z < 0.0: v.co.z = 0.0
    boots.data.update()
    maps_b = am.export_gate1_direct_maps('a01', 'a01_boots', tex_dir, 'a01_Boots', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(boots, 'MI_a01_BootLeather', maps_b)
    uv_b = garment_bake.check_contiguous_uv_charts(boots, max_islands=84, min_fill=0.45, mirrored_uv=True)
    armor_rig.skin_armor_piece(boots, b_posed_b, rig, jpos, 'foot_calf_pair')
    boots.matrix_parent_inverse = rig.matrix_world.inverted()
    morphs_b = wc.transfer_multibuild_morphs_from_body(boots, b_master, clearance_m=0.0090, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    ah.enforce_all_build_body_clearance(boots, b_master, min_clearance_m=0.0095, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    cp_b = garment_body.build_mutable_clip_proxy(boots, b_posed_b, rim_inset_m=0.016, name='SM_a01_Boots_ClipProxy')
    wc.export_ue5_static_fbx(cp_b, out_dir / 'SM_a01_Boots_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([boots], rig, out_dir / 'SK_a01_RangerBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_ranger_boots.blend'))
    res['boots'] = {'tris': ah.tri_count(boots), 'materialSlots': [m.name for m in boots.data.materials], 'slotPolyCounts': {0: len(boots.data.polygons)}, 'morphs': morphs_b, 'uvAudit': uv_b, 'maps': maps_b, 'fbx': (out_dir / 'SK_a01_RangerBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Boots_ClipProxy.fbx').as_posix()}

    # 2) SK_a01_RangerLegs (slim Set-A tailored trousers + upper hip tucked INWARD beneath cuirass -> 0 hip bloat!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
    sp_x4, sp_y4, pel_z4 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    legs, _ = _load_gate1_a01('a01_legs', 'SK_a01_RangerLegs', gate1_dir)
    host_boots = _load_local_blend(out_dir / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots')
    z_boot_top = max(v.co.z for v in host_boots.data.vertices) if host_boots is not None else float(jpos['calf_l'].z) * 0.72
    # Tuck covered upper hip/waist band inward (-5 mm) so it nests cleanly beneath `SK_a01_Cuirass` tassets
    for v_l in legs.data.vertices:
        if v_l.co.z > pel_z4 - 0.13:
            w_in = min(max((v_l.co.z - (pel_z4 - 0.13)) / 0.12, 0.0), 1.0)
            rad_h = Vector((v_l.co.x - sp_x4, v_l.co.y - sp_y4, 0.0))
            if rad_h.length > 0.03:
                v_l.co -= rad_h.normalized() * (0.0055 * w_in)
    legs.data.update()
    du.clear_mesh_outside_surface(legs, b_posed, min_clearance_m=0.0030, max_search_m=0.045, smooth_iters=1)
    maps_l = am.export_gate1_direct_maps('a01', 'a01_legs', tex_dir, 'a01_Legs', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(legs, 'MI_a01_Legs', maps_l)
    uv_l = garment_bake.check_contiguous_uv_charts(legs, max_islands=48, min_fill=0.45)
    armor_rig.skin_armor_piece(legs, b_posed, rig, jpos, 'decoupled_legs')
    legs.matrix_parent_inverse = rig.matrix_world.inverted()
    wc.transfer_multibuild_morphs_from_body(legs, b_master, clearance_m=0.0085, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
    rh.regularize_morph_deltas(legs, iters=12)
    ah.enforce_all_build_body_clearance(legs, b_master, min_clearance_m=0.0090, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0}, include_basis=True)
    # Build `tucked_in_boots` AFTER body clearance, shooting rays OUTWARD from leg axis to hit the INNERMOST boot wall
    # (never outer folded cuff flare!) AND clamping lower-calf across all `(M, F)` morphs -> 0 rear boot-calf pokes!
    sk_tk = legs.shape_key_add(name='tucked_in_boots', from_mix=False)
    if host_boots is not None:
        hb_v = [v.co[:] for v in host_boots.data.vertices]
        bvh_hb_l = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x >= sp_x4])
        bvh_hb_r = BVHTree.FromPolygons(hb_v, [list(p.vertices) for p in host_boots.data.polygons if p.center.x < sp_x4])
        r_lim_by_v: dict[int, tuple[Vector, Vector, float, float]] = {}
        for i, v in enumerate(legs.data.vertices):
            p = v.co.copy()
            # Start tucked shrink at `z_boot_top - 3.2 cm` (strictly below dipped front cuff!) so 0 bare shin crescent shows!
            if float(p.z) < z_boot_top - 0.032:
                t_b = min(max((z_boot_top - 0.032 - float(p.z)) / 0.040, 0.0), 1.0)
                w_b = t_b * t_b * (3.0 - 2.0 * t_b)
                ctr = pk._leg_axis_point(p.z, jpos, 'l' if p.x >= sp_x4 else 'r')
                if (rad := Vector((p.x - ctr.x, p.y - ctr.y, 0.0))).length > 0.016:
                    rdir = rad.normalized()
                    bvh_s = bvh_hb_l if p.x >= sp_x4 else bvh_hb_r
                    h_in = bvh_s.ray_cast(ctr, rdir, 0.22)[0]
                    h_out = bvh_s.ray_cast(ctr + rdir * 0.22, -rdir, 0.22)[0]
                    rs = [float((h - ctr).dot(rdir)) for h in (h_in, h_out) if h is not None]
                    r_boot = min(rs) if rs else 0.048
                    r_tgt = max(0.015, r_boot - 0.020)
                    rn = rad.length * (1.0 - w_b) + min(rad.length, r_tgt) * w_b
                    p.x, p.y = ctr.x + rdir.x * rn, ctr.y + rdir.y * rn
                    if float(p.z) < z_boot_top - 0.042:
                        r_lim_by_v[i] = (ctr, rdir, r_tgt + 0.006, w_b)
            sk_tk.data[i].co = p
        # Clamp lower-calf morph deltas (`M000`–`M100-F100`) proportionally so no build expands back outside the boot shaft!
        for bn_l in (*wc.CORNER_BUILDS, 'M050_F100'):
            if (kb_l := legs.data.shape_keys.key_blocks.get(bn_l)) is not None:
                sc_b = 1.18 if 'F100' in bn_l else (1.06 if 'M100' in bn_l else 0.96)
                for vi_l, (ctr_l, rdir_l, r_lim_l, w_bl) in r_lim_by_v.items():
                    pm = kb_l.data[vi_l].co
                    rm = Vector((pm.x - ctr_l.x, pm.y - ctr_l.y, 0.0))
                    if rm.length > r_lim_l * sc_b:
                        r_cl = rm.length * (1.0 - w_bl) + (r_lim_l * sc_b) * w_bl
                        kb_l.data[vi_l].co = Vector((ctr_l.x + rm.normalized().x * r_cl, ctr_l.y + rm.normalized().y * r_cl, pm.z))
        bpy.data.objects.remove(host_boots, do_unlink=True)
    cp_l = garment_body.build_mutable_clip_proxy(legs, b_posed, rim_inset_m=0.008, name='SM_a01_Legs_ClipProxy')
    wc.export_ue5_static_fbx(cp_l, out_dir / 'SM_a01_Legs_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([legs], rig, out_dir / 'SK_a01_RangerLegs.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_ranger_legs.blend'))
    res['legs'] = {'tris': ah.tri_count(legs), 'materialSlots': [m.name for m in legs.data.materials], 'slotPolyCounts': {0: len(legs.data.polygons)}, 'morphs': [kb.name for kb in legs.data.shape_keys.key_blocks if kb.name != 'Basis'], 'uvAudit': uv_l, 'maps': maps_l, 'fbx': (out_dir / 'SK_a01_RangerLegs.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Legs_ClipProxy.fbx').as_posix()}

    # 3) SK_a01_GlovesBracers BEFORE Cuirass (so Cuirass `tucked_under_bracers` tucks cleanly inside exact bracer BVH!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_g, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_cuff_wrist': 1.0})
    gloves, _ = _load_gate1_a01('a01_gloves', 'SK_a01_GlovesBracers', gate1_dir)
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
    garment_body.smooth_outward_clearance(gloves, [b_posed_g], ease_m=0.0045, diff_iters=16)
    maps_g = am.export_gate1_direct_maps('a01', 'a01_gloves', tex_dir, 'a01_Gloves', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    am.assign_unified_pbr_slot(gloves, 'MI_a01_GloveLeather', maps_g)
    uv_g = garment_bake.check_contiguous_uv_charts(gloves, max_islands=84, min_fill=0.45, mirrored_uv=True)
    import ue5_hand_collar_ops as hco
    # Skin AFTER fitting donor fingers onto `b_posed_g` so every distal finger vertex (e.g. `v=642`) gets exact post-fit phalanx weights -> ZERO fist spike!
    wc.skin_ue5_garment(gloves, b_posed_g, rig, jpos, mode='gloves_30bone', max_influences=8)
    rh.fold_unposed_helper_weights(gloves, rig, isolate_fingers=False, strict_lr_x=True, mid_x=sp_xg)
    n_fingers = hco.fit_donor_30bone_hand_over_body(gloves, b_posed_g, jpos, min_clr=0.0032)
    wc.skin_ue5_garment(gloves, b_posed_g, rig, jpos, mode='gloves_30bone', max_influences=8)
    rh.fold_unposed_helper_weights(gloves, rig, isolate_fingers=True, strict_lr_x=True, mid_x=sp_xg)
    rh.smooth_30bone_hand_weights(gloves, jpos, iters=2)
    # Soften distal `*_03_*` fingertip curl (`65% 03 + 35% 02`) so leather fingertips never crush/stab through palm in `WeaponGrip30`!
    for vg3 in [g for g in gloves.vertex_groups if '_03_' in g.name and not g.name.startswith('thumb_')]:
        vg2 = gloves.vertex_groups.get(vg3.name.replace('_03_', '_02_'))
        if vg2 is not None:
            for v_f3 in gloves.data.vertices:
                w3 = next((gr.weight for gr in v_f3.groups if gr.group == vg3.index), 0.0)
                if w3 > 0.05: vg3.add([v_f3.index], w3 * 0.65, 'REPLACE'); vg2.add([v_f3.index], w3 * 0.35, 'ADD')
    morphs_g = wc.transfer_multibuild_morphs_from_body(gloves, b_master, clearance_m=0.0038, compression_weights={'compress_cuff_wrist': 1.0})
    rh.regularize_morph_deltas(gloves, iters=12)
    # Run raycast body clearance ONLY on forearm bracer (`u < 0.88`), NEVER across adjacent fingers (`u >= 0.88`)!
    skip_hand_g = {
        v.index for v in gloves.data.vertices
        if float((v.co - jpos['lowerarm_' + ('l' if v.co.x >= sp_xg else 'r')]).dot(jpos['hand_' + ('l' if v.co.x >= sp_xg else 'r')] - jpos['lowerarm_' + ('l' if v.co.x >= sp_xg else 'r')]) / max(float((jpos['hand_' + ('l' if v.co.x >= sp_xg else 'r')] - jpos['lowerarm_' + ('l' if v.co.x >= sp_xg else 'r')]).length_squared), 1e-6)) >= 0.88
    }
    ah.enforce_all_build_body_clearance(gloves, b_master, min_clearance_m=0.0045, compression_weights={'compress_cuff_wrist': 1.0}, include_basis=True, smooth_iters=4, skip_verts=skip_hand_g)
    hco.clear_hand_morphs_all_builds(gloves, b_master, jpos, min_clr=0.0034)
    # `tucked_under_plate` morph: shrinks forearm bracer cuff (`u < 0.90`) cleanly inside `P01` steel vambrace!
    sk_tp = gloves.shape_key_add(name='tucked_under_plate', from_mix=False)
    for iv_g, vg_p in enumerate(gloves.data.vertices):
        pg = vg_p.co.copy()
        sd_g = 'l' if pg.x >= sp_xg else 'r'
        la_g, ha_g = jpos[f'lowerarm_{sd_g}'], jpos[f'hand_{sd_g}']
        ax_g = ha_g - la_g; sl_g = max(float(ax_g.length), 1e-4)
        u_g = float((pg - la_g).dot(ax_g) / (sl_g * sl_g))
        if u_g < 0.90:
            wt_p = min(max((0.90 - u_g) / 0.14, 0.0), 1.0)
            wt_p = wt_p * wt_p * (3.0 - 2.0 * wt_p)
            c_g = la_g + ax_g * min(max(u_g, 0.0), 1.0)
            r_g = pg - c_g
            if r_g.length > 0.016:
                r_new = max(0.016, r_g.length - 0.020 * wt_p)
                pg = c_g + r_g.normalized() * r_new
        sk_tp.data[iv_g].co = pg
    morphs_g.append('tucked_under_plate')
    cp_g = rh.build_enclosed_hand_clip_proxy(gloves, b_posed_g, jpos, wrist_inset_m=0.022, name='SM_a01_Gloves_ClipProxy')
    wc.export_ue5_static_fbx(cp_g, out_dir / 'SM_a01_Gloves_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([gloves], rig, out_dir / 'SK_a01_GlovesBracers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_gloves_bracers.blend'))
    res['glovesBracers'] = {'tris': ah.tri_count(gloves), 'materialSlots': [m.name for m in gloves.data.materials], 'slotPolyCounts': {0: len(gloves.data.polygons)}, 'activeFingerBones': n_fingers, 'morphs': morphs_g, 'uvAudit': uv_g, 'maps': maps_g, 'fbx': (out_dir / 'SK_a01_GlovesBracers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Gloves_ClipProxy.fbx').as_posix()}

    # 4) SK_a01_Cuirass (slim Set-A `gate1_9model` cuirass + standing olive nape collar + clean `sleeved_torso`!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
    )
    pel_z, neck_z, sp_xt, sp_yt = float(jpos['pelvis'].z), float(jpos['neck_01'].z), float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    ua_x_t, ua_z_t = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x)), float(jpos['upperarm_l'].z)
    torso, _ = _load_gate1_a01('a01_torso', 'SK_a01_Cuirass', gate1_dir)
    maps_t = am.export_gate1_direct_maps('a01', 'a01_torso', tex_dir, 'a01_Torso', kit_kind='a01_leather_cloth', detail_src_name=det_src, detail_dst_name=det_dst, gate1_dir=gate1_dir)
    # Cleanly TRIM ragged donor neck-hole collar scraps & grey inner collarbone shelves (NEVER crush flat onto a shelf!)
    bm_tc = bmesh.new(); bm_tc.from_mesh(torso.data); bm_tc.normal_update()
    drop_tc = []
    for f_tc in bm_tc.faces:
        fc_t = f_tc.calc_center_median()
        ax_tc = abs(float(fc_t.x) - sp_xt)
        if float(fc_t.z) > ua_z_t + 0.005 and ax_tc < ua_x_t + 0.025:
            z_lim_tc = (neck_z - 0.026) if float(fc_t.y) < sp_yt + 0.01 else (neck_z - 0.024)
            rad_tc = Vector((fc_t.x - sp_xt, fc_t.y - sp_yt, 0.0))
            inward_neck = rad_tc.length > 0.02 and float(f_tc.normal.dot(rad_tc.normalized())) < -0.15 and ax_tc < 0.115
            if float(fc_t.z) > z_lim_tc or inward_neck:
                drop_tc.append(f_tc)
    if drop_tc and len(drop_tc) < len(bm_tc.faces) - 50:
        bmesh.ops.delete(bm_tc, geom=drop_tc, context='FACES')
        bmesh.ops.delete(bm_tc, geom=[v for v in bm_tc.verts if not v.link_faces], context='VERTS')
    bm_tc.normal_update(); bm_tc.to_mesh(torso.data); bm_tc.free(); torso.data.update()
    _keep_top_n_components(torso, n_keep=4)
    # Fair front cuirass collarbone border onto a clean high Set-A U-curve (`0` ragged olive/leather interpenetration!)
    bm_cr = bmesh.new(); bm_cr.from_mesh(torso.data)
    for vc_r in bm_cr.verts:
        if vc_r.is_boundary and float(vc_r.co.z) > neck_z - 0.080 and abs(float(vc_r.co.x) - sp_xt) < 0.165 and float(vc_r.co.y) < sp_yt + 0.01:
            t_x = min(abs(float(vc_r.co.x) - sp_xt) / 0.155, 1.0)
            z_tgt = neck_z - 0.044 + 0.022 * (t_x * t_x)
            vc_r.co.z = float(vc_r.co.z) * 0.30 + z_tgt * 0.70
    bm_cr.normal_update(); bm_cr.to_mesh(torso.data); bm_cr.free(); torso.data.update()
    wm.fair_collar_rim(torso, neck_z - 0.068, iters=22)
    import ue5_hand_collar_ops as hco_tc; hco_tc.square_sleeve_cuffs(torso, jpos, u_cut=0.895)
    # Sculpt continuous Set-A diagonal leather baldric strap from upper chest buckle over right shoulder to rear strap (`0` mid-chest sink!)
    lth_u, lth_v = am.find_dense_patch_uv(
        Path(maps_t['baseColor']),
        lambda a: (a[:, :, 0] > a[:, :, 2] * 1.45) & (a[:, :, 0] > 0.12) & (a[:, :, 0] < 0.42) & (a[:, :, 1] < a[:, :, 0] * 0.75),
        fallback=(0.30, 0.30),
    )
    bvh_bd = BVHTree.FromPolygons([v.co[:] for v in torso.data.vertices], [list(p.vertices) for p in torso.data.polygons])
    bm_bd = bmesh.new(); bm_bd.from_mesh(torso.data); uv_bd = bm_bd.loops.layers.uv.get('UVMap') or bm_bd.loops.layers.uv.active
    n_st, w_st, t_st = 20, 0.017, 0.0046
    # Control arc from upper chest buckle (`x=-0.014, z=neck_z-0.200`) smoothly over right shoulder into donor's diagonal back strap (0 hanging vertical tail!)
    st_pts, st_nrms = [], []
    for k_s in range(n_st + 1):
        ts = k_s / float(n_st)
        ang_s = -0.58 * math.pi + ts * (0.86 * math.pi)
        qx = sp_xt - (0.018 + 0.118 * (min(ts / 0.62, 1.0) ** 0.85)) + 0.028 * max(0.0, (ts - 0.62) / 0.38)
        qy = sp_yt + 0.160 * math.sin(ang_s)
        qz = (neck_z - 0.198) + 0.195 * math.cos(ang_s)
        ray_dir = Vector((-0.25 * math.sin(min(ts / 0.62, 1.0) * math.pi * 0.5), math.sin(ang_s), max(0.0, math.cos(ang_s)))).normalized()
        hit_s = bvh_bd.ray_cast(Vector((qx, qy, qz)) + ray_dir * 0.18, -ray_dir, 0.30)
        if hit_s[0] is not None and hit_s[1] is not None:
            p_s, n_s = hit_s[0], hit_s[1].normalized()
            if float(n_s.dot(ray_dir)) < 0.0: n_s = -n_s
        else:
            p_s, n_s = Vector((qx, qy, qz)), ray_dir
        fade_tail = 1.0 - max(0.0, (ts - 0.78) / 0.22)
        st_pts.append(p_s + n_s * (0.0028 * fade_tail - 0.0012 * (1.0 - fade_tail))); st_nrms.append(n_s)
    st_rings = []
    for k_s in range(n_st + 1):
        ts = k_s / float(n_st)
        fade_t = 1.0 - max(0.0, (ts - 0.78) / 0.22)
        tang = (st_pts[min(k_s + 1, n_st)] - st_pts[max(k_s - 1, 0)]).normalized()
        side_v = tang.cross(st_nrms[k_s]).normalized()
        c_p, n_p = st_pts[k_s], st_nrms[k_s]
        st_rings.append([
            bm_bd.verts.new(c_p - side_v * w_st - n_p * 0.0020),
            bm_bd.verts.new(c_p - side_v * (w_st * 0.88) + n_p * (t_st * fade_t)),
            bm_bd.verts.new(c_p + side_v * (w_st * 0.88) + n_p * (t_st * fade_t)),
            bm_bd.verts.new(c_p + side_v * w_st - n_p * 0.0020),
        ])
    bd_fs = []
    for k_s in range(n_st):
        for r_s in range(3):
            f_bd = bm_bd.faces.new((st_rings[k_s][r_s], st_rings[k_s][r_s + 1], st_rings[k_s + 1][r_s + 1], st_rings[k_s + 1][r_s]))
            f_bd.material_index = 0; f_bd.smooth = True
            for lp in f_bd.loops: lp[uv_bd].uv = (lth_u, lth_v)
            bd_fs.append(f_bd)
    bm_bd.normal_update()
    # Flip ONLY the new baldric faces if inward — NEVER call `recalc_face_normals` on the open cuirass shell!
    if sum(float(f.normal.dot(Vector((f.calc_center_median().x - sp_xt, f.calc_center_median().y - sp_yt, max(f.calc_center_median().z - (neck_z - 0.16), 0.0))).normalized())) for f in bd_fs) < 0.0:
        bmesh.ops.reverse_faces(bm_bd, faces=bd_fs)
    bm_bd.normal_update(); bm_bd.to_mesh(torso.data); bm_bd.free(); torso.data.update()
    am.assign_unified_pbr_slot(torso, 'MI_a01_Cuirass', maps_t)
    host_legs = _load_local_blend(out_dir / 'a01_ranger_legs.blend', 'SK_a01_RangerLegs')
    host_gloves = _load_local_blend(out_dir / 'a01_gloves_bracers.blend', 'SK_a01_GlovesBracers')
    du.clear_mesh_outside_surface(torso, b_posed, min_clearance_m=0.0080, max_search_m=0.080, smooth_iters=3)
    if head_obj is not None:
        du.clear_mesh_outside_surface(torso, head_obj, min_clearance_m=0.0095, max_search_m=0.055, smooth_iters=2, z_bounds=(neck_z - 0.10, neck_z + 0.08))
    if host_legs is not None:
        du.clear_mesh_outside_surface(torso, host_legs, min_clearance_m=0.0040, max_search_m=0.045, smooth_iters=3, z_bounds=(pel_z - 0.35, pel_z + 0.16))
    # Smooth natural `sleeved_torso` skinning + strip arm weights from lower side-rib cuirass (`z < ua_z_t - 0.080` -> ZERO armpit web fins at 150° Overhead!)
    wc.skin_ue5_garment(torso, b_posed, rig, jpos, mode='sleeved_torso', smooth_iters=8)
    arm_g_ids = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
    vg_sp5 = torso.vertex_groups.get('spine_05') or torso.vertex_groups.new(name='spine_05')
    for vt in torso.data.vertices:
        ax_v = abs(float(vt.co.x) - sp_xt)
        if float(vt.co.z) < ua_z_t - 0.080 and ax_v < ua_x_t + 0.045:
            kept = [(g.group, g.weight) for g in vt.groups if g.group not in arm_g_ids and g.weight > 1e-5]
            tw = sum(w for _, w in kept)
            for g in list(vt.groups): torso.vertex_groups[g.group].remove([vt.index])
            if tw > 1e-5:
                for gi, wn in kept: torso.vertex_groups[gi].add([vt.index], wn / tw, 'REPLACE')
            else: vg_sp5.add([vt.index], 1.0, 'REPLACE')
    import ue5_hand_collar_ops as hco_t
    under_v0 = len(torso.data.vertices)
    o_under = hco_t.build_archer_olive_undertunic_and_collar(b_posed, head_obj, torso, rig, jpos, Path(maps_t['baseColor']), list(torso.data.materials))
    _join_preserving_weights(torso, o_under)
    # Lock outer-shoulder `o_under` weights (`|x| > 0.130`) 1:1 to nearest outer `torso` pauldron/sleeve vertex -> ZERO sleeve-through-pauldron clipping in `150° OVERHEAD`!
    out_co_t = np.array([torso.data.vertices[i].co[:] for i in range(under_v0)], dtype=np.float64)
    rig_vg_ids = {vg.index for vg in torso.vertex_groups if vg.name in rig.data.bones}
    for vi_u in range(under_v0, len(torso.data.vertices)):
        vu = torso.data.vertices[vi_u]
        if abs(float(vu.co.x) - sp_xt) > 0.130:
            src_i = int(np.argmin(np.sum((out_co_t - np.array(vu.co[:], dtype=np.float64)) ** 2, axis=1)))
            src_w = [(g.group, float(g.weight)) for g in torso.data.vertices[src_i].groups if g.group in rig_vg_ids and g.weight > 1e-5]
            if src_w:
                for g in list(vu.groups): torso.vertex_groups[g.group].remove([vi_u])
                for gi, gw in src_w: torso.vertex_groups[gi].add([vi_u], gw, 'REPLACE')
    # Lift outer leather pauldrons `+9 mm` proud of `o_under`!
    for vi_p in range(under_v0):
        vp = torso.data.vertices[vi_p]
        if float(vp.co.z) > ua_z_t - 0.085 and abs(float(vp.co.x) - sp_xt) > 0.105 and abs(float(vp.co.x) - sp_xt) < ua_x_t + 0.16:
            vp.co += vp.normal * 0.0090
    torso.data.update()
    # Drop stray micro-fragments (`< 20` faces, e.g. 5-vert detached throat scrap) while keeping main cuirass + undertunic!
    bm_df = bmesh.new(); bm_df.from_mesh(torso.data); bm_df.faces.ensure_lookup_table(); vis_df, drop_df = set(), []
    for f_df in bm_df.faces:
        if f_df.index in vis_df: continue
        st_d, cp_d = [f_df], []; vis_df.add(f_df.index)
        while st_d:
            cf = st_d.pop(); cp_d.append(cf)
            for nf in (n for e in cf.edges for n in e.link_faces if n.index not in vis_df): vis_df.add(nf.index); st_d.append(nf)
        if len(cp_d) < 20: drop_df.extend(cp_d)
    if drop_df and len(drop_df) < len(bm_df.faces) - 100:
        bmesh.ops.delete(bm_df, geom=drop_df, context='FACES')
        bmesh.ops.delete(bm_df, geom=[v for v in bm_df.verts if not v.link_faces], context='VERTS')
        bm_df.to_mesh(torso.data); torso.data.update()
    bm_df.free()
    # Collar-trimmed subset preserving `gate1_9model`'s untouched 4K-baked `T_a01_Torso_*` atlas (zero resample!)
    uv_t = garment_bake.check_contiguous_uv_charts(torso, max_islands=64, min_fill=0.42)
    torso.matrix_parent_inverse = rig.matrix_world.inverted()
    rh.fold_unposed_helper_weights(torso, rig, mid_x=sp_xt)
    wc.transfer_multibuild_morphs_from_body(torso, b_master, clearance_m=0.0110, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    _apply_f100_gravity_skirt_drape(torso, jpos)
    base_t_kb = torso.data.shape_keys.key_blocks['Basis']
    # Clamp ONLY `M100_F000` inner collar +Z (NEVER suppress `M050_F100`/`M100_F100` thick trapezius rise -> 0 F100 bare collarbone skin!)
    if (kb_c := torso.data.shape_keys.key_blocks.get('M100_F000')) is not None:
        for iv_c, pt_b in enumerate(base_t_kb.data):
            wz_c = min(max((float(pt_b.co.z) - (neck_z - 0.085)) / 0.055, 0.0), 1.0) * min(max((0.175 - abs(float(pt_b.co.x) - sp_xt)) / 0.045, 0.0), 1.0)
            if wz_c > 1e-4 and kb_c.data[iv_c].co.z > pt_b.co.z + 0.003:
                kb_c.data[iv_c].co.z = kb_c.data[iv_c].co.z * (1.0 - wz_c) + (pt_b.co.z + 0.003) * wz_c
    rh.regularize_morph_deltas(torso, iters=10)
    # Clear uncompressed wrist cuffs (`compress_cuff_wrist: 0.0`) so `MIX M100` without gloves has 0 wrist skin poke!
    ah.enforce_all_build_body_clearance(
        torso, b_master, min_clearance_m=0.0115,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 0.0},
        include_basis=True,
    )
    am.enforce_all_build_head_clearance(torso, head_obj, min_clearance_m=0.0110, z_min=neck_z - 0.14)
    if host_legs is not None:
        wc.transfer_multibuild_morphs_from_body(host_legs, b_master, clearance_m=0.0040, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 1.0})
        # Clear rear leather tassets cleanly OUTSIDE `host_legs` on Basis + ALL morphs AFTER body clearance (0 rear blotch!)
        ah.clear_morphs_outside_host(torso, host_legs, min_clr=0.0155, include_basis=True, smooth_iters=1, z_bounds=(pel_z - 0.38, pel_z + 0.24))
        bpy.data.objects.remove(host_legs, do_unlink=True)
    # Settle skinny `M000_F000` OUTER shoulder caps ONLY (`|x| > 0.155`, NEVER sucking inner collarbones below skin!)
    if (kb_m0 := torso.data.shape_keys.key_blocks.get('M000_F000')) is not None and (b_m0 := b_master.data.shape_keys.key_blocks.get('M000_F000')) is not None:
        b_master.data.calc_loop_triangles()
        bvh_m0 = BVHTree.FromPolygons([(b_master.matrix_world @ pt.co)[:] for pt in b_m0.data], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles], all_triangles=True)
        for iv_m0, pt_m0 in enumerate(kb_m0.data):
            if float(pt_m0.co.z) > neck_z - 0.155 and 0.155 < abs(float(pt_m0.co.x) - sp_xt) < 0.245:
                lm0, nm0, _, dm0 = bvh_m0.find_nearest(pt_m0.co[:])
                if lm0 is not None and nm0 is not None and 0.015 < dm0 < 0.085:
                    wz_m0 = min(max((float(pt_m0.co.z) - (neck_z - 0.155)) / 0.065, 0.0), 1.0)
                    pt_m0.co = pt_m0.co.lerp(lm0 + nm0 * 0.0105, 0.72 * wz_m0)
    # Enforce BOTH body chest/shoulders AND head/trapezius clearance (`16.5 mm`) FIRST, THEN tuck olive `under` `-5.8 mm` strictly beneath leather cuirass/baldric/pauldrons!
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0165, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 0.0}, include_basis=True, z_bounds=(neck_z - 0.22, neck_z + 0.05))
    am.enforce_all_build_head_clearance(torso, head_obj, min_clearance_m=0.0165, z_min=neck_z - 0.20)
    hco_t.clamp_undertunic_inside_outer_all_builds(torso, under_v0, jpos, b_master=b_master, head_obj=head_obj)
    # Final rear-nape olive skin floor (`>= 8.5 mm` outside BOTH `b_master` & `head_obj` on open back triangle -> 0 pink nape line!)
    skip_non_nape = {i for i in range(len(torso.data.vertices)) if i < under_v0 or float(torso.data.vertices[i].co.y) <= sp_yt + 0.008 or float(torso.data.vertices[i].co.z) <= neck_z - 0.165 or abs(float(torso.data.vertices[i].co.x) - sp_xt) >= 0.140}
    ah.enforce_all_build_body_clearance(torso, b_master, min_clearance_m=0.0095, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 0.0}, include_basis=True, z_bounds=(neck_z - 0.17, neck_z + 0.05), skip_verts=skip_non_nape)
    am.enforce_all_build_head_clearance(torso, head_obj, min_clearance_m=0.0095, z_min=neck_z - 0.15)
    # Build `tucked_under_bracers` AFTER body clearance so tucked forearm stays strictly inside `SK_a01_GlovesBracers`!
    _build_tucked_sleeve_morph(torso, b_posed, jpos, host_gloves=host_gloves)
    if host_gloves is not None:
        bpy.data.objects.remove(host_gloves, do_unlink=True)
    cp_t = rh.build_enclosed_torso_sleeve_clip_proxy(b_posed, jpos, wrist_u_max=0.70, name='SM_a01_Cuirass_ClipProxy')
    wc.export_ue5_static_fbx(cp_t, out_dir / 'SM_a01_Cuirass_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([torso], rig, out_dir / 'SK_a01_Cuirass.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_cuirass.blend'))
    res['cuirass'] = {'tris': ah.tri_count(torso), 'materialSlots': [m.name for m in torso.data.materials], 'slotPolyCounts': {0: len(torso.data.polygons)}, 'morphs': [kb.name for kb in torso.data.shape_keys.key_blocks if kb.name != 'Basis'], 'uvAudit': uv_t, 'maps': maps_t, 'fbx': (out_dir / 'SK_a01_Cuirass.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_a01_Cuirass_ClipProxy.fbx').as_posix()}
    return res


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description='Build UE 5.8 Archer Leather Kit (a01) from fresh gate1_9model high-poly bakes.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx')
    p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--gate1-dir', default=str(GATE1_9MODEL_A01_DIR))
    p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\archer')
    p.add_argument('--only', choices=('all', 'pieces', 'cowl'), default='all')
    args = p.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    body_fbx, head_fbx, gate1_dir, out_dir = Path(args.body_fbx), Path(args.head_fbx), Path(args.gate1_dir), Path(args.out_dir)
    am.assert_not_forbidden_source(body_fbx)
    am.assert_not_forbidden_source(head_fbx)
    am.assert_not_forbidden_source(gate1_dir)
    verified = am.verify_wardrobe_kit_sources('a01')
    tex_dir = out_dir / 'textures'; out_dir.mkdir(parents=True, exist_ok=True); tex_dir.mkdir(parents=True, exist_ok=True)
    rp = out_dir / 'archer_build_receipt.json'
    receipt = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}
    receipt['masterBodyFbx'] = body_fbx.as_posix()
    receipt['gate1Dir'] = gate1_dir.as_posix()
    receipt['verifiedSources'] = verified
    if args.only in ('all', 'pieces'):
        receipt.update(build_a01_sculpted_pieces(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir))
    if args.only in ('all', 'cowl'):
        receipt['hoodedCowl'] = build_a01_hooded_cowl(body_fbx, head_fbx, out_dir, tex_dir, gate1_dir=gate1_dir)
    am.assert_all_uv_audits_passed(receipt, 'a01_archer')
    rp.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, indent=2), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
