"""Generic, landmark-anchored 3D garment fastener and hardware generator with rigid cloth-triangle bindings.

Creates crisp, UE5-ready real 3D hardware directly on a fitted garment surface:
  - Open-bore antique-bronze / antique-brass eyelets (grommets) centered on placket midlines
  - Non-intersecting over/under waxed-leather crisscross laces + flush hanging ends / waist cords
  - Flush bilaterally symmetric leather side waist straps + upright rectangular metal buckles + keepers

Every rigid sub-piece stores its single host cloth-triangle orthonormal frame (`fitClass: "rigid"`,
unit scale 1.0) so metal never shears or crushes across body builds, while laces smoothly span
between updated eyelet frames.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (garment_hardware.py): procedural torus grommets, helical laces, and bevel-box buckles; preserve real 4K donor hardware instead.")


import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def _make_pbr_mat(name: str, rgba: tuple[float, float, float, float], roughness: float, metallic: float):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    return mat


# Blender Principled BSDF Base Color inputs require LINEAR RGB (calibrated to Set A/B antique patina!)
MATERIAL_PRESETS = {
    'antique_bronze': ((0.165, 0.102, 0.042, 1.0), 0.40, 0.86),
    'antique_brass': ((0.245, 0.155, 0.052, 1.0), 0.38, 0.86),
    'waxed_leather_cord': ((0.024, 0.009, 0.004, 1.0), 0.58, 0.0),
    'oiled_walnut_leather': ((0.046, 0.017, 0.007, 1.0), 0.48, 0.0),
}


def _get_hw_mat(preset_name: str):
    rgba, rough, metal = MATERIAL_PRESETS.get(preset_name, ((0.35, 0.25, 0.15, 1.0), 0.4, 0.8))
    return _make_pbr_mat(f'MI_HW_{preset_name}', rgba, rough, metal)


def _triangle_frame(mesh, poly_idx: int):
    poly = mesh.polygons[poly_idx]
    v0 = mesh.vertices[poly.vertices[0]].co
    v1 = mesh.vertices[poly.vertices[1]].co
    v2 = mesh.vertices[poly.vertices[2]].co
    e1 = (v1 - v0).normalized()
    n = (v1 - v0).cross(v2 - v0).normalized()
    e2 = n.cross(e1).normalized()
    ctr = (v0 + v1 + v2) / 3.0
    return ctr, e1, e2, n


def _basis_from_normal(normal: Vector, up_hint: Vector = Vector((0.0, 0.0, 1.0))):
    n = normal.normalized()
    u = up_hint - n * up_hint.dot(n)
    if u.length < 1e-5:
        u = Vector((1.0, 0.0, 0.0)) - n * n.x
    u.normalize()
    r = u.cross(n).normalized()
    return r, u, n


def _add_torus_eyelet(bm: bmesh.types.BMesh, center: Vector, normal: Vector, r_out: float, r_in: float, mat_idx: int, segs: int = 12, ring_segs: int = 6):
    """Build a crisp open-bore grommet ring (torus + dark recessed rim) oriented along cloth normal."""
    r_axis, u_axis, n_axis = _basis_from_normal(normal)
    r_mid = 0.5 * (r_out + r_in)
    r_tube = max(0.5 * (r_out - r_in), 0.0005)
    rings = []
    for i in range(segs):
        phi = 2.0 * math.pi * i / segs
        radial = r_axis * math.cos(phi) + u_axis * math.sin(phi)
        rc = center + radial * r_mid
        ring = []
        for j in range(ring_segs):
            th = 2.0 * math.pi * j / ring_segs
            pt = rc + radial * (r_tube * math.cos(th)) + n_axis * (r_tube * 0.72 * math.sin(th))
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    created_verts = [v for ring in rings for v in ring]
    for i in range(segs):
        r0 = rings[i]
        r1 = rings[(i + 1) % segs]
        for j in range(ring_segs):
            j1 = (j + 1) % ring_segs
            f = bm.faces.new((r0[j], r1[j], r1[j1], r0[j1]))
            f.material_index = mat_idx
            f.smooth = True
    return created_verts


def _add_tube_path(bm: bmesh.types.BMesh, pts: list[Vector], radius: float, mat_idx: int, segs: int = 6):
    """Build a clean, non-self-intersecting cylindrical cord along a 3D polyline."""
    if len(pts) < 2:
        return []
    rings = []
    prev_n = None
    for idx, p in enumerate(pts):
        if idx == 0:
            t = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[idx + 1] - pts[idx - 1]).normalized()
        if prev_n is None:
            hint = Vector((0.0, -1.0, 0.0)) if abs(t.y) < 0.9 else Vector((1.0, 0.0, 0.0))
            n = (hint - t * hint.dot(t)).normalized()
        else:
            n = (prev_n - t * prev_n.dot(t))
            n = n.normalized() if n.length > 1e-5 else Vector((0.0, -1.0, 0.0))
        b = t.cross(n).normalized()
        prev_n = n
        ring = []
        for j in range(segs):
            ang = 2.0 * math.pi * j / segs
            v = bm.verts.new(p + (n * math.cos(ang) + b * math.sin(ang)) * radius)
            ring.append(v)
        rings.append(ring)
    created = [v for r in rings for v in r]
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(segs):
            j1 = (j + 1) % segs
            f = bm.faces.new((r0[j], r1[j], r1[j1], r0[j1]))
            f.material_index = mat_idx
            f.smooth = True
    # Cap both ends cleanly
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(tuple(reversed(ring)) if flip else tuple(ring))
        f.material_index = mat_idx
    return created


def _add_surface_strap(
    bm: bmesh.types.BMesh,
    bvh: BVHTree,
    pts_center: list[Vector],
    half_width: float,
    thickness: float,
    standoff: float,
    mat_idx: int,
):
    """Build a beveled leather strap strip conforming flush along the host garment surface."""
    n_pts = len(pts_center)
    if n_pts < 2:
        return []
    top_l, top_r, bot_l, bot_r = [], [], [], []
    for i, raw_p in enumerate(pts_center):
        loc, norm, _, _ = bvh.find_nearest(raw_p)
        if loc is None:
            continue
        # Pointed/tapered tip at strap ends matching Set B side strap
        end_t = min(i, n_pts - 1 - i)
        w_scale = 0.55 if end_t == 0 else (0.88 if end_t == 1 else 1.0)
        up = Vector((0.0, 0.0, 1.0))
        u = (up - norm * up.dot(norm)).normalized()
        base = loc + norm * standoff
        outer = base + norm * thickness
        hw = half_width * w_scale
        top_l.append(bm.verts.new(outer + u * hw))
        top_r.append(bm.verts.new(outer - u * hw))
        bot_l.append(bm.verts.new(base + u * hw))
        bot_r.append(bm.verts.new(base - u * hw))
    created = top_l + top_r + bot_l + bot_r
    for i in range(len(top_l) - 1):
        for quad in (
            (top_l[i], top_l[i + 1], top_r[i + 1], top_r[i]),
            (bot_r[i], bot_r[i + 1], bot_l[i + 1], bot_l[i]),
            (bot_l[i], bot_l[i + 1], top_l[i + 1], top_l[i]),
            (top_r[i], top_r[i + 1], bot_r[i + 1], bot_r[i]),
        ):
            f = bm.faces.new(quad)
            f.material_index = mat_idx
            f.smooth = True
    if len(top_l) >= 2:
        for quad in (
            (bot_l[0], top_l[0], top_r[0], bot_r[0]),
            (bot_r[-1], top_r[-1], top_l[-1], bot_l[-1]),
        ):
            f = bm.faces.new(quad)
            f.material_index = mat_idx
    return created


def _add_upright_buckle(
    bm: bmesh.types.BMesh,
    center: Vector,
    normal: Vector,
    width: float,
    height: float,
    bar_r: float,
    mat_idx: int,
):
    """Build a crisp upright rectangular metal buckle frame + central tongue bar tangential to cloth."""
    r_ax, u_ax, n_ax = _basis_from_normal(normal)
    hw, hh = width * 0.5, height * 0.5
    c = center + n_ax * (bar_r * 1.1)
    corners = [
        c - r_ax * hw - u_ax * hh,
        c + r_ax * hw - u_ax * hh,
        c + r_ax * hw + u_ax * hh,
        c - r_ax * hw + u_ax * hh,
    ]
    verts = []
    for k in range(4):
        p0 = corners[k]
        p1 = corners[(k + 1) % 4]
        verts.extend(_add_tube_path(bm, [p0, p1], bar_r, mat_idx, segs=6))
    # Central roller pin + prong
    verts.extend(_add_tube_path(bm, [c - u_ax * hh, c + u_ax * hh], bar_r * 0.78, mat_idx, segs=6))
    verts.extend(_add_tube_path(bm, [c, c + r_ax * hw * 0.85 + n_ax * bar_r * 0.5], bar_r * 0.55, mat_idx, segs=6))
    return verts


def _sample_placket_eyelet_pairs(
    garment_obj,
    bvh: BVHTree,
    jpos: dict[str, Vector],
    n_pairs: int,
    z_top: float,
    z_bot: float,
    inset_x_m: float,
    rim_group_name: str,
) -> list[tuple[tuple[Vector, Vector, int], tuple[Vector, Vector, int]]]:
    """Find bilaterally symmetric (L, R) eyelet centers & normals on anterior placket strips."""
    vg = garment_obj.vertex_groups.get(rim_group_name)
    mid_x = float(jpos['spine_03'].x)
    mid_y = float(jpos['spine_03'].y)
    rim_pts = []
    if vg is not None:
        for v in garment_obj.data.vertices:
            if any(g.group == vg.index and g.weight > 0.5 for g in v.groups):
                if v.co.y < mid_y:
                    rim_pts.append(v.co.copy())
    pairs = []
    zs = np.linspace(z_top, z_bot, n_pairs)
    for z in zs:
        # Measure half-gap at height z from anterior rim points near z
        band = [p for p in rim_pts if abs(p.z - z) < 0.022 and abs(p.x - mid_x) < 0.08]
        if band:
            left_xs = [p.x - mid_x for p in band if p.x > mid_x]
            right_xs = [mid_x - p.x for p in band if p.x < mid_x]
            half_gap = 0.5 * (min(left_xs) if left_xs else 0.012) + 0.5 * (min(right_xs) if right_xs else 0.012)
            half_gap = max(0.008, min(half_gap, 0.032))
        else:
            half_gap = 0.014
        x_off = half_gap + inset_x_m
        # Project cleanly onto anterior garment outer surface (strictly front half y < mid_y!)
        p_l_probe = Vector((mid_x + x_off, mid_y - 0.35, float(z)))
        p_r_probe = Vector((mid_x - x_off, mid_y - 0.35, float(z)))
        loc_l, norm_l, f_l, _ = bvh.ray_cast(p_l_probe, Vector((0.0, 1.0, 0.0)), 0.35)
        loc_r, norm_r, f_r, _ = bvh.ray_cast(p_r_probe, Vector((0.0, 1.0, 0.0)), 0.35)
        if loc_l is None or loc_l.y >= mid_y:
            loc_l, norm_l, f_l, _ = bvh.find_nearest(Vector((mid_x + x_off, mid_y - 0.14, float(z))))
        if loc_r is None or loc_r.y >= mid_y:
            loc_r, norm_r, f_r, _ = bvh.find_nearest(Vector((mid_x - x_off, mid_y - 0.14, float(z))))
        # Enforce strict +/-X bilateral symmetry on Y and Z while respecting local surface normal
        avg_y = min(0.5 * (loc_l.y + loc_r.y), mid_y - 0.05)
        avg_x = 0.5 * ((loc_l.x - mid_x) + (mid_x - loc_r.x))
        loc_l2, norm_l2, f_l2, _ = bvh.find_nearest(Vector((mid_x + avg_x, avg_y, float(z))))
        loc_r2, norm_r2, f_r2, _ = bvh.find_nearest(Vector((mid_x - avg_x, avg_y, float(z))))
        if norm_l2.y > 0.0:
            norm_l2 = -norm_l2
        if norm_r2.y > 0.0:
            norm_r2 = -norm_r2
        pairs.append(((loc_l2, norm_l2.normalized(), int(f_l2)), (loc_r2, norm_r2.normalized(), int(f_r2))))
    return pairs


def attach_garment_hardware(garment_obj, desc: dict, jpos: dict[str, Vector]):
    """Build real 3D eyelets, laces, and side buckles declared in `hardwareLandmarks`, returning rigid binding specs."""
    hw_specs = desc.get('hardwareLandmarks') or {}
    if not hw_specs:
        return None, []

    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(garment_obj.evaluated_get(deps), deps)

    hw_mesh = bpy.data.meshes.new(f"{desc['garmentId']}_hardware")
    hw_obj = bpy.data.objects.new(f"{desc['garmentId']}_hardware", hw_mesh)
    bpy.context.collection.objects.link(hw_obj)

    mat_slots: dict[str, int] = {}

    def mat_slot(preset: str) -> int:
        if preset not in mat_slots:
            mat = _get_hw_mat(preset)
            mat_slots[preset] = len(hw_mesh.materials)
            hw_mesh.materials.append(mat)
        return mat_slots[preset]

    bm = bmesh.new()
    rigid_groups: list[dict] = []
    torso_len = float(jpos['neck_01'].z - jpos['pelvis'].z)
    mid_x = float(jpos['spine_03'].x)
    mid_y = float(jpos['spine_03'].y)

    for key, cfg in hw_specs.items():
        kind = cfg.get('kind')
        if kind == 'front_v_lacing':
            n_pairs = int(cfg.get('eyeletPairs', 3))
            z_top = float(jpos['neck_01'].z - torso_len * 0.095)
            z_bot = float(jpos['neck_01'].z - torso_len * 0.215)
            pairs = _sample_placket_eyelet_pairs(garment_obj, bvh, jpos, n_pairs, z_top, z_bot, 0.011, 'rim_collar')
            m_eye = mat_slot(cfg.get('eyeletMaterial', 'antique_bronze'))
            m_lace = mat_slot(cfg.get('laceMaterial', 'waxed_leather_cord'))
            r_out = float(cfg.get('eyeletOuterRadiusMm', 3.4)) / 1000.0
            r_in = float(cfg.get('eyeletInnerRadiusMm', 1.6)) / 1000.0
            r_lace = float(cfg.get('laceRadiusMm', 1.4)) / 1000.0

            for pi, ((pl, nl, fl), (pr, nr, fr)) in enumerate(pairs):
                vl = _add_torus_eyelet(bm, pl + nl * 0.0020, nl, r_out, r_in, m_eye)
                vr = _add_torus_eyelet(bm, pr + nr * 0.0020, nr, r_out, r_in, m_eye)
                rigid_groups.append({'name': f'{key}_eye_l_{pi}', 'hostPoly': fl, 'verts': vl})
                rigid_groups.append({'name': f'{key}_eye_r_{pi}', 'hostPoly': fr, 'verts': vr})

            # Non-intersecting over/under crisscross lacing across pairs (no top horizontal bar — matches Set A!)
            for pi in range(n_pairs - 1):
                (pl0, nl0, fl0), (pr0, nr0, fr0) = pairs[pi]
                (pl1, nl1, _), (pr1, nr1, _) = pairs[pi + 1]
                mid_a = 0.5 * (pl0 + pr1) + (nl0 + nr1).normalized() * (0.0044 + r_lace)
                mid_b = 0.5 * (pr0 + pl1) + (nr0 + nl1).normalized() * (0.0024 + r_lace * 0.5)
                va = _add_tube_path(bm, [pl0 + nl0 * 0.0020, mid_a, pr1 + nr1 * 0.0020], r_lace, m_lace)
                vb = _add_tube_path(bm, [pr0 + nr0 * 0.0020, mid_b, pl1 + nl1 * 0.0020], r_lace, m_lace)
                rigid_groups.append({'name': f'{key}_lace_a_{pi}', 'hostPoly': fl0, 'verts': va})
                rigid_groups.append({'name': f'{key}_lace_b_{pi}', 'hostPoly': fr0, 'verts': vb})

            # Hanging cord ends draping smoothly down outer placket borders (matching Set A!)
            if cfg.get('hangingEnds', True):
                hang_len = float(cfg.get('hangingLengthMm', 105.0)) / 1000.0
                for side_name, (p_top, n_top, f_top), sgn in (('l', pairs[0][0], 1.0), ('r', pairs[0][1], -1.0)):
                    pts = []
                    for step in range(7):
                        t = step / 6.0
                        probe = Vector((p_top.x + sgn * 0.005 * min(t * 3.0, 1.0), p_top.y - 0.06, p_top.z - hang_len * t))
                        loc, norm, _, _ = bvh.ray_cast(probe, Vector((0.0, 1.0, 0.0)), 0.25)
                        if loc is None:
                            loc, norm, _, _ = bvh.find_nearest(Vector((probe.x, p_top.y, probe.z)))
                        pts.append(loc + norm.normalized() * (0.0020 + r_lace))
                    vh = _add_tube_path(bm, pts, r_lace * 0.92, m_lace)
                    rigid_groups.append({'name': f'{key}_hang_{side_name}', 'hostPoly': f_top, 'verts': vh})

        elif kind == 'front_placket_lacing':
            n_pairs = int(cfg.get('eyeletPairs', 6))
            z_top = float(jpos['spine_05'].z - torso_len * 0.020)
            z_bot = float(jpos['pelvis'].z + torso_len * 0.155)
            pairs = _sample_placket_eyelet_pairs(garment_obj, bvh, jpos, n_pairs, z_top, z_bot, 0.013, 'rim_neck_front_hem')
            m_eye = mat_slot(cfg.get('eyeletMaterial', 'antique_brass'))
            m_lace = mat_slot(cfg.get('laceMaterial', 'oiled_walnut_leather'))
            r_out = float(cfg.get('eyeletOuterRadiusMm', 4.6)) / 1000.0
            r_in = float(cfg.get('eyeletInnerRadiusMm', 2.1)) / 1000.0
            r_lace = float(cfg.get('laceRadiusMm', 1.7)) / 1000.0

            for pi, ((pl, nl, fl), (pr, nr, fr)) in enumerate(pairs):
                vl = _add_torus_eyelet(bm, pl + nl * 0.0018, nl, r_out, r_in, m_eye)
                vr = _add_torus_eyelet(bm, pr + nr * 0.0018, nr, r_out, r_in, m_eye)
                rigid_groups.append({'name': f'{key}_eye_l_{pi}', 'hostPoly': fl, 'verts': vl})
                rigid_groups.append({'name': f'{key}_eye_r_{pi}', 'hostPoly': fr, 'verts': vr})

            # Top 5 rows crisscrossed cleanly; 6th row horizontal waist cinch tie (matches g02-setA-front.png!)
            for pi in range(min(n_pairs - 2, n_pairs - 1)):
                (pl0, nl0, fl0), (pr0, nr0, fr0) = pairs[pi]
                (pl1, nl1, _), (pr1, nr1, _) = pairs[pi + 1]
                mid_a = 0.5 * (pl0 + pr1) + (nl0 + nr1).normalized() * (0.0042 + r_lace)
                mid_b = 0.5 * (pr0 + pl1) + (nr0 + nl1).normalized() * (0.0022 + r_lace * 0.5)
                va = _add_tube_path(bm, [pl0 + nl0 * 0.0018, mid_a, pr1 + nr1 * 0.0018], r_lace, m_lace)
                vb = _add_tube_path(bm, [pr0 + nr0 * 0.0018, mid_b, pl1 + nl1 * 0.0018], r_lace, m_lace)
                rigid_groups.append({'name': f'{key}_lace_a_{pi}', 'hostPoly': fl0, 'verts': va})
                rigid_groups.append({'name': f'{key}_lace_b_{pi}', 'hostPoly': fr0, 'verts': vb})
            (plb, nlb, flb), (prb, nrb, _) = pairs[-1]
            mid_b = 0.5 * (plb + prb) + (nlb + nrb).normalized() * 0.0032
            vb = _add_tube_path(bm, [plb + nlb * 0.0018, mid_b, prb + nrb * 0.0018], r_lace, m_lace)
            rigid_groups.append({'name': f'{key}_bar_bot', 'hostPoly': flb, 'verts': vb})

            # Continuous horizontal leather waist cinch cord from 6th eyelet ALL THE WAY over diamond pillows into side strap!
            if cfg.get('waistTieToSideBuckles', True):
                (pl_bot, _, _), (pr_bot, _, _) = pairs[-1]
                z_waist = 0.5 * (pl_bot.z + pr_bot.z)
                for sgn, p_start, sname in ((1.0, pl_bot, 'l'), (-1.0, pr_bot, 'r')):
                    ang0 = math.atan2(abs(p_start.x - mid_x), max(mid_y - p_start.y, 0.02))
                    n_seg = 10
                    cord_pts, cord_polys = [], []
                    for step in range(n_seg + 1):
                        t = step / float(n_seg)
                        ang = ang0 + (1.35 - ang0) * t
                        rdir = Vector((sgn * math.sin(ang), -math.cos(ang), 0.0)).normalized()
                        # Sample outer quilted pillow envelope across +-12 mm Z so cord rides cleanly OVER diamond peaks!
                        best_r, best_hit, best_n, best_f = -1.0, None, rdir, 0
                        for dz in (-0.012, 0.0, 0.012):
                            hit, hn, hf, _ = bvh.ray_cast(Vector((mid_x, mid_y, z_waist + dz)) + rdir * 0.50, -rdir, 0.48)
                            if hit is not None:
                                rr = float((hit - Vector((mid_x, mid_y, z_waist + dz))).dot(rdir))
                                if rr > best_r:
                                    best_r, best_hit, best_n, best_f = rr, Vector((hit.x, hit.y, z_waist)), hn.normalized(), int(hf)
                        if best_hit is None:
                            best_hit, best_n, best_f, _ = bvh.find_nearest(Vector((mid_x, mid_y, z_waist)) + rdir * 0.16)
                            best_n = best_n.normalized()
                        cord_pts.append(best_hit + best_n * (0.0028 + r_lace))
                        cord_polys.append(int(best_f))
                    for si in range(n_seg):
                        v_seg = _add_tube_path(bm, [cord_pts[si], cord_pts[si + 1]], r_lace * 1.45, m_lace, segs=5)
                        rigid_groups.append({'name': f'{key}_waist_cord_{sname}_{si}', 'hostPoly': cord_polys[si], 'verts': v_seg})

        elif kind == 'bilateral_side_buckles':
            z_waist = float(jpos['pelvis'].z + torso_len * 0.155)
            hw_strap = float(cfg.get('strapWidthMm', 16.0)) / 2000.0
            strap_th = float(cfg.get('strapThicknessMm', 3.0)) / 1000.0
            standoff = float(cfg.get('standoffMm', 1.6)) / 1000.0
            b_w = float(cfg.get('buckleWidthMm', 24.0)) / 1000.0
            b_h = float(cfg.get('buckleHeightMm', 22.0)) / 1000.0
            m_strap = mat_slot(cfg.get('strapMaterial', 'oiled_walnut_leather'))
            m_buck = mat_slot(cfg.get('buckleMaterial', 'antique_bronze'))

            for sgn, sname in ((1.0, 'l'), (-1.0, 'r')):
                # Wrap beveled leather cinch strap continuously from front-lateral tab (ang=0.95) past buckle (1.82) to rear (2.25)!
                ang_b = 1.82
                rdir_b = Vector((sgn * math.sin(ang_b), -math.cos(ang_b), 0.0)).normalized()
                loc_s, norm_s, f_s, _ = bvh.ray_cast(Vector((mid_x, mid_y, z_waist)) + rdir_b * 0.55, -rdir_b, 0.53)
                if loc_s is None:
                    loc_s, norm_s, f_s, _ = bvh.find_nearest(Vector((mid_x, mid_y, z_waist)) + rdir_b * 0.18)
                strap_pts = []
                for k in range(13):
                    ak = 0.95 + (2.25 - 0.95) * (k / 12.0)
                    rd = Vector((sgn * math.sin(ak), -math.cos(ak), 0.0)).normalized()
                    hit, _, _, _ = bvh.ray_cast(Vector((mid_x, mid_y, z_waist)) + rd * 0.55, -rd, 0.53)
                    strap_pts.append(hit if hit is not None else loc_s)
                vs = _add_surface_strap(bm, bvh, strap_pts, hw_strap, strap_th, standoff, m_strap)
                vb = _add_upright_buckle(bm, loc_s + norm_s.normalized() * (standoff + strap_th * 0.45), norm_s, b_w, b_h, 0.0021, m_buck)
                ang_k = 1.98
                rd_k = Vector((sgn * math.sin(ang_k), -math.cos(ang_k), 0.0)).normalized()
                hk, nk, _, _ = bvh.ray_cast(Vector((mid_x, mid_y, z_waist)) + rd_k * 0.55, -rd_k, 0.53)
                if hk is not None:
                    vk = _add_surface_strap(bm, bvh, [hk - Vector((0, 0.004, 0)), hk + Vector((0, 0.004, 0))], hw_strap * 1.12, strap_th * 1.35, standoff, m_strap)
                    vs.extend(vk)
                rigid_groups.append({'name': f'{key}_strap_{sname}', 'hostPoly': int(f_s), 'verts': vs})
                rigid_groups.append({'name': f'{key}_buckle_{sname}', 'hostPoly': int(f_s), 'verts': vb})

    bm.verts.index_update()
    # Convert BMVert references into vertex indices + rigid triangle-frame local coordinates before freeing bmesh
    bindings = []
    for grp in rigid_groups:
        v_ids = [v.index for v in grp['verts']]
        ctr, e1, e2, n = _triangle_frame(garment_obj.data, grp['hostPoly'])
        locals_xyz = []
        for v in grp['verts']:
            d = v.co - ctr
            locals_xyz.append([float(d.dot(e1)), float(d.dot(e2)), float(d.dot(n))])
        bindings.append({
            'name': grp['name'],
            'hostPoly': grp['hostPoly'],
            'vertexIndices': v_ids,
            'localPositions': locals_xyz,
        })

    bm.normal_update()
    bm.to_mesh(hw_mesh)
    bm.free()
    hw_mesh.update()
    return hw_obj, bindings


def recompute_hardware_local_bindings(hw_obj, host_cloth_obj, bindings: list[dict]):
    """Refresh rigid triangle-frame local coordinates after Inverse-LBS unposing to REST."""
    mesh = hw_obj.data
    host_mesh = host_cloth_obj.data
    for grp in bindings:
        ctr, e1, e2, n = _triangle_frame(host_mesh, grp['hostPoly'])
        locals_xyz = []
        for vi in grp['vertexIndices']:
            d = mesh.vertices[vi].co - ctr
            locals_xyz.append([float(d.dot(e1)), float(d.dot(e2)), float(d.dot(n))])
        grp['localPositions'] = locals_xyz


def update_hardware_from_bindings(hw_obj, host_cloth_obj, bindings: list[dict]):
    """Re-evaluate every rigid hardware vertex in unit-scale host cloth triangle orthonormal frames (zero metal shear)."""
    mesh = hw_obj.data
    host_mesh = host_cloth_obj.data
    for grp in bindings:
        ctr, e1, e2, n = _triangle_frame(host_mesh, grp['hostPoly'])
        for vi, (lx, ly, lz) in zip(grp['vertexIndices'], grp['localPositions']):
            mesh.vertices[vi].co = ctr + e1 * lx + e2 * ly + n * lz
    mesh.update()


def transfer_rigid_hardware_weights(hw_obj, host_cloth_obj, bindings: list[dict], rig_obj):
    """Assign each rigid fastener group identical single-host-triangle skin weights (zero shear during animation)."""
    hw_obj.vertex_groups.clear()
    host_vg_names = [vg.name for vg in host_cloth_obj.vertex_groups]
    dst_vgs = {name: hw_obj.vertex_groups.new(name=name) for name in host_vg_names}

    for grp in bindings:
        poly = host_cloth_obj.data.polygons[grp['hostPoly']]
        # Average vertex weights of host triangle (single dominant bone or shared cloth triangle frame)
        wmap: dict[str, float] = {}
        for vi in poly.vertices:
            for g in host_cloth_obj.data.vertices[vi].groups:
                if g.weight > 0.0:
                    bname = host_vg_names[g.group]
                    wmap[bname] = wmap.get(bname, 0.0) + g.weight / len(poly.vertices)
        # Copy identical normalized blended weights of host triangle onto all vertices of this rigid piece:
        # 100% rigid (zero metal shear) AND 100% lockstep with the cloth triangle during Walk/Run/Raised arms!
        if wmap:
            top_items = sorted(wmap.items(), key=lambda kv: kv[1], reverse=True)[:4]
            tot = sum(w for _, w in top_items)
            if tot > 1e-6:
                for bname, w in top_items:
                    dst_vgs[bname].add(grp['vertexIndices'], w / tot, 'REPLACE')

    hw_obj.parent = rig_obj
    arm_mod = hw_obj.modifiers.new('Armature', 'ARMATURE')
    arm_mod.object = rig_obj
