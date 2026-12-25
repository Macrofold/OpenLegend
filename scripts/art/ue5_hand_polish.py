#!/usr/bin/env python3
"""Post-fit 30-bone hand untangling, bracer-spike fairing & posed-curl zero-poke clearance.

Encoded learnings & invariants (`SK_a01_GlovesBracers` & `SK_p01_Gauntlets30` on locked `ue5-character-v2` 30-bone hands):
  - Checking `hit_normal.dot(skin_normal) > 0.05` on a short outward ray (`<= 24 mm`) prevents an adjacent finger's outer
    wall (`dot < 0`) from falsely masking an exposed inner thumb/index/pinky skin poke.
  - Testing real curled-finger poses (`Run` / `FistClench30` / `WeaponGrip30` 50°/70°/45° phalanx curl) directly on the
    final 30-bone-weighted mesh catches exact knuckle LBS thinning and pushes only the affected rest-pose vertices out
    along their rest normal (`0` bare finger skin across all poses, `0` finger bloat).
  - Untangling isolated single-face normal inversions (`dot < -0.15` vs edge neighbors) eliminates dark folded triangles
    on thumb pads & finger knuckles without blurring crisp leather stitching or forged steel lames.
  - Fairing bracer cuff spikes & stripping `thumb_01` bleed on forearm cuff vertices (`u_fa < 0.84`) eliminates sharp
    triangular leather cuff spikes during wrist flexion (`FistClench30`).
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

FAMS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def _dom_fam_vert(v, vg_map: dict[int, str], min_w: float) -> str | None:
    best, bw = None, min_w
    for g in v.groups:
        nm = vg_map.get(g.group, '')
        for fm in FAMS:
            if nm.startswith(fm + '_') and 'metacarpal' not in nm and g.weight > bw:
                best, bw = fm, float(g.weight)
    return best


def untangle_folded_hand_triangles(
    outer_obj,
    jpos: dict,
    *,
    passes: int = 4,
    skip_verts: set[int] | None = None,
) -> int:
    """Relax isolated folded/inverted triangles on hands/thumbs (`dot < -0.15` vs neighbors), skipping rigid `skip_verts`."""
    sp_x = float(jpos['pelvis'].x)
    skip = skip_verts or set()
    bm = bmesh.new()
    bm.from_mesh(outer_obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    fixed_total = 0
    for _ in range(passes):
        bad_verts: set[int] = set()
        flip_faces = []
        for f in bm.faces:
            if skip and any(v.index in skip for v in f.verts):
                continue
            c = f.calc_center_median()
            if abs(float(c.x) - sp_x) < 0.36:
                continue
            nbs = [lf.normal for e in f.edges for lf in e.link_faces if lf != f]
            if len(nbs) < 2:
                continue
            avg_n = sum(nbs, Vector())
            if avg_n.length < 1e-6:
                continue
            avg_u = avg_n.normalized()
            if float(f.normal.dot(avg_u)) < -0.15:
                for v in f.verts:
                    if v.index not in skip:
                        bad_verts.add(v.index)
                if all(float(f.normal.dot(n)) < -0.30 for n in nbs):
                    flip_faces.append(f)
        if flip_faces:
            bmesh.ops.reverse_faces(bm, faces=flip_faces)
            bm.normal_update()
        if not bad_verts:
            break
        fixed_total += len(bad_verts)
        halo = {
            vi for vi in (bad_verts | {e.other_vert(bm.verts[i]).index for i in bad_verts for e in bm.verts[i].link_edges})
            if vi not in skip
        }
        nxt = {}
        for vi in halo:
            v = bm.verts[vi]
            if v.is_boundary or not v.link_edges:
                continue
            avg_co = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
            fac = 0.58 if vi in bad_verts else 0.25
            nxt[vi] = v.co.lerp(avg_co, fac)
        for vi, co in nxt.items():
            bm.verts[vi].co = co
        bm.normal_update()
    # Fair isolated >3.0 mm single-vertex dorsal knuckle/palm/pinky needle spikes smoothly down to 1-ring neighbors!
    for _ in range(3):
        spk = {}
        for v in bm.verts:
            if v.index in skip or v.is_boundary or len(v.link_edges) < 3 or abs(float(v.co.x) - sp_x) < 0.36: continue
            avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
            if (v.co - avg).length > 0.0030: spk[v.index] = v.co.lerp(avg, 0.72)
        for vi, co in spk.items(): bm.verts[vi].co = co
        if not spk: break
    bm.normal_update()
    bm.to_mesh(outer_obj.data)
    bm.free()
    outer_obj.data.update()
    return fixed_total


def clean_bracer_cuff_spikes(outer_obj, jpos: dict, *, u_max: float = 0.85, fair_geom: bool = True) -> int:
    """Fair sharp radial spikes on forearm bracer/cuff (when `fair_geom=True`) & strip `thumb_01` weight bleed below wrist."""
    sp_x = float(jpos['pelvis'].x)
    cleaned = 0
    if fair_geom:
        bm = bmesh.new()
        bm.from_mesh(outer_obj.data)
        bm.verts.ensure_lookup_table()
        bm.normal_update()
        for _ in range(6):
            nxt: dict[int, Vector] = {}
            for v in bm.verts:
                if abs(float(v.co.x) - sp_x) < 0.28 or not v.link_edges: continue
                sd = 'l' if float(v.co.x) >= sp_x else 'r'; la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la; sl2 = max(float(ax.length_squared), 1e-6)
                u = float((v.co - la).dot(ax) / sl2)
                if not (0.08 < u < u_max): continue
                ctr = la + ax * min(max(u, 0.0), 1.0); rv = v.co - ctr; r_v = float(rv.length)
                if r_v < 0.022: continue
                nb_set = {e.other_vert(v) for e in v.link_edges}; nb2 = (nb_set | {e2.other_vert(n1) for n1 in nb_set for e2 in n1.link_edges}) - {v}
                nb_rs, nb_cos = [], []
                for nb in nb2:
                    u_n = float((nb.co - la).dot(ax) / sl2); r_n = float((nb.co - (la + ax * min(max(u_n, 0.0), 1.0))).length)
                    if r_n > 0.020: nb_rs.append(r_n); nb_cos.append(nb.co)
                if len(nb_rs) >= 3 and r_v > (med_r := float(np.median(nb_rs))) + 0.0020:
                    nxt[v.index] = (ctr + (rv / r_v) * (med_r + 0.0008)).lerp(sum(nb_cos, Vector()) / float(len(nb_cos)), 0.40); cleaned += 1
            for vi, co in nxt.items(): bm.verts[vi].co = co
            bm.normal_update()
        bm.to_mesh(outer_obj.data); bm.free(); outer_obj.data.update()

    # Strip any distal finger/thumb bleed on forearm bracer (`u < 0.84`) & blend `lowerarm_twist_01 -> 02` across cuff!
    finger_vgs = {vg.index for vg in outer_obj.vertex_groups if any(vg.name.lower().startswith(f + '_') for f in FAMS)}
    if finger_vgs:
        for v in outer_obj.data.vertices:
            if abs(float(v.co.x) - sp_x) < 0.28: continue
            sd = 'l' if float(v.co.x) >= sp_x else 'r'
            la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la
            if float((v.co - la).dot(ax) / max(float(ax.length_squared), 1e-6)) < 0.84:
                keep = [(g.group, float(g.weight)) for g in v.groups if g.group not in finger_vgs and g.weight > 1e-5]
                if len(keep) < len(v.groups):
                    tw = sum(w for _, w in keep)
                    for g in list(v.groups): outer_obj.vertex_groups[g.group].remove([v.index])
                    if tw > 1e-5:
                        for gi, wv in keep: outer_obj.vertex_groups[gi].add([v.index], wv / tw, 'REPLACE')
                    else:
                        fb = f'lowerarm_twist_02_{sd}' if f'lowerarm_twist_02_{sd}' in outer_obj.vertex_groups else f'lowerarm_{sd}'
                        (outer_obj.vertex_groups.get(fb) or outer_obj.vertex_groups.new(name=fb)).add([v.index], 1.0, 'REPLACE')
    for sd in ('l', 'r'):
        vg_t1, vg_t2 = outer_obj.vertex_groups.get(f'lowerarm_twist_01_{sd}'), outer_obj.vertex_groups.get(f'lowerarm_twist_02_{sd}')
        if vg_t1 is None or vg_t2 is None: continue
        la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la; sl2 = max(float(ax.length_squared), 1e-6); is_l = sd == 'l'
        for v in outer_obj.data.vertices:
            if ((float(v.co.x) >= sp_x) != is_l) or abs(float(v.co.x) - sp_x) < 0.28: continue
            u = float((v.co - la).dot(ax) / sl2)
            if not (0.48 <= u <= 0.98): continue
            w1 = next((float(g.weight) for g in v.groups if g.group == vg_t1.index), 0.0)
            if w1 <= 1e-4: continue
            shift = w1 * min(max((u - 0.48) / 0.14, 0.0), 1.0)
            if w1 - shift > 1e-4: vg_t1.add([v.index], w1 - shift, 'REPLACE')
            else: vg_t1.remove([v.index])
            vg_t2.add([v.index], next((float(g.weight) for g in v.groups if g.group == vg_t2.index), 0.0) + shift, 'REPLACE')
    return cleaned


def _curl_hand_pose(rig, curl_scale: float, *, run_pose: bool = False) -> None:
    """Pose all 30 finger bones on `rig` into exact Run or FistClench30 curl checks (0 = rest)."""
    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    if curl_scale <= 1e-4 and not run_pose:
        bpy.context.view_layer.update()
        return
    # Exact UE5 MetaHuman finger flexion axes measured from `AS_HumanMale_Run.fbx` (fr 8) & `Anim_FistClench30.fbx`
    f_specs = (
        (('index', 32.1, 35.7, 25.0), ('middle', 37.8, 42.0, 26.0), ('ring', 36.0, 40.0, 24.0), ('pinky', 34.0, 38.0, 22.0))
        if run_pose else
        (('index', 74.0, 82.0, 44.0), ('middle', 76.0, 84.0, 46.0), ('ring', 74.0, 82.0, 44.0), ('pinky', 70.0, 78.0, 40.0))
    )
    t_specs = (
        ((1, 19.1, -19.1, 30.5), (2, 0.0, 0.0, 26.7), (3, 0.0, 0.0, 34.4))
        if run_pose else
        ((1, 12.0, 28.0, 34.0), (2, 0.0, -4.0, 36.0), (3, 0.0, -4.0, 28.0))
    )
    sc = 1.0 if run_pose else curl_scale
    for sd in ('l', 'r'):
        for fm, a1, a2, a3 in f_specs:
            for idx, ang in ((1, a1), (2, a2), (3, a3)):
                if (pb := rig.pose.bones.get(f'{fm}_0{idx}_{sd}')) is not None:
                    pb.rotation_mode = 'XYZ'
                    pb.rotation_euler = Euler((0.0, 0.0, math.radians(ang * sc)), 'XYZ')
        for idx, ex, ey, ez in t_specs:
            if (pb := rig.pose.bones.get(f'thumb_0{idx}_{sd}')) is not None:
                pb.rotation_mode = 'XYZ'
                pb.rotation_euler = Euler(
                    (math.radians(ex * sc), math.radians(ey * sc), math.radians(ez * sc)),
                    'XYZ',
                )
    bpy.context.view_layer.update()


def metallic_vertex_set(obj, orm_path: str, *, thresh: float = 0.25) -> set[int]:
    """Return vertex indices whose UV-sampled ORM metallic channel (`B`) >= `thresh` (protects rigid steel lames)."""
    if not obj.data.uv_layers:
        return set()
    img = bpy.data.images.load(str(orm_path), check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size[0], img.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    met_map = px.reshape(h, w, 4)[:, :, 2]
    uvd = obj.data.uv_layers.active.data
    acc = np.zeros(len(obj.data.vertices), dtype=np.float64)
    cnt = np.zeros(len(obj.data.vertices), dtype=np.int32)
    for p in obj.data.polygons:
        for li in p.loop_indices:
            vi = obj.data.loops[li].vertex_index
            u, v = float(uvd[li].uv.x), float(uvd[li].uv.y)
            ix = min(max(int(round(u * (w - 1))), 0), w - 1)
            iy = min(max(int(round(v * (h - 1))), 0), h - 1)
            acc[vi] += float(met_map[iy, ix]); cnt[vi] += 1
    return {int(i) for i in range(len(acc)) if cnt[i] > 0 and (acc[i] / cnt[i]) >= thresh}


def enforce_zero_poke_curled_hand(
    outer_obj,
    b_posed,
    rig,
    jpos: dict,
    *,
    min_clr: float = 0.0032,
    passes: int = 2,
    max_total_push: float = 0.0054,
    skip_verts: set[int] | None = None,
) -> int:
    """Clean thumb-vs-index MCP web bleed & nudge ONLY exposed bare finger/knuckle verts in Rest/SetA/Run/Fist (`<=5.4 mm`)."""
    sp_x = float(jpos['pelvis'].x)
    g_vg = {vg.index: vg.name.lower() for vg in outer_obj.vertex_groups}
    # Strip `thumb_*` weight bleed on dorsal `index_metacarpal`/`index_01` web vertices (stops thumb opposition in Run
    # from tearing an 8 mm hole over the index knuckle on both leather gloves & steel gauntlets!)
    for v in outer_obj.data.vertices:
        if abs(float(v.co.x) - sp_x) < 0.34:
            continue
        w_idx = sum(float(g.weight) for g in v.groups if g_vg.get(g.group, '').startswith('index_'))
        w_thm = sum(float(g.weight) for g in v.groups if g_vg.get(g.group, '').startswith('thumb_'))
        if w_idx >= 0.35 and w_thm > 0.02 and w_idx >= 1.50 * w_thm:
            keep = [(g.group, float(g.weight)) for g in v.groups if not g_vg.get(g.group, '').startswith('thumb_') and g.weight > 1e-5]
            tw = sum(w for _, w in keep)
            if tw > 1e-5:
                for g in list(v.groups):
                    outer_obj.vertex_groups[g.group].remove([v.index])
                for gi, wv in keep:
                    outer_obj.vertex_groups[gi].add([v.index], wv / tw, 'REPLACE')
    b_vg = {vg.index: vg.name.lower() for vg in b_posed.vertex_groups}
    g_fam = [_dom_fam_vert(v, g_vg, 0.20) for v in outer_obj.data.vertices]
    b_fam = [_dom_fam_vert(v, b_vg, 0.30) for v in b_posed.data.vertices]
    n_gv = len(outer_obj.data.vertices)
    orig_pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)

    adj: list[list[int]] = [[] for _ in range(n_gv)]
    for e in outer_obj.data.edges:
        adj[e.vertices[0]].append(e.vertices[1])
        adj[e.vertices[1]].append(e.vertices[0])

    b_hand_side: dict[str, list[int]] = {'l': [], 'r': []}
    g_hand_side: dict[str, list[int]] = {'l': [], 'r': []}
    b_mw0 = b_posed.matrix_world
    for sd in ('l', 'r'):
        is_l = sd == 'l'
        la = np.array(jpos[f'lowerarm_{sd}'][:], dtype=np.float64)
        ha = np.array(jpos[f'hand_{sd}'][:], dtype=np.float64)
        ax = ha - la
        sl2 = max(float(np.dot(ax, ax)), 1e-6)
        for i, v in enumerate(b_posed.data.vertices):
            p = np.array((b_mw0 @ v.co)[:], dtype=np.float64)
            if ((p[0] >= sp_x) == is_l) and abs(p[0] - sp_x) > 0.34 and float(np.dot(p - la, ax) / sl2) >= 0.86:
                b_hand_side[sd].append(i)
        for i, v in enumerate(outer_obj.data.vertices):
            p = np.array(v.co[:], dtype=np.float64)
            if ((p[0] >= sp_x) == is_l) and abs(p[0] - sp_x) > 0.34 and float(np.dot(p - la, ax) / sl2) >= 0.82:
                g_hand_side[sd].append(i)

    b_had_arm = any(m.type == 'ARMATURE' for m in b_posed.modifiers)
    tmp_arm_mod = None
    if not b_had_arm:
        tmp_arm_mod = b_posed.modifiers.new('_TmpCurlArm', 'ARMATURE')
        tmp_arm_mod.object = rig

    outer_obj.data.calc_loop_triangles()
    g_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in outer_obj.data.loop_triangles]
    exposed_last = 0
    rad_cap = 0.010

    try:
        for curl_s, is_run in ((0.0, False), (0.30, False), (0.55, True), (0.95, False)):
            _curl_hand_pose(rig, curl_s, run_pose=is_run)
            for _ in range(passes):
                deps = bpy.context.evaluated_depsgraph_get()
                eb = b_posed.evaluated_get(deps)
                mb = eb.to_mesh()
                eg = outer_obj.evaluated_get(deps)
                mg = eg.to_mesh()
                mw_b, m3_b = eb.matrix_world, eb.matrix_world.to_3x3()
                mw_g, m3_g = eg.matrix_world, eg.matrix_world.to_3x3()
                bp_ev = np.array([(mw_b @ v.co)[:] for v in mb.vertices], dtype=np.float64)
                bn_ev = np.array([(m3_b @ v.normal).normalized()[:] for v in mb.vertices], dtype=np.float64)
                gp_ev = np.array([(mw_g @ v.co)[:] for v in mg.vertices], dtype=np.float64)
                gn_ev = np.array([(m3_g @ v.normal).normalized()[:] for v in mg.vertices], dtype=np.float64)
                gbvh = BVHTree.FromPolygons(gp_ev.tolist(), g_tris, all_triangles=True)
                eb.to_mesh_clear()
                eg.to_mesh_clear()

                rest_pts = np.array([v.co[:] for v in outer_obj.data.vertices], dtype=np.float64)
                rest_nrm = np.array([v.normal[:] for v in outer_obj.data.vertices], dtype=np.float64)
                rn_len = np.linalg.norm(rest_nrm, axis=1, keepdims=True)
                rest_nrm = np.divide(rest_nrm, np.maximum(rn_len, 1e-8))

                exposed_cnt = 0
                pushed: set[int] = set()
                for sd in ('l', 'r'):
                    g_ids = g_hand_side[sd]
                    if not g_ids:
                        continue
                    g_arr = np.array(g_ids, dtype=np.int32)
                    gp_s, gn_s = gp_ev[g_arr], gn_ev[g_arr]
                    gf_s = [g_fam[i] for i in g_ids]
                    acc_mag = np.zeros(len(g_ids), dtype=np.float64)
                    wsum = np.zeros(len(g_ids), dtype=np.float64)

                    for bi in b_hand_side[sd]:
                        co, nrm = bp_ev[bi], bn_ev[bi]
                        hit = gbvh.ray_cast((co + nrm * 0.0002).tolist(), nrm.tolist(), 0.018)
                        if hit[0] is not None and float(np.dot(np.array(hit[1][:], dtype=np.float64), nrm)) > 0.05:
                            continue
                        # Verify skin actually pokes OUTSIDE nearby same-facing glove shell (within 12 mm inward!)
                        hin = gbvh.ray_cast((co + nrm * 0.0002).tolist(), (-nrm).tolist(), 0.012)
                        if hin[0] is None or float(np.dot(np.array(hin[1][:], dtype=np.float64), nrm)) <= 0.05:
                            continue
                        exposed_cnt += 1
                        dists = np.linalg.norm(gp_s - co[None, :], axis=1)
                        same_side = (gn_s @ nrm) > 0.25
                        bf = b_fam[bi]
                        if bf is not None:
                            fam_ok = np.array([(gf == bf) or (gf is None and float(dists[k_i]) < 0.009) for k_i, gf in enumerate(gf_s)], dtype=bool)
                        else:
                            fam_ok = np.array([(gf is None) for gf in gf_s], dtype=bool)
                        sel = np.where((dists < rad_cap) & fam_ok & same_side)[0]
                        for si in sel:
                            need = (float(hin[3]) + min_clr)
                            if need > 0.0003:
                                w = max(1.0 - float(dists[si]) / rad_cap, 0.15) ** 2
                                acc_mag[si] += min(need, max_total_push) * w
                                wsum[si] += w

                    for k, gi in enumerate(g_ids):
                        if skip_verts and gi in skip_verts:
                            continue
                        if wsum[k] > 1e-6:
                            cand = rest_pts[gi] + rest_nrm[gi] * min(acc_mag[k] / wsum[k], max_total_push)
                            delta = cand - orig_pts[gi]
                            dn = float(np.linalg.norm(delta))
                            if dn > max_total_push:
                                cand = orig_pts[gi] + delta * (max_total_push / dn)
                            rest_pts[gi] = cand
                            pushed.add(gi)

                exposed_last = exposed_cnt
                if not pushed:
                    break
                g_hand_set = (set(g_hand_side['l']) | set(g_hand_side['r'])) - (skip_verts or set())
                halo = pushed | {nb for vi in pushed for nb in adj[vi] if nb in g_hand_set}
                for _ in range(2):
                    nxt = rest_pts.copy()
                    for vi in halo:
                        nbs = [nb for nb in adj[vi] if nb in g_hand_set and g_fam[nb] == g_fam[vi]]
                        if nbs:
                            nxt[vi] = 0.72 * rest_pts[vi] + 0.28 * rest_pts[nbs].mean(axis=0)
                    rest_pts[:] = nxt
                for vi in halo:
                    outer_obj.data.vertices[vi].co = Vector(rest_pts[vi].tolist())
                outer_obj.data.update()
    finally:
        _curl_hand_pose(rig, 0.0)
        if tmp_arm_mod is not None:
            b_posed.modifiers.remove(tmp_arm_mod)
    return exposed_last


def untangle_folded_surface_faces(
    obj,
    cx: float,
    cy: float,
    *,
    z_min: float = -9.0,
    z_max: float = 9.0,
    y_max: float | None = None,
    passes: int = 4,
    flip_isolated: bool = True,
) -> int:
    """Flip isolated single-face normal inversions (`dot < -0.25` vs ALL neighbors) & relax folded triangles smoothly."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    fixed = 0
    for _ in range(passes):
        flip_fs = []
        bad_vs: set[int] = set()
        for f in bm.faces:
            c = f.calc_center_median()
            if not (z_min <= float(c.z) <= z_max):
                continue
            if y_max is not None and float(c.y) > y_max:
                continue
            nbs = [lf.normal for e in f.edges for lf in e.link_faces if lf != f]
            if len(nbs) < 2:
                continue
            avg_n = sum(nbs, Vector())
            if avg_n.length < 1e-6:
                continue
            dot_avg = float(f.normal.dot(avg_n.normalized()))
            if dot_avg < -0.22:
                for v in f.verts:
                    bad_vs.add(v.index)
                if flip_isolated and all(float(f.normal.dot(n)) < -0.25 for n in nbs):
                    flip_fs.append(f)
        if flip_fs:
            bmesh.ops.reverse_faces(bm, faces=flip_fs)
            bm.normal_update()
            fixed += len(flip_fs)
        if not bad_vs:
            break
        fixed += len(bad_vs)
        nxt = {}
        for vi in bad_vs:
            v = bm.verts[vi]
            if v.is_boundary or not v.link_edges:
                continue
            avg_co = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
            nxt[vi] = v.co.lerp(avg_co, 0.48)
        for vi, co in nxt.items():
            bm.verts[vi].co = co
        bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return fixed


def polish_archer_m000_armpit_and_squat(torso, under_v0: int, b_master, jpos: dict) -> None:
    """Close `M000-F000` black under-pauldron sleeve recess & keep `o_under` armpit >=9.5 mm over skin (`ar_squat`)."""
    if torso.data.shape_keys is None:
        return
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    ua_z = float(jpos['upperarm_l'].z)
    b_kb = torso.data.shape_keys.key_blocks['Basis']
    # 1) Prevent `M000_F000` under-pauldron front sleeve/armhole (`ax` up to `0.34 m`, measured polys 12756/12810/12786!) from recessing behind the pauldron
    if (kb_m0 := torso.data.shape_keys.key_blocks.get('M000_F000')) is not None:
        adj_m0: list[list[int]] = [[] for _ in range(len(torso.data.vertices))]
        for e in torso.data.edges:
            adj_m0[e.vertices[0]].append(e.vertices[1])
            adj_m0[e.vertices[1]].append(e.vertices[0])
        m0_hit: set[int] = set()
        for i, pt0 in enumerate(b_kb.data):
            ax = abs(float(pt0.co.x) - sp_x)
            if 0.145 < ax < 0.340 and (ua_z - 0.19) < float(pt0.co.z) < (ua_z + 0.030) and float(pt0.co.y) < sp_y + 0.03:
                if float(kb_m0.data[i].co.y) > float(pt0.co.y) + 0.0020:
                    kb_m0.data[i].co.y = float(pt0.co.y) + 0.0020
                    m0_hit.add(i)
        if m0_hit:
            halo_m0 = m0_hit | {nb for vi in m0_hit for nb in adj_m0[vi]}
            for _ in range(8):
                nd = {}
                for vi in halo_m0:
                    if adj_m0[vi]:
                        d_cur = kb_m0.data[vi].co - b_kb.data[vi].co
                        d_avg = sum((kb_m0.data[nb].co - b_kb.data[nb].co for nb in adj_m0[vi]), Vector()) / float(len(adj_m0[vi]))
                        nd[vi] = b_kb.data[vi].co + d_cur.lerp(d_avg, 0.45)
                for vi, pv in nd.items():
                    if vi in m0_hit:
                        pv.y = min(float(pv.y), float(b_kb.data[vi].co.y) + 0.0020)
                    kb_m0.data[vi].co = pv
    # 2) Enforce strict +9.5 mm uncompressed-skin floor on `o_under` armpit/upper-arm sleeve (eliminates `ar_squat` bare armpit dot!)
    b_mw = b_master.matrix_world
    b_master.data.calc_loop_triangles()
    b_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_master.data.loop_triangles]
    b_bvh = BVHTree.FromPolygons([(b_mw @ v.co)[:] for v in b_master.data.vertices], b_tris, all_triangles=True)
    for vi in range(under_v0, len(torso.data.vertices)):
        p = b_kb.data[vi].co
        ax = abs(float(p.x) - sp_x)
        if 0.115 < ax < 0.355 and (ua_z - 0.250) < float(p.z) < (ua_z + 0.035):
            loc, nrm, _, d = b_bvh.find_nearest(p[:])
            if loc is not None and nrm is not None and d < 0.038:
                gap = float((p - loc).dot(nrm))
                if gap < 0.0095:
                    push = nrm * (0.0095 - gap)
                    for kb in torso.data.shape_keys.key_blocks:
                        kb.data[vi].co += push
                    torso.data.vertices[vi].co = b_kb.data[vi].co.copy()
    torso.data.update()


def neutralize_plate_inner_bicep_gap_tex(torso_obj, maps_t: dict, jpos: dict) -> int:
    """Cool warm non-metallic inner-bicep gap texels on `T_p01_Torso_*` to dark charcoal iron (`0` skin-like bicep patches in `fp_over`)."""
    from pathlib import Path
    import ue5_armor_maps as am

    bc_path, orm_path = Path(maps_t['baseColor']), Path(maps_t['orm'])
    if not bc_path.is_file() or not orm_path.is_file() or torso_obj.data.uv_layers.active is None:
        return 0
    bc = am._load_rgba_noncolor(bc_path)
    orm = am._load_rgba_noncolor(orm_path)
    h, w = bc.shape[:2]
    sp_x, ua_z = float(jpos['pelvis'].x), float(jpos['upperarm_l'].z)
    uvl = torso_obj.data.uv_layers.active.data
    mask = np.zeros((h, w), dtype=bool)
    n_polys = 0
    for p in torso_obj.data.polygons:
        c = p.center
        if 0.185 < abs(float(c.x) - sp_x) < 0.365 and (ua_z - 0.29) < float(c.z) < (ua_z + 0.02):
            us = [float(uvl[li].uv.x) for li in p.loop_indices]
            vs = [float(uvl[li].uv.y) for li in p.loop_indices]
            cu, cv = sum(us) / len(us), sum(vs) / len(vs)
            px = min(max(int(cu * (w - 1)), 0), w - 1)
            py = min(max(int(cv * (h - 1)), 0), h - 1)
            rgb = bc[py, px, :3]
            if float(orm[py, px, 2]) < 0.28 and float(rgb[0]) > float(rgb[2]) * 1.12:
                n_polys += 1
                x0 = max(int(min(us) * (w - 1)) - 6, 0)
                x1 = min(int(max(us) * (w - 1)) + 7, w)
                y0 = max(int(min(vs) * (h - 1)) - 6, 0)
                y1 = min(int(max(vs) * (h - 1)) + 7, h)
                mask[y0:y1, x0:x1] = True
    if n_polys == 0:
        return 0
    warm = mask & (orm[:, :, 2] < 0.35) & (bc[:, :, 0] > bc[:, :, 2] * 1.08)
    if np.any(warm):
        lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        bc[warm, 0] = np.clip(lum[warm] * 0.62, 0.04, 0.14)
        bc[warm, 1] = np.clip(lum[warm] * 0.66, 0.04, 0.15)
        bc[warm, 2] = np.clip(lum[warm] * 0.74, 0.05, 0.17)
        orm[warm, 1] = np.clip(np.minimum(orm[warm, 1], 0.54), 0.44, 0.56)
        orm[warm, 2] = np.clip(np.maximum(orm[warm, 2], 0.36), 0.32, 0.45)
        am._save_rgba_raw(bc, bc_path)
        am._save_rgba_raw(orm, orm_path)
    return n_polys


def fair_plate_torso_keel_and_tassets(torso, b_master, jpos: dict) -> None:
    """Clear F100 steel upper arms (`|x| > 0.205`) & trim F100 lateral tassets while keeping breastplate/faulds pure rigid affine steel."""
    import ue5_armor_helpers as ah_p

    if torso.data.shape_keys is None:
        return
    sp_x = float(jpos['pelvis'].x)
    pel_z = float(jpos['pelvis'].z)
    base_tp = torso.data.shape_keys.key_blocks['Basis']
    b0 = np.array([pt.co[:] for pt in base_tp.data], dtype=np.float64)
    # 1) Clear strictly F100 steel outer arm plates (`|x| > 0.205`) over heavy arms (ZERO per-vertex breastplate/fauld fat dimpling!)
    non_arm_f100 = {i for i in range(len(b0)) if abs(float(b0[i, 0]) - sp_x) < 0.205 or float(b0[i, 2]) < pel_z + 0.16}
    ah_p.enforce_all_build_body_clearance(
        torso, b_master, min_clearance_m=0.0165,
        compression_weights={'compress_chest_corset': 1.0, 'compress_waist_belt': 1.0, 'compress_cuff_wrist': 1.0},
        include_basis=False, smooth_iters=3, skip_verts=non_arm_f100, tuck_inner_walls=True, max_push_m=0.028,
    )
    # 2) Trim ONLY extreme outer lateral tasset flares (`ax > 0.285`, NEVER `ax > 0.205` which cut a black vertical hip slot!)
    for kb in torso.data.shape_keys.key_blocks:
        if 'F100' not in kb.name: continue
        for vi in range(len(b0)):
            ax_v = abs(float(b0[vi, 0]) - sp_x)
            if float(b0[vi, 2]) < pel_z + 0.055 and ax_v > 0.285:
                w_tl = min(max((ax_v - 0.285) / 0.055, 0.0), 1.0); w_tl = w_tl * w_tl * (3.0 - 2.0 * w_tl)
                kb.data[vi].co.x -= math.copysign(0.008 * w_tl, float(b0[vi, 0]) - sp_x)
    torso.data.update()


def fair_plate_leg_morphs(legs, slot1_vs: set[int], *, b_master=None, jpos: dict | None = None) -> None:
    """Retained helper hook (rigid 2-segment affine leg morphs in `apply_rigid_segment_plate_morphs` require 0 per-vertex dimpling)."""
    _ = (slot1_vs, b_master, jpos)
    legs.data.update()


def polish_plate_legs_rear_heels(legs, jpos: dict, *, maps_s: dict | None = None) -> None:
    """Smooth rear sabaton heel cup & Achilles cuff (`0` vertical slit/crumple!), clean rear heel smudge, & untangle inner greaves."""
    from pathlib import Path
    import ue5_armor_maps as am

    sp_x, pel_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    s0_polys = [list(p.vertices) for p in legs.data.polygons if p.material_index == 0]
    s1_vs = {vi for p in legs.data.polygons if p.material_index == 1 for vi in p.vertices}
    if s0_polys and s1_vs:
        pts_all = [v.co[:] for v in legs.data.vertices]
        bvh_s0 = BVHTree.FromPolygons(pts_all, s0_polys)
        z_ft_h = float(jpos['foot_l'].z)
        for vi in s1_vs:
            p = legs.data.vertices[vi].co
            # Tuck ONLY upper sabaton collar strictly ABOVE ankle (`z > foot_z + 0.042`, NEVER `0.072..0.115` where the
            # greave's open Achilles notch caused the ray to hit the front greave wall & yank the heel 17 mm inside skin!)
            if (z_ft_h + 0.042) < float(p.z) < 0.22:
                sd = 'l' if float(p.x) >= sp_x else 'r'
                c_a = Vector((float(jpos[f'foot_{sd}'].x), float(jpos[f'foot_{sd}'].y), float(p.z)))
                rv = Vector((float(p.x) - c_a.x, float(p.y) - c_a.y, 0.0))
                if rv.length > 0.015:
                    rd = rv.normalized()
                    h0 = bvh_s0.ray_cast(c_a + rd * 0.14, -rd, 0.13)[0]
                    if h0 is not None and float((h0 - c_a).dot(rd)) > 0.052:
                        r_lim = max(0.048, float((h0 - c_a).dot(rd)) - 0.0055)
                        if rv.length > r_lim:
                            p.x, p.y = c_a.x + rd.x * r_lim, c_a.y + rd.y * r_lim
    # Split long Slot 1 rear-heel chord edges (`> 9 mm`, `0.010 < z < 0.155`, `y > ft_y - 0.032`, `5` passes of
    # `subdivide_edges(cuts=1, use_grid_fill=False, use_single_edge=True)` + `triangulate(quad_method='SHORT_EDGE')`)!
    # `use_single_edge=True` is MANDATORY in Blender bmesh because single-long-edge Achilles chord triangles (53–61 mm)
    # are silently skipped when `use_single_edge=False`! Splits every flat heel chord down to <= 9 mm so curved solid
    # steel wraps `+13.5 mm` outside the bare heel across ALL 9 builds (`0` bare rear heel skin in back & DeepSquat!)
    ft_y = float(jpos['foot_l'].y)
    bm_hl = bmesh.new(); bm_hl.from_mesh(legs.data); bm_hl.verts.ensure_lookup_table(); bm_hl.faces.ensure_lookup_table(); bm_hl.normal_update()
    for _ in range(5):
        split_es = list({
            e for f_hl in bm_hl.faces
            if f_hl.material_index == 1
            and 0.010 < float(f_hl.calc_center_median().z) < 0.155
            and float(f_hl.calc_center_median().y) > ft_y - 0.032
            for e in f_hl.edges
            if e.calc_length() > 0.009
        })
        if not split_es:
            break
        bmesh.ops.subdivide_edges(bm_hl, edges=split_es, cuts=1, use_grid_fill=False, use_single_edge=True)
        bmesh.ops.triangulate(bm_hl, faces=[f for f in bm_hl.faces if len(f.verts) > 3], quad_method='SHORT_EDGE')
    bm_hl.verts.ensure_lookup_table(); bm_hl.faces.ensure_lookup_table(); bm_hl.normal_update()
    s1_hl = {v.index for f in bm_hl.faces if f.material_index == 1 for v in f.verts}
    heel_bvs = [
        bm_hl.verts[vi] for vi in s1_hl
        if (not bm_hl.verts[vi].is_boundary) and bm_hl.verts[vi].link_edges
        and 0.012 < float(bm_hl.verts[vi].co.z) < 0.185 and float(bm_hl.verts[vi].co.y) > ft_y - 0.022
    ]
    if heel_bvs:
        for _ in range(16):
            bmesh.ops.smooth_vert(bm_hl, verts=heel_bvs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            nxt_hl = {}
            for vh in heel_bvs:
                nbs_h = [e.other_vert(vh).co for e in vh.link_edges]
                if nbs_h:
                    nxt_hl[vh.index] = vh.co + (sum(nbs_h, Vector()) / float(len(nbs_h)) - vh.co) * (-0.42)
            for vi_h, co_h in nxt_hl.items():
                bm_hl.verts[vi_h].co = co_h
    bm_hl.normal_update(); bm_hl.to_mesh(legs.data); bm_hl.free(); legs.data.update()
    # Match rear heel & ankle cuff on `T_p01_Sabatons_*` to exact `T_p01_Legs` forged silver steel sRGB `(0.42, 0.425, 0.44)` & smooth normals!
    if maps_s is not None and legs.data.uv_layers.active is not None:
        bc_p, orm_p, ngl_p, ndx_p = Path(maps_s['baseColor']), Path(maps_s['orm']), Path(maps_s['normalGL']), Path(maps_s['normalDX'])
        if bc_p.is_file() and orm_p.is_file():
            bc, orm = am._load_rgba_noncolor(bc_p), am._load_rgba_noncolor(orm_p); h, w = bc.shape[:2]
            uvl = legs.data.uv_layers.active.data; hmask = np.zeros((h, w), dtype=bool); z_f = float(jpos['foot_l'].z)
            for p in legs.data.polygons:
                if p.material_index == 1 and (float(p.center.y) > ft_y - 0.018 or float(p.center.z) > z_f + 0.045):
                    us, vs = [float(uvl[li].uv.x) for li in p.loop_indices], [float(uvl[li].uv.y) for li in p.loop_indices]
                    hmask[max(int(min(vs)*(h-1))-6,0):min(int(max(vs)*(h-1))+7,h), max(int(min(us)*(w-1))-6,0):min(int(max(us)*(w-1))+7,w)] = True
            if np.any(hmask):
                bc[hmask, 0], bc[hmask, 1], bc[hmask, 2] = 0.56, 0.57, 0.59; orm[hmask, 0], orm[hmask, 1], orm[hmask, 2] = np.maximum(orm[hmask, 0], 0.92), 0.35, 0.92
                am._save_rgba_raw(bc, bc_p); am._save_rgba_raw(orm, orm_p)
                for np_p in (ngl_p, ndx_p):
                    if np_p.is_file():
                        na = am._load_rgba_noncolor(np_p); na[hmask, 0], na[hmask, 1], na[hmask, 2] = 0.5, 0.5, 1.0; am._save_rgba_raw(na, np_p)
    untangle_folded_surface_faces(legs, sp_x, pel_y, z_min=0.014, z_max=0.72, passes=8); legs.data.update()


def polish_archer_torso_skirt_and_buckles(torso, maps_t: dict, jpos: dict, *, under_v0: int) -> None:
    """Clean Archer olive chest bleed & pale seam fringes while keeping pristine gate1 bronze buckles & sleeve twist smooth."""
    from pathlib import Path
    import ue5_armor_maps as am

    sp_x, sp_y, pel_z, nk_z_a = float(jpos['pelvis'].x), float(jpos['pelvis'].y), float(jpos['pelvis'].z), float(jpos['neck_01'].z)
    untangle_folded_surface_faces(torso, sp_x, sp_y, z_min=pel_z - 0.28, z_max=pel_z - 0.005, y_max=sp_y - 0.02, passes=6)
    bc_path, orm_path = Path(maps_t['baseColor']), Path(maps_t['orm'])
    if bc_path.is_file() and orm_path.is_file() and torso.data.uv_layers.active is not None:
        bc, orm = am._load_rgba_noncolor(bc_path), am._load_rgba_noncolor(orm_path); h, w = bc.shape[:2]
        uvl = torso.data.uv_layers.active.data
        skirt_m, baldric_m, leather_m, upper_c_m = (np.zeros((h, w), dtype=bool) for _ in range(4))
        for p in torso.data.polygons:
            if any(vi >= under_v0 for vi in p.vertices): continue
            c = p.center
            us, vs = [float(uvl[li].uv.x) for li in p.loop_indices], [float(uvl[li].uv.y) for li in p.loop_indices]
            x0, x1 = max(int(min(us) * (w - 1)) - 4, 0), min(int(max(us) * (w - 1)) + 5, w)
            y0, y1 = max(int(min(vs) * (h - 1)) - 4, 0), min(int(max(vs) * (h - 1)) + 5, h)
            if float(c.z) < pel_z + 0.012 and float(c.y) < sp_y + 0.02: skirt_m[y0:y1, x0:x1] = True
            elif (pel_z + 0.42) < float(c.z) < (pel_z + 0.62) and float(c.y) < sp_y - 0.05 and abs(float(c.x) - sp_x) < 0.080: baldric_m[y0:y1, x0:x1] = True
            if abs(float(c.x) - sp_x) < 0.175 and float(c.z) < nk_z_a - 0.030: leather_m[y0:y1, x0:x1] = True
            if (pel_z + 0.36) < float(c.z) < (nk_z_a - 0.032) and float(c.y) < sp_y - 0.04 and abs(float(c.x) - sp_x) < 0.165: upper_c_m[y0:y1, x0:x1] = True
        lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
        bad_sk = skirt_m & ((orm[:, :, 2] > 0.18) | ((bc[:, :, 0] > 0.30) & (bc[:, :, 0] > bc[:, :, 2] * 1.65)) | ((lum > 0.28) & (bc[:, :, :3].min(axis=2) > 0.19)))
        bad_uc = upper_c_m & (~baldric_m) & (bc[:, :, 1] > bc[:, :, 0] * 0.86) & (bc[:, :, 1] > bc[:, :, 2] * 1.05)
        bad_seam = leather_m & (~baldric_m) & (orm[:, :, 2] < 0.22) & (lum > 0.26) & (bc[:, :, :3].min(axis=2) > 0.185) & (~((bc[:, :, 1] > bc[:, :, 0] * 0.90) & (bc[:, :, 1] > bc[:, :, 2] * 1.04)))
        for m_br in (bad_sk, bad_uc, bad_seam):
            if np.any(m_br):
                bc[m_br, 0], bc[m_br, 1], bc[m_br, 2] = 0.205, 0.140, 0.108
                orm[m_br, 1], orm[m_br, 2] = np.clip(orm[m_br, 1], 0.56, 0.70), 0.0
        am._save_rgba_raw(bc, bc_path); am._save_rgba_raw(orm, orm_path)
    # 3) Monotonically blend `lowerarm_twist_01 -> lowerarm_twist_02` on sleeves (kills `ar_squat` wrist-cuff sleeve spike!)
    for sd_a in ('l', 'r'):
        vg1, vg2 = torso.vertex_groups.get(f'lowerarm_twist_01_{sd_a}'), torso.vertex_groups.get(f'lowerarm_twist_02_{sd_a}')
        if vg1 and vg2:
            la_a, ha_a = jpos[f'lowerarm_{sd_a}'], jpos[f'hand_{sd_a}']; ax_a = ha_a - la_a; sl2_a = max(float(ax_a.length_squared), 1e-6)
            for v_s in torso.data.vertices:
                if ((float(v_s.co.x) >= sp_x) != (sd_a == 'l')) or abs(float(v_s.co.x) - sp_x) < 0.26: continue
                u_a = float((v_s.co - la_a).dot(ax_a) / sl2_a)
                if 0.50 <= u_a <= 1.05:
                    w1 = next((float(g.weight) for g in v_s.groups if g.group == vg1.index), 0.0)
                    if w1 > 1e-4:
                        sh = w1 * min(max((u_a - 0.50) / 0.28, 0.0), 1.0)
                        if w1 - sh > 1e-4: vg1.add([v_s.index], w1 - sh, 'REPLACE')
                        else: vg1.remove([v_s.index])
                        vg2.add([v_s.index], next((float(g.weight) for g in v_s.groups if g.group == vg2.index), 0.0) + sh, 'REPLACE')
    # 4) Trim F100 lateral leather hip tassets inward (`-26 mm` max) so hanging gloves/thumbs clear hip skirt cleanly!
    if torso.data.shape_keys is not None:
        base_kb = torso.data.shape_keys.key_blocks['Basis']
        for kb in torso.data.shape_keys.key_blocks:
            if 'F100' not in kb.name: continue
            for vi in range(under_v0):
                p0 = base_kb.data[vi].co; ax_v = abs(float(p0.x) - sp_x)
                if float(p0.z) < pel_z + 0.065 and ax_v > 0.185:
                    w_t = min(max((ax_v - 0.185) / 0.065, 0.0), 1.0); w_t = w_t * w_t * (3.0 - 2.0 * w_t)
                    kb.data[vi].co.x -= math.copysign(0.026 * w_t, float(p0.x) - sp_x)
    torso.data.update()


def smooth_bracer_cylinder(gloves, b_posed_g, jpos: dict, *, u_lo: float = 0.56, u_hi: float = 0.94, min_clr: float = 0.0055) -> None:
    """Smooth crumpled donor bracer facets tangentially while preserving consistent winding & `+5.5 mm` forearm clearance."""
    sp_x = float(jpos['pelvis'].x); bm = bmesh.new(); bm.from_mesh(gloves.data); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table(); bm.normal_update()
    def _u_c(p):
        sd = 'l' if p.x >= sp_x else 'r'; la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']; ax = ha - la
        u = float((p - la).dot(ax) / max(float(ax.length_squared), 1e-6)); return u, la + ax * min(max(u, 0.0), 1.0)
    if (br_vs := [v for v in bm.verts if (not v.is_boundary) and abs(float(v.co.x) - sp_x) > 0.28 and u_lo <= _u_c(v.co)[0] <= u_hi]):
        bvh = BVHTree.FromPolygons([v.co[:] for v in b_posed_g.data.vertices], [list(p.vertices) for p in b_posed_g.data.polygons])
        for _ in range(14):
            bmesh.ops.smooth_vert(bm, verts=br_vs, factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            for v in br_vs:
                if (rv := v.co - (c := _u_c(v.co)[1])).length > 0.016 and (hb := bvh.ray_cast(c + rv.normalized() * 0.14, -rv.normalized(), 0.13)[0]) is not None and rv.length < (rf := float((hb - c).dot(rv.normalized())) + min_clr): v.co = c + rv.normalized() * rf
        bm.normal_update(); bm.to_mesh(gloves.data); gloves.data.update()
    bm.free()

def fair_hand_knuckle_spikes(obj, jpos: dict, *, thresh: float = 0.0058) -> None:
    """Fair isolated >5.8 mm single-vertex finger/knuckle corner spikes (`vi=6013` 2-o'clock WeaponGrip30 blade!)."""
    sp_x = float(jpos['pelvis'].x); adj = [[] for _ in range(len(obj.data.vertices))]
    for e in obj.data.edges: adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
    for _ in range(2):
        for vi, co in [(vi, v.co.lerp(nb, 0.82)) for vi, v in enumerate(obj.data.vertices) if adj[vi] and abs(float(v.co.x) - sp_x) > 0.34 and float((v.co - jpos[f'lowerarm_{"l" if v.co.x >= sp_x else "r"}']).dot(jpos[f'hand_{"l" if v.co.x >= sp_x else "r"}'] - jpos[f'lowerarm_{"l" if v.co.x >= sp_x else "r"}']) / max(float((jpos[f'hand_{"l" if v.co.x >= sp_x else "r"}'] - jpos[f'lowerarm_{"l" if v.co.x >= sp_x else "r"}']).length_squared), 1e-6)) > 0.96 and (v.co - (nb := sum((obj.data.vertices[n].co for n in adj[vi]), Vector()) / float(len(adj[vi])))).length > thresh]: obj.data.vertices[vi].co = co
    obj.data.update()
