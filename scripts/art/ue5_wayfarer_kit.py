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
from mathutils import Matrix, Vector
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
    # Relax the lower A-line hem flare into Set-A's straight-hanging woven linen tunic (`|X| <= 0.186 m`, 0 mini-dress cone!)
    # Do NOT suction-cup front armpits down to 2.8 mm (causes front armpit/deltoid skin poke when arms lower -21°!)
    ua_l0 = jpos['upperarm_l']; sp_x0, sp_y0, pel_z0 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z); ua_sp0 = abs(float(ua_l0.x) - sp_x0)
    for v_ax in g01.data.vertices:
        ax_d = abs(v_ax.co.x - sp_x0)
        if v_ax.co.z < pel_z0 + 0.175 and ax_d < 0.28:
            # Smoothly relax stiff A-line lampshade flare from waist down (`pel_z0 + 0.175`, 0 outer-waist pinch bump!)
            wh_s = min(max((pel_z0 + 0.175 - v_ax.co.z) / 0.25, 0.0), 1.0)
            wh_sm = wh_s * wh_s * (3.0 - 2.0 * wh_s)
            x_cap = 0.174 + 0.008 * wh_sm
            if ax_d > x_cap:
                ax_new = x_cap + 0.24 * (ax_d - x_cap)
                v_ax.co.x = sp_x0 + math.copysign(ax_d * (1.0 - wh_sm) + ax_new * wh_sm, v_ax.co.x - sp_x0)
            dy_s = v_ax.co.y - sp_y0
            y_cap = 0.132 if dy_s > 0.0 else 0.156
            if abs(dy_s) > y_cap:
                dy_new = y_cap + 0.30 * (abs(dy_s) - y_cap)
                v_ax.co.y = sp_y0 + math.copysign(abs(dy_s) * (1.0 - wh_sm) + dy_new * wh_sm, dy_s)
            v_ax.co.z -= 0.032 * wh_sm
    g01.data.update()
    # Fair outer waist sides (`pel_z0 + 0.02 .. pel_z0 + 0.28`) AND give BOTH anterior & posterior armpits/deltoids
    # clean `+10 mm` ease so lowering arms `-21°` NEVER pokes front/back armpit or deltoid skin (solo OR under `g02`!)
    bm_g1s = bmesh.new(); bm_g1s.from_mesh(g01.data); bm_g1s.normal_update()
    waist_v1 = [v for v in bm_g1s.verts if (pel_z0 + 0.01) < float(v.co.z) < (pel_z0 + 0.28) and abs(float(v.co.x) - sp_x0) < 0.26 and not v.is_boundary]
    for _ in range(22):
        bmesh.ops.smooth_vert(bm_g1s, verts=waist_v1, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    for v_rp in bm_g1s.verts:
        ax_rp = abs(float(v_rp.co.x) - sp_x0)
        if (ua_sp0 - 0.075) < ax_rp < (ua_sp0 + 0.095) and (float(ua_l0.z) - 0.180) < float(v_rp.co.z) < (float(ua_l0.z) + 0.090):
            wx_ap = math.sin(math.pi * min(max((ax_rp - (ua_sp0 - 0.075)) / 0.170, 0.0), 1.0))
            wz_ap = math.sin(math.pi * min(max((float(v_rp.co.z) - (float(ua_l0.z) - 0.180)) / 0.270, 0.0), 1.0))
            v_rp.co += v_rp.normal * (0.0110 * wx_ap * wz_ap)
    bm_g1s.normal_update(); bm_g1s.to_mesh(g01.data); bm_g1s.free(); g01.data.update()
    bh_g01 = du.make_watertight_body_head_proxy(b_posed, head_obj, name='_g01_bh_init')
    du.clear_mesh_outside_surface(g01, bh_g01, min_clearance_m=0.0095, max_search_m=0.048, smooth_iters=3, max_push_m=0.028)
    saved_arm0 = {v.index: v.co.copy() for v in g01.data.vertices if abs(v.co.x - sp_x0) > 0.28}
    du.clear_mesh_outside_surface(g01, bh_g01, min_clearance_m=0.0245, max_search_m=0.065, smooth_iters=3, z_bounds=(0.0, pel_z0 + 0.12))
    bpy.data.objects.remove(bh_g01, do_unlink=True)
    for vi_a0, co_a0 in saved_arm0.items(): g01.data.vertices[vi_a0].co = co_a0
    g01.data.update()
    wm.shape_g01_collar_and_drape(g01, b_posed, jpos, head_obj=head_obj)
    # Sew a clean undyed-linen placket backing tongue behind the lower half of the front V-slit (`z = nk_z - 0.20 .. nk_z - 0.115`)
    # and settle upper chest placket snugger to the sternum -> ZERO pitch-black interior canyon in solo, layered, & 5-build renders!
    nk_z0 = float(jpos['neck_01'].z)
    bm_pk1 = bmesh.new(); bm_pk1.from_mesh(g01.data); uv_pk1 = bm_pk1.loops.layers.uv.active
    bvh_bp0 = BVHTree.FromPolygons([v.co[:] for v in b_posed.data.vertices], [list(p.vertices) for p in b_posed.data.polygons])
    # Smoothly settle chest placket border closer to sternum so top V-slit reveals bright lit chest skin (no deep dark tunnel!)
    for vp1 in bm_pk1.verts:
        if abs(float(vp1.co.x) - sp_x0) < 0.055 and (nk_z0 - 0.21) < float(vp1.co.z) < (nk_z0 - 0.04) and float(vp1.co.y) < sp_y0 - 0.05:
            hb_s = bvh_bp0.ray_cast(Vector((vp1.co.x, -0.50, vp1.co.z)), Vector((0.0, 1.0, 0.0)), 0.60)[0]
            if hb_s is not None and float(vp1.co.y) < float(hb_s.y) - 0.011:
                wx_p = max(0.0, 1.0 - abs(float(vp1.co.x) - sp_x0) / 0.055)
                vp1.co.y = float(vp1.co.y) * (1.0 - 0.65 * wx_p) + (float(hb_s.y) - 0.011) * (0.65 * wx_p)
    # Build sewn linen gusset tongue closing the lower V-slit (`nk_z0 - 0.205 .. nk_z0 - 0.112`, `|x| <= 0.022`)
    n_gx, n_gz = 6, 8
    g_grid = []
    for iz in range(n_gz + 1):
        zz = (nk_z0 - 0.205) + (0.093) * (iz / float(n_gz))
        row_g = []
        for ix in range(n_gx + 1):
            xx = sp_x0 + (-0.022 + 0.044 * (ix / float(n_gx)))
            hb_g = bvh_bp0.ray_cast(Vector((xx, -0.50, zz)), Vector((0.0, 1.0, 0.0)), 0.60)[0]
            yy = (float(hb_g.y) - 0.0085) if hb_g is not None else (sp_y0 - 0.118)
            row_g.append(bm_pk1.verts.new(Vector((xx, yy, zz))))
        g_grid.append(row_g)
    for iz in range(n_gz):
        for ix in range(n_gx):
            fg = bm_pk1.faces.new((g_grid[iz][ix], g_grid[iz][ix + 1], g_grid[iz + 1][ix + 1], g_grid[iz + 1][ix]))
            fg.smooth = True; fg.material_index = 0
            if uv_pk1 is not None:
                u0, u1 = 0.48 + 0.04 * (ix / float(n_gx)), 0.48 + 0.04 * ((ix + 1) / float(n_gx))
                v0, v1 = 0.48 + 0.06 * (iz / float(n_gz)), 0.48 + 0.06 * ((iz + 1) / float(n_gz))
                for lp, uvc in zip(fg.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    lp[uv_pk1].uv = uvc
    bm_pk1.normal_update(); bm_pk1.to_mesh(g01.data); bm_pk1.free(); g01.data.update()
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
    # Seat `hw_1` antique brass eyelets & front leather X-lacing cleanly PROUD (`-3.8 mm` outside `g01` chest placket!)
    bvh_g1p = BVHTree.FromPolygons([v.co[:] for v in g01.data.vertices], [list(p.vertices) for p in g01.data.polygons])
    sp_xh1 = float(jpos['pelvis'].x)
    for v_h1 in hw_1.data.vertices:
        if abs(float(v_h1.co.x) - sp_xh1) < 0.065:
            h_pl = bvh_g1p.ray_cast(Vector((v_h1.co.x, -0.55, v_h1.co.z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]
            if h_pl is not None:
                v_h1.co.y = min(float(v_h1.co.y) - 0.0022, float(h_pl.y) - 0.0038)
            else:
                v_h1.co.y -= 0.0038
    hw_1.data.update()
    hw1_v0 = len(g01.data.vertices)
    bpy.ops.object.select_all(action='DESELECT')
    hw_1.select_set(True); g01.select_set(True); bpy.context.view_layer.objects.active = g01
    bpy.ops.object.join()

    uv_1 = garment_bake.check_contiguous_uv_charts(g01, per_material_slot=True, max_islands_by_slot={0: 12, 1: 32, 2: 32}, min_fill_by_slot={0: 0.45, 1: 0.0, 2: 0.0})
    wc.skin_ue5_garment(g01, b_posed, rig, jpos, mode='sleeved_torso', smooth_iters=6)
    # `sleeved_torso` strips `upperarm_*` weights from `torso`/`shoulder_cap` verts outside `sleeve_l`/`sleeve_r`,
    # leaving the anterior armpit/deltoid (`x = ±0.15..0.24`) at 0% upperarm while `b_posed` directly underneath has
    # 51% upperarm -> directly sample full unfiltered `b_posed` skin weights across the shoulder/armpit crease
    # (`|x| >= ua_span1 - 0.045, z >= ua_z1 - 0.24`) so lowering arms `-21°` moves `g01` in 1:1 lockstep with the skin!
    ua_span1 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    ua_z1_sk = float(jpos['upperarm_l'].z)
    sp_x1, sp_y1, nk_z1, pel_z1 = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    rig_bset1 = {b.name for b in rig.data.bones}
    ax_ids1 = [
        v.index for v in g01.data.vertices
        if abs(float(v.co.x) - sp_x1) >= ua_span1 - 0.045
        and float(v.co.z) >= ua_z1_sk - 0.26
    ]
    if ax_ids1:
        ax_pts1 = np.array([g01.data.vertices[i].co[:] for i in ax_ids1], dtype=np.float64)
        bn_ax, rw_ax = wc._sample_bvh_skin_weights(ax_pts1, b_posed, lambda n: n in rig_bset1, 8)
        vg_map1 = {vg.name: vg for vg in g01.vertex_groups}
        for vi_ax, wm_ax in zip(ax_ids1, rw_ax):
            if not wm_ax:
                continue
            for g in list(g01.data.vertices[vi_ax].groups):
                if g01.vertex_groups[g.group].name in rig_bset1:
                    g01.vertex_groups[g.group].remove([vi_ax])
            for gi_ax, wv_ax in wm_ax.items():
                if wv_ax > 1e-5:
                    bn_cur = bn_ax[gi_ax]
                    vg_cur = vg_map1.get(bn_cur) or g01.vertex_groups.new(name=bn_cur)
                    vg_map1[bn_cur] = vg_cur
                    vg_cur.add([vi_ax], float(wv_ax), 'REPLACE')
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
    hw1_skip = set(range(hw1_v0, len(g01.data.vertices)))
    # Clear `g01` cloth cleanly outside the seamless watertight `b_master + head_obj` surface across ALL builds (ZERO open-neck collar teleport!)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0068, compression_weights=cw_g01, include_basis=True, skip_verts=hw1_skip, head_obj=head_obj)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0340, compression_weights=cw_g01, include_basis=True, z_bounds=(0.0, pel_z1 + 0.14), max_abs_x=0.30, skip_verts=hw1_skip)
    # Smooth waist-to-ribcage transition (`pel_z1 + 0.02 .. pel_z1 + 0.28`, 22 passes) AFTER `z_bounds` clearance (erases side-waist ledges!)
    # AND give rear armpit `+10 mm` ease on Basis+morphs so `-21°` relaxed-arm pose NEVER shows a rear armpit skin sliver!
    adj_g1: list[list[int]] = [[] for _ in range(hw1_v0)]
    for e_g1 in g01.data.edges:
        if e_g1.vertices[0] < hw1_v0 and e_g1.vertices[1] < hw1_v0:
            adj_g1[e_g1.vertices[0]].append(e_g1.vertices[1]); adj_g1[e_g1.vertices[1]].append(e_g1.vertices[0])
    b_g1k = g01.data.shape_keys.key_blocks['Basis']
    w_sm_g1 = [i for i in range(hw1_v0) if (pel_z1 + 0.01) < float(b_g1k.data[i].co.z) < (pel_z1 + 0.30) and abs(float(b_g1k.data[i].co.x) - sp_x1) < 0.27 and adj_g1[i]]
    ua_z1 = float(jpos['upperarm_l'].z)
    ua_y1 = float(jpos['upperarm_l'].y)
    for kb_g1 in g01.data.shape_keys.key_blocks:
        for _ in range(22):
            nxt_w1 = {i: Vector((kb_g1.data[i].co.x * 0.60 + (sum(kb_g1.data[nb].co.x for nb in adj_g1[i]) / len(adj_g1[i])) * 0.40, kb_g1.data[i].co.y * 0.65 + (sum(kb_g1.data[nb].co.y for nb in adj_g1[i]) / len(adj_g1[i])) * 0.35, kb_g1.data[i].co.z)) for i in w_sm_g1}
            for i, p_w1 in nxt_w1.items(): kb_g1.data[i].co = p_w1
        for i in range(hw1_v0):
            pb1 = b_g1k.data[i].co
            ax_p1 = abs(float(pb1.x) - sp_x1)
            if (ua_span1 - 0.075) < ax_p1 < (ua_span1 + 0.115) and (ua_z1 - 0.210) < float(pb1.z) < (ua_z1 + 0.090):
                # Ease BOTH anterior AND posterior armpits/bicep smoothly outward relative to ACTUAL arm centerline `ua_y1`
                # (`+0.039`, NEVER `sp_y1` which sits in front of the arm and pushed front bicep vertices INWARD!)
                wx_e = math.sin(math.pi * min(max((ax_p1 - (ua_span1 - 0.075)) / 0.190, 0.0), 1.0))
                wz_e = math.sin(math.pi * min(max((float(pb1.z) - (ua_z1 - 0.210)) / 0.300, 0.0), 1.0))
                w_e = wx_e * wz_e
                if float(pb1.y) >= ua_y1:
                    kb_g1.data[i].co.y += 0.011 * w_e
                else:
                    kb_g1.data[i].co.y -= 0.012 * w_e
        if kb_g1.name == 'Basis':
            for i in range(hw1_v0): g01.data.vertices[i].co = kb_g1.data[i].co.copy()
    g01.data.update()
    hco_w1.clear_forearm_cuffs_all_builds(g01, b_master, jpos, cuff_lip_v0=0, cuff_lip_v1=0, min_clr=0.0095)
    rh.seal_g01_wrist_cuffs_and_m000_collar(g01, b_master, jpos, head_obj=head_obj)
    # Re-seat `hw_1` antique brass eyelets & brown leather X-lacing strictly `-4.5 mm` PROUD (`-Y`) of the FINAL `g01`
    # chest placket across `Basis` & EVERY `(M, F)` shape key so crisscross lacing NEVER sinks behind the linen placket!
    g01.data.calc_loop_triangles()
    g01_cloth_tris = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in g01.data.loop_triangles
        if lt.vertices[0] < hw1_v0 and lt.vertices[1] < hw1_v0 and lt.vertices[2] < hw1_v0
    ]
    if g01_cloth_tris and g01.data.shape_keys is not None:
        g01_kbs = g01.data.shape_keys.key_blocks
        for bn_hw in ('Basis', *wc.CORNER_BUILDS, 'M050_F100'):
            kb_hw = g01_kbs.get(bn_hw)
            if kb_hw is None:
                continue
            bvh_cl = BVHTree.FromPolygons([pt.co[:] for pt in kb_hw.data], g01_cloth_tris, all_triangles=True)
            for vi_h in range(hw1_v0, len(g01.data.vertices)):
                ph = kb_hw.data[vi_h].co
                h_pl = bvh_cl.ray_cast(Vector((ph.x, -0.60, ph.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if h_pl is not None:
                    ph.y = min(float(ph.y), float(h_pl.y) - 0.0045)
                if bn_hw == 'Basis':
                    g01.data.vertices[vi_h].co = ph.copy()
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
    # Keep bottom-center front placket hem intact (`z > pel_z2 + 0.145` -> ZERO rectangular bottom-center hem cutout!)
    br_f2 = [f for f in bm_pl2.faces if f.calc_center_median().y < sp_y2 - 0.04 and abs(f.calc_center_median().x - sp_x2) < 0.013 and (pel_z2 + 0.145) < f.calc_center_median().z < (nk_z2 - 0.04)]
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
    # Restrict vertical `+Z` clearance strictly to outer shoulder straps (`|x| > 0.105`, max push `<= 8 mm`) so inner
    # neckline & `Slot 1` rolled leather collar binding NEVER launch upward into jagged shoulder shards or detached ribbons!
    g1_tris2 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (host_g01.data.calc_loop_triangles() or host_g01.data.loop_triangles)]
    ua_z2, vg_l2 = float(jpos['upperarm_l'].z), g02.vertex_groups.get('lip_return')
    lip_chk2 = {v.index for v in g02.data.vertices if vg_l2 and any(g.group == vg_l2.index and g.weight > 0.1 for g in v.groups)}
    s0_vs2 = {vi for p in g02.data.polygons if p.material_index == 0 for vi in p.vertices if vi < hw2_v0}
    s1_only2 = {vi for p in g02.data.polygons if p.material_index == 1 for vi in p.vertices if vi < hw2_v0} - s0_vs2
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
            clr_y = 0.0085 if vi2 in lip_chk2 else 0.0130
            if float(p2.z) <= ua_z2 - 0.22 or abs(float(p2.x) - sp_x2) > 0.245: continue
            if float(p2.y) < sp_y2 - 0.005:
                hf = bvh_1k.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf is not None and float(hf.y) < float(p2.y) + clr_y and (float(p2.y) - float(hf.y)) < 0.055: p2.y = float(hf.y) - clr_y
            elif float(p2.y) > sp_y2 + 0.005:
                hb = bvh_1k.ray_cast(Vector((p2.x, 0.60, p2.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if hb is not None and float(hb.y) > float(p2.y) - clr_y and (float(hb.y) - float(p2.y)) < 0.055: p2.y = float(hb.y) + clr_y
            if float(p2.z) > ua_z2 + 0.015 and abs(float(p2.x) - sp_x2) > 0.105 and vi2 not in s1_only2:
                hz = bvh_1k.ray_cast(Vector((p2.x, p2.y, nk_z2 + 0.25)), Vector((0.0, 0.0, -1.0)), 0.45)[0]
                if hz is not None and float(hz.z) > float(p2.z) - clr_y and (float(hz.z) - float(p2.z)) < 0.025:
                    p2.z = min(float(p2.z) + 0.008, float(hz.z) + clr_y)
        for _ in range(10):
            nxt_s2 = {i: kb_g2.data[i].co.lerp(sum((kb_g2.data[j].co for j in adj2[i]), Vector()) / float(len(adj2[i])), 0.42) for i in range(hw2_v0) if adj2[i] and float(kb_g2.data[i].co.z) > ua_z2 - 0.18}
            for i, co_s2 in nxt_s2.items():
                kb_g2.data[i].co = co_s2
        # Final POST-SMOOTH front/back Y-only clearance outside `host_g01` on EVERY build (eliminates `M000-F000` cream chest pokes
        # WITHOUT launching collar/shoulder vertices upward into spikes!), then pull upper `Slot 1` collar binding flush to `Slot 0`!
        for vi2 in range(hw2_v0):
            p2 = kb_g2.data[vi2].co
            clr_y2 = 0.0095 if vi2 in lip_chk2 else 0.0135
            if float(p2.z) <= ua_z2 - 0.22 or abs(float(p2.x) - sp_x2) > 0.245: continue
            if float(p2.y) < sp_y2 - 0.005:
                hf = bvh_1k.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf is not None and float(hf.y) < float(p2.y) + clr_y2 and (float(p2.y) - float(hf.y)) < 0.065: p2.y = float(hf.y) - clr_y2
            elif float(p2.y) > sp_y2 + 0.005:
                hb = bvh_1k.ray_cast(Vector((p2.x, 0.60, p2.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if hb is not None and float(hb.y) > float(p2.y) - clr_y2 and (float(hb.y) - float(p2.y)) < 0.065: p2.y = float(hb.y) + clr_y2
        # Clamp upper `Slot 1` (`lip_return`/binding) verts (`z > ua_z2 - 0.04`) flush to nearest `Slot 0` quilted shoulder rim -> 0 detached collar shards!
        s0_hi = [i for i in s0_vs2 if float(kb_g2.data[i].co.z) > ua_z2 - 0.06]
        if s0_hi and s1_only2:
            s0_pts = np.array([kb_g2.data[i].co[:] for i in s0_hi], dtype=np.float64)
            z_sh_cap = float(np.percentile(s0_pts[:, 2], 97)) + 0.002
            for vi1 in s1_only2:
                p1_c = kb_g2.data[vi1].co
                if float(p1_c.z) > ua_z2 - 0.04:
                    ni = int(np.argmin(np.sum((s0_pts - np.array(p1_c[:], dtype=np.float64)) ** 2, axis=1)))
                    p_ref = Vector(s0_pts[ni].tolist())
                    if (p1_c - p_ref).length > 0.006:
                        kb_g2.data[vi1].co = p_ref + (p1_c - p_ref).normalized() * 0.005
                    if float(kb_g2.data[vi1].co.z) > min(float(p_ref.z) + 0.003, z_sh_cap):
                        kb_g2.data[vi1].co.z = min(float(p_ref.z) + 0.003, z_sh_cap)
        # Smooth upper collar/shoulder rim 6 final passes so binding & quilted shoulders blend seamlessly!
        for _ in range(6):
            nxt_c2 = {i: kb_g2.data[i].co.lerp(sum((kb_g2.data[j].co for j in adj2[i]), Vector()) / float(len(adj2[i])), 0.35) for i in range(hw2_v0) if adj2[i] and float(kb_g2.data[i].co.z) > ua_z2 + 0.01}
            for i, co_c2 in nxt_c2.items():
                kb_g2.data[i].co = co_c2
        if bnm2 == 'Basis':
            for vi2 in range(hw2_v0): g02.data.vertices[vi2].co = kb_g2.data[vi2].co.copy()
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
    # Preserve `v2/work/g04/g04-tailored.blend`'s exact crisp `BEFORE (Nov 25)` sculpted leather boots, flat soles,
    # defined heel block, folded straight cuff, single strap, and brass ankle buckle (NEVER inflate sausage rings or
    # rocker-curve soles with `sculpt_g04_boot_cuff_and_buckle` / `sharpen_g04_soles`!)
    z_top4 = max(v.co.z for v in g04.data.vertices)
    z_ft4 = float(jpos['foot_l'].z)
    # Clear ONLY the top 5.5 cm unmasked calf cuff (`2.5 mm`), keeping structured vamp & toebox 100% crisp!
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0025, max_search_m=0.042, smooth_iters=1, z_bounds=(z_top4 - 0.055, z_top4 + 0.02))
    # Keep existing single brass buckle cleanly proud (`+2.5 mm` outside leather strap)
    bvh_4p = BVHTree.FromPolygons([v.co[:] for v in g04.data.vertices], [list(p.vertices) for p in g04.data.polygons])
    for vh4 in hw_4.data.vertices:
        sd4 = 'l' if vh4.co.x >= float(jpos['pelvis'].x) else 'r'
        c4 = Vector((float(jpos[f'foot_{sd4}'].x), float(jpos[f'foot_{sd4}'].y), float(vh4.co.z)))
        r4 = Vector((vh4.co.x - c4.x, vh4.co.y - c4.y, 0.0))
        if r4.length > 0.025:
            rd4 = r4.normalized()
            h4 = bvh_4p.ray_cast(c4 + rd4 * 0.22, -rd4, 0.22)[0]
            if h4 is not None:
                rs4 = float((h4 - c4).dot(rd4))
                if r4.length < rs4 + 0.0030:
                    vh4.co.x, vh4.co.y = c4.x + rd4.x * (rs4 + 0.0030), c4.y + rd4.y * (rs4 + 0.0030)
    hw_4.data.update()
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
    # Lock structured boot feet (`z < foot_l.z + 0.045`) to pure rigid per-foot translation across `(M, F)` morphs
    # with a smooth `12 cm` calf transition ramp so `F100` boots stay crisp leather instead of ballooning into galoshes!
    b_kb4 = g04.data.shape_keys.key_blocks['Basis']
    sp_x4b = float(jpos['pelvis'].x)
    for bn4 in (*wc.CORNER_BUILDS, 'M050_F100'):
        if (kb4 := g04.data.shape_keys.key_blocks.get(bn4)) is not None:
            for sd4 in ('l', 'r'):
                is_l4 = sd4 == 'l'
                ft_ids4 = [i for i, pt in enumerate(b_kb4.data) if float(pt.co.z) < z_ft4 + 0.045 and ((float(pt.co.x) >= sp_x4b) == is_l4)]
                if ft_ids4:
                    d_med4 = Vector((
                        float(np.median([kb4.data[i].co.x - b_kb4.data[i].co.x for i in ft_ids4])),
                        float(np.median([kb4.data[i].co.y - b_kb4.data[i].co.y for i in ft_ids4])),
                        0.0,
                    ))
                    for i in ft_ids4:
                        p_n4 = b_kb4.data[i].co + d_med4
                        p_n4.z = max(0.0, float(b_kb4.data[i].co.z))
                        kb4.data[i].co = p_n4
                    for i, pt in enumerate(b_kb4.data):
                        zb4 = float(pt.co.z)
                        if ((float(pt.co.x) >= sp_x4b) == is_l4) and (z_ft4 + 0.045) <= zb4 < (z_ft4 + 0.165):
                            t4 = (zb4 - (z_ft4 + 0.045)) / 0.120
                            w4 = t4 * t4 * (3.0 - 2.0 * t4)
                            kb4.data[i].co = (pt.co + d_med4).lerp(kb4.data[i].co, w4)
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
    # Clamp `g03` `(M, F)` lower-leg morphs below `z_cuff` strictly INSIDE `host_g04`'s matching build boot shaft so
    # additive `M050_F100 + tucked_in_boots` NEVER pokes dark trouser cloth out the inner ankle/heel of `g04`!
    host_g04_sk = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',), keep_shape_keys=True)['SK_g04_ScoutBoots']
    host_g04_sk.data.calc_loop_triangles()
    g4_l_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x >= sp_x3]
    g4_r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x < sp_x3]
    for bn3 in (*wc.CORNER_BUILDS, 'M050_F100'):
        kb3_m = g03.data.shape_keys.key_blocks.get(bn3)
        kb4_m = host_g04_sk.data.shape_keys.key_blocks.get(bn3) if host_g04_sk.data.shape_keys else None
        if kb3_m is None or kb4_m is None:
            continue
        pts4 = [pt.co[:] for pt in kb4_m.data]
        bvh4_l = BVHTree.FromPolygons(pts4, g4_l_tris, all_triangles=True)
        bvh4_r = BVHTree.FromPolygons(pts4, g4_r_tris, all_triangles=True)
        for i3 in range(len(kb_b3.data)):
            zb3 = float(kb_b3.data[i3].co.z)
            if zb3 >= z_cuff + 0.015:
                continue
            t_in = min(max((z_cuff + 0.015 - zb3) / 0.065, 0.0), 1.0)
            w_in = t_in * t_in * (3.0 - 2.0 * t_in)
            # Additive evaluated position when BOTH `bn3` and `tucked_in_boots` are active
            p_eval = kb3_m.data[i3].co + (kb_tk3.data[i3].co - kb_b3.data[i3].co)
            is_l3 = float(kb_b3.data[i3].co.x) >= sp_x3
            ctr3 = wt._leg_axis_point(float(p_eval.z), jpos, 'l' if is_l3 else 'r')
            # Shift leg axis center by the boot's own foot shift (`median` delta near sole)
            rad3 = Vector((p_eval.x - ctr3.x, p_eval.y - ctr3.y, 0.0))
            if rad3.length > 0.018:
                rdir3 = rad3.normalized()
                bvh4_s = bvh4_l if is_l3 else bvh4_r
                hit4 = bvh4_s.ray_cast(ctr3 + rdir3 * 0.22, -rdir3, 0.22)[0]
                if hit4 is not None:
                    r_lim4 = max(0.018, float((hit4 - ctr3).dot(rdir3)) - 0.018)
                    if rad3.length > r_lim4:
                        rn3 = rad3.length * (1.0 - w_in) + r_lim4 * w_in
                        delta_pull = Vector((ctr3.x + rdir3.x * rn3 - p_eval.x, ctr3.y + rdir3.y * rn3 - p_eval.y, 0.0))
                        kb3_m.data[i3].co += delta_pull
    bpy.data.objects.remove(host_g04_sk, do_unlink=True)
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
    h_fbx5 = body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, b_posed_5, jpos, head_obj_5 = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=h_fbx5 if h_fbx5.is_file() else None,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0},
    )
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
    # Weld coincident panel seam vertices (`dist=1.4 mm`, preserving per-loop UVs!) AND weld ONLY the tight rear
    # hood/collar join (`|x| < 0.16, dist=7.5 mm`) so ZERO rear-hood pinholes appear and ZERO outer-shoulder folds pinch!
    bmesh.ops.remove_doubles(bm_h5, verts=list(bm_h5.verts), dist=0.0014)
    upper_b_vs = [v for v in bm_h5.verts if v.is_boundary and float(v.co.z) > pel_z5 + 0.34 and abs(float(v.co.x) - sp_x5) < 0.16]
    if len(upper_b_vs) >= 4:
        bmesh.ops.remove_doubles(bm_h5, verts=upper_b_vs, dist=0.0075)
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
        du.clear_mesh_outside_surface(ck_o, o21_5, min_clearance_m=0.012, max_search_m=0.085, smooth_iters=4, z_bounds=(pel_z5 + 0.08, neck_z5 + 0.04))
        for vi_h in ck_hood_set:
            vh = ck_o.data.vertices[vi_h]
            if abs(float(vh.co.x) - sp_x5) < 0.15:
                if float(vh.co.y) < sp_y5 + 0.024: vh.co.y = sp_y5 + 0.024
                if float(vh.co.z) > neck_z5 + 0.008: vh.co.z = neck_z5 + 0.008
        ck_o.data.update()
    # Keep `o21_5` (`21°`-posed `g01`) alive until AFTER collar/shoulder smoothing so final post-smooth clearance covers 21° sleeves!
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
    # Keep `F100` front cloak collar lifted & forward over `g01`/`g02` inner neckline so ZERO linen/vest tabs peek above!
    for bn_f1 in ('M000_F100', 'M050_F100', 'M100_F100'):
        if (kb_f1 := ren_o.data.shape_keys.key_blocks.get(bn_f1)) is not None:
            for iv_f1 in range(clasp_start):
                pf = kb_f1.data[iv_f1].co
                if pf.z > neck_z5 - 0.18 and pf.y < sp_y5 + 0.06 and abs(pf.x - sp_x5) < 0.22:
                    wf1 = min(max((pf.z - (neck_z5 - 0.18)) / 0.08, 0.0), 1.0)
                    wx1 = 1.0 - min(max((abs(pf.x - sp_x5) - 0.06) / 0.16, 0.0), 1.0)
                    pf.z += 0.016 * wf1 * wx1; pf.y -= 0.024 * wf1 * wx1
    wm.clear_morphs_host(sim_o, host_g01, min_clr=0.012, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(sim_o, host_g02, min_clr=0.014, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(ren_o, host_g01, min_clr=0.012, skip_v=clasp_skip, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(ren_o, host_g02, min_clr=0.014, skip_v=clasp_skip, include_basis=True, smooth_iters=4)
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
                    kb_ck.data[iv_c].co.x += math.copysign(0.008 * w_slv, xb - sp_x5)
                    kb_ck.data[iv_c].co.y += 0.008 * w_slv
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
    # Final post-smooth outward clearance of `g05` over unposed `host_g01`/`host_g02` (ALL builds) AND `21°`-posed `o21_5`
    # + smooth lower-cloak drape fairing (kills angular calf kink in left profile!) + flush-seated brass clasp!
    wm.clear_morphs_host(sim_o, host_g01, min_clr=0.016, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(sim_o, host_g02, min_clr=0.016, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(ren_o, host_g01, min_clr=0.016, skip_v=clasp_skip, include_basis=True, smooth_iters=4)
    wm.clear_morphs_host(ren_o, host_g02, min_clr=0.016, skip_v=clasp_skip, include_basis=True, smooth_iters=4)
    # Also clear `g05` front/shoulder collar directly outside `b_master + head_obj` across ALL 5 builds so slim
    # `M000-F000` collarbone skin above `g01`'s V-neckline NEVER pokes through the cloak collar next to the brass clasp!
    import ue5_armor_helpers as ah5
    ah5.enforce_all_build_body_clearance(ren_o, b_master, min_clearance_m=0.0145, include_basis=True, z_bounds=(neck_z5 - 0.24, neck_z5 + 0.06), skip_verts=clasp_skip, head_obj=head_obj_5)
    ah5.enforce_all_build_body_clearance(sim_o, b_master, min_clearance_m=0.0145, include_basis=True, z_bounds=(neck_z5 - 0.24, neck_z5 + 0.06), head_obj=head_obj_5)
    if (kb_m0 := ren_o.data.shape_keys.key_blocks.get('M000_F000')) is not None:
        for iv_m0 in range(clasp_start):
            pm0 = kb_m0.data[iv_m0].co
            if (neck_z5 - 0.18) < float(pm0.z) < (neck_z5 - 0.03) and float(pm0.y) < sp_y5 + 0.01 and abs(float(pm0.x) - sp_x5) < 0.15:
                wm0 = max(0.0, 1.0 - abs(float(pm0.x) - sp_x5) / 0.15)
                # Gently ease slim `M000-F000` front collar forward (`-6 mm` only, NO `-14 mm` downward crush that tangles lapels!)
                pm0.y -= 0.006 * wm0
    # Explicit per-build front-collar (-Y) & upper-shoulder (+Z) raycast clearance against BOTH `host_g01` and `host_g02`
    # -> eliminates cream tunic/vest collar pokes on `M000-F000`, `M050-F100`, AND `M100-F100`!
    host_g01.data.calc_loop_triangles(); host_g02.data.calc_loop_triangles()
    h1_tris5 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g01.data.loop_triangles]
    h2_tris5 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g02.data.loop_triangles]
    for ck_cu5, v_lim5 in ((sim_o, len(sim_o.data.vertices)), (ren_o, clasp_start)):
        adj_dr5: list[list[int]] = [[] for _ in range(v_lim5)]
        for e_d5 in ck_cu5.data.edges:
            if e_d5.vertices[0] < v_lim5 and e_d5.vertices[1] < v_lim5:
                adj_dr5[e_d5.vertices[0]].append(e_d5.vertices[1]); adj_dr5[e_d5.vertices[1]].append(e_d5.vertices[0])
        b_ck5 = ck_cu5.data.shape_keys.key_blocks['Basis']
        lower_dr5 = [i for i in range(v_lim5) if float(b_ck5.data[i].co.z) < pel_z5 + 0.14 and adj_dr5[i]]
        upper_co5 = [i for i in range(v_lim5) if float(b_ck5.data[i].co.z) > neck_z5 - 0.22 and adj_dr5[i]]
        for bnm5 in ('Basis', *wc.CORNER_BUILDS, 'M050_F100'):
            kb5 = ck_cu5.data.shape_keys.key_blocks.get(bnm5)
            kb_h1 = host_g01.data.shape_keys.key_blocks.get(bnm5) if host_g01.data.shape_keys else None
            kb_h2 = host_g02.data.shape_keys.key_blocks.get(bnm5) if host_g02.data.shape_keys else None
            if kb5 is None: continue
            bvhs5 = []
            if kb_h1 is not None: bvhs5.append(BVHTree.FromPolygons([pt.co[:] for pt in kb_h1.data], h1_tris5, all_triangles=True))
            if kb_h2 is not None: bvhs5.append(BVHTree.FromPolygons([pt.co[:] for pt in kb_h2.data], h2_tris5, all_triangles=True))
            for iv5 in upper_co5:
                p5 = kb5.data[iv5].co
                for bvh_h in bvhs5:
                    if float(p5.y) < sp_y5 + 0.04 and abs(float(p5.x) - sp_x5) < 0.24:
                        hf5 = bvh_h.ray_cast(Vector((p5.x, -0.60, p5.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                        if hf5 is not None and float(p5.y) > float(hf5.y) - 0.0155 and (float(p5.y) - float(hf5.y)) < 0.065:
                            p5.y = float(hf5.y) - 0.0155
                    if float(p5.z) > neck_z5 - 0.14:
                        hz5 = bvh_h.ray_cast(Vector((p5.x, p5.y, neck_z5 + 0.25)), Vector((0.0, 0.0, -1.0)), 0.45)[0]
                        if hz5 is not None and float(p5.z) < float(hz5.z) + 0.015 and (float(hz5.z) - float(p5.z)) < 0.055:
                            p5.z = float(hz5.z) + 0.015
            # Smooth upper collar 8 passes & lower drape 36 passes (eliminates angular calf bend kink in side profile!)
            for _ in range(8):
                nxt_u5 = {i: kb5.data[i].co.lerp(sum((kb5.data[j].co for j in adj_dr5[i]), Vector()) / float(len(adj_dr5[i])), 0.35) for i in upper_co5}
                for i, co_n in nxt_u5.items(): kb5.data[i].co = co_n
            # Post-smooth final safety clearance on `F100` lateral neck/clavicle ring so smoothing NEVER pulls the green
            # cloak inner collar rim back inside `g01` cream linen collar / X-lacing or `g02` vest shoulders!
            if 'F100' in bnm5:
                for _pass_f100 in range(2):
                    for iv5 in upper_co5:
                        p5 = kb5.data[iv5].co
                        if float(p5.z) > neck_z5 - 0.175 and abs(float(p5.x) - sp_x5) < 0.24:
                            for bvh_h in bvhs5:
                                if float(p5.y) < sp_y5 + 0.055:
                                    hf5 = bvh_h.ray_cast(Vector((p5.x, -0.60, p5.z)), Vector((0.0, 1.0, 0.0)), 0.72)[0]
                                    if hf5 is not None and float(p5.y) > float(hf5.y) - 0.0155 and (float(p5.y) - float(hf5.y)) < 0.075:
                                        p5.y = float(hf5.y) - 0.0155
                                hz5 = bvh_h.ray_cast(Vector((p5.x, p5.y, neck_z5 + 0.25)), Vector((0.0, 0.0, -1.0)), 0.45)[0]
                                if hz5 is not None and float(p5.z) < float(hz5.z) + 0.0145 and (float(hz5.z) - float(p5.z)) < 0.065:
                                    p5.z = float(hz5.z) + 0.0145
                                lh5, nh5, _, dh5 = bvh_h.find_nearest(p5[:])
                                if lh5 is not None and nh5 is not None and dh5 < 0.028:
                                    rad_c5 = Vector((float(p5.x) - sp_x5, float(p5.y) - sp_y5, 0.45 * max(float(p5.z) - (neck_z5 - 0.18), 0.0)))
                                    if rad_c5.length > 1e-4 and float(nh5.dot(rad_c5)) > 0.0 and float((p5 - lh5).dot(nh5)) < 0.0135:
                                        kb5.data[iv5].co = lh5 + nh5 * 0.0135
                    if _pass_f100 == 0:
                        for _ in range(2):
                            nxt_f5 = {i: kb5.data[i].co.lerp(sum((kb5.data[j].co for j in adj_dr5[i]), Vector()) / float(len(adj_dr5[i])), 0.25) for i in upper_co5}
                            for i, co_n in nxt_f5.items(): kb5.data[i].co = co_n
            for _ in range(36):
                nxt_l5 = {}
                for i in lower_dr5:
                    avg_l = sum((kb5.data[j].co for j in adj_dr5[i]), Vector()) / float(len(adj_dr5[i]))
                    nxt_l5[i] = Vector((kb5.data[i].co.x * 0.85 + avg_l.x * 0.15, kb5.data[i].co.y * 0.55 + avg_l.y * 0.45, kb5.data[i].co.z))
                for i, co_l in nxt_l5.items(): kb5.data[i].co = co_l
            if bnm5 == 'Basis':
                for i in range(v_lim5): ck_cu5.data.vertices[i].co = kb5.data[i].co.copy()
        ck_cu5.data.update()
    for ck_p21, v_lim21 in ((sim_o, len(sim_o.data.vertices)), (ren_o, clasp_start)):
        b_kb21 = ck_p21.data.shape_keys.key_blocks['Basis']
        tmp_21 = ck_p21.copy(); tmp_21.data = ck_p21.data.copy(); tmp_21.shape_key_clear(); bpy.context.collection.objects.link(tmp_21)
        for vi_2 in range(len(tmp_21.data.vertices)):
            tmp_21.data.vertices[vi_2].co = b_kb21.data[vi_2].co.copy()
        tmp_21.data.update()
        du.clear_mesh_outside_surface(tmp_21, o21_5, min_clearance_m=0.016, max_search_m=0.095, smooth_iters=4, z_bounds=(pel_z5 + 0.04, neck_z5 + 0.06))
        for vi_2 in range(v_lim21):
            d21 = tmp_21.data.vertices[vi_2].co - b_kb21.data[vi_2].co
            if d21.length > 1e-5:
                for kb_2 in ck_p21.data.shape_keys.key_blocks:
                    kb_2.data[vi_2].co += d21
                ck_p21.data.vertices[vi_2].co = b_kb21.data[vi_2].co.copy()
        bpy.data.objects.remove(tmp_21, do_unlink=True)
        ck_p21.data.update()
    bpy.data.objects.remove(o21_5, do_unlink=True)
    rh.pin_g05_clasp_to_collar_all_builds(ren_o, clasp_start, jpos, host_g02=host_g02)
    # Seat brass ring-pin clasp 100% FLUSH into the cleared green wool collar on EVERY build (`max_y = wool_y + 3 mm`,
    # ZERO floating air gap in side profile view!)
    ren_o.data.calc_loop_triangles()
    wool_tris5 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in ren_o.data.loop_triangles if lt.vertices[0] < clasp_start and lt.vertices[1] < clasp_start and lt.vertices[2] < clasp_start]
    if wool_tris5 and clasp_start < len(ren_o.data.vertices):
        for kb_cl in ren_o.data.shape_keys.key_blocks:
            bvh_w5 = BVHTree.FromPolygons([pt.co[:] for pt in kb_cl.data], wool_tris5, all_triangles=True)
            cl_pts = [kb_cl.data[iv].co for iv in range(clasp_start, len(ren_o.data.vertices))]
            cl_z = sum(float(p.z) for p in cl_pts) / float(len(cl_pts))
            cl_max_y = max(float(p.y) for p in cl_pts)
            w_hits = [float(hw.y) for dx_w in (-0.016, 0.0, 0.016) if (hw := bvh_w5.ray_cast(Vector((sp_x5 + dx_w, -0.55, cl_z)), Vector((0.0, 1.0, 0.0)), 0.65)[0]) is not None]
            if w_hits:
                # Seat brass brooch cleanly proud (`-0.8 mm` in front of wool collar -> ZERO dark clipping spot beneath brooch!)
                dy_seat = (min(w_hits) - 0.0008) - cl_max_y
                for iv_cl in range(clasp_start, len(ren_o.data.vertices)):
                    kb_cl.data[iv_cl].co.y += dy_seat
                    if kb_cl.name == 'Basis':
                        ren_o.data.vertices[iv_cl].co = kb_cl.data[iv_cl].co.copy()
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
