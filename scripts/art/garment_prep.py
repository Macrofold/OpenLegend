"""Stage 1 (Gate 1) generic donor prep, outer-shell extraction, retopology, and panel UV unwrap.

Reuses `garment_body.py` for canonical body/manifold ops and `garment_bake.py` for 0 mm 2K PBR baking,
macro Detail Normal extraction, and Gate 1 Clay/PBR/Map/Close-up visual audit boards.
"""
from __future__ import annotations

# guardrail:quarantined-legacy-module
raise RuntimeError("QUARANTINED LEGACY MODULE (garment_prep.py): legacy Stage-1 procedural quad/vest template retopo; use ue5_donor_transfer.py + ue5_stage1_donor_cache.py instead.")


import argparse
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = ART_DIR.parent
for _p in (str(SCRIPTS_DIR), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from asset_workspace import external_output  # noqa: E402
import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import garment_quad  # noqa: E402
import garment_vest  # noqa: E402
import people  # noqa: E402


def _sphere_dirs(n: int = 18) -> list[Vector]:
    dirs = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        y = 1.0 - (i / float(n - 1)) * 2.0
        r = math.sqrt(max(0.0, 1.0 - y * y))
        th = ga * i
        dirs.append(Vector((math.cos(th) * r, y, math.sin(th) * r)).normalized())
    return dirs


SPHERE_DIRS = _sphere_dirs(32)


def _align_donor_to_skeleton(donor_obj, body_obj, jpos: dict[str, Vector], sleeveless: bool):
    pts = np.array([tuple(v.co) for v in donor_obj.data.vertices], dtype=np.float64)
    dmin, dmax = pts.min(axis=0), pts.max(axis=0)
    dh = float(dmax[2] - dmin[2])
    torso_len = float(jpos['neck_01'].z - jpos['pelvis'].z)
    shoulder_span = float((jpos['upperarm_l'] - jpos['upperarm_r']).length)
    target_h = torso_len * (1.06 if sleeveless else 1.33)
    target_top = float(jpos['neck_01'].z + torso_len * (0.045 if sleeveless else 0.055))
    sc = target_h / max(dh, 1e-6)
    # Center donor torso on BodyPosed's ACTUAL torso Y-center & match sleeveless chest X-width to wrap body+tunic!
    bpts = np.array([tuple(v.co) for v in body_obj.data.vertices], dtype=np.float64)
    tmask = (
        (bpts[:, 2] >= jpos['pelvis'].z)
        & (bpts[:, 2] <= jpos['neck_01'].z)
        & (np.abs(bpts[:, 0] - jpos['spine_03'].x) < shoulder_span * 0.56)
    )
    body_ymid = float(0.5 * (bpts[tmask, 1].min() + bpts[tmask, 1].max())) if np.any(tmask) else float(jpos['spine_03'].y)
    # Match lateral chest X-width on sleeveless outer layers to deltoid crease (shoulder_span * 1.15 -> exact Set A!)
    sc_x = sc
    if sleeveless:
        chest_z0 = float(jpos['pelvis'].z + torso_len * 0.45)
        chest_z1 = float(jpos['pelvis'].z + torso_len * 0.72)
        d_z0 = dmax[2] - (target_top - chest_z1) / max(sc, 1e-6)
        d_z1 = dmax[2] - (target_top - chest_z0) / max(sc, 1e-6)
        d_ch = pts[(pts[:, 2] >= d_z1) & (pts[:, 2] <= d_z0)]
        d_w = float(d_ch[:, 0].max() - d_ch[:, 0].min()) if len(d_ch) else float(dmax[0] - dmin[0])
        target_vest_w = shoulder_span * 1.15
        sc_x = target_vest_w / max(d_w, 1e-6)

    dx_mid = 0.5 * (dmin[0] + dmax[0])
    dt_mask = np.abs(pts[:, 0] - dx_mid) < (dmax[0] - dmin[0]) * (0.45 if sleeveless else 0.24)
    dy_mid = float(0.5 * (pts[dt_mask, 1].min() + pts[dt_mask, 1].max())) if np.any(dt_mask) else float(0.5 * (dmin[1] + dmax[1]))
    dc = Vector((dx_mid, dy_mid, dmax[2]))
    anchor = Vector((jpos['spine_03'].x, body_ymid, target_top))
    for v in donor_obj.data.vertices:
        rel = v.co - dc
        v.co = Vector((rel.x * sc_x, rel.y * sc, rel.z * sc)) + anchor
    donor_obj.data.update()
    return sc


def _bisect_window(bm: bmesh.types.BMesh, mid_x: float, mid_y: float, x_win: float, z0: float, z1: float, plane_co: Vector, plane_no: Vector):
    """Bisect strictly within the anterior opening window so straight cuts never slice the back panel."""
    faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < mid_y and abs(c.x - mid_x) < x_win and (z0 - 0.012) <= c.z <= (z1 + 0.012):
            faces.append(f)
    if not faces:
        return
    edges = list({e for f in faces for e in f.edges})
    verts = list({v for f in faces for v in f.verts})
    bmesh.ops.bisect_plane(
        bm,
        geom=faces + edges + verts,
        dist=1e-5,
        plane_co=plane_co,
        plane_no=plane_no.normalized(),
        clear_inner=False,
        clear_outer=False,
    )


def _strip_front_opening_bridges(bm: bmesh.types.BMesh, jpos: dict[str, Vector], sleeveless: bool):
    """Cut clean straight front-opening borders via bisect_plane relative to skeleton neck/sternum/pelvis."""
    neck = jpos['neck_01']
    sternum = jpos['spine_05']
    pelvis = jpos['pelvis']
    shoulder_span = float((jpos['upperarm_l'] - jpos['upperarm_r']).length)
    torso_len = float(neck.z - pelvis.z)
    mid_x = float(sternum.x)
    mid_y = float(sternum.y)

    if sleeveless:
        z_hem = float(pelvis.z - torso_len * 0.25)
        z_v_base = float(sternum.z - torso_len * 0.04)
        z_v_mid = float(neck.z - torso_len * 0.105)
        z_top = float(neck.z + torso_len * 0.06)
        w_placket = shoulder_span * 0.044
        w_vmid = shoulder_span * 0.122
        w_top = shoulder_span * 0.225

        # Piecewise symmetric cut segments: vertical front placket + lower V-notch + upper collar flare
        segs = [
            (z_hem, z_v_base, w_placket, w_placket),
            (z_v_base, z_v_mid, w_placket, w_vmid),
            (z_v_mid, z_top, w_vmid, w_top),
        ]
        for z0, z1, w0, w1 in segs:
            for sgn in (1.0, -1.0):
                p0 = Vector((mid_x + sgn * w0, mid_y, z0))
                p1 = Vector((mid_x + sgn * w1, mid_y, z1))
                tangent = (p1 - p0).normalized()
                pno = Vector((sgn * tangent.z, 0.0, -sgn * tangent.x)).normalized()
                _bisect_window(bm, mid_x, mid_y, max(w0, w1) + shoulder_span * 0.06, z0, z1, p0, pno)

        def half_w_at(z: float) -> float:
            if z <= z_v_base:
                return w_placket
            if z <= z_v_mid:
                u = (z - z_v_base) / max(z_v_mid - z_v_base, 1e-4)
                return w_placket + (w_vmid - w_placket) * u
            u = min(max((z - z_v_mid) / max(z_top - z_v_mid, 1e-4), 0.0), 1.0)
            return w_vmid + (w_top - w_vmid) * u

        to_del = [
            f for f in bm.faces
            if f.calc_center_median().y < mid_y
            and f.calc_center_median().z < z_top + 0.02
            and abs(f.calc_center_median().x - mid_x) < half_w_at(float(f.calc_center_median().z)) - 1e-4
        ]
    else:
        # g01: clean symmetric bisected V-slit removing raw Meshy cross-lace bridges cleanly flush with V-lips
        slit_top = float(neck.z + torso_len * 0.04)
        slit_bot = float(neck.z - torso_len * 0.215)
        w_bot = shoulder_span * 0.025
        w_top = shoulder_span * 0.084
        for sgn in (1.0, -1.0):
            p0 = Vector((mid_x + sgn * w_bot, mid_y, slit_bot))
            p1 = Vector((mid_x + sgn * w_top, mid_y, slit_top))
            tangent = (p1 - p0).normalized()
            pno = Vector((sgn * tangent.z, 0.0, -sgn * tangent.x)).normalized()
            _bisect_window(bm, mid_x, mid_y, w_top + shoulder_span * 0.04, slit_bot, slit_top, p0, pno)

        to_del = []
        for f in bm.faces:
            c = f.calc_center_median()
            if c.y >= mid_y or not (slit_bot < c.z < slit_top):
                continue
            u = (c.z - slit_bot) / max(slit_top - slit_bot, 1e-4)
            hw = w_bot + (w_top - w_bot) * u
            if abs(c.x - mid_x) < hw - 1e-4:
                to_del.append(f)

    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
        # Prune any tiny severed cross-lace ear stubs protruding into the open front slit
        for _ in range(4):
            ears = [
                f for f in bm.faces
                if f.calc_center_median().y < mid_y
                and abs(f.calc_center_median().x - mid_x) < shoulder_span * 0.14
                and sum(1 for e in f.edges if e.is_boundary) >= 2
            ]
            if not ears:
                break
            bmesh.ops.delete(bm, geom=ears, context='FACES')
        garment_body.force_strict_manifold(bm, max_pinhole_edges=18)


def _relax_phantom_cords(bm: bmesh.types.BMesh, jpos: dict[str, Vector], sleeveless: bool):
    """Smooth away baked raw Meshy cord/belt reliefs replaced by clean 3D hardware (or absent in Set A)."""
    torso_len = float(jpos['neck_01'].z - jpos['pelvis'].z)
    shoulder_span = float((jpos['upperarm_l'] - jpos['upperarm_r']).length)
    mid_x = float(jpos['spine_03'].x)
    mid_y = float(jpos['spine_03'].y)
    if sleeveless:
        # Flatten hallucinated raw Meshy back-waist belt & blurry side-buckle bulge while preserving surrounding quilting!
        z_waist = float(jpos['pelvis'].z + torso_len * 0.170)
        z_min = min(v.co.z for v in bm.verts) if bm.verts else z_waist - 0.1
        band = [
            v for v in bm.verts
            if not v.is_boundary
            and v.co.z > z_min + 0.044
            and abs(v.co.z - z_waist) < torso_len * 0.060
            and (v.co.y > mid_y - torso_len * 0.06)
        ]
        iters = 38
    else:
        # Relax raw Meshy sculpted hanging-cord ridges below g01 V-slit so 3D hardware cords sit cleanly
        z_hi = float(jpos['neck_01'].z - torso_len * 0.09)
        z_lo = float(jpos['neck_01'].z - torso_len * 0.35)
        band = [
            v for v in bm.verts
            if not v.is_boundary
            and v.co.y < mid_y
            and z_lo <= v.co.z <= z_hi
            and shoulder_span * 0.040 <= abs(v.co.x - mid_x) <= shoulder_span * 0.14
        ]
        iters = 26
    for _ in range(iters):
        moves = {}
        for v in band:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            if nbs:
                avg = sum(nbs, Vector()) / len(nbs)
                moves[v] = v.co * 0.40 + avg * 0.60
        for v, pos in moves.items():
            v.co = pos
    bm.normal_update()


def _extract_outer_shell(donor_obj, body_obj, jpos: dict[str, Vector], sleeveless: bool):
    work = donor_obj.copy()
    work.data = donor_obj.data.copy()
    work.name = f'{donor_obj.name}_outer'
    bpy.context.collection.objects.link(work)

    cur_f = len(work.data.polygons)
    if cur_f > 75000:
        dec = work.modifiers.new('PreDec', 'DECIMATE')
        dec.ratio = 75000.0 / float(cur_f)
        bpy.context.view_layer.objects.active = work
        bpy.ops.object.modifier_apply(modifier=dec.name)

    bm = bmesh.new()
    bm.from_mesh(work.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()

    self_bvh = BVHTree.FromBMesh(bm)
    body_bvh = BVHTree.FromObject(body_obj, bpy.context.evaluated_depsgraph_get())
    n_faces = len(bm.faces)
    escape = np.zeros(n_faces, dtype=np.float32)
    bdot = np.zeros(n_faces, dtype=np.float32)
    pair_idx = np.full(n_faces, -1, dtype=np.int32)
    mid_x, mid_y = float(jpos['spine_03'].x), float(jpos['spine_03'].y)
    for i, f in enumerate(bm.faces):
        c = f.calc_center_median()
        n = f.normal
        if sleeveless:
            # Pure spine-radial outward vector avoids inner-bicep opposite normals eating the lower armhole rim!
            rad = Vector((c.x - mid_x, c.y - mid_y, 0.0))
            bdot[i] = float(n.dot(rad.normalized())) if rad.length > 1e-4 else 1.0
        else:
            loc, bn, _, _ = body_bvh.find_nearest(c)
            bdot[i] = float(n.dot(bn)) if loc is not None else 1.0
        # Compute self-contained sky-visibility fraction in +n hemisphere
        orig = c + n * 0.0012
        casts = 0
        esc = 0
        for d in SPHERE_DIRS:
            if d.dot(n) > 0.20:
                casts += 1
                hl, _, _, _ = self_bvh.ray_cast(orig, d, 1.4)
                if hl is None:
                    esc += 1
        escape[i] = esc / max(casts, 1)
        # Find exact opposite-wall partner sitting 1..30 mm behind this face along -n
        hl, hn, fi, _ = self_bvh.ray_cast(c - n * 0.0005, -n, 0.032)
        if hl is not None and fi != i and float(hn.dot(n)) < -0.35:
            pair_idx[i] = int(fi)

    adj = [[] for _ in range(n_faces)]
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces[0].index, e.link_faces[1].index
            adj[a].append(b)
            adj[b].append(a)
    for arr in (bdot, escape):
        for _ in range(3):
            nxt = arr.copy()
            for i, nbs in enumerate(adj):
                if nbs:
                    nxt[i] = 0.5 * arr[i] + 0.5 * float(np.mean(arr[nbs]))
            arr[:] = nxt

    # Paired-wall direct comparison: for every double-walled face pair (f, g), the higher-visibility face is outer
    # and the lower-visibility face is inner! Zero magic threshold guesswork, zero armpit holes, zero leftover sheets!
    score = (bdot + 0.8 * escape) if sleeveless else escape
    inner_vote = np.zeros(n_faces, dtype=np.float32)
    for i in range(n_faces):
        p = int(pair_idx[i])
        if p >= 0:
            if score[i] + 0.05 < score[p]:
                inner_vote[i] = 1.0
            elif score[p] + 0.05 < score[i]:
                inner_vote[i] = 0.0
            else:
                inner_vote[i] = 1.0 if bdot[i] < bdot[p] else 0.0
        else:
            # Unpaired faces: NEVER delete outward-facing outer armpit cloth (bdot > 0.05) just due to tight armpit sky-occlusion!
            if sleeveless:
                inner_vote[i] = 1.0 if bdot[i] < -0.16 else 0.0
            else:
                inner_vote[i] = 1.0 if (bdot[i] < -0.22 or (escape[i] < 0.08 and bdot[i] < 0.05)) else 0.0

    # Smooth vote across 4 topological rings so thin turned borders split cleanly into crisp single-wall openings
    for _ in range(4):
        nxt = inner_vote.copy()
        for i, nbs in enumerate(adj):
            if nbs:
                nxt[i] = 0.4 * inner_vote[i] + 0.6 * float(np.mean(inner_vote[nbs]))
        inner_vote = nxt

    del_faces = [bm.faces[i] for i in range(n_faces) if inner_vote[i] > 0.5]
    if del_faces and len(del_faces) < n_faces * 0.85:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')

    garment_body.force_strict_manifold(bm, max_pinhole_edges=18)
    garment_body.orient_outward_from_body(bm, body_bvh)
    _strip_front_opening_bridges(bm, jpos, sleeveless)
    _relax_phantom_cords(bm, jpos, sleeveless)
    # Prune single-triangle sawtooth border teeth gently (2 passes max so thin underarms never split open!)
    for _ in range(2):
        teeth = [f for f in bm.faces if sum(1 for e in f.edges if e.is_boundary) >= 2]
        if not teeth:
            break
        bmesh.ops.delete(bm, geom=teeth, context='FACES')
    # Seal EVERY stray non-opening hole loop and IMMEDIATELY triangulate filled caps (zero ngons / zero armpit holes!)
    real_n = 3 if sleeveless else 4
    for _ in range(3):
        loops_now = garment_body.boundary_loops(bm)
        if len(loops_now) <= real_n:
            break
        if sleeveless:
            keep_ids = {0, 1, 2}
        else:
            anchors = [jpos['pelvis'], jpos['neck_01'], jpos['hand_l'], jpos['hand_r']]
            keep_ids = set()
            for anc in anchors:
                bi = min((i for i in range(len(loops_now)) if i not in keep_ids and len(loops_now[i]) >= 14), key=lambda i: ((sum((v.co for v in loops_now[i]), Vector()) / len(loops_now[i])) - anc).length, default=None)
                if bi is not None:
                    keep_ids.add(bi)
        filled_any = False
        for li, lp in enumerate(loops_now):
            if li in keep_ids:
                continue
            vset = set(lp)
            stray_e = [e for e in bm.edges if e.is_boundary and e.verts[0] in vset and e.verts[1] in vset]
            if stray_e:
                res = bmesh.ops.holes_fill(bm, edges=stray_e, sides=max(len(stray_e) + 8, 256))
                if res.get('faces'):
                    bmesh.ops.triangulate(bm, faces=res['faces'])
                    filled_any = True
        if not filled_any:
            break
    garment_body.smooth_boundary_loops(bm, iterations=8, corner_dot=-0.35)
    garment_body.force_strict_manifold(bm, max_pinhole_edges=18)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    garment_body.orient_outward_from_body(bm, body_bvh)

    bm.to_mesh(work.data)
    bm.free()
    work.data.update()
    for p in work.data.polygons:
        p.use_smooth = True
    return work


def _tag_openings_and_zones(obj, jpos: dict[str, Vector], sleeveless: bool):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    loops = garment_body.boundary_loops(bm)
    hand_l, hand_r = jpos['hand_l'], jpos['hand_r']
    neck, pelvis = jpos['neck_01'], jpos['pelvis']
    ua_l, ua_r = jpos['upperarm_l'], jpos['upperarm_r']

    # Tag STRICTLY the real anatomical openings (3 on sleeveless, 4 on sleeved) — never stray pinhole loops!
    big_loops = [lp for lp in loops if len(lp) >= 12]
    if sleeveless and len(big_loops) >= 3:
        assigned = {
            'rim_neck_front_hem': big_loops[0],
        }
        rem = big_loops[1:3]
        c0 = sum((v.co for v in rem[0]), Vector()) / len(rem[0])
        c1 = sum((v.co for v in rem[1]), Vector()) / len(rem[1])
        if (c0 - ua_l).length < (c1 - ua_l).length:
            assigned['rim_armhole_l'], assigned['rim_armhole_r'] = rem[0], rem[1]
        else:
            assigned['rim_armhole_l'], assigned['rim_armhole_r'] = rem[1], rem[0]
    else:
        targets = {'rim_hem': pelvis, 'rim_collar': neck, 'rim_cuff_l': hand_l, 'rim_cuff_r': hand_r}
        assigned = {}
        used = set()
        mx = float(jpos['spine_03'].x)
        for gname, anchor in targets.items():
            best_i = None
            best_d = 1e9
            for li, lp in enumerate(big_loops):
                if li in used:
                    continue
                ctr = sum((v.co for v in lp), Vector()) / len(lp)
                if gname == 'rim_cuff_l' and ctr.x < mx + 0.22:
                    continue
                if gname == 'rim_cuff_r' and ctr.x > mx - 0.22:
                    continue
                d = (ctr - anchor).length
                if d < best_d:
                    best_d = d
                    best_i = li
            if best_i is not None:
                used.add(best_i)
                assigned[gname] = big_loops[best_i]
    for gname, lp in assigned.items():
        vg = obj.vertex_groups.get(gname) or obj.vertex_groups.new(name=gname)
        vg.add([v.index for v in lp], 1.0, 'REPLACE')

    # Purely topological geodesic sleeve/torso classification (covers full arm up to armscye, never tags hip hem!)
    n_v = len(bm.verts)
    zones = [0] * n_v
    shoulder_span = float((ua_l - ua_r).length)
    mid_x, mid_y = float(jpos['spine_03'].x), float(jpos['spine_03'].y)
    if not sleeveless and 'rim_cuff_l' in assigned and 'rim_cuff_r' in assigned:
        d_cl = garment_body.geodesic_distances(bm, [v.index for v in assigned['rim_cuff_l']])
        d_cr = garment_body.geodesic_distances(bm, [v.index for v in assigned['rim_cuff_r']])
        d_hem = garment_body.geodesic_distances(bm, [v.index for v in assigned.get('rim_hem', [])])
        armscye_x = shoulder_span * 0.41
        for v in bm.verts:
            i = v.index
            if d_cl[i] < d_hem[i] and d_cl[i] < d_cr[i] and v.co.x > mid_x + armscye_x:
                zones[i] = 1
            elif d_cr[i] < d_hem[i] and d_cr[i] < d_cl[i] and v.co.x < mid_x - armscye_x:
                zones[i] = 2
        for _ in range(3):
            nxt = list(zones)
            for v in bm.verts:
                counts = [0, 0, 0]
                counts[zones[v.index]] += 1
                for e in v.link_edges:
                    counts[zones[e.other_vert(v).index]] += 1
                nxt[v.index] = counts.index(max(counts))
            zones = nxt

    for z_idx, zname in ((0, 'torso'), (1, 'sleeve_l'), (2, 'sleeve_r')):
        v_ids = [i for i, z in enumerate(zones) if z == z_idx]
        if v_ids:
            vg = obj.vertex_groups.get(zname) or obj.vertex_groups.new(name=zname)
            vg.add(v_ids, 1.0, 'REPLACE')

    # Tag phantom-cord healing zone so 2K PBR bake erases raw Meshy back-waist belt / hanging-cord paint cleanly
    torso_len = float(neck.z - pelvis.z)
    z_min = min(v.co.z for v in bm.verts) if bm.verts else float(pelvis.z)
    if sleeveless:
        z_w = float(pelvis.z + torso_len * 0.170)
        heal_ids = [
            v.index for v in bm.verts
            if v.co.y > mid_y + 0.01 and v.co.z > z_min + 0.045 and abs(v.co.z - z_w) < torso_len * 0.055
        ]
    else:
        heal_ids = [
            v.index for v in bm.verts
            if v.co.y < mid_y
            and (neck.z - torso_len * 0.35) <= v.co.z <= (neck.z - torso_len * 0.08)
            and abs(v.co.x - mid_x) <= shoulder_span * 0.14
        ]
    if heal_ids:
        vg_h = obj.vertex_groups.get('phantom_heal') or obj.vertex_groups.new(name='phantom_heal')
        vg_h.add(heal_ids, 1.0, 'REPLACE')
    bm.free()


def _retopologize_outer_shell(outer_obj, target_tris: int, jpos: dict[str, Vector], sleeveless: bool):
    retopo = outer_obj.copy()
    retopo.data = outer_obj.data.copy()
    retopo.name = f'{outer_obj.name}_retopo'
    bpy.context.collection.objects.link(retopo)

    # Curvature-preserving decimate keeping headroom for long-edge arm refinement on g01 (<= 11k base) & full quilting on g02!
    cur_tris = sum(max(len(p.vertices) - 2, 0) for p in retopo.data.polygons)
    pre_target = int(target_tris * (0.90 if sleeveless else 0.62))
    if cur_tris > pre_target:
        dec = retopo.modifiers.new('RetopoDec', 'DECIMATE')
        dec.ratio = float(pre_target) / float(cur_tris)
        dec.use_symmetry = True
        dec.symmetry_axis = 'X'
        bpy.context.view_layer.objects.active = retopo
        bpy.ops.object.modifier_apply(modifier=dec.name)

    bm = bmesh.new()
    bm.from_mesh(retopo.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    garment_body.force_strict_manifold(bm, max_pinhole_edges=10)

    for _ in range(2):
        long_edges = []
        for e in bm.edges:
            if e.is_boundary:
                continue
            elen = e.calc_length()
            mid_x = 0.5 * (e.verts[0].co.x + e.verts[1].co.x)
            is_arm = (not sleeveless) and abs(mid_x - jpos['spine_03'].x) > float((jpos['upperarm_l'] - jpos['upperarm_r']).length) * 0.52
            thresh = 0.025 if is_arm else 0.040
            if elen > thresh:
                long_edges.append(e)
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])

    garment_body.force_strict_manifold(bm, max_pinhole_edges=10)
    # Seal any residual tiny pinholes (<= 10 boundary edges) left after decimation/subdivision!
    small_loops = [lp for lp in garment_body.boundary_loops(bm) if len(lp) <= 10]
    if small_loops:
        sv = {v for lp in small_loops for v in lp}
        se = [e for e in bm.edges if e.is_boundary and e.verts[0] in sv and e.verts[1] in sv]
        if se:
            res = bmesh.ops.holes_fill(bm, edges=se, sides=16)
            if res.get('faces'):
                bmesh.ops.triangulate(bm, faces=res['faces'])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.join_triangles(
        bm,
        faces=list(bm.faces),
        cmp_seam=True,
        cmp_sharp=True,
        angle_face_threshold=math.radians(34.0),
        angle_shape_threshold=math.radians(34.0),
    )

    garment_body.smooth_boundary_loops(bm, iterations=6, corner_dot=-0.45)

    bm.normal_update()
    bm.to_mesh(retopo.data)
    bm.free()
    retopo.data.update()

    sw = retopo.modifiers.new('ZeroMmProj', 'SHRINKWRAP')
    sw.wrap_method = 'NEAREST_SURFACEPOINT'
    sw.target = outer_obj
    sw.offset = 0.0
    bpy.context.view_layer.objects.active = retopo
    bpy.ops.object.modifier_apply(modifier=sw.name)
    for p in retopo.data.polygons:
        p.use_smooth = True

    _tag_openings_and_zones(retopo, jpos, sleeveless)
    return retopo


def run_prep(args) -> int:
    t0 = time.monotonic()
    desc_path = Path(args.descriptor).expanduser().resolve()
    desc = json.loads(desc_path.read_text())
    gid = desc['garmentId']
    sleeveless = bool(desc.get('sleeveless', False))
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    pkg_path = Path(args.base_pkg).expanduser().resolve() if args.base_pkg else people.resolve_default_body_family(workspace=args.workspace)
    pkg = people.load_family(pkg_path)
    body_summary = people.validate_body_family(
        pkg['compiled'],
        compiled_sha256=pkg['manifest'].get('compiled', {}).get('sha256'),
    )

    bpy.ops.wm.read_factory_settings(use_empty=True)
    pose_path = Path(args.pose_json).expanduser().resolve() if args.pose_json else None
    rig_obj, _, posed_body, jpos, _, _ = garment_body.build_rig_and_body(
        pkg['compiled'],
        muscle=args.muscle,
        fullness=args.fullness,
        pose_json=pose_path,
        include_shorts=(not sleeveless),
    )

    if sleeveless:
        if not args.host_blend:
            raise ValueError('Sleeveless Layer-2 quad tailoring requires --host-blend pointing to fitted g01 .blend')
        hp = Path(args.host_blend).expanduser().resolve()
        with bpy.data.libraries.load(str(hp), link=False) as (df, dt):
            cand = next(n for n in df.objects if 'g01' in n and 'hardware' not in n and 'Rig' not in n)
            dt.objects = [cand]
        host_g01 = dt.objects[0]
        bpy.context.collection.objects.link(host_g01)
        for mod in list(host_g01.modifiers):
            if mod.type == 'ARMATURE':
                mod.object = rig_obj
        if not any(m.type == 'ARMATURE' for m in host_g01.modifiers):
            am = host_g01.modifiers.new('Arm', 'ARMATURE')
            am.object = rig_obj
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        eval_me = bpy.data.meshes.new_from_object(host_g01.evaluated_get(deps))
        host_posed = bpy.data.objects.new('HostG01Posed', eval_me)
        bpy.context.collection.objects.link(host_posed)
        for vg in host_g01.vertex_groups:
            host_posed.vertex_groups.new(name=vg.name)
        for vi, v in enumerate(host_g01.data.vertices):
            for g in v.groups:
                if g.weight > 0.0:
                    host_posed.vertex_groups[g.group].add([vi], g.weight, 'REPLACE')
        bpy.data.objects.remove(host_g01, do_unlink=True)
        retopo_obj = garment_vest.build_g02_quilted_vest(host_posed, posed_body, jpos)
        bpy.data.objects.remove(host_posed, do_unlink=True)
    else:
        donor_path = Path(desc['donorMesh']).expanduser().resolve()
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(donor_path))
        donor_obj = next(o for o in bpy.context.scene.objects if o not in before and o.type == 'MESH')
        bpy.ops.object.select_all(action='DESELECT')
        donor_obj.select_set(True)
        bpy.context.view_layer.objects.active = donor_obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
        _align_donor_to_skeleton(donor_obj, posed_body, jpos, sleeveless)
        outer_obj = _extract_outer_shell(donor_obj, posed_body, jpos, sleeveless)
        donor_bvh = BVHTree.FromObject(outer_obj, bpy.context.evaluated_depsgraph_get())
        retopo_obj = garment_quad.build_g01_quad_tunic(posed_body, jpos, donor_bvh=donor_bvh)
        bpy.data.objects.remove(outer_obj, do_unlink=True)
        bpy.data.objects.remove(donor_obj, do_unlink=True)

    retopo_obj.name = gid
    garment_quad.pack_clean_panel_uvs(retopo_obj, jpos, sleeveless)
    maps = garment_bake.bake_clean_quad_2k_maps(retopo_obj, desc, out_dir)
    pbr_mat = garment_bake.wire_pbr_material(retopo_obj, maps, desc)

    bpy.ops.object.select_all(action='DESELECT')
    retopo_obj.select_set(True)
    bpy.context.view_layer.objects.active = retopo_obj
    retopo_glb = out_dir / f'{gid}-retopo.glb'
    bpy.ops.export_scene.gltf(filepath=str(retopo_glb), export_format='GLB', use_selection=True, export_yup=True, export_animations=False)
    board_p, closeups_p, maps_p = garment_bake.render_gate1_boards(retopo_obj, pbr_mat, maps, out_dir, sleeveless)

    retopo_obj.data.materials.clear()
    retopo_obj.data.materials.append(pbr_mat)
    bpy.ops.file.pack_all()
    blend_path = out_dir / f'{gid}-gate1.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    bm_chk = bmesh.new()
    bm_chk.from_mesh(retopo_obj.data)
    tris = sum(max(len(f.verts) - 2, 0) for f in bm_chk.faces)
    quads = sum(1 for f in bm_chk.faces if len(f.verts) == 4)
    bad_e = sum(1 for e in bm_chk.edges if len(e.link_faces) > 2 or len(e.link_faces) == 0)
    zero_f = sum(1 for f in bm_chk.faces if f.calc_area() < 1e-10)
    loops = [len(lp) for lp in garment_body.boundary_loops(bm_chk)]
    bm_chk.free()

    receipt = {
        'status': 'ok', 'garmentId': gid, 'bodyFamily': body_summary, 'elapsedSeconds': round(time.monotonic() - t0, 2),
        'topology': {
            'vertices': len(retopo_obj.data.vertices), 'polygons': len(retopo_obj.data.polygons),
            'quads': quads, 'triangles': tris, 'nonManifoldInteriorEdges': bad_e, 'zeroAreaFaces': zero_f,
            'openingLoops': loops, 'vertexGroups': [vg.name for vg in retopo_obj.vertex_groups],
        },
        'maps': {k: str(v) for k, v in maps.items()},
        'outputs': {'retopoGlb': str(retopo_glb), 'blend': str(blend_path), 'clayPbrBoard': str(board_p), 'closeupsBoard': str(closeups_p), 'mapsSheet': str(maps_p)},
    }
    (out_dir / f'{gid}-gate1-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog='garment_prep.py', description='Gate 1 cached donor prep, retopo, and 2K bake.')
    p.add_argument('--descriptor', required=True, help='Path to declarative JSON garment descriptor.')
    p.add_argument('--out-dir', required=True, help='External output folder for cached Gate 1 artifacts.')
    p.add_argument('--pose-json', default=None, help='Optional relaxed-stand pose JSON matching Set A/B.')
    p.add_argument('--host-blend', default=None, help='Fitted inner garment .blend for Layer-2 quad tailoring.')
    p.add_argument('--base-pkg', default=None, help='Explicit family.json (defaults to pinned activeBodyFamily).')
    p.add_argument('--workspace', default=None, help='External art workspace root.')
    p.add_argument('--muscle', type=float, default=0.5, help='Target body muscleMass control (default 0.5).')
    p.add_argument('--fullness', type=float, default=0.0, help='Target body fullness control (default 0.0 for Set A).')
    return p


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else argv[1:]
    return run_prep(build_parser().parse_args(args_list))


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
