#!/usr/bin/env python3
"""Production UE 5.8 Wayfarer Wardrobe (`g01`-`g05`) built from approved `ue5-v1` & `v2` tailored sources.

Invariants (`SK_HumanMale_Body_LOD0.fbx` 203.38 cm native rest space, 8-influence UE5 skinning,
`use_tspace=True`, contiguous distortion-free UVs, Mutable Clip Proxies, USD+FBX ChaosCloth `g05`):
  - `g01` (`SK_g01_LinenTunic`): intact `ue5-v1/gate2/g01_linen_tunic` (folded cuffs, mitered side vents, 3D collar,
    open keyhole V-slit, antique brass open-bore eyelets, and waxed leather over/under X-laces) + untouched 2K maps.
  - `g02` (`SK_g02_ScoutVest`): intact `ue5-v1/gate2/g02_scout_vest` (3D 45-deg diamond quilting pillows in bare clay,
    topological rolled walnut leather bindings, brass side buckles, and leather laces/straps) + untouched 2K maps.
  - `g03` (`SK_g03_Trousers`): intact `v2/g03` (`untucked` + `tucked` topology-shared morph) + native flat-panel UVs
    and authentic dark walnut-charcoal herringbone twill (healed of square dashed knee boxes).
  - `g04` (`SK_g04_ScoutBoots`): sleek `v2/g04` riding boots (`compress_calf_boot: 1.0`, zero clown-shoe toe bloat,
    zero flat color-wipe) preserving burnished chestnut-mahogany leather, stitched seams, welt, and brass ankle buckle.
  - `g05` (`SK_g05_CloakSim` / `SK_g05_CloakRender`): intact `v2/g05` mantle, lowered hood, and brass ring-pin clasp
    with native 5-island `0.936`-fill UVs, forest-green brushed wool maps, and smooth `over_plate` drape.
  - Also exports `Anim_RelaxedStand_SetA.fbx` (`21°` lowered arms from `pose-rig-calibration.json`) for 1:1 Set-A poses.
"""
from __future__ import annotations

import argparse, json, math, sys
from pathlib import Path
import bmesh, bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
for _p in (str(ART_DIR.parent), str(ART_DIR), str(ART_DIR / 'person_transfer')):
    if _p not in sys.path: sys.path.insert(0, _p)

from runtime_env import assert_not_forbidden_source, load_wardrobe_manifest, sha256_file  # noqa: E402
import garment_bake, garment_body, ue5_donor_upgrade as du, ue5_rig_hygiene as rh, ue5_wardrobe_core as wc, ue5_wardrobe_templates as wt, ue5_wayfarer_maps as wm  # noqa: E402


def _outward_shell_copy(src_obj, cx: float, cy: float, max_abs_x: float | None = None):
    """Copy `src_obj` keeping ONLY radially outward-facing triangles (prevents inner lip/tube backfaces pulling outer cloth in!)."""
    cp = src_obj.copy(); cp.data = src_obj.data.copy(); cp.shape_key_clear(); bpy.context.collection.objects.link(cp)
    bm = bmesh.new(); bm.from_mesh(cp.data); bm.normal_update()
    drop = []
    for f in bm.faces:
        fc = f.calc_center_median()
        rad = Vector((fc.x - cx, fc.y - cy, 0.25 * max(fc.z - 1.55, 0.0)))
        if (max_abs_x is not None and abs(fc.x - cx) > max_abs_x) or (rad.length > 1e-4 and float(f.normal.dot(rad.normalized())) < 0.12):
            drop.append(f)
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.to_mesh(cp.data); cp.data.update()
    bm.free()
    return cp


def build_g01_and_g02(body_fbx: Path, out_dir: Path, head_fbx: Path | None = None) -> dict:
    """Build `SK_g01_LinenTunic` & `SK_g02_ScoutVest` directly from intact `ue5-v1` Gate 1/2 masters."""
    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {}

    maps_1 = wm.copy_untouched_gate1_maps(wm.UE5_V1_GATE1 / 'g01_linen_tunic', 'g01_linen_tunic', tex_dir, 'g01', dye_mode='full')
    maps_2 = wm.copy_untouched_gate1_maps(wm.UE5_V1_GATE1 / 'g02_scout_vest', 'g02_scout_vest', tex_dir, 'g02', dye_mode='g02_wool_only')
    brass_maps = {
        'baseColor': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_BaseColor.png'),
        'orm': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_ORM.png'),
    }

    # 1) SK_g01_LinenTunic
    bpy.ops.wm.read_factory_settings(use_empty=True)
    h_fbx = head_fbx if (head_fbx and head_fbx.is_file()) else body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=h_fbx if h_fbx.is_file() else None, compression_weights={'compress_under_briefs': 0.0},
    )
    objs_1 = wm.load_blend_objs(wm.UE5_V1_GATE2 / 'g01_linen_tunic' / 'g01_linen_tunic-fit.blend', ('g01_linen_tunic', 'g01_linen_tunic_hardware'))
    g01, hw_1 = objs_1['g01_linen_tunic'], objs_1['g01_linen_tunic_hardware']
    g01.name = 'SK_g01_LinenTunic'
    # Smoothly settle anterior axilla/inner-bicep ease (`|X| ~ ua..ua+8.5 cm`, `Y < ua.y`) toward `b_posed + 2.5 mm`
    # AND relax the lower A-line hem flare into Set-A's straight-hanging woven linen tunic (`|X| <= 0.186 m`, 0 mini-dress cone!)
    ua_l0 = jpos['upperarm_l']; sp_x0, sp_y0, pel_z0 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z); ua_sp0 = abs(float(ua_l0.x) - sp_x0)
    bvh_b0 = BVHTree.FromPolygons([v.co[:] for v in b_posed.data.vertices], [list(p.vertices) for p in b_posed.data.polygons])
    for v_ax in g01.data.vertices:
        ax_d = abs(v_ax.co.x - sp_x0)
        if (ua_sp0 - 0.025) < ax_d < (ua_sp0 + 0.095) and v_ax.co.y < float(ua_l0.y) + 0.015 and (float(ua_l0.z) - 0.22) < v_ax.co.z < (float(ua_l0.z) + 0.02):
            wx_a = math.sin(math.pi * min(max((ax_d - (ua_sp0 - 0.025)) / 0.120, 0.0), 1.0))
            wz_a = math.sin(math.pi * min(max((v_ax.co.z - (float(ua_l0.z) - 0.22)) / 0.240, 0.0), 1.0))
            loc_a, nrm_a, _, _ = bvh_b0.find_nearest(v_ax.co[:])
            if loc_a is not None and nrm_a is not None:
                v_ax.co = v_ax.co.lerp(loc_a + nrm_a * 0.0028, 0.72 * wx_a * wz_a)
        elif v_ax.co.z < pel_z0 + 0.095 and ax_d < 0.28:
            # Relax stiff A-line lampshade flare into Set-A's straight-hanging woven linen tunic (`|X| <= 0.180 m` at hem!)
            wh_s = min(max((pel_z0 + 0.095 - v_ax.co.z) / 0.18, 0.0), 1.0)
            wh_sm = wh_s * wh_s * (3.0 - 2.0 * wh_s)
            x_cap = 0.172 + 0.008 * wh_sm
            if ax_d > x_cap:
                ax_new = x_cap + 0.22 * (ax_d - x_cap)
                v_ax.co.x = sp_x0 + math.copysign(ax_d * (1.0 - wh_sm) + ax_new * wh_sm, v_ax.co.x - sp_x0)
            dy_s = v_ax.co.y - sp_y0
            y_cap = 0.130 if dy_s > 0.0 else 0.154
            if abs(dy_s) > y_cap:
                dy_new = y_cap + 0.30 * (abs(dy_s) - y_cap)
                v_ax.co.y = sp_y0 + math.copysign(abs(dy_s) * (1.0 - wh_sm) + dy_new * wh_sm, dy_s)
            v_ax.co.z -= 0.034 * wh_s
    g01.data.update()
    du.clear_mesh_outside_surface(g01, b_posed, min_clearance_m=0.0085, max_search_m=0.055, smooth_iters=3)
    saved_arm0 = {v.index: v.co.copy() for v in g01.data.vertices if abs(v.co.x - sp_x0) > 0.28}
    du.clear_mesh_outside_surface(g01, b_posed, min_clearance_m=0.0245, max_search_m=0.065, smooth_iters=3, z_bounds=(0.0, pel_z0 + 0.12))
    for vi_a0, co_a0 in saved_arm0.items(): g01.data.vertices[vi_a0].co = co_a0
    g01.data.update()
    wm.shape_g01_collar_and_drape(g01, b_posed, jpos, head_obj=head_obj)
    import ue5_hand_collar_ops as hco_w1
    # Preserve `G01_SRC`'s intact native hemmed cuffs (ZERO outer cuff face deletion -> ZERO triangular wrist cutouts!)

    m_lin, m_brs, m_lth = wm.fresh_mat('MI_g01_Linen'), wm.fresh_mat('MI_Wayfarer_Brass'), wm.fresh_mat('MI_g02_LeatherTrim')
    wm.wire_cycles_preview_mat(m_lin, maps_1)
    wm.wire_cycles_preview_mat(m_brs, brass_maps, metallic_override=0.92)
    wm.wire_cycles_preview_mat(m_lth, maps_2, rough_scale=0.85)
    g01.data.materials.clear()
    for m in (m_lin, m_brs, m_lth):
        g01.data.materials.append(m)
    for p in g01.data.polygons:
        p.material_index, p.use_smooth = 0, True

    # Separate `hw_1` into Slot 1 (antique brass eyelets) and Slot 2 (waxed leather cord mapped to walnut strip)
    hw_mat_names = [m.name.lower() if m else '' for m in hw_1.data.materials]
    wm.pack_hw_uvs_into_box(hw_1, (0.14, 0.82, 0.86, 0.93))
    poly_slots_hw1 = [
        2 if ('leather' in hw_mat_names[min(p.material_index, len(hw_mat_names) - 1)] or 'cord' in hw_mat_names[min(p.material_index, len(hw_mat_names) - 1)]) else 1
        for p in hw_1.data.polygons
    ]
    hw_1.data.materials.clear()
    for m in (m_lin, m_brs, m_lth):
        hw_1.data.materials.append(m)
    for p, si in zip(hw_1.data.polygons, poly_slots_hw1):
        p.material_index, p.use_smooth = si, True
    # Tuck `hw_1` front keyhole cord flush onto linen (`+4 mm` in `+Y`) so no stray diagonal strap juts across `g02` top lacing!
    for v_h1 in hw_1.data.vertices:
        if abs(float(v_h1.co.x) - float(jpos['pelvis'].x)) < 0.045: v_h1.co.y += 0.0045
    hw_1.data.update()
    bpy.ops.object.select_all(action='DESELECT')
    hw_1.select_set(True); g01.select_set(True); bpy.context.view_layer.objects.active = g01
    bpy.ops.object.join()

    uv_1 = garment_bake.check_contiguous_uv_charts(g01, per_material_slot=True, max_islands_by_slot={0: 12, 1: 32, 2: 32}, min_fill_by_slot={0: 0.45, 1: 0.0, 2: 0.0})
    wc.skin_ue5_garment(g01, b_posed, rig, jpos, mode='sleeved_torso', smooth_iters=6)
    # Keep torso chest/back across the entire `g02` vest shoulder/armhole overlap (`|X| < ua_span1 + 0.024`) strictly
    # bound to spine/clavicle in 100% lockstep with `g02` (`sleeveless_torso`) so `21°` AND `150°` overhead NEVER poke `g01`!
    ua_span1 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    arm_ids1 = {vg.index for vg in g01.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
    vg_sp5_1 = g01.vertex_groups.get('spine_05') or g01.vertex_groups.new(name='spine_05')
    sp_x1, sp_y1, nk_z1, pel_z1 = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    for v_lk in g01.data.vertices:
        ax_x = abs(v_lk.co.x - sp_x1)
        if ax_x < ua_span1 + 0.024:
            keep_arm_f = min(max((ax_x - (ua_span1 + 0.004)) / 0.020, 0.0), 1.0)
            w_pairs = []
            for g in v_lk.groups:
                wn = g.weight * keep_arm_f if g.group in arm_ids1 else g.weight
                if wn > 1e-5:
                    w_pairs.append((g.group, wn))
            tot_w = sum(w for _, w in w_pairs)
            for g in list(v_lk.groups):
                g01.vertex_groups[g.group].remove([v_lk.index])
            if tot_w > 1e-5:
                for gi, wn in w_pairs:
                    g01.vertex_groups[gi].add([v_lk.index], wn / tot_w, 'REPLACE')
            else:
                vg_sp5_1.add([v_lk.index], 1.0, 'REPLACE')
    rh.boost_tunic_skirt_thigh_weights(g01, jpos)
    # Strip 100% of thigh/pelvis/spine/calf weights from sleeves (`|x| > 0.25`) so lowered/raised arms NEVER drag wrist cuffs into forearm skin!
    bad_sl_ids = {vg.index for vg in g01.vertex_groups if vg.name.lower().startswith(('thigh', 'pelvis', 'spine', 'calf', 'foot'))}
    for v_sl in g01.data.vertices:
        if abs(v_sl.co.x - sp_x1) > 0.25:
            wp_s = [(g.group, float(g.weight)) for g in v_sl.groups if g.group not in bad_sl_ids and g.weight > 1e-5]
            tw_s = sum(w for _, w in wp_s)
            if tw_s > 1e-5 and len(wp_s) < len(v_sl.groups):
                for g in list(v_sl.groups): g01.vertex_groups[g.group].remove([v_sl.index])
                for gi, wn in wp_s: g01.vertex_groups[gi].add([v_sl.index], wn / tw_s, 'REPLACE')
    import ue5_armor_helpers as ah
    import ue5_armor_maps as am1
    # Keep `g01-tailored.blend`'s native hemmed Set-A crew neck & keyhole (`z=1.71..1.76`, `|x|<=8 cm`) — ZERO pasted collar wings or choker bar!
    rh.fold_unposed_helper_weights(g01, rig, mid_x=sp_x1)
    m_1 = wc.transfer_multibuild_morphs_from_body(
        g01, b_master, clearance_m=0.0105, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 0.0, 'compress_under_briefs': 0.0},
    )
    wm.apply_g01_f100_gravity_belly_drape(g01, jpos)
    cw_g01 = {'compress_waist_belt': 0.5, 'compress_cuff_wrist': 0.0, 'compress_under_briefs': 0.0}
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0062, compression_weights=cw_g01, include_basis=True)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0340, compression_weights=cw_g01, include_basis=True, z_bounds=(0.0, pel_z1 + 0.14), max_abs_x=0.30)
    am1.enforce_all_build_head_clearance(g01, head_obj, min_clearance_m=0.0085, z_min=nk_z1 - 0.14)
    hco_w1.clear_forearm_cuffs_all_builds(g01, b_master, jpos, cuff_lip_v0=0, cuff_lip_v1=0, min_clr=0.0095)
    rh.seal_g01_wrist_cuffs_and_m000_collar(g01, b_master, jpos)
    g01.data.update()
    sk_tb1 = g01.shape_key_add(name='tucked_under_bracers', from_mix=False)
    for iv1, v1 in enumerate(g01.data.vertices):
        p1 = v1.co.copy(); sd1 = 'l' if p1.x >= sp_x1 else 'r'; la1, ha1 = jpos[f'lowerarm_{sd1}'], jpos[f'hand_{sd1}']
        ax1 = ha1 - la1; sl1 = max(float(ax1.length), 1e-4); u1 = float((p1 - la1).dot(ax1) / (sl1 * sl1))
        if 0.04 < u1 < 1.25:
            c1 = la1 + ax1 * min(max(u1, 0.0), 1.0); r1 = p1 - c1
            if 0.014 < r1.length < 0.130:
                wt1 = min(max((u1 - 0.04) / 0.16, 0.0), 1.0)
                p1 = c1 + r1.normalized() * (r1.length * (1.0 - wt1) + min(r1.length, 0.014 + 0.004 * (1.0 - min(u1, 1.0))) * wt1)
        sk_tb1.data[iv1].co = p1
    m_1.append('tucked_under_bracers')

    # `over_plate` morph on `g01`: tucks upper-arm/elbow linen (`u_la <= 0.18`, seamlessly handing off to `tucked_under_bracers`
    # on the forearm so `over_plate=1 + tucked_under_bracers=1` NEVER double-tucks or inverts wrists!) + tucks lower torso skirt!
    bvh_bp1 = BVHTree.FromPolygons([v.co[:] for v in b_posed.data.vertices], [list(p.vertices) for p in b_posed.data.polygons])
    sk_op1 = g01.shape_key_add(name='over_plate', from_mix=False)
    for iv1, v1 in enumerate(g01.data.vertices):
        p0_1 = v1.co.copy()
        p1 = p0_1.copy()
        ax_x1 = abs(p0_1.x - sp_x1)
        if ax_x1 > ua_span1 + 0.012 and (p0_1.z > pel_z1 + 0.08 or ax_x1 > 0.26):
            sd_p = 'l' if p0_1.x >= sp_x1 else 'r'
            ua_p, la_p, ha_p = jpos[f'upperarm_{sd_p}'], jpos[f'lowerarm_{sd_p}'], jpos[f'hand_{sd_p}']
            s2_v = ha_p - la_p
            u_la = float((p0_1 - la_p).dot(s2_v) / max(s2_v.length_squared, 1e-6))
            w_fore = 1.0 - min(max((u_la - 0.02) / 0.14, 0.0), 1.0)
            ws_p = min(max((ax_x1 - (ua_span1 + 0.012)) / 0.030, 0.0), 1.0) * w_fore
            if ws_p > 1e-4:
                s1_v = la_p - ua_p; t1 = min(max(float((p0_1 - ua_p).dot(s1_v) / max(s1_v.length_squared, 1e-6)), 0.0), 1.0); c_ua = ua_p + s1_v * t1
                t2 = min(max(u_la, 0.0), 1.0); c_la = la_p + s2_v * t2
                c_arm = c_ua if (p0_1 - c_ua).length <= (p0_1 - c_la).length else c_la
                r_arm = p0_1 - c_arm
                if r_arm.length > 0.014:
                    p1 = p0_1.lerp(c_arm + r_arm.normalized() * 0.014, ws_p)
        elif p0_1.z < nk_z1 - 0.14:
            wk_p = min(max((nk_z1 - 0.14 - p0_1.z) / 0.045, 0.0), 1.0)
            if p0_1.z < pel_z1 + 0.135:
                w_hem = min(max((pel_z1 + 0.135 - p0_1.z) / 0.125, 0.0), 1.0)
                p1.z = p0_1.z * (1.0 - w_hem) + max(p0_1.z, pel_z1 + 0.118) * w_hem
            rad_w = Vector((p0_1.x - sp_x1, p0_1.y - sp_y1, 0.0))
            if rad_w.length > 0.025:
                loc_w = bvh_bp1.find_nearest(Vector((p0_1.x, p0_1.y, p1.z))[:])[0]
                if loc_w is not None:
                    r_loc = Vector((loc_w.x - sp_x1, loc_w.y - sp_y1, 0.0))
                    r_cap_w = max(0.026, min(r_loc.length, 0.056) - 0.016)
                    rn_w = rad_w.normalized()
                    p1.x = p0_1.x * (1.0 - wk_p) + (sp_x1 + rn_w.x * r_cap_w) * wk_p
                    p1.y = p0_1.y * (1.0 - wk_p) + (sp_y1 + rn_w.y * min(r_loc.length - 0.016, 0.052)) * wk_p
        elif p0_1.z >= nk_z1 - 0.14 and ax_x1 < 0.21:
            # Drop `_g01_linen_collar` strictly BELOW & INSIDE `SK_p01_TorsoPlate` breastplate rim (`0` stray white triangles on `MIX`!)
            rad_c = Vector((p0_1.x - sp_x1, p0_1.y - sp_y1, 0.0))
            if rad_c.length > 0.02: p1 -= rad_c.normalized() * 0.024
            p1.z = min(p1.z - 0.045, nk_z1 - 0.135)
        sk_op1.data[iv1].co = p1
    m_1.append('over_plate')
    cp_1 = wm.build_wayfarer_clip_proxy(g01, b_posed, jpos, kind='g01', rim_inset_m=0.014, name='SM_g01_ClipProxy')
    wc.export_ue5_static_fbx(cp_1, out_dir / 'SM_g01_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g01], rig, out_dir / 'SK_g01_LinenTunic.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g01_linen_tunic.blend'))
    receipt['g01'] = {'tris': wm.tri_count(g01), 'materialSlots': [m.name for m in g01.data.materials], 'morphs': m_1, 'uvAudit': uv_1, 'maps': maps_1, 'fbx': (out_dir / 'SK_g01_LinenTunic.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g01_ClipProxy.fbx').as_posix()}

    # 2) SK_g02_ScoutVest (topological UV split: Slot 0 QuiltedWool `V<=0.75`, Slot 1 LeatherTrim `V>0.75` + laces/straps, Slot 2 Brass)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, _ = garment_body.load_ue5_master_body(
        body_fbx, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0, 'compress_under_briefs': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    objs_2 = wm.load_blend_objs(wm.UE5_V1_GATE2 / 'g02_scout_vest' / 'g02_scout_vest-fit.blend', ('g02_scout_vest', 'g02_scout_vest_hardware'))
    g02, hw_2 = objs_2['g02_scout_vest'], objs_2['g02_scout_vest_hardware']
    g02.name = 'SK_g02_ScoutVest'

    # Clear vest cleanly over `SK_g01_LinenTunic` with `smooth_iters=0` so 100% of 3D 45° quilting relief stays razor-sharp in bare clay!
    g01_out = _outward_shell_copy(host_g01, float(jpos['pelvis'].x), float(jpos['spine_03'].y), max_abs_x=0.220)
    du.clear_mesh_outside_surface(g02, g01_out, min_clearance_m=0.0065, max_search_m=0.055, smooth_iters=0)
    bpy.data.objects.remove(g01_out, do_unlink=True)
    # Also clear `g02` front armholes over `21°`-lowered `SK_g01_LinenTunic` (`|X| <= 0.212 m`) with `smooth_iters=0`!
    g01_p21 = host_g01.copy(); g01_p21.data = host_g01.data.copy(); bpy.context.collection.objects.link(g01_p21)
    g01_p21.parent = rig; g01_p21.matrix_parent_inverse = rig.matrix_world.inverted()
    g01_p21.modifiers.new('Arm21', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    mw_inv2 = rig.matrix_world.inverted()
    for bn2, dy2 in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        pb2 = rig.pose.bones.get(bn2)
        if pb2 is not None:
            rw2 = rig.matrix_world @ pb2.bone.matrix_local
            pb2.matrix = mw_inv2 @ (wm.Matrix.Translation(rw2.translation) @ (wm.Matrix.Rotation(math.radians(dy2), 3, 'Y') @ rw2.to_3x3()).to_4x4())
    bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
    ev21 = g01_p21.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me21 = bpy.data.meshes.new_from_object(ev21); me21.transform(g01_p21.matrix_world)
    o21 = bpy.data.objects.new('_g01_posed21', me21); bpy.context.collection.objects.link(o21)
    o21_out = _outward_shell_copy(o21, float(jpos['pelvis'].x), float(jpos['spine_03'].y), max_abs_x=0.212)
    du.clear_mesh_outside_surface(
        g02,
        o21_out,
        min_clearance_m=0.0050,
        max_search_m=0.040,
        smooth_iters=0,
        z_bounds=(float(jpos['upperarm_l'].z) - 0.16, float(jpos['neck_01'].z) + 0.04),
    )
    for pb2 in rig.pose.bones:
        pb2.matrix_basis.identity()
    bpy.context.view_layer.update()
    for tmp_o in (g01_p21, o21, o21_out):
        bpy.data.objects.remove(tmp_o, do_unlink=True)

    m_wool, m_trim, m_brs2 = wm.fresh_mat('MI_g02_QuiltedWool'), wm.fresh_mat('MI_g02_LeatherTrim'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_wool, maps_2)
    wm.wire_cycles_preview_mat(m_trim, maps_2, rough_scale=0.85)
    wm.wire_cycles_preview_mat(m_brs2, brass_maps, metallic_override=0.92)
    g02.data.materials.clear()
    for m in (m_wool, m_trim, m_brs2):
        g02.data.materials.append(m)
    uvd_2 = g02.data.uv_layers['UVMap'].data
    for p in g02.data.polygons:
        mean_v = sum(float(uvd_2[li].uv.y) for li in p.loop_indices) / float(len(p.loop_indices))
        p.material_index = 1 if mean_v > 0.75 else 0
        p.use_smooth = True

    # Open `g02` center placket gap across full torso & remove bottom center leather hem-bridge (`0` inverted-T bar in Clay & 1:1!)
    sp_x2, sp_y2, pel_z2, nk_z2 = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['pelvis'].z), float(jpos['neck_01'].z)
    for vp2 in g02.data.vertices:
        ax2 = abs(vp2.co.x - sp_x2)
        if vp2.co.y < sp_y2 - 0.04 and (pel_z2 - 0.04) < vp2.co.z < (nk_z2 - 0.03) and 0.0002 < ax2 < 0.052:
            wp_x = (1.0 - ax2 / 0.052) ** 1.25
            vp2.co.x += math.copysign(0.0018 * wp_x, vp2.co.x - sp_x2)
    bm_pl2 = bmesh.new(); bm_pl2.from_mesh(g02.data)
    br_f2 = [f for f in bm_pl2.faces if f.calc_center_median().y < sp_y2 - 0.04 and abs(f.calc_center_median().x - sp_x2) < 0.013 and f.calc_center_median().z < nk_z2 - 0.04]
    if br_f2 and len(br_f2) < len(bm_pl2.faces) - 100:
        bmesh.ops.delete(bm_pl2, geom=br_f2, context='FACES')
        bmesh.ops.delete(bm_pl2, geom=[v for v in bm_pl2.verts if not v.link_faces], context='VERTS')
    bm_pl2.normal_update(); bm_pl2.to_mesh(g02.data); bm_pl2.free(); g02.data.update()
    wm.fair_collar_rim(g02, nk_z2 - 0.025, iters=8)

    # Drop ONLY the 10-vertex lateral belly cord dashes from `hw_2` (`preserving ALL 6 pairs of 72-vert brass eyelets!`)
    # and duplicate the lowest 18-vert X-lace pair `-6.6 cm` down so all 6 eyelet pairs are laced top-to-bottom!
    bm_hw2 = bmesh.new(); bm_hw2.from_mesh(hw_2.data)
    comps_hw2 = wm.vert_components(bm_hw2)
    drop_hw2 = [f for comp in comps_hw2 if len(comp) == 10 for v in comp for f in v.link_faces]
    low_laces = [comp for comp in comps_hw2 if len(comp) == 18 and min(v.co.z for v in comp) < pel_z2 + 0.36]
    if low_laces:
        lace_geom = list({g for comp in low_laces for v in comp for g in (v, *v.link_edges, *v.link_faces)})
        dup_l = bmesh.ops.duplicate(bm_hw2, geom=lace_geom)['geom']
        for dv in (g for g in dup_l if isinstance(g, bmesh.types.BMVert)):
            dv.co += Vector((0.0, -0.0015, -0.066))
    if drop_hw2:
        bmesh.ops.delete(bm_hw2, geom=list({f for f in drop_hw2}), context='FACES')
        if (lv_h2 := [v for v in bm_hw2.verts if not v.link_faces]):
            bmesh.ops.delete(bm_hw2, geom=lv_h2, context='VERTS')
    bm_hw2.to_mesh(hw_2.data); hw_2.data.update(); bm_hw2.free()

    hw2_names = [m.name.lower() if m else '' for m in hw_2.data.materials]
    wm.pack_hw_uvs_into_box(hw_2, (0.14, 0.82, 0.86, 0.93))
    poly_slots_hw2 = [1 if 'leather' in hw2_names[min(p.material_index, len(hw2_names) - 1)] else 2 for p in hw_2.data.polygons]
    hw_2.data.materials.clear()
    for m in (m_wool, m_trim, m_brs2):
        hw_2.data.materials.append(m)
    for p, si in zip(hw_2.data.polygons, poly_slots_hw2):
        p.material_index, p.use_smooth = si, True
    # Seat `hw_2` side waist cinch straps & buckles cleanly OUTSIDE `g02` quilting + add walnut leather modesty tongue behind lower X-laces!
    import ue5_armor_helpers as _ah_g2; _ah_g2.add_g02_placket_modesty_tongue(g02, host_g01, jpos)
    du.clear_mesh_outside_surface(hw_2, g02, min_clearance_m=0.0040, max_search_m=0.045, smooth_iters=0, z_bounds=(pel_z2 - 0.08, pel_z2 + 0.22))
    hw2_v0 = len(g02.data.vertices)
    bpy.ops.object.select_all(action='DESELECT')
    hw_2.select_set(True); g02.select_set(True); bpy.context.view_layer.objects.active = g02
    bpy.ops.object.join()

    # Post-join front/back Y-raycast clearance over `SK_g01_LinenTunic` (`|X| <= 0.205 m`) so `0` cream linen triangles
    # ever peek inside `g02`'s front upper-pectoral armholes (`x=0.15..0.19, z=1.54..1.62`)!
    bvh_g1_y = BVHTree.FromPolygons([v.co[:] for v in host_g01.data.vertices], [list(p.vertices) for p in host_g01.data.polygons])
    sp_z2 = float(jpos['spine_03'].z)
    dy_2 = [0.0] * len(g02.data.vertices)
    for vi2, v2 in enumerate(g02.data.vertices):
        p2 = v2.co
        if p2.z > sp_z2 + 0.12 and abs(p2.x - sp_x2) < 0.210:
            if p2.y < sp_y2:
                h_f = bvh_g1_y.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if h_f is not None and h_f.y < p2.y + 0.009 and (p2.y - h_f.y) < 0.042:
                    dy_2[vi2] = (float(h_f.y) - 0.0105) - float(p2.y)
            else:
                h_b = bvh_g1_y.ray_cast(Vector((p2.x, 0.60, p2.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if h_b is not None and h_b.y > p2.y - 0.007 and (h_b.y - p2.y) < 0.040:
                    dy_2[vi2] = (float(h_b.y) + 0.0075) - float(p2.y)
    adj2: list[list[int]] = [[] for _ in range(len(g02.data.vertices))]
    for e2 in g02.data.edges: adj2[e2.vertices[0]].append(e2.vertices[1]); adj2[e2.vertices[1]].append(e2.vertices[0])
    for _ in range(5): dy_2 = [dy_2[i] if not adj2[i] else 0.55 * dy_2[i] + 0.45 * (sum(dy_2[j] for j in adj2[i]) / float(len(adj2[i]))) for i in range(len(dy_2))]
    for vi2, d2_y in enumerate(dy_2):
        if abs(d2_y) > 1e-5: g02.data.vertices[vi2].co.y += d2_y
    g02.data.update()

    uv_2 = garment_bake.check_contiguous_uv_charts(g02, per_material_slot=True, max_islands_by_slot={0: 12, 1: 40, 2: 40}, min_fill_by_slot={0: 0.35, 1: 0.0, 2: 0.0})
    slot_cnt_2 = {i: sum(1 for p in g02.data.polygons if p.material_index == i) for i in range(len(g02.data.materials))}
    wc.skin_ue5_garment(g02, b_posed, rig, jpos, mode='sleeveless_torso', smooth_iters=8)
    # Lock inner `lip_return` leather binding weights 1:1 to nearest outer vest vertex -> 0 brown shoulder poke in `150° OVERHEAD`!
    if (vg_lip2 := g02.vertex_groups.get('lip_return')) is not None:
        lip_vs2 = {v.index for v in g02.data.vertices if any(g.group == vg_lip2.index and g.weight > 0.05 for g in v.groups)}
        out_vs2 = [v.index for v in g02.data.vertices if v.index not in lip_vs2 and v.index < hw2_v0]
        if lip_vs2 and out_vs2:
            out_co2 = np.array([g02.data.vertices[i].co[:] for i in out_vs2], dtype=np.float64)
            bone_vgs2 = {vg.index for vg in g02.vertex_groups if vg.name in rig.data.bones}
            for li2 in lip_vs2:
                d2 = np.sum((out_co2 - np.array(g02.data.vertices[li2].co[:], dtype=np.float64)) ** 2, axis=1)
                src_v2 = g02.data.vertices[out_vs2[int(np.argmin(d2))]]
                src_w2 = [(g.group, float(g.weight)) for g in src_v2.groups if g.group in bone_vgs2 and g.weight > 1e-5]
                for g in list(g02.data.vertices[li2].groups):
                    if g.group in bone_vgs2: g02.vertex_groups[g.group].remove([li2])
                for gi, gw in src_w2: g02.vertex_groups[gi].add([li2], gw, 'REPLACE')
    arm_leak = sum(g.weight for v in g02.data.vertices for g in v.groups if g02.vertex_groups[g.group].name.lower().startswith(('upperarm', 'lowerarm', 'hand')))
    # Keep rigid `hw_2` eyelets/laces in `skip_v` during `clear_morphs_host` (crisp round eyelets, narrow Set-A placket!), then offset front laces proud in `-Y`!
    m_2 = wc.transfer_multibuild_morphs_from_body(g02, b_master, clearance_m=0.0095, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5})
    hw2_skip = set(range(hw2_v0, len(g02.data.vertices)))
    wm.clear_morphs_host(g02, host_g01, min_clr=0.0110, skip_v=hw2_skip, include_basis=True, smooth_iters=2)
    import ue5_hand_collar_ops as hco_w2
    hco_w2.fair_g02_shoulders_and_sculpt_3d_quilt(g02, maps_2['orm'], jpos, hw2_v0=hw2_v0)
    wm.clear_morphs_host(g02, host_g01, min_clr=0.0135, skip_v=hw2_skip, include_basis=True, smooth_iters=2)
    # Final post-fairing per-build Y/Z clearance on `g02` shoulders & front `hw_2` X-laces strictly outside `host_g01`!
    g1_tris2 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (host_g01.data.calc_loop_triangles() or host_g01.data.loop_triangles)]
    ua_z2, vg_l2 = float(jpos['upperarm_l'].z), g02.vertex_groups.get('lip_return')
    lip_chk2 = {v.index for v in g02.data.vertices if vg_l2 and any(g.group == vg_l2.index and g.weight > 0.1 for g in v.groups)}
    for bnm2 in ('Basis', 'M000_F000', 'M100_F000', 'M000_F100', 'M050_F100', 'M100_F100'):
        kb_g2, kb_g1 = g02.data.shape_keys.key_blocks.get(bnm2), host_g01.data.shape_keys.key_blocks.get(bnm2)
        if kb_g2 is None or kb_g1 is None: continue
        bvh_1k = BVHTree.FromPolygons([pt.co[:] for pt in kb_g1.data], g1_tris2, all_triangles=True)
        for vi2 in range(len(g02.data.vertices)):
            p2 = kb_g2.data[vi2].co
            if vi2 >= hw2_v0:
                if abs(float(p2.x) - sp_x2) < 0.075 and float(p2.y) < sp_y2:
                    hf = bvh_1k.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                    if hf is not None and float(p2.y) > float(hf.y) - 0.0085: p2.y = float(hf.y) - 0.0085
                if bnm2 == 'Basis': g02.data.vertices[vi2].co = p2.copy()
                continue
            clr_y = 0.0025 if vi2 in lip_chk2 else 0.0110
            if float(p2.z) <= ua_z2 - 0.14 or abs(float(p2.x) - sp_x2) > 0.235: continue
            if float(p2.y) < sp_y2 - 0.005:
                hf = bvh_1k.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf is not None and float(hf.y) < float(p2.y) + clr_y and (float(p2.y) - float(hf.y)) < 0.055: p2.y = float(hf.y) - clr_y
            elif float(p2.y) > sp_y2 + 0.005:
                hb = bvh_1k.ray_cast(Vector((p2.x, 0.60, p2.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if hb is not None and float(hb.y) > float(p2.y) - clr_y and (float(hb.y) - float(p2.y)) < 0.055: p2.y = float(hb.y) + clr_y
            if float(p2.z) > ua_z2 + 0.01:
                hz = bvh_1k.ray_cast(Vector((p2.x, p2.y, nk_z2 + 0.25)), Vector((0.0, 0.0, -1.0)), 0.45)[0]
                if hz is not None and float(hz.z) > float(p2.z) - clr_y and (float(hz.z) - float(p2.z)) < 0.045: p2.z = float(hz.z) + clr_y
            if bnm2 == 'Basis': g02.data.vertices[vi2].co = p2.copy()
        for _ in range(4):
            nxt_s2 = {i: kb_g2.data[i].co.lerp(sum((kb_g2.data[j].co for j in adj2[i]), Vector()) / float(len(adj2[i])), 0.42) for i in range(hw2_v0) if adj2[i] and float(kb_g2.data[i].co.z) > ua_z2 - 0.03 and i not in lip_chk2}
            for i, co_s2 in nxt_s2.items():
                kb_g2.data[i].co = co_s2
                if bnm2 == 'Basis': g02.data.vertices[i].co = co_s2.copy()
    g02.data.update(); cp_2 = wm.build_wayfarer_clip_proxy(g02, host_g01, jpos, kind='g02', rim_inset_m=0.030, name='SM_g02_ClipProxy')
    wc.export_ue5_static_fbx(cp_2, out_dir / 'SM_g02_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([g02], rig, out_dir / 'SK_g02_ScoutVest.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g02_scout_vest.blend'))
    receipt['g02'] = {'tris': wm.tri_count(g02), 'materialSlots': [m.name for m in g02.data.materials], 'slotPolyCounts': slot_cnt_2, 'armWeightLeak': round(float(arm_leak), 6), 'morphs': m_2, 'uvAudit': uv_2, 'maps': maps_2, 'fbx': (out_dir / 'SK_g02_ScoutVest.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g02_ClipProxy.fbx').as_posix()}
    return receipt


def build_g03_g04_g05(body_fbx: Path, out_dir: Path) -> dict:
    """Build `SK_g03_Trousers`, `SK_g04_ScoutBoots`, `SK_g05_Cloak*`, and `Anim_RelaxedStand_SetA.fbx`."""
    tex_dir = out_dir / 'textures'; tex_dir.mkdir(parents=True, exist_ok=True); receipt: dict = {}
    brass_maps = {'baseColor': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_BaseColor.png'), 'orm': str(out_dir.parent / 'archer' / 'textures' / 'T_a01_Brass_ORM.png')}
    # 3) SK_g04_ScoutBoots FIRST (so `g03` tucks inside the exact sleek `g04` boot cuff!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_4, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    objs_4 = wm.load_blend_objs(wm.V2_WORK / 'g04' / 'g04-tailored.blend', ('g04_boots_shaft', 'g04_boots_soles', 'g04_hardware'))
    min_z4 = min(v.co.z for o in objs_4.values() for v in o.data.vertices)
    for o in objs_4.values():
        for v in o.data.vertices: v.co.z = max(0.0, v.co.z - min_z4)
        o.data.update()
    g04, soles, hw_4 = objs_4['g04_boots_shaft'], objs_4['g04_boots_soles'], objs_4['g04_hardware']
    wm.subdivide_once_preserve_uvs(g04); wm.subdivide_once_preserve_uvs(soles); wm.sharpen_g04_soles(soles, jpos); wm.sculpt_g04_boot_cuff_and_buckle(g04, hw_4, jpos)
    z_top4 = max(v.co.z for v in g04.data.vertices)
    # Sleek Set-A boot silhouette: clear ONLY the top 5.5 cm unmasked calf cuff (`2.5 mm`), NEVER ballooning the toe box!
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0025, max_search_m=0.042, smooth_iters=1, z_bounds=(z_top4 - 0.055, z_top4 + 0.02))
    # Seal top boot cuff opening with an inward dark-leather return lip (`1.6 cm`) so 0 grey crescent gap ever peeks around tucked `g03`!
    bm_c4 = bmesh.new(); bm_c4.from_mesh(g04.data); uv_c4 = bm_c4.loops.layers.uv.get('UVMap') or bm_c4.loops.layers.uv.new('UVMap')
    top_e4 = [e for e in bm_c4.edges if e.is_boundary and 0.5 * (e.verts[0].co.z + e.verts[1].co.z) > z_top4 - 0.030]
    if top_e4:
        ext4 = bmesh.ops.extrude_edge_only(bm_c4, edges=top_e4)['geom']
        for g4 in ext4:
            if isinstance(g4, bmesh.types.BMVert):
                c_ax4 = wt._leg_axis_point(float(g4.co.z), jpos, 'l' if g4.co.x >= float(jpos['pelvis'].x) else 'r')
                rv4 = Vector((g4.co.x - c_ax4.x, g4.co.y - c_ax4.y, 0.0))
                if rv4.length > 0.015:
                    g4.co = Vector((c_ax4.x, c_ax4.y, float(g4.co.z) - 0.006)) + rv4.normalized() * max(0.022, rv4.length - 0.018)
            elif isinstance(g4, bmesh.types.BMFace):
                g4.smooth = True
                for lp4 in g4.loops:
                    lp4[uv_c4].uv = (0.22, 0.22)
        bmesh.ops.recalc_face_normals(bm_c4, faces=list(bm_c4.faces))
        bm_c4.to_mesh(g04.data); g04.data.update()
    bm_c4.free()
    bpy.ops.object.select_all(action='DESELECT')
    soles.select_set(True); g04.select_set(True); bpy.context.view_layer.objects.active = g04
    bpy.ops.object.join()
    g04.name = 'SK_g04_ScoutBoots'
    maps_4 = wm.export_v2_native_maps(
        g04, 'g04', tex_dir, 'g04_Leather', ao_floor=0.72, rough_base=0.68, dye_r=0.0,
        lift_g04_mahogany=True, macro_name='g04', macro_crop=(0.06, 0.08, 0.58),
    )

    m_boot, m_brs4 = wm.fresh_mat('MI_g04_BootLeather'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_boot, maps_4)
    wm.wire_cycles_preview_mat(m_brs4, brass_maps, metallic_override=0.92)
    g04.data.materials.clear()
    g04.data.materials.append(m_boot); g04.data.materials.append(m_brs4)
    for p in g04.data.polygons:
        p.material_index, p.use_smooth = 0, True
    wm.pack_hw_uvs_into_box(hw_4, (0.15, 0.15, 0.85, 0.85))
    hw_4.data.materials.clear()
    hw_4.data.materials.append(m_boot); hw_4.data.materials.append(m_brs4)
    for p in hw_4.data.polygons:
        p.material_index, p.use_smooth = 1, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_4.select_set(True); g04.select_set(True); bpy.context.view_layer.objects.active = g04
    bpy.ops.object.join()

    uv_4 = garment_bake.check_contiguous_uv_charts(g04, per_material_slot=True, max_islands_by_slot={0: 56, 1: 48}, min_fill_by_slot={0: 0.50, 1: 0.0}, mirrored_slots={0})
    wc.skin_ue5_garment(g04, b_posed_4, rig, jpos, mode='boots_pair', smooth_iters=2)
    m_4 = wc.transfer_multibuild_morphs_from_body(g04, b_master, clearance_m=0.0035, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)
    cp_4 = garment_body.build_mutable_clip_proxy(g04, b_posed_4, rim_inset_m=0.038, name='SM_g04_ClipProxy')
    wc.export_ue5_static_fbx(cp_4, out_dir / 'SM_g04_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g04], rig, out_dir / 'SK_g04_ScoutBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g04_scout_boots.blend'))
    receipt['g04'] = {
        'tris': wm.tri_count(g04), 'materialSlots': [m.name for m in g04.data.materials],
        'morphs': m_4, 'uvAudit': uv_4, 'maps': maps_4,
        'fbx': (out_dir / 'SK_g04_ScoutBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g04_ClipProxy.fbx').as_posix(),
    }

    # 4) SK_g03_Trousers (`untucked` Basis + topology-matched `tucked_in_boots` morph + clean dark herringbone twill!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_3, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.8})
    objs_3 = wm.load_blend_objs(wm.V2_WORK / 'g03' / 'g03-tailored.blend', ('g03_trousers_untucked', 'g03_trousers_tucked'))
    g03, g03_tk = objs_3['g03_trousers_untucked'], objs_3['g03_trousers_tucked']
    wm.subdivide_once_preserve_uvs(g03)
    wm.subdivide_once_preserve_uvs(g03_tk)
    wm.consolidate_lip_uv_islands(g03)
    g03.name = 'SK_g03_Trousers'
    sp_x3, sp_y3, pel_z3 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    # Raise `g03` waistband +5.0 cm (`z_max: 1.15->1.20 m`) & tuck inward -5 mm so it nests cleanly beneath `g01` AND `a01` belt (`MIX M100` 0 skin gap!)
    for v3 in g03.data.vertices:
        if v3.co.z > pel_z3 - 0.08:
            w_w = min(max((v3.co.z - (pel_z3 - 0.08)) / 0.12, 0.0), 1.0)
            v3.co.z += 0.050 * (w_w * w_w)
            rad3 = Vector((v3.co.x - sp_x3, v3.co.y - sp_y3, 0.0))
            if rad3.length > 0.03:
                v3.co -= rad3.normalized() * (0.0055 * w_w)
    g03.data.update()
    du.clear_mesh_outside_surface(g03, b_posed_3, min_clearance_m=0.0035, max_search_m=0.045, smooth_iters=2)
    maps_3 = wm.export_v2_native_maps(
        g03, 'g03', tex_dir, 'g03_Twill', ao_floor=0.68, rough_base=0.86, dye_r=0.88,
        heal_g03_boxes=True, macro_name='g03', macro_crop=(0.05, 0.08, 0.68),
    )

    host_g04 = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',))['SK_g04_ScoutBoots']
    z_cuff = max(v.co.z for v in host_g04.data.vertices)
    bvh_b4_l = BVHTree.FromPolygons([v.co[:] for v in host_g04.data.vertices], [list(p.vertices) for p in host_g04.data.polygons if p.center.x >= sp_x3])
    bvh_b4_r = BVHTree.FromPolygons([v.co[:] for v in host_g04.data.vertices], [list(p.vertices) for p in host_g04.data.polygons if p.center.x < sp_x3])
    g03.shape_key_add(name='Basis', from_mix=False)
    sk_tk3 = g03.shape_key_add(name='tucked_in_boots', from_mix=False)
    for iv, v3 in enumerate(g03.data.vertices):
        # Keep upper thigh & knee (`z > z_cuff + 0.09`) 100% untouched by `tucked_in_boots` (0 anterior thigh pokes!)
        if v3.co.z >= z_cuff + 0.090:
            sk_tk3.data[iv].co = v3.co.copy()
            continue
        w_tk3 = min(max((z_cuff + 0.090 - v3.co.z) / 0.065, 0.0), 1.0)
        pt_raw = g03_tk.data.vertices[iv].co.copy() if len(g03_tk.data.vertices) == len(g03.data.vertices) else v3.co.copy()
        pt = v3.co.lerp(pt_raw, w_tk3)
        if z_cuff - 0.008 < pt.z < z_cuff + 0.115:
            ctr_b = wt._leg_axis_point(pt.z, jpos, 'l' if pt.x >= sp_x3 else 'r')
            rb = Vector((pt.x - ctr_b.x, pt.y - ctr_b.y, 0.0))
            if rb.length > 0.025:
                tb = (pt.z - (z_cuff - 0.008)) / 0.123
                blouse = 0.0085 * ((4.0 * tb * (1.0 - tb)) ** 0.75)
                pt.x += (rb.x / rb.length) * blouse; pt.y += (rb.y / rb.length) * blouse
        if pt.z < z_cuff + 0.018:
            ctr = wt._leg_axis_point(pt.z, jpos, 'l' if pt.x >= sp_x3 else 'r')
            rad = Vector((pt.x - ctr.x, pt.y - ctr.y, 0.0))
            if rad.length > 0.020:
                rdir = rad.normalized()
                hit = (bvh_b4_l if pt.x >= sp_x3 else bvh_b4_r).ray_cast(ctr + rdir * 0.16, -rdir, 0.16)[0]
                if hit is not None:
                    r_lim = max(0.024, float((hit - ctr).dot(rdir)) - 0.012)
                    if rad.length > r_lim:
                        pt.x, pt.y = ctr.x + rdir.x * r_lim, ctr.y + rdir.y * r_lim
        sk_tk3.data[iv].co = pt
    bpy.data.objects.remove(g03_tk, do_unlink=True)
    bpy.data.objects.remove(host_g04, do_unlink=True)

    m_tw = wm.fresh_mat('MI_g03_Twill')
    wm.wire_cycles_preview_mat(m_tw, maps_3)
    g03.data.materials.clear()
    g03.data.materials.append(m_tw)
    for p in g03.data.polygons:
        p.material_index, p.use_smooth = 0, True
    uv_3 = garment_bake.check_contiguous_uv_charts(g03, max_islands=24, min_fill=0.70)
    wc.skin_ue5_garment(g03, b_posed_3, rig, jpos, mode='legs_pair', smooth_iters=8)
    wc.transfer_multibuild_morphs_from_body(g03, b_master, clearance_m=0.0085, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0})
    import ue5_armor_helpers as ah3
    ah3.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0110, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0}, include_basis=True)
    host_g01_3 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',))['SK_g01_LinenTunic']
    rh.clamp_covered_waistband_inside_host(g03, host_g01_3, b_master, jpos)
    ah3.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0150, compression_weights={'compress_thigh_tuck': 1.0}, include_basis=True)
    # Also clear uncompressed groin/pelvis & sync upper `tucked_in_boots` to FINAL `Basis` (0 phantom inward groin delta!)
    ah3.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0145, compression_weights={}, include_basis=True, z_bounds=(pel_z3 - 0.18, pel_z3 + 0.14))
    kb_b3, kb_tk3 = g03.data.shape_keys.key_blocks['Basis'], g03.data.shape_keys.key_blocks['tucked_in_boots']
    for i3 in range(len(kb_b3.data)):
        if float(kb_b3.data[i3].co.z) >= z_cuff + 0.090: kb_tk3.data[i3].co = kb_b3.data[i3].co.copy()
    bpy.data.objects.remove(host_g01_3, do_unlink=True)
    cp_3 = garment_body.build_mutable_clip_proxy(g03, b_posed_3, rim_inset_m=0.008, name='SM_g03_ClipProxy')
    wc.export_ue5_static_fbx(cp_3, out_dir / 'SM_g03_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([g03], rig, out_dir / 'SK_g03_Trousers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g03_trousers.blend'))
    receipt['g03'] = {
        'tris': wm.tri_count(g03), 'materialSlots': [m.name for m in g03.data.materials],
        'morphs': [kb.name for kb in g03.data.shape_keys.key_blocks if kb.name != 'Basis'],
        'uvAudit': uv_3, 'maps': maps_3, 'fbx': (out_dir / 'SK_g03_Trousers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g03_ClipProxy.fbx').as_posix(),
    }

    # 5) SK_g05_CloakSim & SK_g05_CloakRender (intact `v2/g05` 5-island 0.936-fill UVs, 0 lettuce bridge, smooth `over_plate`)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_5, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    host_g02 = wm.load_blend_objs(out_dir / 'g02_scout_vest.blend', ('SK_g02_ScoutVest',), keep_shape_keys=True)['SK_g02_ScoutVest']
    sp_x5, sp_y5, neck_z5, pel_z5 = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    ua_x5 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    g01_p21_5 = host_g01.copy(); g01_p21_5.data = host_g01.data.copy(); bpy.context.collection.objects.link(g01_p21_5)
    g01_p21_5.parent = rig; g01_p21_5.matrix_parent_inverse = rig.matrix_world.inverted(); g01_p21_5.modifiers.new('Arm21_5', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    mw_inv5 = rig.matrix_world.inverted()
    for bn5, dy5 in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        if (pb5 := rig.pose.bones.get(bn5)) is not None:
            rw5 = rig.matrix_world @ pb5.bone.matrix_local
            pb5.matrix = mw_inv5 @ (wm.Matrix.Translation(rw5.translation) @ (wm.Matrix.Rotation(math.radians(dy5), 3, 'Y') @ rw5.to_3x3()).to_4x4())
    bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
    me21_5 = bpy.data.meshes.new_from_object(g01_p21_5.evaluated_get(bpy.context.evaluated_depsgraph_get())); me21_5.transform(g01_p21_5.matrix_world)
    o21_5 = bpy.data.objects.new('_g01_posed21_5', me21_5); bpy.context.collection.objects.link(o21_5)
    for pb5 in rig.pose.bones: pb5.matrix_basis.identity()
    bpy.context.view_layer.update(); bpy.data.objects.remove(g01_p21_5, do_unlink=True)

    objs_5 = wm.load_blend_objs(wm.V2_WORK / 'g05' / 'g05-tailored.blend', ('g05_mantle', 'g05_hardware'))
    mantle_raw, hw_5 = objs_5['g05_mantle'], objs_5['g05_hardware']
    h_pts5_raw = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64)
    h_ctr_z5 = float(h_pts5_raw[:, 2].mean())
    bm_h5 = bmesh.new(); bm_h5.from_mesh(mantle_raw.data); bm_h5.faces.ensure_lookup_table(); bm_h5.normal_update()
    hood_comps = [comp for comp in wm.vert_components(bm_h5) if 80 < len(comp) < 500]
    hood_co_set = {(round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3)) for comp in hood_comps for v in comp}
    # Strip the authored inner back-wall (432-face UV island, dot=-0.64) AND 4mm perpendicular thickness rim
    # (96-face UV island, dot=-0.16) by exact UV-island topology BEFORE welding seams, keeping 100% of the
    # intact outer cloak sheet (432 faces), hood (240 faces), and front collar band (32 faces) with ZERO
    # vertical fold slits, ZERO non-manifold edges, and ZERO dangling hem rim flaps (`MM_Cloth` is two-sided!).
    uv_h5 = bm_h5.loops.layers.uv.active
    if uv_h5 is not None:
        vis_uv, uv_islands = set(), []
        for f0 in bm_h5.faces:
            if f0.index in vis_uv: continue
            st_u, comp_u = [f0], []; vis_uv.add(f0.index)
            while st_u:
                cur_u = st_u.pop(); comp_u.append(cur_u)
                for e_u in cur_u.edges:
                    if len(e_u.link_faces) == 2:
                        f1, f2 = e_u.link_faces
                        v0, v1 = e_u.verts
                        u1 = {l.vert.index: (round(float(l[uv_h5].uv.x), 4), round(float(l[uv_h5].uv.y), 4)) for l in f1.loops if l.vert in (v0, v1)}
                        u2 = {l.vert.index: (round(float(l[uv_h5].uv.x), 4), round(float(l[uv_h5].uv.y), 4)) for l in f2.loops if l.vert in (v0, v1)}
                        if u1 == u2:
                            nb_u = f2 if f1 == cur_u else f1
                            if nb_u.index not in vis_uv:
                                vis_uv.add(nb_u.index); st_u.append(nb_u)
            uv_islands.append(comp_u)
        drop_uv_faces = []
        for comp_u in uv_islands:
            dots_u = []
            for f_u in comp_u:
                fc_u = f_u.calc_center_median()
                rad_u = Vector((fc_u.x - sp_x5, fc_u.y - sp_y5, 0.0))
                if rad_u.length > 0.03:
                    dots_u.append(float(f_u.normal.dot(rad_u.normalized())))
            if dots_u and (sum(dots_u) / float(len(dots_u))) < 0.0:
                drop_uv_faces.extend(comp_u)
        if drop_uv_faces and len(drop_uv_faces) < len(bm_h5.faces) - 100:
            bmesh.ops.delete(bm_h5, geom=drop_uv_faces, context='FACES')
            bmesh.ops.delete(bm_h5, geom=[v for v in bm_h5.verts if not v.link_faces], context='VERTS')
    # Weld coincident panel seam vertices (`dist=1.4 mm`, preserving per-loop UVs!) AND weld the 4mm removed-rim
    # shoulder/collar/hood seam (`dist=9.5 mm` above upper chest) so ZERO dark fold-split gap or jagged collar notch
    # appears in portrait close-ups (`03`/`05`)!
    bmesh.ops.remove_doubles(bm_h5, verts=list(bm_h5.verts), dist=0.0014)
    upper_b_vs = [v for v in bm_h5.verts if v.is_boundary and float(v.co.z) > pel_z5 + 0.28]
    if len(upper_b_vs) >= 4:
        bmesh.ops.remove_doubles(bm_h5, verts=upper_b_vs, dist=0.0095)
    bm_h5.normal_update(); bm_h5.to_mesh(mantle_raw.data); bm_h5.free(); mantle_raw.data.update()
    hood_v = [v.index for v in mantle_raw.data.vertices if (round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3)) in hood_co_set]
    if hood_v:
        mantle_raw.vertex_groups.new(name='_g05_hood').add(hood_v, 1.0, 'REPLACE')

    ren_o = mantle_raw.copy(); ren_o.data = mantle_raw.data.copy()
    ren_o.name = 'SK_g05_HoodedCloak_Render'
    bpy.context.collection.objects.link(ren_o)
    wm.subdivide_once_preserve_uvs(ren_o)
    sim_o = mantle_raw
    sim_o.name = 'SK_g05_HoodedCloak_SimProxy'
    for p in sim_o.data.polygons:
        p.use_smooth = True

    g01_out5 = _outward_shell_copy(host_g01, sp_x5, sp_y5, max_abs_x=ua_x5 + 0.035)
    g02_out5 = _outward_shell_copy(host_g02, sp_x5, sp_y5)
    bvh_g01_full = BVHTree.FromPolygons([v.co[:] for v in o21_5.data.vertices], [list(p.vertices) for p in o21_5.data.polygons])
    bvh_g02_full = BVHTree.FromPolygons([v.co[:] for v in host_g02.data.vertices], [list(p.vertices) for p in host_g02.data.polygons])
    for ck_o in (ren_o, sim_o):
        ck_hood_set = wm.fair_g05_cloak_shoulders(ck_o, g01_out5, g02_out5, sp_x5, sp_y5, pel_z5, neck_z5)
        rh.keep_cloak_hood_above_mantle(ck_o, sp_x5, sp_y5, neck_z5, ck_hood_set)
        wm.fair_collar_rim(ck_o, neck_z5 - 0.025, iters=10)
        du.clear_mesh_outside_surface(ck_o, o21_5, min_clearance_m=0.028, max_search_m=0.105, smooth_iters=4, z_bounds=(pel_z5 + 0.08, neck_z5 + 0.04))
        for vi_h in ck_hood_set:
            vh = ck_o.data.vertices[vi_h]
            if abs(float(vh.co.x) - sp_x5) < 0.15:
                if float(vh.co.y) < sp_y5 + 0.024: vh.co.y = sp_y5 + 0.024
                if float(vh.co.z) > neck_z5 + 0.008: vh.co.z = neck_z5 + 0.008
        ck_o.data.update()
    # Keep continuous native `g05` wool cloak drape (ZERO pasted caplet wings or lighter UV seams!)
    bpy.data.objects.remove(o21_5, do_unlink=True)
    bpy.data.objects.remove(g01_out5, do_unlink=True)
    bpy.data.objects.remove(g02_out5, do_unlink=True)

    maps_5 = wm.export_v2_native_maps(
        ren_o, 'g05', tex_dir, 'g05_CloakWool', ao_floor=0.76, rough_base=0.92, dye_r=1.0,
        macro_name='g05', macro_crop=(0.06, 0.06, 0.62),
    )
    m_cwool, m_brs5 = wm.fresh_mat('MI_g05_CloakWool'), wm.fresh_mat('MI_Wayfarer_Brass')
    wm.wire_cycles_preview_mat(m_cwool, maps_5)
    wm.wire_cycles_preview_mat(m_brs5, brass_maps, metallic_override=0.92)
    sim_o.data.materials.clear(); sim_o.data.materials.append(m_cwool)
    ren_o.data.materials.clear(); ren_o.data.materials.append(m_cwool); ren_o.data.materials.append(m_brs5)
    for p in ren_o.data.polygons:
        p.material_index, p.use_smooth = 0, True

    # Scale brass ring-pin clasp `0.84x` & lower `-1.8 cm` onto sternal notch, then wrap continuous wool collar lapels into clasp!
    h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64)
    h_ctr = h_pts.mean(axis=0)
    for v in hw_5.data.vertices:
        v.co = Vector(h_ctr.tolist()) + (v.co - Vector(h_ctr.tolist())) * 0.84 + Vector((0.0, 0.0, -0.018))
    hw_5.data.update()
    h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64); h_ctr = h_pts.mean(axis=0)
    bvh_r5 = BVHTree.FromPolygons([v.co[:] for v in ren_o.data.vertices], [list(p.vertices) for p in ren_o.data.polygons])
    cl_ys = [float(hc.y) for dx_c in (-0.018, 0.018) if (hc := bvh_r5.ray_cast(Vector((sp_x5 + dx_c, -0.50, float(h_ctr[2]))), Vector((0.0, 1.0, 0.0)), 0.60)[0]) is not None]
    if cl_ys:
        dy_cl = (min(cl_ys) - 0.004) - float(h_pts[:, 1].max())
        for v in hw_5.data.vertices: v.co.y += dy_cl
        hw_5.data.update()
    h_pts = np.array([v.co[:] for v in hw_5.data.vertices], dtype=np.float64)
    rh.add_g05_front_collar_wrap(ren_o, host_g02, h_pts, jpos)
    clasp_start = len(ren_o.data.vertices)
    wm.pack_hw_uvs_into_box(hw_5, (0.15, 0.15, 0.85, 0.85))
    hw_5.data.materials.clear(); hw_5.data.materials.append(m_cwool); hw_5.data.materials.append(m_brs5)
    for p in hw_5.data.polygons:
        p.material_index, p.use_smooth = 1, True
    bpy.ops.object.select_all(action='DESELECT')
    hw_5.select_set(True); ren_o.select_set(True); bpy.context.view_layer.objects.active = ren_o
    bpy.ops.object.join()

    uv_5 = garment_bake.check_contiguous_uv_charts(ren_o, per_material_slot=True, max_islands_by_slot={0: 12, 1: 16}, min_fill_by_slot={0: 0.40, 1: 0.0})
    vgh_s = sim_o.vertex_groups.get('_g05_hood')
    sim_hood = {v.index for v in sim_o.data.vertices if vgh_s and any(g.group == vgh_s.index and g.weight > 0.3 for g in v.groups)}
    z_sim_lo, z_pin_cut = min(v.co.z for v in sim_o.data.vertices), float(jpos['upperarm_l'].z) - 0.115
    ca_s = sim_o.data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    pin_vs, free_vs = set(), set()
    for poly in sim_o.data.polygons:
        for li in poly.loop_indices:
            vi = sim_o.data.loops[li].vertex_index; vz = float(sim_o.data.vertices[vi].co.z)
            md = 0.0 if (vi in sim_hood or vz >= z_pin_cut) else min(max((z_pin_cut - vz) / max(z_pin_cut - z_sim_lo, 1e-4), 0.0), 1.0) * 0.88
            ca_s.data[li].color = (md, md, md, 1.0)
            (pin_vs if md < 0.02 else free_vs).add(vi)

    vgh_r = ren_o.vertex_groups.get('_g05_hood')
    ren_hood = {v.index for v in ren_o.data.vertices if vgh_r and any(g.group == vgh_r.index and g.weight > 0.25 for g in v.groups)}
    for ck_o in (sim_o, ren_o):
        if '_g05_hood' in ck_o.vertex_groups: ck_o.vertex_groups.remove(ck_o.vertex_groups['_g05_hood'])
        wc.skin_ue5_garment(ck_o, b_posed_5, rig, jpos, mode='cloak_cape', smooth_iters=14)
        # Strip 100% of arm AND clavicle weights from `g05` (pure spine/neck/pelvis -> 0 bat-wings in `150° OVERHEAD`!)
        arm_ids5 = {vg.index for vg in ck_o.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'clavicle'))}
        vg_sp5_c = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
        for vc5 in ck_o.data.vertices:
            wp5 = [(g.group, float(g.weight)) for g in vc5.groups if g.group not in arm_ids5 and g.weight > 1e-5]
            tw5 = sum(w for _, w in wp5)
            for g in list(vc5.groups): ck_o.vertex_groups[g.group].remove([vc5.index])
            if tw5 > 1e-5:
                for gi, wn in wp5: ck_o.vertex_groups[gi].add([vc5.index], wn / tw5, 'REPLACE')
            else: vg_sp5_c.add([vc5.index], 1.0, 'REPLACE')
        if ck_o is ren_o and clasp_start < len(ck_o.data.vertices):
            vg_s5 = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
            for vi in range(clasp_start, len(ck_o.data.vertices)):
                for vg in ck_o.vertex_groups: vg.remove([vi])
                vg_s5.add([vi], 1.0, 'REPLACE')
    wc.transfer_multibuild_morphs_from_body(sim_o, b_master, clearance_m=0.008)
    rh.enforce_cloak_aline_morphs(sim_o, jpos); rh.regularize_morph_deltas(sim_o, iters=18)
    m_5 = wc.transfer_multibuild_morphs_from_body(ren_o, b_master, clearance_m=0.008)
    rh.enforce_cloak_aline_morphs(ren_o, jpos, vert_limit=clasp_start); rh.regularize_morph_deltas(ren_o, iters=6)
    clasp_skip = set(range(clasp_start, len(ren_o.data.vertices)))
    # Drop F100 front collar below chin FIRST, THEN clear wool collar `+18 mm` outside `g01` & `g02`, THEN pin brass clasp proud on EVERY build!
    for bn_f1 in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_f1 := ren_o.data.shape_keys.key_blocks.get(bn_f1)) is not None:
            for iv_f1 in range(clasp_start):
                pf = kb_f1.data[iv_f1].co
                if pf.z > neck_z5 - 0.18 and pf.y < sp_y5 + 0.05 and abs(pf.x - sp_x5) < 0.20:
                    wf1 = min(max((pf.z - (neck_z5 - 0.18)) / 0.09, 0.0), 1.0)
                    wx1 = 1.0 - min(max((abs(pf.x - sp_x5) - 0.05) / 0.15, 0.0), 1.0)
                    pf.z -= 0.032 * wf1 * wx1; pf.y -= 0.048 * wf1 * wx1
    wm.clear_morphs_host(sim_o, host_g01, min_clr=0.022, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(sim_o, host_g02, min_clr=0.024, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(ren_o, host_g01, min_clr=0.024, skip_v=clasp_skip, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(ren_o, host_g02, min_clr=0.026, skip_v=clasp_skip, include_basis=True, smooth_iters=4)
    # Apply an identical smooth cubic shoulder/collar cushion + lateral/rear upper-arm sleeve clearance
    # (ZERO hard Y step discontinuity, ZERO right-sleeve poke-through on standing back view `06`, and
    # ZERO jagged inner-collar notch in portrait close-ups `03`/`05`!) to BOTH `sim_o` and `ren_o`!
    for ck_cu, v_lim in ((sim_o, len(sim_o.data.vertices)), (ren_o, clasp_start)):
        base_ck = ck_cu.data.shape_keys.key_blocks['Basis']
        adj_ck: list[list[int]] = [[] for _ in range(v_lim)]
        b_cnt_ck: dict[int, int] = {}
        for p_ck in ck_cu.data.polygons:
            vs_p = list(p_ck.vertices)
            for k_e in range(len(vs_p)):
                a_e, b_e = vs_p[k_e], vs_p[(k_e + 1) % len(vs_p)]
                if a_e < v_lim and b_e < v_lim:
                    ek = (a_e, b_e) if a_e < b_e else (b_e, a_e)
                    b_cnt_ck[ek] = b_cnt_ck.get(ek, 0) + 1
        b_adj_ck: dict[int, list[int]] = {}
        for (a_c, b_c), cnt_e in b_cnt_ck.items():
            adj_ck[a_c].append(b_c); adj_ck[b_c].append(a_c)
            if cnt_e == 1:
                b_adj_ck.setdefault(a_c, []).append(b_c)
                b_adj_ck.setdefault(b_c, []).append(a_c)
        collar_vs = [i for i in range(v_lim) if float(base_ck.data[i].co.z) > neck_z5 - 0.19 and adj_ck[i]]
        collar_b_vs = [i for i, nbs in b_adj_ck.items() if len(nbs) == 2 and float(base_ck.data[i].co.z) > neck_z5 - 0.22 and float(base_ck.data[i].co.y) < sp_y5 + 0.08]
        for kb_ck in ck_cu.data.shape_keys.key_blocks:
            for iv_c in range(v_lim):
                xb = float(base_ck.data[iv_c].co.x)
                yb = float(base_ck.data[iv_c].co.y)
                zb = float(base_ck.data[iv_c].co.z)
                if zb > neck_z5 - 0.19:
                    tz = min(max((zb - (neck_z5 - 0.19)) / 0.10, 0.0), 1.0)
                    wz = tz * tz * (3.0 - 2.0 * tz)
                    ty = min(max(((sp_y5 + 0.09) - yb) / 0.12, 0.0), 1.0)
                    wy = ty * ty * (3.0 - 2.0 * ty)
                    kb_ck.data[iv_c].co.z += 0.004 * wz
                    kb_ck.data[iv_c].co.y -= 0.010 * wz * wy
                # Smooth outward lateral/rear cushion over relaxed-idle upper-arm sleeves (`06` back view: 0 sleeve poke!)
                ax_s = abs(xb - sp_x5)
                if (pel_z5 + 0.06) < zb < (neck_z5 - 0.01) and ax_s > 0.115 and yb > sp_y5 - 0.065:
                    tx_s = min(max((ax_s - 0.115) / 0.085, 0.0), 1.0)
                    wx_s = tx_s * tx_s * (3.0 - 2.0 * tx_s)
                    tz_s = math.sin(math.pi * min(max((zb - (pel_z5 + 0.06)) / max((neck_z5 - 0.01) - (pel_z5 + 0.06), 1e-4), 0.0), 1.0))
                    ty_s = min(max((yb - (sp_y5 - 0.065)) / 0.070, 0.0), 1.0)
                    w_slv = wx_s * (tz_s ** 0.65) * (ty_s * ty_s * (3.0 - 2.0 * ty_s))
                    kb_ck.data[iv_c].co.x += math.copysign(0.022 * w_slv, xb - sp_x5)
                    kb_ck.data[iv_c].co.y += 0.016 * w_slv
            for _ in range(18):
                nxt_b = {}
                for iv_b in collar_b_vs:
                    n0, n1 = b_adj_ck[iv_b]
                    nxt_b[iv_b] = kb_ck.data[iv_b].co.lerp(0.5 * (kb_ck.data[n0].co + kb_ck.data[n1].co), 0.55)
                for iv_b, co_b in nxt_b.items():
                    kb_ck.data[iv_b].co = co_b
            for _ in range(14):
                for lam_c in (0.36, -0.35):
                    nxt_ck = {}
                    for iv_c in collar_vs:
                        nbs_c = adj_ck[iv_c]
                        avg_c = sum((kb_ck.data[nb].co for nb in nbs_c), Vector()) / float(len(nbs_c))
                        nxt_ck[iv_c] = kb_ck.data[iv_c].co + (avg_c - kb_ck.data[iv_c].co) * lam_c
                    for iv_c, co_n in nxt_ck.items():
                        kb_ck.data[iv_c].co = co_n
        ck_cu.data.update()
    rh.pin_g05_clasp_to_collar_all_builds(ren_o, clasp_start, jpos, host_g02=host_g02)
    # Sit the brass ring-pin clasp proudly +10mm forward of the undertunic lacing in every build & pose
    for kb_cl in ren_o.data.shape_keys.key_blocks:
        for iv_cl in range(clasp_start, len(ren_o.data.vertices)):
            kb_cl.data[iv_cl].co.y -= 0.010
            kb_cl.data[iv_cl].co.z += 0.005
    ren_o.data.update()
    if (kb_m1 := ren_o.data.shape_keys.key_blocks.get('M100_F000')) is not None:
        for iv_m in range(clasp_start):
            pm = kb_m1.data[iv_m].co
            if pm.z > pel_z5 + 0.16 and abs(pm.x - sp_x5) > 0.17:
                pm.x += (0.014 if pm.x >= sp_x5 else -0.014) * min(max((abs(pm.x - sp_x5) - 0.17) / 0.055, 0.0), 1.0)
    rh.build_cloak_over_plate_morph(ren_o, out_dir.parent / 'fullplate' / 'p01_torso_plate.blend', rig, jpos, clasp_start, hood_v_set=ren_hood)
    m_5.append('over_plate')

    for o_usd, nm_u in ((sim_o, 'g05_cloak_sim.usd'), (ren_o, 'g05_cloak_render.usd')):
        bpy.ops.object.select_all(action='DESELECT'); o_usd.select_set(True); bpy.context.view_layer.objects.active = o_usd
        bpy.ops.wm.usd_export(filepath=str(out_dir / nm_u), selected_objects_only=True)
    wc.export_ue5_skeletal_fbx([sim_o], rig, out_dir / 'SK_g05_CloakSim.fbx', body_obj=b_master); wc.export_ue5_skeletal_fbx([ren_o], rig, out_dir / 'SK_g05_CloakRender.fbx', body_obj=b_master)
    sim_tris, ren_tris, ren_mats = wm.tri_count(sim_o), wm.tri_count(ren_o), [m.name for m in ren_o.data.materials]
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g05_hooded_cloak.blend')); anim_fbx = wm.export_relaxed_stand_setA_anim(body_fbx, out_dir / 'Anim_RelaxedStand_SetA.fbx')
    receipt['g05'] = {'simTris': sim_tris, 'renderTris': ren_tris, 'hasVertexColorPinMask': True, 'pinnedSimVerts': len(pin_vs), 'freeSimVerts': len(free_vs), 'pinnedFraction': round(len(pin_vs) / max(len(pin_vs) + len(free_vs), 1), 4), 'materialSlots': ren_mats, 'morphs': m_5, 'uvAudit': uv_5, 'maps': maps_5, 'simUsd': (out_dir / 'g05_cloak_sim.usd').as_posix(), 'renderUsd': (out_dir / 'g05_cloak_render.usd').as_posix(), 'simFbx': (out_dir / 'SK_g05_CloakSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_g05_CloakRender.fbx').as_posix(), 'relaxedStandSetAAnimFbx': anim_fbx}
    return receipt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--body-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx'))
    ap.add_argument('--out-dir', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\wayfarer'))
    ap.add_argument('--only', choices=('all', 'wave2a', 'wave2b'), default='all')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else [])
    assert_not_forbidden_source(args.body_fbx)
    ws, wm_manifest = Path(r'C:\dev\Art\OpenLegend-art'), load_wardrobe_manifest()
    verified_wf: dict[str, str] = {'masterBodyFbxSha256': sha256_file(args.body_fbx)}
    for p_id, p_meta in wm_manifest['outfits']['wayfarer']['pieces'].items():
        if (ms := p_meta.get('macroSwatch')):
            mp = ws / ms['workspaceRel']; assert_not_forbidden_source(mp); got = sha256_file(mp)
            if got != ms['sha256']: raise RuntimeError(f"Wayfarer {p_id} macroSwatch SHA-256 mismatch: {mp} ({got} != {ms['sha256']})")
            verified_wf[f'{p_id}_macroSwatchSha256'] = got
    rp = args.out_dir / 'wayfarer_build_receipt.json'; rec = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}
    rec['masterBodyFbx'], rec['verifiedSources'] = args.body_fbx.as_posix(), verified_wf
    if args.only in ('all', 'wave2a'): rec.update(build_g01_and_g02(args.body_fbx, args.out_dir))
    if args.only in ('all', 'wave2b'): rec.update(build_g03_g04_g05(args.body_fbx, args.out_dir))
    import ue5_armor_maps as am; am.assert_all_uv_audits_passed(rec, 'wayfarer')
    rp.write_text(json.dumps(rec, indent=2) + '\n', encoding='utf-8'); print(json.dumps(rec, indent=2), flush=True); return 0


if __name__ == '__main__': raise SystemExit(main())
