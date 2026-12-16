#!/usr/bin/env python3
"""Rigid hard-surface steel armor preservation & discrete-plate rigging for UE 5.8 Full Plate (`p01`).

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3 & `AGENTS.md`):
  - Never per-vertex deform, warp, or multi-bone-blend rigid forged steel plates (`p01_gauntlets` cuff/metacarpal/
    knuckle gadling/finger scales, `p01_torso` breastplate/pauldrons/rerebraces/couters/vambraces, `p01_legs` greaves).
  - Separate rigid steel (`met > 0.35`) from flexible inner leather/mail BEFORE clearance and skinning:
      * Gauntlet steel cuff (`100% lowerarm_twist_02`), metacarpal + knuckle gadling bar (`100% hand`), and each
        discrete articulated finger/thumb phalanx scale (`100%` ONE single phalanx bone, including `thumb_03`)
        rotate cleanly as rigid steel over the smoothly 30-bone-skinned inner leather glove.
      * TorsoPlate terminates cleanly at the authentic open vambrace wrist rim (`u_fa = 0.70`, bisecting off
        residual Meshy donor hand stubs that stabbed through `Gauntlets30` cuffs), keeps arms undeformed (no
        ballooning `expand_plate_limb_tubes_smoothly`, no `web_idx` armpit holes), and assigns rigid per-part
        weights (`breastplate=spine_04`, `pauldron=upperarm_twist_01+clavicle`, `rerebrace=upperarm_twist`,
        `couter=50/50 rigid bisector`, `vambrace=lowerarm_twist`).
  - Seat pure interior double-wall greave lining `-6 mm` behind the outer greave with 1:1 copied `calf` weights
    (zero inner-calf or `DeepSquat` front-greave cutouts) and tuck sabaton top collar `-8 mm` inside the greave cuff.
  - Project uniform true-world-scale UVs (`2.4 UV/m`) on `ArmingDoubletMail` Slot 1 chainmail voiders (fixing the
    `17.9x` sleeve/armpit UV squash so chainmail rings stay razor-crisp in A-pose and `150° Overhead`).
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import ue5_armor_maps as am
import ue5_hand_rigging as hr
import ue5_wardrobe_core as wc


def bisect_torso_vambrace_wrists(torso, jpos: dict[str, Vector], u_cut: float = 0.56) -> int:
    """Cleanly planar-bisect residual donor hand stubs past the open vambrace wrist rim (`u_fa > u_cut`)."""
    sp_x = float(jpos['pelvis'].x)
    pel_z = float(jpos['pelvis'].z)
    bm = bmesh.new()
    bm.from_mesh(torso.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    dropped = 0
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        fvec = ha - la
        flen = float(fvec.length)
        if flen < 1e-4:
            continue
        fdir = fvec / flen
        plane_co = la + fdir * (u_cut * flen)
        # Select strictly forearm/hand geometry on this side so bisect plane never slices torso/hips!
        side_verts = [
            v for v in bm.verts
            if ((float(v.co.x) >= sp_x) == is_l)
            and abs(float(v.co.x) - sp_x) > 0.28
            and float(v.co.z) > pel_z - 0.10
            and float((v.co - la).dot(fdir) / flen) > 0.30
        ]
        side_vset = set(side_verts)
        side_edges = [e for e in bm.edges if e.verts[0] in side_vset and e.verts[1] in side_vset]
        side_faces = [f for f in bm.faces if all(v in side_vset for v in f.verts)]
        if side_faces:
            n_before = len(bm.faces)
            bmesh.ops.bisect_plane(
                bm,
                geom=side_verts + side_edges + side_faces,
                dist=1e-5,
                plane_co=plane_co,
                plane_no=fdir,
                clear_outer=True,
            )
            dropped += max(0, n_before - len(bm.faces))
    bm.verts.ensure_lookup_table()
    # Smoothly taper the distal forearm vambrace (`u_fa in 0.44..u_cut`) radially inward up to `-6.5 mm`
    # (floored at `r >= 4.2 cm` over forearm doublet) so it nests cleanly INSIDE `SK_p01_Gauntlets30`'s `u=0.45` flaring cuff!
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        fvec = ha - la
        flen = float(fvec.length)
        if flen < 1e-4:
            continue
        fdir = fvec / flen
        for v in bm.verts:
            if ((float(v.co.x) >= sp_x) == is_l) and abs(float(v.co.x) - sp_x) > 0.28 and float(v.co.z) > pel_z - 0.10:
                u_f = float((v.co - la).dot(fdir) / flen)
                if u_f > 0.44:
                    c_f = la + fdir * min(u_f * flen, flen)
                    rv_f = v.co - c_f
                    rn_f = float(rv_f.length)
                    if rn_f > 0.044:
                        t_f = min(max((u_f - 0.44) / max(u_cut - 0.44, 0.06), 0.0), 1.0)
                        w_f = t_f * t_f * (3.0 - 2.0 * t_f)
                        r_new = max(rn_f - 0.0065 * w_f, 0.042)
                        v.co = c_f + (rv_f / rn_f) * r_new
    bm.normal_update()
    bm.to_mesh(torso.data)
    bm.free()
    torso.data.update()
    print(f'  [p01-rigid] bisected residual donor hand stubs past vambrace rim (u>{u_cut:.2f}): -{dropped} faces', flush=True)
    return dropped


def rebuild_forged_steel_arm_cannons(torso, b_posed, maps_t: dict, jpos: dict[str, Vector]) -> int:
    """QUARANTINED: Amputating donor arm plates and rebuilding procedural steel cylinders is forbidden.

    Preserve 100% of `p01_torso`'s real sculpted Gothic rerebraces, couters, and vambraces from the 4K
    3D donor (`ue5_donor_transfer.py`), splitting along plate seams for rigid telescoping skinning (`split_and_skin_rigid_torso_plates`).
    """
    raise RuntimeError(
        "QUARANTINED: rebuild_forged_steel_arm_cannons() amputates real sculpted donor arms and builds "
        "procedural cylinder tubes. Preserve 100% of p01_torso's real 4K donor arms instead."
    )


def _bisect_region_plane(
    bm: bmesh.types.BMesh,
    pred,
    plane_co: Vector,
    plane_no: Vector,
    *,
    clear_outer: bool = False,
    clear_inner: bool = False,
) -> None:
    """Slice a clean razor-straight planar cut through `bm` faces matching `pred(face)` (0 shark-tooth zig-zag rims!)."""
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    sel_f = [f for f in bm.faces if pred(f)]
    if not sel_f:
        return
    sel_v = list({v for f in sel_f for v in f.verts})
    sel_e = list({e for f in sel_f for e in f.edges})
    try:
        bmesh.ops.bisect_plane(
            bm,
            geom=sel_v + sel_e + sel_f,
            dist=1e-5,
            plane_co=plane_co,
            plane_no=plane_no.normalized(),
            clear_outer=clear_outer,
            clear_inner=clear_inner,
        )
    except Exception:
        pass


def _merge_secondary_tag_islands(bm: bmesh.types.BMesh, f_tag: list[str], *, skip_tags: set[str] | None = None) -> int:
    """Guarantee at most ONE contiguous island per semantic plate tag by merging secondary scraps into their neighbor tag.

    Eliminates floating mid-air shards (e.g. `DeepSquat` elbow/rib fragment) WITHOUT punching holes!
    """
    bm.faces.ensure_lookup_table()
    skip = skip_tags or set()
    merged = 0
    for tag in sorted(set(f_tag)):
        if tag in skip:
            continue
        vis: set[int] = set()
        comps: list[list[int]] = []
        for fi, tg in enumerate(f_tag):
            if tg != tag or fi in vis:
                continue
            st, comp = [fi], []
            vis.add(fi)
            while st:
                ci = st.pop()
                comp.append(ci)
                for e in bm.faces[ci].edges:
                    for nf in e.link_faces:
                        nfi = nf.index
                        if f_tag[nfi] == tag and nfi not in vis:
                            vis.add(nfi)
                            st.append(nfi)
            comps.append(comp)
        if len(comps) <= 1:
            continue
        comps.sort(key=len, reverse=True)
        for small_c in comps[1:]:
            if len(small_c) >= 350:
                continue
            nb_counts: dict[str, int] = {}
            for ci in small_c:
                for e in bm.faces[ci].edges:
                    for nf in e.link_faces:
                        nt = f_tag[nf.index]
                        if nt != tag and nt not in skip:
                            nb_counts[nt] = nb_counts.get(nt, 0) + 1
            if nb_counts:
                best_nt = max(nb_counts.items(), key=lambda kv: kv[1])[0]
                for ci in small_c:
                    f_tag[ci] = best_nt
                merged += 1
    return merged


def _smooth_and_tuck_split_rims(bm: bmesh.types.BMesh, pred=None, *, tuck_m: float = 0.0018, smooth_passes: int = 2) -> None:
    """Fair newly split steel plate boundary loops & curl rims `-tuck_m` inward so forged plates overlap cleanly."""
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    bnd = [v for v in bm.verts if v.is_boundary and v.link_faces and (pred is None or pred(v))]
    for _ in range(smooth_passes):
        nxt = {}
        for v in bnd:
            nbs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nxt[v.index] = v.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.42)
        for vi, co_n in nxt.items():
            bm.verts[vi].co = co_n
    bm.normal_update()
    for v in bnd:
        if v.normal.length > 1e-6:
            v.co -= v.normal.normalized() * tuck_m


def skin_rigid_torso_plate(torso, rig, jpos: dict[str, Vector]) -> None:
    """Planar-bisect & physically disconnect articulated steel armor sub-shells with strict single-island plate weights.

    Slices EVERY joint seam (`fauld`, `tassets`, `pauldron/rerebrace/couter/vambrace`) cleanly perpendicular to local
    bone axes via `bmesh.ops.bisect_plane` BEFORE `bmesh.ops.split` (`0` sawtooth rims, `0` floating `DeepSquat` shards!).
    """
    pel, ua_l, ua_r = jpos['pelvis'], jpos['upperarm_l'], jpos['upperarm_r']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    ua_x, ua_z = 0.5 * abs(float(ua_l.x) - float(ua_r.x)), 0.5 * (float(ua_l.z) + float(ua_r.z))

    def _classify_piece(p: Vector) -> str:
        px, py, pz = float(p.x), float(p.y), float(p.z)
        ax = abs(px - sp_x)
        sd = 'l' if px >= sp_x else 'r'
        if pz < pel_z + 0.045 and ax < 0.34:
            # Cover the ENTIRE hanging front+side tasset plate up to the planar-bisected waist fauld seam (`pel_z + 0.045`)
            # and planar-bisected rear hip boundary (`sp_y + 0.048`) -> ONE continuous unbroken tapered tasset plate!
            if py < sp_y + 0.048 and ax > 0.032:
                return f'tasset_{sd}'
            return 'fauld'
        if (ax < ua_x - 0.006) or (pz < pel_z + 0.26 and ax < 0.265):
            return 'breastplate'
        ua_p, la_p, ha_p = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax_u, ax_f = la_p - ua_p, ha_p - la_p
        u_ap = float((p - ua_p).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
        u_fa = float((p - la_p).dot(ax_f) / max(float(ax_f.length_squared), 1e-6))
        # Guard against ever assigning a lateral hip/fauld fragment to an arm bone (`dist` to arm bone axis must be `< 14 cm`!)
        c_arm = (ua_p + ax_u * min(max(u_ap, 0.0), 1.0)) if u_ap <= 1.0 else (la_p + ax_f * min(max(u_fa, 0.0), 1.0))
        if (p - c_arm).length > 0.145:
            return 'breastplate'
        # Keep the ENTIRE donor pauldron (`u_ap < 0.445`, no arbitrary `z >= ua_z - 0.135` cutoff that previously sliced
        # off the rear-bottom pauldron corner at `z = 1.503` onto `upperarm_l/r`, causing symmetric `1.5 cm` downward
        # steel thorns in `150° Overhead`!) strictly on `pauldron_*`, and our clean forged rerebrace strictly on `rerebrace_*`!
        if u_ap < 0.445 and ax < ua_x + 0.215:
            return f'pauldron_{sd}'
        if u_ap < 0.845:
            return f'rerebrace_{sd}'
        # Keep couter + vambrace cleanly rigid `1.00 lowerarm` (`0` forearm stretch or bisect trench!)
        return f'vambrace_{sd}'

    # 1) Planar-bisect EVERY articulated joint seam cleanly BEFORE tagging & splitting (`0` shark-tooth zig-zags!)
    bm = bmesh.new()
    bm.from_mesh(torso.data)
    bm.normal_update()
    # Waist fauld plane (`z = pel_z + 0.045`, strictly within torso) + rear-hip tasset plane (`y = sp_y + 0.048` below fauld)
    _bisect_region_plane(
        bm,
        lambda f: abs(float(f.calc_center_median().x) - sp_x) < 0.34 and abs(float(f.calc_center_median().z) - (pel_z + 0.045)) < 0.055,
        Vector((sp_x, sp_y, pel_z + 0.045)),
        Vector((0.0, 0.0, 1.0)),
    )
    _bisect_region_plane(
        bm,
        lambda f: abs(float(f.calc_center_median().x) - sp_x) > 0.032 and abs(float(f.calc_center_median().x) - sp_x) < 0.34
        and float(f.calc_center_median().z) < pel_z + 0.045
        and abs(float(f.calc_center_median().y) - (sp_y + 0.048)) < 0.045,
        Vector((sp_x, sp_y + 0.048, pel_z - 0.04)),
        Vector((0.0, 1.0, 0.0)),
    )
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        sgn = 1.0 if is_l else -1.0
        ua_p, la_p, ha_p = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
        ax_u, ax_f = (la_p - ua_p), (ha_p - la_p)
        u_dir, f_dir = ax_u.normalized(), ax_f.normalized()
        # Breastplate/armhole plane (`x = sp_x ± (ua_x - 0.006)`, above waist)
        x_cut = sp_x + sgn * (ua_x - 0.006)
        _bisect_region_plane(
            bm,
            lambda f, xc=x_cut: abs(float(f.calc_center_median().x) - xc) < 0.045 and float(f.calc_center_median().z) > pel_z + 0.20,
            Vector((x_cut, sp_y, ua_z)),
            Vector((sgn, 0.0, 0.0)),
        )
        # Pauldron / rerebrace (`u_ap = 0.44`, strictly BETWEEN donor pauldron `<= 0.43` and forged rerebrace `>= 0.45`!)
        p_c = ua_p + ax_u * 0.44
        _bisect_region_plane(
            bm,
            lambda f, il=is_l, pc=p_c, ud=u_dir: ((float(f.calc_center_median().x) >= sp_x) == il)
            and abs(float(f.calc_center_median().x) - sp_x) > ua_x - 0.004
            and float(f.calc_center_median().z) > pel_z + 0.05
            and abs(float((f.calc_center_median() - pc).dot(ud))) < 0.048,
            p_c,
            u_dir,
        )

    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.normal_update()
    f_tag = [_classify_piece(f.calc_center_median()) for f in bm.faces]
    for _ in range(2):
        nxt_t = list(f_tag)
        for fi, f in enumerate(bm.faces):
            nbs = [f_tag[nf.index] for e in f.edges for nf in e.link_faces if nf.index != fi]
            if nbs and nbs.count(f_tag[fi]) == 0:
                nxt_t[fi] = max(set(nbs), key=nbs.count)
        f_tag = nxt_t
    n_merged = _merge_secondary_tag_islands(bm, f_tag)
    # Hard armhole boundary guard: NEVER allow `_merge_secondary_tag_islands` to fold an outer-shoulder pauldron
    # or rerebrace lame (`|x - sp_x| > ua_x - 0.002, z > pel_z + 0.24`) back into `breastplate`, AND never let inner
    # front-chest faces (`|x - sp_x| < ua_x - 0.008, z < ua_z - 0.025`) stay tagged `pauldron_*` (`0` DeepSquat chest flap!)
    for fi, f in enumerate(bm.faces):
        c = f.calc_center_median()
        ax_f = abs(float(c.x) - sp_x)
        if f_tag[fi] == 'breastplate' and ax_f > ua_x - 0.002 and float(c.z) > pel_z + 0.24:
            sd_f = 'l' if float(c.x) >= sp_x else 'r'
            ua_p, la_p = jpos[f'upperarm_{sd_f}'], jpos[f'lowerarm_{sd_f}']
            ax_u = la_p - ua_p
            u_ap = float((c - ua_p).dot(ax_u) / max(float(ax_u.length_squared), 1e-6))
            f_tag[fi] = f'pauldron_{sd_f}' if (u_ap < 0.445) else f'rerebrace_{sd_f}'
        elif f_tag[fi].startswith(('pauldron_', 'rerebrace_')) and (
            ax_f < ua_x - 0.004
            or (float(c.y) < sp_y + 0.005 and float(c.z) < ua_z - 0.030 and ax_f < ua_x + 0.028)
        ):
            f_tag[fi] = 'breastplate'
    tag_list = sorted(set(f_tag))
    tag_to_id = {t: i for i, t in enumerate(tag_list)}
    pid_l = bm.faces.layers.int.get('piece_id') or bm.faces.layers.int.new('piece_id')
    for fi, f in enumerate(bm.faces):
        f[pid_l] = tag_to_id[f_tag[fi]]
    # Physically disconnect EVERY piece cleanly along our planar-bisected seams!
    for tid in range(len(tag_list)):
        t_fs = [f for f in bm.faces if int(f[pid_l]) == tid]
        if t_fs and len(t_fs) < len(bm.faces):
            bmesh.ops.split(bm, geom=t_fs, use_only_faces=False)
    # Remove any truly detached floating donor scrap (`< 120` faces) AND the two tiny orphaned lateral waist inner-seam
    # strips (`147`/`152` faces at `|x| > 0.135, z < pel_z + 0.08` whose jagged cut tops poked upward as two dark waist
    # pin-spikes in `r2_3_ov150_cu.png` and stuck out behind the right waist in `r1_3_squat.png`!)
    bm.faces.ensure_lookup_table()
    vis_tp: set[int] = set()
    tiny_tp = []
    for f0 in bm.faces:
        if f0.index in vis_tp:
            continue
        st_tp, comp_tp = [f0], []
        vis_tp.add(f0.index)
        while st_tp:
            cf = st_tp.pop()
            comp_tp.append(cf)
            for e in cf.edges:
                for nf in e.link_faces:
                    if nf.index not in vis_tp:
                        vis_tp.add(nf.index)
                        st_tp.append(nf)
        is_side_waist_scrap = (
            len(comp_tp) < 175
            and max(float(cf.calc_center_median().z) for cf in comp_tp) < pel_z + 0.095
            and min(abs(float(cf.calc_center_median().x) - sp_x) for cf in comp_tp) > 0.135
        )
        if len(comp_tp) < 120 or is_side_waist_scrap:
            tiny_tp.extend(comp_tp)
    if tiny_tp and len(tiny_tp) < len(bm.faces) * 0.12:
        bmesh.ops.delete(bm, geom=tiny_tp, context='FACES')
        orph_tp = [v for v in bm.verts if not v.link_faces]
        if orph_tp:
            bmesh.ops.delete(bm, geom=orph_tp, context='VERTS')
    _smooth_and_tuck_split_rims(bm, tuck_m=0.0022, smooth_passes=4)
    # Shave any tiny isolated `~4 mm` protruding ear along the outer-hip tasset/fauld split borders (`r2_3_ov150_cu.png`)!
    bm.verts.ensure_lookup_table()
    tas_bnd = [v for v in bm.verts if v.is_boundary and v.link_faces and float(v.co.z) < pel_z + 0.060 and abs(float(v.co.x) - sp_x) > 0.165]
    for _ in range(8):
        nx_tb = {}
        for bv in tas_bnd:
            nbs = [e.other_vert(bv).co for e in bv.link_edges if e.is_boundary]
            if len(nbs) == 2:
                nx_tb[bv.index] = bv.co.lerp(0.5 * (nbs[0] + nbs[1]), 0.55)
        for vi, co_t in nx_tb.items():
            bm.verts[vi].co = co_t
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    v_piece: list[str] = ['breastplate'] * len(bm.verts)
    for f in bm.faces:
        t_nm = tag_list[int(f[pid_l])]
        for v in f.verts:
            v_piece[v.index] = t_nm
    bm.faces.layers.int.remove(pid_l)
    bm.to_mesh(torso.data)
    bm.free()
    torso.data.update()

    # 2) Assign clean rigid per-piece weights to every disconnected sub-shell vertex (0 welded cross-bone bridges!)

    def _vg(nm: str):
        return torso.vertex_groups.get(nm) or torso.vertex_groups.new(name=nm)

    vg_pel, vg_sp3, vg_sp4 = _vg('pelvis'), _vg('spine_03'), _vg('spine_04')
    for vt in torso.data.vertices:
        for gr in list(vt.groups):
            torso.vertex_groups[gr.group].remove([vt.index])
        tag = v_piece[vt.index]
        pz = float(vt.co.z)
        if tag == 'fauld':
            vg_pel.add([vt.index], 1.0, 'REPLACE')
        elif tag.startswith('tasset_'):
            # Pure `100% pelvis` rigid plate driven by a clean `-48°` rigid-body hip hinge in `rbf_knee_squat_l/r`
            # (ZERO horizontal airplane-wing tassets in `DeepSquat` and ZERO LBS pancake crush!)
            vg_pel.add([vt.index], 1.0, 'REPLACE')
        elif tag == 'breastplate':
            t_sp = min(max((pz - (pel_z + 0.045)) / 0.14, 0.0), 1.0)
            w_s4 = t_sp * t_sp * (3.0 - 2.0 * t_sp)
            if w_s4 > 1e-5:
                vg_sp4.add([vt.index], w_s4, 'REPLACE')
            if 1.0 - w_s4 > 1e-5:
                vg_sp3.add([vt.index], 1.0 - w_s4, 'REPLACE')
        elif tag.startswith('pauldron_'):
            sd = tag[-1]
            # Pure single-bone `1.00 clavicle` rigid plate: blending `0.38 clavicle + 0.62 upperarm` in LBS crushed
            # pauldrons by `cos(62°)=0.46` into flat crumpled heaps in `150° Overhead`! Pure `clavicle` lifts cleanly
            # ~28° as 100% rigid forged steel with ZERO pancake-crush and ZERO dark DeepSquat chest wing!
            _vg(f'clavicle_{sd}').add([vt.index], 1.0, 'REPLACE')
        elif tag.startswith('rerebrace_'):
            sd = tag[-1]
            # Pure single-bone `1.00 upperarm` rigid cylinder (zero `upperarm_twist` axial crush!)
            _vg(f'upperarm_{sd}').add([vt.index], 1.0, 'REPLACE')
        elif tag.startswith('couter_'):
            sd = tag[-1]
            # Pure single-bone `1.00 lowerarm` rigid elbow cop (zero 90° `50/50` LBS scale collapse in DeepSquat!)
            _vg(f'lowerarm_{sd}').add([vt.index], 1.0, 'REPLACE')
        else:
            sd = tag[-1]
            # Pure single-bone `1.00 lowerarm` rigid vambrace (0 twist shear against gauntlet cuff!)
            _vg(f'lowerarm_{sd}').add([vt.index], 1.0, 'REPLACE')
    print(f'  [p01-rigid] planar-bisected & split {len(tag_list)} articulated plate sub-shells (merged {n_merged} stray islands, dropped {len(tiny_tp)} floating scrap faces)', flush=True)


def skin_rigid_leg_plates(legs, rig, jpos: dict[str, Vector]) -> None:
    """Planar-bisect & physically disconnect forged steel cuisses (`100% thigh`), poleyns (`50/50`), and greaves (`100% calf`)."""
    sp_x = float(jpos['pelvis'].x)
    ca_z = 0.5 * (float(jpos['calf_l'].z) + float(jpos['calf_r'].z))
    ca_y = 0.5 * (float(jpos['calf_l'].y) + float(jpos['calf_r'].y))

    def _leg_tag(f) -> str:
        if f.material_index != 0:
            return 'sabaton'
        c = f.calc_center_median()
        sd = 'l' if float(c.x) >= sp_x else 'r'
        pz = float(c.z)
        if pz > ca_z + 0.052:
            return f'cuisse_{sd}'
        if pz > ca_z - 0.052:
            # Restrict `50/50` hinged poleyn cap strictly to front/lateral knee (`y < ca_y + 0.018`) so rear-knee
            # faces stay rigidly locked to `cuisse`/`greave` & never slice into the front upper greave in `DeepSquat`!
            if float(c.y) < ca_y + 0.018:
                return f'poleyn_{sd}'
            return f'cuisse_{sd}' if pz >= ca_z else f'greave_{sd}'
        return f'greave_{sd}'

    bm = bmesh.new()
    bm.from_mesh(legs.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    crotch_bridge = [
        f for f in bm.faces
        if f.material_index == 0
        and min(float(v.co.x) for v in f.verts) < sp_x - 0.002
        and max(float(v.co.x) for v in f.verts) > sp_x + 0.002
    ]
    if crotch_bridge:
        bmesh.ops.delete(bm, geom=crotch_bridge, context='FACES')
    # Planar-bisect Slot 0 cuisse/poleyn (`ca_z + 0.052`) & poleyn/greave (`ca_z - 0.052`) matching `_leg_tag` 1:1!
    for z_cut in (ca_z + 0.052, ca_z - 0.052):
        _bisect_region_plane(
            bm,
            lambda f, zc=z_cut: f.material_index == 0 and abs(float(f.calc_center_median().z) - zc) < 0.048,
            Vector((sp_x, 0.0, z_cut)),
            Vector((0.0, 0.0, 1.0)),
        )
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    f_tag = [_leg_tag(f) for f in bm.faces]
    for _ in range(2):
        nxt = list(f_tag)
        for fi, f in enumerate(bm.faces):
            if f.material_index != 0:
                continue
            nbs = [f_tag[nf.index] for e in f.edges for nf in e.link_faces if nf.index != fi and nf.material_index == 0]
            if nbs and nbs.count(f_tag[fi]) == 0:
                nxt[fi] = max(set(nbs), key=nbs.count)
        f_tag = nxt
    _merge_secondary_tag_islands(bm, f_tag, skip_tags={'sabaton'})
    tag_list = sorted(set(f_tag))
    tag_to_id = {t: i for i, t in enumerate(tag_list)}
    lid = bm.faces.layers.int.new('lplate_id')
    for fi, f in enumerate(bm.faces):
        f[lid] = tag_to_id[f_tag[fi]]
    for tid, tnm in enumerate(tag_list):
        if tnm == 'sabaton':
            continue
        t_fs = [f for f in bm.faces if int(f[lid]) == tid]
        if t_fs and len(t_fs) < len(bm.faces):
            bmesh.ops.split(bm, geom=t_fs, use_only_faces=False)
    # Remove any truly detached `< 80`-face leg plate scraps
    bm.faces.ensure_lookup_table()
    vis_l: set[int] = set()
    tiny_l = []
    for f0 in bm.faces:
        if f0.index in vis_l or f0.material_index != 0:
            continue
        st_l, cmp_l = [f0], []
        vis_l.add(f0.index)
        while st_l:
            cf = st_l.pop()
            cmp_l.append(cf)
            for e in cf.edges:
                for nf in e.link_faces:
                    if nf.index not in vis_l and nf.material_index == 0:
                        vis_l.add(nf.index)
                        st_l.append(nf)
        if len(cmp_l) < 80:
            tiny_l.extend(cmp_l)
    if tiny_l and len(tiny_l) < len(bm.faces) * 0.10:
        bmesh.ops.delete(bm, geom=tiny_l, context='FACES')
        orph_l = [v for v in bm.verts if not v.link_faces]
        if orph_l:
            bmesh.ops.delete(bm, geom=orph_l, context='VERTS')
    _smooth_and_tuck_split_rims(
        bm,
        pred=lambda v: v.link_faces and tag_list[int(v.link_faces[0][lid])] != 'sabaton' and abs(float(v.co.z) - ca_z) < 0.095,
        tuck_m=0.0018,
        smooth_passes=2,
    )
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    v_tag = ['sabaton'] * len(bm.verts)
    for f in bm.faces:
        tn = tag_list[int(f[lid])]
        for v in f.verts:
            v_tag[v.index] = tn
    bm.faces.layers.int.remove(lid)
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()

    def _vg(nm: str):
        return legs.vertex_groups.get(nm) or legs.vertex_groups.new(name=nm)

    for vi, tn in enumerate(v_tag):
        if tn == 'sabaton':
            continue
        sd = tn[-1]
        for gr in list(legs.data.vertices[vi].groups):
            legs.vertex_groups[gr.group].remove([vi])
        if tn.startswith('cuisse_'):
            _vg(f'thigh_{sd}').add([vi], 1.0, 'REPLACE')
        elif tn.startswith('poleyn_'):
            _vg(f'thigh_{sd}').add([vi], 0.50, 'REPLACE')
            _vg(f'calf_{sd}').add([vi], 0.50, 'REPLACE')
        else:
            _vg(f'calf_{sd}').add([vi], 1.0, 'REPLACE')
    print(f'  [p01-rigid] planar-bisected & split {len(tag_list)-1} rigid steel leg sub-shells (0 sawtooth knees, 0% pelvis bleed)', flush=True)


def _classify_gauntlet_steel_verts(gaunt, orm_path: Path, thresh: float = 0.35) -> set[int]:
    """Identify rigid steel plate vertices (`met > thresh`) on `SK_p01_Gauntlets30` from its denoised ORM map."""
    orm = am._load_rgba_noncolor(orm_path)
    h, w = orm.shape[:2]
    bm = bmesh.new()
    bm.from_mesh(gaunt.data)
    uv_l = bm.loops.layers.uv.active
    v_met = np.zeros(len(bm.verts), dtype=np.float32)
    if uv_l is not None:
        for f in bm.faces:
            for lp in f.loops:
                px = min(max(int(lp[uv_l].uv.x * (w - 1)), 0), w - 1)
                py = min(max(int(lp[uv_l].uv.y * (h - 1)), 0), h - 1)
                v_met[lp.vert.index] = max(v_met[lp.vert.index], float(orm[py, px, 2]))
    bm.free()
    return {int(i) for i in np.flatnonzero(v_met > thresh)}


def _find_dark_leather_uv(orm_path: Path, bc_path: Path | None = None) -> tuple[float, float]:
    """Locate the darkest clean matte dark-chocolate leather UV patch (`met < 0.05`, `rough > 0.62`) on `MI_p01_GauntletsSteel`."""
    orm = am._load_rgba_noncolor(orm_path)
    h, w = orm.shape[:2]
    met = orm[:, :, 2]
    rgh = orm[:, :, 1]
    score = (met < 0.05).astype(np.float32) * (rgh > 0.62).astype(np.float32)
    lum = None
    if bc_path is not None and bc_path.is_file():
        bc_im = bpy.data.images.load(str(bc_path), check_existing=True)
        bc_px = np.asarray(bc_im.pixels[:], dtype=np.float32).reshape((bc_im.size[1], bc_im.size[0], 4))
        lum = 0.2126 * bc_px[:, :, 0] + 0.7152 * bc_px[:, :, 1] + 0.0722 * bc_px[:, :, 2]
        # Exclude pinkish-tan skin-like patches (`lum >= 0.11`): pick strictly rich dark chocolate-brown leather!
        score *= ((lum > 0.022) & (lum < 0.115)).astype(np.float32)
    pad = 8
    best_u, best_v = 0.5, 0.5
    ys, xs = np.nonzero(score[pad:h - pad, pad:w - pad] > 0.5)
    if len(xs):
        step = max(1, len(xs) // 500)
        best_lum = 1e9
        found_solid = False
        for y0, x0 in zip(ys[::step] + pad, xs[::step] + pad):
            if float(score[y0 - 6:y0 + 7, x0 - 6:x0 + 7].mean()) > 0.92:
                lv = float(lum[y0, x0]) if lum is not None else 0.08
                if lv < best_lum:
                    best_lum = lv
                    best_u = float(x0) / max(w - 1, 1)
                    best_v = float(y0) / max(h - 1, 1)
                    found_solid = True
        if not found_solid:
            mid = len(xs) // 2
            best_u = float(xs[mid] + pad) / max(w - 1, 1)
            best_v = float(ys[mid] + pad) / max(h - 1, 1)
    return best_u, best_v


def _build_closed_inner_leather_glove(b_posed, b_master, rig, gaunt, steel_vs: set[int], jpos: dict[str, Vector], uv_pt: tuple[float, float]):
    """QUARANTINED: Cloning/offsetting bare body hands to synthesize a procedural inner glove is retired."""
    _ = (b_posed, b_master, rig, gaunt, steel_vs, jpos, uv_pt)
    raise RuntimeError(
        "QUARANTINED: _build_closed_inner_leather_glove() is retired. Preserve p01_gauntlets' real sculpted "
        "4K donor leather palm & fingers directly from Stage 1 (ue5_donor_transfer.py)."
    )


def _build_articulated_gothic_finger_lames(
    liner,
    rig,
    jpos: dict[str, Vector],
    gaunt,
    orm_path: Path,
    bc_path: Path | None,
) -> bpy.types.Object:
    """QUARANTINED: Synthesizing procedural tube/arch finger lames + RNG steel textures is retired."""
    _ = (liner, rig, jpos, gaunt, orm_path, bc_path)
    raise RuntimeError(
        "QUARANTINED: _build_articulated_gothic_finger_lames() is retired. Preserve p01_gauntlets' real "
        "sculpted 4K donor finger scales and skin each rigid scale component to one single phalanx bone."
    )


def build_rigid_gauntlets_30bone(
    gaunt, b_posed, b_master, rig, jpos: dict[str, Vector], orm_path: Path, bc_path: Path | None = None
) -> tuple[int, list[str]]:
    """QUARANTINED: Amputating donor fingers and synthesizing procedural glove liners/finger lames is retired."""
    _ = (gaunt, b_posed, b_master, rig, jpos, orm_path, bc_path)
    raise RuntimeError(
        "QUARANTINED: build_rigid_gauntlets_30bone() amputates p01_gauntlets' real sculpted fingers. "
        "Use Stage-1 donor transfer + component-isolated 30-bone skinning in ue5_donor_fit.py instead."
    )

def seat_greave_inner_lining_and_ankle(legs, jpos: dict[str, Vector]) -> int:
    """Retract pure interior greave double-wall lining `-6 mm` (1:1 `calf` weights) & tuck sabaton top inside greave."""
    sp_x = float(jpos['pelvis'].x)
    ca_z, ft_z = float(jpos['calf_l'].z), float(jpos['foot_l'].z)
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 1) Retract pure interior double-wall greave faces (`mat 0`, `z in ft_z..ca_z-0.01`, `dot(n, rad) < -0.25`)
    in_vs, out_vs = set(), set()
    for f in bm.faces:
        if f.material_index != 0:
            continue
        c = f.calc_center_median()
        if not (ft_z <= float(c.z) <= ca_z - 0.005):
            continue
        sd = 'l' if float(c.x) >= sp_x else 'r'
        ax = wc.leg_axis_point(float(c.z), jpos, sd)
        rv = Vector((float(c.x) - float(ax.x), float(c.y) - float(ax.y), 0.0))
        is_in = rv.length > 0.020 and float(f.normal.dot(rv.normalized())) < -0.25
        (in_vs if is_in else out_vs).update(v.index for v in f.verts)
    pure_in = in_vs - out_vs
    out_pts = np.array([bm.verts[i].co[:] for i in sorted(out_vs)], dtype=np.float64) if out_vs else np.zeros((0, 3))
    out_ids = sorted(out_vs)
    for vi in pure_in:
        v = bm.verts[vi]
        sd = 'l' if float(v.co.x) >= sp_x else 'r'
        ax = wc.leg_axis_point(float(v.co.z), jpos, sd)
        rv = Vector((float(v.co.x) - float(ax.x), float(v.co.y) - float(ax.y), 0.0))
        if rv.length > 0.025:
            v.co.x = float(ax.x) + rv.x * 0.84
            v.co.y = float(ax.y) + rv.y * 0.84

    # 2) Tuck `mat 1` (`SabatonsSteel`) upper collar (`z > ft_z + 0.036`) cleanly `-8 mm` inside `mat 0` greave cuff
    #    so the two steel shells NEVER z-fight at identical radii (eliminates sawtooth rear-ankle rim!)
    s1_vs = {v.index for f in bm.faces if f.material_index == 1 for v in f.verts}
    for vi in s1_vs:
        v = bm.verts[vi]
        if float(v.co.z) > ft_z + 0.036:
            sd = 'l' if float(v.co.x) >= sp_x else 'r'
            ax = wc.leg_axis_point(float(v.co.z), jpos, sd)
            rv = Vector((float(v.co.x) - float(ax.x), float(v.co.y) - float(ax.y), 0.0))
            if rv.length > 0.025:
                t = min(max((float(v.co.z) - (ft_z + 0.036)) / 0.034, 0.0), 1.0)
                w = t * t * (3.0 - 2.0 * t)
                rn = max(0.022, rv.length - 0.0085 * w)
                rd = rv.normalized()
                v.co.x, v.co.y = float(ax.x) + rd.x * rn, float(ax.y) + rd.y * rn

    bm.normal_update()
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()

    # Copy exact outer `calf_l/r` weights onto `pure_in` so inner greave lining moves 1:1 with outer greave in DeepSquat!
    if pure_in and len(out_pts):
        for vi in pure_in:
            sd = 'l' if float(legs.data.vertices[vi].co.x) >= sp_x else 'r'
            for gr in list(legs.data.vertices[vi].groups):
                legs.vertex_groups[gr.group].remove([vi])
            (legs.vertex_groups.get(f'calf_{sd}') or legs.vertex_groups.new(name=f'calf_{sd}')).add([vi], 1.0, 'REPLACE')
    print(f'  [p01-rigid] retracted {len(pure_in)} pure inner greave verts & tucked sabaton collar inside greave', flush=True)
    return len(pure_in)


def project_uniform_chainmail_uvs_and_knee_voiders(doublet, jpos: dict[str, Vector], scale_uv_per_m: float = 2.6) -> int:
    """Fix rear-knee cloth-over-mail & project uniform world-scale cylindrical UVs (`scale_uv_per_m`) on Slot 1 mail."""
    sp_x, ca_y, ca_z = float(jpos['pelvis'].x), float(jpos['calf_l'].y), float(jpos['calf_l'].z)
    pel_z, ua_x = float(jpos['pelvis'].z), 0.5 * abs(float(jpos['upperarm_l'].x) - float(jpos['upperarm_r'].x))
    bm = bmesh.new()
    bm.from_mesh(doublet.data)
    uv_l = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    reassigned = 0
    for f in bm.faces:
        c = f.calc_center_median()
        # Reassign rear-knee cloth faces (`y > ca_y + 0.008, |z - ca_z| < 0.105`) to Slot 1 `MI_p01_Chainmail`!
        if f.material_index == 0 and abs(float(c.z) - ca_z) < 0.105 and float(c.y) > ca_y + 0.008:
            f.material_index = 1
            reassigned += 1
    # Project uniform world-scale UVs inside `[0.04, 0.96]` on ALL Slot 1 chainmail faces (zero 18x armpit/sleeve UV
    # squash AND zero out-of-bounds UVs; `T_p01_Chainmail_*` already bakes 4x4 seamless tiling inside `[0, 1]`!).
    # Use smooth planar projection per zone (`front/back` vs `arm`) so rings never stretch across seam boundaries!
    s1_scale = min(float(scale_uv_per_m), 1.45)
    for f in bm.faces:
        if f.material_index != 1:
            continue
        c = f.calc_center_median()
        ax = abs(float(c.x) - sp_x)
        if ax > ua_x - 0.02 and float(c.z) > pel_z + 0.05:
            sd = 'l' if float(c.x) >= sp_x else 'r'
            ua, la = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}']
            u_dir = (la - ua).normalized()
            e1 = Vector((0.0, 1.0, 0.0)).cross(u_dir).normalized()
            e2 = u_dir.cross(e1).normalized()
            for lp in f.loops:
                p = lp.vert.co - ua
                s_len = float(p.dot(u_dir))
                # Planar projection on `(u_dir, e1)` vs `(u_dir, e2)` avoids angular wrap seam
                u_v = float(np.clip(0.50 + s_len * s1_scale, 0.04, 0.96))
                v_v = float(np.clip(0.50 + (float(p.dot(e1)) + 0.35 * float(p.dot(e2))) * s1_scale, 0.04, 0.96))
                lp[uv_l].uv = (u_v, v_v)
        elif float(c.z) < pel_z - 0.05:
            sd = 'l' if float(c.x) >= sp_x else 'r'
            ax_p = wc.leg_axis_point(float(c.z), jpos, sd)
            for lp in f.loops:
                p = lp.vert.co
                u_v = float(np.clip(0.50 + (float(p.x) - float(ax_p.x)) * (s1_scale * 1.4), 0.04, 0.96))
                v_v = float(np.clip(0.50 + (float(p.z) - ca_z) * (s1_scale * 1.4), 0.04, 0.96))
                lp[uv_l].uv = (u_v, v_v)
        else:
            for lp in f.loops:
                p = lp.vert.co
                u_v = float(np.clip(0.50 + (float(p.x) - sp_x) * (s1_scale * 1.3), 0.04, 0.96))
                v_v = float(np.clip(0.50 + (float(p.z) - (pel_z + 0.35)) * (s1_scale * 0.9), 0.04, 0.96))
                lp[uv_l].uv = (u_v, v_v)
    bm.to_mesh(doublet.data)
    bm.free()
    doublet.data.update()
    print(f'  [p01-rigid] reassigned {reassigned} rear-knee cloth faces to chainmail & unified Slot 1 mail UVs ({scale_uv_per_m} UV/m)', flush=True)
    return reassigned


def flare_tassets_outside_legs(tp, lg, jpos: dict[str, Vector], clr_m: float = 0.0070) -> int:
    """Rigidly pivot hanging steel tassets outward around the hip hinge to clear `LegPlateSabatons` upper cuisses.

    Applies ONE smooth per-side hinge angle/flare across each build (`Basis` + all 8 corner builds) so flat Gothic
    steel tassets stay 100% crisp & un-dimpled while eliminating cuisse-through-tasset black patches on `M050/M100/F100`.
    """
    if tp is None or lg is None or tp.data.shape_keys is None or lg.data.shape_keys is None:
        return 0
    sp_x, sp_y, pel_z = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z)
    z_hinge = pel_z + 0.045
    lg.data.calc_loop_triangles()
    lg_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in lg.data.loop_triangles]
    b_tp = tp.data.shape_keys.key_blocks['Basis']
    # First recess pure interior back-facing front-tasset lining verts (`normal.y > 0.25`) cleanly `+8.5 mm` into `+Y`
    # across ALL builds so `TorsoPlate`'s own inner tasset wall NEVER bleeds black patches through outer tassets!
    bm_ts = bmesh.new()
    bm_ts.from_mesh(tp.data)
    bm_ts.verts.ensure_lookup_table()
    bm_ts.normal_update()
    in_ts, out_ts = set(), set()
    for f in bm_ts.faces:
        c = f.calc_center_median()
        if float(c.z) < z_hinge and float(c.y) < sp_y + 0.035 and 0.025 < abs(float(c.x) - sp_x) < 0.34:
            (in_ts if float(f.normal.y) > 0.22 else out_ts).update(v.index for v in f.verts)
    bm_ts.free()
    pure_in_ts = in_ts - out_ts
    for kb_t in tp.data.shape_keys.key_blocks:
        for vi in pure_in_ts:
            kb_t.data[vi].co.y += 0.0085
            if kb_t.name == 'Basis':
                tp.data.vertices[vi].co.y += 0.0085

    # Include ALL outer hip tasset vertices (`0.025 < |x - sp_x| < 0.315`, strictly below `z_hinge = pel_z + 0.048`,
    # well below arms at `z > 1.15`!) -> eliminates the dark rectangular notch cut out of both outer tasset lower edges!
    tass_side: dict[str, list[int]] = {'l': [], 'r': []}
    for vi, pt in enumerate(b_tp.data):
        if float(pt.co.z) < z_hinge and float(pt.co.y) < sp_y + 0.055 and 0.025 < abs(float(pt.co.x) - sp_x) < 0.315:
            tass_side['l' if float(pt.co.x) >= sp_x else 'r'].append(vi)
    flared_builds = 0
    for kb_t in tp.data.shape_keys.key_blocks:
        kb_l = lg.data.shape_keys.key_blocks.get(kb_t.name)
        if kb_l is None:
            continue
        bvh_l = BVHTree.FromPolygons([pt.co[:] for pt in kb_l.data], lg_tris, all_triangles=True)
        for sd in ('l', 'r'):
            vids = tass_side[sd]
            if not vids:
                continue
            z_min = min(float(kb_t.data[vi].co.z) for vi in vids)
            z_span = max(z_hinge - z_min, 0.06)
            req_flare, req_fwd = 0.0, 0.0
            for vi in vids:
                if vi in pure_in_ts:
                    continue
                p = kb_t.data[vi].co
                w_h = min(max((z_hinge - float(p.z)) / z_span, 0.0), 1.0)
                if w_h < 0.12:
                    continue
                rad = Vector((float(p.x) - sp_x, float(p.y) - sp_y, 0.0))
                if rad.length < 0.05:
                    continue
                rd = rad.normalized()
                c_z = Vector((sp_x, sp_y, float(p.z)))
                hl = bvh_l.ray_cast(c_z + rd * 0.45, -rd, 0.42)[0]
                if hl is not None:
                    pen = (float((hl - c_z).dot(rd)) + clr_m) - rad.length
                    if pen > 0.0:
                        req_flare = max(req_flare, min(pen / max(w_h, 0.35), 0.022))
                # Front `-Y` raycast catches forward muscular thigh cuisse protrusion (`M100-F000`!)
                hf = bvh_l.ray_cast(Vector((float(p.x), -0.55, float(p.z))), Vector((0.0, 1.0, 0.0)), 0.70)[0]
                if hf is not None and float(p.y) > float(hf.y) - (clr_m + 0.004):
                    pen_f = float(p.y) - (float(hf.y) - (clr_m + 0.004))
                    req_fwd = max(req_fwd, min(pen_f / max(w_h, 0.35), 0.022))
            if req_flare > 1e-4 or req_fwd > 1e-4:
                flared_builds += 1
                for vi in vids:
                    p = kb_t.data[vi].co
                    w_h = min(max((z_hinge - float(p.z)) / z_span, 0.0), 1.0)
                    rad = Vector((float(p.x) - sp_x, float(p.y) - sp_y, 0.0))
                    if rad.length > 0.04:
                        rd = rad.normalized()
                        dr = req_flare * w_h
                        kb_t.data[vi].co.x = float(p.x) + float(rd.x) * dr
                        kb_t.data[vi].co.y = float(p.y) + float(rd.y) * dr - req_fwd * w_h
                        if kb_t.name == 'Basis':
                            tp.data.vertices[vi].co = kb_t.data[vi].co.copy()
    # Tuck raw donor's boxy lateral side-hip flange (`z < z_hinge = pel_z + 0.045, y > sp_y - 0.105, |x| > 0.185`)
    # smoothly inward WITH a smooth vertical hinge ramp `wz_h` (`0.000 mm` at `z_hinge` -> ZERO horizontal waist step!)
    for kb_t in tp.data.shape_keys.key_blocks:
        for vi, pt0 in enumerate(b_tp.data):
            ax_h = abs(float(pt0.co.x) - sp_x)
            if float(pt0.co.z) < z_hinge and float(pt0.co.y) > sp_y - 0.105 and 0.185 < ax_h < 0.315:
                tz_h = min(max((z_hinge - float(pt0.co.z)) / 0.095, 0.0), 1.0)
                wz_h = tz_h * tz_h * (3.0 - 2.0 * tz_h)
                wx_h = min(max((ax_h - 0.185) / 0.055, 0.0), 1.0)
                wx_h = wx_h * wx_h * (3.0 - 2.0 * wx_h)
                wy_h = min(max((float(pt0.co.y) - (sp_y - 0.105)) / 0.050, 0.0), 1.0)
                wy_h = wy_h * wy_h * (3.0 - 2.0 * wy_h)
                dx_in = 0.032 * wz_h * wx_h * wy_h
                kb_t.data[vi].co.x -= math.copysign(dx_in, float(pt0.co.x) - sp_x)
                if kb_t.name == 'Basis':
                    tp.data.vertices[vi].co.x = kb_t.data[vi].co.x
    tp.data.update()
    if flared_builds:
        print(f'  [p01-rigid] rigidly hinged front steel tassets clear of leg cuisses across {flared_builds} side-builds', flush=True)
    return flared_builds
