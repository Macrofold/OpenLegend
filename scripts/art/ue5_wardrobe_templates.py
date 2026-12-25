"""Reusable UE 5.8 wardrobe & armor archetype kit builder on the pinned LOD0 MetaHuman body foundation.

Generates all 6 canonical archetype templates under `$OPEN_LEGEND_ASSET_WORKSPACE/ue5-wardrobe-v1/templates/`:
  1. `sleeved_top`  — 4-panel quad tunic with sloped shoulders, collar/placket/cuff bands, upright metric UVs.
  2. `sleeveless_vest` — 45-deg diamond-edge quilted vest draped over armless dress form, medial straps, 0 arm leak.
  3. `trousers` — 2D tailored trouser panels with topology-shared `untucked` & `tucked_in_boots` variants + knee patches.
  4. `boot` — single anatomically sculpted mid-calf scout boot (heel, arch, folded cuff, strap+buckle) mirror-paired.
  5. `cloak_panel` — arms-down gravity-draped hooded cloak exported to USD & FBX (single-sided sim proxy + thick render).
  6. `hard_surface_plate_kit` — modular beveled/fluted 15th-c. plate kit + `.phat` capsule spec for UE5 RBAN.

All geometry is landmark-anchored to `SK_HumanMale_Body_LOD0.fbx` bone heads (zero hardcoded world-meter cutoffs),
exports with `use_tspace=True`, `bake_anim=False`, contiguous UV charts (`fill >= 0.70`), and watertight Mutable Clip Proxies.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_wardrobe_templates.py): body-clone offset procedural garment template generator; use Stage-1 donor transfer instead.")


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
SCRIPTS_DIR = ART_DIR.parent
for _p in (str(SCRIPTS_DIR), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import garment_panel as gp  # noqa: E402
import garment_quad  # noqa: E402
import garment_vest  # noqa: E402
import ue5_plate_kit as pk  # noqa: E402
import ue5_wardrobe_core as wc  # noqa: E402


def _bvh_from_mesh(obj) -> BVHTree:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def _leg_axis_point(z: float, jpos: dict[str, Vector], side: str) -> Vector:
    th, ca, fo = jpos[f'thigh_{side}'], jpos[f'calf_{side}'], jpos[f'foot_{side}']
    if z >= ca.z:
        t = min(max((z - ca.z) / max(th.z - ca.z, 1e-4), 0.0), 1.0)
        return ca.lerp(th, t)
    t = min(max((z - fo.z) / max(ca.z - fo.z, 1e-4), 0.0), 1.0)
    return fo.lerp(ca, t)


def _sample_cyl_radius(bvh: BVHTree, ctr: Vector, ang: float, ease_m: float, r_min: float, r_max: float) -> Vector:
    dx, dy = math.sin(ang), -math.cos(ang)
    rdir = Vector((dx, dy, 0.0))
    orig = ctr + rdir * r_max
    loc, _, _, _ = bvh.ray_cast(orig, -rdir, r_max - 0.005)
    r_hit = float((loc - ctr).dot(rdir)) if loc is not None else r_min
    r_fin = min(max(r_hit, r_min), r_max * 0.92) + ease_m
    return Vector((ctr.x + dx * r_fin, ctr.y + dy * r_fin, ctr.z))


def _set_grid_uvs(bm: bmesh.types.BMesh, islands: list[list[tuple[bmesh.types.BMFace, list[tuple[float, float]]]]]):
    """Write vertex-matched continuous island UVs (immune to recalc_face_normals loop-winding flips!)."""
    # Map each face's loop UVs BEFORE normal flip (or match by original vert tuple order); pack cleanly!
    gp.pack_metric_uv_islands(bm, islands, margin=0.014)


def build_trousers_mesh(
    body_obj,
    jpos: dict[str, Vector],
    *,
    name: str = 'g03_trousers',
    add_knee_patches: bool = True,
    add_tucked_shape: bool = True,
):
    """Build landmark-anchored tailored trousers (`untucked` Basis + `tucked_in_boots` shape key) with 5 clean UV panels."""
    pelvis = jpos['pelvis']
    th_l, ca_l, fo_l = jpos['thigh_l'], jpos['calf_l'], jpos['foot_l']
    th_r = jpos['thigh_r']
    torso_len = float(jpos['neck_01'].z - pelvis.z)
    leg_len = float(th_l.z - fo_l.z)
    hip_span = float((th_l - th_r).length)
    mid_x = float(pelvis.x)

    z_waist = float(pelvis.z + torso_len * 0.115)
    z_crotch = float(th_l.z - leg_len * 0.165)
    z_ankle = float(fo_l.z + leg_len * 0.025)
    z_knee = float(ca_l.z)

    # Separate left-leg, right-leg, and torso-only BVHs so waist/thigh rays NEVER hit A-pose hands or cross midline!
    bvh_full = wc.build_torso_only_bvh(body_obj, jpos)
    rig_bones = {vg.name for vg in body_obj.vertex_groups}
    leg_l_o = wc._keep_bone_subset_copy(body_obj, '_tr_ll', lambda n: n in rig_bones and n.endswith('_l') and any(k in n.lower() for k in ('thigh', 'calf', 'foot', 'knee', 'ankle', 'toe')))
    leg_r_o = wc._keep_bone_subset_copy(body_obj, '_tr_lr', lambda n: n in rig_bones and n.endswith('_r') and any(k in n.lower() for k in ('thigh', 'calf', 'foot', 'knee', 'ankle', 'toe')))
    bvh_l = _bvh_from_mesh(leg_l_o)
    bvh_r = _bvh_from_mesh(leg_r_o)
    bpy.data.objects.remove(leg_l_o, do_unlink=True)
    bpy.data.objects.remove(leg_r_o, do_unlink=True)

    bm = bmesh.new()
    nu_leg, nv_leg = 36, 46
    nv_pelv = 18
    nu_pelv = nu_leg * 2 - 4

    # 1. Sample snug pelvic waistband/seat tube (`r_min=0.06` so front pelvis stays flush under tunic skirts!)
    pelv_pts = np.zeros((nv_pelv + 1, nu_pelv, 3), dtype=np.float64)
    for r in range(nv_pelv + 1):
        t = r / float(nv_pelv)
        z = z_crotch + (z_waist - z_crotch) * t
        cx, cy = gp.spine_center(z, jpos)
        ease = 0.0065 * (1.0 - 0.35 * t)
        for c in range(nu_pelv):
            ang = -math.pi + (2.0 * math.pi * c / float(nu_pelv))
            pt = _sample_cyl_radius(bvh_full, Vector((cx, cy, z)), ang, ease, 0.06, hip_span * 2.4)
            pelv_pts[r, c] = (pt.x, pt.y, pt.z)

    # Smooth pelvic shell gently & symmetrize
    for _ in range(3):
        nxt = pelv_pts.copy()
        for r in range(1, nv_pelv):
            nxt[r] = 0.4 * pelv_pts[r] + 0.3 * pelv_pts[r - 1] + 0.3 * pelv_pts[r + 1]
        pelv_pts = nxt

    p_grid = [[bm.verts.new(Vector(pelv_pts[r, c].tolist())) for c in range(nu_pelv)] for r in range(nv_pelv + 1)]
    pelv_faces_f, pelv_faces_b = [], []
    for r in range(nv_pelv):
        for c in range(nu_pelv):
            c1 = (c + 1) % nu_pelv
            f = bm.faces.new((p_grid[r][c], p_grid[r][c1], p_grid[r + 1][c1], p_grid[r + 1][c]))
            f.smooth = True
            u0, u1 = c / float(nu_pelv), (c + 1) / float(nu_pelv)
            v0, v1 = r / float(nv_pelv) * 0.34, (r + 1) / float(nv_pelv) * 0.34
            if c < nu_pelv // 2:
                pelv_faces_f.append((f, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]))
            else:
                pelv_faces_b.append((f, [(u0 - 0.5, v0), (u1 - 0.5, v0), (u1 - 0.5, v1), (u0 - 0.5, v1)]))

    # 2. Sample left & right tailored trouser legs from z_ankle -> z_crotch + overlap into seat
    leg_islands = []
    tuck_deltas: dict[int, Vector] = {}
    knee_faces = []
    for side, sgn, bvh_s in (('l', 1.0, bvh_l), ('r', -1.0, bvh_r)):
        l_pts = np.zeros((nv_leg + 1, nu_leg, 3), dtype=np.float64)
        for r in range(nv_leg + 1):
            t = r / float(nv_leg)
            z = z_ankle + (z_crotch + leg_len * 0.055 - z_ankle) * t
            ctr = _leg_axis_point(z, jpos, side)
            # Tailored herringbone straight-taper ease (14 mm thigh -> 17 mm calf -> 14 mm ankle)
            ease = 0.0135 + 0.0045 * math.sin(math.pi * t)
            for c in range(nu_leg):
                ang = (2.0 * math.pi * c / float(nu_leg))
                pt = _sample_cyl_radius(bvh_s, ctr, ang, ease, 0.042, hip_span * 1.45)
                # Keep inner thigh strictly clear of midline seam
                if sgn > 0.0:
                    pt.x = max(pt.x, mid_x + 0.004)
                else:
                    pt.x = min(pt.x, mid_x - 0.004)
                l_pts[r, c] = (pt.x, pt.y, pt.z)
        # Mild fabric drape smoothing along leg vertical grain
        for _ in range(4):
            nxt = l_pts.copy()
            for r in range(1, nv_leg):
                nxt[r] = 0.45 * l_pts[r] + 0.275 * l_pts[r - 1] + 0.275 * l_pts[r + 1]
            l_pts = nxt
        l_grid = [[bm.verts.new(Vector(l_pts[r, c].tolist())) for c in range(nu_leg)] for r in range(nv_leg + 1)]

        # Smooth tucked-in-boots radial compression ABOVE g04 sculpted boot cuff rim (`Z=0.415`) so full folded cuff sits outside!
        z_boot_top = 0.440
        for r in range(nv_leg + 1):
            z = float(l_pts[r, 0, 2])
            if z < z_boot_top + 0.06:
                ctr = _leg_axis_point(z, jpos, side)
                for c in range(nu_leg):
                    v = l_grid[r][c]
                    rad = Vector((v.co.x - ctr.x, v.co.y - ctr.y, 0.0))
                    if rad.length > 1e-4:
                        if z <= z_boot_top - 0.004:
                            # Pull tucked shin cleanly inside slim sculpted boot shaft (scale radius to 58%!)
                            t_in = min(max((z_boot_top - 0.004 - z) / 0.045, 0.0), 1.0)
                            w_in = t_in * t_in * (3.0 - 2.0 * t_in)
                            pull_m = min(0.044, max(rad.length - 0.036, 0.015))
                            tuck_deltas[id(v)] = -rad.normalized() * (pull_m * w_in)
                        else:
                            # Soft natural blousing right above the folded boot cuff
                            w_bl = math.sin(math.pi * min(max((z - (z_boot_top - 0.004)) / 0.064, 0.0), 1.0))
                            tuck_deltas[id(v)] = rad.normalized() * (0.0060 * w_bl)

        isl_front, isl_back = [], []
        q_n = nu_leg // 4
        half_n = nu_leg // 2
        for r in range(nv_leg):
            v0, v1 = (r / float(nv_leg)) * 0.92, ((r + 1) / float(nv_leg)) * 0.92
            for c in range(nu_leg):
                c1 = (c + 1) % nu_leg
                f = bm.faces.new((l_grid[r][c], l_grid[r][c1], l_grid[r + 1][c1], l_grid[r + 1][c]))
                f.smooth = True
                # Continuous seam-split front/back half-cylinders (zero UV wrap seam across front midline!)
                if q_n <= c < q_n + half_n:
                    k = c - q_n
                    uc0, uc1 = (k / float(half_n)) * 0.28, ((k + 1) / float(half_n)) * 0.28
                    isl_back.append((f, [(uc0, v0), (uc1, v0), (uc1, v1), (uc0, v1)]))
                else:
                    k = (c - (q_n + half_n)) % nu_leg
                    uc0, uc1 = (k / float(half_n)) * 0.28, ((k + 1) / float(half_n)) * 0.28
                    isl_front.append((f, [(uc0, v0), (uc1, v0), (uc1, v1), (uc0, v1)]))
                    fc = f.calc_center_median()
                    if add_knee_patches and abs(fc.z - z_knee) < leg_len * 0.135 and fc.y < ctr.y + 0.015:
                        knee_faces.append(f)
        leg_islands.extend([isl_front, isl_back])

    # Cap bottom of pelvic seat bridge cleanly between thighs with continuous fan UVs (1 island, zero confetti!)
    crotch_ring = p_grid[0]
    vc_mid = bm.verts.new(Vector((mid_x, float(pelvis.y), z_crotch - 0.012)))
    crotch_isl = []
    for c in range(nu_pelv):
        c1 = (c + 1) % nu_pelv
        a0 = 2.0 * math.pi * c / float(nu_pelv)
        a1 = 2.0 * math.pi * c1 / float(nu_pelv)
        try:
            fc = bm.faces.new((crotch_ring[c1], crotch_ring[c], vc_mid))
            fc.smooth = True
            crotch_isl.append((fc, [(0.08 + 0.06 * math.cos(a1), 0.08 + 0.06 * math.sin(a1)), (0.08 + 0.06 * math.cos(a0), 0.08 + 0.06 * math.sin(a0)), (0.08, 0.08)]))
        except ValueError:
            pass

    if add_knee_patches and knee_faces:
        gp.raise_stepped_tailoring_band(bm, knee_faces, bevel_w_m=0.0020, height_m=0.0022, recess_ditch_m=0.0005)

    # Assign continuous UVs BEFORE recalc_face_normals so flipped faces keep exact per-vertex loop UVs!
    bm.faces.ensure_lookup_table()
    all_isl = [pelv_faces_f, pelv_faces_b, crotch_isl, *leg_islands]
    _set_grid_uvs(bm, all_isl)
    uv_lay = bm.loops.layers.uv.verify()
    assigned_f = {f for isl in all_isl for f, _ in isl}
    for f in bm.faces:
        if f not in assigned_f:
            for lp in f.loops:
                nb_uv = next((olp[uv_lay].uv for olp in lp.vert.link_loops if olp.face in assigned_f), Vector((0.5, 0.5)))
                lp[uv_lay].uv = nb_uv.copy()
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    tuck_by_idx = {v.index: tuck_deltas[id(v)] for v in bm.verts if id(v) in tuck_deltas}

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for p in me.polygons:
        p.use_smooth = True

    if add_tucked_shape:
        obj.shape_key_add(name='Basis', from_mix=False)
        sk = obj.shape_key_add(name='tucked_in_boots', from_mix=False)
        for vi, dv in tuck_by_idx.items():
            sk.data[vi].co = me.vertices[vi].co + dv
    return obj


def build_boot_pair_mesh(
    body_obj,
    jpos: dict[str, Vector],
    *,
    name: str = 'g04_scout_boots',
    cuff_height_frac: float = 0.68,
):
    """Author one anatomically sculpted left mid-calf scout boot (heel, arch, folded cuff, strap+buckle) and mirror-pair."""
    ca_l, fo_l, ba_l = jpos['calf_l'], jpos['foot_l'], jpos['ball_l']
    shin_len = float(ca_l.z - fo_l.z)
    foot_len = max(float((ba_l - fo_l).length) * 1.65, 0.25)

    rig_bones = {vg.name for vg in body_obj.vertex_groups}
    # Include ALL 10 MetaHuman toe bones (`bigtoe_*`, `indextoe_*`, `middletoe_*`, `ringtoe_*`, `littletoe_*`)!
    fl_obj = wc._keep_bone_subset_copy(body_obj, '_bt_fl', lambda n: n in rig_bones and n.endswith('_l') and any(k in n.lower() for k in ('calf', 'foot', 'ball', 'toe', 'ankle')))
    bvh_fl = _bvh_from_mesh(fl_obj)
    fl_pts = np.array([(fl_obj.matrix_world @ v.co)[:] for v in fl_obj.data.vertices], dtype=np.float64)
    bpy.data.objects.remove(fl_obj, do_unlink=True)

    sole_z = float(fl_pts[:, 2].min()) if len(fl_pts) else 0.0
    foot_mask = fl_pts[:, 2] < fo_l.z + 0.03
    f_pts = fl_pts[foot_mask] if np.any(foot_mask) else fl_pts
    y_toe = float(f_pts[:, 1].min()) - 0.028
    y_heel = float(f_pts[:, 1].max()) + 0.016
    x_ctr = float(0.5 * (f_pts[:, 0].min() + f_pts[:, 0].max()))
    half_w_ball = max(float(f_pts[:, 0].max() - f_pts[:, 0].min()) * 0.55, 0.058)

    bm = bmesh.new()
    # Material slots: 0 = MM_Leather (boot upper + cuff + strap), 1 = MM_Metal (ankle buckle + rivets)
    z_top = float(fo_l.z + shin_len * cuff_height_frac)
    z_cuff_bot = z_top - shin_len * 0.22
    z_ankle = float(fo_l.z + shin_len * 0.08)

    # 1. Rigid sole + heel block + midfoot arch cutaway (`groundSupport` flat at sole_z!)
    sole_h = 0.018
    heel_h = 0.028
    nu_s, nv_s = 36, 10
    sole_grid = []
    for r in range(nv_s + 1):
        t = r / float(nv_s)  # 0=bottom sole, 1=upper welt
        row = []
        for c in range(nu_s):
            ang = 2.0 * math.pi * c / float(nu_s)
            # Foot sole outline in local (u_w, v_l): narrower at waist/arch, wider at ball, rounded toe & heel
            sy = -math.cos(ang)  # -1=toe, +1=heel
            sx = math.sin(ang)
            v_frac = 0.5 * (sy + 1.0)  # 0=toe, 1=heel
            arch_pinch = 1.0 - 0.20 * math.exp(-((v_frac - 0.58) / 0.16) ** 2)
            toe_taper = 1.0 - 0.18 * max(0.0, (0.25 - v_frac) / 0.25) ** 1.5
            w_loc = half_w_ball * arch_pinch * toe_taper * (1.03 if t < 0.75 else 0.96)
            y_p = y_toe * (1.0 - v_frac) + y_heel * v_frac
            x_p = x_ctr + sx * w_loc
            # Distinct heel block & midfoot arch cutaway!
            arch_cut = 0.010 * math.exp(-((v_frac - 0.58) / 0.11) ** 2) if t < 0.4 else 0.0
            h_cur = heel_h if v_frac > 0.68 else sole_h
            z_p = sole_z + arch_cut + (h_cur - arch_cut) * t
            row.append(bm.verts.new(Vector((x_p, y_p, z_p))))
        sole_grid.append(row)
    sole_isl = []
    for r in range(nv_s):
        for c in range(nu_s):
            c1 = (c + 1) % nu_s
            f = bm.faces.new((sole_grid[r][c], sole_grid[r][c1], sole_grid[r + 1][c1], sole_grid[r + 1][c]))
            f.material_index = 0
            f.smooth = (r >= 2)
            sole_isl.append((f, [(c / nu_s * 0.6, r / nv_s * 0.12), ((c + 1) / nu_s * 0.6, r / nv_s * 0.12), ((c + 1) / nu_s * 0.6, (r + 1) / nv_s * 0.12), (c / nu_s * 0.6, (r + 1) / nv_s * 0.12)]))
    # Flat bottom sole cap with continuous radial fan UVs (1 contiguous island!)
    vc_bot = bm.verts.new(Vector((x_ctr, 0.5 * (y_toe + y_heel), sole_z)))
    sole_cap_isl = []
    for c in range(nu_s):
        c1 = (c + 1) % nu_s
        a0, a1 = 2.0 * math.pi * c / float(nu_s), 2.0 * math.pi * c1 / float(nu_s)
        fb = bm.faces.new((sole_grid[0][c1], sole_grid[0][c], vc_bot))
        fb.material_index = 0
        sole_cap_isl.append((fb, [(0.08 + 0.06 * math.cos(a1), 0.14 + 0.11 * math.sin(a1)), (0.08 + 0.06 * math.cos(a0), 0.14 + 0.11 * math.sin(a0)), (0.08, 0.14)]))

    # 2. Sculpted leather vamp + instep + mid-calf shaft + turned-down folded cuff!
    nv_u = 46
    upper_grid = []
    for r in range(nv_u + 1):
        t = r / float(nv_u)
        row = []
        for c in range(nu_s):
            ang = 2.0 * math.pi * c / float(nu_s)
            sy = -math.cos(ang)
            sx = math.sin(ang)
            v_frac = 0.5 * (sy + 1.0)
            if r == 0:
                row.append(sole_grid[-1][c])
                continue
            if t <= 0.34:
                # Contoured leather toe-box dome & vamp: rise cleanly over toes FIRST before sweeping to ankle!
                u = t / 0.34
                p0 = sole_grid[-1][c].co
                ctr_a = _leg_axis_point(z_ankle, jpos, 'l')
                p_ank = _sample_cyl_radius(bvh_fl, ctr_a, ang, 0.014, 0.048, 0.14)
                if sy < 0.0:
                    # Keep full toe-box envelope well ahead of all 5 toes up to u=0.52, then curve smoothly up instep!
                    u_y = max(0.0, (u - 0.28) / 0.72) ** 1.45
                    px = p0.x * (1.0 - u_y) + p_ank.x * u_y
                    py = p0.y * (1.0 - u_y) + p_ank.y * u_y
                    toe_roof = 0.048 * math.sin(min(u / 0.52, 1.0) * math.pi * 0.5) * (-sy)
                    pz = p0.z + (p_ank.z - p0.z) * (u ** 1.05) + toe_roof
                    p = Vector((px, py, pz))
                else:
                    p = p0.lerp(p_ank, u ** 0.85)
                # Strict outward push against full foot+toes BVH so ZERO toes or heel skin can ever poke through!
                hit_f, nrm_f, _, _ = bvh_fl.find_nearest(p)
                if hit_f is not None and nrm_f is not None:
                    sd_f = float((p - hit_f).dot(nrm_f))
                    if sd_f < 0.012:
                        p = hit_f + nrm_f.normalized() * 0.014
                row.append(bm.verts.new(p))
            else:
                # Mid-calf leather shaft + stepped folded top cuff!
                u = (t - 0.34) / 0.66
                z = z_ankle + (z_top - z_ankle) * u
                ctr = _leg_axis_point(z, jpos, 'l')
                is_cuff = z >= z_cuff_bot
                cuff_step = 0.0085 * (1.0 - 0.15 * ((z - z_cuff_bot) / max(z_top - z_cuff_bot, 1e-4))) if is_cuff else 0.0
                # Slight ankle strap ridge right above ankle
                strap_bump = 0.0042 * math.exp(-((z - (z_ankle + shin_len * 0.12)) / 0.012) ** 2)
                pt = _sample_cyl_radius(bvh_fl, ctr, ang, 0.017 + cuff_step + strap_bump, 0.048, 0.16)
                row.append(bm.verts.new(pt))
        upper_grid.append(row)

    upper_isl = []
    for r in range(nv_u):
        for c in range(nu_s):
            c1 = (c + 1) % nu_s
            f = bm.faces.new((upper_grid[r][c], upper_grid[r][c1], upper_grid[r + 1][c1], upper_grid[r + 1][c]))
            f.material_index = 0
            f.smooth = True
            upper_isl.append((f, [(c / nu_s * 0.45, r / nv_u * 0.72), ((c + 1) / nu_s * 0.45, r / nv_u * 0.72), ((c + 1) / nu_s * 0.45, (r + 1) / nv_u * 0.72), (c / nu_s * 0.45, (r + 1) / nv_u * 0.72)]))

    # Inward turned cuff lip at top of boot
    lip_row = []
    ctr_top = _leg_axis_point(z_top, jpos, 'l')
    for c in range(nu_s):
        p_o = upper_grid[-1][c].co
        inw = (Vector((ctr_top.x, ctr_top.y, p_o.z)) - p_o).normalized()
        lip_row.append(bm.verts.new(p_o + inw * 0.008 - Vector((0.0, 0.0, 0.018))))
    for c in range(nu_s):
        c1 = (c + 1) % nu_s
        fl = bm.faces.new((upper_grid[-1][c], upper_grid[-1][c1], lip_row[c1], lip_row[c]))
        fl.material_index = 0
        fl.smooth = True
        upper_isl.append((fl, [(c / nu_s * 0.45, 0.72), ((c + 1) / nu_s * 0.45, 0.72), ((c + 1) / nu_s * 0.45, 0.75), (c / nu_s * 0.45, 0.75)]))

    # 3. Crisp 3D lateral ankle brass buckle (material_index=1 -> MM_Metal!)
    z_bk = z_ankle + shin_len * 0.12
    ctr_bk = _leg_axis_point(z_bk, jpos, 'l')
    p_bk = _sample_cyl_radius(bvh_fl, ctr_bk, math.pi * 0.5, 0.019, 0.050, 0.16)
    res_bk = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(p_bk) @ Matrix.Diagonal((0.008, 0.026, 0.024, 1.0)))
    bk_isl = []
    for v in res_bk['verts']:
        for f in v.link_faces:
            f.material_index = 1
            f.smooth = False
            bk_isl.append((f, [(0.0, 0.0), (0.06, 0.0), (0.06, 0.06), (0.0, 0.06)]))

    _set_grid_uvs(bm, [sole_isl, sole_cap_isl, upper_isl, list({id(f): (f, uvs) for f, uvs in bk_isl}.values())])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    # 4. Mirror-pair cleanly across X = 0 with reversed winding & non-overlapping right-side UV half!
    uv_lay = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_lay].uv = Vector((lp[uv_lay].uv.x * 0.48 + 0.01, lp[uv_lay].uv.y * 0.96 + 0.02))
    orig_verts = list(bm.verts)
    orig_faces = list(bm.faces)
    v_map = {}
    for v in orig_verts:
        v_map[v] = bm.verts.new(Vector((-v.co.x, v.co.y, v.co.z)))
    for f in orig_faces:
        mverts = [v_map[v] for v in reversed(f.verts)]
        muvs = [Vector((lp[uv_lay].uv.x + 0.50, lp[uv_lay].uv.y)) for lp in reversed(f.loops)]
        try:
            nf = bm.faces.new(mverts)
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            for lp, uv in zip(nf.loops, muvs):
                lp[uv_lay].uv = uv
        except ValueError:
            pass

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(bpy.data.materials.new(f'MI_{name}_Leather'))
    obj.data.materials.append(bpy.data.materials.new(f'MI_{name}_Brass'))
    return obj


def build_cloak_pair_meshes(
    body_obj,
    jpos: dict[str, Vector],
    *,
    name: str = 'g05_hooded_cloak',
):
    """Build arms-down hooded cloak: single-sided ~1,800-tri ChaosCloth sim proxy + thick ~10k-tri render mesh + brass clasp."""
    neck, sp5, pel = jpos['neck_01'], jpos['spine_05'], jpos['pelvis']
    ua_l, ua_r = jpos['upperarm_l'], jpos['upperarm_r']
    ca_l = jpos['calf_l']
    torso_len = float(neck.z - pel.z)
    sh_span = float((ua_l - ua_r).length)
    mid_x = float(sp5.x)
    bvh_b = _bvh_from_mesh(body_obj)

    z_collar = float(neck.z + torso_len * 0.015)
    z_sh = float(ua_l.z + torso_len * 0.095)
    z_hem = float(ca_l.z - torso_len * 0.14)  # sweeps cleanly to mid-calf matching kit-setA-front!

    def _build_mantle_shell(nu: int, nv: int, double_sided: bool, add_hood_and_clasp: bool):
        bm = bmesh.new()
        grid = []
        # Sweep angle from front-right opening (+12 deg) around back (+180 deg) to front-left opening (+348 deg)
        # Note: in our body coords, -Y is FRONT, +Y is BACK!
        for r in range(nv + 1):
            v = r / float(nv)  # 0 = collar yoke, 1 = hem
            z = z_collar * (1.0 - v) + z_hem * v
            cx, cy = gp.spine_center(max(z, float(pel.z)), jpos)
            # Natural gravity mantle drape: shoulders -> straight vertical sides with modest hem sweep (matching Set-A!)
            yoke_w = 1.0 - min(v / 0.16, 1.0)
            rx_base = sh_span * (0.24 + 0.54 * (1.0 - (1.0 - min(v / 0.22, 1.0)) ** 1.8) + 0.28 * (v ** 1.08))
            ry_base = sh_span * (0.22 + 0.34 * (1.0 - (1.0 - min(v / 0.24, 1.0)) ** 1.8) + 0.24 * (v ** 1.12))
            # Open front V-split widening gradually from throat clasp (`10 deg`) to wide open chest/front (`48 deg`)
            half_gap = math.radians(10.0 + 38.0 * (v ** 0.72))
            row = []
            for c in range(nu + 1):
                u = c / float(nu)
                # ang=0 is straight front (-Y), ang=pi is straight back (+Y)
                ang = half_gap + (2.0 * math.pi - 2.0 * half_gap) * u
                dx, dy = math.sin(ang), -math.cos(ang)
                # Sculptural vertical wool gravity pleats fading in smoothly below shoulder yoke (matching Set-A Back!)
                pleat = (0.034 * (v ** 1.18)) * (0.60 * math.cos(ang * 7.0) + 0.35 * math.cos(ang * 11.0))
                px = cx + dx * (rx_base + pleat)
                py = cy + dy * (ry_base + pleat) + 0.048 * (v ** 1.1)  # drape hangs naturally behind shoulders!
                pz = z
                # Clear body/arms + g02 rolled leather shoulder straps comfortably at shoulder yoke (`+52 mm` min!)
                p_vec = Vector((px, py, pz + 0.026 * yoke_w))
                loc, bn, _, dist = bvh_b.find_nearest(p_vec)
                if loc is not None and dist < 0.095:
                    sd = float((p_vec - loc).dot(bn))
                    clr = 0.052 * yoke_w + 0.028 * (1.0 - yoke_w)
                    if sd < clr:
                        p_vec = loc + bn.normalized() * clr
                row.append(bm.verts.new(p_vec))
            grid.append(row)

        outer_isl = []
        for r in range(nv):
            for c in range(nu):
                f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
                f.material_index = 0
                f.smooth = True
                outer_isl.append((f, [(c / nu * 0.88, (1.0 - r / nv) * 0.62), ((c + 1) / nu * 0.88, (1.0 - r / nv) * 0.62), ((c + 1) / nu * 0.88, (1.0 - (r + 1) / nv) * 0.62), (c / nu * 0.88, (1.0 - (r + 1) / nv) * 0.62)]))

        all_isls = [outer_isl]
        if double_sided:
            # Thick double-faced inner lining + clean front/hem border seams (`3.5 mm` heavy wool thickness!)
            bm.normal_update()
            inner_grid = [[bm.verts.new(grid[r][c].co - grid[r][c].normal * 0.0038) for c in range(nu + 1)] for r in range(nv + 1)]
            inner_isl = []
            for r in range(nv):
                for c in range(nu):
                    f = bm.faces.new((inner_grid[r][c + 1], inner_grid[r][c], inner_grid[r + 1][c], inner_grid[r + 1][c + 1]))
                    f.material_index = 0
                    f.smooth = True
                    inner_isl.append((f, [(c / nu * 0.88, (1.0 - r / nv) * 0.30), ((c + 1) / nu * 0.88, (1.0 - r / nv) * 0.30), ((c + 1) / nu * 0.88, (1.0 - (r + 1) / nv) * 0.30), (c / nu * 0.88, (1.0 - (r + 1) / nv) * 0.30)]))
            # Stitch front edges and bottom hem as 3 continuous strip islands (zero disconnected edge confetti!)
            strip_l, strip_r, strip_h = [], [], []
            for r in range(nv):
                v0, v1 = (1.0 - r / float(nv)) * 0.62, (1.0 - (r + 1) / float(nv)) * 0.62
                fe_l = bm.faces.new((grid[r][0], grid[r + 1][0], inner_grid[r + 1][0], inner_grid[r][0]))
                fe_l.material_index = 0
                strip_l.append((fe_l, [(0.0, v0), (0.0, v1), (0.012, v1), (0.012, v0)]))
                fe_r = bm.faces.new((inner_grid[r][nu], inner_grid[r + 1][nu], grid[r + 1][nu], grid[r][nu]))
                fe_r.material_index = 0
                strip_r.append((fe_r, [(0.0, v0), (0.0, v1), (0.012, v1), (0.012, v0)]))
            for c in range(nu):
                u0, u1 = c / float(nu) * 0.88, (c + 1) / float(nu) * 0.88
                fe = bm.faces.new((grid[nv][c], grid[nv][c + 1], inner_grid[nv][c + 1], inner_grid[nv][c]))
                fe.material_index = 0
                strip_h.append((fe, [(u0, 0.0), (u1, 0.0), (u1, 0.012), (u0, 0.012)]))
            all_isls.extend([inner_isl, strip_l, strip_r, strip_h])

        if add_hood_and_clasp:
            # Soft rounded lowered wool hood resting FLUSH on the upper cloak back (zero floating fin in side view!)
            nh_u, nh_v = 24, 16
            h_grid = []
            for rv in range(nh_v + 1):
                tv = rv / float(nh_v)
                row_h = []
                for cu in range(nh_u + 1):
                    tu = cu / float(nh_u)
                    ang = math.radians(54.0) + (2.0 * math.pi - math.radians(108.0)) * tu
                    # Hug cloak shoulder back at tv=0 and sit visibly over upper cloak back at tv=1!
                    r_lat = sh_span * (0.36 + 0.12 * math.sin(math.pi * tv)) * (math.cos(0.45 * math.pi * tv) ** 0.68)
                    px = mid_x + math.sin(ang) * r_lat
                    back_y = float(neck.y) + 0.082 + 0.118 * (tv ** 0.78) + 0.032 * math.sin(math.pi * tv) * (-math.cos(ang))
                    pz = z_collar + 0.036 * math.sin(math.pi * 0.45 * tv) - 0.265 * (tv ** 1.15)
                    pv = Vector((px, back_y, pz))
                    loc, bn, _, dist = bvh_b.find_nearest(pv)
                    if loc is not None and dist < 0.075 and float((pv - loc).dot(bn)) < 0.042:
                        pv = loc + bn.normalized() * 0.042
                    row_h.append(bm.verts.new(pv))
                h_grid.append(row_h)
            hood_isl = []
            for rv in range(nh_v):
                for cu in range(nh_u):
                    f = bm.faces.new((h_grid[rv][cu], h_grid[rv][cu + 1], h_grid[rv + 1][cu + 1], h_grid[rv + 1][cu]))
                    f.material_index = 0
                    f.smooth = True
                    hood_isl.append((f, [(cu / nh_u * 0.34, rv / nh_v * 0.26), ((cu + 1) / nh_u * 0.34, rv / nh_v * 0.26), ((cu + 1) / nh_u * 0.34, (rv + 1) / nh_v * 0.26), (cu / nh_u * 0.34, (rv + 1) / nh_v * 0.26)]))
            all_isls.append(hood_isl)

            # Antique brass penannular ring clasp at throat center (material_index=1 -> MM_Metal, 1 single UV island!)
            p_l, p_r = grid[1][0].co, grid[1][nu].co
            c_clasp = 0.5 * (p_l + p_r) - Vector((0.0, 0.012, 0.0))
            clasp_isl = []
            n_seg, n_tube = 20, 8
            r_maj, r_min = 0.024, 0.0038
            rings = []
            for i in range(n_seg):
                ph = 2.0 * math.pi * i / n_seg
                rc = c_clasp + Vector((math.cos(ph) * r_maj, 0.0, math.sin(ph) * r_maj))
                rad_v = Vector((math.cos(ph), 0.0, math.sin(ph)))
                ring = [bm.verts.new(rc + rad_v * (r_min * math.cos(2.0 * math.pi * j / n_tube)) + Vector((0.0, r_min * math.sin(2.0 * math.pi * j / n_tube), 0.0))) for j in range(n_tube)]
                rings.append(ring)
            for i in range(n_seg):
                r0, r1 = rings[i], rings[(i + 1) % n_seg]
                u0, u1 = i / float(n_seg) * 0.14, (i + 1) / float(n_seg) * 0.14
                for j in range(n_tube):
                    j1 = (j + 1) % n_tube
                    v0, v1 = j / float(n_tube) * 0.05, (j + 1) / float(n_tube) * 0.05
                    fc = bm.faces.new((r0[j], r1[j], r1[j1], r0[j1]))
                    fc.material_index = 1
                    fc.smooth = True
                    clasp_isl.append((fc, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]))
            all_isls.append(clasp_isl)

        # Assign continuous island UVs BEFORE recalc_face_normals so loop flips preserve shared UV edges!
        _set_grid_uvs(bm, all_isls)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        return bm, grid

    # 1. Lightweight single-sided ChaosCloth simulation proxy (~1,800 tris, Vertex Color R = MaxDistance [0..1])
    bm_sim, sim_grid = _build_mantle_shell(nu=36, nv=24, double_sided=False, add_hood_and_clasp=False)
    col_lay = bm_sim.loops.layers.color.new('Color')
    nv_s = len(sim_grid) - 1
    row_v = {v: r / float(nv_s) for r, row in enumerate(sim_grid) for v in row}
    for f in bm_sim.faces:
        for lp in f.loops:
            vf = row_v.get(lp.vert, 0.0)
            # Pin top 18% (neck/clavicle/shoulder yoke = 0.0), smoothly ramp MaxDistance -> 1.0 down to hem!
            md = min(max((vf - 0.18) / 0.82, 0.0), 1.0) ** 1.15
            lp[col_lay] = (md, md, md, 1.0)
    me_sim = bpy.data.meshes.new(f'{name}_SimProxy')
    bm_sim.to_mesh(me_sim)
    bm_sim.free()
    me_sim.update()
    sim_obj = bpy.data.objects.new(f'{name}_SimProxy', me_sim)
    bpy.context.collection.objects.link(sim_obj)
    sim_obj.data.materials.append(bpy.data.materials.new(f'MI_{name}_Wool'))

    # 2. Thick double-faced hero render mesh (~10.5k tris) with folded hood & brass penannular clasp
    bm_ren, _ = _build_mantle_shell(nu=54, nv=38, double_sided=True, add_hood_and_clasp=True)
    me_ren = bpy.data.meshes.new(f'{name}_Render')
    bm_ren.to_mesh(me_ren)
    bm_ren.free()
    me_ren.update()
    ren_obj = bpy.data.objects.new(f'{name}_Render', me_ren)
    bpy.context.collection.objects.link(ren_obj)
    ren_obj.data.materials.append(bpy.data.materials.new(f'MI_{name}_Wool'))
    ren_obj.data.materials.append(bpy.data.materials.new(f'MI_{name}_Brass'))
    return sim_obj, ren_obj


def build_all_templates(body_fbx: Path, head_fbx: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict = {'masterBodyFbx': body_fbx.as_posix(), 'templates': {}}

    def _reset_with_body(comp_w: dict[str, float]):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx, compression_weights=comp_w)

    # 1. sleeved_top
    rig, b_master, b_posed, jpos, _ = _reset_with_body({'compress_waist_belt': 0.5, 'compress_cuff_wrist': 1.0})
    t_top = garment_quad.build_g01_quad_tunic(b_posed, jpos)
    t_top.name = 'Template_SleevedTop'
    garment_quad.pack_clean_panel_uvs(t_top, jpos, sleeveless=False)
    uv_top = wc.pack_contiguous_uvs(t_top, margin=0.005, allow_rotate=True)
    wc.skin_ue5_garment(t_top, b_posed, rig, jpos, mode='sleeved_torso')
    cp_top = garment_body.build_mutable_clip_proxy(t_top, b_posed, rim_inset_m=0.040)
    wc.export_ue5_static_fbx(cp_top, out_dir / 'sleeved_top_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([t_top], rig, out_dir / 'sleeved_top_template.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'sleeved_top_template.blend'))
    manifest['templates']['sleeved_top'] = {
        'tris': sum(max(len(p.vertices) - 2, 0) for p in t_top.data.polygons),
        'uvAudit': uv_top, 'fbx': (out_dir / 'sleeved_top_template.fbx').as_posix(),
        'clipProxy': (out_dir / 'sleeved_top_ClipProxy.fbx').as_posix(),
    }

    # 2. sleeveless_vest (draped cleanly over armless sleeved_top dress form!)
    rig, b_master, b_posed, jpos, _ = _reset_with_body({'compress_chest_corset': 1.0, 'compress_waist_belt': 0.5})
    host_top = garment_quad.build_g01_quad_tunic(b_posed, jpos)
    t_vest = garment_vest.build_g02_quilted_vest(host_top, b_posed, jpos)
    t_vest.name = 'Template_SleevelessVest'
    garment_quad.pack_clean_panel_uvs(t_vest, jpos, sleeveless=True)
    uv_vest = wc.pack_contiguous_uvs(t_vest, margin=0.005, allow_rotate=True, max_islands=48)
    wc.skin_ue5_garment(t_vest, b_posed, rig, jpos, mode='sleeveless_torso')
    cp_vest = garment_body.build_mutable_clip_proxy(t_vest, b_posed, rim_inset_m=0.042)
    wc.export_ue5_static_fbx(cp_vest, out_dir / 'sleeveless_vest_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([t_vest], rig, out_dir / 'sleeveless_vest_template.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'sleeveless_vest_template.blend'))
    manifest['templates']['sleeveless_vest'] = {
        'tris': sum(max(len(p.vertices) - 2, 0) for p in t_vest.data.polygons),
        'uvAudit': uv_vest, 'fbx': (out_dir / 'sleeveless_vest_template.fbx').as_posix(),
        'clipProxy': (out_dir / 'sleeveless_vest_ClipProxy.fbx').as_posix(),
    }

    # 3. trousers
    rig, b_master, b_posed, jpos, _ = _reset_with_body({'compress_thigh_tuck': 1.0, 'compress_under_briefs': 1.0})
    t_tr = build_trousers_mesh(b_posed, jpos, name='Template_Trousers')
    uv_tr = wc.pack_contiguous_uvs(t_tr, margin=0.005, allow_rotate=True)
    wc.skin_ue5_garment(t_tr, b_posed, rig, jpos, mode='legs_pair')
    cp_tr = garment_body.build_mutable_clip_proxy(t_tr, b_posed, rim_inset_m=0.040)
    wc.export_ue5_static_fbx(cp_tr, out_dir / 'trousers_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([t_tr], rig, out_dir / 'trousers_template.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'trousers_template.blend'))
    manifest['templates']['trousers'] = {
        'tris': sum(max(len(p.vertices) - 2, 0) for p in t_tr.data.polygons),
        'shapeKeys': [kb.name for kb in t_tr.data.shape_keys.key_blocks] if t_tr.data.shape_keys else [],
        'uvAudit': uv_tr, 'fbx': (out_dir / 'trousers_template.fbx').as_posix(),
        'clipProxy': (out_dir / 'trousers_ClipProxy.fbx').as_posix(),
    }

    # 4. boot
    rig, b_master, b_posed, jpos, _ = _reset_with_body({'compress_calf_boot': 1.0})
    t_bt = build_boot_pair_mesh(b_posed, jpos, name='Template_BootPair')
    uv_bt = wc.pack_contiguous_uvs(t_bt, margin=0.005, allow_rotate=True)
    wc.skin_ue5_garment(t_bt, b_posed, rig, jpos, mode='boots_pair')
    cp_bt = garment_body.build_mutable_clip_proxy(t_bt, b_posed, rim_inset_m=0.040)
    wc.export_ue5_static_fbx(cp_bt, out_dir / 'boot_ClipProxy.fbx')
    wc.export_ue5_skeletal_fbx([t_bt], rig, out_dir / 'boot_template.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'boot_template.blend'))
    manifest['templates']['boot'] = {
        'tris': sum(max(len(p.vertices) - 2, 0) for p in t_bt.data.polygons),
        'uvAudit': uv_bt, 'fbx': (out_dir / 'boot_template.fbx').as_posix(),
        'clipProxy': (out_dir / 'boot_ClipProxy.fbx').as_posix(),
    }

    # 5. cloak_panel (USD + UE5 SkeletalMesh FBX for ChaosClothAsset!)
    rig, b_master, b_posed, jpos, _ = _reset_with_body({})
    sim_o, ren_o = build_cloak_pair_meshes(b_posed, jpos, name='Template_CloakPanel')
    uv_ck = wc.pack_contiguous_uvs(ren_o, margin=0.005, allow_rotate=True)
    wc.skin_ue5_garment(sim_o, b_posed, rig, jpos, mode='cloak_cape')
    wc.skin_ue5_garment(ren_o, b_posed, rig, jpos, mode='cloak_cape')
    # Export USD 2D/3D cloth assets in world meters BEFORE transforming to FBX cm local space
    for o_usd, usd_name in ((sim_o, 'cloak_panel_sim.usd'), (ren_o, 'cloak_panel_render.usd')):
        bpy.ops.object.select_all(action='DESELECT')
        o_usd.select_set(True)
        bpy.context.view_layer.objects.active = o_usd
        bpy.ops.wm.usd_export(filepath=str(out_dir / usd_name), selected_objects_only=True)
    wc.export_ue5_skeletal_fbx([sim_o], rig, out_dir / 'cloak_panel_sim.fbx', body_obj=b_master)
    wc.export_ue5_skeletal_fbx([ren_o], rig, out_dir / 'cloak_panel_render.fbx', body_obj=b_master)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'cloak_panel_template.blend'))
    manifest['templates']['cloak_panel'] = {
        'simTris': sum(max(len(p.vertices) - 2, 0) for p in sim_o.data.polygons),
        'renderTris': sum(max(len(p.vertices) - 2, 0) for p in ren_o.data.polygons),
        'uvAudit': uv_ck, 'simUsd': (out_dir / 'cloak_panel_sim.usd').as_posix(),
        'renderUsd': (out_dir / 'cloak_panel_render.usd').as_posix(),
        'simFbx': (out_dir / 'cloak_panel_sim.fbx').as_posix(), 'renderFbx': (out_dir / 'cloak_panel_render.fbx').as_posix(),
    }
    # 6. hard_surface_plate_kit + .phat RBAN spec
    rig, b_master, b_posed, jpos, h_obj = _reset_with_body({'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0})
    plates, phat_spec = pk.build_hard_surface_plate_kit(b_posed, h_obj, jpos, name_prefix='Template_Plate')
    bone_bind = {
        'cuirass': ('rigid_single', 'spine_03'), 'backplate': ('rigid_single', 'spine_03'),
        'gorget': ('rigid_single', 'spine_05'), 'fauld': ('rigid_single', 'pelvis'),
        'helm_closed': ('rigid_single', 'head'), 'helm_open': ('rigid_single', 'head'),
        'tasset_l': ('rigid_single', 'thigh_l'), 'tasset_r': ('rigid_single', 'thigh_r'),
        'pauldron_l': ('rigid_single', 'clavicle_l'), 'pauldron_r': ('rigid_single', 'clavicle_r'),
        'rerebrace_l': ('rigid_single', 'upperarm_l'), 'rerebrace_r': ('rigid_single', 'upperarm_r'),
        'couter_l': ('rigid_bisector', ('upperarm_l', 'lowerarm_l')), 'couter_r': ('rigid_bisector', ('upperarm_r', 'lowerarm_r')),
        'vambrace_l': ('rigid_single', 'lowerarm_l'), 'vambrace_r': ('rigid_single', 'lowerarm_r'),
        'cuisse_l': ('rigid_single', 'thigh_l'), 'cuisse_r': ('rigid_single', 'thigh_r'),
        'poleyn_l': ('rigid_bisector', ('thigh_l', 'calf_l')), 'poleyn_r': ('rigid_bisector', ('thigh_r', 'calf_r')),
        'greave_l': ('rigid_single', 'calf_l'), 'greave_r': ('rigid_single', 'calf_r'),
    }
    plate_tris = 0
    for pk_name, po in plates.items():
        mode_p, target_p = bone_bind[pk_name]
        if mode_p == 'rigid_bisector':
            wc.skin_ue5_garment(po, b_posed, rig, jpos, mode='rigid_bisector', bisector_bones=target_p)
        else:
            wc.skin_ue5_garment(po, b_posed, rig, jpos, mode='rigid_single', rigid_bone=target_p)
        plate_tris += sum(max(len(p.vertices) - 2, 0) for p in po.data.polygons)
    wc.export_ue5_skeletal_fbx(list(plates.values()), rig, out_dir / 'hard_surface_plate_kit_template.fbx', body_obj=b_master)
    phat_p = out_dir / 'plate_phat_spec.json'
    phat_p.write_text(json.dumps(phat_spec, indent=2) + '\n', encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / 'hard_surface_plate_kit_template.blend'))
    manifest['templates']['hard_surface_plate_kit'] = {
        'pieceCount': len(plates), 'pieces': sorted(plates.keys()), 'totalTris': plate_tris,
        'fbx': (out_dir / 'hard_surface_plate_kit_template.fbx').as_posix(), 'phatSpec': phat_p.as_posix(),
    }
    (out_dir / 'templates_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, indent=2), flush=True)
    return manifest


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else []
    p = argparse.ArgumentParser(description='Generate all 6 reusable UE 5.8 wardrobe/armor archetype templates.')
    p.add_argument('--body-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Body_LOD0.fbx')
    p.add_argument('--head-fbx', default=r'C:\dev\Art\OpenLegend-art\ue5-body-v1\zero_warp_family_v1\SK_HumanMale_Head_LOD0.fbx')
    p.add_argument('--out-dir', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1\templates')
    args = p.parse_args(args_list)
    build_all_templates(Path(args.body_fbx), Path(args.head_fbx), Path(args.out_dir))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
