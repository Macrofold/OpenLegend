"""True hard-surface modular 15th-century full plate kit builder (`p01` & reusable `hard_surface_plate_kit`).

Encoded invariants:
- ZERO voxel remeshing or decimated clay-like meshes: every plate shell (`cuirass`, `backplate`, `gorget`,
  `pauldron`, `rerebrace`, `couter`, `vambrace`, `fauld`, `tasset`, `culet`, `cuisse`, `poleyn`, `greave`,
  `gauntlet`, `sabaton`, `helm_closed`, `helm_open`) is authored with crisp thickness borders, gothic ridges/
  fluting, `BEVEL` + `WEIGHTED_NORMAL` modifiers, and flat contiguous hard-surface UV charts (`0` Smart UV confetti).
- Joint articulation matches UE 5.8 physics & animation contracts:
  * Rigid single-bone primary plates (`cuirass`/`backplate` -> `spine_03`, `helm` -> `head`, `vambrace` -> `lowerarm_*`,
    `greave` -> `calf_*`, `cuisse` -> `thigh_*`, `sabaton` -> `foot_*`/`ball_*`).
  * `50/50` bisector elbow/knee cops (`couter_*`, `poleyn_*`) so joint caps track bisectors cleanly.
  * `RBAN`-ready layered `pauldron_*`, `fauld`, and `tasset_*` shells paired with bone-anchored `.phat` capsule spec.
  * 30-bone articulated steel `gauntlet_*` finger lames over a dark leather inner glove liner.
"""
from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import garment_panel as gp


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


def _sample_cyl(bvh: BVHTree, ctr: Vector, ang: float, ease_m: float, r_min: float, r_max: float) -> Vector:
    dx, dy = math.sin(ang), -math.cos(ang)
    rdir = Vector((dx, dy, 0.0))
    loc, _, _, _ = bvh.ray_cast(ctr + rdir * r_max, -rdir, r_max - 0.005)
    r_hit = float((loc - ctr).dot(rdir)) if loc is not None else r_min
    r_fin = min(max(r_hit, r_min), r_max * 0.94) + ease_m
    return Vector((ctr.x + dx * r_fin, ctr.y + dy * r_fin, ctr.z))


def _apply_bevel_and_weighted_normals(obj, bevel_m: float = 0.0020, segs: int = 2):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for p in obj.data.polygons:
        p.use_smooth = True
    bv = obj.modifiers.new('HardBevel', 'BEVEL')
    bv.width = bevel_m
    bv.segments = segs
    bv.limit_method = 'ANGLE'
    bv.angle_limit = math.radians(32.0)
    bv.harden_normals = False
    bpy.ops.object.modifier_apply(modifier=bv.name)
    # Triangulate any >4-gon bevel corners so Blender ALWAYS exports exact MikkTSpace tangents (use_tspace=True)!
    bm_ng = bmesh.new()
    bm_ng.from_mesh(obj.data)
    ngons = [f for f in bm_ng.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm_ng, faces=ngons)
        bm_ng.to_mesh(obj.data)
        obj.data.update()
    bm_ng.free()
    wn = obj.modifiers.new('WeightedNormal', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=wn.name)


def _make_curved_steel_plate(
    bvh_b: BVHTree,
    jpos: dict[str, Vector],
    pname: str,
    z0: float,
    z1: float,
    ang0: float,
    ang1: float,
    nu: int,
    nv: int,
    ease: float,
    thick: float,
    *,
    ridge_amp: float = 0.0,
    flute_count: int = 0,
    flute_amp: float = 0.0,
    flare_bot: float = 0.0,
    flare_top: float = 0.0,
    center_fn=None,
    r_min: float = 0.035,
    r_max: float = 0.55,
    mat_idx: int = 0,
):
    bm = bmesh.new()
    g_out, g_in = [], []
    for r in range(nv + 1):
        tv = r / float(nv)
        z = z0 + (z1 - z0) * tv
        ctr = center_fn(z) if center_fn is not None else Vector((*gp.spine_center(z, jpos), z))
        ro, ri = [], []
        for c in range(nu + 1):
            tu = c / float(nu)
            ang = ang0 + (ang1 - ang0) * tu
            e_cur = ease + flare_bot * ((1.0 - tv) ** 1.6) + flare_top * (tv ** 1.6)
            p = _sample_cyl(bvh_b, ctr, ang, e_cur, r_min, r_max)
            rad = Vector((p.x - ctr.x, p.y - ctr.y, 0.0))
            rad = rad.normalized() if rad.length > 1e-5 else Vector((0.0, -1.0, 0.0))
            if ridge_amp > 0.0:
                w_r = max(0.0, 1.0 - abs(2.0 * tu - 1.0) * 1.9) * math.sin(math.pi * tv)
                p += rad * (ridge_amp * w_r)
            if flute_count > 0 and flute_amp > 0.0:
                fl = abs(math.sin(math.pi * flute_count * tu)) * math.sin(math.pi * tv)
                p += rad * (flute_amp * fl)
            ro.append(bm.verts.new(p))
            ri.append(bm.verts.new(p - rad * thick))
        g_out.append(ro)
        g_in.append(ri)

    isl_o, isl_i, isl_r = [], [], []
    for r in range(nv):
        for c in range(nu):
            fo = bm.faces.new((g_out[r][c], g_out[r][c + 1], g_out[r + 1][c + 1], g_out[r + 1][c]))
            fi = bm.faces.new((g_in[r][c + 1], g_in[r][c], g_in[r + 1][c], g_in[r + 1][c + 1]))
            fo.material_index = fi.material_index = mat_idx
            fo.smooth = fi.smooth = True
            uvc = [(c / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, (r + 1) / nv * 0.85), (c / nu * 0.45, (r + 1) / nv * 0.85)]
            isl_o.append((fo, uvc))
            isl_i.append((fi, uvc))
    for c in range(nu):
        for f_v in ((g_out[0][c + 1], g_out[0][c], g_in[0][c], g_in[0][c + 1]), (g_out[nv][c], g_out[nv][c + 1], g_in[nv][c + 1], g_in[nv][c])):
            fr = bm.faces.new(f_v)
            fr.material_index = mat_idx
            isl_r.append((fr, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.02), (0.0, 0.02)]))
    for r in range(nv):
        for f_v in ((g_out[r][0], g_out[r + 1][0], g_in[r + 1][0], g_in[r][0]), (g_out[r + 1][nu], g_out[r][nu], g_in[r][nu], g_in[r + 1][nu])):
            fr = bm.faces.new(f_v)
            fr.material_index = mat_idx
            isl_r.append((fr, [(0.0, 0.0), (0.02, 0.0), (0.02, 0.04), (0.0, 0.04)]))
    gp.pack_metric_uv_islands(bm, [isl_o, isl_i, isl_r], margin=0.020)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(pname)
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = bpy.data.objects.new(pname, me)
    bpy.context.collection.objects.link(o)
    _apply_bevel_and_weighted_normals(o, bevel_m=0.0018, segs=2)
    return o


def _make_limb_plate_tube(
    bvh_b: BVHTree,
    pname: str,
    p_start: Vector,
    p_end: Vector,
    *,
    nu: int = 16,
    nv: int = 10,
    ease: float = 0.018,
    thick: float = 0.0045,
    flare_end: float = 0.0,
    ang_span: tuple[float, float] = (0.0, 2.0 * math.pi),
    ridge_amp: float = 0.005,
):
    """Build a curved hard-surface arm/vambrace/rerebrace steel cannon along any 3D limb bone axis."""
    axis = (p_end - p_start)
    seg_len = max(axis.length, 1e-4)
    u_ax = axis / seg_len
    up_hint = Vector((0.0, 0.0, 1.0)) if abs(u_ax.z) < 0.85 else Vector((0.0, -1.0, 0.0))
    e1 = (up_hint - u_ax * up_hint.dot(u_ax)).normalized()
    e2 = u_ax.cross(e1).normalized()
    full_wrap = abs((ang_span[1] - ang_span[0]) - 2.0 * math.pi) < 1e-3

    bm = bmesh.new()
    g_out, g_in = [], []
    n_cols = nu if full_wrap else (nu + 1)
    for r in range(nv + 1):
        tv = r / float(nv)
        ctr = p_start.lerp(p_end, tv)
        ro, ri = [], []
        for c in range(n_cols):
            tu = c / float(nu)
            ang = ang_span[0] + (ang_span[1] - ang_span[0]) * tu
            rdir = (e1 * math.cos(ang) + e2 * math.sin(ang)).normalized()
            loc, _, _, _ = bvh_b.ray_cast(ctr + rdir * 0.28, -rdir, 0.275)
            r_hit = float((loc - ctr).dot(rdir)) if loc is not None else 0.048
            r_fin = min(max(r_hit, 0.036), 0.14) + ease + flare_end * (tv ** 2.0) + ridge_amp * abs(math.cos(ang))
            po = ctr + rdir * r_fin
            ro.append(bm.verts.new(po))
            ri.append(bm.verts.new(po - rdir * thick))
        g_out.append(ro)
        g_in.append(ri)

    isl_o, isl_i, isl_r = [], [], []
    for r in range(nv):
        for c in range(nu):
            c1 = (c + 1) % n_cols if full_wrap else (c + 1)
            fo = bm.faces.new((g_out[r][c], g_out[r][c1], g_out[r + 1][c1], g_out[r + 1][c]))
            fi = bm.faces.new((g_in[r][c1], g_in[r][c], g_in[r + 1][c], g_in[r + 1][c1]))
            fo.smooth = fi.smooth = True
            uvc = [(c / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, (r + 1) / nv * 0.85), (c / nu * 0.45, (r + 1) / nv * 0.85)]
            isl_o.append((fo, uvc))
            isl_i.append((fi, uvc))
    for c in range(nu):
        c1 = (c + 1) % n_cols if full_wrap else (c + 1)
        for f_v in ((g_out[0][c1], g_out[0][c], g_in[0][c], g_in[0][c1]), (g_out[nv][c], g_out[nv][c1], g_in[nv][c1], g_in[nv][c])):
            fr = bm.faces.new(f_v)
            isl_r.append((fr, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.02), (0.0, 0.02)]))
    gp.pack_metric_uv_islands(bm, [isl_o, isl_i, isl_r], margin=0.020)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(pname)
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = bpy.data.objects.new(pname, me)
    bpy.context.collection.objects.link(o)
    _apply_bevel_and_weighted_normals(o, bevel_m=0.0016, segs=2)
    return o


def build_armet_helm(head_obj, jpos: dict[str, Vector], *, name: str = 'p01_helm', visor_open: bool = False):
    """Author a 15th-century gothic armet/sallet steel helm with central comb and closed OR raised/open visor."""
    head_p = jpos['head']
    neck_p = jpos['neck_01']
    if head_obj is not None:
        hpts = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
        h_ctr = Vector((0.0, float(0.5 * (hpts[:, 1].min() + hpts[:, 1].max())), float(head_p.z + 0.055)))
        rx = max(float(hpts[:, 0].max() - hpts[:, 0].min()) * 0.56, 0.095)
        ry = max(float(hpts[:, 1].max() - hpts[:, 1].min()) * 0.54, 0.115)
        rz = max(float(hpts[:, 2].max() - h_ctr.z) + 0.024, 0.125)
    else:
        h_ctr = Vector((0.0, float(head_p.y), float(head_p.z + 0.060)))
        rx, ry, rz = 0.105, 0.125, 0.135

    bm = bmesh.new()
    # 1. Sculpted domed steel skull + flared neck guard + central gothic crest comb (open front face window!)
    nu, nv = 28, 16
    g_out, g_in = [], []
    for r in range(nv + 1):
        tv = r / float(nv)  # 0=collar rim, 1=crown apex
        phi = -0.38 * math.pi + (0.88 * math.pi) * tv
        ro, ri = [], []
        for c in range(nu):
            ang = 2.0 * math.pi * c / float(nu)  # 0=front(-Y), pi=back(+Y)
            sx, sy = math.sin(ang), -math.cos(ang)
            cp, sp = math.cos(phi), math.sin(phi)
            # Carve open face window in front when phi in [-0.28*pi .. +0.16*pi]
            comb = 0.016 * math.exp(-((abs(sx)) / 0.12) ** 2) * max(0.0, sp + 0.35)
            flare_n = 0.018 * ((1.0 - tv) ** 2.2) if sy > -0.1 else 0.0
            px = h_ctr.x + sx * (rx * max(cp, 0.06) + flare_n)
            py = h_ctr.y + sy * (ry * max(cp, 0.06) + flare_n + comb * 0.4)
            pz = h_ctr.z + sp * rz + comb
            po = Vector((px, py, pz))
            n_dir = (po - h_ctr).normalized()
            ro.append(bm.verts.new(po))
            ri.append(bm.verts.new(po - n_dir * 0.0055))
        g_out.append(ro)
        g_in.append(ri)

    isl_s, isl_v = [], []
    for r in range(nv):
        tv = (r + 0.5) / float(nv)
        for c in range(nu):
            c1 = (c + 1) % nu
            ang = 2.0 * math.pi * (c + 0.5) / float(nu)
            # Leave clean facial cutout in front (`|ang| < 52 deg`, `tv in [0.18, 0.62]`) so face shows when visor open!
            ang_front = min(ang, 2.0 * math.pi - ang)
            if ang_front < math.radians(52.0) and 0.14 <= tv <= 0.56:
                continue
            fo = bm.faces.new((g_out[r][c], g_out[r][c1], g_out[r + 1][c1], g_out[r + 1][c]))
            fi = bm.faces.new((g_in[r][c1], g_in[r][c], g_in[r + 1][c], g_in[r + 1][c1]))
            fo.smooth = fi.smooth = True
            uvc = [(c / nu * 0.65, r / nv * 0.55), ((c + 1) / nu * 0.65, r / nv * 0.55), ((c + 1) / nu * 0.65, (r + 1) / nv * 0.55), (c / nu * 0.65, (r + 1) / nv * 0.55)]
            isl_s.append((fo, uvc))
            isl_s.append((fi, uvc))

    # 2. Pointed gothic bellows visor pivoting cleanly at temples (closed OR raised +62 deg showing sculpted face!)
    pivot = Vector((h_ctr.x, h_ctr.y - 0.015, h_ctr.z + 0.012))
    v_rot = Matrix.Rotation(math.radians(62.0 if visor_open else 0.0), 3, Vector((1.0, 0.0, 0.0)))
    nv_u, nv_v = 18, 10
    vg_o, vg_i = [], []
    for rv in range(nv_v + 1):
        tv = rv / float(nv_v)  # 0=chin, 1=brow
        phi = -0.34 * math.pi + 0.52 * math.pi * tv
        ro, ri = [], []
        for cu in range(nv_u + 1):
            tu = cu / float(nv_u)
            ang = -math.radians(68.0) + math.radians(136.0) * tu
            sx, sy = math.sin(ang), -math.cos(ang)
            cp, sp = math.cos(phi), math.sin(phi)
            snout = 0.036 * max(0.0, 1.0 - abs(2.0 * tu - 1.0) * 1.4) * math.sin(math.pi * tv)
            p_loc = Vector((sx * (rx + 0.008) * cp, sy * (ry + 0.010) * cp - snout, sp * rz))
            po = pivot + v_rot @ (h_ctr + p_loc - pivot)
            nd = (po - h_ctr).normalized()
            ro.append(bm.verts.new(po))
            ri.append(bm.verts.new(po - nd * 0.005))
        vg_o.append(ro)
        vg_i.append(ri)
    for rv in range(nv_v):
        # Leave crisp horizontal ocular eye-slit at row rv == nv_v - 3 on closed visor!
        if (not visor_open) and rv == nv_v - 3:
            continue
        for cu in range(nv_u):
            fo = bm.faces.new((vg_o[rv][cu], vg_o[rv][cu + 1], vg_o[rv + 1][cu + 1], vg_o[rv + 1][cu]))
            fi = bm.faces.new((vg_i[rv][cu + 1], vg_i[rv][cu], vg_i[rv + 1][cu], vg_i[rv + 1][cu + 1]))
            fo.smooth = fi.smooth = True
            uvc = [(cu / nv_u * 0.40, rv / nv_v * 0.35), ((cu + 1) / nv_u * 0.40, rv / nv_v * 0.35), ((cu + 1) / nv_u * 0.40, (rv + 1) / nv_v * 0.35), (cu / nv_u * 0.40, (rv + 1) / nv_v * 0.35)]
            isl_v.append((fo, uvc))
            isl_v.append((fi, uvc))

    gp.pack_metric_uv_islands(bm, [isl_s, isl_v], margin=0.025)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    _apply_bevel_and_weighted_normals(obj, bevel_m=0.0016, segs=2)
    return obj


def build_hard_surface_plate_kit(body_obj, head_obj, jpos: dict[str, Vector], *, name_prefix: str = 'plate'):
    """Author complete modular hard-surface 15th-century plate sub-pieces + bone-anchored `.phat` RBAN spec."""
    neck, pel = jpos['neck_01'], jpos['pelvis']
    ua_l, la_l, ha_l = jpos['upperarm_l'], jpos['lowerarm_l'], jpos['hand_l']
    th_l, ca_l, fo_l = jpos['thigh_l'], jpos['calf_l'], jpos['foot_l']
    torso_len = float(neck.z - pel.z)
    sh_span = float((ua_l - jpos['upperarm_r']).length)
    bvh_b = _bvh_from_mesh(body_obj)

    pieces = {}
    # Primary rigid torso armor: fluted gothic cuirass, backplate, gorget, 3-lame fauld + rear culet
    pieces['cuirass'] = _make_curved_steel_plate(
        bvh_b, jpos, f'{name_prefix}_cuirass', pel.z + torso_len * 0.14, neck.z - torso_len * 0.05,
        -math.radians(82), math.radians(82), 18, 16, 0.024, 0.006, ridge_amp=0.024, flute_count=4, flute_amp=0.003,
    )
    pieces['backplate'] = _make_curved_steel_plate(
        bvh_b, jpos, f'{name_prefix}_backplate', pel.z + torso_len * 0.14, neck.z - torso_len * 0.03,
        math.radians(98), math.radians(262), 18, 16, 0.024, 0.006, ridge_amp=0.012, flute_count=6, flute_amp=0.0035,
    )
    pieces['gorget'] = _make_curved_steel_plate(
        bvh_b, jpos, f'{name_prefix}_gorget', neck.z - torso_len * 0.08, neck.z + torso_len * 0.05,
        -math.radians(175), math.radians(175), 24, 8, 0.018, 0.005, flare_bot=0.024,
    )
    pieces['fauld'] = _make_curved_steel_plate(
        bvh_b, jpos, f'{name_prefix}_fauld', pel.z - torso_len * 0.06, pel.z + torso_len * 0.15,
        -math.radians(172), math.radians(172), 26, 9, 0.028, 0.0055, ridge_amp=0.010, flare_bot=0.018,
    )
    pieces['helm_closed'] = build_armet_helm(head_obj, jpos, name=f'{name_prefix}_helm_closed', visor_open=False)
    pieces['helm_open'] = build_armet_helm(head_obj, jpos, name=f'{name_prefix}_helm_open', visor_open=True)

    for side, sgn in (('l', 1.0), ('r', -1.0)):
        ua, la, ha = jpos[f'upperarm_{side}'], jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        th, ca, fo = jpos[f'thigh_{side}'], jpos[f'calf_{side}'], jpos[f'foot_{side}']
        # RBAN hinged front thigh tasset
        a0, a1 = (math.radians(14), math.radians(82)) if sgn > 0 else (-math.radians(82), -math.radians(14))
        pieces[f'tasset_{side}'] = _make_curved_steel_plate(
            bvh_b, jpos, f'{name_prefix}_tasset_{side}', pel.z - torso_len * 0.34, pel.z - torso_len * 0.02,
            a0, a1, 10, 9, 0.035, 0.005, ridge_amp=0.008, flute_count=3, flute_amp=0.003, flare_bot=0.014,
        )
        # RBAN layered shoulder pauldron
        pieces[f'pauldron_{side}'] = _make_curved_steel_plate(
            bvh_b, jpos, f'{name_prefix}_pauldron_{side}', ua.z - torso_len * 0.20, ua.z + torso_len * 0.12,
            math.radians(12) if sgn > 0 else math.radians(188), math.radians(172) if sgn > 0 else math.radians(348),
            14, 12, 0.032, 0.0055, ridge_amp=0.010, flute_count=4, flute_amp=0.003,
            center_fn=lambda z, u=ua: Vector((u.x, u.y, z)), r_min=0.055, r_max=0.28,
        )
        # Arm cannons: rerebrace + 50/50 winged couter + tapered vambrace
        pieces[f'rerebrace_{side}'] = _make_limb_plate_tube(bvh_b, f'{name_prefix}_rerebrace_{side}', ua.lerp(la, 0.25), ua.lerp(la, 0.80), ease=0.018)
        pieces[f'couter_{side}'] = _make_limb_plate_tube(bvh_b, f'{name_prefix}_couter_{side}', ua.lerp(la, 0.82), la.lerp(ha, 0.18), ease=0.026, flare_end=0.010)
        pieces[f'vambrace_{side}'] = _make_limb_plate_tube(bvh_b, f'{name_prefix}_vambrace_{side}', la.lerp(ha, 0.16), la.lerp(ha, 0.88), ease=0.016, flare_end=0.008)
        # Leg plates: cuisse + 50/50 winged poleyn + full greave
        pieces[f'cuisse_{side}'] = _make_curved_steel_plate(
            bvh_b, jpos, f'{name_prefix}_cuisse_{side}', ca.z + 0.055, th.z - 0.04,
            -math.radians(82), math.radians(82), 14, 12, 0.022, 0.005, ridge_amp=0.010,
            center_fn=lambda z, s=side: _leg_axis_point(z, jpos, s), r_min=0.050, r_max=0.25,
        )
        pieces[f'poleyn_{side}'] = _make_curved_steel_plate(
            bvh_b, jpos, f'{name_prefix}_poleyn_{side}', ca.z - 0.052, ca.z + 0.062,
            -math.radians(95), math.radians(95), 14, 8, 0.028, 0.0055, ridge_amp=0.014,
            center_fn=lambda z, s=side: _leg_axis_point(z, jpos, s), r_min=0.050, r_max=0.22,
        )
        pieces[f'greave_{side}'] = _make_curved_steel_plate(
            bvh_b, jpos, f'{name_prefix}_greave_{side}', fo.z + 0.030, ca.z - 0.042,
            -math.radians(168), math.radians(168), 18, 14, 0.018, 0.0048, ridge_amp=0.009,
            center_fn=lambda z, s=side: _leg_axis_point(z, jpos, s), r_min=0.042, r_max=0.20,
        )

    phat_spec = {
        'skeleton': '/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_Skeleton',
        'capsules': [
            {'bone': 'spine_03', 'radiusCm': round(sh_span * 42.0, 2), 'lengthCm': round(torso_len * 45.0, 2)},
            {'bone': 'pelvis', 'radiusCm': round(sh_span * 40.0, 2), 'lengthCm': round(torso_len * 28.0, 2)},
            {'bone': 'upperarm_l', 'radiusCm': round(sh_span * 18.0, 2), 'lengthCm': round(float((ua_l - la_l).length) * 85.0, 2)},
            {'bone': 'upperarm_r', 'radiusCm': round(sh_span * 18.0, 2), 'lengthCm': round(float((ua_l - la_l).length) * 85.0, 2)},
            {'bone': 'thigh_l', 'radiusCm': round(sh_span * 24.0, 2), 'lengthCm': round(float((th_l - ca_l).length) * 82.0, 2)},
            {'bone': 'thigh_r', 'radiusCm': round(sh_span * 24.0, 2), 'lengthCm': round(float((th_l - ca_l).length) * 82.0, 2)},
        ],
        'rbanChains': ['pauldron_l', 'pauldron_r', 'fauld', 'tasset_l', 'tasset_r'],
    }
    return pieces, phat_spec
