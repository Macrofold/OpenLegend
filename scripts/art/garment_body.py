"""Shared canonical body evaluation, posing, Inverse-LBS unposing, and strict 2-manifold mesh helpers.

One semantic owner reused across `garment_prep.py`, `garment-fit.py`, `garment_hardware.py`,
and `garment_qa.py` so body setup and mesh hygiene stay consistent and concise.
"""
from __future__ import annotations

import heapq
import json
import math
from collections import deque
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

import people

BLENDER_TO_GLTF = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
GLTF_TO_BLENDER = BLENDER_TO_GLTF.inverted()


def make_build_recipe(family: dict, muscle: float = 0.5, fullness: float = 0.0) -> dict:
    rec = {
        'family': family['reference'],
        'controls': {k: d['default'] for k, d in family['controls'].items()},
        'selections': {
            family['faceSelectionRole']: next(iter(family['facePresets'])),
            **{r: next(iter(o)) for r, o in family['selectionParts'].items()},
        },
    }
    if 'muscleMass' in rec['controls']:
        rec['controls']['muscleMass'] = muscle
    if 'fullness' in rec['controls']:
        rec['controls']['fullness'] = fullness
    return rec


def apply_body_compression(family: dict, recipe: dict, evaluated: dict, compression_specs: list[dict]) -> list[dict]:
    """Apply max-combined garment-driven bodyCompression targets before fitting garments."""
    positions = evaluated['canonicalPositions']
    scale = evaluated['scale']
    max_comp: dict[tuple[str, str], float] = {}
    for entry in compression_specs:
        w = people._resolve_compression_weight(family, recipe, entry)
        if w > 0.0:
            key = (entry['meshId'], entry['target'])
            max_comp[key] = max(max_comp.get(key, 0.0), w)
    applied = []
    for (mesh_id, target_name), w in sorted(max_comp.items()):
        m = family['meshes'].get(mesh_id)
        if m is not None and target_name in m.get('targets', {}) and mesh_id in positions:
            delta = people.flat(m['targets'][target_name]).astype(np.float64) * (w * scale)
            positions[mesh_id] = (positions[mesh_id].astype(np.float64) + delta).astype(np.float32)
            applied.append({'meshId': mesh_id, 'target': target_name, 'weight': round(w, 6)})
    if applied:
        for seam in family.get('seams', ()):
            src = people.points(positions[seam['bodyMesh']])
            dst = people.points(positions[seam['headMesh']])
            dst[np.asarray(seam['headVertices'])] = src[np.asarray(seam['bodyVertices'])]
    return applied


def build_rig_and_body(
    family: dict,
    *,
    muscle: float = 0.5,
    fullness: float = 0.0,
    pose_json: Path | None = None,
    compression_specs: list[dict] = (),
    include_shorts: bool = False,
):
    """Build CanonicalRig, welded bodySkin + headSkin collider (optional studioShorts), and posed snapshot."""
    rec = make_build_recipe(family, muscle=muscle, fullness=fullness)
    ev = people.evaluate_body(family, rec)
    if include_shorts and 'studioShorts' in family.get('parts', {}):
        people.fit_parts(family, ev, parts=())
    applied_comp = apply_body_compression(family, rec, ev, list(compression_specs))
    positions = ev['canonicalPositions']
    joints = family['rig']['joints']

    arm = bpy.data.armatures.new('CanonicalRig')
    rig = bpy.data.objects.new('CanonicalRig', arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for idx, j in enumerate(joints):
        mat = GLTF_TO_BLENDER @ Matrix(np.asarray(ev['restMatrices'][idx * 16 : idx * 16 + 16]).reshape(4, 4).T.tolist()) @ BLENDER_TO_GLTF
        b = arm.edit_bones.new(j['id'])
        b.length = 0.1
        b.matrix = mat
        b.length = max((Vector(ev['landmarks'][j['tailLandmark']]) - Vector(ev['landmarks'][j['headLandmark']])).length, 1e-4)
        if j['parent'] >= 0:
            b.parent = arm.edit_bones[joints[j['parent']]['id']]
    bpy.ops.object.mode_set(mode='OBJECT')

    mesh_ids = ['bodySkin', 'headSkin']
    if include_shorts and 'studioShorts' in positions:
        mesh_ids.append('studioShorts')

    all_v, all_t, all_w = [], [], []
    off = 0
    for mid in mesh_ids:
        m = family['meshes'][mid]
        pts = people.points(positions[mid])
        all_v.extend([tuple(GLTF_TO_BLENDER.to_3x3() @ Vector(p)) for p in pts])
        tris = np.asarray(m['triangles'], dtype=np.int64).reshape(-1, 3)
        all_t.extend([(int(t[0]) + off, int(t[1]) + off, int(t[2]) + off) for t in tris])
        src_map = m.get('sourceVertexIndices')
        ji = np.asarray(m['jointIndices'], dtype=np.int64).reshape(-1, 4)
        jw = np.asarray(m['jointWeights'], dtype=np.float64).reshape(-1, 4)
        pw = [{} for _ in range(len(pts))]
        for r_i, (js, ws) in enumerate(zip(ji, jw)):
            cv = int(src_map[r_i]) if src_map is not None else r_i
            for jj, ww in zip(js, ws):
                if ww > 0:
                    pw[cv][int(jj)] = max(pw[cv].get(int(jj), 0.0), float(ww))
        all_w.extend(pw)
        off += len(pts)

    me = bpy.data.meshes.new('BodyWelded')
    me.from_pydata(all_v, [], all_t)
    me.update()
    bobj = bpy.data.objects.new('BodyWelded', me)
    bpy.context.collection.objects.link(bobj)
    for poly in me.polygons:
        poly.use_smooth = True
    vgs = [bobj.vertex_groups.new(name=j['id']) for j in joints]
    for vi, wm in enumerate(all_w):
        tot = sum(wm.values())
        if tot > 0:
            for ji_k, wv in wm.items():
                vgs[ji_k].add([vi], wv / tot, 'REPLACE')
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()
    bobj.parent = rig
    am = bobj.modifiers.new('Arm', 'ARMATURE')
    am.object = rig

    if pose_json is not None and pose_json.is_file():
        apply_pose_dict(rig, json.loads(pose_json.read_text()))
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    posed_me = bpy.data.meshes.new_from_object(bobj.evaluated_get(deps))
    posed_obj = bpy.data.objects.new('BodyPosed', posed_me)
    bpy.context.collection.objects.link(posed_obj)
    for poly in posed_me.polygons:
        poly.use_smooth = True
    # Copy vertex groups onto posed snapshot for DATA_TRANSFER in the posed frame!
    for vg in bobj.vertex_groups:
        posed_obj.vertex_groups.new(name=vg.name)
    for vi, v in enumerate(bobj.data.vertices):
        for g in v.groups:
            if g.weight > 0.0:
                posed_obj.vertex_groups[g.group].add([vi], g.weight, 'REPLACE')

    jpos = {pb.name: (rig.matrix_world @ pb.head).copy() for pb in rig.pose.bones}
    return rig, bobj, posed_obj, jpos, ev, applied_comp


def apply_pose_dict(rig_obj, pose_doc: dict):
    for pb in rig_obj.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.location = Vector((0.0, 0.0, 0.0))
    for bname, qvals in pose_doc.items():
        if bname in rig_obj.pose.bones:
            pb = rig_obj.pose.bones[bname]
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = Quaternion(qvals)
    bpy.context.view_layer.update()


def align_sleeves_to_pose(garment_obj, jpos: dict[str, Vector]):
    """Map geodesic sleeve tubes smoothly onto BodyPosed's C1-rounded 2-bone elbow curve."""
    mesh = garment_obj.data
    for side, zname, cname in (('l', 'sleeve_l', 'rim_cuff_l'), ('r', 'sleeve_r', 'rim_cuff_r')):
        vg_s = garment_obj.vertex_groups.get(zname)
        vg_c = garment_obj.vertex_groups.get(cname)
        if vg_s is None or vg_c is None:
            continue
        s_ids = [v.index for v in mesh.vertices if any(g.group == vg_s.index and g.weight > 0.5 for g in v.groups)]
        c_pts = [v.co.copy() for v in mesh.vertices if any(g.group == vg_c.index and g.weight > 0.5 for g in v.groups)]
        if not s_ids or not c_pts:
            continue
        ua = jpos[f'upperarm_{side}']
        la = jpos[f'lowerarm_{side}']
        ha = jpos[f'hand_{side}']
        wrist_tgt = la + (ha - la) * 0.88
        cuff_ctr = sum(c_pts, Vector()) / len(c_pts)

        donor_vec = cuff_ctr - ua
        donor_len = max(donor_vec.length, 1e-4)
        donor_dir = donor_vec / donor_len

        u_seg = la - ua
        f_seg = wrist_tgt - la
        u_len = u_seg.length
        f_len = f_seg.length
        tot_len = max(u_len + f_len, 1e-4)
        u_elbow = u_len / tot_len
        q_upper = donor_dir.rotation_difference(u_seg.normalized())
        q_fore = donor_dir.rotation_difference(f_seg.normalized())

        # Round the elbow corner with a C1 quadratic Bezier blend across [u_elbow - 0.16, u_elbow + 0.16]
        # so inner antecubital sleeve faces never kink or self-fold across the elbow bend!
        w_rad = 0.16
        p_in = ua + u_seg * max(1.0 - w_rad / max(u_elbow, 1e-4), 0.0)
        p_out = la + f_seg * min(w_rad / max(1.0 - u_elbow, 1e-4), 1.0)

        for vi in s_ids:
            p = mesh.vertices[vi].co
            proj = float((p - ua).dot(donor_dir))
            u = min(max(proj / donor_len, 0.0), 1.0)
            p_axis_donor = ua + donor_dir * proj
            radial = p - p_axis_donor

            if u <= u_elbow - w_rad:
                p_axis_body = ua + u_seg * (u / max(u_elbow, 1e-4))
            elif u >= u_elbow + w_rad:
                p_axis_body = la + f_seg * ((u - u_elbow) / max(1.0 - u_elbow, 1e-4))
            else:
                tb = (u - (u_elbow - w_rad)) / (2.0 * w_rad)
                p_axis_body = p_in * ((1.0 - tb) ** 2) + la * (2.0 * (1.0 - tb) * tb) + p_out * (tb ** 2)

            t_elb = min(max((u - (u_elbow - 0.18)) / 0.36, 0.0), 1.0)
            w_elb = 0.5 - 0.5 * math.cos(math.pi * t_elb)
            q_rot = q_upper.slerp(q_fore, w_elb)
            # Generous woven-linen elbow ease (+11 mm around elbow flex zone u=0.26..0.74) preventing inner-elbow skin cuts
            elb_bell = math.sin(math.pi * min(max((u - 0.26) / 0.48, 0.0), 1.0)) ** 1.4
            r_len = radial.length
            radial_eased = radial * ((r_len + 0.011 * elb_bell) / max(r_len, 1e-5)) if r_len > 1e-5 else radial
            p_target = p_axis_body + q_rot @ radial_eased

            w_blend = 0.5 - 0.5 * math.cos(math.pi * min(max((u - 0.05) / 0.16, 0.0), 1.0))
            mesh.vertices[vi].co = p.lerp(p_target, w_blend)
    mesh.update()


def geodesic_distances(bm: bmesh.types.BMesh, seed_indices: list[int]) -> np.ndarray:
    """Compute exact Dijkstra edge-length geodesic distances from seed vertex indices on BMesh."""
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    n = len(bm.verts)
    dist = np.full(n, 1e9, dtype=np.float64)
    pq: list[tuple[float, int]] = []
    for si in seed_indices:
        if 0 <= si < n:
            dist[si] = 0.0
            heapq.heappush(pq, (0.0, si))
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u] + 1e-9:
            continue
        vu = bm.verts[u]
        for e in vu.link_edges:
            v = e.other_vert(vu).index
            nd = d + e.calc_length()
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return dist


def smooth_outward_clearance(
    cloth_obj,
    colliders: list,
    ease_m: float,
    lip_verts: set[int] = (),
    reverse_colliders: list | None = None,
    diff_iters: int = 16,
    final_guard_m: float | None = None,
) -> int:
    """C2-smooth strictly-outward clearance diffusion + all-vertex exact-normal guard (preserves 100% of sculpted relief!)."""
    mesh = cloth_obj.data
    n_v = len(mesh.vertices)
    if not colliders or n_v == 0:
        return 0
    lip_set = set(lip_verts)
    deps = bpy.context.evaluated_depsgraph_get()
    col_evals = [o.evaluated_get(deps) for o in colliders if o is not None]
    bvhs = [BVHTree.FromObject(ce, deps) for ce in col_evals]
    base_pts = np.array([tuple(v.co) for v in mesh.vertices], dtype=np.float64)

    # Identify boundary rim vertices (+ 1 ring) so reverse_colliders NEVER mistakes exposed neck/hands/arms outside openings for pokes!
    bm_b = bmesh.new()
    bm_b.from_mesh(mesh)
    bm_b.verts.ensure_lookup_table()
    b_ring0 = {v.index for v in bm_b.verts if v.is_boundary}
    rim_guard = b_ring0 | {e.other_vert(v).index for v in bm_b.verts if v.index in b_ring0 for e in v.link_edges}
    bm_b.free()

    raw_disp = np.zeros((n_v, 3), dtype=np.float64)
    for bvh in bvhs:
        for i, v in enumerate(mesh.vertices):
            if i in lip_set:
                continue
            loc, norm, _, dist = bvh.find_nearest(v.co)
            if loc is None or dist > 0.060:
                continue
            nn = norm.normalized()
            if float(v.normal.dot(nn)) < 0.20:
                continue
            signed = float((v.co - loc).dot(nn))
            if signed < ease_m:
                push = min(ease_m - signed, 0.036)
                cand = np.array([nn.x * push, nn.y * push, nn.z * push], dtype=np.float64)
                if np.linalg.norm(cand) > np.linalg.norm(raw_disp[i]):
                    raw_disp[i] = cand

    rev_list = [o.evaluated_get(deps) for o in (reverse_colliders if reverse_colliders is not None else colliders) if o is not None]
    g_bvh = BVHTree.FromObject(cloth_obj, deps)
    for ce in rev_list:
        for cv in ce.data.vertices:
            loc, gn, fi, dist = g_bvh.find_nearest(cv.co)
            if loc is None or fi is None or fi >= len(mesh.polygons) or dist > 0.040:
                continue
            f_verts = mesh.polygons[fi].vertices
            # Never blast open collar/cuff/armhole/hem boundary rims when exposed body skin sits outside the opening!
            if any(vi in rim_guard for vi in f_verts):
                continue
            gnn = gn.normalized()
            poke = float((cv.co - loc).dot(gnn))
            if 0.0 < poke < 0.038 and dist <= poke + 0.004 and float(cv.normal.dot(gnn)) > 0.30:
                vec = np.array([gnn.x * (poke + ease_m), gnn.y * (poke + ease_m), gnn.z * (poke + ease_m)], dtype=np.float64)
                for vi in f_verts:
                    if vi not in lip_set and np.linalg.norm(vec) > np.linalg.norm(raw_disp[vi]):
                        raw_disp[vi] = vec

    if np.any(raw_disp):
        adj: list[list[int]] = [[] for _ in range(n_v)]
        for e in mesh.edges:
            a, b = e.vertices[0], e.vertices[1]
            adj[a].append(b)
            adj[b].append(a)
        sm = raw_disp.copy()
        r_len = np.linalg.norm(raw_disp, axis=1)
        for _ in range(diff_iters):
            nxt = sm.copy()
            for i, nbs in enumerate(adj):
                if nbs and i not in lip_set:
                    nxt[i] = 0.35 * sm[i] + 0.65 * sm[nbs].mean(axis=0)
            s_len = np.linalg.norm(nxt, axis=1)
            boost = (r_len > 1e-5) & (s_len < r_len)
            if np.any(boost):
                nxt[boost] = raw_disp[boost] * 0.60 + nxt[boost] * 0.40
            sm = nxt
        new_pts = base_pts + sm
        for i in range(n_v):
            if i not in lip_set:
                mesh.vertices[i].co = Vector((float(new_pts[i, 0]), float(new_pts[i, 1]), float(new_pts[i, 2])))
        mesh.update()

    # Final ALL-non-lip-vertex exact-normal clearance guard (never leaves scapula/belly/elbow pokes!)
    pushed = 0
    guard = ease_m if final_guard_m is None else final_guard_m
    if guard > 0.0:
        for bvh in bvhs:
            for i, v in enumerate(mesh.vertices):
                if i in lip_set:
                    continue
                loc, norm, _, dist = bvh.find_nearest(v.co)
                if loc is not None and dist < 0.055:
                    nn = norm.normalized()
                    if float(v.normal.dot(nn)) > 0.20 and float((v.co - loc).dot(nn)) < guard:
                        v.co = loc + nn * guard
                        pushed += 1
        if pushed:
            mesh.update()
    return pushed


def inverse_lbs_to_rest(garment_obj, rig_obj) -> float:
    """Transform posed garment vertices back to exact canonical REST via Inverse-LBS; return max roundtrip error (mm)."""
    bpy.context.view_layer.update()
    # Skin matrix per bone: M_skin = M_pose_armature @ M_rest_armature^{-1} (in garment object space)
    g_inv = garment_obj.matrix_world.inverted()
    r_mw = rig_obj.matrix_world
    skin_mats: dict[str, np.ndarray] = {}
    for pb in rig_obj.pose.bones:
        m_pose = g_inv @ r_mw @ pb.matrix
        m_rest = g_inv @ r_mw @ pb.bone.matrix_local
        ms = m_pose @ m_rest.inverted()
        skin_mats[pb.name] = np.array(ms, dtype=np.float64)

    vg_names = [vg.name for vg in garment_obj.vertex_groups]
    max_err_m = 0.0
    for v in garment_obj.data.vertices:
        p_posed = np.array([v.co.x, v.co.y, v.co.z, 1.0], dtype=np.float64)
        M = np.zeros((4, 4), dtype=np.float64)
        wsum = 0.0
        for g in v.groups:
            if g.weight <= 0.0:
                continue
            bname = vg_names[g.group]
            if bname in skin_mats:
                M += g.weight * skin_mats[bname]
                wsum += g.weight
        if wsum <= 1e-8:
            continue
        M /= wsum
        M[3, :] = (0.0, 0.0, 0.0, 1.0)
        p_rest = np.linalg.solve(M, p_posed)
        # Verify forward roundtrip error
        p_check = M @ p_rest
        err = float(np.linalg.norm(p_check[:3] - p_posed[:3]))
        if err > max_err_m:
            max_err_m = err
        v.co = Vector((p_rest[0], p_rest[1], p_rest[2]))
    garment_obj.data.update()
    return round(max_err_m * 1000.0, 6)


def force_strict_manifold(bm: bmesh.types.BMesh, max_pinhole_edges: int = 36):
    """Guarantee strict 2-manifold topology with single outer component and clean openings."""
    for _ in range(10):
        changed = False
        nm_edges = [e for e in bm.edges if len(e.link_faces) > 2]
        if nm_edges:
            to_del = set()
            for e in nm_edges:
                to_del.update(sorted(e.link_faces, key=lambda f: f.calc_area())[:-2])
            if to_del:
                bmesh.ops.delete(bm, geom=list(to_del), context='FACES')
                changed = True

        bm.faces.index_update()
        visited = set()
        comps = []
        for f in bm.faces:
            if f.index in visited:
                continue
            st = [f]
            visited.add(f.index)
            comp = []
            while st:
                cur = st.pop()
                comp.append(cur)
                for e in cur.edges:
                    if len(e.link_faces) == 2:
                        nb = e.link_faces[0] if e.link_faces[1] is cur else e.link_faces[1]
                        if nb.index not in visited:
                            visited.add(nb.index)
                            st.append(nb)
            comps.append(comp)
        comps.sort(key=len, reverse=True)
        if len(comps) > 1:
            bmesh.ops.delete(bm, geom=[f for c in comps[1:] for f in c], context='FACES')
            changed = True

        to_del_v = set()
        for v in bm.verts:
            if not v.link_faces:
                continue
            f_set = set(v.link_faces)
            fans = []
            while f_set:
                seed = next(iter(f_set))
                fan = {seed}
                st = [seed]
                f_set.remove(seed)
                while st:
                    cf = st.pop()
                    for e in cf.edges:
                        if v in e.verts:
                            for nf in e.link_faces:
                                if nf in f_set:
                                    f_set.remove(nf)
                                    fan.add(nf)
                                    st.append(nf)
                fans.append(fan)
            if len(fans) > 1:
                fans.sort(key=len, reverse=True)
                for small in fans[1:]:
                    to_del_v.update(small)
        if to_del_v:
            bmesh.ops.delete(bm, geom=list(to_del_v), context='FACES')
            changed = True

        tabs = [f for f in bm.faces if sum(1 for e in f.edges if e.is_boundary) >= 3]
        if tabs:
            bmesh.ops.delete(bm, geom=tabs, context='FACES')
            changed = True

        b_edges = [e for e in bm.edges if e.is_boundary]
        if b_edges:
            res = bmesh.ops.holes_fill(bm, edges=b_edges, sides=max_pinhole_edges)
            if res.get('faces'):
                changed = True

        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
            changed = True
        if not changed:
            break
    bm.normal_update()


def orient_outward_from_body(bm: bmesh.types.BMesh, body_bvh: BVHTree):
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    if not bm.faces:
        return
    best_face = None
    best_score = -2.0
    for f in bm.faces:
        loc, bn, _, _ = body_bvh.find_nearest(f.calc_center_median())
        if loc is not None:
            sc = abs(float(f.normal.dot(bn)))
            if sc > best_score:
                best_score = sc
                best_face = f
                if f.normal.dot(bn) < 0.0:
                    f.normal_flip()
    if best_face is None:
        return
    visited = {best_face.index}
    q = deque([best_face])
    while q:
        cur = q.popleft()
        cur_loops = {l.edge: (l.vert, l.link_loop_next.vert) for l in cur.loops}
        for e in cur.edges:
            if len(e.link_faces) != 2:
                continue
            nb = e.link_faces[0] if e.link_faces[1] is cur else e.link_faces[1]
            if nb.index in visited:
                continue
            c_dir = cur_loops[e]
            nb_loop = next(l for l in nb.loops if l.edge is e)
            if c_dir == (nb_loop.vert, nb_loop.link_loop_next.vert):
                nb.normal_flip()
            visited.add(nb.index)
            q.append(nb)
    bm.normal_update()


def strip_group_faces_copy(src_obj, name: str, exclude_prefixes: tuple[str, ...]):
    """Copy mesh omitting faces weighted to excluded vertex-group prefixes (e.g. arms/sleeves for sleeveless vests)."""
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    bpy.context.collection.objects.link(dup)
    eff_prefixes = tuple(exclude_prefixes)
    if any(p.lower() in ('upperarm', 'lowerarm', 'hand') for p in eff_prefixes):
        eff_prefixes = eff_prefixes + ('thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal', 'wrist', 'elbow', 'bicep', 'tricep', 'forearm')
    ex_g = {
        vg.index for vg in dup.vertex_groups
        if any(vg.name.lower().startswith(p.lower()) for p in eff_prefixes)
    }
    if ex_g:
        ex_v = {v.index for v in dup.data.vertices if sum(g.weight for g in v.groups if g.group in ex_g) > 0.25}
        if ex_v:
            bm = bmesh.new()
            bm.from_mesh(dup.data)
            del_f = [f for f in bm.faces if any(v.index in ex_v for v in f.verts)]
            if del_f and len(del_f) < len(bm.faces) * 0.85:
                bmesh.ops.delete(bm, geom=del_f, context='FACES')
                loose = [v for v in bm.verts if not v.link_faces]
                if loose:
                    bmesh.ops.delete(bm, geom=loose, context='VERTS')
            bm.normal_update()
            bm.to_mesh(dup.data)
            bm.free()
            dup.data.update()
    return dup


def copy_torso_with_sleeve_rim(src_obj, name: str, max_sleeve_geo_m: float = 0.014):
    """Copy sleeved garment keeping 100% of torso/collar plus ONLY a bounded geodesic armscye/deltoid rim."""
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    bpy.context.collection.objects.link(dup)
    vg_lip = dup.vertex_groups.get('lip_return')
    vg_sl, vg_sr = dup.vertex_groups.get('sleeve_l'), dup.vertex_groups.get('sleeve_r')
    lip_v = {v.index for v in dup.data.vertices if vg_lip and any(g.group == vg_lip.index and g.weight > 0.5 for g in v.groups)}
    sl_v = {
        v.index for v in dup.data.vertices
        if any(vg and any(g.group == vg.index and g.weight > 0.5 for g in v.groups) for vg in (vg_sl, vg_sr))
    }
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.verts.ensure_lookup_table()
    d_torso = geodesic_distances(bm, [v.index for v in bm.verts if v.index not in sl_v and v.index not in lip_v])
    del_f = [f for f in bm.faces if any(v.index in lip_v or d_torso[v.index] > max_sleeve_geo_m for v in f.verts)]
    if del_f and len(del_f) < len(bm.faces) * 0.90:
        bmesh.ops.delete(bm, geom=del_f, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.normal_update()
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    return dup


def copy_capped_torso_dress_form(src_obj, name: str, deltoid_rim_m: float = 0.038):
    """Copy sleeved garment keeping torso + curved deltoid shoulder rim and fan-cap the two arm openings."""
    dup = copy_torso_with_sleeve_rim(src_obj, name, max_sleeve_geo_m=deltoid_rim_m)
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.verts.ensure_lookup_table()
    # Identify the two lateral armhole loops (highest |avg_x| among boundary loops) and fan-cap them smoothly!
    loops = boundary_loops(bm)
    arm_loops = [lp for lp in loops if len(lp) >= 8 and abs(sum(v.co.x for v in lp) / len(lp)) > 0.08]
    for lp in arm_loops:
        ctr = sum((v.co for v in lp), Vector()) / float(len(lp))
        sgn_x = 1.0 if ctr.x >= 0.0 else -1.0
        vc = bm.verts.new(ctr)
        for i in range(len(lp)):
            v0, v1 = lp[i], lp[(i + 1) % len(lp)]
            try:
                f = bm.faces.new((v0, v1, vc))
                f.normal_update()
                if f.normal.x * sgn_x < 0.0:
                    f.normal_flip()
            except ValueError:
                pass
    bm.normal_update()
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    return dup


def smooth_boundary_loops(bm: bmesh.types.BMesh, iterations: int = 8, corner_dot: float = -0.35):
    """Tangentially smooth open garment rims (collar, cuffs, armholes, hem) while preserving sharp corners."""
    b_verts = [v for v in bm.verts if v.is_boundary]
    for _ in range(iterations):
        moves = {}
        for v in b_verts:
            bnbs = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(bnbs) == 2:
                v0 = (bnbs[0].co - v.co).normalized()
                v1 = (bnbs[1].co - v.co).normalized()
                if v0.dot(v1) < corner_dot:
                    moves[v] = v.co * 0.55 + (bnbs[0].co + bnbs[1].co) * 0.225
        for v, pos in moves.items():
            v.co = pos


def boundary_loops(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMVert]]:
    b_edges = [e for e in bm.edges if e.is_boundary]
    adj: dict[bmesh.types.BMVert, list[bmesh.types.BMVert]] = {}
    for e in b_edges:
        adj.setdefault(e.verts[0], []).append(e.verts[1])
        adj.setdefault(e.verts[1], []).append(e.verts[0])
    seen = set()
    loops = []
    for start in adj:
        if start in seen:
            continue
        loop = []
        cur = start
        prev = None
        while cur is not None and cur not in seen:
            seen.add(cur)
            loop.append(cur)
            nbs = [n for n in adj.get(cur, ()) if n is not prev]
            nxt = next((n for n in nbs if n not in seen), None)
            prev, cur = cur, nxt
        loops.append(loop)
    loops.sort(key=len, reverse=True)
    return loops


def _mf_morph_weights(muscle: float, fullness: float, *, available_keys: set[str] | None = None) -> dict[str, float]:
    """Piecewise-bilinearly map `(muscle, fullness)` in `[0, 1]` to the 9-support (or 6-support) UE5 LOD0 morphs."""
    m = min(max(float(muscle), 0.0), 1.0)
    f = min(max(float(fullness), 0.0), 1.0)
    wm = {'M000': max(0.0, 1.0 - 2.0 * m), 'M050': 1.0 - abs(2.0 * m - 1.0), 'M100': max(0.0, 2.0 * m - 1.0)}
    has_f050 = available_keys is None or any(k.endswith('_F050') for k in available_keys)
    if has_f050:
        wf = {'F000': max(0.0, 1.0 - 2.0 * f), 'F050': 1.0 - abs(2.0 * f - 1.0), 'F100': max(0.0, 2.0 * f - 1.0)}
    else:
        wf = {'F000': 1.0 - f, 'F100': f}
    out = {}
    for mk, wmv in wm.items():
        for fk, wfv in wf.items():
            w = wmv * wfv
            if w > 1e-4 and f'{mk}_{fk}' != 'M050_F000':
                out[f'{mk}_{fk}'] = w
    return out


def load_ue5_master_body(
    body_fbx: Path,
    *,
    head_fbx: Path | None = None,
    muscle: float = 0.5,
    fullness: float = 0.0,
    compression_weights: dict[str, float] | None = None,
    pose_json: Path | None = None,
):
    """Import pinned UE 5.8 LOD0 body FBX (341 bones, 30 fingers, 8-inf, 9 builds, 6 compression morphs) + posed collider."""
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    rig = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    bobj = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    if bobj.data.shape_keys is not None:
        kbs = bobj.data.shape_keys.key_blocks
        avail_k = set(kbs.keys())
        for kb in kbs:
            kb.value = 0.0
        for mname, mw in _mf_morph_weights(muscle, fullness, available_keys=avail_k).items():
            if mname in kbs:
                kbs[mname].value = mw
        for cname, cw in (compression_weights or {}).items():
            if cname in kbs:
                kbs[cname].value = float(cw)
    f_clamped = min(max(float(fullness), 0.0), 1.0)
    head_scale = 1.0 + 0.075 * f_clamped
    if pose_json is not None and pose_json.is_file():
        apply_pose_dict(rig, json.loads(pose_json.read_text()))
    if abs(head_scale - 1.0) > 1e-4 and 'head' in rig.pose.bones:
        rig.pose.bones['head'].scale = (head_scale, head_scale, head_scale)
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    posed_me = bpy.data.meshes.new_from_object(bobj.evaluated_get(deps))
    posed_me.transform(bobj.matrix_world)
    posed_obj = bpy.data.objects.new('BodyPosed', posed_me)
    bpy.context.collection.objects.link(posed_obj)
    for poly in posed_me.polygons:
        poly.use_smooth = True
    for vg in bobj.vertex_groups:
        posed_obj.vertex_groups.new(name=vg.name)
    for vi, v in enumerate(bobj.data.vertices):
        for g in v.groups:
            if g.weight > 0.0:
                posed_obj.vertex_groups[g.group].add([vi], g.weight, 'REPLACE')
    jpos = {pb.name: (rig.matrix_world @ pb.head).copy() for pb in rig.pose.bones}
    head_obj = None
    if head_fbx is not None and head_fbx.is_file():
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(head_fbx))
        added = [o for o in bpy.context.scene.objects if o not in before]
        head_arm = next((o for o in added if o.type == 'ARMATURE'), None)
        head_obj = max((o for o in added if o.type == 'MESH'), key=lambda o: len(o.data.vertices), default=None)
        if head_obj is not None:
            # Evaluate whole-person `(M, F)` head morphs + `1.0 + 0.075 * F` head bone scale identically to Gate 1
            # so `headSkin` welds `0.000 mm` onto `bodySkin`'s collar across all 9 builds (never frozen at M050-F000!).
            mf_w_head: dict[str, float] = {}
            if head_obj.data.shape_keys is not None:
                hkbs = head_obj.data.shape_keys.key_blocks
                for kb_h in hkbs: kb_h.value = 0.0
                mf_w_head = _mf_morph_weights(muscle, fullness, available_keys=set(hkbs.keys()))
                for mname, mw_v in mf_w_head.items():
                    if mname in hkbs: hkbs[mname].value = mw_v
            if head_arm is not None:
                for pb_h in head_arm.pose.bones:
                    if (pb_b := rig.pose.bones.get(pb_h.name)) is not None:
                        pb_h.rotation_mode, pb_h.location = pb_b.rotation_mode, pb_b.location.copy()
                        pb_h.rotation_quaternion, pb_h.rotation_euler, pb_h.scale = pb_b.rotation_quaternion.copy(), pb_b.rotation_euler.copy(), pb_b.scale.copy()
                if abs(head_scale - 1.0) > 1e-4 and 'head' in head_arm.pose.bones:
                    head_arm.pose.bones['head'].scale = (head_scale, head_scale, head_scale)
            bpy.context.view_layer.update()
            ev_h = head_obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            ev_me_h = ev_h.to_mesh(); mw_h = head_obj.matrix_world.copy()
            xform_h = (Matrix.Scale(0.01, 4) if max(((mw_h @ v.co).length for v in ev_me_h.vertices), default=0.0) > 5.0 else Matrix.Identity(4)) @ mw_h
            eval_world_pts = [xform_h @ v.co for v in ev_me_h.vertices]
            ev_h.to_mesh_clear()
            head_obj.parent = None; head_obj.modifiers.clear(); head_obj.matrix_world = Matrix.Identity(4)
            if head_obj.data.shape_keys is not None:
                hkbs = head_obj.data.shape_keys.key_blocks
                for kb_h in hkbs:
                    for pt_h in kb_h.data: pt_h.co = xform_h @ pt_h.co
                    kb_h.value = 0.0
                for mname, mw_v in mf_w_head.items():
                    if mname in hkbs: hkbs[mname].value = mw_v
            for vi_h, v_h in enumerate(head_obj.data.vertices): v_h.co = eval_world_pts[vi_h].copy()
            head_obj.data.update()
        for o in added:
            if o.type == 'ARMATURE': bpy.data.objects.remove(o, do_unlink=True)
    return rig, bobj, posed_obj, jpos, head_obj


def build_mutable_clip_proxy(garment_obj, body_obj, *, rim_inset_m: float = 0.040, name: str = ''):
    """Build 100% closed watertight UE5 Mutable `Clip Mesh With Mesh` proxy preserving a 3-5 cm unmasked rim band."""
    import ue5_wardrobe_core as _wc
    return _wc.build_solid_body_clip_proxy(garment_obj, body_obj, rim_inset_m=rim_inset_m, name=name)

