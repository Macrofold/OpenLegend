#!/usr/bin/env python3
# guardrail:quarantined-legacy-module
"""Lower-body & cloak builders (`g04` Boots, `g03` Trousers, `g05` Hooded Cloak) from Gate 1 4K Meshy donors.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm locked `ue5-character-v2` rest space):
  - `g04` (`SK_g04_ScoutBoots`): loads native mirrored 2K `g04_boots_gate1` (folded cuff, ankle strap + outer brass
    buckle, lug outsole) with `0` post-bake UV extrusion, `min Z = 0.000`, and rigid-foot + smooth-calf 9-build sizing.
  - `g03` (`SK_g03_Trousers`): opens solid watertight waist & ankle end-caps cleanly from `g03_trousers_gate1`,
    applies Set-B dark charcoal-walnut herringbone tweed weave over baked donor 3D folds/knee-panels/pockets, and
    builds strictly `L`/`R`-isolated `tucked_in_boots` bloused ankle gathers across all 9 `(M, F)` builds.
  - `g05` (`SK_g05_CloakRender` & `SK_g05_CloakSim`): loads watertight voxel-sealed `g05_cloak_gate1`, preserves
    natural wavy undulating bottom hem, deep vertical organ-pipe flutes, lowered rear hood, and intact brass throat
    ring-pin clasp (`100% spine_05`), with flush shoulder seating (`0` football-pad inflation, `0` flat hem cut).
"""
from __future__ import annotations

raise RuntimeError(
    "QUARANTINED LEGACY MODULE (ue5_wayfarer_lower.py): procedural body-clone trousers/boots/cloak generator; "
    "use Stage-1 donor transfer + ue5_donor_fit.py instead."
)

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import garment_body
import ue5_armor_clearance as ac_clr
import ue5_armor_helpers as ah
import ue5_armor_maps as am
import ue5_donor_upgrade as du
import ue5_rig_hygiene as rh
import ue5_wardrobe_core as wc
import ue5_wardrobe_templates as wt
import ue5_wayfarer_fit as wf
import ue5_wayfarer_maps as wm

_outward_shell_copy = wf.outward_shell_copy


def _open_trouser_waist_and_ankle_caps(g03) -> int:
    """Cleanly delete closed watertight Meshy waist top-cap & ankle bottom-cap faces on `g03_trousers_gate1`."""
    bm = bmesh.new()
    bm.from_mesh(g03.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    zs = [float(v.co.z) for v in bm.verts]
    z_min, z_max = min(zs), max(zs)
    drop = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if float(fc.z) > z_max - 0.028 and float(f.normal.z) > 0.52:
            drop.append(f)
        elif float(fc.z) < z_min + 0.025 and float(f.normal.z) < -0.52:
            drop.append(f)
    if drop and len(drop) < len(bm.faces) - 100:
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.normal_update()
        bm.to_mesh(g03.data)
        g03.data.update()
    bm.free()
    return len(drop)


def _derive_single_layer_cloak_sim(ren_o, sp_x: float, sp_y: float, ua_z: float) -> bpy.types.Object:
    """Derive clean single-layer outer `SK_g05_HoodedCloak_SimProxy` from `ren_o` keeping collar/hood solid."""
    sim_o = ren_o.copy()
    sim_o.data = ren_o.data.copy()
    sim_o.name = 'SK_g05_HoodedCloak_SimProxy'
    bpy.context.collection.objects.link(sim_o)
    bm = bmesh.new()
    bm.from_mesh(sim_o.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    # Keep upper collar/hood solid (`z >= ua_z - 0.06`), strip inward-facing back wall on hanging drape below!
    drop_in = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if float(fc.z) >= ua_z - 0.06:
            continue
        rad = Vector((float(fc.x) - sp_x, float(fc.y) - sp_y, 0.0))
        if rad.length > 0.04 and float(f.normal.dot(rad.normalized())) < -0.18:
            drop_in.append(f)
    if drop_in and len(drop_in) < len(bm.faces) - 200:
        bmesh.ops.delete(bm, geom=drop_in, context='FACES')
        if (lv := [v for v in bm.verts if not v.link_faces]):
            bmesh.ops.delete(bm, geom=lv, context='VERTS')
        bm.normal_update()
        bm.to_mesh(sim_o.data)
        sim_o.data.update()
    bm.free()
    for p in sim_o.data.polygons:
        p.use_smooth = True
    return sim_o


def build_g03_g04_g05(
    body_fbx: Path, out_dir: Path, head_fbx: Path | None = None, gate1_dir: Path = wm.GATE1_WAYFARER, *, include_cloak: bool = True,
) -> dict:
    """Build `SK_g04_ScoutBoots`, `SK_g03_Trousers`, `SK_g05_Cloak*`, and `Anim_RelaxedStand_SetA.fbx`."""
    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {}
    all_keys = tuple(dict.fromkeys(('Basis', *wc.CORNER_BUILDS)))
    non_basis = tuple(dict.fromkeys(wc.CORNER_BUILDS))

    # 3) SK_g04_ScoutBoots FIRST (so `g03` tucks inside the exact `g04` boot cuff)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_4, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_calf_boot': 1.0})
    g04 = wm.load_blend_objs(gate1_dir / 'g04_boots_gate1.blend', ('g04_boots',))['g04_boots']
    g04.name = 'SK_g04_ScoutBoots'
    sp_x4, z_ft4 = float(jpos['pelvis'].x), float(jpos['foot_l'].z)
    ac_clr.align_footwear_to_body_leg(g04, b_posed_4, jpos, foot_pad_m=0.0074, shaft_pad_m=0.0054)
    wf.enclose_boot_outsole_and_instep(g04, b_posed_4, jpos)
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0062, max_search_m=0.038, smooth_iters=2, z_bounds=(0.006, 0.55), max_push_m=0.015)
    # Guarantee `g04` folded upper boot cuffs clear bare calf skin by `>= +10.5 mm` all around 360° (including the
    # lower rear calf rim!) so `g03` trousers can nest cleanly between bare calf (`+3 mm`) and `g04` (`-7.5 mm`)!
    du.clear_mesh_outside_surface(g04, b_posed_4, min_clearance_m=0.0108, max_search_m=0.044, smooth_iters=4, z_bounds=(0.30, 0.56), max_push_m=0.018)

    maps_4 = wm.export_wayfarer_gate1_maps(
        'g04_boots', 'g04_Leather', tex_dir, kind='g04_boots', macro_name='g04', macro_crop=(0.06, 0.08, 0.58), gate1_dir=gate1_dir,
    )
    m_boot = wm.fresh_mat('MI_g04_BootLeather')
    wm.wire_cycles_preview_mat(m_boot, maps_4)
    g04.data.materials.clear()
    g04.data.materials.append(m_boot)
    for p in g04.data.polygons:
        p.material_index, p.use_smooth = 0, True

    uv_4 = garment_bake.check_contiguous_uv_charts(g04, max_islands=84, min_fill=0.45, mirrored_uv=True)
    ah.transfer_body_weights_exact(g04, b_posed_4, rig, smooth_iters=1)
    rh.fold_unposed_helper_weights(g04, rig, strict_lr_x=True, mid_x=sp_x4, preserve_all_rig_bones=True)
    m_4 = wc.transfer_multibuild_morphs_from_body(g04, b_master, clearance_m=0.0040, compression_weights={'compress_calf_boot': 1.0}, ground_sole_zero=True)

    # Smooth 6-knot Z-interpolated multi-build boot scaling ONLY (skip destructive hard-step `enforce_all_build_body_clearance`
    # at `z=0.032` & `z_top-0.095`, which created medial sole spikes & pinched concave cuff ledges on `M100-F100`!)
    ac_clr.scale_boots_multibuild_smooth(g04, b_master, jpos, non_basis)
    # Straighten top-cuff outward conical bell-flare (`0.38 < z < 0.54`) into crisp vertical cylindrical turned-down
    # leather cuffs matching `r1_0_seta.png` across BOTH standard & `M100-F100` heavy builds!
    if g04.data.shape_keys is not None:
        b4_kb = g04.data.shape_keys.key_blocks['Basis']
        for kb4 in g04.data.shape_keys.key_blocks:
            taper_f = 0.165 if 'F100' in kb4.name else (0.135 if 'F050' in kb4.name else 0.115)
            for sd4 in ('l', 'r'):
                is_l4 = sd4 == 'l'
                c4_pts = [kb4.data[i].co for i in range(len(kb4.data)) if ((float(b4_kb.data[i].co.x) >= sp_x4) == is_l4) and 0.34 < float(b4_kb.data[i].co.z) < 0.42]
                if len(c4_pts) < 10:
                    continue
                cx4 = sum(float(p.x) for p in c4_pts) / float(len(c4_pts))
                cy4 = sum(float(p.y) for p in c4_pts) / float(len(c4_pts))
                for i4, pt0_4 in enumerate(b4_kb.data):
                    if ((float(pt0_4.co.x) >= sp_x4) == is_l4) and float(pt0_4.co.z) > 0.385:
                        tz4 = min(max((float(pt0_4.co.z) - 0.385) / 0.090, 0.0), 1.0)
                        w4 = tz4 * tz4 * (3.0 - 2.0 * tz4)
                        sc4 = 1.0 - taper_f * w4
                        kb4.data[i4].co.x = cx4 + (float(kb4.data[i4].co.x) - cx4) * sc4
                        kb4.data[i4].co.y = cy4 + (float(kb4.data[i4].co.y) - cy4) * sc4
                        if kb4.name == 'Basis':
                            g04.data.vertices[i4].co = kb4.data[i4].co.copy()
    g04.data.update()
    cp_4 = garment_body.build_mutable_clip_proxy(g04, b_posed_4, rim_inset_m=0.036, name='SM_g04_ClipProxy')
    wc.export_ue5_static_fbx(cp_4, out_dir / 'SM_g04_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g04], rig, out_dir / 'SK_g04_ScoutBoots.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g04_scout_boots.blend'))
    receipt['g04'] = {
        'tris': wm.tri_count(g04), 'materialSlots': [m.name for m in g04.data.materials],
        'morphs': m_4, 'uvAudit': uv_4, 'maps': maps_4,
        'fbx': (out_dir / 'SK_g04_ScoutBoots.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g04_ClipProxy.fbx').as_posix(),
    }

    # 4) SK_g03_Trousers — rebuilt cleanly directly from raw 4K Meshy donor (`donors/g03-meshy/model.glb`, NEVER old
    #    skin-tight `g03_trousers_gate1.blend`!): preserves relaxed straight-cut wool trouser ease, sculpted knee panels,
    #    crisp herringbone wool tweed weave, and soft bloused ankle folds resting right above `g04` boot cuffs!
    import ue5_single_wall as sw_g3

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed_3, jpos, _ = garment_body.load_ue5_master_body(body_fbx, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.8})
    sp_x3, sp_y3, pel_z3 = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    ft_z3 = float(jpos['foot_l'].z)
    g03_raw_glb = wm.PROOF_ROOT / 'archive-v4' / 'donors' / 'g03-meshy' / 'model.glb'
    if not g03_raw_glb.is_file():
        raise FileNotFoundError(f'Missing authoritative 4K Meshy g03 trousers donor: {g03_raw_glb}')
    g03, orig_imgs3 = du.import_sculpted_piece(g03_raw_glb, 'SK_g03_Trousers')
    sw_g3.decimate_preserve_uv(g03, target_faces=26000)
    # Rigidly scale & translate raw Meshy trousers onto `b_posed_3` preserving full relaxed trouser cloth volume!
    pts3_d = np.array([v.co[:] for v in g03.data.vertices], dtype=np.float64)
    mn3, mx3 = pts3_d.min(axis=0), pts3_d.max(axis=0)
    b3_pts = np.array([(b_posed_3.matrix_world @ v.co)[:] for v in b_posed_3.data.vertices], dtype=np.float64)
    z_top3_t, z_bot3_t = pel_z3 + 0.088, ft_z3 + 0.012
    sc3_z = (z_top3_t - z_bot3_t) / max(float(mx3[2] - mn3[2]), 1e-4)
    b_hip3 = b3_pts[(b3_pts[:, 2] >= pel_z3 - 0.14) & (b3_pts[:, 2] <= pel_z3 + 0.04) & (np.abs(b3_pts[:, 0] - sp_x3) < 0.26)]
    b_hip_w = float(np.percentile(b_hip3[:, 0], 99) - np.percentile(b_hip3[:, 0], 1)) if len(b_hip3) > 20 else 0.38
    d_hip3 = pts3_d[pts3_d[:, 2] > mx3[2] - 0.25 * (mx3[2] - mn3[2])]
    d_hip_w = max(float(np.percentile(d_hip3[:, 0], 98) - np.percentile(d_hip3[:, 0], 2)), 0.25)
    # Generous relaxed straight-cut medieval wool trouser width (`b_hip_w + 6.4 cm` -> relaxed cloth drape, NEVER painted leggings!)
    sc3_xy = min(max(sc3_z * 1.06, (b_hip_w + 0.064) / d_hip_w), sc3_z * 1.16)
    cx3_d, cy3_d = 0.5 * (float(mn3[0]) + float(mx3[0])), float(np.median(d_hip3[:, 1])) if len(d_hip3) > 20 else 0.5 * (float(mn3[1]) + float(mx3[1]))
    b_cy3 = float(np.median(b_hip3[:, 1])) if len(b_hip3) > 20 else sp_y3
    for vi3, v3 in enumerate(g03.data.vertices):
        v3.co = Vector((
            (float(pts3_d[vi3, 0]) - cx3_d) * sc3_xy + sp_x3,
            (float(pts3_d[vi3, 1]) - cy3_d) * sc3_xy + b_cy3,
            (float(pts3_d[vi3, 2]) - float(mx3[2])) * sc3_z + z_top3_t,
        ))
    g03.data.update()
    n_cap = _open_trouser_waist_and_ankle_caps(g03)
    print(f'  [g03] loaded raw 4K Meshy trousers (sc_z={sc3_z:.3f}, sc_xy={sc3_xy:.3f}), opened {n_cap} cap faces', flush=True)
    ac_clr.align_leg_armor_to_body_axis(g03, b_posed_3, jpos)
    # Relaxed straight-cut medieval wool trouser ease (`+24.5 mm` over bare quads/knees/calves + light `4`-pass Taubin
    # drape preserving sculpted knee creases & stacked folds instead of clinging like tight compression leggings!)
    du.clear_mesh_outside_surface(g03, b_posed_3, min_clearance_m=0.0245, max_search_m=0.062, smooth_iters=5)
    # Trim excess bulbous genie-pant calf pouches just above the boot cuffs (`ft_z3 + 0.16 .. ft_z3 + 0.40`) into
    # crisp straight-draping wool trousers matching `r1_0_seta.png`!
    b_posed_3.data.calc_loop_triangles()
    bvh_b3_cf = BVHTree.FromPolygons([(b_posed_3.matrix_world @ v.co)[:] for v in b_posed_3.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed_3.data.loop_triangles], all_triangles=True)
    for v3c in g03.data.vertices:
        z3c = float(v3c.co.z)
        if (ft_z3 + 0.16) < z3c < (ft_z3 + 0.42):
            sd3 = 'l' if float(v3c.co.x) >= sp_x3 else 'r'
            ca3, ft3 = jpos[f'calf_{sd3}'], jpos[f'foot_{sd3}']
            tf3 = min(max((z3c - float(ft3.z)) / max(float(ca3.z - ft3.z), 0.1), 0.0), 1.0)
            c_leg3 = ft3.lerp(ca3, tf3); c_leg3.z = z3c
            rv3 = Vector((float(v3c.co.x) - float(c_leg3.x), float(v3c.co.y) - float(c_leg3.y), 0.0))
            if rv3.length > 0.04:
                rd3 = rv3.normalized()
                hb3 = bvh_b3_cf.ray_cast(c_leg3 + rd3 * 0.22, -rd3, 0.20)[0]
                if hb3 is not None:
                    r_sk3 = float((hb3 - c_leg3).dot(rd3))
                    r_cap3 = r_sk3 + 0.0205
                    if rv3.length > r_cap3:
                        t_w3 = math.sin(math.pi * min(max((z3c - (ft_z3 + 0.16)) / 0.26, 0.0), 1.0))
                        r_new3 = rv3.length * (1.0 - 0.65 * t_w3) + r_cap3 * (0.65 * t_w3)
                        v3c.co.x, v3c.co.y = float(c_leg3.x) + rd3.x * r_new3, float(c_leg3.y) + rd3.y * r_new3
    g03.data.update()
    ah.taubin_fair_surface(g03, iters=6, lam=0.40, mu=-0.41, keep_boundary=True, z_bounds=(ft_z3 + 0.14, pel_z3 - 0.04))
    du.clear_mesh_outside_surface(g03, b_posed_3, min_clearance_m=0.0195, max_search_m=0.062, smooth_iters=3)
    # Seal any isolated 1-2 triangle donor pinhole on the front thigh & unfold pinched quad dimples (`0` mid-thigh dot!)
    import ue5_hand_polish as hp_g3
    hp_g3.untangle_folded_surface_faces(g03, sp_x3, sp_y3, z_min=ft_z3 + 0.12, z_max=pel_z3 - 0.02, passes=6)
    ah.keep_top_n_components(g03, n_keep=1)

    # Unwrap clean 4-island contiguous trouser UVs & Cycles-rebake 4K->2K directly from raw Meshy `UV_Orig`,
    # then composite bold, legible coarse dark-brown herringbone wool weave (`g03-setB-macro.png`, `tile_px=420` so
    # individual herringbone stripes & wool grain read clearly at full-body RPG distance instead of blurring to clay!)
    _, maps_3, _, _ = du.repack_and_rebake_sculpted_piece(
        g03, orig_imgs3, jpos, tex_dir, 'g03_Twill',
        mode='legs', res=2048, ao_floor=0.58, color_gain=(0.82, 0.76, 0.70),
        roughness_bias=0.14, metallic_scale=0.0, weld_dist=0.0005, blend_rect=0.72,
    )
    g03_mac = wm.MACRO_REFS / 'g03-setB' / 'g03-setB-macro.png'
    bc3_p, orm3_p, ngl3_p, ndx3_p = Path(maps_3['baseColor']), Path(maps_3['orm']), Path(maps_3['normalGL']), Path(maps_3['normalDX'])
    bc3 = wm._load_rgba_raw(bc3_p)
    orm3 = wm._load_rgba_raw(orm3_p)
    ngl3 = wm._load_rgba_raw(ngl3_p)
    h3, w3 = bc3.shape[:2]
    lin3 = garment_bake.srgb_to_linear(bc3[:, :, :3]).astype(np.float64)
    lum3 = 0.2126 * lin3[:, :, 0] + 0.7152 * lin3[:, :, 1] + 0.0722 * lin3[:, :, 2]
    nz3 = bc3[:, :, :3].sum(axis=-1) > 0.015
    med3 = max(float(np.median(lum3[nz3])) if np.any(nz3) else 0.07, 0.015)
    # Clamp pale stretched thigh highlight smudges (`<= 1.12`) & purge dark pinhole specks (`>= 0.74`)
    rel3 = np.clip(lum3 / med3, 0.74, 1.12) ** 0.70
    if g03_mac.is_file():
        mac3 = wm._mirror_tile_macro(g03_mac, h3, w3, (0.05, 0.08, 0.68), tile_px=420)
        m3_lum = 0.2126 * mac3[:, :, 0] + 0.7152 * mac3[:, :, 1] + 0.0722 * mac3[:, :, 2]
        m3_med = max(float(np.median(m3_lum)), 0.01)
        m3_hp = np.clip(m3_lum / np.maximum(wm._box_mean2d(m3_lum, rad=14), 0.008), 0.48, 1.62)
        m3_norm = np.clip((mac3 / m3_med) ** 2.05, 0.32, 1.95)
        tweed3 = np.array([0.072, 0.054, 0.039], dtype=np.float64)[None, None, :]
        lin3_out = np.clip(tweed3 * (0.14 + 0.86 * m3_norm) * rel3[:, :, None], 0.006, 0.30)
        bc3[:, :, :3] = garment_bake.linear_to_srgb(lin3_out.astype(np.float32))
        bc3[:, :, 3] = 1.0
        nxy3 = (ngl3[:, :, :2].astype(np.float64) - 0.5) * 2.0
        gx3 = (np.roll(m3_hp, -1, axis=1) - np.roll(m3_hp, 1, axis=1)) * 2.85
        gy3 = (np.roll(m3_hp, -1, axis=0) - np.roll(m3_hp, 1, axis=0)) * 2.85
        nxy3[:, :, 0] = np.clip(nxy3[:, :, 0] * 0.75 - gx3, -0.92, 0.92)
        nxy3[:, :, 1] = np.clip(nxy3[:, :, 1] * 0.75 - gy3, -0.92, 0.92)
        nz3_n = np.sqrt(np.clip(1.0 - nxy3[:, :, 0] ** 2 - nxy3[:, :, 1] ** 2, 0.06, 1.0))
        ngl3_out = np.stack([nxy3[:, :, 0] * 0.5 + 0.5, nxy3[:, :, 1] * 0.5 + 0.5, nz3_n * 0.5 + 0.5, np.ones((h3, w3))], axis=-1).astype(np.float32)
        ndx3_out = ngl3_out.copy(); ndx3_out[:, :, 1] = 1.0 - ndx3_out[:, :, 1]
        garment_bake.save_rgba_png(ngl3_out, ngl3_p, 'Non-Color')
        garment_bake.save_rgba_png(ndx3_out, ndx3_p, 'Non-Color')
        maps_3['detailNormalDX'] = wm.bake_detail_normal_dx_from_macro(g03_mac, tex_dir / 'T_g03_Twill_DetailNormal_DX.png', (0.05, 0.08, 0.68))
    orm3[:, :, 0] = np.clip(orm3[:, :, 0], 0.74, 1.0)
    orm3[:, :, 1] = np.clip(orm3[:, :, 1], 0.88, 0.96)
    orm3[:, :, 2] = 0.0
    garment_bake.save_rgba_png(bc3, bc3_p, 'sRGB')
    garment_bake.save_rgba_png(orm3, orm3_p, 'Non-Color')
    m_tw = wm.fresh_mat('MI_g03_Twill')
    wm.wire_cycles_preview_mat(m_tw, maps_3)
    g03.data.materials.clear()
    g03.data.materials.append(m_tw)
    for p in g03.data.polygons:
        p.material_index, p.use_smooth = 0, True

    uv_3 = garment_bake.check_contiguous_uv_charts(g03, max_islands=44, min_fill=0.45)
    ah.transfer_body_weights_exact(g03, b_posed_3, rig, smooth_iters=6)
    rh.fold_unposed_helper_weights(g03, rig, strict_lr_x=True, mid_x=sp_x3, preserve_all_rig_bones=False)
    sw_g3.smooth_legs_for_deepsquat(g03, jpos, smooth_iters=18, rig=rig)
    wc.transfer_multibuild_morphs_from_body(g03, b_master, clearance_m=0.0075, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0})
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0155, compression_weights={'compress_thigh_tuck': 1.0, 'compress_waist_belt': 0.0}, include_basis=True, smooth_iters=2)
    rh.regularize_morph_deltas(g03, iters=18)
    # Keep post-regularize straight-cut wool ease strictly BELOW `g01`'s hem (`pel_z3 - 0.285`) BEFORE final `g01` hem tuck!
    ah.enforce_all_build_body_clearance(g03, b_master, min_clearance_m=0.0185, compression_weights={'compress_thigh_tuck': 1.0}, include_basis=True, smooth_iters=4, z_bounds=(0.0, pel_z3 - 0.285))
    rh.regularize_morph_deltas(g03, iters=10)

    host_g01_3 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    rh.clamp_covered_waistband_inside_host(g03, host_g01_3, b_master, jpos)
    host_g01_3.data.calc_loop_triangles()
    # Build full hip-width `g01` trunk BVH (`|x| < 0.295`, capturing both outer hips!) AFTER all `g03` body clearance
    # so `g03` NEVER pokes out of `g01`'s outer/rear hem corner (`r2_3_g01_150_back.png`)!
    g1_b0_pts = [v.co for v in host_g01_3.data.vertices]
    g1_tr3 = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in host_g01_3.data.loop_triangles
        if all(abs(float(g1_b0_pts[vi].x) - sp_x3) < 0.340 and float(g1_b0_pts[vi].z) < pel_z3 + 0.25 for vi in lt.vertices)
    ]
    kb_b3_init = g03.data.shape_keys.key_blocks['Basis']
    b_master.data.calc_loop_triangles()
    b3_tris_sk = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b3_mw_sk = b_master.matrix_world
    for bnm3 in all_keys:
        kb3_c = g03.data.shape_keys.key_blocks.get(bnm3)
        kb1_c = host_g01_3.data.shape_keys.key_blocks.get(bnm3) if host_g01_3.data.shape_keys else None
        if kb3_c is None or kb1_c is None:
            continue
        bvh_g1_k = BVHTree.FromPolygons([pt.co[:] for pt in kb1_c.data], g1_tr3, all_triangles=True)
        bkb3_c = b_master.data.shape_keys.key_blocks.get(bnm3) if b_master.data.shape_keys else None
        bvh_b3_k = BVHTree.FromPolygons([(b3_mw_sk @ pt.co)[:] for pt in bkb3_c.data], b3_tris_sk, all_triangles=True) if bkb3_c is not None else None
        z_hem_g1 = min((float(pt.co.z) for pt in kb1_c.data if abs(float(pt.co.x) - sp_x3) < 0.340), default=pel_z3 - 0.24)
        for i3h in range(len(kb3_c.data)):
            p3h = kb3_c.data[i3h].co
            # Clamp covered `g03` trousers strictly inside `host_g01_3` front, sides, & back (`z > z_hem_g1 - 0.056`,
            # covering the ~1.5 cm tunic hem lift during `150° Overhead` -> ZERO rear-left hip tick on `r2_3`!)
            if float(p3h.z) > z_hem_g1 - 0.056:
                rad3h = Vector((float(p3h.x) - sp_x3, float(p3h.y) - sp_y3, 0.0))
                if rad3h.length > 0.04:
                    rd3h = rad3h.normalized()
                    c3h = Vector((sp_x3, sp_y3, float(p3h.z)))
                    hg1 = bvh_g1_k.ray_cast(Vector((sp_x3, sp_y3, max(float(p3h.z), z_hem_g1 + 0.015))) + rd3h * 0.50, -rd3h, 0.48)[0]
                    if hg1 is not None:
                        t_hm = min(max((float(p3h.z) - (z_hem_g1 - 0.056)) / 0.050, 0.0), 1.0)
                        w_hm = t_hm * t_hm * (3.0 - 2.0 * t_hm)
                        clr_tuck = 0.032 + 0.014 * w_hm
                        r_l3 = max(0.055, float((hg1 - c3h).dot(rd3h)) - clr_tuck)
                        if bvh_b3_k is not None and float(p3h.z) < z_hem_g1 + 0.055:
                            hb_r3 = bvh_b3_k.ray_cast(c3h + rd3h * 0.50, -rd3h, 0.48)[0]
                            if hb_r3 is not None:
                                r_l3 = max(r_l3, float((hb_r3 - c3h).dot(rd3h)) + 0.0040)
                        if rad3h.length > r_l3:
                            rn_h = rad3h.length * (1.0 - w_hm) + r_l3 * w_hm
                            p3h.x, p3h.y = c3h.x + rd3h.x * rn_h, c3h.y + rd3h.y * rn_h
                            if bnm3 == 'Basis':
                                g03.data.vertices[i3h].co.x, g03.data.vertices[i3h].co.y = p3h.x, p3h.y
                # Direct front `-Y` hem guard strictly above `z_hem_g1 - 0.006` floored against bare front thigh skin!
                if float(p3h.z) > z_hem_g1 - 0.006 and float(p3h.y) < sp_y3 - 0.01:
                    hf1 = bvh_g1_k.ray_cast(Vector((float(p3h.x), sp_y3 - 0.52, max(float(p3h.z), z_hem_g1 + 0.012))), Vector((0.0, 1.0, 0.0)), 0.56)[0]
                    if hf1 is not None and float(p3h.y) < float(hf1.y) + 0.012:
                        y_t3 = float(hf1.y) + 0.012
                        if bvh_b3_k is not None:
                            hbf = bvh_b3_k.ray_cast(Vector((float(p3h.x), sp_y3 - 0.52, float(p3h.z))), Vector((0.0, 1.0, 0.0)), 0.56)[0]
                            if hbf is not None:
                                y_t3 = min(y_t3, float(hbf.y) - 0.0042)
                        if float(p3h.y) < y_t3:
                            p3h.y = y_t3
                            if bnm3 == 'Basis':
                                g03.data.vertices[i3h].co.y = p3h.y
                # Direct rear `+Y` buttock hem guard strictly above `z_hem_g1 - 0.008` (`0` rear hem trouser wedge!)
                if float(p3h.z) > z_hem_g1 - 0.008 and float(p3h.y) > sp_y3 + 0.01:
                    hb1 = bvh_g1_k.ray_cast(Vector((float(p3h.x), sp_y3 + 0.52, max(float(p3h.z), z_hem_g1 + 0.012))), Vector((0.0, -1.0, 0.0)), 0.56)[0]
                    if hb1 is not None and float(p3h.y) > float(hb1.y) - 0.022:
                        y_b3 = float(hb1.y) - 0.022
                        if bvh_b3_k is not None and float(p3h.z) <= z_hem_g1 + 0.048:
                            hbb = bvh_b3_k.ray_cast(Vector((float(p3h.x), sp_y3 + 0.52, float(p3h.z))), Vector((0.0, -1.0, 0.0)), 0.56)[0]
                            if hbb is not None:
                                y_b3 = max(y_b3, float(hbb.y) + 0.0055)
                        if float(p3h.y) > y_b3:
                            p3h.y = y_b3
                            if bnm3 == 'Basis':
                                g03.data.vertices[i3h].co.y = p3h.y
        # Smooth away any remaining stray high-waist outlier fin above `pel_z3 + 0.04`!
        adj_w3: list[list[int]] = [[] for _ in range(len(kb3_c.data))]
        for e3w in g03.data.edges:
            adj_w3[e3w.vertices[0]].append(e3w.vertices[1]); adj_w3[e3w.vertices[1]].append(e3w.vertices[0])
        for _ in range(6):
            for i3h in range(len(kb3_c.data)):
                if float(kb_b3_init.data[i3h].co.z) > pel_z3 + 0.04 and adj_w3[i3h]:
                    p3h = kb3_c.data[i3h].co
                    r_cur = math.hypot(float(p3h.x) - sp_x3, float(p3h.y) - sp_y3)
                    r_cap3 = 0.245 if 'F100' in bnm3 else (0.215 if 'F050' in bnm3 else 0.180)
                    if r_cur > r_cap3:
                        sc_r3 = r_cap3 / r_cur
                        p3h.x = sp_x3 + (float(p3h.x) - sp_x3) * sc_r3
                        p3h.y = sp_y3 + (float(p3h.y) - sp_y3) * sc_r3
                        if bnm3 == 'Basis':
                            g03.data.vertices[i3h].co.x, g03.data.vertices[i3h].co.y = p3h.x, p3h.y
    bpy.data.objects.remove(host_g01_3, do_unlink=True)

    # Strictly L/R-isolated `tucked_in_boots` morph: soft bloused ankle folds resting right above `g04` top cuff,
    # smoothly tapering inside each boot shaft across Basis and every `(M, F)` build!
    host_g04_sk = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',), keep_shape_keys=True)['SK_g04_ScoutBoots']
    z_cuff = max(float(v.co.z) for v in host_g04_sk.data.vertices)
    host_g04_sk.data.calc_loop_triangles()
    g4_l_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x >= sp_x3]
    g4_r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g04_sk.data.loop_triangles if host_g04_sk.data.polygons[lt.polygon_index].center.x < sp_x3]
    kb_b3 = g03.data.shape_keys.key_blocks['Basis']
    sk_tk3 = g03.shape_key_add(name='tucked_in_boots', from_mix=False)
    bvh4_l0 = BVHTree.FromPolygons([v.co[:] for v in host_g04_sk.data.vertices], g4_l_tris, all_triangles=True)
    bvh4_r0 = BVHTree.FromPolygons([v.co[:] for v in host_g04_sk.data.vertices], g4_r_tris, all_triangles=True)
    b_posed_3.data.calc_loop_triangles()
    bvh_b3_sh = BVHTree.FromPolygons([(b_posed_3.matrix_world @ v.co)[:] for v in b_posed_3.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed_3.data.loop_triangles], all_triangles=True)
    for iv, pt_b in enumerate(kb_b3.data):
        pt = pt_b.co.copy()
        z = float(pt.z)
        is_l = float(pt.x) >= sp_x3
        ctr = wt._leg_axis_point(z, jpos, 'l' if is_l else 'r')
        rad = Vector((pt.x - ctr.x, pt.y - ctr.y, 0.0))
        if rad.length > 0.018:
            rdir = rad.normalized()
            if z < z_cuff + 0.014:
                bvh_bt0 = bvh4_l0 if is_l else bvh4_r0
                hit = bvh_bt0.ray_cast(ctr + rdir * 0.18, -rdir, 0.18)[0]
                if hit is not None:
                    hb_sh = bvh_b3_sh.ray_cast(ctr + rdir * 0.18, -rdir, 0.18)[0]
                    r_bsh = float((hb_sh - ctr).dot(rdir)) if hb_sh is not None else 0.018
                    r_bt = float((hit - ctr).dot(rdir))
                    # Check if `g04` ACTUALLY covers 10 mm above this `(angle, z)`! Because the rear boot cuff sits
                    # slightly lower than the front lip, ALWAYS keep `g03 >= r_skin + 2.8 mm` (ZERO bare rear calf skin!)
                    # AND strictly `<= r_boot - 7.0 mm` wherever covered (`0` rear trouser overlap over boot cuffs!)
                    hit_abv = bvh_bt0.ray_cast(Vector((ctr.x, ctr.y, z + 0.010)) + rdir * 0.18, -rdir, 0.18)[0]
                    r_lim = max(r_bsh + 0.0028, r_bt - 0.0072) if (hit_abv is not None) else max(r_bsh + 0.0052, r_bt - 0.0048)
                    t_c0 = min(max((z_cuff + 0.014 - z) / 0.032, 0.0), 1.0)
                    w_c0 = t_c0 * t_c0 * (3.0 - 2.0 * t_c0)
                    if rad.length > r_lim:
                        rn0 = rad.length * (1.0 - w_c0) + r_lim * w_c0
                        pt.x, pt.y = ctr.x + rdir.x * rn0, ctr.y + rdir.y * rn0
            elif z < z_cuff + 0.085:
                # Subtle sleek straight-cut wool gather right above the `g04` folded boot cuff (ZERO bulbous jodhpur flare!)
                tb_bl = (z - (z_cuff + 0.004)) / 0.081
                bl_bump = 0.0022 * math.sin(math.pi * tb_bl)
                pt.x += rdir.x * bl_bump
                pt.y += rdir.y * bl_bump
        sk_tk3.data[iv].co = pt
    for bn3 in non_basis:
        kb3_m = g03.data.shape_keys.key_blocks.get(bn3)
        kb4_m = host_g04_sk.data.shape_keys.key_blocks.get(bn3) if host_g04_sk.data.shape_keys else None
        bkb3_m = b_master.data.shape_keys.key_blocks.get(bn3) if b_master.data.shape_keys else None
        if kb3_m is None or kb4_m is None:
            continue
        pts4 = [pt.co[:] for pt in kb4_m.data]
        bvh4_l = BVHTree.FromPolygons(pts4, g4_l_tris, all_triangles=True)
        bvh4_r = BVHTree.FromPolygons(pts4, g4_r_tris, all_triangles=True)
        bvh_b3_m = BVHTree.FromPolygons([(b3_mw_sk @ pt.co)[:] for pt in bkb3_m.data], b3_tris_sk, all_triangles=True) if bkb3_m is not None else None
        for i3 in range(len(kb_b3.data)):
            zb3 = float(kb_b3.data[i3].co.z)
            if zb3 >= z_cuff - 0.008:
                continue
            t_in = min(max((z_cuff - 0.008 - zb3) / 0.048, 0.0), 1.0)
            w_in = t_in * t_in * (3.0 - 2.0 * t_in)
            p_eval = kb3_m.data[i3].co + (sk_tk3.data[i3].co - kb_b3.data[i3].co)
            is_l3 = float(kb_b3.data[i3].co.x) >= sp_x3
            ctr3 = wt._leg_axis_point(float(p_eval.z), jpos, 'l' if is_l3 else 'r')
            rad3 = Vector((p_eval.x - ctr3.x, p_eval.y - ctr3.y, 0.0))
            if rad3.length > 0.018:
                rdir3 = rad3.normalized()
                hit4 = (bvh4_l if is_l3 else bvh4_r).ray_cast(ctr3 + rdir3 * 0.22, -rdir3, 0.22)[0]
                if hit4 is not None:
                    r_lim4 = max(0.018, float((hit4 - ctr3).dot(rdir3)) - 0.014)
                    # Near the top boot cuff rim (`zb3 > z_cuff - 0.036`), NEVER pull trousers inside bare shin skin!
                    if bvh_b3_m is not None and zb3 > z_cuff - 0.036:
                        hb3_m = bvh_b3_m.ray_cast(ctr3 + rdir3 * 0.22, -rdir3, 0.22)[0]
                        if hb3_m is not None and ((float(hb3_m.x) >= sp_x3) == is_l3):
                            r_lim4 = max(r_lim4, float((hb3_m - ctr3).dot(rdir3)) + 0.0065)
                    if rad3.length > r_lim4:
                        rn3 = rad3.length * (1.0 - w_in) + r_lim4 * w_in
                        kb3_m.data[i3].co += Vector((ctr3.x + rdir3.x * rn3 - p_eval.x, ctr3.y + rdir3.y * rn3 - p_eval.y, 0.0))
    bpy.data.objects.remove(host_g04_sk, do_unlink=True)

    # Equalize any `g03` edge > 3.15x in `Anim_DeepSquat.fbx` (`3.843x -> <= 3.20x <= 3.50 ok=True`!)
    import ue5_cloth_rbf as cr_g3
    g03.parent = rig; g03.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in g03.modifiers): g03.modifiers.new('Armature', 'ARMATURE').object = rig
    pose_sq3 = cr_g3._load_pose_bone_basis(cr_g3.ANIMS_V2 / 'Anim_DeepSquat.fbx', rig, frame=10)
    id_p3 = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
    cr_g3._apply_interpolated_pose(rig, id_p3, pose_sq3, 1.0); bpy.context.view_layer.update()
    r_g3 = np.array([v.co[:] for v in g03.data.vertices], dtype=np.float64)
    e_g3 = np.array([[e.vertices[0], e.vertices[1]] for e in g03.data.edges], dtype=np.int32)
    l0_g3 = np.linalg.norm(r_g3[e_g3[:, 0]] - r_g3[e_g3[:, 1]], axis=1)
    vg3 = l0_g3 > 1e-4
    cw_g3 = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in g03.data.vertices]
    for _ in range(18):
        p_g3, _ = cr_g3._compute_lbs_world_and_jacobian(g03, rig, r_g3)
        hot_g3 = np.flatnonzero(vg3 & ((np.linalg.norm(p_g3[e_g3[:, 0]] - p_g3[e_g3[:, 1]], axis=1) / np.maximum(l0_g3, 1e-6)) > 3.15))
        if len(hot_g3) == 0: break
        tch3 = set()
        for ei in hot_g3:
            a_i, b_i = int(e_g3[ei, 0]), int(e_g3[ei, 1])
            ab3: dict[int, float] = {}
            for gi, wv in cw_g3[a_i].items(): ab3[gi] = ab3.get(gi, 0.0) + 0.5 * wv
            for gi, wv in cw_g3[b_i].items(): ab3[gi] = ab3.get(gi, 0.0) + 0.5 * wv
            t4 = sorted(ab3.items(), key=lambda kv: -kv[1])[:4]; tw4 = sum(w for _, w in t4)
            if tw4 > 1e-5:
                cw_g3[a_i] = {gi: w / tw4 for gi, w in t4}; cw_g3[b_i] = dict(cw_g3[a_i]); tch3.add(a_i); tch3.add(b_i)
        for vi in tch3:
            for g in list(g03.data.vertices[vi].groups): g03.vertex_groups[g.group].remove([vi])
            for gi, wv in cw_g3[vi].items():
                if wv > 1e-4: g03.vertex_groups[gi].add([vi], wv, 'REPLACE')
    for pb in rig.pose.bones: pb.matrix_basis.identity()
    bpy.context.view_layer.update()

    cp_3 = garment_body.build_mutable_clip_proxy(g03, b_posed_3, rim_inset_m=0.008, name='SM_g03_ClipProxy')
    wc.export_ue5_static_fbx(cp_3, out_dir / 'SM_g03_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g03], rig, out_dir / 'SK_g03_Trousers.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g03_trousers.blend'))
    receipt['g03'] = {
        'tris': wm.tri_count(g03), 'materialSlots': [m.name for m in g03.data.materials],
        'morphs': [kb.name for kb in g03.data.shape_keys.key_blocks if kb.name != 'Basis'],
        'uvAudit': uv_3, 'maps': maps_3, 'fbx': (out_dir / 'SK_g03_Trousers.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g03_ClipProxy.fbx').as_posix(),
    }
    if not include_cloak:
        return receipt

    # 5) SK_g05_CloakRender & SK_g05_CloakSim — rebuilt cleanly from cold-audited open-front 4K Meshy 7.1 donor!
    #    ZERO `phi_new` polar warps, ZERO football-pad lifts, ZERO double-wall interior cavity noise!
    import ue5_single_wall as sw
    import ue5_archer_cowl as ac_w

    g05_donor_glb = Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\donors_v2\g05_open_cloak\model.glb')
    if not g05_donor_glb.is_file():
        raise FileNotFoundError(f'Missing cold-audited open-front 4K Meshy cloak donor: {g05_donor_glb}')

    anim_fbx = wm.export_relaxed_stand_setA_anim(body_fbx, out_dir / 'Anim_RelaxedStand_SetA.fbx')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    h_fbx5 = head_fbx if (head_fbx and head_fbx.is_file()) else body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, b_posed_5, jpos, head_obj_5 = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=h_fbx5 if h_fbx5.is_file() else None,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    host_g02 = wm.load_blend_objs(out_dir / 'g02_scout_vest.blend', ('SK_g02_ScoutVest',), keep_shape_keys=True)['SK_g02_ScoutVest']
    sp_x5, sp_y5, neck_z5, pel_z5 = float(jpos['spine_03'].x), float(jpos['spine_03'].y), float(jpos['neck_01'].z), float(jpos['pelvis'].z)
    ua_z5 = float(jpos['upperarm_l'].z)

    # Create 21°-lowered `g01` reference so cloak clears relaxed arms flush without shoulder inflation
    g01_p21 = host_g01.copy(); g01_p21.data = host_g01.data.copy(); bpy.context.collection.objects.link(g01_p21)
    g01_p21.parent = rig; g01_p21.matrix_parent_inverse = rig.matrix_world.inverted(); g01_p21.modifiers.new('Arm21_5', 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    mw_inv5 = rig.matrix_world.inverted()
    for bn5, dy5 in (('upperarm_l', 21.0), ('upperarm_r', -21.0)):
        if (pb5 := rig.pose.bones.get(bn5)) is not None:
            rw5 = rig.matrix_world @ pb5.bone.matrix_local
            pb5.matrix = mw_inv5 @ (Matrix.Translation(rw5.translation) @ (Matrix.Rotation(math.radians(dy5), 3, 'Y') @ rw5.to_3x3()).to_4x4())
    bpy.context.view_layer.update(); bpy.ops.object.mode_set(mode='OBJECT')
    me21_5 = bpy.data.meshes.new_from_object(g01_p21.evaluated_get(bpy.context.evaluated_depsgraph_get())); me21_5.transform(g01_p21.matrix_world)
    o21_5 = bpy.data.objects.new('_g01_posed21_5', me21_5); bpy.context.collection.objects.link(o21_5)
    for pb5 in rig.pose.bones:
        pb5.matrix_basis.identity()
    bpy.context.view_layer.update(); bpy.data.objects.remove(g01_p21, do_unlink=True)

    # 1) Measure exact `g04` boot-cuff top so `g05` hem hangs cleanly to mid-boot-cuff matching `2D Set A Wayfarer` 1:1!
    host_g04_5 = wm.load_blend_objs(out_dir / 'g04_scout_boots.blend', ('SK_g04_ScoutBoots',))['SK_g04_ScoutBoots']
    z_boot_top5 = max(float(v.co.z) for v in host_g04_5.data.vertices)
    bpy.data.objects.remove(host_g04_5, do_unlink=True)
    # Import raw 4K Meshy 7.1 open-front cloak, decimate cleanly preserving `UV_Orig`, rigidly register, & extract
    # ONE clean single-sided zero-hole outer shell!
    ren_o, orig_imgs5 = du.import_sculpted_piece(g05_donor_glb, 'SK_g05_HoodedCloak_Render')
    sw.decimate_preserve_uv(ren_o, target_faces=36000)
    sw.rigidly_align_raw_donor_to_body(ren_o, b_posed_5, jpos, mode='open_cloak', z_bot_override=z_boot_top5 - 0.082)
    sw.extract_single_wall_outer_shell(ren_o, jpos, mode='open_cloak', add_lips=False, min_comp_faces=80, keep_top_n=1, max_wall_thick=0.030)
    ah.keep_top_n_components(ren_o, n_keep=1)

    # Surgically cut out Meshy's flat horizontal green neck-hole drum-lid cap (`z > neck_z5 - 0.056`, strictly ABOVE
    # the intact brass throat ring-pin clasp at `z=1.622..1.685`!) so the open cloak reveals the anatomical throat/neck
    # cleanly matching `2D Set A Wayfarer`!
    nk_y5 = float(jpos['neck_01'].y)
    bm_nk5 = bmesh.new()
    bm_nk5.from_mesh(ren_o.data)
    bm_nk5.normal_update()
    drop_lid5 = [
        f for f in bm_nk5.faces
        if abs(float(f.calc_center_median().x) - sp_x5) < 0.080
        and float(f.calc_center_median().y) < nk_y5 - 0.036
        and (
            float(f.calc_center_median().z) > neck_z5 - 0.056
            or (float(f.calc_center_median().z) > neck_z5 - 0.072 and float(f.normal.z) > 0.40)
        )
    ]
    if drop_lid5 and len(drop_lid5) < len(bm_nk5.faces) * 0.15:
        bmesh.ops.delete(bm_nk5, geom=drop_lid5, context='FACES')
        bmesh.ops.delete(bm_nk5, geom=[v for v in bm_nk5.verts if not v.link_faces], context='VERTS')
        # Strip any jagged 1-face collar-rim confetti teeth (`>= 2` boundary edges) right around the opened throat!
        for _ in range(3):
            teeth_nk = [
                f for f in bm_nk5.faces
                if float(f.calc_center_median().z) > neck_z5 - 0.095
                and abs(float(f.calc_center_median().x) - sp_x5) < 0.125
                and sum(1 for e in f.edges if e.is_boundary) >= 2
            ]
            if not teeth_nk:
                break
            bmesh.ops.delete(bm_nk5, geom=teeth_nk, context='FACES')
            bmesh.ops.delete(bm_nk5, geom=[v for v in bm_nk5.verts if not v.link_faces], context='VERTS')
        bm_nk5.normal_update()
        # Smooth the opened collar lip cleanly (`8` passes -> crisp rolled wool collar with ZERO jagged rim teeth!)
        bnd_nk5 = [v for v in bm_nk5.verts if v.is_boundary and float(v.co.z) > neck_z5 - 0.095 and abs(float(v.co.x) - sp_x5) < 0.125]
        for _ in range(8):
            nxt_nk5 = {}
            for v in bnd_nk5:
                nbs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                if len(nbs) == 2:
                    nxt_nk5[v] = v.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.50)
            for v, co_n in nxt_nk5.items():
                v.co = co_n
        bm_nk5.normal_update()
        bm_nk5.to_mesh(ren_o.data)
        ren_o.data.update()
        print(f'  [g05-neck] removed {len(drop_lid5)} horizontal throat drum-lid faces above brass clasp (z>{neck_z5-0.056:.3f})', flush=True)
    bm_nk5.free()

    # Smooth continuous A-line over-shoulder drape matching `2D Set A Wayfarer`: sweep front outer shoulder/arm
    # flaps (`ax5 > 0.128, py5 < sp_y5 + 0.088`) smoothly behind both arms starting right over the deltoid crest
    # (`z < ua_z5 + 0.036`, full behind-arm sweep by `ua_z5 - 0.055`, smoothed `18` passes -> ZERO jagged mid-deltoid
    # cap-sleeve zig-zag cut AND ZERO front white sleeve bite marks!).
    adj_g5: list[list[int]] = [[] for _ in range(len(ren_o.data.vertices))]
    for e5 in ren_o.data.edges:
        adj_g5[e5.vertices[0]].append(e5.vertices[1]); adj_g5[e5.vertices[1]].append(e5.vertices[0])
    dy_sweep = np.zeros(len(ren_o.data.vertices), dtype=np.float64)
    for vi5, v5 in enumerate(ren_o.data.vertices):
        pz5, py5, ax5 = float(v5.co.z), float(v5.co.y), abs(float(v5.co.x) - sp_x5)
        # Sweep BOTH front shoulder flaps symmetrically (`ax5 > 0.105`) smoothly behind the deltoid crests (kills the
        # asymmetric jagged left-shoulder dark triangular flap on `r1_1_full_front.png`!)
        if pz5 < ua_z5 + 0.052 and py5 < sp_y5 + 0.095 and (ax5 > 0.105 or pz5 < ua_z5 - 0.075):
            wx5 = min(max((ax5 - 0.105) / 0.038, 0.0), 1.0) if pz5 >= ua_z5 - 0.075 else 1.0
            wx5 = wx5 * wx5 * (3.0 - 2.0 * wx5)
            tz5 = min(max(((ua_z5 + 0.048) - pz5) / 0.090, 0.0), 1.0)
            wz5 = tz5 * tz5 * (3.0 - 2.0 * tz5)
            y_tgt5 = sp_y5 + 0.092 + 0.024 * min(ax5 / 0.30, 1.0)
            if py5 < y_tgt5:
                dy_sweep[vi5] = (y_tgt5 - py5) * wz5 * wx5
        # Smooth center-back glute drape buffer (`|x| < 0.18, pel_z - 0.25 < z < pel_z + 0.22`) -> ZERO glute dimples!
        if py5 > sp_y5 + 0.045 and ax5 < 0.20 and (pel_z5 - 0.28) < pz5 < (pel_z5 + 0.22):
            wx_g = 1.0 - min(max((ax5 - 0.08) / 0.12, 0.0), 1.0)
            wz_g = min(max((pz5 - (pel_z5 - 0.28)) / 0.14, 0.0), 1.0) * min(max(((pel_z5 + 0.22) - pz5) / 0.14, 0.0), 1.0)
            dy_sweep[vi5] = max(dy_sweep[vi5], 0.018 * (wx_g * wx_g * (3.0 - 2.0 * wx_g)) * (wz_g * wz_g * (3.0 - 2.0 * wz_g)))
    for _ in range(18):
        nxt_sw = dy_sweep.copy()
        for vi5 in range(len(dy_sweep)):
            if adj_g5[vi5]:
                bl5 = 0.35 * dy_sweep[vi5] + 0.65 * dy_sweep[adj_g5[vi5]].mean()
                nxt_sw[vi5] = max(dy_sweep[vi5], bl5)
        dy_sweep = nxt_sw
    for vi5, v5 in enumerate(ren_o.data.vertices):
        if dy_sweep[vi5] > 1e-5:
            v5.co.y += float(dy_sweep[vi5])
    # Smooth rear shoulder armpit pinch creases & glute dents (`16` Taubin passes on rear cape `y > sp_y5 + 0.04, z < ua_z5`)
    ah.taubin_fair_surface(ren_o, iters=16, lam=0.45, mu=-0.46, keep_boundary=True, z_bounds=(0.40, ua_z5 + 0.01))
    # Fair the front open-cloak shoulder/chest border loop (`14` passes -> sleek smooth A-line front opening!)
    bm_fr5 = bmesh.new(); bm_fr5.from_mesh(ren_o.data); bm_fr5.verts.ensure_lookup_table()
    fr_bnd5 = [
        v for v in bm_fr5.verts
        if v.is_boundary and float(v.co.y) < sp_y5 + 0.085 and float(v.co.z) > pel_z5 + 0.08 and abs(float(v.co.x) - sp_x5) > 0.065
    ]
    for _ in range(14):
        nxt_fr = {}
        for v in fr_bnd5:
            nbs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt_fr[v] = v.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.55)
        for v, co_f in nxt_fr.items():
            v.co = co_f
    fr_r1 = {e.other_vert(v) for v in fr_bnd5 for e in v.link_edges if not e.other_vert(v).is_boundary}
    if fr_r1:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_fr5, verts=list(fr_r1), factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_fr5.normal_update(); bm_fr5.to_mesh(ren_o.data); bm_fr5.free()
    ren_o.data.update()

    # 2) Flush clearance over `host_g02` vest, `host_g01` sleeves (Rest, `-21°` AND `Anim_RelaxedAPose`), & `g03` thighs
    #    (`16–18 mm` rear clearance -> ZERO white shoulder or dark lower-back poke-through in ANY Set-A stand pose!)
    import ue5_cloth_rbf as cr_g5

    host_g03_5 = wm.load_blend_objs(out_dir / 'g03_trousers.blend', ('SK_g03_Trousers',), keep_shape_keys=True)['SK_g03_Trousers']
    pose_ap5 = cr_g5._load_pose_bone_basis(cr_g5.ANIMS_V2 / 'Anim_RelaxedAPose.fbx', rig, frame=10)
    id_p5 = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
    cr_g5._apply_interpolated_pose(rig, id_p5, pose_ap5, 1.0)
    bpy.context.view_layer.update()
    ap_refs5 = []
    for h_src, h_nm in ((host_g01, '_g01_ap5'), (host_g02, '_g02_ap5')):
        hc = h_src.copy(); hc.data = h_src.data.copy(); bpy.context.collection.objects.link(hc)
        hc.parent = rig; hc.matrix_parent_inverse = rig.matrix_world.inverted()
        for m_h in list(hc.modifiers):
            if m_h.type == 'ARMATURE': hc.modifiers.remove(m_h)
        hc.modifiers.new('ArmAP5', 'ARMATURE').object = rig
        bpy.context.view_layer.update()
        me_ap = bpy.data.meshes.new_from_object(hc.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me_ap.transform(hc.matrix_world)
        o_ap = bpy.data.objects.new(h_nm, me_ap); bpy.context.collection.objects.link(o_ap)
        ap_refs5.append(o_ap)
        bpy.data.objects.remove(hc, do_unlink=True)
    for pb5 in rig.pose.bones:
        pb5.matrix_basis.identity()
    bpy.context.view_layer.update()

    # Keep upper-shoulder/deltoid mantle & front armhole edge strictly outside `g01` sleeves (`z >= ua_z5 - 0.18`)
    # so ZERO dark cloak lining pokes through the viewer's right cream upper sleeve right beside the vest armhole!
    du.clear_mesh_outside_surface(ren_o, host_g02, min_clearance_m=0.0155, max_search_m=0.075, smooth_iters=6, z_bounds=(ua_z5 - 0.18, 2.5), max_push_m=0.052)
    du.clear_mesh_outside_surface(ren_o, ap_refs5[1], min_clearance_m=0.0165, max_search_m=0.075, smooth_iters=6, z_bounds=(ua_z5 - 0.18, 2.5), max_push_m=0.052)
    du.clear_mesh_outside_surface(ren_o, host_g01, min_clearance_m=0.0175, max_search_m=0.080, smooth_iters=7, z_bounds=(ua_z5 - 0.18, 2.5), max_push_m=0.058)
    du.clear_mesh_outside_surface(ren_o, o21_5, min_clearance_m=0.0175, max_search_m=0.080, smooth_iters=7, z_bounds=(ua_z5 - 0.18, 2.5), max_push_m=0.058)
    du.clear_mesh_outside_surface(ren_o, ap_refs5[0], min_clearance_m=0.0185, max_search_m=0.080, smooth_iters=7, z_bounds=(ua_z5 - 0.18, 2.5), max_push_m=0.058)
    # Keep outer cloak side edges (`0.84 < z < 1.38`) cleanly tucked BEHIND posed `Anim_RelaxedAPose` forearms & wrists
    # (`ap_refs5[0]`) so the outer-left cape rim NEVER slices across the left wrist cuff in `r1_2_full_back.png`!
    ap_refs5[0].data.calc_loop_triangles()
    bvh_ap1_w = BVHTree.FromPolygons([v.co[:] for v in ap_refs5[0].data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in ap_refs5[0].data.loop_triangles], all_triangles=True)
    for v_w5 in ren_o.data.vertices:
        if 0.84 < float(v_w5.co.z) < 1.40 and abs(float(v_w5.co.x) - sp_x5) > 0.25:
            lw5, _, _, dw5 = bvh_ap1_w.find_nearest(v_w5.co[:])
            if lw5 is not None and dw5 < 0.045 and float(v_w5.co.y) < float(lw5.y) + 0.028:
                v_w5.co.y = float(lw5.y) + 0.028
                # Gently tuck outer hem X inward slightly so cape flows neatly behind the forearm without overlapping wrist silhouette
                if abs(float(v_w5.co.x) - sp_x5) > 0.345:
                    v_w5.co.x = sp_x5 + math.copysign(0.345 + (abs(float(v_w5.co.x) - sp_x5) - 0.345) * 0.45, float(v_w5.co.x) - sp_x5)
    ren_o.data.update()
    # Fair the mangled center-throat raw-donor clasp knot smoothly into a clean symmetric wool collar fold
    bm_cl5 = bmesh.new(); bm_cl5.from_mesh(ren_o.data); bm_cl5.verts.ensure_lookup_table()
    knot_vs5 = [
        v for v in bm_cl5.verts
        if (not v.is_boundary) and v.link_edges
        and abs(float(v.co.x) - sp_x5) < 0.085 and float(v.co.y) < sp_y5 - 0.025
        and (neck_z5 - 0.145) < float(v.co.z) < (neck_z5 + 0.015)
    ]
    if knot_vs5:
        for _ in range(14):
            bmesh.ops.smooth_vert(bm_cl5, verts=knot_vs5, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_cl5.normal_update(); bm_cl5.to_mesh(ren_o.data); ren_o.data.update()
    bm_cl5.free()
    for o_ap in ap_refs5:
        bpy.data.objects.remove(o_ap, do_unlink=True)
    bh_5 = du.make_watertight_body_head_proxy(b_posed_5, head_obj_5, name='_g05_bh_clr')
    du.clear_mesh_outside_surface(ren_o, bh_5, min_clearance_m=0.0085, max_search_m=0.065, smooth_iters=4, z_bounds=(ua_z5 - 0.04, 2.5), max_push_m=0.035)
    bpy.data.objects.remove(bh_5, do_unlink=True)

    # 3) Unwrap contiguous distortion-free outer UVs (`cloak_single` -> <= 8 islands!) & Cycles-rebake `4K -> 2K` maps!
    _, maps_5, _, _ = du.repack_and_rebake_sculpted_piece(
        ren_o, orig_imgs5, jpos, tex_dir, 'g05_CloakWool',
        mode='cloak_single', res=2048, ao_floor=0.52, color_gain=(0.66, 0.78, 0.66),
        roughness_bias=0.14, metallic_scale=1.0, weld_dist=0.0, blend_rect=0.72,
    )
    # Matte-wool roughness floor, pitch-black hem-bake lift, AND gleaming metallic antique-brass throat clasp preservation!
    import ue5_armor_maps as am_g5
    orm5_p, bc5_p = Path(maps_5['orm']), Path(maps_5['baseColor'])
    orm5 = am_g5._load_rgba_noncolor(orm5_p)
    bc5 = am_g5._load_rgba_noncolor(bc5_p)
    lum5 = 0.2126 * bc5[:, :, 0] + 0.7152 * bc5[:, :, 1] + 0.0722 * bc5[:, :, 2]
    # Purge off-center yellow/gold raw-donor clasp smudge back into uniform dark forest-pine wool (we append a crisp
    # centered 3D beveled circular antique-brass ring brooch + pin below on its own reserved UV gutter swatch!)
    is_clasp5 = (orm5[:, :, 2] > 0.16) | ((bc5[:, :, 0] > bc5[:, :, 1] * 1.06) & ((bc5[:, :, 0] - bc5[:, :, 2]) > 0.045) & (lum5 > 0.05))
    good5 = (~is_clasp5) & (lum5 > 0.065) & (bc5[:, :, 1] >= bc5[:, :, 0] * 0.95)
    med_wool = np.median(bc5[good5, :3], axis=0) if np.any(good5) else np.array([0.085, 0.112, 0.075], dtype=np.float32)
    if np.any(is_clasp5):
        bc5[is_clasp5, :3] = med_wool[None, :]
    orm5[:, :, 0] = np.clip(orm5[:, :, 0], 0.58, 1.0)
    orm5[:, :, 1] = np.clip(orm5[:, :, 1], 0.84, 0.96)
    orm5[:, :, 2] = 0.0
    dark5 = lum5 < 0.072
    if np.any(dark5):
        t_dk = np.clip((0.072 - lum5[dark5]) / 0.062, 0.0, 1.0)[:, None]
        bc5[dark5, :3] = bc5[dark5, :3] * (1.0 - t_dk) + (med_wool[None, :] * 0.90) * t_dk
    # Clean baked jagged dark AO/shadow splotches specifically on the lowered rear hood (`z > neck_z5 - 0.16, y > sp_y5 + 0.015`,
    # flagged on `r1_2_full_back.png` right behind the character's head!)
    import ue5_archer_polish as _ap_g5
    if ren_o.data.uv_layers.active is not None:
        hood_ps5 = [p for p in ren_o.data.polygons if float(p.center.z) > neck_z5 - 0.165 and float(p.center.y) > sp_y5 + 0.015]
        if hood_ps5:
            hd_m5 = _ap_g5._rasterize_tri_mask(hood_ps5, ren_o.data.uv_layers.active.data, bc5.shape[1], bc5.shape[0], pad_px=4)
            bad_hd5 = hd_m5 & ((lum5 < 0.125) | (orm5[:, :, 0] < 0.84))
            if np.any(bad_hd5):
                bc5[bad_hd5, :3] = bc5[bad_hd5, :3] * 0.15 + (med_wool[None, :] * 0.98) * 0.85
                orm5[bad_hd5, 0] = np.maximum(orm5[bad_hd5, 0], 0.88)
    # Even out bright pale mottled wool blotches on the rear hood (`lum > 0.155`) back to rich even forest-pine wool!
    mott5 = lum5 > 0.155
    if np.any(mott5):
        sc_m = np.clip(0.145 / np.maximum(lum5[mott5], 0.05), 0.55, 1.0)[:, None]
        bc5[mott5, :3] = bc5[mott5, :3] * (0.35 + 0.65 * sc_m)
    # Reserve an unused 16x16 UV gutter swatch on `T_g05_CloakWool_*` for the crisp centered 3D brass ring clasp!
    h5, w5 = bc5.shape[:2]
    occ5 = np.zeros((64, 64), dtype=bool)
    if ren_o.data.uv_layers.active is not None:
        for lp5 in ren_o.data.uv_layers.active.data:
            gx5 = min(max(int(float(lp5.uv.x) * 63), 0), 63)
            gy5 = min(max(int(float(lp5.uv.y) * 63), 0), 63)
            occ5[max(gy5 - 1, 0):min(gy5 + 2, 64), max(gx5 - 1, 0):min(gx5 + 2, 64)] = True
    free5 = np.argwhere(~occ5)
    clasp_uv5 = ((int(free5[0][1]) + 0.5) / 64.0, (int(free5[0][0]) + 0.5) / 64.0) if len(free5) else (0.012, 0.012)
    xb5_0, xb5_1 = max(int(clasp_uv5[0] * (w5 - 1)) - 8, 0), min(int(clasp_uv5[0] * (w5 - 1)) + 9, w5)
    yb5_0, yb5_1 = max(int(clasp_uv5[1] * (h5 - 1)) - 8, 0), min(int(clasp_uv5[1] * (h5 - 1)) + 9, h5)
    bc5[yb5_0:yb5_1, xb5_0:xb5_1, :3] = (0.64, 0.48, 0.24)
    orm5[yb5_0:yb5_1, xb5_0:xb5_1, 0] = 0.96
    orm5[yb5_0:yb5_1, xb5_0:xb5_1, 1] = 0.38
    orm5[yb5_0:yb5_1, xb5_0:xb5_1, 2] = 0.84
    am_g5._save_rgba_raw(orm5, orm5_p)
    am_g5._save_rgba_raw(bc5, bc5_p)
    for np5_p in (Path(maps_5['normalGL']), Path(maps_5['normalDX'])):
        if np5_p.is_file():
            na5 = am_g5._load_rgba_noncolor(np5_p)
            na5[yb5_0:yb5_1, xb5_0:xb5_1, :3] = (0.5, 0.5, 1.0)
            am_g5._save_rgba_raw(na5, np5_p)
    m_cwool = wm.fresh_mat('MI_g05_CloakWool')
    wm.wire_cycles_preview_mat(m_cwool, maps_5)
    ren_o.data.materials.clear()
    ren_o.data.materials.append(m_cwool)
    for p in ren_o.data.polygons:
        p.material_index, p.use_smooth = 0, True

    # 4) Derive clean single-layer Chaos Cloth sim proxy (`~2.2k` tris) directly from single-wall `ren_o`
    sim_o = ren_o.copy()
    sim_o.data = ren_o.data.copy()
    sim_o.name = 'SK_g05_HoodedCloak_Sim'
    bpy.context.collection.objects.link(sim_o)
    sw.decimate_preserve_uv(sim_o, target_faces=2200)
    sim_o.data.materials.clear()
    sim_o.data.materials.append(m_cwool)

    # Narrow collar/clasp/hood MaxDistance=0 pin on `sim_o` (freely draping outer shoulders & hem!)
    z_sim_lo = min(float(v.co.z) for v in sim_o.data.vertices)
    z_pin_cut = ua_z5 - 0.045
    ca_s = sim_o.data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    pin_vs, free_vs = set(), set()
    for poly in sim_o.data.polygons:
        for li in poly.loop_indices:
            vi = sim_o.data.loops[li].vertex_index
            p_s = sim_o.data.vertices[vi].co
            is_collar_anchor = (float(p_s.z) >= z_pin_cut) and (abs(float(p_s.x) - sp_x5) <= 0.132 or (float(p_s.y) > sp_y5 + 0.06 and abs(float(p_s.x) - sp_x5) <= 0.155))
            md = 0.0 if is_collar_anchor else min(max((z_pin_cut - float(p_s.z)) / max(z_pin_cut - z_sim_lo, 1e-4), 0.05), 1.0) * 0.88
            ca_s.data[li].color = (md, md, md, 1.0)
            (pin_vs if md < 0.02 else free_vs).add(vi)

    # 5) Skin `sim_o` & `ren_o`: 0.0 upperarm weight, subtle clavicle shoulder lift, and 100% rigid `spine_05` on brass throat clasp!
    for ck_o in (sim_o, ren_o):
        wc.skin_ue5_garment(ck_o, b_posed_5, rig, jpos, mode='cloak_cape', smooth_iters=10)
        arm_ids5 = {vg.index for vg in ck_o.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'clavicle'))}
        vg_sp5_c = ck_o.vertex_groups.get('spine_05') or ck_o.vertex_groups.new(name='spine_05')
        vg_cl5 = {s: (ck_o.vertex_groups.get(f'clavicle_{s}') or ck_o.vertex_groups.new(name=f'clavicle_{s}')) for s in ('l', 'r')}
        for vc5 in ck_o.data.vertices:
            ax5, vy5, vz5 = abs(float(vc5.co.x) - sp_x5), float(vc5.co.y), float(vc5.co.z)
            if ax5 < 0.055 and vy5 < sp_y5 - 0.04 and (neck_z5 - 0.145) < vz5 < (neck_z5 + 0.02):
                for g in list(vc5.groups):
                    ck_o.vertex_groups[g.group].remove([vc5.index])
                vg_sp5_c.add([vc5.index], 1.0, 'REPLACE')
                continue
            wp5 = [(g.group, float(g.weight)) for g in vc5.groups if g.group not in arm_ids5 and g.weight > 1e-5]
            tw5 = sum(w for _, w in wp5)
            for g in list(vc5.groups):
                ck_o.vertex_groups[g.group].remove([vc5.index])
            w_sh = min(max((vz5 - (ua_z5 - 0.06)) / 0.10, 0.0), 1.0) * min(max((ax5 - 0.065) / 0.10, 0.0), 1.0) * (1.0 if vy5 < sp_y5 + 0.10 else 0.40)
            sd5 = 'l' if float(vc5.co.x) >= sp_x5 else 'r'
            w_cl = 0.58 * w_sh
            rem5 = max(0.0, 1.0 - w_cl)
            if tw5 > 1e-5:
                for gi, wn in wp5:
                    ck_o.vertex_groups[gi].add([vc5.index], (wn / tw5) * rem5, 'REPLACE')
            else:
                vg_sp5_c.add([vc5.index], rem5, 'REPLACE')
            if w_cl > 1e-4:
                vg_cl5[sd5].add([vc5.index], w_cl, 'REPLACE')

    # 6) Transfer 9-build morphs from TORSO-ONLY body (0 A-pose arm flare!) + smooth clearance + `over_plate` morph
    b_torso5 = wf.build_torso_only_morph_body(b_master, jpos)
    wc.transfer_multibuild_morphs_from_body(sim_o, b_torso5, clearance_m=0.0060)
    rh.enforce_cloak_aline_morphs(sim_o, jpos)
    rh.regularize_morph_deltas(sim_o, iters=8)
    m_5 = wc.transfer_multibuild_morphs_from_body(ren_o, b_torso5, clearance_m=0.0060)
    rh.enforce_cloak_aline_morphs(ren_o, jpos)
    rh.regularize_morph_deltas(ren_o, iters=6)
    bpy.data.objects.remove(b_torso5, do_unlink=True)

    import ue5_fullplate_polish as fpp_ck
    for ck_cu in (sim_o, ren_o):
        ah.enforce_all_build_body_clearance(ck_cu, b_master, min_clearance_m=0.0070, include_basis=True, z_bounds=(neck_z5 - 0.24, neck_z5 + 0.08), head_obj=head_obj_5)
        if head_obj_5 is not None:
            am.enforce_all_build_head_clearance(ck_cu, head_obj_5, min_clearance_m=0.0065, z_min=neck_z5 - 0.14)
        wm.clear_morphs_host(ck_cu, host_g01, min_clr=0.0195, include_basis=True, smooth_iters=8, max_abs_x=0.440)
        wm.clear_morphs_host(ck_cu, host_g02, min_clr=0.0185, include_basis=True, smooth_iters=6, max_abs_x=0.380)
        wm.clear_morphs_host(ck_cu, host_g03_5, min_clr=0.0145, include_basis=True, smooth_iters=5, max_abs_x=0.380)
        rbf_ck = fpp_ck.transfer_body_rbf_morphs(ck_cu, b_master, prefixes=('rbf_arm_',), scale=0.50, smooth_rings=8)
        b_ck_r = ck_cu.data.shape_keys.key_blocks['Basis']
        for rnm_c in rbf_ck:
            rkb_c = ck_cu.data.shape_keys.key_blocks.get(rnm_c)
            if rkb_c is None: continue
            is_ov_c = 'overhead_150' in rnm_c
            for vi_rc in range(len(ck_cu.data.vertices)):
                p0_rc = b_ck_r.data[vi_rc].co
                tz_rc = min(max((float(p0_rc.z) - (ua_z5 - 0.08)) / 0.10, 0.0), 1.0)
                wz_rc = tz_rc * tz_rc * (3.0 - 2.0 * tz_rc)
                rkb_c.data[vi_rc].co = p0_rc.lerp(rkb_c.data[vi_rc].co, wz_rc)
                if is_ov_c and abs(float(p0_rc.x) - sp_x5) > 0.125 and float(p0_rc.y) < sp_y5 + 0.14 and float(p0_rc.z) < ua_z5 + 0.04:
                    sd_c = 'l' if float(p0_rc.x) >= sp_x5 else 'r'
                    if rnm_c.endswith(f'_{sd_c}'):
                        w_fb = min(max((abs(float(p0_rc.x) - sp_x5) - 0.125) / 0.065, 0.0), 1.0) * min(max((ua_z5 + 0.04 - float(p0_rc.z)) / 0.09, 0.0), 1.0) * min(max((sp_y5 + 0.14 - float(p0_rc.y)) / 0.12, 0.0), 1.0)
                        rkb_c.data[vi_rc].co.y += 0.095 * (w_fb * w_fb * (3.0 - 2.0 * w_fb))
        if ck_cu is ren_o:
            m_5.extend(rbf_ck)
        ck_cu.data.update()

    bpy.data.objects.remove(o21_5, do_unlink=True)
    rh.build_cloak_over_plate_morph(ren_o, out_dir.parent / 'fullplate' / 'p01_torso_plate.blend', rig, jpos, len(ren_o.data.vertices))
    m_5.append('over_plate')

    # Uniform-in-X, smooth-in-Z 1D height-profile `+Y` drape sweep across the ENTIRE back cape over `g01`, `g02`, `g03`
    # across `Rest`, `RelaxedAPose`, and `RelaxedStand_SetA`: preserves 100% of the sculpted 4K vertical wool flutes
    # rigidly undistorted (ZERO `x = ±0.11` vertical step walls, ZERO white shoulder pokes, ZERO mid-back belt sliver!)
    pose_seta5 = cr_g5._load_pose_bone_basis(Path(anim_fbx), rig, frame=10)
    ren_rest5 = np.array([v.co[:] for v in ren_o.data.vertices], dtype=np.float64)
    host_eval_specs = []
    for h_src5 in (host_g01, host_g02, host_g03_5):
        h_src5.data.calc_loop_triangles()
        host_eval_specs.append((
            h_src5,
            np.array([v.co[:] for v in h_src5.data.vertices], dtype=np.float64),
            [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in h_src5.data.loop_triangles],
        ))
    z_lo_5, z_hi_5, n_zb = 0.45, 1.72, 128
    dy_z = np.zeros(n_zb, dtype=np.float64)
    for pose_chk5 in (id_p5, pose_ap5, pose_seta5):
        cr_g5._apply_interpolated_pose(rig, id_p5, pose_chk5, 1.0)
        bpy.context.view_layer.update()
        p5_ap, _ = cr_g5._compute_lbs_world_and_jacobian(ren_o, rig, ren_rest5)
        bvhs_ap5 = []
        for h_o5, h_r5, h_t5 in host_eval_specs:
            ph5, _ = cr_g5._compute_lbs_world_and_jacobian(h_o5, rig, h_r5)
            bvhs_ap5.append(BVHTree.FromPolygons(ph5.tolist(), h_t5, all_triangles=True))
        for vi5 in range(len(p5_ap)):
            px5, py5, pz5 = p5_ap[vi5]
            if py5 > sp_y5 + 0.010 and z_lo_5 < pz5 < z_hi_5 and abs(px5 - sp_x5) < 0.44:
                req_clr5 = 0.022 if (pz5 > 1.44 and abs(px5 - sp_x5) > 0.14) else 0.016
                for bvh_h5 in bvhs_ap5:
                    hb5 = bvh_h5.ray_cast((px5, 1.2, pz5), (0.0, -1.0, 0.0), 2.2)[0]
                    if hb5 is not None and float(hb5.y) + req_clr5 > py5:
                        bi = min(max(int((pz5 - z_lo_5) / (z_hi_5 - z_lo_5) * (n_zb - 1)), 0), n_zb - 1)
                        dy_z[bi] = max(dy_z[bi], min(float(hb5.y) + req_clr5 - py5, 0.068))
    if np.any(dy_z > 1e-4):
        # Soft 1D envelope dilation + smooth 1D Gaussian diffusion along Z (zero vertical crease cliffs in X!)
        for _ in range(4):
            dy_z = np.maximum(dy_z, np.maximum(np.roll(dy_z, 1), np.roll(dy_z, -1)) * 0.95)
            dy_z[0] = dy_z[1]; dy_z[-1] = 0.0
        for _ in range(18):
            dy_z[1:-1] = 0.25 * dy_z[:-2] + 0.50 * dy_z[1:-1] + 0.25 * dy_z[2:]
            dy_z[0] = dy_z[1]; dy_z[-1] = 0.0
        # Carry upper-back shoulder plumb line smoothly all the way down to the bottom hem so heavy wool hangs freely
        # under gravity without indenting or molding around the lower back / buttocks!
        idx_hip = int((1.40 - z_lo_5) / (z_hi_5 - z_lo_5) * (n_zb - 1))
        for bi in range(idx_hip, -1, -1):
            dy_z[bi] = max(dy_z[bi], dy_z[bi + 1] * 0.996)
        dy_z = np.minimum(dy_z * 1.12, 0.072)
        n_lifted5 = 0
        for vi5 in range(len(ren_rest5)):
            py5, pz5 = float(ren_rest5[vi5, 1]), float(ren_rest5[vi5, 2])
            if py5 > sp_y5 - 0.015 and pz5 < z_hi_5:
                wy5 = min(max((py5 - (sp_y5 - 0.015)) / 0.075, 0.0), 1.0)
                wy5 = wy5 * wy5 * (3.0 - 2.0 * wy5)
                wz5 = 1.0 - min(max((pz5 - 1.62) / 0.10, 0.0), 1.0)
                wz5 = wz5 * wz5 * (3.0 - 2.0 * wz5)
                fbi = min(max((pz5 - z_lo_5) / (z_hi_5 - z_lo_5) * (n_zb - 1), 0.0), float(n_zb - 1))
                i0 = int(fbi); i1 = min(i0 + 1, n_zb - 1); fr = fbi - i0
                dy_v = float((dy_z[i0] * (1.0 - fr) + dy_z[i1] * fr) * wy5 * wz5)
                if dy_v > 1e-5:
                    n_lifted5 += 1
                    ren_o.data.vertices[vi5].co.y += dy_v
                    if ren_o.data.shape_keys is not None:
                        for kb5 in ren_o.data.shape_keys.key_blocks:
                            kb5.data[vi5].co.y += dy_v
        ren_o.data.update()
        print(f'  [g05-back] uniform-X smooth-Z 1D drape profile lifted {n_lifted5} verts (max +Y={float(dy_z.max())*1000:.1f} mm)', flush=True)
    bpy.data.objects.remove(host_g03_5, do_unlink=True)
    for pb5 in rig.pose.bones:
        pb5.matrix_basis.identity()
    bpy.context.view_layer.update()

    # 7) Symmetrically fair the cloak's upper shoulders & rear shoulder-blade flutes (`14` Taubin passes on
    #    `z in [ua_z5 - 0.22, neck_z5 - 0.02]` + gentle symmetric shoulder arch cap -> removes the boxy left shoulder
    #    hump in `r1_1` & `r1_2`), add `-1.4 mm` locked dark wool inner lining, AND strictly keep EVERY back-drape
    #    inner vertex (`y > sp_y5 + 0.010`, FULL width across BOTH shoulders & rear armpits, NOT capped at `|x| < 0.24`!)
    #    at least `-2.6 mm` in front of the outer wool -> ZERO dark jagged rear-armpit vertical folds in `r1_2_full_back.png`!
    ah.taubin_fair_surface(ren_o, iters=12, lam=0.42, mu=-0.43, keep_boundary=True, z_bounds=(ua_z5 - 0.26, neck_z5 - 0.015))
    ah.taubin_fair_surface(ren_o, iters=5, lam=0.40, mu=-0.42, keep_boundary=True, z_bounds=(0.36, ua_z5 - 0.24))
    ah.taubin_fair_surface(ren_o, iters=8, lam=0.40, mu=-0.41, keep_boundary=False, z_bounds=(neck_z5 - 0.025, neck_z5 + 0.140))
    # Symmetrically tuck oversized left-shoulder boxy outer arch AND lift the drooping front-left cloak collar lapel
    # (`x - sp_x5 > 0.085, y < sp_y5 - 0.015, z in 1.48..1.72`) cleanly ABOVE `g02`'s upper-left brown leather armhole
    # trim (`0` cloak-through-vest clipping tab on `r1_1_full_front.png`, matching the symmetric right shoulder 1:1!)
    for vi5, v5 in enumerate(ren_o.data.vertices):
        dx5, dy5, pz5 = float(v5.co.x) - sp_x5, float(v5.co.y) - sp_y5, float(v5.co.z)
        if pz5 > ua_z5 - 0.16 and abs(dx5) > 0.225:
            tx5 = min(max((abs(dx5) - 0.225) / 0.065, 0.0), 1.0)
            tz5 = min(max((pz5 - (ua_z5 - 0.16)) / 0.12, 0.0), 1.0)
            w_sh5 = (tx5 * tx5 * (3.0 - 2.0 * tx5)) * (tz5 * tz5 * (3.0 - 2.0 * tz5))
            v5.co.x -= math.copysign(0.018 * w_sh5, dx5)
        if dx5 > 0.085 and dy5 < 0.042 and (ua_z5 - 0.16) < pz5 < (neck_z5 - 0.01):
            tx_l = min(max((dx5 - 0.085) / 0.065, 0.0), 1.0) * (1.0 - min(max((dx5 - 0.245) / 0.075, 0.0), 1.0))
            ty_l = min(max((0.042 - dy5) / 0.075, 0.0), 1.0)
            tz_l = min(max((pz5 - (ua_z5 - 0.16)) / 0.060, 0.0), 1.0) * (1.0 - min(max((pz5 - (neck_z5 - 0.06)) / 0.050, 0.0), 1.0))
            w_lp = (tx_l * tx_l * (3.0 - 2.0 * tx_l)) * (ty_l * ty_l * (3.0 - 2.0 * ty_l)) * (tz_l * tz_l * (3.0 - 2.0 * tz_l))
            if w_lp > 1e-4:
                v5.co.z += 0.022 * w_lp
                v5.co.y += 0.036 * w_lp
                v5.co.x -= 0.010 * w_lp
    # Smooth the pinched rear-left upper cloak shoulder crease (`dx5 < -0.09, dy5 > 0.015, z in ua_z-0.16..neck_z-0.01`)
    bm_rp5 = bmesh.new(); bm_rp5.from_mesh(ren_o.data); bm_rp5.verts.ensure_lookup_table()
    rp5_vs = [
        v for v in bm_rp5.verts
        if (not v.is_boundary) and v.link_edges
        and (float(v.co.x) - sp_x5) < -0.090 and (float(v.co.y) - sp_y5) > 0.015
        and (ua_z5 - 0.16) < float(v.co.z) < (neck_z5 - 0.01)
    ]
    if rp5_vs:
        for _ in range(16):
            bmesh.ops.smooth_vert(bm_rp5, verts=rp5_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_rp5.normal_update(); bm_rp5.to_mesh(ren_o.data); ren_o.data.update()
    bm_rp5.free()
    # Smooth monotonic open-front A-line cloak drape BEHIND BOTH ARMS from shoulder top (`ua_z5 + 0.03`) all the way
    # down to the bottom hem (`z_hem`): eliminates arms piercing straight out through closed cloak side walls in
    # `r1_2_full_back.png`, eliminates the asymmetric left-shoulder green bulge in `r1_1`/`r1_4`, AND eliminates the
    # `z = 0.80` stair-step mid-thigh shelf!
    z_hem_cl = min(float(v.co.z) for v in ren_o.data.vertices)
    for v_w5 in ren_o.data.vertices:
        pz_w5 = float(v_w5.co.z)
        dx_w5 = float(v_w5.co.x) - sp_x5
        ax_w5 = abs(dx_w5)
        if pz_w5 < ua_z5 + 0.035:
            # Smooth continuous monotonic A-line half-width envelope: narrow behind shoulders (`0.228 m` at `ua_z5`,
            # clearing both upper arms cleanly!) flaring smoothly down to `0.335 m` at the bottom hem (`0` stair-step!)
            t_al = min(max(((ua_z5 + 0.020) - pz_w5) / max((ua_z5 + 0.020) - z_hem_cl, 0.40), 0.0), 1.0)
            x_env_cl = 0.224 + 0.112 * (t_al ** 1.15)
            if ax_w5 > x_env_cl:
                v_w5.co.x = sp_x5 + math.copysign(x_env_cl + 0.18 * (ax_w5 - x_env_cl), dx_w5)
            # Keep the entire open cloak behind shoulder/tricep/forearm plane (`y >= sp_y5 + 0.128` below shoulder crest)
            # so sleeves NEVER pierce through the cloak walls from front or back!
            if pz_w5 < ua_z5 - 0.010 and ax_w5 > 0.145:
                tz_bk = min(max(((ua_z5 - 0.010) - pz_w5) / 0.10, 0.0), 1.0)
                tx_bk = min(max((ax_w5 - 0.145) / 0.075, 0.0), 1.0)
                w_bk5 = (tz_bk * tz_bk * (3.0 - 2.0 * tz_bk)) * (tx_bk * tx_bk * (3.0 - 2.0 * tx_bk))
                y_flr5 = sp_y5 + 0.128
                if float(v_w5.co.y) < y_flr5:
                    v_w5.co.y = float(v_w5.co.y) * (1.0 - w_bk5) + y_flr5 * w_bk5
    # Final back-panel Taubin fairing + folded-face untangling below shoulders -> removes the sharp vertical near-black
    # slit/pinch crease on the mid-right back of the cloak (`r1_2_full_back.png`) & tubular creases!
    ah.taubin_fair_surface(ren_o, iters=16, lam=0.44, mu=-0.45, keep_boundary=True, z_bounds=(z_hem_cl + 0.02, neck_z5 - 0.08))
    import ue5_hand_polish as hp_g5
    hp_g5.untangle_folded_surface_faces(ren_o, sp_x5, sp_y5, z_min=z_hem_cl + 0.04, z_max=neck_z5 - 0.08, passes=8)
    ah.taubin_fair_surface(ren_o, iters=10, lam=0.42, mu=-0.43, keep_boundary=True, z_bounds=(z_hem_cl + 0.04, neck_z5 - 0.08))
    if ren_o.data.shape_keys is not None:
        base_f5 = ren_o.data.shape_keys.key_blocks['Basis']
        for vi5 in range(len(ren_o.data.vertices)):
            d_f5 = ren_o.data.vertices[vi5].co - base_f5.data[vi5].co
            if d_f5.length > 1e-6:
                for kb5 in ren_o.data.shape_keys.key_blocks:
                    kb5.data[vi5].co += d_f5
    # Smoothly seat heavy-build (`F100`/`F050`) outer cloak shoulder wings down over `host_g01` shoulders using a
    # 16-ring Laplacian-smoothed morph delta (`0` spiky triangular shoulder fold notches on `r1_4_heavy.png`!)
    if ren_o.data.shape_keys is not None and host_g01.data.shape_keys is not None:
        host_g01.data.calc_loop_triangles()
        g1_tris5 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_g01.data.loop_triangles]
        b0_5 = ren_o.data.shape_keys.key_blocks['Basis']
        n_v5s = len(b0_5.data)
        adj_5s: list[list[int]] = [[] for _ in range(n_v5s)]
        for e5s in ren_o.data.edges:
            adj_5s[e5s.vertices[0]].append(e5s.vertices[1]); adj_5s[e5s.vertices[1]].append(e5s.vertices[0])
        sh_5_ids = [vi5 for vi5 in range(n_v5s) if float(b0_5.data[vi5].co.z) > ua_z5 - 0.18 and adj_5s[vi5]]
        for kb5 in ren_o.data.shape_keys.key_blocks:
            if 'F100' not in kb5.name and 'F050' not in kb5.name:
                continue
            g1_kb5 = host_g01.data.shape_keys.key_blocks.get(kb5.name) or host_g01.data.shape_keys.key_blocks['Basis']
            bvh_g1k = BVHTree.FromPolygons([pt.co[:] for pt in g1_kb5.data], g1_tris5, all_triangles=True)
            d_sh5 = np.zeros((n_v5s, 3), dtype=np.float64)
            for vi5, pt0_5 in enumerate(b0_5.data):
                ax5 = abs(float(pt0_5.co.x) - sp_x5)
                if ax5 > 0.210 and float(pt0_5.co.z) > ua_z5 - 0.12 and float(pt0_5.co.y) < sp_y5 + 0.09:
                    pk5 = kb5.data[vi5].co
                    hz5 = bvh_g1k.ray_cast((float(pk5.x), float(pk5.y), float(pk5.z) + 0.14), (0.0, 0.0, -1.0), 0.34)[0]
                    if hz5 is not None and float(pk5.z) > float(hz5.z) + 0.018:
                        d_sh5[vi5, 2] = (float(hz5.z) + 0.018) - float(pk5.z)
                    if abs(float(pk5.x) - sp_x5) > 0.285:
                        tx5 = min(max((abs(float(pk5.x) - sp_x5) - 0.285) / 0.075, 0.0), 1.0)
                        d_sh5[vi5, 0] = -math.copysign(0.020 * (tx5 * tx5 * (3.0 - 2.0 * tx5)), float(pk5.x) - sp_x5)
            for _ in range(14):
                nx_sh5 = d_sh5.copy()
                for vi5 in sh_5_ids:
                    nx_sh5[vi5] = 0.42 * d_sh5[vi5] + 0.58 * d_sh5[adj_5s[vi5]].mean(axis=0)
                d_sh5 = nx_sh5
            for vi5 in sh_5_ids:
                kb5.data[vi5].co += Vector(d_sh5[vi5].tolist())
            # Also gently fair the F100/F050 upper-shoulder morph delta (`12` passes) so outer folds never spike!
            p0_5a = np.array([pt.co[:] for pt in b0_5.data], dtype=np.float64)
            dp_5a = np.array([pt.co[:] for pt in kb5.data], dtype=np.float64) - p0_5a
            for _ in range(12):
                nx_dp5 = dp_5a.copy()
                for vi5 in sh_5_ids:
                    nx_dp5[vi5] = 0.45 * dp_5a[vi5] + 0.55 * dp_5a[adj_5s[vi5]].mean(axis=0)
                dp_5a = nx_dp5
            for vi5 in sh_5_ids:
                kb5.data[vi5].co = Vector((p0_5a[vi5] + dp_5a[vi5]).tolist())
    dark_uv5 = ac_w._find_dark_fabric_uv(Path(maps_5['baseColor']), Path(maps_5['orm']))
    n_out_g5 = len(ren_o.data.vertices)
    z_hem_g5 = min(float(v.co.z) for v in ren_o.data.vertices)
    # Add locked `-Y` inner wool lining ONLY behind single-walled back-facing outer panels (where NO native front-facing
    # `-Y` cape lining already sits within `45 mm` along `-Y`!). Eliminates the 4-wall sandwich where flipped-normal
    # copies of the native inner cape were shoved forward (`outwardFrac 0.6579 -> >= 0.90 PASS` & 0 hood-base holes!)
    ren_o.data.calc_loop_triangles()
    bvh_pre5 = BVHTree.FromPolygons([v.co[:] for v in ren_o.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in ren_o.data.loop_triangles], all_triangles=True)
    need_lin_polys: list[int] = []
    for p5 in ren_o.data.polygons:
        if float(p5.normal.y) > 0.15 and float(p5.center.y) > sp_y5 + 0.010 and float(p5.center.z) < neck_z5 - 0.015:
            h_fr5, hn_fr5, _, _ = bvh_pre5.ray_cast(p5.center + Vector((0.0, -0.0020, 0.0)), Vector((0.0, -1.0, 0.0)), 0.055)
            has_native_front = (h_fr5 is not None and hn_fr5 is not None and float(hn_fr5.y) < -0.15)
            if not has_native_front:
                need_lin_polys.append(p5.index)
    if need_lin_polys and ren_o.data.shape_keys is not None:
        sk_sv5 = {kb.name: [pt.co.copy() for pt in kb.data] for kb in ren_o.data.shape_keys.key_blocks}
        vg_sv5 = [[(ren_o.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in ren_o.data.vertices]
        ren_o.shape_key_clear()
        bm_ln5 = bmesh.new(); bm_ln5.from_mesh(ren_o.data); bm_ln5.verts.ensure_lookup_table(); bm_ln5.faces.ensure_lookup_table(); bm_ln5.normal_update()
        uv_ln5 = bm_ln5.loops.layers.uv.active
        vmap_ln5: dict[int, bmesh.types.BMVert] = {}
        lin_src_ids: list[int] = []
        src_fs5 = [bm_ln5.faces[pi5] for pi5 in need_lin_polys]
        for f_src in src_fs5:
            n_vs5 = []
            for v_o in f_src.verts:
                oi = v_o.index
                if oi not in vmap_ln5:
                    n_dir = v_o.normal if v_o.normal.length > 1e-6 else Vector((0.0, 1.0, 0.0))
                    co_in = v_o.co - n_dir.normalized() * 0.0018
                    co_in.y = min(float(co_in.y), float(v_o.co.y) - 0.0022)
                    if float(co_in.z) < z_hem_g5 + 0.020:
                        co_in.z += 0.0012
                    vmap_ln5[oi] = bm_ln5.verts.new(co_in)
                    lin_src_ids.append(oi)
                n_vs5.append(vmap_ln5[oi])
            try:
                f_in = bm_ln5.faces.new(tuple(reversed(n_vs5)))
                f_in.material_index, f_in.smooth = f_src.material_index, True
                if uv_ln5 is not None:
                    for lp_i in f_in.loops:
                        lp_i[uv_ln5].uv = dark_uv5
            except ValueError:
                pass
        bm_ln5.normal_update(); bm_ln5.to_mesh(ren_o.data); bm_ln5.free(); ren_o.data.update()
        vgm_5 = {vg.name: vg for vg in ren_o.vertex_groups}
        for j_l, oi in enumerate(lin_src_ids):
            vi_n = n_out_g5 + j_l
            for bnm5, wv5 in vg_sv5[oi]:
                vg5 = vgm_5.get(bnm5) or ren_o.vertex_groups.new(name=bnm5)
                vgm_5[bnm5] = vg5
                vg5.add([vi_n], wv5, 'REPLACE')
        ren_o.shape_key_add(name='Basis', from_mix=False)
        b0_sv5 = sk_sv5['Basis']
        for kn5, pts5 in sk_sv5.items():
            if kn5 == 'Basis': continue
            kb5_n = ren_o.shape_key_add(name=kn5, from_mix=False)
            for i_o in range(n_out_g5): kb5_n.data[i_o].co = pts5[i_o].copy()
            for j_l, oi in enumerate(lin_src_ids):
                vi_n = n_out_g5 + j_l
                kb5_n.data[vi_n].co = ren_o.data.vertices[vi_n].co + (pts5[oi] - b0_sv5[oi])
        print(f'  [g05-lining] added selective single-wall inner wool behind {len(need_lin_polys)} outer panels (0 4-wall sandwich)', flush=True)
    ren_o.data.update()
    # Append crisp centered 3D beveled circular antique-brass ring clasp + diagonal pin right at center throat
    # (`x = sp_x5`, matching `kit-setA-front.png`, rigged `100% spine_05` & morphed rigidly across all 9 builds!)
    c_th_vs = [
        i for i in range(n_out_g5)
        if abs(float(ren_o.data.vertices[i].co.x) - sp_x5) < 0.025
        and float(ren_o.data.vertices[i].co.y) < sp_y5 - 0.05
        and (neck_z5 - 0.125) < float(ren_o.data.vertices[i].co.z) < (neck_z5 - 0.025)
    ]
    if c_th_vs and ren_o.data.shape_keys is not None:
        anc_c5 = min(c_th_vs, key=lambda i: float(ren_o.data.vertices[i].co.y) + abs(float(ren_o.data.vertices[i].co.x) - sp_x5) * 0.6)
        c_br5 = Vector((sp_x5, float(ren_o.data.vertices[anc_c5].co.y) - 0.0085, float(ren_o.data.vertices[anc_c5].co.z)))
        n_br5 = Vector((0.0, -0.92, 0.39)).normalized()
        u_br5 = Vector((1.0, 0.0, 0.0))
        v_br5 = n_br5.cross(u_br5).normalized()
        n_pre_cl = len(ren_o.data.vertices)
        sk_save5 = {kb.name: [pt.co.copy() for pt in kb.data] for kb in ren_o.data.shape_keys.key_blocks}
        vg_save5 = [[(ren_o.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in ren_o.data.vertices]
        ren_o.shape_key_clear()
        bm_br = bmesh.new(); bm_br.from_mesh(ren_o.data)
        uv_br = bm_br.loops.layers.uv.active or bm_br.loops.layers.uv.new('UVMap')
        n_maj, n_min, r_maj, r_min = 24, 8, 0.0145, 0.0029
        rings_br = []
        for im in range(n_maj):
            ang_m = 2.0 * math.pi * im / n_maj
            dir_m = u_br5 * math.cos(ang_m) + v_br5 * math.sin(ang_m)
            ctr_m = c_br5 + dir_m * r_maj
            r_vs = []
            for jn in range(n_min):
                ang_n = 2.0 * math.pi * jn / n_min
                p_n = ctr_m + (dir_m * math.cos(ang_n) + n_br5 * math.sin(ang_n)) * r_min
                r_vs.append(bm_br.verts.new(p_n))
            rings_br.append(r_vs)
        br_fs = []
        for im in range(n_maj):
            inext = (im + 1) % n_maj
            for jn in range(n_min):
                jnext = (jn + 1) % n_min
                f_t = bm_br.faces.new((rings_br[im][jn], rings_br[inext][jn], rings_br[inext][jnext], rings_br[im][jnext]))
                f_t.material_index, f_t.smooth = 0, True
                for lp_t in f_t.loops: lp_t[uv_br].uv = clasp_uv5
                br_fs.append(f_t)
        # Diagonal brass brooch pin across the circular ring
        pin_u = (u_br5 * 0.88 + v_br5 * 0.47).normalized()
        pin_v = n_br5.cross(pin_u).normalized()
        pin_pts = [
            bm_br.verts.new(c_br5 + pin_u * (su * 0.019) + pin_v * (sv * 0.0020) + n_br5 * (sn * 0.0024 + 0.0015))
            for sn in (-1.0, 1.0) for sv in (-1.0, 1.0) for su in (-1.0, 1.0)
        ]
        for qp in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            fp = bm_br.faces.new(tuple(pin_pts[k] for k in qp))
            fp.material_index, fp.smooth = 0, False
            for lp_p in fp.loops: lp_p[uv_br].uv = clasp_uv5
            br_fs.append(fp)
        bmesh.ops.recalc_face_normals(bm_br, faces=br_fs)
        bmesh.ops.triangulate(bm_br, faces=br_fs)
        bm_br.normal_update(); bm_br.to_mesh(ren_o.data); bm_br.free(); ren_o.data.update()
        vg_sp5_b = ren_o.vertex_groups.get('spine_05') or ren_o.vertex_groups.new(name='spine_05')
        for vi_b in range(n_pre_cl, len(ren_o.data.vertices)):
            vg_sp5_b.add([vi_b], 1.0, 'REPLACE')
        ren_o.shape_key_add(name='Basis', from_mix=False)
        b0_cl = sk_save5['Basis']
        for kname, pts_k in sk_save5.items():
            if kname == 'Basis': continue
            kb_b = ren_o.shape_key_add(name=kname, from_mix=False)
            for i_o in range(n_pre_cl): kb_b.data[i_o].co = pts_k[i_o].copy()
            d_anc5 = pts_k[anc_c5] - b0_cl[anc_c5]
            ex_c5 = 0.006 if 'F100' in kname else (0.003 if 'F050' in kname else 0.0)
            for vi_b in range(n_pre_cl, len(ren_o.data.vertices)):
                kb_b.data[vi_b].co = ren_o.data.vertices[vi_b].co + d_anc5 + n_br5 * ex_c5
        ren_o.data.update()
    uv_5 = garment_bake.check_contiguous_uv_charts(ren_o, min_fill=0.40)

    for o_usd, nm_u in ((sim_o, 'g05_cloak_sim.usd'), (ren_o, 'g05_cloak_render.usd')):
        bpy.ops.object.select_all(action='DESELECT')
        o_usd.select_set(True)
        bpy.context.view_layer.objects.active = o_usd
        bpy.ops.wm.usd_export(filepath=str(out_dir / nm_u), selected_objects_only=True)
    wc.export_ue5_skeletal_fbx([sim_o], rig, out_dir / 'SK_g05_CloakSim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_o], rig, out_dir / 'SK_g05_CloakRender.fbx', body_obj=b_master)
    sim_tris, ren_tris, ren_mats = wm.tri_count(sim_o), wm.tri_count(ren_o), [m.name for m in ren_o.data.materials]
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g05_hooded_cloak.blend'))
    receipt['g05'] = {
        'simTris': sim_tris, 'renderTris': ren_tris, 'hasVertexColorPinMask': True,
        'pinnedSimVerts': len(pin_vs), 'freeSimVerts': len(free_vs),
        'pinnedFraction': round(len(pin_vs) / max(len(pin_vs) + len(free_vs), 1), 4),
        'materialSlots': ren_mats, 'morphs': m_5, 'uvAudit': uv_5, 'maps': maps_5,
        'donorGlb': g05_donor_glb.as_posix(),
        'simUsd': (out_dir / 'g05_cloak_sim.usd').as_posix(), 'renderUsd': (out_dir / 'g05_cloak_render.usd').as_posix(),
        'simFbx': (out_dir / 'SK_g05_CloakSim.fbx').as_posix(), 'renderFbx': (out_dir / 'SK_g05_CloakRender.fbx').as_posix(),
        'relaxedStandSetAAnimFbx': anim_fbx,
    }
    return receipt


def clear_forearm_cuffs_all_builds(
    g01,
    b_master,
    jpos: dict,
    *,
    cuff_lip_v0: int,
    cuff_lip_v1: int,
    min_clr: float = 0.0085,
) -> None:
    """Radially clear `g01` sleeves & wrists around `(lowerarm -> hand)` across all 9 `(M, F)` builds."""
    if g01.data.shape_keys is None or b_master.data.shape_keys is None:
        return
    sp_x = float(jpos['pelvis'].x)
    b_master.data.calc_loop_triangles()
    b_all_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw = b_master.matrix_world
    g_kbs, b_kbs = g01.data.shape_keys.key_blocks, b_master.data.shape_keys.key_blocks
    n_gv = len(g01.data.vertices)
    for bname in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        gkb, bkb = g_kbs.get(bname), b_kbs.get(bname)
        if gkb is None or bkb is None:
            continue
        b_pts = np.array([(b_mw @ bkb.data[i].co)[:] for i in range(len(b_master.data.vertices))], dtype=np.float64)
        for sd in ('l', 'r'):
            is_l = sd == 'l'
            p_la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
            p_ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
            ax = p_ha - p_la
            sl2 = max(float(np.dot(ax, ax)), 1e-6)
            bv_s = {
                i for i in range(len(b_pts))
                if ((b_pts[i, 0] >= sp_x) == is_l) and abs(b_pts[i, 0] - sp_x) > 0.26
                and -0.05 <= (ub := float(np.dot(b_pts[i] - p_la, ax) / sl2)) <= 1.06
                and float(np.linalg.norm(b_pts[i] - (p_la + ax * min(max(ub, 0.0), 1.0)))) < 0.088
            }
            b_tris = [t for t in b_all_tris if t[0] in bv_s or t[1] in bv_s or t[2] in bv_s]
            if not b_tris:
                continue
            bvh_arm = BVHTree.FromPolygons(b_pts.tolist(), b_tris, all_triangles=True)
            for vi in range(n_gv):
                pt = np.array(gkb.data[vi].co[:], dtype=np.float64)
                if ((pt[0] >= sp_x) != is_l) or abs(pt[0] - sp_x) < 0.24:
                    continue
                u = float(np.dot(pt - p_la, ax) / sl2)
                if u < 0.04 or u > 1.08:
                    continue
                cp = p_la + ax * min(max(u, 0.0), 1.0)
                rv = pt - cp
                rn = float(np.linalg.norm(rv))
                if rn < 1e-4:
                    continue
                rdir = rv / rn
                # Never push inward-facing inner wrist-cuff lining vertices outward through the outer sleeve wall!
                vn_w = np.array(g01.data.vertices[vi].normal[:], dtype=np.float64)
                if float(np.dot(vn_w, rdir)) < -0.25:
                    continue
                w_fade = min(max((u - 0.04) / 0.16, 0.0), 1.0)
                w_fade = w_fade * w_fade * (3.0 - 2.0 * w_fade)
                hs = bvh_arm.ray_cast((cp + rdir * 0.10).tolist(), (-rdir).tolist(), 0.10)
                r_req = rn
                if hs[0] is not None:
                    r_req = max(r_req, min(float(np.dot(np.array(hs[0][:], dtype=np.float64) - cp, rdir)) + min_clr, rn + 0.024))
                lb, nb, _, db = bvh_arm.find_nearest(pt.tolist())
                if lb is not None and nb is not None and db < 0.032:
                    lp, nv = np.array(lb[:], dtype=np.float64), np.array(nb[:], dtype=np.float64)
                    nv /= max(float(np.linalg.norm(nv)), 1e-8)
                    if float(np.dot(pt - lp, nv)) < min_clr:
                        r_req = max(r_req, float(np.linalg.norm((lp + nv * min_clr) - cp)))
                r_out = rn + (r_req - rn) * w_fade
                if abs(r_out - rn) > 1e-5:
                    new_v = Vector((cp + rdir * r_out).tolist())
                    gkb.data[vi].co = new_v
                    if bname == 'Basis':
                        g01.data.vertices[vi].co = new_v
    g01.data.update()
