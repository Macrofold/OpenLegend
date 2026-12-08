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
import garment_bake, garment_body, ue5_donor_upgrade as du, ue5_rig_hygiene as rh, ue5_wardrobe_core as wc, ue5_wardrobe_templates as wt, ue5_wayfarer_lower as wl, ue5_wayfarer_maps as wm  # noqa: E402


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
    brass_maps = wm.ensure_wayfarer_brass_maps(tex_dir)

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
        if abs(float(v.co.x) - sp_x1) >= ua_span1 + 0.016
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
    # Match lower `g01` tunic skirt (`z < pel_z1 + 0.02` in front, `z < pel_z1 - 0.015` in back) to `b_posed` thigh weights
    # so high-knee Run & DeepSquat lift the front linen skirt 1:1 over `SK_g03_Trousers` (ZERO dark brown trouser bleed!)
    sk_ids1 = [v.index for v in g01.data.vertices if float(v.co.z) < pel_z1 + 0.025 and abs(float(v.co.x) - sp_x1) < 0.28]
    if sk_ids1:
        sk_pts1 = np.array([g01.data.vertices[i].co[:] for i in sk_ids1], dtype=np.float64)
        bn_sk, rw_sk = wc._sample_bvh_skin_weights(sk_pts1, b_posed, lambda n: n in rig_bset1, 8)
        vg_map1 = {vg.name: vg for vg in g01.vertex_groups}
        for vi_sk, wm_sk in zip(sk_ids1, rw_sk):
            if not wm_sk: continue
            is_front_sk = float(g01.data.vertices[vi_sk].co.y) < sp_y1 + 0.015
            z_start = (pel_z1 + 0.025) if is_front_sk else (pel_z1 - 0.015)
            z_span = 0.11 if is_front_sk else 0.14
            t_sk = min(max((z_start - float(g01.data.vertices[vi_sk].co.z)) / z_span, 0.0), 1.0)
            if t_sk <= 1e-4: continue
            w_sk = (1.00 if is_front_sk else 0.90) * t_sk * t_sk * (3.0 - 2.0 * t_sk)
            cur_w = {g01.vertex_groups[g.group].name: float(g.weight) for g in g01.data.vertices[vi_sk].groups if g01.vertex_groups[g.group].name in rig_bset1}
            for g in list(g01.data.vertices[vi_sk].groups):
                if g01.vertex_groups[g.group].name in rig_bset1: g01.vertex_groups[g.group].remove([vi_sk])
            comb: dict[str, float] = {}
            for k_n, k_v in cur_w.items(): comb[k_n] = comb.get(k_n, 0.0) + k_v * (1.0 - w_sk)
            for gi_s, wv_s in wm_sk.items(): comb[bn_sk[gi_s]] = comb.get(bn_sk[gi_s], 0.0) + float(wv_s) * w_sk
            top8 = sorted(comb.items(), key=lambda kv: kv[1], reverse=True)[:8]
            tw8 = sum(v for _, v in top8)
            for k_n, k_v in top8:
                if k_v > 1e-5 and tw8 > 1e-5:
                    vg_c = vg_map1.get(k_n) or g01.vertex_groups.new(name=k_n); vg_map1[k_n] = vg_c
                    vg_c.add([vi_sk], k_v / tw8, 'REPLACE')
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
    rh.fold_unposed_helper_weights(g01, rig, mid_x=sp_x1, preserve_all_rig_bones=True)
    m_1 = wc.transfer_multibuild_morphs_from_body(
        g01, b_master, clearance_m=0.0105, compression_weights={'compress_waist_belt': 0.5, 'compress_cuff_wrist': 0.0, 'compress_under_briefs': 0.0},
    )
    cw_g01 = {'compress_waist_belt': 0.5, 'compress_cuff_wrist': 0.0, 'compress_under_briefs': 0.0}
    hw1_skip = set(range(hw1_v0, len(g01.data.vertices)))
    # Clear `g01` cloth cleanly outside the seamless watertight `b_master + head_obj` surface across ALL builds (ZERO open-neck collar teleport!)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0068, compression_weights=cw_g01, include_basis=True, skip_verts=hw1_skip, head_obj=head_obj)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0340, compression_weights=cw_g01, include_basis=True, z_bounds=(0.0, pel_z1 + 0.14), max_abs_x=0.30, skip_verts=hw1_skip)
    # Apply smooth gravity belly-drape envelope AFTER body clearance so woven linen skirt NEVER stamps F100 lower-belly skin dimples!
    wm.apply_g01_f100_gravity_belly_drape(g01, jpos)
    # Smooth full lower tunic & waist transition (`z < pel_z1 + 0.30`) across builds (erases both waist ledges & F100 lower-belly dimples!)
    # AND give rear armpit `+10 mm` ease on Basis+morphs so `-21°` relaxed-arm pose NEVER shows a rear armpit skin sliver!
    adj_g1: list[list[int]] = [[] for _ in range(hw1_v0)]
    for e_g1 in g01.data.edges:
        if e_g1.vertices[0] < hw1_v0 and e_g1.vertices[1] < hw1_v0:
            adj_g1[e_g1.vertices[0]].append(e_g1.vertices[1]); adj_g1[e_g1.vertices[1]].append(e_g1.vertices[0])
    b_g1k = g01.data.shape_keys.key_blocks['Basis']
    w_sm_g1 = [i for i in range(hw1_v0) if float(b_g1k.data[i].co.z) < (pel_z1 + 0.30) and abs(float(b_g1k.data[i].co.x) - sp_x1) < 0.27 and adj_g1[i]]
    ua_z1 = float(jpos['upperarm_l'].z)
    ua_y1 = float(jpos['upperarm_l'].y)
    for kb_g1 in g01.data.shape_keys.key_blocks:
        n_sm1 = 36 if ('F100' in kb_g1.name or 'F050' in kb_g1.name) else 22
        for _ in range(n_sm1):
            nxt_w1 = {i: Vector((kb_g1.data[i].co.x * 0.60 + (sum(kb_g1.data[nb].co.x for nb in adj_g1[i]) / len(adj_g1[i])) * 0.40, kb_g1.data[i].co.y * 0.62 + (sum(kb_g1.data[nb].co.y for nb in adj_g1[i]) / len(adj_g1[i])) * 0.38, kb_g1.data[i].co.z)) for i in w_sm_g1}
            for i, p_w1 in nxt_w1.items(): kb_g1.data[i].co = p_w1
        # Restore smooth front-abdomen ease (`+12 mm -Y`) AFTER waist smoothing so 40-deg DeepSquat belly skin never pokes g01!
        for i in w_sm_g1:
            pb1_a = b_g1k.data[i].co
            if float(pb1_a.y) < sp_y1 - 0.035 and (pel_z1 - 0.04) < float(pb1_a.z) < (pel_z1 + 0.25) and abs(float(pb1_a.x) - sp_x1) < 0.165:
                wx_a = math.cos(0.5 * math.pi * min(abs(float(pb1_a.x) - sp_x1) / 0.165, 1.0)) ** 1.2
                wz_a = math.sin(math.pi * min(max((float(pb1_a.z) - (pel_z1 - 0.04)) / 0.29, 0.0), 1.0))
                kb_g1.data[i].co.y -= 0.0125 * wx_a * wz_a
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
    wl.clear_forearm_cuffs_all_builds(g01, b_master, jpos, cuff_lip_v0=0, cuff_lip_v1=0, min_clr=0.0095)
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
        for bn_hw in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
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
    # Open clean laser-straight vertical center split ALL the way through bottom brown leather hem (`|x| = 0.012`, matching Set A & Nov 25 -> 0 hem-bridge or zigzag!)
    br_f2 = [f for f in bm_pl2.faces if f.calc_center_median().y < sp_y2 - 0.04 and abs(f.calc_center_median().x - sp_x2) < 0.011 and (pel_z2 - 0.06) < f.calc_center_median().z < (nk_z2 - 0.04)]
    if br_f2 and len(br_f2) < len(bm_pl2.faces) - 100:
        bmesh.ops.delete(bm_pl2, geom=br_f2, context='FACES')
        bmesh.ops.delete(bm_pl2, geom=[v for v in bm_pl2.verts if not v.link_faces], context='VERTS')
        for v_sl in bm_pl2.verts:
            if v_sl.is_boundary and v_sl.co.y < sp_y2 - 0.04 and (pel_z2 - 0.06) < v_sl.co.z < (pel_z2 + 0.30) and 0.002 < abs(v_sl.co.x - sp_x2) < 0.022:
                v_sl.co.x = sp_x2 + math.copysign(0.0125, v_sl.co.x - sp_x2)
    bm_pl2.normal_update(); bm_pl2.to_mesh(g02.data); bm_pl2.free(); g02.data.update()
    wm.fair_collar_rim(g02, nk_z2 - 0.025, iters=8)

    # Clean `hw_2`: drop lateral belly dashes (10v), stray below-hem loop (`max_z < pel_z2+0.10`), off-center crooked
    # diagonal shards (`|mean_x - sp_x2| > 0.008`), & duplicate stacked lace rows; keep 1 crisp symmetric X-lace per row!
    bm_hw2 = bmesh.new(); bm_hw2.from_mesh(hw_2.data)
    comps_hw2 = wm.vert_components(bm_hw2)
    drop_hw2 = []
    kept_lace_rows: list[float] = []
    clean_laces = []
    for comp in sorted(comps_hw2, key=lambda c: sum(v.co.z for v in c) / float(len(c))):
        zs_c = [float(v.co.z) for v in comp]
        xs_c = [float(v.co.x) for v in comp]
        mx_c, mz_c = sum(xs_c) / float(len(xs_c)), sum(zs_c) / float(len(zs_c))
        if len(comp) == 10:
            drop_hw2.extend(f for v in comp for f in v.link_faces)
        elif len(comp) == 18 and abs(mx_c - sp_x2) < 0.06:
            # Drop below-hem hanging loop, flat horizontal bars (span < 2.5 cm), crooked off-center shards, or >2 cords in same row
            z_span = max(zs_c) - min(zs_c)
            if max(zs_c) < pel_z2 + 0.105 or z_span < 0.025 or abs(mx_c - sp_x2) > 0.0075 or sum(1 for rz in kept_lace_rows if abs(rz - mz_c) < 0.025) >= 2:
                drop_hw2.extend(f for v in comp for f in v.link_faces)
            else:
                kept_lace_rows.append(mz_c)
                clean_laces.append((mz_c, comp))
    # Keep the 4 crisp native symmetric X-lace pairs spanning the entire vest placket (zero duplicate-lace diamond overlap!)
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
    # Keep `hw_2` center front X-laces (`|x| < 0.09`) UNTOUCHED (preserving 100% round 3D cord cross-sections!);
    # `fair_g02_shoulders_and_sculpt_3d_quilt` + rigid component loop below seat side straps, brass eyelets & X-laces cleanly!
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
        ax_2 = abs(p2.x - sp_x2)
        if p2.z > sp_z2 + 0.08 and ax_2 < 0.242:
            e_arm = 0.0130 if ax_2 > 0.160 else 0.0105
            if p2.y < sp_y2:
                h_f = bvh_g1_y.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if h_f is not None and h_f.y < p2.y + e_arm and (p2.y - h_f.y) < 0.045:
                    dy_2[vi2] = (float(h_f.y) - e_arm) - float(p2.y)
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
    wm.clear_morphs_host(g02, host_g01, min_clr=0.0130, skip_v=hw2_skip, include_basis=True, smooth_iters=2)
    # Final post-fairing per-build Y/Z clearance on `g02` shoulders & front `hw_2` X-laces strictly outside `host_g01`!
    # Restrict vertical `+Z` clearance strictly to outer shoulder straps (`|x| > 0.105`, max push `<= 8 mm`) so inner
    # neckline & `Slot 1` rolled leather collar binding NEVER launch upward into jagged shoulder shards or detached ribbons!
    g1_tris2 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (host_g01.data.calc_loop_triangles() or host_g01.data.loop_triangles)]
    ua_z2, vg_l2 = float(jpos['upperarm_l'].z), g02.vertex_groups.get('lip_return')
    lip_chk2 = {v.index for v in g02.data.vertices if vg_l2 and any(g.group == vg_l2.index and g.weight > 0.1 for g in v.groups)}
    s0_vs2 = {vi for p in g02.data.polygons if p.material_index == 0 for vi in p.vertices if vi < hw2_v0}
    s1_only2 = {vi for p in g02.data.polygons if p.material_index == 1 for vi in p.vertices if vi < hw2_v0} - s0_vs2
    for bnm2 in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb_g2, kb_g1 = g02.data.shape_keys.key_blocks.get(bnm2), host_g01.data.shape_keys.key_blocks.get(bnm2)
        if kb_g2 is None or kb_g1 is None: continue
        bvh_1k = BVHTree.FromPolygons([pt.co[:] for pt in kb_g1.data], g1_tris2, all_triangles=True)
        for vi2 in range(len(g02.data.vertices)):
            p2 = kb_g2.data[vi2].co
            if vi2 >= hw2_v0:
                continue
            clr_y = 0.0085 if vi2 in lip_chk2 else 0.0130
            if float(p2.z) <= pel_z2 - 0.05 or abs(float(p2.x) - sp_x2) > 0.245: continue
            if float(p2.y) < sp_y2 - 0.005:
                hf = bvh_1k.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf is not None and float(hf.y) < float(p2.y) + clr_y and (float(p2.y) - float(hf.y)) < 0.055: p2.y = float(hf.y) - clr_y
            elif float(p2.y) > sp_y2 + 0.005:
                hb = bvh_1k.ray_cast(Vector((p2.x, 0.60, p2.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if hb is not None and float(hb.y) > float(p2.y) - clr_y and (float(hb.y) - float(p2.y)) < 0.055: p2.y = float(hb.y) + clr_y
            if float(p2.z) > ua_z2 + 0.005 and abs(float(p2.x) - sp_x2) > 0.072:
                hz = bvh_1k.ray_cast(Vector((p2.x, p2.y, nk_z2 + 0.25)), Vector((0.0, 0.0, -1.0)), 0.45)[0]
                if hz is not None and float(hz.z) > float(p2.z) - 0.0110 and (float(hz.z) - float(p2.z)) < 0.032:
                    p2.z = min(float(p2.z) + 0.016, float(hz.z) + 0.0110)
        for _ in range(10):
            nxt_s2 = {i: kb_g2.data[i].co.lerp(sum((kb_g2.data[j].co for j in adj2[i]), Vector()) / float(len(adj2[i])), 0.42) for i in range(hw2_v0) if adj2[i] and float(kb_g2.data[i].co.z) > ua_z2 - 0.18}
            for i, co_s2 in nxt_s2.items():
                kb_g2.data[i].co = co_s2
        # Final POST-SMOOTH front/back Y-only clearance outside `host_g01` on EVERY build (eliminates `M000-F000` cream chest pokes
        # WITHOUT launching collar/shoulder vertices upward into spikes!), then pull upper `Slot 1` collar binding flush to `Slot 0`!
        for vi2 in range(hw2_v0):
            p2 = kb_g2.data[vi2].co
            clr_y2 = 0.0095 if vi2 in lip_chk2 else 0.0135
            if float(p2.z) <= pel_z2 - 0.05 or abs(float(p2.x) - sp_x2) > 0.245: continue
            if float(p2.y) < sp_y2 - 0.005:
                hf = bvh_1k.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf is not None and float(hf.y) < float(p2.y) + clr_y2 and (float(p2.y) - float(hf.y)) < 0.065: p2.y = float(hf.y) - clr_y2
            elif float(p2.y) > sp_y2 + 0.005:
                hb = bvh_1k.ray_cast(Vector((p2.x, 0.60, p2.z)), Vector((0.0, -1.0, 0.0)), 0.70)[0]
                if hb is not None and float(hb.y) > float(p2.y) - clr_y2 and (float(hb.y) - float(p2.y)) < 0.065: p2.y = float(hb.y) + clr_y2
        # Clamp upper `Slot 1` (`lip_return`/binding) verts (`z > ua_z2 - 0.04`, skipping front placket!) flush to nearest `Slot 0` rim -> 0 detached shards!
        s0_hi = [i for i in s0_vs2 if float(kb_g2.data[i].co.z) > ua_z2 - 0.06]
        if s0_hi and s1_only2:
            s0_pts = np.array([kb_g2.data[i].co[:] for i in s0_hi], dtype=np.float64)
            z_sh_cap = float(np.percentile(s0_pts[:, 2], 97)) + 0.002
            for vi1 in s1_only2:
                p1_c = kb_g2.data[vi1].co
                if float(p1_c.z) > ua_z2 - 0.04 and not (float(p1_c.y) < sp_y2 - 0.03 and abs(float(p1_c.x) - sp_x2) < 0.060):
                    ni = int(np.argmin(np.sum((s0_pts - np.array(p1_c[:], dtype=np.float64)) ** 2, axis=1)))
                    p_ref = Vector(s0_pts[ni].tolist())
                    if (p1_c - p_ref).length > 0.006:
                        kb_g2.data[vi1].co = p_ref + (p1_c - p_ref).normalized() * 0.005
                    if float(kb_g2.data[vi1].co.z) > min(float(p_ref.z) + 0.003, z_sh_cap):
                        kb_g2.data[vi1].co.z = min(float(p_ref.z) + 0.003, z_sh_cap)
        # Keep lean `M000_F000` upper vest shoulders meeting `g05` shawl cleanly without dipping low beside brooch!
        if bnm2 == 'M000_F000':
            kb_b2 = g02.data.shape_keys.key_blocks['Basis']
            for vi_m0 in range(hw2_v0):
                pb2 = kb_b2.data[vi_m0].co
                if float(pb2.z) > ua_z2 - 0.06 and abs(float(pb2.x) - sp_x2) < 0.16:
                    kb_g2.data[vi_m0].co.z = max(float(kb_g2.data[vi_m0].co.z), float(pb2.z) - 0.003)
        # Smooth upper collar/shoulder rim 6 final passes so binding & quilted shoulders blend seamlessly!
        for _ in range(6):
            nxt_c2 = {i: kb_g2.data[i].co.lerp(sum((kb_g2.data[j].co for j in adj2[i]), Vector()) / float(len(adj2[i])), 0.35) for i in range(hw2_v0) if adj2[i] and float(kb_g2.data[i].co.z) > ua_z2 + 0.01}
            for i, co_c2 in nxt_c2.items():
                kb_g2.data[i].co = co_c2
        # Tuck ONLY strictly inward-facing `lip_return` backing verts along the bottom waist hem (`z < pel_z2 + 0.24`),
        # leaving outward-facing front `Slot 1` brown leather hem trim proud (ZERO wool-vs-leather Z-fighting along hem!)
        in_lip2 = {vi for p in g02.data.polygons if p.material_index == 1 and float(p.normal.dot(Vector((p.center.x - sp_x2, p.center.y - sp_y2, 0.0)))) < -0.01 for vi in p.vertices if vi in lip_chk2 and vi < hw2_v0}
        out_s1_2 = {vi for p in g02.data.polygons if p.material_index == 1 and float(p.normal.dot(Vector((p.center.x - sp_x2, p.center.y - sp_y2, 0.0)))) > 0.01 for vi in p.vertices if vi < hw2_v0}
        for vi_lp in (in_lip2 - out_s1_2):
            p_lp = kb_g2.data[vi_lp].co
            if float(p_lp.z) < pel_z2 + 0.24 or abs(float(p_lp.x) - sp_x2) > 0.145:
                rad_lp = Vector((float(p_lp.x) - sp_x2, float(p_lp.y) - sp_y2, 0.0))
                if rad_lp.length > 0.04:
                    kb_g2.data[vi_lp].co -= rad_lp.normalized() * 0.0110
        if bnm2 == 'Basis':
            for vi2 in range(hw2_v0): g02.data.vertices[vi2].co = kb_g2.data[vi2].co.copy()
    # Sculpt crisp 3D 45-deg diamond quilting pillows AFTER all shoulder fairing & seat `hw_2` eyelets/laces rigidly proud!
    wl.fair_g02_shoulders_and_sculpt_3d_quilt(g02, maps_2['baseColor'], jpos, hw2_v0=hw2_v0)
    # Keep continuous outward `Slot 1` brown leather placket & bottom-hem trim proud (`2.4 mm`) of wool & clear armhole over `host_g01`!
    out_s1_trim = {vi for p in g02.data.polygons if p.material_index == 1 and float(p.normal.dot(Vector((p.center.x - sp_x2, p.center.y - sp_y2, 0.0)))) > 0.01 for vi in p.vertices if vi < hw2_v0}
    for bnm2 in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb_g2, kb_g1 = g02.data.shape_keys.key_blocks.get(bnm2), host_g01.data.shape_keys.key_blocks.get(bnm2)
        if kb_g2 is None or kb_g1 is None: continue
        for vi_p in out_s1_trim:
            pv_t = kb_g2.data[vi_p].co
            if float(pv_t.y) < sp_y2 - 0.03 and (abs(float(pv_t.x) - sp_x2) < 0.056 or float(pv_t.z) < pel_z2 + 0.24):
                rad_t = Vector((float(pv_t.x) - sp_x2, float(pv_t.y) - sp_y2, 0.0))
                if rad_t.length > 0.03:
                    p_off_t = 0.0048 if abs(float(pv_t.x) - sp_x2) < 0.056 else 0.0030
                    kb_g2.data[vi_p].co += rad_t.normalized() * p_off_t
                    if bnm2 == 'Basis': g02.data.vertices[vi_p].co = kb_g2.data[vi_p].co.copy()
        bvh_1f = BVHTree.FromPolygons([pt.co[:] for pt in kb_g1.data], g1_tris2, all_triangles=True)
        for vi2 in range(hw2_v0):
            if vi2 in (in_lip2 - out_s1_2): continue
            p2 = kb_g2.data[vi2].co
            if float(p2.y) < sp_y2 - 0.01 and float(p2.z) < nk_z2 + 0.06 and 0.008 < abs(float(p2.x) - sp_x2) < 0.24:
                clr_f2 = 0.0225 if (float(p2.z) > ua_z2 - 0.16 and abs(float(p2.x) - sp_x2) > 0.125) else (0.0165 if float(p2.z) >= pel_z2 + 0.20 else 0.0145)
                hf = bvh_1f.ray_cast(Vector((p2.x, -0.60, p2.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf is not None and float(hf.y) < float(p2.y) + clr_f2 and (float(p2.y) - float(hf.y)) < 0.060:
                    p2.y = float(hf.y) - clr_f2
                    if bnm2 == 'Basis': g02.data.vertices[vi2].co.y = p2.y
            # Seat entire vest neckline ring (`|x| < 0.145, z > nk_z2 - 0.080`, front+nape) `-10 mm Z` cleanly beneath `g05` cloak collar & hood!
            if abs(float(p2.x) - sp_x2) < 0.145 and float(p2.z) > nk_z2 - 0.080:
                t_nk2 = min(max((float(p2.z) - (nk_z2 - 0.080)) / 0.060, 0.0), 1.0)
                p2.z -= 0.0100 * t_nk2 * t_nk2 * (3.0 - 2.0 * t_nk2)
                if bnm2 == 'Basis': g02.data.vertices[vi2].co.z = p2.z
            # Radial XY flank clearance over `host_g01` below armhole (`z < ua_z2 - 0.20`: kills F100 flank sawtooth with 0 armhole tabs!)
            if (pel_z2 + 0.04) < float(p2.z) < (ua_z2 - 0.20) and abs(float(p2.x) - sp_x2) > 0.105:
                c_fl = Vector((sp_x2, sp_y2, float(p2.z))); r_fl = Vector((float(p2.x) - sp_x2, float(p2.y) - sp_y2, 0.0))
                if r_fl.length > 0.06:
                    rd_fl = r_fl.normalized()
                    h_fl = bvh_1f.ray_cast(c_fl + rd_fl * 0.48, -rd_fl, 0.44)[0]
                    clr_fl = 0.0135 if float(p2.z) > ua_z2 - 0.14 else 0.0115
                    if h_fl is not None:
                        r_need = float((h_fl - c_fl).dot(rd_fl)) + clr_fl
                        if r_fl.length < r_need and (r_need - r_fl.length) < 0.045:
                            p2.x, p2.y = c_fl.x + rd_fl.x * r_need, c_fl.y + rd_fl.y * r_need
                            if bnm2 == 'Basis': g02.data.vertices[vi2].co.x, g02.data.vertices[vi2].co.y = p2.x, p2.y
            if float(p2.z) > ua_z2 - 0.22 and abs(float(p2.x) - sp_x2) > 0.072:
                if float(p2.z) > ua_z2 + 0.005:
                    hz = bvh_1f.ray_cast(Vector((p2.x, p2.y, nk_z2 + 0.25)), Vector((0.0, 0.0, -1.0)), 0.45)[0]
                    if hz is not None and float(hz.z) > float(p2.z) - 0.0135 and (float(hz.z) - float(p2.z)) < 0.036:
                        p2.z = float(hz.z) + 0.0135
                        if bnm2 == 'Basis': g02.data.vertices[vi2].co.z = p2.z
                tx_e = min(max((abs(float(p2.x) - sp_x2) - 0.120) / 0.045, 0.0), 1.0)
                tz_e = min(max((float(p2.z) - (ua_z2 - 0.22)) / 0.10, 0.0), 1.0)
                se_e = tx_e * tx_e * (3.0 - 2.0 * tx_e) * tz_e * tz_e * (3.0 - 2.0 * tz_e)
                if se_e > 1e-4:
                    # Smooth C1 outer armhole ease eliminates RelaxedStand & Clay armhole sliver without step notches!
                    p2.x += math.copysign(0.0160 * se_e, float(p2.x) - sp_x2)
                    ty_e = min(max(((sp_y2 + 0.04) - float(p2.y)) / 0.06, 0.0), 1.0)
                    p2.y -= 0.0105 * se_e * ty_e * ty_e * (3.0 - 2.0 * ty_e)
                    if bnm2 == 'Basis': g02.data.vertices[vi2].co = p2.copy()
        # Seat each `hw_2` brass eyelet (`72v`) & round 3D X-lace (`18v`) via a RIGID component offset (0 flattened bowtie cords!)
        if hw2_v0 < len(g02.data.vertices):
            g2_tr_hw = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in (g02.data.calc_loop_triangles() or g02.data.loop_triangles) if lt.vertices[0] < hw2_v0 and lt.vertices[1] < hw2_v0 and lt.vertices[2] < hw2_v0]
            bvh_2hw = BVHTree.FromPolygons([kb_g2.data[i].co[:] for i in range(hw2_v0)], g2_tr_hw, all_triangles=True) if g2_tr_hw else None
            adj_hw2: dict[int, list[int]] = {i: [] for i in range(hw2_v0, len(g02.data.vertices))}
            for e_hw in g02.data.edges:
                if e_hw.vertices[0] >= hw2_v0 and e_hw.vertices[1] >= hw2_v0:
                    adj_hw2[e_hw.vertices[0]].append(e_hw.vertices[1]); adj_hw2[e_hw.vertices[1]].append(e_hw.vertices[0])
            vis_hw, comps_hw = set(), []
            for i0 in range(hw2_v0, len(g02.data.vertices)):
                if i0 in vis_hw: continue
                st_h, cp_h = [i0], []; vis_hw.add(i0)
                while st_h:
                    u_h = st_h.pop(); cp_h.append(u_h)
                    for nb_h in adj_hw2[u_h]:
                        if nb_h not in vis_hw: vis_hw.add(nb_h); st_h.append(nb_h)
                comps_hw.append(cp_h)
            for cp_h in comps_hw:
                mx_h = sum(float(kb_g2.data[i].co.x) for i in cp_h) / float(len(cp_h))
                if abs(mx_h - sp_x2) > 0.08: continue
                is_lace = (len(cp_h) <= 24)
                bvhs_h = [bvh_1f] if is_lace else (([bvh_2hw] if bvh_2hw else []) + [bvh_1f])
                clr_hw = 0.0040 if is_lace else 0.0022
                dy_req = 0.0
                for vi_hw in cp_h:
                    ph = kb_g2.data[vi_hw].co
                    ys_h = [float(ht.y) for bh in bvhs_h if (ht := bh.ray_cast(Vector((ph.x, -0.60, ph.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]) is not None]
                    if ys_h: dy_req = min(dy_req, (min(ys_h) - clr_hw) - float(ph.y))
                dy_req = max(dy_req, -0.016)
                if dy_req < -0.0002:
                    for vi_hw in cp_h:
                        kb_g2.data[vi_hw].co.y += dy_req
                        if bnm2 == 'Basis': g02.data.vertices[vi_hw].co.y = kb_g2.data[vi_hw].co.y
    g02.data.update(); cp_2 = wm.build_wayfarer_clip_proxy(g02, host_g01, jpos, kind='g02', rim_inset_m=0.030, name='SM_g02_ClipProxy')
    wc.export_ue5_static_fbx(cp_2, out_dir / 'SM_g02_ClipProxy.fbx'); wc.export_ue5_skeletal_fbx([g02], rig, out_dir / 'SK_g02_ScoutVest.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g02_scout_vest.blend'))
    receipt['g02'] = {'tris': wm.tri_count(g02), 'materialSlots': [m.name for m in g02.data.materials], 'slotPolyCounts': slot_cnt_2, 'armWeightLeak': round(float(arm_leak), 6), 'morphs': m_2, 'uvAudit': uv_2, 'maps': maps_2, 'fbx': (out_dir / 'SK_g02_ScoutVest.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g02_ClipProxy.fbx').as_posix()}
    return receipt


from ue5_wayfarer_lower import build_g03_g04_g05  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--body-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Body_LOD0.fbx'))
    ap.add_argument('--head-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Head_LOD0.fbx'))
    ap.add_argument('--out-dir', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\wayfarer'))
    ap.add_argument('--only', choices=('all', 'wave2a', 'wave2b'), default='all')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else [])
    assert_not_forbidden_source(args.body_fbx)
    assert_not_forbidden_source(args.head_fbx)
    ws, wm_manifest = Path(r'C:\dev\Art\OpenLegend-art'), load_wardrobe_manifest()
    verified_wf: dict[str, str] = {'masterBodyFbxSha256': sha256_file(args.body_fbx), 'masterHeadFbxSha256': sha256_file(args.head_fbx)}
    for p_id, p_meta in wm_manifest['outfits']['wayfarer']['pieces'].items():
        if (ms := p_meta.get('macroSwatch')):
            mp = ws / ms['workspaceRel']; assert_not_forbidden_source(mp); got = sha256_file(mp)
            if got != ms['sha256']: raise RuntimeError(f"Wayfarer {p_id} macroSwatch SHA-256 mismatch: {mp} ({got} != {ms['sha256']})")
            verified_wf[f'{p_id}_macroSwatchSha256'] = got
    rp = args.out_dir / 'wayfarer_build_receipt.json'; rec = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}
    rec['masterBodyFbx'], rec['masterHeadFbx'], rec['verifiedSources'] = args.body_fbx.as_posix(), args.head_fbx.as_posix(), verified_wf
    if args.only in ('all', 'wave2a'): rec.update(build_g01_and_g02(args.body_fbx, args.out_dir, head_fbx=args.head_fbx))
    if args.only in ('all', 'wave2b'): rec.update(build_g03_g04_g05(args.body_fbx, args.out_dir, head_fbx=args.head_fbx))
    import ue5_armor_maps as am; am.assert_all_uv_audits_passed(rec, 'wayfarer')
    rp.write_text(json.dumps(rec, indent=2) + '\n', encoding='utf-8'); print(json.dumps(rec, indent=2), flush=True); return 0


if __name__ == '__main__': raise SystemExit(main())
