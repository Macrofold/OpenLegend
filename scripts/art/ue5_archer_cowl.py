#!/usr/bin/env python3
"""Separable Archer hooded cowl & Chaos Cloth sim proxy (`SK_a01_HoodedCowl` / `SK_a01_CowlSim`) for `ue5-character-v2`.

Encoded learnings & invariants:
  - Tailored ranger gugel/cowl framing the canonical head cleanly above the chest cross-strap brass buckle and
    layered shoulder pauldrons (`<= 28` contiguous UV islands, `>= 45%` area fill, 8-influence UE5 skinning).
  - Performs 100% of clearance, smoothing, and 9-build `(M, F)` morph fitting on the single-sided outer wall FIRST,
    then extrudes the `-2.8 mm` inner lining directly from the final cleared outer wall across every shape key
    (guaranteeing zero Z-fighting pits or black tear holes across all 9 builds).
  - Tracks `head_obj`'s actual 9-build `(M, F)` shape keys (including fuller `F050`/`F100` cheeks and submental chin)
    smoothly above the neck line instead of freezing the hood to a neutral head or ballooning from torso deltas.
"""
from __future__ import annotations

import math
from pathlib import Path
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import garment_body
import ue5_armor_helpers as ah
import ue5_armor_maps as am
import ue5_donor_upgrade as du
import ue5_plate_kit as pk
import ue5_rig_hygiene as rh
import ue5_wardrobe_core as wc


def load_local_blend(blend_path: Path, obj_name: str, *, keep_shape_keys: bool = False):
    """Load an object from a local `.blend` file into world meters (optionally preserving shape keys)."""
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
    obj.parent = None
    obj.modifiers.clear()
    obj.matrix_world.identity()
    sc = 0.01 if max(v.co.z for v in obj.data.vertices) > 5.0 else 1.0
    if keep_shape_keys and obj.data.shape_keys is not None:
        for kb in obj.data.shape_keys.key_blocks:
            for pt in kb.data:
                pt.co = (mw @ pt.co) * sc
        for i, v in enumerate(obj.data.vertices):
            v.co = obj.data.shape_keys.key_blocks['Basis'].data[i].co.copy()
    else:
        obj.shape_key_clear()
        for v in obj.data.vertices:
            v.co = (mw @ v.co) * sc
    obj.data.update()
    return obj


def _head_tracking_upper_hood(obj, head_obj, z_neck: float, cx: float) -> None:
    """Adapt upper hood (`z > z_neck + 0.012`) smoothly to `head_obj`'s 9 `(M, F)` shape keys."""
    if obj.data.shape_keys is None:
        return
    o_base0 = obj.data.shape_keys.key_blocks['Basis']
    h_kbs = head_obj.data.shape_keys.key_blocks if (head_obj is not None and head_obj.data.shape_keys) else None
    h_bvh = None
    h_tris = None
    if head_obj is not None and h_kbs is not None and 'Basis' in h_kbs:
        head_obj.data.calc_loop_triangles()
        h_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in head_obj.data.loop_triangles
            if head_obj.data.polygons[lt.polygon_index].material_index == 0
        ]
        if h_tris:
            h_mw = head_obj.matrix_world
            h_bpts = [(h_mw @ pt.co)[:] for pt in h_kbs['Basis'].data]
            h_bvh = BVHTree.FromPolygons(h_bpts, h_tris, all_triangles=True)

    for bnm_hd in dict.fromkeys(wc.CORNER_BUILDS):
        kb_hd = obj.data.shape_keys.key_blocks.get(bnm_hd)
        if kb_hd is None:
            continue
        h_kb = h_kbs.get(bnm_hd) if h_kbs is not None else None
        h_mw = head_obj.matrix_world if head_obj is not None else None
        for iv_hd, pt_b0 in enumerate(o_base0.data):
            if float(pt_b0.co.z) <= z_neck + 0.012:
                continue
            th_lk = min(max((float(pt_b0.co.z) - (z_neck + 0.012)) / 0.068, 0.0), 1.0)
            wh_lk = th_lk * th_lk * (3.0 - 2.0 * th_lk)
            p_tgt = pt_b0.co.copy()
            if h_bvh is not None and h_kb is not None and h_tris is not None:
                loc, _, fidx, d = h_bvh.find_nearest(pt_b0.co[:])
                if loc is not None and d < 0.14:
                    t0, t1, t2 = h_tris[fidx]
                    d_hd = (
                        (h_mw @ h_kb.data[t0].co) - (h_mw @ h_kbs['Basis'].data[t0].co)
                        + (h_mw @ h_kb.data[t1].co) - (h_mw @ h_kbs['Basis'].data[t1].co)
                        + (h_mw @ h_kb.data[t2].co) - (h_mw @ h_kbs['Basis'].data[t2].co)
                    ) / 3.0
                    p_tgt = pt_b0.co + d_hd * 1.15
            elif 'F100' in bnm_hd or 'F050' in bnm_hd:
                fac = 0.08 if 'F100' in bnm_hd else 0.04
                p_tgt.x = cx + (p_tgt.x - cx) * (1.0 + fac * (1.0 - wh_lk))
            kb_hd.data[iv_hd].co = kb_hd.data[iv_hd].co.lerp(p_tgt, wh_lk)


def build_a01_hooded_cowl(
    body_fbx: Path,
    head_fbx: Path,
    out_dir: Path,
    tex_dir: Path,
    gate1_dir: Path,
) -> dict:
    """Build separable fitted medieval hooded cowl & draped shoulder mantle (`SK_a01_HoodedCowl` + sim proxy)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    host_torso = load_local_blend(out_dir / 'a01_cuirass.blend', 'SK_a01_Cuirass', keep_shape_keys=True)
    if host_torso is None:
        blend = gate1_dir / 'a01_torso_gate1.blend'
        am.assert_not_forbidden_source(blend)
        host_torso = load_local_blend(blend, 'a01_torso')
        if host_torso is None:
            raise FileNotFoundError(f'Missing gate1 archer torso in {blend}')
        host_torso.name = '_host_a01_torso'
    head, neck = jpos['head'], jpos['neck_01']
    if head_obj is not None:
        hp = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
        hp = hp[hp[:, 2] >= float(head.z) - 0.040]
        hx_min, hx_max = float(hp[:, 0].min()), float(hp[:, 0].max())
        hy_min, hy_max = float(hp[:, 1].min()), float(hp[:, 1].max())
        hz_max = float(hp[:, 2].max())
    else:
        hx_min, hx_max, hy_min, hy_max, hz_max = -0.09, 0.09, -0.12, 0.11, float(head.z) + 0.15
    cx, cy = 0.5 * (hx_min + hx_max), 0.5 * (hy_min + hy_max)
    # Soft organic draped medieval ranger hood hugging cranium & occiput naturally (~1.8-2.4 cm wool loft, 0 helmet dome!),
    # with front leather-trimmed mantle rim raised cleanly ABOVE the diagonal chest strap & brass baldric buckle!
    rx_hd = max(0.5 * (hx_max - hx_min), 0.084) + 0.019
    ry_hd = max(0.5 * (hy_max - hy_min), 0.100) + 0.015
    rx_nk = max(0.5 * (hx_max - hx_min), 0.080) + 0.021
    ry_nk = max(0.5 * (hy_max - hy_min), 0.094) + 0.017
    z_crown, z_neck, z_cape = hz_max + 0.017, float(neck.z) - 0.004, float(neck.z) - 0.086
    bvh_ht = pk._bvh_from_mesh(host_torso)

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new('UVMap')
    nu_p, nv_p, r_chin, grid = 40, 26, 11, []
    for r in range(nv_p + 1):
        row = []
        if r <= r_chin:
            tm = r / float(r_chin)
            sm_r = tm ** 0.68
            angs_r = [-math.pi + 2.0 * math.pi * (c / float(nu_p)) for c in range(nu_p + 1)]
            z_ring, r_ring = [], []
            for ang in angs_r:
                front_w = max(0.0, -math.cos(ang)) ** 1.8
                back_w = max(0.0, math.cos(ang)) ** 1.6
                # Drape front hem smoothly above diagonal baldric buckle while sealing collar/chest gap on all builds (`-0.022`)!
                dip = (-0.022 * front_w + 0.038 * back_w) * (1.0 - tm)
                z_p = z_cape - dip + (z_neck - (z_cape - dip)) * tm
                ctr = Vector((cx, cy, z_p))
                dir_l = Vector((abs(math.sin(ang)), math.cos(ang), 0.0)).normalized()
                dir_r = Vector((-abs(math.sin(ang)), math.cos(ang), 0.0)).normalized()
                hl = bvh_ht.ray_cast(ctr + dir_l * 0.44, -dir_l, 0.40)[0]
                hr = bvh_ht.ray_cast(ctr + dir_r * 0.44, -dir_r, 0.40)[0]
                rl = float((hl - ctr).dot(dir_l)) if hl is not None else 0.115
                rr = float((hr - ctr).dot(dir_r)) if hr is not None else 0.115
                clr_m = 0.0105 + 0.0040 * (1.0 - tm)
                r_cap_c = 0.220 - 0.052 * tm
                z_ring.append(z_p)
                r_ring.append(min(max(rl, rr, 0.088) + clr_m, r_cap_c))
            for _ in range(8):
                r_sm = [0.5 * r_ring[c] + 0.25 * r_ring[(c - 1) % nu_p] + 0.25 * r_ring[(c + 1) % nu_p] for c in range(nu_p)]
                r_sm.append(r_sm[0])
                r_ring = r_sm
            for c in range(nu_p + 1):
                ang = angs_r[c]
                z_p, r_surf = z_ring[c], r_ring[c]
                ctr = Vector((cx, cy, z_p))
                dir_xy = Vector((math.sin(ang), math.cos(ang), 0.0))
                p_surf = ctr + dir_xy * r_surf
                p_neck = Vector((cx + rx_nk * math.sin(ang), cy + ry_nk * math.cos(ang), z_p))
                p = p_surf.lerp(p_neck, sm_r * 0.85)
                if (p - ctr).length < r_surf:
                    p = p_surf
                row.append(bm.verts.new(p))
            grid.append(row)
            continue
        for c in range(nu_p + 1):
            tu = c / float(nu_p)
            th = (r - r_chin) / float(nv_p - r_chin)
            swell = math.sin(math.pi * min(th / 0.76, 1.0)) ** 0.80
            face_open = math.sin(math.pi * min(max((th - 0.04) / 0.92, 0.0), 1.0)) ** 0.78
            # Comfortable wide draped medieval face framing (`0.415`, soft cheek drape with 0 tight egg-shell pinch!)
            half_arc = math.pi * (1.0 - 0.415 * face_open - 0.025 * (th ** 2))
            ang_b = -half_arc + 2.0 * half_arc * tu
            arc_r = math.cos(0.5 * math.pi * (th ** 1.60))
            rx_cur = rx_nk + (rx_hd - rx_nk) * swell + 0.007 * math.sin(math.pi * th)
            ry_cur = ry_nk + (ry_hd - ry_nk) * swell
            brow_visor = -0.006 * (max(0.0, -math.cos(ang_b)) ** 1.4) * (min(max((th - 0.42) / 0.58, 0.0), 1.0) ** 1.1)
            # Soft organic asymmetric wool drape folds along cheeks & nape so hood drapes like heavy cloth (0 stiff helmet!)
            asym_drape = 0.0068 * math.exp(-((th - 0.36) / 0.22) ** 2) * (1.0 if ang_b > 0.0 else -0.65)
            drape_wave = 0.0032 * math.sin(5.0 * ang_b + 1.4 * th) * (1.0 - 0.45 * th) * (0.35 + 0.65 * max(0.0, math.cos(ang_b)))
            z_p = z_neck + (z_crown - z_neck) * (math.sin(0.5 * math.pi * th) ** 0.84) - 0.010 * (max(0.0, -math.cos(ang_b)) ** 2) * (th ** 1.6) + 0.003 * asym_drape
            x_p = cx + (rx_cur + drape_wave + asym_drape) * (0.38 + 0.62 * arc_r) * math.sin(ang_b)
            y_back = 0.022 * math.sin(math.pi * (th ** 0.94)) * max(0.0, math.cos(ang_b))
            y_p = cy + (ry_cur * (0.40 + 0.60 * arc_r) + y_back + drape_wave) * math.cos(ang_b) + brow_visor
            row.append(bm.verts.new(Vector((x_p, y_p, z_p))))
        grid.append(row)
    for r in range(nv_p):
        for c in range(nu_p):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.smooth = True
            f.material_index = 0
            for lp, (uu, vv) in zip(f.loops, ((c / nu_p, r / nv_p), ((c + 1) / nu_p, r / nv_p), ((c + 1) / nu_p, (r + 1) / nv_p), (c / nu_p, (r + 1) / nv_p))):
                lp[uv_l].uv = (0.02 + uu * 0.96, 0.02 + vv * 0.45)
    for c in range(nu_p // 2):
        c_opp, c1, c1_opp = nu_p - c, c + 1, nu_p - (c + 1)
        if c1 <= c1_opp:
            vs = [grid[nv_p][c], grid[nv_p][c1], grid[nv_p][c1_opp], grid[nv_p][c_opp]]
            if len(set(vs)) >= 3:
                try:
                    f = bm.faces.new(vs if len(set(vs)) == 4 else (vs[0], vs[1], vs[3]))
                    f.smooth = True
                    uv_cr = [(0.02 + (cc / nu_p) * 0.96, 0.47 + 0.015 * ((cc / (nu_p * 0.5)) if cc <= nu_p // 2 else ((nu_p - cc) / (nu_p * 0.5)))) for cc in (c, c1, c1_opp, c_opp)]
                    for lp, uvc in zip(f.loops, uv_cr if len(f.loops) == 4 else (uv_cr[0], uv_cr[1], uv_cr[3])):
                        lp[uv_l].uv = uvc
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0018)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new('SK_a01_HoodedCowl')
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new('SK_a01_HoodedCowl', me)
    bpy.context.collection.objects.link(obj)
    if head_obj is not None:
        du.clear_mesh_outside_surface(obj, head_obj, min_clearance_m=0.0050, max_search_m=0.045, smooth_iters=6)
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.0085, max_search_m=0.065, smooth_iters=14)
    obj.data.materials.append(bpy.data.materials.new('MI_a01_CowlCloth'))
    obj.data.materials.append(bpy.data.materials.new('MI_a01_CowlLeather'))
    wc.skin_ue5_garment(obj, b_posed, rig, jpos, mode='head_cowl', smooth_iters=6)

    cowl_sim = obj.copy()
    cowl_sim.data = obj.data.copy()
    cowl_sim.name = 'SK_a01_CowlSim'
    bpy.context.collection.objects.link(cowl_sim)
    ca_s = cowl_sim.data.color_attributes.new(name='MaxDistance', type='BYTE_COLOR', domain='CORNER')
    for p_s in cowl_sim.data.polygons:
        for li_s in p_s.loop_indices:
            vz_s = float(cowl_sim.data.vertices[cowl_sim.data.loops[li_s].vertex_index].co.z)
            md_v = min(max((z_neck - 0.04 - vz_s) / 0.14, 0.0), 1.0)
            ca_s.data[li_s].color = (md_v, md_v, md_v, 1.0)
    wc.transfer_multibuild_morphs_from_body(cowl_sim, b_master, clearance_m=0.014)
    _head_tracking_upper_hood(cowl_sim, head_obj, z_neck, cx)
    rh.regularize_morph_deltas(cowl_sim, iters=16)
    if head_obj is not None:
        am.enforce_all_build_head_clearance(cowl_sim, head_obj, min_clearance_m=0.0085, z_min=z_neck - 0.02)
    wc.export_ue5_skeletal_fbx([cowl_sim], rig, out_dir / 'SK_a01_CowlSim.fbx', body_obj=b_master)
    bpy.data.objects.remove(cowl_sim, do_unlink=True)

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    sub = obj.modifiers.new('CowlSub', 'SUBSURF')
    sub.levels = sub.render_levels = 1
    bpy.ops.object.modifier_apply(modifier=sub.name)
    obj.data.update()
    if head_obj is not None:
        du.clear_mesh_outside_surface(obj, head_obj, min_clearance_m=0.0080, max_search_m=0.045, smooth_iters=4)
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.0135, max_search_m=0.080, smooth_iters=10)
    bm_pre = bmesh.new()
    bm_pre.from_mesh(obj.data)
    # Smooth across throat/neck/cape transition + gently relax side-temple crease on upper hood!
    hem_v = [v for v in bm_pre.verts if float(v.co.z) < z_neck + 0.080]
    for _ in range(26):
        bmesh.ops.smooth_vert(bm_pre, verts=hem_v, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    hood_v_sm = [v for v in bm_pre.verts if float(v.co.z) >= z_neck + 0.010 and not v.is_boundary]
    for _ in range(22):
        bmesh.ops.smooth_vert(bm_pre, verts=hood_v_sm, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for vc_f in bm_pre.verts:
        if float(vc_f.co.z) < z_neck + 0.030 and float(vc_f.co.y) < cy + 0.015:
            hf_t = bvh_ht.ray_cast(Vector((vc_f.co.x, -0.55, vc_f.co.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
            if hf_t is not None and float(vc_f.co.y) > float(hf_t.y) - 0.0135:
                vc_f.co.y = float(hf_t.y) - 0.0135
    bm_pre.normal_update()
    bm_pre.to_mesh(obj.data)
    bm_pre.free()
    obj.data.update()
    du.clear_mesh_outside_surface(obj, host_torso, min_clearance_m=0.0135, max_search_m=0.080, smooth_iters=8)
    wc.skin_ue5_garment(obj, b_posed, rig, jpos, mode='head_cowl', smooth_iters=8)
    for vc_s in obj.data.vertices:
        if abs(float(vc_s.co.x) - cx) > 0.12 and float(vc_s.co.z) < z_neck + 0.01:
            w_cl = min(max((abs(float(vc_s.co.x) - cx) - 0.12) / 0.14, 0.0), 1.0) * 0.45
            cl_nm = 'clavicle_l' if float(vc_s.co.x) >= cx else 'clavicle_r'
            vg_cl = obj.vertex_groups.get(cl_nm) or obj.vertex_groups.new(name=cl_nm)
            vg_sp = obj.vertex_groups.get('spine_05') or obj.vertex_groups.new(name='spine_05')
            for g in list(vc_s.groups):
                obj.vertex_groups[g.group].remove([vc_s.index])
            vg_cl.add([vc_s.index], w_cl, 'REPLACE')
            vg_sp.add([vc_s.index], 1.0 - w_cl, 'REPLACE')
    for p in obj.data.polygons:
        p.use_smooth = True
    if host_torso.data.shape_keys is None or 'M000_F000' not in host_torso.data.shape_keys.key_blocks:
        wc.transfer_multibuild_morphs_from_body(host_torso, b_master, clearance_m=0.011, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    morphs = wc.transfer_multibuild_morphs_from_body(obj, b_master, clearance_m=0.016, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0})
    kb_hf = obj.shape_key_add(name='hat_hair_flatten', from_mix=False)
    for iv_h, vh_c in enumerate(obj.data.shape_keys.key_blocks['Basis'].data):
        kb_hf.data[iv_h].co = vh_c.co.copy()
    morphs.append('hat_hair_flatten')
    rh.regularize_morph_deltas(obj, iters=12)
    _head_tracking_upper_hood(obj, head_obj, z_neck, cx)
    ah.clear_morphs_outside_host(obj, host_torso, min_clr=0.0205, include_basis=True, smooth_iters=6)
    if obj.data.shape_keys is not None and host_torso.data.shape_keys is not None:
        host_torso.data.calc_loop_triangles()
        ht_tris = [
            [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
            for lt in host_torso.data.loop_triangles
            if ((float(host_torso.data.polygons[lt.polygon_index].center.x) - cx) * float(host_torso.data.polygons[lt.polygon_index].normal.x)
                + (float(host_torso.data.polygons[lt.polygon_index].center.y) - cy) * float(host_torso.data.polygons[lt.polygon_index].normal.y)
                + 0.45 * max(float(host_torso.data.polygons[lt.polygon_index].normal.z), 0.0)) > 0.015
        ] or [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_torso.data.loop_triangles]
        adj_cw: list[list[int]] = [[] for _ in range(len(obj.data.vertices))]
        for e_cw in obj.data.edges:
            adj_cw[e_cw.vertices[0]].append(e_cw.vertices[1])
            adj_cw[e_cw.vertices[1]].append(e_cw.vertices[0])
        o_base = obj.data.shape_keys.key_blocks['Basis']
        cape_ids = [i for i, pt in enumerate(o_base.data) if float(pt.co.z) < z_neck + 0.040]
        for bnm in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
            okb = obj.data.shape_keys.key_blocks.get(bnm)
            hkb = host_torso.data.shape_keys.key_blocks.get(bnm)
            if okb is None or hkb is None:
                continue
            bvh_hb = BVHTree.FromPolygons([pt.co[:] for pt in hkb.data], ht_tris, all_triangles=True)
            clr_f = 0.0215 if bnm == 'M000_F000' else 0.0195
            for _pass_c in range(2):
                for iv_c in cape_ids:
                    pc = okb.data[iv_c].co
                    if float(pc.y) < cy + 0.025:
                        hf = bvh_hb.ray_cast(Vector((pc.x, -0.60, pc.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                        if hf is not None and float(pc.y) > float(hf.y) - clr_f:
                            pc.y = float(hf.y) - clr_f
                    if abs(float(pc.x) - cx) > 0.050:
                        ht_z = bvh_hb.ray_cast(Vector((pc.x, pc.y, z_neck + 0.18)), Vector((0.0, 0.0, -1.0)), 0.38)[0]
                        if ht_z is not None and float(pc.z) < float(ht_z.z) + 0.0195 and float(pc.z) > float(ht_z.z) - 0.075:
                            pc.z = float(ht_z.z) + 0.0195
                    loc_h, nrm_h, _, d_h = bvh_hb.find_nearest(pc[:])
                    if loc_h is not None and nrm_h is not None and d_h < 0.032:
                        rad_c = Vector((float(pc.x) - cx, float(pc.y) - cy, 0.35 * max(float(pc.z) - (z_neck - 0.18), 0.0)))
                        if rad_c.length > 1e-4 and float(nrm_h.dot(rad_c)) > 0.0 and float((pc - loc_h).dot(nrm_h)) < clr_f - 0.0010:
                            okb.data[iv_c].co = loc_h + nrm_h * clr_f
                n_sm_cw = 14 if _pass_c == 0 else 6
                for _ in range(n_sm_cw):
                    nxt_cw = {}
                    for iv_c in cape_ids:
                        if adj_cw[iv_c]:
                            avg_cw = sum((okb.data[nb].co for nb in adj_cw[iv_c]), Vector()) / float(len(adj_cw[iv_c]))
                            nxt_cw[iv_c] = okb.data[iv_c].co.lerp(avg_cw, 0.42 if _pass_c == 0 else 0.32)
                    for iv_c, p_cw in nxt_cw.items():
                        okb.data[iv_c].co = p_cw
            for iv_c in cape_ids:
                pc = okb.data[iv_c].co
                if float(pc.y) < cy + 0.020:
                    hf = bvh_hb.ray_cast(Vector((pc.x, -0.60, pc.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                    if hf is not None and float(pc.y) > float(hf.y) - (clr_f - 0.0015):
                        pc.y = float(hf.y) - (clr_f - 0.0015)
                if abs(float(pc.x) - cx) > 0.045:
                    clr_p = 0.0235 if float(pc.x) < cx - 0.06 else 0.0165
                    ht_z = bvh_hb.ray_cast(Vector((pc.x, pc.y, z_neck + 0.22)), Vector((0.0, 0.0, -1.0)), 0.42)[0]
                    if ht_z is not None and float(pc.z) < float(ht_z.z) + clr_p and float(pc.z) > float(ht_z.z) - 0.075:
                        pc.z = float(ht_z.z) + clr_p
                    # Radial outward clearance against right pauldron collar crest (0 dark teardrop poke in `cowl_l.png`!)
                    sgn_c = 1.0 if float(pc.x) >= cx else -1.0
                    hx_c = bvh_hb.ray_cast(Vector((cx + sgn_c * 0.42, pc.y, pc.z)), Vector((-sgn_c, 0.0, 0.0)), 0.38)[0]
                    if hx_c is not None and abs(float(pc.x) - cx) < abs(float(hx_c.x) - cx) + clr_p:
                        pc.x = cx + sgn_c * (abs(float(hx_c.x) - cx) + clr_p)
            # Smooth lower side mantle 6 passes AFTER final pauldron lift (preserving +15 mm clearance over right pauldron crest!)
            for _ in range(6):
                nxt_cf = {}
                for iv_c in cape_ids:
                    if adj_cw[iv_c]:
                        avg_cf = sum((okb.data[nb].co for nb in adj_cw[iv_c]), Vector()) / float(len(adj_cw[iv_c]))
                        p_sm = okb.data[iv_c].co.lerp(avg_cf, 0.38)
                        if abs(float(p_sm.x) - cx) > 0.045:
                            clr_s = 0.0210 if float(p_sm.x) < cx - 0.06 else 0.0135
                            ht_s = bvh_hb.ray_cast(Vector((p_sm.x, p_sm.y, z_neck + 0.22)), Vector((0.0, 0.0, -1.0)), 0.42)[0]
                            if ht_s is not None and float(p_sm.z) < float(ht_s.z) + clr_s and float(p_sm.z) > float(ht_s.z) - 0.065:
                                p_sm.z = float(ht_s.z) + clr_s
                            sgn_s = 1.0 if float(p_sm.x) >= cx else -1.0
                            hx_s = bvh_hb.ray_cast(Vector((cx + sgn_s * 0.42, p_sm.y, p_sm.z)), Vector((-sgn_s, 0.0, 0.0)), 0.38)[0]
                            if hx_s is not None and abs(float(p_sm.x) - cx) < abs(float(hx_s.x) - cx) + clr_s:
                                p_sm.x = cx + sgn_s * (abs(float(hx_s.x) - cx) + clr_s)
                        nxt_cf[iv_c] = p_sm
                for iv_c, p_cf in nxt_cf.items():
                    okb.data[iv_c].co = p_cf
            if bnm == 'Basis':
                for iv_c in range(len(obj.data.vertices)):
                    obj.data.vertices[iv_c].co = okb.data[iv_c].co.copy()
        obj.data.update()
        import ue5_hand_polish as hp_cw
        hp_cw.untangle_folded_surface_faces(obj, cx, cy, z_min=z_neck - 0.18, z_max=z_neck + 0.16, passes=12)
        bm_nt = bmesh.new(); bm_nt.from_mesh(obj.data)
        nt_vs = [v for v in bm_nt.verts if not v.is_boundary and (z_neck - 0.03) < float(v.co.z) < (z_neck + 0.16)]
        for _ in range(10):
            if nt_vs: bmesh.ops.smooth_vert(bm_nt, verts=nt_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_nt.normal_update(); bm_nt.to_mesh(obj.data); bm_nt.free(); obj.data.update()
        for iv_c in range(len(obj.data.vertices)):
            obj.data.shape_keys.key_blocks['Basis'].data[iv_c].co = obj.data.vertices[iv_c].co.copy()
    if head_obj is not None:
        am.enforce_all_build_head_clearance(obj, head_obj, min_clearance_m=0.0105, z_min=z_neck - 0.02)

    n_out_v = len(obj.data.vertices)
    saved_kbs = {kb.name: [pt.co.copy() for pt in kb.data] for kb in obj.data.shape_keys.key_blocks}
    saved_vgs = [[(obj.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in obj.data.vertices]
    obj.shape_key_clear()
    bm_sh = bmesh.new()
    bm_sh.from_mesh(obj.data)
    bm_sh.verts.ensure_lookup_table()
    bm_sh.faces.ensure_lookup_table()
    bm_sh.normal_update()
    uv_sh = bm_sh.loops.layers.uv.get('UVMap') or bm_sh.loops.layers.uv.active
    # Smooth outer normals over 2 neighbor rings & guarantee strictly outward orientation so inner lining NEVER pokes pinholes!
    outer_nrms_b = [v.normal.copy() for v in bm_sh.verts]
    for i_n, v_n in enumerate(bm_sh.verts):
        ref_o = Vector((float(v_n.co.x) - cx, float(v_n.co.y) - cy, max(float(v_n.co.z) - (z_neck + 0.06), -0.04)))
        if ref_o.length > 1e-4 and float(outer_nrms_b[i_n].dot(ref_o.normalized())) < 0.0:
            outer_nrms_b[i_n] = -outer_nrms_b[i_n]
    for _ in range(2):
        sm_n = []
        for v_n in bm_sh.verts:
            acc = outer_nrms_b[v_n.index].copy()
            for e_n in v_n.link_edges:
                acc += outer_nrms_b[e_n.other_vert(v_n).index] * 0.5
            sm_n.append(acc.normalized() if acc.length > 1e-6 else outer_nrms_b[v_n.index].copy())
        outer_nrms_b = sm_n
    in_verts = [bm_sh.verts.new(v.co - outer_nrms_b[v.index] * 0.0040) for v in list(bm_sh.verts)]
    bm_sh.verts.ensure_lookup_table()
    outer_faces = list(bm_sh.faces)
    # Clamp EVERY inner lining vertex strictly >= 3.8 mm INSIDE the outer hood radially toward head center (0 pinholes!)
    out_tris_sh = [[f.verts[0].index, f.verts[k].index, f.verts[k + 1].index] for f in outer_faces for k in range(1, len(f.verts) - 1)]
    bvh_sh_o = BVHTree.FromPolygons([bm_sh.verts[i].co[:] for i in range(n_out_v)], out_tris_sh, all_triangles=True)
    in_extra_d = [Vector((0.0, 0.0, 0.0)) for _ in range(n_out_v)]
    for i_in, iv_sh in enumerate(in_verts):
        p_out_i = bm_sh.verts[i_in].co
        if float(p_out_i.z) > z_neck - 0.04:
            ctr_h = Vector((cx, cy, min(float(p_out_i.z), z_neck + 0.12)))
            rad_h = p_out_i - ctr_h
            if rad_h.length > 0.03:
                rd_h = rad_h.normalized()
                # Pull radially inward strictly inside outer wall (`min(ray_hits) - 4.5 mm`) so concave creases NEVER poke!
                p_cand = ctr_h + rd_h * max(0.025, rad_h.length - 0.0048)
                h_in = bvh_sh_o.ray_cast(ctr_h + rd_h * 0.015, rd_h, 0.25)[0]
                if h_in is not None:
                    r_lim = max(0.025, float((h_in - ctr_h).dot(rd_h)) - 0.0045)
                    if float((p_cand - ctr_h).dot(rd_h)) > r_lim:
                        p_cand = ctr_h + rd_h * r_lim
                in_extra_d[i_in] = p_cand - iv_sh.co
                iv_sh.co = p_cand
    # Final inward radial + 3D nearest-surface clamp across ALL inner lining verts -> `0` hood side-wall pinholes!
    for i_in, iv_sh in enumerate(in_verts):
        p_cur = iv_sh.co.copy()
        ctr_c = Vector((cx, cy, min(float(p_cur.z), z_neck + 0.14)))
        rv_c = Vector((float(p_cur.x) - cx, float(p_cur.y) - cy, 0.0))
        if rv_c.length > 0.03 and float(p_cur.z) > z_neck - 0.05:
            rd_c = rv_c.normalized()
            ho_c = bvh_sh_o.ray_cast(Vector((cx, cy, p_cur.z)) + rd_c * 0.40, -rd_c, 0.39)[0]
            if ho_c is not None:
                r_lim_c = max(0.025, float((ho_c - Vector((cx, cy, p_cur.z))).dot(rd_c)) - 0.0055)
                if rv_c.length > r_lim_c:
                    p_cur.x, p_cur.y = cx + rd_c.x * r_lim_c, cy + rd_c.y * r_lim_c
        loc_o, nrm_o, _, d_o = bvh_sh_o.find_nearest(p_cur[:])
        if loc_o is not None and nrm_o is not None and d_o < 0.025:
            ref_no = Vector((float(loc_o.x) - cx, float(loc_o.y) - cy, max(float(loc_o.z) - (z_neck + 0.06), -0.04)))
            if ref_no.length > 1e-4 and float(nrm_o.dot(ref_no)) < 0.0: nrm_o = -nrm_o
            if float((p_cur - loc_o).dot(nrm_o)) > -0.0045: p_cur = loc_o - nrm_o * 0.0050
        in_extra_d[i_in] += p_cur - iv_sh.co
        iv_sh.co = p_cur
    outer_b_edges = [e for e in bm_sh.edges if len(e.link_faces) == 1]
    for f_o in outer_faces:
        try:
            fi = bm_sh.faces.new(tuple(in_verts[v.index] for v in reversed(f_o.verts)))
            fi.smooth = True
            fi.material_index = f_o.material_index
            if uv_sh is not None:
                for lp_i, lp_o in zip(fi.loops, reversed(list(f_o.loops))):
                    lp_i[uv_sh].uv = (float(lp_o[uv_sh].uv.x), min(0.99, float(lp_o[uv_sh].uv.y) + 0.50))
        except ValueError:
            pass
    for e_b in outer_b_edges:
        vs_f = list(e_b.link_faces[0].verts)
        for kk in range(len(vs_f)):
            va, vb = vs_f[kk], vs_f[(kk + 1) % len(vs_f)]
            if {va, vb} == {e_b.verts[0], e_b.verts[1]}:
                try:
                    fr = bm_sh.faces.new((vb, va, in_verts[va.index], in_verts[vb.index]))
                    fr.smooth = True
                    fr.material_index = 1 if float(va.co.z) < z_neck - 0.04 else 0
                    if uv_sh is not None:
                        for lp_r in fr.loops:
                            lp_r[uv_sh].uv = (0.5, 0.75)
                except ValueError:
                    pass
                break
    bm_sh.normal_update()
    bm_sh.to_mesh(obj.data)
    bm_sh.free()
    obj.data.update()
    vg_by_nm = {vg.name: vg for vg in obj.vertex_groups}
    for i_w, wlist in enumerate(saved_vgs):
        for bnm_w, wv_w in wlist:
            vg_w = vg_by_nm.get(bnm_w) or obj.vertex_groups.new(name=bnm_w)
            vg_by_nm[bnm_w] = vg_w
            vg_w.add([n_out_v + i_w], wv_w, 'REPLACE')
    obj.shape_key_add(name='Basis', from_mix=False)
    for kname, pts_o in saved_kbs.items():
        if kname == 'Basis':
            continue
        kb_n = obj.shape_key_add(name=kname, from_mix=False)
        for i_k in range(n_out_v):
            po = pts_o[i_k]
            kb_n.data[i_k].co = po.copy()
            kb_n.data[n_out_v + i_k].co = po - outer_nrms_b[i_k] * 0.0040 + in_extra_d[i_k]
    uv_audit = garment_bake.check_contiguous_uv_charts(obj, max_islands=28, min_fill=0.45)
    if not uv_audit.get('passed', False):
        uv_audit = ah.pack_clean_non_overlapping_uvs(obj, max_islands=28)
    wool_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\refs\g05-setB\g05-setB-macro.png')
    a01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\a01-setB\a01_macro.png')
    p01_macro = Path(r'C:\dev\Art\OpenLegend-art\2026-11-29-modular-armor-sets\refs\p01-setB\p01_macro.png')
    maps = wc.bake_pbr_set_from_swatch(obj, tex_dir, 'a01_CowlCloth', base_srgb=(0.185, 0.215, 0.148), roughness=0.88, macro_path=wool_macro, macro_crop=(0.06, 0.06, 0.62), normal_gain=2.0, ao_floor=0.82, res=1024)
    maps_leather = wc.bake_pbr_set_from_swatch(obj, tex_dir, 'a01_CowlLeather', base_srgb=(0.24, 0.18, 0.145), roughness=0.64, macro_path=a01_macro, macro_crop=(0.04, 0.08, 0.36), normal_gain=1.8, ao_floor=0.76, res=512, bake_cycles_ao=False)
    wc.bake_pbr_set_from_swatch(None, tex_dir, 'a01_Brass', base_srgb=(0.64, 0.50, 0.28), roughness=0.34, metallic=0.92, macro_path=p01_macro, macro_crop=(0.04, 0.08, 0.36), normal_gain=1.2, ao_floor=0.82, res=512, bake_cycles_ao=False)
    slot_cnt_c = {i: sum(1 for p in obj.data.polygons if p.material_index == i) for i in range(len(obj.data.materials))}
    wc.export_ue5_skeletal_fbx([obj], rig, out_dir / 'SK_a01_HoodedCowl.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_hooded_cowl.blend'))
    return {
        'tris': ah.tri_count(obj),
        'materialSlots': [m.name for m in obj.data.materials],
        'slotPolyCounts': slot_cnt_c,
        'morphs': morphs,
        'uvAudit': uv_audit,
        'maps': maps,
        'mapsLeather': maps_leather,
        'fbx': (out_dir / 'SK_a01_HoodedCowl.fbx').as_posix(),
        'simFbx': (out_dir / 'SK_a01_CowlSim.fbx').as_posix(),
    }


def build_crisp_archer_brass_buckles(torso, maps_t: dict, jpos: dict, *, under_v0: int) -> int:
    """Replace melted closed baldric & pinched waist buckle lumps on `SK_a01_Cuirass` with crisp hollow 3D brass frames.

    Recesses old metallic donor blobs flush into the dark leather strap (remapping their UVs to dark leather) and
    appends two beveled hollow rectangular antique-brass buckle frames + center tongue pins rigged & morphed rigidly
    to their exact strap anchor vertices across all 9 `(M, F)` builds and dynamic poses.
    """
    bc_path, orm_path = Path(maps_t['baseColor']), Path(maps_t['orm'])
    ngl_path, ndx_path = Path(maps_t['normalGL']), Path(maps_t['normalDX'])
    if not bc_path.is_file() or not orm_path.is_file() or torso.data.uv_layers.active is None or torso.data.shape_keys is None:
        return 0
    bc, orm = am._load_rgba_noncolor(bc_path), am._load_rgba_noncolor(orm_path)
    h, w = bc.shape[:2]
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    strap_u, strap_v = am.find_dense_patch_uv(
        bc_path,
        lambda a: (a[:, :, 0] > 0.14) & (a[:, :, 0] < 0.28) & (a[:, :, 0] > a[:, :, 2] * 1.45) & (a[:, :, 1] > a[:, :, 2] * 1.12),
        fallback=(0.20, 0.20),
    )

    base_kb = torso.data.shape_keys.key_blocks['Basis']
    uvl = torso.data.uv_layers.active.data
    specs = [
        # (name, x_lo, x_hi, z_lo, z_hi, raw_tangent, half_len, half_wid, bar_w, thick, recess_m)
        ('baldric', sp_x - 0.050, sp_x + 0.068, pel_z + 0.365, pel_z + 0.495, Vector((0.82, -0.14, -0.55)), 0.026, 0.021, 0.0054, 0.0062, 0.0065),
        ('waist', sp_x - 0.048, sp_x + 0.055, pel_z + 0.015, pel_z + 0.095, Vector((1.0, 0.0, 0.0)), 0.026, 0.020, 0.0052, 0.0062, 0.0062),
    ]
    # Reserve a guaranteed-unused `12x12` texel patch in the UV gutter so brass paint NEVER bleeds onto any leather strap!
    occ = np.zeros((64, 64), dtype=bool)
    for lp_o in uvl:
        gx = min(max(int(float(lp_o.uv.x) * 63), 0), 63)
        gy = min(max(int(float(lp_o.uv.y) * 63), 0), 63)
        occ[max(gy - 1, 0):min(gy + 2, 64), max(gx - 1, 0):min(gx + 2, 64)] = True
    free_cells = np.argwhere(~occ)
    if len(free_cells):
        fy, fx = int(free_cells[0][0]), int(free_cells[0][1])
        brass_uv_box = ((fx + 0.5) / 64.0, (fy + 0.5) / 64.0)
    else:
        brass_uv_box = (0.008, 0.008)
    bu0, bv0 = brass_uv_box
    x_b0, x_b1 = max(int(bu0 * (w - 1)) - 8, 0), min(int(bu0 * (w - 1)) + 9, w)
    y_b0, y_b1 = max(int(bv0 * (h - 1)) - 8, 0), min(int(bv0 * (h - 1)) + 9, h)
    bc[y_b0:y_b1, x_b0:x_b1, :3] = (0.68, 0.52, 0.25)
    orm[y_b0:y_b1, x_b0:x_b1, 0] = 0.96
    orm[y_b0:y_b1, x_b0:x_b1, 1] = 0.28
    orm[y_b0:y_b1, x_b0:x_b1, 2] = 0.94
    for np_p in (ngl_path, ndx_path):
        if np_p.is_file():
            na = am._load_rgba_noncolor(np_p)
            na[y_b0:y_b1, x_b0:x_b1, :3] = (0.5, 0.5, 1.0)
            am._save_rgba_raw(na, np_p)

    anchors: list[tuple[Vector, Vector, Vector, Vector, int, float, float, float, float]] = []
    recess_verts: dict[int, Vector] = {}
    remap_loops: list[int] = []

    for b_name, x0, x1, z0, z1, raw_t, hl, hw, bw, thk, rec_m in specs:
        m_pts, m_nrms, m_vs = [], [], set()
        for p in torso.data.polygons:
            if any(vi >= under_v0 for vi in p.vertices):
                continue
            c = p.center
            if x0 <= float(c.x) <= x1 and z0 <= float(c.z) <= z1 and float(c.y) < sp_y - 0.11:
                us = [float(uvl[li].uv.x) for li in p.loop_indices]
                vs = [float(uvl[li].uv.y) for li in p.loop_indices]
                px, py = min(max(int(sum(us) / len(us) * (w - 1)), 0), w - 1), min(max(int(sum(vs) / len(vs) * (h - 1)), 0), h - 1)
                if float(orm[py, px, 2]) > 0.30 or (float(bc[py, px, 0]) > 0.32 and float(bc[py, px, 0]) > float(bc[py, px, 2]) * 1.60):
                    m_pts.append(c.copy())
                    m_nrms.append(p.normal.copy())
                    m_vs.update(p.vertices)
                    remap_loops.extend(p.loop_indices)
        if not m_pts:
            continue
        ctr = sum(m_pts, Vector()) / float(len(m_pts))
        if b_name == 'waist':
            ctr += Vector((0.0, -0.004, -0.007))
        nrm = (sum(m_nrms, Vector()) / float(len(m_nrms))).normalized()
        if float(nrm.y) > -0.25 or b_name == 'waist':
            nrm = Vector((float(nrm.x) * 0.25, -0.96, 0.14 if b_name == 'waist' else float(nrm.z) * 0.4)).normalized()
        u_ax = (raw_t - nrm * float(raw_t.dot(nrm))).normalized()
        v_ax = nrm.cross(u_ax).normalized()
        anc_vi = min(m_vs, key=lambda vi: (base_kb.data[vi].co - ctr).length)
        for vi in m_vs:
            recess_verts[vi] = -nrm * rec_m
        anchors.append((ctr - nrm * (rec_m * 0.35), u_ax, v_ax, nrm, anc_vi, hl, hw, bw, thk))

    if not anchors or brass_uv_box is None:
        return 0
    for li in remap_loops:
        uvl[li].uv = (strap_u, strap_v)
    for vi, dv in recess_verts.items():
        for kb in torso.data.shape_keys.key_blocks:
            kb.data[vi].co += dv
        torso.data.vertices[vi].co = base_kb.data[vi].co.copy()
    # Eliminate bright orange/gold bake-bleed halo around the waist/baldric buckles AND recolor crumpled grey waist-belt lump
    # to rich matte dark-walnut saddle leather (keeping our clean `(bu0, bv0)` 3D brass gutter swatch 100% untouched!).
    import ue5_archer_polish as ap_b
    belt_halo_polys = [
        p for p in torso.data.polygons
        if all(vi < under_v0 for vi in p.vertices)
        and float(p.center.y) < sp_y - 0.05
        and (
            (abs(float(p.center.x) - sp_x) < 0.155 and (pel_z - 0.025) < float(p.center.z) < (pel_z + 0.115))
            or (abs(float(p.center.x) - sp_x) < 0.085 and (pel_z + 0.35) < float(p.center.z) < (pel_z + 0.56))
        )
    ]
    if belt_halo_polys:
        bh_mask = ap_b._rasterize_tri_mask(belt_halo_polys, uvl, w, h, pad_px=3)
        bh_mask[y_b0:y_b1, x_b0:x_b1] = False
        lum_bh = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        # Clean glowing orange/gold bake-bleed halo (`bc[0] > 0.22 & bc[0] > bc[2]*1.42` or `metallic > 0.18`) + dark cool-grey belt knot!
        is_halo = bh_mask & (
            (orm[:, :, 2] > 0.18)
            | ((bc[:, :, 0] > 0.22) & (bc[:, :, 0] > bc[:, :, 2] * 1.42))
            | ((bc[:, :, 0] - bc[:, :, 2]) < 0.058)
        )
        if np.any(is_halo):
            rel_bh = np.clip(lum_bh[is_halo] / 0.20, 0.55, 1.12) ** 0.65
            bc[is_halo, 0] = np.clip(rel_bh * 0.185, 0.075, 0.25)
            bc[is_halo, 1] = np.clip(rel_bh * 0.118, 0.048, 0.17)
            bc[is_halo, 2] = np.clip(rel_bh * 0.088, 0.036, 0.13)
            orm[is_halo, 1] = np.clip(orm[is_halo, 1], 0.54, 0.70)
            orm[is_halo, 2] = 0.0
    am._save_rgba_raw(bc, bc_path)
    am._save_rgba_raw(orm, orm_path)

    # Save existing shape-key coords & weights before appending crisp hollow 3D buckle frames + pins
    n_orig = len(torso.data.vertices)
    saved_kbs = {kb.name: [pt.co.copy() for pt in kb.data] for kb in torso.data.shape_keys.key_blocks}
    saved_vgs = [[(torso.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in torso.data.vertices]
    torso.shape_key_clear()

    bm = bmesh.new()
    bm.from_mesh(torso.data)
    uv_bm = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    bu, bv = brass_uv_box
    new_v_anchors: list[tuple[int, Vector]] = []

    def _add_beveled_bar(c_w: Vector, u_a: Vector, v_a: Vector, n_a: Vector, du: float, dv: float, dn: float, anc_i: int) -> None:
        v0 = len(bm.verts)
        b_edges = []
        # 8 corners of solid rectangular bar -> bevel 1.2 mm for crisp metallic specular edge catch!
        loc_pts = [
            (su * du, sv * dv, sn * dn)
            for sn in (-0.35, 1.0)
            for sv in (-1.0, 1.0)
            for su in (-1.0, 1.0)
        ]
        vs_b = [bm.verts.new(c_w + u_a * lu + v_a * lv + n_a * ln) for lu, lv, ln in loc_pts]
        quads = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        f_new = []
        for q in quads:
            fq = bm.faces.new(tuple(vs_b[k] for k in q))
            fq.material_index, fq.smooth = 0, False
            f_new.append(fq)
        b_edges = list({e for f in f_new for e in f.edges})
        res_bev = bmesh.ops.bevel(bm, geom=b_edges, offset=0.0012, segments=1, affect='EDGES', clamp_overlap=True)
        for f in (set(f_new) | set(res_bev.get('faces', []))):
            if not f.is_valid:
                continue
            f.material_index, f.smooth = 0, False
            for lp in f.loops:
                lp[uv_bm].uv = (bu, bv)
        bm.verts.ensure_lookup_table()
        for _ in range(len(bm.verts) - v0):
            new_v_anchors.append((anc_i, n_a))

    for idx_a, (ctr, u_a, v_a, n_a, anc_vi, hl, hw, bw, thk) in enumerate(anchors):
        # 4 outer bars forming a genuinely hollow rectangular buckle frame + center tongue prong
        _add_beveled_bar(ctr + v_a * (hw - 0.5 * bw), u_a, v_a, n_a, hl, 0.5 * bw, thk, anc_vi)
        _add_beveled_bar(ctr - v_a * (hw - 0.5 * bw), u_a, v_a, n_a, hl, 0.5 * bw, thk, anc_vi)
        _add_beveled_bar(ctr + u_a * (hl - 0.5 * bw), u_a, v_a, n_a, 0.5 * bw, hw - bw, thk, anc_vi)
        _add_beveled_bar(ctr - u_a * (hl - 0.5 * bw), u_a, v_a, n_a, 0.5 * bw, hw - bw, thk, anc_vi)
        _add_beveled_bar(ctr + u_a * (0.05 * hl), u_a, v_a, n_a, hl - 0.6 * bw, 0.0019, thk * 0.72, anc_vi)
        # Add `ref_seta.png`'s flat vertical hanging dark-brown leather belt tongue + keeper loop immediately to viewer's right (`+u_a`) of waist buckle!
        if float(ctr.z) < pel_z + 0.15:
            # Ensure horizontal `+u_a` points toward `+X` (viewer's right) and `+v_a` points upward (`+Z`)
            u_r = u_a if float(u_a.x) >= 0.0 else -u_a
            v_u = v_a if float(v_a.z) >= 0.0 else -v_a
            # Keeper loop + crisp flat hanging belt tongue (`~2.2 cm` wide x `~8.8 cm` long) mapped to clean dark-walnut leather UV `(strap_u, strap_v)`!
            for c_st, du_s, dv_s, dn_s in (
                (ctr + u_r * (hl + 0.017) + n_a * 0.0035, 0.0060, hw * 0.96, 0.0030),
                (ctr + u_r * (hl + 0.020) - v_u * 0.044 + n_a * 0.0052, 0.0112, 0.045, 0.0022),
            ):
                v0_s = len(bm.verts)
                _add_beveled_bar(c_st, u_r, v_u, n_a, du_s, dv_s, dn_s, anc_vi)
                bm.verts.ensure_lookup_table()
                st_vs = set(range(v0_s, len(bm.verts)))
                for f_st in bm.faces:
                    if all(v.index in st_vs for v in f_st.verts):
                        f_st.smooth = True
                        for lp_st in f_st.loops:
                            lp_st[uv_bm].uv = (strap_u, strap_v)

    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.normal_update()
    bm.to_mesh(torso.data)
    bm.free()
    torso.data.update()

    # Restore exact weights (buckles copy their anchor vertex rigidly!) + all 9 `(M, F)` shape keys rigidly!
    vg_map = {vg.name: vg for vg in torso.vertex_groups}
    for j_off, (anc_i, _) in enumerate(new_v_anchors):
        vi_new = n_orig + j_off
        for bnm, wv in saved_vgs[anc_i]:
            vg = vg_map.get(bnm) or torso.vertex_groups.new(name=bnm)
            vg_map[bnm] = vg
            vg.add([vi_new], wv, 'REPLACE')
    torso.shape_key_add(name='Basis', from_mix=False)
    b0_orig = saved_kbs['Basis']
    for kname, pts_k in saved_kbs.items():
        if kname == 'Basis':
            continue
        kb_n = torso.shape_key_add(name=kname, from_mix=False)
        for i_o in range(n_orig):
            kb_n.data[i_o].co = pts_k[i_o].copy()
        extra_n = 0.0035 if 'F100' in kname else (0.0018 if 'F050' in kname else 0.0)
        for j_off, (anc_i, n_a) in enumerate(new_v_anchors):
            vi_new = n_orig + j_off
            d_anc = pts_k[anc_i] - b0_orig[anc_i]
            kb_n.data[vi_new].co = torso.data.vertices[vi_new].co + d_anc + n_a * extra_n
    torso.data.update()
    return len(anchors)
