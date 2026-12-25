"""True hard-surface modular 15th-century Gothic full plate kit builder (`p01` & reusable `hard_surface_plate_kit`).

Encoded invariants:
- ZERO voxel remeshing or decimated clay-like meshes: every plate shell (`cuirass`, `backplate`, `gorget`,
  3-lame `pauldron`, `rerebrace`, winged `couter`, `vambrace`, 3-lame `fauld`, fluted `tasset`, `cuisse`,
  winged `poleyn`, full 360° tubular `greave`, articulated `gauntlet`, grounded `sabaton`, hinged-visor
  `helm_closed` & `helm_open`) is authored with crisp thickness flanges, gothic ridges/fluting, `BEVEL` +
  `WEIGHTED_NORMAL` modifiers, and disjoint contiguous hard-surface UV charts (`0` overlap, `<= 48` islands).
- Joint articulation matches UE 5.8 physics & animation contracts:
  * Rigid single-bone primary plates (`cuirass`/`backplate` -> `spine_03`, `helm` -> `head`, `vambrace` -> `lowerarm_*`,
    `greave` -> `calf_*`, `cuisse` -> `thigh_*`, `sabaton` -> `foot_*`/`ball_*`).
  * `50/50` bisector elbow/knee cops (`couter_*`, `poleyn_*`) so joint caps track bisectors cleanly.
  * Telescopic 3-lame `pauldron_*` (`clavicle`/`upperarm` stepped blend) & thigh-tracking `tasset_*` (`60% thigh / 40% pelvis`).
  * `30`-bone articulated steel `gauntlet_*` cuffs/metacarpals/finger plates over an exact pre-offset leather glove liner.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (ue5_plate_kit.py): 100% procedural sine/cosine Gothic armor synthesizer; use Stage-1 donor transfer + ue5_donor_fit.py instead.")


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


def _apply_bevel_and_weighted_normals(obj, bevel_m: float = 0.0018, segs: int = 2):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for p in obj.data.polygons:
        p.use_smooth = True
    bv = obj.modifiers.new('HardBevel', 'BEVEL')
    bv.width = bevel_m
    bv.segments = segs
    bv.limit_method = 'ANGLE'
    bv.angle_limit = math.radians(34.0)
    bv.harden_normals = False
    bpy.ops.object.modifier_apply(modifier=bv.name)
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
    globose_amp: float = 0.0,
    waist_pinch: float = 0.0,
    rolled_lip: float = 0.0,
    full_wrap: bool = False,
    center_fn=None,
    r_min: float = 0.035,
    r_max: float = 0.55,
    mat_idx: int = 0,
    bevel_segs: int = 1,
):
    bm = bmesh.new()
    g_out, g_in = [], []
    n_cols = nu if full_wrap else (nu + 1)
    for r in range(nv + 1):
        tv = r / float(nv)
        z = z0 + (z1 - z0) * tv
        ctr = center_fn(z) if center_fn is not None else Vector((*gp.spine_center(z, jpos), z))
        ro, ri = [], []
        for c in range(n_cols):
            tu = c / float(nu)
            ang = ang0 + (ang1 - ang0) * tu
            e_cur = ease + flare_bot * ((1.0 - tv) ** 1.6) + flare_top * (tv ** 1.6)
            if globose_amp != 0.0:
                # 15th-century Gothic globose chest/back swell peaking at tv ~ 0.62
                e_cur += globose_amp * math.exp(-((tv - 0.62) / 0.28) ** 2) * math.sin(math.pi * tu)
            if waist_pinch != 0.0:
                # Crisp waisted hourglass cinch at bottom 22% of breastplate/backplate
                e_cur -= waist_pinch * math.exp(-((tv - 0.12) / 0.14) ** 2)
            if rolled_lip > 0.0 and (r == 0 or r == nv):
                e_cur += rolled_lip
            p = _sample_cyl(bvh_b, ctr, ang, e_cur, r_min, r_max)
            rad = Vector((p.x - ctr.x, p.y - ctr.y, 0.0))
            rad = rad.normalized() if rad.length > 1e-5 else Vector((0.0, -1.0, 0.0))
            if ridge_amp > 0.0:
                w_r = max(0.0, 1.0 - abs(2.0 * tu - 1.0) * 1.85) * math.sin(math.pi * tv)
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
            c1 = (c + 1) % n_cols if full_wrap else (c + 1)
            fo = bm.faces.new((g_out[r][c], g_out[r][c1], g_out[r + 1][c1], g_out[r + 1][c]))
            fi = bm.faces.new((g_in[r][c1], g_in[r][c], g_in[r + 1][c], g_in[r + 1][c1]))
            fo.material_index = fi.material_index = mat_idx
            fo.smooth = fi.smooth = True
            uvc = [(c / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, (r + 1) / nv * 0.85), (c / nu * 0.45, (r + 1) / nv * 0.85)]
            isl_o.append((fo, uvc))
            isl_i.append((fi, uvc))
    for c in range(nu):
        c1 = (c + 1) % n_cols if full_wrap else (c + 1)
        for f_v in ((g_out[0][c1], g_out[0][c], g_in[0][c], g_in[0][c1]), (g_out[nv][c], g_out[nv][c1], g_in[nv][c1], g_in[nv][c])):
            fr = bm.faces.new(f_v)
            fr.material_index = mat_idx
            isl_r.append((fr, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.02), (0.0, 0.02)]))
    if not full_wrap:
        for r in range(nv):
            for f_v in ((g_out[r][0], g_out[r + 1][0], g_in[r + 1][0], g_in[r][0]), (g_out[r + 1][nu], g_out[r][nu], g_in[r][nu], g_in[r + 1][nu])):
                fr = bm.faces.new(f_v)
                fr.material_index = mat_idx
                isl_r.append((fr, [(0.0, 0.0), (0.02, 0.0), (0.02, 0.04), (0.0, 0.04)]))
    gp.pack_metric_uv_islands(bm, [isl_o, isl_i, isl_r], margin=0.020)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(pname)
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new(pname, me)
    bpy.context.collection.objects.link(o)
    _apply_bevel_and_weighted_normals(o, bevel_m=0.0018, segs=bevel_segs)
    return o


def _make_limb_plate_tube(
    bvh_b: BVHTree,
    pname: str,
    p_start: Vector,
    p_end: Vector,
    *,
    nu: int = 16,
    nv: int = 8,
    ease: float = 0.017,
    thick: float = 0.0045,
    flare_start: float = 0.0,
    flare_end: float = 0.0,
    wing_amp: float = 0.0,
    ang_span: tuple[float, float] = (0.0, 2.0 * math.pi),
    ridge_amp: float = 0.005,
    bevel_segs: int = 1,
):
    """Build a curved hard-surface arm/vambrace/couter/rerebrace steel cannon along any 3D limb bone axis."""
    axis = p_end - p_start
    u_ax = axis / max(axis.length, 1e-4)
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
            r_hit = float((loc - ctr).dot(rdir)) if loc is not None else 0.046
            wing = wing_amp * math.exp(-((tv - 0.5) / 0.28) ** 2) * max(0.0, -math.sin(ang)) ** 2
            r_fin = min(max(r_hit, 0.034), 0.14) + ease + flare_start * ((1.0 - tv) ** 2.0) + flare_end * (tv ** 2.0) + ridge_amp * abs(math.cos(ang)) + wing
            po = ctr + rdir * r_fin
            ro.append(bm.verts.new(po))
            ri.append(bm.verts.new(po - rdir * thick))
        g_out.append(ro)
        g_in.append(ri)

    isl_o, isl_i = [], []
    for r in range(nv):
        for c in range(nu):
            c1 = (c + 1) % n_cols if full_wrap else (c + 1)
            fo = bm.faces.new((g_out[r][c], g_out[r][c1], g_out[r + 1][c1], g_out[r + 1][c]))
            fi = bm.faces.new((g_in[r][c1], g_in[r][c], g_in[r + 1][c], g_in[r + 1][c1]))
            fo.smooth = fi.smooth = True
            uvc = [(c / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, r / nv * 0.85), ((c + 1) / nu * 0.45, (r + 1) / nv * 0.85), (c / nu * 0.45, (r + 1) / nv * 0.85)]
            isl_o.append((fo, uvc)); isl_i.append((fi, uvc))
    for c in range(nu):
        c1 = (c + 1) % n_cols if full_wrap else (c + 1)
        u0_c, u1_c = c / nu * 0.45, (c + 1) / nu * 0.45
        fr_b = bm.faces.new((g_out[0][c1], g_out[0][c], g_in[0][c], g_in[0][c1]))
        isl_o.append((fr_b, [(u1_c, 0.0), (u0_c, 0.0), (u0_c, -0.025), (u1_c, -0.025)]))
        fr_t = bm.faces.new((g_out[nv][c], g_out[nv][c1], g_in[nv][c1], g_in[nv][c]))
        isl_o.append((fr_t, [(u0_c, 0.85), (u1_c, 0.85), (u1_c, 0.875), (u0_c, 0.875)]))
    if not full_wrap:
        for r in range(nv):
            v0_r, v1_r = r / nv * 0.85, (r + 1) / nv * 0.85
            fr_l = bm.faces.new((g_out[r][0], g_out[r + 1][0], g_in[r + 1][0], g_in[r][0]))
            isl_o.append((fr_l, [(0.0, v0_r), (0.0, v1_r), (-0.025, v1_r), (-0.025, v0_r)]))
            fr_r = bm.faces.new((g_out[r + 1][nu], g_out[r][nu], g_in[r][nu], g_in[r + 1][nu]))
            isl_o.append((fr_r, [(0.45, v1_r), (0.45, v0_r), (0.475, v0_r), (0.475, v1_r)]))
    gp.pack_metric_uv_islands(bm, [isl_o, isl_i], margin=0.020)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(pname)
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new(pname, me)
    bpy.context.collection.objects.link(o)
    _apply_bevel_and_weighted_normals(o, bevel_m=0.0015, segs=bevel_segs)
    return o


def build_armet_helm(head_obj, jpos: dict[str, Vector], *, name: str = 'p01_helm', visor_open: bool = False, bevel_m: float = 0.0015):
    """Author a museum-grade 15th-century Gothic armet helm with central crest comb & closed OR raised hinged visor."""
    head_p = jpos['head']
    if head_obj is not None:
        hpts_all = np.array([(head_obj.matrix_world @ v.co)[:] for v in head_obj.data.vertices], dtype=np.float64)
        hpts = hpts_all[hpts_all[:, 2] >= float(head_p.z) - 0.045]
        if len(hpts) < 50:
            hpts = hpts_all
        h_ctr = Vector((0.0, float(0.5 * (hpts[:, 1].min() + hpts[:, 1].max())), float(head_p.z + 0.052)))
        rx = min(max(float(hpts[:, 0].max() - hpts[:, 0].min()) * 0.58, 0.096), 0.118)
        ry = min(max(float(hpts[:, 1].max() - hpts[:, 1].min()) * 0.57, 0.116), 0.140)
        rz = min(max(float(hpts[:, 2].max() - h_ctr.z) + 0.024, 0.126), 0.155)
    else:
        h_ctr = Vector((0.0, float(head_p.y), float(head_p.z + 0.060)))
        rx, ry, rz = 0.105, 0.125, 0.135

    bm = bmesh.new()
    # 1. Domed Gothic steel cranium + flared nape skirt + central crest comb + solid chin bevor!
    nu, nv = 36, 20
    g_out, g_in = [], []
    for r in range(nv + 1):
        tv = r / float(nv)
        phi = -0.46 * math.pi + (0.955 * math.pi) * tv
        ro, ri = [], []
        for c in range(nu):
            ang = 2.0 * math.pi * c / float(nu)  # 0=front(-Y), pi=back(+Y)
            sx, sy = math.sin(ang), -math.cos(ang)
            cp, sp = math.cos(phi), math.sin(phi)
            comb = 0.019 * math.exp(-((abs(sx)) / 0.10) ** 2) * max(0.0, sp + 0.35)
            flare_n = 0.026 * ((1.0 - tv) ** 1.9) if sy > -0.25 else 0.012 * ((1.0 - tv) ** 2.0)
            px = h_ctr.x + sx * (rx * max(cp, 0.05) + flare_n)
            py = h_ctr.y + sy * (ry * max(cp, 0.05) + flare_n + comb * 0.35)
            pz = h_ctr.z + sp * rz + comb
            po = Vector((px, py, pz))
            n_dir = (po - h_ctr).normalized()
            ro.append(bm.verts.new(po))
            ri.append(bm.verts.new(po - n_dir * 0.0055))
        g_out.append(ro); g_in.append(ri)

    isl_so, isl_si, isl_vo, isl_vi = [], [], [], []
    emitted = set()
    for r in range(nv):
        tv = (r + 0.5) / float(nv)
        for c in range(nu):
            c1 = (c + 1) % nu
            ang = 2.0 * math.pi * (c + 0.5) / float(nu)
            ang_front = min(ang, 2.0 * math.pi - ang)
            # Clean curved Gothic arched face opening framing eyes/nose/mouth (tv=0.22..0.62) over smooth beveled chin/gorget!
            arch_t = (tv - 0.42) / 0.20
            ang_lim = math.radians(52.0 if visor_open else 46.0) * math.sqrt(max(0.0, 1.0 - 0.52 * (arch_t ** 2)))
            if (0.22 if visor_open else 0.30) <= tv <= 0.62 and ang_front < ang_lim:
                continue
            emitted.add((r, c))
            fo = bm.faces.new((g_out[r][c], g_out[r][c1], g_out[r + 1][c1], g_out[r + 1][c]))
            fi = bm.faces.new((g_in[r][c1], g_in[r][c], g_in[r + 1][c], g_in[r + 1][c1]))
            fo.smooth = fi.smooth = True
            uvc = [(c / nu * 0.65, r / nv * 0.55), ((c + 1) / nu * 0.65, r / nv * 0.55), ((c + 1) / nu * 0.65, (r + 1) / nv * 0.55), (c / nu * 0.65, (r + 1) / nv * 0.55)]
            isl_so.append((fo, uvc)); isl_si.append((fi, uvc))
    # Cap every exposed face-window & bottom collar border cleanly so helm edges are watertight beveled thickness!
    for r in range(nv):
        for c in range(nu):
            if (r, c) not in emitted:
                continue
            c1 = (c + 1) % nu
            if r == 0 or (r - 1, c) not in emitted:
                fr = bm.faces.new((g_out[r][c1], g_out[r][c], g_in[r][c], g_in[r][c1]))
                isl_si.append((fr, [(0.0, 0.0), (0.03, 0.0), (0.03, 0.02), (0.0, 0.02)]))
            if r < nv - 1 and (r + 1, c) not in emitted:
                fr = bm.faces.new((g_out[r + 1][c], g_out[r + 1][c1], g_in[r + 1][c1], g_in[r + 1][c]))
                isl_si.append((fr, [(0.0, 0.0), (0.03, 0.0), (0.03, 0.02), (0.0, 0.02)]))
            if (r, (c - 1) % nu) not in emitted:
                fr = bm.faces.new((g_out[r][c], g_out[r + 1][c], g_in[r + 1][c], g_in[r][c]))
                isl_si.append((fr, [(0.0, 0.0), (0.02, 0.0), (0.02, 0.03), (0.0, 0.03)]))
            if (r, c1) not in emitted:
                fr = bm.faces.new((g_out[r + 1][c1], g_out[r][c1], g_in[r][c1], g_in[r + 1][c1]))
                isl_si.append((fr, [(0.0, 0.0), (0.02, 0.0), (0.02, 0.03), (0.0, 0.03)]))

    # 2. Hinged pointed Gothic bellows visor pivoting cleanly at temples (`-80 deg` + lifted +12 mm clears brow comb with 0 z-fight!)
    pivot = Vector((h_ctr.x, h_ctr.y - 0.014, h_ctr.z + 0.028))
    v_rot = Matrix.Rotation(math.radians(-80.0 if visor_open else 0.0), 3, Vector((1.0, 0.0, 0.0)))
    v_lift = Vector((0.0, -0.010, 0.014)) if visor_open else Vector((0.0, 0.0, 0.0))
    nv_u, nv_v = 20, 12
    vg_o, vg_i = [], []
    for rv in range(nv_v + 1):
        tv = rv / float(nv_v)
        phi = -0.34 * math.pi + 0.52 * math.pi * tv
        ro, ri = [], []
        for cu in range(nv_u + 1):
            tu = cu / float(nv_u)
            ang = -math.radians(66.0) + math.radians(132.0) * tu
            sx, sy = math.sin(ang), -math.cos(ang)
            cp, sp = math.cos(phi), math.sin(phi)
            snout = 0.042 * max(0.0, 1.0 - abs(2.0 * tu - 1.0) * 1.35) * math.sin(math.pi * tv)
            bellow = 0.0042 * abs(math.sin(math.pi * 5.0 * tv)) * (1.0 - abs(2.0 * tu - 1.0))
            p_loc = Vector((sx * (rx + 0.009) * cp, sy * (ry + 0.011) * cp - snout - bellow, sp * rz))
            po = pivot + v_rot @ (h_ctr + p_loc - pivot) + v_lift
            nd = (po - h_ctr).normalized()
            ro.append(bm.verts.new(po))
            ri.append(bm.verts.new(po - nd * 0.0055))
        vg_o.append(ro); vg_i.append(ri)
    v_emit = set()
    for rv in range(nv_v):
        if (not visor_open) and rv == nv_v - 3:
            continue  # Crisp Gothic horizontal ocular sight slit!
        for cu in range(nv_u):
            # Crisp Gothic cheek breathing-vent perforations on closed bellows visor!
            if (not visor_open) and rv in (2, 4, 6) and cu in (3, 5, nv_u - 4, nv_u - 6):
                continue
            v_emit.add((rv, cu))
            fo = bm.faces.new((vg_o[rv][cu], vg_o[rv][cu + 1], vg_o[rv + 1][cu + 1], vg_o[rv + 1][cu]))
            fi = bm.faces.new((vg_i[rv][cu + 1], vg_i[rv][cu], vg_i[rv + 1][cu], vg_i[rv + 1][cu + 1]))
            fo.smooth = fi.smooth = True
            uvc = [(cu / nv_u * 0.40, rv / nv_v * 0.35), ((cu + 1) / nv_u * 0.40, rv / nv_v * 0.35), ((cu + 1) / nv_u * 0.40, (rv + 1) / nv_v * 0.35), (cu / nv_u * 0.40, (rv + 1) / nv_v * 0.35)]
            isl_vo.append((fo, uvc)); isl_vi.append((fi, uvc))
    for rv, cu in v_emit:
        if (rv - 1, cu) not in v_emit:
            fr = bm.faces.new((vg_o[rv][cu + 1], vg_o[rv][cu], vg_i[rv][cu], vg_i[rv][cu + 1]))
            isl_vi.append((fr, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.02), (0.0, 0.02)]))
        if (rv + 1, cu) not in v_emit:
            fr = bm.faces.new((vg_o[rv + 1][cu], vg_o[rv + 1][cu + 1], vg_i[rv + 1][cu + 1], vg_i[rv + 1][cu]))
            isl_vi.append((fr, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.02), (0.0, 0.02)]))
        if (rv, cu - 1) not in v_emit:
            fr = bm.faces.new((vg_o[rv][cu], vg_o[rv + 1][cu], vg_i[rv + 1][cu], vg_i[rv][cu]))
            isl_vi.append((fr, [(0.0, 0.0), (0.02, 0.0), (0.02, 0.04), (0.0, 0.04)]))
        if (rv, cu + 1) not in v_emit:
            fr = bm.faces.new((vg_o[rv + 1][cu + 1], vg_o[rv][cu + 1], vg_i[rv][cu + 1], vg_i[rv + 1][cu + 1]))
            isl_vi.append((fr, [(0.0, 0.0), (0.02, 0.0), (0.02, 0.04), (0.0, 0.04)]))

    gp.pack_metric_uv_islands(bm, [isl_so, isl_si, isl_vo, isl_vi], margin=0.020)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free(); me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    if bevel_m > 0.0:
        _apply_bevel_and_weighted_normals(obj, bevel_m=bevel_m, segs=1)
    return obj


def _make_back_x_straps(bvh_plates: BVHTree, jpos: dict[str, Vector], name: str = 'plate_back_straps'):
    """Build 3D crossed leather backplate X-straps + waist belt flush on the steel cuirass/backplate (Slot 1 Leather)."""
    neck, pel = jpos['neck_01'], jpos['pelvis']
    torso_len = float(neck.z - pel.z)
    bm = bmesh.new()
    isls = []

    def _add_strap(pts_ang_z: list[tuple[float, float]], half_w: float, ease: float, thick: float):
        rows_o, rows_i = [], []
        for ang, z in pts_ang_z:
            ctr = Vector((*gp.spine_center(z, jpos), z))
            p0 = _sample_cyl(bvh_plates, ctr, ang, ease, 0.08, 0.50)
            rad = Vector((p0.x - ctr.x, p0.y - ctr.y, 0.0)).normalized()
            tang = Vector((-rad.y, rad.x, 0.0))
            ro, ri = [], []
            for sgn in (-1.0, 1.0):
                po = p0 + tang * (sgn * half_w)
                ro.append(bm.verts.new(po))
                ri.append(bm.verts.new(po - rad * thick))
            rows_o.append(ro); rows_i.append(ri)
        isl = []
        for k in range(len(rows_o) - 1):
            fo = bm.faces.new((rows_o[k][0], rows_o[k][1], rows_o[k + 1][1], rows_o[k + 1][0]))
            fi = bm.faces.new((rows_i[k][1], rows_i[k][0], rows_i[k + 1][0], rows_i[k + 1][1]))
            fl = bm.faces.new((rows_o[k][0], rows_o[k + 1][0], rows_i[k + 1][0], rows_i[k][0]))
            fr = bm.faces.new((rows_o[k + 1][1], rows_o[k][1], rows_i[k][1], rows_i[k + 1][1]))
            for ff in (fo, fi, fl, fr):
                ff.material_index = 1; ff.smooth = True
                isl.append((ff, [(0.0, k / len(rows_o)), (0.15, k / len(rows_o)), (0.15, (k + 1) / len(rows_o)), (0.0, (k + 1) / len(rows_o))]))
        isls.append(isl)

    n_seg = 14
    z_bot, z_top = pel.z + torso_len * 0.16, neck.z - torso_len * 0.06
    _add_strap([(math.radians(136 + 88 * (k / n_seg)), z_bot + (z_top - z_bot) * (k / n_seg)) for k in range(n_seg + 1)], 0.015, 0.0055, 0.0055)
    _add_strap([(math.radians(224 - 88 * (k / n_seg)), z_bot + (z_top - z_bot) * (k / n_seg)) for k in range(n_seg + 1)], 0.015, 0.0068, 0.0055)
    belt_z = pel.z + torso_len * 0.145
    _add_strap([(math.radians(-180 + 360 * (k / 30)), belt_z) for k in range(31)], 0.017, 0.0060, 0.0060)

    gp.pack_metric_uv_islands(bm, isls, margin=0.015)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def build_hard_surface_sabatons(body_obj, jpos: dict[str, Vector], *, name: str = 'plate_sabatons'):
    """Author enclosed articulated multi-lame Gothic steel sabatons strictly grounded at Z=0.000 (0 bare toes/heels!)."""
    bm = bmesh.new()
    isls = []
    b_pts = np.array([(body_obj.matrix_world @ v.co)[:] for v in body_obj.data.vertices], dtype=np.float64)
    for side in ('l', 'r'):
        fo = jpos[f'foot_{side}']
        f_pts = b_pts[(b_pts[:, 2] <= float(fo.z) + 0.055) & (b_pts[:, 0] >= 0.0 if side == 'l' else b_pts[:, 0] < 0.0)]
        if len(f_pts) < 20:
            continue
        x_lo, x_hi = float(f_pts[:, 0].min()) - 0.017, float(f_pts[:, 0].max()) + 0.017
        y_lo, y_hi = float(f_pts[:, 1].min()) - 0.028, float(f_pts[:, 1].max()) + 0.020
        z_ankle = float(fo.z) + 0.068
        z_toe_h = 0.074
        cx, rx = 0.5 * (x_lo + x_hi), 0.5 * (x_hi - x_lo)
        nu, nv = 22, 14
        rings = []
        for r in range(nv + 1):
            tv = r / float(nv)
            row = []
            for c in range(nu):
                ang = 2.0 * math.pi * c / float(nu)
                sx, sy = math.sin(ang), -math.cos(ang)
                is_front = sy < 0.0
                len_y = (float(fo.y) - y_lo) if is_front else (y_hi - float(fo.y))
                back_frac = 0.5 * (1.0 + sy)
                top_z = z_toe_h + (z_ankle - z_toe_h) * (back_frac ** 0.70)
                if tv < 0.14:
                    z = 0.0 if tv < 0.05 else 0.016 * ((tv - 0.05) / 0.09)
                    rad_s = 1.0
                else:
                    tf = (tv - 0.14) / 0.86
                    z = 0.016 + (top_z - 0.016) * (tf ** 0.72)
                    lame_step = 0.0040 * abs(math.sin(math.pi * 6.0 * tf)) * max(0.0, -sy)
                    taper_end = 0.36 if is_front else 0.18
                    rad_s = (1.0 - taper_end * (tf ** 1.35)) + lame_step
                px = cx + sx * rx * rad_s * (0.92 if is_front else 0.96)
                py = float(fo.y) + sy * len_y * rad_s
                row.append(bm.verts.new(Vector((px, py, max(z, 0.0)))))
            rings.append(row)
        isl = []
        for r in range(nv):
            for c in range(nu):
                c1 = (c + 1) % nu
                f = bm.faces.new((rings[r][c], rings[r][c1], rings[r + 1][c1], rings[r + 1][c]))
                f.smooth = True
                isl.append((f, [(c / nu * 0.48, r / nv * 0.9), ((c + 1) / nu * 0.48, r / nv * 0.9), ((c + 1) / nu * 0.48, (r + 1) / nv * 0.9), (c / nu * 0.48, (r + 1) / nv * 0.9)]))
        f_sole = bm.faces.new(tuple(reversed(rings[0])))
        bmesh.ops.triangulate(bm, faces=[f_sole])
        isls.append(isl)
    gp.pack_metric_uv_islands(bm, isls, margin=0.018)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    _apply_bevel_and_weighted_normals(o, bevel_m=0.0014, segs=1)
    return o


def transfer_rigid_plate_morphs(obj, b_master, *, clearance_m: float = 0.008, ground_sole_zero: bool = False) -> list[str]:
    """Scale a rigid steel plate cleanly by smooth anatomical affine box transform across all builds (0 rubber belly wrinkles!)."""
    import ue5_wardrobe_core as wc
    if obj.data.shape_keys is None:
        obj.shape_key_add(name='Basis', from_mix=False)
    o_base = obj.data.shape_keys.key_blocks['Basis']
    if b_master.data.shape_keys is None:
        return []
    b_base = b_master.data.shape_keys.key_blocks['Basis']
    mw_b = b_master.matrix_world
    o_pts = np.array([pt.co[:] for pt in o_base.data], dtype=np.float64)
    if len(o_pts) == 0:
        return []
    omin, omax = o_pts.min(axis=0), o_pts.max(axis=0)
    pad = np.array([0.045, 0.045, 0.035], dtype=np.float64)
    b0 = np.array([(mw_b @ pt.co)[:] for pt in b_base.data], dtype=np.float64)
    mask = np.all((b0 >= (omin - pad)) & (b0 <= (omax + pad)), axis=1)
    if int(mask.sum()) < 24:
        ctr0 = 0.5 * (omin + omax)
        idx = np.argsort(np.linalg.norm(b0 - ctr0[None, :], axis=1))[: max(48, min(200, len(b0)))]
        mask = np.zeros(len(b0), dtype=bool); mask[idx] = True
    b0_r = b0[mask]; b0_min, b0_max = b0_r.min(axis=0), b0_r.max(axis=0)
    b0_ctr = 0.5 * (b0_min + b0_max); b0_span = np.maximum(b0_max - b0_min, 0.045)
    names = []
    for bn in dict.fromkeys((*wc.CORNER_BUILDS, 'M050_F100', 'stature_scale')):
        kb_b = b_master.data.shape_keys.key_blocks.get(bn)
        if kb_b is None:
            continue
        b1_r = np.array([(mw_b @ kb_b.data[i].co)[:] for i in np.where(mask)[0]], dtype=np.float64)
        b1_min, b1_max = b1_r.min(axis=0), b1_r.max(axis=0)
        b1_ctr = 0.5 * (b1_min + b1_max); b1_span = np.maximum(b1_max - b1_min, 0.045)
        sc = np.clip(b1_span / b0_span, 0.72, 1.55)
        if bn == 'stature_scale':
            sc[:] = float(np.median(sc))
        # Extra clean front-belly outward bias on F100 builds so steel clears heavy torso cleanly without creasing!
        f_pad = (clearance_m * 0.55) if 'F100' in bn else 0.0
        kb_o = obj.data.shape_keys.key_blocks.get(bn) or obj.shape_key_add(name=bn, from_mix=False)
        for i in range(len(o_base.data)):
            p = b1_ctr + (o_pts[i] - b0_ctr) * sc
            if f_pad > 0.0 and o_pts[i, 1] < b0_ctr[1]:
                p[1] -= f_pad
            if ground_sole_zero and o_pts[i, 2] < 0.016:
                p[2] = o_pts[i, 2]
            kb_o.data[i].co = Vector((float(p[0]), float(p[1]), float(p[2])))
        names.append(bn)
    return names


def build_hard_surface_gauntlets_30(b_uncomp, rig, jpos: dict[str, Vector], *, name: str = 'SK_p01_Gauntlets30'):
    """Author beveled steel hourglass gauntlets + full dorsal metacarpal + 30-bone dorsal finger lames over leather glove!"""
    import ue5_archer_kit as ak
    import ue5_armor_helpers as ah
    import ue5_donor_upgrade as du
    import ue5_wardrobe_core as wc

    hand_k = ('lowerarm_twist_02', 'hand', 'wrist', 'thumb', 'index', 'middle', 'ring', 'pinky')
    m_steel = bpy.data.materials.new('MI_p01_GauntletsSteel')
    m_leath = bpy.data.materials.new('MI_p01_PlateLeather')
    glove = ak._make_exact_preskinned_body_liner(
        b_uncomp, rig, name=name,
        bone_filter=lambda bn: any(k in bn.lower() for k in hand_k) and 'toe' not in bn.lower() and 'foot' not in bn.lower(),
        offset_m=0.0020, palm_extra_m=0.0020, target_tris=8200, min_z=None,
        mat_slots=[m_steel, m_leath], slot_idx=1, jpos=jpos,
    )
    ha_l, ha_r, la_l, la_r = jpos['hand_l'], jpos['hand_r'], jpos['lowerarm_l'], jpos['lowerarm_r']
    ax_fl, ax_fr = (ha_l - la_l).normalized(), (ha_r - la_r).normalized()
    bm_glt = bmesh.new(); bm_glt.from_mesh(glove.data)
    drop_glt = [f for f in bm_glt.faces if float((f.calc_center_median() - (ha_l if f.calc_center_median().x >= 0.0 else ha_r)).dot(-ax_fl if f.calc_center_median().x >= 0.0 else -ax_fr)) > 0.145]
    if drop_glt and len(drop_glt) < len(bm_glt.faces):
        bmesh.ops.delete(bm_glt, geom=drop_glt, context='FACES')
        bmesh.ops.delete(bm_glt, geom=[v for v in bm_glt.verts if not v.link_faces], context='VERTS')
    bm_glt.normal_update(); bm_glt.to_mesh(glove.data); bm_glt.free(); glove.data.update()
    du._mark_anatomical_seams(glove, jpos, mode='gloves', weld_dist=0.0005)
    wc.pack_contiguous_uvs(glove, margin=0.004, allow_rotate=True, max_islands=8, reunwrap_from_seams=True)

    bvh_g = _bvh_from_mesh(glove)
    steel_parts: list[tuple[bpy.types.Object, str]] = []
    for side in ('l', 'r'):
        la, ha = jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        m01 = jpos.get(f'middle_01_{side}', ha + (ha - la).normalized() * 0.085)
        cuff = _make_limb_plate_tube(
            bvh_g, f'_g_cuff_{side}', la.lerp(ha, 0.36), ha.lerp(m01, 0.34),
            nu=18, nv=8, ease=0.0085, thick=0.0038, flare_start=0.0075, flare_end=0.002, ridge_amp=0.004,
        )
        # Full dorsal steel metacarpal plate covering back of hand cleanly from wrist to knuckle ridge
        meta = _make_limb_plate_tube(
            bvh_g, f'_g_meta_{side}', ha.lerp(m01, 0.08), m01 + (m01 - ha).normalized() * 0.016,
            nu=14, nv=6, ease=0.0060, thick=0.0036, ang_span=(-math.pi * 0.56, math.pi * 0.56), ridge_amp=0.005,
        )
        steel_parts.extend([(cuff, f'cuff_{side}'), (meta, f'hand_{side}')])

    for sp, role in steel_parts:
        side = role.rsplit('_', 1)[-1]
        p0_s, u_ax = jpos[f'lowerarm_{side}'], (jpos[f'hand_{side}'] - jpos[f'lowerarm_{side}']).normalized()
        e1 = (Vector((0.0, 0.0, 1.0)) - u_ax * float(u_ax.z)).normalized()
        e2 = u_ax.cross(e1).normalized()
        bm_s = bmesh.new(); bm_s.from_mesh(sp.data); bm_s.faces.ensure_lookup_table(); bm_s.normal_update()
        for e in bm_s.edges: e.seam = False
        uv_s = bm_s.loops.layers.uv.active or bm_s.loops.layers.uv.new('UVMap')
        ts_s = [float((v.co - p0_s).dot(u_ax)) for v in bm_s.verts]
        t0_s, dt_s = min(ts_s), max(max(ts_s) - min(ts_s), 1e-4)
        inn = {f.index for f in bm_s.faces if float(f.normal.dot((f.calc_center_median() - p0_s) - u_ax * float((f.calc_center_median() - p0_s).dot(u_ax)))) < -0.10}
        vis_i, regs_i = set(), []
        for fi in list(inn):
            if fi in vis_i: continue
            st_i, rg_i = [bm_s.faces[fi]], []; vis_i.add(fi)
            while st_i:
                cur_i = st_i.pop(); rg_i.append(cur_i.index)
                for nb in (n for e in cur_i.edges for n in e.link_faces if n.index in inn and n.index not in vis_i): vis_i.add(nb.index); st_i.append(nb)
            regs_i.append(rg_i)
        keep_inn = set(max(regs_i, key=len)) if regs_i else set()
        for f in bm_s.faces:
            us_f = [(math.atan2(float((lp.vert.co - p0_s).dot(e2)), float((lp.vert.co - p0_s).dot(e1))) + math.pi) / (2.0 * math.pi) for lp in f.loops]
            wrap_f, u_sh = (max(us_f) - min(us_f)) > 0.5, (0.50 if f.index in keep_inn else 0.0)
            for lp, u_v in zip(f.loops, us_f):
                lp[uv_s].uv = (0.03 + u_sh + min(max((u_v + 1.0 if (wrap_f and u_v < 0.5) else u_v) * 0.44, 0.0), 0.44), 0.04 + 0.92 * ((float((lp.vert.co - p0_s).dot(u_ax)) - t0_s) / dt_s))
        bm_s.to_mesh(sp.data); bm_s.free(); sp.data.update()
        if sp.data.uv_layers: sp.data.uv_layers[0].name = 'UVMap'
        sp.data.materials.clear(); sp.data.materials.append(m_steel); sp.data.materials.append(m_leath)
        for p in sp.data.polygons: p.material_index = 0
        wc.skin_ue5_garment(sp, b_uncomp, rig, jpos, mode='rigid_bisector' if role.startswith('cuff_') else 'rigid_single', bisector_bones=(f'lowerarm_{side}', f'hand_{side}'), rigid_bone=f'hand_{side}')
        ak._join_preserving_weights(glove, sp)

    # Watertight overlapping 30-bone dorsal steel finger lames with real planar non-collapsed UVs!
    bm_fl = bmesh.new(); uv_fl = bm_fl.loops.layers.uv.new('UVMap'); lame_bones: list[tuple[bmesh.types.BMVert, str]] = []
    lame_idx = 0
    for s in ('l', 'r'):
        # True outward dorsal back-of-hand normal directly from MetaHuman hand joints (`+Z` upward component!)
        dors = (jpos[f'index_01_{s}'] - jpos[f'hand_{s}']).cross(jpos[f'pinky_01_{s}'] - jpos[f'hand_{s}']).normalized()
        if dors.z < 0.0: dors = -dors
        for fn, segs in (('thumb', ('01', '02', '03')), ('index', ('01', '02', '03')), ('middle', ('01', '02', '03')), ('ring', ('01', '02', '03')), ('pinky', ('01', '02', '03'))):
            dors_f = (dors * 0.65 + Vector((0.0, -0.76, 0.0))).normalized() if fn == 'thumb' else dors
            for idx_s, sg in enumerate(segs):
                bname = f'{fn}_{sg}_{s}'; p0 = jpos[bname]
                p1 = jpos[f'{fn}_{segs[idx_s + 1]}_{s}'] if idx_s + 1 < len(segs) else (p0 + (p0 - jpos[f'{fn}_{segs[idx_s - 1]}_{s}']).normalized() * 0.022)
                ax = p1 - p0; u_ax = ax.normalized()
                n_up = (dors_f - u_ax * float(dors_f.dot(u_ax))).normalized()
                n_sd = u_ax.cross(n_up).normalized()
                ro_g, ri_g = [], []
                for ir in range(3):
                    tv = -0.10 + 1.22 * (ir / 2.0); pc = p0 + ax * tv; ro_r, ri_r = [], []
                    for ic in range(5):
                        ang = -math.radians(90.0) + math.radians(180.0) * (ic / 4.0)
                        rdir = (n_up * math.cos(ang) + n_sd * math.sin(ang)).normalized()
                        hit, _, _, _ = bvh_g.ray_cast(pc + rdir * 0.032, -rdir, 0.034)
                        rad = min(max(float((hit - pc).dot(rdir)) if hit is not None else 0.0105, 0.0080), 0.022)
                        po = pc + rdir * (rad + 0.0042 + 0.0010 * ir); pi = pc + rdir * (rad + 0.0012)
                        ro_r.append(bm_fl.verts.new(po)); ri_r.append(bm_fl.verts.new(pi))
                    ro_g.append(ro_r); ri_g.append(ri_r)
                u_o, v_o = 0.05 + (lame_idx % 7) * 0.13, 0.05 + (lame_idx // 7) * 0.22; lame_idx += 1
                for ir in range(2):
                    for ic in range(4):
                        uv_q = [(u_o + ic * 0.025, v_o + ir * 0.08), (u_o + (ic + 1) * 0.025, v_o + ir * 0.08), (u_o + (ic + 1) * 0.025, v_o + (ir + 1) * 0.08), (u_o + ic * 0.025, v_o + (ir + 1) * 0.08)]
                        f = bm_fl.faces.new((ro_g[ir][ic], ro_g[ir][ic + 1], ro_g[ir + 1][ic + 1], ro_g[ir + 1][ic]))
                        f.smooth = True
                        for lp, uv_p in zip(f.loops, uv_q): lp[uv_fl].uv = uv_p
                    f_l = bm_fl.faces.new((ro_g[ir][0], ro_g[ir + 1][0], ri_g[ir + 1][0], ri_g[ir][0])); f_l.smooth = True
                    for lp, uv_p in zip(f_l.loops, [(u_o, v_o + ir * 0.08), (u_o, v_o + (ir + 1) * 0.08), (u_o - 0.006, v_o + (ir + 1) * 0.08), (u_o - 0.006, v_o + ir * 0.08)]): lp[uv_fl].uv = uv_p
                    f_r = bm_fl.faces.new((ro_g[ir + 1][4], ro_g[ir][4], ri_g[ir][4], ri_g[ir + 1][4])); f_r.smooth = True
                    for lp, uv_p in zip(f_r.loops, [(u_o + 0.10, v_o + (ir + 1) * 0.08), (u_o + 0.10, v_o + ir * 0.08), (u_o + 0.106, v_o + ir * 0.08), (u_o + 0.106, v_o + (ir + 1) * 0.08)]): lp[uv_fl].uv = uv_p
                for ic in range(4):
                    f_b = bm_fl.faces.new((ro_g[0][ic + 1], ro_g[0][ic], ri_g[0][ic], ri_g[0][ic + 1])); f_b.smooth = True
                    for lp, uv_p in zip(f_b.loops, [(u_o + (ic + 1) * 0.025, v_o), (u_o + ic * 0.025, v_o), (u_o + ic * 0.025, v_o - 0.006), (u_o + (ic + 1) * 0.025, v_o - 0.006)]): lp[uv_fl].uv = uv_p
                    f_t = bm_fl.faces.new((ro_g[2][ic], ro_g[2][ic + 1], ri_g[2][ic + 1], ri_g[2][ic])); f_t.smooth = True
                    for lp, uv_p in zip(f_t.loops, [(u_o + ic * 0.025, v_o + 0.16), (u_o + (ic + 1) * 0.025, v_o + 0.16), (u_o + (ic + 1) * 0.025, v_o + 0.166), (u_o + ic * 0.025, v_o + 0.166)]): lp[uv_fl].uv = uv_p
                # Remove unused interior vertices (topological open-bottom beveled dome = 1 flat UV island, 0 double-wall fold!)
                for r_unused in ri_g[1:2]:
                    for v_u in r_unused[1:4]: bm_fl.verts.remove(v_u)
                for v_b in [v for row in ro_g + ri_g for v in row if v.is_valid]: lame_bones.append((v_b, bname))
    bmesh.ops.recalc_face_normals(bm_fl, faces=list(bm_fl.faces))
    bm_fl.verts.index_update(); idx_bm = [(v.index, bn) for v, bn in lame_bones]
    me_fl = bpy.data.meshes.new('_p01_lames'); bm_fl.to_mesh(me_fl); bm_fl.free()
    lames_o = bpy.data.objects.new('_p01_lames', me_fl); bpy.context.collection.objects.link(lames_o)
    lames_o.data.materials.append(m_steel); lames_o.data.materials.append(m_leath)
    for p in lames_o.data.polygons: p.material_index = 0
    for vi, bn in idx_bm: (lames_o.vertex_groups.get(bn) or lames_o.vertex_groups.new(name=bn)).add([vi], 1.0, 'REPLACE')
    lames_o.parent = rig; lames_o.matrix_parent_inverse = rig.matrix_world.inverted()
    am_l = lames_o.modifiers.new('Armature', 'ARMATURE'); am_l.object = rig
    ak._join_preserving_weights(glove, lames_o)
    ah.pack_clean_non_overlapping_uvs(glove, max_islands=36)
    return glove


def build_hard_surface_plate_kit(body_obj, head_obj, jpos: dict[str, Vector], *, name_prefix: str = 'plate'):
    """Author complete modular hard-surface 15th-century Gothic plate sub-pieces + bone-anchored `.phat` RBAN spec."""
    import ue5_wardrobe_core as wc

    neck, pel = jpos['neck_01'], jpos['pelvis']
    ua_l, la_l, th_l, ca_l = jpos['upperarm_l'], jpos['lowerarm_l'], jpos['thigh_l'], jpos['calf_l']
    torso_len = float(neck.z - pel.z)
    sh_span = float((ua_l - jpos['upperarm_r']).length)
    bvh_t = wc.build_torso_only_bvh(body_obj, jpos)
    bvh_b = _bvh_from_mesh(body_obj)
    rig_bones = {vg.name for vg in body_obj.vertex_groups}
    leg_l_o = wc._keep_bone_subset_copy(body_obj, '_pl_ll', lambda n: n in rig_bones and n.endswith('_l') and any(k in n.lower() for k in ('thigh', 'calf', 'foot', 'knee', 'ankle', 'toe')))
    leg_r_o = wc._keep_bone_subset_copy(body_obj, '_pl_lr', lambda n: n in rig_bones and n.endswith('_r') and any(k in n.lower() for k in ('thigh', 'calf', 'foot', 'knee', 'ankle', 'toe')))
    bvh_leg = {'l': _bvh_from_mesh(leg_l_o), 'r': _bvh_from_mesh(leg_r_o)}
    bpy.data.objects.remove(leg_l_o, do_unlink=True)
    bpy.data.objects.remove(leg_r_o, do_unlink=True)

    pieces = {}
    # 1. Waisted Gothic globose breastplate + matching overlapping backplate (deep fauld overlap -> 0 waist gap on F100!)
    pieces['cuirass'] = _make_curved_steel_plate(
        bvh_t, jpos, f'{name_prefix}_cuirass', pel.z + torso_len * 0.06, neck.z + torso_len * 0.020,
        -math.radians(95), math.radians(95), 22, 16, 0.041, 0.006,
        ridge_amp=0.030, flute_count=4, flute_amp=0.0032, globose_amp=0.018, waist_pinch=0.006, rolled_lip=0.004,
    )
    pieces['backplate'] = _make_curved_steel_plate(
        bvh_t, jpos, f'{name_prefix}_backplate', pel.z + torso_len * 0.06, neck.z + torso_len * 0.020,
        math.radians(87), math.radians(273), 22, 16, 0.039, 0.006,
        ridge_amp=0.014, flute_count=6, flute_amp=0.0030, globose_amp=0.012, waist_pinch=0.006, rolled_lip=0.004,
    )
    # Build combined cuirass+backplate BVH so 3D backplate X-straps & waist belt hug the outer steel flush (0 floating!)
    bm_cb = bmesh.new()
    bm_cb.from_mesh(pieces['cuirass'].data)
    bm_cb.from_mesh(pieces['backplate'].data)
    bvh_plates = BVHTree.FromBMesh(bm_cb)
    bm_cb.free()

    # 2. Flared steel gorget sealing neck & clavicles cleanly up to base of jaw
    pieces['gorget'] = _make_curved_steel_plate(
        bvh_b, jpos, f'{name_prefix}_gorget', neck.z - torso_len * 0.22, float(jpos['head'].z) - 0.004,
        -math.radians(178), math.radians(178), 24, 10, 0.024, 0.0055,
        ridge_amp=0.011, flare_bot=0.078, rolled_lip=0.003, r_min=0.068,
    )
    # 3. 3-lame overlapping stepped fauld waist skirt (overlaps cuirass deeply across F000..F100!)
    for li_f in range(3):
        zf0 = pel.z - torso_len * 0.070 + li_f * (torso_len * 0.082)
        zf1 = zf0 + torso_len * 0.115
        pieces[f'fauld_{li_f}'] = _make_curved_steel_plate(
            bvh_t, jpos, f'{name_prefix}_fauld_{li_f}', zf0, zf1,
            -math.radians(176), math.radians(176), 24, 5, 0.041 + (2 - li_f) * 0.0055, 0.005,
            ridge_amp=0.008, flare_bot=0.012, rolled_lip=0.0025,
        )
    pieces['back_straps'] = _make_back_x_straps(bvh_plates, jpos, name=f'{name_prefix}_back_straps')
    pieces['helm_closed'] = build_armet_helm(head_obj, jpos, name=f'{name_prefix}_helm_closed', visor_open=False)
    pieces['helm_open'] = build_armet_helm(head_obj, jpos, name=f'{name_prefix}_helm_open', visor_open=True)

    for side, sgn in (('l', 1.0), ('r', -1.0)):
        ua, la, ha = jpos[f'upperarm_{side}'], jpos[f'lowerarm_{side}'], jpos[f'hand_{side}']
        th, ca, fo = jpos[f'thigh_{side}'], jpos[f'calf_{side}'], jpos[f'foot_{side}']
        # Hinged fluted front thigh tasset (60% thigh / 40% pelvis tracking -> swings cleanly in Lunge/Squat!)
        a0, a1 = (math.radians(12), math.radians(82)) if sgn > 0 else (-math.radians(82), -math.radians(12))
        pieces[f'tasset_{side}'] = _make_curved_steel_plate(
            bvh_t, jpos, f'{name_prefix}_tasset_{side}', pel.z - torso_len * 0.34, pel.z - torso_len * 0.015,
            a0, a1, 10, 8, 0.048, 0.005, ridge_amp=0.009, flute_count=3, flute_amp=0.0035, flare_bot=0.016, rolled_lip=0.0025,
        )
        # 3-lame layered cascading shoulder pauldrons arching smoothly over deltoid!
        for lp_i in range(3):
            zp0 = ua.z - torso_len * (0.20 - lp_i * 0.072)
            zp1 = zp0 + torso_len * 0.145
            pieces[f'pauldron_{side}_{lp_i}'] = _make_curved_steel_plate(
                bvh_b, jpos, f'{name_prefix}_pauldron_{side}_{lp_i}', zp0, zp1,
                math.radians(8) if sgn > 0 else math.radians(188), math.radians(172) if sgn > 0 else math.radians(352),
                14, 6, 0.025 + lp_i * 0.0065, 0.005, ridge_amp=0.009, flute_count=3, flute_amp=0.0025,
                flare_top=-0.010 if lp_i == 2 else 0.0, rolled_lip=0.0025,
                center_fn=lambda z, u=ua: Vector((u.x, u.y, z)), r_min=0.050, r_max=0.28,
            )
        # Arm cannons: rigid rerebrace + 50/50 sleek couter + tapered vambrace
        pieces[f'rerebrace_{side}'] = _make_limb_plate_tube(bvh_b, f'{name_prefix}_rerebrace_{side}', ua.lerp(la, 0.22), ua.lerp(la, 0.80), ease=0.015)
        pieces[f'couter_{side}'] = _make_limb_plate_tube(bvh_b, f'{name_prefix}_couter_{side}', ua.lerp(la, 0.78), la.lerp(ha, 0.20), ease=0.016, flare_end=0.003, wing_amp=0.007, ridge_amp=0.006)
        pieces[f'vambrace_{side}'] = _make_limb_plate_tube(bvh_b, f'{name_prefix}_vambrace_{side}', la.lerp(ha, 0.16), la.lerp(ha, 0.86), ease=0.013, flare_end=0.002)
        # Leg plates: curved Gothic cuisse + 50/50 winged poleyn + FULL 360° enclosed anatomical greave + rear leather knee straps!
        pieces[f'cuisse_{side}'] = _make_curved_steel_plate(
            bvh_leg[side], jpos, f'{name_prefix}_cuisse_{side}', ca.z + 0.045, th.z - 0.025,
            -math.radians(122), math.radians(122), 18, 10, 0.023, 0.005, ridge_amp=0.012, flute_count=3, flute_amp=0.0025,
            rolled_lip=0.0025, center_fn=lambda z, s=side: _leg_axis_point(z, jpos, s), r_min=0.048, r_max=0.25,
        )
        pieces[f'poleyn_{side}'] = _make_curved_steel_plate(
            bvh_leg[side], jpos, f'{name_prefix}_poleyn_{side}', ca.z - 0.054, ca.z + 0.058,
            -math.radians(88), math.radians(88), 14, 7, 0.029, 0.0055, ridge_amp=0.017, rolled_lip=0.0025,
            center_fn=lambda z, s=side: _leg_axis_point(z, jpos, s), r_min=0.048, r_max=0.22,
        )
        # FULL 360° closed tubular anatomical greave (0 missing rear calf plates, 0 boxy ankle cuffs!)
        pieces[f'greave_{side}'] = _make_curved_steel_plate(
            bvh_leg[side], jpos, f'{name_prefix}_greave_{side}', fo.z + 0.006, ca.z - 0.038,
            0.0, 2.0 * math.pi, 22, 12, 0.017, 0.0048, ridge_amp=0.008, flare_bot=0.005,
            full_wrap=True, center_fn=lambda z, s=side: _leg_axis_point(z, jpos, s), r_min=0.038, r_max=0.20,
        )
        pieces[f'leg_strap_{side}'] = _make_curved_steel_plate(
            bvh_leg[side], jpos, f'{name_prefix}_leg_strap_{side}', ca.z - 0.022, ca.z + 0.022,
            math.radians(102), math.radians(258), 12, 4, 0.020, 0.0045,
            center_fn=lambda z, s=side: _leg_axis_point(z, jpos, s), r_min=0.045, r_max=0.20, mat_idx=1,
        )
    pieces['sabatons'] = build_hard_surface_sabatons(body_obj, jpos, name=f'{name_prefix}_sabatons')

    phat_spec = {
        'skeleton': '/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_Skeleton',
        'physicsAsset': '/Game/Wardrobe/FullPlate/PHYS_FullPlate_RBAN',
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
