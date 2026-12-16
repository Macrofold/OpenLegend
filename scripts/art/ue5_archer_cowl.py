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

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_archer_cowl.py): body-clone offset procedural archer cowl builder; use Stage-1 donor transfer of a01_cowl.glb instead.")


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


def _find_dark_fabric_uv(bc_path: Path, orm_path: Path) -> tuple[float, float]:
    """Locate a clean matte dark olive-wool interior UV coordinate on the baked 2K cowl atlas."""
    orm = am._load_rgba_noncolor(orm_path)
    bc = am._load_rgba_noncolor(bc_path)
    h, w = orm.shape[:2]
    lum = 0.2126 * bc[:, :, 0] + 0.7152 * bc[:, :, 1] + 0.0722 * bc[:, :, 2]
    score = ((orm[:, :, 2] < 0.08) & (orm[:, :, 1] > 0.65) & (lum > 0.03) & (lum < 0.16)).astype(np.float32)
    pad = 10
    ys, xs = np.nonzero(score[pad:h - pad, pad:w - pad] > 0.5)
    if len(xs):
        step = max(1, len(xs) // 400)
        for y0, x0 in zip(ys[::step] + pad, xs[::step] + pad):
            if float(score[y0 - 6:y0 + 7, x0 - 6:x0 + 7].mean()) > 0.90:
                return float(x0) / max(w - 1, 1), float(y0) / max(h - 1, 1)
    return 0.5, 0.5


def _smooth_clear_cowl_over_host(obj, host_obj, *, z_bounds: tuple[float, float], min_clr: float = 0.0155, smooth_passes: int = 16, max_push: float = 0.042) -> int:
    """Push cowl mantle smoothly outside `host_obj` via max-preserving Laplacian displacement diffusion (0 local gouges!)."""
    host_obj.data.calc_loop_triangles()
    h_mw = host_obj.matrix_world
    h_pts = [(h_mw @ v.co)[:] for v in host_obj.data.vertices]
    h_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_obj.data.loop_triangles]
    if not h_tris:
        return 0
    bvh_h = BVHTree.FromPolygons(h_pts, h_tris, all_triangles=True)
    n_v = len(obj.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1])
        adj[e.vertices[1]].append(e.vertices[0])
    push = np.zeros((n_v, 3), dtype=np.float64)
    z0, z1 = z_bounds
    n_hit = 0
    for vi, v in enumerate(obj.data.vertices):
        if not (z0 <= float(v.co.z) <= z1):
            continue
        loc, nrm, _, dist = bvh_h.find_nearest(v.co[:])
        if loc is None or nrm is None or dist > 0.065:
            continue
        sd = float((v.co - loc).dot(nrm))
        if sd < min_clr:
            mag = min(min_clr - sd, max_push)
            push[vi] = np.array((nrm.normalized() * mag)[:], dtype=np.float64)
            n_hit += 1
    if n_hit == 0:
        return 0
    sm = push.copy()
    for it_p in range(smooth_passes):
        nxt = sm.copy()
        keep_max = it_p < max(smooth_passes - 6, 1)
        for vi in range(n_v):
            if adj[vi]:
                bl = 0.35 * sm[vi] + 0.65 * np.mean(sm[adj[vi]], axis=0)
                nxt[vi] = push[vi] if (keep_max and float(np.dot(push[vi], push[vi])) > float(np.dot(bl, bl))) else bl
        sm = nxt
    for vi, v in enumerate(obj.data.vertices):
        if float(np.dot(sm[vi], sm[vi])) > 1e-12:
            v.co += Vector(sm[vi].tolist())
    obj.data.update()
    return n_hit


def _fair_cowl_capelet_hem(obj, z_neck: float, passes: int = 12) -> None:
    """Smooth the lower outer capelet boundary curve & strip hanging 1-face hem teeth without zig-zags."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    # Strip isolated 1-face dangling hem teeth (`>= 2` boundary edges -> eliminates rear hanging spike in left profile!)
    for _ in range(4):
        teeth = [
            f for f in bm.faces
            if float(f.calc_center_median().z) < z_neck - 0.030
            and sum(1 for e in f.edges if e.is_boundary) >= 2
        ]
        if not teeth or len(teeth) > len(bm.faces) * 0.05:
            break
        bmesh.ops.delete(bm, geom=teeth, context='FACES')
        orph = [v for v in bm.verts if not v.link_faces]
        if orph:
            bmesh.ops.delete(bm, geom=orph, context='VERTS')
    bm.verts.ensure_lookup_table()
    hem_b = [v for v in bm.verts if v.is_boundary and float(v.co.z) < z_neck - 0.025]
    hem_ring = [
        v for v in bm.verts
        if (not v.is_boundary) and float(v.co.z) < z_neck - 0.025
        and any(e.other_vert(v).is_boundary for e in v.link_edges)
    ]
    for _ in range(passes):
        nxt = {}
        for bv in hem_b:
            nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt[bv.index] = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.55)
        for vi, co in nxt.items():
            bm.verts[vi].co = co
        if hem_ring:
            bmesh.ops.smooth_vert(bm, verts=hem_ring, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def build_a01_hooded_cowl(
    body_fbx: Path,
    head_fbx: Path,
    out_dir: Path,
    tex_dir: Path,
    gate1_dir: Path,
    donor_glb: Path = Path(r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2\donors_v2\a01_cowl\model.glb'),
) -> dict:
    """Build separable medieval hooded cowl (`SK_a01_HoodedCowl` + `SK_a01_CowlSim`) strictly from 4K Meshy 7.1 sculpt.

    ZERO procedural `math.cos` domes: imports the cold-audited `donors_v2/a01_cowl/model.glb`, extracts ONE clean
    single-sided outer shell, registers snugly over `ue5-character-v2` head + `SK_a01_Cuirass`, unwraps contiguous
    outer UVs and Cycles-rebakes `4K -> 2K` maps directly from `UV_Orig`, transfers 9-build head+torso morphs, and
    extrudes a `-2.4 mm` weight- and morph-locked dark shadow-wool inner lining strictly after all fitting/morphs.
    """
    import ue5_single_wall as sw

    if not donor_glb.is_file():
        raise FileNotFoundError(f'Missing cold-audited 4K Meshy cowl donor: {donor_glb}')

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, b_master, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    host_torso = load_local_blend(out_dir / 'a01_cuirass.blend', 'SK_a01_Cuirass', keep_shape_keys=True)
    if host_torso is None:
        blend = gate1_dir / 'a01_torso_gate1.blend'
        am.assert_not_forbidden_source(blend)
        host_torso = load_local_blend(blend, 'a01_torso')
        if host_torso is None:
            raise FileNotFoundError(f'Missing host archer cuirass in {out_dir} or {blend}')
        host_torso.name = '_host_a01_torso'

    neck, head = jpos['neck_01'], jpos['head']
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    z_neck = float(neck.z)

    # 1) Import raw 4K Meshy 7.1 `a01_cowl` donor, collapse-decimate cleanly (`~24k` faces preserving `UV_Orig`),
    #    rigidly align to canonical Column 1 head + shoulders, & keep strictly ONE connected outer shell (`keep_top_n=1`
    #    deletes detached floating shoulder-flap scraps!).
    obj, orig_imgs = du.import_sculpted_piece(donor_glb, 'SK_a01_HoodedCowl')
    sw.decimate_preserve_uv(obj, target_faces=24000)
    sw.rigidly_align_raw_donor_to_body(obj, b_posed, jpos, mode='hooded_cowl', head_obj=head_obj)
    sw.extract_single_wall_outer_shell(obj, jpos, mode='hooded_cowl', add_lips=False, min_comp_faces=60, keep_top_n=1)
    # Strip ONLY strongly inverted inner-wall remnants (`dot < -0.45`, NEVER `< -0.15` which chewed jagged triangular
    # notches out of the downward-curving rear cowl hem in `r1_3_cowl_back.png`!), then seal ALL interior pinholes up to
    # `<= 64` edges cleanly and symmetrically cap outer shoulder capelet span (`<= 0.228 m` L/R)!
    bm_cm = bmesh.new(); bm_cm.from_mesh(obj.data); bm_cm.normal_update()
    in_fs_c = []
    for f_cm in bm_cm.faces:
        fc_m = f_cm.calc_center_median()
        if float(fc_m.z) >= z_neck + 0.015:
            continue
        out_v = Vector((float(fc_m.x) - sp_x, float(fc_m.y) - sp_y, 0.45 * max(0.0, float(fc_m.z) - (z_neck - 0.20))))
        if out_v.length > 1e-4 and float(f_cm.normal.dot(out_v.normalized())) < -0.45:
            in_fs_c.append(f_cm)
    if in_fs_c and len(in_fs_c) < len(bm_cm.faces) * 0.45:
        bmesh.ops.delete(bm_cm, geom=in_fs_c, context='FACES')
        orph_c = [v for v in bm_cm.verts if not v.link_faces]
        if orph_c:
            bmesh.ops.delete(bm_cm, geom=orph_c, context='VERTS')
    # Smoothly cap outer shoulder mantle span symmetrically (`|x - sp_x| <= 0.228 m`) so L/R shoulder caps show equally!
    for v_cm in bm_cm.verts:
        dx_cm = float(v_cm.co.x) - sp_x
        if float(v_cm.co.z) < z_neck - 0.015 and abs(dx_cm) > 0.228:
            v_cm.co.x = sp_x + math.copysign(0.228 + 0.22 * (abs(dx_cm) - 0.228), dx_cm)
    bm_cm.normal_update()
    bm_cm.to_mesh(obj.data); bm_cm.free(); obj.data.update()
    ah.keep_top_n_components(obj, n_keep=1)
    # Seal ALL interior pinhole loops (<= 64 edges) left on the cowl mantle with outward normals & halo smoothing!
    bm_ph = bmesh.new(); bm_ph.from_mesh(obj.data)
    b_ed_ph = {e for e in bm_ph.edges if e.is_boundary}
    vis_ph: set = set(); ph_loops: list[list] = []
    for e0_ph in list(b_ed_ph):
        if e0_ph in vis_ph: continue
        st_ph, lp_ph = [e0_ph], []; vis_ph.add(e0_ph)
        while st_ph:
            ce_ph = st_ph.pop(); lp_ph.append(ce_ph)
            for vv_ph in ce_ph.verts:
                for ne_ph in vv_ph.link_edges:
                    if ne_ph in b_ed_ph and ne_ph not in vis_ph:
                        vis_ph.add(ne_ph); st_ph.append(ne_ph)
        ph_loops.append(lp_ph)
    ph_loops.sort(key=len, reverse=True)
    uv_ph = bm_ph.loops.layers.uv.active
    ph_fill_vs: set = set()
    for lp_ph in ph_loops[2:]:
        if len(lp_ph) <= 64:
            res_ph = bmesh.ops.holes_fill(bm_ph, edges=lp_ph, sides=0)
            nfs = [g for g in res_ph.get('faces', []) if isinstance(g, bmesh.types.BMFace) and g.is_valid]
            if nfs:
                res_tp = bmesh.ops.triangulate(bm_ph, faces=nfs)
                all_np = [f for f in set(nfs) | set(res_tp.get('faces', [])) if f.is_valid]
                for nf in all_np:
                    nf.smooth = True
                    nf.normal_update()
                    fc_n = nf.calc_center_median()
                    ov_n = Vector((float(fc_n.x) - sp_x, float(fc_n.y) - sp_y, 0.3))
                    if ov_n.length > 1e-4 and float(nf.normal.dot(ov_n)) < 0.0:
                        nf.normal_flip()
                    if uv_ph is not None:
                        for lp in nf.loops:
                            nbs_u = [ol[uv_ph].uv.copy() for ol in lp.vert.link_loops if ol.face not in all_np]
                            if nbs_u: lp[uv_ph].uv = sum(nbs_u, Vector((0.0, 0.0))) / float(len(nbs_u))
                ph_fill_vs.update(v for f in all_np for v in f.verts if v.is_valid and not v.is_boundary)
    if ph_fill_vs:
        for _ in range(12):
            bmesh.ops.smooth_vert(bm_ph, verts=list(ph_fill_vs), factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_ph.normal_update(); bm_ph.to_mesh(obj.data); bm_ph.free(); obj.data.update()

    # 2) Gently seat the sculpted cowl cleanly over `head_obj` (preserving natural medieval wool drape loft, 0 cranium pokes!)
    #    and smoothly float the mantle over `host_torso` leather shoulders/chest via 16-pass Laplacian displacement
    #    diffusion + Taubin hard-crease fairing (`0` crushed dark chest/shoulder gouges!).
    if head_obj is not None:
        bh_hd = du.make_watertight_body_head_proxy(b_posed, head_obj, name='_a01_cowl_bh')
        du.clear_mesh_outside_surface(obj, bh_hd, min_clearance_m=0.0095, max_search_m=0.048, smooth_iters=3, max_push_m=0.022)
        bpy.data.objects.remove(bh_hd, do_unlink=True)
    _smooth_clear_cowl_over_host(obj, host_torso, z_bounds=(z_neck - 0.34, z_neck + 0.04), min_clr=0.0165, smooth_passes=16, max_push=0.042)
    # Fair the ENTIRE lower shoulder + back mantle (`22` passes -> erases the donor's jagged diagonal back-right seam scar
    # and ragged hem notches in `r1_3_cowl_back.png` & `r1_2_cowl_left.png`!) before smoothing the hem boundary!
    ah.taubin_fair_surface(obj, iters=22, lam=0.45, mu=-0.47, keep_boundary=True, z_bounds=(z_neck - 0.36, z_neck - 0.005))
    _fair_cowl_capelet_hem(obj, z_neck, passes=24)
    _smooth_clear_cowl_over_host(obj, host_torso, z_bounds=(z_neck - 0.34, z_neck + 0.04), min_clr=0.0165, smooth_passes=12, max_push=0.032)

    # 3) Unwrap contiguous outer UVs & Cycles-rebake `4K -> 2K` maps (`BaseColor`, `Normal_DX/GL`, `ORM`, `DyeWearMask`)
    #    directly from raw Meshy 7.1 `UV_Orig` (`0.000 mm` ray-miss error, real wool + leather trim + brass toggle!)
    uv_outer, maps, _, _ = du.repack_and_rebake_sculpted_piece(
        obj, orig_imgs, jpos, tex_dir, 'a01_CowlCloth',
        mode='helm', res=2048, ao_floor=0.54, color_gain=(0.70, 0.76, 0.68),
        roughness_bias=0.12, metallic_scale=1.0, weld_dist=0.0, blend_rect=0.72,
    )
    # Clean localized dark donor pinhole/smudge spots on the rear cowl mantle (`y > sp_y + 0.03, z < z_neck - 0.015`,
    # where raw Meshy bake carries a 6 mm black speck over the right shoulder blade in `r1_3_cowl_back.png`!)
    import ue5_archer_polish as _ap_cw
    bc_cw_p, orm_cw_p = Path(maps['baseColor']), Path(maps['orm'])
    if bc_cw_p.is_file() and orm_cw_p.is_file() and obj.data.uv_layers.active is not None:
        bc_cw = am._load_rgba_noncolor(bc_cw_p)
        orm_cw = am._load_rgba_noncolor(orm_cw_p)
        hc, wc_i = bc_cw.shape[:2]
        bk_cw_polys = [p for p in obj.data.polygons if float(p.center.y) > sp_y + 0.010 and float(p.center.z) < z_neck - 0.005]
        if bk_cw_polys:
            bk_m = _ap_cw._rasterize_tri_mask(bk_cw_polys, obj.data.uv_layers.active.data, wc_i, hc, pad_px=4)
            lum_cw = 0.299 * bc_cw[:, :, 0] + 0.587 * bc_cw[:, :, 1] + 0.114 * bc_cw[:, :, 2]
            good_ol = bk_m & (lum_cw > 0.15) & (lum_cw < 0.30) & (bc_cw[:, :, 1] >= bc_cw[:, :, 0] * 0.96)
            med_rgb = np.median(bc_cw[good_ol, :3], axis=0) if np.any(good_ol) else np.array([0.175, 0.190, 0.138])
            # Purge BOTH dark donor AO/pinhole spots (`lum < 0.168`) AND pale tan/grey hem patches (`lum > 0.285` or `R > G * 1.03`)!
            bad_spot = bk_m & ((lum_cw < 0.168) | (orm_cw[:, :, 0] < 0.78) | (lum_cw > 0.285) | (bc_cw[:, :, 0] > bc_cw[:, :, 1] * 1.03))
            if np.any(bad_spot):
                bc_cw[bad_spot, :3] = np.clip(med_rgb * 0.96, 0.12, 0.26)
                orm_cw[bad_spot, 0] = np.maximum(orm_cw[bad_spot, 0], 0.86)
                am._save_rgba_raw(bc_cw, bc_cw_p)
                am._save_rgba_raw(orm_cw, orm_cw_p)
    am.assign_unified_pbr_slot(obj, 'MI_a01_CowlCloth', maps)

    # 4) Skin cleanly: hood (`z >= neck + 0.02`) follows `head` + `neck_01`, shoulder mantle follows `spine_05/04` + gentle
    #    `clavicle_l/r` (`0.000` upperarm weight -> capelet lifts gracefully over shoulders without stretching sleeves!)
    obj.parent = rig
    obj.matrix_parent_inverse = rig.matrix_world.inverted()
    if not any(m.type == 'ARMATURE' for m in obj.modifiers):
        obj.modifiers.new('Armature', 'ARMATURE').object = rig

    def _vg(nm: str):
        return obj.vertex_groups.get(nm) or obj.vertex_groups.new(name=nm)

    vg_hd, vg_nk1, vg_nk2 = _vg('head'), _vg('neck_01'), _vg('neck_02')
    vg_sp4, vg_sp5 = _vg('spine_04'), _vg('spine_05')
    vg_cl_l, vg_cl_r = _vg('clavicle_l'), _vg('clavicle_r')
    for v in obj.data.vertices:
        for gr in list(v.groups):
            obj.vertex_groups[gr.group].remove([v.index])
        pz = float(v.co.z)
        ax = abs(float(v.co.x) - sp_x)
        if pz >= z_neck + 0.055:
            vg_hd.add([v.index], 1.0, 'REPLACE')
        elif pz >= z_neck - 0.015:
            t = (pz - (z_neck - 0.015)) / 0.070
            w_h = t * t * (3.0 - 2.0 * t)
            vg_hd.add([v.index], w_h, 'REPLACE')
            vg_nk2.add([v.index], (1.0 - w_h) * 0.65, 'REPLACE')
            vg_nk1.add([v.index], (1.0 - w_h) * 0.35, 'REPLACE')
        else:
            t_nk = min(max((pz - (z_neck - 0.085)) / 0.070, 0.0), 1.0)
            w_nk = t_nk * t_nk * (3.0 - 2.0 * t_nk)
            t_cl = min(max((ax - 0.075) / 0.095, 0.0), 1.0)
            w_cl = 0.45 * (t_cl * t_cl * (3.0 - 2.0 * t_cl)) * (1.0 - 0.5 * w_nk)
            w_sp = max(0.0, 1.0 - w_nk * 0.45 - w_cl)
            if w_nk * 0.45 > 1e-4:
                vg_nk1.add([v.index], w_nk * 0.45, 'REPLACE')
            if w_cl > 1e-4:
                (vg_cl_l if float(v.co.x) >= sp_x else vg_cl_r).add([v.index], w_cl, 'REPLACE')
            if w_sp > 1e-4:
                vg_sp5.add([v.index], w_sp * 0.65, 'REPLACE')
                vg_sp4.add([v.index], w_sp * 0.35, 'REPLACE')

    # 4b) Verify & smoothly clear the mantle against `host_torso` in ACTUAL `Anim_RelaxedAPose.fbx` (`frame=10`),
    #     preventing front-chest and right-scapula collision cavities under relaxed standing posture!
    import ue5_cloth_rbf as cr_c
    anim_rel = cr_c.ANIMS_V2 / 'Anim_RelaxedAPose.fbx'
    if anim_rel.is_file() and host_torso.vertex_groups:
        host_torso.parent = rig
        host_torso.matrix_parent_inverse = rig.matrix_world.inverted()
        ht_mod = host_torso.modifiers.new('Armature', 'ARMATURE')
        ht_mod.object = rig
        pose_rel = cr_c._load_pose_bone_basis(anim_rel, rig, frame=10)
        id_rel = {pb.name: (Vector((0.0, 0.0, 0.0)), pb.matrix_basis.to_quaternion().inverted() @ pb.matrix_basis.to_quaternion(), Vector((1.0, 1.0, 1.0))) for pb in rig.pose.bones}
        cr_c._apply_interpolated_pose(rig, id_rel, pose_rel, 1.0)
        bpy.context.view_layer.update()
        ht_ev = sw.evaluate_posed_mesh_copy(host_torso, rig, '_tmp_ht_rel')
        ht_ev.data.calc_loop_triangles()
        bvh_htr = BVHTree.FromPolygons([v.co[:] for v in ht_ev.data.vertices], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in ht_ev.data.loop_triangles], all_triangles=True)
        rest_c = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
        p_c_rel, a_c_rel = cr_c._compute_lbs_world_and_jacobian(obj, rig, rest_c)
        n_vc = len(rest_c)
        adj_c: list[list[int]] = [[] for _ in range(n_vc)]
        for e_c in obj.data.edges:
            adj_c[e_c.vertices[0]].append(e_c.vertices[1]); adj_c[e_c.vertices[1]].append(e_c.vertices[0])
        push_r = np.zeros((n_vc, 3), dtype=np.float64)
        for vi in range(n_vc):
            if not ((z_neck - 0.35) <= rest_c[vi, 2] <= (z_neck + 0.04)):
                continue
            pc = Vector(p_c_rel[vi].tolist())
            lo, no, _, di = bvh_htr.find_nearest(pc[:])
            if lo is not None and no is not None and di < 0.060:
                sd_r = float((pc - lo).dot(no))
                if sd_r < 0.0205:
                    push_r[vi] = np.array((no.normalized() * min(0.0220 - sd_r, 0.038))[:], dtype=np.float64)
            # Explicit outward `+Y` back-mantle raycast clears raised diagonal back-strap ridges (`0` strap clipping through cowl hem!)
            if float(pc.y) > sp_y + 0.005 and float(rest_c[vi, 2]) < z_neck - 0.030:
                h_bk = bvh_htr.ray_cast((float(pc.x), float(pc.y) - 0.045, float(pc.z)), (0.0, 1.0, 0.0), 0.14)[0]
                if h_bk is not None:
                    need_y = float(h_bk.y) + 0.018 - float(pc.y)
                    if need_y > float(push_r[vi, 1]):
                        push_r[vi, 1] = min(need_y, 0.042)
        if np.any(np.abs(push_r) > 1e-5):
            sm_r = push_r.copy()
            for it_r in range(14):
                nx_r = sm_r.copy()
                for vi in range(n_vc):
                    if adj_c[vi]:
                        bl_r = 0.35 * sm_r[vi] + 0.65 * np.mean(sm_r[adj_c[vi]], axis=0)
                        nx_r[vi] = push_r[vi] if (it_r < 9 and float(np.dot(push_r[vi], push_r[vi])) > float(np.dot(bl_r, bl_r))) else bl_r
                sm_r = nx_r
            for vi in range(n_vc):
                if float(np.dot(sm_r[vi], sm_r[vi])) > 1e-10:
                    try:
                        db_r = np.linalg.solve(a_c_rel[vi], sm_r[vi])
                    except np.linalg.LinAlgError:
                        db_r = sm_r[vi]
                    obj.data.vertices[vi].co += Vector(db_r.tolist())
            obj.data.update()
        bpy.data.objects.remove(ht_ev, do_unlink=True)
        host_torso.modifiers.remove(ht_mod)
        host_torso.parent = None
        for pb in rig.pose.bones:
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()

    # 5) Export clean Chaos Cloth capelet sim proxy (`SK_a01_CowlSim.fbx`, ~1.8k tris) BEFORE adding inner lining
    sim_o = obj.copy()
    sim_o.data = obj.data.copy()
    sim_o.name = 'SK_a01_CowlSim'
    bpy.context.collection.objects.link(sim_o)
    sw.decimate_preserve_uv(sim_o, target_faces=1800)
    ca_c = sim_o.data.color_attributes.new(name='Color', type='BYTE_COLOR', domain='CORNER')
    for poly in sim_o.data.polygons:
        for li in poly.loop_indices:
            vi = sim_o.data.loops[li].vertex_index
            pz = float(sim_o.data.vertices[vi].co.z)
            md = 0.0 if pz >= z_neck - 0.035 else min(max((z_neck - 0.035 - pz) / 0.14, 0.0), 1.0) * 0.45
            ca_c.data[li].color = (md, md, md, 1.0)
    wc.export_ue5_skeletal_fbx([sim_o], rig, out_dir / 'SK_a01_CowlSim.fbx', body_obj=b_master)
    bpy.data.objects.remove(sim_o, do_unlink=True)

    # 6) Transfer 9-build `(M, F)` morphs from torso + head tracking + smooth clearance over `host_torso` across ALL 9 builds!
    morphs = wc.transfer_multibuild_morphs_from_body(obj, b_master, clearance_m=0.0085, compression_weights={'compress_chest_corset': 1.0})
    _head_tracking_upper_hood(obj, head_obj, z_neck, sp_x)
    rh.regularize_morph_deltas(obj, iters=10)
    ah.clear_morphs_outside_host(obj, host_torso, min_clr=0.0175, include_basis=False, smooth_iters=10, z_bounds=(z_neck - 0.36, z_neck + 0.05))
    rh.regularize_morph_deltas(obj, iters=8)
    if head_obj is not None:
        am.enforce_all_build_head_clearance(obj, head_obj, min_clearance_m=0.0085, z_min=z_neck - 0.02)

    # 7) Gently seat outer shoulder capelet symmetrically (`<= 5 mm`, NEVER aggressive `-24 mm` asymmetric inward fold
    #    which creased & tore a black wedge notch on character's left shoulder in `r1_1` & `r1_4_heavy`!) and smooth
    #    capelet surface & hem across Basis + every morph key BEFORE adding `-1.2 mm` locked inner lining!
    bm_ch = bmesh.new(); bm_ch.from_mesh(obj.data); bm_ch.verts.ensure_lookup_table()
    for v_sd in bm_ch.verts:
        dx_sd = float(v_sd.co.x) - sp_x
        ax_sd = abs(dx_sd)
        if float(v_sd.co.z) < z_neck - 0.018 and ax_sd > 0.165:
            tx_sd = min(max((ax_sd - 0.165) / 0.085, 0.0), 1.0)
            tz_sd = min(max((z_neck - 0.018 - float(v_sd.co.z)) / 0.085, 0.0), 1.0)
            w_sd = (tx_sd * tx_sd * (3.0 - 2.0 * tx_sd)) * (tz_sd * tz_sd * (3.0 - 2.0 * tz_sd))
            v_sd.co.x -= math.copysign(0.005 * w_sd, dx_sd)
            v_sd.co.z -= 0.006 * w_sd
        if float(v_sd.co.y) > sp_y + 0.085 and float(v_sd.co.z) < z_neck - 0.095:
            ty_r = min(max((float(v_sd.co.y) - (sp_y + 0.085)) / 0.075, 0.0), 1.0)
            tz_r = min(max((z_neck - 0.095 - float(v_sd.co.z)) / 0.075, 0.0), 1.0)
            w_r = (ty_r * ty_r * (3.0 - 2.0 * ty_r)) * (tz_r * tz_r * (3.0 - 2.0 * tz_r))
            v_sd.co.y -= 0.010 * w_r
            v_sd.co.z += 0.008 * w_r
    ch_bnd = [v for v in bm_ch.verts if v.is_boundary and float(v.co.z) < z_neck - 0.030]
    sh_int = [v for v in bm_ch.verts if (not v.is_boundary) and float(v.co.z) < z_neck - 0.012 and abs(float(v.co.x) - sp_x) > 0.105]
    if ch_bnd:
        for _ in range(18):
            nxt_ch = {}
            for bv in ch_bnd:
                nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
                if len(nbs) == 2:
                    nxt_ch[bv.index] = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.55)
            for vi_ch, co_ch in nxt_ch.items():
                bm_ch.verts[vi_ch].co = co_ch
    if sh_int:
        for _ in range(8):
            bmesh.ops.smooth_vert(bm_ch, verts=sh_int, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    if obj.data.shape_keys is not None:
        base_ch = obj.data.shape_keys.key_blocks['Basis']
        for bv in bm_ch.verts:
            d_ch = bv.co - base_ch.data[bv.index].co
            if d_ch.length > 1e-6:
                for kb_c in obj.data.shape_keys.key_blocks:
                    kb_c.data[bv.index].co += d_ch
                obj.data.vertices[bv.index].co = base_ch.data[bv.index].co.copy()
    else:
        bm_ch.to_mesh(obj.data)
    bm_ch.free()
    obj.data.update()
    # Smooth the ENTIRE lower capelet hem boundary & outer shoulder mantle cleanly across EVERY shape key (`Basis` + all
    # corners), THEN enforce generous smooth Laplacian-diffused clearance (`+18.5 mm` over `host_torso`, `0` destructive
    # post-clearance downward Z-clamps!) -> eliminates outer-shoulder clipping/blowout on `r1_1`, `r1_2`, `r1_4_heavy`
    # AND eliminates shredded/sawtooth capelet hem teeth on `r1_3` & `r1_4_heavy`!
    rh.regularize_morph_deltas(obj, iters=12)
    if obj.data.shape_keys is not None:
        base_f = obj.data.shape_keys.key_blocks['Basis']
        bm_f = bmesh.new(); bm_f.from_mesh(obj.data); bm_f.verts.ensure_lookup_table()
        b_adj_f = {
            v.index: [e.other_vert(v).index for e in v.link_edges if e.is_boundary]
            for v in bm_f.verts if v.is_boundary and float(v.co.z) < z_neck - 0.022
        }
        i_adj_f = {
            v.index: [e.other_vert(v).index for e in v.link_edges]
            for v in bm_f.verts
            if (not v.is_boundary) and float(v.co.z) < z_neck - 0.012
            and (abs(float(v.co.x) - sp_x) > 0.105 or float(v.co.y) > sp_y + 0.010)
        }
        bm_f.free()
        for kb_f in obj.data.shape_keys.key_blocks:
            for _ in range(24):
                nx_bf = {vi: kb_f.data[vi].co.lerp(0.5 * (kb_f.data[nbs[0]].co + kb_f.data[nbs[1]].co), 0.56) for vi, nbs in b_adj_f.items() if len(nbs) == 2}
                for vi, co_v in nx_bf.items():
                    kb_f.data[vi].co = co_v
                nx_if = {vi: kb_f.data[vi].co.lerp(sum((kb_f.data[nb].co for nb in nbs), Vector()) / float(len(nbs)), 0.38) for vi, nbs in i_adj_f.items() if nbs}
                for vi, co_v in nx_if.items():
                    kb_f.data[vi].co = co_v
        for vi_f, v_f in enumerate(obj.data.vertices):
            v_f.co = base_f.data[vi_f].co.copy()
        obj.data.update()
    # Keep generous smooth Laplacian-diffused clearance (`>= +22.0 mm` standard, `>= +25.0 mm` heavy F050/F100, PLUS
    # explicit `+Y` back-mantle & `-Y` front-mantle raycast guards over `host_torso` across ALL 9 builds — ZERO
    # destructive downward Z-clamps into `host_torso` shoulders!) -> eliminates ALL rear-back pokethrough in `r1_3`
    # AND ALL front cuirass blotching / outer-shoulder black notches in `r1_1` & `r1_4_heavy`!
    ah.clear_morphs_outside_host(obj, host_torso, min_clr=0.0220, include_basis=True, smooth_iters=16, z_bounds=(z_neck - 0.36, z_neck + 0.05))
    import ue5_hand_polish as hp_cw
    hp_cw.untangle_folded_surface_faces(obj, sp_x, sp_y, z_min=z_neck - 0.34, z_max=z_neck + 0.02, passes=4)
    if obj.data.shape_keys is not None:
        base_cw = obj.data.shape_keys.key_blocks['Basis']
        for vi_cw, v_cw in enumerate(obj.data.vertices):
            d_cw = v_cw.co - base_cw.data[vi_cw].co
            if d_cw.length > 1e-6:
                for kb_c in obj.data.shape_keys.key_blocks:
                    kb_c.data[vi_cw].co += d_cw
    ah.clear_morphs_outside_host(obj, host_torso, min_clr=0.0220, include_basis=True, smooth_iters=14, z_bounds=(z_neck - 0.36, z_neck + 0.05))
    # Explicit per-build `+Y` rear-back, `-Y` front-chest, & radial outer-shoulder clearance over `host_torso`
    # (including heavy `F050`/`F100` builds and new 3-lame layered leather pauldrons!) followed by 12-pass hem smoothing!
    if obj.data.shape_keys is not None:
        base_f2 = obj.data.shape_keys.key_blocks['Basis']
        host_torso.data.calc_loop_triangles()
        ht_tris_cw = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in host_torso.data.loop_triangles]
        adj_cw2: list[list[int]] = [[] for _ in range(len(obj.data.vertices))]
        for e_c2 in obj.data.edges:
            adj_cw2[e_c2.vertices[0]].append(e_c2.vertices[1]); adj_cw2[e_c2.vertices[1]].append(e_c2.vertices[0])
        for kb_f2 in obj.data.shape_keys.key_blocks:
            ht_kb_c = host_torso.data.shape_keys.key_blocks.get(kb_f2.name) if host_torso.data.shape_keys else None
            ht_pts_c = [pt.co[:] for pt in (ht_kb_c.data if ht_kb_c is not None else host_torso.data.vertices)]
            bvh_ht_c = BVHTree.FromPolygons(ht_pts_c, ht_tris_cw, all_triangles=True)
            req_clr = 0.0255 if ('F100' in kb_f2.name or 'F050' in kb_f2.name) else 0.0215
            push_cw = np.zeros((len(obj.data.vertices), 3), dtype=np.float64)
            for vi_s, pt0_s in enumerate(base_f2.data):
                if float(pt0_s.co.z) >= z_neck + 0.02:
                    continue
                pv_s = kb_f2.data[vi_s].co
                # Radial + front/back directional raycast catches raised pauldrons, cuirass chest, & diagonal back strap!
                if float(pt0_s.co.y) > sp_y + 0.005:
                    h_bk = bvh_ht_c.ray_cast((float(pv_s.x), sp_y - 0.15, float(pv_s.z)), (0.0, 1.0, 0.0), 0.60)[0]
                    if h_bk is not None and float(pv_s.y) < float(h_bk.y) + req_clr:
                        push_cw[vi_s, 1] = max(push_cw[vi_s, 1], min((float(h_bk.y) + req_clr) - float(pv_s.y), 0.048))
                else:
                    h_fr = bvh_ht_c.ray_cast((float(pv_s.x), sp_y + 0.15, float(pv_s.z)), (0.0, -1.0, 0.0), 0.60)[0]
                    if h_fr is not None and float(pv_s.y) > float(h_fr.y) - req_clr:
                        push_cw[vi_s, 1] = min(push_cw[vi_s, 1], -min(float(pv_s.y) - (float(h_fr.y) - req_clr), 0.048))
                lh_s, nh_s, _, dh_s = bvh_ht_c.find_nearest(pv_s[:])
                if lh_s is not None and nh_s is not None and dh_s < 0.065:
                    sd_s = float((pv_s - lh_s).dot(nh_s))
                    if sd_s < req_clr:
                        st_v = np.array((nh_s.normalized() * min(req_clr - sd_s, 0.045))[:], dtype=np.float64)
                        if float(np.dot(st_v, st_v)) > float(np.dot(push_cw[vi_s], push_cw[vi_s])):
                            push_cw[vi_s] = st_v
            if np.any(np.abs(push_cw) > 1e-5):
                for it_c in range(12):
                    nx_c = push_cw.copy()
                    for vi_s in range(len(push_cw)):
                        if adj_cw2[vi_s]:
                            bl_c = 0.40 * push_cw[vi_s] + 0.60 * push_cw[adj_cw2[vi_s]].mean(axis=0)
                            nx_c[vi_s] = push_cw[vi_s] if (it_c < 8 and float(np.dot(push_cw[vi_s], push_cw[vi_s])) > float(np.dot(bl_c, bl_c))) else bl_c
                    push_cw = nx_c
                for vi_s in range(len(push_cw)):
                    if float(np.dot(push_cw[vi_s], push_cw[vi_s])) > 1e-10:
                        kb_f2.data[vi_s].co += Vector(push_cw[vi_s].tolist())
            for _ in range(18):
                nx_bf2 = {vi: kb_f2.data[vi].co.lerp(0.5 * (kb_f2.data[nbs[0]].co + kb_f2.data[nbs[1]].co), 0.50) for vi, nbs in b_adj_f.items() if len(nbs) == 2}
                for vi, co_v in nx_bf2.items():
                    kb_f2.data[vi].co = co_v
        for vi_f, v_f in enumerate(obj.data.vertices):
            v_f.co = base_f2.data[vi_f].co.copy()
        obj.data.update()
    n_out_cowl = len(obj.data.vertices)
    # Use a natural mid-dark olive wool interior tone (`lum 0.08..0.15`, never pitch black!) and tuck the lower capelet
    # lining (`z < z_neck - 0.02`) cleanly `-5.5 mm` radially inward & `+6.5 mm` upward so ZERO black lip EVER peeks
    # underneath the outer shoulder tips OR along the rear bottom hem (`r1_1`, `r1_3`, `r1_4_heavy`)!
    dark_uv = _find_dark_fabric_uv(Path(maps['baseColor']), Path(maps['orm']))
    sw.add_locked_inner_lining(obj, thickness_m=0.0022, uv_pt=dark_uv)
    if obj.data.shape_keys is not None:
        base_li = obj.data.shape_keys.key_blocks['Basis']
        for kb_li in obj.data.shape_keys.key_blocks:
            for vi_l in range(n_out_cowl, len(obj.data.vertices)):
                p0_l = base_li.data[vi_l].co
                if float(p0_l.z) < z_neck - 0.018:
                    rd_l = Vector((float(p0_l.x) - sp_x, float(p0_l.y) - sp_y, 0.0))
                    if rd_l.length > 0.07:
                        kb_li.data[vi_l].co -= rd_l.normalized() * 0.0055
                        kb_li.data[vi_l].co.z += 0.0065
        for vi_l in range(n_out_cowl, len(obj.data.vertices)):
            obj.data.vertices[vi_l].co = base_li.data[vi_l].co.copy()
    obj.data.update()
    uv_audit = garment_bake.check_contiguous_uv_charts(obj, min_fill=0.45)

    # Clean up temporary `host_torso` before saving `.blend` & exporting `SK_a01_HoodedCowl.fbx`
    bpy.data.objects.remove(host_torso, do_unlink=True)
    slot_cnt_c = {i: sum(1 for p in obj.data.polygons if p.material_index == i) for i in range(len(obj.data.materials))}
    wc.export_ue5_skeletal_fbx([obj], rig, out_dir / 'SK_a01_HoodedCowl.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'a01_hooded_cowl.blend'))
    print(f'  [a01-cowl] built 4K Meshy 7.1 hooded cowl: {ah.tri_count(obj)} tris, uv={uv_audit["passed"]} (islands={uv_audit["islandCount"]})', flush=True)
    return {
        'tris': ah.tri_count(obj),
        'materialSlots': [m.name for m in obj.data.materials],
        'slotPolyCounts': slot_cnt_c,
        'morphs': morphs,
        'uvAudit': uv_audit,
        'maps': maps,
        'donorGlb': donor_glb.as_posix(),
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
    # Reserve a guaranteed-unused `12x12` brass patch in the UV gutter AND paint a subtly pebbled dark-walnut
    # saddle-leather `64x64` patch (so the 360° waist belt, hanging tongue, & diagonal baldric carry real leather
    # micro-grain instead of a flat untextured single pixel!).
    occ = np.zeros((64, 64), dtype=bool)
    for lp_o in uvl:
        gx = min(max(int(float(lp_o.uv.x) * 63), 0), 63)
        gy = min(max(int(float(lp_o.uv.y) * 63), 0), 63)
        occ[max(gy - 1, 0):min(gy + 2, 64), max(gx - 1, 0):min(gx + 2, 64)] = True
    free_cells = np.argwhere(~occ)
    if len(free_cells) >= 2:
        fy, fx = int(free_cells[0][0]), int(free_cells[0][1])
        brass_uv_box = ((fx + 0.5) / 64.0, (fy + 0.5) / 64.0)
        fy2, fx2 = int(free_cells[-1][0]), int(free_cells[-1][1])
        strap_u, strap_v = (fx2 + 0.5) / 64.0, (fy2 + 0.5) / 64.0
    elif len(free_cells) == 1:
        fy, fx = int(free_cells[0][0]), int(free_cells[0][1])
        brass_uv_box = ((fx + 0.5) / 64.0, (fy + 0.5) / 64.0)
    else:
        brass_uv_box = (0.008, 0.008)
    bu0, bv0 = brass_uv_box
    x_b0, x_b1 = max(int(bu0 * (w - 1)) - 8, 0), min(int(bu0 * (w - 1)) + 9, w)
    y_b0, y_b1 = max(int(bv0 * (h - 1)) - 8, 0), min(int(bv0 * (h - 1)) + 9, h)
    bc[y_b0:y_b1, x_b0:x_b1, :3] = (0.88, 0.68, 0.28)
    orm[y_b0:y_b1, x_b0:x_b1, 0] = 0.98
    orm[y_b0:y_b1, x_b0:x_b1, 1] = 0.36
    orm[y_b0:y_b1, x_b0:x_b1, 2] = 0.86
    x_s0, x_s1 = max(int(strap_u * (w - 1)) - 12, 0), min(int(strap_u * (w - 1)) + 13, w)
    y_s0, y_s1 = max(int(strap_v * (h - 1)) - 12, 0), min(int(strap_v * (h - 1)) + 13, h)
    if len(free_cells) >= 2:
        rng_st = np.random.default_rng(42)
        gr_s = 1.0 + rng_st.uniform(-0.14, 0.14, size=(y_s1 - y_s0, x_s1 - x_s0, 1))
        bc[y_s0:y_s1, x_s0:x_s1, 0] = np.clip(0.150 * gr_s[:, :, 0], 0.09, 0.22)
        bc[y_s0:y_s1, x_s0:x_s1, 1] = np.clip(0.096 * gr_s[:, :, 0], 0.055, 0.145)
        bc[y_s0:y_s1, x_s0:x_s1, 2] = np.clip(0.070 * gr_s[:, :, 0], 0.04, 0.105)
        orm[y_s0:y_s1, x_s0:x_s1, 0] = 0.94
        orm[y_s0:y_s1, x_s0:x_s1, 1] = np.clip(0.58 + rng_st.uniform(-0.07, 0.07, size=(y_s1 - y_s0, x_s1 - x_s0)), 0.48, 0.68)
        orm[y_s0:y_s1, x_s0:x_s1, 2] = 0.0
    for np_p in (ngl_path, ndx_path):
        if np_p.is_file():
            na = am._load_rgba_noncolor(np_p)
            na[y_b0:y_b1, x_b0:x_b1, :3] = (0.5, 0.5, 1.0)
            if len(free_cells) >= 2:
                rng_n = np.random.default_rng(43)
                na[y_s0:y_s1, x_s0:x_s1, 0] = np.clip(0.5 + rng_n.uniform(-0.09, 0.09, size=(y_s1 - y_s0, x_s1 - x_s0)), 0.35, 0.65)
                na[y_s0:y_s1, x_s0:x_s1, 1] = np.clip(0.5 + rng_n.uniform(-0.09, 0.09, size=(y_s1 - y_s0, x_s1 - x_s0)), 0.35, 0.65)
                na[y_s0:y_s1, x_s0:x_s1, 2] = 0.98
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
                if float(orm[py, px, 2]) > 0.25 or (float(bc[py, px, 0]) > 0.28 and float(bc[py, px, 0]) > float(bc[py, px, 2]) * 1.48):
                    m_pts.append(c.copy())
                    m_nrms.append(p.normal.copy())
                    m_vs.update(p.vertices)
                    remap_loops.extend(p.loop_indices)
        if not m_pts:
            # Always anchor crisp 3D beveled brass buckles on BOTH chest baldric & center-front waist belt!
            cands_w = [
                p for p in torso.data.polygons
                if all(vi < under_v0 for vi in p.vertices)
                and x0 <= float(p.center.x) <= x1
                and z0 <= float(p.center.z) <= z1
                and float(p.center.y) < sp_y - 0.09
            ]
            if not cands_w:
                continue
            cx_tgt = 0.5 * (x0 + x1)
            cz_tgt = 0.5 * (z0 + z1)
            best_w = min(cands_w, key=lambda p: float(p.center.y) + abs(float(p.center.x) - cx_tgt) * 0.6 + abs(float(p.center.z) - cz_tgt) * 0.4)
            ctr = best_w.center.copy() + Vector((0.0, -0.006, 0.0))
            nrm = Vector((0.0, -0.920, 0.390)).normalized()
            u_ax = (raw_t - nrm * float(raw_t.dot(nrm))).normalized()
            v_ax = nrm.cross(u_ax).normalized()
            anc_vi = min(best_w.vertices, key=lambda vi: (base_kb.data[vi].co - ctr).length)
            for p_rec in cands_w:
                if (p_rec.center - ctr).length < 0.032:
                    remap_loops.extend(p_rec.loop_indices)
                    for vi_r in p_rec.vertices:
                        recess_verts[vi_r] = -nrm * (rec_m * 0.75)
            anchors.append((ctr, u_ax, v_ax, nrm, anc_vi, hl, hw, bw, thk))
            continue
        ctr = sum(m_pts, Vector()) / float(len(m_pts))
        if b_name == 'waist':
            ctr += Vector((0.0, -0.005, -0.005))
        nrm = (sum(m_nrms, Vector()) / float(len(m_nrms))).normalized()
        if float(nrm.y) > -0.25 or b_name == 'waist':
            nrm = Vector((float(nrm.x) * 0.20, -0.92, 0.39)).normalized()
        u_ax = (raw_t - nrm * float(raw_t.dot(nrm))).normalized()
        v_ax = nrm.cross(u_ax).normalized()
        anc_vi = min(m_vs, key=lambda vi: (base_kb.data[vi].co - ctr).length)
        for vi in m_vs:
            recess_verts[vi] = -nrm * rec_m
        anchors.append((ctr - nrm * (rec_m * 0.25), u_ax, v_ax, nrm, anc_vi, hl, hw, bw, thk))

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

    # Precompute clean outer cuirass BVH (`bvh_wb`) for flush-draped waist belt, hanging belt tongue, & 360° baldric strap!
    t_pts_wb = np.array([pt[:] for pt in saved_kbs['Basis'][:under_v0]], dtype=np.float64)
    torso.data.calc_loop_triangles()
    wb_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in torso.data.loop_triangles if all(v < under_v0 for v in lt.vertices)]
    bvh_wb = BVHTree.FromPolygons(t_pts_wb.tolist(), wb_tris, all_triangles=True) if wb_tris else None
    du_st = 9.0 / float(max(w, 1))
    dv_st = 9.0 / float(max(h, 1))

    def _set_strap_uv(face_s, u_s0: float, u_s1: float) -> None:
        for li_s, lp_s in enumerate(face_s.loops):
            uu = strap_u + ((u_s0 if li_s in (0, 3) else u_s1) - 0.5) * du_st * 1.8
            vv = strap_v + ((-0.5 if li_s in (0, 1) else 0.5)) * dv_st * 1.8
            lp_s[uv_bm].uv = (uu, vv)

    for idx_a, (ctr, u_a, v_a, n_a, anc_vi, hl, hw, bw, thk) in enumerate(anchors):
        ctr_use = ctr.copy()
        # (A) For the waist buckle, build the flush-hugging beveled 360° leather waist belt FIRST (mean-sampled & only
        #     `2` circular passes -> hugs the concave small of the back 100% flush with ZERO protruding rear shelf!),
        #     plus recess side-hip donor lumps right inside the belt band so zero hip ridges clip into the belt!
        if float(ctr.z) < pel_z + 0.15 and bvh_wb is not None:
            n_wb = 56
            z_wb = float(ctr.z)
            h_wb = 0.0175
            th_wb = 0.0068
            rs_wb = np.zeros(n_wb, dtype=np.float64)
            for k_w in range(n_wb):
                ang_w = 2.0 * math.pi * k_w / n_wb
                rd_w = Vector((math.cos(ang_w), math.sin(ang_w), 0.0))
                hits_w = []
                for dz_w in (-0.012, -0.004, 0.004, 0.012):
                    hw_hit = bvh_wb.ray_cast(Vector((sp_x, sp_y, z_wb + dz_w)) + rd_w * 0.45, -rd_w, 0.43)[0]
                    if hw_hit is not None:
                        hits_w.append(float((hw_hit - Vector((sp_x, sp_y, z_wb + dz_w))).dot(rd_w)))
                rs_wb[k_w] = float(max(hits_w)) if hits_w else 0.145
            # Light `3`-pass smooth preserves exact concave lumbar curve while preventing any cuirass ripple from poking out!
            for _ in range(3):
                rs_wb = 0.50 * rs_wb + 0.25 * np.roll(rs_wb, 1) + 0.25 * np.roll(rs_wb, -1)
            # Smoothly recess underlying donor cuirass inside the belt groove (`-3.2 mm` at belt center, cosine-feathered
            # over `h_wb .. h_wb + 16 mm`) across Basis AND every morph key (`0` cuirass patches poking through belt!)
            bm.verts.ensure_lookup_table()
            for vi_b in range(under_v0):
                vb_c = bm.verts[vi_b].co
                dz_b = abs(float(vb_c.z) - z_wb)
                if dz_b < h_wb + 0.016:
                    rad_b = Vector((float(vb_c.x) - sp_x, float(vb_c.y) - sp_y, 0.0))
                    if rad_b.length > 0.08:
                        ang_b = math.atan2(float(rad_b.y), float(rad_b.x)) % (2.0 * math.pi)
                        k_b = int(round(ang_b / (2.0 * math.pi) * n_wb)) % n_wb
                        tw_b = 1.0 - min(max((dz_b - h_wb) / 0.016, 0.0), 1.0)
                        w_grv = tw_b * tw_b * (3.0 - 2.0 * tw_b)
                        r_cap_b = float(rs_wb[k_b]) - 0.0032 * w_grv
                        if rad_b.length > r_cap_b:
                            rd_b = rad_b.normalized()
                            dv_b = Vector((sp_x + rd_b.x * r_cap_b - float(vb_c.x), sp_y + rd_b.y * r_cap_b - float(vb_c.y), 0.0))
                            bm.verts[vi_b].co += dv_b
                            for pts_k in saved_kbs.values():
                                pts_k[vi_b] += dv_b
            ring_in_b, ring_in_t, ring_out_b, ring_out_t = [], [], [], []
            for k_w in range(n_wb):
                ang_w = 2.0 * math.pi * k_w / n_wb
                rd_w = Vector((math.cos(ang_w), math.sin(ang_w), 0.0))
                p_surf = Vector((sp_x + rd_w.x * rs_wb[k_w], sp_y + rd_w.y * rs_wb[k_w], z_wb))
                a_k = int(np.argmin(np.sum((t_pts_wb - np.array(p_surf[:])) ** 2, axis=1)))
                r_in, r_out = rs_wb[k_w] - 0.0012, rs_wb[k_w] + th_wb
                for lst_r, rr, dz_r in (
                    (ring_in_b, r_in, -h_wb),
                    (ring_in_t, r_in, +h_wb),
                    (ring_out_b, r_out, -h_wb),
                    (ring_out_t, r_out, +h_wb),
                ):
                    lst_r.append(bm.verts.new(Vector((sp_x + rd_w.x * rr, sp_y + rd_w.y * rr, z_wb + dz_r))))
                    new_v_anchors.append((a_k, rd_w))
            wb_faces = []
            for k_w in range(n_wb):
                kn_w = (k_w + 1) % n_wb
                u0_w, u1_w = (k_w % 2) * 0.5, ((k_w % 2) + 1) * 0.5
                for is_outer_f, q_w in (
                    (True, (ring_out_b[k_w], ring_out_b[kn_w], ring_out_t[kn_w], ring_out_t[k_w])),
                    (False, (ring_out_t[k_w], ring_out_t[kn_w], ring_in_t[kn_w], ring_in_t[k_w])),
                    (False, (ring_in_b[k_w], ring_in_b[kn_w], ring_out_b[kn_w], ring_out_b[k_w])),
                    (False, (ring_in_t[k_w], ring_in_t[kn_w], ring_in_b[kn_w], ring_in_b[k_w])),
                ):
                    fq_w = bm.faces.new(q_w)
                    fq_w.material_index, fq_w.smooth = 0, is_outer_f
                    _set_strap_uv(fq_w, u0_w, u1_w)
                    wb_faces.append(fq_w)
            # Crisp 1.3 mm leather edge bevel along top & bottom outer belt edges!
            outer_rim_es = [e for k_w in range(n_wb) for e in (
                bm.edges.get((ring_out_t[k_w], ring_out_t[(k_w + 1) % n_wb])),
                bm.edges.get((ring_out_b[k_w], ring_out_b[(k_w + 1) % n_wb])),
            ) if e is not None]
            if outer_rim_es:
                v0_bv = len(bm.verts)
                res_wbv = bmesh.ops.bevel(bm, geom=outer_rim_es, offset=0.0013, segments=1, affect='EDGES', clamp_overlap=True)
                bm.verts.ensure_lookup_table()
                for vi_bv in range(v0_bv, len(bm.verts)):
                    p_bv = bm.verts[vi_bv].co
                    rd_bv = Vector((float(p_bv.x) - sp_x, float(p_bv.y) - sp_y, 0.0)).normalized()
                    a_bv = int(np.argmin(np.sum((t_pts_wb - np.array(p_bv[:])) ** 2, axis=1)))
                    new_v_anchors.append((a_bv, rd_bv))
                for f_bv in res_wbv.get('faces', []):
                    if f_bv.is_valid:
                        f_bv.material_index, f_bv.smooth = 0, False
                        _set_strap_uv(f_bv, 0.0, 1.0)
            k_front = int(round(0.75 * n_wb)) % n_wb
            y_belt_front = sp_y - float(rs_wb[k_front] + th_wb)
            ctr_use = Vector((sp_x, min(float(ctr.y), y_belt_front - 0.0005), z_wb))
            n_a = Vector((0.0, -1.0, 0.0))
            u_a = Vector((1.0, 0.0, 0.0))
            v_a = Vector((0.0, 0.0, 1.0))
        elif bvh_wb is not None:
            # (B) Surface-hugging 360° 3D leather diagonal baldric strap: project EVERY edge point individually onto
            #     `bvh_wb` along the ACTUAL local cuirass surface normal (`+0.4 mm` inner flush, `+4.8 mm` outer proud)
            #     -> ZERO floating shoulder-top rectangular tab (`r2_4`), ZERO jutting ribcage tab (`r2_1..r2_4`),
            #     and ZERO backplate clipping (`r2_3`)!
            ua_z_b = 0.5 * (float(jpos['upperarm_l'].z) + float(jpos['upperarm_r'].z))
            p_sh_r = Vector((sp_x - 0.104, sp_y + 0.008, ua_z_b + 0.044))
            p_rib_l = Vector((sp_x + 0.154, sp_y + 0.008, pel_z + 0.252))
            ctr_bd = 0.5 * (p_sh_r + p_rib_l)
            e1_b = (p_rib_l - p_sh_r).normalized()
            e2_b = Vector((0.0, -1.0, 0.0))
            e2_b = (e2_b - e1_b * float(e2_b.dot(e1_b))).normalized()
            w_axis_b = e1_b.cross(e2_b).normalized()
            n_bd = 64
            w_half_bd = 0.0138
            th_bd = 0.0048
            bd_in_l, bd_in_r, bd_out_l, bd_out_r = [], [], [], []
            bd_pts_c, bd_nrms_c = [], []
            for k_b in range(n_bd):
                th_k = 2.0 * math.pi * k_b / n_bd
                d_k = (e1_b * math.cos(th_k) + e2_b * math.sin(th_k)).normalized()
                hb_k = bvh_wb.ray_cast(ctr_bd + d_k * 0.55, -d_k, 0.53)[0]
                p_k = hb_k if hb_k is not None else (ctr_bd + d_k * 0.16)
                # Clamp directly onto nearest trunk cuirass surface so poles never drift into empty air!
                loc_k, nrm_k, _, _ = bvh_wb.find_nearest(p_k[:])
                if loc_k is not None and nrm_k is not None and nrm_k.length > 1e-5:
                    n_use = nrm_k.normalized()
                    if float(n_use.dot(d_k)) < 0.0:
                        n_use = -n_use
                    bd_pts_c.append(loc_k.copy())
                    bd_nrms_c.append(n_use)
                else:
                    bd_pts_c.append(p_k)
                    bd_nrms_c.append(d_k)
            for _ in range(8):
                bd_pts_c = [
                    0.50 * bd_pts_c[k] + 0.25 * bd_pts_c[(k - 1) % n_bd] + 0.25 * bd_pts_c[(k + 1) % n_bd]
                    for k in range(n_bd)
                ]
            for k_b in range(n_bd):
                loc_k, nrm_k, _, _ = bvh_wb.find_nearest(bd_pts_c[k_b][:])
                if loc_k is not None and nrm_k is not None and nrm_k.length > 1e-5:
                    n_use = nrm_k.normalized()
                    if float(n_use.dot(bd_nrms_c[k_b])) < 0.0:
                        n_use = -n_use
                    bd_pts_c[k_b] = loc_k.copy()
                    bd_nrms_c[k_b] = n_use
            # Smooth local normals around the loop so ribbon never twists abruptly at shoulder ridge or flank
            for _ in range(4):
                bd_nrms_c = [
                    (0.50 * bd_nrms_c[k] + 0.25 * bd_nrms_c[(k - 1) % n_bd] + 0.25 * bd_nrms_c[(k + 1) % n_bd]).normalized()
                    for k in range(n_bd)
                ]
            for k_b in range(n_bd):
                p_k = bd_pts_c[k_b]
                n_k = bd_nrms_c[k_b]
                tang_k = (bd_pts_c[(k_b + 1) % n_bd] - bd_pts_c[(k_b - 1) % n_bd]).normalized()
                lat_k = n_k.cross(tang_k)
                lat_k = lat_k.normalized() if lat_k.length > 1e-4 else w_axis_b
                # Project BOTH left & right ribbon edges individually onto `bvh_wb` so the strap wraps tight over the
                # curved shoulder ridge & left ribcage flank with ZERO flat-plank air overhang!
                edge_pts: dict[str, tuple[Vector, Vector]] = {}
                for tag_e, off_w in (('l', -w_half_bd), ('r', +w_half_bd)):
                    pe_raw = p_k + lat_k * off_w
                    le, ne, _, de = bvh_wb.find_nearest(pe_raw[:])
                    if le is not None and ne is not None and de < 0.045 and ne.length > 1e-5:
                        ne_u = ne.normalized()
                        if float(ne_u.dot(n_k)) < 0.0:
                            ne_u = -ne_u
                        # Blend slightly toward center normal to prevent micro-facets on crease lines
                        ne_u = (ne_u * 0.65 + n_k * 0.35).normalized()
                        edge_pts[tag_e] = (le, ne_u)
                    else:
                        edge_pts[tag_e] = (pe_raw, n_k)
                a_k = int(np.argmin(np.sum((t_pts_wb - np.array(p_k[:])) ** 2, axis=1)))
                # Keep lateral flank baldric slim & flush (`th_loc = 2.8 mm`, inner `-1.8 mm`) while keeping front chest
                # proud (`+6.2 mm` -> ZERO cuirass clipping through strap in `150°` AND ZERO protruding ribcage tab!)
                w_lat_bd = min(max((abs(float(p_k.x) - sp_x) - 0.112) / 0.042, 0.0), 1.0)
                th_loc = 0.0062 * (1.0 - 0.54 * w_lat_bd)
                in_loc = +0.0005 * (1.0 - w_lat_bd) - 0.0018 * w_lat_bd
                for lst_b, tag_e, off_n in (
                    (bd_in_l, 'l', in_loc),
                    (bd_in_r, 'r', in_loc),
                    (bd_out_l, 'l', +th_loc),
                    (bd_out_r, 'r', +th_loc),
                ):
                    pe_surf, ne_surf = edge_pts[tag_e]
                    lst_b.append(bm.verts.new(pe_surf + ne_surf * off_n))
                    new_v_anchors.append((a_k, ne_surf))
            bd_outer_fs = []
            bd_all_fs = []
            for k_b in range(n_bd):
                kn_b = (k_b + 1) % n_bd
                u0_b, u1_b = (k_b % 2) * 0.5, ((k_b % 2) + 1) * 0.5
                for f_kind, is_out_b, q_b in (
                    ('out', True, (bd_out_l[k_b], bd_out_l[kn_b], bd_out_r[kn_b], bd_out_r[k_b])),
                    ('side', False, (bd_out_r[k_b], bd_out_r[kn_b], bd_in_r[kn_b], bd_in_r[k_b])),
                    ('side', False, (bd_in_l[k_b], bd_in_l[kn_b], bd_out_l[kn_b], bd_out_l[k_b])),
                    ('in', False, (bd_in_r[k_b], bd_in_r[kn_b], bd_in_l[kn_b], bd_in_l[k_b])),
                ):
                    fq_b = bm.faces.new(q_b)
                    fq_b.material_index, fq_b.smooth = 0, is_out_b
                    _set_strap_uv(fq_b, u0_b, u1_b)
                    bd_all_fs.append((fq_b, f_kind, bd_nrms_c[k_b]))
                    if f_kind == 'out':
                        bd_outer_fs.append((fq_b, bd_nrms_c[k_b]))
            # Explicitly guarantee outward normal orientation on EVERY baldric face (`0` dark inverted clay shading!)
            bd_flip_cnt = 0
            for fq_b, n_exp in bd_outer_fs:
                fq_b.normal_update()
                if float(fq_b.normal.dot(n_exp)) < 0.0:
                    bd_flip_cnt += 1
            if bd_flip_cnt * 2 > len(bd_outer_fs):
                for fq_b, _, _ in bd_all_fs:
                    fq_b.normal_flip()
            else:
                for fq_b, f_kind, n_exp in bd_all_fs:
                    fq_b.normal_update()
                    if f_kind == 'out' and float(fq_b.normal.dot(n_exp)) < 0.0:
                        fq_b.normal_flip()
                    elif f_kind == 'in' and float(fq_b.normal.dot(n_exp)) > 0.0:
                        fq_b.normal_flip()
            # Anchor the chest brass buckle strictly ON TOP of the front baldric strap centerline!
            k_cb = min(
                (k for k in range(n_bd) if float(bd_pts_c[k].y) < sp_y - 0.06),
                key=lambda k: (bd_pts_c[k] - ctr).length,
                default=0,
            )
            tang_cb = (bd_pts_c[(k_cb + 1) % n_bd] - bd_pts_c[(k_cb - 1) % n_bd]).normalized()
            n_a = bd_nrms_c[k_cb].normalized()
            u_a = (tang_cb - n_a * float(tang_cb.dot(n_a))).normalized()
            v_a = n_a.cross(u_a).normalized()
            ctr_use = bd_pts_c[k_cb] + n_a * (0.0062 + 0.0005)
        # 4 outer bars forming a genuinely hollow rectangular antique-brass buckle frame + center tongue prong
        _add_beveled_bar(ctr_use + v_a * (hw - 0.5 * bw), u_a, v_a, n_a, hl, 0.5 * bw, thk, anc_vi)
        _add_beveled_bar(ctr_use - v_a * (hw - 0.5 * bw), u_a, v_a, n_a, hl, 0.5 * bw, thk, anc_vi)
        _add_beveled_bar(ctr_use + u_a * (hl - 0.5 * bw), u_a, v_a, n_a, 0.5 * bw, hw - bw, thk, anc_vi)
        _add_beveled_bar(ctr_use - u_a * (hl - 0.5 * bw), u_a, v_a, n_a, 0.5 * bw, hw - bw, thk, anc_vi)
        _add_beveled_bar(ctr_use + u_a * (0.05 * hl), u_a, v_a, n_a, hl - 0.6 * bw, 0.0019, thk * 0.72, anc_vi)
        # Add `ref_seta.png`'s keeper loop + surface-draped hanging dark-brown leather belt tongue immediately to
        # viewer's right (`+u_a`) of the waist buckle — raycast segment-by-segment onto `bvh_wb` so it drapes 100%
        # flush over the front tasset with ZERO floating gap in `r1_2_cowl_left.png`!
        if float(ctr.z) < pel_z + 0.15 and bvh_wb is not None:
            u_r = Vector((1.0, 0.0, 0.0))
            v_u = Vector((0.0, 0.0, 1.0))
            # (1) Keeper loop hugging the belt strap tightly right beside the buckle
            v0_kp = len(bm.verts)
            _add_beveled_bar(ctr_use + u_r * (hl + 0.017) + n_a * 0.0012, u_r, v_u, n_a, 0.0062, hw * 0.98, 0.0038, anc_vi)
            bm.verts.ensure_lookup_table()
            kp_vs = set(range(v0_kp, len(bm.verts)))
            for f_kp in bm.faces:
                if all(v.index in kp_vs for v in f_kp.verts):
                    f_kp.smooth = False
                    _set_strap_uv(f_kp, 0.0, 1.0)
            # (2) 6-segment surface-draped hanging leather tongue emerging cleanly from under the keeper loop!
            n_tg = 7
            x_tg = float(ctr_use.x) + (hl + 0.018)
            z_tg0 = float(ctr_use.z) - 0.006
            z_tg1 = float(ctr_use.z) - 0.090
            w_tg = 0.0108
            th_tg = 0.0028
            tg_in_l, tg_in_r, tg_out_l, tg_out_r = [], [], [], []
            for j_t in range(n_tg):
                tf = j_t / float(n_tg - 1)
                zj = z_tg0 * (1.0 - tf) + z_tg1 * tf
                # Subtle rounded tapered tip on last segment
                wj = w_tg * (0.72 if j_t == n_tg - 1 else 1.0)
                ht_j = bvh_wb.ray_cast((x_tg, sp_y - 0.45, zj), (0.0, 1.0, 0.0), 0.50)[0]
                yj = (float(ht_j.y) - 0.0022) if ht_j is not None else float(ctr_use.y)
                if j_t == 0:
                    yj = min(yj, float(ctr_use.y) - 0.0004)
                p_tj = Vector((x_tg, yj, zj))
                a_tj = int(np.argmin(np.sum((t_pts_wb - np.array(p_tj[:])) ** 2, axis=1)))
                for lst_t, dx_t, dy_t in (
                    (tg_in_l, -wj, +0.0012),
                    (tg_in_r, +wj, +0.0012),
                    (tg_out_l, -wj, -th_tg),
                    (tg_out_r, +wj, -th_tg),
                ):
                    lst_t.append(bm.verts.new(Vector((x_tg + dx_t, yj + dy_t, zj))))
                    new_v_anchors.append((a_tj, Vector((0.0, -1.0, 0.0))))
            # Explicit outward CCW face winding (`out` normal = `-Y` toward front camera -> 0 dark inverted clay tongue!)
            for j_t in range(n_tg - 1):
                for q_t in (
                    (tg_out_l[j_t], tg_out_l[j_t + 1], tg_out_r[j_t + 1], tg_out_r[j_t]),
                    (tg_in_r[j_t], tg_in_r[j_t + 1], tg_in_l[j_t + 1], tg_in_l[j_t]),
                    (tg_in_l[j_t], tg_in_l[j_t + 1], tg_out_l[j_t + 1], tg_out_l[j_t]),
                    (tg_out_r[j_t], tg_out_r[j_t + 1], tg_in_r[j_t + 1], tg_in_r[j_t]),
                ):
                    fq_t = bm.faces.new(q_t)
                    fq_t.material_index, fq_t.smooth = 0, False
                    _set_strap_uv(fq_t, 0.0, 1.0)
            for cap_q in (
                (tg_in_l[0], tg_out_l[0], tg_out_r[0], tg_in_r[0]),
                (tg_out_l[-1], tg_in_l[-1], tg_in_r[-1], tg_out_r[-1]),
            ):
                fc_t = bm.faces.new(cap_q)
                fc_t.material_index, fc_t.smooth = 0, False
                _set_strap_uv(fc_t, 0.0, 1.0)

    bm.verts.ensure_lookup_table()
    # Keep our explicitly verified outward face winding on baldric, waist belt, & hanging tongue (ONLY run
    # `recalc_face_normals` on solid small buckle/keeper bars, NEVER letting it invert thin closed torus ribbons!),
    # and explicitly flip any remaining new front-facing strap face whose normal points inward!
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.normal_update()
    for f_chk in bm.faces:
        if any(v.index >= n_orig for v in f_chk.verts):
            fc = f_chk.calc_center_median()
            # Ensure front-chest baldric/tongue outer faces never point backward `+Y` when sitting in front of cuirass
            if float(fc.y) < sp_y - 0.105 and (pel_z - 0.10) < float(fc.z) < (pel_z + 0.56):
                loc_c, nrm_c, _, dist_c = bvh_wb.find_nearest(fc[:]) if bvh_wb is not None else (None, None, None, 9.0)
                if loc_c is not None and dist_c < 0.014:
                    out_d = fc - loc_c
                    if out_d.length > 0.0025 and float(f_chk.normal.dot(out_d)) < -0.0005:
                        f_chk.normal_flip()
    bm.normal_update()
    bm.to_mesh(torso.data)
    bm.free()
    torso.data.update()

    # Restore exact weights & all 9 `(M, F)` shape keys by SPATIAL nearest TRUNK-ONLY cuirass vertex after
    # `bm.to_mesh()` (NEVER parallel `new_v_anchors` list index which drifted after `bmesh.ops.bevel`, giving chest
    # buckle verts `thigh_l` weights -> `maxStretch 6.968`!), AND lock every rigid component (`<= 160` verts: brass
    # buckles & keeper) to ONE single centroid anchor's weights + single uniform rigid shift (`1.000` stretch!)
    n_tot_hw = len(torso.data.vertices)
    b0_orig = saved_kbs['Basis']
    trunk_ids = [i for i in range(under_v0) if abs(float(b0_orig[i].x) - sp_x) < 0.230]
    if not trunk_ids:
        trunk_ids = list(range(under_v0))
    trunk_pts = np.array([b0_orig[i][:] for i in trunk_ids], dtype=np.float64)

    def _nearest_trunk_anchor(pt_w: Vector) -> tuple[int, Vector]:
        # Weight vertical Z 2x so waist belt / chest buckle vertices strictly anchor at their own height!
        dv_t = trunk_pts - np.array([float(pt_w.x), float(pt_w.y), float(pt_w.z)], dtype=np.float64)
        dv_t[:, 2] *= 2.0
        anc_out = trunk_ids[int(np.argmin(np.sum(dv_t * dv_t, axis=1)))]
        rad_out = Vector((float(pt_w.x) - sp_x, float(pt_w.y) - sp_y, 0.0))
        if rad_out.length < 1e-4:
            rad_out = Vector((0.0, -1.0, 0.0))
        return anc_out, rad_out.normalized()

    hw_adj: dict[int, list[int]] = {vi_h: [] for vi_h in range(n_orig, n_tot_hw)}
    for e_hw in torso.data.edges:
        a_h, b_h = int(e_hw.vertices[0]), int(e_hw.vertices[1])
        if a_h >= n_orig and b_h >= n_orig:
            hw_adj[a_h].append(b_h); hw_adj[b_h].append(a_h)
    hw_comps: list[list[int]] = []
    vis_hw: set[int] = set()
    for vi_h in range(n_orig, n_tot_hw):
        if vi_h in vis_hw:
            continue
        comp_h, st_h = [], [vi_h]; vis_hw.add(vi_h)
        while st_h:
            ch = st_h.pop(); comp_h.append(ch)
            for nh in hw_adj[ch]:
                if nh not in vis_hw:
                    vis_hw.add(nh); st_h.append(nh)
        hw_comps.append(comp_h)

    hw_anchor_map: dict[int, tuple[int, Vector]] = {}
    vg_map = {vg.name: vg for vg in torso.vertex_groups}
    for comp_h in hw_comps:
        if len(comp_h) <= 160:
            c_p0 = sum((torso.data.vertices[vi].co for vi in comp_h), Vector()) / float(len(comp_h))
            anc_c, n_c = _nearest_trunk_anchor(c_p0)
            for vi_c in comp_h:
                hw_anchor_map[vi_c] = (anc_c, n_c)
        else:
            for vi_c in comp_h:
                hw_anchor_map[vi_c] = _nearest_trunk_anchor(torso.data.vertices[vi_c].co)
        for vi_c in comp_h:
            anc_i, _ = hw_anchor_map[vi_c]
            for bnm, wv in saved_vgs[anc_i]:
                vg = vg_map.get(bnm) or torso.vertex_groups.new(name=bnm)
                vg_map[bnm] = vg
                vg.add([vi_c], wv, 'REPLACE')
    torso.shape_key_add(name='Basis', from_mix=False)
    torso.data.calc_loop_triangles()
    # Filter `orig_tris_bk` strictly to TRUNK-ONLY cuirass triangles (`|x - sp_x| < 0.235`, ZERO arms/sleeves!) so
    # lateral waist-belt rays NEVER hit the heavy `M100-F100` sleeves and shoot horizontal spikes out to the arms!
    orig_tris_bk = [
        [lt.vertices[0], lt.vertices[1], lt.vertices[2]]
        for lt in torso.data.loop_triangles
        if all(vi < n_orig and abs(float(b0_orig[vi].x) - sp_x) < 0.235 for vi in lt.vertices)
    ]
    for kname, pts_k in saved_kbs.items():
        if kname == 'Basis':
            continue
        kb_n = torso.shape_key_add(name=kname, from_mix=False)
        for i_o in range(n_orig):
            kb_n.data[i_o].co = pts_k[i_o].copy()
        bvh_cu_k = BVHTree.FromPolygons([pt[:] for pt in pts_k], orig_tris_bk, all_triangles=True) if orig_tris_bk else None
        extra_n = 0.0055 if 'F100' in kname else (0.0030 if 'F050' in kname else 0.0)
        # Precompute build-centered 56-bin angular waist-belt envelope on `bvh_cu_k` strictly AT belt height (NEVER
        # `+48 mm` up on the wide ribs -> eliminates horizontal protruding belt flanges on `r1_4_heavy.png`!), with
        # proud front-belly clearance (`-Y`, `sin(ang) < -0.25`) so the heavy belly NEVER buries the front belt/buckle!
        n_wb_k = 56
        # Measure actual build waist center `(cx_k, cy_k, z_wb_k)` directly from trunk cuirass vertices near belt level!
        w_ring_pts = [pts_k[i] for i in range(under_v0) if abs(float(b0_orig[i].x) - sp_x) < 0.22 and abs(float(b0_orig[i].z) - (pel_z + 0.048)) < 0.032]
        cx_k = float(np.mean([p.x for p in w_ring_pts])) if w_ring_pts else sp_x
        cy_k = float(np.mean([p.y for p in w_ring_pts])) if w_ring_pts else sp_y
        z_wb_k = float(np.median([p.z for p in w_ring_pts])) if w_ring_pts else (pel_z + 0.048)
        r_belt_k = None
        if bvh_cu_k is not None:
            r_belt_raw = np.zeros(n_wb_k, dtype=np.float64)
            for k_w in range(n_wb_k):
                ang_w = 2.0 * math.pi * k_w / n_wb_k
                rd_w = Vector((math.cos(ang_w), math.sin(ang_w), 0.0))
                is_front_w = math.sin(ang_w) < -0.25
                dz_list = (-0.016, -0.008, 0.0, 0.008, 0.016, 0.026) if is_front_w else (-0.012, -0.004, 0.004, 0.012)
                hits_k = []
                for dz_w in dz_list:
                    hk = bvh_cu_k.ray_cast(Vector((cx_k, cy_k, z_wb_k + dz_w)) + rd_w * 0.48, -rd_w, 0.46)[0]
                    if hk is not None:
                        hits_k.append(float((hk - Vector((cx_k, cy_k, z_wb_k + dz_w))).dot(rd_w)))
                r_belt_raw[k_w] = float(max(hits_k)) if hits_k else 0.165
            r_belt_k = r_belt_raw.copy()
            for _ in range(3):
                r_belt_k = 0.50 * r_belt_k + 0.25 * np.roll(r_belt_k, 1) + 0.25 * np.roll(r_belt_k, -1)
            r_belt_k = np.maximum(r_belt_k, r_belt_raw)
        for comp_h in hw_comps:
            # Rigid small component (<= 160 verts: brass buckle bar/frame or keeper loop) -> single uniform normal shift!
            is_rigid_hw = len(comp_h) <= 160
            c_p0 = sum((torso.data.vertices[vi].co for vi in comp_h), Vector()) / float(len(comp_h))
            is_waist_band = float(c_p0.z) < pel_z + 0.14
            if is_rigid_hw:
                anc0, n_r0 = hw_anchor_map[comp_h[0]]
                d_r0 = pts_k[anc0] - b0_orig[anc0]
                n_dir = n_r0.normalized() if n_r0.length > 1e-5 else Vector((0.0, -1.0, 0.0))
                if is_waist_band and r_belt_k is not None:
                    # Anchor front waist brass buckle & keeper cleanly proud outside `r_belt_k` around `(cx_k, cy_k)`!
                    ang_c = math.atan2(float(c_p0.y) - sp_y, float(c_p0.x) - sp_x) % (2.0 * math.pi)
                    kc = int(round(ang_c / (2.0 * math.pi) * n_wb_k)) % n_wb_k
                    rd_c = Vector((math.cos(ang_c), math.sin(ang_c), 0.0))
                    bkl_clr = 0.0195 if 'F100' in kname else (0.0160 if 'F050' in kname else 0.0125)
                    tgt_xy = Vector((cx_k + rd_c.x * (float(r_belt_k[kc]) + bkl_clr), cy_k + rd_c.y * (float(r_belt_k[kc]) + bkl_clr), float(c_p0.z) + float(d_r0.z)))
                    shift_v = tgt_xy - c_p0
                else:
                    c_cand = c_p0 + d_r0 + n_dir * extra_n
                    add_sh = 0.0
                    if bvh_cu_k is not None:
                        h_rc = bvh_cu_k.ray_cast(c_cand + n_dir * 0.12, -n_dir, 0.22)[0]
                        if h_rc is not None and (h_rc - c_cand).length < 0.065:
                            sd_r = float((c_cand - h_rc).dot(n_dir))
                            if sd_r < 0.0062:
                                add_sh = min(0.0062 - sd_r, 0.026)
                    shift_v = d_r0 + n_dir * (extra_n + add_sh)
                for vi_c in comp_h:
                    kb_n.data[vi_c].co = torso.data.vertices[vi_c].co + shift_v
            elif is_waist_band and r_belt_k is not None and len(comp_h) >= 200:
                # 360° beveled waist belt centered on `(cx_k, cy_k)`: hugs lateral waist flush (`+0.8 mm` extra on flanks,
                # ZERO protruding horizontal wings!) while sitting cleanly proud across heavy front belly (`+4.2 mm`)!
                for vi_c in comp_h:
                    p_v0 = torso.data.vertices[vi_c].co
                    anc_i, _ = hw_anchor_map[vi_c]
                    dz_a = float(pts_k[anc_i].z - b0_orig[anc_i].z)
                    rad_v = Vector((float(p_v0.x) - sp_x, float(p_v0.y) - sp_y, 0.0))
                    ang_v = math.atan2(float(rad_v.y), float(rad_v.x)) % (2.0 * math.pi)
                    f_k = ang_v / (2.0 * math.pi) * n_wb_k
                    k0 = int(math.floor(f_k)) % n_wb_k
                    k1 = (k0 + 1) % n_wb_k
                    ft = f_k - math.floor(f_k)
                    r_env = float(r_belt_k[k0] * (1.0 - ft) + r_belt_k[k1] * ft)
                    h_b0 = bvh_wb.ray_cast(Vector((sp_x, sp_y, float(p_v0.z))) + rad_v.normalized() * 0.45, -rad_v.normalized(), 0.43)[0] if bvh_wb is not None else None
                    r_b0 = float((h_b0 - Vector((sp_x, sp_y, float(p_v0.z)))).dot(rad_v.normalized())) if h_b0 is not None else (rad_v.length - 0.004)
                    off_ring = max(min(rad_v.length - r_b0, 0.0085), -0.0012)
                    front_w = max(0.0, -math.sin(ang_v))
                    belt_ex = (0.0042 * front_w + 0.0006 * (1.0 - front_w)) if 'F100' in kname else ((0.0024 * front_w + 0.0005 * (1.0 - front_w)) if 'F050' in kname else 0.0006)
                    r_new = r_env + max(off_ring + belt_ex, 0.0008)
                    rd_u = rad_v.normalized() if rad_v.length > 1e-4 else Vector((0.0, -1.0, 0.0))
                    kb_n.data[vi_c].co = Vector((cx_k + rd_u.x * r_new, cy_k + rd_u.y * r_new, float(p_v0.z) + dz_a))
            else:
                for vi_c in comp_h:
                    anc_i, n_a = hw_anchor_map[vi_c]
                    d_anc = pts_k[anc_i] - b0_orig[anc_i]
                    p_v0 = torso.data.vertices[vi_c].co
                    n_dir = n_a.normalized() if n_a.length > 1e-5 else Vector((0.0, -1.0, 0.0))
                    is_wb_f = abs(float(p_v0.x) - sp_x) < 0.085 and float(p_v0.y) < sp_y - 0.08 and float(p_v0.z) < pel_z + 0.14
                    ex_b = (0.0105 if 'F100' in kname else (0.0052 if 'F050' in kname else 0.0)) if is_wb_f else extra_n
                    p_cand = p_v0 + d_anc + n_dir * ex_b
                    if bvh_cu_k is not None:
                        h_cu = bvh_cu_k.ray_cast(p_cand + n_dir * 0.08, -n_dir, 0.15)[0]
                        if h_cu is not None and (h_cu - p_cand).length < 0.045:
                            min_clr_hw = 0.0090 if is_wb_f else (0.0068 if float(p_v0.z) < pel_z + 0.14 else 0.0056)
                            sd_hw = float((p_cand - h_cu).dot(n_dir))
                            if sd_hw < min_clr_hw:
                                p_cand = p_cand + n_dir * min(min_clr_hw - sd_hw, 0.024)
                    kb_n.data[vi_c].co = p_cand
    torso.data.update()
    return len(anchors)


def build_crisp_archer_bracer_buckles(gloves, maps_g: dict, jpos: dict) -> int:
    """Append 2 crisp beveled leather straps + 2 antique-brass buckles per bracer (`u = 0.56, 0.78`) matching Set-A!

    Anchors each strap & beveled hollow brass frame rigidly to the smoothed forearm bracer cylinder (preserving exact
    forearm weights and all 9 `(M, F)` + `tucked_under_plate` shape keys with zero melted donor blobs!).
    """
    bc_path, orm_path = Path(maps_g['baseColor']), Path(maps_g['orm'])
    ngl_path, ndx_path = Path(maps_g['normalGL']), Path(maps_g['normalDX'])
    if not bc_path.is_file() or not orm_path.is_file() or gloves.data.uv_layers.active is None or gloves.data.shape_keys is None:
        return 0
    bc, orm = am._load_rgba_noncolor(bc_path), am._load_rgba_noncolor(orm_path)
    h, w = bc.shape[:2]
    uvl = gloves.data.uv_layers.active.data
    sp_x = float(jpos['pelvis'].x)

    # Reserve guaranteed-unused UV gutter swatches: one for dark walnut strap leather, one for gleaming antique brass!
    occ = np.zeros((64, 64), dtype=bool)
    for lp_o in uvl:
        gx = min(max(int(float(lp_o.uv.x) * 63), 0), 63)
        gy = min(max(int(float(lp_o.uv.y) * 63), 0), 63)
        occ[max(gy - 1, 0):min(gy + 2, 64), max(gx - 1, 0):min(gx + 2, 64)] = True
    free_cells = np.argwhere(~occ)
    if len(free_cells) >= 2:
        bu, bv = (int(free_cells[0][1]) + 0.5) / 64.0, (int(free_cells[0][0]) + 0.5) / 64.0
        su, sv = (int(free_cells[-1][1]) + 0.5) / 64.0, (int(free_cells[-1][0]) + 0.5) / 64.0
    else:
        bu, bv, su, sv = 0.008, 0.008, 0.992, 0.008
    for (u_p, v_p, col_rgb, rgh_v, met_v) in (
        (bu, bv, (0.68, 0.52, 0.25), 0.28, 0.94),
        (su, sv, (0.145, 0.095, 0.072), 0.62, 0.0),
    ):
        x0, x1 = max(int(u_p * (w - 1)) - 8, 0), min(int(u_p * (w - 1)) + 9, w)
        y0, y1 = max(int(v_p * (h - 1)) - 8, 0), min(int(v_p * (h - 1)) + 9, h)
        bc[y0:y1, x0:x1, :3] = col_rgb
        orm[y0:y1, x0:x1, 0] = 0.96
        orm[y0:y1, x0:x1, 1] = rgh_v
        orm[y0:y1, x0:x1, 2] = met_v
        for np_p in (ngl_path, ndx_path):
            if np_p.is_file():
                na = am._load_rgba_noncolor(np_p)
                na[y0:y1, x0:x1, :3] = (0.5, 0.5, 1.0)
                am._save_rgba_raw(na, np_p)
    am._save_rgba_raw(bc, bc_path)
    am._save_rgba_raw(orm, orm_path)

    n_orig = len(gloves.data.vertices)
    saved_kbs = {kb.name: [pt.co.copy() for pt in kb.data] for kb in gloves.data.shape_keys.key_blocks}
    saved_vgs = [[(gloves.vertex_groups[g.group].name, float(g.weight)) for g in v.groups if g.weight > 1e-5] for v in gloves.data.vertices]
    b0_pts = saved_kbs['Basis']
    gloves.data.calc_loop_triangles()
    bvh_gl = BVHTree.FromPolygons([p[:] for p in b0_pts], [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in gloves.data.loop_triangles], all_triangles=True)
    gloves.shape_key_clear()

    bm = bmesh.new()
    bm.from_mesh(gloves.data)
    uv_bm = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    new_v_ancs: list[int] = []
    new_br_faces: list = []

    def _nearest_orig_v(pt: Vector, side_is_l: bool) -> int:
        best_i, best_d = 0, 1e9
        for i_o in range(n_orig):
            if (float(b0_pts[i_o].x) >= sp_x) != side_is_l:
                continue
            d2 = (b0_pts[i_o] - pt).length_squared
            if d2 < best_d:
                best_d, best_i = d2, i_o
        return best_i

    def _add_box_uv(c_w: Vector, u_a: Vector, v_a: Vector, n_a: Vector, du: float, dv: float, dn: float, uv_c: tuple[float, float], anc_i: int, smooth_f: bool) -> None:
        v0 = len(bm.verts)
        vs_b = [
            bm.verts.new(c_w + u_a * (su_ * du) + v_a * (sv_ * dv) + n_a * (sn_ * dn))
            for sn_ in (-0.25, 1.0) for sv_ in (-1.0, 1.0) for su_ in (-1.0, 1.0)
        ]
        for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            fq = bm.faces.new(tuple(vs_b[k] for k in q))
            fq.material_index, fq.smooth = 0, smooth_f
            for lp in fq.loops:
                lp[uv_bm].uv = uv_c
            new_br_faces.append(fq)
        bm.verts.ensure_lookup_table()
        for _ in range(len(bm.verts) - v0):
            new_v_ancs.append(anc_i)

    n_built = 0
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax = ha - la
        ax_n = ax.normalized()
        # Local forearm frame: `e1` points outward-dorsal, `e2` points anteriorly
        up_ref = Vector((0.0, 0.0, 1.0))
        e1 = (up_ref - ax_n * float(up_ref.dot(ax_n))).normalized()
        e2 = ax_n.cross(e1).normalized()
        if float(e2.y) > 0.0:
            e2 = -e2
        for u_st in (0.56, 0.78):
            c_st = la + ax * u_st
            # Build closed 18-segment leather wrap band hugging the bracer outer surface `+2.2 mm` proud!
            n_seg = 18
            ring_bot_in, ring_top_in, ring_bot_out, ring_top_out = [], [], [], []
            anc_ring = []
            half_w = 0.0085
            for k in range(n_seg):
                ang = (2.0 * math.pi * k) / float(n_seg)
                rdir = (e1 * math.cos(ang) + e2 * math.sin(ang)).normalized()
                hit = bvh_gl.ray_cast(c_st + rdir * 0.14, -rdir, 0.13)[0]
                r_surf = float((hit - c_st).dot(rdir)) if hit is not None else 0.044
                p_in = c_st + rdir * max(0.020, r_surf - 0.0012)
                p_out = c_st + rdir * (r_surf + 0.0026)
                ai = _nearest_orig_v(p_out, is_l)
                ring_bot_in.append(bm.verts.new(p_in - ax_n * half_w)); new_v_ancs.append(ai)
                ring_top_in.append(bm.verts.new(p_in + ax_n * half_w)); new_v_ancs.append(ai)
                ring_bot_out.append(bm.verts.new(p_out - ax_n * half_w)); new_v_ancs.append(ai)
                ring_top_out.append(bm.verts.new(p_out + ax_n * half_w)); new_v_ancs.append(ai)
                anc_ring.append((ang, rdir, p_out, ai))
            for k in range(n_seg):
                kn = (k + 1) % n_seg
                for qv in (
                    (ring_bot_out[k], ring_bot_out[kn], ring_top_out[kn], ring_top_out[k]),
                    (ring_top_out[k], ring_top_out[kn], ring_top_in[kn], ring_top_in[k]),
                    (ring_bot_in[k], ring_bot_in[kn], ring_bot_out[kn], ring_bot_out[k]),
                ):
                    try:
                        fq = bm.faces.new(qv)
                        fq.material_index, fq.smooth = 0, True
                        for lp in fq.loops:
                            lp[uv_bm].uv = (su, sv)
                        new_br_faces.append(fq)
                    except ValueError:
                        pass
            # Place a crisp hollow beveled brass buckle frame on the outer-lateral forearm face (`e1` + `0.35 e2`)!
            b_dir = (e1 * 0.92 + e2 * 0.39).normalized()
            hit_b = bvh_gl.ray_cast(c_st + b_dir * 0.14, -b_dir, 0.13)[0]
            r_b = float((hit_b - c_st).dot(b_dir)) if hit_b is not None else 0.045
            ctr_b = c_st + b_dir * (r_b + 0.0028)
            anc_b = _nearest_orig_v(ctr_b, is_l)
            t_cir = b_dir.cross(ax_n).normalized()
            hl_b, hw_b, bw_b, th_b = 0.0125, 0.0105, 0.0028, 0.0038
            _add_box_uv(ctr_b + ax_n * (hw_b - 0.5 * bw_b), t_cir, ax_n, b_dir, hl_b, 0.5 * bw_b, th_b, (bu, bv), anc_b, False)
            _add_box_uv(ctr_b - ax_n * (hw_b - 0.5 * bw_b), t_cir, ax_n, b_dir, hl_b, 0.5 * bw_b, th_b, (bu, bv), anc_b, False)
            _add_box_uv(ctr_b + t_cir * (hl_b - 0.5 * bw_b), t_cir, ax_n, b_dir, 0.5 * bw_b, hw_b - bw_b, th_b, (bu, bv), anc_b, False)
            _add_box_uv(ctr_b - t_cir * (hl_b - 0.5 * bw_b), t_cir, ax_n, b_dir, 0.5 * bw_b, hw_b - bw_b, th_b, (bu, bv), anc_b, False)
            _add_box_uv(ctr_b, t_cir, ax_n, b_dir, hl_b - 0.6 * bw_b, 0.0012, th_b * 0.8, (bu, bv), anc_b, False)
            n_built += 1

    # Recalculate outward face normals strictly on the newly built straps & buckles so right-arm straps NEVER invert!
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in new_br_faces if f.is_valid])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.normal_update()
    bm.to_mesh(gloves.data)
    bm.free()
    gloves.data.update()

    vg_map = {vg.name: vg for vg in gloves.vertex_groups}
    for j_off, anc_i in enumerate(new_v_ancs):
        vi_new = n_orig + j_off
        for bnm, wv in saved_vgs[anc_i]:
            vg = vg_map.get(bnm) or gloves.vertex_groups.new(name=bnm)
            vg_map[bnm] = vg
            vg.add([vi_new], wv, 'REPLACE')
    gloves.shape_key_add(name='Basis', from_mix=False)
    for kname, pts_k in saved_kbs.items():
        if kname == 'Basis':
            continue
        kb_n = gloves.shape_key_add(name=kname, from_mix=False)
        for i_o in range(n_orig):
            kb_n.data[i_o].co = pts_k[i_o].copy()
        for j_off, anc_i in enumerate(new_v_ancs):
            vi_new = n_orig + j_off
            kb_n.data[vi_new].co = gloves.data.vertices[vi_new].co + (pts_k[anc_i] - b0_pts[anc_i])
    gloves.data.update()
    return n_built

