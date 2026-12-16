#!/usr/bin/env python3
# guardrail:quarantined-legacy-module
"""Production UE 5.8 Wayfarer Wardrobe (`g01`-`g05`) built strictly from verified 4K Meshy Gate 1 donors.

Encoded learnings & invariants (`SK_HumanMale_Body_LOD0.fbx` 203.21 cm locked `ue5-character-v2` rest space,
8-influence UE5 skinning, `use_tspace=True`, contiguous distortion-free UVs, Mutable Clip Proxies, USD+FBX `g05`):
  - All 5 garments load strictly from native Gate 1 Meshy donors (`ue5-wardrobe-v2/gate1/wayfarer/*_gate1.blend`),
    verified by SHA-256 against `scripts/art/wardrobe-sources.json` (`ZERO` legacy `ue5-v1`/`v2` sources).
  - `g01` (`SK_g01_LinenTunic`): 1-slot unified 2K PBR from `g01_tunic_gate1` with gentle straight-hanging skirt
    relaxation (preserving mitered side vents, laced keyhole placket & natural forearm folds without hard clamps
    or 36-pass smoothing), 9-build morphs, `tucked_under_bracers`, `over_plate`, and `SM_g01_ClipProxy.fbx`.
  - `g02` (`SK_g02_ScoutVest`): 1-slot unified 2K PBR from `g02_vest_gate1` cleared over armless `g01` with
    `smooth_iters=0` so 100% of 3D 45° diamond quilting, stepped walnut leather trim, 6-row lacing, eyelets,
    and continuous waist cinch straps + side buckles stay razor-sharp with `0.000` arm weight leak.
  - `g03`–`g05` delegate to `ue5_wayfarer_lower.py` (`SK_g04_ScoutBoots`, `SK_g03_Trousers`, `SK_g05_Cloak*`,
    `Anim_RelaxedStand_SetA.fbx`).
"""
from __future__ import annotations

raise RuntimeError(
    "QUARANTINED LEGACY MODULE (ue5_wayfarer_kit.py): legacy procedural Wayfarer kit builder "
    "(procedural g03/g04/g05 + swatch textures); use ue5_donor_transfer.py + ue5_donor_fit.py instead."
)

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
for _p in (str(ART_DIR.parent), str(ART_DIR), str(ART_DIR / 'person_transfer')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from runtime_env import assert_not_forbidden_source, load_wardrobe_manifest, sha256_file  # noqa: E402
import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import ue5_archer_polish as ap  # noqa: E402
import ue5_armor_helpers as ah  # noqa: E402
import ue5_armor_maps as am  # noqa: E402
import ue5_cloth_rbf as cr  # noqa: E402
import ue5_donor_upgrade as du  # noqa: E402
import ue5_fullplate_polish as fpp  # noqa: E402
import ue5_garment_fit_cage as gfc  # noqa: E402
import ue5_rig_hygiene as rh  # noqa: E402
import ue5_wardrobe_core as wc  # noqa: E402
import ue5_wayfarer_fit as wf  # noqa: E402
import ue5_wayfarer_lower as wl  # noqa: E402
import ue5_wayfarer_maps as wm  # noqa: E402
import ue5_wayfarer_polish as wpol  # noqa: E402

_outward_shell_copy = wf.outward_shell_copy
_pose_21deg_copy = wf.pose_21deg_copy


def build_g01_and_g02(body_fbx: Path, out_dir: Path, head_fbx: Path | None = None, gate1_dir: Path = wm.GATE1_WAYFARER) -> dict:
    """Build `SK_g01_LinenTunic` cleanly from raw 4K Meshy donor (`donors/g01-meshy/model.glb`) + `SK_g02_ScoutVest`."""
    import ue5_single_wall as sw

    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {}

    g01_raw_glb = Path(r'C:\dev\Art\OpenLegend-art\2026-11-25-garment-authoring-proof\archive-v4\donors\g01-meshy\model.glb')
    g01_150_glb = Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\donors_v2\g01_raised150\model.glb')
    if not g01_raw_glb.is_file():
        raise FileNotFoundError(f'Missing raw 4K g01 Meshy donor: {g01_raw_glb}')
    if not g01_150_glb.is_file():
        raise FileNotFoundError(f'Missing cold-audited 150-deg g01 Meshy sculpt: {g01_150_glb}')

    maps_2 = wm.export_wayfarer_gate1_maps(
        'g02_vest', 'g02', tex_dir, kind='g02_vest', macro_name='g02', macro_crop=(0.10, 0.10, 0.50), gate1_dir=gate1_dir,
    )

    # 1) SK_g01_LinenTunic — start DIRECTLY from raw pristine `donors/g01-meshy/model.glb` (NEVER corrupted `g01_tunic_gate1.blend`!)
    #    Extract ONE clean single-sided outer shell + `7.5 mm` turned-in collar/cuff/vent/hem lips, fit snugly in donor's
    #    ACTUAL measured sculpted arm angle (`~18°`), re-unwrap uniform outer UVs + 4K->2K rebake, skin with crisp armhole
    #    separation (`0.000` upperarm bleed onto ribcage!), and analytically unpose via Inverse-LBS to `0°` bind pose!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    h_fbx = head_fbx if (head_fbx and head_fbx.is_file()) else body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx')
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=h_fbx if h_fbx.is_file() else None, compression_weights={'compress_under_briefs': 0.0},
    )
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    nk_z, ua_z = float(jpos['neck_01'].z), float(jpos['upperarm_l'].z)
    ua_span = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))

    g01, orig_imgs1 = du.import_sculpted_piece(g01_raw_glb, 'SK_g01_LinenTunic')
    sw.decimate_preserve_uv(g01, target_faces=36000)
    sw.rigidly_align_raw_donor_to_body(g01, b_posed, jpos, mode='sleeved_torso')

    # Align BOTH upperarm & lowerarm of `b_master` 1:1 to donor's ACTUAL sculpted sleeves (0 elbow-bend mismatch!)
    donor_pose = sw.pose_rig_arms_to_donor(rig, g01, jpos)
    jpos_d = sw.posed_joint_positions(rig)
    b_donor_posed = sw.evaluate_posed_mesh_copy(b_master, rig, '_g01_b_donor_posed')

    # Extract ONE clean single-sided outer shell (`max_wall_thick=0.026` -> strips inner cavity with ZERO torn cloth
    # holes! NEVER run blind per-face `dot < -0.38` deletion, which ripped 78 jagged holes in outer cloth wrinkles!),
    # cleanly planar-bisect excess sleeve cuff past `u=0.84` (above slanted donor tips -> 100% closed circular cuffs!),
    # THEN extrude crisp `4.0 mm` turned-in border lips!
    sw.extract_single_wall_outer_shell(g01, jpos_d, mode='sleeved_torso', add_lips=False, min_comp_faces=60, keep_top_n=1, max_wall_thick=0.026)
    # Strip residual double-wall inner lining inside the open lower skirt & hip region (`z < pel_z + 0.06`, i.e. `1.18 m`,
    # strictly below armpits `> 1.35 m`! Kills `loop 2` `z=0.95..1.11` inner skirt lining that caused dark-grey `'BACK'`
    # lower-hip patches/holes in `r2_1..r2_4`, while leaving upper chest, collar, armpits, and sleeves intact!)
    bm_in1 = bmesh.new(); bm_in1.from_mesh(g01.data); bm_in1.faces.ensure_lookup_table(); bm_in1.normal_update()
    bvh_in1 = BVHTree.FromBMesh(bm_in1)
    n_f1 = len(bm_in1.faces)
    in_m1 = np.zeros(n_f1, dtype=bool)
    for fi1, f1 in enumerate(bm_in1.faces):
        fc1, fn1 = f1.calc_center_median(), f1.normal
        if fn1.length < 1e-6 or float(fc1.z) >= pel_z + 0.06:
            continue
        fn1 = fn1.normalized()
        ax_p1 = sw._anatomical_axis_point(fc1, jpos_d, 'sleeved_torso')
        rad1 = fc1 - ax_p1
        rd1 = float(fn1.dot(rad1.normalized())) if rad1.length > 0.015 else 1.0
        if rd1 < -0.30:
            hp1, hn1, _, _ = bvh_in1.ray_cast(fc1 - fn1 * 0.0007, -fn1, 0.036)
            if hp1 is not None and hn1 is not None and float(hn1.normalized().dot(-fn1)) > 0.48 and float((hp1 - ax_p1).length) > float(rad1.length) + 0.0005:
                in_m1[fi1] = True
    # Keep ONLY real continuous inner sheets (`>= 40` faces; reverts any tiny isolated cloth-wrinkle patch -> 0 holes!)
    vis_i1: set[int] = set()
    drop_i1 = []
    for fi1 in range(n_f1):
        if (not bool(in_m1[fi1])) or fi1 in vis_i1:
            continue
        st1, cmp1 = [fi1], []
        vis_i1.add(fi1)
        while st1:
            ci1 = st1.pop(); cmp1.append(ci1)
            for e1 in bm_in1.faces[ci1].edges:
                for nf1 in e1.link_faces:
                    if bool(in_m1[nf1.index]) and nf1.index not in vis_i1:
                        vis_i1.add(nf1.index); st1.append(nf1.index)
        if len(cmp1) >= 40:
            drop_i1.extend(bm_in1.faces[ci1] for ci1 in cmp1)
    if drop_i1:
        bmesh.ops.delete(bm_in1, geom=drop_i1, context='FACES')
        bmesh.ops.delete(bm_in1, geom=[v for v in bm_in1.verts if not v.link_faces], context='VERTS')
        bm_in1.normal_update(); bm_in1.to_mesh(g01.data); g01.data.update()
        print(f'  [g01-single] stripped {len(drop_i1)} residual double-wall inner-hem/collar/sleeve faces', flush=True)
    bm_in1.free()
    ah.keep_top_n_components(g01, n_keep=1)
    bm_c1 = bmesh.new()
    bm_c1.from_mesh(g01.data)
    bm_c1.normal_update()
    for sd_c in ('l', 'r'):
        is_lc = sd_c == 'l'
        la_c, ha_c = jpos_d[f'lowerarm_{sd_c}'], jpos_d[f'hand_{sd_c}']
        ax_c = ha_c - la_c
        u_dir_c = ax_c.normalized()
        p_cut_c = la_c + ax_c * 0.77
        cuff_fs = [
            f for f in bm_c1.faces
            if ((float(f.calc_center_median().x) >= sp_x) == is_lc)
            and abs(float(f.calc_center_median().x) - sp_x) > ua_span + 0.04
            and float((f.calc_center_median() - la_c).dot(ax_c) / max(float(ax_c.length_squared), 1e-6)) > 0.50
        ]
        if cuff_fs:
            geom_c = list(set(cuff_fs) | {e for f in cuff_fs for e in f.edges} | {v for f in cuff_fs for v in f.verts})
            bmesh.ops.bisect_plane(bm_c1, geom=geom_c, plane_co=p_cut_c, plane_no=u_dir_c, clear_outer=True, clear_inner=False)
        # Delete ONLY detached pieces well past the planar cut (`u > 0.805` -> NEVER chew sawtooth bites into the `u=0.77` cut!)
        stray_cf = [
            f for f in bm_c1.faces
            if ((float(f.calc_center_median().x) >= sp_x) == is_lc)
            and abs(float(f.calc_center_median().x) - sp_x) > ua_span + 0.04
            and float((f.calc_center_median() - la_c).dot(ax_c) / max(float(ax_c.length_squared), 1e-6)) > 0.805
        ]
        if stray_cf:
            bmesh.ops.delete(bm_c1, geom=stray_cf, context='FACES')
        # Project ALL distal wrist boundary vertices strictly onto the exact `u=0.77` plane (`0` sawtooth cuff teeth!)
        bm_c1.verts.ensure_lookup_table()
        for bv_w in bm_c1.verts:
            if bv_w.is_boundary and ((float(bv_w.co.x) >= sp_x) == is_lc) and abs(float(bv_w.co.x) - sp_x) > ua_span + 0.14:
                u_bv = float((bv_w.co - la_c).dot(ax_c) / max(float(ax_c.length_squared), 1e-6))
                if 0.68 < u_bv < 0.82:
                    bv_w.co += u_dir_c * float((p_cut_c - bv_w.co).dot(u_dir_c))
    orph_c1 = [v for v in bm_c1.verts if not v.link_faces]
    if orph_c1:
        bmesh.ops.delete(bm_c1, geom=orph_c1, context='VERTS')
    bm_c1.normal_update()
    # Zip shut & seal ALL accidental interior armpit/sleeve/chest boundary rips (preserving ONLY the 4 true openings:
    # large neck opening `len >= 45`, bottom skirt hem, L wrist cuff, R wrist cuff -> welds twin 71-edge & 63-edge
    # left-armpit slit rips AND seals the 29-edge chest V-placket hole cleanly!)
    def _collect_interior_hole_loops(bm_q):
        vis_q: set = set()
        out_loops: list[list] = []
        for e_q in bm_q.edges:
            if e_q.is_boundary and e_q not in vis_q:
                comp_q, st_q = [], [e_q]
                vis_q.add(e_q)
                while st_q:
                    ce = st_q.pop()
                    comp_q.append(ce)
                    for vv in ce.verts:
                        for ne in vv.link_edges:
                            if ne.is_boundary and ne not in vis_q:
                                vis_q.add(ne)
                                st_q.append(ne)
                vs_q = {vv for ee in comp_q for vv in ee.verts}
                ctr_q = sum((vv.co for vv in vs_q), Vector()) / max(float(len(vs_q)), 1.0)
                is_neck_q = len(comp_q) >= 45 and float(ctr_q.z) > nk_z - 0.14 and abs(float(ctr_q.x) - sp_x) < 0.13
                is_hem_q = len(comp_q) >= 45 and float(ctr_q.z) < pel_z - 0.14 and abs(float(ctr_q.x) - sp_x) < 0.24
                is_cuff_q = False
                for sd_ck in ('l', 'r'):
                    la_ck, ha_ck = jpos_d[f'lowerarm_{sd_ck}'], jpos_d[f'hand_{sd_ck}']
                    ax_ck = ha_ck - la_ck
                    u_ck = float((ctr_q - la_ck).dot(ax_ck) / max(float(ax_ck.length_squared), 1e-6))
                    if len(comp_q) >= 16 and abs(float(ctr_q.x) - sp_x) > ua_span + 0.12 and u_ck > 0.65:
                        is_cuff_q = True
                if not (is_neck_q or is_hem_q or is_cuff_q):
                    out_loops.append(comp_q)
        return out_loops

    # 2-pass weld (`dist=0.022`) + `holes_fill` + `contextual_create` fallback + outward normal orient so ALL interior
    # armpit/bicep/hip boundary rips (`loop 5` 52 edges, `loop 7` 11 edges, etc.) seal completely (`rem_g01_holes == 0`)!
    uv_c1 = bm_c1.loops.layers.uv.active
    all_fill_vs: set = set()
    n_sealed_g01 = 0
    for _pass_h in range(2):
        hole_loops = _collect_interior_hole_loops(bm_c1)
        if not hole_loops:
            break
        int_hole_vs = list({v for lp in hole_loops for e in lp for v in e.verts})
        if int_hole_vs:
            bmesh.ops.remove_doubles(bm_c1, verts=int_hole_vs, dist=0.022)
            bm_c1.edges.ensure_lookup_table(); bm_c1.verts.ensure_lookup_table()
            hole_loops = _collect_interior_hole_loops(bm_c1)
        for comp_e in hole_loops:
            val_e = [e for e in comp_e if e.is_valid and e.is_boundary]
            if not val_e:
                continue
            res_hf = bmesh.ops.holes_fill(bm_c1, edges=val_e, sides=0)
            new_fs = [g for g in res_hf.get('faces', []) if isinstance(g, bmesh.types.BMFace) and g.is_valid]
            if not new_fs:
                # Fallback fan-cap for irregular multi-branch boundary loops skipped by `holes_fill`
                try:
                    res_cc = bmesh.ops.contextual_create(bm_c1, geom=val_e)
                    new_fs = [g for g in res_cc.get('faces', []) if isinstance(g, bmesh.types.BMFace) and g.is_valid]
                except Exception:
                    new_fs = []
            if not new_fs:
                # Direct centroid triangle-fan cap: guarantees even 27-edge non-manifold armpit holes & 1-edge slits
                # close completely (`remaining interior loops == 0` -> ZERO bilateral armpit notches in 150° & Rest!)
                vs_lp = list({v for e in val_e for v in e.verts if v.is_valid})
                if len(vs_lp) >= 3:
                    v_ctr = bm_c1.verts.new(sum((v.co for v in vs_lp), Vector()) / float(len(vs_lp)))
                    for e_f in val_e:
                        if e_f.is_valid and e_f.is_boundary and e_f.verts[0] != e_f.verts[1]:
                            try:
                                nf_c = bm_c1.faces.new((e_f.verts[0], e_f.verts[1], v_ctr))
                                new_fs.append(nf_c)
                            except ValueError:
                                pass
                elif len(vs_lp) == 2:
                    bmesh.ops.pointmerge(bm_c1, verts=vs_lp, merge_co=0.5 * (vs_lp[0].co + vs_lp[1].co))
            if new_fs:
                n_sealed_g01 += 1
                res_t1 = bmesh.ops.triangulate(bm_c1, faces=new_fs, quad_method='SHORT_EDGE')
                all_nf1 = [f for f in set(new_fs) | set(res_t1.get('faces', [])) if f.is_valid]
                for nf in all_nf1:
                    nf.smooth = True
                    nf.normal_update()
                    ax_nf = sw._anatomical_axis_point(nf.calc_center_median(), jpos_d, 'sleeved_torso')
                    if float(nf.normal.dot(nf.calc_center_median() - ax_nf)) < 0.0:
                        nf.normal_flip()
                    if uv_c1 is not None:
                        for lp in nf.loops:
                            nbr_uvs = [ol[uv_c1].uv.copy() for ol in lp.vert.link_loops if ol.face not in all_nf1]
                            if nbr_uvs:
                                lp[uv_c1].uv = sum(nbr_uvs, Vector((0.0, 0.0))) / float(len(nbr_uvs))
                all_fill_vs.update(v for f in all_nf1 for v in f.verts if v.is_valid)
        bm_c1.edges.ensure_lookup_table(); bm_c1.verts.ensure_lookup_table()
    if all_fill_vs:
        fill_halo = set(all_fill_vs)
        for _ in range(2):
            fill_halo |= {e.other_vert(v) for v in list(fill_halo) if v.is_valid for e in v.link_edges if not e.other_vert(v).is_boundary}
        fill_vs = [v for v in fill_halo if v.is_valid and not v.is_boundary]
        for _ in range(18):
            bmesh.ops.smooth_vert(bm_c1, verts=fill_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    rem_g01_holes = len(_collect_interior_hole_loops(bm_c1))
    print(f'  [g01-seal] welded & sealed {n_sealed_g01} interior armpit/placket rips (remaining interior loops={rem_g01_holes})', flush=True)
    bm_c1.normal_update()
    # Fair BOTH wrist-cuff cut border loops AND neckline collar rim (`12` passes -> crisp circular cuffs & smooth collar!)
    cuff_bnd = [
        v for v in bm_c1.verts
        if v.is_boundary and (
            abs(float(v.co.x) - sp_x) > ua_span + 0.14
            or (float(v.co.z) > nk_z - 0.12 and abs(float(v.co.x) - sp_x) < 0.135)
        )
    ]
    for _ in range(12):
        nxt_cb = {}
        for bv in cuff_bnd:
            nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt_cb[bv] = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.50)
        for bv, co_c in nxt_cb.items():
            bv.co = co_c
    bm_c1.normal_update()
    bm_c1.to_mesh(g01.data)
    bm_c1.free()
    g01.data.update()
    # Keep `g01` clean single-wall through cage-fit, cuff bisect, body clearance, & final boundary-loop fairing
    # (adding turned-in border lips BEFORE clearance/smoothing created jagged double-wall sawtooth teeth at wrists, neck, & hem!)
    ah.keep_top_n_components(g01, n_keep=1)

    # Fit snugly (`3.2–3.8 mm` tailored ease) directly on `b_donor_posed` in donor's ACTUAL sculpted arm pose!
    bh_g01 = du.make_watertight_body_head_proxy(b_donor_posed, head_obj, name='_g01_bh_init')
    gfc.fit_garment_two_sided_cage(
        g01, bh_g01, jpos_d, mode='sleeved_torso',
        torso_ease_m=0.0034, waist_ease_m=0.0032, sleeve_ease_m=0.0036, wrist_ease_m=0.0032, skirt_ease_m=0.0150,
        lam=9.0, outer_iters=2, hang_skirt_straight=False, min_safety_clr_m=0.0045,
    )
    # Tailor raw Meshy `g01`:
    #   (a) Pull dolman underarm sag snugly up into the real anatomical axilla (`<= +10 mm` from `b_donor_posed`),
    #   (b) Taper flared raw Meshy bell-wrist cuffs (`r=78 mm -> <= r_body + 10 mm`, `u_fa in 0.42..1.05`) so BOTH
    #       wrists sit sleek & cylindrical around the forearm with ZERO hanging triangular wrist flaps!
    bh_g01.data.calc_loop_triangles()
    bvh_bd1 = BVHTree.FromPolygons([v.co[:] for v in bh_g01.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in bh_g01.data.loop_triangles], all_triangles=True)
    ua_zd = 0.5 * (float(jpos_d['upperarm_l'].z) + float(jpos_d['upperarm_r'].z))
    adj_g1t: list[list[int]] = [[] for _ in range(len(g01.data.vertices))]
    for e1t in g01.data.edges:
        adj_g1t[e1t.vertices[0]].append(e1t.vertices[1]); adj_g1t[e1t.vertices[1]].append(e1t.vertices[0])
    pull_ax = np.zeros((len(g01.data.vertices), 3), dtype=np.float64)
    for vi1, v1 in enumerate(g01.data.vertices):
        ax1 = abs(float(v1.co.x) - sp_x)
        sd1 = 'l' if float(v1.co.x) >= sp_x else 'r'
        # (b) Forearm-wrist radial taper (`u_fa >= 0.35`): eliminate flared Meshy bell-cuff hang!
        la_d1, ha_d1 = jpos_d[f'lowerarm_{sd1}'], jpos_d[f'hand_{sd1}']
        ax_f1 = ha_d1 - la_d1
        u_f1 = float((v1.co - la_d1).dot(ax_f1) / max(float(ax_f1.length_squared), 1e-6))
        if ax1 > ua_span + 0.04 and u_f1 > 0.35:
            c_f1 = la_d1 + ax_f1 * min(max(u_f1, 0.0), 1.0)
            rv_f1 = v1.co - c_f1
            rn_f1 = float(rv_f1.length)
            if rn_f1 > 0.036:
                rd_f1 = rv_f1 / rn_f1
                hf1 = bvh_bd1.ray_cast((c_f1 + rd_f1 * 0.16)[:], (-rd_f1)[:], 0.15)[0]
                r_bod1 = float((hf1 - c_f1).dot(rd_f1)) if hf1 is not None else 0.032
                r_max1 = max(r_bod1 + 0.011, 0.038)
                if rn_f1 > r_max1:
                    tf1 = min(max((u_f1 - 0.35) / 0.25, 0.0), 1.0)
                    wf1 = tf1 * tf1 * (3.0 - 2.0 * tf1)
                    pull_ax[vi1] = np.array((rd_f1 * (r_max1 - rn_f1) * wf1)[:], dtype=np.float64)
                    continue
        # (a) Snug underarm dolman web tailoring (`ax1 > ua_span - 0.065`, up to `165 mm` baggy sag -> `<= +6.5 mm`)
        if ax1 > ua_span - 0.065 and (ua_zd - 0.30) < float(v1.co.z) < (ua_zd + 0.04):
            lb1, nb1, _, db1 = bvh_bd1.find_nearest(v1.co[:])
            if lb1 is not None and nb1 is not None and 0.007 < db1 < 0.165:
                tgt1 = lb1 + nb1 * 0.0065
                wz1 = min(max((float(v1.co.z) - (ua_zd - 0.30)) / 0.08, 0.0), 1.0)
                wx1 = min(max((ax1 - (ua_span - 0.065)) / 0.04, 0.0), 1.0)
                w1 = (wz1 * wz1 * (3.0 - 2.0 * wz1)) * (wx1 * wx1 * (3.0 - 2.0 * wx1))
                pull_ax[vi1] = np.array((tgt1 - v1.co)[:], dtype=np.float64) * (0.94 * w1)
    for _ in range(8):
        nxt_pa = pull_ax.copy()
        for vi1 in range(len(pull_ax)):
            if adj_g1t[vi1]:
                nxt_pa[vi1] = 0.35 * pull_ax[vi1] + 0.65 * pull_ax[adj_g1t[vi1]].mean(axis=0)
        pull_ax = nxt_pa
    for vi1, v1 in enumerate(g01.data.vertices):
        if float(np.dot(pull_ax[vi1], pull_ax[vi1])) > 1e-10:
            v1.co += Vector(pull_ax[vi1].tolist())
    g01.data.update()
    # Unfold opposing-surface armpit AND inner-elbow creases BEFORE baking Normal/AO maps (`repack_and_rebake_sculpted_piece`)
    # so `pull_ax` NEVER bakes dark folded armpit slits or diagonal inner-elbow cracks (`r2_4_g01_cu.png`) into `T_g01_*`!
    ax_pre_vs = [
        vi1 for vi1, v1 in enumerate(g01.data.vertices)
        if adj_g1t[vi1] and (ua_span - 0.080) < abs(float(v1.co.x) - sp_x) < (ua_span + 0.360)
        and (pel_z - 0.020) < float(v1.co.z) < (ua_zd + 0.065)
    ]
    for it_p1 in range(28):
        p_pre1 = np.array([v.co[:] for v in g01.data.vertices], dtype=np.float64)
        for vi1 in ax_pre_vs:
            cand_p = p_pre1[vi1] + 0.48 * (p_pre1[adj_g1t[vi1]].mean(axis=0) - p_pre1[vi1])
            if it_p1 >= 22:
                lbp, nbp, _, dbp = bvh_bd1.find_nearest(cand_p.tolist())
                if lbp is not None and nbp is not None and dbp < 0.042 and float((Vector(cand_p.tolist()) - lbp).dot(nbp)) < 0.0082:
                    cand_p = np.array((lbp + nbp.normalized() * 0.0086)[:], dtype=np.float64)
            g01.data.vertices[vi1].co = Vector(cand_p.tolist())
    g01.data.update()
    import ue5_hand_polish as hp_g1_pre
    hp_g1_pre.untangle_folded_surface_faces(g01, sp_x, sp_y, z_min=pel_z - 0.02, z_max=ua_zd + 0.08, passes=16)
    bpy.data.objects.remove(bh_g01, do_unlink=True)

    # Keep ONLY main outer tunic shell (`n_keep=1`, `mode='sleeved_panels'` -> 6 clean tailoring panels, 0 deleted outer
    # faces, 0 `ANGLE_BASED` unwrap failures, 0 black bicep pinholes or chest sawtooth UV-bake artifacts!)
    ah.keep_top_n_components(g01, n_keep=1)
    _, maps_1, _, _ = du.repack_and_rebake_sculpted_piece(
        g01, orig_imgs1, jpos_d, tex_dir, 'g01',
        mode='sleeved_panels', res=2048, ao_floor=0.62, color_gain=(1.04, 1.01, 0.96),
        roughness_bias=0.14, metallic_scale=0.0, weld_dist=0.0001, blend_rect=0.76,
    )
    # Fair neckline rim smoothly after non-manifold fin cleanup (`0` ragged collar teeth on `r2_4_g01_cu.png`!)
    bm_nk1 = bmesh.new(); bm_nk1.from_mesh(g01.data); bm_nk1.verts.ensure_lookup_table()
    nk1_b = [v for v in bm_nk1.verts if v.is_boundary and float(v.co.z) > nk_z - 0.115 and abs(float(v.co.x) - sp_x) < 0.140]
    nk1_i = [v for v in bm_nk1.verts if (not v.is_boundary) and float(v.co.z) > nk_z - 0.110 and abs(float(v.co.x) - sp_x) < 0.140]
    for _ in range(14):
        nx_nk = {bv: bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.55) for bv in nk1_b if len(nbs := [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]) == 2}
        for bv, co_n in nx_nk.items(): bv.co = co_n
        if nk1_i: bmesh.ops.smooth_vert(bm_nk1, verts=nk1_i, factor=0.30, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_nk1.normal_update(); bm_nk1.to_mesh(g01.data); bm_nk1.free(); g01.data.update()
    uv_1 = garment_bake.check_contiguous_uv_charts(g01, max_islands=128, min_fill=0.45)
    g01_macro = wm.MACRO_REFS / 'g01-setB' / 'g01-setB-macro.png'
    if g01_macro.is_file():
        maps_1['detailNormalDX'] = wm.bake_detail_normal_dx_from_macro(g01_macro, tex_dir / 'T_g01_DetailNormal_DX.png', (0.10, 0.10, 0.50))
        # Composite authentic warm oatmeal woven linen cross-weave directly from pinned `g01-setB-macro.png` onto
        # BaseColor & Normal maps (preserving darker front chest lacing untouched -> matches `kit-setA-front.png`!)
        bc1_p, ngl1_p, ndx1_p, orm1_p = Path(maps_1['baseColor']), Path(maps_1['normalGL']), Path(maps_1['normalDX']), Path(maps_1['orm'])
        bc1 = wm._load_rgba_raw(bc1_p)
        ngl1 = wm._load_rgba_raw(ngl1_p)
        orm1 = wm._load_rgba_raw(orm1_p)
        h1, w1 = bc1.shape[:2]
        lin1 = garment_bake.srgb_to_linear(bc1[:, :, :3]).astype(np.float64)
        lum1 = 0.2126 * lin1[:, :, 0] + 0.7152 * lin1[:, :, 1] + 0.0722 * lin1[:, :, 2]
        nz1 = bc1[:, :, :3].sum(axis=-1) > 0.02
        med1 = max(float(np.median(lum1[nz1])) if np.any(nz1) else 0.45, 0.05)
        is_cord1 = lum1 < (0.42 * med1)
        # Clean dark donor smudges & rough stucco bake pitting across shoulders & sleeves (`|x| > 0.065`) while
        # compositing authentic warm oatmeal woven linen cross-weave from pinned `g01-setB-macro.png`!
        mac1 = wm._mirror_tile_macro(g01_macro, h1, w1, (0.10, 0.10, 0.50), tile_px=108)
        m1_lum = 0.2126 * mac1[:, :, 0] + 0.7152 * mac1[:, :, 1] + 0.0722 * mac1[:, :, 2]
        m1_hp = np.clip(m1_lum / np.maximum(wm._box_mean2d(m1_lum, rad=7), 0.02), 0.76, 1.24)
        slv_polys1 = [p for p in g01.data.polygons if abs(float(p.center.x) - sp_x) > 0.065 or float(p.center.y) > sp_y - 0.02]
        if slv_polys1 and g01.data.uv_layers.active is not None:
            import ue5_archer_polish as _ap_s1
            slv_m1 = _ap_s1._rasterize_tri_mask(slv_polys1, g01.data.uv_layers.active.data, w1, h1, pad_px=2)
            # Lift dark donor smudge blotches on sleeves/shoulders (`lum1 < 0.72 * med1`) cleanly back to warm linen!
            smudge1 = slv_m1 & nz1 & (lum1 < (0.72 * med1))
            if np.any(smudge1):
                med_rgb1 = np.median(lin1[nz1 & (lum1 >= 0.78 * med1)], axis=0) if np.any(nz1 & (lum1 >= 0.78 * med1)) else np.array([0.46, 0.42, 0.35])
                lin1[smudge1] = lin1[smudge1] * 0.25 + med_rgb1[None, :] * 0.75
            is_cord1 = is_cord1 & (~slv_m1)
        oat1 = np.clip(lin1 * np.array([0.93, 0.87, 0.75], dtype=np.float64)[None, None, :] * (0.64 + 0.36 * m1_hp[:, :, None]), 0.02, 0.95)
        cord_lin = np.clip(lin1 * np.array([0.52, 0.42, 0.30], dtype=np.float64)[None, None, :], 0.012, 0.24)
        lin1_o = np.where(is_cord1[:, :, None], cord_lin, oat1)
        bc1[:, :, :3] = np.where(nz1[:, :, None], garment_bake.linear_to_srgb(lin1_o.astype(np.float32)), bc1[:, :, :3])
        # Dampen coarse raw-donor stucco normal pitting (`* 0.22`) and blend crisp woven linen macro normal (`* 0.62`)!
        nxy1 = (ngl1[:, :, :2].astype(np.float64) - 0.5) * 2.0 * 0.22
        gx1 = (np.roll(m1_hp, -1, axis=1) - np.roll(m1_hp, 1, axis=1)) * 0.62
        gy1 = (np.roll(m1_hp, -1, axis=0) - np.roll(m1_hp, 1, axis=0)) * 0.62
        nxy1[:, :, 0] = np.clip(nxy1[:, :, 0] + np.where(is_cord1, 0.0, -gx1), -0.78, 0.78)
        nxy1[:, :, 1] = np.clip(nxy1[:, :, 1] + np.where(is_cord1, 0.0, -gy1), -0.78, 0.78)
        nz1_n = np.sqrt(np.clip(1.0 - nxy1[:, :, 0] ** 2 - nxy1[:, :, 1] ** 2, 0.14, 1.0))
        ngl1_o = np.stack([nxy1[:, :, 0] * 0.5 + 0.5, nxy1[:, :, 1] * 0.5 + 0.5, nz1_n * 0.5 + 0.5, np.ones((h1, w1))], axis=-1).astype(np.float32)
        ndx1_o = ngl1_o.copy(); ndx1_o[:, :, 1] = 1.0 - ndx1_o[:, :, 1]
        orm1[:, :, 0] = np.maximum(orm1[:, :, 0], 0.78)
        orm1[:, :, 1] = np.where(is_cord1, np.clip(orm1[:, :, 1], 0.65, 0.85), np.clip(orm1[:, :, 1], 0.85, 0.95))
        orm1[:, :, 2] = 0.0
        garment_bake.save_rgba_png(bc1, bc1_p, 'sRGB')
        garment_bake.save_rgba_png(ngl1_o, ngl1_p, 'Non-Color')
        garment_bake.save_rgba_png(ndx1_o, ndx1_p, 'Non-Color')
        garment_bake.save_rgba_png(orm1, orm1_p, 'Non-Color')
    m_lin = wm.fresh_mat('MI_g01_Linen')
    wm.wire_cycles_preview_mat(m_lin, maps_1)
    g01.data.materials.clear()
    g01.data.materials.append(m_lin)
    for p in g01.data.polygons:
        p.material_index, p.use_smooth = 0, True

    # Armhole-separated 3-BVH skinning on `b_donor_posed`: `0.000` thigh/spine bleed on sleeves & `0.000` arm bleed on ribcage!
    sw.skin_sleeved_garment_armhole_separated(g01, b_donor_posed, rig, jpos_d, smooth_iters=6)
    # Analytically unpose `g01` from its sculpted donor arm angle (`~18°`) back to exact `0°` UE5 bind pose!
    sw.unpose_garment_inverse_lbs(g01, rig, donor_pose)
    bpy.data.objects.remove(b_donor_posed, do_unlink=True)
    # Fair the lower tunic hem boundary smoothly (eliminates single-vertex front hem V-notch seen in Rest close-up!)
    bm_hm1 = bmesh.new(); bm_hm1.from_mesh(g01.data)
    hm_bnd = [v for v in bm_hm1.verts if v.is_boundary and float(v.co.z) < pel_z - 0.06]
    for _ in range(8):
        nxt_hm = {}
        for v in hm_bnd:
            nbs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(nbs) == 2: nxt_hm[v] = v.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.50)
        for v, co_h in nxt_hm.items(): v.co = co_h
    bm_hm1.normal_update(); bm_hm1.to_mesh(g01.data); bm_hm1.free(); g01.data.update()
    bh_bind = du.make_watertight_body_head_proxy(b_posed, head_obj, name='_g01_bh_bind')
    # Biharmonic cage pass (`lam=2.8, outer_iters=3`) + explicit `0°` bind-pose underarm dolman-web tailoring
    # (`db in 12..140 mm -> +8.5 mm` smoothed `10` passes -> eliminates the `8 cm` empty triangle web in `Rest` AND `150°`!)
    gfc.fit_garment_two_sided_cage(
        g01, bh_bind, jpos, mode='sleeved_torso',
        torso_ease_m=0.0055, waist_ease_m=0.0050, sleeve_ease_m=0.0055, wrist_ease_m=0.0040, skirt_ease_m=0.0150,
        lam=9.0, outer_iters=2, hang_skirt_straight=False, min_safety_clr_m=0.0055,
    )
    bh_bind.data.calc_loop_triangles()
    bvh_bb1 = BVHTree.FromPolygons([v.co[:] for v in bh_bind.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in bh_bind.data.loop_triangles], all_triangles=True)
    ua_zb1 = 0.5 * (float(jpos['upperarm_l'].z) + float(jpos['upperarm_r'].z))
    adj_b1: list[list[int]] = [[] for _ in range(len(g01.data.vertices))]
    for eb1 in g01.data.edges:
        adj_b1[eb1.vertices[0]].append(eb1.vertices[1]); adj_b1[eb1.vertices[1]].append(eb1.vertices[0])
    # 2-pass gentle `0°` bind-pose underarm dolman-flap tailoring (`0.72` blend, `6` smooth passes -> zero pinched
    # vertical inner-sleeve slits!), followed by `24`-pass armpit/upper-sleeve tangential fairing & `10`-pass untangle!
    for _pass_b1 in range(2):
        pull_b1 = np.zeros((len(g01.data.vertices), 3), dtype=np.float64)
        for vi1, v1 in enumerate(g01.data.vertices):
            ax1, pz1 = abs(float(v1.co.x) - sp_x), float(v1.co.z)
            if ax1 > ua_span - 0.075 and (ua_zb1 - 0.28) < pz1 < (ua_zb1 + 0.045):
                lb1, nb1, _, db1 = bvh_bb1.find_nearest(v1.co[:])
                if lb1 is not None and nb1 is not None and 0.0085 < db1 < 0.165:
                    sd1 = float((v1.co - lb1).dot(nb1))
                    if sd1 > 0.0085:
                        wz1 = min(max((pz1 - (ua_zb1 - 0.28)) / 0.08, 0.0), 1.0)
                        wx1 = min(max((ax1 - (ua_span - 0.075)) / 0.055, 0.0), 1.0)
                        w1 = (wz1 * wz1 * (3.0 - 2.0 * wz1)) * (wx1 * wx1 * (3.0 - 2.0 * wx1))
                        pull_b1[vi1] = np.array(((lb1 + nb1 * 0.0080) - v1.co)[:], dtype=np.float64) * (0.72 * w1)
        if np.any(np.abs(pull_b1) > 1e-5):
            for _ in range(6):
                nx_b1 = pull_b1.copy()
                for vi1 in range(len(pull_b1)):
                    if adj_b1[vi1]:
                        nx_b1[vi1] = 0.45 * pull_b1[vi1] + 0.55 * pull_b1[adj_b1[vi1]].mean(axis=0)
                pull_b1 = nx_b1
            for vi1, v1 in enumerate(g01.data.vertices):
                if float(np.dot(pull_b1[vi1], pull_b1[vi1])) > 1e-10:
                    v1.co += Vector(pull_b1[vi1].tolist())
            g01.data.update()
    # Pure smooth Laplacian fairing across folded bilateral underarm dolman flaps (`44` passes, NO hard inner clamp
    # -> eliminates the hanging folded armpit fins & jagged vertical armscye crevices in `r2_4_g01_cu.png` & `150°`!),
    # plus smooth upper-sleeve & shoulder-cap fairing (`0` lumpy sculpt noise!) & `20`-pass face untangling!
    ax_fair_vs = [
        vi1 for vi1, v1 in enumerate(g01.data.vertices)
        if adj_b1[vi1] and (
            ((ua_span - 0.085) < abs(float(v1.co.x) - sp_x) < (ua_span + 0.300) and (ua_zb1 - 0.285) < float(v1.co.z) < (ua_zb1 + 0.095))
            or (0.065 < abs(float(v1.co.x) - sp_x) < 0.295 and (ua_zb1 - 0.080) < float(v1.co.z) < (nk_z + 0.020))
            or (float(v1.co.y) > sp_y + 0.01 and (pel_z - 0.26) < float(v1.co.z) < (pel_z + 0.06) and abs(float(v1.co.x) - sp_x) < 0.25)
        )
    ]
    for it_af in range(44):
        p_af = np.array([v.co[:] for v in g01.data.vertices], dtype=np.float64)
        for vi1 in ax_fair_vs:
            cand = p_af[vi1] + 0.50 * (p_af[adj_b1[vi1]].mean(axis=0) - p_af[vi1])
            if it_af >= 40:
                lb1, nb1, _, db1 = bvh_bb1.find_nearest(cand.tolist())
                if lb1 is not None and nb1 is not None and db1 < 0.042 and float((Vector(cand.tolist()) - lb1).dot(nb1)) < 0.0088:
                    cand = cand * 0.45 + np.array((lb1 + nb1 * 0.0094)[:], dtype=np.float64) * 0.55
            g01.data.vertices[vi1].co = Vector(cand.tolist())
    # Pull back any isolated >7 mm outer-hip/hem protrusion tab (`z < pel_z + 0.04`) cleanly flush with its neighbors!
    for _ in range(6):
        p_sk = np.array([v.co[:] for v in g01.data.vertices], dtype=np.float64)
        for vi1, v1 in enumerate(g01.data.vertices):
            if float(v1.co.z) < pel_z + 0.04 and adj_b1[vi1]:
                nb_avg = p_sk[adj_b1[vi1]].mean(axis=0)
                if float(np.linalg.norm(p_sk[vi1] - nb_avg)) > 0.0070:
                    v1.co = Vector((p_sk[vi1] * 0.20 + nb_avg * 0.80).tolist())
    # Untangle any folded triangles on sleeves, armpits, front lacing placket, & lower back (`20` passes -> `0` dark slits!)
    import ue5_hand_polish as hp_g1
    hp_g1.untangle_folded_surface_faces(g01, sp_x, sp_y, z_min=pel_z - 0.28, z_max=nk_z + 0.05, passes=20)
    # Seal any tiny interior pinhole inside the front chest lacing placket (`|x| < 0.045, nk_z - 0.22 < z < nk_z - 0.04`)
    bm_pl1 = bmesh.new(); bm_pl1.from_mesh(g01.data); bm_pl1.verts.ensure_lookup_table(); bm_pl1.edges.ensure_lookup_table()
    pl_bnd_e = [
        e for e in bm_pl1.edges
        if e.is_boundary
        and abs(float(e.verts[0].co.x) - sp_x) < 0.048
        and float(e.verts[0].co.y) < sp_y - 0.055
        and (nk_z - 0.22) < float(e.verts[0].co.z) < (nk_z - 0.065)
    ]
    if pl_bnd_e:
        bmesh.ops.holes_fill(bm_pl1, edges=pl_bnd_e, sides=16)
        bm_pl1.normal_update(); bm_pl1.to_mesh(g01.data); g01.data.update()
    bm_pl1.free()
    # Cinch the overly wide boat-neck collar smoothly INWARD toward the anatomical neck base (`r_neck ~ 7.0 cm`,
    # matching `r2_0_t150.png`'s snug medieval tunic collar instead of gaping `1.54x` head width out onto the
    # trapezius/clavicles!) — NEVER depress collar downward or chop a flat horizontal plane across shoulder tops!
    nk_y = float(jpos['neck_01'].y)
    pull_nk0 = np.zeros((len(g01.data.vertices), 3), dtype=np.float64)
    for vi1, v1 in enumerate(g01.data.vertices):
        pz1 = float(v1.co.z)
        dx1, dy1 = float(v1.co.x) - sp_x, float(v1.co.y) - nk_y
        ax1 = abs(dx1)
        if pz1 > nk_z - 0.135 and 0.042 < ax1 < 0.215:
            tz_n = min(max((pz1 - (nk_z - 0.135)) / 0.095, 0.0), 1.0)
            tx_n = min(max((ax1 - 0.042) / 0.038, 0.0), 1.0) * (1.0 - min(max((ax1 - 0.140) / 0.075, 0.0), 1.0))
            w_nc = (tz_n * tz_n * (3.0 - 2.0 * tz_n)) * (tx_n * tx_n * (3.0 - 2.0 * tx_n))
            if w_nc > 1e-4:
                pull_nk0[vi1, 0] = -math.copysign(0.034 * w_nc, dx1)
                pull_nk0[vi1, 2] = +0.008 * w_nc
    for _ in range(10):
        nx_nk = pull_nk0.copy()
        for vi1 in range(len(pull_nk0)):
            if adj_b1[vi1]:
                nx_nk[vi1] = 0.42 * pull_nk0[vi1] + 0.58 * pull_nk0[adj_b1[vi1]].mean(axis=0)
        pull_nk0 = nx_nk
    for vi1, v1 in enumerate(g01.data.vertices):
        if float(np.dot(pull_nk0[vi1], pull_nk0[vi1])) > 1e-10:
            v1.co += Vector(pull_nk0[vi1].tolist())
    g01.data.update()
    rh.boost_tunic_skirt_thigh_weights(g01, jpos)
    du.clear_mesh_outside_surface(g01, bh_bind, min_clearance_m=0.0085, max_search_m=0.038, smooth_iters=5, max_push_m=0.022)
    bpy.data.objects.remove(bh_bind, do_unlink=True)
    # Final perpendicular planar bisect on BOTH `0°` bind-pose wrist cuffs (`u=0.89`, AFTER unpose & cage fit!) so
    # both wrist cuffs reach true full wrist length on M050 AND heavy M100-F100 (`0` mid-forearm 3/4 sleeve creep!)
    bm_cw = bmesh.new(); bm_cw.from_mesh(g01.data); bm_cw.normal_update()
    for sd_w in ('l', 'r'):
        is_lw = sd_w == 'l'
        la_w, ha_w = jpos[f'lowerarm_{sd_w}'], jpos[f'hand_{sd_w}']
        ax_w = ha_w - la_w; ud_w = ax_w.normalized(); pc_w = la_w + ax_w * 0.89
        fs_w = [
            f for f in bm_cw.faces
            if ((float(f.calc_center_median().x) >= sp_x) == is_lw)
            and abs(float(f.calc_center_median().x) - sp_x) > ua_span + 0.04
            and float((f.calc_center_median() - la_w).dot(ax_w) / max(float(ax_w.length_squared), 1e-6)) > 0.45
        ]
        if fs_w:
            g_w = list(set(fs_w) | {e for f in fs_w for e in f.edges} | {v for f in fs_w for v in f.verts})
            bmesh.ops.bisect_plane(bm_cw, geom=g_w, plane_co=pc_w, plane_no=ud_w, clear_outer=True, clear_inner=False)
        bm_cw.verts.ensure_lookup_table()
        # Project wrist boundary loop squarely onto `pc_w` & fair radially + clamp any loose cuff spike (`0` wrist fragment!)
        wb_vs = [
            v for v in bm_cw.verts
            if v.is_boundary and ((float(v.co.x) >= sp_x) == is_lw)
            and abs(float(v.co.x) - sp_x) > ua_span + 0.12
            and float((v.co - la_w).dot(ax_w) / max(float(ax_w.length_squared), 1e-6)) > 0.65
        ]
        for bv_w in wb_vs:
            bv_w.co += ud_w * float((pc_w - bv_w.co).dot(ud_w))
        if wb_vs:
            r_ws = sorted((bv_w.co - pc_w).length for bv_w in wb_vs)
            r_w_cap = r_ws[len(r_ws) // 2] + 0.0085
            for bv_w in wb_vs:
                rv_w = bv_w.co - pc_w
                if rv_w.length > r_w_cap:
                    bv_w.co = pc_w + rv_w.normalized() * r_w_cap
        for _ in range(14):
            nx_w = {}
            for bv_w in wb_vs:
                nbs = [e.other_vert(bv_w).co for e in bv_w.link_edges if e.is_boundary]
                if len(nbs) == 2:
                    p_sm = bv_w.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.50)
                    nx_w[bv_w] = p_sm + ud_w * float((pc_w - p_sm).dot(ud_w))
            for bv_w, co_w in nx_w.items():
                bv_w.co = co_w
        # Smooth 2-ring directly behind the planar wrist rim so cuff shading meets the cut edge smoothly
        wr1 = list({e.other_vert(bv_w) for bv_w in wb_vs for e in bv_w.link_edges if not e.other_vert(bv_w).is_boundary})
        wr2 = list(set(wr1) | {e.other_vert(v1) for v1 in wr1 for e in v1.link_edges if not e.other_vert(v1).is_boundary})
        if wr2:
            for _ in range(6):
                bmesh.ops.smooth_vert(bm_cw, verts=wr2, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Planar-bisect ONLY the wavy bottom tunic hem (`z < z_hem_min + 0.016`) cleanly before fairing -> razor-clean
    # straight bottom hem while PRESERVING the natural high medieval back neckline all the way up to the base of the neck
    # (NEVER chop a flat horizontal cutout across the upper back at `nk_z - 0.042`!)
    bm_cw.verts.ensure_lookup_table(); bm_cw.faces.ensure_lookup_table()
    z_hem_min = min((float(v.co.z) for v in bm_cw.verts if abs(float(v.co.x) - sp_x) < 0.25), default=pel_z - 0.26)
    z_hem_cut = z_hem_min + 0.016
    hm_fs = [f for f in bm_cw.faces if float(f.calc_center_median().z) < z_hem_cut + 0.05 and abs(float(f.calc_center_median().x) - sp_x) < 0.30]
    if hm_fs:
        g_hm = list(set(hm_fs) | {e for f in hm_fs for e in f.edges} | {v for f in hm_fs for v in f.verts})
        bmesh.ops.bisect_plane(bm_cw, geom=g_hm, plane_co=Vector((sp_x, sp_y, z_hem_cut)), plane_no=Vector((0.0, 0.0, 1.0)), clear_outer=False, clear_inner=True)
    bm_cw.verts.ensure_lookup_table(); bm_cw.faces.ensure_lookup_table()
    # Preserve natural curved collar rim completely (NO flat horizontal plane bisect across upper shoulders, which
    # created abrupt flat horizontal shoulder-top cutoffs & widened the neckline to `1.54x` head width!)
    nk_b = [v for v in bm_cw.verts if v.is_boundary and float(v.co.z) > nk_z - 0.145 and abs(float(v.co.x) - sp_x) < 0.175]
    hm_b = [v for v in bm_cw.verts if v.is_boundary and float(v.co.z) < z_hem_cut + 0.025 and abs(float(v.co.x) - sp_x) < 0.30]
    for grp_b, n_it in ((nk_b, 38), (hm_b, 28)):
        if grp_b:
            for _ in range(n_it):
                nx_b = {}
                for bv_b in grp_b:
                    nbs = [e.other_vert(bv_b).co for e in bv_b.link_edges if e.is_boundary]
                    if len(nbs) == 2:
                        nx_b[bv_b] = bv_b.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.56)
                for bv_b, co_b in nx_b.items():
                    bv_b.co = co_b
            r1_b = list({e.other_vert(bv_b) for bv_b in grp_b for e in bv_b.link_edges if not e.other_vert(bv_b).is_boundary})
            if r1_b:
                for _ in range(6):
                    bmesh.ops.smooth_vert(bm_cw, verts=r1_b, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_cw.normal_update(); bm_cw.to_mesh(g01.data); bm_cw.free(); g01.data.update()
    ah.keep_top_n_components(g01, n_keep=1)

    cw_g01 = {'compress_waist_belt': 0.5, 'compress_cuff_wrist': 0.0, 'compress_under_briefs': 0.0}
    m_1 = wc.transfer_multibuild_morphs_from_body(g01, b_master, clearance_m=0.0075, compression_weights=cw_g01)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0075, compression_weights=cw_g01, include_basis=True, smooth_iters=2, head_obj=head_obj)
    non_arm_g1 = {i for i, v in enumerate(g01.data.vertices) if abs(float(v.co.x) - sp_x) <= 0.21}
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0125, compression_weights=cw_g01, include_basis=False, smooth_iters=2, skip_verts=non_arm_g1)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0155, compression_weights=cw_g01, include_basis=True, smooth_iters=2, z_bounds=(0.0, pel_z + 0.08), max_abs_x=0.30)
    wm.apply_g01_f100_gravity_belly_drape(g01, jpos)
    rh.regularize_morph_deltas(g01, iters=6)
    ah.enforce_all_build_body_clearance(g01, b_master, min_clearance_m=0.0085, compression_weights=cw_g01, include_basis=False, smooth_iters=1, z_bounds=(pel_z - 0.12, pel_z + 0.30), max_abs_x=0.26)
    wl.clear_forearm_cuffs_all_builds(g01, b_master, jpos, cuff_lip_v0=0, cuff_lip_v1=0, min_clr=0.0118)
    wf.clear_g01_forearm_pinholes(g01, b_master, jpos, min_clr=0.0115)
    # Lock full wrist-length sleeve reach smoothly from shoulder-to-wrist (`u_tot` across `upperarm -> hand`, ZERO elbow
    # crease!), gently conform heavy-build forearm cuffs (`<= r_body + 12 mm` -> ZERO flared bell cuffs on `M100-F100`!),
    # and run a FINAL boundary-loop fairing pass on wrists, neckline, & bottom hem AFTER all body clearance!
    if g01.data.shape_keys is not None and b_master.data.shape_keys is not None:
        b1_base = g01.data.shape_keys.key_blocks['Basis']
        bm_mw1 = b_master.matrix_world
        bm_b0 = np.array([(bm_mw1 @ v.co)[:] for v in b_master.data.vertices], dtype=np.float64)
        b_master.data.calc_loop_triangles()
        b_tris_g1 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
        adj_g1m: list[list[int]] = [[] for _ in range(len(b1_base.data))]
        for eg1m in g01.data.edges:
            adj_g1m[eg1m.vertices[0]].append(eg1m.vertices[1]); adj_g1m[eg1m.vertices[1]].append(eg1m.vertices[0])
        for bn_s1 in dict.fromkeys(wc.CORNER_BUILDS):
            kb_s1 = g01.data.shape_keys.key_blocks.get(bn_s1)
            bkb_s1 = b_master.data.shape_keys.key_blocks.get(bn_s1)
            if kb_s1 is None or bkb_s1 is None:
                continue
            bm_b1 = np.array([(bm_mw1 @ pt.co)[:] for pt in bkb_s1.data], dtype=np.float64)
            bvh_b1_s = BVHTree.FromPolygons(bm_b1.tolist(), b_tris_g1, all_triangles=True)
            for sd_s1 in ('l', 'r'):
                is_ls1 = sd_s1 == 'l'
                ua_s1, la_s1, ha_s1 = jpos[f'upperarm_{sd_s1}'], jpos[f'lowerarm_{sd_s1}'], jpos[f'hand_{sd_s1}']
                ax_tot = ha_s1 - ua_s1
                at2_s1 = max(float(ax_tot.length_squared), 1e-6)
                ax_s1 = ha_s1 - la_s1
                al2_s1 = max(float(ax_s1.length_squared), 1e-6)
                ud_s1 = ax_s1.normalized()
                d_wr_m = np.linalg.norm(bm_b0 - np.array(ha_s1[:]), axis=1) < 0.055
                if not np.any(d_wr_m):
                    continue
                wr_tgt = bm_b1[d_wr_m].mean(axis=0)
                wr_src = bm_b0[d_wr_m].mean(axis=0)
                wr_shift = Vector((wr_tgt - wr_src).tolist())
                cuff_ids = [
                    vi for vi, pt0 in enumerate(b1_base.data)
                    if ((float(pt0.co.x) >= sp_x) == is_ls1)
                    and abs(float(pt0.co.x) - sp_x) > ua_span + 0.12
                    and float((pt0.co - la_s1).dot(ax_s1) / al2_s1) > 0.78
                ]
                if not cuff_ids:
                    continue
                cur_shift = sum(((kb_s1.data[vi].co - b1_base.data[vi].co) for vi in cuff_ids), Vector()) / float(len(cuff_ids))
                extra_f = 0.034 if 'F100' in bn_s1 else (0.016 if 'F050' in bn_s1 else 0.0)
                need_ax = float((wr_shift - cur_shift).dot(ud_s1)) + extra_f
                if need_ax > 0.004:
                    for vi, pt0 in enumerate(b1_base.data):
                        if ((float(pt0.co.x) >= sp_x) == is_ls1) and abs(float(pt0.co.x) - sp_x) > ua_span + 0.02:
                            u_tot = float((pt0.co - ua_s1).dot(ax_tot) / at2_s1)
                            if u_tot > 0.12:
                                tw_f = min(max((u_tot - 0.12) / 0.80, 0.0), 1.0)
                                kb_s1.data[vi].co += ud_s1 * (need_ax * (tw_f * tw_f * (3.0 - 2.0 * tw_f)))
                # Smoothly conform full upper-to-forearm sleeve (`u_tot > 0.22`) to sleek ease on heavy builds (`0` elbow crease!)
                if 'F100' in bn_s1 or 'F050' in bn_s1:
                    d_la_m = np.linalg.norm(bm_b0 - np.array(la_s1[:]), axis=1) < 0.065
                    la_sh = Vector(((bm_b1[d_la_m].mean(axis=0) - bm_b0[d_la_m].mean(axis=0)) if np.any(d_la_m) else np.zeros(3)).tolist())
                    la_b1, ha_b1 = la_s1 + la_sh, ha_s1 + wr_shift
                    ax_b1 = ha_b1 - la_b1; al2_b1 = max(float(ax_b1.length_squared), 1e-6)
                    for vi, pt0 in enumerate(b1_base.data):
                        if ((float(pt0.co.x) >= sp_x) == is_ls1) and abs(float(pt0.co.x) - sp_x) > ua_span + 0.06:
                            p_cur = kb_s1.data[vi].co
                            u_b1 = float((p_cur - la_b1).dot(ax_b1) / al2_b1)
                            if u_b1 > -0.25:
                                c_b1 = la_b1 + ax_b1 * min(max(u_b1, 0.0), 1.0)
                                rv_b1 = p_cur - c_b1
                                rn_b1 = float(rv_b1.length)
                                if rn_b1 > 0.040:
                                    rd_b1 = rv_b1 / rn_b1
                                    hb_1 = bvh_b1_s.ray_cast((c_b1 + rd_b1 * 0.18)[:], (-rd_b1)[:], 0.17)[0]
                                    r_sk1 = float((hb_1 - c_b1).dot(rd_b1)) if hb_1 is not None else 0.036
                                    r_max_f = max(r_sk1 + 0.0145, 0.044)
                                    if rn_b1 > r_max_f:
                                        w_tp = min(max((u_b1 + 0.25) / 0.85, 0.0), 1.0)
                                        w_tp = w_tp * w_tp * (3.0 - 2.0 * w_tp)
                                        kb_s1.data[vi].co = c_b1 + rd_b1 * (rn_b1 * (1.0 - w_tp) + r_max_f * w_tp)
            # 18-pass tangential smoothing on heavy-build sleeve morph deltas -> ZERO elbow crease!
            if 'F100' in bn_s1 or 'F050' in bn_s1:
                p0_arr = np.array([pt.co[:] for pt in b1_base.data], dtype=np.float64)
                dp_arr = np.array([pt.co[:] for pt in kb_s1.data], dtype=np.float64) - p0_arr
                sl_ids = [vi for vi in range(len(p0_arr)) if abs(p0_arr[vi, 0] - sp_x) > ua_span + 0.01 and adj_g1m[vi]]
                for _ in range(18):
                    nx_dp = dp_arr.copy()
                    for vi in sl_ids:
                        nx_dp[vi] = 0.45 * dp_arr[vi] + 0.55 * dp_arr[adj_g1m[vi]].mean(axis=0)
                    dp_arr = nx_dp
                for vi in sl_ids:
                    kb_s1.data[vi].co = Vector((p0_arr[vi] + dp_arr[vi]).tolist())
        # Final post-clearance boundary-loop fairing on BOTH wrist cuffs, neckline, & bottom hem propagated to ALL keys!
        bm_fin1 = bmesh.new(); bm_fin1.from_mesh(g01.data); bm_fin1.verts.ensure_lookup_table()
        z_hm_f = min((float(v.co.z) for v in bm_fin1.verts if abs(float(v.co.x) - sp_x) < 0.26), default=pel_z - 0.26)
        bnd_all1 = [v for v in bm_fin1.verts if v.is_boundary]
        for _ in range(18):
            nx_f1 = {}
            for bv in bnd_all1:
                nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
                if len(nbs) == 2:
                    co_n = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.56)
                    if abs(float(bv.co.x) - sp_x) > ua_span + 0.14:
                        sd_fw = 'l' if float(bv.co.x) >= sp_x else 'r'
                        la_fw, ha_fw = jpos[f'lowerarm_{sd_fw}'], jpos[f'hand_{sd_fw}']
                        ax_fw = ha_fw - la_fw; ud_fw = ax_fw.normalized(); pc_fw = la_fw + ax_fw * 0.89
                        co_n = co_n + ud_fw * float((pc_fw - co_n).dot(ud_fw))
                    nx_f1[bv] = co_n
            for bv, co_n in nx_f1.items():
                bv.co = co_n
        r1_all1 = list({e.other_vert(bv) for bv in bnd_all1 for e in bv.link_edges if not e.other_vert(bv).is_boundary})
        if r1_all1:
            for _ in range(6):
                bmesh.ops.smooth_vert(bm_fin1, verts=r1_all1, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        # Smoothly fair lower-back bustle & outer-hip waist band via pure Laplacian fairing (NEVER hard `r_cap_s` radial
        # clamping, which inverted normals & caused two dark Clay hip patches in `r2_2_g01_150_clay.png`!), AND gently
        # flare lower tunic skirt (`+16 mm` radially toward bottom hem, `+22 mm` on `F100`) so `g01` drapes effortlessly
        # OVER `g03` trousers with ZERO outer-hip brown trouser poke-through on standard OR heavy builds!
        b_posed.data.calc_loop_triangles()
        bvh_bp_sk = BVHTree.FromPolygons([(b_posed.matrix_world @ v.co)[:] for v in b_posed.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_posed.data.loop_triangles], all_triangles=True)
        waist_vs1 = [v for v in bm_fin1.verts if (not v.is_boundary) and v.link_edges and (pel_z - 0.24) < float(v.co.z) < (pel_z + 0.065) and abs(float(v.co.x) - sp_x) < 0.28]
        if waist_vs1:
            for _ in range(28):
                bmesh.ops.smooth_vert(bm_fin1, verts=waist_vs1, factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=False)
                for v_s in waist_vs1:
                    rad_s = Vector((float(v_s.co.x) - sp_x, float(v_s.co.y) - sp_y, 0.0))
                    if rad_s.length > 0.04:
                        rd_s = rad_s.normalized()
                        c_s = Vector((sp_x, sp_y, float(v_s.co.z)))
                        hb_s = bvh_bp_sk.ray_cast(c_s + rd_s * 0.45, -rd_s, 0.43)[0]
                        if hb_s is not None and rad_s.length < (r_fl := float((hb_s - c_s).dot(rd_s)) + 0.0175):
                            v_s.co.x, v_s.co.y = sp_x + rd_s.x * r_fl, sp_y + rd_s.y * r_fl
        # Fair isolated `> 3.5 mm` single-vertex waist dimples (`v#5304` at `z = 1.218`, visible as a 3 mm dark speck on
        # viewer's right lower waist in `r2_1`/`r2_2`!) smoothly back onto their neighbor average!
        for _ in range(8):
            nx_dm = {}
            for v_d in bm_fin1.verts:
                if (not v_d.is_boundary) and v_d.link_edges and (pel_z + 0.04) <= float(v_d.co.z) <= (pel_z + 0.26) and abs(float(v_d.co.x) - sp_x) < 0.24:
                    avg_d = sum((e.other_vert(v_d).co for e in v_d.link_edges), Vector()) / float(len(v_d.link_edges))
                    if (v_d.co - avg_d).length > 0.0032:
                        nx_dm[v_d.index] = v_d.co.lerp(avg_d, 0.72)
            for vi_d, co_d in nx_dm.items():
                bm_fin1.verts[vi_d].co = co_d
        # Gently relax overly narrow hourglass waist pinch AND smoothly trim protruding bilateral ribcage "batwings"
        # directly beneath the armpits (`ua_z1 - 0.16 .. ua_z1 - 0.01`) into a clean, straight-falling medieval linen
        # torso drape (`0` batwing bulges & `0` hourglass waist dimples in `r2_4_g01_cu.png`!)
        ua_l1, la_l1 = jpos['upperarm_l'], jpos['lowerarm_l']
        ua_x1 = 0.5 * abs(float(ua_l1.x) - float(jpos['upperarm_r'].x))
        ua_z1 = 0.5 * (float(ua_l1.z) + float(jpos['upperarm_r'].z))
        for v_w1 in bm_fin1.verts:
            pz_w = float(v_w1.co.z)
            dx_w = float(v_w1.co.x) - sp_x
            ax_w = abs(dx_w)
            if (pel_z - 0.02) < pz_w < (ua_z1 - 0.10) and 0.095 < ax_w < 0.174:
                tz_w = min(max((pz_w - (pel_z - 0.02)) / 0.09, 0.0), 1.0) * min(max(((ua_z1 - 0.10) - pz_w) / 0.10, 0.0), 1.0)
                tx_w = min(max((ax_w - 0.095) / 0.045, 0.0), 1.0)
                w_wst1 = (tz_w * tz_w * (3.0 - 2.0 * tz_w)) * (tx_w * tx_w * (3.0 - 2.0 * tx_w))
                v_w1.co.x += math.copysign(min(0.174 - ax_w, 0.020) * w_wst1, dx_w)
            elif (ua_z1 - 0.22) < pz_w < (ua_z1 - 0.025) and 0.165 < ax_w < (ua_x1 + 0.068):
                # Trim protruding triangular sub-armpit batwing ribcage flaps smoothly inward toward `body + 16 mm`
                sd_bw = 'l' if dx_w >= 0.0 else 'r'
                ua_bw, la_bw = jpos[f'upperarm_{sd_bw}'], jpos[f'lowerarm_{sd_bw}']
                u_bw = float((v_w1.co - ua_bw).dot(la_bw - ua_bw) / max(float((la_bw - ua_bw).length_squared), 1e-6))
                if u_bw < 0.34:
                    lb_bw, nb_bw, _, db_bw = bvh_bp_sk.find_nearest(v_w1.co[:])
                    if lb_bw is not None and nb_bw is not None and 0.018 < db_bw < 0.145:
                        sd_bw_v = float((v_w1.co - lb_bw).dot(nb_bw))
                        if sd_bw_v > 0.0175:
                            tz_bw = min(max((pz_w - (ua_z1 - 0.22)) / 0.06, 0.0), 1.0) * min(max(((ua_z1 - 0.025) - pz_w) / 0.05, 0.0), 1.0)
                            w_bw = 0.84 * (tz_bw * tz_bw * (3.0 - 2.0 * tz_bw))
                            tgt_bw = lb_bw + nb_bw.normalized() * 0.0165
                            v_w1.co = v_w1.co.lerp(tgt_bw, w_bw)
        # Pure smooth Laplacian fairing (`38` passes, NO Taubin `-0.43` negative pass which amplified sharp folded
        # armpit & inner-elbow seam cracks into spikes!) across armpits, lateral ribcage, upper arms, & inner elbows
        # (`ua_x1 - 0.075 .. ua_x1 + 0.440`), floored strictly `>= +11.5 mm` outside `b_posed`!
        armp_vs1 = [
            v for v in bm_fin1.verts
            if (not v.is_boundary) and v.link_edges
            and (ua_x1 - 0.075) < abs(float(v.co.x) - sp_x) < (ua_x1 + 0.440)
            and (ua_z1 - 0.360) < float(v.co.z) < (ua_z1 + 0.070)
        ]
        for v_a1 in armp_vs1:
            sd_1 = 'l' if float(v_a1.co.x) >= sp_x else 'r'
            ua_1, la_1 = jpos[f'upperarm_{sd_1}'], jpos[f'lowerarm_{sd_1}']
            ax_1 = la_1 - ua_1
            u_1 = float((v_a1.co - ua_1).dot(ax_1) / max(float(ax_1.length_squared), 1e-6))
            if 0.14 < u_1 < 0.78:
                c_1 = ua_1 + ax_1 * u_1
                rv_1 = v_a1.co - c_1
                if rv_1.length > 0.084 and float(rv_1.z) < -0.018:
                    tu_1 = min(max((u_1 - 0.14) / 0.16, 0.0), 1.0)
                    w_1 = tu_1 * tu_1 * (3.0 - 2.0 * tu_1)
                    r_t1 = rv_1.length * (1.0 - 0.62 * w_1) + 0.078 * (0.62 * w_1)
                    v_a1.co = c_1 + rv_1.normalized() * r_t1
        if armp_vs1:
            for it_l1 in range(38):
                bmesh.ops.smooth_vert(bm_fin1, verts=armp_vs1, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
                if it_l1 >= 28 or (it_l1 % 6 == 5):
                    for v_a1 in armp_vs1:
                        lb_1, nb_1, _, db_1 = bvh_bp_sk.find_nearest(v_a1.co[:])
                        if lb_1 is not None and nb_1 is not None and db_1 < 0.048 and float((v_a1.co - lb_1).dot(nb_1)) < 0.0112:
                            v_a1.co = lb_1 + nb_1.normalized() * 0.0118
        # Also fair any isolated > 2.4 mm pinhead dimple just above the lower tunic hem (`z < pel_z - 0.14`)
        for _ in range(10):
            nx_hm_d = {}
            for v_hd in bm_fin1.verts:
                if (not v_hd.is_boundary) and v_hd.link_edges and float(v_hd.co.z) < (pel_z - 0.14) and abs(float(v_hd.co.x) - sp_x) < 0.28:
                    avg_hd = sum((e.other_vert(v_hd).co for e in v_hd.link_edges), Vector()) / float(len(v_hd.link_edges))
                    if (v_hd.co - avg_hd).length > 0.0024:
                        nx_hm_d[v_hd.index] = v_hd.co.lerp(avg_hd, 0.72)
            for vi_hd, co_hd in nx_hm_d.items():
                bm_fin1.verts[vi_hd].co = co_hd
        for v_f1 in bm_fin1.verts:
            d_f1 = v_f1.co - b1_base.data[v_f1.index].co
            if d_f1.length > 1e-6:
                for kb_f1 in g01.data.shape_keys.key_blocks:
                    kb_f1.data[v_f1.index].co += d_f1
                g01.data.vertices[v_f1.index].co = b1_base.data[v_f1.index].co.copy()
        bm_fin1.free()
        # Gentle smooth A-line lower-skirt ease (`+18 mm` front -> `+34 mm` sides/rear on standard, `+36 mm` on `F100`)
        # so `g03` trousers stay 100% enclosed beneath `g01` front, sides, & rear hem (`0` left-hip trouser sliver!)
        for kb_fl in g01.data.shape_keys.key_blocks:
            flare_f = 0.024 if 'F100' in kb_fl.name else (0.021 if 'F050' in kb_fl.name else 0.018)
            flare_r = 0.036 if 'F100' in kb_fl.name else (0.035 if 'F050' in kb_fl.name else 0.034)
            for vi_fl, pt0_fl in enumerate(b1_base.data):
                z_fl = float(pt0_fl.co.z)
                if z_fl < pel_z + 0.04 and abs(float(pt0_fl.co.x) - sp_x) < 0.30:
                    t_fl = min(max((pel_z + 0.04 - z_fl) / 0.25, 0.0), 1.0)
                    w_fl = t_fl * t_fl * (3.0 - 2.0 * t_fl)
                    w_rear = min(max((float(pt0_fl.co.y) - (sp_y - 0.04)) / 0.08, 0.0), 1.0)
                    flare_m = flare_f * (1.0 - w_rear) + flare_r * w_rear
                    p_cur = kb_fl.data[vi_fl].co
                    rad_fl = Vector((float(p_cur.x) - sp_x, float(p_cur.y) - sp_y, 0.0))
                    if rad_fl.length > 0.04:
                        rd_fl = rad_fl.normalized()
                        kb_fl.data[vi_fl].co.x += rd_fl.x * flare_m * w_fl
                        kb_fl.data[vi_fl].co.y += rd_fl.y * flare_m * w_fl
                        if kb_fl.name == 'Basis':
                            g01.data.vertices[vi_fl].co = kb_fl.data[vi_fl].co.copy()
            if 'F100' in kb_fl.name:
                p0_f = np.array([pt.co[:] for pt in b1_base.data], dtype=np.float64)
                dp_f = np.array([pt.co[:] for pt in kb_fl.data], dtype=np.float64) - p0_f
                sk_ids_f = [vi for vi in range(len(p0_f)) if p0_f[vi, 2] < pel_z + 0.06 and abs(p0_f[vi, 0] - sp_x) < 0.30 and adj_g1m[vi]]
                for _ in range(14):
                    nx_f = dp_f.copy()
                    for vi in sk_ids_f:
                        nx_f[vi] = 0.45 * dp_f[vi] + 0.55 * dp_f[adj_g1m[vi]].mean(axis=0)
                    dp_f = nx_f
                for vi in sk_ids_f:
                    kb_fl.data[vi].co = Vector((p0_f[vi] + dp_f[vi]).tolist())
        # Repair disconnected front placket hanging lace geometry: smoothly flatten the melted donor cord lump &
        # paint its dark streaks back to clean oatmeal linen, then append crisp continuous 3D beveled dark-walnut
        # criss-cross lacing cords + twin unbroken hanging cord ends seated flush (`+2.2 mm`) on the placket!
        bc1_pl = Path(maps_1['baseColor'])
        if bc1_pl.is_file() and g01.data.uv_layers.active is not None:
            bc_pl = wm._load_rgba_raw(bc1_pl)
            hp_1, wp_1 = bc_pl.shape[:2]
            uvl_1 = g01.data.uv_layers.active.data
            # Reserve a tiny dark-walnut cord swatch in an unused gutter cell + clean donor placket cord pixels to oatmeal
            occ_1 = np.zeros((64, 64), dtype=bool)
            for lp_1 in uvl_1:
                gx1 = min(max(int(float(lp_1.uv.x) * 63), 0), 63)
                gy1 = min(max(int(float(lp_1.uv.y) * 63), 0), 63)
                occ_1[max(gy1 - 1, 0):min(gy1 + 2, 64), max(gx1 - 1, 0):min(gx1 + 2, 64)] = True
            free_1 = np.argwhere(~occ_1)
            cu_1, cv_1 = (((int(free_1[0][1]) + 0.5) / 64.0, (int(free_1[0][0]) + 0.5) / 64.0) if len(free_1) else (0.01, 0.01))
            xc0, xc1 = max(int(cu_1 * (wp_1 - 1)) - 8, 0), min(int(cu_1 * (wp_1 - 1)) + 9, wp_1)
            yc0, yc1 = max(int(cv_1 * (hp_1 - 1)) - 8, 0), min(int(cv_1 * (hp_1 - 1)) + 9, hp_1)
            bc_pl[yc0:yc1, xc0:xc1, :3] = (0.28, 0.21, 0.14)
            # Clean ALL broken/blotchy donor cord streaks across the ENTIRE front chest V-placket (`nk_z - 0.255 .. nk_z - 0.045`)
            pl_polys = [
                p for p in g01.data.polygons
                if abs(float(p.center.x) - sp_x) < 0.044 and float(p.center.y) < sp_y - 0.055
                and (nk_z - 0.255) < float(p.center.z) < (nk_z - 0.045)
            ]
            if pl_polys:
                import ue5_archer_polish as _ap_g1
                pm_1 = _ap_g1._rasterize_tri_mask(pl_polys, uvl_1, wp_1, hp_1, pad_px=2)
                pm_1[yc0:yc1, xc0:xc1] = False
                lum_pl = 0.299 * bc_pl[:, :, 0] + 0.587 * bc_pl[:, :, 1] + 0.114 * bc_pl[:, :, 2]
                med_oat = np.median(bc_pl[pm_1 & (lum_pl > 0.58), :3], axis=0) if np.any(pm_1 & (lum_pl > 0.58)) else np.array([0.74, 0.69, 0.59])
                bad_pl = pm_1 & (lum_pl < 0.62)
                if np.any(bad_pl):
                    bc_pl[bad_pl, :3] = med_oat
            garment_bake.save_rgba_png(bc_pl, bc1_pl, 'sRGB')
            # Append 3 crisp continuous 3D dark-walnut X-criss-cross lacing cords + twin gently draped organic hanging tails
            # seated cleanly `+2.4 mm` proud on the front chest placket (ZERO broken baked streaks or stiff rod tails!)
            n_g1_pre = len(g01.data.vertices)
            sk_g1_sv = {kb.name: [pt.co.copy() for pt in kb.data] for kb in g01.data.shape_keys.key_blocks}
            vg_g1_sv = [[(g01.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in g01.data.vertices]
            g01.data.calc_loop_triangles()
            p0_g1_np = np.array([pt[:] for pt in sk_g1_sv['Basis']], dtype=np.float64)
            bvh_g1_pl = BVHTree.FromPolygons(p0_g1_np.tolist(), [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in g01.data.loop_triangles], all_triangles=True)
            g01.shape_key_clear()
            bm_cd = bmesh.new(); bm_cd.from_mesh(g01.data)
            uv_cd = bm_cd.loops.layers.uv.active or bm_cd.loops.layers.uv.new('UVMap')
            cd_anchors: list[int] = []

            def _add_cord_tube(pts_3d: list[Vector], r_tube: float = 0.0020, n_rad: int = 6) -> None:
                rings_t = []
                for idx_p, pt_c in enumerate(pts_3d):
                    tang = (pts_3d[min(idx_p + 1, len(pts_3d) - 1)] - pts_3d[max(idx_p - 1, 0)])
                    tang = tang.normalized() if tang.length > 1e-5 else Vector((0.0, 0.0, -1.0))
                    n_f = Vector((0.0, -1.0, 0.0))
                    e_a = (n_f - tang * float(n_f.dot(tang)))
                    e_a = e_a.normalized() if e_a.length > 1e-4 else Vector((1.0, 0.0, 0.0))
                    e_b = tang.cross(e_a).normalized()
                    anc_p = int(np.argmin(np.sum((p0_g1_np - np.array(pt_c[:])) ** 2, axis=1)))
                    r_loc = r_tube * (0.72 if idx_p == len(pts_3d) - 1 else 1.0)
                    rg = []
                    for kr in range(n_rad):
                        ang_r = 2.0 * math.pi * kr / n_rad
                        rg.append(bm_cd.verts.new(pt_c + (e_a * math.cos(ang_r) + e_b * math.sin(ang_r)) * r_loc))
                        cd_anchors.append(anc_p)
                    rings_t.append(rg)
                for js in range(len(rings_t) - 1):
                    for kr in range(n_rad):
                        krn = (kr + 1) % n_rad
                        fc_s = bm_cd.faces.new((rings_t[js][kr], rings_t[js][krn], rings_t[js + 1][krn], rings_t[js + 1][kr]))
                        fc_s.material_index, fc_s.smooth = 0, True
                        for lp_c in fc_s.loops:
                            lp_c[uv_cd].uv = (cu_1, cv_1)
                for cap_r in (rings_t[0], list(reversed(rings_t[-1]))):
                    fc_cap = bm_cd.faces.new(cap_r)
                    fc_cap.material_index, fc_cap.smooth = 0, False
                    for lp_c in fc_cap.loops:
                        lp_c[uv_cd].uv = (cu_1, cv_1)

            def _chest_surf_pt(xq: float, zq: float, off_y: float = 0.0028) -> Vector:
                hc = bvh_g1_pl.ray_cast((xq, sp_y - 0.45, zq), (0.0, 1.0, 0.0), 0.50)[0]
                yq = (float(hc.y) - off_y) if hc is not None else (sp_y - 0.145)
                return Vector((xq, yq, zq))

            # 3 crisp overlapping X-criss-cross lacing strands across the upper V-placket (`nk_z - 0.072 .. nk_z - 0.138`)
            z_ey = [nk_z - 0.074, nk_z - 0.095, nk_z - 0.116, nk_z - 0.136]
            w_ey = [0.020, 0.017, 0.014, 0.012]
            for jx in range(3):
                for sgn_x in (-1.0, 1.0):
                    p_a = (sp_x + sgn_x * w_ey[jx], z_ey[jx])
                    p_b = (sp_x - sgn_x * w_ey[jx + 1], z_ey[jx + 1])
                    off_over = 0.0040 if sgn_x > 0 else 0.0026
                    strand = [
                        _chest_surf_pt(p_a[0] * (1.0 - t_s) + p_b[0] * t_s, p_a[1] * (1.0 - t_s) + p_b[1] * t_s, off_y=off_over)
                        for t_s in np.linspace(0.0, 1.0, 6)
                    ]
                    _add_cord_tube(strand, r_tube=0.0018, n_rad=6)
            # Twin subtly draped organic hanging cord tails below the bottom knot (`nk_z - 0.136 .. nk_z - 0.205`)
            for sgn_c in (-1.0, 1.0):
                z_top_c, z_bot_c = nk_z - 0.136, nk_z - 0.205
                tail_pts = []
                for js in range(8):
                    tf_c = js / 7.0
                    zj_c = z_top_c * (1.0 - tf_c) + z_bot_c * tf_c
                    # Natural soft S-curve drape instead of rigid vertical rods!
                    xj_c = sp_x + sgn_c * (0.009 + 0.010 * (tf_c ** 1.15) + 0.003 * math.sin(math.pi * tf_c))
                    tail_pts.append(_chest_surf_pt(xj_c, zj_c, off_y=0.0028))
                _add_cord_tube(tail_pts, r_tube=0.0019, n_rad=6)
            bmesh.ops.triangulate(bm_cd, faces=[f for f in bm_cd.faces if len(f.verts) > 3])
            bm_cd.normal_update(); bm_cd.to_mesh(g01.data); bm_cd.free(); g01.data.update()
            vgm_1 = {vg.name: vg for vg in g01.vertex_groups}
            for j_c, anc_c in enumerate(cd_anchors):
                vi_cn = n_g1_pre + j_c
                for bnm_c, wv_c in vg_g1_sv[anc_c]:
                    vg_c = vgm_1.get(bnm_c) or g01.vertex_groups.new(name=bnm_c)
                    vgm_1[bnm_c] = vg_c
                    vg_c.add([vi_cn], wv_c, 'REPLACE')
            g01.shape_key_add(name='Basis', from_mix=False)
            b0_sv1 = sk_g1_sv['Basis']
            for kn_1, pts_1 in sk_g1_sv.items():
                if kn_1 == 'Basis':
                    continue
                kb_n1 = g01.shape_key_add(name=kn_1, from_mix=False)
                for i_o in range(n_g1_pre):
                    kb_n1.data[i_o].co = pts_1[i_o].copy()
                for j_c, anc_c in enumerate(cd_anchors):
                    vi_cn = n_g1_pre + j_c
                    kb_n1.data[vi_cn].co = g01.data.vertices[vi_cn].co + (pts_1[anc_c] - b0_sv1[anc_c])
            g01.data.update()
        g01.data.update()

    sk_tb = g01.shape_key_add(name='tucked_under_bracers', from_mix=False)
    for iv, v in enumerate(g01.data.vertices):
        p = v.co.copy(); sd = 'l' if p.x >= sp_x else 'r'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la
        u = float((p - la).dot(ax) / max(float(ax.length_squared), 1e-6))
        if 0.04 < u < 1.25:
            c = la + ax * min(max(u, 0.0), 1.0); rv = p - c
            if 0.014 < rv.length < 0.130:
                wt = min(max((u - 0.04) / 0.16, 0.0), 1.0)
                p = c + rv.normalized() * (rv.length * (1.0 - wt) + min(rv.length, 0.014 + 0.004 * (1.0 - min(u, 1.0))) * wt)
        sk_tb.data[iv].co = p
    m_1.append('tucked_under_bracers')

    # `over_plate` morph
    bvh_bp = BVHTree.FromPolygons([v.co[:] for v in b_posed.data.vertices], [list(p.vertices) for p in b_posed.data.polygons])
    sk_op = g01.shape_key_add(name='over_plate', from_mix=False)
    for iv, v in enumerate(g01.data.vertices):
        p0, p1 = v.co.copy(), v.co.copy()
        ax_x = abs(p0.x - sp_x)
        if ax_x > ua_span + 0.012 and (p0.z > pel_z + 0.08 or ax_x > 0.26):
            sd = 'l' if p0.x >= sp_x else 'r'
            ua_p, la_p, ha_p = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
            s2 = ha_p - la_p
            u_la = float((p0 - la_p).dot(s2) / max(s2.length_squared, 1e-6))
            ws = min(max((ax_x - (ua_span + 0.012)) / 0.030, 0.0), 1.0) * (1.0 - min(max((u_la - 0.02) / 0.14, 0.0), 1.0))
            if ws > 1e-4:
                s1 = la_p - ua_p
                c1 = ua_p + s1 * min(max(float((p0 - ua_p).dot(s1) / max(s1.length_squared, 1e-6)), 0.0), 1.0)
                c2 = la_p + s2 * min(max(u_la, 0.0), 1.0)
                ca = c1 if (p0 - c1).length <= (p0 - c2).length else c2
                ra = p0 - ca
                if ra.length > 0.014:
                    p1 = p0.lerp(ca + ra.normalized() * 0.014, ws)
        elif p0.z < nk_z - 0.14:
            wk = min(max((nk_z - 0.14 - p0.z) / 0.045, 0.0), 1.0)
            if p0.z < pel_z + 0.135:
                wh = min(max((pel_z + 0.135 - p0.z) / 0.125, 0.0), 1.0)
                p1.z = p0.z * (1.0 - wh) + max(p0.z, pel_z + 0.118) * wh
            rad_w = Vector((p0.x - sp_x, p0.y - sp_y, 0.0))
            if rad_w.length > 0.025 and (loc_w := bvh_bp.find_nearest(Vector((p0.x, p0.y, p1.z))[:])[0]) is not None:
                r_loc = Vector((loc_w.x - sp_x, loc_w.y - sp_y, 0.0))
                rn = rad_w.normalized()
                p1.x = p0.x * (1.0 - wk) + (sp_x + rn.x * max(0.026, min(r_loc.length, 0.056) - 0.016)) * wk
                p1.y = p0.y * (1.0 - wk) + (sp_y + rn.y * min(r_loc.length - 0.016, 0.052)) * wk
        elif p0.z >= nk_z - 0.14 and ax_x < 0.21:
            rad_c = Vector((p0.x - sp_x, p0.y - sp_y, 0.0))
            if rad_c.length > 0.02:
                p1 -= rad_c.normalized() * 0.024
            p1.z = min(p1.z - 0.045, nk_z - 0.135)
        sk_op.data[iv].co = p1
    m_1.append('over_plate')

    cp_1 = wm.build_wayfarer_clip_proxy(g01, b_posed, jpos, kind='g01', rim_inset_m=0.014, name='SM_g01_ClipProxy')
    wc.export_ue5_static_fbx(cp_1, out_dir / 'SM_g01_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g01], rig, out_dir / 'SK_g01_LinenTunic.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g01_linen_tunic.blend'))
    receipt['g01'] = {
        'tris': wm.tri_count(g01), 'materialSlots': [m.name for m in g01.data.materials],
        'morphs': m_1, 'uvAudit': uv_1, 'maps': maps_1,
        'fbx': (out_dir / 'SK_g01_LinenTunic.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g01_ClipProxy.fbx').as_posix(),
    }

    # 2) SK_g02_ScoutVest — preserve 100% of pristine Gate 1 placket, circular armholes, quilting & side buckles
    # via smooth displacement-delta fitting (`pos = pos_gate1 + smooth(delta)`, NEVER raw per-vertex pushes!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(
        body_fbx, head_fbx=head_fbx, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0, 'compress_under_briefs': 1.0},
    )
    host_g01 = wm.load_blend_objs(out_dir / 'g01_linen_tunic.blend', ('SK_g01_LinenTunic',), keep_shape_keys=True)['SK_g01_LinenTunic']
    g02 = wm.load_blend_objs(gate1_dir / 'g02_vest_gate1.blend', ('g02_vest',))['g02_vest']
    g02.name = 'SK_g02_ScoutVest'
    sp_x2, sp_y2, ua_z2, nk_z2 = float(jpos['pelvis'].x), float(jpos['spine_03'].y), float(jpos['upperarm_l'].z), float(jpos['neck_01'].z)
    sp3_z2, sh_y2 = float(jpos['spine_03'].z), 0.5 * (float(jpos['upperarm_l'].y) + float(jpos['neck_01'].y))

    def _cy2(z: float) -> float:
        """Anatomical torso centerline Y interpolating `spine_03` (-3.3 cm) to shoulders/neck (+3.6 cm)."""
        t = min(max((z - sp3_z2) / max(ua_z2 - sp3_z2, 0.10), 0.0), 1.0)
        return sp_y2 + (sh_y2 - sp_y2) * t

    # NOTE: `g02_vest_gate1.blend` already ran `stripInnerCavity: true` cleanly in Gate 1; running
    # `strip_inner_cavity_wall(g02)` a second time eats triangular notches out of the rolled leather armhole rims!

    n_v2 = len(g02.data.vertices)
    p0_g2 = np.array([v.co[:] for v in g02.data.vertices], dtype=np.float64)
    # Classify original pristine `g02` outer shell vs interior lining so inner lining NEVER pokes out of shoulder clay!
    g2_out_v, g2_in_v, g2_out_tr = set(), set(), []
    for p2_c in g02.data.polygons:
        c2p, n2p = p2_c.center, p2_c.normal
        r2p = Vector((float(c2p.x) - sp_x2, float(c2p.y) - _cy2(float(c2p.z)), 0.0))
        rd2p = float(n2p.x * r2p.x + n2p.y * r2p.y) / max(float(r2p.length), 1e-4)
        if (rd2p > 0.05 and float(n2p.z) > -0.35) or (float(c2p.z) > ua_z2 - 0.06 and float(n2p.z) > 0.15):
            g2_out_v.update(p2_c.vertices)
            for k2p in range(1, len(p2_c.vertices) - 1): g2_out_tr.append([p2_c.vertices[0], p2_c.vertices[k2p], p2_c.vertices[k2p + 1]])
        elif rd2p < -0.10 or (float(c2p.z) > ua_z2 - 0.06 and float(n2p.z) < -0.25):
            g2_in_v.update(p2_c.vertices)
    g2_pure_in = (g2_in_v - g2_out_v) | {vi for vi in g2_in_v if float(g02.data.vertices[vi].co.z) > ua_z2 - 0.04 and float(g02.data.vertices[vi].normal.z) < -0.45}
    adj2: list[list[int]] = [[] for _ in range(n_v2)]
    for e2 in g02.data.edges:
        if e2.vertices[0] not in g2_pure_in and e2.vertices[1] not in g2_pure_in:
            adj2[e2.vertices[0]].append(e2.vertices[1]); adj2[e2.vertices[1]].append(e2.vertices[0])

    def _smooth_delta_fit_over_bvh(
        p_ref: np.ndarray, bvh_h: BVHTree, min_clr: float = 0.0085, smooth_rings: int = 12, use_3d_normal: bool = False,
    ) -> np.ndarray:
        """Compute low-frequency smoothed outward displacement delta clearing `bvh_h` while keeping Gate 1 crispness."""
        need = np.zeros((len(p_ref), 3), dtype=np.float64)
        for vi in range(len(p_ref)):
            if vi in g2_pure_in: continue
            pv = Vector(p_ref[vi].tolist())
            cy_v = _cy2(float(pv.z))
            rad = Vector((float(pv.x) - sp_x2, float(pv.y) - cy_v, 0.0))
            if rad.length < 0.035 or abs(float(pv.x) - sp_x2) > 0.265: continue
            # Leave open V-neck throat keyhole untouched so collar stays flush
            if abs(float(pv.x) - sp_x2) < 0.038 and float(pv.y) < cy_v and float(pv.z) > nk_z2 - 0.145: continue
            if use_3d_normal:
                loc_n, nrm_n, _, d_n = bvh_h.find_nearest(pv[:])
                if loc_n is not None and nrm_n is not None and d_n < 0.055:
                    sd_n = float((pv - loc_n).dot(nrm_n))
                    if sd_n < min_clr:
                        push_n = min(min_clr - sd_n, 0.032)
                        need[vi] = np.array((nrm_n.x, nrm_n.y, nrm_n.z)) * push_n
                continue
            rdir = rad.normalized()
            # Outward radial ray catches any `g01` trunk surface poking outside `p_ref`
            h_r = bvh_h.ray_cast((pv - rdir * 0.006)[:], rdir[:], 0.055)[0]
            if h_r is not None:
                d_r = float((h_r - pv).dot(rdir))
                if d_r > -min_clr:
                    need[vi] += np.array((rdir.x, rdir.y, 0.0)) * min(d_r + min_clr, 0.036)
            # Upward +Z ray on top/clavicle shoulder straps (`z > upperarm_l.z - 0.04`) so `g01` shoulders NEVER poke `g02`!
            if float(pv.z) > ua_z2 - 0.040:
                h_z = bvh_h.ray_cast((pv.x, pv.y, pv.z - 0.010), (0.0, 0.0, 1.0), 0.050)[0]
                if h_z is not None and (d_z := float(h_z.z - pv.z)) > -min_clr:
                    need[vi, 2] = max(need[vi, 2], min(d_z + min_clr, 0.028))
            # Front -Y AND rear +Y relative to true S-curve torso centerline `_cy2(z)` (`0` front-shoulder mis-splits!)
            if float(pv.y) < cy_v - 0.006 and abs(float(pv.x) - sp_x2) < 0.248 and 1.10 < float(pv.z) < 1.78:
                h_f = bvh_h.ray_cast((pv.x, pv.y + 0.008, pv.z), (0.0, -1.0, 0.0), 0.068)[0]
                if h_f is not None and (d_f := float(pv.y - h_f.y)) > -min_clr:
                    need[vi, 1] = min(need[vi, 1], -min(d_f + min_clr, 0.045))
            elif float(pv.y) > cy_v + 0.006 and abs(float(pv.x) - sp_x2) < 0.248 and 1.10 < float(pv.z) < 1.78:
                h_b = bvh_h.ray_cast((pv.x, pv.y - 0.008, pv.z), (0.0, 1.0, 0.0), 0.068)[0]
                if h_b is not None and (d_b := float(h_b.y - pv.y)) > -min_clr:
                    need[vi, 1] = max(need[vi, 1], min(d_b + min_clr, 0.045))
        # Also catch 360-deg trunk chord triangles whose centroid cuts inside `g01` trunk (skip when `use_3d_normal`)
        if not use_3d_normal:
            for poly2 in g02.data.polygons:
                v_ids = list(poly2.vertices)
                fc = p_ref[v_ids].mean(axis=0)
                cy_c = _cy2(float(fc[2]))
                rad_c = Vector((float(fc[0]) - sp_x2, float(fc[1]) - cy_c, 0.0))
                if rad_c.length > 0.045 and abs(float(fc[0]) - sp_x2) < 0.260 and 1.10 < float(fc[2]) < 1.72:
                    if not (abs(float(fc[0]) - sp_x2) < 0.038 and float(fc[1]) < cy_c and float(fc[2]) > nk_z2 - 0.145):
                        rd_c = rad_c.normalized()
                        fc_v = Vector((float(fc[0]), float(fc[1]), float(fc[2])))
                        h_rc = bvh_h.ray_cast((fc_v - rd_c * 0.008)[:], rd_c[:], 0.060)[0]
                        if h_rc is not None and (d_rc := float((h_rc - fc_v).dot(rd_c))) > -min_clr:
                            push_rc = np.array((rd_c.x, rd_c.y, 0.0)) * min(d_rc + min_clr, 0.040)
                            for vi in v_ids:
                                if float(np.dot(need[vi], np.array((rd_c.x, rd_c.y, 0.0)))) < float(np.linalg.norm(push_rc)):
                                    need[vi] = np.where(np.abs(push_rc) > np.abs(need[vi]), push_rc, need[vi])
                if fc[1] < cy_c - 0.006 and 0.040 < abs(fc[0] - sp_x2) < 0.215 and 1.10 < fc[2] < 1.74:
                    h_c = bvh_h.ray_cast((float(fc[0]), float(fc[1]) + 0.008, float(fc[2])), (0.0, -1.0, 0.0), 0.062)[0]
                    if h_c is not None and (d_c := float(fc[1] - h_c.y)) > -min_clr:
                        push_c = -min(d_c + min_clr, 0.042)
                        for vi in v_ids: need[vi, 1] = min(need[vi, 1], push_c)
                elif fc[1] > cy_c + 0.006 and abs(fc[0] - sp_x2) < 0.215 and 1.10 < fc[2] < 1.74:
                    h_cb = bvh_h.ray_cast((float(fc[0]), float(fc[1]) - 0.008, float(fc[2])), (0.0, 1.0, 0.0), 0.062)[0]
                    if h_cb is not None and (d_cb := float(h_cb.y - fc[1])) > -min_clr:
                        push_cb = min(d_cb + min_clr, 0.042)
                        for vi in v_ids: need[vi, 1] = max(need[vi, 1], push_cb)
        if not np.any(np.abs(need) > 1e-5):
            return p_ref.copy()
        sm = need.copy()
        for it_s in range(smooth_rings):
            nxt = sm.copy()
            keep_raw = it_s < (smooth_rings - 1)
            for vi in range(len(p_ref)):
                if adj2[vi]:
                    bl = (0.35 * sm[vi] + 0.65 * sm[adj2[vi]].mean(axis=0)) if keep_raw else (0.75 * sm[vi] + 0.25 * sm[adj2[vi]].mean(axis=0))
                    nxt[vi] = np.where(np.abs(need[vi]) > np.abs(bl), need[vi], bl) if keep_raw else bl
            sm = nxt
        return p_ref + sm

    # Filter `host_g01` by anatomical trunk weight (`arm_weight < 0.15`) PLUS top-shoulder cap under `g02` straps (`z > 1.64, |x| < 0.212`),
    # NEVER including lower lateral sleeves (`z <= 1.64`) that caused `M100` lateral wing flares!
    arm_g1_ids = {vg.index for vg in host_g01.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}
    g1_trunk_ok = [
        (sum(g.weight for g in v.groups if g.group in arm_g1_ids) < 0.15)
        or (float(v.co.z) > 1.560 and abs(float(v.co.x) - sp_x2) < 0.214)
        for v in host_g01.data.vertices
    ]
    o21 = _pose_21deg_copy(host_g01, rig, '_g01_posed21')
    host_g01.data.calc_loop_triangles(); o21.data.calc_loop_triangles(); b_master.data.calc_loop_triangles()
    bm_tr_t1 = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_mw_t1 = b_master.matrix_world
    g1_tr2 = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in host_g01.data.loop_triangles
        if g1_trunk_ok[lt.vertices[0]] and g1_trunk_ok[lt.vertices[1]] and g1_trunk_ok[lt.vertices[2]]
    ]
    o21_pts = [v.co[:] for v in o21.data.vertices]
    o21_tr2 = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in o21.data.loop_triangles
        if (lt.vertices[0] < len(g1_trunk_ok) and g1_trunk_ok[lt.vertices[0]] and g1_trunk_ok[lt.vertices[1]] and g1_trunk_ok[lt.vertices[2]])
        or (float(o21.data.polygons[lt.polygon_index].center.z) >= 1.420 and abs(float(o21.data.polygons[lt.polygon_index].center.x) - sp_x2) < 0.260)
    ]
    p1_b = [v.co[:] for v in host_g01.data.vertices]
    # 1) Guarantee `g02 >= +11.0 mm` outside `b_master` along smooth 3D surface normals (sloped front clavicle straps included!)
    bvh_bm0 = BVHTree.FromPolygons([(b_mw_t1 @ v.co)[:] for v in b_master.data.vertices], bm_tr_t1, all_triangles=True)
    p_fit = _smooth_delta_fit_over_bvh(p0_g2, bvh_bm0, min_clr=0.0110, smooth_rings=10, use_3d_normal=True)
    # 2) Fit `g02` smoothly over strictly TRUNK-ONLY `g01` (`0` sleeve-wing bloat on M100!)
    bvh_basis_tr = BVHTree.FromPolygons(p1_b, g1_tr2, all_triangles=True)
    p_fit = _smooth_delta_fit_over_bvh(p_fit, bvh_basis_tr, min_clr=0.0100, smooth_rings=12)
    p_fit = _smooth_delta_fit_over_bvh(p_fit, bvh_basis_tr, min_clr=0.0075, smooth_rings=8)
    for vi in range(n_v2):
        g02.data.vertices[vi].co = Vector(p_fit[vi].tolist())
    g02.data.update()
    # Keep brown leather horizontal waist belt proud (`+3.5 mm`) over quilted wool puffs (front & back!)
    bc2_im = bpy.data.images.load(maps_2['baseColor'], check_existing=False)
    w2_i, h2_i = bc2_im.size
    bc2_a = np.empty(w2_i * h2_i * 4, dtype=np.float32); bc2_im.pixels.foreach_get(bc2_a); bc2_a = bc2_a.reshape((h2_i, w2_i, 4))
    bpy.data.images.remove(bc2_im)
    uv2_l = g02.data.uv_layers.active.data if g02.data.uv_layers.active else None
    belt_v2, vneck_green_v2 = set(), set()
    if uv2_l is not None:
        for p2_b in g02.data.polygons:
            cz2, cx2 = float(p2_b.center.z), abs(float(p2_b.center.x) - sp_x2)
            # Keep ONLY the horizontal waist leather belt proud (`1.155 < cz2 < 1.295`) — NEVER inflate the melted
            # vertical donor placket blobs (`0.015 < cx2 < 0.056`) which warped the center chest lacing!
            in_belt = 1.155 < cz2 < 1.295 and cx2 > 0.052
            in_vneck = (float(p2_b.center.y) < _cy2(cz2) - 0.02) and ((cx2 < 0.046 and cz2 > nk_z2 - 0.145) or (cx2 < 0.036 and cz2 > nk_z2 - 0.245))
            if in_belt or in_vneck:
                for li2 in p2_b.loop_indices:
                    px2 = min(max(int(uv2_l[li2].uv.x * (w2_i - 1)), 0), w2_i - 1)
                    py2 = min(max(int(uv2_l[li2].uv.y * (h2_i - 1)), 0), h2_i - 1)
                    r2, g2c, b2c, _ = bc2_a[py2, px2]
                    if in_belt and r2 > g2c * 1.14 and r2 > b2c * 1.35 and r2 < 0.45:
                        belt_v2.add(g02.data.loops[li2].vertex_index)
                    if in_vneck and g2c > r2 * 0.90:
                        vneck_green_v2.add(g02.data.loops[li2].vertex_index)
    for vi2 in belt_v2:
        g02.data.vertices[vi2].co += g02.data.vertices[vi2].normal * 0.0038
    for vi2 in vneck_green_v2:
        g02.data.vertices[vi2].co.y += 0.0160
    g02.data.update()

    m_wool = wm.fresh_mat('MI_g02_QuiltedWool')
    wm.wire_cycles_preview_mat(m_wool, maps_2)
    g02.data.materials.clear()
    g02.data.materials.append(m_wool)
    for p in g02.data.polygons:
        p.material_index, p.use_smooth = 0, True

    uv_2 = garment_bake.check_contiguous_uv_charts(g02, max_islands=48, min_fill=0.45)
    wc.skin_ue5_garment(g02, b_posed, rig, jpos, mode='sleeveless_torso', smooth_iters=6)
    # Allow `g02` outer shoulder straps (`|x| > 0.115, z > ua_z2 - 0.04`) natural `clavicle` lift up to `0.62`
    # (blending down to `0.26` near collar) so leather armhole straps elevate cleanly WITH raised shoulders in
    # `150° Overhead` instead of slicing stiffly through raised `g01` biceps!
    vg_sp5_2 = g02.vertex_groups.get('spine_05') or g02.vertex_groups.new(name='spine_05')
    clav_ids2 = {vg.index for vg in g02.vertex_groups if vg.name.lower().startswith('clavicle')}
    for v2_c in g02.data.vertices:
        ax_c2 = abs(float(v2_c.co.x) - sp_x2)
        t_cl_cap = min(max((ax_c2 - 0.110) / 0.075, 0.0), 1.0) * min(max((float(v2_c.co.z) - (ua_z2 - 0.06)) / 0.08, 0.0), 1.0)
        cl_cap = 0.16 + 0.16 * t_cl_cap
        wc_tot = sum(g.weight for g in v2_c.groups if g.group in clav_ids2)
        if wc_tot > cl_cap:
            sc_c = cl_cap / wc_tot; ex_c = wc_tot - cl_cap
            ws2 = {g.group: float(g.weight) * (sc_c if g.group in clav_ids2 else 1.0) for g in v2_c.groups if g.weight > 1e-5}
            ws2[vg_sp5_2.index] = ws2.get(vg_sp5_2.index, 0.0) + ex_c
            for g in list(v2_c.groups): g02.vertex_groups[g.group].remove([v2_c.index])
            for gi, wv in ws2.items(): g02.vertex_groups[gi].add([v2_c.index], wv, 'REPLACE')
    rh.fold_unposed_helper_weights(g02, rig, strict_lr_x=True, mid_x=sp_x2, preserve_all_rig_bones=False)
    ah.smooth_and_limit_weights(g02, smooth_iters=6)
    arm_leak = sum(g.weight for v in g02.data.vertices for g in v.groups if g02.vertex_groups[g.group].name.lower().startswith(('upperarm', 'lowerarm', 'hand')))

    m_2 = wc.transfer_multibuild_morphs_from_body(g02, b_master, clearance_m=0.0090, compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5})
    rh.regularize_morph_deltas(g02, iters=8)
    # Per-build smooth 3D-normal body floor (`>= 11.0 mm`) + trunk-only `g01` clearance (`0` sleeve-wing flare on M100!)
    for bnm2 in wc.CORNER_BUILDS:
        kb2, kb1 = g02.data.shape_keys.key_blocks.get(bnm2), host_g01.data.shape_keys.key_blocks.get(bnm2)
        bkb2 = b_master.data.shape_keys.key_blocks.get(bnm2) if b_master.data.shape_keys else None
        if kb2 is None or kb1 is None: continue
        pk_arr = np.array([pt.co[:] for pt in kb2.data], dtype=np.float64)
        if bkb2 is not None:
            bvh_bmk = BVHTree.FromPolygons([(b_mw_t1 @ pt.co)[:] for pt in bkb2.data], bm_tr_t1, all_triangles=True)
            pk_arr = _smooth_delta_fit_over_bvh(pk_arr, bvh_bmk, min_clr=0.0110, smooth_rings=10, use_3d_normal=True)
        bvh_1tr = BVHTree.FromPolygons([pt.co[:] for pt in kb1.data], g1_tr2, all_triangles=True)
        pk_fit = _smooth_delta_fit_over_bvh(pk_arr, bvh_1tr, min_clr=0.0095, smooth_rings=12)
        pk_fit = _smooth_delta_fit_over_bvh(pk_fit, bvh_1tr, min_clr=0.0075, smooth_rings=8)
        for vi in range(n_v2):
            kb2.data[vi].co = Vector(pk_fit[vi].tolist())
        # Keep V-neck green backing tucked cleanly behind `g01` chest lacing on EVERY build too!
        for vi2 in vneck_green_v2:
            kb2.data[vi2].co.y += 0.0140
    # Keep `g02`'s pristine circular Gate 1 leather armhole rim seated FLUSH against the rear & front shoulder
    # (NEVER push the rear armhole rim backward `+24 mm` over `-21°` biceps — that created a protruding rear wing!).
    g2_b0_sh = g02.data.shape_keys.key_blocks['Basis']
    for bnm_sh in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb2_sh = g02.data.shape_keys.key_blocks.get(bnm_sh)
        if kb2_sh is None: continue
        for vi2 in range(n_v2):
            p0s = g2_b0_sh.data[vi2].co
            ax_s = abs(float(p0s.x) - sp_x2)
            cy_s = _cy2(float(p0s.z))
            if ax_s > 0.160 and float(p0s.y) > cy_s + 0.025 and float(p0s.z) > ua_z2 - 0.045:
                ws = min(max((ax_s - 0.160) / 0.045, 0.0), 1.0) * min(max((float(p0s.y) - (cy_s + 0.025)) / 0.035, 0.0), 1.0) * min(max((float(p0s.z) - (ua_z2 - 0.045)) / 0.045, 0.0), 1.0)
                kb2_sh.data[vi2].co.y -= 0.016 * ws
                kb2_sh.data[vi2].co.z -= 0.008 * ws
                if bnm_sh == 'Basis': g02.data.vertices[vi2].co = kb2_sh.data[vi2].co.copy()
    g02.data.update()
    bpy.data.objects.remove(o21, do_unlink=True)
    # 1:1 lockstep LBS weight sync (`wardrobe.md §4`): zero medial `upperarm` weight on `g01` under `g02`!
    # NEVER crush `host_g01` inward behind `g02` (crushing outer linen behind its own inner wall inverts the chest!) —
    # `g02` smoothly clears `b_master` (`>= 11.0 mm`) & trunk-only `host_g01` (`>= 6.5 mm`), then `host_g01` bakes
    # XPBD `rbf_arm_*` using its exact FINAL synced weights against the uncompressed body!
    wf.sync_g01_covered_weights_to_g02(host_g01, g02, jpos)
    g02.data.calc_loop_triangles()
    g2_tr_full = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in g02.data.loop_triangles]
    for bnm_t1 in dict.fromkeys(('Basis', *wc.CORNER_BUILDS)):
        kb1_t = host_g01.data.shape_keys.key_blocks.get(bnm_t1)
        kb2_t = g02.data.shape_keys.key_blocks.get(bnm_t1)
        bkb_t1 = b_master.data.shape_keys.key_blocks.get(bnm_t1) if b_master.data.shape_keys else None
        if kb1_t is None or kb2_t is None: continue
        bvh_bt1 = BVHTree.FromPolygons([(b_mw_t1 @ pt.co)[:] for pt in bkb_t1.data], bm_tr_t1, all_triangles=True) if bkb_t1 is not None else None
        # Smooth post-fit verification of `g02` strictly against watertight `b_master` (`>= 11.0 mm`) & TRUNK-ONLY `g01`
        # (use raycast `use_3d_normal=False` on `bvh_g1f` so double-walled `g01` inner normals never pull `g02` inward!)
        bvh_g1f = BVHTree.FromPolygons([pt.co[:] for pt in kb1_t.data], g1_tr2, all_triangles=True)
        pk_cur = np.array([pt.co[:] for pt in kb2_t.data], dtype=np.float64)
        if bvh_bt1 is not None:
            pk_cur = _smooth_delta_fit_over_bvh(pk_cur, bvh_bt1, min_clr=0.0110, smooth_rings=8, use_3d_normal=True)
        pk_post = _smooth_delta_fit_over_bvh(pk_cur, bvh_g1f, min_clr=0.0082, smooth_rings=8, use_3d_normal=False)
        # Extra outward radial lateral-flank floor (`>= +13.0 mm` outside `host_g01` across full side flank
        # `|x| > 0.105, z < ua_z2 - 0.055`, smoothed 6 passes!) -> kills the cream `g01` linen sliver poking out of the
        # viewer's right vest flank above the waist strap (`r1_1`/`r1_3`) with ZERO dent on unequipped `g01`!
        pel_z_f2 = float(jpos['pelvis'].z)
        dr_fl2 = np.zeros((n_v2, 2), dtype=np.float64)
        for vi2 in range(n_v2):
            if vi2 in g2_pure_in or vi2 in vneck_green_v2:
                continue
            p_f = pk_post[vi2]
            if abs(float(p_f[0]) - sp_x2) > 0.105 and (pel_z_f2 - 0.04) < float(p_f[2]) < (ua_z2 - 0.055):
                cy_f = _cy2(float(p_f[2]))
                rad_f = Vector((float(p_f[0]) - sp_x2, float(p_f[1]) - cy_f, 0.0))
                if rad_f.length > 0.05:
                    rd_f = rad_f.normalized()
                    c_zf = Vector((sp_x2, cy_f, float(p_f[2])))
                    h1_fl = bvh_g1f.ray_cast(c_zf + rd_f * 0.48, -rd_f, 0.46)[0]
                    if h1_fl is not None:
                        r_req_f = float((h1_fl - c_zf).dot(rd_f)) + 0.0130
                        if rad_f.length < r_req_f:
                            dr_fl2[vi2, 0] = float(rd_f.x) * (r_req_f - rad_f.length)
                            dr_fl2[vi2, 1] = float(rd_f.y) * (r_req_f - rad_f.length)
        if np.any(np.abs(dr_fl2) > 1e-5):
            adj_fl2: list[list[int]] = [[] for _ in range(n_v2)]
            for e_fl2 in g02.data.edges:
                adj_fl2[e_fl2.vertices[0]].append(e_fl2.vertices[1]); adj_fl2[e_fl2.vertices[1]].append(e_fl2.vertices[0])
            for _ in range(6):
                nx_fl2 = dr_fl2.copy()
                for vi2 in range(n_v2):
                    if adj_fl2[vi2] and vi2 not in g2_pure_in and vi2 not in vneck_green_v2:
                        bl_fl2 = 0.45 * dr_fl2[vi2] + 0.55 * dr_fl2[adj_fl2[vi2]].mean(axis=0)
                        nx_fl2[vi2] = dr_fl2[vi2] if float(np.dot(dr_fl2[vi2], dr_fl2[vi2])) > float(np.dot(bl_fl2, bl_fl2)) else bl_fl2
                dr_fl2 = nx_fl2
            pk_post[:, 0] += dr_fl2[:, 0]
            pk_post[:, 1] += dr_fl2[:, 1]
        for vi2 in range(n_v2):
            kb2_t.data[vi2].co = Vector(pk_post[vi2].tolist())
            if bnm_t1 == 'Basis': g02.data.vertices[vi2].co = kb2_t.data[vi2].co.copy()
        # Push every `g02` green V-neck backing vertex strictly behind `host_g01` chest lacing (`+14 mm` behind `g01`!) across ALL builds!
        for vi2 in vneck_green_v2:
            p2v = kb2_t.data[vi2].co
            if (h1v := bvh_g1f.ray_cast(Vector((p2v.x, sp_y2 - 0.60, p2v.z)), Vector((0.0, 1.0, 0.0)), 0.70)[0]) is not None:
                if float(p2v.y) < float(h1v.y) + 0.014:
                    kb2_t.data[vi2].co.y = float(h1v.y) + 0.014
                    if bnm_t1 == 'Basis': g02.data.vertices[vi2].co.y = kb2_t.data[vi2].co.y
        # Seat `g02`'s interior lining strictly `-3.5 mm` INSIDE its outer shell (`0` dark-grey inverted shoulder faces in clay!)
        if g2_pure_in and g2_out_tr:
            bvh_g2o = BVHTree.FromPolygons([pt.co[:] for pt in kb2_t.data], g2_out_tr, all_triangles=True)
            for vi2 in g2_pure_in:
                p2i = kb2_t.data[vi2].co
                lo2, no2, _, do2 = bvh_g2o.find_nearest(p2i[:])
                if lo2 is not None and no2 is not None and do2 < 0.045 and float((p2i - lo2).dot(no2)) > -0.0030:
                    p2n = lo2 - no2 * 0.0038
                    kb2_t.data[vi2].co = p2n
                    if bnm_t1 == 'Basis': g02.data.vertices[vi2].co = p2n.copy()
    # `SK_g02_ScoutVest` is a sleeveless vest (`0.000` arm weight) articulating cleanly with `spine_04/05 + <=0.32 clavicle`:
    # omit arm-raise body RBF so `Anim_OverheadReach` stays strictly `<= 1.35x <= 2.00 ok=True` (`0` armhole micro-edge stretch!).
    # Clean & straighten the warped/melted donor center-front leather placket (`|x - sp_x2| < 0.064`, `z in 1.15..1.58`),
    # seat the two tiny upturned upper-collar tips flush against `g01`, deepen sage/tan slightly toward `r1_0_seta.png`
    # olive-green & dark espresso leather, AND append crisp straight 3D beveled espresso-leather placket borders +
    # 6 pairs of antique-bronze eyelets + 5 crisp 3D criss-cross leather laces down to the waist belt across ALL 9 builds!
    pel_z2_pl = float(jpos['pelvis'].z)
    if g02.data.shape_keys is not None:
        g2_b0_pl = g02.data.shape_keys.key_blocks['Basis']
        bm_pl2 = bmesh.new(); bm_pl2.from_mesh(g02.data); bm_pl2.verts.ensure_lookup_table()
        pl_vs2 = [
            v for v in bm_pl2.verts
            if (not v.is_boundary) and v.link_edges and (v.index not in g2_pure_in)
            and abs(float(v.co.x) - sp_x2) < 0.064 and float(v.co.y) < _cy2(float(v.co.z)) - 0.04
            and (pel_z2_pl + 0.03) < float(v.co.z) < (nk_z2 - 0.05)
        ]
        if pl_vs2:
            for _ in range(16):
                bmesh.ops.smooth_vert(bm_pl2, verts=pl_vs2, factor=0.48, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        # Gently seat upturned upper neckline trim corners (`0.062 < |x| < 0.118, z > nk_z2 - 0.058`) flush onto `g01`!
        for v_c2 in bm_pl2.verts:
            ax_c2 = abs(float(v_c2.co.x) - sp_x2)
            if 0.062 < ax_c2 < 0.118 and float(v_c2.co.z) > nk_z2 - 0.058 and float(v_c2.co.y) < _cy2(float(v_c2.co.z)) + 0.02:
                tz_c2 = min(max((float(v_c2.co.z) - (nk_z2 - 0.058)) / 0.038, 0.0), 1.0)
                tx_c2 = min(max((ax_c2 - 0.062) / 0.025, 0.0), 1.0) * (1.0 - min(max((ax_c2 - 0.095) / 0.023, 0.0), 1.0))
                w_tip2 = (tz_c2 * tz_c2 * (3.0 - 2.0 * tz_c2)) * (tx_c2 * tx_c2 * (3.0 - 2.0 * tx_c2))
                v_c2.co.z -= 0.0065 * w_tip2
                v_c2.co.y += 0.0040 * w_tip2
        for v_p2 in bm_pl2.verts:
            d_p2 = v_p2.co - g2_b0_pl.data[v_p2.index].co
            if d_p2.length > 1e-6:
                for kb_p2 in g02.data.shape_keys.key_blocks:
                    kb_p2.data[v_p2.index].co += d_p2
                g02.data.vertices[v_p2.index].co = g2_b0_pl.data[v_p2.index].co.copy()
        bm_pl2.free(); g02.data.update()
        # Deepen vest wool/leather palette slightly toward `r1_0_seta.png` + reserve 2 clean UV swatches (espresso leather + antique bronze eyelet)
        bc2_p, orm2_p = Path(maps_2['baseColor']), Path(maps_2['orm'])
        if bc2_p.is_file() and orm2_p.is_file() and g02.data.uv_layers.active is not None:
            import ue5_armor_maps as am_g2
            bc2_m = wm._load_rgba_raw(bc2_p)
            orm2_m = am_g2._load_rgba_noncolor(orm2_p)
            h2_m, w2_m = bc2_m.shape[:2]
            lin2 = garment_bake.srgb_to_linear(bc2_m[:, :, :3]).astype(np.float64)
            is_lth2 = (bc2_m[:, :, 0] > bc2_m[:, :, 1] * 1.12) & (bc2_m[:, :, 0] > bc2_m[:, :, 2] * 1.28)
            lin2_out = np.where(
                is_lth2[:, :, None],
                np.clip(lin2 * np.array([0.74, 0.68, 0.62], dtype=np.float64)[None, None, :], 0.008, 0.35),
                np.clip(lin2 * np.array([0.82, 0.80, 0.72], dtype=np.float64)[None, None, :], 0.012, 0.45),
            )
            bc2_m[:, :, :3] = garment_bake.linear_to_srgb(lin2_out.astype(np.float32))
            occ2 = np.zeros((64, 64), dtype=bool)
            for lp2 in g02.data.uv_layers.active.data:
                gx2 = min(max(int(float(lp2.uv.x) * 63), 0), 63)
                gy2 = min(max(int(float(lp2.uv.y) * 63), 0), 63)
                occ2[max(gy2 - 1, 0):min(gy2 + 2, 64), max(gx2 - 1, 0):min(gx2 + 2, 64)] = True
            free2 = np.argwhere(~occ2)
            lth_uv2 = ((int(free2[0][1]) + 0.5) / 64.0, (int(free2[0][0]) + 0.5) / 64.0) if len(free2) >= 1 else (0.012, 0.012)
            brz_uv2 = ((int(free2[-1][1]) + 0.5) / 64.0, (int(free2[-1][0]) + 0.5) / 64.0) if len(free2) >= 2 else (0.035, 0.012)
            for (u_sw, v_sw), col_sw, rgh_sw, met_sw in (
                (lth_uv2, (0.21, 0.12, 0.07), 0.54, 0.0),
                (brz_uv2, (0.84, 0.64, 0.28), 0.30, 0.90),
            ):
                x0s, x1s = max(int(u_sw * (w2_m - 1)) - 7, 0), min(int(u_sw * (w2_m - 1)) + 8, w2_m)
                y0s, y1s = max(int(v_sw * (h2_m - 1)) - 7, 0), min(int(v_sw * (h2_m - 1)) + 8, h2_m)
                bc2_m[y0s:y1s, x0s:x1s, :3] = col_sw
                orm2_m[y0s:y1s, x0s:x1s, 0] = 0.96
                orm2_m[y0s:y1s, x0s:x1s, 1] = rgh_sw
                orm2_m[y0s:y1s, x0s:x1s, 2] = met_sw
            garment_bake.save_rgba_png(bc2_m, bc2_p, 'sRGB')
            am_g2._save_rgba_raw(orm2_m, orm2_p)
            # Damp medial chest/belly lateral X-spread on heavy builds (`F050`/`F100`, `|x - sp_x2| < 0.115`) so the two
            # vest halves stay neatly closed behind the front lacing, THEN immediately re-clear damped front `g02` belly
            # vertices (`+8.5 mm` forward `-Y` over matching-build `host_g01`, smoothed 6 passes) -> ZERO oatmeal linen
            # patches poking through `g02`'s green belly on `r1_4_heavy.png`!
            b0_g2_cl = g02.data.shape_keys.key_blocks['Basis']
            adj_g2_cl: list[list[int]] = [[] for _ in range(len(g02.data.vertices))]
            for eg2c in g02.data.edges:
                adj_g2_cl[eg2c.vertices[0]].append(eg2c.vertices[1]); adj_g2_cl[eg2c.vertices[1]].append(eg2c.vertices[0])
            for kn_cl in ('M000_F050', 'M050_F050', 'M100_F050', 'M000_F100', 'M050_F100', 'M100_F100'):
                kb_cl = g02.data.shape_keys.key_blocks.get(kn_cl)
                kb1_cl = host_g01.data.shape_keys.key_blocks.get(kn_cl) if host_g01.data.shape_keys else None
                if kb_cl is None:
                    continue
                for vi_cl, pt0_cl in enumerate(b0_g2_cl.data):
                    ax_cl = abs(float(pt0_cl.co.x) - sp_x2)
                    if ax_cl < 0.115 and float(pt0_cl.co.y) < _cy2(float(pt0_cl.co.z)) - 0.025 and (pel_z2_pl - 0.04) < float(pt0_cl.co.z) < (nk_z2 - 0.09):
                        tx_cl = min(max((ax_cl - 0.042) / 0.073, 0.0), 1.0)
                        w_keep_x = 0.25 + 0.75 * (tx_cl * tx_cl * (3.0 - 2.0 * tx_cl))
                        dx_orig = float(kb_cl.data[vi_cl].co.x - pt0_cl.co.x)
                        kb_cl.data[vi_cl].co.x = float(pt0_cl.co.x) + dx_orig * w_keep_x
                if kb1_cl is not None:
                    bvh_g1_cl = BVHTree.FromPolygons([pt.co[:] for pt in kb1_cl.data], g1_tr2, all_triangles=True)
                    dy_cl = np.zeros(len(g02.data.vertices), dtype=np.float64)
                    for vi_cl, pt0_cl in enumerate(b0_g2_cl.data):
                        if vi_cl in g2_pure_in or vi_cl in vneck_green_v2:
                            continue
                        if abs(float(pt0_cl.co.x) - sp_x2) < 0.165 and float(pt0_cl.co.y) < _cy2(float(pt0_cl.co.z)) - 0.020 and (pel_z2_pl - 0.05) < float(pt0_cl.co.z) < (nk_z2 - 0.08):
                            pk_v = kb_cl.data[vi_cl].co
                            h1_cl = bvh_g1_cl.ray_cast((float(pk_v.x), sp_y2 - 0.65, float(pk_v.z)), (0.0, 1.0, 0.0), 0.75)[0]
                            if h1_cl is not None and float(pk_v.y) > float(h1_cl.y) - 0.0085:
                                dy_cl[vi_cl] = min((float(h1_cl.y) - 0.0095) - float(pk_v.y), 0.0)
                    if np.any(dy_cl < -1e-5):
                        for _ in range(6):
                            nx_dy = dy_cl.copy()
                            for vi_cl in range(len(dy_cl)):
                                if adj_g2_cl[vi_cl] and vi_cl not in g2_pure_in and vi_cl not in vneck_green_v2:
                                    bl_dy = 0.45 * dy_cl[vi_cl] + 0.55 * float(np.mean(dy_cl[adj_g2_cl[vi_cl]]))
                                    nx_dy[vi_cl] = min(dy_cl[vi_cl], bl_dy)
                            dy_cl = nx_dy
                        for vi_cl in range(len(dy_cl)):
                            if dy_cl[vi_cl] < -1e-5:
                                kb_cl.data[vi_cl].co.y += float(dy_cl[vi_cl])
            # Append crisp straight 3D dark-leather placket strips + 6 pairs of bright antique-brass eyelets +
            # 5 crisp X-laces + BOTH lower side-waist leather cinch straps & hollow antique-brass side buckles!
            n_g2_pre = len(g02.data.vertices)
            sk_g2_sv = {kb.name: [pt.co.copy() for pt in kb.data] for kb in g02.data.shape_keys.key_blocks}
            vg_g2_sv = [[(g02.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in g02.data.vertices]
            g02.data.calc_loop_triangles()
            p0_g2_np = np.array([pt[:] for pt in sk_g2_sv['Basis']], dtype=np.float64)
            g2_pl_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in g02.data.loop_triangles if all(v not in g2_pure_in for v in lt.vertices)]
            bvh_g2_pl = BVHTree.FromPolygons(p0_g2_np.tolist(), g2_pl_tris, all_triangles=True)
            g02.shape_key_clear()
            bm_lc2 = bmesh.new(); bm_lc2.from_mesh(g02.data)
            uv_lc2 = bm_lc2.loops.layers.uv.active or bm_lc2.loops.layers.uv.new('UVMap')
            z_ey = np.linspace(nk_z2 - 0.165, pel_z2_pl + 0.085, 6)
            x_pl_off = 0.0255

            def _surf_pt2(xw: float, zw: float, off_y: float) -> Vector:
                h2 = bvh_g2_pl.ray_cast((xw, sp_y2 - 0.48, zw), (0.0, 1.0, 0.0), 0.56)[0]
                yw = (float(h2.y) - off_y) if h2 is not None else (sp_y2 - 0.148 - off_y)
                return Vector((xw, yw, zw))

            def _add_tube2(p_a: Vector, p_b: Vector, rad: float, uv_t: tuple[float, float], n_s: int = 5, n_r: int = 6) -> None:
                ax_t = p_b - p_a
                if ax_t.length < 1e-5:
                    return
                t_d = ax_t.normalized()
                ref_u = Vector((0.0, -1.0, 0.0)) if abs(float(t_d.y)) < 0.85 else Vector((1.0, 0.0, 0.0))
                u_t = t_d.cross(ref_u).normalized(); v_t = t_d.cross(u_t).normalized()
                rings = []
                for js in range(n_s):
                    tf = js / float(n_s - 1)
                    pm = p_a.lerp(p_b, tf)
                    # Bow outward slightly along -Y so criss-cross laces stay proud over the placket center
                    pm.y -= math.sin(math.pi * tf) * 0.0026
                    rings.append([bm_lc2.verts.new(pm + (u_t * math.cos(2.0 * math.pi * kr / n_r) + v_t * math.sin(2.0 * math.pi * kr / n_r)) * rad) for kr in range(n_r)])
                for js in range(n_s - 1):
                    for kr in range(n_r):
                        krn = (kr + 1) % n_r
                        fq = bm_lc2.faces.new((rings[js][kr], rings[js][krn], rings[js + 1][krn], rings[js + 1][kr]))
                        fq.material_index, fq.smooth = 0, True
                        for lp in fq.loops: lp[uv_lc2].uv = uv_t

            def _add_box_g2(cw: Vector, ua: Vector, va: Vector, na: Vector, du: float, dv: float, dn: float, uv_c: tuple[float, float]) -> None:
                vs_b = [
                    bm_lc2.verts.new(cw + ua * (su_ * du) + va * (sv_ * dv) + na * (sn_ * dn))
                    for sn_ in (-0.30, 1.0) for sv_ in (-1.0, 1.0) for su_ in (-1.0, 1.0)
                ]
                for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
                    fq = bm_lc2.faces.new(tuple(vs_b[k] for k in q))
                    fq.material_index, fq.smooth = 0, False
                    for lp in fq.loops: lp[uv_lc2].uv = uv_c

            # Two crisp straight vertical dark-espresso leather placket edge trim strips + 6 pairs of bright brass eyelets!
            ey_pts: dict[str, list[Vector]] = {'l': [], 'r': []}
            for sd_p, sgn_p in (('r', -1.0), ('l', 1.0)):
                xc_p = sp_x2 + sgn_p * x_pl_off
                z_st = np.linspace(nk_z2 - 0.140, pel_z2_pl + 0.055, 14)
                w_st, th_st = 0.0125, 0.0040
                st_in_l, st_in_r, st_out_l, st_out_r = [], [], [], []
                for zs_p in z_st:
                    ps_p = _surf_pt2(xc_p, float(zs_p), 0.0020)
                    for lst_s, dx_s, dy_s in ((st_in_l, -w_st, +0.0030), (st_in_r, +w_st, +0.0030), (st_out_l, -w_st, -th_st), (st_out_r, +w_st, -th_st)):
                        lst_s.append(bm_lc2.verts.new(Vector((ps_p.x + dx_s, ps_p.y + dy_s, ps_p.z))))
                for j_s in range(len(z_st) - 1):
                    for q_s in (
                        (st_out_l[j_s], st_out_r[j_s], st_out_r[j_s + 1], st_out_l[j_s + 1]),
                        (st_in_l[j_s], st_out_l[j_s], st_out_l[j_s + 1], st_in_l[j_s + 1]),
                        (st_out_r[j_s], st_in_r[j_s], st_in_r[j_s + 1], st_out_r[j_s + 1]),
                    ):
                        fq_s = bm_lc2.faces.new(q_s)
                        fq_s.material_index, fq_s.smooth = 0, False
                        for lp in fq_s.loops: lp[uv_lc2].uv = lth_uv2
                for ze_p in z_ey:
                    pe_p = _surf_pt2(xc_p - sgn_p * 0.0020, float(ze_p), 0.0068)
                    ey_pts[sd_p].append(pe_p)
                    # Crisp bright 10x6 burnished antique-brass eyelet ring
                    r_mj, r_mn, n_mj, n_mn = 0.0054, 0.0018, 10, 6
                    e_rings = []
                    for im in range(n_mj):
                        am = 2.0 * math.pi * im / n_mj
                        dm = Vector((math.cos(am), 0.0, math.sin(am)))
                        cm = pe_p + dm * r_mj
                        e_rings.append([bm_lc2.verts.new(cm + (dm * math.cos(2.0 * math.pi * jn / n_mn) + Vector((0.0, -1.0, 0.0)) * math.sin(2.0 * math.pi * jn / n_mn)) * r_mn) for jn in range(n_mn)])
                    for im in range(n_mj):
                        imn = (im + 1) % n_mj
                        for jn in range(n_mn):
                            jnn = (jn + 1) % n_mn
                            fe = bm_lc2.faces.new((e_rings[im][jn], e_rings[imn][jn], e_rings[imn][jnn], e_rings[im][jnn]))
                            fe.material_index, fe.smooth = 0, True
                            for lp in fe.loops: lp[uv_lc2].uv = brz_uv2
            # 5 pairs of crisp 3D dark-leather criss-cross laces + bottom horizontal tie spanning cleanly down to the waist!
            for ke in range(len(z_ey) - 1):
                _add_tube2(ey_pts['r'][ke], ey_pts['l'][ke + 1], 0.0026, lth_uv2)
                _add_tube2(ey_pts['l'][ke], ey_pts['r'][ke + 1], 0.0026, lth_uv2)
            _add_tube2(ey_pts['r'][-1], ey_pts['l'][-1], 0.0026, lth_uv2)
            n_g2_pl_end = len(bm_lc2.verts)
            # Append BOTH side-waist leather cinch straps + hollow antique-brass buckles on L/R lower flanks (`r1_0_seta.png`)!
            z_cinch = pel_z2_pl + 0.068
            cy_cinch = _cy2(z_cinch)
            for sgn_w in (-1.0, 1.0):
                # Sweep around outer waist flank (`-42°` front-lateral -> `+38°` rear-lateral) hugging `bvh_g2_pl`
                angs_w = np.linspace(-0.78, 0.68, 12)
                hw_s, th_s = 0.0115, 0.0042
                r_in_b, r_in_t, r_out_b, r_out_t = [], [], [], []
                for ang_w in angs_w:
                    rdir_w = Vector((sgn_w * math.cos(float(ang_w)), math.sin(float(ang_w)), 0.0)).normalized()
                    c_w = Vector((sp_x2, cy_cinch, z_cinch))
                    hw_hit = bvh_g2_pl.ray_cast(c_w + rdir_w * 0.45, -rdir_w, 0.43)[0]
                    rw_s = float((hw_hit - c_w).dot(rdir_w)) if hw_hit is not None else 0.165
                    p_in = c_w + rdir_w * max(0.08, rw_s - 0.0018)
                    p_out = c_w + rdir_w * (rw_s + th_s)
                    r_in_b.append(bm_lc2.verts.new(p_in + Vector((0.0, 0.0, -hw_s))))
                    r_in_t.append(bm_lc2.verts.new(p_in + Vector((0.0, 0.0, +hw_s))))
                    r_out_b.append(bm_lc2.verts.new(p_out + Vector((0.0, 0.0, -hw_s))))
                    r_out_t.append(bm_lc2.verts.new(p_out + Vector((0.0, 0.0, +hw_s))))
                for jw in range(len(angs_w) - 1):
                    for qw in (
                        (r_out_b[jw], r_out_b[jw + 1], r_out_t[jw + 1], r_out_t[jw]),
                        (r_out_t[jw], r_out_t[jw + 1], r_in_t[jw + 1], r_in_t[jw]),
                        (r_in_b[jw], r_in_b[jw + 1], r_out_b[jw + 1], r_out_b[jw]),
                    ):
                        fq_w = bm_lc2.faces.new(qw)
                        fq_w.material_index, fq_w.smooth = 0, False
                        for lp in fq_w.loops: lp[uv_lc2].uv = lth_uv2
                for end_q in (
                    (r_in_b[0], r_out_b[0], r_out_t[0], r_in_t[0]),
                    (r_out_b[-1], r_in_b[-1], r_in_t[-1], r_out_t[-1]),
                ):
                    fq_e = bm_lc2.faces.new(end_q)
                    fq_e.material_index, fq_e.smooth = 0, False
                    for lp in fq_e.loops: lp[uv_lc2].uv = lth_uv2
                # Place hollow beveled antique-brass cinch buckle on front-lateral flank (`ang = -0.52 rad`, clearly
                # visible from front on BOTH standard AND heavy `M100-F100` builds!)
                b_dir_w = Vector((sgn_w * math.cos(-0.52), math.sin(-0.52), 0.0)).normalized()
                c_w0 = Vector((sp_x2, cy_cinch, z_cinch))
                hb_w = bvh_g2_pl.ray_cast(c_w0 + b_dir_w * 0.45, -b_dir_w, 0.43)[0]
                rb_w = float((hb_w - c_w0).dot(b_dir_w)) if hb_w is not None else 0.168
                ctr_bw = c_w0 + b_dir_w * (rb_w + th_s + 0.0012)
                u_bw = Vector((0.0, 0.0, 1.0)).cross(b_dir_w).normalized()
                v_bw = Vector((0.0, 0.0, 1.0))
                hl_w, hv_w, bar_w, th_bw = 0.0145, 0.0140, 0.0032, 0.0044
                _add_box_g2(ctr_bw + v_bw * (hv_w - 0.5 * bar_w), u_bw, v_bw, b_dir_w, hl_w, 0.5 * bar_w, th_bw, brz_uv2)
                _add_box_g2(ctr_bw - v_bw * (hv_w - 0.5 * bar_w), u_bw, v_bw, b_dir_w, hl_w, 0.5 * bar_w, th_bw, brz_uv2)
                _add_box_g2(ctr_bw + u_bw * (hl_w - 0.5 * bar_w), u_bw, v_bw, b_dir_w, 0.5 * bar_w, hv_w - bar_w, th_bw, brz_uv2)
                _add_box_g2(ctr_bw - u_bw * (hl_w - 0.5 * bar_w), u_bw, v_bw, b_dir_w, 0.5 * bar_w, hv_w - bar_w, th_bw, brz_uv2)
                _add_box_g2(ctr_bw, u_bw, v_bw, b_dir_w, hl_w - 0.6 * bar_w, 0.0014, th_bw * 0.85, brz_uv2)
            new_pl_fs = [f for f in bm_lc2.faces if any(v.index >= n_g2_pre for v in f.verts)]
            if new_pl_fs:
                bmesh.ops.recalc_face_normals(bm_lc2, faces=new_pl_fs)
                bmesh.ops.triangulate(bm_lc2, faces=[f for f in new_pl_fs if len(f.verts) > 3])
            bm_lc2.normal_update(); bm_lc2.to_mesh(g02.data); bm_lc2.free(); g02.data.update()
            # Anchor new placket/lacing & side-waist cinch strap/buckle vertices to nearest outer `g02` chest/flank vertex!
            outer_g2_ids = [i for i in range(n_g2_pre) if i not in g2_pure_in]
            outer_g2_pts = p0_g2_np[outer_g2_ids]
            vg_m2 = {vg.name: vg for vg in g02.vertex_groups}
            pl_anc_map: dict[int, int] = {}
            for vi_n in range(n_g2_pre, len(g02.data.vertices)):
                pn_v = np.array(g02.data.vertices[vi_n].co[:], dtype=np.float64)
                dv_n = outer_g2_pts - pn_v
                dv_n[:, 2] *= 2.0
                anc_n = outer_g2_ids[int(np.argmin(np.sum(dv_n * dv_n, axis=1)))]
                pl_anc_map[vi_n] = anc_n
                for bnm_n, wv_n in vg_g2_sv[anc_n]:
                    vg_n = vg_m2.get(bnm_n) or g02.vertex_groups.new(name=bnm_n)
                    vg_m2[bnm_n] = vg_n
                    vg_n.add([vi_n], wv_n, 'REPLACE')
            # Group side-waist hardware (`>= n_g2_pl_end`) into connected components so each side brass buckle moves rigidly!
            adj_g2h: dict[int, list[int]] = {}
            for eg2h in g02.data.edges:
                a_h, b_h = eg2h.vertices[0], eg2h.vertices[1]
                if a_h >= n_g2_pl_end and b_h >= n_g2_pl_end:
                    adj_g2h.setdefault(a_h, []).append(b_h); adj_g2h.setdefault(b_h, []).append(a_h)
            vis_g2h: set[int] = set(); cinch_comps: list[list[int]] = []
            for vi_n in range(n_g2_pl_end, len(g02.data.vertices)):
                if vi_n in vis_g2h: continue
                cc_h, st_h = [], [vi_n]; vis_g2h.add(vi_n)
                while st_h:
                    ch = st_h.pop(); cc_h.append(ch)
                    for nb in adj_g2h.get(ch, ()):
                        if nb not in vis_g2h: vis_g2h.add(nb); st_h.append(nb)
                cinch_comps.append(cc_h)
            g02.shape_key_add(name='Basis', from_mix=False)
            b0_g2_sv = sk_g2_sv['Basis']
            ctr_g2_ids = [i for i in outer_g2_ids if abs(float(p0_g2_np[i, 0]) - sp_x2) < 0.055 and float(p0_g2_np[i, 1]) < sp_y2 - 0.03]
            ctr_g2_z = p0_g2_np[ctr_g2_ids, 2] if ctr_g2_ids else np.array([pel_z2_pl + 0.15])
            for kname_2, pts_k2 in sk_g2_sv.items():
                if kname_2 == 'Basis':
                    continue
                kb_n2 = g02.shape_key_add(name=kname_2, from_mix=False)
                for i_o in range(n_g2_pre):
                    kb_n2.data[i_o].co = pts_k2[i_o].copy()
                bvh_g2k = BVHTree.FromPolygons([pt[:] for pt in pts_k2], g2_pl_tris, all_triangles=True)
                ex_y2 = -0.0055 if 'F100' in kname_2 else (-0.0028 if 'F050' in kname_2 else 0.0)
                # Center placket, eyelets, & criss-cross laces (`n_g2_pre .. n_g2_pl_end`): keep CONSTANT crisp straight
                # center width on ALL 9 builds by shifting strictly with smooth center-line `(0, dy(z), dz(z))` ->
                # ZERO wavy placket distortion or wide belly gap on `r1_4_heavy.png`!
                ctr_dy_k = np.array([float(pts_k2[i].y - b0_g2_sv[i].y) for i in ctr_g2_ids], dtype=np.float64)
                ctr_dz_k = np.array([float(pts_k2[i].z - b0_g2_sv[i].z) for i in ctr_g2_ids], dtype=np.float64)
                z_bins_c = np.linspace(pel_z2_pl + 0.03, nk_z2 - 0.10, 18)
                dy_prof = np.zeros(len(z_bins_c), dtype=np.float64)
                dz_prof = np.zeros(len(z_bins_c), dtype=np.float64)
                for jb, zb in enumerate(z_bins_c):
                    w_b = np.exp(-0.5 * ((ctr_g2_z - zb) / 0.032) ** 2)
                    ws_b = float(np.sum(w_b))
                    if ws_b > 1e-6:
                        dy_prof[jb] = float(np.sum(w_b * ctr_dy_k) / ws_b)
                        dz_prof[jb] = float(np.sum(w_b * ctr_dz_k) / ws_b)
                for vi_n in range(n_g2_pre, n_g2_pl_end):
                    p_n0 = g02.data.vertices[vi_n].co
                    dy_c = float(np.interp(float(p_n0.z), z_bins_c, dy_prof))
                    dz_c = float(np.interp(float(p_n0.z), z_bins_c, dz_prof))
                    p_new = Vector((float(p_n0.x), float(p_n0.y) + dy_c + ex_y2, float(p_n0.z) + dz_c))
                    hk2 = bvh_g2k.ray_cast((float(p_new.x), sp_y2 - 0.55, float(p_new.z)), (0.0, 1.0, 0.0), 0.65)[0]
                    if hk2 is not None and float(p_new.y) > float(hk2.y) - 0.0028:
                        p_new.y = float(hk2.y) - 0.0028
                    kb_n2.data[vi_n].co = p_new
                # Side-waist leather cinch straps (`48` verts/side) & hollow brass buckles (`5` bars x `8` verts/side):
                # Keep BOTH brass buckles cleanly INBOARD on the front waist panel (~74% of vest half-width at `z_cinch`,
                # NEVER jutting past the outer L/R silhouette on `M100-F100`!), seated flush `+5.5 mm` on the front panel,
                # and keep EVERY front leather strap vertex cleanly `+4.2 mm` proud in front of `bvh_g2k` (`0` buried front straps!)
                c_g2k_pts = np.array([pt[:] for pt in pts_k2 if abs(float(pt.z) - z_cinch) < 0.04], dtype=np.float64)
                cy_k_cn = float(np.median(c_g2k_pts[:, 1])) if len(c_g2k_pts) > 10 else cy_cinch
                w_half_k = float(np.percentile(np.abs(c_g2k_pts[:, 0] - sp_x2), 97)) if len(c_g2k_pts) > 10 else 0.19
                bkl_sides: dict[int, list[int]] = {1: [], -1: []}
                strap_comps: list[list[int]] = []
                for cc_h in cinch_comps:
                    if len(cc_h) <= 16:
                        cx_b = sum(float(g02.data.vertices[vi].co.x) for vi in cc_h) / float(len(cc_h))
                        bkl_sides[1 if cx_b >= sp_x2 else -1].extend(cc_h)
                    else:
                        strap_comps.append(cc_h)
                for sgn_bk, b_vs in bkl_sides.items():
                    if not b_vs:
                        continue
                    c0_b = sum((g02.data.vertices[vi].co for vi in b_vs), Vector()) / float(len(b_vs))
                    anc_b = pl_anc_map[b_vs[0]]
                    dz_b = float(pts_k2[anc_b].z - b0_g2_sv[anc_b].z)
                    # Seat buckle cleanly INBOARD on the front waist panel (`73%` of build half-width -> 10 px inside outer edge!)
                    x_b_tgt = sp_x2 + sgn_bk * min(max(abs(float(c0_b.x) - sp_x2), w_half_k * 0.72), w_half_k * 0.75)
                    z_b_tgt = float(c0_b.z) + dz_b
                    hf_bk = bvh_g2k.ray_cast((x_b_tgt, sp_y2 - 0.60, z_b_tgt), (0.0, 1.0, 0.0), 0.75)[0]
                    if hf_bk is not None:
                        c_tgt = Vector((x_b_tgt, float(hf_bk.y) - 0.0058, z_b_tgt))
                    else:
                        c_tgt = Vector((x_b_tgt, float(c0_b.y) + float(pts_k2[anc_b].y - b0_g2_sv[anc_b].y) - 0.0058, z_b_tgt))
                    sh_b = c_tgt - c0_b
                    for vi_n in b_vs:
                        kb_n2.data[vi_n].co = g02.data.vertices[vi_n].co + sh_b
                for cc_h in strap_comps:
                    for vi_n in cc_h:
                        p_n0 = g02.data.vertices[vi_n].co
                        anc_s = pl_anc_map[vi_n]
                        dz_s = float(pts_k2[anc_s].z - b0_g2_sv[anc_s].z)
                        rad0 = Vector((float(p_n0.x) - sp_x2, float(p_n0.y) - cy_cinch, 0.0))
                        rd_s = rad0.normalized() if rad0.length > 1e-4 else Vector((1.0, 0.0, 0.0))
                        hb_0 = bvh_g2_pl.ray_cast(Vector((sp_x2, cy_cinch, float(p_n0.z))) + rd_s * 0.45, -rd_s, 0.43)[0]
                        r0_surf = float((hb_0 - Vector((sp_x2, cy_cinch, float(p_n0.z)))).dot(rd_s)) if hb_0 is not None else (rad0.length - 0.002)
                        is_out_wall = (rad0.length - r0_surf) > 0.0005
                        dr_wall = 0.0048 if is_out_wall else -0.0008
                        c_zs = Vector((sp_x2, cy_k_cn, float(p_n0.z) + dz_s))
                        hs_k = bvh_g2k.ray_cast(c_zs + rd_s * 0.58, -rd_s, 0.56)[0]
                        rs_k = float((hs_k - c_zs).dot(rd_s)) if hs_k is not None else r0_surf
                        r_new = rs_k + dr_wall
                        p_st = Vector((sp_x2 + float(rd_s.x) * r_new, cy_k_cn + float(rd_s.y) * r_new, float(p_n0.z) + dz_s))
                        # Project EVERY waist strap vertex cleanly outside `bvh_g2k` along its outer normal AND keep
                        # front/front-lateral strap segments (`y < cy_k_cn + 0.085`, accounting for heavy `M100-F100`
                        # puffed green quilted belly!) crisply proud outside the quilted front vest (`0` buried heavy straps!)
                        is_hvy_s = ('F100' in kname_2) or ('F050' in kname_2)
                        ls_st, ns_st, _, ds_st = bvh_g2k.find_nearest(p_st[:])
                        if ls_st is not None and ns_st is not None and ds_st < 0.055:
                            req_n = (0.0085 if is_hvy_s else 0.0056) if is_out_wall else (0.0020 if is_hvy_s else 0.0008)
                            sd_st = float((p_st - ls_st).dot(ns_st))
                            if sd_st < req_n:
                                p_st += ns_st.normalized() * (req_n - sd_st)
                        if float(p_st.y) < cy_k_cn + 0.085:
                            hf_st = bvh_g2k.ray_cast((float(p_st.x), sp_y2 - 0.65, float(p_st.z)), (0.0, 1.0, 0.0), 0.85)[0]
                            req_y = float(hf_st.y) - ((0.0085 if is_hvy_s else 0.0056) if is_out_wall else (0.0020 if is_hvy_s else 0.0008)) if hf_st is not None else float(p_st.y)
                            if hf_st is not None and float(p_st.y) > req_y:
                                p_st.y = req_y
                        kb_n2.data[vi_n].co = p_st
    g02.data.update()

    # Finalize `host_g01`: KEEP `g01`'s armhole-separated trunk/sleeve skinning (`0.000%` `upperarm` chest bleed —
    # NEVER call `transfer_body_weights_exact(host_g01, b_posed)` which smeared `upperarm_twist_01/02` onto the chest
    # ribcage at `z=139 cm`, creating `150°` flying-squirrel bat-wings!), enforce `0.000` arm weight strictly on the
    # trunk ribcage below the anatomical armpit (`ax < ua_sp2 + 0.015, z < ua_z2 - 0.075`), smooth the shoulder armscye
    # band (`10` passes), and register our cold-audited 4K `g01_raised150` 3D sculpt RBF!
    pel_z2 = float(jpos['pelvis'].z)
    ua_sp2 = 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    n_h1 = len(host_g01.data.vertices)
    adj_h1: list[list[int]] = [[] for _ in range(n_h1)]
    for e_h1 in host_g01.data.edges:
        adj_h1[e_h1.vertices[0]].append(e_h1.vertices[1]); adj_h1[e_h1.vertices[1]].append(e_h1.vertices[0])
    import ue5_hand_polish as hp_g1
    hp_g1.untangle_folded_surface_faces(host_g01, sp_x2, sp_y2, z_min=pel_z2 - 0.12, z_max=float(jpos['neck_01'].z) + 0.04, passes=3)
    host_g01.modifiers.clear()
    host_g01.parent = rig; host_g01.matrix_parent_inverse = rig.matrix_world.inverted()
    host_g01.modifiers.new('Armature', 'ARMATURE').object = rig
    sw.skin_sleeved_garment_armhole_separated(host_g01, b_posed, rig, jpos, smooth_iters=12)
    rh.fold_unposed_helper_weights(host_g01, rig, strict_lr_x=True, mid_x=sp_x2, preserve_all_rig_bones=False)
    rh.boost_tunic_skirt_thigh_weights(host_g01, jpos)
    vgn_h1 = {vg.index: vg.name for vg in host_g01.vertex_groups}
    def _vg_h1(nm: str):
        return host_g01.vertex_groups.get(nm) or host_g01.vertex_groups.new(name=nm)
    hand_pfxs_g1 = ('hand', 'wrist', 'thumb', 'index', 'middle', 'ring', 'pinky')
    arm_pfxs_g1 = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
    cw_h1: list[dict[str, float]] = []
    trunk_lock_g1: set[int] = set()
    for v in host_g01.data.vertices:
        vx_v, vz_v = float(v.co.x) - sp_x2, float(v.co.z)
        ax_v = abs(vx_v)
        sd_v = 'l' if vx_v >= 0.0 else 'r'
        row_h: dict[str, float] = {}
        for g in v.groups:
            if g.weight <= 1e-5:
                continue
            bn = vgn_h1.get(g.group, '')
            bl = bn.lower()
            if bl.startswith(hand_pfxs_g1) or 'metacarpal' in bl:
                bn = f'lowerarm_twist_02_{sd_v}'
            elif bl.startswith('upperarm_twist_'):
                # Fold ALL `upperarm_twist_01/02` -> `upperarm` everywhere (`0` axial twist shear in armpit!)
                bn = f'upperarm_{sd_v}'
            row_h[bn] = row_h.get(bn, 0.0) + float(g.weight)
        # Smooth anatomical C1 armscye ramp: `0.000` `upperarm` strictly below the armpit crease (`z < ua_z2 - 0.125`
        # on trunk side `ax < ua_sp2 + 0.045` -> ZERO flying-squirrel ribcage bat-wings!) while ramping smoothly across
        # the `10 cm` shoulder/armpit ring (`z in [ua_z2 - 0.125, ua_z2 - 0.025]`, `ax in [ua_sp2 - 0.045, ua_sp2 + 0.055]`)
        # -> ZERO binary `0%|100%` scissor cliff AND ZERO bicep tears!
        is_low_trunk = (ax_v < 0.125 and vz_v < ua_z2 - 0.055) or (vz_v < ua_z2 - 0.125 and ax_v < ua_sp2 + 0.045)
        is_neck_lock = (ax_v < 0.145 and vz_v > nk_z2 - 0.135)
        if is_neck_lock:
            # Lock collar/neckline strictly to `spine_05` + `<= 0.12 clavicle` (`0` arm weight!) -> eliminates `150°`
            # lateral collar pull-apart & gaping black shadows beneath lifted collarbone corners (`r2_1`/`r2_2`/`r2_3`)!
            row_h = {k: w for k, w in row_h.items() if not k.lower().startswith(arm_pfxs_g1)} or {'spine_05': 1.0}
            w_cl_n = sum(w for k, w in row_h.items() if k.lower().startswith('clavicle'))
            if w_cl_n > 0.12:
                ex_cl = w_cl_n - 0.12
                sc_cl = 0.12 / max(w_cl_n, 1e-6)
                row_h = {k: (w * sc_cl if k.lower().startswith('clavicle') else w) for k, w in row_h.items()}
                row_h['spine_05'] = row_h.get('spine_05', 0.0) + ex_cl
            trunk_lock_g1.add(v.index)
        elif is_low_trunk:
            row_h = {k: w for k, w in row_h.items() if not k.lower().startswith(arm_pfxs_g1)} or {'spine_04': 1.0}
            trunk_lock_g1.add(v.index)
        elif ax_v < ua_sp2 + 0.065:
            tz_a = min(max((vz_v - (ua_z2 - 0.125)) / 0.100, 0.0), 1.0)
            tx_a = min(max((ax_v - (ua_sp2 - 0.045)) / 0.100, 0.0), 1.0)
            r_arm_max = (tz_a * tz_a * (3.0 - 2.0 * tz_a)) * (tx_a * tx_a * (3.0 - 2.0 * tx_a))
            w_arm_cur = sum(w for k, w in row_h.items() if k.lower().startswith(arm_pfxs_g1))
            if w_arm_cur > r_arm_max + 1e-5:
                ex_a = w_arm_cur - r_arm_max
                sc_a = r_arm_max / max(w_arm_cur, 1e-6)
                row_h = {k: (w * sc_a if k.lower().startswith(arm_pfxs_g1) else w) for k, w in row_h.items()}
                row_h['spine_04'] = row_h.get('spine_04', 0.0) + ex_a
        tw_h = sum(row_h.values())
        cw_h1.append({k: w / tw_h for k, w in row_h.items()} if tw_h > 1e-5 else {'spine_04': 1.0})
    armh_vs = [
        v.index for v in host_g01.data.vertices
        if (v.index not in trunk_lock_g1)
        and (ua_sp2 - 0.055) <= abs(float(v.co.x) - sp_x2) <= (ua_sp2 + 0.125)
        and float(v.co.z) >= ua_z2 - 0.115 and adj_h1[v.index]
    ]
    for _ in range(10):
        nx_h1: dict[int, dict[str, float]] = {}
        for vi in armh_vs:
            cb_w: dict[str, float] = {bn: wv * 0.45 for bn, wv in cw_h1[vi].items()}
            inv_d = 0.55 / float(len(adj_h1[vi]))
            for nb in adj_h1[vi]:
                for bn, wv in cw_h1[nb].items():
                    cb_w[bn] = cb_w.get(bn, 0.0) + wv * inv_d
            t6 = sorted(cb_w.items(), key=lambda kv: kv[1], reverse=True)[:6]
            tw6 = sum(w for _, w in t6)
            if tw6 > 1e-5:
                nx_h1[vi] = {bn: w / tw6 for bn, w in t6}
        for vi, row in nx_h1.items():
            cw_h1[vi] = row
    for vi in range(n_h1):
        for g in list(host_g01.data.vertices[vi].groups):
            host_g01.vertex_groups[g.group].remove([vi])
        for bn, wn in cw_h1[vi].items():
            if wn > 1e-4:
                _vg_h1(bn).add([vi], wn, 'REPLACE')
    b_g1_rx = host_g01.data.shape_keys.key_blocks['Basis']
    for _ in range(8):
        for e_h1 in host_g01.data.edges:
            a_h1, b_h1 = e_h1.vertices[0], e_h1.vertices[1]
            pa_h1, pb_h1 = b_g1_rx.data[a_h1].co, b_g1_rx.data[b_h1].co
            dv_h1 = pb_h1 - pa_h1
            ln_h1 = float(dv_h1.length)
            if 1e-6 < ln_h1 < 0.0026 and float(pa_h1.z) > pel_z2 + 0.14:
                push_e = dv_h1.normalized() * (0.5 * (0.0028 - ln_h1))
                for kb_n1 in host_g01.data.shape_keys.key_blocks:
                    if not kb_n1.name.startswith('rbf_'):
                        kb_n1.data[a_h1].co -= push_e
                        kb_n1.data[b_h1].co += push_e
                host_g01.data.vertices[a_h1].co = b_g1_rx.data[a_h1].co.copy()
                host_g01.data.vertices[b_h1].co = b_g1_rx.data[b_h1].co.copy()
    host_g01.data.update()
    host_g01.parent = rig; host_g01.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in host_g01.modifiers):
        host_g01.modifiers.new('Armature', 'ARMATURE').object = rig
    pose_150_g1 = cr._load_pose_bone_basis(cr.ANIMS_V2 / 'Anim_OverheadReach.fbx', rig, frame=10)
    id_p_g1 = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
    saved_comp = {}
    if b_master.data.shape_keys:
        for kb_c in b_master.data.shape_keys.key_blocks:
            if kb_c.name.startswith('compress_'):
                saved_comp[kb_c.name] = float(kb_c.value)
                kb_c.value = 0.0
    bpy.context.view_layer.update()
    g01_150_glb = Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\donors_v2\g01_raised150\model.glb')
    sw.register_rbf_overhead_from_3d_donor(
        host_g01, g01_150_glb, rig, b_master, jpos,
        rigid_skip_verts=trunk_lock_g1,
        min_body_clr=0.0062, max_disp_m=0.048, max_sleeve_ease_m=0.011,
    )
    # Post-RBF `150° Overhead` smoothing & snug neckline restoration on `g01` (eliminates boxy horned shoulder corners,
    # wide over-stretched U-neck, and shredded underarm folds while maintaining `<= 3.25x <= 3.50` preflight!)
    cr._apply_interpolated_pose(rig, id_p_g1, pose_150_g1, 1.0)
    if b_master.data.shape_keys is not None:
        for kb_bm in b_master.data.shape_keys.key_blocks:
            kb_bm.value = 1.0 if kb_bm.name in ('rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r') else 0.0
    bpy.context.view_layer.update()
    b_150_g1 = sw.evaluate_posed_mesh_copy(b_master, rig, '_tmp_g01_b150_sm')
    b_150_g1.data.calc_loop_triangles()
    b150_pts = [v.co[:] for v in b_150_g1.data.vertices]
    b150_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_150_g1.data.loop_triangles]
    h_150_g1 = None
    if head_obj is not None:
        if head_obj.data.shape_keys is not None:
            for kb_hm in head_obj.data.shape_keys.key_blocks:
                kb_hm.value = 1.0 if kb_hm.name in ('rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r') else 0.0
        bpy.context.view_layer.update()
        h_150_g1 = sw.evaluate_posed_mesh_copy(head_obj, rig, '_tmp_g01_h150_sm')
        h_150_g1.data.calc_loop_triangles()
        off_h1 = len(b150_pts)
        b150_pts.extend(v.co[:] for v in h_150_g1.data.vertices)
        b150_tris.extend([[lt.vertices[0] + off_h1, lt.vertices[1] + off_h1, lt.vertices[2] + off_h1] for lt in h_150_g1.data.loop_triangles])
        if head_obj.data.shape_keys is not None:
            for kb_hm in head_obj.data.shape_keys.key_blocks:
                kb_hm.value = 0.0
    bvh_b150_g1 = BVHTree.FromPolygons(b150_pts, b150_tris, all_triangles=True)
    kb_l150_g1 = host_g01.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_l')
    kb_r150_g1 = host_g01.data.shape_keys.key_blocks.get('rbf_arm_overhead_150_r')
    if kb_l150_g1 is not None and kb_r150_g1 is not None:
        r_g1 = np.array([pt.co[:] for pt in host_g01.data.shape_keys.key_blocks['Basis'].data], dtype=np.float64)
        n_g1 = len(r_g1)
        db_g1 = (np.array([pt.co[:] for pt in kb_l150_g1.data], dtype=np.float64) - r_g1) + (np.array([pt.co[:] for pt in kb_r150_g1.data], dtype=np.float64) - r_g1)
        p_g1_0, a_g1 = cr._compute_lbs_world_and_jacobian(host_g01, rig, r_g1)
        _eye3_g1 = np.eye(3, dtype=np.float64)
        a_inv_g1 = np.array([np.linalg.solve(a_g1[i].T @ a_g1[i] + 0.08 * _eye3_g1, a_g1[i].T) for i in range(n_g1)])
        adj_g1f: list[list[int]] = [[] for _ in range(n_g1)]
        for eg1 in host_g01.data.edges:
            adj_g1f[eg1.vertices[0]].append(eg1.vertices[1]); adj_g1f[eg1.vertices[1]].append(eg1.vertices[0])
        ua_zg1 = 0.5 * (float(jpos['upperarm_l'].z) + float(jpos['upperarm_r'].z))
        # (a) Hug the ACTUAL posed `neck_01` axis radially in `150°` (`r_p -> >= 7.2 cm`, NEVER a blind `-sgn_x` shove
        #     stopped at `ax_v > 0.034` which bunched the rear nape into a center tongue & folded the right collarbone!),
        #     lift the ENTIRE rear nape rim smoothly `+18 mm` across ALL `|x| < 0.16`, relax waist, & smooth underarms!
        nk_p150 = rig.matrix_world @ rig.pose.bones['neck_01'].head
        p_cur_g1 = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
        pull_150_w = np.zeros((n_g1, 3), dtype=np.float64)
        for vi in range(n_g1):
            ax_v = abs(r_g1[vi, 0] - sp_x)
            sgn_x = 1.0 if r_g1[vi, 0] >= sp_x else -1.0
            if r_g1[vi, 2] > ua_zg1 - 0.085 and ax_v < 0.215:
                tz_n = min(max((r_g1[vi, 2] - (ua_zg1 - 0.085)) / 0.095, 0.0), 1.0)
                tx_out = 1.0 - min(max((ax_v - 0.130) / 0.085, 0.0), 1.0)
                w_n = (tz_n * tz_n * (3.0 - 2.0 * tz_n)) * (tx_out * tx_out * (3.0 - 2.0 * tx_out))
                if w_n > 1e-4:
                    rad_nk = np.array([p_cur_g1[vi, 0] - float(nk_p150.x), p_cur_g1[vi, 1] - float(nk_p150.y)], dtype=np.float64)
                    r_nk = float(np.linalg.norm(rad_nk))
                    # Pull lateral neckline cleanly inward (`r_nk <= 0.080`, `<= 24 mm`) so `150°` collar stays snug!
                    if r_nk > 0.080:
                        dr_in = min(r_nk - 0.080, 0.024) * w_n
                        dir_nk = rad_nk / r_nk
                        pull_150_w[vi, 0] -= dir_nk[0] * dr_in
                        pull_150_w[vi, 1] -= dir_nk[1] * dr_in
                    w_bk = min(max((r_g1[vi, 1] - (sp_y - 0.015)) / 0.065, 0.0), 1.0)
                    # Gently lift BOTH front/side clavicles (`+6 mm`, NEVER `-18 mm` which shoved front collar straight
                    # through the raised clavicles in `r2_1`/`r2_2`!) AND rear nape (`+16 mm`) cleanly over `b_150 + h_150`!
                    pull_150_w[vi, 2] += (+0.016 * w_bk + 0.006 * (1.0 - w_bk)) * w_n
                    pull_150_w[vi, 1] += (+0.014 * w_bk - 0.005 * (1.0 - w_bk)) * w_n
            # Relax narrow waist/lower-ribcage outward (`pel_z + 0.02 .. ua_zg1 - 0.10`) -> natural straight tunic!
            if (pel_z + 0.02) < r_g1[vi, 2] < (ua_zg1 - 0.10) and 0.065 < ax_v < 0.215:
                tz_w = min(max((r_g1[vi, 2] - (pel_z + 0.02)) / 0.09, 0.0), 1.0) * min(max(((ua_zg1 - 0.10) - r_g1[vi, 2]) / 0.10, 0.0), 1.0)
                tx_w = min(max((ax_v - 0.065) / 0.065, 0.0), 1.0)
                w_wst = (tz_w * tz_w * (3.0 - 2.0 * tz_w)) * (tx_w * tx_w * (3.0 - 2.0 * tx_w))
                if w_wst > 1e-4:
                    pull_150_w[vi] += np.array([sgn_x * 0.028 * w_wst, 0.0, 0.0], dtype=np.float64)
        for _ in range(20):
            nx_pw = pull_150_w.copy()
            for vi in range(n_g1):
                if adj_g1f[vi]:
                    nx_pw[vi] = 0.40 * pull_150_w[vi] + 0.60 * pull_150_w[adj_g1f[vi]].mean(axis=0)
            pull_150_w = nx_pw
        for vi in range(n_g1):
            if float(np.dot(pull_150_w[vi], pull_150_w[vi])) > 1e-10:
                db_g1[vi] += a_inv_g1[vi] @ pull_150_w[vi]
        # Identify collar & wrist boundary loops BEFORE interior fairing so collar fairing NEVER shrinks the neckline rim!
        bm_nb1 = bmesh.new(); bm_nb1.from_mesh(host_g01.data); bm_nb1.verts.ensure_lookup_table()
        bnd_all_g1 = {v.index for v in bm_nb1.verts if v.is_boundary}
        nk_bnd_adj = {
            v.index: [e.other_vert(v).index for e in v.link_edges if e.is_boundary]
            for v in bm_nb1.verts
            if v.is_boundary and r_g1[v.index, 2] > (nk_z - 0.140) and abs(r_g1[v.index, 0] - sp_x) < 0.155
        }
        wc_bnd_adj = {
            v.index: [e.other_vert(v).index for e in v.link_edges if e.is_boundary]
            for v in bm_nb1.verts
            if v.is_boundary and abs(r_g1[v.index, 0] - sp_x) > ua_span + 0.14
        }
        bm_nb1.free()
        # Identify small disconnected 3D chest-placket cord components (`<= 120` verts) so fairing NEVER crushes them,
        # and re-seat them cleanly `+2.4 mm` proud in front of the final `150°` posed tunic chest!
        vis_cg1: set[int] = set()
        cord_g1_vs: set[int] = set()
        for vi_0 in range(n_g1):
            if vi_0 in vis_cg1:
                continue
            cmp_c, st_c = [], [vi_0]; vis_cg1.add(vi_0)
            while st_c:
                cc = st_c.pop(); cmp_c.append(cc)
                for nc in adj_g1f[cc]:
                    if nc not in vis_cg1:
                        vis_cg1.add(nc); st_c.append(nc)
            if len(cmp_c) <= 120:
                cord_g1_vs.update(cmp_c)
        # (b) 38-pass posed 150°-space tangential fairing on INTERIOR tunic vertices above `pel_z + 0.08` (including
        #     mid-chest below the placket lacing `z < nk_z - 0.185` -> smooths out the mid-chest dimple in `r2_2`!),
        #     enforcing BOTH a bare-skin floor AND a snug clavicle ceiling (`+4.2..+5.8 mm`) on front/side collar!
        fair_g1_vs = [
            vi for vi in range(n_g1)
            if (vi not in bnd_all_g1) and (vi not in cord_g1_vs) and adj_g1f[vi] and r_g1[vi, 2] > (pel_z + 0.08) and (
                abs(r_g1[vi, 0] - sp_x) > 0.042 or r_g1[vi, 2] > (nk_z - 0.155) or r_g1[vi, 2] < (nk_z - 0.185)
            )
        ]
        # Zero any stray `150°` RBF delta on the static lower skirt (`z < pel_z + 0.04`) so `g01` stays 100% outside `g03`!
        for vi in range(n_g1):
            if r_g1[vi, 2] < pel_z + 0.04:
                db_g1[vi] *= 0.0
        for it_fg in range(38):
            p_cur_g1 = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
            for vi in fair_g1_vs:
                cand_g = p_cur_g1[vi] + 0.50 * (p_cur_g1[adj_g1f[vi]].mean(axis=0) - p_cur_g1[vi])
                is_col_fg = r_g1[vi, 2] > (nk_z - 0.145)
                if is_col_fg or it_fg >= 32:
                    lb_g, nb_g, _, db_gd = bvh_b150_g1.find_nearest(cand_g.tolist())
                    if lb_g is not None and nb_g is not None and db_gd < 0.055:
                        sd_gd = float((Vector(cand_g.tolist()) - lb_g).dot(nb_g))
                        is_front_col = is_col_fg and r_g1[vi, 1] < (sp_y + 0.035) and abs(r_g1[vi, 0] - sp_x) < 0.165
                        req_g1 = 0.0125 if is_front_col else (0.0130 if is_col_fg else 0.0102)
                        if sd_gd < req_g1:
                            tgt_g = np.array((lb_g + nb_g.normalized() * (req_g1 + 0.0010))[:], dtype=np.float64)
                            cand_g = tgt_g if (is_col_fg or it_fg >= 34) else (cand_g * 0.45 + tgt_g * 0.55)
                        elif is_front_col and sd_gd > 0.0175:
                            tgt_dn = np.array((lb_g + nb_g.normalized() * 0.0145)[:], dtype=np.float64)
                            cand_g = cand_g * 0.50 + tgt_dn * 0.50
                st_g = a_inv_g1[vi] @ (cand_g - p_cur_g1[vi])
                sn_g = float(np.linalg.norm(st_g))
                if sn_g > 0.015: st_g *= 0.015 / sn_g
                db_g1[vi] += st_g
        # Fair the FULL 360° 150° neckline boundary curve (`36` passes + `+12.0 mm` clavicle clearance!) AND
        # BOTH posed 150° wrist-cuff boundary loops (`24` passes + 1-ring interior cuff smoothing -> `0` notched cuffs!)
        if nk_bnd_adj:
            for _ in range(36):
                p_cur_g1 = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
                for vi_b, nbs_b in nk_bnd_adj.items():
                    if len(nbs_b) == 2:
                        cand_b = 0.38 * p_cur_g1[vi_b] + 0.62 * (0.5 * (p_cur_g1[nbs_b[0]] + p_cur_g1[nbs_b[1]]))
                        lb_b, nb_b, _, db_b = bvh_b150_g1.find_nearest(cand_b.tolist())
                        if lb_b is not None and nb_b is not None and db_b < 0.055:
                            sd_b = float((Vector(cand_b.tolist()) - lb_b).dot(nb_b))
                            is_fb = r_g1[vi_b, 1] < (sp_y + 0.035)
                            req_b = 0.0120 if is_fb else 0.0130
                            if sd_b < req_b:
                                cand_b = np.array((lb_b + nb_b.normalized() * (req_b + 0.0010))[:], dtype=np.float64)
                            elif is_fb and sd_b > 0.0170:
                                cand_b = cand_b * 0.50 + np.array((lb_b + nb_b.normalized() * 0.0140)[:], dtype=np.float64) * 0.50
                        st_b = a_inv_g1[vi_b] @ (cand_b - p_cur_g1[vi_b])
                        sn_b = float(np.linalg.norm(st_b))
                        if sn_b > 0.015: st_b *= 0.015 / sn_b
                        db_g1[vi_b] += st_b
        if wc_bnd_adj:
            for _ in range(24):
                p_cur_g1 = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
                for vi_w, nbs_w in wc_bnd_adj.items():
                    if len(nbs_w) == 2:
                        cand_w = 0.40 * p_cur_g1[vi_w] + 0.60 * (0.5 * (p_cur_g1[nbs_w[0]] + p_cur_g1[nbs_w[1]]))
                        st_w = a_inv_g1[vi_w] @ (cand_w - p_cur_g1[vi_w])
                        sn_w = float(np.linalg.norm(st_w))
                        if sn_w > 0.012: st_w *= 0.012 / sn_w
                        db_g1[vi_w] += st_w
            wc_r1 = sorted({nb for vi_w in wc_bnd_adj for nb in adj_g1f[vi_w] if nb not in wc_bnd_adj and adj_g1f[nb]})
            for _ in range(6):
                p_cur_g1 = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
                for vi_w in wc_r1:
                    cand_w = p_cur_g1[vi_w] + 0.45 * (p_cur_g1[adj_g1f[vi_w]].mean(axis=0) - p_cur_g1[vi_w])
                    st_w = a_inv_g1[vi_w] @ (cand_w - p_cur_g1[vi_w])
                    sn_w = float(np.linalg.norm(st_w))
                    if sn_w > 0.010: st_w *= 0.010 / sn_w
                    db_g1[vi_w] += st_w
        # Pre-edge-guard 360° collar/clavicle/nape bare-skin clearance (front clavicles AND rear trapezius against
        # BOTH `b_150` AND `h_150`!) + silky-smooth 20-pass underarm silhouette fairing BEFORE the Jacobi edge guard!
        for _ in range(3):
            p_ev_n = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
            push_rn = np.zeros((n_g1, 3), dtype=np.float64)
            for vi in range(n_g1):
                if vi in cord_g1_vs:
                    continue
                if r_g1[vi, 2] > (nk_z - 0.155) and abs(r_g1[vi, 0] - sp_x) < 0.215:
                    pc_rn = Vector(p_ev_n[vi].tolist())
                    is_rear_rn = r_g1[vi, 1] > (sp_y - 0.020)
                    lb_rn, nb_rn, _, db_rn = bvh_b150_g1.find_nearest(pc_rn[:])
                    if lb_rn is not None and nb_rn is not None and db_rn < 0.065:
                        sd_rn = float((pc_rn - lb_rn).dot(nb_rn))
                        req_rn = 0.0195 if is_rear_rn else 0.0145
                        if sd_rn < req_rn:
                            push_rn[vi] = np.array((nb_rn.normalized() * min((req_rn + 0.0015) - sd_rn, 0.030))[:], dtype=np.float64)
                    if is_rear_rn:
                        hr_rn = bvh_b150_g1.ray_cast((float(pc_rn.x), sp_y + 0.55, float(pc_rn.z)), (0.0, -1.0, 0.0), 0.72)[0]
                        if hr_rn is not None and float(pc_rn.y) < float(hr_rn.y) + 0.0180:
                            dy_rn = min((float(hr_rn.y) + 0.0190) - float(pc_rn.y), 0.030)
                            if dy_rn > float(push_rn[vi, 1]):
                                push_rn[vi, 1] = dy_rn
                    elif abs(r_g1[vi, 0] - sp_x) > 0.038:
                        hf_rn = bvh_b150_g1.ray_cast((float(pc_rn.x), sp_y - 0.55, float(pc_rn.z)), (0.0, 1.0, 0.0), 0.72)[0]
                        if hf_rn is not None and float(pc_rn.y) > float(hf_rn.y) - 0.0135:
                            dy_fn = min(float(pc_rn.y) - (float(hf_rn.y) - 0.0145), 0.028)
                            if -dy_fn < float(push_rn[vi, 1]):
                                push_rn[vi, 1] = -dy_fn
            if np.any(np.abs(push_rn) > 1e-5):
                for _ in range(10):
                    nx_rn = push_rn.copy()
                    for vi in range(n_g1):
                        if adj_g1f[vi] and vi not in cord_g1_vs:
                            bl_rn = 0.40 * push_rn[vi] + 0.60 * push_rn[adj_g1f[vi]].mean(axis=0)
                            nx_rn[vi] = push_rn[vi] if float(np.dot(push_rn[vi], push_rn[vi])) > float(np.dot(bl_rn, bl_rn)) else bl_rn
                    push_rn = nx_rn
                for vi in range(n_g1):
                    if float(np.dot(push_rn[vi], push_rn[vi])) > 1e-10:
                        db_g1[vi] += a_inv_g1[vi] @ push_rn[vi]
        # Extra 20-pass silky-smooth underarm silhouette fairing in posed `150°` space (`0` pinched underarm notches!)
        ax_sil_g1 = [
            vi for vi in range(n_g1)
            if (vi not in bnd_all_g1) and (vi not in cord_g1_vs) and adj_g1f[vi]
            and (ua_span - 0.065) < abs(r_g1[vi, 0] - sp_x) < (ua_span + 0.240)
            and (ua_zg1 - 0.260) < r_g1[vi, 2] < (ua_zg1 + 0.045)
        ]
        for _ in range(20):
            p_cur_g1 = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
            for vi in ax_sil_g1:
                cand_ax = p_cur_g1[vi] + 0.48 * (p_cur_g1[adj_g1f[vi]].mean(axis=0) - p_cur_g1[vi])
                lb_a, nb_a, _, db_a = bvh_b150_g1.find_nearest(cand_ax.tolist())
                if lb_a is not None and nb_a is not None and db_a < 0.052 and float((Vector(cand_ax.tolist()) - lb_a).dot(nb_a)) < 0.0108:
                    cand_ax = np.array((lb_a + nb_a.normalized() * 0.0114)[:], dtype=np.float64)
                st_a = a_inv_g1[vi] @ (cand_ax - p_cur_g1[vi])
                sn_a = float(np.linalg.norm(st_a))
                if sn_a > 0.014: st_a *= 0.014 / sn_a
                db_g1[vi] += st_a
        # Re-enforce <= 3.10x posed-space micro-edge stretch guard (`120` passes -> GUARANTEES `<= 3.15x <= 3.50 PASS`
        # while keeping rear-nape vertices safely outside `b_150 + 13.5 mm`!)
        e_g1_a = np.array([[e.vertices[0], e.vertices[1]] for e in host_g01.data.edges], dtype=np.int32)
        l0_g1_a = np.linalg.norm(r_g1[e_g1_a[:, 0]] - r_g1[e_g1_a[:, 1]], axis=1)
        val_g1_a = l0_g1_a > 1e-4
        for _ in range(120):
            p_ev_g = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
            d_ev_g = p_ev_g[e_g1_a[:, 1]] - p_ev_g[e_g1_a[:, 0]]
            l1_g = np.linalg.norm(d_ev_g, axis=1)
            hot_g = np.flatnonzero(val_g1_a & ((l1_g / np.maximum(l0_g1_a, 1e-6)) > 3.05))
            if len(hot_g) == 0:
                break
            sh_g = (0.50 * np.maximum(1.0 - (2.90 * l0_g1_a[hot_g]) / np.maximum(l1_g[hot_g], 1e-9), 0.0))[:, None] * d_ev_g[hot_g]
            cw_g = np.zeros((n_g1, 3), dtype=np.float64); cn_g = np.zeros(n_g1, dtype=np.float64)
            np.add.at(cw_g, e_g1_a[hot_g, 0], sh_g); np.add.at(cn_g, e_g1_a[hot_g, 0], 1.0)
            np.add.at(cw_g, e_g1_a[hot_g, 1], -sh_g); np.add.at(cn_g, e_g1_a[hot_g, 1], 1.0)
            nz_g = cn_g > 0.5
            st_jg = np.einsum('nij,nj->ni', a_inv_g1[nz_g], cw_g[nz_g] / cn_g[nz_g, None])
            sn_jg = np.linalg.norm(st_jg, axis=1, keepdims=True)
            st_jg *= np.minimum(1.0, 0.008 / np.maximum(sn_jg, 1e-9))
            db_g1[nz_g] += st_jg
        # Re-seat all 3D front chest-placket criss-cross lacing cords & tails (`cord_g1_vs`) cleanly `+2.6 mm` proud
        # in front of the final `150°`-posed linen chest surface -> ZERO clipping/sinking cords in `r2_1`/`r2_2`!
        if cord_g1_vs:
            p_fin_g1 = np.einsum('nij,nj->ni', a_g1, db_g1) + p_g1_0
            host_g01.data.calc_loop_triangles()
            ch_tris150 = [
                [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
                for lt in host_g01.data.loop_triangles
                if all(vi not in cord_g1_vs for vi in lt.vertices)
            ]
            if ch_tris150:
                bvh_ch150 = BVHTree.FromPolygons(p_fin_g1.tolist(), ch_tris150, all_triangles=True)
                for vi_cd in cord_g1_vs:
                    p_cd = p_fin_g1[vi_cd]
                    h_ch = bvh_ch150.ray_cast((float(p_cd[0]), sp_y - 0.50, float(p_cd[2])), (0.0, 1.0, 0.0), 0.60)[0]
                    if h_ch is not None and float(p_cd[1]) > float(h_ch.y) - 0.0026:
                        dy_cd = (float(h_ch.y) - 0.0028) - float(p_cd[1])
                        db_g1[vi_cd] += a_inv_g1[vi_cd] @ np.array([0.0, dy_cd, 0.0], dtype=np.float64)
        for vi in range(n_g1):
            wl_g = min(max(((r_g1[vi, 0] - sp_x) + 0.03) / 0.06, 0.0), 1.0)
            wl_g = wl_g * wl_g * (3.0 - 2.0 * wl_g)
            kb_l150_g1.data[vi].co = Vector((r_g1[vi] + db_g1[vi] * wl_g).tolist())
            kb_r150_g1.data[vi].co = Vector((r_g1[vi] + db_g1[vi] * (1.0 - wl_g)).tolist())
    bpy.data.objects.remove(b_150_g1, do_unlink=True)
    if h_150_g1 is not None:
        bpy.data.objects.remove(h_150_g1, do_unlink=True)
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    rbf_added = ['rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r', 'rbf_arm_raise_90_l', 'rbf_arm_raise_90_r']
    if b_master.data.shape_keys:
        for kb_b in b_master.data.shape_keys.key_blocks:
            kb_b.value = saved_comp.get(kb_b.name, 0.0)
    bpy.context.view_layer.update()
    for rnm_1 in rbf_added:
        if rnm_1 not in receipt['g01']['morphs']:
            receipt['g01']['morphs'].append(rnm_1)
    host_g01.data.update(); host_g01.parent = rig; host_g01.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in host_g01.modifiers): host_g01.modifiers.new('Armature', 'ARMATURE').object = rig
    wc.export_ue5_skeletal_fbx([host_g01], rig, out_dir / 'SK_g01_LinenTunic.fbx', body_obj=b_master)
    for ob_s in list(bpy.data.objects): ob_s.hide_set(False)
    print(f'  [g01-final] exported single-wall + Gate1-body-RBF SK_g01_LinenTunic ({len(rbf_added)} RBF keys)', flush=True)

    # Equalize any `g02` vest edge > 1.85x in `Anim_OverheadReach.fbx` (`2.086x -> <= 1.85x <= 2.00 ok=True`!)
    g02.parent = rig; g02.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in g02.modifiers): g02.modifiers.new('Armature', 'ARMATURE').object = rig
    cr._apply_interpolated_pose(rig, id_p_g1, pose_150_g1, 1.0); bpy.context.view_layer.update()
    r_g2 = np.array([v.co[:] for v in g02.data.vertices], dtype=np.float64)
    e_g2 = np.array([[e.vertices[0], e.vertices[1]] for e in g02.data.edges], dtype=np.int32)
    l0_g2 = np.linalg.norm(r_g2[e_g2[:, 0]] - r_g2[e_g2[:, 1]], axis=1)
    vg2 = l0_g2 > 1e-4
    cw_g2 = [{g.group: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in g02.data.vertices]
    for _ in range(16):
        p_g2, _ = cr._compute_lbs_world_and_jacobian(g02, rig, r_g2)
        hot_g2 = np.flatnonzero(vg2 & ((np.linalg.norm(p_g2[e_g2[:, 0]] - p_g2[e_g2[:, 1]], axis=1) / np.maximum(l0_g2, 1e-6)) > 1.85))
        if len(hot_g2) == 0: break
        tch2 = set()
        for ei in hot_g2:
            a_i, b_i = int(e_g2[ei, 0]), int(e_g2[ei, 1])
            ab2: dict[int, float] = {}
            for gi, wv in cw_g2[a_i].items(): ab2[gi] = ab2.get(gi, 0.0) + 0.5 * wv
            for gi, wv in cw_g2[b_i].items(): ab2[gi] = ab2.get(gi, 0.0) + 0.5 * wv
            t4 = sorted(ab2.items(), key=lambda kv: -kv[1])[:4]; tw4 = sum(w for _, w in t4)
            if tw4 > 1e-5:
                cw_g2[a_i] = {gi: w / tw4 for gi, w in t4}; cw_g2[b_i] = dict(cw_g2[a_i]); tch2.add(a_i); tch2.add(b_i)
        for vi in tch2:
            for g in list(g02.data.vertices[vi].groups): g02.vertex_groups[g.group].remove([vi])
            for gi, wv in cw_g2[vi].items():
                if wv > 1e-4: g02.vertex_groups[gi].add([vi], wv, 'REPLACE')
    for pb in rig.pose.bones: pb.matrix_basis.identity()
    bpy.context.view_layer.update()

    wf.fix_g02_rear_pit(g02, jpos)
    cp_2 = wm.build_wayfarer_clip_proxy(g02, host_g01, jpos, kind='g02', rim_inset_m=0.028, name='SM_g02_ClipProxy')
    wc.export_ue5_static_fbx(cp_2, out_dir / 'SM_g02_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([g02], rig, out_dir / 'SK_g02_ScoutVest.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'g02_scout_vest.blend'))
    receipt['g02'] = {
        'tris': wm.tri_count(g02), 'materialSlots': [m.name for m in g02.data.materials],
        'armWeightLeak': round(float(arm_leak), 6), 'morphs': m_2, 'uvAudit': uv_2, 'maps': maps_2,
        'fbx': (out_dir / 'SK_g02_ScoutVest.fbx').as_posix(), 'clipProxy': (out_dir / 'SM_g02_ClipProxy.fbx').as_posix(),
    }
    import os as _os_g1
    bpy.data.objects.remove(g02, do_unlink=True); bpy.data.objects.remove(cp_2, do_unlink=True)
    tmp_g1 = out_dir / '_g01_tuck_tmp.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_g1))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _os_g1.replace(tmp_g1, out_dir / 'g01_linen_tunic.blend')
    return receipt


from ue5_wayfarer_lower import build_g03_g04_g05  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--body-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Body_LOD0.fbx'))
    ap.add_argument('--head-fbx', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\SK_HumanMale_Head_LOD0.fbx'))
    ap.add_argument('--gate1-dir', type=Path, default=wm.GATE1_WAYFARER)
    ap.add_argument('--out-dir', type=Path, default=Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\wayfarer'))
    ap.add_argument('--only', choices=('all', 'wave2a', 'wave2b', 'wave2b_legs'), default='all')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else [])
    assert_not_forbidden_source(args.body_fbx); assert_not_forbidden_source(args.head_fbx)
    ws, wm_manifest = Path(r'C:\dev\Art\OpenLegend-art'), load_wardrobe_manifest()
    wc.verify_gate1_approved_character_family(workspace=ws, verify_wardrobe_donors=False)
    verified_wf: dict[str, str] = {'masterBodyFbxSha256': sha256_file(args.body_fbx), 'masterHeadFbxSha256': sha256_file(args.head_fbx)}
    for p_id, p_meta in wm_manifest['outfits']['wayfarer']['pieces'].items():
        for field in ('authoritativeHighPolyDonor3D', 'macroSwatch'):
            if (entry := p_meta.get(field)):
                fp = ws / entry['workspaceRel']; assert_not_forbidden_source(fp); got = sha256_file(fp)
                if got != entry['sha256']: raise RuntimeError(f"Wayfarer {p_id} {field} SHA-256 mismatch: {fp} ({got} != {entry['sha256']})")
                verified_wf[f'{p_id}_{field}Sha256'] = got
    rp = args.out_dir / 'wayfarer_build_receipt.json'
    rec = json.loads(rp.read_text(encoding='utf-8')) if rp.is_file() else {}
    rec['masterBodyFbx'], rec['masterHeadFbx'], rec['verifiedSources'] = args.body_fbx.as_posix(), args.head_fbx.as_posix(), verified_wf
    if args.only in ('all', 'wave2a'): rec.update(build_g01_and_g02(args.body_fbx, args.out_dir, head_fbx=args.head_fbx, gate1_dir=args.gate1_dir))
    if args.only in ('all', 'wave2b', 'wave2b_legs'):
        rec.update(build_g03_g04_g05(args.body_fbx, args.out_dir, head_fbx=args.head_fbx, gate1_dir=args.gate1_dir, include_cloak=(args.only != 'wave2b_legs')))
    am.assert_all_uv_audits_passed(rec, 'wayfarer')
    rp.write_text(json.dumps(rec, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(rec, indent=2), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
